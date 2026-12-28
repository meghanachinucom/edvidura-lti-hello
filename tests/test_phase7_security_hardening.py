"""Phase 7 — platform security hardening (body caps, CSRF origin guard, webhooks, headers)."""
from __future__ import annotations

import asyncio
import dataclasses

import pytest
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.csrf_guard import CsrfOriginGuardMiddleware
from app.request_limits import BodySizeLimitMiddleware
from app.settings import get_settings

# ------------------------------------------------------------------ helpers


class Item(BaseModel):
    text: str


def _body_app(max_json: int = 1000, max_upload: int = 2000) -> FastAPI:
    app = FastAPI()
    app.add_middleware(
        BodySizeLimitMiddleware, max_json_bytes=max_json, max_upload_bytes=max_upload
    )

    @app.post("/json")
    def _json(item: Item):
        return {"n": len(item.text)}

    @app.post("/upload")
    async def _upload(file: UploadFile = File(...)):
        return {"n": len(await file.read())}

    @app.post("/form")
    async def _form(request: Request):
        form = await request.form()
        return {"keys": sorted(form.keys())}

    @app.get("/ping")
    def _ping():
        return {"ok": True}

    return app


def _csrf_app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(CsrfOriginGuardMiddleware)

    @app.post("/write")
    def _write():
        return {"ok": True}

    @app.post("/lti/launch")
    def _launch():
        return {"ok": True}

    @app.post("/webhooks/etims")
    def _hook():
        return {"ok": True}

    @app.get("/read")
    def _read():
        return {"ok": True}

    return app


# ------------------------------------------------------------- body limits


def test_json_body_over_limit_is_413_via_content_length():
    client = TestClient(_body_app())
    res = client.post("/json", json={"text": "x" * 2000})
    assert res.status_code == 413
    assert res.json()["error"]["code"] == "payload_too_large"
    assert client.post("/json", json={"text": "ok"}).status_code == 200


def test_multipart_uses_the_larger_upload_limit():
    client = TestClient(_body_app())
    small = client.post("/upload", files={"file": ("a.bin", b"a" * 1500)})
    assert small.status_code == 200 and small.json()["n"] == 1500
    big = client.post("/upload", files={"file": ("a.bin", b"a" * 4000)})
    assert big.status_code == 413


def test_form_route_reading_request_form_directly_is_capped():
    client = TestClient(_body_app())
    res = client.post("/form", files={"f": ("a.bin", b"a" * 4000)})
    assert res.status_code == 413


def test_safe_methods_are_not_limited():
    assert TestClient(_body_app()).get("/ping").status_code == 200


def test_streamed_body_without_content_length_is_capped():
    """Chunked / lying Content-Length: cap is enforced while the body streams."""
    reached_end = False

    async def inner(scope, receive, send):
        nonlocal reached_end
        while True:
            msg = await receive()
            if not msg.get("more_body"):
                break
        reached_end = True

    mw = BodySizeLimitMiddleware(inner, max_json_bytes=100, max_upload_bytes=100)
    chunks = [
        {"type": "http.request", "body": b"x" * 60, "more_body": True},
        {"type": "http.request", "body": b"x" * 60, "more_body": True},
        {"type": "http.request", "body": b"", "more_body": False},
    ]

    async def receive():
        return chunks.pop(0)

    async def send(_msg):  # pragma: no cover - never reached
        pass

    scope = {
        "type": "http",
        "method": "POST",
        "headers": [(b"content-type", b"application/json")],
    }
    with pytest.raises(HTTPException) as exc:
        asyncio.run(mw(scope, receive, send))
    assert exc.value.status_code == 413
    assert reached_end is False


# --------------------------------------------------------------- CSRF guard

_COOKIE = {"Cookie": "session=abc123"}


def test_cross_site_post_with_session_cookie_is_blocked():
    client = TestClient(_csrf_app())
    res = client.post("/write", headers={**_COOKIE, "Origin": "https://evil.example"})
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "csrf_origin"


def test_same_origin_post_with_session_cookie_is_allowed():
    client = TestClient(_csrf_app())
    res = client.post("/write", headers={**_COOKIE, "Origin": "http://testserver"})
    assert res.status_code == 200


def test_null_origin_is_blocked():
    client = TestClient(_csrf_app())
    assert client.post("/write", headers={**_COOKIE, "Origin": "null"}).status_code == 403


