"""EdVidura LTI Hello — FastAPI multi-tenant Moodle LTI 1.3 spike."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
)
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from starlette.middleware.sessions import SessionMiddleware

from app import db
from app.api.app_client import AppApiError
from app.api.app_client.envelope import fail as app_fail
from app.api.app_client.handlers import (
    http_exception_handler,
    request_validation_handler,
    unhandled_exception_handler,
)
from app.api.router_registry import register_routers
from app.logconfig import configure_logging
from app.logging_middleware import StructuredLoggingMiddleware
from app.openapi_docs import install_custom_openapi, openapi_docs_enabled
from app.settings import get_settings
from app.security_boot import (
    assert_safe_for_environment,
    require_dev_tools,
    security_posture_warnings,
)
from app.monitoring import init_monitoring
from app.rate_limit import RateLimitMiddleware
from app.csrf_guard import CsrfOriginGuardMiddleware
from app.request_limits import BodySizeLimitMiddleware
from app.security_headers import SecurityHeadersMiddleware

configure_logging()
init_monitoring()
logger = logging.getLogger("edvidura.boot")

_boot = get_settings()
assert_safe_for_environment(_boot)
for _warning in security_posture_warnings(_boot):
    logger.warning("security posture: %s", _warning)
_docs_on = openapi_docs_enabled(_boot)


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    try:
        from app.auto_bootstrap import ensure_cloud_database_bootstrapped

        ensure_cloud_database_bootstrapped()
    except Exception:
        logger.exception("database bootstrap failed")
    yield


app = FastAPI(
    title="EdVidura",
    description=(
        "Multi-tenant LTI 1.3 learning platform. "
        "App API for web + mobile: /api/v1/app (see docs/MOBILE_API.md)."
    ),
    version="0.8.0",
    lifespan=_lifespan,
    docs_url="/docs" if _docs_on else None,
    redoc_url="/redoc" if _docs_on else None,
    openapi_url="/openapi.json" if _docs_on else None,
)
install_custom_openapi(app)


@app.exception_handler(AppApiError)
async def _app_api_error_handler(_request: Request, exc: AppApiError):
    return app_fail(
        exc.message,
        code=exc.code,
        status_code=exc.status_code,
        details=exc.details,
    )


app.add_exception_handler(RequestValidationError, request_validation_handler)
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)


register_routers(app)

_STATIC = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(_STATIC)), name="static")

_STUDIO_BOOKS = Path(__file__).resolve().parents[1] / "papermorph-src" / "site"
if _STUDIO_BOOKS.is_dir():
    app.mount("/studio-books", StaticFiles(directory=str(_STUDIO_BOOKS)), name="studio_books")

_SPA_DIST = Path(__file__).resolve().parents[1] / "frontend-react" / "dist"
if (_SPA_DIST / "index.html").is_file():
    app.mount("/app", StaticFiles(directory=str(_SPA_DIST), html=True), name="spa")
    if (_SPA_DIST / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=str(_SPA_DIST / "assets")), name="spa_assets")


@app.get("/requirements-board")
def requirements_board():
    """Public interactive requirements status board (phone / tablet / desktop)."""
    path = _STATIC / "requirements-board.html"
    return FileResponse(path, media_type="text/html; charset=utf-8")


@app.get("/session-today")
def session_today_deck():
    """Public slide deck for the 26 Sep 2026 working session."""
    path = _STATIC / "session-today.html"
    return FileResponse(path, media_type="text/html; charset=utf-8")


@app.get("/product")
def product_marketing():
    """Public black-and-white marketing / selling page."""
    path = _STATIC / "marketing" / "index.html"
    return FileResponse(path, media_type="text/html; charset=utf-8")

# Innermost first: body cap -> origin guard -> rate limit -> headers -> logging -> session.
app.add_middleware(BodySizeLimitMiddleware)
app.add_middleware(CsrfOriginGuardMiddleware)
app.add_middleware(
    RateLimitMiddleware,
    enabled=_boot.rate_limit_enabled,
)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(StructuredLoggingMiddleware)
app.add_middleware(
    SessionMiddleware,
    secret_key=_boot.session_secret,
    same_site="none" if _boot.app_base_url.startswith("https") else "lax",
    https_only=_boot.app_base_url.startswith("https"),
)

# Added last so it wraps outbound responses (SPA on Vite :3000 in development).
if not _boot.is_production_like:
    from fastapi.middleware.cors import CORSMiddleware

    _spa_origins = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]
    extra = (_boot.frontend_origin or "").rstrip("/")
    if extra and extra not in _spa_origins:
        _spa_origins.append(extra)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_spa_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


@app.middleware("http")
async def _spa_prefers_over_legacy_html(request: Request, call_next):
    """Serve React index for SPA page paths so Jinja /teacher/* no longer wins."""
    if request.method == "GET" and prefer_spa_over_legacy_html(request.url.path):
        return FileResponse(
            _SPA_DIST / "index.html", media_type="text/html; charset=utf-8"
        )
    return await call_next(request)


@app.get("/health")
def health(detail: int = 0):
    """Public probe: lean JSON. Rich fields only outside production/staging."""
    platforms = 0
    db_ok = False
    db_error = ""
    cache_backend = "unknown"
    try:
        from app.launch_cache import LAUNCH_CACHE

        cache_backend = getattr(LAUNCH_CACHE, "backend", type(LAUNCH_CACHE).__name__)
    except Exception:  # noqa: BLE001
        cache_backend = "error"
    try:
        db_ok = db.ping()
    except Exception as exc:  # noqa: BLE001
        db_ok = False
        db_error = str(exc)

    # Never honor ?detail=1 in production/staging — avoid env/integration leaks.
    show_detail = not _boot.is_production_like
    if show_detail and db_ok:
        try:
            platforms = len(db.fetch_all_active_platforms())
        except Exception as exc:  # noqa: BLE001
            db_error = db_error or str(exc)

    lean = {
        "ok": db_ok,
        "service": "edvidura",
        "version": app.version,
        "db_ok": db_ok,
    }
    if not show_detail:
        return lean

    out = {
        **lean,
        "environment": _boot.environment,
        "platforms": platforms,
        "cache_backend": cache_backend,
        "rate_limit": _boot.rate_limit_enabled,
        "integrations": {
            "xapi_lrs_configured": bool(
                getattr(_boot, "xapi_lrs_endpoint", "")
                and getattr(_boot, "xapi_lrs_key", "")
                and getattr(_boot, "xapi_lrs_secret", "")
            ),
            "metabase_url_set": bool(getattr(_boot, "metabase_url", "")),
            "metabase_embed_ready": bool(
                getattr(_boot, "metabase_url", "")
                and getattr(_boot, "metabase_secret_key", "")
                and int(getattr(_boot, "metabase_embed_dashboard_id", 0) or 0) > 0
            ),
            "airgap": bool(getattr(_boot, "airgap", False)),
        },
    }
    if db_error:
        out["db_error"] = db_error
    return out


@app.get("/ready")
def ready():
    """Readiness probe: 503 until the database answers (for proxies/load balancers)."""
    try:
        db_ok = bool(db.ping())
    except Exception:  # noqa: BLE001
        db_ok = False
    return JSONResponse({"ok": db_ok, "db_ok": db_ok}, status_code=200 if db_ok else 503)


def _spa_ready() -> bool:
    return (_SPA_DIST / "index.html").is_file()


def _legacy_html_shell_enabled() -> bool:
    """Opt-in Jinja teacher/learn/admin pages. Default off when SPA dist is present."""
    import os

    return os.getenv("LEGACY_HTML_SHELL", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


# Non-HTML FastAPI handlers that share an SPA client root (must not be overridden).
_SPA_BACKEND_ONLY_SUFFIXES = (".json", ".csv", ".md", ".pdf")
_SPA_BACKEND_ONLY_MARKERS = (
    "/epub-files/",
    "/discussions",
    "/learn/coach/shortcuts",
    # GET must answer 405 (logout is POST-only); the SPA has no such page.
    "/ops/logout",
    # Operator and onboarding forms are server-rendered. Serving the SPA here
    # reloads /ops/login forever and hides the onboarding wizard.
    "/ops/login",
    "/onboard",
)


def _spa_backend_only_path(path: str) -> bool:
    p = (path or "").split("?", 1)[0].lower()
    if any(p.endswith(suf) for suf in _SPA_BACKEND_ONLY_SUFFIXES):
        return True
    if any(marker in p for marker in _SPA_BACKEND_ONLY_MARKERS):
        return True
    # Sandboxed EPUB wrapper and signed session-less reader must stay server-rendered.
    if p.startswith(("/manuals/", "/read/manuals/")) and p.rstrip("/") not in ("/manuals", "/read/manuals"):
        return True
    return False


def prefer_spa_over_legacy_html(path: str) -> bool:
    """When SPA is built, browser page GETs should hit React — not Jinja shell routes.

    Legacy HTML remains available with ``LEGACY_HTML_SHELL=1``. Export/JSON/epub
    paths under the same prefixes stay on FastAPI.
    """
    if not _spa_ready() or _legacy_html_shell_enabled():
        return False
    full = (path or "").lstrip("/")
    root = full.split("/", 1)[0] if full else ""
    if root not in _SPA_CLIENT_ROOTS:
        return False
    if full.startswith(("api/", "lti/", "static/", "assets/")):
        return False
    if _spa_backend_only_path("/" + full):
        return False
    return True


def _landing_page(request: Request) -> HTMLResponse:
    from fastapi.templating import Jinja2Templates

    settings = get_settings()
    templates = Jinja2Templates(
        directory=str(Path(__file__).resolve().parents[1] / "templates")
    )
    from app.modules.identity import keycloak_enabled

    return templates.TemplateResponse(
        request,
        "landing.html",
        {
            "base": settings.app_base_url,
            "keycloak_enabled": keycloak_enabled(),
            "metabase_url": settings.metabase_url or "",
        },
    )


@app.get("/demo")
def public_classroom_demo():
    """Optional marketing landing → SPA. Off by default on production-like/demo.

    Enable only with ``DEMO_PUBLIC_LANDING=1``. Seed/KPI fallbacks remain off in
    production builds (``VITE_SEED_FALLBACKS=false``).
    """
    import os

    landing_on = os.getenv("DEMO_PUBLIC_LANDING", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    if _boot.is_production_like and not landing_on:
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    if _spa_ready():
        return RedirectResponse("/app/?demo=1", status_code=302)
    origin = (_boot.frontend_origin or "http://127.0.0.1:3000").rstrip("/")
    return RedirectResponse(f"{origin}/?demo=1", status_code=302)


@app.get("/welcome", response_class=HTMLResponse)
def product_welcome(request: Request):
    return _landing_page(request)


@app.get("/favicon.ico")
def favicon():
    for candidate in (_SPA_DIST / "favicon.ico", _STATIC / "favicon.ico"):
        if candidate.is_file():
            return FileResponse(candidate, media_type="image/x-icon")
    return Response(status_code=204)


@app.get("/favicon.svg")
def favicon_svg():
    for candidate in (_SPA_DIST / "favicon.svg", _STATIC / "favicon.svg"):
        if candidate.is_file():
            return FileResponse(candidate, media_type="image/svg+xml")
    return Response(status_code=204)


@app.get("/api/v1/blocks/catalog")
def get_blocks_catalog():
    """Live Lego catalog + Wave A/B/C blocks + dynamic capabilities for auto-rendering."""
    from app.modules.tenancy import list_blocks, list_presets, list_build_queue
    return {
        "ok": True,
        "blocks": list_blocks(),
        "presets": list_presets(),
        "build_queue": list_build_queue(),
    }


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    if _spa_ready():
        return FileResponse(_SPA_DIST / "index.html", media_type="text/html; charset=utf-8")
    return _landing_page(request)


@app.get("/.well-known/jwks.json")
def jwks():
    from pylti1p3.exception import LtiException
    from app.tenancy import build_tool_conf_from_db

    try:
        tool_conf = build_tool_conf_from_db(require_platforms=False)
        return JSONResponse(tool_conf.get_jwks())
    except LtiException as exc:
        return JSONResponse({"error": str(exc)}, status_code=500)


@app.get("/dev/tenancy/cross-check")
def tenancy_cross_check(request: Request):
    """Dev-only: prove Tenant A cannot see Tenant B launch_events under RLS."""
    require_dev_tools(request)
    from app.tenancy_isolation import prove_launch_events_isolation

    try:
        result = prove_launch_events_isolation()
        if not result["ok"]:
            return JSONResponse(result, status_code=500)
        return result
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(
            {"ok": False, "error": str(exc)},
            status_code=500,
        )


@app.post("/dev/outbox/drain/{tenant_id}")
def outbox_drain(tenant_id: UUID, request: Request):
    """Mark pending outbox events published for one tenant (local sink)."""
    require_dev_tools(request)
    from app.modules.events import drain_tenant

    try:
        result = drain_tenant(tenant_id, limit=100)
        return {"ok": True, **result}
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"ok": False, "error": str(exc)}, status_code=500)


@app.get("/dev/outbox/pending/{tenant_id}")
def outbox_pending(tenant_id: UUID, request: Request):
    require_dev_tools(request)
    from app.modules.events import list_pending_for_tenant

    rows = list_pending_for_tenant(tenant_id, limit=50)
    return {
        "ok": True,
        "count": len(rows),
        "events": [
            {
                "event_id": str(r["event_id"]),
                "event_type": r["event_type"],
                "subject": r.get("subject"),
                "created_at": r["created_at"].isoformat() if r.get("created_at") else None,
            }
            for r in rows
        ],
    }


@app.get("/dev/xapi/statements/{tenant_id}")
def xapi_statements(tenant_id: UUID, request: Request, tier: str | None = None):
    """List recent xAPI statements for a tenant (ops auth)."""
    require_dev_tools(request)
    from app.modules.xapi import list_statements

    try:
        rows = list_statements(tenant_id, limit=50, tier=tier)
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"ok": False, "error": str(exc)}, status_code=500)
    return {
        "ok": True,
        "count": len(rows),
        "statements": [
            {
                "statement_id": str(r["statement_id"]),
                "verb_id": r["verb_id"],
                "actor_sub": r.get("actor_sub"),
                "object_id": r.get("object_id"),
                "tier": r.get("tier"),
                "sent_to_lrs": r.get("sent_to_lrs"),
                "lrs_error": r.get("lrs_error"),
                "lrs_attempts": r.get("lrs_attempts"),
                "attempt_id": str(r["attempt_id"]) if r.get("attempt_id") else None,
                "created_at": r["created_at"].isoformat()
                if r.get("created_at")
                else None,
                "statement": r.get("statement"),
            }
            for r in rows
        ],
    }


@app.post("/dev/xapi/retry-lrs/{tenant_id}")
def xapi_retry_lrs(tenant_id: UUID, request: Request):
    require_dev_tools(request)
    from app.modules.xapi import retry_failed_lrs, tier_counts

    try:
        result = retry_failed_lrs(tenant_id, limit=100)
        return {"ok": True, **result, "tiers": tier_counts(tenant_id)}
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"ok": False, "error": str(exc)}, status_code=500)


async def _collect_params(request: Request) -> dict:
    params = dict(request.query_params)
    if request.method == "POST":
        form = await request.form()
        for key in form.keys():
            params[key] = form.get(key)
    return params


def _deployment_from_params(params: dict) -> str | None:
    return (
        params.get("lti_deployment_id")
        or params.get("deployment_id")
        or None
    )


@app.get("/lti/login")
@app.post("/lti/login")
async def lti_login(request: Request):
    from pylti1p3.exception import LtiException
    from app.launch_cache import LAUNCH_CACHE
    from app.lti_fastapi import FastAPIOIDCLogin, FastAPIRequest, make_launch_data_storage
    from app.tenancy import build_tool_conf_from_db, resolve_platform

    try:
        params = await _collect_params(request)
        settings = get_settings()
        iss = (params.get("iss") or "").rstrip("/")
        client_id = params.get("client_id") or ""
        deployment_id = _deployment_from_params(params)

        # Fail closed early if platform unknown (also builds multi-issuer conf)
        if iss and client_id:
            resolve_platform(iss, client_id, deployment_id)

        tool_conf = build_tool_conf_from_db(require_platforms=True)
        launch_url = f"{settings.app_base_url}/lti/launch"
        fastapi_request = FastAPIRequest(request, form_data=params)
        storage = make_launch_data_storage(fastapi_request, LAUNCH_CACHE)
        oidc = FastAPIOIDCLogin(fastapi_request, tool_conf, launch_data_storage=storage)
        oidc.pass_params_to_launch({"registered": True})
        return oidc.enable_check_cookies().redirect(launch_url)
    except LtiException as exc:
        print(f"LTI login failed: {exc}", flush=True)
        return PlainTextResponse(f"LTI login failed: {exc}", status_code=400)
    except Exception as exc:  # noqa: BLE001
        print(f"LTI login error: {exc}", flush=True)
        return PlainTextResponse(f"LTI login error: {exc}", status_code=500)


@app.get("/lti/launch")
@app.post("/lti/launch")
async def lti_launch(request: Request):
    from pylti1p3.exception import LtiException
    from app.launch_cache import LAUNCH_CACHE
    from app.lti_fastapi import (
        FastAPIMessageLaunch,
        FastAPIRequest,
        make_launch_data_storage,
    )
    from app.quiz_routes import SESSION_KEY as QUIZ_SESSION_KEY
    from app.quiz_routes import store_quiz_context
    from app.tenancy import (
        build_tool_conf_from_db,
        display_name_from_launch,
        resolve_platform,
    )
    from app.tenant_context import TenantContext, use_tenant_context

    try:
        params = await _collect_params(request)
        tool_conf = build_tool_conf_from_db(require_platforms=True)
        fastapi_request = FastAPIRequest(request, form_data=params)
        storage = make_launch_data_storage(fastapi_request, LAUNCH_CACHE)
        message_launch = FastAPIMessageLaunch(
            fastapi_request, tool_conf, launch_data_storage=storage
        )
        launch_data = message_launch.get_launch_data()
        iss = str(launch_data.get("iss") or "").rstrip("/")
        aud = launch_data.get("aud")
        if isinstance(aud, list):
            client_id = str(aud[0]) if aud else ""
        else:
            client_id = str(aud or "")
        deployment_id = (
            launch_data.get(
                "https://purl.imsglobal.org/spec/lti/claim/deployment_id"
            )
            or _deployment_from_params(params)
        )
        tenant = resolve_platform(iss, client_id, deployment_id)

        name = display_name_from_launch(launch_data) or "Learner"
        given = str(launch_data.get("given_name") or "").strip()
        family = str(launch_data.get("family_name") or "").strip()
        email = str(launch_data.get("email") or "").strip()
        roles = launch_data.get(
            "https://purl.imsglobal.org/spec/lti/claim/roles", []
        )
        role_labels = []
        for role in roles:
            if "Instructor" in role:
                role_labels.append("Instructor")
            elif "Administrator" in role or "Admin" in str(role).split("#")[-1]:
                role_labels.append("Administrator")
            elif "Learner" in role or "Student" in role:
                role_labels.append("Learner")
            else:
                role_labels.append(str(role).split("#")[-1])
        role_text = ", ".join(dict.fromkeys(role_labels)) or "unknown"

        context = launch_data.get(
            "https://purl.imsglobal.org/spec/lti/claim/context", {}
        ) or {}
        context_title = str(context.get("title") or "").strip()
        context_label = str(context.get("label") or "").strip()
        lti_context_id = str(context.get("id") or "").strip()
        course = context_title or context_label or lti_context_id or "—"

        # Bind request-scoped TenantContext; persist under RLS
        tctx = TenantContext(
            tenant_id=tenant.tenant_id,
            slug=tenant.slug,
            name=tenant.name,
        )
        with use_tenant_context(tctx):
            event = db.insert_launch_event(
                tenant_id=tenant.tenant_id,
                subject=str(launch_data.get("sub", "")),
                roles=role_text,
                course_label=str(course),
                raw_claims={
                    "iss": iss,
                    "aud": client_id,
                    "deployment_id": deployment_id,
                    "name": name,
                    "tenant_slug": tenant.slug,
                    "lti_context_id": lti_context_id,
                },
            )
        try:
            db.touch_platform_last_launch(issuer=iss, client_id=client_id)
        except Exception as exc:  # noqa: BLE001
            print(f"Warning: could not update last_launch_at: {exc}", flush=True)

        is_instructor = "Instructor" in role_text or "Administrator" in role_text
        # School admin = Intentional trusted server-side mapping of verified LTI staff identity,
        # or explicit LTI Administrator role.
        is_school_admin = False
        sub_claim = str(launch_data.get("sub", "")).strip()
        if is_instructor and sub_claim:
            try:
                from app.modules.school import find_school_admin

                admin_row = find_school_admin(
                    tenant.tenant_id, subject=sub_claim
                )
                is_school_admin = bool(admin_row)
            except Exception:  # noqa: BLE001
                pass
        if not is_school_admin and "Administrator" in role_text:
            is_school_admin = True
        is_deep_link = False
        try:
            is_deep_link = bool(message_launch.is_deep_link_launch())
        except Exception:  # noqa: BLE001
            is_deep_link = False
        ags_claim = launch_data.get(
            "https://purl.imsglobal.org/spec/lti-ags/claim/endpoint"
        ) or {}
        ags_scopes = list(ags_claim.get("scope") or [])
        ags_available = bool(ags_claim) and (
            "https://purl.imsglobal.org/spec/lti-ags/scope/score" in ags_scopes
        )
        launch_pres = launch_data.get(
            "https://purl.imsglobal.org/spec/lti/claim/launch_presentation"
        ) or {}
        from app.modules.tenancy import (
            default_lms_return_url,
            detect_lms_name,
        )
        from app.modules.tenancy.lms import safe_lms_return_url

        lms_name = detect_lms_name(iss)
        raw_return = str(launch_pres.get("return_url") or "").strip()
        if raw_return:
            moodle_return = safe_lms_return_url(
                raw_return, iss, lms_name=lms_name
            )
        else:
            moodle_return = default_lms_return_url(
                iss,
                context_id=lti_context_id,
                lms_name=lms_name,
            ) or "http://localhost:8085/my/"

        # Phase 7: LMS context → EdVidura class + subject curriculum
        binding = None
        if lti_context_id:
            try:
                from app.modules.school import resolve_lti_context_binding

                binding = resolve_lti_context_binding(
                    tenant.tenant_id,
                    lti_context_id=lti_context_id,
                    context_label=context_label,
                    context_title=context_title,
                    auto_bind=True,
                )
            except Exception as exc:  # noqa: BLE001
                print(f"Warning: LTI context binding failed: {exc}", flush=True)
                binding = None
        if not binding:
            try:
                from app.modules.school import (
                    match_class_for_context,
                    upsert_lti_context_binding,
                )

                matched = match_class_for_context(
                    tenant.tenant_id,
                    context_label=context_label or str(course),
                    context_title=context_title or str(course),
                )
                if not matched and (
                    "priya" in (given or name or email).lower()
                    or "padmavathi" in (given or name or email).lower()
                ):
                    matched = match_class_for_context(
                        tenant.tenant_id,
                        context_label="RHS-C08",
                        context_title="Class 8",
                    )
                if matched:
                    binding = {
                        "class_id": str(matched["id"]),
                        "course_id": matched.get("course_id"),
                        "class_code": matched.get("class_code"),
                        "class_name": matched.get("class_name"),
                        "subject": matched.get("subject"),
                    }
                    if lti_context_id:
                        upsert_lti_context_binding(
                            tenant.tenant_id,
                            lti_context_id=lti_context_id,
                            class_id=matched["id"],
                            course_id=matched.get("course_id"),
                            context_label=context_label,
                            context_title=context_title,
                        )
            except Exception as exc:  # noqa: BLE001
                print(f"Warning: class match fallback failed: {exc}", flush=True)

        quiz_ctx = {
            "launch_id": message_launch.get_launch_id(),
            "tenant_id": str(tenant.tenant_id),
            "tenant_slug": tenant.slug,
            "tenant_name": tenant.name,
            "subject": str(launch_data.get("sub", "")),
            "learner_name": str(name),
            "given_name": given,
            "family_name": family,
            "roles": role_text,
            "email": email,
            "is_instructor": is_instructor,
            "is_school_admin": is_school_admin,
            "is_deep_link": is_deep_link,
            "course": str(course),
            "lti_context_id": lti_context_id,
            "class_id": (binding or {}).get("class_id") or "",
            "class_code": (binding or {}).get("class_code") or "",
            "class_name": (binding or {}).get("class_name") or "",
            "academic_subject": (binding or {}).get("subject") or "",
            "edvidura_course_id": (binding or {}).get("course_id") or "",
            "launch_event_id": str(event["id"]),
            "ags_available": ags_available,
            "ags_scopes": ags_scopes,
            "ags_has_lineitem": bool(ags_claim.get("lineitem")),
            "ags_has_lineitems": bool(ags_claim.get("lineitems")),
            "nrps_available": False,
            "gs_available": False,
            "client_id": client_id,
            "lms_name": lms_name,
            "lms_return_url": moodle_return,
            "lms_base_url": iss or "http://localhost:8085",
            # Aliases kept for older templates / helpers
            "moodle_return_url": moodle_return,
            "moodle_base_url": iss or "http://localhost:8085",
        }
        try:
            from app.modules import nrps as nrps_mod

            quiz_ctx["nrps_available"] = bool(
                message_launch.has_nrps()
            ) or nrps_mod.has_nrps_on_launch(launch_data)
        except Exception:  # noqa: BLE001
            quiz_ctx["nrps_available"] = False
        try:
            from app.modules import lti_groups as groups_mod

            quiz_ctx["gs_available"] = groups_mod.has_gs_on_launch(launch_data)
        except Exception:  # noqa: BLE001
            quiz_ctx["gs_available"] = False
        try:
            from app.modules.tenancy import attach_to_session

            attach_to_session(quiz_ctx)
        except Exception as exc:  # noqa: BLE001
            print(f"Warning: tenant segment attach failed: {exc}", flush=True)
            quiz_ctx.setdefault("segment", "school")
            quiz_ctx.setdefault("capabilities", {})
            quiz_ctx.setdefault("is_corporate", False)
        # Keep launch JWT body in memory and Postgres (survives uvicorn --reload)
        launch_id = message_launch.get_launch_id()
        LAUNCH_CACHE.set(launch_id, launch_data, exp=3600)
        LAUNCH_CACHE.set(f"launchdata:{launch_id}", launch_data, exp=3600)
        try:
            db.save_launch_snapshot(
                launch_id=launch_id,
                tenant_id=tenant.tenant_id,
                launch_data=launch_data,
            )
        except Exception as exc:  # noqa: BLE001
            print(f"Warning: could not persist launch snapshot: {exc}", flush=True)
        quiz_ctx["launch_id"] = launch_id
        quiz_token = store_quiz_context(quiz_ctx)
        quiz_ctx["quiz_token"] = quiz_token
        # Keep session cookie small (quiz context only). Full JWT lives in
        # LAUNCH_CACHE + lti_launch_snapshots — stuffing it into the cookie
        # exceeds browser limits and leaves a stale launch_id after reload.
        request.session[QUIZ_SESSION_KEY] = quiz_ctx
        if is_deep_link:
            return RedirectResponse(
                url=f"/lti/deep-link?token={quiz_token}", status_code=303
            )
        from app.launch_cache import create_exchange_code
        from app.frontend_handoff import launch_destination

        exchange_code = create_exchange_code(quiz_ctx, ttl_sec=60)
        return RedirectResponse(
            url=launch_destination(quiz_token, code=exchange_code), status_code=303
        )
    except LtiException as exc:
        print(f"LTI launch failed: {exc}", flush=True)
        return PlainTextResponse(f"LTI launch failed: {exc}", status_code=400)
    except Exception as exc:  # noqa: BLE001
        print(f"LTI launch error: {exc}", flush=True)
        return PlainTextResponse(f"LTI launch error: {exc}", status_code=500)


@app.get("/dev/tenancy/launches/{tenant_slug}")
def list_launches(tenant_slug: str, request: Request):
    """Dev helper: list launch_events visible under the named tenant's RLS context."""
    require_dev_tools(request)
    from app.tenancy import TENANT_A_ID, TENANT_B_ID

    tenant_map = {
        "tenant-a": TENANT_A_ID,
        "a": TENANT_A_ID,
        "tenant-b": TENANT_B_ID,
        "b": TENANT_B_ID,
    }
    tid = tenant_map.get(tenant_slug.lower())
    if not tid:
        return JSONResponse({"error": "unknown tenant slug"}, status_code=404)
    rows = db.list_launch_events_for_tenant(UUID(tid))
    return {
        "tenant_id": tid,
        "count": len(rows),
        "launches": [
            {
                "id": str(r["id"]),
                "tenant_id": str(r["tenant_id"]),
                "subject": r["subject"],
                "roles": r["roles"],
                "course_label": r["course_label"],
                "created_at": r["created_at"].isoformat(),
            }
            for r in rows
        ],
    }


_SPA_CLIENT_ROOTS = {
    "",
    "home",
    "workspace",
    "lessons",
    "active-quizzes",
    "quiz",
    "manuals",
    "read",
    "learn",
    "teacher",
    "school-admin",
    "student-directory",
    "institution-detail",
    "institutions",
    "launch-hub",
    "lti-integration",
    "onboard",
    "review",
    "login",
    "ops",
    "receipts",
    "blocks",
    "practice-journey",
    "xr-store",
    # Design-system / access prototype routes (still linked from review tooling).
    "__prototype",
}


@app.get("/{full_path:path}", response_class=HTMLResponse)
async def spa_fallback(request: Request, full_path: str):
    """Serve React SPA index.html for client-side TanStack routes on direct browser refresh.

    Specific FastAPI routes (including Jinja ``/quiz`` and ``/quiz/result/{uuid}``,
    and everything under ``/api/...``) are registered earlier and win. Do **not**
    blanket-exclude ``quiz/`` here — that broke SPA hard-refresh for client quiz
    paths that are not handled by a more specific backend route.
    """
    root_segment = full_path.split("/")[0] if full_path else ""
    if (
        _spa_ready()
        and root_segment in _SPA_CLIENT_ROOTS
        and not full_path.startswith(("api/", "lti/", "static/", "assets/"))
    ):
        return FileResponse(_SPA_DIST / "index.html", media_type="text/html; charset=utf-8")
    return JSONResponse({"detail": "Not Found"}, status_code=404)
