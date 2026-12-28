"""Uniform App API authorization helpers (instructor vs school-admin vs learner)."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from app.api.app_client.errors import AppApiError


def lti_context_id(session: dict[str, Any]) -> str:
    return str(session.get("lti_context_id") or "")


def is_instructor(session: dict[str, Any]) -> bool:
    return bool(session.get("is_instructor"))


def is_school_admin(session: dict[str, Any]) -> bool:
    return bool(session.get("is_school_admin"))


def is_staff(session: dict[str, Any]) -> bool:
    """Instructor or school admin. Prefer finer helpers when splitting privileges."""
    return is_instructor(session) or is_school_admin(session)


def require_staff(
    session: dict[str, Any], *, message: str = "Staff access required"
) -> None:
    if not is_staff(session):
        raise AppApiError(message, code="forbidden", status_code=403)


def require_school_admin(
    session: dict[str, Any], *, message: str = "School admin access required"
) -> None:
    if not is_school_admin(session):
        raise AppApiError(message, code="forbidden", status_code=403)


def session_class_id(session: dict[str, Any]) -> str | None:
    cid = str(session.get("class_id") or "").strip()
    return cid or None


def require_class_access(session: dict[str, Any], class_id: UUID | str) -> None:
    """School admins: any class in tenant. Instructors: session class only."""
    require_staff(session)
    if is_school_admin(session):
        return
    own = session_class_id(session)
    if own and str(class_id) == own:
        return
    raise AppApiError(
        "Teachers may only access their linked class",
        code="forbidden",
        status_code=403,
    )


def practice_journey_subject(
    session: dict[str, Any],
    requested: str | None,
    *,
    staff_may_override: bool = True,
) -> str:
    """Bind Practice Journey subject to the session; staff may inspect others."""
    own = str(session.get("subject") or "").strip()
    if not own:
        raise AppApiError(
            "Session subject required",
            code="unauthorized",
            status_code=401,
        )
    req = (requested or "").strip()
    if not req or req == own:
        return own
    if staff_may_override and is_staff(session):
        return req
    raise AppApiError(
        "Cannot act as another learner",
        code="forbidden",
        status_code=403,
    )


def caps(session: dict[str, Any]) -> dict[str, Any]:
    from app.modules.tenancy import attach_to_session, defaults_for_segment

    try:
        attach_to_session(session)
    except Exception:  # noqa: BLE001
        session.setdefault("segment", "school")
        session.setdefault(
            "capabilities",
            defaults_for_segment(session.get("segment") or "school"),
        )
    return session.get("capabilities") or defaults_for_segment(
        session.get("segment") or "school"
    )


def require_cap(session: dict[str, Any], key: str, *, message: str) -> None:
    from app.modules.tenancy import can

    if not can(caps(session), key):
        raise AppApiError(message, code="capability_denied", status_code=403)
