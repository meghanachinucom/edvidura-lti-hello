#!/usr/bin/env python3
"""Fail closed when Phase 25/26 migrations are missing (demo / staging / prod).

  python scripts/check_schema_ready.py

Uses DATABASE_URL. Does not apply migrations and never targets a special
production DSN — callers must point DATABASE_URL at the intended database.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env", override=False)
except ImportError:
    pass

from app.security_boot import assert_schema_ready  # noqa: E402
from app.settings import get_settings  # noqa: E402


def main() -> int:
    # Force the check even in development when this script is invoked explicitly.
    import os

    os.environ.setdefault("REQUIRE_SCHEMA_READY", "1")
    try:
        assert_schema_ready(get_settings())
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print("schema ready: Phase 25/26 migrations present")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
