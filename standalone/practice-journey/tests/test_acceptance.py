"""Scenario requirements — acceptance tests for standalone practice-journey."""
from __future__ import annotations

from app import domain as pe


def _seed(tid: str):
    store = pe.reset_memory_store()
    tasks = pe.ensure_default_tasks(tid, store=store)
    return store, tasks


def _prereq(tid: str, subject: str, store):
    return pe.complete_prerequisites(tid, subject, store=store)


def test_welding_needs_work_acceptance():
    tid = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
    store, tasks = _seed(tid)
    weld = next(t for t in tasks if t["task_code"] == "weld_fillet_flat")
    _prereq(tid, "student-1", store)

    submitted = pe.submit_evidence(
        tid,
        task_id=weld["id"],
        subject="student-1",
        media_ref="weld_uneven_bead_01.jpg",
        learner_name="Alex",
        store=store,
    )
    assert submitted["ok"] is True
    assert submitted["surface_check_only"] is True
    findings = submitted["evaluation"]["findings"]
    assert any(f["skill"] == "travel_speed" for f in findings)

    decided = pe.decide(
        tid,
        evidence_id=submitted["evidence"]["id"],
        instructor_subject="teacher-1",
        decision="reinforce",
        message="Good stance — next, keep bead width even with steady travel speed.",
        in_person_notes="Torch angle looked steady in person.",
        store=store,
    )
    kinds = [s["kind"] for s in decided["reinforce_plan"]["steps"]]
    assert "micro_video" in kinds and "vr_exercise" in kinds and "bench_retry" in kinds


def test_welding_improvement_comparison():
    tid = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
    store, tasks = _seed(tid)
    weld = next(t for t in tasks if t["task_code"] == "weld_fillet_flat")
    _prereq(tid, "student-2", store)

    first = pe.submit_evidence(
        tid, task_id=weld["id"], subject="student-2", media_ref="weld_uneven_01.jpg", store=store
    )
    pe.decide(
        tid,
        evidence_id=first["evidence"]["id"],
        instructor_subject="teacher-1",
        decision="reinforce",
        message="Good effort — next, slow the travel speed.",
        store=store,
    )
    second = pe.submit_evidence(
        tid, task_id=weld["id"], subject="student-2", media_ref="weld_clean_ok.jpg", store=store
    )
    assert second["comparison"]["trend"] == "better"
    decided = pe.decide(
        tid,
        evidence_id=second["evidence"]["id"],
        instructor_subject="teacher-1",
        decision="advance",
        message="Good clean bead — ready for the next position.",
        soundness_from_instructor=True,
        confirm_level_unlock=True,
        store=store,
    )
    assert decided["decision"]["decision"] == "advance"


def test_welding_surface_check_limit():
    tid = "cccccccc-cccc-cccc-cccc-cccccccccccc"
    store, tasks = _seed(tid)
    weld = next(t for t in tasks if t["task_code"] == "weld_fillet_flat")
    _prereq(tid, "student-3", store)
    submitted = pe.submit_evidence(
        tid, task_id=weld["id"], subject="student-3", media_ref="weld_clean_ok.jpg", store=store
    )
    assert submitted["evaluation"]["surface_check_only"] is True


def test_automotive_safety_step_cannot_advance():
    tid = "dddddddd-dddd-dddd-dddd-dddddddddddd"
    store, tasks = _seed(tid)
    auto = next(t for t in tasks if t["task_code"] == "auto_hv_isolation")
    _prereq(tid, "student-4", store)
    submitted = pe.submit_evidence(
        tid, task_id=auto["id"], subject="student-4", media_ref="clip_miss_isolation.mp4", store=store
    )
    try:
        pe.decide(
            tid,
            evidence_id=submitted["evidence"]["id"],
            instructor_subject="teacher-1",
            decision="advance",
            message="Good effort — next, show isolation clearly.",
            store=store,
        )
        assert False, "should block advance"
    except ValueError as exc:
        assert "safety-critical" in str(exc).lower() or "A-04" in str(exc)

    decided = pe.decide(
        tid,
        evidence_id=submitted["evidence"]["id"],
        instructor_subject="teacher-1",
        decision="reinforce",
        message="Good PPE — next, make the isolation check clearly visible.",
        store=store,
    )
    assert any(s["skill"] == "hv_isolation_check" for s in decided["reinforce_plan"]["steps"])


def test_progression_and_readiness():
    tid = "eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee"
    store, tasks = _seed(tid)
    weld = next(t for t in tasks if t["task_code"] == "weld_fillet_flat")
    _prereq(tid, "student-5", store)
    for i in range(2):
        sub = pe.submit_evidence(
            tid, task_id=weld["id"], subject="student-5", media_ref=f"weld_clean_ok_{i}.jpg", store=store
        )
        pe.decide(
            tid,
            evidence_id=sub["evidence"]["id"],
            instructor_subject="teacher-1",
            decision="advance",
            message="Good clean bead — continue to the next practice.",
            confirm_level_unlock=(i == 1),
            soundness_from_instructor=True,
            store=store,
        )
    report = pe.readiness_report(tid, "student-5", store=store)
    assert report["is_certificate"] is False
    assert "fillet_flat" in report["levels_or_cells_passed"]


def test_pretend_students_separate_and_replayable():
    tid = "ffffffff-ffff-ffff-ffff-ffffffffffff"
    store, _ = _seed(tid)
    report1 = pe.run_pretend(tid, seed=7, scenario="welding", store=store)
    assert report1["pretend"] is True and len(report1["students"]) == 5
    assert pe.instructor_queue(tid, pretend=False, store=store) == []
    report2 = pe.run_pretend(
        tid, seed=7, scenario="welding", expert_decisions=report1["expert_decision_bank"], store=store
    )
    assert [s["stall_stage"] for s in report1["students"]] == [s["stall_stage"] for s in report2["students"]]


def test_rejects_unusable_media_and_gates():
    tid = "11111111-1111-1111-1111-111111111111"
    store, tasks = _seed(tid)
    weld = next(t for t in tasks if t["task_code"] == "weld_fillet_flat")
    try:
        pe.submit_evidence(tid, task_id=weld["id"], subject="blocked", media_ref="weld_clean.jpg", store=store)
        assert False
    except ValueError:
        pass
    _prereq(tid, "student-x", store)
    result = pe.submit_evidence(
        tid, task_id=weld["id"], subject="student-x", media_ref="weld_blur_dark.jpg", store=store
    )
    assert result["ok"] is False and result["queued"] is False


def test_student_request_and_aliases():
    tid = "22222222-2222-2222-2222-222222222222"
    store, tasks = _seed(tid)
    weld = next(t for t in tasks if t["task_code"] == "weld_fillet_flat")
    _prereq(tid, "student-z", store)
    sub = pe.submit_evidence(
        tid, task_id=weld["id"], subject="student-z", media_ref="weld_uneven.jpg", store=store
    )
    req = pe.student_request(
        tid, subject="student-z", kind="human_review", message="Please review", evidence_id=sub["evidence"]["id"], store=store
    )
    assert req["kind"] == "human_review"
    decided = pe.decide(
        tid,
        evidence_id=sub["evidence"]["id"],
        instructor_subject="teacher-1",
        decision="pass",
        message="Good clean attempt — ready when soundness is confirmed.",
        store=store,
    )
    assert decided["decision"]["decision"] == "advance"
