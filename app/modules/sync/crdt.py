"""BF-14: Offline-First Vector Sync Service & Router.

Authenticated learners may push/pull; change log is tenant-scoped.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.enterprise_auth import (
    AuthenticatedSession,
    require_ephemeral_bf,
    session_subject,
    session_tenant_id,
)
from app.modules import enterprise_persist as persist

router = APIRouter(prefix="/api/v1/sync", tags=["Offline-First Vector Sync"])

# tenant_id -> vector clock / change log — ephemeral only
_SERVER_VECTOR_CLOCK: Dict[str, Dict[str, int]] = {}
_CHANGE_LOG: Dict[str, List[Dict[str, Any]]] = {}


class SyncPushItem(BaseModel):
    entity_type: str
    entity_key: str
    client_version: int
    payload: Dict[str, Any]


class SyncPushRequest(BaseModel):
    client_id: str = "client-alice-tab"
    changes: List[SyncPushItem]
    tenant_id: Optional[str] = None  # ignored


class SyncPullRequest(BaseModel):
    client_id: str = "client-alice-tab"
    since_version: int = 0
    tenant_id: Optional[str] = None  # ignored


def _clock_mem(tenant: str) -> Dict[str, int]:
    return _SERVER_VECTOR_CLOCK.setdefault(tenant, {"server": 100})


def _log_mem(tenant: str) -> List[Dict[str, Any]]:
    return _CHANGE_LOG.setdefault(tenant, [])


@router.post("/push")
def push_offline_changes(
    payload: SyncPushRequest, session: AuthenticatedSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    # Bind client_id to authenticated subject prefix to limit spoofing across learners
    subject = session_subject(session)
    cid = payload.client_id or f"client-{subject}"

    if persist.use_durable(feature="sync"):

        def _tx(conn: Any) -> Dict[str, Any]:
            state = conn.execute(
                """
                SELECT server_version, client_clocks
                FROM sync_tenant_state
                WHERE tenant_id = %s::uuid
                FOR UPDATE
                """,
                (tenant,),
            ).fetchone()
            if state:
                server_ver = int(state["server_version"] or 100)
                clock = persist.as_json(state["client_clocks"]) or {}
                if not isinstance(clock, dict):
                    clock = {}
            else:
                server_ver = 100
                clock = {}
                conn.execute(
                    """
                    INSERT INTO sync_tenant_state (tenant_id, server_version, client_clocks)
                    VALUES (%s::uuid, %s, '{}'::jsonb)
                    """,
                    (tenant, server_ver),
                )

            applied = []
            for item in payload.changes:
                server_ver += 1
                clock["server"] = server_ver
                clock[cid] = max(int(clock.get(cid, 0) or 0), item.client_version)
                change_id = f"chg-{server_ver}"
                entry_payload = item.payload
                # Stamp actor for ownership audits (do not trust client tenant/subject).
                if isinstance(entry_payload, dict):
                    stamped = dict(entry_payload)
                    stamped.setdefault("_actor", subject)
                else:
                    stamped = {"_actor": subject, "value": entry_payload}
                conn.execute(
                    """
                    INSERT INTO sync_change_log (
                        tenant_id, client_id, change_type, entity_type, entity_key,
                        vector_clock, payload, server_version, change_id, synced_at
                    ) VALUES (
                        %s::uuid, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s, %s, NOW()
                    )
                    """,
                    (
                        tenant,
                        cid,
                        item.entity_type,
                        item.entity_type,
                        item.entity_key,
                        persist.dumps(clock),
                        persist.dumps(stamped),
                        server_ver,
                        change_id,
                    ),
                )
                applied.append(
                    {
                        "entity_key": item.entity_key,
                        "status": "reconciled",
                        "version": server_ver,
                    }
                )

            conn.execute(
                """
                UPDATE sync_tenant_state
                SET server_version = %s,
                    client_clocks = %s::jsonb,
                    updated_at = NOW()
                WHERE tenant_id = %s::uuid
                """,
                (server_ver, persist.dumps(clock), tenant),
            )
            return {"clock": clock, "applied": applied}

        result = persist.run_in_tenant_tx(tenant, _tx, feature="sync")
        return {
            "ok": True,
            "client_id": cid,
            "reconciled_changes": len(result["applied"]),
            "server_vector_clock": result["clock"],
            "details": result["applied"],
        }

    require_ephemeral_bf("sync")
    clock = _clock_mem(tenant)
    log = _log_mem(tenant)
    server_ver = clock.get("server", 100)
    applied = []

    for item in payload.changes:
        server_ver += 1
        clock["server"] = server_ver
        clock[cid] = max(clock.get(cid, 0), item.client_version)
        entry = {
            "change_id": f"chg-{server_ver}",
            "tenant_id": tenant,
            "client_id": cid,
            "entity_type": item.entity_type,
            "entity_key": item.entity_key,
            "server_version": server_ver,
            "payload": item.payload,
            "synced_at": datetime.now(timezone.utc).isoformat(),
        }
        log.append(entry)
        applied.append(
            {
                "entity_key": item.entity_key,
                "status": "reconciled",
                "version": server_ver,
            }
        )

    return {
        "ok": True,
        "client_id": cid,
        "reconciled_changes": len(applied),
        "server_vector_clock": clock,
        "details": applied,
    }


@router.post("/pull")
def pull_changes_since(
    payload: SyncPullRequest, session: AuthenticatedSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    cid = payload.client_id

    if persist.use_durable(feature="sync"):
        state = persist.fetchone(
            tenant,
            "SELECT server_version FROM sync_tenant_state WHERE tenant_id = %s::uuid",
            (tenant,),
            feature="sync",
        )
        server_ver = int(state["server_version"]) if state else 100
        rows = persist.fetchall(
            tenant,
            """
            SELECT change_id, tenant_id, client_id, entity_type, entity_key,
                   server_version, payload, synced_at
            FROM sync_change_log
            WHERE server_version > %s AND client_id <> %s
            ORDER BY server_version ASC
            """,
            (payload.since_version, cid),
            feature="sync",
        )
        deltas = [
            {
                "change_id": r.get("change_id"),
                "tenant_id": str(r["tenant_id"]),
                "client_id": r["client_id"],
                "entity_type": r.get("entity_type"),
                "entity_key": r["entity_key"],
                "server_version": r.get("server_version"),
                "payload": persist.as_json(r.get("payload")) or {},
                "synced_at": (
                    r["synced_at"].isoformat()
                    if hasattr(r.get("synced_at"), "isoformat")
                    else str(r.get("synced_at") or "")
                ),
            }
            for r in rows
        ]
        return {
            "ok": True,
            "client_id": cid,
            "current_server_version": server_ver,
            "deltas_count": len(deltas),
            "deltas": deltas,
        }

    require_ephemeral_bf("sync")
    clock = _clock_mem(tenant)
    log = _log_mem(tenant)
    since = payload.since_version
    deltas = [
        c
        for c in log
        if c.get("server_version", 0) > since
        and c.get("client_id") != payload.client_id
    ]

    return {
        "ok": True,
        "client_id": payload.client_id,
        "current_server_version": clock.get("server", 100),
        "deltas_count": len(deltas),
        "deltas": deltas,
    }
