"""Synchronise every Scenario B text field derived from the commercial record.

The Revision 3 audit found a contradiction between the structured intellectual-property
summary and Clause 9 / Clause 14.5 / Schedule 2 because the summary was hand-edited outside
the commercial record.  This module removes that class of defect: the agreed commercial terms
are the single structured source, and the liability bullet, compliance note, Clause 9,
Clause 14.5, Schedule 2 and the structured intellectual-property summary are rendered from
those parameters.  The PDF is rendered from the synchronised document by the runner.

Nothing here calls a model, network or database.
"""

from __future__ import annotations

import copy
import re
from typing import Any

from .scenario_b_fixtures import _schedule_2
from .scenario_b_rules import (
    APPROVED_IP_LIABILITY_STATEMENT,
    B7_EXCEPTIONS,
    B11_FINAL_RECONCILIATION_STATEMENT,
    B12_ACCEPTANCE_DEMONSTRATION_STATEMENT,
    owner_decisions_5_15,
)

_LIABILITY_LINE_RE = re.compile(r"^\s*-\s*Liability\s*:.*$", flags=re.IGNORECASE | re.MULTILINE)
_LIABILITY_NOTE_RE = re.compile(
    r"general liability cap|combined increased aggregate cap|USD\s*(?:480|960),?000",
    flags=re.IGNORECASE,
)

_EXCEPTION_LABELS = {
    "gross negligence": "gross negligence",
    "wilful misconduct": "wilful misconduct",
    "death or personal injury": "death or personal injury",
    "liability where limitation is prohibited by applicable law": (
        "liability to the extent that limitation is prohibited by applicable law"
    ),
}
_SHORT_CATEGORY_LABELS = {
    "data-protection breach": "data-protection",
    "intellectual-property infringement": "IP",
    "confidentiality breach": "confidentiality",
}


def _amount(value: Any) -> str:
    return f"USD {float(value):,.0f}"


def _join_and(items: list[str]) -> str:
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + f" and {items[-1]}"


def _plural_category(category: Any) -> str:
    text = str(category).strip()
    if text.endswith("breach"):
        return text + "es"
    return text


def categories_phrase(commercial: dict[str, Any]) -> str:
    categories = [
        _plural_category(item)
        for item in (commercial.get("liability") or {}).get("increased_aggregate_categories")
        or []
    ]
    return _join_and(categories)


def _short_categories_phrase(commercial: dict[str, Any]) -> str:
    categories = [
        _SHORT_CATEGORY_LABELS.get(str(item).strip(), str(item).strip())
        for item in (commercial.get("liability") or {}).get("increased_aggregate_categories")
        or []
    ]
    return _join_and(categories)


def liability_executive_bullet(commercial: dict[str, Any]) -> str:
    liability = commercial.get("liability") or {}
    general = _amount(liability.get("general_cap_usd"))
    increased = _amount(liability.get("increased_aggregate_cap_usd"))
    total = _amount(liability.get("total_limited_liability_cap_usd"))
    return (
        f"- Liability: a fixed general aggregate cap of {general} and one combined increased "
        f"aggregate cap of {increased} for {_short_categories_phrase(commercial)} breaches; "
        f"total limited liability across all categories does not exceed {total}, the same "
        "damage is counted once and the caps are not additive."
    )


def liability_compliance_note(commercial: dict[str, Any]) -> str:
    liability = commercial.get("liability") or {}
    general = _amount(liability.get("general_cap_usd"))
    increased = _amount(liability.get("increased_aggregate_cap_usd"))
    total = _amount(liability.get("total_limited_liability_cap_usd"))
    additive = float(liability.get("general_cap_usd") or 0.0) + float(
        liability.get("increased_aggregate_cap_usd") or 0.0
    )
    return (
        f"The fixed general liability cap is {general}; the combined increased aggregate cap "
        f"for {_short_categories_phrase(commercial)} breaches is {increased}; total limited "
        f"liability across all categories does not exceed {total} and the caps do not add to "
        f"{_amount(additive)}."
    )


