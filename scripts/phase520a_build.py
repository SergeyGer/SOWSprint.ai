#!/usr/bin/env python3
"""Build the offline Scenario B Revision 9 candidate artifacts (Phase 5.20A).

Reads the frozen saved Revision 8, the Phase 5.19 B28-corrected intermediate and the
approved commercial/evidence fixtures.  It never edits them.  It produces the Revision 9
candidate JSON/PDF/DOCX, Schedule 2, full diff, deterministic checks, versioned commercial
and semantic-support inputs, the updated evidence set and the historical reproduction
snapshot.

No paid call, audit, audit-trail entry, live revision row, approval, publication, external
write or commit is made.  The saved Revision 8 and audits 0021-0026 stay read-only.
"""

from __future__ import annotations

import contextlib
import copy
import hashlib
import json
import pathlib
import sqlite3
import sys
import tempfile
import time
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_b28 as b28  # noqa: E402
from sowsprint.review import scenario_b_correction as correction  # noqa: E402
from sowsprint.review import scenario_b_live as sbl  # noqa: E402
from sowsprint.review import scenario_b_revision9 as r9  # noqa: E402
from sowsprint.review import scenario_b_rules as rules  # noqa: E402
from sowsprint.review import scenario_b_upgrade as upgrade  # noqa: E402
from sowsprint.review.scenario_b_fixtures import canonical_digest  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"
ARCHIVE = FIXTURES / "archive"

ACTIVE_COMMERCIAL = FIXTURES / "commercial-terms.json"
ARCHIVE_COMMERCIAL_518 = ARCHIVE / "commercial-terms-v5.18A-1.json"
COMMERCIAL_520A = FIXTURES / "commercial-terms-v5.20A-1.json"
ACTIVE_MATRIX = FIXTURES / "semantic-support-matrix.json"
MATRIX_520A = FIXTURES / "semantic-support-matrix-v5.20A-1.json"
CORRECTED_EVIDENCE_519 = DOCS / "phase5.19-correction-evidence.txt"
EVIDENCE_520A = DOCS / "phase5.20a-evidence.txt"
CANDIDATE_JSON = DOCS / "phase5.20a-revision-9-candidate.json"
CANDIDATE_PDF = DOCS / "phase5.20a-revision-9-candidate.pdf"
CANDIDATE_WORD = DOCS / "phase5.20a-revision-9-word.docx"
SCHEDULE_2_JSON = DOCS / "phase5.20a-revision-9-schedule-2.json"
DIFF_JSON = DOCS / "phase5.20a-revision-9-diff.json"
DIFF_MD = DOCS / "phase5.20a-revision-9-diff.md"
CHECKS_JSON = DOCS / "phase5.20a-checks.json"
HISTORICAL_JSON = DOCS / "phase5.20a-historical-repro.json"

PARENT_JSON = DOCS / "phase5.18-revision-8-candidate.json"
PARENT_PDF = DOCS / "phase5.18-revision-8-candidate.pdf"
PARENT_WORD = DOCS / "phase5.18-revision-8-word.docx"
CORRECTED_JSON = DOCS / "phase5.19-correction-revision-8-candidate.json"
CORRECTED_PDF = DOCS / "phase5.19-correction-revision-8-candidate.pdf"
CORRECTED_WORD = DOCS / "phase5.19-correction-revision-8-word.docx"

REV7_FIXTURE = (
    ROOT / "tests" / "fixtures" / "phase518_rev7" / "revision-7-candidate.json"
)
AUDIT_ROOT = ROOT / "data" / "scenario_b_live" / "audit-trail" / "audits"
LIVE_DB = ROOT / "data" / "scenario_b_live" / "runs.db"
LIVE_CLARIFICATIONS = ROOT / "data" / "scenario_b_live" / "clarifications.db"
WORKSPACE_DB = ROOT / "data" / "workspace-5.16d" / "real" / "runs.db"
LEDGER = DOCS / "phase5.12b-budget.json"
ACTIVE_CONFIG = FIXTURES / "controlled-live-config.json"
ARCHIVED_CONFIG_160 = ARCHIVE / "controlled-live-config-v1.6.0.json"
PENDING_CONFIG_170 = FIXTURES / "controlled-live-config-v1.7.0-pending.json"

PDF_STATUS_NOTE = (
    "SCENARIO B — REVISION 9 CANDIDATE — TEST ONLY — NOT AUDITED — NOT APPROVED — "
    "NOT PUBLISHED"
)
CANDIDATE_LABEL = (
    "SYNTHETIC TEST FIXTURE — SOW REVISION 9 CANDIDATE — NOT AUDITED — NOT APPROVED — "
    "NOT PUBLISHED — AWAITING OWNER AUTHORIZATION FOR PAID AUDIT"
)
EXPECTED_CHANGED_CLAUSES = {"4", "7", "15"}
EXPECTED_CHANGED_FIELDS = {
    "assumptions_and_dependencies",
    "change_control",
    "compliance_notes",
    "executive_summary",
    "revision_index",
    "revision_label",
    "revision_number",
    "schedules",
    "termination",
}


