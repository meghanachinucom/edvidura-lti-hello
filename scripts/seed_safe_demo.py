#!/usr/bin/env python3
"""Seed synthetic demo data into the *current* DATABASE_URL only.

Safety
------
- Refuses ENVIRONMENT=production.
- Requires ALLOW_DEMO_SEED=1.
- Never copies from another database.
- Uses the existing Riverside / Lakeside synthetic seed (test emails only).

  ALLOW_DEMO_SEED=1 ENVIRONMENT=demo \\
    DATABASE_URL=postgresql://edvidura_app:...@demo-host/edvidura \\
    python scripts/seed_safe_demo.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env", override=False)
except ImportError:
    pass


def main() -> int:
    env = (os.getenv("ENVIRONMENT") or "development").strip().lower()
    if env in {"prod", "production"}:
        print(
            "Refusing seed_safe_demo: ENVIRONMENT=production. "
            "Use an isolated demo database.",
            file=sys.stderr,
        )
        return 2
    if os.getenv("ALLOW_DEMO_SEED", "").strip().lower() not in {
        "1",
        "true",
        "yes",
        "on",
    }:
        print(
            "Refusing seed_safe_demo: set ALLOW_DEMO_SEED=1 after confirming "
            "DATABASE_URL points at the isolated demo Postgres.",
            file=sys.stderr,
        )
        return 2

    db_url = (os.getenv("DATABASE_URL") or "").strip()
    if not db_url:
        print("DATABASE_URL is required", file=sys.stderr)
        return 2
    # Refuse obvious production hostnames — no force bypass (fail closed).
    blocked = ("production", "prod-db", "edvidura-app-production")
    if any(b in db_url.lower() for b in blocked):
        print(
            "DATABASE_URL looks production-like. Refusing seed "
            "(no ALLOW_DEMO_SEED_FORCE bypass).",
            file=sys.stderr,
        )
        return 2

    print("Seeding synthetic demo data into DATABASE_URL host…")
    import runpy

    runpy.run_path(str(ROOT / "scripts" / "seed_schools.py"), run_name="__main__")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
