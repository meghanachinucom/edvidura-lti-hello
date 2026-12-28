#!/usr/bin/env python3
"""Create/harden edvidura_app with a password from the environment (fail closed).

Never embeds passwords. Usage (owner DSN):

  set APP_ROLE_PASSWORD=<strong secret ≥32 chars>
  set DATABASE_URL=<owner connection>
  python scripts/ensure_app_role.py

Refuses known placeholders and weak values. Does not print secrets.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env", override=False)
except ImportError:
    pass

_WEAK = frozenset(
    {
        "",
        "CHANGE_ME_STRONG_PASSWORD",
        "edvidura_app",
        "password",
        "secret",
        "changeme",
    }
)


def _normalize_dsn(url: str) -> str:
    u = (url or "").strip()
    if u.startswith("postgres://"):
        u = "postgresql://" + u[len("postgres://") :]
    return u


def main() -> int:
    dsn = _normalize_dsn(os.getenv("DATABASE_URL", ""))
    if not dsn:
        print("DATABASE_URL is required (owner/superuser DSN)", file=sys.stderr)
        return 1
    pw = os.getenv("APP_ROLE_PASSWORD")
    if pw is None:
        print("APP_ROLE_PASSWORD is required", file=sys.stderr)
        return 1
    pw = pw.strip()
    if pw in _WEAK or len(pw) < 32:
        print(
            "APP_ROLE_PASSWORD must be a unique secret of at least 32 characters "
            "(not a documented placeholder)",
            file=sys.stderr,
        )
        return 1

    import psycopg
    from psycopg import sql

    with psycopg.connect(dsn, autocommit=True) as conn:
        exists = conn.execute(
            "SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname = 'edvidura_app') AS e"
        ).fetchone()[0]
        stmt = (
            "CREATE ROLE edvidura_app LOGIN PASSWORD {} "
            "NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOINHERIT"
            if not exists
            else "ALTER ROLE edvidura_app LOGIN PASSWORD {} "
            "NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOINHERIT"
        )
        conn.execute(sql.SQL(stmt).format(sql.Literal(pw)))
        print("created edvidura_app" if not exists else "hardened edvidura_app")

        dbname = conn.execute("SELECT current_database()").fetchone()[0]
        conn.execute(
            sql.SQL("GRANT CONNECT ON DATABASE {} TO edvidura_app").format(
                sql.Identifier(dbname)
            )
        )
        conn.execute("GRANT USAGE ON SCHEMA public TO edvidura_app")
        conn.execute(
            "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public "
            "TO edvidura_app"
        )
        conn.execute(
            "GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO edvidura_app"
        )
        conn.execute(
            """
            ALTER DEFAULT PRIVILEGES IN SCHEMA public
              GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO edvidura_app
            """
        )
        conn.execute(
            """
            ALTER DEFAULT PRIVILEGES IN SCHEMA public
              GRANT USAGE, SELECT ON SEQUENCES TO edvidura_app
            """
        )
        row = conn.execute(
            """
            SELECT rolsuper, rolbypassrls, rolinherit, rolcanlogin
            FROM pg_roles WHERE rolname = 'edvidura_app'
            """
        ).fetchone()
        if row[0] or row[1] or row[2] or not row[3]:
            print(
                "refusing unsafe role flags "
                f"super={row[0]} bypass={row[1]} inherit={row[2]} login={row[3]}",
                file=sys.stderr,
            )
            return 1
    print("ensure_app_role OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
