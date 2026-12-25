#!/usr/bin/env python3
"""Phase 5.12B-E continuation for the Scenario B controlled-live run.

The initial live run stopped when the real Critic returned findings and two clarification
requests. This continuation makes no new full generation. It:

* records a transparent interpretation correction for the initial audit's model-reported
  ``degraded`` flag (the real provider was used and the mandatory deterministic checks
  completed; the model's flag described its inability to run runtime checks);
* answers the open clarifications only from the pre-agreed synthetic commercial
  parameters;
* implements the authorised targeted structured repair cycles (up to two) and additional
  full audits (up to two), with the same immutable audit-trail store and no external
  writes;
* prepares the Workspace / Review & Approval artifacts only if the final candidate passes
  both the real audit and Candidate Acceptance.

No reference SOW, expected verdict, mock audit or mock conclusion is given to the models.
No Scenario A run or historical clarification database is touched.
"""

from __future__ import annotations

import json
import os
import pathlib
import sys
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import phase512b_run as runner  # noqa: E402

from sowsprint.agents.nodes import AgentNodes, _snapshot  # noqa: E402
from sowsprint.config import LLMProvider  # noqa: E402
from sowsprint.llm.factory import build_llm_client  # noqa: E402
from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_audit_trail as audit_trail  # noqa: E402
from sowsprint.review import scenario_b_live as sbl  # noqa: E402
from sowsprint.review.audit_status import audit_report_passed  # noqa: E402
from sowsprint.review.clarification_workflow import ClarificationStore  # noqa: E402
from sowsprint.storage.store import RunStore  # noqa: E402
from sowsprint.telemetry import tracker  # noqa: E402
from sowsprint.tools.registry import ToolRegistry  # noqa: E402

CONTINUATION_SESSION = f"{sb.LIVE_SESSION_ID}-cont1"
CONTINUATION_PREFLIGHT = runner.DOCS / "phase5.12b-continuation-1-preflight.json"
CORRECTION_JSON = runner.DOCS / "phase5.12b-audit-correction-001.json"
CLARIFICATION_JSON = runner.DOCS / "phase5.12b-clarification-answers.json"


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _liability_answer(inputs: dict[str, Any]) -> str:
    liability = inputs["commercial"]["liability"]
    heads = ", ".join(liability["excluded_heads"])
    return (
        "Answered from the pre-agreed synthetic commercial parameters only. The general "
        "liability cap is fixed at USD 480,000. The excluded heads ("
        f"{heads}) sit outside that general cap, and the approved parameters agree no "
        "separate ceiling for them. This allocation is intentional for the synthetic "
        "engagement; the SOW should state it explicitly and must not introduce a different "
        "cap or a fees-based formula."
    )


def _termination_answer(inputs: dict[str, Any]) -> str:
    pro_rata = inputs["commercial"]["pro_rata"]
    return (
        "Answered from the pre-agreed synthetic commercial parameters only. "
        f"{pro_rata['partial_milestone_basis']} {pro_rata['third_party_costs']} "
        f"{pro_rata['already_earned']} {pro_rata['cap']} The termination statement must "
        "reconcile prior invoices so the same amount is not invoiced twice, while "
        "preserving those parameters and the cap."
    )


def _answer_for(request: Any, inputs: dict[str, Any]) -> str | None:
    category = str(request.category)
    location = str(request.location)
    if category == "missing_commercial_or_organisational_data" and location == "9":
        return _liability_answer(inputs)
    if category == "missing_commercial_or_organisational_data" and location == "15":
        return _termination_answer(inputs)
    return None


