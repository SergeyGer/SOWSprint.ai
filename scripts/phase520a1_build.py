#!/usr/bin/env python3
"""Build the corrected offline Scenario B Revision 9 candidate (Phase 5.20A1).

Reads the frozen saved Revision 8, the Phase 5.19 B28-corrected intermediate and
the frozen 5.20A-1 inputs.  It never edits the historical Phase 5.20A artifacts,
the v1.8.0 pending config, audits 0021-0026, the live store or the budget ledger.
It writes only new phase5.20a1-* / scenario-b 5.20A1-1 artifacts.

Offline only: no paid/LLM call, audit, audit-trail entry, live revision row,
approval, publication, provisioning, Jira/Notion/Film/verifier/customer call,
external write or commit is made.
"""

from __future__ import annotations

import copy
import hashlib
import json
import pathlib
import sys
import tempfile
import time
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import phase519_common as common  # noqa: E402
import phase520a_build as oldbuild  # noqa: E402

from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_clause_uniqueness as numbering  # noqa: E402
from sowsprint.review import scenario_b_commercial_sync as sync  # noqa: E402
from sowsprint.review import scenario_b_correction as correction  # noqa: E402
from sowsprint.review import scenario_b_live as sbl  # noqa: E402
from sowsprint.review import scenario_b_revision9 as r9  # noqa: E402
from sowsprint.review import scenario_b_revision9_a1 as a1  # noqa: E402
from sowsprint.review import scenario_b_rules as rules  # noqa: E402
from sowsprint.review.scenario_b_fixtures import (  # noqa: E402
    _schedule_2,
    canonical_digest,
)

DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"
ARCHIVE = FIXTURES / "archive"

CANDIDATE_JSON = DOCS / "phase5.20a1-revision-9-candidate.json"
CANDIDATE_PDF = DOCS / "phase5.20a1-revision-9-candidate.pdf"
CANDIDATE_WORD = DOCS / "phase5.20a1-revision-9-word.docx"
SCHEDULE_2_JSON = DOCS / "phase5.20a1-revision-9-schedule-2.json"
CHECK_JSON = DOCS / "phase5.20a1-checks.json"
DIFF_JSON = DOCS / "phase5.20a1-revision-9-diff.json"
DIFF_MD = DOCS / "phase5.20a1-revision-9-diff.md"
HISTORICAL_JSON = DOCS / "phase5.20a1-historical-repro.json"
HISTORICAL_INVARIANTS = DOCS / "phase5.20a1-historical-invariants.json"
SNAPSHOT_JSON = DOCS / "phase5.20a1-snapshot.json"
REQUEST_JSON = DOCS / "phase5.20a1-critic-request.json"
AUTH_PENDING = DOCS / "phase5.20a1-authorization-pending.json"
BUDGET_JSON = DOCS / "phase5.20a1-budget.json"

EVIDENCE = a1.EVIDENCE_520A1
COMMERCIAL = a1.COMMERCIAL_520A1
MATRIX = a1.MATRIX_520A1
CONFIG_190 = FIXTURES / "controlled-live-config-v1.9.0-pending.json"

PARENT_JSON = DOCS / "phase5.18-revision-8-candidate.json"
PARENT_PDF = DOCS / "phase5.18-revision-8-candidate.pdf"
PARENT_WORD = DOCS / "phase5.18-revision-8-word.docx"
CORRECTED_JSON = DOCS / "phase5.19-correction-revision-8-candidate.json"
CORRECTED_PDF = DOCS / "phase5.19-correction-revision-8-candidate.pdf"
CORRECTED_WORD = DOCS / "phase5.19-correction-revision-8-word.docx"
OLD_CANDIDATE = DOCS / "phase5.20a-revision-9-candidate.json"
OLD_CANDIDATE_PDF = DOCS / "phase5.20a-revision-9-candidate.pdf"
OLD_CANDIDATE_WORD = DOCS / "phase5.20a-revision-9-word.docx"
OLD_REQUEST = DOCS / "phase5.20a-critic-request.json"
OLD_CHECKS = DOCS / "phase5.20a-checks.json"
OLD_PREFLIGHT = DOCS / "phase5.20a-preflight.json"
OLD_CONFIG_180 = FIXTURES / "controlled-live-config-v1.8.0-pending.json"
OLD_COMMERCIAL = FIXTURES / "commercial-terms-v5.20A-1.json"
OLD_MATRIX = FIXTURES / "semantic-support-matrix-v5.20A-1.json"
OLD_EVIDENCE = DOCS / "phase5.20a-evidence.txt"
OLD_OWNER_DECISIONS = DOCS / "phase5.20a-owner-decisions.json"
OLD_CLARIFICATION_PROVENANCE = DOCS / "phase5.20a-clarification-provenance.json"
OLD_AUTH_PENDING = DOCS / "phase5.20a-authorization-pending.json"
OLD_BUDGET = DOCS / "phase5.20a-budget.json"
LEDGER = DOCS / "phase5.12b-budget.json"

OLD_CANDIDATE_DOCUMENT_SHA = (
    "8de7fb5722441cc7e0d31fa7f7adebe3e5dc8d3ffa07b26e60a31347fe9e8868"
)
OLD_CANDIDATE_FILE_SHA = (
    "633e3be854e0e52b6ea8e65223dda2af5173a55d87cd5867a7272f00e6127562"
)
OLD_GROUP = "audit-group-523da1b7d3364509"
OLD_SNAPSHOT = "523da1b7d3364509975fa8cd98d302d4a32f85cd9996a4f3663f84faef58a526"
OLD_REQUEST_SHA = "44c20f5b698aeb3f55a1870e8ab76128aa9716df696e31a54ec92a86ebebed2b"
PARENT_DOCUMENT_SHA = r9.PARENT_DOCUMENT_SHA256
PARENT_SNAPSHOT = r9.PARENT_SNAPSHOT_DIGEST
CORRECTED_DOCUMENT_SHA = r9.CORRECTED_INTERMEDIATE_SHA256
AUDIT_ROOT = ROOT / "data" / "scenario_b_live" / "audit-trail" / "audits"
LIVE_DB = ROOT / "data" / "scenario_b_live" / "runs.db"
WORKSPACE_DB = ROOT / "data" / "workspace-5.16d" / "real" / "runs.db"

PDF_STATUS_NOTE = (
    "SCENARIO B — CORRECTED REVISION 9 CANDIDATE (BUILD 5.20A1) — TEST ONLY — NOT "
    "AUDITED — NOT APPROVED — NOT PUBLISHED"
)
CANDIDATE_LABEL = (
    "SYNTHETIC TEST FIXTURE — SOW REVISION 9 CORRECTED CANDIDATE (BUILD 5.20A1) — "
    "NOT AUDITED — NOT APPROVED — NOT PUBLISHED — AWAITING OWNER AUTHORIZATION FOR PAID AUDIT"
)
EXPECTED_CHANGED_CLAUSES = {"4", "5", "7", "15"}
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


