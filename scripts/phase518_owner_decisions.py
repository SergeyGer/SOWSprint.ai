#!/usr/bin/env python3
"""Record Phase 5.18 owner decisions CF-01 and CF-02 and the Blueprint v1.4.0 change.

Offline only: no model, network, Jira/Notion, Film, verifier or database write.  The script
reads the active Scenario B commercial record and fixed Blueprint, verifies the archived
prior versions, and writes the owner-decision artifacts.  Revision 8 is built separately.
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

from sowsprint.review import scenario_b_rules as rules  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"
ARCHIVE = FIXTURES / "archive"
OWNER_JSON = DOCS / "phase5.18-owner-decisions.json"
OWNER_MD = DOCS / "phase5.18-owner-decisions.md"


def _sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build() -> dict[str, Any]:
    commercial = _read(FIXTURES / "commercial-terms.json")
    blueprint = _read(FIXTURES / "technical-blueprint.json")
    if commercial.get("commercial_record_version") != "5.18A-1":
        raise SystemExit("active commercial record must be 5.18A-1")
    if blueprint.get("version") != "1.4.0":
        raise SystemExit("active Blueprint must be v1.4.0")
    if rules.validate_commercial_record(commercial, require_current=True):
        raise SystemExit("active commercial record failed structured CF-01/CF-02 validation")
    if rules.validate_commercial_text_fields(commercial):
        raise SystemExit("active commercial text fields failed validation")
    archived_commercial = _read(ARCHIVE / "commercial-terms-v5.17A-1.json")
    archived_blueprint = _read(ARCHIVE / "technical-blueprint-v1.3.0.json")
    if archived_commercial.get("commercial_record_version") != "5.17A-1":
        raise SystemExit("archived commercial record is not 5.17A-1")
    if archived_blueprint.get("version") != "1.3.0":
        raise SystemExit("archived Blueprint is not v1.3.0")
    if archived_blueprint.get("sha256") != (
        "eb1d8f063d2ec1d92d6a524b2c2a89bb29cb003ba28a165c24f7d3e064089a47"
    ):
        raise SystemExit("archived Blueprint v1.3.0 SHA-256 changed")
    history = blueprint.get("change_history") or []
    for version, expected in (
        ("1.0.0", "a0b754b9478eb8bd19269fa3052325cd04a75be02a65ce9ecc19787331a457dd"),
        ("1.1.0", "5c768162fb89df3e841c443ca5d56af24880bfbd40135e54c0fd674be29c6eaf"),
        ("1.2.0", "d24d1e6805feca68c1c41f3c6b9fde44bc8f332f1b42e5a33c5ad118a21b4553"),
        ("1.3.0", archived_blueprint.get("sha256")),
    ):
        if not any(
            item.get("version") == version and item.get("sha256") == expected
            for item in history
        ):
            raise SystemExit(
                f"Blueprint v1.4.0 change history does not preserve v{version} and its SHA-256"
            )

    decisions = [
        {
            "id": "CF-01",
            "title": "Repeated-rejection consistency — B23 four grounds on every surface",
            "finding_id": "REV7-FINDING-1",
            "classification": "repeated_rejection_contradiction",
            "severity": "medium",
            "source_audits": ["primary", "diagnostic"],
            "decision": (
                "Remove every residual limitation that restricts repeated rejection to "
                "previously stated non-conformities. All document representations of repeated "
                "rejection or remediation must match B23's four grounds: (1) a previously "
                "registered defect was not fully fixed; (2) the fix introduced a new material "
                "defect or regression; (3) a material defect objectively could not have been "
                "detected in the prior review; or (4) the fix violated a related acceptance "
                "criterion or mandatory requirement. Each repeated rejection must describe the "
                "violation and cite the applicable criterion; re-review must not introduce new "
                "requirements outside the agreed scope; no narrower limitation applies."
            ),
            "implementation": (
                "acceptance_process is rebuilt from the 5.18A-1 commercial record and no longer "
                "contains the residual 'previously stated non-conformities' sentence. Clause 5, "
                "Schedule 2, executive summary, assumptions, compliance notes, evidence, PDF and "
                "Word carry the complete B23 four-ground rule. SOWB-10 to SOWB-13 remain governed "
                "by the Clause 5.1A/5.5A B23 cross-reference. The Jira/Notion plan and structured "
                "fields contain no narrower repeated-rejection limitation."
            ),
            "verification": [
                "acceptance_process, Clause 5, Schedule 2 acceptance_process and final_acceptance_definition carry all four B23 grounds plus the description and applicable-criterion rule",
                "executive summary, assumptions, compliance notes, evidence, PDF and Word carry all four grounds",
                "Schedule 2 and the commercial repeated_rejection object equal the exact four B23 grounds",
                "no 'previously stated' or 'stated non-conformities' residual remains in any representation",
                "the B23 grounds expressly apply to individual story acceptance and Final Acceptance",
                "all and only the expected Revision 8 clauses/fields changed",
            ],
            "status": "applied_deterministically_in_revision_8",
        },
        {
            "id": "CF-02",
            "title": "SOWB-9 zero external calls, including read-only calls",
            "finding_id": "REV7-FINDING-2",
            "classification": "sowb9_external_calls",
            "severity": "medium",
            "source_audits": ["diagnostic"],
            "decision": rules.CF02_EXTERNAL_CALL_POLICY_STATEMENT
            + " SOWB-9, the Clause 2 scope, acceptance process, Schedule 1/2, evidence, business "
            "brief, executive summary, Jira/Notion plan and structured fields must prohibit any "
            "external call, including any read-only external call, and any external write; no "
            "wording may permit read-only or external access. The requirement uses local "
            "synthetic data and simulation of integrations only.",
            "implementation": (
                "Blueprint v1.4.0 updates the SOWB-9 acceptance criteria and Definition of Done; "
                "Clause 2, Clause 5, Schedule 1, Schedule 2, acceptance_process, final_acceptance_definition, "
                "executive summary, assumptions, compliance notes, evidence, business brief, "
                "Jira/Notion test plan, controlled-live config and structured external_calls_policy "
                "carry the exact CF-02 statement. The old write-only wording was removed."
            ),
            "verification": [
                "the exact CF-02 statement appears in every required document surface, Blueprint SOWB-9, Schedule 1/2, evidence, brief, plan, config, PDF and Word",
                "the structured external_calls_policy and Schedule 2 policy set zero external calls and zero external writes, include read-only calls and forbid external access",
                "no surface says 'no external writes' alone, 'without external writes', 'no live writes' or permits read-only/explore access",
                "SOWB-9 uses local synthetic data and simulation of integrations only",
                "B19-B25, price, milestones, stories, story points, weeks and other protected rules are unchanged",
            ],
            "status": "applied_deterministically_in_revision_8",
        },
    ]

    payload = {
        "phase": "5.18",
        "record_version": "5.18A-1",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "synthetic": True,
        "is_real_approval": False,
        "is_real_legal_opinion": False,
        "authorisation_scope": (
            "Owner authorised offline preparation only. No paid LLM call, audit, audit-trail "
            "entry, approval, publication, provisioning, Jira/Notion/Film/verifier call, "
            "customer contact or commit was made."
        ),
        "decision_ids": ["CF-01", "CF-02"],
        "prior_history": {
            "previous_record_version": "5.17A-1",
            "previous_record_file": "archive/commercial-terms-v5.17A-1.json",
            "previous_record_sha256": _sha(ARCHIVE / "commercial-terms-v5.17A-1.json"),
            "previous_blueprint_version": "1.3.0",
            "previous_blueprint_file": "archive/technical-blueprint-v1.3.0.json",
            "previous_blueprint_sha256": archived_blueprint.get("sha256"),
            "prior_decisions": [
                "B7", "B8", "B9", "B10", "B11", "B12", "B13", "B14", "B15", "B16", "B17",
                "B18", "B19", "B20", "B21", "B22", "B23", "B24", "B25",
            ],
            "all_previous_decisions_remain_valid": True,
            "historical_revisions_1_to_7_preserved": True,
            "historical_audit_entries_0001_to_0020_preserved": True,
        },
        "decisions": decisions,
        "commercial_record": {
            "version": commercial.get("commercial_record_version"),
            "sha256": _sha(FIXTURES / "commercial-terms.json"),
            "previous_version": commercial.get("previous_commercial_record_version"),
            "previous_file": commercial.get("previous_commercial_record_file"),
            "revision_traceability": commercial.get("revision_traceability"),
            "external_calls_policy": commercial.get("external_calls_policy"),
            "repeated_rejection": commercial.get("repeated_rejection"),
        },
        "blueprint": {
            "version": blueprint.get("version"),
            "sha256": blueprint.get("sha256"),
            "previous_version": blueprint.get("previous_version"),
            "previous_sha256": archived_blueprint.get("sha256"),
            "change_summary": (
                "v1.4.0 records CF-01 verified by the B23 four-ground rule in the Definition of "
                "Done and CF-02 zero external calls including read-only in SOWB-9 and the "
                "Definition of Done. Scope, four milestones, 13 stories, 73 story points, the "
                "16-week effort and cost are unchanged."
            ),
        },
        "historical_boundaries": {
            "scenario_a_untouched": True,
            "data_runs_db_untouched": True,
            "data_clarifications_db_untouched": True,
            "scenario_b_live_revisions_1_to_7_untouched": True,
            "scenario_b_audit_entries_0001_to_0020_untouched": True,
            "workspace_stores_untouched": True,
            "budget_unchanged": True,
            "paid_calls": 0,
            "external_writes": 0,
        },
    }
    OWNER_JSON.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    md = [
        "# Phase 5.18 owner decisions — CF-01 and CF-02",
        "",
        "> SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.",
        "",
        f"- Commercial record: **{commercial.get('commercial_record_version')}** "
        f"(previous {commercial.get('previous_commercial_record_version')})",
        f"- Blueprint: **SOWB-BLUEPRINT-001 v{blueprint.get('version')}** "
        f"(previous v{blueprint.get('previous_version')})",
        "- Authorisation: offline preparation only; no paid call, audit, approval or publication.",
        "",
        "These owner decisions respond to the two consolidated Revision 7 findings. The three "
        "Revision 7 audits remain historical records; Revision 8 is a candidate awaiting a "
        "separately authorised paid audit.",
        "",
        "| Decision | Finding | Owner decision |",
        "|---|---|---|",
        "| **CF-01** | REV7-FINDING-1 (medium, ambiguity) | Remove every residual limitation to "
        "previously stated non-conformities; every representation of repeated rejection or "
        "remediation must carry B23's four grounds with the violation described and the "
        "applicable criterion cited. No new requirements outside scope. |",
        "| **CF-02** | REV7-FINDING-2 (medium, scope_drift) | SOWB-9 must prohibit any external "
        "call, including any read-only external call, and any external write; use only local "
        "synthetic data and simulation of integrations; zero external calls and zero external "
        "writes. Related Clause/Schedule/evidence/brief/plan/structured surfaces must match. |",
        "",
        "## CF-02 exact statement",
        "",
        f"> {rules.CF02_EXTERNAL_CALL_POLICY_STATEMENT}",
        "",
        "## Blueprint and commercial history",
        "",
        f"- Blueprint v1.3.0 SHA-256 `{archived_blueprint.get('sha256')}` is preserved in "
        "`archive/technical-blueprint-v1.3.0.json` and in `change_history`.",
        "- Commercial record 5.17A-1 is preserved at "
        "`archive/commercial-terms-v5.17A-1.json`.",
        "- The complete pre-5.18 active fixture set is preserved under "
        "`archive/phase5.17A-1/` with `SHA256SUMS.txt`.",
        "- B7–B25 remain valid; four milestones, 13 stories, 73 story points, 16 delivery weeks, "
        "the USD 480,000 price and the B19–B25 rules are unchanged.",
        "",
        "## Boundaries",
        "",
        "- No paid LLM call, audit, audit-trail entry, approval, publication, provisioning, "
        "Jira/Notion/Film/verifier call, customer contact or commit.",
        "- Scenario A, `data/runs.db`, `data/clarifications.db`, the Scenario B live revisions "
        "1–7, audit entries 0001–0020 and Workspace stores were not modified.",
        "- The overall approved budget remains USD 15.099945 spent / USD 8.900055 remaining; "
        "no Phase 5.18 paid phase was recorded.",
        "",
    ]
    OWNER_MD.write_text("\n".join(md), encoding="utf-8")
    return payload


def main() -> int:
    payload = build()
    print(
        json.dumps(
            {
                "owner_decisions": str(OWNER_JSON.relative_to(ROOT)),
                "commercial_record": payload["commercial_record"]["version"],
                "blueprint_version": payload["blueprint"]["version"],
                "blueprint_sha256": payload["blueprint"]["sha256"],
                "decision_ids": payload["decision_ids"],
                "paid_calls": 0,
                "external_writes": 0,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
