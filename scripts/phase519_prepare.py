#!/usr/bin/env python3
"""Phase 5.19 preparation: neutralise stale Phase 5.12C permissions, record the separate
budget authorisation and freeze the Revision 8 preflight.

Offline only.  No model or network call is made.  It writes the effective configuration,
an append-only budget-ledger authorisation row, the protected baseline and the preflight.
"""

from __future__ import annotations

import copy
import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import phase519_common as common  # noqa: E402
from pypdf import PdfReader  # noqa: E402

from sowsprint.config import get_settings  # noqa: E402
from sowsprint.export.sow_pdf import render_sow_pdf  # noqa: E402
from sowsprint.models import SOWDocument  # noqa: E402
from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_audit_trail as trail  # noqa: E402
from sowsprint.review import scenario_b_live as sbl  # noqa: E402
from sowsprint.review import scenario_b_rules as rules  # noqa: E402
from sowsprint.review import scenario_b_upgrade as upgrade  # noqa: E402
from sowsprint.review.pdf_consistency import verify_pdf_consistency  # noqa: E402

CONFIG_PATH = common.SCENARIO_B / "controlled-live-config.json"
ARCHIVED_CONFIG = common.ARCHIVE / "controlled-live-config-v1.5.0.json"
CF_HISTORICAL_REV7 = (
    ROOT / "tests" / "fixtures" / "phase518_rev7"
)
REV7_DOCUMENT_SHA256 = common.PARENT_DOCUMENT_SHA256


