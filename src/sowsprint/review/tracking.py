"""Reliable finding tracking across revisions (AI-REPAIR-01 Phase 4, P1).

A finding that was reworded, renumbered or moved to another section must not be counted as resolved. The tracker
matches findings conservatively (exact key, normalised key, then description-token overlap with location awareness),
assigns one of seven outcomes per finding, and reports plausible renames as persisting/uncertain rather than resolved.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

RESOLVED = "Resolved"
PERSISTING = "Persisting"
PARTIALLY_RESOLVED = "Partially resolved"
REINTRODUCED = "Reintroduced"
NEW = "New"
REQUIRES_CLARIFICATION = "Requires clarification"
UNCERTAIN = "Uncertain"
STATUSES = (RESOLVED, PERSISTING, PARTIALLY_RESOLVED, REINTRODUCED, NEW, REQUIRES_CLARIFICATION, UNCERTAIN)

_WORD = re.compile(r"[a-z]{4,}")
_STOP = frozenset({
    "that", "this", "with", "from", "have", "must", "shall", "does", "not", "are", "was", "were", "been", "being",
    "will", "would", "should", "could", "into", "than", "then", "them", "they", "their", "there", "where", "which",
    "when", "what", "also", "such", "only", "more", "most", "some", "other", "clause", "clauses", "document",
    "section", "paragraph", "statement", "agreement", "contract", "explicitly", "clearly", "properly",
})
_CLARIFY_WORDS = ("commercial", "price", "pricing", "fee", "fees", "budget", "payment terms", "customer decision",
                  "client decision", "organisational data", "organizational data", "company name", "legal entity",
                  "requisites", "customer data", "client data", "contradiction", "contradictory", "unresolved decision")


def _tokens(text: str) -> set[str]:
    return {w for w in _WORD.findall(str(text or "").lower()) if w not in _STOP}


def _norm_location(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z ]+", " ", str(text or "").lower())).strip()


def _key(finding: dict) -> str:
    return f"{str(finding.get('location') or '').strip()} :: {str(finding.get('description') or '').strip()}"


def _similarity(a: dict, b: dict) -> float:
    ta, tb = _tokens(a.get("description")), _tokens(b.get("description"))
    if not ta or not tb:
        return 0.0
    # Jaccard-style overlap: a short generic description must not match a different short description just because
    # they share a couple of words; a genuine re-description still shares most of the longer description.
    overlap = len(ta & tb) / max(len(ta), len(tb))
    loc_a, loc_b = _norm_location(a.get("location")), _norm_location(b.get("location"))
    # A changed clause number is allowed, but the description must then carry more of the match.
    if loc_a != loc_b:
        overlap *= 0.85
    if overlap >= 0.75:
        return 1.0
    return overlap


def _is_clarification(finding: dict) -> bool:
    text = f"{finding.get('category', '')} {finding.get('description', '')} {finding.get('recommendation', '')}".lower()
    return any(word in text for word in _CLARIFY_WORDS)


@dataclass(frozen=True)
class FindingOutcome:
    finding: dict
    status: str
    matched_key: str = ""
    confidence: float = 0.0
    reason: str = ""


def _match(finding: dict, pool: list[dict], threshold: float = 0.4) -> tuple[dict | None, float]:
    best, best_score = None, 0.0
    for other in pool:
        if _key(other) == _key(finding):
            return other, 1.0
        score = _similarity(finding, other)
        if score > best_score:
            best, best_score = other, score
    return (best, best_score) if best_score >= threshold else (None, best_score)


def track_transition(previous: list[dict], current: list[dict], earlier: list[dict] | None = None) -> list[FindingOutcome]:
    """Assign an outcome to every finding in ``current`` and to every unmatched finding in ``previous``.

    ``earlier`` contains findings from revisions before ``previous`` (used to detect reintroduction).
    """
    earlier = earlier or []
    outcomes: list[FindingOutcome] = []
    matched_prev: set[str] = set()
    for finding in current:
        match, score = _match(finding, previous)
        if match is not None:
            matched_prev.add(_key(match))
            if _is_clarification(finding):
                status = REQUIRES_CLARIFICATION
                reason = "the defect needs customer data or a decision; a human must clarify"
            elif score >= 1.0:
                status = PERSISTING
                reason = "same defect as in the previous revision"
            else:
                status = PARTIALLY_RESOLVED if score >= 0.75 else PERSISTING
                reason = "wording, clause number or section changed but the defect is still the same issue"
            outcomes.append(FindingOutcome(finding, status, _key(match), score, reason))
            continue
        old_match, old_score = _match(finding, earlier)
        if old_match is not None:
            outcomes.append(FindingOutcome(finding, REINTRODUCED, _key(old_match), old_score,
                                           "the defect was reported in an earlier revision, absent in the previous one"))
            continue
        # A new-looking finding that still shares substantial description tokens with a previous one is not new and
        # must not let the previous finding count as resolved.
        loose, loose_score = _match(finding, previous, threshold=0.25)
        if loose is not None:
            outcomes.append(FindingOutcome(finding, UNCERTAIN, _key(loose), loose_score,
                                           "possible re-description of an earlier defect; needs human review"))
            matched_prev.add(_key(loose))
            continue
        status = REQUIRES_CLARIFICATION if _is_clarification(finding) else NEW
        reason = ("the defect needs customer data or a decision; a human must clarify"
                  if status == REQUIRES_CLARIFICATION else "no matching defect in the previous revision")
        outcomes.append(FindingOutcome(finding, status, "", 0.0, reason))

    current_tokens = [_tokens(f.get("description")) for f in current]
    for old in previous:
        key = _key(old)
        if key in matched_prev:
            continue
        old_tokens = _tokens(old.get("description"))
        possible = any(
            old_tokens and tokens and len(old_tokens & tokens) / min(len(old_tokens), len(tokens)) >= 0.3
            for tokens in current_tokens
        )
        if possible:
            outcomes.append(FindingOutcome(old, UNCERTAIN, key, 0.0,
                                           "not found verbatim, but a current finding may re-describe it"))
        else:
            outcomes.append(FindingOutcome(old, RESOLVED, key, 1.0,
                                           "absent from the current revision and no plausible re-description"))
    return outcomes


def reappears_after_resolution(history: list[list[dict]], earlier: list[dict], current: list[dict]) -> list[dict]:
    """Findings previously absent and now present again, reported as Reintroduced by track_transition."""
    outcomes = track_transition(history[-1] if history else [], current, earlier=earlier)
    return [o.finding for o in outcomes if o.status == REINTRODUCED]
