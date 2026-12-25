#!/usr/bin/env python3
"""Run ONE controlled fresh Critic audit of the prepared Revision 5 candidate.

The script makes exactly one controlled model call (the Critic only).  It does not
run Legal, does not regenerate the document, does not run an automatic repair loop,
does not approve, publish, provision or touch Jira/Notion/Film.  It archives the raw
structured Critic response, normalisation, calibration, deterministic checks, final
report and all five Phase 5.8A status fields in an audit-result JSON.

It deliberately does NOT persist Revision 5: finalisation is a separate,
model-free step so that a deterministic fix can be applied and re-audited inside the
authorised cap without silently overwriting the revision history.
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
from sowsprint.config import (  # noqa: E402
    EmbeddingProvider,
    Settings,
    VectorBackend,
)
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
from sowsprint.review.change_plan import (  # noqa: E402
    build_change_plan_for_run,
    validate_targeted_changes,
)
from sowsprint.review.evidence59 import build_evidence_block  # noqa: E402
from sowsprint.review.evidence510 import (  # noqa: E402
    PHASE510_RULES_VERSION,
    phase510_target_checks,
    verify_phase510_sources,
)
from sowsprint.review.pdf_consistency import verify_pdf_consistency  # noqa: E402
from sowsprint.review.phase58 import (  # noqa: E402
    build_phase58_change_plan_for_run,
    compliance_notes_consistent,
)
from sowsprint.review.phase59 import (  # noqa: E402
    build_phase59_change_plan,
    commercial_integrity_report,
    recurrence_control_report,
    validate_phase59_targets,
)
from sowsprint.storage.store import RunStore  # noqa: E402
from sowsprint.telemetry import tracker  # noqa: E402
from sowsprint.telemetry.pricing import SHADOW_PRICE, lookup  # noqa: E402
from sowsprint.telemetry.tracker import estimate_tokens  # noqa: E402

RUN_ID = "run-0627ffc6a2ac"
DOCS = ROOT / "docs" / "fin-509"
DEFAULT_INPUT = DOCS / "phase5.10-revision-5-audited-input.json"
DEFAULT_OUT = DOCS / "phase5.10-audit-result.json"
BUDGET_FILE = DOCS / "phase5.10-budget.json"
PHASE59_JSON = DOCS / "phase5.9-revision-5-candidate.json"
PHASE59_FILES = {
    "phase5.9-revision-5-candidate.json": DOCS / "phase5.9-revision-5-candidate.json",
    "phase5.9-revision-5-candidate.pdf": DOCS / "phase5.9-revision-5-candidate.pdf",
    "phase5.9-readiness-report.md": DOCS / "phase5.9-readiness-report.md",
    "phase5.9-revision-5-diff.md": DOCS / "phase5.9-revision-5-diff.md",
    "phase5.9-owner-decisions.md": DOCS / "phase5.9-owner-decisions.md",
}
CRITIC_MODEL = "gpt-6.1-terra"
CRITIC_PROVIDER = "openai"
CRITIC_MAX_TOKENS = 12_000
PHASE510_CAP_USD = 3.0
PRIOR_SPENT_USD = 13.567257
APPROVED_BUDGET_USD = 24.0
ANCHOR_PROMPT_TOKENS = 36_196
ANCHOR_COMPLETION_TOKENS = 2_542


class _DummyPipeline:
    """The Critic does not retrieve.  A stub avoids constructing or writing the RAG index."""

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


def historical_snapshot() -> dict[str, Any]:
    revisions = _read_rows(
        ROOT / "data" / "runs.db",
        "SELECT * FROM revisions WHERE run_id = ? AND number BETWEEN 1 AND 4 ORDER BY number",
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
        "revisions": revisions,
        "answers": answers,
    }


def _load_budget() -> dict[str, Any]:
    if BUDGET_FILE.is_file():
        payload = json.loads(BUDGET_FILE.read_text(encoding="utf-8"))
        payload.setdefault("attempts", [])
        return payload
    return {
        "phase": "5.10",
        "rules_version": PHASE510_RULES_VERSION,
        "cap_usd": PHASE510_CAP_USD,
        "spent_usd": 0.0,
        "remaining_usd": PHASE510_CAP_USD,
        "prior_total_spent_usd": PRIOR_SPENT_USD,
        "prior_remaining_usd": round(APPROVED_BUDGET_USD - PRIOR_SPENT_USD, 6),
        "approved_budget_usd": APPROVED_BUDGET_USD,
        "attempts": [],
    }


def _write_budget(payload: dict[str, Any]) -> None:
    payload["spent_usd"] = round(float(payload.get("spent_usd") or 0.0), 6)
    payload["remaining_usd"] = round(PHASE510_CAP_USD - payload["spent_usd"], 6)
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
    document: dict[str, Any],
    evidence: str,
    blueprint: dict[str, Any],
    reference_document: dict[str, Any],
    reference_evidence: str,
    remaining_usd: float,
) -> dict[str, Any]:
    reference_text = _prepared_prompt_text(reference_document, reference_evidence, blueprint)
    candidate_text = _prepared_prompt_text(document, evidence, blueprint)
    raw_tokens = estimate_tokens(candidate_text) + 256
    calibrated_tokens = round(
        ANCHOR_PROMPT_TOKENS * len(candidate_text) / max(1, len(reference_text))
    )
    price = lookup(CRITIC_MODEL)
    expected = price.cost(calibrated_tokens, ANCHOR_COMPLETION_TOKENS)
    max_actual = price.cost(calibrated_tokens, CRITIC_MAX_TOKENS)
    max_guard = max(
        price.cost(raw_tokens, CRITIC_MAX_TOKENS),
        SHADOW_PRICE.cost(raw_tokens, CRITIC_MAX_TOKENS),
    )
    return {
        "final_input_characters": len(candidate_text),
        "final_input_sha256": _sha(candidate_text),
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
        "phase_5_10_remaining_before_usd": round(remaining_usd, 6),
        "fits_remaining": bool(max_guard <= remaining_usd + 1e-9),
        "method": (
            "Final input characters include the JSON-schema hint appended by the client. The raw estimator "
            "is chars/4 + 256 (the client's pre-call guard); the calibrated estimate scales the saved actual "
            "Revision 4 prompt tokens by prompt characters. The pre-call guard prices the greater of the "
            "model price and the shadow price at max_tokens."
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
    if artifact.get("phase") != "5.10":
        raise ValueError("input artifact is not a Phase 5.10 artifact")
    if artifact.get("candidate_revision") != 5:
        raise ValueError("input artifact is not the Revision 5 candidate")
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
    if _sha(document) != artifact.get("document_sha256"):
        raise ValueError("candidate document hash does not match the input artifact")
    evidence = build_evidence_block(document.get("retrieved_evidence_ids") or [])
    if _sha(evidence) != artifact.get("evidence", {}).get("evidence_block_sha256"):
        raise ValueError("rebuilt evidence block hash does not match the input artifact")
    expected_answers = 9
    before = historical_snapshot()
    if before["answer_count"] != expected_answers:
        raise ValueError(f"expected 9 stored answers, found {before['answer_count']}")
    if before["revision_hashes"] != artifact.get("validations", {}).get(
        "historical_integrity", {}
    ).get("revision_hashes"):
        raise ValueError("Revision 1–4 row hashes no longer match the input artifact")
    if before["answer_hashes"] != artifact.get("validations", {}).get(
        "historical_integrity", {}
    ).get("answer_hashes"):
        raise ValueError("stored answer hashes no longer match the input artifact")
    for name, path in PHASE59_FILES.items():
        expected = (artifact.get("input_hashes", {}).get("phase59_artifacts_sha256") or {}).get(
            name
        )
        if expected and _file_sha(path) != expected:
            raise ValueError(f"preserved Phase 5.9 artifact changed: {name}")

    store = RunStore.from_url(f"sqlite:///{ROOT / 'data' / 'runs.db'}")
    parent = store.get_revision(RUN_ID, 1)
    reference = store.get_revision(RUN_ID, 4)
    if parent is None or reference is None:
        raise RuntimeError("saved Revision 1 or 4 not found")

    budget = _load_budget()
    budget.setdefault("attempts", [])
    spent_before = float(budget.get("spent_usd") or 0.0)
    remaining_before = round(PHASE510_CAP_USD - spent_before, 6)
    blueprint = json.loads(
        (ROOT / "data" / "artifacts" / RUN_ID / "backlog.json").read_text(encoding="utf-8")
    )
    reference_evidence = build_evidence_block(
        reference.document.get("retrieved_evidence_ids") or []
    )
    pre = _pre_call_estimate(
        document=document,
        evidence=evidence,
        blueprint=blueprint,
        reference_document=reference.document,
        reference_evidence=reference_evidence,
        remaining_usd=remaining_before,
    )

    attempt: dict[str, Any] = {
        "attempt": attempt_number,
        "input_artifact": str(input_path.relative_to(ROOT)),
        "input_artifact_sha256": _file_sha(input_path),
        "input_document_sha256": _sha(document),
        "input_evidence_block_sha256": _sha(evidence),
        "attempted_at_utc": datetime.now(UTC).isoformat(),
        "model": CRITIC_MODEL,
        "provider": CRITIC_PROVIDER,
        "pre_call": pre,
        "called": False,
        "phase_5_10_spent_before_usd": spent_before,
        "phase_5_10_remaining_before_usd": remaining_before,
    }
    if dry_run:
        attempt["dry_run"] = True
        attempt["reason"] = "dry-run: no model call made"
        return {
            "phase": "5.10",
            "attempt": attempt_number,
            "dry_run": True,
            "input_artifact": str(input_path.relative_to(ROOT)),
            "pre_call": pre,
            "budget": budget,
            "called": False,
        }
    if not pre["fits_remaining"]:
        attempt["reason"] = (
            "pre-call maximum cost does not fit the remaining Phase 5.10 cap; no call made"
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
    audit_session_id = f"phase510-audit-{attempt_number}"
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
            "evidence": evidence,
            "jurisdiction": "EU",
            "run_id": RUN_ID,
            "manual_revision": True,
            "critique_attempts": 0,
            "publication_mode": "dry_run",
        }
    )
    state.setdefault("blueprint", blueprint)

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
    remaining_after = round(PHASE510_CAP_USD - spent_after, 6)
    budget["spent_usd"] = spent_after
    budget["remaining_usd"] = remaining_after
    attempt.update(
        {
            "called": True,
            "actual_prompt_tokens": int(ledger_report.prompt_tokens or 0),
            "actual_completion_tokens": int(ledger_report.completion_tokens or 0),
            "actual_cost_usd": actual_cost,
            "phase_5_10_spent_after_usd": spent_after,
            "phase_5_10_remaining_after_usd": remaining_after,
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
            revision=5,
            model=CRITIC_MODEL,
            provider=CRITIC_PROVIDER,
            audit_id=str(getattr(snapshot, "audit_id", "") or ""),
        )

    # ------------------------------------------------------------ mandatory checks
    targeted = validate_targeted_changes(
        parent.document,
        document,
        build_phase59_change_plan(
            run_id=RUN_ID,
            working_revision=1,
            reference_revision=4,
            findings=reference.audit_report.get("findings") or [],
            phase58_plan=build_phase58_change_plan_for_run(
                RUN_ID, working_revision=1, reference_revision=4, run_store=store
            ),
            base_plan=build_change_plan_for_run(
                RUN_ID, working_revision=1, run_store=store, findings=[]
            ),
        ),
        evidence=evidence,
    )
    phase59_targets = validate_phase59_targets(parent.document, document)
    evidence_targets = phase510_target_checks(
        parent_document=parent.document,
        candidate_document=document,
        evidence=evidence,
        phase59_artifact=json.loads(PHASE59_JSON.read_text(encoding="utf-8")),
    )
    commercial = commercial_integrity_report(parent.document, document)
    recurrence = recurrence_control_report(document)
    pdf_path = ROOT / artifact["pdf"]["path"]
    reader = PdfReader(str(pdf_path))
    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    pdf_consistency = verify_pdf_consistency(document, pdf_text, require_all_schedules=True)
    provenance = verify_phase510_sources(evidence)
    note_issues = compliance_notes_consistent(document)
    try:
        SOWDocument.model_validate(document)
        model_ok = True
        model_detail = ""
    except Exception as exc:
        model_ok = False
        model_detail = f"{type(exc).__name__}: {exc}"

    mandatory_checks = [
        _mandatory_check("phase59_targeted_validation", lambda: targeted),
        _mandatory_check("phase59_target_coverage", lambda: phase59_targets),
        _mandatory_check("phase510_evidence_targets", lambda: evidence_targets),
        _mandatory_check("commercial_integrity", lambda: commercial),
        _mandatory_check("recurrence_control", lambda: recurrence),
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
    ]
    all_mandatory_ok = all(
        item["ok"] and item["status"] == "completed" for item in mandatory_checks
    )

    # ------------------------------------------------------------ final statuses
    canonical_execution = audit_execution_status_of(audit_payload)
    canonical_quality = document_quality_status_of(audit_payload)
    protected_ok = bool(commercial.get("ok") and targeted.get("ok"))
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
    final_reason = (
        "; ".join(dict.fromkeys(reasons))
        or "fresh full audit passed and Candidate Acceptance accepted"
    )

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
            else (
                DocumentQualityStatus.PASS.value
                if quality_pass
                else DocumentQualityStatus.FAIL.value
            )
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
            "phase510": {
                "rules_version": PHASE510_RULES_VERSION,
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
    final_audit["audit_status"] = (
        "ERROR" if not execution_ok else ("PASS" if quality_pass else "FAIL")
    )
    if not all_mandatory_ok:
        failed = [
            item["name"]
            for item in mandatory_checks
            if not (item["ok"] and item["status"] == "completed")
        ]
        final_audit["audit_status_reason"] = (
            str(audit_payload.get("audit_status_reason") or "")
            + "; Phase 5.10 mandatory deterministic check(s) failed: "
            + ", ".join(failed)
        ).strip("; ")
    # Keep the extra deterministic results in the audit trace as well; this does not replace the canonical
    # conformance/completeness records and does not change the severity or acceptance rules.
    trace = final_audit.setdefault("audit_trace", {})
    trace.setdefault("deterministic_checks", [])
    for item in mandatory_checks:
        trace["deterministic_checks"].append(
            {
                "name": f"phase510_{item['name']}",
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
        "phase": "5.10",
        "rules_version": PHASE510_RULES_VERSION,
        "attempt": attempt_number,
        "run_id": RUN_ID,
        "candidate_revision": 5,
        "model": CRITIC_MODEL,
        "provider": CRITIC_PROVIDER,
        "input_artifact": str(input_path.relative_to(ROOT)),
        "input_artifact_sha256": _file_sha(input_path),
        "input_document_sha256": _sha(document),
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
            "phase510": mandatory_checks,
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
        "historical_integrity_before": {
            "revision_hashes": before["revision_hashes"],
            "answer_hashes": before["answer_hashes"],
            "answer_count": before["answer_count"],
            "combined_sha256": before["combined_sha256"],
        },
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
    parser.add_argument(
        "--dry-run", action="store_true", help="compute the pre-call estimate without a call"
    )
    args = parser.parse_args(argv)
    args.input = args.input if args.input.is_absolute() else (ROOT / args.input).resolve()
    args.out = args.out if args.out.is_absolute() else (ROOT / args.out).resolve()
    if args.out.exists() and not args.dry_run:
        print(
            f"Refusing to run: {args.out.relative_to(ROOT)} already exists (one invocation per attempt)."
        )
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
        f"statuses={result['statuses']} "
        f"cost=${result['call']['actual_cost_usd']:.6f} "
        f"remaining=${result['budget']['remaining_usd']:.6f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
