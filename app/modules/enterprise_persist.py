"""Minimal helpers for durable BF / enterprise Postgres writes under RLS.

Not a generic repository framework — thin wrappers around ``tenant_connection``
so feature modules do not open unscoped connections for tenant business data.

Backend selection
-----------------
- Production-like: Postgres required (no process-local business data).
- Development/test: prefer Postgres when reachable; otherwise callers may use
  ephemeral memory (still gated by ``require_ephemeral_bf`` semantics).

Error mapping
-------------
Database-unavailable / operational failures → HTTP 503 (``db_unavailable``).
Genuine unique / integrity conflicts → HTTP 409 (``conflict``) when requested.
Identifier-collision retries are explicit and limited; unrelated failures never retry.
Client responses never include SQL, DSNs, table names, or stack traces.
"""
from __future__ import annotations

import json
import logging
import uuid
from collections.abc import Callable
from typing import Any, Mapping, Sequence, TypeVar
from uuid import UUID

import psycopg
from psycopg import errors as pg_errors

from app import db
from app.api.app_client.errors import AppApiError

logger = logging.getLogger("edvidura.enterprise_persist")

T = TypeVar("T")

_ID_COLLISION_RETRIES = 5


def _tid(tenant_id: str | UUID) -> str:
    return str(tenant_id)


def new_resource_id() -> str:
    """Full UUID4 hex string (128-bit) for durable resource identifiers."""
    return uuid.uuid4().hex


def durable_available() -> bool:
    try:
        return bool(db.ping())
    except Exception:  # noqa: BLE001
        return False


def use_durable(*, feature: str) -> bool:
    """Return True to use Postgres. Raise 503 in production-like when DB is down."""
    from app.settings import get_settings

    if durable_available():
        return True
    if get_settings().is_production_like:
        raise AppApiError(
            f"{feature} requires durable tenant storage",
            code="feature_unavailable",
            status_code=503,
        )
    return False


def _constraint_name(exc: BaseException) -> str:
    diag = getattr(exc, "diag", None)
    name = getattr(diag, "constraint_name", None) if diag is not None else None
    return str(name or "")


def is_unique_violation(
    exc: BaseException, *, constraint_substr: str | None = None
) -> bool:
    if not isinstance(exc, pg_errors.UniqueViolation):
        return False
    if not constraint_substr:
        return True
    blob = f"{_constraint_name(exc)} {exc}".lower()
    return constraint_substr.lower() in blob


def map_db_error(
    exc: BaseException,
    *,
    feature: str,
    conflict_message: str = "Resource conflict",
) -> AppApiError:
    """Map psycopg errors to safe AppApiError responses (no SQL/secrets)."""
    if isinstance(exc, AppApiError):
        return exc

    if isinstance(exc, pg_errors.UniqueViolation):
        logger.warning(
            "enterprise_persist_conflict",
            extra={
                "feature": feature,
                "constraint": _constraint_name(exc),
            },
        )
        return AppApiError(
            conflict_message,
            code="conflict",
            status_code=409,
        )

    if isinstance(
        exc,
        (
            pg_errors.OperationalError,
            pg_errors.InterfaceError,
            pg_errors.ConnectionException,
            TimeoutError,
            OSError,
        ),
    ):
        logger.error(
            "enterprise_persist_unavailable",
            extra={"feature": feature, "exc_type": type(exc).__name__},
        )
        return AppApiError(
            f"{feature} persistence is temporarily unavailable",
            code="db_unavailable",
            status_code=503,
        )

    logger.error(
        "enterprise_persist_error",
        extra={"feature": feature, "exc_type": type(exc).__name__},
    )
    return AppApiError(
        f"{feature} persistence failed",
        code="db_error",
        status_code=503,
    )


def raise_mapped(
    exc: BaseException,
    *,
    feature: str,
    conflict_message: str = "Resource conflict",
) -> None:
    raise map_db_error(
        exc, feature=feature, conflict_message=conflict_message
    ) from exc


