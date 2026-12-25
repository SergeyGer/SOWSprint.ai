"""Phase 5.8A/B: unified audit status and mandatory severity calibration (deterministic, no live data)."""

from __future__ import annotations

from typing import Any

import pytest

from sowsprint.export.sow_pdf import revision_status_note
from sowsprint.models import (
    CriticFinding,
    FindingCategory,
    Severity,
    calibrate_severity,
    calibrate_severity_decision,
    is_mandatory_finding,
    mandatory_severity_rule,
)
from sowsprint.review.acceptance import evaluate_candidate
from sowsprint.review.audit_status import (
    AuditExecutionStatus,
    CandidateAcceptanceStatus,
    DocumentQualityStatus,
    HumanApprovalStatus,
    PublicationEligibility,
    audit_execution_status_of,
    audit_passed_value,
    audit_report_is_complete,
    audit_status_of,
    document_quality_status_of,
    publication_eligibility_of,
    unified_audit_status,
    verdict_layers_of,
)
from sowsprint.review.reprocess import reprocess_revision


def _finding(**overrides: Any) -> dict[str, Any]:
    values = {
        "category": "ambiguity",
        "severity": "medium",
        "location": "1",
        "description": "A residual ambiguity remains.",
        "remediation": "Clarify the clause.",
    }
    values.update(overrides)
    return values


def _critique(**overrides: Any) -> dict[str, Any]:
    values = {
        "audit_status": "PASS",
        "passed": True,
        "quality_score": 0.9,
        "grounding_ratio": 1.0,
        "hallucination_score": 0.0,
        "summary": "All mandatory checks completed.",
        "findings": [],
        "findings_complete": True,
        "degraded": False,
        "audit_trace": {"mandatory_checks_complete": True, "calibration": {"judge_findings": 0}},
    }
    values.update(overrides)
    return values


def test_complete_audit_with_findings_is_document_quality_fail_but_execution_pass() -> None:
    critique = _critique(
        quality_score=0.95,
        findings=[_finding(severity="medium")],
    )
    assert audit_execution_status_of(critique) is AuditExecutionStatus.PASS
    assert document_quality_status_of(critique) is DocumentQualityStatus.FAIL
    assert audit_status_of(critique).value == "FAIL"
    assert audit_passed_value(critique) is False
    assert audit_report_is_complete(critique) is True
    assert "Audit: FAIL" in revision_status_note({"revision": 0}, critique)
    assert "Audit: PASS" not in revision_status_note({"revision": 0}, critique)


def test_clean_audit_passes_quality_but_never_grants_approval_or_publication_by_itself() -> None:
    critique = _critique(quality_score=0.9)
    assert document_quality_status_of(critique) is DocumentQualityStatus.PASS
    status = unified_audit_status(critique)
    assert status == {
        "audit_execution_status": "PASS",
        "document_quality_status": "PASS",
        "candidate_acceptance_status": "NOT_EVALUATED",
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
    }
    # Only an explicit human approval can change publication eligibility.
    assert publication_eligibility_of(critique, human_approval_status="APPROVED") is PublicationEligibility.ELIGIBLE
    assert publication_eligibility_of(critique, human_approval_status="NOT_REQUESTED") is (
        PublicationEligibility.NOT_ELIGIBLE
    )
    assert HumanApprovalStatus.APPROVED.value == "APPROVED"
    assert CandidateAcceptanceStatus.NOT_EVALUATED.value == "NOT_EVALUATED"


def test_degraded_missing_and_summaryless_reports_are_never_positive() -> None:
    error = _critique(audit_status="ERROR", degraded=True, findings=None, passed=False)
    assert audit_execution_status_of(error) is AuditExecutionStatus.ERROR
    assert document_quality_status_of(error) is DocumentQualityStatus.UNVERIFIED
    assert audit_passed_value(error) is None

    incomplete = _critique(summary="", passed=True)
    assert audit_execution_status_of(incomplete) is AuditExecutionStatus.INCOMPLETE
    assert document_quality_status_of(incomplete) is DocumentQualityStatus.UNVERIFIED
    assert audit_passed_value(incomplete) is None

    no_findings_list = _critique(findings=None)
    assert audit_execution_status_of(no_findings_list) is AuditExecutionStatus.INCOMPLETE
    assert audit_report_is_complete(no_findings_list) is False


def test_verdict_layers_keep_raw_calibration_and_final_separate() -> None:
    critique = _critique(
        quality_score=0.7895,
        findings=[_finding(severity="medium")],
        raw_audit_verdict={
            "passed": False,
            "quality_score": 0.58,
            "findings_count": 7,
            "blocking_findings": 1,
            "source": "raw_structured_response",
        },
        calibration_record={"judge_quality_score": 0.58, "final_quality_score": 0.7895},
    )
    layers = verdict_layers_of(critique)
    assert layers["raw"]["passed"] is False
    assert layers["raw"]["quality_score"] == 0.58
    assert layers["raw"]["blocking_findings"] == 1
    assert layers["calibration"]["judge_quality_score"] == 0.58
    assert layers["final"]["document_quality_status"] == "FAIL"
    assert layers["final"]["audit_execution_status"] == "PASS"