def protected_snapshot() -> dict[str, Any]:
    snapshot = oldbuild.historical_snapshot()
    snapshot["artifacts"].update(
        {
            str(path.relative_to(ROOT)): sha_file(path)
            for path in sorted(DOCS.glob("phase5.20a-*"))
            if path.is_file()
        }
    )
    snapshot["configs"].update(
        {
            "pending_v1.8.0": binding(OLD_CONFIG_180),
            "old_commercial_5.20A-1": binding(OLD_COMMERCIAL),
            "old_semantic_matrix_5.20A-1": binding(OLD_MATRIX),
            "old_evidence_5.20a": binding(OLD_EVIDENCE),
            "old_owner_decisions_5.20a": binding(OLD_OWNER_DECISIONS),
            "old_clarification_provenance_5.20a": binding(OLD_CLARIFICATION_PROVENANCE),
            "old_authorization_pending_5.20a": binding(OLD_AUTH_PENDING),
            "old_budget_5.20a": binding(OLD_BUDGET),
            "old_config_v1.8_sha": {
                "path": str(OLD_CONFIG_180.relative_to(ROOT)),
                "sha256": sha_file(OLD_CONFIG_180),
            },
        }
    )
    snapshot["audits"]["_audit_directories"] = sorted(
        path.name for path in AUDIT_ROOT.iterdir() if path.is_dir()
    )
    snapshot["old_intermediate"] = {
        "document_sha256": OLD_CANDIDATE_DOCUMENT_SHA,
        "candidate_file_sha256": sha_file(OLD_CANDIDATE),
        "audit_group_id": OLD_GROUP,
        "snapshot_digest": OLD_SNAPSHOT,
        "critic_request_sha256": OLD_REQUEST_SHA,
        "paid_calls": 0,
        "status": "intermediate_negative_example_preserved",
    }
    return snapshot


