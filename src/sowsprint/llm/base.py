"""Provider-agnostic LLM client contract.

All agent nodes talk to :class:`BaseLLMClient` and never to a vendor SDK. A concrete
client is responsible for exactly one thing — turning messages into text — while the
base class owns everything cross-cutting:

* prompt-cache-aware telemetry and USD costing,
* retry with exponential backoff,
* session budget enforcement,
* structured-output schema injection and validation.

Adding a new vendor therefore means implementing a single ``_invoke`` method.
"""

from __future__ import annotations

import json
import time
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, ClassVar, Literal, TypeVar

from pydantic import BaseModel, ValidationError

from ..config import Settings, get_settings
from ..observability.logging import get_logger
from ..telemetry import tracker
from .parsing import loads_lenient

log = get_logger(__name__)

Role = Literal["system", "user", "assistant"]

#: Provider stop reasons meaning "the output hit the token ceiling".
_TRUNCATION_REASONS = frozenset({"max_tokens", "length", "max_output_tokens"})

#: Hard ceiling for automatic output-budget escalation on truncation.
MAX_OUTPUT_TOKENS = 64_000
ModelT = TypeVar("ModelT", bound=BaseModel)


class LLMError(RuntimeError):
    """Raised when a provider fails after exhausting retries."""


class StructuredOutputError(LLMError):
    """Raised when a response cannot be validated against the requested schema."""


class BudgetExceededError(RuntimeError):
    """Raised before a call that would push the session past its cost ceiling."""

    def __init__(self, spent: float, budget: float) -> None:
        super().__init__(
            f"Session budget exhausted: ${spent:.4f} spent of ${budget:.2f} allowed."
        )
        self.spent = spent
        self.budget = budget


@dataclass(slots=True)
class Message:
    """A single conversation turn."""

    role: Role
    content: str

    def to_dict(self) -> dict[str, str]:
        return {"role": self.role, "content": self.content}


def system(content: str) -> Message:
    return Message("system", content)


def user(content: str) -> Message:
    return Message("user", content)


def assistant(content: str) -> Message:
    return Message("assistant", content)


@dataclass(slots=True)
class LLMResponse:
    """Normalised provider response including usage and cost metadata."""

    text: str
    model: str
    provider: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cached_tokens: int = 0
    latency_ms: float = 0.0
    cost_usd: float = 0.0
    parsed: BaseModel | None = None
    finish_reason: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


def schema_hint(schema: type[BaseModel] | None) -> str:
    """Render a JSON-schema instruction block appended to the system prompt.

    Used for every provider because it is universally supported, unlike vendor-native
    structured-output modes which vary between OpenAI, Anthropic and OSS gateways.
    """
    if schema is None:
        return ""
    jsonschema = schema.model_json_schema()
    return (
        "\n\n## Output contract\n"
        "Reply with a SINGLE JSON object and nothing else — no prose, no markdown\n"
        "fences. It MUST validate against this JSON Schema:\n\n"
        f"```json\n{json.dumps(jsonschema, ensure_ascii=False, indent=2)}\n```\n"
    )


def explain(exc: BaseException) -> str:
    """The exception together with its root cause, when the cause says something new.

    SDKs wrap transport failures, and the wrapper is accurate but useless: every network
    problem, every malformed timeout and every TLS failure arrives as the same
    ``APIConnectionError: Connection error.`` The actual reason sits one or two frames
    down, and without it the only available conclusion is "the network is down" — which
    was wrong, and cost a debugging session, when a mis-typed timeout object was the
    cause.

    Depth-limited and cycle-guarded: exception chains in the wild are neither short nor
    guaranteed acyclic.
    """
    parts = [f"{type(exc).__name__}: {exc}"]
    seen = {id(exc)}
    cause = exc.__cause__ or exc.__context__
    while cause is not None and id(cause) not in seen and len(parts) < 4:
        seen.add(id(cause))
        text = f"{type(cause).__name__}: {cause}"
        if text not in parts:
            parts.append(text)
        cause = cause.__cause__ or cause.__context__
    return "  <-  ".join(parts)


