"""Targeted clause repair and per-finding verification (#326, #325)."""

from __future__ import annotations

import pytest

from sowsprint.review.repair import (
    RepairEdit,
    RepairError,
    apply_edits,
    parse_repair_edits,
    validate_edit,
    verify_edit,
)

PARENT = {
    "clauses": [
        {"number": "3.1", "heading": "Delivery", "body": "Delivery is in four milestones M1 to M4.", "locked": False},
        {"number": "7.2", "heading": "Liability", "body": "Liability is capped at the contract value.", "locked": True},
        {"number": "9.1", "heading": "Data", "body": "Personal data is not processed.", "locked": False},
    ]
}


def _edit(**overrides) -> RepairEdit:
    base = {
        "finding_id": "F-1",
        "target_clause_id": "3.1",
        "original_text": "four milestones M1 to M4",
        "required_correction": "Keep exactly the four milestones defined by the blueprint.",
        "proposed_replacement": "exactly four milestones (M1 to M4) with the refresh proof inside M4",
        "supporting_evidence": "Blueprint M4 acceptance requires the ten-day refresh proof.",
    }
    base.update(overrides)
    return RepairEdit(**base)


def test_an_edit_changes_only_the_target_clause() -> None:
    candidate, verifications = apply_edits(PARENT, [_edit()])
    assert verifications[0].verified
    assert "refresh proof inside M4" in candidate["clauses"][0]["body"]
    assert candidate["clauses"][1] == PARENT["clauses"][1]
    assert candidate["clauses"][2] == PARENT["clauses"][2]


def test_all_seven_fields_are_required() -> None:
    with pytest.raises(RepairError):
        parse_repair_edits([{"finding_id": "F-1", "target_clause_id": "3.1"}])
    with pytest.raises(RepairError):
        parse_repair_edits([])
    parsed = parse_repair_edits([{
        "finding_id": "F-1", "target_clause_id": "3.1", "original_text": "four milestones",
        "required_correction": "keep four", "proposed_replacement": "four milestones",
        "supporting_evidence": "brief",
    }])
    assert parsed[0].verification_result == "pending"


def test_a_locked_clause_cannot_be_edited() -> None:
    ok, reason = validate_edit(PARENT, _edit(target_clause_id="7.2", original_text="contract value"))
    assert not ok and "locked" in reason
    with pytest.raises(RepairError):
        apply_edits(PARENT, [_edit(target_clause_id="7.2", original_text="contract value")])


def test_an_edit_whose_original_text_is_absent_is_refused() -> None:
    ok, reason = validate_edit(PARENT, _edit(original_text="not in the clause"))
    assert not ok and "not present" in reason


def test_per_finding_verification_detects_an_ignored_edit_and_collateral_damage() -> None:
    edit = _edit()
    candidate, _ = apply_edits(PARENT, [edit])
    # a candidate that moved unrelated text fails verification
    damaged = {**candidate, "clauses": [dict(c) for c in candidate["clauses"]]}
    damaged["clauses"][2]["body"] = "Changed unrelated clause."
    result = verify_edit(PARENT, damaged, edit)
    assert not result.verified and "unrelated clause 9.1" in result.reason
    # a candidate that ignored the edit fails verification
    ignored = verify_edit(PARENT, PARENT, edit)
    assert not ignored.verified and "replacement is absent" in ignored.reason


def test_a_structured_edit_without_supporting_evidence_is_rejected() -> None:
    from sowsprint.review.repair import parse_repair_edits

    with pytest.raises(RepairError) as error:
        parse_repair_edits([{
            "finding_id": "F-1", "target_clause_id": "3.1", "original_text": "four milestones",
            "required_correction": "keep four", "proposed_replacement": "four milestones",
            "supporting_evidence": "   ",
        }])
    assert "supporting_evidence" in str(error.value)


