"""Core API envelope, health probe, and demo-launch redirect."""
from __future__ import annotations

from fastapi import HTTPException
from fastapi.testclient import TestClient
from starlette.requests import Request


def _request(path: str) -> Request:
    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"",
            "headers": [],
            "client": ("127.0.0.1", 123),
            "server": ("test", 80),
        }
    )


def test_app_validation_uses_envelope():
    from app.main import app

    client = TestClient(app)
    response = client.post("/api/v1/auth/exchange", json={"code": "short"})
    assert response.status_code == 422
    body = response.json()
    assert body["ok"] is False
    assert body["data"] is None
    assert body["error"]["code"] == "validation_error"
    assert "code" in body["error"]["message"]


def test_non_app_validation_stays_fastapi_shape():
    from app.api.app_client.handlers import request_validation_handler
    from fastapi.exceptions import RequestValidationError

    exc = RequestValidationError(
        [{"loc": ("query", "q"), "msg": "field required", "type": "missing"}]
    )
    response = __import__("asyncio").run(
        request_validation_handler(_request("/ops/login"), exc)
    )
    assert response.status_code == 422
    assert "detail" in response.body.decode()


def test_app_http_exception_uses_envelope():
    import asyncio

    from app.api.app_client.handlers import http_exception_handler

    response = asyncio.run(
        http_exception_handler(
            _request("/api/v1/app/lessons"),
            HTTPException(status_code=404, detail="Lesson not found"),
        )
    )
    body = __import__("json").loads(response.body)
    assert response.status_code == 404
    assert body["ok"] is False
    assert body["error"]["code"] == "not_found"
    assert body["error"]["message"] == "Lesson not found"


def test_app_unhandled_hides_exception_text():
    import asyncio

    from app.api.app_client.handlers import unhandled_exception_handler

    response = asyncio.run(
        unhandled_exception_handler(
            _request("/api/v1/app/home"),
            RuntimeError("db password=secret"),
        )
    )
    body = __import__("json").loads(response.body)
    assert response.status_code == 500
    assert body["error"]["code"] == "internal_error"
    assert "secret" not in response.body.decode()


def test_demo_launch_rejects_open_redirect():
    from app.main import app

    client = TestClient(app)
    response = client.get(
        "/api/v1/auth/demo-launch",
        params={"persona": "learner", "next": "//evil.example/phish"},
        follow_redirects=False,
    )
    assert response.status_code == 302
    location = response.headers["location"]
    assert location.startswith("/home?")
    assert "evil.example" not in location
    assert "code=" in location
    assert "token=" not in location


def test_demo_launch_gated_in_production_like(monkeypatch):
    from app.main import app

    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("DEMO_LAUNCH_ENABLED", raising=False)
    client = TestClient(app)
    response = client.get(
        "/api/v1/auth/demo-launch",
        params={"persona": "learner"},
        follow_redirects=False,
    )
    assert response.status_code == 404


def test_health_uses_ping(monkeypatch):
    from app.main import app
    import app.db as db

    monkeypatch.setattr(db, "ping", lambda: True)
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["db_ok"] is True


def test_openapi_has_unique_operations_and_no_removed_aliases():
    from app.main import app

    # Prefer the generated OpenAPI document over app.routes: newer FastAPI
    # versions nest included routers, so flat route.path inspection is brittle.
    schema = app.openapi()
    methods = {"get", "post", "put", "patch", "delete"}
    paths = schema["paths"]
    operation_ids = [
        operation["operationId"]
        for path_item in paths.values()
        for method, operation in path_item.items()
        if method in methods
    ]

    assert len(operation_ids) == len(set(operation_ids))
    assert (
        "/api/v1/app/manuals/{manual_id}/bookmarks/{bookmark_id}/delete"
        not in paths
    )
    assert "/legacy/ops/dashboard" not in paths
    voice_cleanup = paths.get("/api/v1/app/voice/cleanup")
    assert isinstance(voice_cleanup, dict)
    assert "post" in voice_cleanup
    assert voice_cleanup["post"].get("operationId")
