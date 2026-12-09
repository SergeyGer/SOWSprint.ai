"""Refuse to serve credentials and contracts over a cleartext network.

Why this exists
---------------
The application binds ``0.0.0.0`` by default because the documented workflow is "open it from the
phone on the same Wi-Fi". That is a reasonable default for a laptop on a trusted network and an
unreasonable one everywhere else: the same bind serves login credentials and the client's contract
to anyone who can reach the port, in cleartext.

A warning is not enough. Warnings are read once, by the person who already understands them, and
then never again — the deployment keeps running because it started the previous time. This refuses
to start instead, and the refusal names both ways out.

What counts as safe
-------------------
* a **loopback** bind — only this machine can reach it;
* **TLS terminated in front**, declared with ``SOWSPRINT_TLS_TERMINATION=proxy``. The application
  never terminates TLS itself; a reverse proxy does, and this flag is the operator stating that
  one exists.

An operator who genuinely wants a cleartext bind on a trusted network can say so with
``SOWSPRINT_ALLOW_INSECURE_BIND=true``. The point is not to forbid it but to require that it be
deliberate and written down.
"""

from __future__ import annotations

from dataclasses import dataclass

from .config import Settings

#: Addresses that are reachable only from the machine itself.
LOOPBACK = frozenset({"127.0.0.1", "::1", "localhost", "127.0.0.2"})


class InsecureTransportError(RuntimeError):
    """Raised when the configuration would serve cleartext to the network."""


@dataclass(frozen=True)
class TransportDecision:
    """Why this configuration is allowed to start, in words an operator can act on."""

    safe: bool
    reason: str
    remedy: str = ""

    def enforce(self) -> None:
        if not self.safe:
            raise InsecureTransportError(f"{self.reason}\n\n{self.remedy}")


def assess(settings: Settings) -> TransportDecision:
    """Decide whether this configuration may serve the application."""
    host = (settings.host or "").strip()
    loopback = host in LOOPBACK

    if loopback:
        return TransportDecision(
            safe=True,
            reason=f"{host} is a loopback address; only this machine can connect.",
        )

    if settings.tls_termination == "proxy":
        return TransportDecision(
            safe=True,
            reason=(
                f"{host} is published, and the operator has declared TLS terminated by a reverse "
                "proxy. This process speaks cleartext to the proxy over a private network."
            ),
        )

    if settings.allow_insecure_bind:
        return TransportDecision(
            safe=True,
            reason=(
                f"{host} is published without TLS, and SOWSPRINT_ALLOW_INSECURE_BIND is set. "
                "Credentials and contracts cross the network in clear text."
            ),
        )

    return TransportDecision(
        safe=False,
        reason=(
            f"Refusing to serve on {host}:{settings.port} without TLS. This bind is reachable "
            "from the network, and every request carries a login credential or a client contract "
            "in clear text."
        ),
        remedy=(
            "Choose one:\n"
            "  • bind to loopback          SOWSPRINT_HOST=127.0.0.1\n"
            "  • terminate TLS in front    SOWSPRINT_TLS_TERMINATION=proxy  (see the Caddy "
            "profile in docker-compose.tls.yml)\n"
            "  • accept the risk in writing SOWSPRINT_ALLOW_INSECURE_BIND=true"
        ),
    )


def enforce(settings: Settings | None = None) -> TransportDecision:
    """Assess and raise if unsafe. Returns the decision so callers can log the reason."""
    from .config import get_settings

    decision = assess(settings or get_settings())
    decision.enforce()
    return decision
