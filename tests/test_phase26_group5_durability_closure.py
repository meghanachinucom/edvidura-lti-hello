"""Phase 2.6 Group 5 — durability closure + static process-local audit (REQUIRE_DB=1)."""
from __future__ import annotations

import ast
import os
import re
from pathlib import Path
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
from app.modules import process_local_store_registry as registry  # noqa: E402
from app.modules.i18n import gateway as i18n_mod  # noqa: E402
from app.modules.papermorph import service as paper_mod  # noqa: E402
from app.modules.quiz import personalized as quiz_pers  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
APP_ROOT = REPO / "app"
TENANT_A = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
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


@pytest.fixture(scope="module", autouse=True)
def _postgres_available():
    if not _db_reachable():
        if _db_required():
            pytest.fail("Postgres not reachable as edvidura_app — Group 5 cannot pass")
        pytest.skip("Postgres not reachable as edvidura_app")
    with db.connect() as conn:
        for filename in (
            "migration_phase26_group5_durability_closure.sql",
            "migration_phase26_group5_tenant_quiz_settings.sql",
        ):
            mig = conn.execute(
                "SELECT 1 FROM schema_migrations WHERE filename=%s",
                (filename,),
            ).fetchone()
            if mig is None:
                if _db_required():
                    pytest.fail(f"{filename} not applied")
                pytest.skip(f"Group 5 migration not applied: {filename}")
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


def _headers(*, subject: str = "alice", is_instructor: bool = False) -> dict[str, str]:
    tok = f"tok-g5-{subject}-{uuid4().hex[:6]}"
    SESSION_REGISTRY[tok] = {
        "tenant_id": TENANT_A,
        "subject": subject,
        "learner_name": subject,
        "is_instructor": is_instructor,
        "is_school_admin": False,
        "class_id": "c1111111-1111-1111-1111-111111111111",
        "quiz_token": tok,
        "lti_context_id": "ctx-g5",
    }
    return {"Authorization": f"Bearer {tok}"}


def _discover_process_local_names() -> set[str]:
    """AST-scan app/ for module-level Assign targets matching SCAN_NAME_RE."""
    pat = re.compile(registry.SCAN_NAME_RE)
    found: set[str] = set()
    for path in APP_ROOT.rglob("*.py"):
        if "pycache" in path.parts:
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except SyntaxError:
            continue
        rel = path.relative_to(REPO).with_suffix("").as_posix().replace("/", ".")
        for node in tree.body:
            targets: list[ast.AST] = []
            if isinstance(node, ast.Assign):
                targets.extend(node.targets)
            elif isinstance(node, ast.AnnAssign) and node.target is not None:
                targets.append(node.target)
            for t in targets:
                if isinstance(t, ast.Name) and pat.search(t.id):
                    found.add(f"{rel}:{t.id}")
    return found


def test_g5_static_process_local_classification_audit():
    discovered = _discover_process_local_names()
    unclassified = sorted(discovered - set(registry.CLASSIFICATIONS))
    assert not unclassified, (
        "Unclassified process-local stores discovered — add entries to "
        "app/modules/process_local_store_registry.py:\n"
        + "\n".join(unclassified)
    )
    stale = sorted(set(registry.CLASSIFICATIONS) - discovered)
    # Allow stale only for names that may be imported aliases; warn via assert empty.
    # Keep strict: registry must match live names.
    assert not stale, (
        "Registry lists stores no longer present at module scope:\n"
        + "\n".join(stale)
    )


def test_g5_rls_and_app_role():
    with db.connect() as conn:
        role = conn.execute(
            "SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname='edvidura_app'"
        ).fetchone()
        assert role["rolsuper"] is False
        assert role["rolbypassrls"] is False
        # Tenant business tables from prior groups still FORCE RLS
        for table in (
            "proctoring_incidents",
            "academic_credit_ledger",
            "mastery_paths",
            "raw_event_stream",
        ):
            row = conn.execute(
                """
                SELECT c.relrowsecurity, c.relforcerowsecurity
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname='public' AND c.relname=%s
                """,
                (table,),
            ).fetchone()
            assert row["relrowsecurity"] and row["relforcerowsecurity"], table


