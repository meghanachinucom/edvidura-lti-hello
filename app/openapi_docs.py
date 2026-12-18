"""OpenAPI / Swagger helpers for EdVidura.

Keeps interactive docs gated in production-like environments unless
OPENAPI_DOCS_ENABLED explicitly opts in. Enrichment adds Bearer auth,
module tags, and the App API envelope schemas without changing response
contracts consumed by the React client.
"""
from __future__ import annotations

import os
from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

from app.openapi_roles import roles_for
from app.settings import Settings

# Longest-prefix wins. Paths outside the public App/Auth surface keep their
# router tags (Admin, Students, LTI, …) for the full /openapi.json in non-prod.
# Longest-prefix wins — keep specific paths above /api/v1/app.
_TAG_PREFIXES: tuple[tuple[str, str], ...] = (
    ("/api/v1/auth", "Auth"),
    ("/api/v1/app/practice-journey", "Practice Journey"),
    ("/api/v1/app/studio-chapters", "Studio"),
    ("/api/v1/app/studio", "Studio"),
    ("/api/v1/app/tutor", "Tutor"),
    ("/api/v1/app/deep-link", "Deep Link"),
    ("/api/v1/app/institution", "Institution"),
    ("/api/v1/app/blocks", "Lego Blocks"),
    ("/api/v1/app/roster-nrps", "Roster"),
    ("/api/v1/app/roster/nrps", "Roster"),
    ("/api/v1/app/roster", "Roster"),
    ("/api/v1/app/ai", "AI"),
    ("/api/v1/app/classes", "Classes"),
    ("/api/v1/app/teachers", "Teachers"),
    ("/api/v1/app/teacher/dashboard", "Dashboard"),
    ("/api/v1/app/teacher", "Teachers"),
    ("/api/v1/app/school-admin", "Admin"),
    ("/api/v1/app/students", "Students"),
    ("/api/v1/app/voice", "Voice"),
    ("/api/v1/app/workforce", "Workforce"),
    ("/api/v1/app/labs", "Labs"),
    ("/api/v1/app/audit-pro", "Audit"),
    ("/api/v1/app/xr", "XR"),
    ("/api/v1/app/lessons", "Lessons"),
    ("/api/v1/app/cat", "CAT"),
    ("/api/v1/app/files", "Files"),
    ("/api/v1/app/groups", "Groups"),
    ("/api/v1/app/quiz", "Quizzes"),
    ("/api/v1/app/attempts", "Quizzes"),
    ("/api/v1/app/pravachanas", "Pravachana"),
    ("/api/v1/app/micro", "Microlearning"),
    ("/api/v1/app/dct-plans", "DCT"),
    ("/api/v1/app/dct/plans", "DCT"),
    ("/api/v1/app/dct", "DCT"),
    ("/api/v1/app/manuals", "Manuals"),
    ("/api/v1/app/analytics", "Analytics"),
    ("/api/v1/app/progress", "Progress"),
    ("/api/v1/app/grades", "Grades"),
    ("/api/v1/app/assignments", "Assignments"),
    ("/api/v1/app/notifications", "Notifications"),
    ("/api/v1/app/dashboard", "Dashboard"),
    ("/api/v1/app/home", "Home"),
    ("/api/v1/app/session", "Session"),
    ("/api/v1/app/ui-registry", "Session"),
    ("/api/v1/app/health", "Session"),
    ("/api/v1/app/coach", "Coach"),
    ("/api/v1/app/flashcards", "Coach"),
    ("/api/v1/app/skills-passport", "Skills"),
    ("/api/v1/app/learner/passport", "Skills"),
    ("/api/v1/app/learner", "Skills"),
    ("/api/v1/app/curriculum", "Skills"),
    ("/api/v1/app/sme", "Skills"),
    ("/api/v1/app/ple", "Plans"),
    ("/api/v1/app/plan", "Plans"),
    ("/api/v1/app/iq-review", "IQ Review"),
    ("/api/v1/app/document-search", "Search"),
    ("/api/v1/app/airgap-pack", "Airgap"),
    ("/api/v1/app", "App"),
    ("/health", "Health"),
)

