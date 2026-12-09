"""Declare where data may go, and refuse to start when the declaration is broken.

Why this exists
---------------
Every adapter in this application is a network client. Which ones are reachable is decided by
environment variables — an API key present, a base URL set, a tracing flag defaulted — and that
means the *actual* data boundary is whatever the environment happened to contain when the process
started. Nobody can review that, and nobody can prove it afterwards.

The specification asks for a deployment profile that **proves** isolation: a declared provider
policy, fail-closed behaviour, and a startup assertion that the resolved configuration makes no
cloud call. This module is that assertion.

How it decides
--------------
The profile is declared, not inferred:

* ``cloud`` — anything is permitted. The default, because that is what the application did before
  this module existed and changing it silently would break every existing deployment.
* ``hybrid`` — cloud drafting is permitted, but nothing may *fall back* to a different vendor
  without being declared, and no tracing may leave the host.
* ``isolated`` — nothing leaves. Every adapter must resolve to a local implementation.

The checks run against **resolved** values, not declared ones. ``llm_provider=auto`` is not a
provider; it is a decision made later from whatever credentials exist. An isolation guarantee built
on the un-resolved value would be a guarantee about a string.

What it does not do
-------------------
It asserts at startup; it does not enforce at runtime. A process that starts clean could still
reach the network if a provider library decides to phone home. Actually blocking egress is a job for
the container network namespace, and the acceptance test for that is a run with no network at all —
not a configuration check pretending to be a firewall.

Both are needed. This is the cheap half that catches the mistake nine times out of ten: a key left
in the environment, a fallback left enabled, a base URL pointing at a cloud service.
"""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass, field
from enum import Enum
from urllib.parse import urlparse

from .config import Settings


class DeploymentProfile(str, Enum):
    """How much of the outside world this deployment is allowed to touch."""

    CLOUD = "cloud"
    """Every provider is permitted. The historical behaviour."""

    HYBRID = "hybrid"
    """Cloud models permitted; implicit vendor fallback and tracing are not."""

    ISOLATED = "isolated"
    """Nothing may leave the host. Every adapter resolves to a local implementation."""


class IsolationError(RuntimeError):
    """Raised when the resolved configuration contradicts the declared profile."""


#: Providers whose adapter speaks to a third party over the network.
_CLOUD_LLM = {"openai", "anthropic", "groq", "gemini"}


def _is_local_url(url: str | None) -> bool:
    """True when a URL cannot leave the machine.

    Loopback and the compose service names count as local: the second is how one container reaches
    another on a private bridge, which is inside the deployment even though it is not ``127.0.0.1``.
    """
    if not url:
        return True
    parsed = urlparse(url if "//" in url else f"//{url}", scheme="http")
    host = (parsed.hostname or "").lower()
    if not host:
        return True
    if host in {"localhost", "qdrant", "ollama", "sowsprint-qdrant", "sowsprint-app"}:
        return True
    try:
        return ipaddress.ip_address(host).is_private or ipaddress.ip_address(host).is_loopback
    except ValueError:
        # A bare hostname that is not one of the known service names: treat as remote.
        return "." not in host and "-" in host and host.endswith(("-qdrant", "-app", "-reranker"))


@dataclass(frozen=True)
class Channel:
    """One path by which data could leave the host."""

    name: str
    value: str
    why: str


@dataclass(frozen=True)
class IsolationDecision:
    """The verdict, with every channel that produced it."""

    profile: DeploymentProfile
    channels: list[Channel] = field(default_factory=list)

    @property
    def safe(self) -> bool:
        return not self.channels

    def enforce(self) -> None:
        if self.safe:
            return
        listed = "\n".join(f"  • {c.name} = {c.value} — {c.why}" for c in self.channels)
        raise IsolationError(
            f"Deployment profile '{self.profile.value}' forbids egress, but the resolved "
            f"configuration would send data off this host:\n{listed}\n\n"
            "Choose one:\n"
            "  • remove the credential or point the adapter at a local service\n"
            "  • declare the profile that matches what you are running "
            "(SOWSPRINT_DEPLOYMENT_PROFILE=cloud|hybrid|isolated)"
        )


def egress_channels(settings: Settings) -> list[Channel]:
    """Every way this configuration could reach a third party, resolved rather than declared."""
    found: list[Channel] = []

    llm = settings.resolved_llm_provider.value
    if llm in _CLOUD_LLM:
        found.append(Channel("llm_provider", llm, "drafting calls a cloud model"))

    critic = settings.resolved_critic_provider.value
    if critic in _CLOUD_LLM:
        found.append(Channel("critic_provider", critic, "the audit calls a cloud model"))

    embedding = settings.resolved_embedding_provider.value
    if embedding == "openai":
        found.append(Channel("embedding_provider", embedding, "every indexed passage is sent out"))

    rerank = settings.resolved_rerank_provider.value
    if rerank == "cohere":
        found.append(Channel("rerank_provider", rerank, "candidate passages are sent out"))
    elif rerank == "tei" and not _is_local_url(settings.tei_rerank_url):
        found.append(Channel("tei_rerank_url", settings.tei_rerank_url or "", "remote reranker"))

    whisper = settings.resolved_whisper_provider
    if whisper not in {"offline", "faster-whisper", "whisper"} and "local" not in whisper:
        found.append(Channel("whisper_provider", whisper, "spoken briefs are sent out"))

    if settings.vector_backend == "qdrant" and not _is_local_url(settings.qdrant_url):
        found.append(Channel("qdrant_url", settings.qdrant_url, "the corpus lives off-host"))

    if settings.llm_provider.value == "ollama" and not _is_local_url(settings.ollama_base_url):
        found.append(Channel("ollama_base_url", settings.ollama_base_url, "a remote inference host"))

    return found


def assess(settings: Settings) -> IsolationDecision:
    """Decide whether the declared profile is consistent with the resolved configuration."""
    profile = DeploymentProfile(settings.deployment_profile)
    channels = egress_channels(settings)

    if profile is DeploymentProfile.CLOUD:
        return IsolationDecision(profile=profile)

    if profile is DeploymentProfile.HYBRID:
        # Cloud models are the point of this profile. What it forbids is the two things that make
        # a boundary impossible to state: an undeclared fallback to another vendor, and telemetry
        # leaving the host.
        findings: list[Channel] = []
        if settings.enable_cloud_fallback:
            findings.append(
                Channel(
                    "enable_cloud_fallback",
                    "true",
                    "a failed call may be retried against a different vendor",
                )
            )
        if settings.tracing_enabled:
            findings.append(Channel("tracing_enabled", "true", "traces leave the host"))
        return IsolationDecision(profile=profile, channels=findings)

    # ISOLATED: nothing at all.
    findings = list(channels)
    if settings.enable_cloud_fallback:
        findings.append(Channel("enable_cloud_fallback", "true", "fallback implies a cloud call"))
    if settings.tracing_enabled:
        findings.append(Channel("tracing_enabled", "true", "traces leave the host"))
    return IsolationDecision(profile=profile, channels=findings)


def enforce(settings: Settings | None = None) -> IsolationDecision:
    """Assess and raise if the configuration contradicts the declared profile."""
    from .config import get_settings

    decision = assess(settings or get_settings())
    decision.enforce()
    return decision
