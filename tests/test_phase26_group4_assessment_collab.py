"""Phase 2.6 Group 4 — durable assessment / compliance / collab (REQUIRE_DB=1)."""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql://edvidura_app:edvidura_app@127.0.0.1:5433/edvidura",
)

from app import db  # noqa: E402
from app.main import app  # noqa: E402
from app.modules import enterprise_persist as persist  # noqa: E402
from app.modules.compliance import engine as compliance_mod  # noqa: E402
from app.modules.credits import broker as credits_mod  # noqa: E402
from app.modules.grader import service as grader_mod  # noqa: E402
from app.modules.peer_review import service as peer_mod  # noqa: E402
from app.modules.proctoring import service as proctor_mod  # noqa: E402
from app.modules.quiz import algorithmic as algo_mod  # noqa: E402
from app.modules.skills import benchmark as bench_mod  # noqa: E402
from app.modules.coach import quiz_minter as coach_mod  # noqa: E402
from app.modules.sync import crdt as sync_mod  # noqa: E402
from app.modules.tenancy import blueprint as bp_mod  # noqa: E402

TENANT_A = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
TENANT_B = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
SESSION_REGISTRY: dict[str, dict[str, Any]] = {}


def _db_required() -> bool:
    return os.getenv("CI", "").lower() in ("1", "true") or os.getenv(
        "REQUIRE_DB", ""
    ).lower() in ("1", "true", "yes")


def _db_reachable() -> bool:
    try:
        with db.connect() as conn:
            conn.execute("SELECT 1")
        return True
    except Exception:  # noqa: BLE001
        return False


def _headers(*, subject: str, tenant_id: str, is_instructor: bool = True) -> dict[str, str]:
    tok = f"tok-g4-{subject}-{tenant_id[:8]}-{uuid4().hex[:6]}"
    SESSION_REGISTRY[tok] = {
        "tenant_id": tenant_id,
        "subject": subject,
        "learner_name": subject,
        "is_instructor": is_instructor,
        "is_school_admin": False,
        "class_id": "c1111111-1111-1111-1111-111111111111",
        "quiz_token": tok,
        "lti_context_id": "ctx-g4",
    }
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module", autouse=True)
def _postgres_available():
    if not _db_reachable():
        if _db_required():
            pytest.fail("Postgres not reachable as edvidura_app — Group 4 cannot pass")
        pytest.skip("Postgres not reachable as edvidura_app")
    with db.connect() as conn:
        with conn.transaction():
            conn.execute(
                """
                INSERT INTO tenants (id, slug, name, status) VALUES
                  (%s::uuid, 'tenant-a', 'Tenant A', 'active'),
                  (%s::uuid, 'tenant-b', 'Tenant B', 'active'),
                  ('11111111-1111-1111-1111-111111111111'::uuid,
                   'demo-suite', 'Demo Suite', 'active')
                ON CONFLICT (id) DO NOTHING
                """,
                (TENANT_A, TENANT_B),
            )
        mig = conn.execute(
            """
            SELECT 1 FROM schema_migrations
            WHERE filename='migration_phase26_group4_assessment_collab.sql'
            """
        ).fetchone()
    if mig is None:
        if _db_required():
            pytest.fail("migration_phase26_group4_assessment_collab.sql not applied")
        pytest.skip("Group 4 migration not applied")
    yield


@pytest.fixture()
def client(monkeypatch):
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
    monkeypatch.setenv("ENVIRONMENT", "development")
    return TestClient(app)


def test_g4_rls_and_app_role():
    with db.connect() as conn:
        role = conn.execute(
            "SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname='edvidura_app'"
        ).fetchone()
        assert role["rolsuper"] is False
        assert role["rolbypassrls"] is False
        for table in (
            "proctoring_incidents",
            "peer_reviews",
            "academic_credit_ledger",
            "academic_credit_awards",
            "speedgrader_annotations",
            "compliance_requirements",
            "sync_change_log",
            "sync_tenant_state",
            "blueprint_links",
            "algorithmic_questions",
            "skill_benchmarks",
            "chat_minted_quizzes",
        ):
            row = conn.execute(
                """
                SELECT c.relrowsecurity, c.relforcerowsecurity
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relname = %s
                """,
                (table,),
            ).fetchone()
            assert row is not None, table
            assert row["relrowsecurity"] is True, table
            assert row["relforcerowsecurity"] is True, table


