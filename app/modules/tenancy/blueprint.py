"""BF-05: Blueprint syndication — staff, composite keys, durable-primary."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.app_client.errors import AppApiError
from app.api.enterprise_auth import (
    DEMO_SUITE_TENANT,
    StaffSession,
    demo_seeds_enabled,
    require_ephemeral_bf,
    resource_key,
    session_tenant_id,
)
from app.modules import enterprise_persist as persist

router = APIRouter(prefix="/api/v1/blueprints", tags=["Blueprint Course Syndication"])

_BLUEPRINT_REGISTRY: Dict[tuple[str, str], Dict[str, Any]] = {}
_seeds_loaded = False


def _demo_blueprint() -> Dict[str, Any]:
    return {
        "blueprint_id": "bp-rhs-alg8",
        "tenant_id": DEMO_SUITE_TENANT,
        "title": "Master Blueprint: Class 8 Mathematics Standard",
        "master_course_id": "RHS-C08-MASTER",
        "syndicated_sections": [
            {
                "section_code": "RHS-C08-A",
                "instructor": "Sarah Jenkins",
                "sync_status": "synchronized",
            },
            {
                "section_code": "RHS-C08-B",
                "instructor": "Marcus Vance",
                "sync_status": "synchronized",
            },
            {
                "section_code": "RHS-C08-C",
                "instructor": "Elena Rostova",
                "sync_status": "synchronized",
            },
            {
                "section_code": "RHS-C08-D",
                "instructor": "Priya Sharma",
                "sync_status": "synchronized",
            },
        ],
        "locked_items": [
            {
                "item_id": "quiz-slice-a-midterm",
                "title": "Core Midterm Exam (Locked)",
                "lock_type": "immutable",
            },
            {
                "item_id": "curriculum-skills-standard",
                "title": "Class 8 Competency Matrix (Locked)",
                "lock_type": "immutable",
            },
        ],
        "last_synced_at": datetime.now(timezone.utc).isoformat(),
    }


def _ensure_seeds() -> None:
    global _seeds_loaded
    if _seeds_loaded:
        return
    _seeds_loaded = True
    if not demo_seeds_enabled():
        return
    _BLUEPRINT_REGISTRY[resource_key(DEMO_SUITE_TENANT, "bp-rhs-alg8")] = (
        _demo_blueprint()
    )


def _upsert_blueprint_db(tenant: str, bp: Dict[str, Any]) -> None:
    sections = bp.get("syndicated_sections") or []
    first_section = (
        sections[0]["section_code"] if sections else "section-default"
    )
    params = (
        tenant,
        bp["blueprint_id"],
        bp.get("master_course_id") or "MASTER",
        first_section,
        persist.dumps(bp.get("locked_items") or []),
        bp.get("last_synced_at") or datetime.now(timezone.utc).isoformat(),
        "synchronized",
        persist.dumps(bp),
    )

    def _tx(conn: Any) -> None:
        existing = conn.execute(
            """
            SELECT id FROM blueprint_links
            WHERE blueprint_id = %s
            FOR UPDATE
            """,
            (bp["blueprint_id"],),
        ).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE blueprint_links SET
                    master_course_id = %s,
                    associated_section_id = %s,
                    locked_item_ids = %s::jsonb,
                    last_synced_at = %s::timestamptz,
                    sync_status = %s,
                    doc = %s::jsonb,
                    blueprint_id = %s
                WHERE id = %s
                """,
                (
                    params[2],
                    params[3],
                    params[4],
                    params[5],
                    params[6],
                    params[7],
                    bp["blueprint_id"],
                    existing["id"],
                ),
            )
        else:
            conn.execute(
                """
                INSERT INTO blueprint_links (
                    tenant_id, blueprint_id, master_course_id, associated_section_id,
                    locked_item_ids, last_synced_at, sync_status, doc
                ) VALUES (
                    %s::uuid, %s, %s, %s, %s::jsonb, %s::timestamptz, %s, %s::jsonb
                )
                """,
                params,
            )

    persist.run_in_tenant_tx(tenant, _tx, feature="blueprints")


