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


#: Phase 5.15B audit-completeness taxonomy.  Candidate Acceptance keeps its blocking rule;
#: this taxonomy records *when* a finding originated, not whether it blocks acceptance.
RESOLVED = "Resolved"
PERSISTING = "Persisting"
NEWLY_DETECTED_EXISTING = "Newly detected existing"
INTRODUCED_REGRESSION = "Introduced regression"
UNCERTAIN = "Uncertain"
FINDING_ORIGIN_STATUSES = (
    RESOLVED,
    PERSISTING,
    NEWLY_DETECTED_EXISTING,
    INTRODUCED_REGRESSION,
    UNCERTAIN,
)


@dataclass(frozen=True)
class FindingOriginClassification:
    finding: dict
    status: str
    matched_key: str = ""
    confidence: float = 0.0
    rationale: str = ""
    origin_evidence: str = ""


def classify_finding_origin(
    *,
    previous: list[dict],
    current: list[dict],
    earlier: list[dict] | None = None,
    pre_existing: dict[str, bool] | None = None,
) -> list[FindingOriginClassification]:
    """Classify current findings and resolved prior findings into the five origin states.

    ``pre_existing`` maps a current finding key to the verified fact that the objectional
    wording already existed in the parent document.  Without that evidence a new-looking
    finding is ``Uncertain`` rather than being guessed as newly detected or as a regression.
    The function reuses the conservative Phase 4 tracking matcher, so a reworded finding is
    never silently counted as resolved.
    """
    from . import tracking

    flags = pre_existing or {}
    outcomes = tracking.track_transition(previous, current, earlier=earlier)
    current_outcomes = outcomes[: len(current)]
    prior_outcomes = outcomes[len(current) :]
    classified: list[FindingOriginClassification] = []
    for outcome in current_outcomes:
        finding = outcome.finding
        key = finding_key(finding)
        status = outcome.status
        if status in (tracking.PERSISTING, tracking.PARTIALLY_RESOLVED):
            classified.append(
                FindingOriginClassification(
                    finding=finding,
                    status=PERSISTING,
                    matched_key=outcome.matched_key,
                    confidence=outcome.confidence,
                    rationale=(
                        "the same defect was reported in the previous audit"
                        if status == tracking.PERSISTING
                        else "wording, clause number or section changed but the defect persists"
                    ),
                    origin_evidence=outcome.reason,
                )
            )
        elif status == tracking.UNCERTAIN:
            classified.append(
                FindingOriginClassification(
                    finding=finding,
                    status=UNCERTAIN,
                    matched_key=outcome.matched_key,
                    confidence=outcome.confidence,
                    rationale="possible re-description; human review required",
                    origin_evidence=outcome.reason,
                )
            )
        else:
            verified = flags.get(key)
            if verified is True:
                classified.append(
                    FindingOriginClassification(
                        finding=finding,
                        status=NEWLY_DETECTED_EXISTING,
                        matched_key=outcome.matched_key,
                        confidence=outcome.confidence,
                        rationale=(
                            "the audited wording already existed in the parent revision but was "
                            "not reported in the previous audit"
                        ),
                        origin_evidence="verified pre-existing parent text",
                    )
                )
            elif verified is False:
                classified.append(
                    FindingOriginClassification(
                        finding=finding,
                        status=INTRODUCED_REGRESSION,
                        matched_key=outcome.matched_key,
                        confidence=outcome.confidence,
                        rationale=(
                            "the audited wording was absent from the parent revision; the "
                            "candidate introduced it"
                        ),
                        origin_evidence="verified new candidate text",
                    )
                )
            elif status in (tracking.NEW, tracking.REQUIRES_CLARIFICATION):
                classified.append(
                    FindingOriginClassification(
                        finding=finding,
                        status=UNCERTAIN,
                        matched_key=outcome.matched_key,
                        confidence=outcome.confidence,
                        rationale=(
                            "no previous audit match and no verified parent-text evidence; origin "
                            "not determined"
                        ),
                        origin_evidence=outcome.reason,
                    )
                )
            elif status == tracking.REINTRODUCED:
                classified.append(
                    FindingOriginClassification(
                        finding=finding,
                        status=UNCERTAIN,
                        matched_key=outcome.matched_key,
                        confidence=outcome.confidence,
                        rationale=(
                            "the finding resembles an earlier revision finding but the revision "
                            "that introduced it is not proven"
                        ),
                        origin_evidence=outcome.reason,
                    )
                )
            else:
                classified.append(
                    FindingOriginClassification(
                        finding=finding,
                        status=UNCERTAIN,
                        matched_key=outcome.matched_key,
                        confidence=outcome.confidence,
                        rationale="origin not determined",
                        origin_evidence=outcome.reason,
                    )
                )
    for outcome in prior_outcomes:
        if outcome.status == tracking.RESOLVED:
            classified.append(
                FindingOriginClassification(
                    finding=outcome.finding,
                    status=RESOLVED,
                    matched_key=outcome.matched_key,
                    confidence=outcome.confidence,
                    rationale="absent from the current revision and no plausible re-description",
                    origin_evidence=outcome.reason,
                )
            )
        elif outcome.status == tracking.UNCERTAIN:
            classified.append(
                FindingOriginClassification(
                    finding=outcome.finding,
                    status=UNCERTAIN,
                    matched_key=outcome.matched_key,
                    confidence=outcome.confidence,
                    rationale="possibly re-described by a current finding; human review required",
                    origin_evidence=outcome.reason,
                )
            )
    return classified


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
    use_tracking: bool = False,
) -> CandidateDecision:
    """Decide whether a candidate may replace its parent as the current working revision.

    With ``use_tracking=True`` (automatic repair loop, Phase 4), a reworded, renumbered or moved defect is the same
    defect: it is never counted as removed and a persisting blocker is never counted as new. Without it the historical
    exact-key comparison is used (manual revision tests rely on that behaviour).
    """
    if use_tracking:
        from .tracking import NEW, REINTRODUCED, REQUIRES_CLARIFICATION, RESOLVED, track_transition

        outcomes = track_transition(parent, candidate)

        def _is_new(outcome) -> bool:
            return outcome.status in (NEW, REINTRODUCED) or (
                outcome.status == REQUIRES_CLARIFICATION and not outcome.matched_key
            )

        # The candidate findings are the actual findings under classification.  Count each
        # candidate finding exactly once, either as persisting (matched to the parent) or new.
        # The reverse pass can add an "uncertain possible re-description" outcome for a parent
        # finding; that entry is not a candidate finding and must not also be reported as
        # persisting while its candidate counterpart is reported as new (Phase 5.14C dedupe).
        current_outcomes = outcomes[: len(candidate)]
        candidate_keys = {finding_key(item) for item in candidate}
        removed = tuple(sorted({finding_key(o.finding) for o in outcomes if o.status == RESOLVED}))
        persisting = tuple(sorted({
            finding_key(o.finding) for o in current_outcomes
            if o.matched_key and not _is_new(o)
        } & candidate_keys))
        new_findings = tuple(sorted({
            finding_key(o.finding) for o in current_outcomes if _is_new(o)
        } & candidate_keys))
        if set(persisting) & set(new_findings):  # defensive: classification must be unique
            raise RuntimeError("a finding was classified as both persisting and new")
        parent_by_key = {finding_key(f): f for f in parent}
        escalated = {
            finding_key(o.finding) for o in outcomes
            if o.matched_key and str(o.finding.get("severity") or "").lower() in BLOCKING_SEVERITIES
            and str((parent_by_key.get(o.matched_key) or {}).get("severity") or "").lower() not in BLOCKING_SEVERITIES
        }
        new_blockers = tuple(sorted({
            finding_key(o.finding) for o in outcomes
            if _is_new(o) and str(o.finding.get("severity") or "").lower() in BLOCKING_SEVERITIES
        } | escalated))
    else:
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
    # Phase 5.8A: document quality and candidate acceptance are separate questions.  A document-quality FAIL
    # because findings remain does not, by itself, reject an otherwise improving candidate; #324 requires a fresh
    # complete audit, a removed defect, no new blocker, protected terms and no material regression.  The old
    # "audit passed but still reports findings" guard moved to document_quality_status_of(), where a report with
    # findings can no longer be recorded as PASS.  ``audit_passed`` is kept in the signature for compatibility.
    return CandidateDecision(True, f"removed {len(removed)} specific defect(s); no new blockers", removed,
                             persisting, new_findings, new_blockers)


