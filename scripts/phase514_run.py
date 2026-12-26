#!/usr/bin/env python3
"""Phase 5.14D one authorised fresh full Critic audit of Scenario B Revision 4.

Default mode is an offline preflight: no model, network or external call is made.  ``--live``
performs the single authorised fresh full Critic audit with ``gpt-6.1-terra``:

* the exact Revision 4 candidate, Blueprint, evidence block, rules version, schema-bearing
  prompt and input PDF hash are frozen in a NEW immutable audit-trail row *before* the call;
* one real Critic call is made (no Legal call, no retry/fallback, no extra audit);
* the response is archived in its own new audit-trail row with the actual request, raw response,
  parsed response, normalization, calibration, deterministic checks, final verdict, five statuses,
  identifiers, cost and model/provider provenance;
* the unchanged Candidate Acceptance rule compares Revision 4 with Revision 3; only a complete
  fresh PASS plus ACCEPTED, with no open clarifications or active findings, is persisted as
  accepted, otherwise Revision 4 is persisted rejected;
* the Scenario B private store gets revision 4 with parent revision 3 and its audit lineage;
* on success only, the final PDF, static supplementary Workspace package and Jira/Notion dry-run
  plan are prepared.  The real running Workspace is prepared separately and is not approved by
  this runner.  No approval, publication, provisioning or external write is made.
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import hashlib
import json
import os
import pathlib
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
from sowsprint.provisioning import ProvisioningLedger  # noqa: E402
from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_audit_trail as trail  # noqa: E402
from sowsprint.review import scenario_b_live as sbl  # noqa: E402
from sowsprint.review import scenario_b_upgrade as upgrade  # noqa: E402
from sowsprint.review.audit_status import (  # noqa: E402
    QUALITY_PASS_THRESHOLD,
    audit_report_passed,
    unified_audit_status,
)
from sowsprint.review.decisions import ReviewerDecisions  # noqa: E402
from sowsprint.review.pdf_consistency import verify_pdf_consistency  # noqa: E402
from sowsprint.review.sow_review import workspace_review_state  # noqa: E402
from sowsprint.review.workflow import (  # noqa: E402
    ApprovalLedger,
    CorrectionResolutions,
)
from sowsprint.storage.store import RevisionRecord, RunStore  # noqa: E402
from sowsprint.telemetry import tracker  # noqa: E402
from sowsprint.telemetry.pricing import SHADOW_PRICE, lookup  # noqa: E402
from sowsprint.telemetry.tracker import estimate_tokens  # noqa: E402
from sowsprint.tools.registry import ToolRegistry  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
CANDIDATE_JSON = DOCS / "phase5.14b-revision-4-candidate.json"
DIFF_JSON = DOCS / "phase5.14b-revision-3-to-4-diff.json"
OWNER_IP_TEXT_JSON = DOCS / "phase5.14b-owner-approved-ip-text.json"
CLARIFICATION_CLOSURES_JSON = DOCS / "phase5.14c-clarification-closures.json"
PREFLIGHT_JSON = DOCS / "phase5.14-preflight.json"
BASELINE_JSON = DOCS / "phase5.14-protected-baseline.json"
FREEZE_SUMMARY_JSON = DOCS / "phase5.14-input-freeze.json"
INPUT_PDF = DOCS / "phase5.14-revision-4-input.pdf"
FINAL_PDF = DOCS / "phase5.14-final-sow.pdf"
AUDIT_REPORT_JSON = DOCS / "phase5.14-audit-report.json"
CALL_CAPTURE_JSON = DOCS / "phase5.14-audit-call.json"
LIVE_RESULT_JSON = DOCS / "phase5.14-live-result.json"
BUDGET_SUMMARY_JSON = DOCS / "phase5.14-budget.json"
BUDGET_LEDGER_JSON = DOCS / "phase5.12b-budget.json"
WORKSPACE_DIR = DOCS / "phase5.14-workspace"
REVIEW_HTML = WORKSPACE_DIR / "review-approval.html"
SCREENSHOT_DIR = DOCS / "phase5.14-screenshots"
REVIEW_DB = ROOT / "data" / "scenario_b_live" / "review_workflow.db"
PROVISIONING_DB = ROOT / "data" / "scenario_b_live" / "provisioning.db"
CLARIFICATION_DB = ROOT / "data" / "scenario_b_live" / "clarifications.db"
RUNS_DB = ROOT / sb.LIVE_STORE_PATH
AUDIT_ROOT = ROOT / "data" / "scenario_b_live" / "audit-trail"

PHASE = "5.14D"
PHASE514_SESSION_ID = "phase514-live-001"
REVISION_NUMBER = 4
DOCUMENT_REVISION_FIELD = 3
PARENT_REVISION_NUMBER = 3
CRITIC_ATTEMPT = 3
CRITIC_MODEL = "gpt-6.1-terra"
CRITIC_PROVIDER = "openai"
LEGAL_MODEL = "claude-opus-5-5"

# The current continuation cap and totals recorded at the end of Phase 5.13C.  Phase 5.14A
# spent USD 0.  The Phase 5.14 authorisation cap is USD 3.00, allocated from the existing
# remaining budget; no new cap is invented and the ledger's cap is not changed.
EXPECTED_PHASE_CAP_USD = 5.0
EXPECTED_PHASE_SPENT_BEFORE_USD = 1.081205
EXPECTED_PHASE_REMAINING_BEFORE_USD = 3.918795
EXPECTED_TOTAL_SPENT_BEFORE_USD = 14.840602
EXPECTED_TOTAL_REMAINING_BEFORE_USD = 9.159398
APPROVED_BUDGET_USD = 24.0
PHASE514_AUTHORISATION_CAP_USD = 3.0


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
        "docs/fin-509/phase5.14a-*",
        "docs/fin-509/phase5.14b-*",
        "docs/fin-509/phase5.14c-*",
        "docs/fin-509/scenario-b",
        "data/runs.db",
        "data/clarifications.db",
        "data/artifacts/run-0627ffc6a2ac",
        "data/scenario_b_live/audit-trail/audits/0001-*",
        "data/scenario_b_live/audit-trail/audits/0002-*",
        "data/scenario_b_live/audit-trail/audits/0003-*",
        "data/scenario_b_live/audit-trail/audits/0004-*",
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
    for number in (1, 2, 3):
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
            "SHA-256 baseline for Scenario A files, historical Scenario B Revision 1-3 "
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
    for number in ("1", "2", "3"):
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
    rebuilt = upgrade.build_scenario_b_revision_4_candidate(
        parent_saved["document"],
        live_inputs=inputs,
        generated_at=str(candidate.get("generated_at") or ""),
    )
    store = RunStore.from_url(f"sqlite:///{RUNS_DB}")
    parent_store = store.get_revision(sb.LIVE_RUN_ID, PARENT_REVISION_NUMBER)
    run = store.get_run(sb.LIVE_RUN_ID)
    if parent_store is None:
        raise RuntimeError("Scenario B store has no saved Revision 3")
    if run is None:
        raise RuntimeError("Scenario B run record is missing")
    evidence_block, evidence_result, chunks = sbl.build_evidence(inputs)
    state = {
        "session_id": PHASE514_SESSION_ID,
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
        "parent_matches_store_revision_3": (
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
        "approved_ip_statement_present": (
            context["artifact"].get("approved_ip_liability_statement")
            == str(candidate.get("intellectual_property") or "")
            or str(candidate.get("intellectual_property") or "").endswith(
                str(context["artifact"].get("approved_ip_liability_statement") or "")
            )
        ),
        "open_clarifications": _open_clarification_ids(),
        "b7_b8_b9_preserved": bool(
            (context["artifact"].get("b7_b8_b9_preserved_vs_5.13A-2") or {}).get(
                "all_preserved"
            )
        ),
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
        "scenario_b_consistency_checks": list(sb.SCENARIO_B_CONSISTENCY_CHECKS),
        "mandatory_deterministic_checks": [
            "blueprint_conformance",
            "schedule_completeness",
            "scenario_b_semantic_support",
            "scenario_b_commercial_consistency",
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
    messages: list[Any], *, settings: Any, phase_remaining: float, overall_remaining: float
) -> dict[str, Any]:
    prepared = sbl.prepare_with_schema(messages, CritiqueReport)
    prompt_text = "\n".join(str(message.content) for message in prepared)
    input_tokens = estimate_tokens(prompt_text) + 256
    max_output = ModelRouter(PHASE514_SESSION_ID, settings).max_tokens_for("critic")
    price = lookup(CRITIC_MODEL)
    actual_worst = price.cost(input_tokens, max_output)
    shadow_worst = SHADOW_PRICE.cost(input_tokens, max_output)
    worst_case = round(max(actual_worst, shadow_worst), 6)
    return {
        "messages": len(prepared),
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
        "fits_phase_cap": worst_case <= phase_remaining + 1e-9,
        "fits_overall_budget": worst_case <= overall_remaining + 1e-9,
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
    )
    base = get_settings()
    existing_revision_4 = [
        record
        for record in trail.list_audit_records(AUDIT_ROOT)
        if int((record.get("identifiers") or {}).get("revision") or 0) == REVISION_NUMBER
        and record.get("record_type") != "input_freeze"
    ]
    phase_attempts = [
        attempt
        for attempt in budget.get("attempts") or []
        if "phase514" in str(attempt.get("attempt_label") or "").lower()
    ]
    phase514_authorisation_fits = bool(
        estimate["worst_case_usd"] <= PHASE514_AUTHORISATION_CAP_USD + 1e-9
    )
    deterministic_ok = bool(
        validation["offline_validation"]["ok"]
        and validation["live_config_validation"]["ok"]
        and validation["candidate"]["ok"]
        and validation["candidate_matches_deterministic_rebuild"]
        and validation["parent_matches_saved_audit_input"]
        and validation["parent_matches_store_revision_3"]
        and validation["revision_numbering"]["consistent"]
        and validation["approved_ip_statement_present"]
        and validation["b7_b8_b9_preserved"]
        and validation["pdf_consistency"]["ok"]
        and not validation["open_clarifications"]
    )
    ready_for_live = bool(
        deterministic_ok
        and baseline_check["ok"]
        and budget_matches_expected
        and estimate["fits_phase_cap"]
        and estimate["fits_overall_budget"]
        and phase514_authorisation_fits
        and bool(base.has_openai)
        and not existing_revision_4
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
            "store_revision_3_snapshot_digest": context["parent_store"].snapshot_hash,
            "store_revision_3_audit_id": context["parent_store"].audit_id,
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
            "worst_case_usd": estimate["worst_case_usd"],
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
            "phase514_authorisation_cap_usd": PHASE514_AUTHORISATION_CAP_USD,
            "phase514_authorisation_remaining_before_usd": PHASE514_AUTHORISATION_CAP_USD,
            "fits_phase514_authorisation": phase514_authorisation_fits,
            "worst_case_fits": bool(
                estimate["fits_phase_cap"]
                and estimate["fits_overall_budget"]
                and phase514_authorisation_fits
            ),
        },
        "authorisation": {
            "fresh_full_audits_max": 1,
            "targeted_structured_repairs_max": 0,
            "targeted_repairs_planned": 0,
            "legal_calls_planned": 0,
            "llm_repair_calls_planned": 0,
            "full_regeneration_planned": False,
            "phase514_authorisation_cap_usd": PHASE514_AUTHORISATION_CAP_USD,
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
        "prior_phase514_audit_exists": bool(existing_revision_4),
        "prior_phase514_attempt_exists": bool(phase_attempts),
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


def _freeze_inputs(context: dict[str, Any], preflight: dict[str, Any]) -> dict[str, Any]:
    inputs = context["inputs"]
    candidate = context["candidate"]
    snapshot = context["snapshot"]
    input_pdf = _render_pdf(
        candidate,
        INPUT_PDF,
        status_note=(
            "SCENARIO B CONTROLLED LIVE — REVISION 4 INPUT — FRESH FULL CRITIC AUDIT — "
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
        attempt=CRITIC_ATTEMPT,
        input_document=candidate,
        blueprint=inputs["blueprint"],
        evidence_block=context["evidence_block"],
        template_rules=template_rules,
        critic_request=request,
        snapshot_digest=snapshot.digest,
        identifiers={
            "run_id": sb.LIVE_RUN_ID,
            "session_id": PHASE514_SESSION_ID,
            "revision": REVISION_NUMBER,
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
            "phase514_authorisation_cap_usd": PHASE514_AUTHORISATION_CAP_USD,
            "phase514_authorisation_remaining_before_usd": PHASE514_AUTHORISATION_CAP_USD,
        },
        extra_files={
            "input-pdf.pdf": INPUT_PDF.read_bytes(),
            "clarification-closures.json": CLARIFICATION_CLOSURES_JSON.read_bytes(),
            "owner-approved-ip-text.json": OWNER_IP_TEXT_JSON.read_bytes(),
            "revision-3-to-4-diff.json": DIFF_JSON.read_bytes(),
        },
        provenance={
            "phase": PHASE,
            "purpose": "freeze exact inputs and request before the single authorised paid call",
            "critic_prompt_sha256": preflight["critic_prompt"]["estimated_prompt_sha256"],
            "parent": preflight["parent"],
            "clarification_closures_sha256": _sha_file(CLARIFICATION_CLOSURES_JSON),
            "owner_approved_ip_text_sha256": _sha_file(OWNER_IP_TEXT_JSON),
            "revision_3_to_4_diff_sha256": _sha_file(DIFF_JSON),
            "phase514_authorisation_cap_usd": PHASE514_AUTHORISATION_CAP_USD,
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
        "owner_approved_ip_text_file_sha256": freeze["files"][
            "owner-approved-ip-text.json"
        ],
        "revision_3_to_4_diff_file_sha256": freeze["files"][
            "revision-3-to-4-diff.json"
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
    }
    _write_json(FREEZE_SUMMARY_JSON, summary)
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
) -> None:
    """Write immediately after the provider response, before any later processing can fail."""
    payload = {
        "phase": PHASE,
        "captured_at_utc": _now(),
        "audit_id": context["snapshot"].audit_id,
        "snapshot_digest": context["snapshot"].digest,
        "revision": REVISION_NUMBER,
        "call_count": call_count,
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
        _write_json(CALL_CAPTURE_JSON, payload)


def _call_critic(context: dict[str, Any], preflight: dict[str, Any], freeze: dict[str, Any]):
    inputs = context["inputs"]
    phase_remaining = float(preflight["budget"]["phase_remaining_before_usd"])
    settings = _settings(max_retries=1, session_budget_usd=phase_remaining)
    os.environ["SOWSPRINT_CLARIFICATION_DB"] = str(ROOT / sb.LIVE_CLARIFICATION_DB)
    critic_client = build_llm_client(
        PHASE514_SESSION_ID,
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
        )
    )
    recorder.install("critic", critic_client)
    tracker.drop_ledger(PHASE514_SESSION_ID)
    ledger = tracker.get_ledger(PHASE514_SESSION_ID)
    ledger.budget_usd = phase_remaining
    nodes = AgentNodes(
        PHASE514_SESSION_ID,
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
        "session_id": PHASE514_SESSION_ID,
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
        attempt=CRITIC_ATTEMPT,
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
        identifiers=final_audit.get("audit_identifiers") or {},
        cost=cost,
        provenance={
            "phase": PHASE,
            "live_path": (
                "deterministic Revision 4 approved-IP-summary correction + fresh real Critic "
                "audit + mandatory deterministic Scenario B checks"
            ),
            "generator": {
                "type": "deterministic_revision_4_ip_summary_correction",
                "function": (
                    "sowsprint.review.scenario_b_upgrade."
                    "build_scenario_b_revision_4_candidate"
                ),
                "llm_calls": 0,
                "network_calls": 0,
                "full_regeneration": False,
                "parent_revision": PARENT_REVISION_NUMBER,
                "document_sha256": context["candidate_sha256"],
                "approved_ip_liability_statement": context["artifact"].get(
                    "approved_ip_liability_statement"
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
                "owner_approved_ip_text_sha256": freeze["summary"][
                    "owner_approved_ip_text_file_sha256"
                ],
                "revision_3_to_4_diff_sha256": freeze["summary"][
                    "revision_3_to_4_diff_file_sha256"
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
            "phase514_authorisation_cap_usd": PHASE514_AUTHORISATION_CAP_USD,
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
        raise RuntimeError("Scenario B run disappeared while saving revision 4")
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


def _fix_history() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    previous = _read_json(DOCS / "phase5.12b-live-result.json")
    repairs = []
    for repair in previous.get("repairs") or []:
        repairs.append(
            {
                "cycle": repair.get("cycle"),
                "stop": repair.get("stop"),
                "reason": repair.get("reason") or "",
                "changed_clauses": repair.get("changed_clauses") or [],
                "applied": repair.get("applied") or [],
                "rejected": repair.get("rejected") or [],
                "call": repair.get("call"),
            }
        )
    return [
        {
            "revision": 1,
            "kind": "initial live generation + initial real Critic audit",
            "status": "audited",
            "note": "historical; not modified by Phase 5.14D",
        },
        {
            "revision": 2,
            "kind": "targeted structured repair candidate + fresh real Critic audit",
            "status": "rejected",
            "reason": "a protected term was not preserved",
            "note": "historical; remains the parent of Revision 3",
        },
        {
            "revision": 3,
            "kind": "deterministic B7-B9 assembly from Revision 2 + one fresh full Critic audit",
            "status": "rejected",
            "reason": (
                "one new high blocking finding: the structured intellectual_property summary "
                "contradicted Clause 9 / Clause 14.5 / Schedule 2 on the USD 960,000 cap"
            ),
            "changed_clauses": sorted(upgrade.REVISION_3_CHANGED_CLAUSES),
            "changed_fields": sorted(upgrade.REVISION_3_CHANGED_FIELDS),
            "legal_calls": 0,
            "targeted_repair_calls": 0,
            "full_regeneration": False,
            "note": (
                "B7-B9 synthetic owner decisions applied deterministically; fresh "
                "gpt-6.1-terra audit rejected it on the remaining IP-summary contradiction."
            ),
        },
        {
            "revision": 4,
            "kind": (
                "deterministic approved-IP-summary correction from Revision 3 + one fresh "
                "full Critic audit"
            ),
            "status": "accepted",
            "changed_clauses": sorted(upgrade.REVISION_4_CHANGED_CLAUSES),
            "changed_fields": sorted(upgrade.REVISION_4_CHANGED_FIELDS),
            "legal_calls": 0,
            "targeted_repair_calls": 0,
            "full_regeneration": False,
            "note": (
                "Approved exact IP liability text rendered from commercial record 5.14B-1; "
                "all derived liability text synchronised; fresh gpt-6.1-terra audit passed."
            ),
        },
    ], repairs


def _workspace_review_payload(
    *,
    final_audit: dict[str, Any],
    context: dict[str, Any],
    final_pdf: dict[str, Any],
) -> dict[str, Any]:
    snapshot = context["snapshot"]
    approvals = ApprovalLedger(REVIEW_DB).approvals(sb.LIVE_RUN_ID)
    outstanding = workspace_review_state(
        decisions_path=REVIEW_DB,
        approvals_path=REVIEW_DB,
        review_id=sb.LIVE_RUN_ID,
        revision=snapshot.digest,
        critique=final_audit,
    )
    provisioning = ProvisioningLedger(PROVISIONING_DB)
    return {
        "run_id": sb.LIVE_RUN_ID,
        "review_id": sb.LIVE_RUN_ID,
        "scenario_id": sb.SCENARIO_ID,
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — SCENARIO B REVISION 4 — PENDING REAL HUMAN "
            "REVIEW & APPROVAL — NOT APPROVED"
        ),
        "final_revision": REVISION_NUMBER,
        "revision_numbering": {
            "user_facing_revision": REVISION_NUMBER,
            "document_revision_index": DOCUMENT_REVISION_FIELD,
            "db_revision_number": REVISION_NUMBER,
            "pdf_status_note": f"Revision {REVISION_NUMBER}",
            "ui_revision": f"Revision {REVISION_NUMBER}",
            "note": (
                "The canonical user-facing revision is the 1-based revision-row number. "
                "The SOWDocument.revision field is the 0-based internal document index "
                f"({DOCUMENT_REVISION_FIELD}); the PDF and Workspace multiply it by one."
            ),
        },
        "snapshot_digest": snapshot.digest,
        "audit_id": snapshot.audit_id,
        "document_sha256": context["candidate_sha256"],
        "parent": {
            "revision": PARENT_REVISION_NUMBER,
            "snapshot_digest": context["parent_store"].snapshot_hash,
            "audit_id": context["parent_store"].audit_id,
        },
        "audit_status": final_audit.get("audit_status"),
        "five_statuses": {
            "audit_execution_status": final_audit.get("audit_execution_status"),
            "document_quality_status": final_audit.get("document_quality_status"),
            "candidate_acceptance_status": final_audit.get(
                "candidate_acceptance_status"
            ),
            "human_approval_status": final_audit.get("human_approval_status"),
            "publication_eligibility": final_audit.get("publication_eligibility"),
        },
        "quality_score": final_audit.get("quality_score"),
        "raw_quality_score": final_audit.get("raw_quality_score"),
        "grounding_ratio": final_audit.get("grounding_ratio"),
        "hallucination_score": final_audit.get("hallucination_score"),
        "findings_count": len(final_audit.get("findings") or []),
        "blocking_findings_count": _findings_blocking(
            final_audit.get("findings") or []
        ),
        "approval_status": "PENDING_REAL_HUMAN_APPROVAL",
        "approval_recorded": bool(approvals),
        "recorded_approvals": [list(item) for item in approvals],
        "workspace_review_state": outstanding,
        "review_db": _relative(REVIEW_DB),
        "runs_db": sb.LIVE_STORE_PATH,
        "provisioning_confirmed": provisioning.confirmed(
            sb.LIVE_RUN_ID, snapshot.digest
        ),
        "allowed_decisions": ["approve", "reject"],
        "approval_instruction": (
            "A real Workspace user must review the final audit and record an approval or "
            "rejection bound to this exact snapshot digest. No human approval, rejection or "
            "provisioning confirmation has been recorded or fabricated. The Workspace Run "
            "approvals page can read this private Scenario B store through "
            "SOWSPRINT_RUN_STORE_DB and SOWSPRINT_REVIEW_WORKFLOW_DB. A final rejection is "
            "also available through the legacy approval gate and a RunStore decision; no "
            "rejection control was added to the Workspace page in this phase."
        ),
        "workspace_page": {
            "page": "demo/pages/6_Run_Approval.py",
            "url_path": "/Run_Approval",
            "env": {
                "SOWSPRINT_RUN_STORE_DB": sb.LIVE_STORE_PATH,
                "SOWSPRINT_REVIEW_WORKFLOW_DB": _relative(REVIEW_DB),
            },
        },
        "final_pdf": final_pdf,
        "external_writes": 0,
        "jira_notion_calls": 0,
    }


def _review_html(review: dict[str, Any], final_audit: dict[str, Any]) -> str:
    from html import escape

    statuses = review["five_statuses"]
    findings = final_audit.get("findings") or []
    if findings:
        findings_html = (
            "<ul>"
            + "".join(
                f"<li>{escape(str(item.get('severity')))} — "
                f"{escape(str(item.get('location')))} — "
                f"{escape(str(item.get('description')))}</li>"
                for item in findings
            )
            + "</ul>"
        )
    else:
        findings_html = "<p class='ok'>No active findings. The fresh audit reports none.</p>"
    calibration = (final_audit.get("audit_trace") or {}).get("calibration") or {}
    checks = (final_audit.get("audit_trace") or {}).get("deterministic_checks") or []
    checks_html = "".join(
        "<tr>"
        f"<td>{escape(str(item.get('name')))}</td>"
        f"<td>{escape(str(item.get('status')))}</td>"
        f"<td>{escape(str(len(item.get('findings') or [])))}</td>"
        "</tr>"
        for item in checks
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Scenario B — Review &amp; Approval — TEST ONLY</title>
<style>
  :root {{ --bg:#0f172a; --panel:#182235; --line:#334155; --text:#e2e8f0;
           --muted:#94a3b8; --ok:#10b981; --warn:#f59e0b; --accent:#60a5fa; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--text);
          font:14px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; }}
  header {{ background:#111a2c; border-bottom:1px solid var(--line);
            padding:18px 28px; display:flex; justify-content:space-between; gap:16px; }}
  header h1 {{ margin:0; font-size:19px; }}
  header .tag {{ color:var(--warn); font-weight:600; font-size:12px; letter-spacing:.06em;
                 text-transform:uppercase; }}
  main {{ max-width:1180px; margin:0 auto; padding:24px 28px 40px; }}
  .banner {{ background:#3b2f17; border:1px solid #a16207; padding:12px 16px;
             border-radius:8px; color:#fde68a; margin-bottom:20px; }}
  h2 {{ font-size:15px; margin:24px 0 10px; }}
  .grid {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; }}
  .card {{ background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:14px; }}
  .label {{ color:var(--muted); font-size:11px; text-transform:uppercase; letter-spacing:.07em; }}
  .value {{ font-size:16px; font-weight:650; margin-top:4px; }}
  .ok {{ color:var(--ok); }} .warn {{ color:var(--warn); }}
  code {{ font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:12px;
          word-break:break-all; color:#cbd5e1; }}
  table {{ width:100%; border-collapse:collapse; background:var(--panel);
           border:1px solid var(--line); }}
  th, td {{ text-align:left; padding:8px 10px; border-bottom:1px solid var(--line); }}
  th {{ color:var(--muted); font-size:11px; text-transform:uppercase; letter-spacing:.06em; }}
  .decision {{ display:flex; gap:12px; align-items:center; margin-top:14px; flex-wrap:wrap; }}
  .btn {{ border:0; border-radius:6px; padding:10px 16px; font-weight:650; cursor:not-allowed;
          opacity:.55; }}
  .approve {{ background:var(--ok); color:#052e1a; }} .reject {{ background:#b91c1c; color:#fff; }}
  footer {{ color:var(--muted); font-size:12px; margin-top:28px; }}
</style>
</head>
<body>
<header>
  <div><h1>SOWSprint.ai — Workspace</h1><div class="label">Scenario B · Review &amp; Approval</div></div>
  <div class="tag">Synthetic test fixture · not approved</div>
</header>
<main>
  <div class="banner"><b>PENDING REAL HUMAN APPROVAL.</b> The automated Candidate Acceptance
    gate accepted this revision. Human approval has not been requested, granted or fabricated,
    and publication remains not eligible.</div>
  <div class="grid">
    <div class="card"><div class="label">Revision</div><div class="value">Revision 4 (accepted candidate)</div>
      <div class="label" style="margin-top:8px">Document SHA-256</div><code>{escape(review["document_sha256"])}</code></div>
    <div class="card"><div class="label">Snapshot digest (approval binding)</div>
      <div class="value"><code>{escape(review["snapshot_digest"])}</code></div>
      <div class="label" style="margin-top:8px">Audit id</div><code>{escape(review["audit_id"])}</code></div>
    <div class="card"><div class="label">Audit quality</div>
      <div class="value ok">{escape(str(final_audit.get("quality_score")))} · grounding {escape(str(final_audit.get("grounding_ratio")))}</div>
      <div class="label" style="margin-top:8px">Hallucination</div><div class="value">{escape(str(final_audit.get("hallucination_score")))}</div></div>
  </div>
  <h2>Five statuses</h2>
  <table><tr><th>Audit execution</th><th>Document quality</th><th>Candidate acceptance</th>
    <th>Human approval</th><th>Publication eligibility</th></tr>
    <tr><td class="ok">{escape(str(statuses["audit_execution_status"]))}</td>
      <td class="ok">{escape(str(statuses["document_quality_status"]))}</td>
      <td class="ok">{escape(str(statuses["candidate_acceptance_status"]))}</td>
      <td class="warn">{escape(str(statuses["human_approval_status"]))}</td>
      <td>{escape(str(statuses["publication_eligibility"]))}</td></tr></table>
  <h2>Findings</h2>
  {findings_html}
  <h2>Calibration and deterministic checks</h2>
  <div class="grid">
    <div class="card"><div class="label">Judge raw score</div><div class="value">{escape(str(calibration.get("judge_quality_score")))}</div></div>
    <div class="card"><div class="label">Calibrated findings</div><div class="value">{escape(str(calibration.get("final_findings")))}</div></div>
    <div class="card"><div class="label">Calibrated blocking</div><div class="value">{escape(str(calibration.get("final_blocking")))}</div></div>
  </div>
  <table style="margin-top:12px"><tr><th>Deterministic check</th><th>Status</th><th>Findings</th></tr>{checks_html}</table>
  <h2>Reviewer decision</h2>
  <div class="decision">
    <button class="btn approve" disabled>Approve this revision</button>
    <button class="btn reject" disabled>Reject this revision</button>
    <span class="label">This offline evidence page is supplementary. The real running
      Workspace (Run approvals) accepts manual APPROVE and REJECT only after the approval
      gate passes and binds the decision to run_id and the snapshot digest above.</span>
  </div>
  <footer>TEST ONLY · no external write · no Jira/Notion call · no provisioning<br>
    Files: sow.json · sow.pdf · audit-report.json · revision-fix-history.json · review-approval.json
  </footer>
</main>
</body>
</html>
"""


