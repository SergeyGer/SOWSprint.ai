"""Candidate Acceptance for a corrected SOW (AI-REPAIR-01 Phase 2, #324).

A revised candidate becomes the current working revision only when the evidence supports it: a fresh full audit
assessed it, at least one specific defect is gone, no new blocking finding appeared, protected terms are intact
and nothing material regressed. A higher score or fewer findings is not enough by itself. Rejection keeps the
parent as the current revision and records the reason; acceptance is not human approval.
"""

from __future__ import annotations

from dataclasses import dataclass

#: Severities the critic treats as blocking.
BLOCKING_SEVERITIES = frozenset({"high", "critical"})


@dataclass(frozen=True)
class CandidateDecision:
    accepted: bool
    reason: str
    removed: tuple[str, ...] = ()
    persisting: tuple[str, ...] = ()
    new_findings: tuple[str, ...] = ()
    new_blockers: tuple[str, ...] = ()


def finding_key(finding: dict) -> str:
    """A stable identity for a finding across audit reports: its location and description."""
    location = str(finding.get("location") or "").strip()
    description = str(finding.get("description") or "").strip()
    return f"{location} :: {description}" if location else description


def _blocking(findings: list[dict]) -> set[str]:
    return {
        finding_key(f)
        for f in findings
        if str(f.get("severity") or "").strip().lower() in BLOCKING_SEVERITIES
    }


def evaluate_candidate(
    *,
    parent: list[dict],
    candidate: list[dict],
    fresh_audit_complete: bool,
    audit_passed: bool,
    protected_terms_intact: bool,
    material_regression: bool = False,
) -> CandidateDecision:
    """Decide whether a candidate may replace its parent as the current working revision."""
    parent_map = {finding_key(f): f for f in parent}
    candidate_map = {finding_key(f): f for f in candidate}
    removed = tuple(sorted(parent_map.keys() - candidate_map.keys()))
    persisting = tuple(sorted(parent_map.keys() & candidate_map.keys()))
    new_findings = tuple(sorted(candidate_map.keys() - parent_map.keys()))
    new_blockers = tuple(sorted(_blocking(candidate) - _blocking(parent)))

    if not fresh_audit_complete:
        return CandidateDecision(False, "no complete fresh audit of the candidate", removed, persisting,
                                 new_findings, new_blockers)
    if not protected_terms_intact:
        return CandidateDecision(False, "a protected term was not preserved", removed, persisting,
                                 new_findings, new_blockers)
    if material_regression:
        return CandidateDecision(False, "a material regression was detected", removed, persisting,
                                 new_findings, new_blockers)
    if new_blockers:
        return CandidateDecision(False, "the candidate introduces new blocking findings", removed, persisting,
                                 new_findings, new_blockers)
    if not removed:
        return CandidateDecision(False, "no specific defect was removed (score or count alone is not progress)",
                                 removed, persisting, new_findings, new_blockers)
    if audit_passed and candidate:
        return CandidateDecision(False, "the audit passed but still reports findings", removed, persisting,
                                 new_findings, new_blockers)
    if not audit_passed and any(str(f.get("severity") or "").lower() in BLOCKING_SEVERITIES for f in candidate):
        return CandidateDecision(False, "the candidate still fails on blocking findings", removed, persisting,
                                 new_findings, new_blockers)
    return CandidateDecision(True, f"removed {len(removed)} specific defect(s); no new blockers", removed,
                             persisting, new_findings, new_blockers)
