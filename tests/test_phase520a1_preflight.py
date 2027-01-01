"""Phase 5.20A1 preflight blocks stale config/auth/digest/group/evidence/request."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

from sowsprint.review import scenario_b_revision9_a1 as a1
from sowsprint.review import scenario_b_revision9_a1_preflight as preflight_mod

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"
CANDIDATE = DOCS / "phase5.20a1-revision-9-candidate.json"
CONFIG = FIXTURES / "controlled-live-config-v1.9.0-pending.json"
CONFIG_V18 = FIXTURES / "controlled-live-config-v1.8.0-pending.json"
AUTH = DOCS / "phase5.20a1-authorization-pending.json"
CHECKS = DOCS / "phase5.20a1-checks.json"
HISTORICAL = DOCS / "phase5.20a1-historical-repro.json"
REQUEST = DOCS / "phase5.20a1-critic-request.json"
EVIDENCE = DOCS / "phase5.20a1-evidence.txt"
LEDGER = DOCS / "phase5.12b-budget.json"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _historical_ledger_pre_520b() -> dict:
    """Reconstruct the ledger as it stood at the pending 5.20A.1/5.20B authorization.

    ``phase5.12b-budget.json`` is append-only.  Phase 5.20B Attempt 01 (USD 0.00) and Attempt
    02 (three calls) were appended after this pending-authorization state.  The historical tests
    below must keep testing that state, so they use the preserved first 14 attempts and first two
    phase-authorization rows from the current append-only ledger with the recorded pre-5.20B
    totals.  No historical assertion is relaxed.
    """
    ledger = _read(LEDGER)
    ledger["attempts"] = list(ledger.get("attempts") or [])[:14]
    ledger["phase_authorisations"] = list(ledger.get("phase_authorisations") or [])[:2]
    ledger["cap_usd"] = 5.0
    ledger["spent_usd"] = 1.42757
    ledger["remaining_usd"] = 3.57243
    ledger["approved_budget_usd"] = 24.0
    ledger["total_approved_spent_usd"] = 15.186967
    ledger["total_approved_remaining_usd"] = 8.813033
    return ledger


def _inputs():
    config = _read(CONFIG)
    candidate = _read(CANDIDATE)
    request = _read(REQUEST)
    inputs = a1.build_inputs(config_path=CONFIG)
    evidence = EVIDENCE.read_text(encoding="utf-8")
    _prepared, prepared = a1.build_critic_request(
        inputs, candidate["document"], evidence
    )
    snapshot = a1.snapshot_for_current(inputs, candidate["document"], evidence)
    frozen = request["critic_request_sha256"]
    prepared_check = {
        "ok": bool(
            a1.verify_prepared_request(prepared, frozen)["ok"]
            and a1.verify_pre_call(prepared, frozen, config=config)["ok"]
        ),
        "prepared_sha256": frozen,
        "frozen_sha256": frozen,
    }
    return {
        "config": config,
        "authorization": _read(AUTH),
        "ledger": _historical_ledger_pre_520b(),
        "candidate": candidate,
        "candidate_document_sha256": candidate["document_sha256"],
        "candidate_file_sha256": _sha(CANDIDATE),
        "evidence_sha256": _sha(EVIDENCE),
        "expected_audit_group_id": config["live_authorisation"]["audit_group_id"],
        "snapshot_digest": snapshot["digest"],
        "checks": _read(CHECKS),
        "historical": _read(HISTORICAL),
        "request_artifact": request,
        "request_check": request["checks"],
        "prepared_request_check": prepared_check,
        "artifact_consistency_check": {"ok": True},
        "projected_worst_case_total_usd": _read(AUTH)["projected_worst_case_total_usd"],
        "projected_worst_case_per_call_usd": _read(AUTH)[
            "projected_worst_case_per_call_usd"
        ],
    }


def _evaluate(**overrides):
    values = _inputs()
    values.update(overrides)
    return preflight_mod.evaluate_preflight(**values)


def test_current_pending_build_blocks_only_for_pending_authorization() -> None:
    result = _evaluate()
    assert result["blocked"] is True
    assert result["ready_for_live"] is False
    assert result["blocker_codes"] == ["AUTHORIZATION_PENDING"]
    assert result["checks"]["config_v1_9_0"] is True
    assert result["checks"]["budget_ok"] is True
    assert result["checks"]["group_derived_from_snapshot"] is True


def test_stale_v1_8_config_and_old_authorization_are_blocked() -> None:
    result = _evaluate(config=_read(CONFIG_V18))
    assert "STALE_CONFIG" in result["blocker_codes"]
    old_auth = _read(DOCS / "phase5.20a-authorization-pending.json")
    result = _evaluate(authorization=old_auth)
    assert "STALE_AUTHORIZATION" in result["blocker_codes"]


def test_digest_group_and_evidence_mismatches_are_blocked() -> None:
    values = _inputs()
    bad_candidate = copy.deepcopy(values["candidate"])
    bad_candidate["document_sha256"] = "0" * 64
    result = preflight_mod.evaluate_preflight(
        **{**values, "candidate": bad_candidate, "candidate_document_sha256": "0" * 64}
    )
    assert "DIGEST_MISMATCH" in result["blocker_codes"]
    result = preflight_mod.evaluate_preflight(
        **{**values, "expected_audit_group_id": "audit-group-0000000000000000"}
    )
    assert "GROUP_MISMATCH" in result["blocker_codes"]
    result = preflight_mod.evaluate_preflight(
        **{**values, "evidence_sha256": "0" * 64}
    )
    assert "EVIDENCE_MISMATCH" in result["blocker_codes"]


def test_artifact_consistency_mismatch_is_blocked() -> None:
    values = _inputs()
    result = preflight_mod.evaluate_preflight(
        **{**values, "artifact_consistency_check": {"ok": False}}
    )
    assert "ARTIFACT_INCONSISTENT" in result["blocker_codes"]


def test_prepared_request_hash_mismatch_is_blocked() -> None:
    values = _inputs()
    result = preflight_mod.evaluate_preflight(
        **{
            **values,
            "prepared_request_check": {
                "ok": False,
                "prepared_sha256": "0" * 64,
                "frozen_sha256": values["request_artifact"]["critic_request_sha256"],
            },
        }
    )
    assert "REQUEST_HASH" in result["blocker_codes"]


def test_authorized_future_record_can_pass_the_gate_when_all_else_matches() -> None:
    values = _inputs()
    authorized = copy.deepcopy(values["authorization"])
    authorized.update(
        {
            "authorisation_status": "AUTHORIZED",
            "status": "AUTHORIZED",
            "authorised": True,
            "authorised_by": "owner",
            "pending_owner_decision": False,
            "critic_calls_authorised": 3,
        }
    )
    result = preflight_mod.evaluate_preflight(
        **{**values, "authorization": authorized}
    )
    assert result["blocked"] is False
