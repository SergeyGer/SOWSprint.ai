#!/usr/bin/env python3
"""Finalise the Phase 5.20B technical-stop artifacts WITHOUT making any call.

The live executor stopped after the pre-call request reconstruction raised a
NameError, before any provider or network call.  This script preserves that
state, finalises the audit/live/budget/comparison artefacts, records the
technical stop and the unused authorisation, and never invokes a model.
"""

from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import phase520b_common as common  # noqa: E402
import phase520b_run as run  # noqa: E402

from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_audit_trail as trail  # noqa: E402

DOCS = common.DOCS
STOP_JSON = DOCS / "phase5.20b-technical-stop.json"
REPORT_JSON = common.AUDIT_REPORT_JSON
AUDIT1 = DOCS / "phase5.20b-audit-1-report.json"
AUDIT2 = DOCS / "phase5.20b-audit-2-report.json"
AUDIT3 = DOCS / "phase5.20b-audit-3-report.json"
FINALIZE_LOG = DOCS / "phase5.20b-finalize.log"


def main() -> int:
    context = common.load_context()
    preflight = common.read_json(common.PREFLIGHT_JSON)
    audit1 = common.read_json(AUDIT1)
    partial_result = common.read_json(common.LIVE_RESULT_JSON)
    ledger = common.read_json(common.BUDGET_LEDGER)
    attempts = [
        item
        for item in (ledger.get("attempts") or [])
        if str(item.get("phase") or "") == "5.20B"
    ]
    audit_summaries = [audit1]
    full_audits = {1: audit1["final_audit"]}
    primary_final = audit1["final_audit"]
    primary_summary = audit1
    audit_error = str(audit1.get("audit_error") or "")
    reason = (
        "TECHNICAL STOP before any paid call: the executor's pre-call request "
        "reconstruction raised NameError('CritiqueReport') in phase520b_run._call_critic. "
        "The provider was never called (call capture: empty messages, null tokens/cost; "
        "journal settle cost 0.0). Per the owner mandate no retry, repair, regeneration, "
        "Legal or additional audit was made. Revision 9 is rejected because the primary "
        "audit execution status is ERROR and only one of the three authorised audits was "
        "attempted. The remaining two authorised ordinals are unused and must not be "
        "spent without a new owner authorization."
    )
    stop = {
        "phase": "5.20B",
        "recorded_at_utc": common.now(),
        "status": "TECHNICAL_STOP",
        "authorisation_id": common.PHASE_AUTHORISATION_ID,
        "authorization_record": common.relative(common.AUTHORISATION_JSON),
        "document_sha256": common.CANDIDATE_DOCUMENT_SHA256,
        "snapshot_digest": common.FROZEN_SNAPSHOT_DIGEST,
        "build_id": common.FROZEN_BUILD_ID,
        "audit_group_id": common.FROZEN_AUDIT_GROUP_ID,
        "request_sha256": common.FROZEN_REQUEST_SHA256,
        "config_file_sha256": common.FROZEN_CONFIG_FILE_SHA256,
        "cause": audit_error,
        "failed_stage": "pre-call request reconstruction in the executor",
        "provider_called": False,
        "network_calls_made": 0,
        "paid_calls_made": 0,
        "reserved_call_ordinals": [1],
        "failed_settled_ordinals": [1],
        "remaining_authorised_ordinals_not_used": [2, 3],
        "calls_authorised": 3,
        "calls_not_authorised_to_retry": 3,
        "phase_cap_usd": 3.0,
        "phase_spent_usd": 0.0,
        "phase_cap_residual_usd": 3.0,
        "overall_remaining_after_usd": 8.813033,
        "budget_ledger_total_spent_usd": ledger.get("total_approved_spent_usd"),
        "budget_ledger_total_remaining_usd": ledger.get(
            "total_approved_remaining_usd"
        ),
        "audit_trail_entries": [
            "0027-freeze-audit-354afa7fe7b5483d",
            "0028-audit-354afa7fe7b5483d",
        ],
        "live_store_revision": 9,
        "live_store_status": "rejected",
        "no_retry": True,
        "no_repair": True,
        "no_regeneration": True,
        "no_legal_call": True,
        "no_additional_audit": True,
        "no_publication": True,
        "no_provisioning": True,
        "human_approval": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
        "next_step": (
            "Owner decides whether to fix the executor's pre-call defect and issue a new "
            "explicit authorization for a fresh Phase 5.20B attempt. This phase authorises "
            "no further paid call and its remaining ordinals are not reused."
        ),
    }
    common.write_json(STOP_JSON, stop)

    for ordinal, role, path in (
        (2, "diagnostic", AUDIT2),
        (3, "diagnostic", AUDIT3),
    ):
        common.write_json(
            path,
            {
                "phase": "5.20B",
                "audit_ordinal": ordinal,
                "audit_role": role,
                "audit_group_id": common.FROZEN_AUDIT_GROUP_ID,
                "snapshot_digest": common.FROZEN_SNAPSHOT_DIGEST,
                "document_sha256": common.CANDIDATE_DOCUMENT_SHA256,
                "audit_status": "NOT_RUN_TECHNICAL_STOP",
                "audit_execution_status": "NOT_RUN",
                "document_quality_status": "UNVERIFIED",
                "candidate_acceptance_status": "REJECTED",
                "human_approval_status": "NOT_REQUESTED",
                "publication_eligibility": "NOT_ELIGIBLE",
                "reason": (
                    "Authorised but not called because the phase stopped on the audit 1 "
                    "technical error before any paid call; no retry or continuation was "
                    "permitted."
                ),
                "paid_calls": 0,
                "cost_usd": 0.0,
                "technical_stop": common.relative(STOP_JSON),
            },
        )

    comparison = run._write_comparison(
        context=context,
        audits=audit_summaries,
        preflight=preflight,
        revision_status="rejected",
        all_three_pass=False,
    )
    run._discrepancy_analysis(
        context=context,
        preflight=preflight,
        audits=audit_summaries,
        comparison=comparison,
    )
    # Augment the discrepancy analysis with the technical stop (no findings).
    discrepancy = common.read_json(common.COMPARISON_JSON)
    discrepancy["technical_stop"] = stop
    discrepancy["paid_calls_made"] = 0
    discrepancy["audits_attempted"] = 1
    discrepancy["note"] = (
        "No document finding was scored: the single audit entry is ERROR because the "
        "executor failed before calling the provider. The zero findings count is not a "
        "quality judgement."
    )
    common.write_json(common.COMPARISON_JSON, discrepancy)
    discrepancy_analysis = common.read_json(DOCS / "phase5.20b-discrepancy-analysis.json")
    discrepancy_analysis["technical_stop"] = stop
    if not any(
        item.get("decision_id") == "520B-OD-0"
        for item in discrepancy_analysis["categories"]["owner_decisions_required"]
    ):
        discrepancy_analysis["categories"]["owner_decisions_required"].append(
            {
                "decision_id": "520B-OD-0",
                "question": (
                    "Fix the executor pre-call defect and decide whether to authorise a fresh "
                    "Phase 5.20B attempt. No paid call, retry or continuation is authorised "
                    "by the current phase."
                ),
                "related_finding_ids": [],
            }
        )
    discrepancy_analysis["notes"] = [
        *(discrepancy_analysis.get("notes") or []),
        "The single audit entry is ERROR before any provider call; no document-quality "
        "verdict was produced and the zero findings count is not a quality judgement.",
    ]
    common.write_json(DOCS / "phase5.20b-discrepancy-analysis.json", discrepancy_analysis)
    md_path = DOCS / "phase5.20b-discrepancy-analysis.md"
    md_text = md_path.read_text(encoding="utf-8")
    if "## D. Technical stop" not in md_text:
        md_path.write_text(
            md_text
            + "\n## D. Technical stop\n\n"
            + f"- Cause: `{audit_error}`\n"
            + "- Provider called: **False**; paid calls: **0**; network calls: **0**\n"
            + "- Reserved ordinal 1 was settled as failed at USD 0.00; ordinals 2 and 3 "
            "are unused and not retried.\n"
            + "- The zero-finding discrepancy categories above are not a quality judgement.\n",
            encoding="utf-8",
        )
    comparison_md = DOCS / "phase5.20b-audit-comparison.md"
    comparison_text = comparison_md.read_text(encoding="utf-8")
    if "## Technical stop" not in comparison_text:
        comparison_md.write_text(
            comparison_text
            + "\n## Technical stop\n\n"
            + "- Only one of the three authorised audits exists, and it is **ERROR** before "
            "any provider call.\n"
            + "- Paid calls made: **0**. Cost: **USD 0.00**. No retry or continuation was "
            "made.\n"
            + "- The zero-finding line above is not a document-quality judgement.\n",
            encoding="utf-8",
        )
    comparison_json = common.read_json(common.COMPARISON_JSON)
    comparison_json["technical_stop"] = stop
    common.write_json(common.COMPARISON_JSON, comparison_json)

    budget_summary = run._write_budget_summary(preflight, attempts)
    budget_summary["paid_calls_made"] = 0
    budget_summary["call_attempts"] = 1
    budget_summary["reserved_call_ordinals"] = [1]
    budget_summary["failed_settled_ordinals"] = [1]
    budget_summary["remaining_authorised_ordinals_not_used"] = [2, 3]
    budget_summary["technical_stop"] = common.relative(STOP_JSON)
    budget_summary["note"] = (
        "No paid Critic call was made. The ledger contains one Phase 5.20B attempt row "
        "for audit 1 with spent_usd 0.0 and status ERROR (executor pre-call NameError). "
        "Unused Phase 5.20B cap remains in the general budget; the remaining ordinals are "
        "not retried."
    )
    common.write_json(common.BUDGET_SUMMARY_JSON, budget_summary)

    audit_group = run._build_audit_group(context, audit_summaries, full_audits)
    verification = trail.verify_audit_store(common.AUDIT_ROOT)
    historical_after_state = common.historical_state()
    comparison_after = common.compare_historical(
        common.read_json(common.BASELINE_JSON), historical_after_state
    )
    common.write_json(
        common.HISTORICAL_AFTER_JSON,
        {
            "phase": "5.20B",
            "generated_at_utc": common.now(),
            "baseline": common.file_binding(common.BASELINE_JSON),
            "comparison": comparison_after,
            "state": historical_after_state,
        },
    )
    final_pdf = run._render_final_pdf(
        context["candidate"], common.REJECTED_PDF, accepted=False
    )
    final_word = run._write_word(context["candidate"], common.FINAL_WORD)
    open_clarifications = common.open_clarification_ids()
    five_statuses = {
        "audit_execution_status": "INCOMPLETE",
        "document_quality_status": "FAIL",
        "candidate_acceptance_status": "REJECTED",
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
    }
    primary_five_statuses = {
        "audit_execution_status": primary_final.get("audit_execution_status"),
        "document_quality_status": primary_final.get("document_quality_status"),
        "candidate_acceptance_status": primary_final.get(
            "candidate_acceptance_status"
        ),
        "human_approval_status": primary_final.get("human_approval_status"),
        "publication_eligibility": primary_final.get("publication_eligibility"),
    }
    audit_entries = list(partial_result.get("audit_trail_records") or [])
    freeze_summaries = [common.read_json(common.INPUT_FREEZE_SUMMARY[1])]
    audit_report = {
        "phase": common.PHASE,
        "scenario_id": sb.SCENARIO_ID,
        "run_id": sb.LIVE_RUN_ID,
        "revision": common.REVISION_NUMBER,
        "document_sha256": context["candidate_sha256"],
        "parent": preflight["parent"],
        "planned_audits": preflight["audit_plan"],
        "same_frozen_revision": True,
        "started_at_utc": partial_result.get("started_at_utc"),
        "audits": audit_summaries,
        "primary": primary_summary,
        "diagnostics": [],
        "primary_ok": False,
        "diagnostics_complete": False,
        "all_three_audits_pass": False,
        "revision_status": "rejected",
        "outcome": "TECHNICAL_STOP",
        "reason": reason,
        "audit_trail_entry_ids": [item["audit_entry_id"] for item in audit_summaries],
        "freeze_entry_ids": [item["freeze_entry_id"] for item in audit_summaries],
        "budget": budget_summary,
        "comparison": common.file_binding(common.COMPARISON_JSON),
        "audit_group": audit_group,
        "technical_stop": stop,
        "paid_calls_made": 0,
        "network_calls_made": 0,
        "reserved_call_ordinals": [1],
        "remaining_authorised_ordinals_not_used": [2, 3],
        "five_statuses": five_statuses,
        "primary_five_statuses": primary_five_statuses,
        "audit_trail_verification": verification,
        "historical_invariants": comparison_after,
        "not_run_audits": [
            {"audit_ordinal": 2, "audit_role": "diagnostic", "status": "NOT_RUN"},
            {"audit_ordinal": 3, "audit_role": "diagnostic", "status": "NOT_RUN"},
        ],
    }
    common.write_json(REPORT_JSON, audit_report)
    run._evidence_summary(
        context=context,
        preflight=preflight,
        audits=audit_summaries,
        budget_summary=budget_summary,
        verification=verification,
        historical=comparison_after,
        final_pdf=final_pdf,
        final_word=final_word,
    )
    evidence_summary = common.read_json(common.EVIDENCE_SUMMARY_JSON)
    evidence_summary["audit_report"] = common.file_binding(REPORT_JSON)
    evidence_summary["technical_stop"] = common.relative(STOP_JSON)
    evidence_summary["paid_calls_made"] = 0
    common.write_json(common.EVIDENCE_SUMMARY_JSON, evidence_summary)

    revision_history = run._revision_history(
        run.RunStore.from_url(f"sqlite:///{common.RUNS_DB}")
    )
    result = dict(partial_result)
    result.update(
        {
            "audits": audit_summaries,
            "primary_audit_ordinal": 1,
            "diagnostic_audit_ordinals": [2, 3],
            "primary_audit": primary_summary,
            "diagnostic_audits": [],
            "primary_ok": False,
            "diagnostics_complete": False,
            "all_three_audits_pass": False,
            "open_clarifications_after_audit": open_clarifications,
            "primary_outcome": "ERROR",
            "revision_status": "rejected",
            "revision": {
                "number": common.REVISION_NUMBER,
                "status": "rejected",
                "reason": reason,
                "snapshot_digest": context["snapshot"].digest,
                "audit_id": context["snapshot"].audit_id,
                "document_sha256": context["candidate_sha256"],
                "parent_number": common.PARENT_REVISION_NUMBER,
                "parent_digest": context["parent_store"].snapshot_hash,
                "parent_audit_id": context["parent_store"].audit_id,
            },
            "revision_numbering": {
                "user_facing_revision": 9,
                "document_revision_index": 8,
                "db_revision_number": 9,
                "revision_label": "Revision 9",
                "consistent": True,
            },
            "five_statuses": five_statuses,
            "primary_five_statuses": primary_five_statuses,
            "final_pdf": final_pdf,
            "final_word": final_word,
            "review_report": None,
            "jira_notion_dry_run_plan": None,
            "acceptance_pack": None,
            "evidence_audit_summary": common.file_binding(
                common.EVIDENCE_SUMMARY_JSON
            ),
            "audit_trail_verification": {
                "ok": verification.get("ok"),
                "records": verification.get("records"),
                "checked_files": verification.get("checked_files"),
                "errors": verification.get("errors") or [],
                "audit_entry_ids": verification.get("audit_entry_ids") or [],
            },
            "historical_invariants": {
                "ok": comparison_after["ok"],
                "errors": comparison_after["errors"],
                "file": common.file_binding(common.HISTORICAL_AFTER_JSON),
            },
            "audit_report_path": common.relative(REPORT_JSON),
            "audit_trail_records": audit_entries,
            "freeze_summaries": freeze_summaries,
            "budget": budget_summary,
            "calls": [],
            "call_attempts": [
                {
                    "audit_ordinal": 1,
                    "audit_role": "primary",
                    "status": "ERROR_BEFORE_NETWORK",
                    "error": audit_error,
                    "model_requested": "gpt-6.1-terra",
                    "provider_requested": "openai",
                    "actual_model": None,
                    "actual_provider": None,
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "cost_usd": 0.0,
                    "reserved_ordinal": 1,
                }
            ],
            "paid_calls_made": 0,
            "network_calls_made": 0,
            "reserved_call_ordinals": [1],
            "remaining_authorised_ordinals_not_used": [2, 3],
            "technical_stop": common.file_binding(STOP_JSON),
            "status": "rejected",
            "final_success": False,
            "outcome": "TECHNICAL_STOP_BEFORE_PAID_CALLS",
            "failure": reason,
            "next_step": (
                "Owner reviews the technical stop; the executor's pre-call NameError must be "
                "fixed and a new explicit authorization obtained before any further paid "
                "call. This phase authorises no retry or continuation."
            ),
            "refresh_command": (
                "NOT RECOMMENDED: live Revision 9 is rejected with one ERROR audit; keep "
                "Workspace at Revision 7. A future complete accepted run would use "
                ".venv/bin/python scripts/phase517e_workspace_refresh.py --contour real "
                "--require-revision 9 --require-audits 3"
            ),
            "completed_at_utc": common.now(),
            "finished_at_utc": common.now(),
            "revision_history": revision_history,
        }
    )
    common.write_json(common.LIVE_RESULT_JSON, result)
    log = {
        "phase": "5.20B",
        "finalized_at_utc": common.now(),
        "paid_calls_made": 0,
        "network_calls_made": 0,
        "status": "rejected",
        "outcome": "TECHNICAL_STOP_BEFORE_PAID_CALLS",
        "audit_trail_verification_ok": verification.get("ok"),
        "historical_invariants_ok": comparison_after["ok"],
        "five_statuses": five_statuses,
        "phase_spent_usd": 0.0,
        "overall_remaining_usd": ledger.get("total_approved_remaining_usd"),
    }
    common.write_json(FINALIZE_LOG, log)
    print(json.dumps(log, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
