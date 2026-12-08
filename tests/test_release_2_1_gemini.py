"""Google Gemini, and the engine line that says which engine actually ran.

Two things were learned the hard way while preparing the release demo, and both are tests now.

**A provider that returns 401 degrades silently.** Every node retried four times, fell back to the
deterministic engine and completed; the documents looked the same and the audit still returned a
verdict. Nothing on the result said a model had never been consulted, so two briefs "failing the
audit" were in fact the offline checker.

**Changing the provider leaves the model names behind.** `llm_provider` moved to OpenAI while
`reasoning_model` still read `claude-haiku-5-5`, and the API answered 404 for a model that does
not exist there. Gemini now carries `model_family_markers` so the same mistake substitutes a
Gemini default instead of producing an opaque 404.
"""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

import pytest

warnings.filterwarnings("ignore")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from sowsprint.config import LLMProvider, Settings  # noqa: E402
from sowsprint.llm.gemini_client import GeminiClient, _clean_schema  # noqa: E402
from sowsprint.models import CostReport  # noqa: E402
from sowsprint.telemetry import record_call, tracker  # noqa: E402


def _settings(**overrides) -> Settings:
    base = {"_env_file": None, "gemini_api_key": "test-key"}
    base.update(overrides)
    return Settings(**base)


class TestTheProviderIsSelectable:
    def test_gemini_resolves_when_it_is_the_only_credential(self) -> None:
        settings = _settings()
        assert settings.has_gemini
        # Anthropic and OpenAI are absent from this Settings instance, so auto lands on Gemini.
        assert settings.resolved_llm_provider is LLMProvider.GEMINI

    def test_it_can_be_selected_explicitly(self) -> None:
        settings = _settings(llm_provider="gemini")
        assert settings.resolved_llm_provider is LLMProvider.GEMINI

    def test_a_deployment_without_its_key_does_not_choose_it(self) -> None:
        settings = Settings(_env_file=None)
        assert settings.resolved_llm_provider is not LLMProvider.GEMINI


class TestTheClientTranslatesTheWireFormat:
    """Gemini is the one provider here that is not OpenAI-compatible."""

    def test_roles_and_turns_are_converted(self) -> None:
        from sowsprint.llm.base import Message

        messages = [
            Message(role="system", content="You are a lawyer."),
            Message(role="user", content="Draft a clause."),
            Message(role="assistant", content="Here it is."),
        ]
        contents = GeminiClient._to_contents(messages)

        # Gemini has no `system` role: it becomes a user turn rather than being dropped.
        assert contents[0]["role"] == "user"
        assert contents[1]["role"] == "model"
        assert contents[1]["parts"][0]["text"] == "Here it is."

    def test_consecutive_turns_of_the_same_role_are_merged(self) -> None:
        """Gemini rejects two user turns in a row; the parts are combined instead."""
        from sowsprint.llm.base import Message

        contents = GeminiClient._to_contents(
            [Message(role="user", content="one"), Message(role="user", content="two")]
        )
        assert len(contents) == 1
        assert len(contents[0]["parts"]) == 2

    def test_the_schema_is_stripped_of_what_gemini_rejects(self) -> None:
        """Pydantic emits `$defs` and `$ref`; Gemini accepts neither."""
        pydantic_style = {
            "title": "Plan",
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "milestones": {
                    "type": "array",
                    "items": {"$ref": "#/$defs/Milestone"},
                }
            },
            "$defs": {
                "Milestone": {
                    "title": "Milestone",
                    "type": "object",
                    "properties": {"name": {"type": "string"}},
                }
            },
        }

        cleaned = _clean_schema(pydantic_style)

        assert "title" not in cleaned
        assert "$defs" not in cleaned
        assert "additionalProperties" not in cleaned
        # The reference is inlined, not left dangling.
        assert cleaned["properties"]["milestones"]["items"]["type"] == "object"
        assert "name" in cleaned["properties"]["milestones"]["items"]["properties"]


class TestTheModelNameFollowsTheProvider:
    def test_a_foreign_model_id_falls_back_to_a_gemini_default(self) -> None:
        """Switching provider alone leaves the model names behind; that produced a 404."""
        client = GeminiClient("s", _settings())
        resolved = client.default_model("reasoning")

        assert "gemini" in resolved
        assert "claude" not in resolved

    def test_a_gemini_model_id_is_kept(self) -> None:
        client = GeminiClient("s", _settings(reasoning_model="gemini-2.5-flash"))
        assert client.default_model("reasoning") == "gemini-2.5-flash"


