"""Manager-facing review export for one Workspace case (Phase 5.15C).

The revision label in the PDF/Word export comes from the same :func:`sowsprint.workspace.revisions.
revision_label` helper the UI and the approval ledger use, so the export cannot show a different
revision number than the screen.
"""

from __future__ import annotations

import io
import json
import re
from dataclasses import replace
from typing import Any

from ..export.sow_markdown import render_sow_diff, render_sow_markdown
from ..export.sow_pdf import schedule_identifier
from ..models import SOWDocument, diff_sow
from ..review.report import ExportAuditRow, ExportContent, ExportRow, build_export
from .audit_binding import describe_audit_result
from .service import WorkspaceCase

_DIFF_SKIP_TOP_LEVEL = {"clauses", "schedules", "payment_schedule"}
_PAYMENT_ACCEPTANCE_WORDS = (
    "payment",
    "accept",
    "final",
    "deemed",
    "review",
    "p5",
    "p6",
    "sowb-13",
    "hypercare",
    "warranty",
    "variation_decision",
    "pro_rata",
    "retention",
    "third_party_cost",
    "liabilit",
    "cap",
    "termination",
    "reconcil",
    "invoice",
    "credit",
    "refund",
)


def _diff_value(value: Any) -> str:
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    if value is None:
        return "—"
    return str(value)


def _flatten_diff(before: Any, after: Any, prefix: str = "") -> list[tuple[str, Any, Any]]:
    """Leaf-level differences with stable paths; added/removed branches are kept whole."""
    if type(before) is not type(after):
        return [(prefix or "value", before, after)]
    if isinstance(before, dict):
        diffs: list[tuple[str, Any, Any]] = []
        for key in sorted(set(before) | set(after)):
            path = f"{prefix}.{key}" if prefix else str(key)
            if key not in before:
                diffs.append((path, None, after[key]))
            elif key not in after:
                diffs.append((path, before[key], None))
            else:
                diffs.extend(_flatten_diff(before[key], after[key], path))
        return diffs
    if isinstance(before, list):
        diffs = []
        for index in range(max(len(before), len(after))):
            path = f"{prefix}[{index}]"
            if index >= len(before):
                diffs.append((path, None, after[index]))
            elif index >= len(after):
                diffs.append((path, before[index], None))
            else:
                diffs.extend(_flatten_diff(before[index], after[index], path))
        return diffs
    return [] if before == after else [(prefix or "value", before, after)]


def _append_diff_lines(lines: list[str], diffs: list[tuple[str, Any, Any]], prefix: str = "") -> None:
    for path, before, after in diffs:
        label = f"{prefix}.{path}" if prefix else path
        lines.append(f"- **{label}**")
        if before is not None:
            lines.append(f"  - Before: {_diff_value(before)}")
        else:
            lines.append("  - Before: <not present>")
        if after is not None:
            lines.append(f"  - After: {_diff_value(after)}")
        else:
            lines.append("  - After: <removed>")


def _is_payment_acceptance(path: str) -> bool:
    lowered = path.lower()
    return any(word in lowered for word in _PAYMENT_ACCEPTANCE_WORDS)


