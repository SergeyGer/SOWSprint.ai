#!/usr/bin/env python3
"""Prepare v1.8.0 config, pending authorization, refusal record, budget, request and preflight.

Offline only.  The active v1.6.0 config, the inactive v1.7.0 corrected-Revision-8 config,
the saved Revision 4-8 rows and audits, the budget ledger and the historical artifacts are
read-only.  No paid call, audit, live row, approval, publication, external write or commit
is made.
"""

from __future__ import annotations

import copy
import hashlib
import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import phase519_common as common  # noqa: E402
import phase520a_build as build  # noqa: E402

from sowsprint.review import scenario_b_revision9 as r9  # noqa: E402
from sowsprint.review import scenario_b_revision9_preflight as preflight_mod  # noqa: E402
from sowsprint.review.scenario_b_fixtures import canonical_digest  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"
ARCHIVE = FIXTURES / "archive"
CANDIDATE_JSON = DOCS / "phase5.20a-revision-9-candidate.json"
EVIDENCE = DOCS / "phase5.20a-evidence.txt"
MATRIX = FIXTURES / "semantic-support-matrix-v5.20A-1.json"
COMMERCIAL = FIXTURES / "commercial-terms-v5.20A-1.json"
CHECKS = DOCS / "phase5.20a-checks.json"
HISTORICAL_REPRO = DOCS / "phase5.20a-historical-repro.json"
HISTORICAL_INVARIANTS = DOCS / "phase5.20a-historical-invariants.json"
CLARIFICATION_PROVENANCE = DOCS / "phase5.20a-clarification-provenance.json"
OWNER_DECISIONS = DOCS / "phase5.20a-owner-decisions.json"
CONFIG_V180 = FIXTURES / "controlled-live-config-v1.8.0-pending.json"
AUTH_PENDING = DOCS / "phase5.20a-authorization-pending.json"
REFUSAL_V17 = DOCS / "phase5.20a-v1.7-refusal.json"
BUDGET = DOCS / "phase5.20a-budget.json"
PREFLIGHT = DOCS / "phase5.20a-preflight.json"
REQUEST = DOCS / "phase5.20a-critic-request.json"
LIVE_REFUSAL = DOCS / "phase5.20a-live-refusal.json"
ACTIVE_CONFIG = FIXTURES / "controlled-live-config.json"
V170_CONFIG = FIXTURES / "controlled-live-config-v1.7.0-pending.json"
LEDGER = DOCS / "phase5.12b-budget.json"
ACTIVE_COMMERCIAL = FIXTURES / "commercial-terms.json"
ACTIVE_MATRIX = FIXTURES / "semantic-support-matrix.json"
V160_ARCHIVE = ARCHIVE / "controlled-live-config-v1.6.0.json"

FIXED = r9.FIXED_GENERATED_AT
SESSION_IDS = {
    1: "phase520b-live-1",
    2: "phase520b-live-2",
    3: "phase520b-live-3",
}
V170_AUTH_ID = "SCENARIO-B-PHASE519-CORRECTION-REV8-THREE-CRITIC-AUDITS"


