"""Audit status, document quality and eligibility rules (Phase 5.7; unified in Phase 5.8A).

The old model had one ``audit_status``.  That conflated three different questions:

* did the audit execute all mandatory checks (execution);
* does the document still contain active findings (document quality);
* which revision may be worked on, approved or published (acceptance, approval, publication).

A complete audit with findings used to be persisted as PASS as long as the judge's calibrated score cleared
0.72.  Phase 5.8A makes that impossible: a complete audit with any active finding is a document-quality FAIL,
while the execution itself is still PASS.  INCOMPLETE and ERROR execution is never positive, and a positive
document-quality result never grants human approval or publication eligibility.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from ..models import AuditStatus

#: The agreed quality bar.  Kept equal to the historical 0.72 threshold; Phase 5.8 did not move it.
QUALITY_PASS_THRESHOLD = 0.72


class AuditExecutionStatus(str, Enum):
    """Whether the audit process itself completed (all mandatory checks ran)."""

    PASS = "PASS"
    INCOMPLETE = "INCOMPLETE"
    ERROR = "ERROR"


class DocumentQualityStatus(str, Enum):
    """Whether the audited document itself may be considered free of unresolved findings."""

    PASS = "PASS"
    FAIL = "FAIL"
    UNVERIFIED = "UNVERIFIED"


class CandidateAcceptanceStatus(str, Enum):
    """#324 acceptance of a candidate as the current working revision (independent of approval/publication)."""

    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    NOT_EVALUATED = "NOT_EVALUATED"


class HumanApprovalStatus(str, Enum):
    """Human approval is a separate act; document quality never grants it."""

    NOT_REQUESTED = "NOT_REQUESTED"
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class PublicationEligibility(str, Enum):
    ELIGIBLE = "ELIGIBLE"
    NOT_ELIGIBLE = "NOT_ELIGIBLE"


def _enum_value(enum: type[Enum], value: Any, default: Enum) -> Enum:
    if isinstance(value, enum):
        return value
    text = str(value or "").strip().upper()
    if not text:
        return default
    try:
        return enum(text)
    except ValueError:
        return default


def audit_execution_status_of(critique: Any) -> AuditExecutionStatus:
    """Return PASS only when all mandatory checks completed and the report is usable.

    Degraded/error payloads are ERROR, missing or incomplete reports are INCOMPLETE.  A report with active
    findings can still have execution PASS; that is a document-quality question, answered separately.
    """
    if not isinstance(critique, dict) or not critique:
        return AuditExecutionStatus.INCOMPLETE
    explicit_raw = critique.get("audit_status")
    explicit: AuditStatus | None = None
    if explicit_raw:
        try:
            explicit = AuditStatus(str(explicit_raw).upper())
        except ValueError:
            return AuditExecutionStatus.ERROR
    trace = critique.get("audit_trace")
    if not isinstance(trace, dict):
        trace = {}
    if explicit is AuditStatus.ERROR:
        return AuditExecutionStatus.ERROR
    if bool(critique.get("degraded")) or str(critique.get("audit_error") or "").strip():
        return AuditExecutionStatus.ERROR
    if trace.get("mandatory_checks_complete") is False:
        return AuditExecutionStatus.ERROR
    if explicit is AuditStatus.INCOMPLETE:
        return AuditExecutionStatus.INCOMPLETE
    if "passed" not in critique or "findings" not in critique or critique.get("findings") is None:
        return AuditExecutionStatus.INCOMPLETE
    if critique.get("findings_complete") is False:
        return AuditExecutionStatus.INCOMPLETE
    if bool(critique.get("passed")) and not str(critique.get("summary") or "").strip():
        return AuditExecutionStatus.INCOMPLETE
    return AuditExecutionStatus.PASS


def document_quality_status_of(critique: Any) -> DocumentQualityStatus:
    """Document-quality verdict under the Phase 5.8A rules.

    A complete audit with any active finding is FAIL, regardless of the score or of a historical PASS label.
    PASS requires execution PASS, a finding list that is empty and complete, a positive verdict and the agreed
    quality threshold.  Unverifiable execution is UNVERIFIED, never PASS.
    """
    if audit_execution_status_of(critique) is not AuditExecutionStatus.PASS:
        return DocumentQualityStatus.UNVERIFIED
    findings = critique.get("findings")
    if not isinstance(findings, list):
        return DocumentQualityStatus.UNVERIFIED
    if findings:
        return DocumentQualityStatus.FAIL
    if critique.get("findings_complete") is False:
        return DocumentQualityStatus.UNVERIFIED
    if critique.get("passed") is not True:
        return DocumentQualityStatus.FAIL
    score = critique.get("quality_score")
    if score is not None:
        try:
            if float(score) < QUALITY_PASS_THRESHOLD:
                return DocumentQualityStatus.FAIL
        except (TypeError, ValueError):
            return DocumentQualityStatus.UNVERIFIED
    return DocumentQualityStatus.PASS


