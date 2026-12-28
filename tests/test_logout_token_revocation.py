"""Logout must revoke the learner bearer token server-side (Postgres-backed).

Unit tests run everywhere. The DB-backed tests need Postgres as edvidura_app
and fail (not skip) when CI / REQUIRE_DB is set, like test_tenant_isolation.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app import db
from app.modules.quiz import session_ctx

ROOT = Path(__file__).resolve().parents[1]
TENANT_A = "11111111-1111-1111-1111-111111111111"
TENANT_B = "22222222-2222-2222-2222-222222222222"


def _ctx(**overrides):
    base = {
        "launch_id": f"lnch-{uuid4().hex[:8]}",
        "tenant_id": TENANT_A,
        "tenant_slug": "riverside",
        "tenant_name": "Riverside",
        "subject": f"student-{uuid4().hex[:8]}",
        "learner_name": "Test Learner",
        "roles": "Learner",
        "is_instructor": False,
        "is_school_admin": False,
    }
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# Unit tests (no database): fake shared store patched onto app.db
# ---------------------------------------------------------------------------


@pytest.fixture
def fake_store(monkeypatch):
    store = {"revoked": {}, "ctx": {}}

    def revoke(token_hash, *, ttl_sec):
        store["revoked"][token_hash] = ttl_sec

    def is_revoked(token_hash):
        return token_hash in store["revoked"]

    def get_ctx(token):
        return store["ctx"].get(token)

    def delete_ctx(token, *, tenant_id):
        store["ctx"].pop(token, None)

    monkeypatch.setattr(db, "revoke_session_token", revoke)
    monkeypatch.setattr(db, "is_session_token_revoked", is_revoked)
    monkeypatch.setattr(db, "get_quiz_context", get_ctx)
    monkeypatch.setattr(db, "delete_quiz_context", delete_ctx)
    return store


def test_revocation_stores_only_sha256_hash(fake_store):
    tok = uuid4().hex
    fake_store["ctx"][tok] = _ctx(quiz_token=tok)
    assert session_ctx.revoke_context(tok) is True
    assert list(fake_store["revoked"]) == [hashlib.sha256(tok.encode()).hexdigest()]
    assert tok not in json.dumps(fake_store["revoked"])
    assert fake_store["revoked"][hashlib.sha256(tok.encode()).hexdigest()] >= 14 * 24 * 3600


def test_revoked_token_no_longer_loads_even_from_warm_cache(fake_store):
    tok = uuid4().hex
    ctx = _ctx(quiz_token=tok)
    fake_store["ctx"][tok] = ctx
    cache = {f"{session_ctx.CTX_PREFIX}{tok}": ctx}
    assert session_ctx.load_context(tok, cache_get=cache.get) == ctx

    session_ctx.revoke_context(tok, cache_get=cache.get)
    # Another instance may still hold the context in its local L1 cache.
    assert session_ctx.load_context(tok, cache_get=cache.get) is None
    assert tok not in fake_store["ctx"]


def test_revoke_is_idempotent(fake_store):
    tok = uuid4().hex
    fake_store["ctx"][tok] = _ctx(quiz_token=tok)
    assert session_ctx.revoke_context(tok) is True
    # Second untrusted revoke: context gone, token already revoked → no-op.
    assert session_ctx.revoke_context(tok) is False
    assert session_ctx.revoke_context(tok, trusted=True) is True
    assert session_ctx.is_revoked(tok) is True
    assert len(fake_store["revoked"]) == 1


def test_unknown_untrusted_token_is_not_recorded(fake_store):
    assert session_ctx.revoke_context("not-a-real-token") is False
    assert session_ctx.revoke_context("") is False
    assert fake_store["revoked"] == {}


def test_other_tokens_unaffected(fake_store):
    a, b = uuid4().hex, uuid4().hex
    fake_store["ctx"][a] = _ctx(quiz_token=a)
    fake_store["ctx"][b] = _ctx(quiz_token=b, tenant_id=TENANT_B)
    session_ctx.revoke_context(a)
    assert session_ctx.load_context(a) is None
    assert session_ctx.load_context(b)["tenant_id"] == TENANT_B


def test_revocation_check_fails_closed_in_production_like_env(monkeypatch):
    def boom(_h):
        raise RuntimeError("db down")

    monkeypatch.setattr(db, "is_session_token_revoked", boom)
    import app.settings as settings_mod

    monkeypatch.setattr(settings_mod, "get_settings", lambda: SimpleNamespace(is_production_like=True))
    assert session_ctx.is_revoked("any-token") is True
    assert session_ctx.load_context("any-token", cache_get={"quizctx:any-token": {"x": 1}}.get) is None

    monkeypatch.setattr(settings_mod, "get_settings", lambda: SimpleNamespace(is_production_like=False))
    assert session_ctx.is_revoked("any-token") is False


def test_logout_reports_failure_when_revocation_cannot_persist(monkeypatch):
    from app.launch_cache import create_exchange_code
    from app.main import app

    def boom(*_a, **_k):
        raise RuntimeError("db down")

    monkeypatch.setattr(db, "is_session_token_revoked", lambda _h: False)
    client = TestClient(app)
    tok = f"tok-{uuid4().hex}"
    code = create_exchange_code(_ctx(quiz_token=tok), ttl_sec=60)
    assert client.post("/api/v1/auth/exchange", json={"code": code}).status_code == 200

    monkeypatch.setattr(db, "revoke_session_token", boom)
    res = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {tok}"})
    assert res.status_code == 503
    body = res.json()
    assert body["ok"] is False and body["error"]["code"] == "revocation_failed"
    assert tok not in res.text
    # Cookie session is still cleared locally.
    assert client.get("/api/v1/app/session").status_code == 401


def test_unauthenticated_logout_keeps_contract():
    from app.main import app

    res = TestClient(app).post("/api/v1/auth/logout")
    assert res.status_code == 200
    assert res.json()["ok"] is True and res.json()["data"] == {"signed_out": True}


# ---------------------------------------------------------------------------
# DB-backed tests (real Postgres as edvidura_app)
# ---------------------------------------------------------------------------


def _db_required() -> bool:
    return os.getenv("CI", "").lower() in ("1", "true") or os.getenv(
        "REQUIRE_DB", ""
    ).lower() in ("1", "true", "yes")


def _db_ready() -> bool:
    try:
        with db.connect() as conn:
            row = conn.execute(
                "SELECT to_regclass('public.shared_cache') IS NOT NULL AS a,"
                " to_regclass('public.quiz_session_tokens') IS NOT NULL AS b"
            ).fetchone()
        return bool(row and row["a"] and row["b"])
    except Exception:  # noqa: BLE001
        return False


@pytest.fixture(scope="module")
def pg():
    if not _db_ready():
        if _db_required():
            pytest.fail("Postgres not reachable as edvidura_app — revocation tests cannot pass")
        pytest.skip("NOT VERIFIED: Postgres not reachable as edvidura_app (set DATABASE_URL)")
    yield


def _launch(**overrides) -> str:
    """Real launch path: persist context (cache + quiz_session_tokens), return token."""
    from app.quiz_routes import store_quiz_context

    return store_quiz_context(_ctx(**overrides))


def _exchange(client: TestClient, token: str) -> str:
    from app.launch_cache import create_exchange_code
    from app.quiz_routes import load_quiz_context

    code = create_exchange_code(load_quiz_context(token), ttl_sec=60)
    res = client.post("/api/v1/auth/exchange", json={"code": code})
    assert res.status_code == 200
    assert res.json()["data"]["token"] == token
    return token


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _revocation_rows(token: str) -> int:
    key = f"revoked_token:{hashlib.sha256(token.encode()).hexdigest()}"
    with db.connect() as conn:
        return conn.execute(
            "SELECT count(*) AS n FROM shared_cache WHERE cache_key = %s", (key,)
        ).fetchone()["n"]


def _raw_token_persisted_anywhere(token: str) -> bool:
    with db.connect() as conn:
        n = conn.execute(
            "SELECT count(*) AS n FROM shared_cache WHERE cache_key LIKE %s OR payload::text LIKE %s",
            (f"%{token}%", f"%{token}%"),
        ).fetchone()["n"]
    return n > 0


def _other_instance_statuses(tokens: list[str]) -> list[int]:
    """Fresh Python process = app restart / second instance sharing the DB."""
    script = (
        "import json, sys\n"
        "from fastapi.testclient import TestClient\n"
        "from app.main import app\n"
        "c = TestClient(app)\n"
        "out = [c.get('/api/v1/app/session', headers={'Authorization': 'Bearer ' + t}).status_code"
        " for t in json.loads(sys.argv[1])]\n"
        "print('STATUSES=' + json.dumps(out))\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", script, json.dumps(tokens)],
        cwd=ROOT,
        env={**os.environ},
        capture_output=True,
        text=True,
        timeout=180,
    )
    line = next((ln for ln in proc.stdout.splitlines() if ln.startswith("STATUSES=")), None)
    assert line, f"second instance failed (exit {proc.returncode}): {proc.stderr[-800:]}"
    return json.loads(line.split("=", 1)[1])


def test_db_logout_revokes_exact_bearer_token(pg):
    from app.main import app

    victim = TestClient(app)
    token = _exchange(victim, _launch())
    attacker = TestClient(app)  # copied bearer only, no cookie

    assert attacker.get("/api/v1/app/session", headers=_bearer(token)).status_code == 200
    assert victim.get("/api/v1/app/session").status_code == 200  # cookie works

    res = victim.post("/api/v1/auth/logout", headers=_bearer(token))
    assert res.status_code == 200
    assert res.json()["ok"] is True and res.json()["data"]["signed_out"] is True

    denied = attacker.get("/api/v1/app/session", headers=_bearer(token))
    assert denied.status_code == 401
    assert denied.json()["error"]["code"] == "auth_required"
    assert token not in denied.text
    assert attacker.get("/api/v1/app/session", headers={"X-EdVidura-Token": token}).status_code == 401
    assert victim.get("/api/v1/app/session").status_code == 401  # cookie cleared

    assert _revocation_rows(token) == 1
    assert not _raw_token_persisted_anywhere(token)
    assert db.get_quiz_context(token) is None


def test_db_copied_cookie_rejected_after_logout(pg):
    from app.main import app

    victim = TestClient(app)
    token = _exchange(victim, _launch())
    stolen = dict(victim.cookies)
    assert stolen, "exchange must set the session cookie"

    assert victim.post("/api/v1/auth/logout").status_code == 200  # cookie-only logout

    replay = TestClient(app, cookies=stolen)
    assert replay.get("/api/v1/app/session").status_code == 401
    assert TestClient(app).get("/api/v1/app/session", headers=_bearer(token)).status_code == 401


def test_db_double_logout_is_safe(pg):
    from app.main import app

    victim = TestClient(app)
    token = _exchange(victim, _launch())
    for _ in range(3):
        res = victim.post("/api/v1/auth/logout", headers=_bearer(token))
        assert res.status_code == 200 and res.json()["data"]["signed_out"] is True
    assert _revocation_rows(token) == 1
    assert TestClient(app).get("/api/v1/app/session", headers=_bearer(token)).status_code == 401


def test_db_junk_bearer_on_logout_not_recorded(pg):
    from app.main import app

    junk = f"junk-{uuid4().hex}"
    res = TestClient(app).post("/api/v1/auth/logout", headers=_bearer(junk))
    assert res.status_code == 200
    assert _revocation_rows(junk) == 0


def test_db_other_users_and_tenants_unaffected(pg):
    from app.main import app

    a = TestClient(app)
    token_a = _exchange(a, _launch())
    token_a2 = _launch()  # same tenant, different learner
    token_b = _launch(tenant_id=TENANT_B, tenant_slug="lakeside")

    assert a.post("/api/v1/auth/logout", headers=_bearer(token_a)).status_code == 200

    other = TestClient(app)
    assert other.get("/api/v1/app/session", headers=_bearer(token_a)).status_code == 401
    ok_a2 = other.get("/api/v1/app/session", headers=_bearer(token_a2))
    ok_b = other.get("/api/v1/app/session", headers=_bearer(token_b))
    assert ok_a2.status_code == 200 and ok_a2.json()["data"]["tenant_id"] == TENANT_A
    assert ok_b.status_code == 200 and ok_b.json()["data"]["tenant_id"] == TENANT_B


def test_db_revocation_survives_restart_and_other_instances(pg):
    from app.main import app

    victim = TestClient(app)
    revoked = _exchange(victim, _launch())
    live = _launch(tenant_id=TENANT_B, tenant_slug="lakeside")
    assert victim.post("/api/v1/auth/logout", headers=_bearer(revoked)).status_code == 200

    assert _other_instance_statuses([revoked, live]) == [401, 200]


def test_db_logout_on_other_instance_revokes_here(pg):
    """Token warmed in this process's L1 cache; logout happens in another process."""
    from app.main import app

    token = _launch()
    here = TestClient(app)
    assert here.get("/api/v1/app/session", headers=_bearer(token)).status_code == 200

    script = (
        "import sys\n"
        "from fastapi.testclient import TestClient\n"
        "from app.main import app\n"
        "r = TestClient(app).post('/api/v1/auth/logout', headers={'Authorization': 'Bearer ' + sys.argv[1]})\n"
        "print('STATUS=%s' % r.status_code)\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", script, token], cwd=ROOT, env={**os.environ},
        capture_output=True, text=True, timeout=180,
    )
    assert "STATUS=200" in proc.stdout, proc.stderr[-800:]
    assert here.get("/api/v1/app/session", headers=_bearer(token)).status_code == 401


