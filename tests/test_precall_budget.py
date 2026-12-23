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
