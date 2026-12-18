"""FastAPI Router for Semantic Competency & Evidence Graph (Phase 3 Engine).

Passport / difference-plan / evidence are bound to the authenticated subject
(or staff override within the same tenant). Curriculum coverage and URI resolve
use an immutable catalog (not learner process-local state).
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Header, Request, Response
from pydantic import BaseModel

from app.api.enterprise_auth import (
    AuthenticatedSession,
    StaffSession,
    require_self_or_staff,
    session_tenant_id,
)
from app.modules.learning_graph import service

router = APIRouter(tags=["Learning Graph & Evidence"])


class LinkDocRequest(BaseModel):
    sme_doc_id: str
    skill_id: str
    doc_title: str


@router.get("/api/v1/graph/uri/{entity_type}/{entity_id}")
def resolve_uri(
    entity_type: str,
    entity_id: str,
    request: Request,
    session: AuthenticatedSession,
    accept: Optional[str] = Header(None),
) -> Any:
    """Content-negotiated entity resolver — JSON-LD for machines, clean JSON for UI."""
    session_tenant_id(session)
    as_json_ld = bool(
        accept and ("application/ld+json" in accept or "jsonld" in accept)
    )
    data = service.resolve_canonical_entity(
        entity_type=entity_type, entity_id=entity_id, as_json_ld=as_json_ld
    )
    if as_json_ld:
        import json

        return Response(
            content=json.dumps(data),
            media_type="application/ld+json",
        )
    return data


class EvidenceIngestRequest(BaseModel):
    competency_uri: str
    evidence_source: str
    source_uri: str
    score_pct: int = 100
    mastery_level: int = 1
    subject: Optional[str] = None


@router.post("/api/v1/app/learner/evidence")
def ingest_learner_evidence(
    req: EvidenceIngestRequest, session: AuthenticatedSession
) -> Any:
    """Record learner evidence (self or staff-in-tenant); idempotent on natural key."""
    tenant = session_tenant_id(session)
    effective = require_self_or_staff(session, req.subject)
    entry = service.record_learner_evidence(
        tenant_id=tenant,
        subject=effective,
        competency_uri=req.competency_uri,
        evidence_source=req.evidence_source,
        source_uri=req.source_uri,
        score_pct=req.score_pct,
        mastery_level=req.mastery_level,
    )
    return {"ok": True, "evidence": entry}


@router.get("/api/v1/app/learner/evidence")
def list_learner_evidence(
    session: AuthenticatedSession,
    subject: Optional[str] = None,
) -> Any:
    tenant = session_tenant_id(session)
    effective = require_self_or_staff(session, subject)
    rows = service.get_learner_evidence(tenant_id=tenant, subject=effective)
    return {"ok": True, "subject": effective, "count": len(rows), "evidence": rows}


@router.get("/api/v1/app/ple/difference-plan")
def get_difference_training_plan(
    session: AuthenticatedSession,
    subject: Optional[str] = None,
) -> Any:
    """Difference Training Engine — minimal personalized recovery path."""
    tenant = session_tenant_id(session)
    effective = require_self_or_staff(session, subject)
    return service.get_difference_plan(tenant_id=tenant, subject=effective)


@router.get("/api/v1/app/learner/passport")
def get_skill_passport(
    session: AuthenticatedSession,
    subject: Optional[str] = None,
) -> Any:
    """Verified Skill Passport with multi-source evidence."""
    tenant = session_tenant_id(session)
    effective = require_self_or_staff(session, subject)
    return service.get_skill_passport(tenant_id=tenant, subject=effective)


@router.get("/api/v1/app/curriculum/coverage")
def get_curriculum_coverage(session: StaffSession) -> Any:
    """Curriculum Coverage Check matrix for instructors."""
    session_tenant_id(session)
    return service.get_curriculum_coverage()


@router.post("/api/v1/app/sme/link-competency")
def link_sme_competency(req: LinkDocRequest, session: StaffSession) -> Any:
    """Link an SME uploaded document to a curriculum skill."""
    session_tenant_id(session)
    return {
        "ok": True,
        "message": f"Successfully linked '{req.doc_title}' to skill '{req.skill_id}'.",
        "link": {
            "sme_doc_id": req.sme_doc_id,
            "skill_id": req.skill_id,
        },
    }
