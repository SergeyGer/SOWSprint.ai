"""Phase 5.20B mandatory validator, restart-safe journal and call-ordinal guards.

These tests are offline: no model, network, store or audit-trail call is made.
The synthetic phase inputs are the project's own frozen Revision 9 fixtures.
"""

from __future__ import annotations

import copy
import hashlib
import json
import runpy
from pathlib import Path

import pytest

from sowsprint.review import scenario_b_phase520b_mandate as mandate

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
FIXTURE = Path(__file__).with_name("test_phase520a1_preflight.py")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture(scope="module")
def base_inputs():
    return runpy.run_path(str(FIXTURE))["_inputs"]()


def _authorized(initial: dict) -> dict:
    data = copy.deepcopy(initial)
    data["authorization"].update(
        authorisation_status="AUTHORIZED",
        status="AUTHORIZED",
        authorised=True,
        authorised_by="owner",
        pending_owner_decision=False,
        critic_calls_authorised=3,
        critic_model="gpt-6.1-terra",
        critic_provider="openai",
        max_output_tokens_per_call=12000,
        authorised_call_ordinals=[1, 2, 3],
    )
    return data


def _validate(data: dict, *, ordinal: int = 1, journal: Path | None = None) -> dict:
    return mandate.validate_call_mandate(
        **data,
        config_file_sha256=_sha(DOCS / "scenario-b" / "controlled-live-config-v1.9.0-pending.json"),
        request_file_sha256=_sha(DOCS / "phase5.20a1-critic-request.json"),
        call_ordinal=ordinal,
        journal_path=journal,
    )


def _start(data: dict, journal: Path, ordinal: int) -> dict:
    validated = _validate(data, ordinal=ordinal, journal=journal)
    assert validated["ready_for_live"], validated["blocker_codes"]
    return mandate.begin_call(
        journal_path=journal,
        validated=validated,
        authorization_id=mandate.AUTHORISATION_ID,
        call_ordinal=ordinal,
        role=mandate.AUDIT_ROLES[ordinal],
        reserved_usd=0.28657,
        request_sha256=mandate.FROZEN_REQUEST_SHA256,
        document_sha256=mandate.FROZEN_DOCUMENT_SHA256,
        snapshot_digest=mandate.FROZEN_SNAPSHOT_DIGEST,
        build_id=mandate.FROZEN_BUILD_ID,
        audit_group_id=mandate.FROZEN_AUDIT_GROUP_ID,
        config_file_sha256=mandate.FROZEN_CONFIG_FILE_SHA256,
    )


def test_validator_allows_first_authorised_call(base_inputs: dict) -> None:
    result = _validate(_authorized(base_inputs))
    assert result["ready_for_live"] and not result["blocked"], result["blocker_codes"]
    assert result["paid_calls_made_by_validator"] == 0
    assert result["network_calls_made_by_validator"] == 0
    assert result["call_ordinal"] == 1


def test_pending_and_unauthorised_are_still_blocked(base_inputs: dict) -> None:
    result = _validate(copy.deepcopy(base_inputs))
    assert "AUTHORIZATION_PENDING" in result["blocker_codes"]
    assert result["blocked"]


def test_extra_authorization_field_is_rejected(base_inputs: dict) -> None:
    data = _authorized(base_inputs)
    data["authorization"]["extra_audits_authorised"] = 5
    result = _validate(data)
    assert "AUTHORIZATION_EXTRA_FIELD" in result["blocker_codes"]


def test_contradictory_status_is_rejected(base_inputs: dict) -> None:
    data = _authorized(base_inputs)
    data["authorization"]["authorisation_status"] = "PENDING_OWNER_AUTHORIZATION"
    result = _validate(data)
    assert "CONTRADICTORY_AUTHORIZATION" in result["blocker_codes"]
    data = _authorized(base_inputs)
    data["authorization"]["pending_owner_decision"] = True
    result = _validate(data)
    assert "CONTRADICTORY_AUTHORIZATION" in result["blocker_codes"]


def test_calls_must_equal_the_preassigned_roles(base_inputs: dict) -> None:
    data = _authorized(base_inputs)
    data["authorization"]["primary_audits"] = 2
    data["authorization"]["diagnostic_audits"] = 1
    result = _validate(data)
    assert "AUDIT_PLAN" in result["blocker_codes"]
    data = _authorized(base_inputs)
    data["authorization"]["audit_plan"]["roles_pre_assigned"][2]["role"] = "primary"
    result = _validate(data)
    assert "AUDIT_PLAN" in result["blocker_codes"]


@pytest.mark.parametrize(
    "field",
    [
        "retries_authorised",
        "repair_cycles_authorised",
        "legal_calls_authorised",
        "additional_audits_authorised",
        "full_regenerations_authorised",
        "integration_calls_authorised",
    ],
)
def test_scope_grants_are_rejected(base_inputs: dict, field: str) -> None:
    data = _authorized(base_inputs)
    data["authorization"][field] = 1
    result = _validate(data)
    assert result["blocked"]
    assert "UNAUTHORISED_SCOPE" in result["blocker_codes"]


def test_model_and_max_output_must_match(base_inputs: dict) -> None:
    data = _authorized(base_inputs)
    data["authorization"]["critic_model"] = "other-model"
    result = _validate(data)
    assert "AUTHORIZATION_FIELD_MISMATCH" in result["blocker_codes"]
    data = _authorized(base_inputs)
    data["authorization"]["max_output_tokens_per_call"] = 48000
    result = _validate(data)
    assert "AUTHORIZATION_FIELD_MISMATCH" in result["blocker_codes"]


