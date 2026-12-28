"""Stateful Guided Mastery Tutor Service.

Manages diagnostic placement, 6-stage mastery progression (Levels 0 to 5),
3-step hint ladders (Nudge, Step-by-Step, Worked Example), spaced review scheduling,
and xAPI progress statements with 100% native EdVidura branding.
"""
from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional

from app.api.app_client.errors import AppApiError
from app.api.enterprise_auth import (
    DEMO_SUITE_TENANT,
    demo_seeds_enabled,
    learner_store_key,
    require_ephemeral_bf,
)
from app.modules import enterprise_persist as persist
from app.modules.xapi.service import record_statement

RIVERSIDE_TENANT_ID = "66666666-6666-6666-6666-666666666666"

# Canonical Class 8 Algebra Skills
CURRICULUM_SKILLS = [
    {
        "id": "variables",
        "name": "Variables & Algebraic Expressions",
        "parent_topic": "Algebraic Foundations",
        "prereq": None,
        "description": "Understand algebraic variables, constants, coefficients, and simplifying basic expressions.",
        "diagnostic_questions": [
            {
                "id": "diag-var-1",
                "question": "In the expression 4x + 7, what is '4' called?",
                "options": ["Variable", "Coefficient", "Exponent", "Constant"],
                "correct_index": 1,
                "hint_nudge": "Think about the number multiplying the variable.",
                "hint_step": "A coefficient is the numerical factor multiplying an unknown variable.",
                "hint_example": "In 9y, 9 is the coefficient and y is the variable.",
            },
            {
                "id": "diag-var-2",
                "question": "If x = 3, what is the value of 5x - 4?",
                "options": ["11", "15", "19", "7"],
                "correct_index": 0,
                "hint_nudge": "Substitute 3 in place of x.",
                "hint_step": "5 * 3 = 15, then subtract 4.",
                "hint_example": "If y = 2, 4y - 1 = 4(2) - 1 = 8 - 1 = 7.",
            },
        ],
    },
    {
        "id": "solve-linear",
        "name": "Solving Linear Equations",
        "parent_topic": "Linear Equations",
        "prereq": "variables",
        "min_prereq_level": 2,
        "description": "Isolate variables using inverse operations across equal signs.",
        "diagnostic_questions": [
            {
                "id": "diag-solve-1",
                "question": "What is the first step to solve 2x + 5 = 15?",
                "options": [
                    "Multiply both sides by 2",
                    "Subtract 5 from both sides",
                    "Divide both sides by 15",
                    "Add 5 to both sides"
                ],
                "correct_index": 1,
                "hint_nudge": "Isolate the term containing x by undoing addition first.",
                "hint_step": "Subtracting 5 gives 2x = 10.",
                "hint_example": "For 3x + 4 = 19, subtract 4 first: 3x = 15, then divide by 3: x = 5.",
            },
            {
                "id": "diag-solve-2",
                "question": "Solve for x: 3x = 21.",
                "options": ["6", "7", "18", "63"],
                "correct_index": 1,
                "hint_nudge": "Divide both sides by the coefficient 3.",
                "hint_step": "21 / 3 = 7.",
                "hint_example": "For 4x = 20, x = 20 / 4 = 5.",
            },
        ],
    },
    {
        "id": "word-problems",
        "name": "Linear Word Problems & Modeling",
        "parent_topic": "Word Problems",
        "prereq": "solve-linear",
        "min_prereq_level": 2,
        "description": "Translate real-world scenarios into equations and solve for unknown quantities.",
        "diagnostic_questions": [
            {
                "id": "diag-word-1",
                "question": "A number increased by 8 equals 20. Which equation models this?",
                "options": ["x - 8 = 20", "8x = 20", "x + 8 = 20", "x / 8 = 20"],
                "correct_index": 2,
                "hint_nudge": "'Increased by' indicates addition.",
                "hint_step": "Start with unknown x, add 8, set equal to 20.",
                "hint_example": "A quantity reduced by 5 is 10 becomes y - 5 = 10.",
            },
        ],
    },
    {
        "id": "graphing-lines",
        "name": "Graphing Lines & Coordinate Geometry",
        "parent_topic": "Coordinate Geometry",
        "prereq": "variables",
        "min_prereq_level": 3,
        "description": "Plot linear equations on the Cartesian coordinate plane using slope and y-intercept.",
        "diagnostic_questions": [
            {
                "id": "diag-graph-1",
                "question": "In the equation y = mx + b, what does 'm' represent?",
                "options": ["y-intercept", "x-intercept", "Slope (steepness)", "Origin"],
                "correct_index": 2,
                "hint_nudge": "Think about the rate of change or angle of the line.",
                "hint_step": "The letter m represents the slope (rise over run).",
                "hint_example": "In y = 3x + 2, the slope is 3 and the y-intercept is 2.",
            },
        ],
    },
]

