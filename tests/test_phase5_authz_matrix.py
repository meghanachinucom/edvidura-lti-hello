"""Phase 5 — AuthZ / IDOR matrix for learner, instructor, school_admin."""
from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules import nrps as nrps_mod
from app.modules import practice_journey as pj_mod
from app.modules import school as school_mod

SESSION_REGISTRY: dict[str, dict[str, Any]] = {}
TENANT = "11111111-1111-1111-1111-111111111111"
CLASS_A = "c1111111-1111-1111-1111-111111111111"
CLASS_B = "c2222222-2222-2222-2222-222222222222"


@pytest.fixture
def client():
    return TestClient(app)


def _headers(
    *,
    subject: str,
    is_instructor: bool = False,
    is_school_admin: bool = False,
    class_id: str | None = None,
) -> dict[str, str]:
    tok = f"tok-p5-{subject}"
    SESSION_REGISTRY[tok] = {
        "tenant_id": TENANT,
        "subject": subject,
        "learner_name": subject,
        "is_instructor": is_instructor,
        "is_school_admin": is_school_admin,
        "class_id": class_id,
        "quiz_token": tok,
        "lti_context_id": "ctx-1",
    }
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(autouse=True)
def _mocks(monkeypatch):
    SESSION_REGISTRY.clear()
    from app.api.app_client import auth as app_auth
    from app import quiz_routes

    def _resolve(request=None, token=None):
        return SESSION_REGISTRY.get(token) if token else None

    monkeypatch.setattr(app_auth, "resolve_quiz_session", _resolve)
    monkeypatch.setattr(app_auth, "load_quiz_context", lambda tok: SESSION_REGISTRY.get(tok))
    monkeypatch.setattr(quiz_routes, "resolve_quiz_session", _resolve)
    monkeypatch.setattr(quiz_routes, "load_quiz_context", lambda tok: SESSION_REGISTRY.get(tok))

    monkeypatch.setattr(nrps_mod, "get_roster", lambda tid, ctx: None)
    monkeypatch.setattr(nrps_mod, "list_rosters", lambda tid: [])
    monkeypatch.setattr(nrps_mod, "learners_from_roster", lambda roster: [])
    monkeypatch.setattr(
        school_mod,
        "list_school_students",
        lambda tid, class_id=None, **k: [
            {"student_code": "S1", "name": "Student", "status": "active"}
        ],
    )
    monkeypatch.setattr(
        school_mod,
        "list_teachers",
        lambda tid: [{"teacher_code": "T1", "name": "Teacher", "email": "t@x.test"}],
    )
    monkeypatch.setattr(
        school_mod,
        "create_teacher",
        lambda tid, **k: {"teacher_code": k.get("teacher_code"), "name": k.get("name")},
    )
    monkeypatch.setattr(
        school_mod,
        "list_classes_with_roster",
        lambda tid: [
            {
                "id": CLASS_A,
                "class_code": "RHS-C08",
                "class_name": "Algebra",
                "teachers": [],
                "students": [],
            },
            {
                "id": CLASS_B,
                "class_code": "RHS-C09",
                "class_name": "Geometry",
                "teachers": [],
                "students": [],
            },
        ],
    )
    monkeypatch.setattr(
        school_mod,
        "class_workspace_snapshot",
        lambda tid, cid: (
            {
                "id": str(cid),
                "class_code": "RHS-C08",
                "students": [],
                "student_count": 0,
            }
            if str(cid) in {CLASS_A, CLASS_B}
            else None
        ),
    )
    monkeypatch.setattr(
        school_mod,
        "school_snapshot",
        lambda tid: {
            "student_count": 2,
            "teacher_count": 1,
            "class_count": 2,
            "chapter_count": 0,
            "binding_count": 0,
            "classes": [
                {"id": CLASS_A, "class_code": "RHS-C08"},
                {"id": CLASS_B, "class_code": "RHS-C09"},
            ],
            "chapters": [],
            "course": {"title": "Algebra I"},
        },
    )
    monkeypatch.setattr(
        school_mod,
        "get_institution_settings",
        lambda tid: {"tenant_id": str(tid), "name": "Riverside", "passing_threshold": 70},
    )
    monkeypatch.setattr(
        school_mod,
        "upsert_institution_settings",
        lambda tid, **fields: {"tenant_id": str(tid), **fields},
    )
    monkeypatch.setattr(pj_mod, "get_learner", lambda tid, sub: {"subject": sub})
    monkeypatch.setattr(
        pj_mod,
        "list_tasks",
        lambda scenario="welding": [{"id": "t1"}],
    )

    from app import db
    from app.modules import quiz as quiz_mod

    monkeypatch.setattr(
        db,
        "get_tenant",
        lambda tid: {
            "id": str(tid),
            "name": "Riverside High",
            "slug": "riverside",
            "status": "active",
            "segment": "school",
        },
    )
    monkeypatch.setattr(quiz_mod, "list_attempts_for_tenant", lambda tid, limit=20: [])


def _learner():
    return _headers(subject="learner-6")


