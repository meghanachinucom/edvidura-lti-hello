"""Cross-site request guard for cookie-authenticated, state-changing requests.

The session cookie is ``SameSite=None`` on https (required so the tool works
inside Moodle iframes). That means a third-party page can make a victim's
browser send an authenticated POST. Browsers always attach ``Origin`` to
cross-site unsafe requests, so we verify it.

Applies only when ALL of these hold:
  * the method is unsafe (POST/PUT/PATCH/DELETE)
  * the request carries the session cookie (ambient credential)
  * no explicit credential header is present (Authorization, X-Admin-Key,
    X-EdVidura-Token) — those cannot be forged cross-site without CORS
  * the path is not an LMS-initiated endpoint (``/lti/login``, ``/lti/launch``)
    or a signed server-to-server webhook (``/webhooks/``)

A request is allowed when ``Origin`` (or, if absent, ``Referer``) matches the
request ``Host``, ``APP_BASE_URL``, ``FRONTEND_ORIGIN`` or ``CSRF_TRUSTED_ORIGINS``.
Requests with neither header are allowed (non-browser clients; browsers always
send ``Origin`` on cross-site unsafe requests).
"""
from __future__ import annotations

import os
import re
from urllib.parse import urlparse

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.settings import get_settings

_UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_EXEMPT_PREFIXES = ("/lti/login", "/lti/launch", "/webhooks/")
_CREDENTIAL_HEADERS = (b"authorization", b"x-admin-key", b"x-edvidura-token")
_SESSION_COOKIE = re.compile(r"(?:^|;\s*)session=")


def _netloc(value: str | None) -> str | None:
    """Return lower-cased ``host[:port]`` for an origin / URL, else None."""
    raw = (value or "").strip()
    if not raw or raw.lower() == "null":
        return None
    try:
        parsed = urlparse(raw if "://" in raw else f"//{raw}")
    except ValueError:
        return None
    host = (parsed.hostname or "").lower()
    if not host:
        return None
    try:
        port = parsed.port
    except ValueError:
        return None
    return f"{host}:{port}" if port else host


def _configured_netlocs() -> set[str]:
    s = get_settings()
    out: set[str] = set()
    for candidate in (s.app_base_url, s.frontend_origin):
        n = _netloc(candidate)
        if n:
            out.add(n)
    for extra in (os.getenv("CSRF_TRUSTED_ORIGINS") or "").split(","):
        n = _netloc(extra)
        if n:
            out.add(n)
    if not s.is_production_like:
        out.update({"localhost:3000", "127.0.0.1:3000", "localhost:8000", "127.0.0.1:8000"})
    return out


def _strip_default_port(netloc: str | None) -> str | None:
    if netloc is None:
        return None
    for suffix in (":443", ":80"):
        if netloc.endswith(suffix):
            return netloc[: -len(suffix)]
    return netloc


class CsrfOriginGuardMiddleware:
    """Pure-ASGI Origin/Referer verification for cookie-authenticated writes."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("method", "GET") not in _UNSAFE_METHODS:
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "") or ""
        if path.startswith(_EXEMPT_PREFIXES):
            await self.app(scope, receive, send)
            return

        headers = {k.lower(): v for k, v in scope.get("headers", [])}
        if any(h in headers for h in _CREDENTIAL_HEADERS):
            await self.app(scope, receive, send)
            return
        cookie = headers.get(b"cookie", b"").decode("latin-1")
        if not _SESSION_COOKIE.search(cookie):
            await self.app(scope, receive, send)
            return

        origin = headers.get(b"origin")
        referer = headers.get(b"referer")
        if origin is None and referer is None:
            await self.app(scope, receive, send)
            return

        # Origin wins when present; an untrusted Origin is never rescued by Referer.
        source = (origin if origin is not None else referer or b"").decode("latin-1")
        candidate = _strip_default_port(_netloc(source))

        trusted = {_strip_default_port(n) for n in _configured_netlocs()}
        host = _strip_default_port(_netloc(headers.get(b"host", b"").decode("latin-1")))
        if host:
            trusted.add(host)

        if candidate and candidate in trusted:
            await self.app(scope, receive, send)
            return

        response = JSONResponse(
            {
                "ok": False,
                "data": None,
                "error": {
                    "code": "csrf_origin",
                    "message": "Cross-site request blocked: untrusted Origin/Referer",
                },
            },
            status_code=403,
        )
        await response(scope, receive, send)
