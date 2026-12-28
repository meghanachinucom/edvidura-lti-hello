"""Generate iOS/mobile handoff Postman Collection v2.1 + environments + coverage.

Source of truth: docs/edvidura-app-api.openapi.json (no invented endpoints).

Outputs:
  docs/postman/EdVidura-Mobile-API.postman_collection.json
  docs/postman/EdVidura-*.postman_environment.json
  docs/MOBILE_API_COVERAGE.md  (table regenerated here)

Usage:
  python scripts/export_app_openapi.py   # optional refresh
  python scripts/generate_mobile_postman.py
"""

from __future__ import annotations

import json
import re
import sys
import uuid
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.openapi_roles import roles_for  # noqa: E402

CONTRACT = ROOT / "docs" / "edvidura-app-api.openapi.json"
OUT_DIR = ROOT / "docs" / "postman"
COLLECTION_OUT = OUT_DIR / "EdVidura-Mobile-API.postman_collection.json"
COVERAGE_OUT = ROOT / "docs" / "MOBILE_API_COVERAGE.md"
COLLECTION_ID = "b7e2c1a0-4d5e-4f6a-9b8c-1a2d3e4f5a6b"
HTTP_METHODS = {"get", "post", "put", "patch", "delete", "options", "head"}

FOLDERS: tuple[str, ...] = (
    "01 — Health and System",
    "02 — Authentication",
    "03 — Student",
    "04 — Courses and Learning",
    "05 — Quizzes and Assessments",
    "06 — Assignments",
    "07 — Attendance",
    "08 — Notifications and Messaging",
    "09 — Teacher",
    "10 — Administrator",
    "11 — File and Media",
    "12 — Error and Security Tests",
)

# Path rules evaluated in order (first match wins).
_PATH_RULES: list[tuple[str, Any]] = [
    (
        "01 — Health and System",
        lambda p, _m: p in {"/health", "/api/v1/app/health"}
        or p.endswith("/ui-registry")
        or "/airgap" in p,
    ),
    (
        "02 — Authentication",
        lambda p, _m: p.startswith("/api/v1/auth"),
    ),
    (
        "11 — File and Media",
        lambda p, _m: "/api/v1/app/files" in p,
    ),
    (
        "10 — Administrator",
        lambda p, _m: "/school-admin" in p
        or p.startswith("/api/v1/app/institution")
        or p.startswith("/api/v1/app/blocks"),
    ),
    (
        "05 — Quizzes and Assessments",
        lambda p, _m: "/api/v1/app/quiz" in p or p.endswith("/attempts") or "/attempts/" in p,
    ),
    (
        "06 — Assignments",
        lambda p, _m: "/assignments" in p or "/practice-journey" in p or p.endswith("/grades"),
    ),
    (
        "09 — Teacher",
        lambda p, _m: any(
            seg in p
            for seg in (
                "/teachers",
                "/teacher/",
                "/classes",
                "/students",
                "/analytics",
                "/roster",
                "/cat",
                "/audit-pro",
                "/workforce",
                "/dct/",
                "/studio/",
                "/iq-review",
                "/groups",
                "/ai/",
                "/sme/",
                "/curriculum/",
            )
        ),
    ),
    (
        "03 — Student",
        lambda p, m: p
        in {
            "/api/v1/app/session",
            "/api/v1/app/home",
            "/api/v1/app/progress",
            "/api/v1/app/plan",
            "/api/v1/app/flashcards",
            "/api/v1/app/skills-passport",
            "/api/v1/app/learner/passport",
            "/api/v1/app/ple/difference-plan",
        }
        or p.startswith("/api/v1/app/coach")
        or p.startswith("/api/v1/app/tutor/")
        or (p.startswith("/api/v1/app/learner/") and "/manuals" not in p),
    ),
    (
        "09 — Teacher",
        lambda p, m: p.startswith("/api/v1/app/lessons")
        and m.upper() in {"POST", "PUT", "PATCH", "DELETE"},
    ),
    (
        "04 — Courses and Learning",
        lambda p, _m: any(
            seg in p
            for seg in (
                "/lessons",
                "/manuals",
                "/micro",
                "/pravachana",
                "/labs",
                "/xr/",
                "/voice/",
                "/document-search",
                "/deep-link",
            )
        ),
    ),
]