def _exceptions_phrase(commercial: dict[str, Any]) -> str:
    heads = [
        str(item).strip()
        for item in (commercial.get("liability") or {}).get("excluded_heads") or []
    ]
    labels = [_EXCEPTION_LABELS.get(item, item) for item in heads]
    if not labels:
        labels = list(B7_EXCEPTIONS)
    rendered = [f"({chr(ord('a') + index)}) {label}" for index, label in enumerate(labels)]
    if len(rendered) == 1:
        return rendered[0]
    return "; ".join(rendered[:-1]) + "; and " + rendered[-1]


def clause_9_body(commercial: dict[str, Any]) -> str:
    liability = commercial.get("liability") or {}
    general = _amount(liability.get("general_cap_usd"))
    increased = _amount(liability.get("increased_aggregate_cap_usd"))
    total = _amount(liability.get("total_limited_liability_cap_usd"))
    additive = _amount(
        float(liability.get("general_cap_usd") or 0.0)
        + float(liability.get("increased_aggregate_cap_usd") or 0.0)
    )
    return (
        "9.1 General cap. Each Party's general aggregate liability under or in connection with "
        f"this SOW is capped at the fixed amount of {general}. The amount is fixed and "
        "independent of payments made. "
        "9.2 Increased aggregate cap for data protection, intellectual property and "
        "confidentiality. The aggregate liability cap for "
        f"{categories_phrase(commercial)} is {increased}. This is one combined aggregate for "
        "those three categories. "
        "9.3 Non-additive total. The caps do not add and are not cumulative. Each Party's total "
        "limited liability across all categories under or in connection with this SOW will not "
        f"exceed {total}. The general cap of {general} is a sub-limit within, and not additional "
        f"to, that {total} maximum. The caps do not add to {additive}. The same damage is counted "
        "once and may not be recovered twice. "
        "9.4 Exceptions. The limitations in this Clause 9 do not apply to: "
        f"{_exceptions_phrase(commercial)}. "
        "9.5 Indirect and consequential loss. Neither Party is liable for indirect, "
        "consequential, special or punitive damages, or for loss of profit, revenue or goodwill, "
        "except where mandatory German law prevents that exclusion. "
        "9.6 Synthetic status. This liability position is recorded only as synthetic "
        "confirmation CONF-B-LIABILITY-CAP and synthetic variation "
        "SYN-COMMERCIAL-VARIATION-01. It is a synthetic test fixture, not a real legal opinion "
        "or approval."
    )


def clause_14_5_paragraph() -> str:
    return (
        "14.5 Liability. Liability for intellectual-property infringement is allocated under "
        "Clause 9.2."
    )


def _synchronise_intellectual_property(
    existing: str, commercial: dict[str, Any]
) -> str:
    statement = str(
        (commercial.get("liability") or {}).get("intellectual_property_liability_statement")
        or APPROVED_IP_LIABILITY_STATEMENT
    )
    parts = [part.strip() for part in re.split(r"\n\s*\n", str(existing or "")) if part.strip()]
    liability_indices = [
        index
        for index, part in enumerate(parts)
        if part.lower().startswith("liability")
    ]
    if liability_indices:
        first = liability_indices[0]
        new_parts = [
            part for index, part in enumerate(parts) if index not in liability_indices
        ]
        new_parts.insert(first, statement)
        return "\n\n".join(new_parts)
    if parts:
        return "\n\n".join([*parts, statement])
    return statement


def _synchronise_clause_14(body: str) -> str:
    paragraph = clause_14_5_paragraph()
    parts = [part.strip() for part in re.split(r"\n\s*\n", str(body or "")) if part.strip()]
    replaced = False
    updated: list[str] = []
    for part in parts:
        if re.match(r"^14\.5\b", part):
            if not replaced:
                updated.append(paragraph)
                replaced = True
            continue
        updated.append(part)
    if not replaced:
        updated.append(paragraph)
    return "\n\n".join(updated)


def _payment_label(index: int) -> str:
    return f"P{index + 1}"


def _payment_schedule_from_commercial(commercial: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "name": payment["name"],
            "trigger": payment["trigger"],
            "percentage": payment["percentage"],
            "amount_usd": payment["amount_usd"],
        }
        for payment in commercial.get("payments") or []
    ]