def sha_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_json(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: pathlib.Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def binding(path: pathlib.Path) -> dict[str, Any]:
    return {"path": str(path.relative_to(ROOT)), "sha256": sha_file(path)}


def canonical(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


def owner_decisions_payload(
    *,
    candidate: dict[str, Any],
    provenance: dict[str, Any],
    request_estimate: dict[str, Any],
) -> dict[str, Any]:
    return {
        "phase": r9.PHASE,
        "planned_live_phase": preflight_mod.PLANNED_PHASE,
        "generated_at_utc": FIXED,
        "record_version": r9.OWNER_DECISION_RECORD_VERSION,
        "synthetic": True,
        "is_real_approval": False,
        "is_real_legal_opinion": False,
        "source": (
            "Independent owner review of PR #450 (SOWSprint_PR450_Review_RU.md), "
            "29 December 2026; synthetic scenario fixture only"
        ),
        "owner_decisions": [
            {
                "id": "OD-1",
                "status": "IMPLEMENTED_AS_OFFLINE_PREPARATION",
                "summary": (
                    "Historical Revision 8 (58982c82...), audits 0021-0026 and the corrected "
                    "Revision 8 candidate (c64efa0b...) are preserved. Revision 9 is prepared "
                    "offline with saved Revision 8 as parent (snapshot digest 44cf6f11..., "
                    "primary audit 0022), user-facing revision_number 9 / revision_index 8 / "
                    "Revision 9; B28 is recorded as the separate source of the transferred "
                    "B10-B12 Revision 5 history correction. CF-01/CF-02 remain first applied "
                    "in Revision 8. No live row is inserted; Workspace stays Revision 7."
                ),
                "paid_reaudit_of_corrected_revision_8_authorised": False,
                "corrected_intermediate_document_sha256": r9.CORRECTED_INTERMEDIATE_SHA256,
                "revision_9_document_sha256": candidate["document_sha256"],
                "saved_parent_document_sha256": r9.PARENT_DOCUMENT_SHA256,
                "saved_parent_snapshot_digest": r9.PARENT_SNAPSHOT_DIGEST,
                "parent_primary_audit_entry_id": r9.PARENT_PRIMARY_ENTRY_ID,
                "b28_transfer": candidate["revision_9"]["b28_transfer"],
            },
            {
                "id": "OD-2",
                "status": "APPLIED_IN_REVISION_9",
                "approved_answer_text": r9.OD2_ANSWER,
                "clarification_request_ids": [
                    "clar-44a952d9f2e239bf",
                    "clar-794216999d1297a9",
                ],
                "consolidated_finding_id": "REV8-FINDING-01",
                "applied_surfaces": [
                    "Clause 4.1",
                    "Clause 4.3",
                    "Clause 4.4",
                    "Clause 15.3-15.5",
                    "termination field",
                    "payment_terms",
                    "payment_trigger_rule",
                    "Schedule 2",
                    "commercial requirements 5.20A-1",
                    "evidence block",
                    "PDF",
                    "Word",
                ],
                "control_example": {
                    "p1_m1_invoiced_paid_usd": 120000.0,
                    "m2_fee_usd": 96000.0,
                    "accepted_points": "8 of 18",
                    "pro_rata_usd": 42666.67,
                    "third_party_costs_usd": 1000.0,
                    "earned_usd": 163666.67,
                    "additional_invoice_usd": 43666.67,
                    "p6_usd": 0.0,
                },
                "absolute_formulations_removed": [
                    "Only the six triggers above release payment",
                    "No other trigger releases payment",
                    "Only the six defined triggers release payment",
                ],
                "validation": "verified by revision-9 deterministic checks and legacy gates",
            },
            {
                "id": "OD-3",
                "status": "APPLIED_IN_REVISION_9",
                "exact_clause_15_1_text": r9.OD3_TEXT,
                "finding_id": "REV8-FINDING-02",
                "audit_entry_id": "0024-audit-f2d51a2ab527fc2d",
                "audit_role": "diagnostic",
                "applied_surfaces": [
                    "Clause 15.1",
                    "termination field",
                    "executive summary",
                    "compliance notes",
                    "assumptions and dependencies",
                    "Schedule 2 cure_period record",
                    "commercial requirements 5.20A-1",
                    "evidence block",
                ],
                "deterministic_boundary_tests": [
                    "receipt vs send on different days",
                    "no confirmed receipt",
                    "30th-day expiry",
                    "weekends",
                    "DST change",
                    "timely cure",
                    "no automatic termination",
                ],
            },
            {
                "id": "OD-4",
                "status": "APPLIED",
                "clarification_mapping": {
                    "clar-44a952d9f2e239bf": {
                        "source_revision": 8,
                        "audit_entry_id": "0022-audit-f2d51a2ab527fc2d",
                        "audit_role": "primary",
                        "finding_id": "REV8-FINDING-01",
                        "answer": "OD-2",
                    },
                    "clar-794216999d1297a9": {
                        "source_revision": 8,
                        "audit_entry_id": "0024-audit-f2d51a2ab527fc2d",
                        "audit_role": "diagnostic",
                        "finding_id": "REV8-FINDING-01",
                        "answer": "OD-2",
                    },
                },
                "od3_separate_record": {
                    "finding_id": "REV8-FINDING-02",
                    "audit_entry_id": "0024-audit-f2d51a2ab527fc2d",
                    "applied_revision": 9,
                },
                "source_revision_after": 8,
                "applied_revision": 9,
                "verification": {
                    "document_sha256": candidate["document_sha256"],
                    "evidence_sha256": sha_file(EVIDENCE),
                    "verified_before_applied_revision_recorded": True,
                },
                "history_preserved": True,
                "no_customer_contact": True,
                "clarification_provenance_binding": binding(CLARIFICATION_PROVENANCE),
            },
        ],
        "b28_transfer": candidate["revision_9"]["b28_transfer"],
        "clarification_provenance_binding": binding(CLARIFICATION_PROVENANCE),
        "no_paid_calls": True,
        "no_audits": True,
        "no_live_revision_row": True,
        "no_approval_publication_provisioning": True,
        "external_writes": 0,
        "budget": {
            "phase_5_20a_spent_usd": 0.0,
            "approved_budget_usd": preflight_mod.APPROVED_BUDGET_USD,
            "total_approved_spent_usd": preflight_mod.PRIOR_TOTAL_SPENT_USD,
            "total_approved_remaining_usd": preflight_mod.OVERALL_REMAINING_USD,
            "phase_5_20b_provisional_cap_usd": preflight_mod.PHASE_CAP_USD,
            "phase_5_20b_authorised": False,
            "projected_worst_case_total_usd": request_estimate[
                "worst_case_total_usd"
            ],
        },
        "validation": {
            "ok": bool(provenance.get("ok")),
            "clarification_provenance_ok": bool(provenance.get("ok")),
        },
    }


def build_config_v180(
    *,
    template: dict[str, Any],
    audit_plan: dict[str, Any],
    estimate: dict[str, Any],
    candidate: dict[str, Any],
    request_estimate: dict[str, Any],
) -> dict[str, Any]:
    config = copy.deepcopy(template)
    config.pop("b28_correction", None)
    config["live_config_version"] = preflight_mod.CONFIG_VERSION
    config["previous_live_config_version"] = preflight_mod.PREVIOUS_CONFIG_VERSION
    config["inactive_pending_config_versions"] = ["1.7.0"]
    config["label"] = (
        "SYNTHETIC TEST FIXTURE — SCENARIO B CONTROLLED-LIVE CONFIGURATION v1.8.0 — "
        "REVISION 9 — PENDING OWNER AUTHORIZATION — TEST ONLY, ZERO EXTERNAL CALLS "
        "(INCLUDING READ-ONLY) OR WRITES"
    )
    config["stale_phase_5_12c_permissions_excluded"] = True
    config["superseded_pending_config_version"] = "1.7.0"
    config["superseded_pending_config"] = binding(V170_CONFIG)

    historical = list(config.get("historical_authorisations") or [])
    # The v1.7 pending record remains in the file and is listed as refused, not authorized.
    historical = [
        item
        for item in historical
        if item.get("authorisation_id") != V170_AUTH_ID
    ]
    historical.append(
        {
            "phase": "5.19-correction",
            "authorisation_id": V170_AUTH_ID,
            "status": "owner_declined_not_authorized",
            "effective": False,
            "document_sha256": r9.CORRECTED_INTERMEDIATE_SHA256,
            "audit_group_id": "audit-group-106519d226d4b31c",
            "spent_usd": 0.0,
            "calls_made": 0,
            "critic_calls_authorised": 0,
            "refusal_record": str(REFUSAL_V17.relative_to(ROOT)),
            "config_file": str(V170_CONFIG.relative_to(ROOT)),
            "note": (
                "The owner declined a paid re-audit of the corrected Revision 8 "
                "(c64efa0b...). v1.7.0 remains inactive and authorizes zero calls; the "
                "historical pending record and all old artifacts are preserved."
            ),
        }
    )
    config["historical_authorisations"] = historical

    plan = copy.deepcopy(audit_plan)
    config["live_authorisation"] = {
        "phase": preflight_mod.PHASE,
        "planned_live_phase": preflight_mod.PLANNED_PHASE,
        "authorisation_id": preflight_mod.AUTHORISATION_ID,
        "authorisation_status": preflight_mod.PENDING_STATUS,
        "status": preflight_mod.PENDING_STATUS,
        "authorised_by": None,
        "authorised": False,
        "pending_owner_decision": True,
        "additional_cap_usd": preflight_mod.PHASE_CAP_USD,
        "proposed_cap_usd": preflight_mod.PHASE_CAP_USD,
        "approved_project_budget_usd": preflight_mod.APPROVED_BUDGET_USD,
        "prior_total_spent_usd": preflight_mod.PRIOR_TOTAL_SPENT_USD,
        "overall_remaining_usd": preflight_mod.OVERALL_REMAINING_USD,
        "planned_critic_calls": preflight_mod.CRITIC_CALLS,
        "critic_calls_authorised": 0,
        "primary_audits": preflight_mod.PRIMARY_AUDITS,
        "diagnostic_audits": preflight_mod.DIAGNOSTIC_AUDITS,
        "audit_group_id": plan["audit_group_id"],
        "audit_plan": plan,
        "document_sha256": candidate["document_sha256"],
        "parent_document_sha256": r9.PARENT_DOCUMENT_SHA256,
        "parent_snapshot_digest": r9.PARENT_SNAPSHOT_DIGEST,
        "parent_primary_audit_entry_id": r9.PARENT_PRIMARY_ENTRY_ID,
        "corrected_intermediate_document_sha256": r9.CORRECTED_INTERMEDIATE_SHA256,
        "blueprint_version": preflight_mod.BLUEPRINT_VERSION,
        "blueprint_sha256": preflight_mod.BLUEPRINT_SHA256,
        "commercial_record": preflight_mod.COMMERCIAL_RECORD,
        "legal_calls_authorised": 0,
        "full_regenerations_authorised": 0,
        "repair_cycles_authorised": 0,
        "additional_audits_authorised": 0,
        "retries_authorised": 0,
        "token_limit_increases_authorised": 0,
        "external_calls": 0,
        "external_read_calls": 0,
        "external_writes": 0,
        "integration_calls_authorised": 0,
        "dry_run_integrations": True,
        "publication": "not_allowed",
        "provisioning": "not_allowed",
        "human_approval": "not_automatic; a real Workspace decision is required",
        "unused_cap_remains_in_general_budget": True,
        "no_budget_increase": True,
        "carry_over_assumptions": False,
        "no_inherited_permissions": True,
        "projected_worst_case_per_call_usd": request_estimate["worst_case_usd"],
        "projected_worst_case_total_usd": request_estimate["worst_case_total_usd"],
        "proposed_authorised_provider_calls": (
            "if owner-authorized: exactly three Critic calls (one primary, two diagnostics) "
            "on Revision 9 with the versioned 5.20A-1 commercial record, semantic matrix and "
            "updated evidence; no Legal, repair, regeneration, retry, extra audit or "
            "integration call"
        ),
        "cutoff": (
            "Revision 9 candidate document SHA-256 must match exactly; v1.7 corrected "
            "Revision 8 authorization/refusal and all prior permissions cannot be inherited, "
            "carried over or retried."
        ),
        "stop_rules": [
            "input mismatch",
            "budget risk",
            "no progress",
            "repeated unresolved finding",
            "new commercial decision required",
        ],
    }
    config["allowance"] = {
        "full_generations": 0,
        "initial_full_audits": 0,
        "targeted_repair_cycles": 0,
        "additional_full_audits": 0,
        "second_full_regeneration_allowed": False,
        "targeted_repairs_only": False,
        "retries_authorised": 0,
        "legal_calls_authorised": 0,
        "critic_audits_authorised": 0,
        "primary_critic_audits": 0,
        "diagnostic_critic_audits": 0,
        "additional_audits_after_this_phase": 0,
        "full_regenerations_authorised": 0,
        "token_limit_increases_authorised": 0,
        "proposed_critic_audits": 3,
        "proposed_primary_critic_audits": 1,
        "proposed_diagnostic_critic_audits": 2,
    }
    guards = dict(config.get("guards") or {})
    guards.update(
        {
            "full_generation_disabled": True,
            "repair_disabled": True,
            "additional_audits_disabled": True,
            "retries_disabled": True,
            "legal_calls": 0,
            "external_calls": 0,
            "external_read_calls": 0,
            "external_jira_notion_writes": 0,
            "authorization_pending_blocks_paid_calls": True,
            "corrected_candidate_only": True,
            "revision_9_candidate_only": True,
            "live_row_insertion_disallowed": True,
            "v1_7_refusal_enforced": True,
        }
    )
    config["guards"] = guards
    approved = dict(config.get("approved_inputs") or {})
    approved.update(
        {
            "commercial_record": preflight_mod.COMMERCIAL_RECORD,
            "commercial_terms_file": "commercial-terms-v5.20A-1.json",
            "semantic_support_matrix_file": "semantic-support-matrix-v5.20A-1.json",
            "commercial_terms_path": str(COMMERCIAL.relative_to(ROOT)),
            "semantic_support_matrix_path": str(MATRIX.relative_to(ROOT)),
            "evidence_block_path": str(EVIDENCE.relative_to(ROOT)),
            "revision_9_candidate_path": str(CANDIDATE_JSON.relative_to(ROOT)),
        }
    )
    config["approved_inputs"] = approved
    generation_rules = dict(config.get("generation_rules") or {})
    generation_rules["semantic_verification_version"] = "scenario-b-semantic-support-5.20A-1"
    config["generation_rules"] = generation_rules

    run = dict(config.get("run") or {})
    run.update(
        {
            "session_id": SESSION_IDS[1],
            "live_row_insertion_allowed": False,
            "corrected_candidate_only": True,
            "revision_9_candidate_only": True,
            "note": (
                "Revision 9 is prepared only. No live revision row is inserted; Workspace "
                "remains pinned to Revision 7. Historical Revision 1-8 rows and audits are "
                "immutable. The v1.7.0 corrected-Revision-8 configuration is inactive and "
                "the owner declined its paid re-audit with zero calls and zero spend."
            ),
        }
    )
    config["run"] = run
    config["revision_9"] = {
        "document_sha256": candidate["document_sha256"],
        "parent": {
            "document_sha256": r9.PARENT_DOCUMENT_SHA256,
            "snapshot_digest": r9.PARENT_SNAPSHOT_DIGEST,
            "audit_group_id": r9.PARENT_AUDIT_GROUP_ID,
            "primary_audit_entry_id": r9.PARENT_PRIMARY_ENTRY_ID,
            "revision": 8,
        },
        "b28_transfer": candidate["revision_9"]["b28_transfer"],
        "candidate": binding(CANDIDATE_JSON),
        "evidence": binding(EVIDENCE),
        "semantic_support_matrix": binding(MATRIX),
        "commercial_requirements": binding(COMMERCIAL),
        "owner_decisions": binding(OWNER_DECISIONS),
        "clarification_provenance": binding(CLARIFICATION_PROVENANCE),
        "audit_group_id": plan["audit_group_id"],
        "audit_plan": plan,
        "projected_worst_case_per_call_usd": request_estimate["worst_case_usd"],
        "projected_worst_case_total_usd": request_estimate["worst_case_total_usd"],
        "no_paid_calls_authorised": True,
        "pending_owner_authorization": True,
        "authorization_record": str(AUTH_PENDING.relative_to(ROOT)),
        "v1_7_refusal_record": str(REFUSAL_V17.relative_to(ROOT)),
        "historical_artifacts_modified": False,
        "live_store_revision_row_inserted": False,
        "workspace_revision_pinned": 7,
    }
    return config


def make_authorization_pending(
    *,
    config: dict[str, Any],
    audit_plan: dict[str, Any],
    candidate: dict[str, Any],
    request_estimate: dict[str, Any],
) -> dict[str, Any]:
    return {
        "phase": preflight_mod.PHASE,
        "planned_live_phase": preflight_mod.PLANNED_PHASE,
        "generated_at_utc": FIXED,
        "authorisation_id": preflight_mod.AUTHORISATION_ID,
        "authorisation_status": preflight_mod.PENDING_STATUS,
        "status": preflight_mod.PENDING_STATUS,
        "authorised": False,
        "authorised_by": None,
        "pending_owner_decision": True,
        "owner_decision_required": True,
        "authorization_record_is_an_authorization": False,
        "note": (
            "Prepared pending record. This is not authorization: it grants zero paid calls. "
            "No new revision row, audit entry, approval, publication or external write is "
            "made."
        ),
        "additional_cap_usd": preflight_mod.PHASE_CAP_USD,
        "cap_usd": preflight_mod.PHASE_CAP_USD,
        "approved_project_budget_usd": preflight_mod.APPROVED_BUDGET_USD,
        "prior_total_spent_usd": preflight_mod.PRIOR_TOTAL_SPENT_USD,
        "overall_remaining_before_usd": preflight_mod.OVERALL_REMAINING_USD,
        "critic_calls_authorised": 0,
        "planned_critic_calls": preflight_mod.CRITIC_CALLS,
        "primary_audits": preflight_mod.PRIMARY_AUDITS,
        "diagnostic_audits": preflight_mod.DIAGNOSTIC_AUDITS,
        "audit_group_id": audit_plan["audit_group_id"],
        "audit_plan": audit_plan,
        "document_sha256": candidate["document_sha256"],
        "parent_document_sha256": r9.PARENT_DOCUMENT_SHA256,
        "parent_snapshot_digest": r9.PARENT_SNAPSHOT_DIGEST,
        "parent_primary_audit_entry_id": r9.PARENT_PRIMARY_ENTRY_ID,
        "corrected_intermediate_document_sha256": r9.CORRECTED_INTERMEDIATE_SHA256,
        "candidate_binding": binding(CANDIDATE_JSON),
        "evidence_binding": binding(EVIDENCE),
        "semantic_support_matrix_binding": binding(MATRIX),
        "commercial_requirements_binding": binding(COMMERCIAL),
        "owner_decision_record_binding": binding(OWNER_DECISIONS),
        "clarification_provenance_binding": binding(CLARIFICATION_PROVENANCE),
        "blueprint_version": preflight_mod.BLUEPRINT_VERSION,
        "blueprint_sha256": preflight_mod.BLUEPRINT_SHA256,
        "commercial_record": preflight_mod.COMMERCIAL_RECORD,
        "projected_worst_case_per_call_usd": request_estimate["worst_case_usd"],
        "projected_worst_case_total_usd": request_estimate["worst_case_total_usd"],
        "fits_phase_cap": request_estimate["fits_phase_cap"],
        "fits_overall_budget": request_estimate["fits_overall_budget"],
        "legal_calls_authorised": 0,
        "full_regenerations_authorised": 0,
        "repair_cycles_authorised": 0,
        "additional_audits_authorised": 0,
        "retries_authorised": 0,
        "token_limit_increases_authorised": 0,
        "external_calls": 0,
        "external_read_calls": 0,
        "external_writes": 0,
        "integration_calls_authorised": 0,
        "dry_run_integrations": True,
        "publication": "not_allowed",
        "provisioning": "not_allowed",
        "human_approval": "not_automatic; a real Workspace decision is required",
        "no_budget_increase": True,
        "carry_over_assumptions": False,
        "no_inherited_permissions": True,
        "spent_usd": 0.0,
        "unspent": True,
        "v1_7_refusal_record": str(REFUSAL_V17.relative_to(ROOT)),
        "v1_7_refusal_binding": binding(REFUSAL_V17),
        "owner_decisions_required": [
            {
                "decision": "Authorize or decline one primary and two diagnostic Critic "
                "audits on Revision 9.",
                "detail": (
                    "Owner must independently verify the Revision 9 document SHA-256, the "
                    "v1.8.0 config, the versioned commercial record 5.20A-1, semantic "
                    "matrix, updated evidence and the USD 3.00 provisional cap. Until a "
                    "separate record has status AUTHORIZED with this SHA and group, the live "
                    "path is refused."
                ),
                "id": "OD-REV9-AUTHORIZATION",
                "status": "PENDING",
            }
        ],
        "status_summary": "PENDING_OWNER_AUTHORIZATION_UNSPENT",
        "config_binding": binding(CONFIG_V180),
    }


def make_refusal_v17(candidate: dict[str, Any]) -> dict[str, Any]:
    return {
        "phase": preflight_mod.PHASE,
        "generated_at_utc": FIXED,
        "record_type": "separate_refusal_record",
        "subject": "paid re-audit of corrected Revision 8",
        "decision": "OWNER_DECLINED",
        "decision_status": "NOT_AUTHORIZED",
        "authorisation_status": "DECLINED_BY_OWNER_ZERO_CALLS",
        "authorisation_id": V170_AUTH_ID,
        "document_sha256": r9.CORRECTED_INTERMEDIATE_SHA256,
        "audit_group_id": "audit-group-106519d226d4b31c",
        "audit_plan_snapshot_digest": (
            "106519d226d4b31ca049ee1d91af0c6774e5f7994bef4839bcd73336c6bbe0e1"
        ),
        "config_version_refused": "1.7.0",
        "config_status": "inactive_pending_preserved",
        "config_binding": binding(V170_CONFIG),
        "critic_calls_authorised": 0,
        "critic_calls_planned_but_not_authorised": 3,
        "calls_made": 0,
        "spent_usd": 0.0,
        "audit_trail_entries_added": 0,
        "live_revision_rows_added": 0,
        "paid_audits_completed": 0,
        "external_writes": 0,
        "reason": (
            "OD-1: the corrected Revision 8 candidate (c64efa0b...) is preserved as an "
            "intermediate artifact; the owner does not authorise a paid re-audit of it. "
            "Historical Revision 8 and audits 0021-0026 remain unchanged."
        ),
        "historical_pending_record_preserved": True,
        "budget_ledger_modified": False,
        "no_budget_increase": True,
        "no_budget_charge": True,
        "remaining_usd_unchanged": preflight_mod.OVERALL_REMAINING_USD,
        "generated_candidate_binding_current": binding(CANDIDATE_JSON),
        "note": (
            "This is a separate refusal record; it does not authorize any call and does not "
            "modify the historical v1.7.0 pending file or the append-only budget ledger."
        ),
    }


def make_budget(
    *,
    ledger: dict[str, Any],
    ledger_binding: dict[str, Any],
    request_estimate: dict[str, Any],
    candidate: dict[str, Any],
) -> dict[str, Any]:
    return {
        "phase": preflight_mod.PHASE,
        "generated_at_utc": FIXED,
        "status": "NO_SPEND_TOTALS_UNCHANGED",
        "approved_budget_usd": preflight_mod.APPROVED_BUDGET_USD,
        "total_approved_spent_usd": preflight_mod.PRIOR_TOTAL_SPENT_USD,
        "total_approved_remaining_usd": preflight_mod.OVERALL_REMAINING_USD,
        "remaining_verified_arithmetic": round(
            preflight_mod.APPROVED_BUDGET_USD - preflight_mod.PRIOR_TOTAL_SPENT_USD, 6
        ),
        "allowed_additional_now_usd": 0.0,
        "phase_5_20a": {
            "spent_usd": 0.0,
            "paid_calls": 0,
            "audits": 0,
            "audit_trail_entries_added": 0,
            "live_revision_rows_added": 0,
            "external_writes": 0,
        },
        "v1_7_corrected_revision_8_refusal": {
            "status": "OWNER_DECLINED",
            "spent_usd": 0.0,
            "calls_made": 0,
            "critic_calls_authorised": 0,
            "audit_group_id": "audit-group-106519d226d4b31c",
            "document_sha256": r9.CORRECTED_INTERMEDIATE_SHA256,
            "refusal_record": str(REFUSAL_V17.relative_to(ROOT)),
        },
        "phase_5_20b_provisional": {
            "status": "PENDING_OWNER_AUTHORIZATION_UNSPENT",
            "authorised": False,
            "authorisation_id": preflight_mod.AUTHORISATION_ID,
            "provisional_cap_usd": preflight_mod.PHASE_CAP_USD,
            "spent_usd": 0.0,
            "planned_critic_calls": preflight_mod.CRITIC_CALLS,
            "critic_calls_authorised": 0,
            "projected_worst_case_per_call_usd": request_estimate["worst_case_usd"],
            "projected_worst_case_total_usd": request_estimate["worst_case_total_usd"],
            "fits_phase_cap": request_estimate["fits_phase_cap"],
            "fits_overall_budget": request_estimate["fits_overall_budget"],
            "document_sha256": candidate["document_sha256"],
            "audit_group_id": None,
        },
        "no_budget_increase": True,
        "carry_over_assumptions": False,
        "ledger": {
            **ledger_binding,
            "approved_budget_usd": ledger.get("approved_budget_usd"),
            "total_approved_spent_usd": ledger.get("total_approved_spent_usd"),
            "total_approved_remaining_usd": ledger.get("total_approved_remaining_usd"),
            "attempts_count": len(ledger.get("attempts") or []),
            "phase_authorisations_count": len(ledger.get("phase_authorisations") or []),
            "unchanged": True,
            "new_records_appended": 0,
            "note": (
                "The append-only Phase 5.19 budget ledger was not modified in Phase 5.20A. "
                "The v1.7 refusal and v1.8 pending allocation are separate artifacts, so the "
                "historical 14 attempts and 2 phase authorisations remain byte-identical."
            ),
        },
        "note": (
            "No paid call was made. The USD 3.00 cap is a provisional Phase 5.20B allocation "
            "from the existing USD 8.813033 remaining and is not authorized or spent."
        ),
    }


def historical_invariants(
    *,
    historical_repro: dict[str, Any],
    current_snapshot: dict[str, Any],
    provenance: dict[str, Any],
) -> dict[str, Any]:
    baseline = (historical_repro.get("comparison") or {}).get("after") or {}
    errors: list[str] = []
    checks: dict[str, bool] = {}
    sections = (
        "artifacts",
        "audits",
        "scenario_b_live",
        "workspace",
        "databases",
        "budget",
        "configs",
    )
    for section in sections:
        same = current_snapshot.get(section) == baseline.get(section)
        checks[f"{section}_unchanged"] = same
        if not same:
            errors.append(f"historical section changed: {section}")
    clar_baseline = baseline.get("clarifications") or {}
    clar_current = current_snapshot.get("clarifications") or {}
    checks["clarification_row_count_16"] = clar_current.get("row_count") == 16
    checks["clarification_no_open_requests"] = not clar_current.get("open_ids")
    if not checks["clarification_row_count_16"]:
        errors.append("clarification row count is not 16")
    if not checks["clarification_no_open_requests"]:
        errors.append("open clarification requests remain")
    current_rows = clar_current.get("rows") or {}
    baseline_rows = clar_baseline.get("rows") or {}
    target_ids = set(
        (provenance.get("answered_requests") or {}).keys()
    )
    unchanged_other = all(
        current_rows.get(request_id) == digest
        for request_id, digest in baseline_rows.items()
        if request_id not in target_ids
    )
    checks["fourteen_other_clarification_rows_unchanged"] = unchanged_other
    if not unchanged_other:
        errors.append("a non-target clarification row changed")
    checks["two_target_clarification_rows_answered_applied_9"] = all(
        (provenance.get("answered_requests") or {}).get(request_id, {}).get(
            "applied_revision"
        )
        == 9
        and (provenance.get("answered_requests") or {}).get(request_id, {}).get(
            "status_after"
        )
        == "answered"
        for request_id in target_ids
    )
    checks["clarification_provenance_ok"] = bool(provenance.get("ok"))
    checks["history_preserved_by_provenance"] = bool(
        (provenance.get("history_preservation") or {}).get(
            "original_values_recorded_in_provenance_table"
        )
    )
    if not checks["clarification_provenance_ok"]:
        errors.append("clarification provenance artifact is not ok")
    live = current_snapshot.get("scenario_b_live") or {}
    workspace = current_snapshot.get("workspace") or {}
    checks["old_rev8_live_row_rejected"] = (
        (live.get("revision_status") or {}).get("8") == "rejected"
    )
    checks["live_store_8_rows_current_version_8"] = (
        live.get("revision_count") == 8 and live.get("current_version") == 8
    )
    checks["workspace_rev7"] = (
        workspace.get("current_version") == 7
        and len(workspace.get("revision_rows") or []) == 7
        and (workspace.get("revision_rows") or [])[-1][1] == "rejected"
    )
    audits = current_snapshot.get("audits") or {}
    checks["audits_0021_0026_present"] = len(audits) == 6
    checks["budget_totals_and_ledger_unchanged"] = (
        (current_snapshot.get("budget") or {}).get("approved_budget_usd") == 24.0
        and (current_snapshot.get("budget") or {}).get("total_approved_spent_usd")
        == 15.186967
        and (current_snapshot.get("budget") or {}).get("total_approved_remaining_usd")
        == 8.813033
        and (current_snapshot.get("budget") or {}).get("attempts_count") == 14
        and (current_snapshot.get("budget") or {}).get("phase_authorisations_count") == 2
    )
    checks["v160_active_and_archived_preserved"] = (
        (current_snapshot.get("configs") or {}).get("active_v1.6.0")
        == (baseline.get("configs") or {}).get("active_v1.6.0")
        and (current_snapshot.get("configs") or {}).get("archive_v1.6.0")
        == (baseline.get("configs") or {}).get("archive_v1.6.0")
    )
    checks["v170_pending_preserved"] = (
        (current_snapshot.get("configs") or {}).get("pending_v1.7.0")
        == (baseline.get("configs") or {}).get("pending_v1.7.0")
    )
    checks["active_commercial_518_preserved"] = (
        (current_snapshot.get("configs") or {}).get("active_commercial_5.18A-1")
        == (baseline.get("configs") or {}).get("active_commercial_5.18A-1")
    )
    checks["corrected_evidence_519_preserved"] = (
        (current_snapshot.get("configs") or {}).get("corrected_evidence_5.19")
        == (baseline.get("configs") or {}).get("corrected_evidence_5.19")
    )
    for name, passed in checks.items():
        if not passed:
            errors.append(f"check failed: {name}")
    return {
        "phase": preflight_mod.PHASE,
        "generated_at_utc": FIXED,
        "ok": not errors,
        "errors": errors,
        "checks": checks,
        "comparison": {
            "baseline": str(HISTORICAL_REPRO.relative_to(ROOT)),
            "baseline_binding": binding(HISTORICAL_REPRO),
            "current_snapshot": current_snapshot,
            "historical_sections_equal": all(
                checks.get(f"{section}_unchanged", False) for section in sections
            ),
            "allowed_phase520a_change": (
                "Scenario B clarification requests clar-44a952d9f2e239bf and "
                "clar-794216999d1297a9 were answered per OD-2 and received provenance; the "
                "append-only clarification_provenance table records the original values. "
                "All other clarification rows, runs, audit trail and revision rows are "
                "unchanged."
            ),
        },
        "no_paid_calls": True,
        "no_audits": True,
        "no_audit_trail_entries": True,
        "no_live_revision_row": True,
        "no_external_writes": True,
    }


def main() -> int:
    candidate = read_json(CANDIDATE_JSON)
    checks = read_json(CHECKS)
    historical_repro = read_json(HISTORICAL_REPRO)
    provenance = read_json(CLARIFICATION_PROVENANCE)
    ledger = read_json(LEDGER)
    v170 = read_json(V170_CONFIG)
    active_v160 = read_json(ACTIVE_CONFIG)
    if v170.get("live_config_version") != "1.7.0":
        raise SystemExit("v1.7.0 pending config is not the expected file")
    if active_v160.get("live_config_version") != "1.6.0":
        raise SystemExit("active config is not the expected historical v1.6.0 file")
    if canonical_digest(candidate["document"]) != candidate["document_sha256"]:
        raise SystemExit("candidate document digest mismatch")
    if not provenance.get("ok"):
        raise SystemExit("clarification provenance is not ok")

    # Request + estimate, first with the provisional inputs, then after the v1.8 config.
    inputs = r9.build_revision9_inputs()
    evidence = EVIDENCE.read_text(encoding="utf-8")
    _prepared, provisional_request = r9.prepare_revision9_request(
        inputs, candidate["document"], evidence
    )
    provisional_check = r9.check_request_content(provisional_request)
    if not provisional_check["ok"]:
        raise SystemExit(
            "provisional Critic request check failed: "
            + json.dumps(provisional_check, ensure_ascii=False)
        )
    estimate = common.critic_estimate(
        r9.critic_messages_revision9(inputs, candidate["document"], evidence),
        phase_remaining=preflight_mod.PHASE_CAP_USD,
        overall_remaining=preflight_mod.OVERALL_REMAINING_USD,
        calls=preflight_mod.CRITIC_CALLS,
    )
    if not estimate["fits_phase_cap"] or not estimate["fits_overall_budget"]:
        raise SystemExit("projected worst case exceeds the cap or overall remaining budget")

    snapshot = r9.snapshot_for_revision9(
        inputs, candidate["document"], evidence, session_id=SESSION_IDS[1]
    )
    audit_group_id = "audit-group-" + snapshot.digest[:16]
    audit_plan = {
        "audit_attempt": r9.REVISION_NUMBER,
        "audit_group_id": audit_group_id,
        "audit_id": snapshot.audit_id,
        "snapshot_digest": snapshot.digest,
        "snapshot_version": snapshot.version,
        "plan_hash": snapshot.plan_hash,
        "destinations": list(snapshot.destinations),
        "primary_audit_ordinal": 1,
        "diagnostic_audit_ordinals": [2, 3],
        "roles_pre_assigned": [
            {"audit_ordinal": 1, "role": "primary"},
            {"audit_ordinal": 2, "role": "diagnostic"},
            {"audit_ordinal": 3, "role": "diagnostic"},
        ],
        "session_ids": {str(key): value for key, value in SESSION_IDS.items()},
        "preassigned_before_any_paid_call": True,
        "primary_audits": preflight_mod.PRIMARY_AUDITS,
        "diagnostic_audits": preflight_mod.DIAGNOSTIC_AUDITS,
    }

    decisions = owner_decisions_payload(
        candidate=candidate, provenance=provenance, request_estimate=estimate
    )
    write_json(OWNER_DECISIONS, decisions)
    refusal = make_refusal_v17(candidate)
    write_json(REFUSAL_V17, refusal)
    config = build_config_v180(
        template=v170,
        audit_plan=audit_plan,
        estimate=estimate,
        candidate=candidate,
        request_estimate=estimate,
    )
    write_json(CONFIG_V180, config)

    # Rebuild the actual request against the final v1.8 config and verify it is identical.
    final_inputs = r9.build_revision9_inputs(config_path=CONFIG_V180)
    prepared, request = r9.prepare_revision9_request(
        final_inputs, candidate["document"], evidence
    )
    request_check = r9.check_request_content(request)
    if not request_check["ok"]:
        raise SystemExit(
            "actual Critic request check failed: "
            + json.dumps(request_check, ensure_ascii=False)
        )
    if request != provisional_request:
        raise SystemExit("final Critic request differs from the provisional request")
    request_payload = {
        "phase": preflight_mod.PHASE,
        "planned_live_phase": preflight_mod.PLANNED_PHASE,
        "generated_at_utc": FIXED,
        "schema": "CritiqueReport",
        "node": "critic",
        "authorization_status": "PENDING_OWNER_AUTHORIZATION",
        "document_sha256": candidate["document_sha256"],
        "evidence_sha256": sha_file(EVIDENCE),
        "commercial_record": preflight_mod.COMMERCIAL_RECORD,
        "config_binding": binding(CONFIG_V180),
        "candidate_binding": binding(CANDIDATE_JSON),
        "evidence_binding": binding(EVIDENCE),
        "semantic_support_matrix_binding": binding(MATRIX),
        "commercial_binding": binding(COMMERCIAL),
        "request": request,
        "critic_request_sha256": canonical(request),
        "messages_sha256": canonical(request["messages"]),
        "message_count": len(request["messages"]),
        "estimated": {
            **estimate,
            "prepared_messages": len(prepared),
            "evidence_block_chars": len(evidence),
        },
        "checks": request_check,
        "stale_commercial_formulations": request_check["stale_findings"],
        "updated_evidence_contains": {
            "od2_ordinary_scope": (
                "The six payment triggers P1 to P6 govern ordinary scheduled payments."
                in evidence
            ),
            "od2_termination_exception": (
                "Clauses 15.3 to 15.6 apply on termination for convenience" in evidence
            ),
            "od3_cure_period": r9.OD3_TEXT in evidence,
            "b28_b10_b12_revision_5": (
                "B10 to B12 were first applied in Revision 5" in evidence
            ),
        },
        "no_paid_calls": True,
        "no_audits": True,
        "no_external_calls": True,
    }
    write_json(REQUEST, request_payload)

    authorization = make_authorization_pending(
        config=config,
        audit_plan=audit_plan,
        candidate=candidate,
        request_estimate=estimate,
    )
    write_json(AUTH_PENDING, authorization)

    budget = make_budget(
        ledger=ledger,
        ledger_binding=binding(LEDGER),
        request_estimate=estimate,
        candidate=candidate,
    )
    budget["phase_5_20b_provisional"]["audit_group_id"] = audit_group_id
    budget["phase_5_20b_provisional"]["projected_worst_case_total_usd"] = estimate[
        "worst_case_total_usd"
    ]
    write_json(BUDGET, budget)

    current_snapshot = build.historical_snapshot()
    invariants = historical_invariants(
        historical_repro=historical_repro,
        current_snapshot=current_snapshot,
        provenance=provenance,
    )
    write_json(HISTORICAL_INVARIANTS, invariants)
    if not invariants["ok"]:
        raise SystemExit(
            "historical invariants failed: " + json.dumps(invariants["errors"])
        )

    preflight = preflight_mod.evaluate_preflight(
        config=config,
        authorization=authorization,
        ledger=ledger,
        candidate=candidate,
        candidate_document_sha256=candidate["document_sha256"],
        evidence_sha256=sha_file(EVIDENCE),
        expected_audit_group_id=audit_group_id,
        checks=checks,
        historical=invariants,
        refusal_record=refusal,
        request_check=request_check,
        clarification_provenance=provenance,
        projected_worst_case_total_usd=estimate["worst_case_total_usd"],
        projected_worst_case_per_call_usd=estimate["worst_case_usd"],
        shown_digest=candidate["document_sha256"],
    )
    preflight.update(
        {
            "generated_at_utc": FIXED,
            "authorisation_id": preflight_mod.AUTHORISATION_ID,
            "audit_group_id": audit_group_id,
            "audit_plan": audit_plan,
            "candidate": {
                "displayed_digest": candidate["document_sha256"],
                "document_sha256": candidate["document_sha256"],
                "file_sha256": sha_file(CANDIDATE_JSON),
            },
            "config_binding": binding(CONFIG_V180),
            "authorization_binding": binding(AUTH_PENDING),
            "checks_binding": binding(CHECKS),
            "historical_invariants_binding": binding(HISTORICAL_INVARIANTS),
            "ledger_binding": binding(LEDGER),
            "refusal_binding": binding(REFUSAL_V17),
            "request_binding": binding(REQUEST),
            "evidence_binding": binding(EVIDENCE),
            "commercial_binding": binding(COMMERCIAL),
            "semantic_matrix_binding": binding(MATRIX),
            "budget": {
                "additional_cap_usd": preflight_mod.PHASE_CAP_USD,
                "carry_over_assumptions": False,
                "fits_overall_budget": True,
                "fits_phase_cap": True,
                "no_budget_increase": True,
                "pending_unspent": True,
                "projected_worst_case_total_usd": estimate["worst_case_total_usd"],
                "total_approved_remaining_usd": preflight_mod.OVERALL_REMAINING_USD,
                "total_approved_spent_usd": preflight_mod.PRIOR_TOTAL_SPENT_USD,
            },
            "v1_7_refusal": {
                "status": refusal["decision"],
                "critic_calls_authorised": refusal["critic_calls_authorised"],
                "spent_usd": refusal["spent_usd"],
                "document_sha256": refusal["document_sha256"],
                "audit_group_id": refusal["audit_group_id"],
            },
            "historical_preserved": {
                "old_rev8_document_sha256": r9.PARENT_DOCUMENT_SHA256,
                "old_rev8_live_row_status": "rejected",
                "corrected_intermediate_document_sha256": r9.CORRECTED_INTERMEDIATE_SHA256,
                "audits": [
                    "0021-freeze-audit-f2d51a2ab527fc2d",
                    "0022-audit-f2d51a2ab527fc2d",
                    "0023-freeze-audit-f2d51a2ab527fc2d",
                    "0024-audit-f2d51a2ab527fc2d",
                    "0025-freeze-audit-f2d51a2ab527fc2d",
                    "0026-audit-f2d51a2ab527fc2d",
                ],
                "live_store_revision_rows": 8,
                "live_store_current_version": 8,
                "workspace_revision_pinned": 7,
                "scenario_a_main_databases_unchanged": True,
                "budget_totals_unchanged": True,
            },
        }
    )
    write_json(PREFLIGHT, preflight)

    print(
        json.dumps(
            {
                "ok": True,
                "document_sha256": candidate["document_sha256"],
                "snapshot_digest": snapshot.digest,
                "snapshot_version": snapshot.version,
                "audit_group_id": audit_group_id,
                "audit_id": snapshot.audit_id,
                "plan_hash": snapshot.plan_hash,
                "projected_worst_case_per_call_usd": estimate["worst_case_usd"],
                "projected_worst_case_total_usd": estimate["worst_case_total_usd"],
                "preflight_ready_for_live": preflight["ready_for_live"],
                "preflight_blockers": preflight["blocker_codes"],
                "owner_decisions": str(OWNER_DECISIONS.relative_to(ROOT)),
                "config_v180": str(CONFIG_V180.relative_to(ROOT)),
                "authorization_pending": str(AUTH_PENDING.relative_to(ROOT)),
                "refusal_v17": str(REFUSAL_V17.relative_to(ROOT)),
                "budget": str(BUDGET.relative_to(ROOT)),
                "preflight": str(PREFLIGHT.relative_to(ROOT)),
                "request": str(REQUEST.relative_to(ROOT)),
                "historical_invariants": str(HISTORICAL_INVARIANTS.relative_to(ROOT)),
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
