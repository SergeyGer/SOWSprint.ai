"""The application refuses to serve contracts in clear text over a network.

The check exists because a warning is not enough: warnings are read once, by the person who
already understands them, and the deployment keeps running because it started the previous time.
These tests fix the four decisions — loopback, proxy, explicit risk, and refusal — so a later
refactor cannot quietly widen the default back open.
"""

from __future__ import annotations

import pytest

from sowsprint.config import Settings
from sowsprint.transport import InsecureTransportError, assess, enforce


def _settings(**kwargs) -> Settings:
    return Settings(_env_file=None, **kwargs)


class TestLoopback:
    @pytest.mark.parametrize("host", ["127.0.0.1", "::1", "localhost"])
    def test_a_loopback_bind_is_allowed(self, host: str) -> None:
        assert assess(_settings(host=host)).safe

    def test_it_says_why(self) -> None:
        assert "loopback" in assess(_settings(host="127.0.0.1")).reason


class TestPublished:
    def test_the_default_bind_is_refused(self) -> None:
        """0.0.0.0 is the shipped default, so this is the case that matters."""
        decision = assess(_settings())
        assert not decision.safe
        assert "without TLS" in decision.reason

    def test_the_refusal_names_every_way_out(self) -> None:
        """An error that only says 'no' sends the operator to the source."""
        remedy = assess(_settings()).remedy
        assert "SOWSPRINT_HOST=127.0.0.1" in remedy
        assert "SOWSPRINT_TLS_TERMINATION=proxy" in remedy
        assert "SOWSPRINT_ALLOW_INSECURE_BIND" in remedy

    def test_a_declared_proxy_makes_it_safe(self) -> None:
        decision = assess(_settings(tls_termination="proxy"))
        assert decision.safe
        assert "reverse proxy" in decision.reason

    def test_an_explicit_risk_acceptance_makes_it_safe(self) -> None:
        decision = assess(_settings(allow_insecure_bind=True))
        assert decision.safe
        assert "clear text" in decision.reason


class TestEnforcement:
    def test_enforce_raises_on_an_unsafe_bind(self) -> None:
        with pytest.raises(InsecureTransportError):
            enforce(_settings())

    def test_enforce_returns_the_reason_on_a_safe_bind(self) -> None:
        decision = enforce(_settings(host="127.0.0.1"))
        assert decision.safe

    def test_the_exception_carries_the_remedy(self) -> None:
        """The operator reads the exception, not the documentation."""
        with pytest.raises(InsecureTransportError) as raised:
            enforce(_settings())
        assert "SOWSPRINT_TLS_TERMINATION" in str(raised.value)


class TestTheDeploymentFilesAgree:
    def test_the_base_stack_declares_its_cleartext_bind(self) -> None:
        """Otherwise the shipped compose file stops starting after this change."""
        import pathlib

        compose = (pathlib.Path(__file__).resolve().parents[1] / "docker-compose.yml").read_text()
        assert "SOWSPRINT_ALLOW_INSECURE_BIND" in compose

    def test_the_tls_profile_declares_the_proxy(self) -> None:
        import pathlib

        tls = (
            pathlib.Path(__file__).resolve().parents[1] / "docker-compose.tls.yml"
        ).read_text()
        assert 'SOWSPRINT_TLS_TERMINATION: "proxy"' in tls
        assert "!reset" in tls, "without !reset the base port stays published"
