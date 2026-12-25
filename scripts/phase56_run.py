#!/usr/bin/env python3
"""Phase 5.6B controlled live continuation for run-0627ffc6a2ac (one targeted cycle).

The live path restores the working Revision 1, verifies the saved Revision 1 document/audit baseline, verifies the
seven answered clarifications, and proves the worst-case budget for one targeted cycle before any paid call.  It
then calls :meth:`ScopingSession.revise_targeted` exactly once with the plan's answer ids and
``repair_citations=True``.  It never requests a full document regeneration, never approves or publishes, never
answers a clarification, and never calls Jira/Notion.

``--check`` performs the no-model-call preflight (baseline, answers, clients, ledger and budget estimate) and exits.
``--mock`` runs a fully offline dry-run of the same path against a temporary copy of the run and clarification
stores, with synthetic Legal/Critic responses; it writes only a temporary report.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import shutil
import sqlite3
import sys
import tempfile
import time
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.agents import ScopingSession  # noqa: E402
from sowsprint.agents.nodes import _required_clause_headings  # noqa: E402
from sowsprint.agents.prompts import (  # noqa: E402
    build_citation_messages,
    build_critic_messages,
)
from sowsprint.agents.targeted import (  # noqa: E402
    build_targeted_revision_messages,
    plan_answer_ids,
)
from sowsprint.config import (  # noqa: E402
    EmbeddingProvider,
    LLMProvider,
    Settings,
    VectorBackend,
)
from sowsprint.llm.base import (  # noqa: E402
    BudgetExceededError,
    Message,
    schema_hint,
    system,
)
from sowsprint.models import (  # noqa: E402
    CitationProposal,
    CritiqueReport,
    RepairProposal,
)
from sowsprint.observability.logging import configure_logging  # noqa: E402
from sowsprint.rag.ingest import build_payloads  # noqa: E402
from sowsprint.rag.pipeline import RagPipeline  # noqa: E402
from sowsprint.review.change_plan import (  # noqa: E402
    build_change_plan_for_run,
    validate_targeted_changes,
)
from sowsprint.review.citations import parse_evidence, ungrounded_clauses  # noqa: E402
from sowsprint.review.clarification_workflow import (  # noqa: E402
    ANSWERED,
    ClarificationRequest,
    ClarificationStore,
)
from sowsprint.storage.store import RevisionRecord, RunStore  # noqa: E402
from sowsprint.telemetry import tracker  # noqa: E402
from sowsprint.telemetry.pricing import (  # noqa: E402
    EMBEDDING_PRICE_BOOK,
    SHADOW_PRICE,
    lookup,
)
from sowsprint.telemetry.tracker import estimate_tokens  # noqa: E402

RUN_ID = "run-0627ffc6a2ac"
SESSION_ID = "phase56b-continuation"
BASELINE = ROOT / "docs" / "fin-509" / "phase5.5-rev1-baseline.json"
ANSWER_FILES = (
    ROOT / "docs" / "fin-509" / "phase5.5-customer-answers.json",
    ROOT / "docs" / "fin-509" / "phase5.6-customer-answers.json",
)
OUT = ROOT / "docs" / "fin-509" / "phase5.6-continuation.json"
MOCK_OUT = pathlib.Path("/tmp/phase56-mock-report.json")

LEGAL_MODEL = "claude-opus-5-5"
LEGAL_PROVIDER = "anthropic"
CRITIC_MODEL = "gpt-6.1-terra"
CRITIC_PROVIDER = "openai"
EMBEDDING_MODEL = "text-embedding-3-small"
ADDITIONAL_CAP_USD = 1.97
EMBEDDING_RESERVE_FLOOR_USD = 0.01
SESSION_BUDGET_USD = round(ADDITIONAL_CAP_USD - EMBEDDING_RESERVE_FLOOR_USD, 6)
EXPECTED_ANSWER_IDS = {
    "clar-323b50ff0748e6ea",
    "clar-9bbfd39d702b5748",
    "clar-cfe3a5c23ef78b56",
    "clar-afed73dfe80e95a5",
    "clar-ad69c1e5bea8c09c",
    "clar-80d62c766a0c9674",
    "clar-cc97f81c4a5bbb0d",
}
EXPECTED_ALLOWED_CLAUSES = {"2", "3", "4", "6", "13", "14", "19", "20"}
MAX_CITATION_RETRIEVAL_CHUNKS = 20
CHUNK_CONTEXT_OVERHEAD_TOKENS = 120


def _sha(payload: object) -> str:
    raw = payload if isinstance(payload, str) else json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _count_decisions(store: Any) -> int:
    path = getattr(getattr(store, "_dialect", None), "path", None)
    if not path:
        return 0
    with sqlite3.connect(path) as db:
        row = db.execute(
            "SELECT COUNT(*) FROM decisions WHERE run_id = ?", (RUN_ID,)
        ).fetchone()
    return int(row[0] or 0) if row else 0


def _settings() -> Settings:
    return Settings(
        reasoning_model="claude-sonnet-5-5",
        fast_model="claude-haiku-5-5",
        legal_model=LEGAL_MODEL,
        critic_model=CRITIC_MODEL,
        critic_provider=CRITIC_PROVIDER,
        dry_run_integrations=True,
        session_budget_usd=SESSION_BUDGET_USD,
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
        "max_retries": settings.max_retries,
        "max_critic_retries": settings.max_critic_retries,
        "max_tokens": settings.max_tokens,
        "log_json": settings.log_json,
        "vector_backend": settings.vector_backend.value,
        "embedding_provider": settings.embedding_provider.value,
        "resolved_embedding_provider": settings.resolved_embedding_provider.value,
        "embedding_model": settings.embedding_model,
        "embedding_dim": settings.embedding_dim,
        "rerank_provider": settings.rerank_provider.value,
    }


def _saved_answers() -> dict[str, dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for path in ANSWER_FILES:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("run_id") != RUN_ID:
            raise RuntimeError(f"{path.name} is for a different run")
        revision = payload.get("source_revision", payload.get("applies_to_working_revision"))
        if int(revision or 0) != 1:
            raise RuntimeError(f"{path.name} is not tied to working Revision 1")
        for item in payload.get("answers") or []:
            question_id = str(item.get("question_id") or "")
            if not question_id:
                raise RuntimeError(f"{path.name} contains an answer without a question id")
            if question_id in merged:
                raise RuntimeError(f"answer {question_id} is saved more than once")
            merged[question_id] = dict(item)
    if set(merged) != EXPECTED_ANSWER_IDS:
        raise RuntimeError(
            "saved answer ids do not match the seven expected answered questions: "
            + ", ".join(sorted(set(merged) ^ EXPECTED_ANSWER_IDS))
        )
    return merged


def _load_answers() -> list[ClarificationRequest]:
    saved = _saved_answers()
    store = ClarificationStore()
    try:
        requests = store.list_requests(RUN_ID)
    finally:
        store.close()
    if len(requests) != len(EXPECTED_ANSWER_IDS):
        raise RuntimeError(
            f"expected {len(EXPECTED_ANSWER_IDS)} clarification requests, found {len(requests)}"
        )
    by_id = {request.request_id: request for request in requests}
    if set(by_id) != EXPECTED_ANSWER_IDS:
        raise RuntimeError("stored clarification ids do not match the seven saved answers")
    for request in requests:
        if request.status != ANSWERED:
            raise RuntimeError(f"clarification {request.request_id} is {request.status}, not answered")
        if int(request.source_revision or 0) != 1:
            raise RuntimeError(f"clarification {request.request_id} is not tied to Revision 1")
    for question_id, item in saved.items():
        request = by_id[question_id]
        for field in ("location", "category", "question", "why", "answer"):
            if str(getattr(request, field)) != str(item[field]):
                raise RuntimeError(f"stored answer {question_id} differs from the saved {field}")
    return sorted(requests, key=lambda request: request.request_id)


def _verify_baseline(session: ScopingSession) -> dict[str, Any]:
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    if baseline.get("run_id") != RUN_ID or int(baseline.get("revision") or 0) != 1:
        raise RuntimeError("Revision 1 baseline is for another run or revision")
    store = session.settings.run_store
    row1 = store.get_revision(RUN_ID, 1)
    row2 = store.get_revision(RUN_ID, 2)
    if row1 is None:
        raise RuntimeError("Revision 1 is missing from the run store")
    if row2 is None or row2.status != "rejected":
        raise RuntimeError("Revision 2 is missing or is not the saved rejected candidate")
    if row1.status != "audited":
        raise RuntimeError(f"Revision 1 status is {row1.status!r}, expected 'audited'")
    state = dict(session.state)
    document = state.get("draft_sow") or {}
    audit = state.get("critique") or {}
    checks = {
        "stored_revision_1_document_sha256": _sha(row1.document),
        "stored_revision_1_audit_sha256": _sha(row1.audit_report),
        "restored_document_sha256": _sha(document),
        "restored_audit_sha256": _sha(audit),
        "revision_2_document_sha256": _sha(row2.document),
        "revision_2_audit_sha256": _sha(row2.audit_report),
        "revision_2_snapshot_sha256": str(row2.snapshot_hash),
        "revision_2_status": row2.status,
        "revision_2_reason": row2.reason,
        "revision_2_parent_number": int(row2.parent_number or 0),
        "revision_2_parent_digest": str(row2.parent_digest or ""),
        "revision_2_created_at": str(row2.created_at or ""),
    }
    if checks["stored_revision_1_document_sha256"] != baseline.get("document_sha256"):
        raise RuntimeError("stored Revision 1 document SHA-256 differs from the baseline")
    if checks["stored_revision_1_audit_sha256"] != baseline.get("audit_sha256"):
        raise RuntimeError("stored Revision 1 audit SHA-256 differs from the baseline")
    if checks["restored_document_sha256"] != baseline.get("document_sha256"):
        raise RuntimeError("restored document SHA-256 differs from the Revision 1 baseline")
    if checks["restored_audit_sha256"] != baseline.get("audit_sha256"):
        raise RuntimeError("restored audit SHA-256 differs from the Revision 1 baseline")
    if int(store.latest_revision_number(RUN_ID)) != 2:
        raise RuntimeError("the run store has revisions beyond the saved Revision 1 and rejected Revision 2")
    if int(session.working_revision_number) != 1:
        raise RuntimeError("the restored working revision is not Revision 1")
    return {
        **checks,
        "baseline_revision": int(baseline.get("revision") or 0),
        "latest_revision": 2,
        "working_revision": 1,
    }


def _verify_clients(session: ScopingSession) -> list[str]:
    errors: list[str] = []
    clients = (
        ("legal", session.nodes.client, LEGAL_PROVIDER),
        ("critic", session.nodes.critic_client, CRITIC_PROVIDER),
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


def _verify_embedding(pipeline: RagPipeline, settings: Settings) -> list[str]:
    errors: list[str] = []
    embedder = pipeline.embedder
    if getattr(embedder, "name", "") != EMBEDDING_MODEL:
        errors.append(
            f"embedding model resolves to {getattr(embedder, 'name', '')!r}, expected {EMBEDDING_MODEL!r}"
        )
    if getattr(embedder, "provider", "") != "openai":
        errors.append(
            f"embedding provider resolves to {getattr(embedder, 'provider', '')!r}, expected 'openai'"
        )
    if settings.resolved_embedding_provider.value != "openai":
        errors.append("embedding provider is not configured as openai")
    return errors


def _verify_plan(plan: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    ids = set(plan_answer_ids(plan))
    if ids != EXPECTED_ANSWER_IDS:
        errors.append("the change plan does not bind exactly the seven answered clarification ids")
    if set(plan.get("allowed_clauses") or []) != EXPECTED_ALLOWED_CLAUSES:
        errors.append(
            "the change plan allowed clauses are not the expected surface: "
            f"{plan.get('allowed_clauses')}"
        )
    if not {"1", "15", "22"}.issubset({str(item) for item in plan.get("forbidden_clauses") or []}):
        errors.append("the change plan does not forbid clauses 1, 15 and 22")
    if "payment_schedule[*].trigger" not in (plan.get("allowed_fields") or []):
        errors.append("the change plan does not authorise payment triggers only via allowed clauses")
    if "acceptance_process" not in (plan.get("allowed_fields") or []):
        errors.append("the change plan does not authorise the acceptance process")
    if [str(item) for item in plan.get("allowed_payment_trigger_clauses") or []] != ["3", "4", "6"]:
        errors.append("the change plan does not limit payment triggers to clauses 3, 4 and 6")
    return errors


def _schema_prompt_tokens(messages: list[Message], schema: type | None) -> int:
    prepared = list(messages)
    hint = schema_hint(schema)
    if hint:
        for index, message in enumerate(prepared):
            if message.role == "system":
                prepared[index] = system(str(message.content) + hint)
                break
    text = "\n".join(str(message.content) for message in prepared)
    return estimate_tokens(text) + 256


def _worst_case_call_cost(model: str, prompt_tokens: int, max_tokens: int) -> float:
    price = lookup(model)
    actual = price.cost(prompt_tokens, max_tokens)
    shadow = SHADOW_PRICE.cost(prompt_tokens, max_tokens)
    return round(max(actual, shadow), 6)


def estimate_targeted_cycle(
    *,
    settings: Settings,
    plan: dict[str, Any],
    document: dict[str, Any],
    evidence: str,
    jurisdiction: str,
    blueprint: dict[str, Any] | None,
    legal_model: str,
    critic_model: str,
    legal_max_tokens: int,
    critic_max_tokens: int,
    cap_usd: float,
    embedding_model: str,
    session_budget_usd: float,
) -> dict[str, Any]:
    """Conservative single-attempt estimate for one targeted Legal -> citation -> Critic cycle.

    The calculation mirrors the pre-call guard: estimated prompt tokens (chars/4 + 256) plus the full
    ``max_tokens`` output budget, priced at the greater of the model's book price and the shadow price.  It also
    reserves the worst-case growth in the document/evidence that the Legal and citation-repair calls could add,
    the retrieval blocks that citation repair can append (up to five clauses x four chunks), all 615 corpus
    chunks' embedding ingestion at 1.25x, query embeddings, and a fixed reserve floor.  Retries and truncation
    escalation are bounded by the session ledger's pre-call guard, not by this nominal one-attempt sum.
    """
    by_number = {str(clause.get("number")): clause for clause in document.get("clauses") or []}
    gaps = [
        {
            "number": number,
            "heading": str((by_number.get(number) or {}).get("heading") or ""),
            "body": str((by_number.get(number) or {}).get("body") or ""),
        }
        for number in ungrounded_clauses(document)
    ]
    legal_tokens = _schema_prompt_tokens(
        build_targeted_revision_messages(plan, document), RepairProposal
    )
    citation_tokens = _schema_prompt_tokens(
        build_citation_messages(document, gaps, evidence), CitationProposal
    )
    critic_tokens = _schema_prompt_tokens(
        build_critic_messages(
            document,
            evidence,
            jurisdiction,
            blueprint=blueprint,
            attempt=0,
            required_clauses=_required_clause_headings(jurisdiction),
        ),
        CritiqueReport,
    )

    payloads = build_payloads(settings)
    chunks = len(payloads)
    ingestion_tokens = sum(estimate_tokens(chunk.text) for _payload, chunk in payloads)
    max_chunk_tokens = max((estimate_tokens(chunk.text) for _payload, chunk in payloads), default=1)
    retrieval_extra_tokens = (
        MAX_CITATION_RETRIEVAL_CHUNKS * max_chunk_tokens
        + MAX_CITATION_RETRIEVAL_CHUNKS * CHUNK_CONTEXT_OVERHEAD_TOKENS
    )

    legal_cost = _worst_case_call_cost(legal_model, legal_tokens, legal_max_tokens)
    citation_cost = _worst_case_call_cost(
        legal_model,
        citation_tokens + legal_max_tokens + retrieval_extra_tokens,
        legal_max_tokens,
    )
    critic_cost = _worst_case_call_cost(
        critic_model,
        critic_tokens + (2 * legal_max_tokens) + retrieval_extra_tokens,
        critic_max_tokens,
    )
    llm_worst_case = round(legal_cost + citation_cost + critic_cost, 6)

    embedding_price = lookup(embedding_model, book=EMBEDDING_PRICE_BOOK)
    ingestion_estimate = round(embedding_price.cost(ingestion_tokens, 0), 6)
    retrieval_query_estimate = round(embedding_price.cost(retrieval_extra_tokens, 0), 6)
    embedding_reserve = round(
        max(
            EMBEDDING_RESERVE_FLOOR_USD,
            (ingestion_estimate * 1.25) + retrieval_query_estimate,
        ),
        6,
    )
    llm_ledger_budget = round(cap_usd - embedding_reserve, 6)
    total_estimate = round(llm_worst_case + embedding_reserve, 6)
    fits = bool(
        total_estimate <= cap_usd + 1e-9
        and llm_worst_case <= llm_ledger_budget + 1e-9
        and llm_ledger_budget <= session_budget_usd + 1e-9
    )
    return {
        "fits": fits,
        "cap_usd": cap_usd,
        "session_budget_usd": session_budget_usd,
        "llm_ledger_budget_usd": llm_ledger_budget,
        "llm_worst_case_usd": llm_worst_case,
        "total_estimate_usd": total_estimate,
        "retry_headroom_usd": round(llm_ledger_budget - llm_worst_case, 6),
        "legal": {
            "model": legal_model,
            "max_tokens": legal_max_tokens,
            "prompt_tokens": legal_tokens,
            "worst_case_usd": legal_cost,
        },
        "citation_repair": {
            "reserved": True,
            "model": legal_model,
            "max_tokens": legal_max_tokens,
            "prompt_tokens": citation_tokens + legal_max_tokens + retrieval_extra_tokens,
            "worst_case_usd": citation_cost,
            "growth_allowance_tokens": legal_max_tokens,
            "retrieval_extra_tokens": retrieval_extra_tokens,
        },
        "critic": {
            "model": critic_model,
            "max_tokens": critic_max_tokens,
            "prompt_tokens": critic_tokens + (2 * legal_max_tokens) + retrieval_extra_tokens,
            "worst_case_usd": critic_cost,
            "growth_allowance_tokens": 2 * legal_max_tokens,
            "retrieval_extra_tokens": retrieval_extra_tokens,
        },
        "embedding": {
            "model": embedding_model,
            "chunks": chunks,
            "ingestion_tokens_estimate": ingestion_tokens,
            "ingestion_estimate_usd": ingestion_estimate,
            "retrieval_query_estimate_usd": retrieval_query_estimate,
            "reserve_floor_usd": EMBEDDING_RESERVE_FLOOR_USD,
            "reserve_usd": embedding_reserve,
        },
        "assumptions": [
            "prompt tokens mirror the pre-call guard (estimate_tokens + 256) with the schema hint appended",
            "call cost mirrors the guard's max(book price, shadow price) at the full node max_tokens",
            "citation repair is reserved even though it is conditional; it is passed repair_citations=True",
            "Legal/citation output growth is bounded by the full legal max_tokens for the following prompts",
            "citation retrieval may append up to five clauses x four chunks",
            f"ingestion covers all {chunks} corpus chunks at 1.25x estimated tokens plus query embeddings",
            "retries and truncation escalation are enforced by the session ledger pre-call guard",
        ],
    }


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


class CallRecorder:
    """Record each provider call (schema, model, provider, usage) without storing prompts."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def install(self, session: ScopingSession) -> None:
        for label, client in (("legal", session.nodes.client), ("critic", session.nodes.critic_client)):
            original = client.complete

            def wrapped(messages, *args, _original=original, _label=label, **kwargs):
                schema = kwargs.get("schema")
                call = {
                    "client": _label,
                    "node": kwargs.get("node"),
                    "schema": getattr(schema, "__name__", str(schema) if schema else ""),
                    "model_requested": kwargs.get("model"),
                    "max_tokens": kwargs.get("max_tokens"),
                    "success": False,
                }
                started = time.perf_counter()
                try:
                    response = _original(messages, *args, **kwargs)
                except Exception as exc:
                    call["error"] = f"{type(exc).__name__}: {exc}"
                    call["duration_ms"] = round((time.perf_counter() - started) * 1000.0, 1)
                    self.calls.append(call)
                    raise
                call["success"] = True
                call["model"] = getattr(response, "model", "")
                call["provider"] = getattr(response, "provider", "")
                call["prompt_tokens"] = int(getattr(response, "prompt_tokens", 0) or 0)
                call["completion_tokens"] = int(getattr(response, "completion_tokens", 0) or 0)
                call["cost_usd"] = float(getattr(response, "cost_usd", 0.0) or 0.0)
                call["duration_ms"] = round((time.perf_counter() - started) * 1000.0, 1)
                self.calls.append(call)
                return response

            client.complete = wrapped  # type: ignore[method-assign]


