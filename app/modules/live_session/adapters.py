"""Swappable model-agnostic adapters for STT, LLM, VLM, and TTS."""
from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from app.modules.live_session.config import LiveModeConfig, StageConfig
from app.modules.live_session.grounding import (
    ABSTAIN_NO_CONTEXT,
    ABSTAIN_UNCLEAR_FRAME,
    cap_spoken_sentences,
)


@dataclass(frozen=True)
class STTResult:
    text: str
    locale: str
    confidence: float = 1.0


@dataclass(frozen=True)
class TutorTurnResult:
    text: str
    abstained: bool = False
    citations: tuple[str, ...] = ()


@dataclass(frozen=True)
class TTSResult:
    audio_bytes: bytes
    mime_type: str = "audio/wav"


class STTAdapter(Protocol):
    async def transcribe(self, audio_bytes: bytes, *, locale: str) -> STTResult: ...


class LLMAdapter(Protocol):
    async def generate(
        self,
        *,
        question: str,
        system_prompt: str,
        locale: str,
        chunks: list[dict[str, Any]],
    ) -> TutorTurnResult: ...


class VLMAdapter(Protocol):
    async def analyze_frame(
        self,
        *,
        image_bytes: bytes,
        mime_type: str,
        question: str,
        system_prompt: str,
        locale: str,
        chunks: list[dict[str, Any]],
    ) -> TutorTurnResult: ...


class TTSAdapter(Protocol):
    async def synthesize(self, *, text: str, locale: str) -> TTSResult: ...


class MockSTTAdapter:
    async def transcribe(self, audio_bytes: bytes, *, locale: str) -> STTResult:
        if not audio_bytes:
            return STTResult(text="", locale=locale, confidence=0.0)
        return STTResult(
            text="Help me understand the next step in this equation.",
            locale=locale,
            confidence=0.95,
        )


class MockLLMAdapter:
    async def generate(
        self,
        *,
        question: str,
        system_prompt: str,
        locale: str,
        chunks: list[dict[str, Any]],
    ) -> TutorTurnResult:
        if not chunks:
            return TutorTurnResult(text=ABSTAIN_NO_CONTEXT, abstained=True)
        title = str(chunks[0].get("title") or "your lesson")
        body = str(chunks[0].get("body") or "").strip()
        snippet = body.split(".")[0][:120] if body else "the key concept"
        reply = cap_spoken_sentences(
            f"From {title}, focus on {snippet}. What should we do on both sides next?"
        )
        return TutorTurnResult(text=reply, abstained=False, citations=(title,))


class MockVLMAdapter:
    async def analyze_frame(
        self,
        *,
        image_bytes: bytes,
        mime_type: str,
        question: str,
        system_prompt: str,
        locale: str,
        chunks: list[dict[str, Any]],
    ) -> TutorTurnResult:
        if not image_bytes:
            return TutorTurnResult(text=ABSTAIN_UNCLEAR_FRAME, abstained=True)
        if not chunks:
            return TutorTurnResult(text=ABSTAIN_NO_CONTEXT, abstained=True)
        title = str(chunks[0].get("title") or "your lesson")
        reply = cap_spoken_sentences(
            f"I can see your work related to {title}. Try checking the first step and tell me what you get."
        )
        return TutorTurnResult(text=reply, abstained=False, citations=(title,))


class MockTTSAdapter:
    async def synthesize(self, *, text: str, locale: str) -> TTSResult:
        # Minimal silent WAV header (44 bytes) for zero-dependency test/mock playback.
        silent_wav = (
            b"RIFF$\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00"
            b"\x80>\x00\x00\x00}\x00\x00\x02\x00\x10\x00data\x00\x00\x00\x00"
        )
        return TTSResult(audio_bytes=silent_wav, mime_type="audio/wav")


class OpenAICompatSTTAdapter:
    """OpenAI-compatible /v1/audio/transcriptions adapter for local STT servers."""

    def __init__(self, stage: StageConfig) -> None:
        self.stage = stage

    async def transcribe(self, audio_bytes: bytes, *, locale: str) -> STTResult:
        if not audio_bytes:
            return STTResult(text="", locale=locale, confidence=0.0)
        url = f"{self.stage.base_url}/audio/transcriptions"
        headers = {"Authorization": f"Bearer {self.stage.api_key}"}
        lang_code = locale.split("-", 1)[0]
        files = {"file": ("audio.wav", audio_bytes, "audio/wav")}
        data = {"model": self.stage.model, "language": lang_code}
        async with httpx.AsyncClient(timeout=self.stage.timeout_s) as client:
            resp = await client.post(url, headers=headers, files=files, data=data)
            resp.raise_for_status()
            payload = resp.json()
        return STTResult(text=str(payload.get("text") or "").strip(), locale=locale)


