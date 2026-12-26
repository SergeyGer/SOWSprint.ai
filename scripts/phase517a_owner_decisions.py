#!/usr/bin/env python3
"""Record Phase 5.17A owner decisions B19-B25 and the Blueprint v1.3.0 change.

Offline only: no model, network, Jira/Notion, Film, verifier or database write.  The script
reads the active Scenario B commercial record and fixed Blueprint, verifies the archived
prior versions, and writes the immutable owner-decision artifact.  Clarification closures are
performed separately after the deterministic Revision 7 candidate exists.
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

from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_rules as rules  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"
ARCHIVE = FIXTURES / "archive"
OWNER_JSON = DOCS / "phase5.17a-owner-decisions.json"
OWNER_MD = DOCS / "phase5.17a-owner-decisions.md"


def _sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build() -> dict[str, Any]:
    commercial = _read(FIXTURES / "commercial-terms.json")
    blueprint = _read(FIXTURES / "technical-blueprint.json")
    semantic = _read(FIXTURES / "semantic-support-matrix.json")
    if commercial.get("commercial_record_version") != "5.17A-1":
        raise SystemExit("active commercial record must be 5.17A-1")
    if blueprint.get("version") != "1.3.0":
        raise SystemExit("active Blueprint must be v1.3.0")
    if rules.validate_commercial_record(commercial, require_current=True):
        raise SystemExit("active commercial record failed structured B19-B25 validation")
    if rules.validate_commercial_text_fields(commercial):
        raise SystemExit("active commercial text fields failed validation")
    archived_commercial = _read(ARCHIVE / "commercial-terms-v5.16A-1.json")
    archived_blueprint = _read(ARCHIVE / "technical-blueprint-v1.2.0.json")
    if archived_commercial.get("commercial_record_version") != "5.16A-1":
        raise SystemExit("archived commercial record is not 5.16A-1")
    if archived_blueprint.get("version") != "1.2.0":
        raise SystemExit("archived Blueprint is not v1.2.0")
    history = blueprint.get("change_history") or []
    for version, expected in (
        ("1.0.0", "a0b754b9478eb8bd19269fa3052325cd04a75be02a65ce9ecc19787331a457dd"),
        ("1.1.0", "5c768162fb89df3e841c443ca5d56af24880bfbd40135e54c0fd674be29c6eaf"),
        ("1.2.0", archived_blueprint.get("sha256")),
    ):
        if not any(
            item.get("version") == version and item.get("sha256") == expected
            for item in history
        ):
            raise SystemExit(
                f"Blueprint v1.3.0 change history does not preserve v{version} and its SHA-256"
            )

    decisions = [
        {
            "id": "B19",
            "title": "P6 / Final Acceptance timing",
            "linked_clarifications": [
                "clar-c0c9f3c13af1f6dc",
                "clar-63f6172e067c6d6c",
            ],
            "decision": rules.B19_P6_FINAL_ACCEPTANCE_STATEMENT,
            "implementation": (
                "Commercial final_acceptance_invoicing and payments[5].trigger, Clause 4.2(f), "
                "4.4, 4.5, 5.5-5.7, Schedule 2, acceptance_process, final_acceptance_definition, "
                "executive summary, assumptions, evidence and PDF all carry the exact B19 wording. "
                "The B17 later-of rule and the Hypercare/Warranty periods are kept."
            ),
            "verification": [
                "exact B19 wording in Clause 4, Clause 5 and Schedule 2",
                "P6 payment trigger uses the exact B19 wording",
                "M4 acceptance and complete Final Acceptance Pack delivery remain prerequisites",
                "payment remains due within 30 calendar days of a valid invoice",
                "B17 later-of review rule and hypercare/warranty periods unchanged",
            ],
            "status": "applied_deterministically_in_revision_7",
        },
        {
            "id": "B20",
            "title": "Invoice cap and Credit Notes",
            "linked_clarifications": ["clar-92b960e9c5231cf6"],
            "decision": (
                f"The USD 480,000 cap applies to aggregate net invoiced after valid Credit Notes: "
                f"{rules.B20_NET_INVOICED_FORMULA}; Maximum Net Invoiced = USD 480,000; "
                f"{rules.B20_ADDITIONAL_INVOICE_FORMULA}. Earned Amount is at most USD 480,000; "
                "an additional invoice cannot cause a Net Invoiced cap breach; a Credit Note is "
                "documented and linked to corrected accruals; credits and refunds are not "
                "double-counted. B8, B11 and B14 are kept."
            ),
            "implementation": (
                "Commercial invoice_cap and reconciliation fields, Clause 15.3 and 15.5, Schedule 2, "
                "termination narrative, executive summary, assumptions, evidence and PDF are "
                "synchronised. The invoice_reconciliation function implements the approved worked "
                "examples."
            ),
            "verification": [
                "Net Invoiced = Total Invoices - Valid Credit Notes",
                "Maximum Net Invoiced = USD 480,000",
                "Additional Invoice = max(0, Earned Amount - Net Invoiced)",
                "worked examples 480k/0/480k, 480k/30k/470k, 480k/30k/480k and 480k/0/450k pass",
                "Credit Note documented and linked; no double counting; B8/B11/B14 kept",
            ],
            "status": "applied_deterministically_in_revision_7",
        },
        {
            "id": "B21",
            "title": "Business Day definition",
            "linked_clarifications": ["clar-6a1572c91b7aaf34"],
            "decision": rules.B21_BUSINESS_DAY_DEFINITION,
            "implementation": (
                "Commercial business_day object with the official Berlin 2026/2027 holiday table, "
                "Clause 1.5, Clause 5/6/15 deadline rules, schedule_basis, acceptance_process, "
                "evidence and PDF. The calendar helper uses Berlin holidays and Europe/Berlin, "
                "including the DST-aware deadline conversion."
            ),
            "verification": [
                "exact B21 definition in Clause 1 and the commercial record",
                "weekends and Berlin holidays are excluded; next Business Day after 24 Dec 2026 is 28 Dec",
                "year rollover and Europe/Berlin DST handled",
                "17:00 Europe/Berlin deadline for review/correction/re-review/reconciliation/escalation",
                "Severity 1 restoration uses corresponding local time; 4-hour response remains continuous",
                "calendar-day periods unchanged",
            ],
            "status": "applied_deterministically_in_revision_7",
        },
        {
            "id": "B22",
            "title": "Revision traceability",
            "linked_clarifications": ["clar-3d31703c9521380e"],
            "decision": (
                "Single user-facing numbering starting at 1; internal 0-based index allowed for "
                "backward compatibility; explicit revision_index, revision_number and "
                "revision_label fields; the Critic receives the unambiguous user-facing Revision 7; "
                "document, Critic input, evidence, Clause 7, PDF/Word, Workspace and "
                "approval/publication records agree; decision application history shows first "
                "applied revisions and persistence; historical decisions and audit trail unchanged."
            ),
            "implementation": (
                "Commercial revision_traceability, SOWDocument fields, Clause 7 decision history, "
                "Critic context, evidence source, Word surface and the audit binding identifiers "
                "carry Revision 7 (index 6, number 7)."
            ),
            "verification": [
                "document carries revision_index 6, revision_number 7 and revision_label 'Revision 7'",
                "Clause 7 and evidence show B7-B9/R3, B10-B12/R4, B13-B18/R6, B19-B25/R7",
                "historical decisions and audit entries are not retroactively changed",
                "no historical revision hash changed",
            ],
            "status": "applied_deterministically_in_revision_7",
        },
        {
            "id": "B23",
            "title": "Repeated rejection and remediation",
            "linked_clarifications": [],
            "decision": rules.B23_REPEATED_REJECTION_RULE,
            "implementation": (
                "Commercial repeated_rejection object, Clause 5.4, Clause 5.5A references, "
                "acceptance_process, final_acceptance_definition, Schedule 2, executive summary, "
                "assumptions, evidence and PDF. Applies to individual stories, milestone acceptance "
                "and Final Acceptance; periods are unchanged."
            ),
            "verification": [
                "four permitted grounds are stated and no others",
                "each rejection must describe the violation and cite the applicable criterion",
                "re-review must not introduce requirements outside agreed scope",
                "the rule applies to stories, milestones and Final Acceptance",
                "review/fix/escalation periods unchanged",
            ],
            "status": "applied_deterministically_in_revision_7",
        },
        {
            "id": "B24",
            "title": "Acceptance pack REQ-B-06 statement",
            "linked_clarifications": [],
            "decision": rules.B24_ACCEPTANCE_PACK_STATEMENT,
            "implementation": (
                "REQ-B-06 acceptance criterion, Clause 5.1, Blueprint v1.3.0 SOWB-13, Schedule 1, "
                "Schedule 2, the acceptance-pack acceptance_process and evidence carry the exact "
                "statement. The commercial acceptance_pack_statement object records the actual "
                "current-run flags (all false) and generation-time wording requirement."
            ),
            "verification": [
                "exact B24 statement in Clause 5.1, SOWB-13, Schedule 1 and Schedule 2",
                "commercial flags confirm no real customer approval, legal approval, provisioning or Jira/Notion write",
                "the wording is generated from current-run state and reflects changes at generation time",
                "REQ-B-06 acceptance criterion carries the statement",
            ],
            "status": "applied_deterministically_in_revision_7",
        },
        {
            "id": "B25",
            "title": "GDPR evidence",
            "linked_clarifications": [],
            "decision": rules.B25_GDPR_EVIDENCE_STATEMENT,
            "implementation": (
                "Clause 10.2, the data_protection field, the commercial gdpr_evidence object, "
                "compliance notes, evidence and PDF use the exact narrowed statement. B18, the DPO "
                "consultation fixture, the DPIA fixture and the synthetic limits are kept."
            ),
            "verification": [
                "exact B25 wording in Clause 10.2",
                "no broad GDPR-principles/compliance/certification claim remains",
                "B18 retention simulation, DPO/DPIA fixtures and synthetic limits preserved",
                "only data minimisation, synthetic processing records, retention-period simulation and deletion-event logging are demonstrated",
            ],
            "status": "applied_deterministically_in_revision_7",
        },
    ]
    payload = {
        "record": "phase5.17a-owner-decisions.json",
        "record_version": "5.17A-1",
        "phase": "5.17A",
        "scenario": "B",
        "scenario_id": sb.SCENARIO_ID,
        "synthetic": True,
        "synthetic_marker": sb.SYNTHETIC_MARKER,
        "not_legal_advice": True,
        "is_real_signature": False,
        "is_real_approval": False,
        "is_real_legal_opinion": False,
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "decision_procedure": {
            "clause": "7",
            "method": "synthetic written owner-decision record for the offline demonstration",
            "variation_record_id": "SYN-COMMERCIAL-VARIATION-01",
            "synthetic_decision": True,
            "real_signatures": False,
            "real_legal_opinion": False,
            "note": (
                "B19-B25 are recorded as synthetic owner decisions. They are not real signatures, "
                "approvals or legal opinions; human approval remains NOT_REQUESTED."
            ),
        },
        "prior_history": {
            "commercial_record_version": "5.16A-1",
            "commercial_archive_file": (
                "docs/fin-509/scenario-b/archive/commercial-terms-v5.16A-1.json"
            ),
            "commercial_archive_sha256": _sha(ARCHIVE / "commercial-terms-v5.16A-1.json"),
            "blueprint_version": "1.2.0",
            "blueprint_archive_file": (
                "docs/fin-509/scenario-b/archive/technical-blueprint-v1.2.0.json"
            ),
            "blueprint_archive_sha256": _sha(ARCHIVE / "technical-blueprint-v1.2.0.json"),
            "snapshot_directory": "docs/fin-509/scenario-b/archive/phase5.16A-1",
            "previous_decisions": [
                "B7", "B8", "B9", "B10", "B11", "B12", "B13", "B14", "B15", "B16", "B17", "B18"
            ],
            "previous_audits": [
                "audit-18f09d8a59c1638e (Revision 1)",
                "audit-d08d8040e4a26621 (Revision 2)",
                "audit-5180ab6de428e31b (Revision 3)",
                "audit-462a27e9677a3d32 (Revision 4, rejected)",
                "audit-11faa7aab9b44f38 (Revision 5, rejected)",
                "audit-14a898e3385500ea (Revision 6, rejected)",
            ],
            "all_previous_decisions_remain_valid": True,
            "historical_revisions_1_to_6_preserved": True,
        },
        "commercial_requirements_record": {
            "version": commercial.get("commercial_record_version"),
            "file": "docs/fin-509/scenario-b/commercial-terms.json",
            "sha256": _sha(FIXTURES / "commercial-terms.json"),
            "previous_version": commercial.get("previous_commercial_record_version"),
            "previous_file": commercial.get("previous_commercial_record_file"),
            "previous_sha256": _sha(ARCHIVE / "commercial-terms-v5.16A-1.json"),
            "blueprint_version": blueprint.get("version"),
            "blueprint_sha256": blueprint.get("sha256"),
            "semantic_verification_version": semantic.get("semantic_verification_version"),
            "evidence_manifest_sha256": _sha(FIXTURES / "synthetic-evidence-sources.json"),
            "rules_version": rules.SCENARIO_B_RULES_VERSION,
        },
        "decision_count": len(decisions),
        "decision_ids": ["B19", "B20", "B21", "B22", "B23", "B24", "B25"],
        "decisions": decisions,
        "blueprint_change": {
            "id": blueprint.get("id"),
            "previous_version": blueprint.get("previous_version"),
            "previous_sha256": archived_blueprint.get("sha256"),
            "new_version": blueprint.get("version"),
            "new_sha256": blueprint.get("sha256"),
            "change_history": blueprint.get("change_history"),
            "previous_archive_file": (
                "docs/fin-509/scenario-b/archive/technical-blueprint-v1.2.0.json"
            ),
            "scope_change": False,
            "milestones": 4,
            "stories": 13,
            "story_points": 73,
            "timeline_weeks": 16,
            "cost_unchanged": True,
        },
        "artifacts": {
            "owner_decisions_md": "docs/fin-509/phase5.17a-owner-decisions.md",
            "commercial_terms": "docs/fin-509/scenario-b/commercial-terms.json",
            "technical_blueprint": "docs/fin-509/scenario-b/technical-blueprint.json",
            "revision_7_candidate": "docs/fin-509/phase5.17b-revision-7-candidate.json",
            "clarification_closures": "docs/fin-509/phase5.17a-clarification-closures.json",
        },
        "boundaries": {
            "paid_or_live_llm_calls": 0,
            "network_calls": 0,
            "external_writes": 0,
            "database_writes": 0,
            "scenario_a_files_modified": 0,
            "historical_revision_1_6_audits_modified": 0,
            "commits_created": 0,
            "approval_recorded": False,
            "publication": False,
            "provisioning": False,
            "jira_notion_film_verifier_customer_contact": False,
        },
    }
    OWNER_JSON.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    lines = [
        "# Phase 5.17A owner decisions — Scenario B B19–B25",
        "",
        "**SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL OR SIGNATURE.**",
        "",
        f"- Commercial record: `{payload['commercial_requirements_record']['version']}` "
        f"(sha256 `{payload['commercial_requirements_record']['sha256']}`)",
        f"- Blueprint: `{blueprint['id']}` v{blueprint['version']} "
        f"(sha256 `{payload['blueprint_change']['new_sha256']}`); v1.2.0 preserved at "
        f"`{payload['blueprint_change']['previous_archive_file']}`",
        "- Prior decisions B7–B18 remain valid; historical Revisions 1–6 are unchanged.",
        "",
    ]
    for decision in decisions:
        lines.extend(
            [
                f"## {decision['id']} — {decision['title']}",
                "",
                decision["decision"],
                "",
                "- Linked clarifications: "
                + ", ".join(f"`{item}`" for item in decision["linked_clarifications"] or ["none"]),
                f"- Implementation: {decision['implementation']}",
                "- Verification: " + "; ".join(decision["verification"]),
                "",
            ]
        )
    OWNER_MD.write_text("\n".join(lines), encoding="utf-8")
    return payload


def main() -> int:
    payload = build()
    print(
        json.dumps(
            {
                "record": str(OWNER_JSON.relative_to(ROOT)),
                "decisions": payload["decision_ids"],
                "commercial_record": payload["commercial_requirements_record"]["version"],
                "blueprint_version": payload["blueprint_change"]["new_version"],
                "paid_calls": 0,
                "external_writes": 0,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