def test_untrusted_origin_is_not_rescued_by_trusted_referer():
    client = TestClient(_csrf_app())
    res = client.post(
        "/write",
        headers={
            **_COOKIE,
            "Origin": "https://evil.example",
            "Referer": "http://testserver/page",
        },
    )
    assert res.status_code == 403


def test_referer_is_used_when_origin_absent():
    client = TestClient(_csrf_app())
    bad = client.post("/write", headers={**_COOKIE, "Referer": "https://evil.example/x"})
    good = client.post("/write", headers={**_COOKIE, "Referer": "http://testserver/x"})
    assert bad.status_code == 403
    assert good.status_code == 200


@pytest.mark.parametrize(
    "headers",
    [
        {"Origin": "https://evil.example"},  # no session cookie -> nothing ambient to abuse
        {**_COOKIE, "Origin": "https://evil.example", "Authorization": "Bearer t"},
        {**_COOKIE, "Origin": "https://evil.example", "X-Admin-Key": "k"},
        {**_COOKIE, "Origin": "https://evil.example", "X-EdVidura-Token": "t"},
        dict(_COOKIE),  # no Origin/Referer at all (non-browser client)
    ],
)
def test_non_ambient_or_non_browser_requests_pass(headers):
    assert TestClient(_csrf_app()).post("/write", headers=headers).status_code == 200


def test_lms_and_webhook_endpoints_are_exempt():
    client = TestClient(_csrf_app())
    h = {**_COOKIE, "Origin": "https://moodle.example"}
    assert client.post("/lti/launch", headers=h).status_code == 200
    assert client.post("/webhooks/etims", headers=h).status_code == 200


def test_get_requests_are_never_blocked():
    client = TestClient(_csrf_app())
    assert client.get("/read", headers={**_COOKIE, "Origin": "https://evil.example"}).status_code == 200


def test_csrf_trusted_origins_env(monkeypatch):
    monkeypatch.setenv("CSRF_TRUSTED_ORIGINS", "https://portal.school.edu, https://other.test")
    client = TestClient(_csrf_app())
    ok = client.post("/write", headers={**_COOKIE, "Origin": "https://portal.school.edu"})
    assert ok.status_code == 200


def test_real_app_blocks_cross_site_cookie_post():
    from app.main import app

    client = TestClient(app)
    body = {"code": "x" * 20}
    blocked = client.post(
        "/api/v1/auth/exchange",
        json=body,
        headers={**_COOKIE, "Origin": "https://evil.example"},
    )
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "csrf_origin"
    passed = client.post(
        "/api/v1/auth/exchange",
        json=body,
        headers={**_COOKIE, "Origin": "http://testserver"},
    )
    assert passed.status_code == 401  # reached the handler: invalid code


# ------------------------------------------------------------ ETIMS webhook


def _prod_settings(**over):
    return dataclasses.replace(get_settings(), environment="production", **over)


def test_etims_signature_fails_closed_in_production_without_secret(monkeypatch):
    from app.modules.manuals import etims as etims_mod

    monkeypatch.setattr(etims_mod, "get_settings", lambda: _prod_settings(etims_webhook_secret=""))
    assert etims_mod.verify_etims_signature(b"{}", None) is False
    assert etims_mod.verify_etims_signature(b"{}", "sha256=abc") is False


def test_etims_signature_dev_without_secret_still_allows_unsigned(monkeypatch):
    from app.modules.manuals import etims as etims_mod

    dev = dataclasses.replace(get_settings(), environment="development", etims_webhook_secret="")
    monkeypatch.setattr(etims_mod, "get_settings", lambda: dev)
    assert etims_mod.verify_etims_signature(b"{}", None) is True
    assert etims_mod.verify_etims_signature(b"{}", "deadbeef") is False


def test_etims_webhook_503_in_production_without_secret(monkeypatch):
    from app.api import etims_webhook
    from app.main import app

    monkeypatch.setattr(
        etims_webhook, "get_settings", lambda: _prod_settings(etims_webhook_secret="")
    )
    res = TestClient(app).post("/webhooks/etims", content=b"{}")
    assert res.status_code == 503


def test_etims_webhook_rejects_bad_signature_when_secret_set(monkeypatch):
    from app.api import etims_webhook
    from app.main import app

    monkeypatch.setattr(
        etims_webhook,
        "get_settings",
        lambda: _prod_settings(etims_webhook_secret="s3cret-s3cret-s3cret"),
    )
    res = TestClient(app).post(
        "/webhooks/etims", content=b"{}", headers={"X-EdVidura-Signature": "sha256=bad"}
    )
    assert res.status_code == 401


