"""Authenticated, tenant-scoped delivery of teacher uploads.

Uploads are written under ``app/static/uploads/<tenant_id>/...``. The public
``/static`` mount used to serve them to anyone who knew (or guessed) the URL,
across tenants. This route is registered before that mount, so
``/static/uploads/...`` now requires a launched session that belongs to the same
tenant (or an ops principal). Existing stored URLs keep working for signed-in users.
"""
from __future__ import annotations

from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse

from app.admin_auth import resolve_ops_principal
from app.security_boot import path_is_under
from app.settings import get_settings

router = APIRouter(include_in_schema=False)

UPLOAD_ROOT = Path(__file__).resolve().parent / "static" / "uploads"

# Allow-list only the types teachers can upload; never serve html/svg/js from here.
_MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".mp4": "video/mp4",
    ".m4v": "video/x-m4v",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
}


def _not_found() -> JSONResponse:
    return JSONResponse(
        {"ok": False, "data": None, "error": {"code": "not_found", "message": "Not found"}},
        status_code=404,
    )


def _caller_tenant(request: Request) -> tuple[str | None, bool]:
    """Return ``(tenant_id, is_ops)`` for the caller, or ``(None, False)``."""
    from app.api.app_client.auth import extract_app_token
    from app.quiz_routes import load_quiz_context, resolve_quiz_session

    if resolve_ops_principal(
        request,
        authorization=request.headers.get("authorization"),
        x_admin_key=request.headers.get("x-admin-key"),
    ):
        return None, True

    settings = get_settings()
    tok = extract_app_token(
        request,
        authorization=request.headers.get("authorization"),
        x_token=request.headers.get("x-edvidura-token"),
        token_q=request.query_params.get("token"),
        # Tokens in URLs leak via logs/Referer: dev only, same rule as require_learner.
        allow_query_token=not settings.is_production_like,
    )
    session = resolve_quiz_session(request, token=tok) if tok else None
    if not session and tok:
        session = load_quiz_context(tok)
    if session and session.get("tenant_id") and session.get("subject"):
        return str(session["tenant_id"]), False
    return None, False


@router.api_route("/static/uploads/{tenant_id}/{file_path:path}", methods=["GET", "HEAD"])
def serve_upload(tenant_id: str, file_path: str, request: Request):
    try:
        tenant_key = str(UUID(tenant_id))
    except ValueError:
        return _not_found()

    caller_tenant, is_ops = _caller_tenant(request)
    if caller_tenant is None and not is_ops:
        return JSONResponse(
            {
                "ok": False,
                "data": None,
                "error": {"code": "auth_required", "message": "Sign in to open this file"},
            },
            status_code=401,
        )
    if not is_ops and caller_tenant.lower() != tenant_key.lower():
        # 404, not 403: do not confirm that another tenant's file exists.
        return _not_found()

    media_type = _MEDIA_TYPES.get(Path(file_path).suffix.lower())
    if media_type is None:
        return _not_found()

    base = UPLOAD_ROOT / tenant_id
    target = (base / file_path).resolve()
    if not path_is_under(target, base) or not target.is_file():
        return _not_found()

    return FileResponse(
        target,
        media_type=media_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=300",
            "Content-Disposition": "inline",
        },
    )