class OpenAICompatLLMAdapter:
    """OpenAI-compatible /v1/chat/completions adapter for local LLM servers."""

    def __init__(self, stage: StageConfig) -> None:
        self.stage = stage

    async def generate(
        self,
        *,
        question: str,
        system_prompt: str,
        locale: str,
        chunks: list[dict[str, Any]],
    ) -> TutorTurnResult:
        if not chunks:
            return TutorTurnResult(text=ABSTAIN_NO_CONTEXT, abstained=True)
        url = f"{self.stage.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.stage.api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self.stage.model,
            "temperature": 0.2,
            "max_tokens": 140,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": question},
            ],
        }
        async with httpx.AsyncClient(timeout=self.stage.timeout_s) as client:
            resp = await client.post(url, headers=headers, json=body)
            resp.raise_for_status()
            data = resp.json()
        raw_text = (
            data.get("choices", [{}])[0]
            .get("message", {})
            .get("content", "")
        )
        text = cap_spoken_sentences(str(raw_text))
        if not text:
            return TutorTurnResult(text=ABSTAIN_NO_CONTEXT, abstained=True)
        abstained = "not have enough clear info" in text.lower() or "hold your camera" in text.lower()
        cites = tuple(str(c.get("title") or "") for c in chunks[:2] if c.get("title"))
        return TutorTurnResult(text=text, abstained=abstained, citations=cites)


class OpenAICompatVLMAdapter:
    """OpenAI-compatible multimodal /v1/chat/completions adapter for local VLM servers."""

    def __init__(self, stage: StageConfig) -> None:
        self.stage = stage

    async def analyze_frame(
        self,
        *,
        image_bytes: bytes,
        mime_type: str,
        question: str,
        system_prompt: str,
        locale: str,
        chunks: list[dict[str, Any]],
    ) -> TutorTurnResult:
        if not image_bytes:
            return TutorTurnResult(text=ABSTAIN_UNCLEAR_FRAME, abstained=True)
        if not chunks:
            return TutorTurnResult(text=ABSTAIN_NO_CONTEXT, abstained=True)
        b64 = base64.b64encode(image_bytes).decode("ascii")
        url = f"{self.stage.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.stage.api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self.stage.model,
            "temperature": 0.2,
            "max_tokens": 140,
            "messages": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": question or "Check what is shown here."},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime_type};base64,{b64}"},
                        },
                    ],
                },
            ],
        }
        async with httpx.AsyncClient(timeout=self.stage.timeout_s) as client:
            resp = await client.post(url, headers=headers, json=body)
            resp.raise_for_status()
            data = resp.json()
        raw_text = (
            data.get("choices", [{}])[0]
            .get("message", {})
            .get("content", "")
        )
        text = cap_spoken_sentences(str(raw_text))
        if not text:
            return TutorTurnResult(text=ABSTAIN_UNCLEAR_FRAME, abstained=True)
        abstained = "not see that clearly" in text.lower() or "hold your camera" in text.lower()
        cites = tuple(str(c.get("title") or "") for c in chunks[:2] if c.get("title"))
        return TutorTurnResult(text=text, abstained=abstained, citations=cites)


class OpenAICompatTTSAdapter:
    """OpenAI-compatible /v1/audio/speech adapter for local TTS servers."""

    def __init__(self, stage: StageConfig) -> None:
        self.stage = stage

    async def synthesize(self, *, text: str, locale: str) -> TTSResult:
        url = f"{self.stage.base_url}/audio/speech"
        headers = {
            "Authorization": f"Bearer {self.stage.api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self.stage.model,
            "input": text,
            "voice": "default",
            "response_format": "wav",
            "language": locale,
        }
        async with httpx.AsyncClient(timeout=self.stage.timeout_s) as client:
            resp = await client.post(url, headers=headers, json=body)
            resp.raise_for_status()
            return TTSResult(audio_bytes=resp.content, mime_type="audio/wav")


@dataclass(frozen=True)
class AdapterBundle:
    stt: STTAdapter
    llm: LLMAdapter
    vlm: VLMAdapter
    tts: TTSAdapter


def build_adapter_bundle(config: LiveModeConfig) -> AdapterBundle:
    """Build swappable STT, LLM, VLM, and TTS adapters purely from config."""
    if config.mock_mode:
        return AdapterBundle(
            stt=MockSTTAdapter(),
            llm=MockLLMAdapter(),
            vlm=MockVLMAdapter(),
            tts=MockTTSAdapter(),
        )

    stt: STTAdapter = (
        OpenAICompatSTTAdapter(config.stt)
        if config.stt.is_configured
        else MockSTTAdapter()
    )
    llm: LLMAdapter = (
        OpenAICompatLLMAdapter(config.llm)
        if config.llm.is_configured
        else MockLLMAdapter()
    )
    vlm: VLMAdapter = (
        OpenAICompatVLMAdapter(config.vlm)
        if config.vlm.is_configured
        else MockVLMAdapter()
    )
    tts: TTSAdapter = (
        OpenAICompatTTSAdapter(config.tts)
        if config.tts.is_configured
        else MockTTSAdapter()
    )
    return AdapterBundle(stt=stt, llm=llm, vlm=vlm, tts=tts)
