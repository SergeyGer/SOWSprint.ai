"""Pre-call worst-case budget guard for every paid LLM call (Phase 5.4)."""

from __future__ import annotations

import pytest

from sowsprint.llm.base import BudgetExceededError, Message
from sowsprint.llm.offline import OfflineLLMClient
from sowsprint.telemetry import tracker


def test_precall_worst_case_blocks_before_the_provider_call() -> None:
    session_id = "test-precall-budget"
    tracker.drop_ledger(session_id)
    ledger = tracker.get_ledger(session_id)
    ledger.budget_usd = 0.0001  # nothing can fit, even before any spend
    client = OfflineLLMClient(session_id)
    calls: list[int] = []
    client._invoke = lambda *args, **kwargs: calls.append(1)  # type: ignore[method-assign]
    with pytest.raises(BudgetExceededError):
        client.complete([Message(role="user", content="x" * 4000)])
    assert calls == [], "the guard must stop the call before the provider invocation"
    tracker.drop_ledger(session_id)


def test_a_large_enough_budget_still_allows_the_call() -> None:
    session_id = "test-precall-budget-ok"
    tracker.drop_ledger(session_id)
    ledger = tracker.get_ledger(session_id)
    ledger.budget_usd = 100.0
    client = OfflineLLMClient(session_id)
    calls: list[int] = []
    client._invoke = lambda *args, **kwargs: calls.append(1) or ("ok", {"prompt_tokens": 1, "completion_tokens": 1})  # type: ignore[method-assign]
    client.complete([Message(role="user", content="hello")])
    assert calls == [1]
    tracker.drop_ledger(session_id)


def test_truncation_escalation_is_costed_before_the_retry_and_blocks_when_it_does_not_fit() -> None:
    from sowsprint.models import SOWClause

    session_id = "test-precall-truncation"
    tracker.drop_ledger(session_id)
    ledger = tracker.get_ledger(session_id)
    # First attempt (100 output tokens) fits; the escalated 200-token retry does not.
    ledger.budget_usd = 0.03
    client = OfflineLLMClient(session_id)
    client.settings = client.settings.model_copy(update={"max_tokens": 2000, "max_retries": 3})
    calls: list[int] = []

    def fake_invoke(*args, **kwargs):
        calls.append(kwargs.get("max_tokens"))
        return "not json", {"finish_reason": "max_tokens", "prompt_tokens": 10, "completion_tokens": 10}

    client._invoke = fake_invoke  # type: ignore[method-assign]
    with pytest.raises(BudgetExceededError):
        client.complete([Message(role="user", content="x" * 4000)], schema=SOWClause)
    assert calls == [2000], "the 4000-token escalated retry must be blocked before the provider call"
    tracker.drop_ledger(session_id)
