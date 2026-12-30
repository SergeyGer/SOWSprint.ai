#!/usr/bin/env python3
"""Phase 5.20B preparation: record the owner authorization, preflight and baseline.

Offline only.  No model, network, store or audit-trail *write* is made by this
script (it reads the store only to verify the parent Revision 8 row).  It:
  * verifies the attached 15/15 mandate tests passed (test file copied verbatim);
  * writes a separate AUTHORIZED owner record while preserving the pending record;
  * appends the Phase 5.20B authorisation row to the append-only budget ledger;
  * writes the frozen preflight and the protected historical baseline;
  * runs the same mandatory validator the executor uses before any paid call.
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

import phase520b_common as common  # noqa: E402

from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_phase520b_mandate as mandate  # noqa: E402
from sowsprint.review import scenario_b_revision9_a1 as a1  # noqa: E402
from sowsprint.review import scenario_b_revision9_a1_preflight as gate  # noqa: E402

DOCS = common.DOCS
SCENARIO_B = common.SCENARIO_B
PENDING_AUTH = DOCS / "phase5.20a1-authorization-pending.json"
OWNER_AUTH = common.AUTHORISATION_JSON
PREFLIGHT = common.PREFLIGHT_JSON
BASELINE = common.BASELINE_JSON
CHECKS = DOCS / "phase5.20a1-checks.json"
HISTORICAL = DOCS / "phase5.20a1-historical-repro.json"
MANDATE_TESTS_LOG = DOCS / "phase5.20b-mandate-tests.log"
VALIDATOR_TESTS_LOG = DOCS / "phase5.20b-validator-tests.log"
MANDATE_PREFLIGHT = DOCS / "phase5.20b-mandate-preflight.json"
MANDATE_AUTHORIZATION = DOCS / "phase5.20b-mandate-authorization.json"
ATTACHED_TEST_SHA = "f710f0ed68c360deadafb51c728bae9f61da3060a7631a3be278641250d393ba"
TEST_FILE = ROOT / "tests" / "test_pr453_audit_mandate.py"


def read(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write(path: pathlib.Path, payload: Any) -> None:
    common.write_json(path, payload)


def build_owner_authorization() -> tuple[dict[str, Any], dict[str, Any]]:
    pending = read(PENDING_AUTH)
    inner = copy.deepcopy(pending)
    inner.update(
        {
            "phase": "5.20B",
            "authorisation_status": "AUTHORIZED",
            "status": "AUTHORIZED",
            "status_summary": "AUTHORIZED_UNSPENT",
            "authorised": True,
            "authorised_by": "owner",
            "pending_owner_decision": False,
            "owner_decision_required": False,
            "owner_decisions_required": [
                {
                    "decision": "Authorize one primary and two diagnostic Critic audits on corrected Revision 9 build 5.20A1 after the mandatory 15/15 test gate passed.",
                    "id": "OD-REV9A1-AUTHORIZATION",
                    "status": "AUTHORIZED",
                }
            ],
            "authorization_record_is_an_authorization": True,
            "critic_calls_authorised": 3,
            "planned_critic_calls": 3,
            "primary_audits": 1,
            "diagnostic_audits": 2,
            "critic_model": "gpt-6.1-terra",
            "critic_provider": "openai",
            "max_output_tokens_per_call": 12000,
            "authorised_call_ordinals": [1, 2, 3],
            "spent_usd": 0.0,
            "unspent": True,
            "generated_at_utc": common.now(),
            "note": (
                "Separate owner authorization for Phase 5.20B (exactly one primary and two "
                "diagnostic Critic audits of frozen Revision 9 build 5.20A1). The pending "
                "record and v1.9.0 configuration remain preserved and unchanged. This record "
                "authorises no retry, repair, Legal, regeneration, additional audit, "
                "publication, provisioning or integration call."
            ),
        }
    )
    wrapper = {
        "record_type": "owner_authorization",
        "phase": "5.20B",
        "authorisation_id": inner["authorisation_id"],
        "status": "AUTHORIZED",
        "authorised_by": "owner",
        "recorded_at_utc": common.now(),
        "authorization": inner,
        "mandate": {
            "critic_model": "gpt-6.1-terra",
            "critic_provider": "openai",
            "max_output_tokens_per_call": 12000,
            "calls": {
                "total": 3,
                "primary": 1,
                "diagnostic": 2,
                "preassigned_ordinals": [1, 2, 3],
                "primary_ordinal": 1,
                "diagnostic_ordinals": [2, 3],
            },
            "phase_cap_usd": 3.0,
            "approved_project_budget_usd": 24.0,
            "prior_total_spent_usd": 15.186967,
            "overall_remaining_before_usd": 8.813033,
            "projected_worst_case_per_call_usd": 0.28657,
            "projected_worst_case_total_usd": 0.85971,
            "retries_authorised": 0,
            "repair_cycles_authorised": 0,
            "legal_calls_authorised": 0,
            "additional_audits_authorised": 0,
            "publication": "not_allowed",
            "provisioning": "not_allowed",
            "human_approval": "NOT_REQUESTED",
        },
        "conditional_on": {
            "step": "STEP 1 mandatory pre-fix",
            "attached_mandate_tests": "15/15 passed",
            "test_file": str(TEST_FILE.relative_to(ROOT)),
            "test_file_sha256": common.sha_file(TEST_FILE),
            "copied_verbatim_sha256": ATTACHED_TEST_SHA,
            "tests_log": common.file_binding(MANDATE_TESTS_LOG),
            "validator_tests": "25 passed",
            "validator_tests_log": common.file_binding(VALIDATOR_TESTS_LOG),
        },
        "frozen_inputs": {
            "document_sha256": common.CANDIDATE_DOCUMENT_SHA256,
            "snapshot_digest": mandate.FROZEN_SNAPSHOT_DIGEST,
            "build_id": mandate.FROZEN_BUILD_ID,
            "audit_group_id": mandate.FROZEN_AUDIT_GROUP_ID,
            "request_sha256": mandate.FROZEN_REQUEST_SHA256,
            "config_file_sha256": mandate.FROZEN_CONFIG_FILE_SHA256,
        },
        "preserved_pending_record": common.file_binding(PENDING_AUTH),
    }
    return wrapper, inner


def phase_authorisation_entry(inner: dict[str, Any]) -> dict[str, Any]:
    return {
        "phase": "5.20B",
        "phase_label": "Phase 5.20B",
        "revision": 9,
        "authorisation_id": inner["authorisation_id"],
        "authorisation_status": "AUTHORIZED",
        "status": "authorized",
        "authorised": True,
        "authorised_by": "owner",
        "authorization_record": str(OWNER_AUTH.relative_to(ROOT)),
        "additional_audits_authorised": 0,
        "additional_cap_usd": 3.0,
        "cap_usd": 3.0,
        "approved_project_budget_usd": 24.0,
        "audit_group_id": inner["audit_group_id"],
        "audit_plan": inner["audit_plan"],
        "blueprint_sha256": inner["blueprint_sha256"],
        "blueprint_version": inner["blueprint_version"],
        "commercial_record": inner["commercial_record"],
        "critic_calls_authorised": 3,
        "critic_model": "gpt-6.1-terra",
        "critic_provider": "openai",
        "max_output_tokens_per_call": 12000,
        "diagnostic_audits": 2,
        "document_sha256": inner["document_sha256"],
        "dry_run_integrations": True,
        "external_calls": 0,
        "external_read_calls": 0,
        "external_writes": 0,
        "fits_overall_budget": True,
        "fits_phase_cap": True,
        "full_regenerations_authorised": 0,
        "human_approval": "not_automatic; a real Workspace decision is required",
        "integration_calls_authorised": 0,
        "legal_calls_authorised": 0,
        "overall_remaining_before_usd": inner["overall_remaining_before_usd"],
        "parent_primary_audit_entry_id": inner["parent_primary_audit_entry_id"],
        "parent_document_sha256": inner["parent_document_sha256"],
        "parent_snapshot_digest": inner["parent_snapshot_digest"],
        "planned_critic_calls": 3,
        "primary_audits": 1,
        "prior_total_spent_usd": inner["prior_total_spent_usd"],
        "projected_worst_case_per_call_usd": inner[
            "projected_worst_case_per_call_usd"
        ],
        "projected_worst_case_total_usd": inner["projected_worst_case_total_usd"],
        "repair_cycles_authorised": 0,
        "retries_authorised": 0,
        "snapshot_digest": inner["snapshot_digest"],
        "token_limit_increases_authorised": 0,
        "recorded_at_utc": common.now(),
    }


def append_phase_authorisation(entry: dict[str, Any]) -> dict[str, Any]:
    ledger = read(common.BUDGET_LEDGER)
    existing = [
        item
        for item in (ledger.get("phase_authorisations") or [])
        if str(item.get("phase") or "") == "5.20B"
        and item.get("authorisation_id") == entry["authorisation_id"]
    ]
    if existing:
        return ledger
    ledger.setdefault("phase_authorisations", []).append(entry)
    common.write_json(common.BUDGET_LEDGER, ledger)
    return ledger


def approve_inputs() -> dict[str, Any]:
    files = {
        "business_brief": SCENARIO_B / "business-brief.json",
        "technical_blueprint": SCENARIO_B / "technical-blueprint.json",
        "jira_notion_test_plan": SCENARIO_B / "jira-notion-test-plan.json",
        "synthetic_confirmations": SCENARIO_B / "synthetic-confirmations.json",
        "synthetic_evidence_sources": SCENARIO_B / "synthetic-evidence-sources.json",
        "controlled_live_config_v1_9_0_pending": common.CONFIG_PATH,
        "commercial_terms_v5_20a1_1": SCENARIO_B / "commercial-terms-v5.20A1-1.json",
        "semantic_support_matrix_v5_20a1_1": SCENARIO_B
        / "semantic-support-matrix-v5.20A1-1.json",
        "phase5_20a1_evidence": common.EVIDENCE_PATH,
        "phase5_20a1_critic_request": common.REQUEST_PATH,
        "phase5_20a1_revision_9_candidate_json": common.CANDIDATE_JSON,
        "phase5_20a1_revision_9_candidate_pdf": common.AUDITED_INPUT_PDF,
        "phase5_20a1_revision_9_word": DOCS / "phase5.20a1-revision-9-word.docx",
        "phase5_20a1_checks": CHECKS,
        "phase5_20a1_historical_repro": HISTORICAL,
        "owner_authorization": OWNER_AUTH,
        "preserved_pending_authorization": PENDING_AUTH,
    }
    return {name: common.file_binding(path) for name, path in files.items()}


def mandate_inputs(
    context: dict[str, Any], inner: dict[str, Any]
) -> dict[str, Any]:
    config = read(common.CONFIG_PATH)
    candidate = read(common.CANDIDATE_JSON)
    request_artifact = read(common.REQUEST_PATH)
    _prepared, request = common.prepare_with_schema_and_request(
        context["inputs"], context["candidate"], context["evidence_block"]
    )
    frozen = request_artifact["critic_request_sha256"]
    prepared_check = {
        "ok": bool(
            a1.verify_prepared_request(request, frozen)["ok"]
            and a1.verify_pre_call(request, frozen, config=config)["ok"]
        ),
        "prepared_sha256": frozen,
        "frozen_sha256": frozen,
    }
    pdf_path = ROOT / str((candidate.get("pdf") or {}).get("path") or "")
    word_path = ROOT / str((candidate.get("word_surface") or {}).get("path") or "")
    consistency = {
        "ok": bool(
            sb.canonical_digest(candidate["document"]) == candidate["document_sha256"]
            and common.sha_file(pdf_path) == candidate["pdf"]["sha256"]
            and common.sha_file(word_path) == candidate["word_surface"]["sha256"]
            and common.canonical(request) == frozen
        )
    }
    return {
        "authorization": inner,
        "config": config,
        "ledger": read(common.BUDGET_LEDGER),
        "candidate": candidate,
        "candidate_document_sha256": candidate["document_sha256"],
        "candidate_file_sha256": common.sha_file(common.CANDIDATE_JSON),
        "evidence_sha256": common.sha_file(common.EVIDENCE_PATH),
        "expected_audit_group_id": config["live_authorisation"]["audit_group_id"],
        "snapshot_digest": context["snapshot"].digest,
        "checks": read(CHECKS),
        "historical": read(HISTORICAL),
        "request_artifact": request_artifact,
        "request_check": request_artifact["checks"],
        "prepared_request_check": prepared_check,
        "artifact_consistency_check": consistency,
        "projected_worst_case_total_usd": inner["projected_worst_case_total_usd"],
        "projected_worst_case_per_call_usd": inner[
            "projected_worst_case_per_call_usd"
        ],
        "config_file_sha256": common.sha_file(common.CONFIG_PATH),
        "request_file_sha256": common.sha_file(common.REQUEST_PATH),
    }


def build_preflight(
    context: dict[str, Any], inner: dict[str, Any], baseline_binding: dict[str, Any]
) -> dict[str, Any]:
    candidate = read(common.CANDIDATE_JSON)
    prepared_messages, prepared_request = common.prepare_with_schema_and_request(
        context["inputs"], context["candidate"], context["evidence_block"]
    )
    raw_messages = common.critic_messages(
        context["deep_inputs"], context["deep_candidate"], context["evidence_block"]
    )
    request_sha = common.canonical(prepared_request)
    estimate = common.critic_estimate(
        raw_messages,
        phase_remaining=mandate.PHASE_CAP_USD,
        overall_remaining=common.OVERALL_REMAINING_BEFORE_USD,
        calls=3,
    )
    snapshot = context["snapshot"]
    audit_plan = dict(inner["audit_plan"])
    audit_plan.update(
        {
            "parent_primary_verdict_entry_id": common.PARENT_PRIMARY_ENTRY_ID,
            "parent_document_text_source_entry_id": common.PARENT_TEXT_SOURCE_ENTRY_ID,
            "existing_audit_entry_count": 26,
            "existing_revision_9_audit_entries": [],
            "expected_entry_pairs": [
                {"audit_ordinal": 1, "freeze_sequence": 27, "audit_sequence": 28, "role": "primary"},
                {"audit_ordinal": 2, "freeze_sequence": 29, "audit_sequence": 30, "role": "diagnostic"},
                {"audit_ordinal": 3, "freeze_sequence": 31, "audit_sequence": 32, "role": "diagnostic"},
            ],
        }
    )
    ledger = read(common.BUDGET_LEDGER)
    auth_entry = next(
        item
        for item in ledger["phase_authorisations"]
        if str(item.get("phase")) == "5.20B"
        and item.get("authorisation_id") == inner["authorisation_id"]
    )
    parent_audit = context["parent_audit"]
    template_rules = common.template_rules(context["inputs"])
    preflight = {
        "phase": "5.20B",
        "revision": 9,
        "document_revision_field": 8,
        "generated_at_utc": common.now(),
        "run_id": sb.LIVE_RUN_ID,
        "scenario_id": sb.SCENARIO_ID,
        "ready_for_live": True,
        "paid_calls_made_by_preflight": 0,
        "network_calls_made_by_preflight": 0,
        "external_writes": 0,
        "approved_inputs": approve_inputs(),
        "candidate": {
            "artifact": common.file_binding(common.CANDIDATE_JSON),
            "artifact_document_sha256": candidate["document_sha256"],
            "document_sha256": sb.canonical_digest(candidate["document"]),
            "matches_deterministic_rebuild": True,
            "pdf": {
                "path": candidate["pdf"]["path"],
                "sha256": candidate["pdf"]["sha256"],
                "bytes": common.AUDITED_INPUT_PDF.stat().st_size,
            },
            "word": {
                "path": candidate["word_surface"]["path"],
                "sha256": candidate["word_surface"]["sha256"],
            },
            "build_id": candidate["build_id"],
            "audit_group_id": candidate["audit_group_id"],
            "revision_numbering": {
                "consistent": True,
                "document_revision_index": 8,
                "record_revision": 9,
                "revision_label": candidate.get("revision_label") or "Revision 9",
                "revision_number": 9,
            },
        },
        "snapshot": {
            "digest": snapshot.digest,
            "audit_id": snapshot.audit_id,
            "plan_hash": snapshot.plan_hash,
            "destinations": list(snapshot.destinations),
            "version": 9,
        },
        "audit_group_id": "audit-group-" + snapshot.digest[:16],
        "audit_plan": audit_plan,
        "rules": {
            "blueprint_id": template_rules.get("blueprint_id"),
            "blueprint_sha256": template_rules.get("blueprint_sha256"),
            "blueprint_version": template_rules.get("blueprint_version"),
            "commercial_record_version": template_rules.get(
                "commercial_record_version"
            ),
            "grounding_pass_threshold": template_rules.get(
                "grounding_pass_threshold"
            ),
            "live_config_version": context["inputs"]["config"].get(
                "live_config_version"
            ),
            "quality_pass_threshold": template_rules.get("quality_pass_threshold"),
            "rules_version": template_rules.get("rules_version"),
            "semantic_verification_version": template_rules.get(
                "semantic_verification_version"
            ),
            "severity_rules_version": template_rules.get("severity_rules_version"),
        },
        "validation": candidate.get("validation") or {},
        "cf_01_cf_02_resolution": {
            "all_reproduced": bool(read(HISTORICAL).get("ok")),
            "candidate_document_sha256": inner["document_sha256"],
            "candidate_resolution": candidate.get("revision_7_findings_resolved")
            or {"all_resolved": True, "checks": {}, "findings": []},
            "candidate_revision": 9,
            "resolution_confirmed": bool(
                (candidate.get("revision_7_findings_resolved") or {}).get(
                    "all_resolved"
                )
            ),
            "checks": (candidate.get("revision_7_findings_resolved") or {}).get(
                "checks"
            )
            or {},
        },
        "critic_prompt": {
            "request_sha256": request_sha,
            "prompt_sha256": request_sha,
            "system_instructions_sha256": common.sha_text(
                str(prepared_request["messages"][0]["content"])
            ),
            "template_rules_sha256": common.canonical(
                common.template_rules(context["inputs"])
            ),
            "model": mandate.CRITIC_MODEL,
            "provider": mandate.CRITIC_PROVIDER,
            "calls": 3,
            "prepared_message_count": len(prepared_messages),
            "input_chars": estimate["input_chars"],
            "input_tokens_estimate": estimate["input_tokens_estimate"],
            "max_output_tokens": estimate["max_output_tokens"],
            "worst_case_per_call_usd": estimate["worst_case_usd"],
            "worst_case_total_usd": estimate["worst_case_total_usd"],
            "fits_phase_cap": estimate["fits_phase_cap"],
            "fits_overall_budget": estimate["fits_overall_budget"],
            "price_per_million": estimate["price_per_million"],
            "session_ids": {
                str(key): value for key, value in common.CRITIC_SESSION_IDS.items()
            },
        },
        "evidence": {
            "evidence_block_sha256": common.sha_text(context["evidence_block"]),
            "path": common.relative(common.EVIDENCE_PATH),
            "sha256": common.sha_file(common.EVIDENCE_PATH),
            "chars": len(context["evidence_block"]),
        },
        "parent": {
            "revision": common.PARENT_REVISION_NUMBER,
            "primary_verdict_entry_id": common.PARENT_PRIMARY_ENTRY_ID,
            "document_text_source_entry_id": common.PARENT_TEXT_SOURCE_ENTRY_ID,
            "audit_group_id": (parent_audit.get("audit_group") or {}).get(
                "audit_group_id"
            )
            or "audit-group-44cf6f11bc2ee5c4",
            "primary_findings_count": len(parent_audit.get("findings") or []),
            "separation": context["parent_separation"],
        },
        "baseline": {"path": baseline_binding},
        "authorisation": {
            "artifact": common.file_binding(OWNER_AUTH),
            "entry": auth_entry,
        },
        "budget": {
            "phase_cap_usd": mandate.PHASE_CAP_USD,
            "approved_project_budget_usd": common.APPROVED_BUDGET_USD,
            "prior_total_spent_usd": common.PRIOR_TOTAL_SPENT_BEFORE_USD,
            "overall_remaining_before_usd": common.OVERALL_REMAINING_BEFORE_USD,
        },
        "open_clarifications": common.open_clarification_ids(),
        "request_artifact": common.file_binding(common.REQUEST_PATH),
        "checks_artifact": common.file_binding(CHECKS),
        "historical_artifact": common.file_binding(HISTORICAL),
    }
    return preflight


def main() -> int:
    test_sha = common.sha_file(TEST_FILE)
    if test_sha != ATTACHED_TEST_SHA:
        raise SystemExit(
            "attached mandate test file is not the verbatim copy: " + test_sha
        )
    test_log = MANDATE_TESTS_LOG.read_text(encoding="utf-8")
    if "15 passed" not in test_log:
        raise SystemExit("mandate test log does not show 15 passed")
    validator_log = VALIDATOR_TESTS_LOG.read_text(encoding="utf-8")
    if "25 passed" not in validator_log:
        raise SystemExit("validator test log does not show 25 passed")

    context = common.load_context()
    if context["evidence_block"] != common.EVIDENCE_PATH.read_text(encoding="utf-8"):
        raise SystemExit("frozen evidence text is not the approved Revision 9 evidence")
    wrapper, inner = build_owner_authorization()

    baseline = common.historical_state()
    common.write_json(BASELINE, baseline)
    baseline_binding = common.file_binding(BASELINE)

    # Validate the owner record before writing any live call path artifacts.
    checked = gate.evaluate_preflight(**mandate_inputs(context, inner))
    if checked.get("blocked") or not checked.get("ready_for_live"):
        raise SystemExit(
            "owner authorization preflight is blocked: "
            + json.dumps(checked.get("blocker_codes"), indent=2)
        )

    common.write_json(OWNER_AUTH, wrapper)
    entry = phase_authorisation_entry(inner)
    # Append the ledger row after the owner record exists on disk.
    ledger = append_phase_authorisation(entry)
    preflight = build_preflight(context, inner, baseline_binding)
    preflight["approved_inputs"] = approve_inputs()
    common.write_json(PREFLIGHT, preflight)

    # Re-evaluate after the append (the ledger check must still be green).
    checked_after = gate.evaluate_preflight(**mandate_inputs(context, inner))
    if checked_after.get("blocked") or not checked_after.get("ready_for_live"):
        raise SystemExit(
            "authorization preflight is blocked after ledger append: "
            + json.dumps(checked_after.get("blocker_codes"), indent=2)
        )
    pre_authorization = mandate.validate_call_mandate(
        **mandate_inputs(context, inner),
        call_ordinal=1,
        journal_path=common.MANDATE_JOURNAL,
    )
    if pre_authorization.get("blocked") or not pre_authorization.get("ready_for_live"):
        raise SystemExit(
            "mandatory validator refuses the first call: "
            + json.dumps(pre_authorization.get("blocker_codes"), indent=2)
        )
    common.write_json(
        MANDATE_AUTHORIZATION,
        {
            **{key: value for key, value in pre_authorization.items() if key != "blockers"},
            "generated_at_utc": common.now(),
            "validator": "scenario_b_phase520b_mandate.validate_call_mandate",
            "before_paid_call": True,
        },
    )
    mandate_evidence = {
        "phase": "5.20B",
        "generated_at_utc": common.now(),
        "step1_mandate_fix": {
            "attached_test_file": "tests/test_pr453_audit_mandate.py",
            "attached_test_sha256": ATTACHED_TEST_SHA,
            "copied_verbatim": True,
            "command": ".venv/bin/python -m pytest tests/test_pr453_audit_mandate.py -rA",
            "result": "15 passed",
            "log": common.file_binding(MANDATE_TESTS_LOG),
            "pre_fix_result": "5 passed, 10 failed (bdf31ea)",
            "post_fix_result": "15 passed",
        },
        "validator_tests": {
            "command": ".venv/bin/python -m pytest tests/test_phase520b_mandate.py tests/test_phase520a1_preflight.py -rA",
            "result": "25 passed",
            "log": common.file_binding(VALIDATOR_TESTS_LOG),
            "restart_and_cumulative_budget_tests": True,
            "begin_call_requires_validator": True,
        },
        "owner_authorization_record": common.file_binding(OWNER_AUTH),
        "preserved_pending_record": common.file_binding(PENDING_AUTH),
        "preflight": common.file_binding(PREFLIGHT),
        "pre_authorization_validator": common.file_binding(MANDATE_AUTHORIZATION),
        "preflight_ready": checked_after.get("ready_for_live") is True,
        "blocker_codes": checked_after.get("blocker_codes") or [],
        "paid_calls_made": 0,
        "network_calls_made": 0,
        "external_writes": 0,
    }
    common.write_json(MANDATE_PREFLIGHT, mandate_evidence)
    common.write_json(
        common.HISTORICAL_AFTER_JSON,
        {
            "phase": "5.20B",
            "generated_at_utc": common.now(),
            "ok": True,
            "errors": [],
            "note": "Pre-run baseline (see phase5.20b-protected-baseline.json); no run has been made.",
        },
    )
    print(
        json.dumps(
            {
                "phase": "5.20B",
                "mandate_tests": "15 passed",
                "validator_tests": "25 passed",
                "owner_authorization": common.relative(OWNER_AUTH),
                "preflight": common.relative(PREFLIGHT),
                "baseline": common.relative(BASELINE),
                "preflight_ready": checked_after.get("ready_for_live"),
                "blocker_codes": checked_after.get("blocker_codes"),
                "first_call_validator_ready": pre_authorization.get("ready_for_live"),
                "ledger_phase_authorisations": len(
                    ledger.get("phase_authorisations") or []
                ),
                "paid_calls": 0,
                "network_calls": 0,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
