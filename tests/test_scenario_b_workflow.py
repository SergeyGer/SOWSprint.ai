"""Scenario B offline workflow: real checks, mock audit, acceptance, exact-revision approval."""

from __future__ import annotations

import copy
import sqlite3

import pytest
from pypdf import PdfReader

from sowsprint.export.sow_pdf import render_sow_pdf
from sowsprint.models import CritiqueReport, SOWDocument
from sowsprint.policy import BlockCode, PublicationMode, Snapshot, evaluate_publication
from sowsprint.provisioning import ProvisioningLedger
from sowsprint.review import scenario_b as sb
from sowsprint.review.acceptance import evaluate_candidate
from sowsprint.review.audit_status import (
    QUALITY_PASS_THRESHOLD,
    audit_execution_status_of,
    audit_report_is_complete,
    audit_report_passed,
    document_quality_status_of,
)
from sowsprint.review.commercial_terms import commercial_terms_report, total_value_intact
from sowsprint.review.completeness import schedule_completeness_findings
from sowsprint.review.pdf_consistency import verify_pdf_consistency
from sowsprint.review.sow_review import workspace_review_state
from sowsprint.review.workflow import (
    ApprovalLedger,
    approval_allowed,
    summarise_workflow,
)

EXPECTED_APPROVAL_REVISION = "6ad482a5110139306829e2716eda3669274b167a61118d299c970fde64b5867c"


@pytest.fixture(scope="module")
def scenario() -> dict:
    return sb.load_scenario_b()


def _approval_snapshot(scenario: dict) -> Snapshot:
    candidate_document = scenario["candidate_artifact"]["document"]
    blueprint_payload = scenario["blueprint"]["blueprint"]
    calls = scenario["test_plan"]["plan"]["calls"]
    return Snapshot.build(
        sow=candidate_document,
        backlog=blueprint_payload,
        plan={"calls": calls},
        destinations=["jira", "notion"],
        version=2,
        audit_id=sb.AUDIT_ID,
    )


# --------------------------------------------------------------------------------------
# Whole-fixture validation and the normal deterministic checks
# --------------------------------------------------------------------------------------


def test_scenario_b_validates_offline(scenario: dict) -> None:
    report = sb.validate_scenario_b()
    assert report["ok"], report["errors"]
    assert report["blueprint"]["sha256"] == scenario["blueprint"]["sha256"]
    assert report["commercial"]["payment_count"] == 6
    assert report["commercial"]["percentage_total"] == 100.0
    assert report["audit_demo"]["parent_document_quality"] == "FAIL"
    assert report["audit_demo"]["candidate_document_quality"] == "PASS"
    assert report["audit_demo"]["candidate_acceptance"] == "ACCEPTED"
    assert report["audit_demo"]["human_approval"] == "NOT_REQUESTED"
    assert report["audit_demo"]["publication_eligibility"] == "NOT_ELIGIBLE"
    assert report["test_plan"]["environment"] == "TEST_ONLY"
    assert report["test_plan"]["dry_run"] is True
    assert report["pdf_consistency"]["ok"] is True


def test_real_deterministic_checks_isolate_the_parent_defect_and_pass_the_candidate(
    scenario: dict,
) -> None:
    parent_document = scenario["parent_artifact"]["document"]
    candidate_document = scenario["candidate_artifact"]["document"]
    blueprint_payload = scenario["blueprint"]["blueprint"]
    parent_checks = sb.deterministic_checks(parent_document, blueprint_payload)
    candidate_checks = sb.deterministic_checks(candidate_document, blueprint_payload)
    parent_findings = parent_checks["blueprint_conformance"]["findings"]
    assert len(parent_findings) == 1
    finding = parent_findings[0]
    assert finding["category"] == "scope_drift"
    assert finding["severity"] == "high"
    assert "M5" in finding["description"]
    assert candidate_checks["blueprint_conformance"]["findings"] == []
    assert parent_checks["schedule_completeness"]["findings"] == []
    assert candidate_checks["schedule_completeness"]["findings"] == []
    assert parent_checks["missing_schedules"] == []
    assert candidate_checks["missing_schedules"] == []
    assert parent_checks["commercial_contradictions"] == []
    assert candidate_checks["commercial_contradictions"] == []
    assert parent_checks["grounding_ratio"] == 1.0
    assert candidate_checks["grounding_ratio"] == 1.0

    report = commercial_terms_report(parent_document, candidate_document)
    assert report["intact"] is True
    assert report["changed_locked_clauses"] == []
    assert report["changed_commercial_clauses"] == []
    assert total_value_intact(parent_document, candidate_document) is True

    pdf_result = sb.validate_pdf_consistency(candidate_document)
    assert pdf_result["ok"] is True
    assert pdf_result["schedules_checked"] == 2


