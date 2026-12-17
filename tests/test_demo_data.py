"""One demonstration dataset, consistent across screens (UX-03)."""

from __future__ import annotations

from sowsprint.demo_data import (
    ACCEPTANCE_CRITERIA,
    CASES,
    FINDINGS,
    MILESTONES,
    PEOPLE,
    assessment_counts,
    case_summaries,
)


def test_list_counts_are_derived_from_the_same_findings_the_detail_shows() -> None:
    for case in CASES:
        rows = list(FINDINGS[case["id"]])
        counts = assessment_counts(case["id"])
        assert counts["contradicted"] == sum(1 for f in rows if f["assessment"] == "contradicted")
        assert counts["manual_review"] == sum(1 for f in rows if f["assessment"] == "manual_review")
        assert counts["supported"] == sum(1 for f in rows if f["assessment"] == "supported")
        assert sum(counts.values()) == len(rows)


def test_ready_for_approval_case_has_no_outstanding_finding() -> None:
    ready = [s for s in case_summaries() if s["status"] == "Ready for approval"]
    assert ready and ready[0]["outstanding"] == 0
    incomplete = [s for s in case_summaries() if s["status"] == "Review incomplete"]
    assert incomplete and incomplete[0]["outstanding"] == 2


def test_every_owner_is_a_named_person_with_a_role() -> None:
    for case in CASES:
        assert case["owner"] in PEOPLE
        assert case["assigned_to"] in PEOPLE
    for milestone in MILESTONES:
        assert milestone["owner"] in PEOPLE


def test_milestones_follow_the_approved_timeline_and_sequence() -> None:
    positions = [(m["id"], m["start"], m["end"]) for m in MILESTONES]
    assert positions == [("M1", 1, 3), ("M2", 4, 7), ("M3", 8, 10), ("M4", 11, 12)]
    assert [m["status"] for m in MILESTONES] == ["accepted", "accepted", "active", "planned"]
    assert all(m["end"] <= 12 for m in MILESTONES)


def test_the_selected_milestone_has_acceptance_criteria_that_match_its_state() -> None:
    from sowsprint.demo_data import MILESTONES, SELECTED_MILESTONE

    selected = next(m for m in MILESTONES if m["id"] == SELECTED_MILESTONE)
    assert selected["status"] == "active"
    assert len(ACCEPTANCE_CRITERIA) == 3
    assert any(c["status"] == "Confirmed" for c in ACCEPTANCE_CRITERIA)


def test_each_finding_has_an_action_and_a_workflow_status_consistent_with_it() -> None:
    for case_id, findings in FINDINGS.items():
        for finding in findings:
            assert "action" in finding and "resolution" in finding
            if finding["action"] == "request_correction" and finding["resolution"] is None:
                assert finding["status"] == "Awaiting correction", (case_id, finding["id"])
            if finding["action"] in ("confirm_finding", "mark_reviewed_with_reason"):
                assert finding["status"] == "Resolved", (case_id, finding["id"])
