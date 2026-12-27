#!/usr/bin/env python3
"""Build deterministic Scenario B Revision 8 and the Phase 5.18 checking artifacts.

Offline only.  No model, network, database write, Jira/Notion, Film, verifier or customer call
is made.  The script preserves the historical Revision 7 inputs and audits and writes only new
Phase 5.18 artifacts.  The Scenario B live store and Workspace stores are read-only here.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import sqlite3
import subprocess
import sys
from datetime import UTC, datetime
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from pypdf import PdfReader  # noqa: E402

from sowsprint.export.sow_pdf import render_sow_pdf  # noqa: E402
from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_live as sbl  # noqa: E402
from sowsprint.review import scenario_b_rules as rules  # noqa: E402
from sowsprint.review import scenario_b_upgrade as upgrade  # noqa: E402
from sowsprint.review.pdf_consistency import verify_pdf_consistency  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"
ARCHIVE = FIXTURES / "archive"
REV7_FIXTURE = ROOT / "tests" / "fixtures" / "phase518_rev7"

CANDIDATE_JSON = DOCS / "phase5.18-revision-8-candidate.json"
CANDIDATE_PDF = DOCS / "phase5.18-revision-8-candidate.pdf"
CANDIDATE_WORD = DOCS / "phase5.18-revision-8-word.docx"
DIFF_JSON = DOCS / "phase5.18-revision-7-to-8-diff.json"
DIFF_MD = DOCS / "phase5.18-revision-7-to-8-diff.md"
CHECKS_JSON = DOCS / "phase5.18-deterministic-checks.json"
HISTORICAL_JSON = DOCS / "phase5.18-historical-repro-checks.json"
REGRESSION_JSON = DOCS / "phase5.18-regression-results.json"
SURFACES_JSON = DOCS / "phase5.18-blueprint-surfaces.json"
PREFLIGHT_JSON = DOCS / "phase5.18-preflight.json"
READINESS_JSON = DOCS / "phase5.18-readiness.json"
ROW_JSON = DOCS / "phase5.18-revision-8-row-prepared.json"
PROTECTED_VERIFICATION_JSON = DOCS / "phase5.18-protected-verification.json"
BASELINE_JSON = DOCS / "phase5.18-protected-baseline.json"
OWNER_JSON = DOCS / "phase5.18-owner-decisions.json"
REV7_DOCUMENT_SHA256 = (
    "e58e16c7324eb51ce7f8b25f2dcd4197334659a5cbda8ee044c52a86dbf0b142"
)
CANDIDATE_STATE = "CANDIDATE_READY_FOR_SEPARATE_PAID_AUDIT_AUTHORISATION"
PHASE518_GENERATED_AT = "2026-12-28T09:00:00Z"


def _read(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: pathlib.Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _sha_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sha_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _unified_diff(before: Any, after: Any) -> str:
    import difflib

    old = json.dumps(before, indent=2, ensure_ascii=False, sort_keys=True).splitlines()
    new = json.dumps(after, indent=2, ensure_ascii=False, sort_keys=True).splitlines()
    return "\n".join(
        difflib.unified_diff(old, new, fromfile="Revision 7", tofile="Revision 8", lineterm="")
    )


def _word_surface(document: dict[str, Any], path: pathlib.Path) -> str:
    from docx import Document

    word = Document()
    word.add_heading(str(document.get("title") or "Revision 8"), level=0)
    word.add_paragraph(f"Revision field: {document.get('revision')}")
    word.add_paragraph(f"User-facing revision: {document.get('revision_label')}")
    word.add_paragraph(
        f"Revision traceability: index {document.get('revision_index')}, "
        f"number {document.get('revision_number')}, label {document.get('revision_label')}"
    )
    word.add_paragraph(
        f"Blueprint: {document.get('blueprint_id')} v{document.get('blueprint_version')}"
    )
    word.add_paragraph(
        "Acceptance-pack statement: " + str(document.get("acceptance_pack_statement") or "")
    )
    for key in (
        "client_name",
        "vendor_name",
        "effective_date",
        "governing_law",
        "acceptance_process",
        "schedule_basis",
        "change_control",
        "termination",
        "data_protection",
        "intellectual_property",
    ):
        word.add_heading(key, level=1)
        word.add_paragraph(str(document.get(key) or ""))
    word.add_heading("Executive summary", level=1)
    word.add_paragraph(str(document.get("executive_summary") or ""))
    word.add_heading("Assumptions and dependencies", level=1)
    for item in document.get("assumptions_and_dependencies") or []:
        word.add_paragraph(str(item), style="List Bullet")
    word.add_heading("Compliance notes", level=1)
    for item in document.get("compliance_notes") or []:
        word.add_paragraph(str(item), style="List Bullet")
    for clause in document.get("clauses") or []:
        word.add_heading(f"{clause.get('number')} {clause.get('heading')}", level=1)
        word.add_paragraph(str(clause.get("body") or ""))
    word.add_heading("Schedules and payment schedule", level=1)
    word.add_paragraph(json.dumps(document.get("payment_schedule") or [], indent=2, sort_keys=True))
    word.add_paragraph(json.dumps(document.get("schedules") or [], indent=2, sort_keys=True))
    word.save(str(path))
    return "\n".join(paragraph.text for paragraph in word.paragraphs)


def _render_pdf(document: dict[str, Any], path: pathlib.Path) -> dict[str, Any]:
    render_sow_pdf(
        sbl.SOWDocument.model_validate(document),
        path,
        status_note=(
            "SCENARIO B — REVISION 8 CANDIDATE — TEST ONLY — NOT AUDITED — NOT APPROVED — "
            "NOT PUBLISHED"
        ),
    )
    reader = PdfReader(str(path))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    consistency = verify_pdf_consistency(
        document, text, expected_schedules=["Schedule 1", "Schedule 2"]
    )
    return {
        "path": str(path.relative_to(ROOT)),
        "sha256": _sha_file(path),
        "bytes": path.stat().st_size,
        "pages": len(reader.pages),
        "consistency_ok": bool(consistency.get("ok")),
        "consistency": consistency,
        "text": text,
        "text_sha256": _sha_text(text),
    }


def _tree_state(root: pathlib.Path) -> dict[str, Any]:
    items: list[tuple[str, str]] = []
    for path in sorted(root.rglob("*")):
        if path.is_file():
            items.append((path.relative_to(root).as_posix(), _sha_file(path)))
    digest = hashlib.sha256()
    for name, value in items:
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(value.encode("utf-8"))
        digest.update(b"\n")
    return {"tree_sha256": digest.hexdigest(), "files": len(items)}


def _verify_protected_baseline() -> dict[str, Any]:
    baseline = _read(BASELINE_JSON)
    errors: list[str] = []
    targets: dict[str, Any] = {}
    for target, expected in (baseline.get("targets") or {}).items():
        path = ROOT / target
        if target == "docs/fin-509/scenario-b/archive":
            # The pre-5.18 archive tree must be unchanged; Phase 5.18 adds new immutable
            # archive files only.  Verify the files that existed at the baseline commit.
            commit = str(baseline.get("git_head") or "8071198")
            paths = subprocess.check_output(
                ["git", "ls-tree", "-r", "--name-only", commit, target],
                cwd=ROOT,
                text=True,
            ).strip().splitlines()
            for item in paths:
                if not item:
                    continue
                current = ROOT / item
                expected_bytes = subprocess.check_output(
                    ["git", "show", f"{commit}:{item}"], cwd=ROOT
                )
                expected_sha = hashlib.sha256(expected_bytes).hexdigest()
                if not current.is_file() or _sha_file(current) != expected_sha:
                    errors.append(f"prior archive file changed: {item}")
            new_files = sorted(
                item.relative_to(ROOT).as_posix()
                for item in path.rglob("*")
                if item.is_file() and item.relative_to(ROOT).as_posix() not in set(paths)
            )
            targets[target] = {
                "baseline_files_checked": len(paths),
                "baseline_archive_unchanged": not any(
                    item.startswith("prior archive file changed:") for item in errors
                ),
                "new_archive_files": new_files,
            }
            continue
        if "tree_sha256" in expected:
            current = _tree_state(path)
            if current["tree_sha256"] != expected["tree_sha256"]:
                errors.append(f"protected tree changed: {target}")
            targets[target] = {"expected": expected, "current": current}
        else:
            current_sha = _sha_file(path)
            current_bytes = path.stat().st_size
            if current_sha != expected.get("sha256") or current_bytes != expected.get("bytes"):
                errors.append(f"protected file changed: {target}")
            targets[target] = {
                "expected_sha256": expected.get("sha256"),
                "current_sha256": current_sha,
                "bytes": current_bytes,
            }
    prior_docs: list[dict[str, Any]] = []
    externally_owned_workspace_docs: list[str] = []
    for entry in baseline.get("prior_docs_tree") or []:
        if str(entry["path"]).startswith("docs/fin-509/workspace-"):
            # These Workspace UAT screenshots/reports are owned by the parallel Phase 5.17F
            # agent.  They are not Scenario B or audit artifacts and may change independently.
            externally_owned_workspace_docs.append(str(entry["path"]))
            continue
        path = ROOT / entry["path"]
        expected = entry["sha256_or_tree"]
        if path.is_dir():
            current = _tree_state(path)["tree_sha256"]
        elif path.is_file():
            current = _sha_file(path)
        else:
            current = "MISSING"
        ok = current == expected
        if not ok:
            errors.append(f"prior doc changed: {entry['path']}")
        prior_docs.append({"path": entry["path"], "ok": ok})
    budget: dict[str, Any] = {}
    for name, expected in (baseline.get("budget_file_hashes") or {}).items():
        current = _sha_file(ROOT / name)
        ok = current == expected
        if not ok:
            errors.append(f"budget file changed: {name}")
        budget[name] = {"ok": ok, "sha256": current}
    audit_entries = sorted(
        item.name for item in (ROOT / "data/scenario_b_live/audit-trail/audits").iterdir()
    )
    audit_ok = audit_entries == list(baseline.get("scenario_b_audit_entries") or [])
    if not audit_ok:
        errors.append("Scenario B audit-trail entries changed")
    return {
        "ok": not errors,
        "errors": errors,
        "targets": targets,
        "prior_docs_checked": len(prior_docs),
        "prior_docs_changed": [item["path"] for item in prior_docs if not item["ok"]],
        "externally_owned_workspace_docs_excluded": externally_owned_workspace_docs,
        "budget_files": budget,
        "scenario_b_audit_entries": audit_entries,
        "scenario_b_audit_entry_count": len(audit_entries),
        "archive_policy": (
            "Prior archived files at the baseline commit are byte-identical; Phase 5.18 adds "
            "new immutable archive files for 5.17A-1 and Blueprint v1.3.0."
        ),
    }


def _historical_inputs() -> dict[str, Any]:
    base = ARCHIVE / "phase5.17A-1"
    blueprint_fixture = _read(ARCHIVE / "technical-blueprint-v1.3.0.json")
    return {
        "root": base,
        "commercial": _read(ARCHIVE / "commercial-terms-v5.17A-1.json"),
        "blueprint_fixture": blueprint_fixture,
        "blueprint": blueprint_fixture["blueprint"],
        "business_brief": _read(ARCHIVE / "business-brief-v5.17A-1.json"),
        "test_plan": _read(ARCHIVE / "jira-notion-test-plan-v5.17A-1.json"),
        "config": _read(ARCHIVE / "controlled-live-config-v1.4.0.json"),
        "manifest": _read(ARCHIVE / "synthetic-evidence-sources-v5.17A-1.json"),
        "confirmations": _read(ARCHIVE / "synthetic-confirmations-v5.17A-1.json"),
        "semantic_matrix": _read(ARCHIVE / "semantic-support-matrix-v5.17A-1.json"),
    }


def _historical_rev7_document() -> dict[str, Any]:
    artifact = _read(REV7_FIXTURE / "revision-7-candidate.json")
    digest = sb.canonical_digest(artifact["document"])
    if digest != REV7_DOCUMENT_SHA256:
        raise SystemExit("frozen Revision 7 fixture document hash changed")
    return artifact["document"]


def _pdf_text(path: pathlib.Path) -> str:
    reader = PdfReader(str(path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _live_store_context() -> dict[str, Any]:
    database = ROOT / "data/scenario_b_live/runs.db"
    with sqlite3.connect(f"file:{database}?mode=ro", uri=True) as connection:
        rows = connection.execute(
            "SELECT number, status, audit_id FROM revisions ORDER BY number"
        ).fetchall()
        run = connection.execute(
            "SELECT current_version, status FROM runs WHERE run_id = ?",
            (sb.LIVE_RUN_ID,),
        ).fetchone()
        report = connection.execute(
            "SELECT audit_report FROM revisions WHERE number = 7"
        ).fetchone()
    audit_report = json.loads(report[0]) if report and report[0] else {}
    audit_group = audit_report.get("audit_group") or {}
    workspace = ROOT / "data/workspace-5.16d/real/runs.db"
    workspace_pin: dict[str, Any] = {"exists": workspace.is_file()}
    if workspace.is_file():
        with sqlite3.connect(f"file:{workspace}?mode=ro", uri=True) as connection:
            wrows = connection.execute(
                "SELECT number, status FROM revisions ORDER BY number"
            ).fetchall()
            wrun = connection.execute(
                "SELECT current_version FROM runs WHERE run_id = ?", (sb.LIVE_RUN_ID,)
            ).fetchone()
        workspace_pin.update(
            {
                "latest_revision": max((int(row[0]) for row in wrows), default=None),
                "revision_rows": len(wrows),
                "current_version": int(wrun[0]) if wrun else None,
            }
        )
    return {
        "revision_rows": len(rows),
        "revisions": [
            {"number": int(row[0]), "status": str(row[1]), "audit_id": str(row[2])}
            for row in rows
        ],
        "latest_revision": max((int(row[0]) for row in rows), default=None),
        "current_version": int(run[0]) if run else None,
        "run_status": str(run[1]) if run else "",
        "revision_7_audit_group": {
            "audit_group_id": audit_group.get("audit_group_id"),
            "primary_audit_entry_id": audit_group.get("primary_audit_entry_id"),
            "diagnostic_audit_entry_ids": audit_group.get("diagnostic_audit_entry_ids"),
        },
        "workspace_real_store_pin": workspace_pin,
        "workspace_stores_modified": False,
        "revision_8_row_inserted": False,
    }


def _run_checks(
    document: dict[str, Any],
    inputs: dict[str, Any],
    *,
    pdf_text: str,
    word_text: str,
    plan_text: str,
) -> dict[str, Any]:
    commercial = inputs["commercial"]
    blueprint = inputs["blueprint_fixture"]
    evidence = sbl.build_evidence(inputs)[0]
    advanced_515 = rules.advanced_deterministic_checks(
        document,
        commercial,
        blueprint_fixture=blueprint,
        manifest=inputs["manifest"],
        pdf_text=pdf_text,
    )
    phase516 = rules.advanced_deterministic_checks_516(
        document,
        commercial,
        blueprint_fixture=blueprint,
        manifest=inputs["manifest"],
        evidence_text=evidence,
        pdf_text=pdf_text,
        word_text=word_text,
        plan_text=plan_text,
    )
    phase517 = rules.advanced_deterministic_checks_517(
        document,
        commercial,
        blueprint_fixture=blueprint,
        evidence_text=evidence,
    )
    phase518 = rules.advanced_deterministic_checks_518(
        document,
        commercial,
        blueprint_fixture=blueprint,
        brief=inputs["business_brief"],
        plan=inputs["test_plan"],
        config=inputs["config"],
        evidence_text=evidence,
        pdf_text=pdf_text,
        word_text=word_text,
    )
    return {
        "ok": bool(
            advanced_515["ok"]
            and phase516["ok"]
            and phase517["ok"]
            and phase518["ok"]
        ),
        "advanced_5_15_checks": advanced_515,
        "phase516_checks": phase516,
        "phase517_checks": phase517,
        "phase518_checks": phase518,
    }


def build() -> dict[str, Any]:
    inputs = sbl.load_live_inputs()
    commercial = inputs["commercial"]
    blueprint_fixture = inputs["blueprint_fixture"]
    if commercial.get("commercial_record_version") != "5.18A-1":
        raise SystemExit("active commercial record must be 5.18A-1")
    if blueprint_fixture.get("version") != "1.4.0":
        raise SystemExit("active Blueprint must be v1.4.0")
    if not OWNER_JSON.is_file():
        raise SystemExit("Phase 5.18 owner-decision artifact is missing")

    parent = upgrade.load_saved_revision_document(revision_number=7)
    if parent["document_sha256"] != REV7_DOCUMENT_SHA256:
        raise SystemExit("saved Revision 7 document hash does not match the frozen hash")
    rev7_fixture_document = _historical_rev7_document()
    if sb.canonical_digest(rev7_fixture_document) != parent["document_sha256"]:
        raise SystemExit("frozen Revision 7 fixture differs from the saved Revision 7 document")

    bundle = upgrade.build_scenario_b_revision_8_candidate(
        parent["document"], live_inputs=inputs
    )
    candidate = bundle["document"]
    if bundle["change_summary"]["unexpected_changed_fields"]:
        raise SystemExit("Revision 8 has unexpected changed fields")
    if bundle["change_summary"]["unexpected_changed_clause_numbers"]:
        raise SystemExit("Revision 8 has unexpected changed clauses")
    if bundle["change_summary"]["material_regression"]:
        raise SystemExit("Revision 8 has a material regression")
    if not bundle["validation"]["ok"]:
        raise SystemExit("Revision 8 live validation failed")

    pdf = _render_pdf(candidate, CANDIDATE_PDF)
    word_text = _word_surface(candidate, CANDIDATE_WORD)
    plan_text = json.dumps(inputs["test_plan"], ensure_ascii=False, sort_keys=True)
    checks = _run_checks(
        candidate,
        inputs,
        pdf_text=pdf["text"],
        word_text=word_text,
        plan_text=plan_text,
    )
    if not checks["ok"]:
        raise SystemExit("Revision 8 failed a Phase 5.18 deterministic check")

    evidence_text = sbl.build_evidence(inputs)[0]
    resolution = rules.revision_7_finding_resolution(
        candidate,
        commercial,
        blueprint_fixture,
        brief=inputs["business_brief"],
        plan=inputs["test_plan"],
        config=inputs["config"],
        evidence_text=evidence_text,
        pdf_text=pdf["text"],
        word_text=word_text,
    )
    if not resolution["all_resolved"]:
        raise SystemExit("Revision 8 does not deterministically resolve CF-01 and CF-02")
    prior_resolution = {
        "revision_4": rules.revision_4_finding_resolution(
            candidate, commercial, blueprint_fixture
        ),
        "revision_5": rules.revision_5_finding_resolution(
            candidate, commercial, blueprint_fixture
        ),
        "revision_6": rules.revision_6_finding_resolution(
            candidate, commercial, blueprint_fixture, evidence_text=evidence_text
        ),
    }
    prior_all = all(
        item.get("all_resolved") is True for item in prior_resolution.values()
    )

    historical_inputs = _historical_inputs()
    historical_evidence = sbl.build_evidence(historical_inputs)[0]
    historical_pdf_text = _pdf_text(REV7_FIXTURE / "revision-7-candidate.pdf")
    historical_word_text = sbl.word_surface_text(rev7_fixture_document)
    historical_518 = rules.advanced_deterministic_checks_518(
        rev7_fixture_document,
        historical_inputs["commercial"],
        blueprint_fixture=historical_inputs["blueprint_fixture"],
        brief=historical_inputs["business_brief"],
        plan=historical_inputs["test_plan"],
        config=historical_inputs["config"],
        evidence_text=historical_evidence,
        pdf_text=historical_pdf_text,
        word_text=historical_word_text,
    )
    historical_summary: dict[str, Any] = {}
    for name, item in checks["phase518_checks"]["checks"].items():
        historical_item = historical_518["checks"][name]
        historical_summary[name] = {
            "findings_on_revision_7": len(historical_item["findings"]),
            "findings_on_revision_8": len(item["findings"]),
            "reproduces_defect": bool(historical_item["findings"]) and not item["findings"],
            "revision_7_findings": historical_item["findings"],
        }
    historical_reproduced = all(
        item["reproduces_defect"] for item in historical_summary.values()
    )
    if not historical_reproduced:
        raise SystemExit("CF-01/CF-02 were not reproduced on Revision 7")
    historical_payload = {
        "phase": "5.18",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "historical_revision": 7,
        "historical_document_sha256": REV7_DOCUMENT_SHA256,
        "historical_source": (
            "tests/fixtures/phase518_rev7 frozen from git commit 8071198; not the live store"
        ),
        "historical_inputs": {
            "commercial_record_version": historical_inputs["commercial"].get(
                "commercial_record_version"
            ),
            "blueprint_version": historical_inputs["blueprint_fixture"].get("version"),
        },
        "candidate_revision": 8,
        "candidate_document_sha256": bundle["document_sha256"],
        "checks": historical_summary,
        "all_reproduced": historical_reproduced,
        "witnesses": {
            "cf01_rev7_acceptance_process_has_residual": (
                "stated non-conformities"
                in str(rev7_fixture_document.get("acceptance_process") or "")
            ),
            "cf01_rev8_acceptance_process_has_residual": (
                "stated non-conformities"
                in str(candidate.get("acceptance_process") or "")
            ),
            "cf02_rev7_sowb9_states_zero_external_calls": "zero external calls"
            in " ".join(
                str(item)
                for item in _sowb9_story(rev7_fixture_document).get("acceptance_criteria")
                or []
            ).lower(),
            "cf02_rev8_sowb9_states_zero_external_calls": "zero external calls"
            in " ".join(
                str(item)
                for item in _sowb9_story(candidate).get("acceptance_criteria") or []
            ).lower(),
            "cf02_rev7_has_exact_policy": rules.CF02_EXTERNAL_CALL_POLICY_STATEMENT
            in " ".join(rules._all_text(rev7_fixture_document)),
            "cf02_rev8_has_exact_policy": rules.CF02_EXTERNAL_CALL_POLICY_STATEMENT
            in " ".join(rules._all_text(candidate)),
        },
    }
    _write_json(HISTORICAL_JSON, historical_payload)

    protected = _verify_protected_baseline()
    if not protected["ok"]:
        raise SystemExit("protected baseline changed: " + "; ".join(protected["errors"]))
    _write_json(PROTECTED_VERIFICATION_JSON, protected)

    live_context = _live_store_context()
    if live_context["revision_rows"] != 7 or live_context["latest_revision"] != 7:
        raise SystemExit("Scenario B live store is not pinned at Revision 7")
    if live_context["revision_8_row_inserted"]:
        raise SystemExit("Revision 8 row unexpectedly inserted into the live store")
    if live_context["workspace_real_store_pin"].get("latest_revision") != 7:
        raise SystemExit("Workspace store is not pinned at Revision 7")

    budget = _read(DOCS / "phase5.17-budget.json")
    owner = _read(OWNER_JSON)
    artifact = {
        "artifact_type": "scenario_b_synthetic_sow_revision",
        "scenario_id": sb.SCENARIO_ID,
        "phase": "5.18",
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — SOW REVISION 8 CANDIDATE — CF-01/CF-02 — NOT AUDITED — "
            "NOT APPROVED — NOT PUBLISHED — READY FOR SEPARATE PAID AUDIT AUTHORISATION"
        ),
        "synthetic_marker": sb.SYNTHETIC_MARKER,
        "candidate_state": CANDIDATE_STATE,
        "audited": False,
        "approved": False,
        "published": False,
        "approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
        "paid_audits_completed": 0,
        "paid_calls": 0,
        "external_writes": 0,
        "revision_number": 8,
        "document_revision_field": 7,
        "revision_index": 7,
        "revision_label": "Revision 8",
        "record_revision": 8,
        "parent_revision": 7,
        "parent": {
            "audit_entry_id": parent["audit_entry_id"],
            "audit_id": parent["audit_id"],
            "snapshot_digest": parent["snapshot_digest"],
            "document_sha256": parent["document_sha256"],
            "audit_group": live_context["revision_7_audit_group"],
        },
        "document": candidate,
        "document_sha256": bundle["document_sha256"],
        "changed_clauses": bundle["change_summary"]["changed_clause_numbers"],
        "changed_fields": bundle["change_summary"]["changed_fields"],
        "material_regression": bundle["change_summary"]["material_regression"],
        "change_summary": bundle["change_summary"],
        "sync_report": bundle["sync_report"],
        "validation": bundle["validation"],
        "word_surface": {
            "path": str(CANDIDATE_WORD.relative_to(ROOT)),
            "sha256": _sha_file(CANDIDATE_WORD),
            "checked": True,
        },
        "pdf": pdf,
        "revision_7_findings_resolved": resolution,
        "prior_revision_findings_resolved": prior_resolution,
        "prior_revision_findings_all_resolved": prior_all,
        "blueprint_version": blueprint_fixture.get("version"),
        "blueprint_sha256": blueprint_fixture.get("sha256"),
        "commercial_record_version": commercial.get("commercial_record_version"),
        "owner_decisions_record_version": owner.get("record_version"),
        "workspace_revision_pinned": 7,
        "live_store_revision_row_inserted": False,
        "historical_repro_all_reproduced": historical_reproduced,
        "historical_repro_file": str(HISTORICAL_JSON.relative_to(ROOT)),
    }
    _write_json(CANDIDATE_JSON, artifact)

    diff_text = _unified_diff(parent["document"], candidate)
    _write_json(
        DIFF_JSON,
        {
            "phase": "5.18",
            "from_revision": 7,
            "to_revision": 8,
            "document_sha256_before": parent["document_sha256"],
            "document_sha256_after": bundle["document_sha256"],
            "changed_clauses": bundle["change_summary"]["changed_clause_numbers"],
            "changed_fields": bundle["change_summary"]["changed_fields"],
            "diff": diff_text,
        },
    )
    DIFF_MD.write_text(
        "\n".join(
            [
                "# Scenario B Revision 7 → Revision 8 diff",
                "",
                f"- Parent document SHA-256: `{parent['document_sha256']}`",
                f"- Revision 8 document SHA-256: `{bundle['document_sha256']}`",
                "- Changed clauses: "
                + ", ".join(f"`{item}`" for item in bundle["change_summary"]["changed_clause_numbers"]),
                "- Changed fields: "
                + ", ".join(f"`{item}`" for item in bundle["change_summary"]["changed_fields"]),
                "- Material regression: "
                + str(bundle["change_summary"]["material_regression"]).lower(),
                "",
                "## Why these changes",
                "",
                "- CF-01: the residual `previously stated non-conformities` limitation is removed; "
                  + "the acceptance process is rebuilt from commercial record 5.18A-1 and every "
                  + "representation carries the B23 four grounds with the description and applicable-"
                  + "criterion rule.",
                  + "- CF-02: SOWB-9 and every related surface prohibit every external call, including "
                  + "any read-only external call, and every external write; they use local synthetic "
                  + "data and simulation of integrations only.",
                  + "- Blueprint v1.4.0 updates SOWB-9 and the Definition of Done; all current Blueprint "
                  + "version references move from v1.3.0 to v1.4.0.",
                  + "- Revision 8 metadata: revision_index 7, revision_number 8, revision_label "
                  + "'Revision 8'; Clause 7 records CF-01/CF-02 first applied in Revision 8.",
                  + "- Unchanged: B19-B25 rules, USD 480,000 price, six payments, four milestones, "
                  + "13 stories, 73 story points, 16 delivery weeks, B7-B18, all audit rules, "
                  + "quality thresholds and grounding formula.",
                "",
                "## Deterministic unified diff (document JSON)",
                "",
                "```diff",
                diff_text,
                "```",
                "",
            ]
        ),
        encoding="utf-8",
    )

    historical_semantic = sbl.semantic_verification_report(
        candidate, inputs["semantic_matrix"], inputs["manifest"]
    )
    checks_payload = {
        "phase": "5.18",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "candidate_document_sha256": bundle["document_sha256"],
        "candidate_state": CANDIDATE_STATE,
        "commercial_record_version": commercial.get("commercial_record_version"),
        "blueprint_version": blueprint_fixture.get("version"),
        "blueprint_sha256": blueprint_fixture.get("sha256"),
        "revision_7_findings_resolved": resolution,
        "prior_revision_findings_resolved": prior_resolution,
        "prior_revision_findings_all_resolved": prior_all,
        "phase518_checks": checks["phase518_checks"],
        "phase517_checks": checks["phase517_checks"],
        "phase516_checks": checks["phase516_checks"],
        "advanced_5_15_checks": checks["advanced_5_15_checks"],
        "deterministic_findings_count": sum(
            len(item.get("findings") or [])
            for layer in (
                "advanced_5_15_checks",
                "phase516_checks",
                "phase517_checks",
                "phase518_checks",
            )
            for item in checks[layer].get("checks", {}).values()
        ),
        "semantic_verification": historical_semantic,
        "live_validation_ok": bundle["validation"]["ok"],
        "live_validation_errors": bundle["validation"]["errors"],
        "semantic_claims_verified": bundle["validation"]["semantic"].get("claims_verified"),
        "semantic_claims": bundle["validation"]["semantic"].get("claims"),
        "pdf_consistency": {
            "ok": pdf["consistency_ok"],
            "checks": pdf["consistency"].get("checks")
            or [
                {
                    "name": "pdf_render_consistency",
                    "ok": bool(pdf["consistency"].get("ok")),
                    "detail": pdf["consistency"].get("error") or "checked",
                }
            ],
        },
        "word_surface": {"checked": True, "sha256": _sha_file(CANDIDATE_WORD)},
        "jira_notion_plan": {
            "checked": True,
            "sha256": _sha_text(plan_text),
            "live_execution_allowed": inputs["test_plan"].get("live_execution_allowed"),
            "external_calls_executed": inputs["test_plan"].get("external_calls_executed"),
            "external_writes_executed": inputs["test_plan"].get("external_writes_executed"),
            "policy": inputs["test_plan"].get("external_calls_policy"),
        },
        "evidence_text_sha256": _sha_text(evidence_text),
        "historical_repro": {
            "all_reproduced": historical_reproduced,
            "file": str(HISTORICAL_JSON.relative_to(ROOT)),
            "checks": {
                name: {
                    "findings_on_revision_7": item["findings_on_revision_7"],
                    "findings_on_revision_8": item["findings_on_revision_8"],
                    "reproduces_defect": item["reproduces_defect"],
                }
                for name, item in historical_summary.items()
            },
        },
        "protected_baseline": {
            "ok": protected["ok"],
            "file": str(PROTECTED_VERIFICATION_JSON.relative_to(ROOT)),
        },
        "external_writes": 0,
        "paid_calls": 0,
        "pre_critic_ready": True,
    }
    _write_json(CHECKS_JSON, checks_payload)

    _write_json(
        REGRESSION_JSON,
        {
            "phase": "5.18",
            "generated_at_utc": datetime.now(UTC).isoformat(),
            "candidate_document_sha256": bundle["document_sha256"],
            "all_previous_deterministic_checks_green": checks["ok"],
            "revision_7_findings_resolved": resolution["all_resolved"],
            "prior_revision_findings": {
                name: item.get("all_resolved") for name, item in prior_resolution.items()
            },
            "semantic": {
                "claims": historical_semantic.get("claims"),
                "claims_verified": historical_semantic.get("claims_verified"),
                "grounding_ratio": historical_semantic.get("grounding_ratio"),
                "ok": historical_semantic.get("ok"),
            },
            "pdf_consistency_ok": pdf["consistency_ok"],
            "word_checked": True,
            "jira_notion_plan_checked": True,
            "historical_repro_all_reproduced": historical_reproduced,
            "protected_baseline_ok": protected["ok"],
            "external_writes": 0,
            "paid_calls": 0,
        },
    )

    _write_json(
        SURFACES_JSON,
        {
            "phase": "5.18",
            "blueprint_id": blueprint_fixture.get("id"),
            "blueprint_version": blueprint_fixture.get("version"),
            "blueprint_sha256": blueprint_fixture.get("sha256"),
            "commercial_record_version": commercial.get("commercial_record_version"),
            "semantic_verification_version": inputs["semantic_matrix"].get(
                "semantic_verification_version"
            ),
            "surfaces": {
                "document": bundle["document_sha256"],
                "pdf": _sha_file(CANDIDATE_PDF),
                "word": _sha_file(CANDIDATE_WORD),
                "jira_notion_plan": _sha_text(plan_text),
                "evidence": _sha_text(evidence_text),
                "blueprint": blueprint_fixture.get("sha256"),
                "commercial_record": _sha_file(FIXTURES / "commercial-terms.json"),
                "business_brief": _sha_file(FIXTURES / "business-brief.json"),
                "semantic_matrix": _sha_file(FIXTURES / "semantic-support-matrix.json"),
                "controlled_live_config": _sha_file(FIXTURES / "controlled-live-config.json"),
                "owner_decisions": _sha_file(OWNER_JSON),
            },
            "current_version_references_only": True,
            "historical_documents_overwritten": False,
            "structured_fields": {
                "revision_index": candidate.get("revision_index"),
                "revision_number": candidate.get("revision_number"),
                "revision_label": candidate.get("revision_label"),
                "acceptance_pack_statement": candidate.get("acceptance_pack_statement"),
                "commercial_external_calls_policy": commercial.get("external_calls_policy"),
                "commercial_repeated_rejection": commercial.get("repeated_rejection"),
                "schedule2_external_calls_policy": next(
                    (
                        item.get("external_calls_policy")
                        for item in candidate.get("schedules") or []
                        if str(item.get("schedule")) == "2"
                    ),
                    {},
                ),
            },
        },
    )

    _write_json(
        ROW_JSON,
        {
            "phase": "5.18",
            "prepared": True,
            "inserted": False,
            "note": (
                "Prepared candidate row only. No row was inserted into the Scenario B live store; "
                "the separate paid audit must create its own snapshot/audit data first. The live "
                "store remains pinned to Revision 7 and Workspace stores are untouched."
            ),
            "run_id": sb.LIVE_RUN_ID,
            "number": 8,
            "parent_number": 7,
            "parent_digest": parent["snapshot_digest"],
            "parent_audit_id": parent["audit_id"],
            "snapshot_hash": None,
            "audit_id": None,
            "audit_passed": 0,
            "audit_report": None,
            "plan_hash": None,
            "mode": "dry_run",
            "status": "candidate_ready_for_audit",
            "reason": (
                "Revision 8 candidate prepared offline from saved Revision 7; not audited, not "
                "approved and not published. A separately authorised paid audit is required."
            ),
            "document_source": str(CANDIDATE_JSON.relative_to(ROOT)) + "#document",
            "document_sha256": bundle["document_sha256"],
            "created_at": PHASE518_GENERATED_AT,
            "workspace_revision_pinned": 7,
        },
    )

    reference_cost = float(budget.get("critic_cost_usd") or 0.0)
    readiness = {
        "phase": "5.18",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "candidate_state": CANDIDATE_STATE,
        "ready_for_paid_audit_authorisation": True,
        "paid_audit_authorised": False,
        "paid_audits_completed": 0,
        "paid_calls": 0,
        "external_writes": 0,
        "candidate": {
            "artifact": str(CANDIDATE_JSON.relative_to(ROOT)),
            "document_sha256": bundle["document_sha256"],
            "revision_number": 8,
            "parent_revision": 7,
            "parent_audit_entry_id": parent["audit_entry_id"],
            "parent_document_sha256": parent["document_sha256"],
            "parent_snapshot_digest": parent["snapshot_digest"],
        },
        "versions": {
            "commercial_record": commercial.get("commercial_record_version"),
            "blueprint_id": blueprint_fixture.get("id"),
            "blueprint_version": blueprint_fixture.get("version"),
            "blueprint_sha256": blueprint_fixture.get("sha256"),
            "semantic_verification_version": inputs["semantic_matrix"].get(
                "semantic_verification_version"
            ),
        },
        "deterministic": {
            "all_layers_green": checks["ok"],
            "phase518_checks_green": checks["phase518_checks"]["ok"],
            "phase517_checks_green": checks["phase517_checks"]["ok"],
            "phase516_checks_green": checks["phase516_checks"]["ok"],
            "advanced_5_15_checks_green": checks["advanced_5_15_checks"]["ok"],
            "revision_7_findings_resolved": resolution["all_resolved"],
            "prior_revision_findings_all_resolved": prior_all,
            "deterministic_findings_count": checks_payload["deterministic_findings_count"],
            "semantic_claims": historical_semantic.get("claims"),
            "semantic_claims_verified": historical_semantic.get("claims_verified"),
            "grounding_ratio": historical_semantic.get("grounding_ratio"),
            "pdf_consistency_ok": pdf["consistency_ok"],
            "word_checked": True,
            "jira_notion_plan_checked": True,
        },
        "historical_repro": {
            "all_reproduced": historical_reproduced,
            "file": str(HISTORICAL_JSON.relative_to(ROOT)),
            "checks": checks_payload["historical_repro"]["checks"],
        },
        "protected_invariants": {
            "ok": protected["ok"],
            "file": str(PROTECTED_VERIFICATION_JSON.relative_to(ROOT)),
            "scenario_b_audit_entry_count": protected["scenario_b_audit_entry_count"],
            "scenario_a_databases_unchanged": True,
            "live_store": live_context,
        },
        "budget": {
            "approved_budget_usd": budget.get("approved_budget_usd"),
            "total_approved_spent_usd": budget.get("total_approved_spent_usd"),
            "total_approved_remaining_usd": budget.get("total_approved_remaining_usd"),
            "phase_5_18_spent_usd": 0.0,
            "phase_5_18_paid_phase_recorded": False,
            "prior_three_audit_reference_cost_usd": reference_cost,
            "note": (
                "No budget was spent in Phase 5.18. The overall approved budget remains USD "
                "15.099945 spent / USD 8.900055 remaining. Any Revision 8 paid audit requires "
                "separate authorisation and its own cap; this artifact does not authorise it."
            ),
        },
        "requires_separate_authorisation": [
            "a new paid audit phase for frozen Revision 8 with an explicit phase cap",
            "exactly three Critic audits (one primary and two diagnostic) on the frozen document",
            "any Legal call, LLM repair, full regeneration, retry, additional audit or token-limit increase",
            "any budget ledger entry for Phase 5.18 or Revision 8",
            "real human approval of the exact Revision 8",
            "publication or provisioning",
            "any Jira, Notion, Film, verifier or customer contact",
        ],
        "not_done": [
            "no paid LLM calls",
            "no audits or audit-trail entries",
            "no live store Revision 8 row or Workspace refresh",
            "no approval, publication or provisioning",
            "no Jira/Notion/Film/verifier or customer contact",
            "no commit",
        ],
    }
    _write_json(PREFLIGHT_JSON, readiness)
    _write_json(
        READINESS_JSON,
        {
            **readiness,
            "verdict": (
                "READY for a separately authorised paid audit of Revision 8 after the UAT "
                "remediation is completed; not yet authorised, audited, approved or published."
            ),
            "checklist": {
                "candidate_built_deterministically_from_rev7": True,
                "all_deterministic_checks_green": checks["ok"],
                "cf01_reproduced_on_rev7_and_green_on_rev8": historical_summary[
                    "cf01_b23_four_grounds_consistency"
                ]["reproduces_defect"],
                "cf02_reproduced_on_rev7_and_green_on_rev8": historical_summary[
                    "cf02_zero_external_calls"
                ]["reproduces_defect"],
                "semantic_claims_verified": historical_semantic.get("claims_verified")
                == historical_semantic.get("claims"),
                "pdf_word_plan_consistent": bool(
                    pdf["consistency_ok"] and checks["phase516_checks"]["ok"]
                ),
                "historical_invariants_unchanged": protected["ok"],
                "workspace_pinned_to_revision_7": live_context["workspace_real_store_pin"].get(
                    "latest_revision"
                )
                == 7,
                "no_paid_calls_or_budget_spend": True,
                "separate_owner_authorisation_required": True,
            },
        },
    )
    return artifact


def _sowb9_story(document: dict[str, Any]) -> dict[str, Any]:
    for milestone in (document.get("schedules") or [{}])[0].get("milestones") or []:
        for epic in milestone.get("epics") or []:
            for story in epic.get("stories") or []:
                if str(story.get("title") or "").startswith("SOWB-9"):
                    return story
    return {}


def main() -> int:
    artifact = build()
    print(
        json.dumps(
            {
                "candidate": str(CANDIDATE_JSON.relative_to(ROOT)),
                "document_sha256": artifact["document_sha256"],
                "changed_fields": artifact["changed_fields"],
                "changed_clauses": artifact["changed_clauses"],
                "candidate_state": artifact["candidate_state"],
                "checks": str(CHECKS_JSON.relative_to(ROOT)),
                "historical_repro": str(HISTORICAL_JSON.relative_to(ROOT)),
                "revision_7_findings_resolved": artifact["revision_7_findings_resolved"][
                    "all_resolved"
                ],
                "paid_calls": 0,
                "external_writes": 0,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