def audit_status_of(critique: Any) -> AuditStatus | None:
    """Backward-compatible single status, now derived from execution + document quality.

    A complete audit with findings is FAIL (not PASS).  Missing/empty reports remain ``None``.
    """
    if not isinstance(critique, dict) or not critique:
        return None
    execution = audit_execution_status_of(critique)
    if execution is AuditExecutionStatus.ERROR:
        return AuditStatus.ERROR
    if execution is AuditExecutionStatus.INCOMPLETE:
        return AuditStatus.INCOMPLETE
    if document_quality_status_of(critique) is DocumentQualityStatus.PASS:
        return AuditStatus.PASS
    return AuditStatus.FAIL


def audit_report_is_complete(critique: Any) -> bool:
    """True when the report is usable as a fresh audit (completed checks, possibly with violations)."""
    if not isinstance(critique, dict) or "findings" not in critique or "passed" not in critique:
        return False
    return audit_execution_status_of(critique) is AuditExecutionStatus.PASS


def audit_report_passed(critique: Any) -> bool | None:
    """Publication-style verdict: True only for a document-quality PASS, False for FAIL, None when unverified."""
    execution = audit_execution_status_of(critique)
    if execution is not AuditExecutionStatus.PASS:
        return None
    return document_quality_status_of(critique) is DocumentQualityStatus.PASS


def is_audit_pass(critique: Any) -> bool:
    return audit_report_passed(critique) is True and bool((critique or {}).get("passed"))


def audit_passed_value(critique: Any) -> bool | None:
    """Value for the persisted ``audit_passed`` column: True PASS, False FAIL, None unverified."""
    return audit_report_passed(critique)


def candidate_acceptance_status_of(critique: Any) -> CandidateAcceptanceStatus:
    """Read the #324 decision from a persisted report without inferring it from document quality."""
    if isinstance(critique, dict):
        explicit = _enum_value(
            CandidateAcceptanceStatus, critique.get("candidate_acceptance_status"), CandidateAcceptanceStatus.NOT_EVALUATED
        )
        if explicit is not CandidateAcceptanceStatus.NOT_EVALUATED:
            return explicit  # type: ignore[return-value]
        acceptance = critique.get("candidate_acceptance")
        if isinstance(acceptance, dict):
            if acceptance.get("accepted") is True:
                return CandidateAcceptanceStatus.ACCEPTED
            if acceptance.get("accepted") is False:
                return CandidateAcceptanceStatus.REJECTED
    return CandidateAcceptanceStatus.NOT_EVALUATED


def human_approval_status_of(critique: Any) -> HumanApprovalStatus:
    """Read explicit human approval; this system never derives it from a quality score."""
    if isinstance(critique, dict):
        explicit = critique.get("human_approval_status")
        if not explicit and isinstance(critique.get("human_approval"), dict):
            explicit = critique["human_approval"].get("status")
        return _enum_value(HumanApprovalStatus, explicit, HumanApprovalStatus.NOT_REQUESTED)  # type: ignore[return-value]
    return HumanApprovalStatus.NOT_REQUESTED


def publication_eligibility_of(
    critique: Any,
    *,
    human_approval_status: HumanApprovalStatus | str | None = None,
) -> PublicationEligibility:
    """Publication requires a positive quality verdict *and* explicit human approval.

    Positive document quality alone never makes a revision eligible.  Without an explicit human APPROVED state
    the answer is NOT_ELIGIBLE.
    """
    quality = document_quality_status_of(critique)
    approval = (
        _enum_value(HumanApprovalStatus, human_approval_status, HumanApprovalStatus.NOT_REQUESTED)
        if human_approval_status is not None
        else human_approval_status_of(critique)
    )
    if quality is DocumentQualityStatus.PASS and approval is HumanApprovalStatus.APPROVED:
        return PublicationEligibility.ELIGIBLE
    return PublicationEligibility.NOT_ELIGIBLE


def unified_audit_status(
    critique: Any,
    *,
    candidate_acceptance_status: CandidateAcceptanceStatus | str | None = None,
    human_approval_status: HumanApprovalStatus | str | None = None,
    publication_eligibility: PublicationEligibility | str | None = None,
) -> dict[str, str]:
    """Return the five separate Phase 5.8A fields for a persisted (or derived) audit report."""
    execution = audit_execution_status_of(critique)
    quality = document_quality_status_of(critique)
    candidate = (
        _enum_value(CandidateAcceptanceStatus, candidate_acceptance_status, CandidateAcceptanceStatus.NOT_EVALUATED)
        if candidate_acceptance_status is not None
        else candidate_acceptance_status_of(critique)
    )
    approval = (
        _enum_value(HumanApprovalStatus, human_approval_status, HumanApprovalStatus.NOT_REQUESTED)
        if human_approval_status is not None
        else human_approval_status_of(critique)
    )
    publication = (
        _enum_value(PublicationEligibility, publication_eligibility, PublicationEligibility.NOT_ELIGIBLE)
        if publication_eligibility is not None
        else publication_eligibility_of(critique, human_approval_status=approval)
    )
    return {
        "audit_execution_status": execution.value,
        "document_quality_status": quality.value,
        "candidate_acceptance_status": candidate.value,
        "human_approval_status": approval.value,
        "publication_eligibility": publication.value,
    }