class CitationRepairObserver:
    """Record the before/after grounding of the optional citation-repair call."""

    def __init__(self, session: ScopingSession, recorder: CallRecorder) -> None:
        self.session = session
        self.recorder = recorder
        self.records: list[dict[str, Any]] = []

    @staticmethod
    def _snapshot(sow: Any, evidence: str) -> dict[str, Any]:
        document = sow.model_dump(mode="json")
        return {
            "ungrounded": ungrounded_clauses(document),
            "evidence_blocks": len(parse_evidence(evidence)),
            "retrieved_evidence_ids": len(sow.retrieved_evidence_ids or []),
            "citations": sum(len(clause.citations or []) for clause in sow.clauses),
        }

    def install(self) -> None:
        original = self.session.nodes._repair_citations

        def observed(sow, evidence_text, jurisdiction, state):
            before = self._snapshot(sow, str(evidence_text))
            call_start = len(self.recorder.calls)
            try:
                repaired, repaired_evidence = original(
                    sow, evidence_text, jurisdiction, state
                )
            except Exception as exc:
                self.records.append(
                    {
                        "attempted": True,
                        "error": f"{type(exc).__name__}: {exc}",
                        "before": before,
                    }
                )
                raise
            after = self._snapshot(repaired, str(repaired_evidence))
            calls = self.recorder.calls[call_start:]
            self.records.append(
                {
                    "attempted": True,
                    "document_changed": repaired.model_dump(mode="json")
                    != sow.model_dump(mode="json"),
                    "evidence_changed": str(repaired_evidence) != str(evidence_text),
                    "returned_document_sha256": _sha(repaired.model_dump(mode="json")),
                    "citation_calls": sum(
                        1 for call in calls if call.get("schema") == "CitationProposal"
                    ),
                    "before": before,
                    "after": after,
                }
            )
            return repaired, repaired_evidence

        self.session.nodes._repair_citations = observed  # type: ignore[method-assign]


