"""Per-answer authorisation for clarification-driven commercial changes (Phase 5.5A.3/4).

A revision may change commercial conditions only when each change is tied to a concrete, stored customer answer for
this run. A free-text marker in the instruction authorises nothing. The authorisation is clause-scoped: the clauses a
question referred to (plus ``acceptance_process`` for an acceptance question) may change; price, payment schedule,
total value, locked clauses and any other commercial clause stay protected.
"""

from __future__ import annotations

import re

from .clarification_workflow import ANSWERED, ClarificationRequest
from .commercial_terms import commercial_terms_report

_CLAUSE_REF = re.compile(r"\b(\d+)(?:\.\d+)*\b")


def clause_refs(location: str) -> set[str]:
    """Template clause numbers referenced by a question location (sub-clauses collapse to their base clause)."""
    return {match.group(1) for match in _CLAUSE_REF.finditer(location or "")}


def authorise_clarification_changes(
    *, parent: dict, candidate: dict, requests: list[ClarificationRequest], run_id: str, working_revision: int
) -> dict:
    """Return whether commercial changes in ``candidate`` are authorised by stored customer answers.

    ``requests`` are loaded from the clarification store by the caller from explicit request ids. Each must belong to
    this run, be fully answered (a partially answered question authorises nothing), have a non-empty verbatim answer
    and come from the current or an earlier working revision.
    """
    reasons: list[str] = []
    valid: list[ClarificationRequest] = []
    for request in requests:
        if request.run_id != run_id:
            reasons.append(f"{request.request_id} belongs to another run")
            continue
        if request.status != ANSWERED or not str(request.answer or "").strip():
            reasons.append(f"{request.request_id} is not fully answered ({request.status})")
            continue
        if int(request.source_revision or 0) <= 0 or int(request.source_revision) > int(working_revision):
            reasons.append(
                f"{request.request_id} has an invalid source revision {request.source_revision} for working revision {working_revision}"
            )
            continue
        valid.append(request)
    if not valid:
        return {"authorised": False, "reasons": reasons or ["no stored answered clarification was supplied"],
                "allowed_clauses": [], "answers": []}

    allowed: set[str] = set()
    acceptance_authorised = False
    for request in valid:
        refs = clause_refs(request.location)
        allowed |= refs
        if "6" in refs:
            acceptance_authorised = True

    report = commercial_terms_report(parent, candidate)
    if report["locked_status"] == "changed":
        reasons.append(f"locked clauses changed: {', '.join(report['changed_locked_clauses'])}")
    if not report["payment_schedule_intact"]:
        reasons.append("the structured payment schedule changed")
    if not report["total_value_intact"]:
        reasons.append("the total contract value changed")
    if not report["acceptance_process_intact"] and not acceptance_authorised:
        reasons.append("acceptance_process changed without an answered acceptance question (Clause 6)")
    unauthorised = [
        item["clause"] for item in report["changed_commercial_clauses"]
        if item["clause"] not in allowed
    ]
    if unauthorised:
        reasons.append(
            "commercial clauses changed without a matching customer answer: " + ", ".join(unauthorised)
        )
    return {
        "authorised": not reasons,
        "reasons": reasons,
        "allowed_clauses": sorted(allowed, key=lambda value: (len(value), value)),
        "answers": [request.answer for request in valid],
        "answer_ids": [request.request_id for request in valid],
    }