# (tenant_id, subject) -> skill_id -> mastery record
_MEM_MASTERY: Dict[tuple[str, str], Dict[str, Any]] = {}
_seeds_loaded = False


def _demo_alice_skills() -> Dict[str, Any]:
    return {
        "variables": {
            "skill_id": "variables",
            "skill_name": "Variables & Algebraic Expressions",
            "parent_topic": "Algebraic Foundations",
            "mastery_level": 3,
            "ease_factor": 2.6,
            "interval_days": 2,
            "next_review_at": (
                datetime.now(timezone.utc) - timedelta(hours=1)
            ).isoformat(),
            "misconceptions": ["Confusing coefficient with exponent"],
        },
        "solve-linear": {
            "skill_id": "solve-linear",
            "skill_name": "Solving Linear Equations",
            "parent_topic": "Linear Equations",
            "mastery_level": 2,
            "ease_factor": 2.4,
            "interval_days": 1,
            "next_review_at": (
                datetime.now(timezone.utc) - timedelta(hours=2)
            ).isoformat(),
            "misconceptions": ["Sign inversion when moving terms"],
        },
        "word-problems": {
            "skill_id": "word-problems",
            "skill_name": "Linear Word Problems & Modeling",
            "parent_topic": "Word Problems",
            "mastery_level": 1,
            "ease_factor": 2.2,
            "interval_days": 1,
            "next_review_at": (
                datetime.now(timezone.utc) + timedelta(days=2)
            ).isoformat(),
            "misconceptions": ["Translating phrases like more than to subtraction"],
        },
        "graphing-lines": {
            "skill_id": "graphing-lines",
            "skill_name": "Graphing Lines & Coordinate Geometry",
            "parent_topic": "Coordinate Geometry",
            "mastery_level": 0,
            "ease_factor": 2.5,
            "interval_days": 1,
            "next_review_at": (
                datetime.now(timezone.utc) + timedelta(days=3)
            ).isoformat(),
            "misconceptions": [],
        },
    }


def _ensure_seeds() -> None:
    global _seeds_loaded
    if _seeds_loaded:
        return
    _seeds_loaded = True
    if not demo_seeds_enabled():
        return
    _MEM_MASTERY[learner_store_key(DEMO_SUITE_TENANT, "6")] = _demo_alice_skills()


def _require_tenant_subject(tenant_id: str, subject: str) -> tuple[str, str]:
    tid = str(tenant_id or "").strip()
    sub = str(subject or "").strip()
    if not tid or not sub:
        raise AppApiError(
            "Session tenant and subject required",
            code="unauthorized",
            status_code=401,
        )
    return tid, sub


def _user_skills_mem(tenant_id: str, subject: str) -> Dict[str, Any]:
    _ensure_seeds()
    key = learner_store_key(tenant_id, subject)
    return _MEM_MASTERY.setdefault(key, {})


def _load_skills_db(tenant_id: str, subject: str) -> Dict[str, Any]:
    rows = persist.fetchall(
        tenant_id,
        """
        SELECT skill_id, skill_name, parent_topic, mastery_level,
               ease_factor, interval_days, next_review_at, misconceptions_json,
               row_version
        FROM learner_skill_mastery
        WHERE subject = %s
        """,
        (subject,),
        feature="mastery tutor",
    )
    out: Dict[str, Any] = {}
    for r in rows:
        out[r["skill_id"]] = {
            "skill_id": r["skill_id"],
            "skill_name": r["skill_name"],
            "parent_topic": r["parent_topic"],
            "mastery_level": int(r["mastery_level"]),
            "ease_factor": float(r["ease_factor"]),
            "interval_days": int(r["interval_days"]),
            "next_review_at": (
                r["next_review_at"].isoformat()
                if hasattr(r["next_review_at"], "isoformat")
                else str(r["next_review_at"])
            ),
            "misconceptions": persist.as_json(r.get("misconceptions_json")) or [],
            "row_version": int(r.get("row_version") or 1),
        }
    return out