TAG_METADATA: list[dict[str, str]] = [
    {
        "name": "Auth",
        "description": (
            "Launch exchange, demo launch (dev), and logout. "
            "Roles: Student / Teacher / Admin via LTI claims after exchange."
        ),
    },
    {"name": "Health", "description": "Liveness and dependency checks. Public."},
    {"name": "Session", "description": "Session, UI registry, and app health."},
    {"name": "Home", "description": "Learner / staff home payloads."},
    {"name": "Dashboard", "description": "Teacher and school dashboards."},
    {"name": "Coach", "description": "Ask Vidura coach turns and flashcards."},
    {"name": "Quizzes", "description": "Quiz bank, attempts, and grading."},
    {"name": "Lessons", "description": "Lesson content and learner progress."},
    {"name": "Assignments", "description": "Assignment lists for the session."},
    {"name": "Manuals", "description": "Technical manuals / PeBL reader."},
    {"name": "Classes", "description": "Class roster and teacher class ops."},
    {"name": "Teachers", "description": "Teacher-facing directory and tools."},
    {"name": "Students", "description": "Student directory (staff)."},
    {"name": "Roster", "description": "NRPS roster read/sync."},
    {"name": "Institution", "description": "Institution settings for the session tenant."},
    {"name": "Admin", "description": "School-admin overview surfaces."},
    {
        "name": "Lego Blocks",
        "description": "Sellable capability blocks enabled for the session tenant (staff).",
    },
    {"name": "Practice Journey", "description": "Adaptive practice journey plans."},
    {"name": "Skills", "description": "Skills passport, curriculum coverage, SME links."},
    {"name": "Plans", "description": "PLE / adaptive plan reads."},
    {"name": "DCT", "description": "DCT training plans."},
    {"name": "AI", "description": "AI assessment and authoring assists."},
    {"name": "Tutor", "description": "Study tutor endpoints."},
    {"name": "Analytics", "description": "Learner and teacher analytics."},
    {"name": "Search", "description": "Document search."},
    {"name": "IQ Review", "description": "IQ / quality review (staff)."},
    {"name": "Airgap", "description": "Air-gap pack export (staff)."},
    {
        "name": "App",
        "description": "Uncategorised /api/v1/app routes (should stay empty).",
    },
    {"name": "Admin — Tenants", "description": "Platform tenant administration (X-Admin-Key)."},
]

# Preferred module order inside role folders (unknown tags sort after).
MODULE_ORDER: tuple[str, ...] = (
    "Session",
    "Home",
    "Dashboard",
    "Lessons",
    "Assignments",
    "Quizzes",
    "Grades",
    "Progress",
    "Manuals",
    "Practice Journey",
    "Coach",
    "Tutor",
    "Flashcards",
    "AI",
    "Skills",
    "Plans",
    "DCT",
    "Classes",
    "Teachers",
    "Students",
    "Roster",
    "Institution",
    "Admin",
    "Lego Blocks",
    "Analytics",
    "Files",
    "Studio",
    "Labs",
    "XR",
    "Voice",
    "Pravachana",
    "Microlearning",
    "CAT",
    "Audit",
    "Workforce",
    "Deep Link",
    "Groups",
    "Search",
    "IQ Review",
    "Airgap",
    "Notifications",
    "App",
)

ENVELOPE_SCHEMAS: dict[str, Any] = {
    "AppErrorBody": {
        "type": "object",
        "required": ["code", "message"],
        "properties": {
            "code": {
                "type": "string",
                "description": "Stable machine code (e.g. COURSE_NOT_FOUND).",
                "example": "unauthorized",
            },
            "message": {
                "type": "string",
                "description": "Human-readable error.",
                "example": "Missing or invalid token",
            },
            "details": {
                "description": "Optional structured details (validation, etc.).",
                "nullable": True,
            },
        },
    },
    "AppSuccessEnvelope": {
        "type": "object",
        "required": ["ok", "data", "error"],
        "description": (
            "Canonical success envelope for /api/v1/app and /api/v1/auth. "
            "Frontend contract: ok=true, error=null, optional meta."
        ),
        "properties": {
            "ok": {"type": "boolean", "enum": [True]},
            "data": {"description": "Endpoint-specific payload.", "nullable": True},
            "error": {"nullable": True, "enum": [None]},
            "meta": {
                "type": "object",
                "additionalProperties": True,
                "nullable": True,
                "description": "Pagination, cursors, or advisory metadata.",
            },
        },
    },
    "AppErrorEnvelope": {
        "type": "object",
        "required": ["ok", "data", "error"],
        "description": (
            "Canonical error envelope. Prefer this over a "
            "{success,message,error_code} wrapper — React clients already "
            "parse ok/error.code."
        ),
        "properties": {
            "ok": {"type": "boolean", "enum": [False]},
            "data": {"nullable": True, "enum": [None]},
            "error": {"$ref": "#/components/schemas/AppErrorBody"},
        },
    },
}

_INFO_DESCRIPTION = """\
Multi-tenant LTI 1.3 learning platform (EdVidura).

## Surfaces
- **App API** (`/api/v1/app/*`) — React + mobile. Bearer auth. Envelope `{ok, data, error, meta?}`.
- **Auth** (`/api/v1/auth/*`) — token exchange / logout (same envelope).
- **Ops / Admin / LTI / xAPI** — separate surfaces; not all appear in the published Postman App contract.

## Roles
After Auth exchange the Bearer session carries instructor / school-admin flags.
Endpoints enforce role checks server-side; Swagger Authorize uses the session token only.

Each App operation includes `x-edvidura-roles` (`student` / `teacher` / `admin` / `public`).
Demo personas (dev): `GET /api/v1/auth/demo-launch?persona=learner|instructor|admin`.

## Docs gating
Interactive `/docs`, `/redoc`, and `/openapi.json` are **off** in production/staging
unless `OPENAPI_DOCS_ENABLED=1`. The static contract is always regenerated via
`python scripts/export_app_openapi.py`.
"""


