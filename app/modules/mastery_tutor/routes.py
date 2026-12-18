"""FastAPI Router for Guided Mastery Tutor (Phase 1 Engine).

Learner self-access by default; staff may act for a subject in their tenant.
Mastery state is tenant-scoped and ephemeral-gated in the service layer.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.enterprise_auth import (
    AuthenticatedSession,
    require_self_or_staff,
    session_tenant_id,
)
from app.modules.mastery_tutor import service

router = APIRouter(prefix="/api/v1/app/tutor", tags=["Mastery Tutor"])


class DiagnosticRequest(BaseModel):
    skill_id: Optional[str] = None
    answers: Optional[Dict[str, int]] = None
    subject: Optional[str] = None


class TurnRequest(BaseModel):
    skill_id: str = "solve-linear"
    step: int = 1
    answer: str = ""
    mode: str = "guided"
    language: str = "en-IN"
    subject: Optional[str] = None


@router.get("/skill-tree")
def get_skill_tree(
    session: AuthenticatedSession,
    subject: Optional[str] = None,
) -> Any:
    """Return learner skill tree with Levels 0 to 5, status tags, and lock state."""
    tenant = session_tenant_id(session)
    effective = require_self_or_staff(session, subject)
    skills = service.get_learner_skills(tenant_id=tenant, subject=effective)
    return {
        "ok": True,
        "subject": effective,
        "skills": skills,
        "total_skills": len(skills),
    }


@router.get("/reviews-due")
def get_reviews_due(
    session: AuthenticatedSession,
    subject: Optional[str] = None,
) -> Any:
    """Return skills due for quick 2-minute daily refresher."""
    tenant = session_tenant_id(session)
    effective = require_self_or_staff(session, subject)
    due = service.get_reviews_due(tenant_id=tenant, subject=effective)
    return {
        "ok": True,
        "subject": effective,
        "count": len(due),
        "reviews": due,
    }


@router.post("/diagnostic")
def run_diagnostic(req: DiagnosticRequest, session: AuthenticatedSession) -> Any:
    """Provide placement questions or evaluate answers to calibrate starting mastery level."""
    tenant = session_tenant_id(session)
    effective = require_self_or_staff(session, req.subject)
    return service.run_diagnostic_placement(
        tenant_id=tenant,
        subject=effective,
        skill_id=req.skill_id,
        answers=req.answers,
    )


@router.post("/turn")
def tutor_turn(req: TurnRequest, session: AuthenticatedSession) -> Any:
    """Stateful single question turn controller with 3-step hint ladder."""
    tenant = session_tenant_id(session)
    effective = require_self_or_staff(session, req.subject)
    return service.execute_tutor_turn(
        tenant_id=tenant,
        subject=effective,
        skill_id=req.skill_id,
        step=req.step,
        answer=req.answer,
        mode=req.mode,
        language=req.language,
    )
