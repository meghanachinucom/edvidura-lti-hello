"""Phase 2.6 Group 1.1 audit remediation proofs (REQUIRE_DB=1)."""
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
from app.modules.agents import engine as agents_engine  # noqa: E402
from app.modules.credentials import minter as credentials_minter  # noqa: E402
from app.modules.events import firehose as firehose_mod  # noqa: E402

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
    tok = f"tok-g11-{subject}-{tenant_id[:8]}-{uuid4().hex[:6]}"
    SESSION_REGISTRY[tok] = {
        "tenant_id": tenant_id,
        "subject": subject,
        "learner_name": subject,
        "is_instructor": is_instructor,
        "is_school_admin": False,
        "class_id": "c1111111-1111-1111-1111-111111111111",
        "quiz_token": tok,
        "lti_context_id": "ctx-g11",
    }
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module", autouse=True)
def _postgres_available():
    if not _db_reachable():
        if _db_required():
            pytest.fail("Postgres not reachable as edvidura_app — G1.1 cannot pass")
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
            WHERE filename='migration_phase26_g1_hardening.sql'
            """
        ).fetchone()
        uq = conn.execute(
            """
            SELECT 1 FROM pg_indexes
            WHERE schemaname='public'
              AND indexname='uq_raw_event_stream_tenant_event_id'
            """
        ).fetchone()
    if mig is None or uq is None:
        if _db_required():
            pytest.fail(
                "migration_phase26_g1_hardening.sql not applied "
                "(unique event index missing)"
            )
        pytest.skip("G1.1 migration not applied")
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


# ---------------------------------------------------------------------------
# Migration / role safety
# ---------------------------------------------------------------------------


def test_g11_migration_unique_event_index_and_app_role():
    with db.connect() as conn:
        uq = conn.execute(
            """
            SELECT indexdef FROM pg_indexes
            WHERE schemaname='public'
              AND indexname='uq_raw_event_stream_tenant_event_id'
            """
        ).fetchone()
        role = conn.execute(
            """
            SELECT rolsuper, rolbypassrls
            FROM pg_roles WHERE rolname='edvidura_app'
            """
        ).fetchone()
        rls = conn.execute(
            """
            SELECT c.relrowsecurity, c.relforcerowsecurity
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname='public' AND c.relname='raw_event_stream'
            """
        ).fetchone()
    assert uq is not None
    assert "UNIQUE" in (uq["indexdef"] or "").upper()
    assert role is not None
    assert role["rolsuper"] is False
    assert role["rolbypassrls"] is False
    assert rls and rls["relrowsecurity"] and rls["relforcerowsecurity"]


# ---------------------------------------------------------------------------
# Strong IDs + concurrent mint / rule create
# ---------------------------------------------------------------------------


def test_credential_id_is_full_uuid_strength(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    r = client.post(
        "/api/v1/credentials/mint",
        headers=ha,
        json={"recipient_id": "6", "recipient_name": "Alice"},
    )
    assert r.status_code == 200, r.text
    cid = r.json()["credential"]["credential_id"]
    # EDV-RHS-YYYY-<32 hex>
    parts = cid.split("-")
    assert parts[0] == "EDV" and parts[1] == "RHS"
    assert len(parts[-1]) == 32
    int(parts[-1], 16)


def test_agent_rule_key_is_full_uuid_strength(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    marker = uuid4().hex[:8]
    r = client.post(
        "/api/v1/agents/rules",
        headers=ha,
        json={
            "rule_name": f"strong-{marker}",
            "metric": "quiz_score",
            "operator": "<",
            "threshold": 40,
        },
    )
    assert r.status_code == 200, r.text
    rid = r.json()["created_rule"]["id"]
    assert rid.startswith("rule-")
    hexpart = rid[len("rule-") :]
    assert len(hexpart) == 32
    int(hexpart, 16)


def test_concurrent_credential_mint_unique(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)

    def _mint(_i: int):
        return client.post(
            "/api/v1/credentials/mint",
            headers=ha,
            json={
                "recipient_id": f"r-{_i}",
                "recipient_name": f"User {_i}",
                "course_name": f"Course {_i}",
            },
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = [pool.submit(_mint, i) for i in range(12)]
        results = [f.result() for f in as_completed(futs)]
    assert all(r.status_code == 200 for r in results), [
        (r.status_code, r.text) for r in results if r.status_code != 200
    ]
    ids = [r.json()["credential"]["credential_id"] for r in results]
    assert len(ids) == len(set(ids))
    with db.tenant_connection(TENANT_A) as conn:
        rows = conn.execute(
            "SELECT credential_id FROM verifiable_credentials WHERE credential_id = ANY(%s)",
            (ids,),
        ).fetchall()
    assert len(rows) == len(ids)


def test_concurrent_agent_rule_create_unique(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    marker = uuid4().hex[:8]

    def _create(i: int):
        return client.post(
            "/api/v1/agents/rules",
            headers=ha,
            json={
                "rule_name": f"conc-{marker}-{i}",
                "metric": "quiz_score",
                "operator": "<",
                "threshold": float(i),
            },
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = [pool.submit(_create, i) for i in range(10)]
        results = [f.result() for f in as_completed(futs)]
    assert all(r.status_code == 200 for r in results), [
        (r.status_code, r.text) for r in results if r.status_code != 200
    ]
    ids = [r.json()["created_rule"]["id"] for r in results]
    assert len(ids) == len(set(ids))


# ---------------------------------------------------------------------------
# Firehose idempotency + ordering
# ---------------------------------------------------------------------------


def test_firehose_duplicate_ingest_idempotent(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    evt = f"evt-{persist.new_resource_id()}"
    body = {
        "event_type": "quiz_submit",
        "actor_id": "6",
        "object_id": f"obj-{evt}",
        "payload": {"k": 1},
        "event_id": evt,
    }
    first = client.post("/api/v1/events/ingest", headers=ha, json=body)
    second = client.post(
        "/api/v1/events/ingest",
        headers=ha,
        json={**body, "payload": {"k": 999}},
    )
    assert first.status_code == 200 and second.status_code == 200
    assert first.json()["idempotent_replay"] is False
    assert second.json()["idempotent_replay"] is True
    assert second.json()["event_id"] == evt
    with db.tenant_connection(TENANT_A) as conn:
        n = conn.execute(
            "SELECT count(*) AS n FROM raw_event_stream WHERE event_id=%s",
            (evt,),
        ).fetchone()["n"]
    assert int(n) == 1


def test_concurrent_duplicate_event_ingestion(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    evt = f"evt-{persist.new_resource_id()}"
    body = {
        "event_type": "quiz_submit",
        "actor_id": "6",
        "object_id": f"obj-{evt}",
        "payload": {"c": True},
        "event_id": evt,
    }

    def _ingest(_i: int):
        return client.post("/api/v1/events/ingest", headers=ha, json=body)

    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = [pool.submit(_ingest, i) for i in range(16)]
        results = [f.result() for f in as_completed(futs)]
    assert all(r.status_code == 200 for r in results)
    fresh = sum(1 for r in results if not r.json().get("idempotent_replay"))
    assert fresh == 1
    with db.tenant_connection(TENANT_A) as conn:
        n = conn.execute(
            "SELECT count(*) AS n FROM raw_event_stream WHERE event_id=%s",
            (evt,),
        ).fetchone()["n"]
    assert int(n) == 1


def test_concurrent_event_ordering_deterministic(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    marker = uuid4().hex[:8]
    ids = [f"evt-{persist.new_resource_id()}" for _ in range(8)]

    def _ingest(eid: str):
        return client.post(
            "/api/v1/events/ingest",
            headers=ha,
            json={
                "event_type": "order_probe",
                "actor_id": "6",
                "object_id": f"obj-{marker}",
                "payload": {"marker": marker},
                "event_id": eid,
            },
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(_ingest, ids))
    stream = client.get("/api/v1/events/stream", headers=ha, params={"limit": 100})
    assert stream.status_code == 200
    events = [
        e
        for e in stream.json()["events"]
        if e.get("object") == f"obj-{marker}" or (e.get("payload") or {}).get("marker") == marker
    ]
    assert len(events) >= 8
    # Same ordering key as SQL: ingested_at DESC, event_id DESC
    keyed = [
        (str(e.get("ingested_at") or ""), str(e.get("event_id") or "")) for e in events
    ]
    assert keyed == sorted(keyed, reverse=True)


# ---------------------------------------------------------------------------
# Agent evaluate rowcount + transaction rollback
# ---------------------------------------------------------------------------


def test_evaluate_zero_rowcount_not_reported(client, monkeypatch):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    marker = uuid4().hex[:8]
    created = client.post(
        "/api/v1/agents/rules",
        headers=ha,
        json={
            "rule_name": f"ghost-{marker}",
            "metric": "quiz_score",
            "operator": "<",
            "threshold": 90,
        },
    )
    assert created.status_code == 200
    rule = created.json()["created_rule"]
    rule_key = rule["id"]

    with db.tenant_connection(TENANT_A) as conn:
        conn.execute(
            "DELETE FROM intelligent_agents WHERE rule_key=%s",
            (rule_key,),
        )

    phantom = dict(rule)
    monkeypatch.setattr(
        agents_engine,
        "_tenant_rules",
        lambda _tenant: [phantom],
    )
    ev = client.post(
        "/api/v1/agents/evaluate",
        headers=ha,
        json={"user_id": "6", "metrics": {"quiz_score": 10}},
    )
    assert ev.status_code == 200, ev.text
    body = ev.json()
    assert body["interventions_triggered"] == 0
    assert body["triggered_actions"] == []


def test_evaluate_mid_tx_failure_rolls_back(client, monkeypatch):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    marker = uuid4().hex[:8]
    keys = []
    for i in range(2):
        r = client.post(
            "/api/v1/agents/rules",
            headers=ha,
            json={
                "rule_name": f"tx-{marker}-{i}",
                "metric": "quiz_score",
                "operator": "<",
                "threshold": 90,
            },
        )
        assert r.status_code == 200
        keys.append(r.json()["created_rule"]["id"])

    with db.tenant_connection(TENANT_A) as conn:
        before = {
            row["rule_key"]: int(row["trigger_count"] or 0)
            for row in conn.execute(
                "SELECT rule_key, trigger_count FROM intelligent_agents "
                "WHERE rule_key = ANY(%s)",
                (keys,),
            ).fetchall()
        }

    updates = {"n": 0}
    orig = persist.run_in_tenant_tx

    def sabotaged(tenant_id, work, *, feature="enterprise"):
        def wrapped(conn):
            real_exec = conn.execute

            def exec_wrap(query, params=None, **kwargs):
                sql = query if isinstance(query, str) else str(query)
                if "UPDATE intelligent_agents" in sql:
                    updates["n"] += 1
                    if updates["n"] >= 2:
                        raise pg_errors.OperationalError("injected mid-tx failure")
                return real_exec(query, params, **kwargs)

            conn.execute = exec_wrap  # type: ignore[method-assign]
            return work(conn)

        return orig(tenant_id, wrapped, feature=feature)

    monkeypatch.setattr(persist, "run_in_tenant_tx", sabotaged)
    monkeypatch.setattr(agents_engine, "persist", persist)

    ev = client.post(
        "/api/v1/agents/evaluate",
        headers=ha,
        json={"user_id": "6", "metrics": {"quiz_score": 10}},
    )
    assert ev.status_code == 503, ev.text
    body = ev.json()
    assert "sql" not in str(body).lower()
    assert "intelligent_agents" not in str(body).lower()

    with db.tenant_connection(TENANT_A) as conn:
        after = {
            row["rule_key"]: int(row["trigger_count"] or 0)
            for row in conn.execute(
                "SELECT rule_key, trigger_count FROM intelligent_agents "
                "WHERE rule_key = ANY(%s)",
                (keys,),
            ).fetchall()
        }
    assert after == before


# ---------------------------------------------------------------------------
# Production DB-down fail-closed (forced; independent of Docker)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "path,payload,store_attr,mod",
    [
        (
            "/api/v1/events/ingest",
            {
                "event_type": "x",
                "actor_id": "6",
                "object_id": "o",
                "payload": {},
            },
            "_EVENT_STREAM",
            firehose_mod,
        ),
        (
            "/api/v1/credentials/mint",
            {"recipient_id": "6", "recipient_name": "A"},
            "_CREDENTIALS_STORE",
            credentials_minter,
        ),
        (
            "/api/v1/agents/rules",
            {
                "rule_name": "n",
                "metric": "quiz_score",
                "operator": "<",
                "threshold": 1,
            },
            "_RULES_STORE",
            agents_engine,
        ),
    ],
)
def test_production_db_down_fail_closed(
    client, monkeypatch, path, payload, store_attr, mod
):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setattr(persist, "durable_available", lambda: False)
    # Ensure modules see the patched helper.
    monkeypatch.setattr(firehose_mod, "persist", persist)
    monkeypatch.setattr(credentials_minter, "persist", persist)
    monkeypatch.setattr(agents_engine, "persist", persist)

    store = getattr(mod, store_attr)
    if isinstance(store, dict):
        before = set(store.keys())
    else:
        before = list(store)

    ha = _headers(subject="ta", tenant_id=TENANT_A)
    r = client.post(path, headers=ha, json=payload)
    assert r.status_code == 503, r.text
    body = r.json()
    assert "sql" not in str(body).lower()
    assert "traceback" not in str(body).lower()

    store_after = getattr(mod, store_attr)
    if isinstance(store_after, dict):
        assert set(store_after.keys()) == before
    else:
        assert list(store_after) == before


# ---------------------------------------------------------------------------
# DB error mapping
# ---------------------------------------------------------------------------


def test_map_db_error_unique_vs_unavailable():
    uv = pg_errors.UniqueViolation("duplicate")
    op = pg_errors.OperationalError("connection refused")
    mapped_uv = persist.map_db_error(uv, feature="credentials")
    mapped_op = persist.map_db_error(op, feature="credentials")
    assert mapped_uv.status_code == 409 and mapped_uv.code == "conflict"
    assert mapped_op.status_code == 503 and mapped_op.code == "db_unavailable"
    assert "connection refused" not in mapped_op.message


def test_failed_insert_does_not_succeed(client, monkeypatch):
    ha = _headers(subject="ta", tenant_id=TENANT_A)

    def boom(*_a, **_k):
        raise pg_errors.OperationalError("insert failed")

    monkeypatch.setattr(persist, "execute_raw", boom)
    monkeypatch.setattr(credentials_minter, "persist", persist)
    r = client.post(
        "/api/v1/credentials/mint",
        headers=ha,
        json={"recipient_id": "6", "recipient_name": "X"},
    )
    assert r.status_code == 503
    assert r.json().get("ok") is not True
    assert "insert failed" not in r.text.lower()
    assert "verifiable_credentials" not in r.text.lower()


def test_failed_update_does_not_succeed(client, monkeypatch):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    created = client.post(
        "/api/v1/agents/rules",
        headers=ha,
        json={
            "rule_name": f"upd-fail-{uuid4().hex[:6]}",
            "metric": "quiz_score",
            "operator": "<",
            "threshold": 90,
        },
    )
    assert created.status_code == 200

    orig = persist.run_in_tenant_tx

    def boom_tx(tenant_id, work, *, feature="enterprise"):
        def wrapped(conn):
            raise pg_errors.OperationalError("update failed")

        return orig(tenant_id, wrapped, feature=feature)

    monkeypatch.setattr(persist, "run_in_tenant_tx", boom_tx)
    monkeypatch.setattr(agents_engine, "persist", persist)
    r = client.post(
        "/api/v1/agents/evaluate",
        headers=ha,
        json={"user_id": "6", "metrics": {"quiz_score": 1}},
    )
    assert r.status_code == 503
    assert "update failed" not in r.text.lower()


# ---------------------------------------------------------------------------
# Tenant identity / ownership
# ---------------------------------------------------------------------------


def test_missing_tenant_context_rejected(client):
    tok = f"tok-missing-tenant-{uuid4().hex[:6]}"
    SESSION_REGISTRY[tok] = {
        # tenant_id deliberately absent
        "subject": "x",
        "learner_name": "x",
        "is_instructor": True,
        "is_school_admin": False,
        "class_id": "c1111111-1111-1111-1111-111111111111",
        "quiz_token": tok,
        "lti_context_id": "ctx",
    }
    r = client.post(
        "/api/v1/credentials/mint",
        headers={"Authorization": f"Bearer {tok}"},
        json={"recipient_id": "6", "recipient_name": "A"},
    )
    assert r.status_code in (401, 403)


def test_empty_tenant_identity_rejected(client):
    tok = f"tok-empty-tenant-{uuid4().hex[:6]}"
    SESSION_REGISTRY[tok] = {
        "tenant_id": "   ",
        "subject": "x",
        "learner_name": "x",
        "is_instructor": True,
        "is_school_admin": False,
        "class_id": "c1111111-1111-1111-1111-111111111111",
        "quiz_token": tok,
        "lti_context_id": "ctx",
    }
    r = client.post(
        "/api/v1/agents/rules",
        headers={"Authorization": f"Bearer {tok}"},
        json={
            "rule_name": "n",
            "metric": "quiz_score",
            "operator": "<",
            "threshold": 1,
        },
    )
    assert r.status_code in (401, 403)


def test_cross_tenant_credential_lookup(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    hb = _headers(subject="tb", tenant_id=TENANT_B)
    mint = client.post(
        "/api/v1/credentials/mint",
        headers=ha,
        json={"recipient_id": "6", "recipient_name": "Alice"},
    )
    assert mint.status_code == 200
    cid = mint.json()["credential"]["credential_id"]
    ok = client.get(f"/api/v1/credentials/verify/{cid}", headers=ha)
    cross = client.get(f"/api/v1/credentials/verify/{cid}", headers=hb)
    assert ok.status_code == 200 and ok.json()["valid"] is True
    assert cross.status_code == 200
    assert cross.json()["valid"] is False
    assert cross.json().get("ok") is False or cross.json().get("reason")


def test_cross_tenant_agent_rule_lookup(client):
    marker = uuid4().hex[:8]
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    hb = _headers(subject="tb", tenant_id=TENANT_B)
    created = client.post(
        "/api/v1/agents/rules",
        headers=ha,
        json={
            "rule_name": f"xiso-{marker}",
            "metric": "quiz_score",
            "operator": "<",
            "threshold": 50,
        },
    )
    assert created.status_code == 200
    names_b = {
        r["rule_name"]
        for r in client.get("/api/v1/agents/status", headers=hb).json()["rules"]
    }
    assert f"xiso-{marker}" not in names_b


def test_cross_tenant_event_access(client):
    marker = uuid4().hex[:8]
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    hb = _headers(subject="tb", tenant_id=TENANT_B)
    assert (
        client.post(
            "/api/v1/events/ingest",
            headers=ha,
            json={
                "event_type": "quiz_submit",
                "actor_id": "6",
                "object_id": f"obj-x-{marker}",
                "payload": {"m": marker},
            },
        ).status_code
        == 200
    )
    sb = client.get("/api/v1/events/stream", headers=hb, params={"limit": 50})
    assert sb.status_code == 200
    assert f"obj-x-{marker}" not in str(sb.json())


def test_credential_hmac_tamper_after_durable_mint(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    mint = client.post(
        "/api/v1/credentials/mint",
        headers=ha,
        json={"recipient_id": "6", "recipient_name": "Alice"},
    )
    assert mint.status_code == 200
    cid = mint.json()["credential"]["credential_id"]
    with db.tenant_connection(TENANT_A) as conn:
        conn.execute(
            """
            UPDATE verifiable_credentials
            SET signature_digest = 'deadbeef' || substring(signature_digest from 9)
            WHERE credential_id = %s
            """,
            (cid,),
        )
    bad = client.get(f"/api/v1/credentials/verify/{cid}", headers=ha)
    assert bad.status_code == 200
    assert bad.json()["valid"] is False
    assert bad.json()["signature_verified"] is False


def test_client_supplied_tenant_id_ignored_on_mint(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    r = client.post(
        "/api/v1/credentials/mint",
        headers=ha,
        json={
            "recipient_id": "6",
            "recipient_name": "Alice",
            "tenant_id": TENANT_B,
        },
    )
    assert r.status_code == 200
    assert r.json()["credential"]["tenant_id"] == TENANT_A
