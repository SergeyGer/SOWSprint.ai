"""Phase 5.19 addendum B28: owner-decision application-history consistency.

The historical Revision 8 candidate (document SHA-256 ``58982c82...``) carries an
off-by-one in the B10-B12 history: it says those owner decisions were first applied in
Revision 4.  The Phase 5.15 owner-decision record and the Phase 5.15 report confirm that
B10-B12 were first applied in **Revision 5** (user-facing, 1-based numbering).  The
historical candidate and the audits of it are frozen and are deliberately not modified.

This module is the deterministic B28 checker and the pure correction transform.  It is
offline: no model, network, store, audit-trail or rendered-artifact write happens here.
"""

from __future__ import annotations

import copy
import re
from typing import Any

B28_FINDING_ID = "B28"

#: The single B10-B12 history sentence that is wrong in the historical Revision 8.
B28_B10_B12_STALE_SENTENCE = "B10 to B12 were first applied in Revision 4"
B28_B10_B12_CORRECTED_SENTENCE = "B10 to B12 were first applied in Revision 5"

#: First application uses the user-facing, 1-based revision number.
EXPECTED_FIRST_APPLIED_REVISION: dict[str, int] = {
    "B7 to B9": 3,
    "B10 to B12": 5,
    "B13 to B18": 6,
    "B19 to B25": 7,
    "CF-01 and CF-02": 8,
}

#: B1-B6 are not represented in the Revision 8 candidate or Schedule 2 history.  If a
#: historical group is introduced later it must be checked against an owner authority
#: rather than silently accepted by this checker.
B1_B6_HISTORICAL_GROUPS = ("B1 to B6", "B1-B6", "B1–B6")

EXPECTED_REVISION_NUMBER = 8
EXPECTED_REVISION_INDEX = 7
EXPECTED_REVISION_LABEL = "Revision 8"

_GROUP = r"(B[0-9]+\s+to\s+B[0-9]+|CF-01\s+and\s+CF-02)"
# "… were/are first applied in Revision N" and the longer Clause 7 sentence
# "Phase 5.15A owner decisions B10 to B12 are recorded … and first applied in Revision N".
_HISTORY_PATTERN = re.compile(
    _GROUP + r"[^.;]{0,320}?first\s+applied\s+in\s+Revision\s+([0-9]+)"
)
_STRUCTURED_HISTORY_TEXT = re.compile(r"Revision ([0-9]+)")


def _normalise_group(value: Any) -> str:
    text = " ".join(str(value or "").split())
    return text.replace("–", " to ").replace("—", " to ")


def _expected_group_for(label: str) -> str | None:
    normalised = _normalise_group(label)
    for group in EXPECTED_FIRST_APPLIED_REVISION:
        if _normalise_group(group) == normalised:
            return group
    return None


def _iter_strings(value: Any, path: str = "") -> list[tuple[str, str]]:
    """Return every string leaf with a stable JSON-pointer-like path."""
    found: list[tuple[str, str]] = []
    if isinstance(value, dict):
        for key in sorted(value):
            found.extend(_iter_strings(value[key], f"{path}/{key}"))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found.extend(_iter_strings(item, f"{path}[{index}]"))
    elif isinstance(value, str):
        found.append((path, value))
    return found


def _clause_body(document: dict[str, Any], number: str) -> str:
    for clause in document.get("clauses") or []:
        if str(clause.get("number")) == str(number):
            return str(clause.get("body") or "")
    return ""


def _schedule_2(document: dict[str, Any]) -> dict[str, Any]:
    for schedule in document.get("schedules") or []:
        if str(schedule.get("schedule")) == "2":
            return schedule
    return {}


def _scan_history_claims(text: str) -> list[dict[str, Any]]:
    claims: list[dict[str, Any]] = []
    for match in _HISTORY_PATTERN.finditer(text):
        claims.append(
            {
                "group": _normalise_group(match.group(1)),
                "revision": int(match.group(2)),
                "sentence": match.group(0),
            }
        )
    return claims


