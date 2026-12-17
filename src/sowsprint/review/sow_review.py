"""Reviewer decisions for a generated SOW — the producer behind `review_outstanding` (#261).

Findings of the generated SOW are numbered F-1..F-n in the order they appear in the critique. A reviewer decision
recorded for the run and its document revision resolves or holds each one; the count of what is still outstanding
is what `evaluate_publication(..., review_outstanding=N)` expects.

Nothing here decides *when* the interface records a decision -- it computes the count from the records, so the
same rule applies whether the caller is the page, a script or a later UI.
"""

from __future__ import annotations

from pathlib import Path

from .decisions import ReviewerDecisions
from .workflow import CorrectionResolutions, WorkflowSummary, summarise_workflow


def finding_ids_from_critique(critique: dict | None) -> list[str]:
    """The critique's findings as stable ids, in the order the report lists them."""
    findings = (critique or {}).get("findings") or []
    return [f"F-{index}" for index in range(1, len(findings) + 1)]


def review_outstanding_for_run(*, ledger_path: str | Path, run_id: str, revision: str,
                               critique: dict | None) -> tuple[int, WorkflowSummary]:
    """How many findings of this SOW are still outstanding for this revision, with the breakdown."""
    finding_ids = finding_ids_from_critique(critique)
    decisions = {
        decision.finding_id: decision.action
        for decision in ReviewerDecisions(ledger_path).for_review(run_id, revision=revision)
    }
    resolutions = CorrectionResolutions(ledger_path).for_review(run_id, revision=revision)
    summary = summarise_workflow(finding_ids=finding_ids, decisions=decisions, resolutions=resolutions)
    return summary.total_outstanding, summary


def workspace_review_state(*, decisions_path: str | Path, approvals_path: str | Path, review_id: str,
                           revision: str, critique: dict | None) -> int | None:
    """The `review_outstanding` value the publication policy expects, from the Workspace records.

    Returns **0 only** when all three hold: the automated assessment exists, every finding has a recorded
    decision for this exact revision (a correction only counts once verified or covered by an exception), and an
    approval for this exact revision is recorded in the Workspace approval ledger.

    Otherwise returns **None** -- unknown, which the policy blocks. A legacy approval, an approval for another
    revision, or a partially decided review all yield None rather than a zero.
    """
    from .workflow import ApprovalLedger

    if not critique:
        return None
    outstanding, _ = review_outstanding_for_run(ledger_path=decisions_path, run_id=review_id,
                                               revision=revision, critique=critique)
    if outstanding != 0:
        return None
    approved = any(recorded_revision == revision
                   for recorded_revision, _reviewer, _when in ApprovalLedger(approvals_path).approvals(review_id))
    return 0 if approved else None
