"""Automated UI quality: the acceptance criterion is that a broken interface fails the job."""

from __future__ import annotations

import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from sowsprint.testing.harness import (
    Outcome,
    Scenario,
    dispatch,
    run_scenario,
)
from sowsprint.testing.ui_quality import (
    AA_TEXT,
    check_determinism,
    check_palette,
    check_rendered,
    contrast_ratio,
    merge,
    parse_rgba,
    suite,
)
from sowsprint.ui.design import DEFAULT, Design

PY = sys.executable


class TestContrastMaths:
    def test_black_on_white_is_the_maximum(self) -> None:
        assert contrast_ratio("#000000", "#ffffff") == pytest.approx(21.0, abs=0.1)

    def test_the_same_colour_is_one(self) -> None:
        assert contrast_ratio("#3b82f6", "#3b82f6") == pytest.approx(1.0, abs=0.01)

    def test_a_semi_transparent_surface_is_composited_not_taken_at_face_value(self) -> None:
        """The first version turned a 10%-opacity surface into solid mid-grey and failed everything."""
        blended = contrast_ratio("#ffffff", "rgba(148,163,184,0.10)")
        solid = contrast_ratio("#ffffff", "#94a3b8")
        assert blended is not None and solid is not None
        assert blended > solid

    def test_an_unparseable_colour_is_reported_not_guessed(self) -> None:
        assert contrast_ratio("not-a-colour", "#ffffff") is None
        assert parse_rgba("oklch(0.7 0.1 250)") is None

    def test_three_digit_hex_is_accepted(self) -> None:
        assert contrast_ratio("#fff", "#000") == pytest.approx(21.0, abs=0.1)


class TestTheShippedPalettePasses:
    def test_every_text_role_clears_wcag_aa_on_every_surface(self) -> None:
        report = check_palette(DEFAULT)
        assert report.passed, [finding.describe() for finding in report.findings]

    def test_the_suite_passes(self) -> None:
        assert suite().passed

    def test_it_actually_checked_something(self) -> None:
        """A suite that checks nothing passes trivially."""
        report = suite()
        assert report.checked.get("contrast", 0) >= 20
        assert report.checked.get("rendered", 0) >= 50


class TestABrokenUiFails:
    """The acceptance criterion: a deliberately broken interface produces a failure."""

    def test_a_low_contrast_colour_fails_with_the_measured_ratio(self) -> None:
        broken = Design(palette=replace(DEFAULT.palette, danger="#ef4444"))
        report = check_palette(broken)
        assert not report.passed
        assert report.errors
        assert report.errors[0].measured is not None
        assert report.errors[0].required == AA_TEXT

    def test_unescaped_user_text_fails(self) -> None:
        report = check_rendered('<div><script>alert("x")</script></div>', user_text='<script>alert("x")</script>')
        assert not report.passed
        assert report.errors[0].check == "escaping"

    def test_a_hardcoded_colour_fails(self) -> None:
        report = check_rendered('<div style="color:#ff00aa">x</div>', design=DEFAULT)
        assert not report.passed
        assert any(finding.check == "hardcoded-colour" for finding in report.errors)

    def test_an_unlabelled_interactive_element_fails(self) -> None:
        assert not check_rendered("<button></button>").passed

    def test_a_labelled_one_does_not(self) -> None:
        assert check_rendered('<button aria-label="Approve">✓</button>').passed

    def test_nondeterminism_fails(self) -> None:
        counter = {"n": 0}

        def wandering() -> str:
            counter["n"] += 1
            return f"render {counter['n']}"

        assert not check_determinism(wandering).passed


class TestReportsMerge:
    def test_counts_accumulate(self) -> None:
        merged = merge(check_palette(DEFAULT), check_rendered("<div>x</div>", design=DEFAULT))
        assert merged.checked["contrast"] >= 20
        assert merged.checked["rendered"] >= 1

    def test_one_finding_survives_the_merge(self) -> None:
        broken = Design(palette=replace(DEFAULT.palette, neutral="#111111"))
        merged = merge(check_palette(broken), check_palette(DEFAULT))
        assert not merged.passed


class TestTheArtefact:
    def test_the_cli_writes_a_report_and_exits_zero(self, tmp_path: Path) -> None:
        target = tmp_path / "report.json"
        result = subprocess.run(
            [PY, "scripts/ui_quality.py", "--json", str(target)],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert target.is_file()
        assert '"passed": true' in target.read_text()


class TestHarness:
    def test_a_passing_scenario(self) -> None:
        result = run_scenario(Scenario("ok", [PY, "-c", "print('hi')"], timeout_seconds=20))
        assert result.outcome is Outcome.PASSED
        assert "hi" in result.output

    def test_a_failing_scenario_reports_its_exit_code(self) -> None:
        result = run_scenario(Scenario("bad", [PY, "-c", "raise SystemExit(3)"], timeout_seconds=20))
        assert result.outcome is Outcome.FAILED
        assert result.exit_code == 3

    def test_a_hanging_scenario_times_out_rather_than_hanging_the_job(self) -> None:
        result = run_scenario(
            Scenario("slow", [PY, "-c", "import time; time.sleep(30)"], timeout_seconds=1.5)
        )
        assert result.outcome is Outcome.TIMED_OUT
        assert result.duration_seconds < 10

    def test_a_missing_command_is_an_error_not_a_failure(self) -> None:
        """\"Could not start\" and \"ran and failed\" need different responses."""
        result = run_scenario(Scenario("missing", ["definitely-not-a-command"], timeout_seconds=5))
        assert result.outcome is Outcome.ERRORED
        assert "could not start" in result.output

    def test_dispatch_stops_at_the_first_failure(self) -> None:
        report = dispatch(
            [
                Scenario("a", [PY, "-c", "print(1)"], timeout_seconds=20),
                Scenario("b", [PY, "-c", "raise SystemExit(1)"], timeout_seconds=20),
                Scenario("c", [PY, "-c", "print(3)"], timeout_seconds=20),
            ]
        )
        assert not report.passed
        assert report.results[2].outcome is Outcome.CANCELLED
        assert "not started" in report.results[2].output

    def test_a_cancellation_is_recorded_not_swallowed(self) -> None:
        report = dispatch(
            [Scenario("a", [PY, "-c", "print(1)"], timeout_seconds=20)],
            cancelled=lambda: True,
        )
        assert report.results[0].outcome is Outcome.CANCELLED

    def test_the_report_is_serialisable_for_an_artefact(self) -> None:
        report = dispatch([Scenario("a", [PY, "-c", "print(1)"], timeout_seconds=20)])
        payload = report.as_dict()
        assert payload["passed"] is True
        assert payload["scenarios"][0]["name"] == "a"