_TOKEN_SCRIPT = r"""
const loc = pm.response.headers.get('Location') || '';
const m = loc.match(/[?&]code=([^&]+)/);
if (!m) {
  console.warn('No exchange code in Location; status=' + pm.response.code);
  return;
}
const code = decodeURIComponent(m[1]);
pm.collectionVariables.set('exchange_code', code);
pm.environment.set('exchange_code', code);
pm.sendRequest({
  url: (pm.environment.get('base_url') || pm.collectionVariables.get('base_url') || pm.collectionVariables.get('baseUrl')) + '/api/v1/auth/exchange',
  method: 'POST',
  header: {'Content-Type': 'application/json', 'Accept': 'application/json'},
  body: { mode: 'raw', raw: JSON.stringify({ code }) }
}, function (err, res) {
  if (err) { console.warn(err); return; }
  let body = {};
  try { body = res.json() || {}; } catch (e) { console.warn(e); return; }
  const data = body.data || {};
  const token = data.token || '';
  if (!token) { console.warn('exchange missing token', body); return; }
  const keys = ['access_token', 'bearerToken'];
  keys.forEach(function (k) {
    pm.collectionVariables.set(k, token);
    pm.environment.set(k, token);
  });
  if (data.tenant_id) {
    pm.collectionVariables.set('tenant_id', data.tenant_id);
    pm.environment.set('tenant_id', data.tenant_id);
  }
  if (data.subject) {
    pm.collectionVariables.set('user_id', data.subject);
    pm.environment.set('user_id', data.subject);
  }
  if (data.class_id) {
    pm.collectionVariables.set('class_id', data.class_id);
    pm.environment.set('class_id', data.class_id);
  }
  if (data.course_id) {
    pm.collectionVariables.set('course_id', data.course_id);
    pm.environment.set('course_id', data.course_id);
  }
  console.log('Session token stored (access_token). refresh_token is not used by this API.');
});
"""

_EXCHANGE_SCRIPT = r"""
pm.test('Exchange returns envelope', function () {
  pm.expect(pm.response.code).to.eql(200);
  const body = pm.response.json();
  pm.expect(body.ok).to.eql(true);
  pm.expect(body.data.token).to.be.a('string').and.not.empty;
});
const body = pm.response.json() || {};
const data = body.data || {};
if (data.token) {
  ['access_token', 'bearerToken'].forEach(function (k) {
    pm.collectionVariables.set(k, data.token);
    pm.environment.set(k, data.token);
  });
}
if (data.tenant_id) {
  pm.collectionVariables.set('tenant_id', data.tenant_id);
  pm.environment.set('tenant_id', data.tenant_id);
}
if (data.subject) {
  pm.collectionVariables.set('user_id', data.subject);
  pm.environment.set('user_id', data.subject);
}
"""

_LOGOUT_SCRIPT = r"""
pm.test('Logout accepted', function () {
  pm.expect(pm.response.code).to.be.oneOf([200, 204]);
});
['access_token', 'bearerToken', 'exchange_code', 'refresh_token'].forEach(function (k) {
  pm.collectionVariables.set(k, '');
  pm.environment.set(k, '');
});
"""

_ENVELOPE_TESTS = r"""
pm.test('HTTP status in expected set', function () {
  pm.expect(pm.response.code).to.be.oneOf([200, 201, 204, 400, 401, 403, 404, 406, 409, 422, 429, 501]);
});
pm.test('Response time under 8s', function () {
  pm.expect(pm.response.responseTime).to.be.below(8000);
});
const ct = pm.response.headers.get('Content-Type') || '';
if (pm.response.code !== 204 && pm.response.text()) {
  pm.test('JSON content-type when body present', function () {
    pm.expect(ct.toLowerCase()).to.include('application/json');
  });
  const body = pm.response.json();
  if (body && Object.prototype.hasOwnProperty.call(body, 'ok')) {
    if (pm.response.code >= 200 && pm.response.code < 300) {
      pm.test('Envelope ok=true', function () {
        pm.expect(body.ok).to.eql(true);
        pm.expect(body.error).to.eql(null);
      });
    } else {
      pm.test('Envelope ok=false on error', function () {
        pm.expect(body.ok).to.eql(false);
        pm.expect(body.error).to.be.an('object');
        pm.expect(body.error).to.have.property('code');
        pm.expect(body.error).to.have.property('message');
      });
    }
  }
}
"""


def _load() -> dict[str, Any]:
    if not CONTRACT.is_file():
        raise SystemExit(f"Missing {CONTRACT} — run scripts/export_app_openapi.py first")
    return json.loads(CONTRACT.read_text(encoding="utf-8"))


def _folder_for(path: str, method: str) -> str:
    for name, pred in _PATH_RULES:
        if pred(path, method):
            return name
    # Remaining App API → Courses and Learning as catch-all content surface
    if path.startswith("/api/v1/app"):
        return "04 — Courses and Learning"
    return "01 — Health and System"