def test_multiple_edits_are_verified_without_treating_each_other_as_collateral() -> None:
    first = _edit(target_clause_id="3.1")
    second = _edit(finding_id="F-2", target_clause_id="9.1", original_text="Personal data is not processed.",
                   required_correction="Only aggregated data is processed.",
                   proposed_replacement="Only aggregated operational data is processed.",
                   supporting_evidence="Brief: aggregated reporting only.")
    candidate, verifications = apply_edits(PARENT, [first, second])
    assert [v.verified for v in verifications] == [True, True]
    assert "refresh proof inside M4" in candidate["clauses"][0]["body"]
    assert "Only aggregated operational data" in candidate["clauses"][2]["body"]
    assert candidate["clauses"][1] == PARENT["clauses"][1]


def test_a_replacement_that_retains_the_original_wording_is_still_verified() -> None:
    """A correction often adds wording around the existing text; the target change and replacement matter."""
    edit = _edit(proposed_replacement="four milestones M1 to M4 with the refresh proof inside M4")
    candidate, verifications = apply_edits(PARENT, [edit])
    assert verifications[0].verified
    assert candidate["clauses"][0]["body"] == "Delivery is in four milestones M1 to M4 with the refresh proof inside M4."
    assert candidate["clauses"][1:] == PARENT["clauses"][1:]


def test_one_invalid_edit_does_not_discard_a_valid_edit_on_another_clause() -> None:
    from sowsprint.review.repair import apply_proposal

    good = _edit()
    bad = _edit(finding_id="F-2", target_clause_id="9.1", original_text="text that is not there",
                proposed_replacement="something", required_correction="fix", supporting_evidence="brief")
    result = apply_proposal(PARENT, [good, bad])
    assert [e.finding_id for e in result.applied] == ["F-1"]
    assert [r.edit.finding_id for r in result.rejected] == ["F-2"]
    assert "not present" in result.rejected[0].reason
    assert "refresh proof inside M4" in result.candidate["clauses"][0]["body"]
    assert result.candidate["clauses"][2] == PARENT["clauses"][2]


def test_edits_to_the_same_clause_are_one_atomic_group() -> None:
    from sowsprint.review.repair import apply_proposal

    first = _edit(original_text="four milestones M1 to M4",
                  proposed_replacement="exactly four milestones (M1 to M4)")
    second = _edit(finding_id="F-2", original_text="this text is absent from the clause",
                   proposed_replacement="x", required_correction="fix", supporting_evidence="brief")
    result = apply_proposal(PARENT, [first, second])
    assert result.applied == ()
    assert len(result.rejected) == 2
    assert result.candidate == PARENT, "an invalid edit in the group must not leave a partial clause edit"


def test_independent_valid_groups_are_both_applied() -> None:
    from sowsprint.review.repair import apply_proposal

    first = _edit()
    second = _edit(finding_id="F-2", target_clause_id="9.1", original_text="Personal data is not processed.",
                   required_correction="Only aggregated data.", proposed_replacement="Only aggregated data is processed.",
                   supporting_evidence="brief")
    result = apply_proposal(PARENT, [first, second])
    assert len(result.applied) == 2 and not result.rejected
    assert "refresh proof inside M4" in result.candidate["clauses"][0]["body"]
    assert "Only aggregated data" in result.candidate["clauses"][2]["body"]


def test_a_malformed_edit_does_not_discard_valid_edits_from_the_same_proposal() -> None:
    from dataclasses import asdict

    from sowsprint.review.repair import parse_proposal_edits

    valid = asdict(_edit())
    malformed = asdict(_edit(finding_id="F-2", target_clause_id="9.1"))
    malformed["proposed_replacement"] = ""
    malformed["supporting_evidence"] = ""
    edits, rejected = parse_proposal_edits([valid, malformed])
    assert [e.finding_id for e in edits] == ["F-1"]
    assert len(rejected) == 1 and rejected[0].edit.finding_id == "F-2"
    assert rejected[0].edit.target_clause_id == "9.1"
    assert "proposed_replacement" in rejected[0].reason and "supporting_evidence" in rejected[0].reason
    # the valid edit still applies cleanly to its clause
    candidate, verifications = apply_edits(PARENT, edits)
    assert verifications[0].verified and "refresh proof inside M4" in candidate["clauses"][0]["body"]