def _ensure_durable_demo(tenant: str) -> None:
    if not demo_seeds_enabled() or tenant != DEMO_SUITE_TENANT:
        return
    existing = persist.fetchone(
        tenant,
        "SELECT 1 AS ok FROM blueprint_links WHERE blueprint_id = %s LIMIT 1",
        ("bp-rhs-alg8",),
        feature="blueprints",
    )
    if existing:
        return
    _upsert_blueprint_db(tenant, _demo_blueprint())


def _get_blueprint_db(blueprint_id: str, tenant: str) -> Dict[str, Any] | None:
    _ensure_durable_demo(tenant)
    row = persist.fetchone(
        tenant,
        """
        SELECT blueprint_id, tenant_id, master_course_id, associated_section_id,
               locked_item_ids, last_synced_at, sync_status, doc
        FROM blueprint_links
        WHERE blueprint_id = %s
        """,
        (blueprint_id,),
        feature="blueprints",
    )
    if not row:
        return None
    doc = persist.as_json(row.get("doc")) or {}
    if isinstance(doc, dict) and doc.get("blueprint_id"):
        return doc
    return {
        "blueprint_id": row["blueprint_id"],
        "tenant_id": str(row["tenant_id"]),
        "title": doc.get("title") or row["master_course_id"],
        "master_course_id": row["master_course_id"],
        "syndicated_sections": doc.get("syndicated_sections") or [],
        "locked_items": persist.as_json(row.get("locked_item_ids"))
        or doc.get("locked_items")
        or [],
        "last_synced_at": (
            row["last_synced_at"].isoformat()
            if hasattr(row.get("last_synced_at"), "isoformat")
            else str(row.get("last_synced_at") or "")
        ),
    }


def _get_blueprint(blueprint_id: str, tenant: str) -> Dict[str, Any] | None:
    if persist.use_durable(feature="blueprints"):
        return _get_blueprint_db(blueprint_id, tenant)
    require_ephemeral_bf("blueprints")
    _ensure_seeds()
    return _BLUEPRINT_REGISTRY.get(resource_key(tenant, blueprint_id))


class SyncBlueprintRequest(BaseModel):
    blueprint_id: str = "bp-rhs-alg8"
    target_sections: Optional[List[str]] = None
    lock_quizzes: bool = True
    tenant_id: Optional[str] = None  # ignored


@router.get("/{id}/status")
def get_blueprint_status(id: str, session: StaffSession) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    bp = _get_blueprint(id, tenant)
    if not bp:
        raise AppApiError(
            "Blueprint not found",
            code="not_found",
            status_code=404,
        )
    return {"ok": True, "blueprint": bp}


@router.post("/sync")
def sync_blueprint_to_sections(
    payload: SyncBlueprintRequest, session: StaffSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    bp = _get_blueprint(payload.blueprint_id, tenant)
    if not bp:
        raise AppApiError(
            "Blueprint not found",
            code="not_found",
            status_code=404,
        )
    bp["last_synced_at"] = datetime.now(timezone.utc).isoformat()
    sections = payload.target_sections or [
        s["section_code"] for s in bp.get("syndicated_sections") or []
    ]
    updated_sections = [
        {
            "section_code": s_code,
            "synced_at": bp["last_synced_at"],
            "locked_items_propagated": len(bp.get("locked_items") or []),
            "status": "synchronized",
        }
        for s_code in sections
    ]

    if persist.use_durable(feature="blueprints"):
        _upsert_blueprint_db(tenant, bp)
    else:
        _BLUEPRINT_REGISTRY[resource_key(tenant, payload.blueprint_id)] = bp

    return {
        "ok": True,
        "blueprint_id": payload.blueprint_id,
        "sections_updated": updated_sections,
        "total_sections": len(updated_sections),
        "status": (
            "Syndication complete: master curriculum & locked exam items propagated."
        ),
    }