def _prepare_workspace(
    *,
    context: dict[str, Any],
    final_audit: dict[str, Any],
    audit_trail: dict[str, Any],
) -> dict[str, Any]:
    inputs = context["inputs"]
    WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    final_pdf = _render_pdf(
        context["candidate"],
        FINAL_PDF,
        status_note=(
            "SCENARIO B CONTROLLED LIVE — FINAL REVISION 4 — TEST ONLY — "
            "PENDING REAL HUMAN APPROVAL — NOT PUBLISHED"
        ),
    )
    if not final_pdf["consistency"].get("ok"):
        raise RuntimeError("final PDF consistency failed")
    store = RunStore.from_url(f"sqlite:///{RUNS_DB}")
    history = _revision_history(store)
    fixes, repairs = _fix_history()
    history["fix_history"] = fixes
    history["historical_repairs"] = repairs
    history["acceptance_rule"] = (
        "unchanged Candidate Acceptance: fresh complete audit, at least one specific defect "
        "removed, no new blocking finding, protected terms intact and no material regression"
    )
    _write_json(WORKSPACE_DIR / "sow.json", context["candidate"])
    (WORKSPACE_DIR / "sow.pdf").write_bytes(FINAL_PDF.read_bytes())
    _write_json(WORKSPACE_DIR / "audit-report.json", final_audit)
    _write_json(WORKSPACE_DIR / "revision-fix-history.json", history)
    _write_json(AUDIT_REPORT_JSON, final_audit)

    ReviewerDecisions(REVIEW_DB)
    CorrectionResolutions(REVIEW_DB)
    ApprovalLedger(REVIEW_DB)
    review = _workspace_review_payload(
        final_audit=final_audit, context=context, final_pdf=final_pdf
    )
    _write_json(WORKSPACE_DIR / "review-approval.json", review)
    REVIEW_HTML.write_text(_review_html(review, final_audit), encoding="utf-8")

    plan = inputs["test_plan"]
    preview = sb.dry_run_preview(plan)
    counts = plan.get("counts") or {}
    dry_run = {
        "phase": PHASE,
        "run_id": sb.LIVE_RUN_ID,
        "final_revision": REVISION_NUMBER,
        "snapshot_digest": context["snapshot"].digest,
        "document_sha256": context["candidate_sha256"],
        "environment": plan.get("environment"),
        "dry_run": plan.get("dry_run"),
        "live_execution_allowed": plan.get("live_execution_allowed"),
        "external_calls_executed": 0,
        "planned_counts": counts,
        "actual_planned_calls": len(plan.get("plan", {}).get("calls") or []),
        "preview_count": len(preview),
        "preview": preview,
        "owner_authorisation_required": plan.get("owner_authorisation_required"),
        "plan_source": _file_binding(
            ROOT / "docs" / "fin-509" / "scenario-b" / "jira-notion-test-plan.json"
        ),
        "note": (
            "Actual planned object counts from the fixed TEST ONLY Jira/Notion dry-run plan: "
            "1 Jira project, 4 epics, 13 stories and 1 Notion page = 19 calls. The counts are "
            "unchanged for Revision 4; the plan is bound here to the final snapshot digest. "
            "No external API call, credential use or object creation occurred."
        ),
    }
    _write_json(WORKSPACE_DIR / "jira-notion-dry-run.json", dry_run)
    readme = "\n".join(
        [
            "# Scenario B Revision 4 — Workspace package (TEST ONLY)",
            "",
            "SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.",
            "",
            "- Accepted candidate revision: **4** (document index 3; DB revision row 4)",
            f"- Snapshot digest (approval binding): `{context['snapshot'].digest}`",
            f"- Audit id: `{context['snapshot'].audit_id}`",
            "- Audit: execution **PASS**, document quality **PASS**, Candidate Acceptance "
            "**ACCEPTED**",
            "- Human approval: **NOT_REQUESTED** (pending a real human decision)",
            "- Publication: **NOT_ELIGIBLE**",
            "",
            "## Files",
            "",
            "- `sow.json` — the exact accepted Revision 4 document",
            "- `sow.pdf` — final PDF with Schedule 1 and Schedule 2 attached",
            "- `audit-report.json` — the fresh full Critic audit with calibration, deterministic "
            "checks, raw and final verdict layers",
            "- `revision-fix-history.json` — Revision 1–4 lineage and fix history",
            "- `review-approval.json` — pending Review & Approval state bound to the digest",
            "- `review-approval.html` — supplementary read-only Review & Approval evidence page",
            "- `jira-notion-dry-run.json` — 19-call TEST ONLY plan, zero external calls",
            "",
            "Revision numbering: the 1-based revision row is the user-facing Revision 4; the "
            "SOWDocument.revision field is the 0-based internal document index 3. The PDF and "
            "the running Workspace both display Revision 4.",
            "",
            "## Human decision",
            "",
            "No approval, rejection, publication or provisioning was recorded. A real Workspace "
            "user must record the decision against the snapshot digest above. The Workspace Run "
            "approvals page can read this private Scenario B store through "
            "`SOWSPRINT_RUN_STORE_DB` and `SOWSPRINT_REVIEW_WORKFLOW_DB`.",
            "",
            "## Audit trail",
            "",
            f"- Input-freeze entry: `{audit_trail['freeze_entry_id']}`",
            f"- Audit entry: `{audit_trail['audit_entry_id']}`",
            f"- All historical entries verify: **{audit_trail['verification']['ok']}**",
            "",
        ]
    )
    (WORKSPACE_DIR / "README.md").write_text(readme, encoding="utf-8")
    return {
        "directory": _relative(WORKSPACE_DIR),
        "sow_json": _relative(WORKSPACE_DIR / "sow.json"),
        "sow_pdf": _relative(WORKSPACE_DIR / "sow.pdf"),
        "audit_report": _relative(WORKSPACE_DIR / "audit-report.json"),
        "revision_fix_history": _relative(WORKSPACE_DIR / "revision-fix-history.json"),
        "review_approval": _relative(WORKSPACE_DIR / "review-approval.json"),
        "review_approval_html": _relative(REVIEW_HTML),
        "jira_notion_dry_run": _relative(WORKSPACE_DIR / "jira-notion-dry-run.json"),
        "readme": _relative(WORKSPACE_DIR / "README.md"),
        "final_pdf": final_pdf,
        "review": review,
        "jira_notion": {
            "counts": counts,
            "actual_planned_calls": dry_run["actual_planned_calls"],
            "preview_count": dry_run["preview_count"],
            "external_calls_executed": 0,
        },
        "screenshots": {
            "directory": _relative(SCREENSHOT_DIR),
            "captured": False,
            "note": "Captured by scripts/phase514_screenshots.py after this runner succeeds.",
        },
    }


