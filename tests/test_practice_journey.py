"""Practice Journey unit smoke — evaluate stubs + public exports (no DB)."""
from __future__ import annotations


def test_module_exports():
    from app.modules import practice_journey as pj

    assert callable(pj.list_tasks)
    assert callable(pj.submit_evidence)
    assert callable(pj.decide_evidence)
    assert callable(pj.complete_prerequisites)
    assert callable(pj.readiness_report)
    tasks = pj.list_tasks(scenario="welding")
    assert len(tasks) >= 3
    assert all(t["scenario"] == "welding" for t in tasks)
    assert all(t["media_kind"] == "photo" for t in tasks)


def test_weldiq_stub_uneven_bead():
    from app.modules.practice_journey.evaluate import evaluate_for_scenario

    result = evaluate_for_scenario(
        "welding",
        media_ref="weld_uneven_bead_01.jpg",
        task_meta={"weld_type": "fillet"},
    )
    assert result["is_suggestion"] is True
    assert result["adapter"] == "weldiq_stub"
    assert result["surface_check_only"] is True
    skills = {f["skill"] for f in result["findings"]}
    assert "bead_width_consistency" in skills


def test_weldiq_stub_clean_ok():
    from app.modules.practice_journey.evaluate import evaluate_for_scenario

    result = evaluate_for_scenario("welding", media_ref="weld_clean_ok.jpg")
    assert result["confidence"] == "high"
    assert result["findings"][0]["severity"] == "ok"


def test_reinforce_plan_skips_vr():
    from app.modules.practice_journey.evaluate import build_reinforce_plan

    findings = [
        {
            "skill": "undercut",
            "severity": "needs_work",
            "what_seen": "Possible undercut",
        }
    ]
    plan = build_reinforce_plan(findings, skip_vr=True)
    kinds = [s["kind"] for s in plan]
    assert "micro_video" in kinds
    assert "bench_retry" in kinds
    assert "vr_exercise" not in kinds


def test_media_gate_blur():
    from app.modules.practice_journey.service import _check_media

    ok, note = _check_media("photo", "weld_blur_dark.jpg", "welding")
    assert ok is False
    assert "unusable" in note.lower() or "blur" in note.lower()