def revision_diff_markdown(
    previous: SOWDocument,
    current: SOWDocument,
    *,
    previous_label: str,
    current_label: str,
) -> str:
    """Revision diff covering clauses, appendices (schedules) and structured fields (P1-07).

    ``render_sow_diff`` uses the internal 0-based document index in its heading.  The Workspace
    replaces that heading with the same canonical labels the screen and the approval ledger use, so
    a diff can never show a different revision number than the decision it supports.  Clause bodies
    are followed by leaf-level appendix and structured-field comparisons; payment/acceptance and
    final-acceptance changes are highlighted together in their own section.
    """
    diff = diff_sow(previous, current)
    rendered = render_sow_diff(diff)
    internal_heading = f"# Revision {diff.from_revision} → {diff.to_revision}"
    canonical_heading = f"# {previous_label} → {current_label}"
    rendered = rendered.replace(internal_heading, canonical_heading, 1)

    previous_data = previous.model_dump(mode="json")
    current_data = current.model_dump(mode="json")
    structured_before = {
        key: value for key, value in previous_data.items() if key not in _DIFF_SKIP_TOP_LEVEL
    }
    structured_after = {
        key: value for key, value in current_data.items() if key not in _DIFF_SKIP_TOP_LEVEL
    }
    structured_diffs = _flatten_diff(structured_before, structured_after)
    payment_diffs = _flatten_diff(
        previous_data.get("payment_schedule") or [],
        current_data.get("payment_schedule") or [],
        "payment_schedule",
    )
    previous_schedules = {
        schedule_identifier(item): item for item in (previous.schedules or [])
    }
    current_schedules = {
        schedule_identifier(item): item for item in (current.schedules or [])
    }
    appendix_sections: list[tuple[str, list[tuple[str, Any, Any]]]] = []
    for identifier in sorted(set(previous_schedules) | set(current_schedules)):
        before = previous_schedules.get(identifier)
        after = current_schedules.get(identifier)
        if before is None:
            appendix_sections.append(
                (identifier, [("schedule", None, after)])
            )
        elif after is None:
            appendix_sections.append(
                (identifier, [("schedule", before, None)])
            )
        else:
            diffs = _flatten_diff(before, after)
            if diffs:
                appendix_sections.append((identifier, diffs))

    lines = [rendered, "", "## Structured fields changed"]
    if structured_diffs:
        _append_diff_lines(lines, structured_diffs)
    else:
        lines.append("- No structured-field changes.")
    lines += ["", "## Appendices and schedules changed"]
    if appendix_sections:
        for identifier, diffs in appendix_sections:
            title = ""
            for schedule in (previous_schedules.get(identifier), current_schedules.get(identifier)):
                if isinstance(schedule, dict) and schedule.get("title"):
                    title = str(schedule["title"])
                    break
            lines += ["", f"### {identifier}" + (f" — {title}" if title else "")]
            _append_diff_lines(lines, diffs)
    else:
        lines.append("- No appendix (schedule) changes.")
    lines += ["", "## Payment and acceptance changes (highlighted separately)"]
    highlighted: list[tuple[str, Any, Any]] = []
    highlighted.extend(
        (f"structured.{path}", before, after)
        for path, before, after in structured_diffs
        if _is_payment_acceptance(path)
    )
    highlighted.extend(
        (path, before, after)
        for path, before, after in payment_diffs
        if _is_payment_acceptance(path)
    )
    for identifier, diffs in appendix_sections:
        highlighted.extend(
            (f"{identifier}.{path}", before, after)
            for path, before, after in diffs
            if _is_payment_acceptance(f"{identifier}.{path}")
        )
    if highlighted:
        _append_diff_lines(lines, highlighted)
    else:
        lines.append("- No payment or acceptance changes were detected in the structured data.")
    lines += [
        "",
        "### Comparison boundaries",
        "",
        "- Clause bodies are compared by clause number (heading fallback) as shown above.",
        "- Appendices are matched by schedule identifier and compared leaf by leaf; an added or "
        "removed schedule is listed whole.",
        "- Structured fields are compared exactly; formatting-only differences still appear.",
        "- This diff does not re-run audits and does not decide legal effect or approval.",
    ]
    return "\n".join(lines)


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


def _audit_rows(bundle: Any) -> tuple[ExportAuditRow, ...]:
    rows: list[ExportAuditRow] = []
    if bundle is None:
        return ()
    for view in bundle.audits:
        result = (
            describe_audit_result(
                role=view.role,
                entry_id=view.entry_id,
                execution_status=view.audit_execution_status,
                quality_status=view.document_quality_status,
                acceptance_status=view.candidate_acceptance_status,
                findings_count=view.final_findings_count,
            )
            if view.found
            else f"Audit result not available: {view.error or 'missing'}"
        )
        rows.append(
            ExportAuditRow(
                label=view.label,
                role=view.role,
                entry_id=view.entry_id,
                execution_status=view.audit_execution_status,
                quality_status=view.document_quality_status,
                acceptance_status=view.candidate_acceptance_status,
                findings_count=view.final_findings_count,
                result=result,
            )
        )
    return tuple(rows)


def _consolidated_rows(case: WorkspaceCase, bundle: Any, findings: Any) -> tuple[ExportRow, ...]:
    if bundle is None or not findings:
        return ()
    entry_by_ordinal = {view.ordinal: view.entry_id for view in bundle.audits}
    sources_order = {1: "Primary", 2: "Diagnostic 1", 3: "Diagnostic 2"}
    rows: list[ExportRow] = []
    for finding in findings:
        sources = "; ".join(
            f"{sources_order.get(ordinal, f'Audit {ordinal}')} "
            f"({entry_by_ordinal.get(ordinal) or 'entry not recorded'}) x{count}"
            for ordinal, count in finding.per_audit
            if count
        )
        locations = tuple(
            dict.fromkeys(
                member.finding.location or "location not recorded"
                for member in finding.members
            )
        )
        remediations: list[str] = []
        occurrences: list[str] = []
        for member in finding.members:
            entry = entry_by_ordinal.get(member.audit_ordinal) or "entry not recorded"
            detail = (
                f"{member.audit_label} ({entry}) — role {member.audit_role}; "
                f"clause/location: {member.finding.location or 'location not recorded'}; "
                f"full description: {member.finding.description}"
            )
            if member.finding.remediation:
                detail += f"; remediation recommendation: {member.finding.remediation}"
                remediations.append(
                    f"{member.audit_label} ({entry}): {member.finding.remediation}"
                )
            occurrences.append(detail)
        assessment = (
            f"severity {finding.severity}; {finding.classification}; categories: "
            f"{', '.join(finding.categories) or 'not recorded'}; candidate acceptance: "
            f"{', '.join(finding.acceptance_classes) or 'not recorded'}"
        )
        decision_text = (
            "not recorded"
            if case.decision is None
            else f"{case.decision.decision} by {case.decision.actor_id} "
            f"({case.decision.actor_role or 'role not recorded'})"
        )
        rows.append(
            ExportRow(
                finding_id=finding.finding_id,
                claim=finding.title,
                assessment=assessment,
                decision=decision_text,
                status="not resolved",
                location="; ".join(locations) or "location not recorded",
                sources=sources,
                remediation=" | ".join(dict.fromkeys(remediations)),
                occurrence_details=tuple(occurrences),
            )
        )
    return tuple(rows)


