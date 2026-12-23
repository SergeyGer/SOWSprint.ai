"""Deterministic blueprint conformance checks (AI-REPAIR-01 Phase 2, #327).

Formalisable requirements are checked by code before the critic: milestone count and identifiers, payment
percentages, and references to milestones that the approved blueprint does not contain. Semantic checks stay
with the critic and the reviewer.
"""

from __future__ import annotations

import re

_MILESTONE_ID = re.compile(r"\bM(\d+)\b")
#: Clause-level sentence boundaries used to judge a milestone reference in its own context.
_SENTENCE_SPLIT = re.compile(r"(?<=[.;])\s+|\n+")
#: Explicit exclusion markers that stand immediately before a milestone reference (e.g. "There is no M5",
#: "excluding M5", "does not include M5"). A negation that belongs to another verb ("no payment is due until M5",
#: "must not start M5 before") is not adjacency and does not make the milestone an exclusion.
_NEGATION_BEFORE = re.compile(
    r"(?:\bno\b|\bnot\b|\bwithout\b|\bnever\b|\bexclud(?:e|es|ed|ing)\b|\bexcept(?: for)?\b|"
    r"\bother than\b|\bnone of\b|\b(?:does|do|is|are)\s+not\s+(?:include|contain|define|have|use|reference|part of|included|required|applicable)\b|"
    r"\b(?:doesn't|don't|isn't|aren't)\s+(?:include|contain|define|have|use|reference|part of|included|required|applicable)\b)"
    r"\s+(?:(?:the|a|an|any|this|that|milestone|phase|stage|of)\s+){0,3}$",
    re.IGNORECASE,
)
#: Explicit exclusion markers that follow a milestone reference (e.g. "M5 does not exist", "M5 excluded").
_NEGATION_AFTER = re.compile(
    r"^[^.;]{0,50}?(?:\b(?:does not|doesn't|do not|don't|is not|isn't|are not|aren't)\s+"
    r"(?:exist|apply|part of|included|required|used|defined|specified|referenced|applicable)\b|"
    r"\bis excluded\b|\bare excluded\b|\bexcluded\b|\bout of scope\b|\bnot applicable\b|"
    r"\bnot part of\b|\bnot included\b|\bnot required\b|\bnot defined\b|\bnot used\b)",
    re.IGNORECASE,
)
#: "limited to M1-M4", "only M1 to M4" style explicit scope limits around known milestones.
_ONLY_LIMIT = re.compile(r"\b(?:limited to|only|confined to|restricted to)\b[^.;]{0,80}", re.IGNORECASE)


def _is_excluded(segment: str, match: re.Match[str]) -> bool:
    """True when this milestone mention is an explicit exclusion/negation rather than an obligation."""
    before = segment[: match.start()]
    after = segment[match.end():]
    if _NEGATION_BEFORE.search(before):
        return True
    return bool(_NEGATION_AFTER.search(after))


def _obligation_references(text: str) -> set[str]:
    """Milestone ids that the document actually invokes as obligations, ignoring explicit exclusions."""
    referenced: set[str] = set()
    for segment in _SENTENCE_SPLIT.split(text):
        if not segment.strip():
            continue
        for match in _MILESTONE_ID.finditer(segment):
            if not _is_excluded(segment, match):
                referenced.add(f"M{match.group(1)}")
    return referenced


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
    # Only references used as obligations count; "There is no M5" / "M5 is excluded" is an explicit exclusion.
    referenced = _obligation_references(text)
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
        # A payment condition is an obligation in its own right: an undefined milestone in the trigger is a finding
        # even when a clause elsewhere excludes that milestone ("There is no M5"). A negation inside the trigger that
        # explicitly excludes the milestone ("Payment excludes M5") is not an obligation.
        refs = {
            f"M{match.group(1)}" for match in _MILESTONE_ID.finditer(trigger) if not _is_excluded(trigger, match)
        }
        bad = sorted(refs - expected_set)
        if bad:
            findings.append(_finding(
                "commercial_risk", "medium", "payment_schedule",
                f"A payment is triggered by {', '.join(bad)}, which the blueprint does not define.",
                f"Tie the payment to one of {', '.join(expected)}.",
            ))
            break

    return findings
