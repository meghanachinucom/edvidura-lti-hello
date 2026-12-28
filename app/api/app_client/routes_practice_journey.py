"""Practice Journey App API routes."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.api.app_client.auth import LearnerSession
from app.api.app_client.authz import (
    is_staff as _is_staff,
    practice_journey_subject as _pj_subject,
    require_staff as _require_staff,
)
from app.api.app_client.envelope import json_safe, ok
from app.api.app_client.errors import AppApiError

router = APIRouter(prefix="/api/v1/app", tags=["Practice Journey"])


class PracticeJourneyPrereqIn(BaseModel):
    # Optional; learners are always bound to session subject. Staff may override.
    subject: str = Field("", max_length=120)
    theory: bool = True
    safety: bool = True
    drills: bool = True
    safety_confirmed_by: str = Field("instructor-1", max_length=120)
    consent_recording: bool = True
    goal: str = Field("", max_length=255)
    pace: str = Field("normal", pattern="^(slow|normal|fast)$")


class PracticeJourneySubmitIn(BaseModel):
    task_id: str = Field(..., min_length=1, max_length=120)
    subject: str = Field("", max_length=120)
    media_ref: str = Field(..., min_length=1, max_length=500)
    media_kind: str | None = Field(None, pattern="^(photo|video)$")
    learner_name: str = Field("", max_length=255)
    pretend: bool = False
    attempt_meta: dict[str, Any] = Field(default_factory=dict)


class PracticeJourneyDecideIn(BaseModel):
    evidence_id: str = Field(..., min_length=1, max_length=64)
    decision: str = Field(..., min_length=1, max_length=40)
    message: str = Field("", max_length=2000)
    skip_vr: bool = False
    in_person_notes: str = Field("", max_length=2000)
    finding_overrides: list[dict[str, Any]] = Field(default_factory=list)


@router.get("/practice-journey/tasks")
def app_practice_journey_tasks(session: LearnerSession) -> Any:
    from app.modules import practice_journey as pj

    return ok({"tasks": json_safe(pj.list_tasks(scenario="welding"))})


@router.get("/practice-journey/learner")
def app_practice_journey_learner(
    session: LearnerSession,
    subject: str = Query("", max_length=120),
) -> Any:
    from app.modules import practice_journey as pj

    tid = session.get("tenant_id")
    if not tid:
        raise AppApiError("Session required", code="unauthorized", status_code=401)
    sub = _pj_subject(session, subject)
    return ok({"learner": json_safe(pj.get_learner(tid, sub))})


@router.post("/practice-journey/prerequisites")
def app_practice_journey_prereq(
    payload: PracticeJourneyPrereqIn, session: LearnerSession
) -> Any:
    from app.modules import practice_journey as pj

    tid = session.get("tenant_id")
    if not tid:
        raise AppApiError("Session required", code="unauthorized", status_code=401)
    sub = _pj_subject(session, payload.subject)
    learner = pj.complete_prerequisites(
        tid,
        sub,
        theory=payload.theory,
        safety=payload.safety,
        drills=payload.drills,
        safety_confirmed_by=payload.safety_confirmed_by,
        consent_recording=payload.consent_recording,
        goal=payload.goal,
        pace=payload.pace,
    )
    return ok({"learner": json_safe(learner)})


@router.post("/practice-journey/submit")
def app_practice_journey_submit(
    payload: PracticeJourneySubmitIn, session: LearnerSession
) -> Any:
    from app.modules import practice_journey as pj

    tid = session.get("tenant_id")
    if not tid:
        raise AppApiError("Session required", code="unauthorized", status_code=401)
    if payload.pretend and not _is_staff(session):
        raise AppApiError("Staff only for pretend submissions", code="staff_required", status_code=403)
    sub = _pj_subject(session, payload.subject)
    try:
        result = pj.submit_evidence(
            tid,
            task_id=payload.task_id,
            subject=sub,
            media_ref=payload.media_ref,
            media_kind=payload.media_kind,
            learner_name=payload.learner_name
            or str(session.get("learner_name") or session.get("name") or ""),
            pretend=payload.pretend,
            attempt_meta=payload.attempt_meta,
        )
    except ValueError as exc:
        raise AppApiError(str(exc), code="practice_submit_failed", status_code=400) from exc
    return ok(json_safe(result))


@router.get("/practice-journey/queue")
def app_practice_journey_queue(
    session: LearnerSession,
    include_pretend: bool = Query(False),
) -> Any:
    from app.modules import practice_journey as pj

    tid = session.get("tenant_id")
    if not tid:
        raise AppApiError("Session required", code="unauthorized", status_code=401)
    _require_staff(session, message="Staff access required")
    return ok(
        {
            "queue": json_safe(
                pj.list_queue(tid, include_pretend=include_pretend and _is_staff(session))
            )
        }
    )


@router.get("/practice-journey/journey")
def app_practice_journey_journey(
    session: LearnerSession,
    subject: str = Query("", max_length=120),
) -> Any:
    from app.modules import practice_journey as pj

    tid = session.get("tenant_id")
    if not tid:
        raise AppApiError("Session required", code="unauthorized", status_code=401)
    sub = _pj_subject(session, subject)
    return ok({"items": json_safe(pj.journey_for_subject(tid, sub)), "subject": sub})


@router.get("/practice-journey/evidence")
def app_practice_journey_evidence(
    session: LearnerSession,
    subject: str = Query("", max_length=120),
    include_pretend: bool = Query(False),
) -> Any:
    from app.modules import practice_journey as pj

    tid = session.get("tenant_id")
    if not tid:
        raise AppApiError("Session required", code="unauthorized", status_code=401)
    if _is_staff(session):
        sub = (subject or "").strip() or None
    else:
        sub = _pj_subject(session, subject)
        include_pretend = False
    return ok(
        {
            "items": json_safe(
                pj.list_evidence(tid, subject=sub, include_pretend=include_pretend)
            )
        }
    )


@router.post("/practice-journey/decide")
def app_practice_journey_decide(
    payload: PracticeJourneyDecideIn, session: LearnerSession
) -> Any:
    from app.modules import practice_journey as pj

    _require_staff(session, message="Staff access required")
    tid = session.get("tenant_id")
    if not tid:
        raise AppApiError("Session required", code="unauthorized", status_code=401)
    try:
        result = pj.decide_evidence(
            tid,
            evidence_id=payload.evidence_id,
            instructor_subject=str(session.get("subject") or "instructor"),
            decision=payload.decision,
            message=payload.message,
            skip_vr=payload.skip_vr,
            finding_overrides=payload.finding_overrides,
            in_person_notes=payload.in_person_notes,
        )
    except ValueError as exc:
        raise AppApiError(str(exc), code="practice_decide_failed", status_code=400) from exc
    return ok(json_safe(result))


@router.get("/practice-journey/readiness")
def app_practice_journey_readiness(
    session: LearnerSession,
    subject: str = Query("", max_length=120),
) -> Any:
    from app.modules import practice_journey as pj

    tid = session.get("tenant_id")
    if not tid:
        raise AppApiError("Session required", code="unauthorized", status_code=401)
    sub = _pj_subject(session, subject)
    return ok({"readiness": json_safe(pj.readiness_report(tid, sub))})


