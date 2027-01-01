"""Phase 5.19 correction configuration, pending budget and preflight blockers."""

from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from sowsprint.review import scenario_b_b28 as b28
from sowsprint.review import scenario_b_correction_preflight as gate
from sowsprint.review.scenario_b_fixtures import canonical_digest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"
ARCHIVE = FIXTURES / "archive"
ACTIVE_CONFIG = FIXTURES / "controlled-live-config.json"
ARCHIVED_V160 = ARCHIVE / "controlled-live-config-v1.6.0.json"
PENDING_CONFIG = FIXTURES / "controlled-live-config-v1.7.0-pending.json"
AUTHORIZATION = DOCS / "phase5.19-correction-authorization-pending.json"
BUDGET = DOCS / "phase5.19-correction-budget.json"
PREFLIGHT = DOCS / "phase5.19-correction-preflight.json"
REFUSAL = DOCS / "phase5.19-correction-live-refusal.json"
OWNER = DOCS / "phase5.19-correction-owner-decisions.json"
REPORT = DOCS / "phase5.19-correction-report.md"
LEDGER = DOCS / "phase5.12b-budget.json"
BASELINE = DOCS / "phase5.19-correction-historical-baseline.json"
PROTECTED = DOCS / "phase5.19-protected-baseline.json"
CANDIDATE = DOCS / "phase5.19-correction-revision-8-candidate.json"
EVIDENCE = DOCS / "phase5.19-correction-evidence.txt"
CLI = ROOT / "scripts" / "phase519_correction_preflight.py"
CORRECTED_SHA = (
    "c64efa0b59f360b724bc4b8acaf1d2b1e926a024cf38a02c099369dcd5f71023"
)
OLD_SHA = "58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d"
GROUP = "audit-group-106519d226d4b31c"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _canonical(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


def _inputs() -> dict:
    config = _read(PENDING_CONFIG)
    authorization = _read(AUTHORIZATION)
    ledger = _read(LEDGER)
    candidate = _read(CANDIDATE)
    evidence = EVIDENCE.read_text(encoding="utf-8")
    evidence_check = b28.check_b28_history(candidate["document"], evidence_text=evidence)
    b28_check = b28.check_b28_history(
        candidate["document"],
        artifact=candidate,
        pdf_text=candidate["pdf"]["text"],
        evidence_text=evidence,
    )
    return {
        "config": config,
        "authorization": authorization,
        "ledger": ledger,
        "candidate": candidate,
        "evidence_check": evidence_check,
        "b28_check": b28_check,
    }


def _evaluate(inputs: dict, **overrides) -> dict:
    config = inputs["config"]
    candidate = inputs["candidate"]
    arguments = {
        "config": config,
        "authorization": inputs["authorization"],
        "ledger": inputs["ledger"],
        "candidate": candidate,
        "candidate_document_sha256": canonical_digest(candidate["document"]),
        "candidate_file_sha256": _sha(CANDIDATE),
        "corrected_evidence_sha256": _sha(EVIDENCE),
        "corrected_evidence_check": inputs["evidence_check"],
        "b28_check": inputs["b28_check"],
        "projected_worst_case_total_usd": 0.822111,
        "projected_worst_case_per_call_usd": 0.274037,
        "audit_group_id": GROUP,
        "shown_digest": CORRECTED_SHA,
        "historical_invariants_ok": True,
        "expected_audit_group_id": GROUP,
    }
    arguments.update(overrides)
    return gate.evaluate_preflight(**arguments)


def test_separate_pending_v170_config_and_preserved_v160_archive() -> None:
    active = _read(ACTIVE_CONFIG)
    archived = _read(ARCHIVED_V160)
    config = _read(PENDING_CONFIG)
    assert active["live_config_version"] == "1.6.0"
    assert archived == active
    assert _sha(ARCHIVED_V160) == _sha(ACTIVE_CONFIG)
    protected = _read(PROTECTED)["historical_documents"]
    assert protected["docs/fin-509/scenario-b/controlled-live-config.json"] == _sha(
        ACTIVE_CONFIG
    )

    assert config["live_config_version"] == "1.7.0"
    assert config["previous_live_config_version"] == "1.6.0"
    assert config["stale_phase_5_12c_permissions_excluded"] is True
    historical = config["historical_authorisations"]
    stale = next(item for item in historical if item["phase"] == "5.12C")
    assert stale["effective"] is False
    assert stale["status"] == "historical_superseded"
    old_phase = next(item for item in historical if item["phase"] == "5.19")
    assert old_phase["effective"] is False
    assert old_phase["document_sha256"] == OLD_SHA
    assert old_phase["spent_usd"] == 0.087022
    assert old_phase["archive"]["sha256"] == _sha(ARCHIVED_V160)

    authorization = config["live_authorisation"]
    assert authorization["phase"] == "5.19-correction"
    assert authorization["authorisation_id"] == gate.AUTHORISATION_ID
    assert authorization["authorisation_status"] == "PENDING_OWNER_AUTHORIZATION"
    assert authorization["authorised"] is False
    assert authorization["authorised_by"] is None
    assert authorization["pending_owner_decision"] is True
    assert authorization["critic_calls_authorised"] == 0
    assert authorization["planned_critic_calls"] == 3
    assert authorization["primary_audits"] == 1
    assert authorization["diagnostic_audits"] == 2
    assert authorization["additional_cap_usd"] == 3.0
    assert authorization["approved_project_budget_usd"] == 24.0
    assert authorization["prior_total_spent_usd"] == 15.186967
    assert authorization["overall_remaining_usd"] == 8.813033
    assert authorization["document_sha256"] == CORRECTED_SHA
    assert authorization["old_document_sha256"] == OLD_SHA
    assert authorization["audit_group_id"] == GROUP
    assert authorization["audit_plan"]["roles_pre_assigned"] == [
        {"audit_ordinal": 1, "role": "primary"},
        {"audit_ordinal": 2, "role": "diagnostic"},
        {"audit_ordinal": 3, "role": "diagnostic"},
    ]
    assert authorization["blueprint_version"] == "1.4.0"
    assert authorization["blueprint_sha256"] == (
        "02de7ade8a5bc250c18bba5dc72cf9267f540e6fc8ac1ee3771765500f5b3478"
    )
    assert authorization["commercial_record"] == "5.18A-1"
    for key in (
        "legal_calls_authorised",
        "full_regenerations_authorised",
        "repair_cycles_authorised",
        "additional_audits_authorised",
        "retries_authorised",
        "token_limit_increases_authorised",
        "external_calls",
        "external_read_calls",
        "external_writes",
        "integration_calls_authorised",
    ):
        assert authorization[key] == 0
    assert authorization["dry_run_integrations"] is True
    assert authorization["publication"] == "not_allowed"
    assert authorization["provisioning"] == "not_allowed"
    assert authorization["no_budget_increase"] is True
    assert authorization["carry_over_assumptions"] is False
    assert config["allowance"]["critic_audits_authorised"] == 0
    assert config["allowance"]["full_generations"] == 0
    assert config["allowance"]["targeted_repair_cycles"] == 0
    assert config["allowance"]["legal_calls_authorised"] == 0
    assert config["guards"]["authorization_pending_blocks_paid_calls"] is True
    assert config["b28_correction"]["document_sha256"] == CORRECTED_SHA
    assert config["b28_correction"]["old_document_sha256"] == OLD_SHA
    assert config["b28_correction"]["corrected_evidence"]["sha256"] == _sha(EVIDENCE)
    assert config["run"]["live_row_insertion_allowed"] is False
    assert _sha(PENDING_CONFIG) != _sha(ACTIVE_CONFIG)


def test_pending_budget_ledger_is_append_only_and_unspent() -> None:
    ledger = _read(LEDGER)
    baseline = _read(BASELINE)
    budget = _read(BUDGET)
    assert len(ledger["attempts"]) == 18
    # The historical 14 attempts stay byte-identical; Phase 5.20B appended Attempt 01
    # (zero-spend technical stop) and Attempt 02's three paid audits after them.
    assert _canonical(ledger["attempts"][:14]) == baseline["budget_attempts_sha256"]
    appended = ledger["attempts"][14]
    assert appended["phase"] == "5.20B"
    assert appended["calls"] == []
    assert appended["spent_usd"] == 0.0
    assert appended["result_summary"]["audit_execution_status"] == "ERROR"
    assert [item["spent_usd"] for item in ledger["attempts"][15:]] == [
        0.067367,
        0.009913,
        0.012083,
    ]
    assert all(
        item.get("attempt_authorization_id")
        == "SCENARIO-B-PHASE520B-REV9A1-ATTEMPT-02"
        for item in ledger["attempts"][15:]
    )
    assert ledger["total_approved_spent_usd"] == 15.27633
    assert ledger["total_approved_remaining_usd"] == 8.72367
    assert ledger["approved_budget_usd"] == 24.0
    assert ledger["spent_usd"] == 1.516933
    assert ledger["remaining_usd"] == 3.483067
    assert len(ledger["phase_authorisations"]) == 3
    assert _canonical(ledger["phase_authorisations"][:1]) == baseline[
        "budget_phase_auth_sha256"
    ]
    appended_auth = ledger["phase_authorisations"][2]
    assert appended_auth["phase"] == "5.20B"
    assert appended_auth["authorised"] is True
    assert appended_auth["additional_cap_usd"] == 3.0
    pending = [item for item in ledger["phase_authorisations"] if item["phase"] == "5.19-correction"]
    assert len(pending) == 1
    entry = pending[0]
    assert entry["authorisation_id"] == gate.AUTHORISATION_ID
    assert entry["status"] == "PENDING_OWNER_AUTHORIZATION"
    assert entry["authorised"] is False
    assert entry["authorised_by"] is None
    assert entry["additional_cap_usd"] == 3.0
    assert entry["projected_worst_case_total_usd"] == 0.822111
    assert entry["projected_worst_case_total_usd"] <= entry["additional_cap_usd"]
    assert entry["fits_phase_cap"] is True
    assert entry["fits_overall_budget"] is True
    assert entry["critic_calls_authorised"] == 0
    assert entry["planned_critic_calls"] == 3
    assert entry["document_sha256"] == CORRECTED_SHA
    assert entry["audit_group_id"] == GROUP
    assert entry["spent_usd"] == 0.0
    assert entry["unspent"] is True
    assert entry["no_budget_increase"] is True
    assert entry["carry_over_assumptions"] is False
    old_spend = round(
        sum(
            float(item.get("spent_usd") or 0)
            for item in ledger["attempts"]
            if item.get("phase") == "5.19"
        ),
        6,
    )
    assert old_spend == 0.087022
    assert budget["status"] == "PENDING_OWNER_AUTHORIZATION_UNSPENT"
    assert budget["old_phase_5_19"]["spent_usd"] == 0.087022
    assert budget["new_pending_request"]["fits_phase_cap"] is True
    assert budget["new_pending_request"]["unspent"] is True
    assert budget["new_pending_request"]["critic_calls_authorised"] == 0
    assert budget["budget_after_preparation"]["total_approved_spent_usd"] == 15.186967
    assert budget["budget_after_preparation"]["total_approved_remaining_usd"] == 8.813033
    assert budget["budget_after_preparation"]["pending_unspent_cap_usd"] == 3.0
    assert budget["budget_after_preparation"]["remaining_not_reduced_until_spent"] is True
    assert budget["ledger"]["prior_phase_authorisations_preserved"] is True
    assert budget["ledger"]["prior_attempts_preserved"] is True


def test_default_preflight_blocks_pending_authorization_and_changed_budget_baseline() -> None:
    inputs = _inputs()
    result = _evaluate(inputs)
    assert result["ready_for_live"] is False
    # Phase 5.20B Attempt 01 and Attempt 02 legitimately advanced the append-only ledger;
    # the preserved pending 5.19-correction baseline therefore also reports the mismatch.
    assert result["blocker_codes"] == [
        "AUTHORIZATION_PENDING",
        "BUDGET_BASELINE_MISMATCH",
    ]
    assert result["checks"]["b28_ok"] is True
    assert result["checks"]["corrected_evidence_ok"] is True
    assert result["checks"]["budget_totals_unchanged"] is False
    assert result["checks"]["ledger_old_phase519_spent_unchanged"] is True
    assert result["checks"]["projected_worst_case_total_usd"] == 0.822111
    assert result["paid_calls_made_by_preflight"] == 0
    assert result["network_calls_made_by_preflight"] == 0
    preflight = _read(PREFLIGHT)
    assert preflight["ready_for_live"] is False
    assert preflight["blocker_codes"] == ["AUTHORIZATION_PENDING"]
    assert preflight["paid_calls_made_by_preflight"] == 0
    assert preflight["network_calls_made_by_preflight"] == 0
    assert preflight["audit_group_id"] == GROUP
    assert preflight["candidate"]["document_sha256"] == CORRECTED_SHA
    assert preflight["projected_worst_case_total_usd"] == 0.822111
    assert preflight["budget"]["fits_phase_cap"] is True
    assert preflight["readiness_checks"]["stale_phase_512c_config_effective"] is False
    refusal = _read(REFUSAL)
    assert refusal["refused"] is True
    assert refusal["ready_for_live"] is False
    assert refusal["blocker_codes"] == ["AUTHORIZATION_PENDING"]
    assert refusal["paid_calls_made"] == 0
    assert refusal["network_calls_made"] == 0
    assert refusal["live_store_revision_rows_added"] == 0


def test_preflight_negative_stale_phase_512c_config_blocks() -> None:
    inputs = _inputs()
    stale = copy.deepcopy(inputs["config"])
    stale["live_config_version"] = "1.5.0"
    stale["stale_phase_5_12c_permissions_excluded"] = False
    stale["historical_authorisations"][0]["effective"] = True
    stale["allowance"]["full_generations"] = 1
    stale["allowance"]["targeted_repair_cycles"] = 2
    stale["guards"]["full_generation_disabled"] = False
    stale["guards"]["repair_disabled"] = False
    result = _evaluate(inputs, config=stale)
    assert "STALE_CONFIG_EFFECTIVE" in result["blocker_codes"]
    assert result["ready_for_live"] is False

    # The active historical v1.6.0 file is also not a valid corrected-audit config.
    result = _evaluate(inputs, config=_read(ACTIVE_CONFIG))
    assert "STALE_CONFIG_EFFECTIVE" in result["blocker_codes"]


def test_preflight_negative_authorization_missing_pending_and_mismatched_sha_or_group() -> None:
    inputs = _inputs()
    missing = _evaluate(inputs, authorization=None)
    assert "AUTHORIZATION_MISSING" in missing["blocker_codes"]

    pending = _evaluate(inputs)
    assert "AUTHORIZATION_PENDING" in pending["blocker_codes"]

    wrong_sha = copy.deepcopy(inputs["authorization"])
    wrong_sha["document_sha256"] = OLD_SHA
    result = _evaluate(inputs, authorization=wrong_sha)
    assert "AUTHORIZATION_SHA_MISMATCH" in result["blocker_codes"]

    wrong_group = copy.deepcopy(inputs["authorization"])
    wrong_group["audit_plan"]["audit_group_id"] = "audit-group-deadbeefdeadbeef"
    result = _evaluate(inputs, authorization=wrong_group)
    assert "AUTHORIZATION_GROUP_MISMATCH" in result["blocker_codes"]

    bad_roles = copy.deepcopy(inputs["authorization"])
    bad_roles["audit_plan"]["roles_pre_assigned"] = [
        {"audit_ordinal": 1, "role": "primary"},
        {"audit_ordinal": 2, "role": "primary"},
    ]
    result = _evaluate(inputs, authorization=bad_roles)
    assert "AUTHORIZATION_GROUP_MISMATCH" in result["blocker_codes"]


def test_preflight_negative_digest_mismatch_and_budget_cap_exceeded() -> None:
    inputs = _inputs()
    digest = _evaluate(inputs, shown_digest=OLD_SHA)
    assert "DIGEST_MISMATCH" in digest["blocker_codes"]

    exceeded = _evaluate(inputs, projected_worst_case_total_usd=3.5)
    assert "BUDGET_CAP_EXCEEDED" in exceeded["blocker_codes"]

    wrong_cap = copy.deepcopy(inputs["config"])
    wrong_cap["live_authorisation"]["additional_cap_usd"] = 4.0
    result = _evaluate(inputs, config=wrong_cap)
    assert "BUDGET_CAP_EXCEEDED" in result["blocker_codes"]

    # The historical active config has no pending/unspent corrected record and must block.
    result = _evaluate(inputs, config=_read(ACTIVE_CONFIG), ledger=_read(LEDGER))
    assert result["ready_for_live"] is False


def test_live_cli_refuses_while_authorization_is_pending() -> None:
    completed = subprocess.run(
        [sys.executable, str(CLI), "--live"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 2
    payload = json.loads(completed.stdout)
    assert payload["live_path"] == "--live"
    assert payload["refused"] is True
    assert payload["ready_for_live"] is False
    assert payload["blocker_codes"] == [
        "AUTHORIZATION_PENDING",
        "BUDGET_BASELINE_MISMATCH",
    ]
    assert payload["paid_calls_made"] == 0
    assert payload["network_calls_made"] == 0
    assert "AUTHORIZATION_PENDING" in payload["exception"]
    assert "BUDGET_BASELINE_MISMATCH" in payload["exception"]


def test_owner_decisions_record_authorization_and_revision_numbering_are_open() -> None:
    owner = _read(OWNER)
    assert owner["authorization_status"] == "PENDING_OWNER_AUTHORIZATION"
    assert owner["paid_authorization_granted"] is False
    assert owner["corrected_candidate_document_sha256"] == CORRECTED_SHA
    assert owner["old_candidate_document_sha256"] == OLD_SHA
    decisions = {item["id"]: item for item in owner["decisions"]}
    assert decisions["OD-B28-AUTHORIZATION"]["status"] == "PENDING"
    assert decisions["OD-B28-REVISION-NUMBERING"]["status"] == "OPEN"
    assert "revision numbering" in decisions["OD-B28-REVISION-NUMBERING"]["decision"].lower()
    assert owner["no_agent_action"].startswith("No authorization")


def test_correction_report_is_present_and_records_the_pending_state() -> None:
    text = REPORT.read_text(encoding="utf-8")
    for required in (
        "B28",
        "c64efa0b59f360b724bc4b8acaf1d2b1e926a024cf38a02c099369dcd5f71023",
        "58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d",
        "Revision 5",
        "B10–B12",
        "AUTHORIZATION_PENDING",
        "0.822111",
        "15.186967",
        "8.813033",
        "0021–0026",
        "zero external",
        "owner decision",
    ):
        assert required.lower() in text.lower()
    assert "candidate_state" in text
    assert "Workspace remains pinned to Revision 7" in text
