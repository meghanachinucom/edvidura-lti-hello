"""BF-15: Exam Integrity Sentinel Service & Router.

Logs passive exam integrity telemetry during timed assessments.

Authz
-----
- ``POST /incident`` — authenticated; learner incidents force ``user_id`` to
  session subject; staff may set any user_id. Records are tenant-scoped.
- ``GET /session/{id}/timeline`` — staff: any session in tenant; learner: only
  if every event (or the session) belongs to their subject.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.app_client.authz import is_staff
from app.api.app_client.errors import AppApiError
from app.api.enterprise_auth import (
    AuthenticatedSession,
    DEMO_SUITE_TENANT,
    demo_seeds_enabled,
    require_ephemeral_bf,
    session_subject,
    session_tenant_id,
)
from app.modules import enterprise_persist as persist

router = APIRouter(prefix="/api/v1/proctoring", tags=["Exam Integrity Sentinel"])

# session_id -> list of incidents (each with tenant_id) — ephemeral only
_INCIDENTS_STORE: Dict[str, List[Dict[str, Any]]] = {}
_seeds_loaded = False


def _ensure_seeds() -> None:
    global _seeds_loaded
    if _seeds_loaded:
        return
    _seeds_loaded = True
    if not demo_seeds_enabled():
        return
    _INCIDENTS_STORE["sess-alice-slice-a"] = [
        {
            "id": "inc-01",
            "tenant_id": DEMO_SUITE_TENANT,
            "session_id": "sess-alice-slice-a",
            "user_id": "6",
            "incident_type": "exam_started",
            "severity": "info",
            "details": "Assessment session initiated on Riverside High verified browser.",
            "timestamp": "2026-11-19T09:30:00Z",
        },
        {
            "id": "inc-02",
            "tenant_id": DEMO_SUITE_TENANT,
            "session_id": "sess-alice-slice-a",
            "user_id": "6",
            "incident_type": "tab_switch",
            "severity": "low",
            "details": "Browser lost focus for 2.4 seconds (returned to quiz tab).",
            "timestamp": "2026-11-19T09:38:15Z",
        },
        {
            "id": "inc-03",
            "tenant_id": DEMO_SUITE_TENANT,
            "session_id": "sess-alice-slice-a",
            "user_id": "6",
            "incident_type": "exam_completed",
            "severity": "info",
            "details": "Quiz submitted cleanly. Integrity score: 98/100.",
            "timestamp": "2026-11-19T09:44:20Z",
        },
    ]


def _ensure_durable_demo(tenant: str) -> None:
    if not demo_seeds_enabled() or tenant != DEMO_SUITE_TENANT:
        return
    existing = persist.fetchone(
        tenant,
        """
        SELECT 1 AS ok FROM proctoring_incidents
        WHERE session_id = %s LIMIT 1
        """,
        ("sess-alice-slice-a",),
        feature="proctoring",
    )
    if existing:
        return
    for seed in _INCIDENTS_STORE.get("sess-alice-slice-a") or [
        {
            "id": "inc-01",
            "session_id": "sess-alice-slice-a",
            "user_id": "6",
            "incident_type": "exam_started",
            "severity": "info",
            "details": "Assessment session initiated on Riverside High verified browser.",
            "timestamp": "2026-11-19T09:30:00Z",
        }
    ]:
        persist.execute(
            tenant,
            """
            INSERT INTO proctoring_incidents (
                tenant_id, session_id, user_id, incident_type, severity,
                details, metadata, incident_key, logged_at
            ) VALUES (
                %s::uuid, %s, %s, %s, %s, %s, '{}'::jsonb, %s, %s::timestamptz
            )
            ON CONFLICT DO NOTHING
            """,
            (
                tenant,
                seed["session_id"],
                seed["user_id"],
                seed["incident_type"],
                seed.get("severity") or "info",
                seed.get("details") or "",
                seed["id"],
                seed.get("timestamp") or datetime.now(timezone.utc).isoformat(),
            ),
            feature="proctoring",
        )


class ProctoringIncident(BaseModel):
    session_id: str
    user_id: str = "6"
    incident_type: str
    details: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    tenant_id: Optional[str] = None  # ignored


def _row_to_incident(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": row.get("incident_key") or str(row["id"]),
        "tenant_id": str(row["tenant_id"]),
        "session_id": row["session_id"],
        "user_id": row["user_id"],
        "incident_type": row["incident_type"],
        "severity": row.get("severity") or "low",
        "details": row.get("details") or "",
        "metadata": persist.as_json(row.get("metadata")) or {},
        "timestamp": (
            row["logged_at"].isoformat()
            if hasattr(row.get("logged_at"), "isoformat")
            else str(row.get("logged_at") or "")
        ),
    }


def _tenant_incidents_db(session_id: str, tenant: str) -> List[Dict[str, Any]]:
    _ensure_durable_demo(tenant)
    rows = persist.fetchall(
        tenant,
        """
        SELECT id, tenant_id, session_id, user_id, incident_type, severity,
               details, metadata, incident_key, logged_at
        FROM proctoring_incidents
        WHERE session_id = %s
        ORDER BY logged_at ASC, id ASC
        """,
        (session_id,),
        feature="proctoring",
    )
    return [_row_to_incident(r) for r in rows]


def _tenant_incidents_mem(session_id: str, tenant: str) -> List[Dict[str, Any]]:
    _ensure_seeds()
    return [
        i
        for i in _INCIDENTS_STORE.get(session_id, [])
        if str(i.get("tenant_id") or "") == tenant
    ]


@router.post("/incident")
def record_proctoring_incident(
    payload: ProctoringIncident, session: AuthenticatedSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    own = session_subject(session)
    user_id = payload.user_id if is_staff(session) else own
    incident_id = f"inc-{uuid4().hex[:8]}"
    ts = datetime.now(timezone.utc).isoformat()
    severity = "medium" if "paste" in payload.incident_type else "low"
    details = payload.details or f"Passive integrity event: {payload.incident_type}"
    metadata = payload.metadata or {}

    if persist.use_durable(feature="proctoring"):
        persist.execute(
            tenant,
            """
            INSERT INTO proctoring_incidents (
                tenant_id, session_id, user_id, incident_type, severity,
                details, metadata, incident_key, logged_at
            ) VALUES (
                %s::uuid, %s, %s, %s, %s, %s, %s::jsonb, %s, %s::timestamptz
            )
            """,
            (
                tenant,
                payload.session_id,
                user_id,
                payload.incident_type,
                severity,
                details,
                persist.dumps(metadata),
                incident_id,
                ts,
            ),
            feature="proctoring",
        )
    else:
        require_ephemeral_bf("proctoring")
        _ensure_seeds()
        inc_entry = {
            "id": incident_id,
            "tenant_id": tenant,
            "session_id": payload.session_id,
            "user_id": user_id,
            "incident_type": payload.incident_type,
            "severity": severity,
            "details": details,
            "metadata": metadata,
            "timestamp": ts,
        }
        _INCIDENTS_STORE.setdefault(payload.session_id, []).append(inc_entry)

    return {
        "ok": True,
        "incident_id": incident_id,
        "session_id": payload.session_id,
        "logged_at": ts,
    }


@router.get("/session/{id}/timeline")
def get_session_timeline(id: str, session: AuthenticatedSession) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    if persist.use_durable(feature="proctoring"):
        incidents = _tenant_incidents_db(id, tenant)
    else:
        require_ephemeral_bf("proctoring")
        incidents = _tenant_incidents_mem(id, tenant)

    if not incidents:
        raise AppApiError(
            "Proctoring session not found",
            code="not_found",
            status_code=404,
        )

    if not is_staff(session):
        own = session_subject(session)
        if any(str(i.get("user_id") or "") != own for i in incidents):
            raise AppApiError(
                "Cannot view another learner's proctoring timeline",
                code="forbidden",
                status_code=403,
            )

    blur_count = sum(
        1 for i in incidents if i["incident_type"] in ("tab_switch", "window_blur")
    )
    paste_count = sum(
        1 for i in incidents if i["incident_type"] == "clipboard_paste"
    )
    penalty = (blur_count * 2) + (paste_count * 5)
    integrity_score = max(0, 100 - penalty)

    return {
        "ok": True,
        "session_id": id,
        "integrity_health_score": integrity_score,
        "total_events": len(incidents),
        "blur_count": blur_count,
        "paste_count": paste_count,
        "timeline": incidents,
    }
