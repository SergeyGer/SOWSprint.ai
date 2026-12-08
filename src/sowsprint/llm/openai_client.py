"""OpenAI and OpenAI-compatible chat adapter.

Because Groq, Ollama, vLLM, LiteLLM and Azure OpenAI all expose the same
``/chat/completions`` contract, this single adapter covers cloud reasoning *and*
self-hosted inference; only ``base_url`` and the model id change.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, ClassVar

import httpx
from openai import OpenAI

from ..config import Settings, openai_client_kwargs
from .base import BaseLLMClient, Message


def _http_module() -> Any:
    """The HTTP library the OpenAI SDK will actually build its client on.

    `openai` 2.54 gained an `httpx2` path: when `httpx2` is already imported, the SDK
    constructs an `httpx2` client, which validates its `timeout` argument and rejects an
    `httpx.Timeout` — *"Invalid timeout: expected a number, `None`, a tuple or
    `httpx2.Timeout`"*. `langsmith` depends on `httpx2`, so in CI the package is present
    and sometimes imported first, which made the constructor raise. Every caller here
    catches a construction failure and silently falls back to the offline engine, so the
    symptom was not an exception at all: it was a run that stopped using the model it was
    configured for.

    The SDK decides with `_loaded_httpx2()` — the module in `sys.modules` — so this asks
    the same question rather than guessing from what is installed.
    """
    try:
        from openai._httpx2 import _loaded_httpx2
    except ImportError:  # older SDK: the httpx2 path does not exist
        return httpx

    return _loaded_httpx2() or httpx


def _llm_timeout(settings: Settings) -> Any:
    """Split connect and read budgets for an LLM HTTP client.

    A single shared timeout means an unreachable endpoint consumes the full read
    budget on every attempt — minutes of a user's chat hanging — before the
    fallback provider is allowed to engage.
    """
    return _http_module().Timeout(
        settings.request_timeout_s, connect=settings.connect_timeout_s
    )


#: Models that reject ``temperature`` and require ``max_completion_tokens``.
_REASONING_PREFIXES = ("o1", "o3", "o4", "gpt-5")


class OpenAIClient(BaseLLMClient):
    """Chat client for OpenAI and every OpenAI-compatible gateway."""

    #: Deliberately permissive: this adapter also fronts Groq, Ollama, vLLM and
    #: LiteLLM, whose model ids share no common prefix. The guard exists to catch the
    #: one mistake that matters here — an Anthropic id sent to an OpenAI endpoint.
    model_family_markers: ClassVar[tuple[str, ...]] = ()

    provider_defaults: ClassVar[dict[str, str]] = {
        "reasoning": "gpt-4o",
        "critic": "gpt-4o-mini",
        "fast": "gpt-4o-mini",
    }

    def __init__(
        self,
        session_id: str,
        settings: Settings | None = None,
        *,
        provider: str = "openai",
        api_key: str | None = None,
        base_url: str | None = None,
        default_model: str | None = None,
    ) -> None:
        super().__init__(session_id, settings)
        self.provider = provider
        self._default_model = default_model
        self._client = OpenAI(
            api_key=api_key or self.settings.openai_api_key,
            **openai_client_kwargs(self.settings, base_url=base_url),
            # Short connect timeout, generous read timeout. A single shared budget
            # would make an unreachable endpoint hang for minutes before the
            # fallback provider engages.
            timeout=_llm_timeout(self.settings),
            max_retries=0,  # the base class owns retry policy and accounting
        )

    def default_model(self, tier: str = "reasoning") -> str:
        if self._default_model:
            return self._default_model
        return super().default_model(tier)

    def _invoke(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float,
        max_tokens: int,
        node: str,
        schema: type | None,
    ) -> tuple[str, dict[str, Any]]:
        payload: dict[str, Any] = {
            "model": model,
            "messages": [m.to_dict() for m in messages],
        }

        if model.lower().startswith(_REASONING_PREFIXES):
            payload["max_completion_tokens"] = max_tokens
        else:
            payload["max_tokens"] = max_tokens
            payload["temperature"] = temperature

        response = self._client.chat.completions.create(**payload)
        content = response.choices[0].message.content or ""

        usage = getattr(response, "usage", None)
        usage_dict: dict[str, Any] = {}
        if usage is not None:
            usage_dict["prompt_tokens"] = getattr(usage, "prompt_tokens", 0) or 0
            usage_dict["completion_tokens"] = getattr(usage, "completion_tokens", 0) or 0
            details = getattr(usage, "prompt_tokens_details", None)
            if details is not None:
                usage_dict["cached_tokens"] = getattr(details, "cached_tokens", 0) or 0
        usage_dict["finish_reason"] = getattr(response.choices[0], "finish_reason", None)
        return content, usage_dict


class GroqClient(OpenAIClient):
    """Groq LPU inference — used for low-latency Whisper and fast model tiers."""

    GROQ_BASE_URL = "https://api.groq.com/openai/v1"
    provider = "groq"

    provider_defaults: ClassVar[dict[str, str]] = {
        "reasoning": "llama-3.3-70b-versatile",
        "critic": "llama-3.3-70b-versatile",
        "fast": "llama-3.1-8b-instant",
    }

    def __init__(self, session_id: str, settings: Settings | None = None) -> None:
        super().__init__(
            session_id,
            settings,
            provider="groq",
            api_key=(settings or Settings()).groq_api_key,
            base_url=self.GROQ_BASE_URL,
            default_model="llama-3.3-70b-versatile",
        )


class OllamaClient(OpenAIClient):
    """Self-hosted Ollama runtime, used as the on-premise guardrail tier."""

    def __init__(self, session_id: str, settings: Settings | None = None) -> None:
        resolved = settings or Settings()
        super().__init__(
            session_id,
            resolved,
            provider="ollama",
            api_key="ollama",  # the OpenAI SDK requires a non-empty key
            base_url=f"{resolved.ollama_base_url.rstrip('/')}/v1",
            default_model=resolved.reasoning_model,
        )
