"""Structured-document ↔ exported-PDF consistency checks (Phase 5.9C2).

The PDF is a contract representation, not a screenshot of a summary.  This module
checks that the text a reader sees in the exported PDF actually contains every
clause, structured field, payment term and attached-schedule value held in the
structured SOW.  It is deliberately deterministic and does not replace the Critic.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from ..export.sow_pdf import format_schedule_value, schedule_identifier

_FOOTER_RE = re.compile(r"SOWSprint\.ai — generated Statement of Work|\bPage \d+\b")


def _norm(value: object) -> str:
    return " ".join(str(value or "").split()).casefold()


def _pdf_norm(pdf_text: str) -> str:
    return _norm(_FOOTER_RE.sub(" ", str(pdf_text or "")))


def _leaf_values(key: object, value: object) -> list[str]:
    """Every scalar a schedule must show, using the PDF renderer's exact formatting."""
    if isinstance(value, dict):
        return [leaf for nested in value.values() for leaf in _leaf_values(key, nested)]
    if isinstance(value, (list, tuple)):
        return [leaf for item in value for leaf in _leaf_values(key, item)]
    if value is None or value == "":
        return []
    return [format_schedule_value(key, value)]


def verify_pdf_consistency(
    document: dict[str, Any],
    pdf_text: str,
    *,
    require_all_schedules: bool = False,
    expected_schedules: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Return an explicit check list proving the PDF contains the structured document.

    Every clause body and heading, structured summary, compliance note, assumption,
    payment trigger/percentage and attached-schedule leaf value must appear in the
    extracted PDF text.  Footer page markers are removed before comparison.
    """
    checks: list[dict[str, Any]] = []
    text = _pdf_norm(pdf_text)

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    def present(value: object) -> bool:
        probe = _norm(value)
        return bool(probe) and probe in text

    missing_clauses: list[str] = []
    for clause in document.get("clauses") or []:
        if not isinstance(clause, dict):
            continue
        number = str(clause.get("number") or "")
        heading = str(clause.get("heading") or "")
        if not present(f"{number}. {heading}"):
            missing_clauses.append(f"clause {number} heading")
        body = str(clause.get("body") or "")
        if body and not present(body):
            missing_clauses.append(f"clause {number} body")
    check(
        "clauses_present",
        not missing_clauses,
        "all clause headings and bodies present" if not missing_clauses else "missing: " + "; ".join(missing_clauses),
    )

    structured = (
        "acceptance_process",
        "change_control",
        "data_protection",
        "intellectual_property",
        "termination",
        "executive_summary",
        "governing_law",
    )
    missing_structured = [name for name in structured if document.get(name) and not present(document[name])]
    check(
        "structured_fields_present",
        not missing_structured,
        "all structured fields present" if not missing_structured else "missing: " + ", ".join(missing_structured),
    )

    missing_notes = [
        f"compliance note {index}"
        for index, note in enumerate(document.get("compliance_notes") or [])
        if not present(note)
    ] + [
        f"assumption {index}"
        for index, note in enumerate(document.get("assumptions_and_dependencies") or [])
        if not present(note)
    ]
    check(
        "notes_present",
        not missing_notes,
        "all compliance notes and assumptions present" if not missing_notes else "missing: " + ", ".join(missing_notes),
    )

    missing_payments: list[str] = []
    for index, payment in enumerate(document.get("payment_schedule") or [], start=1):
        if not isinstance(payment, dict):
            continue
        for key in ("name", "trigger"):
            value = payment.get(key)
            if value and not present(value):
                missing_payments.append(f"payment {index} {key}")
        percentage = payment.get("percentage")
        if percentage is not None and not present(f"{float(percentage):.1f}%"):
            missing_payments.append(f"payment {index} percentage")
    check(
        "payment_schedule_present",
        not missing_payments,
        "all payment names, triggers and percentages present"
        if not missing_payments
        else "missing: " + ", ".join(missing_payments),
    )

    schedules = [item for item in document.get("schedules") or [] if isinstance(item, dict)]
    missing_schedules: list[str] = []
    for schedule in schedules:
        identifier = schedule_identifier(schedule)
        title = str(schedule.get("title") or "")
        if not present(f"{identifier} — {title}"):
            missing_schedules.append(f"{identifier} heading")
        for key, value in schedule.items():
            if key in {"schedule", "id", "title", "source"}:
                continue
            for leaf in _leaf_values(key, value):
                if not present(leaf):
                    missing_schedules.append(f"{identifier} {key}: {str(leaf)[:80]}")
    if not schedules:
        missing_schedules.append("no attached schedules")
    if require_all_schedules or expected_schedules is not None:
        labels = [schedule_identifier(item) for item in schedules]
        required = (
            tuple(expected_schedules)
            if expected_schedules is not None
            else ("Schedule 1", "Schedule 2", "Schedule 3", "Schedule 4", "Schedule 5")
        )
        for expected in required:
            if expected not in labels:
                missing_schedules.append(f"{expected} not attached")
    check(
        "attached_schedules_present",
        not missing_schedules,
        f"all {len(schedules)} attached schedule(s) present with every leaf value"
        if not missing_schedules
        else "missing: " + "; ".join(missing_schedules[:20]),
    )

    return {
        "ok": all(item["ok"] for item in checks),
        "checks": checks,
        "schedules_checked": len(schedules),
        "pdf_characters": len(text),
    }


__all__ = ["verify_pdf_consistency"]