def _answer_open_clarifications(
    inputs: dict[str, Any], run_id: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    store = ClarificationStore(str(ROOT / sb.LIVE_CLARIFICATION_DB))
    try:
        open_requests = store.open_requests(run_id)
        answered: list[dict[str, Any]] = []
        unresolved: list[dict[str, Any]] = []
        for request in open_requests:
            answer = _answer_for(request, inputs)
            if answer is None:
                unresolved.append(
                    {
                        "request_id": request.request_id,
                        "category": request.category,
                        "location": request.location,
                        "question": request.question,
                    }
                )
                continue
            updated = store.answer(
                request.request_id,
                answer,
                answered_by=(
                    "SYNTHETIC PRE-AGREED PARAMETERS — NOT A REAL PERSON OR APPROVAL"
                ),
                complete=True,
                revision=1,
                origin="pre-agreed synthetic commercial parameters",
            )
            answered.append(
                {
                    "request_id": updated.request_id,
                    "category": updated.category,
                    "location": updated.location,
                    "question": updated.question,
                    "answer": updated.answer,
                    "origin": updated.origin,
                    "status": updated.status,
                    "answered_by": updated.answered_by,
                    "source_revision": updated.source_revision,
                }
            )
        return answered, unresolved
    finally:
        store.close()


def _continuation_estimate(remaining: float) -> dict[str, Any]:
    if not runner.PREFLIGHT_JSON.is_file():
        return {
            "fits": False,
            "error": "original preflight estimate is missing",
            "remaining_phase_before_usd": remaining,
        }
    preflight = json.loads(runner.PREFLIGHT_JSON.read_text(encoding="utf-8"))
    estimate = preflight.get("estimate") or {}
    repairs = float(estimate.get("targeted_repairs_worst_case_usd") or 0.0)
    audits = float(estimate.get("additional_audits_worst_case_usd") or 0.0)
    total = round(repairs + audits + 0.05, 6)
    return {
        "fits": total <= remaining + 1e-9,
        "remaining_phase_before_usd": remaining,
        "targeted_repairs_worst_case_usd": repairs,
        "additional_audits_worst_case_usd": audits,
        "clarification_answer_prompt_buffer_usd": 0.05,
        "total_worst_case_usd": total,
        "source": "original phase5.12b-preflight estimate (generation already used)",
    }


def _clarification_answers_for_context(answered: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "request_id": item["request_id"],
            "category": item["category"],
            "location": item["location"],
            "question": item["question"],
            "answer": item["answer"],
            "origin": item["origin"],
        }
        for item in answered
    ]