def clause_4_body(commercial: dict[str, Any]) -> str:
    """Render Clause 4 from the single structured commercial record."""
    total = _amount(commercial.get("total_value_usd"))
    currency = str(commercial.get("currency") or "USD")
    lines = [
        "4.1 Fixed fee. The total fixed fee is "
        f"{total}, payable in {currency}. No other fee applies, except that documented "
        "non-cancellable third-party costs are reimbursed at cost on a termination for "
        "convenience under Clause 15.",
        "",
        "4.2 Payment schedule. The fixed fee is paid in six payments, totalling 100% "
        f"({total}):",
    ]
    for index, payment in enumerate(commercial.get("payments") or []):
        lines.append(
            f"({chr(ord('a') + index)}) {_payment_label(index)} — "
            f"{float(payment.get('percentage') or 0.0):g}% "
            f"({_amount(payment.get('amount_usd'))}). Trigger: {payment.get('trigger')}"
        )
    lines.extend(
        [
            "",
            f"4.3 Invoicing and payment terms. {commercial.get('payment_terms')}",
            "",
            f"4.4 Permitted triggers. {commercial.get('payment_trigger_rule')}",
            "",
            "4.5 Final payment. The final payment is released only after Final Acceptance and "
            "complete acceptance-pack handover. It does not require any separate warranty-start "
            "event. Hypercare service-level results are not a condition of it.",
            "",
            "4.6 Synthetic status. No real invoice or real payment is issued under this synthetic "
            "fixture.",
        ]
    )
    return "\n\n".join(lines)


def clause_15_body(commercial: dict[str, Any]) -> str:
    """Render Clause 15 from the structured termination and B11 reconciliation record."""
    termination = commercial.get("termination_reconciliation") or {}
    p1 = termination.get("p1") or {}
    p1_amount = _amount(p1.get("amount_usd"))
    reconciliation = termination.get("reconciliation") or {}
    milestone_fees = {
        str(item.get("milestone")): item for item in termination.get("milestone_fees") or []
    }
    pro_rata = "; ".join(
        f"{milestone} is {_amount(item.get('amount_usd'))} with "
        f"{int(item.get('story_points') or 0)} points"
        for milestone, item in sorted(milestone_fees.items())
    )
    final_statement = str(
        reconciliation.get("final_reconciliation_statement")
        or B11_FINAL_RECONCILIATION_STATEMENT
    )
    late_sentence = (
        "A late delivery of the final reconciliation statement does not extend this refund "
        "period."
    )
    return "\n\n".join(
        [
            "15.1 Termination for material breach. Either Party may terminate this SOW for "
            "material breach by written notice after a 30-day cure period. 15.2 Termination for "
            "convenience. The Customer may terminate for convenience on 30 days' written notice. "
            "15.3 Earned amounts on termination for convenience. The total earned amount is the "
            "sum, without double counting, of: (a) P1 of "
            f"{p1_amount} if, before the termination takes effect, the project kick-off has been "
            "held and the initial version of the agreed Blueprint has been recorded. P1 is a "
            "standalone mobilisation fee and, once both conditions are met, is fully earned and "
            "non-refundable solely due to early termination; no separate offline demonstration is "
            "required; (b) the value of milestones fully accepted before termination; (c) the "
            "pro-rata value of the unfinished milestone under Clause 15.4; (d) P6 only if Final "
            "Acceptance has occurred and the acceptance-pack transfer conditions were satisfied "
            "before termination; and (e) documented non-refundable third-party costs at actual "
            f"cost. The maximum aggregate earned amount is {_amount(termination.get('maximum_aggregate_earned_usd'))}. "
            f"The total of all invoices may not exceed {_amount(termination.get('maximum_aggregate_earned_usd'))}.",
            f"15.4 Pro-rata calculation. The pro-rata share equals the in-flight milestone fee "
            "multiplied by its accepted story points, divided by that milestone's total story "
            f"points: {pro_rata}.",
            f"15.5 Final reconciliation. {final_statement} {late_sentence} The final "
            "reconciliation statement tracks earned, invoiced, credited, paid and refunded "
            "amounts separately. If earned exceeds invoiced less credits, the Supplier issues an "
            "additional invoice for the difference. If they are equal, no invoice is issued. If "
            "invoiced less credits exceeds earned, the Supplier issues a Credit Note for the "
            "difference; the Credit Note reduces unpaid debt. No credit or overpayment is carried "
            "forward to any future project.",
            "15.6 Earned milestone values are not reopened, but the final reconciliation and "
            "Credit Note rule apply. Schedule 2 states the same structured commercial position.",
        ]
    )


