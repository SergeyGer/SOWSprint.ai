"""Phase 5.20A configuration, refusal, budget, preflight and request verification."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

from sowsprint.review import scenario_b_revision9 as r9
from sowsprint.review import scenario_b_revision9_preflight as preflight_mod

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"
CONFIG = FIXTURES / "controlled-live-config-v1.8.0-pending.json"
CONFIG_V17 = FIXTURES / "controlled-live-config-v1.7.0-pending.json"
ACTIVE_CONFIG = FIXTURES / "controlled-live-config.json"
AUTH = DOCS / "phase5.20a-authorization-pending.json"
REFUSAL = DOCS / "phase5.20a-v1.7-refusal.json"
BUDGET = DOCS / "phase5.20a-budget.json"
PREFLIGHT = DOCS / "phase5.20a-preflight.json"
LIVE_REFUSAL = DOCS / "phase5.20a-live-refusal.json"
CHECKS = DOCS / "phase5.20a-checks.json"
HISTORICAL = DOCS / "phase5.20a-historical-invariants.json"
HISTORICAL_REPRO = DOCS / "phase5.20a-historical-repro.json"
OWNER = DOCS / "phase5.20a-owner-decisions.json"
CLARIFICATIONS = DOCS / "phase5.20a-clarification-provenance.json"
CANDIDATE = DOCS / "phase5.20a-revision-9-candidate.json"
EVIDENCE = DOCS / "phase5.20a-evidence.txt"
LEDGER = DOCS / "phase5.12b-budget.json"
REQUEST = DOCS / "phase5.20a-critic-request.json"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _canonical(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


def _inputs():
    return {
        "config": _read(CONFIG),
        "authorization": _read(AUTH),
        "ledger": _read(LEDGER),
        "candidate": _read(CANDIDATE),
        "candidate_document_sha256": _read(CANDIDATE)["document_sha256"],
        "evidence_sha256": _sha(EVIDENCE),
        "expected_audit_group_id": _read(CONFIG)["live_authorisation"]["audit_group_id"],
        "checks": _read(CHECKS),
        "historical": _read(HISTORICAL),
        "refusal_record": _read(REFUSAL),
        "request_check": r9.check_request_content(_read(REQUEST)["request"]),
        "clarification_provenance": _read(CLARIFICATIONS),
        "projected_worst_case_total_usd": _read(AUTH)["projected_worst_case_total_usd"],
        "projected_worst_case_per_call_usd": _read(AUTH)[
            "projected_worst_case_per_call_usd"
        ],
        "shown_digest": _read(CANDIDATE)["document_sha256"],
    }


def _evaluate(**overrides):
    inputs = _inputs()
    inputs.update(overrides)
    return preflight_mod.evaluate_preflight(**inputs)


def test_v180_config_is_pending_zero_call_and_not_inherited() -> None:
    config = _read(CONFIG)
    assert config["live_config_version"] == "1.8.0"
    assert config["previous_live_config_version"] == "1.6.0"
    assert config["inactive_pending_config_versions"] == ["1.7.0"]
    assert config["superseded_pending_config_version"] == "1.7.0"
    assert config["stale_phase_5_12c_permissions_excluded"] is True
    assert config["allowance"]["critic_audits_authorised"] == 0
    assert config["allowance"]["primary_critic_audits"] == 0
    assert config["allowance"]["diagnostic_critic_audits"] == 0
    assert config["allowance"]["proposed_critic_audits"] == 3
    assert config["allowance"]["proposed_primary_critic_audits"] == 1
    assert config["allowance"]["proposed_diagnostic_critic_audits"] == 2
    for key in (
        "full_generations",
        "full_regenerations_authorised",
        "initial_full_audits",
        "targeted_repair_cycles",
        "additional_full_audits",
        "additional_audits_after_this_phase",
        "retries_authorised",
        "legal_calls_authorised",
        "token_limit_increases_authorised",
    ):
        assert config["allowance"][key] == 0
    live = config["live_authorisation"]
    assert live["authorisation_id"] == preflight_mod.AUTHORISATION_ID
    assert live["authorisation_status"] == "PENDING_OWNER_AUTHORIZATION"
    assert live["authorised"] is False
    assert live["pending_owner_decision"] is True
    assert live["critic_calls_authorised"] == 0
    assert live["planned_critic_calls"] == 3
    assert live["additional_cap_usd"] == 3.0
    assert live["no_budget_increase"] is True
    assert live["carry_over_assumptions"] is False
    assert live["no_inherited_permissions"] is True
    for key in (
        "legal_calls_authorised",
        "full_regenerations_authorised",
        "repair_cycles_authorised",
        "additional_audits_authorised",
        "retries_authorised",
        "token_limit_increases_authorised",
    ):
        assert live[key] == 0
    assert live["external_calls"] == 0
    assert live["external_read_calls"] == 0
    assert live["external_writes"] == 0
    assert live["publication"] == "not_allowed"
    assert live["provisioning"] == "not_allowed"
    assert config["guards"]["authorization_pending_blocks_paid_calls"] is True
    assert config["guards"]["v1_7_refusal_enforced"] is True
    assert config["guards"]["revision_9_candidate_only"] is True
    historical = {
        item.get("authorisation_id"): item for item in config["historical_authorisations"]
    }
    refused = historical["SCENARIO-B-PHASE519-CORRECTION-REV8-THREE-CRITIC-AUDITS"]
    assert refused["status"] == "owner_declined_not_authorized"
    assert refused["effective"] is False
    assert refused["spent_usd"] == 0.0
    assert refused["critic_calls_authorised"] == 0
    assert refused["document_sha256"] == (
        "c64efa0b59f360b724bc4b8acaf1d2b1e926a024cf38a02c099369dcd5f71023"
    )
    assert refused["audit_group_id"] == "audit-group-106519d226d4b31c"
    assert config["revision_9"]["document_sha256"] == _read(CANDIDATE)["document_sha256"]
    assert config["revision_9"]["evidence"]["sha256"] == _sha(EVIDENCE)
    assert config["revision_9"]["candidate"]["sha256"] == _sha(CANDIDATE)
    assert config["revision_9"]["parent"]["snapshot_digest"] == (
        "44cf6f11bc2ee5c4dd9132e02ae117f282eb7970d99b55a0983620fd4d268ff1"
    )
    assert config["revision_9"]["parent"]["primary_audit_entry_id"] == (
        "0022-audit-f2d51a2ab527fc2d"
    )
    assert config["revision_9"]["no_paid_calls_authorised"] is True
    assert "b28_correction" not in config


def test_v17_refusal_budget_and_ledger_are_zero_spend_and_unchanged() -> None:
    refusal = _read(REFUSAL)
    assert refusal["record_type"] == "separate_refusal_record"
    assert refusal["decision"] == "OWNER_DECLINED"
    assert refusal["document_sha256"] == (
        "c64efa0b59f360b724bc4b8acaf1d2b1e926a024cf38a02c099369dcd5f71023"
    )
    assert refusal["audit_group_id"] == "audit-group-106519d226d4b31c"
    assert refusal["critic_calls_authorised"] == 0
    assert refusal["calls_made"] == 0
    assert refusal["spent_usd"] == 0.0
    assert refusal["audit_trail_entries_added"] == 0
    assert refusal["live_revision_rows_added"] == 0
    assert refusal["historical_pending_record_preserved"] is True
    assert refusal["budget_ledger_modified"] is False
    budget = _read(BUDGET)
    assert budget["approved_budget_usd"] == 24.0
    assert budget["total_approved_spent_usd"] == 15.186967
    assert budget["total_approved_remaining_usd"] == 8.813033
    assert budget["remaining_verified_arithmetic"] == 8.813033
    assert budget["allowed_additional_now_usd"] == 0.0
    assert budget["phase_5_20a"]["spent_usd"] == 0.0
    assert budget["phase_5_20a"]["paid_calls"] == 0
    assert budget["v1_7_corrected_revision_8_refusal"]["spent_usd"] == 0.0
    assert budget["v1_7_corrected_revision_8_refusal"]["critic_calls_authorised"] == 0
    provisional = budget["phase_5_20b_provisional"]
    assert provisional["authorised"] is False
    assert provisional["provisional_cap_usd"] == 3.0
    assert provisional["spent_usd"] == 0.0
    assert provisional["critic_calls_authorised"] == 0
    assert provisional["projected_worst_case_total_usd"] <= 3.0
    assert budget["ledger"]["attempts_count"] == 14
    assert budget["ledger"]["phase_authorisations_count"] == 2
    assert budget["ledger"]["unchanged"] is True
    assert budget["ledger"]["new_records_appended"] == 0
    # The 5.20A budget artifact's historical ledger snapshot binds to the repro baseline.
    historical_budget = _read(HISTORICAL_REPRO)["comparison"]["before"]["budget"]
    assert budget["ledger"]["sha256"] == historical_budget["sha256"]
    # The current ledger is append-only: Phase 5.20B added Attempt 01 (zero-spend
    # technical stop) and Attempt 02's three paid audits after the preserved 14 attempts
    # and 2 historical phase authorisations.
    ledger = _read(LEDGER)
    assert len(ledger["attempts"]) == 18
    assert len(ledger["phase_authorisations"]) == 3
    assert _canonical(ledger["attempts"][:14]) == historical_budget["attempts_sha256"]
    assert _canonical(ledger["phase_authorisations"][:2]) == historical_budget[
        "phase_authorisations_sha256"
    ]
    assert ledger["attempts"][14]["phase"] == "5.20B"
    assert ledger["attempts"][14]["calls"] == []
    assert ledger["attempts"][14]["spent_usd"] == 0.0
    assert ledger["attempts"][14]["result_summary"]["audit_execution_status"] == "ERROR"
    assert all(
        item.get("attempt_authorization_id")
        == "SCENARIO-B-PHASE520B-REV9A1-ATTEMPT-02"
        for item in ledger["attempts"][15:]
    )
    assert ledger["phase_authorisations"][2]["phase"] == "5.20B"
    # v1.6.0 active and archived plus pending v1.7.0 are preserved.
    historical = _read(HISTORICAL_REPRO)["comparison"]["before"]["configs"]
    assert _sha(ACTIVE_CONFIG) == historical["active_v1.6.0"]["sha256"]
    assert _sha(CONFIG_V17) == historical["pending_v1.7.0"]["sha256"]


def test_authorization_pending_owner_decisions_and_bindings() -> None:
    auth = _read(AUTH)
    assert auth["authorisation_id"] == preflight_mod.AUTHORISATION_ID
    assert auth["authorisation_status"] == "PENDING_OWNER_AUTHORIZATION"
    assert auth["authorised"] is False
    assert auth["authorization_record_is_an_authorization"] is False
    assert auth["critic_calls_authorised"] == 0
    assert auth["planned_critic_calls"] == 3
    assert auth["additional_cap_usd"] == 3.0
    assert auth["spent_usd"] == 0.0
    assert auth["unspent"] is True
    assert auth["no_inherited_permissions"] is True
    assert auth["projected_worst_case_total_usd"] <= 3.0
    assert auth["candidate_binding"]["sha256"] == _sha(CANDIDATE)
    assert auth["evidence_binding"]["sha256"] == _sha(EVIDENCE)
    assert auth["owner_decision_record_binding"]["sha256"] == _sha(OWNER)
    assert auth["owner_decisions_required"][0]["status"] == "PENDING"
    decisions = _read(OWNER)
    assert decisions["record_version"] == "5.20A-1"
    assert decisions["synthetic"] is True
    assert decisions["is_real_approval"] is False
    by_id = {item["id"]: item for item in decisions["owner_decisions"]}
    assert set(by_id) == {"OD-1", "OD-2", "OD-3", "OD-4"}
    assert by_id["OD-1"]["paid_reaudit_of_corrected_revision_8_authorised"] is False
    assert by_id["OD-2"]["status"] == "APPLIED_IN_REVISION_9"
    assert by_id["OD-2"]["approved_answer_text"] == r9.OD2_ANSWER
    assert by_id["OD-2"]["control_example"]["additional_invoice_usd"] == 43666.67
    assert by_id["OD-3"]["status"] == "APPLIED_IN_REVISION_9"
    assert by_id["OD-3"]["exact_clause_15_1_text"] == r9.OD3_TEXT
    assert by_id["OD-3"]["finding_id"] == "REV8-FINDING-02"
    assert by_id["OD-4"]["applied_revision"] == 9
    assert by_id["OD-4"]["no_customer_contact"] is True
    assert decisions["budget"]["phase_5_20a_spent_usd"] == 0.0
    assert decisions["budget"]["phase_5_20b_authorised"] is False


def test_prepared_preflight_is_blocked_only_by_pending_authorization() -> None:
    preflight = _read(PREFLIGHT)
    assert preflight["ready_for_live"] is False
    assert preflight["blocked"] is True
    assert preflight["blocker_codes"] == ["AUTHORIZATION_PENDING"]
    assert preflight["checks"]["config_is_v1_8_0"] is True
    assert preflight["checks"]["authorization_present"] is True
    assert preflight["checks"]["authorization_effective"] is False
    assert preflight["checks"]["authorization_matches_sha"] is True
    assert preflight["checks"]["authorization_matches_group"] is True
    assert preflight["checks"]["config_document_pin_matches"] is True
    assert preflight["checks"]["config_evidence_pin_matches"] is True
    assert preflight["checks"]["fits_phase_cap"] is True
    assert preflight["checks"]["no_stale_evidence"] is True
    assert preflight["checks"]["critic_request_ok"] is True
    assert preflight["checks"]["clarification_provenance_ok"] is True
    assert preflight["checks"]["historical_invariants_ok"] is True
    assert preflight["checks"]["v17_refusal_ok"] is True
    assert preflight["checks"]["candidate_revision_9"] is True
    assert preflight["checks"]["parent_binding_44cf6f11_0022"] is True
    assert preflight["checks"]["budget_totals_unchanged"] is True
    assert preflight["checks"]["ledger_attempts_count"] == 14
    assert preflight["checks"]["ledger_phase_authorisations_count"] == 2
    assert preflight["checks"]["projected_worst_case_total_usd"] <= 3.0
    assert preflight["checks"]["config_zero_other_permissions"] is True
    assert preflight["checks"]["authorization_zero_inherited_permissions"] is True
    assert preflight["checks"]["config_roles_preassigned"] is True
    assert preflight["audit_plan"]["roles_pre_assigned"] == [
        {"audit_ordinal": 1, "role": "primary"},
        {"audit_ordinal": 2, "role": "diagnostic"},
        {"audit_ordinal": 3, "role": "diagnostic"},
    ]
    assert preflight["paid_calls_made_by_preflight"] == 0
    assert preflight["network_calls_made_by_preflight"] == 0


def test_preflight_negative_cases_block() -> None:
    # Stale v1.6.0 or refused v1.7.0 config.
    for stale in (_read(ACTIVE_CONFIG), _read(CONFIG_V17)):
        result = _evaluate(config=stale)
        assert "STALE_CONFIG_EFFECTIVE" in result["blocker_codes"]
    # Missing and pending authorization.
    assert "AUTHORIZATION_MISSING" in _evaluate(authorization=None)["blocker_codes"]
    assert "AUTHORIZATION_PENDING" in _evaluate()["blocker_codes"]
    # Displayed digest and authorization SHA mismatch.
    assert "DIGEST_MISMATCH" in _evaluate(shown_digest="0" * 64)["blocker_codes"]
    auth = copy.deepcopy(_read(AUTH))
    auth["document_sha256"] = "f" * 64
    assert "AUTHORIZATION_SHA_MISMATCH" in _evaluate(authorization=auth)["blocker_codes"]
    # Group mismatch.
    auth = copy.deepcopy(_read(AUTH))
    auth["audit_plan"]["audit_group_id"] = "audit-group-wrong"
    assert "AUTHORIZATION_GROUP_MISMATCH" in _evaluate(authorization=auth)["blocker_codes"]
    # Cap exceed.
    assert "CAP_EXCEEDED" in _evaluate(projected_worst_case_total_usd=3.01)[
        "blocker_codes"
    ]
    # Stale evidence and evidence digest mismatch.
    checks = copy.deepcopy(_read(CHECKS))
    checks["revision_9"]["stale_evidence_findings"] = [
        {"phrase": "No other trigger releases payment", "occurrences": 1}
    ]
    assert "STALE_EVIDENCE" in _evaluate(checks=checks)["blocker_codes"]
    assert "DIGEST_MISMATCH" in _evaluate(evidence_sha256="0" * 64)["blocker_codes"]
    # Missing v1.7 refusal record.
    assert "V17_REFUSAL_MISSING" in _evaluate(refusal_record=None)["blocker_codes"]
    # Request with stale wording.
    request_check = copy.deepcopy(_inputs()["request_check"])
    request_check["ok"] = False
    request_check["stale_findings"] = [{"phrase": "No other trigger releases payment"}]
    assert "STALE_REQUEST" in _evaluate(request_check=request_check)["blocker_codes"]
    # Config that pretends to authorize calls while pending.
    config = copy.deepcopy(_read(CONFIG))
    config["live_authorisation"]["critic_calls_authorised"] = 3
    assert "UNAUTHORIZED_CALLS" in _evaluate(config=config)["blocker_codes"]
    # Historical invariant failure.
    assert "HISTORICAL_INVARIANT_CHANGED" in _evaluate(historical={"ok": False})[
        "blocker_codes"
    ]


def test_live_path_refuses_and_live_refusal_record_is_zero_call() -> None:
    preflight = _read(PREFLIGHT)
    with pytest.raises(preflight_mod.LiveCallRefused):
        preflight_mod.assert_live_allowed(preflight)
    refusal = _read(LIVE_REFUSAL)
    assert refusal["live_path"] == "--live"
    assert refusal["refused"] is True
    assert refusal["ready_for_live"] is False
    assert refusal["blocker_codes"] == ["AUTHORIZATION_PENDING"]
    assert refusal["paid_calls_made"] == 0
    assert refusal["network_calls_made"] == 0
    assert refusal["audit_trail_entries_added"] == 0
    assert refusal["live_store_revision_rows_added"] == 0
    assert refusal["exception"] == "live paid-audit path refused: AUTHORIZATION_PENDING"


def test_request_artifact_binds_updated_evidence_and_no_stale_wording() -> None:
    request = _read(REQUEST)
    assert request["checks"]["ok"] is True
    assert request["stale_commercial_formulations"] == []
    assert request["evidence_binding"]["sha256"] == _sha(EVIDENCE)
    assert request["candidate_binding"]["sha256"] == _sha(CANDIDATE)
    assert request["config_binding"]["sha256"] == _sha(CONFIG)
    assert request["critic_request_sha256"] == r9.canonical_sha(request["request"])
    messages = request["request"]["messages"]
    assert len(messages) == 3
    text = "\n".join(str(item["content"]) for item in messages)
    for phrase in r9.STALE_COMMERCIAL_FORMULATIONS:
        assert phrase not in text
    assert r9.OD3_TEXT in text
    assert "B10 to B12 were first applied in Revision 5" in text
    assert request["updated_evidence_contains"] == {
        "od2_ordinary_scope": True,
        "od2_termination_exception": True,
        "od3_cure_period": True,
        "b28_b10_b12_revision_5": True,
    }
    assert request["estimated"]["worst_case_total_usd"] <= 3.0
    assert request["no_paid_calls"] is True
    assert request["no_external_calls"] is True
    # The historical captures are green.
    assert _read(HISTORICAL)["ok"] is True
    assert _read(HISTORICAL_REPRO)["ok"] is True
