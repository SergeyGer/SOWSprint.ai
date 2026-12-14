"""The public five-class view must be a mapping, never a destructive change (Reviewer Assistance Mode)."""

from __future__ import annotations

import pytest

from sowsprint.rag.presentation import (
    OPERATIONAL_STATES,
    PUBLIC_VERDICTS,
    PublicVerdict,
    is_approval,
    reason_codes,
    reviewer_action,
    to_public,
)


def test_every_internal_status_maps_to_a_public_verdict() -> None:
    internal = [
        "supported", "contradicted", "conflicting_evidence",
        "not_found", "requires_review", "not_applicable",
    ]
    assert [to_public(status).value for status in internal] == [
        "supported", "contradicted", "conflicting_evidence",
        "manual_review", "manual_review", "not_applicable",
    ]


def test_the_absent_and_insufficient_findings_share_one_reviewer_action() -> None:
    """They are mapped together because the action is the same, not because the findings are the same."""
    assert to_public("not_found") is to_public("requires_review") is PublicVerdict.MANUAL_REVIEW
    assert reviewer_action(PublicVerdict.MANUAL_REVIEW) == "review manually"


def test_manual_review_is_never_an_approval() -> None:
    for verdict in (PublicVerdict.MANUAL_REVIEW, PublicVerdict.CONTRADICTED,
                    PublicVerdict.CONFLICTING_EVIDENCE, PublicVerdict.NOT_APPLICABLE,
                    PublicVerdict.OPERATIONAL_ERROR):
        assert is_approval(verdict) is False
    assert is_approval(PublicVerdict.SUPPORTED) is True


def test_operational_states_are_not_verdicts() -> None:
    """A retrieval failure must not be shown as a missing-evidence finding."""
    for state in OPERATIONAL_STATES:
        assert to_public(state) is PublicVerdict.OPERATIONAL_ERROR
        assert "no finding was produced" in reviewer_action(PublicVerdict.OPERATIONAL_ERROR)


def test_the_internal_status_survives_into_the_diagnostic_block() -> None:
    block = reason_codes("not_found", missing_components=["marketing analytics"], limitations=["subject absent"])
    assert block["internal_status"] == "not_found"
    assert block["public_verdict"] == "manual_review"
    assert block["missing_components"] == ["marketing analytics"]
    assert block["evidence_limitations"] == ["subject absent"]


def test_an_unknown_status_is_refused_rather_than_guessed() -> None:
    with pytest.raises(ValueError):
        to_public("something_new")


def test_the_public_vocabulary_is_five_classes() -> None:
    assert len(PUBLIC_VERDICTS) == 5