def _numbering_findings(
    document: dict[str, Any],
    artifact: dict[str, Any] | None,
    *,
    expected_number: int | None = None,
    expected_index: int | None = None,
    expected_label: str | None = None,
) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    number = document.get("revision_number")
    index = document.get("revision_index")
    label = str(document.get("revision_label") or "")
    legacy = document.get("revision")
    expected_number = (
        EXPECTED_REVISION_NUMBER if expected_number is None else int(expected_number)
    )
    expected_index = (
        EXPECTED_REVISION_INDEX
        if expected_index is None
        else int(expected_index)
    )
    expected_label_value = (
        EXPECTED_REVISION_LABEL if expected_label is None else str(expected_label)
    )

    def add(code: str, message: str, expected: Any, observed: Any) -> None:
        findings.append(
            {
                "code": code,
                "surface": "revision_numbering",
                "group": "revision",
                "message": message,
                "expected": expected,
                "observed": observed,
            }
        )

    if number != expected_number:
        add(
            "REVISION_NUMBER_MISMATCH",
            f"user-facing revision_number must be {expected_number}",
            expected_number,
            number,
        )
    if index != expected_index:
        add(
            "REVISION_INDEX_MISMATCH",
            "0-based revision_index must be revision_number - 1",
            expected_index,
            index,
        )
    if label != expected_label_value:
        add(
            "REVISION_LABEL_MISMATCH",
            f"revision_label must be the user-facing {expected_label_value}",
            expected_label_value,
            label,
        )
    if legacy != index:
        add(
            "LEGACY_REVISION_FIELD_MISMATCH",
            "legacy revision field must agree with revision_index",
            index,
            legacy,
        )
    if isinstance(number, int) and legacy is not None and legacy != number - 1:
        add(
            "OFF_BY_ONE_REVISION_FIELD",
            "legacy revision field is off by one relative to revision_number",
            number - 1,
            legacy,
        )
    label_match = re.fullmatch(r"Revision ([0-9]+)", label)
    if label_match and number != int(label_match.group(1)):
        add(
            "REVISION_LABEL_NUMBER_MISMATCH",
            "revision_label number must equal revision_number",
            int(label_match.group(1)),
            number,
        )

    traceability = _schedule_2(document).get("revision_traceability") or {}
    if traceability.get("current_revision_index") != expected_index:
        add(
            "TRACEABILITY_CURRENT_INDEX_MISMATCH",
            f"Schedule 2 current_revision_index must be {expected_index}",
            expected_index,
            traceability.get("current_revision_index"),
        )
    if traceability.get("current_revision_number") != expected_number:
        add(
            "TRACEABILITY_CURRENT_NUMBER_MISMATCH",
            f"Schedule 2 current_revision_number must be {expected_number}",
            expected_number,
            traceability.get("current_revision_number"),
        )
    if traceability.get("current_revision_label") != expected_label_value:
        add(
            "TRACEABILITY_CURRENT_LABEL_MISMATCH",
            f"Schedule 2 current_revision_label must be {expected_label_value}",
            expected_label_value,
            traceability.get("current_revision_label"),
        )
    if traceability.get("user_facing_numbering") != "1-based":
        add(
            "USER_FACING_NUMBERING_MISMATCH",
            "Schedule 2 must declare 1-based user-facing numbering",
            "1-based",
            traceability.get("user_facing_numbering"),
        )
    if traceability.get("internal_index") != "0-based for backward compatibility":
        add(
            "INTERNAL_INDEX_CONTRACT_MISMATCH",
            "Schedule 2 must declare the 0-based internal-index contract",
            "0-based for backward compatibility",
            traceability.get("internal_index"),
        )

    if artifact is not None:
        for key, expected in (
            ("revision_number", expected_number),
            ("revision_index", expected_index),
            ("revision_label", expected_label_value),
            ("record_revision", expected_number),
            ("document_revision_field", expected_index),
        ):
            if artifact.get(key) != expected:
                add(
                    "ARTIFACT_REVISION_FIELD_MISMATCH",
                    f"artifact {key} must equal the expected revised field",
                    expected,
                    artifact.get(key),
                )
    return findings


