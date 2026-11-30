"""HTTP API for the standalone practice journey app."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app import domain as pe

router = APIRouter(prefix="/api/v1", tags=["practice-journey"])

DEFAULT_TENANT = UUID("00000000-0000-0000-0000-000000000001")


class SeedBody(BaseModel):
    tenant_id: UUID = DEFAULT_TENANT


class PrereqBody(BaseModel):
    tenant_id: UUID = DEFAULT_TENANT
    subject: str
    theory: bool = True
    safety: bool = True
    drills: bool = True
    safety_confirmed_by: str = "instructor-1"
    consent_recording: bool = True


class GoalBody(BaseModel):
    tenant_id: UUID = DEFAULT_TENANT
    subject: str
    goal: str
    pace: str = "normal"


class SubmitBody(BaseModel):
    tenant_id: UUID = DEFAULT_TENANT
    task_id: str
    subject: str
    media_ref: str
    media_kind: str | None = None
    learner_name: str = ""
    pretend: bool = False
    attempt_meta: dict[str, Any] = Field(default_factory=dict)


class DecideBody(BaseModel):
    tenant_id: UUID = DEFAULT_TENANT
    evidence_id: str
    instructor_subject: str
    decision: str = Field(description="repeat | reinforce | advance | coach_in_person")
    message: str = ""
    in_person_notes: str = ""
    finding_overrides: list[dict[str, Any]] = Field(default_factory=list)
    skip_vr: bool = False
    confirm_level_unlock: bool = False
    soundness_from_instructor: bool | None = None


class ActivityBody(BaseModel):
    tenant_id: UUID = DEFAULT_TENANT
    subject: str
    kind: str
    skill: str
    item_id: str = ""
    viewed: bool = False
    completed: bool = False
    check_answer: str = ""
    vr_score: float | None = None
    minutes: float | None = None


class RequestBody(BaseModel):
    tenant_id: UUID = DEFAULT_TENANT
    subject: str
    kind: str
    message: str
    evidence_id: str | None = None


class AutoRuleBody(BaseModel):
    tenant_id: UUID = DEFAULT_TENANT
    kind: str = "low_risk_encourage"
    enabled: bool = True
    rule_id: str | None = None


class UnlockBody(BaseModel):
    tenant_id: UUID = DEFAULT_TENANT
    subject: str
    cell: str
    instructor_subject: str


class PretendBody(BaseModel):
    tenant_id: UUID = DEFAULT_TENANT
    seed: int = 42
    scenario: str = "welding"
    max_new_decisions: int = 100
    effect_size: float = 0.15
    expert_decisions: dict[str, str] = Field(default_factory=dict)


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "app": "practice-journey"}


@router.post("/tasks/seed")
def seed_tasks(body: SeedBody) -> dict[str, Any]:
    tasks = pe.ensure_default_tasks(body.tenant_id)
    return {
        "ok": True,
        "tasks": tasks,
        "photo_guide": pe.photo_guide(),
        "video_guide": pe.video_guide(),
    }


@router.get("/tasks")
def list_tasks(tenant_id: UUID = DEFAULT_TENANT) -> dict[str, Any]:
    return {"tasks": pe.get_memory_store().list_tasks(tenant_id)}


@router.post("/prerequisites")
def prerequisites(body: PrereqBody) -> dict[str, Any]:
    row = pe.complete_prerequisites(
        body.tenant_id,
        body.subject,
        theory=body.theory,
        safety=body.safety,
        drills=body.drills,
        safety_confirmed_by=body.safety_confirmed_by,
        consent_recording=body.consent_recording,
    )
    return {"ok": True, "learner": row}


@router.post("/goal")
def goal(body: GoalBody) -> dict[str, Any]:
    return {
        "ok": True,
        "learner": pe.set_learner_goal(body.tenant_id, body.subject, goal=body.goal, pace=body.pace),
    }


@router.post("/submit")
def submit(body: SubmitBody) -> dict[str, Any]:
    try:
        return pe.submit_evidence(
            body.tenant_id,
            task_id=body.task_id,
            subject=body.subject,
            media_ref=body.media_ref,
            media_kind=body.media_kind,
            learner_name=body.learner_name,
            pretend=body.pretend,
            attempt_meta=body.attempt_meta,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/queue")
def queue(tenant_id: UUID = DEFAULT_TENANT, pretend: bool = False) -> dict[str, Any]:
    return {"pretend": pretend, "items": pe.instructor_queue(tenant_id, pretend=pretend)}


@router.post("/decide")
def decide(body: DecideBody) -> dict[str, Any]:
    try:
        return pe.decide(
            body.tenant_id,
            evidence_id=body.evidence_id,
            instructor_subject=body.instructor_subject,
            decision=body.decision,
            message=body.message,
            in_person_notes=body.in_person_notes,
            finding_overrides=body.finding_overrides,
            skip_vr=body.skip_vr,
            confirm_level_unlock=body.confirm_level_unlock,
            soundness_from_instructor=body.soundness_from_instructor,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/journey")
def journey(subject: str, tenant_id: UUID = DEFAULT_TENANT) -> dict[str, Any]:
    return pe.journey_for_subject(tenant_id, subject)


@router.get("/readiness")
def readiness(subject: str, tenant_id: UUID = DEFAULT_TENANT) -> dict[str, Any]:
    return pe.readiness_report(tenant_id, subject)


@router.post("/activity")
def activity(body: ActivityBody) -> dict[str, Any]:
    row = pe.record_activity_result(
        body.tenant_id,
        subject=body.subject,
        kind=body.kind,
        skill=body.skill,
        item_id=body.item_id,
        viewed=body.viewed,
        completed=body.completed,
        check_answer=body.check_answer,
        vr_score=body.vr_score,
        minutes=body.minutes,
    )
    return {"ok": True, "result": row}


@router.post("/alerts/refresh")
def alerts_refresh(body: SeedBody) -> dict[str, Any]:
    return {"ok": True, "alerts": pe.refresh_stall_alerts(body.tenant_id)}


@router.post("/requests")
def requests(body: RequestBody) -> dict[str, Any]:
    try:
        row = pe.student_request(
            body.tenant_id,
            subject=body.subject,
            kind=body.kind,
            message=body.message,
            evidence_id=body.evidence_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"ok": True, "request": row}


@router.post("/auto-rules")
def auto_rules(body: AutoRuleBody) -> dict[str, Any]:
    return {
        "ok": True,
        "rule": pe.upsert_auto_rule(
            body.tenant_id, kind=body.kind, enabled=body.enabled, rule_id=body.rule_id
        ),
    }


@router.post("/unlock")
def unlock(body: UnlockBody) -> dict[str, Any]:
    return {
        "ok": True,
        "learner": pe.confirm_cell_unlock(
            body.tenant_id,
            body.subject,
            body.cell,
            instructor_subject=body.instructor_subject,
        ),
    }


@router.get("/ai-agreement")
def ai_agreement(tenant_id: UUID = DEFAULT_TENANT) -> dict[str, Any]:
    return pe.ai_agreement_report(tenant_id)


@router.post("/pretend/run")
def pretend_run(body: PretendBody) -> dict[str, Any]:
    report = pe.run_pretend(
        body.tenant_id,
        seed=body.seed,
        scenario=body.scenario,
        max_new_decisions=body.max_new_decisions,
        effect_size=body.effect_size,
        expert_decisions=body.expert_decisions or None,
    )
    return {"ok": True, "report": report}


@router.get("/pretend/{run_id}")
def pretend_get(run_id: str, tenant_id: UUID = DEFAULT_TENANT) -> dict[str, Any]:
    row = pe.get_pretend_run(tenant_id, run_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pretend run not found")
    return row
