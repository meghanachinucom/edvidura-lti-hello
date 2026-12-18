"""School admin, roster, institution, and teacher class App API routes.

Moodle / NRPS is the roster source of truth when a cached context exists;
local class_enrollments are a fallback labeled source=local_enrollments.
"""
from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.app_client.auth import LearnerSession
from app.api.app_client.authz import (
    is_instructor as _is_instructor,
    is_school_admin as _is_school_admin,
    is_staff as _is_staff,
    lti_context_id as _ctx,
    require_class_access as _require_class_access,
    require_school_admin as _require_school_admin,
    require_staff as _require_staff,
    session_class_id as _session_class_id,
)
from app.api.app_client.envelope import json_safe, ok
from app.api.app_client.errors import AppApiError
from app.api.app_client.routes import _attempt_card, _lesson_card

router = APIRouter(prefix="/api/v1/app", tags=["School"])


class TeacherClassCreateIn(BaseModel):
    class_code: str = Field(..., min_length=1, max_length=64)
    class_name: str = Field(..., min_length=1, max_length=255)
    subject: str = Field(default="", max_length=120)
    term: str = Field(default="", max_length=64)


@router.post("/classes")
def app_teacher_class_create(
    payload: TeacherClassCreateIn,
    session: LearnerSession,
) -> Any:
    # Creating classes is an institutional action.
    _require_school_admin(session)
    from app.modules import school

    row = school.create_class(
        session["tenant_id"],
        class_code=payload.class_code.strip(),
        class_name=payload.class_name.strip(),
        subject=payload.subject.strip(),
        term=payload.term.strip(),
    )
    return ok({"class": json_safe(row)}, status_code=201)


@router.get("/classes/{class_id}")
def app_teacher_class_detail(
    class_id: UUID,
    session: LearnerSession,
) -> Any:
    _require_class_access(session, class_id)
    from app.modules import school

    snap = school.class_workspace_snapshot(session["tenant_id"], class_id)
    if not snap:
        for c in school.list_classes_with_roster(session["tenant_id"]):
            if str(c.get("id")) == str(class_id):
                return ok({"class": json_safe(c)})
        raise AppApiError("Class not found", code="not_found", status_code=404)
    return ok({"class": json_safe(snap)})


@router.get("/teacher/dashboard")
def app_teacher_dashboard(session: LearnerSession) -> Any:
    _require_staff(session)
    from app.modules import school
    from app.modules import quiz as quiz_mod

    tid = session["tenant_id"]
    snap = school.school_snapshot(tid)
    classes = list(snap.get("classes") or [])
    lessons = snap.get("chapters") or []
    attempts = quiz_mod.list_attempts_for_tenant(tid, limit=20)

    # Instructors see their linked class only; school admins see the tenant.
    if _is_instructor(session) and not _is_school_admin(session):
        cid = _session_class_id(session)
        if cid:
            classes = [c for c in classes if str(c.get("id")) == cid]
            cw = school.class_workspace_snapshot(tid, cid)
            if cw:
                student_n = cw.get("student_count")
                if student_n is None:
                    student_n = len(cw.get("students") or [])
                snap = {
                    **snap,
                    "student_count": int(student_n or 0),
                    "class_count": 1,
                    "classes": classes,
                }

    return ok(
        json_safe(
            {
                "overview": {
                    "student_count": snap.get("student_count", 0),
                    "teacher_count": snap.get("teacher_count", 0),
                    "class_count": len(classes) if classes else snap.get("class_count", 0),
                    "lesson_count": snap.get("chapter_count", 0),
                    "binding_count": snap.get("binding_count", 0),
                },
                "course": snap.get("course"),
                "classes": classes,
                "lessons": [_lesson_card(l, set()) for l in lessons],
                "recent_attempts": [_attempt_card(a) for a in attempts],
            }
        )
    )


# --- Phase 9: School Administration & Institution Management ---


class TeacherCreateIn(BaseModel):
    teacher_code: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=120)
    email: str = Field(..., min_length=3, max_length=160)