def check_b28_history(
    document: dict[str, Any],
    *,
    artifact: dict[str, Any] | None = None,
    pdf_text: str | None = None,
    word_text: str | None = None,
    evidence_text: str | None = None,
    extra_texts: dict[str, str] | None = None,
    expected_number: int | None = None,
    expected_index: int | None = None,
    expected_label: str | None = None,
) -> dict[str, Any]:
    """Check the exact first-application history across every represented surface.

    Every surface that states a first application must use the expected user-facing
    revision.  The structured Schedule 2 history is the authority for the table; the
    document text, rendered PDF/Word text and evidence must agree with it.
    """
    findings: list[dict[str, Any]] = []
    observed: dict[str, dict[str, list[dict[str, Any]]]] = {}

    def finding(
        code: str,
        surface: str,
        group: str,
        message: str,
        expected: Any,
        observed_value: Any,
    ) -> None:
        findings.append(
            {
                "code": code,
                "surface": surface,
                "group": group,
                "message": message,
                "expected": expected,
                "observed": observed_value,
            }
        )

    traceability = _schedule_2(document).get("revision_traceability") or {}
    structured_entries = traceability.get("decision_application_history") or []
    structured: dict[str, int] = {}
    structured_surface_path = "/document/schedules[1]/revision_traceability"
    for index, entry in enumerate(structured_entries):
        label = _normalise_group(entry.get("decision_group"))
        raw = str(entry.get("first_applied_revision") or "")
        match = _STRUCTURED_HISTORY_TEXT.fullmatch(raw)
        entry_path = f"{structured_surface_path}/decision_application_history[{index}]"
        if not match:
            finding(
                "INVALID_STRUCTURED_REVISION",
                entry_path,
                label,
                "first_applied_revision must be 'Revision N'",
                "Revision N",
                raw,
            )
            continue
        revision = int(match.group(1))
        if label in structured:
            finding(
                "DUPLICATE_STRUCTURED_GROUP",
                entry_path,
                label,
                "decision group appears more than once in Schedule 2 history",
                "one entry",
                "duplicate",
            )
        structured[label] = revision
        observed.setdefault(label, {}).setdefault(entry_path, []).append(
            {"revision": revision, "structured": True}
        )
        expected = EXPECTED_FIRST_APPLIED_REVISION.get(label)
        if expected is None:
            finding(
                "UNVERIFIED_HISTORICAL_GROUP",
                entry_path,
                label,
                "decision group has no B28 owner authority",
                "known authority",
                label,
            )
        elif revision != expected:
            finding(
                "WRONG_FIRST_APPLIED_REVISION",
                entry_path,
                label,
                "structured history uses the wrong user-facing revision",
                expected,
                revision,
            )
    for group, expected in EXPECTED_FIRST_APPLIED_REVISION.items():
        if group not in structured:
            finding(
                "MISSING_STRUCTURED_GROUP",
                structured_surface_path,
                group,
                "decision group is missing from Schedule 2 history",
                expected,
                "missing",
            )

    # The rendered Schedule 2 JSON text is also a user-facing surface.
    schedule_2_text = ""
    for path, text in _iter_strings(_schedule_2(document)):
        if path.endswith("/decision_application_history"):
            schedule_2_text += text + "\n"

    required_surfaces = {
        "/assumptions_and_dependencies": "assumptions_and_dependencies",
        "/change_control": "change_control",
        "/clauses[6]/body": "clause_7",
    }
    all_surfaces: dict[str, str] = {}
    for path, text in _iter_strings(document):
        all_surfaces[path] = text
    all_surfaces["/document/schedules[1] (serialized)"] = schedule_2_text
    for path, text in all_surfaces.items():
        for claim in _scan_history_claims(text):
            group = claim["group"]
            observed.setdefault(group, {}).setdefault(path, []).append(
                {
                    "revision": claim["revision"],
                    "sentence": claim["sentence"],
                    "structured": False,
                }
            )
            expected = EXPECTED_FIRST_APPLIED_REVISION.get(group)
            if expected is None:
                finding(
                    "UNVERIFIED_HISTORICAL_GROUP",
                    path,
                    group,
                    "decision group has no B28 owner authority",
                    "known authority",
                    group,
                )
            elif claim["revision"] != expected:
                finding(
                    "WRONG_FIRST_APPLIED_REVISION",
                    path,
                    group,
                    "document text uses the wrong user-facing first-applied revision",
                    expected,
                    claim["revision"],
                )
    def _surface_matches(path: str, prefix: str) -> bool:
        return path == prefix or path.startswith(prefix + "[")

    for surface_path, label in required_surfaces.items():
        groups_in_surface = {
            group
            for group, entries in observed.items()
            for path in entries
            if _surface_matches(path, surface_path)
            and any(not item.get("structured") for item in entries[path])
        }
        if label == "clause_7" and not _clause_body(document, "7"):
            finding(
                "MISSING_CLAUSE_7",
                surface_path,
                "revision history",
                "Clause 7 body is missing",
                "Clause 7 history",
                "missing",
            )
        for group, expected in EXPECTED_FIRST_APPLIED_REVISION.items():
            if group not in groups_in_surface:
                finding(
                    "MISSING_SURFACE_HISTORY",
                    surface_path,
                    group,
                    f"{label} does not state the first application of {group}",
                    expected,
                    "missing",
                )

    # Clause 7 and the document-level change_control field must stay synchronised.
    if _clause_body(document, "7") != str(document.get("change_control") or ""):
        finding(
            "CLAUSE_7_CHANGE_CONTROL_MISMATCH",
            "/document/clauses[6]/body",
            "revision history",
            "Clause 7 body must equal document.change_control",
            "identical",
            "different",
        )

    # Compliance notes are checked as a surface too.  They need not repeat every group,
    # but any represented history claim must be correct (handled by the scan above).
    compliance = document.get("compliance_notes") or []
    compliance_claims = _scan_history_claims("\n".join(str(item) for item in compliance))
    for claim in compliance_claims:
        expected = EXPECTED_FIRST_APPLIED_REVISION.get(claim["group"])
        if expected is not None and claim["revision"] != expected:
            finding(
                "WRONG_COMPLIANCE_NOTE_HISTORY",
                "/document/compliance_notes",
                claim["group"],
                "compliance notes use the wrong first-applied revision",
                expected,
                claim["revision"],
            )

    # The B1-B6 historical groups are not represented in this candidate.  Record that
    # explicitly so a future representation is not mistaken for a checked group.
    combined_document_text = "\n".join(text for _path, text in all_surfaces.items())
    historical_groups_present = [
        group for group in B1_B6_HISTORICAL_GROUPS if group in combined_document_text
    ]

    # Surface-specific rendered / evidence checks.
    for surface, text in (
        ("pdf_text", pdf_text),
        ("word_text", word_text),
        ("evidence_text", evidence_text),
    ):
        if text is None:
            continue
        claims = _scan_history_claims(text)
        for claim in claims:
            group = claim["group"]
            expected = EXPECTED_FIRST_APPLIED_REVISION.get(group)
            if expected is not None and claim["revision"] != expected:
                finding(
                    "WRONG_RENDERED_HISTORY",
                    surface,
                    group,
                    f"{surface} uses the wrong first-applied revision",
                    expected,
                    claim["revision"],
                )
        represented = {claim["group"] for claim in claims}
        for group, expected in EXPECTED_FIRST_APPLIED_REVISION.items():
            if group not in represented:
                finding(
                    "MISSING_RENDERED_HISTORY",
                    surface,
                    group,
                    f"{surface} does not state the first application of {group}",
                    expected,
                    "missing",
                )
    if extra_texts:
        for surface, text in sorted(extra_texts.items()):
            for claim in _scan_history_claims(text):
                group = claim["group"]
                expected = EXPECTED_FIRST_APPLIED_REVISION.get(group)
                if expected is not None and claim["revision"] != expected:
                    finding(
                        "WRONG_AUXILIARY_HISTORY",
                        surface,
                        group,
                        f"{surface} uses the wrong first-applied revision",
                        expected,
                        claim["revision"],
                    )

    findings.extend(
        _numbering_findings(
            document,
            artifact,
            expected_number=expected_number,
            expected_index=expected_index,
            expected_label=expected_label,
        )
    )

    # Stable ordering for deterministic artifacts.
    findings.sort(key=lambda item: (item["code"], item["surface"], item["group"], item["message"]))
    return {
        "finding_id": B28_FINDING_ID,
        "ok": not findings,
        "expected_first_applied_revisions": {
            group: f"Revision {number}"
            for group, number in EXPECTED_FIRST_APPLIED_REVISION.items()
        },
        "expected_first_applied_revision_numbers": dict(EXPECTED_FIRST_APPLIED_REVISION),
        "structured_history": structured,
        "observed_claims": observed,
        "historical_groups_represented": historical_groups_present,
        "b1_b6_represented": bool(historical_groups_present),
        "checked_surfaces": sorted(
            [
                "schedule_2_structured_history",
                "document_text",
                "clause_7",
                "assumptions_and_dependencies",
                "change_control",
                "compliance_notes",
                "revision_numbering",
            ]
            + (["pdf_text"] if pdf_text is not None else [])
            + (["word_text"] if word_text is not None else [])
            + (["evidence_text"] if evidence_text is not None else [])
            + (sorted(extra_texts) if extra_texts else [])
        ),
        "findings": findings,
        "finding_count": len(findings),
    }


