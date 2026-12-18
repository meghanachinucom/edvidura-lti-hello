"""BF-09: Calibrated Anonymous Peer Review Service & Router.

Authz
-----
- ``POST /assign`` — staff only; keys ``(tenant_id, assignment_id)``.
- ``POST /submit-grade`` — authenticated; reviewer bound to self unless staff.
"""
from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Optional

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
    resource_key,
    session_tenant_id,
)
from app.modules import enterprise_persist as persist

router = APIRouter(
    prefix="/api/v1/peer-review", tags=["Calibrated Anonymous Peer Review"]
)


def _hash_id(uid: str) -> str:
    return hashlib.sha256(f"{uid}-peer-salt-edvidura".encode()).hexdigest()[:12]


# (tenant_id, assignment_id) -> assignment — ephemeral only
_ASSIGNMENTS: Dict[tuple[str, str], Dict[str, Any]] = {}
_seeds_loaded = False
_SHELL_PAIR = "__assignment__"


def _demo_assignment() -> Dict[str, Any]:
    return {
        "assignment_id": "assign-slice-a",
        "tenant_id": DEMO_SUITE_TENANT,
        "title": "Slice A Math Concept Proof",
        "reviews_required_per_student": 2,
        "calibration_active": True,
        "active_pairs": [
            {
                "pair_id": "pair-1",
                "reviewer_alias": "Peer Evaluator #A8",
                "reviewee_alias": "Student Work #E4",
                "rubric_submitted": True,
                "scores": {"clarity": 9, "accuracy": 8, "balance_model": 10},
                "total_score": 90.0,
                "calibration_weight": 1.15,
            },
            {
                "pair_id": "pair-2",
                "reviewer_alias": "Peer Evaluator #B2",
                "reviewee_alias": "Student Work #E4",
                "rubric_submitted": True,
                "scores": {"clarity": 8, "accuracy": 9, "balance_model": 9},
                "total_score": 86.6,
                "calibration_weight": 0.95,
            },
        ],
    }


def _ensure_seeds() -> None:
    global _seeds_loaded
    if _seeds_loaded:
        return
    _seeds_loaded = True
    if not demo_seeds_enabled():
        return
    _ASSIGNMENTS[resource_key(DEMO_SUITE_TENANT, "assign-slice-a")] = _demo_assignment()


