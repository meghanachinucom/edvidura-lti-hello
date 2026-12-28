"""
Practice evidence journey — scenario requirements facades.

Loop: gates → submit → AI suggestion → instructor decide → reinforce stubs → progression.
AI never auto-passes. Portable: no FastAPI/Jinja.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.domain import catalog, messaging, pretend
from app.domain.ai_adapters import evaluate_for_scenario
from app.domain.skills_map import map_finding
from app.domain.store import MemoryStore, get_memory_store

DECISIONS = {"repeat", "reinforce", "advance", "coach_in_person"}
# Backward-compatible aliases from early v1
_DECISION_ALIASES = {"pass": "advance", "reject": "repeat"}


def _store(store: MemoryStore | None) -> MemoryStore:
    return store if store is not None else get_memory_store()


def _as_memory(s: MemoryStore) -> MemoryStore:
    return s


def ensure_default_tasks(
    tenant_id: UUID | str,
    *,
    store: MemoryStore | None = None,
) -> list[dict[str, Any]]:
    """Seed welding matrix + automotive procedures (W-06 / A-02 / A-08)."""
    s = _store(store)
    return [s.upsert_task(tenant_id, spec) for spec in catalog.all_default_tasks()]


def complete_prerequisites(
    tenant_id: UUID | str,
    subject: str,
    *,
    theory: bool = True,
    safety: bool = True,
    drills: bool = True,
    safety_confirmed_by: str = "instructor-1",
    consent_recording: bool = True,
    store: MemoryStore | None = None,
) -> dict[str, Any]:
    """J-03 / W-08 / A-07 — mark theory, safety, drills, consent."""
    s = _as_memory(_store(store))
    return s.update_learner(
        tenant_id,
        subject,
        theory_done=theory,
        safety_done=safety,
        drills_done=drills,
        safety_confirmed_by=safety_confirmed_by if safety else "",
        consent_recording=consent_recording,
    )


def set_learner_goal(
    tenant_id: UUID | str,
    subject: str,
    *,
    goal: str,
    pace: str = "normal",
    store: MemoryStore | None = None,
) -> dict[str, Any]:
    """J-23."""
    s = _as_memory(_store(store))
    return s.update_learner(tenant_id, subject, goal=goal, pace=pace)


def check_live_task_unlocked(
    tenant_id: UUID | str,
    subject: str,
    task: dict[str, Any],
    *,
    store: MemoryStore | None = None,
) -> tuple[bool, str]:
    """J-03 / W-08 — theory + safety + drills (+ instructor safety confirm) before live."""
    meta = task.get("meta") if isinstance(task.get("meta"), dict) else {}
    if not (meta.get("requires_theory") or meta.get("requires_safety") or meta.get("requires_drills")):
        return True, ""
    s = _as_memory(_store(store))
    learner = s.get_learner(tenant_id, subject)
    if meta.get("requires_theory") and not learner.get("theory_done"):
        return False, "Complete required theory before the first live practice task"
    if meta.get("requires_safety") and not (learner.get("safety_done") and learner.get("safety_confirmed_by")):
        return False, "Safety module and instructor confirmation required before live practice"
    if meta.get("requires_drills") and not learner.get("drills_done"):
        return False, "Complete required drills before the first live practice task"
    return True, ""


def check_media_quality(
    *,
    media_kind: str,
    media_ref: str,
    scenario: str,
    consent_recording: bool = True,
) -> tuple[bool, str]:
    """J-04 / W-01 / A-01 / A-07."""
    ref = (media_ref or "").strip()
    if not ref:
        return False, "Missing media reference"
    if scenario == "automotive" and not consent_recording:
        return False, "Recording consent required before upload (A-07)"
    low = ref.lower()
    if "blur" in low or "dark" in low or "unusable" in low:
        return False, "Media looks unusable (blur/dark). Retake before upload reaches the teacher."
    if "handheld" in low:
        return False, "Video must be hands-free (mounted, worn, or second person) — A-01"
    if media_kind not in {"photo", "video"}:
        return False, "media_kind must be photo or video"
    if scenario == "welding" and media_kind != "photo":
        return False, "Welding evidence must be a photo"
    if scenario == "automotive" and media_kind != "video":
        return False, "Automotive evidence must be a video"
    return True, ""


def photo_guide() -> list[str]:
    return list(catalog.DEFAULT_PROGRAMME["photo_guide"])


def video_guide() -> list[str]:
    return list(catalog.DEFAULT_PROGRAMME["video_guide"])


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
    store: MemoryStore | None = None,
) -> dict[str, Any]:
    """Student submits evidence; AI runs; item enters instructor queue if usable."""
    s = _store(store)
    task = s.get_task(tenant_id, task_id)
    if not task:
        raise ValueError("Practice task not found")
    scenario = str(task["scenario"])
    kind = media_kind or ("photo" if scenario == "welding" else "video")

    # Gates (memory learners); Postgres path skips learner gate if not available
    consent = True
    if isinstance(s, MemoryStore):
        unlocked, gate_note = check_live_task_unlocked(tenant_id, subject, task, store=s)
        if not unlocked:
            raise ValueError(gate_note)
        learner = s.get_learner(tenant_id, subject)
        consent = bool(learner.get("consent_recording")) if scenario == "automotive" else True

    ok, note = check_media_quality(
        media_kind=kind,
        media_ref=media_ref,
        scenario=scenario,
        consent_recording=consent,
    )
    attempt = dict(attempt_meta or {})
    # W-02: carry process / weld type / position / material / thickness
    meta = task.get("meta") if isinstance(task.get("meta"), dict) else {}
    attempt.setdefault("weld_type", meta.get("weld_type"))
    attempt.setdefault("position", meta.get("position"))
    attempt.setdefault("material", meta.get("material"))
    attempt.setdefault("thickness_mm", meta.get("thickness_mm"))
    attempt.setdefault("process", meta.get("process"))
    attempt.setdefault("procedure", meta.get("procedure"))
    attempt.setdefault("steps", meta.get("steps"))

    if not ok:
        row = s.create_evidence(
            tenant_id,
            {
                "task_id": str(task["id"]),
                "subject": subject,
                "learner_name": learner_name,
                "media_kind": kind,
                "media_ref": media_ref,
                "quality_ok": False,
                "quality_note": note,
                "pretend": pretend,
                "status": "rejected_media",
                "attempt_meta": attempt,
            },
        )
        return {
            "ok": False,
            "reason": note,
            "evidence": row,
            "evaluation": None,
            "queued": False,
            "guide": photo_guide() if scenario == "welding" else video_guide(),
        }

    row = s.create_evidence(
        tenant_id,
        {
            "task_id": str(task["id"]),
            "subject": subject,
            "learner_name": learner_name,
            "media_kind": kind,
            "media_ref": media_ref,
            "quality_ok": True,
            "quality_note": "",
            "pretend": pretend,
            "status": "submitted",
            "attempt_meta": attempt,
        },
    )
    evaluation = evaluate_for_scenario(scenario, media_ref=media_ref, task_meta=meta)
    # J-06: low confidence → AI unsure, no judgement presented as fact
    if evaluation.get("ai_unsure"):
        evaluation["findings"] = [
            {
                **f,
                "presented_as": "unsure",
            }
            for f in evaluation.get("findings") or []
        ]
    saved_eval = s.save_evaluation(tenant_id, row["id"], evaluation)
    updated = s.update_evidence(tenant_id, row["id"], status="queued")

    # J-21 auto low-risk encourage (never pass / safety / corrections)
    auto_msg = None
    if isinstance(s, MemoryStore) and not pretend:
        auto_msg = _maybe_auto_encourage(tenant_id, subject, task, updated or row, saved_eval, store=s)

    comparison = compare_with_previous(tenant_id, subject, str(task["id"]), str(row["id"]), store=s)

    return {
        "ok": True,
        "reason": "",
        "evidence": updated or row,
        "evaluation": saved_eval,
        "queued": auto_msg is None,
        "auto_message": auto_msg,
        "comparison": comparison,
        "surface_check_only": bool(saved_eval.get("surface_check_only")),
        "note": "AI result is a suggestion only. Instructor must decide before student messaging.",
    }


def _maybe_auto_encourage(
    tenant_id: UUID | str,
    subject: str,
    task: dict[str, Any],
    evidence: dict[str, Any],
    evaluation: dict[str, Any],
    *,
    store: MemoryStore,
) -> dict[str, Any] | None:
    learner = store.get_learner(tenant_id, subject)
    pass_counts = learner.get("pass_counts") or {}
    prior = int(pass_counts.get(str(task["id"]), 0)) > 0
    for rule in store.list_auto_rules(tenant_id):
        if messaging.rule_allows_auto_encourage(rule, evaluation=evaluation, prior_pass_on_task=prior):
            msg = messaging.draft_message(decision="advance", findings=evaluation.get("findings") or [])
            logged = store.log_auto_message(
                tenant_id,
                {
                    "rule_id": rule["id"],
                    "evidence_id": evidence["id"],
                    "subject": subject,
                    "message": msg,
                    "kind": "low_risk_encourage",
                },
            )
            store.update_evidence(tenant_id, evidence["id"], status="decided")
            return logged
    return None


def compare_with_previous(
    tenant_id: UUID | str,
    subject: str,
    task_id: str,
    current_evidence_id: str,
    *,
    store: MemoryStore | None = None,
) -> dict[str, Any] | None:
    """J-16 / W-09 — compare new evidence with last for same task."""
    s = _store(store)
    prev = None
    for ev in s.list_evidence_for_subject(tenant_id, subject):
        if str(ev["task_id"]) != str(task_id):
            continue
        if str(ev["id"]) == str(current_evidence_id):
            continue
        if ev.get("status") == "rejected_media":
            continue
        prev = ev
        break
    if not prev:
        return None
    cur_eval = s.get_evaluation(tenant_id, current_evidence_id)
    prev_eval = s.get_evaluation(tenant_id, str(prev["id"]))
    cur_bad = _needs_work_count(cur_eval)
    prev_bad = _needs_work_count(prev_eval)
    if cur_bad < prev_bad:
        trend = "better"
    elif cur_bad > prev_bad:
        trend = "worse"
    else:
        trend = "same"
    return {
        "previous_evidence_id": prev["id"],
        "previous_media_ref": prev.get("media_ref"),
        "current_evidence_id": current_evidence_id,
        "trend": trend,
        "previous_findings": (prev_eval or {}).get("findings") or [],
        "current_findings": (cur_eval or {}).get("findings") or [],
    }


def _needs_work_count(evaluation: dict[str, Any] | None) -> int:
    if not evaluation:
        return 0
    return sum(1 for f in evaluation.get("findings") or [] if str(f.get("severity")) not in {"ok", ""})


def instructor_queue(
    tenant_id: UUID | str,
    *,
    pretend: bool = False,
    store: MemoryStore | None = None,
) -> list[dict[str, Any]]:
    """Oldest first — J-10; pretend queue separate — G-09."""
    s = _store(store)
    programme = catalog.DEFAULT_PROGRAMME
    if isinstance(s, MemoryStore):
        programme = s.get_programme(tenant_id)
    warn_hours = float(programme.get("queue_warn_after_hours") or 24)
    out: list[dict[str, Any]] = []
    now = datetime.now(timezone.utc)
    for ev in s.list_queue(tenant_id, pretend=pretend):
        task = s.get_task(tenant_id, str(ev["task_id"]))
        evaluation = s.get_evaluation(tenant_id, str(ev["id"]))
        waiting_hours = 0.0
        created = ev.get("created_at")
        if created:
            try:
                ts = datetime.fromisoformat(str(created).replace("Z", "+00:00"))
                waiting_hours = max(0.0, (now - ts).total_seconds() / 3600.0)
            except ValueError:
                waiting_hours = 0.0
        history = s.list_evidence_for_subject(tenant_id, str(ev["subject"]))
        comparison = compare_with_previous(
            tenant_id, str(ev["subject"]), str(ev["task_id"]), str(ev["id"]), store=s
        )
        out.append(
            {
                "evidence": ev,
                "task": task,
                "evaluation": evaluation,
                "history_count": len(history),
                "waiting_hours": round(waiting_hours, 2),
                "waiting_warning": waiting_hours >= warn_hours,
                "comparison": comparison,
                "pretend": bool(ev.get("pretend")),
            }
        )
    return out


def draft_feedback(
    *,
    decision: str,
    evaluation: dict[str, Any] | None,
    positive: str = "",
    next_step: str = "",
) -> str:
    return messaging.draft_message(
        decision=_normalize_decision(decision),
        findings=(evaluation or {}).get("findings") or [],
        positive=positive,
        next_step=next_step,
    )


def _normalize_decision(decision: str) -> str:
    d = (decision or "").strip()
    d = _DECISION_ALIASES.get(d, d)
    if d not in DECISIONS:
        raise ValueError("decision must be repeat | reinforce | advance | coach_in_person")
    return d


def build_reinforce_steps(
    evaluation: dict[str, Any] | None,
    message: str,
    *,
    skip_vr: bool = False,
) -> list[dict[str, Any]]:
    """J-12/J-13/J-14/J-15 — videos then VR then bench; skip-VR allowed."""
    steps: list[dict[str, Any]] = []
    findings = (evaluation or {}).get("findings") or []
    for f in findings:
        if str(f.get("severity") or "") in {"ok"}:
            continue
        mapped = map_finding(str(f.get("skill") or ""))
        skill = mapped["skill"]
        video = mapped.get("micro_video") or {}
        steps.append(
            {
                "n": len(steps) + 1,
                "kind": "micro_video",
                "skill": skill,
                "label": video.get("title") or f"Watch: {skill.replace('_', ' ')}",
                "minutes": video.get("minutes") or 3,
                "check_question": f"What is one cue for {skill.replace('_', ' ')}?",
                "reason": str(f.get("what_seen") or ""),
                "source": "real_skill_stub",
                "item_id": video.get("id"),
            }
        )
        if not skip_vr and mapped.get("vr_exercise"):
            vr = mapped["vr_exercise"]
            steps.append(
                {
                    "n": len(steps) + 1,
                    "kind": "vr_exercise",
                    "skill": skill,
                    "label": vr.get("title") or f"VR: {skill}",
                    "reason": str(f.get("what_seen") or ""),
                    "source": "vr_stub",
                    "item_id": vr.get("id"),
                    "skippable": True,
                }
            )
        steps.append(
            {
                "n": len(steps) + 1,
                "kind": "bench_retry",
                "skill": skill,
                "label": f"Practise again focusing on {skill.replace('_', ' ')}",
                "reason": message,
                "source": "instructor",
            }
        )
    if not steps:
        steps.append(
            {
                "n": 1,
                "kind": "bench_retry",
                "skill": "general",
                "label": "Review instructor notes and retry the task",
                "reason": message,
                "source": "instructor",
            }
        )
    plain = "Then ".join(
        ["First watch the matched videos"]
        + (["practise in VR (or skip if needed)"] if not skip_vr else ["skip VR if you prefer"])
        + ["return to the bench"]
    )
    for st in steps:
        st["plan_plain"] = plain
    return steps


def decide(
    tenant_id: UUID | str,
    *,
    evidence_id: str,
    instructor_subject: str,
    decision: str,
    message: str = "",
    in_person_notes: str = "",
    finding_overrides: list[dict[str, Any]] | None = None,
    skip_vr: bool = False,
    confirm_level_unlock: bool = False,
    soundness_from_instructor: bool | None = None,
    store: MemoryStore | None = None,
) -> dict[str, Any]:
    """
    Instructor decision (J-07/J-08/J-09).

    decision: repeat | reinforce | advance | coach_in_person
    (aliases: pass→advance, reject→repeat)
    """
    decision_n = _normalize_decision(decision)
    s = _store(store)
    evidence = s.get_evidence(tenant_id, evidence_id)
    if not evidence:
        raise ValueError("Evidence not found")
    if evidence.get("status") == "rejected_media":
        raise ValueError("Cannot decide on rejected media")

    evaluation = s.get_evaluation(tenant_id, evidence_id)
    # A-04: safety-critical miss can never advance
    if decision_n == "advance" and evaluation:
        for f in evaluation.get("findings") or []:
            if f.get("safety_critical") and str(f.get("severity")) not in {"ok"}:
                overridden = False
                for ov in finding_overrides or []:
                    if ov.get("skill") == f.get("skill") and ov.get("accepted") is True:
                        overridden = True
                if not overridden:
                    raise ValueError(
                        "Cannot advance: safety-critical step missed or not visible (A-04). "
                        "Choose reinforce/repeat/coach_in_person, or accept the finding only after verifying."
                    )

    msg = message.strip() or draft_feedback(decision=decision_n, evaluation=evaluation)
    programme = catalog.DEFAULT_PROGRAMME
    if isinstance(s, MemoryStore):
        programme = s.get_programme(tenant_id)
    msg = messaging.validate_message(
        decision_n,
        msg,
        max_corrective=int(programme.get("max_corrective_points") or 2),
    )

    overrides = finding_overrides or []
    # J-11: record AI disagreements
    if isinstance(s, MemoryStore) and overrides and evaluation:
        for ov in overrides:
            if ov.get("accepted") is False or ov.get("edited"):
                s.record_ai_disagreement(
                    tenant_id,
                    {
                        "evidence_id": evidence_id,
                        "adapter": evaluation.get("adapter"),
                        "skill": ov.get("skill"),
                        "override": ov,
                        "instructor_subject": instructor_subject,
                    },
                )

    saved = s.save_decision(
        tenant_id,
        evidence_id,
        {
            "instructor_subject": instructor_subject,
            "decision": decision_n,
            "message": msg,
            "finding_overrides": overrides,
            "in_person_notes": in_person_notes or "",
            "soundness_instructor": soundness_from_instructor,
        },
    )
    s.update_evidence(tenant_id, evidence_id, status="decided")

    plan = None
    if decision_n in {"reinforce", "repeat", "coach_in_person"}:
        steps = build_reinforce_steps(evaluation, msg, skip_vr=skip_vr)
        plan = s.save_plan(
            tenant_id,
            evidence_id,
            {
                "subject": evidence["subject"],
                "steps": steps,
                "plain": steps[0].get("plan_plain") if steps else "",
                "message": msg,
            },
        )

    level_event = None
    readiness = None
    if decision_n == "advance" and isinstance(s, MemoryStore):
        level_event = _apply_advance(
            tenant_id,
            evidence,
            instructor_subject=instructor_subject,
            confirm_level_unlock=confirm_level_unlock,
            store=s,
        )
        readiness = readiness_report(tenant_id, evidence["subject"], store=s)

    # W-04: never present photo result as soundness proof
    soundness_note = None
    if evaluation and evaluation.get("surface_check_only"):
        soundness_note = (
            "WeldIQ result is a surface check only. Soundness requires the instructor's own test."
        )

    return {
        "ok": True,
        "decision": saved,
        "reinforce_plan": plan,
        "student_message": msg if decision_n != "repeat" else msg,
        "level_event": level_event,
        "readiness": readiness,
        "soundness_note": soundness_note,
        "readiness_note": "This is practice feedback only — not a certificate.",
    }


def _apply_advance(
    tenant_id: UUID | str,
    evidence: dict[str, Any],
    *,
    instructor_subject: str,
    confirm_level_unlock: bool,
    store: MemoryStore,
) -> dict[str, Any] | None:
    """J-17 — count instructor-approved passes; unlock only with confirmation."""
    task = store.get_task(tenant_id, str(evidence["task_id"]))
    if not task:
        return None
    meta = task.get("meta") if isinstance(task.get("meta"), dict) else {}
    cell = str(meta.get("cell") or meta.get("procedure") or task["task_code"])
    learner = store.get_learner(tenant_id, evidence["subject"])
    counts = dict(learner.get("pass_counts") or {})
    tid_key = str(task["id"])
    counts[tid_key] = int(counts.get(tid_key, 0)) + 1
    programme = store.get_programme(tenant_id)
    needed = int(programme.get("passes_required_per_task") or 2)
    passed_cells = list(learner.get("passed_cells") or [])
    unlocked = None
    if counts[tid_key] >= needed and cell not in passed_cells:
        if confirm_level_unlock:
            passed_cells.append(cell)
            unlocked = {
                "cell": cell,
                "confirmed_by": instructor_subject,
                "passes": counts[tid_key],
            }
        else:
            unlocked = {
                "cell": cell,
                "pending_confirmation": True,
                "passes": counts[tid_key],
                "note": "Instructor must confirm level / cell unlock (J-17)",
            }
    store.update_learner(
        tenant_id,
        evidence["subject"],
        pass_counts=counts,
        passed_cells=passed_cells,
        streak_days=int(learner.get("streak_days") or 0) + 1,
    )
    return unlocked


def confirm_cell_unlock(
    tenant_id: UUID | str,
    subject: str,
    cell: str,
    *,
    instructor_subject: str,
    store: MemoryStore | None = None,
) -> dict[str, Any]:
    s = _as_memory(_store(store))
    learner = s.get_learner(tenant_id, subject)
    cells = list(learner.get("passed_cells") or [])
    if cell not in cells:
        cells.append(cell)
    return s.update_learner(
        tenant_id,
        subject,
        passed_cells=cells,
        last_unlock_by=instructor_subject,
    )


def journey_for_subject(
    tenant_id: UUID | str,
    subject: str,
    *,
    store: MemoryStore | None = None,
) -> dict[str, Any]:
    """J-01 / J-19 journey record + map."""
    s = _store(store)
    items: list[dict[str, Any]] = []
    for ev in s.list_evidence_for_subject(tenant_id, subject):
        if ev.get("pretend"):
            continue
        eid = str(ev["id"])
        items.append(
            {
                "evidence": ev,
                "task": s.get_task(tenant_id, str(ev["task_id"])),
                "evaluation": s.get_evaluation(tenant_id, eid),
                "decision": s.get_decision(tenant_id, eid),
                "reinforce_plan": s.get_plan(tenant_id, eid),
            }
        )
    learner = None
    activities = []
    maps: dict[str, Any] = {}
    if isinstance(s, MemoryStore):
        learner = s.get_learner(tenant_id, subject)
        activities = s.list_activity_results(tenant_id, subject)
        passed = set(learner.get("passed_cells") or [])
        in_practice = {
            str((it.get("task") or {}).get("meta", {}).get("cell")
                or (it.get("task") or {}).get("meta", {}).get("procedure")
                or "")
            for it in items
            if it.get("evidence", {}).get("status") != "rejected_media"
        }
        maps = {
            "welding": catalog.progression_map(
                scenario="welding", passed_cells=passed, in_practice=in_practice
            ),
            "automotive": catalog.progression_map(
                scenario="automotive", passed_cells=passed, in_practice=in_practice
            ),
        }
    return {
        "subject": subject,
        "count": len(items),
        "items": items,
        "learner": learner,
        "activities": activities,
        "maps": maps,
        "readiness_note": "Certification comes only from the certifying body — EdVidura reports readiness only.",
    }


def readiness_report(
    tenant_id: UUID | str,
    subject: str,
    *,
    store: MemoryStore | None = None,
) -> dict[str, Any]:
    """J-18 — readiness only, never a certificate."""
    journey = journey_for_subject(tenant_id, subject, store=store)
    learner = journey.get("learner") or {}
    passes = [
        it
        for it in journey["items"]
        if (it.get("decision") or {}).get("decision") == "advance"
    ]
    return {
        "subject": subject,
        "levels_or_cells_passed": list(learner.get("passed_cells") or []),
        "instructor_signoffs": [
            {
                "evidence_id": it["evidence"]["id"],
                "instructor": (it.get("decision") or {}).get("instructor_subject"),
                "at": (it.get("decision") or {}).get("created_at"),
            }
            for it in passes
        ],
        "evidence_count": journey["count"],
        "maps": journey.get("maps"),
        "disclaimer": (
            "This is a certification readiness report only. "
            "Certification is awarded only by the certifying body's own test."
        ),
        "is_certificate": False,
    }


def record_activity_result(
    tenant_id: UUID | str,
    *,
    subject: str,
    kind: str,
    skill: str,
    item_id: str = "",
    viewed: bool = False,
    completed: bool = False,
    check_answer: str = "",
    vr_score: float | None = None,
    minutes: float | None = None,
    store: MemoryStore | None = None,
) -> dict[str, Any]:
    """J-13 / J-14 activity results into journey record."""
    s = _as_memory(_store(store))
    return s.add_activity_result(
        tenant_id,
        {
            "subject": subject,
            "kind": kind,
            "skill": skill,
            "item_id": item_id,
            "viewed": viewed,
            "completed": completed,
            "check_answer": check_answer,
            "vr_score": vr_score,
            "minutes": minutes,
        },
    )


def refresh_stall_alerts(
    tenant_id: UUID | str,
    *,
    store: MemoryStore | None = None,
) -> list[dict[str, Any]]:
    """J-20 — idle days or same finding N times."""
    s = _as_memory(_store(store))
    programme = s.get_programme(tenant_id)
    idle_days = int(programme.get("stall_idle_days") or 7)
    same_n = int(programme.get("stall_same_finding_times") or 3)
    # group evidence by subject
    subjects: dict[str, list[dict[str, Any]]] = {}
    for ev in list(s.evidence.values()):
        if ev["tenant_id"] != str(tenant_id) or ev.get("pretend"):
            continue
        subjects.setdefault(ev["subject"], []).append(ev)

    created: list[dict[str, Any]] = []
    now = datetime.now(timezone.utc)
    for subject, rows in subjects.items():
        rows = sorted(rows, key=lambda r: r.get("created_at") or "", reverse=True)
        if rows:
            try:
                last = datetime.fromisoformat(str(rows[0]["created_at"]).replace("Z", "+00:00"))
                days = (now - last).total_seconds() / 86400.0
            except ValueError:
                days = 0
            if days >= idle_days:
                created.append(
                    s.add_alert(
                        tenant_id,
                        {
                            "subject": subject,
                            "kind": "idle",
                            "message": f"No submission for {int(days)} days",
                            "suggested_action": "Offer in-person coaching",
                        },
                    )
                )
        # same finding streak
        skill_counts: dict[str, int] = {}
        for ev in rows:
            evaluation = s.get_evaluation(tenant_id, ev["id"])
            if not evaluation:
                continue
            for f in evaluation.get("findings") or []:
                if str(f.get("severity")) in {"ok", ""}:
                    continue
                skill = str(f.get("skill") or "")
                skill_counts[skill] = skill_counts.get(skill, 0) + 1
        for skill, n in skill_counts.items():
            if n >= same_n:
                created.append(
                    s.add_alert(
                        tenant_id,
                        {
                            "subject": subject,
                            "kind": "repeat_finding",
                            "skill": skill,
                            "message": f"Same finding '{skill}' seen {n} times",
                            "suggested_action": "Coach in person on this technique",
                        },
                    )
                )
    return created


def student_request(
    tenant_id: UUID | str,
    *,
    subject: str,
    kind: str,
    message: str,
    evidence_id: str | None = None,
    store: MemoryStore | None = None,
) -> dict[str, Any]:
    """J-22 — reply / question / human review of AI finding."""
    if kind not in {"reply", "question", "human_review"}:
        raise ValueError("kind must be reply | question | human_review")
    s = _as_memory(_store(store))
    return s.add_request(
        tenant_id,
        {
            "subject": subject,
            "kind": kind,
            "message": message,
            "evidence_id": evidence_id,
        },
    )


def upsert_auto_rule(
    tenant_id: UUID | str,
    *,
    kind: str = "low_risk_encourage",
    enabled: bool = True,
    rule_id: str | None = None,
    store: MemoryStore | None = None,
) -> dict[str, Any]:
    """J-21."""
    s = _as_memory(_store(store))
    payload: dict[str, Any] = {"kind": kind, "enabled": enabled}
    if rule_id:
        payload["id"] = rule_id
    return s.upsert_auto_rule(tenant_id, payload)


def ai_agreement_report(
    tenant_id: UUID | str,
    *,
    store: MemoryStore | None = None,
) -> dict[str, Any]:
    """J-11 monthly-style agreement snapshot."""
    s = _as_memory(_store(store))
    rows = s.list_ai_disagreements(tenant_id)
    by_skill: dict[str, int] = {}
    for r in rows:
        skill = str(r.get("skill") or "unknown")
        by_skill[skill] = by_skill.get(skill, 0) + 1
    return {
        "disagreement_count": len(rows),
        "by_skill": by_skill,
        "items": rows,
    }


def run_pretend(
    tenant_id: UUID | str,
    *,
    seed: int = 42,
    scenario: str = "welding",
    max_new_decisions: int = 100,
    effect_size: float = 0.15,
    expert_decisions: dict[str, str] | None = None,
    store: MemoryStore | None = None,
) -> dict[str, Any]:
    """G-12 — EdVidura starts pretend run and stores report (G-09 marked pretend)."""
    s = _as_memory(_store(store))
    report = pretend.simulate_run(
        seed=seed,
        scenario=scenario,
        max_new_decisions=max_new_decisions,
        effect_size=effect_size,
        expert_decisions=expert_decisions,
    )
    return s.save_pretend_run(tenant_id, report)


def get_pretend_run(
    tenant_id: UUID | str,
    run_id: str,
    *,
    store: MemoryStore | None = None,
) -> dict[str, Any] | None:
    s = _as_memory(_store(store))
    return s.get_pretend_run(tenant_id, run_id)
