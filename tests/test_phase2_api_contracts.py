"""Phase 2 — Backend/API contracts for audit findings S1–S4 / B1–B3."""
from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules import nrps as nrps_mod
from app.modules import school as school_mod

SESSION_REGISTRY: dict[str, dict[str, Any]] = {}
TENANT = "11111111-1111-1111-1111-111111111111"
CLASS_A = "c1111111-1111-1111-1111-111111111111"


@pytest.fixture
def client():
    return TestClient(app)


def _headers(
    *,
    subject: str,
    is_instructor: bool = False,
    is_school_admin: bool = False,
    class_id: str | None = None,
    launch_id: str | None = None,
) -> dict[str, str]:
    tok = f"tok-p2-{subject}"
    SESSION_REGISTRY[tok] = {
        "tenant_id": TENANT,
        "subject": subject,
        "learner_name": subject,
        "is_instructor": is_instructor,
        "is_school_admin": is_school_admin,
        "class_id": class_id,
        "quiz_token": tok,
        "lti_context_id": "ctx-1",
        "launch_id": launch_id,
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
            {"student_code": "LOCAL1", "name": "Local Learner", "status": "active"}
        ],
    )
    monkeypatch.setattr(
        school_mod,
        "get_institution_settings",
        lambda tid: {"tenant_id": str(tid), "name": "Persisted", "passing_threshold": 70},
    )
    monkeypatch.setattr(
        school_mod,
        "upsert_institution_settings",
        lambda tid, **fields: {"tenant_id": str(tid), **fields},
    )


# —— S1: demo-launch gated / no long-lived token in URL ——


def test_s1_demo_launch_no_token_query(client: TestClient, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.delenv("DEMO_LAUNCH_ENABLED", raising=False)
    res = client.get(
        "/api/v1/auth/demo-launch",
        params={"persona": "learner"},
        follow_redirects=False,
    )
    assert res.status_code == 302
    loc = res.headers["location"]
    assert "code=" in loc
    assert "token=" not in loc


def test_s1_demo_launch_blocked_production_like(client: TestClient, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "staging")
    monkeypatch.delenv("DEMO_LAUNCH_ENABLED", raising=False)
    res = client.get(
        "/api/v1/auth/demo-launch",
        params={"persona": "learner"},
        follow_redirects=False,
    )
    assert res.status_code == 404


# —— S2 / B1 subject IDOR ——


def test_s2_practice_journey_subject_idor(client: TestClient, monkeypatch):
    from app.modules import practice_journey as pj_mod

    monkeypatch.setattr(pj_mod, "get_learner", lambda tid, sub: {"subject": sub})
    headers = _headers(subject="learner-6")
    denied = client.get(
        "/api/v1/app/practice-journey/learner",
        params={"subject": "other"},
        headers=headers,
    )
    assert denied.status_code == 403


# —— S3 / B1 instructor vs school-admin ——


def test_s3_instructor_cannot_manage_teachers(client: TestClient):
    headers = _headers(subject="teacher-3", is_instructor=True, class_id=CLASS_A)
    res = client.get("/api/v1/app/teachers", headers=headers)
    assert res.status_code == 403


def test_s3_school_admin_can_list_teachers(client: TestClient, monkeypatch):
    monkeypatch.setattr(school_mod, "list_teachers", lambda tid: [{"name": "T1"}])
    headers = _headers(subject="admin-5", is_school_admin=True)
    res = client.get("/api/v1/app/teachers", headers=headers)
    assert res.status_code == 200


# —— S4 / B2 NRPS ——


def test_s4_nrps_get_not_fake(client: TestClient):
    headers = _headers(subject="teacher-3", is_instructor=True, class_id=CLASS_A)
    res = client.get("/api/v1/app/roster/nrps", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["members"] == []
    assert data["synced"] is False


def test_s4_nrps_sync_requires_launch(client: TestClient):
    headers = _headers(subject="teacher-3", is_instructor=True, class_id=CLASS_A)
    res = client.post("/api/v1/app/roster/nrps/sync", headers=headers, json={})
    assert res.status_code == 501


# —— B3 institution persistence surface ——


def test_b3_institution_admin_write_only(client: TestClient):
    teacher = _headers(subject="teacher-3", is_instructor=True, class_id=CLASS_A)
    payload = {
        "name": "X",
        "location": "Y",
        "board": "Z",
        "default_language": "en-IN",
        "passing_threshold": 80,
    }
    assert client.put("/api/v1/app/institution", headers=teacher, json=payload).status_code == 403
    admin = _headers(subject="admin-5", is_school_admin=True)
    assert client.put("/api/v1/app/institution", headers=admin, json=payload).status_code == 200


# —— Stub quarantine: DCT ——


def test_dct_plans_create_not_implemented(client: TestClient, monkeypatch):
    from app.modules import adaptive as adaptive_mod

    monkeypatch.setattr(
        adaptive_mod,
        "dct_planner_pack",
        lambda tid: {"missing": [], "covered": [], "missing_count": 0, "covered_count": 0},
    )
    headers = _headers(subject="teacher-3", is_instructor=True, class_id=CLASS_A)
    listed = client.get("/api/v1/app/dct/plans", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["data"]["source"] == "skills_registry"

    created = client.post(
        "/api/v1/app/dct/plans",
        headers=headers,
        json={
            "title": "Reel",
            "takeaway": "Something useful for learners here",
        },
    )
    assert created.status_code == 501
    assert created.json()["error"]["code"] == "not_implemented"


# —— Moodle-as-roster-source ——


def test_students_prefer_nrps_when_cached(client: TestClient, monkeypatch):
    roster = {
        "members": [
            {
                "user_id": "6",
                "name": "Alice",
                "email": "a@x.test",
                "is_learner": True,
                "is_instructor": False,
            }
        ],
        "member_count": 1,
    }
    monkeypatch.setattr(nrps_mod, "get_roster", lambda tid, ctx: roster)
    monkeypatch.setattr(
        nrps_mod,
        "learners_from_roster",
        lambda r: [m for m in r["members"] if m.get("is_learner")],
    )
    headers = _headers(subject="teacher-3", is_instructor=True, class_id=CLASS_A)
    res = client.get("/api/v1/app/students", headers=headers)
    assert res.status_code == 200
    body = res.json()["data"]
    assert body["source"] == "nrps"
    assert body["students"][0]["student_code"] == "6"


def test_students_fallback_local_enrollments(client: TestClient):
    headers = _headers(subject="teacher-3", is_instructor=True, class_id=CLASS_A)
    res = client.get("/api/v1/app/students", headers=headers)
    assert res.status_code == 200
    body = res.json()["data"]
    assert body["source"] == "local_enrollments"
    assert body["students"][0]["student_code"] == "LOCAL1"


def test_app_api_domain_routers_mounted(client: TestClient, monkeypatch):
    """Smoke: split routers still expose health + school + practice-journey."""
    from app.modules import practice_journey as pj_mod

    monkeypatch.setattr(pj_mod, "list_tasks", lambda scenario="welding": [{"id": "t1"}])
    assert client.get("/api/v1/app/health").status_code == 200
    headers = _headers(subject="learner-6")
    res = client.get("/api/v1/app/practice-journey/tasks", headers=headers)
    assert res.status_code == 200
    assert res.json()["data"]["tasks"][0]["id"] == "t1"
    inst = client.get("/api/v1/app/institution", headers=headers)
    assert inst.status_code == 200
