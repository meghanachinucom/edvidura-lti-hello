"""BF-08: Compliance tracker — tenant-scoped, durable-primary, lazy demo seeds."""
from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.app_client.authz import is_staff
from app.api.app_client.errors import AppApiError
from app.api.enterprise_auth import (
    AuthenticatedSession,
    DEMO_SUITE_TENANT,
    demo_seeds_enabled,
    require_ephemeral_bf,
    require_self_or_staff,
    session_subject,
    session_tenant_id,
)
from app.modules import enterprise_persist as persist

router = APIRouter(
    prefix="/api/v1/compliance", tags=["Compliance & Recertification Tracker"]
)

_NOW = datetime.now(timezone.utc)
_COMPLIANCE_RECORDS: List[Dict[str, Any]] = []
_seeds_loaded = False


def _demo_records() -> List[Dict[str, Any]]:
    return [
        {
            "id": "comp-01",
            "tenant_id": DEMO_SUITE_TENANT,
            "certificate_code": "SAFETY-01",
            "student_id": "6",
            "student_name": "Alice Nguyen",
            "title": "Industrial Electrical Safety Standard",
            "category": "Workshop Safety",
            "issued_at": (_NOW - timedelta(days=320)).isoformat(),
            "expires_at": (_NOW + timedelta(days=45)).isoformat(),
            "days_remaining": 45,
            "status": "expiring_soon",
            "refresher_module_id": "les-safety-refresher",
        },
        {
            "id": "comp-02",
            "tenant_id": DEMO_SUITE_TENANT,
            "certificate_code": "OSHA-10",
            "student_id": "6",
            "student_name": "Alice Nguyen",
            "title": "General Industry Hazard Recognition",
            "category": "OSHA Compliance",
            "issued_at": (_NOW - timedelta(days=300)).isoformat(),
            "expires_at": (_NOW + timedelta(days=65)).isoformat(),
            "days_remaining": 65,
            "status": "active",
            "refresher_module_id": "les-hazard-review",
        },
        {
            "id": "comp-03",
            "tenant_id": DEMO_SUITE_TENANT,
            "certificate_code": "FIRE-02",
            "student_id": "student-2",
            "student_name": "Bob Martinez",
            "title": "Fire Suppression & Evacuation Protocol",
            "category": "Emergency Safety",
            "issued_at": (_NOW - timedelta(days=350)).isoformat(),
            "expires_at": (_NOW + timedelta(days=15)).isoformat(),
            "days_remaining": 15,
            "status": "urgent_renewal",
            "refresher_module_id": "les-fire-safety",
        },
    ]


def _ensure_seeds() -> None:
    global _seeds_loaded
    if _seeds_loaded:
        return
    _seeds_loaded = True
    if not demo_seeds_enabled():
        return
    _COMPLIANCE_RECORDS.extend(_demo_records())


def _ensure_durable_demo(tenant: str) -> None:
    if not demo_seeds_enabled() or tenant != DEMO_SUITE_TENANT:
        return
    for rec in _demo_records():
        persist.execute(
            tenant,
            """
            INSERT INTO compliance_requirements (
                tenant_id, record_key, certificate_code, student_id, student_name,
                title, category, issued_at, expires_at, days_remaining, status,
                refresher_module_id, doc
            ) VALUES (
                %s::uuid, %s, %s, %s, %s, %s, %s, %s::timestamptz, %s::timestamptz,
                %s, %s, %s, '{}'::jsonb
            )
            ON CONFLICT (tenant_id, record_key) DO NOTHING
            """,
            (
                tenant,
                rec["id"],
                rec["certificate_code"],
                rec["student_id"],
                rec["student_name"],
                rec["title"],
                rec["category"],
                rec["issued_at"],
                rec["expires_at"],
                rec["days_remaining"],
                rec["status"],
                rec["refresher_module_id"],
            ),
            feature="compliance",
        )


