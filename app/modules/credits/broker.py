"""BF-12: Academic Credit Ledger — tenant-nested, durable-primary."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from uuid import uuid4

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.app_client.errors import AppApiError
from app.api.enterprise_auth import (
    AuthenticatedSession,
    DEMO_SUITE_TENANT,
    StaffSession,
    demo_seeds_enabled,
    require_ephemeral_bf,
    require_self_or_staff,
    session_tenant_id,
)
from app.modules import enterprise_persist as persist

router = APIRouter(prefix="/api/v1/credits", tags=["Academic Credit Ledger"])

_LEDGER_STORE: Dict[str, Dict[str, Dict[str, Any]]] = {}
_seeds_loaded = False
_CONVERSION = "30 verified learning hours = 1.0 Academic Credit Unit"


def _ensure_seeds() -> None:
    global _seeds_loaded
    if _seeds_loaded:
        return
    _seeds_loaded = True
    if not demo_seeds_enabled():
        return
    _LEDGER_STORE[DEMO_SUITE_TENANT] = {
        "6": {
            "student_id": "6",
            "tenant_id": DEMO_SUITE_TENANT,
            "student_name": "Alice Nguyen",
            "total_verified_hours": 90.0,
            "total_credits_awarded": 3.0,
            "breakdown": [
                {
                    "activity": "Interactive Living Textbooks & Readings",
                    "hours": 32.5,
                    "credits": 1.08,
                },
                {
                    "activity": "3D Spatial Labs & Interactive Simulations",
                    "hours": 28.0,
                    "credits": 0.93,
                },
                {
                    "activity": "Ask Vidura Guided Scaffolding & Problem Sets",
                    "hours": 18.5,
                    "credits": 0.62,
                },
                {
                    "activity": "Slice A Proctored Assessments",
                    "hours": 11.0,
                    "credits": 0.37,
                },
            ],
            "conversion_rule": _CONVERSION,
            "last_audited_at": datetime.now(timezone.utc).isoformat(),
            "ledger_hash": (
                "a7ffc6f8bf1ed76651c14756a061d662f580ff4de43b49fa82d80a4b80f8434a"
            ),
        }
    }


def _ensure_durable_demo(tenant: str) -> None:
    if not demo_seeds_enabled() or tenant != DEMO_SUITE_TENANT:
        return
    seed = (_LEDGER_STORE.get(DEMO_SUITE_TENANT) or {}).get("6")
    if not seed:
        _ensure_seeds()
        seed = _LEDGER_STORE[DEMO_SUITE_TENANT]["6"]
    persist.execute(
        tenant,
        """
        INSERT INTO academic_credit_ledger (
            tenant_id, student_id, student_name, verified_hours, credits_awarded,
            verification_hash, breakdown, conversion_rule, last_audited_at
        ) VALUES (
            %s::uuid, %s, %s, %s, %s, %s, %s::jsonb, %s, NOW()
        )
        ON CONFLICT (tenant_id, student_id) DO UPDATE SET
            student_name = EXCLUDED.student_name,
            verified_hours = EXCLUDED.verified_hours,
            credits_awarded = EXCLUDED.credits_awarded,
            verification_hash = EXCLUDED.verification_hash,
            breakdown = EXCLUDED.breakdown,
            conversion_rule = EXCLUDED.conversion_rule,
            last_audited_at = NOW()
        WHERE academic_credit_ledger.verified_hours < EXCLUDED.verified_hours
        """,
        (
            tenant,
            "6",
            seed["student_name"],
            seed["total_verified_hours"],
            seed["total_credits_awarded"],
            seed["ledger_hash"],
            persist.dumps(seed["breakdown"]),
            _CONVERSION,
        ),
        feature="credits",
    )


def _row_to_ledger(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "student_id": row["student_id"],
        "tenant_id": str(row["tenant_id"]),
        "student_name": row.get("student_name") or row["student_id"],
        "total_verified_hours": float(row["verified_hours"]),
        "total_credits_awarded": float(row["credits_awarded"]),
        "breakdown": persist.as_json(row.get("breakdown")) or [],
        "conversion_rule": row.get("conversion_rule") or _CONVERSION,
        "last_audited_at": (
            row["last_audited_at"].isoformat()
            if hasattr(row.get("last_audited_at"), "isoformat")
            else str(row.get("last_audited_at") or "")
        ),
        "ledger_hash": row.get("verification_hash") or "",
    }


def _tenant_ledgers_mem(tenant: str) -> Dict[str, Dict[str, Any]]:
    _ensure_seeds()
    return _LEDGER_STORE.setdefault(tenant, {})


class CalculateCreditRequest(BaseModel):
    student_id: str = "6"
    additional_hours: float = 15.0
    activity_name: str = "Workshop Simulation Exercise"
    award_key: Optional[str] = None  # optional idempotency key
    tenant_id: Optional[str] = None  # ignored


@router.get("/ledger/{student_id}")
def get_credit_ledger(
    student_id: str, session: AuthenticatedSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    effective = require_self_or_staff(session, student_id)

    if persist.use_durable(feature="credits"):
        _ensure_durable_demo(tenant)
        row = persist.fetchone(
            tenant,
            """
            SELECT tenant_id, student_id, student_name, verified_hours,
                   credits_awarded, verification_hash, breakdown,
                   conversion_rule, last_audited_at
            FROM academic_credit_ledger
            WHERE student_id = %s
            """,
            (effective,),
            feature="credits",
        )
        if not row:
            raise AppApiError(
                "Ledger not found",
                code="not_found",
                status_code=404,
            )
        return {"ok": True, "ledger": _row_to_ledger(row)}

    require_ephemeral_bf("credits")
    ledger = _tenant_ledgers_mem(tenant).get(effective)
    if not ledger:
        raise AppApiError(
            "Ledger not found",
            code="not_found",
            status_code=404,
        )
    return {"ok": True, "ledger": ledger}


@router.post("/calculate")
def award_credits(
    payload: CalculateCreditRequest, session: StaffSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    student_id = payload.student_id
    hrs = float(payload.additional_hours)
    cred = round(hrs / 30.0, 2)
    award_key = (payload.award_key or "").strip() or f"award-{uuid4().hex}"
    now = datetime.now(timezone.utc).isoformat()

    if persist.use_durable(feature="credits"):

        def _tx(conn: Any) -> Dict[str, Any]:
            inserted = conn.execute(
                """
                INSERT INTO academic_credit_awards (
                    tenant_id, student_id, award_key, activity_name, hours, credits
                ) VALUES (%s::uuid, %s, %s, %s, %s, %s)
                ON CONFLICT (tenant_id, student_id, award_key) DO NOTHING
                RETURNING hours, credits
                """,
                (tenant, student_id, award_key, payload.activity_name, hrs, cred),
            ).fetchone()

            row = conn.execute(
                """
                SELECT verified_hours, credits_awarded, breakdown, student_name
                FROM academic_credit_ledger
                WHERE student_id = %s
                FOR UPDATE
                """,
                (student_id,),
            ).fetchone()

            if inserted is None:
                # Idempotent replay — return current totals without double-adding.
                if not row:
                    raise AppApiError(
                        "Ledger not found for award replay",
                        code="not_found",
                        status_code=404,
                    )
                return {
                    "hours_added": 0.0,
                    "credits_awarded": 0.0,
                    "new_total_credits": float(row["credits_awarded"]),
                    "idempotent_replay": True,
                }

            if row:
                total_hours = float(row["verified_hours"]) + hrs
                breakdown = persist.as_json(row["breakdown"]) or []
                if not isinstance(breakdown, list):
                    breakdown = []
                breakdown = list(breakdown)
                breakdown.append(
                    {
                        "activity": payload.activity_name,
                        "hours": hrs,
                        "credits": cred,
                        "award_key": award_key,
                    }
                )
                student_name = row["student_name"] or student_id
            else:
                total_hours = hrs
                breakdown = [
                    {
                        "activity": payload.activity_name,
                        "hours": hrs,
                        "credits": cred,
                        "award_key": award_key,
                    }
                ]
                student_name = student_id

            total_credits = round(total_hours / 30.0, 2)
            ledger_hash = hashlib.sha256(
                f"{tenant}:{student_id}:{total_hours}".encode()
            ).hexdigest()
            conn.execute(
                """
                INSERT INTO academic_credit_ledger (
                    tenant_id, student_id, student_name, verified_hours,
                    credits_awarded, verification_hash, breakdown,
                    conversion_rule, last_audited_at
                ) VALUES (
                    %s::uuid, %s, %s, %s, %s, %s, %s::jsonb, %s, %s::timestamptz
                )
                ON CONFLICT (tenant_id, student_id) DO UPDATE SET
                    verified_hours = EXCLUDED.verified_hours,
                    credits_awarded = EXCLUDED.credits_awarded,
                    verification_hash = EXCLUDED.verification_hash,
                    breakdown = EXCLUDED.breakdown,
                    last_audited_at = EXCLUDED.last_audited_at
                """,
                (
                    tenant,
                    student_id,
                    student_name,
                    total_hours,
                    total_credits,
                    ledger_hash,
                    persist.dumps(breakdown),
                    _CONVERSION,
                    now,
                ),
            )
            return {
                "hours_added": hrs,
                "credits_awarded": cred,
                "new_total_credits": total_credits,
                "idempotent_replay": False,
            }

        result = persist.run_in_tenant_tx(tenant, _tx, feature="credits")
        return {
            "ok": True,
            "student_id": student_id,
            "hours_added": result["hours_added"],
            "credits_awarded": result["credits_awarded"],
            "new_total_credits": result["new_total_credits"],
            "award_key": award_key,
            "idempotent_replay": result.get("idempotent_replay", False),
        }

    require_ephemeral_bf("credits")
    ledgers = _tenant_ledgers_mem(tenant)
    ledger = ledgers.setdefault(
        student_id,
        {
            "student_id": student_id,
            "tenant_id": tenant,
            "student_name": student_id,
            "total_verified_hours": 0.0,
            "total_credits_awarded": 0.0,
            "breakdown": [],
            "conversion_rule": _CONVERSION,
            "last_audited_at": now,
            "ledger_hash": "",
        },
    )
    # Ephemeral idempotency via award_key in breakdown
    for item in ledger["breakdown"]:
        if item.get("award_key") == award_key:
            return {
                "ok": True,
                "student_id": student_id,
                "hours_added": 0.0,
                "credits_awarded": 0.0,
                "new_total_credits": ledger["total_credits_awarded"],
                "award_key": award_key,
                "idempotent_replay": True,
            }
    ledger["total_verified_hours"] += hrs
    ledger["total_credits_awarded"] = round(
        ledger["total_verified_hours"] / 30.0, 2
    )
    ledger["breakdown"].append(
        {
            "activity": payload.activity_name,
            "hours": hrs,
            "credits": cred,
            "award_key": award_key,
        }
    )
    ledger["last_audited_at"] = now
    ledger["ledger_hash"] = hashlib.sha256(
        f"{tenant}:{student_id}:{ledger['total_verified_hours']}".encode()
    ).hexdigest()
    return {
        "ok": True,
        "student_id": student_id,
        "hours_added": hrs,
        "credits_awarded": cred,
        "new_total_credits": ledger["total_credits_awarded"],
        "award_key": award_key,
        "idempotent_replay": False,
    }
