"""Shared auth dependencies for enterprise / Lego / BF feature routers.

These routers historically shipped without auth. All of them must require an
authenticated App session; privileged writes additionally require staff.
Learner-accessible endpoints must still enforce ownership and tenant checks.

Process-local BF stores
-----------------------
Many Lego/BF features still use in-process memory. That is **not durable** and
is **not multi-worker / multi-replica safe**.

In **production-like** environments (``production``, ``prod``, ``staging``,
``stage``, and unknown aliases that fail closed to production) process-local
BF operations **always** fail closed with HTTP 503. There is **no** production
escape hatch: environment variables cannot re-enable in-memory BF stores on
live deploys. Durable tenant-isolated persistence is required first.

In development/test only, process-local stores remain available so local demos
and suites can run without a full durable backend.

Demo seed records load only when ``demo_seeds_enabled()`` is true (non
production-like). They never load in staging/production.
"""
from __future__ import annotations

from typing import Annotated, Any

from fastapi import Depends

from app.api.app_client.auth import require_learner
from app.api.app_client.authz import is_staff, require_school_admin, require_staff
from app.api.app_client.errors import AppApiError

# Demo seed data for BF in-memory stores is scoped to this tenant so suite
# staff sessions (tests/_enterprise_auth_client.py) still see seeded records
# in development/test only.
DEMO_SUITE_TENANT = "11111111-1111-1111-1111-111111111111"


def require_staff_session(
    session: Annotated[dict[str, Any], Depends(require_learner)],
) -> dict[str, Any]:
    require_staff(session)
    return session


def require_admin_session(
    session: Annotated[dict[str, Any], Depends(require_learner)],
) -> dict[str, Any]:
    require_school_admin(session)
    return session


def session_tenant_id(session: dict[str, Any]) -> str:
    tid = str(session.get("tenant_id") or "").strip()
    if not tid:
        raise AppApiError(
            "Session tenant required",
            code="unauthorized",
            status_code=401,
        )
    return tid


def session_subject(session: dict[str, Any]) -> str:
    sub = str(session.get("subject") or "").strip()
    if not sub:
        raise AppApiError(
            "Session subject required",
            code="unauthorized",
            status_code=401,
        )
    return sub


def require_self_or_staff(
    session: dict[str, Any],
    requested: str | None,
    *,
    message: str = "Cannot act as another learner",
) -> str:
    """Return the effective subject: own subject, or staff-requested override."""
    own = session_subject(session)
    req = (requested or "").strip()
    if not req or req == own:
        return own
    if is_staff(session):
        return req
    raise AppApiError(message, code="forbidden", status_code=403)


def resource_key(tenant_id: str, resource_id: str) -> tuple[str, str]:
    """Composite store key — prevents cross-tenant id collisions."""
    return (str(tenant_id), str(resource_id))


def learner_store_key(tenant_id: str, subject: str) -> tuple[str, str]:
    """Composite key for per-learner process-local state."""
    return (str(tenant_id), str(subject))


def demo_seeds_enabled() -> bool:
    """True only outside production-like environments."""
    from app.settings import get_settings

    return not get_settings().is_production_like


def ephemeral_opt_in_requested() -> bool:
    """Legacy opt-in flag — ignored for allowing BF in production-like envs."""
    import os

    return os.getenv("ENTERPRISE_EPHEMERAL_BF_ENABLED", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def ephemeral_bf_allowed() -> bool:
    """Process-local BF stores: allowed only outside production-like envs.

    Production/staging (and aliases that resolve to them) are always fail-closed.
    Opt-in env vars do **not** re-enable memory stores on live deploys — they
    cannot prove single-process / single-replica operation.
    """
    from app.settings import get_settings

    return not get_settings().is_production_like


def require_ephemeral_bf(feature: str) -> None:
    """Fail closed when durable storage is required but only memory exists."""
    if ephemeral_bf_allowed():
        return
    raise AppApiError(
        (
            f"{feature} uses process-local storage and is disabled in "
            "production-like environments until durable tenant-isolated "
            "persistence is enabled. There is no production escape hatch."
        ),
        code="feature_unavailable",
        status_code=503,
    )


AuthenticatedSession = Annotated[dict[str, Any], Depends(require_learner)]
StaffSession = Annotated[dict[str, Any], Depends(require_staff_session)]
AdminSession = Annotated[dict[str, Any], Depends(require_admin_session)]
