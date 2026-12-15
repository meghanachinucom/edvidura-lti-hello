"""Export the public web/mobile contract used to generate the Postman collection.

Usage:
  python scripts/export_app_openapi.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.main import app  # noqa: E402
from app.openapi_docs import ENVELOPE_SCHEMAS, enrich_openapi, tag_for_path  # noqa: E402

OUTPUT = ROOT / "docs" / "edvidura-app-api.openapi.json"
PUBLIC_PREFIXES = ("/api/v1/app", "/api/v1/auth")
PUBLIC_PATHS = {"/health"}
HTTP_METHODS = {"get", "post", "put", "patch", "delete", "options", "head"}


def _is_public(path: str) -> bool:
    return path in PUBLIC_PATHS or path.startswith(PUBLIC_PREFIXES)


def _refs(value: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(value, dict):
        ref = value.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/components/schemas/"):
            found.add(ref.rsplit("/", 1)[-1])
        for child in value.values():
            found.update(_refs(child))
    elif isinstance(value, list):
        for child in value:
            found.update(_refs(child))
    return found


def _used_schemas(paths: dict[str, Any], schemas: dict[str, Any]) -> dict[str, Any]:
    pending = list(_refs(paths))
    used: set[str] = set(ENVELOPE_SCHEMAS)
    while pending:
        name = pending.pop()
        if name in used or name not in schemas:
            continue
        used.add(name)
        pending.extend(_refs(schemas[name]) - used)
    # Always include envelope schemas even if not $ref'd yet.
    for name in ENVELOPE_SCHEMAS:
        used.add(name)
    return {name: schemas[name] for name in sorted(used) if name in schemas}


def build_contract() -> dict[str, Any]:
    # Force a fresh schema so export reflects current routes.
    app.openapi_schema = None
    source = enrich_openapi(app.openapi())
    paths = {
        path: item
        for path, item in source.get("paths", {}).items()
        if _is_public(path)
    }

    for path, item in paths.items():
        mapped = tag_for_path(path)
        for method, operation in item.items():
            if method.lower() not in HTTP_METHODS or not isinstance(operation, dict):
                continue
            if mapped:
                operation["tags"] = [mapped]
            if path.startswith("/api/v1/app"):
                operation["security"] = [{"BearerAuth": []}]
                operation["parameters"] = [
                    parameter
                    for parameter in operation.get("parameters", [])
                    if not (
                        (
                            parameter.get("in") == "query"
                            and parameter.get("name") == "token"
                        )
                        or (
                            parameter.get("in") == "header"
                            and parameter.get("name", "").lower()
                            == "x-edvidura-token"
                        )
                    )
                ]
            else:
                operation["security"] = []

    schemas = source.get("components", {}).get("schemas", {})
    schemas = {**schemas, **ENVELOPE_SCHEMAS}

    used_tags: set[str] = set()
    for path, item in paths.items():
        for method, operation in item.items():
            if method.lower() not in HTTP_METHODS or not isinstance(operation, dict):
                continue
            for t in operation.get("tags") or []:
                used_tags.add(str(t))

    tag_list = [
        t
        for t in (source.get("tags") or [])
        if isinstance(t, dict) and t.get("name") in used_tags
    ]
    for name in sorted(used_tags):
        if not any(t.get("name") == name for t in tag_list):
            tag_list.append({"name": name})

    return {
        "openapi": source.get("openapi", "3.1.0"),
        "info": {
            "title": "EdVidura App API",
            "description": (
                "Public web and mobile API.\n\n"
                "Use Bearer authentication for `/api/v1/app` requests; "
                "health and Auth exchange/demo are public.\n\n"
                "**Response envelope (stable):** `{ok, data, error, meta?}` — "
                "do not migrate callers to `{success, message}`.\n\n"
                "Roles (Student / Teacher / Admin) are enforced from the "
                "session after Auth exchange."
            ),
            "version": source.get("info", {}).get("version", "0.8.0"),
        },
        "servers": [
            {
                "url": "http://127.0.0.1:8000",
                "description": "Local development",
            },
            {
                "url": "https://edvidura-app-production.up.railway.app",
                "description": "Railway production",
            },
        ],
        "tags": tag_list,
        "paths": paths,
        "components": {
            "securitySchemes": {
                "BearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "bearerFormat": "JWT",
                    "description": (
                        "Token from POST /api/v1/auth/exchange "
                        "(or GET /api/v1/auth/demo-launch in development)."
                    ),
                }
            },
            "schemas": _used_schemas(paths, schemas),
        },
    }


if __name__ == "__main__":
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    contract = build_contract()
    OUTPUT.write_text(
        json.dumps(contract, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    ops = sum(
        1
        for item in contract["paths"].values()
        for method in item
        if method.lower() in HTTP_METHODS
    )
    print(f"{OUTPUT} ({ops} operations, {len(contract['paths'])} paths)")
