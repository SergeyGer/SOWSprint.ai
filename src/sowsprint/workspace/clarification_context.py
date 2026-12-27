"""Business-readable clarification context for the Workspace (Phase 5.17 UAT UX).

The clarification store carries a ``location`` string such as ``4, 5, Schedule 2 payment_schedule``
and a ``finding_key`` with the audit's wording.  The Workspace translates those into clause and
appendix names, and links questions that ask about the same payment milestone (for example the two
P6 / Final Acceptance questions in Revision 6).  No internal row ids are needed for the primary view.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

_CLAUSE_NUMBER = re.compile(r"(?<![\w-])(\d{1,2}[A-Z]?)(?![\w-])")
_SCHEDULE_NUMBER = re.compile(r"\bSchedule\s+(\d+)\b", re.IGNORECASE)
_MILESTONE = re.compile(r"\bP([1-6])\b")


def clause_refs(location: str, document: dict[str, Any] | None = None) -> list[str]:
    """Clause numbers named in a location, limited to clauses the document actually has."""
    known = {
        str(clause.get("number") or "")
        for clause in ((document or {}).get("clauses") or [])
        if isinstance(clause, dict)
    }
    text = re.sub(r"\bSchedule\s+\d+\b", " ", str(location or ""), flags=re.IGNORECASE)
    found: list[str] = []
    for match in _CLAUSE_NUMBER.finditer(text):
        value = match.group(1)
        if not value:
            continue
        if known and value not in known:
            base = value[:-1] if value[-1:].isalpha() else ""
            if not base or base not in known:
                continue
        if value not in found:
            found.append(value)
    return found


def schedule_refs(location: str) -> list[str]:
    found: list[str] = []
    for match in _SCHEDULE_NUMBER.finditer(str(location or "")):
        value = match.group(1)
        if value and value not in found:
            found.append(value)
    return found


def payment_topics(request: dict[str, Any]) -> list[str]:
    """Payment milestones / final-acceptance topics a question asks about (e.g. ``P6``)."""
    text = " ".join(
        str(request.get(key) or "")
        for key in ("finding_key", "location", "question", "why", "answer")
    )
    topics: list[str] = []
    for milestone in _MILESTONE.findall(text):
        token = f"P{milestone}"
        if token not in topics:
            topics.append(token)
    if re.search(r"final\s+acceptance", text, re.IGNORECASE):
        topics.append("Final Acceptance")
    return topics


def location_context(
    document: dict[str, Any] | None, location: str
) -> dict[str, Any]:
    """Translate a raw location into clause headings and appendix titles for display."""
    document = document if isinstance(document, dict) else {}
    clauses: list[dict[str, str]] = []
    by_number = {
        str(clause.get("number") or ""): clause
        for clause in (document.get("clauses") or [])
        if isinstance(clause, dict)
    }
    for number in clause_refs(location, document):
        clause = by_number.get(number) or by_number.get(
            number[:-1] if number[-1:].isalpha() else ""
        ) or {}
        clauses.append({"number": number, "heading": str(clause.get("heading") or "")})
    schedules: list[dict[str, str]] = []
    for number in schedule_refs(location):
        title = ""
        for schedule in document.get("schedules") or []:
            if not isinstance(schedule, dict):
                continue
            raw = str(schedule.get("schedule") or schedule.get("id") or "").strip()
            raw_number = raw.replace("Schedule", "").replace("SCHEDULE", "").strip()
            if raw_number == number:
                title = str(schedule.get("title") or "")
                break
        schedules.append({"number": number, "title": title})
    parts: list[str] = []
    for clause in clauses:
        parts.append(
            f"Clause {clause['number']}"
            + (f" — {clause['heading']}" if clause["heading"] else "")
        )
    for schedule in schedules:
        parts.append(
            f"Schedule {schedule['number']}"
            + (f" — {schedule['title']}" if schedule["title"] else "")
        )
    if not parts and str(location or "").strip():
        parts.append(str(location).strip())
    return {
        "location": str(location or "").strip(),
        "clauses": clauses,
        "schedules": schedules,
        "summary": " · ".join(parts) if parts else "Clause not recorded",
    }


def related_questions(
    requests: Iterable[dict[str, Any]], index: int
) -> list[tuple[int, list[str]]]:
    """Other questions in the same list that share a business topic with question ``index``."""
    items = list(requests)
    if index < 0 or index >= len(items):
        return []
    own = set(payment_topics(items[index]))
    if not own:
        return []
    related: list[tuple[int, list[str]]] = []
    for other_index, other in enumerate(items):
        if other_index == index:
            continue
        shared = [topic for topic in payment_topics(other) if topic in own]
        if shared:
            related.append((other_index, shared))
    return related


__all__ = [
    "clause_refs",
    "location_context",
    "payment_topics",
    "related_questions",
    "schedule_refs",
]
