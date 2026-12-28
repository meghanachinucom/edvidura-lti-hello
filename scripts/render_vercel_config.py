"""Render vercel.json for one deploy target by pointing backend rewrites at a Railway origin.

The committed vercel.json uses the non-resolving placeholder
``https://edvidura-backend.invalid`` so an unrendered deploy fails closed (API
calls error) instead of reaching the legacy ``api/index.py`` function or the
wrong environment's backend.

Usage (CI, per GitHub Environment):
    python scripts/render_vercel_config.py --target preview --backend-origin "$EDVIDURA_BACKEND_ORIGIN"
    python scripts/render_vercel_config.py --check          # validate committed template
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

PLACEHOLDER = "https://edvidura-backend.invalid"
ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "vercel.json"


def validate_origin(origin: str, target: str = "preview") -> str:
    raw = (origin or "").strip().rstrip("/")
    p = urlparse(raw)
    if p.scheme != "https" or not p.hostname:
        raise ValueError("backend origin must be an https:// URL")
    if p.path or p.query or p.fragment or p.username or p.password:
        raise ValueError("backend origin must be scheme://host[:port] only")
    if p.hostname.endswith(".invalid"):
        raise ValueError("backend origin must not be the placeholder")
    if target == "production" and "demo" in p.hostname:
        raise ValueError("production frontend must not point at a demo backend")
    return raw


def problems(cfg: dict, *, expect_origin: str) -> list[str]:
    out: list[str] = []
    rewrites = cfg.get("rewrites") or []
    for r in rewrites:
        dest = str(r.get("destination", ""))
        if "index.py" in dest:
            out.append(f"rewrite {r.get('source')} still targets the legacy serverless function")
        if dest.startswith("http") and not dest.startswith(expect_origin + "/"):
            out.append(f"rewrite {r.get('source')} targets {dest!r}, expected {expect_origin}")
    if not rewrites or rewrites[-1].get("destination") != "/index.html":
        out.append("SPA fallback must be the last rewrite")
    if not any(str(r.get("source")) == "/api/:path*" for r in rewrites):
        out.append("missing /api/:path* rewrite")
    if (cfg.get("git") or {}).get("deploymentEnabled") is not False:
        out.append("git.deploymentEnabled must be false (deploys go through CI only)")
    return out


def render(cfg: dict, origin: str) -> dict:
    text = json.dumps(cfg).replace(PLACEHOLDER + "/", origin + "/")
    return json.loads(text)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend-origin", default="")
    ap.add_argument("--target", choices=("preview", "production"), default="preview")
    ap.add_argument("--config", type=Path, default=CONFIG)
    ap.add_argument("--check", action="store_true", help="validate the committed template only")
    args = ap.parse_args()

    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    if args.check:
        errs = problems(cfg, expect_origin=PLACEHOLDER)
    else:
        try:
            origin = validate_origin(args.backend_origin, args.target)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        cfg = render(cfg, origin)
        errs = problems(cfg, expect_origin=origin)
        if not errs:
            args.config.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
            n = sum(1 for r in cfg["rewrites"] if str(r.get("destination", "")).startswith(origin))
            print(f"rendered {args.config.name}: {n} backend rewrites -> {origin}")
    for e in errs:
        print(f"error: {e}", file=sys.stderr)
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main())