def review_export_content(
    case: WorkspaceCase,
    *,
    audit_bundle: Any = None,
    consolidated_findings: Any = None,
) -> ExportContent:
    """Full, untruncated review export for one Workspace case (Phase 5.15C/5.17F).

    The primary audit's findings remain separately readable in ``rows``.  The consolidated unique
    findings (primary + diagnostics, deduplicated) are exported with every source audit entry,
    full description, clause/location and remediation recommendation, and the unique count is the
    only "Outstanding findings" number so a repeated finding is never double-counted.

    Every finding description is exported verbatim.  The automated gate reason is kept in its own
    ``system_status`` field (`System status (automated gate — not a human reviewer decision)`),
    never under the human "Reviewer decisions recorded" heading.  Only actual recorded human
    decisions populate that heading.
    """
    rows: list[ExportRow] = []
    for index, finding in enumerate(case.revision.findings or [], start=1):
        description = str(finding.get("description") or finding.get("claim") or "")
        rows.append(
            ExportRow(
                f"F-{index}",
                description,
                str(finding.get("severity") or "unknown"),
                "not recorded"
                if case.decision is None
                else f"{case.decision.decision} by {case.decision.actor_id} "
                f"({case.decision.actor_role or 'role not recorded'})",
                "not resolved" if finding else "resolved",
                location=str(finding.get("location") or "location not recorded"),
                remediation=str(finding.get("remediation") or ""),
            )
        )
    bundle = audit_bundle
    if bundle is None and case.store_config is not None:
        try:
            # Imported here so workspace.insights can keep importing export helpers without a
            # module-level cycle through the export module.
            from .insights import consolidate_findings, load_audit_bundle

            bundle = load_audit_bundle(case.store_config, case)
            if consolidated_findings is None:
                consolidated_findings = consolidate_findings(bundle)
        except Exception:
            bundle = None
    attempt_history: tuple[str, ...] = ()
    try:
        from .attempts import attempt_history_lines, build_attempt_outcomes

        attempt_history = attempt_history_lines(build_attempt_outcomes(case, bundle))
    except Exception:
        attempt_history = ()
    if bundle is not None and consolidated_findings is None:
        from .insights import consolidate_findings

        consolidated_findings = consolidate_findings(bundle)
    consolidated = _consolidated_rows(case, bundle, consolidated_findings or ())
    audits = _audit_rows(bundle)
    outstanding = len(consolidated) if consolidated else len(case.revision.findings or [])
    if case.decision is not None:
        approval_label = "APPROVED" if case.is_approved else "CHANGES REQUESTED"
    elif case.gate.allowed:
        approval_label = "READY FOR HUMAN APPROVAL"
    else:
        approval_label = "BLOCKED"
    human_decisions: tuple[str, ...] = ()
    if case.decision is not None:
        human_decisions = (
            f"{case.decision.decision} by {case.decision.actor_id} for "
            f"{case.revision_label} at {case.decision.created_at}",
        )
    content = build_export(
        customer="SYNTHETIC TEST STATE" if case.synthetic else "Scenario B",
        document=case.revision.title,
        revision=case.revision_label,
        workflow="sow_draft",
        approved=case.is_approved,
        rows=rows,
        outstanding=outstanding,
        limitations=[],
        decisions=human_decisions,
        system_status=case.status_reason,
        consolidated_rows=consolidated,
        audits=audits,
        approval_label=approval_label,
        attempt_history=attempt_history,
    )
    return replace(
        content,
        title=f"Workspace review — {case.business_status}",
        status_line=f"{case.business_status}: {case.status_reason}",
        draft=not case.gate.allowed,
    )