def test_pdf_consistency_check_rejects_a_damaged_export(scenario: dict, tmp_path) -> None:
    document = scenario["candidate_artifact"]["document"]
    pdf_path = tmp_path / "scenario-b.pdf"
    render_sow_pdf(SOWDocument.model_validate(document), pdf_path)
    text = "\n".join(page.extract_text() or "" for page in PdfReader(str(pdf_path)).pages)
    good = verify_pdf_consistency(document, text, require_all_schedules=False)
    assert good["ok"] is True
    damaged = text.replace("Berlin", "Paris")
    bad = verify_pdf_consistency(document, damaged, require_all_schedules=False)
    assert bad["ok"] is False
    assert any(not check["ok"] for check in bad["checks"])


def test_schedule_completeness_still_rejects_a_missing_referenced_schedule(
    scenario: dict,
) -> None:
    document = copy.deepcopy(scenario["candidate_artifact"]["document"])
    document["schedules"] = [
        schedule
        for schedule in document["schedules"]
        if str(schedule.get("schedule") or schedule.get("id")) != "2"
    ]
    findings = schedule_completeness_findings(document)
    assert findings
    assert any("Schedule 2" in finding["description"] for finding in findings)


# --------------------------------------------------------------------------------------
# (d) No bypass: mock labelling and authoritative real audit/Candidate Acceptance rules
# --------------------------------------------------------------------------------------


def test_mock_audit_is_labelled_and_real_audit_rules_remain_authoritative(
    scenario: dict,
) -> None:
    parent_audit = scenario["trail"]["revisions"][0]["audit"]
    candidate_audit = scenario["trail"]["revisions"][1]["audit"]
    assert CritiqueReport.model_validate(parent_audit).audit_status == "FAIL"
    assert CritiqueReport.model_validate(candidate_audit).audit_status == "PASS"
    assert parent_audit["audit_trace"]["mock"] is True
    assert candidate_audit["audit_trace"]["mock"] is True
    assert sb.MOCK_AUDIT_LABEL in parent_audit["summary"]
    assert sb.MOCK_AUDIT_LABEL in candidate_audit["summary"]
    assert parent_audit["audit_trace"]["provider_calls"] == 0
    assert parent_audit["audit_trace"]["paid_llm_calls"] == 0
    assert parent_audit["audit_trace"]["network_calls"] == 0
    assert candidate_audit["audit_trace"]["provider_calls"] == 0
    assert candidate_audit["audit_trace"]["network_calls"] == 0
    assert parent_audit["audit_identifiers"]["provider"] == "offline-scripted"
    assert candidate_audit["audit_identifiers"]["cost_usd"] == 0.0

    # The scripted raw judge said PASS. The real deterministic check added a high finding,
    # recomputed the score and made the document-quality verdict FAIL.
    assert parent_audit["raw_audit_verdict"]["passed"] is True
    assert parent_audit["passed"] is False
    assert parent_audit["quality_score"] < QUALITY_PASS_THRESHOLD
    assert QUALITY_PASS_THRESHOLD == 0.72
    assert audit_execution_status_of(parent_audit).value == "PASS"
    assert audit_report_is_complete(parent_audit) is True
    assert document_quality_status_of(parent_audit).value == "FAIL"

    assert audit_execution_status_of(candidate_audit).value == "PASS"
    assert audit_report_is_complete(candidate_audit) is True
    assert audit_report_passed(candidate_audit) is True
    assert document_quality_status_of(candidate_audit).value == "PASS"
    assert candidate_audit["quality_score"] == 1.0

    # Quality PASS does not approve or publish by itself.
    assert candidate_audit["candidate_acceptance_status"] == "ACCEPTED"
    assert candidate_audit["human_approval_status"] == "NOT_REQUESTED"
    assert candidate_audit["publication_eligibility"] == "NOT_ELIGIBLE"


