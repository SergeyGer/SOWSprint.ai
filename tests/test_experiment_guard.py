"""Experiments must refuse to start without confirmed dry-run integrations (P0)."""

from __future__ import annotations

import pytest

from sowsprint.config import Settings
from sowsprint.security.experiment import IntegrationModeError, require_dry_run


def test_an_experiment_with_live_integrations_is_blocked() -> None:
    settings = Settings(dry_run_integrations=False, log_json=False)
    with pytest.raises(IntegrationModeError, match="dry_run_integrations is false"):
        require_dry_run(settings, experiment=True)


def test_an_experiment_with_confirmed_dry_run_is_allowed() -> None:
    settings = Settings(dry_run_integrations=True, log_json=False)
    assert require_dry_run(settings, experiment=True) == "dry_run"


def test_a_non_experimental_run_reports_its_mode_without_blocking() -> None:
    settings = Settings(dry_run_integrations=False, log_json=False)
    assert require_dry_run(settings, experiment=False) == "live"
