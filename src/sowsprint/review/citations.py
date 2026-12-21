"""Evidence-grounded citation repair (AI-REPAIR-01 Phase 3, P1).

A clause is grounded only when its citations point at sources that were actually retrieved and whose text supports
the clause. This module parses the retrieval evidence block, finds clauses without supporting citations, validates
structured citation edits against the real sources (including a content-overlap check, so formal bare references are
refused), applies them and recomputes grounding. Grounding rules themselves are unchanged.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass

from ..models import _NON_SUBSTANTIVE_MARKERS

_EVIDENCE_HEAD = re.compile(r"^\[(\d+)\]\s+(.*?)\s+\(jurisdiction=[^)]*\)\s+id=(\S+)\s*$", re.MULTILINE)
_WORD = re.compile(r"[a-z0-9]{4,}")


def parse_evidence(evidence: str) -> dict[str, str]:
    """Map each retrieved source id to its rendered block (heading + text) as the model saw it."""
    blocks: dict[str, str] = {}
    matches = list(_EVIDENCE_HEAD.finditer(evidence or ""))
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(evidence)
        blocks[match.group(3)] = evidence[match.start():end].strip()
    return blocks


def _substantive(clause: dict) -> bool:
    heading = str(clause.get("heading") or "").strip().casefold()
    return not any(marker in heading for marker in _NON_SUBSTANTIVE_MARKERS)


def grounding_ratio(sow: dict) -> float:
    """Same arithmetic as models.compute_grounding: grounded substantive clauses over all substantive clauses."""
    known = {str(i) for i in (sow.get("retrieved_evidence_ids") or [])}
    considered = grounded = 0
    for clause in sow.get("clauses") or []:
        if not _substantive(clause):
            continue
        considered += 1
        citations = [str(c) for c in (clause.get("citations") or [])]
        if citations and all(c in known for c in citations):
            grounded += 1
    return grounded / considered if considered else 0.0


def ungrounded_clauses(sow: dict) -> list[str]:
    """Clause numbers whose citations are absent or name a source outside the retrieved ids."""
    known = {str(i) for i in (sow.get("retrieved_evidence_ids") or [])}
    gaps: list[str] = []
    for clause in sow.get("clauses") or []:
        if not _substantive(clause):
            continue
        citations = [str(c) for c in (clause.get("citations") or [])]
        if not citations or any(c not in known for c in citations):
            gaps.append(str(clause.get("number")))
    return gaps


@dataclass(frozen=True)
class CitationEdit:
    finding_id: str
    target_clause_id: str
    claim_text: str
    source_ids: tuple[str, ...]
    support_text: str
    required_correction: str = "add supporting citations"


@dataclass(frozen=True)
class CitationVerdict:
    edit: CitationEdit
    verified: bool
    reason: str


def _content_words(text: str) -> set[str]:
    return set(_WORD.findall((text or "").lower()))


def validate_citation_edit(sow: dict, edit: CitationEdit, sources: dict[str, str]) -> CitationVerdict:
    """A citation edit is accepted only when every id came from retrieval and the source supports the claim."""
    clauses = {str(c.get("number")): c for c in (sow.get("clauses") or [])}
    if edit.target_clause_id not in clauses:
        return CitationVerdict(edit, False, f"target clause {edit.target_clause_id} does not exist")
    if not edit.source_ids:
        return CitationVerdict(edit, False, "no supporting source was proposed")
    known = {str(i) for i in (sow.get("retrieved_evidence_ids") or [])}
    for source_id in edit.source_ids:
        if source_id not in sources:
            return CitationVerdict(edit, False, f"source {source_id} was not in the retrieved evidence")
        if source_id not in known:
            return CitationVerdict(edit, False, f"source {source_id} is not a retrieved evidence id for this document")
    claim_words = _content_words(edit.claim_text or str(clauses[edit.target_clause_id].get("body") or ""))
    if len(claim_words) < 2:
        return CitationVerdict(edit, False, "the claim has too little substantive text to check support")
    evidence_words: set[str] = set()
    for source_id in edit.source_ids:
        evidence_words |= _content_words(sources[source_id])
    overlap = claim_words & evidence_words
    if not overlap:
        return CitationVerdict(edit, False, "the cited source does not contain the claim's substantive terms")
    if len(overlap) * 2 < len(claim_words) and len(overlap) < 3:
        return CitationVerdict(edit, False, "the cited source only weakly matches the claim")
    return CitationVerdict(edit, True, "source ids retrieved; content overlap confirmed")


@dataclass(frozen=True)
class CitationApplication:
    candidate: dict
    applied: tuple[CitationEdit, ...]
    rejected: tuple[CitationVerdict, ...]
    grounding_before: float
    grounding_after: float
    remaining_gaps: tuple[str, ...]


def apply_citation_edits(sow: dict, edits: list[CitationEdit], evidence: str) -> CitationApplication:
    """Validate and apply structured citation edits; invalid ones are rejected, valid ones kept; grounding recomputed."""
    sources = parse_evidence(evidence)
    candidate = copy.deepcopy(sow)
    clauses = {str(c.get("number")): c for c in (candidate.get("clauses") or [])}
    before = grounding_ratio(sow)
    applied: list[CitationEdit] = []
    rejected: list[CitationVerdict] = []
    for edit in edits:
        verdict = validate_citation_edit(candidate, edit, sources)
        if verdict.verified:
            clauses[edit.target_clause_id]["citations"] = list(edit.source_ids)
            applied.append(edit)
        else:
            rejected.append(verdict)
    after = grounding_ratio(candidate)
    return CitationApplication(
        candidate=candidate,
        applied=tuple(applied),
        rejected=tuple(rejected),
        grounding_before=before,
        grounding_after=after,
        remaining_gaps=tuple(ungrounded_clauses(candidate)),
    )
