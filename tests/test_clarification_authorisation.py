"""Per-answer authorisation for clarification-driven commercial changes (Phase 5.5A.3/4)."""

from __future__ import annotations

import copy

from sowsprint.review.clarification_authorisation import (
    authorise_clarification_changes,
    clause_refs,
)
from sowsprint.review.clarification_workflow import ClarificationRequest

PAYMENT = {"amount_usd": 100000, "name": "M1", "percentage": 30.0, "trigger": "Acceptance of M1"}


def _doc(acceptance="Deemed acceptance under clause 7.3.", clause6="6.1 Business use means acceptance.", clause19="19.1 Confidential Information is undefined."):
    return {
        "clauses": [
            {"number": "6", "heading": "Acceptance", "body": clause6, "locked": False},
            {"number": "19", "heading": "Confidentiality", "body": clause19, "locked": False},
            {"number": "5", "heading": "Fees", "body": "5.1 Fees are EUR 100,000.", "locked": False},
        ],
        "acceptance_process": acceptance,
        "payment_schedule": [PAYMENT],
        "total_value_usd": 100000.0,
    }


def _req(location="6", status="answered", answer="Acceptance per milestone; no payment on business use.", source_revision=1, run_id="run-1"):
    return ClarificationRequest(
        request_id=f"clar-{location}", run_id=run_id, finding_key=f"{location} :: x", category="missing_commercial_or_organisational_data",
        location=location, question="q", why="w", status=status, answer=answer, answered_by="PO",
        created_at="", answered_at="", source_revision=source_revision,
    )


def test_clause_6_answer_authorises_acceptance_and_acceptance_process_changes() -> None:
    parent = _doc()
    candidate = _doc(acceptance="Acceptance is assessed per milestone.", clause6="6.1 Acceptance is per milestone.")
    result = authorise_clarification_changes(parent=parent, candidate=candidate, requests=[_req()], run_id="run-1", working_revision=1)
    assert result["authorised"] is True, result["reasons"]
    assert result["allowed_clauses"] == ["6"]
    assert result["answer_ids"] == ["clar-6"]


def test_marker_text_without_stored_answers_authorises_nothing() -> None:
    parent = _doc()
    candidate = _doc(acceptance="Acceptance is assessed per milestone.", clause6="6.1 Acceptance is per milestone.")
    result = authorise_clarification_changes(parent=parent, candidate=candidate, requests=[], run_id="run-1", working_revision=1)
    assert result["authorised"] is False


def test_unauthorised_commercial_clause_change_is_rejected() -> None:
    parent = _doc()
    candidate = _doc(acceptance="Acceptance is assessed per milestone.", clause6="6.1 Acceptance is per milestone.")
    candidate["clauses"][2]["body"] = "5.1 Fees are EUR 150,000."  # clause 5 is not covered by the Clause 6 answer
    result = authorise_clarification_changes(parent=parent, candidate=candidate, requests=[_req()], run_id="run-1", working_revision=1)
    assert result["authorised"] is False and any("commercial clauses changed without a matching customer answer" in r for r in result["reasons"])


def test_payment_schedule_total_value_and_locked_clauses_never_change() -> None:
    parent = _doc()
    for mutate in (
        lambda d: d["payment_schedule"][0].__setitem__("percentage", 40.0),
        lambda d: d.__setitem__("total_value_usd", 150000.0),
    ):
        candidate = copy.deepcopy(parent)
        mutate(candidate)
        result = authorise_clarification_changes(parent=parent, candidate=candidate, requests=[_req()], run_id="run-1", working_revision=1)
        assert result["authorised"] is False, "price and payment schedule stay protected"
    locked_parent = _doc()
    locked_parent["clauses"][0]["locked"] = True
    locked_candidate = copy.deepcopy(locked_parent)
    locked_candidate["clauses"][0]["body"] = "6.1 changed while locked."
    result = authorise_clarification_changes(parent=locked_parent, candidate=locked_candidate, requests=[_req()], run_id="run-1", working_revision=1)
    assert result["authorised"] is False and any("locked clauses changed" in reason for reason in result["reasons"])


def test_partial_or_foreign_or_future_answers_do_not_authorise() -> None:
    parent = _doc()
    candidate = _doc(acceptance="Acceptance is assessed per milestone.")
    for request in (
        _req(status="partially_answered"),
        _req(run_id="run-other"),
        _req(source_revision=3),
        _req(answer="   "),
    ):
        result = authorise_clarification_changes(parent=parent, candidate=candidate, requests=[request], run_id="run-1", working_revision=1)
        assert result["authorised"] is False


def test_clause_refs_parses_question_locations() -> None:
    assert clause_refs("6") == {"6"}
    assert clause_refs("2, 13, 14; Schedule 2") == {"2", "13", "14"}
    assert clause_refs("Clauses 7.1(i)-7.3") == {"7"}
