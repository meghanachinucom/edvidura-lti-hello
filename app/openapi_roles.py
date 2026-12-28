"""Infer App API roles from route handler gates for OpenAPI / Postman."""

from __future__ import annotations

import ast
import re
from functools import lru_cache
from pathlib import Path

ROUTES = Path(__file__).resolve().parent / "api" / "app_client" / "routes.py"

_TEACHER_PREFIXES = (
    "/api/v1/app/teachers",
    "/api/v1/app/classes",
    "/api/v1/app/roster-nrps",
    "/api/v1/app/cat",
    "/api/v1/app/audit-pro",
    "/api/v1/app/workforce",
)
_ADMIN_PREFIXES = ("/api/v1/app/institution",)
_STAFF_ONLY_PREFIXES = ("/api/v1/app/blocks",)


def _handler_roles(body_src: str) -> set[str]:
    if re.search(
        r"if not _is_staff\(session\):\s*\n\s*raise AppApiError",
        body_src,
    ) or re.search(r'raise AppApiError\([^)]*["\']Staff', body_src) or re.search(
        r'raise AppApiError\([^)]*Teachers generate', body_src
    ):
        if re.search(r"if not .*\bis_school_admin\b", body_src) and not re.search(
            r"_is_staff", body_src
        ):
            return {"admin"}
        return {"teacher", "admin"}

    if re.search(r"if not .*\bis_school_admin\b", body_src) and re.search(
        r"forbidden|403|AppApiError", body_src
    ):
        return {"admin"}

    return {"student", "teacher", "admin"}


@lru_cache(maxsize=1)
def classify_app_routes() -> dict[str, tuple[str, ...]]:
    """Map 'METHOD /api/v1/app/...' → sorted role tuple."""
    if not ROUTES.is_file():
        return {}
    source = ROUTES.read_text(encoding="utf-8")
    tree = ast.parse(source)
    out: dict[str, tuple[str, ...]] = {}

    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        routes: list[tuple[str, str]] = []
        for dec in node.decorator_list:
            if not isinstance(dec, ast.Call):
                continue
            func = dec.func
            if not (
                isinstance(func, ast.Attribute)
                and func.attr in {"get", "post", "put", "patch", "delete"}
            ):
                continue
            method = func.attr.upper()
            if not dec.args:
                continue
            path_arg = dec.args[0]
            if isinstance(path_arg, ast.Constant) and isinstance(path_arg.value, str):
                rel = path_arg.value
                if not rel.startswith("/"):
                    rel = "/" + rel
                full = "/api/v1/app" + ("" if rel == "/" else rel)
                routes.append((method, full))
        if not routes:
            continue

        segment = ast.get_source_segment(source, node) or ""
        roles = _handler_roles(segment)
        for method, full in routes:
            r = set(roles)
            if any(full.startswith(p) for p in _ADMIN_PREFIXES):
                r = {"admin"}
            elif any(full.startswith(p) for p in _TEACHER_PREFIXES) and r == {
                "student",
                "teacher",
                "admin",
            }:
                r = {"teacher", "admin"}
            out[f"{method} {full}"] = tuple(sorted(r))
    return out


def roles_for(method: str, path: str) -> list[str]:
    if path == "/health" or path.startswith("/api/v1/auth"):
        return ["public"]
    key = f"{method.upper()} {path}"
    roles = classify_app_routes().get(key)
    if roles:
        return list(roles)
    if path.startswith("/api/v1/app"):
        # Routes split out of routes.py (e.g. Lego blocks) are not AST-classified.
        if any(path.startswith(p) for p in _STAFF_ONLY_PREFIXES):
            # Reads: teachers + admins. Writes (PATCH): school admin only.
            return ["admin"] if method.upper() != "GET" else ["teacher", "admin"]
        return ["student", "teacher", "admin"]
    return ["public"]
