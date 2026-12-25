"""Statement of Work rendering to PDF.

The document is generated with ReportLab's Platypus layer, which flows content across
pages automatically — necessary because a real SOW runs to many pages and clause
lengths are model-dependent.
"""

from __future__ import annotations

from pathlib import Path

from ..models import SOWDocument

# Brand palette, kept here so the PDF, the UI and the docs stay visually consistent.
INK = "#111827"
ACCENT = "#1E40AF"
MUTED = "#6B7280"
RULE = "#D1D5DB"
SURFACE = "#F3F4F6"


def revision_status_note(sow: dict | None, critique: dict | None) -> str:
    """Status marker printed on the PDF so a working revision is never mistaken for an approved contract.

    Phase 5.8A: a complete report that still carries findings is a FAIL even if a historical ``passed`` label
    says otherwise.  Reports without a finding list keep the legacy ``passed``/not-audited rendering.
    """
    from ..review.audit_status import AuditStatus, audit_status_of

    revision = int((sow or {}).get("revision") or 0) + 1
    if not isinstance(critique, dict) or ("passed" not in critique and not critique.get("audit_status")):
        audit = "not audited"
    elif "findings" in critique or critique.get("audit_status"):
        status = audit_status_of(critique)
        if status is AuditStatus.PASS:
            audit = "PASS"
        elif status is AuditStatus.FAIL:
            audit = "FAIL"
        elif status is AuditStatus.ERROR:
            audit = "ERROR"
        elif status is AuditStatus.INCOMPLETE:
            audit = "INCOMPLETE"
        else:
            audit = "not audited"
    else:
        audit = "PASS" if critique.get("passed") else "FAIL"
    if audit == "PASS":
        state = "audit passed — awaiting human approval; not published"
    elif audit == "FAIL":
        state = "audit failed — not approved; not published"
    else:
        state = "unverified — not approved; not published"
    return f"Revision {revision} · Audit: {audit} · Status: {state}"


#: Human labels for the structured fields used by the attached schedules.  The
#: appendices are part of the contract: every field must be rendered, not just its
#: heading.  A missing label falls back to a title-cased key so a new schedule field
#: is still printed rather than silently dropped.
_SCHEDULE_LABELS: dict[str, str] = {
    "amount_eur": "Amount",
    "approval_rule": "Approval rule",
    "availability_status": "Availability status",
    "availability_target": "Availability target",
    "baseline_blueprint_sha256": "Baseline blueprint SHA-256",
    "baseline_blueprint_version": "Baseline blueprint version",
    "blueprint_id": "Blueprint identifier",
    "blueprint_sha256": "Blueprint SHA-256",
    "blueprint_version": "Blueprint version",
    "canonicalization": "Canonicalization",
    "change_history": "Change history",
    "change_summary": "Change summary",
    "combined_incident_rule": "Combined incident rule",
    "completion_basis": "Completion basis",
    "confidentiality_and_ip_cap_eur": "Confidentiality and IP cap",
    "confirmation_status": "Confirmation status",
    "customer_dependencies": "Customer dependencies",
    "data_categories": "Data categories",
    "data_protection_and_transfer_cap_eur": "Data protection and transfer cap",
    "data_subjects": "Data subjects",
    "definition_of_done": "Definition of Done",
    "depends_on": "Depends on",
    "due": "Due",
    "duration_weeks": "Duration (weeks)",
    "estimated_duration_weeks": "Estimated duration (weeks)",
    "estimated_total_points": "Estimated total points",
    "general_cap_eur": "General cap",
    "governance_roles": "Governance roles",
    "legal_review_note": "Legal review note",
    "measurement": "Measurement",
    "nature_and_purpose": "Nature and purpose",
    "non_functional_requirements": "Non-functional requirements",
    "payment_entitlement": "Payment entitlement",
    "payment_percentage": "Payment percentage",
    "period": "Period",
    "permissions": "Permissions",
    "previous_blueprint_sha256": "Previous blueprint SHA-256",
    "previous_blueprint_version": "Previous blueprint version",
    "priority": "Priority",
    "post_delivery": "Post-delivery",
    "role": "Role",
    "rpo": "Recovery point objective (RPO)",
    "rto": "Recovery time objective (RTO)",
    "response_times": "Response times",
    "service_credit": "Service credit",
    "service_credit_calculation": "Service-credit calculation",
    "service_credit_cap_eur": "Service-credit cap",
    "service_credit_partial_month": "Partial-month service-credit rule",
    "service_credit_rate_eur": "Service-credit rate",
    "service_credit_status": "Service-credit status",
    "statement": "Story statement",
    "story_points": "Story points",
    "subject_matter_and_duration": "Subject matter and duration",
    "sub_processors": "Sub-processors",
    "support_hours": "Support hours",
    "system_roles": "System roles",
    "termination_rights": "Termination rights",
    "total_eur": "Total contract value",
    "unlimited": "Unlimited liability carve-outs",
    "version_history": "Version history",
    "warranty_legal_review_status": "Warranty legal review status",
    "warranty_support_confirmation_status": "Warranty-support confirmation status",
    "weeks": "Weeks",
}


