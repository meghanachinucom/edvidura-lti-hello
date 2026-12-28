"""Phase 2.6 Group 2 — durable apprenticeship / transfer / video cues (REQUIRE_DB=1)."""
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
from app.modules.video import service as video_mod  # noqa: E402
from app.modules.workforce import apprenticeship as ojt_mod  # noqa: E402
from app.modules.workforce import transfer as transfer_mod  # noqa: E402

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
    tok = f"tok-g2-{subject}-{tenant_id[:8]}-{uuid4().hex[:6]}"
    SESSION_REGISTRY[tok] = {
        "tenant_id": tenant_id,
        "subject": subject,
        "learner_name": subject,
        "is_instructor": is_instructor,
        "is_school_admin": False,
        "class_id": "c1111111-1111-1111-1111-111111111111",
        "quiz_token": tok,
        "lti_context_id": "ctx-g2",
    }
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module", autouse=True)
def _postgres_available():
    if not _db_reachable():
        if _db_required():
            pytest.fail("Postgres not reachable as edvidura_app — Group 2 cannot pass")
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
            WHERE filename='migration_phase26_group2_workforce_video.sql'
            """
        ).fetchone()
    if mig is None and _db_required():
        pytest.fail("migration_phase26_group2_workforce_video.sql not applied")
    if mig is None:
        pytest.skip("Group 2 migration not applied")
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


# ---------------------------------------------------------------------------
# RLS / role
# ---------------------------------------------------------------------------


def test_g2_rls_and_app_role():
    with db.connect() as conn:
        role = conn.execute(
            """
            SELECT rolsuper, rolbypassrls
            FROM pg_roles WHERE rolname='edvidura_app'
            """
        ).fetchone()
        for table in (
            "apprenticeship_filing_records",
            "sim_to_real_transfers",
            "video_cue_points",
        ):
            rls = conn.execute(
                """
                SELECT c.relrowsecurity, c.relforcerowsecurity
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname='public' AND c.relname=%s
                """,
                (table,),
            ).fetchone()
            assert rls and rls["relrowsecurity"] and rls["relforcerowsecurity"], table
        uq = conn.execute(
            """
            SELECT indexname FROM pg_indexes
            WHERE schemaname='public' AND indexname IN (
              'uq_sim_transfer_tenant_key',
              'uq_video_cues_tenant_video_ts',
              'uq_apprenticeship_tenant_filing_nn'
            )
            """
        ).fetchall()
    assert role and role["rolsuper"] is False and role["rolbypassrls"] is False
    assert len(uq) == 3


def test_missing_tenant_guc_returns_no_rows():
    with db.connect() as conn:
        conn.execute("SELECT set_config('app.tenant_id', '', true)")
        n = conn.execute(
            "SELECT count(*) AS n FROM apprenticeship_filing_records"
        ).fetchone()["n"]
        assert int(n) == 0
        with pytest.raises(Exception):  # noqa: BLE001 — RLS write reject
            conn.execute(
                """
                INSERT INTO apprenticeship_filing_records (
                    tenant_id, student_id, employer_name, hours_logged,
                    supervisor_pin_hash, compliance_batch_id, filing_id, apprentice_id
                ) VALUES (
                    %s::uuid, 'x', 'e', 1, 'h', 'b', 'file-reject', 'x'
                )
                """,
                (TENANT_A,),
            )


# ---------------------------------------------------------------------------
# Apprenticeship
# ---------------------------------------------------------------------------


def test_apprenticeship_create_retrieve_status_update(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    marker = uuid4().hex[:8]
    created = client.post(
        "/api/v1/workforce/apprenticeship/generate-filing",
        headers=ha,
        json={
            "apprentice_id": f"ap-{marker}",
            "wage_tier": 2,
            "on_the_job_hours": 50.0,
            "classroom_hours": 12.0,
            "period_start": "2026-01-01",
            "period_end": "2026-01-31",
            "tenant_id": TENANT_B,  # spoof — ignored
        },
    )
    assert created.status_code == 200, created.text
    filing = created.json()["filing"]
    assert filing["tenant_id"] == TENANT_A
    fid = filing["filing_id"]
    assert len(fid.split("-")[-1]) >= 32

    status = client.get(
        "/api/v1/workforce/apprenticeship/status",
        headers=ha,
        params={"apprentice_id": f"ap-{marker}"},
    )
    assert status.status_code == 200
    assert status.json()["total_ojt_hours"] >= 50.0
    assert any(f["filing_id"] == fid for f in status.json()["filings"])

    upd = client.post(
        f"/api/v1/workforce/apprenticeship/filings/{fid}/status",
        headers=ha,
        json={"compliance_status": "filed"},
    )
    assert upd.status_code == 200, upd.text
    assert upd.json()["filing"]["compliance_status"] == "filed"

    dl = client.get(
        f"/api/v1/workforce/apprenticeship/download/{fid}", headers=ha
    )
    assert dl.status_code == 200
    assert dl.json()["filing"]["compliance_status"] == "filed"


def test_apprenticeship_cross_tenant_and_authz(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    hb = _headers(subject="tb", tenant_id=TENANT_B)
    learner = _headers(subject="learner-a", tenant_id=TENANT_A, is_instructor=False)
    created = client.post(
        "/api/v1/workforce/apprenticeship/generate-filing",
        headers=ha,
        json={
            "apprentice_id": "p-1",
            "on_the_job_hours": 40,
            "classroom_hours": 10,
            "period_start": "2026-02-01",
            "period_end": "2026-02-28",
        },
    )
    fid = created.json()["filing"]["filing_id"]
    assert (
        client.get(
            f"/api/v1/workforce/apprenticeship/download/{fid}", headers=hb
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/workforce/apprenticeship/generate-filing",
            headers=learner,
            json={
                "apprentice_id": "p-1",
                "on_the_job_hours": 40,
                "classroom_hours": 10,
                "period_start": "2026-02-01",
                "period_end": "2026-02-28",
            },
        ).status_code
        == 403
    )


def test_apprenticeship_missing_tenant_rejected(client):
    tok = f"tok-g2-notenant-{uuid4().hex[:6]}"
    SESSION_REGISTRY[tok] = {
        "subject": "x",
        "learner_name": "x",
        "is_instructor": True,
        "quiz_token": tok,
    }
    r = client.post(
        "/api/v1/workforce/apprenticeship/generate-filing",
        headers={"Authorization": f"Bearer {tok}"},
        json={
            "apprentice_id": "p",
            "on_the_job_hours": 1,
            "classroom_hours": 1,
            "period_start": "2026-01-01",
            "period_end": "2026-01-02",
        },
    )
    assert r.status_code in (401, 403)


def test_apprenticeship_restart_visibility(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    marker = uuid4().hex[:8]
    created = client.post(
        "/api/v1/workforce/apprenticeship/generate-filing",
        headers=ha,
        json={
            "apprentice_id": f"vis-{marker}",
            "on_the_job_hours": 45,
            "classroom_hours": 5,
            "period_start": "2026-03-01",
            "period_end": "2026-03-31",
        },
    )
    fid = created.json()["filing"]["filing_id"]
    ojt_mod._IN_MEMORY_FILINGS.clear()
    with db.tenant_connection(TENANT_A) as conn:
        row = conn.execute(
            "SELECT filing_id FROM apprenticeship_filing_records WHERE filing_id=%s",
            (fid,),
        ).fetchone()
    assert row is not None
    dl = client.get(
        f"/api/v1/workforce/apprenticeship/download/{fid}", headers=ha
    )
    assert dl.status_code == 200


def test_apprenticeship_concurrent_create(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)

    def _create(i: int):
        return client.post(
            "/api/v1/workforce/apprenticeship/generate-filing",
            headers=ha,
            json={
                "apprentice_id": f"conc-{i}",
                "on_the_job_hours": 40 + i,
                "classroom_hours": 5,
                "period_start": "2026-04-01",
                "period_end": "2026-04-30",
            },
        )

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = [f.result() for f in as_completed([pool.submit(_create, i) for i in range(8)])]
    assert all(r.status_code == 200 for r in results), [
        (r.status_code, r.text) for r in results if r.status_code != 200
    ]
    ids = [r.json()["filing"]["filing_id"] for r in results]
    assert len(ids) == len(set(ids))


def test_apprenticeship_failed_write_no_success(client, monkeypatch):
    ha = _headers(subject="ta", tenant_id=TENANT_A)

    def boom(*_a, **_k):
        raise pg_errors.OperationalError("insert failed")

    monkeypatch.setattr(persist, "execute_raw", boom)
    monkeypatch.setattr(ojt_mod, "persist", persist)
    before = len(ojt_mod._IN_MEMORY_FILINGS)
    r = client.post(
        "/api/v1/workforce/apprenticeship/generate-filing",
        headers=ha,
        json={
            "apprentice_id": "fail",
            "on_the_job_hours": 40,
            "classroom_hours": 5,
            "period_start": "2026-05-01",
            "period_end": "2026-05-31",
        },
    )
    assert r.status_code == 503
    assert "apprenticeship_filing" not in r.text.lower()
    assert len(ojt_mod._IN_MEMORY_FILINGS) == before


# ---------------------------------------------------------------------------
# Transfer
# ---------------------------------------------------------------------------


def test_transfer_create_report_spoof_rejected(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    r = client.post(
        "/api/v1/workforce/transfer-log",
        headers=ha,
        json={
            "student_id": "p-rajesh",
            "simulation_id": "sim-1",
            "physical_task_id": "phys-1",
            "sim_score": 90.0,
            "real_score": 85.0,
            "tenant_id": TENANT_B,
        },
    )
    assert r.status_code == 200, r.text
    assert r.json()["transfer"]["tenant_id"] == TENANT_A
    tid = r.json()["transfer"]["id"]
    assert len(tid.replace("trans-", "")) >= 32

    rep = client.get(
        "/api/v1/workforce/transfer-report",
        headers=ha,
        params={"student_id": "p-rajesh"},
    )
    assert rep.status_code == 200
    assert any(x["id"] == tid for x in rep.json()["records"])


def test_transfer_learner_self_only_and_cross_tenant(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    hb = _headers(subject="tb", tenant_id=TENANT_B)
    learner = _headers(subject="p-rajesh", tenant_id=TENANT_A, is_instructor=False)
    other = _headers(subject="p-other", tenant_id=TENANT_A, is_instructor=False)
    marker = uuid4().hex[:8]
    created = client.post(
        "/api/v1/workforce/transfer-log",
        headers=ha,
        json={
            "student_id": "p-rajesh",
            "simulation_id": f"sim-{marker}",
            "physical_task_id": f"phys-{marker}",
            "sim_score": 88.0,
            "real_score": 80.0,
        },
    )
    assert created.status_code == 200
    own = client.get("/api/v1/workforce/transfer-report", headers=learner)
    assert own.status_code == 200
    assert any(
        r.get("simulation_id") == f"sim-{marker}" for r in own.json()["records"]
    )
    foreign = client.get(
        "/api/v1/workforce/transfer-report",
        headers=other,
        params={"student_id": "p-rajesh"},
    )
    assert foreign.status_code == 200
    assert not any(
        r.get("simulation_id") == f"sim-{marker}" for r in foreign.json()["records"]
    )
    cross = client.get("/api/v1/workforce/transfer-report", headers=hb)
    assert cross.status_code == 200
    assert not any(
        r.get("simulation_id") == f"sim-{marker}" for r in cross.json()["records"]
    )


def test_transfer_restart_and_concurrent(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    created = client.post(
        "/api/v1/workforce/transfer-log",
        headers=ha,
        json={
            "student_id": "p-vis",
            "simulation_id": "sim-vis",
            "physical_task_id": "phys-vis",
            "sim_score": 70.0,
            "real_score": 65.0,
        },
    )
    tid = created.json()["transfer"]["id"]
    transfer_mod._IN_MEMORY_TRANSFERS.clear()
    with db.tenant_connection(TENANT_A) as conn:
        row = conn.execute(
            "SELECT transfer_key FROM sim_to_real_transfers WHERE transfer_key=%s",
            (tid,),
        ).fetchone()
    assert row is not None

    def _log(i: int):
        return client.post(
            "/api/v1/workforce/transfer-log",
            headers=ha,
            json={
                "student_id": f"p-c-{i}",
                "simulation_id": f"sim-c-{i}",
                "physical_task_id": f"phys-c-{i}",
                "sim_score": 80.0,
                "real_score": 75.0,
            },
        )

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = [f.result() for f in as_completed([pool.submit(_log, i) for i in range(8)])]
    assert all(r.status_code == 200 for r in results)
    ids = [r.json()["transfer"]["id"] for r in results]
    assert len(ids) == len(set(ids))


def test_transfer_failed_write_no_success(client, monkeypatch):
    ha = _headers(subject="ta", tenant_id=TENANT_A)

    def boom(*_a, **_k):
        raise pg_errors.OperationalError("insert failed")

    monkeypatch.setattr(persist, "execute_raw", boom)
    monkeypatch.setattr(transfer_mod, "persist", persist)
    before = len(transfer_mod._IN_MEMORY_TRANSFERS)
    r = client.post(
        "/api/v1/workforce/transfer-log",
        headers=ha,
        json={
            "student_id": "p-x",
            "simulation_id": "s",
            "physical_task_id": "p",
            "sim_score": 50,
            "real_score": 40,
        },
    )
    assert r.status_code == 503
    assert "sim_to_real" not in r.text.lower()
    assert len(transfer_mod._IN_MEMORY_TRANSFERS) == before


# ---------------------------------------------------------------------------
# Video cue points
# ---------------------------------------------------------------------------


def test_video_cues_tenant_isolation_same_video_id(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    hb = _headers(subject="tb", tenant_id=TENANT_B)
    vid = f"vid-shared-{uuid4().hex[:8]}"
    put_a = client.put(
        f"/api/v1/video/{vid}/cues",
        headers=ha,
        json={
            "cues": [
                {
                    "id": "cue-a",
                    "timestamp_seconds": 10,
                    "question": "Tenant A question?",
                    "options": ["x", "y"],
                    "correct_index": 0,
                    "explanation": "A",
                }
            ],
            "tenant_id": TENANT_B,
        },
    )
    put_b = client.put(
        f"/api/v1/video/{vid}/cues",
        headers=hb,
        json={
            "cues": [
                {
                    "id": "cue-b",
                    "timestamp_seconds": 10,
                    "question": "Tenant B question?",
                    "options": ["p", "q"],
                    "correct_index": 1,
                    "explanation": "B",
                }
            ]
        },
    )
    assert put_a.status_code == 200 and put_b.status_code == 200
    ga = client.get(f"/api/v1/video/{vid}/cues", headers=ha)
    gb = client.get(f"/api/v1/video/{vid}/cues", headers=hb)
    assert ga.json()["cues"][0]["question"] == "Tenant A question?"
    assert gb.json()["cues"][0]["question"] == "Tenant B question?"


def test_video_cues_update_delete_and_authz(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    learner = _headers(subject="learner", tenant_id=TENANT_A, is_instructor=False)
    vid = f"vid-crud-{uuid4().hex[:8]}"
    put = client.put(
        f"/api/v1/video/{vid}/cues",
        headers=ha,
        json={
            "cues": [
                {
                    "timestamp_seconds": 5,
                    "question": "Q1",
                    "options": ["a", "b"],
                    "correct_index": 0,
                }
            ]
        },
    )
    assert put.status_code == 200
    assert (
        client.put(
            f"/api/v1/video/{vid}/cues",
            headers=learner,
            json={"cues": []},
        ).status_code
        == 403
    )
    got = client.get(f"/api/v1/video/{vid}/cues", headers=learner)
    assert got.status_code == 200
    assert got.json()["total_cues"] == 1
    deleted = client.delete(f"/api/v1/video/{vid}/cues", headers=ha)
    assert deleted.status_code == 200
    with db.tenant_connection(TENANT_A) as conn:
        n = conn.execute(
            "SELECT count(*) AS n FROM video_cue_points WHERE video_id=%s",
            (vid,),
        ).fetchone()["n"]
    assert int(n) == 0


def test_video_cues_restart_visibility_and_concurrent(client):
    ha = _headers(subject="ta", tenant_id=TENANT_A)
    vid = f"vid-vis-{uuid4().hex[:8]}"
    client.put(
        f"/api/v1/video/{vid}/cues",
        headers=ha,
        json={
            "cues": [
                {
                    "timestamp_seconds": 1,
                    "question": "persist?",
                    "options": ["y", "n"],
                    "correct_index": 0,
                }
            ]
        },
    )
    video_mod._EPHEMERAL_TENANT_CUES.clear()
    got = client.get(f"/api/v1/video/{vid}/cues", headers=ha)
    assert got.json()["cues"][0]["question"] == "persist?"

    def _put(i: int):
        v = f"vid-conc-{uuid4().hex[:8]}"
        return client.put(
            f"/api/v1/video/{v}/cues",
            headers=ha,
            json={
                "cues": [
                    {
                        "timestamp_seconds": i,
                        "question": f"Q{i}",
                        "options": ["a"],
                        "correct_index": 0,
                    }
                ]
            },
        )

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = [f.result() for f in as_completed([pool.submit(_put, i) for i in range(8)])]
    assert all(r.status_code == 200 for r in results)


def test_video_failed_write_no_success(client, monkeypatch):
    ha = _headers(subject="ta", tenant_id=TENANT_A)

    def boom(tenant_id, work, *, feature="enterprise"):
        # Simulate mapped persistence failure (same path as run_in_tenant_tx).
        persist.raise_mapped(
            pg_errors.OperationalError("tx failed"), feature=feature
        )

    monkeypatch.setattr(persist, "run_in_tenant_tx", boom)
    monkeypatch.setattr(video_mod, "persist", persist)
    before = dict(video_mod._EPHEMERAL_TENANT_CUES)
    r = client.put(
        "/api/v1/video/vid-fail/cues",
        headers=ha,
        json={
            "cues": [
                {
                    "timestamp_seconds": 1,
                    "question": "x",
                    "options": ["a"],
                    "correct_index": 0,
                }
            ]
        },
    )
    assert r.status_code == 503
    assert "video_cue" not in r.text.lower()
    assert dict(video_mod._EPHEMERAL_TENANT_CUES) == before


# ---------------------------------------------------------------------------
# Production DB-down fail-closed (all three)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "path,method,payload,store_check",
    [
        (
            "/api/v1/workforce/apprenticeship/generate-filing",
            "post",
            {
                "apprentice_id": "p",
                "on_the_job_hours": 40,
                "classroom_hours": 5,
                "period_start": "2026-01-01",
                "period_end": "2026-01-31",
            },
            ("ojt",),
        ),
        (
            "/api/v1/workforce/transfer-log",
            "post",
            {
                "student_id": "p",
                "simulation_id": "s",
                "physical_task_id": "p",
                "sim_score": 50,
                "real_score": 40,
            },
            ("xfer",),
        ),
        (
            "/api/v1/video/vid-down/cues",
            "put",
            {
                "cues": [
                    {
                        "timestamp_seconds": 1,
                        "question": "q",
                        "options": ["a"],
                        "correct_index": 0,
                    }
                ]
            },
            ("video",),
        ),
    ],
)
def test_production_db_down_fail_closed(
    client, monkeypatch, path, method, payload, store_check
):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setattr(persist, "durable_available", lambda: False)
    monkeypatch.setattr(ojt_mod, "persist", persist)
    monkeypatch.setattr(transfer_mod, "persist", persist)
    monkeypatch.setattr(video_mod, "persist", persist)

    ojt_before = list(ojt_mod._IN_MEMORY_FILINGS)
    xfer_before = list(transfer_mod._IN_MEMORY_TRANSFERS)
    video_before = dict(video_mod._EPHEMERAL_TENANT_CUES)

    ha = _headers(subject="ta", tenant_id=TENANT_A)
    fn = getattr(client, method)
    r = fn(path, headers=ha, json=payload)
    assert r.status_code == 503, r.text
    assert list(ojt_mod._IN_MEMORY_FILINGS) == ojt_before
    assert list(transfer_mod._IN_MEMORY_TRANSFERS) == xfer_before
    assert dict(video_mod._EPHEMERAL_TENANT_CUES) == video_before
