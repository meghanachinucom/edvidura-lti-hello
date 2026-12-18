"""vercel.json must route every SPA backend call to the Railway FastAPI backend."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import render_vercel_config as rvc  # noqa: E402

CFG = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))


def _source_regex(source: str) -> re.Pattern[str]:
    """Minimal path-to-regexp for the patterns used in vercel.json."""
    out, i = "", 0
    for m in re.finditer(r":(\w+)(\(([^)]*)\))?(\*)?", source):
        out += re.escape(source[i : m.start()])
        if m.group(3) is not None:
            out += f"(?:{m.group(3)})"
        elif m.group(4):
            out += ".*"
        else:
            out += "[^/]+"
        i = m.end()
    out += re.escape(source[i:])
    return re.compile(f"^{out}$")


def _backend_rewrite_for(path: str, query: dict | None = None) -> dict | None:
    for r in CFG["rewrites"]:
        if r["destination"] == "/index.html":
            return None
        if not _source_regex(r["source"]).match(path):
            continue
        need = {h["key"] for h in r.get("has", []) if h["type"] == "query"}
        if need - set(query or {}):
            continue
        return r
    return None


def test_committed_template_is_fail_closed():
    assert rvc.problems(CFG, expect_origin=rvc.PLACEHOLDER) == []
    assert all("index.py" not in r["destination"] for r in CFG["rewrites"])


@pytest.mark.parametrize(
    "bad",
    ["http://x.up.railway.app", "https://x.up.railway.app/api", "https://edvidura-backend.invalid", "", "x.y"],
)
def test_render_rejects_unsafe_origins(bad):
    with pytest.raises(ValueError):
        rvc.validate_origin(bad)


def test_production_render_refuses_demo_backend():
    with pytest.raises(ValueError):
        rvc.validate_origin("https://edvidura-demo-app-production.up.railway.app", "production")
    assert rvc.validate_origin("https://edvidura-app-production.up.railway.app", "production")


def test_render_points_all_backend_rewrites_at_origin():
    origin = "https://edvidura-demo-app-production.up.railway.app"
    out = rvc.render(CFG, rvc.validate_origin(origin + "/"))
    assert rvc.problems(out, expect_origin=origin) == []
    assert rvc.PLACEHOLDER not in json.dumps(out)


@pytest.mark.parametrize(
    "path,query",
    [
        ("/api/v1/auth/exchange", None),
        ("/api/v1/app/session", None),
        ("/lti/launch", None),
        ("/.well-known/jwks.json", None),
        ("/health", None),
        ("/ready", None),
        ("/static/css/shell.css", None),
        ("/quiz/result/abc/ags.json", None),
        ("/quiz/result/abc/receipt.json", None),
        ("/teacher/attempts.csv", None),
        ("/read/manuals/m1", {"sig": "s"}),
        ("/read/manuals/m1/epub-files/OEBPS/ch1.xhtml", None),
    ],
)
def test_backend_paths_are_proxied(path, query):
    assert _backend_rewrite_for(path, query) is not None, path


@pytest.mark.parametrize(
    "path",
    ["/", "/teacher/attempts", "/manuals/m1", "/read/manuals/m1", "/receipts/verify", "/quiz/result/abc", "/review", "/admin/tenants"],
)
def test_spa_paths_stay_on_vercel(path):
    assert _backend_rewrite_for(path) is None, path


def test_ready_probe_reports_db_state(monkeypatch):
    from app import db
    from app.main import app

    client = TestClient(app)
    monkeypatch.setattr(db, "ping", lambda: True)
    assert client.get("/ready").status_code == 200
    monkeypatch.setattr(db, "ping", lambda: (_ for _ in ()).throw(RuntimeError("down")))
    res = client.get("/ready")
    assert res.status_code == 503
    assert "down" not in res.text
