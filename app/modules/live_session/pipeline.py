"""Pipecat-compatible frame pipeline for Ask Vidura Live Mode.

Pipeline stages:
  Mic/Camera -> VAD (Turn Detection + Barge-in) -> STT -> Curriculum RAG + Guardrails -> LLM/VLM -> TTS -> Speaker

Uses native Pipecat frame primitives when `pipecat-ai` is installed and falls back
to a zero-dependency frame-compatible runner in minimal/CI environments.
"""
from __future__ import annotations

import asyncio
import base64
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from app.modules.ai_tutor.voice import normalize_voice_lang
from app.modules.live_session.adapters import AdapterBundle, TutorTurnResult, build_adapter_bundle
from app.modules.live_session.config import LiveModeConfig, get_live_mode_config
from app.modules.live_session.frame_guard import (
    FrameRateLimiter,
    ProcessedFrame,
    decode_base64_frame,
    validate_and_resize_frame,
)
from app.modules.live_session.grounding import (
    ABSTAIN_NO_CONTEXT,
    ABSTAIN_UNCLEAR_FRAME,
    build_live_system_prompt,
    check_live_safety,
    retrieve_live_curriculum,
)

try:  # Optional native Pipecat integration on GPU/voice hosts
    from pipecat.frames.frames import (  # type: ignore[import-not-found]
        CancelFrame as PipecatCancelFrame,
        EndFrame as PipecatEndFrame,
        Frame as PipecatFrame,
        ImageRawFrame as PipecatImageRawFrame,
        StartFrame as PipecatStartFrame,
        TextFrame as PipecatTextFrame,
        UserStartedSpeakingFrame as PipecatUserStartedSpeakingFrame,
        UserStoppedSpeakingFrame as PipecatUserStoppedSpeakingFrame,
    )
    HAS_PIPECAT = True
except Exception:  # pragma: no cover - optional dependency
    HAS_PIPECAT = False
    PipecatFrame = object  # type: ignore[assignment,misc]


@dataclass
class LiveFrame:
    """Lightweight frame unit routed between pipeline stages."""

    kind: str
    payload: Any = None


EventEmitter = Callable[[dict[str, Any]], Awaitable[None]]


