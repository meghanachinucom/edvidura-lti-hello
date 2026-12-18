"""BF-04: Learning Event Stream Firehose Service & Router.

Durable via ``raw_event_stream`` (tenant RLS) when Postgres is available.
Dev/test may fall back to process-local memory when DB is unreachable.

Event identity / idempotency contract
-------------------------------------
* Logical identity within a tenant is ``(tenant_id, event_id)``.
* ``event_id`` is a cryptographically strong id (full UUID hex), optionally
  supplied by the client for at-least-once retry semantics.
* Durable ingest uses ``INSERT ... ON CONFLICT (tenant_id, event_id) DO NOTHING``.
  When the conflict path is taken, the existing row is returned and the
  response is marked ``idempotent_replay=true`` (no second logical event).
* Stream order is deterministic: ``ingested_at DESC, event_id DESC``.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.enterprise_auth import StaffSession, require_ephemeral_bf, session_tenant_id
from app.modules import enterprise_persist as persist

router = APIRouter(prefix="/api/v1/events", tags=["Learning Event Stream Firehose"])

_EVENT_STREAM: List[Dict[str, Any]] = []


def _new_event_id() -> str:
    return f"evt-{persist.new_resource_id()}"


def _entry_from_row(
    *,
    tenant_id: str,
    event_id: str,
    event_type: str,
    actor_id: str,
    object_id: str | None,
    payload_blob: Any,
    ingested_at: Any,
) -> Dict[str, Any]:
    body = persist.as_json(payload_blob) or {}
    if not isinstance(body, dict):
        body = {}
    # Prefer the DB ingested_at column — it is the authoritative ORDER BY key.
    if ingested_at is not None and hasattr(ingested_at, "isoformat"):
        ts = ingested_at.isoformat()
    elif ingested_at is not None and str(ingested_at):
        ts = str(ingested_at)
    else:
        ts = str(body.get("ingested_at") or "")
    return {
        "event_id": event_id or body.get("event_id"),
        "tenant_id": tenant_id,
        "event_type": event_type,
        "actor": {"id": actor_id, "role": "learner"},
        "object": object_id or body.get("object"),
        "payload": body.get("payload", body),
        "ingested_at": ts,
    }


class IngestEventRequest(BaseModel):
    event_type: str
    actor_id: str = "6"
    object_id: str
    payload: Optional[Dict[str, Any]] = None
    # Optional client-supplied identity for idempotent retries.
    event_id: Optional[str] = Field(default=None, max_length=128)


@router.post("/ingest")
def ingest_event(payload: IngestEventRequest, session: StaffSession) -> Dict[str, Any]:
    tenant_id = session_tenant_id(session)
    evt_id = (payload.event_id or "").strip() or _new_event_id()
    ingested_at = datetime.now(timezone.utc).isoformat()
    entry = {
        "event_id": evt_id,
        "tenant_id": tenant_id,
        "event_type": payload.event_type,
        "actor": {"id": payload.actor_id, "role": "learner"},
        "object": payload.object_id,
        "payload": payload.payload or {},
        "ingested_at": ingested_at,
    }
    idempotent_replay = False

    if persist.use_durable(feature="events firehose"):
        body = {
            "event_id": evt_id,
            "object": payload.object_id,
            "payload": payload.payload or {},
            "ingested_at": ingested_at,
        }
        # Explicit semantics: first writer wins; conflict returns existing row.
        # Unique key: (tenant_id, event_id) via uq_raw_event_stream_tenant_event_id.
        inserted = persist.fetchone(
            tenant_id,
            """
            INSERT INTO raw_event_stream (
                tenant_id, event_type, actor_id, payload, event_id, object_id
            ) VALUES (%s::uuid, %s, %s, %s::jsonb, %s, %s)
            ON CONFLICT (tenant_id, event_id) DO NOTHING
            RETURNING event_id, event_type, actor_id, object_id, payload, ingested_at
            """,
            (
                tenant_id,
                payload.event_type,
                payload.actor_id,
                persist.dumps(body),
                evt_id,
                payload.object_id,
            ),
            feature="events firehose",
        )
        if inserted is None:
            existing = persist.fetchone(
                tenant_id,
                """
                SELECT event_id, event_type, actor_id, object_id, payload, ingested_at
                FROM raw_event_stream
                WHERE event_id = %s
                """,
                (evt_id,),
                feature="events firehose",
            )
            if existing is None:
                from app.api.app_client.errors import AppApiError

                raise AppApiError(
                    "Event ingest conflict could not be resolved",
                    code="conflict",
                    status_code=409,
                )
            idempotent_replay = True
            entry = _entry_from_row(
                tenant_id=tenant_id,
                event_id=str(existing["event_id"]),
                event_type=existing["event_type"],
                actor_id=existing["actor_id"],
                object_id=existing.get("object_id"),
                payload_blob=existing.get("payload"),
                ingested_at=existing.get("ingested_at"),
            )
            ingested_at = str(entry["ingested_at"])
            evt_id = str(entry["event_id"])
    else:
        require_ephemeral_bf("events firehose")
        for existing in _EVENT_STREAM:
            if (
                str(existing.get("tenant_id") or "") == tenant_id
                and str(existing.get("event_id") or "") == evt_id
            ):
                idempotent_replay = True
                entry = existing
                ingested_at = str(existing.get("ingested_at") or ingested_at)
                break
        else:
            _EVENT_STREAM.insert(0, entry)
            if len(_EVENT_STREAM) > 200:
                _EVENT_STREAM.pop()

    return {
        "ok": True,
        "event_id": evt_id,
        "status": (
            "Idempotent replay — existing event returned"
            if idempotent_replay
            else "Ingested to Outbox Stream"
        ),
        "idempotent_replay": idempotent_replay,
        "timestamp": ingested_at,
    }


@router.get("/stream")
def get_event_stream(session: StaffSession, limit: int = 20) -> Dict[str, Any]:
    tenant_id = session_tenant_id(session)
    lim = max(1, min(limit, 100))
    if persist.use_durable(feature="events firehose"):
        rows = persist.fetchall(
            tenant_id,
            """
            SELECT event_id, event_type, actor_id, object_id, payload, ingested_at
            FROM raw_event_stream
            ORDER BY ingested_at DESC, event_id DESC
            LIMIT %s
            """,
            (lim,),
        )
        total = persist.fetchone(
            tenant_id, "SELECT count(*) AS n FROM raw_event_stream"
        )
        events = [
            _entry_from_row(
                tenant_id=tenant_id,
                event_id=str(r.get("event_id") or ""),
                event_type=r["event_type"],
                actor_id=r["actor_id"],
                object_id=r.get("object_id"),
                payload_blob=r.get("payload"),
                ingested_at=r.get("ingested_at"),
            )
            for r in rows
        ]
        return {
            "ok": True,
            "total_stream_events": int((total or {}).get("n") or 0),
            "returned": len(events),
            "events": events,
        }

    require_ephemeral_bf("events firehose")
    tenant_events = [
        e for e in _EVENT_STREAM if str(e.get("tenant_id") or "") == tenant_id
    ]
    # Deterministic secondary key for in-memory path too.
    tenant_events = sorted(
        tenant_events,
        key=lambda e: (str(e.get("ingested_at") or ""), str(e.get("event_id") or "")),
        reverse=True,
    )
    events = tenant_events[:lim]
    return {
        "ok": True,
        "total_stream_events": len(tenant_events),
        "returned": len(events),
        "events": events,
    }
