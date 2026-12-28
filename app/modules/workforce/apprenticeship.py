"""BF-20 Apprenticeship & OJT Hours Exporter.

Durable source of truth: ``apprenticeship_filing_records`` (tenant RLS).
Dev/test may use process-local memory only when Postgres is unreachable and
not production-like (``require_ephemeral_bf``).

Session tenant is authoritative; client ``tenant_id`` is ignored.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.api.app_client.errors import AppApiError
from app.api.enterprise_auth import StaffSession, require_ephemeral_bf, session_tenant_id
from app.modules import enterprise_persist as persist

logger = logging.getLogger("edvidura.apprenticeship")

router = APIRouter(
    prefix="/api/v1/workforce/apprenticeship",
    tags=["Apprenticeship & OJT Hours"],
)

REQUIRED_OJT_HOURS = 2000.0
REQUIRED_CLASSROOM_HOURS = 144.0

# Dev/test ephemeral only — never used in production-like environments.
_IN_MEMORY_FILINGS: List[Dict[str, Any]] = []


class FilingGenerationRequest(BaseModel):
    apprentice_id: str = Field(..., description="Apprentice student identifier")
    wage_tier: int = Field(1, ge=1, le=8, description="Current wage progression tier (1-8)")
    on_the_job_hours: float = Field(..., ge=0.0, description="OJT hours for period")
    classroom_hours: float = Field(..., ge=0.0, description="Classroom / RTI instruction hours")
    sponsor_id: str = Field("SPONSOR-RIVERSIDE-ELEC", description="Apprenticeship sponsor org ID")
    occupation_code: str = Field("47-2111.00", description="Standard occupational classification")
    period_start: str = Field(..., description="Start date (YYYY-MM-DD)")
    period_end: str = Field(..., description="End date (YYYY-MM-DD)")
    tenant_id: Optional[str] = Field(
        None, description="Ignored — session tenant always wins"
    )


class FilingStatusUpdateRequest(BaseModel):
    compliance_status: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="New compliance status (e.g. compliant, pending_hours, filed)",
    )


def _generate_verification_hash(data: Dict[str, Any]) -> str:
    content = json.dumps(data, sort_keys=True).encode("utf-8")
    return hashlib.sha256(content).hexdigest()


def _new_filing_id() -> str:
    return f"file-ojt-{persist.new_resource_id()}"


def _row_to_filing(row: Dict[str, Any]) -> Dict[str, Any]:
    ts = row.get("filing_timestamp") or row.get("filed_at")
    return {
        "filing_id": row.get("filing_id") or str(row.get("id")),
        "tenant_id": str(row["tenant_id"]),
        "apprentice_id": row.get("apprentice_id") or row.get("student_id") or "",
        "sponsor_id": row.get("sponsor_id") or row.get("employer_name") or "",
        "wage_tier": int(row.get("wage_tier") or 1),
        "on_the_job_hours": float(row.get("on_the_job_hours") or row.get("hours_logged") or 0),
        "classroom_hours": float(row.get("classroom_hours") or 0),
        "total_hours": float(
            row.get("total_hours")
            or (
                float(row.get("on_the_job_hours") or 0)
                + float(row.get("classroom_hours") or 0)
            )
        ),
        "compliance_status": row.get("compliance_status")
        or row.get("filing_status")
        or "pending_hours",
        "occupation_code": row.get("occupation_code") or "",
        "period_start": str(row.get("period_start") or ""),
        "period_end": str(row.get("period_end") or ""),
        "filing_timestamp": (
            ts.isoformat() if hasattr(ts, "isoformat") else str(ts or "")
        ),
        "verification_hash": row.get("verification_hash") or "",
    }


def _insert_filing(tenant: str, record: Dict[str, Any]) -> None:
    """Insert under RLS; populate legacy NOT NULL columns for schema compatibility."""
    persist.execute_raw(
        tenant,
        """
        INSERT INTO apprenticeship_filing_records (
            tenant_id, filing_id, apprentice_id, student_id,
            wage_tier, on_the_job_hours, classroom_hours, total_hours,
            sponsor_id, employer_name, occupation_code,
            period_start, period_end, filing_timestamp, verification_hash,
            compliance_status, filing_status,
            hours_logged, supervisor_pin_hash, compliance_batch_id, doc
        ) VALUES (
            %s::uuid, %s, %s, %s,
            %s, %s, %s, %s,
            %s, %s, %s,
            %s::date, %s::date, %s::timestamptz, %s,
            %s, %s,
            %s, %s, %s, '{}'::jsonb
        )
        """,
        (
            tenant,
            record["filing_id"],
            record["apprentice_id"],
            record["apprentice_id"],  # legacy student_id
            record["wage_tier"],
            record["on_the_job_hours"],
            record["classroom_hours"],
            record["total_hours"],
            record["sponsor_id"],
            record["sponsor_id"],  # legacy employer_name
            record["occupation_code"],
            record["period_start"],
            record["period_end"],
            record["filing_timestamp"],
            record["verification_hash"],
            record["compliance_status"],
            record["compliance_status"],  # legacy filing_status
            record["on_the_job_hours"],  # legacy hours_logged
            record["verification_hash"][:128],  # legacy supervisor_pin_hash
            record["filing_id"],  # legacy compliance_batch_id
        ),
    )


@router.post("/generate-filing")
async def generate_apprenticeship_filing(
    req: FilingGenerationRequest,
    session: StaffSession,
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    now_iso = datetime.now(timezone.utc).isoformat()
    total_hours = round(req.on_the_job_hours + req.classroom_hours, 1)
    compliance_status = "compliant" if req.on_the_job_hours >= 40.0 else "pending_hours"

    def _mint(filing_id: str) -> Dict[str, Any]:
        payload_for_hash = {
            "filing_id": filing_id,
            "apprentice_id": req.apprentice_id,
            "sponsor_id": req.sponsor_id,
            "total_hours": total_hours,
            "wage_tier": req.wage_tier,
            "period_start": req.period_start,
            "period_end": req.period_end,
            "tenant_id": tenant,
        }
        v_hash = _generate_verification_hash(payload_for_hash)
        record = {
            "filing_id": filing_id,
            "tenant_id": tenant,
            "apprentice_id": req.apprentice_id,
            "sponsor_id": req.sponsor_id,
            "wage_tier": req.wage_tier,
            "on_the_job_hours": req.on_the_job_hours,
            "classroom_hours": req.classroom_hours,
            "total_hours": total_hours,
            "compliance_status": compliance_status,
            "occupation_code": req.occupation_code,
            "period_start": req.period_start,
            "period_end": req.period_end,
            "filing_timestamp": now_iso,
            "verification_hash": v_hash,
        }
        _insert_filing(tenant, record)
        return record

    if persist.use_durable(feature="apprenticeship"):
        record = persist.insert_with_id_retry(
            feature="apprenticeship",
            constraint_substr="filing_id",
            mint_id=_new_filing_id,
            insert=_mint,
        )
    else:
        require_ephemeral_bf("apprenticeship")
        filing_id = _new_filing_id()
        payload_for_hash = {
            "filing_id": filing_id,
            "apprentice_id": req.apprentice_id,
            "sponsor_id": req.sponsor_id,
            "total_hours": total_hours,
            "wage_tier": req.wage_tier,
            "period_start": req.period_start,
            "period_end": req.period_end,
            "tenant_id": tenant,
        }
        v_hash = _generate_verification_hash(payload_for_hash)
        record = {
            "filing_id": filing_id,
            "tenant_id": tenant,
            "apprentice_id": req.apprentice_id,
            "sponsor_id": req.sponsor_id,
            "wage_tier": req.wage_tier,
            "on_the_job_hours": req.on_the_job_hours,
            "classroom_hours": req.classroom_hours,
            "total_hours": total_hours,
            "compliance_status": compliance_status,
            "occupation_code": req.occupation_code,
            "period_start": req.period_start,
            "period_end": req.period_end,
            "filing_timestamp": now_iso,
            "verification_hash": v_hash,
        }
        _IN_MEMORY_FILINGS.insert(0, record)

    return {
        "ok": True,
        "filing": record,
        "download_url": f"/api/v1/workforce/apprenticeship/download/{record['filing_id']}",
        "message": (
            f"Successfully minted compliance filing {record['filing_id']} "
            f"for apprentice {req.apprentice_id}."
        ),
    }


@router.post("/filings/{filing_id}/status")
async def update_filing_status(
    filing_id: str,
    req: FilingStatusUpdateRequest,
    session: StaffSession,
) -> Dict[str, Any]:
    """Atomically persist a compliance status transition (staff, tenant-scoped)."""
    tenant = session_tenant_id(session)
    status = req.compliance_status.strip()
    if not status:
        raise AppApiError("compliance_status required", code="validation", status_code=400)

    if persist.use_durable(feature="apprenticeship"):
        n = persist.execute_rowcount(
            tenant,
            """
            UPDATE apprenticeship_filing_records
            SET compliance_status = %s,
                filing_status = %s
            WHERE filing_id = %s
            """,
            (status, status, filing_id),
            feature="apprenticeship",
        )
        if n <= 0:
            raise AppApiError("Filing not found", code="not_found", status_code=404)
        row = persist.fetchone(
            tenant,
            """
            SELECT filing_id, tenant_id, apprentice_id, student_id, wage_tier,
                   on_the_job_hours, classroom_hours, total_hours, hours_logged,
                   sponsor_id, employer_name, occupation_code,
                   period_start, period_end, filing_timestamp, filed_at,
                   verification_hash, compliance_status, filing_status
            FROM apprenticeship_filing_records
            WHERE filing_id = %s
            """,
            (filing_id,),
            feature="apprenticeship",
        )
        if not row:
            raise AppApiError("Filing not found", code="not_found", status_code=404)
        return {"ok": True, "filing": _row_to_filing(row)}

    require_ephemeral_bf("apprenticeship")
    for f in _IN_MEMORY_FILINGS:
        if f.get("filing_id") == filing_id and str(f.get("tenant_id") or "") == tenant:
            f["compliance_status"] = status
            return {"ok": True, "filing": f}
    raise AppApiError("Filing not found", code="not_found", status_code=404)


@router.get("/status")
async def get_apprenticeship_status(
    session: StaffSession,
    apprentice_id: Optional[str] = Query(None),
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    app_id = apprentice_id or "p-rajesh"

    if persist.use_durable(feature="apprenticeship"):
        rows = persist.fetchall(
            tenant,
            """
            SELECT filing_id, tenant_id, apprentice_id, student_id, wage_tier,
                   on_the_job_hours, classroom_hours, total_hours, hours_logged,
                   sponsor_id, employer_name, occupation_code,
                   period_start, period_end, filing_timestamp, filed_at,
                   verification_hash, compliance_status, filing_status
            FROM apprenticeship_filing_records
            WHERE COALESCE(apprentice_id, student_id) = %s
            ORDER BY COALESCE(filing_timestamp, filed_at) DESC NULLS LAST
            """,
            (app_id,),
            feature="apprenticeship",
        )
        filings = [_row_to_filing(r) for r in rows]
    else:
        require_ephemeral_bf("apprenticeship")
        filings = [
            f
            for f in _IN_MEMORY_FILINGS
            if f.get("apprentice_id") == app_id and str(f.get("tenant_id") or "") == tenant
        ]

    total_ojt = round(sum(float(f["on_the_job_hours"]) for f in filings), 1)
    total_class = round(sum(float(f["classroom_hours"]) for f in filings), 1)
    current_tier = max((int(f["wage_tier"]) for f in filings), default=1)
    pct_complete = round(min(100.0, (total_ojt / REQUIRED_OJT_HOURS) * 100), 1)
    status_label = "in_progress" if pct_complete < 100.0 else "completed"

    return {
        "apprentice_id": app_id,
        "tenant_id": tenant,
        "current_wage_tier": current_tier,
        "total_ojt_hours": total_ojt,
        "total_classroom_hours": total_class,
        "required_ojt_hours": REQUIRED_OJT_HOURS,
        "required_classroom_hours": REQUIRED_CLASSROOM_HOURS,
        "percent_complete": pct_complete,
        "status": status_label,
        "filings": filings,
    }


@router.get("/download/{filing_id}")
async def download_apprenticeship_filing(
    filing_id: str,
    session: StaffSession,
) -> Dict[str, Any]:
    """Staff-only JSON download of a tenant-scoped filing (no open file path)."""
    tenant = session_tenant_id(session)

    if persist.use_durable(feature="apprenticeship"):
        row = persist.fetchone(
            tenant,
            """
            SELECT filing_id, tenant_id, apprentice_id, student_id, wage_tier,
                   on_the_job_hours, classroom_hours, total_hours, hours_logged,
                   sponsor_id, employer_name, occupation_code,
                   period_start, period_end, filing_timestamp, filed_at,
                   verification_hash, compliance_status, filing_status
            FROM apprenticeship_filing_records
            WHERE filing_id = %s
            """,
            (filing_id,),
            feature="apprenticeship",
        )
        if not row:
            raise AppApiError("Filing not found", code="not_found", status_code=404)
        return {"ok": True, "filing": _row_to_filing(row)}

    require_ephemeral_bf("apprenticeship")
    record = next(
        (
            f
            for f in _IN_MEMORY_FILINGS
            if f.get("filing_id") == filing_id
            and str(f.get("tenant_id") or "") == tenant
        ),
        None,
    )
    if not record:
        raise AppApiError("Filing not found", code="not_found", status_code=404)
    return {"ok": True, "filing": record}
