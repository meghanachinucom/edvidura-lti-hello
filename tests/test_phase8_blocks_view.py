"""Tenant-facing Lego blocks view: module helper + GET /api/v1/app/blocks."""
from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules import tenancy
from app.modules.tenancy import tenant_block_view

SESSION_REGISTRY: dict[str, dict[str, Any]] = {}
TENANT = "11111111-1111-1111-1111-111111111111"


# ---------------------------------------------------------------- module helper


def _by_id(view: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {b["id"]: b for b in view["blocks"]}


def test_view_marks_selected_blocks_active_and_hides_internal_detail():
    view = tenant_block_view(["lms_core", "lti_integration", "virtual_classroom"], {})
    rows = _by_id(view)
    assert rows["lms_core"]["enabled"] and rows["lms_core"]["active"]
    # partner block can be recorded on a deal but never counts as active
    assert rows["virtual_classroom"]["enabled"] is True
    assert rows["virtual_classroom"]["active"] is False
    assert rows["assessment_tool"]["enabled"] is False
    assert view["summary"]["selection"] == "explicit"
    assert view["summary"]["selected"] == 3
    # internal roadmap detail is opt-in
    assert "notes" not in rows["lms_core"] and "track" not in rows["lms_core"]
    assert "presets" not in view


def test_view_include_internal_adds_roadmap_and_presets():
    view = tenant_block_view(["lms_core"], {}, include_internal=True)
    row = _by_id(view)["lms_core"]
    assert {"track", "queue", "notes"} <= set(row)
    assert view["presets"] and {"id", "count", "enabled_count"} <= set(view["presets"][0])


def test_view_legacy_tenant_falls_back_to_capability_flags():
    caps = {"quiz_graded": True, "quiz_practice": True}
    view = tenant_block_view(None, caps)
    rows = _by_id(view)
    assert view["summary"]["selection"] == "capabilities"
    assert rows["assessment_tool"]["active"] is True
    assert rows["assessment_tool"]["enabled"] is False  # not explicitly selected
    assert rows["micro_learning"]["active"] is False  # study_plan is off


def test_view_summary_counts_match_rows():
    view = tenant_block_view(["lms_core", "lti_integration"], {})
    s = view["summary"]
    assert s["total"] == len(view["blocks"]) == sum(s["by_state"].values())
    assert s["active"] == sum(1 for b in view["blocks"] if b["active"]) == 2


# ---------------------------------------------------------------- HTTP route


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture(autouse=True)
def _mocks(monkeypatch):
    SESSION_REGISTRY.clear()
    from app import quiz_routes
    from app.api.app_client import auth as app_auth

    def _resolve(request=None, token=None):
        return SESSION_REGISTRY.get(token) if token else None

    monkeypatch.setattr(app_auth, "resolve_quiz_session", _resolve)
    monkeypatch.setattr(app_auth, "load_quiz_context", lambda tok: SESSION_REGISTRY.get(tok))
    monkeypatch.setattr(quiz_routes, "resolve_quiz_session", _resolve)
    monkeypatch.setattr(quiz_routes, "load_quiz_context", lambda tok: SESSION_REGISTRY.get(tok))
    monkeypatch.setattr(
        tenancy,
        "profile_for_tenant",
        lambda tid: {
            "segment": "school",
            "capabilities": {"quiz_graded": True},
            "enabled_blocks": ["lms_core", "lti_integration"],
        },
    )


def _headers(role: str) -> dict[str, str]:
    tok = f"tok-blocks-{role}"
    SESSION_REGISTRY[tok] = {
        "tenant_id": TENANT,
        "subject": role,
        "learner_name": role,
        "is_instructor": role == "teacher",
        "is_school_admin": role == "admin",
        "quiz_token": tok,
        "lti_context_id": "ctx-1",
    }
    return {"Authorization": f"Bearer {tok}"}


def test_blocks_requires_auth(client: TestClient):
    assert client.get("/api/v1/app/blocks").status_code in (401, 403)


def test_blocks_forbidden_for_learner(client: TestClient):
    res = client.get("/api/v1/app/blocks", headers=_headers("learner"))
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "forbidden"


def test_blocks_teacher_gets_catalog_without_internal_detail(client: TestClient):
    res = client.get("/api/v1/app/blocks", headers=_headers("teacher"))
    assert res.status_code == 200
    data = res.json()["data"]
    assert res.json()["ok"] is True
    rows = _by_id(data)
    assert rows["lms_core"]["active"] is True
    assert "notes" not in rows["lms_core"]
    assert "presets" not in data
    assert data["segment"] == "school"


def test_blocks_admin_gets_roadmap_detail_and_presets(client: TestClient):
    res = client.get("/api/v1/app/blocks", headers=_headers("admin"))
    assert res.status_code == 200
    data = res.json()["data"]
    assert "notes" in _by_id(data)["lms_core"]
    assert data["presets"]


def test_blocks_is_documented_in_app_openapi():
    paths = app.openapi()["paths"]
    assert "/api/v1/app/blocks" in paths
    assert set(paths["/api/v1/app/blocks"]) >= {"get", "patch"}


def test_blocks_get_reports_can_manage_only_for_admin(client: TestClient):
    teacher = client.get("/api/v1/app/blocks", headers=_headers("teacher")).json()["data"]
    admin = client.get("/api/v1/app/blocks", headers=_headers("admin")).json()["data"]
    assert teacher["can_manage"] is False
    assert admin["can_manage"] is True


# ---------------------------------------------------------------- add / remove


def _plan(enabled, caps=None, **kw):
    from app.modules.tenancy import plan_block_change

    return plan_block_change("school", enabled, caps or {}, **kw)


def test_plan_adds_block_and_pulls_in_dependencies():
    out = _plan(["lms_core", "lti_integration"], enable=["assessment_tool"])
    assert "assessment_tool" in out["enabled_blocks"]
    assert out["added"] == ["assessment_tool"]
    assert out["capabilities"]["quiz_graded"] is True


def test_plan_enable_adds_missing_dependency_chain():
    out = _plan(["lms_core"], enable=["analytics_dashboard"])
    assert {"lti_integration", "data_ingestion", "analytics_dashboard"} <= set(
        out["enabled_blocks"]
    )


def test_plan_rejects_partner_and_unknown_blocks():
    with pytest.raises(ValueError, match="Not available yet"):
        _plan(["lms_core"], enable=["virtual_classroom"])
    with pytest.raises(ValueError, match="Unknown block"):
        _plan(["lms_core"], enable=["nope"])
    with pytest.raises(ValueError, match="both enabled and disabled"):
        _plan(["lms_core"], enable=["lti_integration"], disable=["lti_integration"])


def test_plan_cannot_remove_block_another_selected_block_needs():
    with pytest.raises(ValueError, match="depends on it"):
        _plan(["lms_core", "lti_integration", "assessment_tool"], disable=["lti_integration"])


def test_plan_remove_turns_capability_off_unless_shared():
    base = ["lms_core", "lti_integration", "micro_learning", "ple"]  # both own study_plan
    out = _plan(base, disable=["micro_learning"])
    assert out["removed"] == ["micro_learning"]
    assert out["capabilities"]["study_plan"] is True  # ple still needs it
    out = _plan(base, disable=["micro_learning", "ple"])
    assert out["capabilities"]["study_plan"] is False


def test_plan_legacy_tenant_keeps_existing_capabilities_and_unowned_flags():
    caps = {"quiz_graded": True, "quiz_practice": True, "video_library": True}
    out = _plan(None, caps, enable=["lesson_builder"])
    assert "assessment_tool" in out["enabled_blocks"]  # implied by caps, not dropped
    assert out["capabilities"]["quiz_graded"] is True
    assert out["capabilities"]["video_library"] is True  # no block owns it


@pytest.fixture
def stored(monkeypatch):
    """In-memory tenant row behind profile_for_tenant / db.set_tenant_blocks."""
    from app import db
    from app.modules.tenancy import capabilities as cap_mod

    state: dict[str, Any] = {
        "enabled_blocks": ["lms_core", "lti_integration"],
        "capabilities": {},
    }

    def _profile(tid):
        return {"segment": "school", **state}

    def _set(tid, *, enabled_blocks, capabilities):
        state["enabled_blocks"] = enabled_blocks
        state["capabilities"] = capabilities
        return {"id": tid}

    monkeypatch.setattr(tenancy, "profile_for_tenant", _profile)
    monkeypatch.setattr(cap_mod, "profile_for_tenant", _profile)
    monkeypatch.setattr(db, "set_tenant_blocks", _set)
    return state


def test_patch_blocks_requires_school_admin(client: TestClient, stored):
    body = {"enable": ["assessment_tool"]}
    assert client.patch("/api/v1/app/blocks", json=body).status_code in (401, 403)
    for role in ("learner", "teacher"):
        res = client.patch("/api/v1/app/blocks", json=body, headers=_headers(role))
        assert res.status_code == 403, role
    assert stored["enabled_blocks"] == ["lms_core", "lti_integration"]


def test_patch_blocks_admin_adds_and_view_reflects_it(client: TestClient, stored):
    res = client.patch(
        "/api/v1/app/blocks", json={"enable": ["assessment_tool"]}, headers=_headers("admin")
    )
    assert res.status_code == 200, res.text
    data = res.json()["data"]
    assert data["changed"]["added"] == ["assessment_tool"]
    assert _by_id(data)["assessment_tool"]["active"] is True
    assert stored["capabilities"]["quiz_graded"] is True


def test_patch_blocks_ignores_client_supplied_tenant(client: TestClient, stored, monkeypatch):
    seen: list[str] = []
    from app import db

    monkeypatch.setattr(
        db,
        "set_tenant_blocks",
        lambda tid, *, enabled_blocks, capabilities: seen.append(str(tid)) or {"id": tid},
    )
    res = client.patch(
        "/api/v1/app/blocks",
        json={"enable": ["assessment_tool"], "tenant_id": "22222222-2222-2222-2222-222222222222"},
        headers=_headers("admin"),
    )
    assert res.status_code == 200
    assert seen == [TENANT]


def test_patch_blocks_validation_errors(client: TestClient, stored):
    admin = _headers("admin")
    assert client.patch("/api/v1/app/blocks", json={}, headers=admin).status_code == 400
    res = client.patch(
        "/api/v1/app/blocks", json={"enable": ["virtual_classroom"]}, headers=admin
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "validation_error"
    res = client.patch("/api/v1/app/blocks", json={"disable": ["lti_integration"]}, headers=admin)
    assert res.status_code == 200  # nothing selected depends on it yet
    stored["enabled_blocks"] = ["lms_core", "lti_integration", "assessment_tool"]
    res = client.patch("/api/v1/app/blocks", json={"disable": ["lti_integration"]}, headers=admin)
    assert res.status_code == 400
