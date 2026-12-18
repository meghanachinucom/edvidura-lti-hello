"""Phase 10 — C1/C2 enterprise router auth + credential signing fail-closed."""
from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.credentials import minter as minter_mod
from app.modules.events import firehose as firehose_mod
from app.modules.workforce import apprenticeship as ojt_mod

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
    is_school_admin: bool = False,
) -> dict[str, str]:
    tok = f"tok-p10-{subject}-{tenant_id[:8]}"
    SESSION_REGISTRY[tok] = {
        "tenant_id": tenant_id,
        "subject": subject,
        "learner_name": subject,
        "is_instructor": is_instructor,
        "is_school_admin": is_school_admin,
        "class_id": "c1111111-1111-1111-1111-111111111111",
        "quiz_token": tok,
        "lti_context_id": "ctx-1",
    }
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(autouse=True)
def _mocks(monkeypatch):
    SESSION_REGISTRY.clear()
    minter_mod._CREDENTIALS_STORE.clear()
    firehose_mod._EVENT_STREAM.clear()
    ojt_mod._IN_MEMORY_FILINGS.clear()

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
    monkeypatch.setenv("CREDENTIAL_SIGNING_SECRET", "unit-test-credential-signing-secret")
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("SESSION_SECRET", "ci-session-secret-not-for-prod-32chars")
    # Clear settings cache if present
    from app import settings as settings_mod

    if hasattr(settings_mod, "_cached"):
        settings_mod._cached = None  # type: ignore[attr-defined]
    get_settings = getattr(settings_mod, "get_settings", None)
    if get_settings and hasattr(get_settings, "cache_clear"):
        get_settings.cache_clear()


# --- C1: anonymous / unauthorized / authorized ---


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("GET", "/api/v1/events/stream", None),
        ("POST", "/api/v1/events/ingest", {"event_type": "x", "object_id": "o"}),
        ("POST", "/api/v1/credentials/mint", {"recipient_id": "6"}),
        ("GET", "/api/v1/workforce/apprenticeship/status", None),
        (
            "POST",
            "/api/v1/workforce/apprenticeship/generate-filing",
            {
                "apprentice_id": "p-1",
                "on_the_job_hours": 50,
                "classroom_hours": 10,
                "period_start": "2026-01-01",
                "period_end": "2026-06-30",
            },
        ),
        ("GET", "/api/v1/app/tutor/skill-tree", None),
        ("GET", "/api/v1/app/voice/languages", None),
    ],
)
def test_enterprise_anonymous_denied(client: TestClient, method: str, path: str, body):
    if method == "GET":
        res = client.get(path)
    else:
        res = client.post(path, json=body or {})
    assert res.status_code == 401, res.text


def test_learner_cannot_mint_or_ingest(client: TestClient):
    h = _headers(subject="learner-1", is_instructor=False)
    mint = client.post(
        "/api/v1/credentials/mint",
        headers=h,
        json={"recipient_id": "6", "recipient_name": "L"},
    )
    assert mint.status_code == 403, mint.text
    ingest = client.post(
        "/api/v1/events/ingest",
        headers=h,
        json={"event_type": "quiz_done", "object_id": "quiz:1"},
    )
    assert ingest.status_code == 403, ingest.text
    status = client.get("/api/v1/workforce/apprenticeship/status", headers=h)
    assert status.status_code == 403, status.text


def test_staff_can_mint_ingest_and_stream(client: TestClient):
    h = _headers(subject="teacher-1", is_instructor=True)
    mint = client.post(
        "/api/v1/credentials/mint",
        headers=h,
        json={"recipient_id": "6", "recipient_name": "Alice"},
    )
    assert mint.status_code == 200, mint.text
    body = mint.json()
    assert body["ok"] is True
    assert body["credential"]["tenant_id"] == TENANT_A
    cid = body["credential"]["credential_id"]

    ingest = client.post(
        "/api/v1/events/ingest",
        headers=h,
        json={"event_type": "quiz_done", "object_id": "quiz:1"},
    )
    assert ingest.status_code == 200, ingest.text

    stream = client.get("/api/v1/events/stream", headers=h)
    assert stream.status_code == 200, stream.text
    assert stream.json()["returned"] >= 1
    assert all(e["tenant_id"] == TENANT_A for e in stream.json()["events"])

    verify = client.get(f"/api/v1/credentials/verify/{cid}", headers=h)
    assert verify.status_code == 200, verify.text
    assert verify.json()["valid"] is True


def test_cross_tenant_credential_and_events_isolated(client: TestClient):
    ha = _headers(subject="teacher-a", tenant_id=TENANT_A, is_instructor=True)
    hb = _headers(subject="teacher-b", tenant_id=TENANT_B, is_instructor=True)

    mint = client.post(
        "/api/v1/credentials/mint",
        headers=ha,
        json={"recipient_id": "6", "recipient_name": "Alice"},
    )
    cid = mint.json()["credential"]["credential_id"]

    # Tenant B cannot verify Tenant A credential
    verify_b = client.get(f"/api/v1/credentials/verify/{cid}", headers=hb)
    assert verify_b.status_code == 200
    assert verify_b.json()["valid"] is False

    client.post(
        "/api/v1/events/ingest",
        headers=ha,
        json={"event_type": "a_only", "object_id": "o1"},
    )
    stream_b = client.get("/api/v1/events/stream", headers=hb)
    assert stream_b.status_code == 200
    assert stream_b.json()["total_stream_events"] == 0


