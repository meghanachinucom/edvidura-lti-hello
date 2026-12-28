"""Phase 2.1 — composite store keys, demo-seed policy, ephemeral guards, ownership."""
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
) -> dict[str, str]:
    tok = f"tok-p21-{subject}-{tenant_id[:8]}"
    SESSION_REGISTRY[tok] = {
        "tenant_id": tenant_id,
        "subject": subject,
        "learner_name": subject,
        "is_instructor": is_instructor,
        "is_school_admin": False,
        "class_id": "c1111111-1111-1111-1111-111111111111",
        "quiz_token": tok,
        "lti_context_id": "ctx-1",
    }
    return {"Authorization": f"Bearer {tok}"}


def _reset_bf_stores() -> None:
    from app.modules.grader import service as grader
    from app.modules.adaptive import pathways as adaptive
    from app.modules.peer_review import service as peer
    from app.modules.agents import engine as agents
    from app.modules.credits import broker as credits
    from app.modules.proctoring import service as proctor
    from app.modules.compliance import engine as compliance
    from app.modules.tenancy import blueprint as blueprint
    from app.modules.skills import benchmark as bench
    from app.modules.workforce import transfer as transfer
    from app.modules.interactive_books import synthesizer as synth

    for mod, attrs in [
        (grader, ("_seeds_loaded", "_SUBMISSIONS")),
        (adaptive, ("_seeds_loaded", "_MEM_PATHS", "_STUDENT_SCORES")),
        (peer, ("_seeds_loaded", "_ASSIGNMENTS")),
        (agents, ("_seeds_loaded", "_RULES_STORE")),
        (credits, ("_seeds_loaded", "_LEDGER_STORE")),
        (proctor, ("_seeds_loaded", "_INCIDENTS_STORE")),
        (compliance, ("_seeds_loaded", "_COMPLIANCE_RECORDS")),
        (blueprint, ("_seeds_loaded", "_BLUEPRINT_REGISTRY")),
        (bench, ("_seeds_loaded", "_BENCHMARK_PROFILES")),
        (transfer, ("_seeds_loaded", "_IN_MEMORY_TRANSFERS")),
        (synth, ("_seeds_loaded", "_SUMMARIES_STORE")),
    ]:
        if hasattr(mod, "_seeds_loaded"):
            setattr(mod, "_seeds_loaded", False)
        store = getattr(mod, attrs[1])
        store.clear()


def _ensure_isolation_tenants() -> None:
    """Durable adaptive paths FK to tenants — seed both isolation UUIDs when DB is up."""
    from app.modules.enterprise_persist import durable_available

    if not durable_available():
        return
    from app import db

    with db.connect() as conn:
        with conn.transaction():
            conn.execute(
                """
                INSERT INTO tenants (id, slug, name, status) VALUES
                  (%s::uuid, 'p21-tenant-a', 'Phase21 Tenant A', 'active'),
                  (%s::uuid, 'p21-tenant-b', 'Phase21 Tenant B', 'active')
                ON CONFLICT (id) DO NOTHING
                """,
                (TENANT_A, TENANT_B),
            )


@pytest.fixture(autouse=True)
def _mocks(monkeypatch):
    SESSION_REGISTRY.clear()
    _reset_bf_stores()
    _ensure_isolation_tenants()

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
    monkeypatch.delenv("ENTERPRISE_EPHEMERAL_BF_ENABLED", raising=False)
    monkeypatch.delenv("ENTERPRISE_EPHEMERAL_BF_SINGLE_WORKER", raising=False)


