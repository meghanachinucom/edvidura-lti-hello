"""G-* pretend student runner — separate queue, never mixes with live (G-09)."""
from __future__ import annotations

from typing import Any
from uuid import uuid4

# Five types from student behaviour agents (odds stub — G-02).
STUDENT_TYPES: list[dict[str, Any]] = [
    {"type": "steady", "submit_p": 0.9, "usable_p": 0.85, "watch_p": 0.8, "vr_p": 0.75, "return_p": 0.85, "quit_p": 0.05},
    {"type": "anxious", "submit_p": 0.7, "usable_p": 0.7, "watch_p": 0.9, "vr_p": 0.5, "return_p": 0.6, "quit_p": 0.15},
    {"type": "rushed", "submit_p": 0.95, "usable_p": 0.55, "watch_p": 0.4, "vr_p": 0.3, "return_p": 0.7, "quit_p": 0.1},
    {"type": "stuck", "submit_p": 0.6, "usable_p": 0.75, "watch_p": 0.7, "vr_p": 0.6, "return_p": 0.4, "quit_p": 0.25},
    {"type": "confident", "submit_p": 0.85, "usable_p": 0.9, "watch_p": 0.5, "vr_p": 0.55, "return_p": 0.8, "quit_p": 0.08},
]


def _rng(seed: int) -> Any:
    # Simple LCG so G-06 replay is deterministic without importing random module state.
    state = seed & 0xFFFFFFFF

    def next_float() -> float:
        nonlocal state
        state = (1664525 * state + 1013904223) & 0xFFFFFFFF
        return state / 0x100000000

    return next_float


def build_pretend_eval(skill_level: float, *, scenario: str) -> dict[str, Any]:
    """G-03: pretend eval from skill level — never calls real WeldIQ / walkthrough."""
    if scenario == "welding":
        if skill_level < 0.45:
            findings = [
                {
                    "skill": "bead_width_consistency",
                    "severity": "needs_work",
                    "what_seen": "Uneven bead width (pretend)",
                    "where": "center_third",
                }
            ]
            conf = "medium"
            media = "library_weld_uneven_01.jpg"
        else:
            findings = [
                {
                    "skill": "surface_appearance",
                    "severity": "ok",
                    "what_seen": "No obvious surface defects (pretend)",
                    "where": "full_bead",
                }
            ]
            conf = "high"
            media = "library_weld_clean_01.jpg"
        return {
            "adapter": "pretend_weldiq",
            "confidence": conf,
            "label": "suggestion — surface check only",
            "findings": findings,
            "is_suggestion": True,
            "surface_check_only": True,
            "library_media_ref": media,
            "raw": {"pretend": True, "skill_level": skill_level},
        }
    # automotive
    if skill_level < 0.5:
        findings = [
            {
                "skill": "hv_isolation_check",
                "severity": "blocker",
                "what_seen": "Isolation check not visible (pretend)",
                "where": "t=00:42",
                "safety_critical": True,
            }
        ]
        media = "library_hv_miss_01.mp4"
        conf = "medium"
    else:
        findings = [
            {
                "skill": "procedure_order",
                "severity": "ok",
                "what_seen": "Steps appear in order (pretend)",
                "where": "full_clip",
            }
        ]
        media = "library_hv_ok_01.mp4"
        conf = "high"
    return {
        "adapter": "pretend_walkthrough",
        "confidence": conf,
        "label": "suggestion",
        "findings": findings,
        "is_suggestion": True,
        "surface_check_only": False,
        "library_media_ref": media,
        "raw": {"pretend": True, "skill_level": skill_level},
    }


def simulate_run(
    *,
    seed: int,
    scenario: str = "welding",
    max_new_decisions: int = 100,
    effect_size: float = 0.15,
    expert_decisions: dict[str, str] | None = None,
) -> dict[str, Any]:
    """
    Lightweight pretend loop (G-01..G-12 core).
    expert_decisions maps case_key → advance|reinforce|repeat for G-06 replay.
    """
    nxt = _rng(seed)
    recorded = dict(expert_decisions or {})
    students: list[dict[str, Any]] = []
    new_decisions = 0
    recheck_ids: list[str] = []

    for st in STUDENT_TYPES:
        skill = 0.35 + 0.1 * (hash(st["type"]) % 5)
        stall_stage = None
        loops = 0
        decisions_needed = 0
        history: list[dict[str, Any]] = []
        quit = False

        for stage in ("theory", "drills", "practice", "evidence", "decision", "micro", "vr", "retry", "level"):
            if quit:
                break
            if stage == "evidence":
                if nxt() > st["submit_p"]:
                    stall_stage = "submit"
                    quit = True
                    break
                if nxt() > st["usable_p"]:
                    history.append({"stage": "evidence", "usable": False})
                    stall_stage = "usable_media"
                    # retry once
                    if nxt() > st["return_p"]:
                        quit = True
                        break
                eval_ = build_pretend_eval(skill, scenario=scenario)
                case_key = f"{st['type']}:{eval_['findings'][0]['skill']}:{eval_['confidence']}"
                decision = recorded.get(case_key)
                if decision is None:
                    if new_decisions >= max_new_decisions:
                        stall_stage = "expert_cap"
                        quit = True
                        break
                    # default expert heuristic
                    sev = eval_["findings"][0].get("severity")
                    decision = "advance" if sev == "ok" else "reinforce"
                    recorded[case_key] = decision
                    new_decisions += 1
                    if len(recheck_ids) < 20:
                        recheck_ids.append(case_key)
                decisions_needed += 1
                history.append(
                    {
                        "stage": "evidence",
                        "usable": True,
                        "evaluation": eval_,
                        "decision": decision,
                        "library_media_ref": eval_.get("library_media_ref"),
                        "pretend": True,
                    }
                )
                if decision == "reinforce":
                    loops += 1
                    if nxt() > st["watch_p"]:
                        stall_stage = "micro_learning"
                        quit = True
                        break
                    if nxt() > st["vr_p"]:
                        # skip-VR allowed path still counts as attempted
                        history.append({"stage": "vr", "skipped": True})
                    else:
                        history.append({"stage": "vr", "completed": True})
                        skill = min(1.0, skill + effect_size)  # G-07
                    if nxt() > st["return_p"]:
                        stall_stage = "return_practice"
                        quit = True
                        break
                elif decision == "advance":
                    history.append({"stage": "level", "advanced": True})
            if nxt() < st["quit_p"] and stage in {"practice", "retry"}:
                stall_stage = stage
                quit = True

        students.append(
            {
                "type": st["type"],
                "subject": f"pretend-{st['type']}-{seed}",
                "stall_stage": stall_stage,
                "loops": loops,
                "instructor_decisions": decisions_needed,
                "history": history,
                "pretend": True,
            }
        )

    # G-15 agreement stub: re-show 20 cases; same seed → same decision → 100% match
    agreement = 1.0 if recheck_ids else None

    return {
        "run_id": str(uuid4()),
        "seed": seed,
        "scenario": scenario,
        "pretend": True,
        "max_new_decisions": max_new_decisions,
        "new_decisions_used": new_decisions,
        "effect_size": effect_size,
        "students": students,
        "expert_decision_bank": recorded,
        "recheck_sample_size": len(recheck_ids),
        "recheck_agreement": agreement,
        "note": "Pretend results show loop behaviour under written odds — not evidence of real students.",
    }
