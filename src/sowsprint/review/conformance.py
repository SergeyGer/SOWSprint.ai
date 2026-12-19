"""Deterministic blueprint conformance checks (AI-REPAIR-01 Phase 2, #327).

Formalisable requirements are checked by code before the critic: milestone count and identifiers, payment
percentages, and references to milestones that the approved blueprint does not contain. Semantic checks stay
with the critic and the reviewer.
"""

from __future__ import annotations

import re

_MILESTONE_ID = re.compile(r"\bM(\d+)\b")


def _finding(category: str, severity: str, location: str, description: str, remediation: str) -> dict:
    return {
        "category": category,
        "severity": severity,
        "location": location,
        "description": description,
        "remediation": remediation,
        "target_node": "legal",
        "source": "deterministic_conformance",
    }


def expected_milestones(blueprint: dict) -> list[str]:
    """The milestone identifiers the approved blueprint defines (M1..Mn, or the explicit names)."""
    ids: list[str] = []
    for index, milestone in enumerate(blueprint.get("milestones") or [], start=1):
        name = str(milestone.get("name") or milestone.get("id") or "")
        match = _MILESTONE_ID.search(name.upper())
        ids.append(f"M{match.group(1)}" if match else f"M{index}")
    return ids


def document_text(sow: dict) -> str:
    parts: list[str] = []
    for clause in sow.get("clauses") or []:
        parts.extend([str(clause.get("number") or ""), str(clause.get("heading") or ""),
                      str(clause.get("body") or "")])
    for payment in sow.get("payment_schedule") or []:
        parts.extend(str(value) for value in payment.values())
    for key in ("acceptance_process", "change_control", "termination", "data_protection", "intellectual_property"):
        parts.append(str(sow.get(key) or ""))
    parts.extend(str(item) for item in sow.get("assumptions_and_dependencies") or [])
    return "\n".join(parts)


def check_blueprint_conformance(sow: dict, blueprint: dict) -> list[dict]:
    """Return deterministic findings for formalisable blueprint violations (empty when conformant)."""
    findings: list[dict] = []
    expected = expected_milestones(blueprint)
    count = len(expected)
    if count == 0:
        return findings
    expected_set = set(expected)

    text = document_text(sow)
    referenced = {f"M{m}" for m in _MILESTONE_ID.findall(text)}
    unknown = sorted(referenced - expected_set, key=lambda item: int(item[1:]))
    if unknown:
        findings.append(_finding(
            "scope_drift", "high", "milestones",
            f"The approved blueprint defines {count} milestone(s) ({', '.join(expected)}), but the document "
            f"references {', '.join(unknown)}, which do not exist in the blueprint.",
            f"Remove every reference to {', '.join(unknown)} and map the affected obligations to the defined "
            f"milestones {', '.join(expected)}.",
        ))

    payments = sow.get("payment_schedule") or []
    percentages = [float(p.get("percentage") or 0.0) for p in payments]
    total = round(sum(percentages), 4)
    if payments and abs(total - 100.0) > 0.01:
        findings.append(_finding(
            "commercial_risk", "high", "payment_schedule",
            f"The payment schedule totals {total:g}% instead of 100%.",
            "Make the payment percentages sum to exactly 100% across the milestones.",
        ))

    for payment in payments:
        trigger = str(payment.get("milestone") or payment.get("trigger") or "")
        refs = {f"M{m}" for m in _MILESTONE_ID.findall(trigger)}
        bad = sorted(refs - expected_set)
        if bad:
            findings.append(_finding(
                "commercial_risk", "medium", "payment_schedule",
                f"A payment is triggered by {', '.join(bad)}, which the blueprint does not define.",
                f"Tie the payment to one of {', '.join(expected)}.",
            ))
            break

    return findings
