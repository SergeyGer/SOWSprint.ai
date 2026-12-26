#!/usr/bin/env python3
"""Record Phase 5.16A owner decisions B13-B18 and the Blueprint v1.2.0 change.

Offline only: no model, network, Jira/Notion, Film, verifier or database write.  The script
reads the active Scenario B commercial record and fixed Blueprint, verifies the archived
prior versions, and writes the immutable owner-decision artifact.  Clarification closures are
performed separately after the deterministic Revision 6 candidate exists.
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
OWNER_JSON = DOCS / "phase5.16a-owner-decisions.json"
OWNER_MD = DOCS / "phase5.16a-owner-decisions.md"


def _sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build() -> dict[str, Any]:
    commercial = _read(FIXTURES / "commercial-terms.json")
    blueprint = _read(FIXTURES / "technical-blueprint.json")
    semantic = _read(FIXTURES / "semantic-support-matrix.json")
    if commercial.get("commercial_record_version") != "5.16A-1":
        raise SystemExit("active commercial record must be 5.16A-1")
    if blueprint.get("version") != "1.2.0":
        raise SystemExit("active Blueprint must be v1.2.0")
    if rules.validate_commercial_record(commercial, require_current=True):
        raise SystemExit("active commercial record failed structured B13-B18 validation")
    if rules.validate_commercial_text_fields(commercial):
        raise SystemExit("active commercial text fields failed validation")
    archived_commercial = _read(ARCHIVE / "commercial-terms-v5.15A-1.json")
    archived_blueprint = _read(ARCHIVE / "technical-blueprint-v1.1.0.json")
    if archived_commercial.get("commercial_record_version") != "5.15A-1":
        raise SystemExit("archived commercial record is not 5.15A-1")
    if archived_blueprint.get("version") != "1.1.0":
        raise SystemExit("archived Blueprint is not v1.1.0")
    history = blueprint.get("change_history") or []
    for version, expected in (("1.0.0", "a0b754b9478eb8bd19269fa3052325cd04a75be02a65ce9ecc19787331a457dd"), ("1.1.0", archived_blueprint.get("sha256"))):
        if not any(item.get("version") == version and item.get("sha256") == expected for item in history):
            raise SystemExit(
                f"Blueprint v1.2.0 change history does not preserve v{version} and its SHA-256"
            )

    decisions = [
        {
            "id": "B13",
            "title": "Individual Story Acceptance — M4 (SOWB-10, SOWB-11, SOWB-12)",
            "linked_clarification": "clar-3de6027021e7a282",
            "decision": (
                "Before the SOWB-13 acceptance pack, SOWB-10, SOWB-11 and SOWB-12 are individually "
                "accepted through the approved five-Business-Day review, ten-Business-Day "
                "correction, five-Business-Day re-review and two-Business-Day escalation to an "
                "authorised Customer representative. Deemed acceptance is solely for the SOWB-13 "
                "prerequisite and forming the M4 acceptance pack; it is not M4 acceptance, Final "
                "Acceptance, payment authorisation or financial confirmation of story points. "
                "Pro-rata on early termination counts only story points accepted by the Customer "
                "in writing. SOWB-13 is accepted with M4 and needs no preliminary acceptance; "
                "SOWB-1 to SOWB-9 are confirmed by prior milestone acceptance; all decisions, "
                "rejections, deadlines and escalations are recorded with story ID and timestamp."
            ),
            "confirms": "B8",
            "implementation": (
                "Commercial individual_story_acceptance object, Clause 5.1A and 5.1B, Clause 15.4, "
                "Schedule 2, acceptance_process, assumptions, compliance notes, the synthetic "
                "evidence and the policy text are synchronised from commercial record 5.16A-1. "
                "Clause 5.1B and Clause 15.4 distinguish written acceptance from sequencing-only "
                "deemed acceptance."
            ),
            "verification": [
                "B13 structured fields validated (stories, 5/10/5/2 Business Days, limits, recording)",
                "Clause 5 carries the full individual story-acceptance procedure",
                "written-only pro-rata basis recorded in Clause 15.4 and the structured record",
                "deemed acceptance limited to sequencing; not M4/Final Acceptance/P5/P6",
                "SOWB-13 accepted with M4; no separate preliminary acceptance",
                "SOWB-1 to SOWB-9 prerequisite confirmed through prior milestone acceptance",
                "story ID and timestamp recording rule present",
            ],
            "status": "applied_deterministically_in_revision_6",
        },
        {
            "id": "B14",
            "title": "Third-party costs exact wording",
            "linked_clarification": "clar-11d9a3a2664814fe",
            "decision": rules.B14_THIRD_PARTY_COST_STATEMENT,
            "confirms": "B8",
            "implementation": (
                "Commercial third_party_costs and pro_rata.third_party_costs, Clause 4.1, Clause "
                "15.3, Schedule 2, the termination field, the executive summary, evidence and the "
                "PDF use the exact sentence 'Documented non-refundable third-party costs at actual "
                "cost.' No double recovery is recorded and the total remains within USD 480,000."
            ),
            "verification": [
                "exact B14 sentence in Clause 4.1 and Clause 15.3",
                "exact B14 sentence in structured fields and Schedule 2",
                "no 'non-cancellable' wording remains in the active document",
                "no double recovery and USD 480,000 maximum retained",
                "evidence and rendered PDF carry the same sentence",
            ],
            "status": "applied_deterministically_in_revision_6",
        },
        {
            "id": "B15",
            "title": "Blueprint version consistency",
            "linked_clarification": None,
            "decision": (
                "Clause 2.1 must use SOWB-BLUEPRINT-001 v1.2.0; all current references must come "
                "from one Blueprint version source, including free text, appendices, executive "
                "summary, PDF, Word and the Jira/Notion plan. Historical documents are not "
                "overwritten."
            ),
            "implementation": (
                "Blueprint SOWB-BLUEPRINT-001 advanced to v1.2.0 while v1.1.0 and v1.0.0 remain "
                "archived with SHA-256 and change history. Clause 2.1 was corrected from v1.0.0 "
                "to v1.2.0; every explicit Blueprint version in the active document, Schedule 1, "
                "PDF, Word surface and Jira/Notion plan is rendered from the single Blueprint "
                "fixture version."
            ),
            "verification": [
                "Blueprint v1.2.0 change history preserves v1.0.0 and v1.1.0 SHAs",
                "v1.1.0 archive preserved byte-for-byte",
                "Clause 2.1 states the current Blueprint version",
                "all explicit Blueprint version references in clauses, free text, schedules, PDF, "
                "Word and Jira/Notion plan equal the current version",
                "historical documents are not overwritten",
            ],
            "status": "applied_deterministically_in_revision_6",
        },
        {
            "id": "B16",
            "title": "Delivery weeks versus calendar schedule",
            "linked_clarification": None,
            "decision": (
                "M1 delivery weeks 1-3 (3 weeks), M2 4-7 (4), M3 8-12 (5), M4 13-16 (4), total 16 "
                "sequential work weeks. M1 starts at kick-off. Each next dependent milestone "
                "starts after completion of work and acceptance of the previous milestone, "
                "including permitted deemed acceptance. Acceptance, correction and re-review "
                "periods extend calendar duration only beyond the corresponding work period, are "
                "automatically included in the calendar calculation and are not double-counted. "
                "Other schedule changes require Clause 7."
            ),
            "implementation": (
                "Commercial delivery_schedule, Clause 3.1, schedule_basis, assumptions, Blueprint "
                "Definition of Done and Schedule 1 record the approved ranges and rules. "
                "compute_delivery_calendar_schedule deterministically calculates timely, early, "
                "no-response, rejection and resubmission outcomes."
            ),
            "verification": [
                "Clause 3.1, schedule_basis and assumptions carry the approved sequential-work-week rules",
                "Blueprint durations 3/4/5/4 and total 16 remain unchanged",
                "calendar computation includes four ten-Business-Day reviews automatically",
                "tests cover timely acceptance, early acceptance, no response, rejection and resubmission",
                "work days are not double-counted and total 16 x 5 Business Days",
            ],
            "status": "applied_deterministically_in_revision_6",
        },
        {
            "id": "B17",
            "title": "Final deemed acceptance timing",
            "linked_clarification": None,
            "decision": rules.B17_FINAL_ACCEPTANCE_REVIEW_STATEMENT,
            "implementation": (
                "Commercial final_acceptance_review, Clause 5.5, Clause 5.5A, acceptance_process, "
                "assumptions, compliance notes, Schedule 2 and evidence record the later-of review "
                "start. A pack delivered before M4 acceptance remains valid if current and complete. "
                "Final deemed acceptance occurs after the ten-Business-Day review if there is no "
                "written acceptance or reasoned rejection. Existing correction/re-review rules are "
                "kept. Final Acceptance remains the sole trigger for Hypercare, Warranty and P6."
            ),
            "verification": [
                "exact B17 sentence in Clause 5.5, structured record and Schedule 2",
                "Final Acceptance requires M4 acceptance including deemed acceptance and the complete pack",
                "early pack remains valid if current and complete",
                "final deemed acceptance occurs on expiry of the ten-Business-Day review",
                "Final Acceptance is the sole trigger for Hypercare, Warranty and P6",
            ],
            "status": "applied_deterministically_in_revision_6",
        },
        {
            "id": "B18",
            "title": "SOWB-10 retention simulation",
            "linked_clarification": None,
            "decision": (
                "An isolated time simulation in an isolated test context may verify "
                "retention-period expiry, mandatory deletion, temporary archiving and "
                "deletion-event logging before M4 acceptance. It must not change actual retention "
                "periods, delete working data or create Final Acceptance. The 90/30 calendar-day "
                "retention and mandatory final deletion remain."
            ),
            "implementation": (
                "Commercial retention.simulation, Clause 10.3A, the SOWB-10 acceptance criterion "
                "and the evidence record the isolated time simulation with every prohibition. The "
                "SOWB-13 prerequisite now depends on SOWB-10 acceptance without a future "
                "Final Acceptance cycle. The B12 Hypercare/Warranty simulation remains unchanged."
            ),
            "verification": [
                "Clause 10 and SOWB-10 carry the isolated time simulation",
                "simulation verifies expiry, deletion, temporary archiving and audit logging",
                "simulation must not change actual retention, delete working data or create Final Acceptance",
                "90/30 calendar-day retention and mandatory final deletion unchanged",
                "dependency check reports no cycle and no future-event prerequisite",
            ],
            "status": "applied_deterministically_in_revision_6",
        },
    ]
    payload = {
        "record": "phase5.16a-owner-decisions.json",
        "record_version": "5.16A-1",
        "phase": "5.16A",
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
                "B13-B18 are recorded as synthetic owner decisions. They are not real signatures, "
                "approvals or legal opinions; human approval remains NOT_REQUESTED."
            ),
        },
        "prior_history": {
            "commercial_record_version": "5.15A-1",
            "commercial_archive_file": "docs/fin-509/scenario-b/archive/commercial-terms-v5.15A-1.json",
            "commercial_archive_sha256": _sha(ARCHIVE / "commercial-terms-v5.15A-1.json"),
            "blueprint_version": "1.1.0",
            "blueprint_archive_file": "docs/fin-509/scenario-b/archive/technical-blueprint-v1.1.0.json",
            "blueprint_archive_sha256": _sha(ARCHIVE / "technical-blueprint-v1.1.0.json"),
            "semantic_matrix_archive_file": (
                "docs/fin-509/scenario-b/archive/semantic-support-matrix-v5.15A-1.json"
            ),
            "semantic_matrix_archive_sha256": _sha(
                ARCHIVE / "semantic-support-matrix-v5.15A-1.json"
            ),
            "evidence_archive_file": (
                "docs/fin-509/scenario-b/archive/synthetic-evidence-sources-v5.15A-1.json"
            ),
            "evidence_archive_sha256": _sha(
                ARCHIVE / "synthetic-evidence-sources-v5.15A-1.json"
            ),
            "snapshot_directory": "docs/fin-509/scenario-b/archive/phase5.15A-1",
            "previous_decisions": ["B7", "B8", "B9", "B10", "B11", "B12"],
            "previous_audits": [
                "audit-18f09d8a59c1638e (Revision 1)",
                "audit-d08d8040e4a26621 (Revision 2)",
                "audit-5180ab6de428e31b (Revision 3)",
                "audit-462a27e9677a3d32 (Revision 4, rejected)",
                "audit-11faa7aab9b44f38 (Revision 5, rejected)",
            ],
            "all_previous_decisions_remain_valid": True,
            "historical_revisions_1_to_5_preserved": True,
        },
        "commercial_requirements_record": {
            "version": commercial.get("commercial_record_version"),
            "file": "docs/fin-509/scenario-b/commercial-terms.json",
            "sha256": _sha(FIXTURES / "commercial-terms.json"),
            "previous_version": commercial.get("previous_commercial_record_version"),
            "previous_file": commercial.get("previous_commercial_record_file"),
            "previous_sha256": _sha(ARCHIVE / "commercial-terms-v5.15A-1.json"),
            "blueprint_version": blueprint.get("version"),
            "blueprint_sha256": blueprint.get("sha256"),
            "semantic_verification_version": semantic.get("semantic_verification_version"),
            "evidence_manifest_sha256": _sha(FIXTURES / "synthetic-evidence-sources.json"),
            "rules_version": rules.SCENARIO_B_RULES_VERSION,
        },
        "decision_count": len(decisions),
        "decision_ids": ["B13", "B14", "B15", "B16", "B17", "B18"],
        "decisions": decisions,
        "blueprint_change": {
            "id": blueprint.get("id"),
            "previous_version": blueprint.get("previous_version"),
            "previous_sha256": archived_blueprint.get("sha256"),
            "new_version": blueprint.get("version"),
            "new_sha256": blueprint.get("sha256"),
            "change_history": blueprint.get("change_history"),
            "previous_archive_file": (
                "docs/fin-509/scenario-b/archive/technical-blueprint-v1.1.0.json"
            ),
            "scope_change": False,
            "milestones": 4,
            "stories": 13,
            "story_points": 73,
            "timeline_weeks": 16,
            "cost_unchanged": True,
        },
        "artifacts": {
            "owner_decisions_md": "docs/fin-509/phase5.16a-owner-decisions.md",
            "commercial_terms": "docs/fin-509/scenario-b/commercial-terms.json",
            "technical_blueprint": "docs/fin-509/scenario-b/technical-blueprint.json",
            "revision_6_candidate": "docs/fin-509/phase5.16b-revision-6-candidate.json",
            "clarification_closures": "docs/fin-509/phase5.16a-clarification-closures.json",
        },
        "boundaries": {
            "paid_or_live_llm_calls": 0,
            "network_calls": 0,
            "external_writes": 0,
            "database_writes": 0,
            "scenario_a_files_modified": 0,
            "historical_revision_1_5_audits_modified": 0,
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
        "# Phase 5.16A owner decisions — Scenario B B13–B18",
        "",
        "**SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL OR SIGNATURE.**",
        "",
        f"- Commercial record: `{payload['commercial_requirements_record']['version']}` "
        f"(sha256 `{payload['commercial_requirements_record']['sha256']}`)",
        f"- Blueprint: `{blueprint['id']}` v{blueprint['version']} "
        f"(sha256 `{payload['blueprint_change']['new_sha256']}`); v1.1.0 preserved at "
        f"`{payload['blueprint_change']['previous_archive_file']}`",
        "- Prior decisions B7–B12 remain valid; historical Revisions 1–5 are unchanged.",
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
