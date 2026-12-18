"""J-09 message draft/validate + J-21 low-risk auto encouragement rules."""
from __future__ import annotations

from typing import Any

MAX_MESSAGE_CHARS = 280
DEFAULT_MAX_CORRECTIVE = 2

_POSITIVE_CUES = ("good", "well", "nice", "solid", "clean", "strong", "+")


def draft_message(
    *,
    decision: str,
    findings: list[dict[str, Any]] | None,
    positive: str = "",
    next_step: str = "",
) -> str:
    """System draft for instructor edit/approve (J-09)."""
    pos = (positive or "").strip()
    nxt = (next_step or "").strip()
    needs = [f for f in (findings or []) if str(f.get("severity") or "") not in {"ok", ""}]
    if not pos:
        pos = "Good effort on this attempt"
    if not nxt:
        if decision in {"reinforce", "repeat"}:
            skill = needs[0].get("skill") if needs else "the technique"
            nxt = f"Focus next on {str(skill).replace('_', ' ')}"
        elif decision == "advance":
            nxt = "Ready for the next task when you are"
        elif decision == "coach_in_person":
            nxt = "Let's review this together in person"
        else:
            nxt = "Try the task again when ready"
    corrective = []
    for f in needs[:DEFAULT_MAX_CORRECTIVE]:
        corrective.append(str(f.get("what_seen") or f.get("skill") or ""))
    parts = [f"{pos}.", f"Next: {nxt}."]
    if corrective and decision in {"reinforce", "repeat", "coach_in_person"}:
        parts.append("Watch for: " + "; ".join(c for c in corrective if c) + ".")
    return " ".join(parts)[:MAX_MESSAGE_CHARS]


def validate_message(
    decision: str,
    message: str,
    *,
    max_corrective: int = DEFAULT_MAX_CORRECTIVE,
) -> str:
    msg = (message or "").strip()
    if decision in {"advance", "reinforce", "pass"}:
        if not msg:
            raise ValueError("Message required: include one specific positive and next step")
        if len(msg) > MAX_MESSAGE_CHARS:
            raise ValueError(f"Message must be <= {MAX_MESSAGE_CHARS} characters")
        low = msg.lower()
        if not any(c in low for c in _POSITIVE_CUES) and len(msg) < 12:
            raise ValueError("Feedback must name something positive and a next step")
        # light corrective-count heuristic: semicolon / "watch for" lists
        if "watch for:" in low:
            after = low.split("watch for:", 1)[1]
            points = [p for p in after.replace(";", ",").split(",") if p.strip()]
            if len(points) > max_corrective:
                raise ValueError(f"No more than {max_corrective} corrective points")
    return msg


def rule_allows_auto_encourage(
    rule: dict[str, Any],
    *,
    evaluation: dict[str, Any] | None,
    prior_pass_on_task: bool,
) -> bool:
    """
    J-21: only low-risk encouragement may auto-release.
    Never auto: corrections, passes, level changes, safety.
    """
    if not rule.get("enabled"):
        return False
    if rule.get("kind") != "low_risk_encourage":
        return False
    if not prior_pass_on_task:
        return False
    if not evaluation:
        return False
    if evaluation.get("confidence") in {"low", "unsure"}:
        return False
    findings = evaluation.get("findings") or []
    for f in findings:
        sev = str(f.get("severity") or "")
        if sev in {"blocker", "needs_work"}:
            return False
        if f.get("safety_critical"):
            return False
    return True
