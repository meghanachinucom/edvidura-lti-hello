"""FastAPI routes and WebSocket transport for Ask Vidura Live Mode."""
from __future__ import annotations

import hmac
import json
import secrets
import time
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from app.api.app_client.auth import LearnerSession, extract_app_token
from app.api.app_client.envelope import ok
from app.api.app_client.errors import AppApiError
from app.modules.ai_tutor.voice import list_voice_languages, normalize_voice_lang
from app.modules.live_session.config import get_live_mode_config
from app.modules.live_session.pipeline import LiveSessionPipeline
from app.quiz_routes import load_quiz_context, resolve_quiz_session

router = APIRouter(prefix="/api/v1/app/live", tags=["live-session"])

# In-memory ephemeral session registry (no disk/DB persistence of audio or frames).
_LIVE_SESSIONS: dict[str, dict[str, Any]] = {}
_SESSION_TTL_S = 3600.0


def _prune_expired_sessions() -> None:
    now = time.monotonic()
    expired = [
        sid
        for sid, entry in _LIVE_SESSIONS.items()
        if (now - float(entry.get("created_at", now))) > _SESSION_TTL_S
    ]
    for sid in expired:
        _LIVE_SESSIONS.pop(sid, None)


class LiveSessionCreateIn(BaseModel):
    locale: str = Field(default="en-IN", max_length=16)
    topic: str = Field(default="", max_length=200)


@router.get("/config")
def live_config(locale: str = Query(default="en-IN")) -> Any:
    """Return Live Mode feature status, capabilities, and normalized locale.

    Never exposes internal provider names, model names, or secrets.
    """
    cfg = get_live_mode_config()
    norm_locale = normalize_voice_lang(locale)
    payload = cfg.public_capabilities(locale=norm_locale)
    payload["supported_locales"] = [row["code"] for row in list_voice_languages()]
    return ok(payload)


@router.post("/session")
def create_live_session(
    payload: LiveSessionCreateIn,
    session: LearnerSession,
) -> Any:
    """Create an ephemeral Ask Vidura Live session."""
    cfg = get_live_mode_config()
    if not cfg.enabled:
        raise AppApiError(
            "Ask Vidura Live Mode is currently disabled.",
            code="live_mode_disabled",
            status_code=503,
        )

    _prune_expired_sessions()
    norm_locale = normalize_voice_lang(
        payload.locale or str(session.get("coach_voice_lang") or "en-IN")
    )
    session_id = f"live-{uuid4().hex[:12]}"
    ws_token = secrets.token_urlsafe(24)
    _LIVE_SESSIONS[session_id] = {
        "session_id": session_id,
        "ws_token": ws_token,
        "learner_session": dict(session),
        "locale": norm_locale,
        "topic": payload.topic.strip(),
        "created_at": time.monotonic(),
    }

    caps = cfg.public_capabilities(locale=norm_locale)
    return ok(
        {
            "session_id": session_id,
            "ws_path": f"/api/v1/app/live/ws/{session_id}?ws_token={ws_token}",
            **caps,
        }
    )


def _authorize_ws_caller(websocket: WebSocket, entry: dict[str, Any]) -> bool:
    """Verify per-session ws_token or matching LearnerSession ownership."""
    expected_ws_token = str(entry.get("ws_token") or "")
    provided_ws_token = str(websocket.query_params.get("ws_token") or "")
    if expected_ws_token and provided_ws_token and hmac.compare_digest(provided_ws_token, expected_ws_token):
        return True

    tok = extract_app_token(
        websocket,  # type: ignore[arg-type]
        authorization=websocket.headers.get("authorization"),
        x_token=websocket.headers.get("x-edvidura-token"),
        token_q=None,
        allow_query_token=False,
    )
    caller = resolve_quiz_session(websocket, token=tok) if tok else None  # type: ignore[arg-type]
    if not caller and tok:
        caller = load_quiz_context(tok)
    if not caller:
        return False

    owner = entry.get("learner_session") or {}
    return (
        str(caller.get("tenant_id") or "") == str(owner.get("tenant_id") or "")
        and str(caller.get("subject") or "") == str(owner.get("subject") or "")
    )


@router.websocket("/ws/{session_id}")
async def live_websocket(websocket: WebSocket, session_id: str) -> None:
    """Bidirectional streaming WebSocket for Ask Vidura Live Mode."""
    cfg = get_live_mode_config()
    if not cfg.enabled:
        await websocket.close(code=1008, reason="Live Mode disabled")
        return

    entry = _LIVE_SESSIONS.get(session_id)
    if not entry or not _authorize_ws_caller(websocket, entry):
        await websocket.close(code=1008, reason="Unauthorized or expired live session")
        return

    await websocket.accept()

    async def _emit(event_payload: dict[str, Any]) -> None:
        await websocket.send_text(json.dumps(event_payload))

    pipeline = LiveSessionPipeline(
        session_id=session_id,
        learner_session=entry["learner_session"],
        locale=entry.get("locale", "en-IN"),
        config=cfg,
        emit=_emit,
    )

    try:
        await pipeline.start()
        while True:
            raw_msg = await websocket.receive_text()
            try:
                msg = json.loads(raw_msg)
            except json.JSONDecodeError:
                await _emit({"event": "error", "message": "Invalid message format."})
                continue

            if not isinstance(msg, dict):
                continue

            msg_type = str(msg.get("type") or "").strip().lower()
            if msg.get("locale"):
                pipeline.set_locale(str(msg["locale"]))

            if msg_type == "vad_speech_start":
                await pipeline.handle_vad_speech_start()
            elif msg_type == "set_locale":
                await _emit({"event": "listening", "locale": pipeline.locale})
            elif msg_type == "image_snapshot":
                await pipeline.handle_image_snapshot(
                    image_b64=str(msg.get("image_b64") or ""),
                    speech_trigger=bool(msg.get("speech_trigger", False)),
                )
            elif msg_type == "user_audio":
                await pipeline.handle_audio_turn(
                    audio_b64=str(msg.get("audio_b64") or ""),
                    mime_type=str(msg.get("mime_type") or "audio/wav"),
                )
            elif msg_type == "user_text":
                await pipeline.submit_user_text(str(msg.get("text") or ""))
            elif msg_type == "stop":
                break
            else:
                await _emit({"event": "error", "message": "Unsupported live action."})
    except WebSocketDisconnect:
        pass
    finally:
        await pipeline.close()
        _LIVE_SESSIONS.pop(session_id, None)
