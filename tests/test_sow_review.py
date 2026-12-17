"""The review_outstanding producer for a generated SOW (#261)."""

from __future__ import annotations

from sowsprint.review.decisions import ReviewerDecisions
from sowsprint.review.sow_review import finding_ids_from_critique, review_outstanding_for_run
from sowsprint.review.workflow import CorrectionResolutions

CRITIQUE = {"findings": [{"description": "a"}, {"description": "b"}, {"description": "c"}]}


def test_findings_are_numbered_in_report_order() -> None:
    assert finding_ids_from_critique(CRITIQUE) == ["F-1", "F-2", "F-3"]
    assert finding_ids_from_critique(None) == []


def test_undecided_findings_are_outstanding(tmp_path) -> None:
    db = tmp_path / "workflow.db"
    outstanding, summary = review_outstanding_for_run(ledger_path=db, run_id="run-1", revision="rev-2",
                                                      critique=CRITIQUE)
    assert outstanding == 3
    assert summary.counts == {"awaiting_decision": 3, "awaiting_correction": 0, "resolved": 0, "outstanding": 3}


def test_recorded_decisions_close_findings_and_corrections_need_a_resolution(tmp_path) -> None:
    db = tmp_path / "workflow.db"
    decisions = ReviewerDecisions(db)
    decisions.record(review_id="run-1", finding_id="F-1", revision="rev-2", reviewer="Maya Chen",
                     action="confirm_finding")
    decisions.record(review_id="run-1", finding_id="F-2", revision="rev-2", reviewer="Maya Chen",
                     action="request_correction")
    decisions.record(review_id="run-1", finding_id="F-3", revision="rev-2", reviewer="Maya Chen",
                     action="mark_reviewed_with_reason", reason="accepted by legal")

    outstanding, summary = review_outstanding_for_run(ledger_path=db, run_id="run-1", revision="rev-2",
                                                      critique=CRITIQUE)
    assert outstanding == 1 and summary.awaiting_correction == ("F-2",)

    CorrectionResolutions(db).record(review_id="run-1", finding_id="F-2", revision="rev-2", kind="verified",
                                     reviewer="Maya Chen")
    outstanding, _ = review_outstanding_for_run(ledger_path=db, run_id="run-1", revision="rev-2",
                                               critique=CRITIQUE)
    assert outstanding == 0


def test_decisions_for_another_revision_do_not_count(tmp_path) -> None:
    db = tmp_path / "workflow.db"
    ReviewerDecisions(db).record(review_id="run-1", finding_id="F-1", revision="rev-1", reviewer="Maya Chen",
                                 action="confirm_finding")
    outstanding, _ = review_outstanding_for_run(ledger_path=db, run_id="run-1", revision="rev-2",
                                               critique={"findings": [{"description": "a"}]})
    assert outstanding == 1
