"""Living Interactive Textbooks router.

- ``GET .../beats`` / ``POST .../check`` — authenticated learners (own subject).
- ``POST .../compile-beats`` / exports — staff authoring operations.

Tenant identity always comes from the session and is enforced in the service layer.
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Response
from pydantic import BaseModel

from app.api.enterprise_auth import (
    AuthenticatedSession,
    StaffSession,
    require_self_or_staff,
    session_tenant_id,
)
from app.modules.interactive_books import service

router = APIRouter(prefix="/api/v1/app/manuals", tags=["Interactive Textbooks"])


class CompileBeatsRequest(BaseModel):
    title: str = "Class 8 Textbook Chapter"
    raw_text: str = ""
    chapter_index: int = 0


class CheckBeatRequest(BaseModel):
    selected_option: int
    subject: Optional[str] = "6"


@router.get("/{manual_id}/beats")
def get_beats(
    manual_id: str,
    session: AuthenticatedSession,
    chapter_index: int = 0,
    lang: str = "en",
) -> Any:
    tenant = session_tenant_id(session)
    beats = service.get_book_beats(
        manual_id=manual_id,
        tenant_id=tenant,
        chapter_index=chapter_index,
        lang=lang,
    )
    return {
        "ok": True,
        "manual_id": manual_id,
        "chapter_index": chapter_index,
        "lang": lang,
        "total_beats": len(beats),
        "beats": beats,
    }


@router.post("/{manual_id}/compile-beats")
def compile_beats(
    manual_id: str, req: CompileBeatsRequest, session: StaffSession
) -> Any:
    tenant = session_tenant_id(session)
    return service.compile_beats_from_content(
        manual_id=manual_id,
        tenant_id=tenant,
        title=req.title,
        raw_text=req.raw_text,
        chapter_index=req.chapter_index,
    )


@router.post("/{manual_id}/beats/{beat_id}/check")
def grade_beat(
    manual_id: str,
    beat_id: str,
    req: CheckBeatRequest,
    session: AuthenticatedSession,
) -> Any:
    tenant = session_tenant_id(session)
    subject = require_self_or_staff(session, req.subject)
    return service.grade_beat_check(
        manual_id=manual_id,
        tenant_id=tenant,
        beat_id=beat_id,
        selected_option=req.selected_option,
        subject=subject,
    )


@router.get("/{manual_id}/export/scorm")
def export_scorm(
    manual_id: str,
    session: StaffSession,
    title: str = "EdVidura Interactive Course",
) -> Response:
    tenant = session_tenant_id(session)
    data = service.export_scorm_package(
        manual_id=manual_id, tenant_id=tenant, title=title
    )
    return Response(
        content=data,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="edvidura_{manual_id}_scorm.zip"'
        },
    )


@router.get("/{manual_id}/export/epub")
def export_epub(
    manual_id: str,
    session: StaffSession,
    title: str = "EdVidura Digital Textbook",
) -> Response:
    tenant = session_tenant_id(session)
    html = service.export_epub_html_package(
        manual_id=manual_id, tenant_id=tenant, title=title
    )
    return Response(
        content=html,
        media_type="text/html",
        headers={
            "Content-Disposition": (
                f'attachment; filename="edvidura_{manual_id}.html"'
            )
        },
    )