def test_i18n_seed_and_durable_cache(client):
    h = _headers()
    # Seed hit (immutable catalogue)
    res = client.post(
        "/api/v1/i18n/translate",
        headers=h,
        json={"text": "Guided Mastery Tutor", "target_locale": "hi"},
    )
    assert res.status_code == 200
    assert res.json()["cache_hit"] is True
    assert "प्रवीणता" in res.json()["translated_text"]

    # Durable miss → store then hit
    phrase = f"Unique phrase {uuid4().hex}"
    miss = client.post(
        "/api/v1/i18n/translate",
        headers=h,
        json={"text": phrase, "target_locale": "hi"},
    )
    assert miss.status_code == 200
    assert miss.json()["cache_hit"] is False
    source_hash = miss.json()["source_hash"]
    # Clear process memory — durable path must still hit DB
    i18n_mod._TRANSLATION_CACHE.clear()
    hit = client.post(
        "/api/v1/i18n/translate",
        headers=h,
        json={"text": phrase, "target_locale": "hi"},
    )
    assert hit.status_code == 200
    assert hit.json()["cache_hit"] is True
    assert hit.json()["source_hash"] == source_hash
    with db.connect() as conn:
        row = conn.execute(
            """
            SELECT translated_text FROM translation_cache
            WHERE source_hash=%s AND target_locale='hi'
            """,
            (source_hash,),
        ).fetchone()
    assert row is not None


