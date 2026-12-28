"""Programme catalogue: welding matrix (W-06) + automotive procedures (A-02/A-08)."""
from __future__ import annotations

from typing import Any

# Illustrative progression: fillet before groove; flat → horizontal → vertical → overhead
WELDING_MATRIX: list[dict[str, Any]] = [
    {"cell": "fillet_flat", "weld_type": "fillet", "position": "flat", "level": 1, "order": 1},
    {"cell": "fillet_horizontal", "weld_type": "fillet", "position": "horizontal", "level": 1, "order": 2},
    {"cell": "fillet_vertical", "weld_type": "fillet", "position": "vertical", "level": 2, "order": 3},
    {"cell": "fillet_overhead", "weld_type": "fillet", "position": "overhead", "level": 2, "order": 4},
    {"cell": "groove_flat", "weld_type": "groove", "position": "flat", "level": 3, "order": 5},
]

AUTOMOTIVE_PROCEDURES: list[dict[str, Any]] = [
    {
        "procedure_code": "hv_isolation",
        "title": "High-voltage service — isolation check",
        "level": 1,
        "order": 1,
        "qualification_tasks": ["HV-ISO-01"],
        "steps": [
            {"n": 1, "label": "PPE on", "tool": "PPE kit", "expected": "PPE visible", "safety_critical": True},
            {"n": 2, "label": "Secure vehicle", "tool": "lift/chocks", "expected": "vehicle secured", "safety_critical": True},
            {
                "n": 3,
                "label": "Verify HV isolation",
                "tool": "HV tester",
                "expected": "zero energy confirmed",
                "safety_critical": True,
                "value_spec": None,
            },
            {"n": 4, "label": "Begin service steps", "tool": "service tools", "expected": "work starts after isolation", "safety_critical": False},
        ],
    },
    {
        "procedure_code": "brake_pad_replace",
        "title": "Brake pad replacement",
        "level": 1,
        "order": 2,
        "qualification_tasks": ["BRK-01"],
        "steps": [
            {"n": 1, "label": "Secure vehicle on lift", "tool": "lift", "expected": "secured", "safety_critical": True},
            {"n": 2, "label": "Remove wheel", "tool": "impact gun", "expected": "wheel off", "safety_critical": False},
            {
                "n": 3,
                "label": "Torque caliper bolts",
                "tool": "torque wrench",
                "expected": "in range",
                "safety_critical": False,
                "value_spec": {"min": 25, "max": 35, "unit": "Nm"},
            },
        ],
    },
]

DEFAULT_PROGRAMME: dict[str, Any] = {
    "passes_required_per_task": 2,  # J-17
    "max_corrective_points": 2,  # J-09
    "queue_warn_after_hours": 24,  # J-10 {1 working day}
    "stall_idle_days": 7,  # J-20
    "stall_same_finding_times": 3,  # J-20
    "photo_guide": [  # W-01
        "Weld cooled and cleaned",
        "Set distance and angle",
        "Good light",
        "Scale reference in frame",
    ],
    "video_guide": [  # A-01
        "Hands-free recording (mounted, worn, or second person)",
        "Clear start and end for the procedure",
        "Never hold a phone while working",
    ],
}


def welding_tasks_spec() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for cell in WELDING_MATRIX:
        code = f"weld_{cell['weld_type']}_{cell['position']}"
        out.append(
            {
                "scenario": "welding",
                "task_code": code,
                "title": f"{cell['weld_type'].title()} weld — {cell['position']}",
                "description": "Complete the weld, cool/clean, then upload a clear photo with scale reference.",
                "meta": {
                    "weld_type": cell["weld_type"],
                    "position": cell["position"],
                    "cell": cell["cell"],
                    "level": cell["level"],
                    "order": cell["order"],
                    "material": "mild_steel",
                    "thickness_mm": 3,
                    "process": "GMAW",
                    "requires_safety": True,
                    "requires_theory": True,
                    "requires_drills": True,
                },
            }
        )
    return out


def automotive_tasks_spec() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for proc in AUTOMOTIVE_PROCEDURES:
        out.append(
            {
                "scenario": "automotive",
                "task_code": f"auto_{proc['procedure_code']}",
                "title": proc["title"],
                "description": "Record the procedure hands-free; safety-critical steps must be visible.",
                "meta": {
                    "procedure": proc["procedure_code"],
                    "level": proc["level"],
                    "order": proc["order"],
                    "steps": proc["steps"],
                    "qualification_tasks": proc["qualification_tasks"],
                    "safety_critical": [s["label"] for s in proc["steps"] if s.get("safety_critical")],
                    "requires_safety": True,
                    "requires_theory": True,
                    "requires_drills": True,
                },
            }
        )
    return out


def all_default_tasks() -> list[dict[str, Any]]:
    return welding_tasks_spec() + automotive_tasks_spec()


def progression_map(
    *,
    scenario: str,
    passed_cells: set[str],
    in_practice: set[str],
) -> list[dict[str, Any]]:
    """W-06 / A-08 — locked | in_practice | passed."""
    rows: list[dict[str, Any]] = []
    if scenario == "welding":
        for cell in WELDING_MATRIX:
            key = cell["cell"]
            status = "locked"
            if key in passed_cells:
                status = "passed"
            elif key in in_practice:
                status = "in_practice"
            elif cell["order"] == 1 or any(
                c["cell"] in passed_cells for c in WELDING_MATRIX if c["order"] == cell["order"] - 1
            ):
                status = "in_practice" if key in in_practice else "available"
            rows.append({**cell, "status": status})
    else:
        for proc in AUTOMOTIVE_PROCEDURES:
            key = proc["procedure_code"]
            status = "locked"
            if key in passed_cells:
                status = "passed"
            elif key in in_practice:
                status = "in_practice"
            elif proc["order"] == 1 or any(
                p["procedure_code"] in passed_cells
                for p in AUTOMOTIVE_PROCEDURES
                if p["order"] == proc["order"] - 1
            ):
                status = "in_practice" if key in in_practice else "available"
            rows.append(
                {
                    "cell": key,
                    "procedure": key,
                    "title": proc["title"],
                    "level": proc["level"],
                    "order": proc["order"],
                    "status": status,
                    "qualification_tasks": proc["qualification_tasks"],
                }
            )
    return rows
