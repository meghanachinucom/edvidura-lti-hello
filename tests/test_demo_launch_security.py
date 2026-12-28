"""P0 demo-launch authorization — school-admin must not mint without access code."""
from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("ENVIRONMENT", "development")
os.environ.setdefault("ADMIN_API_KEY", "test-admin-key-for-guards")
os.environ.setdefault("SESSION_SECRET", "dev-only-change-me")


@pytest.fixture()
def client():
    from app.main import app

    return TestClient(app)


def _claims_from_redirect(client: TestClient, location: str) -> dict:
    from urllib.parse import parse_qs, urlparse

    from app.launch_cache import redeem_exchange_code

    qs = parse_qs(urlparse(location).query)
    code = (qs.get("code") or [None])[0]
    assert code
    ctx = redeem_exchange_code(code)
    assert ctx is not None
    return ctx


def test_demo_launch_unset_flag_production_like_404(client, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "demo")
    monkeypatch.delenv("DEMO_LAUNCH_ENABLED", raising=False)
    r = client.get(
        "/api/v1/auth/demo-launch",
        params={"persona": "learner"},
        follow_redirects=False,
    )
    assert r.status_code == 404


def test_demo_launch_flag_zero_production_like_404(client, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "demo")
    monkeypatch.setenv("DEMO_LAUNCH_ENABLED", "0")
    r = client.get(
        "/api/v1/auth/demo-launch",
        params={"persona": "learner"},
        follow_redirects=False,
    )
    assert r.status_code == 404


def test_admin_get_always_404_even_when_enabled(client, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "demo")
    monkeypatch.setenv("DEMO_LAUNCH_ENABLED", "1")
    monkeypatch.delenv("DEMO_ACCESS_CODE", raising=False)
    for persona in ("admin", "school_admin", "alex"):
        r = client.get(
            "/api/v1/auth/demo-launch",
            params={"persona": persona},
            follow_redirects=False,
        )
        assert r.status_code == 404, persona


def test_admin_post_without_code_denied(client, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "demo")
    monkeypatch.setenv("DEMO_LAUNCH_ENABLED", "1")
    monkeypatch.delenv("DEMO_ACCESS_CODE", raising=False)
    r = client.post(
        "/api/v1/auth/demo-launch",
        json={"persona": "admin"},
        follow_redirects=False,
    )
    assert r.status_code == 404


def test_admin_post_wrong_code_denied(client, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "demo")
    monkeypatch.setenv("DEMO_LAUNCH_ENABLED", "1")
    monkeypatch.setenv("DEMO_ACCESS_CODE", "correct-horse-battery-staple-demo")
    r = client.post(
        "/api/v1/auth/demo-launch",
        json={"persona": "admin", "access_code": "wrong-code"},
        follow_redirects=False,
    )
    assert r.status_code == 404
    assert "correct-horse" not in (r.text or "")
    assert "access_code" not in (r.text or "").lower()


def test_admin_post_valid_code_mints_school_admin_only(client, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "demo")
    monkeypatch.setenv("DEMO_LAUNCH_ENABLED", "1")
    secret = "correct-horse-battery-staple-demo"
    monkeypatch.setenv("DEMO_ACCESS_CODE", secret)
    r = client.post(
        "/api/v1/auth/demo-launch",
        json={"persona": "admin", "access_code": secret},
        follow_redirects=False,
    )
    assert r.status_code == 302
    loc = r.headers["location"]
    assert "token=" not in loc
    assert secret not in loc
    ctx = _claims_from_redirect(client, loc)
    assert ctx.get("is_school_admin") is True
    assert ctx.get("is_instructor") is False
    assert str(ctx.get("tenant_id", "")).startswith("aaaaaaaa")
    assert secret not in str(ctx)


def test_learner_cannot_escalate_to_admin(client, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "demo")
    monkeypatch.setenv("DEMO_LAUNCH_ENABLED", "1")
    monkeypatch.setenv("DEMO_ACCESS_CODE", "correct-horse-battery-staple-demo")
    r = client.get(
        "/api/v1/auth/demo-launch",
        params={
            "persona": "learner",
            "is_school_admin": "true",
            "roles": "Administrator",
            "tenant_id": "ffffffff-ffff-ffff-ffff-ffffffffffff",
        },
        follow_redirects=False,
    )
    assert r.status_code == 302
    ctx = _claims_from_redirect(client, r.headers["location"])
    assert ctx.get("is_school_admin") is False
    assert ctx.get("is_instructor") is False
    assert "Learner" in str(ctx.get("roles"))
    assert str(ctx["tenant_id"]).startswith("aaaaaaaa")


def test_instructor_cannot_escalate_to_admin(client, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "demo")
    monkeypatch.setenv("DEMO_LAUNCH_ENABLED", "1")
    r = client.post(
        "/api/v1/auth/demo-launch",
        json={
            "persona": "instructor",
            "access_code": "anything",
            "is_school_admin": True,
            "tenant_id": "ffffffff-ffff-ffff-ffff-ffffffffffff",
        },
        follow_redirects=False,
    )
    assert r.status_code == 302
    ctx = _claims_from_redirect(client, r.headers["location"])
    assert ctx.get("is_school_admin") is False
    assert ctx.get("is_instructor") is True
    assert str(ctx["tenant_id"]).startswith("aaaaaaaa")


def test_ops_persona_denied(client, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "demo")
    monkeypatch.setenv("DEMO_LAUNCH_ENABLED", "1")
    monkeypatch.setenv("DEMO_ACCESS_CODE", "correct-horse-battery-staple-demo")
    r = client.get(
        "/api/v1/auth/demo-launch",
        params={"persona": "ops"},
        follow_redirects=False,
    )
    assert r.status_code == 400
    r2 = client.post(
        "/api/v1/auth/demo-launch",
        json={"persona": "ops", "access_code": "correct-horse-battery-staple-demo"},
        follow_redirects=False,
    )
    assert r2.status_code == 400


def test_open_redirect_sanitized(client, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.delenv("DEMO_LAUNCH_ENABLED", raising=False)
    r = client.get(
        "/api/v1/auth/demo-launch",
        params={"persona": "learner", "next": "//evil.example/phish"},
        follow_redirects=False,
    )
    assert r.status_code == 302
    loc = r.headers["location"]
    assert "evil.example" not in loc
    assert loc.startswith("/home")


def test_missing_access_code_env_fail_closed(client, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "demo")
    monkeypatch.setenv("DEMO_LAUNCH_ENABLED", "1")
    monkeypatch.delenv("DEMO_ACCESS_CODE", raising=False)
    r = client.post(
        "/api/v1/auth/demo-launch",
        json={"persona": "admin", "access_code": "guess"},
        follow_redirects=False,
    )
    assert r.status_code == 404
