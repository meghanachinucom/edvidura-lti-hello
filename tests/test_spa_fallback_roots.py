"""Every top-level React route must be served on a direct browser refresh."""
from __future__ import annotations

from pathlib import Path

from app.main import _SPA_CLIENT_ROOTS

ROUTES = Path(__file__).resolve().parents[1] / "frontend-react" / "src" / "routes"

# Served by dedicated API/LTI routers (or not real pages), not the SPA fallback.
_NOT_SPA_FALLBACK = {"__root", "_shell", "README", "index", "lti", "__prototype", "[__prototype]"}


def _top_level_segments() -> set[str]:
    out: set[str] = set()
    for f in ROUTES.iterdir():
        if not f.is_file():
            continue
        stem = f.name.rsplit(".", 1)[0]  # drop .tsx
        if stem.startswith("_shell."):
            stem = stem[len("_shell."):]
        out.add(stem.split(".")[0])
    return out


def test_every_frontend_route_root_has_a_spa_fallback():
    missing = sorted(_top_level_segments() - _NOT_SPA_FALLBACK - _SPA_CLIENT_ROOTS)
    assert not missing, f"Direct refresh would 404 for: {missing}"
