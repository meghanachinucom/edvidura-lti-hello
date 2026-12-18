"""Synthetic demo seed must refuse production DSNs (no force bypass)."""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_seed_safe_demo_refuses_production_hostname(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "demo")
    monkeypatch.setenv("ALLOW_DEMO_SEED", "1")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://edvidura_app:x@edvidura-app-production.example/edvidura",
    )
    monkeypatch.setenv("ALLOW_DEMO_SEED_FORCE", "1")  # must still refuse
    sys.path.insert(0, str(ROOT))
    # Import main and invoke
    ns = runpy.run_path(str(ROOT / "scripts" / "seed_safe_demo.py"))
    assert ns["main"]() == 2


def test_seed_safe_demo_refuses_without_allow(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "demo")
    monkeypatch.delenv("ALLOW_DEMO_SEED", raising=False)
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql://edvidura_app:x@127.0.0.1:5433/edvidura"
    )
    ns = runpy.run_path(str(ROOT / "scripts" / "seed_safe_demo.py"))
    assert ns["main"]() == 2