def _execute_cycle(
    session: ScopingSession, plan: dict[str, Any], store: Any
) -> dict[str, Any]:
    """Invoke the one authorised targeted revision and capture its events/calls."""
    before_latest = int(store.latest_revision_number(RUN_ID))
    events: list[dict[str, Any]] = []
    cycle_error = ""
    guard = BudgetCallGuard()
    guard.install(session)
    recorder = CallRecorder()
    recorder.install(session)
    citation_observer = CitationRepairObserver(session, recorder)
    citation_observer.install()
    try:
        for event in session.revise_targeted(
            plan,
            clarification_request_ids=plan_answer_ids(plan),
            repair_citations=True,
        ):
            events.append(event)
    except BudgetExceededError:
        # The runtime usually catches this and returns; the guard records it either way.
        pass
    except Exception as exc:
        cycle_error = f"{type(exc).__name__}: {exc}"
    latest = int(store.latest_revision_number(RUN_ID))
    row = store.get_revision(RUN_ID, latest) if latest > before_latest else None
    return {
        "before_latest": before_latest,
        "latest": latest,
        "row": row,
        "events": events,
        "error": cycle_error,
        "guard_blocked": guard.blocked,
        "calls": recorder.calls,
        "citation_repairs": citation_observer.records,
    }


def _event_line(event: dict[str, Any]) -> str:
    node = event.get("node") or event.get("stage") or "step"
    title = event.get("title") or ""
    status = event.get("status") or ""
    return f"  [{node}] {title} ({status})"


