"""W-03 / J-02 — finding type → skill → micro-video + VR exercise (expert-approved stub)."""
from __future__ import annotations

from typing import Any

# Illustrative expert table from scenario requirements (W-03).
FINDING_TO_SKILL: dict[str, dict[str, Any]] = {
    "uneven_bead_width": {
        "skill": "travel_speed",
        "finding_type": "uneven_bead_width",
        "micro_video": {"id": "rs_travel_speed_01", "title": "Travel speed — even bead", "minutes": 3},
        "vr_exercise": {"id": "vr_travel_speed_01", "title": "VR: hold travel speed", "skill": "travel_speed"},
    },
    "undercut": {
        "skill": "torch_angle_settings",
        "finding_type": "undercut",
        "micro_video": {"id": "rs_angle_01", "title": "Torch angle and settings", "minutes": 3},
        "vr_exercise": {"id": "vr_angle_01", "title": "VR: torch angle", "skill": "torch_angle_settings"},
    },
    "porosity": {
        "skill": "gas_coverage_cleanliness",
        "finding_type": "porosity",
        "micro_video": {"id": "rs_gas_01", "title": "Gas coverage and cleanliness", "minutes": 3},
        "vr_exercise": {"id": "vr_gas_01", "title": "VR: gas coverage", "skill": "gas_coverage_cleanliness"},
    },
    "bead_width_consistency": {
        "skill": "travel_speed",
        "finding_type": "uneven_bead_width",
        "micro_video": {"id": "rs_travel_speed_01", "title": "Travel speed — even bead", "minutes": 3},
        "vr_exercise": {"id": "vr_travel_speed_01", "title": "VR: hold travel speed", "skill": "travel_speed"},
    },
    "hv_isolation_check": {
        "skill": "hv_isolation_check",
        "finding_type": "hv_isolation_missed",
        "micro_video": {"id": "rs_hv_iso_01", "title": "Verify HV isolation", "minutes": 3},
        "vr_exercise": {"id": "vr_hv_iso_01", "title": "VR: HV isolation procedure", "skill": "hv_isolation_check"},
    },
    "procedure_order": {
        "skill": "procedure_order",
        "finding_type": "step_out_of_order",
        "micro_video": {"id": "rs_order_01", "title": "Keep procedure order", "minutes": 2},
        "vr_exercise": {"id": "vr_order_01", "title": "VR: procedure order", "skill": "procedure_order"},
    },
    "photo_quality": {
        "skill": "evidence_capture",
        "finding_type": "unusable_media",
        "micro_video": {"id": "rs_photo_01", "title": "How to photograph a weld", "minutes": 2},
        "vr_exercise": None,
    },
}


def map_finding(skill_or_type: str) -> dict[str, Any]:
    key = (skill_or_type or "").strip()
    if key in FINDING_TO_SKILL:
        return dict(FINDING_TO_SKILL[key])
    # fallback: treat as skill id itself
    return {
        "skill": key or "general",
        "finding_type": key or "general",
        "micro_video": {"id": f"rs_{key or 'general'}_01", "title": f"Review: {key or 'technique'}", "minutes": 3},
        "vr_exercise": {"id": f"vr_{key or 'general'}_01", "title": f"VR: {key or 'technique'}", "skill": key or "general"},
    }


def enrichment_for_findings(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for f in findings:
        mapped = map_finding(str(f.get("skill") or f.get("finding_type") or ""))
        row = dict(f)
        row["skill"] = mapped["skill"]
        row["finding_type"] = mapped["finding_type"]
        row["matched_video"] = mapped.get("micro_video")
        row["matched_vr"] = mapped.get("vr_exercise")
        out.append(row)
    return out
