"""Phase 2.6 durable BF persistence proofs (REQUIRE_DB=1, edvidura_app)."""
from __future__ import annotations

import os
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


def _headers(
    *,
    subject: str,
    tenant_id: str,
    is_instructor: bool = True,
) -> dict[str, str]:
    tok = f"tok-p26-{subject}-{tenant_id[:8]}"
    SESSION_REGISTRY[tok] = {
        "tenant_id": tenant_id,
        "subject": subject,
        "learner_name": subject,
        "is_instructor": is_instructor,
        "is_school_admin": False,
        "class_id": "c1111111-1111-1111-1111-111111111111",
        "quiz_token": tok,
        "lti_context_id": "ctx-p26",
    }
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module", autouse=True)
def _postgres_available():
    if not _db_reachable():
        if _db_required():
            pytest.fail("Postgres not reachable as edvidura_app — Phase 2.6 cannot pass")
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
    monkeypatch.setenv(
        "CREDENTIAL_SIGNING_SECRET", "unit-test-credential-signing-secret"
    )
    monkeypatch.setenv("ENVIRONMENT", "development")
    return TestClient(app)


def test_phase26_migration_adaptive_scores_rls():
    with db.connect() as conn:
        row = conn.execute(
            """
            SELECT c.relrowsecurity AS rls, c.relforcerowsecurity AS force
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname='public' AND c.relname='adaptive_student_scores'
            """
        ).fetchone()
        mig = conn.execute(
            """
            SELECT 1 FROM schema_migrations
            WHERE filename='migration_phase26_durable_bf.sql'
            """
        ).fetchone()
    assert row and row["rls"] and row["force"]
    assert mig is not None


def test_agents_durable_cross_tenant(client):
    marker = uuid4().hex[:8]
    ha = _headers(subject="ta", tenant_id=TENANT_A, is_instructor=True)
    hb = _headers(subject="tb", tenant_id=TENANT_B, is_instructor=True)
    created = client.post(
        "/api/v1/agents/rules",
        headers=ha,
        json={
            "rule_name": f"iso-{marker}",
            "metric": "quiz_score",
            "operator": "<",
            "threshold": 50,
        },
    )
    assert created.status_code == 200, created.text
    status_a = client.get("/api/v1/agents/status", headers=ha)
    status_b = client.get("/api/v1/agents/status", headers=hb)
    assert status_a.status_code == 200 and status_b.status_code == 200
    names_a = {r["rule_name"] for r in status_a.json()["rules"]}
    names_b = {r["rule_name"] for r in status_b.json()["rules"]}
    assert f"iso-{marker}" in names_a
    assert f"iso-{marker}" not in names_b


def test_credentials_durable_multi_worker_visibility(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A, is_instructor=True)
    hb = _headers(subject="tb", tenant_id=TENANT_B, is_instructor=True)
    mint = client.post(
        "/api/v1/credentials/mint",
        headers=ha,
        json={"recipient_id": "6", "recipient_name": "Alice"},
    )
    assert mint.status_code == 200, mint.text
    cid = mint.json()["credential"]["credential_id"]
    with db.tenant_connection(TENANT_A) as conn:
        row = conn.execute(
            "SELECT credential_id FROM verifiable_credentials WHERE credential_id=%s",
            (cid,),
        ).fetchone()
    assert row is not None
    with db.tenant_connection(TENANT_B) as conn:
        leaked = conn.execute(
            "SELECT credential_id FROM verifiable_credentials WHERE credential_id=%s",
            (cid,),
        ).fetchone()
    assert leaked is None
    ok = client.get(f"/api/v1/credentials/verify/{cid}", headers=ha)
    cross = client.get(f"/api/v1/credentials/verify/{cid}", headers=hb)
    assert ok.status_code == 200 and ok.json()["valid"] is True
    assert cross.status_code == 200 and cross.json()["valid"] is False


def test_firehose_durable_tenant_isolation(client):
    marker = uuid4().hex[:8]
    ha = _headers(subject="ta", tenant_id=TENANT_A, is_instructor=True)
    hb = _headers(subject="tb", tenant_id=TENANT_B, is_instructor=True)
    assert (
        client.post(
            "/api/v1/events/ingest",
            headers=ha,
            json={
                "event_type": "quiz_submit",
                "actor_id": "6",
                "object_id": f"obj-a-{marker}",
                "payload": {"m": marker},
            },
        ).status_code
        == 200
    )
    sa = client.get("/api/v1/events/stream", headers=ha, params={"limit": 50})
    sb = client.get("/api/v1/events/stream", headers=hb, params={"limit": 50})
    assert sa.status_code == 200 and sb.status_code == 200
    assert f"obj-a-{marker}" in str(sa.json())
    assert f"obj-a-{marker}" not in str(sb.json())
