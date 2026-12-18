"""Phase 11 — Lego/BF authorization + tenant isolation regression tests.

Uses real require_learner / StaffSession dependencies (mocked session resolver
only). Does **not** use AuthedClient happy-path injection for negatives.
"""
from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app

SESSION_REGISTRY: dict[str, dict[str, Any]] = {}
TENANT_A = "11111111-1111-1111-1111-111111111111"
TENANT_B = "22222222-2222-2222-2222-222222222222"


@pytest.fixture
def client():
    return TestClient(app)


def _headers(
    *,
    subject: str,
    tenant_id: str = TENANT_A,
    is_instructor: bool = False,
    is_school_admin: bool = False,
) -> dict[str, str]:
    tok = f"tok-p11-{subject}-{tenant_id[:8]}"
    SESSION_REGISTRY[tok] = {
        "tenant_id": tenant_id,
        "subject": subject,
        "learner_name": subject,
        "is_instructor": is_instructor,
        "is_school_admin": is_school_admin,
        "class_id": "c1111111-1111-1111-1111-111111111111",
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
    monkeypatch.setattr(
        app_auth, "load_quiz_context", lambda tok: SESSION_REGISTRY.get(tok)
    )
    monkeypatch.setattr(quiz_routes, "resolve_quiz_session", _resolve)
    monkeypatch.setattr(
        quiz_routes, "load_quiz_context", lambda tok: SESSION_REGISTRY.get(tok)
    )
    monkeypatch.setenv(
        "CREDENTIAL_SIGNING_SECRET", "unit-test-credential-signing-secret"
    )
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("SESSION_SECRET", "ci-session-secret-not-for-prod-32chars")


# --- Sensitive staff-only endpoints: anon / learner / staff ---

_STAFF_ONLY = [
    ("GET", "/api/v1/agents/status", None),
    (
        "POST",
        "/api/v1/agents/rules",
        {
            "rule_name": "x",
            "metric": "quiz_score",
            "operator": "<",
            "threshold": 50,
        },
    ),
    (
        "POST",
        "/api/v1/agents/evaluate",
        {"user_id": "6", "metrics": {"quiz_score": 40.0}},
    ),
    ("GET", "/api/v1/grader/submissions/sub-alice-slice-a", None),
    (
        "POST",
        "/api/v1/grader/publish-grades",
        {"submission_id": "sub-alice-slice-a"},
    ),
    (
        "POST",
        "/api/v1/credits/calculate",
        {"student_id": "6", "additional_hours": 30.0},
    ),
    (
        "POST",
        "/api/v1/peer-review/assign",
        {"assignment_id": "assign-slice-a", "student_ids": ["6", "7"]},
    ),
    (
        "POST",
        "/api/v1/workforce/transfer-log",
        {
            "student_id": "p-1",
            "simulation_id": "sim",
            "physical_task_id": "phys",
            "sim_score": 90.0,
            "real_score": 80.0,
        },
    ),
    ("GET", "/api/v1/blueprints/bp-rhs-alg8/status", None),
    (
        "POST",
        "/api/v1/adaptive/mastery-path",
        {
            "course_id": "c",
            "module_id": "m-new",
            "support_branch": {},
            "core_branch": {},
            "enrichment_branch": {},
        },
    ),
]


@pytest.mark.parametrize("method,path,body", _STAFF_ONLY)
def test_sensitive_anon_denied(client: TestClient, method: str, path: str, body):
    if method == "GET":
        res = client.get(path)
    else:
        res = client.post(path, json=body or {})
    assert res.status_code == 401, res.text


@pytest.mark.parametrize("method,path,body", _STAFF_ONLY)
def test_sensitive_learner_forbidden(
    client: TestClient, method: str, path: str, body
):
    h = _headers(subject="learner-1", is_instructor=False)
    if method == "GET":
        res = client.get(path, headers=h)
    else:
        res = client.post(path, headers=h, json=body or {})
    assert res.status_code == 403, res.text


@pytest.mark.parametrize("method,path,body", _STAFF_ONLY)
def test_sensitive_staff_allowed(client: TestClient, method: str, path: str, body):
    h = _headers(subject="teacher-1", is_instructor=True)
    if method == "GET":
        res = client.get(path, headers=h)
    else:
        res = client.post(path, headers=h, json=body or {})
    assert res.status_code == 200, res.text


# --- Transfer tenant isolation ---


def test_transfer_ignores_client_tenant_and_isolates(client: TestClient):
    ha = _headers(subject="teacher-a", tenant_id=TENANT_A, is_instructor=True)
    hb = _headers(subject="teacher-b", tenant_id=TENANT_B, is_instructor=True)

    res = client.post(
        "/api/v1/workforce/transfer-log",
        headers=ha,
        json={
            "student_id": "p-rajesh",
            "simulation_id": "sim-x",
            "physical_task_id": "phys-x",
            "sim_score": 91.0,
            "real_score": 88.0,
            "tenant_id": TENANT_B,
        },
    )
    assert res.status_code == 200, res.text
    assert res.json()["transfer"]["tenant_id"] == TENANT_A

    rep_b = client.get(
        "/api/v1/workforce/transfer-report",
        headers=hb,
        params={"student_id": "p-rajesh"},
    )
    assert rep_b.status_code == 200
    assert all(r["tenant_id"] == TENANT_B for r in rep_b.json()["records"])
    assert not any(r["simulation_id"] == "sim-x" for r in rep_b.json()["records"])


def test_learner_transfer_report_own_only(client: TestClient):
    staff = _headers(subject="teacher-1", is_instructor=True)
    client.post(
        "/api/v1/workforce/transfer-log",
        headers=staff,
        json={
            "student_id": "learner-own",
            "simulation_id": "sim-own",
            "physical_task_id": "phys-own",
            "sim_score": 80.0,
            "real_score": 70.0,
        },
    )
    client.post(
        "/api/v1/workforce/transfer-log",
        headers=staff,
        json={
            "student_id": "other-student",
            "simulation_id": "sim-other",
            "physical_task_id": "phys-other",
            "sim_score": 80.0,
            "real_score": 70.0,
        },
    )

    learner = _headers(subject="learner-own", is_instructor=False)
    # Attempt to request another student's report — must still only see self.
    rep = client.get(
        "/api/v1/workforce/transfer-report",
        headers=learner,
        params={"student_id": "other-student"},
    )
    assert rep.status_code == 200
    assert rep.json()["student_id"] == "learner-own"
    assert all(r["student_id"] == "learner-own" for r in rep.json()["records"])
    assert not any(r["student_id"] == "other-student" for r in rep.json()["records"])


def test_learner_cannot_transfer_log(client: TestClient):
    h = _headers(subject="learner-1")
    res = client.post(
        "/api/v1/workforce/transfer-log",
        headers=h,
        json={
            "student_id": "learner-1",
            "simulation_id": "sim",
            "physical_task_id": "phys",
            "sim_score": 90.0,
            "real_score": 80.0,
        },
    )
    assert res.status_code == 403


# --- Agents / grader / credits tenant isolation ---


def test_agents_rules_tenant_isolated(client: TestClient):
    ha = _headers(subject="teacher-a", tenant_id=TENANT_A, is_instructor=True)
    hb = _headers(subject="teacher-b", tenant_id=TENANT_B, is_instructor=True)

    create = client.post(
        "/api/v1/agents/rules",
        headers=ha,
        json={
            "rule_name": "Tenant A only",
            "metric": "quiz_score",
            "operator": "<",
            "threshold": 10,
        },
    )
    assert create.status_code == 200
    rule_id = create.json()["created_rule"]["id"]

    status_b = client.get("/api/v1/agents/status", headers=hb)
    assert status_b.status_code == 200
    assert all(r["id"] != rule_id for r in status_b.json()["rules"])
    assert all(r["tenant_id"] == TENANT_B for r in status_b.json()["rules"])


def test_grader_submission_not_leaked_across_tenants(client: TestClient):
    hb = _headers(subject="teacher-b", tenant_id=TENANT_B, is_instructor=True)
    res = client.get(
        "/api/v1/grader/submissions/sub-alice-slice-a", headers=hb
    )
    assert res.status_code == 404


def test_credits_learner_self_only(client: TestClient):
    learner = _headers(subject="6", is_instructor=False)
    ok = client.get("/api/v1/credits/ledger/6", headers=learner)
    assert ok.status_code == 200
    denied = client.get("/api/v1/credits/ledger/someone-else", headers=learner)
    assert denied.status_code == 403


def test_credits_calculate_staff_only(client: TestClient):
    learner = _headers(subject="6")
    res = client.post(
        "/api/v1/credits/calculate",
        headers=learner,
        json={"student_id": "6", "additional_hours": 30},
    )
    assert res.status_code == 403


def test_adaptive_student_route_self_only(client: TestClient):
    learner = _headers(subject="6")
    ok = client.get("/api/v1/adaptive/student-route/6", headers=learner)
    assert ok.status_code == 200
    denied = client.get(
        "/api/v1/adaptive/student-route/student-2", headers=learner
    )
    assert denied.status_code == 403


def test_compliance_learner_sees_own_only(client: TestClient):
    learner = _headers(subject="6")
    res = client.get("/api/v1/compliance/expiring", headers=learner)
    assert res.status_code == 200
    assert all(c["student_id"] == "6" for c in res.json()["certifications"])


def test_proctoring_learner_cannot_view_foreign_timeline(client: TestClient):
    learner = _headers(subject="not-alice")
    res = client.get(
        "/api/v1/proctoring/session/sess-alice-slice-a/timeline",
        headers=learner,
    )
    assert res.status_code == 403


def test_apprenticeship_download_tenant_scoped(client: TestClient):
    ha = _headers(subject="teacher-a", tenant_id=TENANT_A, is_instructor=True)
    hb = _headers(subject="teacher-b", tenant_id=TENANT_B, is_instructor=True)
    filing = client.post(
        "/api/v1/workforce/apprenticeship/generate-filing",
        headers=ha,
        json={
            "apprentice_id": "p-1",
            "on_the_job_hours": 50,
            "classroom_hours": 10,
            "period_start": "2026-01-01",
            "period_end": "2026-06-30",
        },
    )
    assert filing.status_code == 200
    fid = filing.json()["filing"]["filing_id"]
    url = filing.json()["download_url"]

    ok = client.get(url, headers=ha)
    assert ok.status_code == 200
    assert ok.json()["filing"]["filing_id"] == fid

    cross = client.get(
        f"/api/v1/workforce/apprenticeship/download/{fid}", headers=hb
    )
    assert cross.status_code == 404

    anon = client.get(url)
    assert anon.status_code == 401


def test_all_routers_omits_lego_mount_surface():
    from app.api.router_registry import all_routers, _lego_feature_routers

    # Object identity — prefix overlap with Integration routers (e.g. /api/v1/events)
    # is expected and unrelated to this mount-safety check.
    all_ids = {id(r) for r in all_routers()}
    lego_ids = {id(r) for r in _lego_feature_routers()}
    assert all_ids.isdisjoint(lego_ids)