def sha_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha_file(path: pathlib.Path) -> str:
    return sha_bytes(path.read_bytes())


def sha_text(text: str) -> str:
    return sha_bytes(text.encode("utf-8"))


def canonical(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


def read_json(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: pathlib.Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def write_text(path: pathlib.Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(payload, encoding="utf-8")


def binding(path: pathlib.Path) -> dict[str, Any]:
    return {"path": str(path.relative_to(ROOT)), "sha256": sha_file(path)}


def tree_digest(root: pathlib.Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if path.is_file():
            digest.update(path.relative_to(root).as_posix().encode("utf-8"))
            digest.update(b"\0")
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def revision_rows(path: pathlib.Path) -> list[dict[str, Any]]:
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as connection:
        connection.row_factory = sqlite3.Row
        rows = []
        for row in connection.execute("SELECT * FROM revisions ORDER BY number"):
            data = dict(row)
            for key in ("audit_report", "destinations", "artifacts", "document"):
                if key in data and isinstance(data[key], str) and data[key]:
                    with contextlib.suppress(Exception):
                        data[key] = json.loads(data[key])
            rows.append(data)
    return rows


def current_version(path: pathlib.Path, run_id: str) -> int | None:
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as connection:
        row = connection.execute(
            "SELECT current_version FROM runs WHERE run_id = ?", (run_id,)
        ).fetchone()
    return int(row[0]) if row else None


def historical_snapshot() -> dict[str, Any]:
    snapshot: dict[str, Any] = {
        "generated_at_utc": r9.FIXED_GENERATED_AT,
        "phase": r9.PHASE,
        "artifacts": {},
        "audits": {},
        "scenario_b_live": {},
        "workspace": {},
        "databases": {},
        "budget": {},
        "configs": {},
        "clarifications": {},
    }
    for path in (
        PARENT_JSON,
        PARENT_PDF,
        PARENT_WORD,
        CORRECTED_JSON,
        CORRECTED_PDF,
        CORRECTED_WORD,
        DOCS / "phase5.19-revision-8-rejected-candidate.pdf",
        DOCS / "phase5.19-revision-8-word.docx",
    ):
        snapshot["artifacts"][str(path.relative_to(ROOT))] = sha_file(path)
    for audit_id in (
        "0021-freeze-audit-f2d51a2ab527fc2d",
        "0022-audit-f2d51a2ab527fc2d",
        "0023-freeze-audit-f2d51a2ab527fc2d",
        "0024-audit-f2d51a2ab527fc2d",
        "0025-freeze-audit-f2d51a2ab527fc2d",
        "0026-audit-f2d51a2ab527fc2d",
    ):
        snapshot["audits"][audit_id] = tree_digest(AUDIT_ROOT / audit_id)
    rows = revision_rows(LIVE_DB)
    snapshot["scenario_b_live"] = {
        "revision_row_hashes": {
            str(row["number"]): canonical(row) for row in rows
        },
        "revision_status": {str(row["number"]): str(row["status"]) for row in rows},
        "revision_count": len(rows),
        "current_version": current_version(LIVE_DB, "run-scenario-b-live-001"),
    }
    workspace_rows = revision_rows(WORKSPACE_DB)
    snapshot["workspace"] = {
        "revision_rows": [
            [row["number"], row["status"]] for row in workspace_rows
        ],
        "revision_row_hashes": {
            str(row["number"]): canonical(row) for row in workspace_rows
        },
        "current_version": current_version(WORKSPACE_DB, "run-scenario-b-live-001"),
    }
    for relative in (
        "data/runs.db",
        "data/clarifications.db",
        "data/scenario_b_live/runs.db",
    ):
        snapshot["databases"][relative] = sha_file(ROOT / relative)
    ledger = read_json(LEDGER)
    snapshot["budget"] = {
        "sha256": sha_file(LEDGER),
        "approved_budget_usd": ledger.get("approved_budget_usd"),
        "total_approved_spent_usd": ledger.get("total_approved_spent_usd"),
        "total_approved_remaining_usd": ledger.get("total_approved_remaining_usd"),
        "attempts_count": len(ledger.get("attempts") or []),
        "attempts_sha256": canonical(ledger.get("attempts") or []),
        "phase_authorisations_count": len(ledger.get("phase_authorisations") or []),
        "phase_authorisations_sha256": canonical(
            ledger.get("phase_authorisations") or []
        ),
    }
    snapshot["configs"] = {
        "active_v1.6.0": binding(ACTIVE_CONFIG),
        "archive_v1.6.0": binding(ARCHIVED_CONFIG_160),
        "pending_v1.7.0": binding(PENDING_CONFIG_170),
        "active_commercial_5.18A-1": binding(ACTIVE_COMMERCIAL),
        "active_semantic_matrix_5.18A-1": binding(ACTIVE_MATRIX),
        "corrected_evidence_5.19": binding(CORRECTED_EVIDENCE_519),
    }
    with sqlite3.connect(
        f"file:{LIVE_CLARIFICATIONS}?mode=ro", uri=True
    ) as connection:
        connection.row_factory = sqlite3.Row
        rows = [dict(row) for row in connection.execute(
            "SELECT * FROM clarification_requests ORDER BY created_at, request_id"
        )]
    snapshot["clarifications"] = {
        "row_count": len(rows),
        "rows": {
            str(row["request_id"]): canonical(row) for row in rows
        },
        "open_ids": sorted(
            str(row["request_id"])
            for row in rows
            if row["status"] in ("open", "partially_answered")
        ),
        "open_rows": {
            str(row["request_id"]): row
            for row in rows
            if row["status"] in ("open", "partially_answered")
        },
    }
    return snapshot


def build_ordered_corrected_revision_8() -> dict[str, Any]:
    inputs = sbl.load_live_inputs()
    rev7 = read_json(REV7_FIXTURE)["document"]
    ordered_old = upgrade.build_scenario_b_revision_8_candidate(
        rev7, live_inputs=inputs
    )["document"]
    if canonical_digest(ordered_old) != r9.PARENT_DOCUMENT_SHA256:
        raise SystemExit("ordered saved Revision 8 rebuild does not match the saved SHA")
    corrected, _changes = b28.correct_document(ordered_old)
    if canonical_digest(corrected) != r9.CORRECTED_INTERMEDIATE_SHA256:
        raise SystemExit("ordered B28-corrected Revision 8 does not match its SHA")
    return corrected


def make_artifact(
    corrected_artifact: dict[str, Any],
    document: dict[str, Any],
    *,
    pdf: dict[str, Any],
    word_text: str,
    word_sha: str,
    evidence_binding: dict[str, Any],
    matrix_binding: dict[str, Any],
    commercial_binding: dict[str, Any],
    check_summary: dict[str, Any],
    p6_summary: dict[str, Any],
    parent_defects: dict[str, Any],
) -> dict[str, Any]:
    parent_artifact = read_json(PARENT_JSON)
    artifact = copy.deepcopy(corrected_artifact)
    artifact.pop("correction", None)
    artifact["document"] = document
    artifact["document_sha256"] = canonical_digest(document)
    artifact["phase"] = r9.PHASE
    artifact["label"] = CANDIDATE_LABEL
    artifact["candidate_state"] = "CANDIDATE_PENDING_OWNER_AUTHORIZATION_FOR_PAID_AUDIT"
    artifact["owner_authorization_status"] = "PENDING_OWNER_DECISION"
    artifact["audited"] = False
    artifact["approved"] = False
    artifact["published"] = False
    artifact["approval_status"] = "NOT_REQUESTED"
    artifact["publication_eligibility"] = "NOT_ELIGIBLE"
    artifact["paid_calls"] = 0
    artifact["paid_audits_completed"] = 0
    artifact["external_writes"] = 0
    artifact["live_store_revision_row_inserted"] = False
    artifact["workspace_revision_pinned"] = 7
    artifact["revision_number"] = r9.REVISION_NUMBER
    artifact["revision_index"] = r9.REVISION_INDEX
    artifact["revision_label"] = r9.REVISION_LABEL
    artifact["record_revision"] = r9.RECORD_REVISION
    artifact["document_revision_field"] = r9.DOCUMENT_REVISION_FIELD
    artifact["parent_revision"] = 8
    artifact["commercial_record_version"] = r9.COMMERCIAL_RECORD_VERSION
    artifact["owner_decisions_record_version"] = r9.OWNER_DECISION_RECORD_VERSION
    artifact["parent"] = {
        "document_sha256": r9.PARENT_DOCUMENT_SHA256,
        "snapshot_digest": r9.PARENT_SNAPSHOT_DIGEST,
        "audit_id": r9.PARENT_AUDIT_ID,
        "audit_entry_id": r9.PARENT_PRIMARY_ENTRY_ID,
        "audit_group": r9.PARENT_AUDIT_GROUP,
        "revision": 8,
    }
    artifact["pdf"] = {**pdf, "path": str(CANDIDATE_PDF.relative_to(ROOT))}
    artifact["word_surface"] = {
        "checked": True,
        "path": str(CANDIDATE_WORD.relative_to(ROOT)),
        "sha256": word_sha,
        "byte_deterministic": True,
        "zip_timestamp": "1980-01-01T00:00:00",
    }
    change_summary = sb.sow_change_summary(
        parent_artifact["document"],
        document,
        expected_changed_clauses=EXPECTED_CHANGED_CLAUSES,
        expected_changed_fields=EXPECTED_CHANGED_FIELDS,
    )
    if change_summary["material_regression"]:
        raise SystemExit(
            "unexpected Revision 9 change: "
            + json.dumps(change_summary, ensure_ascii=False)
        )
    artifact["change_summary"] = change_summary
    artifact["changed_clauses"] = [
        next(
            clause
            for clause in document.get("clauses") or []
            if str(clause.get("number")) == number
        )
        for number in change_summary["changed_clause_numbers"]
    ]
    artifact["changed_fields"] = change_summary["changed_fields"]
    artifact["material_regression"] = False
    artifact["historical_repro_all_reproduced"] = True
    artifact["historical_repro_file"] = str(HISTORICAL_JSON.relative_to(ROOT))
    artifact["prior_revision_findings_all_resolved"] = True
    artifact["prior_revision_findings_resolved"] = {
        "revision_8": [
            {
                "finding_id": "REV8-FINDING-01",
                "resolution": "OD-2 applied in Revision 9",
            },
            {
                "finding_id": "REV8-FINDING-02",
                "resolution": "OD-3 applied in Revision 9",
            },
        ]
    }
    artifact["sync_report"] = {
        "commercial_record_version": r9.COMMERCIAL_RECORD_VERSION,
        "changed_surfaces": [
            "clauses 4, 7 and 15",
            "termination",
            "Schedule 2 payment_terms",
            "Schedule 2 payment_trigger_rule",
            "Schedule 2 pro_rata_rule",
            "Schedule 2 termination_reconciliation",
            "Schedule 2 third_party_costs",
            "Schedule 2 revision_traceability",
            "assumptions_and_dependencies",
            "compliance_notes",
            "executive_summary",
            "change_control",
            "PDF",
            "Word",
            "commercial requirements 5.20A-1",
            "evidence block",
        ],
        "unchanged_surfaces": [
            "total_value_usd",
            "payment_schedule",
            "acceptance_process",
            "liability",
            "retention",
            "Blueprint v1.4.0",
            "13 stories / 73 points / 16 weeks / 4 milestones",
            "USD 480,000 total value and payment percentages",
        ],
        "changed": check_summary,
    }
    artifact["revision_9"] = {
        "phase": r9.PHASE,
        "generated_at_utc": r9.FIXED_GENERATED_AT,
        "saved_parent": {
            "path": str(PARENT_JSON.relative_to(ROOT)),
            "file_sha256": sha_file(PARENT_JSON),
            "document_sha256": r9.PARENT_DOCUMENT_SHA256,
            "snapshot_digest": r9.PARENT_SNAPSHOT_DIGEST,
            "audit_group_id": r9.PARENT_AUDIT_GROUP_ID,
            "primary_audit_entry_id": r9.PARENT_PRIMARY_ENTRY_ID,
            "status": "rejected",
        },
        "corrected_intermediate": {
            "path": str(CORRECTED_JSON.relative_to(ROOT)),
            "file_sha256": sha_file(CORRECTED_JSON),
            "document_sha256": r9.CORRECTED_INTERMEDIATE_SHA256,
            "status": "intermediate_not_audited",
        },
        "b28_transfer": {
            "finding_id": "B28",
            "source": "Phase 5.19 correction addendum",
            "transferred": True,
            "recorded_as_separate_source": True,
            "first_applied_revision_for_b10_b12": "Revision 5",
            "cf_01_cf_02_first_applied_revision_preserved": "Revision 8",
            "historical_rejected_revision_8_unchanged": True,
            "audit_0022_unchanged": True,
        },
        "applied_owner_decisions": ["OD-2", "OD-3"],
        "owner_decision_record": "docs/fin-509/phase5.20a-owner-decisions.json",
        "historical_artifacts_modified": False,
        "live_store_revision_row_inserted": False,
        "workspace_revision_pinned": 7,
        "candidate_state": "CANDIDATE_PENDING_OWNER_AUTHORIZATION_FOR_PAID_AUDIT",
        "audit_authorization": "PENDING_OWNER_DECISION",
        "open_owner_decisions": [
            "Authorize or decline one primary and two diagnostic Critic audits of the "
            "Revision 9 document SHA-256.",
            "Promote the Revision 9 configuration and evidence only after that authorization.",
        ],
        "evidence": evidence_binding,
        "semantic_support_matrix": matrix_binding,
        "commercial_requirements": commercial_binding,
        "word_text_sha256": sha_text(word_text),
        "parent_artifact_validation_preserved": parent_artifact.get("validation"),
    }
    artifact["evidence"] = evidence_binding
    artifact["semantic_support_matrix"] = matrix_binding
    artifact["commercial_requirements"] = commercial_binding
    artifact["validation"] = {
        "ok": bool(check_summary.get("ok")),
        "errors": list(check_summary.get("errors") or []),
        "phase520a": check_summary,
        "phase520a_parent_defects": parent_defects,
        "phase520a_p6": p6_summary,
        "parent_revision_8_validation": corrected_artifact.get("validation"),
    }
    return artifact


def main() -> int:
    started = time.time()
    # Freeze the historical inputs before writing anything.
    parent_file_sha = sha_file(PARENT_JSON)
    parent = read_json(PARENT_JSON)
    if parent["document_sha256"] != r9.PARENT_DOCUMENT_SHA256:
        raise SystemExit("saved Revision 8 document SHA changed")
    corrected_artifact = read_json(CORRECTED_JSON)
    if canonical_digest(corrected_artifact["document"]) != r9.CORRECTED_INTERMEDIATE_SHA256:
        raise SystemExit("corrected intermediate document SHA changed")
    if sha_file(CORRECTED_JSON) != r9.CORRECTED_INTERMEDIATE_FILE_SHA256:
        raise SystemExit("corrected intermediate file SHA changed")

    snapshot_before = historical_snapshot()
    if snapshot_before["clarifications"]["row_count"] != 16:
        raise SystemExit("unexpected Scenario B clarification row count before build")

    active_commercial = read_json(ACTIVE_COMMERCIAL)
    if active_commercial.get("commercial_record_version") != "5.18A-1":
        raise SystemExit("active commercial record is not 5.18A-1")
    commercial = r9.build_commercial_terms_v520a(active_commercial)
    matrix = r9.build_semantic_matrix_v520a(read_json(ACTIVE_MATRIX))
    corrected_evidence = CORRECTED_EVIDENCE_519.read_text(encoding="utf-8")
    evidence = r9.build_evidence_v520a(corrected_evidence)

    # Archive the active 5.18A-1 record byte-for-byte and write the versioned inputs.
    if ARCHIVE_COMMERCIAL_518.is_file() and ARCHIVE_COMMERCIAL_518.read_bytes() != (
        ACTIVE_COMMERCIAL.read_bytes()
    ):
        raise SystemExit("archived 5.18A-1 commercial record differs from active")
    if not ARCHIVE_COMMERCIAL_518.is_file():
        ARCHIVE_COMMERCIAL_518.write_bytes(ACTIVE_COMMERCIAL.read_bytes())
    write_json(COMMERCIAL_520A, commercial)
    write_json(MATRIX_520A, matrix)
    write_text(EVIDENCE_520A, evidence)

    ordered_corrected = build_ordered_corrected_revision_8()
    if ordered_corrected != corrected_artifact["document"]:
        raise SystemExit("ordered corrected Revision 8 differs from the frozen content")
    document = r9.apply_revision_9_document(ordered_corrected, commercial)

    # Render the PDF/DOCX surfaces.  Rebuild to temporary files and compare for determinism.
    pdf = correction.render_pdf(
        document,
        CANDIDATE_PDF,
        status_note=PDF_STATUS_NOTE,
        source_date_epoch=r9.PDF_SOURCE_DATE_EPOCH,
    )
    if not pdf.get("consistency_ok"):
        raise SystemExit("Revision 9 PDF consistency check failed")
    word_text, word_sha = correction.render_docx(document, CANDIDATE_WORD)
    with tempfile.TemporaryDirectory() as temporary:
        temp_pdf = pathlib.Path(temporary) / "rev9.pdf"
        temp_word = pathlib.Path(temporary) / "rev9.docx"
        pdf2 = correction.render_pdf(
            document,
            temp_pdf,
            status_note=PDF_STATUS_NOTE,
            source_date_epoch=r9.PDF_SOURCE_DATE_EPOCH,
        )
        _txt2, word_sha2 = correction.render_docx(document, temp_word)
        deterministic = {
            "document_sha256_roundtrip": canonical_digest(
                json.loads(json.dumps(document))
            )
            == canonical_digest(document),
            "pdf_sha256_rebuild": pdf2["sha256"] == pdf["sha256"],
            "docx_sha256_rebuild": word_sha2 == word_sha,
        }
    if not all(deterministic.values()):
        raise SystemExit("Revision 9 deterministic rebuild failed: " + json.dumps(deterministic))

    schedule_2 = next(
        item for item in document.get("schedules") or [] if str(item.get("schedule")) == "2"
    )
    write_json(
        SCHEDULE_2_JSON,
        {
            "phase": r9.PHASE,
            "revision_number": r9.REVISION_NUMBER,
            "revision_index": r9.REVISION_INDEX,
            "revision_label": r9.REVISION_LABEL,
            "document_sha256": canonical_digest(document),
            "schedule_2_sha256": canonical(schedule_2),
            "schedule": schedule_2,
            "synthetic": True,
            "synthetic_marker": "SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL",
        },
    )

    parent_defects = r9.parent_defect_findings(parent["document"])
    checks = r9.check_revision_9_document(
        document,
        pdf_text=pdf["text"],
        word_text=word_text,
        evidence_text=evidence,
        commercial=commercial,
    )
    p6 = r9.check_p6_validation(commercial)
    if not checks["ok"] or not p6["ok"]:
        raise SystemExit(
            "Revision 9 deterministic checks failed: "
            + json.dumps(checks["errors"] + [p6], ensure_ascii=False)
        )
    if not parent_defects["all_expected_present"]:
        raise SystemExit("saved Revision 8 parent does not reproduce the expected defects")

    # Re-run the existing deterministic Scenario B gates against the new commercial record,
    # semantic matrix and updated evidence, so readiness is not based only on new checks.
    live_inputs = sbl.load_live_inputs()
    live_inputs["commercial"] = commercial
    live_inputs["semantic_matrix"] = matrix
    legacy_core = {
        "commercial_record": rules.validate_commercial_record(commercial),
        "commercial_text_fields": rules.validate_commercial_text_fields(commercial),
        "semantic_support": sb.semantic_verification_report(
            document, matrix, live_inputs["manifest"]
        ),
        "consistency": sb.scenario_b_consistency_findings(
            document,
            commercial,
            blueprint_fixture=live_inputs.get("blueprint_fixture"),
            manifest=live_inputs.get("manifest"),
        ),
    }
    legacy_phases = {
        "phase516": sbl.phase516_checks(document, live_inputs, evidence_text=evidence),
        "phase517": sbl.phase517_checks(document, live_inputs, evidence_text=evidence),
        "phase518": sbl.phase518_checks(document, live_inputs, evidence_text=evidence),
    }
    legacy_composite = sbl.validate_live_document(
        document, live_inputs, evidence_text=evidence, word_text=word_text
    )
    legacy_ok = (
        not legacy_core["commercial_record"]
        and not legacy_core["commercial_text_fields"]
        and bool(legacy_core["semantic_support"].get("ok"))
        and not legacy_core["consistency"]
        and all(bool(item.get("ok")) for item in legacy_phases.values())
        and bool(legacy_composite.get("ok"))
    )
    legacy_checks = {
        "ok": legacy_ok,
        "core": legacy_core,
        "phases": legacy_phases,
        "validate_live_document": {
            "ok": bool(legacy_composite.get("ok")),
            "errors": legacy_composite.get("errors"),
        },
    }
    if not legacy_ok:
        raise SystemExit(
            "existing deterministic gates failed on Revision 9 inputs: "
            + json.dumps(
                {
                    "core": {k: v for k, v in legacy_core.items() if k != "semantic_support"},
                    "semantic_errors": legacy_core["semantic_support"].get("errors"),
                    "phases": {
                        name: {
                            key: value.get("ok")
                            for key, value in (result.get("checks") or {}).items()
                        }
                        for name, result in legacy_phases.items()
                    },
                },
                ensure_ascii=False,
            )[:3000]
        )

    # The extended B28 checker must fail the saved parent and pass the corrected/Rev9 docs.
    parent_b28 = b28.check_b28_history(
        parent["document"],
        artifact=parent,
        evidence_text=CORRECTED_EVIDENCE_519.read_text(encoding="utf-8"),
    )
    corrected_b28 = b28.check_b28_history(
        corrected_artifact["document"],
        artifact=corrected_artifact,
        evidence_text=corrected_evidence,
    )
    if parent_b28["ok"] is not False:
        raise SystemExit("B28 checker unexpectedly passed the saved Revision 8")
    if not corrected_b28["ok"]:
        raise SystemExit("B28 checker failed the corrected intermediate")
    # Save the document with the artifact metadata before the full B28 check.
    base_artifact = copy.deepcopy(corrected_artifact)
    base_artifact.update(
        {
            "document": document,
            "document_sha256": canonical_digest(document),
            "phase": r9.PHASE,
            "revision_number": r9.REVISION_NUMBER,
            "revision_index": r9.REVISION_INDEX,
            "revision_label": r9.REVISION_LABEL,
            "record_revision": r9.RECORD_REVISION,
            "document_revision_field": r9.DOCUMENT_REVISION_FIELD,
            "parent_revision": 8,
        }
    )
    artifact_b28 = b28.check_b28_history(
        document,
        artifact=base_artifact,
        pdf_text=pdf["text"],
        word_text=word_text,
        evidence_text=evidence,
        expected_number=r9.REVISION_NUMBER,
        expected_index=r9.REVISION_INDEX,
        expected_label=r9.REVISION_LABEL,
    )
    if not artifact_b28["ok"]:
        raise SystemExit(
            "Revision 9 B28 history check failed: "
            + json.dumps(artifact_b28["findings"], ensure_ascii=False)
        )

    evidence_binding = {**binding(EVIDENCE_520A), "chars": len(evidence)}
    matrix_binding = binding(MATRIX_520A)
    commercial_binding = binding(COMMERCIAL_520A)
    artifact = make_artifact(
        corrected_artifact,
        document,
        pdf=pdf,
        word_text=word_text,
        word_sha=word_sha,
        evidence_binding=evidence_binding,
        matrix_binding=matrix_binding,
        commercial_binding=commercial_binding,
        check_summary=checks,
        p6_summary=p6,
        parent_defects=parent_defects,
    )
    artifact["validation"]["legacy_deterministic_gates"] = legacy_checks
    artifact["validation"]["ok"] = bool(checks["ok"]) and bool(p6["ok"]) and legacy_ok
    artifact["validation"]["deterministic_rebuild"] = deterministic
    artifact["sync_report"]["changed"]["ok"] = artifact["validation"]["ok"]
    write_json(CANDIDATE_JSON, artifact)

    # Full diff against the saved Revision 8 artifact.
    leaf_changes = correction.leaf_changes(parent["document"], document)
    pdf_diff = _unified_diff(parent["pdf"]["text"], pdf["text"], "revision-8", "revision-9")
    word_diff = _unified_diff(
        correction.read_docx_text(PARENT_WORD), word_text, "revision-8", "revision-9"
    )
    diff_payload = {
        "phase": r9.PHASE,
        "generated_at_utc": r9.FIXED_GENERATED_AT,
        "base": {
            "path": str(PARENT_JSON.relative_to(ROOT)),
            "file_sha256": parent_file_sha,
            "document_sha256": r9.PARENT_DOCUMENT_SHA256,
            "snapshot_digest": r9.PARENT_SNAPSHOT_DIGEST,
        },
        "candidate": {
            "path": str(CANDIDATE_JSON.relative_to(ROOT)),
            "file_sha256": sha_file(CANDIDATE_JSON),
            "document_sha256": artifact["document_sha256"],
        },
        "document_leaf_changes": leaf_changes,
        "changed_clause_numbers": artifact["change_summary"]["changed_clause_numbers"],
        "changed_fields": artifact["change_summary"]["changed_fields"],
        "b28_history_transfer": artifact["revision_9"]["b28_transfer"],
        "pdf_text_diff": pdf_diff,
        "word_text_diff": word_diff,
        "historical_artifacts_modified": False,
        "paid_calls": 0,
    }
    write_json(DIFF_JSON, diff_payload)
    write_text(
        DIFF_MD,
        _diff_markdown(
            artifact,
            diff_payload,
            pdf_diff,
            word_diff,
            parent["document"],
            document,
        ),
    )

    checks_payload = {
        "phase": r9.PHASE,
        "generated_at_utc": r9.FIXED_GENERATED_AT,
        "finding": "Revision 9 OD-2/OD-3/B28 deterministic checks",
        "saved_parent": {
            "path": str(PARENT_JSON.relative_to(ROOT)),
            "document_sha256": r9.PARENT_DOCUMENT_SHA256,
            "parent_defects": parent_defects,
            "b28_check_ok": parent_b28["ok"],
            "b28_finding_count": parent_b28["finding_count"],
            "old_od2_od3_defects_present": parent_defects["all_expected_present"],
        },
        "corrected_intermediate": {
            "path": str(CORRECTED_JSON.relative_to(ROOT)),
            "document_sha256": r9.CORRECTED_INTERMEDIATE_SHA256,
            "b28_check_ok": corrected_b28["ok"],
            "audited": False,
            "reaudit_authorised": False,
        },
        "revision_9": {
            "document_sha256": artifact["document_sha256"],
            "file_sha256": sha_file(CANDIDATE_JSON),
            "check": checks,
            "b28_check": artifact_b28,
            "p6_validation": p6,
            "legacy_deterministic_gates": legacy_checks,
            "deterministic_rebuild": deterministic,
            "evidence": evidence_binding,
            "semantic_support_matrix": matrix_binding,
            "commercial_requirements": commercial_binding,
            "stale_evidence_findings": r9.stale_formulation_findings(evidence),
            "stale_document_findings": r9.stale_document_findings(document),
            "pdf_consistency_ok": pdf["consistency_ok"],
            "word_surface_sha256": word_sha,
            "numbering": {
                "revision_number": r9.REVISION_NUMBER,
                "revision_index": r9.REVISION_INDEX,
                "revision_label": r9.REVISION_LABEL,
                "legacy_revision": r9.DOCUMENT_REVISION_FIELD,
            },
        },
        "no_paid_calls": True,
        "no_audits": True,
        "no_audit_trail_entries": True,
        "no_live_revision_row": True,
        "no_external_writes": True,
    }
    write_json(CHECKS_JSON, checks_payload)

    snapshot_after = historical_snapshot()
    snapshot_after["phase"] = r9.PHASE
    snapshot_after["generated_at_utc"] = r9.FIXED_GENERATED_AT
    # Clarifications are expected to be repaired later in the prepare step; the build
    # itself must not have changed any historical artifact or database.
    errors: list[str] = []
    for section in (
        "artifacts",
        "audits",
        "scenario_b_live",
        "workspace",
        "databases",
        "budget",
        "configs",
        "clarifications",
    ):
        if snapshot_before[section] != snapshot_after[section]:
            errors.append(f"historical section changed during build: {section}")
    historical_payload = {
        "phase": r9.PHASE,
        "generated_at_utc": r9.FIXED_GENERATED_AT,
        "ok": not errors,
        "errors": errors,
        "comparison": {
            "checked_sections": [
                "artifacts (old/corrected Revision 8 candidates and PDF/Word)",
                "audits 0021-0026 trees",
                "live Scenario B revisions 1-8 and current_version 8",
                "Workspace revisions 1-7 and current_version 7",
                "Scenario A and main databases",
                "budget ledger totals, attempts and phase authorisations",
                "active v1.6.0 config, archived v1.6.0, pending v1.7.0",
                "active commercial 5.18A-1, semantic matrix 5.18A-1, corrected evidence 5.19",
                "clarification rows 16; OD-4 before/after provenance is recorded in "
                "phase5.20a-clarification-provenance.json",
            ],
            "before": snapshot_before,
            "after": snapshot_after,
        },
        "historical_artifacts_modified": False,
        "paid_calls": 0,
        "external_writes": 0,
    }
    write_json(HISTORICAL_JSON, historical_payload)
    if errors:
        raise SystemExit("historical snapshot changed during build: " + json.dumps(errors))

    print(
        json.dumps(
            {
                "ok": True,
                "document_sha256": artifact["document_sha256"],
                "candidate_file_sha256": sha_file(CANDIDATE_JSON),
                "pdf_sha256": artifact["pdf"]["sha256"],
                "word_sha256": word_sha,
                "evidence_sha256": evidence_binding["sha256"],
                "commercial_sha256": commercial_binding["sha256"],
                "semantic_matrix_sha256": matrix_binding["sha256"],
                "checks_ok": checks["ok"],
                "p6_ok": p6["ok"],
                "parent_defects_present": parent_defects["all_expected_present"],
                "elapsed_seconds": round(time.time() - started, 3),
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


def _unified_diff(old: str, new: str, old_label: str, new_label: str) -> str:
    import difflib

    return "\n".join(
        difflib.unified_diff(
            old.splitlines(),
            new.splitlines(),
            fromfile=old_label,
            tofile=new_label,
            lineterm="",
        )
    )


def _diff_markdown(
    artifact: dict[str, Any],
    payload: dict[str, Any],
    pdf_diff: str,
    word_diff: str,
    parent_document: dict[str, Any],
    document: dict[str, Any],
) -> str:
    lines = [
        "# Phase 5.20A — Revision 8 → Revision 9 full diff",
        "",
        f"Generated deterministically at `{r9.FIXED_GENERATED_AT}`. No paid call, audit, "
        "approval, publication or external write was made.",
        "",
        "## Digests",
        "",
        f"- Saved Revision 8 parent document SHA-256: `{r9.PARENT_DOCUMENT_SHA256}`",
        f"- Corrected Revision 8 intermediate (not audited): "
        f"`{r9.CORRECTED_INTERMEDIATE_SHA256}`",
        f"- Revision 9 document SHA-256: `{artifact['document_sha256']}`",
        f"- Revision 9 candidate file SHA-256: `{payload['candidate']['file_sha256']}`",
        f"- Revision 8 snapshot digest: `{r9.PARENT_SNAPSHOT_DIGEST}`",
        "",
        "## Semantic document changes",
        "",
        f"- Changed clauses: `{', '.join(payload['changed_clause_numbers'])}`",
        f"- Changed fields: `{', '.join(payload['changed_fields'])}`",
        "",
        "### Clause text (old → new)",
        "",
    ]
    for clause_number in payload["changed_clause_numbers"]:
        old_body = next(
            (
                str(clause.get("body") or "")
                for clause in parent_document.get("clauses") or []
                if str(clause.get("number")) == clause_number
            ),
            "",
        )
        new_body = next(
            (
                str(clause.get("body") or "")
                for clause in document.get("clauses") or []
                if str(clause.get("number")) == clause_number
            ),
            "",
        )
        lines.extend(
            [
                f"#### Clause {clause_number}",
                "",
                "```diff",
                _unified_diff(old_body, new_body, f"clause-{clause_number}-rev8", f"clause-{clause_number}-rev9"),
                "```",
                "",
            ]
        )
    lines.extend(
        [
            "### Other changed fields",
            "",
        ]
    )
    for change in payload["document_leaf_changes"]:
        path = str(change["path"])
        if path.startswith("/clauses"):
            continue
        old_value = str(change.get("old"))
        new_value = str(change.get("new"))
        if len(old_value) > 500 or len(new_value) > 500:
            old_display = old_value[:300] + " …"
            new_display = new_value[:300] + " …"
        else:
            old_display, new_display = old_value, new_value
        lines.extend(
            [
                f"- `{path}`",
                f"  - old: `{old_display}`",
                f"  - new: `{new_display}`",
            ]
        )
    lines.extend(
        [
            "",
            "## PDF text diff",
            "",
            "```diff",
            pdf_diff,
            "```",
            "",
            "## Word text diff",
            "",
            "```diff",
            word_diff,
            "```",
            "",
            "The saved Revision 8 candidate, its PDF/Word, the corrected B28 intermediate and "
            "audits 0021–0026 were read-only inputs and were not modified.",
            "",
        ]
    )
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