@router.get("/school-admin/overview")
def app_school_admin_overview(session: LearnerSession) -> Any:
    _require_school_admin(session)
    from app.modules import school
    from app import db

    tid = session["tenant_id"]
    snap = school.school_snapshot(tid)
    tenant = db.get_tenant(tid) or {}

    classes = snap.get("classes") or []
    student_count = snap.get("student_count", 0)
    teacher_count = snap.get("teacher_count", 0)
    class_count = snap.get("class_count", 0)
    binding_count = snap.get("binding_count", 0)

    from app.modules import quiz as quiz_mod

    attempts = quiz_mod.list_attempts_for_tenant(tid, limit=100)

    figures = {
        "learnersLaunched": student_count,
        "quizAttempts": len(attempts),
        "moodleUsers": student_count + teacher_count,
        "moodleBindings": binding_count,
        "classesLinks": class_count,
    }

    inst_name = tenant.get("name") or "EdVidura Institute"
    inst_code = tenant.get("slug") or "INST-01"

    return ok(
        {
            "institution": {
                "id": str(tenant.get("id") or tid),
                "name": inst_name,
                "code": inst_code,
                "status": tenant.get("status", "active"),
                "segment": tenant.get("segment", "school"),
            },
            "snapshot": {
                "student_count": student_count,
                "teacher_count": teacher_count,
                "class_count": class_count,
                "chapter_count": snap.get("chapter_count", 0),
                "binding_count": binding_count,
                "admin_count": snap.get("admin_count", 1),
            },
            "figures": figures,
            "classes": json_safe(classes),
        }
    )


@router.get("/teachers")
def app_teachers_list(session: LearnerSession) -> Any:
    _require_school_admin(session)
    from app.modules import school

    tid = session["tenant_id"]
    teachers = school.list_teachers(tid)
    return ok({"teachers": json_safe(teachers)})


@router.post("/teachers")
def app_teacher_create(
    payload: TeacherCreateIn,
    session: LearnerSession,
) -> Any:
    _require_school_admin(session)
    from app.modules import school

    tid = session["tenant_id"]
    row = school.create_teacher(
        tid,
        teacher_code=payload.teacher_code.strip(),
        name=payload.name.strip(),
        email=payload.email.strip(),
    )
    return ok({"teacher": json_safe(row)}, status_code=201)


@router.get("/students")
def app_students_list(session: LearnerSession) -> Any:
    """List learners. Prefer Moodle NRPS cache; fall back to local enrollments."""
    _require_staff(session)
    from app.modules import nrps as nrps_mod
    from app.modules import school

    tid = session["tenant_id"]
    class_id = None
    if _is_instructor(session) and not _is_school_admin(session):
        class_id = _session_class_id(session)
        if not class_id:
            raise AppApiError(
                "Teacher session has no linked class",
                code="forbidden",
                status_code=403,
            )

    ctx = _ctx(session)
    roster = nrps_mod.get_roster(tid, ctx) if ctx else None
    if not roster and _is_school_admin(session):
        cached = nrps_mod.list_rosters(tid)
        roster = cached[0] if cached else None

    if roster:
        learners = nrps_mod.learners_from_roster(roster)
        students = [
            {
                "id": str(m.get("user_id") or ""),
                "student_code": str(m.get("user_id") or ""),
                "name": str(m.get("name") or m.get("user_id") or ""),
                "email": str(m.get("email") or "") or None,
                "status": str(m.get("status") or "active"),
                "source": "nrps",
            }
            for m in learners
            if isinstance(m, dict)
        ]
        return ok(
            {
                "students": json_safe(students),
                "source": "nrps",
                "member_count": len(students),
            }
        )

    students = school.list_school_students(tid, class_id=class_id)
    for row in students:
        row.setdefault("source", "local_enrollments")
    return ok(
        {
            "students": json_safe(students),
            "source": "local_enrollments",
            "member_count": len(students),
        }
    )


def _nrps_member_card(member: dict[str, Any]) -> dict[str, Any]:
    roles = member.get("roles") or []
    if isinstance(roles, str):
        roles = [roles]
    role_l = " ".join(str(r) for r in roles).lower()
    if "administrator" in role_l or member.get("is_admin"):
        role = "Administrator"
    elif "instructor" in role_l or member.get("is_instructor"):
        role = "Instructor"
    else:
        role = "Learner"
    name = (
        str(member.get("name") or member.get("given_name") or "").strip()
        or str(member.get("email") or member.get("user_id") or "Member")
    )
    return {
        "name": name,
        "role": role,
        "email": str(member.get("email") or "") or None,
        "status": "Active · Synced",
        "matched": True,
        "subject": str(member.get("user_id") or member.get("subject") or ""),
    }


