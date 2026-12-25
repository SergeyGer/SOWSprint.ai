"""C1 finding-origin classification (Phase 5.9C1).

The existing tracker answers "is this the same finding as before?"  It does not
answer the question a human steering a repair cycle actually needs: did this
candidate *introduce* the defect, is it persisting from the parent audit, or is
it a pre-existing condition the earlier audit simply did not detect?

This module adds that distinction without changing Candidate Acceptance, severity
rules or the historical tracker.  The labels are diagnostic: an introduced
regression remains a new blocker through the existing acceptance rules, and a
newly detected existing defect still has to be fixed before the document can pass.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from typing import Any

from .change_plan import location_clause_refs, location_schedule_refs
from .phase58 import compliance_notes_consistent
from .tracking import (
    PARTIALLY_RESOLVED,
    PERSISTING,
    REINTRODUCED,
    UNCERTAIN,
    track_transition,
)

PERSISTING_DEFECT = "persisting_defect"
NEWLY_DETECTED_EXISTING_DEFECT = "newly_detected_existing_defect"
INTRODUCED_REGRESSION = "introduced_regression"
ORIGINS = (
    PERSISTING_DEFECT,
    NEWLY_DETECTED_EXISTING_DEFECT,
    INTRODUCED_REGRESSION,
)

_WORD = re.compile(r"[a-z0-9][a-z0-9_-]{2,}")
_REQUIREMENT_CODE = re.compile(r"\b[A-Z]{2,}-\d+\b")
_STOP = frozenset({
    "that", "this", "with", "from", "have", "must", "shall", "does", "not", "are", "was", "were",
    "and", "for", "the", "its", "has", "had", "may", "can", "any", "all", "each", "than", "too",
    "been", "being", "will", "would", "should", "could", "into", "then", "them", "they",
    "their", "there", "where", "which", "when", "what", "also", "such", "only", "more", "most",
    "some", "other", "clause", "clauses", "document", "section", "paragraph", "statement",
    "agreement", "contract", "explicitly", "clearly", "properly", "finding", "issue",
})


def _tokens(value: object) -> set[str]:
    return {word for word in _WORD.findall(str(value or "").lower()) if word not in _STOP}


def _clause_map(document: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(clause.get("number")): dict(clause)
        for clause in document.get("clauses") or []
        if isinstance(clause, Mapping)
    }


def _schedule_map(document: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(schedule.get("schedule")): dict(schedule)
        for schedule in document.get("schedules") or []
        if isinstance(schedule, Mapping) and schedule.get("schedule") is not None
    }


def _section_texts(location: str, document: Mapping[str, Any]) -> list[tuple[str, str]]:
    """The parent/candidate text sections a finding location refers to."""
    sections: list[tuple[str, str]] = []
    for number in sorted(location_clause_refs(location), key=lambda item: (len(item), item)):
        clause = _clause_map(document).get(number)
        if clause is not None:
            sections.append((f"clause {number}", str(clause.get("body") or "")))
    for number in sorted(location_schedule_refs(location), key=lambda item: (len(item), item)):
        schedule = _schedule_map(document).get(number)
        if schedule is not None:
            sections.append((f"Schedule {number}", " ".join(str(value) for value in schedule.values())))
    if "compliance notes" in location.lower():
        sections.append(("compliance notes", " ".join(str(note) for note in document.get("compliance_notes") or [])))
    return sections


def _same_sections(
    parent_document: Mapping[str, Any], candidate_document: Mapping[str, Any], location: str
) -> tuple[bool, list[str]]:
    """True when every section named by the finding is byte-identical in parent and candidate."""
    parent_sections = dict(_section_texts(location, parent_document))
    candidate_sections = dict(_section_texts(location, candidate_document))
    if not parent_sections or not candidate_sections:
        return False, sorted(set(parent_sections) | set(candidate_sections))
    changed = [
        name
        for name in sorted(set(parent_sections) | set(candidate_sections))
        if parent_sections.get(name) != candidate_sections.get(name)
    ]
    return not changed, changed


def _requirement_codes(value: object) -> set[str]:
    return set(_REQUIREMENT_CODE.findall(str(value or "")))


def _parent_requirement_codes(parent_findings: Sequence[Mapping[str, Any]]) -> set[str]:
    codes: set[str] = set()
    for finding in parent_findings:
        codes |= _requirement_codes(
            f"{finding.get('location', '')} {finding.get('description', '')} "
            f"{finding.get('evidence', '')} {finding.get('remediation', '')}"
        )
    return codes


def _note_issues(document: Mapping[str, Any]) -> set[str]:
    return set(compliance_notes_consistent(document))


def _section_similarity(
    finding: Mapping[str, Any],
    parent_document: Mapping[str, Any],
    location: str,
) -> tuple[int, set[str]]:
    issue_text = f"{finding.get('description', '')} {finding.get('evidence', '')} {finding.get('remediation', '')}"
    issue_tokens = _tokens(issue_text)
    parent_text = " ".join(text for _name, text in _section_texts(location, parent_document))
    shared = issue_tokens & _tokens(parent_text)
    return len(shared), shared


def classify_finding_origins(
    *,
    parent_document: Mapping[str, Any],
    candidate_document: Mapping[str, Any],
    parent_findings: Sequence[Mapping[str, Any]],
    candidate_findings: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Classify every candidate finding by origin relative to its parent revision.

    The classification order is intentional:

    1. A finding the tracker matches to the parent audit is a *persisting defect*
       (including a requirement-code match such as ``REL-5`` whose wording/location moved).
    2. A finding at the compliance notes for which the candidate created a new
       citation/note contradiction is an *introduced regression*.
    3. A finding in text that did not change, or whose requirement already existed in
       the parent text, is a *newly detected existing defect*.
    4. Otherwise a changed section that did not carry the requirement is an
       *introduced regression*.

    The function never mutates its inputs and never changes acceptance.
    """
    parent_list = [dict(item) for item in parent_findings if isinstance(item, Mapping)]
    candidate_list = [dict(item) for item in candidate_findings if isinstance(item, Mapping)]
    outcomes = track_transition(parent_list, candidate_list)
    current_outcomes = outcomes[: len(candidate_list)]
    parent_codes = _parent_requirement_codes(parent_list)
    parent_note_issues = _note_issues(parent_document)
    candidate_note_issues = _note_issues(candidate_document)
    newly_created_note_issues = candidate_note_issues - parent_note_issues

    entries: list[dict[str, Any]] = []
    for index, (finding, outcome) in enumerate(zip(candidate_list, current_outcomes, strict=False), start=1):
        location = str(finding.get("location") or "")
        description = str(finding.get("description") or "")
        codes = _requirement_codes(
            f"{location} {description} {finding.get('evidence', '')} {finding.get('remediation', '')}"
        )
        shared_codes = sorted(codes & parent_codes)
        same, changed_sections = _same_sections(parent_document, candidate_document, location)
        shared_count, shared_tokens = _section_similarity(finding, parent_document, location)

        if outcome.status in {PERSISTING, PARTIALLY_RESOLVED, UNCERTAIN} and outcome.matched_key:
            origin = PERSISTING_DEFECT
            basis = "the tracker matches this finding to a finding in the parent audit"
        elif outcome.status == REINTRODUCED:
            origin = INTRODUCED_REGRESSION
            basis = "the defect was absent in the parent audit but appeared in an earlier revision"
        elif shared_codes:
            origin = PERSISTING_DEFECT
            basis = "requirement code(s) already reported in the parent audit: " + ", ".join(shared_codes)
        elif "compliance notes" in location.lower() and newly_created_note_issues:
            origin = INTRODUCED_REGRESSION
            basis = (
                "the candidate changed a clause citation/text that makes an unchanged compliance note false; "
                "the parent audit had no such note contradiction"
            )
        elif same:
            origin = NEWLY_DETECTED_EXISTING_DEFECT
            basis = "the relevant section is byte-identical in parent and candidate; the parent audit did not report it"
        elif shared_count >= 3:
            origin = NEWLY_DETECTED_EXISTING_DEFECT
            basis = (
                "the relevant section changed, but parent text already contained the requirement "
                f"(shared terms: {', '.join(sorted(shared_tokens))})"
            )
        else:
            origin = INTRODUCED_REGRESSION
            basis = "the candidate changed the relevant section and the parent text did not contain the requirement"
        entries.append(
            {
                "finding_index": index,
                "location": location,
                "description": description,
                "origin": origin,
                "basis": basis,
                "tracker_status": outcome.status,
                "tracker_matched_key": outcome.matched_key,
                "requirement_codes": sorted(codes),
                "shared_parent_requirement_codes": shared_codes,
                "relevant_section_unchanged": same,
                "changed_sections": changed_sections,
                "shared_parent_terms": sorted(shared_tokens),
                "shared_parent_term_count": shared_count,
                "candidate_note_issues": sorted(candidate_note_issues),
                "newly_created_note_issues": sorted(newly_created_note_issues),
            }
        )

    summary = {origin: sum(1 for entry in entries if entry["origin"] == origin) for origin in ORIGINS}
    return {
        "classifier": "C1-1",
        "diagnostic_only": True,
        "candidate_acceptance_changed": False,
        "history_changed": False,
        "summary": summary,
        "findings": entries,
        "tracker_unchanged": True,
        "parent_note_issues": sorted(parent_note_issues),
        "candidate_note_issues": sorted(candidate_note_issues),
    }