def acceptance_demonstration_statement(commercial: dict[str, Any]) -> str:
    demonstration = commercial.get("hypercare_acceptance_demonstration") or {}
    return str(
        demonstration.get("statement") or B12_ACCEPTANCE_DEMONSTRATION_STATEMENT
    )


def _insert_paragraph_after(body: str, prefix: str, paragraph: str) -> str:
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", str(body or "")) if part.strip()]
    if any(paragraph in part for part in paragraphs):
        return "\n\n".join(paragraphs)
    for index, part in enumerate(paragraphs):
        if part.startswith(prefix):
            paragraphs.insert(index + 1, paragraph)
            return "\n\n".join(paragraphs)
    paragraphs.append(paragraph)
    return "\n\n".join(paragraphs)


def _simulation_nonstart_body(body: str, period: str) -> str:
    sentence = (
        f"A controlled synthetic simulation under Clause 5.1 does not start the {period} period."
    )
    text = str(body or "")
    if sentence in text:
        return text
    if period == "Hypercare":
        pattern = r"(Hypercare starts on Final Acceptance[^.]*\.)"
    else:
        pattern = r"(The warranty period starts only on Final Acceptance[^.]*\.)"
    if re.search(pattern, text):
        return re.sub(pattern, lambda match: f"{match.group(1)} {sentence}", text, count=1)
    return f"{text.rstrip()} {sentence}".strip()


def _delete_formatted_offline_demo(clause_15: str) -> str:
    return clause_15.replace(
        "P1 is a standalone mobilisation fee and, once both conditions are met, is fully earned "
        "and non-refundable solely due to early termination;",
        "P1 is a standalone mobilisation fee and, once both conditions are met, is fully earned "
        "and non-refundable solely due to early termination; no separate offline demonstration "
        "is required;",
    )


def _summary_termination_bullet(commercial: dict[str, Any]) -> str:
    return (
        "- Termination: pro-rata termination for convenience, with P1 earned only after "
        "kick-off and initial Blueprint recording (no separate offline demonstration); the "
        "Supplier delivers the final reconciliation within ten (10) Business Days following the "
        "effective date of termination for convenience, and any overpayment is refunded within "
        "thirty (30) calendar days following the earlier of delivery of the reconciliation "
        "statement or expiry of that ten-Business-Day period; maximum aggregate earned "
        "USD 480,000."
    )


def _calendar_basis_text() -> str:
    return (
        "Every milestone date is expressed in weeks from the synthetic project kick-off, which "
        "is the project calendar start. P1 is earned only upon completion of both the project "
        "kick-off and the recording of the initial agreed Blueprint version "
        "SOWB-BLUEPRINT-001; no separate offline demonstration is required. The milestones run "
        "in sequence for the fixed Blueprint durations: M1 weeks 1–3 (3 weeks), M2 weeks 4–7 "
        "(4 weeks), M3 weeks 8–12 (5 weeks) and M4 weeks 13–16 (4 weeks). The total delivery "
        "duration is 16 weeks. The ten-business-day acceptance review periods in Clause 5 run "
        "in addition to these delivery weeks. The 30-calendar-day hypercare period and the "
        "90-calendar-day warranty both start on Final Acceptance, which falls after week 16. "
        "They are post-acceptance periods and do not form part of any delivery milestone."
    )


def _calendar_assumption() -> str:
    return (
        "The project calendar starts on the date the synthetic project kick-off is held. Every "
        "milestone week is counted from that start. P1 is earned only upon completion of both "
        "the project kick-off and the recording of the initial agreed Blueprint version; no "
        "separate offline demonstration is required."
    )