def _upsert_assignment_db(tenant: str, rec: Dict[str, Any]) -> None:
    def _tx(conn: Any) -> None:
        existing = conn.execute(
            """
            SELECT id FROM peer_reviews
            WHERE assignment_id = %s
              AND (pair_id IS NULL OR pair_id = %s)
            FOR UPDATE
            """,
            (rec["assignment_id"], _SHELL_PAIR),
        ).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE peer_reviews
                SET assignment_doc = %s::jsonb, pair_id = %s
                WHERE id = %s
                """,
                (persist.dumps(rec), _SHELL_PAIR, existing["id"]),
            )
        else:
            conn.execute(
                """
                INSERT INTO peer_reviews (
                    tenant_id, assignment_id, reviewer_hash, reviewee_hash,
                    rubric_scores, calibration_weight, pair_id, assignment_doc
                ) VALUES (
                    %s::uuid, %s, '', '', '{}'::jsonb, 1.0, %s, %s::jsonb
                )
                """,
                (
                    tenant,
                    rec["assignment_id"],
                    _SHELL_PAIR,
                    persist.dumps(rec),
                ),
            )

    persist.run_in_tenant_tx(tenant, _tx, feature="peer-review")


def _ensure_durable_demo(tenant: str) -> None:
    if not demo_seeds_enabled() or tenant != DEMO_SUITE_TENANT:
        return
    existing = persist.fetchone(
        tenant,
        """
        SELECT 1 AS ok FROM peer_reviews
        WHERE assignment_id = %s
          AND (pair_id IS NULL OR pair_id = %s)
        LIMIT 1
        """,
        ("assign-slice-a", _SHELL_PAIR),
        feature="peer-review",
    )
    if existing:
        return
    _upsert_assignment_db(tenant, _demo_assignment())


def _get_assignment_db(tenant: str, assignment_id: str) -> Dict[str, Any] | None:
    _ensure_durable_demo(tenant)
    row = persist.fetchone(
        tenant,
        """
        SELECT assignment_doc, assignment_id, tenant_id
        FROM peer_reviews
        WHERE assignment_id = %s
          AND (pair_id IS NULL OR pair_id = %s)
        """,
        (assignment_id, _SHELL_PAIR),
        feature="peer-review",
    )
    if not row:
        return None
    doc = persist.as_json(row.get("assignment_doc")) or {}
    if not isinstance(doc, dict):
        return None
    doc.setdefault("assignment_id", row["assignment_id"])
    doc.setdefault("tenant_id", str(row["tenant_id"]))
    return doc


def _get_assignment_mem(tenant: str, assignment_id: str) -> Dict[str, Any] | None:
    _ensure_seeds()
    return _ASSIGNMENTS.get(resource_key(tenant, assignment_id))


def _get_assignment(tenant: str, assignment_id: str) -> Dict[str, Any] | None:
    if persist.use_durable(feature="peer-review"):
        return _get_assignment_db(tenant, assignment_id)
    require_ephemeral_bf("peer-review")
    return _get_assignment_mem(tenant, assignment_id)


def _tenant_assignments(tenant: str) -> Dict[str, Dict[str, Any]]:
    if persist.use_durable(feature="peer-review"):
        _ensure_durable_demo(tenant)
        rows = persist.fetchall(
            tenant,
            """
            SELECT assignment_id, tenant_id, assignment_doc
            FROM peer_reviews
            WHERE pair_id IS NULL OR pair_id = %s
            """,
            (_SHELL_PAIR,),
            feature="peer-review",
        )
        out: Dict[str, Dict[str, Any]] = {}
        for row in rows:
            doc = persist.as_json(row.get("assignment_doc")) or {}
            if isinstance(doc, dict):
                doc.setdefault("assignment_id", row["assignment_id"])
                doc.setdefault("tenant_id", str(row["tenant_id"]))
                out[row["assignment_id"]] = doc
        return out
    require_ephemeral_bf("peer-review")
    _ensure_seeds()
    return {
        aid: rec
        for (tid, aid), rec in _ASSIGNMENTS.items()
        if tid == tenant
    }


class AssignPeerRequest(BaseModel):
    assignment_id: str = "assign-slice-a"
    student_ids: List[str] = ["6", "student-2", "student-3"]
    reviews_per_student: int = 2
    tenant_id: Optional[str] = None  # ignored


class SubmitPeerGradeRequest(BaseModel):
    pair_id: str
    reviewer_id: str = "6"
    rubric_scores: Dict[str, float]
    qualitative_feedback: str
    tenant_id: Optional[str] = None  # ignored


@router.post("/assign")
def assign_peer_reviews(
    payload: AssignPeerRequest, session: StaffSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    assign_id = payload.assignment_id

    if persist.use_durable(feature="peer-review"):
        rec = _get_assignment_db(tenant, assign_id)
    else:
        require_ephemeral_bf("peer-review")
        rec = _get_assignment_mem(tenant, assign_id)

    if not rec:
        rec = {
            "assignment_id": assign_id,
            "tenant_id": tenant,
            "title": "Peer Review Session",
            "reviews_required_per_student": payload.reviews_per_student,
            "calibration_active": True,
            "active_pairs": [],
        }

    pairs_created = []
    n = len(payload.student_ids)
    sample_prompt = (
        "Solve for x: 3x + 12 = 45 and verify using inverse operations on both sides."
    )
    sample_work = (
        "Given equation: 3x + 12 = 45\n\n"
        "Step 1: Subtract 12 from both sides to isolate the variable term:\n"
        "3x + 12 - 12 = 45 - 12\n"
        "3x = 33\n\n"
        "Step 2: Divide both sides by the coefficient 3:\n"
        "3x / 3 = 33 / 3\n"
        "x = 11\n\n"
        "Step 3: Verification check:\n"
        "3(11) + 12 = 33 + 12 = 45 (LHS = RHS. Verified balanced)."
    )
    for i, sid in enumerate(payload.student_ids):
        for step in range(1, payload.reviews_per_student + 1):
            other_id = payload.student_ids[(i + step) % n]
            pair_entry = {
                "pair_id": f"pair-{assign_id}-{i}-{step}",
                "reviewer_id": sid,
                "reviewee_id": other_id,
                "reviewer_alias": f"Peer Evaluator #{_hash_id(sid)[:4].upper()}",
                "reviewee_alias": f"Student Work #{_hash_id(other_id)[:4].upper()}",
                "problem_prompt": sample_prompt,
                "student_solution": sample_work,
                "rubric_submitted": False,
                "scores": {},
                "total_score": None,
                "calibration_weight": 1.0,
            }
            # Avoid duplicate pair_ids on concurrent/retry assign
            existing_ids = {p.get("pair_id") for p in rec["active_pairs"]}
            if pair_entry["pair_id"] not in existing_ids:
                rec["active_pairs"].append(pair_entry)
                pairs_created.append(pair_entry)
            else:
                pairs_created.append(
                    next(
                        p
                        for p in rec["active_pairs"]
                        if p.get("pair_id") == pair_entry["pair_id"]
                    )
                )

    if persist.use_durable(feature="peer-review"):
        _upsert_assignment_db(tenant, rec)
    else:
        _ASSIGNMENTS[resource_key(tenant, assign_id)] = rec

    first_pair = pairs_created[0] if pairs_created else {}
    return {
        "ok": True,
        "assignment_id": assign_id,
        "pair_id": first_pair.get("pair_id", "pair-1"),
        "peer_alias": first_pair.get("reviewee_alias", "Student Work #E4"),
        "problem_prompt": sample_prompt,
        "student_solution": sample_work,
        "total_pairings_assigned": len(pairs_created),
        "anonymized_pairs": pairs_created,
    }


@router.post("/submit-grade")
def submit_peer_review_grade(
    payload: SubmitPeerGradeRequest, session: AuthenticatedSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    reviewer_id = require_self_or_staff(session, payload.reviewer_id)

    found_pair = None
    found_assign: Dict[str, Any] | None = None
    for assign in _tenant_assignments(tenant).values():
        for pair in assign.get("active_pairs") or []:
            if pair.get("pair_id") == payload.pair_id:
                found_pair = pair
                found_assign = assign
                break
        if found_pair:
            break

    if found_pair and found_pair.get("reviewer_id"):
        if str(found_pair["reviewer_id"]) != reviewer_id and not (
            # staff override already handled by require_self_or_staff on payload
            session.get("is_instructor")
            or session.get("is_school_admin")
        ):
            # Non-staff must match pair reviewer_id when present
            from app.api.app_client.authz import is_staff

            if not is_staff(session):
                raise AppApiError(
                    "Cannot grade another reviewer's pair",
                    code="forbidden",
                    status_code=403,
                )

    if not found_pair:
        found_pair = {
            "pair_id": payload.pair_id,
            "reviewer_id": reviewer_id,
            "reviewer_alias": (
                f"Peer Evaluator #{_hash_id(reviewer_id)[:4].upper()}"
            ),
            "reviewee_alias": "Student Work #E4",
            "rubric_submitted": True,
            "scores": payload.rubric_scores,
            "calibration_weight": 1.05,
        }
        # Attach to a synthetic assignment if needed
        found_assign = {
            "assignment_id": f"orphan-{payload.pair_id}",
            "tenant_id": tenant,
            "title": "Peer Review Session",
            "active_pairs": [found_pair],
            "calibration_active": True,
            "reviews_required_per_student": 1,
        }

    raw_avg = sum(payload.rubric_scores.values()) / max(
        len(payload.rubric_scores), 1
    )
    calibrated_score = round(
        raw_avg * found_pair.get("calibration_weight", 1.0), 1
    )

    found_pair["rubric_submitted"] = True
    found_pair["scores"] = payload.rubric_scores
    found_pair["total_score"] = calibrated_score
    found_pair["feedback"] = payload.qualitative_feedback
    found_pair["reviewer_id"] = reviewer_id

    if found_assign is not None:
        if persist.use_durable(feature="peer-review"):
            _upsert_assignment_db(tenant, found_assign)
        else:
            _ASSIGNMENTS[
                resource_key(tenant, found_assign["assignment_id"])
            ] = found_assign

    return {
        "ok": True,
        "pair_id": payload.pair_id,
        "raw_average": round(raw_avg, 1),
        "calibrated_score": calibrated_score,
        "status": "Peer Review Recorded (Identity Anonymized)",
    }
