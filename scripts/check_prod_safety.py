#!/usr/bin/env python3
"""Phase 5 prod-safety gates (CI / release).

Fails when production build knobs would ship demo/seed behaviour:
  - frontend-react/.env.production must force VITE_SEED_FALLBACKS=false
  - Dockerfile frontend stage must not enable seed fallbacks
  - DEMO_LAUNCH must remain gated (auth_routes contract present)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _fail(msg: str) -> None:
    print(f"FAIL: {msg}", file=sys.stderr)


def check_env_production() -> list[str]:
    errors: list[str] = []
    path = ROOT / "frontend-react" / ".env.production"
    if not path.is_file():
        errors.append("frontend-react/.env.production missing")
        return errors
    text = path.read_text(encoding="utf-8")
    if not re.search(r"(?m)^VITE_SEED_FALLBACKS=false\s*$", text):
        errors.append(".env.production must set VITE_SEED_FALLBACKS=false")
    if re.search(r"(?m)^VITE_SEED_FALLBACKS=true\s*$", text):
        errors.append(".env.production must not enable VITE_SEED_FALLBACKS")
    if re.search(r"(?m)^VITE_ENTERPRISE_CHROME=true\s*$", text):
        errors.append(".env.production must not enable VITE_ENTERPRISE_CHROME")
    return errors


def check_dockerfile() -> list[str]:
    errors: list[str] = []
    path = ROOT / "Dockerfile"
    if not path.is_file():
        errors.append("Dockerfile missing")
        return errors
    text = path.read_text(encoding="utf-8")
    if re.search(r"VITE_SEED_FALLBACKS\s*=\s*true", text, re.I):
        errors.append("Dockerfile enables VITE_SEED_FALLBACKS=true")
    env_match = re.search(r"(?m)\bENVIRONMENT\s*=\s*(\S+)", text)
    if env_match and env_match.group(1).strip("\"'").lower() not in {
        "production",
        "staging",
    }:
        errors.append(
            "Dockerfile must default ENVIRONMENT to production (fail closed), "
            f"found {env_match.group(1)!r}"
        )
    if not re.search(r"(?m)^USER\s+(?!root\b)\S+", text):
        errors.append("Dockerfile must switch to a non-root USER for the runtime stage")
    if not re.search(r"VITE_SEED_FALLBACKS\s*=\s*false", text):
        errors.append(
            "Dockerfile frontend stage should set VITE_SEED_FALLBACKS=false for the SPA build"
        )
    return errors


def check_demo_launch_gated() -> list[str]:
    errors: list[str] = []
    path = ROOT / "app" / "auth_routes.py"
    text = path.read_text(encoding="utf-8")
    if "DEMO_LAUNCH_ENABLED" not in text:
        errors.append("demo-launch must check DEMO_LAUNCH_ENABLED")
    if "is_production_like" not in text:
        errors.append("demo-launch must gate on is_production_like")
    if 'status_code=404' not in text and "status_code = 404" not in text:
        # soft: still require production gate string
        pass
    # Platform guards must stay wired into the app.
    main_text = re.sub(
        r"\s+", "", (ROOT / "app" / "main.py").read_text(encoding="utf-8")
    )
    for guard in (
        "BodySizeLimitMiddleware",
        "CsrfOriginGuardMiddleware",
        "SecurityHeadersMiddleware",
        "RateLimitMiddleware",
    ):
        if f"add_middleware({guard}" not in main_text:
            errors.append(f"app/main.py must register {guard}")
    # Seed helper must force-off in production builds
    seed = ROOT / "frontend-react" / "src" / "lib" / "seedFallback.ts"
    seed_text = seed.read_text(encoding="utf-8")
    if "import.meta.env.PROD" not in seed_text and 'MODE === "production"' not in seed_text:
        errors.append("seedFallback.ts must force-off in production builds")
    return errors


def main() -> int:
    errors: list[str] = []
    errors.extend(check_env_production())
    errors.extend(check_dockerfile())
    errors.extend(check_demo_launch_gated())
    if errors:
        for e in errors:
            _fail(e)
        return 1
    print("OK: prod safety gates passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