def _path_to_url(path: str) -> dict[str, Any]:
    segments = []
    for part in path.lstrip("/").split("/"):
        m = re.fullmatch(r"\{([^}]+)\}", part)
        if m:
            key = m.group(1)
            segments.append(f":{key}")
        else:
            segments.append(part)
    raw = "{{base_url}}" + path
    # Substitute path params with collection vars when known
    for key in ("lesson_id", "manual_id", "class_id", "file_id", "attempt_id", "course_id"):
        raw = raw.replace("{" + key + "}", "{{" + key + "}}")
        # also generic {id}-style already covered by :param in path array
    return {
        "raw": "{{base_url}}" + re.sub(r"\{([^}]+)\}", r"{{\1}}", path),
        "host": ["{{base_url}}"],
        "path": [
            f"{{{{{m.group(1)}}}}}" if (m := re.fullmatch(r"\{([^}]+)\}", part)) else part
            for part in path.lstrip("/").split("/")
        ],
    }


def _example_from_schema(schema: dict[str, Any] | None, components: dict[str, Any]) -> Any:
    if not schema:
        return None
    if "$ref" in schema:
        name = str(schema["$ref"]).rsplit("/", 1)[-1]
        return _example_from_schema((components.get("schemas") or {}).get(name), components)
    if "example" in schema:
        return schema["example"]
    if "default" in schema:
        return schema["default"]
    t = schema.get("type")
    if "properties" in schema:
        out = {}
        for key, prop in schema["properties"].items():
            val = _example_from_schema(prop, components)
            if val is not None:
                out[key] = val
        return out or {}
    if t == "array":
        item = _example_from_schema(schema.get("items") or {}, components)
        return [item] if item is not None else []
    if t == "boolean":
        return False
    if t in {"integer", "number"}:
        return 0
    if t == "string":
        enum = schema.get("enum")
        return enum[0] if enum else "string"
    return None


def _request_body(operation: dict[str, Any], components: dict[str, Any]) -> dict[str, Any] | None:
    content = (operation.get("requestBody") or {}).get("content") or {}
    app_json = content.get("application/json") or {}
    schema = app_json.get("schema")
    if not schema:
        # multipart?
        if content.get("multipart/form-data"):
            return {
                "mode": "formdata",
                "formdata": [
                    {
                        "key": "file",
                        "type": "file",
                        "src": [],
                        "description": "Synthetic upload — never use real student files in shared collections.",
                    }
                ],
            }
        return None
    example = app_json.get("example")
    if example is None:
        example = _example_from_schema(schema, components)
    return {
        "mode": "raw",
        "raw": json.dumps(example if example is not None else {}, indent=2),
        "options": {"raw": {"language": "json"}},
    }


def _query_params(operation: dict[str, Any]) -> list[dict[str, Any]]:
    params = []
    for p in operation.get("parameters") or []:
        if p.get("in") != "query":
            continue
        params.append(
            {
                "key": p.get("name", ""),
                "value": "",
                "description": (p.get("description") or "")[:500],
                "disabled": not p.get("required", False),
            }
        )
    return params


def _auth_bearer() -> dict[str, Any]:
    return {
        "type": "bearer",
        "bearer": [{"key": "token", "value": "{{access_token}}", "type": "string"}],
    }


def _professional_name(method: str, path: str, summary: str | None) -> str:
    s = (summary or "").strip()
    if s:
        s = re.sub(r"^App\s+", "", s)
        return s
    parts = [p for p in path.strip("/").split("/") if not p.startswith("{")]
    tail = " ".join(parts[-2:] if len(parts) >= 2 else parts[-1:])
    verb = {
        "get": "Get",
        "post": "Create",
        "put": "Update",
        "patch": "Update",
        "delete": "Delete",
    }.get(method.lower(), method.upper())
    label = re.sub(r"[-_]+", " ", tail).strip().title()
    return f"{verb} {label}".strip()


def _success_example(operation: dict[str, Any]) -> dict[str, Any] | None:
    responses = operation.get("responses") or {}
    for code in ("200", "201"):
        resp = responses.get(code) or {}
        content = (resp.get("content") or {}).get("application/json") or {}
        if "example" in content:
            return {"name": f"{code} example", "status": code, "body": content["example"]}
        if "examples" in content:
            for ename, ex in content["examples"].items():
                val = ex.get("value") if isinstance(ex, dict) else ex
                return {"name": str(ename), "status": code, "body": val}
    return None