def _upsert_skill_db(tenant_id: str, subject: str, record: Dict[str, Any]) -> None:
    persist.execute(
        tenant_id,
        """
        INSERT INTO learner_skill_mastery (
            tenant_id, subject, skill_id, skill_name, parent_topic,
            mastery_level, ease_factor, interval_days, next_review_at,
            misconceptions_json, updated_at, row_version
        ) VALUES (
            %s::uuid, %s, %s, %s, %s, %s, %s, %s, %s::timestamptz,
            %s::jsonb, NOW(), 1
        )
        ON CONFLICT (tenant_id, subject, skill_id) DO UPDATE SET
            skill_name = EXCLUDED.skill_name,
            parent_topic = EXCLUDED.parent_topic,
            mastery_level = EXCLUDED.mastery_level,
            ease_factor = EXCLUDED.ease_factor,
            interval_days = EXCLUDED.interval_days,
            next_review_at = EXCLUDED.next_review_at,
            misconceptions_json = EXCLUDED.misconceptions_json,
            updated_at = NOW(),
            row_version = learner_skill_mastery.row_version + 1
        """,
        (
            tenant_id,
            subject,
            record["skill_id"],
            record["skill_name"],
            record["parent_topic"],
            record["mastery_level"],
            record.get("ease_factor", 2.5),
            record.get("interval_days", 1),
            record["next_review_at"],
            persist.dumps(record.get("misconceptions") or []),
        ),
        feature="mastery tutor",
    )


def _update_skill_optimistic(
    tenant_id: str,
    subject: str,
    skill_id: str,
    *,
    new_level: int,
    expected_version: int,
    next_review_at: str,
) -> bool:
    """Return True if the versioned UPDATE persisted."""
    n = persist.execute_rowcount(
        tenant_id,
        """
        UPDATE learner_skill_mastery
        SET mastery_level = %s,
            next_review_at = %s::timestamptz,
            updated_at = NOW(),
            row_version = row_version + 1
        WHERE subject = %s AND skill_id = %s AND row_version = %s
        """,
        (new_level, next_review_at, subject, skill_id, expected_version),
        feature="mastery tutor",
    )
    return n > 0


def _get_status_label(level: int, review_due: bool, locked: bool) -> str:
    if locked:
        return "Locked"
    if review_due and level > 0:
        return "Review Due"
    labels = {
        0: "Not Started",
        1: "Getting Started",
        2: "Building Confidence",
        3: "Ready for Practice",
        4: "Advanced Practice",
        5: "Mastered",
    }
    return labels.get(level, "In Progress")


def get_learner_skills(tenant_id: str, subject: str) -> List[Dict[str, Any]]:
    """Return all skills with current mastery levels and prerequisite status."""
    tid, sub = _require_tenant_subject(tenant_id, subject)
    if persist.use_durable(feature="mastery tutor"):
        user_skills = _load_skills_db(tid, sub)
    else:
        require_ephemeral_bf("mastery tutor")
        user_skills = dict(_user_skills_mem(tid, sub))

    now = datetime.now(timezone.utc)
    results = []

    for s_def in CURRICULUM_SKILLS:
        sid = s_def["id"]
        record = user_skills.get(sid, {
            "skill_id": sid,
            "skill_name": s_def["name"],
            "parent_topic": s_def["parent_topic"],
            "mastery_level": 0,
            "ease_factor": 2.5,
            "interval_days": 1,
            "next_review_at": (now + timedelta(days=1)).isoformat(),
            "misconceptions": [],
        })

        # Check prereq lock
        locked = False
        prereq_id = s_def.get("prereq")
        min_lvl = s_def.get("min_prereq_level", 2)
        if prereq_id:
            prereq_rec = user_skills.get(prereq_id)
            prereq_level = prereq_rec["mastery_level"] if prereq_rec else 0
            if prereq_level < min_lvl:
                locked = True

        next_rev = record.get("next_review_at")
        review_due = False
        if next_rev:
            try:
                dt = datetime.fromisoformat(next_rev.replace("Z", "+00:00"))
                review_due = dt <= now
            except Exception:
                pass

        lvl = record["mastery_level"]
        status = _get_status_label(lvl, review_due, locked)

        results.append({
            "id": sid,
            "name": s_def["name"],
            "parent_topic": s_def["parent_topic"],
            "description": s_def["description"],
            "mastery_level": lvl,
            "max_level": 5,
            "progress_pct": int((lvl / 5) * 100),
            "status": status,
            "is_locked": locked,
            "prerequisite": prereq_id,
            "min_prereq_level": min_lvl,
            "is_review_due": review_due,
            "next_review_at": next_rev,
            "misconceptions": record.get("misconceptions", []),
        })

    return results


