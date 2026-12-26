#!/usr/bin/env python3
"""Build deterministic Scenario B Revision 7 and the Phase 5.17B checking artifacts.

Offline only.  No model, network, database, Jira/Notion, Film, verifier or customer call is
made.  The script preserves the historical Revision 6 inputs and audits and writes only new
Phase 5.17 artifacts.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import sys
from datetime import UTC, datetime
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from pypdf import PdfReader  # noqa: E402

from sowsprint.export.sow_pdf import render_sow_pdf  # noqa: E402
from sowsprint.models import SEVERITY_RULES_VERSION  # noqa: E402
from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_live as sbl  # noqa: E402
from sowsprint.review import scenario_b_rules as rules  # noqa: E402
from sowsprint.review import scenario_b_upgrade as upgrade  # noqa: E402
from sowsprint.review.pdf_consistency import verify_pdf_consistency  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
CANDIDATE_JSON = DOCS / "phase5.17b-revision-7-candidate.json"
DIFF_JSON = DOCS / "phase5.17b-revision-6-to-7-diff.json"
DIFF_MD = DOCS / "phase5.17b-revision-6-to-7-diff.md"
CHECKS_JSON = DOCS / "phase5.17b-deterministic-checks.json"
REGRESSION_JSON = DOCS / "phase5.17b-historical-repro-checks.json"
CANDIDATE_PDF = DOCS / "phase5.17b-revision-7-candidate.pdf"
CANDIDATE_WORD = DOCS / "phase5.17b-revision-7-word.docx"
SURFACES_JSON = DOCS / "phase5.17b-blueprint-surfaces.json"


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
        difflib.unified_diff(old, new, fromfile="Revision 6", tofile="Revision 7", lineterm="")
    )


def _word_surface(document: dict[str, Any], path: pathlib.Path) -> str:
    from docx import Document

    word = Document()
    word.add_heading(str(document.get("title") or "Revision 7"), level=0)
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
            "SCENARIO B — REVISION 7 CANDIDATE — TEST ONLY — NOT APPROVED — NOT PUBLISHED"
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
    return {
        "ok": bool(advanced_515["ok"] and phase516["ok"] and phase517["ok"]),
        "advanced_5_15_checks": advanced_515,
        "phase516_checks": phase516,
        "phase517_checks": phase517,
    }


def build() -> dict[str, Any]:
    inputs = sbl.load_live_inputs()
    commercial = inputs["commercial"]
    if commercial.get("commercial_record_version") != "5.17A-1":
        raise SystemExit("active commercial record must be 5.17A-1")
    if inputs["blueprint_fixture"].get("version") != "1.3.0":
        raise SystemExit("active Blueprint must be v1.3.0")
    parent = upgrade.load_saved_revision_document(revision_number=6)
    bundle = upgrade.build_scenario_b_revision_7_candidate(
        parent["document"], live_inputs=inputs
    )
    candidate = bundle["document"]
    if bundle["change_summary"]["unexpected_changed_fields"]:
        raise SystemExit("Revision 7 has unexpected changed fields")
    if bundle["change_summary"]["unexpected_changed_clause_numbers"]:
        raise SystemExit("Revision 7 has unexpected changed clauses")
    if not bundle["validation"]["ok"]:
        raise SystemExit("Revision 7 live validation failed")
    pdf = _render_pdf(candidate, CANDIDATE_PDF)
    word_text = _word_surface(candidate, CANDIDATE_WORD)
    plan_text = json.dumps(inputs["test_plan"], ensure_ascii=False, sort_keys=True)
    checks = _run_checks(
        candidate, inputs, pdf_text=pdf["text"], word_text=word_text, plan_text=plan_text
    )
    if not checks["ok"]:
        raise SystemExit("Revision 7 failed a Phase 5.17 deterministic check")
    evidence_text = sbl.build_evidence(inputs)[0]
    resolution = rules.revision_6_finding_resolution(
        candidate,
        commercial,
        inputs["blueprint_fixture"],
        evidence_text=evidence_text,
    )
    if not resolution["all_resolved"]:
        raise SystemExit("Revision 7 does not deterministically resolve all Revision 6 findings")
    historical = rules.advanced_deterministic_checks_517(
        parent["document"],
        commercial,
        blueprint_fixture=inputs["blueprint_fixture"],
        evidence_text=evidence_text,
    )
    historical_summary = {
        name: {
            "findings_on_revision_6": len(value.get("findings") or []),
            "findings_on_revision_7": len(
                checks["phase517_checks"]["checks"][name].get("findings") or []
            ),
            "reproduces_defect": bool(value.get("findings"))
            and not (checks["phase517_checks"]["checks"][name].get("findings") or []),
        }
        for name, value in historical["checks"].items()
    }
    _write_json(
        REGRESSION_JSON,
        {
            "phase": "5.17B",
            "generated_at_utc": datetime.now(UTC).isoformat(),
            "historical_revision": 6,
            "candidate_revision": 7,
            "method": (
                "The same Phase 5.17 deterministic checks were run on the saved Revision 6 "
                "document and on Revision 7 with the current approved inputs. A defect is "
                "reproduced when the check reports a finding on Revision 6 and no finding on "
                "Revision 7."
            ),
            "checks": historical_summary,
            "all_reproduced": all(
                item["reproduces_defect"] for item in historical_summary.values()
            ),
        },
    )
    artifact = {
        "artifact_type": "scenario_b_synthetic_sow_revision",
        "scenario_id": sb.SCENARIO_ID,
        "phase": "5.17B",
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — SOW REVISION 7 CANDIDATE — DETERMINISTIC B19-B25 — "
            "NOT A REAL CONTRACT — NOT APPROVED"
        ),
        "synthetic_marker": sb.SYNTHETIC_MARKER,
        "revision_number": 7,
        "document_revision_field": 6,
        "revision_index": 6,
        "revision_label": "Revision 7",
        "record_revision": 7,
        "parent_revision": 6,
        "parent": {
            "audit_entry_id": parent["audit_entry_id"],
            "audit_id": parent["audit_id"],
            "snapshot_digest": parent["snapshot_digest"],
            "document_sha256": parent["document_sha256"],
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
        "revision_6_findings_resolved": resolution,
        "severity_rule_status": {
            "active_version": SEVERITY_RULES_VERSION,
            "activated": True,
            "quality_thresholds_unchanged": True,
            "grounding_unchanged": True,
            "candidate_acceptance_unchanged": True,
        },
    }
    _write_json(CANDIDATE_JSON, artifact)
    diff_text = _unified_diff(parent["document"], candidate)
    _write_json(
        DIFF_JSON,
        {
            "phase": "5.17B",
            "from_revision": 6,
            "to_revision": 7,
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
                "# Scenario B Revision 6 → Revision 7 diff",
                "",
                f"- Parent document SHA-256: `{parent['document_sha256']}`",
                f"- Revision 7 document SHA-256: `{bundle['document_sha256']}`",
                "- Changed clauses: "
                + ", ".join(f"`{item}`" for item in bundle["change_summary"]["changed_clause_numbers"]),
                "- Changed fields: "
                + ", ".join(f"`{item}`" for item in bundle["change_summary"]["changed_fields"]),
                "- Material regression: "
                + str(bundle["change_summary"]["material_regression"]).lower(),
                "",
                "## Why these changes",
                "",
                "- B19: P6 becomes eligible immediately on Final Acceptance (express certificate or deemed acceptance), with M4 acceptance and complete pack delivery as prerequisites.",
                "- B20: the USD 480,000 cap applies to Net Invoiced after valid Credit Notes; worked examples and Credit Note linkage.",
                "- B21: Berlin Business Day definition, official holiday calendar, Europe/Berlin deadlines, Severity 1 local-time restoration.",
                "- B22: revision_index 6, revision_number 7, revision_label 'Revision 7' and decision application history.",
                "- B23: repeated-rejection grounds, criterion citation and no new requirements outside scope.",
                "- B24: acceptance-pack TEST ONLY statement in Clause 5.1, SOWB-13, Schedule 1 and Schedule 2.",
                "- B25: Clause 10.2 narrowed to selected demonstrable data-protection controls, not GDPR certification.",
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
    checks_payload = {
        "phase": "5.17B",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "candidate_document_sha256": bundle["document_sha256"],
        "commercial_record_version": commercial.get("commercial_record_version"),
        "blueprint_version": inputs["blueprint_fixture"].get("version"),
        "blueprint_sha256": inputs["blueprint_fixture"].get("sha256"),
        "revision_6_findings_resolved": resolution,
        "phase516_checks": checks["phase516_checks"],
        "phase517_checks": checks["phase517_checks"],
        "advanced_5_15_checks": checks["advanced_5_15_checks"],
        "deterministic_findings_count": sum(
            len(item.get("findings") or [])
            for layer in ("phase516_checks", "phase517_checks")
            for item in checks[layer].get("checks", {}).values()
        ),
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
        "blueprint_surfaces": {
            "document": "checked",
            "clauses": "checked",
            "schedules": "checked",
            "metadata": "checked",
            "pdf": "checked",
            "word": "checked",
            "jira_notion_plan": "checked",
        },
        "severity_policy": {
            "severity_rules_version_active": SEVERITY_RULES_VERSION,
            "activated_in_phase": "5.17B",
            "quality_thresholds_unchanged": True,
            "grounding_formula_unchanged": True,
            "candidate_acceptance_unchanged": True,
        },
        "pre_critic_ready": True,
        "external_writes": 0,
    }
    _write_json(CHECKS_JSON, checks_payload)
    _write_json(
        SURFACES_JSON,
        {
            "phase": "5.17B",
            "blueprint_id": inputs["blueprint_fixture"].get("id"),
            "blueprint_version": inputs["blueprint_fixture"].get("version"),
            "blueprint_sha256": inputs["blueprint_fixture"].get("sha256"),
            "surfaces": {
                "document": bundle["document_sha256"],
                "pdf": _sha_file(CANDIDATE_PDF),
                "word": _sha_file(CANDIDATE_WORD),
                "jira_notion_plan": _sha_text(plan_text),
                "evidence": _sha_text(evidence_text),
            },
            "current_version_references_only": True,
            "historical_documents_overwritten": False,
        },
    )
    return artifact


def main() -> int:
    artifact = build()
    print(
        json.dumps(
            {
                "candidate": str(CANDIDATE_JSON.relative_to(ROOT)),
                "document_sha256": artifact["document_sha256"],
                "changed_fields": artifact["changed_fields"],
                "changed_clauses": artifact["changed_clauses"],
                "checks": str(CHECKS_JSON.relative_to(ROOT)),
                "revision_6_findings_resolved": artifact["revision_6_findings_resolved"][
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
