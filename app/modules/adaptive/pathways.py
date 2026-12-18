"""BF-03: Adaptive Learning Pathways Service & Router.

Durable: ``mastery_paths`` + ``adaptive_student_scores`` (tenant RLS).
Process-local stores are ephemeral-only (never production).

Authz
-----
- ``POST /mastery-path`` — staff; tenant from session.
- ``POST /student-score`` — staff any; learner self only.
- ``GET /student-route/{student_id}`` — staff any; learner self only.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.app_client.errors import AppApiError
from app.api.enterprise_auth import (
    AuthenticatedSession,
    DEMO_SUITE_TENANT,
    StaffSession,
    demo_seeds_enabled,
    require_ephemeral_bf,
    require_self_or_staff,
    resource_key,
    session_tenant_id,
)
from app.modules import enterprise_persist as persist

router = APIRouter(prefix="/api/v1/adaptive", tags=["Adaptive Learning Pathways"])

# Ephemeral only — never used in production-like environments.
_MEM_PATHS: Dict[tuple[str, str], Dict[str, Any]] = {}
_STUDENT_SCORES: Dict[str, Dict[str, float]] = {}
_seeds_loaded = False


def _demo_path() -> Dict[str, Any]:
    return {
        "id": "33333333-0003-0003-0003-000000000001",
        "tenant_id": DEMO_SUITE_TENANT,
        "course_id": "RHS-C08",
        "module_id": "mod-algebra-linear",
        "threshold_support": 60,
        "threshold_enrichment": 85,
        "support_branch": {
            "track": "Support",
            "name": "Foundations & Balance Modeling",
            "resources": [
                {
                    "type": "book",
                    "id": "de7900fd-488b-4740-bf7e-7a11b3475cd6",
                    "title": "Algebra I Ch. 1: Balance Model Basics",
                },
                {
                    "type": "tutor",
                    "topic": "Solving One-Step Equations",
                    "label": "Ask Vidura Guided Remediation",
                },
            ],
        },
        "core_branch": {
            "track": "Core",
            "name": "Linear Equations & Multi-Step Isolation",
            "resources": [
                {
                    "type": "book",
                    "id": "de7900fd-488b-4740-bf7e-7a11b3475cd6",
                    "title": "Algebra I Ch. 2: Two-Step Equations",
                },
                {
                    "type": "reel",
                    "id": "reel-linear-1",
                    "title": "Concept Reel: Multi-Step Isolation",
                },
            ],
        },
        "enrichment_branch": {
            "track": "Enrichment",
            "name": "Advanced Cartesian & Applied Modeling",
            "resources": [
                {
                    "type": "lab",
                    "id": "xr-cartesian-3d",
                    "title": "Cartesian 3D Spatial Simulator",
                },
                {
                    "type": "challenge",
                    "title": "Real-World Multi-Variable Word Problems",
                },
            ],
        },
    }


def _ensure_seeds() -> None:
    global _seeds_loaded
    if _seeds_loaded:
        return
    _seeds_loaded = True
    if not demo_seeds_enabled():
        return
    _MEM_PATHS[resource_key(DEMO_SUITE_TENANT, "mod-algebra-linear")] = _demo_path()
    _STUDENT_SCORES[DEMO_SUITE_TENANT] = {
        "6": 88.0,
        "student-2": 55.0,
        "student-3": 74.0,
    }


def _ensure_durable_demo_seeds(tenant: str) -> None:
    """Idempotent demo upsert for development when durable path is active."""
    if not demo_seeds_enabled() or tenant != DEMO_SUITE_TENANT:
        return
    path = _demo_path()
    # Catch PK or (tenant, module) conflicts without failing the request.
    persist.execute(
        tenant,
        """
        INSERT INTO mastery_paths (
            id, tenant_id, course_id, module_id, threshold_support,
            threshold_enrichment, support_branch, core_branch, enrichment_branch
        ) VALUES (
            gen_random_uuid(), %s::uuid, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb
        )
        ON CONFLICT DO NOTHING
        """,
        (
            tenant,
            path["course_id"],
            path["module_id"],
            path["threshold_support"],
            path["threshold_enrichment"],
            persist.dumps(path["support_branch"]),
            persist.dumps(path["core_branch"]),
            persist.dumps(path["enrichment_branch"]),
        ),
        feature="adaptive pathways",
    )
    for sid, score in (("6", 88.0), ("student-2", 55.0), ("student-3", 74.0)):
        persist.execute(
            tenant,
            """
            INSERT INTO adaptive_student_scores (tenant_id, student_id, score)
            VALUES (%s::uuid, %s, %s)
            ON CONFLICT DO NOTHING
            """,
            (tenant, sid, score),
            feature="adaptive pathways",
        )


def _row_to_path(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": str(row["id"]),
        "tenant_id": str(row["tenant_id"]),
        "course_id": row["course_id"],
        "module_id": row["module_id"],
        "threshold_support": int(row.get("threshold_support") or 60),
        "threshold_enrichment": int(row.get("threshold_enrichment") or 85),
        "support_branch": persist.as_json(row.get("support_branch")) or {},
        "core_branch": persist.as_json(row.get("core_branch")) or {},
        "enrichment_branch": persist.as_json(row.get("enrichment_branch")) or {},
    }


def _path_for_tenant_db(module_id: str, tenant: str) -> Dict[str, Any] | None:
    _ensure_durable_demo_seeds(tenant)
    row = persist.fetchone(
        tenant,
        """
        SELECT id, tenant_id, course_id, module_id, threshold_support,
               threshold_enrichment, support_branch, core_branch, enrichment_branch
        FROM mastery_paths
        WHERE module_id = %s
        """,
        (module_id,),
        feature="adaptive pathways",
    )
    return _row_to_path(row) if row else None


def _path_for_tenant_mem(module_id: str, tenant: str) -> Dict[str, Any] | None:
    _ensure_seeds()
    return _MEM_PATHS.get(resource_key(tenant, module_id))


def _path_for_tenant(module_id: str, tenant: str) -> Dict[str, Any] | None:
    """Resolve a mastery path for tenant+module (DB when durable, else memory)."""
    if persist.use_durable(feature="adaptive pathways"):
        return _path_for_tenant_db(module_id, tenant)
    require_ephemeral_bf("adaptive pathways")
    return _path_for_tenant_mem(module_id, tenant)


def _score_for_db(tenant: str, student_id: str) -> float | None:
    _ensure_durable_demo_seeds(tenant)
    row = persist.fetchone(
        tenant,
        "SELECT score FROM adaptive_student_scores WHERE student_id = %s",
        (student_id,),
        feature="adaptive pathways",
    )
    return float(row["score"]) if row else None


def _score_for_mem(tenant: str, student_id: str) -> float | None:
    _ensure_seeds()
    return _STUDENT_SCORES.get(tenant, {}).get(student_id)


class MasteryPathCreate(BaseModel):
    course_id: str
    module_id: str
    threshold_support: int = 60
    threshold_enrichment: int = 85
    support_branch: Dict[str, Any]
    core_branch: Dict[str, Any]
    enrichment_branch: Dict[str, Any]


class StudentScoreUpsert(BaseModel):
    score: float = Field(..., ge=0.0, le=100.0)
    student_id: Optional[str] = None  # staff override; learner forced to self
    tenant_id: Optional[str] = None  # ignored


@router.post("/mastery-path")
def create_or_update_path(
    payload: MasteryPathCreate, session: StaffSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    path_id = persist.new_resource_id()
    # Format as UUID string for PK column.
    path_uuid = (
        f"{path_id[:8]}-{path_id[8:12]}-{path_id[12:16]}-"
        f"{path_id[16:20]}-{path_id[20:32]}"
    )
    rec = {
        "id": path_uuid,
        "tenant_id": tenant,
        **payload.model_dump(),
    }

    if persist.use_durable(feature="adaptive pathways"):
        persist.execute(
            tenant,
            """
            INSERT INTO mastery_paths (
                id, tenant_id, course_id, module_id, threshold_support,
                threshold_enrichment, support_branch, core_branch, enrichment_branch
            ) VALUES (
                %s::uuid, %s::uuid, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb
            )
            ON CONFLICT (tenant_id, module_id) DO UPDATE SET
                course_id = EXCLUDED.course_id,
                threshold_support = EXCLUDED.threshold_support,
                threshold_enrichment = EXCLUDED.threshold_enrichment,
                support_branch = EXCLUDED.support_branch,
                core_branch = EXCLUDED.core_branch,
                enrichment_branch = EXCLUDED.enrichment_branch
            RETURNING id
            """,
            (
                path_uuid,
                tenant,
                payload.course_id,
                payload.module_id,
                payload.threshold_support,
                payload.threshold_enrichment,
                persist.dumps(payload.support_branch),
                persist.dumps(payload.core_branch),
                persist.dumps(payload.enrichment_branch),
            ),
            feature="adaptive pathways",
        )
        # Re-read so response id matches durable row after conflict update.
        stored = _path_for_tenant_db(payload.module_id, tenant)
        if stored:
            rec = stored
    else:
        require_ephemeral_bf("adaptive pathways")
        _ensure_seeds()
        _MEM_PATHS[resource_key(tenant, payload.module_id)] = rec

    return {"ok": True, "pathway": rec}


@router.post("/student-score")
def upsert_student_score(
    payload: StudentScoreUpsert, session: AuthenticatedSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    effective = require_self_or_staff(session, payload.student_id)

    if persist.use_durable(feature="adaptive pathways"):
        persist.execute(
            tenant,
            """
            INSERT INTO adaptive_student_scores (tenant_id, student_id, score, updated_at)
            VALUES (%s::uuid, %s, %s, NOW())
            ON CONFLICT (tenant_id, student_id) DO UPDATE SET
                score = EXCLUDED.score,
                updated_at = NOW()
            """,
            (tenant, effective, payload.score),
            feature="adaptive pathways",
        )
    else:
        require_ephemeral_bf("adaptive pathways")
        _ensure_seeds()
        _STUDENT_SCORES.setdefault(tenant, {})[effective] = float(payload.score)

    return {
        "ok": True,
        "tenant_id": tenant,
        "student_id": effective,
        "score": float(payload.score),
    }


@router.get("/student-route/{student_id}")
def get_student_route(
    student_id: str,
    session: AuthenticatedSession,
    module_id: str = "mod-algebra-linear",
    score: Optional[float] = None,
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    effective = require_self_or_staff(session, student_id)

    durable = persist.use_durable(feature="adaptive pathways")
    if not durable:
        require_ephemeral_bf("adaptive pathways")

    if score is not None:
        effective_score = score
    else:
        stored = (
            _score_for_db(tenant, effective)
            if durable
            else _score_for_mem(tenant, effective)
        )
        if stored is None:
            raise AppApiError(
                "Student score not found for this tenant",
                code="not_found",
                status_code=404,
            )
        effective_score = stored

    path = (
        _path_for_tenant_db(module_id, tenant)
        if durable
        else _path_for_tenant_mem(module_id, tenant)
    )
    if not path:
        raise AppApiError(
            "Mastery path not found for module",
            code="not_found",
            status_code=404,
        )

    t_supp = path.get("threshold_support", 60)
    t_enrich = path.get("threshold_enrichment", 85)

    if effective_score < t_supp:
        track = "Support"
        details = path.get("support_branch", {})
        recommendation = (
            "Foundational scaffolding unlocked to strengthen algebraic balance concepts."
        )
    elif effective_score > t_enrich:
        track = "Enrichment"
        details = path.get("enrichment_branch", {})
        recommendation = (
            "Mastery demonstrated! Advanced spatial 3D simulation and modeling unlocked."
        )
    else:
        track = "Core"
        details = path.get("core_branch", {})
        recommendation = (
            "On-track progression: continue with two-step linear equations."
        )

    return {
        "ok": True,
        "student_id": effective,
        "module_id": module_id,
        "assessed_score": effective_score,
        "active_track": track,
        "recommendation": recommendation,
        "branch_payload": details,
        "all_tracks": [
            {"track": "Support", "threshold": f"< {t_supp}%"},
            {"track": "Core", "threshold": f"{t_supp}% - {t_enrich}%"},
            {"track": "Enrichment", "threshold": f"> {t_enrich}%"},
        ],
    }
