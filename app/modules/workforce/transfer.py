"""BF-19 Sim-to-Real Transfer Benchmark Ledger.

Durable source of truth: ``sim_to_real_transfers`` (tenant RLS).
``req.tenant_id`` is ignored. Session tenant is authoritative.

Authz
-----
- ``POST /transfer-log`` — staff only.
- ``GET /transfer-report`` — staff: tenant-wide (optional student filter);
  learners: only their own ``student_id`` (== session subject).
"""
from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.api.app_client.authz import is_staff
from app.api.enterprise_auth import (
    AuthenticatedSession,
    DEMO_SUITE_TENANT,
    StaffSession,
    demo_seeds_enabled,
    require_ephemeral_bf,
    session_subject,
    session_tenant_id,
)
from app.modules import enterprise_persist as persist

logger = logging.getLogger("edvidura.workforce.transfer")

router = APIRouter(prefix="/api/v1/workforce", tags=["Workforce & Sim-to-Real Transfer"])

# Dev/test ephemeral only — never used in production-like environments.
_IN_MEMORY_TRANSFERS: List[Dict[str, Any]] = []
_seeds_loaded = False


def _ensure_seeds() -> None:
    global _seeds_loaded
    if _seeds_loaded:
        return
    _seeds_loaded = True
    if not demo_seeds_enabled():
        return
    _IN_MEMORY_TRANSFERS.extend(
        [
            {
                "id": "trans-001",
                "tenant_id": DEMO_SUITE_TENANT,
                "student_id": "p-rajesh",
                "simulation_id": "sim-electrical-01",
                "physical_task_id": "phys-earthing-rig-01",
                "sim_score": 92.0,
                "real_score": 88.5,
                "transfer_delta": -3.5,
                "efficiency_ratio": 0.962,
                "readiness_tier": "certified",
                "evaluator_id": "TCH-01",
                "notes": (
                    "Excellent circuit continuity demonstration on physical "
                    "earthing electrode."
                ),
                "created_at": "2026-10-24T10:30:00Z",
            },
            {
                "id": "trans-002",
                "tenant_id": DEMO_SUITE_TENANT,
                "student_id": "p-priya",
                "simulation_id": "sim-motor-wiring-02",
                "physical_task_id": "phys-3phase-stator-02",
                "sim_score": 85.0,
                "real_score": 82.0,
                "transfer_delta": -3.0,
                "efficiency_ratio": 0.965,
                "readiness_tier": "certified",
                "evaluator_id": "TCH-02",
                "notes": (
                    "Handled phase reversal check safely in workshop test rig."
                ),
                "created_at": "2026-10-24T11:15:00Z",
            },
        ]
    )


class TransferLogRequest(BaseModel):
    student_id: str = Field(..., description="Student identifier")
    simulation_id: str = Field(..., description="Virtual simulation identifier")
    physical_task_id: str = Field(..., description="Workshop task identifier")
    sim_score: float = Field(..., ge=0.0, le=100.0, description="Virtual lab score (0-100)")
    real_score: float = Field(..., ge=0.0, le=100.0, description="Physical workshop score (0-100)")
    transfer_delta: Optional[float] = Field(None, description="Difference (real - sim)")
    evaluator_id: str = Field("TCH-01", description="Master trainer or evaluator ID")
    notes: Optional[str] = Field(None, description="Evaluator observation notes")
    tenant_id: Optional[str] = Field(
        None, description="Ignored — session tenant always wins"
    )


def _calculate_readiness_tier(real_score: float, efficiency_ratio: float) -> str:
    if real_score >= 80.0 and efficiency_ratio >= 0.85:
        return "certified"
    if real_score >= 60.0:
        return "supervised"
    return "needs_remediation"


def _new_transfer_key() -> str:
    return f"trans-{persist.new_resource_id()}"


def _row_to_transfer(row: Dict[str, Any]) -> Dict[str, Any]:
    created = row.get("created_at") or row.get("recorded_at")
    return {
        "id": row.get("transfer_key") or str(row.get("id")),
        "tenant_id": str(row["tenant_id"]),
        "student_id": row.get("student_id") or row.get("user_id") or "",
        "simulation_id": row.get("simulation_id") or row.get("skill_id") or "",
        "physical_task_id": row.get("physical_task_id") or "",
        "sim_score": float(row.get("sim_score") or 0),
        "real_score": float(
            row.get("real_score") or row.get("real_workshop_score") or 0
        ),
        "transfer_delta": float(row.get("transfer_delta") or 0),
        "efficiency_ratio": float(row.get("efficiency_ratio") or 0),
        "readiness_tier": row.get("readiness_tier") or row.get("gap_flag") or "",
        "evaluator_id": row.get("evaluator_id") or "",
        "notes": row.get("notes") or "",
        "created_at": (
            created.isoformat() if hasattr(created, "isoformat") else str(created or "")
        ),
    }


def _tenant_records_db(tenant: str, *, student_id: str | None = None) -> List[Dict[str, Any]]:
    if student_id:
        rows = persist.fetchall(
            tenant,
            """
            SELECT id, transfer_key, tenant_id, student_id, user_id,
                   simulation_id, skill_id, physical_task_id,
                   sim_score, real_score, real_workshop_score, transfer_delta,
                   efficiency_ratio, readiness_tier, gap_flag,
                   evaluator_id, notes, created_at, recorded_at
            FROM sim_to_real_transfers
            WHERE COALESCE(student_id, user_id) = %s
            ORDER BY COALESCE(created_at, recorded_at) DESC NULLS LAST
            """,
            (student_id,),
            feature="workforce transfer",
        )
    else:
        rows = persist.fetchall(
            tenant,
            """
            SELECT id, transfer_key, tenant_id, student_id, user_id,
                   simulation_id, skill_id, physical_task_id,
                   sim_score, real_score, real_workshop_score, transfer_delta,
                   efficiency_ratio, readiness_tier, gap_flag,
                   evaluator_id, notes, created_at, recorded_at
            FROM sim_to_real_transfers
            ORDER BY COALESCE(created_at, recorded_at) DESC NULLS LAST
            """,
            feature="workforce transfer",
        )
    return [_row_to_transfer(r) for r in rows]


