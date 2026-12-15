"""FastAPI Router for Context-Aware Multilingual Voice Studio (Phase 4 Engine).

Languages / cleanup / edit-selection are pure transforms (no tenant store).
Preferences are tenant+subject scoped and ephemeral-gated in the service layer.
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.enterprise_auth import (
    AuthenticatedSession,
    require_self_or_staff,
    session_tenant_id,
)
from app.modules.voice_studio import service

router = APIRouter(prefix="/api/v1/app/voice", tags=["Voice Studio"])


class VoiceCleanupRequest(BaseModel):
    transcript: str = ""
    language: str = "en-IN"
    course_id: Optional[str] = "RHS-C08"
    screen_context: Optional[str] = None
    mode: str = "smart"


class VoiceEditSelectionRequest(BaseModel):
    selected_text: str
    spoken_command: str
    language: str = "en-IN"


class VoicePreferencesRequest(BaseModel):
    preferred_language: str = "en-IN"
    cleanup_mode: str = "smart"
    tts_speed: float = 1.0
    subject: Optional[str] = None


@router.get("/languages")
def list_languages() -> Any:
    """Return all 12 supported Indian locales with native script labels."""
    return {
        "ok": True,
        "count": len(service.SUPPORTED_VOICE_LANGUAGES),
        "languages": service.SUPPORTED_VOICE_LANGUAGES,
    }


@router.post("/cleanup")
def cleanup_voice(req: VoiceCleanupRequest) -> Any:
    """Strip fillers, format equations (e.g. '2x + 5 = 15'), and apply course glossary."""
    res = service.clean_voice_transcript(
        transcript=req.transcript,
        language=req.language,
        course_id=req.course_id,
        screen_context=req.screen_context,
        mode=req.mode,
    )
    return {
        "ok": True,
        "data": res,
        "cleaned": res.get("cleaned", ""),
    }


@router.post("/edit-selection")
def edit_selection(req: VoiceEditSelectionRequest) -> Any:
    """Transform highlighted text via spoken voice instructions (simplify, translate, bullets)."""
    return service.edit_selection_by_voice(
        selected_text=req.selected_text,
        spoken_command=req.spoken_command,
        language=req.language,
    )


@router.get("/preferences")
def get_preferences(
    session: AuthenticatedSession,
    subject: Optional[str] = None,
) -> Any:
    """Return learner voice and speech preferences (self or staff-in-tenant)."""
    tenant = session_tenant_id(session)
    effective = require_self_or_staff(session, subject)
    return service.get_user_preferences(tenant_id=tenant, subject=effective)


@router.put("/preferences")
def update_preferences(
    req: VoicePreferencesRequest, session: AuthenticatedSession
) -> Any:
    """Save learner voice preferences (self or staff-in-tenant)."""
    tenant = session_tenant_id(session)
    effective = require_self_or_staff(session, req.subject)
    return service.save_user_preferences(
        tenant_id=tenant,
        subject=effective,
        preferred_language=req.preferred_language,
        cleanup_mode=req.cleanup_mode,
        tts_speed=req.tts_speed,
    )