def execute_raw(
    tenant_id: str | UUID,
    sql: str,
    params: Sequence[Any] | None = None,
):
    """Execute under tenant RLS without mapping errors (for controlled retry loops)."""
    with db.tenant_connection(_tid(tenant_id)) as conn:
        return conn.execute(sql, params or ())


def execute(
    tenant_id: str | UUID,
    sql: str,
    params: Sequence[Any] | None = None,
    *,
    feature: str = "enterprise",
):
    try:
        return execute_raw(tenant_id, sql, params)
    except Exception as exc:  # noqa: BLE001
        raise_mapped(exc, feature=feature)


def execute_rowcount(
    tenant_id: str | UUID,
    sql: str,
    params: Sequence[Any] | None = None,
    *,
    feature: str = "enterprise",
) -> int:
    cur = execute(tenant_id, sql, params, feature=feature)
    return int(getattr(cur, "rowcount", 0) or 0)


def run_in_tenant_tx(
    tenant_id: str | UUID,
    work: Callable[[Any], T],
    *,
    feature: str = "enterprise",
) -> T:
    """Run ``work(conn)`` inside one tenant-scoped transaction; map failures safely."""
    try:
        with db.tenant_connection(_tid(tenant_id)) as conn:
            with conn.transaction():
                return work(conn)
    except Exception as exc:  # noqa: BLE001
        raise_mapped(exc, feature=feature)


def fetchone(
    tenant_id: str | UUID,
    sql: str,
    params: Sequence[Any] | None = None,
    *,
    feature: str = "enterprise",
) -> dict[str, Any] | None:
    try:
        with db.tenant_connection(_tid(tenant_id)) as conn:
            row = conn.execute(sql, params or ()).fetchone()
            return dict(row) if row else None
    except Exception as exc:  # noqa: BLE001
        raise_mapped(exc, feature=feature)


def fetchall(
    tenant_id: str | UUID,
    sql: str,
    params: Sequence[Any] | None = None,
    *,
    feature: str = "enterprise",
) -> list[dict[str, Any]]:
    try:
        with db.tenant_connection(_tid(tenant_id)) as conn:
            rows = conn.execute(sql, params or ()).fetchall()
            return [dict(r) for r in rows]
    except Exception as exc:  # noqa: BLE001
        raise_mapped(exc, feature=feature)


def insert_with_id_retry(
    *,
    feature: str,
    constraint_substr: str,
    mint_id: Callable[[], str],
    insert: Callable[[str], T],
    max_attempts: int = _ID_COLLISION_RETRIES,
) -> T:
    """Retry insert only when the unique violation matches the ID constraint."""
    last_exc: BaseException | None = None
    for attempt in range(1, max_attempts + 1):
        new_id = mint_id()
        try:
            return insert(new_id)
        except pg_errors.UniqueViolation as exc:
            last_exc = exc
            if not is_unique_violation(exc, constraint_substr=constraint_substr):
                raise_mapped(exc, feature=feature)
            logger.info(
                "enterprise_persist_id_collision_retry",
                extra={
                    "feature": feature,
                    "attempt": attempt,
                    "constraint": _constraint_name(exc),
                },
            )
            if attempt >= max_attempts:
                raise AppApiError(
                    f"{feature} could not allocate a unique identifier",
                    code="conflict",
                    status_code=409,
                ) from exc
        except AppApiError:
            raise
        except Exception as exc:  # noqa: BLE001
            # Never retry operational / unrelated failures.
            raise_mapped(exc, feature=feature)
    assert last_exc is not None
    raise_mapped(last_exc, feature=feature)
    raise AssertionError("unreachable")  # pragma: no cover


def dumps(value: Any) -> str:
    return json.dumps(value, default=str)


def as_json(value: Any) -> Any:
    if isinstance(value, Mapping):
        return dict(value)
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, (dict, list)) else value
        except Exception:  # noqa: BLE001
            return value
    return value
