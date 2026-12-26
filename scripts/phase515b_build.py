#!/usr/bin/env python3
"""Build deterministic Scenario B Revision 5 and the Phase 5.15B audit-completeness artifacts.

Offline only.  The script reads the saved Revision 4 input from the immutable audit trail,
applies owner decisions B10-B12 through the commercial synchroniser and Blueprint v1.1.0,
runs every deterministic check, reclassifies the Revision 4 findings without changing the
historical audit, and writes the candidate, diff, checks and classification artifacts.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import pathlib
import sys
import tempfile
from datetime import UTC, datetime
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from pypdf import PdfReader  # noqa: E402

from sowsprint.export.sow_pdf import render_sow_pdf  # noqa: E402
from sowsprint.models import SOWDocument  # noqa: E402
from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_live as sbl  # noqa: E402
from sowsprint.review import scenario_b_rules as rules  # noqa: E402
from sowsprint.review import scenario_b_upgrade as upgrade  # noqa: E402
from sowsprint.review.acceptance import (  # noqa: E402
    NEWLY_DETECTED_EXISTING,
    RESOLVED,
    classify_finding_origin,
    finding_key,
)

DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"
ARCHIVE = FIXTURES / "archive"
AUDIT_ROOT = ROOT / "data" / "scenario_b_live" / "audit-trail"
CANDIDATE_JSON = DOCS / "phase5.15b-revision-5-candidate.json"
DIFF_JSON = DOCS / "phase5.15b-revision-4-to-5-diff.json"
DIFF_MD = DOCS / "phase5.15b-revision-4-to-5-diff.md"
CHECKS_JSON = DOCS / "phase5.15b-deterministic-checks.json"
CLASSIFICATION_JSON = DOCS / "phase5.15b-rev4-finding-classification.json"
CLASSIFICATION_MD = DOCS / "phase5.15b-rev4-finding-classification.md"


def _write_json(path: pathlib.Path, payload: Any) -> None:
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _sha_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _canonical(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)


def _sha_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _unified_diff(before: Any, after: Any) -> str:
    before_lines = json.dumps(
        before, indent=2, ensure_ascii=False, sort_keys=True, default=str
    ).splitlines()
    after_lines = json.dumps(
        after, indent=2, ensure_ascii=False, sort_keys=True, default=str
    ).splitlines()
    return "\n".join(
        difflib.unified_diff(
            before_lines,
            after_lines,
            fromfile="revision-4/document.json",
            tofile="revision-5/document.json",
            lineterm="",
        )
    )


def _pdf_text(document: dict[str, Any]) -> str:
    with tempfile.TemporaryDirectory(prefix="scenario-b-5-") as temporary:
        path = pathlib.Path(temporary) / "revision-5.pdf"
        render_sow_pdf(SOWDocument.model_validate(document), path)
        reader = PdfReader(str(path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)


def _finding_set(entry_id: str) -> list[dict[str, Any]]:
    payload = json.loads(
        (AUDIT_ROOT / "audits" / entry_id / "final-verdict.json").read_text(
            encoding="utf-8"
        )
    )
    return list(payload.get("findings") or [])


def _clause(document: dict[str, Any], number: str) -> str:
    return next(
        str(item.get("body") or "")
        for item in document.get("clauses") or []
        if str(item.get("number")) == number
    )


def _schedule1_m4(document: dict[str, Any]) -> dict[str, Any]:
    for schedule in document.get("schedules") or []:
        if str(schedule.get("schedule")) == "1":
            for milestone in schedule.get("milestones") or []:
                if str(milestone.get("id")) == "M4":
                    return milestone
    return {}


def _verify_pre_existing(
    parent: dict[str, Any], candidate: dict[str, Any]
) -> dict[str, Any]:
    archived_commercial = json.loads(
        (ARCHIVE / "commercial-terms-v5.14B-1.json").read_text(encoding="utf-8")
    )
    archived_previous = json.loads(
        (ARCHIVE / "commercial-terms-v5.13A-2.json").read_text(encoding="utf-8")
    )
    parent_schedule1 = _schedule1_m4(parent)
    candidate_schedule1 = _schedule1_m4(candidate)
    sowb13_parent = [
        criterion
        for story in (parent_schedule1.get("epics") or [{}])[0].get("stories") or []
        if str(story.get("title") or "").startswith("SOWB-13")
        for criterion in story.get("acceptance_criteria") or []
    ]
    sowb13_candidate = [
        criterion
        for story in (candidate_schedule1.get("epics") or [{}])[0].get("stories") or []
        if str(story.get("title") or "").startswith("SOWB-13")
        for criterion in story.get("acceptance_criteria") or []
    ]
    verifications = {
        "5; Schedule 1, SOWB-13": {
            "clause_5_identical": _clause(parent, "5") == _clause(candidate, "5"),
            "clause_6_identical": _clause(parent, "6") == _clause(candidate, "6"),
            "clause_8_identical": _clause(parent, "8") == _clause(candidate, "8"),
            "m4_objective_identical": (
                parent_schedule1.get("objective") == candidate_schedule1.get("objective")
            ),
            "sowb13_criteria_identical": sowb13_parent == sowb13_candidate,
            "parent_wording": "GIVEN cutover is complete WHEN hypercare begins",
            "parent_wording_present": any(
                "cutover is complete" in item and "hypercare begins" in item
                for item in sowb13_parent
            ),
            "parent_objective": parent_schedule1.get("objective"),
            "parent_clause_5_sha256": _sha_text(_clause(parent, "5")),
            "parent_clause_6_sha256": _sha_text(_clause(parent, "6")),
            "parent_clause_8_sha256": _sha_text(_clause(parent, "8")),
        },
        "4; payment_schedule.P1": {
            "clause_4_identical": _clause(parent, "4") == _clause(candidate, "4"),
            "payment_schedule_identical": (
                parent.get("payment_schedule") == candidate.get("payment_schedule")
            ),
            "commercial_payments_identical_5_13A_2_to_5_14B_1": (
                archived_previous.get("payments") == archived_commercial.get("payments")
            ),
            "parent_offline_demonstration_wording_present": (
                "fixed Blueprint baseline recorded in the offline demonstration"
                in _clause(parent, "4")
            ),
            "parent_clause_4_sha256": _sha_text(_clause(parent, "4")),
        },
        "15": {
            "clause_15_identical": _clause(parent, "15") == _clause(candidate, "15"),
            "reconciliation_identical_5_13A_2_to_5_14B_1": (
                (
                    archived_previous.get("termination_reconciliation") or {}
                ).get("reconciliation")
                == (
                    archived_commercial.get("termination_reconciliation") or {}
                ).get("reconciliation")
            ),
            "parent_missing_supplier_deadline": (
                "ten (10) Business Days" not in _clause(parent, "15")
            ),
            "parent_refund_basis": "30 calendar days after final reconciliation",
            "parent_clause_15_sha256": _sha_text(_clause(parent, "15")),
        },
    }
    flags = {
        location: all(
            value
            for key, value in details.items()
            if key.endswith("_identical")
            or key
            in {
                "parent_wording_present",
                "parent_offline_demonstration_wording_present",
                "parent_missing_supplier_deadline",
            }
        )
        for location, details in verifications.items()
    }
    return {
        "pre_existing": flags,
        "verification": verifications,
        "all_pre_existing": all(flags.values()),
    }


def build() -> dict[str, Any]:
    inputs = sbl.load_live_inputs()
    commercial = inputs["commercial"]
    if commercial.get("commercial_record_version") != "5.15A-1":
        raise SystemExit("active commercial record must be 5.15A-1")
    parent = upgrade.load_saved_revision_document(revision_number=4)
    bundle = upgrade.build_scenario_b_revision_5_candidate(
        parent["document"], live_inputs=inputs
    )
    candidate = bundle["document"]
    if bundle["change_summary"]["unexpected_changed_fields"]:
        raise SystemExit("Revision 5 has unexpected changed fields")
    if bundle["change_summary"]["unexpected_changed_clause_numbers"]:
        raise SystemExit("Revision 5 has unexpected changed clauses")
    pdf_text = _pdf_text(candidate)
    pdf_consistency = sb.validate_pdf_consistency(candidate)
    advanced = rules.advanced_deterministic_checks(
        candidate,
        commercial,
        blueprint_fixture=inputs["blueprint_fixture"],
        manifest=inputs["manifest"],
        pdf_text=pdf_text,
    )
    resolution = rules.revision_4_finding_resolution(
        candidate, commercial, inputs["blueprint_fixture"]
    )
    if not advanced["ok"]:
        raise SystemExit("Revision 5 failed a new deterministic check")
    if not resolution["all_resolved"]:
        raise SystemExit("Revision 5 does not deterministically resolve all three Revision 4 findings")
    if not bundle["validation"]["ok"]:
        raise SystemExit("Revision 5 live validation failed")

    blueprint = inputs["blueprint_fixture"]
    artifact = {
        "artifact_type": "scenario_b_synthetic_sow_revision",
        "scenario_id": sb.SCENARIO_ID,
        "phase": "5.15B",
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — SOW REVISION 5 CANDIDATE — DETERMINISTIC B10-B12 OWNER "
            "DECISIONS + BLUEPRINT v1.1.0, NOT YET AUDITED"
        ),
        "synthetic_marker": sb.SYNTHETIC_MARKER,
        "revision_number": 5,
        "document_revision_field": bundle["document_revision_field"],
        "audit_status": "NOT_AUDITED",
        "candidate_acceptance_status": "NOT_EVALUATED",
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
        "rules_version": sb.SCENARIO_B_RULES_VERSION,
        "commercial_record_version": commercial.get("commercial_record_version"),
        "blueprint": {
            "id": blueprint.get("id"),
            "version": blueprint.get("version"),
            "sha256": blueprint.get("sha256"),
            "previous_version": blueprint.get("previous_version"),
            "previous_sha256": (
                (blueprint.get("change_history") or [{}])[0].get("sha256")
            ),
        },
        "parent": {
            "revision_number": 4,
            "record_revision": 4,
            "status": "rejected",
            "audit_entry_id": parent["audit_entry_id"],
            "audit_id": parent["audit_id"],
            "snapshot_digest": parent["snapshot_digest"],
            "input_document_sha256": parent["input_document_sha256"],
            "document_sha256": parent["document_sha256"],
        },
        "expected_changed_clauses": bundle["expected_changed_clauses"],
        "expected_changed_fields": bundle["expected_changed_fields"],
        "change_summary": bundle["change_summary"],
        "sync_report": bundle["sync_report"],
        "revision_4_findings_resolved": resolution,
        "producer": {
            "function": (
                "sowsprint.review.scenario_b_upgrade."
                "build_scenario_b_revision_5_candidate"
            ),
            "deterministic": True,
            "llm_calls": 0,
            "network_calls": 0,
            "external_writes": 0,
            "legal_calls": 0,
            "full_regeneration": False,
            "source": (
                "saved Revision 4 audit-trail input + commercial record 5.15A-1 + "
                "Blueprint SOWB-BLUEPRINT-001 v1.1.0"
            ),
            "note": (
                "Deterministic B10-B12 owner-decision application; the only intended changes are "
                "the declared clauses/fields. No full SOW regeneration, Legal call or Critic call."
            ),
        },
        "validation": {
            "ok": bundle["validation"]["ok"],
            "errors": bundle["validation"]["errors"],
            "semantic": bundle["validation"]["semantic"],
            "consistency": bundle["validation"]["consistency"],
            "blueprint_findings": bundle["validation"]["blueprint_findings"],
            "schedule_findings": bundle["validation"]["schedule_findings"],
            "pdf_consistency_ok": bool(pdf_consistency.get("ok")),
            "advanced_deterministic_checks_ok": advanced["ok"],
        },
        "document_sha256": bundle["document_sha256"],
        "document": candidate,
    }
    _write_json(CANDIDATE_JSON, artifact)

    diff_text = _unified_diff(parent["document"], candidate)
    diff_payload = {
        "phase": "5.15B",
        "parent_revision": 4,
        "candidate_revision": 5,
        "changed_fields": bundle["change_summary"]["changed_fields"],
        "changed_clauses": bundle["change_summary"]["changed_clause_numbers"],
        "material_regression": bundle["change_summary"]["material_regression"],
        "before": {
            "document_sha256": parent["document_sha256"],
            "blueprint_version": parent["document"].get("blueprint_version"),
            "blueprint_sha256": parent["document"].get("blueprint_sha256"),
        },
        "after": {
            "document_sha256": bundle["document_sha256"],
            "blueprint_version": candidate.get("blueprint_version"),
            "blueprint_sha256": candidate.get("blueprint_sha256"),
        },
        "sync_report": bundle["sync_report"],
        "unified_diff": diff_text,
        "note": (
            "The deterministic Revision 4 -> 5 diff applies owner decisions B10-B12 and Blueprint "
            "v1.1.0 across the declared clauses/fields only."
        ),
    }
    _write_json(DIFF_JSON, diff_payload)
    DIFF_MD.write_text(
        "\n".join(
            [
                "# Scenario B Revision 4 → Revision 5 diff",
                "",
                "**SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.**",
                "",
                f"- Parent: Revision 4 (`{parent['audit_id']}`), document "
                f"`{parent['document_sha256']}`",
                f"- Candidate: Revision 5, document `{bundle['document_sha256']}`",
                "- Changed fields: "
                + ", ".join(f"`{item}`" for item in bundle["change_summary"]["changed_fields"]),
                "- Changed clauses: "
                + ", ".join(
                    f"`{item}`" for item in bundle["change_summary"]["changed_clause_numbers"]
                ),
                "- Material regression: "
                + str(bundle["change_summary"]["material_regression"]).lower(),
                "",
                "## Why these changes",
                "",
                "- B10: P1 trigger and Clause 4.4 permitted-trigger clarity.",
                "- B11: Supplier final-reconciliation deadline and earlier-of refund trigger.",
                "- B12: SOWB-13 isolated synthetic simulation and M4 objective wording.",
                "- Blueprint v1.1.0 synchronised into Clause 3, Schedule 1, the SOW metadata and PDF.",
                "",
                "## Deterministic unified diff",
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
        "phase": "5.15B",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "candidate_document_sha256": bundle["document_sha256"],
        "commercial_record_version": commercial.get("commercial_record_version"),
        "blueprint_version": blueprint.get("version"),
        "blueprint_sha256": blueprint.get("sha256"),
        "revision_4_findings_resolved": resolution,
        "five_deterministic_checks": advanced,
        "deterministic_findings_count": sum(
            len(item.get("findings") or [])
            for item in advanced["checks"].values()
        ),
        "live_validation_ok": bundle["validation"]["ok"],
        "live_validation_errors": bundle["validation"]["errors"],
        "semantic_claims_verified": bundle["validation"]["semantic"].get("claims_verified"),
        "semantic_claims": bundle["validation"]["semantic"].get("claims"),
        "consistency_findings": bundle["validation"]["consistency"],
        "pdf_consistency": {
            "ok": bool(pdf_consistency.get("ok")),
            "checks": pdf_consistency.get("checks")
            or [
                {
                    "name": "pdf_render_consistency",
                    "ok": bool(pdf_consistency.get("ok")),
                    "detail": pdf_consistency.get("error") or "checked",
                }
            ],
        },
        "severity_policy": {
            "severity_rules_version": "5.8B-1",
            "changed": False,
            "analysis": "docs/fin-509/phase5.15b-severity-downgrade-analysis.md",
            "separate_approval_required_for_any_change": True,
        },
        "pre_critic_ready": True,
    }
    _write_json(CHECKS_JSON, checks_payload)

    rev1 = _finding_set("0001-audit-18f09d8a59c1638e")
    rev2 = _finding_set("0002-audit-d08d8040e4a26621")
    rev3 = _finding_set("0004-audit-5180ab6de428e31b")
    rev4 = _finding_set("0006-audit-462a27e9677a3d32")
    rev3_document = upgrade.load_saved_revision_document(revision_number=3)["document"]
    pre_existing = _verify_pre_existing(rev3_document, parent["document"])
    if not pre_existing["all_pre_existing"]:
        raise SystemExit(
            "could not verify every Revision 4 finding against pre-existing parent text"
        )
    flags = pre_existing["pre_existing"]
    flags_by_key = {
        finding_key(finding): bool(flags.get(str(finding.get("location"))))
        for finding in rev4
    }
    classifications = classify_finding_origin(
        previous=rev3,
        current=rev4,
        earlier=rev1 + rev2,
        pre_existing=flags_by_key,
    )
    current_status = [
        item.status
        for item in classifications
        if finding_key(item.finding) in {finding_key(f) for f in rev4}
    ]
    resolved_status = [
        item.status
        for item in classifications
        if finding_key(item.finding) in {finding_key(f) for f in rev3}
    ]
    if current_status != [NEWLY_DETECTED_EXISTING] * 3:
        raise SystemExit(
            "the three Revision 4 findings were not all classified as Newly detected existing: "
            f"{current_status}"
        )
    if resolved_status != [RESOLVED]:
        raise SystemExit(
            "the Revision 3 finding was not classified as Resolved: " + repr(resolved_status)
        )
    classification_payload = {
        "phase": "5.15B",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "offline_only": True,
        "historical_audit_modified": False,
        "historical_audit_file": "docs/fin-509/phase5.14-audit-report.json",
        "historical_audit_sha256": _sha_file(DOCS / "phase5.14-audit-report.json"),
        "method": (
            "Revision 4 audit findings classified against the Revision 3 audit findings, the "
            "Revision 1-2 earlier findings and verified pre-existing parent text. This artifact "
            "does not rewrite the historical 5.14 audit or its Candidate Acceptance result."
        ),
        "previous_revision": 3,
        "candidate_revision": 4,
        "previous_findings": rev3,
        "earlier_findings": rev1 + rev2,
        "candidate_findings": rev4,
        "pre_existing_verification": pre_existing,
        "classifications": [
            {
                "location": item.finding.get("location"),
                "description": item.finding.get("description"),
                "category": item.finding.get("category"),
                "severity": item.finding.get("severity"),
                "finding_key": finding_key(item.finding),
                "status": item.status,
                "matched_key": item.matched_key,
                "confidence": item.confidence,
                "rationale": item.rationale,
                "origin_evidence": item.origin_evidence,
            }
            for item in classifications
        ],
        "summary": {
            status: sum(1 for item in classifications if item.status == status)
            for status in sorted({item.status for item in classifications})
        },
        "status_taxonomy": [
            "Resolved",
            "Persisting",
            "Newly detected existing",
            "Introduced regression",
            "Uncertain",
        ],
        "candidate_acceptance_unchanged": True,
    }
    _write_json(CLASSIFICATION_JSON, classification_payload)
    lines = [
        "# Scenario B Revision 4 findings — offline origin classification",
        "",
        "**Historical audit unchanged. This is an offline completeness artifact, not a new audit.**",
        "",
        "Taxonomy: Resolved, Persisting, Newly detected existing, Introduced regression, Uncertain.",
        "",
        "| Location | Candidate Revision 4 finding | Status | Rationale |",
        "|---|---|---|---|",
    ]
    for item in classifications:
        lines.append(
            "| "
            + str(item.finding.get("location"))
            + " | "
            + str(item.finding.get("description")).replace("|", "/")[:180]
            + " | **"
            + item.status
            + "** | "
            + item.rationale
            + " |"
        )
    lines.extend(
        [
            "",
            "All three Revision 4 findings were verified as pre-existing in the Revision 3 parent "
            "text and were therefore classified **Newly detected existing**. The Revision 3 "
            "intellectual-property finding absent from Revision 4 was classified **Resolved**. "
            "No historical audit, status or acceptance record was rewritten.",
            "",
        ]
    )
    CLASSIFICATION_MD.write_text("\n".join(lines), encoding="utf-8")
    return artifact


def main() -> int:
    artifact = build()
    print(
        json.dumps(
            {
                "candidate": str(CANDIDATE_JSON.relative_to(ROOT)),
                "document_sha256": artifact["document_sha256"],
                "changed_fields": artifact["change_summary"]["changed_fields"],
                "changed_clauses": artifact["change_summary"]["changed_clause_numbers"],
                "validation_ok": artifact["validation"]["ok"],
                "advanced_checks_ok": artifact["validation"][
                    "advanced_deterministic_checks_ok"
                ],
                "rev4_findings_resolved": artifact["revision_4_findings_resolved"],
                "paid_calls": 0,
                "external_writes": 0,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