def _raw_verdict(critique: dict[str, Any]) -> dict[str, Any]:
    raw = critique.get("raw_audit_verdict")
    if not isinstance(raw, dict) or not raw:
        trace = critique.get("audit_trace")
        raw = (trace or {}).get("raw_structured_response") if isinstance(trace, dict) else None
    if not isinstance(raw, dict):
        return {}
    findings = raw.get("findings") if isinstance(raw.get("findings"), list) else None
    if findings is not None:
        findings_count = len(findings)
        blocking = sum(
            1
            for finding in findings
            if isinstance(finding, dict)
            and str(finding.get("severity") or "").lower() in {"high", "critical"}
        )
    else:
        findings_count = raw.get("findings_count")
        blocking = raw.get("blocking_findings")
    return {
        "passed": raw.get("passed"),
        "quality_score": raw.get("quality_score"),
        "findings_count": findings_count,
        "blocking_findings": blocking,
        "source": raw.get("source") or "raw_structured_response",
    }


def _calibration(critique: dict[str, Any]) -> dict[str, Any]:
    calibration = critique.get("calibration")
    if not isinstance(calibration, dict) or not calibration:
        calibration = critique.get("calibration_record")
    if not isinstance(calibration, dict) or not calibration:
        trace = critique.get("audit_trace")
        calibration = (trace or {}).get("calibration") if isinstance(trace, dict) else None
    return dict(calibration) if isinstance(calibration, dict) else {}


def verdict_layers_of(critique: Any) -> dict[str, Any]:
    """Keep the raw model verdict, calibration record and final programmatic verdict separate."""
    if not isinstance(critique, dict):
        return {"raw": {}, "calibration": {}, "final": {}}
    final = {
        "passed": critique.get("passed"),
        "quality_score": critique.get("quality_score"),
        "findings_count": len(critique.get("findings") or [])
        if isinstance(critique.get("findings"), list)
        else None,
        "audit_execution_status": audit_execution_status_of(critique).value,
        "document_quality_status": document_quality_status_of(critique).value,
    }
    return {"raw": _raw_verdict(critique), "calibration": _calibration(critique), "final": final}


def error_audit_payload(
    error: str,
    *,
    run_id: str,
    revision: int,
    model: str = "",
    provider: str = "",
    audit_id: str = "",
) -> dict[str, Any]:
    """Explicitly unverified audit record for a failed/absent Critic call.

    It deliberately carries ``findings: None`` and ``findings_complete: False`` so a consumer cannot mistake a
    missing report for a clean report with zero findings.
    """
    reason = f"audit failed before a report was produced: {error}"
    return {
        "passed": False,
        "quality_score": None,
        "grounding_ratio": None,
        "hallucination_score": None,
        "summary": "",
        "findings": None,
        "findings_complete": False,
        "degraded": False,
        "audit_status": AuditStatus.ERROR.value,
        "audit_status_reason": reason,
        "audit_error": error,
        "audit_execution_status": AuditExecutionStatus.ERROR.value,
        "document_quality_status": DocumentQualityStatus.UNVERIFIED.value,
        "candidate_acceptance_status": CandidateAcceptanceStatus.NOT_EVALUATED.value,
        "human_approval_status": HumanApprovalStatus.NOT_REQUESTED.value,
        "publication_eligibility": PublicationEligibility.NOT_ELIGIBLE.value,
        "audit_trace": {
            "audit_status": AuditStatus.ERROR.value,
            "audit_status_reason": reason,
            "raw_structured_response": None,
            "normalization": {"changed": 0, "error": ""},
            "calibration": {},
            "deterministic_checks": [],
            "mandatory_checks_complete": False,
            "errors": [error],
            "identifiers": {
                "run_id": run_id,
                "revision": revision,
                "audit_id": audit_id,
                "model": model,
                "provider": provider,
            },
        },
    }


__all__ = [
    "QUALITY_PASS_THRESHOLD",
    "AuditExecutionStatus",
    "CandidateAcceptanceStatus",
    "DocumentQualityStatus",
    "HumanApprovalStatus",
    "PublicationEligibility",
    "audit_execution_status_of",
    "audit_passed_value",
    "audit_report_is_complete",
    "audit_report_passed",
    "audit_status_of",
    "candidate_acceptance_status_of",
    "document_quality_status_of",
    "error_audit_payload",
    "human_approval_status_of",
    "is_audit_pass",
    "publication_eligibility_of",
    "unified_audit_status",
    "verdict_layers_of",
]