def test_i18n_production_db_down_fail_closed(client, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("ADMIN_API_KEY", "a-very-long-random-admin-key-value")
    monkeypatch.setenv("SESSION_SECRET", "a-very-long-random-session-secret-value")
    monkeypatch.setattr(persist, "durable_available", lambda: False)
    before = {k: dict(v) for k, v in i18n_mod._TRANSLATION_CACHE.items()}
    h = _headers()
    # Seed still served from immutable catalogue without mutating memory
    seed = client.post(
        "/api/v1/i18n/translate",
        headers=h,
        json={"text": "Guided Mastery Tutor", "target_locale": "hi"},
    )
    assert seed.status_code == 200
    # Non-seed requires durable → 503; memory unchanged
    miss = client.post(
        "/api/v1/i18n/translate",
        headers=h,
        json={"text": f"prod-miss-{uuid4().hex}", "target_locale": "hi"},
    )
    assert miss.status_code == 503
    assert i18n_mod._TRANSLATION_CACHE == before


def test_papermorph_job_state_durable_restart():
    slug = f"g5-{uuid4().hex[:10]}"
    before = dict(paper_mod._JOBS)
    paper_mod._write_state(slug, "running", "")
    paper_mod._JOBS.clear()
    assert paper_mod._video_state(slug) == "running"
    paper_mod._write_state(slug, "error", "boom")
    paper_mod._JOBS.clear()
    assert paper_mod._job_error(slug) == "boom"
    # No silent memory mutation on durable path
    assert slug not in paper_mod._JOBS
    assert paper_mod._JOBS == {}
    _ = before


def test_papermorph_production_db_down(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setattr(persist, "durable_available", lambda: False)
    before = dict(paper_mod._JOBS)
    with pytest.raises(Exception) as exc:
        paper_mod._write_state(f"x-{uuid4().hex[:6]}", "running", "")
    # AppApiError 503
    err = exc.value
    status = getattr(err, "status_code", None)
    assert status == 503
    assert paper_mod._JOBS == before


def test_production_boot_rejects_ephemeral_opt_in(monkeypatch):
    from dataclasses import replace
    from pathlib import Path

    from app.security_boot import assert_safe_for_environment
    from app.settings import get_settings

    monkeypatch.setenv("ENTERPRISE_EPHEMERAL_BF_ENABLED", "1")
    s = get_settings()
    okish = replace(
        s,
        environment="production",
        session_secret="a-very-long-random-session-secret-value",
        admin_api_key="a-very-long-random-admin-key-value",
        app_base_url="https://edvidura.example",
        keycloak_enabled=False,
    )
    key_path = Path("keys/private.key")
    if key_path.exists():
        okish = replace(okish, private_key_pem_env="", private_key_path=key_path)
    with pytest.raises(RuntimeError) as exc:
        assert_safe_for_environment(okish)
    assert "ENTERPRISE_EPHEMERAL_BF_ENABLED" in str(exc.value)


def test_demo_seeds_disabled_in_production(monkeypatch):
    from dataclasses import replace

    from app.api.enterprise_auth import demo_seeds_enabled
    from app import settings as settings_mod

    live = settings_mod.get_settings()
    monkeypatch.setattr(
        settings_mod, "get_settings", lambda: replace(live, environment="production")
    )
    assert demo_seeds_enabled() is False


def test_g5_no_tenant_override_on_i18n(client):
    # Client tenant_id field is ignored; content-addressed success still works
    res = client.post(
        "/api/v1/i18n/translate",
        headers=_headers(),
        json={
            "text": "Living Interactive Textbooks",
            "target_locale": "te",
            "tenant_id": "ffffffff-ffff-ffff-ffff-ffffffffffff",
        },
    )
    assert res.status_code == 200
    assert res.json()["ok"] is True


def test_tenant_quiz_settings_durable_restart_and_rls():
    tid = TENANT_A
    quiz_pers._EPHEMERAL_QUIZ_SETTINGS.clear()
    quiz_pers.set_tenant_quiz_settings(
        tid, difficulty="core", complexity="analyze"
    )
    n = quiz_pers.set_max_attempts(tid, 7)
    assert n == 7
    # Clear process memory — durable path must still serve DB
    quiz_pers._EPHEMERAL_QUIZ_SETTINGS.clear()
    settings = quiz_pers.get_tenant_quiz_settings(tid)
    assert settings == {"difficulty": "core", "complexity": "analyze"}
    assert quiz_pers.get_max_attempts(tid) == 7
    assert tid not in quiz_pers._EPHEMERAL_QUIZ_SETTINGS

    with db.connect() as conn:
        row = conn.execute(
            """
            SELECT c.relrowsecurity, c.relforcerowsecurity
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname='public' AND c.relname='tenant_quiz_settings'
            """
        ).fetchone()
        assert row["relrowsecurity"] and row["relforcerowsecurity"]
        # Cross-tenant: unset app.tenant_id → FORCE RLS hides rows from app role
        conn.execute("RESET app.tenant_id")
        leaked = conn.execute(
            "SELECT count(*) AS n FROM tenant_quiz_settings WHERE tenant_id=%s::uuid",
            (tid,),
        ).fetchone()
        assert int(leaked["n"]) == 0


def test_tenant_quiz_settings_cross_tenant_isolation():
    tid_a = TENANT_A
    tid_b = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
    quiz_pers.set_tenant_quiz_settings(
        tid_a, difficulty="foundational", complexity="recall"
    )
    quiz_pers.set_max_attempts(tid_a, 5)
    # Tenant B defaults must not see Tenant A prefs (RLS + separate PK)
    settings_b = quiz_pers.get_tenant_quiz_settings(tid_b)
    assert settings_b["difficulty"] == "auto"
    assert quiz_pers.get_max_attempts(tid_b) == quiz_pers.DEFAULT_MAX_ATTEMPTS
    # Tenant A still intact
    assert quiz_pers.get_tenant_quiz_settings(tid_a)["difficulty"] == "foundational"
    assert quiz_pers.get_max_attempts(tid_a) == 5


def test_tenant_quiz_settings_production_db_down_no_memory(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setattr(persist, "durable_available", lambda: False)
    before = dict(quiz_pers._EPHEMERAL_QUIZ_SETTINGS)
    with pytest.raises(Exception) as exc:
        quiz_pers.set_tenant_quiz_settings(
            TENANT_A, difficulty="challenge", complexity="apply"
        )
    assert getattr(exc.value, "status_code", None) == 503
    assert quiz_pers._EPHEMERAL_QUIZ_SETTINGS == before
    with pytest.raises(Exception) as exc2:
        quiz_pers.get_max_attempts(TENANT_A)
    assert getattr(exc2.value, "status_code", None) == 503


def test_tenant_quiz_settings_not_written_to_launch_cache():
    from app.launch_cache import LAUNCH_CACHE

    key = quiz_pers.tenant_quiz_difficulty_key(TENANT_A)
    # Clear any legacy cache entry
    LAUNCH_CACHE.set(key, None, exp=1)
    quiz_pers.set_tenant_quiz_settings(
        TENANT_A, difficulty="core", complexity="apply"
    )
    assert LAUNCH_CACHE.get(key) is None