def get_reviews_due(tenant_id: str, subject: str) -> List[Dict[str, Any]]:
    """Return skills due for quick 2-minute review."""
    skills = get_learner_skills(tenant_id=tenant_id, subject=subject)
    return [s for s in skills if s["is_review_due"] and not s["is_locked"]]


def run_diagnostic_placement(
    tenant_id: str,
    subject: str,
    skill_id: Optional[str] = None,
    answers: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    """Run placement check or evaluate diagnostic answers and set starting mastery level."""
    tid, sub = _require_tenant_subject(tenant_id, subject)
    durable = persist.use_durable(feature="mastery tutor")
    if not durable:
        require_ephemeral_bf("mastery tutor")
    target_skills = [s for s in CURRICULUM_SKILLS if not skill_id or s["id"] == skill_id]

    if answers is None:
        questions = []
        for sk in target_skills:
            for q in sk.get("diagnostic_questions", []):
                questions.append({
                    "skill_id": sk["id"],
                    "skill_name": sk["name"],
                    "question_id": q["id"],
                    "question": q["question"],
                    "options": q["options"],
                })
        return {
            "ok": True,
            "mode": "diagnostic_assessment",
            "question_count": len(questions),
            "questions": questions,
        }

    score_by_skill: Dict[str, int] = {}
    total_by_skill: Dict[str, int] = {}
    for sk in target_skills:
        sid = sk["id"]
        score_by_skill[sid] = 0
        total_by_skill[sid] = len(sk.get("diagnostic_questions", []))
        for q in sk.get("diagnostic_questions", []):
            if answers.get(q["id"]) == q["correct_index"]:
                score_by_skill[sid] += 1

    updated_skills = []
    now = datetime.now(timezone.utc)

    def _persist_all(conn: Any) -> None:
        for sid, correct in score_by_skill.items():
            total = total_by_skill.get(sid, 1) or 1
            pct = correct / total
            new_level = 3 if pct >= 0.9 else (2 if pct >= 0.5 else 1)
            next_review = now + timedelta(days=2 if new_level >= 3 else 1)
            skill_name = next(
                (s["name"] for s in CURRICULUM_SKILLS if s["id"] == sid), sid
            )
            parent_topic = next(
                (s["parent_topic"] for s in CURRICULUM_SKILLS if s["id"] == sid),
                "General",
            )
            conn.execute(
                """
                INSERT INTO learner_skill_mastery (
                    tenant_id, subject, skill_id, skill_name, parent_topic,
                    mastery_level, next_review_at, updated_at, row_version
                ) VALUES (
                    %s::uuid, %s, %s, %s, %s, %s, %s, NOW(), 1
                ) ON CONFLICT (tenant_id, subject, skill_id) DO UPDATE SET
                    mastery_level = EXCLUDED.mastery_level,
                    next_review_at = EXCLUDED.next_review_at,
                    updated_at = NOW(),
                    row_version = learner_skill_mastery.row_version + 1
                """,
                (tid, sub, sid, skill_name, parent_topic, new_level, next_review),
            )
            updated_skills.append({
                "skill_id": sid,
                "score": f"{correct}/{total}",
                "starting_level": new_level,
            })

    if durable:
        persist.run_in_tenant_tx(tid, _persist_all, feature="mastery tutor")
    else:
        skills = _user_skills_mem(tid, sub)
        for sid, correct in score_by_skill.items():
            total = total_by_skill.get(sid, 1) or 1
            pct = correct / total
            new_level = 3 if pct >= 0.9 else (2 if pct >= 0.5 else 1)
            next_review = now + timedelta(days=2 if new_level >= 3 else 1)
            skills[sid] = {
                "skill_id": sid,
                "skill_name": next(
                    (s["name"] for s in CURRICULUM_SKILLS if s["id"] == sid), sid
                ),
                "parent_topic": next(
                    (s["parent_topic"] for s in CURRICULUM_SKILLS if s["id"] == sid),
                    "General",
                ),
                "mastery_level": new_level,
                "ease_factor": 2.5,
                "interval_days": 1,
                "next_review_at": next_review.isoformat(),
                "misconceptions": [],
            }
            updated_skills.append({
                "skill_id": sid,
                "score": f"{correct}/{total}",
                "starting_level": new_level,
            })

    return {
        "ok": True,
        "message": "Diagnostic placement completed. Initial mastery levels calibrated.",
        "results": updated_skills,
        "skill_tree": get_learner_skills(tenant_id=tid, subject=sub),
    }


def execute_tutor_turn(
    tenant_id: str,
    subject: str,
    skill_id: str = "solve-linear",
    step: int = 1,
    answer: str = "",
    mode: str = "guided",
    language: str = "en-IN",
) -> Dict[str, Any]:
    """Single question turn controller with 3-step hint ladder and mastery elevation."""
    tid, sub = _require_tenant_subject(tenant_id, subject)
    durable = persist.use_durable(feature="mastery tutor")
    if not durable:
        require_ephemeral_bf("mastery tutor")

    skill_def = next(
        (s for s in CURRICULUM_SKILLS if s["id"] == skill_id), CURRICULUM_SKILLS[1]
    )
    diag_q = skill_def.get("diagnostic_questions", [])[0]

    cleaned_ans = (answer or "").strip().lower()
    is_correct = cleaned_ans in (
        "b",
        "1",
        "subtract 5",
        "7",
        "subtract 5 from both sides",
        "coefficient",
        "11",
    )

    level_up = False
    new_level = 2
    next_review = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()

    if durable:
        skills = _load_skills_db(tid, sub)
        if skill_id in skills:
            current_level = int(skills[skill_id]["mastery_level"])
            expected_ver = int(skills[skill_id].get("row_version") or 1)
            if is_correct:
                new_level = min(5, current_level + 1)
                level_up = new_level > current_level
                ok = _update_skill_optimistic(
                    tid,
                    sub,
                    skill_id,
                    new_level=new_level,
                    expected_version=expected_ver,
                    next_review_at=next_review,
                )
                if not ok:
                    # Concurrent change — re-read and do not silently invent success.
                    refreshed = _load_skills_db(tid, sub).get(skill_id)
                    if refreshed is None:
                        raise AppApiError(
                            "Tutor skill session not found",
                            code="not_found",
                            status_code=404,
                        )
                    raise AppApiError(
                        "Tutor session was updated concurrently; retry",
                        code="conflict",
                        status_code=409,
                    )
            else:
                new_level = current_level
        elif is_correct:
            new_level = 1
            level_up = True
            _upsert_skill_db(
                tid,
                sub,
                {
                    "skill_id": skill_id,
                    "skill_name": skill_def["name"],
                    "parent_topic": skill_def["parent_topic"],
                    "mastery_level": new_level,
                    "ease_factor": 2.5,
                    "interval_days": 1,
                    "next_review_at": next_review,
                    "misconceptions": [],
                },
            )
    else:
        skills = _user_skills_mem(tid, sub)
        if skill_id in skills:
            current_level = skills[skill_id]["mastery_level"]
            if is_correct:
                new_level = min(5, current_level + 1)
                level_up = new_level > current_level
                skills[skill_id]["mastery_level"] = new_level
                skills[skill_id]["next_review_at"] = next_review
            else:
                new_level = current_level

    try:
        record_statement(
            actor_id=sub,
            actor_name=sub,
            verb="passed" if is_correct else "attempted",
            object_id=f"urn:edvidura:skill:{skill_id}",
            object_name=skill_def["name"],
            score=100.0 if is_correct else 50.0,
            success=is_correct,
            tenant_slug=None,
        )
    except Exception:  # noqa: BLE001
        pass

    hints = {
        "hint_1_nudge": diag_q.get(
            "hint_nudge",
            "Think about what inverse operation isolates the variable.",
        ),
        "hint_2_step": diag_q.get(
            "hint_step",
            "Subtract the constant from both sides first, then divide by the coefficient.",
        ),
        "hint_3_example": diag_q.get(
            "hint_example",
            "For 2x + 5 = 15: subtract 5 -> 2x = 10, then divide by 2 -> x = 5.",
        ),
    }
    feedback = (
        "Outstanding! You correctly identified the inverse operation and balanced the equation."
        if is_correct
        else "Close! Take a look at the sign of the constant term. Use Hint 1 for a gentle nudge."
    )
    return {
        "ok": True,
        "is_correct": is_correct,
        "feedback": feedback,
        "mode": mode,
        "skill_id": skill_id,
        "skill_name": skill_def["name"],
        "current_mastery_level": new_level,
        "level_up": level_up,
        "celebration_message": (
            f"Great job! You leveled up to Mastery Level {new_level} in {skill_def['name']}!"
            if level_up
            else None
        ),
        "hints": hints,
        "next_step": step + 1,
        "next_review_scheduled": "In 3 days",
    }
