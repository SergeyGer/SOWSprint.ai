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

from .scenario_b_clause_uniqueness import normalise_clause_5
from .scenario_b_fixtures import _schedule_2
from .scenario_b_rules import (
    APPROVED_IP_LIABILITY_STATEMENT,
    B7_EXCEPTIONS,
    B11_FINAL_RECONCILIATION_STATEMENT,
    B12_ACCEPTANCE_DEMONSTRATION_STATEMENT,
    B14_THIRD_PARTY_COST_STATEMENT,
    B17_FINAL_ACCEPTANCE_REVIEW_STATEMENT,
    B19_P6_FINAL_ACCEPTANCE_STATEMENT,
    B20_ADDITIONAL_INVOICE_FORMULA,
    B20_CREDIT_NOTE_RULE,
    B20_MAXIMUM_NET_INVOICED_USD,
    B20_NET_INVOICED_FORMULA,
    B21_BUSINESS_DAY_DEFINITION,
    B21_BUSINESS_DAY_RULE,
    B22_OWNER_DECISION_HISTORY,
    B23_REPEATED_REJECTION_RULE,
    B24_ACCEPTANCE_PACK_STATEMENT,
    B25_GDPR_EVIDENCE_STATEMENT,
    CF02_EXTERNAL_CALL_POLICY_STATEMENT,
    CF_OWNER_DECISION_HISTORY,
    owner_decisions_5_15,
    owner_decisions_5_16,
    owner_decisions_5_17,
    owner_decisions_5_18,
    owner_decisions_5_20a1,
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
    if owner_decisions_5_16(commercial):
        fee_sentence = (
            f"4.1 Fixed fee. The total fixed fee is {total}, payable in {currency}. No other "
            "fee applies. Documented non-refundable third-party costs at actual cost. They are "
            "reimbursable on a termination for convenience under Clause 15, are recovered once "
            "without double recovery and count toward the USD 480,000 maximum aggregate earned "
            "amount."
        )
    else:
        fee_sentence = (
            f"4.1 Fixed fee. The total fixed fee is {total}, payable in {currency}. No other fee "
            "applies, except that documented non-cancellable third-party costs are reimbursed at "
            "cost on a termination for convenience under Clause 15."
        )
    lines = [
        fee_sentence,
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
    final_payment = (
        "4.5 Final payment. "
        + B19_P6_FINAL_ACCEPTANCE_STATEMENT
        + " Final Acceptance also starts the 30-calendar-day hypercare and the 90-calendar-day "
        "warranty. It does not require any separate warranty-start event. Hypercare "
        "service-level results are not a condition of it."
        if owner_decisions_5_17(commercial)
        else (
            "4.5 Final payment. The final payment is released only after Final Acceptance and "
            "complete acceptance-pack handover. It does not require any separate warranty-start "
            "event. Hypercare service-level results are not a condition of it."
        )
    )
    lines.extend(
        [
            "",
            f"4.3 Invoicing and payment terms. {commercial.get('payment_terms')}",
            "",
            f"4.4 Permitted triggers. {commercial.get('payment_trigger_rule')}",
            "",
            final_payment,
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
    if owner_decisions_5_16(commercial):
        third_party = B14_THIRD_PARTY_COST_STATEMENT
        third_party_tail = (
            " Third-party costs are recovered once, without double recovery, and count toward "
            "the USD 480,000 maximum aggregate earned amount."
        )
        pro_rata_basis = "its story points accepted by the Customer in writing"
        pro_rata_note = (
            " Deemed acceptance for sequencing under Clause 5.1A is not written acceptance and "
            "does not count."
        )
        if owner_decisions_5_17(commercial):
            cap_sentence = (
                f"The maximum aggregate earned amount is "
                f"{_amount(termination.get('maximum_aggregate_earned_usd'))}. The invoice cap "
                "applies to aggregate Net Invoiced after valid Credit Notes: "
                f"{B20_NET_INVOICED_FORMULA}; Maximum Net Invoiced = "
                f"{_amount(B20_MAXIMUM_NET_INVOICED_USD)}; {B20_ADDITIONAL_INVOICE_FORMULA}. "
                "An additional invoice cannot cause the Net Invoiced cap to be breached. "
                + B20_CREDIT_NOTE_RULE
            )
            reconciliation_terms = (
                "If earned exceeds Net Invoiced, the Supplier issues an additional invoice for "
                "the difference (Additional Invoice = max(0, Earned Amount − Net Invoiced)). If "
                "they are equal, no invoice is issued. If Net Invoiced exceeds earned, the "
                "Supplier issues a Credit Note for the difference; the Credit Note reduces unpaid "
                "debt. No credit or overpayment is carried forward to any future project. "
                "The reconciliation deadline is 17:00 Europe/Berlin on the last Business Day."
            )
        else:
            cap_sentence = (
                "The maximum aggregate earned amount is "
                f"{_amount(termination.get('maximum_aggregate_earned_usd'))}. "
                f"The total of all invoices may not exceed "
                f"{_amount(termination.get('maximum_aggregate_earned_usd'))}."
            )
            reconciliation_terms = (
                "If earned exceeds invoiced less credits, the Supplier issues an additional "
                "invoice for the difference. If they are equal, no invoice is issued. If invoiced "
                "less credits exceeds earned, the Supplier issues a Credit Note for the "
                "difference; the Credit Note reduces unpaid debt. No credit or overpayment is "
                "carried forward to any future project."
            )
    else:
        cap_sentence = (
            "The maximum aggregate earned amount is "
            f"{_amount(termination.get('maximum_aggregate_earned_usd'))}. "
            f"The total of all invoices may not exceed "
            f"{_amount(termination.get('maximum_aggregate_earned_usd'))}."
        )
        reconciliation_terms = (
            "If earned exceeds invoiced less credits, the Supplier issues an additional invoice "
            "for the difference. If they are equal, no invoice is issued. If invoiced less "
            "credits exceeds earned, the Supplier issues a Credit Note for the difference; the "
            "Credit Note reduces unpaid debt. No credit or overpayment is carried forward to any "
            "future project."
        )
        third_party = "documented non-refundable third-party costs at actual cost"
        third_party_tail = "."
        pro_rata_basis = "its accepted story points"
        pro_rata_note = ""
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
            f"before termination; and (e) {third_party}{third_party_tail} {cap_sentence}",
            f"15.4 Pro-rata calculation. The pro-rata share equals the in-flight milestone fee "
            f"multiplied by {pro_rata_basis}, divided by that milestone's total story "
            f"points: {pro_rata}.{pro_rata_note}",
            f"15.5 Final reconciliation. {final_statement} {late_sentence} The final "
            "reconciliation statement tracks earned, invoiced, credited, paid and refunded "
            f"amounts separately. {reconciliation_terms}",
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


def _blueprint_id_version_pattern() -> re.Pattern[str]:
    return re.compile(
        r"(SOWB-BLUEPRINT-001)\s+(version|v)\s*(\d+(?:\.\d+)+)", re.IGNORECASE
    )


def _replace_blueprint_versions_in_value(value: Any, version: str) -> Any:
    """Replace every explicit Blueprint version in a nested value with one source."""
    if isinstance(value, str):
        return _blueprint_id_version_pattern().sub(
            lambda match: f"{match.group(1)} {match.group(2).lower()} {version}", value
        )
    if isinstance(value, dict):
        return {
            key: _replace_blueprint_versions_in_value(item, version)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_replace_blueprint_versions_in_value(item, version) for item in value]
    return value


def _clause_3_schedule_paragraph() -> str:
    return (
        "Delivery weeks are sequential work weeks numbered 1 to 16, not elapsed calendar dates. "
        "M1 starts at the project kick-off. Weeks 1–3 are M1 (3 weeks), weeks 4–7 are M2 "
        "(4 weeks), weeks 8–12 are M3 (5 weeks) and weeks 13–16 are M4 (4 weeks), totalling 16 "
        "sequential work weeks. Each next dependent milestone starts only after both completion "
        "of the preceding milestone's work and acceptance of that preceding milestone, including "
        "permitted deemed acceptance. Acceptance, correction and re-review periods under Clause "
        "5 are automatically included in the calendar-schedule calculation and extend the "
        "calendar project duration only beyond the corresponding work period; they do not change "
        "the fixed work-week durations. Parallel activities must not be double-counted. The "
        "fixed milestone durations and dependencies stay unchanged. Any other schedule change "
        "requires a written change request and an explicit written variation under Clause 7; "
        "this counting rule is part of the fixed schedule and is not a variation of the "
        "Blueprint."
    )


def _sync_clause_3_516(body: str, commercial: dict[str, Any]) -> str:
    text = str(body or "")
    text = text.replace(
        "3.3 Acceptance-window measurements. Each milestone is accepted only against the "
        "acceptance criteria and Definition of Done of its own stories.",
        "3.3 Acceptance-window measurements. Each milestone is accepted against the acceptance "
        "criteria and Definition of Done applicable to it under Clause 5; for M1, M2 or M3 "
        "these are the acceptance criteria and applicable Definition of Done items of that "
        "milestone's own stories, and for M4 and Final Acceptance the engagement-wide "
        "Definition of Done items also apply.",
    )
    text = text.replace(
        "The total is 73 story points over 16 weeks.",
        "The total is 73 story points over 16 sequential work weeks.",
    )
    start = text.find("Weeks are delivery weeks counted from synthetic project kick-off.")
    end_marker = (
        "The fixed milestone durations and dependencies stay unchanged. This counting rule is "
        "part of the fixed schedule and is not a variation of the Blueprint."
    )
    end = text.find(end_marker)
    if start != -1 and end != -1:
        return text[:start] + _clause_3_schedule_paragraph() + text[end + len(end_marker) :]
    if "Delivery weeks are sequential work weeks" not in text:
        return text.rstrip() + "\n\n" + _clause_3_schedule_paragraph()
    return text


def _sync_clause_5_516(body: str, commercial: dict[str, Any]) -> str:
    text = str(body or "")
    text = text.replace(
        "Within ten business days after receipt of a complete pack",
        "Within ten (10) Business Days after receipt of a complete pack",
    )
    text = text.replace(
        "within the ten-business-day review period",
        "within the ten (10) Business-Day review period",
    )
    text = text.replace(
        "resubmit within ten business days",
        "resubmit within ten (10) Business Days",
    )
    text = text.replace(
        "a new ten-business-day review period",
        "a new ten (10) Business-Day review period",
    )
    parts = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    simulation = next(
        (index for index, part in enumerate(parts) if "controlled synthetic simulation" in part),
        None,
    )
    story_paragraphs = [
        "5.1A Individual story acceptance for SOWB-13 prerequisites. Before the SOWB-13 "
        "acceptance pack, SOWB-10, SOWB-11 and SOWB-12 are individually accepted as follows: "
        "(a) the Supplier delivers the story results, the Given/When/Then acceptance criteria, "
        "the test evidence and confirmation of the applicable Definition of Done elements; "
        "(b) the Customer has five (5) Business Days after delivery of that complete story "
        "evidence to confirm acceptance in writing or to send a written reasoned rejection "
        "listing the failed acceptance criteria; (c) after a reasoned rejection, the Supplier may "
        "fix the identified failures within ten (10) Business Days and resubmit; the "
        "resubmission receives a new five (5) Business-Day review period; (d) if the Customer "
        "does not respond within the review period, the Supplier escalates the story to an "
        "authorised Customer representative, who has two (2) additional Business Days to "
        "respond; and (e) if the Customer does not send a reasoned rejection by the end of the "
        "escalation period, the story is deemed accepted solely for the purpose of satisfying "
        "the SOWB-13 prerequisite and forming the M4 acceptance pack.",
        "5.1B Limits of individual story acceptance. Individual story acceptance, including "
        "deemed acceptance, is not M4 acceptance, Final Acceptance or authorisation of P5 or P6. "
        "Automatic acceptance for sequencing does not create financial confirmation of story "
        "points; the pro-rata calculation on early termination counts only story points "
        "accepted by the Customer in writing. SOWB-13 is accepted together with M4 and needs no "
        "separate preliminary acceptance to form the M4 acceptance pack. For SOWB-1 to SOWB-9, "
        "the SOWB-13 prerequisite is confirmed by acceptance of the relevant prior milestones. "
        "Every decision, rejection, deadline and escalation under Clause 5.1A is recorded in the "
        "audit trail with the story ID and a timestamp.",
    ]
    if not any(part.startswith("5.1A Individual story acceptance") for part in parts):
        if simulation is not None:
            parts[simulation + 1 : simulation + 1] = story_paragraphs
        else:
            parts.extend(story_paragraphs)
    final_paragraph = (
        "5.5 Final Acceptance. Final Acceptance occurs only after both: (a) M4 acceptance, "
        "including deemed acceptance; and (b) delivery of the complete Final Acceptance Pack. It "
        "occurs when the Customer issues the final acceptance certificate, or on final deemed "
        "acceptance under Clause 5.5A. "
        + B17_FINAL_ACCEPTANCE_REVIEW_STATEMENT
        + " A Final Acceptance Pack delivered before M4 acceptance remains valid if current and "
        "complete; the review period starts after M4 acceptance."
    )
    final_deemed_paragraph = (
        "5.5A Final deemed acceptance. If the Customer neither issues a written acceptance "
        "certificate nor a written reasoned rejection within the ten-Business-Day Final "
        "Acceptance review period, Final Acceptance is deemed to occur on expiry of that "
        "period. The correction and re-review rules in Clause 5.4 apply to a reasoned "
        "rejection of the Final Acceptance Pack. Final Acceptance is the sole trigger for the "
        "30-calendar-day Hypercare period, the 90-calendar-day Warranty and the release of P6."
    )
    replaced = False
    updated: list[str] = []
    for part in parts:
        if part.startswith("5.5 Final Acceptance."):
            updated.append(final_paragraph)
            updated.append(final_deemed_paragraph)
            replaced = True
        else:
            updated.append(part)
    if not replaced:
        updated.extend([final_paragraph, final_deemed_paragraph])
    return "\n\n".join(updated)


def _sync_clause_7_516(body: str, commercial: dict[str, Any]) -> str:
    return (
        "Changes require a written change request and an explicit written variation and may not "
        "alter the fixed Blueprint, total value, payment schedule, acceptance procedure, "
        "individual story acceptance, delivery schedule, final acceptance review, third-party "
        "cost treatment, hypercare, warranty, liability caps, retention, Severity 1 "
        "classification, order of precedence, or pro-rata rule without explicit agreement. "
        "Synthetic owner decisions B7 to B9 are recorded as a synthetic written variation under "
        "Clause 7 in SYN-COMMERCIAL-VARIATION-01; Phase 5.15A owner decisions B10 to B12 are "
        "recorded in the Phase 5.15A owner-decision record, and Phase 5.16A owner decisions B13 "
        "to B18 are recorded in the Phase 5.16A owner-decision record and applied in this "
        "Revision. Those records are test fixtures and contain no real signature, approval or "
        "legal opinion."
    )


def _sync_clause_10_516(body: str, commercial: dict[str, Any]) -> str:
    text = str(body or "")
    simulation = (
        "Final deletion is mandatory. 10.3A Retention-period simulation. Before M4 acceptance, "
        "an isolated time simulation in an isolated test context may verify retention-period "
        "expiry, mandatory deletion, temporary archiving and deletion-event logging in the audit "
        "trail. The simulation must not change actual retention periods, delete working data or "
        "create Final Acceptance."
    )
    old = (
        "Each deletion, including deletion of archived data, is logged in the audit trail. "
        "10.4 Processing record review."
    )
    if old in text:
        return text.replace(
            old,
            "Each deletion, including deletion of archived data, is logged in the audit trail. "
            + simulation
            + " 10.4 Processing record review.",
            1,
        )
    if "10.3A Retention-period simulation" not in text:
        return text.rstrip() + " " + simulation
    return text


def _summary_termination_bullet_516(commercial: dict[str, Any]) -> str:
    return (
        "- Termination: pro-rata termination for convenience, with P1 earned only after "
        "kick-off and initial Blueprint recording (no separate offline demonstration); the "
        "Supplier delivers the final reconciliation within ten (10) Business Days following the "
        "effective date of termination for convenience, and any overpayment is refunded within "
        "thirty (30) calendar days following the earlier of delivery of the reconciliation "
        "statement or expiry of that ten-Business-Day period; Documented non-refundable "
        "third-party costs at actual cost. They are recovered once, without double recovery, "
        "and count within the USD 480,000 maximum aggregate earned amount."
    )


def _sync_executive_summary_516(
    summary: str, commercial: dict[str, Any], blueprint_fixture: dict[str, Any] | None
) -> str:
    text = str(summary or "")
    if blueprint_fixture:
        text = _replace_blueprint_versions_in_value(
            text, str(blueprint_fixture.get("version") or "")
        )
    bullet = _summary_termination_bullet_516(commercial)
    text = re.sub(r"(?m)^- Termination:.*$", lambda _match: bullet, text)
    text = text.replace("over 16 weeks", "over 16 sequential work weeks")
    text = text.replace(
        "a milestone acceptance pack with a ten-business-day review",
        "a milestone acceptance pack with a ten (10) Business-Day review",
    )
    review_sentence = (
        "\n\nAcceptance safeguards: SOWB-10, SOWB-11 and SOWB-12 are individually accepted "
        "before the SOWB-13 pack with a five-Business-Day review, ten-Business-Day correction, "
        "five-Business-Day re-review and two-Business-Day escalation. The ten-Business-Day Final "
        "Acceptance review period starts on the later of M4 acceptance and delivery of the "
        "complete Final Acceptance Pack."
    )
    if "Acceptance safeguards:" not in text:
        text = text.rstrip() + review_sentence
    return text


def _calendar_basis_text_516() -> str:
    return (
        "Delivery weeks 1–3, 4–7, 8–12 and 13–16 are sequential work weeks, not elapsed "
        "calendar dates. M1 starts at the synthetic project kick-off. Each next dependent "
        "milestone starts only after completion of the preceding milestone's work and acceptance "
        "of that preceding milestone, including permitted deemed acceptance. Acceptance, "
        "correction and re-review periods are automatically included in the calendar-schedule "
        "calculation and extend the calendar project duration only beyond the corresponding work "
        "period; they do not change the fixed work-week durations. Parallel activities must not "
        "be double-counted. Other schedule changes require a written variation under Clause 7. "
        "The total delivery effort is 16 weeks. P1 is earned only upon completion of both the "
        "project kick-off and the recording of the initial agreed Blueprint version "
        "SOWB-BLUEPRINT-001; no separate offline demonstration is required. The 30-calendar-day "
        "hypercare period and the 90-calendar-day warranty both start on Final Acceptance, which "
        "falls after the completion of M4 and the Final Acceptance review; they are "
        "post-acceptance periods and do not form part of any delivery milestone."
    )


def _sync_assumptions_516(assumptions: list[str], version: str) -> list[str]:
    kept: list[str] = []
    for item in assumptions:
        lowered = str(item).lower()
        if "delivery weeks 1–3" in lowered or "delivery weeks 1-3" in lowered:
            continue
        if "project calendar starts on the date" in lowered and "p1 is earned only" in lowered:
            continue
        if "synthetic owner commercial decisions b7 to b9" in lowered:
            continue
        if "controlled synthetic simulation" in lowered and "sowb-13" in lowered:
            continue
        if "any delay in a customer dependency" in lowered:
            kept.append(
                "Customer dependencies that are not contractual acceptance, correction or "
                "re-review periods are raised as change requests under Clause 7."
            )
            continue
        if (
            "customer dependency:" in lowered
            and "reviews each complete acceptance pack" in lowered
        ):
            kept.append(
                "Customer dependency: the Customer reviews each complete acceptance pack within "
                "ten (10) Business Days; this contractual review period is automatically "
                "included in the calendar schedule under Clause 3.1."
            )
            continue
        if str(item) not in kept:
            kept.append(str(item))
    calendar = (
        "Delivery weeks 1–3, 4–7, 8–12 and 13–16 are sequential work weeks; M1 starts at the "
        "project kick-off; each next dependent milestone starts only after completion of the "
        "preceding milestone's work and acceptance of that preceding milestone, including "
        "permitted deemed acceptance. Acceptance, correction and re-review periods are "
        "automatically included in the calendar-schedule calculation and extend the calendar "
        "project duration only beyond the corresponding work period; parallel activities are "
        "not double-counted. Other schedule changes require a written variation under Clause 7."
    )
    owner = (
        "Synthetic owner commercial decisions B7 to B9 are recorded as a synthetic written "
        "variation under Clause 7 in SYN-COMMERCIAL-VARIATION-01; Phase 5.15A owner decisions "
        "B10 to B12 and Phase 5.16A owner decisions B13 to B18 are recorded in their "
        "owner-decision records and applied in this Revision. They contain no real signature, "
        "approval or legal opinion."
    )
    additions = [
        owner,
        (
            "All current Blueprint references use SOWB-BLUEPRINT-001 version "
            f"{version} from one Blueprint version source; prior Blueprint versions remain "
            "archived and are not overwritten."
        ),
        (
            "SOWB-10, SOWB-11 and SOWB-12 are individually accepted before the SOWB-13 "
            "acceptance pack through the B13 five-Business-Day review, ten-Business-Day "
            "correction, five-Business-Day re-review and two-Business-Day escalation; deemed "
            "acceptance is limited to the SOWB-13 prerequisite and forming the M4 pack and does "
            "not create financial confirmation of story points."
        ),
        (
            "The ten-Business-Day Final Acceptance review period starts on the later of M4 "
            "acceptance, including deemed acceptance, and delivery of the complete Final "
            "Acceptance Pack; a pack delivered earlier remains valid if current and complete."
        ),
        (
            "Before M4 acceptance, an isolated time simulation in an isolated test context may "
            "verify retention-period expiry, mandatory deletion, temporary archiving and "
            "deletion-event logging; it must not change actual retention periods, delete working "
            "data or create Final Acceptance."
        ),
        (
            "The SOWB-13 hypercare and warranty visibility criterion is demonstrated before M4 "
            "acceptance by a controlled synthetic simulation in an isolated test context; the "
            "simulation does not start actual Hypercare or Warranty, create Final Acceptance, "
            "trigger P5 or P6, alter production records or call external integrations. Final "
            "Acceptance remains the sole start point."
        ),
    ]
    updated = [calendar, *kept, *additions]
    deduped: list[str] = []
    for item in updated:
        if item not in deduped:
            deduped.append(item)
    return deduped


def _sync_acceptance_process_516(text: str, commercial: dict[str, Any]) -> str:
    text = str(text or "")
    text = text.replace(
        "Within ten business days", "Within ten (10) Business Days"
    )
    text = text.replace(
        "resubmit within ten business days", "resubmit within ten (10) Business Days"
    )
    text = text.replace(
        "new ten-business-day review", "new ten (10) Business-Day review"
    )
    if "SOWB-10, SOWB-11 and SOWB-12 are individually accepted" not in text:
        text = (
            text.rstrip()
            + " Before the SOWB-13 acceptance pack, SOWB-10, SOWB-11 and SOWB-12 are "
            "individually accepted: the Supplier delivers the story results, Given/When/Then "
            "acceptance criteria, test evidence and confirmation of the applicable Definition of "
            "Done elements; the Customer has five (5) Business Days to confirm in writing or "
            "send a written reasoned rejection listing the failed criteria; after a reasoned "
            "rejection the Supplier may fix within ten (10) Business Days and resubmit, with a "
            "new five (5) Business-Day review; if there is no response, the story is escalated "
            "to an authorised Customer representative for two (2) additional Business Days; and "
            "if no reasoned rejection is sent by the end of that period, the story is deemed "
            "accepted solely for the SOWB-13 prerequisite and forming the M4 acceptance pack. "
            "Individual story acceptance is not M4 acceptance, Final Acceptance or authorisation "
            "of P5 or P6; automatic acceptance for sequencing does not create financial "
            "confirmation of story points, and the pro-rata calculation on early termination "
            "counts only story points accepted by the Customer in writing. SOWB-13 is accepted "
            "together with M4 and needs no separate preliminary acceptance to form the pack; for "
            "SOWB-1 to SOWB-9 the SOWB-13 prerequisite is confirmed by acceptance of the "
            "relevant prior milestones. All decisions, rejections, deadlines and escalations are "
            "recorded in the audit trail with the story ID and a timestamp."
        )
    if B17_FINAL_ACCEPTANCE_REVIEW_STATEMENT not in text:
        text = (
            text.rstrip()
            + " "
            + B17_FINAL_ACCEPTANCE_REVIEW_STATEMENT
            + " A Final Acceptance Pack delivered before M4 acceptance remains valid if current "
            "and complete; the review period starts after M4 acceptance. Without a reasoned "
            "rejection or written acceptance in the period, Final deemed acceptance occurs."
        )
    if "isolated time simulation" not in text:
        text = (
            text.rstrip()
            + " Before M4 acceptance, an isolated time simulation may verify retention-period "
            "expiry, mandatory deletion, temporary archiving and deletion-event logging without "
            "changing actual retention periods, deleting working data or creating Final "
            "Acceptance."
        )
    return text


def _sync_termination_field_516(text: str) -> str:
    return (
        "Terminate for material breach after a 30-day cure, or for convenience on 30 days' "
        "notice. Earned amounts include P1 of USD 48,000 only after kick-off and initial "
        "Blueprint recording (no separate offline demonstration), fully accepted milestones, the "
        "pro-rata share of the in-flight milestone counting only story points accepted by the "
        "Customer in writing, P6 only on Final Acceptance and acceptance-pack transfer, and "
        "Documented non-refundable third-party costs at actual cost. Those costs are recovered "
        "once, without double recovery, within the USD 480,000 maximum aggregate earned amount. "
        "The Supplier prepares and delivers the final reconciliation statement "
        "within ten (10) Business Days following the effective date of termination for "
        "convenience; it tracks earned, invoiced, credited, paid and refunded separately; "
        "positive balances are invoiced, negative balances produce a Credit Note, and any "
        "actual overpayment is refunded within thirty (30) calendar days following the earlier "
        "of delivery of the final reconciliation statement or expiry of that ten-Business-Day "
        "period; no carry-forward and no extension for late reconciliation."
    )


def _sync_change_control_516(text: str) -> str:
    return _sync_clause_7_516(text, {})


def _sync_data_protection_516(text: str) -> str:
    return (
        "Synthetic records only; DPO consultation and DPIA before synthetic go-live; synthetic "
        "test data is deleted 90 calendar days after Final Acceptance or 30 calendar days after "
        "early termination, whichever applicable period occurs earlier; final deletion is "
        "mandatory; transitional archiving does not replace deletion and deletions are logged. "
        "Before M4 acceptance, an isolated time simulation in an isolated test context may "
        "verify retention-period expiry, mandatory deletion, temporary archiving and "
        "deletion-event logging without changing actual retention periods, deleting working "
        "data or creating Final Acceptance. DPO input is the synthetic fixture CONF-B-DPO, not "
        "real legal advice."
    )


def _sync_compliance_notes_516(notes: list[str]) -> list[str]:
    updated = list(notes)
    note = (
        "SOWB-10, SOWB-11 and SOWB-12 are individually accepted before the SOWB-13 pack with a "
        "five-Business-Day review, ten-Business-Day correction, five-Business-Day re-review and "
        "two-Business-Day escalation; deemed acceptance is limited to sequencing and is not "
        "financial confirmation of story points. The ten-Business-Day Final Acceptance review "
        "period starts on the later of M4 acceptance and delivery of the complete Final "
        "Acceptance Pack. An isolated time simulation may verify retention-period expiry, "
        "mandatory deletion, temporary archiving and deletion-event logging without changing "
        "actual retention, deleting working data or creating Final Acceptance. Documented "
        "non-refundable third-party costs at actual cost. They are recovered once and count "
        "within the maximum aggregate earned amount."
    )
    if note not in updated:
        updated.append(note)
    return updated


def _final_acceptance_definition_516() -> str:
    return (
        "Final Acceptance occurs only after M4 acceptance, including deemed acceptance, and "
        "delivery of the complete Final Acceptance Pack, when the Customer issues the final "
        "acceptance certificate or final deemed acceptance occurs. "
        + B17_FINAL_ACCEPTANCE_REVIEW_STATEMENT
        + " A Final Acceptance Pack delivered before M4 acceptance remains valid if current "
        "and complete; the review period starts after M4 acceptance. Without a reasoned "
        "rejection or written acceptance in the period, Final deemed acceptance occurs on "
        "expiry of the review period. The existing correction and re-review rules remain. "
        "Final Acceptance starts hypercare and the warranty and releases the final payment. "
        "It is not conditional on warranty start or on payment. Final Acceptance remains the "
        "sole start point for Hypercare and Warranty; a controlled synthetic simulation under "
        "the acceptance procedure is not Final Acceptance."
    )


def _sync_clause_1_517(body: str) -> str:
    text = str(body or "")
    paragraph = (
        "1.5 Business Day. "
        + B21_BUSINESS_DAY_DEFINITION
        + " "
        + B21_BUSINESS_DAY_RULE
    )
    if B21_BUSINESS_DAY_DEFINITION not in text:
        text = text.rstrip() + "\n\n" + paragraph
    return text


def _sync_clause_5_517(body: str, commercial: dict[str, Any]) -> str:
    text = str(body or "")
    old_rejection = (
        "Any repeated rejection is limited to the non-conformities stated in the earlier "
        "rejection."
    )
    text = text.replace(old_rejection, B23_REPEATED_REJECTION_RULE, 1)
    if B23_REPEATED_REJECTION_RULE not in text:
        text = text.rstrip() + " " + B23_REPEATED_REJECTION_RULE
    text = text.replace(
        "The correction and re-review rules in Clause 5.4 apply to a reasoned rejection of the "
        "Final Acceptance Pack.",
        "The correction and re-review rules in Clause 5.4 apply to a reasoned rejection of the "
        "Final Acceptance Pack. The repeated-rejection grounds in Clause 5.4 (B23) apply to "
        "individual story acceptance under Clause 5.1A and to a reasoned rejection of the Final "
        "Acceptance Pack.",
        1,
    )
    if "B23" not in text:
        text = text.rstrip() + (
            " The repeated-rejection grounds in Clause 5.4 (B23) apply to individual story "
            "acceptance under Clause 5.1A and to a reasoned rejection of the Final Acceptance "
            "Pack."
        )
    b24_paragraph = (
        "(g) the acceptance-pack statement: "
        + B24_ACCEPTANCE_PACK_STATEMENT
        + " The statement is generated from the actual current-run state; if that state changes, "
        "the wording must reflect the state at generation time."
    )
    if B24_ACCEPTANCE_PACK_STATEMENT not in text:
        marker = "A pack missing any of these items is not complete, and no review period starts for it."
        if marker in text:
            text = text.replace(
                marker,
                b24_paragraph
                + "\n\n"
                + marker
                + " The M4 acceptance pack and the Final Acceptance Pack carry the same B24 "
                "statement.",
                1,
            )
        else:
            text = text.rstrip() + "\n\n" + b24_paragraph
    else:
        text = text.replace(
            "A pack missing any of these items is not complete, and no review period starts for it.",
            "A pack missing any of these items is not complete, and no review period starts for "
            "it. The M4 acceptance pack and the Final Acceptance Pack carry the same B24 "
            "statement.",
            1,
        )
    if B19_P6_FINAL_ACCEPTANCE_STATEMENT not in text:
        marker = (
            "Final Acceptance alone is the trigger for the start of hypercare, the start of the "
            "warranty and the release of P6."
        )
        if marker in text:
            text = text.replace(
                marker,
                marker + " " + B19_P6_FINAL_ACCEPTANCE_STATEMENT,
                1,
            )
        else:
            text = text.rstrip() + " " + B19_P6_FINAL_ACCEPTANCE_STATEMENT
    deadline = (
        "For the purposes of this Clause 5, each review, correction, re-review and escalation "
        "deadline is 17:00 Europe/Berlin on the last Business Day, and the event day is "
        "excluded from the Business-Day count."
    )
    if "17:00 Europe/Berlin" not in text:
        text = text.rstrip() + " " + deadline
    return text


def _sync_clause_6_517(body: str) -> str:
    text = str(body or "")
    marker = "restoration of every Severity 1 incident within 1 Business Day measured from the incident's registration."
    addition = (
        " The 4-hour Severity 1 response remains continuous. The one-Business-Day restoration "
        "deadline ends at the corresponding local time on the next Business Day (Europe/Berlin), "
        "excluding the registration day."
    )
    if "corresponding local time on the next Business Day" not in text:
        if marker in text:
            text = text.replace(marker, marker + addition, 1)
        else:
            text = text.rstrip() + addition
    return text


def _sync_clause_7_517(body: str) -> str:
    return (
        "Changes require a written change request and an explicit written variation and may not "
        "alter the fixed Blueprint, total value, payment schedule, acceptance procedure, "
        "individual story acceptance, delivery schedule, final acceptance review, third-party "
        "cost treatment, hypercare, warranty, liability caps, retention, Severity 1 "
        "classification, order of precedence, or pro-rata rule without explicit agreement. "
        "Synthetic owner decisions B7 to B9 are recorded as a synthetic written variation under "
        "Clause 7 in SYN-COMMERCIAL-VARIATION-01; Phase 5.15A owner decisions B10 to B12 are "
        "recorded in the Phase 5.15A owner-decision record and first applied in Revision 4; "
        "Phase 5.16A owner decisions B13 to B18 are recorded in the Phase 5.16A owner-decision "
        "record and first applied in Revision 6; Phase 5.17A owner decisions B19 to B25 are "
        "recorded in the Phase 5.17A owner-decision record and first applied in Revision 7. "
        + B22_OWNER_DECISION_HISTORY
        + " Each decision persists in every subsequent revision. Historical decisions and audit "
        "entries are not retroactively changed. Those records are test fixtures and contain no "
        "real signature, approval or legal opinion."
    )


def _sync_clause_10_517(body: str) -> str:
    text = str(body or "")
    old_102 = (
        "10.2 Data protection by design. Data protection by design and the GDPR principles are "
        "implemented through data minimisation, a maintained synthetic processing record and a "
        "test retention window."
    )
    new_102 = "10.2 Data protection by design. " + B25_GDPR_EVIDENCE_STATEMENT
    if old_102 in text:
        text = text.replace(old_102, new_102, 1)
    elif B25_GDPR_EVIDENCE_STATEMENT not in text:
        marker = "10.3 Retention and deletion."
        if marker in text:
            text = text.replace(marker, new_102 + " " + marker, 1)
        else:
            text = text.rstrip() + " " + new_102
    return text


def _sync_acceptance_process_517(text: str, commercial: dict[str, Any]) -> str:
    result = str(text or "")
    additions = (
        B19_P6_FINAL_ACCEPTANCE_STATEMENT,
        B23_REPEATED_REJECTION_RULE,
        B24_ACCEPTANCE_PACK_STATEMENT,
        (
            "Each review, correction, re-review and escalation deadline is 17:00 Europe/Berlin on "
            "the last Business Day, and the event day is excluded from the Business-Day count."
        ),
    )
    for addition in additions:
        if addition not in result:
            result = result.rstrip() + " " + addition
    return result


def _sync_assumptions_517(assumptions: list[str]) -> list[str]:
    additions = [
        B21_BUSINESS_DAY_RULE,
        (
            "Phase 5.17A owner decisions B19 to B25 are recorded in the Phase 5.17A owner-decision "
            "record and first applied in Revision 7; the B22 revision fields are revision_index 6, "
            "revision_number 7 and revision_label 'Revision 7'."
        ),
        B22_OWNER_DECISION_HISTORY,
        (
            "P6 becomes eligible for invoicing immediately upon Final Acceptance, by express "
            "Final Acceptance Certificate before the review deadline or by deemed acceptance on "
            "expiry of the applicable review period; M4 acceptance and complete Final Acceptance "
            "Pack delivery are mandatory prerequisites."
        ),
        (
            "The USD 480,000 invoice cap applies to aggregate Net Invoiced after valid Credit "
            "Notes: " + B20_NET_INVOICED_FORMULA + "; Maximum Net Invoiced = USD 480,000; "
            + B20_ADDITIONAL_INVOICE_FORMULA + ". An additional invoice cannot cause the cap to "
            "be breached."
        ),
        B23_REPEATED_REJECTION_RULE,
        B24_ACCEPTANCE_PACK_STATEMENT,
        B25_GDPR_EVIDENCE_STATEMENT,
    ]
    updated = list(assumptions)
    for addition in additions:
        if addition not in updated:
            updated.append(addition)
    return updated


def _sync_compliance_notes_517(notes: list[str]) -> list[str]:
    updated = list(notes)
    note = (
        "Revision 7 owner decisions B19 to B25: P6 becomes eligible immediately on Final "
        "Acceptance; the USD 480,000 cap applies to aggregate Net Invoiced after valid Credit "
        "Notes; Business Day is defined with the Berlin holiday calendar and Europe/Berlin "
        "deadlines; revision traceability uses revision_index 6, revision_number 7 and "
        "revision_label 'Revision 7'; repeated rejection is limited to the B23 grounds; the "
        "acceptance pack carries the B24 statement; and Clause 10.2 states only selected "
        "demonstrable data-protection controls, not GDPR compliance or certification."
    )
    if note not in updated:
        updated.append(note)
    return updated


def _sync_executive_summary_517(summary: str) -> str:
    text = str(summary or "")
    paragraph = (
        "\n\nRevision 7 owner decisions: P6 becomes eligible for invoicing immediately upon Final "
        "Acceptance, whether by an express Final Acceptance Certificate before the review deadline "
        "or by deemed acceptance on expiry of the review period, with M4 acceptance and complete "
        "Final Acceptance Pack delivery mandatory; the USD 480,000 invoice cap applies to Net "
        "Invoiced after valid Credit Notes; repeated rejection is limited to the B23 grounds; the "
        "acceptance pack must carry the B24 TEST ONLY statement; and Clause 10.2 states only "
        "selected demonstrable data-protection controls, not GDPR compliance or certification. "
        "Business Day means any Monday to Friday excluding Berlin statutory public holidays, and "
        "contractual dates use Europe/Berlin."
    )
    if "Revision 7 owner decisions:" not in text:
        text = text.rstrip() + paragraph
    return text


def _sync_clause_2_518(text: str) -> str:
    result = str(text or "")
    replacements = [
        (
            "A TEST ONLY Jira and Notion dry-run payload plan with validation output and zero "
            "external writes (SOWB-9).",
            "A TEST ONLY Jira and Notion dry-run payload plan with validation output, using only "
            "local synthetic data and simulation of integrations, with zero external calls "
            "(including any read-only external call) and zero external writes (SOWB-9).",
        ),
        (
            "(f) any external API write or use of live credentials.",
            "(f) any external call (including any read-only external call), any external write, "
            "or any use of live credentials.",
        ),
        (
            "2.5 No live run without authorisation. The SOWB-9 adapter refuses any live run when "
            "the test-only guard is absent. No external Jira or Notion write occurs without both:\n"
            "(a) a separate owner authorisation; and\n"
            "(b) test-environment credentials,\n"
            "each introduced by a written variation under Clause 7.",
            "2.5 No external calls or writes. "
            + CF02_EXTERNAL_CALL_POLICY_STATEMENT
            + " The SOWB-9 adapter refuses any live run when the test-only guard is absent. Any "
            "real Jira/Notion provisioning is outside this SOW and is not authorised by it; it "
            "requires a separate written variation under Clause 7 and separate owner "
            "authorisation and test-environment credentials.",
        ),
    ]
    for old, new in replacements:
        if new in result:
            continue
        if old not in result:
            raise ValueError("Revision 8 Clause 2 sync did not find an expected fragment")
        result = result.replace(old, new, 1)
    return result


def _sync_clause_5_518(text: str) -> str:
    result = str(text or "")
    result = result.replace(
        "Any repeated rejection is limited to the stated non-conformities.", ""
    )
    if CF02_EXTERNAL_CALL_POLICY_STATEMENT not in result:
        marker = "The M4 acceptance pack and the Final Acceptance Pack carry the same B24 statement."
        if marker in result:
            result = result.replace(
                marker,
                marker + " " + CF02_EXTERNAL_CALL_POLICY_STATEMENT,
                1,
            )
        else:
            result = result.rstrip() + " " + CF02_EXTERNAL_CALL_POLICY_STATEMENT
    return result


def _sync_clause_7_518(text: str) -> str:
    result = str(text or "")
    if CF_OWNER_DECISION_HISTORY not in result:
        result = result.rstrip() + (
            " Phase 5.18 owner decisions CF-01 and CF-02 are recorded in the Phase 5.18 "
            "owner-decision record and first applied in Revision 8. " + CF_OWNER_DECISION_HISTORY
        )
    return result


def _sync_acceptance_process_518(text: str, commercial: dict[str, Any]) -> str:
    result = str(text or "")
    result = result.replace(
        "Any repeated rejection is limited to the stated non-conformities.", ""
    )
    commercial_text = str(commercial.get("acceptance_process") or "").strip()
    if commercial_text:
        result = commercial_text
    if B23_REPEATED_REJECTION_RULE not in result:
        result = result.rstrip() + " " + B23_REPEATED_REJECTION_RULE
    if CF02_EXTERNAL_CALL_POLICY_STATEMENT not in result:
        result = result.rstrip() + " " + CF02_EXTERNAL_CALL_POLICY_STATEMENT
    return result


def _sync_assumptions_518(assumptions: list[str]) -> list[str]:
    updated = []
    old_permissive = (
        "No external Jira or Notion write occurs without a separate owner authorisation and "
        "test-environment credentials."
    )
    replacement = (
        "No external call (including any read-only external call), no external write and no "
        "live credential are authorised for this SOW; any later live use is outside this SOW "
        "and requires separate owner authorisation and test-environment credentials. "
        + CF02_EXTERNAL_CALL_POLICY_STATEMENT
    )
    for item in assumptions:
        if str(item) == old_permissive:
            updated.append(replacement)
        else:
            updated.append(item)
    additions = [
        (
            "Phase 5.18 owner decisions CF-01 and CF-02 are recorded in the Phase 5.18 "
            "owner-decision record and first applied in Revision 8; the B22 revision fields are "
            "revision_index 7, revision_number 8 and revision_label 'Revision 8'."
        ),
        CF_OWNER_DECISION_HISTORY,
        CF02_EXTERNAL_CALL_POLICY_STATEMENT,
    ]
    for addition in additions:
        if addition not in updated:
            updated.append(addition)
    return updated


def _sync_compliance_notes_518(notes: list[str]) -> list[str]:
    updated = list(notes)
    note = (
        "Revision 8 owner decisions CF-01 and CF-02: CF-01 removes every residual limitation "
        "on repeated rejection and confirms the B23 four-ground rule across the document, "
        "Schedules and evidence; " + B23_REPEATED_REJECTION_RULE + " CF-02 prohibits every "
        "external call, including any read-only external call, and every external write for "
        "SOWB-9 and all validation, acceptance-pack and dry-run activities: "
        + CF02_EXTERNAL_CALL_POLICY_STATEMENT
    )
    if note not in updated:
        updated.append(note)
    return updated


def _sync_executive_summary_518(summary: str) -> str:
    text = str(summary or "")
    text = text.replace(
        "It uses no real personal data and makes no external writes.",
        "It uses no real personal data and makes no external call (including any read-only "
        "external call) or external write.",
    )
    paragraph = (
        "\n\nRevision 8 owner decisions: CF-01 removes every residual limitation on repeated "
        "rejection and confirms that all document representations carry the B23 four-ground "
        "rule: " + B23_REPEATED_REJECTION_RULE + " CF-02 requires SOWB-9 and every related "
        "surface to prohibit every external call, including any read-only external call, and "
        "every external write; " + CF02_EXTERNAL_CALL_POLICY_STATEMENT
    )
    if "Revision 8 owner decisions:" not in text:
        text = text.rstrip() + paragraph
    return text


def _sync_termination_field_517() -> str:
    return (
        "Terminate for material breach after a 30-day cure, or for convenience on 30 days' "
        "notice. Earned amounts include P1 of USD 48,000 only after kick-off and initial "
        "Blueprint recording (no separate offline demonstration), fully accepted milestones, the "
        "pro-rata share of the in-flight milestone counting only story points accepted by the "
        "Customer in writing, P6 only on Final Acceptance and acceptance-pack transfer, and "
        "Documented non-refundable third-party costs at actual cost. Those costs are recovered "
        "once, without double recovery, within the USD 480,000 maximum aggregate earned amount. "
        "The Supplier prepares and delivers the final reconciliation statement within ten (10) "
        "Business Days following the effective date of termination for convenience; it tracks "
        "earned, invoiced, credited, paid and refunded separately; positive balances are "
        "invoiced, negative balances produce a Credit Note, and any actual overpayment is "
        "refunded within thirty (30) calendar days following the earlier of delivery of the final "
        "reconciliation statement or expiry of that ten-Business-Day period; no carry-forward and "
        "no extension for late reconciliation. " + B20_NET_INVOICED_FORMULA + "; Maximum Net "
        "Invoiced = USD 480,000; " + B20_ADDITIONAL_INVOICE_FORMULA + ". " + B20_CREDIT_NOTE_RULE
        + " The final reconciliation deadline is 17:00 Europe/Berlin on the last Business Day."
    )


def _sync_data_protection_517() -> str:
    return (
        "Synthetic records only; DPO consultation and DPIA before synthetic go-live; synthetic "
        "test data is deleted 90 calendar days after Final Acceptance or 30 calendar days after "
        "early termination, whichever applicable period occurs earlier; final deletion is "
        "mandatory; transitional archiving does not replace deletion and deletions are logged. "
        "Before M4 acceptance, an isolated time simulation in an isolated test context may "
        "verify retention-period expiry, mandatory deletion, temporary archiving and "
        "deletion-event logging without changing actual retention periods, deleting working "
        "data or creating Final Acceptance. DPO input is the synthetic fixture CONF-B-DPO, not "
        "real legal advice. " + B25_GDPR_EVIDENCE_STATEMENT
    )


def _sync_schedule_basis_517(text: str) -> str:
    result = str(text or "")
    addition = (
        "All contractual dates and deadlines are calculated using the Europe/Berlin time zone with "
        "the Berlin statutory public-holiday calendar; the event day is excluded from a "
        "Business-Day period and counting starts on the next Business Day. " + B21_BUSINESS_DAY_DEFINITION
    )
    if "Europe/Berlin time zone with the Berlin" not in result:
        result = result.rstrip() + " " + addition
    return result


def _synchronise_5_20a1_document(
    document: dict[str, Any],
    commercial: dict[str, Any],
    blueprint_fixture: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Idempotent current-revision sync for the corrected 5.20A1 commercial record.

    Revision 9 / index 8 stays user-facing.  The historical 5.15-5.18 branches
    are intentionally not run: they carry Revision 7/8 constants and would
    downgrade the document.  Unsupported document revisions are rejected before
    any field is changed.
    """
    from . import scenario_b_revision9 as r9

    if document.get("revision_number") != r9.REVISION_NUMBER or document.get(
        "revision_index"
    ) != r9.REVISION_INDEX:
        raise ValueError(
            "The 5.20A1 commercial sync supports only Revision 9 (index 8); "
            f"got revision_number={document.get('revision_number')!r}, "
            f"revision_index={document.get('revision_index')!r}"
        )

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
    candidate["compliance_notes"] = notes
    record("compliance_notes", before, notes)

    for clause in candidate.get("clauses") or []:
        number = str(clause.get("number"))
        before = clause.get("body", "")
        if number == "4":
            clause["body"] = r9.CLAUSE_4_BODY
        elif number == "5":
            clause["body"] = normalise_clause_5(str(before or ""))
        elif number == "7":
            clause["body"] = str(candidate.get("change_control") or "")
        elif number == "15":
            clause["body"] = r9.CLAUSE_15_BODY
        elif number == "9":
            clause["body"] = clause_9_body(commercial)
        elif number == "14":
            clause["body"] = _synchronise_clause_14(str(before or ""))
        record(f"clause_{number}", before, clause.get("body", ""))

    change_control = str(candidate.get("change_control") or "")
    if r9.REV9_CLAUSE_7_APPENDIX not in change_control:
        change_control = change_control.rstrip() + r9.REV9_CLAUSE_7_APPENDIX
    before = candidate.get("change_control")
    candidate["change_control"] = change_control
    record("change_control", before, change_control)
    for clause in candidate.get("clauses") or []:
        if str(clause.get("number")) == "7":
            clause["body"] = change_control

    termination = str(candidate.get("termination") or "")
    old_intro = (
        "Terminate for material breach after a 30-day cure, or for convenience on 30 days' "
        "notice. "
    )
    if old_intro in termination and r9.OD3_TEXT not in termination:
        termination = r9.REV9_TERMINATION_INTRO + termination[len(old_intro) :]
    if r9.REV9_TERMINATION_ADDITION not in termination:
        termination = termination.rstrip() + r9.REV9_TERMINATION_ADDITION
    before = candidate.get("termination")
    candidate["termination"] = termination
    record("termination", before, termination)

    before = copy.deepcopy(candidate.get("schedules") or [])
    schedules = copy.deepcopy(before)
    for index, schedule in enumerate(schedules):
        if isinstance(schedule, dict) and str(schedule.get("schedule")) == "2":
            schedules[index] = _schedule_2(commercial)
    candidate["schedules"] = schedules
    record("schedule_2", before, schedules)

    for field, value in (
        ("revision", r9.DOCUMENT_REVISION_FIELD),
        ("revision_index", r9.REVISION_INDEX),
        ("revision_number", r9.REVISION_NUMBER),
        ("revision_label", r9.REVISION_LABEL),
        ("acceptance_pack_statement", B24_ACCEPTANCE_PACK_STATEMENT),
    ):
        before = candidate.get(field)
        candidate[field] = value
        record(field, before, value)

    report["commercial_record_version"] = commercial.get("commercial_record_version")
    report["approved_ip_liability_statement"] = APPROVED_IP_LIABILITY_STATEMENT
    report["derived_fields"] = [
        "intellectual_property",
        "executive_summary",
        "compliance_notes",
        "clause_4",
        "clause_5",
        "clause_7",
        "clause_9",
        "clause_14_5",
        "clause_15",
        "change_control",
        "termination",
        "schedule_2",
        "revision",
        "revision_index",
        "revision_number",
        "revision_label",
        "acceptance_pack_statement",
    ]
    return {"document": candidate, "report": report}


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
    if owner_decisions_5_20a1(commercial):
        return _synchronise_5_20a1_document(document, commercial, blueprint_fixture)
    if int(document.get("revision_number") or 0) >= 9:
        raise ValueError(
            "Legacy commercial sync applies only to historical revisions <= 8; "
            "use the 5.20A1 current branch for Revision 9"
        )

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

    if owner_decisions_5_16(commercial):
        for clause in candidate.get("clauses") or []:
            number = str(clause.get("number"))
            before = clause.get("body", "")
            if number == "3":
                clause["body"] = _sync_clause_3_516(str(before or ""), commercial)
            elif number == "5":
                clause["body"] = _sync_clause_5_516(str(before or ""), commercial)
            elif number == "7":
                clause["body"] = _sync_clause_7_516(str(before or ""), commercial)
            elif number == "10":
                clause["body"] = _sync_clause_10_516(str(before or ""), commercial)
            record(f"clause_{number}_516", before, clause.get("body", ""))

        for field, renderer in (
            (
                "schedule_basis",
                lambda _old: _calendar_basis_text_516(),
            ),
            (
                "assumptions_and_dependencies",
                lambda old: _sync_assumptions_516(
                    list(old or []),
                    str((blueprint_fixture or {}).get("version") or ""),
                ),
            ),
            (
                "acceptance_process",
                lambda old: _sync_acceptance_process_516(str(old or ""), commercial),
            ),
            (
                "termination",
                lambda old: _sync_termination_field_516(str(old or "")),
            ),
            (
                "change_control",
                lambda old: _sync_change_control_516(str(old or "")),
            ),
            (
                "data_protection",
                lambda old: _sync_data_protection_516(str(old or "")),
            ),
        ):
            before = copy.deepcopy(candidate.get(field))
            candidate[field] = renderer(before)
            record(field, before, candidate[field])

        before = copy.deepcopy(candidate.get("compliance_notes") or [])
        candidate["compliance_notes"] = _sync_compliance_notes_516(list(before))
        record("compliance_notes_516", before, candidate["compliance_notes"])

        before = candidate.get("executive_summary", "")
        candidate["executive_summary"] = _sync_executive_summary_516(
            str(before or ""), commercial, blueprint_fixture
        )
        record("executive_summary_516", before, candidate["executive_summary"])

        if blueprint_fixture:
            version = str(blueprint_fixture.get("version") or "")
            candidate = _replace_blueprint_versions_in_value(candidate, version)

    if owner_decisions_5_17(commercial):
        for clause in candidate.get("clauses") or []:
            number = str(clause.get("number"))
            before = clause.get("body", "")
            if number == "1":
                clause["body"] = _sync_clause_1_517(str(before or ""))
            elif number == "4":
                clause["body"] = clause_4_body(commercial)
            elif number == "5":
                clause["body"] = _sync_clause_5_517(str(before or ""), commercial)
            elif number == "6":
                clause["body"] = _sync_clause_6_517(str(before or ""))
            elif number == "7":
                clause["body"] = _sync_clause_7_517(str(before or ""))
            elif number == "10":
                clause["body"] = _sync_clause_10_517(str(before or ""))
            elif number == "15":
                clause["body"] = clause_15_body(commercial)
            record(f"clause_{number}_517", before, clause.get("body", ""))

        for field, renderer in (
            (
                "acceptance_process",
                lambda old: _sync_acceptance_process_517(
                    str(old or ""), commercial
                ),
            ),
            (
                "assumptions_and_dependencies",
                lambda old: _sync_assumptions_517(list(old or [])),
            ),
            (
                "compliance_notes",
                lambda old: _sync_compliance_notes_517(list(old or [])),
            ),
            (
                "executive_summary",
                lambda old: _sync_executive_summary_517(str(old or "")),
            ),
            (
                "termination",
                lambda _old: _sync_termination_field_517(),
            ),
            (
                "change_control",
                lambda old: _sync_clause_7_517(str(old or "")),
            ),
            (
                "data_protection",
                lambda _old: _sync_data_protection_517(),
            ),
            (
                "schedule_basis",
                lambda old: _sync_schedule_basis_517(str(old or "")),
            ),
        ):
            before = copy.deepcopy(candidate.get(field))
            candidate[field] = renderer(before)
            record(field, before, candidate[field])

        for field, value in (
            ("revision_index", 6),
            ("revision_number", 7),
            ("revision_label", "Revision 7"),
            ("acceptance_pack_statement", B24_ACCEPTANCE_PACK_STATEMENT),
        ):
            before = candidate.get(field)
            candidate[field] = value
            record(field, before, value)

    if owner_decisions_5_18(commercial):
        for clause in candidate.get("clauses") or []:
            number = str(clause.get("number"))
            before = clause.get("body", "")
            if number == "2":
                clause["body"] = _sync_clause_2_518(str(before or ""))
            elif number == "5":
                clause["body"] = _sync_clause_5_518(str(before or ""))
            elif number == "7":
                clause["body"] = _sync_clause_7_518(str(before or ""))
            record(f"clause_{number}_518", before, clause.get("body", ""))

        for field, renderer in (
            (
                "acceptance_process",
                lambda old: _sync_acceptance_process_518(str(old or ""), commercial),
            ),
            (
                "assumptions_and_dependencies",
                lambda old: _sync_assumptions_518(list(old or [])),
            ),
            (
                "compliance_notes",
                lambda old: _sync_compliance_notes_518(list(old or [])),
            ),
            (
                "executive_summary",
                lambda old: _sync_executive_summary_518(str(old or "")),
            ),
            (
                "change_control",
                lambda old: _sync_clause_7_518(str(old or "")),
            ),
        ):
            before = copy.deepcopy(candidate.get(field))
            candidate[field] = renderer(before)
            record(field, before, candidate[field])

        for field, value in (
            ("revision_index", 7),
            ("revision_number", 8),
            ("revision_label", "Revision 8"),
            ("acceptance_pack_statement", B24_ACCEPTANCE_PACK_STATEMENT),
        ):
            before = candidate.get(field)
            candidate[field] = value
            record(field, before, value)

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
    if owner_decisions_5_17(commercial):
        derived_fields.extend(
            [
                "clause_1",
                "clause_4",
                "clause_5",
                "clause_6",
                "clause_7",
                "clause_10",
                "clause_15",
                "data_protection",
                "revision_index",
                "revision_number",
                "revision_label",
                "acceptance_pack_statement",
            ]
        )
    if owner_decisions_5_18(commercial):
        derived_fields.extend(
            [
                "clause_2",
                "clause_5",
                "clause_7",
                "acceptance_process",
                "assumptions_and_dependencies",
                "compliance_notes",
                "executive_summary",
                "change_control",
                "revision_index",
                "revision_number",
                "revision_label",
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
