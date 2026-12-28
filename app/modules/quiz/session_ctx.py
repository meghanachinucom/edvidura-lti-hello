"""Portable launch/quiz session context store (memory cache + Postgres).

Inject ``cache_get`` / ``cache_set`` to avoid coupling to EdVidura's LAUNCH_CACHE
when reusing in another project.
"""
from __future__ import annotations

import hashlib
from typing import Any, Callable
from uuid import uuid4

from app import db

CTX_PREFIX = "quizctx:"
# Must outlive the signed session cookie (Starlette SessionMiddleware default
# max_age, 14 days), which also carries quiz_token.
REVOCATION_TTL_SEC = 14 * 24 * 3600

CacheGet = Callable[[str], Any]
CacheSet = Callable[..., None]


def store_context(
    data: dict[str, Any],
    *,
    ttl_sec: int = 3600,
    cache_set: CacheSet | None = None,
    token: str | None = None,
) -> str:
    tok = (token or uuid4().hex).strip() or uuid4().hex
    payload = {**dict(data), "quiz_token": tok}
    if cache_set is not None:
        try:
            cache_set(f"{CTX_PREFIX}{tok}", payload, exp=ttl_sec)
        except TypeError:
            cache_set(f"{CTX_PREFIX}{tok}", payload)
    try:
        db.save_quiz_context(tok, payload, ttl_sec=ttl_sec)
    except Exception:  # noqa: BLE001
        pass
    return tok


def load_context(
    token: str | None,
    *,
    cache_get: CacheGet | None = None,
    cache_set: CacheSet | None = None,
    ttl_sec: int = 3600,
) -> dict[str, Any] | None:
    if not token:
        return None
    if is_revoked(token):
        return None
    key = f"{CTX_PREFIX}{token}"
    if cache_get is not None:
        data = cache_get(key)
        if isinstance(data, dict):
            return dict(data)
    try:
        data = db.get_quiz_context(token)
    except Exception:  # noqa: BLE001
        return None
    if isinstance(data, dict):
        if cache_set is not None:
            try:
                cache_set(key, data, exp=ttl_sec)
            except TypeError:
                cache_set(key, data)
        return dict(data)
    return None


def persist_context(
    token: str,
    data: dict[str, Any],
    *,
    ttl_sec: int = 3600,
    cache_set: CacheSet | None = None,
) -> None:
    payload = {**dict(data), "quiz_token": token}
    if cache_set is not None:
        try:
            cache_set(f"{CTX_PREFIX}{token}", payload, exp=ttl_sec)
        except TypeError:
            cache_set(f"{CTX_PREFIX}{token}", payload)
    try:
        db.save_quiz_context(token, payload, ttl_sec=ttl_sec)
    except Exception:  # noqa: BLE001
        pass


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def is_revoked(token: str | None) -> bool:
    """True when the token was revoked.

    Production-like environments fail closed when the revocation store is
    unreachable; DB-less local/test runs have no store and fail open.
    """
    tok = (token or "").strip()
    if not tok:
        return False
    try:
        return db.is_session_token_revoked(_token_hash(tok))
    except Exception:  # noqa: BLE001
        from app.settings import get_settings

        return get_settings().is_production_like


def revoke_context(
    token: str | None,
    *,
    cache_get: CacheGet | None = None,
    cache_set: CacheSet | None = None,
    trusted: bool = False,
) -> bool:
    """Revoke a learner token server-side. Idempotent.

    Untrusted (client-presented) tokens are only recorded when they resolve to
    a live context, so arbitrary strings cannot grow the revocation set.
    ``trusted`` is for tokens read from the signed session cookie.
    Raises when the revocation cannot be persisted.
    """
    tok = (token or "").strip()
    if not tok:
        return False
    key = f"{CTX_PREFIX}{tok}"
    ctx: Any = None
    if cache_get is not None:
        try:
            ctx = cache_get(key)
        except Exception:  # noqa: BLE001
            ctx = None
    if not isinstance(ctx, dict):
        try:
            ctx = db.get_quiz_context(tok)
        except Exception:  # noqa: BLE001
            ctx = None
    if not isinstance(ctx, dict) and not trusted:
        return False

    db.revoke_session_token(_token_hash(tok), ttl_sec=REVOCATION_TTL_SEC)

    if cache_set is not None:
        try:
            cache_set(key, None)
        except Exception:  # noqa: BLE001
            pass
    tenant_id = str((ctx or {}).get("tenant_id") or "") if isinstance(ctx, dict) else ""
    if tenant_id:
        try:
            db.delete_quiz_context(tok, tenant_id=tenant_id)
        except Exception:  # noqa: BLE001
            pass
    return True


__all__ = [
    "CTX_PREFIX",
    "REVOCATION_TTL_SEC",
    "is_revoked",
    "load_context",
    "persist_context",
    "revoke_context",
    "store_context",
]