def test_db_expired_invalid_malformed_tokens_rejected(pg):
    from app.main import app
    from app.quiz_routes import store_quiz_context

    expired = store_quiz_context(_ctx(), ttl_sec=1)
    time.sleep(1.5)
    c = TestClient(app)
    for bad in (expired, "not-a-token", "Bearer", "x" * 4096, "' OR 1=1 --"):
        r = c.get("/api/v1/app/session", headers=_bearer(bad))
        assert r.status_code == 401, bad[:20]
    assert c.get("/api/v1/app/session", headers={"Authorization": "Basic abc"}).status_code == 401
    assert c.get("/api/v1/app/session").status_code == 401


def test_db_role_protection_intact(pg):
    from app.main import app

    learner = _launch()
    teacher = _launch(roles="Instructor", is_instructor=True, subject=f"teacher-{uuid4().hex[:6]}")
    c = TestClient(app)
    assert c.get("/api/v1/app/quiz/bank", headers=_bearer(learner)).status_code == 403
    assert c.get("/api/v1/app/quiz/bank", headers=_bearer(teacher)).status_code == 200

    assert c.post("/api/v1/auth/logout", headers=_bearer(teacher)).status_code == 200
    assert c.get("/api/v1/app/quiz/bank", headers=_bearer(teacher)).status_code == 401
    assert c.get("/api/v1/app/quiz/bank", headers=_bearer(learner)).status_code == 403
