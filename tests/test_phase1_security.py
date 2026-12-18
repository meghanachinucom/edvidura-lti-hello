"""Phase 1 — critical security & data integrity HTTP contracts."""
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
    tok = f"tok-p1-{subject}"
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

    monkeypatch.setattr(
        pj_mod,
        "get_learner",
        lambda tid, sub: {"subject": sub, "ready": True},
    )
    monkeypatch.setattr(
        pj_mod,
        "readiness_report",
        lambda tid, sub: {"subject": sub, "ready": True},
    )
    monkeypatch.setattr(
        pj_mod,
        "journey_for_subject",
        lambda tid, sub: [{"subject": sub}],
    )
    monkeypatch.setattr(
        pj_mod,
        "complete_prerequisites",
        lambda tid, sub, **k: {"subject": sub, "prereq": True},
    )
    monkeypatch.setattr(nrps_mod, "get_roster", lambda tid, ctx: None)
    monkeypatch.setattr(nrps_mod, "list_rosters", lambda tid: [])
    monkeypatch.setattr(
        school_mod,
        "list_school_students",
        lambda tid, class_id=None, **k: (
            [{"student_code": "A1", "name": "In Class", "class_id": class_id}]
            if class_id
            else [{"student_code": "ALL", "name": "Tenant Wide"}]
        ),
    )
    monkeypatch.setattr(
        school_mod,
        "get_institution_settings",
        lambda tid: {
            "tenant_id": str(tid),
            "name": "Persisted School",
            "location": "Campus",
            "board": "CBSE",
            "default_language": "en-IN",
            "passing_threshold": 70,
            "accreditation_code": "",
            "academic_year": "",
            "status": "active",
        },
    )
    monkeypatch.setattr(
        school_mod,
        "upsert_institution_settings",
        lambda tid, **fields: {"tenant_id": str(tid), **fields, "status": "active"},
    )


def test_practice_journey_subject_locked_to_session(client: TestClient):
    headers = _headers(subject="learner-6")
    res = client.get(
        "/api/v1/app/practice-journey/learner",
        params={"subject": "other-student"},
        headers=headers,
    )
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "forbidden"

    ok_res = client.get(
        "/api/v1/app/practice-journey/learner",
        headers=headers,
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["data"]["learner"]["subject"] == "learner-6"


def test_practice_journey_staff_may_read_other_subject(client: TestClient):
    headers = _headers(subject="teacher-3", is_instructor=True, class_id=CLASS_A)
    res = client.get(
        "/api/v1/app/practice-journey/learner",
        params={"subject": "learner-6"},
        headers=headers,
    )
    assert res.status_code == 200
    assert res.json()["data"]["learner"]["subject"] == "learner-6"


def test_instructor_rejected_from_school_admin_overview(client: TestClient):
    headers = _headers(subject="teacher-3", is_instructor=True, class_id=CLASS_A)
    res = client.get("/api/v1/app/school-admin/overview", headers=headers)
    assert res.status_code == 403


def test_students_class_scoped_for_instructor(client: TestClient):
    headers = _headers(subject="teacher-3", is_instructor=True, class_id=CLASS_A)
    res = client.get("/api/v1/app/students", headers=headers)
    assert res.status_code == 200
    students = res.json()["data"]["students"]
    assert len(students) == 1
    assert students[0]["student_code"] == "A1"

    admin = _headers(subject="admin-5", is_school_admin=True)
    a_res = client.get("/api/v1/app/students", headers=admin)
    assert a_res.status_code == 200
    assert a_res.json()["data"]["students"][0]["student_code"] == "ALL"


def test_class_detail_rejects_other_class_for_instructor(client: TestClient, monkeypatch):
    monkeypatch.setattr(
        school_mod,
        "class_workspace_snapshot",
        lambda tid, cid: {"id": str(cid), "class_code": "X"},
    )
    headers = _headers(subject="teacher-3", is_instructor=True, class_id=CLASS_A)
    bad = client.get(f"/api/v1/app/classes/{CLASS_B}", headers=headers)
    assert bad.status_code == 403
    good = client.get(f"/api/v1/app/classes/{CLASS_A}", headers=headers)
    assert good.status_code == 200


def test_nrps_get_returns_empty_not_fake_roster(client: TestClient):
    headers = _headers(subject="teacher-3", is_instructor=True, class_id=CLASS_A)
    res = client.get("/api/v1/app/roster/nrps", headers=headers)
    assert res.status_code == 200
    body = res.json()["data"]
    assert body["synced"] is False
    assert body["members"] == []
    assert body["member_count"] == 0


def test_nrps_sync_requires_launch(client: TestClient):
    headers = _headers(subject="teacher-3", is_instructor=True, class_id=CLASS_A)
    res = client.post("/api/v1/app/roster/nrps/sync", headers=headers, json={})
    assert res.status_code == 501
    assert res.json()["error"]["code"] == "nrps_launch_required"


def test_institution_write_admin_only(client: TestClient):
    teacher = _headers(subject="teacher-3", is_instructor=True, class_id=CLASS_A)
    payload = {
        "name": "New Name",
        "location": "X",
        "board": "Y",
        "default_language": "en-IN",
        "passing_threshold": 75,
    }
    denied = client.put("/api/v1/app/institution", headers=teacher, json=payload)
    assert denied.status_code == 403

    admin = _headers(subject="admin-5", is_school_admin=True)
    saved = client.put("/api/v1/app/institution", headers=admin, json=payload)
    assert saved.status_code == 200
    assert saved.json()["data"]["institution"]["name"] == "New Name"

    got = client.get("/api/v1/app/institution", headers=teacher)
    assert got.status_code == 200
    assert got.json()["data"]["institution"]["name"] == "Persisted School"
