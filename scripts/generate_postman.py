"""Generate LMS Backend API Postman Collection v2.1 from OpenAPI.

Folder IA (professional LMS layout):

  01 - Authentication & Security
  02 - Users & Profiles
  03 - Courses
  04 - Enrollments
  05 - Learning Content
  06 - Assignments & Submissions
  07 - Quizzes & Assessments
  08 - Grades & Progress
  09 - Teacher Workspace
  10 - Student Dashboard
  11 - Admin Management
  12 - Notifications & Reports
  13 - System Health & Utilities

Plus role permission smoke folders (read-only pointers via description).

Usage:
  python scripts/export_app_openapi.py
  python scripts/generate_postman.py
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.openapi_roles import roles_for  # noqa: E402

CONTRACT = ROOT / "docs" / "edvidura-app-api.openapi.json"
OUTPUT = ROOT / "postman" / "generated" / "LMS-Backend-API.postman_collection.json"
# Keep legacy filename as a copy for existing imports.
LEGACY_OUTPUT = ROOT / "postman" / "generated" / "EdVidura-App-API.postman_collection.json"
COLLECTION_ID = "a1b2c3d4-e5f6-7890-abcd-ef1234567890"
HTTP_METHODS = {"get", "post", "put", "patch", "delete", "options", "head"}

LMS_FOLDERS: tuple[str, ...] = (
    "01 - Authentication & Security",
    "02 - Users & Profiles",
    "03 - Courses",
    "04 - Enrollments",
    "05 - Learning Content",
    "06 - Assignments & Submissions",
    "07 - Quizzes & Assessments",
    "08 - Grades & Progress",
    "09 - Teacher Workspace",
    "10 - Student Dashboard",
    "11 - Admin Management",
    "12 - Notifications & Reports",
    "13 - System Health & Utilities",
)

# OpenAPI tag → LMS folder
TAG_TO_FOLDER: dict[str, str] = {
    "Auth": "01 - Authentication & Security",
    "Health": "13 - System Health & Utilities",
    "Session": "02 - Users & Profiles",
    "Home": "10 - Student Dashboard",
    "Dashboard": "09 - Teacher Workspace",
    "Lessons": "03 - Courses",
    "Assignments": "06 - Assignments & Submissions",
    "Quizzes": "07 - Quizzes & Assessments",
    "Grades": "08 - Grades & Progress",
    "Progress": "08 - Grades & Progress",
    "Manuals": "05 - Learning Content",
    "Practice Journey": "10 - Student Dashboard",
    "Coach": "10 - Student Dashboard",
    "Tutor": "10 - Student Dashboard",
    "Flashcards": "10 - Student Dashboard",
    "AI": "09 - Teacher Workspace",
    "Skills": "03 - Courses",
    "Plans": "10 - Student Dashboard",
    "DCT": "09 - Teacher Workspace",
    "Classes": "04 - Enrollments",
    "Teachers": "09 - Teacher Workspace",
    "Students": "04 - Enrollments",
    "Roster": "04 - Enrollments",
    "Institution": "11 - Admin Management",
    "Admin": "11 - Admin Management",
    "Lego Blocks": "11 - Admin Management",
    "Analytics": "12 - Notifications & Reports",
    "Files": "05 - Learning Content",
    "Studio": "09 - Teacher Workspace",
    "Labs": "05 - Learning Content",
    "XR": "05 - Learning Content",
    "Voice": "05 - Learning Content",
    "Pravachana": "05 - Learning Content",
    "Microlearning": "05 - Learning Content",
    "CAT": "09 - Teacher Workspace",
    "Audit": "12 - Notifications & Reports",
    "Workforce": "09 - Teacher Workspace",
    "Deep Link": "01 - Authentication & Security",
    "Groups": "04 - Enrollments",
    "Search": "05 - Learning Content",
    "IQ Review": "09 - Teacher Workspace",
    "Airgap": "13 - System Health & Utilities",
    "Notifications": "12 - Notifications & Reports",
    "App": "13 - System Health & Utilities",
}

_TOKEN_SCRIPT = """\
const loc = pm.response.headers.get('Location') || '';
const m = loc.match(/[?&]code=([^&]+)/);
if (!m) {
  console.warn('No exchange code in Location; status=' + pm.response.code);
} else {
  const code = decodeURIComponent(m[1]);
  pm.sendRequest({
    url: pm.collectionVariables.get('baseUrl') + '/api/v1/auth/exchange',
    method: 'POST',
    header: {'Content-Type': 'application/json', 'Accept': 'application/json'},
    body: { mode: 'raw', raw: JSON.stringify({ code }) }
  }, function (err, res) {
    if (err) { console.warn(err); return; }
    const body = res.json() || {};
    const token = (body.data && body.data.token) || '';
    if (token) {
      pm.collectionVariables.set('bearerToken', token);
      pm.collectionVariables.set('access_token', token);
      pm.environment.set('bearerToken', token);
      pm.environment.set('access_token', token);
      console.log('access_token / bearerToken set via auth exchange');
    } else {
      console.warn('exchange missing token', body);
    }
  });
}
"""

_ENVELOPE_TESTS = """\
pm.test('Status is success or expected client error', function () {
  pm.expect(pm.response.code).to.be.oneOf([200, 201, 204, 400, 401, 403, 404, 409, 422, 501]);
});
pm.test('Response time < 5s', function () {
  pm.expect(pm.response.responseTime).to.be.below(5000);
});
if (pm.response.code >= 200 && pm.response.code < 300 && pm.response.text()) {
  const body = pm.response.json();
  if (body && Object.prototype.hasOwnProperty.call(body, 'ok')) {
    pm.test('App envelope ok=true', function () {
      pm.expect(body.ok).to.eql(true);
      pm.expect(body.error).to.eql(null);
    });
  }
}
"""


def _load() -> dict[str, Any]:
    if not CONTRACT.is_file():
        raise SystemExit(f"Missing {CONTRACT} — run scripts/export_app_openapi.py first")
    return json.loads(CONTRACT.read_text(encoding="utf-8"))


def _path_to_url(path: str) -> dict[str, Any]:
    segments = []
    for part in path.lstrip("/").split("/"):
        m = re.fullmatch(r"\{([^}]+)\}", part)
        segments.append(f":{m.group(1)}" if m else part)
    return {
        "raw": "{{baseUrl}}" + path,
        "host": ["{{baseUrl}}"],
        "path": segments,
    }


def _example_from_schema(schema: dict[str, Any] | None, components: dict[str, Any]) -> Any:
    if not schema:
        return None
    if "$ref" in schema:
        name = str(schema["$ref"]).rsplit("/", 1)[-1]
        return _example_from_schema(
            (components.get("schemas") or {}).get(name), components
        )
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
        return enum[0] if enum else ""
    return None


def _request_body(operation: dict[str, Any], components: dict[str, Any]) -> dict[str, Any] | None:
    content = (operation.get("requestBody") or {}).get("content") or {}
    app_json = content.get("application/json") or {}
    schema = app_json.get("schema")
    if not schema:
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
                "description": p.get("description") or "",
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
    """Prefer human titles; strip redundant 'App ' prefixes from OpenAPI summaries."""
    s = (summary or "").strip()
    if s:
        s = re.sub(r"^App\s+", "", s)
        # Title-case leftover operation ids like "Ai Author"
        if s == s.title() or " " in s:
            return s
    # Derive from method + last path segments
    parts = [p for p in path.strip("/").split("/") if not p.startswith("{")]
    tail = " ".join(parts[-2:] if len(parts) >= 2 else parts[-1:])
    verb = {
        "get": "Get",
        "post": "Create",
        "put": "Update",
        "patch": "Update",
        "delete": "Delete",
    }.get(method.lower(), method.upper())
    if method.lower() == "get" and not path.rstrip("/").split("/")[-1].startswith("{"):
        if tail.endswith("s") or "list" in tail.lower():
            verb = "List"
        else:
            verb = "Get"
    label = re.sub(r"[-_]+", " ", tail).strip().title()
    return f"{verb} {label}".strip()


def _make_item(
    *,
    name: str,
    method: str,
    path: str,
    operation: dict[str, Any],
    components: dict[str, Any],
    roles: list[str],
) -> dict[str, Any]:
    url = _path_to_url(path)
    query = _query_params(operation)
    if query:
        url["query"] = query
    desc = (operation.get("description") or operation.get("summary") or "").strip()
    if roles and "**Roles:**" not in desc:
        desc = f"{desc}\n\n**Roles:** {', '.join(roles)}".strip()

    needs_auth = path.startswith("/api/v1/app") or path.startswith("/api/v1/auth/logout")
    request: dict[str, Any] = {
        "method": method.upper(),
        "header": [{"key": "Accept", "value": "application/json"}],
        "url": url,
        "description": desc,
        "auth": _auth_bearer() if needs_auth and "auth/demo-launch" not in path and "auth/exchange" not in path else {"type": "noauth"},
    }
    body = _request_body(operation, components)
    if body and method.lower() not in {"get", "head"}:
        request["header"].append({"key": "Content-Type", "value": "application/json"})
        request["body"] = body

    return {
        "name": name,
        "event": [
            {
                "listen": "test",
                "script": {"type": "text/javascript", "exec": _ENVELOPE_TESTS.splitlines()},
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
                "script": {
                    "type": "text/javascript",
                    "exec": _TOKEN_SCRIPT.splitlines(),
                },
            }
        ],
        "protocolProfileBehavior": {"followRedirects": False},
        "request": {
            "auth": {"type": "noauth"},
            "method": "GET",
            "header": [{"key": "Accept", "value": "*/*"}],
            "url": {
                "raw": f"{{{{baseUrl}}}}/api/v1/auth/demo-launch?persona={persona}",
                "host": ["{{baseUrl}}"],
                "path": ["api", "v1", "auth", "demo-launch"],
                "query": [
                    {
                        "key": "persona",
                        "value": persona,
                        "description": f"{role} session (dev only)",
                    }
                ],
            },
            "description": (
                f"Dev-only. Exchanges redirect `code` into `access_token` / `bearerToken` "
                f"for a **{role}** session. Blocked in production-like unless DEMO_LAUNCH_ENABLED."
            ),
        },
        "response": [],
    }


def _auth_folder() -> dict[str, Any]:
    return {
        "name": "01 - Authentication & Security",
        "description": (
            "1. Run **Get Student / Teacher / Admin Token** (local/dev only).\n"
            "2. `access_token` is applied as Bearer on App API requests.\n"
            "3. Never commit real tokens or PII."
        ),
        "item": [
            {
                "name": "Tokens",
                "item": [
                    _token_request("Get Student Token", "learner", "student"),
                    _token_request("Get Teacher Token", "instructor", "teacher"),
                    _token_request("Get Admin Token", "admin", "admin"),
                ],
            },
            {
                "name": "Session Lifecycle",
                "item": [
                    {
                        "name": "Exchange Launch Code",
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
                                "raw": "{{baseUrl}}/api/v1/auth/exchange",
                                "host": ["{{baseUrl}}"],
                                "path": ["api", "v1", "auth", "exchange"],
                            },
                            "description": "POST short-lived launch code → Bearer quiz_token.",
                        },
                        "response": [],
                    },
                    {
                        "name": "Logout",
                        "request": {
                            "auth": _auth_bearer(),
                            "method": "POST",
                            "header": [{"key": "Accept", "value": "application/json"}],
                            "url": {
                                "raw": "{{baseUrl}}/api/v1/auth/logout",
                                "host": ["{{baseUrl}}"],
                                "path": ["api", "v1", "auth", "logout"],
                            },
                        },
                        "response": [],
                    },
                ],
            },
        ],
    }


def _folder_for_tag(tag: str) -> str:
    return TAG_TO_FOLDER.get(tag, "13 - System Health & Utilities")


def build_collection(contract: dict[str, Any]) -> dict[str, Any]:
    components = contract.get("components") or {}
    buckets: dict[str, list[dict[str, Any]]] = {name: [] for name in LMS_FOLDERS}

    for path, item in sorted((contract.get("paths") or {}).items()):
        if not isinstance(item, dict):
            continue
        for method, operation in item.items():
            if method.lower() not in HTTP_METHODS or not isinstance(operation, dict):
                continue
            # Auth/demo handled in folder 01
            if path.startswith("/api/v1/auth") or path == "/health":
                if path == "/health":
                    buckets["13 - System Health & Utilities"].append(
                        _make_item(
                            name="Health Check",
                            method=method,
                            path=path,
                            operation=operation,
                            components=components,
                            roles=["public"],
                        )
                    )
                continue

            roles = list(operation.get("x-edvidura-roles") or roles_for(method, path))
            tag = str((operation.get("tags") or ["App"])[0])
            folder = _folder_for_tag(tag)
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

    # Sort requests inside each folder by name
    items = [_auth_folder()]
    for folder in LMS_FOLDERS:
        if folder == "01 - Authentication & Security":
            continue
        reqs = sorted(buckets.get(folder) or [], key=lambda x: x["name"].lower())
        if not reqs:
            continue
        items.append(
            {
                "name": folder,
                "description": f"OpenAPI-tagged operations for {folder}.",
                "item": reqs,
            }
        )

    # Permission test guides (no duplicate requests — documentation folders)
    items.append(
        {
            "name": "14 - Role Permission Tests",
            "description": (
                "Use tokens from folder 01, then replay protected requests.\n\n"
                "- **Student:** expect 403 on `/teachers`, `/school-admin/overview`, class IDOR.\n"
                "- **Teacher:** class-scoped roster; 403 on admin-only writes.\n"
                "- **Admin:** institution PUT + teachers CRUD.\n"
                "- **Unauthorized:** omit Bearer → 401.\n\n"
                "Automated coverage: `tests/test_phase5_authz_matrix.py`."
            ),
            "item": [
                {
                    "name": "README — run pytest authz matrix",
                    "request": {
                        "auth": {"type": "noauth"},
                        "method": "GET",
                        "header": [],
                        "url": {
                            "raw": "{{baseUrl}}/api/v1/app/health",
                            "host": ["{{baseUrl}}"],
                            "path": ["api", "v1", "app", "health"],
                        },
                        "description": (
                            "Placeholder. Prefer: "
                            "`pytest -q tests/test_phase5_authz_matrix.py`."
                        ),
                    },
                    "response": [],
                }
            ],
        }
    )

    return {
        "info": {
            "_postman_id": COLLECTION_ID,
            "name": "LMS Backend API",
            "description": (
                "EdVidura LMS App API organised for Student / Teacher / Administrator workflows.\n\n"
                "Source: `docs/edvidura-app-api.openapi.json` via `scripts/generate_postman.py`.\n"
                "Envelope: `{ok, data, error}`.\n"
                "Auth: Bearer `access_token` (quiz_token after LTI exchange).\n"
            ),
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "auth": _auth_bearer(),
        "variable": [
            {"key": "baseUrl", "value": "http://127.0.0.1:8000"},
            {"key": "base_url", "value": "http://127.0.0.1:8000"},
            {"key": "access_token", "value": ""},
            {"key": "bearerToken", "value": ""},
            {"key": "refresh_token", "value": ""},
            {"key": "exchange_code", "value": ""},
            {"key": "student_id", "value": ""},
            {"key": "teacher_id", "value": ""},
            {"key": "admin_id", "value": ""},
            {"key": "course_id", "value": ""},
            {"key": "class_id", "value": ""},
            {"key": "assignment_id", "value": ""},
            {"key": "submission_id", "value": ""},
        ],
        "item": items,
    }


def main() -> None:
    contract = _load()
    collection = build_collection(contract)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(collection, indent=2, ensure_ascii=False) + "\n"
    OUTPUT.write_text(text, encoding="utf-8")
    LEGACY_OUTPUT.write_text(text, encoding="utf-8")
    summary = []
    for folder in collection["item"]:
        n = len(folder.get("item") or [])
        # nested
        if folder["name"].startswith("01"):
            n = sum(len(s.get("item") or []) for s in folder["item"])
        summary.append(f"{folder['name'][:24]}:{n}")
    print(f"{OUTPUT}")
    print("  " + ", ".join(summary))


if __name__ == "__main__":
    main()
