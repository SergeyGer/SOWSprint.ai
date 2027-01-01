"""Phase 5.20A1 corrected build artifact, preflight, budget and preserved history."""

from __future__ import annotations

import json
from pathlib import Path

from sowsprint.review import scenario_b_revision9_a1_preflight as preflight_mod

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"
CANDIDATE = DOCS / "phase5.20a1-revision-9-candidate.json"
CHECKS = DOCS / "phase5.20a1-checks.json"
CONFIG = FIXTURES / "controlled-live-config-v1.9.0-pending.json"
CONFIG_V18 = FIXTURES / "controlled-live-config-v1.8.0-pending.json"
AUTH = DOCS / "phase5.20a1-authorization-pending.json"
BUDGET = DOCS / "phase5.20a1-budget.json"
REQUEST = DOCS / "phase5.20a1-critic-request.json"
PREFLIGHT = DOCS / "phase5.20a1-preflight.json"
LIVE_REFUSAL = DOCS / "phase5.20a1-live-refusal.json"
HISTORICAL = DOCS / "phase5.20a1-historical-repro.json"
DRYRUN = DOCS / "phase5.20a1-sowb9-dryrun-evidence.json"
OLD_CANDIDATE = DOCS / "phase5.20a-revision-9-candidate.json"
LEDGER = DOCS / "phase5.12b-budget.json"
OWNER_520B = DOCS / "phase5.20b-owner-authorization.json"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _canonical(value: object) -> str:
    import hashlib

    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


def test_corrected_build_identity_bindings_and_owner_versions(tmp_path: Path) -> None:
    candidate = _read(CANDIDATE)
    assert candidate["build_id"].startswith("scenario-b-revision-9-build-5.20A1-")
    assert candidate["build_id"].endswith(candidate["snapshot_digest"][:12])
    assert candidate["revision_number"] == 9
    assert candidate["revision_index"] == 8
    assert candidate["revision_label"] == "Revision 9"
    assert candidate["commercial_record_version"] == "5.20A1-1"
    assert candidate["owner_decisions_record_version"] == "5.20A-1"
    assert candidate["validation"]["ok"] is True
    assert candidate["supersedes_intermediate"]["document_sha256"] == (
        "8de7fb5722441cc7e0d31fa7f7adebe3e5dc8d3ffa07b26e60a31347fe9e8868"
    )
    assert candidate["supersedes_intermediate"]["audit_group_id"] == (
        "audit-group-523da1b7d3364509"
    )
    assert candidate["supersedes_intermediate"]["paid_calls"] == 0
    assert candidate["pdf"]["sha256"] == _sha(ROOT / candidate["pdf"]["path"])
    word_path = ROOT / candidate["word_surface"]["path"]
    if not word_path.is_file():
        # Generated DOCX is gitignored; reproduce it deterministically in CI.
        from sowsprint.review.scenario_b_correction import render_docx

        word_path = tmp_path / "reproduced.docx"
        render_docx(candidate["document"], word_path)
    assert candidate["word_surface"]["sha256"] == _sha(word_path)
    assert candidate["evidence"]["sha256"] == _sha(ROOT / candidate["evidence"]["path"])
    assert candidate["commercial_requirements"]["sha256"] == _sha(
        ROOT / candidate["commercial_requirements"]["path"]
    )
    assert candidate["semantic_support_matrix"]["sha256"] == _sha(
        ROOT / candidate["semantic_support_matrix"]["path"]
    )


