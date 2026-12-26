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


def synchronise_scenario_b_commercial_text(
    document: dict[str, Any],
    commercial: dict[str, Any],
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
        if str(clause.get("number")) == "9":
            before = clause.get("body", "")
            clause["body"] = clause_9_body(commercial)
            record("clause_9", before, clause["body"])
        elif str(clause.get("number")) == "14":
            before = clause.get("body", "")
            clause["body"] = _synchronise_clause_14(str(before or ""))
            record("clause_14_5", before, clause["body"])

    before = copy.deepcopy(candidate.get("schedules") or [])
    schedules = copy.deepcopy(before)
    for index, schedule in enumerate(schedules):
        if isinstance(schedule, dict) and str(schedule.get("schedule")) == "2":
            schedules[index] = _schedule_2(commercial)
    candidate["schedules"] = schedules
    record("schedule_2", before, schedules)

    report["commercial_record_version"] = commercial.get("commercial_record_version")
    report["approved_ip_liability_statement"] = APPROVED_IP_LIABILITY_STATEMENT
    report["derived_fields"] = [
        "intellectual_property",
        "executive_summary",
        "compliance_notes",
        "clause_9",
        "clause_14_5",
        "schedule_2",
    ]
    return {"document": candidate, "report": report}


__all__ = [
    "categories_phrase",
    "clause_9_body",
    "clause_14_5_paragraph",
    "liability_compliance_note",
    "liability_executive_bullet",
    "synchronise_scenario_b_commercial_text",
]