class TestTheEngineLine:
    """The card has to say which engine ran, because it is invisible otherwise."""

    @staticmethod
    def _engine_line(report: CostReport) -> str:
        # Mirrors app._engine_line without importing chainlit.
        providers = dict(getattr(report, "by_provider", {}) or {})
        if not providers:
            return "no model calls recorded"
        live = {n: c for n, c in providers.items() if n not in ("offline", "mock", "unknown")}
        offline = providers.get("offline", 0) + providers.get("mock", 0)
        if not live:
            return "offline"
        if offline:
            return "mixed"
        return "live"

    def test_the_ledger_counts_calls_per_provider(self) -> None:
        tracker.drop_ledger("engine-test")
        record_call(
            session_id="engine-test", model="gpt-4.1", provider="openai", node="legal",
            prompt_tokens=10, completion_tokens=5,
        )
        record_call(
            session_id="engine-test", model="offline", provider="offline", node="critic",
            prompt_tokens=5, completion_tokens=2, cost_override_usd=0.0,
        )

        report = tracker.get_ledger("engine-test").report()

        assert report.by_provider == {"openai": 1, "offline": 1}
        assert self._engine_line(report) == "mixed"

    def test_a_fully_offline_run_reads_as_offline(self) -> None:
        report = CostReport(session_id="x", by_provider={"offline": 14})
        assert self._engine_line(report) == "offline"

    def test_a_fully_live_run_reads_as_live(self) -> None:
        report = CostReport(session_id="x", by_provider={"anthropic": 12})
        assert self._engine_line(report) == "live"

    def test_two_live_providers_still_read_as_live(self) -> None:
        report = CostReport(session_id="x", by_provider={"anthropic": 9, "gemini": 3})
        assert self._engine_line(report) == "live"

    def test_no_calls_is_its_own_answer(self) -> None:
        """Not "live" and not "offline" — nothing ran."""
        assert self._engine_line(CostReport(session_id="x")) == "no model calls recorded"


@pytest.mark.parametrize("tier", ["reasoning", "critic", "fast"])
def test_every_tier_has_a_gemini_default(tier: str) -> None:
    """A tier without a default would send an empty model name to the API."""
    assert GeminiClient.provider_defaults.get(tier)


class TestTheDefaultBrief:
    """The brief offered on the start screen has to be one that passes.

    Offering an example that fails its own audit is worse than offering none: the first run a
    stranger makes would demonstrate the product refusing to publish.
    """

    def test_the_shipped_brief_exists_and_is_substantial(self) -> None:
        from sowsprint.config import Settings

        brief = Settings(_env_file=None).default_brief
        assert brief, "the demo brief file is missing"
        assert len(brief.split()) > 80, "too short to produce a plan worth showing"

    def test_it_names_the_obligations_the_eu_template_requires(self) -> None:
        """The measured pass depended on these; a rewrite that drops one changes the result."""
        from sowsprint.config import Settings

        brief = Settings(_env_file=None).default_brief.lower()
        for term in ("gdpr", "article 28", "retention", "audit logging", "service level"):
            assert term in brief, f"{term!r} missing from the default brief"

    def test_a_missing_file_reads_as_empty_rather_than_raising(self, tmp_path) -> None:
        from sowsprint.config import Settings

        settings = Settings(_env_file=None, default_brief_file=str(tmp_path / "absent.md"))
        assert settings.default_brief == ""


class TestTheHTTPTimeoutFollowsTheSDK:
    """`openai` 2.54 began preferring `httpx2` when it is installed.

    `langsmith` depends on `httpx2`, so the two arrive together. A client built on `httpx2`
    refuses an `httpx.Timeout` — "expected a number, `None`, a tuple or `httpx2.Timeout`" — and
    the constructor raises. Every caller here catches a construction failure and falls back to
    the offline engine, so the visible symptom was not an exception: it was a run that quietly
    stopped using the model it was configured for, and a test asserting `provider == "openai"`
    failing with `'offline'`.
    """

    def test_the_timeout_matches_the_class_the_client_accepts(self) -> None:
        """The only class an SDK client accepts is its own.

        `httpx.Timeout` handed to an `httpx2` client raises before any request is made, and
        every caller here turns that into an offline fallback — so the symptom is not an
        exception but a run that stopped using its configured model.
        """
        from sowsprint.config import Settings
        from sowsprint.llm.openai_client import OpenAIClient

        settings = Settings(_env_file=None, openai_api_key="x", openai_base_url="https://e.test/v1")
        client = OpenAIClient("pytest-timeout-session", settings)
        assert client._client.timeout.connect == settings.connect_timeout_s
        assert client._client.timeout.read == settings.request_timeout_s

    def test_it_follows_the_client_into_httpx2(self) -> None:
        """Newer `openai` releases build on `httpx2`; the class must follow, not be assumed."""
        pytest.importorskip("httpx2")
        import httpx2

        from sowsprint.config import Settings
        from sowsprint.llm.openai_client import _llm_timeout

        timeout = _llm_timeout(Settings(_env_file=None), like=httpx2.Timeout(1))
        assert isinstance(timeout, httpx2.Timeout)
        assert timeout.connect != timeout.read

    def test_a_library_without_a_connect_argument_still_works(self) -> None:
        """If a future Timeout drops `connect=`, one budget is better than a crash."""
        from sowsprint.config import Settings
        from sowsprint.llm.openai_client import _llm_timeout

        class OnlyTotal:
            def __init__(self, value: float | None = None) -> None:
                self.value = value

        timeout = _llm_timeout(Settings(_env_file=None), like=OnlyTotal())
        assert isinstance(timeout, OnlyTotal)

    def test_a_client_can_be_constructed_with_a_base_url(self) -> None:
        """The constructor is what raised; asserting on it catches the regression directly."""
        from sowsprint.config import Settings
        from sowsprint.llm.openai_client import OpenAIClient

        settings = Settings(
            _env_file=None, openai_api_key="x", openai_base_url="https://example.test/v1"
        )
        client = OpenAIClient("pytest-timeout-session", settings)
        assert client.provider == "openai"
