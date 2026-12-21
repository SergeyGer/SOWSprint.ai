"""Actual models and providers per node must be recorded for the comparative experiment (P2)."""

from __future__ import annotations

from sowsprint.models import TokenUsage
from sowsprint.telemetry.tracker import CostLedger


def test_the_cost_report_names_the_actual_model_and_provider_for_each_node() -> None:
    ledger = CostLedger("pytest-models", budget_usd=10.0)
    ledger.record(TokenUsage(model="claude-haiku-5-5", provider="anthropic", node="legal", prompt_tokens=100,
                             completion_tokens=50, cost_usd=0.01, success=True))
    ledger.record(TokenUsage(model="gpt-6.1-terra", provider="openai", node="critic", prompt_tokens=100,
                             completion_tokens=50, cost_usd=0.02, success=True))
    report = ledger.report()
    assert report.models_by_node == {"legal": {"claude-haiku-5-5": 1}, "critic": {"gpt-6.1-terra": 1}}
    assert report.providers_by_node == {"legal": {"anthropic": 1}, "critic": {"openai": 1}}
    assert report.by_node["legal"]["cost_usd"] == 0.01
