"""Hygiene tests for /api/v1/app/files* and practice-journey GET routes.

Both groups had no frontend literal / pytest literal coverage in the API audit
(docs/API_CLEANUP_REPORT.md). Module layer is stubbed; these tests lock the HTTP
contract: auth, role gates, envelope shape and error mapping.
"""
from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules import practice_journey as pj_mod
from app.modules import xapi as xapi_mod

SESSION_REGISTRY: dict[str, dict[str, Any]] = {}
TENANT = "11111111-1111-1111-1111-111111111111"


@pytest.fixture
def client():
    return TestClient(app)


def _headers(subject: str, *, staff: bool = False) -> dict[str, str]:
    tok = f"tok-p6-{subject}"
    SESSION_REGISTRY[tok] = {
        "tenant_id": TENANT,
        "subject": subject,
        "learner_name": subject,
        "is_instructor": staff,
        "is_school_admin": False,
        "quiz_token": tok,
        "lti_context_id": "ctx-1",
    }
    return {"Authorization": f"Bearer {tok}"}


def _learner() -> dict[str, str]:
    return _headers("learner-6")


def _staff() -> dict[str, str]:
    return _headers("teacher-3", staff=True)


@pytest.fixture(autouse=True)
def _mocks(monkeypatch):
    SESSION_REGISTRY.clear()
    from app import quiz_routes
    from app.api.app_client import auth as app_auth

    def _resolve(request=None, token=None):
        return SESSION_REGISTRY.get(token) if token else None

    monkeypatch.setattr(app_auth, "resolve_quiz_session", _resolve)
    monkeypatch.setattr(app_auth, "load_quiz_context", lambda tok: SESSION_REGISTRY.get(tok))
    monkeypatch.setattr(quiz_routes, "resolve_quiz_session", _resolve)
    monkeypatch.setattr(quiz_routes, "load_quiz_context", lambda tok: SESSION_REGISTRY.get(tok))


# ---------------------------------------------------------------- files


def test_files_require_auth(client: TestClient):
    for method, path in (
        ("GET", "/api/v1/app/files/f1"),
        ("GET", "/api/v1/app/files/f1/meta"),
        ("GET", "/api/v1/app/files/f1/stream"),
        ("POST", "/api/v1/app/files"),
    ):
        res = client.request(method, path)
        assert res.status_code in (401, 403), (method, path)


def test_file_json_ok_and_scoped_to_session_subject(client: TestClient, monkeypatch):
    seen: dict[str, Any] = {}

    def _fetch(tenant_id, file_id, *, subject=""):
        seen.update(tenant_id=str(tenant_id), file_id=file_id, subject=subject)
        return {"id": file_id, "json": {"k": 1}}

    monkeypatch.setattr(xapi_mod, "fetch_json_file", _fetch)
    res = client.get("/api/v1/app/files/f1", headers=_learner())
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True and body["data"]["id"] == "f1"
    assert seen == {"tenant_id": TENANT, "file_id": "f1", "subject": "learner-6"}


def test_file_json_not_found_and_not_json(client: TestClient, monkeypatch):
    def _missing(*a, **k):
        raise LookupError("file not found")

    monkeypatch.setattr(xapi_mod, "fetch_json_file", _missing)
    res = client.get("/api/v1/app/files/nope", headers=_learner())
    assert res.status_code == 404
    assert res.json()["ok"] is False

    def _binary(*a, **k):
        raise ValueError("not a JSON file")

    monkeypatch.setattr(xapi_mod, "fetch_json_file", _binary)
    res = client.get("/api/v1/app/files/bin", headers=_learner())
    assert res.status_code == 406


def test_file_meta_ok_and_404(client: TestClient, monkeypatch):
    monkeypatch.setattr(
        xapi_mod, "file_meta", lambda tid, fid, *, subject="": {"id": fid, "filename": "a.json"}
    )
    res = client.get("/api/v1/app/files/f1/meta", headers=_learner())
    assert res.status_code == 200
    assert res.json()["data"]["filename"] == "a.json"

    def _missing(*a, **k):
        raise LookupError("missing")

    monkeypatch.setattr(xapi_mod, "file_meta", _missing)
    assert client.get("/api/v1/app/files/x/meta", headers=_learner()).status_code == 404


def test_file_stream_returns_bytes_and_headers(client: TestClient, monkeypatch):
    monkeypatch.setattr(
        xapi_mod,
        "stream_file",
        lambda tid, fid, *, subject="": (b"hello", "text/plain", "hello.txt"),
    )
    res = client.get("/api/v1/app/files/f1/stream", headers=_learner())
    assert res.status_code == 200
    assert res.content == b"hello"
    assert res.headers["content-type"].startswith("text/plain")
    assert 'filename="hello.txt"' in res.headers["content-disposition"]


