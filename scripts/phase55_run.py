#!/usr/bin/env python3
"""Phase 5.5B controlled live continuation for run-0627ffc6a2ac (one authorised attempt).

Restores Revision 1, verifies the saved baseline and the four verbatim answered clarifications before any
model call, then applies the continuation brief through at most three revise-and-audit cycles. It never
approves, publishes, writes to Jira/Notion, calls tools or answers a clarification question.

Run ``--check`` for the restore/baseline/answers/budget preflight without a model call. The default mode
is the single live continuation; it refuses to run when the continuation report already exists.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sqlite3
import sys
from datetime import UTC, datetime
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.agents import ScopingSession  # noqa: E402
from sowsprint.config import LLMProvider, Settings  # noqa: E402
from sowsprint.llm.base import BudgetExceededError  # noqa: E402
from sowsprint.observability.logging import configure_logging  # noqa: E402
from sowsprint.rag.pipeline import RagPipeline  # noqa: E402
from sowsprint.review.clarification_workflow import (  # noqa: E402
    ANSWERED,
    OPEN,
    PARTIAL,
    ClarificationRequest,
    ClarificationStore,
)
from sowsprint.telemetry import tracker  # noqa: E402

RUN_ID = "run-0627ffc6a2ac"
SESSION_ID = "workspace-approval-demo"
BASELINE = ROOT / "docs" / "fin-509" / "phase5.5-rev1-baseline.json"
ANSWERS = ROOT / "docs" / "fin-509" / "phase5.5-customer-answers.json"
BRIEF = ROOT / "docs" / "fin-509" / "phase5.5-continuation-brief.md"
OUT = ROOT / "docs" / "fin-509" / "phase5.5-continuation.json"
RUNS_DB = ROOT / "data" / "runs.db"

LEGAL_MODEL = "claude-opus-5-5"
LEGAL_PROVIDER = "anthropic"
CRITIC_MODEL = "gpt-6.1-terra"
CRITIC_PROVIDER = "openai"
ADDITIONAL_CAP_USD = 4.0
CUMULATIVE_CAP_USD = 6.0
PHASE54_COST_USD = 1.997427
MAX_CYCLES = 3
EXPECTED_ANSWER_IDS = 4


def _sha(payload: object) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str).encode()
    ).hexdigest()


def _db_count(table: str) -> int:
    with sqlite3.connect(RUNS_DB) as db:
        row = db.execute(f"SELECT COUNT(*) FROM {table} WHERE run_id = ?", (RUN_ID,)).fetchone()
    return int(row[0] or 0) if row else 0


def _settings() -> Settings:
    return Settings(
        reasoning_model="claude-sonnet-5-5",
        fast_model="claude-haiku-5-5",
        legal_model="claude-opus-5-5",
        critic_model="gpt-6.1-terra",
        critic_provider="openai",
        dry_run_integrations=True,
        session_budget_usd=ADDITIONAL_CAP_USD,
        max_critic_retries=3,
        log_json=False,
    )


def _settings_report(settings: Settings) -> dict[str, Any]:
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
        "max_critic_retries": settings.max_critic_retries,
        "log_json": settings.log_json,
        "vector_backend": settings.vector_backend.value,
        "embedding_provider": settings.embedding_provider.value,
        "embedding_model": settings.embedding_model,
        "embedding_dim": settings.embedding_dim,
        "rerank_provider": settings.rerank_provider.value,
    }


def _load_answers() -> list[ClarificationRequest]:
    store = ClarificationStore()
    try:
        requests = store.list_requests(RUN_ID)
    finally:
        store.close()
    by_id = {request.request_id: request for request in requests}
    expected = json.loads(ANSWERS.read_text(encoding="utf-8"))
    expected_answers = {str(item["question_id"]): item for item in expected.get("answers") or []}
    answered = [
        request
        for request in requests
        if request.status == ANSWERED and int(request.source_revision) == 1
    ]
    open_requests = [request for request in requests if request.status in (OPEN, PARTIAL)]
    if open_requests:
        raise RuntimeError(
            "open clarification questions already exist before the continuation: "
            + ", ".join(sorted(request.request_id for request in open_requests))
        )
    if len(answered) != EXPECTED_ANSWER_IDS:
        raise RuntimeError(
            f"expected {EXPECTED_ANSWER_IDS} answered source-revision-1 questions, "
            f"found {len(answered)}"
        )
    if len(requests) != EXPECTED_ANSWER_IDS or set(by_id) != set(expected_answers):
        raise RuntimeError("clarification requests for the run do not match the four saved answers")
    for request_id, item in expected_answers.items():
        request = by_id[request_id]
        if request.answer.strip() != str(item["answer"]).strip():
            raise RuntimeError(f"stored answer {request_id} differs from the saved customer answer")
        if int(item.get("source_revision") or 0) != 1:
            raise RuntimeError(f"saved answer {request_id} is not tied to Revision 1")
    return answered


def _verify_clients(session: ScopingSession) -> list[str]:
    errors: list[str] = []
    clients = (
        ("reasoning/legal", session.nodes.client, "anthropic"),
        ("critic", session.nodes.critic_client, "openai"),
    )
    for label, client, expected_provider in clients:
        provider = str(getattr(client, "provider", "") or "")
        if provider != expected_provider:
            errors.append(f"{label} client provider is {provider!r}, expected {expected_provider!r}")
        if getattr(client, "was_degraded", False):
            errors.append(f"{label} client has already degraded to the offline fallback")
    legal_model = session.nodes.client.default_model(tier="reasoning", node="legal")
    critic_model = session.nodes.critic_client.default_model(tier="critic", node="critic")
    if legal_model != LEGAL_MODEL:
        errors.append(f"Legal model resolves to {legal_model!r}, expected {LEGAL_MODEL!r}")
    if critic_model != CRITIC_MODEL:
        errors.append(f"Critic model resolves to {critic_model!r}, expected {CRITIC_MODEL!r}")
    return errors


def _verify_ledger(session: ScopingSession) -> list[str]:
    errors: list[str] = []
    report = session.cost_report()
    if abs(float(report.budget_usd) - ADDITIONAL_CAP_USD) > 1e-9:
        errors.append(
            f"continuation ledger budget is ${report.budget_usd:.2f}, "
            f"expected ${ADDITIONAL_CAP_USD:.2f}"
        )
    if float(report.cost_usd) > 1e-9:
        errors.append(f"continuation ledger already has ${report.cost_usd:.6f} spend before the first cycle")
    return errors


def _verify_baseline(session: ScopingSession) -> dict[str, Any]:
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    if baseline.get("run_id") != RUN_ID or int(baseline.get("revision") or 0) != 1:
        raise RuntimeError("Revision 1 baseline is for another run or revision")
    store = session.settings.run_store
    row = store.get_revision(RUN_ID, 1)
    if row is None:
        raise RuntimeError("Revision 1 is missing from the run store")
    state = dict(session.state)
    state_document = state.get("draft_sow") or {}
    state_audit = state.get("critique") or {}
    checks = {
        "stored_document_sha256": _sha(row.document),
        "stored_audit_sha256": _sha(row.audit_report),
        "restored_document_sha256": _sha(state_document),
        "restored_audit_sha256": _sha(state_audit),
    }
    if checks["stored_document_sha256"] != baseline.get("document_sha256"):
        raise RuntimeError("stored Revision 1 document SHA-256 differs from the baseline")
    if checks["stored_audit_sha256"] != baseline.get("audit_sha256"):
        raise RuntimeError("stored Revision 1 audit SHA-256 differs from the baseline")
    if checks["restored_document_sha256"] != baseline.get("document_sha256"):
        raise RuntimeError("restored document SHA-256 differs from the Revision 1 baseline")
    if checks["restored_audit_sha256"] != baseline.get("audit_sha256"):
        raise RuntimeError("restored audit SHA-256 differs from the Revision 1 baseline")
    if int(store.latest_revision_number(RUN_ID)) != 1:
        raise RuntimeError("the run store has revisions beyond Revision 1")
    if int(session.working_revision_number) != 1:
        raise RuntimeError("the restored working revision is not Revision 1")
    return {**checks, "number": 1}


def _build_instruction(answers: list[ClarificationRequest]) -> str:
    ids = ", ".join(sorted(request.request_id for request in answers))
    brief = BRIEF.read_text(encoding="utf-8").rstrip()
    return (
        f"{brief}\n\n"
        "## Execution directive (Phase 5.5B continuation)\n\n"
        "Apply the four verbatim customer answers stored for this run to clauses 6, "
        "2/13/14 + Schedule 2, 20, and 19 respectively "
        f"(answered question ids: {ids}). Use the answers exactly as written; do not paraphrase or "
        "extend them.\n\n"
        "Fix the four remaining Revision 1 audit findings: 3; 10/Schedule 3; 15; 14/15 + REL-5.\n\n"
        "Do not change price, payment schedule, total_value_usd, or locked clauses. Do not invent answers.\n"
    )


def _append_findings(instruction: str, findings: list[dict[str, Any]], cycle: int) -> str:
    lines = [
        instruction.rstrip(),
        "",
        f"## Additional audit findings after cycle {cycle} (fix all remaining findings)",
        "",
    ]
    for finding in findings:
        lines.append(
            f"- [{finding.get('severity')}/{finding.get('category')}] "
            f"{finding.get('location')}: {finding.get('description')}"
        )
    return "\n".join(lines) + "\n"


class BudgetCallGuard:
    """Stop further provider calls as soon as any pre-call worst-case budget check blocks."""

    def __init__(self) -> None:
        self.blocked: BudgetExceededError | None = None

    def install(self, session: ScopingSession) -> None:
        seen: set[int] = set()
        for client in (session.nodes.client, session.nodes.critic_client):
            if id(client) in seen:
                continue
            seen.add(id(client))
            original = client.complete

            def wrapped(messages, *args, _original=original, **kwargs):
                if self.blocked is not None:
                    raise self.blocked
                try:
                    return _original(messages, *args, **kwargs)
                except BudgetExceededError as exc:
                    self.blocked = exc
                    raise

            client.complete = wrapped  # type: ignore[method-assign]


def _provenance_errors(cost: Any) -> tuple[list[str], dict[str, list[str]]]:
    models = cost.models_by_node or {}
    providers = cost.providers_by_node or {}
    offline_mock: dict[str, list[str]] = {}
    for node, names in providers.items():
        bad = sorted(name for name in names if name in ("offline", "mock"))
        if bad:
            offline_mock[node] = bad
    errors: list[str] = []
    if offline_mock:
        errors.append(f"offline/mock provider used: {offline_mock}")
    for node, expected_model, expected_provider in (
        ("legal", LEGAL_MODEL, LEGAL_PROVIDER),
        ("critic", CRITIC_MODEL, CRITIC_PROVIDER),
    ):
        node_models = models.get(node) or {}
        node_providers = providers.get(node) or {}
        if not node_models:
            errors.append(f"no {node} model call recorded")
        else:
            unexpected = sorted(name for name in node_models if name != expected_model)
            if unexpected:
                errors.append(f"unexpected {node} model(s): {unexpected} (expected {expected_model})")
        if not node_providers:
            errors.append(f"no {node} provider recorded")
        else:
            unexpected = sorted(name for name in node_providers if name != expected_provider)
            if unexpected:
                errors.append(
                    f"unexpected {node} provider(s): {unexpected} (expected {expected_provider})"
                )
    unexpected_nodes = sorted(set(models) - {"legal", "critic"})
    if unexpected_nodes:
        errors.append(f"unexpected LLM node(s) called: {unexpected_nodes}")
    return errors, offline_mock


def _open_questions() -> list[dict[str, Any]]:
    store = ClarificationStore()
    try:
        requests = store.open_requests(RUN_ID)
    finally:
        store.close()
    return [
        {
            "request_id": request.request_id,
            "status": request.status,
            "category": request.category,
            "location": request.location,
            "question": request.question,
            "why": request.why,
            "finding_key": request.finding_key,
        }
        for request in requests
    ]


def _collection_dim(store: Any) -> int | None:
    info = store._client.get_collection(store.collection)
    vectors = info.config.params.vectors
    if hasattr(vectors, "size"):
        return int(vectors.size)
    if isinstance(vectors, dict):
        for value in vectors.values():
            if hasattr(value, "size"):
                return int(value.size)
    return None


def _retrieval_ready(pipeline: RagPipeline) -> dict[str, Any]:
    stats = pipeline.ensure_indexed()
    backend = pipeline.store.name
    if not stats.chunks:
        raise RuntimeError("retrieval index is empty after ensure_indexed()")
    if backend == "qdrant":
        dim = _collection_dim(pipeline.store)
        if dim is not None and dim != pipeline.embedder.dim:
            raise RuntimeError(
                f"Qdrant collection dimension {dim} does not match the embedding dimension "
                f"{pipeline.embedder.dim}"
            )
    ingestion = tracker.get_ledger("ingestion").report()
    return {
        "backend": backend,
        "chunks": stats.chunks,
        "embedder": stats.embedder,
        "embedding_dim": getattr(pipeline.embedder, "dim", None),
        "ingestion_cost_usd": float(ingestion.cost_usd),
    }


def _write_report(report: dict[str, Any]) -> None:
    tmp = OUT.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")
    tmp.replace(OUT)


def _event_line(event: dict[str, Any]) -> str:
    node = event.get("node") or event.get("stage") or "step"
    title = event.get("title") or ""
    status = event.get("status") or ""
    return f"  [{node}] {title} ({status})"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="run the no-model-call preflight and exit")
    args = parser.parse_args(argv)

    if not args.check and OUT.exists():
        print(f"Refusing to run: {OUT.relative_to(ROOT)} already exists (one authorised attempt).")
        return 2

    report: dict[str, Any] = {
        "run_id": RUN_ID,
        "phase": "5.5B",
        "generated_at": datetime.now(UTC).isoformat(),
        "authorisation": {
            "additional_cap_usd": ADDITIONAL_CAP_USD,
            "cumulative_cap_usd": CUMULATIVE_CAP_USD,
            "phase54_prior_cost_usd": PHASE54_COST_USD,
            "max_cycles": MAX_CYCLES,
            "dry_run_integrations": True,
            "external_writes": 0,
            "approval_publication_tools": "not called",
        },
        "settings": {},
        "baseline": {},
        "answered_clarification_ids": [],
        "cycles": [],
        "stop_reason": "in_progress",
        "blockers": [],
        "new_open_clarifications": [],
        "total_additional_cost_usd": 0.0,
        "phase_cumulative_cost_usd": PHASE54_COST_USD,
        "remaining_budget_usd": ADDITIONAL_CAP_USD,
        "final_working_revision": 1,
    }

    session: ScopingSession | None = None
    store = None
    phase54_spent = PHASE54_COST_USD
    operations_before = 0
    decisions_before = 0
    exit_code = 0
    try:
        settings = _settings()
        configure_logging(settings.log_level, settings.log_json)
        report["settings"] = _settings_report(settings)
        if settings.resolved_llm_provider is not LLMProvider.ANTHROPIC:
            raise RuntimeError(
                f"reasoning provider resolves to {settings.resolved_llm_provider.value}, expected anthropic"
            )
        if settings.resolved_critic_provider is not LLMProvider.OPENAI:
            raise RuntimeError(
                f"critic provider resolves to {settings.resolved_critic_provider.value}, expected openai"
            )
        if settings.publication_mode != "dry_run" or not settings.dry_run_integrations:
            raise RuntimeError("integrations are not in dry-run mode")
        store = settings.run_store
        run = store.get_run(RUN_ID)
        if run is None:
            raise RuntimeError(f"run {RUN_ID} is not in the run store")
        phase54_spent = float(run.cost_usd or 0.0)
        if abs(phase54_spent - PHASE54_COST_USD) > 1e-6:
            raise RuntimeError(
                f"run store prior spend is ${phase54_spent:.6f}, expected ${PHASE54_COST_USD:.6f}"
            )
        if CUMULATIVE_CAP_USD - phase54_spent + 1e-9 < ADDITIONAL_CAP_USD:
            raise RuntimeError(
                f"additional cap ${ADDITIONAL_CAP_USD:.2f} does not fit inside the cumulative cap "
                f"${CUMULATIVE_CAP_USD:.2f} after ${phase54_spent:.6f} prior spend"
            )
        ledger = tracker.get_ledger(SESSION_ID)
        ledger.budget_usd = ADDITIONAL_CAP_USD
        operations_before = len(store.list_operations(RUN_ID))
        decisions_before = _db_count("decisions")
        report["operations_before"] = operations_before
        report["decisions_before"] = decisions_before
        report["run_recorded_cost_usd"] = phase54_spent

        answers = _load_answers()
        report["answered_clarification_ids"] = sorted(request.request_id for request in answers)

        pipeline = RagPipeline(settings)
        session = ScopingSession.restore(
            RUN_ID, settings=settings, pipeline=pipeline, session_id=SESSION_ID
        )
        report["baseline"] = _verify_baseline(session)
        report["retrieval_backend_before_index"] = pipeline.store.name
        preflight_errors = [
            *_verify_clients(session),
            *_verify_ledger(session),
        ]
        if preflight_errors:
            raise RuntimeError("; ".join(preflight_errors))

        if args.check:
            print("CHECK OK: Revision 1 baseline, four answered clarifications, dry-run, clients and budget.")
            print(f"  baseline document={report['baseline']['restored_document_sha256'][:16]} "
                  f"audit={report['baseline']['restored_audit_sha256'][:16]}")
            print(f"  resolved providers: reasoning={settings.resolved_llm_provider.value} "
                  f"critic={settings.resolved_critic_provider.value}")
            print(f"  ledger budget=${session.cost_report().budget_usd:.2f}, spend=${session.cost_report().cost_usd:.6f}")
            print(f"  plan: <= {MAX_CYCLES} revise+audit cycles, additional cap ${ADDITIONAL_CAP_USD:.2f}, "
                  f"cumulative cap ${CUMULATIVE_CAP_USD:.2f}")
            return 0

        _write_report(report)
        report["retrieval"] = _retrieval_ready(pipeline)
        print(f"retrieval ready: backend={report['retrieval']['backend']} "
              f"chunks={report['retrieval']['chunks']} embedder={report['retrieval']['embedder']} "
              f"dim={report['retrieval']['embedding_dim']}")

        guard = BudgetCallGuard()
        guard.install(session)
        instruction = _build_instruction(answers)
        report["instruction_file"] = str(BRIEF.relative_to(ROOT))

        for cycle in range(1, MAX_CYCLES + 1):
            before_latest = int(store.latest_revision_number(RUN_ID))
            events_seen = 0
            cycle_error = ""
            cycle_budget: dict[str, Any] | None = None
            print(f"cycle {cycle}: revise + fresh audit")
            try:
                for event in session.revise(
                    instruction,
                    clarification_request_ids=[request.request_id for request in answers],
                    repair_citations=True,
                ):
                    events_seen += 1
                    print(_event_line(event))
            except BudgetExceededError as exc:
                cycle_budget = {"spent_usd": exc.spent, "budget_usd": exc.budget, "error": str(exc)}
            except Exception as exc:
                cycle_error = f"{type(exc).__name__}: {exc}"

            latest = int(store.latest_revision_number(RUN_ID))
            row = store.get_revision(RUN_ID, latest) if latest > before_latest else None
            audit = dict(row.audit_report or {}) if row is not None else {}
            findings = list(audit.get("findings") or [])
            cost = session.cost_report()
            additional = float(cost.cost_usd)
            cumulative = round(phase54_spent + additional, 6)
            remaining = round(ADDITIONAL_CAP_USD - additional, 6)
            report["total_additional_cost_usd"] = additional
            report["phase_cumulative_cost_usd"] = cumulative
            report["remaining_budget_usd"] = remaining
            report["final_working_revision"] = int(session.working_revision_number)
            provenance_errors, offline_mock = _provenance_errors(cost)
            open_questions = _open_questions()
            cycle_info = {
                "cycle": cycle,
                "revision": int(row.number) if row is not None else None,
                "new_revision": row is not None,
                "working_revision": int(session.working_revision_number),
                "status": row.status if row is not None else "no_revision",
                "audit_passed": (
                    bool(audit.get("passed")) if row is not None and audit else None
                ),
                "findings_count": len(findings),
                "findings": findings,
                "grounding_ratio": audit.get("grounding_ratio") if row is not None else None,
                "score": audit.get("quality_score") if row is not None else None,
                "hallucination_score": audit.get("hallucination_score") if row is not None else None,
                "audit_summary": audit.get("summary") if row is not None else None,
                "cost_usd_cumulative": additional,
                "remaining_budget_usd": remaining,
                "phase_cumulative_cost_usd": cumulative,
                "models_by_node": cost.models_by_node,
                "providers_by_node": cost.providers_by_node,
                "offline_or_mock_nodes": offline_mock,
                "provenance_errors": provenance_errors,
                "events_seen": events_seen,
                "budget_guard_blocked": cycle_budget is not None or guard.blocked is not None,
                "error": cycle_error,
            }
            report["cycles"].append(cycle_info)
            report["new_open_clarifications"] = open_questions
            _write_report(report)
            print(
                f"cycle {cycle} result: revision={cycle_info['revision']} "
                f"status={cycle_info['status']} audit_passed={cycle_info['audit_passed']} "
                f"findings={len(findings)} grounding={cycle_info['grounding_ratio']} "
                f"score={cycle_info['score']} added_cost=${additional:.6f} remaining=${remaining:.6f}"
            )

            if guard.blocked is not None or cycle_budget is not None:
                blocked = cycle_budget or {
                    "spent_usd": guard.blocked.spent,  # type: ignore[union-attr]
                    "budget_usd": guard.blocked.budget,  # type: ignore[union-attr]
                    "error": str(guard.blocked),
                }
                report["blockers"].append(f"budget pre-call guard blocked a provider call: {blocked}")
                report["stop_reason"] = "budget_precheck_blocked"
                exit_code = 2
                break
            if cycle_error:
                report["blockers"].append(f"cycle failed: {cycle_error}")
                report["stop_reason"] = "cycle_error"
                exit_code = 2
                break
            if row is None:
                report["stop_reason"] = "no_new_revision"
                exit_code = 2
                break
            if provenance_errors:
                report["blockers"].extend(provenance_errors)
                report["stop_reason"] = "model_provenance_failure"
                exit_code = 2
                break
            if open_questions:
                report["stop_reason"] = "new_open_clarification_questions"
                break
            if bool(audit.get("passed")):
                report["stop_reason"] = (
                    "audit_passed" if row.status == "accepted" else "audit_passed_candidate_rejected"
                )
                break
            if cycle == MAX_CYCLES:
                report["stop_reason"] = "max_cycles_reached"
                break
            instruction = _append_findings(instruction, findings, cycle)
            print(f"cycle {cycle}: appending {len(findings)} finding(s) for the next cycle")

        operations_after = len(store.list_operations(RUN_ID))
        decisions_after = _db_count("decisions")
        report["operations_after"] = operations_after
        report["decisions_after"] = decisions_after
        if operations_after != operations_before or decisions_after != decisions_before:
            report["blockers"].append(
                f"external write or approval detected: operations {operations_before}->{operations_after}, "
                f"decisions {decisions_before}->{decisions_after}"
            )
            report["stop_reason"] = "external_side_effect_detected"
            exit_code = 2
        if report["cycles"]:
            report["final_working_revision"] = int(session.working_revision_number)
        else:
            report["final_working_revision"] = int(session.working_revision_number)
        if report["stop_reason"] == "in_progress":
            report["stop_reason"] = "no_cycles_completed"
            exit_code = 2
    except Exception as exc:
        report["blockers"].append(f"{type(exc).__name__}: {exc}")
        if report["stop_reason"] in ("in_progress", "no_cycles_completed"):
            report["stop_reason"] = "preflight_or_restore_failed"
        exit_code = 2
        print(f"STOP: {type(exc).__name__}: {exc}")
    finally:
        if session is not None:
            try:
                report["final_working_revision"] = int(session.working_revision_number)
                cost = session.cost_report()
                report["total_additional_cost_usd"] = float(cost.cost_usd)
                report["phase_cumulative_cost_usd"] = round(
                    phase54_spent + float(cost.cost_usd), 6
                )
                report["remaining_budget_usd"] = round(
                    ADDITIONAL_CAP_USD - float(cost.cost_usd), 6
                )
                report["final_models_by_node"] = cost.models_by_node
                report["final_providers_by_node"] = cost.providers_by_node
                report["final_offline_or_mock_nodes"] = _provenance_errors(cost)[1]
            except Exception as exc:
                report["blockers"].append(f"final cost report failed: {type(exc).__name__}: {exc}")
        report["finished_at"] = datetime.now(UTC).isoformat()
        if not args.check:
            report["total_additional_cost_usd"] = round(
                float(report.get("total_additional_cost_usd") or 0.0), 6
            )
            _write_report(report)

    if args.check:
        return exit_code
    summary = {
        "run_id": RUN_ID,
        "stop_reason": report["stop_reason"],
        "final_working_revision": report["final_working_revision"],
        "total_additional_cost_usd": report["total_additional_cost_usd"],
        "phase_cumulative_cost_usd": report["phase_cumulative_cost_usd"],
        "remaining_budget_usd": report["remaining_budget_usd"],
        "cycles": [
            {
                "cycle": item["cycle"],
                "revision": item["revision"],
                "status": item["status"],
                "audit_passed": item["audit_passed"],
                "findings": item["findings_count"],
                "grounding_ratio": item["grounding_ratio"],
                "score": item["score"],
                "cost_usd_cumulative": item["cost_usd_cumulative"],
            }
            for item in report["cycles"]
        ],
        "new_open_clarifications": report["new_open_clarifications"],
        "blockers": report["blockers"],
    }
    print("PHASE55_SUMMARY " + json.dumps(summary, default=str))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
