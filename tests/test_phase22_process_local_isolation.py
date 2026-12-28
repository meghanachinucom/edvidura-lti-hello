"""Phase 2.2 — manuals/voice/tutor/graph isolation, IDOR, ephemeral gates."""
from __future__ import annotations

from typing import Any
from uuid import uuid4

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
    tok = f"tok-p22-{subject}-{tenant_id[:8]}"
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


def _reset_stores() -> None:
    from app.modules.interactive_books import service as manuals
    from app.modules.voice_studio import service as voice
    from app.modules.mastery_tutor import service as tutor
    from app.modules.learning_graph import service as graph
    from app.modules.quiz import algorithmic as algo

    for mod, attrs in [
        (manuals, ("_seeds_loaded", "_MEM_BEATS")),
        (voice, ("_seeds_loaded", "_MEM_PREFS")),
        (tutor, ("_seeds_loaded", "_MEM_MASTERY")),
        (graph, ("_seeds_loaded", "_MEM_EVIDENCE")),
    ]:
        if hasattr(mod, "_seeds_loaded"):
            setattr(mod, "_seeds_loaded", False)
        getattr(mod, attrs[1]).clear()
    algo._MINTED_STORE.clear()


def _ensure_isolation_tenants() -> None:
    """Durable Group 3 paths FK to tenants — seed both isolation UUIDs when DB is up."""
    from app.modules.enterprise_persist import durable_available

    if not durable_available():
        return
    from app import db

    with db.connect() as conn:
        with conn.transaction():
            conn.execute(
                """
                INSERT INTO tenants (id, slug, name, status) VALUES
                  (%s::uuid, 'p22-tenant-a', 'Phase22 Tenant A', 'active'),
                  (%s::uuid, 'p22-tenant-b', 'Phase22 Tenant B', 'active')
                ON CONFLICT (id) DO NOTHING
                """,
                (TENANT_A, TENANT_B),
            )


@pytest.fixture(autouse=True)
def _mocks(monkeypatch):
    SESSION_REGISTRY.clear()
    _reset_stores()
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
    monkeypatch.delenv("WEB_CONCURRENCY", raising=False)


def test_manuals_same_id_isolated_across_tenants(client: TestClient):
    ha = _headers(subject="ta", tenant_id=TENANT_A, is_instructor=True)
    hb = _headers(subject="tb", tenant_id=TENANT_B, is_instructor=True)
    body_a = {"title": "A", "raw_text": "Tenant A unique chapter content about balance."}
    body_b = {
        "title": "B",
        "raw_text": "Tenant B overwrite attempt with different narrative text.",
    }
    assert (
        client.post(
            "/api/v1/app/manuals/m-collide/compile-beats", headers=ha, json=body_a
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/app/manuals/m-collide/compile-beats", headers=hb, json=body_b
        ).status_code
        == 200
    )

    ga = client.get("/api/v1/app/manuals/m-collide/beats", headers=ha)
    gb = client.get("/api/v1/app/manuals/m-collide/beats", headers=hb)
    assert ga.status_code == 200 and gb.status_code == 200
    text_a = ga.json()["beats"][0]["narration_text"]
    text_b = gb.json()["beats"][0]["narration_text"]
    assert "Tenant A" in text_a
    assert "Tenant B" in text_b
    assert text_a != text_b


def test_manuals_unknown_id_never_leaks_other_content(client: TestClient):
    staff = _headers(subject="teacher", tenant_id=TENANT_A, is_instructor=True)
    client.post(
        "/api/v1/app/manuals/known-book/compile-beats",
        headers=staff,
        json={"title": "k", "raw_text": "Secret narration for known book only."},
    )
    miss = client.get("/api/v1/app/manuals/does-not-exist/beats", headers=staff)
    assert miss.status_code == 404
    body = miss.json()
    err = body.get("error") or body
    assert "Secret narration" not in str(body)
    assert err.get("code") == "not_found" or miss.status_code == 404


