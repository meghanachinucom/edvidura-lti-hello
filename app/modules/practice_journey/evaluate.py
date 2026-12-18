"""Suggestion-only evaluation adapters (WeldIQ stub). AI never auto-passes."""
from __future__ import annotations

from typing import Any


def _common(
    *,
    adapter: str,
    findings: list[dict[str, Any]],
    confidence: str = "medium",
    label: str = "suggestion",
    suggested_comment: str = "",
    surface_check_only: bool = True,
) -> dict[str, Any]:
    conf = confidence if confidence in {"high", "medium", "low", "unsure"} else "unsure"
    normalized = []
    for f in findings:
        normalized.append(
            {
                "skill": str(f.get("skill") or "general"),
                "severity": str(f.get("severity") or "info"),
                "what_seen": str(f.get("what_seen") or f.get("whatSeen") or ""),
                "where": str(f.get("where") or ""),
                "safety_critical": bool(f.get("safety_critical") or f.get("safetyCritical")),
                "matched_video": f.get("matched_video") or f.get("matchedVideo"),
                "matched_vr": f.get("matched_vr") or f.get("matchedVr"),
                "accepted": None,
            }
        )
    return {
        "adapter": adapter,
        "confidence": conf,
        "label": label,
        "findings": normalized,
        "is_suggestion": True,
        "ai_unsure": conf in {"low", "unsure"},
        "surface_check_only": surface_check_only,
        "suggested_comment": suggested_comment
        or (
            "AI unsure — review without relying on this judgement"
            if conf in {"low", "unsure"}
            else "Suggestion only — instructor must decide"
        ),
    }


def evaluate_weldiq_stub(*, media_ref: str, task_meta: dict[str, Any] | None = None) -> dict[str, Any]:
    ref = (media_ref or "").lower()
    meta = task_meta or {}
    _ = meta  # reserved for process/weld_type context

    if "blur" in ref or "dark" in ref or "unusable" in ref:
        return _common(
            adapter="weldiq_stub",
            confidence="unsure",
            label="AI unsure — visual check only",
            findings=[
                {
                    "skill": "photo_quality",
                    "severity": "blocker",
                    "what_seen": "Photo quality too low for a reliable surface check",
                    "where": "full_frame",
                }
            ],
        )
    if "unsafe" in ref or "ppe_missing" in ref:
        return _common(
            adapter="weldiq_stub",
            confidence="medium",
            findings=[
                {
                    "skill": "workshop_safety",
                    "severity": "blocker",
                    "what_seen": "Possible unsafe condition visible in frame",
                    "where": "full_frame",
                    "safety_critical": True,
                }
            ],
            suggested_comment="Flag for instructor — safety concern in photo",
        )
    if "uneven" in ref or "wide" in ref:
        return _common(
            adapter="weldiq_stub",
            confidence="medium",
            findings=[
                {
                    "skill": "bead_width_consistency",
                    "severity": "needs_work",
                    "what_seen": "Uneven bead width along the weld face",
                    "where": "center_third",
                    "matched_video": "bead_width_micro",
                    "matched_vr": "bead_path_vr",
                }
            ],
            suggested_comment="Keep bead width even (travel speed)",
        )
    if "undercut" in ref:
        return _common(
            adapter="weldiq_stub",
            confidence="medium",
            findings=[
                {
                    "skill": "undercut",
                    "severity": "needs_work",
                    "what_seen": "Possible undercut along toe",
                    "where": "toe_line",
                    "matched_video": "undercut_micro",
                    "matched_vr": "angle_vr",
                }
            ],
        )
    return _common(
        adapter="weldiq_stub",
        confidence="high",
        label="suggestion — surface check only (not proof of soundness)",
        findings=[
            {
                "skill": "surface_appearance",
                "severity": "ok",
                "what_seen": "No obvious surface defects in this photo",
                "where": "full_bead",
            }
        ],
        suggested_comment="Clean surface appearance — confirm soundness before advancing",
    )


def evaluate_for_scenario(
    scenario: str,
    *,
    media_ref: str,
    task_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    # Welding-first product path; automotive kept as thin stub.
    if (scenario or "").lower() == "automotive":
        return _common(
            adapter="walkthrough_stub",
            confidence="medium",
            surface_check_only=False,
            findings=[
                {
                    "skill": "procedure_visible",
                    "severity": "needs_work",
                    "what_seen": "Review walkthrough video for missed or unclear steps",
                    "where": "full_clip",
                }
            ],
        )
    return evaluate_weldiq_stub(media_ref=media_ref, task_meta=task_meta)


def build_reinforce_plan(
    findings: list[dict[str, Any]],
    *,
    skip_vr: bool = False,
) -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = []
    n = 1
    for f in findings:
        sev = str(f.get("severity") or "")
        if sev not in {"needs_work", "blocker"}:
            continue
        skill = str(f.get("skill") or "general")
        steps.append(
            {
                "n": n,
                "kind": "micro_video",
                "skill": skill,
                "label": f"Micro: {skill.replace('_', ' ')}",
                "reason": str(f.get("what_seen") or f.get("whatSeen") or "Reinforce this skill"),
                "done": False,
                "skipped": False,
            }
        )
        n += 1
        if not skip_vr:
            steps.append(
                {
                    "n": n,
                    "kind": "vr_exercise",
                    "skill": skill,
                    "label": f"VR drill: {skill.replace('_', ' ')}",
                    "reason": "Practice the motion before the next live attempt",
                    "done": False,
                    "skipped": False,
                }
            )
            n += 1
        steps.append(
            {
                "n": n,
                "kind": "bench_retry",
                "skill": skill,
                "label": "Bench retry with feedback applied",
                "reason": "Submit a new photo after practice",
                "done": False,
                "skipped": False,
            }
        )
        n += 1
        if len(steps) >= 6:
            break
    return steps