# -------------------------------------------------------- security headers


def _headers_app(monkeypatch, *, env: str, base_url: str) -> TestClient:
    from app import security_headers

    cfg = dataclasses.replace(get_settings(), environment=env, app_base_url=base_url)
    monkeypatch.setattr(security_headers, "get_settings", lambda: cfg)
    app = FastAPI()
    app.add_middleware(security_headers.SecurityHeadersMiddleware)

    @app.get("/x")
    def _x():
        return {"ok": True}

    return TestClient(app)


def test_hsts_only_on_https_production(monkeypatch):
    prod = _headers_app(monkeypatch, env="production", base_url="https://app.example.com")
    assert "max-age=" in prod.get("/x").headers["strict-transport-security"]
    dev = _headers_app(monkeypatch, env="development", base_url="http://localhost:8000")
    assert "strict-transport-security" not in dev.get("/x").headers
    http_prod = _headers_app(monkeypatch, env="production", base_url="http://edvidura.internal")
    assert "strict-transport-security" not in http_prod.get("/x").headers


def test_baseline_headers_present(monkeypatch):
    res = _headers_app(monkeypatch, env="development", base_url="http://localhost:8000").get("/x")
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-permitted-cross-domain-policies"] == "none"
    assert "content-security-policy" not in res.headers  # default keeps Moodle embeds working


def test_frame_ancestors_opt_in(monkeypatch):
    monkeypatch.setenv("FRAME_ANCESTORS", "'self' https://moodle.school.edu")
    res = _headers_app(monkeypatch, env="development", base_url="http://localhost:8000").get("/x")
    assert res.headers["content-security-policy"] == (
        "frame-ancestors 'self' https://moodle.school.edu"
    )


# ------------------------------------------------------------- rate limiting


def test_credential_endpoints_have_tight_limits():
    from app.rate_limit import RateLimitMiddleware

    mw = RateLimitMiddleware(lambda *a, **k: None)
    assert mw._match("/api/v1/ops/login") == (10, 60)
    assert mw._match("/api/v1/auth/exchange") == (20, 60)
    assert mw._match("/api/v1/auth/demo-launch") == (20, 60)
    # Generic limits still apply elsewhere.
    assert mw._match("/api/v1/app/home") == (120, 60)


def test_rate_limit_local_store_is_pruned(monkeypatch):
    from app import rate_limit
    from app.rate_limit import RateLimitMiddleware

    monkeypatch.setattr(rate_limit, "_LOCAL_KEY_CAP", 50)
    mw = RateLimitMiddleware(lambda *a, **k: None, cache=_BrokenCache())
    for i in range(200):
        mw._allow(f"rl:test:{i}", 5, 60, now=1000.0)
    assert len(mw._local) == 200  # fresh keys are kept (still inside the window)
    mw._allow("rl:test:new", 5, 60, now=1000.0 + 10_000)  # everything else is stale
    assert len(mw._local) <= 2


class _BrokenCache:
    def get(self, key):
        raise RuntimeError("cache down")

    def set(self, key, value, exp=None):
        raise RuntimeError("cache down")


# ------------------------------------------------------------------ boot


def test_boot_rejects_default_keycloak_secret_in_production():
    from app.security_boot import assert_safe_for_environment

    cfg = dataclasses.replace(
        get_settings(),
        environment="production",
        session_secret="a-very-long-random-session-secret-value",
        admin_api_key="a-very-long-random-admin-key-value",
        app_base_url="https://app.example.com",
        keycloak_enabled=True,
        keycloak_client_secret="edvidura-api-dev-secret",
    )
    with pytest.raises(RuntimeError) as exc:
        assert_safe_for_environment(cfg)
    assert "KEYCLOAK_CLIENT_SECRET" in str(exc.value)


def test_posture_warns_on_https_with_dev_environment():
    from app.security_boot import security_posture_warnings

    cfg = dataclasses.replace(
        get_settings(),
        environment="development",
        app_base_url="https://edvidura.example.com",
        airgap=False,
    )
    warnings = security_posture_warnings(cfg)
    assert any("ENVIRONMENT=production" in w for w in warnings)


