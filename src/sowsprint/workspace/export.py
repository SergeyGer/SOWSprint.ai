"""Manager-facing review export for one Workspace case (Phase 5.15C).

The revision label in the PDF/Word export comes from the same :func:`sowsprint.workspace.revisions.
revision_label` helper the UI and the approval ledger use, so the export cannot show a different
revision number than the screen.
"""

from __future__ import annotations

from dataclasses import replace

from ..review.report import ExportContent, ExportRow, build_export
from .service import WorkspaceCase


def review_export_content(case: WorkspaceCase) -> ExportContent:
    rows: list[ExportRow] = []
    for index, finding in enumerate(case.revision.findings or [], start=1):
        rows.append(
            ExportRow(
                f"F-{index}",
                str(finding.get("description") or finding.get("claim") or "")[:200],
                str(finding.get("severity") or "unknown"),
                "human decision: "
                + (case.decision.decision if case.decision else "not recorded")
                + (f" ({case.decision.actor_id})" if case.decision else ""),
                "not resolved" if finding else "resolved",
            )
        )
    content = build_export(
        customer="SYNTHETIC TEST STATE" if case.synthetic else "Scenario B",
        document=case.revision.title,
        revision=case.revision_label,
        workflow="sow_draft",
        approved=case.is_approved,
        rows=rows,
        outstanding=len(case.revision.findings or []),
        limitations=[],
        decisions=(case.status_reason,),
    )
    return replace(
        content,
        title=f"Workspace review — {case.business_status}",
        status_line=f"{case.business_status}: {case.status_reason}",
        draft=not case.gate.allowed,
        extra=(case.status_reason,),
    )