def main() -> int:
    inputs = sbl.load_live_inputs()
    budget = runner._load_budget()
    phase_spent = float(budget.get("spent_usd") or 0.0)
    remaining = round(runner.PHASE512_CAP_USD - phase_spent, 6)
    store = RunStore.from_url(f"sqlite:///{ROOT / sb.LIVE_STORE_PATH}")
    existing = store.get_run(sb.LIVE_RUN_ID)
    if existing is None:
        print("NO_EXISTING_LIVE_RUN — nothing to continue")
        return 2
    latest_number = store.latest_revision_number(sb.LIVE_RUN_ID)
    if latest_number < 1:
        print("NO_EXISTING_REVISION — nothing to continue")
        return 2

    estimate = _continuation_estimate(remaining)
    runner._write_json(
        CONTINUATION_PREFLIGHT,
        {
            "phase": "5.12B-E-continuation-1",
            "generated_at_utc": _now(),
            "run_id": sb.LIVE_RUN_ID,
            "continuation_session": CONTINUATION_SESSION,
            "remaining_phase_before_usd": remaining,
            "estimate": estimate,
            "fits": estimate.get("fits"),
            "no_new_full_generation": True,
            "authorised_remaining_sequence": {
                "targeted_repair_cycles": 2,
                "additional_full_audits": 2,
            },
            "external_writes": 0,
            "paid_calls_made_by_preflight": 0,
        },
    )
    if not estimate.get("fits"):
        print(json.dumps({"fits": False, "estimate": estimate}, indent=2))
        return 2

    row1 = store.get_revision(sb.LIVE_RUN_ID, 1)
    if row1 is None:
        print("MISSING_REVISION_1")
        return 2
    initial_document = dict(row1.document)
    initial_original_audit = dict(row1.audit_report or {})
    corrected_audit = sbl.merge_scenario_b_checks(
        initial_original_audit, initial_document, inputs
    )
    correction = {
        "run_id": sb.LIVE_RUN_ID,
        "revision": 1,
        "audit_id": row1.audit_id,
        "original_audit_trail_entry": (initial_original_audit.get("audit_trace") or {}).get(
            "audit_id"
        ),
        "original_audit_status": initial_original_audit.get("audit_status"),
        "original_audit_execution_status": initial_original_audit.get(
            "audit_execution_status"
        ),
        "original_document_quality_status": initial_original_audit.get(
            "document_quality_status"
        ),
        "original_degraded": initial_original_audit.get("degraded"),
        "original_degradation_reason": initial_original_audit.get(
            "degradation_reason"
        ),
        "corrected_audit_status": corrected_audit.get("audit_status"),
        "corrected_audit_execution_status": corrected_audit.get(
            "audit_execution_status"
        ),
        "corrected_document_quality_status": corrected_audit.get(
            "document_quality_status"
        ),
        "corrected_quality_score": corrected_audit.get("quality_score"),
        "corrected_grounding_ratio": corrected_audit.get("grounding_ratio"),
        "corrected_findings_count": len(corrected_audit.get("findings") or []),
        "model_self_reported_degraded": bool(
            (corrected_audit.get("audit_trace") or {}).get(
                "model_self_reported_degraded"
            )
        ),
        "reason": (
            "The configured real Critic provider (gpt-6.1-terra / openai) was used and the "
            "mandatory deterministic checks completed. The model's own degraded flag "
            "described its inability to execute runtime checks, not an offline/provider "
            "fallback. The original raw response and audit-trail entry are preserved; the "
            "revision report records this transparent interpretation correction."
        ),
        "original_audit_trail_input_preserved": True,
    }
    runner._write_json(CORRECTION_JSON, correction)
    store.save_revision(
        replace(
            row1,
            audit_report=corrected_audit,
            audit_passed=audit_report_passed(corrected_audit),
            status="audited",
            reason=(
                "initial generation audit failed with active findings; real provider and "
                "mandatory deterministic checks completed (system interpretation correction "
                "for the model-reported degraded flag); targeted repair follows"
            ),
        )
    )

    answered, unresolved = _answer_open_clarifications(inputs, sb.LIVE_RUN_ID)
    runner._write_json(
        CLARIFICATION_JSON,
        {
            "run_id": sb.LIVE_RUN_ID,
            "answered": answered,
            "unresolved": unresolved,
            "source": "pre-agreed synthetic commercial parameters only",
            "new_commercial_decision": False,
        },
    )
    if unresolved:
        runner._write_json(
            runner.DOCS / "phase5.12b-continuation-1-unresolved.json",
            {
                "run_id": sb.LIVE_RUN_ID,
                "status": "halted",
                "failure": "a genuinely new commercial decision is required; no answer was invented",
                "clarifications": unresolved,
            },
        )
        print(json.dumps({"unresolved": unresolved}, indent=2))
        return 2
    clarification_answers = _clarification_answers_for_context(answered)

    tracker.drop_ledger(CONTINUATION_SESSION)
    ledger = tracker.get_ledger(CONTINUATION_SESSION)
    ledger.budget_usd = remaining
    spent_before = phase_spent
    settings = runner._settings(
        max_retries=runner.DEFAULT_MAX_RETRIES, session_budget_usd=remaining
    )
    repair_client = build_llm_client(
        CONTINUATION_SESSION,
        settings,
        provider=LLMProvider.ANTHROPIC,
        enable_fallback=False,
    )
    critic_client = build_llm_client(
        CONTINUATION_SESSION,
        settings,
        provider=LLMProvider.OPENAI,
        enable_fallback=False,
    )
    if repair_client.provider != "anthropic" or critic_client.provider != "openai":
        print("PROVIDER_NOT_REAL — no paid call made")
        return 3
    attempt_record: dict[str, Any] = {
        "attempt_label": f"phase512b-live-continuation1-{_now()}",
        "started_at_utc": _now(),
        "status": "running",
        "continuation_estimate": estimate,
        "calls": [],
        "external_writes": 0,
    }
    budget.setdefault("attempts", []).append(attempt_record)

    def _record_budget_progress(call: dict[str, Any] | None = None) -> None:
        report = ledger.report()
        current = round(spent_before + report.cost_usd, 6)
        budget["spent_usd"] = current
        attempt_record["spent_usd"] = round(report.cost_usd, 6)
        attempt_record["remaining_phase_usd"] = round(
            runner.PHASE512_CAP_USD - current, 6
        )
        attempt_record["ledger"] = {
            "calls": report.calls,
            "prompt_tokens": report.prompt_tokens,
            "completion_tokens": report.completion_tokens,
            "cost_usd": report.cost_usd,
            "by_node": report.by_node,
            "by_model": report.by_model,
        }
        if call is not None:
            attempt_record["calls"].append(
                {
                    "label": call.get("label"),
                    "node": call.get("node"),
                    "schema": call.get("schema"),
                    "success": call.get("success"),
                    "model": call.get("model"),
                    "provider": call.get("provider"),
                    "prompt_tokens": call.get("prompt_tokens"),
                    "completion_tokens": call.get("completion_tokens"),
                    "cost_usd": call.get("cost_usd"),
                    "max_tokens_requested": call.get("max_tokens_requested"),
                    "finish_reason": call.get("finish_reason"),
                }
            )
        runner._write_budget(budget)

    recorder = sbl.CallRecorder(on_call=_record_budget_progress)
    recorder.install("legal", repair_client)
    recorder.install("critic", critic_client)
    evidence_block, evidence_result, _chunks = sbl.build_evidence(inputs)
    os.environ["SOWSPRINT_CLARIFICATION_DB"] = str(ROOT / sb.LIVE_CLARIFICATION_DB)
    nodes = AgentNodes(
        CONTINUATION_SESSION,
        client=repair_client,
        pipeline=sbl.FixedEvidencePipeline(evidence_result),
        registry=ToolRegistry(),
        settings=runner._NoStoreSettings(settings),
    )
    nodes.critic_client = critic_client

    result_path = runner.LIVE_RESULT_JSON
    result = json.loads(result_path.read_text(encoding="utf-8"))
    result["status"] = "running"
    result["failure"] = ""
    result["continuation_session"] = CONTINUATION_SESSION
    result["initial_audit_interpretation_correction"] = correction
    result["clarification_answers"] = answered
    if result.get("revisions"):
        first_snapshot = _snapshot(
            {
                "draft_sow": initial_document,
                "blueprint": inputs["blueprint"],
                "tool_calls": inputs["test_plan"]["plan"]["calls"],
            }
        )
        initial_summary = runner._revision_summary(
            number=1,
            document=initial_document,
            audit_payload=corrected_audit,
            snapshot=first_snapshot,
            status="audited",
            reason=(
                "initial generation audit failed with active findings; execution PASS after "
                "the system interpretation correction"
            ),
            audit_trail_entry=result["revisions"][0].get("audit_trail_entry")
            or {
                "audit_entry_id": result["revisions"][0].get("audit_trail_entry_id"),
                "directory": result["revisions"][0].get("audit_trail_path"),
            },
            parent_number=0,
            generation_call=result["revisions"][0].get("generation_call"),
            validation=result["revisions"][0].get("deterministic_validation") or {},
        )
        initial_summary["audit_interpretation_correction"] = correction
        result["revisions"][0] = initial_summary

    working_document = initial_document
    working_audit = corrected_audit
    working_row_number = 1
    working_snapshot = _snapshot(
        {
            "draft_sow": working_document,
            "blueprint": inputs["blueprint"],
            "tool_calls": inputs["test_plan"]["plan"]["calls"],
        }
    )
    parent_document = initial_document
    parent_audit = corrected_audit
    parent_row_number = 1
    parent_snapshot = working_snapshot
    repair_cycles = int(result.get("repair_cycles_used") or 0)
    additional_audits = int(result.get("additional_audits_used") or 0)
    repairs_allowed = 2
    additional_audits_allowed = 2
    final_success = False
    repair_history: list[str] = []
    generation_call = next(
        (
            call
            for call in result.get("calls") or []
            if call.get("label") == "legal" and call.get("schema") == "SOWDocument"
        ),
        None,
    )

    try:
        while (
            not final_success
            and repair_cycles < repairs_allowed
            and additional_audits < additional_audits_allowed
            and not result.get("failure")
        ):
            pending = runner._clarification_open(sb.LIVE_RUN_ID)
            if pending:
                result["failure"] = "open customer clarification required"
                result["clarifications"] = pending
                result["status"] = "halted"
                break
            repair_start = len(recorder.calls)
            repair = runner._repair_proposal(
                client=repair_client,
                inputs=inputs,
                parent_document=parent_document,
                parent_audit=parent_audit,
                clarification_answers=clarification_answers,
            )
            repair_call = next(
                (
                    call
                    for call in recorder.calls[repair_start:]
                    if call.get("label") == "legal"
                ),
                None,
            )
            result.setdefault("repairs", []).append(
                {
                    "cycle": repair_cycles + 1,
                    "stop": repair.get("stop"),
                    "reason": repair.get("reason") or "",
                    "changed_clauses": repair.get("changed_clauses") or [],
                    "citation_pruning": repair.get("citation_pruning") or {},
                    "applied": repair.get("applied") or [],
                    "rejected": repair.get("rejected") or [],
                    "proposal": repair.get("proposal"),
                    "call": {
                        key: repair_call.get(key)
                        for key in (
                            "model",
                            "provider",
                            "prompt_tokens",
                            "completion_tokens",
                            "cost_usd",
                            "finish_reason",
                        )
                    }
                    if repair_call
                    else None,
                }
            )
            if repair.get("stop"):
                result["failure"] = f"targeted repair stopped: {repair.get('reason')}"
                result["status"] = "halted"
                break
            repair_cycles += 1
            candidate_row_number = store.latest_revision_number(sb.LIVE_RUN_ID) + 1
            candidate_revision = candidate_row_number - 1
            candidate_document = sbl.normalize_generated_document(
                repair["candidate"],
                inputs,
                revision=candidate_revision,
                generated_at=_now(),
            )
            content_digest = runner._content_digest(candidate_document)
            if content_digest in repair_history:
                result["failure"] = "no progress: candidate content repeated a prior digest"
                result["status"] = "halted"
                break
            repair_history.append(content_digest)
            result["repairs"][-1]["candidate_document_sha256"] = sb.canonical_digest(
                candidate_document
            )
            candidate_validation = sbl.validate_live_document(candidate_document, inputs)
            candidate_state = {
                "session_id": CONTINUATION_SESSION,
                "run_id": sb.LIVE_RUN_ID,
                "scope": inputs["scope"],
                "blueprint": inputs["blueprint"],
                "jurisdiction": "EU",
                "evidence": evidence_block,
                "critique": None,
                "draft_sow": candidate_document,
                "tool_calls": inputs["test_plan"]["plan"]["calls"],
                "publication_mode": "dry_run",
                "auto_deploy": False,
                "status": "running",
                "stage": "critic",
                "route": "",
                "triage_rounds": 0,
                "critique_attempts": additional_audits + 1,
                "repair_history": list(repair_history),
            }
            audit_start = len(recorder.calls)
            with sbl.scenario_b_prompt_patches(inputs):
                audit_update = nodes.critic(candidate_state)
            if not audit_update.get("critique"):
                result["failure"] = (
                    "Critic audit of the repaired candidate did not return a report; "
                    + "; ".join(audit_update.get("errors") or [])
                )
                result["status"] = "failed"
                break
            candidate_critic_call = next(
                (
                    call
                    for call in recorder.calls[audit_start:]
                    if call.get("label") == "critic"
                ),
                None,
            )
            additional_audits += 1
            candidate_audit = sbl.merge_scenario_b_checks(
                audit_update["critique"], candidate_document, inputs
            )
            candidate_snapshot = _snapshot(candidate_state)
            acceptance = sbl.candidate_acceptance(
                parent_document=parent_document,
                parent_audit=parent_audit,
                candidate_document=candidate_document,
                candidate_audit=candidate_audit,
                live_inputs=inputs,
                expected_changed_clauses=set(repair.get("changed_clauses") or []),
            )
            candidate_audit = runner._finalise_audit(
                candidate_audit, candidate=acceptance
            )
            candidate_status = "accepted" if acceptance["accepted"] else "rejected"
            candidate_trail = runner._write_audit_trail(
                inputs=inputs,
                audit_payload=candidate_audit,
                document=candidate_document,
                snapshot=candidate_snapshot,
                call=candidate_critic_call,
                attempt_number=additional_audits + 1,
                revision_number=candidate_row_number,
                generation_call=generation_call,
            )
            runner._save_revision(
                store,
                run_id=sb.LIVE_RUN_ID,
                number=candidate_row_number,
                document=candidate_document,
                audit_payload=candidate_audit,
                snapshot=candidate_snapshot,
                status=candidate_status,
                reason=acceptance["reason"],
                parent_number=parent_row_number,
                parent_digest=parent_snapshot.digest if parent_snapshot else "",
                parent_audit_id=parent_snapshot.audit_id if parent_snapshot else "",
            )
            result["revisions"].append(
                runner._revision_summary(
                    number=candidate_row_number,
                    document=candidate_document,
                    audit_payload=candidate_audit,
                    snapshot=candidate_snapshot,
                    status=candidate_status,
                    reason=acceptance["reason"],
                    audit_trail_entry=candidate_trail,
                    parent_number=parent_row_number,
                    generation_call=generation_call,
                    validation=candidate_validation,
                    candidate_acceptance=acceptance,
                )
            )
            result.setdefault("audit_trail_records", []).append(candidate_trail)
            if acceptance["accepted"] and audit_report_passed(candidate_audit) is True:
                final_success = True
                working_document = candidate_document
                working_audit = candidate_audit
                working_row_number = candidate_row_number
                working_snapshot = candidate_snapshot
                break
            if acceptance["accepted"]:
                working_document = candidate_document
                working_audit = candidate_audit
                working_row_number = candidate_row_number
                working_snapshot = candidate_snapshot
                parent_document = candidate_document
                parent_audit = candidate_audit
                parent_row_number = candidate_row_number
                parent_snapshot = candidate_snapshot
                result["failure"] = ""
                if (
                    additional_audits >= additional_audits_allowed
                    or repair_cycles >= repairs_allowed
                ):
                    result["failure"] = (
                        "remaining authorised repair/audit allowance exhausted with unresolved "
                        "audit findings"
                    )
                    result["status"] = "failed"
                    break
                continue
            if audit_report_passed(candidate_audit) is True:
                result["failure"] = (
                    "candidate audit passed but Candidate Acceptance rejected the candidate: "
                    + acceptance["reason"]
                )
                result["status"] = "halted"
                break
            if not acceptance["removed"]:
                result["failure"] = (
                    "no progress: Candidate Acceptance reported no removed defect"
                )
                result["status"] = "halted"
                break
            if (
                additional_audits >= additional_audits_allowed
                or repair_cycles >= repairs_allowed
            ):
                result["failure"] = (
                    "remaining authorised repair/audit allowance exhausted with a rejected "
                    "candidate"
                )
                result["status"] = "failed"
                break
    finally:
        recorder.restore()
        _record_budget_progress()
        report = ledger.report()
        result["finished_at_utc"] = _now()
        result["repair_cycles_used"] = repair_cycles
        result["additional_audits_used"] = additional_audits
        result["final_success"] = final_success
        result["budget"] = {
            "phase_cap_usd": runner.PHASE512_CAP_USD,
            "spent_run_usd": report.cost_usd,
            "spent_total_phase_usd": round(spent_before + report.cost_usd, 6),
            "remaining_phase_usd": round(
                runner.PHASE512_CAP_USD - (spent_before + report.cost_usd), 6
            ),
            "prior_total_spent_usd": runner.PRIOR_TOTAL_SPENT_USD,
            "total_approved_spent_usd": round(
                runner.PRIOR_TOTAL_SPENT_USD + spent_before + report.cost_usd, 6
            ),
            "total_approved_remaining_usd": round(
                runner.APPROVED_BUDGET_USD
                - (runner.PRIOR_TOTAL_SPENT_USD + spent_before + report.cost_usd),
                6,
            ),
            "ledger": {
                "calls": report.calls,
                "prompt_tokens": report.prompt_tokens,
                "completion_tokens": report.completion_tokens,
                "cached_tokens": report.cached_tokens,
                "cost_usd": report.cost_usd,
                "by_node": report.by_node,
                "by_model": report.by_model,
                "by_provider": report.by_provider,
            },
            "embedding_cost_usd": 0.0,
            "retries": max(0, report.calls - len(recorder.calls)),
            "note": (
                "Continuation used no-retry Legal-repair and Critic clients. Any retry or "
                "token-limit escalation is counted in the ledger and included in the budget."
            ),
        }
        result.setdefault("calls", []).extend(
            {
                "label": call.get("label"),
                "node": call.get("node"),
                "schema": call.get("schema"),
                "success": call.get("success"),
                "model": call.get("model"),
                "provider": call.get("provider"),
                "prompt_tokens": call.get("prompt_tokens"),
                "completion_tokens": call.get("completion_tokens"),
                "cost_usd": call.get("cost_usd"),
                "max_tokens_requested": call.get("max_tokens_requested"),
                "finish_reason": call.get("finish_reason"),
                "error": call.get("error"),
            }
            for call in recorder.calls
        )
        total_cost = round(spent_before + report.cost_usd, 6)
        if final_success:
            result["status"] = "passed"
            result["failure"] = ""
            result["final_revision"] = working_row_number
            result["workspace"] = runner._prepare_workspace(
                inputs=inputs,
                store=store,
                document=working_document,
                audit_payload=working_audit,
                snapshot=working_snapshot,
                result=result,
            )
            runner._save_run(
                store,
                sb.LIVE_RUN_ID,
                status="awaiting_approval",
                stage="approval",
                cost_usd=total_cost,
                current_version=working_row_number,
            )
        else:
            if not result.get("failure"):
                result["failure"] = (
                    "continuation did not reach an audit-pass and accepted final revision"
                )
            if result.get("status") not in {"failed", "halted"}:
                result["status"] = "failed"
            latest_number = store.latest_revision_number(sb.LIVE_RUN_ID)
            if latest_number:
                row = store.get_revision(sb.LIVE_RUN_ID, latest_number)
                if row is not None and row.document:
                    runner._render_rejected_candidate(row.document)
            runner._save_run(
                store,
                sb.LIVE_RUN_ID,
                status="failed",
                stage="critic",
                cost_usd=total_cost,
                current_version=latest_number,
                halt_reason=result.get("failure") or "continuation failed",
            )
        attempt_record["status"] = result.get("status", "unknown")
        attempt_record["finished_at_utc"] = result["finished_at_utc"]
        runner._write_budget(budget)
        verify = audit_trail.verify_audit_store(
            ROOT / inputs["config"]["run"]["artifacts_dir"]
        )
        result["audit_trail_verification"] = verify
        runner._write_json(runner.LIVE_RESULT_JSON, result)


if __name__ == "__main__":
    raise SystemExit(main())