def test_posture_warns_on_demo_launch_in_production(monkeypatch):
    from app.security_boot import security_posture_warnings

    monkeypatch.setenv("DEMO_LAUNCH_ENABLED", "1")
    warnings = security_posture_warnings(_prod_settings(etims_webhook_secret=""))
    assert any("DEMO_LAUNCH_ENABLED" in w for w in warnings)
    assert any("ETIMS_WEBHOOK_SECRET" in w for w in warnings)


# ------------------------------------------------- authenticated uploads

_TENANT_A = "11111111-1111-1111-1111-111111111111"
_TENANT_B = "22222222-2222-2222-2222-222222222222"


@pytest.fixture
def upload_env(monkeypatch, tmp_path):
    from app import quiz_routes, upload_routes
    from app.api.app_client import auth as app_auth

    registry = {
        "tok-a": {"tenant_id": _TENANT_A, "subject": "s1", "quiz_token": "tok-a"},
        "tok-b": {"tenant_id": _TENANT_B, "subject": "s2", "quiz_token": "tok-b"},
    }

    def _resolve(request=None, token=None):
        return registry.get(token) if token else None

    for mod in (app_auth, quiz_routes):
        monkeypatch.setattr(mod, "resolve_quiz_session", _resolve)
        monkeypatch.setattr(mod, "load_quiz_context", lambda tok: registry.get(tok))
    monkeypatch.setattr(upload_routes, "UPLOAD_ROOT", tmp_path)
    (tmp_path / _TENANT_A).mkdir()
    (tmp_path / _TENANT_A / "reels").mkdir()
    (tmp_path / _TENANT_A / "doc.pdf").write_bytes(b"%PDF-1.4 tenant-a")
    (tmp_path / _TENANT_A / "reels" / "clip.mp4").write_bytes(b"\x00" * 128)
    (tmp_path / _TENANT_A / "evil.html").write_text("<script>alert(1)</script>")
    (tmp_path / "secret.pdf").write_bytes(b"outside the tenant dir")
    from app.main import app

    return TestClient(app)


def _url(tenant: str, rel: str) -> str:
    return f"/static/uploads/{tenant}/{rel}"


def test_upload_requires_login(upload_env):
    res = upload_env.get(_url(_TENANT_A, "doc.pdf"))
    assert res.status_code == 401


def test_upload_served_to_same_tenant_with_safe_headers(upload_env):
    res = upload_env.get(_url(_TENANT_A, "doc.pdf"), headers={"Authorization": "Bearer tok-a"})
    assert res.status_code == 200
    assert res.content == b"%PDF-1.4 tenant-a"
    assert res.headers["content-type"] == "application/pdf"
    assert res.headers["x-content-type-options"] == "nosniff"
    nested = upload_env.get(
        _url(_TENANT_A, "reels/clip.mp4"), headers={"Authorization": "Bearer tok-a"}
    )
    assert nested.status_code == 200 and nested.headers["content-type"] == "video/mp4"


def test_upload_not_visible_to_other_tenant(upload_env):
    res = upload_env.get(_url(_TENANT_A, "doc.pdf"), headers={"Authorization": "Bearer tok-b"})
    assert res.status_code == 404


def test_upload_ops_principal_may_read(upload_env):
    key = get_settings().admin_api_key
    res = upload_env.get(_url(_TENANT_A, "doc.pdf"), headers={"X-Admin-Key": key})
    assert res.status_code == 200


def test_upload_rejects_active_content_types(upload_env):
    res = upload_env.get(_url(_TENANT_A, "evil.html"), headers={"Authorization": "Bearer tok-a"})
    assert res.status_code == 404


def test_upload_blocks_path_traversal_and_bad_tenant(upload_env):
    h = {"Authorization": "Bearer tok-a"}
    assert upload_env.get(_url(_TENANT_A, "%2e%2e/secret.pdf"), headers=h).status_code == 404
    assert upload_env.get(_url("not-a-uuid", "doc.pdf"), headers=h).status_code == 404


def test_other_static_assets_remain_public(upload_env):
    assert upload_env.get("/static/requirements-board.html").status_code == 200


# --------------------------------------------- environment fail-closed


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("production", "production"),
        ("prod", "production"),
        ("staging", "staging"),
        ("development", "development"),
        ("dev", "development"),
        ("demo", "demo"),  # Safe Demo: its own production-like environment
        ("", "development"),
        ("prodution", "production"),  # typo must fail closed
        ("live", "production"),
    ],
)
def test_environment_parsing_fails_closed(monkeypatch, raw, expected):
    monkeypatch.setenv("ENVIRONMENT", raw)
    assert get_settings().environment == expected