@dataclass
class LiveSessionPipeline:
    """Stateful per-connection frame pipeline with barge-in and zero persistence."""

    session_id: str
    learner_session: dict[str, Any]
    locale: str = "en-IN"
    config: LiveModeConfig = field(default_factory=get_live_mode_config)
    adapters: AdapterBundle | None = None
    emit: EventEmitter | None = None

    def __post_init__(self) -> None:
        self.locale = normalize_voice_lang(self.locale)
        if self.adapters is None:
            self.adapters = build_adapter_bundle(self.config)
        self.frame_limiter = FrameRateLimiter(min_interval_s=self.config.frame_min_interval_s)
        self._latest_frame: ProcessedFrame | None = None
        self._active_turn_task: asyncio.Task[None] | None = None
        self._state: str = "listening"
        self._closed: bool = False

    @property
    def state(self) -> str:
        return self._state

    async def _emit(self, event: str, **data: Any) -> None:
        if self.emit is None or self._closed:
            return
        payload: dict[str, Any] = {"event": event, **data}
        await self.emit(payload)

    async def start(self) -> None:
        self._state = "listening"
        await self._emit("listening", locale=self.locale)

    async def close(self) -> None:
        self._closed = True
        await self.cancel_active_turn(reason="session_closed", emit_event=False)
        # Discard any in-memory frame immediately.
        self._latest_frame = None

    async def cancel_active_turn(self, *, reason: str = "barge_in", emit_event: bool = True) -> bool:
        """Immediately cancel ongoing LLM/TTS work when the learner interrupts."""
        task = self._active_turn_task
        cancelled = False
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            cancelled = True
        self._active_turn_task = None
        if cancelled and emit_event:
            self._state = "listening"
            await self._emit("interrupted", reason=reason)
            await self._emit("listening", locale=self.locale)
        return cancelled

    def set_locale(self, locale: str) -> str:
        self.locale = normalize_voice_lang(locale)
        return self.locale

    async def handle_vad_speech_start(self) -> None:
        """VAD detected learner speech: trigger barge-in if tutor is speaking/thinking."""
        await self.cancel_active_turn(reason="barge_in", emit_event=True)
        if self._state != "listening":
            self._state = "listening"
            await self._emit("listening", locale=self.locale)

    async def handle_image_snapshot(
        self,
        *,
        image_b64: str,
        speech_trigger: bool = False,
    ) -> dict[str, Any]:
        """Validate, rate-limit, and hold a single camera/screen frame transiently."""
        if not self.frame_limiter.allow(speech_trigger=speech_trigger):
            return {"accepted": False, "reason": "rate_limited"}

        try:
            raw, _mime = decode_base64_frame(image_b64)
        except ValueError:
            return {"accepted": False, "reason": "unsupported_format"}
        except Exception:
            return {"accepted": False, "reason": "invalid_base64"}

        processed = validate_and_resize_frame(
            raw,
            max_dim=self.config.frame_max_dim,
            max_bytes=self.config.frame_max_bytes,
        )
        if not processed.is_clear:
            # Clear stale frame and abstain cleanly on next turn or notify now.
            self._latest_frame = processed
            return {"accepted": True, "clear": False, "reason": processed.reason}

        self._latest_frame = processed
        return {
            "accepted": True,
            "clear": True,
            "width": processed.width,
            "height": processed.height,
        }

    async def handle_audio_turn(self, *, audio_b64: str, mime_type: str = "audio/wav") -> None:
        """Run STT on an audio utterance and route the transcript through the turn pipeline."""
        await self.cancel_active_turn(reason="barge_in", emit_event=True)
        try:
            raw_audio = base64.b64decode(audio_b64, validate=True)
        except Exception:
            await self._emit("error", message="Could not read audio input.")
            return

        if not raw_audio:
            await self._emit("listening", locale=self.locale)
            return

        assert self.adapters is not None
        try:
            stt_res = await self.adapters.stt.transcribe(raw_audio, locale=self.locale)
        except Exception:
            # Safe fallback if local STT server is offline
            await self._emit(
                "error",
                message="Voice transcription is temporarily unavailable. You can type or use browser speech.",
            )
            await self._emit("listening", locale=self.locale)
            return
        finally:
            # Ensure raw audio reference is released immediately.
            del raw_audio

        text = (stt_res.text or "").strip()
        if not text:
            await self._emit("listening", locale=self.locale)
            return
        await self.submit_user_text(text)

    async def submit_user_text(self, text: str) -> None:
        """Start a cancellable turn (RAG + Guardrails -> LLM/VLM -> TTS)."""
        cleaned = (text or "").strip()
        if not cleaned:
            return
        await self.cancel_active_turn(reason="new_turn", emit_event=False)
        await self._emit("transcript_user", text=cleaned, locale=self.locale)
        self._active_turn_task = asyncio.create_task(self._run_turn(cleaned))

    async def _run_turn(self, question: str) -> None:
        assert self.adapters is not None
        frame = self._latest_frame
        # Discard frame reference from session immediately after capturing for this turn.
        self._latest_frame = None

        try:
            self._state = "thinking"
            await self._emit("thinking")

            # 1. Academic integrity guardrail
            safety_msg = check_live_safety(question)
            if safety_msg:
                await self._speak_reply(
                    TutorTurnResult(text=safety_msg, abstained=True),
                    event_name="abstained",
                )
                return

            # 2. Blurry/unclear camera frame check -> abstain-when-uncertain
            if frame is not None and not frame.is_clear:
                await self._speak_reply(
                    TutorTurnResult(text=ABSTAIN_UNCLEAR_FRAME, abstained=True),
                    event_name="abstained",
                )
                return

            # 3. Curriculum RAG context retrieval
            rag = retrieve_live_curriculum(self.learner_session, question)
            chunks = rag["matched_chunks"]
            if not rag["has_relevant_context"] or not chunks:
                await self._speak_reply(
                    TutorTurnResult(text=ABSTAIN_NO_CONTEXT, abstained=True),
                    event_name="abstained",
                )
                return

            system_prompt = build_live_system_prompt(
                locale=self.locale,
                course_title=rag["course_title"],
                chunks=chunks,
            )

            # 4. Route to VLM if a clear snapshot is attached, else LLM
            try:
                if frame is not None and frame.is_clear and frame.data:
                    result = await self.adapters.vlm.analyze_frame(
                        image_bytes=frame.data,
                        mime_type=frame.mime_type,
                        question=question,
                        system_prompt=system_prompt,
                        locale=self.locale,
                        chunks=chunks,
                    )
                else:
                    result = await self.adapters.llm.generate(
                        question=question,
                        system_prompt=system_prompt,
                        locale=self.locale,
                        chunks=chunks,
                    )
            except Exception:
                # Safe fallback if local LLM/VLM server is offline
                await self._emit(
                    "error",
                    message="Live tutor model is currently offline. Please try again or use regular chat.",
                )
                self._state = "listening"
                await self._emit("listening", locale=self.locale)
                return
            finally:
                frame = None

            event_name = "abstained" if result.abstained else "transcript_assistant"
            await self._speak_reply(result, event_name=event_name)
        except asyncio.CancelledError:
            raise
        finally:
            if not self._closed and self._state != "listening":
                self._state = "listening"
                await self._emit("listening", locale=self.locale)

    async def _speak_reply(self, result: TutorTurnResult, *, event_name: str) -> None:
        assert self.adapters is not None
        await self._emit(
            event_name,
            text=result.text,
            abstained=result.abstained,
            citations=list(result.citations),
            locale=self.locale,
        )

        self._state = "speaking"
        audio_b64 = ""
        mime_type = "audio/wav"
        try:
            tts_res = await self.adapters.tts.synthesize(text=result.text, locale=self.locale)
            if tts_res.audio_bytes:
                audio_b64 = base64.b64encode(tts_res.audio_bytes).decode("ascii")
                mime_type = tts_res.mime_type
        except asyncio.CancelledError:
            raise
        except Exception:
            # UI can still fall back to browser speech synthesis if server TTS is offline.
            audio_b64 = ""

        await self._emit(
            "speaking",
            text=result.text,
            locale=self.locale,
            audio_b64=audio_b64,
            mime_type=mime_type,
        )
