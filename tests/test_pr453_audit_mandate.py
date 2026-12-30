"""Scenario B, Phase 5.20B. Offline acceptance tests for the spending mandate.

Put in tests/ alongside test_phase520a1_preflight.py, then run
python -m pytest -q tests/test_pr453_audit_mandate.py

Uses the project's own in-memory future-record example. No live runner is
imported. No authorization is issued or saved. No network or store is used.
The proposed checks can also be enforced by an equivalent mandatory validator
in the 5.20B runner. In that case point evaluate() to that pure validator.
"""

from __future__ import annotations

import copy
import runpy
from pathlib import Path

import pytest

from sowsprint.review import scenario_b_revision9_a1_preflight as preflight

FIXTURE = Path(__file__).with_name("test_phase520a1_preflight.py")


@pytest.fixture(scope="module")
def initial_inputs():
    return runpy.run_path(str(FIXTURE))["_inputs"]()


def evaluate(data):
    return preflight.evaluate_preflight(**data)


def example(initial_inputs):
    """Same synthetic state as test_authorized_future_record_can_pass_the_gate_when_all_else_matches."""
    data = copy.deepcopy(initial_inputs)
    data["authorization"].update(
        authorisation_status="AUTHORIZED",
        status="AUTHORIZED",
        authorised=True,
        authorised_by="owner",
        pending_owner_decision=False,
        critic_calls_authorised=3,
    )
    return data


def test_pending_is_blocked(initial_inputs):
    result = evaluate(copy.deepcopy(initial_inputs))
    assert result["blocked"] and not result["ready_for_live"]
    assert "AUTHORIZATION_PENDING" in result["blocker_codes"]


def test_matching_example_remains_valid(initial_inputs):
    result = evaluate(example(initial_inputs))
    assert result["ready_for_live"] and not result["blocked"], result["blocker_codes"]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("document_sha256", "0" * 64),
        ("audit_group_id", "wrong-group"),
        ("cap_usd", 3.01),
        ("critic_calls_authorised", 0),
        ("critic_calls_authorised", 4),
        ("build_id", "different-build"),
        ("snapshot_digest", "0" * 64),
        ("audit_plan.snapshot_digest", "0" * 64),
        ("request_sha256", "0" * 64),
        ("config_binding.sha256", "0" * 64),
        ("retries_authorised", 1),
        ("repair_cycles_authorised", 1),
        ("legal_calls_authorised", 1),
    ],
    ids=[
        "document",
        "group",
        "phase-cap",
        "zero-calls",
        "four-calls",
        "build",
        "snapshot",
        "plan-snapshot",
        "request",
        "config-file",
        "retry",
        "repair",
        "legal",
    ],
)
def test_reject_inconsistent_record(initial_inputs, field, value):
    data = example(initial_inputs)
    target = data["authorization"]
    *parents, key = field.split(".")
    for parent in parents:
        target = target[parent]
    assert target[key] != value
    target[key] = value
    result = evaluate(data)
    assert result["paid_calls_made_by_preflight"] == 0
    assert result["network_calls_made_by_preflight"] == 0
    assert result["blocked"] and not result["ready_for_live"], field
