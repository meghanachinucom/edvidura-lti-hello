"""Authenticated TestClient helper for enterprise/Lego suite tests."""
from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from app.main import app

SESSION_REGISTRY: dict[str, dict[str, Any]] = {}
_STAFF_TOKEN = "tok-enterprise-suite-staff"
_TENANT = "11111111-1111-1111-1111-111111111111"


def install_auth_mocks(monkeypatch) -> None:
    SESSION_REGISTRY.clear()
    SESSION_REGISTRY[_STAFF_TOKEN] = {
        "tenant_id": _TENANT,
        "subject": "teacher-suite",
        "learner_name": "Suite Teacher",
        "is_instructor": True,
        "is_school_admin": False,
        "class_id": "c1111111-1111-1111-1111-111111111111",
        "quiz_token": _STAFF_TOKEN,
        "lti_context_id": "ctx-suite",
    }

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


def staff_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {_STAFF_TOKEN}"}


class AuthedClient:
    """Forwards get/post/put/delete/patch with staff Authorization by default."""

    def __init__(self) -> None:
        self._raw = TestClient(app)

    def _merge(self, headers: dict[str, str] | None) -> dict[str, str]:
        merged = dict(staff_headers())
        if headers:
            merged.update(headers)
        return merged

    def get(self, url, **kwargs):
        kwargs["headers"] = self._merge(kwargs.pop("headers", None))
        return self._raw.get(url, **kwargs)

    def post(self, url, **kwargs):
        kwargs["headers"] = self._merge(kwargs.pop("headers", None))
        return self._raw.post(url, **kwargs)

    def put(self, url, **kwargs):
        kwargs["headers"] = self._merge(kwargs.pop("headers", None))
        return self._raw.put(url, **kwargs)

    def patch(self, url, **kwargs):
        kwargs["headers"] = self._merge(kwargs.pop("headers", None))
        return self._raw.patch(url, **kwargs)

    def delete(self, url, **kwargs):
        kwargs["headers"] = self._merge(kwargs.pop("headers", None))
        return self._raw.delete(url, **kwargs)
