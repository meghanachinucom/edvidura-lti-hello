"""BF-10: In-Video Interactive Checkpoints & Video Telemetry.

Tenant-owned cue points live in ``video_cue_points`` (RLS), keyed by
``(tenant_id, video_id, timestamp_seconds)``.

Immutable curriculum defaults (``_CURRICULUM_CUES``) are shared read-only
fallbacks when a tenant has no durable cues for a video — they are never
mutated by tenant writes and are not a cross-tenant store for editable data.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.app_client.errors import AppApiError
from app.api.enterprise_auth import (
    AuthenticatedSession,
    StaffSession,
    require_ephemeral_bf,
    require_self_or_staff,
    session_tenant_id,
)
from app.modules import enterprise_persist as persist
from app.modules.xapi.service import record_statement

router = APIRouter(prefix="/api/v1/video", tags=["Interactive Video Checkpoints"])

# Immutable curriculum catalog — not tenant-mutable business data.
_CURRICULUM_CUES: Dict[str, List[Dict[str, Any]]] = {
    "les-transformer": [
        {
            "id": "cue-trans-1",
            "video_id": "les-transformer",
            "timestamp_seconds": 45,
            "is_blocking": True,
            "question": "What is the primary function of the laminated iron core in a transformer?",
            "options": [
                "Conduct alternating electric current",
                "Provide a low-reluctance magnetic flux path",
                "Radiate excess thermal energy",
                "Electrically insulate primary from secondary",
            ],
            "correct_index": 1,
            "explanation": (
                "The laminated steel core guides magnetic flux efficiently "
                "with minimal eddy current losses."
            ),
        },
        {
            "id": "cue-trans-2",
            "video_id": "les-transformer",
            "timestamp_seconds": 120,
            "is_blocking": True,
            "question": (
                "In an ideal step-up transformer, what happens to current as voltage increases?"
            ),
            "options": [
                "Current increases proportionally",
                "Current decreases to conserve power (P = V * I)",
                "Current remains completely constant",
            ],
            "correct_index": 1,
            "explanation": (
                "Because power P = V * I is conserved, stepping up voltage steps down current."
            ),
        },
    ],
    "default": [
        {
            "id": "cue-gen-1",
            "video_id": "default",
            "timestamp_seconds": 30,
            "is_blocking": True,
            "question": "Which principle guarantees that energy cannot be created or destroyed?",
            "options": ["Ohm's Law", "Law of Conservation of Energy", "Coulomb's Law"],
            "correct_index": 1,
            "explanation": (
                "The Law of Conservation of Energy states total energy remains "
                "constant in an isolated system."
            ),
        }
    ],
}

# Dev/test ephemeral tenant cue overrides — never used in production-like envs.
_EPHEMERAL_TENANT_CUES: Dict[tuple[str, str], List[Dict[str, Any]]] = {}


# Back-compat alias for tests that cleared the old process-local name.
_CUE_POINTS = _CURRICULUM_CUES


class VideoTelemetry(BaseModel):
    video_id: str
    user_id: str = "6"
    event_type: str  # play, pause, seeked, checkpoint_answered, completed
    timestamp_seconds: float
    metadata: Optional[Dict[str, Any]] = None


class CuePointIn(BaseModel):
    id: Optional[str] = None
    timestamp_seconds: int = Field(..., ge=0)
    is_blocking: bool = True
    question: str
    options: List[str] = Field(default_factory=list)
    correct_index: int = 0
    explanation: str = ""


class CuePointsReplaceRequest(BaseModel):
    cues: List[CuePointIn] = Field(default_factory=list)
    tenant_id: Optional[str] = Field(
        None, description="Ignored — session tenant always wins"
    )


def _curriculum_cues(video_id: str) -> List[Dict[str, Any]]:
    return list(_CURRICULUM_CUES.get(video_id) or _CURRICULUM_CUES.get("default", []))


def _payload_to_cue(video_id: str, row: Dict[str, Any]) -> Dict[str, Any]:
    payload = persist.as_json(row.get("question_payload")) or {}
    if not isinstance(payload, dict):
        payload = {}
    cue_id = payload.get("id") or f"cue-{row.get('id') or persist.new_resource_id()[:8]}"
    return {
        "id": cue_id,
        "video_id": video_id,
        "timestamp_seconds": int(row["timestamp_seconds"]),
        "is_blocking": bool(row.get("is_blocking", True)),
        "question": payload.get("question") or "",
        "options": list(payload.get("options") or []),
        "correct_index": int(payload.get("correct_index") or payload.get("correct") or 0),
        "explanation": payload.get("explanation") or "",
    }


def _load_tenant_cues_db(tenant: str, video_id: str) -> List[Dict[str, Any]]:
    rows = persist.fetchall(
        tenant,
        """
        SELECT id, video_id, timestamp_seconds, question_payload, is_blocking
        FROM video_cue_points
        WHERE video_id = %s
        ORDER BY timestamp_seconds ASC, id ASC
        """,
        (video_id,),
        feature="video cues",
    )
    return [_payload_to_cue(video_id, r) for r in rows]


def _replace_tenant_cues_db(
    tenant: str, video_id: str, cues: List[CuePointIn]
) -> List[Dict[str, Any]]:
    """Atomic replace of all cues for (tenant, video_id)."""

    def _work(conn: Any) -> List[Dict[str, Any]]:
        conn.execute(
            "DELETE FROM video_cue_points WHERE video_id = %s",
            (video_id,),
        )
        out: List[Dict[str, Any]] = []
        for c in cues:
            cue_id = (c.id or "").strip() or f"cue-{persist.new_resource_id()}"
            payload = {
                "id": cue_id,
                "question": c.question,
                "options": c.options,
                "correct_index": c.correct_index,
                "explanation": c.explanation,
            }
            row = conn.execute(
                """
                INSERT INTO video_cue_points (
                    tenant_id, video_id, timestamp_seconds, question_payload,
                    is_blocking, doc
                ) VALUES (
                    %s::uuid, %s, %s, %s::jsonb, %s, '{}'::jsonb
                )
                RETURNING id, video_id, timestamp_seconds, question_payload, is_blocking
                """,
                (
                    tenant,
                    video_id,
                    c.timestamp_seconds,
                    persist.dumps(payload),
                    c.is_blocking,
                ),
            ).fetchone()
            out.append(_payload_to_cue(video_id, dict(row)))
        return out

    return persist.run_in_tenant_tx(tenant, _work, feature="video cues")


@router.get("/{video_id}/cues")
def get_video_cues(video_id: str, session: AuthenticatedSession) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    if persist.use_durable(feature="video cues"):
        cues = _load_tenant_cues_db(tenant, video_id)
        if not cues:
            cues = _curriculum_cues(video_id)
    else:
        require_ephemeral_bf("video cues")
        cues = list(_EPHEMERAL_TENANT_CUES.get((tenant, video_id)) or [])
        if not cues:
            cues = _curriculum_cues(video_id)
    return {
        "ok": True,
        "video_id": video_id,
        "total_cues": len(cues),
        "cues": cues,
    }


@router.put("/{video_id}/cues")
def replace_video_cues(
    video_id: str,
    payload: CuePointsReplaceRequest,
    session: StaffSession,
) -> Dict[str, Any]:
    """Staff: atomically replace tenant-owned cues for a video."""
    tenant = session_tenant_id(session)
    # Reject duplicate timestamps in the request before touching the DB.
    seen: set[int] = set()
    for c in payload.cues:
        if c.timestamp_seconds in seen:
            raise AppApiError(
                "Duplicate cue timestamp in request",
                code="conflict",
                status_code=409,
            )
        seen.add(c.timestamp_seconds)

    if persist.use_durable(feature="video cues"):
        cues = _replace_tenant_cues_db(tenant, video_id, payload.cues)
    else:
        require_ephemeral_bf("video cues")
        cues = [
            {
                "id": (c.id or "").strip() or f"cue-{persist.new_resource_id()}",
                "video_id": video_id,
                "timestamp_seconds": c.timestamp_seconds,
                "is_blocking": c.is_blocking,
                "question": c.question,
                "options": list(c.options),
                "correct_index": c.correct_index,
                "explanation": c.explanation,
            }
            for c in payload.cues
        ]
        _EPHEMERAL_TENANT_CUES[(tenant, video_id)] = cues

    return {
        "ok": True,
        "video_id": video_id,
        "total_cues": len(cues),
        "cues": cues,
    }


@router.delete("/{video_id}/cues")
def delete_video_cues(video_id: str, session: StaffSession) -> Dict[str, Any]:
    """Staff: remove tenant-owned cues (GET falls back to curriculum defaults)."""
    tenant = session_tenant_id(session)
    if persist.use_durable(feature="video cues"):
        n = persist.execute_rowcount(
            tenant,
            "DELETE FROM video_cue_points WHERE video_id = %s",
            (video_id,),
            feature="video cues",
        )
    else:
        require_ephemeral_bf("video cues")
        existed = (tenant, video_id) in _EPHEMERAL_TENANT_CUES
        _EPHEMERAL_TENANT_CUES.pop((tenant, video_id), None)
        n = 1 if existed else 0
    return {"ok": True, "video_id": video_id, "deleted": int(n)}


@router.post("/telemetry")
def record_video_telemetry(
    payload: VideoTelemetry, session: AuthenticatedSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    user_id = require_self_or_staff(session, payload.user_id)
    try:
        stmt = {
            "actor": {
                "account": {"name": user_id, "homePage": "https://edvidura.app"}
            },
            "verb": {
                "id": f"http://adlnet.gov/expapi/verbs/{payload.event_type}",
                "display": {"en-US": payload.event_type},
            },
            "object": {
                "id": f"https://edvidura.app/video/{payload.video_id}",
                "definition": {"name": {"en-US": payload.video_id}},
            },
            "result": {
                "extensions": {
                    "http://edvidura.app/xapi/video/timestamp": payload.timestamp_seconds
                }
            },
        }
        record_statement(tenant_id=tenant, statement=stmt, actor_sub=user_id)
    except Exception:  # noqa: BLE001
        pass

    return {
        "ok": True,
        "event_recorded": payload.event_type,
        "video_id": payload.video_id,
        "timestamp": payload.timestamp_seconds,
    }