def _sha(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_pending_config_authorization_budget_and_zero_calls() -> None:
    candidate = _read(CANDIDATE)
    config = _read(CONFIG)
    assert config["live_config_version"] == "1.9.0"
    assert config["previous_live_config_version"] == "1.6.0"
    assert config["inactive_pending_config_versions"] == ["1.7.0", "1.8.0"]
    assert config["superseded_pending_config_version"] == "1.8.0"
    assert config["guards"]["v1_8_superseded"] is True
    assert config["approved_inputs"]["commercial_record"] == "5.20A1-1"
    live = config["live_authorisation"]
    assert live["audit_group_id"] == candidate["audit_group_id"]
    assert live["document_sha256"] == candidate["document_sha256"]
    assert live["critic_calls_authorised"] == 0
    assert live["authorised"] is False
    assert live["authorisation_status"] == "PENDING_OWNER_AUTHORIZATION"
    assert live["additional_cap_usd"] == 3.0
    assert live["no_inherited_permissions"] is True
    assert live["audit_plan"]["roles_pre_assigned"] == [
        {"audit_ordinal": 1, "role": "primary"},
        {"audit_ordinal": 2, "role": "diagnostic"},
        {"audit_ordinal": 3, "role": "diagnostic"},
    ]
    assert live["audit_plan"]["audit_group_id"] == candidate["audit_group_id"]
    auth = _read(AUTH)
    assert auth["authorisation_id"] == preflight_mod.AUTHORISATION_ID
    assert auth["authorisation_status"] == "PENDING_OWNER_AUTHORIZATION"
    assert auth["authorised"] is False
    assert auth["critic_calls_authorised"] == 0
    assert auth["cap_usd"] == 3.0
    assert auth["no_inherited_permissions"] is True
    assert auth["document_sha256"] == candidate["document_sha256"]
    assert auth["audit_group_id"] == candidate["audit_group_id"]
    assert auth["build_id"] == candidate["build_id"]
    budget = _read(BUDGET)
    assert budget["total_approved_spent_usd"] == 15.186967
    assert budget["total_approved_remaining_usd"] == 8.813033
    assert budget["phase_5_20a1"]["paid_calls"] == 0
    assert budget["phase_5_20b_provisional"]["critic_calls_authorised"] == 0
    assert budget["phase_5_20b_provisional"]["provisional_cap_usd"] == 3.0
    assert budget["old_5_20a_intermediate"]["calls_made"] == 0
    ledger = _read(LEDGER)
    historical = _read(HISTORICAL)["comparison"]["before"]
    # The 5.20A1 budget artifact records the ledger as it stood before Phase 5.20B;
    # its historical snapshot stays bound to the repro baseline.
    assert budget["ledger"]["attempts_count"] == 14
    assert budget["ledger"]["sha256"] == historical["budget"]["sha256"]
    # The current ledger is append-only: 5.20B appended Attempt 01 (technical stop) and
    # Attempt 02's three paid calls after the preserved 14 attempts / 2 authorisations.
    assert len(ledger["attempts"]) == 18
    assert len(ledger["phase_authorisations"]) == 3
    assert all(
        item.get("attempt_authorization_id") == "SCENARIO-B-PHASE520B-REV9A1-ATTEMPT-02"
        for item in ledger["attempts"][15:]
    )
    assert _canonical(ledger["attempts"][:14]) == historical["budget"]["attempts_sha256"]
    assert _canonical(ledger["phase_authorisations"][:2]) == historical["budget"][
        "phase_authorisations_sha256"
    ]
    assert ledger["attempts"][14]["phase"] == "5.20B"
    assert ledger["attempts"][14]["calls"] == []
    assert ledger["attempts"][14]["spent_usd"] == 0.0
    assert ledger["attempts"][14]["result_summary"]["audit_execution_status"] == "ERROR"
    assert ledger["phase_authorisations"][2]["phase"] == "5.20B"
    assert ledger["total_approved_spent_usd"] == 15.27633
    assert ledger["total_approved_remaining_usd"] == 8.72367
    owner = _read(OWNER_520B)
    assert owner["status"] == "AUTHORIZED"
    assert owner["authorization"]["authorisation_status"] == "AUTHORIZED"
    assert owner["authorization"]["additional_cap_usd"] == 3.0
    assert owner["authorization"]["audit_group_id"] == "audit-group-d61262794521a6cd"


def test_preflight_blocks_pending_and_live_refusal_records_zero_calls() -> None:
    preflight = _read(PREFLIGHT)
    assert preflight["blocked"] is True
    assert preflight["ready_for_live"] is False
    assert "AUTHORIZATION_PENDING" in preflight["blocker_codes"]
    assert preflight["checks"]["config_v1_9_0"] is True
    assert preflight["checks"]["authorization_pending"] is True
    refusal = _read(LIVE_REFUSAL)
    assert refusal["refused"] is True
    assert refusal["blocker_codes"] == ["AUTHORIZATION_PENDING"]
    assert refusal["paid_calls_made"] == 0
    assert refusal["network_calls_made"] == 0
    assert refusal["audit_trail_entries_added"] == 0
    assert refusal["live_store_revision_rows_added"] == 0


def test_historical_invariants_old_candidate_and_checks() -> None:
    historical = _read(HISTORICAL)
    assert historical["ok"] is True
    assert historical["old_5_20a_intermediate_preserved"] is True
    assert historical["old_audit_group"] == "audit-group-523da1b7d3364509"
    assert historical["old_group_calls_made"] == 0
    assert historical["comparison"]["before"]["old_intermediate"]["document_sha256"] == (
        "8de7fb5722441cc7e0d31fa7f7adebe3e5dc8d3ffa07b26e60a31347fe9e8868"
    )
    assert historical["comparison"]["before"]["scenario_b_live"]["revision_count"] == 8
    assert historical["comparison"]["before"]["scenario_b_live"]["current_version"] == 8
    assert historical["comparison"]["before"]["workspace"]["current_version"] == 7
    old = _read(OLD_CANDIDATE)
    assert old["document_sha256"] == (
        "8de7fb5722441cc7e0d31fa7f7adebe3e5dc8d3ffa07b26e60a31347fe9e8868"
    )
    assert _read(CONFIG_V18)["live_authorisation"]["audit_group_id"] == (
        "audit-group-523da1b7d3364509"
    )
    checks = _read(CHECKS)
    assert checks["numbering"]["structured"]["ok"] is True
    assert checks["numbering"]["pdf"]["ok"] is True
    assert checks["numbering"]["docx"]["ok"] is True
    assert checks["numbering"]["request"]["ok"] is True
    assert checks["sync_idempotency"]["ok"] is True
    assert checks["request"]["ok"] is True
    assert checks["critic_request"]["ok"] is True
    assert checks["schedule_2"]["current_version_visible"] is True


def test_sowb9_runtime_dryrun_is_19_of_19_with_zero_external_calls_or_writes() -> None:
    evidence = _read(DRYRUN)
    assert evidence["passed"] is True
    assert evidence["phase"] == "5.20A1"
    observation = evidence["runtime_observation"]
    assert observation["observed_zero"] is True
    assert observation["observed_external_calls"] == 0
    assert observation["observed_external_writes"] == 0
    assert observation["preview_count"] == 19
    assert observation["adapter_dry_run"]["executed"] == 19
    assert observation["adapter_dry_run"]["all_dry_run"] is True
    assert all(value == 0 for value in observation["counts"].values())
    assert evidence["checks"]["declared_zero"] is True
