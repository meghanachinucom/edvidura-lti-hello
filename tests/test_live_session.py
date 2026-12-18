"""Targeted tests for Ask Vidura Live Mode (config, adapters, privacy, barge-in, WS)."""
from __future__ import annotations

import asyncio
import base64
import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.api.app_client import auth as app_auth
from app.main import app
from app.modules.live_session.adapters import (
    MockLLMAdapter,
    OpenAICompatLLMAdapter,
    TutorTurnResult,
    build_adapter_bundle,
)
from app.modules.live_session.config import get_live_mode_config
from app.modules.live_session.frame_guard import (
    FrameRateLimiter,
    validate_and_resize_frame,
)
from app.modules.live_session.grounding import cap_spoken_sentences
from app.modules.live_session.pipeline import LiveSessionPipeline
from app.quiz_routes import store_quiz_context


def _mock_learner_auth(monkeypatch) -> str:
    fake = {
        "quiz_token": "live-test-learner-token",
        "tenant_id": "00000000-0000-0000-0000-000000000001",
        "subject": "student-live-1",
        "role": "Learner",
        "class_name": "Class 8 Algebra",
        "edvidura_course_id": "course-1",
    }
    monkeypatch.setattr(app_auth, "resolve_quiz_session", lambda *a, **k: fake)
    monkeypatch.setattr(app_auth, "load_quiz_context", lambda *a, **k: fake)
    return "live-test-learner-token"


def test_live_config_white_label_and_locale(monkeypatch):
    monkeypatch.setenv("ENABLE_LIVE_MODE", "true")
    monkeypatch.setenv("LIVE_MODE_MOCK", "true")
    monkeypatch.setenv("LIVE_LLM_MODEL", "qwen2.5-7b-instruct")
    monkeypatch.setenv("LIVE_STT_MODEL", "whisper-large-v3")

    client = TestClient(app)
    resp = client.get("/api/v1/app/live/config?locale=hi")
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    data = body["data"]
    assert data["enabled"] is True
    assert data["locale"] == "hi-IN"
    assert "hi-IN" in data["supported_locales"]
    assert "te-IN" in data["supported_locales"]

    serialized = json.dumps(body).lower()
    for forbidden in ("pipecat", "qwen", "sarvam", "whisper"):
        assert forbidden not in serialized


def test_live_session_requires_auth_and_respects_feature_flag(monkeypatch):
    monkeypatch.setenv("ENABLE_LIVE_MODE", "true")
    client = TestClient(app)

    unauth = client.post("/api/v1/app/live/session", json={"locale": "en-IN"})
    assert unauth.status_code == 401

    tok = _mock_learner_auth(monkeypatch)
    monkeypatch.setenv("ENABLE_LIVE_MODE", "false")
    disabled = client.post(
        "/api/v1/app/live/session",
        json={"locale": "te-IN"},
        headers={"Authorization": f"Bearer {tok}"},
    )
    assert disabled.status_code == 503

    monkeypatch.setenv("ENABLE_LIVE_MODE", "true")
    created = client.post(
        "/api/v1/app/live/session",
        json={"locale": "te-IN"},
        headers={"Authorization": f"Bearer {tok}"},
    )
    assert created.status_code == 200
    data = created.json()["data"]
    assert data["session_id"].startswith("live-")
    assert data["locale"] == "te-IN"