def _proposal_payload(events: list[dict[str, Any]]) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    for event in events:
        if event.get("node") == "revision" and isinstance(event.get("payload"), dict):
            payload = event["payload"]
    return payload


def _is_authorisation_reason(reason: str) -> bool:
    text = reason.casefold()
    return any(
        marker in text
        for marker in (
            "not authorised",
            "explicitly forbidden",
            "is locked",
            "not tied to an allowed clause",
            "not allowed",
            "without a matching stored customer answer",
        )
    )


def _proposal_stats(events: list[dict[str, Any]]) -> dict[str, Any]:
    payload = _proposal_payload(events)
    rejected = list(payload.get("rejected") or [])
    unauthorized = [
        item for item in rejected if _is_authorisation_reason(str(item.get("reason") or ""))
    ]
    return {
        "applied_edits": len(payload.get("applied") or []),
        "rejected_edits_before_application": len(rejected),
        "unauthorised_edits_rejected_before_application": len(unauthorized),
        "rejected": rejected,
        "applied": list(payload.get("applied") or []),
        "candidate_accepted_by_runtime": payload.get("candidate_accepted"),
    }


def _candidate_validation(
    store: Any, plan: dict[str, Any], row: RevisionRecord
) -> dict[str, Any]:
    parent = store.get_revision(RUN_ID, 1)
    if parent is None:
        return {"ok": False, "reasons": ["Revision 1 is unavailable for validation"]}
    validation = validate_targeted_changes(parent.document, row.document, plan)
    permitted = (
        len(validation.get("changed_clauses") or [])
        + len(validation.get("payment_trigger_changes") or [])
        + len(validation.get("changed_schedules") or [])
        + (
            1
            if not validation.get("acceptance_process_intact")
            and validation.get("acceptance_process_authorised")
            else 0
        )
    )
    return {
        "ok": bool(validation.get("ok")),
        "permitted_changes_count": permitted,
        "unauthorised_changes_count": len(validation.get("unauthorised_changes") or []),
        "changed_clauses": validation.get("changed_clauses") or [],
        "changed_non_commercial_clauses": validation.get("changed_non_commercial_clauses") or [],
        "payment_trigger_changes": validation.get("payment_trigger_changes") or [],
        "acceptance_process_intact": validation.get("acceptance_process_intact"),
        "acceptance_process_authorised": validation.get("acceptance_process_authorised"),
        "changed_schedules": validation.get("changed_schedules") or [],
        "total_value_intact": validation.get("total_value_intact"),
        "currency_intact": validation.get("currency_intact"),
        "unauthorised_changes": validation.get("unauthorised_changes") or [],
        "reasons": validation.get("reasons") or [],
    }


def _provenance_errors(
    cost: Any,
    recorder_calls: list[dict[str, Any]],
    *,
    require_critic: bool,
) -> tuple[list[str], dict[str, list[str]]]:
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
            if node == "critic" and not require_critic:
                continue
            errors.append(f"no {node} model call recorded")
        else:
            unexpected = sorted(name for name in node_models if name != expected_model)
            if unexpected:
                errors.append(f"unexpected {node} model(s): {unexpected} (expected {expected_model})")
        if not node_providers:
            if node == "critic" and not require_critic:
                continue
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

    expected_schemas = {
        "RepairProposal": (LEGAL_MODEL, LEGAL_PROVIDER),
        "CitationProposal": (LEGAL_MODEL, LEGAL_PROVIDER),
        "CritiqueReport": (CRITIC_MODEL, CRITIC_PROVIDER),
    }
    for call in recorder_calls:
        if not call.get("success"):
            continue
        schema = call.get("schema")
        expected = expected_schemas.get(schema)
        if expected is None:
            errors.append(f"unexpected successful LLM schema call: {schema}")
            continue
        if call.get("model") != expected[0] or call.get("provider") != expected[1]:
            errors.append(
                f"{schema} used {call.get('model')!r}/{call.get('provider')!r}, "
                f"expected {expected[0]!r}/{expected[1]!r}"
            )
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
    embedder = pipeline.embedder
    if getattr(embedder, "name", "") != EMBEDDING_MODEL or getattr(embedder, "provider", "") != "openai":
        raise RuntimeError(
            "retrieval fell back to an offline embedder: "
            f"name={getattr(embedder, 'name', '')!r}, provider={getattr(embedder, 'provider', '')!r}"
        )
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
        "embedding_provider": getattr(pipeline.embedder, "provider", ""),
        "ingestion_cost_usd": float(ingestion.cost_usd),
        "ingestion_tokens": int(ingestion.prompt_tokens),
    }


def _write_report(report: dict[str, Any], path: pathlib.Path) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")
    tmp.replace(path)


def _print_summary(report: dict[str, Any]) -> None:
    print(
        "PHASE56_SUMMARY "
        + json.dumps(
            {
                "stop_reason": report["stop_reason"],
                "candidate_revision": report["candidate_revision"],
                "candidate_status": report["candidate_status"],
                "final_working_revision": report["final_working_revision"],
                "audit_passed": report.get("audit", {}).get("passed"),
                "findings": report.get("audit", {}).get("findings_count"),
                "grounding_ratio": report.get("audit", {}).get("grounding_ratio"),
                "quality_score": report.get("audit", {}).get("quality_score"),
                "total_additional_cost_usd": report["total_additional_cost_usd"],
                "remaining_budget_usd": report["remaining_budget_usd"],
                "new_open_clarifications": report["new_open_clarifications"],
                "blockers": report["blockers"],
            },
            default=str,
        )
    )


