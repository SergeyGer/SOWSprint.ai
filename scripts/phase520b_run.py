#!/usr/bin/env python3
"""Phase 5.20B runner for exactly three frozen-Revision-8 Critic audits.

Default mode verifies the frozen preflight and budget without making any call.  ``--live``
performs exactly one pre-assigned primary and two independent diagnostic Critic calls on the
single frozen Revision 9, writes the freeze/audit pairs to the audit trail, records actual
cost, persists Revision 9 as accepted only when all three audits pass, and otherwise persists
it rejected.  No Legal, repair, regeneration, retry, integration or external write is made.
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import json
import os
import pathlib
import re
import sys
import tempfile
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import phase520b_common as common  # noqa: E402
from pypdf import PdfReader  # noqa: E402

from sowsprint.agents.nodes import AgentNodes  # noqa: E402
from sowsprint.config import LLMProvider  # noqa: E402
from sowsprint.export.sow_pdf import render_sow_pdf  # noqa: E402
from sowsprint.llm.factory import build_llm_client  # noqa: E402
from sowsprint.models import CritiqueReport, SOWDocument  # noqa: E402
from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_audit_trail as trail  # noqa: E402
from sowsprint.review import scenario_b_live as sbl  # noqa: E402
from sowsprint.review import scenario_b_phase520b_mandate as mandate  # noqa: E402
from sowsprint.review.audit_status import (  # noqa: E402
    QUALITY_PASS_THRESHOLD,
    audit_report_passed,
    unified_audit_status,
)
from sowsprint.review.pdf_consistency import verify_pdf_consistency  # noqa: E402
from sowsprint.review.report import (  # noqa: E402
    ExportAuditRow,
    ExportRow,
    build_export,
    write_docx,
    write_pdf,
)
from sowsprint.storage.store import RevisionRecord, RunStore  # noqa: E402
from sowsprint.telemetry import tracker  # noqa: E402
from sowsprint.tools.registry import ToolRegistry  # noqa: E402

DOCS = common.DOCS
CANDIDATE_JSON = common.CANDIDATE_JSON
AUDIT_ROOT = common.AUDIT_ROOT
RUNS_DB = common.RUNS_DB
CLARIFICATION_DB = common.CLARIFICATION_DB
BUDGET_LEDGER_JSON = common.BUDGET_LEDGER
PREFLIGHT_JSON = common.PREFLIGHT_JSON
BASELINE_JSON = common.BASELINE_JSON
AUTHORISATION_JSON = common.AUTHORISATION_JSON
LIVE_RESULT_JSON = common.LIVE_RESULT_JSON
BUDGET_SUMMARY_JSON = common.BUDGET_SUMMARY_JSON
AUDIT_REPORT_JSON = common.AUDIT_REPORT_JSON
COMPARISON_JSON = common.COMPARISON_JSON
COMPARISON_MD = common.COMPARISON_MD
FINDINGS_JSON = common.FINDINGS_JSON
HISTORICAL_AFTER_JSON = common.HISTORICAL_AFTER_JSON
ACCEPTED_PDF = common.ACCEPTED_PDF
REJECTED_PDF = common.REJECTED_PDF
FINAL_WORD = common.FINAL_WORD
REVIEW_REPORT_PDF = common.REVIEW_REPORT_PDF
REVIEW_REPORT_DOCX = common.REVIEW_REPORT_DOCX
DRY_RUN_PLAN_JSON = common.DRY_RUN_PLAN_JSON
EVIDENCE_SUMMARY_JSON = common.EVIDENCE_SUMMARY_JSON
ACCEPTANCE_PACK_JSON = DOCS / "phase5.20b-acceptance-pack.json"
DISCREPANCY_JSON = DOCS / "phase5.20b-discrepancy-analysis.json"
DISCREPANCY_MD = DOCS / "phase5.20b-discrepancy-analysis.md"
AUDITED_INPUT_PDF = common.AUDITED_INPUT_PDF

PHASE = common.PHASE
REVISION_NUMBER = common.REVISION_NUMBER
PARENT_REVISION_NUMBER = common.PARENT_REVISION_NUMBER
CRITIC_MODEL = common.CRITIC_MODEL
CRITIC_PROVIDER = common.CRITIC_PROVIDER
CRITIC_CALLS_AUTHORISED = common.CRITIC_CALLS_AUTHORISED
PHASE_CAP_USD = common.PHASE_CAP_USD
APPROVED_BUDGET_USD = common.APPROVED_BUDGET_USD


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
# Preflight and budget guards
# --------------------------------------------------------------------------------------


def _budget_snapshot() -> dict[str, Any]:
    ledger = common.read_json(BUDGET_LEDGER_JSON)
    cap = float(ledger.get("cap_usd") or 0.0)
    spent = float(ledger.get("spent_usd") or 0.0)
    total_spent = float(ledger.get("total_approved_spent_usd") or 0.0)
    phase_attempts = [
        item
        for item in ledger.get("attempts") or []
        if str(item.get("phase") or "") == PHASE
    ]
    phase_spent = round(
        sum(float(item.get("spent_usd") or 0.0) for item in phase_attempts), 6
    )
    return {
        "continuation_cap_usd": cap,
        "continuation_spent_usd": spent,
        "continuation_remaining_usd": round(cap - spent, 6),
        "phase_spent_usd": phase_spent,
        "phase_remaining_usd": round(PHASE_CAP_USD - phase_spent, 6),
        "phase_attempt_count": len(phase_attempts),
        "total_approved_spent_usd": total_spent,
        "total_approved_remaining_usd": round(APPROVED_BUDGET_USD - total_spent, 6),
    }


def _authorization_inner() -> tuple[dict[str, Any], dict[str, Any]]:
    payload = common.read_json(AUTHORISATION_JSON)
    inner = payload.get("authorization") if isinstance(payload, dict) else None
    if isinstance(inner, dict):
        return inner, payload
    return payload, {"authorization": payload}


def _artifact_consistency_check(context: dict[str, Any]) -> dict[str, Any]:
    candidate = common.read_json(CANDIDATE_JSON)
    checks: dict[str, bool] = {}
    checks["candidate_document_sha"] = (
        sb.canonical_digest(candidate.get("document") or {})
        == candidate.get("document_sha256")
    )
    pdf_path = ROOT / str((candidate.get("pdf") or {}).get("path") or "")
    checks["candidate_pdf_sha"] = (
        pdf_path.is_file()
        and common.sha_file(pdf_path) == (candidate.get("pdf") or {}).get("sha256")
    )
    word_path = ROOT / str((candidate.get("word_surface") or {}).get("path") or "")
    checks["candidate_word_sha"] = (
        word_path.is_file()
        and common.sha_file(word_path)
        == (candidate.get("word_surface") or {}).get("sha256")
    )
    request_payload = common.read_json(common.REQUEST_PATH)
    _prepared, request = common.prepare_with_schema_and_request(
        context["inputs"], context["candidate"], context["evidence_block"]
    )
    checks["request_canonical_sha"] = (
        common.canonical(request)
        == request_payload.get("critic_request_sha256")
        == mandate.FROZEN_REQUEST_SHA256
    )
    checks["frozen_snapshot"] = (
        context["snapshot"].digest == mandate.FROZEN_SNAPSHOT_DIGEST
    )
    checks["frozen_document"] = (
        context["candidate_sha256"] == mandate.FROZEN_DOCUMENT_SHA256
    )
    return {"ok": all(checks.values()), "checks": checks}


def _mandate_data(context: dict[str, Any]) -> dict[str, Any]:
    config = common.read_json(common.CONFIG_PATH)
    authorization, _wrapper = _authorization_inner()
    candidate = common.read_json(CANDIDATE_JSON)
    request_artifact = common.read_json(common.REQUEST_PATH)
    _prepared, prepared_request = common.prepare_with_schema_and_request(
        context["inputs"], context["candidate"], context["evidence_block"]
    )
    frozen = request_artifact.get("critic_request_sha256")
    prepared_check = {
        "ok": bool(
            common.a1.verify_prepared_request(prepared_request, frozen)["ok"]
            and common.a1.verify_pre_call(prepared_request, frozen, config=config)["ok"]
        ),
        "prepared_sha256": frozen,
        "frozen_sha256": frozen,
    }
    return {
        "authorization": authorization,
        "config": config,
        "ledger": common.read_json(BUDGET_LEDGER_JSON),
        "candidate": candidate,
        "candidate_document_sha256": candidate.get("document_sha256"),
        "candidate_file_sha256": common.sha_file(CANDIDATE_JSON),
        "evidence_sha256": common.sha_file(common.EVIDENCE_PATH),
        "expected_audit_group_id": (config.get("live_authorisation") or {}).get(
            "audit_group_id"
        ),
        "snapshot_digest": context["snapshot"].digest,
        "checks": common.read_json(DOCS / "phase5.20a1-checks.json"),
        "historical": common.read_json(
            DOCS / "phase5.20a1-historical-repro.json"
        ),
        "request_artifact": request_artifact,
        "request_check": request_artifact.get("checks"),
        "prepared_request_check": prepared_check,
        "artifact_consistency_check": _artifact_consistency_check(context),
        "projected_worst_case_total_usd": authorization.get(
            "projected_worst_case_total_usd"
        ),
        "projected_worst_case_per_call_usd": authorization.get(
            "projected_worst_case_per_call_usd"
        ),
        "config_file_sha256": common.sha_file(common.CONFIG_PATH),
        "request_file_sha256": common.sha_file(common.REQUEST_PATH),
    }


def _validate_call(
    context: dict[str, Any], *, audit_ordinal: int, audit_role: str
) -> dict[str, Any]:
    data = _mandate_data(context)
    result = mandate.validate_call_mandate(
        **data,
        call_ordinal=audit_ordinal,
        journal_path=common.MANDATE_JOURNAL,
    )
    artifact = {
        **{key: value for key, value in result.items() if key != "blockers"},
        "generated_at_utc": common.now(),
        "audit_ordinal": audit_ordinal,
        "audit_role": audit_role,
        "validator": "scenario_b_phase520b_mandate.validate_call_mandate",
    }
    common.write_json(
        DOCS / f"phase5.20b-mandate-preflight-{audit_ordinal}.json", artifact
    )
    return result


def _verify_preflight(
    preflight: dict[str, Any],
    context: dict[str, Any],
    *,
    allowed_revision_9_entries: int,
    allowed_phase_attempts: int,
    require_no_open_clarifications: bool = True,
) -> dict[str, Any]:
    checks: dict[str, bool] = {}
    errors: list[str] = []

    def check(name: str, condition: bool, error: str = "") -> None:
        checks[name] = bool(condition)
        if not condition:
            errors.append(error or name)

    check("preflight_ready", preflight.get("ready_for_live") is True, "preflight is not ready")
    approved = preflight.get("approved_inputs") or {}
    for name, binding in approved.items():
        path = ROOT / str(binding.get("path") or "")
        check(
            f"input_{name}",
            path.is_file() and common.sha_file(path) == binding.get("sha256"),
            f"input changed since preflight: {name}",
        )
    artifact_binding = (preflight.get("candidate") or {}).get("artifact") or {}
    check(
        "candidate_artifact_file",
        common.sha_file(CANDIDATE_JSON) == artifact_binding.get("sha256"),
        "candidate artifact file changed since preflight",
    )
    check(
        "candidate_document",
        context["candidate_sha256"] == preflight["candidate"]["document_sha256"],
        "candidate document hash changed since preflight",
    )
    check(
        "snapshot_digest",
        context["snapshot"].digest == preflight["snapshot"]["digest"]
        and context["snapshot"].audit_id == preflight["snapshot"]["audit_id"],
        "snapshot changed since preflight",
    )
    check(
        "audit_group",
        preflight["audit_group_id"] == common.audit_group_id(context),
        "audit group id changed since preflight",
    )
    prepared, request = common.prepare_with_schema_and_request(
        context["inputs"], context["candidate"], context["evidence_block"]
    )
    check(
        "prompt_request",
        common.canonical(request) == preflight["critic_prompt"]["request_sha256"],
        "Critic request changed since preflight",
    )
    check(
        "prompt_sha",
        common.canonical(request) == preflight["critic_prompt"]["prompt_sha256"],
        "Critic prompt hash changed since preflight",
    )
    check(
        "evidence_block",
        common.sha_text(context["evidence_block"])
        == preflight["evidence"]["evidence_block_sha256"],
        "evidence block changed since preflight",
    )
    parent_now = context["parent_separation"]
    parent_then = preflight["parent"]["separation"]
    for key in (
        "parent_audit_inputs_byte_identical",
        "parent_audit_input_hashes_equal",
        "parent_audit_documents_equal",
        "matches_declared_parent_input",
        "matches_declared_parent_document",
        "primary_verdict_is_0022",
        "text_source_is_0022",
    ):
        check(f"parent_{key}", parent_now.get(key) == parent_then.get(key) is True, f"parent check changed: {key}")
    check(
        "parent_primary_verdict_entry",
        preflight["parent"]["primary_verdict_entry_id"]
        == common.PARENT_PRIMARY_ENTRY_ID,
        "parent primary verdict entry is not 0022",
    )
    check(
        "parent_text_source_entry",
        preflight["parent"]["document_text_source_entry_id"]
        == common.PARENT_TEXT_SOURCE_ENTRY_ID,
        "parent text source entry is not 0022",
    )
    baseline = common.read_json(BASELINE_JSON)
    before = preflight.get("baseline") or {}
    check(
        "baseline_file",
        common.sha_file(BASELINE_JSON) == (before.get("path") or {}).get("sha256"),
        "protected baseline changed since preflight",
    )
    comparison = common.compare_historical(baseline, common.historical_state())
    check("historical_invariants", comparison["ok"], "; ".join(comparison["errors"]))
    ledger = common.read_json(BUDGET_LEDGER_JSON)
    authorisations = [
        item
        for item in ledger.get("phase_authorisations") or []
        if str(item.get("phase") or "") == PHASE
    ]
    auth = authorisations[0] if len(authorisations) == 1 else {}
    expected_auth = preflight["authorisation"]["entry"]
    check("budget_authorisation_exists", bool(auth), "Phase 5.20B authorisation row missing")
    for key in (
        "authorisation_id",
        "additional_cap_usd",
        "critic_calls_authorised",
        "primary_audits",
        "diagnostic_audits",
        "prior_total_spent_usd",
        "overall_remaining_before_usd",
        "document_sha256",
        "audit_group_id",
    ):
        check(
            f"budget_authorisation_{key}",
            auth.get(key) == expected_auth.get(key),
            f"budget authorisation field changed: {key}",
        )
    check(
        "budget_prior_attempts",
        (ledger.get("attempts") or [])[: len(baseline["budget_prior"]["attempts"])]
        == baseline["budget_prior"]["attempts"],
        "historical budget attempts changed",
    )
    budget = _budget_snapshot()
    check(
        "phase_attempt_count",
        budget["phase_attempt_count"] == allowed_phase_attempts,
        "unexpected Phase 5.20B attempt count",
    )
    worst_case = float(preflight["critic_prompt"]["worst_case_per_call_usd"])
    check(
        "budget_phase_available",
        worst_case <= budget["phase_remaining_usd"] + 1e-9,
        "worst-case call cost exceeds remaining Phase 5.20B cap",
    )
    check(
        "budget_overall_available",
        worst_case <= budget["total_approved_remaining_usd"] + 1e-9,
        "worst-case call cost exceeds overall remaining budget",
    )
    records = trail.list_audit_records(AUDIT_ROOT)
    revision_entries = [
        record["audit_entry_id"]
        for record in records
        if int((record.get("identifiers") or {}).get("revision") or 0) == REVISION_NUMBER
    ]
    check(
        "revision_9_entry_count",
        len(revision_entries) == allowed_revision_9_entries,
        f"unexpected Revision 9 audit entries: {revision_entries}",
    )
    if require_no_open_clarifications:
        check(
            "open_clarifications_zero",
            not common.open_clarification_ids(),
            "open Scenario B clarifications exist",
        )
    check(
        "historical_audit_store_verifies",
        bool(trail.verify_audit_store(AUDIT_ROOT).get("ok")),
        "audit trail verification failed",
    )
    return {
        "ok": not errors,
        "checks": checks,
        "errors": errors,
        "budget": budget,
        "prepared_message_count": len(prepared),
    }


# --------------------------------------------------------------------------------------
# Freeze, call and audit-trail writing
# --------------------------------------------------------------------------------------


def _freeze_audit(
    context: dict[str, Any],
    preflight: dict[str, Any],
    *,
    audit_ordinal: int,
    audit_role: str,
    attempt_number: int | None = None,
    attempt_authorization_id: str | None = None,
) -> dict[str, Any]:
    inputs = context["inputs"]
    candidate = context["candidate"]
    snapshot = context["snapshot"]
    input_pdf = common.AUDITED_INPUT_PDF
    if not input_pdf.is_file():
        raise RuntimeError("frozen Revision 9 input PDF is missing")
    if common.sha_file(input_pdf) != preflight["candidate"]["pdf"]["sha256"]:
        raise RuntimeError("frozen Revision 9 input PDF changed since preflight")
    request = preflight.get("_request")
    if request is None:
        _, request = common.prepare_with_schema_and_request(
            inputs, candidate, context["evidence_block"]
        )
    freeze = trail.write_input_freeze_record(
        AUDIT_ROOT,
        audit_id=snapshot.audit_id,
        run_id=sb.LIVE_RUN_ID,
        revision_number=REVISION_NUMBER,
        attempt=audit_ordinal,
        input_document=candidate,
        blueprint=inputs["blueprint"],
        evidence_block=context["evidence_block"],
        template_rules=common.template_rules(inputs),
        critic_request=request,
        snapshot_digest=snapshot.digest,
        identifiers={
            "run_id": sb.LIVE_RUN_ID,
            "session_id": common.CRITIC_SESSION_IDS[audit_ordinal],
            "revision": REVISION_NUMBER,
            "audit_role": audit_role,
            "audit_ordinal": audit_ordinal,
            "primary_or_diagnostic": audit_role,
            "audit_group_id": common.audit_group_id(context),
            "audit_id": snapshot.audit_id,
            "snapshot_hash": snapshot.digest,
            "model": CRITIC_MODEL,
            "provider": CRITIC_PROVIDER,
            "document_sha256": context["candidate_sha256"],
            "input_pdf_sha256": common.sha_file(input_pdf),
            "parent_primary_audit_entry_id": common.PARENT_PRIMARY_ENTRY_ID,
            "parent_text_source_audit_entry_id": common.PARENT_TEXT_SOURCE_ENTRY_ID,
            "parent_audit_inputs_byte_identical": True,
            "phase_audit_calls": CRITIC_CALLS_AUTHORISED,
            "phase520b_authorisation_id": common.PHASE_AUTHORISATION_ID,
            **(
                {
                    "attempt": int(attempt_number),
                    "attempt_authorization_id": str(attempt_authorization_id),
                }
                if attempt_number is not None and attempt_authorization_id
                else {}
            ),
        },
        cost_guard={
            "model": CRITIC_MODEL,
            "input_tokens_estimate": preflight["critic_prompt"]["input_tokens_estimate"],
            "max_output_tokens": preflight["critic_prompt"]["max_output_tokens"],
            "worst_case_per_call_usd": preflight["critic_prompt"][
                "worst_case_per_call_usd"
            ],
            "phase_cap_usd": PHASE_CAP_USD,
            "phase_spent_before_call_usd": _budget_snapshot()["phase_spent_usd"],
            "phase_remaining_before_call_usd": _budget_snapshot()[
                "phase_remaining_usd"
            ],
            "overall_remaining_before_call_usd": _budget_snapshot()[
                "total_approved_remaining_usd"
            ],
            "audit_ordinal": audit_ordinal,
            "audit_role": audit_role,
            "authorised_calls": CRITIC_CALLS_AUTHORISED,
        },
        extra_files={
            "input-pdf.pdf": input_pdf.read_bytes(),
            "candidate.json": CANDIDATE_JSON.read_bytes(),
            "preflight.json": PREFLIGHT_JSON.read_bytes(),
            "authorization.json": AUTHORISATION_JSON.read_bytes(),
            "controlled-live-config-v1.9.0-pending.json": (
                common.CONFIG_PATH.read_bytes()
            ),
            "technical-blueprint.json": (
                common.SCENARIO_B / "technical-blueprint.json"
            ).read_bytes(),
            "commercial-terms-v5.20A1-1.json": (
                common.SCENARIO_B / "commercial-terms-v5.20A1-1.json"
            ).read_bytes(),
            "semantic-support-matrix-v5.20A1-1.json": (
                common.SCENARIO_B / "semantic-support-matrix-v5.20A1-1.json"
            ).read_bytes(),
            "jira-notion-test-plan.json": (
                common.SCENARIO_B / "jira-notion-test-plan.json"
            ).read_bytes(),
            "business-brief.json": (
                common.SCENARIO_B / "business-brief.json"
            ).read_bytes(),
            "synthetic-evidence-sources.json": (
                common.SCENARIO_B / "synthetic-evidence-sources.json"
            ).read_bytes(),
            "synthetic-confirmations.json": (
                common.SCENARIO_B / "synthetic-confirmations.json"
            ).read_bytes(),
            "phase5.20a-owner-decisions.json": (
                DOCS / "phase5.20a-owner-decisions.json"
            ).read_bytes(),
            "phase5.20a1-checks.json": (
                DOCS / "phase5.20a1-checks.json"
            ).read_bytes(),
            "revision-8-to-9-diff.json": (
                DOCS / "phase5.20a1-revision-9-diff.json"
            ).read_bytes(),
            "phase5.20a1-critic-request.json": (
                common.REQUEST_PATH
            ).read_bytes(),
            "phase5.20a1-evidence.txt": (
                common.EVIDENCE_PATH
            ).read_bytes(),
        },
        provenance={
            "phase": PHASE,
            "purpose": "freeze exact Revision 9 inputs and request before an authorised paid audit call",
            "audit_ordinal": audit_ordinal,
            "audit_role": audit_role,
            "audit_group_id": common.audit_group_id(context),
            "critic_prompt_sha256": preflight["critic_prompt"]["prompt_sha256"],
            "system_instructions_sha256": preflight["critic_prompt"][
                "system_instructions_sha256"
            ],
            "template_rules_sha256": preflight["critic_prompt"][
                "template_rules_sha256"
            ],
            "parent": preflight["parent"]["separation"],
            "parent_primary_audit_entry_id": common.PARENT_PRIMARY_ENTRY_ID,
            "parent_text_source_audit_entry_id": common.PARENT_TEXT_SOURCE_ENTRY_ID,
            "parent_primary_verdict": preflight["parent"]["separation"][
                "primary_verdict"
            ],
            "parent_document_text_source": preflight["parent"]["separation"][
                "document_text_source"
            ],
            "phase520b_authorisation_id": common.PHASE_AUTHORISATION_ID,
            "attempt": attempt_number,
            "attempt_authorization_id": attempt_authorization_id,
            "effective_config_version": inputs["config"].get("live_config_version"),
            "rules_version": sbl.SCENARIO_B_RULES_VERSION,
            "severity_rules_version": common.template_rules(inputs)[
                "severity_rules_version"
            ],
            "quality_pass_threshold": QUALITY_PASS_THRESHOLD,
            "grounding_pass_threshold": QUALITY_PASS_THRESHOLD,
            "open_clarifications": 0,
            "no_reference_sow": True,
            "no_expected_verdict": True,
            "no_mock_audit": True,
            "legal_calls": 0,
            "repairs": 0,
            "full_regeneration": False,
            "additional_audits": 0,
            "external_writes": 0,
        },
    )
    summary = {
        "phase": PHASE,
        "generated_at_utc": common.now(),
        "audit_entry_id": freeze["audit_entry_id"],
        "audit_id": snapshot.audit_id,
        "snapshot_digest": snapshot.digest,
        "document_sha256": context["candidate_sha256"],
        "input_document_file_sha256": freeze["input_document_sha256"],
        "blueprint_sha256": freeze["blueprint_sha256"],
        "evidence_block_sha256": freeze["evidence_block_sha256"],
        "critic_request_sha256": freeze["critic_request_sha256"],
        "critic_prompt_sha256": preflight["critic_prompt"]["prompt_sha256"],
        "template_rules_sha256": freeze["files"]["template-rules.json"],
        "input_pdf": preflight["candidate"]["pdf"],
        "input_pdf_file_sha256": freeze["files"]["input-pdf.pdf"],
        "files": freeze["files"],
        "directory": freeze["directory"],
        "provenance_path": freeze["path"],
        "immutable": True,
        "paid_calls_made_before_freeze": _budget_snapshot()["phase_attempt_count"],
        "audit_ordinal": audit_ordinal,
        "audit_role": audit_role,
        "audit_group_id": common.audit_group_id(context),
        "model": CRITIC_MODEL,
        "provider": CRITIC_PROVIDER,
        "worst_case_per_call_usd": preflight["critic_prompt"][
            "worst_case_per_call_usd"
        ],
        "budget": _budget_snapshot(),
        "parent_primary_audit_entry_id": common.PARENT_PRIMARY_ENTRY_ID,
        "parent_text_source_audit_entry_id": common.PARENT_TEXT_SOURCE_ENTRY_ID,
    }
    common.write_json(common.INPUT_FREEZE_SUMMARY[audit_ordinal], summary)
    return {
        "summary": summary,
        "record": freeze,
        "request": request,
        "roles_verified": summary["audit_role"] == common.AUDIT_ROLES[audit_ordinal],
    }


def _save_call_capture(
    call: dict[str, Any] | None,
    *,
    context: dict[str, Any],
    preflight: dict[str, Any],
    freeze_summary: dict[str, Any],
    audit_ordinal: int,
    audit_role: str,
    error: str = "",
) -> None:
    payload = {
        "phase": PHASE,
        "captured_at_utc": common.now(),
        "audit_id": context["snapshot"].audit_id,
        "snapshot_digest": context["snapshot"].digest,
        "revision": REVISION_NUMBER,
        "audit_ordinal": audit_ordinal,
        "audit_role": audit_role,
        "model_requested": CRITIC_MODEL,
        "model_reported": (call or {}).get("model"),
        "provider_requested": CRITIC_PROVIDER,
        "provider_reported": (call or {}).get("provider"),
        "cost_usd": (call or {}).get("cost_usd"),
        "prompt_tokens": (call or {}).get("prompt_tokens"),
        "completion_tokens": (call or {}).get("completion_tokens"),
        "cached_tokens": (call or {}).get("cached_tokens"),
        "finish_reason": (call or {}).get("finish_reason"),
        "success": (call or {}).get("success"),
        "error": (call or {}).get("error") or error,
        "freeze_entry_id": freeze_summary.get("audit_entry_id"),
        "request": {
            "schema": (call or {}).get("schema"),
            "node": (call or {}).get("node"),
            "model_requested": (call or {}).get("model_requested"),
            "max_tokens_requested": (call or {}).get("max_tokens_requested"),
            "messages": (call or {}).get("messages") or [],
        },
        "raw_response_text": str((call or {}).get("raw_response_text") or ""),
        "freeze_prompt_sha256": preflight["critic_prompt"]["prompt_sha256"],
    }
    with contextlib.suppress(Exception):
        common.write_json(common.CALL_CAPTURE[audit_ordinal], payload)


def _call_critic(
    context: dict[str, Any],
    preflight: dict[str, Any],
    freeze: dict[str, Any],
    *,
    audit_ordinal: int,
    audit_role: str,
    session_budget_usd: float,
) -> dict[str, Any]:
    inputs = context["deep_inputs"]
    settings = common.settings_for(session_budget_usd=session_budget_usd)
    session_id = common.CRITIC_SESSION_IDS[audit_ordinal]
    # The node's legacy clarification writer does not attach provenance.  Point
    # it at a scratch database during the call; the exact findings are written
    # to the live clarification store afterwards with source_revision=9 and
    # the audit entry/role provenance by the runner.
    previous_clarification_db = os.environ.get("SOWSPRINT_CLARIFICATION_DB")
    scratch_clarifications = (
        pathlib.Path(tempfile.gettempdir()) / "phase520b-clarifications-scratch.db"
    )
    with contextlib.suppress(FileNotFoundError):
        scratch_clarifications.unlink()
    os.environ["SOWSPRINT_CLARIFICATION_DB"] = str(scratch_clarifications)
    critic_client = build_llm_client(
        session_id,
        settings,
        provider=LLMProvider.OPENAI,
        enable_fallback=False,
    )
    if critic_client.provider != CRITIC_PROVIDER:
        raise RuntimeError("configured Critic provider did not resolve to the real OpenAI client")
    recorder = sbl.CallRecorder(
        on_call=lambda call: _save_call_capture(
            call,
            context=context,
            preflight=preflight,
            freeze_summary=freeze["summary"],
            audit_ordinal=audit_ordinal,
            audit_role=audit_role,
        )
    )
    recorder.install("critic", critic_client)
    tracker.drop_ledger(session_id)
    ledger = tracker.get_ledger(session_id)
    ledger.budget_usd = session_budget_usd
    nodes = AgentNodes(
        session_id,
        client=critic_client,
        pipeline=sbl.FixedEvidencePipeline(context["evidence_result"]),
        registry=ToolRegistry(),
        settings=_NoStoreSettings(settings),
    )
    nodes.critic_client = critic_client
    state = common.build_state(
        inputs,
        context["deep_candidate"],
        context["evidence_block"],
        session_id=session_id,
    )
    try:
        with sbl.scenario_b_prompt_patches(inputs):
            # Reproduce the exact outgoing messages without touching the network;
            # the paid call is only made when they match the frozen request SHA.
            import sowsprint.agents.nodes as nodes_module

            pre_call_messages = nodes_module.build_critic_messages(
                state.get("draft_sow") or {},
                state.get("evidence") or "",
                str(state.get("jurisdiction") or "EU"),
                blueprint=state.get("blueprint"),
                attempt=int(state.get("critique_attempts", 0)),
                required_clauses=nodes_module._required_clause_headings(
                    str(state.get("jurisdiction") or "EU")
                ),
            )
            pre_call_prepared = sbl.prepare_with_schema(
                pre_call_messages, CritiqueReport
            )
            pre_call_request = common.critic_request(pre_call_prepared)
            frozen_request_sha = preflight["critic_prompt"]["request_sha256"]
            if common.canonical(pre_call_request) != frozen_request_sha:
                raise RuntimeError(
                    "pre-call Critic request does not match the frozen request SHA"
                )
            audit_update = nodes.critic(state)
    finally:
        recorder.restore()
        if previous_clarification_db is None:
            os.environ.pop("SOWSPRINT_CLARIFICATION_DB", None)
        else:
            os.environ["SOWSPRINT_CLARIFICATION_DB"] = previous_clarification_db
    report = ledger.report()
    return {
        "update": audit_update,
        "calls": list(recorder.calls),
        "report": report.model_dump(mode="json"),
        "finished_at_utc": common.now(),
        "session_id": session_id,
        "audit_ordinal": audit_ordinal,
        "audit_role": audit_role,
        "settings": {
            "critic_model": settings.critic_model,
            "critic_provider": settings.critic_provider.value,
            "resolved_critic_provider": settings.resolved_critic_provider.value,
            "max_retries": settings.max_retries,
            "session_budget_usd": settings.session_budget_usd,
        },
    }


def _finalise_audit(payload: dict[str, Any], acceptance: dict[str, Any]) -> dict[str, Any]:
    updated = copy.deepcopy(payload)
    updated["candidate_acceptance"] = acceptance
    updated["candidate_acceptance_status"] = acceptance["candidate_acceptance_status"]
    updated.update(unified_audit_status(updated))
    updated["final_audit_verdict"] = {
        "passed": updated.get("passed"),
        "quality_score": updated.get("quality_score"),
        "findings_count": len(updated.get("findings") or []),
        "audit_execution_status": updated.get("audit_execution_status"),
        "document_quality_status": updated.get("document_quality_status"),
    }
    return updated


def _failure_audit(
    *, reason: str, audit_identifiers: dict[str, Any] | None = None
) -> dict[str, Any]:
    return {
        "passed": False,
        "quality_score": 0.0,
        "raw_quality_score": 0.0,
        "grounding_ratio": 0.0,
        "hallucination_score": 0.0,
        "summary": "",
        "findings": [],
        "findings_complete": False,
        "degraded": True,
        "degradation_reason": reason,
        "audit_status": "ERROR",
        "audit_status_reason": reason,
        "audit_execution_status": "ERROR",
        "document_quality_status": "FAIL",
        "candidate_acceptance_status": "REJECTED",
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
        "audit_identifiers": audit_identifiers or {},
        "audit_trace": {
            "errors": [reason],
            "deterministic_checks": [],
            "calibration": {},
            "normalization": {},
        },
        "audit_error": reason,
        "candidate_acceptance": {
            "accepted": False,
            "reason": reason,
            "candidate_acceptance_status": "REJECTED",
        },
        "final_audit_verdict": {
            "passed": False,
            "quality_score": 0.0,
            "findings_count": 0,
            "audit_execution_status": "ERROR",
            "document_quality_status": "FAIL",
        },
    }


def _write_audit_entry(
    *,
    context: dict[str, Any],
    preflight: dict[str, Any],
    final_audit: dict[str, Any],
    call: dict[str, Any] | None,
    freeze: dict[str, Any],
    audit_ordinal: int,
    audit_role: str,
    call_payload: dict[str, Any] | None,
) -> dict[str, Any]:
    inputs = context["inputs"]
    snapshot = context["snapshot"]
    trace = final_audit.get("audit_trace") or {}
    actual_request = {
        "schema": (call or {}).get("schema") or "CritiqueReport",
        "node": (call or {}).get("node") or "critic",
        "model_requested": (call or {}).get("model_requested") or CRITIC_MODEL,
        "max_tokens_requested": (call or {}).get("max_tokens_requested")
        or sbl.LIVE_CRITIC_MAX_TOKENS,
        "messages": (call or {}).get("messages")
        or (freeze["request"].get("messages") or []),
    }
    actual_prompt_messages = [
        {"role": str(message.get("role")), "content": str(message.get("content"))}
        for message in actual_request["messages"]
    ]
    freeze_prompt_messages = [
        {"role": str(message.get("role")), "content": str(message.get("content"))}
        for message in freeze["request"].get("messages") or []
    ]
    raw_response = str((call or {}).get("raw_response_text") or "")
    identifiers = {
        **(final_audit.get("audit_identifiers") or {}),
        "audit_role": audit_role,
        "audit_ordinal": audit_ordinal,
        "primary_or_diagnostic": audit_role,
        "audit_group_id": common.audit_group_id(context),
        "phase_audit_calls": CRITIC_CALLS_AUTHORISED,
        "phase520b_authorisation_id": common.PHASE_AUTHORISATION_ID,
        "parent_primary_audit_entry_id": common.PARENT_PRIMARY_ENTRY_ID,
        "parent_text_source_audit_entry_id": common.PARENT_TEXT_SOURCE_ENTRY_ID,
        "parent_audit_inputs_byte_identical": True,
        "model_requested": CRITIC_MODEL,
        "provider_requested": CRITIC_PROVIDER,
        "model_reported": (call or {}).get("model"),
        "provider_reported": (call or {}).get("provider"),
        "freeze_entry_id": freeze["summary"]["audit_entry_id"],
    }
    cost = {
        "prompt_tokens": int((call or {}).get("prompt_tokens") or 0),
        "completion_tokens": int((call or {}).get("completion_tokens") or 0),
        "cached_tokens": int((call or {}).get("cached_tokens") or 0),
        "cost_usd": round(float((call or {}).get("cost_usd") or 0.0), 6),
        "model": (call or {}).get("model") or CRITIC_MODEL,
        "provider": (call or {}).get("provider") or CRITIC_PROVIDER,
        "model_requested": CRITIC_MODEL,
        "provider_requested": CRITIC_PROVIDER,
    }
    return trail.write_audit_record(
        AUDIT_ROOT,
        audit_id=snapshot.audit_id,
        run_id=sb.LIVE_RUN_ID,
        revision_number=REVISION_NUMBER,
        attempt=audit_ordinal,
        input_document=context["candidate"],
        blueprint=inputs["blueprint"],
        evidence_block=context["evidence_block"],
        template_rules=common.template_rules(inputs),
        critic_request=actual_request,
        raw_response_text=raw_response,
        parsed_response=trace.get("raw_structured_response") or {},
        calibration=trace.get("calibration") or {},
        deterministic_checks=trace.get("deterministic_checks") or [],
        final_verdict=final_audit,
        snapshot_digest=snapshot.digest,
        identifiers=identifiers,
        cost=cost,
        provenance={
            "phase": PHASE,
            "audit_ordinal": audit_ordinal,
            "audit_role": audit_role,
            "audit_group_id": common.audit_group_id(context),
            "authorisation_id": common.PHASE_AUTHORISATION_ID,
            "effective_config_version": inputs["config"].get("live_config_version"),
            "generator": {
                "type": "deterministic_revision_9_owner_decisions",
                "function": "sowsprint.review.scenario_b_revision9_a1",
                "llm_calls": 0,
                "network_calls": 0,
                "full_regeneration": False,
                "parent_revision": PARENT_REVISION_NUMBER,
                "document_sha256": context["candidate_sha256"],
            },
            "parent": {
                "revision": PARENT_REVISION_NUMBER,
                "primary_verdict_entry_id": common.PARENT_PRIMARY_ENTRY_ID,
                "document_text_source_entry_id": common.PARENT_TEXT_SOURCE_ENTRY_ID,
                "audit_id": context["parent_store"].audit_id,
                "snapshot_digest": context["parent_store"].snapshot_hash,
                "separation": context["parent_separation"],
            },
            "freeze": {
                "audit_entry_id": freeze["summary"]["audit_entry_id"],
                "critic_prompt_sha256": freeze["summary"]["critic_prompt_sha256"],
                "critic_request_sha256": freeze["summary"]["critic_request_sha256"],
                "input_pdf_sha256": freeze["summary"]["input_pdf"]["sha256"],
                "input_pdf_trail_file_sha256": freeze["summary"][
                    "input_pdf_file_sha256"
                ],
                "freeze_provenance_sha256": common.sha_file(
                    pathlib.Path(str(freeze["summary"]["provenance_path"]))
                ),
            },
            "critic_request_sha256": common.canonical(actual_prompt_messages),
            "critic_request_matches_freeze": common.canonical(actual_prompt_messages)
            == common.canonical(freeze_prompt_messages),
            "raw_response_sha256": common.sha_text(raw_response),
            "input_document_sha256": sb.canonical_digest(context["candidate"]),
            "blueprint_sha256": common.sha_file(
                common.SCENARIO_B / "technical-blueprint.json"
            ),
            "rules_version": sbl.SCENARIO_B_RULES_VERSION,
            "semantic_verification_version": inputs["semantic_matrix"].get(
                "semantic_verification_version"
            ),
            "commercial_record_version": inputs["commercial"].get(
                "commercial_record_version"
            ),
            "live_config_version": inputs["config"].get("live_config_version"),
            "open_clarifications": 0,
            "no_reference_sow": True,
            "no_expected_verdict": True,
            "no_mock_audit": True,
            "legal_calls": 0,
            "targeted_repair_calls": 0,
            "additional_full_audits_after_this": 0,
            "external_writes": 0,
            "cost_guard": {
                "worst_case_per_call_usd": preflight["critic_prompt"][
                    "worst_case_per_call_usd"
                ],
                "phase_cap_usd": PHASE_CAP_USD,
                "session_budget_usd": (call_payload or {}).get("settings", {}).get(
                    "session_budget_usd"
                ),
            },
        },
    )


def _create_live_clarifications(
    *,
    final_audit: dict[str, Any],
    audit_entry_id: str,
    audit_role: str,
) -> list[str]:
    """Create live clarification rows with Revision 9 provenance from findings."""
    findings = list(final_audit.get("findings") or [])
    if not findings:
        return []
    from sowsprint.review.acceptance import finding_key
    from sowsprint.review.clarification_workflow import ClarificationStore

    os.environ["SOWSPRINT_CLARIFICATION_DB"] = str(CLARIFICATION_DB)
    store = ClarificationStore()
    try:
        store.requests_from_findings(
            sb.LIVE_RUN_ID,
            findings,
            [finding_key(finding) for finding in findings],
            source_revision=REVISION_NUMBER,
            origin=(
                f"Revision {REVISION_NUMBER}, {audit_role} audit {audit_entry_id}; "
                "new audit finding"
            ),
            audit_entry_id=audit_entry_id,
            audit_role=audit_role,
        )
        open_rows = store.open_requests(sb.LIVE_RUN_ID)
        return [str(row.request_id) for row in open_rows]
    finally:
        store.close()


def _finding_origin_map(final_audit: dict[str, Any]) -> dict[tuple[str, str, str], dict[str, Any]]:
    mapping: dict[tuple[str, str, str], dict[str, Any]] = {}
    classifications = (
        (final_audit.get("candidate_acceptance") or {}).get("finding_classification") or []
    )
    for item in classifications:
        finding = item.get("finding") if isinstance(item, dict) else None
        if not isinstance(finding, dict):
            continue
        key = (
            str(finding.get("location") or ""),
            str(finding.get("description") or ""),
            str(finding.get("category") or ""),
        )
        mapping[key] = item
    return mapping


def _audit_entry_summary(
    *,
    ordinal: int,
    role: str,
    final_audit: dict[str, Any],
    call: dict[str, Any] | None,
    audit_entry: dict[str, Any],
    freeze: dict[str, Any],
    attempt: dict[str, Any],
) -> dict[str, Any]:
    return {
        "audit_ordinal": ordinal,
        "audit_role": role,
        "audit_entry_id": audit_entry["audit_entry_id"],
        "freeze_entry_id": freeze["summary"]["audit_entry_id"],
        "audit_id": audit_entry.get("audit_id"),
        "snapshot_digest": audit_entry.get("snapshot_digest"),
        "audit_group_id": (
            "audit-group-" + str(audit_entry.get("snapshot_digest"))[:16]
            if audit_entry.get("snapshot_digest")
            else None
        ),
        "identifier": audit_entry.get("provenance", {}).get("critic_request_sha256"),
        "call": {
            key: (call or {}).get(key)
            for key in (
                "model",
                "provider",
                "prompt_tokens",
                "completion_tokens",
                "cached_tokens",
                "cost_usd",
                "max_tokens_requested",
                "finish_reason",
                "success",
                "error",
            )
        },
        "model_requested": CRITIC_MODEL,
        "provider_requested": CRITIC_PROVIDER,
        "spent_usd": attempt.get("spent_usd"),
        "phase520b_remaining_after_usd": attempt.get("phase520b_remaining_after_usd"),
        "quality_score": final_audit.get("quality_score"),
        "raw_quality_score": final_audit.get("raw_quality_score"),
        "grounding_ratio": final_audit.get("grounding_ratio"),
        "hallucination_score": final_audit.get("hallucination_score"),
        "findings": final_audit.get("findings") or [],
        "blocking_findings_count": _findings_blocking(final_audit.get("findings") or []),
        "advisory_findings_count": len(final_audit.get("findings") or [])
        - _findings_blocking(final_audit.get("findings") or []),
        "audit_status": final_audit.get("audit_status"),
        "audit_execution_status": final_audit.get("audit_execution_status"),
        "document_quality_status": final_audit.get("document_quality_status"),
        "candidate_acceptance_status": final_audit.get("candidate_acceptance_status"),
        "human_approval_status": final_audit.get("human_approval_status"),
        "publication_eligibility": final_audit.get("publication_eligibility"),
        "audit_status_reason": final_audit.get("audit_status_reason"),
        "audit_error": final_audit.get("audit_error"),
    }


def _findings_blocking(findings: list[dict[str, Any]]) -> int:
    return sum(
        1
        for finding in findings
        if str(finding.get("severity") or "").lower() in {"high", "critical"}
    )


# --------------------------------------------------------------------------------------
# Budget, audit group and persistence
# --------------------------------------------------------------------------------------


def _append_budget_attempt(
    *,
    audit_ordinal: int,
    audit_role: str,
    call: dict[str, Any] | None,
    call_report: dict[str, Any] | None,
    audit_status: str,
    started_at: str,
    finished_at: str,
    result_summary: dict[str, Any],
    preflight: dict[str, Any],
    attempt_number: int | None = None,
    attempt_authorization_id: str | None = None,
) -> dict[str, Any]:
    ledger = common.read_json(BUDGET_LEDGER_JSON)
    cap = float(ledger.get("cap_usd") or 0.0)
    spent_before = float(ledger.get("spent_usd") or 0.0)
    total_before = float(ledger.get("total_approved_spent_usd") or 0.0)
    previous_phase_spent = round(
        sum(
            float(item.get("spent_usd") or 0.0)
            for item in ledger.get("attempts") or []
            if str(item.get("phase") or "") == PHASE
        ),
        6,
    )
    cost = round(float((call or {}).get("cost_usd") or 0.0), 6)
    attempt_label = (
        f"phase520b-attempt{int(attempt_number):02d}-audit-{audit_ordinal}-{started_at}"
        if attempt_number is not None
        else f"phase520b-audit-{audit_ordinal}-{started_at}"
    )
    attempt = {
        "attempt_label": attempt_label,
        "phase": PHASE,
        "audit_ordinal": audit_ordinal,
        "audit_role": audit_role,
        "audit_group_id": preflight["audit_group_id"],
        "status": audit_status,
        "started_at_utc": started_at,
        "finished_at_utc": finished_at,
        "calls": [
            {
                "label": "critic",
                "node": "critic",
                "schema": "CritiqueReport",
                "success": bool((call or {}).get("success")),
                "model": (call or {}).get("model"),
                "provider": (call or {}).get("provider"),
                "model_requested": CRITIC_MODEL,
                "provider_requested": CRITIC_PROVIDER,
                "prompt_tokens": (call or {}).get("prompt_tokens"),
                "completion_tokens": (call or {}).get("completion_tokens"),
                "cached_tokens": (call or {}).get("cached_tokens"),
                "cost_usd": (call or {}).get("cost_usd"),
                "max_tokens_requested": (call or {}).get("max_tokens_requested"),
                "finish_reason": (call or {}).get("finish_reason"),
                "error": (call or {}).get("error"),
            }
        ]
        if call is not None
        else [],
        "external_writes": 0,
        "ledger": call_report or {},
        "preflight_worst_case_per_call_usd": preflight["critic_prompt"][
            "worst_case_per_call_usd"
        ],
        "spent_usd": cost,
        "phase_remaining_before_usd": round(PHASE_CAP_USD - previous_phase_spent, 6),
        "phase520b_authorisation_cap_usd": PHASE_CAP_USD,
        "phase520b_spent_before_usd": previous_phase_spent,
        "phase520b_remaining_before_usd": round(
            PHASE_CAP_USD - previous_phase_spent, 6
        ),
        "phase520b_remaining_after_usd": round(
            PHASE_CAP_USD - previous_phase_spent - cost, 6
        ),
        "result_summary": {
            "audit_status": audit_status,
            **result_summary,
        },
    }
    if attempt_number is not None:
        attempt["attempt"] = int(attempt_number)
    if attempt_authorization_id:
        attempt["attempt_authorization_id"] = str(attempt_authorization_id)
    ledger.setdefault("attempts", []).append(attempt)
    spent_after = round(spent_before + cost, 6)
    ledger["spent_usd"] = spent_after
    ledger["remaining_usd"] = round(cap - spent_after, 6)
    ledger["total_approved_spent_usd"] = round(total_before + cost, 6)
    ledger["total_approved_remaining_usd"] = round(
        APPROVED_BUDGET_USD - ledger["total_approved_spent_usd"], 6
    )
    ledger["last_phase"] = PHASE
    common.write_json(BUDGET_LEDGER_JSON, ledger)
    return attempt


def _write_budget_summary(
    preflight: dict[str, Any], attempts: list[dict[str, Any]]
) -> dict[str, Any]:
    ledger = common.read_json(BUDGET_LEDGER_JSON)
    phase_attempts = [
        item
        for item in ledger.get("attempts") or []
        if str(item.get("phase") or "") == PHASE
    ]
    phase_spent = round(
        sum(float(item.get("spent_usd") or 0.0) for item in phase_attempts), 6
    )
    summary = {
        "phase": PHASE,
        "generated_at_utc": common.now(),
        "phase520b_authorisation_id": common.PHASE_AUTHORISATION_ID,
        "phase520b_authorisation_cap_usd": PHASE_CAP_USD,
        "phase520b_spent_before_usd": 0.0,
        "phase520b_spent_this_phase_usd": phase_spent,
        "phase520b_remaining_after_usd": round(PHASE_CAP_USD - phase_spent, 6),
        "unused_cap_remains_in_general_budget": True,
        "approved_budget_usd": APPROVED_BUDGET_USD,
        "prior_total_spent_usd": common.PRIOR_TOTAL_SPENT_BEFORE_USD,
        "overall_remaining_before_usd": common.OVERALL_REMAINING_BEFORE_USD,
        "total_approved_spent_usd": ledger.get("total_approved_spent_usd"),
        "total_approved_remaining_usd": ledger.get("total_approved_remaining_usd"),
        "continuation_cap_usd": ledger.get("cap_usd"),
        "continuation_spent_usd": ledger.get("spent_usd"),
        "continuation_remaining_usd": ledger.get("remaining_usd"),
        "critic_calls": len(phase_attempts),
        "critic_cost_usd": phase_spent,
        "legal_cost_usd": 0.0,
        "embedding_cost_usd": 0.0,
        "repair_cost_usd": 0.0,
        "regeneration_cost_usd": 0.0,
        "external_writes": 0,
        "audits": [
            {
                "audit_ordinal": item.get("audit_ordinal"),
                "audit_role": item.get("audit_role"),
                "audit_group_id": item.get("audit_group_id"),
                "spent_usd": item.get("spent_usd"),
                "phase520b_remaining_after_usd": item.get(
                    "phase520b_remaining_after_usd"
                ),
                "calls": item.get("calls"),
                "result_summary": item.get("result_summary"),
            }
            for item in phase_attempts
        ],
        "projected_worst_case_total_usd": preflight["critic_prompt"][
            "worst_case_total_usd"
        ],
        "actual_vs_projected": {
            "projected_worst_case_total_usd": preflight["critic_prompt"][
                "worst_case_total_usd"
            ],
            "actual_total_usd": phase_spent,
            "within_projection": phase_spent
            <= float(preflight["critic_prompt"]["worst_case_total_usd"]) + 1e-9,
            "within_phase_cap": phase_spent <= PHASE_CAP_USD + 1e-9,
        },
        "ledger_attempts_count": len(ledger.get("attempts") or []),
        "ledger_phase_authorisations": ledger.get("phase_authorisations") or [],
        "ledger_path": common.relative(BUDGET_LEDGER_JSON),
        "ledger_sha256": common.sha_file(BUDGET_LEDGER_JSON),
        "note": (
            "Actual costs are the provider-reported costs of the three authorised Critic "
            "calls only. No Legal, repair, embedding, regeneration or integration call was "
            "made; unused Phase 5.20B cap remains in the general budget."
        ),
    }
    common.write_json(BUDGET_SUMMARY_JSON, summary)
    return summary


def _build_audit_group(
    context: dict[str, Any],
    audit_summaries: list[dict[str, Any]],
    full_audits: dict[int, dict[str, Any]],
) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    for summary in audit_summaries:
        ordinal = int(summary["audit_ordinal"])
        final = full_audits.get(ordinal) or {}
        findings = final.get("findings") or []
        entries.append(
            {
                "role": summary["audit_role"],
                "audit_entry_id": summary["audit_entry_id"],
                "freeze_entry_id": summary.get("freeze_entry_id"),
                "audit_id": summary["audit_id"],
                "snapshot_digest": summary["snapshot_digest"],
                "rules_version": sbl.SCENARIO_B_RULES_VERSION,
                "severity_rules_version": _severity_rules_version(),
                "results": {
                    "audit_execution_status": final.get("audit_execution_status"),
                    "document_quality_status": final.get("document_quality_status"),
                    "candidate_acceptance_status": final.get(
                        "candidate_acceptance_status"
                    ),
                    "human_approval_status": final.get("human_approval_status"),
                    "publication_eligibility": final.get("publication_eligibility"),
                    "findings_count": len(findings),
                    "blocking_findings_count": _findings_blocking(findings),
                    "quality_score": final.get("quality_score"),
                    "grounding_ratio": final.get("grounding_ratio"),
                    "hallucination_score": final.get("hallucination_score"),
                },
            }
        )
    primary = next((item for item in entries if item["role"] == "primary"), None)
    diagnostics = [item for item in entries if item["role"] == "diagnostic"]
    separation = context["parent_separation"]
    return {
        "audit_group_id": common.audit_group_id(context),
        "audit_id": context["snapshot"].audit_id,
        "primary_audit_entry_id": primary["audit_entry_id"] if primary else "",
        "diagnostic_audit_entry_ids": [item["audit_entry_id"] for item in diagnostics],
        "snapshot_digest": context["snapshot"].digest,
        "rules_version": sbl.SCENARIO_B_RULES_VERSION,
        "severity_rules_version": _severity_rules_version(),
        "parent": {
            "revision": PARENT_REVISION_NUMBER,
            "primary_verdict_entry_id": common.PARENT_PRIMARY_ENTRY_ID,
            "document_text_source_entry_id": common.PARENT_TEXT_SOURCE_ENTRY_ID,
            "primary_verdict_audit_id": separation["primary_verdict"]["audit_id"],
            "document_text_source_audit_id": separation["document_text_source"][
                "audit_id"
            ],
            "primary_verdict_findings_count": separation["primary_verdict"][
                "findings_count"
            ],
            "audit_inputs_byte_identical": separation[
                "parent_audit_inputs_byte_identical"
            ],
            "input_document_sha256": separation["common_input_document_sha256"],
            "document_sha256": separation["common_document_sha256"],
            "note": (
                "0022 is the primary verdict of parent Revision 8 and is also the source "
                "of the byte-identical Revision 8 document text."
            ),
        },
        "audits": entries,
    }


def _severity_rules_version() -> str:
    from sowsprint.models import SEVERITY_RULES_VERSION

    return SEVERITY_RULES_VERSION


def _save_revision(
    *,
    context: dict[str, Any],
    final_audit: dict[str, Any],
    status: str,
    reason: str,
) -> RevisionRecord:
    store = RunStore.from_url(f"sqlite:///{RUNS_DB}")
    snapshot = context["snapshot"]
    parent = context["parent_store"]
    record = RevisionRecord(
        run_id=sb.LIVE_RUN_ID,
        number=REVISION_NUMBER,
        snapshot_hash=snapshot.digest,
        audit_passed=audit_report_passed(final_audit),
        audit_report=final_audit,
        plan_hash=snapshot.plan_hash,
        mode="dry_run",
        destinations=list(snapshot.destinations),
        artifacts=[],
        document=context["candidate"],
        parent_digest=parent.snapshot_hash,
        parent_number=parent.number,
        parent_audit_id=parent.audit_id,
        audit_id=snapshot.audit_id,
        status=status,
        reason=reason,
        created_at=common.now(),
    )
    store.save_revision(record)
    return record


def _save_run_state(*, status: str, stage: str, cost_usd: float, halt_reason: str) -> None:
    store = RunStore.from_url(f"sqlite:///{RUNS_DB}")
    current = store.get_run(sb.LIVE_RUN_ID)
    if current is None:
        raise RuntimeError("Scenario B run disappeared while saving Revision 9")
    from dataclasses import replace

    store.save_run(
        replace(
            current,
            status=status,
            stage=stage,
            current_version=REVISION_NUMBER,
            publication_mode="dry_run",
            cost_usd=round(cost_usd, 6),
            halt_reason=halt_reason,
        )
    )


def _revision_history(store: RunStore) -> dict[str, Any]:
    revisions = []
    for number in range(1, store.latest_revision_number(sb.LIVE_RUN_ID) + 1):
        row = store.get_revision(sb.LIVE_RUN_ID, number)
        if row is None:
            continue
        audit = row.audit_report or {}
        revisions.append(
            {
                "number": row.number,
                "status": row.status,
                "reason": row.reason,
                "document_revision_field": int((row.document or {}).get("revision") or 0),
                "document_sha256": sb.canonical_digest(row.document or {}),
                "snapshot_digest": row.snapshot_hash,
                "audit_id": row.audit_id,
                "audit_passed": row.audit_passed,
                "parent_number": row.parent_number,
                "parent_digest": row.parent_digest,
                "parent_audit_id": row.parent_audit_id,
                "audit_status": audit.get("audit_status"),
                "five_statuses": {
                    "audit_execution_status": audit.get("audit_execution_status"),
                    "document_quality_status": audit.get("document_quality_status"),
                    "candidate_acceptance_status": audit.get(
                        "candidate_acceptance_status"
                    ),
                    "human_approval_status": audit.get("human_approval_status"),
                    "publication_eligibility": audit.get("publication_eligibility"),
                },
                "quality_score": audit.get("quality_score"),
                "raw_quality_score": audit.get("raw_quality_score"),
                "grounding_ratio": audit.get("grounding_ratio"),
                "hallucination_score": audit.get("hallucination_score"),
                "findings_count": len(audit.get("findings") or []),
                "blocking_findings_count": _findings_blocking(
                    audit.get("findings") or []
                ),
                "candidate_acceptance": audit.get("candidate_acceptance"),
                "created_at": row.created_at,
            }
        )
    return {"run_id": sb.LIVE_RUN_ID, "final_revision": REVISION_NUMBER, "revisions": revisions}


# --------------------------------------------------------------------------------------
# Consolidation and acceptance artefacts
# --------------------------------------------------------------------------------------


def _tokens(text: str) -> set[str]:
    stop = {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "are",
        "not",
        "but",
        "its",
        "has",
        "have",
        "any",
        "all",
        "must",
        "may",
        "can",
        "a",
        "an",
        "of",
        "to",
        "in",
        "on",
        "or",
        "as",
        "be",
        "is",
        "it",
        "by",
        "at",
        "if",
    }
    return {token for token in re.findall(r"[a-z0-9]+", text.lower()) if token not in stop}


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return round(len(left & right) / len(left | right), 6)


def _issue_family(finding: dict[str, Any]) -> str:
    text = " ".join(
        str(finding.get(key) or "")
        for key in ("location", "description", "evidence", "remediation")
    ).lower()
    if (
        "repeated rejection" in text
        or "b23" in text
        or "four grounds" in text
        or "previously stated" in text
        or "non-conformit" in text
        or "repeated-rejection" in text
    ):
        return "cf01_repeated_rejection_b23"
    if (
        "sowb-9" in text
        or "external call" in text
        or "external write" in text
        or "external access" in text
        or "read-only external" in text
    ):
        return "cf02_external_calls"
    if "cure period" in text:
        return "termination_cure_period"
    if (
        "no other trigger releases payment" in text
        or (
            "trigger" in text
            and "payment" in text
            and ("termination" in text or "pro-rata" in text or "pro rata" in text)
            and ("invoice" in text or "milestone" in text)
        )
    ):
        return "payment_trigger_termination_reconciliation"
    return "other"


def _classification_from_origin(statuses: set[str], *, parent_text_verified: bool) -> str:
    if "Persisting" in statuses:
        return "repeated/persisting"
    if "Introduced regression" in statuses:
        return "new regression"
    if "Newly detected existing" in statuses:
        return "newly detected existing"
    if "Uncertain" in statuses and parent_text_verified:
        return "newly detected existing"
    if "Uncertain" in statuses:
        return "new/uncertain (origin not determined)"
    return "unclassified"


def _all_text(value: Any) -> str:
    if isinstance(value, dict):
        return " ".join(_all_text(item) for item in value.values())
    if isinstance(value, list):
        return " ".join(_all_text(item) for item in value)
    return str(value or "")


def _normalise_text(text: str) -> str:
    return " ".join(str(text or "").lower().split())


def _quoted_phrases(text: str) -> list[str]:
    matches = re.findall(r"['\u2018\u2019\u201c\u201d\"]([^'\u2018\u2019\u201c\u201d\"]{8,})['\u2018\u2019\u201c\u201d\"]", text)
    phrases = []
    for match in matches:
        phrase = _normalise_text(match).strip(" .,;:")
        if phrase and phrase not in phrases:
            phrases.append(phrase)
    return phrases


def _clause_numbers(location: str) -> set[str]:
    cleaned = re.sub(r"schedule\s*\d+", "", str(location or ""), flags=re.IGNORECASE)
    return set(re.findall(r"\b(\d{1,2})\b", cleaned))


def _parent_text_evidence(
    members: list[dict[str, Any]],
    *,
    parent_document: dict[str, Any] | None,
    candidate_document: dict[str, Any] | None,
) -> dict[str, Any]:
    if not parent_document or not candidate_document:
        return {
            "quoted_phrases": [],
            "quotes_present_in_parent": False,
            "quotes_present_in_candidate": False,
            "referenced_clauses_unchanged": False,
            "parent_text_verified": False,
            "basis": "parent or candidate document unavailable",
        }
    combined = " ".join(
        str(member.get(key) or "")
        for member in members
        for key in ("description", "evidence", "remediation")
    )
    phrases = _quoted_phrases(combined)
    parent_text = _normalise_text(_all_text(parent_document))
    candidate_text = _normalise_text(_all_text(candidate_document))
    parent_quotes = [
        phrase for phrase in phrases if phrase in parent_text
    ]
    candidate_quotes = [
        phrase for phrase in phrases if phrase in candidate_text
    ]
    parent_clauses = {
        str(clause.get("number")): _normalise_text(str(clause.get("body") or ""))
        for clause in parent_document.get("clauses") or []
    }
    candidate_clauses = {
        str(clause.get("number")): _normalise_text(str(clause.get("body") or ""))
        for clause in candidate_document.get("clauses") or []
    }
    referenced = set()
    for member in members:
        referenced.update(_clause_numbers(str(member.get("location") or "")))
    clauses_unchanged = bool(referenced) and all(
        number in parent_clauses
        and number in candidate_clauses
        and parent_clauses[number] == candidate_clauses[number]
        for number in referenced
    )
    verified = bool(phrases) and len(parent_quotes) == len(phrases) and clauses_unchanged
    return {
        "quoted_phrases": phrases,
        "quotes_present_in_parent": len(parent_quotes) == len(phrases),
        "quotes_present_in_candidate": len(candidate_quotes) == len(phrases),
        "referenced_clauses": sorted(referenced),
        "referenced_clauses_unchanged": clauses_unchanged,
        "parent_text_verified": verified,
        "basis": (
            "all quoted wording also appears in the saved Revision 8 text and the "
            "referenced clauses are unchanged between Revision 8 and Revision 9"
            if verified
            else "parent-text evidence could not be verified deterministically"
        ),
    }


def _consolidate_findings(
    audits: list[dict[str, Any]],
    *,
    parent_document: dict[str, Any] | None = None,
    candidate_document: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    groups: list[dict[str, Any]] = []
    for audit in audits:
        ordinal = int(audit["audit_ordinal"])
        role = str(audit["audit_role"])
        origin_map = _finding_origin_map(audit)
        for finding in audit.get("findings") or []:
            tokens = _tokens(
                " ".join(
                    str(finding.get(key) or "")
                    for key in ("location", "description", "evidence")
                )
            )
            family = _issue_family(finding)
            origin = origin_map.get(
                (
                    str(finding.get("location") or ""),
                    str(finding.get("description") or ""),
                    str(finding.get("category") or ""),
                ),
                {},
            )
            target = None
            for group in groups:
                if group["issue_family"] != family:
                    continue
                if family != "other":
                    target = group
                    break
                best = max(
                    (
                        _jaccard(tokens, member["tokens"])
                        for member in group["members"]
                    ),
                    default=0.0,
                )
                if best >= 0.55:
                    target = group
                    break
            if target is None:
                target = {
                    "finding_id": f"REV9-FINDING-{len(groups) + 1:02d}",
                    "issue_family": family,
                    "members": [],
                    "sources": [],
                }
                groups.append(target)
            target["members"].append(
                {
                    "tokens": tokens,
                    "audit_ordinal": ordinal,
                    "audit_role": role,
                    "audit_entry_id": audit["audit_entry_id"],
                    "severity": finding.get("severity"),
                    "category": finding.get("category"),
                    "location": finding.get("location"),
                    "description": finding.get("description"),
                    "evidence": finding.get("evidence"),
                    "remediation": finding.get("remediation"),
                    "origin_status": origin.get("status", "Uncertain"),
                    "origin_rationale": origin.get("rationale", ""),
                    "origin_evidence": origin.get("origin_evidence", ""),
                }
            )
            target["sources"].append(
                {
                    "audit_ordinal": ordinal,
                    "audit_role": role,
                    "audit_entry_id": audit["audit_entry_id"],
                }
            )
    consolidated = []
    for group in groups:
        members = group["members"]
        statuses = {member["origin_status"] for member in members}
        parent_evidence = _parent_text_evidence(
            members,
            parent_document=parent_document,
            candidate_document=candidate_document,
        )
        consolidated.append(
            {
                "finding_id": group["finding_id"],
                "issue_family": group["issue_family"],
                "classification": _classification_from_origin(
                    statuses,
                    parent_text_verified=bool(
                        parent_evidence["parent_text_verified"]
                    ),
                ),
                "parent_text_evidence": parent_evidence,
                "origin_statuses": sorted(statuses),
                "origin_rationales": sorted(
                    {str(member["origin_rationale"]) for member in members if member["origin_rationale"]}
                ),
                "sources": group["sources"],
                "source_audits": sorted({member["audit_role"] for member in members}),
                "source_ordinals": sorted({member["audit_ordinal"] for member in members}),
                "severity": sorted(
                    {str(member["severity"]) for member in members}, key=str
                ),
                "category": sorted(
                    {str(member["category"]) for member in members}, key=str
                ),
                "locations": sorted({str(member["location"]) for member in members}),
                "descriptions": list(
                    dict.fromkeys(str(member["description"]) for member in members)
                ),
                "remediations": list(
                    dict.fromkeys(
                        str(member["remediation"])
                        for member in members
                        if member["remediation"]
                    )
                ),
                "member_count": len(members),
                "blocking_sources": [
                    {
                        "audit_ordinal": member["audit_ordinal"],
                        "audit_role": member["audit_role"],
                        "severity": member["severity"],
                    }
                    for member in members
                    if str(member["severity"]).lower() in {"high", "critical"}
                ],
            }
        )
    return consolidated


def _write_comparison(
    *,
    context: dict[str, Any],
    audits: list[dict[str, Any]],
    preflight: dict[str, Any],
    revision_status: str,
    all_three_pass: bool,
) -> dict[str, Any]:
    findings = _consolidate_findings(
        audits,
        parent_document=context.get("parent_document"),
        candidate_document=context.get("candidate"),
    )
    issue_sets: dict[int, set[str]] = {}
    literal_sets: dict[int, set[str]] = {}
    rows = []
    for audit in audits:
        ordinal = int(audit["audit_ordinal"])
        audit_findings = audit.get("findings") or []
        issue_sets[ordinal] = {_issue_family(item) for item in audit_findings}
        literal_sets[ordinal] = {
            " ".join(
                re.findall(
                    r"[a-z0-9]+",
                    (
                        str(item.get("location") or "")
                        + " :: "
                        + str(item.get("description") or "")
                    ).lower(),
                )
            )
            for item in audit_findings
        }
        rows.append(
            {
                "audit_ordinal": ordinal,
                "audit_role": audit["audit_role"],
                "audit_entry_id": audit["audit_entry_id"],
                "freeze_entry_id": audit.get("freeze_entry_id"),
                "audit_id": audit["audit_id"],
                "snapshot_digest": audit["snapshot_digest"],
                "call": audit.get("call"),
                "audit_execution_status": audit["audit_execution_status"],
                "document_quality_status": audit["document_quality_status"],
                "candidate_acceptance_status": audit["candidate_acceptance_status"],
                "human_approval_status": audit["human_approval_status"],
                "publication_eligibility": audit["publication_eligibility"],
                "raw_quality_score": audit.get("raw_quality_score"),
                "calibrated_quality_score": audit.get("quality_score"),
                "grounding_ratio": audit.get("grounding_ratio"),
                "hallucination_score": audit.get("hallucination_score"),
                "blocking_findings": audit.get("blocking_findings_count"),
                "advisory_findings": audit.get("advisory_findings_count"),
                "findings_count": len(audit.get("findings") or []),
                "findings": audit.get("findings") or [],
                "spent_usd": audit.get("spent_usd"),
            }
        )
    ordinals = sorted(issue_sets)
    semantic_jaccard = {
        f"{left}-{right}": _jaccard(issue_sets[left], issue_sets[right])
        for index, left in enumerate(ordinals)
        for right in ordinals[index + 1 :]
    }
    literal_jaccard = {
        f"{left}-{right}": _jaccard(literal_sets[left], literal_sets[right])
        for index, left in enumerate(ordinals)
        for right in ordinals[index + 1 :]
    }
    discrepancies = []
    for index, left in enumerate(audits):
        for right in audits[index + 1 :]:
            left_count = len(left.get("findings") or [])
            right_count = len(right.get("findings") or [])
            if left_count != right_count:
                discrepancies.append(
                    {
                        "audits": [
                            left["audit_ordinal"],
                            right["audit_ordinal"],
                        ],
                        "kind": "finding_count_mismatch",
                        "detail": (
                            f"audit {left['audit_ordinal']} reported {left_count} finding(s); "
                            f"audit {right['audit_ordinal']} reported {right_count} finding(s)."
                        ),
                    }
                )
            if (
                left.get("document_quality_status")
                != right.get("document_quality_status")
            ):
                discrepancies.append(
                    {
                        "audits": [
                            left["audit_ordinal"],
                            right["audit_ordinal"],
                        ],
                        "kind": "document_quality_verdict_discrepancy",
                        "detail": (
                            f"audit {left['audit_ordinal']} quality "
                            f"{left.get('document_quality_status')}; audit "
                            f"{right['audit_ordinal']} quality "
                            f"{right.get('document_quality_status')}."
                        ),
                    }
                )
    for finding in findings:
        if len(finding["severity"]) > 1:
            discrepancies.append(
                {
                    "finding_id": finding["finding_id"],
                    "kind": "severity_discrepancy",
                    "detail": (
                        f"severity varies across audits: {finding['severity']} "
                        f"for sources {finding['source_ordinals']}."
                    ),
                }
            )
    cf_findings = [
        finding
        for finding in findings
        if finding["issue_family"] in {"cf01_repeated_rejection_b23", "cf02_external_calls"}
    ]
    cf_confirmation = {
        "preflight_all_reproduced": preflight["cf_01_cf_02_resolution"][
            "all_reproduced"
        ],
        "preflight_candidate_all_resolved": preflight["cf_01_cf_02_resolution"][
            "candidate_resolution"
        ]["all_resolved"],
        "preflight_resolution_confirmed": preflight["cf_01_cf_02_resolution"][
            "resolution_confirmed"
        ],
        "audit_cf01_cf02_findings": len(cf_findings),
        "audit_confirms_no_cf01_cf02_findings": not cf_findings,
        "confirmed": bool(
            preflight["cf_01_cf_02_resolution"]["resolution_confirmed"]
            and not cf_findings
        ),
        "preflight_checks": preflight["cf_01_cf_02_resolution"]["checks"],
        "finding_ids": [finding["finding_id"] for finding in cf_findings],
    }
    payload = {
        "phase": PHASE,
        "revision": REVISION_NUMBER,
        "document_sha256": context["candidate_sha256"],
        "audit_group_id": preflight["audit_group_id"],
        "audit_group": preflight["audit_plan"],
        "parent": context["parent_separation"],
        "audits": rows,
        "all_three_audits_pass": all_three_pass,
        "primary_outcome": (
            "PASS"
            if all(
                item["audit_execution_status"] == "PASS"
                and item["document_quality_status"] == "PASS"
                for item in rows
            )
            and rows
            else "FAIL"
        ),
        "revision_status": revision_status,
        "consolidated_unique_findings": findings,
        "unique_findings_count": len(findings),
        "cf_01_cf_02_resolution": cf_confirmation,
        "discrepancies": discrepancies,
        "semantic_overlap_jaccard": semantic_jaccard,
        "literal_overlap_jaccard": literal_jaccard,
        "contradictory_conclusions": [
            discrepancy
            for discrepancy in discrepancies
            if discrepancy["kind"] == "document_quality_verdict_discrepancy"
        ],
        "five_statuses": {
            "audit_execution_status": _overall_execution_status(audits),
            "document_quality_status": "PASS" if all_three_pass else "FAIL",
            "candidate_acceptance_status": "ACCEPTED" if all_three_pass else "REJECTED",
            "human_approval_status": "NOT_REQUESTED",
            "publication_eligibility": "NOT_ELIGIBLE",
        },
    }
    common.write_json(COMPARISON_JSON, payload)
    common.write_json(FINDINGS_JSON, {
        "phase": PHASE,
        "revision": REVISION_NUMBER,
        "document_sha256": context["candidate_sha256"],
        "audit_group_id": preflight["audit_group_id"],
        "findings": findings,
        "count": len(findings),
        "classification_legend": {
            "repeated/persisting": "the same defect was reported in the previous audit",
            "new regression": "the candidate introduced the audited wording",
            "newly detected existing": (
                "the quoted wording and referenced clauses existed in the parent Revision 8 "
                "and were not reported in its primary audit"
            ),
            "new/uncertain (origin not determined)": (
                "no previous audit match and no verified parent-text evidence"
            ),
        },
    })
    # A readable companion for the owner.
    lines = [
        "# Phase 5.20B — consolidated Revision 9 audit comparison",
        "",
        f"- Document SHA-256: `{context['candidate_sha256']}`",
        f"- Audit group: `{preflight['audit_group_id']}`",
        f"- Revision status: **{revision_status}**",
        f"- All three audits pass: **{all_three_pass}**",
        f"- Consolidated unique findings: **{len(findings)}**",
        "",
        "## Audits",
        "",
        "| # | Role | Entry | Execution | Quality | Candidate Acceptance | Findings | Grounding | Hallucination | Cost USD |",
        "|---|---|---|---|---|---|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            f"| {row['audit_ordinal']} | {row['audit_role']} | `{row['audit_entry_id']}` | "
            f"{row['audit_execution_status']} | {row['document_quality_status']} | "
            f"{row['candidate_acceptance_status']} | {row['findings_count']} | "
            f"{row['grounding_ratio']} | {row['hallucination_score']} | "
            f"{row['spent_usd']} |"
        )
    lines += [
        "",
        "## Consolidated unique findings",
        "",
    ]
    if not findings:
        lines.append("No active findings were reported by any of the three audits.")
    for finding in findings:
        lines += [
            f"### {finding['finding_id']} — {finding['issue_family']}",
            "",
            f"- Classification: **{finding['classification']}**",
            f"- Origin statuses: `{finding['origin_statuses']}`",
            f"- Sources: {finding['source_audits']} (audits {finding['source_ordinals']})",
            f"- Severity: {finding['severity']}",
            f"- Locations: {finding['locations']}",
            "- Descriptions:",
            *[f"  - {text}" for text in finding["descriptions"]],
            "",
        ]
    lines += [
        "## CF-01 / CF-02 confirmation",
        "",
        f"- Preflight reproduced on Revision 8 and green on Revision 9: "
        f"**{cf_confirmation['preflight_all_reproduced']}**",
        f"- Candidate deterministic resolution: "
        f"**{cf_confirmation['preflight_candidate_all_resolved']}**",
        f"- Audit findings in CF-01/CF-02 families: "
        f"**{cf_confirmation['audit_cf01_cf02_findings']}**",
        f"- Confirmed: **{cf_confirmation['confirmed']}**",
        "",
        "## Discrepancies across audits",
        "",
    ]
    if not discrepancies:
        lines.append("No verdict, finding-count or severity discrepancies were observed.")
    for discrepancy in discrepancies:
        lines.append(f"- {discrepancy['kind']}: {discrepancy['detail']}")
    lines += [
        "",
        "> SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.",
        "",
    ]
    COMPARISON_MD.write_text("\n".join(lines), encoding="utf-8")
    return payload


def _overall_execution_status(audits: list[dict[str, Any]]) -> str:
    if len(audits) < CRITIC_CALLS_AUTHORISED:
        return "INCOMPLETE"
    statuses = {str(audit.get("audit_execution_status")) for audit in audits}
    if statuses == {"PASS"}:
        return "PASS"
    if "ERROR" in statuses:
        return "ERROR"
    return "INCOMPLETE"


def _render_final_pdf(document: dict[str, Any], path: pathlib.Path, *, accepted: bool) -> dict[str, Any]:
    note = (
        "SCENARIO B CONTROLLED LIVE — REVISION 9 ACCEPTED WORKING REVISION — "
        "READY FOR MANUAL REVIEW & APPROVAL — HUMAN APPROVAL NOT_REQUESTED — NOT APPROVED — "
        "NOT PUBLISHED"
        if accepted
        else "SCENARIO B CONTROLLED LIVE — REVISION 9 REJECTED — NOT APPROVED — NOT PUBLISHED"
    )
    render_sow_pdf(SOWDocument.model_validate(document), path, status_note=note)
    reader = PdfReader(str(path))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    consistency = verify_pdf_consistency(
        document, text, expected_schedules=["Schedule 1", "Schedule 2"]
    )
    return {
        "path": common.relative(path),
        "sha256": common.sha_file(path),
        "bytes": path.stat().st_size,
        "pages": len(reader.pages),
        "consistency_ok": bool(consistency.get("ok")),
        "consistency": consistency,
        "status_note": note,
    }


def _write_word(document: dict[str, Any], path: pathlib.Path) -> dict[str, Any]:
    from docx import Document

    word = Document()
    word.add_heading(str(document.get("title") or "Revision 9"), level=0)
    word.add_paragraph(f"Revision field: {document.get('revision')}")
    word.add_paragraph(f"User-facing revision: {document.get('revision_label')}")
    word.add_paragraph(
        f"Revision traceability: index {document.get('revision_index')}, "
        f"number {document.get('revision_number')}, label {document.get('revision_label')}"
    )
    word.add_paragraph(
        f"Blueprint: {document.get('blueprint_id')} v{document.get('blueprint_version')}"
    )
    word.add_paragraph(
        "Acceptance-pack statement: " + str(document.get("acceptance_pack_statement") or "")
    )
    for key in (
        "client_name",
        "vendor_name",
        "effective_date",
        "governing_law",
        "acceptance_process",
        "schedule_basis",
        "change_control",
        "termination",
        "data_protection",
        "intellectual_property",
    ):
        word.add_heading(key, level=1)
        word.add_paragraph(str(document.get(key) or ""))
    word.add_heading("Executive summary", level=1)
    word.add_paragraph(str(document.get("executive_summary") or ""))
    word.add_heading("Assumptions and dependencies", level=1)
    for item in document.get("assumptions_and_dependencies") or []:
        word.add_paragraph(str(item), style="List Bullet")
    word.add_heading("Compliance notes", level=1)
    for item in document.get("compliance_notes") or []:
        word.add_paragraph(str(item), style="List Bullet")
    for clause in document.get("clauses") or []:
        word.add_heading(f"{clause.get('number')} {clause.get('heading')}", level=1)
        word.add_paragraph(str(clause.get("body") or ""))
    word.add_heading("Schedules and payment schedule", level=1)
    word.add_paragraph(
        json.dumps(document.get("payment_schedule") or [], indent=2, sort_keys=True)
    )
    word.add_paragraph(json.dumps(document.get("schedules") or [], indent=2, sort_keys=True))
    word.save(str(path))
    return {
        "path": common.relative(path),
        "sha256": common.sha_file(path),
        "bytes": path.stat().st_size,
    }


def _review_report(
    *,
    context: dict[str, Any],
    audits: list[dict[str, Any]],
    budget_summary: dict[str, Any],
    accepted: bool,
) -> dict[str, Any]:
    candidate = context["candidate"]
    audit_rows = [
        ExportAuditRow(
            label=(
                "Primary audit"
                if audit["audit_role"] == "primary"
                else f"Diagnostic audit {audit['audit_ordinal']}"
            ),
            role=str(audit["audit_role"]),
            entry_id=str(audit["audit_entry_id"]),
            execution_status=str(audit["audit_execution_status"]),
            quality_status=str(audit["document_quality_status"]),
            acceptance_status=str(audit["candidate_acceptance_status"]),
            findings_count=len(audit.get("findings") or []),
            result=(
                "PASS — no findings"
                if audit["document_quality_status"] == "PASS"
                else f"{len(audit.get('findings') or [])} finding(s)"
            ),
        )
        for audit in audits
    ]
    rows = [
        ExportRow(
            finding_id=str(finding.get("id") or f"REV9-{index + 1:02d}"),
            claim="Automated finding",
            assessment=str(finding.get("description") or ""),
            decision="Not reviewed by a human",
            status="Open",
            location=str(finding.get("location") or ""),
            sources="; ".join(
                str(item) for item in (finding.get("evidence_ids") or [])
            ),
            remediation=str(finding.get("remediation") or ""),
        )
        for index, finding in enumerate(
            [item for audit in audits for item in (audit.get("findings") or [])]
        )
    ]
    status_text = (
        "accepted as the working revision for manual Review & Approval"
        if accepted
        else "rejected after three independent Critic audits"
    )
    content = build_export(
        customer=str(candidate.get("client_name") or "SYNTHETIC TEST CUSTOMER"),
        document=str(candidate.get("title") or "Revision 9"),
        revision="Revision 9",
        workflow="contract_audit",
        approved=False,
        rows=rows,
        outstanding=len(rows),
        limitations=(
            "SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.",
            "Human approval has not been requested; publication is not eligible.",
            f"Audit group: {context['snapshot'].audit_id}; revision status: "
            f"{'accepted as working revision' if accepted else 'rejected'}.",
        ),
        decisions=(
            "Human approval: NOT_REQUESTED",
            "Publication eligibility: NOT_ELIGIBLE",
            f"Automated candidate acceptance: "
            f"{'ACCEPTED' if accepted else 'REJECTED'}",
        ),
        system_status=(
            f"Revision 9 {status_text}; no human approval and no publication."
        ),
        audits=audit_rows,
        approval_label="NOT_REQUESTED — manual Review & Approval required",
    )
    write_pdf(content, REVIEW_REPORT_PDF)
    write_docx(content, REVIEW_REPORT_DOCX)
    return {
        "pdf": common.file_binding(REVIEW_REPORT_PDF),
        "docx": common.file_binding(REVIEW_REPORT_DOCX),
        "title": content.title,
        "outstanding": content.outstanding,
        "audits": [
            {
                "label": row.label,
                "role": row.role,
                "entry_id": row.entry_id,
                "execution_status": row.execution_status,
                "quality_status": row.quality_status,
                "acceptance_status": row.acceptance_status,
                "findings_count": row.findings_count,
            }
            for row in audit_rows
        ],
        "budget_cost_usd": budget_summary["phase520b_spent_this_phase_usd"],
    }


def _dry_run_plan(
    *, context: dict[str, Any], preflight: dict[str, Any], final_pdf: dict[str, Any]
) -> dict[str, Any]:
    plan = context["inputs"]["test_plan"]
    payload = {
        "phase": PHASE,
        "revision": REVISION_NUMBER,
        "synthetic": True,
        "environment": "TEST_ONLY",
        "dry_run": True,
        "live_execution_allowed": False,
        "external_calls_executed": 0,
        "external_read_calls_executed": 0,
        "external_writes_executed": 0,
        "binding": {
            "document_sha256": context["candidate_sha256"],
            "audit_group_id": preflight["audit_group_id"],
            "audit_id": context["snapshot"].audit_id,
            "snapshot_digest": context["snapshot"].digest,
            "final_pdf_sha256": final_pdf["sha256"],
            "source_plan_sha256": common.sha_file(
                common.SCENARIO_B / "jira-notion-test-plan.json"
            ),
            "source_blueprint_sha256": context["inputs"]["blueprint_fixture"].get(
                "sha256"
            ),
            "source_commercial_sha256": common.sha_file(
                common.SCENARIO_B / "commercial-terms.json"
            ),
        },
        "external_calls_policy": plan.get("external_calls_policy"),
        "integration_mode": plan.get("integration_mode"),
        "owner_authorisation_required": True,
        "planned_calls": plan.get("planned_calls"),
        "counts": plan.get("counts"),
        "plan": plan.get("plan"),
        "note": (
            "Digest-bound Jira/Notion dry-run plan only. No Jira, Notion, Film, verifier, "
            "customer, provisioning or publication call was made. A separate explicit owner "
            "authorisation is required before any test provisioning."
        ),
    }
    common.write_json(DRY_RUN_PLAN_JSON, payload)
    return payload


def _evidence_summary(
    *,
    context: dict[str, Any],
    preflight: dict[str, Any],
    audits: list[dict[str, Any]],
    budget_summary: dict[str, Any],
    verification: dict[str, Any],
    historical: dict[str, Any],
    final_pdf: dict[str, Any] | None,
    final_word: dict[str, Any] | None,
) -> dict[str, Any]:
    payload = {
        "phase": PHASE,
        "scenario_id": sb.SCENARIO_ID,
        "run_id": sb.LIVE_RUN_ID,
        "revision": REVISION_NUMBER,
        "document": {
            "candidate_artifact": common.file_binding(CANDIDATE_JSON),
            "document_sha256": context["candidate_sha256"],
            "revision_numbering": preflight["candidate"]["revision_numbering"],
        },
        "parent": preflight["parent"],
        "versions": preflight["rules"],
        "inputs": preflight["approved_inputs"],
        "snapshot": preflight["snapshot"],
        "evidence": preflight["evidence"],
        "prompt": {
            "model": preflight["critic_prompt"]["model"],
            "provider": preflight["critic_prompt"]["provider"],
            "prompt_sha256": preflight["critic_prompt"]["prompt_sha256"],
            "request_sha256": preflight["critic_prompt"]["request_sha256"],
            "system_instructions_sha256": preflight["critic_prompt"][
                "system_instructions_sha256"
            ],
            "template_rules_sha256": preflight["critic_prompt"][
                "template_rules_sha256"
            ],
        },
        "audit_group_id": preflight["audit_group_id"],
        "audit_group": {
            "audit_id": preflight["snapshot"]["audit_id"],
            "primary_audit_entry_id": audits[0]["audit_entry_id"] if audits else "",
            "diagnostic_audit_entry_ids": [
                audit["audit_entry_id"]
                for audit in audits
                if audit["audit_role"] == "diagnostic"
            ],
            "audits": [
                {
                    "audit_ordinal": audit["audit_ordinal"],
                    "audit_role": audit["audit_role"],
                    "audit_entry_id": audit["audit_entry_id"],
                    "freeze_entry_id": audit.get("freeze_entry_id"),
                    "audit_id": audit["audit_id"],
                    "audit_execution_status": audit["audit_execution_status"],
                    "document_quality_status": audit["document_quality_status"],
                    "candidate_acceptance_status": audit[
                        "candidate_acceptance_status"
                    ],
                    "human_approval_status": audit["human_approval_status"],
                    "publication_eligibility": audit["publication_eligibility"],
                    "quality_score": audit["quality_score"],
                    "grounding_ratio": audit["grounding_ratio"],
                    "hallucination_score": audit["hallucination_score"],
                    "blocking_findings": audit["blocking_findings_count"],
                    "advisory_findings": audit["advisory_findings_count"],
                    "cost_usd": (audit.get("call") or {}).get("cost_usd"),
                    "actual_model": (audit.get("call") or {}).get("model"),
                    "actual_provider": (audit.get("call") or {}).get("provider"),
                }
                for audit in audits
            ],
        },
        "cf_01_cf_02_resolution": preflight["cf_01_cf_02_resolution"],
        "deterministic_validation": preflight["validation"],
        "budget": {
            "phase520b_authorisation_id": common.PHASE_AUTHORISATION_ID,
            "phase520b_cap_usd": PHASE_CAP_USD,
            "spent_this_phase_usd": budget_summary["phase520b_spent_this_phase_usd"],
            "phase_remaining_usd": budget_summary["phase520b_remaining_after_usd"],
            "total_approved_spent_usd": budget_summary[
                "total_approved_spent_usd"
            ],
            "total_approved_remaining_usd": budget_summary[
                "total_approved_remaining_usd"
            ],
            "approved_budget_usd": APPROVED_BUDGET_USD,
            "audits": budget_summary["audits"],
        },
        "audit_trail_verification": verification,
        "historical_invariants": historical,
        "artifacts": {
            "preflight": common.file_binding(PREFLIGHT_JSON),
            "authorization": common.file_binding(AUTHORISATION_JSON),
            "budget": common.file_binding(BUDGET_SUMMARY_JSON),
            "audit_report": (
            common.file_binding(AUDIT_REPORT_JSON)
            if AUDIT_REPORT_JSON.is_file()
            else None
        ),
            "comparison": common.file_binding(COMPARISON_JSON),
            "findings": common.file_binding(FINDINGS_JSON),
            "final_pdf": final_pdf,
            "final_word": final_word,
        },
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
        "synthetic_marker": sb.SYNTHETIC_MARKER,
    }
    common.write_json(EVIDENCE_SUMMARY_JSON, payload)
    return payload


def _acceptance_pack(
    *,
    context: dict[str, Any],
    preflight: dict[str, Any],
    audits: list[dict[str, Any]],
    final_pdf: dict[str, Any],
    final_word: dict[str, Any],
    review_report: dict[str, Any],
    dry_run_plan: dict[str, Any],
    budget_summary: dict[str, Any],
) -> dict[str, Any]:
    payload = {
        "phase": PHASE,
        "status": "ACCEPTED_WORKING_REVISION_READY_FOR_MANUAL_REVIEW_AND_APPROVAL",
        "synthetic": True,
        "revision": REVISION_NUMBER,
        "revision_label": context["candidate"].get("revision_label"),
        "document_sha256": context["candidate_sha256"],
        "parent": preflight["parent"],
        "audit_group_id": preflight["audit_group_id"],
        "audit_id": context["snapshot"].audit_id,
        "snapshot_digest": context["snapshot"].digest,
        "audits": [
            {
                "audit_ordinal": audit["audit_ordinal"],
                "audit_role": audit["audit_role"],
                "audit_entry_id": audit["audit_entry_id"],
                "freeze_entry_id": audit.get("freeze_entry_id"),
                "audit_execution_status": audit["audit_execution_status"],
                "document_quality_status": audit["document_quality_status"],
                "candidate_acceptance_status": audit["candidate_acceptance_status"],
                "human_approval_status": audit["human_approval_status"],
                "publication_eligibility": audit["publication_eligibility"],
                "quality_score": audit["quality_score"],
                "grounding_ratio": audit["grounding_ratio"],
                "hallucination_score": audit["hallucination_score"],
                "findings_count": len(audit.get("findings") or []),
            }
            for audit in audits
        ],
        "all_three_audits_pass": True,
        "five_statuses": {
            "audit_execution_status": "PASS",
            "document_quality_status": "PASS",
            "candidate_acceptance_status": "ACCEPTED",
            "human_approval_status": "NOT_REQUESTED",
            "publication_eligibility": "NOT_ELIGIBLE",
        },
        "required_human_action": (
            "A real Workspace Review & Approval decision by an authorised human reviewer is "
            "required before any approval, provisioning or publication. This pack grants "
            "none of them and does not record a human decision."
        ),
        "bindings": {
            "final_pdf": final_pdf,
            "final_word": final_word,
            "review_report_pdf": review_report["pdf"],
            "review_report_docx": review_report["docx"],
            "jira_notion_dry_run_plan": common.file_binding(DRY_RUN_PLAN_JSON),
            "preflight": common.file_binding(PREFLIGHT_JSON),
            "authorization": common.file_binding(AUTHORISATION_JSON),
            "budget": common.file_binding(BUDGET_SUMMARY_JSON),
            "audit_report": (
            common.file_binding(AUDIT_REPORT_JSON)
            if AUDIT_REPORT_JSON.is_file()
            else None
        ),
            "comparison": common.file_binding(COMPARISON_JSON),
            "evidence_audit_summary": common.file_binding(EVIDENCE_SUMMARY_JSON),
        },
        "dry_run_plan_binding": dry_run_plan["binding"],
        "budget": {
            "phase520b_spent_usd": budget_summary["phase520b_spent_this_phase_usd"],
            "phase520b_remaining_usd": budget_summary[
                "phase520b_remaining_after_usd"
            ],
            "total_approved_spent_usd": budget_summary[
                "total_approved_spent_usd"
            ],
            "total_approved_remaining_usd": budget_summary[
                "total_approved_remaining_usd"
            ],
            "approved_budget_usd": APPROVED_BUDGET_USD,
        },
        "limitations": [
            "SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.",
            "No external writes, no Jira/Notion/Film/verifier/customer contact.",
            "No provisioning and no publication.",
            "Human approval is NOT_REQUESTED and publication eligibility is NOT_ELIGIBLE.",
        ],
        "not_done": [
            "no automatic approval",
            "no publication",
            "no provisioning",
            "no external integration call",
            "no customer contact",
            "no commit",
        ],
    }
    common.write_json(ACCEPTANCE_PACK_JSON, payload)
    return payload


def _discrepancy_analysis(
    *,
    context: dict[str, Any],
    preflight: dict[str, Any],
    audits: list[dict[str, Any]],
    comparison: dict[str, Any],
) -> dict[str, Any]:
    findings = comparison["consolidated_unique_findings"]
    categories: dict[str, list[dict[str, Any]]] = {
        "real_document_defects": [],
        "possible_false_positives": [],
        "owner_decisions_required": [],
    }
    open_clarifications = common.open_clarification_ids()
    for finding in findings:
        text = " ".join(finding["descriptions"]).lower()
        source_count = len(finding["source_ordinals"])
        parent_evidence = finding.get("parent_text_evidence") or {}
        parent_verified = bool(parent_evidence.get("parent_text_verified"))
        deterministic_related = any(
            marker in text
            for marker in (
                "contradiction",
                "inconsistent",
                "missing",
                "does not match",
                "conflict",
                "undefined",
            )
        )
        entry = {
            "finding_id": finding["finding_id"],
            "issue_family": finding["issue_family"],
            "classification": finding["classification"],
            "sources": finding["sources"],
            "severity": finding["severity"],
            "locations": finding["locations"],
            "descriptions": finding["descriptions"],
            "parent_text_evidence": parent_evidence,
            "basis": (
                f"reported by {source_count} audit(s); "
                + (
                    "the quoted wording and referenced clauses are unchanged from Revision 8, "
                    "so this is pre-existing wording newly detected rather than a Revision 9 "
                    "regression"
                    if parent_verified
                    else (
                        "deterministic wording indicates a document-level inconsistency"
                        if deterministic_related
                        else "no deterministic corroboration; a human must assess whether this "
                        "is a real defect or a reviewer preference"
                    )
                )
            ),
        }
        if parent_verified or source_count >= 2 or deterministic_related:
            categories["real_document_defects"].append(entry)
        else:
            categories["possible_false_positives"].append(entry)
    # Keep owner-decision questions separate from the defect/false-positive classification.
    payment_ids = [
        finding["finding_id"]
        for finding in findings
        if finding["issue_family"] == "payment_trigger_termination_reconciliation"
    ]
    cure_ids = [
        finding["finding_id"]
        for finding in findings
        if finding["issue_family"] == "termination_cure_period"
    ]
    if findings:
        categories["owner_decisions_required"].append(
            {
                "decision_id": "520B-OD-1",
                "question": (
                    "Authorise (or decline) a new versioned Revision 10 / targeted repair phase "
                    "for the preserved Revision 9 findings. Phase 5.20B authorises no further "
                    "paid call, repair or regeneration."
                ),
                "related_finding_ids": [finding["finding_id"] for finding in findings],
            }
        )
    if payment_ids:
        categories["owner_decisions_required"].append(
            {
                "decision_id": "520B-OD-2",
                "question": (
                    "Decide whether the protected P1-P6 payment-trigger wording may be varied "
                    "by a synthetic owner variation so Clause 4.4 and Schedule 2 expressly "
                    "preserve the Clause 15 termination reconciliation."
                ),
                "related_finding_ids": payment_ids,
            }
        )
    if cure_ids:
        categories["owner_decisions_required"].append(
            {
                "decision_id": "520B-OD-3",
                "question": (
                    "Decide whether Clause 15.1 should state the event that starts the "
                    "30-day cure period (for example receipt of a written breach notice)."
                ),
                "related_finding_ids": cure_ids,
            }
        )
    if open_clarifications:
        categories["owner_decisions_required"].append(
            {
                "decision_id": "520B-OD-4",
                "question": (
                    "Decide how the two local open clarification requests created by the "
                    "audit findings should be answered or dispositioned. Phase 5.20B does not "
                    "authorise customer contact."
                ),
                "related_finding_ids": [],
                "open_clarification_ids": open_clarifications,
            }
        )
    payload = {
        "phase": PHASE,
        "revision": REVISION_NUMBER,
        "document_sha256": context["candidate_sha256"],
        "audit_group_id": preflight["audit_group_id"],
        "revision_status": comparison["revision_status"],
        "all_three_audits_pass": comparison["all_three_audits_pass"],
        "categories": categories,
        "counts": {key: len(value) for key, value in categories.items()},
        "open_clarification_ids": open_clarifications,
        "notes": [
            "This is an owner-facing analysis of the preserved audit results, not a re-audit.",
            "Deterministic checks (blueprint, schedule, semantic support, grounding, PDF, "
            "commercial consistency, CF-01/CF-02) were green on the frozen Revision 9.",
            "Findings whose quoted wording and referenced clauses are unchanged from "
            "Revision 8 are classified as pre-existing wording newly detected, not as "
            "Revision 9 regressions.",
            "A finding classified as a possible false positive is only one with no "
            "deterministic corroboration and no second independent source; it is not "
            "dismissed.",
            "Owner-decision questions are listed separately and do not alter any audit "
            "verdict or Candidate Acceptance result.",
            "No finding was suppressed, repaired, retried or re-audited.",
        ],
    }
    common.write_json(DISCREPANCY_JSON, payload)
    lines = [
        "# Phase 5.20B — discrepancy analysis (Revision 9)",
        "",
        f"- Revision status: **{comparison['revision_status']}**",
        f"- All three audits pass: **{comparison['all_three_audits_pass']}**",
        f"- Document SHA-256: `{context['candidate_sha256']}`",
        "",
    ]
    for key, title in (
        ("real_document_defects", "A. Real document defects"),
        ("possible_false_positives", "B. Possible false positives"),
        ("owner_decisions_required", "C. Questions requiring owner decision"),
    ):
        lines += [f"## {title}", ""]
        items = categories[key]
        if not items:
            lines.append("None.")
        for item in items:
            lines += [
                f"### {item.get('finding_id') or item.get('decision_id')} — "
                f"{item.get('issue_family', 'owner decision')}",
                *(
                    [f"- Classification: {item['classification']}"]
                    if item.get("classification")
                    else []
                ),
                *(
                    [f"- Sources: {[source['audit_ordinal'] for source in item['sources']]}"]
                    if item.get("sources")
                    else []
                ),
                *(
                    [f"- Severity: {item['severity']}"]
                    if item.get("severity")
                    else []
                ),
                *(
                    [f"- Locations: {item['locations']}"]
                    if item.get("locations")
                    else []
                ),
                *[
                    f"- {description}"
                    for description in item.get("descriptions") or []
                ],
                *(
                    [f"- Basis: {item['basis']}"]
                    if item.get("basis")
                    else []
                ),
                *(
                    [f"- Question: {item['question']}"]
                    if item.get("question")
                    else []
                ),
                "",
            ]
    lines += [
        "> SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.",
        "",
    ]
    DISCREPANCY_MD.write_text("\n".join(lines), encoding="utf-8")
    return payload


# --------------------------------------------------------------------------------------
# Orchestration and verification
# --------------------------------------------------------------------------------------


def _preflight_context() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    preflight = common.read_json(PREFLIGHT_JSON)
    context = common.load_context()
    _, request = common.prepare_with_schema_and_request(
        context["inputs"], context["candidate"], context["evidence_block"]
    )
    preflight_for_run = {**preflight, "_request": request}
    return preflight_for_run, preflight, context


def verify_only() -> int:
    preflight, stored, context = _preflight_context()
    verification = _verify_preflight(
        preflight,
        context,
        allowed_revision_9_entries=0,
        allowed_phase_attempts=0,
    )
    print(
        json.dumps(
            {
                "phase": PHASE,
                "ready_for_live": stored.get("ready_for_live") is True,
                "verification_ok": verification["ok"],
                "failed_checks": [
                    key for key, value in verification["checks"].items() if not value
                ],
                "errors": verification["errors"],
                "audit_group_id": stored.get("audit_group_id"),
                "audit_id": stored.get("snapshot", {}).get("audit_id"),
                "budget": verification["budget"],
                "paid_calls": 0,
                "external_writes": 0,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if verification["ok"] else 2


def run_live() -> int:
    preflight, _stored_preflight, context = _preflight_context()
    guard = _verify_preflight(
        preflight,
        context,
        allowed_revision_9_entries=0,
        allowed_phase_attempts=0,
    )
    if not guard["ok"]:
        print("PREFLIGHT_GUARD_FAILED — no paid call made")
        print(json.dumps({"errors": guard["errors"]}, indent=2))
        return 2
    started = common.now()
    result: dict[str, Any] = {
        "phase": PHASE,
        "scenario_id": sb.SCENARIO_ID,
        "run_id": sb.LIVE_RUN_ID,
        "revision": REVISION_NUMBER,
        "document_revision_field": common.DOCUMENT_REVISION_FIELD,
        "parent_revision": PARENT_REVISION_NUMBER,
        "candidate": {
            "artifact": common.file_binding(CANDIDATE_JSON),
            "document_sha256": context["candidate_sha256"],
        },
        "parent": preflight["parent"],
        "snapshot": preflight["snapshot"],
        "audit_group_id": preflight["audit_group_id"],
        "audit_plan": preflight["audit_plan"],
        "same_frozen_revision": True,
        "started_at_utc": started,
        "external_writes": 0,
        "legal_calls": 0,
        "repair_calls": 0,
        "full_regenerations": 0,
        "additional_audits": 0,
        "preflight_artifact": common.file_binding(PREFLIGHT_JSON),
        "authorization_artifact": common.file_binding(AUTHORISATION_JSON),
    }
    audit_report: dict[str, Any] = {
        "phase": PHASE,
        "scenario_id": sb.SCENARIO_ID,
        "run_id": sb.LIVE_RUN_ID,
        "revision": REVISION_NUMBER,
        "document_sha256": context["candidate_sha256"],
        "parent": preflight["parent"],
        "planned_audits": preflight["audit_plan"],
        "same_frozen_revision": True,
        "started_at_utc": started,
        "audits": [],
    }
    attempts: list[dict[str, Any]] = []
    audit_summaries: list[dict[str, Any]] = []
    audit_entries: list[dict[str, Any]] = []
    freeze_summaries: list[dict[str, Any]] = []
    full_audits: dict[int, dict[str, Any]] = {}
    created_clarifications: list[str] = []
    failure_reason = ""
    for ordinal, role in ((1, "primary"), (2, "diagnostic"), (3, "diagnostic")):
        if len(audit_summaries) != ordinal - 1:
            break
        guard = _verify_preflight(
            preflight,
            context,
            allowed_revision_9_entries=2 * (ordinal - 1),
            allowed_phase_attempts=ordinal - 1,
            require_no_open_clarifications=ordinal == 1,
        )
        if not guard["ok"]:
            failure_reason = (
                f"pre-call guard stopped audit {ordinal}: " + "; ".join(guard["errors"])
            )
            break
        budget_now = guard["budget"]
        available = min(
            budget_now["phase_remaining_usd"],
            budget_now["total_approved_remaining_usd"],
        )
        worst_case = float(preflight["critic_prompt"]["worst_case_per_call_usd"])
        if worst_case > available + 1e-9:
            failure_reason = (
                f"budget guard stopped audit {ordinal}: worst case {worst_case} "
                f"exceeds available {available}"
            )
            break
        mandate_early = _validate_call(
            context, audit_ordinal=ordinal, audit_role=role
        )
        if mandate_early.get("blocked") or not mandate_early.get("ready_for_live"):
            failure_reason = (
                f"mandatory validator stopped audit {ordinal} before freeze: "
                + "; ".join(mandate_early.get("blocker_codes") or [])
            )
            break
        freeze = _freeze_audit(
            context, preflight, audit_ordinal=ordinal, audit_role=role
        )
        if not freeze["roles_verified"]:
            failure_reason = f"role verification failed for audit {ordinal}"
            break
        freeze_summaries.append(freeze["summary"])
        # Verify the frozen trail file itself before the call.
        freeze_check = trail.verify_audit_store(AUDIT_ROOT)
        if not freeze_check.get("ok"):
            failure_reason = (
                f"audit trail failed verification after freeze {ordinal}: "
                + "; ".join(freeze_check.get("errors") or [])
            )
            break
        # Final mandatory validation immediately before reserving the ordinal
        # and making the paid call.
        mandate_check = _validate_call(
            context, audit_ordinal=ordinal, audit_role=role
        )
        if mandate_check.get("blocked") or not mandate_check.get("ready_for_live"):
            failure_reason = (
                f"mandatory validator stopped audit {ordinal} before call: "
                + "; ".join(mandate_check.get("blocker_codes") or [])
            )
            break
        try:
            mandate.begin_call(
                journal_path=common.MANDATE_JOURNAL,
                validated=mandate_check,
                authorization_id=mandate.AUTHORISATION_ID,
                call_ordinal=ordinal,
                role=role,
                reserved_usd=float(worst_case),
                request_sha256=mandate.FROZEN_REQUEST_SHA256,
                document_sha256=context["candidate_sha256"],
                snapshot_digest=context["snapshot"].digest,
                build_id=mandate.FROZEN_BUILD_ID,
                audit_group_id=preflight["audit_group_id"],
                config_file_sha256=common.sha_file(common.CONFIG_PATH),
            )
        except mandate.MandateRefused as exc:
            failure_reason = (
                f"mandatory validator refused to reserve call {ordinal}: "
                + ", ".join(exc.result.get("blocker_codes") or [])
            )
            break
        call_started = common.now()
        calls: list[dict[str, Any]] = []
        call_payload: dict[str, Any] | None = None
        call: dict[str, Any] | None = None
        audit_error = ""
        error_for_capture = ""
        try:
            call_payload = _call_critic(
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
            error_for_capture = f"{type(exc).__name__}: {exc}"
            audit_error = f"Critic call failed for audit {ordinal}: {error_for_capture}"
            _save_call_capture(
                None,
                context=context,
                preflight=preflight,
                freeze_summary=freeze["summary"],
                audit_ordinal=ordinal,
                audit_role=role,
                error=error_for_capture,
            )
        if call_payload is not None:
            calls = call_payload["calls"]
            call = calls[0] if calls else None
            if len(calls) != 1:
                audit_error = (
                    f"expected exactly one Critic call for audit {ordinal}, observed {len(calls)}"
                )
            critique = (call_payload["update"] or {}).get("critique")
            if not critique and not audit_error:
                audit_error = "the real Critic audit returned no usable report"
            if audit_error and call is not None:
                _save_call_capture(
                    call,
                    context=context,
                    preflight=preflight,
                    freeze_summary=freeze["summary"],
                    audit_ordinal=ordinal,
                    audit_role=role,
                    error=audit_error,
                )
        else:
            critique = None
        if call is not None and call.get("success") is not True:
            audit_error = audit_error or str(call.get("error") or "Critic call failed")
        if audit_error:
            final_audit = _failure_audit(
                reason=audit_error,
                audit_identifiers={
                    "audit_id": context["snapshot"].audit_id,
                    "model": CRITIC_MODEL,
                    "provider": CRITIC_PROVIDER,
                },
            )
            acceptance = final_audit["candidate_acceptance"]
        else:
            merged_audit = sbl.merge_scenario_b_checks(
                critique,
                context["candidate"],
                context["inputs"],
                evidence_text=context["evidence_block"],
            )
            acceptance = sbl.candidate_acceptance(
                parent_document=context["parent_document"],
                parent_audit=context["parent_audit"],
                candidate_document=context["candidate"],
                candidate_audit=merged_audit,
                live_inputs=context["inputs"],
                expected_changed_clauses=set(
                    (context["artifact"].get("change_summary") or {}).get(
                        "expected_changed_clause_numbers"
                    )
                    or []
                ),
                expected_changed_fields=set(
                    (context["artifact"].get("change_summary") or {}).get(
                        "expected_changed_fields"
                    )
                    or []
                ),
                evidence_text=context["evidence_block"],
            )
            final_audit = _finalise_audit(merged_audit, acceptance)
        final_audit.setdefault("audit_identifiers", {})
        final_audit["audit_identifiers"].update(
            {
                "audit_id": context["snapshot"].audit_id,
                "run_id": sb.LIVE_RUN_ID,
                "revision": REVISION_NUMBER,
                "session_id": common.CRITIC_SESSION_IDS[ordinal],
                "snapshot_hash": context["snapshot"].digest,
                "model": (call or {}).get("model") or CRITIC_MODEL,
                "provider": (call or {}).get("provider") or CRITIC_PROVIDER,
                "configured_provider": CRITIC_PROVIDER,
                "used_provider": (call or {}).get("provider") or CRITIC_PROVIDER,
                "prompt_tokens": (call or {}).get("prompt_tokens") or 0,
                "completion_tokens": (call or {}).get("completion_tokens") or 0,
                "cost_usd": (call or {}).get("cost_usd") or 0.0,
            }
        )
        audit_entry = _write_audit_entry(
            context=context,
            preflight=preflight,
            final_audit=final_audit,
            call=call,
            freeze=freeze,
            audit_ordinal=ordinal,
            audit_role=role,
            call_payload=call_payload,
        )
        settle_success = bool(
            call is not None
            and call.get("success") is True
            and not audit_error
            and str(final_audit.get("audit_execution_status") or "ERROR") == "PASS"
        )
        mandate.settle_call(
            journal_path=common.MANDATE_JOURNAL,
            authorization_id=mandate.AUTHORISATION_ID,
            call_ordinal=ordinal,
            actual_cost_usd=float((call or {}).get("cost_usd") or 0.0),
            prompt_tokens=int((call or {}).get("prompt_tokens") or 0),
            completion_tokens=int((call or {}).get("completion_tokens") or 0),
            cached_tokens=int((call or {}).get("cached_tokens") or 0),
            model=str((call or {}).get("model") or CRITIC_MODEL),
            provider=str((call or {}).get("provider") or CRITIC_PROVIDER),
            finish_reason=str((call or {}).get("finish_reason") or ""),
            success=settle_success,
            audit_execution_status=str(
                final_audit.get("audit_execution_status") or "ERROR"
            ),
            error=audit_error or str((call or {}).get("error") or ""),
            raw_response_sha256=common.sha_text(
                str((call or {}).get("raw_response_text") or "")
            ),
            audit_entry_id=str(audit_entry.get("audit_entry_id") or ""),
        )
        if final_audit.get("findings"):
            created_clarifications = sorted(
                set(created_clarifications)
                | set(
                    _create_live_clarifications(
                        final_audit=final_audit,
                        audit_entry_id=str(audit_entry.get("audit_entry_id") or ""),
                        audit_role=role,
                    )
                )
            )
        finished = common.now()
        attempt = _append_budget_attempt(
            audit_ordinal=ordinal,
            audit_role=role,
            call=call,
            call_report=(call_payload or {}).get("report"),
            audit_status=str(final_audit.get("audit_status") or "ERROR"),
            started_at=call_started,
            finished_at=finished,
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
        summary = _audit_entry_summary(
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
        audit_report["audits"].append(
            {
                **summary,
                "final_audit": final_audit,
                "raw_response_text": str((call or {}).get("raw_response_text") or ""),
                "call_ledger": (call_payload or {}).get("report"),
                "calibration": final_audit.get("calibration_record"),
                "deterministic_checks": (final_audit.get("audit_trace") or {}).get(
                    "deterministic_checks"
                ),
                "candidate_acceptance": final_audit.get("candidate_acceptance"),
                "audit_identifiers": final_audit.get("audit_identifiers"),
                "freeze": freeze["summary"],
                "audit_error": audit_error,
            }
        )
        common.write_json(common.AUDIT_REPORT_ORDINAL[ordinal], audit_report["audits"][-1])
        result["audits"] = audit_summaries
        result["audit_trail_records"] = audit_entries
        result["budget"] = _write_budget_summary(preflight, attempts)
        common.write_json(LIVE_RESULT_JSON, result)
        if audit_error or str(final_audit.get("audit_execution_status")) != "PASS":
            failure_reason = audit_error or (
                f"audit {ordinal} execution status is "
                f"{final_audit.get('audit_execution_status')!r}; no further call is made"
            )
            break

    open_clarifications_after_audit = common.open_clarification_ids()
    audit_summaries = sorted(audit_summaries, key=lambda item: int(item["audit_ordinal"]))
    all_three = len(audit_summaries) == CRITIC_CALLS_AUTHORISED
    all_three_pass = bool(
        all_three
        and all(
            audit.get("audit_execution_status") == "PASS"
            and audit.get("document_quality_status") == "PASS"
            and audit.get("candidate_acceptance_status") == "ACCEPTED"
            and audit.get("human_approval_status") == "NOT_REQUESTED"
            and audit.get("publication_eligibility") == "NOT_ELIGIBLE"
            and not (audit.get("findings") or [])
            and audit_report_passed(full_audits.get(int(audit["audit_ordinal"]), {})) is True
            and float(audit.get("grounding_ratio") or 0.0) >= QUALITY_PASS_THRESHOLD
            for audit in audit_summaries
        )
        and not open_clarifications_after_audit
    )
    primary_final = full_audits.get(1)
    primary_summary = next(
        (item for item in audit_summaries if item["audit_role"] == "primary"), None
    )
    diagnostics_complete = (
        len([item for item in audit_summaries if item["audit_role"] == "diagnostic"]) == 2
        and all(
            item.get("audit_execution_status") == "PASS"
            for item in audit_summaries
            if item["audit_role"] == "diagnostic"
        )
    )
    audit_group = _build_audit_group(context, audit_summaries, full_audits)
    audit_report["audit_group"] = audit_group
    result["audit_group"] = audit_group
    if primary_final is not None:
        primary_final = {**primary_final, "audit_group": audit_group}
    if all_three_pass:
        revision_status = "accepted"
        run_status = "awaiting_approval"
        stage = "approval"
        success = True
        reason = (
            "All three independent Critic audits of frozen Revision 9 passed execution and "
            "document quality with no findings; grounding is at or above the unchanged "
            "threshold; Candidate Acceptance is ACCEPTED; no open clarifications. Revision 9 "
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
            and len(audit_summaries) == CRITIC_CALLS_AUTHORISED
            else "critic"
        )
        success = False
        if not all_three:
            reason = (
                failure_reason
                or f"only {len(audit_summaries)} of {CRITIC_CALLS_AUTHORISED} authorised "
                "Critic audits completed; Revision 9 is rejected and not accepted"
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
                or float(item.get("grounding_ratio") or 0.0) < QUALITY_PASS_THRESHOLD
            ]
            reason = (
                "Not all three independent Critic audits passed; the owner-authorised "
                "all-three-pass gate is not satisfied. "
                + "; ".join(failed)
                + (
                    f"; open clarifications: {open_clarifications_after_audit}"
                    if open_clarifications_after_audit
                    else ""
                )
                + " Revision 9 is rejected. No further paid call or automatic repair was made."
            )
    comparison = _write_comparison(
        context=context,
        audits=audit_summaries,
        preflight=preflight,
        revision_status=revision_status,
        all_three_pass=all_three_pass,
    )
    result["comparison"] = common.file_binding(COMPARISON_JSON)
    result["consolidated_findings"] = comparison["consolidated_unique_findings"]
    result["cf_01_cf_02_resolution"] = comparison["cf_01_cf_02_resolution"]
    result["discrepancies"] = comparison["discrepancies"]
    if not all_three_pass:
        _discrepancy_analysis(
            context=context,
            preflight=preflight,
            audits=audit_summaries,
            comparison=comparison,
        )
    else:
        with contextlib.suppress(FileNotFoundError):
            DISCREPANCY_JSON.unlink()
        with contextlib.suppress(FileNotFoundError):
            DISCREPANCY_MD.unlink()

    # Persist Revision 9 only when the primary audit exists.
    if primary_final is not None:
        _save_revision(
            context=context,
            final_audit=primary_final,
            status=revision_status,
            reason=reason,
        )
        _save_run_state(
            status=run_status,
            stage=stage,
            cost_usd=float(context["run"].cost_usd or 0.0)
            + sum(float(item.get("spent_usd") or 0.0) for item in attempts),
            halt_reason="" if success else reason,
        )
    final_pdf_binding: dict[str, Any] | None = None
    final_word_binding: dict[str, Any] | None = None
    review_report: dict[str, Any] | None = None
    dry_run_plan: dict[str, Any] | None = None
    if all_three_pass:
        final_pdf_binding = _render_final_pdf(
            context["candidate"], ACCEPTED_PDF, accepted=True
        )
        final_word_binding = _write_word(context["candidate"], FINAL_WORD)
        budget_summary = _write_budget_summary(preflight, attempts)
        review_report = _review_report(
            context=context,
            audits=audit_summaries,
            budget_summary=budget_summary,
            accepted=True,
        )
        dry_run_plan = _dry_run_plan(
            context=context,
            preflight=preflight,
            final_pdf=final_pdf_binding,
        )
    else:
        final_pdf_binding = _render_final_pdf(
            context["candidate"], REJECTED_PDF, accepted=False
        )
        final_word_binding = _write_word(context["candidate"], FINAL_WORD)
    budget_summary = _write_budget_summary(preflight, attempts)
    verification = trail.verify_audit_store(AUDIT_ROOT)
    historical_after_state = common.historical_state()
    comparison_after = common.compare_historical(
        common.read_json(BASELINE_JSON), historical_after_state
    )
    common.write_json(
        HISTORICAL_AFTER_JSON,
        {
            "phase": PHASE,
            "generated_at_utc": common.now(),
            "baseline": common.file_binding(BASELINE_JSON),
            "comparison": comparison_after,
            "state": historical_after_state,
        },
    )
    _evidence_summary(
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
        _acceptance_pack(
            context=context,
            preflight=preflight,
            audits=audit_summaries,
            final_pdf=final_pdf_binding or {},
            final_word=final_word_binding or {},
            review_report=review_report or {},
            dry_run_plan=dry_run_plan or {},
            budget_summary=budget_summary,
        )
    revision_history = _revision_history(RunStore.from_url(f"sqlite:///{RUNS_DB}"))
    five_statuses = {
        "audit_execution_status": _overall_execution_status(audit_summaries),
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
    result.update(
        {
            "audits": audit_summaries,
            "primary_audit_ordinal": 1,
            "diagnostic_audit_ordinals": [2, 3],
            "primary_audit": primary_summary,
            "diagnostic_audits": [
                item for item in audit_summaries if item["audit_role"] == "diagnostic"
            ],
            "primary_ok": bool(
                primary_summary
                and primary_summary.get("audit_execution_status") == "PASS"
                and primary_summary.get("document_quality_status") == "PASS"
                and primary_summary.get("candidate_acceptance_status") == "ACCEPTED"
                and not (primary_summary.get("findings") or [])
            ),
            "diagnostics_complete": diagnostics_complete,
            "all_three_audits_pass": all_three_pass,
            "open_clarifications_after_audit": open_clarifications_after_audit,
            "primary_outcome": (
                "PASS"
                if primary_summary and primary_summary.get("document_quality_status") == "PASS"
                else ("FAIL" if primary_summary else "NO_RESULT")
            ),
            "revision_status": revision_status
            if primary_final is not None
            else "not_persisted",
            "revision": {
                "number": REVISION_NUMBER,
                "status": revision_status
                if primary_final is not None
                else "not_persisted",
                "reason": reason,
                "snapshot_digest": context["snapshot"].digest,
                "audit_id": context["snapshot"].audit_id,
                "document_sha256": context["candidate_sha256"],
                "parent_number": PARENT_REVISION_NUMBER,
                "parent_digest": context["parent_store"].snapshot_hash,
                "parent_audit_id": context["parent_store"].audit_id,
            },
            "revision_numbering": {
                "user_facing_revision": REVISION_NUMBER,
                "document_revision_index": common.DOCUMENT_REVISION_FIELD,
                "db_revision_number": REVISION_NUMBER,
                "revision_label": "Revision 9",
                "consistent": True,
            },
            "five_statuses": five_statuses,
            "primary_five_statuses": primary_five_statuses,
            "final_pdf": final_pdf_binding,
            "final_word": final_word_binding,
            "review_report": review_report,
            "jira_notion_dry_run_plan": common.file_binding(DRY_RUN_PLAN_JSON)
            if DRY_RUN_PLAN_JSON.is_file()
            else None,
            "acceptance_pack": common.file_binding(ACCEPTANCE_PACK_JSON)
            if all_three_pass and ACCEPTANCE_PACK_JSON.is_file()
            else None,
            "evidence_audit_summary": common.file_binding(EVIDENCE_SUMMARY_JSON),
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
                "file": common.file_binding(HISTORICAL_AFTER_JSON),
            },
            "audit_report_path": common.relative(AUDIT_REPORT_JSON),
            "audit_trail_records": audit_entries,
            "freeze_summaries": freeze_summaries,
            "budget": budget_summary,
            "calls": [
                {
                    "audit_ordinal": audit["audit_ordinal"],
                    "audit_role": audit["audit_role"],
                    "model_requested": CRITIC_MODEL,
                    "provider_requested": CRITIC_PROVIDER,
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
            "outcome": (
                "ACCEPTED_WORKING_REVISION_READY_FOR_MANUAL_REVIEW_AND_APPROVAL"
                if success
                else "REJECTED_CANDIDATE"
            ),
            "failure": "" if success else reason,
            "next_step": (
                "Lead/other agent refreshes the Workspace in place from the live store; a "
                "real authorised human then performs the Workspace Review & Approval. No "
                "automatic approval or publication."
                if success
                else "Owner reviews the preserved three-audit findings and discrepancy "
                "analysis, decides on a new versioned revision/repair authorisation; no "
                "further paid call is authorised by Phase 5.20B."
            ),
            "refresh_command": (
                ".venv/bin/python scripts/phase517e_workspace_refresh.py --contour real "
                "--require-revision 9 --require-audits 3"
            ),
            "completed_at_utc": common.now(),
            "finished_at_utc": common.now(),
            "revision_history": revision_history,
        }
    )
    audit_report.update(
        {
            "primary": primary_summary,
            "diagnostics": [
                item for item in audit_summaries if item["audit_role"] == "diagnostic"
            ],
            "primary_ok": result["primary_ok"],
            "diagnostics_complete": diagnostics_complete,
            "all_three_audits_pass": all_three_pass,
            "revision_status": revision_status
            if primary_final is not None
            else "not_persisted",
            "outcome": result["status"],
            "reason": reason,
            "audit_trail_entry_ids": [item["audit_entry_id"] for item in audit_summaries],
            "freeze_entry_ids": [item["freeze_entry_id"] for item in audit_summaries],
            "budget": budget_summary,
            "comparison": common.file_binding(COMPARISON_JSON),
        }
    )
    common.write_json(AUDIT_REPORT_JSON, audit_report)
    # Keep the evidence-summary binding bound to the *final* audit report.
    if EVIDENCE_SUMMARY_JSON.is_file():
        evidence_summary = common.read_json(EVIDENCE_SUMMARY_JSON)
        evidence_summary["audit_report"] = common.file_binding(AUDIT_REPORT_JSON)
        common.write_json(EVIDENCE_SUMMARY_JSON, evidence_summary)
    result["audit_report_path"] = common.relative(AUDIT_REPORT_JSON)
    common.write_json(LIVE_RESULT_JSON, result)
    return 0 if success else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="make the three authorised Critic calls; without it only verifies the preflight",
    )
    args = parser.parse_args(argv)
    return run_live() if args.live else verify_only()


if __name__ == "__main__":
    raise SystemExit(main())
