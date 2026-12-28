"""BF-02: Unified Rubric Grader & Annotations Service & Router.

Staff-only, tenant-scoped. Store keys are ``(tenant_id, submission_id)``.
Demo seed loads only when ``demo_seeds_enabled()``. Durable via Postgres when
available; ephemeral gated by ``require_ephemeral_bf`` otherwise.
"""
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

router = APIRouter(prefix="/api/v1/grader", tags=["Unified Rubric Grader"])

# (tenant_id, submission_id) -> submission — ephemeral only
_SUBMISSIONS: Dict[tuple[str, str], Dict[str, Any]] = {}
_seeds_loaded = False


def _demo_submission() -> Dict[str, Any]:
    return {
        "submission_id": "sub-alice-slice-a",
        "tenant_id": DEMO_SUITE_TENANT,
        "student_id": "6",
        "student_name": "Alice Nguyen",
        "assignment_title": "Class 8 Slice A Assessment: Linear Foundations",
        "submitted_at": datetime.now(timezone.utc).isoformat(),
        "is_muted": True,
        "overall_grade": 92.0,
        "rubric": [
            {
                "id": "crit-balance",
                "title": "Application of Balance Scale Model",
                "max_score": 25,
                "awarded_score": 24,
                "feedback": (
                    "Flawless demonstration of symmetric operations on both sides."
                ),
            },
            {
                "id": "crit-isolation",
                "title": "Variable Isolation & Algebraic Steps",
                "max_score": 35,
                "awarded_score": 33,
                "feedback": (
                    "Correct division of coefficient, clearly documented steps."
                ),
            },
            {
                "id": "crit-real-world",
                "title": "Applied Word Problem Formulation",
                "max_score": 40,
                "awarded_score": 35,
                "feedback": (
                    "Minor unit label omission in step 3; conceptual model was exact."
                ),
            },
        ],
        "instructor_notes": (
            "Outstanding engagement with Ask Vidura during the study prep."
        ),
    }


def _ensure_seeds() -> None:
    global _seeds_loaded
    if _seeds_loaded:
        return
    _seeds_loaded = True
    if not demo_seeds_enabled():
        return
    key = resource_key(DEMO_SUITE_TENANT, "sub-alice-slice-a")
    _SUBMISSIONS[key] = _demo_submission()


def _ensure_durable_demo(tenant: str) -> None:
    if not demo_seeds_enabled() or tenant != DEMO_SUITE_TENANT:
        return
    sub = _demo_submission()
    persist.execute(
        tenant,
        """
        INSERT INTO speedgrader_annotations (
            tenant_id, submission_id, grader_id, student_id, student_name,
            assignment_title, overall_grade, instructor_notes, is_muted,
            rubric_scores, doc
        ) VALUES (
            %s::uuid, %s, 'seed', %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb
        )
        ON CONFLICT (tenant_id, submission_id) DO NOTHING
        """,
        (
            tenant,
            sub["submission_id"],
            sub["student_id"],
            sub["student_name"],
            sub["assignment_title"],
            sub["overall_grade"],
            sub["instructor_notes"],
            True,
            persist.dumps(sub["rubric"]),
            persist.dumps({"submitted_at": sub["submitted_at"]}),
        ),
        feature="grader",
    )


def _row_to_submission(row: Dict[str, Any]) -> Dict[str, Any]:
    doc = persist.as_json(row.get("doc")) or {}
    rubric = persist.as_json(row.get("rubric_scores")) or doc.get("rubric") or []
    if isinstance(rubric, dict):
        rubric = list(rubric.values()) if rubric else []
    return {
        "submission_id": row["submission_id"],
        "tenant_id": str(row["tenant_id"]),
        "student_id": row.get("student_id") or doc.get("student_id") or "",
        "student_name": row.get("student_name") or doc.get("student_name") or "",
        "assignment_title": row.get("assignment_title")
        or doc.get("assignment_title")
        or "",
        "submitted_at": doc.get("submitted_at"),
        "is_muted": bool(row.get("is_muted", True)),
        "overall_grade": float(row["overall_grade"])
        if row.get("overall_grade") is not None
        else 0.0,
        "rubric": rubric if isinstance(rubric, list) else [],
        "instructor_notes": row.get("instructor_notes") or "",
        "published_at": (
            row["published_at"].isoformat()
            if hasattr(row.get("published_at"), "isoformat")
            else row.get("published_at")
        ),
    }


def _get_submission_db(submission_id: str, tenant: str) -> Dict[str, Any] | None:
    _ensure_durable_demo(tenant)
    row = persist.fetchone(
        tenant,
        """
        SELECT id, tenant_id, submission_id, grader_id, student_id, student_name,
               assignment_title, overall_grade, instructor_notes, is_muted,
               published_at, rubric_scores, doc
        FROM speedgrader_annotations
        WHERE submission_id = %s
        """,
        (submission_id,),
        feature="grader",
    )
    return _row_to_submission(row) if row else None


def _get_submission_mem(submission_id: str, tenant: str) -> Dict[str, Any] | None:
    _ensure_seeds()
    return _SUBMISSIONS.get(resource_key(tenant, submission_id))


def _get_submission(submission_id: str, tenant: str) -> Dict[str, Any] | None:
    if persist.use_durable(feature="grader"):
        return _get_submission_db(submission_id, tenant)
    require_ephemeral_bf("grader")
    return _get_submission_mem(submission_id, tenant)


