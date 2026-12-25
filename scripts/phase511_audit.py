#!/usr/bin/env python3
"""Run one controlled fresh Critic audit of the prepared Revision 6 candidate.

Exactly one controlled Critic model call.  No Legal call, no document regeneration,
no automatic repair cycle, no approval, publication or provisioning.  The script
archives the raw response, calibration, deterministic checks, five statuses,
quality/grounding/hallucination, finding counts, input hashes and actual cost.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sqlite3
import sys
import time
from datetime import UTC, datetime
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from pypdf import PdfReader  # noqa: E402

from sowsprint.agents import ScopingSession  # noqa: E402
from sowsprint.agents.nodes import _required_clause_headings, _snapshot  # noqa: E402
from sowsprint.agents.prompts import build_critic_messages  # noqa: E402
from sowsprint.config import EmbeddingProvider, Settings, VectorBackend  # noqa: E402
from sowsprint.llm.base import schema_hint, system  # noqa: E402
from sowsprint.llm.openai_client import OpenAIClient  # noqa: E402
from sowsprint.models import CritiqueReport, SOWDocument  # noqa: E402
from sowsprint.observability.logging import configure_logging  # noqa: E402
from sowsprint.review.acceptance import evaluate_candidate  # noqa: E402
from sowsprint.review.audit_status import (  # noqa: E402
    AuditExecutionStatus,
    CandidateAcceptanceStatus,
    DocumentQualityStatus,
    HumanApprovalStatus,
    PublicationEligibility,
    audit_execution_status_of,
    audit_report_is_complete,
    document_quality_status_of,
    error_audit_payload,
)
from sowsprint.review.evidence59 import build_evidence_block  # noqa: E402
from sowsprint.review.evidence510 import verify_phase510_sources  # noqa: E402
from sowsprint.review.pdf_consistency import verify_pdf_consistency  # noqa: E402
from sowsprint.review.phase58 import compliance_notes_consistent  # noqa: E402
from sowsprint.review.phase511 import (  # noqa: E402
    PHASE511_RULES_VERSION,
    commercial_integrity_report_phase511,
    recurrence_control_report_phase511,
    validate_phase511_document,
)
from sowsprint.storage.store import RunStore  # noqa: E402
from sowsprint.telemetry import tracker  # noqa: E402
from sowsprint.telemetry.pricing import SHADOW_PRICE, lookup  # noqa: E402
from sowsprint.telemetry.tracker import estimate_tokens  # noqa: E402

RUN_ID = "run-0627ffc6a2ac"
DOCS = ROOT / "docs" / "fin-509"
DEFAULT_INPUT = DOCS / "phase5.11-revision-6-audited-input.json"
DEFAULT_OUT = DOCS / "phase5.11-audit-result.json"
BUDGET_FILE = DOCS / "phase5.11-budget.json"
BLUEPRINT_BASELINE = ROOT / "data" / "artifacts" / RUN_ID / "backlog.json"
CRITIC_MODEL = "gpt-6.1-terra"
CRITIC_PROVIDER = "openai"
CRITIC_MAX_TOKENS = 12_000
PHASE511_CAP_USD = 3.0
PRIOR_SPENT_USD = 13.621777
APPROVED_BUDGET_USD = 24.0
ANCHOR_PROMPT_TOKENS = 42_320
ANCHOR_COMPLETION_TOKENS = 2_440
PROTECTED_GLOBS = (
    "phase5.5-customer-answers.json",
    "phase5.6-customer-answers.json",
    "phase5.7-customer-answers.json",
    "phase5.8-customer-answers.json",
    "phase5.9-*",
    "phase5.10-*",
)


class _DummyPipeline:
    auto_ingest = False
    is_indexed = False


def _sha(value: object) -> str:
    if isinstance(value, str):
        material = value
    else:
        material = json.dumps(
            value, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False
        )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _file_sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_rows(path: pathlib.Path, query: str, params: tuple[Any, ...]) -> list[dict[str, Any]]:
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        return [dict(row) for row in connection.execute(query, params).fetchall()]
    finally:
        connection.close()


def _protected_files() -> dict[str, str]:
    hashes: dict[str, str] = {}
    for pattern in PROTECTED_GLOBS:
        for path in sorted(DOCS.glob(pattern)):
            if path.is_file():
                hashes[path.name] = _file_sha(path)
    return hashes


def historical_snapshot() -> dict[str, Any]:
    revisions = _read_rows(
        ROOT / "data" / "runs.db",
        "SELECT * FROM revisions WHERE run_id = ? AND number BETWEEN 1 AND 5 ORDER BY number",
        (RUN_ID,),
    )
    answers = _read_rows(
        ROOT / "data" / "clarifications.db",
        "SELECT * FROM clarification_requests WHERE run_id = ? ORDER BY request_id",
        (RUN_ID,),
    )
    return {
        "revision_hashes": {str(row["number"]): _sha(row) for row in revisions},
        "answer_hashes": {row["request_id"]: _sha(row) for row in answers},
        "revision_count": len(revisions),
        "answer_count": len(answers),
        "combined_sha256": _sha({"revisions": revisions, "answers": answers}),
    }


def _load_budget() -> dict[str, Any]:
    if BUDGET_FILE.is_file():
        payload = json.loads(BUDGET_FILE.read_text(encoding="utf-8"))
        payload.setdefault("attempts", [])
        return payload
    return {
        "phase": "5.11",
        "rules_version": PHASE511_RULES_VERSION,
        "cap_usd": PHASE511_CAP_USD,
        "spent_usd": 0.0,
        "remaining_usd": PHASE511_CAP_USD,
        "prior_total_spent_usd": PRIOR_SPENT_USD,
        "prior_remaining_usd": round(APPROVED_BUDGET_USD - PRIOR_SPENT_USD, 6),
        "approved_budget_usd": APPROVED_BUDGET_USD,
        "attempts": [],
    }


def _write_budget(payload: dict[str, Any]) -> None:
    payload["spent_usd"] = round(float(payload.get("spent_usd") or 0.0), 6)
    payload["remaining_usd"] = round(PHASE511_CAP_USD - payload["spent_usd"], 6)
    payload["total_approved_spent_usd"] = round(PRIOR_SPENT_USD + payload["spent_usd"], 6)
    payload["total_approved_remaining_usd"] = round(
        APPROVED_BUDGET_USD - payload["total_approved_spent_usd"], 6
    )
    BUDGET_FILE.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def _prepared_prompt_text(
    document: dict[str, Any], evidence: str, blueprint: dict[str, Any]
) -> str:
    messages = build_critic_messages(
        document,
        evidence,
        "EU",
        blueprint=blueprint,
        attempt=0,
        required_clauses=_required_clause_headings("EU"),
    )
    hint = schema_hint(CritiqueReport)
    prepared = list(messages)
    for index, message in enumerate(prepared):
        if message.role == "system":
            prepared[index] = system(message.content + hint)
            break
    return "\n".join(message.content for message in prepared)


def _pre_call_estimate(
    *,
    prompt_text: str,
    remaining_usd: float,
    remaining_total_usd: float,
    reference_prompt_characters: int,
) -> dict[str, Any]:
    raw_tokens = estimate_tokens(prompt_text) + 256
    calibrated_tokens = round(
        ANCHOR_PROMPT_TOKENS
        * len(prompt_text)
        / max(1, reference_prompt_characters)
    )
    price = lookup(CRITIC_MODEL)
    expected = price.cost(calibrated_tokens, ANCHOR_COMPLETION_TOKENS)
    max_actual = price.cost(calibrated_tokens, CRITIC_MAX_TOKENS)
    max_guard = max(
        price.cost(raw_tokens, CRITIC_MAX_TOKENS),
        SHADOW_PRICE.cost(raw_tokens, CRITIC_MAX_TOKENS),
    )
    return {
        "final_input_characters": len(prompt_text),
        "final_input_sha256": _sha(prompt_text),
        "raw_estimator_prompt_tokens": raw_tokens,
        "calibrated_prompt_tokens": calibrated_tokens,
        "anchor_prompt_tokens": ANCHOR_PROMPT_TOKENS,
        "model": CRITIC_MODEL,
        "provider": price.provider,
        "price_book_usd_per_mtok": {
            "input": price.input_per_mtok,
            "output": price.output_per_mtok,
            "cached_input": price.cached_input_per_mtok,
        },
        "max_tokens": CRITIC_MAX_TOKENS,
        "expected_completion_tokens": ANCHOR_COMPLETION_TOKENS,
        "expected_cost_usd": round(expected, 6),
        "max_cost_actual_price_usd": round(max_actual, 6),
        "max_cost_pre_call_guard_usd": round(max_guard, 6),
        "phase_5_11_remaining_before_usd": round(remaining_usd, 6),
        "overall_remaining_before_usd": round(remaining_total_usd, 6),
        "fits_remaining": bool(
            max_guard <= remaining_usd + 1e-9 and max_guard <= remaining_total_usd + 1e-9
        ),
        "method": (
            "Final input characters include the JSON-schema hint appended by the client. The raw estimator "
            "is chars/4 + 256; the calibrated estimate scales the saved actual Phase 5.10 prompt tokens by "
            "prompt characters. The pre-call guard prices the greater of the model price and the shadow "
            "price at max_tokens."
        ),
    }


def _mandatory_check(name: str, callback) -> dict[str, Any]:
    record: dict[str, Any] = {"name": name, "status": "completed", "ok": False, "detail": ""}
    try:
        value = callback()
        if isinstance(value, dict):
            record["ok"] = bool(value.get("ok"))
            record["detail"] = value.get("detail") or value.get("reason") or ""
            record["result"] = value
        else:
            record["ok"] = bool(value)
    except Exception as exc:
        record["status"] = "error"
        record["detail"] = f"{type(exc).__name__}: {exc}"
    return record


def _load_artifact(path: pathlib.Path) -> dict[str, Any]:
    artifact = json.loads(path.read_text(encoding="utf-8"))
    if artifact.get("phase") != "5.11":
        raise ValueError("input artifact is not a Phase 5.11 artifact")
    if artifact.get("candidate_revision") != 6:
        raise ValueError("input artifact is not the Revision 6 candidate")
    if not artifact.get("candidate_only") or artifact.get("audited"):
        raise ValueError("input artifact is not an unaudited candidate")
    if not artifact.get("all_deterministic_checks_passed"):
        raise ValueError("input artifact did not pass its deterministic preparation checks")
    return artifact


def run_audit(
    *,
    input_path: pathlib.Path,
    out_path: pathlib.Path,
    attempt_number: int,
    dry_run: bool,
) -> dict[str, Any]:
    artifact = _load_artifact(input_path)
    document = artifact["document"]
    blueprint = artifact["blueprint"]
    if _sha(document) != artifact.get("document_sha256"):
        raise ValueError("candidate document hash does not match the input artifact")
    if _sha(blueprint) != artifact.get("input_hashes", {}).get("blueprint_sha256"):
        raise ValueError("blueprint hash does not match the input artifact")
    evidence = build_evidence_block(document.get("retrieved_evidence_ids") or [])
    if _sha(evidence) != artifact.get("evidence", {}).get("evidence_block_sha256"):
        raise ValueError("rebuilt evidence block hash does not match the input artifact")
    if _file_sha(input_path) != (
        json.loads((DOCS / "phase5.11-audit-input-files.json").read_text(encoding="utf-8")).get(
            "candidate_json_sha256"
        )
        if (DOCS / "phase5.11-audit-input-files.json").is_file()
        else _file_sha(input_path)
    ):
        raise ValueError("input artifact file changed after preparation")

    before = historical_snapshot()
    historical = artifact.get("validations", {}).get("historical_integrity", {})
    if before["revision_hashes"] != historical.get("revision_hashes"):
        raise ValueError("Revision 1–5 row hashes no longer match the input artifact")
    if before["answer_hashes"] != historical.get("answer_hashes"):
        raise ValueError("stored answer hashes no longer match the input artifact")
    if before["answer_count"] != 9:
        raise ValueError(f"expected 9 stored answers, found {before['answer_count']}")
    if _protected_files() != historical.get("phase5_10_artifacts_sha256"):
        raise ValueError("Phase 5.9 or 5.10 protected artifacts changed")

    store = RunStore.from_url(f"sqlite:///{ROOT / 'data' / 'runs.db'}")
    parent = store.get_revision(RUN_ID, 1)
    rev5 = store.get_revision(RUN_ID, 5)
    baseline_blueprint = json.loads(BLUEPRINT_BASELINE.read_text(encoding="utf-8"))
    if parent is None or rev5 is None:
        raise RuntimeError("saved Revision 1 or 5 not found")

    budget = _load_budget()
    budget.setdefault("attempts", [])
    spent_before = float(budget.get("spent_usd") or 0.0)
    remaining_before = round(PHASE511_CAP_USD - spent_before, 6)
    remaining_total_before = round(APPROVED_BUDGET_USD - PRIOR_SPENT_USD - spent_before, 6)
    prompt_text = _prepared_prompt_text(document, evidence, blueprint)
    pre = _pre_call_estimate(
        prompt_text=prompt_text,
        remaining_usd=remaining_before,
        remaining_total_usd=remaining_total_before,
        reference_prompt_characters=int(
            artifact["audit_pre_estimate"]["prompt"]["reference_prompt_characters"]
        ),
    )

    attempt: dict[str, Any] = {
        "attempt": attempt_number,
        "input_artifact": str(input_path.relative_to(ROOT)),
        "input_artifact_sha256": _file_sha(input_path),
        "input_document_sha256": _sha(document),
        "input_blueprint_sha256": _sha(blueprint),
        "input_evidence_block_sha256": _sha(evidence),
        "attempted_at_utc": datetime.now(UTC).isoformat(),
        "model": CRITIC_MODEL,
        "provider": CRITIC_PROVIDER,
        "pre_call": pre,
        "called": False,
        "phase_5_11_spent_before_usd": spent_before,
        "phase_5_11_remaining_before_usd": remaining_before,
    }
    if dry_run:
        attempt["dry_run"] = True
        attempt["reason"] = "dry-run: no model call made"
        return {
            "phase": "5.11",
            "attempt": attempt_number,
            "dry_run": True,
            "input_artifact": str(input_path.relative_to(ROOT)),
            "pre_call": pre,
            "budget": budget,
            "called": False,
        }
    if not pre["fits_remaining"]:
        attempt["reason"] = (
            "pre-call maximum cost does not fit the remaining Phase 5.11 cap or overall budget; no call made"
        )
        budget["attempts"].append(attempt)
        _write_budget(budget)
        raise RuntimeError(attempt["reason"])

    settings = Settings(
        dry_run_integrations=True,
        reasoning_model="claude-haiku-5-5",
        fast_model="claude-haiku-5-5",
        legal_model=None,
        critic_model=CRITIC_MODEL,
        critic_provider=CRITIC_PROVIDER,
        max_retries=2,
        max_critic_retries=0,
        vector_backend=VectorBackend.MEMORY,
        embedding_provider=EmbeddingProvider.HASH,
        log_json=False,
    )
    configure_logging(settings.log_level, settings.log_json)
    audit_session_id = f"phase511-audit-{attempt_number}"
    session = ScopingSession.restore(
        RUN_ID,
        settings=settings,
        session_id=audit_session_id,
        pipeline=_DummyPipeline(),
    )
    client = OpenAIClient(audit_session_id, settings)
    session.nodes.critic_client = client
    session.nodes.client = client
    state = dict(session.state)
    state.update(
        {
            "draft_sow": document,
            "blueprint": blueprint,
            "evidence": evidence,
            "jurisdiction": "EU",
            "run_id": RUN_ID,
            "manual_revision": True,
            "critique_attempts": 0,
            "publication_mode": "dry_run",
        }
    )
    ledger = tracker.get_ledger(audit_session_id)
    ledger.budget_usd = remaining_before

    import sowsprint.review.clarification_workflow as clarification_workflow

    class _NoClarificationStore:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def requests_from_findings(self, *args: Any, **kwargs: Any) -> list[Any]:
            return []

        def open_requests(self, *args: Any, **kwargs: Any) -> list[Any]:
            return []

        def close(self) -> None:
            pass

    original_persist = session.nodes._persist_audited_revision
    original_clarification = clarification_workflow.ClarificationStore
    started = time.perf_counter()
    update: dict[str, Any] = {}
    error = ""
    try:
        session.nodes._persist_audited_revision = lambda *args, **kwargs: ""  # type: ignore[method-assign]
        clarification_workflow.ClarificationStore = _NoClarificationStore  # type: ignore[assignment]
        update = session.nodes.critic(state)
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
    finally:
        session.nodes._persist_audited_revision = original_persist  # type: ignore[method-assign]
        clarification_workflow.ClarificationStore = original_clarification  # type: ignore[assignment]
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    audit_payload = update.get("critique") if isinstance(update.get("critique"), dict) else None
    ledger_report = ledger.report()
    actual_cost = round(float(ledger_report.cost_usd or 0.0), 6)
    spent_after = round(spent_before + actual_cost, 6)
    remaining_after = round(PHASE511_CAP_USD - spent_after, 6)
    budget["spent_usd"] = spent_after
    budget["remaining_usd"] = remaining_after
    attempt.update(
        {
            "called": True,
            "actual_prompt_tokens": int(ledger_report.prompt_tokens or 0),
            "actual_completion_tokens": int(ledger_report.completion_tokens or 0),
            "actual_cost_usd": actual_cost,
            "phase_5_11_spent_after_usd": spent_after,
            "phase_5_11_remaining_after_usd": remaining_after,
            "ledger_report": ledger_report.model_dump(mode="json"),
            "runtime_ms": round(elapsed_ms, 1),
            "node_error": error
            or update.get("halt_reason")
            or "; ".join(str(item) for item in update.get("errors") or []),
        }
    )

    if audit_payload is None:
        snapshot = _snapshot(state)
        reason = error or str(update.get("halt_reason") or "the Critic returned no audit report")
        audit_payload = error_audit_payload(
            reason,
            run_id=RUN_ID,
            revision=6,
            model=CRITIC_MODEL,
            provider=CRITIC_PROVIDER,
            audit_id=str(getattr(snapshot, "audit_id", "") or ""),
        )

    validation = validate_phase511_document(
        parent_document=parent.document,
        rev5_document=rev5.document,
        candidate_document=document,
        baseline_blueprint=baseline_blueprint,
        blueprint=blueprint,
    )
    recurrence = recurrence_control_report_phase511(document)
    commercial = commercial_integrity_report_phase511(parent.document, document)
    pdf_path = ROOT / artifact["pdf"]["path"]
    reader = PdfReader(str(pdf_path))
    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    pdf_consistency = verify_pdf_consistency(
        document,
        pdf_text,
        require_all_schedules=True,
        expected_schedules=tuple(f"Schedule {number}" for number in range(1, 7)),
    )
    provenance = verify_phase510_sources(evidence)
    note_issues = compliance_notes_consistent(document)
    try:
        SOWDocument.model_validate(document)
        model_ok, model_detail = True, ""
    except Exception as exc:
        model_ok, model_detail = False, f"{type(exc).__name__}: {exc}"
    historical_after = historical_snapshot()
    history_unchanged = (
        before["revision_hashes"] == historical_after["revision_hashes"]
        and before["answer_hashes"] == historical_after["answer_hashes"]
    )

    mandatory_checks = [
        _mandatory_check("phase511_targets", lambda: validation),
        _mandatory_check("recurrence_control", lambda: recurrence),
        _mandatory_check("commercial_integrity", lambda: commercial),
        _mandatory_check(
            "compliance_notes_consistent",
            lambda: {"ok": not note_issues, "detail": "; ".join(note_issues)},
        ),
        _mandatory_check(
            "evidence_provenance",
            lambda: {
                "ok": bool(provenance.get("all_verified")),
                "detail": "official source provenance and content terms verified"
                if provenance.get("all_verified")
                else "official source provenance or content verification failed",
            },
        ),
        _mandatory_check("pdf_consistency", lambda: pdf_consistency),
        _mandatory_check("model_validation", lambda: {"ok": model_ok, "detail": model_detail}),
        _mandatory_check(
            "historical_integrity",
            lambda: {
                "ok": bool(history_unchanged),
                "detail": "Revision 1–5 and the nine answers are unchanged"
                if history_unchanged
                else "historical rows changed during the audit",
            },
        ),
    ]
    all_mandatory_ok = all(
        item["ok"] and item["status"] == "completed" for item in mandatory_checks
    )

    canonical_execution = audit_execution_status_of(audit_payload)
    canonical_quality = document_quality_status_of(audit_payload)
    protected_ok = bool(commercial.get("ok") and validation.get("ok"))
    material_regression = not protected_ok
    decision = evaluate_candidate(
        parent=list((parent.audit_report or {}).get("findings") or []),
        candidate=list(audit_payload.get("findings") or []),
        fresh_audit_complete=audit_report_is_complete(audit_payload),
        audit_passed=canonical_quality is DocumentQualityStatus.PASS,
        protected_terms_intact=protected_ok,
        material_regression=material_regression,
        use_tracking=True,
    )
    execution_ok = canonical_execution is AuditExecutionStatus.PASS
    quality_pass = canonical_quality is DocumentQualityStatus.PASS and all_mandatory_ok
    final_accepted = bool(
        execution_ok
        and quality_pass
        and decision.accepted
        and not material_regression
        and protected_ok
    )
    reasons = []
    if not execution_ok:
        reasons.append(f"fresh audit execution is {canonical_execution.value}")
    if not quality_pass:
        reasons.append(
            f"document quality is {canonical_quality.value}"
            + ("" if all_mandatory_ok else " and/or a mandatory deterministic check failed")
        )
    if not decision.accepted:
        reasons.append(decision.reason)
    if material_regression:
        reasons.append("a material regression was detected")
    final_reason = "; ".join(dict.fromkeys(reasons)) or "fresh full audit passed and Candidate Acceptance accepted"

    findings = list(audit_payload.get("findings") or [])
    blocking = sum(
        1 for item in findings if str(item.get("severity") or "").lower() in {"high", "critical"}
    )
    advisory = len(findings) - blocking
    final_statuses = {
        "audit_execution_status": canonical_execution.value,
        "document_quality_status": (
            DocumentQualityStatus.UNVERIFIED.value
            if not execution_ok
            else (DocumentQualityStatus.PASS.value if quality_pass else DocumentQualityStatus.FAIL.value)
        ),
        "candidate_acceptance_status": (
            CandidateAcceptanceStatus.ACCEPTED.value
            if final_accepted
            else CandidateAcceptanceStatus.REJECTED.value
        ),
        "human_approval_status": HumanApprovalStatus.NOT_REQUESTED.value,
        "publication_eligibility": PublicationEligibility.NOT_ELIGIBLE.value,
    }
    final_audit = dict(audit_payload)
    final_audit.update(
        {
            "audit_execution_status": final_statuses["audit_execution_status"],
            "document_quality_status": final_statuses["document_quality_status"],
            "candidate_acceptance_status": final_statuses["candidate_acceptance_status"],
            "human_approval_status": final_statuses["human_approval_status"],
            "publication_eligibility": final_statuses["publication_eligibility"],
            "passed": bool(quality_pass),
            "candidate_acceptance": {
                "accepted": final_accepted,
                "reason": final_reason,
                "canonical_accepted": decision.accepted,
                "canonical_reason": decision.reason,
                "removed": list(decision.removed),
                "persisting": list(decision.persisting),
                "new_findings": list(decision.new_findings),
                "new_blockers": list(decision.new_blockers),
                "promotion_precondition": "fresh audit passes and Candidate Acceptance accepts",
                "commercial_integrity_ok": bool(commercial.get("ok")),
                "protected_terms_intact": protected_ok,
                "material_regression": material_regression,
            },
            "phase511": {
                "rules_version": PHASE511_RULES_VERSION,
                "attempt": attempt_number,
                "all_mandatory_checks_passed": all_mandatory_ok,
                "mandatory_checks": mandatory_checks,
                "candidate_acceptance_canonical": {
                    "accepted": decision.accepted,
                    "reason": decision.reason,
                    "removed": list(decision.removed),
                    "persisting": list(decision.persisting),
                    "new_findings": list(decision.new_findings),
                    "new_blockers": list(decision.new_blockers),
                },
                "promotion_decision": {"accepted": final_accepted, "reason": final_reason},
            },
            "final_audit_verdict": {
                "passed": bool(quality_pass),
                "quality_score": audit_payload.get("quality_score"),
                "findings_count": len(findings),
                "audit_execution_status": final_statuses["audit_execution_status"],
                "document_quality_status": final_statuses["document_quality_status"],
            },
        }
    )
    final_audit["audit_status"] = "ERROR" if not execution_ok else ("PASS" if quality_pass else "FAIL")
    if not all_mandatory_ok:
        failed = [
            item["name"] for item in mandatory_checks if not (item["ok"] and item["status"] == "completed")
        ]
        final_audit["audit_status_reason"] = (
            str(audit_payload.get("audit_status_reason") or "")
            + "; Phase 5.11 mandatory deterministic check(s) failed: "
            + ", ".join(failed)
        ).strip("; ")
    trace = final_audit.setdefault("audit_trace", {})
    trace.setdefault("deterministic_checks", [])
    for item in mandatory_checks:
        trace["deterministic_checks"].append(
            {
                "name": f"phase511_{item['name']}",
                "status": "error" if item["status"] == "error" else "completed",
                "ok": bool(item["ok"]),
                "findings": [],
                "added": 0,
                "error": "" if item["status"] == "completed" else str(item["detail"]),
                "detail": str(item["detail"]),
            }
        )

    audit_id = str((audit_payload.get("audit_identifiers") or {}).get("audit_id") or "")
    snapshot_hash = str((audit_payload.get("audit_identifiers") or {}).get("snapshot_hash") or "")
    result = {
        "phase": "5.11",
        "rules_version": PHASE511_RULES_VERSION,
        "attempt": attempt_number,
        "run_id": RUN_ID,
        "candidate_revision": 6,
        "model": CRITIC_MODEL,
        "provider": CRITIC_PROVIDER,
        "input_artifact": str(input_path.relative_to(ROOT)),
        "input_artifact_sha256": _file_sha(input_path),
        "input_document_sha256": _sha(document),
        "input_blueprint_sha256": _sha(blueprint),
        "input_evidence_block_sha256": _sha(evidence),
        "prepared_prompt_sha256": pre["final_input_sha256"],
        "prepared_prompt_characters": pre["final_input_characters"],
        "call": attempt,
        "budget": budget,
        "raw_structured_response": (audit_payload.get("audit_trace") or {}).get(
            "raw_structured_response"
        ),
        "normalization": (audit_payload.get("audit_trace") or {}).get("normalization"),
        "calibration": (audit_payload.get("audit_trace") or {}).get("calibration"),
        "deterministic_checks": {
            "critic": (audit_payload.get("audit_trace") or {}).get("deterministic_checks") or [],
            "phase511": mandatory_checks,
        },
        "audit_report": final_audit,
        "raw_audit_verdict": audit_payload.get("raw_audit_verdict"),
        "final_audit_verdict": final_audit.get("final_audit_verdict"),
        "statuses": final_statuses,
        "quality": {
            "quality_score": audit_payload.get("quality_score"),
            "grounding_ratio": audit_payload.get("grounding_ratio"),
            "hallucination_score": audit_payload.get("hallucination_score"),
            "blocking_findings": blocking,
            "advisory_findings": advisory,
            "findings_count": len(findings),
        },
        "candidate_acceptance": final_audit.get("candidate_acceptance"),
        "all_mandatory_checks_passed": all_mandatory_ok,
        "mandatory_checks": mandatory_checks,
        "final_decision": {"accepted": final_accepted, "reason": final_reason},
        "audit_id": audit_id,
        "snapshot_hash": snapshot_hash,
        "prepared_snapshot": artifact.get("prepared_snapshot"),
        "historical_integrity_before": before,
        "historical_integrity_after": historical_after,
        "created_at_utc": datetime.now(UTC).isoformat(),
    }
    budget["attempts"].append(attempt)
    _write_budget(budget)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=pathlib.Path, default=DEFAULT_INPUT)
    parser.add_argument("--out", type=pathlib.Path, default=DEFAULT_OUT)
    parser.add_argument("--attempt", type=int, default=1)
    parser.add_argument("--dry-run", action="store_true", help="compute the pre-call estimate without a call")
    args = parser.parse_args(argv)
    args.input = args.input if args.input.is_absolute() else (ROOT / args.input).resolve()
    args.out = args.out if args.out.is_absolute() else (ROOT / args.out).resolve()
    if args.out.exists() and not args.dry_run:
        print(f"Refusing to run: {args.out.relative_to(ROOT)} already exists (one invocation per attempt).")
        return 2
    result = run_audit(
        input_path=args.input,
        out_path=args.out,
        attempt_number=args.attempt,
        dry_run=args.dry_run,
    )
    if args.dry_run:
        print(json.dumps(result["pre_call"], indent=2))
        return 0
    print(f"wrote {args.out.relative_to(ROOT)}")
    print(
        f"attempt={result['attempt']} accepted={result['final_decision']['accepted']} "
        f"statuses={result['statuses']} cost=${result['call']['actual_cost_usd']:.6f} "
        f"remaining=${result['budget']['remaining_usd']:.6f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