def openapi_docs_enabled(settings: Settings) -> bool:
    """Whether interactive Swagger/ReDoc/OpenAPI JSON routes are mounted."""
    raw = os.getenv("OPENAPI_DOCS_ENABLED", "").strip().lower()
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off"}:
        return False
    return not settings.is_production_like


def tag_for_path(path: str) -> str | None:
    for prefix, tag in _TAG_PREFIXES:
        if path == prefix or path.startswith(prefix + "/") or (
            prefix == "/health" and path == "/health"
        ):
            return tag
    return None


def enrich_openapi(schema: dict[str, Any], *, public_only: bool = False) -> dict[str, Any]:
    """Mutate a FastAPI OpenAPI dict with tags, security, and envelope schemas."""
    info = schema.setdefault("info", {})
    info.setdefault("title", "EdVidura")
    info["description"] = _INFO_DESCRIPTION
    info.setdefault("contact", {"name": "EdVidura API", "url": "https://edvidura.app"})
    info.setdefault(
        "license",
        {"name": "Proprietary"},
    )

    components = schema.setdefault("components", {})
    schemes = components.setdefault("securitySchemes", {})
    schemes["BearerAuth"] = {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "JWT",
        "description": (
            "Session token from POST /api/v1/auth/exchange (or demo-launch in development). "
            "Send as `Authorization: Bearer <token>`."
        ),
    }
    schemes.setdefault(
        "AdminApiKey",
        {
            "type": "apiKey",
            "in": "header",
            "name": "X-Admin-Key",
            "description": "Platform admin key for /admin and ops routes. Never use learner tokens.",
        },
    )

    schemas = components.setdefault("schemas", {})
    for name, body in ENVELOPE_SCHEMAS.items():
        schemas.setdefault(name, body)

    used_tags: set[str] = set()
    methods = {"get", "post", "put", "patch", "delete", "options", "head"}
    for path, item in list(schema.get("paths", {}).items()):
        if not isinstance(item, dict):
            continue
        mapped = tag_for_path(path)
        for method, operation in item.items():
            if method.lower() not in methods or not isinstance(operation, dict):
                continue
            if mapped:
                operation["tags"] = [mapped]
                used_tags.add(mapped)
            else:
                for t in operation.get("tags") or []:
                    used_tags.add(str(t))

            role_list = roles_for(method, path)
            operation["x-edvidura-roles"] = role_list
            role_note = (
                f"**Roles:** {', '.join(role_list)}. "
                "Student = learner; Teacher = instructor; Admin = school admin."
            )
            existing_desc = (operation.get("description") or "").strip()
            if "x-edvidura-roles" not in existing_desc and "**Roles:**" not in existing_desc:
                operation["description"] = (
                    f"{existing_desc}\n\n{role_note}".strip()
                    if existing_desc
                    else role_note
                )

            if path.startswith("/api/v1/app"):
                operation.setdefault("security", [{"BearerAuth": []}])
                # Document standard error envelope without overriding typed 200 schemas.
                responses = operation.setdefault("responses", {})
                for code, label in (
                    ("401", "Unauthorized — missing/invalid Bearer token"),
                    ("403", "Forbidden — role or tenant policy"),
                    ("404", "Not found"),
                    ("422", "Validation error"),
                ):
                    responses.setdefault(
                        code,
                        {
                            "description": label,
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "$ref": "#/components/schemas/AppErrorEnvelope"
                                    }
                                }
                            },
                        },
                    )
            elif path.startswith("/api/v1/auth") or path == "/health":
                operation.setdefault("security", [])

            if not operation.get("summary") and operation.get("operationId"):
                operation["summary"] = (
                    str(operation["operationId"]).replace("_", " ").strip()
                )

    existing_tag_names = {
        t.get("name") for t in schema.get("tags") or [] if isinstance(t, dict)
    }
    tag_list = list(schema.get("tags") or [])
    for meta in TAG_METADATA:
        if meta["name"] in used_tags and meta["name"] not in existing_tag_names:
            tag_list.append(meta)
            existing_tag_names.add(meta["name"])
    for name in sorted(used_tags):
        if name not in existing_tag_names:
            tag_list.append({"name": name})
            existing_tag_names.add(name)
    schema["tags"] = tag_list

    if public_only:
        # Exporter strips non-public paths separately; keep hook for callers.
        pass

    return schema


def install_custom_openapi(app: FastAPI) -> None:
    """Replace FastAPI's default OpenAPI generator with an enriched one."""

    def custom_openapi() -> dict[str, Any]:
        if app.openapi_schema is not None:
            return app.openapi_schema
        schema = get_openapi(
            title=app.title,
            version=app.version,
            description=app.description,
            routes=app.routes,
        )
        enrich_openapi(schema)
        app.openapi_schema = schema
        return app.openapi_schema

    app.openapi = custom_openapi  # type: ignore[method-assign]