def test_proctoring_isolation_and_restart(client):
    ha = _headers(subject="alice", tenant_id=TENANT_A, is_instructor=False)
    hb = _headers(subject="bob", tenant_id=TENANT_A, is_instructor=False)
    sid = f"sess-{uuid4().hex[:8]}"
    assert (
        client.post(
            "/api/v1/proctoring/incident",
            headers=ha,
            json={"session_id": sid, "incident_type": "tab_switch", "user_id": "alice"},
        ).status_code
        == 200
    )
    # Cross-student timeline denied
    denied = client.get(f"/api/v1/proctoring/session/{sid}/timeline", headers=hb)
    assert denied.status_code == 403
    # Own timeline ok
    ok = client.get(f"/api/v1/proctoring/session/{sid}/timeline", headers=ha)
    assert ok.status_code == 200
    assert ok.json()["total_events"] >= 1
    # Cross-tenant
    other = _headers(subject="alice", tenant_id=TENANT_B, is_instructor=False)
    miss = client.get(f"/api/v1/proctoring/session/{sid}/timeline", headers=other)
    assert miss.status_code == 404
    # Restart persistence
    proctor_mod._INCIDENTS_STORE.clear()
    again = client.get(f"/api/v1/proctoring/session/{sid}/timeline", headers=ha)
    assert again.status_code == 200
    assert again.json()["total_events"] >= 1