def test_candidate_acceptance_rejects_unfixed_new_blocker_protected_term_and_regression(
    scenario: dict,
) -> None:
    parent_audit = scenario["trail"]["revisions"][0]["audit"]
    candidate_audit = scenario["trail"]["revisions"][1]["audit"]
    parent_findings = parent_audit["findings"]
    candidate_findings = candidate_audit["findings"]
    assert parent_findings and not candidate_findings
    assert audit_report_is_complete(candidate_audit) is True
    assert audit_report_passed(candidate_audit) is True

    unfixed = evaluate_candidate(
        parent=parent_findings,
        candidate=parent_findings,
        fresh_audit_complete=True,
        audit_passed=False,
        protected_terms_intact=True,
        use_tracking=True,
    )
    assert not unfixed.accepted
    assert "no specific defect was removed" in unfixed.reason

    # Reintroduce the M5 defect on top of the otherwise clean candidate.
    bad_document = copy.deepcopy(scenario["candidate_artifact"]["document"])
    bad_document["clauses"][2]["body"] = scenario["parent_artifact"]["document"]["clauses"][2][
        "body"
    ]
    bad_audit = sb.mock_critic_audit(
        bad_document,
        scenario["blueprint"]["blueprint"],
        audit_id="audit-scenario-b-bad-candidate",
    )
    new_blocker = evaluate_candidate(
        parent=candidate_findings,
        candidate=bad_audit["findings"],
        fresh_audit_complete=audit_report_is_complete(bad_audit),
        audit_passed=audit_report_passed(bad_audit) is True,
        protected_terms_intact=True,
        use_tracking=True,
    )
    assert not new_blocker.accepted
    assert "new blocking" in new_blocker.reason

    protected = evaluate_candidate(
        parent=parent_findings,
        candidate=candidate_findings,
        fresh_audit_complete=True,
        audit_passed=True,
        protected_terms_intact=False,
        use_tracking=True,
    )
    assert not protected.accepted
    assert "protected term" in protected.reason

    regression = evaluate_candidate(
        parent=parent_findings,
        candidate=candidate_findings,
        fresh_audit_complete=True,
        audit_passed=True,
        protected_terms_intact=True,
        material_regression=True,
        use_tracking=True,
    )
    assert not regression.accepted
    assert "material regression" in regression.reason

    missing_audit = evaluate_candidate(
        parent=parent_findings,
        candidate=candidate_findings,
        fresh_audit_complete=False,
        audit_passed=False,
        protected_terms_intact=True,
        use_tracking=True,
    )
    assert not missing_audit.accepted
    assert "fresh audit" in missing_audit.reason


def test_commercial_integrity_still_detects_a_changed_locked_clause(
    scenario: dict,
) -> None:
    parent_document = scenario["parent_artifact"]["document"]
    candidate_document = scenario["candidate_artifact"]["document"]
    assert commercial_terms_report(parent_document, candidate_document)["intact"] is True
    damaged = copy.deepcopy(candidate_document)
    liability_clause = next(
        clause for clause in damaged["clauses"] if clause["locked"] and clause["number"] == "9"
    )
    liability_clause["body"] += " The cap is removed."
    report = commercial_terms_report(parent_document, damaged)
    assert report["intact"] is False
    assert report["locked_status"] == "changed"
    assert report["changed_locked_clauses"] == ["9"]


def test_validation_never_opens_a_database_or_the_network(scenario: dict, monkeypatch) -> None:
    def no_database(*_args, **_kwargs):
        raise AssertionError("a database connection was opened")

    def no_network(*_args, **_kwargs):
        raise AssertionError("a network call was attempted")

    monkeypatch.setattr(sqlite3, "connect", no_database)
    monkeypatch.setattr("socket.socket.connect", no_network)
    monkeypatch.setattr("socket.create_connection", no_network)
    report = sb.validate_scenario_b()
    assert report["ok"], report["errors"]


# --------------------------------------------------------------------------------------
# (e) Approval binds to the exact revision and is never automatic
# --------------------------------------------------------------------------------------


def test_expected_trail_and_approval_binding_are_deterministic(scenario: dict) -> None:
    assert scenario["trail"] == sb.build_expected_trail(scenario)
    assert scenario["approval"] == sb.build_approval_binding(scenario)
    assert scenario["trail"]["mock_audit"] is True
    assert scenario["trail"]["approval"] == scenario["approval"]
    assert scenario["approval"]["approval_revision"] == EXPECTED_APPROVAL_REVISION
    assert scenario["approval"]["approval_recorded"] is False
    assert scenario["approval"]["recorded_approvals"] == []
    assert scenario["approval"]["approval_status"] == "PENDING_REAL_HUMAN_APPROVAL"
    assert scenario["approval"]["snapshot"]["destinations"] == ["jira", "notion"]


