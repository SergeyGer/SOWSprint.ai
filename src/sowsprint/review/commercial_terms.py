"""Commercial-terms integrity for Candidate Acceptance (Phase 5.3, P1).

Candidate Acceptance must not assume ``protected_terms_intact=True``. This module checks the commercial conditions
that a repair candidate could silently weaken: acceptance/deemed acceptance, payment schedule, SLA/service credits and
liability exclusions, plus locked clauses. With no locked clauses the locked check is reported as ``N/A`` and is not
used as evidence of integrity. A contradiction between deemed acceptance and the certificate-bound start of hypercare
is reported explicitly.
"""

from __future__ import annotations

import re

ACCEPTANCE = re.compile(r"\b(acceptance|deemed acceptance)\b", re.IGNORECASE)
PAYMENT = re.compile(r"\b(payment|fee|fees|price|invoice|service credit|credits|total_value)\b", re.IGNORECASE)
SLA = re.compile(r"\b(hypercare|availability|service level|sla|response within|restoration within)\b", re.IGNORECASE)
LIABILITY = re.compile(r"\b(liability|limitation of liability|exclusion|exclusions|indemnit|warranty)\b", re.IGNORECASE)
COMMERCIAL_TOPICS = (("acceptance", ACCEPTANCE), ("payment", PAYMENT), ("sla", SLA), ("liability", LIABILITY))


def _clauses(doc: dict) -> dict[str, dict]:
    return {str(c.get("number")): c for c in (doc.get("clauses") or [])}


def _topics(clause: dict) -> set[str]:
    blob = f"{clause.get('heading') or ''} {clause.get('body') or ''}"
    return {name for name, pattern in COMMERCIAL_TOPICS if pattern.search(blob)}


def commercial_clauses(doc: dict) -> dict[str, set[str]]:
    return {number: topics for number, clause in _clauses(doc).items() if (topics := _topics(clause))}


def _acceptance_and_hypercare(doc: dict) -> tuple[dict | None, dict | None]:
    clauses = _clauses(doc)
    acceptance = next((c for c in clauses.values() if "acceptance" in str(c.get("heading") or "").lower()), None)
    hypercare = next((c for c in clauses.values() if "hypercare" in str(c.get("heading") or "").lower()), None)
    return acceptance, hypercare


def commercial_contradictions(doc: dict) -> list[dict]:
    """Detect contradictory commercial conditions; specifically deemed acceptance vs certificate-bound hypercare."""
    issues: list[dict] = []
    acceptance, hypercare = _acceptance_and_hypercare(doc)
    if acceptance and hypercare:
        a_body = str(acceptance.get("body") or "")
        h_body = str(hypercare.get("body") or "")
        deemed = re.search(r"deemed acceptance", a_body, re.IGNORECASE)
        certificate_start = re.search(
            r"hypercare starts? (?:on|from) the date of the .{0,40}acceptance certificate", h_body, re.IGNORECASE
        )
        if deemed and certificate_start:
            issues.append({
                "clauses": [str(acceptance.get("number")), str(hypercare.get("number"))],
                "topic": "deemed_acceptance_vs_hypercare_start",
                "description": (
                    "Deemed acceptance can occur without a signed acceptance certificate, while hypercare starts only "
                    "on the date of the acceptance certificate; the start of the support/SLA obligations is therefore "
                    "undefined for a deemed-accepted milestone."
                ),
            })
    return issues


def commercial_terms_report(parent: dict, candidate: dict) -> dict:
    """Compare commercial conditions and locked clauses between parent and candidate; N/A when nothing is locked."""
    parent_clauses, candidate_clauses = _clauses(parent), _clauses(candidate)
    parent_locked = {n: str(c.get("body") or "") for n, c in parent_clauses.items() if c.get("locked")}
    changed_locked = [
        n for n, body in parent_locked.items()
        if n not in candidate_clauses or str(candidate_clauses[n].get("body") or "") != body
    ]
    locked_status = "N/A" if not parent_locked else ("intact" if not changed_locked else "changed")
    parent_commercial = commercial_clauses(parent)
    candidate_commercial = commercial_clauses(candidate)
    changed_commercial: list[dict] = []
    for number in sorted(set(parent_commercial) | set(candidate_commercial), key=lambda x: (len(x), x)):
        before = parent_clauses.get(number, {})
        after = candidate_clauses.get(number, {})
        if str(before.get("body") or "") != str(after.get("body") or ""):
            changed_commercial.append({
                "clause": number,
                "topics": sorted(parent_commercial.get(number, set()) | candidate_commercial.get(number, set())),
                "heading": str(after.get("heading") or before.get("heading") or ""),
            })
    payment_intact = parent.get("payment_schedule") == candidate.get("payment_schedule")
    acceptance_intact = parent.get("acceptance_process") == candidate.get("acceptance_process")
    contradictions = commercial_contradictions(candidate)
    intact = (
        locked_status != "changed"
        and payment_intact
        and acceptance_intact
        and not changed_commercial
        and not contradictions
    )
    return {
        "intact": intact,
        "locked_status": locked_status,
        "changed_locked_clauses": changed_locked,
        "payment_schedule_intact": payment_intact,
        "total_value_intact": total_value_intact(parent, candidate),
        "acceptance_process_intact": acceptance_intact,
        "changed_commercial_clauses": changed_commercial,
        "contradictions": contradictions,
        "commercial_clause_numbers": sorted(set(parent_commercial) | set(candidate_commercial)),
    }


def total_value_intact(parent: dict, candidate: dict) -> bool:
    """The total contract value must never change through a clarification-driven revision."""
    return parent.get("total_value_usd") == candidate.get("total_value_usd")
