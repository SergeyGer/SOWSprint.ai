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


def _llm_timeout(settings: Settings, *, like: Any = None) -> Any:
    """Split connect and read budgets for an LLM HTTP client.

    A single shared timeout means an unreachable endpoint consumes the full read budget on
    every attempt — minutes of a user's chat hanging — before the fallback provider is
    allowed to engage.

    ``like`` is an existing timeout object whose *class* the result must match. The OpenAI
    SDK accepts only its own HTTP library's ``Timeout``; passing the wrong one raises
    ``Invalid timeout: expected a number, None, a tuple or httpx2.Timeout`` before any
    request is made. See ``OpenAIClient.__init__``.
    """
    factory = type(like) if like is not None else httpx.Timeout
    try:
        return factory(settings.request_timeout_s, connect=settings.connect_timeout_s)
    except TypeError:
        # A library whose Timeout does not take ``connect=``; fall back to one value.
        return factory(settings.request_timeout_s)


#: Models that reject ``temperature`` and require ``max_completion_tokens``.
#: Models that reject ``max_tokens`` and ``temperature`` and take ``max_completion_tokens``
#: instead. The list has to be extended when a family moves: an omission does not fail loudly, it
#: sends a parameter the model does not accept and the call errors only for that model.
_REASONING_PREFIXES = ("o1", "o3", "o4", "gpt-5", "gpt-6")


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
        # Build without a timeout argument, then replace the client's own. The SDK validates
        # whatever it is given against the HTTP library it selected — `httpx` in one version,
        # `httpx2` in the next — and the two classes are not interchangeable: passing an
        # `httpx.Timeout` to an `httpx2` client raises before any request is made.
        #
        # `type(client.timeout)` is, by construction, the class that client accepts, so this
        # needs no knowledge of which library the installed SDK chose. Asking the SDK instead
        # (`_loaded_httpx2()`) was tried and failed: newer releases depend on `httpx2`
        # unconditionally and no longer expose that helper at all.
        self._client = OpenAI(
            api_key=api_key or self.settings.openai_api_key,
            **openai_client_kwargs(self.settings, base_url=base_url),
            max_retries=0,  # the base class owns retry policy and accounting
        )
        self._client.timeout = _llm_timeout(self.settings, like=self._client.timeout)

    def default_model(self, tier: str = "reasoning", node: str = "") -> str:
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
