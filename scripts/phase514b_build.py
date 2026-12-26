#!/usr/bin/env python3
"""Build the deterministic Scenario B Revision 4 candidate and its provenance artifacts.

Offline only: no model, network, Jira/Notion, Film or verifier call and no database write.
It reads the saved Revision 3 input from the immutable audit trail, renders the approved
Phase 5.14B commercial record into the single structured intellectual-property summary plus
the other derived liability fields, checks that only that field changed, and writes the
candidate, the Revision 3 -> 4 diff and the owner-approved exact-text record.
"""

from __future__ import annotations

import copy
import difflib
import hashlib
import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_live as sbl  # noqa: E402
from sowsprint.review import scenario_b_rules as rules  # noqa: E402
from sowsprint.review import scenario_b_upgrade as upgrade  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"
CANDIDATE_JSON = DOCS / "phase5.14b-revision-4-candidate.json"
DIFF_JSON = DOCS / "phase5.14b-revision-3-to-4-diff.json"
DIFF_MD = DOCS / "phase5.14b-revision-3-to-4-diff.md"
OWNER_TEXT_JSON = DOCS / "phase5.14b-owner-approved-ip-text.json"
SYNC_JSON = DOCS / "phase5.14b-commercial-sync-report.json"


def _write_json(path: pathlib.Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _sha_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _canonical(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)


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
            fromfile="revision-3/document.json",
            tofile="revision-4/document.json",
            lineterm="",
        )
    )


def _b7_b8_b9_preserved(previous: dict[str, Any], current: dict[str, Any]) -> dict[str, Any]:
    """The new record may add only the approved IP field and change its own version pointers."""
    checked: dict[str, Any] = {}
    for key in (
        "payments",
        "payment_terms",
        "acceptance_process",
        "final_acceptance_definition",
        "pro_rata",
        "termination_reconciliation",
        "retention",
        "service_levels",
        "precedence",
        "variation_record",
        "warranty_days",
        "warranty_scope",
        "hypercare_days",
        "service_credits",
        "defect_remediation",
    ):
        checked[key] = previous.get(key) == current.get(key)
    previous_liability = copy.deepcopy(previous.get("liability") or {})
    current_liability = copy.deepcopy(current.get("liability") or {})
    statement = current_liability.pop("intellectual_property_liability_statement", "")
    checked["liability_except_approved_ip_statement"] = previous_liability == current_liability
    checked["approved_ip_statement_present"] = statement == rules.APPROVED_IP_LIABILITY_STATEMENT
    return {
        "all_preserved": all(checked.values()),
        "checks": checked,
    }


