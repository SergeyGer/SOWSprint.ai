"""Manager-facing review export for one Workspace case (Phase 5.15C).

The revision label in the PDF/Word export comes from the same :func:`sowsprint.workspace.revisions.
revision_label` helper the UI and the approval ledger use, so the export cannot show a different
revision number than the screen.
"""

from __future__ import annotations

import io
import re
from dataclasses import replace
from typing import Any

from ..export.sow_markdown import render_sow_diff, render_sow_markdown
from ..models import SOWDocument, diff_sow
from ..review.report import ExportContent, ExportRow, build_export
from .service import WorkspaceCase


def revision_diff_markdown(
    previous: SOWDocument,
    current: SOWDocument,
    *,
    previous_label: str,
    current_label: str,
) -> str:
    """Clause-level diff labelled with the canonical, user-facing revision numbers.

    ``render_sow_diff`` uses the internal 0-based document index in its heading.  The Workspace
    replaces that heading with the same canonical labels the screen and the approval ledger use, so
    a diff can never show a different revision number than the decision it supports.
    """
    diff = diff_sow(previous, current)
    rendered = render_sow_diff(diff)
    internal_heading = f"# Revision {diff.from_revision} → {diff.to_revision}"
    canonical_heading = f"# {previous_label} → {current_label}"
    return rendered.replace(internal_heading, canonical_heading, 1)


def _plain_markdown(text: str) -> str:
    """Plain Word text for one canonical Markdown line (formatting markers removed)."""
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("**", "").replace("`", "")
    return text.strip()


def _add_markdown_table(word: Any, lines: list[str]) -> None:
    """Add a Markdown pipe table to the Word document, skipping the separator row."""
    rows: list[list[str]] = []
    for line in lines:
        stripped = line.strip().strip("|")
        cells = [cell.strip() for cell in stripped.split("|")]
        if cells and all(re.fullmatch(r":?-{2,}:?", cell.strip()) for cell in cells if cell):
            continue
        rows.append([_plain_markdown(cell) for cell in cells])
    if not rows:
        return
    width = max(len(row) for row in rows)
    table = word.add_table(rows=len(rows), cols=width)
    table.style = "Table Grid"
    for row_index, row in enumerate(rows):
        for column_index in range(width):
            text = row[column_index] if column_index < len(row) else ""
            cell = table.cell(row_index, column_index)
            cell.text = text
            if row_index == 0:
                for run in cell.paragraphs[0].runs:
                    run.bold = True


def contract_docx_bytes(
    document: dict[str, Any],
    *,
    revision_label: str,
    status_note: str,
) -> bytes:
    """Render the complete SOW as an editable Word contract.

    The body is derived from the canonical :func:`render_sow_markdown` surface so the Word file,
    the contract PDF and the Workspace full-SOW view carry the same clauses, schedules and
    metadata.  The Workspace's user-facing revision label and status note are added explicitly;
    no internal 0-based document index is promoted as the user-facing revision.
    """
    from docx import Document
    from docx.shared import Pt

    sow = SOWDocument.model_validate(document)
    markdown = render_sow_markdown(sow)
    word = Document()
    word.core_properties.title = sow.title
    word.core_properties.subject = f"Statement of Work — {sow.client_name}"
    word.core_properties.author = sow.vendor_name
    word.add_heading(sow.title, level=0)
    word.add_paragraph(f"User-facing Workspace revision: {revision_label}")
    if status_note:
        word.add_paragraph(f"Document status: {status_note}")
    word.add_paragraph(
        "This editable Word rendering is generated from the same canonical SOW content as the "
        "contract PDF. It is not a signature, human approval or publication."
    )

    lines = markdown.splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        index += 1
        if not stripped or stripped == "---":
            continue
        if stripped.startswith("|"):
            table_lines = [line]
            while index < len(lines) and lines[index].strip().startswith("|"):
                table_lines.append(lines[index])
                index += 1
            _add_markdown_table(word, table_lines)
            continue
        heading_match = re.match(r"^(#{2,4})\s+(.*)$", stripped)
        if heading_match:
            level = min(3, len(heading_match.group(1)) - 1)
            word.add_heading(_plain_markdown(heading_match.group(2)), level=level)
            continue
        if stripped.startswith("<sub>"):
            word.add_paragraph(_plain_markdown(stripped), style="Intense Quote")
            continue
        bullet_match = re.match(r"^(\s*)[-*]\s+(.*)$", line)
        if bullet_match:
            text = _plain_markdown(bullet_match.group(2))
            if text:
                paragraph = word.add_paragraph(text, style="List Bullet")
                level = len(bullet_match.group(1).replace("\t", "  ")) // 2
                if level:
                    paragraph.paragraph_format.left_indent = Pt(12 * min(level, 4))
            continue
        word.add_paragraph(_plain_markdown(stripped))

    buffer = io.BytesIO()
    word.save(buffer)
    return buffer.getvalue()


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
