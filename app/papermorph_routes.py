"""Teacher studio: a full chapter PDF in, a Papermorph chapter and video out."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, File, UploadFile
from app.api.app_client.auth import LearnerSession
from app.api.app_client.envelope import ok
from app.api.app_client.errors import AppApiError
from app.modules.papermorph import chapter_status, export_video, generate_chapter_from_pdf
from app.modules.papermorph.service import StudioError

router = APIRouter(prefix="/api/v1/app/studio", tags=["Papermorph studio"])


def _staff(session: dict[str, Any]) -> None:
    if not (session.get("is_instructor") or session.get("is_school_admin")):
        raise AppApiError("Only a teacher can generate a lesson video.", code="forbidden", status_code=403)


def _call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except StudioError as exc:
        raise AppApiError(str(exc), code="studio_error", status_code=400) from exc


@router.post("/chapters/from-pdf")
def create_chapter_from_pdf(session: LearnerSession, upload: UploadFile = File(...)):
    _staff(session)
    name = upload.filename or "chapter.pdf"
    raw = upload.file.read()
    return ok(_call(generate_chapter_from_pdf, raw, filename=name))


@router.post("/chapters/{slug}/video")
def create_video(slug: str, session: LearnerSession):
    _staff(session)
    return ok(_call(export_video, slug))


@router.get("/chapters/{slug}")
def read_chapter(slug: str, session: LearnerSession):
    _staff(session)
    return ok(_call(chapter_status, slug))