class BaseLLMClient(ABC):
    """Common behaviour shared by every provider adapter, including the offline engine."""

    provider: str = "base"

    def __init__(self, session_id: str, settings: Settings | None = None) -> None:
        self.session_id = session_id
        self.settings = settings or get_settings()

    # ------------------------------------------------------------------ provider
    @abstractmethod
    def _invoke(
        self,
        messages: Sequence[Message],
        *,
        model: str,
        temperature: float,
        max_tokens: int,
        node: str,
        schema: type[BaseModel] | None,
    ) -> tuple[str, dict[str, Any]]:
        """Perform one provider call.

        Returns ``(text, usage)`` where ``usage`` may contain ``prompt_tokens``,
        ``completion_tokens`` and ``cached_tokens``.
        """

    #: Substrings identifying a model as belonging to this provider's family. When the
    #: configured model matches none of them, the request would fail with an opaque
    #: "model not found", so the provider default is substituted with a warning.
    model_family_markers: ClassVar[tuple[str, ...]] = ()

    #: Provider-appropriate default per logical tier, used when nothing is configured
    #: or when the configured model belongs to a different vendor.
    provider_defaults: ClassVar[dict[str, str]] = {}

    def default_model(self, tier: str = "reasoning", node: str = "") -> str:
        """Resolve a logical tier (and node) to a concrete model id for this provider.

        ``critic_model`` and ``fast_model`` are optional and inherit the reasoning
        model when unset, so a single-provider configuration needs one model id rather
        than three. ``legal_model`` overrides the reasoning model for the Legal node only.
        """
        if node == "legal" and getattr(self.settings, "legal_model", None):
            return str(self.settings.legal_model)
        configured = (
            {
                "fast": self.settings.fast_model,
                "critic": self.settings.critic_model,
            }.get(tier)
            or self.settings.reasoning_model
        )

        if self.model_family_markers and not any(
            marker in configured.lower() for marker in self.model_family_markers
        ):
            fallback = self.provider_defaults.get(tier) or self.provider_defaults.get(
                "reasoning", configured
            )
            log.warning(
                "llm.model_provider_mismatch",
                provider=self.provider,
                tier=tier,
                configured=configured,
                using=fallback,
                hint=(
                    f"'{configured}' does not look like a {self.provider} model id. "
                    f"Set SOWSPRINT_{tier.upper()}_MODEL, or route this tier to another "
                    f"provider (e.g. SOWSPRINT_CRITIC_PROVIDER)."
                ),
            )
            return fallback
        return configured

    # ------------------------------------------------------------------ public API
    def complete(
        self,
        messages: Sequence[Message],
        *,
        schema: type[ModelT] | None = None,
        model: str | None = None,
        tier: str = "reasoning",
        temperature: float | None = None,
        max_tokens: int | None = None,
        node: str = "unknown",
        check_budget: bool = True,
    ) -> LLMResponse:
        """Run a completion, priced and validated.

        ``schema`` requests structured output; the returned ``LLMResponse.parsed``
        holds the validated Pydantic instance.
        """
        resolved_model = model or self.default_model(tier, node=node)
        resolved_temperature = (
            self.settings.temperature if temperature is None else temperature
        )
        resolved_max_tokens = max_tokens or self.settings.max_tokens

        prepared = list(messages)
        hint = schema_hint(schema)
        if hint:
            prepared = self._append_to_system(prepared, hint)

        def budget_guard(max_tokens_for_call: int) -> None:
            """Pre-call worst-case guard for every attempt, including truncation escalation and retries."""
            if not check_budget:
                return
            ledger = tracker.get_ledger(self.session_id)
            report = ledger.report()
            if ledger.is_over_budget:
                raise BudgetExceededError(report.cost_usd, report.budget_usd)
            from ..telemetry.pricing import SHADOW_PRICE, lookup

            prompt_text = "\n".join(str(getattr(message, "content", "")) for message in prepared)
            estimated_prompt = tracker.estimate_tokens(prompt_text) + 256
            price = lookup(resolved_model)
            worst_case = max(
                price.cost(estimated_prompt, max_tokens_for_call),
                SHADOW_PRICE.cost(estimated_prompt, max_tokens_for_call),
            )
            if report.cost_usd + worst_case > report.budget_usd + 1e-9:
                raise BudgetExceededError(report.cost_usd + worst_case, report.budget_usd)

        last_error: Exception | None = None
        for attempt in range(1, self.settings.max_retries + 1):
            # Re-check before every provider attempt: the retry may use a larger output budget (truncation
            # escalation) or follow a failed call that still consumed spend.
            budget_guard(resolved_max_tokens)
            started = time.perf_counter()
            try:
                text, usage = self._invoke(
                    prepared,
                    model=resolved_model,
                    temperature=resolved_temperature,
                    max_tokens=resolved_max_tokens,
                    node=node,
                    schema=schema,
                )
            except Exception as exc:
                elapsed = (time.perf_counter() - started) * 1000.0
                last_error = exc
                tracker.record_call(
                    session_id=self.session_id,
                    model=resolved_model,
                    provider=self.provider,
                    node=node,
                    prompt_tokens=0,
                    completion_tokens=0,
                    latency_ms=elapsed,
                    success=False,
                    error=f"{type(exc).__name__}: {exc}",
                )
                log.warning(
                    "llm.attempt_failed",
                    provider=self.provider,
                    model=resolved_model,
                    node=node,
                    attempt=attempt,
                    error=str(exc),
                )
                if attempt < self.settings.max_retries:
                    time.sleep(min(2.0 ** (attempt - 1) * 0.5, 4.0))
                    continue
                raise LLMError(
                    f"{self.provider} call failed after {attempt} attempts: {exc}"
                ) from exc

            elapsed = (time.perf_counter() - started) * 1000.0
            usage = usage or {}
            usage_record = tracker.record_call(
                session_id=self.session_id,
                model=resolved_model,
                provider=self.provider,
                node=node,
                prompt_tokens=int(usage.get("prompt_tokens", 0) or 0),
                completion_tokens=int(usage.get("completion_tokens", 0) or 0),
                cached_tokens=int(usage.get("cached_tokens", 0) or 0),
                latency_ms=elapsed,
                success=True,
                extra={"finish_reason": usage.get("finish_reason")},
            )

            parsed: BaseModel | None = None
            if schema is not None:
                parsed = self._validate(text, schema)
                if parsed is None:
                    # Distinguish "the model answered badly" from "we cut it off".
                    # Retrying a truncated response at the same budget reproduces the
                    # truncation exactly, so the correction prompt below would burn
                    # attempts for nothing. Escalate the budget instead.
                    finish_reason = str(usage.get("finish_reason") or "").lower()
                    truncated = finish_reason in _TRUNCATION_REASONS

                    if truncated and resolved_max_tokens < MAX_OUTPUT_TOKENS:
                        escalated = min(resolved_max_tokens * 2, MAX_OUTPUT_TOKENS)
                        log.warning(
                            "llm.output_truncated",
                            provider=self.provider,
                            model=resolved_model,
                            node=node,
                            schema=schema.__name__,
                            attempt=attempt,
                            from_tokens=resolved_max_tokens,
                            to_tokens=escalated,
                        )
                        resolved_max_tokens = escalated
                        continue

                    last_error = StructuredOutputError(
                        f"{self.provider} returned output that does not satisfy "
                        f"{schema.__name__}"
                        + (
                            f" (truncated at the {resolved_max_tokens}-token ceiling)"
                            if truncated
                            else ""
                        )
                    )
                    log.warning(
                        "llm.schema_invalid",
                        provider=self.provider,
                        model=resolved_model,
                        node=node,
                        schema=schema.__name__,
                        attempt=attempt,
                        truncated=truncated,
                        preview=text[:400],
                    )
                    if attempt < self.settings.max_retries:
                        prepared = self._append_to_system(
                            prepared,
                            "\n\n## Correction\nYour previous reply was not valid JSON "
                            "matching the schema. Reply with ONLY the JSON object, and "
                            "keep it complete.",
                        )
                        continue
                    raise last_error

            return LLMResponse(
                text=text,
                model=resolved_model,
                provider=self.provider,
                prompt_tokens=usage_record.prompt_tokens,
                completion_tokens=usage_record.completion_tokens,
                cached_tokens=usage_record.cached_tokens,
                latency_ms=elapsed,
                cost_usd=usage_record.cost_usd,
                parsed=parsed,
                finish_reason=usage.get("finish_reason"),
                raw=usage,
            )

        raise LLMError(f"{self.provider} call failed: {last_error}")  # pragma: no cover

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _append_to_system(messages: Sequence[Message], extra: str) -> list[Message]:
        prepared = list(messages)
        for index, message in enumerate(prepared):
            if message.role == "system":
                prepared[index] = system(message.content + extra)
                return prepared
        return [system(extra.strip()), *prepared]

    @staticmethod
    def _validate(text: str, schema: type[ModelT]) -> ModelT | None:
        payload = loads_lenient(text)
        if payload is None:
            return None
        if not isinstance(payload, dict):
            # Some models wrap the object in a single-element array.
            if isinstance(payload, list) and payload and isinstance(payload[0], dict):
                payload = payload[0]
            else:
                return None
        try:
            return schema.model_validate(payload)
        except ValidationError:
            return None


class EchoClient(BaseLLMClient):
    """Trivial client used by tests to assert routing without invoking a provider."""

    provider = "echo"

    def _invoke(
        self, messages, *, model, temperature, max_tokens, node, schema
    ) -> tuple[str, dict[str, Any]]:
        last_user = next(
            (m.content for m in reversed(messages) if m.role == "user"), ""
        )
        if schema is not None:
            return json.dumps(self._stub(schema)), {"prompt_tokens": 1, "completion_tokens": 1}
        return last_user, {"prompt_tokens": 1, "completion_tokens": 1}

    @staticmethod
    def _stub(schema: type[BaseModel]) -> dict[str, Any]:
        """Build a minimal valid instance for the schema (used only by tests)."""
        payload: dict[str, Any] = {}
        for name, model_field in schema.model_fields.items():
            if model_field.is_required():
                payload[name] = _placeholder(model_field.annotation)
        return payload


def _placeholder(annotation: Any) -> Any:
    origin = getattr(annotation, "__origin__", None)
    if annotation is str:
        return "stub"
    if annotation is int:
        return 1
    if annotation is float:
        return 0.0
    if annotation is bool:
        return False
    if origin is list:
        return []
    if origin is dict:
        return {}
    return "stub"
