"""Regenerate App OpenAPI + Postman collection and validate.

  python scripts/sync_api_docs.py
  python scripts/sync_api_docs.py --live
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"


def _run(script: str, extra: list[str] | None = None) -> None:
    cmd = [sys.executable, str(SCRIPTS / script), *(extra or [])]
    print(f"→ {' '.join(cmd[1:])}")
    # Ensure child scripts can import `app` without a developer PYTHONPATH.
    env = dict(os.environ)
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        str(ROOT) + (os.pathsep + existing if existing else "")
    )
    completed = subprocess.run(cmd, cwd=str(ROOT), check=False, env=env)
    if completed.returncode != 0:
        raise SystemExit(completed.returncode)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="Pass --live to validate_openapi.py",
    )
    parser.add_argument(
        "--strict-descriptions",
        action="store_true",
        help="Pass --strict-descriptions to validate_openapi.py",
    )
    args = parser.parse_args()

    _run("export_app_openapi.py")
    _run("generate_postman.py")
    _run("generate_mobile_postman.py")
    validate_flags: list[str] = []
    if args.live:
        validate_flags.append("--live")
    if args.strict_descriptions:
        validate_flags.append("--strict-descriptions")
    _run("validate_openapi.py", validate_flags)
    print("sync_api_docs: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