def schedule_field_label(key: object) -> str:
    """Readable label for a schedule key (shared with the PDF consistency check)."""
    text = str(key)
    if text in _SCHEDULE_LABELS:
        return _SCHEDULE_LABELS[text]
    return text.replace("_", " ").strip().capitalize()


def format_schedule_value(key: object, value: object) -> str:
    """Render a schedule scalar exactly as the PDF should show it.

    The structured-document/PDF consistency check uses this same function, so a
    formatting change cannot silently make the two checks disagree.
    """
    if isinstance(value, bool):
        return "Yes" if value else "No"
    name = str(key)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if name.endswith("_eur") or name in {"total_eur", "amount_eur"}:
            return f"EUR {int(value):,}"
        if name.endswith("percentage") or name == "percentage":
            number = float(value)
            return f"{int(number)}%" if number.is_integer() else f"{number:g}%"
        if isinstance(value, int):
            return f"{value:,}"
        return f"{value:g}"
    return str(value)


def schedule_identifier(schedule: dict) -> str:
    raw = str(schedule.get("schedule") or schedule.get("id") or "").strip()
    if not raw:
        return "Schedule"
    if raw.casefold().startswith("schedule"):
        return raw
    return f"Schedule {raw}"


def effective_date_text(sow: SOWDocument) -> str:
    """The Effective Date line: never present an unsigned draft as effective today."""
    if sow.effective_date is not None:
        return f"Effective {sow.effective_date.isoformat()}"
    return "Effective date: date of last signature (not yet signed)"


def effective_date_metadata(sow: SOWDocument) -> list[str]:
    """Human-readable metadata for the effective-date and blueprint bases."""
    parts: list[str] = []
    if sow.effective_date_basis:
        basis = {
            "date_of_last_signature": "date of last signature",
            "fixed": "fixed date",
        }.get(sow.effective_date_basis, sow.effective_date_basis)
        parts.append(f"Effective date basis: {basis}")
    if sow.schedule_basis:
        basis = {
            "relative_weeks_from_effective_date": "relative weeks from the Effective Date",
            "calendar_dates": "fixed calendar dates",
        }.get(sow.schedule_basis, sow.schedule_basis)
        parts.append(f"Schedule basis: {basis}")
    if sow.planned_project_start_date is not None:
        parts.append(
            f"Planned project start: {sow.planned_project_start_date.isoformat()} "
            "(separate from the Effective Date)"
        )
    if sow.blueprint_id or sow.blueprint_version:
        identity = " ".join(
            part
            for part in (
                sow.blueprint_id,
                f"version {sow.blueprint_version}" if sow.blueprint_version else "",
                f"SHA-256 {sow.blueprint_sha256}" if sow.blueprint_sha256 else "",
            )
            if part
        )
        parts.append(f"Technical Blueprint: {identity}")
    return parts


