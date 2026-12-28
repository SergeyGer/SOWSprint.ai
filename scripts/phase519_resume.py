#!/usr/bin/env python3
"""Resume Phase 5.19 after the primary audit completed and post-processing was interrupted.

The owner authorised exactly three Critic calls in total.  This script detects the completed
frozen audits, never re-runs one, makes only the missing authorised calls (diagnostic audits
2 and 3), then writes the final report, comparison, persistence and acceptance artefacts.
It refuses to make a call when the frozen inputs or effective budget guard fail.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import phase519_common as common  # noqa: E402
import phase519_run as run  # noqa: E402

from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_audit_trail as trail  # noqa: E402
from sowsprint.review import scenario_b_live as sbl  # noqa: E402
from sowsprint.review import scenario_b_upgrade as upgrade  # noqa: E402

AUDIT_ROOT = common.AUDIT_ROOT
BUDGET_LEDGER_JSON = common.BUDGET_LEDGER
PREFLIGHT_JSON = common.PREFLIGHT_JSON


def _record_audits() -> tuple[dict[int, dict[str, Any]], dict[int, dict[str, Any]]]:
    audits: dict[int, dict[str, Any]] = {}
    freezes: dict[int, dict[str, Any]] = {}
    for record in trail.list_audit_records(AUDIT_ROOT):
        if int((record.get("identifiers") or {}).get("revision") or 0) != common.REVISION_NUMBER:
            continue
        ordinal = int((record.get("identifiers") or {}).get("audit_ordinal") or 0)
        if record.get("record_type") == "input_freeze":
            freezes[ordinal] = record
        else:
            audits[ordinal] = record
    return audits, freezes


def _budget_attempt(ordinal: int) -> dict[str, Any]:
    ledger = common.read_json(BUDGET_LEDGER_JSON)
    matches = [
        item
        for item in ledger.get("attempts") or []
        if str(item.get("phase") or "") == common.PHASE
        and int(item.get("audit_ordinal") or 0) == ordinal
    ]
    if len(matches) != 1:
        raise RuntimeError(f"expected one budget attempt for audit {ordinal}")
    return matches[0]


def _reconstruct_completed(
    preflight: dict[str, Any],
) -> tuple[
    list[dict[str, Any]],
    dict[int, dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
]:
    audits, _freezes = _record_audits()
    audit_summaries: list[dict[str, Any]] = []
    full_audits: dict[int, dict[str, Any]] = {}
    attempts: list[dict[str, Any]] = []
    freeze_summaries: list[dict[str, Any]] = []
    audit_entries: list[dict[str, Any]] = []
    for ordinal in sorted(audits):
        record = audits[ordinal]
        role = str((record.get("identifiers") or {}).get("audit_role") or "")
        if role != common.AUDIT_ROLES[ordinal]:
            raise RuntimeError(f"audit {ordinal} role mismatch: {role}")
        directory = pathlib.Path(str(record["directory"]))
        final_audit = common.read_json(directory / "final-verdict.json")
        full_audits[ordinal] = final_audit
        freeze_summary = common.read_json(common.INPUT_FREEZE_SUMMARY[ordinal])
        capture = common.read_json(common.CALL_CAPTURE[ordinal])
        call = {
            "model": capture.get("model_reported"),
            "provider": capture.get("provider_reported"),
            "prompt_tokens": capture.get("prompt_tokens"),
            "completion_tokens": capture.get("completion_tokens"),
            "cached_tokens": capture.get("cached_tokens"),
            "cost_usd": capture.get("cost_usd"),
            "max_tokens_requested": (capture.get("request") or {}).get(
                "max_tokens_requested"
            ),
            "finish_reason": capture.get("finish_reason"),
            "success": capture.get("success"),
            "error": capture.get("error"),
        }
        attempt = _budget_attempt(ordinal)
        attempts.append(attempt)
        freeze_summaries.append(freeze_summary)
        summary = run._audit_entry_summary(
            ordinal=ordinal,
            role=role,
            final_audit=final_audit,
            call=call,
            audit_entry=record,
            freeze={"summary": freeze_summary},
            attempt=attempt,
        )
        audit_summaries.append(summary)
        audit_entries.append(
            {
                "audit_entry_id": record["audit_entry_id"],
                "record_type": "audit",
                "directory": record["directory"],
                "files": record["files"],
            }
        )
        audit_entries.append(
            {
                "audit_entry_id": freeze_summary["audit_entry_id"],
                "record_type": "input_freeze",
                "directory": freeze_summary["directory"],
                "files": freeze_summary["files"],
            }
        )
    return audit_summaries, full_audits, attempts, freeze_summaries, audit_entries


def _audit_report_entry(
    *,
    summary: dict[str, Any],
    final_audit: dict[str, Any],
    record: dict[str, Any],
    attempt: dict[str, Any],
    freeze_summary: dict[str, Any],
    audit_error: str = "",
) -> dict[str, Any]:
    directory = pathlib.Path(str(record["directory"]))
    raw_path = directory / "raw-response.txt"
    raw_text = raw_path.read_text(encoding="utf-8") if raw_path.is_file() else ""
    return {
        **summary,
        "final_audit": final_audit,
        "raw_response_text": raw_text,
        "call_ledger": attempt.get("ledger") or {},
        "calibration": final_audit.get("calibration_record"),
        "deterministic_checks": (final_audit.get("audit_trace") or {}).get(
            "deterministic_checks"
        ),
        "candidate_acceptance": final_audit.get("candidate_acceptance"),
        "audit_identifiers": final_audit.get("audit_identifiers"),
        "freeze": freeze_summary,
        "audit_error": audit_error,
    }


def _missing_calls(
    preflight: dict[str, Any],
    context: dict[str, Any],
    audit_summaries: list[dict[str, Any]],
    full_audits: dict[int, dict[str, Any]],
    attempts: list[dict[str, Any]],
    freeze_summaries: list[dict[str, Any]],
    audit_entries: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    audit_report_entries: list[dict[str, Any]] = []
    errors: list[str] = []
    # Populate report entries for the already-completed audits.
    _audit_records, _ = _record_audits()
    for summary in audit_summaries:
        ordinal = int(summary["audit_ordinal"])
        record = next(
            item
            for item in _audit_records.values()
            if int((item.get("identifiers") or {}).get("audit_ordinal") or 0) == ordinal
        )
        attempt = _budget_attempt(ordinal)
        freeze_summary = next(
            item
            for item in freeze_summaries
            if int(item.get("audit_ordinal") or 0) == ordinal
        )
        audit_report_entries.append(
            _audit_report_entry(
                summary=summary,
                final_audit=full_audits[ordinal],
                record=record,
                attempt=attempt,
                freeze_summary=freeze_summary,
            )
        )
    if 1 not in full_audits:
        raise RuntimeError("primary audit 1 is missing; refusing to start from diagnostics only")
    for ordinal in (2, 3):
        if ordinal in full_audits:
            continue
        guard = run._verify_preflight(
            preflight,
            context,
            allowed_revision_8_entries=2 * len(audit_summaries),
            allowed_phase_attempts=len(audit_summaries),
            require_no_open_clarifications=False,
        )
        if not guard["ok"]:
            errors.append(
                f"pre-call guard stopped audit {ordinal}: " + "; ".join(guard["errors"])
            )
            break
        budget_now = guard["budget"]
        worst_case = float(preflight["critic_prompt"]["worst_case_per_call_usd"])
        available = min(
            budget_now["phase_remaining_usd"],
            budget_now["total_approved_remaining_usd"],
        )
        if worst_case > available + 1e-9:
            errors.append(
                f"budget guard stopped audit {ordinal}: worst case {worst_case} "
                f"exceeds available {available}"
            )
            break
        role = common.AUDIT_ROLES[ordinal]
        freeze = run._freeze_audit(
            context, preflight, audit_ordinal=ordinal, audit_role=role
        )
        freeze_summaries.append(freeze["summary"])
        if not trail.verify_audit_store(AUDIT_ROOT).get("ok"):
            errors.append(f"audit trail verification failed after freeze {ordinal}")
            break
        call_started = common.now()
        call_payload: dict[str, Any] | None = None
        call: dict[str, Any] | None = None
        audit_error = ""
        try:
            call_payload = run._call_critic(
                context,
                preflight,
                freeze,
                audit_ordinal=ordinal,
                audit_role=role,
                session_budget_usd=min(
                    budget_now["phase_remaining_usd"],
                    budget_now["total_approved_remaining_usd"],
                ),
            )
            calls = call_payload["calls"]
        except Exception as exc:  # one failed attempt is preserved, never retried
            audit_error = f"Critic call failed for audit {ordinal}: {type(exc).__name__}: {exc}"
            calls = []
            run._save_call_capture(
                None,
                context=context,
                preflight=preflight,
                freeze_summary=freeze["summary"],
                audit_ordinal=ordinal,
                audit_role=role,
                error=audit_error,
            )
        critique = None
        if call_payload is not None:
            calls = call_payload["calls"]
            call = calls[0] if calls else None
            if len(calls) != 1 and not audit_error:
                audit_error = (
                    f"expected exactly one Critic call for audit {ordinal}, observed {len(calls)}"
                )
            critique = (call_payload["update"] or {}).get("critique")
            if not critique and not audit_error:
                audit_error = "the real Critic audit returned no usable report"
            if audit_error and call is not None:
                run._save_call_capture(
                    call,
                    context=context,
                    preflight=preflight,
                    freeze_summary=freeze["summary"],
                    audit_ordinal=ordinal,
                    audit_role=role,
                    error=audit_error,
                )
        if call is not None and call.get("success") is not True:
            audit_error = audit_error or str(call.get("error") or "Critic call failed")
        if audit_error:
            final_audit = run._failure_audit(
                reason=audit_error,
                audit_identifiers={
                    "audit_id": context["snapshot"].audit_id,
                    "model": common.CRITIC_MODEL,
                    "provider": common.CRITIC_PROVIDER,
                },
            )
        else:
            merged_audit = sbl.merge_scenario_b_checks(
                critique, context["candidate"], context["inputs"]
            )
            acceptance = sbl.candidate_acceptance(
                parent_document=context["parent_document"],
                parent_audit=context["parent_audit"],
                candidate_document=context["candidate"],
                candidate_audit=merged_audit,
                live_inputs=context["inputs"],
                expected_changed_clauses=set(upgrade.REVISION_8_CHANGED_CLAUSES),
                expected_changed_fields=set(upgrade.REVISION_8_CHANGED_FIELDS),
            )
            final_audit = run._finalise_audit(merged_audit, acceptance)
        final_audit.setdefault("audit_identifiers", {})
        final_audit["audit_identifiers"].update(
            {
                "audit_id": context["snapshot"].audit_id,
                "run_id": sb.LIVE_RUN_ID,
                "revision": common.REVISION_NUMBER,
                "session_id": common.CRITIC_SESSION_IDS[ordinal],
                "snapshot_hash": context["snapshot"].digest,
                "model": (call or {}).get("model") or common.CRITIC_MODEL,
                "provider": (call or {}).get("provider") or common.CRITIC_PROVIDER,
                "configured_provider": common.CRITIC_PROVIDER,
                "used_provider": (call or {}).get("provider") or common.CRITIC_PROVIDER,
                "prompt_tokens": (call or {}).get("prompt_tokens") or 0,
                "completion_tokens": (call or {}).get("completion_tokens") or 0,
                "cost_usd": (call or {}).get("cost_usd") or 0.0,
            }
        )
        audit_entry = run._write_audit_entry(
            context=context,
            preflight=preflight,
            final_audit=final_audit,
            call=call,
            freeze=freeze,
            audit_ordinal=ordinal,
            audit_role=role,
            call_payload=call_payload,
        )
        attempt = run._append_budget_attempt(
            audit_ordinal=ordinal,
            audit_role=role,
            call=call,
            call_report=(call_payload or {}).get("report"),
            audit_status=str(final_audit.get("audit_status") or "ERROR"),
            started_at=call_started,
            finished_at=common.now(),
            result_summary={
                "audit_execution_status": final_audit.get("audit_execution_status"),
                "document_quality_status": final_audit.get("document_quality_status"),
                "candidate_acceptance_status": final_audit.get(
                    "candidate_acceptance_status"
                ),
                "audit_role": role,
                "findings_count": len(final_audit.get("findings") or []),
                "error": audit_error,
            },
            preflight=preflight,
        )
        attempts.append(attempt)
        summary = run._audit_entry_summary(
            ordinal=ordinal,
            role=role,
            final_audit=final_audit,
            call=call,
            audit_entry=audit_entry,
            freeze=freeze,
            attempt=attempt,
        )
        audit_summaries.append(summary)
        audit_entries.append(
            {
                "audit_entry_id": audit_entry["audit_entry_id"],
                "record_type": "audit",
                "directory": audit_entry["directory"],
                "files": audit_entry["files"],
            }
        )
        audit_entries.append(
            {
                "audit_entry_id": freeze["summary"]["audit_entry_id"],
                "record_type": "input_freeze",
                "directory": freeze["summary"]["directory"],
                "files": freeze["summary"]["files"],
            }
        )
        full_audits[ordinal] = final_audit
        audit_report_entries.append(
            _audit_report_entry(
                summary=summary,
                final_audit=final_audit,
                record=audit_entry,
                attempt=attempt,
                freeze_summary=freeze["summary"],
                audit_error=audit_error,
            )
        )
    return audit_report_entries, attempts, errors


def _finalize(
    *,
    preflight: dict[str, Any],
    context: dict[str, Any],
    audit_summaries: list[dict[str, Any]],
    full_audits: dict[int, dict[str, Any]],
    attempts: list[dict[str, Any]],
    freeze_summaries: list[dict[str, Any]],
    audit_entries: list[dict[str, Any]],
    audit_report_entries: list[dict[str, Any]],
    failure_reason: str,
) -> dict[str, Any]:
    started = common.read_json(common.LIVE_RESULT_JSON).get("started_at_utc") or common.now()
    audit_summaries = sorted(audit_summaries, key=lambda item: int(item["audit_ordinal"]))
    audit_report_entries = sorted(
        audit_report_entries, key=lambda item: int(item["audit_ordinal"])
    )
    open_clarifications_after_audit = common.open_clarification_ids()
    all_three = len(audit_summaries) == common.CRITIC_CALLS_AUTHORISED
    all_three_pass = bool(
        all_three
        and all(
            audit.get("audit_execution_status") == "PASS"
            and audit.get("document_quality_status") == "PASS"
            and audit.get("candidate_acceptance_status") == "ACCEPTED"
            and audit.get("human_approval_status") == "NOT_REQUESTED"
            and audit.get("publication_eligibility") == "NOT_ELIGIBLE"
            and not (audit.get("findings") or [])
            and run.audit_report_passed(
                full_audits.get(int(audit["audit_ordinal"]), {})
            )
            is True
            and float(audit.get("grounding_ratio") or 0.0)
            >= run.QUALITY_PASS_THRESHOLD
            for audit in audit_summaries
        )
        and not open_clarifications_after_audit
    )
    primary_final = full_audits.get(1)
    primary_summary = next(
        (item for item in audit_summaries if item["audit_role"] == "primary"), None
    )
    diagnostics = [
        item for item in audit_summaries if item["audit_role"] == "diagnostic"
    ]
    diagnostics_complete = (
        len(diagnostics) == 2
        and all(item.get("audit_execution_status") == "PASS" for item in diagnostics)
    )
    audit_group = run._build_audit_group(context, audit_summaries, full_audits)
    if primary_final is not None:
        primary_final = {**primary_final, "audit_group": audit_group}
    if all_three_pass:
        revision_status = "accepted"
        run_status = "awaiting_approval"
        stage = "approval"
        success = True
        reason = (
            "All three independent Critic audits of frozen Revision 8 passed execution and "
            "document quality with no findings; grounding is at or above the unchanged "
            "threshold; Candidate Acceptance is ACCEPTED; no open clarifications. Revision 8 "
            "is accepted as the working revision and prepared for manual Review & Approval "
            "(human approval NOT_REQUESTED; publication NOT_ELIGIBLE)."
        )
    else:
        revision_status = "rejected"
        run_status = "failed"
        stage = (
            "diagnostic_review"
            if primary_summary
            and primary_summary.get("document_quality_status") == "PASS"
            and all_three
            else "critic"
        )
        success = False
        if not all_three:
            reason = (
                failure_reason
                or f"only {len(audit_summaries)} of {common.CRITIC_CALLS_AUTHORISED} "
                "authorised Critic audits completed; Revision 8 is rejected"
            )
        else:
            failed = [
                f"audit {item['audit_ordinal']} ({item['audit_role']}): execution "
                f"{item['audit_execution_status']}, quality {item['document_quality_status']}, "
                f"findings {len(item.get('findings') or [])}"
                for item in audit_summaries
                if item.get("audit_execution_status") != "PASS"
                or item.get("document_quality_status") != "PASS"
                or item.get("candidate_acceptance_status") != "ACCEPTED"
                or item.get("findings")
                or float(item.get("grounding_ratio") or 0.0)
                < run.QUALITY_PASS_THRESHOLD
            ]
            reason = (
                "Not all three independent Critic audits passed; the owner-authorised "
                "all-three-pass gate is not satisfied. " + "; ".join(failed)
            )
            if open_clarifications_after_audit:
                reason += f"; open clarifications: {open_clarifications_after_audit}."
            reason += (
                " Revision 8 is rejected. No further paid call, retry or automatic repair "
                "was made."
            )
    comparison = run._write_comparison(
        context=context,
        audits=audit_summaries,
        preflight=preflight,
        revision_status=revision_status,
        all_three_pass=all_three_pass,
    )
    if not all_three_pass:
        run._discrepancy_analysis(
            context=context,
            preflight=preflight,
            audits=audit_summaries,
            comparison=comparison,
        )
    else:
        for path in (
            run.DISCREPANCY_JSON,
            run.DISCREPANCY_MD,
            run.ACCEPTANCE_PACK_JSON,
            run.REVIEW_REPORT_PDF,
            run.REVIEW_REPORT_DOCX,
            run.DRY_RUN_PLAN_JSON,
        ):
            with contextlib.suppress(FileNotFoundError):
                path.unlink()
    if primary_final is not None:
        run._save_revision(
            context=context,
            final_audit=primary_final,
            status=revision_status,
            reason=reason,
        )
        run._save_run_state(
            status=run_status,
            stage=stage,
            # The continuation ledger is the cumulative Scenario B live-run accounting.
            # Using the pre-resume run row plus all attempts would double-count the primary
            # audit that was already recorded before this resume.
            cost_usd=float(common.read_json(BUDGET_LEDGER_JSON).get("spent_usd") or 0.0),
            halt_reason="" if success else reason,
        )
    final_pdf_binding: dict[str, Any] | None = None
    final_word_binding: dict[str, Any] | None = None
    review_report: dict[str, Any] | None = None
    dry_run_plan: dict[str, Any] | None = None
    if all_three_pass:
        final_pdf_binding = run._render_final_pdf(
            context["candidate"], common.ACCEPTED_PDF, accepted=True
        )
        final_word_binding = run._write_word(context["candidate"], common.FINAL_WORD)
    else:
        final_pdf_binding = run._render_final_pdf(
            context["candidate"], common.REJECTED_PDF, accepted=False
        )
        final_word_binding = run._write_word(context["candidate"], common.FINAL_WORD)
        with contextlib.suppress(FileNotFoundError):
            common.ACCEPTED_PDF.unlink()
    budget_summary = run._write_budget_summary(preflight, attempts)
    five_statuses = {
        "audit_execution_status": run._overall_execution_status(audit_summaries),
        "document_quality_status": "PASS" if all_three_pass else "FAIL",
        "candidate_acceptance_status": "ACCEPTED" if all_three_pass else "REJECTED",
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
    }
    primary_five_statuses = (
        {
            "audit_execution_status": primary_final.get("audit_execution_status"),
            "document_quality_status": primary_final.get("document_quality_status"),
            "candidate_acceptance_status": primary_final.get(
                "candidate_acceptance_status"
            ),
            "human_approval_status": primary_final.get("human_approval_status"),
            "publication_eligibility": primary_final.get("publication_eligibility"),
        }
        if primary_final
        else {}
    )
    outcome = (
        "ACCEPTED_WORKING_REVISION_READY_FOR_MANUAL_REVIEW_AND_APPROVAL"
        if success
        else "REJECTED_CANDIDATE"
    )
    # The final audit report is written before the evidence summary because the evidence
    # summary binds its digest.
    audit_report = {
        "phase": common.PHASE,
        "scenario_id": sb.SCENARIO_ID,
        "run_id": sb.LIVE_RUN_ID,
        "revision": common.REVISION_NUMBER,
        "document_sha256": context["candidate_sha256"],
        "parent": preflight["parent"],
        "planned_audits": preflight["audit_plan"],
        "same_frozen_revision": True,
        "started_at_utc": started,
        "finished_at_utc": common.now(),
        "audits": audit_report_entries,
        "audit_group": audit_group,
        "primary": primary_summary,
        "diagnostics": diagnostics,
        "primary_ok": bool(
            primary_summary
            and primary_summary.get("audit_execution_status") == "PASS"
            and primary_summary.get("document_quality_status") == "PASS"
            and primary_summary.get("candidate_acceptance_status") == "ACCEPTED"
            and not (primary_summary.get("findings") or [])
        ),
        "diagnostics_complete": diagnostics_complete,
        "all_three_audits_pass": all_three_pass,
        "revision_status": revision_status,
        "outcome": "accepted" if success else "rejected",
        "reason": reason,
        "audit_trail_entry_ids": [item["audit_entry_id"] for item in audit_summaries],
        "freeze_entry_ids": [item["freeze_entry_id"] for item in audit_summaries],
        "budget": budget_summary,
        "comparison": common.file_binding(common.COMPARISON_JSON),
        "cf_01_cf_02_resolution": comparison["cf_01_cf_02_resolution"],
        "discrepancies": comparison["discrepancies"],
        "consolidated_unique_findings": comparison["consolidated_unique_findings"],
        "open_clarifications_after_audit": open_clarifications_after_audit,
        "postprocessing_note": (
            "The first live invocation completed the primary audit, then interrupted in "
            "post-processing before final reports were written. No audit was re-run; this "
            "resume completed only the two remaining authorised diagnostic calls under the "
            "same frozen preflight and input hashes."
        ),
    }
    common.write_json(common.AUDIT_REPORT_JSON, audit_report)
    for item in audit_report["audits"]:
        common.write_json(
            common.AUDIT_REPORT_ORDINAL[int(item["audit_ordinal"])], item
        )
    verification = trail.verify_audit_store(AUDIT_ROOT)
    historical_after_state = common.historical_state()
    comparison_after = common.compare_historical(
        common.read_json(common.BASELINE_JSON), historical_after_state
    )
    common.write_json(
        common.HISTORICAL_AFTER_JSON,
        {
            "phase": common.PHASE,
            "generated_at_utc": common.now(),
            "baseline": common.file_binding(common.BASELINE_JSON),
            "comparison": comparison_after,
            "state": historical_after_state,
        },
    )
    run._evidence_summary(
        context=context,
        preflight=preflight,
        audits=audit_summaries,
        budget_summary=budget_summary,
        verification=verification,
        historical=comparison_after,
        final_pdf=final_pdf_binding,
        final_word=final_word_binding,
    )
    if all_three_pass:
        review_report = run._review_report(
            context=context,
            audits=audit_summaries,
            budget_summary=budget_summary,
            accepted=True,
        )
        dry_run_plan = run._dry_run_plan(
            context=context,
            preflight=preflight,
            final_pdf=final_pdf_binding or {},
        )
        run._acceptance_pack(
            context=context,
            preflight=preflight,
            audits=audit_summaries,
            final_pdf=final_pdf_binding or {},
            final_word=final_word_binding or {},
            review_report=review_report,
            dry_run_plan=dry_run_plan,
            budget_summary=budget_summary,
        )
    revision_history = run._revision_history(
        run.RunStore.from_url(f"sqlite:///{run.RUNS_DB}")
    )
    result = {
        "phase": common.PHASE,
        "scenario_id": sb.SCENARIO_ID,
        "run_id": sb.LIVE_RUN_ID,
        "revision_number": common.REVISION_NUMBER,
        "document_revision_field": common.DOCUMENT_REVISION_FIELD,
        "parent_revision": common.PARENT_REVISION_NUMBER,
        "candidate": {
            "artifact": common.file_binding(common.CANDIDATE_JSON),
            "document_sha256": context["candidate_sha256"],
        },
        "parent": preflight["parent"],
        "snapshot": preflight["snapshot"],
        "audit_group_id": preflight["audit_group_id"],
        "audit_group": audit_group,
        "audit_plan": preflight["audit_plan"],
        "same_frozen_revision": True,
        "started_at_utc": started,
        "external_writes": 0,
        "legal_calls": 0,
        "repair_calls": 0,
        "full_regenerations": 0,
        "additional_audits": 0,
        "audits": audit_summaries,
        "primary_audit_ordinal": 1,
        "diagnostic_audit_ordinals": [2, 3],
        "primary_audit": primary_summary,
        "diagnostic_audits": diagnostics,
        "primary_ok": audit_report["primary_ok"],
        "diagnostics_complete": diagnostics_complete,
        "all_three_audits_pass": all_three_pass,
        "open_clarifications_after_audit": open_clarifications_after_audit,
        "primary_outcome": (
            "PASS"
            if primary_summary and primary_summary.get("document_quality_status") == "PASS"
            else ("FAIL" if primary_summary else "NO_RESULT")
        ),
        "revision_status": revision_status,
        "revision": {
            "number": common.REVISION_NUMBER,
            "status": revision_status,
            "reason": reason,
            "snapshot_digest": context["snapshot"].digest,
            "audit_id": context["snapshot"].audit_id,
            "document_sha256": context["candidate_sha256"],
            "parent_number": common.PARENT_REVISION_NUMBER,
            "parent_digest": context["parent_store"].snapshot_hash,
            "parent_audit_id": context["parent_store"].audit_id,
        },
        "revision_numbering": {
            "user_facing_revision": common.REVISION_NUMBER,
            "document_revision_index": common.DOCUMENT_REVISION_FIELD,
            "db_revision_number": common.REVISION_NUMBER,
            "revision_label": "Revision 8",
            "consistent": True,
        },
        "five_statuses": five_statuses,
        "primary_five_statuses": primary_five_statuses,
        "final_pdf": final_pdf_binding,
        "final_word": final_word_binding,
        "review_report": review_report,
        "jira_notion_dry_run_plan": (
            common.file_binding(common.DRY_RUN_PLAN_JSON)
            if common.DRY_RUN_PLAN_JSON.is_file() and all_three_pass
            else None
        ),
        "acceptance_pack": (
            common.file_binding(run.ACCEPTANCE_PACK_JSON)
            if all_three_pass and run.ACCEPTANCE_PACK_JSON.is_file()
            else None
        ),
        "evidence_audit_summary": common.file_binding(common.EVIDENCE_SUMMARY_JSON),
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
        "comparison": common.file_binding(common.COMPARISON_JSON),
        "consolidated_findings": comparison["consolidated_unique_findings"],
        "cf_01_cf_02_resolution": comparison["cf_01_cf_02_resolution"],
        "discrepancies": comparison["discrepancies"],
        "audit_report_path": common.relative(common.AUDIT_REPORT_JSON),
        "audit_trail_records": audit_entries,
        "freeze_summaries": freeze_summaries,
        "budget": budget_summary,
        "calls": [
            {
                "audit_ordinal": audit["audit_ordinal"],
                "audit_role": audit["audit_role"],
                "model_requested": common.CRITIC_MODEL,
                "provider_requested": common.CRITIC_PROVIDER,
                "actual_model": (audit.get("call") or {}).get("model"),
                "actual_provider": (audit.get("call") or {}).get("provider"),
                "prompt_tokens": (audit.get("call") or {}).get("prompt_tokens"),
                "completion_tokens": (audit.get("call") or {}).get(
                    "completion_tokens"
                ),
                "cached_tokens": (audit.get("call") or {}).get("cached_tokens"),
                "cost_usd": (audit.get("call") or {}).get("cost_usd"),
                "finish_reason": (audit.get("call") or {}).get("finish_reason"),
                "success": (audit.get("call") or {}).get("success"),
            }
            for audit in audit_summaries
        ],
        "status": "accepted" if success else "rejected",
        "final_success": success,
        "outcome": outcome,
        "failure": "" if success else reason,
        "next_step": (
            "Lead/other agent refreshes the Workspace in place from the live store; a real "
            "authorised human then performs the Workspace Review & Approval. No automatic "
            "approval or publication."
            if success
            else "Owner reviews the preserved three-audit results and discrepancy analysis, "
            "then decides whether to authorise a new versioned revision/repair phase. No "
            "further paid call is authorised by Phase 5.19."
        ),
        "refresh_command": (
            ".venv/bin/python scripts/phase517e_workspace_refresh.py --contour real "
            "--require-revision 8 --require-audits 3"
        ),
        "postprocessing_note": audit_report["postprocessing_note"],
        "completed_at_utc": common.now(),
        "finished_at_utc": common.now(),
        "revision_history": revision_history,
    }
    common.write_json(common.LIVE_RESULT_JSON, result)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="make only the missing authorised Critic calls, then finalize",
    )
    parser.add_argument(
        "--finalize",
        action="store_true",
        help="regenerate post-run artifacts without making any paid call",
    )
    args = parser.parse_args(argv)
    preflight, _stored, context = run._preflight_context()
    audit_summaries, full_audits, attempts, freeze_summaries, audit_entries = (
        _reconstruct_completed(preflight)
    )
    if not args.live and not args.finalize:
        print(
            json.dumps(
                {
                    "phase": common.PHASE,
                    "completed_audits": sorted(full_audits),
                    "missing_audits": [
                        ordinal
                        for ordinal in (1, 2, 3)
                        if ordinal not in full_audits
                    ],
                    "paid_calls_made": 0,
                },
                indent=2,
            )
        )
        return 0
    if args.finalize and sorted(full_audits) != [1, 2, 3]:
        raise SystemExit("cannot finalize: all three authorised audits must already exist")
    report_entries, attempts, errors = _missing_calls(
        preflight,
        context,
        audit_summaries,
        full_audits,
        attempts,
        freeze_summaries,
        audit_entries,
    )
    result = _finalize(
        preflight=preflight,
        context=context,
        audit_summaries=audit_summaries,
        full_audits=full_audits,
        attempts=attempts,
        freeze_summaries=freeze_summaries,
        audit_entries=audit_entries,
        audit_report_entries=report_entries,
        failure_reason="; ".join(errors),
    )
    print(
        json.dumps(
            {
                "phase": common.PHASE,
                "status": result["status"],
                "revision_status": result["revision_status"],
                "all_three_audits_pass": result["all_three_audits_pass"],
                "audit_calls": len(result["calls"]),
                "spent_this_phase_usd": result["budget"][
                    "phase519_spent_this_phase_usd"
                ],
                "total_approved_remaining_usd": result["budget"][
                    "total_approved_remaining_usd"
                ],
                "errors": errors,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if result["final_success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
