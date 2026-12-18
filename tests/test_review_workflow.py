"""Review workflow counters and approval gating (P0-01 / P0-02)."""

from __future__ import annotations

import pytest

from sowsprint.review.workflow import (
    ApprovalLedger,
    CorrectionResolutions,
    approval_allowed,
    document_revision,
    revision_change,
    summarise_workflow,
)


def test_two_outstanding_findings_are_both_counted() -> None:
    summary = summarise_workflow(finding_ids=["F-1", "F-2", "F-3"], decisions={"F-3": "confirm_finding"},
                                 resolutions={})
    # Confirming a finding agrees it is real; it does not resolve it -- a verified correction or an exception does.
    assert summary.counts == {"awaiting_decision": 2, "awaiting_correction": 1, "resolved": 0, "outstanding": 3}


def test_a_correction_request_does_not_resolve_the_finding() -> None:
    summary = summarise_workflow(finding_ids=["F-1"], decisions={"F-1": "request_correction"}, resolutions={})
    assert summary.awaiting_correction == ("F-1",)
    assert summary.total_outstanding == 1


def test_a_verified_correction_resolves_the_finding() -> None:
    summary = summarise_workflow(finding_ids=["F-1"], decisions={"F-1": "request_correction"},
                                 resolutions={"F-1": "verified"})
    assert summary.resolved == ("F-1",)
    assert summary.total_outstanding == 0


def test_a_specialist_referral_still_awaits_a_decision() -> None:
    summary = summarise_workflow(finding_ids=["F-1"], decisions={"F-1": "refer_to_specialist"},
                                 resolutions={})
    assert summary.awaiting_decision == ("F-1",)


def test_approval_requires_zero_outstanding_and_the_current_revision() -> None:
    open_summary = summarise_workflow(finding_ids=["F-1"], decisions={}, resolutions={})
    allowed, reason = approval_allowed(open_summary, workflow="sow_draft", approved_revision="",
                                       current_revision="rev-2")
    assert allowed is False and "outstanding" in reason

    closed = summarise_workflow(finding_ids=["F-1"], decisions={"F-1": "confirm_finding"}, resolutions={"F-1": "verified"})
    allowed, _ = approval_allowed(closed, workflow="sow_draft", approved_revision="", current_revision="rev-2")
    assert allowed is True
    stale, reason = approval_allowed(closed, workflow="sow_draft", approved_revision="rev-1",
                                     current_revision="rev-2")
    assert stale is False and "changed" in reason


def test_a_contract_audit_is_never_approvable() -> None:
    closed = summarise_workflow(finding_ids=["F-1"], decisions={"F-1": "confirm_finding"}, resolutions={"F-1": "verified"})
    allowed, reason = approval_allowed(closed, workflow="contract_audit", approved_revision="",
                                       current_revision="rev-1")
    assert allowed is False and "never approves" in reason


def test_resolutions_are_revision_bound_and_exceptions_require_justification(tmp_path) -> None:
    store = CorrectionResolutions(tmp_path / "res.db")
    store.record(review_id="r", finding_id="F-1", revision="rev-1", kind="verified", reviewer="R")
    assert store.for_review("r", revision="rev-1") == {"F-1": "verified"}
    assert store.for_review("r", revision="rev-2") == {}

    try:
        store.record(review_id="r", finding_id="F-1", revision="rev-1", kind="exception", reviewer="R")
    except ValueError as exc:
        assert "justification" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("an exception without justification was accepted")

    store.record(review_id="r", finding_id="F-1", revision="rev-1", kind="exception", reviewer="R",
                 justification="regulator approved the delay in writing")
    assert store.for_review("r", revision="rev-1") == {"F-1": "exception"}


def test_approval_is_blocked_while_a_blocking_assessment_finding_remains() -> None:
    closed = summarise_workflow(finding_ids=["F-1"], decisions={"F-1": "confirm_finding"}, resolutions={"F-1": "verified"})
    allowed, reason = approval_allowed(closed, workflow="sow_draft", approved_revision="",
                                       current_revision="rev-2", automated_blocking=1)
    assert allowed is False and "blocking" in reason
    allowed, _ = approval_allowed(closed, workflow="sow_draft", approved_revision="",
                                  current_revision="rev-2", automated_blocking=0)
    assert allowed is True


