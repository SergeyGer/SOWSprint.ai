#!/usr/bin/env python3
"""Phase 5.12B-E controlled live runner for Scenario B.

Preflight (default, no model call): validate the offline fixtures and the separate
controlled-live configuration, bind the approved inputs by SHA-256, and compute a
conservative worst-case cost for the authorised sequence (one full generation, one
initial audit, up to two targeted repairs, up to two additional audits).

Live (`--live`): run one real Legal (Claude Opus 5.5) generation and a real Critic
(GPT-6.1-Terra) audit, optionally followed by targeted structured repairs and
re-audits. No reference SOW or expected verdict is given to either model. The run uses
a private Scenario B store / clarification database / audit-trail directory, never the
Scenario A run-0627ffc6a2ac history or the historical clarifications database. No
external Jira/Notion write, approval, publication or provisioning is made.
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import hashlib
import json
import os
import pathlib
import sys
from datetime import UTC, datetime
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from pypdf import PdfReader  # noqa: E402

from sowsprint.agents.nodes import AgentNodes, _snapshot  # noqa: E402
from sowsprint.config import LLMProvider, get_settings  # noqa: E402
from sowsprint.export.sow_pdf import render_sow_pdf  # noqa: E402
from sowsprint.llm.factory import build_llm_client  # noqa: E402
from sowsprint.models import RepairProposal, SOWDocument  # noqa: E402
from sowsprint.provisioning import ProvisioningLedger  # noqa: E402
from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_audit_trail as trail  # noqa: E402
from sowsprint.review import scenario_b_live as sbl  # noqa: E402
from sowsprint.review.audit_status import (  # noqa: E402
    audit_report_passed,
    unified_audit_status,
)
from sowsprint.review.clarification_workflow import ClarificationStore  # noqa: E402
from sowsprint.review.decisions import ReviewerDecisions  # noqa: E402
from sowsprint.review.pdf_consistency import verify_pdf_consistency  # noqa: E402
from sowsprint.review.repair import apply_proposal, parse_proposal_edits  # noqa: E402
from sowsprint.review.sow_review import workspace_review_state  # noqa: E402
from sowsprint.review.workflow import ApprovalLedger  # noqa: E402
from sowsprint.storage.store import RevisionRecord, RunRecord, RunStore  # noqa: E402
from sowsprint.telemetry import tracker  # noqa: E402
from sowsprint.tools.registry import ToolRegistry  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
PREFLIGHT_JSON = DOCS / "phase5.12b-preflight.json"
BUDGET_JSON = DOCS / "phase5.12b-budget.json"
LIVE_RESULT_JSON = DOCS / "phase5.12b-live-result.json"
WORKSPACE_DIR = DOCS / "phase5.12b-workspace"
FINAL_PDF = DOCS / "phase5.12b-final-sow.pdf"
REJECTED_PDF = DOCS / "phase5.12b-rejected-candidate.pdf"

PHASE512_CAP_USD = 5.0
APPROVED_BUDGET_USD = 24.0
PRIOR_TOTAL_SPENT_USD = 13.759397
DEFAULT_MAX_RETRIES = 1
GENERATION_MAX_RETRIES = 2


# --------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _write_json(path: pathlib.Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _sha_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sha_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _file_binding(path: pathlib.Path) -> dict[str, Any]:
    return {"path": str(path.relative_to(ROOT)), "sha256": _sha_file(path)}


def _load_budget() -> dict[str, Any]:
    if BUDGET_JSON.is_file():
        payload = json.loads(BUDGET_JSON.read_text(encoding="utf-8"))
        payload.setdefault("attempts", [])
        return payload
    return {
        "phase": "5.12B-E",
        "rules_version": sb.SCENARIO_B_RULES_VERSION,
        "cap_usd": PHASE512_CAP_USD,
        "spent_usd": 0.0,
        "remaining_usd": PHASE512_CAP_USD,
        "prior_total_spent_usd": PRIOR_TOTAL_SPENT_USD,
        "prior_remaining_usd": round(APPROVED_BUDGET_USD - PRIOR_TOTAL_SPENT_USD, 6),
        "approved_budget_usd": APPROVED_BUDGET_USD,
        "attempts": [],
    }


def _write_budget(payload: dict[str, Any]) -> None:
    payload["spent_usd"] = round(float(payload.get("spent_usd") or 0.0), 6)
    payload["remaining_usd"] = round(PHASE512_CAP_USD - payload["spent_usd"], 6)
    payload["prior_total_spent_usd"] = PRIOR_TOTAL_SPENT_USD
    payload["prior_remaining_usd"] = round(
        APPROVED_BUDGET_USD - PRIOR_TOTAL_SPENT_USD, 6
    )
    payload["total_approved_spent_usd"] = round(
        PRIOR_TOTAL_SPENT_USD + payload["spent_usd"], 6
    )
    payload["total_approved_remaining_usd"] = round(
        APPROVED_BUDGET_USD - payload["total_approved_spent_usd"], 6
    )
    _write_json(BUDGET_JSON, payload)


def _settings(*, max_retries: int, session_budget_usd: float) -> Any:
    base = get_settings()
    return base.model_copy(
        update={
            "llm_provider": LLMProvider.ANTHROPIC,
            "critic_provider": LLMProvider.OPENAI,
            "reasoning_model": "claude-sonnet-5-5",
            "fast_model": "claude-haiku-5-5",
            "legal_model": "claude-opus-5-5",
            "critic_model": "gpt-6.1-terra",
            "dry_run_integrations": True,
            "session_budget_usd": session_budget_usd,
            "max_retries": max_retries,
            "max_critic_retries": 2,
            "state_store_url": f"sqlite:///{ROOT / sb.LIVE_STORE_PATH}",
            "log_json": False,
        }
    )


def _settings_report(settings: Any) -> dict[str, Any]:
    return {
        "llm_provider": settings.llm_provider.value,
        "resolved_llm_provider": settings.resolved_llm_provider.value,
        "reasoning_model": settings.reasoning_model,
        "fast_model": settings.fast_model,
        "legal_model": settings.legal_model,
        "critic_model": settings.critic_model,
        "critic_provider": settings.critic_provider.value,
        "resolved_critic_provider": settings.resolved_critic_provider.value,
        "dry_run_integrations": settings.dry_run_integrations,
        "publication_mode": settings.publication_mode,
        "session_budget_usd": settings.session_budget_usd,
        "max_retries": settings.max_retries,
        "max_tokens": settings.max_tokens,
        "state_store_url": settings.state_store_url,
        "embedding_provider": settings.resolved_embedding_provider.value,
        "embedding_model": settings.embedding_model,
    }


class _NoStoreSettings:
    """Settings proxy for the in-memory Critic node: no run-store writes or acceptance."""

    def __init__(self, settings: Any) -> None:
        object.__setattr__(self, "_settings", settings)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._settings, name)

    @property
    def run_store(self) -> None:
        return None


# --------------------------------------------------------------------------------------
# Preflight
# --------------------------------------------------------------------------------------


def run_preflight(inputs: dict[str, Any], budget: dict[str, Any]) -> dict[str, Any]:
    offline = sb.validate_scenario_b()
    config = inputs["config"]
    live_config_errors = sb.validate_live_config(
        config,
        blueprint_fixture=inputs["blueprint_fixture"],
        commercial=inputs["commercial"],
        test_plan=inputs["test_plan"],
        semantic_matrix=inputs["semantic_matrix"],
    )
    base = get_settings()
    phase_spent = float(budget.get("spent_usd") or 0.0)
    estimate = sbl.build_budget_estimate(
        inputs,
        max_retries=DEFAULT_MAX_RETRIES,
        generation_max_retries=GENERATION_MAX_RETRIES,
        phase_spent_usd=phase_spent,
        phase_cap_usd=PHASE512_CAP_USD,
        approved_budget_usd=APPROVED_BUDGET_USD,
        prior_total_spent_usd=PRIOR_TOTAL_SPENT_USD,
    )
    evidence_block, evidence_result, _chunks = sbl.build_evidence(inputs)
    official_map = {
        "historical_runs_db": ROOT / "data" / "runs.db",
        "historical_clarifications_db": ROOT / "data" / "clarifications.db",
        "scenario_a_run_id": "run-0627ffc6a2ac",
        "scenario_b_live_runs_db": ROOT / sb.LIVE_STORE_PATH,
        "scenario_b_live_clarifications_db": ROOT / sb.LIVE_CLARIFICATION_DB,
    }
    preflight = {
        "phase": "5.12B-E",
        "generated_at_utc": _now(),
        "scenario_id": sb.SCENARIO_ID,
        "live_config_id": config.get("live_config_id"),
        "live_config_version": config.get("live_config_version"),
        "run_id": sb.LIVE_RUN_ID,
        "offline_validation": {
            "ok": offline.get("ok"),
            "errors": offline.get("errors") or [],
            "blueprint": offline.get("blueprint"),
            "semantic_verification": offline.get("semantic_verification"),
            "controlled_live_config": offline.get("controlled_live_config"),
        },
        "live_config_validation": {"ok": not live_config_errors, "errors": live_config_errors},
        "credentials": {
            "anthropic_configured": bool(base.has_anthropic),
            "openai_configured": bool(base.has_openai),
            "values_not_recorded": True,
        },
        "models_and_execution": config.get("models"),
        "approved_input_bindings": {
            "business-brief.json": _file_binding(
                ROOT / "docs" / "fin-509" / "scenario-b" / "business-brief.json"
            ),
            "technical-blueprint.json": _file_binding(
                ROOT / "docs" / "fin-509" / "scenario-b" / "technical-blueprint.json"
            ),
            "commercial-terms.json": _file_binding(
                ROOT / "docs" / "fin-509" / "scenario-b" / "commercial-terms.json"
            ),
            "synthetic-evidence-sources.json": _file_binding(
                ROOT / "docs" / "fin-509" / "scenario-b" / "synthetic-evidence-sources.json"
            ),
            "semantic-support-matrix.json": _file_binding(
                ROOT / "docs" / "fin-509" / "scenario-b" / "semantic-support-matrix.json"
            ),
            "controlled-live-config.json": _file_binding(
                ROOT / "docs" / "fin-509" / "scenario-b" / "controlled-live-config.json"
            ),
        },
        "store_isolation": {
            "paths": {key: str(value) for key, value in official_map.items()},
            "private_store_is_distinct": (
                official_map["scenario_b_live_runs_db"].resolve()
                != official_map["historical_runs_db"].resolve()
            ),
            "private_clarification_db_is_distinct": (
                official_map["scenario_b_live_clarifications_db"].resolve()
                != official_map["historical_clarifications_db"].resolve()
            ),
            "historical_run_id_not_used": official_map["scenario_a_run_id"]
            != sb.LIVE_RUN_ID,
        },
        "evidence": {
            "chunks": len(evidence_result.chunks),
            "evidence_block_sha256": _sha_text(evidence_block),
            "deterministic_evidence_injection": True,
        },
        "estimate": estimate,
        "fits_phase_cap": estimate["fits_phase_cap"],
        "fits_overall_budget": estimate["fits_overall_budget"],
        "ready_for_live": bool(
            offline.get("ok")
            and not live_config_errors
            and base.has_anthropic
            and base.has_openai
            and estimate["fits"]
        ),
        "external_writes": 0,
        "paid_calls_made_by_preflight": 0,
        "network_calls_made_by_preflight": 0,
    }
    _write_json(PREFLIGHT_JSON, preflight)
    return preflight


# --------------------------------------------------------------------------------------
# Live persistence and audit recording
# --------------------------------------------------------------------------------------


def _save_run(store: RunStore, run_id: str, *, status: str, stage: str, cost_usd: float,
              current_version: int, halt_reason: str = "") -> None:
    existing = store.get_run(run_id)
    now = _now()
    record = RunRecord(
        run_id=run_id,
        title="Scenario B Synthetic Customer Operations Platform — TEST ONLY",
        owner_id="scenario-b-live-owner",
        reviewer_id="",
        status=status,
        stage=stage,
        current_version=current_version,
        publication_mode="dry_run",
        jurisdiction="EU",
        brief="SYNTHETIC TEST FIXTURE — Scenario B controlled live generation; no real customer.",
        halt_reason=halt_reason,
        cost_usd=round(cost_usd, 6),
        created_at=existing.created_at if existing is not None else now,
        updated_at=now,
    )
    store.save_run(record)


def _save_revision(
    store: RunStore,
    *,
    run_id: str,
    number: int,
    document: dict[str, Any],
    audit_payload: dict[str, Any],
    snapshot: Any,
    status: str,
    reason: str,
    parent_number: int = 0,
    parent_digest: str = "",
    parent_audit_id: str = "",
) -> None:
    store.save_revision(
        RevisionRecord(
            run_id=run_id,
            number=number,
            snapshot_hash=snapshot.digest,
            audit_passed=audit_report_passed(audit_payload),
            audit_report=audit_payload,
            plan_hash=snapshot.plan_hash,
            mode="dry_run",
            destinations=list(snapshot.destinations),
            artifacts=[],
            document=document,
            parent_digest=parent_digest,
            parent_number=parent_number,
            parent_audit_id=parent_audit_id,
            audit_id=snapshot.audit_id,
            status=status,
            reason=reason,
            created_at=_now(),
        )
    )


def _finalise_audit(
    payload: dict[str, Any],
    *,
    standalone: dict[str, Any] | None = None,
    candidate: dict[str, Any] | None = None,
) -> dict[str, Any]:
    updated = copy.deepcopy(payload)
    if standalone is not None:
        updated["standalone_acceptance"] = standalone
    if candidate is not None:
        updated["candidate_acceptance"] = candidate
        updated["candidate_acceptance_status"] = candidate["candidate_acceptance_status"]
    updated.update(unified_audit_status(updated))
    updated["final_audit_verdict"] = {
        "passed": updated.get("passed"),
        "quality_score": updated.get("quality_score"),
        "findings_count": len(updated.get("findings") or []),
        "audit_execution_status": updated.get("audit_execution_status"),
        "document_quality_status": updated.get("document_quality_status"),
    }
    return updated


def _write_audit_trail(
    *,
    inputs: dict[str, Any],
    audit_payload: dict[str, Any],
    document: dict[str, Any],
    snapshot: Any,
    call: dict[str, Any] | None,
    attempt_number: int,
    revision_number: int,
    generation_call: dict[str, Any] | None,
) -> dict[str, Any]:
    trace = audit_payload.get("audit_trace") or {}
    identifiers = audit_payload.get("audit_identifiers") or {}
    raw_response = (
        str(call.get("raw_response_text") or "")
        if call is not None
        else str(trace.get("raw_response_text") or "")
    )
    request_messages = (
        call.get("messages") if call is not None else []
    )
    cost = {
        "prompt_tokens": int((call or {}).get("prompt_tokens") or 0),
        "completion_tokens": int((call or {}).get("completion_tokens") or 0),
        "cached_tokens": int((call or {}).get("cached_tokens") or 0),
        "cost_usd": round(float((call or {}).get("cost_usd") or 0.0), 6),
        "model": (call or {}).get("model") or identifiers.get("model"),
        "provider": (call or {}).get("provider") or identifiers.get("provider"),
    }
    required_headings = [
        str(entry["heading"]) for entry in inputs["semantic_matrix"].get("clauses") or []
    ]
    return trail.write_audit_record(
        ROOT / inputs["config"]["run"]["artifacts_dir"],
        audit_id=snapshot.audit_id,
        run_id=sb.LIVE_RUN_ID,
        revision_number=revision_number,
        attempt=attempt_number,
        input_document=document,
        blueprint=inputs["blueprint"],
        evidence_block=sbl.build_evidence(inputs)[0],
        template_rules={
            "rules_version": sbl.SCENARIO_B_RULES_VERSION,
            "live_config_id": inputs["config"].get("live_config_id"),
            "live_config_version": inputs["config"].get("live_config_version"),
            "semantic_verification_version": inputs["semantic_matrix"].get(
                "semantic_verification_version"
            ),
            "grounding_formula": "compute_grounding (unchanged)",
            "required_clause_headings": required_headings,
            "scenario_b_consistency_checks": list(sb.SCENARIO_B_CONSISTENCY_CHECKS),
            "offline_mock_audit_excluded": True,
            "reference_sow_excluded": True,
        },
        critic_request={
            "schema": (call or {}).get("schema") or "CritiqueReport",
            "node": (call or {}).get("node") or "critic",
            "model_requested": (call or {}).get("model_requested"),
            "max_tokens_requested": (call or {}).get("max_tokens_requested"),
            "messages": request_messages,
        },
        raw_response_text=raw_response,
        parsed_response=trace.get("raw_structured_response") or {},
        calibration=trace.get("calibration") or {},
        deterministic_checks=trace.get("deterministic_checks") or [],
        final_verdict=audit_payload,
        snapshot_digest=snapshot.digest,
        identifiers=identifiers,
        cost=cost,
        provenance={
            "generator": {
                "model": (generation_call or {}).get("model"),
                "provider": (generation_call or {}).get("provider"),
                "prompt_tokens": (generation_call or {}).get("prompt_tokens"),
                "completion_tokens": (generation_call or {}).get("completion_tokens"),
                "request_sha256": _sha_text(
                    json.dumps(
                        (generation_call or {}).get("messages") or [], sort_keys=True
                    )
                ),
            },
            "critic_request_sha256": _sha_text(
                json.dumps(request_messages, sort_keys=True)
            ),
            "raw_response_sha256": _sha_text(raw_response),
            "input_document_sha256": sb.canonical_digest(document),
            "live_path": "legal generation + real Critic audit + deterministic Scenario B checks",
            "no_reference_sow": True,
            "no_expected_verdict": True,
        },
    )


# --------------------------------------------------------------------------------------
# Live calls
# --------------------------------------------------------------------------------------


def _clarification_open(run_id: str) -> list[dict[str, Any]]:
    store = ClarificationStore(os.environ.get("SOWSPRINT_CLARIFICATION_DB"))
    try:
        return [
            {
                "request_id": request.request_id,
                "category": request.category,
                "location": request.location,
                "question": request.question,
                "status": request.status,
            }
            for request in store.open_requests(run_id)
        ]
    finally:
        store.close()


def _run_legal_generation(
    nodes: AgentNodes,
    state: dict[str, Any],
) -> dict[str, Any]:
    update = nodes.legal(state)
    return update


def _run_critic_audit(
    nodes: AgentNodes,
    state: dict[str, Any],
) -> dict[str, Any]:
    update = nodes.critic(state)
    return update


def _repair_proposal(
    *,
    client: Any,
    inputs: dict[str, Any],
    parent_document: dict[str, Any],
    parent_audit: dict[str, Any],
    clarification_answers: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    messages = sbl.scenario_b_repair_messages(
        inputs,
        critique=parent_audit,
        previous_draft=parent_document,
        clarification_answers=clarification_answers,
    )
    response = client.complete(
        messages,
        schema=RepairProposal,
        node="legal",
        tier="reasoning",
        max_tokens=sbl.LIVE_LEGAL_MAX_TOKENS,
    )
    proposal = response.parsed
    if not isinstance(proposal, RepairProposal):
        return {"stop": True, "reason": "Legal repair returned no valid RepairProposal"}
    if proposal.structural_rework_required:
        return {
            "stop": True,
            "reason": (
                "repair proposal requested structural rework, which is outside the authorised "
                "targeted-repair allowance; no full regeneration is permitted"
            ),
            "structural_rework_reason": proposal.structural_rework_reason,
        }
    if not proposal.edits:
        return {"stop": True, "reason": "repair proposal contained no targeted edits"}
    edits, malformed = parse_proposal_edits(
        [edit.model_dump() for edit in proposal.edits]
    )
    outcome = apply_proposal(parent_document, edits)
    if malformed:
        outcome = type(outcome)(
            candidate=outcome.candidate,
            applied=outcome.applied,
            rejected=(*outcome.rejected, *malformed),
            verifications=outcome.verifications,
        )
    if not outcome.applied:
        return {
            "stop": True,
            "reason": "no repair edit could be applied",
            "rejected": [
                {"reason": item.reason, "target": item.edit.target_clause_id}
                for item in outcome.rejected
            ],
            "proposal": proposal.model_dump(mode="json"),
        }
    pruned, citation_pruning = sbl.prune_irrelevant_citations(
        outcome.candidate, inputs["semantic_matrix"]
    )
    changed_clauses = {str(item.target_clause_id) for item in outcome.applied}
    changed_clauses.update(citation_pruning)
    return {
        "stop": False,
        "candidate": pruned,
        "applied": [
            {
                "finding_id": item.finding_id,
                "target_clause_id": item.target_clause_id,
                "required_correction": item.required_correction,
            }
            for item in outcome.applied
        ],
        "rejected": [
            {"reason": item.reason, "target": item.edit.target_clause_id}
            for item in outcome.rejected
        ],
        "citation_pruning": citation_pruning,
        "proposal": proposal.model_dump(mode="json"),
        "changed_clauses": sorted(changed_clauses),
    }


# --------------------------------------------------------------------------------------
# Live orchestration
# --------------------------------------------------------------------------------------


def run_live(inputs: dict[str, Any], budget: dict[str, Any], preflight: dict[str, Any]) -> int:
    if not preflight.get("ready_for_live"):
        print("PREFLIGHT_NOT_READY — no paid call made")
        return 2
    config = inputs["config"]
    evidence_block, evidence_result, _chunks = sbl.build_evidence(inputs)
    os.environ["SOWSPRINT_CLARIFICATION_DB"] = str(ROOT / sb.LIVE_CLARIFICATION_DB)
    (ROOT / sb.LIVE_STORE_PATH).parent.mkdir(parents=True, exist_ok=True)

    store = RunStore.from_url(f"sqlite:///{ROOT / sb.LIVE_STORE_PATH}")
    if store.get_run(sb.LIVE_RUN_ID) is not None or store.latest_revision_number(
        sb.LIVE_RUN_ID
    ) > 0:
        print(
            "LIVE_RUN_ALREADY_EXISTS — refusing to overwrite Scenario B live history"
        )
        return 2

    phase_remaining = round(PHASE512_CAP_USD - float(budget.get("spent_usd") or 0.0), 6)
    settings = _settings(
        max_retries=DEFAULT_MAX_RETRIES, session_budget_usd=phase_remaining
    )
    generation_settings = _settings(
        max_retries=GENERATION_MAX_RETRIES, session_budget_usd=phase_remaining
    )
    tracker.drop_ledger(sb.LIVE_SESSION_ID)
    ledger = tracker.get_ledger(sb.LIVE_SESSION_ID)
    ledger.budget_usd = phase_remaining
    spent_before = float(budget.get("spent_usd") or 0.0)
    run_started = _now()
    _save_run(
        store,
        sb.LIVE_RUN_ID,
        status="running",
        stage="legal",
        cost_usd=0.0,
        current_version=0,
    )
    attempt_record: dict[str, Any] = {
        "attempt_label": f"phase512b-live-{run_started}",
        "started_at_utc": run_started,
        "status": "running",
        "preflight_estimate": preflight.get("estimate"),
        "calls": [],
        "external_writes": 0,
    }
    budget.setdefault("attempts", []).append(attempt_record)

    def _record_budget_progress(call: dict[str, Any] | None = None) -> None:
        report = ledger.report()
        current = round(spent_before + report.cost_usd, 6)
        budget["spent_usd"] = current
        attempt_record["spent_usd"] = round(report.cost_usd, 6)
        attempt_record["remaining_phase_usd"] = round(PHASE512_CAP_USD - current, 6)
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
        _write_budget(budget)

    recorder = sbl.CallRecorder(on_call=_record_budget_progress)
    legal_generation_client = build_llm_client(
        sb.LIVE_SESSION_ID,
        generation_settings,
        provider=LLMProvider.ANTHROPIC,
        enable_fallback=False,
    )
    legal_repair_client = build_llm_client(
        sb.LIVE_SESSION_ID,
        settings,
        provider=LLMProvider.ANTHROPIC,
        enable_fallback=False,
    )
    critic_client = build_llm_client(
        sb.LIVE_SESSION_ID,
        settings,
        provider=LLMProvider.OPENAI,
        enable_fallback=False,
    )
    if (
        legal_generation_client.provider != "anthropic"
        or legal_repair_client.provider != "anthropic"
        or critic_client.provider != "openai"
    ):
        _save_run(
            store,
            sb.LIVE_RUN_ID,
            status="failed",
            stage="preflight",
            cost_usd=0.0,
            current_version=0,
            halt_reason="configured providers were not real; refusing offline fallback",
        )
        print("PROVIDER_NOT_REAL — no paid call made")
        return 3
    recorder.install("legal", legal_generation_client)
    recorder.install("legal", legal_repair_client)
    recorder.install("critic", critic_client)

    nodes = AgentNodes(
        sb.LIVE_SESSION_ID,
        client=legal_generation_client,
        pipeline=sbl.FixedEvidencePipeline(evidence_result),
        registry=ToolRegistry(),
        settings=_NoStoreSettings(settings),
    )
    nodes.critic_client = critic_client

    result: dict[str, Any] = {
        "phase": "5.12B-E",
        "scenario_id": sb.SCENARIO_ID,
        "run_id": sb.LIVE_RUN_ID,
        "started_at_utc": run_started,
        "status": "running",
        "preflight": preflight,
        "settings": _settings_report(settings),
        "generation_settings": _settings_report(generation_settings),
        "models": config.get("models"),
        "evidence_chunks": len(evidence_result.chunks),
        "evidence_block_sha256": _sha_text(evidence_block),
        "live_config_id": config.get("live_config_id"),
        "live_config_version": config.get("live_config_version"),
        "revisions": [],
        "repairs": [],
        "calls": [],
        "external_writes": 0,
        "workspace": {},
        "audit_trail_records": [],
        "failure": "",
    }
    repair_cycles = 0
    additional_audits = 0
    repairs_allowed = 2
    additional_audits_allowed = 2
    working_document: dict[str, Any] | None = None
    working_audit: dict[str, Any] | None = None
    working_row_number = 0
    working_snapshot: Any | None = None
    parent_document: dict[str, Any] | None = None
    parent_audit: dict[str, Any] | None = None
    parent_row_number = 0
    parent_snapshot: Any | None = None
    final_success = False
    repair_history: list[str] = []

    try:
        # ---- one full generation -------------------------------------------------
        state: dict[str, Any] = {
            "session_id": sb.LIVE_SESSION_ID,
            "run_id": sb.LIVE_RUN_ID,
            "scope": inputs["scope"],
            "blueprint": inputs["blueprint"],
            "jurisdiction": "EU",
            "evidence": evidence_block,
            "critique": None,
            "draft_sow": None,
            "tool_calls": inputs["test_plan"]["plan"]["calls"],
            "publication_mode": "dry_run",
            "auto_deploy": False,
            "status": "running",
            "stage": "triage",
            "route": "",
            "triage_rounds": 0,
            "critique_attempts": 0,
            "repair_target": "",
            "repair_history": [],
        }
        with sbl.scenario_b_prompt_patches(inputs):
            generation_update = _run_legal_generation(nodes, state)
        if not generation_update.get("draft_sow"):
            result["failure"] = (
                "Legal generation did not return a draft; "
                + "; ".join(generation_update.get("errors") or [])
            )
            result["status"] = "failed"
            return _finish_failure(
                store, budget, result, attempt_record, ledger, spent_before, 0
            )
        state.update(generation_update)
        generation_call = next(
            (call for call in reversed(recorder.calls) if call.get("label") == "legal"),
            None,
        )
        generated_at = _now()
        initial_document = sbl.normalize_generated_document(
            generation_update["draft_sow"],
            inputs,
            revision=0,
            generated_at=generated_at,
        )
        state["draft_sow"] = initial_document
        state["evidence"] = evidence_block
        state["critique"] = None
        state["critique_attempts"] = 0
        validation = sbl.validate_live_document(initial_document, inputs)
        result["initial_deterministic_validation"] = {
            "ok": validation["ok"],
            "errors": validation["errors"],
            "semantic": validation["semantic"],
            "consistency": validation["consistency"],
        }

        # ---- initial real full audit --------------------------------------------
        audit_start = len(recorder.calls)
        with sbl.scenario_b_prompt_patches(inputs):
            audit_update = _run_critic_audit(nodes, state)
        if not audit_update.get("critique"):
            result["failure"] = (
                "Critic audit did not return a report; "
                + "; ".join(audit_update.get("errors") or [])
            )
            result["status"] = "failed"
            return _finish_failure(
                store, budget, result, attempt_record, ledger, spent_before, 0
            )
        critic_call = next(
            (
                call
                for call in recorder.calls[audit_start:]
                if call.get("label") == "critic"
            ),
            None,
        )
        # One additional generation attempt is allowed on schema/provider failure; repairs use
        # the no-retry Legal client so the authorised repair ceiling remains bounded.
        nodes.client = legal_repair_client
        initial_audit = sbl.merge_scenario_b_checks(
            audit_update["critique"], initial_document, inputs
        )
        initial_snapshot = _snapshot(state)
        standalone = sbl.standalone_acceptance(
            document=initial_document, audit=initial_audit, live_inputs=inputs
        )
        initial_audit = _finalise_audit(initial_audit, standalone=standalone)
        initial_row_number = 1
        initial_status = "accepted" if standalone["accepted"] else "audited"
        initial_reason = (
            "standalone initial generation passed a complete real audit"
            if standalone["accepted"]
            else "initial generation did not pass the complete real audit"
        )
        initial_trail = _write_audit_trail(
            inputs=inputs,
            audit_payload=initial_audit,
            document=initial_document,
            snapshot=initial_snapshot,
            call=critic_call,
            attempt_number=1,
            revision_number=initial_row_number,
            generation_call=generation_call,
        )
        _save_revision(
            store,
            run_id=sb.LIVE_RUN_ID,
            number=initial_row_number,
            document=initial_document,
            audit_payload=initial_audit,
            snapshot=initial_snapshot,
            status=initial_status,
            reason=initial_reason,
        )
        result["revisions"].append(
            _revision_summary(
                number=initial_row_number,
                document=initial_document,
                audit_payload=initial_audit,
                snapshot=initial_snapshot,
                status=initial_status,
                reason=initial_reason,
                audit_trail_entry=initial_trail,
                parent_number=0,
                generation_call=generation_call,
                validation=validation,
            )
        )
        result["audit_trail_records"].append(initial_trail)
        working_document = initial_document
        working_audit = initial_audit
        working_row_number = initial_row_number
        working_snapshot = initial_snapshot
        parent_document = initial_document
        parent_audit = initial_audit
        parent_row_number = initial_row_number
        parent_snapshot = initial_snapshot
        final_success = bool(standalone["accepted"])
        pending = _clarification_open(sb.LIVE_RUN_ID)
        if pending:
            result["failure"] = "open customer clarification required"
            result["clarifications"] = pending
            result["status"] = "halted"
        if (
            not final_success
            and audit_report_passed(initial_audit) is True
            and not standalone["accepted"]
        ):
            result["failure"] = (
                "initial generation audit passed but deterministic live validation failed: "
                + "; ".join(validation.get("errors") or [])
            )
            result["status"] = "halted"

        # ---- targeted repair cycles --------------------------------------------
        while (
            not final_success
            and repair_cycles < repairs_allowed
            and additional_audits < additional_audits_allowed
            and working_document is not None
            and working_audit is not None
            and parent_document is not None
            and parent_audit is not None
            and not result.get("failure")
        ):
            audit_status = working_audit.get("audit_status")
            if audit_status not in ("PASS", "FAIL"):
                result["failure"] = (
                    f"audit execution is {audit_status}; no automatic repair from an "
                    "unverified audit"
                )
                result["status"] = "halted"
                break
            pending = _clarification_open(sb.LIVE_RUN_ID)
            if pending:
                result["failure"] = "open customer clarification required"
                result["clarifications"] = pending
                result["status"] = "halted"
                break
            repair_start = len(recorder.calls)
            repair = _repair_proposal(
                client=legal_repair_client,
                inputs=inputs,
                parent_document=parent_document,
                parent_audit=parent_audit,
            )
            repair_call = next(
                (
                    call
                    for call in recorder.calls[repair_start:]
                    if call.get("label") == "legal"
                ),
                None,
            )
            result["repairs"].append(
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
            candidate_raw = repair["candidate"]
            candidate_document = sbl.normalize_generated_document(
                candidate_raw,
                inputs,
                revision=candidate_revision,
                generated_at=_now(),
            )
            content_digest = _content_digest(candidate_document)
            if content_digest in repair_history:
                result["failure"] = "no progress: candidate content repeated a prior digest"
                result["status"] = "halted"
                break
            repair_history.append(content_digest)
            result["repairs"][-1]["candidate_document_sha256"] = sb.canonical_digest(
                candidate_document
            )

            candidate_validation = sbl.validate_live_document(candidate_document, inputs)
            candidate_state = dict(state)
            candidate_state["draft_sow"] = candidate_document
            candidate_state["critique"] = None
            candidate_state["critique_attempts"] = additional_audits + 1
            candidate_state["repair_history"] = list(repair_history)
            audit_start = len(recorder.calls)
            with sbl.scenario_b_prompt_patches(inputs):
                candidate_audit_update = _run_critic_audit(
                    nodes, candidate_state
                )
            if not candidate_audit_update.get("critique"):
                result["failure"] = (
                    "Critic audit of the repaired candidate did not return a report; "
                    + "; ".join(candidate_audit_update.get("errors") or [])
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
                candidate_audit_update["critique"], candidate_document, inputs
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
            candidate_audit = _finalise_audit(
                candidate_audit, candidate=acceptance
            )
            candidate_status = (
                "accepted" if acceptance["accepted"] else "rejected"
            )
            candidate_reason = acceptance["reason"]
            candidate_trail = _write_audit_trail(
                inputs=inputs,
                audit_payload=candidate_audit,
                document=candidate_document,
                snapshot=candidate_snapshot,
                call=candidate_critic_call,
                attempt_number=additional_audits + 1,
                revision_number=candidate_row_number,
                generation_call=generation_call,
            )
            _save_revision(
                store,
                run_id=sb.LIVE_RUN_ID,
                number=candidate_row_number,
                document=candidate_document,
                audit_payload=candidate_audit,
                snapshot=candidate_snapshot,
                status=candidate_status,
                reason=candidate_reason,
                parent_number=parent_row_number,
                parent_digest=parent_snapshot.digest if parent_snapshot else "",
                parent_audit_id=parent_snapshot.audit_id if parent_snapshot else "",
            )
            result["revisions"].append(
                _revision_summary(
                    number=candidate_row_number,
                    document=candidate_document,
                    audit_payload=candidate_audit,
                    snapshot=candidate_snapshot,
                    status=candidate_status,
                    reason=candidate_reason,
                    audit_trail_entry=candidate_trail,
                    parent_number=parent_row_number,
                    generation_call=generation_call,
                    validation=candidate_validation,
                    candidate_acceptance=acceptance,
                )
            )
            result["audit_trail_records"].append(candidate_trail)
            if acceptance["accepted"] and audit_report_passed(candidate_audit) is True:
                final_success = True
                working_document = candidate_document
                working_audit = candidate_audit
                working_row_number = candidate_row_number
                working_snapshot = candidate_snapshot
                break
            if acceptance["accepted"]:
                # The candidate becomes the working revision for the next repair, but the
                # document-quality audit still fails, so it is not a final success.
                working_document = candidate_document
                working_audit = candidate_audit
                working_row_number = candidate_row_number
                working_snapshot = candidate_snapshot
                parent_document = candidate_document
                parent_audit = candidate_audit
                parent_row_number = candidate_row_number
                parent_snapshot = candidate_snapshot
                result["failure"] = ""
                if additional_audits >= additional_audits_allowed or repair_cycles >= repairs_allowed:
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
            # Candidate rejected: the next repair starts from the parent, never the rejected
            # candidate. Stop when no specific defect was removed.
            if not acceptance["removed"]:
                result["failure"] = (
                    "no progress: Candidate Acceptance reported no removed defect"
                )
                result["status"] = "halted"
                break
            if additional_audits >= additional_audits_allowed or repair_cycles >= repairs_allowed:
                result["failure"] = (
                    "remaining authorised repair/audit allowance exhausted with a rejected "
                    "candidate"
                )
                result["status"] = "failed"
                break

        result["repair_cycles_used"] = repair_cycles
        result["additional_audits_used"] = additional_audits
        result["final_success"] = final_success
        if final_success and working_document is not None and working_audit is not None:
            result["status"] = "passed"
            result["failure"] = ""
            result["final_revision"] = working_row_number
            final_paths = _prepare_workspace(
                inputs=inputs,
                store=store,
                document=working_document,
                audit_payload=working_audit,
                snapshot=working_snapshot,
                result=result,
            )
            result["workspace"] = final_paths
            _save_run(
                store,
                sb.LIVE_RUN_ID,
                status="awaiting_approval",
                stage="approval",
                cost_usd=ledger.report().cost_usd,
                current_version=working_row_number,
            )
        else:
            if result["status"] == "running":
                result["status"] = "failed"
            result["status"] = result["status"] if result.get("failure") else "failed"
            latest_number = store.latest_revision_number(sb.LIVE_RUN_ID)
            latest_document = None
            if latest_number:
                row = store.get_revision(sb.LIVE_RUN_ID, latest_number)
                latest_document = row.document if row is not None else None
            if latest_document:
                _render_rejected_candidate(latest_document)
            _save_run(
                store,
                sb.LIVE_RUN_ID,
                status="failed",
                stage="critic",
                cost_usd=ledger.report().cost_usd,
                current_version=latest_number,
                halt_reason=result.get("failure") or "live run did not reach final success",
            )
        return 0
    finally:
        recorder.restore()
        _record_budget_progress()
        report = ledger.report()
        result["finished_at_utc"] = _now()
        result["budget"] = {
            "phase_cap_usd": PHASE512_CAP_USD,
            "spent_run_usd": report.cost_usd,
            "spent_total_phase_usd": round(spent_before + report.cost_usd, 6),
            "remaining_phase_usd": round(
                PHASE512_CAP_USD - (spent_before + report.cost_usd), 6
            ),
            "prior_total_spent_usd": PRIOR_TOTAL_SPENT_USD,
            "total_approved_spent_usd": round(
                PRIOR_TOTAL_SPENT_USD + spent_before + report.cost_usd, 6
            ),
            "total_approved_remaining_usd": round(
                APPROVED_BUDGET_USD
                - (PRIOR_TOTAL_SPENT_USD + spent_before + report.cost_usd),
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
            "token_limit_increases": (
                "not separately observable; any retry is counted in retries and its cost is "
                "included in the ledger total"
            ),
            "note": (
                "The generation client allowed one additional attempt; the Critic and "
                "targeted-repair clients used no retry or offline fallback. Every retry or "
                "token-limit escalation is included in the ledger cost and the pre-call "
                "budget guard remained the hard stop."
            ),
        }
        result["calls"] = [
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
        ]
        attempt_record["status"] = result.get("status", "unknown")
        attempt_record["finished_at_utc"] = result["finished_at_utc"]
        attempt_record["result_summary"] = {
            "status": result.get("status"),
            "final_success": result.get("final_success", False),
            "failure": result.get("failure", ""),
            "repair_cycles_used": result.get("repair_cycles_used", 0),
            "additional_audits_used": result.get("additional_audits_used", 0),
        }
        if not result.get("final_success", False):
            result["status"] = result.get("status") if result.get("failure") else "failed"
        _write_budget(budget)
        trail_verify = trail.verify_audit_store(
            ROOT / config["run"]["artifacts_dir"]
        )
        result["audit_trail_verification"] = trail_verify
        _write_json(LIVE_RESULT_JSON, result)


def _content_digest(document: dict[str, Any]) -> str:
    material = copy.deepcopy(document)
    material.pop("revision", None)
    material.pop("generated_at", None)
    return sb.canonical_digest(material)


def _revision_summary(
    *,
    number: int,
    document: dict[str, Any],
    audit_payload: dict[str, Any],
    snapshot: Any,
    status: str,
    reason: str,
    audit_trail_entry: dict[str, Any],
    parent_number: int,
    generation_call: dict[str, Any] | None,
    validation: dict[str, Any],
    candidate_acceptance: dict[str, Any] | None = None,
) -> dict[str, Any]:
    findings = audit_payload.get("findings") or []
    return {
        "number": number,
        "document_revision_field": int(document.get("revision") or 0),
        "document_sha256": sb.canonical_digest(document),
        "snapshot_digest": snapshot.digest,
        "audit_id": snapshot.audit_id,
        "audit_status": audit_payload.get("audit_status"),
        "five_statuses": {
            "audit_execution_status": audit_payload.get("audit_execution_status"),
            "document_quality_status": audit_payload.get("document_quality_status"),
            "candidate_acceptance_status": audit_payload.get(
                "candidate_acceptance_status"
            ),
            "human_approval_status": audit_payload.get("human_approval_status"),
            "publication_eligibility": audit_payload.get("publication_eligibility"),
        },
        "quality_score": audit_payload.get("quality_score"),
        "raw_quality_score": audit_payload.get("raw_quality_score"),
        "grounding_ratio": audit_payload.get("grounding_ratio"),
        "hallucination_score": audit_payload.get("hallucination_score"),
        "findings_count": len(findings),
        "blocking_findings_count": sum(
            1
            for finding in findings
            if str(finding.get("severity") or "").lower() in {"high", "critical"}
        ),
        "findings": findings,
        "standalone_acceptance": audit_payload.get("standalone_acceptance"),
        "candidate_acceptance": candidate_acceptance
        if candidate_acceptance is not None
        else audit_payload.get("candidate_acceptance"),
        "status": status,
        "reason": reason,
        "parent_number": parent_number,
        "audit_trail_entry_id": audit_trail_entry.get("audit_entry_id"),
        "audit_trail_path": audit_trail_entry.get("directory"),
        "deterministic_validation": {
            "ok": validation.get("ok"),
            "errors": validation.get("errors") or [],
            "semantic": validation.get("semantic"),
            "consistency": validation.get("consistency"),
        },
        "generation_call": {
            key: (generation_call or {}).get(key)
            for key in (
                "model",
                "provider",
                "prompt_tokens",
                "completion_tokens",
                "cost_usd",
            )
        },
    }


def _render_rejected_candidate(document: dict[str, Any]) -> None:
    with contextlib.suppress(Exception):
        render_sow_pdf(
            SOWDocument.model_validate(document),
            REJECTED_PDF,
            status_note="SCENARIO B CONTROLLED LIVE — REJECTED CANDIDATE — NOT APPROVED",
        )


def _finish_failure(
    store: RunStore,
    budget: dict[str, Any],
    result: dict[str, Any],
    attempt_record: dict[str, Any],
    ledger: Any,
    spent_before: float,
    current_version: int,
) -> int:
    result["status"] = "failed"
    result["finished_at_utc"] = _now()
    result["budget"] = {
        "phase_cap_usd": PHASE512_CAP_USD,
        "spent_run_usd": ledger.report().cost_usd,
        "spent_total_phase_usd": round(spent_before + ledger.report().cost_usd, 6),
        "remaining_phase_usd": round(
            PHASE512_CAP_USD - (spent_before + ledger.report().cost_usd), 6
        ),
        "total_approved_remaining_usd": round(
            APPROVED_BUDGET_USD - (PRIOR_TOTAL_SPENT_USD + spent_before + ledger.report().cost_usd),
            6,
        ),
    }
    _save_run(
        store,
        sb.LIVE_RUN_ID,
        status="failed",
        stage="legal",
        cost_usd=ledger.report().cost_usd,
        current_version=current_version,
        halt_reason=result.get("failure") or "live run failed",
    )
    _write_json(LIVE_RESULT_JSON, result)
    return 0


def _prepare_workspace(
    *,
    inputs: dict[str, Any],
    store: RunStore,
    document: dict[str, Any],
    audit_payload: dict[str, Any],
    snapshot: Any,
    result: dict[str, Any],
) -> dict[str, Any]:
    WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    render_sow_pdf(
        SOWDocument.model_validate(document),
        FINAL_PDF,
        status_note="SCENARIO B CONTROLLED LIVE — TEST ONLY — NOT APPROVED — NOT PUBLISHED",
    )
    reader = PdfReader(str(FINAL_PDF))
    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    pdf_check = verify_pdf_consistency(
        document,
        pdf_text,
        expected_schedules=["Schedule 1", "Schedule 2"],
    )
    workspace_sow = WORKSPACE_DIR / "sow.json"
    workspace_pdf = WORKSPACE_DIR / "sow.pdf"
    workspace_audit = WORKSPACE_DIR / "audit-report.json"
    workspace_revisions = WORKSPACE_DIR / "revision-history.json"
    workspace_review = WORKSPACE_DIR / "review-approval.json"
    workspace_dry_run = WORKSPACE_DIR / "jira-notion-dry-run.json"
    _write_json(workspace_sow, document)
    workspace_pdf.write_bytes(FINAL_PDF.read_bytes())
    _write_json(workspace_audit, audit_payload)
    revisions = []
    for number in range(1, store.latest_revision_number(sb.LIVE_RUN_ID) + 1):
        row = store.get_revision(sb.LIVE_RUN_ID, number)
        if row is None:
            continue
        revisions.append(
            {
                "number": row.number,
                "snapshot_hash": row.snapshot_hash,
                "audit_id": row.audit_id,
                "status": row.status,
                "reason": row.reason,
                "audit_passed": row.audit_passed,
                "parent_number": row.parent_number,
                "parent_digest": row.parent_digest,
                "parent_audit_id": row.parent_audit_id,
                "audit_summary": {
                    "audit_status": (row.audit_report or {}).get("audit_status"),
                    "quality_score": (row.audit_report or {}).get("quality_score"),
                    "grounding_ratio": (row.audit_report or {}).get("grounding_ratio"),
                    "hallucination_score": (row.audit_report or {}).get(
                        "hallucination_score"
                    ),
                    "findings_count": len((row.audit_report or {}).get("findings") or []),
                    "candidate_acceptance_status": (row.audit_report or {}).get(
                        "candidate_acceptance_status"
                    ),
                    "human_approval_status": (row.audit_report or {}).get(
                        "human_approval_status"
                    ),
                    "publication_eligibility": (row.audit_report or {}).get(
                        "publication_eligibility"
                    ),
                },
            }
        )
    _write_json(
        workspace_revisions,
        {
            "run_id": sb.LIVE_RUN_ID,
            "final_revision": result.get("final_revision"),
            "revisions": revisions,
            "repairs": result.get("repairs") or [],
        },
    )

    review_db = ROOT / "data" / "scenario_b_live" / "review_workflow.db"
    ReviewerDecisions(review_db)
    approval_ledger = ApprovalLedger(review_db)
    approvals = approval_ledger.approvals(sb.LIVE_RUN_ID)
    workspace_state = workspace_review_state(
        decisions_path=review_db,
        approvals_path=review_db,
        review_id=sb.LIVE_RUN_ID,
        revision=snapshot.digest,
        critique=audit_payload,
    )
    provisioning = ProvisioningLedger(
        ROOT / "data" / "scenario_b_live" / "provisioning.db"
    )
    review_payload = {
        "run_id": sb.LIVE_RUN_ID,
        "review_id": sb.LIVE_RUN_ID,
        "scenario_id": sb.SCENARIO_ID,
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — SCENARIO B REVIEW & APPROVAL STATE — PENDING REAL HUMAN "
            "DECISION"
        ),
        "final_revision": result.get("final_revision"),
        "snapshot_digest": snapshot.digest,
        "audit_id": snapshot.audit_id,
        "audit_status": audit_payload.get("audit_status"),
        "five_statuses": {
            "audit_execution_status": audit_payload.get("audit_execution_status"),
            "document_quality_status": audit_payload.get("document_quality_status"),
            "candidate_acceptance_status": audit_payload.get(
                "candidate_acceptance_status"
            ),
            "human_approval_status": audit_payload.get("human_approval_status"),
            "publication_eligibility": audit_payload.get("publication_eligibility"),
        },
        "approval_status": "PENDING_REAL_HUMAN_APPROVAL",
        "approval_recorded": bool(approvals),
        "recorded_approvals": list(approvals),
        "workspace_review_state": workspace_state,
        "review_db": str(review_db.relative_to(ROOT)),
        "runs_db": sb.LIVE_STORE_PATH,
        "provisioning_confirmed": provisioning.confirmed(
            sb.LIVE_RUN_ID, snapshot.digest
        ),
        "approval_instruction": (
            "A real Workspace user must review the final audit and record an approval bound to "
            "this exact snapshot digest. No approval has been recorded or fabricated. "
            "Provisioning requires a separate confirmation bound to the same revision."
        ),
        "external_writes": 0,
        "jira_notion_calls": 0,
    }
    _write_json(workspace_review, review_payload)

    plan = inputs["test_plan"]
    preview = sb.dry_run_preview(plan)
    dry_run_payload = {
        "run_id": sb.LIVE_RUN_ID,
        "environment": plan.get("environment"),
        "dry_run": plan.get("dry_run"),
        "live_execution_allowed": plan.get("live_execution_allowed"),
        "external_calls_executed": plan.get("external_calls_executed"),
        "planned_counts": plan.get("counts"),
        "preview_count": len(preview),
        "preview": preview,
        "owner_authorisation_required": plan.get("owner_authorisation_required"),
        "note": (
            "Actual planned object counts from the fixed TEST ONLY Jira/Notion dry-run plan. "
            "No external API call and no credential use occurred."
        ),
    }
    _write_json(workspace_dry_run, dry_run_payload)
    _write_json(
        WORKSPACE_DIR / "README.md",
        {
            "run_id": sb.LIVE_RUN_ID,
            "status": "SCENARIO B CONTROLLED LIVE — FINAL CANDIDATE — PENDING REAL HUMAN REVIEW",
            "files": [
                "sow.json",
                "sow.pdf",
                "audit-report.json",
                "revision-history.json",
                "review-approval.json",
                "jira-notion-dry-run.json",
            ],
            "approval": "No human approval, publication, provisioning or external write was made.",
        },
    )
    return {
        "directory": str(WORKSPACE_DIR.relative_to(ROOT)),
        "sow_json": str(workspace_sow.relative_to(ROOT)),
        "sow_pdf": str(workspace_pdf.relative_to(ROOT)),
        "audit_report": str(workspace_audit.relative_to(ROOT)),
        "revision_history": str(workspace_revisions.relative_to(ROOT)),
        "review_approval": str(workspace_review.relative_to(ROOT)),
        "jira_notion_dry_run": str(workspace_dry_run.relative_to(ROOT)),
        "final_pdf": str(FINAL_PDF.relative_to(ROOT)),
        "pdf_consistency": pdf_check,
        "review_state": review_payload,
    }


# --------------------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="make the authorised paid calls; without this flag only preflight runs",
    )
    args = parser.parse_args(argv)
    inputs = sbl.load_live_inputs()
    budget = _load_budget()
    preflight = run_preflight(inputs, budget)
    print(
        json.dumps(
            {
                "ready_for_live": preflight["ready_for_live"],
                "offline_validation_ok": preflight["offline_validation"]["ok"],
                "live_config_errors": preflight["live_config_validation"]["errors"],
                "credentials": preflight["credentials"],
                "fits_phase_cap": preflight["fits_phase_cap"],
                "fits_overall_budget": preflight["fits_overall_budget"],
                "worst_case_usd": preflight["estimate"]["worst_case_usd"],
                "remaining_phase_usd": preflight["estimate"][
                    "phase_remaining_before_usd"
                ],
                "prepaid_calls": 0,
            },
            indent=2,
        )
    )
    if not preflight["ready_for_live"]:
        return 2
    if not args.live:
        return 0
    return run_live(inputs, budget, preflight)


if __name__ == "__main__":
    raise SystemExit(main())