def test_write_without_auth_rejected(client: TestClient):
    res = client.post(
        "/api/v1/workforce/apprenticeship/generate-filing",
        json={
            "apprentice_id": "p-1",
            "on_the_job_hours": 50,
            "classroom_hours": 10,
            "period_start": "2026-01-01",
            "period_end": "2026-06-30",
            "tenant_id": TENANT_B,  # attacker-supplied — must not matter; still 401
        },
    )
    assert res.status_code == 401


def test_filing_ignores_client_tenant_and_scopes_status(client: TestClient):
    ha = _headers(subject="teacher-a", tenant_id=TENANT_A, is_instructor=True)
    hb = _headers(subject="teacher-b", tenant_id=TENANT_B, is_instructor=True)
    res = client.post(
        "/api/v1/workforce/apprenticeship/generate-filing",
        headers=ha,
        json={
            "apprentice_id": "p-rajesh",
            "on_the_job_hours": 50,
            "classroom_hours": 10,
            "period_start": "2026-01-01",
            "period_end": "2026-06-30",
            "tenant_id": TENANT_B,  # must be ignored
        },
    )
    assert res.status_code == 200, res.text
    assert res.json()["filing"]["tenant_id"] == TENANT_A

    status_b = client.get(
        "/api/v1/workforce/apprenticeship/status",
        headers=hb,
        params={"apprentice_id": "p-rajesh"},
    )
    assert status_b.status_code == 200
    assert status_b.json()["filings"] == []
    assert status_b.json()["total_ojt_hours"] == 0


# --- C2: signing configuration ---


def test_mint_fails_closed_without_secret_in_production(client: TestClient, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("CREDENTIAL_SIGNING_SECRET", raising=False)
    monkeypatch.delenv("RECEIPT_SIGNING_KEY", raising=False)
    monkeypatch.setenv("SESSION_SECRET", "a-very-long-random-session-secret-value")
    monkeypatch.setenv("ADMIN_API_KEY", "a-very-long-random-admin-key-value")
    from app import settings as settings_mod

    get_settings = getattr(settings_mod, "get_settings", None)
    if get_settings and hasattr(get_settings, "cache_clear"):
        get_settings.cache_clear()

    h = _headers(subject="teacher-1", is_instructor=True)
    res = client.post(
        "/api/v1/credentials/mint",
        headers=h,
        json={"recipient_id": "6"},
    )
    assert res.status_code == 503, res.text


def test_mint_fails_closed_with_weak_dev_fallback(client: TestClient, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.delenv("CREDENTIAL_SIGNING_SECRET", raising=False)
    monkeypatch.delenv("RECEIPT_SIGNING_KEY", raising=False)
    monkeypatch.setenv("SESSION_SECRET", "dev-only-change-me")
    from app import settings as settings_mod

    get_settings = getattr(settings_mod, "get_settings", None)
    if get_settings and hasattr(get_settings, "cache_clear"):
        get_settings.cache_clear()

    h = _headers(subject="teacher-1", is_instructor=True)
    res = client.post(
        "/api/v1/credentials/mint",
        headers=h,
        json={"recipient_id": "6"},
    )
    assert res.status_code == 503, res.text


def test_mint_fails_closed_with_short_secret(client: TestClient, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("CREDENTIAL_SIGNING_SECRET", "too-short")
    monkeypatch.delenv("RECEIPT_SIGNING_KEY", raising=False)
    from app import settings as settings_mod

    get_settings = getattr(settings_mod, "get_settings", None)
    if get_settings and hasattr(get_settings, "cache_clear"):
        get_settings.cache_clear()

    h = _headers(subject="teacher-1", is_instructor=True)
    res = client.post(
        "/api/v1/credentials/mint",
        headers=h,
        json={"recipient_id": "6"},
    )
    assert res.status_code == 503, res.text


def test_valid_signing_round_trip(client: TestClient):
    h = _headers(subject="teacher-1", is_instructor=True)
    mint = client.post(
        "/api/v1/credentials/mint",
        headers=h,
        json={"recipient_id": "9", "recipient_name": "Bob", "skills": ["x"]},
    )
    assert mint.status_code == 200
    cid = mint.json()["credential"]["credential_id"]
    digest = mint.json()["credential"]["signature_digest"]
    assert len(digest) == 64
    src = open(minter_mod.__file__, encoding="utf-8").read()
    assert "edvidura-master-credential-authority-2026" not in src
    assert "hmac.new" in src
    assert "compare_digest" in src
    verify = client.get(f"/api/v1/credentials/verify/{cid}", headers=h)
    assert verify.json()["signature_verified"] is True


def test_secret_rotation_invalidates_prior_digest(client: TestClient, monkeypatch):
    h = _headers(subject="teacher-1", is_instructor=True)
    mint = client.post(
        "/api/v1/credentials/mint",
        headers=h,
        json={"recipient_id": "9", "recipient_name": "Bob"},
    )
    assert mint.status_code == 200
    cid = mint.json()["credential"]["credential_id"]

    monkeypatch.setenv(
        "CREDENTIAL_SIGNING_SECRET", "rotated-credential-signing-secret-32b"
    )
    from app import settings as settings_mod

    get_settings = getattr(settings_mod, "get_settings", None)
    if get_settings and hasattr(get_settings, "cache_clear"):
        get_settings.cache_clear()

    verify = client.get(f"/api/v1/credentials/verify/{cid}", headers=h)
    assert verify.status_code == 200
    assert verify.json()["valid"] is False
    assert verify.json()["signature_verified"] is False
