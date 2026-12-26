"""Authoritative change plan and payment-trigger authorisation (Phase 5.6A)."""

from __future__ import annotations

import copy
import pathlib

import pytest

from sowsprint.review.change_plan import (
    build_change_plan,
    build_change_plan_for_run,
    render_change_instruction,
    validate_targeted_changes,
)
from sowsprint.review.clarification_workflow import ClarificationRequest

ROOT = pathlib.Path(__file__).resolve().parent.parent
RUN_ID = "run-0627ffc6a2ac"
pytestmark = pytest.mark.skipif(
    not (ROOT / "data" / "runs.db").exists() or not (ROOT / "data" / "clarifications.db").exists(),
    reason="the saved run-0627ffc6a2ac store is not present in this checkout",
)
EXPECTED_ANSWERS = {
    "clar-2f49050f177f1b51",
    "clar-323b50ff0748e6ea",
    "clar-9bbfd39d702b5748",
    "clar-cfe3a5c23ef78b56",
    "clar-afed73dfe80e95a5",
    "clar-ad69c1e5bea8c09c",
    "clar-80d62c766a0c9674",
    "clar-cc97f81c4a5bbb0d",
    "clar-0ebadc4b9000ef47",
}


def _real_inputs(read_only_run_store, read_only_clarification_store):
    store = read_only_clarification_store(ROOT / "data" / "clarifications.db")
    try:
        requests = store.list_requests(RUN_ID)
    finally:
        store.close()
    run_store = read_only_run_store(ROOT / "data" / "runs.db")
    row = run_store.get_revision(RUN_ID, 1)
    assert row is not None
    return requests, row.document, row.audit_report["findings"]


def _real_plan(read_only_run_store, read_only_clarification_store):
    requests, document, findings = _real_inputs(
        read_only_run_store, read_only_clarification_store
    )
    return build_change_plan(
        run_id=RUN_ID,
        working_revision=1,
        requests=requests,
        findings=findings,
        parent_document=document,
    ), document


def _request(location: str, answer: str = "Payment triggers must reflect acceptance; keep all amounts unchanged."):
    return ClarificationRequest(
        request_id="clar-test",
        run_id="run-test",
        finding_key=f"{location} :: x",
        category="missing_commercial_or_organisational_data",
        location=location,
        question="q",
        why="w",
        status="answered",
        answer=answer,
        source_revision=1,
    )


def test_plan_links_all_nine_answered_requests_and_never_authorises_1_15_22(
    read_only_run_store, read_only_clarification_store
) -> None:
    plan, _document = _real_plan(read_only_run_store, read_only_clarification_store)
    assert len(plan["answers"]) == 9
    assert set(plan["answered_request_ids"]) == EXPECTED_ANSWERS
    assert all(record["status"] == "answered" and record["answer"].strip() for record in plan["answers"])
    assert {change["change_id"] for change in plan["clarification_changes"]} == EXPECTED_ANSWERS
    assert plan["allowed_clauses"] == ["2", "3", "4", "6", "13", "14", "19", "20", "23"]
    assert not set(plan["allowed_clauses"]) & {"1", "15", "22"}
    assert set(plan["forbidden_clauses"]) >= {"1", "15", "22"}
    assert "payment_schedule[*].trigger" in plan["allowed_fields"]
    assert "acceptance_process" in plan["allowed_fields"]
    assert "intellectual_property" in plan["allowed_fields"]
    assert "termination" in plan["allowed_fields"]
    assert plan["intellectual_property_allowed"] is True
    assert plan["termination_allowed"] is True
    assert plan["allowed_payment_trigger_clauses"] == ["3", "4", "6"]
    assert plan["allowed_payment_trigger_indices"] == [0, 1, 2, 3, 4, 5]
    # Finding 4 is at clause 15 (no answer); finding 3 is at clause 10 / Schedule 3.
    assert set(plan["excluded_finding_ids"]) == {"F-3", "F-4"}
    assert set(plan["authorised_finding_ids"]) == {"F-1", "F-2", "F-5", "F-6", "F-7", "F-8"}
    partial = next(change for change in plan["finding_changes"] if change["finding_id"] == "F-7")
    assert partial["allowed_clauses"] == ["14"]
    assert partial["unauthorised_location_clauses"] == ["15"]
    instruction = render_change_instruction(plan)
    assert "F-4" in instruction and "15" in instruction
    assert "Do not change clauses 1, 15 or 22" in instruction
    assert "RepairProposal" in instruction


def test_plan_can_be_loaded_from_the_run_store_without_a_model_call(
    read_only_run_store, read_only_clarification_store
) -> None:
    clarification_store = read_only_clarification_store(
        ROOT / "data" / "clarifications.db"
    )
    run_store = read_only_run_store(ROOT / "data" / "runs.db")
    try:
        plan = build_change_plan_for_run(
            RUN_ID,
            working_revision=1,
            clarification_store=clarification_store,
            run_store=run_store,
        )
    finally:
        clarification_store.close()
    assert plan["run_id"] == RUN_ID
    assert set(plan["answered_request_ids"]) == EXPECTED_ANSWERS
    assert plan["plan_id"].startswith("plan-")


