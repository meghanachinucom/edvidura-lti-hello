"""C3 — SPA fallback for /quiz/* without intercepting API or static assets."""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

ROOT = Path(__file__).resolve().parents[1]
SPA_INDEX = ROOT / "frontend-react" / "dist" / "index.html"


@pytest.fixture
def client():
    return TestClient(app)


@pytest.mark.skipif(not SPA_INDEX.is_file(), reason="SPA dist not built")
def test_spa_quiz_client_paths_serve_index(client: TestClient):
    for path in ("/quiz/abc", "/quiz/abc/another-page"):
        res = client.get(path)
        assert res.status_code == 200, path
        assert "text/html" in res.headers.get("content-type", "")
        body = res.text.lower()
        assert "<!doctype html>" in body or "<html" in body


@pytest.mark.skipif(not SPA_INDEX.is_file(), reason="SPA dist not built")
def test_spa_existing_client_roots_still_work(client: TestClient):
    for path in ("/practice-journey", "/blocks", "/review", "/__prototype/components"):
        res = client.get(path)
        assert res.status_code == 200, path
        assert "text/html" in res.headers.get("content-type", "")


def test_api_paths_not_intercepted_by_spa(client: TestClient):
    # Unknown API path → JSON 404 from app (or auth), never SPA HTML
    res = client.get("/api/v1/definitely-missing-endpoint-xyz")
    assert res.status_code in {401, 403, 404, 405}
    ctype = res.headers.get("content-type", "")
    assert "text/html" not in ctype
    # Existing health API remains JSON
    health = client.get("/api/v1/app/health")
    assert health.status_code == 200
    assert "application/json" in health.headers.get("content-type", "")


def test_unknown_api_prefix_not_html(client: TestClient):
    res = client.get("/api/nope")
    assert res.status_code == 404
    assert "text/html" not in res.headers.get("content-type", "")


@pytest.mark.skipif(not SPA_INDEX.is_file(), reason="SPA dist not built")
def test_assets_mount_or_404_not_spa_shell(client: TestClient):
    # Missing asset should not return the SPA index document as a soft 200 shell
    # when the assets mount is present; accept 404 JSON/plain.
    res = client.get("/assets/definitely-missing-chunk.js")
    if res.status_code == 200 and "text/html" in res.headers.get("content-type", ""):
        pytest.fail("Missing /assets/* must not fall through to SPA index.html")
    assert res.status_code in {404, 405}