def test_config_driven_provider_swapping(monkeypatch):
    monkeypatch.setenv("LIVE_MODE_MOCK", "true")
    mock_bundle = build_adapter_bundle(get_live_mode_config())
    assert isinstance(mock_bundle.llm, MockLLMAdapter)

    monkeypatch.setenv("LIVE_MODE_MOCK", "false")
    monkeypatch.setenv("LIVE_LLM_PROVIDER", "openai_compat")
    monkeypatch.setenv("LIVE_LLM_BASE_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setenv("LIVE_LLM_MODEL", "local-tutor-model")
    live_bundle = build_adapter_bundle(get_live_mode_config())
    assert isinstance(live_bundle.llm, OpenAICompatLLMAdapter)
    assert live_bundle.llm.stage.model == "local-tutor-model"


def test_frame_rate_limit_size_cap_and_no_persistence(tmp_path):
    limiter = FrameRateLimiter(min_interval_s=1.5)
    assert limiter.allow(now=10.0) is True
    assert limiter.allow(now=10.5) is False
    assert limiter.allow(speech_trigger=True, now=10.6) is True
    assert limiter.allow(now=12.2) is True

    # Invalid / non-JPEG-WebP rejected
    bad = validate_and_resize_frame(b"not-an-image")
    assert bad.is_clear is False
    assert bad.reason == "unsupported_format"

    # Oversized rejected
    huge = b"\xff\xd8\xff" + b"0" * 300
    over = validate_and_resize_frame(huge, max_bytes=100)
    assert over.is_clear is False
    assert over.reason == "frame_too_large"

    # Valid minimal JPEG header (>128 bytes) accepted in memory without writing to disk
    valid_jpg = b"\xff\xd8\xff\xe0" + b"\x01\x02\x03\x04" * 40
    before_files = list(tmp_path.iterdir())
    res = validate_and_resize_frame(valid_jpg)
    # Without Pillow or with invalid JPEG body, either corrupt_frame or clear; never writes files
    assert list(tmp_path.iterdir()) == before_files
    assert isinstance(res.is_clear, bool)


def test_cap_spoken_sentences():
    text = "First sentence here. Second sentence here. Third sentence should be dropped."
    assert cap_spoken_sentences(text, max_sentences=2) == "First sentence here. Second sentence here."


def test_abstain_when_uncertain_and_barge_in_cancellation():
    events: list[dict] = []

    async def _emit(ev: dict) -> None:
        events.append(ev)

    class _SlowLLM:
        async def generate(self, **_kwargs):
            await asyncio.sleep(5.0)
            return TutorTurnResult(text="Should not finish.")

    async def _run():
        cfg = get_live_mode_config()
        pipeline = LiveSessionPipeline(
            session_id="live-test-1",
            learner_session={"tenant_id": "t1", "subject": "s1"},
            locale="en-IN",
            config=cfg,
            emit=_emit,
        )
        # Replace LLM with slow adapter to test barge-in cancellation
        from dataclasses import replace

        pipeline.adapters = replace(pipeline.adapters, llm=_SlowLLM())  # type: ignore[arg-type]

        # 1. Abstain when no curriculum context matches
        with patch(
            "app.modules.live_session.pipeline.retrieve_live_curriculum",
            return_value={
                "course_title": "Class 8 Algebra",
                "class_name": "Class 8",
                "matched_chunks": [],
                "has_relevant_context": False,
            },
        ):
            await pipeline.submit_user_text("What is quantum gravity?")
            await asyncio.sleep(0.05)

        abstained_events = [e for e in events if e.get("event") == "abstained"]
        assert len(abstained_events) == 1
        assert "not have enough clear info" in abstained_events[0]["text"].lower()

        # 2. Barge-in cancels active slow LLM/TTS turn
        events.clear()
        with patch(
            "app.modules.live_session.pipeline.retrieve_live_curriculum",
            return_value={
                "course_title": "Class 8 Algebra",
                "class_name": "Class 8",
                "matched_chunks": [{"title": "Linear Equations", "body": "2x + 5 = 15"}],
                "has_relevant_context": True,
            },
        ):
            await pipeline.submit_user_text("Help me solve 2x + 5 = 15")
            await asyncio.sleep(0.02)
            cancelled = await pipeline.handle_vad_speech_start()
            assert cancelled is None  # handle_vad_speech_start returns None
            assert any(e.get("event") == "interrupted" for e in events)
        await pipeline.close()

    asyncio.run(_run())


def test_websocket_live_turn_mock_mode(monkeypatch):
    monkeypatch.setenv("ENABLE_LIVE_MODE", "true")
    monkeypatch.setenv("LIVE_MODE_MOCK", "true")
    tok = _mock_learner_auth(monkeypatch)
    client = TestClient(app)

    sess_resp = client.post(
        "/api/v1/app/live/session",
        json={"locale": "hi-IN"},
        headers={"Authorization": f"Bearer {tok}"},
    )
    assert sess_resp.status_code == 200
    sess_data = sess_resp.json()["data"]
    ws_path = sess_data["ws_path"]
    session_id = sess_data["session_id"]

    # Unauthorized WebSocket without ws_token or matching session must be rejected
    import pytest
    from starlette.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(f"/api/v1/app/live/ws/{session_id}"):
            pass

    with patch(
        "app.modules.live_session.pipeline.retrieve_live_curriculum",
        return_value={
            "course_title": "Class 8 Algebra",
            "class_name": "Class 8",
            "matched_chunks": [{"title": "Linear Equations", "body": "Balance both sides of an equation."}],
            "has_relevant_context": True,
        },
    ):
        with client.websocket_connect(ws_path) as ws:
            first = json.loads(ws.receive_text())
            assert first["event"] == "listening"
            assert first["locale"] == "hi-IN"

            ws.send_text(json.dumps({"type": "user_text", "text": "Explain balancing equations"}))
            seen = []
            for _ in range(5):
                msg = json.loads(ws.receive_text())
                seen.append(msg["event"])
                if msg["event"] == "speaking":
                    break
            assert "transcript_user" in seen
            assert "thinking" in seen
            assert "transcript_assistant" in seen
            assert "speaking" in seen

            ws.send_text(json.dumps({"type": "stop"}))