def render_sow_pdf(sow: SOWDocument, path: Path, *, status_note: str = "") -> Path:
    """Write the Statement of Work as a print-ready PDF and return the path."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_JUSTIFY
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        KeepTogether,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    path.parent.mkdir(parents=True, exist_ok=True)

    base = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "SowTitle", parent=base["Title"], fontSize=22, leading=27,
        textColor=colors.HexColor(INK), spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "SowSubtitle", parent=base["Normal"], fontSize=10, leading=14,
        textColor=colors.HexColor(MUTED), spaceAfter=2,
    )
    heading_style = ParagraphStyle(
        "SowHeading", parent=base["Heading2"], fontSize=12.5, leading=16,
        textColor=colors.HexColor(ACCENT), spaceBefore=12, spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "SowBody", parent=base["BodyText"], fontSize=9.6, leading=14,
        alignment=TA_JUSTIFY, textColor=colors.HexColor(INK), spaceAfter=7,
    )
    small_style = ParagraphStyle(
        "SowSmall", parent=base["Normal"], fontSize=7.6, leading=10,
        textColor=colors.HexColor(MUTED),
    )

    document = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=sow.title,
        author=sow.vendor_name,
        subject=f"Statement of Work — {sow.client_name}",
        creator="SOWSprint.ai",
    )

    story: list = []
    story.append(Paragraph(_esc(sow.title), title_style))
    story.append(
        Paragraph(
            f"{_esc(sow.client_name)} &nbsp;·&nbsp; {_esc(sow.vendor_name)} &nbsp;·&nbsp; "
            f"{_esc(effective_date_text(sow))}",
            subtitle_style,
        )
    )
    story.append(
        Paragraph(
            f"Jurisdiction: <b>{_esc(sow.jurisdiction.label)}</b> &nbsp;|&nbsp; "
            f"Governing law: {_esc(sow.governing_law)}",
            subtitle_style,
        )
    )
    for meta in effective_date_metadata(sow):
        story.append(Paragraph(_esc(meta), subtitle_style))
    if status_note:
        story.append(Paragraph(_esc(status_note), subtitle_style))
    story.append(Spacer(1, 7 * mm))

    story.append(Paragraph("Executive summary", heading_style))
    story.append(Paragraph(_esc(sow.executive_summary) or "—", body_style))
    story.append(Spacer(1, 3 * mm))

    # ---------------------------------------------------------------- clauses
    story.append(Paragraph("Clauses", heading_style))
    for clause in sow.clauses:
        block = [
            Paragraph(f"{_esc(clause.number)}. {_esc(clause.heading)}", heading_style),
            Paragraph(_esc(clause.body) or "<i>Empty clause.</i>", body_style),
        ]
        if clause.citations:
            block.append(
                Paragraph(
                    "Evidence: " + ", ".join(_esc(citation) for citation in clause.citations),
                    small_style,
                )
            )
        block.append(Spacer(1, 3 * mm))
        # Keep the heading with at least the first lines of its body.
        story.append(KeepTogether(block[:2]))
        story.extend(block[2:])

    # ---------------------------------------------------------------- payments
    if sow.payment_schedule:
        story.append(PageBreak())
        story.append(Paragraph("Payment schedule", heading_style))
        rows = [[
            Paragraph("<b>#</b>", small_style),
            Paragraph("<b>Milestone</b>", small_style),
            Paragraph("<b>Trigger</b>", small_style),
            Paragraph("<b>%</b>", small_style),
        ]]
        for index, payment in enumerate(sow.payment_schedule, start=1):
            rows.append(
                [
                    Paragraph(str(index), small_style),
                    Paragraph(_esc(payment.name), small_style),
                    Paragraph(_esc(payment.trigger), small_style),
                    Paragraph(f"{payment.percentage:.1f}%", small_style),
                ]
            )
        total = sum(payment.percentage for payment in sow.payment_schedule)
        rows.append([
            Paragraph("", small_style),
            Paragraph("<b>Total</b>", small_style),
            Paragraph("", small_style),
            Paragraph(f"<b>{total:.1f}%</b>", small_style),
        ])
        table = Table(rows, colWidths=[9 * mm, 44 * mm, 92 * mm, 18 * mm], repeatRows=1, splitByRow=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(SURFACE)),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor(INK)),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.4),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("ALIGN", (3, 0), (3, -1), "RIGHT"),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor(RULE)),
                    ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(table)
        story.append(Spacer(1, 5 * mm))

    # ---------------------------------------------------------------- annexes
    for heading, items in (
        ("Compliance notes", sow.compliance_notes),
        ("Assumptions and dependencies", sow.assumptions_and_dependencies),
    ):
        if not items:
            continue
        story.append(Paragraph(heading, heading_style))
        for item in items:
            story.append(Paragraph(f"• {_esc(item)}", body_style))

    for heading, text in (
        ("Acceptance process", sow.acceptance_process),
        ("Change control", sow.change_control),
        ("Data protection", sow.data_protection),
        ("Intellectual property", sow.intellectual_property),
        ("Termination", sow.termination),
    ):
        if not text:
            continue
        story.append(Paragraph(heading, heading_style))
        story.append(Paragraph(_esc(text), body_style))

    # ---------------------------------------------------------------- signatures
    story.append(Spacer(1, 8 * mm))
    story.append(Paragraph("Signatures", heading_style))
    signature_rows = [
        ["For the Client", "For the Supplier"],
        [_esc(sow.client_name), _esc(sow.vendor_name)],
        ["Name: ____________________", "Name: ____________________"],
        ["Title: ____________________", "Title: ____________________"],
        ["Signature: ________________", "Signature: ________________"],
        ["Date: _____________________", "Date: _____________________"],
    ]
    signature = Table(signature_rows, colWidths=[83 * mm, 83 * mm])
    signature.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.HexColor(RULE)),
            ]
        )
    )
    story.append(signature)

    if sow.schedules:
        story.append(PageBreak())
        story.append(Paragraph("Attached schedules", heading_style))

        def is_scalar(value: object) -> bool:
            return not isinstance(value, (dict, list, tuple))

        def make_table(rows: list, widths: list, *, header: bool = True) -> Table:
            table = Table(rows, colWidths=widths, repeatRows=1 if header else 0, splitByRow=1)
            style = [
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor(RULE)),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.2),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
            if header:
                style += [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(SURFACE)),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ]
            table.setStyle(TableStyle(style))
            return table

        def scalar_dict_table(mapping: dict) -> Table:
            rows = [
                [
                    Paragraph(f"<b>{_esc(schedule_field_label(key))}</b>", small_style),
                    Paragraph(_esc(format_schedule_value(key, value)), small_style),
                ]
                for key, value in mapping.items()
            ]
            return make_table(rows, [55 * mm, 115 * mm], header=False)

        def records_table(records: list) -> Table:
            keys: list[str] = []
            for record in records:
                for key in record:
                    if str(key) not in keys:
                        keys.append(str(key))
            rows = [
                [Paragraph(f"<b>{_esc(schedule_field_label(key))}</b>", small_style) for key in keys]
            ]
            for record in records:
                rows.append([
                    Paragraph(_esc(format_schedule_value(key, record.get(key, ""))), small_style)
                    for key in keys
                ])
            width = 170 * mm / max(1, len(keys))
            return make_table(rows, [width] * len(keys))

        def render_field(label: str, key: object, value: object, level: int = 0) -> None:
            """Render every value in a schedule (recursively), so appendices are complete."""
            if isinstance(value, dict):
                if value and all(is_scalar(nested) for nested in value.values()):
                    story.append(Paragraph(f"<b>{_esc(label)}</b>", body_style))
                    story.append(scalar_dict_table(value))
                else:
                    story.append(Paragraph(f"<b>{_esc(label)}</b>", body_style))
                    for nested_key, nested_value in value.items():
                        render_field(
                            schedule_field_label(nested_key), nested_key, nested_value, level + 1
                        )
            elif isinstance(value, (list, tuple)):
                record_list = bool(value) and all(
                    isinstance(item, dict) and all(is_scalar(nested) for nested in item.values())
                    for item in value
                )
                if record_list:
                    story.append(Paragraph(f"<b>{_esc(label)}</b>", body_style))
                    story.append(records_table(list(value)))
                else:
                    story.append(Paragraph(f"<b>{_esc(label)}</b>", body_style))
                    for item in value:
                        if isinstance(item, dict):
                            heading = (
                                item.get("role") or item.get("name") or item.get("title") or item.get("id") or ""
                            )
                            if heading:
                                story.append(Paragraph(f"• {_esc(str(heading))}", body_style))
                            for nested_key, nested_value in item.items():
                                if str(nested_key) in {"role", "name", "title", "id"} and str(
                                    nested_value
                                ) == str(heading):
                                    continue
                                render_field(
                                    schedule_field_label(nested_key),
                                    nested_key,
                                    nested_value,
                                    level + 1,
                                )
                        elif isinstance(item, (dict, list, tuple)):
                            render_field(schedule_field_label(key), key, item, level + 1)
                        else:
                            story.append(
                                Paragraph(f"• {_esc(format_schedule_value(key, item))}", small_style)
                            )
            else:
                text = (
                    f"<b>{_esc(label)}:</b> {_esc(format_schedule_value(key, value))}"
                )
                story.append(Paragraph(text, small_style if level else body_style))

        for schedule in sow.schedules:
            identifier = schedule_identifier(schedule)
            heading = f"{identifier} — {schedule.get('title', '')}"
            story.append(Paragraph(_esc(heading), heading_style))
            if schedule.get("source"):
                story.append(Paragraph(_esc(f"Source: {schedule['source']}"), small_style))

            handled = {"schedule", "id", "title", "source"}
            if schedule.get("milestones"):
                for milestone in schedule.get("milestones") or []:
                    story.append(Paragraph(
                        f"<b>{_esc(str(milestone.get('id', '')))} — {_esc(str(milestone.get('name', '')))}</b>",
                        body_style,
                    ))
                    if milestone.get("objective"):
                        story.append(Paragraph(_esc(str(milestone["objective"])), body_style))
                    if milestone.get("duration_weeks") is not None:
                        story.append(Paragraph(_esc(f"Duration: {milestone['duration_weeks']} week(s)"), small_style))
                    if milestone.get("weeks"):
                        story.append(Paragraph(_esc(f"Weeks: {milestone['weeks']}"), small_style))
                    if milestone.get("story_points") is not None:
                        story.append(Paragraph(_esc(f"Story points: {milestone['story_points']}"), small_style))
                    amount = milestone.get("amount_eur")
                    percentage = milestone.get("payment_percentage")
                    if amount is not None or percentage is not None:
                        parts = []
                        if amount is not None:
                            parts.append(format_schedule_value("amount_eur", amount))
                        if percentage is not None:
                            parts.append(format_schedule_value("payment_percentage", percentage))
                        story.append(Paragraph(_esc(" · ".join(parts)), small_style))
                    if milestone.get("stories"):
                        story.append(Paragraph(
                            _esc("Stories: " + ", ".join(str(story_id) for story_id in milestone["stories"])),
                            small_style,
                        ))
                    for epic in milestone.get("epics") or []:
                        story.append(Paragraph(
                            f"{_esc(str(epic.get('key', '')))}: {_esc(str(epic.get('name', '')))}", body_style
                        ))
                        if epic.get("objective"):
                            story.append(Paragraph(_esc(str(epic["objective"])), small_style))
                        if epic.get("story_points") is not None:
                            story.append(Paragraph(_esc(f"Epic story points: {epic['story_points']}"), small_style))
                        for work_item in epic.get("stories") or []:
                            title = work_item.get("title") or work_item.get("name") or work_item.get("id") or ""
                            if not title and work_item.get("key"):
                                title = str(work_item.get("key"))
                            points = work_item.get("points", work_item.get("story_points"))
                            story.append(Paragraph(
                                _esc(
                                    f"• {title}"
                                    + (f" ({points} points)" if points is not None else "")
                                    + (
                                        f" [{work_item.get('key')}]"
                                        if work_item.get("key") and str(work_item.get("key")) not in str(title)
                                        else ""
                                    )
                                ),
                                small_style,
                            ))
                            if work_item.get("statement"):
                                story.append(Paragraph(_esc(str(work_item["statement"])), small_style))
                            if work_item.get("priority") is not None:
                                story.append(Paragraph(_esc(f"Priority: {work_item['priority']}"), small_style))
                            if work_item.get("labels"):
                                labels = ", ".join(str(item) for item in work_item.get("labels") or [])
                                story.append(Paragraph(_esc(f"Labels: {labels}"), small_style))
                            if "depends_on" in work_item:
                                dependencies = work_item.get("depends_on") or []
                                story.append(Paragraph(
                                    _esc(
                                        "Depends on: "
                                        + (", ".join(str(item) for item in dependencies) if dependencies else "none")
                                    ),
                                    small_style,
                                ))
                            for criterion in work_item.get("acceptance_criteria") or work_item.get(
                                "criteria"
                            ) or []:
                                if isinstance(criterion, dict):
                                    text = (
                                        f"GIVEN {criterion.get('given', '')} "
                                        f"WHEN {criterion.get('when', '')} "
                                        f"THEN {criterion.get('then', '')}"
                                    )
                                else:
                                    text = str(criterion)
                                story.append(Paragraph(_esc(f"– {text}"), small_style))
                handled.add("milestones")
                for label, key in (
                    ("Non-functional requirements", "non_functional_requirements"),
                    ("Definition of Done", "definition_of_done"),
                ):
                    items = schedule.get(key) or []
                    if items:
                        story.append(Paragraph(label, heading_style))
                        for item in items:
                            story.append(Paragraph(_esc(f"• {item}"), small_style))
                    handled.add(key)
                if (
                    schedule.get("estimated_total_points") is not None
                    or schedule.get("estimated_duration_weeks") is not None
                ):
                    story.append(Paragraph(
                        _esc(
                            f"Estimated total points: {schedule.get('estimated_total_points')} · "
                            f"estimated duration: {schedule.get('estimated_duration_weeks')} week(s)"
                        ),
                        small_style,
                    ))
                handled.update({"estimated_total_points", "estimated_duration_weeks"})

            # A top-level liability-cap schedule is rendered as an amount table as well as
            # retaining every related constraint/confirmation field below.
            cap_keys = [key for key in schedule if str(key).endswith("_eur") and "cap" in str(key)]
            if cap_keys:
                story.append(Paragraph("Liability caps", heading_style))
                rows = [
                    [
                        Paragraph(f"<b>{_esc(schedule_field_label(key))}</b>", small_style),
                        Paragraph(_esc(format_schedule_value(key, schedule[key])), small_style),
                    ]
                    for key in cap_keys
                ]
                story.append(make_table(rows, [80 * mm, 90 * mm], header=False))
                handled.update(cap_keys)

            for key, value in schedule.items():
                if key in handled:
                    continue
                render_field(schedule_field_label(key), key, value)

    story.append(Spacer(1, 6 * mm))
    story.append(
        Paragraph(
            f"Generated by SOWSprint.ai on {sow.generated_at:%Y-%m-%d %H:%M} UTC · "
            f"{sow.word_count():,} words · {len(sow.clauses)} clauses · "
            f"{len(sow.retrieved_evidence_ids)} retrieved-evidence link(s)",
            small_style,
        )
    )

    document.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return path


def _footer(canvas, document) -> None:
    """Draw the page footer with a page counter."""
    from reportlab.lib import colors
    from reportlab.lib.units import mm

    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor(RULE))
    canvas.setLineWidth(0.4)
    canvas.line(20 * mm, 15 * mm, 190 * mm, 15 * mm)
    canvas.setFont("Helvetica", 7.4)
    canvas.setFillColor(colors.HexColor(MUTED))
    canvas.drawString(20 * mm, 11 * mm, "SOWSprint.ai — generated Statement of Work")
    canvas.drawRightString(190 * mm, 11 * mm, f"Page {document.page}")
    canvas.restoreState()


def _esc(text: str) -> str:
    """Escape XML-significant characters for ReportLab's mini-HTML parser."""
    return (
        (text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
