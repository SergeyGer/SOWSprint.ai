"""Deterministic document completeness and Schedule 1 generation (Phase 5.3, P2).

Schedule 1 (the delivery blueprint) is derivable from the approved blueprint and must not be requested from the
customer; schedules that are not in the system (commercial terms, support terms) stay missing and become clarification
questions instead of being invented. A single attached schedule set is stored in the SOW document so the Critic,
Workspace and Export Centre see the same documents.
"""

from __future__ import annotations

import copy
import re

_SCHEDULE_REF = re.compile(r"\bSchedule\s+([0-9]+|[A-Z])\b", re.IGNORECASE)
_BLUEPRINT_SCHEDULE = "1"


def _find_milestone_id(milestone: dict, index: int) -> str:
    match = re.search(r"\bM(\d+)\b", str(milestone.get("name") or ""))
    return f"M{match.group(1)}" if match else f"M{index}"


def build_schedule_1(blueprint: dict) -> dict:
    """Build Schedule 1 (Delivery Blueprint) verbatim from the approved blueprint milestones and stories."""
    milestones = []
    for index, milestone in enumerate(blueprint.get("milestones") or [], start=1):
        milestones.append({
            "id": _find_milestone_id(milestone, index),
            "name": milestone.get("name", ""),
            "objective": milestone.get("objective", ""),
            "duration_weeks": milestone.get("duration_weeks"),
            "epics": copy.deepcopy(milestone.get("epics") or []),
        })
    return {
        "id": "Schedule 1",
        "title": "Delivery Blueprint",
        "source": "approved_delivery_blueprint",
        "milestones": milestones,
        "non_functional_requirements": copy.deepcopy(blueprint.get("non_functional_requirements") or []),
        "definition_of_done": copy.deepcopy(blueprint.get("definition_of_done") or []),
        "estimated_total_points": blueprint.get("estimated_total_points"),
        "estimated_duration_weeks": blueprint.get("estimated_duration_weeks"),
    }


def _document_text(document: dict) -> str:
    parts = [str(document.get("title") or ""), str(document.get("executive_summary") or "")]
    for clause in document.get("clauses") or []:
        parts.extend([str(clause.get("heading") or ""), str(clause.get("body") or "")])
    for key in ("acceptance_process", "change_control", "termination", "data_protection", "intellectual_property"):
        parts.append(str(document.get(key) or ""))
    return "\n".join(parts)


def referenced_schedules(document: dict) -> list[str]:
    """Schedule labels the document text refers to, normalised as ``Schedule N``; ignores 'Schedule 1' inside a schedule itself."""
    refs = {f"Schedule {m.group(1).upper()}" for m in _SCHEDULE_REF.finditer(_document_text(document))}
    return sorted(refs)


def _normalise_schedule_id(raw: object) -> str:
    """Accept the id shapes the renderer and model use (``id`` / ``schedule``; numeric or ``Schedule N``)."""
    text = str(raw or "").strip()
    if not text:
        return ""
    lowered = text.casefold()
    if lowered.startswith("schedule"):
        suffix = text[len("schedule"):].strip()
        return f"Schedule {suffix.upper() if len(suffix) == 1 else suffix}"
    return f"Schedule {text.upper() if len(text) == 1 else text}"


def attached_schedule_ids(document: dict) -> list[str]:
    """Normalised ids of schedules attached to the document.

    SOW schedules carry their number in ``schedule`` (and some older/imported documents in ``id``).
    Reading only ``id`` made every attached schedule look missing and raised a false deterministic
    finding for Schedule 2/3/5 in the Phase 5.6B candidate.
    """
    ids: list[str] = []
    for item in document.get("schedules") or []:
        if not isinstance(item, dict):
            continue
        schedule_id = _normalise_schedule_id(item.get("id", item.get("schedule")))
        if schedule_id and schedule_id not in ids:
            ids.append(schedule_id)
    return ids


def missing_schedules(document: dict) -> list[str]:
    """Referenced schedules that are not attached to the document."""
    attached = set(attached_schedule_ids(document))
    return [ref for ref in referenced_schedules(document) if ref not in attached]


def attach_generated_schedules(document: dict, blueprint: dict | None) -> dict:
    """Attach Schedule 1 from the delivery blueprint when the document references it and it is absent.

    Only data already in the system is generated; any other referenced schedule (e.g. commercial Schedule 2) stays
    missing so it is raised as a clarification question rather than invented.
    """
    candidate = copy.deepcopy(document)
    schedules = list(candidate.get("schedules") or [])
    attached = set(attached_schedule_ids(candidate))
    references = referenced_schedules(candidate)
    if blueprint and "Schedule 1" in references and "Schedule 1" not in attached:
        schedules.append(build_schedule_1(blueprint))
    candidate["schedules"] = schedules
    return candidate


def schedule_completeness_findings(document: dict) -> list[dict]:
    """Deterministic findings for referenced schedules that are missing; Schedule 1 is auto-generated, so only
    schedules that are not derivable from the system appear here."""
    findings = []
    for ref in missing_schedules(document):
        if ref == "Schedule 1":
            # derivable from the approved blueprint; the Legal node attaches it automatically
            continue
        findings.append({
            "category": "missing_clause",
            "severity": "high",
            "location": ref,
            "description": f"The document refers to {ref}, but that schedule is not attached and its content is not "
                           f"available in the system; it cannot be invented.",
            "remediation": f"Obtain the missing commercial/organisational content for {ref} from the customer through "
                           f"clarification and attach it; do not fabricate terms.",
            "target_node": "legal",
            "source": "deterministic_completeness",
        })
    return findings
