"""Reviewer decisions: persisted, revision-bound, and separate from the machine verdict."""

from __future__ import annotations

import pytest

from sowsprint.review.decisions import ACTIONS, ReviewerDecisions


def test_a_decision_is_recorded_with_identity_action_reason_and_timestamp(tmp_path) -> None:
    store = ReviewerDecisions(tmp_path / "decisions.db")
    decision = store.record(review_id="r1", finding_id="F-1", revision="rev-2", reviewer="A. Reviewer",
                            action="confirm_finding")
    assert decision.reviewer == "A. Reviewer"
    assert decision.action == "confirm_finding"
    assert decision.revision == "rev-2"
    assert decision.created_at
    assert store.for_review("r1", revision="rev-2") == [decision]


def test_decisions_from_another_revision_are_stale_not_applied(tmp_path) -> None:
    store = ReviewerDecisions(tmp_path / "decisions.db")
    store.record(review_id="r1", finding_id="F-1", revision="rev-1", reviewer="R", action="confirm_finding")
    assert store.for_review("r1", revision="rev-2") == []
    stale = store.stale_decisions("r1", revision="rev-2")
    assert [d.revision for d in stale] == ["rev-1"]


@pytest.mark.parametrize("action", ["dismiss_with_reason", "mark_reviewed_with_reason"])
def test_reason_is_required_where_the_action_implies_it(tmp_path, action: str) -> None:
    store = ReviewerDecisions(tmp_path / "decisions.db")
    with pytest.raises(ValueError):
        store.record(review_id="r1", finding_id="F-1", revision="rev-1", reviewer="R", action=action)
    decision = store.record(review_id="r1", finding_id="F-1", revision="rev-1", reviewer="R",
                            action=action, reason="outside the agreed scope")
    assert decision.reason == "outside the agreed scope"


def test_unknown_action_and_missing_reviewer_are_rejected(tmp_path) -> None:
    store = ReviewerDecisions(tmp_path / "decisions.db")
    with pytest.raises(ValueError):
        store.record(review_id="r1", finding_id="F-1", revision="rev-1", reviewer="R", action="accept")
    with pytest.raises(ValueError):
        store.record(review_id="r1", finding_id="F-1", revision="rev-1", reviewer="", action="confirm_finding")


def test_confirming_a_finding_is_not_approval() -> None:
    assert "confirm_finding" in ACTIONS
    assert not any(action in ACTIONS for action in ("approve", "approve_contract", "provision"))
