"""Baseline security headers for browser responses."""
from __future__ import annotations

import os

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.settings import get_settings

_HSTS = "max-age=31536000; includeSubDomains"


def _frame_ancestors_policy() -> str | None:
    """Optional ``frame-ancestors`` allow-list for LMS embeds.

    Set ``FRAME_ANCESTORS`` (space-separated, e.g. ``'self' https://moodle.school.edu``)
    to stop arbitrary sites framing the app (clickjacking). Unset keeps the
    historical behaviour so existing Moodle embeds are not broken.
    """
    raw = (os.getenv("FRAME_ANCESTORS") or "").strip()
    return f"frame-ancestors {raw}" if raw else None


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add conservative headers without breaking LTI iframe embeds."""

    def __init__(self, app) -> None:
        super().__init__(app)
        settings = get_settings()
        # HSTS only where TLS is real: production-like env served over https.
        self._hsts = settings.is_production_like and settings.app_base_url.startswith(
            "https://"
        )
        self._frame_ancestors = _frame_ancestors_policy()

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        # LTI tools often run in LMS iframes — avoid frame-ancestors that break Moodle.
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=()",
        )
        response.headers.setdefault("X-Permitted-Cross-Domain-Policies", "none")
        if self._hsts:
            response.headers.setdefault("Strict-Transport-Security", _HSTS)
        if self._frame_ancestors:
            response.headers.setdefault("Content-Security-Policy", self._frame_ancestors)
        # Do not set X-Frame-Options: DENY — Moodle embeds require framing.
        path = request.url.path or ""
        if path.startswith(("/api/", "/admin", "/sales", "/ops", "/dev")):
            response.headers.setdefault("Cache-Control", "no-store")
        return response
