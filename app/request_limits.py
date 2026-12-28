"""Request body size limits (memory-exhaustion guard).

Several routes read uploads fully into memory (``await upload.read()``,
``await request.body()``). Enforce a hard cap centrally so no route can be
used to exhaust process memory with an oversized or endless body.

* ``Content-Length`` over the cap -> 413 before the app reads anything.
* Missing / lying ``Content-Length`` (chunked) -> the cap is enforced while the
  body streams, by raising ``HTTPException(413)`` from ``receive``. FastAPI
  re-raises ``HTTPException`` from body parsing unchanged, so this works for
  both declared body params and routes that call ``request.form()`` directly.

Limits (env-tunable):
  ``MAX_UPLOAD_BYTES``     multipart/form-data and binary bodies (default 64 MiB)
  ``MAX_JSON_BODY_BYTES``  everything else, incl. JSON and urlencoded (default 16 MiB)
"""
from __future__ import annotations

import os

from fastapi import HTTPException
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

DEFAULT_MAX_UPLOAD_BYTES = 64 * 1024 * 1024
DEFAULT_MAX_JSON_BYTES = 16 * 1024 * 1024

_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
_UPLOAD_CONTENT_TYPES = (
    "multipart/",
    "application/octet-stream",
    "application/pdf",
    "application/epub",
    "application/zip",
    "image/",
    "video/",
    "audio/",
)


def _env_int(name: str, default: int) -> int:
    raw = (os.getenv(name) or "").strip()
    try:
        value = int(raw) if raw else default
    except ValueError:
        return default
    return value if value > 0 else default


class BodySizeLimitMiddleware:
    """Pure-ASGI middleware: cap request bodies on unsafe methods."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        max_upload_bytes: int | None = None,
        max_json_bytes: int | None = None,
    ) -> None:
        self.app = app
        self.max_upload_bytes = max_upload_bytes or _env_int(
            "MAX_UPLOAD_BYTES", DEFAULT_MAX_UPLOAD_BYTES
        )
        self.max_json_bytes = max_json_bytes or _env_int(
            "MAX_JSON_BODY_BYTES", DEFAULT_MAX_JSON_BYTES
        )

    def _limit_for(self, content_type: str) -> int:
        ct = content_type.lower()
        if ct.startswith(_UPLOAD_CONTENT_TYPES):
            return self.max_upload_bytes
        return self.max_json_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("method", "GET") in _SAFE_METHODS:
            await self.app(scope, receive, send)
            return

        headers = {k: v for k, v in scope.get("headers", [])}
        content_type = headers.get(b"content-type", b"").decode("latin-1")
        limit = self._limit_for(content_type)

        declared = headers.get(b"content-length")
        if declared:
            try:
                too_big = int(declared) > limit
            except ValueError:
                too_big = False
            if too_big:
                response = JSONResponse(
                    {
                        "ok": False,
                        "data": None,
                        "error": {
                            "code": "payload_too_large",
                            "message": f"Request body exceeds {limit} bytes",
                        },
                    },
                    status_code=413,
                )
                await response(scope, receive, send)
                return

        received = 0

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Request body exceeds {limit} bytes",
                    )
            return message

        await self.app(scope, limited_receive, send)
