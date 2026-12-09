"""The declared data boundary is checked against what the process would actually do.

Every adapter here is a network client, and which ones are reachable is decided by environment
variables — a key present, a base URL set. That makes the real boundary whatever the environment
happened to contain, which is the sort of thing that looks fine until a client asks for it in
writing.

These tests fix the four decisions and, just as importantly, the two non-decisions: `cloud` must
stay permissive, and `auto` must be resolved before it is judged.
"""

from __future__ import annotations

import pytest

from sowsprint.config import Settings
from sowsprint.isolation import (
    Channel,
    DeploymentProfile,
    IsolationError,
    assess,
    egress_channels,
    enforce,
)


def _settings(**kwargs) -> Settings:
    return Settings(_env_file=None, **kwargs)


class TestCloudStaysPermissive:
    def test_the_default_profile_allows_everything(self) -> None:
        """The historical behaviour. Changing it silently would break every deployment."""
        decision = assess(_settings(openai_api_key="sk-x", anthropic_api_key="sk-a"))
        assert decision.profile is DeploymentProfile.CLOUD
        assert decision.safe


class TestIsolated:
    def test_a_cloud_key_is_refused(self) -> None:
        decision = assess(_settings(deployment_profile="isolated", openai_api_key="sk-x"))
        assert not decision.safe
        names = {c.name for c in decision.channels}
        assert "llm_provider" in names

    def test_a_fully_local_configuration_is_allowed(self) -> None:
        decision = assess(
            _settings(
                deployment_profile="isolated",
                llm_provider="mock",
                critic_provider="mock",
                embedding_provider="hash",
                whisper_provider="offline",
            )
        )
        assert decision.safe, decision.channels

    def test_auto_is_resolved_before_it_is_judged(self) -> None:
        """`auto` is a decision, not a provider. A guarantee about the string proves nothing."""
        settings = _settings(deployment_profile="isolated", openai_api_key="sk-x")
        assert settings.llm_provider.value == "auto"
        assert not assess(settings).safe

    def test_embeddings_are_a_channel_too(self) -> None:
        """Every indexed passage leaves if the embedder is remote — the loudest leak in a RAG app."""
        channels = egress_channels(_settings(embedding_provider="openai"))
        assert any(c.name == "embedding_provider" for c in channels)

    def test_a_remote_reranker_is_a_channel(self) -> None:
        channels = egress_channels(_settings(rerank_provider="cohere"))
        assert any(c.name == "rerank_provider" for c in channels)

    def test_a_remote_vector_store_is_a_channel(self) -> None:
        channels = egress_channels(
            _settings(vector_backend="qdrant", qdrant_url="https://vectors.example.com:6333")
        )
        assert any(c.name == "qdrant_url" for c in channels)

    def test_a_local_vector_store_is_not(self) -> None:
        channels = egress_channels(
            _settings(vector_backend="qdrant", qdrant_url="http://sowsprint-qdrant:6333")
        )
        assert not any(c.name == "qdrant_url" for c in channels)

    def test_fallback_is_a_channel_even_with_local_providers(self) -> None:
        decision = assess(
            _settings(
                deployment_profile="isolated",
                llm_provider="mock",
                critic_provider="mock",
                embedding_provider="hash",
                whisper_provider="offline",
                enable_cloud_fallback=True,
            )
        )
        assert not decision.safe

    def test_tracing_is_a_channel(self) -> None:
        decision = assess(
            _settings(
                deployment_profile="isolated",
                llm_provider="mock",
                critic_provider="mock",
                embedding_provider="hash",
                whisper_provider="offline",
                tracing_enabled=True,
            )
        )
        assert any(c.name == "tracing_enabled" for c in decision.channels)


class TestHybrid:
    def test_cloud_models_are_the_point_of_it(self) -> None:
        assert assess(_settings(deployment_profile="hybrid", openai_api_key="sk-x")).safe

    def test_undeclared_fallback_is_refused(self) -> None:
        decision = assess(
            _settings(deployment_profile="hybrid", openai_api_key="sk-x", enable_cloud_fallback=True)
        )
        assert not decision.safe

    def test_tracing_is_refused(self) -> None:
        decision = assess(
            _settings(deployment_profile="hybrid", openai_api_key="sk-x", tracing_enabled=True)
        )
        assert any(c.name == "tracing_enabled" for c in decision.channels)


class TestTheRefusal:
    def test_it_raises_with_every_channel_listed(self) -> None:
        settings = _settings(
            deployment_profile="isolated", openai_api_key="sk-x", anthropic_api_key="sk-a"
        )
        with pytest.raises(IsolationError) as raised:
            enforce(settings)
        message = str(raised.value)
        assert "llm_provider" in message
        assert "isolated" in message

    def test_it_names_the_profiles_as_the_way_out(self) -> None:
        with pytest.raises(IsolationError) as raised:
            enforce(_settings(deployment_profile="isolated", openai_api_key="sk-x"))
        assert "SOWSPRINT_DEPLOYMENT_PROFILE" in str(raised.value)

    def test_a_channel_explains_itself(self) -> None:
        channel = Channel("x", "y", "because")
        assert channel.why == "because"
