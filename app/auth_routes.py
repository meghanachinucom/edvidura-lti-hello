"""Browser OIDC login for ops (Keycloak) — complements X-Admin-Key."""
from __future__ import annotations

import logging
import secrets
from urllib.parse import quote

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, RedirectResponse

from pydantic import BaseModel, Field

from app.launch_cache import LAUNCH_CACHE, redeem_exchange_code
from app.quiz_routes import SESSION_KEY as QUIZ_SESSION_KEY
from app.api.app_client.envelope import public_session, ok, fail
from app.modules.identity import (
    exchange_code,
    keycloak_auth_url,
    keycloak_enabled,
    keycloak_logout_url,
    principal_has_ops,
    verify_access_token,
)
from app.security_boot import safe_relative_next
from app.settings import get_settings

router = APIRouter(tags=["Auth"])
logger = logging.getLogger("edvidura.auth")


def _public_base(request: Request) -> str:
    """Canonical public origin for OAuth redirects.

    Production/staging always use APP_BASE_URL so client-controlled
    X-Forwarded-* headers cannot rewrite the Keycloak redirect_uri.
    Local/dev may still follow Host for localhost vs 127.0.0.1 cookies.
    """
    settings = get_settings()
    configured = (settings.app_base_url or "").rstrip("/")
    if settings.is_production_like and configured:
        return configured
    proto = (
        request.headers.get("x-forwarded-proto") or request.url.scheme
    ).split(",")[0].strip()
    host = (
        request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
    ).split(",")[0].strip()
    if host:
        return f"{proto}://{host}".rstrip("/")
    return configured or str(request.base_url).rstrip("/")


@router.get("/auth/status")
def auth_status(request: Request):
    s = get_settings()
    sess = request.session.get("ops_auth")
    email = ""
    if isinstance(sess, dict):
        email = str(sess.get("email") or "")
    return {
        "keycloak_enabled": keycloak_enabled(),
        "keycloak_url": s.keycloak_url if keycloak_enabled() else "",
        "signed_in": bool(email),
        "email": email,
        "metabase_url": s.metabase_url or "",
        "public_base": _public_base(request),
    }


@router.get("/auth/login")
def auth_login(request: Request, next: str = "/ops/dashboard"):
    if not keycloak_enabled():
        dest = "/ops/login" if str(next or "").startswith("/ops") else "/onboard"
        return RedirectResponse(
            url=dest
            + "?err="
            + quote("Keycloak is disabled (set KEYCLOAK_ENABLED=1)"),
            status_code=303,
        )
    state = secrets.token_urlsafe(24)
    nxt = safe_relative_next(next, default="/ops/dashboard")
    redirect_uri = f"{_public_base(request)}/auth/callback"
    # Server-side pending login — avoids oversized session cookies + host mismatch
    LAUNCH_CACHE.set(
        f"oidc:{state}",
        {"next": nxt, "redirect_uri": redirect_uri},
        exp=600,
    )
    return RedirectResponse(
        url=keycloak_auth_url(redirect_uri=redirect_uri, state=state),
        status_code=302,
    )