def test_manuals_ephemeral_fails_closed_in_production(client: TestClient, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("ADMIN_API_KEY", "a-very-long-random-admin-key-value")
    monkeypatch.setenv("SESSION_SECRET", "a-very-long-random-session-secret-value")
    monkeypatch.delenv("ENTERPRISE_EPHEMERAL_BF_ENABLED", raising=False)
    _reset_stores()

    from app.modules.enterprise_persist import durable_available

    staff = _headers(subject="teacher", tenant_id=TENANT_A, is_instructor=True)
    res = client.get("/api/v1/app/manuals/m1/beats", headers=staff)
    if durable_available():
        # Manuals are durable — missing resource is 404, not process-local 503.
        assert res.status_code in (200, 404)
    else:
        assert res.status_code == 503
        assert res.json()["error"]["code"] == "feature_unavailable"


def test_manuals_ephemeral_fails_closed_for_prod_and_staging_aliases(
    client: TestClient, monkeypatch
):
    monkeypatch.setenv("ADMIN_API_KEY", "a-very-long-random-admin-key-value")
    monkeypatch.setenv("SESSION_SECRET", "a-very-long-random-session-secret-value")
    monkeypatch.delenv("ENTERPRISE_EPHEMERAL_BF_ENABLED", raising=False)
    staff = _headers(subject="teacher", tenant_id=TENANT_A, is_instructor=True)

    from app.modules.enterprise_persist import durable_available

    for env in ("prod", "staging", "stage"):
        monkeypatch.setenv("ENVIRONMENT", env)
        _reset_stores()
        res = client.post(
            "/api/v1/app/manuals/m1/compile-beats",
            headers=staff,
            json={"title": "t", "raw_text": "hello"},
        )
        if durable_available():
            assert res.status_code == 200, env
        else:
            assert res.status_code == 503, env


def test_voice_learner_cannot_access_other_preferences(client: TestClient):
    a = _headers(subject="learner-a", is_instructor=False)
    b = _headers(subject="learner-b", is_instructor=False)
    put = client.put(
        "/api/v1/app/voice/preferences",
        headers=a,
        json={"preferred_language": "hi-IN", "subject": "learner-a"},
    )
    assert put.status_code == 200
    assert put.json()["preferences"]["preferred_language"] == "hi-IN"

    denied = client.get(
        "/api/v1/app/voice/preferences",
        headers=b,
        params={"subject": "learner-a"},
    )
    assert denied.status_code == 403

    spoof_put = client.put(
        "/api/v1/app/voice/preferences",
        headers=b,
        json={"preferred_language": "te-IN", "subject": "learner-a"},
    )
    assert spoof_put.status_code == 403


def test_voice_same_subject_isolated_across_tenants(client: TestClient):
    ha = _headers(subject="6", tenant_id=TENANT_A, is_instructor=False)
    hb = _headers(subject="6", tenant_id=TENANT_B, is_instructor=False)
    assert (
        client.put(
            "/api/v1/app/voice/preferences",
            headers=ha,
            json={"preferred_language": "hi-IN", "tts_speed": 0.8},
        ).status_code
        == 200
    )
    assert (
        client.put(
            "/api/v1/app/voice/preferences",
            headers=hb,
            json={"preferred_language": "te-IN", "tts_speed": 1.2},
        ).status_code
        == 200
    )
    ga = client.get("/api/v1/app/voice/preferences", headers=ha)
    gb = client.get("/api/v1/app/voice/preferences", headers=hb)
    assert ga.json()["preferences"]["preferred_language"] == "hi-IN"
    assert gb.json()["preferences"]["preferred_language"] == "te-IN"


def test_tutor_learner_cannot_access_other_state(client: TestClient):
    a = _headers(subject="learner-a", is_instructor=False)
    b = _headers(subject="learner-b", is_instructor=False)
    ok = client.get("/api/v1/app/tutor/skill-tree", headers=a)
    assert ok.status_code == 200
    denied = client.get(
        "/api/v1/app/tutor/skill-tree",
        headers=b,
        params={"subject": "learner-a"},
    )
    assert denied.status_code == 403
    denied_diag = client.post(
        "/api/v1/app/tutor/diagnostic",
        headers=b,
        json={"subject": "learner-a"},
    )
    assert denied_diag.status_code == 403


def test_tutor_same_subject_isolated_across_tenants(client: TestClient):
    ha = _headers(subject="6", tenant_id=TENANT_A, is_instructor=False)
    hb = _headers(subject="6", tenant_id=TENANT_B, is_instructor=False)
    # Seed mastery only on A via staff of A writing diagnostic for subject 6
    staff_a = _headers(subject="ta", tenant_id=TENANT_A, is_instructor=True)
    client.post(
        "/api/v1/app/tutor/diagnostic",
        headers=staff_a,
        json={
            "subject": "6",
            "answers": {"diag-var-1": 1, "diag-var-2": 0},
        },
    )
    ra = client.get("/api/v1/app/tutor/skill-tree", headers=ha)
    rb = client.get("/api/v1/app/tutor/skill-tree", headers=hb)
    assert ra.status_code == 200 and rb.status_code == 200
    # Tenant B learner 6 must not inherit A's calibrated levels.
    from app.modules.mastery_tutor import service as tutor
    from app.api.enterprise_auth import learner_store_key
    from app.modules.enterprise_persist import durable_available

    if durable_available():
        skills_a = tutor.get_learner_skills(TENANT_A, "6")
        skills_b = tutor.get_learner_skills(TENANT_B, "6")
        assert any(s["mastery_level"] > 0 for s in skills_a)
        assert not any(s["mastery_level"] > 0 for s in skills_b)
    else:
        assert learner_store_key(TENANT_A, "6") in tutor._MEM_MASTERY
        assert learner_store_key(TENANT_B, "6") not in tutor._MEM_MASTERY or not tutor._MEM_MASTERY.get(
            learner_store_key(TENANT_B, "6")
        )


def test_graph_learner_cannot_access_other_evidence(client: TestClient):
    a = _headers(subject="learner-a", is_instructor=False)
    b = _headers(subject="learner-b", is_instructor=False)
    assert client.get("/api/v1/app/learner/passport", headers=a).status_code == 200
    denied = client.get(
        "/api/v1/app/learner/passport",
        headers=b,
        params={"subject": "learner-a"},
    )
    assert denied.status_code == 403
    denied_plan = client.get(
        "/api/v1/app/ple/difference-plan",
        headers=b,
        params={"subject": "learner-a"},
    )
    assert denied_plan.status_code == 403


def test_graph_same_subject_isolated_across_tenants(client: TestClient):
    from app.modules.learning_graph import service as graph

    graph.record_learner_evidence(
        tenant_id=TENANT_A,
        subject="6",
        competency_uri="urn:edvidura:competency:variables",
        evidence_source="quiz",
        source_uri="urn:edvidura:quiz:a-only",
        score_pct=99,
        mastery_level=5,
    )
    ha = _headers(subject="6", tenant_id=TENANT_A, is_instructor=False)
    hb = _headers(subject="6", tenant_id=TENANT_B, is_instructor=False)
    ea = graph.get_learner_evidence(TENANT_A, "6")
    eb = graph.get_learner_evidence(TENANT_B, "6")
    assert any(e.get("score_pct") == 99 for e in ea)
    assert not any(e.get("score_pct") == 99 for e in eb)
    # Staff of B cannot see A's evidence via passport for subject 6
    staff_b = _headers(subject="tb", tenant_id=TENANT_B, is_instructor=True)
    pb = client.get(
        "/api/v1/app/learner/passport",
        headers=staff_b,
        params={"subject": "6"},
    )
    assert pb.status_code == 200
    assert pb.json()["tenant_id"] == TENANT_B


def test_algorithmic_mint_rejects_spoofed_student_id(client: TestClient):
    learner = _headers(subject="learner-own", is_instructor=False)
    denied = client.post(
        "/api/v1/quiz/algorithmic/mint",
        headers=learner,
        json={"template_key": "linear-balance", "student_id": "someone-else"},
    )
    assert denied.status_code == 403
    ok = client.post(
        "/api/v1/quiz/algorithmic/mint",
        headers=learner,
        json={"template_key": "linear-balance", "student_id": "learner-own"},
    )
    assert ok.status_code == 200


def test_service_layer_requires_tenant_for_manuals():
    from app.api.app_client.errors import AppApiError
    from app.modules.interactive_books import service as manuals

    with pytest.raises(AppApiError) as exc:
        manuals.get_book_beats(manual_id="x", tenant_id="")
    assert exc.value.status_code in (401, 503)

    with pytest.raises(AppApiError) as exc2:
        manuals.compile_beats_from_content(
            manual_id="x", tenant_id="", title="t", raw_text="hi"
        )
    assert exc2.value.status_code in (401, 503)


def test_production_opt_ins_cannot_enable_ephemeral(client: TestClient, monkeypatch):
    """Production/staging stay fail-closed even if legacy opt-in flags are set."""
    monkeypatch.setenv("ADMIN_API_KEY", "a-very-long-random-admin-key-value")
    monkeypatch.setenv("SESSION_SECRET", "a-very-long-random-session-secret-value")
    staff = _headers(subject="teacher", tenant_id=TENANT_A, is_instructor=True)

    cases = [
        ("production", None, None, None),
        ("production", "1", None, None),
        ("production", "1", "1", None),
        ("production", "1", "1", "1"),
        ("production", "1", "1", "2"),
        ("prod", "1", "1", "1"),
        ("staging", "1", "1", "1"),
        ("stage", None, None, None),
        ("prodution", "1", "1", "1"),  # unknown → production
    ]
    for env, e1, e2, workers in cases:
        monkeypatch.setenv("ENVIRONMENT", env)
        if e1 is None:
            monkeypatch.delenv("ENTERPRISE_EPHEMERAL_BF_ENABLED", raising=False)
        else:
            monkeypatch.setenv("ENTERPRISE_EPHEMERAL_BF_ENABLED", e1)
        if e2 is None:
            monkeypatch.delenv("ENTERPRISE_EPHEMERAL_BF_SINGLE_WORKER", raising=False)
        else:
            monkeypatch.setenv("ENTERPRISE_EPHEMERAL_BF_SINGLE_WORKER", e2)
        if workers is None:
            monkeypatch.delenv("WEB_CONCURRENCY", raising=False)
        else:
            monkeypatch.setenv("WEB_CONCURRENCY", workers)
        _reset_stores()
        from app.modules.enterprise_persist import durable_available

        # Grader/agents are durable when Postgres is up; otherwise fail-closed 503.
        g = client.get(
            "/api/v1/grader/submissions/sub-alice-slice-a", headers=staff
        )
        res = client.get("/api/v1/agents/status", headers=staff)
        if durable_available():
            assert g.status_code in (200, 404), (env, e1, e2, workers)
            assert res.status_code == 200, (env, e1, e2, workers)
        else:
            assert g.status_code == 503, (env, e1, e2, workers)
            assert res.status_code == 503, (env, e1, e2, workers)
            assert res.json()["error"]["code"] == "feature_unavailable"


def test_development_ephemeral_still_available(client: TestClient, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.delenv("ENTERPRISE_EPHEMERAL_BF_ENABLED", raising=False)
    _reset_stores()
    staff = _headers(subject="teacher", tenant_id=TENANT_A, is_instructor=True)
    res = client.get("/api/v1/agents/status", headers=staff)
    assert res.status_code == 200


def test_voice_and_tutor_ephemeral_in_production(client: TestClient, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("ADMIN_API_KEY", "a-very-long-random-admin-key-value")
    monkeypatch.setenv("SESSION_SECRET", "a-very-long-random-session-secret-value")
    monkeypatch.delenv("ENTERPRISE_EPHEMERAL_BF_ENABLED", raising=False)
    _reset_stores()
    from app.modules.enterprise_persist import durable_available

    learner = _headers(subject="learner-a", is_instructor=False)
    voice = client.get("/api/v1/app/voice/preferences", headers=learner)
    tutor = client.get("/api/v1/app/tutor/skill-tree", headers=learner)
    passport = client.get("/api/v1/app/learner/passport", headers=learner)
    if durable_available():
        assert voice.status_code == 200
        assert tutor.status_code == 200
        assert passport.status_code == 200
    else:
        assert voice.status_code == 503
        assert tutor.status_code == 503
        assert passport.status_code == 503


def test_proctoring_same_session_id_isolated_across_tenants(client: TestClient):
    """Identical session_id must not leak incidents across tenants."""
    ha = _headers(subject="learner-a", tenant_id=TENANT_A, is_instructor=False)
    hb = _headers(subject="learner-a", tenant_id=TENANT_B, is_instructor=False)
    sid = "sess-shared-id"
    assert (
        client.post(
            "/api/v1/proctoring/incident",
            headers=ha,
            json={
                "session_id": sid,
                "user_id": "learner-a",
                "incident_type": "tab_switch",
                "details": "tenant-a-only-marker",
            },
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/proctoring/incident",
            headers=hb,
            json={
                "session_id": sid,
                "user_id": "learner-a",
                "incident_type": "exam_started",
                "details": "tenant-b-only-marker",
            },
        ).status_code
        == 200
    )
    ta = client.get(f"/api/v1/proctoring/session/{sid}/timeline", headers=ha)
    tb = client.get(f"/api/v1/proctoring/session/{sid}/timeline", headers=hb)
    assert ta.status_code == 200 and tb.status_code == 200
    text_a = str(ta.json())
    text_b = str(tb.json())
    assert "tenant-a-only-marker" in text_a
    assert "tenant-b-only-marker" not in text_a
    assert "tenant-b-only-marker" in text_b
    assert "tenant-a-only-marker" not in text_b


def test_credentials_same_cid_verify_tenant_filtered(client: TestClient):
    """Verify never returns another tenant's credential as valid."""
    ha = _headers(subject="teacher-a", tenant_id=TENANT_A, is_instructor=True)
    hb = _headers(subject="teacher-b", tenant_id=TENANT_B, is_instructor=True)
    mint = client.post(
        "/api/v1/credentials/mint",
        headers=ha,
        json={"recipient_id": "6", "recipient_name": "Alice"},
    )
    assert mint.status_code == 200
    cid = mint.json()["credential"]["credential_id"]
    ok = client.get(f"/api/v1/credentials/verify/{cid}", headers=ha)
    assert ok.status_code == 200 and ok.json()["valid"] is True
    cross = client.get(f"/api/v1/credentials/verify/{cid}", headers=hb)
    assert cross.status_code == 200
    assert cross.json()["valid"] is False
    assert cross.json().get("credential_id") is None or "Alice" not in str(cross.json())


def test_algorithmic_evaluate_ownership_http(client: TestClient):
    learner_a = _headers(subject="learner-a", tenant_id=TENANT_A, is_instructor=False)
    learner_b = _headers(subject="learner-b", tenant_id=TENANT_A, is_instructor=False)
    other_tenant = _headers(subject="learner-a", tenant_id=TENANT_B, is_instructor=False)
    staff = _headers(subject="teacher-a", tenant_id=TENANT_A, is_instructor=True)

    anon = client.post(
        "/api/v1/quiz/algorithmic/evaluate",
        json={"variant_id": "missing", "student_answer": 1.0},
    )
    assert anon.status_code == 401

    mint = client.post(
        "/api/v1/quiz/algorithmic/mint",
        headers=learner_a,
        json={"template_key": "linear-balance", "student_id": "learner-a"},
    )
    assert mint.status_code == 200
    vid = mint.json()["variant_id"]
    probe = client.post(
        "/api/v1/quiz/algorithmic/evaluate",
        headers=learner_a,
        json={"variant_id": vid, "student_answer": 0.0},
    )
    assert probe.status_code == 200
    correct = probe.json()["correct_answer"]

    own = client.post(
        "/api/v1/quiz/algorithmic/evaluate",
        headers=learner_a,
        json={"variant_id": vid, "student_answer": float(correct)},
    )
    assert own.status_code == 200
    assert own.json()["is_correct"] is True
    assert "correct_answer" in own.json()

    peer = client.post(
        "/api/v1/quiz/algorithmic/evaluate",
        headers=learner_b,
        json={"variant_id": vid, "student_answer": float(correct)},
    )
    assert peer.status_code == 403
    peer_body = peer.json()
    assert peer_body["error"]["code"] == "forbidden"
    leaked = str(peer_body)
    assert "correct_answer" not in leaked
    assert str(correct) not in leaked
    assert "Target value" not in leaked

    cross = client.post(
        "/api/v1/quiz/algorithmic/evaluate",
        headers=other_tenant,
        json={"variant_id": vid, "student_answer": float(correct)},
    )
    assert cross.status_code == 404
    assert "correct_answer" not in str(cross.json())

    missing = client.post(
        "/api/v1/quiz/algorithmic/evaluate",
        headers=learner_a,
        json={"variant_id": "var-does-not-exist", "student_answer": 1.0},
    )
    assert missing.status_code == 404

    staff_ok = client.post(
        "/api/v1/quiz/algorithmic/evaluate",
        headers=staff,
        json={"variant_id": vid, "student_answer": float(correct)},
    )
    assert staff_ok.status_code == 200

    # Missing ownership metadata → fail closed, no answer leak
    orphan_id = f"var-orphan-{uuid4().hex[:8]}"
    from app.modules.enterprise_persist import durable_available
    from app.modules import enterprise_persist as persist
    from app.modules.quiz import algorithmic as algo
    from app.api.enterprise_auth import resource_key

    if durable_available():
        persist.execute(
            TENANT_A,
            """
            INSERT INTO algorithmic_questions (
                tenant_id, template_key, expression_template, variable_ranges,
                tolerance_pct, variant_id, student_id, doc
            ) VALUES (
                %s::uuid, 'linear-balance', 'orphan', '{}'::jsonb, 1.0, %s, NULL,
                %s::jsonb
            )
            """,
            (
                TENANT_A,
                orphan_id,
                persist.dumps({"correct_answer": 42.0, "tolerance_pct": 1.0}),
            ),
            feature="quiz algorithmic",
        )
    else:
        algo._MINTED_STORE[resource_key(TENANT_A, orphan_id)] = {
            "variant_id": orphan_id,
            "tenant_id": TENANT_A,
            "correct_answer": 42.0,
            "tolerance_pct": 1.0,
            # student_id intentionally omitted
        }
    orphan = client.post(
        "/api/v1/quiz/algorithmic/evaluate",
        headers=learner_a,
        json={"variant_id": orphan_id, "student_answer": 42.0},
    )
    assert orphan.status_code == 403
    assert "42" not in str(orphan.json())
    assert "correct_answer" not in str(orphan.json())
