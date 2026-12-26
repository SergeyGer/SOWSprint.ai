#!/usr/bin/env python3
"""Record Phase 5.15A owner decisions B10-B12 and the Blueprint v1.1.0 change.

Offline only: no model, network, Jira/Notion, Film, verifier or database write.  The script
reads the active Scenario B commercial record and fixed Blueprint, verifies the archived
prior versions, and writes the immutable owner-decision artifact.  Clarification closures are
performed separately after the deterministic Revision 5 candidate exists.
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
OWNER_JSON = DOCS / "phase5.15a-owner-decisions.json"
OWNER_MD = DOCS / "phase5.15a-owner-decisions.md"


def _sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build() -> dict[str, Any]:
    commercial = _read(FIXTURES / "commercial-terms.json")
    blueprint = _read(FIXTURES / "technical-blueprint.json")
    semantic = _read(FIXTURES / "semantic-support-matrix.json")
    if commercial.get("commercial_record_version") != "5.15A-1":
        raise SystemExit("active commercial record must be 5.15A-1")
    if blueprint.get("version") != "1.1.0":
        raise SystemExit("active Blueprint must be v1.1.0")
    if rules.validate_commercial_record(commercial, require_current=True):
        raise SystemExit("active commercial record failed structured B10-B12 validation")
    if rules.validate_commercial_text_fields(commercial):
        raise SystemExit("active commercial text fields failed validation")
    archived_commercial = _read(ARCHIVE / "commercial-terms-v5.14B-1.json")
    archived_blueprint = _read(ARCHIVE / "technical-blueprint-v1.0.0.json")
    if archived_commercial.get("commercial_record_version") != "5.14B-1":
        raise SystemExit("archived commercial record is not 5.14B-1")
    if archived_blueprint.get("version") != "1.0.0":
        raise SystemExit("archived Blueprint is not v1.0.0")
    # The v1.1.0 fixture records the previous version and its immutable SHA-256 in change_history.
    history = blueprint.get("change_history") or []
    if not any(
        item.get("version") == "1.0.0"
        and item.get("sha256") == archived_blueprint.get("sha256")
        for item in history
    ):
        raise SystemExit("Blueprint v1.1.0 change history does not preserve v1.0.0 and its SHA-256")

    decisions = [
        {
            "id": "B10",
            "title": "P1 earning trigger and permitted payment triggers",
            "linked_clarification": "clar-27044a5c96ee520f",
            "decision": rules.B10_P1_TRIGGER_STATEMENT,
            "confirms": "B8",
            "implementation": (
                "Commercial payments[0].trigger, termination_reconciliation.p1.earning_statement, "
                "Clause 4.2(a), Clause 4.4, Clause 15, payment_schedule.P1, schedule_basis, "
                "assumptions_and_dependencies, Schedule 2, the synthetic sources and the PDF are "
                "synchronised from commercial record 5.15A-1. Clause 4.4 now separates the "
                "standalone P1 trigger, the P2-P5 milestone triggers and the Final-Acceptance P6 "
                "trigger."
            ),
            "verification": [
                "exact B10 text in Clause 4.2(a) and payment_schedule.P1",
                "no separate offline-demonstration condition anywhere in the P1 trigger",
                "Clause 4.4 clarifies P1 and P6; only P2-P5 reference M1-M4",
                "the project calendar start is the kick-off; P1 earning requires both conditions",
                "Schedule 2, evidence wording and the rendered PDF carry the same position",
            ],
            "status": "applied_deterministically_in_revision_5",
        },
        {
            "id": "B11",
            "title": "Supplier final-reconciliation deadline and dependent refund deadline",
            "linked_clarification": "clar-973239f3b694b20c",
            "decision": rules.B11_FINAL_RECONCILIATION_STATEMENT,
            "retains": "B8",
            "implementation": (
                "Commercial termination_reconciliation.reconciliation adds the ten (10) "
                "Business-Day Supplier deadline and the thirty (30) calendar-day earlier-of refund "
                "trigger. Clause 15.5, Schedule 2, the synthetic sources and the PDF use the exact "
                "B11 text; a late reconciliation does not extend the refund deadline. The B8 "
                "Credit Note, pro-rata, P1, P6, no-double-counting and USD 480,000 maximum are "
                "unchanged."
            ),
            "verification": [
                "exact B11 text in Clause 15.5",
                "overpayment refund runs from the earlier of delivery or expiry of the ten-Business-Day period",
                "late reconciliation does not extend the refund deadline",
                "Schedule 2 carries the same deadline and basis",
                "Credit Note, positive/zero/negative balances, no carry-forward and USD 480,000 cap retained",
            ],
            "status": "applied_deterministically_in_revision_5",
        },
        {
            "id": "B12",
            "title": "SOWB-13 hypercare-visibility demonstration and M4 objective",
            "linked_clarification": None,
            "decision": rules.B12_ACCEPTANCE_DEMONSTRATION_STATEMENT,
            "implementation": (
                "The fixed Blueprint v1.1.0 changes the M4 objective and the SOWB-13 criterion. "
                "Clause 5.1, Clause 6.1, Clause 8.2, Clause 7, the structured acceptance process, "
                "Schedule 1, Schedule 2, the synthetic sources and the PDF record the isolated "
                "controlled synthetic simulation. The simulation does not start actual Hypercare "
                "or Warranty, create Final Acceptance, trigger P5 or P6, alter production records "
                "or call external integrations. Final Acceptance remains the sole start point."
            ),
            "verification": [
                "Blueprint v1.0.0 archived byte-for-byte; v1.1.0 carries SHA-256 and change history",
                "M4 objective no longer requires completion of Hypercare",
                "SOWB-13 criterion uses a controlled synthetic simulation in an isolated test context",
                "Clause 5/6/8 and Schedule 1/2 state the prohibited effects and sole start point",
                "scope, four milestones, 13 stories, 73 story points, 16-week timeline and cost unchanged",
            ],
            "status": "applied_deterministically_in_revision_5",
        },
    ]
    payload = {
        "record": "phase5.15a-owner-decisions.json",
        "record_version": "5.15A-1",
        "phase": "5.15A",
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
                "B10-B12 are recorded as synthetic owner decisions. They are not real signatures, "
                "approvals or legal opinions; human approval remains NOT_REQUESTED."
            ),
        },
        "prior_history": {
            "commercial_record_version": "5.14B-1",
            "commercial_archive_file": "docs/fin-509/scenario-b/archive/commercial-terms-v5.14B-1.json",
            "commercial_archive_sha256": _sha(ARCHIVE / "commercial-terms-v5.14B-1.json"),
            "blueprint_version": "1.0.0",
            "blueprint_archive_file": "docs/fin-509/scenario-b/archive/technical-blueprint-v1.0.0.json",
            "blueprint_archive_sha256": _sha(ARCHIVE / "technical-blueprint-v1.0.0.json"),
            "semantic_matrix_archive_file": (
                "docs/fin-509/scenario-b/archive/semantic-support-matrix-v5.13B-1.json"
            ),
            "semantic_matrix_archive_sha256": _sha(
                ARCHIVE / "semantic-support-matrix-v5.13B-1.json"
            ),
            "evidence_archive_file": (
                "docs/fin-509/scenario-b/archive/synthetic-evidence-sources-v5.14B-1.json"
            ),
            "evidence_archive_sha256": _sha(
                ARCHIVE / "synthetic-evidence-sources-v5.14B-1.json"
            ),
            "snapshot_directory": "docs/fin-509/scenario-b/archive/phase5.14B-1",
            "previous_decisions": ["B7", "B8", "B9"],
            "previous_audits": [
                "audit-18f09d8a59c1638e (Revision 1)",
                "audit-d08d8040e4a26621 (Revision 2)",
                "audit-5180ab6de428e31b (Revision 3)",
                "audit-462a27e9677a3d32 (Revision 4, rejected)",
            ],
            "all_previous_decisions_remain_valid": True,
            "historical_revisions_1_to_4_preserved": True,
        },
        "commercial_requirements_record": {
            "version": commercial.get("commercial_record_version"),
            "file": "docs/fin-509/scenario-b/commercial-terms.json",
            "sha256": _sha(FIXTURES / "commercial-terms.json"),
            "previous_version": commercial.get("previous_commercial_record_version"),
            "previous_file": commercial.get("previous_commercial_record_file"),
            "previous_sha256": _sha(ARCHIVE / "commercial-terms-v5.14B-1.json"),
            "blueprint_version": blueprint.get("version"),
            "blueprint_sha256": blueprint.get("sha256"),
            "semantic_verification_version": semantic.get("semantic_verification_version"),
            "evidence_manifest_sha256": _sha(FIXTURES / "synthetic-evidence-sources.json"),
            "rules_version": rules.SCENARIO_B_RULES_VERSION,
        },
        "decision_count": len(decisions),
        "decision_ids": ["B10", "B11", "B12"],
        "decisions": decisions,
        "blueprint_change": {
            "id": blueprint.get("id"),
            "previous_version": blueprint.get("previous_version"),
            "previous_sha256": archived_blueprint.get("sha256"),
            "new_version": blueprint.get("version"),
            "new_sha256": blueprint.get("sha256"),
            "change_history": blueprint.get("change_history"),
            "previous_archive_file": (
                "docs/fin-509/scenario-b/archive/technical-blueprint-v1.0.0.json"
            ),
            "scope_change": False,
            "milestones": 4,
            "stories": 13,
            "story_points": 73,
            "timeline_weeks": 16,
            "cost_unchanged": True,
        },
        "artifacts": {
            "owner_decisions_md": "docs/fin-509/phase5.15a-owner-decisions.md",
            "commercial_terms": "docs/fin-509/scenario-b/commercial-terms.json",
            "technical_blueprint": "docs/fin-509/scenario-b/technical-blueprint.json",
            "revision_5_candidate": "docs/fin-509/phase5.15b-revision-5-candidate.json",
            "clarification_closures": "docs/fin-509/phase5.15a-clarification-closures.json",
        },
        "boundaries": {
            "paid_or_live_llm_calls": 0,
            "network_calls": 0,
            "external_writes": 0,
            "database_writes": 0,
            "scenario_a_files_modified": 0,
            "historical_revision_1_4_audits_modified": 0,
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
        "# Phase 5.15A owner decisions — Scenario B B10–B12",
        "",
        "**SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL OR SIGNATURE.**",
        "",
        f"- Commercial record: `{payload['commercial_requirements_record']['version']}` "
        f"(sha256 `{payload['commercial_requirements_record']['sha256']}`)",
        f"- Blueprint: `{blueprint['id']}` v{blueprint['version']} "
        f"(sha256 `{payload['blueprint_change']['new_sha256']}`); v1.0.0 preserved at "
        f"`{payload['blueprint_change']['previous_archive_file']}`",
        "- Prior decisions B7–B9 remain valid; historical Revisions 1–4 are unchanged.",
        "",
    ]
    for decision in decisions:
        lines.extend(
            [
                f"## {decision['id']} — {decision['title']}",
                "",
                decision["decision"],
                "",
                f"- Linked clarification: `{decision['linked_clarification'] or 'none'}`",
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