def _row_to_record(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": row.get("record_key") or str(row["id"]),
        "tenant_id": str(row["tenant_id"]),
        "certificate_code": row["certificate_code"],
        "student_id": row["student_id"],
        "student_name": row.get("student_name") or row["student_id"],
        "title": row["title"],
        "category": row.get("category") or "",
        "issued_at": (
            row["issued_at"].isoformat()
            if hasattr(row.get("issued_at"), "isoformat")
            else str(row.get("issued_at") or "")
        ),
        "expires_at": (
            row["expires_at"].isoformat()
            if hasattr(row.get("expires_at"), "isoformat")
            else str(row.get("expires_at") or "")
        ),
        "days_remaining": int(row["days_remaining"])
        if row.get("days_remaining") is not None
        else 0,
        "status": row.get("status") or "active",
        "refresher_module_id": row.get("refresher_module_id") or "",
        "refresher_started_at": (
            row["refresher_started_at"].isoformat()
            if hasattr(row.get("refresher_started_at"), "isoformat")
            else row.get("refresher_started_at")
        ),
    }


def _tenant_records_db(tenant: str) -> List[Dict[str, Any]]:
    _ensure_durable_demo(tenant)
    rows = persist.fetchall(
        tenant,
        """
        SELECT id, tenant_id, record_key, certificate_code, student_id, student_name,
               title, category, issued_at, expires_at, days_remaining, status,
               refresher_module_id, refresher_started_at
        FROM compliance_requirements
        ORDER BY expires_at ASC
        """,
        feature="compliance",
    )
    return [_row_to_record(r) for r in rows]


def _tenant_records_mem(tenant: str) -> List[Dict[str, Any]]:
    _ensure_seeds()
    return [
        c for c in _COMPLIANCE_RECORDS if str(c.get("tenant_id") or "") == tenant
    ]


class ReEnrollRequest(BaseModel):
    certificate_id: str
    student_id: str = "6"
    tenant_id: Optional[str] = None  # ignored


@router.get("/expiring")
def get_expiring_certifications(
    session: AuthenticatedSession, window_days: int = 60
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    if persist.use_durable(feature="compliance"):
        records = _tenant_records_db(tenant)
    else:
        require_ephemeral_bf("compliance")
        records = _tenant_records_mem(tenant)

    if not is_staff(session):
        own = session_subject(session)
        records = [c for c in records if c["student_id"] == own]
    expiring = [c for c in records if c["days_remaining"] <= window_days]
    return {
        "ok": True,
        "window_days": window_days,
        "total_expiring": len(expiring),
        "certifications": expiring,
    }


@router.post("/re-enroll")
def trigger_refresher_enrollment(
    payload: ReEnrollRequest, session: AuthenticatedSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    student_id = require_self_or_staff(session, payload.student_id)
    now = datetime.now(timezone.utc).isoformat()

    if persist.use_durable(feature="compliance"):
        n = persist.execute_rowcount(
            tenant,
            """
            UPDATE compliance_requirements
            SET status = 'enrolled_in_refresher',
                refresher_started_at = %s::timestamptz
            WHERE record_key = %s AND student_id = %s
            """,
            (now, payload.certificate_id, student_id),
            feature="compliance",
        )
        if n == 0:
            raise AppApiError(
                "Certificate not found",
                code="not_found",
                status_code=404,
            )
        row = persist.fetchone(
            tenant,
            """
            SELECT title, refresher_module_id FROM compliance_requirements
            WHERE record_key = %s AND student_id = %s
            """,
            (payload.certificate_id, student_id),
            feature="compliance",
        )
        title = row["title"] if row else ""
        module = row["refresher_module_id"] if row else ""
    else:
        require_ephemeral_bf("compliance")
        record = next(
            (
                c
                for c in _tenant_records_mem(tenant)
                if c["id"] == payload.certificate_id and c["student_id"] == student_id
            ),
            None,
        )
        if not record:
            raise AppApiError(
                "Certificate not found",
                code="not_found",
                status_code=404,
            )
        record["status"] = "enrolled_in_refresher"
        record["refresher_started_at"] = now
        title = record["title"]
        module = record["refresher_module_id"]

    return {
        "ok": True,
        "certificate_id": payload.certificate_id,
        "student_id": student_id,
        "enrolled_module": module,
        "message": f"Successfully enrolled in refresher course for {title}.",
    }
