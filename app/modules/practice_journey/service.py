"""Practice Journey domain — Postgres + RLS via tenant_connection."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app import db
from app.modules.practice_journey.evaluate import build_reinforce_plan, evaluate_for_scenario

DECISIONS = {"repeat", "reinforce", "advance", "coach_in_person"}
_DECISION_ALIASES = {"pass": "advance", "reject": "repeat"}

# Welding-first catalog (ids align with SPA PRACTICE_TASKS).
WELDING_TASKS: dict[str, dict[str, Any]] = {
    "weld_fillet_flat": {
        "id": "weld_fillet_flat",
        "scenario": "welding",
        "title": "Fillet weld — flat",
        "media_kind": "photo",
        "meta": {
            "weld_type": "fillet",
            "position": "flat",
            "level": 1,
            "order": 1,
            "material": "mild_steel",
            "thickness_mm": 3,
            "process": "GMAW",
            "requires_theory": True,
            "requires_safety": True,
            "requires_drills": True,
        },
    },
    "weld_fillet_horizontal": {
        "id": "weld_fillet_horizontal",
        "scenario": "welding",
        "title": "Fillet weld — horizontal",
        "media_kind": "photo",
        "meta": {
            "weld_type": "fillet",
            "position": "horizontal",
            "level": 1,
            "order": 2,
            "requires_theory": True,
            "requires_safety": True,
            "requires_drills": True,
        },
    },
    "weld_fillet_vertical": {
        "id": "weld_fillet_vertical",
        "scenario": "welding",
        "title": "Fillet weld — vertical",
        "media_kind": "photo",
        "meta": {
            "weld_type": "fillet",
            "position": "vertical",
            "level": 2,
            "order": 3,
            "requires_theory": True,
            "requires_safety": True,
            "requires_drills": True,
        },
    },
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _row_to_evidence(row: dict[str, Any]) -> dict[str, Any]:
    evaluation = row.get("evaluation")
    decision = row.get("decision")
    plan = row.get("plan") or []
    if isinstance(evaluation, str):
        evaluation = json.loads(evaluation)
    if isinstance(decision, str):
        decision = json.loads(decision)
    if isinstance(plan, str):
        plan = json.loads(plan)
    return {
        "id": str(row["id"]),
        "task_id": row["task_id"],
        "subject": row["subject"],
        "learner_name": row.get("learner_name") or "",
        "scenario": row.get("scenario") or "welding",
        "media_kind": row.get("media_kind") or "photo",
        "media_ref": row["media_ref"],
        "status": row["status"],
        "quality_ok": bool(row.get("quality_ok", True)),
        "quality_note": row.get("quality_note") or "",
        "pretend": bool(row.get("pretend")),
        "attempt_meta": row.get("attempt_meta") or {},
        "evaluation": evaluation,
        "decision": decision,
        "plan": plan if isinstance(plan, list) else [],
        "comparison_trend": row.get("comparison_trend"),
        "created_at": row["created_at"].isoformat() if hasattr(row.get("created_at"), "isoformat") else row.get("created_at"),
        "updated_at": row["updated_at"].isoformat() if hasattr(row.get("updated_at"), "isoformat") else row.get("updated_at"),
    }


def _learner_from_row(row: dict[str, Any] | None, subject: str) -> dict[str, Any]:
    if not row:
        return {
            "subject": subject,
            "theory_done": False,
            "safety_done": False,
            "drills_done": False,
            "safety_confirmed_by": "",
            "consent_recording": False,
            "goal": "",
            "pace": "normal",
            "streak_days": 0,
            "pass_counts": {},
        }
    counts = row.get("pass_counts") or {}
    if isinstance(counts, str):
        counts = json.loads(counts)
    return {
        "subject": row["subject"],
        "theory_done": bool(row.get("theory_done")),
        "safety_done": bool(row.get("safety_done")),
        "drills_done": bool(row.get("drills_done")),
        "safety_confirmed_by": row.get("safety_confirmed_by") or "",
        "consent_recording": bool(row.get("consent_recording")),
        "goal": row.get("goal") or "",
        "pace": row.get("pace") or "normal",
        "streak_days": int(row.get("streak_days") or 0),
        "pass_counts": counts if isinstance(counts, dict) else {},
    }


def get_task(task_id: str) -> dict[str, Any] | None:
    return WELDING_TASKS.get(task_id) or None


def list_tasks(*, scenario: str = "welding") -> list[dict[str, Any]]:
    return [t for t in WELDING_TASKS.values() if t["scenario"] == scenario]


def get_learner(tenant_id: UUID | str, subject: str) -> dict[str, Any]:
    sub = (subject or "").strip() or "student-demo"
    with db.tenant_connection(tenant_id) as conn:
        row = conn.execute(
            "SELECT * FROM practice_learners WHERE subject = %s",
            (sub,),
        ).fetchone()
    return _learner_from_row(dict(row) if row else None, sub)


def complete_prerequisites(
    tenant_id: UUID | str,
    subject: str,
    *,
    theory: bool = True,
    safety: bool = True,
    drills: bool = True,
    safety_confirmed_by: str = "instructor-1",
    consent_recording: bool = True,
    goal: str = "",
    pace: str = "normal",
) -> dict[str, Any]:
    sub = (subject or "").strip() or "student-demo"
    pace_s = pace if pace in {"slow", "normal", "fast"} else "normal"
    with db.tenant_connection(tenant_id) as conn:
        row = conn.execute(
            """
            INSERT INTO practice_learners (
                tenant_id, subject, theory_done, safety_done, drills_done,
                safety_confirmed_by, consent_recording, goal, pace, updated_at
            )
            VALUES (%s::uuid, %s, %s, %s, %s, %s, %s, %s, %s, now())
            ON CONFLICT (tenant_id, subject) DO UPDATE SET
                theory_done = EXCLUDED.theory_done,
                safety_done = EXCLUDED.safety_done,
                drills_done = EXCLUDED.drills_done,
                safety_confirmed_by = EXCLUDED.safety_confirmed_by,
                consent_recording = EXCLUDED.consent_recording,
                goal = COALESCE(NULLIF(EXCLUDED.goal, ''), practice_learners.goal),
                pace = EXCLUDED.pace,
                updated_at = now()
            RETURNING *
            """,
            (
                str(tenant_id),
                sub,
                theory,
                safety,
                drills,
                safety_confirmed_by if safety else "",
                consent_recording,
                goal,
                pace_s,
            ),
        ).fetchone()
    return _learner_from_row(dict(row) if row else None, sub)


def _check_media(media_kind: str, media_ref: str, scenario: str) -> tuple[bool, str]:
    ref = (media_ref or "").strip()
    if not ref:
        return False, "Missing media reference"
    low = ref.lower()
    if "blur" in low or "dark" in low or "unusable" in low:
        return False, "Media looks unusable (blur/dark). Retake before upload reaches the teacher."
    if media_kind not in {"photo", "video"}:
        return False, "media_kind must be photo or video"
    if scenario == "welding" and media_kind != "photo":
        return False, "Welding evidence must be a photo"
    return True, ""


def submit_evidence(
    tenant_id: UUID | str,
    *,
    task_id: str,
    subject: str,
    media_ref: str,
    media_kind: str | None = None,
    learner_name: str = "",
    pretend: bool = False,
    attempt_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    task = get_task(task_id)
    if not task:
        raise ValueError("Practice task not found (welding catalog)")
    scenario = str(task["scenario"])
    kind = media_kind or str(task.get("media_kind") or "photo")
    sub = (subject or "").strip() or "student-demo"
    learner = get_learner(tenant_id, sub)
    meta = task.get("meta") if isinstance(task.get("meta"), dict) else {}
    if not pretend:
        if meta.get("requires_theory") and not learner.get("theory_done"):
            raise ValueError("Complete required theory before the first live practice task")
        if meta.get("requires_safety") and not (
            learner.get("safety_done") and learner.get("safety_confirmed_by")
        ):
            raise ValueError("Safety module and instructor confirmation required before live practice")
        if meta.get("requires_drills") and not learner.get("drills_done"):
            raise ValueError("Complete required drills before the first live practice task")

    ok, note = _check_media(kind, media_ref, scenario)
    attempt = dict(attempt_meta or {})
    for key in ("weld_type", "position", "material", "thickness_mm", "process"):
        if key in meta:
            attempt.setdefault(key, meta.get(key))

    if not ok:
        with db.tenant_connection(tenant_id) as conn:
            row = conn.execute(
                """
                INSERT INTO practice_evidence (
                    tenant_id, subject, learner_name, task_id, scenario, media_kind,
                    media_ref, status, quality_ok, quality_note, pretend, attempt_meta
                )
                VALUES (%s::uuid, %s, %s, %s, %s, %s, %s, 'rejected_media', false, %s, %s, %s::jsonb)
                RETURNING *
                """,
                (
                    str(tenant_id),
                    sub,
                    learner_name,
                    task_id,
                    scenario,
                    kind,
                    media_ref,
                    note,
                    pretend,
                    json.dumps(attempt),
                ),
            ).fetchone()
        return {
            "ok": False,
            "reason": note,
            "evidence": _row_to_evidence(dict(row)),
            "evaluation": None,
            "queued": False,
        }

    evaluation = evaluate_for_scenario(scenario, media_ref=media_ref, task_meta=meta)
    with db.tenant_connection(tenant_id) as conn:
        row = conn.execute(
            """
            INSERT INTO practice_evidence (
                tenant_id, subject, learner_name, task_id, scenario, media_kind,
                media_ref, status, quality_ok, quality_note, pretend, attempt_meta, evaluation
            )
            VALUES (
                %s::uuid, %s, %s, %s, %s, %s, %s, 'queued', true, '', %s, %s::jsonb, %s::jsonb
            )
            RETURNING *
            """,
            (
                str(tenant_id),
                sub,
                learner_name,
                task_id,
                scenario,
                kind,
                media_ref,
                pretend,
                json.dumps(attempt),
                json.dumps(evaluation),
            ),
        ).fetchone()
        # Comparison with previous attempt for same task
        prev = conn.execute(
            """
            SELECT id, evaluation FROM practice_evidence
            WHERE subject = %s AND task_id = %s AND id <> %s::uuid
              AND status <> 'rejected_media'
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (sub, task_id, str(row["id"])),
        ).fetchone()
        trend = None
        if prev:
            cur_bad = sum(
                1
                for f in (evaluation.get("findings") or [])
                if str(f.get("severity")) in {"needs_work", "blocker"}
            )
            prev_eval = prev.get("evaluation") or {}
            if isinstance(prev_eval, str):
                prev_eval = json.loads(prev_eval)
            prev_bad = sum(
                1
                for f in (prev_eval.get("findings") or [])
                if str(f.get("severity")) in {"needs_work", "blocker"}
            )
            trend = "better" if cur_bad < prev_bad else "worse" if cur_bad > prev_bad else "same"
            row = conn.execute(
                """
                UPDATE practice_evidence
                SET comparison_trend = %s, updated_at = now()
                WHERE id = %s::uuid
                RETURNING *
                """,
                (trend, str(row["id"])),
            ).fetchone()

    evidence = _row_to_evidence(dict(row))
    return {
        "ok": True,
        "reason": "",
        "evidence": evidence,
        "evaluation": evidence.get("evaluation"),
        "queued": True,
        "comparison_trend": trend,
        "note": "AI result is a suggestion only. Instructor must decide.",
    }