def test_file_stream_404(client: TestClient, monkeypatch):
    def _missing(*a, **k):
        raise LookupError("missing")

    monkeypatch.setattr(xapi_mod, "stream_file", _missing)
    assert client.get("/api/v1/app/files/x/stream", headers=_learner()).status_code == 404


def test_file_upload_staff_only(client: TestClient, monkeypatch):
    monkeypatch.setattr(
        xapi_mod, "put_file", lambda tid, **k: {"id": "new", "filename": k["filename"]}
    )
    payload = {"filename": "a.json", "json_body": {"a": 1}}
    assert client.post("/api/v1/app/files", headers=_learner(), json=payload).status_code == 403
    res = client.post("/api/v1/app/files", headers=_staff(), json=payload)
    assert res.status_code == 201
    assert res.json()["data"]["filename"] == "a.json"


def test_file_upload_invalid_base64_is_400(client: TestClient, monkeypatch):
    def _bad(_):
        raise ValueError("bad")

    monkeypatch.setattr(xapi_mod, "decode_base64_body", _bad)
    res = client.post(
        "/api/v1/app/files",
        headers=_staff(),
        json={"filename": "a.bin", "base64": "!!!"},
    )
    assert res.status_code == 400
    assert res.json()["ok"] is False


# ------------------------------------------------------ practice-journey


def test_pj_gets_require_auth(client: TestClient):
    for path in (
        "/api/v1/app/practice-journey/tasks",
        "/api/v1/app/practice-journey/learner",
        "/api/v1/app/practice-journey/queue",
        "/api/v1/app/practice-journey/journey",
        "/api/v1/app/practice-journey/evidence",
        "/api/v1/app/practice-journey/readiness",
    ):
        assert client.get(path).status_code in (401, 403), path


def test_pj_tasks_envelope(client: TestClient, monkeypatch):
    monkeypatch.setattr(pj_mod, "list_tasks", lambda scenario="welding": [{"id": "t1"}])
    res = client.get("/api/v1/app/practice-journey/tasks", headers=_learner())
    assert res.status_code == 200
    assert res.json()["data"]["tasks"] == [{"id": "t1"}]


def test_pj_queue_staff_only(client: TestClient, monkeypatch):
    seen: dict[str, Any] = {}

    def _queue(tid, *, include_pretend=False):
        seen["include_pretend"] = include_pretend
        return [{"id": "e1"}]

    monkeypatch.setattr(pj_mod, "list_queue", _queue)
    path = "/api/v1/app/practice-journey/queue"
    assert client.get(path, headers=_learner()).status_code == 403
    res = client.get(path, params={"include_pretend": "true"}, headers=_staff())
    assert res.status_code == 200
    assert res.json()["data"]["queue"] == [{"id": "e1"}]
    assert seen["include_pretend"] is True


def test_pj_journey_binds_learner_to_session_subject(client: TestClient, monkeypatch):
    seen: dict[str, Any] = {}

    def _journey(tid, sub):
        seen["subject"] = sub
        return [{"cell": "c1"}]

    monkeypatch.setattr(pj_mod, "journey_for_subject", _journey)
    path = "/api/v1/app/practice-journey/journey"
    res = client.get(path, headers=_learner())
    assert res.status_code == 200
    assert res.json()["data"]["subject"] == "learner-6"
    assert seen["subject"] == "learner-6"
    # Learner cannot read someone else's journey; staff can.
    assert client.get(path, params={"subject": "other"}, headers=_learner()).status_code == 403
    assert client.get(path, params={"subject": "other"}, headers=_staff()).status_code == 200
    assert seen["subject"] == "other"


def test_pj_evidence_learner_never_sees_pretend(client: TestClient, monkeypatch):
    calls: list[dict[str, Any]] = []

    def _evidence(tid, *, subject=None, include_pretend=False):
        calls.append({"subject": subject, "include_pretend": include_pretend})
        return []

    monkeypatch.setattr(pj_mod, "list_evidence", _evidence)
    path = "/api/v1/app/practice-journey/evidence"
    assert client.get(path, params={"include_pretend": "true"}, headers=_learner()).status_code == 200
    assert calls[-1] == {"subject": "learner-6", "include_pretend": False}
    assert client.get(path, params={"include_pretend": "true"}, headers=_staff()).status_code == 200
    assert calls[-1] == {"subject": None, "include_pretend": True}
    assert client.get(path, params={"subject": "other"}, headers=_learner()).status_code == 403


def test_pj_readiness_idor_and_envelope(client: TestClient, monkeypatch):
    monkeypatch.setattr(pj_mod, "readiness_report", lambda tid, sub: {"subject": sub, "ready": False})
    path = "/api/v1/app/practice-journey/readiness"
    res = client.get(path, headers=_learner())
    assert res.status_code == 200
    assert res.json()["data"]["readiness"]["subject"] == "learner-6"
    assert client.get(path, params={"subject": "other"}, headers=_learner()).status_code == 403
    assert client.get(path, params={"subject": "other"}, headers=_staff()).status_code == 200