def test_remaining_findings_do_not_reject_a_324_improving_candidate() -> None:
    decision = evaluate_candidate(
        parent=[
            {"severity": "high", "location": "4.1", "description": "M5 appears in acceptance"},
            {"severity": "medium", "location": "6.5", "description": "DPIA only before go-live"},
        ],
        candidate=[{"severity": "medium", "location": "6.5", "description": "DPIA only before go-live"}],
        fresh_audit_complete=True,
        audit_passed=True,
        protected_terms_intact=True,
        use_tracking=True,
    )
    assert decision.accepted
    assert decision.removed


@pytest.mark.parametrize(
    ("description", "rule_id"),
    [
        (
            "The high-risk deployment gate requires closure only of Customer-assigned gaps and could permit "
            "production use while Vendor-assigned gaps remain open.",
            "high_risk_ai_production_gating",
        ),
        (
            "The return-or-delete provision does not require deletion of existing copies when the Customer "
            "chooses return.",
            "personal_data_copy_return_deletion",
        ),
        (
            "The terms do not require equivalent data-protection obligations to be imposed on sub-processors.",
            "subprocessor_data_processing_obligations",
        ),
        (
            "The draft states fixed liability caps as agreed operative terms although REL-5 requires an "
            "unconfirmed cap to be marked TO BE CONFIRMED BY CLIENT.",
            "unconfirmed_liability_limits",
        ),
    ],
)
def test_mandatory_topics_are_never_downgraded_and_medium_is_escalated(description: str, rule_id: str) -> None:
    finding = CriticFinding(
        category=FindingCategory.COMPLIANCE_GAP,
        severity=Severity.MEDIUM,
        location="15",
        description=description,
        remediation="Fix the defect before enablement.",
    )
    assert mandatory_severity_rule(finding).rule_id == rule_id
    assert is_mandatory_finding(finding) is True
    decision = calibrate_severity_decision(finding)
    assert decision.before is Severity.MEDIUM
    assert decision.after is Severity.HIGH
    assert decision.action == "escalated"
    assert decision.rule_id == rule_id
    assert decision.rationale
    assert calibrate_severity(
        CriticFinding(
            category=FindingCategory.COMPLIANCE_GAP,
            severity=Severity.HIGH,
            location="15",
            description=description,
            remediation="Fix the defect before enablement.",
        )
    ).severity is Severity.HIGH


def test_ordinary_advisory_category_can_still_be_downgraded_with_a_recorded_rationale() -> None:
    finding = CriticFinding(
        category=FindingCategory.COMPLIANCE_GAP,
        severity=Severity.HIGH,
        location="19",
        description="The clause uses 'Confidential Information' without defining it.",
        remediation="Define the term.",
    )
    decision = calibrate_severity_decision(finding)
    assert decision.after is Severity.MEDIUM
    assert decision.action == "downgraded"
    assert decision.rule_id == "advisory_category_ceiling"
    assert "advisory" in decision.rationale
    assert decision.as_dict()["before"] == "high"
    assert decision.as_dict()["after"] == "medium"


def test_reprocessing_a_medium_mandatory_finding_fails_document_quality() -> None:
    parent_doc = {
        "clauses": [{"number": "15", "heading": "AI Act", "body": "The prediction feature is disabled.",
                     "citations": [], "locked": False}],
        "schedules": [],
        "retrieved_evidence_ids": [],
    }
    candidate_doc = parent_doc
    parent_critique = {
        "passed": False,
        "quality_score": 0.2,
        "grounding_ratio": 1.0,
        "summary": "A defect remains.",
        "findings": [_finding(severity="medium", location="15",
                              description="The high-risk production gate requires closure only of Customer-assigned gaps.")],
    }
    raw = [{
        "category": "compliance_gap",
        "severity": "medium",
        "location": "15",
        "description": "The high-risk production gate requires closure only of Customer-assigned gaps.",
        "evidence": "Clause 15.6.",
        "remediation": "Require all applicable mandatory conditions regardless of responsible party.",
    }]
    candidate_critique = {
        "passed": True,
        "quality_score": 0.9,
        "grounding_ratio": 1.0,
        "summary": "All mandatory checks completed.",
        "audit_status": "PASS",
        "findings": raw,
        "findings_complete": True,
        "audit_trace": {"mandatory_checks_complete": True, "raw_structured_response": {"findings": raw}},
    }
    report = reprocess_revision(
        candidate_revision=2,
        parent_revision=1,
        candidate_critique=candidate_critique,
        parent_critique=parent_critique,
        candidate_document=candidate_doc,
        parent_document=parent_doc,
        saved_validation={"ok": True, "total_value_intact": True, "currency_intact": True},
        saved_consistency={"ok": True},
    )
    assert report["final_programmatic_verdict"]["audit_execution_status"] == "PASS"
    assert report["final_programmatic_verdict"]["document_quality_status"] == "FAIL"
    assert report["calibration_5_8b"]["verdict"]["blocking_findings"] == 1
    assert report["calibration_5_8b"]["severity_decisions"][0]["action"] in {"escalated", "retained"}