def build() -> dict[str, Any]:
    inputs = sbl.load_live_inputs()
    commercial = inputs["commercial"]
    if commercial.get("commercial_record_version") != "5.14B-1":
        raise SystemExit("active commercial record must be 5.14B-1")
    archived = json.loads(
        (FIXTURES / "archive" / "commercial-terms-v5.13A-2.json").read_text(
            encoding="utf-8"
        )
    )
    preservation = _b7_b8_b9_preserved(archived, commercial)
    if not preservation["all_preserved"]:
        raise SystemExit("B7-B9 commercial decisions changed; refusing to build Revision 4")

    parent = upgrade.load_saved_revision_document(revision_number=3)
    bundle = upgrade.build_scenario_b_revision_4_candidate(
        parent["document"], live_inputs=inputs
    )
    candidate = bundle["document"]
    if bundle["change_summary"]["changed_fields"] != ["intellectual_property"]:
        raise SystemExit("Revision 4 changed more than the structured intellectual_property")
    if bundle["change_summary"]["unexpected_changed_fields"]:
        raise SystemExit("Revision 4 has unexpected changed fields")
    if bundle["change_summary"]["unexpected_changed_clause_numbers"]:
        raise SystemExit("Revision 4 has unexpected changed clauses")
    pdf = sb.validate_pdf_consistency(candidate)
    if not pdf.get("ok"):
        raise SystemExit(f"Revision 4 PDF consistency failed: {pdf}")

    artifact = {
        "artifact_type": "scenario_b_synthetic_sow_revision",
        "scenario_id": sb.SCENARIO_ID,
        "phase": "5.14B",
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — SOW REVISION 4 CANDIDATE — DETERMINISTIC APPROVED "
            "IP-SUMMARY CORRECTION, NOT YET AUDITED"
        ),
        "synthetic_marker": sb.SYNTHETIC_MARKER,
        "revision_number": 4,
        "document_revision_field": bundle["document_revision_field"],
        "audit_status": "NOT_AUDITED",
        "candidate_acceptance_status": "NOT_EVALUATED",
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
        "rules_version": sb.SCENARIO_B_RULES_VERSION,
        "commercial_record_version": commercial.get("commercial_record_version"),
        "parent": {
            "revision_number": 3,
            "record_revision": 3,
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
        "approved_ip_liability_statement": rules.APPROVED_IP_LIABILITY_STATEMENT,
        "b7_b8_b9_preserved_vs_5.13A-2": preservation,
        "producer": {
            "function": (
                "sowsprint.review.scenario_b_upgrade.build_scenario_b_revision_4_candidate"
            ),
            "deterministic": True,
            "llm_calls": 0,
            "network_calls": 0,
            "external_writes": 0,
            "legal_calls": 0,
            "full_regeneration": False,
            "source": "saved Revision 3 audit-trail input + approved commercial record 5.14B-1",
            "note": (
                "Deterministic approved-IP-summary correction; no full SOW regeneration, no "
                "Legal call, no Critic call."
            ),
        },
        "validation": {
            "ok": bundle["validation"]["ok"],
            "errors": bundle["validation"]["errors"],
            "semantic": bundle["validation"]["semantic"],
            "consistency": bundle["validation"]["consistency"],
            "blueprint_findings": bundle["validation"]["blueprint_findings"],
            "schedule_findings": bundle["validation"]["schedule_findings"],
            "pdf_consistency_ok": bool(pdf.get("ok")),
        },
        "document_sha256": bundle["document_sha256"],
        "document": candidate,
    }
    _write_json(CANDIDATE_JSON, artifact)

    diff_text = _unified_diff(parent["document"], candidate)
    previous_ip = str(parent["document"].get("intellectual_property") or "")
    current_ip = str(candidate.get("intellectual_property") or "")
    diff_payload = {
        "phase": "5.14B",
        "parent_revision": 3,
        "candidate_revision": 4,
        "changed_fields": bundle["change_summary"]["changed_fields"],
        "changed_clauses": bundle["change_summary"]["changed_clause_numbers"],
        "material_regression": bundle["change_summary"]["material_regression"],
        "before": {
            "document_sha256": parent["document_sha256"],
            "intellectual_property": previous_ip,
            "intellectual_property_sha256": _sha_text(previous_ip),
        },
        "after": {
            "document_sha256": bundle["document_sha256"],
            "intellectual_property": current_ip,
            "intellectual_property_sha256": _sha_text(current_ip),
            "approved_ip_liability_statement": rules.APPROVED_IP_LIABILITY_STATEMENT,
        },
        "derived_fields": bundle["sync_report"],
        "unified_diff": diff_text,
        "note": (
            "Only the structured intellectual_property field (and the revision/generated_at "
            "metadata) changed. Clause 9, Clause 14.5, executive summary, compliance notes, "
            "Schedule 2 and the PDF are rendered from the same approved record and are unchanged."
        ),
    }
    _write_json(DIFF_JSON, diff_payload)
    DIFF_MD.write_text(
        "\n".join(
            [
                "# Scenario B Revision 3 → Revision 4 diff",
                "",
                "**SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.**",
                "",
                f"- Parent: Revision 3 (`{parent['audit_id']}`), document "
                f"`{parent['document_sha256']}`",
                f"- Candidate: Revision 4, document `{bundle['document_sha256']}`",
                "- Changed fields: "
                + ", ".join(f"`{item}`" for item in bundle["change_summary"]["changed_fields"]),
                "- Changed clauses: none",
                "- Material regression: "
                + str(bundle["change_summary"]["material_regression"]).lower(),
                "",
                "## Structured `intellectual_property` change",
                "",
                "Before:",
                "",
                "```text",
                previous_ip,
                "```",
                "",
                "After:",
                "",
                "```text",
                current_ip,
                "```",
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

    owner_text = {
        "phase": "5.14B",
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — OWNER-APPROVED EXACT IP LIABILITY TEXT — NOT A REAL "
            "LEGAL OPINION OR REAL APPROVAL"
        ),
        "clarification_id": "clar-6f79f88e3d6cff7f",
        "matching_owner_decision": "B7",
        "source_record": "docs/fin-509/scenario-b/commercial-terms.json (5.14B-1)",
        "source_field": "liability.intellectual_property_liability_statement",
        "approved_exact_text": rules.APPROVED_IP_LIABILITY_STATEMENT,
        "applies_to": [
            "intellectual_property liability paragraph",
            "Clause 9 (already states the same combined cap)",
            "Clause 14.5 (already allocates under Clause 9.2)",
            "Schedule 2 (already states the same structured caps)",
            "rendered PDF",
        ],
        "no_new_commercial_terms": True,
        "implementation": (
            "sowsprint.review.scenario_b_commercial_sync.synchronise_scenario_b_commercial_text "
            "renders every derived liability text field from the structured commercial record; "
            "Revision 4 carries this exact paragraph in intellectual_property."
        ),
    }
    _write_json(OWNER_TEXT_JSON, owner_text)
    _write_json(
        SYNC_JSON,
        {
            "phase": "5.14B",
            "commercial_record_version": commercial.get("commercial_record_version"),
            "approved_exact_text": rules.APPROVED_IP_LIABILITY_STATEMENT,
            "sync_report": bundle["sync_report"],
            "consistency_findings": bundle["validation"]["consistency"],
            "validation_ok": bundle["validation"]["ok"],
            "candidate_document_sha256": bundle["document_sha256"],
            "artifacts": {
                "candidate": str(CANDIDATE_JSON.relative_to(ROOT)),
                "diff_json": str(DIFF_JSON.relative_to(ROOT)),
                "diff_md": str(DIFF_MD.relative_to(ROOT)),
                "owner_approved_text": str(OWNER_TEXT_JSON.relative_to(ROOT)),
            },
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
                "changed_fields": artifact["change_summary"]["changed_fields"],
                "changed_clauses": artifact["change_summary"]["changed_clause_numbers"],
                "validation_ok": artifact["validation"]["ok"],
                "pdf_consistency_ok": artifact["validation"]["pdf_consistency_ok"],
                "b7_b8_b9_preserved": artifact["b7_b8_b9_preserved_vs_5.13A-2"][
                    "all_preserved"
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