def _instructor():
    return _headers(subject="teacher-3", is_instructor=True, class_id=CLASS_A)


def _admin():
    return _headers(subject="admin-5", is_school_admin=True)


# role, method, path, kwargs, expected_status
_MATRIX = [
    # School-admin-only surfaces
    ("learner", "GET", "/api/v1/app/teachers", {}, 403),
    ("instructor", "GET", "/api/v1/app/teachers", {}, 403),
    ("admin", "GET", "/api/v1/app/teachers", {}, 200),
    ("learner", "GET", "/api/v1/app/school-admin/overview", {}, 403),
    ("instructor", "GET", "/api/v1/app/school-admin/overview", {}, 403),
    ("admin", "GET", "/api/v1/app/school-admin/overview", {}, 200),
    # Staff roster
    ("learner", "GET", "/api/v1/app/students", {}, 403),
    ("instructor", "GET", "/api/v1/app/students", {}, 200),
    ("admin", "GET", "/api/v1/app/students", {}, 200),
    ("learner", "GET", "/api/v1/app/classes", {}, 403),
    ("instructor", "GET", "/api/v1/app/classes", {}, 200),
    ("admin", "GET", "/api/v1/app/classes", {}, 200),
    ("learner", "GET", "/api/v1/app/teacher/dashboard", {}, 403),
    ("instructor", "GET", "/api/v1/app/teacher/dashboard", {}, 200),
    ("admin", "GET", "/api/v1/app/teacher/dashboard", {}, 200),
    # Institution: read open to session; write admin-only
    ("learner", "GET", "/api/v1/app/institution", {}, 200),
    ("instructor", "GET", "/api/v1/app/institution", {}, 200),
    ("admin", "GET", "/api/v1/app/institution", {}, 200),
]


@pytest.mark.parametrize(
    "role,method,path,kwargs,expected",
    _MATRIX,
    ids=[f"{r}-{m}-{p.rsplit('/', 1)[-1]}-{e}" for r, m, p, _, e in _MATRIX],
)
def test_role_matrix(
    client: TestClient,
    role: str,
    method: str,
    path: str,
    kwargs: dict,
    expected: int,
):
    headers = {"learner": _learner, "instructor": _instructor, "admin": _admin}[role]()
    res = client.request(method, path, headers=headers, **kwargs)
    assert res.status_code == expected, res.text


def test_instructor_class_idor_blocked(client: TestClient):
    """Instructor linked to CLASS_A cannot open CLASS_B."""
    headers = _instructor()
    denied = client.get(f"/api/v1/app/classes/{CLASS_B}", headers=headers)
    assert denied.status_code == 403
    allowed = client.get(f"/api/v1/app/classes/{CLASS_A}", headers=headers)
    assert allowed.status_code == 200


def test_admin_can_open_any_class(client: TestClient):
    headers = _admin()
    assert client.get(f"/api/v1/app/classes/{CLASS_B}", headers=headers).status_code == 200


def test_learner_class_detail_forbidden(client: TestClient):
    headers = _learner()
    assert client.get(f"/api/v1/app/classes/{CLASS_A}", headers=headers).status_code == 403


def test_institution_write_admin_only(client: TestClient):
    payload = {
        "name": "Riverside",
        "location": "Campus",
        "board": "CBSE",
        "default_language": "en-IN",
        "passing_threshold": 75,
    }
    assert (
        client.put("/api/v1/app/institution", headers=_learner(), json=payload).status_code
        == 403
    )
    assert (
        client.put(
            "/api/v1/app/institution", headers=_instructor(), json=payload
        ).status_code
        == 403
    )
    assert (
        client.put("/api/v1/app/institution", headers=_admin(), json=payload).status_code
        == 200
    )


def test_practice_journey_subject_idor_by_role(client: TestClient):
    path = "/api/v1/app/practice-journey/learner"
    assert (
        client.get(path, params={"subject": "other"}, headers=_learner()).status_code
        == 403
    )
    # Staff may inspect another subject
    assert (
        client.get(path, params={"subject": "other"}, headers=_instructor()).status_code
        == 200
    )
    assert (
        client.get(path, params={"subject": "other"}, headers=_admin()).status_code
        == 200
    )


def test_instructor_classes_list_scoped_to_session(client: TestClient):
    res = client.get("/api/v1/app/classes", headers=_instructor())
    assert res.status_code == 200
    rows = res.json()["data"]
    assert len(rows) == 1
    assert rows[0]["id"] == CLASS_A


def test_admin_classes_list_tenant_wide(client: TestClient):
    res = client.get("/api/v1/app/classes", headers=_admin())
    assert res.status_code == 200
    assert len(res.json()["data"]) == 2


def test_unauthenticated_staff_routes_rejected(client: TestClient):
    for path in (
        "/api/v1/app/teachers",
        "/api/v1/app/students",
        "/api/v1/app/classes",
        "/api/v1/app/school-admin/overview",
    ):
        res = client.get(path)
        assert res.status_code in (401, 403), path