@router.get("/auth/callback")
def auth_callback(
    request: Request, code: str | None = None, state: str | None = None
):
    if not keycloak_enabled():
        return RedirectResponse(
            url="/ops/login?err=Keycloak+disabled", status_code=303
        )

    pending = LAUNCH_CACHE.get(f"oidc:{state}") if state else None
    if not code or not state or not isinstance(pending, dict):
        return RedirectResponse(
            url="/ops/login?err="
            + quote(
                "Invalid login state — click Sign in with Keycloak again "
                "(link expires after 10 minutes)"
            ),
            status_code=303,
        )

    redirect_uri = str(pending.get("redirect_uri") or f"{_public_base(request)}/auth/callback")
    nxt = safe_relative_next(
        str(pending.get("next") or "/ops/dashboard"), default="/ops/dashboard"
    )
    err_dest = "/ops/login" if nxt.startswith("/ops") else "/onboard"

    try:
        tokens = exchange_code(code=code, redirect_uri=redirect_uri)
        access = str(tokens.get("access_token") or "")
        principal = verify_access_token(access)
        if not principal_has_ops(principal):
            return RedirectResponse(
                url=err_dest + "?err=" + quote("Account lacks ops role"),
                status_code=303,
            )
        # Do NOT store JWT in cookie session — tokens blow past browser cookie limits
        request.session["ops_auth"] = {
            "email": principal.email,
            "sub": principal.sub,
            "roles": list(principal.roles),
            "tenant_id": principal.tenant_id,
            "via": "keycloak",
        }
    except Exception as exc:  # noqa: BLE001
        return RedirectResponse(
            url=err_dest + "?err=" + quote(str(exc)[:160]),
            status_code=303,
        )
    finally:
        if state:
            LAUNCH_CACHE.set(f"oidc:{state}", None, exp=1)

    sep = "&" if "?" in nxt else "?"
    return RedirectResponse(
        url=f"{nxt}{sep}ok=" + quote("Signed in with Keycloak"),
        status_code=303,
    )


@router.get("/auth/logout")
def auth_logout(request: Request):
    request.session.pop("ops_auth", None)
    request.session.pop("edvidura_ops", None)
    base = _public_base(request)
    if keycloak_enabled():
        return RedirectResponse(
            url=keycloak_logout_url(redirect_uri=f"{base}/ops/login"),
            status_code=302,
        )
    return RedirectResponse(url="/ops/login", status_code=303)


@router.get("/auth/me")
def auth_me(request: Request):
    sess = request.session.get("ops_auth")
    if not isinstance(sess, dict) or not sess.get("email"):
        return JSONResponse({"ok": False, "signed_in": False}, status_code=401)
    return {
        "ok": True,
        "signed_in": True,
        "email": sess.get("email"),
        "roles": sess.get("roles"),
        "tenant_id": sess.get("tenant_id"),
    }


class ExchangeRequest(BaseModel):
    code: str = Field(..., min_length=16, max_length=128)


@router.post("/api/v1/auth/exchange")
def auth_exchange(payload: ExchangeRequest, request: Request):
    """Single-use exchange of short-lived launch code for authenticated session."""
    quiz_ctx = redeem_exchange_code(payload.code)
    if not quiz_ctx or not isinstance(quiz_ctx, dict):
        return fail("Invalid or expired exchange code", code="invalid_code", status_code=401)

    # Establish session in cookie for web/iframe persistence
    request.session[QUIZ_SESSION_KEY] = quiz_ctx

    session_data = public_session(quiz_ctx)
    return ok(session_data)


_PUBLIC_DEMO_PERSONAS = frozenset(
    {"learner", "student", "alice", "instructor", "teacher", "priya"}
)
_PRIVILEGED_DEMO_PERSONAS = frozenset(
    {"admin", "school_admin", "school-admin", "alex"}
)


