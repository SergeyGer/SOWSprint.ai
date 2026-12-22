"""Finding location alignment with the document's clause numbering (Phase 5.1, P1.2).

Audit findings sometimes cite sub-clauses (``13.1``, ``19.1``, ``24.1–24.5``, ``7.1(i)–(j)``) while the SOW uses
top-level clause numbers (``13``, ``19``, ``24``, ``7``). The normaliser maps each referenced number to the clause that
actually exists when its integer base exists; unknown references are left untouched so a real mismatch stays visible.
It is deterministic and never invents a clause number.
"""

from __future__ import annotations

import re

_TOKEN = re.compile(
    r"(?P<a>\d+(?:\.\d+)*)(?P<asuf>\([a-z0-9]+\))?"
    r"(?:\s*[–\-]\s*(?:(?P<b>\d+(?:\.\d+)*)(?P<bsuf>\([a-z0-9]+\))?|(?P<bsuf_only>\([a-z0-9]+\))))?",
    re.IGNORECASE,
)


def _base(token: str, clauses: set[str]) -> str | None:
    if token in clauses:
        return token
    base = token.split(".")[0]
    return base if base in clauses else None


def normalize_location(location: str, clause_numbers: list[str]) -> str:
    """Rewrite sub-clause references to existing top-level clause numbers; unknown numbers stay as written."""
    clauses = {str(n) for n in clause_numbers if str(n).strip()}
    if not clauses:
        return location

    def replace(match: re.Match[str]) -> str:
        a = _base(match.group("a"), clauses)
        b_token = match.group("b")
        if b_token is not None:
            b = _base(b_token, clauses)
            if a is not None and b is not None:
                return a if a == b else f"{a}–{b}"
            if a is not None:
                return a
            if b is not None:
                return b
            return match.group(0)
        if a is None:
            return match.group(0)
        # A single reference with an explicit sub-clause/range suffix collapses to the existing clause.
        return a

    normalized = _TOKEN.sub(replace, location)
    # Collapse adjacent duplicates produced by mapping e.g. "7.1, 7.2" -> "7, 7".
    normalized = re.sub(r"\b(\d+)(?:\s*,\s*\1\b)+", r"\1", normalized)
    return normalized


def normalize_report_locations(report: object, clause_numbers: list[str]) -> int:
    """Normalise every finding location of a critique report in place; returns the number changed."""
    changed = 0
    for finding in getattr(report, "findings", None) or []:
        original = str(getattr(finding, "location", "") or "")
        normalized = normalize_location(original, clause_numbers)
        if normalized != original:
            finding.location = normalized
            changed += 1
    return changed
