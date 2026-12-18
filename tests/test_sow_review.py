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
                     action="mark_reviewed_with_reason", reason="reviewed by legal")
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
                                 action="mark_reviewed_with_reason", reason="reviewed by legal")
    outstanding, _ = review_outstanding_for_run(ledger_path=db, run_id="run-1", revision="rev-2",
                                               critique={"findings": [{"description": "a"}]})
    assert outstanding == 1


def test_workspace_review_state_is_zero_only_when_decided_and_approved(tmp_path) -> None:
    from sowsprint.review.sow_review import workspace_review_state
    from sowsprint.review.workflow import ApprovalLedger

    decisions_db = tmp_path / "workflow.db"
    approvals_db = tmp_path / "approvals.db"
    one = {"findings": [{"description": "a"}]}

    # no decisions, no approval -> unknown
    assert workspace_review_state(decisions_path=decisions_db, approvals_path=approvals_db,
                                  review_id="SOW", revision="rev-2", critique=one) is None
    # decisions recorded, but no approval yet -> unknown
    decisions = ReviewerDecisions(decisions_db)
    decisions.record(review_id="SOW", finding_id="F-1", revision="rev-2", reviewer="Maya Chen",
                     action="mark_reviewed_with_reason", reason="reviewed by legal")
    assert workspace_review_state(decisions_path=decisions_db, approvals_path=approvals_db,
                                  review_id="SOW", revision="rev-2", critique=one) is None
    # approval recorded for another revision -> unknown for rev-2
    ApprovalLedger(approvals_db).record(review_id="SOW", revision="rev-1", reviewer="Maya Chen")
    assert workspace_review_state(decisions_path=decisions_db, approvals_path=approvals_db,
                                  review_id="SOW", revision="rev-2", critique=one) is None
    # approval for the exact revision + all decided -> 0
    ApprovalLedger(approvals_db).record(review_id="SOW", revision="rev-2", reviewer="Maya Chen")
    assert workspace_review_state(decisions_path=decisions_db, approvals_path=approvals_db,
                                  review_id="SOW", revision="rev-2", critique=one) == 0
    # no critique at all -> unknown, never zero
    assert workspace_review_state(decisions_path=decisions_db, approvals_path=approvals_db,
                                  review_id="SOW", revision="rev-2", critique=None) is None


def test_authorised_workspace_approval_enables_publication_subject_to_other_gates(tmp_path) -> None:
    from sowsprint.policy import BlockCode, evaluate_publication
    from sowsprint.review.sow_review import workspace_review_state
    from sowsprint.review.workflow import ApprovalLedger

    decisions_db = tmp_path / "workflow.db"
    approvals_db = tmp_path / "approvals.db"
    critique = {"findings": [{"description": "a"}]}
    ReviewerDecisions(decisions_db).record(review_id="run-1", finding_id="F-1", revision="snap-1",
                                           reviewer="Maya Chen", action="mark_reviewed_with_reason", reason="reviewed by legal")
    ApprovalLedger(approvals_db).record(review_id="run-1", revision="snap-1", reviewer="Maya Chen")

    state = workspace_review_state(decisions_path=decisions_db, approvals_path=approvals_db,
                                   review_id="run-1", revision="snap-1", critique=critique)
    assert state == 0
    decision = evaluate_publication(mode="live", audit_passed=True, approved=True, review_outstanding=state)
    assert decision.allowed

    # the same records do not cover a different snapshot digest
    other = workspace_review_state(decisions_path=decisions_db, approvals_path=approvals_db,
                                   review_id="run-1", revision="snap-2", critique=critique)
    assert other is None
    blocked = evaluate_publication(mode="live", audit_passed=True, approved=True, review_outstanding=other)
    assert not blocked.allowed and blocked.code is BlockCode.REVIEW_STATE_MISSING


def test_an_approval_does_not_override_unresolved_findings(tmp_path) -> None:
    """Even if an approval record exists, an undecided finding keeps publication blocked."""
    from sowsprint.policy import BlockCode, evaluate_publication
    from sowsprint.review.sow_review import workspace_review_state
    from sowsprint.review.workflow import ApprovalLedger

    decisions_db = tmp_path / "workflow.db"
    approvals_db = tmp_path / "approvals.db"
    critique = {"findings": [{"description": "a"}, {"description": "b"}]}
    # one finding decided, one not; an approval was nevertheless recorded for the snapshot
    ReviewerDecisions(decisions_db).record(review_id="run-1", finding_id="F-1", revision="snap-1",
                                           reviewer="Maya Chen", action="mark_reviewed_with_reason", reason="reviewed by legal")
    ApprovalLedger(approvals_db).record(review_id="run-1", revision="snap-1", reviewer="Maya Chen")
    state = workspace_review_state(decisions_path=decisions_db, approvals_path=approvals_db,
                                   review_id="run-1", revision="snap-1", critique=critique)
    assert state is None
    decision = evaluate_publication(mode="live", audit_passed=True, approved=True, review_outstanding=state)
    assert not decision.allowed and decision.code is BlockCode.REVIEW_STATE_MISSING


def test_an_approval_for_another_revision_does_not_authorise_the_current_one(tmp_path) -> None:
    from sowsprint.policy import BlockCode, evaluate_publication
    from sowsprint.review.sow_review import workspace_review_state
    from sowsprint.review.workflow import ApprovalLedger

    decisions_db = tmp_path / "workflow.db"
    approvals_db = tmp_path / "approvals.db"
    critique = {"findings": [{"description": "a"}]}
    ReviewerDecisions(decisions_db).record(review_id="run-1", finding_id="F-1", revision="snap-2",
                                           reviewer="Maya Chen", action="mark_reviewed_with_reason", reason="reviewed by legal")
    ApprovalLedger(approvals_db).record(review_id="run-1", revision="snap-1", reviewer="Maya Chen")
    stale = workspace_review_state(decisions_path=decisions_db, approvals_path=approvals_db,
                                   review_id="run-1", revision="snap-2", critique=critique)
    assert stale is None
    decision = evaluate_publication(mode="live", audit_passed=True, approved=True, review_outstanding=stale)
    assert not decision.allowed and decision.code is BlockCode.REVIEW_STATE_MISSING
