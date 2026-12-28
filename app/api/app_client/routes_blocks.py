"""Lego blocks (sellable capabilities) for the signed-in tenant."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.app_client.auth import LearnerSession
from app.api.app_client.authz import is_school_admin, require_school_admin, require_staff
from app.api.app_client.envelope import json_safe, ok
from app.api.app_client.errors import AppApiError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/app", tags=["Lego Blocks"])


class BlocksChangeIn(BaseModel):
    enable: list[str] = Field(default_factory=list, max_length=64)
    disable: list[str] = Field(default_factory=list, max_length=64)


def _view(session: dict[str, Any]) -> dict[str, Any]:
    from app.modules.tenancy import profile_for_tenant, tenant_block_view

    profile = profile_for_tenant(session["tenant_id"])
    view = tenant_block_view(
        profile.get("enabled_blocks"),
        profile.get("capabilities"),
        include_internal=is_school_admin(session),
    )
    view["segment"] = profile.get("segment")
    view["can_manage"] = is_school_admin(session)
    return view


@router.get("/blocks")
def app_blocks(session: LearnerSession) -> Any:
    """Catalog annotated with this institution's enabled / active blocks.

    Staff only (instructors and school admins). School admins also receive roadmap
    detail (track, build queue, notes) and preset coverage, and ``can_manage``.
    """
    require_staff(session, message="Staff access required")
    return ok(json_safe(_view(session)))


@router.patch("/blocks")
def app_blocks_change(payload: BlocksChangeIn, session: LearnerSession) -> Any:
    """School admin adds / removes blocks for their own institution.

    The tenant always comes from the session — never from the request body.
    Only live/thin blocks can be added; dependencies are pulled in automatically
    and a block another selected block depends on cannot be removed.
    """
    require_school_admin(session)
    if not payload.enable and not payload.disable:
        raise AppApiError(
            "Provide at least one block to enable or disable",
            code="validation_error",
            status_code=400,
        )
    from app.modules.tenancy import change_tenant_blocks

    try:
        merged = change_tenant_blocks(
            session["tenant_id"], enable=payload.enable, disable=payload.disable
        )
    except ValueError as exc:
        raise AppApiError(str(exc), code="validation_error", status_code=400) from exc
    except LookupError as exc:
        raise AppApiError(str(exc), code="not_found", status_code=404) from exc

    logger.info(
        "tenant blocks changed tenant=%s by=%s added=%s removed=%s",
        session["tenant_id"],
        session.get("subject"),
        merged["added"],
        merged["removed"],
    )
    data = _view(session)
    data["changed"] = {
        "added": merged["added"],
        "removed": merged["removed"],
        "warnings": merged["warnings"],
    }
    return ok(json_safe(data))
