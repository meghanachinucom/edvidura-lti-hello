"""Phase 2.6 Group 3 — durable learner progress / personalization (REQUIRE_DB=1)."""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from psycopg import errors as pg_errors

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql://edvidura_app:edvidura_app@127.0.0.1:5433/edvidura",
)

from app import db  # noqa: E402
from app.main import app  # noqa: E402
from app.modules import enterprise_persist as persist  # noqa: E402
from app.modules.adaptive import pathways as adaptive_mod  # noqa: E402
from app.modules.interactive_books import service as books_mod  # noqa: E402
from app.modules.interactive_books import synthesizer as synth_mod  # noqa: E402
from app.modules.learning_graph import service as graph_mod  # noqa: E402
from app.modules.mastery_tutor import service as tutor_mod  # noqa: E402
from app.modules.voice_studio import service as voice_mod  # noqa: E402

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
    tok = f"tok-g3-{subject}-{tenant_id[:8]}-{uuid4().hex[:6]}"
    SESSION_REGISTRY[tok] = {
        "tenant_id": tenant_id,
        "subject": subject,
        "learner_name": subject,
        "is_instructor": is_instructor,
        "is_school_admin": False,
        "class_id": "c1111111-1111-1111-1111-111111111111",
        "quiz_token": tok,
        "lti_context_id": "ctx-g3",
    }
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module", autouse=True)
def _postgres_available():
    if not _db_reachable():
        if _db_required():
            pytest.fail("Postgres not reachable as edvidura_app — Group 3 cannot pass")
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
            WHERE filename='migration_phase26_group3_learner_progress.sql'
            """
        ).fetchone()
    if mig is None:
        if _db_required():
            pytest.fail("migration_phase26_group3_learner_progress.sql not applied")
        pytest.skip("Group 3 migration not applied")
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


def test_g3_rls_and_app_role():
    with db.connect() as conn:
        role = conn.execute(
            "SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname='edvidura_app'"
        ).fetchone()
        for table in (
            "mastery_paths",
            "adaptive_student_scores",
            "learner_skill_mastery",
            "learner_evidence_ledger",
            "user_voice_preferences",
            "book_chapter_beats",
            "dynamic_ebook_summaries",
        ):
            rls = conn.execute(
                """
                SELECT c.relrowsecurity, c.relforcerowsecurity
                FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                WHERE n.nspname='public' AND c.relname=%s
                """,
                (table,),
            ).fetchone()
            assert rls and rls["relrowsecurity"] and rls["relforcerowsecurity"], table
    assert role and role["rolsuper"] is False and role["rolbypassrls"] is False


# ---- Adaptive ----


def test_adaptive_two_learners_and_cross_tenant(client):
    staff = _headers(subject="ta", tenant_id=TENANT_A)
    mod = f"mod-g3-{uuid4().hex[:8]}"
    assert (
        client.post(
            "/api/v1/adaptive/mastery-path",
            headers=staff,
            json={
                "course_id": "C1",
                "module_id": mod,
                "threshold_support": 60,
                "threshold_enrichment": 85,
                "support_branch": {"track": "Support"},
                "core_branch": {"track": "Core"},
                "enrichment_branch": {"track": "Enrichment"},
            },
        ).status_code
        == 200
    )
    la = _headers(subject="learner-a", tenant_id=TENANT_A, is_instructor=False)
    lb = _headers(subject="learner-b", tenant_id=TENANT_A, is_instructor=False)
    assert (
        client.post(
            "/api/v1/adaptive/student-score",
            headers=la,
            json={"score": 50},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/adaptive/student-score",
            headers=lb,
            json={"score": 90},
        ).status_code
        == 200
    )
    ra = client.get(
        "/api/v1/adaptive/student-route/learner-a",
        headers=la,
        params={"module_id": mod},
    )
    rb = client.get(
        "/api/v1/adaptive/student-route/learner-b",
        headers=lb,
        params={"module_id": mod},
    )
    assert ra.status_code == 200 and rb.status_code == 200
    assert ra.json()["assessed_score"] == 50 and ra.json()["active_track"] == "Support"
    assert rb.json()["assessed_score"] == 90 and rb.json()["active_track"] == "Enrichment"
    # Cross-student blocked for learners
    assert (
        client.get(
            "/api/v1/adaptive/student-route/learner-b",
            headers=la,
            params={"module_id": mod},
        ).status_code
        == 403
    )
    # Same module id other tenant without path/score → 404
    hb = _headers(subject="learner-a", tenant_id=TENANT_B, is_instructor=False)
    client.post(
        "/api/v1/adaptive/student-score", headers=hb, json={"score": 50}
    )
    assert (
        client.get(
            "/api/v1/adaptive/student-route/learner-a",
            headers=hb,
            params={"module_id": mod},
        ).status_code
        == 404
    )


def test_adaptive_concurrent_scores_and_restart(client):
    la = _headers(subject="conc-a", tenant_id=TENANT_A, is_instructor=False)

    def _score(i: int):
        return client.post(
            "/api/v1/adaptive/student-score",
            headers=la,
            json={"score": float(40 + i)},
        )

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = [f.result() for f in as_completed([pool.submit(_score, i) for i in range(8)])]
    assert all(r.status_code == 200 for r in results)
    adaptive_mod._STUDENT_SCORES.clear()
    with db.tenant_connection(TENANT_A) as conn:
        row = conn.execute(
            "SELECT score FROM adaptive_student_scores WHERE student_id=%s",
            ("conc-a",),
        ).fetchone()
    assert row is not None


# ---- Mastery tutor ----


def test_tutor_same_tenant_cross_student_and_restart(client):
    la = _headers(subject="alice", tenant_id=TENANT_A, is_instructor=False)
    lb = _headers(subject="bob", tenant_id=TENANT_A, is_instructor=False)
    diag = client.post(
        "/api/v1/app/tutor/diagnostic",
        headers=la,
        json={
            "skill_id": "variables",
            "answers": {"diag-var-1": 1, "diag-var-2": 0},
        },
    )
    assert diag.status_code == 200, diag.text
    tree_a = client.get("/api/v1/app/tutor/skill-tree", headers=la)
    tree_b = client.get("/api/v1/app/tutor/skill-tree", headers=lb)
    assert tree_a.status_code == 200 and tree_b.status_code == 200
    a_levels = {s["id"]: s["mastery_level"] for s in tree_a.json()["skills"]}
    b_levels = {s["id"]: s["mastery_level"] for s in tree_b.json()["skills"]}
    assert a_levels.get("variables", 0) >= 1
    assert b_levels.get("variables", 0) == 0
    # Cannot read alice via bob subject spoof
    assert (
        client.get(
            "/api/v1/app/tutor/skill-tree",
            headers=lb,
            params={"subject": "alice"},
        ).status_code
        == 403
    )
    tutor_mod._MEM_MASTERY.clear()
    again = client.get("/api/v1/app/tutor/skill-tree", headers=la)
    assert again.status_code == 200
    assert any(
        s["id"] == "variables" and s["mastery_level"] >= 1 for s in again.json()["skills"]
    )


def test_tutor_cross_tenant_isolation(client):
    la = _headers(subject="alice", tenant_id=TENANT_A, is_instructor=False)
    hb = _headers(subject="alice", tenant_id=TENANT_B, is_instructor=False)
    client.post(
        "/api/v1/app/tutor/diagnostic",
        headers=la,
        json={"skill_id": "solve-linear", "answers": {"diag-solve-1": 1, "diag-solve-2": 1}},
    )
    tree_b = client.get("/api/v1/app/tutor/skill-tree", headers=hb)
    assert tree_b.status_code == 200
    levels = {s["id"]: s["mastery_level"] for s in tree_b.json()["skills"]}
    assert levels.get("solve-linear", 0) == 0


# ---- Evidence ----


def test_evidence_idempotent_and_isolation(client):
    la = _headers(subject="alice", tenant_id=TENANT_A, is_instructor=False)
    lb = _headers(subject="bob", tenant_id=TENANT_A, is_instructor=False)
    body = {
        "competency_uri": "urn:edvidura:competency:variables",
        "evidence_source": "quiz",
        "source_uri": f"urn:edvidura:quiz:{uuid4().hex[:8]}",
        "score_pct": 100,
        "mastery_level": 3,
    }
    first = client.post("/api/v1/app/learner/evidence", headers=la, json=body)
    second = client.post("/api/v1/app/learner/evidence", headers=la, json=body)
    assert first.status_code == 200 and second.status_code == 200
    assert first.json()["evidence"]["idempotent_replay"] is False
    assert second.json()["evidence"]["idempotent_replay"] is True
    listed = client.get("/api/v1/app/learner/evidence", headers=la)
    assert listed.status_code == 200
    assert listed.json()["count"] >= 1
    other = client.get("/api/v1/app/learner/evidence", headers=lb)
    assert other.json()["count"] == 0 or not any(
        e.get("source_uri") == body["source_uri"] for e in other.json()["evidence"]
    )
    assert (
        client.get(
            "/api/v1/app/learner/evidence",
            headers=lb,
            params={"subject": "alice"},
        ).status_code
        == 403
    )


def test_evidence_concurrent_duplicate(client):
    la = _headers(subject="conc-e", tenant_id=TENANT_A, is_instructor=False)
    body = {
        "competency_uri": "urn:edvidura:competency:solve-linear",
        "evidence_source": "tutor",
        "source_uri": f"urn:edvidura:tutor:{uuid4().hex}",
        "score_pct": 90,
        "mastery_level": 2,
    }

    def _ingest(_i: int):
        return client.post("/api/v1/app/learner/evidence", headers=la, json=body)

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = [f.result() for f in as_completed([pool.submit(_ingest, i) for i in range(12)])]
    assert all(r.status_code == 200 for r in results)
    fresh = sum(1 for r in results if not r.json()["evidence"].get("idempotent_replay"))
    assert fresh == 1


# ---- Voice ----


def test_voice_prefs_isolation_validation_restart(client):
    la = _headers(subject="alice", tenant_id=TENANT_A, is_instructor=False)
    lb = _headers(subject="bob", tenant_id=TENANT_A, is_instructor=False)
    put = client.put(
        "/api/v1/app/voice/preferences",
        headers=la,
        json={"preferred_language": "hi-IN", "cleanup_mode": "exact", "tts_speed": 1.2},
    )
    assert put.status_code == 200, put.text
    bad = client.put(
        "/api/v1/app/voice/preferences",
        headers=la,
        json={"preferred_language": "xx-XX", "cleanup_mode": "smart", "tts_speed": 1.0},
    )
    assert bad.status_code == 400
    ga = client.get("/api/v1/app/voice/preferences", headers=la)
    gb = client.get("/api/v1/app/voice/preferences", headers=lb)
    assert ga.json()["preferences"]["preferred_language"] == "hi-IN"
    assert gb.json()["preferences"]["preferred_language"] == "en-IN"
    assert (
        client.get(
            "/api/v1/app/voice/preferences",
            headers=lb,
            params={"subject": "alice"},
        ).status_code
        == 403
    )
    voice_mod._MEM_PREFS.clear()
    again = client.get("/api/v1/app/voice/preferences", headers=la)
    assert again.json()["preferences"]["preferred_language"] == "hi-IN"


def test_voice_concurrent_updates(client):
    la = _headers(subject="vconc", tenant_id=TENANT_A, is_instructor=False)

    def _put(i: int):
        return client.put(
            "/api/v1/app/voice/preferences",
            headers=la,
            json={
                "preferred_language": "en-IN" if i % 2 == 0 else "te-IN",
                "cleanup_mode": "smart",
                "tts_speed": 1.0,
            },
        )

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = [f.result() for f in as_completed([pool.submit(_put, i) for i in range(8)])]
    assert all(r.status_code == 200 for r in results)
    got = client.get("/api/v1/app/voice/preferences", headers=la)
    assert got.json()["preferences"]["preferred_language"] in {"en-IN", "te-IN"}


# ---- Interactive books / summaries ----


def test_books_same_manual_across_tenants(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    hb = _headers(subject="tb", tenant_id=TENANT_B)
    mid = f"manual-{uuid4().hex[:8]}"
    a = client.post(
        f"/api/v1/app/manuals/{mid}/compile-beats",
        headers=ha,
        json={"title": "A", "raw_text": "Alpha one.\n\nAlpha two."},
    )
    b = client.post(
        f"/api/v1/app/manuals/{mid}/compile-beats",
        headers=hb,
        json={"title": "B", "raw_text": "Beta one.\n\nBeta two."},
    )
    assert a.status_code == 200 and b.status_code == 200
    ga = client.get(f"/api/v1/app/manuals/{mid}/beats", headers=ha)
    gb = client.get(f"/api/v1/app/manuals/{mid}/beats", headers=hb)
    assert "Alpha" in ga.json()["beats"][0]["narration_text"]
    assert "Beta" in gb.json()["beats"][0]["narration_text"]


def test_summaries_ownership_and_restart(client):
    la = _headers(subject="alice", tenant_id=TENANT_A, is_instructor=False)
    lb = _headers(subject="bob", tenant_id=TENANT_A, is_instructor=False)
    created = client.post(
        "/api/v1/coach/synthesize-notes",
        headers=la,
        json={"user_id": "alice", "topic": "Group3 Notes"},
    )
    assert created.status_code == 200, created.text
    nid = created.json()["notes_id"]
    assert len(nid.replace("notes-", "")) >= 32
    ok = client.get(f"/api/v1/coach/download-notes/{nid}", headers=la)
    assert ok.status_code == 200
    assert (
        client.get(f"/api/v1/coach/download-notes/{nid}", headers=lb).status_code
        == 403
    )
    synth_mod._SUMMARIES_STORE.clear()
    again = client.get(f"/api/v1/coach/download-notes/{nid}", headers=la)
    assert again.status_code == 200


def test_books_concurrent_compile(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)

    def _compile(i: int):
        mid = f"mconc-{uuid4().hex[:8]}"
        return client.post(
            f"/api/v1/app/manuals/{mid}/compile-beats",
            headers=ha,
            json={"title": f"T{i}", "raw_text": f"Para {i}a.\n\nPara {i}b."},
        )

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = [f.result() for f in as_completed([pool.submit(_compile, i) for i in range(6)])]
    assert all(r.status_code == 200 for r in results)


# ---- Production DB-down ----


@pytest.mark.parametrize(
    "call",
    [
        (
            "post",
            "/api/v1/adaptive/student-score",
            {"score": 70},
            adaptive_mod,
            "_STUDENT_SCORES",
        ),
        (
            "put",
            "/api/v1/app/voice/preferences",
            {"preferred_language": "en-IN", "cleanup_mode": "smart", "tts_speed": 1.0},
            voice_mod,
            "_MEM_PREFS",
        ),
        (
            "post",
            "/api/v1/coach/synthesize-notes",
            {"user_id": "alice", "topic": "x"},
            synth_mod,
            "_SUMMARIES_STORE",
        ),
        (
            "post",
            "/api/v1/app/learner/evidence",
            {
                "competency_uri": "urn:edvidura:competency:variables",
                "evidence_source": "quiz",
                "source_uri": "urn:edvidura:quiz:down",
            },
            graph_mod,
            "_MEM_EVIDENCE",
        ),
    ],
)
def test_production_db_down_fail_closed(client, monkeypatch, call):
    method, path, payload, mod, store_attr = call
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setattr(persist, "durable_available", lambda: False)
    for m in (adaptive_mod, voice_mod, synth_mod, graph_mod, tutor_mod, books_mod):
        monkeypatch.setattr(m, "persist", persist)

    store = getattr(mod, store_attr)
    if isinstance(store, dict):
        before = dict(store)
    else:
        before = list(store)

    ha = _headers(subject="alice", tenant_id=TENANT_A, is_instructor=False)
    fn = getattr(client, method)
    r = fn(path, headers=ha, json=payload)
    assert r.status_code == 503, r.text
    store_after = getattr(mod, store_attr)
    if isinstance(store_after, dict):
        assert dict(store_after) == before
    else:
        assert list(store_after) == before


def test_failed_write_no_success_adaptive(client, monkeypatch):
    ha = _headers(subject="alice", tenant_id=TENANT_A, is_instructor=False)

    def boom(*_a, **_k):
        persist.raise_mapped(
            pg_errors.OperationalError("insert failed"),
            feature="adaptive pathways",
        )

    monkeypatch.setattr(persist, "execute", boom)
    monkeypatch.setattr(adaptive_mod, "persist", persist)
    before = dict(adaptive_mod._STUDENT_SCORES)
    r = client.post(
        "/api/v1/adaptive/student-score", headers=ha, json={"score": 55}
    )
    assert r.status_code == 503
    assert "adaptive_student" not in r.text.lower()
    assert dict(adaptive_mod._STUDENT_SCORES) == before