def test_grader_publish_missing_and_cross_tenant(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    hb = _headers(subject="tb", tenant_id=TENANT_B)
    sid = f"sub-{uuid4().hex[:8]}"
    assert (
        client.post(
            "/api/v1/grader/annotations",
            headers=ha,
            json={
                "submission_id": sid,
                "rubric_scores": [{"criteria_id": "c1", "awarded_score": 10}],
                "tenant_id": TENANT_B,  # spoof ignored
            },
        ).status_code
        == 200
    )
    ga = client.get(f"/api/v1/grader/submissions/{sid}", headers=ha)
    assert ga.status_code == 200
    assert ga.json()["submission"]["tenant_id"] == TENANT_A
    assert client.get(f"/api/v1/grader/submissions/{sid}", headers=hb).status_code == 404
    miss = client.post(
        "/api/v1/grader/publish-grades",
        headers=ha,
        json={"submission_id": "does-not-exist"},
    )
    assert miss.status_code == 404
    grader_mod._SUBMISSIONS.clear()
    assert client.get(f"/api/v1/grader/submissions/{sid}", headers=ha).status_code == 200


def test_credits_idor_idempotency_concurrent(client):
    staff = _headers(subject="ta", tenant_id=TENANT_A)
    learner = _headers(subject="alice", tenant_id=TENANT_A, is_instructor=False)
    other = _headers(subject="bob", tenant_id=TENANT_A, is_instructor=False)
    award_key = f"ak-{uuid4().hex}"
    r1 = client.post(
        "/api/v1/credits/calculate",
        headers=staff,
        json={
            "student_id": "alice",
            "additional_hours": 30,
            "activity_name": "Lab",
            "award_key": award_key,
        },
    )
    assert r1.status_code == 200
    r2 = client.post(
        "/api/v1/credits/calculate",
        headers=staff,
        json={
            "student_id": "alice",
            "additional_hours": 30,
            "activity_name": "Lab",
            "award_key": award_key,
        },
    )
    assert r2.status_code == 200
    assert r2.json().get("idempotent_replay") is True
    assert r2.json()["new_total_credits"] == r1.json()["new_total_credits"]
    assert client.get("/api/v1/credits/ledger/alice", headers=learner).status_code == 200
    assert client.get("/api/v1/credits/ledger/alice", headers=other).status_code == 403
    credits_mod._LEDGER_STORE.clear()
    assert client.get("/api/v1/credits/ledger/alice", headers=learner).status_code == 200

    def _award(i: int):
        return client.post(
            "/api/v1/credits/calculate",
            headers=staff,
            json={
                "student_id": "alice",
                "additional_hours": 1,
                "activity_name": f"c{i}",
                "award_key": f"conc-{uuid4().hex}",
            },
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(_award, range(4)))
    assert all(r.status_code == 200 for r in results)


def test_peer_review_and_compliance_isolation(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    hb = _headers(subject="tb", tenant_id=TENANT_B)
    aid = f"assign-{uuid4().hex[:8]}"
    ra = client.post(
        "/api/v1/peer-review/assign",
        headers=ha,
        json={"assignment_id": aid, "student_ids": ["alice", "bob"], "reviews_per_student": 1},
    )
    assert ra.status_code == 200
    pair_id = ra.json()["pair_id"]
    # Learner grades own pair
    learner = _headers(subject="alice", tenant_id=TENANT_A, is_instructor=False)
    assert (
        client.post(
            "/api/v1/peer-review/submit-grade",
            headers=learner,
            json={
                "pair_id": pair_id,
                "reviewer_id": "alice",
                "rubric_scores": {"clarity": 8},
                "qualitative_feedback": "ok",
            },
        ).status_code
        == 200
    )
    # Cross-tenant assign same id is separate
    rb = client.post(
        "/api/v1/peer-review/assign",
        headers=hb,
        json={"assignment_id": aid, "student_ids": ["alice", "bob"], "reviews_per_student": 1},
    )
    assert rb.status_code == 200
    peer_mod._ASSIGNMENTS.clear()
    # Compliance: seed via durable path on demo then check isolation on A
    staff = _headers(subject="ta", tenant_id=TENANT_A)
    # Insert a record directly for tenant A
    persist.execute(
        TENANT_A,
        """
        INSERT INTO compliance_requirements (
            tenant_id, record_key, certificate_code, student_id, student_name,
            title, category, issued_at, expires_at, days_remaining, status,
            refresher_module_id
        ) VALUES (
            %s::uuid, %s, 'SAFE', 'alice', 'Alice', 'Safety', 'cat',
            NOW() - interval '100 days', NOW() + interval '10 days', 10,
            'expiring_soon', 'mod-1'
        )
        ON CONFLICT (tenant_id, record_key) DO NOTHING
        """,
        (TENANT_A, f"comp-{uuid4().hex[:8]}"),
        feature="compliance",
    )
    alice = _headers(subject="alice", tenant_id=TENANT_A, is_instructor=False)
    bob = _headers(subject="bob", tenant_id=TENANT_A, is_instructor=False)
    ea = client.get("/api/v1/compliance/expiring", headers=alice)
    eb = client.get("/api/v1/compliance/expiring", headers=bob)
    assert ea.status_code == 200 and eb.status_code == 200
    assert all(c["student_id"] == "alice" for c in ea.json()["certifications"])
    assert all(c["student_id"] == "bob" for c in eb.json()["certifications"])
    _ = staff


def test_sync_blueprint_algo_bench_coach(client):
    learner = _headers(subject="alice", tenant_id=TENANT_A, is_instructor=False)
    other = _headers(subject="bob", tenant_id=TENANT_A, is_instructor=False)
    staff = _headers(subject="ta", tenant_id=TENANT_A)
    staff_b = _headers(subject="tb", tenant_id=TENANT_B)

    # Sync push/pull tenant scoped
    push = client.post(
        "/api/v1/sync/push",
        headers=learner,
        json={
            "client_id": "c-alice",
            "changes": [
                {
                    "entity_type": "note",
                    "entity_key": "n1",
                    "client_version": 1,
                    "payload": {"text": "secret-a"},
                }
            ],
            "tenant_id": TENANT_B,
        },
    )
    assert push.status_code == 200
    pull_b = client.post(
        "/api/v1/sync/pull",
        headers=_headers(subject="alice", tenant_id=TENANT_B, is_instructor=False),
        json={"client_id": "c-other", "since_version": 0},
    )
    assert pull_b.status_code == 200
    assert not any(
        "secret-a" in str(d.get("payload")) for d in pull_b.json().get("deltas") or []
    )

    # Blueprint
    bp_id = f"bp-{uuid4().hex[:8]}"
    persist.execute(
        TENANT_A,
        """
        INSERT INTO blueprint_links (
            tenant_id, blueprint_id, master_course_id, associated_section_id, doc
        ) VALUES (%s::uuid, %s, 'M', 'S', %s::jsonb)
        """,
        (
            TENANT_A,
            bp_id,
            persist.dumps(
                {
                    "blueprint_id": bp_id,
                    "tenant_id": TENANT_A,
                    "title": "A",
                    "master_course_id": "M",
                    "syndicated_sections": [{"section_code": "S"}],
                    "locked_items": [],
                }
            ),
        ),
        feature="blueprints",
    )
    assert client.get(f"/api/v1/blueprints/{bp_id}/status", headers=staff).status_code == 200
    assert (
        client.get(f"/api/v1/blueprints/{bp_id}/status", headers=staff_b).status_code
        == 404
    )

    # Algorithmic ownership
    mint = client.post(
        "/api/v1/quiz/algorithmic/mint",
        headers=learner,
        json={"template_key": "linear-balance", "student_id": "alice"},
    )
    assert mint.status_code == 200
    vid = mint.json()["variant_id"]
    assert (
        client.post(
            "/api/v1/quiz/algorithmic/evaluate",
            headers=other,
            json={"variant_id": vid, "student_answer": 1.0},
        ).status_code
        == 403
    )
    algo_mod._MINTED_STORE.clear()
    assert (
        client.post(
            "/api/v1/quiz/algorithmic/evaluate",
            headers=learner,
            json={"variant_id": vid, "student_answer": 1.0},
        ).status_code
        == 200
    )

    # Benchmark IDOR
    assert (
        client.post(
            "/api/v1/skills/benchmark/start",
            headers=learner,
            json={"user_id": "alice", "skill_code": "solve-linear", "measured_score": 88},
        ).status_code
        == 200
    )
    assert (
        client.get("/api/v1/skills/benchmark/profile/alice", headers=other).status_code
        == 403
    )
    bench_mod._BENCHMARK_PROFILES.clear()
    assert (
        client.get("/api/v1/skills/benchmark/profile/alice", headers=learner).status_code
        == 200
    )

    # Coach quiz ownership + 404
    minted = client.post(
        "/api/v1/coach/mint-quiz",
        headers=learner,
        json={"user_id": "alice", "topic": "Balance"},
    )
    assert minted.status_code == 200
    qid = minted.json()["quiz_id"]
    answers = {q["id"]: 0 for q in minted.json()["questions"]}
    denied = client.post(
        "/api/v1/coach/submit-minted-quiz",
        headers=other,
        json={"quiz_id": qid, "user_id": "bob", "answers": answers},
    )
    assert denied.status_code == 404
    coach_mod._MINTED_QUIZZES.clear()
    ok = client.post(
        "/api/v1/coach/submit-minted-quiz",
        headers=learner,
        json={"quiz_id": qid, "user_id": "alice", "answers": answers},
    )
    assert ok.status_code == 200


def test_production_db_down_fail_closed(client, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("ADMIN_API_KEY", "a-very-long-random-admin-key-value")
    monkeypatch.setenv("SESSION_SECRET", "a-very-long-random-session-secret-value")
    monkeypatch.setattr(persist, "durable_available", lambda: False)
    before_g = dict(grader_mod._SUBMISSIONS)
    before_c = dict(credits_mod._LEDGER_STORE)
    before_p = dict(proctor_mod._INCIDENTS_STORE)
    staff = _headers(subject="ta", tenant_id=TENANT_A)
    learner = _headers(subject="alice", tenant_id=TENANT_A, is_instructor=False)
    assert (
        client.get("/api/v1/grader/submissions/x", headers=staff).status_code == 503
    )
    assert (
        client.get("/api/v1/credits/ledger/alice", headers=learner).status_code == 503
    )
    assert client.get("/api/v1/compliance/expiring", headers=learner).status_code == 503
    assert (
        client.post(
            "/api/v1/proctoring/incident",
            headers=learner,
            json={"session_id": "s", "incident_type": "tab_switch"},
        ).status_code
        == 503
    )
    assert grader_mod._SUBMISSIONS == before_g
    assert credits_mod._LEDGER_STORE == before_c
    assert proctor_mod._INCIDENTS_STORE == before_p


def test_failed_write_no_success_grader(client, monkeypatch):
    staff = _headers(subject="ta", tenant_id=TENANT_A)
    before = dict(grader_mod._SUBMISSIONS)

    def _boom(*a, **k):
        raise persist.map_db_error(
            OSError("forced"), feature="grader"
        )

    monkeypatch.setattr(persist, "execute", _boom)
    # Force durable path
    monkeypatch.setattr(persist, "use_durable", lambda feature="": True)
    res = client.post(
        "/api/v1/grader/annotations",
        headers=staff,
        json={
            "submission_id": f"sub-fail-{uuid4().hex[:6]}",
            "rubric_scores": [{"criteria_id": "c1", "awarded_score": 1}],
        },
    )
    assert res.status_code == 503
    assert grader_mod._SUBMISSIONS == before