def _base_report() -> dict[str, Any]:
    return {
        "run_id": RUN_ID,
        "phase": "5.6B",
        "generated_at": datetime.now(UTC).isoformat(),
        "authorisation": {
            "additional_cap_usd": ADDITIONAL_CAP_USD,
            "embedding_reserve_floor_usd": EMBEDDING_RESERVE_FLOOR_USD,
            "max_targeted_cycles": 1,
            "max_repair_cycles": 0,
            "fresh_full_audits": 1,
            "dry_run_integrations": True,
            "external_writes": 0,
            "approval_publication_tools": "not called",
            "full_regeneration": False,
            "models": {
                "legal": LEGAL_MODEL,
                "legal_provider": LEGAL_PROVIDER,
                "critic": CRITIC_MODEL,
                "critic_provider": CRITIC_PROVIDER,
                "embedding": EMBEDDING_MODEL,
            },
        },
        "settings": {},
        "baseline": {},
        "answered_clarification_ids": [],
        "plan": {},
        "estimate": {},
        "retrieval": {},
        "cycle": {},
        "audit": {},
        "models_by_node": {},
        "providers_by_node": {},
        "offline_or_mock_nodes": {},
        "provenance_errors": [],
        "llm_calls": [],
        "cost": {},
        "total_additional_cost_usd": 0.0,
        "remaining_budget_usd": ADDITIONAL_CAP_USD,
        "stop_reason": "in_progress",
        "blockers": [],
        "new_open_clarifications": [],
        "final_working_revision": 1,
        "candidate_revision": None,
        "candidate_status": None,
        "revision_2_unchanged": None,
        "revision_1_unchanged": None,
        "operations_before": 0,
        "operations_after": 0,
        "decisions_before": 0,
        "decisions_after": 0,
    }


def _cost_summary(
    session: ScopingSession, *, include_ingestion: bool
) -> dict[str, Any]:
    report = session.cost_report()
    ingestion = tracker.get_ledger("ingestion").report()
    llm_cost = float(report.cost_usd)
    embedding_cost = float(ingestion.cost_usd) if include_ingestion else 0.0
    total = round(llm_cost + embedding_cost, 6)
    return {
        "llm": {
            "calls": report.calls,
            "prompt_tokens": report.prompt_tokens,
            "completion_tokens": report.completion_tokens,
            "total_tokens": report.total_tokens,
            "cost_usd": llm_cost,
            "budget_usd": report.budget_usd,
            "models_by_node": report.models_by_node,
            "providers_by_node": report.providers_by_node,
        },
        "embeddings": {
            "calls": ingestion.calls,
            "prompt_tokens": ingestion.prompt_tokens,
            "total_tokens": ingestion.total_tokens,
            "cost_usd": embedding_cost,
        },
        "total_additional_cost_usd": total,
        "remaining_budget_usd": round(ADDITIONAL_CAP_USD - total, 6),
    }


def _live_summary(
    *,
    session: ScopingSession,
    store: Any,
    plan: dict[str, Any],
    answers: list[ClarificationRequest],
    baseline: dict[str, Any],
    estimate: dict[str, Any],
    retrieval: dict[str, Any],
    cycle: dict[str, Any],
    plan_summary: dict[str, Any],
    operations_before: int,
    decisions_before: int,
    run_recorded_cost: float,
) -> dict[str, Any]:
    row: RevisionRecord | None = cycle["row"]
    audit = dict(row.audit_report or {}) if row is not None else {}
    findings = list(audit.get("findings") or [])
    proposal = _proposal_stats(cycle["events"])
    validation = _candidate_validation(store, plan, row) if row is not None else {}
    cost = _cost_summary(session, include_ingestion=True)
    require_critic = row is not None
    provenance_errors, offline_mock = _provenance_errors(
        session.cost_report(), cycle["calls"], require_critic=require_critic
    )
    citation_records = cycle["citation_repairs"]
    citation_calls = [
        call for call in cycle["calls"] if call.get("schema") == "CitationProposal"
    ]
    citation_document_changed = any(
        record.get("document_changed") for record in citation_records
    )
    citation_summary = {
        "attempted": bool(citation_records),
        "records": citation_records,
        "model_calls": len(citation_calls),
        "document_changed": citation_document_changed,
        "evidence_changed": any(record.get("evidence_changed") for record in citation_records),
        "repair_retained": (
            (citation_records[-1].get("returned_document_sha256") == _sha(row.document))
            if citation_document_changed and citation_records and row is not None
            else None
        ),
    }
    state = dict(session.state)
    operations_after = len(store.list_operations(RUN_ID))
    decisions_after = _count_decisions(store)
    new_open = _open_questions()
    return {
        "candidate_revision": row.number if row is not None else None,
        "candidate_status": row.status if row is not None else None,
        "candidate_parent_number": row.parent_number if row is not None else None,
        "candidate_parent_digest": row.parent_digest if row is not None else None,
        "candidate_snapshot_hash": row.snapshot_hash if row is not None else None,
        "final_working_revision": int(session.working_revision_number),
        "audit": {
            "available": bool(audit),
            "passed": bool(audit.get("passed")) if audit else None,
            "findings": findings,
            "findings_count": len(findings),
            "grounding_ratio": audit.get("grounding_ratio"),
            "quality_score": audit.get("quality_score"),
            "hallucination_score": audit.get("hallucination_score"),
            "summary": audit.get("summary"),
            "degraded": audit.get("degraded"),
        },
        "proposal": proposal,
        "validation": validation,
        "citation_repair": citation_summary,
        "llm_calls": cycle["calls"],
        "models_by_node": session.cost_report().models_by_node,
        "providers_by_node": session.cost_report().providers_by_node,
        "offline_or_mock_nodes": offline_mock,
        "provenance_errors": provenance_errors,
        "cost": cost,
        "total_additional_cost_usd": cost["total_additional_cost_usd"],
        "remaining_budget_usd": cost["remaining_budget_usd"],
        "new_open_clarifications": new_open,
        "operations_before": operations_before,
        "operations_after": operations_after,
        "decisions_before": decisions_before,
        "decisions_after": decisions_after,
        "revision_1_unchanged": _revision_hash(store, 1, baseline, 1),
        "revision_2_unchanged": _revision_hash(store, 2, baseline, 2),
        "baseline": baseline,
        "answered_clarification_ids": sorted(request.request_id for request in answers),
        "plan": plan_summary,
        "estimate": estimate,
        "retrieval": retrieval,
        "state_evidence_chars": len(str(state.get("evidence") or "")),
        "run_recorded_cost_usd": run_recorded_cost,
    }


def _revision_hash(
    store: Any, number: int, baseline: dict[str, Any], baseline_number: int
) -> bool:
    row = store.get_revision(RUN_ID, number)
    if row is None:
        return False
    if number == 1:
        return (
            _sha(row.document) == baseline.get("stored_revision_1_document_sha256")
            and _sha(row.audit_report) == baseline.get("stored_revision_1_audit_sha256")
        )
    if number == 2:
        return (
            _sha(row.document) == baseline.get("revision_2_document_sha256")
            and _sha(row.audit_report) == baseline.get("revision_2_audit_sha256")
            and str(row.snapshot_hash) == baseline.get("revision_2_snapshot_sha256")
            and row.status == baseline.get("revision_2_status")
            and row.reason == baseline.get("revision_2_reason")
            and int(row.parent_number or 0) == baseline.get("revision_2_parent_number")
            and str(row.parent_digest or "") == baseline.get("revision_2_parent_digest")
            and str(row.created_at or "") == baseline.get("revision_2_created_at")
        )
    return False


def _plan_summary(plan: dict[str, Any]) -> dict[str, Any]:
    return {
        "plan_id": plan.get("plan_id"),
        "working_revision": plan.get("working_revision"),
        "run_id": plan.get("run_id"),
        "answers": len(plan.get("answers") or []),
        "answered_request_ids": sorted(plan.get("answered_request_ids") or []),
        "authorised_finding_ids": plan.get("authorised_finding_ids") or [],
        "excluded_finding_ids": plan.get("excluded_finding_ids") or [],
        "allowed_clauses": plan.get("allowed_clauses") or [],
        "allowed_fields": plan.get("allowed_fields") or [],
        "allowed_payment_trigger_clauses": plan.get("allowed_payment_trigger_clauses") or [],
        "allowed_payment_trigger_indices": plan.get("allowed_payment_trigger_indices") or [],
        "forbidden_clauses": plan.get("forbidden_clauses") or [],
        "changes_count": len(plan.get("changes") or []),
    }


