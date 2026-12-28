"""Validate the published App API OpenAPI contract.

Checks:
  - file parses as OpenAPI 3.x
  - unique operationIds
  - every operation has tags + summary (or operationId)
  - /api/v1/app ops declare BearerAuth
  - no removed alias paths
  - optional drift: live FastAPI public paths ⊆ contract (when --live)

Usage:
  python scripts/validate_openapi.py
  python scripts/validate_openapi.py --live
  python scripts/validate_openapi.py --strict-descriptions
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

CONTRACT = ROOT / "docs" / "edvidura-app-api.openapi.json"
HTTP_METHODS = {"get", "post", "put", "patch", "delete"}
PUBLIC_PREFIXES = ("/api/v1/app", "/api/v1/auth")
PUBLIC_PATHS = {"/health"}
REMOVED_ALIASES = {
    "/api/v1/app/manuals/{manual_id}/bookmarks/{bookmark_id}/delete",
    "/api/v1/manuals/{manual_id}/bookmarks/{bookmark_id}/delete",
    "/api/v1/manuals/{manual_id}/annotations/{annotation_id}/delete",
    "/legacy/ops/dashboard",
}


def _is_public(path: str) -> bool:
    return path in PUBLIC_PATHS or path.startswith(PUBLIC_PREFIXES)


def _load_contract() -> dict[str, Any]:
    if not CONTRACT.is_file():
        raise SystemExit(f"Missing contract: {CONTRACT} — run export_app_openapi.py first")
    return json.loads(CONTRACT.read_text(encoding="utf-8"))


def validate(
    schema: dict[str, Any],
    *,
    strict_descriptions: bool = False,
) -> list[str]:
    errors: list[str] = []
    version = str(schema.get("openapi") or "")
    if not version.startswith("3."):
        errors.append(f"Expected OpenAPI 3.x, got {version!r}")

    paths = schema.get("paths") or {}
    if not paths:
        errors.append("paths is empty")

    for alias in REMOVED_ALIASES:
        if alias in paths:
            errors.append(f"Removed alias still present: {alias}")

    operation_ids: list[str] = []
    for path, item in paths.items():
        if not isinstance(item, dict):
            errors.append(f"{path}: path item is not an object")
            continue
        for method, operation in item.items():
            if method.lower() not in HTTP_METHODS or not isinstance(operation, dict):
                continue
            key = f"{method.upper()} {path}"
            oid = operation.get("operationId")
            if not oid:
                errors.append(f"{key}: missing operationId")
            else:
                operation_ids.append(str(oid))

            tags = operation.get("tags") or []
            if not tags:
                errors.append(f"{key}: missing tags")

            if not operation.get("summary") and not oid:
                errors.append(f"{key}: missing summary")
            if strict_descriptions and not (
                operation.get("description") or operation.get("summary")
            ):
                errors.append(f"{key}: missing description/summary")

            if path.startswith("/api/v1/app"):
                security = operation.get("security")
                if security != [{"BearerAuth": []}]:
                    errors.append(f"{key}: expected security BearerAuth")
                # Envelope error docs (best-effort)
                responses = operation.get("responses") or {}
                if "401" not in responses:
                    errors.append(f"{key}: missing 401 response")

    if len(operation_ids) != len(set(operation_ids)):
        seen: set[str] = set()
        dupes: set[str] = set()
        for oid in operation_ids:
            if oid in seen:
                dupes.add(oid)
            seen.add(oid)
        errors.append(f"Duplicate operationIds: {sorted(dupes)}")

    schemes = (
        (schema.get("components") or {}).get("securitySchemes") or {}
    )
    if "BearerAuth" not in schemes:
        errors.append("components.securitySchemes.BearerAuth missing")

    schemas = (schema.get("components") or {}).get("schemas") or {}
    for name in ("AppSuccessEnvelope", "AppErrorEnvelope", "AppErrorBody"):
        if name not in schemas:
            errors.append(f"components.schemas.{name} missing")

    return errors


def validate_live_coverage(contract: dict[str, Any]) -> list[str]:
    """Ensure every live public App/Auth/health route is in the contract."""
    from app.main import app
    from app.openapi_docs import enrich_openapi

    app.openapi_schema = None
    live = enrich_openapi(app.openapi())
    live_public = {
        path
        for path in (live.get("paths") or {})
        if _is_public(path)
    }
    contract_paths = set((contract.get("paths") or {}).keys())
    missing = sorted(live_public - contract_paths)
    extra = sorted(contract_paths - live_public)
    errors: list[str] = []
    if missing:
        errors.append(
            "Live public paths missing from contract: " + ", ".join(missing)
        )
    if extra:
        errors.append(
            "Contract paths not on live app (stale?): " + ", ".join(extra)
        )
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="Compare contract paths to the running FastAPI route table",
    )
    parser.add_argument(
        "--strict-descriptions",
        action="store_true",
        help="Require summary or description on every operation",
    )
    args = parser.parse_args()

    contract = _load_contract()
    errors = validate(contract, strict_descriptions=args.strict_descriptions)
    if args.live:
        errors.extend(validate_live_coverage(contract))

    ops = sum(
        1
        for item in (contract.get("paths") or {}).values()
        for method in item
        if method.lower() in HTTP_METHODS
    )
    if errors:
        print(f"FAIL ({ops} operations): {len(errors)} issue(s)")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(f"OK — {CONTRACT.name}: {ops} operations, {len(contract.get('paths') or {})} paths")
    return 0


if __name__ == "__main__":
    sys.exit(main())
