"""Memory store for practice journey."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from threading import Lock
from typing import Any
from uuid import UUID, uuid4



def _tid(tenant_id: UUID | str) -> str:
    return str(tenant_id)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class MemoryStore:
    """Process-local store for unit tests and offline demos."""

    def __init__(self) -> None:
        self._lock = Lock()
        self.tasks: dict[str, dict[str, Any]] = {}
        self.evidence: dict[str, dict[str, Any]] = {}
        self.evaluations: dict[str, dict[str, Any]] = {}
        self.decisions: dict[str, dict[str, Any]] = {}
        self.plans: dict[str, dict[str, Any]] = {}
        self.learners: dict[str, dict[str, Any]] = {}  # tid:subject
        self.activity_results: list[dict[str, Any]] = []
        self.alerts: list[dict[str, Any]] = []
        self.requests: list[dict[str, Any]] = []
        self.auto_rules: dict[str, dict[str, Any]] = {}
        self.auto_messages: list[dict[str, Any]] = []
        self.programme: dict[str, dict[str, Any]] = {}
        self.pretend_runs: dict[str, dict[str, Any]] = {}
        self.ai_disagreements: list[dict[str, Any]] = []

    def upsert_task(self, tenant_id: UUID | str, spec: dict[str, Any]) -> dict[str, Any]:
        tid = _tid(tenant_id)
        code = str(spec["task_code"])
        key = f"{tid}:{code}"
        with self._lock:
            existing = self.tasks.get(key)
            row = {
                "id": existing["id"] if existing else str(uuid4()),
                "tenant_id": tid,
                "scenario": spec["scenario"],
                "task_code": code,
                "title": spec["title"],
                "description": spec.get("description") or "",
                "meta": deepcopy(spec.get("meta") or {}),
                "active": True,
            }
            self.tasks[key] = row
            return deepcopy(row)

    def get_task(self, tenant_id: UUID | str, task_id: str) -> dict[str, Any] | None:
        tid = _tid(tenant_id)
        with self._lock:
            for row in self.tasks.values():
                if row["tenant_id"] == tid and row["id"] == str(task_id):
                    return deepcopy(row)
        return None

    def list_tasks(self, tenant_id: UUID | str) -> list[dict[str, Any]]:
        tid = _tid(tenant_id)
        with self._lock:
            rows = [deepcopy(r) for r in self.tasks.values() if r["tenant_id"] == tid]
        return sorted(rows, key=lambda r: (r.get("meta", {}).get("order") or 0, r["task_code"]))

    def create_evidence(self, tenant_id: UUID | str, row: dict[str, Any]) -> dict[str, Any]:
        tid = _tid(tenant_id)
        evid = str(uuid4())
        out = {
            "id": evid,
            "tenant_id": tid,
            "created_at": _now(),
            **{k: v for k, v in row.items() if k != "id"},
        }
        with self._lock:
            self.evidence[evid] = deepcopy(out)
        return deepcopy(out)

    def update_evidence(self, tenant_id: UUID | str, evidence_id: str, **fields: Any) -> dict[str, Any] | None:
        tid = _tid(tenant_id)
        with self._lock:
            row = self.evidence.get(str(evidence_id))
            if not row or row["tenant_id"] != tid:
                return None
            row.update(fields)
            return deepcopy(row)

    def get_evidence(self, tenant_id: UUID | str, evidence_id: str) -> dict[str, Any] | None:
        tid = _tid(tenant_id)
        with self._lock:
            row = self.evidence.get(str(evidence_id))
            if not row or row["tenant_id"] != tid:
                return None
            return deepcopy(row)

    def list_evidence_for_subject(self, tenant_id: UUID | str, subject: str) -> list[dict[str, Any]]:
        tid = _tid(tenant_id)
        with self._lock:
            rows = [
                deepcopy(r)
                for r in self.evidence.values()
                if r["tenant_id"] == tid and r["subject"] == subject
            ]
        return sorted(rows, key=lambda r: r.get("created_at") or r["id"], reverse=True)

    def list_queue(self, tenant_id: UUID | str, *, pretend: bool = False) -> list[dict[str, Any]]:
        tid = _tid(tenant_id)
        with self._lock:
            rows = [
                deepcopy(r)
                for r in self.evidence.values()
                if r["tenant_id"] == tid
                and r["status"] in {"ai_done", "queued"}
                and bool(r.get("pretend")) is pretend
            ]
        return sorted(rows, key=lambda r: r.get("created_at") or r["id"])

    def save_evaluation(self, tenant_id: UUID | str, evidence_id: str, evaluation: dict[str, Any]) -> dict[str, Any]:
        tid = _tid(tenant_id)
        eid = str(evidence_id)
        row = {
            "id": str(uuid4()),
            "tenant_id": tid,
            "evidence_id": eid,
            "created_at": _now(),
            **evaluation,
        }
        with self._lock:
            self.evaluations[eid] = deepcopy(row)
        return deepcopy(row)

    def get_evaluation(self, tenant_id: UUID | str, evidence_id: str) -> dict[str, Any] | None:
        tid = _tid(tenant_id)
        with self._lock:
            row = self.evaluations.get(str(evidence_id))
            if not row or row["tenant_id"] != tid:
                return None
            return deepcopy(row)

    def save_decision(self, tenant_id: UUID | str, evidence_id: str, decision: dict[str, Any]) -> dict[str, Any]:
        tid = _tid(tenant_id)
        eid = str(evidence_id)
        row = {
            "id": str(uuid4()),
            "tenant_id": tid,
            "evidence_id": eid,
            "created_at": _now(),
            **decision,
        }
        with self._lock:
            self.decisions[eid] = deepcopy(row)
        return deepcopy(row)

    def get_decision(self, tenant_id: UUID | str, evidence_id: str) -> dict[str, Any] | None:
        tid = _tid(tenant_id)
        with self._lock:
            row = self.decisions.get(str(evidence_id))
            if not row or row["tenant_id"] != tid:
                return None
            return deepcopy(row)

    def save_plan(self, tenant_id: UUID | str, evidence_id: str, plan: dict[str, Any]) -> dict[str, Any]:
        tid = _tid(tenant_id)
        eid = str(evidence_id)
        row = {
            "id": str(uuid4()),
            "tenant_id": tid,
            "evidence_id": eid,
            "created_at": _now(),
            **plan,
        }
        with self._lock:
            self.plans[eid] = deepcopy(row)
        return deepcopy(row)

    def get_plan(self, tenant_id: UUID | str, evidence_id: str) -> dict[str, Any] | None:
        tid = _tid(tenant_id)
        with self._lock:
            row = self.plans.get(str(evidence_id))
            if not row or row["tenant_id"] != tid:
                return None
            return deepcopy(row)

    # --- learner / programme / extras ---

    def get_learner(self, tenant_id: UUID | str, subject: str) -> dict[str, Any]:
        tid = _tid(tenant_id)
        key = f"{tid}:{subject}"
        with self._lock:
            row = self.learners.get(key)
            if not row:
                row = {
                    "tenant_id": tid,
                    "subject": subject,
                    "theory_done": False,
                    "safety_done": False,
                    "drills_done": False,
                    "safety_confirmed_by": "",
                    "goal": "",
                    "pace": "normal",
                    "level": 1,
                    "passed_cells": [],
                    "pass_counts": {},
                    "streak_days": 0,
                    "consent_recording": False,
                    "created_at": _now(),
                }
                self.learners[key] = row
            return deepcopy(row)

    def update_learner(self, tenant_id: UUID | str, subject: str, **fields: Any) -> dict[str, Any]:
        tid = _tid(tenant_id)
        key = f"{tid}:{subject}"
        with self._lock:
            row = self.learners.get(key)
            if not row:
                row = {
                    "tenant_id": tid,
                    "subject": subject,
                    "theory_done": False,
                    "safety_done": False,
                    "drills_done": False,
                    "safety_confirmed_by": "",
                    "goal": "",
                    "pace": "normal",
                    "level": 1,
                    "passed_cells": [],
                    "pass_counts": {},
                    "streak_days": 0,
                    "consent_recording": False,
                    "created_at": _now(),
                }
            row = deepcopy(row)
            row.update(fields)
            self.learners[key] = row
            return deepcopy(row)

    def get_programme(self, tenant_id: UUID | str) -> dict[str, Any]:
        from app.domain.catalog import DEFAULT_PROGRAMME

        tid = _tid(tenant_id)
        with self._lock:
            return deepcopy(self.programme.get(tid) or DEFAULT_PROGRAMME)

    def set_programme(self, tenant_id: UUID | str, cfg: dict[str, Any]) -> dict[str, Any]:
        from app.domain.catalog import DEFAULT_PROGRAMME

        tid = _tid(tenant_id)
        with self._lock:
            base = deepcopy(self.programme.get(tid) or DEFAULT_PROGRAMME)
            base.update(cfg)
            self.programme[tid] = base
            return deepcopy(base)

    def add_activity_result(self, tenant_id: UUID | str, row: dict[str, Any]) -> dict[str, Any]:
        tid = _tid(tenant_id)
        out = {"id": str(uuid4()), "tenant_id": tid, "created_at": _now(), **row}
        with self._lock:
            self.activity_results.append(out)
        return deepcopy(out)

    def list_activity_results(self, tenant_id: UUID | str, subject: str) -> list[dict[str, Any]]:
        tid = _tid(tenant_id)
        with self._lock:
            return [
                deepcopy(r)
                for r in self.activity_results
                if r["tenant_id"] == tid and r.get("subject") == subject
            ]

    def add_alert(self, tenant_id: UUID | str, row: dict[str, Any]) -> dict[str, Any]:
        tid = _tid(tenant_id)
        out = {"id": str(uuid4()), "tenant_id": tid, "created_at": _now(), **row}
        with self._lock:
            self.alerts.append(out)
        return deepcopy(out)

    def list_alerts(self, tenant_id: UUID | str) -> list[dict[str, Any]]:
        tid = _tid(tenant_id)
        with self._lock:
            return [deepcopy(r) for r in self.alerts if r["tenant_id"] == tid]

    def add_request(self, tenant_id: UUID | str, row: dict[str, Any]) -> dict[str, Any]:
        tid = _tid(tenant_id)
        out = {"id": str(uuid4()), "tenant_id": tid, "created_at": _now(), "status": "open", **row}
        with self._lock:
            self.requests.append(out)
        return deepcopy(out)

    def list_requests(self, tenant_id: UUID | str) -> list[dict[str, Any]]:
        tid = _tid(tenant_id)
        with self._lock:
            return [deepcopy(r) for r in self.requests if r["tenant_id"] == tid]

    def upsert_auto_rule(self, tenant_id: UUID | str, rule: dict[str, Any]) -> dict[str, Any]:
        tid = _tid(tenant_id)
        rid = str(rule.get("id") or uuid4())
        row = {"id": rid, "tenant_id": tid, **rule}
        with self._lock:
            self.auto_rules[f"{tid}:{rid}"] = row
        return deepcopy(row)

    def list_auto_rules(self, tenant_id: UUID | str) -> list[dict[str, Any]]:
        tid = _tid(tenant_id)
        with self._lock:
            return [deepcopy(r) for r in self.auto_rules.values() if r["tenant_id"] == tid]

    def log_auto_message(self, tenant_id: UUID | str, row: dict[str, Any]) -> dict[str, Any]:
        tid = _tid(tenant_id)
        out = {"id": str(uuid4()), "tenant_id": tid, "created_at": _now(), **row}
        with self._lock:
            self.auto_messages.append(out)
        return deepcopy(out)

    def list_auto_messages(self, tenant_id: UUID | str) -> list[dict[str, Any]]:
        tid = _tid(tenant_id)
        with self._lock:
            return [deepcopy(r) for r in self.auto_messages if r["tenant_id"] == tid]

    def record_ai_disagreement(self, tenant_id: UUID | str, row: dict[str, Any]) -> dict[str, Any]:
        tid = _tid(tenant_id)
        out = {"id": str(uuid4()), "tenant_id": tid, "created_at": _now(), **row}
        with self._lock:
            self.ai_disagreements.append(out)
        return deepcopy(out)

    def list_ai_disagreements(self, tenant_id: UUID | str) -> list[dict[str, Any]]:
        tid = _tid(tenant_id)
        with self._lock:
            return [deepcopy(r) for r in self.ai_disagreements if r["tenant_id"] == tid]

    def save_pretend_run(self, tenant_id: UUID | str, run: dict[str, Any]) -> dict[str, Any]:
        tid = _tid(tenant_id)
        rid = str(run.get("run_id") or uuid4())
        row = {**run, "run_id": rid, "tenant_id": tid, "pretend": True}
        with self._lock:
            self.pretend_runs[rid] = row
        return deepcopy(row)

    def get_pretend_run(self, tenant_id: UUID | str, run_id: str) -> dict[str, Any] | None:
        tid = _tid(tenant_id)
        with self._lock:
            row = self.pretend_runs.get(str(run_id))
            if not row or row["tenant_id"] != tid:
                return None
            return deepcopy(row)


_MEMORY = MemoryStore()


def get_memory_store() -> MemoryStore:
    return _MEMORY


def reset_memory_store() -> MemoryStore:
    global _MEMORY
    _MEMORY = MemoryStore()
    return _MEMORY
