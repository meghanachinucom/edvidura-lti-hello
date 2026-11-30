"""AI evaluation adapters (v1 stubs: WeldIQ + walkthrough)."""
from __future__ import annotations

from typing import Any

from app.domain.skills_map import enrichment_for_findings


def common_evaluation(
    *,
    adapter: str,
    findings: list[dict[str, Any]],
    confidence: str = "medium",
    label: str = "suggestion",
    raw: dict[str, Any] | None = None,
    suggested_comment: str = "",
) -> dict[str, Any]:
    """J-05 common format + W-04 surface-check labelling."""
    conf = confidence if confidence in {"high", "medium", "low", "unsure"} else "unsure"
    normalized: list[dict[str, Any]] = []
    for f in findings:
        normalized.append(
            {
                "skill": str(f.get("skill") or "general"),
                "severity": str(f.get("severity") or "info"),
                "what_seen": str(f.get("what_seen") or f.get("message") or ""),
                "where": str(f.get("where") or ""),
                "safety_critical": bool(f.get("safety_critical")),
                "accepted": None,
            }
        )
    enriched = enrichment_for_findings(normalized)
    ai_unsure = conf in {"low", "unsure"}
    surface_only = adapter in {"weldiq_stub", "pretend_weldiq"}
    if surface_only and "surface" not in (label or "").lower():
        label = f"{label} — surface check only"
    return {
        "adapter": adapter,
        "confidence": conf,
        "label": label,
        "findings": [] if ai_unsure and conf == "unsure" and any(
            f.get("skill") == "photo_quality" for f in enriched
        ) else enriched,
        "raw": raw or {},
        "is_suggestion": True,
        "ai_unsure": ai_unsure,
        "surface_check_only": surface_only,
        "suggested_comment": suggested_comment
        or (
            "AI unsure — please review without relying on this judgement"
            if ai_unsure
            else "Suggestion only — instructor must decide"
        ),
    }


def evaluate_weldiq_stub(
    *,
    media_ref: str,
    task_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ref = (media_ref or "").lower()
    meta = task_meta or {}
    weld_type = str(meta.get("weld_type") or "fillet")
    position = str(meta.get("position") or "flat")
    raw = {
        "media_ref": media_ref,
        "weld_type": weld_type,
        "position": position,
        "material": meta.get("material"),
        "thickness_mm": meta.get("thickness_mm"),
        "process": meta.get("process"),
    }

    if "blur" in ref or "dark" in ref or "unusable" in ref:
        return common_evaluation(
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
            raw=raw,
        )

    if "unsafe" in ref or "ppe_missing" in ref:
        return common_evaluation(
            adapter="weldiq_stub",
            confidence="medium",
            label="suggestion — surface check only",
            findings=[
                {
                    "skill": "workshop_safety",
                    "severity": "blocker",
                    "what_seen": "Possible unsafe condition visible in frame",
                    "where": "full_frame",
                    "safety_critical": True,
                }
            ],
            raw=raw,
            suggested_comment="Flag for instructor — safety concern in photo",
        )

    if "uneven" in ref or "wide" in ref:
        return common_evaluation(
            adapter="weldiq_stub",
            confidence="medium",
            label="suggestion — surface check only",
            findings=[
                {
                    "skill": "bead_width_consistency",
                    "severity": "needs_work",
                    "what_seen": "Uneven bead width along the weld face",
                    "where": "center_third",
                }
            ],
            raw=raw,
            suggested_comment="Good attempt — next, keep bead width even (travel speed)",
        )

    if "undercut" in ref:
        return common_evaluation(
            adapter="weldiq_stub",
            confidence="medium",
            label="suggestion — surface check only",
            findings=[
                {
                    "skill": "undercut",
                    "severity": "needs_work",
                    "what_seen": "Possible undercut along toe",
                    "where": "toe_line",
                }
            ],
            raw=raw,
        )

    return common_evaluation(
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
        raw=raw,
        suggested_comment="Clean surface appearance — confirm soundness with your own test before advancing",
    )


def evaluate_walkthrough_stub(
    *,
    media_ref: str,
    task_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """A-03 style findings: done / skipped / out of order / wrong tool / not visible."""
    ref = (media_ref or "").lower()
    meta = task_meta or {}
    steps = meta.get("steps") if isinstance(meta.get("steps"), list) else []

    if "skip" in ref or "miss" in ref:
        findings = [
            {
                "skill": "hv_isolation_check",
                "severity": "blocker",
                "what_seen": "Safety-critical isolation check not visible",
                "where": "t=00:42",
                "safety_critical": True,
                "step_status": "not_visible",
            }
        ]
        return common_evaluation(
            adapter="walkthrough_stub",
            confidence="medium",
            label="suggestion",
            findings=findings,
            raw={"media_ref": media_ref, "steps_expected": len(steps)},
            suggested_comment="Isolation check missing — cannot pass until verified",
        )

    if "order" in ref:
        return common_evaluation(
            adapter="walkthrough_stub",
            confidence="medium",
            label="suggestion",
            findings=[
                {
                    "skill": "procedure_order",
                    "severity": "needs_work",
                    "what_seen": "Step appears out of order",
                    "where": "t=01:10",
                    "step_status": "out_of_order",
                }
            ],
            raw={"media_ref": media_ref},
        )

    return common_evaluation(
        adapter="walkthrough_stub",
        confidence="medium",
        label="suggestion",
        findings=[
            {
                "skill": "procedure_order",
                "severity": "ok",
                "what_seen": "Visible steps appear in expected order",
                "where": "full_clip",
                "step_status": "done",
            }
        ],
        raw={"media_ref": media_ref, "steps_expected": len(steps)},
    )


def evaluate_for_scenario(
    scenario: str,
    *,
    media_ref: str,
    task_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if scenario == "automotive":
        return evaluate_walkthrough_stub(media_ref=media_ref, task_meta=task_meta)
    return evaluate_weldiq_stub(media_ref=media_ref, task_meta=task_meta)