def list_queue(
    tenant_id: UUID | str,
    *,
    include_pretend: bool = False,
    subject: str | None = None,
) -> list[dict[str, Any]]:
    with db.tenant_connection(tenant_id) as conn:
        if subject:
            rows = conn.execute(
                """
                SELECT * FROM practice_evidence
                WHERE subject = %s AND status = 'queued'
                  AND (%s OR pretend = false)
                ORDER BY created_at ASC
                """,
                (subject, include_pretend),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM practice_evidence
                WHERE status = 'queued' AND (%s OR pretend = false)
                ORDER BY created_at ASC
                """,
                (include_pretend,),
            ).fetchall()
    return [_row_to_evidence(dict(r)) for r in rows]


def journey_for_subject(tenant_id: UUID | str, subject: str) -> list[dict[str, Any]]:
    sub = (subject or "").strip()
    with db.tenant_connection(tenant_id) as conn:
        rows = conn.execute(
            """
            SELECT * FROM practice_evidence
            WHERE subject = %s AND pretend = false
            ORDER BY created_at DESC
            """,
            (sub,),
        ).fetchall()
    return [_row_to_evidence(dict(r)) for r in rows]


def decide_evidence(
    tenant_id: UUID | str,
    *,
    evidence_id: str,
    instructor_subject: str,
    decision: str,
    message: str = "",
    skip_vr: bool = False,
    finding_overrides: list[dict[str, Any]] | None = None,
    in_person_notes: str = "",
) -> dict[str, Any]:
    raw = (decision or "").strip().lower()
    choice = _DECISION_ALIASES.get(raw, raw)
    if choice not in DECISIONS:
        raise ValueError(f"decision must be one of {sorted(DECISIONS)}")

    with db.tenant_connection(tenant_id) as conn:
        row = conn.execute(
            "SELECT * FROM practice_evidence WHERE id = %s::uuid",
            (evidence_id,),
        ).fetchone()
        if not row:
            raise ValueError("Evidence not found")
        if row["status"] == "rejected_media":
            raise ValueError("Cannot decide rejected media")

        evaluation = row.get("evaluation") or {}
        if isinstance(evaluation, str):
            evaluation = json.loads(evaluation)
        findings = list(evaluation.get("findings") or [])
        if finding_overrides:
            by_skill = {str(o.get("skill")): o for o in finding_overrides}
            merged = []
            for f in findings:
                o = by_skill.get(str(f.get("skill")))
                if not o:
                    merged.append(f)
                    continue
                item = dict(f)
                if o.get("action") == "reject":
                    continue
                if o.get("edited_note") or o.get("editedNote"):
                    item["what_seen"] = str(o.get("edited_note") or o.get("editedNote"))
                item["accepted"] = o.get("action") != "reject"
                merged.append(item)
            findings = merged
            evaluation = {**evaluation, "findings": findings}

        plan: list[dict[str, Any]] = []
        if choice == "reinforce":
            plan = build_reinforce_plan(findings, skip_vr=skip_vr)
        decision_payload = {
            "decision": choice,
            "message": (message or "").strip(),
            "instructor": instructor_subject,
            "skip_vr": skip_vr,
            "in_person_notes": in_person_notes,
            "at": _now(),
        }
        updated = conn.execute(
            """
            UPDATE practice_evidence
            SET status = 'decided',
                evaluation = %s::jsonb,
                decision = %s::jsonb,
                plan = %s::jsonb,
                updated_at = now()
            WHERE id = %s::uuid
            RETURNING *
            """,
            (
                json.dumps(evaluation),
                json.dumps(decision_payload),
                json.dumps(plan),
                evidence_id,
            ),
        ).fetchone()

        if choice == "advance":
            task_id = str(row["task_id"])
            subject = str(row["subject"])
            learner = conn.execute(
                "SELECT pass_counts FROM practice_learners WHERE subject = %s",
                (subject,),
            ).fetchone()
            counts = {}
            if learner and learner.get("pass_counts"):
                counts = learner["pass_counts"]
                if isinstance(counts, str):
                    counts = json.loads(counts)
            counts = dict(counts or {})
            counts[task_id] = int(counts.get(task_id) or 0) + 1
            conn.execute(
                """
                INSERT INTO practice_learners (tenant_id, subject, pass_counts, updated_at)
                VALUES (%s::uuid, %s, %s::jsonb, now())
                ON CONFLICT (tenant_id, subject) DO UPDATE SET
                    pass_counts = EXCLUDED.pass_counts,
                    updated_at = now()
                """,
                (str(tenant_id), subject, json.dumps(counts)),
            )

    evidence = _row_to_evidence(dict(updated))
    # Spine hooks (best-effort; never fail decide)
    _spine_after_decide(tenant_id, evidence)
    return {"ok": True, "evidence": evidence}


def _spine_after_decide(tenant_id: UUID | str, evidence: dict[str, Any]) -> None:
    decision = evidence.get("decision") or {}
    choice = str(decision.get("decision") or "")
    subject = str(evidence.get("subject") or "")
    try:
        from app.modules.xapi.service import record_statement

        record_statement(
            tenant_id=tenant_id,
            actor_sub=subject,
            statement={
                "actor": {"account": {"name": subject}},
                "verb": {"id": f"https://edvidura.example/xapi/verbs/practice-{choice}"},
                "object": {
                    "id": f"https://edvidura.example/practice/evidence/{evidence.get('id')}",
                    "definition": {
                        "name": {"en-US": f"Practice journey {choice}"},
                        "type": "http://adlnet.gov/expapi/activities/assessment",
                    },
                },
                "result": {
                    "extensions": {
                        "https://edvidura.example/xapi/ext/task_id": evidence.get("task_id"),
                        "https://edvidura.example/xapi/ext/decision": choice,
                    }
                },
            },
        )
    except Exception:  # noqa: BLE001
        pass

    if choice != "reinforce":
        return
    plan = evidence.get("plan") or []
    if not plan:
        return
    try:
        from app.modules.adaptive import service as adaptive_mod

        steps = []
        for i, step in enumerate(plan):
            steps.append(
                {
                    "n": i + 1,
                    "kind": step.get("kind") or "micro_video",
                    "skill_code": step.get("skill") or "",
                    "skill_label": step.get("label") or "",
                    "label": step.get("label") or f"Step {i + 1}",
                    "href": "/practice-journey",
                }
            )
        adaptive_mod.upsert_open_plan(
            tenant_id,
            subject=subject,
            gap_path={
                "active": True,
                "mode": "practice_reinforce",
                "attempt_id": evidence.get("id"),
                "skills": [
                    {"code": s.get("skill"), "title": s.get("label")}
                    for s in plan
                    if s.get("skill")
                ],
                "steps": steps,
            },
        )
    except Exception:  # noqa: BLE001
        pass


def readiness_report(tenant_id: UUID | str, subject: str) -> dict[str, Any]:
    journey = journey_for_subject(tenant_id, subject)
    decided = [e for e in journey if e.get("status") == "decided"]
    advanced = [
        e
        for e in decided
        if (e.get("decision") or {}).get("decision") == "advance"
    ]
    reinforce = [
        e
        for e in decided
        if (e.get("decision") or {}).get("decision") == "reinforce"
    ]
    learner = get_learner(tenant_id, subject)
    return {
        "subject": subject,
        "attempts": len(journey),
        "decided": len(decided),
        "advanced": len(advanced),
        "reinforce_loops": len(reinforce),
        "pass_counts": learner.get("pass_counts") or {},
        "ready_note": "Readiness snapshot only — not a certificate.",
        "prerequisites": {
            "theory": bool(learner.get("theory_done")),
            "safety": bool(learner.get("safety_done")),
            "drills": bool(learner.get("drills_done")),
        },
    }


def list_evidence(
    tenant_id: UUID | str,
    *,
    subject: str | None = None,
    include_pretend: bool = False,
) -> list[dict[str, Any]]:
    with db.tenant_connection(tenant_id) as conn:
        if subject:
            rows = conn.execute(
                """
                SELECT * FROM practice_evidence
                WHERE subject = %s AND (%s OR pretend = false)
                ORDER BY created_at DESC
                """,
                (subject, include_pretend),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM practice_evidence
                WHERE (%s OR pretend = false)
                ORDER BY created_at DESC
                LIMIT 200
                """,
                (include_pretend,),
            ).fetchall()
    return [_row_to_evidence(dict(r)) for r in rows]