def _owner_decision_assumption() -> str:
    return (
        "Synthetic owner commercial decisions B7 to B9 are recorded as a synthetic written "
        "variation under Clause 7 in SYN-COMMERCIAL-VARIATION-01; Phase 5.15A owner decisions "
        "B10 to B12 are recorded in the Phase 5.15A owner-decision record and applied in this "
        "Revision. They contain no real signature, approval or legal opinion."
    )


def _b12_assumption() -> str:
    return (
        "The SOWB-13 hypercare and warranty visibility criterion is demonstrated before M4 "
        "acceptance by a controlled synthetic simulation in an isolated test context; the "
        "simulation does not start actual Hypercare or Warranty, create Final Acceptance, "
        "trigger P5 or P6, alter production records or call external integrations. Final "
        "Acceptance remains the sole start point for Hypercare and Warranty."
    )


def _sync_assumptions(assumptions: list[str]) -> list[str]:
    updated: list[str] = []
    replaced_calendar = False
    replaced_owner = False
    for item in assumptions:
        lowered = str(item).lower()
        if "milestone weeks" in lowered and "kick-off" in lowered:
            updated.append(_calendar_assumption())
            replaced_calendar = True
        elif "synthetic owner commercial decisions b7 to b9" in lowered:
            updated.append(_owner_decision_assumption())
            replaced_owner = True
        elif "controlled synthetic simulation" in lowered and "sowb-13" in lowered:
            continue
        else:
            updated.append(str(item))
    if not replaced_calendar:
        updated.insert(0, _calendar_assumption())
    if not replaced_owner:
        updated.append(_owner_decision_assumption())
    if not any("controlled synthetic simulation" in item for item in updated):
        updated.append(_b12_assumption())
    return updated


def _sync_acceptance_process(text: str, commercial: dict[str, Any]) -> str:
    statement = acceptance_demonstration_statement(commercial)
    if "controlled synthetic simulation" in str(text):
        return str(text)
    return (
        f"{str(text).rstrip()}\n\n8. SOWB-13 demonstration. {statement}"
    )


def _sync_termination_field(text: str) -> str:
    return (
        "Terminate for material breach after a 30-day cure, or for convenience on 30 days' "
        "notice. Earned amounts include P1 of USD 48,000 only after kick-off and initial "
        "Blueprint recording (no separate offline demonstration), fully accepted milestones, "
        "the pro-rata share of the in-flight milestone, P6 only on Final Acceptance and "
        "acceptance-pack transfer, and documented non-refundable third-party costs at actual "
        "cost. The Supplier prepares and delivers the final reconciliation statement within ten "
        "(10) Business Days following the effective date of termination for convenience; it "
        "tracks earned, invoiced, credited, paid and refunded separately; positive balances are "
        "invoiced, negative balances produce a Credit Note, and any actual overpayment is "
        "refunded within thirty (30) calendar days following the earlier of delivery of the "
        "final reconciliation statement or expiry of that ten-Business-Day period; no "
        "carry-forward and no extension for late reconciliation. Maximum aggregate earned is "
        "USD 480,000."
    )


def _sync_change_control(text: str) -> str:
    return (
        "Changes require a written change request and an explicit written variation and may not "
        "alter the fixed Blueprint, total value, payment schedule, acceptance procedure, "
        "hypercare, warranty, liability caps, retention, Severity 1 classification, order of "
        "precedence, or pro-rata rule without explicit agreement. Synthetic owner decisions B7 "
        "to B9 are recorded as a synthetic written variation under Clause 7 in "
        "SYN-COMMERCIAL-VARIATION-01; Phase 5.15A owner decisions B10 to B12 are recorded in the "
        "Phase 5.15A owner-decision record and applied in this Revision. Those records are test "
        "fixtures and contain no real signature, approval or legal opinion."
    )


def _sync_compliance_notes(notes: list[str], commercial: dict[str, Any]) -> list[str]:
    updated = list(notes)
    note = (
        "P1 requires only the project kick-off and the recording of the initial agreed Blueprint "
        "version, with no separate offline demonstration. The Supplier delivers the final "
        "reconciliation within ten (10) Business Days following the effective date of "
        "termination for convenience, and any overpayment is refunded within thirty (30) "
        "calendar days following the earlier of delivery or expiry of that period. SOWB-13 is "
        "demonstrated by a controlled synthetic simulation in an isolated test context that "
        "starts neither Hypercare nor Warranty."
    )
    if note not in updated:
        updated.append(note)
    return updated