def _make_item(
    *,
    name: str,
    method: str,
    path: str,
    operation: dict[str, Any],
    components: dict[str, Any],
    roles: list[str],
    extra_tests: str | None = None,
) -> dict[str, Any]:
    url = _path_to_url(path)
    query = _query_params(operation)
    if query:
        url["query"] = query

    desc_parts = [
        (operation.get("description") or operation.get("summary") or "").strip(),
        f"**Method:** `{method.upper()}` `{path}`",
        f"**Roles:** {', '.join(roles) if roles else 'unspecified'}",
        "**Auth:** Bearer `access_token` (session token from LTI / exchange). "
        "Alternate header: `X-EdVidura-Token`. Query `?token=` is disabled on production-like hosts.",
        "**Tenant:** Taken from the authenticated session — never send a client-chosen tenant_id.",
        "**Success envelope:** `{ ok: true, data, error: null, meta? }`",
        "**Error envelope:** `{ ok: false, data: null, error: { code, message, details? } }`",
    ]
    ex = _success_example(operation)
    if ex and ex.get("body") is not None:
        desc_parts.append(
            "**Example success body (synthetic / schema-derived):**\n```json\n"
            + json.dumps(ex["body"], indent=2)[:2500]
            + "\n```"
        )

    public = path in {"/health", "/api/v1/app/health"} or path.startswith(
        "/api/v1/auth/demo-launch"
    ) or path.startswith("/api/v1/auth/exchange")
    needs_auth = not public

    request: dict[str, Any] = {
        "method": method.upper(),
        "header": [{"key": "Accept", "value": "application/json"}],
        "url": url,
        "description": "\n\n".join(p for p in desc_parts if p),
        "auth": _auth_bearer() if needs_auth else {"type": "noauth"},
    }
    body = _request_body(operation, components)
    if body and method.lower() not in {"get", "head"}:
        if body.get("mode") == "raw":
            request["header"].append({"key": "Content-Type", "value": "application/json"})
        request["body"] = body

    tests = _ENVELOPE_TESTS
    if extra_tests:
        tests = tests + "\n" + extra_tests

    return {
        "name": name,
        "event": [
            {
                "listen": "test",
                "script": {"type": "text/javascript", "exec": tests.splitlines()},
            }
        ],
        "request": request,
        "response": [],
    }


def _token_request(label: str, persona: str, role: str) -> dict[str, Any]:
    return {
        "name": label,
        "event": [
            {
                "listen": "test",
                "script": {"type": "text/javascript", "exec": _TOKEN_SCRIPT.splitlines()},
            }
        ],
        "protocolProfileBehavior": {"followRedirects": False},
        "request": {
            "auth": {"type": "noauth"},
            "method": "GET",
            "header": [{"key": "Accept", "value": "*/*"}],
            "url": {
                "raw": f"{{{{base_url}}}}/api/v1/auth/demo-launch?persona={persona}",
                "host": ["{{base_url}}"],
                "path": ["api", "v1", "auth", "demo-launch"],
                "query": [
                    {
                        "key": "persona",
                        "value": persona,
                        "description": f"Synthetic {role} (local/demo with DEMO_LAUNCH_ENABLED)",
                    }
                ],
            },
            "description": (
                f"Obtain a short-lived exchange `code` for a synthetic **{role}** session, "
                "then automatically POST `/api/v1/auth/exchange` and store `access_token`.\n\n"
                "**Not** username/password login. There is no refresh_token.\n"
                "Blocked on production-like hosts unless `DEMO_LAUNCH_ENABLED=1`.\n"
                "Never ship demo-launch into the App Store client."
            ),
        },
        "response": [],
    }


def _not_implemented_folder(name: str, explanation: str) -> dict[str, Any]:
    return {
        "name": name,
        "description": explanation,
        "item": [
            {
                "name": "NOT IMPLEMENTED — see description",
                "request": {
                    "auth": {"type": "noauth"},
                    "method": "GET",
                    "header": [{"key": "Accept", "value": "application/json"}],
                    "url": {
                        "raw": "{{base_url}}/api/v1/app/health",
                        "host": ["{{base_url}}"],
                        "path": ["api", "v1", "app", "health"],
                    },
                    "description": explanation,
                },
                "event": [
                    {
                        "listen": "test",
                        "script": {
                            "type": "text/javascript",
                            "exec": [
                                "pm.test('Placeholder only — feature not in OpenAPI', function () {",
                                "  pm.expect(true).to.eql(true);",
                                "});",
                            ],
                        },
                    }
                ],
                "response": [],
            }
        ],
    }