def _resolve_stop_reason(
    *,
    cycle: dict[str, Any],
    row: RevisionRecord | None,
    audit: dict[str, Any],
    provenance_errors: list[str],
    blockers: list[str],
) -> str:
    if cycle.get("guard_blocked") is not None:
        return "budget_precheck_blocked"
    if cycle.get("error"):
        return "cycle_error"
    if row is None:
        return "no_candidate_revision"
    if provenance_errors:
        return "model_provenance_failure"
    if row.number != 3:
        return "unexpected_candidate_revision"
    passed = bool(audit.get("passed"))
    if passed and row.status == "accepted":
        return "audit_passed_candidate_accepted"
    if passed and row.status != "accepted":
        return "audit_passed_candidate_rejected"
    if not passed and row.status == "rejected":
        return "audit_failed_candidate_rejected"
    if not passed:
        return "audit_failed"
    return "completed"


def _preflight(
    args: argparse.Namespace,
) -> tuple[int, ScopingSession | None, dict[str, Any], dict[str, Any]]:
    """Shared live/check preflight. Returns (exit_code, session, report, extra)."""
    report = _base_report()
    session: ScopingSession | None = None
    exit_code = 0
    extra: dict[str, Any] = {}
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
        report["run_recorded_cost_usd"] = float(run.cost_usd or 0.0)
        ledger = tracker.get_ledger(SESSION_ID)
        ledger.budget_usd = SESSION_BUDGET_USD
        operations_before = len(store.list_operations(RUN_ID))
        decisions_before = _count_decisions(store)
        report["operations_before"] = operations_before
        report["decisions_before"] = decisions_before

        answers = _load_answers()
        report["answered_clarification_ids"] = sorted(request.request_id for request in answers)

        pipeline = RagPipeline(settings)
        session = ScopingSession.restore(
            RUN_ID, settings=settings, pipeline=pipeline, session_id=SESSION_ID
        )
        baseline = _verify_baseline(session)
        report["baseline"] = baseline
        preflight_errors = [
            *_verify_clients(session),
            *_verify_embedding(pipeline, settings),
        ]
        if preflight_errors:
            raise RuntimeError("; ".join(preflight_errors))

        state = dict(session.state)
        plan = build_change_plan_for_run(
            RUN_ID,
            working_revision=1,
            run_store=store,
            parent_document=state.get("draft_sow") or {},
            audit=state.get("critique") or {},
        )
        plan_errors = _verify_plan(plan)
        if plan_errors:
            raise RuntimeError("; ".join(plan_errors))
        report["plan"] = _plan_summary(plan)

        estimate = estimate_targeted_cycle(
            settings=settings,
            plan=plan,
            document=state.get("draft_sow") or {},
            evidence=str(state.get("evidence") or ""),
            jurisdiction=str(state.get("jurisdiction") or "EU"),
            blueprint=state.get("blueprint"),
            legal_model=LEGAL_MODEL,
            critic_model=CRITIC_MODEL,
            legal_max_tokens=session.nodes.router.max_tokens_for("legal"),
            critic_max_tokens=session.nodes.router.max_tokens_for("critic"),
            cap_usd=ADDITIONAL_CAP_USD,
            embedding_model=EMBEDDING_MODEL,
            session_budget_usd=SESSION_BUDGET_USD,
        )
        report["estimate"] = estimate
        ledger.budget_usd = estimate["llm_ledger_budget_usd"]
        if not estimate["fits"]:
            raise RuntimeError(
                "preflight budget estimate cannot fit inside "
                f"${ADDITIONAL_CAP_USD:.2f}: total ${estimate['total_estimate_usd']:.6f} "
                f"(LLM ${estimate['llm_worst_case_usd']:.6f} + embedding reserve "
                f"${estimate['embedding']['reserve_usd']:.6f})"
            )
        extra = {
            "settings": settings,
            "store": store,
            "plan": plan,
            "answers": answers,
            "baseline": baseline,
            "estimate": estimate,
            "pipeline": pipeline,
            "operations_before": operations_before,
            "decisions_before": decisions_before,
            "run_recorded_cost": float(run.cost_usd or 0.0),
            "ledger": ledger,
        }
        if args.check:
            print(
                "CHECK OK: Revision 1 baseline, rejected Revision 2, seven answered clarifications, "
                "dry-run clients and budget estimate."
            )
            print(
                f"  baseline revision 1 document={baseline['stored_revision_1_document_sha256'][:16]} "
                f"audit={baseline['stored_revision_1_audit_sha256'][:16]}"
            )
            print(
                f"  revision 2 unchanged fingerprint document={baseline['revision_2_document_sha256'][:16]} "
                f"audit={baseline['revision_2_audit_sha256'][:16]} status={baseline['revision_2_status']}"
            )
            print(
                f"  resolved providers: reasoning={settings.resolved_llm_provider.value} "
                f"critic={settings.resolved_critic_provider.value} "
                f"embedding={settings.resolved_embedding_provider.value}"
            )
            print(
                f"  ledger budget=${estimate['llm_ledger_budget_usd']:.6f}, "
                f"current spend=${session.cost_report().cost_usd:.6f}"
            )
            print(
                "  estimate: "
                f"legal=${estimate['legal']['worst_case_usd']:.6f} "
                f"citation=${estimate['citation_repair']['worst_case_usd']:.6f} "
                f"critic=${estimate['critic']['worst_case_usd']:.6f} "
                f"embedding reserve=${estimate['embedding']['reserve_usd']:.6f} "
                f"total=${estimate['total_estimate_usd']:.6f} cap=${ADDITIONAL_CAP_USD:.2f}"
            )
            return 0, session, report, extra
    except Exception as exc:
        report["blockers"].append(f"{type(exc).__name__}: {exc}")
        report["stop_reason"] = "preflight_or_restore_failed"
        print(f"STOP: {type(exc).__name__}: {exc}")
        exit_code = 2
    return exit_code, session, report, extra