@router.get("/roster/nrps")
def app_roster_nrps_get(session: LearnerSession) -> Any:
    """Return cached NRPS roster for this tenant/context (no fabricated members)."""
    _require_staff(session)
    from app.modules import nrps as nrps_mod

    tid = session["tenant_id"]
    ctx = _ctx(session)
    roster = nrps_mod.get_roster(tid, ctx) if ctx else None
    if not roster and _is_school_admin(session):
        all_rosters = nrps_mod.list_rosters(tid)
        roster = all_rosters[0] if all_rosters else None
    if not roster:
        return ok(
            {
                "synced": False,
                "member_count": 0,
                "source": None,
                "last_sync": None,
                "members": [],
                "message": "No NRPS roster cached yet. Launch from Moodle and sync.",
            }
        )
    raw_members = roster.get("members") or []
    members = [_nrps_member_card(m) for m in raw_members if isinstance(m, dict)]
    fetched = roster.get("fetched_at")
    return ok(
        {
            "synced": True,
            "member_count": int(roster.get("member_count") or len(members)),
            "source": str(roster.get("source") or "nrps"),
            "last_sync": fetched.isoformat() if hasattr(fetched, "isoformat") else fetched,
            "members": members,
        }
    )


@router.post("/roster/nrps/sync")
def app_roster_nrps_sync(session: LearnerSession) -> Any:
    """Pull Moodle NRPS into the tenant cache. Requires an active LTI launch."""
    _require_staff(session)
    from app.modules import nrps as nrps_mod
    from app.quiz_routes import restore_launch_from_id

    launch_id = str(session.get("launch_id") or "").strip()
    if not launch_id:
        raise AppApiError(
            "NRPS sync requires an active Moodle LTI launch. "
            "Open EdVidura from Moodle, then sync again.",
            code="nrps_launch_required",
            status_code=501,
        )
    try:
        message_launch = restore_launch_from_id(launch_id)
        result = nrps_mod.sync_roster_from_session(
            session, message_launch=message_launch
        )
    except ValueError as exc:
        raise AppApiError(str(exc), code="nrps_unavailable", status_code=501) from exc
    except Exception as exc:  # noqa: BLE001
        raise AppApiError(
            f"NRPS sync failed: {exc}",
            code="nrps_failed",
            status_code=502,
        ) from exc

    raw_members = result.get("members") or []
    members = [_nrps_member_card(m) for m in raw_members if isinstance(m, dict)]
    fetched = result.get("fetched_at")
    return ok(
        {
            "ok": True,
            "synced": True,
            "member_count": int(result.get("member_count") or len(members)),
            "message": "LMS roster synchronized via NRPS.",
            "synced_at": fetched.isoformat() if hasattr(fetched, "isoformat") else fetched,
            "members": members,
            "source": str(result.get("source") or "nrps"),
        }
    )


# —— Institution Profile Settings ——


class InstitutionUpdateIn(BaseModel):
    name: str = Field(..., min_length=1)
    location: str = "Riverside Campus, Sector 4"
    board: str = "CBSE / State Secondary Board"
    default_language: str = "en-IN"
    passing_threshold: int = 70
    accreditation_code: str = ""
    academic_year: str = ""


@router.get("/institution")
def app_institution_get(session: LearnerSession) -> Any:
    from app.modules import school

    return ok({"institution": json_safe(school.get_institution_settings(session["tenant_id"]))})


@router.put("/institution")
def app_institution_update(payload: InstitutionUpdateIn, session: LearnerSession) -> Any:
    _require_school_admin(session)
    from app.modules import school

    row = school.upsert_institution_settings(
        session["tenant_id"],
        name=payload.name.strip(),
        location=payload.location.strip(),
        board=payload.board.strip(),
        default_language=payload.default_language.strip(),
        passing_threshold=payload.passing_threshold,
        accreditation_code=payload.accreditation_code.strip(),
        academic_year=payload.academic_year.strip(),
    )
    return ok(
        {
            "ok": True,
            "institution": json_safe(row),
            "message": "Institution settings saved successfully",
        }
    )