def _security_folder() -> dict[str, Any]:
    return {
        "name": "12 — Error and Security Tests",
        "description": (
            "Negative cases for mobile QA. Use Local or Demo only.\n"
            "Platform `ADMIN_API_KEY` / `DEMO_ACCESS_CODE` must never ship in the iOS app."
        ),
        "item": [
            {
                "name": "Missing authentication → 401",
                "event": [
                    {
                        "listen": "test",
                        "script": {
                            "type": "text/javascript",
                            "exec": [
                                "pm.test('Unauthorized', function () { pm.expect(pm.response.code).to.eql(401); });",
                                "const b = pm.response.json();",
                                "pm.test('Envelope error', function () { pm.expect(b.ok).to.eql(false); pm.expect(b.error.code).to.be.a('string'); });",
                            ],
                        },
                    }
                ],
                "request": {
                    "auth": {"type": "noauth"},
                    "method": "GET",
                    "header": [{"key": "Accept", "value": "application/json"}],
                    "url": {
                        "raw": "{{base_url}}/api/v1/app/session",
                        "host": ["{{base_url}}"],
                        "path": ["api", "v1", "app", "session"],
                    },
                    "description": "No Bearer → `auth_required`.",
                },
                "response": [],
            },
            {
                "name": "Invalid token → 401",
                "event": [
                    {
                        "listen": "test",
                        "script": {
                            "type": "text/javascript",
                            "exec": [
                                "pm.test('Unauthorized', function () { pm.expect(pm.response.code).to.eql(401); });",
                            ],
                        },
                    }
                ],
                "request": {
                    "auth": {
                        "type": "bearer",
                        "bearer": [
                            {
                                "key": "token",
                                "value": "invalid-synthetic-token-not-real",
                                "type": "string",
                            }
                        ],
                    },
                    "method": "GET",
                    "header": [{"key": "Accept", "value": "application/json"}],
                    "url": {
                        "raw": "{{base_url}}/api/v1/app/session",
                        "host": ["{{base_url}}"],
                        "path": ["api", "v1", "app", "session"],
                    },
                    "description": "Garbage Bearer token.",
                },
                "response": [],
            },
            {
                "name": "Invalid exchange code → 401",
                "event": [
                    {
                        "listen": "test",
                        "script": {
                            "type": "text/javascript",
                            "exec": [
                                "pm.test('Invalid code', function () { pm.expect(pm.response.code).to.eql(401); });",
                            ],
                        },
                    }
                ],
                "request": {
                    "auth": {"type": "noauth"},
                    "method": "POST",
                    "header": [
                        {"key": "Accept", "value": "application/json"},
                        {"key": "Content-Type", "value": "application/json"},
                    ],
                    "body": {
                        "mode": "raw",
                        "raw": '{\n  "code": "0000000000000000invalidcode00000000"\n}',
                        "options": {"raw": {"language": "json"}},
                    },
                    "url": {
                        "raw": "{{base_url}}/api/v1/auth/exchange",
                        "host": ["{{base_url}}"],
                        "path": ["api", "v1", "auth", "exchange"],
                    },
                    "description": "Single-use codes expire quickly; invalid → `invalid_code`.",
                },
                "response": [],
            },
            {
                "name": "Admin persona via GET demo-launch → 404",
                "event": [
                    {
                        "listen": "test",
                        "script": {
                            "type": "text/javascript",
                            "exec": [
                                "pm.test('Privileged GET denied', function () { pm.expect(pm.response.code).to.eql(404); });",
                            ],
                        },
                    }
                ],
                "protocolProfileBehavior": {"followRedirects": False},
                "request": {
                    "auth": {"type": "noauth"},
                    "method": "GET",
                    "header": [{"key": "Accept", "value": "*/*"}],
                    "url": {
                        "raw": "{{base_url}}/api/v1/auth/demo-launch?persona=admin",
                        "host": ["{{base_url}}"],
                        "path": ["api", "v1", "auth", "demo-launch"],
                        "query": [{"key": "persona", "value": "admin"}],
                    },
                    "description": (
                        "School-admin cannot be minted via GET. "
                        "Do not put DEMO_ACCESS_CODE in the mobile app."
                    ),
                },
                "response": [],
            },
            {
                "name": "Student token → teacher analytics (expect 403)",
                "event": [
                    {
                        "listen": "test",
                        "script": {
                            "type": "text/javascript",
                            "exec": [
                                "pm.test('Forbidden or auth', function () { pm.expect(pm.response.code).to.be.oneOf([401, 403]); });",
                            ],
                        },
                    }
                ],
                "request": {
                    "auth": _auth_bearer(),
                    "method": "GET",
                    "header": [{"key": "Accept", "value": "application/json"}],
                    "url": {
                        "raw": "{{base_url}}/api/v1/app/analytics",
                        "host": ["{{base_url}}"],
                        "path": ["api", "v1", "app", "analytics"],
                    },
                    "description": (
                        "Run **Obtain learner (student) token** first. "
                        "Learners must not receive teacher analytics."
                    ),
                },
                "response": [],
            },
        ],
    }


