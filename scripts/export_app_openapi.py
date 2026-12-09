"""Export the public web/mobile contract used to generate the Postman collection."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.main import app

ROOT = Path(__file__).resolve().parents[1]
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
    used: set[str] = set()
    while pending:
        name = pending.pop()
        if name in used or name not in schemas:
            continue
        used.add(name)
        pending.extend(_refs(schemas[name]) - used)
    return {name: schemas[name] for name in sorted(used)}


def build_contract() -> dict[str, Any]:
    source = app.openapi()
    paths = {
        path: item
        for path, item in source.get("paths", {}).items()
        if _is_public(path)
    }

    for path, item in paths.items():
        for method, operation in item.items():
            if method.lower() not in HTTP_METHODS or not isinstance(operation, dict):
                continue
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
    return {
        "openapi": source.get("openapi", "3.1.0"),
        "info": {
            "title": "EdVidura App API",
            "description": (
                "Public web and mobile API. Use Bearer authentication for "
                "/api/v1/app requests; health and demo authentication are public."
            ),
            "version": source.get("info", {}).get("version", "0.8.0"),
        },
        "servers": [
            {"url": "https://edvidura-app-production.up.railway.app"},
            {"url": "http://127.0.0.1:8000"},
        ],
        "paths": paths,
        "components": {
            "securitySchemes": {
                "BearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "bearerFormat": "JWT",
                }
            },
            "schemas": _used_schemas(paths, schemas),
        },
    }


if __name__ == "__main__":
    OUTPUT.write_text(
        json.dumps(build_contract(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(OUTPUT)
