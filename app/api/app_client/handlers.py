"""Keep /api/v1/app and /api/v1/auth errors on the client envelope."""
from __future__ import annotations

import logging

from fastapi import HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.app_client.envelope import fail

logger = logging.getLogger("edvidura.app_api")

_APP_PREFIXES = ("/api/v1/app", "/api/v1/auth")


def is_app_api(request: Request) -> bool:
    path = request.url.path or ""
    return path.startswith(_APP_PREFIXES)


def _validation_message(exc: RequestValidationError) -> str:
    errors = exc.errors()
    if not errors:
        return "Request validation failed"
    first = errors[0]
    loc = ".".join(str(part) for part in first.get("loc", []) if part != "body")
    msg = str(first.get("msg") or "invalid")
    return f"{loc}: {msg}" if loc else msg


def _public_validation_errors(exc: RequestValidationError) -> list[dict[str, object]]:
    published: list[dict[str, object]] = []
    for err in exc.errors()[:8]:
        published.append(
            {
                "loc": [str(part) for part in err.get("loc", [])],
                "msg": str(err.get("msg") or ""),
                "type": str(err.get("type") or ""),
            }
        )
    return published


def _default_validation(exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={"detail": jsonable_encoder(exc.errors())},
    )


def _default_http(exc: HTTPException) -> JSONResponse:
    headers = getattr(exc, "headers", None)
    return JSONResponse(
        {"detail": jsonable_encoder(exc.detail)},
        status_code=exc.status_code,
        headers=headers,
    )


def _http_code(status_code: int) -> str:
    return {
        400: "bad_request",
        401: "auth_required",
        403: "forbidden",
        404: "not_found",
        409: "conflict",
        422: "validation_error",
        429: "rate_limited",
    }.get(status_code, "http_error")


async def request_validation_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    if not is_app_api(request):
        return _default_validation(exc)
    return fail(
        _validation_message(exc),
        code="validation_error",
        status_code=422,
        details=_public_validation_errors(exc),
    )


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    if not is_app_api(request):
        return _default_http(exc)
    detail = exc.detail
    message = detail if isinstance(detail, str) and detail else "Request failed"
    return fail(message, code=_http_code(exc.status_code), status_code=exc.status_code)


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    if not is_app_api(request):
        raise exc
    logger.exception("app api failure path=%s", request.url.path)
    return fail(
        "Something went wrong",
        code="internal_error",
        status_code=500,
    )
