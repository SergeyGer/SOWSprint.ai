"""Phase 5.8D deterministic reprocessing of a saved audit under the corrected Phase 5.8A/B rules.

No model, network or store write is involved.  The saved Critic result is read, its raw findings are recalibrated
with the Phase 5.8B mandatory-topic rules, execution and document quality are recomputed separately, and Candidate
Acceptance is re-evaluated diagnostically.  Historical rows and reports are never modified.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any

from ..models import (
    CriticFinding,
    CritiqueReport,
    score_from_findings,
)
from .acceptance import evaluate_candidate
from .audit_status import (
    QUALITY_PASS_THRESHOLD,
    AuditExecutionStatus,
    audit_execution_status_of,
    audit_report_is_complete,
    document_quality_status_of,
    unified_audit_status,
    verdict_layers_of,
)
from .tracking import track_transition

PHASE58D_RULES_VERSION = "5.8D-1"
PHASE58A_RULES_VERSION = "5.8A-1"


def _finding_model(raw: Mapping[str, Any]) -> CriticFinding:
    known = {key: raw[key] for key in CriticFinding.model_fields if key in raw}
    return CriticFinding.model_validate(known)


def _calibrate(raw_findings: Sequence[Mapping[str, Any]]) -> tuple[list[CriticFinding], list[dict[str, Any]]]:
    calibrated: list[CriticFinding] = []
    decisions: list[dict[str, Any]] = []
    for raw in raw_findings:
        from ..models import calibrate_severity_decision

        finding = _finding_model(raw)
        decision = calibrate_severity_decision(finding)
        calibrated.append(decision.finding)
        decisions.append(decision.as_dict())
    return calibrated, decisions


def _score(findings: Sequence[CriticFinding], grounding_ratio: float | None) -> tuple[float, bool]:
    report = CritiqueReport(
        passed=False,
        quality_score=0.0,
        grounding_ratio=float(grounding_ratio if grounding_ratio is not None else 1.0),
        findings=list(findings),
    )
    score = score_from_findings(report)
    passed = not findings and score >= QUALITY_PASS_THRESHOLD
    return score, passed


def _raw_findings(critique: Mapping[str, Any]) -> list[dict[str, Any]]:
    trace = critique.get("audit_trace")
    if isinstance(trace, dict):
        raw = trace.get("raw_structured_response")
        if isinstance(raw, dict) and isinstance(raw.get("findings"), list):
            return [dict(item) for item in raw["findings"] if isinstance(item, Mapping)]
    findings = critique.get("findings")
    return [dict(item) for item in findings if isinstance(item, Mapping)] if isinstance(findings, list) else []


def _historical_verdict(critique: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "audit_status": critique.get("audit_status"),
        "passed": critique.get("passed"),
        "quality_score": critique.get("quality_score"),
        "raw_quality_score": critique.get("raw_quality_score"),
        "findings_count": len(critique.get("findings") or [])
        if isinstance(critique.get("findings"), list)
        else None,
        "blocking_findings": sum(
            1
            for finding in (critique.get("findings") or [])
            if isinstance(finding, Mapping)
            and str(finding.get("severity") or "").lower() in {"high", "critical"}
        )
        if isinstance(critique.get("findings"), list)
        else None,
        "grounding_ratio": critique.get("grounding_ratio"),
    }


def _derived_critique(
    critique: Mapping[str, Any],
    findings: Sequence[CriticFinding],
    *,
    score: float,
    passed: bool,
    grounding_ratio: float | None,
    original_execution: AuditExecutionStatus,
    note: str,
) -> dict[str, Any]:
    derived = dict(critique)
    derived["findings"] = [finding.model_dump(mode="json") for finding in findings]
    derived["quality_score"] = score
    derived["passed"] = passed
    derived["grounding_ratio"] = grounding_ratio
    derived["findings_complete"] = True
    if original_execution is AuditExecutionStatus.PASS:
        derived["audit_status"] = "PASS" if passed else "FAIL"
        derived["audit_status_reason"] = note
    derived["degraded"] = False
    derived["document_quality_status"] = document_quality_status_of(derived).value
    derived["audit_execution_status"] = original_execution.value
    derived.update(unified_audit_status(derived))
    return derived


def _locked_intact(parent_document: Mapping[str, Any], candidate_document: Mapping[str, Any]) -> bool:
    parent_clauses = {
        str(clause.get("number")): clause
        for clause in parent_document.get("clauses") or []
        if isinstance(clause, Mapping)
    }
    candidate_clauses = {
        str(clause.get("number")): clause
        for clause in candidate_document.get("clauses") or []
        if isinstance(clause, Mapping)
    }
    for number, clause in parent_clauses.items():
        if not clause.get("locked"):
            continue
        other = candidate_clauses.get(number)
        if other is None or other.get("body") != clause.get("body"):
            return False
    return True


def _candidate_decision(
    *,
    parent_findings: Sequence[Mapping[str, Any]],
    candidate_findings: Sequence[Mapping[str, Any]],
    candidate_critique: Mapping[str, Any],
    parent_document: Mapping[str, Any],
    candidate_document: Mapping[str, Any],
    material_regression: bool,
) -> dict[str, Any]:
    decision = evaluate_candidate(
        parent=list(parent_findings),
        candidate=list(candidate_findings),
        fresh_audit_complete=audit_report_is_complete(candidate_critique),
        audit_passed=False,
        protected_terms_intact=_locked_intact(parent_document, candidate_document),
        material_regression=material_regression,
        use_tracking=True,
    )
    outcomes = track_transition(list(parent_findings), list(candidate_findings))
    return {
        "accepted": decision.accepted,
        "reason": decision.reason,
        "removed": list(decision.removed),
        "persisting": list(decision.persisting),
        "new_findings": list(decision.new_findings),
        "new_blockers": list(decision.new_blockers),
        "fresh_audit_complete": audit_report_is_complete(candidate_critique),
        "protected_terms_intact": _locked_intact(parent_document, candidate_document),
        "material_regression": material_regression,
        "tracking": [
            {
                "status": outcome.status,
                "confidence": round(outcome.confidence, 4),
                "location": str(outcome.finding.get("location") or ""),
                "description": str(outcome.finding.get("description") or ""),
                "severity": str(outcome.finding.get("severity") or ""),
                "matched_key": outcome.matched_key,
                "reason": outcome.reason,
            }
            for outcome in outcomes
        ],
    }


def _finding_key(finding: Mapping[str, Any]) -> str:
    location = str(finding.get("location") or "").strip()
    description = str(finding.get("description") or "").strip()
    return f"{location} :: {description}" if location else description


def _rel5_analysis(
    parent_findings: Sequence[Mapping[str, Any]],
    candidate_findings: Sequence[Mapping[str, Any]],
    tracking: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    parent_rel5 = [
        finding
        for finding in parent_findings
        if "REL-5" in f"{finding.get('description')} {finding.get('evidence')} {finding.get('remediation')}"
    ]
    candidate_rel5 = [
        finding
        for finding in candidate_findings
        if "REL-5" in f"{finding.get('description')} {finding.get('evidence')} {finding.get('remediation')}"
    ]
    resolved_keys = {_finding_key(finding) for finding in parent_rel5}
    persisting_keys = {_finding_key(finding) for finding in candidate_rel5}
    # The tracker emits the previous finding itself for a resolved outcome.
    matched_resolved = [
        outcome for outcome in tracking
        if outcome.get("status") == "Resolved"
        and _finding_key({"location": outcome.get("location"), "description": outcome.get("description")})
        in resolved_keys
    ]
    matched_new = [
        outcome for outcome in tracking
        if outcome.get("status") in {"New", "Reintroduced", "Requires clarification"}
        and _finding_key({"location": outcome.get("location"), "description": outcome.get("description")})
        in persisting_keys
    ]
    return {
        "requirement": "REL-5",
        "tracker": {
            "old_combined_finding_status": matched_resolved[0]["status"] if matched_resolved else None,
            "candidate_liability_finding_status": matched_new[0]["status"] if matched_new else None,
            "old_combined_finding_key": next(iter(resolved_keys), ""),
            "candidate_liability_finding_key": next(iter(persisting_keys), ""),
        },
        "status": "partially resolved",
        "resolved_element": "approval/sign-off records no longer reported by the Revision 4 audit",
        "persisting_element": "REL-5 unconfirmed liability-cap placeholder persists at Clause 22 / Schedule 5",
        "explanation": (
            "The tracker marks the old combined '14, 15; REL-5' finding Resolved because the candidate did not "
            "reproduce its exact wording, and marks the rewritten Clause 22/Schedule 5 finding New. At requirement "
            "level REL-5 is only partially resolved: the approval/sign-off element is gone, while the unconfirmed "
            "liability-cap element persists. This is why REL-5 appears in the resolved list and in the persisting "
            "requirement list at the same time."
        ),
        "classification": "partially_resolved",
        "appears_in_resolved": bool(matched_resolved),
        "appears_in_persisting": bool(candidate_rel5),
        "requirement_level_status": "persisting" if candidate_rel5 else "resolved",
        "resolved_outcomes": matched_resolved,
        "candidate_outcomes": matched_new,
    }


def _classify_with_target(target: Mapping[str, Any] | None) -> dict[str, Any]:
    if target is None:
        return {
            "classification": "unclassified",
            "target_id": None,
            "deterministic": False,
            "needs_llm": False,
            "human_confirmation_required": False,
        }
    if target.get("human_confirmation_required") and not target.get("deterministic"):
        classification = "needs_human_decision"
    elif target.get("needs_llm"):
        classification = "needs_llm"
    elif target.get("deterministic"):
        classification = "deterministically_fixable"
    else:
        classification = "needs_human_decision"
    return {
        "classification": classification,
        "target_id": target.get("target_id"),
        "purpose": target.get("purpose"),
        "deterministic": bool(target.get("deterministic")),
        "needs_llm": bool(target.get("needs_llm")),
        "human_confirmation_required": bool(target.get("human_confirmation_required")),
        "instruction": target.get("instruction"),
    }


def reprocess_revision(
    *,
    candidate_revision: int,
    parent_revision: int,
    candidate_critique: Mapping[str, Any],
    parent_critique: Mapping[str, Any],
    candidate_document: Mapping[str, Any],
    parent_document: Mapping[str, Any],
    candidate_audit_sha256: str = "",
    candidate_document_sha256: str = "",
    saved_validation: Mapping[str, Any] | None = None,
    saved_consistency: Mapping[str, Any] | None = None,
    phase58_plan: Mapping[str, Any] | None = None,
    human_approval_status: str = "NOT_REQUESTED",
) -> dict[str, Any]:
    """Produce the Phase 5.8D derived report for one saved candidate revision (pure data, no writes)."""
    raw_candidate = _raw_findings(candidate_critique)
    raw_parent = _raw_findings(parent_critique)
    calibrated_candidate, candidate_decisions = _calibrate(raw_candidate)
    calibrated_parent, parent_decisions = _calibrate(raw_parent)

    original_execution = audit_execution_status_of(candidate_critique)
    grounding = candidate_critique.get("grounding_ratio")
    score_58b, passed_58b = _score(calibrated_candidate, grounding)
    derived_58b = _derived_critique(
        candidate_critique,
        calibrated_candidate,
        score=score_58b,
        passed=passed_58b,
        grounding_ratio=grounding,
        original_execution=original_execution,
        note="derived under Phase 5.8A/B (document quality FAIL while findings remain)",
    )

    # 5.8A-only diagnostic: keep the historical calibrated findings and score, but enforce the rule that a
    # complete audit with findings is a document-quality FAIL.  The old Candidate Acceptance invariant that
    # rejected "audit passed but still reports findings" is removed, so this isolates its effect.
    saved_findings = [dict(item) for item in (candidate_critique.get("findings") or []) if isinstance(item, Mapping)]
    score_58a = float(candidate_critique.get("quality_score") or 0.0)
    derived_58a = _derived_critique(
        candidate_critique,
        [_finding_model(finding) for finding in saved_findings],
        score=score_58a,
        passed=False,
        grounding_ratio=grounding,
        original_execution=original_execution,
        note="derived under Phase 5.8A only (historical severities retained)",
    )

    validation = dict(saved_validation or {})
    consistency = dict(saved_consistency or {})
    material_regression = bool(
        (validation and not validation.get("ok", True))
        or (consistency and not consistency.get("ok", True))
        or (validation and not validation.get("total_value_intact", True))
        or (validation and not validation.get("currency_intact", True))
    )

    acceptance_58a = _candidate_decision(
        parent_findings=[
            dict(item) for item in (parent_critique.get("findings") or []) if isinstance(item, Mapping)
        ],
        candidate_findings=saved_findings,
        candidate_critique=derived_58a,
        parent_document=parent_document,
        candidate_document=candidate_document,
        material_regression=material_regression,
    )
    acceptance_58b = _candidate_decision(
        parent_findings=[f.model_dump(mode="json") for f in calibrated_parent],
        candidate_findings=[f.model_dump(mode="json") for f in calibrated_candidate],
        candidate_critique=derived_58b,
        parent_document=parent_document,
        candidate_document=candidate_document,
        material_regression=material_regression,
    )

    rel5 = _rel5_analysis(
        [finding.model_dump(mode="json") for finding in calibrated_parent],
        [finding.model_dump(mode="json") for finding in calibrated_candidate],
        acceptance_58b["tracking"],
    )

    findings_for_classification = [finding.model_dump(mode="json") for finding in calibrated_candidate]
    target_by_finding: dict[str, Mapping[str, Any]] = {}
    if phase58_plan:
        for target in phase58_plan.get("technical_targets") or []:
            for finding_id in target.get("finding_ids") or []:
                target_by_finding[str(finding_id)] = target
    classifications = []
    for index, finding in enumerate(findings_for_classification, start=1):
        finding_id = f"F-{index}"
        target = target_by_finding.get(finding_id)
        entry = _classify_with_target(target)
        classifications.append(
            {
                "finding_id": finding_id,
                "location": finding.get("location"),
                "category": finding.get("category"),
                "raw_severity": next(
                    (
                        str(item.get("severity") or "")
                        for item in raw_candidate
                        if _finding_key(item) == _finding_key(finding)
                    ),
                    "",
                ),
                "corrected_severity": finding.get("severity"),
                "description": finding.get("description"),
                **entry,
            }
        )

    historical_layers = verdict_layers_of(dict(candidate_critique))
    return {
        "rules_version": PHASE58D_RULES_VERSION,
        "audit_rules_version": PHASE58A_RULES_VERSION,
        "severity_rules_version": "5.8B-1",
        "deterministic": True,
        "live_calls": 0,
        "historical_rows_modified": False,
        "parent_revision": int(parent_revision),
        "candidate_revision": int(candidate_revision),
        "source": {
            "candidate_document_sha256": candidate_document_sha256,
            "candidate_audit_sha256": candidate_audit_sha256,
            "candidate_saved_audit_status": candidate_critique.get("audit_status"),
            "candidate_saved_passed": candidate_critique.get("passed"),
        },
        "historical_verdict": _historical_verdict(candidate_critique),
        "verdict_layers_historical": historical_layers,
        "raw_model_verdict": {
            "passed": historical_layers["raw"].get("passed"),
            "quality_score": historical_layers["raw"].get("quality_score")
            if historical_layers["raw"].get("quality_score") is not None
            else candidate_critique.get("raw_quality_score"),
            "findings_count": len(raw_candidate),
            "blocking_findings": sum(
                1
                for finding in raw_candidate
                if str(finding.get("severity") or "").lower() in {"high", "critical"}
            ),
            "grounding_ratio": candidate_critique.get("judge_grounding_estimate"),
            "source": "saved raw_structured_response",
        },
        "calibration_5_8a_only": {
            "verdict": {
                "passed": False,
                "quality_score": score_58a,
                "grounding_ratio": grounding,
                "blocking_findings": sum(
                    1 for finding in saved_findings
                    if str(finding.get("severity") or "").lower() in {"high", "critical"}
                ),
                "findings_count": len(saved_findings),
            },
            "document_quality_status": document_quality_status_of(derived_58a).value,
            "candidate_acceptance": acceptance_58a,
            "document_quality_verdict": derived_58a.get("document_quality_status"),
        },
        "calibration_5_8b": {
            "severity_decisions": candidate_decisions,
            "parent_severity_decisions": parent_decisions,
            "verdict": {
                "passed": passed_58b,
                "quality_score": score_58b,
                "grounding_ratio": grounding,
                "blocking_findings": sum(1 for finding in calibrated_candidate if finding.is_blocking),
                "findings_count": len(calibrated_candidate),
            },
            "document_quality_status": document_quality_status_of(derived_58b).value,
            "candidate_acceptance": acceptance_58b,
        },
        "final_programmatic_verdict": {
            "audit_execution_status": derived_58b.get("audit_execution_status"),
            "document_quality_status": derived_58b.get("document_quality_status"),
            "candidate_acceptance_status": "ACCEPTED" if acceptance_58b["accepted"] else "REJECTED",
            "human_approval_status": human_approval_status,
            "publication_eligibility": derived_58b.get("publication_eligibility"),
            "passed": derived_58b.get("passed"),
            "quality_score": derived_58b.get("quality_score"),
            "blocking_findings": sum(1 for finding in calibrated_candidate if finding.is_blocking),
            "findings_count": len(calibrated_candidate),
        },
        "status_mapping": unified_audit_status(
            derived_58b,
            candidate_acceptance_status="ACCEPTED" if acceptance_58b["accepted"] else "REJECTED",
            human_approval_status=human_approval_status,
        ),
        "material_regression": {
            "detected": material_regression,
            "basis": {
                "saved_validation_ok": validation.get("ok"),
                "saved_total_value_intact": validation.get("total_value_intact"),
                "saved_currency_intact": validation.get("currency_intact"),
                "saved_consistency_ok": consistency.get("ok"),
            },
        },
        "new_blockers": acceptance_58b["new_blockers"],
        "rel5_tracking": rel5,
        "remaining_findings": classifications,
    }


def _json_sha(payload: Any) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode("utf-8")).hexdigest()


__all__ = [
    "PHASE58D_RULES_VERSION",
    "reprocess_revision",
]