def test_unknown_ordinal_and_reuse_are_rejected(base_inputs: dict, tmp_path: Path) -> None:
    journal = tmp_path / "journal.jsonl"
    _start(_authorized(base_inputs), journal, 1)
    mandate.settle_call(
        journal_path=journal,
        authorization_id=mandate.AUTHORISATION_ID,
        call_ordinal=1,
        actual_cost_usd=0.05,
        success=True,
        audit_execution_status="PASS",
    )
    second = _validate(_authorized(base_inputs), ordinal=2, journal=journal)
    assert second["ready_for_live"], second["blocker_codes"]
    # A process restart re-reads the same journal and cannot reuse ordinal 1.
    replay = _validate(_authorized(base_inputs), ordinal=1, journal=journal)
    assert "CALL_ORDINAL" in replay["blocker_codes"]
    fourth = _validate(_authorized(base_inputs), ordinal=4, journal=journal)
    assert "CALL_ORDINAL" in fourth["blocker_codes"]


def test_cumulative_calls_survive_a_restart(base_inputs: dict, tmp_path: Path) -> None:
    journal = tmp_path / "journal.jsonl"
    for ordinal in (1, 2, 3):
        _start(_authorized(base_inputs), journal, ordinal)
        mandate.settle_call(
            journal_path=journal,
            authorization_id=mandate.AUTHORISATION_ID,
            call_ordinal=ordinal,
            actual_cost_usd=0.05,
            prompt_tokens=100,
            completion_tokens=10,
            model="gpt-6.1-terra",
            provider="openai",
            success=True,
            audit_execution_status="PASS",
        )
        usage = mandate.read_journal(journal)
        assert usage["calls_used"] == ordinal
        assert usage["spent_usd"] == round(0.05 * ordinal, 6)
    blocked = _validate(_authorized(base_inputs), ordinal=3, journal=journal)
    assert "CALL_ORDINAL" in blocked["blocker_codes"]


def test_unsettled_reservation_stops_further_calls(base_inputs: dict, tmp_path: Path) -> None:
    journal = tmp_path / "journal.jsonl"
    _start(_authorized(base_inputs), journal, 1)
    # No settle: a crash/restart must not silently spend on call 2.
    result = _validate(_authorized(base_inputs), ordinal=2, journal=journal)
    assert result["blocked"]
    assert "CALL_ORDINAL" in result["blocker_codes"]
    # The reservation still counts against the call cap and the budget.
    usage = mandate.read_journal(journal)
    assert usage["calls_used"] == 1
    assert usage["unsettled_ordinals"] == [1]
    assert usage["spent_usd"] == 0.28657


def test_failed_call_prevents_continuing(base_inputs: dict, tmp_path: Path) -> None:
    journal = tmp_path / "journal.jsonl"
    _start(_authorized(base_inputs), journal, 1)
    mandate.settle_call(
        journal_path=journal,
        authorization_id=mandate.AUTHORISATION_ID,
        call_ordinal=1,
        actual_cost_usd=0.0,
        success=False,
        error="technical error",
        audit_execution_status="ERROR",
    )
    result = _validate(_authorized(base_inputs), ordinal=2, journal=journal)
    assert result["blocked"]
    assert "PREVIOUS_CALL_FAILED" in result["blocker_codes"]


def test_budget_remaining_is_checked_before_each_call(base_inputs: dict, tmp_path: Path) -> None:
    journal = tmp_path / "journal.jsonl"
    # Two calls already spent USD 2.95 of the USD 3.00 cap; the next worst case
    # (USD 0.28657) does not fit.
    for ordinal in (1, 2):
        _start(_authorized(base_inputs), journal, ordinal)
        mandate.settle_call(
            journal_path=journal,
            authorization_id=mandate.AUTHORISATION_ID,
            call_ordinal=ordinal,
            actual_cost_usd=1.475,
            success=True,
            audit_execution_status="PASS",
        )
    result = _validate(_authorized(base_inputs), ordinal=3, journal=journal)
    assert result["blocked"]
    assert "BUDGET_EXCEEDED" in result["blocker_codes"]


def test_begin_call_cannot_run_without_a_passing_validator(base_inputs: dict, tmp_path: Path) -> None:
    journal = tmp_path / "journal.jsonl"
    blocked = _validate(copy.deepcopy(base_inputs), ordinal=1, journal=journal)
    assert blocked["blocked"]
    with pytest.raises(mandate.MandateRefused):
        mandate.begin_call(
            journal_path=journal,
            validated=blocked,
            authorization_id=mandate.AUTHORISATION_ID,
            call_ordinal=1,
            role="primary",
            reserved_usd=0.28657,
            request_sha256=mandate.FROZEN_REQUEST_SHA256,
            document_sha256=mandate.FROZEN_DOCUMENT_SHA256,
            snapshot_digest=mandate.FROZEN_SNAPSHOT_DIGEST,
            build_id=mandate.FROZEN_BUILD_ID,
            audit_group_id=mandate.FROZEN_AUDIT_GROUP_ID,
            config_file_sha256=mandate.FROZEN_CONFIG_FILE_SHA256,
        )
    assert not journal.exists()


def test_journal_rejects_reserve_without_passing_validator_sequence(tmp_path: Path) -> None:
    journal = tmp_path / "journal.jsonl"
    journal.write_text(
        json.dumps(
            {
                "event": "reserve",
                "authorization_id": mandate.AUTHORISATION_ID,
                "call_ordinal": 2,
                "role": "diagnostic",
                "reserved_usd": 0.28657,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    with pytest.raises(mandate.JournalError):
        mandate.read_journal(journal)
