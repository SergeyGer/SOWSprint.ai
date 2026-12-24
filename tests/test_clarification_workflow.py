"""Clarification Questions workflow: persist questions, customer answers, requirements addendum (Phase 5.1 P1.1)."""

from __future__ import annotations

from sowsprint.review.clarification_workflow import ClarificationStore, clarification_gate

PAYMENT = {"location": "Clause 5.2", "description": "The payment schedule and commercial fee are missing.", "category": "completeness"}
CONFLICT = {"location": "Clauses 4.2 and 9.3", "description": "The two clauses contradict each other on data retention.", "category": "consistency"}
DOC = {"location": "Clause 9.1", "description": "The confidentiality definition is incomplete and lacks a survival period.", "category": "completeness"}


def _store(tmp_path) -> ClarificationStore:
    return ClarificationStore(tmp_path / "clarifications.db")


def test_open_questions_are_persisted_with_reason_and_clause(tmp_path) -> None:
    store = _store(tmp_path)
    created = store.requests_from_findings("run-a", [PAYMENT, CONFLICT, DOC])
    assert len(created) == 2
    assert all(r.status == "open" and r.answer == "" for r in created)
    assert {r.location for r in created} == {"Clause 5.2", "Clauses 4.2 and 9.3"}
    assert all(r.question and r.why for r in created)
    # no invented commercial values in the question
    assert "EUR" not in created[0].question and "30 days" not in created[0].question
    # persisted across a fresh store instance
    reopened = ClarificationStore(tmp_path / "clarifications.db")
    assert len(reopened.open_requests("run-a")) == 2
    store.close()
    reopened.close()


def test_auto_repair_of_affected_conditions_stops_while_question_is_open(tmp_path) -> None:
    store = _store(tmp_path)
    gate = clarification_gate(store, "run-a", [PAYMENT, DOC])
    assert gate["requires_customer_answer"] is True
    assert len(gate["open"]) == 1
    key = gate["open"][0].finding_key
    assert store.auto_repair_allowed("run-a", key) is False
    assert [f["location"] for f in gate["auto_repair_findings"]] == ["Clause 9.1"]


def test_answer_is_stored_verbatim_and_unblocks_with_requirements_addendum(tmp_path) -> None:
    store = _store(tmp_path)
    request = store.requests_from_findings("run-a", [PAYMENT])[0]
    answer = "Payment is 40% on signature and 60% on final acceptance; fees are EUR 120,000."
    updated = store.answer(request.request_id, answer, answered_by="customer@nordwind.test")
    assert updated.status == "answered" and updated.answer == answer
    assert updated.answered_by == "customer@nordwind.test" and updated.answered_at
    assert store.auto_repair_allowed("run-a", request.finding_key) is True
    addendum = store.requirements_addendum("run-a")
    assert "Customer clarifications" in addendum and answer in addendum and "Clause 5.2" in addendum
    store.close()


def test_empty_answer_is_refused_and_unknown_request_is_an_error(tmp_path) -> None:
    import pytest

    store = _store(tmp_path)
    request = store.requests_from_findings("run-a", [CONFLICT])[0]
    with pytest.raises(ValueError):
        store.answer(request.request_id, "   ")
    with pytest.raises(KeyError):
        store.answer("clar-missing", "something")
    store.close()


def test_workspace_queries_list_all_open_questions_and_answered_runs(tmp_path) -> None:
    store = _store(tmp_path)
    first = store.requests_from_findings("run-ws", [PAYMENT, DOC])
    store.requests_from_findings("run-other", [CONFLICT])
    assert {r.run_id for r in store.all_open()} == {"run-ws", "run-other"}
    store.answer(first[0].request_id, "Payment 40/60; fees set by the customer.", answered_by="Maya")
    assert store.answered_run_ids() == ["run-ws"]
    assert len(store.open_requests("run-ws")) == 0 and store.all_open()[0].run_id == "run-other"
    store.close()


def test_open_questions_stop_repair_and_block_approval_until_answered(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SOWSPRINT_CLARIFICATION_DB", str(tmp_path / "clarifications.db"))
    from sowsprint.review.clarification_workflow import (
        clarification_blocks_approval,
        open_questions_for,
        question_payloads,
    )

    store = ClarificationStore(tmp_path / "clarifications.db")
    created = store.requests_from_findings("run-gate", [PAYMENT, DOC])
    assert clarification_blocks_approval("run-gate") is True
    assert clarification_blocks_approval("run-other") is False
    open_now = open_questions_for("run-gate")
    assert len(open_now) == 1 and open_now[0].location == "Clause 5.2"
    payload = question_payloads(open_now)[0]
    assert payload["question"] and payload["why"] and payload["category"] == "missing_commercial_or_organisational_data"
    store.answer(created[0].request_id, "Payment 40/60 agreed by the customer.", answered_by="Maya")
    assert clarification_blocks_approval("run-gate") is False
    store.close()


def test_a_partial_answer_keeps_the_question_open_for_repair_and_approval(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SOWSPRINT_CLARIFICATION_DB", str(tmp_path / "clarifications.db"))
    from sowsprint.review.clarification_workflow import clarification_blocks_approval

    store = ClarificationStore(tmp_path / "clarifications.db")
    req = store.requests_from_findings("run-partial", [PAYMENT])[0]
    partial = store.answer(req.request_id, "Payment split 40/60; fee amount still to confirm.", complete=False)
    assert partial.status == "partially_answered"
    assert clarification_blocks_approval("run-partial") is True
    assert store.auto_repair_allowed("run-partial", req.finding_key) is False
    assert store.requirements_addendum("run-partial") == "", "an incomplete answer is not an addendum"
    assert len(store.all_open()) == 1
    complete = store.answer(req.request_id, "Payment 40/60; fees EUR 120,000.", complete=True)
    assert complete.status == "answered" and clarification_blocks_approval("run-partial") is False
    assert "EUR 120,000" in store.requirements_addendum("run-partial")
    store.close()


def test_partial_answer_survives_reload_and_keeps_approval_blocked(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SOWSPRINT_CLARIFICATION_DB", str(tmp_path / "clarifications.db"))
    from sowsprint.review.clarification_workflow import clarification_blocks_approval

    first = ClarificationStore(tmp_path / "clarifications.db")
    req = first.requests_from_findings("run-reload", [PAYMENT])[0]
    first.answer(req.request_id, "Payment split 40/60; final fee pending.", complete=False, revision=1)
    first.close()
    reloaded = ClarificationStore(tmp_path / "clarifications.db")
    records = reloaded.list_requests("run-reload")
    assert len(records) == 1 and records[0].status == "partially_answered"
    assert records[0].answer == "Payment split 40/60; final fee pending."
    assert reloaded.auto_repair_allowed("run-reload", records[0].finding_key) is False
    assert clarification_blocks_approval("run-reload") is True
    assert reloaded.requirements_addendum("run-reload") == ""
    reloaded.answer(req.request_id, "Payment 40/60; fees EUR 120,000.", complete=True, revision=1)
    reloaded.close()
    again = ClarificationStore(tmp_path / "clarifications.db")
    assert again.list_requests("run-reload")[0].status == "answered"
    assert clarification_blocks_approval("run-reload") is False
    again.close()
