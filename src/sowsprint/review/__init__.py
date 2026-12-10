"""Reviewer decisions, and the inspection that has to come before one.

Why the two live together
-------------------------
A decision button with nothing behind it is a signature on an unseen document. The rule this module
enforces is that a decision names the revision it was taken against, and that every finding shown
before the decision resolved to a source span **in that revision**. If the document moved between
reading and approving, the approval did not move with it.

What is enforced, and where
---------------------------
* **Approval is blocked while a blocking finding is unresolved.** The publication policy already
  refuses to provision without an approval; this refuses to *record* one that contradicts what the
  reviewer was shown.
* **A decision names a revision and a snapshot hash**, not just a run. "Approved" without a version
  is a boolean that becomes false the moment the contract changes.
* **Approval is only available when the publication policy would allow it.** The same
  `evaluate_publication` that gates provisioning gates the decision, so there is one rule and not
  two that can disagree.

What it does not do
-------------------
It does not verify the evidence. That is `rag.verification`; this module consumes its verdicts and
resolves their citations against stored versions. Keeping them apart is what lets a decision be
checked years later: the evidence was judged by one component, and recorded by another.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from ..observability.logging import get_logger
from ..policy import BlockCode, evaluate_publication
from ..rag.resolve import Citation, Resolution, ResolutionStatus, resolve_citation
from ..storage.store import DecisionKind, DecisionRecord, RevisionRecord, RunRecord, RunStore

log = get_logger(__name__)


class ReviewError(RuntimeError):
    """Raised when a decision would record something the reviewer was not shown."""


class Decision(str, Enum):
    """What a reviewer can do. Three, not two: "request changes" is not a rejection."""

    ACCEPT = "accept"
    FLAG = "flag"
    REQUEST_REVISION = "request_revision"

    @property
    def label(self) -> str:
        return {
            Decision.ACCEPT: "Accept this version",
            Decision.FLAG: "Flag for discussion",
            Decision.REQUEST_REVISION: "Request a revision",
        }[self]

    @property
    def blocks_approval(self) -> bool:
        """Only acceptance is an approval. A flag is explicitly not one."""
        return self is Decision.ACCEPT


@dataclass(frozen=True)
class DecisionRequest:
    """What the interface collected from the reviewer."""

    decision: Decision
    actor_id: str
    note: str = ""


@dataclass
class InspectionResult:
    """The evidence behind one finding, resolved against the revision it was written about."""

    clause_id: str
    detail: str
    severity: str
    status: str
    findings_evidence: list[tuple[Citation, Resolution]] = field(default_factory=list)
    #: Evidence that argues against the finding's claim. Shown alongside the supporting evidence,
    #: never instead of it — a reviewer choosing between two panes is being asked to compare.
    contrary: list[tuple[Citation, Resolution]] = field(default_factory=list)
    supporting: list[tuple[Citation, Resolution]] = field(default_factory=list)
    #: True when the finding is about the document as a whole — an absence, a missing category —
    #: and its "span" is the document rather than a quotation. Without this flag such a finding
    #: would be uninspectable by construction and would block every approval forever.
    document_span: bool = False

    @property
    def unresolved(self) -> int:
        """Citations that do not resolve cleanly to a stored span in the pinned revision."""
        return sum(
            1
            for _, resolution in self.supporting + self.contrary
            if resolution.status is not ResolutionStatus.EXACT
        )

    @property
    def inspectable(self) -> bool:
        """Whether the finding resolves to a source span that exists in the pinned revision.

        A finding with no evidence at all is **not** inspectable: there is nothing to look at, and
        calling that "resolved" is how an approval gets recorded over nothing.
        """
        if not self.supporting and not self.contrary and not self.document_span:
            return False
        return self.unresolved == 0


def inspect_finding(store, finding: dict[str, Any], *, revision: RevisionRecord | None) -> InspectionResult:
    """Resolve one finding's evidence against the pinned revision.

    A finding whose evidence does not resolve is still returned — hiding it would leave the reviewer
    with a shorter list and no way to know something was dropped. The result says it is not
    inspectable, and the interface refuses an approval on that basis.
    """
    evidence = finding.get("evidence") or ""
    citations: list[Citation] = []
    if isinstance(evidence, str) and evidence:
        # A retrieval id, optionally suffixed with the version it was read from.
        for token in str(evidence).replace(",", " ").split():
            token = token.strip()
            if token:
                citations.append(
                    Citation(
                        chunk_id=token,
                        document_version_id=str(
                            finding.get("document_version_id")
                            or (revision.number if revision else "")
                        ),
                        source_hash=str(finding.get("source_hash") or ""),
                    )
                )

    resolved = [(citation, resolve_citation(store, citation)) for citation in citations]
    supporting = [pair for pair in resolved if pair[1].status is not ResolutionStatus.MISSING]
    contrary = [pair for pair in resolved if pair[1].status is ResolutionStatus.MISSING]

    # A finding about the document as a whole does not quote; its span is the document.
    location = str(finding.get("location") or "document")
    document_span = location == "document" or str(finding.get("kind") or "") in {
        "missing_category",
        "empty_clause",
    }

    return InspectionResult(
        document_span=document_span,
        clause_id=location,
        detail=str(finding.get("description") or ""),
        severity=str(finding.get("severity") or "advisory"),
        status="supported" if supporting else "missing_evidence",
        findings_evidence=resolved,
        supporting=supporting,
        contrary=contrary,
    )


def inspect_revision(
    store,
    revision: RevisionRecord,
    *,
    vector_store: Any = None,
) -> list[InspectionResult]:
    """Inspect every finding in a revision's audit report.

    ``vector_store`` is where the citations are resolved; ``store`` is the run store and is accepted
    so the signature does not change when a revision needs its own metadata.
    """
    findings = (revision.audit_report or {}).get("findings") or []
    return [
        inspect_finding(vector_store, finding, revision=revision)
        for finding in findings
        if isinstance(finding, dict)
    ]


def record_decision(
    store: RunStore,
    run: RunRecord,
    revision: RevisionRecord,
    request: DecisionRequest,
    *,
    inspection: list[InspectionResult] | None = None,
) -> DecisionRecord:
    """Record a reviewer's decision against a specific revision.

    Refuses to record an acceptance when a blocking finding is unresolved, or when the publication
    policy would not allow publication of this revision anyway. The refusal names the reason rather
    than returning a boolean: a reviewer who is told "not allowed" learns nothing.
    """
    if not request.actor_id:
        raise ReviewError("a decision needs a reviewer: an anonymous approval is not attributable")

    blocking = [
        result for result in (inspection or []) if result.severity in {"high", "critical"} and not result.inspectable
    ]
    unresolved = [result for result in (inspection or []) if not result.inspectable]

    if request.decision is Decision.ACCEPT:
        if revision.audit_passed is False:
            raise ReviewError("the audit blocked this revision; it cannot be accepted as it stands")
        if blocking:
            raise ReviewError(
                f"{len(blocking)} blocking finding(s) cannot be resolved to a source span; "
                "an acceptance would approve evidence nobody can inspect"
            )
        if unresolved:
            raise ReviewError(
                f"{len(unresolved)} finding(s) do not resolve to the pinned revision; "
                "re-run verification before accepting"
            )

        publication = evaluate_publication(
            mode=revision.mode,
            audit_passed=revision.audit_passed,
            approved=True,
            approved_snapshot=revision.snapshot_hash,
            completed=run.status == "completed",
        )
        if not publication.allowed and publication.code is not BlockCode.NOT_APPROVED:
            # NOT_APPROVED is what this call is about to satisfy; any other block is upstream.
            raise ReviewError(f"publication policy blocks this revision: {publication.reason}")

    kind = DecisionKind.APPROVE if request.decision is Decision.ACCEPT else DecisionKind.REJECT
    record = DecisionRecord(
        run_id=run.run_id,
        revision=revision.number,
        snapshot_hash=revision.snapshot_hash,
        mode=revision.mode,
        actor_id=request.actor_id,
        decision=kind.value,
        audit_id=str((revision.audit_report or {}).get("audit_id", "")),
        plan_hash=revision.plan_hash,
        note=f"{request.decision.value}: {request.note}".strip(": "),
    )
    store.save_decision(record)
    log.info(
        "review.decision_recorded",
        run_id=run.run_id,
        revision=revision.number,
        decision=record.decision,
        actor=record.actor_id,
        mode=record.mode,
    )
    return record


def describe_decision(record: DecisionRecord) -> str:
    """One line a reader can trust: who, what, against which revision."""
    verb = "approved" if record.decision == DecisionKind.APPROVE.value else "rejected"
    note = f" — {record.note}" if record.note else ""
    return (
        f"{record.actor_id} {verb} revision {record.revision} "
        f"({record.snapshot_hash[:12]}…) at {record.created_at[:19].replace('T', ' ')} UTC{note}"
    )


def approval_available(
    *,
    revision: RevisionRecord,
    inspection: list[InspectionResult],
    run: RunRecord | None = None,
) -> tuple[bool, str]:
    """Whether the accept decision should be offered, and why not when it should not.

    The interface asks this rather than deciding for itself: two places computing the same rule is
    how a button ends up enabled for a decision the service will refuse.
    """
    unresolved = [result for result in inspection if not result.inspectable]
    if unresolved:
        return False, f"{len(unresolved)} finding(s) do not resolve to the pinned revision"
    if revision.audit_passed is False:
        return False, "the audit blocked this revision"
    publication = evaluate_publication(
        mode=revision.mode,
        audit_passed=revision.audit_passed,
        approved=True,
        approved_snapshot=revision.snapshot_hash,
        completed=bool(run and run.status == "completed"),
    )
    if not publication.allowed and publication.code is not BlockCode.NOT_APPROVED:
        return False, publication.reason
    return True, ""
