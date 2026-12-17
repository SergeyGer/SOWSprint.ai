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
