"""BF-01: Automated Intervention Rules Engine.

Primary store: ``intelligent_agents`` (tenant RLS).
Dev/test memory fallback only when Postgres is unreachable and not production-like.

Identifier contract
-------------------
``rule_key`` is a full UUID hex string (tenant-scoped unique). Inserts retry
only on the rule_key unique constraint. Evaluate UPDATEs are rowcount-checked
inside a single tenant transaction before reporting triggered actions.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.enterprise_auth import (
    DEMO_SUITE_TENANT,
    StaffSession,
    demo_seeds_enabled,
    require_ephemeral_bf,
    session_tenant_id,
)
from app.modules import enterprise_persist as persist

router = APIRouter(prefix="/api/v1/agents", tags=["Automated Intervention Rules Engine"])

_RULES_STORE: List[Dict[str, Any]] = []
_seeds_loaded = False


def _ensure_seeds() -> None:
    global _seeds_loaded
    if _seeds_loaded:
        return
    _seeds_loaded = True
    if not demo_seeds_enabled():
        return
    _RULES_STORE.extend(
        [
            {
                "id": "rule-01",
                "tenant_id": DEMO_SUITE_TENANT,
                "rule_name": "Low Quiz Score Scaffolding",
                "metric": "quiz_score",
                "operator": "<",
                "threshold": 60,
                "action_type": "unlock_guided_tutoring",
                "action_payload": {
                    "coach_module": "linear-equations",
                    "hint_level": "worked_example",
                },
                "is_active": True,
                "trigger_count": 8,
                "last_evaluated_at": datetime.now(timezone.utc).isoformat(),
            },
            {
                "id": "rule-02",
                "tenant_id": DEMO_SUITE_TENANT,
                "rule_name": "3-Day Inactivity Retention Prompt",
                "metric": "days_inactive",
                "operator": ">=",
                "threshold": 3,
                "action_type": "send_practice_nudge",
                "action_payload": {
                    "notification": (
                        "Keep your Riverside High streak alive with a 2-min concept reel!"
                    )
                },
                "is_active": True,
                "trigger_count": 5,
                "last_evaluated_at": datetime.now(timezone.utc).isoformat(),
            },
        ]
    )


def _new_rule_key() -> str:
    return f"rule-{persist.new_resource_id()}"


def _row_to_rule(row: Dict[str, Any]) -> Dict[str, Any]:
    cond = persist.as_json(row.get("condition_expr")) or {}
    if not isinstance(cond, dict):
        cond = {}
    action = persist.as_json(row.get("action_payload")) or {}
    if not isinstance(action, dict):
        action = {}
    last = row.get("last_evaluated_at")
    return {
        "id": row.get("rule_key") or str(row.get("id")),
        "tenant_id": str(row["tenant_id"]),
        "rule_name": row["rule_name"],
        "metric": cond.get("metric") or "",
        "operator": cond.get("operator") or "",
        "threshold": float(cond.get("threshold") or 0),
        "action_type": row["action_type"],
        "action_payload": action,
        "is_active": bool(row.get("is_active", True)),
        "trigger_count": int(row.get("trigger_count") or 0),
        "last_evaluated_at": (
            last.isoformat() if hasattr(last, "isoformat") else str(last or "")
        ),
    }


def _tenant_rules_db(tenant: str) -> List[Dict[str, Any]]:
    rows = persist.fetchall(
        tenant,
        """
        SELECT id, tenant_id, rule_key, rule_name, condition_expr, action_type,
               action_payload, is_active, trigger_count, last_evaluated_at
        FROM intelligent_agents
        ORDER BY created_at ASC NULLS LAST, rule_name ASC
        """,
    )
    return [_row_to_rule(r) for r in rows]


def _tenant_rules_mem(tenant: str) -> List[Dict[str, Any]]:
    _ensure_seeds()
    return [r for r in _RULES_STORE if str(r.get("tenant_id") or "") == tenant]


def _tenant_rules(tenant: str) -> List[Dict[str, Any]]:
    if persist.use_durable(feature="agents"):
        return _tenant_rules_db(tenant)
    require_ephemeral_bf("agents")
    return _tenant_rules_mem(tenant)


def _condition_met(op: str, val: float, thresh: float) -> bool:
    return (
        (op == "<" and val < thresh)
        or (op == "<=" and val <= thresh)
        or (op == ">" and val > thresh)
        or (op == ">=" and val >= thresh)
        or (op == "==" and val == thresh)
    )


class RuleCreate(BaseModel):
    rule_name: str
    metric: str
    operator: str
    threshold: float
    action_type: str = "unlock_guided_tutoring"
    action_payload: Optional[Dict[str, Any]] = None


class EvaluateAgentRequest(BaseModel):
    user_id: str = "6"
    metrics: Dict[str, float]


@router.get("/status")
def get_agents_status(session: StaffSession) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    rules = _tenant_rules(tenant)
    return {
        "ok": True,
        "total_rules": len(rules),
        "active_rules": sum(1 for r in rules if r["is_active"]),
        "total_interventions_triggered": sum(r["trigger_count"] for r in rules),
        "rules": rules,
    }


@router.post("/rules")
def create_intervention_rule(
    payload: RuleCreate, session: StaffSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    now = datetime.now(timezone.utc).isoformat()

    if persist.use_durable(feature="agents"):

        def _insert(rule_key: str) -> Dict[str, Any]:
            persist.execute_raw(
                tenant,
                """
                INSERT INTO intelligent_agents (
                    tenant_id, rule_key, rule_name, condition_expr, action_type,
                    action_payload, is_active, trigger_count, last_evaluated_at, doc
                ) VALUES (
                    %s::uuid, %s, %s, %s::jsonb, %s, %s::jsonb, TRUE, 0,
                    %s::timestamptz, '{}'::jsonb
                )
                """,
                (
                    tenant,
                    rule_key,
                    payload.rule_name,
                    persist.dumps(
                        {
                            "metric": payload.metric,
                            "operator": payload.operator,
                            "threshold": payload.threshold,
                        }
                    ),
                    payload.action_type,
                    persist.dumps(payload.action_payload or {}),
                    now,
                ),
            )
            return {
                "id": rule_key,
                "tenant_id": tenant,
                "rule_name": payload.rule_name,
                "metric": payload.metric,
                "operator": payload.operator,
                "threshold": payload.threshold,
                "action_type": payload.action_type,
                "action_payload": payload.action_payload or {},
                "is_active": True,
                "trigger_count": 0,
                "last_evaluated_at": now,
            }

        rec = persist.insert_with_id_retry(
            feature="agents",
            constraint_substr="rule_key",
            mint_id=_new_rule_key,
            insert=_insert,
        )
    else:
        require_ephemeral_bf("agents")
        _ensure_seeds()
        rule_key = _new_rule_key()
        rec = {
            "id": rule_key,
            "tenant_id": tenant,
            "rule_name": payload.rule_name,
            "metric": payload.metric,
            "operator": payload.operator,
            "threshold": payload.threshold,
            "action_type": payload.action_type,
            "action_payload": payload.action_payload or {},
            "is_active": True,
            "trigger_count": 0,
            "last_evaluated_at": now,
        }
        _RULES_STORE.append(rec)

    return {"ok": True, "created_rule": rec}


@router.post("/evaluate")
def evaluate_student_rules(
    payload: EvaluateAgentRequest, session: StaffSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    rules = _tenant_rules(tenant)
    durable = persist.use_durable(feature="agents")
    if not durable:
        require_ephemeral_bf("agents")

    candidates: List[Dict[str, Any]] = []
    for r in rules:
        if not r["is_active"]:
            continue
        m = r["metric"]
        if m not in payload.metrics:
            continue
        val = payload.metrics[m]
        if _condition_met(r["operator"], val, r["threshold"]):
            candidates.append(
                {
                    "rule": r,
                    "metric": m,
                    "value": val,
                }
            )

    triggered: List[Dict[str, Any]] = []
    now = datetime.now(timezone.utc).isoformat()

    if durable and candidates:

        def _persist_triggers(conn: Any) -> List[Dict[str, Any]]:
            out: List[Dict[str, Any]] = []
            for c in candidates:
                r = c["rule"]
                cur = conn.execute(
                    """
                    UPDATE intelligent_agents
                    SET trigger_count = COALESCE(trigger_count, 0) + 1,
                        last_evaluated_at = %s::timestamptz
                    WHERE rule_key = %s
                    """,
                    (now, r["id"]),
                )
                rowcount = int(getattr(cur, "rowcount", 0) or 0)
                if rowcount <= 0:
                    # Missing / concurrently removed — not a persisted trigger.
                    continue
                r["trigger_count"] = int(r.get("trigger_count") or 0) + 1
                r["last_evaluated_at"] = now
                out.append(
                    {
                        "rule_id": r["id"],
                        "rule_name": r["rule_name"],
                        "triggered_metric": c["metric"],
                        "student_value": c["value"],
                        "action_type": r["action_type"],
                        "payload": r["action_payload"],
                    }
                )
            return out

        triggered = persist.run_in_tenant_tx(
            tenant, _persist_triggers, feature="agents"
        )
    else:
        for c in candidates:
            r = c["rule"]
            r["trigger_count"] = int(r.get("trigger_count") or 0) + 1
            r["last_evaluated_at"] = now
            triggered.append(
                {
                    "rule_id": r["id"],
                    "rule_name": r["rule_name"],
                    "triggered_metric": c["metric"],
                    "student_value": c["value"],
                    "action_type": r["action_type"],
                    "payload": r["action_payload"],
                }
            )

    return {
        "ok": True,
        "user_id": payload.user_id,
        "total_rules_evaluated": len(rules),
        "interventions_triggered": len(triggered),
        "triggered_actions": triggered,
    }