def _put_submission_mem(tenant: str, submission_id: str, sub: Dict[str, Any]) -> None:
    _ensure_seeds()
    _SUBMISSIONS[resource_key(tenant, submission_id)] = sub


class RubricScoreItem(BaseModel):
    criteria_id: str
    awarded_score: float
    feedback: Optional[str] = None


class SaveAnnotationRequest(BaseModel):
    submission_id: str
    rubric_scores: List[RubricScoreItem]
    instructor_notes: Optional[str] = None
    is_muted: Optional[bool] = True
    tenant_id: Optional[str] = None  # ignored


class PublishGradesRequest(BaseModel):
    submission_id: str
    release_notification: bool = True
    tenant_id: Optional[str] = None  # ignored


@router.get("/submissions/{id}")
def get_submission_grading(id: str, session: StaffSession) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    if not persist.use_durable(feature="grader"):
        require_ephemeral_bf("grader")
    sub = _get_submission(id, tenant)
    if not sub:
        raise AppApiError(
            "Submission not found",
            code="not_found",
            status_code=404,
        )
    return {"ok": True, "submission": sub}


@router.post("/annotations")
def save_rubric_annotation(
    payload: SaveAnnotationRequest, session: StaffSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    grader_id = str(session.get("subject") or "staff")
    total_awarded = sum(r.awarded_score for r in payload.rubric_scores)
    rubric_payload = [
        {
            "id": r.criteria_id,
            "awarded_score": r.awarded_score,
            "feedback": r.feedback,
        }
        for r in payload.rubric_scores
    ]
    notes = payload.instructor_notes
    muted = True if payload.is_muted is None else bool(payload.is_muted)

    if persist.use_durable(feature="grader"):
        existing = _get_submission_db(payload.submission_id, tenant)
        student_id = (existing or {}).get("student_id") or "6"
        student_name = (existing or {}).get("student_name") or "Alice Nguyen"
        title = (existing or {}).get("assignment_title") or "Class 8 Assignment"
        final_notes = (
            notes
            if notes is not None
            else (existing or {}).get("instructor_notes") or ""
        )
        persist.execute(
            tenant,
            """
            INSERT INTO speedgrader_annotations (
                tenant_id, submission_id, grader_id, student_id, student_name,
                assignment_title, overall_grade, instructor_notes, is_muted,
                rubric_scores, doc
            ) VALUES (
                %s::uuid, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb
            )
            ON CONFLICT (tenant_id, submission_id) DO UPDATE SET
                grader_id = EXCLUDED.grader_id,
                overall_grade = EXCLUDED.overall_grade,
                instructor_notes = EXCLUDED.instructor_notes,
                is_muted = EXCLUDED.is_muted,
                rubric_scores = EXCLUDED.rubric_scores,
                doc = EXCLUDED.doc
            """,
            (
                tenant,
                payload.submission_id,
                grader_id,
                student_id,
                student_name,
                title,
                total_awarded,
                final_notes,
                muted,
                persist.dumps(rubric_payload),
                persist.dumps(
                    {
                        "submitted_at": (existing or {}).get("submitted_at")
                        or datetime.now(timezone.utc).isoformat()
                    }
                ),
            ),
            feature="grader",
        )
        is_muted = muted
    else:
        require_ephemeral_bf("grader")
        sub = _get_submission_mem(payload.submission_id, tenant)
        if not sub:
            sub = {
                "submission_id": payload.submission_id,
                "tenant_id": tenant,
                "student_id": "6",
                "student_name": "Alice Nguyen",
                "assignment_title": "Class 8 Assignment",
                "is_muted": True,
                "overall_grade": 0.0,
                "rubric": [],
            }
            _put_submission_mem(tenant, payload.submission_id, sub)
        sub["overall_grade"] = total_awarded
        if notes is not None:
            sub["instructor_notes"] = notes
        if payload.is_muted is not None:
            sub["is_muted"] = payload.is_muted
        is_muted = bool(sub["is_muted"])

    return {
        "ok": True,
        "submission_id": payload.submission_id,
        "total_grade": total_awarded,
        "is_muted": is_muted,
        "status": (
            "Saved (Muted - hidden from student)"
            if is_muted
            else "Saved (Published)"
        ),
    }


@router.post("/publish-grades")
def publish_grades(
    payload: PublishGradesRequest, session: StaffSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    published_at = datetime.now(timezone.utc).isoformat()

    if persist.use_durable(feature="grader"):
        n = persist.execute_rowcount(
            tenant,
            """
            UPDATE speedgrader_annotations
            SET is_muted = FALSE, published_at = %s::timestamptz
            WHERE submission_id = %s
            """,
            (published_at, payload.submission_id),
            feature="grader",
        )
        if n == 0:
            raise AppApiError(
                "Submission not found",
                code="not_found",
                status_code=404,
            )
    else:
        require_ephemeral_bf("grader")
        sub = _get_submission_mem(payload.submission_id, tenant)
        if not sub:
            raise AppApiError(
                "Submission not found",
                code="not_found",
                status_code=404,
            )
        sub["is_muted"] = False
        sub["published_at"] = published_at

    return {
        "ok": True,
        "submission_id": payload.submission_id,
        "status": "Published to Learner Portal",
        "released_at": published_at,
    }