def _run_live(args: argparse.Namespace) -> int:
    if not args.check and OUT.exists():
        print(f"Refusing to run: {OUT.relative_to(ROOT)} already exists (one authorised attempt).")
        return 2
    exit_code, session, report, extra = _preflight(args)
    if args.check:
        return exit_code
    if exit_code != 0 or session is None:
        report["finished_at"] = datetime.now(UTC).isoformat()
        _write_report(report, OUT)
        _print_summary(report)
        return exit_code if exit_code != 0 else 2
    try:
        settings = extra["settings"]
        store = extra["store"]
        plan = extra["plan"]
        ledger = extra["ledger"]
        estimate = extra["estimate"]
        assert isinstance(settings, Settings)
        assert isinstance(ledger, object)
        report["retrieval"] = _retrieval_ready(extra["pipeline"])
        actual_ingestion = float(report["retrieval"]["ingestion_cost_usd"])
        reserved = max(estimate["embedding"]["reserve_usd"], actual_ingestion)
        final_llm_budget = round(ADDITIONAL_CAP_USD - reserved, 6)
        ledger.budget_usd = final_llm_budget
        report["estimate"]["post_ingestion_llm_ledger_budget_usd"] = final_llm_budget
        print(
            f"retrieval ready: backend={report['retrieval']['backend']} "
            f"chunks={report['retrieval']['chunks']} embedder={report['retrieval']['embedder']} "
            f"dim={report['retrieval']['embedding_dim']} ingestion=${actual_ingestion:.6f}"
        )
        cycle = _execute_cycle(session, plan, store)
        report["cycle"] = {
            "before_latest": cycle["before_latest"],
            "latest": cycle["latest"],
            "events_seen": len(cycle["events"]),
            "error": cycle["error"],
            "guard_blocked": (
                {
                    "spent_usd": cycle["guard_blocked"].spent,
                    "budget_usd": cycle["guard_blocked"].budget,
                    "error": str(cycle["guard_blocked"]),
                }
                if cycle["guard_blocked"] is not None
                else None
            ),
        }
        row = cycle["row"]
        audit = dict(row.audit_report or {}) if row is not None else {}
        summary = _live_summary(
            session=session,
            store=store,
            plan=plan,
            answers=extra["answers"],
            baseline=extra["baseline"],
            estimate=estimate,
            retrieval=report["retrieval"],
            cycle=cycle,
            plan_summary=report["plan"],
            operations_before=extra["operations_before"],
            decisions_before=extra["decisions_before"],
            run_recorded_cost=extra["run_recorded_cost"],
        )
        report.update(
            {
                "candidate_revision": summary["candidate_revision"],
                "candidate_status": summary["candidate_status"],
                "audit": summary["audit"],
                "proposal": summary["proposal"],
                "validation": summary["validation"],
                "citation_repair": summary["citation_repair"],
                "llm_calls": summary["llm_calls"],
                "models_by_node": summary["models_by_node"],
                "providers_by_node": summary["providers_by_node"],
                "offline_or_mock_nodes": summary["offline_or_mock_nodes"],
                "provenance_errors": summary["provenance_errors"],
                "cost": summary["cost"],
                "total_additional_cost_usd": summary["total_additional_cost_usd"],
                "remaining_budget_usd": summary["remaining_budget_usd"],
                "new_open_clarifications": summary["new_open_clarifications"],
                "operations_after": summary["operations_after"],
                "decisions_after": summary["decisions_after"],
                "revision_1_unchanged": summary["revision_1_unchanged"],
                "revision_2_unchanged": summary["revision_2_unchanged"],
                "final_working_revision": summary["final_working_revision"],
            }
        )
        # The common candidate summary is kept in a compact top-level block as well.
        report["settings"] = _settings_report(settings)
        report["retrieval"]["ingestion_cost_usd"] = actual_ingestion
        report["llm_ledger_budget_usd"] = final_llm_budget
        blockers = report["blockers"]
        if summary["provenance_errors"]:
            blockers.extend(summary["provenance_errors"])
        external_write = (
            summary["operations_after"] != extra["operations_before"]
            or summary["decisions_after"] != extra["decisions_before"]
        )
        if external_write:
            blockers.append(
                "external write or approval detected: "
                f"operations {extra['operations_before']}->{summary['operations_after']}, "
                f"decisions {extra['decisions_before']}->{summary['decisions_after']}"
            )
        if summary["revision_2_unchanged"] is False:
            blockers.append("saved rejected Revision 2 changed during the continuation")
        if summary["revision_1_unchanged"] is False:
            blockers.append("Revision 1 changed during the continuation")
        report["stop_reason"] = _resolve_stop_reason(
            cycle=cycle,
            row=row,
            audit=audit,
            provenance_errors=summary["provenance_errors"],
            blockers=blockers,
        )
        if external_write:
            report["stop_reason"] = "external_side_effect_detected"
        elif summary["revision_2_unchanged"] is False:
            report["stop_reason"] = "revision_2_changed"
        elif summary["revision_1_unchanged"] is False:
            report["stop_reason"] = "revision_1_changed"
        elif summary["new_open_clarifications"]:
            report["stop_reason"] = "new_open_clarification_question"
        exit_code = 0 if report["stop_reason"] in (
            "audit_passed_candidate_accepted",
            "audit_passed_candidate_rejected",
            "audit_failed_candidate_rejected",
            "new_open_clarification_question",
            "audit_failed",
        ) else 2
        if report["stop_reason"] == "budget_precheck_blocked":
            report["blockers"].append("budget pre-call guard blocked a provider call")
            exit_code = 2
        if report["stop_reason"] == "cycle_error":
            report["blockers"].append(f"targeted cycle failed: {cycle['error']}")
            exit_code = 2
        if report["stop_reason"] == "no_candidate_revision":
            report["blockers"].append("the targeted cycle produced no candidate revision")
            exit_code = 2
        print(
            f"cycle result: revision={summary['candidate_revision']} "
            f"status={summary['candidate_status']} audit_passed={summary['audit']['passed']} "
            f"findings={summary['audit']['findings_count']} grounding={summary['audit']['grounding_ratio']} "
            f"score={summary['audit']['quality_score']} "
            f"cost=${summary['total_additional_cost_usd']:.6f} "
            f"remaining=${summary['remaining_budget_usd']:.6f}"
        )
    except Exception as exc:
        report["blockers"].append(f"{type(exc).__name__}: {exc}")
        report["stop_reason"] = "live_cycle_failed"
        print(f"STOP: {type(exc).__name__}: {exc}")
        exit_code = 2
    finally:
        try:
            if session is not None:
                report["final_working_revision"] = int(session.working_revision_number)
                cost = _cost_summary(session, include_ingestion=True)
                report["cost"] = report.get("cost") or cost
                report["total_additional_cost_usd"] = report.get("total_additional_cost_usd") or cost[
                    "total_additional_cost_usd"
                ]
                report["remaining_budget_usd"] = report.get("remaining_budget_usd") or cost[
                    "remaining_budget_usd"
                ]
                report.setdefault("models_by_node", cost["llm"]["models_by_node"])
                report.setdefault("providers_by_node", cost["llm"]["providers_by_node"])
        except Exception as exc:
            report["blockers"].append(f"final cost report failed: {type(exc).__name__}: {exc}")
        report["finished_at"] = datetime.now(UTC).isoformat()
        if not args.check:
            _write_report(report, OUT)
            _print_summary(report)
    return exit_code


def _copy_run_stores(target: pathlib.Path) -> RunStore:
    real_store = RunStore.from_url(f"sqlite:///{ROOT / 'data' / 'runs.db'}")
    run = real_store.get_run(RUN_ID)
    rev1 = real_store.get_revision(RUN_ID, 1)
    rev2 = real_store.get_revision(RUN_ID, 2)
    if run is None or rev1 is None or rev2 is None:
        raise RuntimeError("saved run/revisions are missing for the mock dry-run")
    store = RunStore.from_url(f"sqlite:///{target / 'runs.db'}")
    store.save_run(replace(run), touch=False)
    store.save_revision(replace(rev1))
    store.save_revision(replace(rev2))
    return store


def _mock_state(store: RunStore) -> dict[str, Any]:
    rev1 = store.get_revision(RUN_ID, 1)
    if rev1 is None:
        raise RuntimeError("Revision 1 is missing for the mock dry-run")
    return {
        "session_id": "phase56b-mock",
        "run_id": RUN_ID,
        "draft_sow": rev1.document,
        "critique": rev1.audit_report,
        "evidence": "Mock evidence block for the offline dry-run. id=mock-evidence-1",
        "jurisdiction": "EU",
        "blueprint": {},
        "stage": "legal",
        "status": "awaiting_approval",
        "publication_mode": "dry_run",
        "approved": False,
        "events": [],
        "critique_attempts": 0,
        "tool_calls": [],
        "clarification_answers": [],
        "pending_questions": [],
        "cost": {},
    }