def _demo_launch_enabled() -> bool:
    import os

    settings = get_settings()
    flag = os.getenv("DEMO_LAUNCH_ENABLED", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    if settings.is_production_like and not flag:
        return False
    # Non-production: allow without flag (local review). Production-like needs flag.
    return True if not settings.is_production_like else flag


def _demo_access_code_ok(provided: str | None) -> bool:
    """Constant-time compare against DEMO_ACCESS_CODE. Fail closed if unset."""
    import os

    expected = (os.getenv("DEMO_ACCESS_CODE") or "").strip()
    if not expected:
        return False
    got = (provided or "").strip()
    if not got:
        return False
    # compare_digest requires equal length; pad via hmac-style length check first
    if len(got) != len(expected):
        secrets.compare_digest(expected, expected)
        return False
    return secrets.compare_digest(got, expected)


def _build_demo_quiz_ctx(persona: str) -> tuple[dict, str] | None:
    """Server-controlled synthetic personas only. Tenant from TENANT_A_ID."""
    import os

    from app.modules.tenancy import TENANT_A_ID

    p = (persona or "").strip().lower()
    moodle_url = os.getenv("MOODLE_PUBLIC_URL", "").rstrip("/")
    if not moodle_url or "trycloudflare" in moodle_url:
        moodle_url = "/moodle"

    real_class_id = "5bfeab61-bc18-4b6a-a829-d5bee1b39238"
    real_course_id = "cccccccc-cccc-cccc-cccc-cccccccccccc"
    real_course_title = "Class 8 · Algebra I"
    try:
        from app import db

        with db.tenant_connection(TENANT_A_ID) as conn:
            c_row = conn.execute(
                "SELECT id, class_code, class_name, course_id FROM classes WHERE class_code = %s",
                ("RHS-C08",),
            ).fetchone()
            if c_row:
                real_class_id = str(c_row["id"])
                if c_row.get("course_id"):
                    real_course_id = str(c_row["course_id"])
                    crs = conn.execute(
                        "SELECT title FROM courses WHERE id = %s",
                        (c_row["course_id"],),
                    ).fetchone()
                    if crs and crs.get("title"):
                        real_course_title = str(crs["title"])
    except Exception:
        logger.warning("demo launch class lookup failed", exc_info=True)

    base = {
        "tenant_id": TENANT_A_ID,
        "tenant_slug": "riverside",
        "tenant_name": "Riverside High",
        "class_id": real_class_id,
        "class_code": "RHS-C08",
        "course": real_course_title,
        "edvidura_course_id": real_course_id,
    }

    if p in ("learner", "student", "alice"):
        return (
            {
                **base,
                "subject": "6",
                "learner_name": "Alice Nguyen",
                "email": "c01.s01@riverside.test",
                "roles": [
                    "http://purl.imsglobal.org/vocab/lis/v2/membership#Learner"
                ],
                "is_instructor": False,
                "is_school_admin": False,
                "lms_return_url": f"{moodle_url}/course/view.php?id=10&persona=learner",
            },
            "/home",
        )
    if p in ("instructor", "teacher", "priya"):
        return (
            {
                **base,
                "subject": "3",
                "learner_name": "Priya Sharma",
                "email": "c8.teacher@riverside.test",
                "roles": [
                    "http://purl.imsglobal.org/vocab/lis/v2/membership#Instructor"
                ],
                "is_instructor": True,
                "is_school_admin": False,
                "lms_return_url": (
                    f"{moodle_url}/course/view.php?id=10&persona=instructor"
                ),
            },
            "/teacher/attempts",
        )
    if p in _PRIVILEGED_DEMO_PERSONAS:
        return (
            {
                **base,
                "subject": "5",
                "learner_name": "Alex Morgan",
                "email": "admin@riverside.test",
                "roles": [
                    "http://purl.imsglobal.org/vocab/lis/v2/membership#Administrator"
                ],
                "is_instructor": False,
                "is_school_admin": True,
                "lms_return_url": f"{moodle_url}/course/view.php?id=10&persona=admin",
            },
            "/school-admin",
        )
    return None


def _finalize_demo_launch(
    request: Request, quiz_ctx: dict, dest: str, next_path: str = ""
) -> RedirectResponse:
    from app.modules.tenancy import attach_to_session
    from app.quiz_routes import store_quiz_context
    from app.launch_cache import create_exchange_code

    try:
        attach_to_session(quiz_ctx)
    except Exception:
        quiz_ctx.setdefault("segment", "school")
        quiz_ctx.setdefault("capabilities", {})
        quiz_ctx.setdefault("is_corporate", False)

    quiz_token = store_quiz_context(quiz_ctx)
    quiz_ctx["quiz_token"] = quiz_token
    request.session[QUIZ_SESSION_KEY] = quiz_ctx

    if next_path:
        dest = safe_relative_next(next_path, default=dest)

    exchange_code = create_exchange_code(quiz_ctx, ttl_sec=300)
    sep = "&" if "?" in dest else "?"
    return RedirectResponse(
        url=f"{dest}{sep}code={exchange_code}",
        status_code=302,
    )


@router.get("/api/v1/auth/demo-launch")
def demo_launch(request: Request, persona: str = "learner", next: str = ""):
    """Synthetic learner/instructor bootstrap only.

    Disabled in production-like envs unless ``DEMO_LAUNCH_ENABLED=1``.
    Privileged personas (school-admin) are **never** available on GET — use POST
    with ``DEMO_ACCESS_CODE`` in the JSON body.
    """
    from fastapi.responses import PlainTextResponse

    if not _demo_launch_enabled():
        return PlainTextResponse("Not found", status_code=404)

    p = (persona or "").strip().lower()
    # Default-deny privileged personas on GET (no query-param access codes).
    if p in _PRIVILEGED_DEMO_PERSONAS or p not in _PUBLIC_DEMO_PERSONAS:
        if p in _PRIVILEGED_DEMO_PERSONAS:
            return PlainTextResponse("Not found", status_code=404)
        return PlainTextResponse(
            "Invalid persona. Choose from: learner, instructor",
            status_code=400,
        )

    built = _build_demo_quiz_ctx(p)
    if not built:
        return PlainTextResponse("Not found", status_code=404)
    quiz_ctx, dest = built
    # Ignore any client-supplied privilege fields by rebuilding server-side only.
    return _finalize_demo_launch(request, quiz_ctx, dest, next)


class DemoLaunchBody(BaseModel):
    persona: str = Field(..., min_length=1, max_length=64)
    access_code: str | None = Field(default=None, max_length=256)
    next: str = Field(default="", max_length=512)


@router.post("/api/v1/auth/demo-launch")
def demo_launch_post(request: Request, body: DemoLaunchBody):
    """Privileged school-admin demo requires POST + DEMO_ACCESS_CODE secret.

    Learner/instructor may also POST without a code (same as GET). Access codes
    must never appear in query strings, logs, or responses.
    """
    from fastapi.responses import PlainTextResponse

    if not _demo_launch_enabled():
        return PlainTextResponse("Not found", status_code=404)

    p = (body.persona or "").strip().lower()
    if p in _PRIVILEGED_DEMO_PERSONAS:
        if not _demo_access_code_ok(body.access_code):
            # Fail closed — do not reveal whether the secret is configured.
            return PlainTextResponse("Not found", status_code=404)
    elif p not in _PUBLIC_DEMO_PERSONAS:
        return PlainTextResponse(
            "Invalid persona. Choose from: learner, instructor",
            status_code=400,
        )

    built = _build_demo_quiz_ctx(p)
    if not built:
        return PlainTextResponse("Not found", status_code=404)
    quiz_ctx, dest = built
    return _finalize_demo_launch(request, quiz_ctx, dest, body.next or "")


@router.post("/api/v1/auth/logout")
def auth_logout_api(request: Request):
    """Revoke the presented learner token(s) server-side and clear session cookies."""
    from app.api.app_client.auth import extract_app_token
    from app.quiz_routes import revoke_quiz_context

    presented = extract_app_token(
        request,
        authorization=request.headers.get("authorization"),
        x_token=request.headers.get("x-edvidura-token"),
        token_q=None,
        allow_query_token=False,
    )
    cookie_sess = request.session.get(QUIZ_SESSION_KEY)
    cookie_token = (
        str(cookie_sess.get("quiz_token") or "") if isinstance(cookie_sess, dict) else ""
    )

    request.session.pop(QUIZ_SESSION_KEY, None)
    request.session.pop("ops_auth", None)
    request.session.pop("edvidura_ops", None)

    try:
        if presented and presented != cookie_token:
            revoke_quiz_context(presented)
        if cookie_token:
            revoke_quiz_context(cookie_token, trusted=True)
    except Exception:  # noqa: BLE001
        logger.warning("logout: token revocation could not be persisted")
        return fail(
            "Signed out locally, but the session could not be revoked. Try again.",
            code="revocation_failed",
            status_code=503,
        )
    return ok({"signed_out": True})