def test_grader_same_submission_id_isolated(client: TestClient):
    ha = _headers(subject="ta", tenant_id=TENANT_A, is_instructor=True)
    hb = _headers(subject="tb", tenant_id=TENANT_B, is_instructor=True)
    body = {
        "submission_id": "sub-collide",
        "rubric_scores": [{"criteria_id": "c1", "awarded_score": 10}],
    }
    assert client.post("/api/v1/grader/annotations", headers=ha, json=body).status_code == 200
    body_b = {
        "submission_id": "sub-collide",
        "rubric_scores": [{"criteria_id": "c1", "awarded_score": 99}],
    }
    assert client.post("/api/v1/grader/annotations", headers=hb, json=body_b).status_code == 200

    ga = client.get("/api/v1/grader/submissions/sub-collide", headers=ha)
    gb = client.get("/api/v1/grader/submissions/sub-collide", headers=hb)
    assert ga.status_code == 200 and gb.status_code == 200
    assert ga.json()["submission"]["overall_grade"] == 10
    assert gb.json()["submission"]["overall_grade"] == 99
    assert ga.json()["submission"]["tenant_id"] == TENANT_A
    assert gb.json()["submission"]["tenant_id"] == TENANT_B


def test_adaptive_same_module_id_isolated_and_no_wrong_fallback(client: TestClient):
    ha = _headers(subject="ta", tenant_id=TENANT_A, is_instructor=True)
    hb = _headers(subject="tb", tenant_id=TENANT_B, is_instructor=True)
    path_body = {
        "course_id": "c",
        "module_id": "mod-collide",
        "support_branch": {"t": "A"},
        "core_branch": {"t": "A"},
        "enrichment_branch": {"t": "A"},
    }
    assert (
        client.post("/api/v1/adaptive/mastery-path", headers=ha, json=path_body).status_code
        == 200
    )
    path_body_b = {
        **path_body,
        "support_branch": {"t": "B-OVERWRITE"},
        "core_branch": {"t": "B"},
        "enrichment_branch": {"t": "B"},
    }
    assert (
        client.post(
            "/api/v1/adaptive/mastery-path", headers=hb, json=path_body_b
        ).status_code
        == 200
    )

    # Tenant A path intact
    from app.modules.adaptive import pathways as ap

    assert ap._path_for_tenant("mod-collide", TENANT_A)["support_branch"]["t"] == "A"
    assert ap._path_for_tenant("mod-collide", TENANT_B)["support_branch"]["t"] == "B-OVERWRITE"

    # Missing module does not fall back to another module
    miss = client.get(
        "/api/v1/adaptive/student-route/6",
        headers=ha,
        params={"module_id": "mod-does-not-exist", "score": 80},
    )
    assert miss.status_code == 404


def test_peer_review_same_assignment_id_isolated(client: TestClient):
    ha = _headers(subject="ta", tenant_id=TENANT_A, is_instructor=True)
    hb = _headers(subject="tb", tenant_id=TENANT_B, is_instructor=True)
    body = {
        "assignment_id": "assign-collide",
        "student_ids": ["6", "7"],
        "reviews_per_student": 1,
    }
    ra = client.post("/api/v1/peer-review/assign", headers=ha, json=body)
    rb = client.post("/api/v1/peer-review/assign", headers=hb, json=body)
    assert ra.status_code == 200 and rb.status_code == 200
    from app.modules.peer_review import service as peer

    a = peer._get_assignment(TENANT_A, "assign-collide")
    b = peer._get_assignment(TENANT_B, "assign-collide")
    assert a is not None and b is not None
    assert a["tenant_id"] == TENANT_A
    assert b["tenant_id"] == TENANT_B
    assert a is not b


def test_student_scores_not_shared_across_tenants(client: TestClient):
    # Seed scores only on DEMO/TENANT_A in development
    ha = _headers(subject="6", tenant_id=TENANT_A, is_instructor=False)
    hb = _headers(subject="6", tenant_id=TENANT_B, is_instructor=False)
    ok = client.get(
        "/api/v1/adaptive/student-route/6",
        headers=ha,
        params={"module_id": "mod-algebra-linear"},
    )
    assert ok.status_code == 200
    assert ok.json()["assessed_score"] == 88.0

    # Same student id on tenant B with no score and no path → 404 (not Alice's 88)
    bad = client.get(
        "/api/v1/adaptive/student-route/6",
        headers=hb,
        params={"module_id": "mod-algebra-linear"},
    )
    assert bad.status_code == 404