def _mock_edit(plan: dict[str, Any], document: dict[str, Any]) -> dict[str, Any]:
    finding_id = (plan.get("authorised_finding_ids") or [None])[0]
    for number in plan.get("allowed_clauses") or []:
        clause = next(
            (item for item in document.get("clauses") or [] if str(item.get("number")) == str(number)),
            None,
        )
        if clause is None or clause.get("locked") or not clause.get("body"):
            continue
        for change in plan.get("changes") or []:
            if change.get("finding_id") and str(number) in (change.get("allowed_clauses") or []):
                finding_id = change.get("finding_id")
                break
        original = str(clause.get("body"))
        return {
            "finding_id": str(finding_id or "F-1"),
            "target_clause_id": str(number),
            "original_text": original,
            "required_correction": "Apply the authorised clarification as a targeted text replacement.",
            "proposed_replacement": original + "\n\n[Phase 5.6B mock targeted edit. Do not use.]",
            "supporting_evidence": "Mock dry-run only; based on a stored customer answer.",
        }
    raise RuntimeError("the change plan has no editable allowed clause for the mock dry-run")


class _Response:
    def __init__(self, parsed: Any, *, model: str = "mock", provider: str = "mock") -> None:
        self.parsed = parsed
        self.model = model
        self.provider = provider
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.total_tokens = 0
        self.cost_usd = 0.0


def _install_mock_clients(session: ScopingSession, plan: dict[str, Any]) -> None:
    document = dict(session.state).get("draft_sow") or {}
    edit = _mock_edit(plan, document)

    def legal_complete(messages, *args, **kwargs):
        schema = kwargs.get("schema")
        if schema is RepairProposal:
            return _Response(RepairProposal(edits=[edit]))
        if schema is CitationProposal:
            return _Response(CitationProposal(edits=[]))
        raise AssertionError(f"unexpected legal schema {schema}")

    session.nodes.client.complete = legal_complete  # type: ignore[method-assign]

    def fresh_pass(_state):
        return {
            "critique": {
                "passed": True,
                "quality_score": 1.0,
                "grounding_ratio": 1.0,
                "hallucination_score": 0.0,
                "summary": "Mock dry-run fresh audit: PASS.",
                "findings": [],
                "degraded": False,
            },
            "events": [],
        }

    session.nodes.critic = fresh_pass  # type: ignore[method-assign]


def _run_mock() -> int:
    from sowsprint.export import bundle as export_bundle
    from sowsprint.rag import ingest as rag_ingest

    target = pathlib.Path(tempfile.mkdtemp(prefix="phase56-mock-"))
    # Keep the offline dry-run away from the real artifact tree and BM25 cache.
    export_bundle.ARTIFACT_DIR = target / "artifacts"
    rag_ingest.BM25_STATS_PATH = target / "bm25_stats.json"
    clar_path = target / "clarifications.db"
    shutil.copy2(ROOT / "data" / "clarifications.db", clar_path)
    os.environ["SOWSPRINT_CLARIFICATION_DB"] = str(clar_path)
    settings = _settings().model_copy(
        update={
            "state_store_url": f"sqlite:///{target / 'runs.db'}",
            "checkpoint_url": "memory://",
            "embedding_provider": EmbeddingProvider.HASH,
            "vector_backend": VectorBackend.MEMORY,
            "llm_provider": LLMProvider.MOCK,
        }
    )
    configure_logging(settings.log_level, settings.log_json)
    store = _copy_run_stores(target)
    pipeline = RagPipeline(settings)
    session = ScopingSession(
        "phase56b-mock", run_id=RUN_ID, settings=settings, pipeline=pipeline
    )
    state = _mock_state(store)
    session.graph.update_state(session._config, state)
    answers = _load_answers()
    baseline = _verify_baseline(session)
    plan = build_change_plan_for_run(
        RUN_ID,
        working_revision=1,
        run_store=store,
        parent_document=state["draft_sow"],
        audit=state["critique"],
    )
    plan_errors = _verify_plan(plan)
    if plan_errors:
        raise RuntimeError("; ".join(plan_errors))
    estimate = estimate_targeted_cycle(
        settings=settings,
        plan=plan,
        document=state["draft_sow"],
        evidence=str(state.get("evidence") or ""),
        jurisdiction="EU",
        blueprint={},
        legal_model=LEGAL_MODEL,
        critic_model=CRITIC_MODEL,
        legal_max_tokens=session.nodes.router.max_tokens_for("legal"),
        critic_max_tokens=session.nodes.router.max_tokens_for("critic"),
        cap_usd=ADDITIONAL_CAP_USD,
        embedding_model=EMBEDDING_MODEL,
        session_budget_usd=SESSION_BUDGET_USD,
    )
    if not estimate["fits"]:
        raise RuntimeError(f"mock estimate does not fit: {estimate['total_estimate_usd']}")
    ledger = tracker.get_ledger("phase56b-mock")
    ledger.budget_usd = estimate["llm_ledger_budget_usd"]
    _install_mock_clients(session, plan)
    cycle = _execute_cycle(session, plan, store)
    row = cycle["row"]
    summary = _live_summary(
        session=session,
        store=store,
        plan=plan,
        answers=answers,
        baseline=baseline,
        estimate=estimate,
        retrieval={
            "backend": "mock-memory",
            "chunks": 0,
            "embedder": "hash-embedding",
            "embedding_dim": settings.embedding_dim,
            "ingestion_cost_usd": 0.0,
        },
        cycle=cycle,
        plan_summary=_plan_summary(plan),
        operations_before=0,
        decisions_before=0,
        run_recorded_cost=0.0,
    )
    report = _base_report()
    report.update(
        {
            "mock": True,
            "settings": _settings_report(settings),
            "baseline": baseline,
            "plan": _plan_summary(plan),
            "estimate": estimate,
            "retrieval": summary["retrieval"],
            "candidate_revision": summary["candidate_revision"],
            "candidate_status": summary["candidate_status"],
            "audit": summary["audit"],
            "proposal": summary["proposal"],
            "validation": summary["validation"],
            "citation_repair": summary["citation_repair"],
            "llm_calls": summary["llm_calls"],
            "models_by_node": summary["models_by_node"],
            "providers_by_node": summary["providers_by_node"],
            "provenance_errors": summary["provenance_errors"],
            "cost": summary["cost"],
            "total_additional_cost_usd": summary["total_additional_cost_usd"],
            "remaining_budget_usd": summary["remaining_budget_usd"],
            "new_open_clarifications": summary["new_open_clarifications"],
            "final_working_revision": summary["final_working_revision"],
            "revision_1_unchanged": summary["revision_1_unchanged"],
            "revision_2_unchanged": summary["revision_2_unchanged"],
            "answered_clarification_ids": summary["answered_clarification_ids"],
            "stop_reason": "mock_dry_run_complete"
            if row is not None
            else "mock_dry_run_no_candidate",
        }
    )
    _write_report(report, MOCK_OUT)
    print(
        f"MOCK DRY-RUN COMPLETE: candidate revision={summary['candidate_revision']} "
        f"status={summary['candidate_status']} audit_passed={summary['audit']['passed']} "
        f"working_revision={summary['final_working_revision']} report={MOCK_OUT}"
    )
    return 0 if row is not None else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="run the no-model-call preflight and exit")
    parser.add_argument(
        "--mock",
        action="store_true",
        help="run an offline mock dry-run against a temporary run/clarification store",
    )
    args = parser.parse_args(argv)
    if args.mock:
        return _run_mock()
    return _run_live(args)


if __name__ == "__main__":
    raise SystemExit(main())
