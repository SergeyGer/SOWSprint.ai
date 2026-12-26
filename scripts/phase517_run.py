#!/usr/bin/env python3
"""Phase 5.16C three authorised fresh Critic audits of the same frozen Scenario B Revision 7.

Default mode is an offline preflight: no model, network or external call is made.  ``--live``
performs the single authorised fresh full Critic audit with ``gpt-6.1-terra``:

* the exact Revision 7 candidate, Blueprint, evidence block, rules version, schema-bearing
  prompt and input PDF hash are frozen in a NEW immutable audit-trail row *before* the call;
* one real Critic call is made (no Legal call, no retry/fallback, no extra audit);
* the response is archived in its own new audit-trail row with the actual request, raw response,
  parsed response, normalization, calibration, deterministic checks, final verdict, five statuses,
  identifiers, cost and model/provider provenance;
* the unchanged Candidate Acceptance rule compares Revision 7 with Revision 6; only a complete
  fresh PASS plus ACCEPTED, with no open clarifications or active findings and no new material
  diagnostic finding is persisted as accepted, otherwise Revision 7 is persisted rejected;
* the Scenario B private store gets revision 7 with parent revision 6 and its audit lineage;
* on success only, the accepted-working-revision PDF is rendered.  Human approval, publication,
  provisioning, Jira/Notion, the verifier and the customer remain untouched and are not approved
  by this runner.  No external write is made and no Workspace/approval code is modified here.
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import hashlib
import json
import os
import pathlib
import re
import sqlite3
import sys
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from pypdf import PdfReader  # noqa: E402

from sowsprint.agents.nodes import AgentNodes, _snapshot  # noqa: E402
from sowsprint.agents.prompts import build_critic_messages  # noqa: E402
from sowsprint.config import LLMProvider, get_settings  # noqa: E402
from sowsprint.export.sow_pdf import render_sow_pdf  # noqa: E402
from sowsprint.llm.factory import ModelRouter, build_llm_client  # noqa: E402
from sowsprint.models import (  # noqa: E402
    SEVERITY_RULES_VERSION,
    CritiqueReport,
    SOWDocument,
)
from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_audit_trail as trail  # noqa: E402
from sowsprint.review import scenario_b_live as sbl  # noqa: E402
from sowsprint.review import scenario_b_rules as rules  # noqa: E402
from sowsprint.review import scenario_b_upgrade as upgrade  # noqa: E402
from sowsprint.review.audit_status import (  # noqa: E402
    QUALITY_PASS_THRESHOLD,
    audit_report_passed,
    unified_audit_status,
)
from sowsprint.review.pdf_consistency import verify_pdf_consistency  # noqa: E402
from sowsprint.storage.store import RevisionRecord, RunStore  # noqa: E402
from sowsprint.telemetry import tracker  # noqa: E402
from sowsprint.telemetry.pricing import SHADOW_PRICE, lookup  # noqa: E402
from sowsprint.telemetry.tracker import estimate_tokens  # noqa: E402
from sowsprint.tools.registry import ToolRegistry  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
CANDIDATE_JSON = DOCS / "phase5.17b-revision-7-candidate.json"
DIFF_JSON = DOCS / "phase5.17b-revision-6-to-7-diff.json"
OWNER_DECISIONS_JSON = DOCS / "phase5.17a-owner-decisions.json"
CHECK_ARTIFACT_JSON = DOCS / "phase5.17b-deterministic-checks.json"
CLARIFICATION_CLOSURES_JSON = DOCS / "phase5.17a-clarification-closures.json"
PREFLIGHT_JSON = DOCS / "phase5.17-preflight.json"
BASELINE_JSON = DOCS / "phase5.17-protected-baseline.json"
FREEZE_SUMMARY_JSON = DOCS / "phase5.17-input-freeze.json"
INPUT_PDF = DOCS / "phase5.17-revision-7-input.pdf"
FINAL_PDF = DOCS / "phase5.17-revision-7-accepted-working.pdf"
AUDIT_REPORT_JSON = DOCS / "phase5.17-audit-report.json"
CALL_CAPTURE_JSON = DOCS / "phase5.17-audit-call.json"
LIVE_RESULT_JSON = DOCS / "phase5.17-live-result.json"
BUDGET_SUMMARY_JSON = DOCS / "phase5.17-budget.json"
BUDGET_LEDGER_JSON = DOCS / "phase5.12b-budget.json"
CLARIFICATION_DB = ROOT / "data" / "scenario_b_live" / "clarifications.db"
RUNS_DB = ROOT / sb.LIVE_STORE_PATH
AUDIT_ROOT = ROOT / "data" / "scenario_b_live" / "audit-trail"

PHASE = "5.17D"
PHASE517_SESSION_ID = "phase517-live-001"
REVISION_NUMBER = 7
DOCUMENT_REVISION_FIELD = 6
PARENT_REVISION_NUMBER = 6
CRITIC_ATTEMPT = 6
CRITIC_MODEL = "gpt-6.1-terra"
CRITIC_PROVIDER = "openai"
LEGAL_MODEL = "claude-opus-5-5"

# The current continuation cap and totals recorded at the end of Phase 5.16C.  The Phase 5.16
# authorisation cap is USD 3.00, allocated from the existing remaining budget; no new cap is
# invented and the ledger's cap is not changed.
EXPECTED_PHASE_CAP_USD = 5.0
EXPECTED_PHASE_SPENT_BEFORE_USD = 1.258372
EXPECTED_PHASE_REMAINING_BEFORE_USD = 3.741628
EXPECTED_TOTAL_SPENT_BEFORE_USD = 15.017769
EXPECTED_TOTAL_REMAINING_BEFORE_USD = 8.982231
APPROVED_BUDGET_USD = 24.0
PHASE517_AUTHORISATION_CAP_USD = 3.0


# --------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _read_json(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: pathlib.Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _sha_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _sha_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _canonical(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


def _relative(path: pathlib.Path) -> str:
    return str(path.resolve().relative_to(ROOT.resolve()))


def _file_binding(path: pathlib.Path) -> dict[str, Any]:
    return {"path": _relative(path), "sha256": _sha_file(path)}


def _settings(*, max_retries: int, session_budget_usd: float) -> Any:
    base = get_settings()
    return base.model_copy(
        update={
            "llm_provider": LLMProvider.ANTHROPIC,
            "critic_provider": LLMProvider.OPENAI,
            "reasoning_model": "claude-sonnet-5-5",
            "fast_model": "claude-haiku-5-5",
            "legal_model": LEGAL_MODEL,
            "critic_model": CRITIC_MODEL,
            "dry_run_integrations": True,
            "session_budget_usd": session_budget_usd,
            "max_retries": max_retries,
            "max_critic_retries": 1,
            "state_store_url": f"sqlite:///{RUNS_DB}",
            "log_json": False,
        }
    )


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
# Protected-input baseline
# --------------------------------------------------------------------------------------


def _protected_file_paths() -> list[pathlib.Path]:
    patterns = [
        "docs/fin-509/phase5.11-*",
        "docs/fin-509/phase5.12a-*",
        "docs/fin-509/phase5.12b-*",
        "docs/fin-509/phase5.13a-*",
        "docs/fin-509/phase5.13b-*",
        "docs/fin-509/phase5.13c-*",
        "docs/fin-509/phase5.13ab-report.md",
        "docs/fin-509/phase5.13-report.md",
        "docs/fin-509/phase5.14*",
        "docs/fin-509/phase5.15*",
        "docs/fin-509/phase5.16*",
        "docs/fin-509/phase5.17a-*",
        "docs/fin-509/phase5.17b-*",
        "docs/fin-509/scenario-b",
        "data/runs.db",
        "data/clarifications.db",
        "data/artifacts/run-0627ffc6a2ac",
        "data/scenario_b_live/audit-trail/audits/0001-*",
        "data/scenario_b_live/audit-trail/audits/0002-*",
        "data/scenario_b_live/audit-trail/audits/0003-*",
        "data/scenario_b_live/audit-trail/audits/0004-*",
        "data/scenario_b_live/audit-trail/audits/0005-*",
        "data/scenario_b_live/audit-trail/audits/0006-*",
        "data/scenario_b_live/audit-trail/audits/0007-*",
        "data/scenario_b_live/audit-trail/audits/0008-*",
        "data/scenario_b_live/audit-trail/audits/0009-*",
        "data/scenario_b_live/audit-trail/audits/0010-*",
        "data/scenario_b_live/audit-trail/audits/0011-*",
        "data/scenario_b_live/audit-trail/audits/0012-*",
        "data/scenario_b_live/audit-trail/audits/0013-*",
        "data/scenario_b_live/audit-trail/audits/0014-*",
    ]
    files: set[pathlib.Path] = set()
    for pattern in patterns:
        for path in ROOT.glob(pattern):
            if path.is_file():
                files.add(path)
            elif path.is_dir():
                files.update(item for item in path.rglob("*") if item.is_file())
    # The budget ledger is append-only accounting, not an audit/status record.  Its existing
    # attempt rows are checked separately and must remain byte-equivalent.  Scenario B
    # clarification rows are checked structurally below so new requests cannot overwrite
    # historical rows.
    files.discard(BUDGET_LEDGER_JSON)
    return sorted(files)


def _audit_trail_fingerprint() -> dict[str, Any]:
    records: dict[str, Any] = {}
    for record in trail.list_audit_records(AUDIT_ROOT):
        directory = pathlib.Path(str(record["directory"]))
        files = {
            name: _sha_file(directory / name)
            for name in sorted(record.get("files") or {})
        }
        records[str(record["audit_entry_id"])] = {
            "record_type": record.get("record_type", ""),
            "files": files,
            "provenance_sha256": _sha_file(pathlib.Path(str(record["path"]))),
        }
    return records


def _audit_trail_verification() -> dict[str, Any]:
    verification = trail.verify_audit_store(AUDIT_ROOT)
    return {
        "ok": verification.get("ok"),
        "records": verification.get("records"),
        "checked_files": verification.get("checked_files"),
        "errors": verification.get("errors") or [],
        "audit_entry_ids": verification.get("audit_entry_ids") or [],
    }


def _store_history_fingerprint() -> dict[str, Any]:
    store = RunStore.from_url(f"sqlite:///{RUNS_DB}")
    run = store.get_run(sb.LIVE_RUN_ID)
    revisions: dict[str, Any] = {}
    for number in (1, 2, 3, 4, 5):
        row = store.get_revision(sb.LIVE_RUN_ID, number)
        if row is None:
            revisions[str(number)] = None
            continue
        revisions[str(number)] = {
            "sha256": _canonical(row.__dict__),
            "number": row.number,
            "status": row.status,
            "audit_id": row.audit_id,
            "snapshot_hash": row.snapshot_hash,
            "parent_number": row.parent_number,
            "parent_digest": row.parent_digest,
            "parent_audit_id": row.parent_audit_id,
        }
    return {
        "exists": run is not None,
        "run_immutable_fields": {
            key: getattr(run, key)
            for key in (
                "run_id",
                "title",
                "owner_id",
                "reviewer_id",
                "publication_mode",
                "jurisdiction",
                "customer_scope",
                "brief",
                "created_at",
            )
        }
        if run is not None
        else {},
        "revisions": revisions,
    }


def _scenario_b_clarifications_fingerprint() -> dict[str, Any]:
    path = CLARIFICATION_DB
    if not path.is_file():
        return {"exists": False, "rows": {}, "open_count": 0}
    uri = path.resolve().as_uri() + "?mode=ro&immutable=1"
    with sqlite3.connect(uri, uri=True) as connection:
        connection.row_factory = sqlite3.Row
        rows = [
            dict(row)
            for row in connection.execute(
                "SELECT * FROM clarification_requests WHERE run_id = ? ORDER BY request_id",
                (sb.LIVE_RUN_ID,),
            )
        ]
    return {
        "exists": True,
        "rows": {str(row["request_id"]): _canonical(row) for row in rows},
        "open_count": sum(1 for row in rows if row["status"] in {"open", "partially_answered"}),
    }


def _open_clarification_ids() -> list[str]:
    path = CLARIFICATION_DB
    if not path.is_file():
        return []
    uri = path.resolve().as_uri() + "?mode=ro&immutable=1"
    with sqlite3.connect(uri, uri=True) as connection:
        rows = connection.execute(
            "SELECT request_id FROM clarification_requests WHERE run_id = ? "
            "AND status IN ('open', 'partially_answered') ORDER BY request_id",
            (sb.LIVE_RUN_ID,),
        ).fetchall()
    return [str(row[0]) for row in rows]


def _budget_ledger() -> dict[str, Any]:
    return _read_json(BUDGET_LEDGER_JSON)


def _budget_baseline() -> dict[str, Any]:
    payload = _budget_ledger()
    return {
        "attempts": copy.deepcopy(payload.get("attempts") or []),
        "attempts_sha256": _canonical(payload.get("attempts") or []),
        "phase_cap_usd": payload.get("cap_usd"),
        "spent_usd": payload.get("spent_usd"),
        "remaining_usd": payload.get("remaining_usd"),
        "total_approved_spent_usd": payload.get("total_approved_spent_usd"),
        "total_approved_remaining_usd": payload.get("total_approved_remaining_usd"),
    }


def _capture_baseline() -> dict[str, Any]:
    return {
        "phase": PHASE,
        "created_at_utc": _now(),
        "purpose": (
            "SHA-256 baseline for Scenario A files, historical Scenario B Revision 1-4 "
            "audit/status artifacts, clarification rows and the protected Scenario B store rows."
        ),
        "protected_files": {
            _relative(path): {"sha256": _sha_file(path), "bytes": path.stat().st_size}
            for path in _protected_file_paths()
        },
        "audit_trail": {
            "verification": _audit_trail_verification(),
            "entries": _audit_trail_fingerprint(),
        },
        "scenario_b_store": _store_history_fingerprint(),
        "scenario_b_clarifications": _scenario_b_clarifications_fingerprint(),
        "budget_ledger_attempts": _budget_baseline()["attempts"],
    }


def _compare_baseline(baseline: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    protected = baseline.get("protected_files") or {}
    for relative, expected in protected.items():
        path = ROOT / relative
        if not path.is_file():
            errors.append(f"protected file removed: {relative}")
            continue
        actual = _sha_file(path)
        if actual != expected.get("sha256"):
            errors.append(f"protected file changed: {relative}")

    current_trail = _audit_trail_fingerprint()
    expected_entries = (baseline.get("audit_trail") or {}).get("entries") or {}
    for entry_id, expected in expected_entries.items():
        current = current_trail.get(entry_id)
        if current is None:
            errors.append(f"historical audit-trail entry removed: {entry_id}")
            continue
        if current.get("files") != expected.get("files"):
            errors.append(f"historical audit-trail files changed: {entry_id}")
        if current.get("provenance_sha256") != expected.get("provenance_sha256"):
            errors.append(f"historical audit-trail provenance changed: {entry_id}")

    current_store = _store_history_fingerprint()
    expected_store = baseline.get("scenario_b_store") or {}
    for number in ("1", "2", "3", "4", "5"):
        expected_row = (expected_store.get("revisions") or {}).get(number) or {}
        current_row = (current_store.get("revisions") or {}).get(number) or {}
        if expected_row.get("sha256") != current_row.get("sha256"):
            errors.append(f"historical Scenario B revision {number} changed")
    if expected_store.get("run_immutable_fields") != current_store.get("run_immutable_fields"):
        errors.append("Scenario B run immutable fields changed")

    current_clarifications = _scenario_b_clarifications_fingerprint()
    expected_clarifications = baseline.get("scenario_b_clarifications") or {}
    for request_id, expected_row in (
        expected_clarifications.get("rows") or {}
    ).items():
        current_row = (current_clarifications.get("rows") or {}).get(request_id)
        if current_row is None:
            errors.append(f"historical Scenario B clarification row removed: {request_id}")
        elif current_row != expected_row:
            errors.append(f"historical Scenario B clarification row changed: {request_id}")

    current_budget = _budget_ledger()
    old_attempts = baseline.get("budget_ledger_attempts") or []
    current_attempts = current_budget.get("attempts") or []
    if current_attempts[: len(old_attempts)] != old_attempts:
        errors.append("historical Phase 5.12B budget attempt rows changed")

    current_verify = _audit_trail_verification()
    if not current_verify.get("ok"):
        errors.extend(f"audit trail: {error}" for error in current_verify.get("errors") or [])
    return {
        "ok": not errors,
        "errors": errors,
        "protected_files_checked": len(protected),
        "audit_trail": current_verify,
        "store": current_store,
        "budget_attempts_preserved": current_attempts[: len(old_attempts)] == old_attempts,
    }


# --------------------------------------------------------------------------------------
# Approved inputs, candidate and prompt
# --------------------------------------------------------------------------------------


def _load_context() -> dict[str, Any]:
    inputs = sbl.load_live_inputs()
    artifact = upgrade.load_candidate_artifact(CANDIDATE_JSON)
    candidate = artifact["document"]
    parent_saved = upgrade.load_saved_revision_document(revision_number=PARENT_REVISION_NUMBER)
    rebuilt = upgrade.build_scenario_b_revision_7_candidate(
        parent_saved["document"],
        live_inputs=inputs,
        generated_at=str(candidate.get("generated_at") or ""),
    )
    store = RunStore.from_url(f"sqlite:///{RUNS_DB}")
    parent_store = store.get_revision(sb.LIVE_RUN_ID, PARENT_REVISION_NUMBER)
    run = store.get_run(sb.LIVE_RUN_ID)
    if parent_store is None:
        raise RuntimeError("Scenario B store has no saved Revision 6")
    if run is None:
        raise RuntimeError("Scenario B run record is missing")
    evidence_block, evidence_result, chunks = sbl.build_evidence(inputs)
    state = {
        "session_id": PHASE517_SESSION_ID,
        "run_id": sb.LIVE_RUN_ID,
        "scope": inputs["scope"],
        "blueprint": inputs["blueprint"],
        "jurisdiction": "EU",
        "evidence": evidence_block,
        "critique": None,
        "draft_sow": candidate,
        "tool_calls": inputs["test_plan"]["plan"]["calls"],
        "publication_mode": "dry_run",
        "auto_deploy": False,
        "status": "running",
        "stage": "critic",
        "critique_attempts": CRITIC_ATTEMPT,
        "repair_target": "",
        "repair_history": [],
    }
    snapshot = _snapshot(state)
    return {
        "inputs": inputs,
        "artifact": artifact,
        "candidate": candidate,
        "candidate_sha256": sb.canonical_digest(candidate),
        "rebuilt": rebuilt,
        "rebuilt_sha256": rebuilt["document_sha256"],
        "parent_saved": parent_saved,
        "parent_document": parent_saved["document"],
        "parent_audit": parent_store.audit_report or {},
        "parent_store": parent_store,
        "run": run,
        "evidence_block": evidence_block,
        "evidence_result": evidence_result,
        "chunks": chunks,
        "state": state,
        "snapshot": snapshot,
    }


def _candidate_validation(context: dict[str, Any]) -> dict[str, Any]:
    inputs = context["inputs"]
    candidate = context["candidate"]
    validation = sbl.validate_live_document(candidate, inputs)
    offline = sb.validate_scenario_b()
    pdf_consistency = sb.validate_pdf_consistency(candidate)
    config_errors = sb.validate_live_config(
        inputs["config"],
        blueprint_fixture=inputs["blueprint_fixture"],
        commercial=inputs["commercial"],
        test_plan=inputs["test_plan"],
        semantic_matrix=inputs["semantic_matrix"],
    )
    return {
        "offline_validation": {
            "ok": offline.get("ok"),
            "errors": offline.get("errors") or [],
        },
        "live_config_validation": {"ok": not config_errors, "errors": config_errors},
        "candidate": {
            "ok": validation.get("ok"),
            "errors": validation.get("errors") or [],
            "blueprint_findings": validation.get("blueprint_findings") or [],
            "schedule_findings": validation.get("schedule_findings") or [],
            "semantic": validation.get("semantic") or {},
            "consistency": validation.get("consistency") or [],
        },
        "candidate_matches_deterministic_rebuild": (
            context["candidate_sha256"] == context["rebuilt_sha256"]
        ),
        "parent_matches_saved_audit_input": (
            sb.canonical_digest(context["parent_document"])
            == context["parent_saved"]["document_sha256"]
        ),
        "parent_matches_store_revision_5": (
            sb.canonical_digest(context["parent_store"].document or {})
            == sb.canonical_digest(context["parent_document"])
        ),
        "candidate_file_hash": context["artifact"]["document_sha256"],
        "revision_numbering": {
            "document_revision_index": int(candidate.get("revision") or 0),
            "user_facing_revision": int(candidate.get("revision") or 0) + 1,
            "expected_user_facing_revision": REVISION_NUMBER,
            "consistent": int(candidate.get("revision") or 0) + 1 == REVISION_NUMBER,
        },
        "commercial_record_valid": not rules.validate_commercial_record(
            inputs["commercial"], require_current=True
        ),
        "revision_6_findings_resolved": rules.revision_6_finding_resolution(
            candidate,
            inputs["commercial"],
            inputs["blueprint_fixture"],
        ),
        "open_clarifications": _open_clarification_ids(),
        "pdf_consistency": {
            "ok": bool(pdf_consistency.get("ok")),
            "checks": pdf_consistency.get("checks") or [],
            "error": pdf_consistency.get("error") or "",
        },
    }


def _required_headings(inputs: dict[str, Any]) -> list[str]:
    return [str(entry["heading"]) for entry in inputs["semantic_matrix"].get("clauses") or []]


def _critic_messages(
    inputs: dict[str, Any], candidate: dict[str, Any], evidence_block: str
) -> list[Any]:
    wrapper = sbl.make_critic_wrapper(
        inputs, build_critic_messages, _required_headings(inputs)
    )
    return wrapper(
        candidate,
        evidence_block,
        "EU",
        blueprint=inputs["blueprint"],
        attempt=CRITIC_ATTEMPT,
        required_clauses=_required_headings(inputs),
    )


def _template_rules(inputs: dict[str, Any]) -> dict[str, Any]:
    return {
        "critic_model": CRITIC_MODEL,
        "critic_provider": CRITIC_PROVIDER,
        "critic_max_output_tokens": sbl.LIVE_CRITIC_MAX_TOKENS,
        "max_retries": 1,
        "max_critic_retries": 1,
        "temperature": get_settings().temperature,
        "rules_version": sbl.SCENARIO_B_RULES_VERSION,
        "live_config_id": inputs["config"].get("live_config_id"),
        "live_config_version": inputs["config"].get("live_config_version"),
        "semantic_verification_version": inputs["semantic_matrix"].get(
            "semantic_verification_version"
        ),
        "grounding_formula": "compute_grounding (unchanged)",
        "quality_pass_threshold": QUALITY_PASS_THRESHOLD,
        "severity_rules_version": SEVERITY_RULES_VERSION,
        "severity_calibration": "calibrate_severity_decision (unchanged)",
        "required_clause_headings": _required_headings(inputs),
        "blueprint_version": inputs["blueprint_fixture"].get("version"),
        "blueprint_sha256": inputs["blueprint_fixture"].get("sha256"),
        "commercial_record_version": inputs["commercial"].get(
            "commercial_record_version"
        ),
        "scenario_b_consistency_checks": list(sb.SCENARIO_B_CONSISTENCY_CHECKS),
        "mandatory_deterministic_checks": [
            "blueprint_conformance",
            "schedule_completeness",
            "scenario_b_semantic_support",
            "scenario_b_commercial_consistency",
            "scenario_b_dependency_circularity",
            "scenario_b_payment_terms_consistency",
            "scenario_b_financial_deadlines",
            "scenario_b_resolved_defect_recurrence",
            "scenario_b_cross_surface_consistency",
            "phase517_mandatory_prerequisite_procedures",
            "phase517_acceptance_dependency_circularity",
            "phase517_blueprint_reference_consistency",
            "phase517_calendar_arithmetic_consistency",
            "phase517_commercial_terminology_consistency",
            "phase517_future_event_demonstration",
            "phase517_revision_5_regression",
            "pdf_consistency",
        ],
        "offline_mock_audit_excluded": True,
        "reference_sow_excluded": True,
        "expected_verdict_excluded": True,
        "phase": PHASE,
    }


def _critic_request(messages: list[Any]) -> dict[str, Any]:
    return {
        "schema": "CritiqueReport",
        "node": "critic",
        "model_requested": None,
        "max_tokens_requested": sbl.LIVE_CRITIC_MAX_TOKENS,
        "messages": [
            {"role": str(message.role), "content": str(message.content)}
            for message in messages
        ],
    }


def _critic_estimate(
    messages: list[Any],
    *,
    settings: Any,
    phase_remaining: float,
    overall_remaining: float,
    calls: int = 3,
) -> dict[str, Any]:
    prepared = sbl.prepare_with_schema(messages, CritiqueReport)
    prompt_text = "\n".join(str(message.content) for message in prepared)
    input_tokens = estimate_tokens(prompt_text) + 256
    max_output = ModelRouter(PHASE517_SESSION_ID, settings).max_tokens_for("critic")
    price = lookup(CRITIC_MODEL)
    actual_worst = price.cost(input_tokens, max_output)
    shadow_worst = SHADOW_PRICE.cost(input_tokens, max_output)
    worst_case = round(max(actual_worst, shadow_worst), 6)
    worst_case_total = round(worst_case * calls, 6)
    return {
        "messages": len(prepared),
        "calls": calls,
        "input_chars": len(prompt_text),
        "input_tokens_estimate": input_tokens,
        "model": CRITIC_MODEL,
        "provider": CRITIC_PROVIDER,
        "price_per_million": {
            "input_usd": price.input_per_mtok,
            "output_usd": price.output_per_mtok,
            "cached_input_usd": price.cached_input_per_mtok,
        },
        "max_output_tokens": max_output,
        "actual_price_worst_case_usd": round(actual_worst, 6),
        "shadow_price_worst_case_usd": round(shadow_worst, 6),
        "worst_case_usd": worst_case,
        "worst_case_total_usd": worst_case_total,
        "fits_phase_cap": worst_case_total <= phase_remaining + 1e-9,
        "fits_overall_budget": worst_case_total <= overall_remaining + 1e-9,
    }


# --------------------------------------------------------------------------------------
# Preflight
# --------------------------------------------------------------------------------------


def run_preflight() -> dict[str, Any]:
    baseline = _read_json(BASELINE_JSON) if BASELINE_JSON.is_file() else None
    if baseline is None:
        baseline = _capture_baseline()
        _write_json(BASELINE_JSON, baseline)
    baseline_check = _compare_baseline(baseline)

    context = _load_context()
    validation = _candidate_validation(context)
    budget = _budget_ledger()
    phase_cap = float(budget.get("cap_usd") or 0.0)
    phase_spent = float(budget.get("spent_usd") or 0.0)
    phase_remaining = round(phase_cap - phase_spent, 6)
    total_spent = float(budget.get("total_approved_spent_usd") or 0.0)
    overall_remaining = round(APPROVED_BUDGET_USD - total_spent, 6)
    budget_matches_expected = bool(
        abs(phase_cap - EXPECTED_PHASE_CAP_USD) < 1e-9
        and abs(phase_spent - EXPECTED_PHASE_SPENT_BEFORE_USD) < 1e-9
        and abs(phase_remaining - EXPECTED_PHASE_REMAINING_BEFORE_USD) < 1e-9
        and abs(total_spent - EXPECTED_TOTAL_SPENT_BEFORE_USD) < 1e-9
        and abs(overall_remaining - EXPECTED_TOTAL_REMAINING_BEFORE_USD) < 1e-9
    )
    settings = _settings(max_retries=1, session_budget_usd=phase_remaining)
    messages = _critic_messages(
        context["inputs"], context["candidate"], context["evidence_block"]
    )
    estimate = _critic_estimate(
        messages,
        settings=settings,
        phase_remaining=phase_remaining,
        overall_remaining=overall_remaining,
        calls=3,
    )
    base = get_settings()
    existing_revision_6 = [
        record
        for record in trail.list_audit_records(AUDIT_ROOT)
        if int((record.get("identifiers") or {}).get("revision") or 0) == REVISION_NUMBER
    ]
    phase_attempts = [
        attempt
        for attempt in budget.get("attempts") or []
        if "phase517" in str(attempt.get("attempt_label") or "").lower()
    ]
    phase517_authorisation_fits = bool(
        estimate["worst_case_total_usd"] <= PHASE517_AUTHORISATION_CAP_USD + 1e-9
    )
    deterministic_ok = bool(
        validation["offline_validation"]["ok"]
        and validation["live_config_validation"]["ok"]
        and validation["candidate"]["ok"]
        and validation["candidate_matches_deterministic_rebuild"]
        and validation["parent_matches_saved_audit_input"]
        and validation["parent_matches_store_revision_5"]
        and validation["revision_numbering"]["consistent"]
        and validation["commercial_record_valid"]
        and validation["revision_6_findings_resolved"]["all_resolved"]
        and not validation["candidate"]["consistency"]
        and validation["pdf_consistency"]["ok"]
        and not validation["open_clarifications"]
    )
    ready_for_live = bool(
        deterministic_ok
        and baseline_check["ok"]
        and budget_matches_expected
        and estimate["fits_phase_cap"]
        and estimate["fits_overall_budget"]
        and phase517_authorisation_fits
        and bool(base.has_openai)
        and not existing_revision_6
        and not phase_attempts
        and not validation["open_clarifications"]
    )
    preflight = {
        "phase": PHASE,
        "generated_at_utc": _now(),
        "scenario_id": sb.SCENARIO_ID,
        "run_id": sb.LIVE_RUN_ID,
        "revision": REVISION_NUMBER,
        "document_revision_field": DOCUMENT_REVISION_FIELD,
        "parent_revision": PARENT_REVISION_NUMBER,
        "candidate": {
            "artifact": _file_binding(CANDIDATE_JSON),
            "document_sha256": context["candidate_sha256"],
            "artifact_document_sha256": context["artifact"]["document_sha256"],
            "rebuilt_document_sha256": context["rebuilt_sha256"],
            "matches_deterministic_rebuild": validation[
                "candidate_matches_deterministic_rebuild"
            ],
        },
        "parent": {
            "audit_entry_id": context["parent_saved"]["audit_entry_id"],
            "audit_id": context["parent_saved"]["audit_id"],
            "input_document_sha256": context["parent_saved"]["input_document_sha256"],
            "document_sha256": context["parent_saved"]["document_sha256"],
            "snapshot_digest": context["parent_saved"]["snapshot_digest"],
            "store_revision_5_snapshot_digest": context["parent_store"].snapshot_hash,
            "store_revision_5_audit_id": context["parent_store"].audit_id,
        },
        "snapshot": {
            "audit_id": context["snapshot"].audit_id,
            "digest": context["snapshot"].digest,
            "version": context["snapshot"].version,
            "plan_hash": context["snapshot"].plan_hash,
            "destinations": list(context["snapshot"].destinations),
        },
        "approved_inputs": {
            "controlled_live_config": _file_binding(
                ROOT / "docs" / "fin-509" / "scenario-b" / "controlled-live-config.json"
            ),
            "commercial_terms": _file_binding(
                ROOT / "docs" / "fin-509" / "scenario-b" / "commercial-terms.json"
            ),
            "semantic_support_matrix": _file_binding(
                ROOT / "docs" / "fin-509" / "scenario-b" / "semantic-support-matrix.json"
            ),
            "synthetic_evidence_sources": _file_binding(
                ROOT / "docs" / "fin-509" / "scenario-b" / "synthetic-evidence-sources.json"
            ),
            "technical_blueprint": _file_binding(
                ROOT / "docs" / "fin-509" / "scenario-b" / "technical-blueprint.json"
            ),
            "jira_notion_test_plan": _file_binding(
                ROOT / "docs" / "fin-509" / "scenario-b" / "jira-notion-test-plan.json"
            ),
        },
        "rules": {
            "rules_version": sbl.SCENARIO_B_RULES_VERSION,
            "commercial_record_version": context["inputs"]["commercial"].get(
                "commercial_record_version"
            ),
            "semantic_verification_version": context["inputs"][
                "semantic_matrix"
            ].get("semantic_verification_version"),
            "live_config_id": context["inputs"]["config"].get("live_config_id"),
            "live_config_version": context["inputs"]["config"].get("live_config_version"),
            "severity_rules_version": SEVERITY_RULES_VERSION,
            "quality_pass_threshold": QUALITY_PASS_THRESHOLD,
        },
        "validation": validation,
        "evidence": {
            "chunks": len(context["chunks"]),
            "evidence_block_sha256": _sha_text(context["evidence_block"]),
        },
        "critic_prompt": {
            "messages": estimate["messages"],
            "input_chars": estimate["input_chars"],
            "input_tokens_estimate": estimate["input_tokens_estimate"],
            "model": CRITIC_MODEL,
            "provider": CRITIC_PROVIDER,
            "price_per_million": estimate["price_per_million"],
            "max_output_tokens": estimate["max_output_tokens"],
            "actual_price_worst_case_usd": estimate["actual_price_worst_case_usd"],
            "shadow_price_worst_case_usd": estimate["shadow_price_worst_case_usd"],
            "calls": estimate["calls"],
            "worst_case_usd": estimate["worst_case_usd"],
            "worst_case_total_usd": estimate["worst_case_total_usd"],
            "fits_phase_cap": estimate["fits_phase_cap"],
            "fits_overall_budget": estimate["fits_overall_budget"],
            "prompt_sha256": _canonical(
                _critic_request(sbl.prepare_with_schema(messages, CritiqueReport))
            ),
            "estimated_prompt_sha256": _canonical(
                [
                    {"role": str(message.role), "content": str(message.content)}
                    for message in sbl.prepare_with_schema(messages, CritiqueReport)
                ]
            ),
        },
        "budget": {
            "phase_cap_usd": phase_cap,
            "phase_spent_before_usd": phase_spent,
            "phase_remaining_before_usd": phase_remaining,
            "total_approved_spent_before_usd": total_spent,
            "total_approved_remaining_before_usd": overall_remaining,
            "approved_budget_usd": APPROVED_BUDGET_USD,
            "matches_expected_continuation_cap": budget_matches_expected,
            "phase517_authorisation_cap_usd": PHASE517_AUTHORISATION_CAP_USD,
            "phase517_authorisation_remaining_before_usd": PHASE517_AUTHORISATION_CAP_USD,
            "fits_phase517_authorisation": phase517_authorisation_fits,
            "worst_case_fits": bool(
                estimate["fits_phase_cap"]
                and estimate["fits_overall_budget"]
                and phase517_authorisation_fits
            ),
        },
        "authorisation": {
            "fresh_full_audits_max": 3,
            "primary_audits": 1,
            "diagnostic_audits": 2,
            "primary_audit_ordinal": 1,
            "diagnostic_audit_ordinals": [2, 3],
            "same_frozen_revision": 6,
            "targeted_structured_repairs_max": 0,
            "targeted_repairs_planned": 0,
            "legal_calls_planned": 0,
            "llm_repair_calls_planned": 0,
            "full_regeneration_planned": False,
            "phase517_authorisation_cap_usd": PHASE517_AUTHORISATION_CAP_USD,
            "no_full_regeneration": True,
            "dry_run": True,
            "external_writes": 0,
            "human_approval": "not automatic; a real Workspace decision remains required",
            "publication": "not allowed",
            "provisioning": "not allowed",
            "critic_model": CRITIC_MODEL,
            "legal_model_if_genuinely_needed": LEGAL_MODEL,
        },
        "credentials": {
            "openai_configured": bool(base.has_openai),
            "anthropic_configured": bool(base.has_anthropic),
            "values_not_recorded": True,
        },
        "baseline": {
            "path": _file_binding(BASELINE_JSON),
            "check": {
                "ok": baseline_check["ok"],
                "errors": baseline_check["errors"],
                "protected_files_checked": baseline_check["protected_files_checked"],
                "audit_trail": baseline_check["audit_trail"],
                "budget_attempts_preserved": baseline_check[
                    "budget_attempts_preserved"
                ],
            },
        },
        "prior_phase517_audit_exists": bool(existing_revision_6),
        "prior_phase517_attempt_exists": bool(phase_attempts),
        "ready_for_live": ready_for_live,
        "external_writes": 0,
        "paid_calls_made_by_preflight": 0,
        "network_calls_made_by_preflight": 0,
    }
    _write_json(PREFLIGHT_JSON, preflight)
    return preflight


# --------------------------------------------------------------------------------------
# Input freeze
# --------------------------------------------------------------------------------------


def _render_pdf(
    document: dict[str, Any], path: pathlib.Path, *, status_note: str
) -> dict[str, Any]:
    render_sow_pdf(SOWDocument.model_validate(document), path, status_note=status_note)
    reader = PdfReader(str(path))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    check = verify_pdf_consistency(
        document, text, expected_schedules=["Schedule 1", "Schedule 2"]
    )
    return {
        "path": _relative(path),
        "sha256": _sha_file(path),
        "bytes": path.stat().st_size,
        "pages": len(reader.pages),
        "consistency": check,
        "contains_schedule_1": "Schedule 1" in text,
        "contains_schedule_2": "Schedule 2" in text,
    }


def _audit_group_id(context: dict[str, Any]) -> str:
    """One explicit group id shared by the primary and both diagnostic audits."""
    digest = str((context.get("snapshot") or {}).digest if hasattr(context.get("snapshot"), "digest") else context.get("snapshot"))
    return "audit-group-" + digest[:16]


def _freeze_inputs(
    context: dict[str, Any],
    preflight: dict[str, Any],
    *,
    audit_ordinal: int,
    audit_role: str,
) -> dict[str, Any]:
    inputs = context["inputs"]
    candidate = context["candidate"]
    snapshot = context["snapshot"]
    input_pdf = _render_pdf(
        candidate,
        INPUT_PDF,
        status_note=(
            "SCENARIO B CONTROLLED LIVE — REVISION 7 INPUT — FRESH FULL CRITIC AUDIT — "
            "TEST ONLY — NOT APPROVED — NOT PUBLISHED"
        ),
    )
    if not input_pdf["consistency"].get("ok"):
        raise RuntimeError("input PDF consistency failed; no paid call made")
    messages = _critic_messages(inputs, candidate, context["evidence_block"])
    # The request frozen before the call is the request the provider will actually see:
    # the schema hint is appended to the system message by prepare_with_schema (the same
    # preparation BaseLLMClient performs).  The freeze request and the CallRecorder request
    # must match byte-for-byte at message level.
    prepared_messages = sbl.prepare_with_schema(messages, CritiqueReport)
    request = _critic_request(prepared_messages)
    template_rules = _template_rules(inputs)
    freeze = trail.write_input_freeze_record(
        AUDIT_ROOT,
        audit_id=snapshot.audit_id,
        run_id=sb.LIVE_RUN_ID,
        revision_number=REVISION_NUMBER,
        attempt=audit_ordinal,
        input_document=candidate,
        blueprint=inputs["blueprint"],
        evidence_block=context["evidence_block"],
        template_rules=template_rules,
        critic_request=request,
        snapshot_digest=snapshot.digest,
        identifiers={
            "run_id": sb.LIVE_RUN_ID,
            "session_id": f"phase517-live-{audit_ordinal}",
            "revision": REVISION_NUMBER,
            "audit_role": audit_role,
            "audit_ordinal": audit_ordinal,
            "primary_or_diagnostic": "primary" if audit_role == "primary" else "diagnostic",
            "audit_group_id": _audit_group_id(context),
            "audit_id": snapshot.audit_id,
            "snapshot_hash": snapshot.digest,
            "model": CRITIC_MODEL,
            "provider": CRITIC_PROVIDER,
            "document_sha256": context["candidate_sha256"],
            "input_pdf_sha256": input_pdf["sha256"],
        },
        cost_guard={
            "model": CRITIC_MODEL,
            "input_tokens_estimate": preflight["critic_prompt"]["input_tokens_estimate"],
            "max_output_tokens": preflight["critic_prompt"]["max_output_tokens"],
            "worst_case_usd": preflight["critic_prompt"]["worst_case_usd"],
            "phase_remaining_before_usd": preflight["budget"][
                "phase_remaining_before_usd"
            ],
            "phase517_authorisation_cap_usd": PHASE517_AUTHORISATION_CAP_USD,
            "phase517_authorisation_remaining_before_usd": PHASE517_AUTHORISATION_CAP_USD,
        },
        extra_files={
            "input-pdf.pdf": INPUT_PDF.read_bytes(),
            "clarification-closures.json": CLARIFICATION_CLOSURES_JSON.read_bytes(),
            "owner-decisions.json": OWNER_DECISIONS_JSON.read_bytes(),
            "revision-6-to-7-diff.json": DIFF_JSON.read_bytes(),
            "commercial-terms.json": (
                ROOT / "docs" / "fin-509" / "scenario-b" / "commercial-terms.json"
            ).read_bytes(),
            "technical-blueprint.json": (
                ROOT / "docs" / "fin-509" / "scenario-b" / "technical-blueprint.json"
            ).read_bytes(),
            "semantic-support-matrix.json": (
                ROOT / "docs" / "fin-509" / "scenario-b" / "semantic-support-matrix.json"
            ).read_bytes(),
            "jira-notion-test-plan.json": (
                ROOT / "docs" / "fin-509" / "scenario-b" / "jira-notion-test-plan.json"
            ).read_bytes(),
            "business-brief.json": (
                ROOT / "docs" / "fin-509" / "scenario-b" / "business-brief.json"
            ).read_bytes(),
            "controlled-live-config.json": (
                ROOT / "docs" / "fin-509" / "scenario-b" / "controlled-live-config.json"
            ).read_bytes(),
            "synthetic-evidence-sources.json": (
                ROOT / "docs" / "fin-509" / "scenario-b" / "synthetic-evidence-sources.json"
            ).read_bytes(),
            "synthetic-confirmations.json": (
                ROOT / "docs" / "fin-509" / "scenario-b" / "synthetic-confirmations.json"
            ).read_bytes(),
            "deterministic-checks.json": CHECK_ARTIFACT_JSON.read_bytes(),
        },
        provenance={
            "phase": PHASE,
            "purpose": "freeze exact inputs and request before an authorised paid audit call",
            "critic_prompt_sha256": preflight["critic_prompt"]["estimated_prompt_sha256"],
            "parent": preflight["parent"],
            "clarification_closures_sha256": _sha_file(CLARIFICATION_CLOSURES_JSON),
            "owner_decisions_sha256": _sha_file(OWNER_DECISIONS_JSON),
            "revision_6_to_7_diff_sha256": _sha_file(DIFF_JSON),
            "audit_ordinal": audit_ordinal,
            "audit_role": audit_role,
            "deterministic_checks_sha256": _sha_file(CHECK_ARTIFACT_JSON),
            "phase517_authorisation_cap_usd": PHASE517_AUTHORISATION_CAP_USD,
            "open_clarifications": 0,
            "no_reference_sow": True,
            "no_expected_verdict": True,
            "legal_calls": 0,
            "repairs": 0,
            "external_writes": 0,
        },
    )
    summary = {
        "phase": PHASE,
        "generated_at_utc": _now(),
        "audit_entry_id": freeze["audit_entry_id"],
        "audit_id": snapshot.audit_id,
        "snapshot_digest": snapshot.digest,
        "document_sha256": context["candidate_sha256"],
        "input_document_file_sha256": freeze["input_document_sha256"],
        "blueprint_sha256": freeze["blueprint_sha256"],
        "evidence_block_sha256": freeze["evidence_block_sha256"],
        "critic_request_sha256": freeze["critic_request_sha256"],
        "critic_prompt_sha256": preflight["critic_prompt"]["estimated_prompt_sha256"],
        "template_rules_sha256": freeze["files"]["template-rules.json"],
        "input_pdf": input_pdf,
        "input_pdf_file_sha256": freeze["files"]["input-pdf.pdf"],
        "clarification_closures_file_sha256": freeze["files"][
            "clarification-closures.json"
        ],
        "owner_decisions_file_sha256": freeze["files"]["owner-decisions.json"],
        "revision_6_to_7_diff_file_sha256": freeze["files"][
            "revision-6-to-7-diff.json"
        ],
        "commercial_terms_file_sha256": freeze["files"]["commercial-terms.json"],
        "technical_blueprint_file_sha256": freeze["files"]["technical-blueprint.json"],
        "semantic_matrix_file_sha256": freeze["files"][
            "semantic-support-matrix.json"
        ],
        "deterministic_checks_file_sha256": freeze["files"][
            "deterministic-checks.json"
        ],
        "input_tokens_estimate": preflight["critic_prompt"]["input_tokens_estimate"],
        "max_output_tokens": preflight["critic_prompt"]["max_output_tokens"],
        "model": CRITIC_MODEL,
        "provider": CRITIC_PROVIDER,
        "worst_case_usd": preflight["critic_prompt"]["worst_case_usd"],
        "budget": preflight["budget"],
        "files": freeze["files"],
        "directory": freeze["directory"],
        "provenance_path": freeze["path"],
        "immutable": True,
        "paid_calls_made_before_freeze": 0,
        "audit_ordinal": audit_ordinal,
        "audit_role": audit_role,
    }
    _write_json(
        DOCS / f"phase5.17-input-freeze-{audit_ordinal}.json", summary
    )
    return {
        "freeze": freeze,
        "summary": summary,
        "messages": prepared_messages,
        "request": request,
    }


# --------------------------------------------------------------------------------------
# The single real Critic call
# --------------------------------------------------------------------------------------


def _state_for_critic(context: dict[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(context["state"])


def _save_call_capture(
    call: dict[str, Any],
    *,
    context: dict[str, Any],
    preflight: dict[str, Any],
    freeze_summary: dict[str, Any],
    call_count: int,
    audit_ordinal: int,
    audit_role: str,
) -> None:
    """Write immediately after the provider response, before any later processing can fail."""
    payload = {
        "phase": PHASE,
        "captured_at_utc": _now(),
        "audit_id": context["snapshot"].audit_id,
        "snapshot_digest": context["snapshot"].digest,
        "revision": REVISION_NUMBER,
        "call_count": call_count,
        "audit_ordinal": audit_ordinal,
        "audit_role": audit_role,
        "model": call.get("model"),
        "provider": call.get("provider"),
        "cost_usd": call.get("cost_usd"),
        "prompt_tokens": call.get("prompt_tokens"),
        "completion_tokens": call.get("completion_tokens"),
        "cached_tokens": call.get("cached_tokens"),
        "finish_reason": call.get("finish_reason"),
        "success": call.get("success"),
        "error": call.get("error"),
        "freeze_entry_id": freeze_summary.get("audit_entry_id"),
        "request": {
            "schema": call.get("schema"),
            "node": call.get("node"),
            "model_requested": call.get("model_requested"),
            "max_tokens_requested": call.get("max_tokens_requested"),
            "messages": call.get("messages") or [],
        },
        "raw_response_text": str(call.get("raw_response_text") or ""),
        "freeze_prompt_sha256": preflight["critic_prompt"]["estimated_prompt_sha256"],
    }
    # A capture-file failure must never discard or fail a paid provider response; the
    # in-memory recorder and the later audit-trail write still hold the exact call.
    with contextlib.suppress(Exception):
        _write_json(DOCS / f"phase5.17-audit-call-{audit_ordinal}.json", payload)


def _call_critic(
    context: dict[str, Any],
    preflight: dict[str, Any],
    freeze: dict[str, Any],
    *,
    session_id: str,
    audit_ordinal: int,
    audit_role: str,
    session_budget_usd: float,
) -> dict[str, Any]:
    inputs = context["inputs"]
    settings = _settings(max_retries=1, session_budget_usd=session_budget_usd)
    os.environ["SOWSPRINT_CLARIFICATION_DB"] = str(ROOT / sb.LIVE_CLARIFICATION_DB)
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
            call_count=len(recorder.calls),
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
    state = _state_for_critic(context)
    try:
        with sbl.scenario_b_prompt_patches(inputs):
            audit_update = nodes.critic(state)
    finally:
        recorder.restore()
    report = ledger.report()
    return {
        "update": audit_update,
        "calls": list(recorder.calls),
        "report": report.model_dump(mode="json"),
        "finished_at_utc": _now(),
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


# --------------------------------------------------------------------------------------
# Finalisation, audit record and store persistence
# --------------------------------------------------------------------------------------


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


def _findings_blocking(findings: list[dict[str, Any]]) -> int:
    return sum(
        1
        for finding in findings
        if str(finding.get("severity") or "").lower() in {"high", "critical"}
    )


def _write_audit_entry(
    *,
    context: dict[str, Any],
    final_audit: dict[str, Any],
    call: dict[str, Any] | None,
    freeze: dict[str, Any],
    audit_ordinal: int,
    audit_role: str,
) -> dict[str, Any]:
    inputs = context["inputs"]
    snapshot = context["snapshot"]
    trace = final_audit.get("audit_trace") or {}
    actual_request = {
        "schema": (call or {}).get("schema") or "CritiqueReport",
        "node": (call or {}).get("node") or "critic",
        "model_requested": (call or {}).get("model_requested"),
        "max_tokens_requested": (call or {}).get("max_tokens_requested"),
        "messages": (call or {}).get("messages") or [],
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
    cost = {
        "prompt_tokens": int((call or {}).get("prompt_tokens") or 0),
        "completion_tokens": int((call or {}).get("completion_tokens") or 0),
        "cached_tokens": int((call or {}).get("cached_tokens") or 0),
        "cost_usd": round(float((call or {}).get("cost_usd") or 0.0), 6),
        "model": (call or {}).get("model") or final_audit.get("audit_identifiers", {}).get("model"),
        "provider": (call or {}).get("provider")
        or final_audit.get("audit_identifiers", {}).get("provider"),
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
        template_rules=_template_rules(inputs),
        critic_request=actual_request,
        raw_response_text=raw_response,
        parsed_response=trace.get("raw_structured_response") or {},
        calibration=trace.get("calibration") or {},
        deterministic_checks=trace.get("deterministic_checks") or [],
        final_verdict=final_audit,
        snapshot_digest=snapshot.digest,
        identifiers={
            **(final_audit.get("audit_identifiers") or {}),
            "audit_role": audit_role,
            "audit_ordinal": audit_ordinal,
            "primary_or_diagnostic": "primary" if audit_role == "primary" else "diagnostic",
            "audit_group_id": _audit_group_id(context),
            "phase_audit_calls": 3,
        },
        cost=cost,
        provenance={
            "phase": PHASE,
            "live_path": (
                "deterministic Revision 7 B19-B25 owner decisions + Blueprint v1.3.0 + commercial "
                "sync + independent real Critic audit + mandatory deterministic Scenario B checks"
            ),
            "audit_ordinal": audit_ordinal,
            "audit_role": audit_role,
            "generator": {
                "type": "deterministic_revision_6_b13_b18_owner_decisions",
                "function": (
                    "sowsprint.review.scenario_b_upgrade."
                    "build_scenario_b_revision_7_candidate"
                ),
                "llm_calls": 0,
                "network_calls": 0,
                "full_regeneration": False,
                "parent_revision": PARENT_REVISION_NUMBER,
                "document_sha256": context["candidate_sha256"],
                "revision_6_findings_resolved": rules.revision_6_finding_resolution(
                    context["candidate"],
                    inputs["commercial"],
                    inputs["blueprint_fixture"],
                ),
                "commercial_sync_report": context["artifact"].get("sync_report"),
            },
            "legal_calls": 0,
            "targeted_repair_calls": 0,
            "additional_full_audits_after_this": 0,
            "freeze": {
                "audit_entry_id": freeze["summary"]["audit_entry_id"],
                "critic_prompt_sha256": freeze["summary"]["critic_prompt_sha256"],
                "critic_request_sha256": freeze["summary"]["critic_request_sha256"],
                "input_pdf_sha256": freeze["summary"]["input_pdf"]["sha256"],
                "input_pdf_trail_file_sha256": freeze["summary"]["input_pdf_file_sha256"],
                "clarification_closures_sha256": freeze["summary"][
                    "clarification_closures_file_sha256"
                ],
                "owner_decisions_sha256": freeze["summary"][
                    "owner_decisions_file_sha256"
                ],
                "revision_6_to_7_diff_sha256": freeze["summary"][
                    "revision_6_to_7_diff_file_sha256"
                ],
                "commercial_terms_sha256": freeze["summary"][
                    "commercial_terms_file_sha256"
                ],
                "technical_blueprint_sha256": freeze["summary"][
                    "technical_blueprint_file_sha256"
                ],
                "semantic_matrix_sha256": freeze["summary"][
                    "semantic_matrix_file_sha256"
                ],
                "deterministic_checks_sha256": freeze["summary"][
                    "deterministic_checks_file_sha256"
                ],
                "freeze_provenance_sha256": _sha_file(
                    pathlib.Path(str(freeze["summary"]["provenance_path"]))
                ),
            },
            "critic_request_sha256": actual_request_sha256(actual_prompt_messages),
            "critic_request_matches_freeze": (
                _canonical(actual_prompt_messages) == _canonical(freeze_prompt_messages)
            ),
            "raw_response_sha256": _sha_text(raw_response),
            "input_document_sha256": sb.canonical_digest(context["candidate"]),
            "blueprint_sha256": _sha_file(
                ROOT / "docs" / "fin-509" / "scenario-b" / "technical-blueprint.json"
            ),
            "rules_version": sbl.SCENARIO_B_RULES_VERSION,
            "semantic_verification_version": inputs["semantic_matrix"].get(
                "semantic_verification_version"
            ),
            "commercial_record_version": inputs["commercial"].get(
                "commercial_record_version"
            ),
            "live_config_version": inputs["config"].get("live_config_version"),
            "parent": {
                "revision": PARENT_REVISION_NUMBER,
                "snapshot_digest": context["parent_store"].snapshot_hash,
                "audit_id": context["parent_store"].audit_id,
                "audit_entry_id": context["parent_saved"]["audit_entry_id"],
            },
            "open_clarifications": 0,
            "phase517_authorisation_cap_usd": PHASE517_AUTHORISATION_CAP_USD,
            "no_reference_sow": True,
            "no_expected_verdict": True,
            "no_mock_audit": True,
            "external_writes": 0,
        },
    )


def actual_request_sha256(messages: list[dict[str, Any]]) -> str:
    return _canonical(messages)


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
        created_at=_now(),
    )
    store.save_revision(record)
    return record


def _save_run_state(
    *,
    status: str,
    stage: str,
    cost_usd: float,
    halt_reason: str = "",
) -> None:
    store = RunStore.from_url(f"sqlite:///{RUNS_DB}")
    current = store.get_run(sb.LIVE_RUN_ID)
    if current is None:
        raise RuntimeError("Scenario B run disappeared while saving revision 7")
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


# --------------------------------------------------------------------------------------
# Workspace and integrations (success only)
# --------------------------------------------------------------------------------------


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



def _update_budget(
    *,
    preflight: dict[str, Any],
    call: dict[str, Any] | None,
    call_report: dict[str, Any] | None,
    live_result: dict[str, Any],
) -> dict[str, Any]:
    ledger = _budget_ledger()
    cost = round(float((call or {}).get("cost_usd") or 0.0), 6)
    spent_before = float(preflight["budget"]["phase_spent_before_usd"])
    remaining_before = float(preflight["budget"]["phase_remaining_before_usd"])
    total_spent_before = float(
        preflight["budget"]["total_approved_spent_before_usd"]
    )
    attempt = {
        "attempt_label": f"phase517-live-{live_result['started_at_utc']}",
        "phase": PHASE,
        "status": live_result.get("status"),
        "started_at_utc": live_result["started_at_utc"],
        "finished_at_utc": live_result.get("finished_at_utc"),
        "calls": [
            {
                "label": "critic",
                "node": "critic",
                "schema": "CritiqueReport",
                "success": bool((call or {}).get("success")),
                "model": (call or {}).get("model"),
                "provider": (call or {}).get("provider"),
                "prompt_tokens": (call or {}).get("prompt_tokens"),
                "completion_tokens": (call or {}).get("completion_tokens"),
                "cost_usd": (call or {}).get("cost_usd"),
                "max_tokens_requested": (call or {}).get("max_tokens_requested"),
                "finish_reason": (call or {}).get("finish_reason"),
            }
        ],
        "external_writes": 0,
        "ledger": call_report or {},
        "preflight_estimate": preflight["critic_prompt"],
        "spent_usd": cost,
        "remaining_phase_usd": round(remaining_before - cost, 6),
        "phase517_authorisation_cap_usd": PHASE517_AUTHORISATION_CAP_USD,
        "phase517_remaining_after_usd": round(
            PHASE517_AUTHORISATION_CAP_USD - cost, 6
        ),
        "result_summary": {
            "status": live_result.get("status"),
            "final_success": live_result.get("final_success", False),
            "failure": live_result.get("failure", ""),
            "fresh_audits_used": 1,
            "targeted_repairs_used": 0,
            "legal_calls_used": 0,
        },
    }
    ledger.setdefault("attempts", []).append(attempt)
    spent_after = round(spent_before + cost, 6)
    ledger["spent_usd"] = spent_after
    ledger["remaining_usd"] = round(float(ledger.get("cap_usd") or 0.0) - spent_after, 6)
    ledger["total_approved_spent_usd"] = round(total_spent_before + cost, 6)
    ledger["total_approved_remaining_usd"] = round(
        APPROVED_BUDGET_USD - ledger["total_approved_spent_usd"], 6
    )
    ledger["last_phase"] = PHASE
    _write_json(BUDGET_LEDGER_JSON, ledger)
    summary = {
        "phase": PHASE,
        "generated_at_utc": _now(),
        "continuation_cap_usd": EXPECTED_PHASE_CAP_USD,
        "phase_spent_before_usd": spent_before,
        "phase_remaining_before_usd": remaining_before,
        "spent_this_continuation_usd": cost,
        "phase_spent_after_usd": spent_after,
        "phase_remaining_after_usd": ledger["remaining_usd"],
        "prior_total_spent_usd": total_spent_before,
        "total_approved_spent_usd": ledger["total_approved_spent_usd"],
        "total_approved_remaining_usd": ledger["total_approved_remaining_usd"],
        "approved_budget_usd": APPROVED_BUDGET_USD,
        "embedding_cost_usd": 0.0,
        "legal_cost_usd": 0.0,
        "targeted_repair_cost_usd": 0.0,
        "critic_cost_usd": cost,
        "critic_calls": 1 if call is not None else 0,
        "phase517_authorisation_cap_usd": PHASE517_AUTHORISATION_CAP_USD,
        "phase517_spent_before_usd": 0.0,
        "phase517_spent_this_call_usd": cost,
        "phase517_remaining_after_usd": round(
            PHASE517_AUTHORISATION_CAP_USD - cost, 6
        ),
        "calls": [
            {
                "label": "critic",
                "model": (call or {}).get("model"),
                "provider": (call or {}).get("provider"),
                "prompt_tokens": (call or {}).get("prompt_tokens"),
                "completion_tokens": (call or {}).get("completion_tokens"),
                "cached_tokens": (call or {}).get("cached_tokens"),
                "cost_usd": (call or {}).get("cost_usd"),
                "max_tokens_requested": (call or {}).get("max_tokens_requested"),
                "finish_reason_live": True,
            }
        ]
        if call is not None
        else [],
        "ledger": call_report or {},
        "ledger_attempt_label": attempt["attempt_label"],
        "ledger_path": _relative(BUDGET_LEDGER_JSON),
        "external_writes": 0,
        "note": (
            "Phase 5.16C used the authorised USD 3.00 allocation from the existing remaining "
            "budget; the ledger cap of USD 5.00 was not changed and no new cap was created. "
            "Historical attempt rows 1-4 are preserved byte-equivalently."
        ),
    }
    _write_json(BUDGET_SUMMARY_JSON, summary)
    return summary


# --------------------------------------------------------------------------------------
# Orchestration
# --------------------------------------------------------------------------------------


def _phase517_spent(ledger: dict[str, Any]) -> float:
    return round(
        sum(
            float(item.get("spent_usd") or 0.0)
            for item in ledger.get("attempts") or []
            if str(item.get("phase") or "") == PHASE
        ),
        6,
    )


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
) -> dict[str, Any]:
    ledger = _budget_ledger()
    cap = float(ledger.get("cap_usd") or 0.0)
    spent_before = float(ledger.get("spent_usd") or 0.0)
    total_before = float(ledger.get("total_approved_spent_usd") or 0.0)
    phase517_spent_before = _phase517_spent(ledger)
    cost = round(float((call or {}).get("cost_usd") or 0.0), 6)
    attempt = {
        "attempt_label": f"phase517-audit-{audit_ordinal}-{started_at}",
        "phase": PHASE,
        "audit_ordinal": audit_ordinal,
        "audit_role": audit_role,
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
                "prompt_tokens": (call or {}).get("prompt_tokens"),
                "completion_tokens": (call or {}).get("completion_tokens"),
                "cost_usd": (call or {}).get("cost_usd"),
                "max_tokens_requested": (call or {}).get("max_tokens_requested"),
                "finish_reason": (call or {}).get("finish_reason"),
            }
        ]
        if call is not None
        else [],
        "external_writes": 0,
        "ledger": call_report or {},
        "preflight_estimate": {},
        "spent_usd": cost,
        "phase_remaining_before_usd": round(cap - spent_before, 6),
        "remaining_phase_usd": round(cap - spent_before - cost, 6),
        "phase517_authorisation_cap_usd": PHASE517_AUTHORISATION_CAP_USD,
        "phase517_spent_before_usd": phase517_spent_before,
        "phase517_remaining_before_usd": round(
            PHASE517_AUTHORISATION_CAP_USD - phase517_spent_before, 6
        ),
        "phase517_remaining_after_usd": round(
            PHASE517_AUTHORISATION_CAP_USD - phase517_spent_before - cost, 6
        ),
        "result_summary": {
            "audit_status": audit_status,
            **result_summary,
        },
    }
    ledger.setdefault("attempts", []).append(attempt)
    spent_after = round(spent_before + cost, 6)
    ledger["spent_usd"] = spent_after
    ledger["remaining_usd"] = round(cap - spent_after, 6)
    ledger["total_approved_spent_usd"] = round(total_before + cost, 6)
    ledger["total_approved_remaining_usd"] = round(
        APPROVED_BUDGET_USD - ledger["total_approved_spent_usd"], 6
    )
    ledger["last_phase"] = PHASE
    _write_json(BUDGET_LEDGER_JSON, ledger)
    return attempt


def _write_budget_summary(
    preflight: dict[str, Any], attempts: list[dict[str, Any]]
) -> dict[str, Any]:
    ledger = _budget_ledger()
    phase517_spent = _phase517_spent(ledger)
    summary = {
        "phase": PHASE,
        "generated_at_utc": _now(),
        "continuation_cap_usd": EXPECTED_PHASE_CAP_USD,
        "phase_spent_before_usd": preflight["budget"]["phase_spent_before_usd"],
        "phase_remaining_before_usd": preflight["budget"]["phase_remaining_before_usd"],
        "spent_this_phase_usd": phase517_spent,
        "phase_spent_after_usd": ledger["spent_usd"],
        "phase_remaining_after_usd": ledger["remaining_usd"],
        "prior_total_spent_usd": preflight["budget"]["total_approved_spent_before_usd"],
        "total_approved_spent_usd": ledger["total_approved_spent_usd"],
        "total_approved_remaining_usd": ledger["total_approved_remaining_usd"],
        "approved_budget_usd": APPROVED_BUDGET_USD,
        "embedding_cost_usd": 0.0,
        "legal_cost_usd": 0.0,
        "targeted_repair_cost_usd": 0.0,
        "critic_cost_usd": round(
            sum(float(item.get("spent_usd") or 0.0) for item in attempts), 6
        ),
        "critic_calls": sum(
            len(item.get("calls") or []) for item in attempts
        ),
        "phase517_authorisation_cap_usd": PHASE517_AUTHORISATION_CAP_USD,
        "phase517_spent_before_usd": 0.0,
        "phase517_spent_this_phase_usd": phase517_spent,
        "phase517_remaining_after_usd": round(
            PHASE517_AUTHORISATION_CAP_USD - phase517_spent, 6
        ),
        "audits": [
            {
                "audit_ordinal": item.get("audit_ordinal"),
                "audit_role": item.get("audit_role"),
                "attempt_label": item.get("attempt_label"),
                "spent_usd": item.get("spent_usd"),
                "phase517_remaining_after_usd": item.get(
                    "phase517_remaining_after_usd"
                ),
                "calls": item.get("calls") or [],
                "result_summary": item.get("result_summary") or {},
            }
            for item in attempts
        ],
        "ledger_attempt_labels": [item.get("attempt_label") for item in attempts],
        "ledger_path": _relative(BUDGET_LEDGER_JSON),
        "external_writes": 0,
        "note": (
            "Phase 5.16C used exactly three Critic calls on the same frozen Revision 7, within "
            "the authorised USD 3.00 allocation from the existing remaining budget; the ledger "
            "cap of USD 5.00 was not changed. Historical attempt rows 1-5 are preserved "
            "byte-equivalently."
        ),
        "ledger": ledger,
    }
    _write_json(BUDGET_SUMMARY_JSON, summary)
    return summary


def _norm_text(value: Any) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", str(value or "").lower()))


def _token_set(value: Any) -> set[str]:
    return set(_norm_text(value).split())


def _finding_tokens(finding: dict[str, Any]) -> set[str]:
    return _token_set(
        f"{finding.get('location') or ''} {finding.get('description') or ''}"
    )


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return round(len(left & right) / len(left | right), 6)


def _findings_semantically_match(
    left: dict[str, Any], right: dict[str, Any], *, threshold: float = 0.45
) -> bool:
    left_location = _norm_text(left.get("location"))
    right_location = _norm_text(right.get("location"))
    location_match = bool(
        left_location
        and right_location
        and (
            left_location == right_location
            or left_location in right_location
            or right_location in left_location
        )
    )
    description_similarity = _jaccard(
        _token_set(left.get("description")), _token_set(right.get("description"))
    )
    combined_similarity = _jaccard(_finding_tokens(left), _finding_tokens(right))
    return bool(
        (location_match and description_similarity >= threshold)
        or combined_similarity >= 0.55
    )


def _new_material_diagnostic_findings(
    primary_findings: list[dict[str, Any]],
    diagnostic_findings: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    material_severities = {"medium", "high", "critical"}
    blocking_categories = {
        "hallucination",
        "missing_clause",
        "commercial_risk",
        "scope_drift",
    }
    new: list[dict[str, Any]] = []
    for finding in diagnostic_findings:
        if any(
            _findings_semantically_match(finding, primary)
            for primary in primary_findings
        ):
            continue
        severity = str(finding.get("severity") or "").lower()
        category = str(finding.get("category") or "").lower()
        if severity in material_severities or category in blocking_categories:
            new.append(finding)
    return new


def _base_result(
    preflight: dict[str, Any], context: dict[str, Any], *, started_at: str
) -> dict[str, Any]:
    return {
        "phase": PHASE,
        "scenario_id": sb.SCENARIO_ID,
        "run_id": sb.LIVE_RUN_ID,
        "started_at_utc": started_at,
        "status": "running",
        "final_success": False,
        "failure": "",
        "preflight": preflight,
        "candidate": {
            "artifact": _file_binding(CANDIDATE_JSON),
            "document_sha256": context["candidate_sha256"],
            "revision": REVISION_NUMBER,
        },
        "parent": {
            "revision": PARENT_REVISION_NUMBER,
            "snapshot_digest": context["parent_store"].snapshot_hash,
            "audit_id": context["parent_store"].audit_id,
            "audit_entry_id": context["parent_saved"]["audit_entry_id"],
        },
        "snapshot": {
            "audit_id": context["snapshot"].audit_id,
            "digest": context["snapshot"].digest,
            "version": context["snapshot"].version,
            "plan_hash": context["snapshot"].plan_hash,
            "destinations": list(context["snapshot"].destinations),
        },
        "evidence_chunks": len(context["chunks"]),
        "evidence_block_sha256": _sha_text(context["evidence_block"]),
        "rules_version": sbl.SCENARIO_B_RULES_VERSION,
        "commercial_record_version": context["inputs"]["commercial"].get(
            "commercial_record_version"
        ),
        "semantic_verification_version": context["inputs"]["semantic_matrix"].get(
            "semantic_verification_version"
        ),
        "live_config_id": context["inputs"]["config"].get("live_config_id"),
        "live_config_version": context["inputs"]["config"].get("live_config_version"),
        "calls": [],
        "audit_trail_records": [],
        "models": {"critic": CRITIC_MODEL, "legal_calls": 0, "repair_calls": 0},
        "audit_plan": [
            {"audit_ordinal": 1, "audit_role": "primary"},
            {"audit_ordinal": 2, "audit_role": "diagnostic"},
            {"audit_ordinal": 3, "audit_role": "diagnostic"},
        ],
        "primary_audit_ordinal": 1,
        "diagnostic_audit_ordinals": [2, 3],
        "external_writes": 0,
        "owner_decisions": _file_binding(OWNER_DECISIONS_JSON),
        "revision_6_findings_resolved": rules.revision_6_finding_resolution(
            context["candidate"],
            context["inputs"]["commercial"],
            context["inputs"]["blueprint_fixture"],
        ),
    }


def _budget_snapshot() -> dict[str, float]:
    ledger = _budget_ledger()
    cap = float(ledger.get("cap_usd") or 0.0)
    spent = float(ledger.get("spent_usd") or 0.0)
    total_spent = float(ledger.get("total_approved_spent_usd") or 0.0)
    phase517_spent = _phase517_spent(ledger)
    return {
        "continuation_cap_usd": cap,
        "continuation_spent_usd": spent,
        "continuation_remaining_usd": round(cap - spent, 6),
        "phase517_spent_usd": phase517_spent,
        "phase517_remaining_usd": round(
            PHASE517_AUTHORISATION_CAP_USD - phase517_spent, 6
        ),
        "total_approved_spent_usd": total_spent,
        "total_approved_remaining_usd": round(APPROVED_BUDGET_USD - total_spent, 6),
    }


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


def _audit_summary(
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
        "spent_usd": attempt.get("spent_usd"),
        "phase517_remaining_after_usd": attempt.get(
            "phase517_remaining_after_usd"
        ),
        "quality_score": final_audit.get("quality_score"),
        "raw_quality_score": final_audit.get("raw_quality_score"),
        "grounding_ratio": final_audit.get("grounding_ratio"),
        "hallucination_score": final_audit.get("hallucination_score"),
        "findings": final_audit.get("findings") or [],
        "blocking_findings_count": _findings_blocking(
            final_audit.get("findings") or []
        ),
        "audit_status": final_audit.get("audit_status"),
        "audit_execution_status": final_audit.get("audit_execution_status"),
        "document_quality_status": final_audit.get("document_quality_status"),
        "candidate_acceptance_status": final_audit.get(
            "candidate_acceptance_status"
        ),
        "human_approval_status": final_audit.get("human_approval_status"),
        "publication_eligibility": final_audit.get("publication_eligibility"),
        "audit_status_reason": final_audit.get("audit_status_reason"),
        "audit_error": final_audit.get("audit_error"),
    }


def _audit_usable(summary: dict[str, Any]) -> bool:
    return bool(
        summary.get("audit_execution_status") == "PASS"
        and summary.get("audit_status") in {"PASS", "FAIL"}
    )


def _build_audit_group(
    context: dict[str, Any],
    audit_summaries: list[dict[str, Any]],
    full_audits: dict[int, dict[str, Any]],
) -> dict[str, Any]:
    """Build the explicit P0.2 primary/diagnostic audit binding from the frozen audits."""
    entries: list[dict[str, Any]] = []
    for summary in audit_summaries:
        ordinal = int(summary["audit_ordinal"])
        final = full_audits.get(ordinal) or {}
        findings = final.get("findings") or []
        entries.append(
            {
                "role": summary["audit_role"],
                "audit_entry_id": summary["audit_entry_id"],
                "audit_id": summary["audit_id"],
                "snapshot_digest": summary["snapshot_digest"],
                "rules_version": sbl.SCENARIO_B_RULES_VERSION,
                "severity_rules_version": SEVERITY_RULES_VERSION,
                "results": {
                    "audit_execution_status": final.get("audit_execution_status"),
                    "document_quality_status": final.get("document_quality_status"),
                    "candidate_acceptance_status": final.get(
                        "candidate_acceptance_status"
                    ),
                    "findings_count": len(findings),
                    "blocking_findings_count": _findings_blocking(findings),
                    "quality_score": final.get("quality_score"),
                    "grounding_ratio": final.get("grounding_ratio"),
                },
            }
        )
    primary = next((item for item in entries if item["role"] == "primary"), None)
    diagnostics = [item for item in entries if item["role"] == "diagnostic"]
    return {
        "audit_group_id": _audit_group_id(context),
        "audit_id": context["snapshot"].audit_id,
        "primary_audit_entry_id": primary["audit_entry_id"] if primary else "",
        "diagnostic_audit_entry_ids": [item["audit_entry_id"] for item in diagnostics],
        "snapshot_digest": context["snapshot"].digest,
        "rules_version": sbl.SCENARIO_B_RULES_VERSION,
        "severity_rules_version": SEVERITY_RULES_VERSION,
        "audits": entries,
    }


def run_live() -> int:
    preflight = run_preflight()
    if not preflight.get("ready_for_live"):
        print("PREFLIGHT_NOT_READY — no paid call made")
        return 2
    started = _now()
    context = _load_context()
    result = _base_result(preflight, context, started_at=started)
    per_call_worst_case = float(preflight["critic_prompt"]["worst_case_usd"])
    attempts: list[dict[str, Any]] = []
    audit_summaries: list[dict[str, Any]] = []
    audit_entries: list[dict[str, Any]] = []
    freeze_summaries: list[dict[str, Any]] = []
    full_audits: dict[int, dict[str, Any]] = {}
    audit_report: dict[str, Any] = {
        "phase": PHASE,
        "scenario_id": sb.SCENARIO_ID,
        "run_id": sb.LIVE_RUN_ID,
        "revision": REVISION_NUMBER,
        "document_sha256": context["candidate_sha256"],
        "parent": result["parent"],
        "planned_audits": result["audit_plan"],
        "same_frozen_revision": True,
        "audits": [],
    }
    failure_reason = ""
    for ordinal, role in ((1, "primary"), (2, "diagnostic"), (3, "diagnostic")):
        budget_now = _budget_snapshot()
        available = min(
            budget_now["continuation_remaining_usd"],
            budget_now["phase517_remaining_usd"],
            budget_now["total_approved_remaining_usd"],
        )
        if per_call_worst_case > available + 1e-9:
            failure_reason = (
                f"budget guard stopped audit {ordinal}: worst case "
                f"{per_call_worst_case} exceeds available {available}"
            )
            break
        freeze = _freeze_inputs(
            context, preflight, audit_ordinal=ordinal, audit_role=role
        )
        freeze_summaries.append(freeze["summary"])
        baseline_after_freeze = _compare_baseline(_read_json(BASELINE_JSON))
        if not baseline_after_freeze["ok"]:
            failure_reason = (
                f"historical baseline changed while freezing audit {ordinal}: "
                + "; ".join(baseline_after_freeze["errors"])
            )
            break
        call_started = _now()
        call_payload = _call_critic(
            context,
            preflight,
            freeze,
            session_id=f"phase517-live-{ordinal}",
            audit_ordinal=ordinal,
            audit_role=role,
            session_budget_usd=min(
                budget_now["phase517_remaining_usd"],
                budget_now["continuation_remaining_usd"],
            ),
        )
        calls = call_payload["calls"]
        call = calls[0] if calls else None
        critique = (call_payload["update"] or {}).get("critique")
        audit_error = ""
        if len(calls) != 1:
            audit_error = f"expected exactly one Critic call for audit {ordinal}, observed {len(calls)}"
        elif not critique:
            audit_error = "the real Critic audit returned no usable report"
        if audit_error:
            final_audit = _failure_audit(
                reason=audit_error,
                audit_identifiers=(
                    {"audit_id": context["snapshot"].audit_id, "model": CRITIC_MODEL}
                ),
            )
            acceptance = final_audit["candidate_acceptance"]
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
                expected_changed_clauses=set(upgrade.REVISION_7_CHANGED_CLAUSES),
                expected_changed_fields=set(upgrade.REVISION_7_CHANGED_FIELDS),
            )
            final_audit = _finalise_audit(merged_audit, acceptance)
        audit_entry = _write_audit_entry(
            context=context,
            final_audit=final_audit,
            call=call,
            freeze=freeze,
            audit_ordinal=ordinal,
            audit_role=role,
        )
        finished = _now()
        attempt = _append_budget_attempt(
            audit_ordinal=ordinal,
            audit_role=role,
            call=call,
            call_report=call_payload["report"],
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
            },
        )
        attempts.append(attempt)
        summary = _audit_summary(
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
                "call_ledger": call_payload["report"],
                "calibration": final_audit.get("calibration_record"),
                "deterministic_checks": (final_audit.get("audit_trace") or {}).get(
                    "deterministic_checks"
                ),
                "candidate_acceptance": final_audit.get("candidate_acceptance"),
                "audit_identifiers": final_audit.get("audit_identifiers"),
                "freeze": freeze["summary"],
            }
        )
        _write_json(
            DOCS / f"phase5.17-audit-{ordinal}-report.json",
            audit_report["audits"][-1],
        )
        _write_json(LIVE_RESULT_JSON, {**result, "audits": audit_summaries})
        if audit_error:
            failure_reason = audit_error
            # Keep the remaining authorised independent audits if budget allows: the
            # authorisation is exactly three calls, not a retry of the failed one.
        if len(audit_summaries) < 3 and failure_reason and "budget guard" in failure_reason:
            break

    primary_summary = next(
        (item for item in audit_summaries if item["audit_role"] == "primary"), None
    )
    diagnostic_summaries = [
        item for item in audit_summaries if item["audit_role"] == "diagnostic"
    ]
    primary_final = full_audits.get(1)
    open_clarifications_after_audit = _open_clarification_ids()
    primary_ok = bool(
        primary_final
        and primary_final.get("audit_execution_status") == "PASS"
        and primary_final.get("document_quality_status") == "PASS"
        and primary_final.get("candidate_acceptance_status") == "ACCEPTED"
        and audit_report_passed(primary_final) is True
        and not (primary_final.get("findings") or [])
        and not open_clarifications_after_audit
        and primary_final.get("human_approval_status") == "NOT_REQUESTED"
        and primary_final.get("publication_eligibility") == "NOT_ELIGIBLE"
    )
    diagnostics_complete = bool(
        len(diagnostic_summaries) == 2
        and all(_audit_usable(item) for item in diagnostic_summaries)
    )
    new_material: list[dict[str, Any]] = []
    for diagnostic in diagnostic_summaries:
        new_material.extend(
            _new_material_diagnostic_findings(
                (primary_final or {}).get("findings") or [],
                diagnostic.get("findings") or [],
            )
        )
    if primary_ok and diagnostics_complete and not new_material:
        revision_status = "accepted"
        run_status = "awaiting_approval"
        stage = "approval"
        success = True
        reason = (
            "Primary independent audit passed, both diagnostic audits completed without new "
            "material violations, no open clarifications and all deterministic checks passed; "
            "Revision 7 is accepted as the working revision for human approval "
            "(human approval NOT_REQUESTED; publication NOT_ELIGIBLE)."
        )
    elif primary_ok:
        revision_status = "rejected"
        run_status = "failed"
        stage = "diagnostic_review"
        success = False
        reason = (
            "Primary audit passed but the reproducibility diagnostics block the approval "
            "handoff: "
            + (
                "not all diagnostic audits completed. "
                if not diagnostics_complete
                else f"{len(new_material)} new material diagnostic finding(s). "
            )
            + "Revision 7 is rejected; do not mark ready."
        )
    else:
        revision_status = "rejected"
        run_status = "failed"
        stage = "critic"
        success = False
        if primary_final:
            acceptance = primary_final.get("candidate_acceptance") or {}
            reason = str(acceptance.get("reason") or "")
            if not reason:
                reason = str(primary_final.get("audit_status_reason") or "")
            if not reason:
                reason = "Primary audit did not satisfy the mandatory acceptance gate."
        else:
            reason = failure_reason or "No primary audit result is available."
    audit_group = _build_audit_group(context, audit_summaries, full_audits)
    audit_report["audit_group"] = audit_group
    result["audit_group"] = audit_group
    if primary_final is not None:
        primary_final = {**primary_final, "audit_group": audit_group}
    # Store primary revision status only when the primary audit exists.
    primary_entry = None
    if primary_final is not None:
        primary_entry = next(
            item for item in audit_summaries if item["audit_role"] == "primary"
        )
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
        with contextlib.suppress(Exception):
            if success:
                render_sow_pdf(
                    SOWDocument.model_validate(context["candidate"]),
                    FINAL_PDF,
                    status_note=(
                        "SCENARIO B CONTROLLED LIVE — REVISION 7 ACCEPTED WORKING REVISION — "
                        "HUMAN APPROVAL NOT REQUESTED — NOT APPROVED — NOT PUBLISHED"
                    ),
                )
            elif revision_status == "paused":
                render_sow_pdf(
                    SOWDocument.model_validate(context["candidate"]),
                    DOCS / "phase5.17-paused-candidate.pdf",
                    status_note=(
                        "SCENARIO B CONTROLLED LIVE — REVISION 7 PAUSED FOR DIAGNOSTIC REVIEW — "
                        "NOT APPROVED — NOT PUBLISHED"
                    ),
                )
            else:
                render_sow_pdf(
                    SOWDocument.model_validate(context["candidate"]),
                    DOCS / "phase5.17-rejected-candidate.pdf",
                    status_note=(
                        "SCENARIO B CONTROLLED LIVE — REVISION 7 REJECTED — NOT APPROVED"
                    ),
                )
    result["audit_summaries"] = audit_summaries
    result["audit_plan"] = result["audit_plan"]
    result["primary_audit_ordinal"] = 1
    result["diagnostic_audit_ordinals"] = [2, 3]
    result["primary_audit"] = primary_summary
    result["diagnostic_audits"] = diagnostic_summaries
    result["primary_ok"] = primary_ok
    result["diagnostics_complete"] = diagnostics_complete
    result["new_material_diagnostic_findings"] = new_material
    result["open_clarifications_after_audit"] = open_clarifications_after_audit
    result["primary_outcome"] = (
        "PASS" if primary_ok else ("FAIL" if primary_final else "NO_RESULT")
    )
    result["revision_status"] = revision_status if primary_final is not None else "not_persisted"
    result["revision"] = {
        "number": REVISION_NUMBER,
        "status": revision_status if primary_final is not None else "not_persisted",
        "reason": reason,
        "snapshot_digest": context["snapshot"].digest,
        "audit_id": context["snapshot"].audit_id,
        "document_sha256": context["candidate_sha256"],
        "parent_number": PARENT_REVISION_NUMBER,
        "parent_digest": context["parent_store"].snapshot_hash,
        "parent_audit_id": context["parent_store"].audit_id,
    }
    result["revision_numbering"] = {
        "user_facing_revision": REVISION_NUMBER,
        "document_revision_index": DOCUMENT_REVISION_FIELD,
        "db_revision_number": REVISION_NUMBER,
        "pdf_status_note": f"Revision {REVISION_NUMBER}",
        "ui_revision": f"Revision {REVISION_NUMBER}",
    }
    result["owner_decision_artifact"] = _file_binding(OWNER_DECISIONS_JSON)
    result["commercial_sync_report"] = context["artifact"].get("sync_report")
    result["clarification_closure_artifact"] = _file_binding(
        CLARIFICATION_CLOSURES_JSON
    )
    result["deterministic_checks_artifact"] = _file_binding(CHECK_ARTIFACT_JSON)
    result["revision_6_findings_resolved"] = rules.revision_6_finding_resolution(
        context["candidate"],
        context["inputs"]["commercial"],
        context["inputs"]["blueprint_fixture"],
    )
    result["freeze_summaries"] = freeze_summaries
    result["audit_trail_records"] = audit_entries
    result["calls"] = [
        {
            key: call.get(key)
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
        }
        for item in audit_summaries
        for call in [item.get("call") or {}]
    ]
    result["freeze"] = freeze_summaries[0] if freeze_summaries else {}
    result["audit_trail_entry_id"] = (
        primary_entry.get("audit_entry_id") if primary_entry else ""
    )
    result["five_statuses"] = (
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
    result["status"] = (
        "passed"
        if success
        else ("paused" if revision_status == "paused" else "rejected")
    )
    result["final_success"] = success
    result["failure"] = "" if success else reason
    result["finished_at_utc"] = _now()
    result["audit_report_path"] = _relative(AUDIT_REPORT_JSON)
    audit_report["primary"] = primary_summary
    audit_report["diagnostics"] = diagnostic_summaries
    audit_report["primary_ok"] = primary_ok
    audit_report["diagnostics_complete"] = diagnostics_complete
    audit_report["new_material_diagnostic_findings"] = new_material
    audit_report["revision_status"] = result["revision_status"]
    audit_report["outcome"] = result["status"]
    _write_json(AUDIT_REPORT_JSON, audit_report)
    verification = _audit_trail_verification()
    baseline_final = _compare_baseline(_read_json(BASELINE_JSON))
    result["audit_trail_verification"] = verification
    result["baseline_final"] = {
        "ok": baseline_final["ok"],
        "errors": baseline_final["errors"],
        "protected_files_checked": baseline_final["protected_files_checked"],
        "budget_attempts_preserved": baseline_final["budget_attempts_preserved"],
    }
    result["revision_history"] = _revision_history(
        RunStore.from_url(f"sqlite:///{RUNS_DB}")
    )
    result["budget"] = _write_budget_summary(preflight, attempts)
    _write_json(LIVE_RESULT_JSON, result)
    baseline_budget = _read_json(BASELINE_JSON).get("budget_ledger_attempts") or []
    ledger_attempts = _budget_ledger().get("attempts") or []
    if ledger_attempts[: len(baseline_budget)] != baseline_budget:
        result["baseline_final"]["ok"] = False
        result["baseline_final"]["errors"].append(
            "historical budget attempt rows changed after appending Phase 5.16C"
        )
        _write_json(LIVE_RESULT_JSON, result)
    return 0 if success else (3 if revision_status == "paused" else 1)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="make the single authorised fresh Critic call; without it only preflight runs",
    )
    args = parser.parse_args(argv)
    if args.live:
        return run_live()
    preflight = run_preflight()
    print(
        json.dumps(
            {
                "ready_for_live": preflight["ready_for_live"],
                "candidate_matches_rebuild": preflight["candidate"][
                    "matches_deterministic_rebuild"
                ],
                "validation_ok": preflight["validation"]["candidate"]["ok"],
                "audit_trail_ok": preflight["baseline"]["check"]["audit_trail"]["ok"],
                "baseline_ok": preflight["baseline"]["check"]["ok"],
                "budget_matches_expected": preflight["budget"][
                    "matches_expected_continuation_cap"
                ],
                "phase_remaining_before_usd": preflight["budget"][
                    "phase_remaining_before_usd"
                ],
                "total_remaining_before_usd": preflight["budget"][
                    "total_approved_remaining_before_usd"
                ],
                "input_tokens_estimate": preflight["critic_prompt"][
                    "input_tokens_estimate"
                ],
                "max_output_tokens": preflight["critic_prompt"]["max_output_tokens"],
                "model": preflight["critic_prompt"]["model"],
                "worst_case_usd": preflight["critic_prompt"]["worst_case_usd"],
                "fits_phase_cap": preflight["critic_prompt"]["fits_phase_cap"],
                "fits_overall_budget": preflight["critic_prompt"]["fits_overall_budget"],
                "paid_calls": 0,
                "external_writes": 0,
            },
            indent=2,
        )
    )
    return 0 if preflight["ready_for_live"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