def _tenant_records_mem(tenant: str) -> List[Dict[str, Any]]:
    _ensure_seeds()
    return [r for r in _IN_MEMORY_TRANSFERS if str(r.get("tenant_id") or "") == tenant]


@router.post("/transfer-log")
async def log_transfer_benchmark(
    req: TransferLogRequest,
    session: StaffSession,
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    now_iso = datetime.now(timezone.utc).isoformat()

    delta = (
        req.transfer_delta
        if req.transfer_delta is not None
        else round(req.real_score - req.sim_score, 2)
    )
    eff_ratio = (
        round(req.real_score / req.sim_score, 3) if req.sim_score > 0 else 0.0
    )
    tier = _calculate_readiness_tier(req.real_score, eff_ratio)

    def _insert(transfer_key: str) -> Dict[str, Any]:
        record = {
            "id": transfer_key,
            "tenant_id": tenant,
            "student_id": req.student_id,
            "simulation_id": req.simulation_id,
            "physical_task_id": req.physical_task_id,
            "sim_score": req.sim_score,
            "real_score": req.real_score,
            "transfer_delta": delta,
            "efficiency_ratio": eff_ratio,
            "readiness_tier": tier,
            "evaluator_id": req.evaluator_id,
            "notes": req.notes or "",
            "created_at": now_iso,
        }
        # UUID PK is DB-generated; transfer_key is the API id.
        # Legacy NOT NULL columns filled for schema compatibility.
        persist.execute_raw(
            tenant,
            """
            INSERT INTO sim_to_real_transfers (
                tenant_id, transfer_key, student_id, user_id,
                simulation_id, skill_id, physical_task_id,
                sim_score, real_score, real_workshop_score, transfer_delta,
                efficiency_ratio, readiness_tier, gap_flag,
                evaluator_id, notes, created_at, recorded_at, doc
            ) VALUES (
                %s::uuid, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s::timestamptz, %s::timestamptz, '{}'::jsonb
            )
            """,
            (
                tenant,
                transfer_key,
                req.student_id,
                req.student_id,  # legacy user_id
                req.simulation_id,
                req.simulation_id,  # legacy skill_id
                req.physical_task_id,
                req.sim_score,
                req.real_score,
                req.real_score,  # legacy real_workshop_score
                delta,
                eff_ratio,
                tier,
                tier,  # legacy gap_flag
                req.evaluator_id,
                req.notes or "",
                now_iso,
                now_iso,
            ),
        )
        return record

    if persist.use_durable(feature="workforce transfer"):
        record = persist.insert_with_id_retry(
            feature="workforce transfer",
            constraint_substr="transfer_key",
            mint_id=_new_transfer_key,
            insert=_insert,
        )
    else:
        require_ephemeral_bf("workforce transfer")
        _ensure_seeds()
        transfer_key = _new_transfer_key()
        record = {
            "id": transfer_key,
            "tenant_id": tenant,
            "student_id": req.student_id,
            "simulation_id": req.simulation_id,
            "physical_task_id": req.physical_task_id,
            "sim_score": req.sim_score,
            "real_score": req.real_score,
            "transfer_delta": delta,
            "efficiency_ratio": eff_ratio,
            "readiness_tier": tier,
            "evaluator_id": req.evaluator_id,
            "notes": req.notes or "",
            "created_at": now_iso,
        }
        _IN_MEMORY_TRANSFERS.insert(0, record)

    return {
        "ok": True,
        "transfer": record,
        "message": (
            f"Successfully recorded transfer benchmark for student "
            f"{req.student_id} ({tier})."
        ),
    }


@router.get("/transfer-report")
async def get_transfer_report(
    session: AuthenticatedSession,
    student_id: Optional[str] = Query(None),
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)

    if persist.use_durable(feature="workforce transfer"):
        if is_staff(session):
            scope = student_id or "all"
            records = _tenant_records_db(tenant, student_id=student_id)
        else:
            own = session_subject(session)
            scope = own
            records = _tenant_records_db(tenant, student_id=own)
    else:
        require_ephemeral_bf("workforce transfer")
        records = _tenant_records_mem(tenant)
        if is_staff(session):
            if student_id:
                records = [r for r in records if r["student_id"] == student_id]
            scope = student_id or "all"
        else:
            own = session_subject(session)
            records = [r for r in records if r["student_id"] == own]
            scope = own

    if not records:
        return {
            "student_id": scope,
            "count": 0,
            "average_sim_score": 0.0,
            "average_real_score": 0.0,
            "average_transfer_delta": 0.0,
            "readiness_index": 0.0,
            "records": [],
        }

    count = len(records)
    avg_sim = round(sum(float(r["sim_score"]) for r in records) / count, 1)
    avg_real = round(sum(float(r["real_score"]) for r in records) / count, 1)
    avg_delta = round(sum(float(r["transfer_delta"]) for r in records) / count, 1)
    readiness_idx = round(avg_real / avg_sim, 2) if avg_sim > 0 else 1.0

    return {
        "student_id": scope,
        "count": count,
        "average_sim_score": avg_sim,
        "average_real_score": avg_real,
        "average_transfer_delta": avg_delta,
        "readiness_index": readiness_idx,
        "records": records,
    }