def test_workspace_approval_flow_binds_to_the_exact_digest_in_temporary_stores(
    scenario: dict, tmp_path
) -> None:
    candidate_audit = scenario["trail"]["revisions"][1]["audit"]
    snapshot = _approval_snapshot(scenario)
    assert (
        snapshot.digest == scenario["approval"]["approval_revision"] == EXPECTED_APPROVAL_REVISION
    )
    decisions_db = tmp_path / "temporary_decisions.db"
    approvals_db = tmp_path / "temporary_approvals.db"
    approvals = ApprovalLedger(approvals_db)

    # A passing audit alone neither records an approval nor publishes anything.
    state_before = workspace_review_state(
        decisions_path=decisions_db,
        approvals_path=approvals_db,
        review_id=sb.REVIEW_ID,
        revision=snapshot.digest,
        critique=candidate_audit,
    )
    assert state_before is None
    assert approvals.approvals(sb.REVIEW_ID) == []
    summary = summarise_workflow(finding_ids=[], decisions={}, resolutions={})
    permitted, reason = approval_allowed(
        summary,
        workflow="sow_draft",
        approved_revision="",
        current_revision=snapshot.digest,
        automated_blocking=0,
    )
    assert permitted is True and reason
    assert approvals.approvals(sb.REVIEW_ID) == []
    not_approved = evaluate_publication(
        mode=PublicationMode.LIVE,
        audit_passed=True,
        approved=False,
        review_outstanding=0,
    )
    assert not_approved.blocked
    assert not_approved.code is BlockCode.NOT_APPROVED

    # TEMPORARY synthetic reviewer record only, to prove the existing ledger flow.
    approvals.record(
        review_id=sb.REVIEW_ID,
        revision=snapshot.digest,
        reviewer="SYNTHETIC TEST REVIEWER — NOT A REAL PERSON OR REAL APPROVAL",
    )
    state_after = workspace_review_state(
        decisions_path=decisions_db,
        approvals_path=approvals_db,
        review_id=sb.REVIEW_ID,
        revision=snapshot.digest,
        critique=candidate_audit,
    )
    assert state_after == 0
    allowed = evaluate_publication(
        mode=PublicationMode.LIVE,
        audit_passed=True,
        approved=True,
        approved_snapshot=snapshot.digest,
        current_snapshot=snapshot,
        review_outstanding=state_after,
    )
    assert allowed.allowed
    assert allowed.snapshot == snapshot

    # A changed document produces a different digest and the old approval is stale.
    edited_document = copy.deepcopy(scenario["candidate_artifact"]["document"])
    edited_document["clauses"][0]["body"] += " Material edit."
    edited_snapshot = Snapshot.build(
        sow=edited_document,
        backlog=scenario["blueprint"]["blueprint"],
        plan={"calls": scenario["test_plan"]["plan"]["calls"]},
        destinations=["jira", "notion"],
        version=2,
        audit_id=sb.AUDIT_ID,
    )
    assert edited_snapshot.digest != snapshot.digest
    stale = evaluate_publication(
        mode=PublicationMode.LIVE,
        audit_passed=True,
        approved=True,
        approved_snapshot=snapshot.digest,
        current_snapshot=edited_snapshot,
        review_outstanding=state_after,
    )
    assert stale.blocked
    assert stale.code is BlockCode.VERSION_STALE
    stale_workspace = workspace_review_state(
        decisions_path=decisions_db,
        approvals_path=approvals_db,
        review_id=sb.REVIEW_ID,
        revision=edited_snapshot.digest,
        critique=candidate_audit,
    )
    assert stale_workspace is None

    # Approval never doubles as the separate provisioning confirmation.
    provisioning = ProvisioningLedger(tmp_path / "temporary_provisioning.db")
    assert not provisioning.confirmed(sb.REVIEW_ID, snapshot.digest)


def test_approval_binding_demo_labels_the_temporary_reviewer_and_writes_no_production_data(
    tmp_path,
) -> None:
    result = sb.approval_binding_demo(
        decisions_path=tmp_path / "decisions.db",
        approvals_path=tmp_path / "approvals.db",
    )
    assert result["state_before_approval"] is None
    assert result["approval_permitted_by_workflow_gate"] is True
    assert result["state_after_temporary_synthetic_approval"] == 0
    assert result["state_for_a_different_revision"] is None
    assert result["provisioning_confirmed"] is False
    assert result["production_writes"] == 0
    assert result["temporary_approvals"]
    revision, reviewer, _when = result["temporary_approvals"][0]
    assert revision == EXPECTED_APPROVAL_REVISION
    assert "SYNTHETIC TEST REVIEWER" in reviewer
    assert "NOT A REAL" in reviewer


def test_dry_run_is_allowed_while_live_remains_blocked_without_approval() -> None:
    dry_run = evaluate_publication(
        mode=PublicationMode.DRY_RUN,
        audit_passed=False,
    )
    assert dry_run.allowed
    live = evaluate_publication(
        mode=PublicationMode.LIVE,
        audit_passed=True,
        approved=False,
        review_outstanding=0,
    )
    assert live.blocked
    assert live.code is BlockCode.NOT_APPROVED