def test_allowed_payment_trigger_change_passes(
    read_only_run_store, read_only_clarification_store
) -> None:
    plan, document = _real_plan(read_only_run_store, read_only_clarification_store)
    candidate = copy.deepcopy(document)
    for index, item in enumerate(candidate["payment_schedule"]):
        item["trigger"] = f"{item['trigger']} (aligned with the customer answer, index {index})"
    result = validate_targeted_changes(document, candidate, plan)
    assert result["ok"] is True, result["reasons"]
    assert result["payment_trigger_changes"] == [0, 1, 2, 3, 4, 5]
    assert not result["changed_clauses"]


def test_payment_amount_percentage_name_order_count_currency_and_total_changes_fail(
    read_only_run_store, read_only_clarification_store
) -> None:
    plan, document = _real_plan(read_only_run_store, read_only_clarification_store)
    mutations = {
        "amount": lambda doc: doc["payment_schedule"][0].__setitem__("amount_usd", 1.0),
        "percentage": lambda doc: doc["payment_schedule"][0].__setitem__("percentage", 99.0),
        "name": lambda doc: doc["payment_schedule"][0].__setitem__("name", "Renamed milestone"),
        "order": lambda doc: doc["payment_schedule"].insert(0, doc["payment_schedule"].pop(1)),
        "count": lambda doc: doc["payment_schedule"].pop(),
        "currency": lambda doc: doc.__setitem__("currency", "USD"),
        "total": lambda doc: doc.__setitem__("total_value_usd", 1.0),
    }
    for label, mutate in mutations.items():
        candidate = copy.deepcopy(document)
        mutate(candidate)
        result = validate_targeted_changes(document, candidate, plan)
        assert result["ok"] is False, f"{label} change was accepted"
        assert result["unauthorised_changes"], label


def test_trigger_of_an_unrelated_payment_is_rejected() -> None:
    parent = {
        "clauses": [
            {"number": "6", "heading": "Acceptance", "body": "Acceptance is per milestone.", "locked": False},
        ],
        "payment_schedule": [
            {"name": "M1", "trigger": "Acceptance of M1 under Clause 6.", "percentage": 50.0, "amount_usd": 1000.0},
            {"name": "Support", "trigger": "Annual support retainer due on the anniversary.", "percentage": 50.0,
             "amount_usd": 1000.0},
        ],
        "total_value_usd": 2000.0,
        "currency": "EUR",
    }
    plan = build_change_plan(
        run_id="run-test",
        working_revision=1,
        requests=[_request("6")],
        findings=[],
        parent_document=parent,
    )
    assert plan["allowed_payment_trigger_indices"] == [0]
    allowed = copy.deepcopy(parent)
    allowed["payment_schedule"][0]["trigger"] = "Acceptance of M1 under Clause 6 after all deliverables."
    assert validate_targeted_changes(parent, allowed, plan)["ok"] is True
    unrelated = copy.deepcopy(parent)
    unrelated["payment_schedule"][1]["trigger"] = "Support retainer due when invoiced."
    result = validate_targeted_changes(parent, unrelated, plan)
    assert result["ok"] is False
    assert result["payment_trigger_changes_unauthorised"] == [1]
    assert any("payment trigger 1" in reason for reason in result["reasons"])


def test_forbidden_commercial_clauses_fail_but_a_non_commercial_clause_change_is_allowed(
    read_only_run_store, read_only_clarification_store
) -> None:
    plan, document = _real_plan(read_only_run_store, read_only_clarification_store)
    for number in ("1", "15", "22"):
        candidate = copy.deepcopy(document)
        clause = next(item for item in candidate["clauses"] if item["number"] == number)
        clause["body"] = clause["body"] + " Unauthorised change."
        result = validate_targeted_changes(document, candidate, plan)
        assert result["ok"] is False, number
        assert any(number in reason for reason in result["reasons"])
    candidate = copy.deepcopy(document)
    clause = next(item for item in candidate["clauses"] if item["number"] == "10")
    clause["body"] = clause["body"] + " Non-commercial clarification."
    result = validate_targeted_changes(document, candidate, plan)
    assert result["ok"] is True, result["reasons"]
    assert result["changed_non_commercial_clauses"] == ["10"]

    # Schedule 2 (Role and Access Matrix) is covered by the answer; the payment/milestone schedule is not.
    schedule2 = copy.deepcopy(document)
    covered = next(item for item in schedule2["schedules"] if item.get("schedule") == "2")
    covered["title"] = covered["title"] + " (aligned with the customer answer)"
    assert validate_targeted_changes(document, schedule2, plan)["ok"] is True
    payment_schedule = copy.deepcopy(document)
    payment = next(item for item in payment_schedule["schedules"] if item.get("schedule") == "1")
    payment["total_eur"] = 1
    result = validate_targeted_changes(document, payment_schedule, plan)
    assert result["ok"] is False
    assert any("schedule 1" in reason for reason in result["reasons"])
