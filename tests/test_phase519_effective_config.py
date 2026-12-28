"""Phase 5.19 preflight: effective config, budget authorisation and parent separation."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

from sowsprint.review import scenario_b as sb
from sowsprint.review import scenario_b_audit_trail as trail
from sowsprint.review import scenario_b_live as sbl

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"
ARCHIVE = FIXTURES / "archive"
AUDIT_ROOT = ROOT / "data" / "scenario_b_live" / "audit-trail"
BASELINE = DOCS / "phase5.19-protected-baseline.json"
PREFLIGHT = DOCS / "phase5.19-preflight.json"
AUTHORIZATION = DOCS / "phase5.19-authorization.json"
NEUTRALIZATION = DOCS / "phase5.19-config-neutralization.json"
BUDGET_LEDGER = DOCS / "phase5.12b-budget.json"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _validate(config: dict, inputs: dict) -> list[str]:
    return sb.validate_live_config(
        config,
        blueprint_fixture=inputs["blueprint_fixture"],
        commercial=inputs["commercial"],
        test_plan=inputs["test_plan"],
        semantic_matrix=inputs["semantic_matrix"],
    )


def test_effective_config_excludes_stale_phase_5_12c_permissions() -> None:
    config = _read(FIXTURES / "controlled-live-config.json")
    archived = _read(ARCHIVE / "controlled-live-config-v1.5.0.json")
    assert config["live_config_version"] == "1.6.0"
    assert config["previous_live_config_version"] == "1.5.0"
    assert archived["live_config_version"] == "1.5.0"
    assert config["stale_phase_5_12c_permissions_excluded"] is True
    assert config["historical_authorisations"][0]["effective"] is False
    assert config["historical_authorisations"][0]["status"] == "historical_superseded"
    assert config["historical_authorisations"][0]["archive_sha256"] == _sha(
        ARCHIVE / "controlled-live-config-v1.5.0.json"
    )
    allowance = config["allowance"]
    assert allowance["full_generations"] == 0
    assert allowance["initial_full_audits"] == 0
    assert allowance["targeted_repair_cycles"] == 0
    assert allowance["additional_full_audits"] == 0
    assert allowance["second_full_regeneration_allowed"] is False
    assert allowance["critic_audits_authorised"] == 3
    assert allowance["primary_critic_audits"] == 1
    assert allowance["diagnostic_critic_audits"] == 2
    assert allowance["retries_authorised"] == 0
    assert allowance["legal_calls_authorised"] == 0
    authorisation = config["live_authorisation"]
    assert authorisation["phase"] == "5.19"
    assert authorisation["additional_cap_usd"] == 3.0
    assert authorisation["approved_project_budget_usd"] == 24.0
    assert authorisation["prior_total_spent_usd"] == 15.099945
    assert authorisation["overall_remaining_usd"] == 8.900055
    assert authorisation["critic_calls_authorised"] == 3
    assert authorisation["legal_calls_authorised"] == 0
    assert authorisation["full_regenerations_authorised"] == 0
    assert authorisation["repair_cycles_authorised"] == 0
    assert authorisation["additional_audits_authorised"] == 0
    assert authorisation["retries_authorised"] == 0
    assert authorisation["external_writes"] == 0
    assert authorisation["publication"] == "not_allowed"
    assert authorisation["provisioning"] == "not_allowed"
    assert authorisation["unused_cap_remains_in_general_budget"] is True
    neutralisation = _read(NEUTRALIZATION)
    assert neutralisation["archived_historical_config"]["sha256"] == _sha(
        ARCHIVE / "controlled-live-config-v1.5.0.json"
    )
    assert neutralisation["validation"]["ok"] is True
    assert neutralisation["effective_permissions"]["critic_calls"] == 3


def test_effective_config_validates_and_stale_allowance_is_rejected() -> None:
    inputs = sbl.load_live_inputs()
    config = inputs["config"]
    assert config["live_config_version"] == "1.6.0"
    assert _validate(config, inputs) == []
    archived = _read(ARCHIVE / "controlled-live-config-v1.5.0.json")
    assert _validate(archived, inputs) == []
    # The offline Scenario B demonstration stays pinned to the historical config and
    # therefore cannot pick up Phase 5.19 live permissions accidentally.
    offline = sb.load_scenario_b()
    assert offline["live_config"]["live_config_version"] == "1.5.0"
    # Re-introducing a stale Phase 5.12C allowance must invalidate the effective config.
    stale = copy.deepcopy(config)
    stale["allowance"]["full_generations"] = 1
    errors = _validate(stale, inputs)
    assert any("three Phase 5.19 Critic audits" in error for error in errors)
    stale_repair = copy.deepcopy(config)
    stale_repair["allowance"]["targeted_repair_cycles"] = 2
    assert any(
        "three Phase 5.19 Critic audits" in error
        for error in _validate(stale_repair, inputs)
    )


def test_preflight_preassigned_group_roles_and_parent_separation() -> None:
    preflight = _read(PREFLIGHT)
    assert preflight["ready_for_live"] is True
    assert preflight["paid_calls_made_by_preflight"] == 0
    assert preflight["network_calls_made_by_preflight"] == 0
    assert preflight["phase"] == "5.19"
    assert preflight["revision"] == 8
    assert preflight["document_revision_field"] == 7
    assert preflight["candidate"]["document_sha256"] == (
        "58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d"
    )
    plan = preflight["audit_plan"]
    assert plan["audit_group_id"] == preflight["audit_group_id"]
    assert plan["audit_group_id"] == "audit-group-44cf6f11bc2ee5c4"
    assert plan["primary_audit_ordinal"] == 1
    assert plan["diagnostic_audit_ordinals"] == [2, 3]
    assert plan["preassigned_before_any_paid_call"] is True
    assert plan["roles_pre_assigned"] == [
        {"audit_ordinal": 1, "role": "primary"},
        {"audit_ordinal": 2, "role": "diagnostic"},
        {"audit_ordinal": 3, "role": "diagnostic"},
    ]
    assert plan["parent_primary_verdict_entry_id"] == (
        "0016-audit-0f797511301e994b"
    )
    assert plan["parent_document_text_source_entry_id"] == (
        "0020-audit-0f797511301e994b"
    )
    separation = preflight["parent"]["separation"]
    assert separation["primary_verdict"]["audit_entry_id"] == (
        "0016-audit-0f797511301e994b"
    )
    assert separation["primary_verdict"]["audit_role"] == "primary"
    assert separation["document_text_source"]["audit_entry_id"] == (
        "0020-audit-0f797511301e994b"
    )
    assert separation["document_text_source"]["audit_role"] == "diagnostic"
    assert separation["parent_audit_inputs_byte_identical"] is True
    assert separation["parent_audit_input_hashes_equal"] is True
    assert separation["parent_audit_documents_equal"] is True
    assert separation["common_input_document_sha256"] == (
        "383c2853c3c8024d84984b3c5ea207d8960a93833089c1cd93f900a37d928b98"
    )
    assert separation["common_document_sha256"] == (
        "e58e16c7324eb51ce7f8b25f2dcd4197334659a5cbda8ee044c52a86dbf0b142"
    )
    assert separation["matches_declared_parent_input"] is True
    assert separation["matches_declared_parent_document"] is True
    assert preflight["open_clarifications"] == []
    assert preflight["cf_01_cf_02_resolution"]["resolution_confirmed"] is True
    assert preflight["cf_01_cf_02_resolution"]["all_reproduced"] is True
    assert preflight["cf_01_cf_02_resolution"]["candidate_resolution"][
        "all_resolved"
    ] is True
    records = {
        record["audit_entry_id"]: record
        for record in trail.list_audit_records(AUDIT_ROOT)
    }
    input_hashes = {
        records[entry]["input_document_sha256"]
        for entry in (
            "0016-audit-0f797511301e994b",
            "0018-audit-0f797511301e994b",
            "0020-audit-0f797511301e994b",
        )
    }
    assert input_hashes == {
        "383c2853c3c8024d84984b3c5ea207d8960a93833089c1cd93f900a37d928b98"
    }


def test_budget_authorisation_is_append_only_and_spend_checked() -> None:
    ledger = _read(BUDGET_LEDGER)
    baseline = _read(BASELINE)
    authorisations = [
        item
        for item in ledger["phase_authorisations"]
        if item["phase"] == "5.19"
    ]
    assert len(authorisations) == 1
    entry = authorisations[0]
    assert entry["authorisation_id"] == (
        "SCENARIO-B-PHASE519-REV8-THREE-CRITIC-AUDITS"
    )
    assert entry["additional_cap_usd"] == 3.0
    assert entry["critic_calls_authorised"] == 3
    assert entry["primary_audits"] == 1
    assert entry["diagnostic_audits"] == 2
    assert entry["approved_project_budget_usd"] == 24.0
    assert entry["prior_total_spent_usd"] == 15.099945
    assert entry["overall_remaining_before_usd"] == 8.900055
    assert entry["projected_worst_case_total_usd"] == 0.822111
    assert entry["fits_phase_cap"] is True
    assert entry["fits_overall_budget"] is True
    assert entry["unused_cap_remains_in_general_budget"] is True
    assert entry["retries_authorised"] == 0
    assert entry["legal_calls_authorised"] == 0
    # Every prior attempt row is byte-preserved.
    prior_attempts = baseline["budget_prior"]["attempts"]
    assert len(prior_attempts) == 11
    assert ledger["attempts"][: len(prior_attempts)] == prior_attempts
    assert ledger["phase_authorisations"][:1] == baseline["budget_prior"][
        "phase_authorisations"
    ]
    phase_attempts = [
        item for item in ledger["attempts"] if item.get("phase") == "5.19"
    ]
    assert len(phase_attempts) == 3
    assert [item["audit_role"] for item in phase_attempts] == [
        "primary",
        "diagnostic",
        "diagnostic",
    ]
    spent = round(sum(item["spent_usd"] for item in phase_attempts), 6)
    assert spent == 0.087022
    assert round(ledger["total_approved_spent_usd"], 6) == 15.186967
    assert round(ledger["total_approved_remaining_usd"], 6) == 8.813033
    assert round(ledger["spent_usd"], 6) == 1.42757
    assert round(ledger["cap_usd"], 6) == 5.0
    assert ledger["cap_usd"] == 5.0
    assert round(ledger["remaining_usd"], 6) == 3.57243
    assert ledger["approved_budget_usd"] == 24.0
    assert round(
        ledger["approved_budget_usd"] - ledger["total_approved_spent_usd"], 6
    ) == round(ledger["total_approved_remaining_usd"], 6)
    authorisation = _read(AUTHORIZATION)
    assert authorisation["all_spend_checks_ok"] is True
    assert all(authorisation["spend_checks"].values())
    assert authorisation["ledger_attempts_count_after"] == 11


def test_effective_config_archive_preserves_prior_bytes() -> None:
    archived = ARCHIVE / "controlled-live-config-v1.5.0.json"
    assert archived.is_file()
    assert _sha(archived) == "3d4824a69679741e67a44b372f9a532ae982d3805679b00c1accfd91094b484f"
    neutralisation = _read(NEUTRALIZATION)
    assert neutralisation["archived_config_was_preexisting"] is True
    assert neutralisation["historical_config_version"] == "1.5.0"
    assert neutralisation["effective_config_version"] == "1.6.0"
    assert neutralisation["excluded_stale_permissions"][
        "phase_5_12C_effective"
    ] is False
    assert neutralisation["history_preserved"] is True
