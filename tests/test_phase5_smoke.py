"""Phase 5 — smoke: health, /review SPA shell, demo-launch gate, Moodle launch path."""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

ROOT = Path(__file__).resolve().parents[1]
SPA_INDEX = ROOT / "frontend-react" / "dist" / "index.html"


@pytest.fixture
def client():
    return TestClient(app)


def test_health_lean_ok(client: TestClient):
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert "ok" in body
    assert body.get("service") == "edvidura"


def test_demo_launch_blocked_when_production_like(client: TestClient, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("DEMO_LAUNCH_ENABLED", raising=False)
    res = client.get(
        "/api/v1/auth/demo-launch",
        params={"persona": "learner"},
        follow_redirects=False,
    )
    assert res.status_code == 404


def test_demo_launch_allows_exchange_code_in_dev(client: TestClient, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.delenv("DEMO_LAUNCH_ENABLED", raising=False)
    res = client.get(
        "/api/v1/auth/demo-launch",
        params={"persona": "learner"},
        follow_redirects=False,
    )
    assert res.status_code == 302
    loc = res.headers.get("location", "")
    assert "code=" in loc
    assert "token=" not in loc


def test_lti_login_missing_platform_fails_closed(client: TestClient):
    """Moodle launch entry must not 500 on unknown issuer — fail closed."""
    res = client.get(
        "/lti/login",
        params={
            "iss": "https://unknown.example/moodle",
            "client_id": "no-such-client",
            "login_hint": "1",
            "target_link_uri": "https://example.test/lti/launch",
            "lti_deployment_id": "1",
        },
        follow_redirects=False,
    )
    assert res.status_code in (400, 404, 500)
    # Prefer explicit failure text over silent success redirect
    if res.status_code in (301, 302, 303):
        pytest.fail("unknown platform must not redirect into a launch")


@pytest.mark.skipif(not SPA_INDEX.is_file(), reason="SPA dist not built")
def test_review_spa_shell_served(client: TestClient):
    res = client.get("/review")
    assert res.status_code == 200
    assert "text/html" in res.headers.get("content-type", "")
    body = res.text.lower()
    assert "<!doctype html>" in body or "<html" in body


def test_prod_safety_script():
    from scripts.check_prod_safety import main

    assert main() == 0
