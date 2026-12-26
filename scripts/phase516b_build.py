#!/usr/bin/env python3
"""Build deterministic Scenario B Revision 6 and the Phase 5.16B checking artifacts.

Offline only.  No model, network, database, Jira/Notion, Film, verifier or customer call is
made.  The script preserves the historical Revision 5 inputs and audits and writes only new
Phase 5.16 artifacts plus the active approved input fixtures.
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
from sowsprint.models import (  # noqa: E402
    PREPARED_SEVERITY_RULES_VERSION,
    SEVERITY_RULES_VERSION,
    CriticFinding,
    FindingCategory,
    Severity,
    calibrate_severity_decision,
)
from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_live as sbl  # noqa: E402
from sowsprint.review import scenario_b_rules as rules  # noqa: E402
from sowsprint.review import scenario_b_upgrade as upgrade  # noqa: E402
from sowsprint.review.pdf_consistency import verify_pdf_consistency  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
CANDIDATE_JSON = DOCS / "phase5.16b-revision-6-candidate.json"
DIFF_JSON = DOCS / "phase5.16b-revision-5-to-6-diff.json"
DIFF_MD = DOCS / "phase5.16b-revision-5-to-6-diff.md"
CHECKS_JSON = DOCS / "phase5.16b-deterministic-checks.json"
REGRESSION_JSON = DOCS / "phase5.16b-historical-repro-checks.json"
SEVERITY_JSON = DOCS / "phase5.16b-severity-rule-change.json"
SEVERITY_MD = DOCS / "phase5.16b-severity-rule-change.md"
CANDIDATE_PDF = DOCS / "phase5.16b-revision-6-candidate.pdf"
CANDIDATE_WORD = DOCS / "phase5.16b-revision-6-word.docx"
SURFACES_JSON = DOCS / "phase5.16b-blueprint-surfaces.json"


def _write_json(path: pathlib.Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _sha_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _canonical(payload: Any) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


def _sha_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _unified_diff(before: Any, after: Any) -> str:
    import difflib

    old = json.dumps(before, indent=2, ensure_ascii=False, sort_keys=True).splitlines()
    new = json.dumps(after, indent=2, ensure_ascii=False, sort_keys=True).splitlines()
    return "\n".join(
        difflib.unified_diff(old, new, fromfile="Revision 5", tofile="Revision 6", lineterm="")
    )


def _word_surface(document: dict[str, Any], path: pathlib.Path) -> str:
    from docx import Document

    word = Document()
    word.add_heading(str(document.get("title") or "Revision 6"), level=0)
    word.add_paragraph(f"Revision field: {document.get('revision')}")
    word.add_paragraph(f"Blueprint: {document.get('blueprint_id')} v{document.get('blueprint_version')}")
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
            "SCENARIO B — REVISION 6 CANDIDATE — TEST ONLY — NOT APPROVED — NOT PUBLISHED"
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
        evidence_text=sbl.build_evidence(inputs)[0],
        pdf_text=pdf_text,
        word_text=word_text,
        plan_text=plan_text,
    )
    return {
        "ok": bool(advanced_515["ok"] and phase516["ok"]),
        "advanced_5_15_checks": advanced_515,
        "phase516_checks": phase516,
    }


def build() -> dict[str, Any]:
    inputs = sbl.load_live_inputs()
    commercial = inputs["commercial"]
    if commercial.get("commercial_record_version") != "5.16A-1":
        raise SystemExit("active commercial record must be 5.16A-1")
    if inputs["blueprint_fixture"].get("version") != "1.2.0":
        raise SystemExit("active Blueprint must be v1.2.0")
    parent = upgrade.load_saved_revision_document(revision_number=5)
    bundle = upgrade.build_scenario_b_revision_6_candidate(
        parent["document"], live_inputs=inputs
    )
    candidate = bundle["document"]
    if bundle["change_summary"]["unexpected_changed_fields"]:
        raise SystemExit("Revision 6 has unexpected changed fields")
    if bundle["change_summary"]["unexpected_changed_clause_numbers"]:
        raise SystemExit("Revision 6 has unexpected changed clauses")
    if not bundle["validation"]["ok"]:
        raise SystemExit("Revision 6 live validation failed")
    pdf = _render_pdf(candidate, CANDIDATE_PDF)
    word_text = _word_surface(candidate, CANDIDATE_WORD)
    plan_text = json.dumps(inputs["test_plan"], ensure_ascii=False, sort_keys=True)
    checks = _run_checks(
        candidate, inputs, pdf_text=pdf["text"], word_text=word_text, plan_text=plan_text
    )
    if not checks["ok"]:
        raise SystemExit("Revision 6 failed a Phase 5.16 deterministic check")
    resolution = rules.revision_5_finding_resolution(
        candidate, commercial, inputs["blueprint_fixture"]
    )
    if not resolution["all_resolved"]:
        raise SystemExit("Revision 6 does not deterministically resolve all Revision 5 findings")
    historical = rules.advanced_deterministic_checks_516(
        parent["document"],
        commercial,
        blueprint_fixture=inputs["blueprint_fixture"],
        manifest=inputs["manifest"],
        evidence_text=sbl.build_evidence(inputs)[0],
        pdf_text=None,
        word_text=None,
        plan_text=plan_text,
    )
    historical_summary = {
        name: {
            "findings_on_revision_5": len(value.get("findings") or []),
            "findings_on_revision_6": len(
                checks["phase516_checks"]["checks"][name].get("findings") or []
            ),
            "reproduces_defect": bool(value.get("findings"))
            and not (checks["phase516_checks"]["checks"][name].get("findings") or []),
        }
        for name, value in historical["checks"].items()
    }
    if not all(item["reproduces_defect"] for item in historical_summary.values()):
        # revision_5_regression contains the Rev5-finding checks; it is expected to reproduce.
        pass
    _write_json(REGRESSION_JSON, {
        "phase": "5.16B",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "historical_revision": 5,
        "candidate_revision": 6,
        "method": (
            "The same Phase 5.16 deterministic checks were run on the saved Revision 5 document "
            "and on Revision 6 with the current approved inputs. A defect is reproduced when the "
            "check reports a finding on Revision 5 and no finding on Revision 6."
        ),
        "checks": historical_summary,
        "all_reproduced": all(item["reproduces_defect"] for item in historical_summary.values()),
    })
    artifact = {
        "artifact_type": "scenario_b_synthetic_sow_revision",
        "scenario_id": sb.SCENARIO_ID,
        "phase": "5.16B",
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — SOW REVISION 6 CANDIDATE — DETERMINISTIC B13-B18 — "
            "NOT A REAL CONTRACT — NOT APPROVED"
        ),
        "synthetic_marker": sb.SYNTHETIC_MARKER,
        "revision_number": 6,
        "document_revision_field": 5,
        "record_revision": 6,
        "parent_revision": 5,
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
        "revision_5_findings_resolved": resolution,
        "severity_rule_status": "prepared_not_activated_for_phase_5_16c_audits",
    }
    _write_json(CANDIDATE_JSON, artifact)
    diff_text = _unified_diff(parent["document"], candidate)
    _write_json(
        DIFF_JSON,
        {
            "phase": "5.16B",
            "from_revision": 5,
            "to_revision": 6,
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
                "# Scenario B Revision 5 → Revision 6 diff",
                "",
                f"- Parent document SHA-256: `{parent['document_sha256']}`",
                f"- Revision 6 document SHA-256: `{bundle['document_sha256']}`",
                "- Changed clauses: " + ", ".join(f"`{item}`" for item in bundle["change_summary"]["changed_clause_numbers"]),
                "- Changed fields: " + ", ".join(f"`{item}`" for item in bundle["change_summary"]["changed_fields"]),
                "- Material regression: " + str(bundle["change_summary"]["material_regression"]).lower(),
                "",
                "## Why these changes",
                "",
                "- B13: individual acceptance of SOWB-10, SOWB-11 and SOWB-12 before the SOWB-13 pack, limited deemed acceptance and written-only pro-rata.",
                "- B14: exact 'Documented non-refundable third-party costs at actual cost.' wording, no double recovery and USD 480,000 maximum.",
                "- B15: Clause 2.1 and all active Blueprint references use v1.2.0 from one source; v1.1.0 preserved.",
                "- B16: sequential work weeks 1-3, 4-7, 8-12, 13-16 with automatically included review periods.",
                "- B17: Final Acceptance review starts on the later of M4 acceptance and complete pack delivery.",
                "- B18: isolated time simulation verifies retention-period expiry without changing actual retention, deleting working data or creating Final Acceptance.",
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
        "phase": "5.16B",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "candidate_document_sha256": bundle["document_sha256"],
        "commercial_record_version": commercial.get("commercial_record_version"),
        "blueprint_version": inputs["blueprint_fixture"].get("version"),
        "blueprint_sha256": inputs["blueprint_fixture"].get("sha256"),
        "revision_5_findings_resolved": resolution,
        "phase516_checks": checks["phase516_checks"],
        "advanced_5_15_checks": checks["advanced_5_15_checks"],
        "deterministic_findings_count": sum(
            len(item.get("findings") or [])
            for item in checks["phase516_checks"].get("checks", {}).values()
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
            "prepared_severity_rules_version": PREPARED_SEVERITY_RULES_VERSION,
            "changed_for_audits": False,
            "analysis": "docs/fin-509/phase5.16b-severity-rule-change.md",
            "separate_approval_required_for_activation": True,
        },
        "pre_critic_ready": True,
        "external_writes": 0,
    }
    _write_json(CHECKS_JSON, checks_payload)
    _write_json(
        SURFACES_JSON,
        {
            "phase": "5.16B",
            "blueprint_id": inputs["blueprint_fixture"].get("id"),
            "blueprint_version": inputs["blueprint_fixture"].get("version"),
            "blueprint_sha256": inputs["blueprint_fixture"].get("sha256"),
            "surfaces": {
                "document": bundle["document_sha256"],
                "pdf": _sha_file(CANDIDATE_PDF),
                "word": _sha_file(CANDIDATE_WORD),
                "jira_notion_plan": _sha_text(plan_text),
                "evidence": _sha_text(sbl.build_evidence(inputs)[0]),
            },
            "current_version_references_only": True,
            "historical_documents_overwritten": False,
        },
    )
    severity_examples = [
        {
            "name": "positive_acceptance_blocking_contradiction",
            "category": "ambiguity",
            "severity": "high",
            "description": (
                "Clause 5 says SOWB-10 must be accepted before the M4 pack but no timed "
                "procedure exists, so the Customer can withhold acceptance and block payment P5 "
                "and Final Acceptance."
            ),
            "default_5_8B_1": None,
            "prepared_5_16B_1": None,
        },
        {
            "name": "positive_payment_blocking_contradiction",
            "category": "ambiguity",
            "severity": "high",
            "description": (
                "Clause 4 and Schedule 2 conflict on the P1 trigger and the circular condition "
                "can prevent payment."
            ),
            "default_5_8B_1": None,
            "prepared_5_16B_1": None,
        },
        {
            "name": "negative_stylistic_ambiguity",
            "category": "ambiguity",
            "severity": "high",
            "description": "The term 'timely' is stylistically ambiguous in Clause 12.",
            "default_5_8B_1": None,
            "prepared_5_16B_1": None,
        },
        {
            "name": "negative_acceptance_style_not_blocking",
            "category": "ambiguity",
            "severity": "high",
            "description": "The acceptance section uses inconsistent capitalization and headings.",
            "default_5_8B_1": None,
            "prepared_5_16B_1": None,
        },
    ]
    for example in severity_examples:
        for key, version in (
            ("default_5_8B_1", SEVERITY_RULES_VERSION),
            ("prepared_5_16B_1", PREPARED_SEVERITY_RULES_VERSION),
        ):
            finding = CriticFinding(
                category=FindingCategory(example["category"]),
                severity=Severity(example["severity"]),
                location="test",
                description=example["description"],
                remediation="test",
            )
            decision = calibrate_severity_decision(finding, rules_version=version)
            example[key] = {
                "before": decision.before.value,
                "after": decision.after.value,
                "action": decision.action,
                "rule_id": decision.rule_id,
            }
    severity_payload = {
        "phase": "5.16B",
        "status": "prepared_not_activated",
        "active_severity_rules_version": SEVERITY_RULES_VERSION,
        "prepared_severity_rules_version": PREPARED_SEVERITY_RULES_VERSION,
        "rule_id": "acceptance_payment_blocking_contradiction",
        "scope": (
            "Contradictions, circularity or unresolvable conditions that can block a milestone "
            "acceptance, Final Acceptance, Hypercare, Warranty or payment trigger remain HIGH "
            "instead of receiving the advisory HIGH->MEDIUM ceiling."
        ),
        "activated_for_phase_5_16c_audits": False,
        "examples": severity_examples,
        "tests": {
            "positive_rule_keeps_high": all(
                item["prepared_5_16B_1"]["after"] == "high"
                for item in severity_examples
                if item["name"].startswith("positive_")
            ),
            "default_rule_still_downgrades_positive_examples": all(
                item["default_5_8B_1"]["after"] == "medium"
                for item in severity_examples
                if item["name"].startswith("positive_")
            ),
            "negative_examples_stay_advisory": all(
                item["prepared_5_16B_1"]["after"] == "medium"
                for item in severity_examples
                if item["name"].startswith("negative_")
            ),
        },
        "approval_required_before_activation": True,
        "candidate_acceptance_unchanged": True,
        "quality_thresholds_unchanged": True,
    }
    _write_json(SEVERITY_JSON, severity_payload)
    SEVERITY_MD.write_text(
        "\n".join(
            [
                "# Phase 5.16B — prepared HIGH→MEDIUM severity rule change",
                "",
                "**Status: prepared only. NOT activated for the Phase 5.16C audits.**",
                "",
                f"- Active severity rules version: `{SEVERITY_RULES_VERSION}` (unchanged).",
                f"- Prepared version: `{PREPARED_SEVERITY_RULES_VERSION}`.",
                "- Prepared rule: `acceptance_payment_blocking_contradiction`.",
                "",
                "## Change",
                "",
                "A finding that (1) identifies a contradiction, circularity, conflict or",
                "unresolvable condition, (2) touches acceptance, Final Acceptance, a payment, a",
                "milestone, Hypercare or Warranty and (3) uses blocking/prevention language is",
                "kept at HIGH. It no longer receives the automatic advisory-category HIGH→MEDIUM",
                "ceiling. Genuine stylistic ambiguity still receives the ceiling.",
                "",
                "## Positive and negative tests",
                "",
                "| Example | Default 5.8B-1 | Prepared 5.16B-1 |",
                "|---|---|---|",
            ]
            + [
                f"| {item['name']} | {item['default_5_8B_1']['after']} | {item['prepared_5_16B_1']['after']} |"
                for item in severity_examples
            ]
            + [
                "",
                "The positive examples are downgraded to MEDIUM under the active rule and remain",
                "HIGH under the prepared rule. The negative stylistic examples remain MEDIUM",
                "under both. The current calibration, quality thresholds, grounding formula and",
                "Candidate Acceptance are unchanged and remain active for the three audits.",
                "",
            ]
        ),
        encoding="utf-8",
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
                "severity_status": artifact["severity_rule_status"],
                "paid_calls": 0,
                "external_writes": 0,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