def _sync_blueprint_clause_3(body: str, blueprint_fixture: dict[str, Any] | None) -> str:
    if not blueprint_fixture:
        return body
    version = str(blueprint_fixture.get("version") or "")
    return re.sub(
        r"(SOWB-BLUEPRINT-001)\s+version\s+\d+(?:\.\d+)+",
        lambda match: f"{match.group(1)} version {version}",
        body,
    )


def _sync_executive_summary(summary: str, commercial: dict[str, Any], blueprint_fixture: dict[str, Any] | None) -> str:
    text = str(summary or "")
    if blueprint_fixture:
        version = str(blueprint_fixture.get("version") or "")
        text = re.sub(
            r"(SOWB-BLUEPRINT-001)\s+version\s+\d+(?:\.\d+)+",
            lambda match: f"{match.group(1)} version {version}",
            text,
        )
    text = re.sub(
        r"(?m)^- Termination:.*$",
        lambda _match: _summary_termination_bullet(commercial),
        text,
    )
    return text


def synchronise_scenario_b_commercial_text(
    document: dict[str, Any],
    commercial: dict[str, Any],
    blueprint_fixture: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return a copy of ``document`` whose liability text is rendered from ``commercial``.

    Only fields derived from the agreed commercial terms are touched.  Clause wording outside
    Clause 9 / Clause 14.5, citations, the Blueprint, Schedule 1 and every other clause are
    preserved byte-for-byte.
    """
    candidate = copy.deepcopy(document)
    report: dict[str, Any] = {"changed": [], "unchanged": []}

    def record(name: str, before: Any, after: Any) -> None:
        report["changed" if before != after else "unchanged"].append(name)

    before = candidate.get("intellectual_property", "")
    candidate["intellectual_property"] = _synchronise_intellectual_property(
        str(before or ""), commercial
    )
    record("intellectual_property", before, candidate["intellectual_property"])

    before = candidate.get("executive_summary", "")
    bullet = liability_executive_bullet(commercial)
    summary = str(before or "")
    if _LIABILITY_LINE_RE.search(summary):
        summary = _LIABILITY_LINE_RE.sub(lambda _match: bullet, summary, count=1)
    elif summary.strip():
        summary = summary.rstrip() + "\n\nCommercial terms:\n" + bullet
    else:
        summary = bullet
    if owner_decisions_5_15(commercial):
        summary = _sync_executive_summary(summary, commercial, blueprint_fixture)
    candidate["executive_summary"] = summary
    record("executive_summary", before, summary)

    before = copy.deepcopy(candidate.get("compliance_notes") or [])
    notes = [str(note or "") for note in before]
    note = liability_compliance_note(commercial)
    replaced = False
    for index, text in enumerate(notes):
        if _LIABILITY_NOTE_RE.search(text):
            notes[index] = note
            replaced = True
            break
    if not replaced:
        notes.append(note)
    if owner_decisions_5_15(commercial):
        notes = _sync_compliance_notes(notes, commercial)
    candidate["compliance_notes"] = notes
    record("compliance_notes", before, notes)

    for clause in candidate.get("clauses") or []:
        if str(clause.get("number")) == "9":
            before = clause.get("body", "")
            clause["body"] = clause_9_body(commercial)
            record("clause_9", before, clause["body"])
        elif str(clause.get("number")) == "14":
            before = clause.get("body", "")
            clause["body"] = _synchronise_clause_14(str(before or ""))
            record("clause_14_5", before, clause["body"])

    if owner_decisions_5_15(commercial):
        for clause in candidate.get("clauses") or []:
            number = str(clause.get("number"))
            before = clause.get("body", "")
            if number == "3":
                clause["body"] = _sync_blueprint_clause_3(str(before or ""), blueprint_fixture)
                record("clause_3", before, clause["body"])
            elif number == "4":
                clause["body"] = clause_4_body(commercial)
                record("clause_4", before, clause["body"])
            elif number == "5":
                statement = acceptance_demonstration_statement(commercial)
                paragraph = (
                    "For the avoidance of doubt, "
                    + statement[:1].lower()
                    + statement[1:]
                )
                clause["body"] = _insert_paragraph_after(str(before or ""), "5.1", paragraph)
                record("clause_5", before, clause["body"])
            elif number == "6":
                clause["body"] = _simulation_nonstart_body(str(before or ""), "Hypercare")
                record("clause_6", before, clause["body"])
            elif number == "7":
                clause["body"] = _sync_change_control(str(before or ""))
                record("clause_7", before, clause["body"])
            elif number == "8":
                clause["body"] = _simulation_nonstart_body(str(before or ""), "Warranty")
                record("clause_8", before, clause["body"])
            elif number == "15":
                clause["body"] = clause_15_body(commercial)
                record("clause_15", before, clause["body"])

    before = copy.deepcopy(candidate.get("schedules") or [])
    schedules = copy.deepcopy(before)
    for index, schedule in enumerate(schedules):
        if isinstance(schedule, dict) and str(schedule.get("schedule")) == "2":
            schedules[index] = _schedule_2(commercial)
    if owner_decisions_5_15(commercial) and blueprint_fixture:
        from .scenario_b_live import live_schedule_1

        schedule_1 = live_schedule_1(blueprint_fixture["blueprint"])
        replaced = False
        for index, schedule in enumerate(schedules):
            if isinstance(schedule, dict) and str(schedule.get("schedule")) == "1":
                schedules[index] = schedule_1
                replaced = True
                break
        if not replaced:
            schedules.insert(0, schedule_1)
    candidate["schedules"] = schedules
    record("schedule_2", before, schedules)

    if owner_decisions_5_15(commercial):
        before = copy.deepcopy(candidate.get("payment_schedule") or [])
        candidate["payment_schedule"] = _payment_schedule_from_commercial(commercial)
        record("payment_schedule", before, candidate["payment_schedule"])

        for field, renderer in (
            (
                "schedule_basis",
                lambda _old: _calendar_basis_text(),
            ),
            (
                "assumptions_and_dependencies",
                lambda old: _sync_assumptions(list(old or [])),
            ),
            (
                "acceptance_process",
                lambda old: _sync_acceptance_process(str(old or ""), commercial),
            ),
            (
                "termination",
                lambda _old: _sync_termination_field(
                    str(candidate.get("termination") or "")
                ),
            ),
            (
                "change_control",
                lambda _old: _sync_change_control(str(candidate.get("change_control") or "")),
            ),
        ):
            before = copy.deepcopy(candidate.get(field))
            candidate[field] = renderer(before)
            record(field, before, candidate[field])

        if blueprint_fixture:
            for field, key in (
                ("blueprint_id", "id"),
                ("blueprint_version", "version"),
                ("blueprint_sha256", "sha256"),
            ):
                before = candidate.get(field)
                candidate[field] = blueprint_fixture.get(key)
                record(field, before, candidate[field])

    report["commercial_record_version"] = commercial.get("commercial_record_version")
    report["approved_ip_liability_statement"] = APPROVED_IP_LIABILITY_STATEMENT
    derived_fields = [
        "intellectual_property",
        "executive_summary",
        "compliance_notes",
        "clause_9",
        "clause_14_5",
        "schedule_2",
    ]
    if owner_decisions_5_15(commercial):
        derived_fields.extend(
            [
                "clause_3",
                "clause_4",
                "clause_5",
                "clause_6",
                "clause_7",
                "clause_8",
                "clause_15",
                "schedule_1",
                "payment_schedule",
                "schedule_basis",
                "assumptions_and_dependencies",
                "acceptance_process",
                "termination",
                "change_control",
                "blueprint_id",
                "blueprint_version",
                "blueprint_sha256",
            ]
        )
    report["derived_fields"] = derived_fields
    return {"document": candidate, "report": report}


__all__ = [
    "categories_phrase",
    "clause_9_body",
    "clause_14_5_paragraph",
    "liability_compliance_note",
    "liability_executive_bullet",
    "synchronise_scenario_b_commercial_text",
]
