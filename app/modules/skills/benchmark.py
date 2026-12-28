"""BF-07: Skill Benchmarks & Proficiency Profiler Service & Router.

Authz
-----
- ``POST /start`` / ``GET /profile/{user_id}`` — staff any in tenant;
  learner self only. Profiles nested by tenant.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.enterprise_auth import (
    AuthenticatedSession,
    DEMO_SUITE_TENANT,
    demo_seeds_enabled,
    require_ephemeral_bf,
    require_self_or_staff,
    session_tenant_id,
)
from app.modules import enterprise_persist as persist

router = APIRouter(
    prefix="/api/v1/skills/benchmark", tags=["Skill Benchmarks & Profiler"]
)

# tenant_id -> user_id -> profile — ephemeral only
_BENCHMARK_PROFILES: Dict[str, Dict[str, Dict[str, Any]]] = {}
_seeds_loaded = False


def _demo_profile() -> Dict[str, Any]:
    return {
        "user_id": "6",
        "tenant_id": DEMO_SUITE_TENANT,
        "overall_tier": "Proficient",
        "composite_percentile": 92,
        "total_assessments_taken": 14,
        "last_assessed_at": datetime.now(timezone.utc).isoformat(),
        "skills": [
            {
                "skill_code": "solve-linear",
                "name": "Solving Linear Equations",
                "score": 88.5,
                "percentile": 92,
                "tier": "Proficient",
            },
            {
                "skill_code": "variables",
                "name": "Variables & Coefficients",
                "score": 95.0,
                "percentile": 98,
                "tier": "Advanced",
            },
            {
                "skill_code": "cartesian-coordinates",
                "name": "Cartesian Planes & Slope",
                "score": 78.0,
                "percentile": 82,
                "tier": "Proficient",
            },
            {
                "skill_code": "word-problems",
                "name": "Real-World Mathematical Modeling",
                "score": 64.0,
                "percentile": 68,
                "tier": "Novice",
            },
        ],
    }


def _ensure_seeds() -> None:
    global _seeds_loaded
    if _seeds_loaded:
        return
    _seeds_loaded = True
    if not demo_seeds_enabled():
        return
    _BENCHMARK_PROFILES[DEMO_SUITE_TENANT] = {"6": _demo_profile()}


def _ensure_durable_demo(tenant: str) -> None:
    if not demo_seeds_enabled() or tenant != DEMO_SUITE_TENANT:
        return
    profile = _demo_profile()
    for skill in profile["skills"]:
        persist.execute(
            tenant,
            """
            INSERT INTO skill_benchmarks (
                tenant_id, user_id, skill_code, measured_score,
                benchmark_percentile, proficiency_tier, doc
            ) VALUES (
                %s::uuid, %s, %s, %s, %s, %s, %s::jsonb
            )
            ON CONFLICT (tenant_id, user_id, skill_code) DO NOTHING
            """,
            (
                tenant,
                "6",
                skill["skill_code"],
                skill["score"],
                skill["percentile"],
                skill["tier"],
                persist.dumps(
                    {
                        "name": skill["name"],
                        "total_assessments_taken": profile["total_assessments_taken"],
                        "overall_tier": profile["overall_tier"],
                        "composite_percentile": profile["composite_percentile"],
                    }
                ),
            ),
            feature="skills benchmark",
        )


def _profile_from_rows(
    tenant: str, user_id: str, rows: List[Dict[str, Any]]
) -> Dict[str, Any]:
    skills = []
    total_assessments = 0
    overall_tier = "Proficient"
    composite = 80
    last_at = datetime.now(timezone.utc).isoformat()
    for r in rows:
        doc = persist.as_json(r.get("doc")) or {}
        skills.append(
            {
                "skill_code": r["skill_code"],
                "name": doc.get("name")
                or str(r["skill_code"]).replace("-", " ").title(),
                "score": float(r["measured_score"]),
                "percentile": int(r["benchmark_percentile"]),
                "tier": r["proficiency_tier"],
            }
        )
        total_assessments = max(
            total_assessments, int(doc.get("total_assessments_taken") or 0)
        )
        overall_tier = doc.get("overall_tier") or overall_tier
        composite = int(doc.get("composite_percentile") or composite)
        if hasattr(r.get("recorded_at"), "isoformat"):
            last_at = r["recorded_at"].isoformat()
    if skills and total_assessments < len(skills):
        total_assessments = len(skills)
    if skills:
        avg_score = sum(s["score"] for s in skills) / len(skills)
        overall_tier = (
            "Advanced"
            if avg_score >= 90
            else "Proficient"
            if avg_score >= 70
            else "Novice"
        )
        composite = int(sum(s["percentile"] for s in skills) / len(skills))
    return {
        "user_id": user_id,
        "tenant_id": tenant,
        "overall_tier": overall_tier,
        "composite_percentile": composite,
        "total_assessments_taken": total_assessments,
        "last_assessed_at": last_at,
        "skills": skills,
    }


def _tenant_profiles_mem(tenant: str) -> Dict[str, Dict[str, Any]]:
    _ensure_seeds()
    return _BENCHMARK_PROFILES.setdefault(tenant, {})


class BenchmarkStartRequest(BaseModel):
    user_id: str = "6"
    skill_code: str = "solve-linear"
    measured_score: float = 85.0
    tenant_id: Optional[str] = None  # ignored


@router.post("/start")
def record_benchmark_score(
    payload: BenchmarkStartRequest, session: AuthenticatedSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    user_id = require_self_or_staff(session, payload.user_id)
    score = payload.measured_score
    if score >= 90.0:
        tier = "Advanced"
        pct = 95
    elif score >= 70.0:
        tier = "Proficient"
        pct = 80
    else:
        tier = "Novice"
        pct = 50

    if persist.use_durable(feature="skills benchmark"):

        def _tx(conn: Any) -> Dict[str, Any]:
            rows = conn.execute(
                """
                SELECT skill_code, measured_score, benchmark_percentile,
                       proficiency_tier, doc, recorded_at
                FROM skill_benchmarks
                WHERE user_id = %s
                FOR UPDATE
                """,
                (user_id,),
            ).fetchall()
            profile = _profile_from_rows(tenant, user_id, [dict(r) for r in rows])
            existing = next(
                (s for s in profile["skills"] if s["skill_code"] == payload.skill_code),
                None,
            )
            if existing:
                existing["score"] = score
                existing["tier"] = tier
                existing["percentile"] = pct
            else:
                profile["skills"].append(
                    {
                        "skill_code": payload.skill_code,
                        "name": payload.skill_code.replace("-", " ").title(),
                        "score": score,
                        "percentile": pct,
                        "tier": tier,
                    }
                )
            profile["total_assessments_taken"] += 1
            profile["last_assessed_at"] = datetime.now(timezone.utc).isoformat()
            avg_score = sum(s["score"] for s in profile["skills"]) / len(
                profile["skills"]
            )
            profile["overall_tier"] = (
                "Advanced"
                if avg_score >= 90
                else "Proficient"
                if avg_score >= 70
                else "Novice"
            )
            profile["composite_percentile"] = int(
                sum(s["percentile"] for s in profile["skills"])
                / len(profile["skills"])
            )
            doc = persist.dumps(
                {
                    "name": payload.skill_code.replace("-", " ").title(),
                    "total_assessments_taken": profile["total_assessments_taken"],
                    "overall_tier": profile["overall_tier"],
                    "composite_percentile": profile["composite_percentile"],
                }
            )
            conn.execute(
                """
                INSERT INTO skill_benchmarks (
                    tenant_id, user_id, skill_code, measured_score,
                    benchmark_percentile, proficiency_tier, recorded_at, doc
                ) VALUES (
                    %s::uuid, %s, %s, %s, %s, %s, NOW(), %s::jsonb
                )
                ON CONFLICT (tenant_id, user_id, skill_code) DO UPDATE SET
                    measured_score = EXCLUDED.measured_score,
                    benchmark_percentile = EXCLUDED.benchmark_percentile,
                    proficiency_tier = EXCLUDED.proficiency_tier,
                    recorded_at = NOW(),
                    doc = EXCLUDED.doc
                """,
                (tenant, user_id, payload.skill_code, score, pct, tier, doc),
            )
            # Refresh aggregate metadata on sibling skill rows
            for skill in profile["skills"]:
                if skill["skill_code"] == payload.skill_code:
                    continue
                conn.execute(
                    """
                    UPDATE skill_benchmarks
                    SET doc = jsonb_set(
                        jsonb_set(
                            jsonb_set(
                                COALESCE(doc, '{}'::jsonb),
                                '{total_assessments_taken}',
                                to_jsonb(%s::int)
                            ),
                            '{overall_tier}',
                            to_jsonb(%s::text)
                        ),
                        '{composite_percentile}',
                        to_jsonb(%s::int)
                    )
                    WHERE user_id = %s AND skill_code = %s
                    """,
                    (
                        profile["total_assessments_taken"],
                        profile["overall_tier"],
                        profile["composite_percentile"],
                        user_id,
                        skill["skill_code"],
                    ),
                )
            return {
                "skill_code": payload.skill_code,
                "score": score,
                "tier": tier,
                "percentile": pct,
            }

        recorded = persist.run_in_tenant_tx(
            tenant, _tx, feature="skills benchmark"
        )
        return {"ok": True, "assessment_recorded": recorded}

    require_ephemeral_bf("skills benchmark")
    profiles = _tenant_profiles_mem(tenant)
    profile = profiles.setdefault(
        user_id,
        {
            "user_id": user_id,
            "tenant_id": tenant,
            "overall_tier": "Proficient",
            "composite_percentile": 85,
            "total_assessments_taken": 0,
            "last_assessed_at": datetime.now(timezone.utc).isoformat(),
            "skills": [],
        },
    )
    existing = next(
        (s for s in profile["skills"] if s["skill_code"] == payload.skill_code),
        None,
    )
    if existing:
        existing["score"] = score
        existing["tier"] = tier
        existing["percentile"] = pct
    else:
        profile["skills"].append(
            {
                "skill_code": payload.skill_code,
                "name": payload.skill_code.replace("-", " ").title(),
                "score": score,
                "percentile": pct,
                "tier": tier,
            }
        )
    profile["total_assessments_taken"] += 1
    profile["last_assessed_at"] = datetime.now(timezone.utc).isoformat()
    avg_score = sum(s["score"] for s in profile["skills"]) / len(profile["skills"])
    profile["overall_tier"] = (
        "Advanced" if avg_score >= 90 else "Proficient" if avg_score >= 70 else "Novice"
    )
    profile["composite_percentile"] = int(
        sum(s["percentile"] for s in profile["skills"]) / len(profile["skills"])
    )
    return {
        "ok": True,
        "assessment_recorded": {
            "skill_code": payload.skill_code,
            "score": score,
            "tier": tier,
            "percentile": pct,
        },
    }


@router.get("/profile/{user_id}")
def get_user_benchmark_profile(
    user_id: str, session: AuthenticatedSession
) -> Dict[str, Any]:
    tenant = session_tenant_id(session)
    effective = require_self_or_staff(session, user_id)

    if persist.use_durable(feature="skills benchmark"):
        _ensure_durable_demo(tenant)
        rows = persist.fetchall(
            tenant,
            """
            SELECT skill_code, measured_score, benchmark_percentile,
                   proficiency_tier, doc, recorded_at
            FROM skill_benchmarks
            WHERE user_id = %s
            ORDER BY skill_code
            """,
            (effective,),
            feature="skills benchmark",
        )
        profile = _profile_from_rows(tenant, effective, rows)
        return {"ok": True, "profile": profile}

    require_ephemeral_bf("skills benchmark")
    profiles = _tenant_profiles_mem(tenant)
    profile = profiles.get(effective)
    if not profile:
        profile = {
            "user_id": effective,
            "tenant_id": tenant,
            "overall_tier": "Proficient",
            "composite_percentile": 80,
            "total_assessments_taken": 0,
            "last_assessed_at": datetime.now(timezone.utc).isoformat(),
            "skills": [],
        }
    return {"ok": True, "profile": profile}