@dataclass(frozen=True)
class RevisionSelection:
    """Which document remains the current working revision after a candidate was audited (#322/#324)."""

    decision: CandidateDecision
    current_document: dict
    current_critique: dict | None
    candidate_accepted: bool


def select_revision(
    *,
    parent_document: dict,
    parent_critique: dict | None,
    candidate_document: dict,
    candidate_critique: dict | None,
    protected_terms_intact: bool,
    material_regression: bool = False,
) -> RevisionSelection:
    """Choose the current revision: the accepted candidate, or the parent when the candidate is rejected.

    A candidate is never accepted without a fresh complete, non-degraded audit with a substantive summary. The
    parent keeps its own critique; a rejected candidate is not made current, but the caller can still store it in
    history with the decision's reason.
    """
    from .audit_status import audit_report_is_complete, is_audit_pass

    fresh = audit_report_is_complete(candidate_critique)
    decision = evaluate_candidate(
        parent=list((parent_critique or {}).get("findings") or []),
        candidate=list((candidate_critique or {}).get("findings") or []),
        fresh_audit_complete=fresh,
        audit_passed=is_audit_pass(candidate_critique) if fresh else False,
        protected_terms_intact=protected_terms_intact,
        material_regression=material_regression,
        use_tracking=True,
    )
    if decision.accepted:
        return RevisionSelection(decision, candidate_document, candidate_critique, True)
    return RevisionSelection(decision, parent_document, parent_critique, False)