def test_demo_seeds_absent_in_production(client: TestClient, monkeypatch):
    """Production cannot use process-local BF APIs; seeds also stay unloaded."""
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("ADMIN_API_KEY", "a-very-long-random-admin-key-value")
    monkeypatch.setenv("SESSION_SECRET", "a-very-long-random-session-secret-value")
    monkeypatch.delenv("ENTERPRISE_EPHEMERAL_BF_ENABLED", raising=False)
    _reset_bf_stores()

    from app.modules.agents import engine as agents_mod
    from app.modules.grader import service as grader_mod
    from app.api.enterprise_auth import demo_seeds_enabled

    assert demo_seeds_enabled() is False
    agents_mod._ensure_seeds()
    grader_mod._ensure_seeds()
    assert agents_mod._RULES_STORE == []
    assert grader_mod._SUBMISSIONS == {}

    h = _headers(subject="teacher", tenant_id=TENANT_A, is_instructor=True)
    # Production never loads process-local seeds. Durable Postgres path may
    # return 200; without DB, agents stay fail-closed 503.
    from app.modules.enterprise_persist import durable_available

    agents = client.get("/api/v1/agents/status", headers=h)
    if durable_available():
        assert agents.status_code == 200
    else:
        assert agents.status_code == 503
        assert agents.json()["error"]["code"] == "feature_unavailable"


def test_demo_seeds_present_in_development(client: TestClient):
    h = _headers(subject="teacher", tenant_id=TENANT_A, is_instructor=True)
    from app.modules.enterprise_persist import durable_available

    agents = client.get("/api/v1/agents/status", headers=h)
    assert agents.status_code == 200
    # Memory demo seeds apply when DB is down; durable path may be empty until seeded.
    if not durable_available():
        assert agents.json()["total_rules"] >= 2
    grader = client.get("/api/v1/grader/submissions/sub-alice-slice-a", headers=h)
    if not durable_available():
        assert grader.status_code == 200


def test_ephemeral_bf_fails_closed_in_production(client: TestClient, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("ADMIN_API_KEY", "a-very-long-random-admin-key-value")
    monkeypatch.setenv("SESSION_SECRET", "a-very-long-random-session-secret-value")
    monkeypatch.delenv("ENTERPRISE_EPHEMERAL_BF_ENABLED", raising=False)
    monkeypatch.delenv("ENTERPRISE_EPHEMERAL_BF_SINGLE_WORKER", raising=False)
    _reset_bf_stores()

    h = _headers(subject="teacher", tenant_id=TENANT_A, is_instructor=True)
    from app.modules.enterprise_persist import durable_available

    # Grader/agents: durable when DB up; otherwise 503.
    grader = client.get(
        "/api/v1/grader/submissions/sub-alice-slice-a", headers=h
    )
    res = client.get("/api/v1/agents/status", headers=h)
    if durable_available():
        assert grader.status_code in (200, 404)
        assert res.status_code == 200
    else:
        assert grader.status_code == 503
        assert res.status_code == 503
        assert res.json()["error"]["code"] == "feature_unavailable"


def test_coach_mint_binds_user_id(client: TestClient):
    learner = _headers(subject="learner-own", is_instructor=False)
    denied = client.post(
        "/api/v1/coach/mint-quiz",
        headers=learner,
        json={"user_id": "someone-else", "topic": "Algebra"},
    )
    assert denied.status_code == 403

    ok = client.post(
        "/api/v1/coach/mint-quiz",
        headers=learner,
        json={"user_id": "learner-own", "topic": "Algebra"},
    )
    assert ok.status_code == 200


def test_manuals_compile_staff_only(client: TestClient):
    learner = _headers(subject="learner-1", is_instructor=False)
    staff = _headers(subject="teacher-1", is_instructor=True)
    denied = client.post(
        "/api/v1/app/manuals/m1/compile-beats",
        headers=learner,
        json={"title": "t", "raw_text": "x"},
    )
    assert denied.status_code == 403
    # Staff may call (service may still return content); must not be 401/403
    allowed = client.post(
        "/api/v1/app/manuals/m1/compile-beats",
        headers=staff,
        json={"title": "t", "raw_text": "hello chapter"},
    )
    assert allowed.status_code == 200
