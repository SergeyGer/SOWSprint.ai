"""Phase 5.20A Scenario B Revision 9 candidate: OD-2/OD-3/B28 and request wiring."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sowsprint.review import scenario_b as sb
from sowsprint.review import scenario_b_b28 as b28
from sowsprint.review import scenario_b_correction as correction
from sowsprint.review import scenario_b_live as sbl
from sowsprint.review import scenario_b_revision9 as r9
from sowsprint.review import scenario_b_rules as rules
from sowsprint.review.scenario_b_dryrun_probe import RuntimeNetworkProbe
from sowsprint.review.scenario_b_fixtures import canonical_digest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
CANDIDATE = DOCS / "phase5.20a-revision-9-candidate.json"
CANDIDATE_PDF = DOCS / "phase5.20a-revision-9-candidate.pdf"
CANDIDATE_WORD = DOCS / "phase5.20a-revision-9-word.docx"
HAS_CANDIDATE_WORD = CANDIDATE_WORD.exists()
EVIDENCE = DOCS / "phase5.20a-evidence.txt"
COMMERCIAL = DOCS / "scenario-b" / "commercial-terms-v5.20A-1.json"
MATRIX = DOCS / "scenario-b" / "semantic-support-matrix-v5.20A-1.json"
CHECKS = DOCS / "phase5.20a-checks.json"
REQUEST = DOCS / "phase5.20a-critic-request.json"
CONFIG = DOCS / "scenario-b" / "controlled-live-config-v1.8.0-pending.json"
SAVED_PARENT = DOCS / "phase5.18-revision-8-candidate.json"
CORRECTED = DOCS / "phase5.19-correction-revision-8-candidate.json"
DRYRUN = DOCS / "phase5.20a-sowb9-dryrun-evidence.json"

REV9_DOCUMENT_SHA = "8de7fb5722441cc7e0d31fa7f7adebe3e5dc8d3ffa07b26e60a31347fe9e8868"
PARENT_DOCUMENT_SHA = "58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d"
CORRECTED_DOCUMENT_SHA = (
    "c64efa0b59f360b724bc4b8acaf1d2b1e926a024cf38a02c099369dcd5f71023"
)
PARENT_SNAPSHOT = "44cf6f11bc2ee5c4dd9132e02ae117f282eb7970d99b55a0983620fd4d268ff1"
REV9_SNAPSHOT = "523da1b7d3364509975fa8cd98d302d4a32f85cd9996a4f3663f84faef58a526"
REV9_GROUP = "audit-group-523da1b7d3364509"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_revision9_identity_parent_and_state() -> None:
    artifact = _read(CANDIDATE)
    document = artifact["document"]
    assert canonical_digest(document) == REV9_DOCUMENT_SHA
    assert artifact["document_sha256"] == REV9_DOCUMENT_SHA
    assert artifact["revision_number"] == 9
    assert artifact["revision_index"] == 8
    assert artifact["revision_label"] == "Revision 9"
    assert artifact["record_revision"] == 9
    assert artifact["document_revision_field"] == 8
    assert document["revision_number"] == 9
    assert document["revision_index"] == 8
    assert document["revision_label"] == "Revision 9"
    assert document["revision"] == 8
    assert artifact["parent_revision"] == 8
    assert artifact["parent"] == {
        "audit_entry_id": "0022-audit-f2d51a2ab527fc2d",
        "audit_group": {
            "audit_group_id": "audit-group-44cf6f11bc2ee5c4",
            "primary_audit_entry_id": "0022-audit-f2d51a2ab527fc2d",
            "diagnostic_audit_entry_ids": [
                "0024-audit-f2d51a2ab527fc2d",
                "0026-audit-f2d51a2ab527fc2d",
            ],
        },
        "audit_id": "audit-f2d51a2ab527fc2d",
        "document_sha256": PARENT_DOCUMENT_SHA,
        "snapshot_digest": PARENT_SNAPSHOT,
        "revision": 8,
    }
    assert artifact["candidate_state"] == "CANDIDATE_PENDING_OWNER_AUTHORIZATION_FOR_PAID_AUDIT"
    assert artifact["audited"] is False
    assert artifact["approved"] is False
    assert artifact["published"] is False
    assert artifact["paid_calls"] == 0
    assert artifact["paid_audits_completed"] == 0
    assert artifact["external_writes"] == 0
    assert artifact["live_store_revision_row_inserted"] is False
    assert artifact["workspace_revision_pinned"] == 7
    assert artifact["commercial_record_version"] == "5.20A-1"
    assert artifact["revision_9"]["saved_parent"]["document_sha256"] == PARENT_DOCUMENT_SHA
    assert artifact["revision_9"]["corrected_intermediate"]["document_sha256"] == (
        CORRECTED_DOCUMENT_SHA
    )
    assert artifact["revision_9"]["b28_transfer"]["recorded_as_separate_source"] is True
    assert artifact["revision_9"]["b28_transfer"]["historical_rejected_revision_8_unchanged"] is True
    assert artifact["revision_9"]["b28_transfer"]["cf_01_cf_02_first_applied_revision_preserved"] == (
        "Revision 8"
    )


@pytest.mark.skipif(
    not HAS_CANDIDATE_WORD,
    reason="NOT RUN: generated DOCX is gitignored and not available in CI",
)
def test_saved_parent_has_od2_od3_b28_defects_and_rev9_fixes_them() -> None:
    parent = _read(SAVED_PARENT)["document"]
    candidate = _read(CANDIDATE)["document"]
    parent_text = json.dumps(parent, ensure_ascii=False, sort_keys=True)
    candidate_text = json.dumps(candidate, ensure_ascii=False, sort_keys=True)
    for phrase in (
        "Only the six triggers above release payment",
        "No other trigger releases payment",
        "by written notice after a 30-day cure period",
        "B10 to B12 were first applied in Revision 4",
    ):
        assert phrase in parent_text
        assert phrase not in candidate_text
    assert r9.OD3_TEXT in candidate_text
    assert "The six payment triggers P1 to P6 above govern ordinary scheduled payments." in (
        candidate_text
    )
    assert "does not accelerate P6" in candidate_text
    # The historical parent B28 check fails; the corrected intermediate and Rev9 pass.
    parent_check = b28.check_b28_history(
        parent,
        artifact=_read(SAVED_PARENT),
        evidence_text=DOCS.joinpath(
            "phase5.19-correction-evidence.txt"
        ).read_text(encoding="utf-8"),
    )
    assert parent_check["ok"] is False
    corrected = _read(CORRECTED)
    assert corrected["document_sha256"] == CORRECTED_DOCUMENT_SHA
    corrected_check = b28.check_b28_history(
        corrected["document"],
        artifact=corrected,
        evidence_text=DOCS.joinpath(
            "phase5.19-correction-evidence.txt"
        ).read_text(encoding="utf-8"),
    )
    assert corrected_check["ok"] is True
    artifact = _read(CANDIDATE)
    rev9_check = b28.check_b28_history(
        candidate,
        artifact=artifact,
        pdf_text=artifact["pdf"]["text"],
        word_text=correction.read_docx_text(CANDIDATE_WORD),
        evidence_text=EVIDENCE.read_text(encoding="utf-8"),
        expected_number=9,
        expected_index=8,
        expected_label="Revision 9",
    )
    assert rev9_check["ok"] is True


@pytest.mark.skipif(
    not HAS_CANDIDATE_WORD,
    reason="NOT RUN: generated DOCX is gitignored and not available in CI",
)
def test_synchronised_commercial_schedule2_evidence_and_rendered_surfaces() -> None:
    artifact = _read(CANDIDATE)
    document = artifact["document"]
    commercial = _read(COMMERCIAL)
    schedule2 = next(
        item for item in document["schedules"] if str(item["schedule"]) == "2"
    )
    assert schedule2 == r9._schedule_2(commercial)
    assert schedule2["payment_terms"] == r9.OD2_PAYMENT_TERMS
    assert schedule2["payment_trigger_rule"] == r9.OD2_PAYMENT_TRIGGER_RULE
    assert schedule2["payment_trigger_rule"] == commercial["payment_trigger_rule"]
    assert schedule2["payment_terms"] == commercial["payment_terms"]
    termination_s2 = schedule2["termination_reconciliation"]
    assert termination_s2["governs_ordinary_scheduled_payments_only"] is True
    assert termination_s2["final_reconciliation_does_not_accelerate_p6"] is True
    assert termination_s2["cure_period"]["exact_text"] == r9.OD3_TEXT
    assert termination_s2["positive_balance_may_be_invoiced_regardless_of_milestone_trigger"] is True
    # Scheduling the ordinary payment schedule is unchanged.
    assert document["payment_schedule"] == _read(SAVED_PARENT)["document"]["payment_schedule"]
    evidence = EVIDENCE.read_text(encoding="utf-8")
    assert "The six payment triggers P1 to P6 govern ordinary scheduled payments." in evidence
    assert "Clauses 15.3 to 15.6 apply on termination for convenience" in evidence
    assert r9.OD3_TEXT in evidence
    assert "B10 to B12 were first applied in Revision 5" in evidence
    assert not r9.stale_formulation_findings(evidence)
    assert not r9.stale_document_findings(document)
    pdf_text = artifact["pdf"]["text"]
    word_text = correction.read_docx_text(CANDIDATE_WORD)
    assert r9.OD3_TEXT in word_text
    assert r9.OD3_TEXT in " ".join(pdf_text.split())
    for text in (pdf_text, word_text):
        assert "Clauses 15.3 to 15.6" in text
        assert not r9.stale_formulation_findings(text)
    # B19 exact P6 wording and B14 exact third-party wording are retained.
    clause4 = next(c["body"] for c in document["clauses"] if c["number"] == "4")
    clause15 = next(c["body"] for c in document["clauses"] if c["number"] == "15")
    assert r9.B19_STATEMENT in clause4
    assert "Documented non-refundable third-party costs at actual cost." in clause4
    assert "Documented non-refundable third-party costs at actual cost." in clause15


def test_control_example_and_p6_m4_validation() -> None:
    commercial = _read(COMMERCIAL)
    result = rules.termination_reconciliation(
        commercial,
        kickoff_held=True,
        blueprint_initial_version_recorded=True,
        fully_accepted_milestones=("M1",),
        inflight_milestone="M2",
        accepted_story_points=8,
        third_party_costs_usd=1000,
        invoiced_usd=120000,
        paid_usd=120000,
    )
    assert result["earned"]["p6_usd"] == 0
    assert result["earned"]["pro_rata"]["pro_rata_usd"] == 42666.67
    assert result["earned"]["earned_usd"] == 163666.67
    assert result["reconciliation"]["additional_invoice_usd"] == 43666.67
    assert result["reconciliation"]["credit_note_usd"] == 0
    # Primary validation and the public eligibility/commercial gate both fail closed.
    with pytest.raises(ValueError):
        rules.termination_reconciliation(
            commercial,
            kickoff_held=True,
            blueprint_initial_version_recorded=True,
            fully_accepted_milestones=("M1", "M2", "M3"),
            final_acceptance=True,
            acceptance_pack_transfer_conditions_met=True,
        )
    with pytest.raises(ValueError):
        rules.p6_eligibility(
            commercial,
            fully_accepted_milestones=("M1", "M2", "M3"),
            final_acceptance=True,
            acceptance_pack_transfer_conditions_met=True,
        )
    with pytest.raises(ValueError):
        rules.termination_reconciliation(
            commercial,
            kickoff_held=True,
            blueprint_initial_version_recorded=True,
            fully_accepted_milestones=("M1",),
            inflight_milestone="M2",
            accepted_story_points=8,
            final_acceptance=True,
            acceptance_pack_transfer_conditions_met=True,
        )
    eligible = rules.p6_eligibility(
        commercial,
        fully_accepted_milestones=("M1", "M2", "M3", "M4"),
        final_acceptance=True,
        acceptance_pack_transfer_conditions_met=True,
    )
    assert eligible == {
        "eligible": True,
        "amount_usd": 72000.0,
        "requires_m4_accepted": True,
        "m4_accepted": True,
        "final_acceptance": True,
        "acceptance_pack_transfer_conditions_met": True,
    }


def test_p6_contradictory_parent_state_is_now_rejected() -> None:
    # The saved Revision 8 commercial record is still the active 5.18A-1 record.  Before
    # the Phase 5.20A fix the final-acceptance and pack-transfer flags alone produced the
    # USD 72,000 P6 component even when M4 was not accepted.  The parent-condition defect
    # is reproduced by the would-be legacy amount and is now fail-closed.
    parent_commercial = _read(DOCS / "scenario-b" / "commercial-terms.json")
    p6_amount = float(
        next(
            payment["amount_usd"]
            for payment in parent_commercial["payments"]
            if payment["id"] == "PAY-B-6"
        )
    )
    assert p6_amount == 72000.0
    legacy_p6 = p6_amount  # the old two-flag branch would have earned this
    assert legacy_p6 == 72000.0
    with pytest.raises(ValueError):
        rules.termination_reconciliation(
            parent_commercial,
            kickoff_held=True,
            blueprint_initial_version_recorded=True,
            fully_accepted_milestones=("M1", "M2", "M3"),
            final_acceptance=True,
            acceptance_pack_transfer_conditions_met=True,
        )
    with pytest.raises(ValueError):
        rules.termination_reconciliation(
            parent_commercial,
            kickoff_held=True,
            blueprint_initial_version_recorded=True,
            fully_accepted_milestones=("M1",),
            inflight_milestone="M2",
            accepted_story_points=8,
            final_acceptance=True,
            acceptance_pack_transfer_conditions_met=True,
        )


def test_actual_critic_request_contains_revision9_and_no_stale_wording() -> None:
    artifact = _read(CANDIDATE)
    inputs = r9.build_revision9_inputs(config_path=CONFIG)
    evidence = EVIDENCE.read_text(encoding="utf-8")
    with RuntimeNetworkProbe() as probe:
        prepared, request = r9.prepare_revision9_request(
            inputs, artifact["document"], evidence
        )
    assert probe.observed_zero()
    assert len(prepared) == len(request["messages"]) == 3
    check = r9.check_request_content(request)
    assert check["ok"] is True
    assert check["stale_findings"] == []
    text = "\n".join(str(item["content"]) for item in request["messages"])
    assert r9.OD3_TEXT in text
    assert (
        "six payment triggers in Clause 4.2 govern ordinary scheduled payments" in text
    )
    assert "Clauses 15.3–15.6 govern the final reconciliation" in text
    assert "A valid additional invoice is payable within 30 calendar days after receipt." in text
    assert "B10 to B12 were first applied in Revision 5" in text
    for phrase in r9.STALE_COMMERCIAL_FORMULATIONS:
        assert phrase not in text
    artifact_request = _read(REQUEST)
    assert artifact_request["checks"]["ok"] is True
    assert artifact_request["critic_request_sha256"] == r9.canonical_sha(
        artifact_request["request"]
    )
    assert artifact_request["evidence_binding"]["sha256"] == _sha(EVIDENCE)


def test_request_snapshot_binds_preassigned_audit_group() -> None:
    artifact = _read(CANDIDATE)
    inputs = r9.build_revision9_inputs(config_path=CONFIG)
    evidence = EVIDENCE.read_text(encoding="utf-8")
    snapshot = r9.snapshot_for_revision9(inputs, artifact["document"], evidence)
    assert snapshot.digest == REV9_SNAPSHOT
    assert snapshot.version == 9
    assert "audit-group-" + snapshot.digest[:16] == REV9_GROUP
    config = _read(CONFIG)
    authorization_plan = config["live_authorisation"]["audit_plan"]
    assert authorization_plan["audit_group_id"] == REV9_GROUP
    assert authorization_plan["snapshot_digest"] == REV9_SNAPSHOT
    assert authorization_plan["primary_audit_ordinal"] == 1
    assert authorization_plan["diagnostic_audit_ordinals"] == [2, 3]
    assert authorization_plan["roles_pre_assigned"] == [
        {"audit_ordinal": 1, "role": "primary"},
        {"audit_ordinal": 2, "role": "diagnostic"},
        {"audit_ordinal": 3, "role": "diagnostic"},
    ]
    assert authorization_plan["session_ids"] == {
        "1": "phase520b-live-1",
        "2": "phase520b-live-2",
        "3": "phase520b-live-3",
    }


@pytest.mark.skipif(
    not HAS_CANDIDATE_WORD,
    reason="NOT RUN: generated DOCX is gitignored and not available in CI",
)
def test_checks_and_artifact_bindings_are_green() -> None:
    artifact = _read(CANDIDATE)
    checks = _read(CHECKS)
    assert checks["revision_9"]["check"]["ok"] is True
    assert checks["revision_9"]["legacy_deterministic_gates"]["ok"] is True
    assert checks["revision_9"]["b28_check"]["ok"] is True
    assert checks["revision_9"]["p6_validation"]["ok"] is True
    assert checks["revision_9"]["stale_evidence_findings"] == []
    assert checks["revision_9"]["stale_document_findings"] == []
    assert checks["revision_9"]["file_sha256"] == _sha(CANDIDATE)
    assert checks["revision_9"]["evidence"]["sha256"] == _sha(EVIDENCE)
    assert checks["revision_9"]["commercial_requirements"]["sha256"] == _sha(COMMERCIAL)
    assert checks["revision_9"]["semantic_support_matrix"]["sha256"] == _sha(MATRIX)
    assert artifact["pdf"]["sha256"] == _sha(CANDIDATE_PDF)
    assert artifact["word_surface"]["sha256"] == _sha(CANDIDATE_WORD)
    assert artifact["pdf"]["consistency_ok"] is True
    assert artifact["validation"]["ok"] is True
    # The full legacy live validation also passes with the versioned evidence wired in.
    inputs = r9.build_revision9_inputs(config_path=CONFIG)
    validation = sbl.validate_live_document(
        artifact["document"],
        inputs,
        evidence_text=EVIDENCE.read_text(encoding="utf-8"),
        word_text=correction.read_docx_text(CANDIDATE_WORD),
    )
    assert validation["ok"] is True
    # The raw semantic matrix supports every claim in the candidate.
    semantic = sb.semantic_verification_report(
        artifact["document"], _read(MATRIX), inputs["manifest"]
    )
    assert semantic["ok"] is True
    assert semantic["claims_verified"] == semantic["claims"] == 56


def test_zero_external_call_runtime_evidence_is_refreshed() -> None:
    evidence = _read(DRYRUN)
    assert evidence["phase"] == "5.20A"
    assert evidence["passed"] is True
    assert evidence["runtime_observation"]["observed_zero"] is True
    assert evidence["runtime_observation"]["observed_external_calls"] == 0
    assert evidence["runtime_observation"]["observed_external_writes"] == 0
    assert evidence["runtime_observation"]["preview_count"] == 19
    assert evidence["runtime_observation"]["adapter_dry_run"]["executed"] == 19
    assert evidence["checks"]["runtime_observed_zero"] is True
    assert evidence["checks"]["declared_zero"] is True