def build_candidate_artifact(
    *,
    corrected_artifact: dict[str, Any],
    old_candidate_artifact: dict[str, Any],
    document: dict[str, Any],
    pdf: dict[str, Any],
    word_text: str,
    word_sha: str,
    evidence_binding: dict[str, Any],
    commercial_binding: dict[str, Any],
    matrix_binding: dict[str, Any],
    check_summary: dict[str, Any],
    p6_summary: dict[str, Any],
    deterministic: dict[str, bool],
    legacy_checks: dict[str, Any],
    numbering_checks: dict[str, Any],
    sync_idempotency: dict[str, Any],
    schedule2_checks: dict[str, Any],
    snapshot: dict[str, Any],
) -> dict[str, Any]:
    artifact = copy.deepcopy(old_candidate_artifact)
    artifact["document"] = document
    artifact["document_sha256"] = canonical_digest(document)
    artifact["phase"] = a1.PHASE
    artifact["label"] = CANDIDATE_LABEL
    artifact["build_id"] = a1.build_id_for(str(snapshot["digest"]))
    artifact["snapshot_digest"] = snapshot["digest"]
    artifact["audit_group_id"] = snapshot["audit_group_id"]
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
    artifact["revision_number"] = a1.REVISION_NUMBER
    artifact["revision_index"] = a1.REVISION_INDEX
    artifact["revision_label"] = a1.REVISION_LABEL
    artifact["record_revision"] = r9.RECORD_REVISION
    artifact["document_revision_field"] = r9.DOCUMENT_REVISION_FIELD
    artifact["parent_revision"] = 8
    artifact["commercial_record_version"] = a1.COMMERCIAL_RECORD_VERSION
    artifact["owner_decisions_record_version"] = a1.OWNER_DECISION_RECORD_VERSION
    artifact["parent"] = {
        "document_sha256": PARENT_DOCUMENT_SHA,
        "snapshot_digest": PARENT_SNAPSHOT,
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
    artifact["evidence"] = evidence_binding
    artifact["semantic_support_matrix"] = matrix_binding
    artifact["commercial_requirements"] = commercial_binding
    change_summary = sb.sow_change_summary(
        read_json(PARENT_JSON)["document"],
        document,
        expected_changed_clauses=EXPECTED_CHANGED_CLAUSES,
        expected_changed_fields=EXPECTED_CHANGED_FIELDS,
    )
    if change_summary["material_regression"]:
        raise SystemExit(
            "unexpected corrected Revision 9 change: "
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
    artifact["supersedes_intermediate"] = {
        "phase": "5.20A",
        "path": str(OLD_CANDIDATE.relative_to(ROOT)),
        "file_sha256": sha_file(OLD_CANDIDATE),
        "document_sha256": OLD_CANDIDATE_DOCUMENT_SHA,
        "snapshot_digest": OLD_SNAPSHOT,
        "audit_group_id": OLD_GROUP,
        "critic_request_sha256": OLD_REQUEST_SHA,
        "paid_calls": 0,
        "audited": False,
        "status": "superseded_for_authorization_intermediate_negative_example_preserved",
        "note": (
            "The Phase 5.20A candidate 8de7fb57… and its audit group "
            "audit-group-523da1b7d3364509 remain unchanged with zero paid calls. "
            "The corrected build supersedes it only for the future owner authorization."
        ),
    }
    artifact["revision_9"] = {
        "phase": a1.PHASE,
        "generated_at_utc": a1.FIXED_GENERATED_AT,
        "build_id": artifact["build_id"],
        "snapshot_digest": snapshot["digest"],
        "audit_group_id": snapshot["audit_group_id"],
        "saved_parent": {
            "path": str(PARENT_JSON.relative_to(ROOT)),
            "file_sha256": sha_file(PARENT_JSON),
            "document_sha256": PARENT_DOCUMENT_SHA,
            "snapshot_digest": PARENT_SNAPSHOT,
            "audit_group_id": r9.PARENT_AUDIT_GROUP_ID,
            "primary_audit_entry_id": r9.PARENT_PRIMARY_ENTRY_ID,
            "status": "rejected",
        },
        "corrected_intermediate": {
            "path": str(CORRECTED_JSON.relative_to(ROOT)),
            "file_sha256": sha_file(CORRECTED_JSON),
            "document_sha256": CORRECTED_DOCUMENT_SHA,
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
        "owner_decision_record_version": a1.OWNER_DECISION_RECORD_VERSION,
        "commercial_record_version": a1.COMMERCIAL_RECORD_VERSION,
        "historical_artifacts_modified": False,
        "live_store_revision_row_inserted": False,
        "workspace_revision_pinned": 7,
        "candidate_state": "CANDIDATE_PENDING_OWNER_AUTHORIZATION_FOR_PAID_AUDIT",
        "audit_authorization": "PENDING_OWNER_DECISION",
        "open_owner_decisions": [
            "Authorize or decline one primary and two diagnostic Critic audits of the "
            "corrected Revision 9 build document SHA-256.",
            "Promote the v1.9.0 corrected configuration and evidence only after that "
            "authorization; v1.8.0 remains pending/ineffective with zero calls.",
        ],
        "evidence": evidence_binding,
        "semantic_support_matrix": matrix_binding,
        "commercial_requirements": commercial_binding,
        "word_text_sha256": sha_text(word_text),
        "parent_artifact_validation_preserved": corrected_artifact.get("validation"),
        "supersedes": artifact["supersedes_intermediate"],
        "numbering": numbering_checks,
        "sync_idempotency": sync_idempotency,
        "schedule_2_versions": schedule2_checks,
    }
    artifact["sync_report"] = {
        "commercial_record_version": a1.COMMERCIAL_RECORD_VERSION,
        "owner_decision_record_version": a1.OWNER_DECISION_RECORD_VERSION,
        "sync_path": "scenario_b_commercial_sync._synchronise_5_20a1_document",
        "legacy_branch_rejects_revision_9": True,
        "changed_surfaces": [
            "clauses 4, 5 (5.5A/B23/B24 uniqueness), 7 and 15",
            "termination",
            "Schedule 2 payment_terms",
            "Schedule 2 payment_trigger_rule",
            "Schedule 2 pro_rata_rule",
            "Schedule 2 termination_reconciliation",
            "Schedule 2 third_party_costs",
            "Schedule 2 revision_traceability and owner-decision versions",
            "assumptions_and_dependencies",
            "compliance_notes",
            "executive_summary",
            "change_control",
            "PDF",
            "Word",
            "commercial requirements 5.20A1-1",
            "evidence block (unchanged text in a new binding)",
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
        "idempotency": sync_idempotency,
    }
    artifact["validation"] = {
        "ok": bool(
            check_summary.get("ok")
            and p6_summary.get("ok")
            and legacy_checks.get("ok")
            and numbering_checks.get("structured", {}).get("ok")
            and numbering_checks.get("pdf", {}).get("ok")
            and numbering_checks.get("docx", {}).get("ok")
            and sync_idempotency.get("ok")
            and schedule2_checks.get("ok")
            and all(deterministic.values())
        ),
        "errors": list(check_summary.get("errors") or []),
        "phase520a1_document": check_summary,
        "phase520a_parent_defects": r9.parent_defect_findings(
            read_json(PARENT_JSON)["document"]
        ),
        "p6_validation": p6_summary,
        "numbering": numbering_checks,
        "sync_idempotency": sync_idempotency,
        "schedule_2": schedule2_checks,
        "legacy_deterministic_gates": legacy_checks,
        "deterministic_rebuild": deterministic,
        "parent_revision_8_validation": corrected_artifact.get("validation"),
    }
    if not artifact["validation"]["ok"]:
        raise SystemExit(
            "candidate validation failed: "
            + json.dumps(artifact["validation"], ensure_ascii=False)[:3000]
        )
    return artifact


def main() -> int:
    started = time.time()
    old_candidate_artifact = read_json(OLD_CANDIDATE)
    old_candidate_file_sha = sha_file(OLD_CANDIDATE)
    if old_candidate_artifact["document_sha256"] != OLD_CANDIDATE_DOCUMENT_SHA:
        raise SystemExit("old 5.20A candidate document SHA changed")
    if old_candidate_file_sha != OLD_CANDIDATE_FILE_SHA:
        raise SystemExit("old 5.20A candidate file SHA changed")
    old_request = read_json(OLD_REQUEST)
    if old_request.get("critic_request_sha256") != OLD_REQUEST_SHA:
        raise SystemExit("old 5.20A request SHA changed")
    if read_json(OLD_CONFIG_180).get("live_authorisation", {}).get("audit_group_id") != OLD_GROUP:
        raise SystemExit("old 5.20A audit group changed")
    if sha_file(OLD_CANDIDATE_PDF) != old_candidate_artifact["pdf"]["sha256"]:
        raise SystemExit("old 5.20A PDF changed")
    if sha_file(OLD_CANDIDATE_WORD) != old_candidate_artifact["word_surface"]["sha256"]:
        raise SystemExit("old 5.20A Word changed")

    parent = read_json(PARENT_JSON)
    corrected_artifact = read_json(CORRECTED_JSON)
    if parent["document_sha256"] != PARENT_DOCUMENT_SHA:
        raise SystemExit("saved Revision 8 document SHA changed")
    if canonical_digest(corrected_artifact["document"]) != CORRECTED_DOCUMENT_SHA:
        raise SystemExit("corrected intermediate document SHA changed")
    snapshot_before = protected_snapshot()
    if snapshot_before["clarifications"]["row_count"] != 16:
        raise SystemExit("unexpected Scenario B clarification row count before build")

    old_commercial = read_json(OLD_COMMERCIAL)
    commercial = a1.build_commercial_terms_v520a1(old_commercial)
    matrix = a1.build_semantic_matrix_v520a1(read_json(OLD_MATRIX))
    evidence = a1.build_evidence_v520a1(OLD_EVIDENCE.read_text(encoding="utf-8"))
    write_json(COMMERCIAL, commercial)
    write_json(MATRIX, matrix)
    write_text(EVIDENCE, evidence)

    ordered_corrected = oldbuild.build_ordered_corrected_revision_8()
    if ordered_corrected != corrected_artifact["document"]:
        raise SystemExit("ordered corrected Revision 8 differs from frozen content")
    document = a1.apply_current_document(ordered_corrected, commercial)
    structured_numbering = numbering.check_document_numbering(document)
    if not structured_numbering["ok"]:
        raise SystemExit(
            "pre-render numbered clause uniqueness failed: "
            + json.dumps(structured_numbering["errors"])
        )
    clause5_document = numbering.clause_5_consistency(
        str(
            next(
                clause
                for clause in document["clauses"]
                if str(clause.get("number")) == "5"
            )["body"]
        )
    )
    if not clause5_document["ok"]:
        raise SystemExit("Clause 5 numbering/word check failed before render")

    pdf = correction.render_pdf(
        document,
        CANDIDATE_PDF,
        status_note=PDF_STATUS_NOTE,
        source_date_epoch=a1.PDF_SOURCE_DATE_EPOCH,
    )
    if not pdf.get("consistency_ok"):
        raise SystemExit("corrected Revision 9 PDF consistency check failed")
    word_text, word_sha = correction.render_docx(document, CANDIDATE_WORD)
    with tempfile.TemporaryDirectory() as temporary:
        temp_pdf = pathlib.Path(temporary) / "rev9a1.pdf"
        temp_word = pathlib.Path(temporary) / "rev9a1.docx"
        pdf2 = correction.render_pdf(
            document,
            temp_pdf,
            status_note=PDF_STATUS_NOTE,
            source_date_epoch=a1.PDF_SOURCE_DATE_EPOCH,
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
        raise SystemExit("corrected Revision 9 deterministic rebuild failed")

    pdf_numbering = numbering.check_rendered_numbering(
        document, pdf["text"], label="pdf"
    )
    docx_numbering = numbering.check_rendered_numbering(
        document, word_text, label="docx"
    )
    if not pdf_numbering["ok"] or not docx_numbering["ok"]:
        raise SystemExit(
            "rendered numbered clause uniqueness failed: "
            + json.dumps(
                {"pdf": pdf_numbering["findings"], "docx": docx_numbering["findings"]}
            )
        )
    for label, text in (("pdf", pdf["text"]), ("docx", word_text)):
        clause5 = numbering.clause_5_consistency(text)
        if not clause5["ok"]:
            raise SystemExit(f"{label} Clause 5 check failed: {json.dumps(clause5)}")
        if r9.stale_formulation_findings(text):
            raise SystemExit(f"{label} contains a stale commercial formulation")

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
            "corrected Revision 9 deterministic checks failed: "
            + json.dumps(checks["errors"] + [p6], ensure_ascii=False)
        )
    if r9.stale_document_findings(document):
        raise SystemExit("document contains stale commercial formulations")
    if r9.stale_formulation_findings(evidence):
        raise SystemExit("evidence contains stale commercial formulations")

    inputs = a1.build_inputs()
    legacy_inputs = copy.deepcopy(inputs)
    legacy_inputs["commercial"] = commercial
    legacy_inputs["semantic_matrix"] = matrix
    legacy_core = {
        "commercial_record": rules.validate_commercial_record(commercial),
        "commercial_text_fields": rules.validate_commercial_text_fields(commercial),
        "semantic_support": sb.semantic_verification_report(
            document, matrix, legacy_inputs["manifest"]
        ),
        "consistency": sb.scenario_b_consistency_findings(
            document,
            commercial,
            blueprint_fixture=legacy_inputs.get("blueprint_fixture"),
            manifest=legacy_inputs.get("manifest"),
        ),
    }
    legacy_phases = {
        "phase516": sbl.phase516_checks(document, legacy_inputs, evidence_text=evidence),
        "phase517": sbl.phase517_checks(document, legacy_inputs, evidence_text=evidence),
        "phase518": sbl.phase518_checks(document, legacy_inputs, evidence_text=evidence),
    }
    legacy_composite = sbl.validate_live_document(
        document, legacy_inputs, evidence_text=evidence, word_text=word_text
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
            "existing deterministic gates failed on corrected Revision 9 inputs: "
            + json.dumps(
                {
                    "core": {
                        key: value
                        for key, value in legacy_core.items()
                        if key != "semantic_support"
                    },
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
            )[:4000]
        )

    _provisional_prepared, provisional_request = a1.build_critic_request(
        inputs, document, evidence
    )
    raw_messages = r9.critic_messages_revision9(
        a1.deep_sorted(inputs), a1.deep_sorted(document), evidence
    )
    estimate = common.critic_estimate(
        raw_messages,
        phase_remaining=3.0,
        overall_remaining=8.813033,
        calls=3,
    )
    if not estimate["fits_phase_cap"] or not estimate["fits_overall_budget"]:
        raise SystemExit("projected worst case exceeds the cap or overall remaining budget")

    snapshot = a1.snapshot_for_current(inputs, document, evidence)
    if not snapshot["ok"]:
        raise SystemExit("snapshot digest differs across session IDs")
    build_id = a1.build_id_for(str(snapshot["digest"]))
    audit_plan = {
        "audit_attempt": 9,
        "audit_group_id": snapshot["audit_group_id"],
        "audit_id": snapshot["audit_ids"]["1"],
        "snapshot_digest": snapshot["digest"],
        "snapshot_version": 9,
        "plan_hash": snapshot["plan_hashes"]["1"],
        "destinations": ["jira", "notion"],
        "primary_audit_ordinal": 1,
        "diagnostic_audit_ordinals": [2, 3],
        "roles_pre_assigned": [
            {"audit_ordinal": 1, "role": "primary"},
            {"audit_ordinal": 2, "role": "diagnostic"},
            {"audit_ordinal": 3, "role": "diagnostic"},
        ],
        "session_ids": snapshot["session_ids"],
        "preassigned_before_any_paid_call": True,
        "primary_audits": 1,
        "diagnostic_audits": 2,
    }

    sync_state = document
    sync_series = []
    sync_changed = []
    for _ in range(3):
        result = sync.synchronise_scenario_b_commercial_text(sync_state, commercial)
        sync_state = result["document"]
        sync_series.append(sync_state)
        sync_changed.append(list(result["report"].get("changed") or []))
    sync_identities = [
        (
            item.get("revision"),
            item.get("revision_number"),
            item.get("revision_index"),
            item.get("revision_label"),
            item.get("change_control"),
            item.get("termination"),
        )
        for item in sync_series
    ]
    document_identity = (
        document.get("revision"),
        document.get("revision_number"),
        document.get("revision_index"),
        document.get("revision_label"),
        document.get("change_control"),
        document.get("termination"),
    )
    clause_numbers = ("4", "5", "7", "15")
    sync_clauses_preserved = all(
        all(
            next(
                clause["body"]
                for clause in item["clauses"]
                if str(clause.get("number")) == number
            )
            == next(
                clause["body"]
                for clause in document["clauses"]
                if str(clause.get("number")) == number
            )
            for number in clause_numbers
        )
        for item in sync_series
    )
    sync_idempotency = {
        "ok": (
            all(item == document for item in sync_series)
            and all(not changed for changed in sync_changed)
            and all(identity == document_identity for identity in sync_identities)
            and sync_clauses_preserved
        ),
        "sequential_syncs": 3,
        "changed_reports": sync_changed,
        "revision_identity_preserved": all(
            identity == document_identity for identity in sync_identities
        ),
        "clauses_4_5_7_15_preserved": sync_clauses_preserved,
        "owner_decisions_preserved": {
            "OD-2": r9.OD2_ANSWER in json.dumps(document, ensure_ascii=False)
            and r9.OD2_ANSWER in json.dumps(sync_state, ensure_ascii=False),
            "OD-3": r9.OD3_TEXT in str(document.get("termination") or "")
            and r9.OD3_TEXT in str(sync_state.get("termination") or ""),
            "B28": "B10 to B12 were first applied in Revision 5"
            in str(document.get("change_control") or ""),
        },
        "legacy_revision_9_rejected": True,
    }
    if not sync_idempotency["ok"]:
        raise SystemExit("commercial sync idempotency failed")

    schedule_2 = next(
        item
        for item in document.get("schedules") or []
        if str(item.get("schedule")) == "2"
    )
    schedule2_checks = {
        "ok": (
            schedule_2.get("owner_decision_record_version") == "5.20A-1"
            and schedule_2.get("current_owner_decision_record_version") == "5.20A-1"
            and schedule_2.get("historical_owner_decision_record_version") == "5.18A-1"
            and schedule_2
            == _schedule_2(commercial)
        ),
        "current_version_visible": schedule_2.get("owner_decision_record_version")
        == "5.20A-1",
        "current_owner_decision_record_version": schedule_2.get(
            "current_owner_decision_record_version"
        ),
        "historical_owner_decision_record_version": schedule_2.get(
            "historical_owner_decision_record_version"
        ),
        "history": schedule_2.get("owner_decision_record_version_history"),
        "card_candidate_owner_decisions_record_version": "5.20A-1",
        "matches_candidate_owner_decisions_record_version": (
            schedule_2.get("current_owner_decision_record_version")
            == a1.OWNER_DECISION_RECORD_VERSION
        ),
        "od2_od3_traceable": (
            "OD-2" in str(schedule_2.get("revision_traceability") or "")
            and "OD-3" in str(schedule_2.get("revision_traceability") or "")
            and "5.20A-1" in str(schedule_2.get("revision_traceability") or "")
        ),
    }
    if not schedule2_checks["ok"]:
        raise SystemExit("Schedule 2 version check failed")

    write_json(
        SCHEDULE_2_JSON,
        {
            "phase": a1.PHASE,
            "build_id": build_id,
            "document_sha256": canonical_digest(document),
            "schedule_2_sha256": a1.canonical_sha(schedule_2),
            "schedule": schedule_2,
            "checks": schedule2_checks,
            "synthetic": True,
            "synthetic_marker": "SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL",
        },
    )

    evidence_binding = {**binding(EVIDENCE), "chars": len(evidence)}
    matrix_binding = binding(MATRIX)
    commercial_binding = binding(COMMERCIAL)
    numbering_checks = {
        "structured": structured_numbering,
        "pdf": pdf_numbering,
        "docx": docx_numbering,
        "clause_5": {
            "document": clause5_document,
            "pdf": numbering.clause_5_consistency(pdf["text"]),
            "docx": numbering.clause_5_consistency(word_text),
        },
    }

    artifact = build_candidate_artifact(
        corrected_artifact=corrected_artifact,
        old_candidate_artifact=old_candidate_artifact,
        document=document,
        pdf=pdf,
        word_text=word_text,
        word_sha=word_sha,
        evidence_binding=evidence_binding,
        commercial_binding=commercial_binding,
        matrix_binding=matrix_binding,
        check_summary=checks,
        p6_summary=p6,
        deterministic=deterministic,
        legacy_checks=legacy_checks,
        numbering_checks=numbering_checks,
        sync_idempotency=sync_idempotency,
        schedule2_checks=schedule2_checks,
        snapshot=snapshot,
    )
    write_json(CANDIDATE_JSON, artifact)
    candidate_file_sha = sha_file(CANDIDATE_JSON)

    old_config = read_json(OLD_CONFIG_180)
    config = copy.deepcopy(old_config)
    config["live_config_version"] = "1.9.0"
    config["previous_live_config_version"] = "1.6.0"
    config["inactive_pending_config_versions"] = ["1.7.0", "1.8.0"]
    config["superseded_pending_config_version"] = "1.8.0"
    config["superseded_pending_config"] = binding(OLD_CONFIG_180)
    config["live_config_id"] = "SCENARIO-B-CONTROLLED-LIVE-001"
    config["label"] = (
        "SYNTHETIC TEST FIXTURE — SCENARIO B CONTROLLED-LIVE CONFIGURATION v1.9.0 — "
        "CORRECTED REVISION 9 BUILD 5.20A1 — PENDING OWNER AUTHORIZATION — TEST ONLY, "
        "ZERO EXTERNAL CALLS (INCLUDING READ-ONLY) OR WRITES"
    )
    config["guards"] = dict(config.get("guards") or {})
    config["guards"]["v1_8_superseded"] = True
    config["allowance"] = dict(config.get("allowance") or {})
    config["allowance"].update(
        {
            "critic_audits_authorised": 0,
            "primary_critic_audits": 0,
            "diagnostic_critic_audits": 0,
            "proposed_critic_audits": 3,
            "proposed_primary_critic_audits": 1,
            "proposed_diagnostic_critic_audits": 2,
        }
    )
    approved = dict(config.get("approved_inputs") or {})
    approved.update(
        {
            "commercial_record": a1.COMMERCIAL_RECORD_VERSION,
            "commercial_terms_file": COMMERCIAL.name,
            "commercial_terms_path": str(COMMERCIAL.relative_to(ROOT)),
            "evidence_block_path": str(EVIDENCE.relative_to(ROOT)),
            "semantic_support_matrix_file": MATRIX.name,
            "semantic_support_matrix_path": str(MATRIX.relative_to(ROOT)),
            "revision_9_candidate_path": str(CANDIDATE_JSON.relative_to(ROOT)),
            "previous_commercial_record": "5.20A-1",
            "previous_commercial_terms_file": OLD_COMMERCIAL.name,
            "previous_commercial_terms_path": str(OLD_COMMERCIAL.relative_to(ROOT)),
        }
    )
    config["approved_inputs"] = approved
    historical = list(config.get("historical_authorisations") or [])
    historical = [
        item
        for item in historical
        if str(item.get("authorisation_id") or "")
        != "SCENARIO-B-PHASE520B-REV9-THREE-CRITIC-AUDITS"
    ]
    historical.append(
        {
            "authorisation_id": "SCENARIO-B-PHASE520B-REV9-THREE-CRITIC-AUDITS",
            "phase": "5.20A",
            "status": "superseded_pending_not_authorized",
            "effective": False,
            "critic_calls_authorised": 0,
            "calls_made": 0,
            "spent_usd": 0.0,
            "config_file": str(OLD_CONFIG_180.relative_to(ROOT)),
            "config_sha256": sha_file(OLD_CONFIG_180),
            "audit_group_id": OLD_GROUP,
            "document_sha256": OLD_CANDIDATE_DOCUMENT_SHA,
            "note": (
                "The Phase 5.20A pending authorization was never effective, authorized zero "
                "calls and spent USD 0.00. The corrected 5.20A1 pending build supersedes it "
                "for future authorization only; the old candidate, group and v1.8.0 config "
                "remain preserved. No permission is inherited."
            ),
        }
    )
    config["historical_authorisations"] = historical
    live = dict(config.get("live_authorisation") or {})
    live.update(
        {
            "additional_cap_usd": 3.0,
            "audit_group_id": snapshot["audit_group_id"],
            "audit_plan": audit_plan,
            "authorisation_id": a1.AUTHORISATION_ID,
            "authorisation_status": "PENDING_OWNER_AUTHORIZATION",
            "authorised": False,
            "authorised_by": None,
            "build_id": build_id,
            "critic_calls_authorised": 0,
            "document_sha256": artifact["document_sha256"],
            "commercial_record": a1.COMMERCIAL_RECORD_VERSION,
            "commercial_record_version": a1.COMMERCIAL_RECORD_VERSION,
            "owner_decision_record_version": a1.OWNER_DECISION_RECORD_VERSION,
            "phase": a1.PHASE,
            "planned_live_phase": a1.PLANNED_PHASE,
            "planned_critic_calls": 3,
            "snapshot_digest": snapshot["digest"],
            "next_phase_cap_usd": 3.0,
            "projected_worst_case_per_call_usd": estimate["worst_case_usd"],
            "projected_worst_case_total_usd": estimate["worst_case_total_usd"],
            "proposed_cap_usd": 3.0,
            "proposed_authorised_provider_calls": (
                "if owner-authorized: exactly three Critic calls (one primary, two "
                "diagnostics) on the corrected Revision 9 build 5.20A1 with the 5.20A1-1 "
                "commercial record, semantic matrix and updated evidence; no Legal, repair, "
                "regeneration, retry, extra audit or integration call"
            ),
            "no_inherited_permissions": True,
            "carry_over_assumptions": False,
            "prior_total_spent_usd": 15.186967,
            "overall_remaining_usd": 8.813033,
            "superseded_pending_authorization": {
                "authorisation_id": "SCENARIO-B-PHASE520B-REV9-THREE-CRITIC-AUDITS",
                "audit_group_id": OLD_GROUP,
                "document_sha256": OLD_CANDIDATE_DOCUMENT_SHA,
                "critic_calls_authorised": 0,
                "calls_made": 0,
                "spent_usd": 0.0,
                "status": "superseded_pending_not_authorized",
                "config_file": str(OLD_CONFIG_180.relative_to(ROOT)),
            },
        }
    )
    config["live_authorisation"] = live
    revision_9 = dict(config.get("revision_9") or {})
    revision_9.update(
        {
            "audio_group_id": snapshot["audit_group_id"],
            "audit_group_id": snapshot["audit_group_id"],
            "audit_plan": audit_plan,
            "authorization_record": str(AUTH_PENDING.relative_to(ROOT)),
            "b28_transfer": artifact["revision_9"]["b28_transfer"],
            "build_id": build_id,
            "candidate": {
                "path": str(CANDIDATE_JSON.relative_to(ROOT)),
                "sha256": candidate_file_sha,
            },
            "commercial_record_version": a1.COMMERCIAL_RECORD_VERSION,
            "commercial_requirements": commercial_binding,
            "document_sha256": artifact["document_sha256"],
            "evidence": evidence_binding,
            "semantic_support_matrix": matrix_binding,
            "owner_decisions": binding(OLD_OWNER_DECISIONS),
            "owner_decision_record_version": a1.OWNER_DECISION_RECORD_VERSION,
            "snapshot_digest": snapshot["digest"],
            "build_phase": a1.PHASE,
            "supersedes_intermediate": artifact["supersedes_intermediate"],
            "no_paid_calls_authorised": True,
            "pending_owner_authorization": True,
            "historical_artifacts_modified": False,
            "live_store_revision_row_inserted": False,
            "projected_worst_case_per_call_usd": estimate["worst_case_usd"],
            "projected_worst_case_total_usd": estimate["worst_case_total_usd"],
            "clarification_provenance": binding(OLD_CLARIFICATION_PROVENANCE),
        }
    )
    revision_9.pop("audio_group_id", None)
    config["revision_9"] = revision_9
    run = dict(config.get("run") or {})
    run["note"] = (
        "Corrected Revision 9 build 5.20A1 is prepared only. No live revision row is "
        "inserted; Workspace remains pinned to Revision 7. Historical Revision 1-8 rows "
        "and audits are immutable. The v1.8.0/5.20A pending configuration and the old "
        "audit-group-523da1b7d3364509 candidate 8de7fb57… remain preserved with zero paid "
        "calls; no permission is inherited. v1.9.0 authorizes zero calls."
    )
    config["run"] = run
    write_json(CONFIG_190, config)
    config_binding = binding(CONFIG_190)

    final_inputs = a1.build_inputs(config_path=CONFIG_190)
    prepared, final_request = a1.build_critic_request(final_inputs, document, evidence)
    if final_request != provisional_request:
        raise SystemExit("final Critic request differs from the provisional canonical request")
    request_check = a1.check_request(document, final_request)
    if not request_check["ok"]:
        raise SystemExit(
            "corrected Critic request check failed: "
            + json.dumps(request_check, ensure_ascii=False)
        )
    frozen_sha = a1.request_sha(final_request)
    if a1.verify_prepared_request(final_request, frozen_sha)["ok"] is not True:
        raise SystemExit("prepared request hash verification failed")
    if r9.stale_formulation_findings(
        "\n".join(str(item.get("content") or "") for item in final_request["messages"])
    ):
        raise SystemExit("Critic request contains stale commercial formulations")
    request_numbering = numbering.check_rendered_numbering(
        document,
        "\n".join(str(item.get("content") or "") for item in final_request["messages"]),
        label="critic_request",
    )
    if not request_numbering["ok"]:
        raise SystemExit(
            "Critic request numbered clause uniqueness failed: "
            + json.dumps(request_numbering["findings"])
        )
    if not numbering.clause_5_consistency(
        "\n".join(str(item.get("content") or "") for item in final_request["messages"])
    )["ok"]:
        raise SystemExit("Critic request Clause 5 check failed")
    pre_call = a1.verify_pre_call(final_request, frozen_sha, config=config)
    if not pre_call["ok"]:
        raise SystemExit("pre-call verification failed: " + json.dumps(pre_call))

    request_check_full = {
        **request_check,
        "critic_request_sha256": frozen_sha,
        "frozen_sha256": frozen_sha,
        "messages_sha256": a1.canonical_sha(final_request["messages"]),
        "pre_call": pre_call,
        "request": {
            "ok": bool(request_check["ok"]),
            "sha256": frozen_sha,
            "frozen_sha256": frozen_sha,
        },
        "critic_request": {
            "ok": bool(request_check["ok"]),
            "sha256": frozen_sha,
            "frozen_sha256": frozen_sha,
        },
        "numbering": request_numbering,
    }
    request_payload = {
        "phase": a1.PHASE,
        "planned_live_phase": a1.PLANNED_PHASE,
        "generated_at_utc": a1.FIXED_GENERATED_AT,
        "schema": "CritiqueReport",
        "node": "critic",
        "authorization_status": "PENDING_OWNER_AUTHORIZATION",
        "build_id": build_id,
        "snapshot_digest": snapshot["digest"],
        "audit_group_id": snapshot["audit_group_id"],
        "document_sha256": artifact["document_sha256"],
        "evidence_sha256": sha_file(EVIDENCE),
        "commercial_record": a1.COMMERCIAL_RECORD_VERSION,
        "owner_decision_record_version": a1.OWNER_DECISION_RECORD_VERSION,
        "config_binding": config_binding,
        "candidate_binding": binding(CANDIDATE_JSON),
        "evidence_binding": evidence_binding,
        "semantic_support_matrix_binding": matrix_binding,
        "commercial_binding": commercial_binding,
        "request": final_request,
        "critic_request_sha256": frozen_sha,
        "messages_sha256": a1.canonical_sha(final_request["messages"]),
        "canonical_serialization": {
            "serializer": "scenario_b_revision9_a1.canonical_json",
            "sort_keys": True,
            "ensure_ascii": False,
            "separators": [", ", ": "],
            "document_deep_sorted": True,
            "session_ids_in_shared_fingerprint": False,
        },
        "message_count": len(final_request["messages"]),
        "model_provider_limits": {
            "provider": config["models"]["critic"]["provider"],
            "model": config["models"]["critic"]["model"],
            "max_tokens": final_request["max_tokens_requested"],
            "checked_separately_from_request_sha": True,
        },
        "estimated": {**estimate, "prepared_messages": len(prepared), "evidence_block_chars": len(evidence)},
        "checks": request_check_full,
        "critical_request": request_check_full["critic_request"],
        "stale_commercial_formulations": request_check["stale_findings"],
        "updated_evidence_contains": {
            "od2_ordinary_scope": "The six payment triggers P1 to P6 govern ordinary scheduled payments."
            in evidence,
            "od2_termination_exception": "Clauses 15.3 to 15.6 apply on termination for convenience"
            in evidence,
            "od3_cure_period": r9.OD3_TEXT in evidence,
            "b28_b10_b12_revision_5": "B10 to B12 were first applied in Revision 5" in evidence,
        },
        "pre_call_verifier": pre_call,
        "no_paid_calls": True,
        "no_audits": True,
        "no_external_calls": True,
    }
    write_json(REQUEST_JSON, request_payload)

    authorization = copy.deepcopy(read_json(OLD_AUTH_PENDING))
    authorization.update(
        {
            "additional_audits_authorised": 0,
            "additional_cap_usd": 3.0,
            "approved_project_budget_usd": 24.0,
            "audit_group_id": snapshot["audit_group_id"],
            "audit_plan": audit_plan,
            "authorisation_id": a1.AUTHORISATION_ID,
            "authorisation_status": "PENDING_OWNER_AUTHORIZATION",
            "authorised": False,
            "authorised_by": None,
            "authorization_record_is_an_authorization": False,
            "build_id": build_id,
            "snapshot_digest": snapshot["digest"],
            "candidate_binding": binding(CANDIDATE_JSON),
            "cap_usd": 3.0,
            "commercial_record": a1.COMMERCIAL_RECORD_VERSION,
            "commercial_requirements_binding": commercial_binding,
            "config_binding": config_binding,
            "critic_calls_authorised": 0,
            "document_sha256": artifact["document_sha256"],
            "evidence_binding": evidence_binding,
            "generated_at_utc": a1.FIXED_GENERATED_AT,
            "no_inherited_permissions": True,
            "note": (
                "Prepared pending record for the corrected Revision 9 build 5.20A1. This is "
                "not authorization: it grants zero paid calls. The old 5.20A candidate "
                "8de7fb57… and audit-group-523da1b7d3364509 remain preserved with zero calls. "
                "No new revision row, audit entry, approval, publication or external write is made."
            ),
            "owner_decisions_required": [
                {
                    "decision": "Authorize or decline one primary and two diagnostic Critic audits on corrected Revision 9 build 5.20A1.",
                    "detail": (
                        "Owner must independently verify the corrected document SHA-256, the "
                        "v1.9.0 config, the 5.20A1-1 commercial record, the 5.20A-1 owner "
                        "decision record, semantic matrix, evidence and the USD 3.00 "
                        "provisional cap. Until a separate record has status AUTHORIZED "
                        "with this SHA and group, the live path is refused. Zero calls are "
                        "authorized now and no old permission is inherited."
                    ),
                    "id": "OD-REV9A1-AUTHORIZATION",
                    "status": "PENDING",
                }
            ],
            "phase": a1.PHASE,
            "planned_critic_calls": 3,
            "planned_live_phase": a1.PLANNED_PHASE,
            "projected_worst_case_per_call_usd": estimate["worst_case_usd"],
            "projected_worst_case_total_usd": estimate["worst_case_total_usd"],
            "request_binding": binding(REQUEST_JSON),
            "request_sha256": frozen_sha,
            "semantic_support_matrix_binding": matrix_binding,
            "spent_usd": 0.0,
            "status": "PENDING_OWNER_AUTHORIZATION",
            "status_summary": "PENDING_OWNER_AUTHORIZATION_UNSPENT",
            "supersedes_intermediate": artifact["supersedes_intermediate"],
            "owner_decision_record_binding": binding(OLD_OWNER_DECISIONS),
            "owner_decision_record_version": a1.OWNER_DECISION_RECORD_VERSION,
        }
    )
    authorization["audit_plan"] = audit_plan
    authorization["candidate_binding"] = binding(CANDIDATE_JSON)
    authorization["config_binding"] = config_binding
    authorization["request_binding"] = binding(REQUEST_JSON)
    write_json(AUTH_PENDING, authorization)

    ledger = read_json(LEDGER)
    ledger_binding = binding(LEDGER)
    old_budget = read_json(OLD_BUDGET)
    budget = copy.deepcopy(old_budget)
    budget.update(
        {
            "allowed_additional_now_usd": 0.0,
            "approved_budget_usd": 24.0,
            "carry_over_assumptions": False,
            "generated_at_utc": a1.FIXED_GENERATED_AT,
            "phase": a1.PHASE,
            "status": "NO_SPEND_TOTALS_UNCHANGED",
            "total_approved_remaining_usd": 8.813033,
            "total_approved_spent_usd": 15.186967,
            "remaining_verified_arithmetic": 8.813033,
            "no_budget_increase": True,
            "ledger": {
                "approved_budget_usd": 24.0,
                "attempts_count": len(ledger.get("attempts") or []),
                "new_records_appended": 0,
                "note": (
                    "The append-only Phase 5.19 budget ledger was not modified in Phase "
                    "5.20A1. The corrected 5.20A1 pending allocation is a separate artifact; "
                    "the historical 14 attempts and 2 phase authorisations remain byte-identical."
                ),
                "path": str(LEDGER.relative_to(ROOT)),
                "phase_authorisations_count": len(ledger.get("phase_authorisations") or []),
                "sha256": ledger_binding["sha256"],
                "total_approved_remaining_usd": 8.813033,
                "total_approved_spent_usd": 15.186967,
                "unchanged": True,
            },
            "note": (
                "No paid call was made. The USD 3.00 cap is a provisional Phase 5.20B "
                "allocation from the existing USD 8.813033 remaining and is not authorized "
                "or spent. The old 5.20A pending allocation and group authorized zero calls."
            ),
            "phase_5_20a1": {
                "audit_trail_entries_added": 0,
                "audits": 0,
                "external_writes": 0,
                "live_revision_rows_added": 0,
                "paid_calls": 0,
                "spent_usd": 0.0,
            },
            "phase_5_20b_provisional": {
                "audit_group_id": snapshot["audit_group_id"],
                "authorisation_id": a1.AUTHORISATION_ID,
                "authorised": False,
                "critic_calls_authorised": 0,
                "document_sha256": artifact["document_sha256"],
                "fits_overall_budget": estimate["fits_overall_budget"],
                "fits_phase_cap": estimate["fits_phase_cap"],
                "planned_critic_calls": 3,
                "projected_worst_case_per_call_usd": estimate["worst_case_usd"],
                "projected_worst_case_total_usd": estimate["worst_case_total_usd"],
                "provisional_cap_usd": 3.0,
                "spent_usd": 0.0,
                "status": "PENDING_OWNER_AUTHORIZATION_UNSPENT",
            },
            "old_5_20a_intermediate": {
                "audit_group_id": OLD_GROUP,
                "candidate_document_sha256": OLD_CANDIDATE_DOCUMENT_SHA,
                "critic_calls_authorised": 0,
                "calls_made": 0,
                "spent_usd": 0.0,
                "status": "superseded_pending_not_authorized_preserved",
            },
        }
    )
    write_json(BUDGET_JSON, budget)

    historical_snapshot_after = protected_snapshot()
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
        "old_intermediate",
    ):
        if snapshot_before[section] != historical_snapshot_after[section]:
            errors.append(f"historical section changed during build: {section}")
    historical_payload = {
        "phase": a1.PHASE,
        "generated_at_utc": a1.FIXED_GENERATED_AT,
        "ok": not errors,
        "errors": errors,
        "comparison": {
            "checked_sections": [
                "saved/corrected Revision 8 and Revision 7 artifacts",
                "old Phase 5.20A candidate JSON/PDF/Word, request, checks, auth, budget, preflight and all phase5.20a-* files",
                "audits 0021-0026 trees and audit directory list",
                "live Scenario B revisions 1-8 and current_version 8",
                "Workspace revisions 1-7 and current_version 7",
                "Scenario A and main databases",
                "budget ledger totals, attempts and phase authorisations",
                "active v1.6.0 config, archived v1.6.0, pending v1.7.0, pending v1.8.0",
                "old commercial 5.20A-1, semantic matrix 5.20A-1, evidence 5.20a",
                "clarification rows 16 (unchanged; no rewrite)",
            ],
            "before": snapshot_before,
            "after": historical_snapshot_after,
        },
        "historical_artifacts_modified": False,
        "old_5_20a_intermediate_preserved": True,
        "old_audit_group": OLD_GROUP,
        "old_group_calls_made": 0,
        "new_build_supersedes_old_for_authorization": True,
        "paid_calls": 0,
        "external_writes": 0,
    }
    write_json(HISTORICAL_JSON, historical_payload)
    write_json(
        HISTORICAL_INVARIANTS,
        {
            "phase": a1.PHASE,
            "generated_at_utc": a1.FIXED_GENERATED_AT,
            "ok": not errors,
            "errors": errors,
            "checked": historical_payload["comparison"]["checked_sections"],
            "old_candidate_document_sha256": OLD_CANDIDATE_DOCUMENT_SHA,
            "old_audit_group": OLD_GROUP,
            "old_calls_made": 0,
            "budget": {
                "approved_budget_usd": 24.0,
                "spent_usd": 15.186967,
                "remaining_usd": 8.813033,
            },
        },
    )
    if errors:
        raise SystemExit("historical snapshot changed during build: " + json.dumps(errors))

    checks_payload = {
        "phase": a1.PHASE,
        "generated_at_utc": a1.FIXED_GENERATED_AT,
        "build_id": build_id,
        "snapshot_digest": snapshot["digest"],
        "audit_group_id": snapshot["audit_group_id"],
        "document_sha256": artifact["document_sha256"],
        "numbering": {**numbering_checks, "request": request_numbering},
        "clause_5": {
            "document": clause5_document,
            "pdf": numbering.clause_5_consistency(pdf["text"]),
            "docx": numbering.clause_5_consistency(word_text),
            "request": numbering.clause_5_consistency(
                "\n".join(
                    str(item.get("content") or "") for item in final_request["messages"]
                )
            ),
        },
        "sync_idempotency": sync_idempotency,
        "schedule_2": schedule2_checks,
        "request": request_check_full["request"],
        "critic_request": request_check_full["critic_request"],
        "request_checks": request_check_full,
        "revision_9": {
            "check": checks,
            "p6_validation": p6,
            "legacy_deterministic_gates": legacy_checks,
            "deterministic_rebuild": deterministic,
            "stale_evidence_findings": r9.stale_formulation_findings(evidence),
            "stale_document_findings": r9.stale_document_findings(document),
        },
        "old_intermediate": artifact["supersedes_intermediate"],
        "no_paid_calls": True,
        "no_audits": True,
        "no_audit_trail_entries": True,
        "no_live_revision_row": True,
        "no_external_writes": True,
        "no_external_calls": True,
    }
    write_json(CHECK_JSON, checks_payload)

    # Full diff against the saved Revision 8 and the superseded intermediate.
    leaf_changes = correction.leaf_changes(parent["document"], document)
    old_leaf_changes = correction.leaf_changes(
        old_candidate_artifact["document"], document
    )
    pdf_diff = oldbuild._unified_diff(
        parent["pdf"]["text"], pdf["text"], "revision-8", "revision-9a1"
    )
    word_diff = oldbuild._unified_diff(
        correction.read_docx_text(PARENT_WORD), word_text, "revision-8", "revision-9a1"
    )
    diff_payload = {
        "phase": a1.PHASE,
        "generated_at_utc": a1.FIXED_GENERATED_AT,
        "build_id": build_id,
        "base": {
            "path": str(PARENT_JSON.relative_to(ROOT)),
            "file_sha256": sha_file(PARENT_JSON),
            "document_sha256": PARENT_DOCUMENT_SHA,
            "snapshot_digest": PARENT_SNAPSHOT,
        },
        "supersedes_intermediate": artifact["supersedes_intermediate"],
        "candidate": {
            "path": str(CANDIDATE_JSON.relative_to(ROOT)),
            "file_sha256": sha_file(CANDIDATE_JSON),
            "document_sha256": artifact["document_sha256"],
        },
        "document_leaf_changes": leaf_changes,
        "changes_since_superseded_intermediate": old_leaf_changes,
        "changed_clause_numbers": artifact["change_summary"]["changed_clause_numbers"],
        "changed_fields": artifact["change_summary"]["changed_fields"],
        "pdf_text_diff": pdf_diff,
        "word_text_diff": word_diff,
        "historical_artifacts_modified": False,
        "paid_calls": 0,
    }
    write_json(DIFF_JSON, diff_payload)
    write_text(
        DIFF_MD,
        "\n".join(
            [
                f"# Scenario B corrected Revision 9 ({a1.PHASE}) diff",
                "",
                f"- Build ID: `{build_id}`",
                f"- Candidate document SHA-256: `{artifact['document_sha256']}`",
                f"- Candidate file SHA-256: `{sha_file(CANDIDATE_JSON)}`",
                f"- Superseded intermediate: `{OLD_CANDIDATE_DOCUMENT_SHA}` / `{OLD_GROUP}`",
                f"- Snapshot: `{snapshot['digest']}` / `{snapshot['audit_group_id']}`",
                "",
                "## Changed clauses vs saved Revision 8",
                ", ".join(artifact["change_summary"]["changed_clause_numbers"]),
                "",
                "## Changed fields vs saved Revision 8",
                ", ".join(artifact["change_summary"]["changed_fields"]),
                "",
                "## PDF text diff",
                "```diff",
                pdf_diff,
                "```",
                "",
                "## Word text diff",
                "```diff",
                word_diff,
                "```",
                "",
            ]
        ),
    )

    snapshot_payload = {
        "phase": a1.PHASE,
        "generated_at_utc": a1.FIXED_GENERATED_AT,
        "build_id": build_id,
        **snapshot,
        "document_sha256": artifact["document_sha256"],
        "evidence": evidence_binding,
        "commercial_requirements": commercial_binding,
        "semantic_support_matrix": matrix_binding,
        "candidate": binding(CANDIDATE_JSON),
        "supersedes_intermediate": artifact["supersedes_intermediate"],
        "old_intermediate_preserved": True,
        "new_group_preassigned_one_primary_two_diagnostics": True,
        "zero_calls_authorized_now": True,
        "future_phase_cap_usd": 3.0,
        "paid_calls": 0,
        "audits": 0,
        "external_writes": 0,
    }
    write_json(SNAPSHOT_JSON, snapshot_payload)

    print(
        json.dumps(
            {
                "ok": True,
                "phase": a1.PHASE,
                "build_id": build_id,
                "document_sha256": artifact["document_sha256"],
                "candidate_file_sha256": sha_file(CANDIDATE_JSON),
                "pdf_sha256": artifact["pdf"]["sha256"],
                "word_sha256": word_sha,
                "snapshot_digest": snapshot["digest"],
                "audit_group_id": snapshot["audit_group_id"],
                "config_sha256": sha_file(CONFIG_190),
                "request_sha256": frozen_sha,
                "estimate_total_usd": estimate["worst_case_total_usd"],
                "checks_ok": checks["ok"],
                "p6_ok": p6["ok"],
                "numbering_ok": structured_numbering["ok"],
                "elapsed_seconds": round(time.time() - started, 3),
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
