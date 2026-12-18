#!/usr/bin/env python3
"""Cross-reference FastAPI routes vs frontend/tests/OpenAPI (audit only)."""
from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def norm(p: str) -> str:
    p = p.split("?", 1)[0]
    p = re.sub(r"\$\{[^}]+\}", "{id}", p)
    p = re.sub(r"\{[^}]+\}", "{id}", p)
    return p.rstrip("/") or "/"


def inv_norm(p: str) -> str:
    p = re.sub(r"\{[^}]+\}", "{id}", p)
    return p.rstrip("/") or "/"


def path_match(candidate: str, corpus: set[str]) -> bool:
    n = inv_norm(candidate)
    if n in corpus:
        return True
    ns = n.split("/")
    for f in corpus:
        if f == n or f.startswith(n + "/") or n.startswith(f + "/"):
            return True
        fs = f.split("/")
        if len(fs) == len(ns) and all(
            a == b or a == "{id}" or b == "{id}" for a, b in zip(fs, ns)
        ):
            return True
    return False


def main() -> None:
    inv = json.loads((ROOT / "docs/_api_inventory_raw.json").read_text(encoding="utf-8"))

    fe_files = list((ROOT / "frontend-react" / "src").rglob("*.ts")) + list(
        (ROOT / "frontend-react" / "src").rglob("*.tsx")
    )
    fe_text = "\n".join(f.read_text(encoding="utf-8", errors="ignore") for f in fe_files)
    fe_paths = set(re.findall(r"[\"`'](/api/v1/[a-zA-Z0-9_\-/{}$]+)", fe_text))
    fe_paths |= set(re.findall(r"[\"`'](/lti/[a-zA-Z0-9_\-/{}$]+)", fe_text))
    fe_norm = {norm(p) for p in fe_paths}

    test_files = list((ROOT / "tests").rglob("*.py"))
    test_text = "\n".join(
        f.read_text(encoding="utf-8", errors="ignore") for f in test_files
    )
    test_paths = set(re.findall(r"[\"'](/api/v1/[a-zA-Z0-9_\-/{}$]+)", test_text))
    test_norm = {norm(p) for p in test_paths}

    oa_paths: set[str] = set()
    oa_path = ROOT / "docs" / "edvidura-app-api.openapi.json"
    if oa_path.is_file():
        oa = json.loads(oa_path.read_text(encoding="utf-8"))
        for p in oa.get("paths", {}):
            oa_paths.add(norm(p))

    api_app = [r for r in inv if r["path"].startswith("/api/v1/app")]
    app_cov = []
    for r in api_app:
        app_cov.append(
            {
                **r,
                "fe": path_match(r["path"], fe_norm),
                "test": path_match(r["path"], test_norm),
                "oa": inv_norm(r["path"]) in oa_paths,
            }
        )

    fe_yes = sum(1 for x in app_cov if x["fe"])
    fe_no = sum(1 for x in app_cov if not x["fe"])
    test_yes = sum(1 for x in app_cov if x["test"])

    pref: dict[str, list[str]] = defaultdict(list)
    for x in app_cov:
        if x["fe"]:
            continue
        parts = x["path"].strip("/").split("/")
        key = "/".join(parts[:4]) if len(parts) >= 4 else x["path"]
        pref[key].append(f"{x['method']} {x['path']}  fe=0 test={int(x['test'])} oa={int(x['oa'])}  {x['module']}.{x['function']}")

    # Duplicate path+method
    seen: dict[tuple[str, str], list[str]] = defaultdict(list)
    for r in inv:
        seen[(r["method"], r["path"])].append(f"{r['module']}.{r['function']}")
    dupes = {k: v for k, v in seen.items() if len(v) > 1}

    # Legacy HTML-ish (non-/api, non-static mounts)
    legacy = [
        r
        for r in inv
        if not r["path"].startswith("/api/")
        and r["method"] != "MOUNT"
        and not r["path"].startswith(("/static", "/assets", "/studio-books", "/webhooks"))
    ]

    summary = {
        "total_routes": len(inv),
        "api_v1_app": len(api_app),
        "api_v1_app_fe_hit": fe_yes,
        "api_v1_app_fe_miss": fe_no,
        "api_v1_app_test_hit": test_yes,
        "openapi_app_paths": len(oa_paths),
        "fe_literal_paths": len(fe_norm),
        "duplicate_method_path": len(dupes),
        "legacy_non_api_routes": len(legacy),
        "fe_miss_by_prefix": {k: len(v) for k, v in sorted(pref.items(), key=lambda kv: -len(kv[1]))},
    }

    out = {
        "summary": summary,
        "fe_paths": sorted(fe_norm),
        "app_routes": app_cov,
        "fe_miss_details": {k: v for k, v in sorted(pref.items(), key=lambda kv: (-len(kv[1]), kv[0]))},
        "duplicates": {f"{m} {p}": v for (m, p), v in sorted(dupes.items())},
        "legacy_sample": [
            f"{r['method']} {r['path']}  {r['module']}.{r['function']}" for r in legacy[:80]
        ],
        "all_routes": [
            {
                **r,
                "fe": path_match(r["path"], fe_norm),
                "test": path_match(r["path"], test_norm),
            }
            for r in inv
        ],
    }
    dest = ROOT / "docs" / "_api_inventory_enriched.json"
    dest.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print("wrote", dest)
    print("top FE-miss prefixes:")
    for k, n in list(summary["fe_miss_by_prefix"].items())[:20]:
        print(f"  {n:3d}  {k}")
    if dupes:
        print("duplicates:")
        for (m, p), v in list(dupes.items())[:20]:
            print(f"  {m} {p} -> {v}")


if __name__ == "__main__":
    main()