def correct_document(document: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Return the B28-corrected document and the exact semantic change list.

    Only the four represented history sites are changed.  Clause 7 is replaced from the
    corrected ``change_control`` so the two user-facing surfaces cannot drift.
    """
    corrected = copy.deepcopy(document)
    changes: list[dict[str, Any]] = []

    def replace_once(path: str, before: str, after: str, *, occurrences: int = 1) -> None:
        actual = corrected_text.count(before)
        if actual != occurrences:
            raise ValueError(
                f"{path}: expected {occurrences} occurrence(s) of {before!r}, found {actual}"
            )
        changes.append(
            {
                "path": path,
                "old": before,
                "new": after,
                "occurrences": occurrences,
            }
        )

    assumptions = corrected.get("assumptions_and_dependencies") or []
    index = next(
        (
            i
            for i, item in enumerate(assumptions)
            if B28_B10_B12_STALE_SENTENCE in str(item)
        ),
        None,
    )
    if index is None:
        raise ValueError("assumptions_and_dependencies: B10-B12 history sentence not found")
    corrected_text = str(assumptions[index])
    replace_once(
        f"/document/assumptions_and_dependencies[{index}]",
        B28_B10_B12_STALE_SENTENCE,
        B28_B10_B12_CORRECTED_SENTENCE,
    )
    assumptions[index] = corrected_text.replace(
        B28_B10_B12_STALE_SENTENCE, B28_B10_B12_CORRECTED_SENTENCE
    )

    change_control = str(corrected.get("change_control") or "")
    corrected_text = change_control
    # Site 1: "Phase 5.15A owner decisions B10 to B12 are recorded ... and first applied in Revision 4".
    replace_once(
        "/document/change_control (owner-decision record clause)",
        "Phase 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A "
        "owner-decision record and first applied in Revision 4",
        "Phase 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A "
        "owner-decision record and first applied in Revision 5",
    )
    # Site 2: "B10 to B12 were first applied in Revision 4 and persist ...".
    replace_once(
        "/document/change_control (history sentence)",
        B28_B10_B12_STALE_SENTENCE,
        B28_B10_B12_CORRECTED_SENTENCE,
    )
    change_control = change_control.replace(
        "Phase 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A "
        "owner-decision record and first applied in Revision 4",
        "Phase 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A "
        "owner-decision record and first applied in Revision 5",
    ).replace(B28_B10_B12_STALE_SENTENCE, B28_B10_B12_CORRECTED_SENTENCE)
    corrected["change_control"] = change_control

    old_clause_7 = _clause_body(corrected, "7")
    if old_clause_7 != str(corrected.get("change_control") or "") and old_clause_7 != str(
        document.get("change_control") or ""
    ):
        raise ValueError("Clause 7 does not match the historical change_control text")
    for clause in corrected.get("clauses") or []:
        if str(clause.get("number")) == "7":
            if str(clause.get("body") or "") != str(document.get("change_control") or ""):
                raise ValueError("Clause 7 body differs from the historical change_control")
            clause["body"] = change_control
            changes.append(
                {
                    "path": "/document/clauses[6]/body",
                    "old": "B10 to B12 first applied in Revision 4 (two occurrences)",
                    "new": "B10 to B12 first applied in Revision 5 (two occurrences)",
                    "occurrences": 2,
                }
            )
            break
    else:
        raise ValueError("Clause 7 not found")

    schedule_2 = _schedule_2(corrected)
    traceability = schedule_2.get("revision_traceability") or {}
    history_index = next(
        (
            i
            for i, item in enumerate(traceability.get("decision_application_history") or [])
            if _normalise_group(item.get("decision_group")) == "B10 to B12"
        ),
        None,
    )
    if history_index is None:
        raise ValueError("Schedule 2 B10-B12 history entry not found")
    entry = traceability["decision_application_history"][history_index]
    if entry.get("first_applied_revision") != "Revision 4":
        raise ValueError("Schedule 2 B10-B12 history is not the historical Revision 4 value")
    entry["first_applied_revision"] = "Revision 5"
    changes.append(
        {
            "path": (
                "/document/schedules[1]/revision_traceability/"
                f"decision_application_history[{history_index}]/first_applied_revision"
            ),
            "old": "Revision 4",
            "new": "Revision 5",
            "occurrences": 1,
        }
    )

    if B28_B10_B12_STALE_SENTENCE in str(corrected):
        raise ValueError("B28 correction left the stale B10-B12 sentence in the document")
    return corrected, changes


def correct_evidence_text(text: str) -> tuple[str, int]:
    """Correct the B10-B12 history in the rendered synthetic evidence block."""
    occurrences = text.count(B28_B10_B12_STALE_SENTENCE)
    if occurrences == 0:
        raise ValueError("evidence text has no stale B10-B12 history sentence")
    return text.replace(B28_B10_B12_STALE_SENTENCE, B28_B10_B12_CORRECTED_SENTENCE), occurrences


def correct_semantic_matrix(matrix: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Return a corrected semantic-support matrix copy and the replacement list."""
    corrected = copy.deepcopy(matrix)
    replacements: list[dict[str, Any]] = []
    changed = 0

    def walk(value: Any, path: str) -> Any:
        nonlocal changed
        if isinstance(value, dict):
            return {key: walk(item, f"{path}/{key}") for key, item in value.items()}
        if isinstance(value, list):
            return [walk(item, f"{path}[{index}]") for index, item in enumerate(value)]
        if isinstance(value, str) and B28_B10_B12_STALE_SENTENCE in value:
            count = value.count(B28_B10_B12_STALE_SENTENCE)
            changed += count
            replacements.append(
                {
                    "path": path,
                    "old": B28_B10_B12_STALE_SENTENCE,
                    "new": B28_B10_B12_CORRECTED_SENTENCE,
                    "occurrences": count,
                }
            )
            return value.replace(
                B28_B10_B12_STALE_SENTENCE, B28_B10_B12_CORRECTED_SENTENCE
            )
        return value

    result = walk(corrected, "/")
    if changed == 0:
        raise ValueError("semantic-support matrix has no stale B10-B12 history claim")
    return result, replacements