def _auth_folder() -> dict[str, Any]:
    exchange_item = {
        "name": "Exchange launch code → session token",
        "event": [
            {
                "listen": "test",
                "script": {
                    "type": "text/javascript",
                    "exec": _EXCHANGE_SCRIPT.splitlines(),
                },
            }
        ],
        "request": {
            "auth": {"type": "noauth"},
            "method": "POST",
            "header": [
                {"key": "Accept", "value": "application/json"},
                {"key": "Content-Type", "value": "application/json"},
            ],
            "body": {
                "mode": "raw",
                "raw": '{\n  "code": "{{exchange_code}}"\n}',
                "options": {"raw": {"language": "json"}},
            },
            "url": {
                "raw": "{{base_url}}/api/v1/auth/exchange",
                "host": ["{{base_url}}"],
                "path": ["api", "v1", "auth", "exchange"],
            },
            "description": (
                "Redeem a one-time launch `code` (from LTI redirect or demo-launch Location) "
                "for `{ ok, data: { token, tenant_id, subject, is_instructor, ... } }`.\n\n"
                "**There is no password login, registration, refresh token, or forgot-password API "
                "on `/api/v1/app`.** Mobile clients receive a token after Moodle LTI (or demo) launch."
            ),
        },
        "response": [],
    }
    logout_item = {
        "name": "Logout (clear server session cookie)",
        "event": [
            {
                "listen": "test",
                "script": {
                    "type": "text/javascript",
                    "exec": _LOGOUT_SCRIPT.splitlines(),
                },
            }
        ],
        "request": {
            "auth": _auth_bearer(),
            "method": "POST",
            "header": [{"key": "Accept", "value": "application/json"}],
            "url": {
                "raw": "{{base_url}}/api/v1/auth/logout",
                "host": ["{{base_url}}"],
                "path": ["api", "v1", "auth", "logout"],
            },
            "description": (
                "Clears LTI/session cookies server-side. Postman test script also clears "
                "`access_token` / `bearerToken` variables. Client must discard the stored token."
            ),
        },
        "response": [],
    }
    return {
        "name": "02 — Authentication",
        "description": (
            "## Mobile auth model (actual)\n\n"
            "1. User launches from Moodle LTI (or reviewer uses demo-launch on demo/local).\n"
            "2. App captures `?code=` and POSTs `/api/v1/auth/exchange`.\n"
            "3. Store `data.token` as Bearer for `/api/v1/app/*`.\n"
            "4. **No** refresh_token, registration, or password reset on this API.\n"
            "5. Ops Keycloak `/auth/login` is **not** the learner mobile path.\n"
            "6. Never embed `ADMIN_API_KEY` or `DEMO_ACCESS_CODE` in the iOS binary."
        ),
        "item": [
            {
                "name": "Bootstrap (local / demo only)",
                "item": [
                    _token_request("Obtain learner (student) token", "learner", "student"),
                    _token_request(
                        "Obtain instructor (teacher) token", "instructor", "teacher"
                    ),
                ],
            },
            {
                "name": "Session lifecycle",
                "item": [exchange_item, logout_item],
            },
            {
                "name": "Not supported on mobile App API",
                "description": (
                    "These classic LMS auth endpoints are **not implemented** under `/api/v1` "
                    "for learners: Login (password), Registration, Refresh token, "
                    "Forgot password, Reset password, Change password."
                ),
                "item": [],
            },
        ],
    }