def section_fingerprint(text: str) -> str:
    return hashlib.sha256(str(text or "").encode("utf-8")).hexdigest()


def verify_section_unchanged(
    parent_document: Mapping[str, Any],
    candidate_document: Mapping[str, Any],
    *,
    clause_number: str,
    segment_start: str = "",
    segment_end: str = "",
) -> dict[str, Any]:
    """Prove a clause (or a named sub-clause) is byte-identical in both documents."""
    def extract(document: Mapping[str, Any]) -> str:
        body = str((_clause_map(document).get(str(clause_number)) or {}).get("body") or "")
        if segment_start:
            begin = body.find(segment_start)
            if begin < 0:
                return ""
            finish = body.find(segment_end, begin + len(segment_start)) if segment_end else -1
            return body[begin:finish] if finish >= 0 else body[begin:]
        return body

    parent_text = extract(parent_document)
    candidate_text = extract(candidate_document)
    return {
        "clause": str(clause_number),
        "segment_start": segment_start,
        "segment_end": segment_end,
        "identical": bool(parent_text) and parent_text == candidate_text,
        "parent_sha256": section_fingerprint(parent_text),
        "candidate_sha256": section_fingerprint(candidate_text),
        "parent_characters": len(parent_text),
        "candidate_characters": len(candidate_text),
    }


__all__ = [
    "INTRODUCED_REGRESSION",
    "NEWLY_DETECTED_EXISTING_DEFECT",
    "ORIGINS",
    "PERSISTING_DEFECT",
    "classify_finding_origins",
    "verify_section_unchanged",
]
