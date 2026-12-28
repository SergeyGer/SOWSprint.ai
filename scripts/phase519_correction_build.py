#!/usr/bin/env python3
"""Build the deterministic B28-corrected Revision 8 candidate and its evidence.

Reads the frozen historical Phase 5.18 Revision 8 candidate (document SHA
``58982c82...``) and the frozen Phase 5.18 Word artifact; it never edits either.  The
active scenario-b fixtures that the Phase 5.19 protected baseline locks are also untouched:
the B28 evidence correction is emitted as a separate, hashed overlay/evidence artifact.

Offline only: no model, network, store, audit-trail, Jira/Notion, publication or approval
action happens here.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.review import scenario_b_b28 as b28  # noqa: E402
from sowsprint.review import scenario_b_correction as correction  # noqa: E402
from sowsprint.review import scenario_b_live as sbl  # noqa: E402
from sowsprint.review import scenario_b_rules as rules  # noqa: E402
from sowsprint.review import scenario_b_upgrade as upgrade  # noqa: E402
from sowsprint.review.scenario_b_fixtures import canonical_digest  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"
OLD_CANDIDATE = DOCS / "phase5.18-revision-8-candidate.json"
OLD_PDF = DOCS / "phase5.18-revision-8-candidate.pdf"
OLD_WORD = DOCS / "phase5.18-revision-8-word.docx"
OLD_DOCUMENT_SHA = "58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d"
OLD_FILE_SHA = "67fd8e03aa90a3e1e3955074ef8c67b4c5de0d5fb0ccf323cf9845772fec8fa2"

NEW_CANDIDATE = DOCS / "phase5.19-correction-revision-8-candidate.json"
NEW_PDF = DOCS / "phase5.19-correction-revision-8-candidate.pdf"
NEW_WORD = DOCS / "phase5.19-correction-revision-8-word.docx"
B28_CHECKS = DOCS / "phase5.19-correction-b28-checks.json"
B28_DIFF_JSON = DOCS / "phase5.19-correction-b28-diff.json"
B28_DIFF_MD = DOCS / "phase5.19-correction-b28-diff.md"
CORRECTED_EVIDENCE = DOCS / "phase5.19-correction-evidence.txt"
EVIDENCE_OVERLAY = DOCS / "phase5.19-correction-evidence-overlay.json"
CORRECTED_MATRIX = DOCS / "phase5.19-correction-semantic-support-matrix.json"

FIXED = correction.FIXED_GENERATED_AT


def _read(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: pathlib.Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _write_text(path: pathlib.Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(payload, encoding="utf-8")


def _sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _binding(path: pathlib.Path) -> dict[str, Any]:
    return {"path": str(path.relative_to(ROOT)), "sha256": _sha(path)}


def _clause(document: dict[str, Any], number: str) -> str:
    return next(
        str(clause.get("body") or "")
        for clause in document.get("clauses") or []
        if str(clause.get("number")) == str(number)
    )


def _story_stats(document: dict[str, Any]) -> dict[str, Any]:
    schedule = next(
        item for item in document.get("schedules") or [] if str(item.get("schedule")) == "1"
    )
    stories = []
    for milestone in schedule.get("milestones") or []:
        for epic in milestone.get("epics") or []:
            stories.extend(epic.get("stories") or [])
    return {
        "stories": len(stories),
        "story_points": sum(
            int(story.get("points") or story.get("story_points") or 0) for story in stories
        ),
        "duration_weeks": int(schedule.get("estimated_duration_weeks") or 0),
        "milestones": len(schedule.get("milestones") or []),
        "story_keys": sorted(str(story.get("title") or "").split("—")[0].strip() for story in stories),
    }


def _count(text: str, needle: str) -> int:
    return text.count(needle) if needle else 0


def _md_diff(
    old_artifact: dict[str, Any],
    new_artifact: dict[str, Any],
    leaf_changes: list[dict[str, Any]],
    pdf_diff: str,
    word_diff: str,
) -> str:
    lines = [
        "# Phase 5.19 correction — B28 diff (historical Revision 8 → corrected Revision 8)",
        "",
        f"Generated deterministically at `{FIXED}`. No paid call, audit, approval, publication or",
        "external write was made.",
        "",
        "## Digests",
        "",
        f"- Historical candidate document SHA-256: `{old_artifact['document_sha256']}`",
        f"- Corrected candidate document SHA-256: `{new_artifact['document_sha256']}`",
        f"- Historical candidate JSON file SHA-256: `{_sha(OLD_CANDIDATE)}`",
        f"- Corrected candidate JSON file SHA-256: `{_sha(NEW_CANDIDATE)}`",
        "",
        "## Semantic document changes (only B28 history)",
        "",
    ]
    for change in leaf_changes:
        old_value = str(change["old"])
        new_value = str(change["new"])
        if len(old_value) > 240 or len(new_value) > 240:
            old_text = [
                part
                for part in old_value.split(";")
                if "B10 to B12" in part and "Revision 4" in part
            ]
            new_text = [
                part
                for part in new_value.split(";")
                if "B10 to B12" in part and "Revision 5" in part
            ]
            old_display = " | ".join(text.strip() for text in old_text) or old_value[:200]
            new_display = " | ".join(text.strip() for text in new_text) or new_value[:200]
        else:
            old_display, new_display = old_value, new_value
        lines.extend(
            [
                f"- `{change['path']}`",
                f"  - old: `{old_display}`",
                f"  - new: `{new_display}`",
            ]
        )
    lines.extend(
        [
            "",
            "## Earlier CF-01/CF-02 changes are unchanged",
            "",
            "- Clause 2, 3 and 5 bodies are byte-identical to the historical Revision 8 candidate.",
            "- Acceptance process, compliance notes, Clause 7 CF sentences, Schedule 2 repeated",
            "  rejection / external-call fields and the four B23 grounds are byte-identical.",
            "- The CF-01/CF-02 statement counts and the B23 rule counts are equal before/after.",
            "",
            "## Rendered artifacts",
            "",
            f"- Corrected PDF SHA-256: `{new_artifact['pdf']['sha256']}`",
            f"- Corrected DOCX SHA-256: `{new_artifact['word_surface']['sha256']}`",
            "- The changed lines in the PDF and Word text are shown in the JSON diff artifact.",
            "",
            "## PDF text diff (unified)",
            "",
            "```diff",
            pdf_diff,
            "```",
            "",
            "## Word text diff (unified)",
            "",
            "```diff",
            word_diff,
            "```",
            "",
            "The historical candidate and its PDF/DOCX are read-only inputs and were not modified.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    old_artifact = _read(OLD_CANDIDATE)
    if _sha(OLD_CANDIDATE) != OLD_FILE_SHA:
        raise SystemExit("historical Revision 8 candidate file SHA changed; refusing to correct")
    if old_artifact["document_sha256"] != OLD_DOCUMENT_SHA:
        raise SystemExit("historical Revision 8 document SHA changed; refusing to correct")
    if canonical_digest(old_artifact["document"]) != OLD_DOCUMENT_SHA:
        raise SystemExit("historical Revision 8 canonical digest mismatch")
    if _sha(OLD_PDF) != old_artifact["pdf"]["sha256"]:
        raise SystemExit("historical Revision 8 PDF binding does not match")
    if _sha(OLD_WORD) != old_artifact["word_surface"]["sha256"]:
        raise SystemExit("historical Revision 8 Word binding does not match")

    inputs = sbl.load_live_inputs()

    # Rebuild the historical Revision 8 document in its original generation order from the
    # frozen Revision 7 fixture.  The saved JSON is key-sorted; the historic PDF/DOCX were
    # rendered from insertion order.  Rebuilding keeps the corrected PDF diff limited to
    # the B28 history lines rather than reordering Schedule 2.
    rev7_document = _read(
        ROOT / "tests" / "fixtures" / "phase518_rev7" / "revision-7-candidate.json"
    )["document"]
    ordered_old_document = upgrade.build_scenario_b_revision_8_candidate(
        rev7_document, live_inputs=inputs
    )["document"]
    if canonical_digest(ordered_old_document) != OLD_DOCUMENT_SHA:
        raise SystemExit("ordered rebuild does not reproduce the historical Revision 8 document")
    if ordered_old_document != old_artifact["document"]:
        raise SystemExit("ordered rebuild differs from the frozen historical Revision 8 content")

    active_evidence, _evidence_result, _chunks = sbl.build_evidence(inputs)
    corrected_evidence, evidence_occurrences = b28.correct_evidence_text(active_evidence)
    corrected_matrix, matrix_replacements = b28.correct_semantic_matrix(inputs["semantic_matrix"])
    _write_text(CORRECTED_EVIDENCE, corrected_evidence)
    _write_json(CORRECTED_MATRIX, corrected_matrix)

    active_source_bindings = []
    for relative in (
        "synthetic-sources/SYN-COMMERCIAL-01.md",
        "synthetic-sources/SYN-COMMERCIAL-VARIATION-01.md",
    ):
        active_path = FIXTURES / relative
        active_source_bindings.append(
            {
                **_binding(active_path),
                "stale_occurrences": active_path.read_text(encoding="utf-8").count(
                    b28.B28_B10_B12_STALE_SENTENCE
                ),
                "corrected_after_overlay": active_path.read_text(encoding="utf-8")
                .replace(
                    b28.B28_B10_B12_STALE_SENTENCE,
                    b28.B28_B10_B12_CORRECTED_SENTENCE,
                )
                .count(b28.B28_B10_B12_STALE_SENTENCE),
            }
        )
    overlay = {
        "finding_id": "B28",
        "phase": "5.19-correction",
        "generated_at_utc": FIXED,
        "finding": "B10-B12 first applied revision was stated as Revision 4; authority is Revision 5.",
        "authority": "Phase 5.15 report / Phase 5.15A owner-decision record (user-facing 1-based numbering).",
        "replacement": {
            "old": b28.B28_B10_B12_STALE_SENTENCE,
            "new": b28.B28_B10_B12_CORRECTED_SENTENCE,
        },
        "active_evidence": {
            "sha256": hashlib.sha256(active_evidence.encode("utf-8")).hexdigest(),
            "chars": len(active_evidence),
            "stale_occurrences": evidence_occurrences,
        },
        "corrected_evidence": _binding(CORRECTED_EVIDENCE),
        "active_semantic_support_matrix": {
            **_binding(FIXTURES / "semantic-support-matrix.json"),
            "stale_occurrences": 2,
        },
        "corrected_semantic_support_matrix": {
            **_binding(CORRECTED_MATRIX),
            "replacements": matrix_replacements,
        },
        "active_synthetic_sources": active_source_bindings,
        "historical_inputs_preserved": True,
        "note": (
            "The active Scenario B fixtures are locked by the Phase 5.19 protected baseline and "
            "remain byte-identical. A corrected audit must consume the corrected evidence "
            "artifact; the overlay is the deterministic bridge."
        ),
    }
    _write_json(EVIDENCE_OVERLAY, overlay)

    # Render the corrected candidate and check it against all surfaces.
    build_input = dict(old_artifact)
    build_input["_file_sha256"] = OLD_FILE_SHA
    artifact = correction.make_corrected_artifact(
        build_input,
        pdf_path=NEW_PDF,
        word_path=NEW_WORD,
        base_document=ordered_old_document,
    )
    artifact.pop("_file_sha256", None)
    artifact["correction"]["base_candidate"]["file_sha256"] = OLD_FILE_SHA
    artifact["pdf"]["path"] = str(NEW_PDF.relative_to(ROOT))
    artifact["word_surface"]["path"] = str(NEW_WORD.relative_to(ROOT))
    corrected_word_text = correction.word_text(artifact["document"])
    if correction.word_text(old_artifact["document"]) != correction.read_docx_text(OLD_WORD):
        # The deterministic DOCX writer must reproduce the historical Word delivery text;
        # only the zip timestamps and the B28 history lines differ.
        raise SystemExit("Word builder no longer reproduces the historical Revision 8 text")
    if corrected_word_text != correction.word_text(artifact["document"]):
        raise SystemExit("corrected Word surface text is not deterministic")
    corrected_check = b28.check_b28_history(
        artifact["document"],
        artifact=artifact,
        pdf_text=artifact["pdf"]["text"],
        word_text=corrected_word_text,
        evidence_text=corrected_evidence,
    )
    if not corrected_check["ok"]:
        raise SystemExit(
            "corrected Revision 8 failed the B28 history check: "
            + json.dumps(corrected_check["findings"], ensure_ascii=False)
        )
    summary = {
        "finding_id": "B28",
        "ok": corrected_check["ok"],
        "finding_count": corrected_check["finding_count"],
        "expected_first_applied_revisions": corrected_check[
            "expected_first_applied_revisions"
        ],
        "checked_surfaces": corrected_check["checked_surfaces"],
        "artifact": str(B28_CHECKS.relative_to(ROOT)),
    }
    artifact["validation"]["phase519_b28"] = summary
    _write_json(NEW_CANDIDATE, artifact)

    old_word_text = correction.read_docx_text(OLD_WORD)
    old_check = b28.check_b28_history(
        old_artifact["document"],
        artifact=old_artifact,
        pdf_text=old_artifact["pdf"]["text"],
        word_text=old_word_text,
        evidence_text=active_evidence,
    )
    active_evidence_check = b28.check_b28_history(
        artifact["document"],
        artifact=artifact,
        evidence_text=active_evidence,
    )
    corrected_evidence_check = b28.check_b28_history(
        artifact["document"],
        artifact=artifact,
        evidence_text=corrected_evidence,
    )
    if old_check["ok"] is not False:
        raise SystemExit("B28 checker unexpectedly passed the historical Revision 8 candidate")
    if active_evidence_check["ok"] is not False:
        raise SystemExit("B28 checker unexpectedly passed the stale active evidence")
    if not corrected_evidence_check["ok"]:
        raise SystemExit("B28 checker failed corrected evidence")

    history_table = [
        {
            "decision_group": "B7 to B9",
            "first_applied_revision": "Revision 3",
            "first_applied_revision_number": 3,
            "authority": "Phase 5.13 report / B7-B9 owner decisions",
            "persists": "Revision 8 and every later revision",
        },
        {
            "decision_group": "B10 to B12",
            "first_applied_revision": "Revision 5",
            "first_applied_revision_number": 5,
            "authority": "Phase 5.15 report / B10-B12 owner decisions; historical B22/Rev7 text had the 0-based Revision 4 error",
            "persists": "Revision 8 and every later revision",
        },
        {
            "decision_group": "B13 to B18",
            "first_applied_revision": "Revision 6",
            "first_applied_revision_number": 6,
            "authority": "Phase 5.16 report / B13-B18 owner decisions",
            "persists": "Revision 8 and every later revision",
        },
        {
            "decision_group": "B19 to B25",
            "first_applied_revision": "Revision 7",
            "first_applied_revision_number": 7,
            "authority": "Phase 5.17 report / B19-B25 owner decisions",
            "persists": "Revision 8 and every later revision",
        },
        {
            "decision_group": "CF-01 and CF-02",
            "first_applied_revision": "Revision 8",
            "first_applied_revision_number": 8,
            "authority": "Phase 5.18 report / CF-01 and CF-02 owner decisions",
            "persists": "Revision 8 and every later revision",
        },
    ]
    checks_payload = {
        "finding_id": "B28",
        "phase": "5.19-correction",
        "generated_at_utc": FIXED,
        "authority": {
            "B7_B9": "Phase 5.13 -> Revision 3",
            "B10_B12": "Phase 5.15 -> Revision 5",
            "B13_B18": "Phase 5.16 -> Revision 6",
            "B19_B25": "Phase 5.17 -> Revision 7",
            "CF_01_CF_02": "Phase 5.18 -> Revision 8",
            "numbering": "user-facing 1-based revision numbers; legacy revision field is the 0-based index",
        },
        "history_table": history_table,
        "b1_b6_represented": False,
        "b1_b6_note": "B1-B6 are not represented in the Revision 8 candidate or Schedule 2 history.",
        "old_rev8": {
            "document_binding": {
                "path": str(OLD_CANDIDATE.relative_to(ROOT)),
                "file_sha256": OLD_FILE_SHA,
                "document_sha256": OLD_DOCUMENT_SHA,
            },
            "check": old_check,
            "passes": old_check["ok"],
        },
        "active_legacy_evidence": {
            "sha256": hashlib.sha256(active_evidence.encode("utf-8")).hexdigest(),
            "check": active_evidence_check,
            "passes": active_evidence_check["ok"],
        },
        "corrected_candidate": {
            "document_binding": {
                "path": str(NEW_CANDIDATE.relative_to(ROOT)),
                "document_sha256": artifact["document_sha256"],
            },
            "check": corrected_check,
            "passes": corrected_check["ok"],
        },
        "corrected_evidence": {
            "path": str(CORRECTED_EVIDENCE.relative_to(ROOT)),
            "sha256": _sha(CORRECTED_EVIDENCE),
            "check": corrected_evidence_check,
            "passes": corrected_evidence_check["ok"],
        },
        "negative_control": {
            "description": "The historical Revision 8 candidate must fail B28 because B10-B12 are stated as Revision 4.",
            "old_rev8_fails": old_check["ok"] is False,
            "corrected_revision8_passes": corrected_check["ok"] is True,
            "stale_active_evidence_fails": active_evidence_check["ok"] is False,
        },
    }
    _write_json(B28_CHECKS, checks_payload)

    # Diff and invariants.
    leaf_changes = correction.leaf_changes(old_artifact["document"], artifact["document"])
    expected_leaves = {
        "/assumptions_and_dependencies[17]",
        "/change_control",
        "/clauses[6]/body",
        "/schedules[1]/revision_traceability/decision_application_history[1]/first_applied_revision",
    }
    observed_leaves = {item["path"] for item in leaf_changes}
    if observed_leaves != expected_leaves:
        raise SystemExit(
            f"unexpected document diff leaves: observed={sorted(observed_leaves)} "
            f"expected={sorted(expected_leaves)}"
        )
    old_doc = old_artifact["document"]
    cf_checks = {
        "clause_2_unchanged": _clause(old_doc, "2") == _clause(artifact["document"], "2"),
        "clause_3_unchanged": _clause(old_doc, "3") == _clause(artifact["document"], "3"),
        "clause_5_unchanged": _clause(old_doc, "5") == _clause(artifact["document"], "5"),
        "acceptance_process_unchanged": old_doc["acceptance_process"]
        == artifact["document"]["acceptance_process"],
        "compliance_notes_unchanged": old_doc["compliance_notes"]
        == artifact["document"]["compliance_notes"],
        "cf02_statement_count_old": _count(
            json.dumps(old_doc, ensure_ascii=False, sort_keys=True),
            rules.CF02_EXTERNAL_CALL_POLICY_STATEMENT,
        ),
        "cf02_statement_count_new": _count(
            json.dumps(artifact["document"], ensure_ascii=False, sort_keys=True),
            rules.CF02_EXTERNAL_CALL_POLICY_STATEMENT,
        ),
        "b23_rule_count_old": _count(
            json.dumps(old_doc, ensure_ascii=False, sort_keys=True),
            rules.B23_REPEATED_REJECTION_RULE,
        ),
        "b23_rule_count_new": _count(
            json.dumps(artifact["document"], ensure_ascii=False, sort_keys=True),
            rules.B23_REPEATED_REJECTION_RULE,
        ),
        "cf01_rule_count_old": _count(
            json.dumps(old_doc, ensure_ascii=False, sort_keys=True),
            rules.CF01_OWNER_DECISION_RULE,
        ),
        "cf01_rule_count_new": _count(
            json.dumps(artifact["document"], ensure_ascii=False, sort_keys=True),
            rules.CF01_OWNER_DECISION_RULE,
        ),
        "cf_history_count_old": _count(
            json.dumps(old_doc, ensure_ascii=False, sort_keys=True),
            rules.CF_OWNER_DECISION_HISTORY,
        ),
        "cf_history_count_new": _count(
            json.dumps(artifact["document"], ensure_ascii=False, sort_keys=True),
            rules.CF_OWNER_DECISION_HISTORY,
        ),
        "all_unchanged": all(
            [
                _clause(old_doc, "2") == _clause(artifact["document"], "2"),
                _clause(old_doc, "3") == _clause(artifact["document"], "3"),
                _clause(old_doc, "5") == _clause(artifact["document"], "5"),
                old_doc["acceptance_process"] == artifact["document"]["acceptance_process"],
                old_doc["compliance_notes"] == artifact["document"]["compliance_notes"],
            ]
        ),
        "statement_counts_equal": (
            _count(
                json.dumps(old_doc, ensure_ascii=False, sort_keys=True),
                rules.CF02_EXTERNAL_CALL_POLICY_STATEMENT,
            )
            == _count(
                json.dumps(artifact["document"], ensure_ascii=False, sort_keys=True),
                rules.CF02_EXTERNAL_CALL_POLICY_STATEMENT,
            )
            and _count(
                json.dumps(old_doc, ensure_ascii=False, sort_keys=True),
                rules.B23_REPEATED_REJECTION_RULE,
            )
            == _count(
                json.dumps(artifact["document"], ensure_ascii=False, sort_keys=True),
                rules.B23_REPEATED_REJECTION_RULE,
            )
            and _count(
                json.dumps(old_doc, ensure_ascii=False, sort_keys=True),
                rules.CF01_OWNER_DECISION_RULE,
            )
            == _count(
                json.dumps(artifact["document"], ensure_ascii=False, sort_keys=True),
                rules.CF01_OWNER_DECISION_RULE,
            )
            and _count(
                json.dumps(old_doc, ensure_ascii=False, sort_keys=True),
                rules.CF_OWNER_DECISION_HISTORY,
            )
            == _count(
                json.dumps(artifact["document"], ensure_ascii=False, sort_keys=True),
                rules.CF_OWNER_DECISION_HISTORY,
            )
        ),
    }
    if not cf_checks["all_unchanged"] or not cf_checks["statement_counts_equal"]:
        raise SystemExit("CF-01/CF-02 surfaces changed in the B28 correction")

    invariant_checks = {
        "total_value_unchanged": old_doc["total_value_usd"]
        == artifact["document"]["total_value_usd"],
        "payment_schedule_unchanged": old_doc["payment_schedule"]
        == artifact["document"]["payment_schedule"],
        "story_stats_unchanged": _story_stats(old_doc) == _story_stats(artifact["document"]),
        "blueprint_version_unchanged": old_doc["blueprint_version"]
        == artifact["document"]["blueprint_version"] == "1.4.0",
        "commercial_record_unchanged": artifact["commercial_record_version"] == "5.18A-1",
        "revision_numbering_unchanged": (
            old_doc["revision_number"],
            old_doc["revision_index"],
            old_doc["revision_label"],
        )
        == (
            artifact["document"]["revision_number"],
            artifact["document"]["revision_index"],
            artifact["document"]["revision_label"],
        )
        == (8, 7, "Revision 8"),
        "changed_fields_unchanged": old_artifact["changed_fields"]
        == artifact["changed_fields"],
        "changed_clauses_unchanged": old_artifact["changed_clauses"]
        == artifact["changed_clauses"],
        "story_count_73_points_16_weeks": _story_stats(artifact["document"])["stories"] == 13
        and _story_stats(artifact["document"])["story_points"] == 73
        and _story_stats(artifact["document"])["duration_weeks"] == 16,
    }
    if not all(invariant_checks.values()):
        raise SystemExit(f"protected invariant changed: {invariant_checks}")

    old_pdf_text = str(old_artifact["pdf"].get("text") or "")
    import difflib

    pdf_diff = "\n".join(
        difflib.unified_diff(
            old_pdf_text.splitlines(),
            artifact["pdf"]["text"].splitlines(),
            fromfile="phase5.18-revision-8-candidate.pdf",
            tofile="phase5.19-correction-revision-8-candidate.pdf",
            lineterm="",
        )
    )
    old_word_text = correction.read_docx_text(OLD_WORD)
    word_diff = "\n".join(
        difflib.unified_diff(
            old_word_text.splitlines(),
            corrected_word_text.splitlines(),
            fromfile="phase5.18-revision-8-word.docx",
            tofile="phase5.19-correction-revision-8-word.docx",
            lineterm="",
        )
    )
    allowed_top_level_changes = {
        "document",
        "document_sha256",
        "pdf",
        "word_surface",
        "phase",
        "label",
        "candidate_state",
        "owner_authorization_status",
        "correction",
        "validation",
    }
    top_level_before = {key: value for key, value in old_artifact.items() if key not in allowed_top_level_changes}
    top_level_after = {key: value for key, value in artifact.items() if key not in allowed_top_level_changes}
    top_level_unchanged = top_level_before == top_level_after
    if not top_level_unchanged:
        changed = [
            key
            for key in sorted(set(top_level_before) | set(top_level_after))
            if top_level_before.get(key) != top_level_after.get(key)
        ]
        raise SystemExit(f"unexpected top-level candidate changes: {changed}")

    diff_payload = {
        "finding_id": "B28",
        "phase": "5.19-correction",
        "generated_at_utc": FIXED,
        "old_candidate": {
            "path": str(OLD_CANDIDATE.relative_to(ROOT)),
            "file_sha256": _sha(OLD_CANDIDATE),
            "document_sha256": old_artifact["document_sha256"],
            "pdf_sha256": _sha(OLD_PDF),
            "word_sha256": _sha(OLD_WORD),
        },
        "corrected_candidate": {
            "path": str(NEW_CANDIDATE.relative_to(ROOT)),
            "file_sha256": _sha(NEW_CANDIDATE),
            "document_sha256": artifact["document_sha256"],
            "pdf_sha256": _sha(NEW_PDF),
            "word_sha256": _sha(NEW_WORD),
        },
        "document_leaf_changes": leaf_changes,
        "expected_document_leaf_paths": sorted(expected_leaves),
        "only_b28_leaf_changes": observed_leaves == expected_leaves,
        "top_level_changed_keys": sorted(
            key
            for key in set(old_artifact) | set(artifact)
            if old_artifact.get(key) != artifact.get(key)
        ),
        "top_level_unchanged_except_metadata_and_derived": top_level_unchanged,
        "cf01_cf02": cf_checks,
        "protected_invariants": invariant_checks,
        "pdf_text_diff": pdf_diff,
        "word_text_diff": word_diff,
        "b28_checks_artifact": str(B28_CHECKS.relative_to(ROOT)),
        "evidence_overlay_artifact": str(EVIDENCE_OVERLAY.relative_to(ROOT)),
        "note": (
            "The only semantic document changes are the two B10-B12 history sentences in "
            "Clause 7/change_control, the assumptions history sentence, and the Schedule 2 "
            "structured first_applied_revision. CF-01/CF-02 content is unchanged."
        ),
    }
    _write_json(B28_DIFF_JSON, diff_payload)
    _write_text(
        B28_DIFF_MD,
        _md_diff(old_artifact, artifact, leaf_changes, pdf_diff, word_diff),
    )

    summary = {
        "phase": "5.19-correction",
        "generated_at_utc": FIXED,
        "historical_candidate_file_sha256": OLD_FILE_SHA,
        "historical_candidate_document_sha256": OLD_DOCUMENT_SHA,
        "corrected_candidate_file_sha256": _sha(NEW_CANDIDATE),
        "corrected_candidate_document_sha256": artifact["document_sha256"],
        "corrected_pdf_sha256": _sha(NEW_PDF),
        "corrected_word_sha256": _sha(NEW_WORD),
        "corrected_evidence_sha256": _sha(CORRECTED_EVIDENCE),
        "evidence_overlay_sha256": _sha(EVIDENCE_OVERLAY),
        "b28_checks_sha256": _sha(B28_CHECKS),
        "diff_json_sha256": _sha(B28_DIFF_JSON),
        "diff_md_sha256": _sha(B28_DIFF_MD),
        "old_rev8_passes_b28": old_check["ok"],
        "corrected_rev8_passes_b28": corrected_check["ok"],
        "only_b28_leaf_changes": observed_leaves == expected_leaves,
        "cf01_cf02_unchanged": cf_checks["all_unchanged"]
        and cf_checks["statement_counts_equal"],
        "historical_candidate_modified": False,
    }
    _write_json(DOCS / "phase5.19-correction-build-summary.json", summary)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