def build_collection(contract: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, str]]]:
    components = contract.get("components") or {}
    buckets: dict[str, list[dict[str, Any]]] = {name: [] for name in FOLDERS}
    coverage_rows: list[dict[str, str]] = []

    for path, item in sorted((contract.get("paths") or {}).items()):
        if not isinstance(item, dict):
            continue
        for method, operation in item.items():
            if method.lower() not in HTTP_METHODS or not isinstance(operation, dict):
                continue
            # Auth ops assembled manually in folder 02 (except we still document them)
            if path.startswith("/api/v1/auth"):
                roles = ["public"]
                coverage_rows.append(
                    {
                        "module": "02 — Authentication",
                        "endpoint": path,
                        "method": method.upper(),
                        "auth": "none",
                        "role": "public",
                        "documented": "yes",
                        "tested": "scripts",
                    }
                )
                continue

            roles = list(operation.get("x-edvidura-roles") or roles_for(method, path))
            folder = _folder_for(path, method)
            name = _professional_name(
                method, path, operation.get("summary") or operation.get("operationId")
            )
            buckets[folder].append(
                _make_item(
                    name=name,
                    method=method,
                    path=path,
                    operation=operation,
                    components=components,
                    roles=roles,
                )
            )
            coverage_rows.append(
                {
                    "module": folder,
                    "endpoint": path,
                    "method": method.upper(),
                    "auth": "bearer" if path.startswith("/api/v1/app") and path not in {"/api/v1/app/health"} else "none",
                    "role": ",".join(roles),
                    "documented": "yes",
                    "tested": "envelope",
                }
            )

    items: list[dict[str, Any]] = []
    for folder in FOLDERS:
        if folder == "02 — Authentication":
            items.append(_auth_folder())
            continue
        if folder == "07 — Attendance":
            items.append(
                _not_implemented_folder(
                    folder,
                    "No attendance REST resources exist in OpenAPI (`/api/v1/app`). "
                    "Do not invent mobile attendance APIs until backend ships them.",
                )
            )
            coverage_rows.append(
                {
                    "module": folder,
                    "endpoint": "(none)",
                    "method": "—",
                    "auth": "—",
                    "role": "—",
                    "documented": "gap",
                    "tested": "n/a",
                }
            )
            continue
        if folder == "08 — Notifications and Messaging":
            items.append(
                _not_implemented_folder(
                    folder,
                    "No `/api/v1/app/notifications` or messaging endpoints are implemented "
                    "(OpenAPI tag reserved only). PeBL chapter discussions live under manuals.",
                )
            )
            coverage_rows.append(
                {
                    "module": folder,
                    "endpoint": "(none)",
                    "method": "—",
                    "auth": "—",
                    "role": "—",
                    "documented": "gap",
                    "tested": "n/a",
                }
            )
            continue
        if folder == "12 — Error and Security Tests":
            items.append(_security_folder())
            continue

        reqs = sorted(buckets.get(folder) or [], key=lambda x: x["name"].lower())
        if not reqs:
            continue
        items.append(
            {
                "name": folder,
                "description": (
                    f"Implemented App API operations for **{folder}**. "
                    "All requests use the `{ok,data,error}` envelope unless noted."
                ),
                "item": reqs,
            }
        )

    collection = {
        "info": {
            "_postman_id": COLLECTION_ID,
            "name": "EdVidura LMS — Mobile API",
            "description": (
                "Developer-ready Postman collection for EdVidura LMS **mobile / iOS** integration.\n\n"
                "Source of truth: `docs/edvidura-app-api.openapi.json` "
                "(regenerate via `python scripts/generate_mobile_postman.py`).\n\n"
                "**Auth:** Bearer session token from `POST /api/v1/auth/exchange` "
                "(after Moodle LTI or demo-launch). **No** refresh tokens.\n\n"
                "**Out of scope for iOS:** platform admin `X-Admin-Key` routes, "
                "HTML/Jinja shell, production secrets.\n\n"
                "See `docs/MOBILE_API_HANDOFF.md` and `docs/MOBILE_API_COVERAGE.md`."
            ),
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "auth": _auth_bearer(),
        "event": [
            {
                "listen": "prerequest",
                "script": {
                    "type": "text/javascript",
                    "exec": [
                        "// Prefer environment base_url; keep collection baseUrl in sync.",
                        "const b = pm.environment.get('base_url') || pm.collectionVariables.get('base_url') || pm.collectionVariables.get('baseUrl');",
                        "if (b) {",
                        "  pm.collectionVariables.set('base_url', b);",
                        "  pm.collectionVariables.set('baseUrl', b);",
                        "}",
                    ],
                },
            }
        ],
        "variable": [
            {"key": "base_url", "value": "http://127.0.0.1:8000"},
            {"key": "baseUrl", "value": "http://127.0.0.1:8000"},
            {"key": "access_token", "value": ""},
            {"key": "bearerToken", "value": ""},
            {"key": "refresh_token", "value": ""},
            {"key": "exchange_code", "value": ""},
            {"key": "user_id", "value": ""},
            {"key": "tenant_id", "value": ""},
            {"key": "class_id", "value": ""},
            {"key": "course_id", "value": ""},
            {"key": "lesson_id", "value": ""},
            {"key": "manual_id", "value": ""},
            {"key": "file_id", "value": ""},
            {"key": "attempt_id", "value": ""},
            {"key": "proposal_id", "value": ""},
            {"key": "pack_id", "value": ""},
            {"key": "plan_id", "value": ""},
            {"key": "episode_id", "value": ""},
            {"key": "question_id", "value": ""},
            {"key": "bookmark_id", "value": ""},
            {"key": "beat_id", "value": ""},
        ],
        "item": items,
    }
    return collection, coverage_rows


def _env(name: str, base_url: str, *, production_template: bool = False) -> dict[str, Any]:
    values = [
        {"key": "base_url", "value": base_url, "type": "default", "enabled": True},
        {"key": "baseUrl", "value": base_url, "type": "default", "enabled": True},
        {"key": "access_token", "value": "", "type": "secret", "enabled": True},
        {"key": "bearerToken", "value": "", "type": "secret", "enabled": True},
        {"key": "refresh_token", "value": "", "type": "secret", "enabled": True},
        {"key": "exchange_code", "value": "", "type": "secret", "enabled": True},
        {"key": "user_id", "value": "", "type": "default", "enabled": True},
        {"key": "tenant_id", "value": "", "type": "default", "enabled": True},
        {"key": "class_id", "value": "", "type": "default", "enabled": True},
        {"key": "course_id", "value": "", "type": "default", "enabled": True},
        {"key": "lesson_id", "value": "", "type": "default", "enabled": True},
        {"key": "manual_id", "value": "", "type": "default", "enabled": True},
        {"key": "file_id", "value": "", "type": "default", "enabled": True},
    ]
    if production_template:
        values.append(
            {
                "key": "NOTE",
                "value": "TEMPLATE ONLY — do not paste production secrets into Git",
                "type": "default",
                "enabled": True,
            }
        )
    return {
        "id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"edvidura-mobile-env:{name}")),
        "name": name,
        "values": values,
        "_postman_variable_scope": "environment",
    }


def write_environments() -> list[Path]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    specs = [
        ("EdVidura-Local.postman_environment.json", "EdVidura Local", "http://127.0.0.1:8000", False),
        (
            "EdVidura-Demo.postman_environment.json",
            "EdVidura Demo",
            "https://edvidura-demo-app-production.up.railway.app",
            False,
        ),
        (
            "EdVidura-Staging.postman_environment.json",
            "EdVidura Staging",
            "https://YOUR-STAGING-HOST.example",
            False,
        ),
        (
            "EdVidura-Production-Template.postman_environment.json",
            "EdVidura Production (TEMPLATE)",
            "https://YOUR-PRODUCTION-HOST.example",
            True,
        ),
    ]
    paths = []
    for filename, name, url, prod in specs:
        path = OUT_DIR / filename
        path.write_text(
            json.dumps(_env(name, url, production_template=prod), indent=2) + "\n",
            encoding="utf-8",
        )
        paths.append(path)
    return paths


def write_coverage(rows: list[dict[str, str]], collection: dict[str, Any]) -> None:
    implemented = [r for r in rows if r["endpoint"] != "(none)"]
    gaps = [r for r in rows if r["documented"] == "gap"]
    lines = [
        "# EdVidura Mobile API — Coverage",
        "",
        "Generated by `scripts/generate_mobile_postman.py` from "
        "`docs/edvidura-app-api.openapi.json`.",
        "",
        f"- OpenAPI operations documented in collection: **{len(implemented)}**",
        f"- Explicit product gaps (requested by mobile IA, not in backend): **{len(gaps)}**",
        "- Auth model: Bearer session token after LTI / `POST /api/v1/auth/exchange` "
        "(**no** refresh token, password login, or registration on App API).",
        "- Platform admin (`X-Admin-Key`) is **excluded** from the mobile collection.",
        "",
        "## Module → endpoint",
        "",
        "| Module | Endpoint | Method | Auth | Role | Documented | Tested |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['module']} | `{r['endpoint']}` | {r['method']} | {r['auth']} | "
            f"{r['role']} | {r['documented']} | {r['tested']} |"
        )

    lines.extend(
        [
            "",
            "## Missing / not for iOS",
            "",
            "| Gap | Status | Notes |",
            "|---|---|---|",
            "| Password login / registration / refresh / forgot-password | Not implemented | Use Moodle LTI + exchange |",
            "| Attendance APIs | Not implemented | No OpenAPI paths |",
            "| Push notifications / inbox | Not implemented | Tag reserved only |",
            "| Assignment file submit workflow | Partial | `GET /assignments` + files API; no dedicated submit-assignment resource |",
            "| Platform admin tenants (`X-Admin-Key`) | Excluded | Server/ops only — never in mobile app |",
            "| HTML/Jinja `/teacher/*` shell | Excluded | SPA / App API only |",
            "",
            "## Role workflows (Postman)",
            "",
            "1. **Student:** folder `02` → Obtain learner token → `03` session/home/progress → "
            "`04` lessons/manuals → `05` quiz → `06` assignments.",
            "2. **Teacher:** Obtain instructor token → `09` dashboard/classes/students → "
            "`05` quiz bank/policy → `11` files.",
            "3. **School administrator:** App session with `is_school_admin` "
            "(demo requires POST + access code — **backend QA only**, not iOS). "
            "Use folder `10`. Never use platform `ADMIN_API_KEY` in the app.",
            "4. **Security:** folder `12` after obtaining a student token.",
            "",
            "## Regenerate",
            "",
            "```bash",
            "python scripts/export_app_openapi.py",
            "python scripts/generate_mobile_postman.py",
            "```",
            "",
        ]
    )
    COVERAGE_OUT.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    contract = _load()
    collection, rows = build_collection(contract)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    COLLECTION_OUT.write_text(
        json.dumps(collection, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    env_paths = write_environments()
    write_coverage(rows, collection)

    # Folder counts
    summary = []
    for folder in collection["item"]:
        n = len(folder.get("item") or [])
        if folder["name"].startswith("02"):
            n = sum(len(s.get("item") or []) for s in folder["item"] if s.get("item") is not None)
        summary.append(f"{folder['name']}:{n}")
    print(COLLECTION_OUT)
    print("  " + " | ".join(summary))
    for p in env_paths:
        print(p)
    print(COVERAGE_OUT)


if __name__ == "__main__":
    main()
