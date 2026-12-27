"""Manager-friendly review exports: PDF and editable Word (UX-06).

The export is built from the same records the screens read (ReviewView, reviewer decisions, workflow state), so a
downloaded document carries the right revision, dispositions and outstanding findings. Two distinctions are
preserved:

* **A completed contract audit is not an approved contract.** It produces a *Completed review report* and a
  *Reviewed contract*; "approved document" wording is reserved for a Statement of Work that completed the explicit
  approval workflow.
* An incomplete review produces a **Draft** export, marked as such in the document itself.

Every export carries the disclosure that automated conflict detection is experimental.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from pathlib import Path

DISCLOSURE = (
    "Automated findings assist human review. Conflict detection is experimental and may miss incompatible "
    "requirements. No export implies the verification engine passed independent quality acceptance."
)
DRAFT_MARK = "DRAFT — REVIEW INCOMPLETE"


@dataclass(frozen=True)
class ExportRow:
    finding_id: str
    claim: str
    assessment: str
    decision: str
    status: str
    location: str = ""


@dataclass(frozen=True)
class ExportContent:
    title: str
    document_role: str
    customer: str
    document: str
    revision: str
    status_line: str
    draft: bool
    rows: tuple[ExportRow, ...] = ()
    outstanding: int = 0
    limitations: tuple[str, ...] = ()
    #: Human reviewer decisions (e.g. "Correction requested (Maya Chen)").
    extra: tuple[str, ...] = field(default_factory=tuple)
    #: Automated/system status and gate reason.  Deliberately separate from human decisions.
    system_status: str = ""


def build_export(*, customer: str, document: str, revision: str, workflow: str, approved: bool,
                 rows: list[ExportRow], outstanding: int, limitations: list[str] | tuple[str, ...] = (),
                 decisions: tuple[str, ...] = (), system_status: str = "") -> ExportContent:
    """Choose the wording for the workflow and whether an approval exists."""
    if workflow not in ("contract_audit", "sow_draft"):
        raise ValueError(f"unknown workflow: {workflow!r}")
    if approved and workflow != "sow_draft":
        raise ValueError("an audited contract is never an approved document")

    draft = outstanding > 0
    if workflow == "contract_audit":
        title = "Draft review report" if draft else "Completed review report"
        role = "Draft reviewed contract" if draft else "Reviewed contract"
        status = ("Review incomplete — draft exports" if draft
                  else "Review complete — contract audit (no approval applies)")
    else:
        if draft:
            title, role = "Draft review report", "Draft Statement of Work"
            status = "Review incomplete — draft exports"
        elif approved:
            title, role = "Approved review report", "Approved Statement of Work"
            status = "Approved for this revision"
        else:
            title, role = "Completed review report", "Statement of Work — review complete"
            status = "Review complete — awaiting approval"

    return ExportContent(
        title=title, document_role=role, customer=customer, document=document, revision=revision,
        status_line=status, draft=draft, rows=tuple(rows), outstanding=outstanding,
        limitations=tuple(limitations), extra=tuple(decisions), system_status=system_status,
    )


def _lines(content: ExportContent) -> list[str]:
    lines = [content.title, content.document_role,
             f"Customer: {content.customer}", f"Document: {content.document}",
             f"Revision: {content.revision}", f"Status: {content.status_line}"]
    if content.draft:
        lines.append(DRAFT_MARK)
    lines.append("")
    lines.append("Findings")
    if not content.rows:
        lines.append("No findings are recorded for this revision.")
    for row in content.rows:
        lines.append(f"{row.finding_id} — {row.claim}")
        if row.location:
            lines.append(f"   Clause / location: {row.location}")
        lines.append(f"   Automated assessment: {row.assessment}")
        lines.append(f"   Reviewer decision: {row.decision}")
        lines.append(f"   Workflow status: {row.status}")
    lines.append("")
    lines.append(f"Outstanding findings: {content.outstanding}")
    if content.extra:
        lines.append("Reviewer decisions recorded: " + "; ".join(content.extra))
    if content.system_status:
        lines.append(
            "System status (automated gate — not a human reviewer decision): "
            + content.system_status
        )
    if content.limitations:
        lines.append("")
        lines.append("Limitations")
        lines.extend(f"- {item}" for item in content.limitations)
    lines.append("")
    lines.append(DISCLOSURE)
    return lines


def write_pdf(content: ExportContent, path: str | Path) -> Path:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    target = path if hasattr(path, "write") else Path(path)
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(target if hasattr(target, "write") else str(target), pagesize=A4,
                             title=content.title)
    story = []
    for index, line in enumerate(_lines(content)):
        style = styles["Title"] if index == 0 else styles["Normal"]
        story.append(Paragraph(line.replace("&", "&amp;").replace("<", "&lt;"), style))
        if index == 0:
            story.append(Spacer(1, 12))
    doc.build(story)
    return target


def write_docx(content: ExportContent, path: str | Path) -> Path:
    import docx

    document = docx.Document()
    lines = _lines(content)
    document.add_heading(lines[0], level=0)
    for line in lines[1:]:
        document.add_paragraph(line)
    target = path if hasattr(path, "write") else Path(path)
    document.save(target if hasattr(target, "write") else str(target))
    return target


def pdf_bytes(content: ExportContent) -> bytes:
    """The same report as bytes, for a download button."""
    buffer = io.BytesIO()
    write_pdf(content, buffer)
    return buffer.getvalue()


def docx_bytes(content: ExportContent) -> bytes:
    buffer = io.BytesIO()
    write_docx(content, buffer)
    return buffer.getvalue()
