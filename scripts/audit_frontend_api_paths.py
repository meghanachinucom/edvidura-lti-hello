"""Audit frontend backend-path literals against the live FastAPI route table.

Scans frontend-react/src for string/template literals that start with a backend
prefix (/api/, /lti/, /quiz/result, /teacher/*.csv …), normalises template
params to `{param}`, and reports any path with no matching FastAPI route.

  python scripts/audit_frontend_api_paths.py            # human report
  python scripts/audit_frontend_api_paths.py --json     # machine report
  python scripts/audit_frontend_api_paths.py --strict   # exit 1 on unmatched
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "frontend-react" / "src"
sys.path.insert(0, str(ROOT))
os.environ.setdefault("ENVIRONMENT", "development")
os.environ.setdefault("RATE_LIMIT_ENABLED", "0")

# Only literals that clearly address the backend (SPA client routes are excluded).
_BACKEND_PREFIX = re.compile(
    r"""(?P<q>[`"'])(?P<path>/(?:api/|lti/|\.well-known/|health\b|quiz/result/|receipts/verify|"""
    r"""teacher/[^`"'\s]*\.(?:csv|json|md|pdf)|school-admin/[^`"'\s]*\.json|"""
    r"""manuals/[^`"'\s]*/(?:discussions|epub-files)|read/manuals/)[^`"'\s]*)(?P=q)"""
)
_TEMPLATE_PARAM = re.compile(r"\$\{[^}]+\}")
_SKIP_DIRS = {"test", "__tests__", "__prototype"}


def _frontend_paths() -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for f in SRC.rglob("*.ts*"):
        rel = f.relative_to(SRC)
        if any(part in _SKIP_DIRS for part in rel.parts) or f.name.endswith(".test.ts") or f.name.endswith(".test.tsx"):
            continue
        if f.name == "routeTree.gen.ts":
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        for m in _BACKEND_PREFIX.finditer(text):
            raw = m.group("path").split("?", 1)[0].split("#", 1)[0]
            if "*" in raw:
                continue
            norm = _TEMPLATE_PARAM.sub("{p}", raw).rstrip("/") or "/"
            # Trailing template fragments like `/api/v1/app/{p}` stay generic.
            found.setdefault(norm, set()).add(str(rel).replace("\\", "/"))
    return found


def _route_patterns() -> list[tuple[re.Pattern[str], str, set[str]]]:
    from app.main import app

    out: list[tuple[re.Pattern[str], str, set[str]]] = []
    for r in app.routes:
        path = getattr(r, "path", None)
        if not path:
            continue
        methods = set(getattr(r, "methods", None) or {"MOUNT"})
        rx = "^" + re.sub(r"\{[^}]+\}", "[^/]+", re.escape(path).replace(r"\{", "{").replace(r"\}", "}")) + "$"
        # re.escape escaped braces; rebuild param segments.
        rx = "^" + re.sub(r"\{[^/]+?\}", "[^/]+", path.replace(".", r"\.")) + "$"
        out.append((re.compile(rx), path, methods))
    return out


def _matches(fe_path: str, routes) -> list[str]:
    probe = fe_path.replace("{p}", "x1")
    hits = [p for rx, p, _m in routes if rx.match(probe)]
    if hits:
        return hits
    # Template prefix like `/api/v1/app/manuals/{p}` + runtime suffix: accept if
    # any route starts with the literal prefix before the final param.
    if fe_path.endswith("{p}"):
        prefix = fe_path[: -len("{p}")]
        return [p for _rx, p, _m in routes if p.startswith(prefix)][:3]
    return []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()

    fe = _frontend_paths()
    routes = _route_patterns()
    matched, unmatched = {}, {}
    for path, files in sorted(fe.items()):
        hits = _matches(path, routes)
        (matched if hits else unmatched)[path] = {"files": sorted(files), "routes": hits[:3]}

    if args.json:
        print(json.dumps({"matched": matched, "unmatched": unmatched}, indent=2))
    else:
        print(f"frontend backend paths: {len(fe)}  matched: {len(matched)}  unmatched: {len(unmatched)}")
        for path, info in unmatched.items():
            print(f"  UNMATCHED {path}  <- {', '.join(info['files'][:3])}")
    return 1 if (args.strict and unmatched) else 0


if __name__ == "__main__":
    raise SystemExit(main())
