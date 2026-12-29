"""Scenario B. Offline acceptance cases for Clause 15 and B19, PR 450.

Put in tests/ and run python -m pytest -q tests/test_pr450_termination_reconciliation.py
Only the pure arithmetic helper and a synthetic fixture are used. No external calls.
The last two cases specify a proposed fail-closed rule for inconsistent final acceptance.
The helper tests assume that monetary inputs have already passed documentary checks.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sowsprint.review.scenario_b_rules import termination_reconciliation

TERMS = Path(__file__).resolve().parents[1] / "docs/fin-509/scenario-b/commercial-terms.json"
ALL_MILESTONES = ("M1", "M2", "M3", "M4")


def calculate(**overrides):
    commercial = json.loads(TERMS.read_text(encoding="utf-8"))
    # P1 + fully accepted M1 are already invoiced and paid.
    inputs = dict(
        kickoff_held=True,
        blueprint_initial_version_recorded=True,
        fully_accepted_milestones=("M1",),
        invoiced_usd=120_000,
        paid_usd=120_000,
    )
    inputs.update(overrides)
    return termination_reconciliation(commercial, **inputs)


def test_termination_invoice_does_not_require_the_entire_m2_trigger():
    # SOWB-4 = 8 of M2's 18 points. Only written acceptance counts here.
    result = calculate(
        inflight_milestone="M2", accepted_story_points=8, third_party_costs_usd=1_000
    )
    assert result["earned"]["pro_rata"]["pro_rata_usd"] == 42_666.67
    assert result["earned"]["p6_usd"] == 0
    assert result["earned"]["earned_usd"] == 163_666.67
    assert result["reconciliation"]["additional_invoice_usd"] == 43_666.67
    assert result["reconciliation"]["credit_note_usd"] == 0


def test_no_written_points_no_partial_fee():
    result = calculate(inflight_milestone="M2", accepted_story_points=0)
    assert result["reconciliation"]["additional_invoice_usd"] == 0


def test_credit_note_for_unpaid_excess_does_not_create_refund():
    result = calculate(invoiced_usd=135_000)
    assert result["reconciliation"]["credit_note_usd"] == 15_000
    assert result["reconciliation"]["refund_due_usd"] == 0


def test_applied_credit_and_refund_are_not_repeated():
    result = calculate(
        invoiced_usd=135_000, paid_usd=135_000, credited_usd=15_000, refunded_usd=15_000
    )
    for key in ("credit_note_usd", "refund_due_usd", "additional_invoice_usd"):
        assert result["reconciliation"][key] == 0


def test_completed_contract_and_costs_stay_under_the_aggregate_cap():
    result = calculate(
        fully_accepted_milestones=ALL_MILESTONES,
        final_acceptance=True,
        acceptance_pack_transfer_conditions_met=True,
        third_party_costs_usd=1_000,
        invoiced_usd=408_000,
        paid_usd=408_000,
    )
    assert result["earned"]["p6_usd"] == 72_000
    assert result["earned"]["earned_usd"] == 480_000
    assert result["reconciliation"]["additional_invoice_usd"] == 72_000


@pytest.mark.parametrize(
    ("accepted", "inflight", "points"),
    [
        (("M1",), "M2", 8),
        (("M1", "M2", "M3"), None, 0),
    ],
    ids=["in_flight_m2", "m4_not_accepted"],
)
def test_contradictory_final_acceptance_without_m4_is_rejected(accepted, inflight, points):
    # Proposed product decision. No monetary result for contradictory inputs.
    # Keep the same protection if a future public validation layer owns this check.
    with pytest.raises(ValueError):
        calculate(
            fully_accepted_milestones=accepted,
            inflight_milestone=inflight,
            accepted_story_points=points,
            final_acceptance=True,
            acceptance_pack_transfer_conditions_met=True,
        )
