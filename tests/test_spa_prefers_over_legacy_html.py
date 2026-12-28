"""SPA must win over Jinja HTML shell for teacher/learn page GETs."""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app, prefer_spa_over_legacy_html

ROOT = Path(__file__).resolve().parents[1]
SPA_INDEX = ROOT / "frontend-react" / "dist" / "index.html"


@pytest.fixture
def client():
    return TestClient(app)


def test_prefer_helper_teacher_page_not_export():
    assert prefer_spa_over_legacy_html("/teacher/attempts") is SPA_INDEX.is_file()
    assert prefer_spa_over_legacy_html("/teacher/attempts.csv") is False
    assert prefer_spa_over_legacy_html("/teacher/analytics.json") is False
    assert prefer_spa_over_legacy_html("/learn/coach/shortcuts") is False
    assert prefer_spa_over_legacy_html("/api/v1/app/home") is False
    assert prefer_spa_over_legacy_html("/manuals/abc-123") is False
    assert prefer_spa_over_legacy_html("/read/manuals/abc-123") is False
    assert prefer_spa_over_legacy_html("/manuals") is SPA_INDEX.is_file()
    assert prefer_spa_over_legacy_html("/ops/login") is False
    assert prefer_spa_over_legacy_html("/onboard") is False


@pytest.mark.skipif(not SPA_INDEX.is_file(), reason="SPA dist not built")
def test_teacher_attempts_serves_spa_not_jinja(client: TestClient, monkeypatch):
    monkeypatch.delenv("LEGACY_HTML_SHELL", raising=False)
    res = client.get("/teacher/attempts")
    assert res.status_code == 200
    assert "text/html" in res.headers.get("content-type", "")
    body = res.text.lower()
    assert "<!doctype html>" in body or "<html" in body
    # Jinja instructor_overview markers should not appear in the Vite shell.
    assert "instructor_overview" not in body
    assert 'id="root"' in body or "id='root'" in body or "<div id=root" in body


@pytest.mark.skipif(not SPA_INDEX.is_file(), reason="SPA dist not built")
def test_legacy_html_shell_opt_in_restores_jinja(client: TestClient, monkeypatch):
    monkeypatch.setenv("LEGACY_HTML_SHELL", "1")
    # Helper must honor the flag even if dist exists.
    from app.main import prefer_spa_over_legacy_html as pref

    assert pref("/teacher/attempts") is False


@pytest.mark.skipif(not SPA_INDEX.is_file(), reason="SPA dist not built")
def test_teacher_csv_export_still_backend(client: TestClient, monkeypatch):
    monkeypatch.delenv("LEGACY_HTML_SHELL", raising=False)
    res = client.get("/teacher/attempts.csv")
    # Unauthenticated → redirect/HTML error from shell, but not the SPA index soft-200.
    if res.status_code == 200 and "text/html" in res.headers.get("content-type", ""):
        body = res.text.lower()
        assert 'id="root"' not in body and "id='root'" not in body