def _effective_live_config(
    historical_config: dict[str, Any], *, archived_sha256: str
) -> dict[str, Any]:
    config = copy.deepcopy(historical_config)
    config["live_config_version"] = "1.6.0"
    config["previous_live_config_version"] = "1.5.0"
    config["stale_phase_5_12c_permissions_excluded"] = True
    config["historical_authorisations"] = [
        {
            "phase": "5.12C",
            "status": "historical_superseded",
            "effective": False,
            "archive": common.relative(ARCHIVED_CONFIG),
            "archive_sha256": archived_sha256,
            "note": (
                "The Phase 5.12C cap, generation, initial-audit and repair allowances are "
                "historical and are not effective. Only the Phase 5.19 three-Critic "
                "authorisation below is effective."
            ),
        }
    ]
    config["live_authorisation"] = {
        "phase": "5.19",
        "authorisation_id": common.PHASE_AUTHORISATION_ID,
        "authorised_by": "owner",
        "additional_cap_usd": common.PHASE_CAP_USD,
        "approved_project_budget_usd": common.APPROVED_BUDGET_USD,
        "prior_total_spent_usd": common.PRIOR_TOTAL_SPENT_BEFORE_USD,
        "overall_remaining_usd": common.OVERALL_REMAINING_BEFORE_USD,
        "critic_calls_authorised": common.CRITIC_CALLS_AUTHORISED,
        "primary_audits": 1,
        "diagnostic_audits": 2,
        "critic_model": common.CRITIC_MODEL,
        "critic_provider": common.CRITIC_PROVIDER,
        "revision": common.REVISION_NUMBER,
        "document_sha256": common.CANDIDATE_DOCUMENT_SHA256,
        "blueprint_version": "1.4.0",
        "commercial_record": "5.18A-1",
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
        "authorised_provider_calls": (
            "exactly three Critic calls (one primary, two independent diagnostics) on the "
            "frozen Revision 8; no Legal, repair, regeneration, retry or integration call"
        ),
        "dry_run_integrations": True,
        "publication": "not_allowed",
        "provisioning": "not_allowed",
        "human_approval": "not_automatic; a real Workspace decision is required",
        "unused_cap_remains_in_general_budget": True,
        "stop_rules": [
            "no progress",
            "repeated unresolved finding",
            "new commercial decision required",
            "budget risk",
            "input mismatch",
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
        "critic_audits_authorised": common.CRITIC_CALLS_AUTHORISED,
        "primary_critic_audits": 1,
        "diagnostic_critic_audits": 2,
        "additional_audits_after_this_phase": 0,
        "full_regenerations_authorised": 0,
        "token_limit_increases_authorised": 0,
    }
    guards = config.setdefault("guards", {})
    guards.update(
        {
            "full_generation_disabled": True,
            "repair_disabled": True,
            "additional_audits_disabled": True,
            "retries_disabled": True,
            "legal_calls": 0,
        }
    )
    return config


def _neutralise_config() -> dict[str, Any]:
    active_bytes = CONFIG_PATH.read_bytes()
    active = json.loads(active_bytes)
    active_sha = common.sha_file(CONFIG_PATH)
    archived_preexisting = ARCHIVED_CONFIG.is_file()
    if archived_preexisting:
        archived_bytes = ARCHIVED_CONFIG.read_bytes()
        historical_config = json.loads(archived_bytes)
        archived_sha = common.sha_file(ARCHIVED_CONFIG)
        if active.get("live_config_version") == "1.5.0" and active_sha != archived_sha:
            raise SystemExit(
                "active v1.5.0 config differs from the archived v1.5.0 config; refusing to overwrite"
            )
        if historical_config.get("live_config_version") != "1.5.0":
            raise SystemExit("archived feed config is not v1.5.0")
    else:
        if active.get("live_config_version") != "1.5.0":
            raise SystemExit("active config is not the expected v1.5.0 feed configuration")
        ARCHIVED_CONFIG.parent.mkdir(parents=True, exist_ok=True)
        ARCHIVED_CONFIG.write_bytes(active_bytes)
        archived_bytes = active_bytes
        historical_config = active
        archived_sha = common.sha_file(ARCHIVED_CONFIG)
    effective = _effective_live_config(historical_config, archived_sha256=archived_sha)
    common.write_json(CONFIG_PATH, effective)
    # Reload the exact bytes on disk for the validator.
    reloaded = common.read_json(CONFIG_PATH)
    errors = sb.validate_live_config(
        reloaded,
        blueprint_fixture=common.read_json(common.SCENARIO_B / "technical-blueprint.json"),
        commercial=common.read_json(common.SCENARIO_B / "commercial-terms.json"),
        test_plan=common.read_json(common.SCENARIO_B / "jira-notion-test-plan.json"),
        semantic_matrix=common.read_json(common.SCENARIO_B / "semantic-support-matrix.json"),
    )
    if errors:
        raise SystemExit("effective Phase 5.19 config failed validation: " + "; ".join(errors))
    payload = {
        "phase": common.PHASE,
        "generated_at_utc": common.now(),
        "active_config": common.file_binding(CONFIG_PATH),
        "archived_historical_config": common.file_binding(ARCHIVED_CONFIG),
        "archived_config_was_preexisting": archived_preexisting,
        "historical_config_version": historical_config.get("live_config_version"),
        "effective_config_version": reloaded.get("live_config_version"),
        "previous_config_sha256": archived_sha,
        "effective_config_sha256": common.sha_file(CONFIG_PATH),
        "excluded_stale_permissions": {
            "phase_5_12C_effective": False,
            "additional_cap_usd_effective": None,
            "full_generations_effective": 0,
            "initial_full_audits_effective": 0,
            "targeted_repair_cycles_effective": 0,
            "additional_full_audits_effective": 0,
            "second_full_regeneration_effective": False,
        },
        "effective_permissions": {
            "critic_calls": common.CRITIC_CALLS_AUTHORISED,
            "primary_audits": 1,
            "diagnostic_audits": 2,
            "legal_calls": 0,
            "full_regenerations": 0,
            "repair_cycles": 0,
            "additional_audits": 0,
            "retries": 0,
            "token_limit_increases": 0,
            "external_calls": 0,
            "external_read_calls": 0,
            "external_writes": 0,
        },
        "validation": {
            "validator": "sowsprint.review.scenario_b.validate_live_config",
            "ok": True,
            "errors": errors,
        },
        "history_preserved": True,
        "note": (
            "The prior Phase 5.12C configuration is archived byte-for-byte; the active file "
            "carries only the owner-authorised Phase 5.19 three-Critic permission."
        ),
    }
    common.write_json(common.CONFIG_NEUTRALIZATION_JSON, payload)
    return payload


def _render_input_pdf(candidate: dict[str, Any], path: pathlib.Path) -> dict[str, Any]:
    render_sow_pdf(
        SOWDocument.model_validate(candidate),
        path,
        status_note=(
            "SCENARIO B CONTROLLED LIVE — REVISION 8 INPUT — PHASE 5.19 THREE FROZEN CRITIC "
            "AUDITS — TEST ONLY — NOT APPROVED — NOT PUBLISHED"
        ),
    )
    reader = PdfReader(str(path))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    consistency = verify_pdf_consistency(
        candidate, text, expected_schedules=["Schedule 1", "Schedule 2"]
    )
    return {
        "path": common.relative(path),
        "sha256": common.sha_file(path),
        "bytes": path.stat().st_size,
        "pages": len(reader.pages),
        "consistency": consistency,
        "contains_schedule_1": "Schedule 1" in text,
        "contains_schedule_2": "Schedule 2" in text,
    }


def _historical_inputs() -> dict[str, Any]:
    archive = common.ARCHIVE
    blueprint_fixture = common.read_json(archive / "technical-blueprint-v1.3.0.json")
    return {
        "root": archive / "phase5.17A-1",
        "commercial": common.read_json(archive / "commercial-terms-v5.17A-1.json"),
        "blueprint_fixture": blueprint_fixture,
        "blueprint": blueprint_fixture["blueprint"],
        "business_brief": common.read_json(archive / "business-brief-v5.17A-1.json"),
        "test_plan": common.read_json(archive / "jira-notion-test-plan-v5.17A-1.json"),
        "config": common.read_json(archive / "controlled-live-config-v1.4.0.json"),
        "manifest": common.read_json(archive / "synthetic-evidence-sources-v5.17A-1.json"),
        "confirmations": common.read_json(archive / "synthetic-confirmations-v5.17A-1.json"),
        "semantic_matrix": common.read_json(
            archive / "semantic-support-matrix-v5.17A-1.json"
        ),
    }


def _pdf_text(path: pathlib.Path) -> str:
    reader = PdfReader(str(path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _cf_resolution(
    context: dict[str, Any], candidate_pdf: dict[str, Any]
) -> dict[str, Any]:
    inputs = context["inputs"]
    candidate = context["candidate"]
    historical_inputs = _historical_inputs()
    rev7_document = common.read_json(
        CF_HISTORICAL_REV7 / "revision-7-candidate.json"
    )["document"]
    rev7_pdf_text = _pdf_text(CF_HISTORICAL_REV7 / "revision-7-candidate.pdf")
    historical_evidence = sbl.build_evidence(historical_inputs)[0]
    rev7_checks = rules.advanced_deterministic_checks_518(
        rev7_document,
        historical_inputs["commercial"],
        blueprint_fixture=historical_inputs["blueprint_fixture"],
        brief=historical_inputs["business_brief"],
        plan=historical_inputs["test_plan"],
        config=historical_inputs["config"],
        evidence_text=historical_evidence,
        pdf_text=rev7_pdf_text,
        word_text=sbl.word_surface_text(rev7_document),
    )
    candidate_checks = rules.advanced_deterministic_checks_518(
        candidate,
        inputs["commercial"],
        blueprint_fixture=inputs["blueprint_fixture"],
        brief=inputs["business_brief"],
        plan=inputs["test_plan"],
        config=inputs["config"],
        evidence_text=context["evidence_block"],
        pdf_text=_pdf_text(pathlib.Path(candidate_pdf["path"])),
        word_text=sbl.word_surface_text(candidate),
    )
    checks: dict[str, Any] = {}
    for name, item in candidate_checks["checks"].items():
        historical_item = rev7_checks["checks"][name]
        checks[name] = {
            "findings_on_revision_7": len(historical_item["findings"]),
            "findings_on_revision_8": len(item["findings"]),
            "reproduces_defect": bool(historical_item["findings"]) and not item["findings"],
            "revision_7_finding_descriptions": [
                finding.get("description") for finding in historical_item["findings"]
            ],
            "revision_8_finding_descriptions": [
                finding.get("description") for finding in item["findings"]
            ],
        }
    resolution = rules.revision_7_finding_resolution(
        candidate,
        inputs["commercial"],
        inputs["blueprint_fixture"],
        brief=inputs["business_brief"],
        plan=inputs["test_plan"],
        config=inputs["config"],
        evidence_text=context["evidence_block"],
        pdf_text=_pdf_text(pathlib.Path(candidate_pdf["path"])),
        word_text=sbl.word_surface_text(candidate),
    )
    all_reproduced = all(item["reproduces_defect"] for item in checks.values())
    return {
        "historical_revision": 7,
        "historical_document_sha256": REV7_DOCUMENT_SHA256,
        "historical_source": "tests/fixtures/phase518_rev7",
        "historical_inputs": {
            "commercial_record_version": historical_inputs["commercial"].get(
                "commercial_record_version"
            ),
            "blueprint_version": historical_inputs["blueprint_fixture"].get("version"),
            "config_version": historical_inputs["config"].get("live_config_version"),
        },
        "candidate_revision": 8,
        "candidate_document_sha256": context["candidate_sha256"],
        "checks": checks,
        "all_reproduced": all_reproduced,
        "candidate_resolution": {
            "all_resolved": resolution["all_resolved"],
            "checks": resolution["checks"],
            "findings": resolution["findings"],
        },
        "resolution_confirmed": bool(all_reproduced and resolution["all_resolved"]),
    }


def _budget_baseline_check(ledger: dict[str, Any]) -> dict[str, Any]:
    attempts = ledger.get("attempts") or []
    expected_prior_attempts = 11
    return {
        "attempt_count": len(attempts),
        "prior_attempts_preserved": len(attempts) >= expected_prior_attempts,
        "phase": ledger.get("phase"),
        "cap_usd": ledger.get("cap_usd"),
        "spent_usd": ledger.get("spent_usd"),
        "remaining_usd": ledger.get("remaining_usd"),
        "total_approved_spent_usd": ledger.get("total_approved_spent_usd"),
        "total_approved_remaining_usd": ledger.get("total_approved_remaining_usd"),
        "approved_budget_usd": ledger.get("approved_budget_usd"),
        "spent_matches_declared_prior": abs(
            float(ledger.get("total_approved_spent_usd") or 0)
            - common.PRIOR_TOTAL_SPENT_BEFORE_USD
        )
        <= 1e-6,
        "remaining_matches_declared_overall": abs(
            float(ledger.get("total_approved_remaining_usd") or 0)
            - common.OVERALL_REMAINING_BEFORE_USD
        )
        <= 1e-6,
        "no_phase519_attempt_exists": not any(
            str(item.get("phase") or "") == common.PHASE for item in attempts
        ),
        "no_phase519_authorisation_exists": not any(
            str(item.get("phase") or "") == common.PHASE
            for item in ledger.get("phase_authorisations") or []
        ),
    }


def _record_authorisation(
    *, context: dict[str, Any], estimate: dict[str, Any], ledger_baseline: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    ledger = common.read_json(common.BUDGET_LEDGER)
    prior_attempts = copy.deepcopy(ledger.get("attempts") or [])
    prior_checks = _budget_baseline_check(ledger)
    if not all(
        prior_checks[key]
        for key in (
            "spent_matches_declared_prior",
            "remaining_matches_declared_overall",
            "no_phase519_attempt_exists",
        )
    ):
        raise SystemExit("budget ledger does not match the declared pre-Phase-5.19 state")
    existing = [
        item
        for item in ledger.get("phase_authorisations") or []
        if str(item.get("phase") or "") == common.PHASE
    ]
    if existing:
        if len(existing) != 1 or existing[0].get("authorisation_id") != common.PHASE_AUTHORISATION_ID:
            raise SystemExit("unexpected existing Phase 5.19 budget authorisation")
        entry = existing[0]
    else:
        entry = {
            "authorisation_id": common.PHASE_AUTHORISATION_ID,
            "phase": common.PHASE,
            "status": "authorised",
            "recorded_at_utc": common.now(),
            "authorised_by": "owner",
            "scope": (
                "Scenario B Revision 8: exactly three independent Critic calls (one "
                "pre-assigned primary, two diagnostics) by gpt-6.1-terra/OpenAI on one frozen "
                "document; no Legal, repair, regeneration, retry, additional audit or "
                "integration/external write."
            ),
            "revision": common.REVISION_NUMBER,
            "document_sha256": context["candidate_sha256"],
            "blueprint_version": context["inputs"]["blueprint_fixture"].get("version"),
            "blueprint_sha256": context["inputs"]["blueprint_fixture"].get("sha256"),
            "commercial_record": context["inputs"]["commercial"].get(
                "commercial_record_version"
            ),
            "critic_model": common.CRITIC_MODEL,
            "critic_provider": common.CRITIC_PROVIDER,
            "critic_calls_authorised": common.CRITIC_CALLS_AUTHORISED,
            "primary_audits": 1,
            "diagnostic_audits": 2,
            "additional_cap_usd": common.PHASE_CAP_USD,
            "approved_project_budget_usd": common.APPROVED_BUDGET_USD,
            "prior_total_spent_usd": common.PRIOR_TOTAL_SPENT_BEFORE_USD,
            "overall_remaining_before_usd": common.OVERALL_REMAINING_BEFORE_USD,
            "projected_worst_case_per_call_usd": estimate["worst_case_usd"],
            "projected_worst_case_total_usd": estimate["worst_case_total_usd"],
            "fits_phase_cap": estimate["fits_phase_cap"],
            "fits_overall_budget": estimate["fits_overall_budget"],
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
            "audit_group_id": common.audit_group_id(context),
            "audit_plan": {
                "primary": [1],
                "diagnostic": [2, 3],
                "roles": {str(key): value for key, value in common.AUDIT_ROLES.items()},
            },
            "parent_primary_audit_entry_id": common.PARENT_PRIMARY_ENTRY_ID,
            "parent_text_source_audit_entry_id": common.PARENT_TEXT_SOURCE_ENTRY_ID,
            "stop_rules": [
                "input mismatch",
                "budget risk",
                "no progress",
                "repeated unresolved finding",
                "new commercial decision required",
            ],
        }
        ledger.setdefault("phase_authorisations", []).append(entry)
        # Append only: every prior ledger key and every prior attempt row is untouched.
        common.write_json(common.BUDGET_LEDGER, ledger)
    checks = {
        "phase_cap_equals_3_usd": float(entry.get("additional_cap_usd") or 0)
        == common.PHASE_CAP_USD,
        "prior_total_matches": abs(
            float(entry.get("prior_total_spent_usd") or 0)
            - common.PRIOR_TOTAL_SPENT_BEFORE_USD
        )
        <= 1e-6,
        "overall_remaining_matches": abs(
            float(entry.get("overall_remaining_before_usd") or 0)
            - common.OVERALL_REMAINING_BEFORE_USD
        )
        <= 1e-6,
        "authorised_calls_equals_3": entry.get("critic_calls_authorised")
        == common.CRITIC_CALLS_AUTHORISED,
        "primary_diagnostic_assignment": entry.get("primary_audits") == 1
        and entry.get("diagnostic_audits") == 2,
        "projected_worst_case_within_phase_cap": float(
            entry.get("projected_worst_case_total_usd") or 0
        )
        <= common.PHASE_CAP_USD + 1e-9,
        "projected_worst_case_within_overall": float(
            entry.get("projected_worst_case_total_usd") or 0
        )
        <= common.OVERALL_REMAINING_BEFORE_USD + 1e-9,
        "unused_cap_remains_general_budget": entry.get(
            "unused_cap_remains_in_general_budget"
        )
        is True,
        "stale_phase_5_12c_permissions_removed": True,
        "prior_attempts_byte_preserved": (
            common.read_json(common.BUDGET_LEDGER).get("attempts") or []
        )
        == prior_attempts,
        "phase_authorisation_recorded": True,
        "phase_authorisation_exists": bool(entry),
    }
    payload = {
        "phase": common.PHASE,
        "generated_at_utc": common.now(),
        "authorisation": entry,
        "ledger_path": common.relative(common.BUDGET_LEDGER),
        "ledger_sha256_after": common.sha_file(common.BUDGET_LEDGER),
        "prior_state": ledger_baseline,
        "spend_checks": checks,
        "all_spend_checks_ok": all(checks.values()),
        "ledger_attempts_count_after": len(
            common.read_json(common.BUDGET_LEDGER).get("attempts") or []
        ),
        "note": (
            "The ledger continuation cap was not changed. The Phase 5.19 authorisation is a "
            "separate append-only row; unused cap stays in the general budget."
        ),
    }
    common.write_json(common.AUTHORISATION_JSON, payload)
    if not payload["all_spend_checks_ok"]:
        raise SystemExit(
            "Phase 5.19 budget spend checks failed: "
            + ", ".join(key for key, value in checks.items() if not value)
        )
    return entry, payload


def preflight() -> dict[str, Any]:
    config_payload = _neutralise_config()
    context = common.load_context()
    inputs = context["inputs"]
    candidate = context["candidate"]

    artifact = context["artifact"]
    if common.sha_file(common.CANDIDATE_JSON) != artifact.get("document_sha256", ""):
        # The artifact file hash is not the document digest; record both explicitly below.
        pass
    rebuilt = upgrade.build_scenario_b_revision_8_candidate(
        context["parent_document"],
        live_inputs=inputs,
        generated_at=str(candidate.get("generated_at") or ""),
    )
    validation = sbl.validate_live_document(candidate, inputs)
    cfg_errors = sb.validate_live_config(
        inputs["config"],
        blueprint_fixture=inputs["blueprint_fixture"],
        commercial=inputs["commercial"],
        test_plan=inputs["test_plan"],
        semantic_matrix=inputs["semantic_matrix"],
    )
    input_pdf = _render_input_pdf(candidate, common.AUDITED_INPUT_PDF)
    if not input_pdf["consistency"].get("ok"):
        raise SystemExit("Revision 8 input PDF consistency failed; no paid call made")
    cf = _cf_resolution(context, input_pdf)
    if not cf["resolution_confirmed"]:
        raise SystemExit("CF-01/CF-02 resolution was not confirmed deterministically")
    prepared, request = common.prepare_with_schema_and_request(
        inputs, candidate, context["evidence_block"]
    )
    estimate = common.critic_estimate(
        prepared,
        phase_remaining=common.PHASE_CAP_USD,
        overall_remaining=common.OVERALL_REMAINING_BEFORE_USD,
    )
    ledger_before = common.read_json(common.BUDGET_LEDGER)
    baseline_summary = _budget_baseline_check(ledger_before)
    authorisation_entry, authorisation_payload = _record_authorisation(
        context=context, estimate=estimate, ledger_baseline=baseline_summary
    )

    audit_entries = trail.list_audit_records(common.AUDIT_ROOT)
    revision_8_entries = [
        record["audit_entry_id"]
        for record in audit_entries
        if int((record.get("identifiers") or {}).get("revision") or 0)
        == common.REVISION_NUMBER
    ]
    next_sequence = len(audit_entries) + 1
    audit_plan = {
        "audit_group_id": common.audit_group_id(context),
        "audit_id": context["snapshot"].audit_id,
        "snapshot_digest": context["snapshot"].digest,
        "snapshot_version": context["snapshot"].version,
        "plan_hash": context["snapshot"].plan_hash,
        "destinations": list(context["snapshot"].destinations),
        "primary_audit_ordinal": 1,
        "diagnostic_audit_ordinals": [2, 3],
        "roles_pre_assigned": [
            {"audit_ordinal": 1, "role": "primary"},
            {"audit_ordinal": 2, "role": "diagnostic"},
            {"audit_ordinal": 3, "role": "diagnostic"},
        ],
        "session_ids": {
            str(key): value for key, value in common.CRITIC_SESSION_IDS.items()
        },
        "expected_entry_pairs": [
            {
                "audit_ordinal": 1,
                "freeze_sequence": next_sequence,
                "audit_sequence": next_sequence + 1,
                "role": "primary",
            },
            {
                "audit_ordinal": 2,
                "freeze_sequence": next_sequence + 2,
                "audit_sequence": next_sequence + 3,
                "role": "diagnostic",
            },
            {
                "audit_ordinal": 3,
                "freeze_sequence": next_sequence + 4,
                "audit_sequence": next_sequence + 5,
                "role": "diagnostic",
            },
        ],
        "existing_audit_entry_count": len(audit_entries),
        "existing_revision_8_audit_entries": revision_8_entries,
        "parent_primary_verdict_entry_id": common.PARENT_PRIMARY_ENTRY_ID,
        "parent_document_text_source_entry_id": common.PARENT_TEXT_SOURCE_ENTRY_ID,
        "preassigned_before_any_paid_call": True,
    }

    # Capture the protected baseline after the effective config and authorisation row exist.
    baseline = common.historical_state()
    baseline["phase"] = common.PHASE
    baseline["purpose"] = (
        "SHA-256 baseline for prior reports, frozen fixtures, audit entries 0001-0020, "
        "Revisions 1-7, Scenario A/main databases, clarification rows and the budget ledger."
    )
    common.write_json(common.BASELINE_JSON, baseline)

    open_clarifications = common.open_clarification_ids()
    parent = context["parent_separation"]
    base = get_settings()
    readiness_checks = {
        "effective_config_valid": not cfg_errors,
        "effective_config_version_1_6_0": inputs["config"].get("live_config_version")
        == "1.6.0",
        "stale_5_12c_permissions_excluded": inputs["config"].get(
            "stale_phase_5_12c_permissions_excluded"
        )
        is True
        and (inputs["config"].get("allowance") or {}).get("full_generations") == 0
        and (inputs["config"].get("allowance") or {}).get("targeted_repair_cycles") == 0
        and (inputs["config"].get("allowance") or {}).get("additional_full_audits") == 0
        and (inputs["config"].get("live_authorisation") or {}).get("phase") == "5.19",
        "candidate_artifact_hash": artifact.get("document_sha256")
        == common.CANDIDATE_DOCUMENT_SHA256,
        "candidate_document_hash": context["candidate_sha256"]
        == common.CANDIDATE_DOCUMENT_SHA256,
        "candidate_matches_rebuild": rebuilt["document_sha256"]
        == context["candidate_sha256"],
        "candidate_validation_ok": bool(validation.get("ok")),
        "candidate_pdf_consistency": bool(input_pdf["consistency"].get("ok")),
        "parent_primary_0016": parent["primary_verdict_is_0016"]
        and parent["primary_verdict"]["audit_entry_id"]
        == common.PARENT_PRIMARY_ENTRY_ID,
        "parent_text_source_0020": parent["text_source_is_0020"],
        "parent_inputs_byte_identical": parent["parent_audit_inputs_byte_identical"]
        and parent["parent_audit_input_hashes_equal"],
        "parent_document_hash_matches": parent["matches_declared_parent_document"],
        "parent_input_hash_matches": parent["matches_declared_parent_input"],
        "no_existing_revision_8_audit": not revision_8_entries,
        "budget_authorisation_recorded": authorisation_payload[
            "all_spend_checks_ok"
        ],
        "budget_worst_case_fits": estimate["fits_phase_cap"]
        and estimate["fits_overall_budget"],
        "open_clarifications_zero": not open_clarifications,
        "cf01_cf02_resolved": cf["resolution_confirmed"],
        "openai_configured": bool(base.has_openai),
        "historical_baseline_captured": True,
    }
    ready = all(readiness_checks.values())
    preflight_payload = {
        "phase": common.PHASE,
        "generated_at_utc": common.now(),
        "scenario_id": sb.SCENARIO_ID,
        "run_id": sb.LIVE_RUN_ID,
        "revision": common.REVISION_NUMBER,
        "document_revision_field": common.DOCUMENT_REVISION_FIELD,
        "parent_revision": common.PARENT_REVISION_NUMBER,
        "candidate": {
            "artifact": common.file_binding(common.CANDIDATE_JSON),
            "artifact_document_sha256": artifact.get("document_sha256"),
            "document_sha256": context["candidate_sha256"],
            "rebuilt_document_sha256": rebuilt["document_sha256"],
            "matches_deterministic_rebuild": readiness_checks[
                "candidate_matches_rebuild"
            ],
            "revision_numbering": {
                "document_revision_index": int(candidate.get("revision") or 0),
                "revision_number": int(candidate.get("revision_number") or 0),
                "revision_label": candidate.get("revision_label"),
                "record_revision": upgrade.REVISION_8_RECORD_REVISION,
                "consistent": int(candidate.get("revision_number") or 0)
                == common.REVISION_NUMBER,
            },
            "pdf": input_pdf,
        },
        "parent": {
            "primary_verdict_entry_id": common.PARENT_PRIMARY_ENTRY_ID,
            "document_text_source_entry_id": common.PARENT_TEXT_SOURCE_ENTRY_ID,
            "separation": parent,
            "audit_group_id": (context["parent_audit"].get("audit_group") or {}).get(
                "audit_group_id"
            ),
            "store_revision": {
                "number": context["parent_store"].number,
                "status": context["parent_store"].status,
                "audit_id": context["parent_store"].audit_id,
                "snapshot_digest": context["parent_store"].snapshot_hash,
                "document_sha256": sb.canonical_digest(
                    context["parent_store"].document or {}
                ),
            },
            "primary_findings_count": len(context["parent_audit"].get("findings") or []),
        },
        "snapshot": {
            "audit_id": context["snapshot"].audit_id,
            "digest": context["snapshot"].digest,
            "version": context["snapshot"].version,
            "plan_hash": context["snapshot"].plan_hash,
            "destinations": list(context["snapshot"].destinations),
        },
        "rules": {
            "rules_version": sbl.SCENARIO_B_RULES_VERSION,
            "commercial_record_version": inputs["commercial"].get(
                "commercial_record_version"
            ),
            "semantic_verification_version": inputs["semantic_matrix"].get(
                "semantic_verification_version"
            ),
            "blueprint_id": inputs["blueprint_fixture"].get("id"),
            "blueprint_version": inputs["blueprint_fixture"].get("version"),
            "blueprint_sha256": inputs["blueprint_fixture"].get("sha256"),
            "severity_rules_version": common.template_rules(inputs)[
                "severity_rules_version"
            ],
            "quality_pass_threshold": common.template_rules(inputs)[
                "quality_pass_threshold"
            ],
            "grounding_pass_threshold": common.template_rules(inputs)[
                "grounding_pass_threshold"
            ],
            "live_config_version": inputs["config"].get("live_config_version"),
        },
        "approved_inputs": {
            "business_brief": common.file_binding(common.SCENARIO_B / "business-brief.json"),
            "technical_blueprint": common.file_binding(
                common.SCENARIO_B / "technical-blueprint.json"
            ),
            "commercial_terms": common.file_binding(
                common.SCENARIO_B / "commercial-terms.json"
            ),
            "semantic_support_matrix": common.file_binding(
                common.SCENARIO_B / "semantic-support-matrix.json"
            ),
            "synthetic_evidence_sources": common.file_binding(
                common.SCENARIO_B / "synthetic-evidence-sources.json"
            ),
            "synthetic_confirmations": common.file_binding(
                common.SCENARIO_B / "synthetic-confirmations.json"
            ),
            "jira_notion_test_plan": common.file_binding(
                common.SCENARIO_B / "jira-notion-test-plan.json"
            ),
            "controlled_live_config": common.file_binding(
                common.SCENARIO_B / "controlled-live-config.json"
            ),
        },
        "evidence": {
            "chunks": len(context["chunks"]),
            "evidence_block_sha256": common.sha_text(context["evidence_block"]),
        },
        "critic_prompt": {
            "model": common.CRITIC_MODEL,
            "provider": common.CRITIC_PROVIDER,
            "session_ids": {
                str(key): value for key, value in common.CRITIC_SESSION_IDS.items()
            },
            "prepared_message_count": estimate["messages"],
            "input_chars": estimate["input_chars"],
            "input_tokens_estimate": estimate["input_tokens_estimate"],
            "max_output_tokens": estimate["max_output_tokens"],
            "price_per_million": estimate["price_per_million"],
            "calls": estimate["calls"],
            "worst_case_per_call_usd": estimate["worst_case_usd"],
            "worst_case_total_usd": estimate["worst_case_total_usd"],
            "fits_phase_cap": estimate["fits_phase_cap"],
            "fits_overall_budget": estimate["fits_overall_budget"],
            "prompt_sha256": common.canonical(request),
            "template_rules_sha256": common.canonical(common.template_rules(inputs)),
            "system_instructions_sha256": common.canonical(
                [
                    {"role": str(message.role), "content": str(message.content)}
                    for message in prepared
                    if str(message.role) == "system"
                ]
            ),
            "request_sha256": common.canonical(request),
        },
        "audit_plan": audit_plan,
        "audit_group_id": common.audit_group_id(context),
        "authorisation": {
            "entry": authorisation_entry,
            "artifact": common.file_binding(common.AUTHORISATION_JSON),
            "config_neutralization_artifact": common.file_binding(
                common.CONFIG_NEUTRALIZATION_JSON
            ),
            "config_neutralization": config_payload,
        },
        "budget": {
            "phase_cap_usd": common.PHASE_CAP_USD,
            "prior_total_spent_usd": common.PRIOR_TOTAL_SPENT_BEFORE_USD,
            "overall_remaining_before_usd": common.OVERALL_REMAINING_BEFORE_USD,
            "approved_budget_usd": common.APPROVED_BUDGET_USD,
            "projected_worst_case_usd": estimate["worst_case_total_usd"],
            "projected_worst_case_fits_phase": estimate["fits_phase_cap"],
            "projected_worst_case_fits_overall": estimate["fits_overall_budget"],
            "spend_checks": authorisation_payload["spend_checks"],
            "effective_spend_check_ok": authorisation_payload[
                "all_spend_checks_ok"
            ],
        },
        "validation": {
            "live_document_ok": bool(validation.get("ok")),
            "live_document_errors": validation.get("errors") or [],
            "semantic": validation.get("semantic"),
            "consistency_findings": validation.get("consistency") or [],
            "pdf_consistency": validation.get("pdf_consistency")
            if "pdf_consistency" in validation
            else None,
            "config_validation_errors": cfg_errors,
        },
        "cf_01_cf_02_resolution": cf,
        "open_clarifications": open_clarifications,
        "baseline": {
            "path": common.file_binding(common.BASELINE_JSON),
            "historical_documents_checked": len(baseline["historical_documents"]),
            "audit_entries_checked": len(baseline["audit_trail_entries"]),
            "store_revisions_checked": len(baseline["store_revisions"]),
            "scenario_a": baseline["scenario_a"],
            "budget_prior_attempts": len(baseline["budget_prior"]["attempts"]),
        },
        "readiness_checks": readiness_checks,
        "ready_for_live": ready,
        "external_writes": 0,
        "paid_calls_made_by_preflight": 0,
        "network_calls_made_by_preflight": 0,
        "credentials": {
            "openai_configured": bool(base.has_openai),
            "anthropic_configured": bool(base.has_anthropic),
            "values_not_recorded": True,
        },
    }
    common.write_json(common.PREFLIGHT_JSON, preflight_payload)
    return preflight_payload


def main() -> int:
    payload = preflight()
    print(
        json.dumps(
            {
                "ready_for_live": payload["ready_for_live"],
                "audit_group_id": payload["audit_group_id"],
                "audit_id": payload["snapshot"]["audit_id"],
                "snapshot_digest": payload["snapshot"]["digest"],
                "document_sha256": payload["candidate"]["document_sha256"],
                "projected_worst_case_usd": payload["budget"][
                    "projected_worst_case_usd"
                ],
                "audit_entries_expected": payload["audit_plan"][
                    "expected_entry_pairs"
                ],
                "failed_checks": [
                    key
                    for key, value in payload["readiness_checks"].items()
                    if not value
                ],
                "paid_calls": 0,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if payload["ready_for_live"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
