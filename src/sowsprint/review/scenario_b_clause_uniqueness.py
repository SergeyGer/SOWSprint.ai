"""Universal numbered-clause uniqueness checks for Scenario B.

The Revision 8/9 lineage inherited duplicated 5.5A paragraphs (and the B24
acceptance-pack sentence) from the historical sync path.  This module provides
the shared detector and the narrow, idempotent Clause 5 normaliser used by the
current (5.20A1) synchroniser and by the offline build.

It is deterministic and offline: no model, network, store or external call.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

TITLE = "5.5A Final deemed acceptance."
B23 = "The repeated-rejection grounds in Clause 5.4 (B23) apply"
B24 = "The M4 acceptance pack and the Final Acceptance Pack carry the same B24 statement."
CF02_POLICY = (
    "Every SOWB-9 integration check uses only local synthetic data and simulation of "
    "integrations. No external call of any kind, including any read-only external call, and "
    "no external write, is permitted. Zero external calls and zero external writes apply to "
    "all validation, acceptance-pack and dry-run activities."
)

_NUMBERED = re.compile(r"(?<![\d.])(\d+\.\d+[A-Z]?)\s+(?=[A-Z])")
_HEADING = re.compile(r"(?<![\d.])(\d+\.\d+[A-Z]?)\s+([A-Z][^.\n]{0,120}\.)")
_SUBPARAGRAPH = re.compile(r"\(([a-z])\)")

FINAL_DEEMED_PARAGRAPH = (
    "5.5A Final deemed acceptance. If the Customer neither issues a written acceptance "
    "certificate nor a written reasoned rejection within the ten-Business-Day Final "
    "Acceptance review period, Final Acceptance is deemed to occur on expiry of that "
    "period. The correction and re-review rules in Clause 5.4 apply to a reasoned "
    "rejection of the Final Acceptance Pack. The repeated-rejection grounds in Clause 5.4 "
    "(B23) apply to individual story acceptance under Clause 5.1A and to a reasoned "
    "rejection of the Final Acceptance Pack. Final Acceptance is the sole trigger for the "
    "30-calendar-day Hypercare period, the 90-calendar-day Warranty and the release of P6."
)

_B24_MARKER = (
    "A pack missing any of these items is not complete, and no review period starts for it."
)


def _flatten(text: str) -> str:
    return " ".join(text.replace("\\n", " ").replace("\\r", " ").split())


def numbered_clause_tokens(text: str) -> list[str]:
    """Return every numbered subclause token in a clause body."""
    return [match.group(1) for match in _NUMBERED.finditer(str(text or ""))]


def heading_signatures(document: dict[str, Any]) -> list[tuple[str, str]]:
    """Return the ordered ``(number, heading)`` signatures of the structured document."""
    signatures: list[tuple[str, str]] = []
    for clause in document.get("clauses") or []:
        body = str(clause.get("body") or "")
        for match in _HEADING.finditer(body):
            signatures.append((match.group(1), match.group(2).strip()))
    return signatures


def check_document_numbering(document: dict[str, Any]) -> dict[str, Any]:
    """Check unique top-level clauses, paragraph numbers, headings and subparagraphs."""
    errors: list[str] = []
    clause_numbers = [str(clause.get("number")) for clause in document.get("clauses") or []]
    schedule_numbers = [
        str(schedule.get("schedule")) for schedule in document.get("schedules") or []
    ]
    clause_duplicates = {
        number: count for number, count in Counter(clause_numbers).items() if count > 1
    }
    schedule_duplicates = {
        number: count for number, count in Counter(schedule_numbers).items() if count > 1
    }
    if clause_duplicates:
        errors.append(f"duplicate top-level clause numbers: {clause_duplicates}")
    if schedule_duplicates:
        errors.append(f"duplicate schedule numbers: {schedule_duplicates}")

    all_tokens: list[str] = []
    signatures: list[tuple[str, str]] = []
    subparagraph_duplicates: dict[str, dict[str, int]] = {}
    for clause in document.get("clauses") or []:
        number = str(clause.get("number"))
        body = str(clause.get("body") or "")
        tokens = numbered_clause_tokens(body)
        # Duplicates within one clause happen when the same number appears twice.
        within = {token: count for token, count in Counter(tokens).items() if count > 1}
        if within:
            errors.append(f"duplicate numbered paragraphs in clause {number}: {within}")
        all_tokens.extend(tokens)
        signatures.extend(
            (match.group(1), match.group(2).strip()) for match in _HEADING.finditer(body)
        )
        # Subparagraph letters must be unique inside each numbered paragraph.
        matches = list(_NUMBERED.finditer(body))
        for index, match in enumerate(matches):
            start = match.start()
            end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
            segment = body[start:end]
            letters = _SUBPARAGRAPH.findall(segment)
            duplicate_letters = {
                letter: count for letter, count in Counter(letters).items() if count > 1
            }
            if duplicate_letters:
                key = f"{number}:{match.group(1)}"
                subparagraph_duplicates[key] = duplicate_letters
                errors.append(
                    f"duplicate subparagraph letters in {key}: {duplicate_letters}"
                )

    token_duplicates = {
        token: count for token, count in Counter(all_tokens).items() if count > 1
    }
    signature_duplicates = {
        f"{number} {title}": count
        for (number, title), count in Counter(signatures).items()
        if count > 1
    }
    if token_duplicates:
        errors.append(f"duplicate numbered paragraph tokens: {token_duplicates}")
    if signature_duplicates:
        errors.append(f"duplicate numbered paragraph headings: {signature_duplicates}")

    return {
        "ok": not errors,
        "errors": errors,
        "checks": {
            "clause_numbers_unique": not clause_duplicates,
            "schedule_numbers_unique": not schedule_duplicates,
            "paragraph_numbers_unique": not token_duplicates,
            "paragraph_headings_unique": not signature_duplicates,
            "subparagraph_letters_unique": not subparagraph_duplicates,
        },
        "clause_numbers": clause_numbers,
        "schedule_numbers": schedule_numbers,
        "numbered_paragraph_count": len(all_tokens),
        "heading_count": len(signatures),
        "duplicates": {
            "clause_numbers": clause_duplicates,
            "schedules": schedule_duplicates,
            "paragraph_numbers": token_duplicates,
            "headings": signature_duplicates,
            "subparagraph_letters": subparagraph_duplicates,
        },
    }


def check_rendered_numbering(
    document: dict[str, Any], text: str, *, label: str = "rendered"
) -> dict[str, Any]:
    """Check that each structured numbered heading appears exactly once in rendered text."""
    flat = _flatten(text)
    signatures = heading_signatures(document)
    findings = []
    for number, title in signatures:
        expected = _flatten(f"{number} {title}")
        count = flat.count(expected)
        if count != 1:
            findings.append(
                {"signature": expected, "occurrences": count, "representation": label}
            )
    return {
        "ok": not findings,
        "representation": label,
        "findings": findings,
        "heading_count": len(signatures),
        "checked_signatures": len(signatures),
    }


def clause_5_counts(text: str) -> dict[str, int]:
    flat = _flatten(text)
    return {
        TITLE: flat.count(TITLE),
        B23: flat.count(B23),
        B24: flat.count(B24),
    }


def _keep_first(text: str, phrase: str) -> str:
    first = text.find(phrase)
    if first < 0:
        return text
    head = text[: first + len(phrase)]
    tail = text[first + len(phrase) :].replace(phrase, "")
    return head + tail


def normalise_clause_5(body: str) -> str:
    """Return Clause 5 with one complete 5.5A, one B24 sentence and one CF02 policy.

    The function is idempotent.  It replaces the repeated 5.5A paragraphs with the
    single approved complete paragraph, keeps the first B24 sentence and removes
    duplicates, and keeps the complete SOWB-9 no-external-calls policy once.
    """
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", str(body or "")) if part.strip()]
    normalised: list[str] = []
    inserted_55a = False
    for paragraph in paragraphs:
        if paragraph.startswith(TITLE):
            if not inserted_55a:
                normalised.append(FINAL_DEEMED_PARAGRAPH)
                inserted_55a = True
            continue
        normalised.append(paragraph)
    if not inserted_55a:
        position = next(
            (index for index, part in enumerate(normalised) if part.startswith("5.6 ")),
            len(normalised),
        )
        normalised.insert(position, FINAL_DEEMED_PARAGRAPH)

    text = "\n\n".join(normalised)
    # Keep exactly one B24 acceptance-pack sentence and one complete CF02 policy.
    text = _keep_first(text, B24)
    if B24 not in text:
        if _B24_MARKER in text:
            text = text.replace(
                _B24_MARKER,
                _B24_MARKER + " " + B24,
                1,
            )
        else:
            text = text.rstrip() + " " + B24
    text = _keep_first(text, CF02_POLICY)
    if CF02_POLICY not in text:
        marker = B24
        if marker in text:
            text = text.replace(marker, marker + " " + CF02_POLICY, 1)
        else:
            text = text.rstrip() + " " + CF02_POLICY
    return "\n\n".join(part.strip() for part in text.split("\n\n") if part.strip())


def clause_5_consistency(text: str) -> dict[str, Any]:
    """Return the exact 5.5A/B23/B24 counts and the required complete wording flags."""
    counts = clause_5_counts(text)
    flat = _flatten(text)
    segment = flat.split(TITLE, 1)[1].split("5.6 Effect of Final Acceptance", 1)[0] if TITLE in flat else ""
    checks = {
        "one_5_5a": counts[TITLE] == 1,
        "one_b23_link": counts[B23] == 1,
        "one_b24_statement": counts[B24] == 1,
        "ten_business_day_review": "ten-Business-Day Final Acceptance review period" in segment,
        "b23_in_5_5a": B23 in segment,
        "re_review_rules": "correction and re-review rules in Clause 5.4" in segment,
        "hypercare_warranty_p6": "the release of P6" in segment
        and "Hypercare" in segment
        and "Warranty" in segment,
        "sowb9_policy_complete": CF02_POLICY in flat,
        "sowb9_read_only_prohibited": "including any read-only external call" in flat,
    }
    return {"ok": all(checks.values()), "checks": checks, "counts": counts}


__all__ = [
    "B23",
    "B24",
    "CF02_POLICY",
    "FINAL_DEEMED_PARAGRAPH",
    "TITLE",
    "check_document_numbering",
    "check_rendered_numbering",
    "clause_5_consistency",
    "clause_5_counts",
    "heading_signatures",
    "normalise_clause_5",
    "numbered_clause_tokens",
]
