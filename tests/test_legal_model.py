"""Separate Legal model setting for comparative experiments (Phase 4 P2 prerequisite)."""

from __future__ import annotations

from sowsprint.config import Settings
from sowsprint.llm.anthropic_client import AnthropicClient


def test_legal_model_overrides_reasoning_only_for_the_legal_node() -> None:
    settings = Settings(reasoning_model="claude-sonnet-5-5", legal_model="claude-opus-5-5", log_json=False)
    client = AnthropicClient("pytest-legal-model", settings)
    assert client.default_model("reasoning", node="legal") == "claude-opus-5-5"
    assert client.default_model("reasoning", node="architect") == "claude-sonnet-5-5"
    assert client.default_model("fast", node="legal") == "claude-opus-5-5"


def test_without_legal_model_the_reasoning_model_is_used() -> None:
    settings = Settings(reasoning_model="claude-sonnet-5-5", log_json=False)
    client = AnthropicClient("pytest-legal-model", settings)
    assert client.default_model("reasoning", node="legal") == "claude-sonnet-5-5"