def test_changed_content_creates_a_new_revision_and_invalidates_the_approval() -> None:
    old = document_revision("retain records for 24 months")
    new, changed = revision_change(old, "retain records for 12 months")
    assert changed is True and new != old
    same, unchanged = revision_change(old, "retain records for 24 months")
    assert unchanged is False and same == old

    closed = summarise_workflow(finding_ids=["F-1"], decisions={"F-1": "confirm_finding"}, resolutions={"F-1": "verified"})
    allowed, reason = approval_allowed(closed, workflow="sow_draft", approved_revision=old, current_revision=new)
    assert allowed is False and "changed" in reason


def test_approvals_are_revision_bound_and_an_earlier_one_is_stale(tmp_path) -> None:
    ledger = ApprovalLedger(tmp_path / "approvals.db")
    ledger.record(review_id="Supplier onboarding portal", revision="Revision 1", reviewer="Maya Chen")
    rows = ledger.approvals("Supplier onboarding portal")
    assert [(r, who) for r, who, _ in rows] == [("Revision 1", "Maya Chen")]
    assert "Revision 2" not in [r for r, _, _ in rows]
    with pytest.raises(ValueError):
        ledger.record(review_id="x", revision="Revision 1", reviewer="")


def test_publication_is_blocked_by_outstanding_reviewer_decisions() -> None:
    from sowsprint.policy import BlockCode, evaluate_publication

    blocked = evaluate_publication(mode="live", audit_passed=True, approved=True, review_outstanding=1)
    assert not blocked.allowed
    assert blocked.code is BlockCode.REVIEW_INCOMPLETE
    assert "Reviewer decisions are still outstanding" in blocked.reason

    allowed = evaluate_publication(mode="live", audit_passed=True, approved=True, review_outstanding=0)
    assert allowed.allowed


def test_missing_review_state_blocks_publication_and_never_reads_as_zero() -> None:
    from sowsprint.policy import BlockCode, evaluate_publication

    decision = evaluate_publication(mode="live", audit_passed=True, approved=True)
    assert not decision.allowed
    assert decision.code is BlockCode.REVIEW_STATE_MISSING
    assert "Complete the review in the Workspace" in decision.reason


def test_legacy_approval_cannot_bypass_the_workspace_review_requirement() -> None:
    """An approval without an established review state is refused: legacy approval grants nothing by itself."""
    from sowsprint.policy import BlockCode, evaluate_publication

    legacy = evaluate_publication(mode="live", audit_passed=True, approved=True, approved_snapshot="snap-1",
                                  current_snapshot=None)
    assert not legacy.allowed and legacy.code is BlockCode.REVIEW_STATE_MISSING

    workspace_approved = evaluate_publication(mode="live", audit_passed=True, approved=True,
                                              review_outstanding=0)
    assert workspace_approved.allowed, "a known zero review state with every other gate passed is publishable"


def test_confirming_a_finding_leaves_it_outstanding_until_resolved() -> None:
    confirmed = summarise_workflow(finding_ids=["F-1", "F-2"], decisions={"F-1": "confirm_finding",
                                                                         "F-2": "confirm_finding"}, resolutions={})
    assert confirmed.total_outstanding == 2
    assert confirmed.counts["awaiting_correction"] == 2
    assert confirmed.counts["resolved"] == 0

    verified = summarise_workflow(finding_ids=["F-1"], decisions={"F-1": "confirm_finding"},
                                  resolutions={"F-1": "verified"})
    exception = summarise_workflow(finding_ids=["F-1"], decisions={"F-1": "confirm_finding"},
                                   resolutions={"F-1": "exception"})
    assert verified.resolved == ("F-1",) and exception.resolved == ("F-1",)