# --------------------------------------------------------------------------------------
# Budget accounting
# --------------------------------------------------------------------------------------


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
        "attempt_label": f"phase514-live-{live_result['started_at_utc']}",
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
        "phase514_authorisation_cap_usd": PHASE514_AUTHORISATION_CAP_USD,
        "phase514_remaining_after_usd": round(
            PHASE514_AUTHORISATION_CAP_USD - cost, 6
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
        "phase514_authorisation_cap_usd": PHASE514_AUTHORISATION_CAP_USD,
        "phase514_spent_before_usd": 0.0,
        "phase514_spent_this_call_usd": cost,
        "phase514_remaining_after_usd": round(
            PHASE514_AUTHORISATION_CAP_USD - cost, 6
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
            "Phase 5.14D used the authorised USD 3.00 allocation from the existing remaining "
            "budget; the ledger cap of USD 5.00 was not changed and no new cap was created. "
            "Historical attempt rows 1-3 are preserved byte-equivalently."
        ),
    }
    _write_json(BUDGET_SUMMARY_JSON, summary)
    return summary


# --------------------------------------------------------------------------------------
# Orchestration
# --------------------------------------------------------------------------------------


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
        "external_writes": 0,
        "workspace": {},
    }


def run_live() -> int:
    preflight = run_preflight()
    if not preflight.get("ready_for_live"):
        print("PREFLIGHT_NOT_READY — no paid call made")
        return 2
    started = _now()
    context = _load_context()
    result = _base_result(preflight, context, started_at=started)
    freeze = _freeze_inputs(context, preflight)
    # Re-check the baseline after the freeze write: every historical row must be unchanged.
    baseline = _read_json(BASELINE_JSON)
    baseline_after_freeze = _compare_baseline(baseline)
    result["freeze"] = freeze["summary"]
    result["baseline_after_freeze"] = {
        "ok": baseline_after_freeze["ok"],
        "errors": baseline_after_freeze["errors"],
    }
    if not baseline_after_freeze["ok"]:
        result["status"] = "failed"
        result["failure"] = "historical baseline changed while freezing inputs"
        result["finished_at_utc"] = _now()
        _write_json(LIVE_RESULT_JSON, result)
        return 3

    call_payload = _call_critic(context, preflight, freeze)
    calls = call_payload["calls"]
    call = calls[0] if calls else None
    if len(calls) != 1:
        result["status"] = "failed"
        result["failure"] = f"expected exactly one Critic call, observed {len(calls)}"
        result["calls"] = [
            {key: item.get(key) for key in ("model", "provider", "cost_usd", "success", "error")}
            for item in calls
        ]
        result["finished_at_utc"] = _now()
        result["audit_trail_verification"] = _audit_trail_verification()
        result["budget"] = _update_budget(
            preflight=preflight,
            call=call,
            call_report=call_payload["report"],
            live_result=result,
        )
        _write_json(LIVE_RESULT_JSON, result)
        return 4

    critique = (call_payload["update"] or {}).get("critique")
    if not critique:
        result["status"] = "failed"
        result["failure"] = "the real Critic audit returned no usable report"
        result["call_error"] = (call_payload["update"] or {}).get("errors") or []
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
                    "finish_reason",
                    "success",
                    "error",
                )
            }
        ]
        result["finished_at_utc"] = _now()
        result["audit_trail_verification"] = _audit_trail_verification()
        result["budget"] = _update_budget(
            preflight=preflight,
            call=call,
            call_report=call_payload["report"],
            live_result=result,
        )
        _write_json(LIVE_RESULT_JSON, result)
        return 5

    merged_audit = sbl.merge_scenario_b_checks(critique, context["candidate"], context["inputs"])
    acceptance = sbl.candidate_acceptance(
        parent_document=context["parent_document"],
        parent_audit=context["parent_audit"],
        candidate_document=context["candidate"],
        candidate_audit=merged_audit,
        live_inputs=context["inputs"],
        expected_changed_clauses=set(upgrade.REVISION_4_CHANGED_CLAUSES),
        expected_changed_fields=set(upgrade.REVISION_4_CHANGED_FIELDS),
    )
    final_audit = _finalise_audit(merged_audit, acceptance)
    open_clarifications_after_audit = _open_clarification_ids()
    success = bool(
        final_audit.get("audit_execution_status") == "PASS"
        and final_audit.get("document_quality_status") == "PASS"
        and final_audit.get("candidate_acceptance_status") == "ACCEPTED"
        and audit_report_passed(final_audit) is True
        and not (final_audit.get("findings") or [])
        and not open_clarifications_after_audit
        and final_audit.get("human_approval_status") == "NOT_REQUESTED"
        and final_audit.get("publication_eligibility") == "NOT_ELIGIBLE"
    )
    result["open_clarifications_after_audit"] = open_clarifications_after_audit
    result["revision_numbering"] = {
        "user_facing_revision": REVISION_NUMBER,
        "document_revision_index": DOCUMENT_REVISION_FIELD,
        "db_revision_number": REVISION_NUMBER,
        "pdf_status_note": f"Revision {REVISION_NUMBER}",
        "ui_revision": f"Revision {REVISION_NUMBER}",
    }
    result["approved_ip_liability_statement"] = context["artifact"].get(
        "approved_ip_liability_statement"
    )
    result["commercial_sync_report"] = context["artifact"].get("sync_report")
    result["clarification_closure_artifact"] = _file_binding(CLARIFICATION_CLOSURES_JSON)
    reason = str(acceptance.get("reason") or "")
    if not success:
        quality_reason = str(final_audit.get("audit_status_reason") or "")
        reason = reason if acceptance.get("accepted") else reason or quality_reason
        if not reason:
            reason = quality_reason or "Revision 4 did not satisfy the mandatory acceptance gate"
    audit_entry = _write_audit_entry(
        context=context,
        final_audit=final_audit,
        call=call,
        freeze=freeze,
    )
    status = "accepted" if success else "rejected"
    _save_revision(context=context, final_audit=final_audit, status=status, reason=reason)
    _save_run_state(
        status="awaiting_approval" if success else "failed",
        stage="approval" if success else "critic",
        cost_usd=float(context["run"].cost_usd or 0.0) + float(call.get("cost_usd") or 0.0),
        halt_reason="" if success else reason,
    )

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
            )
        }
    ]
    result["call_ledger"] = call_payload["report"]
    result["raw_audit_verdict"] = final_audit.get("raw_audit_verdict")
    result["calibration"] = final_audit.get("calibration_record")
    result["calibration_trace"] = (final_audit.get("audit_trace") or {}).get(
        "calibration"
    )
    result["deterministic_checks"] = (final_audit.get("audit_trace") or {}).get(
        "deterministic_checks"
    )
    result["normalization"] = (final_audit.get("audit_trace") or {}).get("normalization")
    result["technical_verdict"] = final_audit.get("final_audit_verdict")
    result["five_statuses"] = {
        "audit_execution_status": final_audit.get("audit_execution_status"),
        "document_quality_status": final_audit.get("document_quality_status"),
        "candidate_acceptance_status": final_audit.get("candidate_acceptance_status"),
        "human_approval_status": final_audit.get("human_approval_status"),
        "publication_eligibility": final_audit.get("publication_eligibility"),
    }
    result["audit_status"] = final_audit.get("audit_status")
    result["quality_score"] = final_audit.get("quality_score")
    result["raw_quality_score"] = final_audit.get("raw_quality_score")
    result["grounding_ratio"] = final_audit.get("grounding_ratio")
    result["hallucination_score"] = final_audit.get("hallucination_score")
    result["findings"] = final_audit.get("findings") or []
    result["blocking_findings_count"] = _findings_blocking(result["findings"])
    result["acceptance"] = acceptance
    result["revision"] = {
        "number": REVISION_NUMBER,
        "status": status,
        "reason": reason,
        "snapshot_digest": context["snapshot"].digest,
        "audit_id": context["snapshot"].audit_id,
        "document_sha256": context["candidate_sha256"],
        "parent_number": PARENT_REVISION_NUMBER,
        "parent_digest": context["parent_store"].snapshot_hash,
        "parent_audit_id": context["parent_store"].audit_id,
    }
    result["audit_trail_records"] = [
        {
            "audit_entry_id": freeze["summary"]["audit_entry_id"],
            "record_type": "input_freeze",
            "directory": freeze["summary"]["directory"],
            "files": freeze["summary"]["files"],
        },
        {
            "audit_entry_id": audit_entry["audit_entry_id"],
            "record_type": "audit",
            "directory": audit_entry["directory"],
            "files": audit_entry["files"],
        },
    ]
    result["audit_trail_entry_id"] = audit_entry["audit_entry_id"]
    result["audit_trail_audit_entry"] = {
        "audit_entry_id": audit_entry["audit_entry_id"],
        "path": audit_entry["path"],
        "directory": audit_entry["directory"],
        "audit_id": audit_entry["audit_id"],
        "snapshot_digest": audit_entry["snapshot_digest"],
        "input_document_sha256": audit_entry["input_document_sha256"],
        "critic_request_sha256": audit_entry["critic_request_sha256"],
        "files": audit_entry["files"],
        "critic_request_matches_freeze": (
            audit_entry.get("provenance") or {}
        ).get("critic_request_matches_freeze"),
        "freeze_entry_id": freeze["summary"]["audit_entry_id"],
    }
    if success:
        try:
            result["workspace"] = _prepare_workspace(
                context=context,
                final_audit=final_audit,
                audit_trail={
                    "freeze_entry_id": freeze["summary"]["audit_entry_id"],
                    "audit_entry_id": audit_entry["audit_entry_id"],
                    "verification": _audit_trail_verification(),
                },
            )
            result["final_pdf"] = result["workspace"]["final_pdf"]
        except Exception as exc:  # keep the accepted audit and budget accounting
            result["workspace_error"] = f"{type(exc).__name__}: {exc}"
            result["status"] = "passed_workspace_error"
    else:
        with contextlib.suppress(Exception):
            from sowsprint.export.sow_pdf import render_sow_pdf

            render_sow_pdf(
                SOWDocument.model_validate(context["candidate"]),
                DOCS / "phase5.14-rejected-candidate.pdf",
                status_note="SCENARIO B CONTROLLED LIVE — REVISION 4 REJECTED — NOT APPROVED",
            )
        result["failure"] = reason
    result["status"] = (
        "passed_workspace_error"
        if result.get("workspace_error")
        else ("passed" if success else "rejected")
    )
    result["final_success"] = success
    result["finished_at_utc"] = _now()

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
    result["budget"] = _update_budget(
        preflight=preflight,
        call=call,
        call_report=call_payload["report"],
        live_result=result,
    )
    _write_json(LIVE_RESULT_JSON, result)

    # Verify the budget ledger's historical attempt rows after the append.
    baseline_budget = _read_json(BASELINE_JSON).get("budget_ledger_attempts") or []
    ledger_attempts = _budget_ledger().get("attempts") or []
    if ledger_attempts[: len(baseline_budget)] != baseline_budget:
        result["baseline_final"]["ok"] = False
        result["baseline_final"]["errors"].append(
            "historical budget attempt rows changed after appending Phase 5.14D"
        )
        _write_json(LIVE_RESULT_JSON, result)
    return 0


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
