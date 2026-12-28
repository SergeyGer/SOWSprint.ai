"""LangGraph node implementations.

Each node is a thin, side-effect-scoped function ``GraphState -> partial update``. All
the interesting behaviour lives in the agent modules; the nodes own *orchestration*
only: they call an agent, validate the result, record a telemetry event, and decide
what the state should look like afterwards.

Two design decisions are worth calling out:

**Analysis is separated from interruption.** ``clarify`` and ``approval`` are the only
nodes that call :func:`~langgraph.types.interrupt`, and neither performs any work
before interrupting. LangGraph re-executes a node from the top when it resumes, so any
LLM call placed before an ``interrupt`` would be billed twice. Splitting ``triage``
(analyse) from ``clarify`` (ask) is what makes the human-in-the-loop cycle
cost-correct rather than merely functional.

**Every node is halt-aware.** A budget overrun or provider failure sets a terminal
status; every routing function checks it and diverts to ``END``. That keeps the failure
path declarative instead of scattering exception handlers through the graph.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from typing import Any

from ..config import Settings, get_settings
from ..llm.base import BaseLLMClient, BudgetExceededError, LLMError
from ..llm.factory import ModelRouter, build_llm_client, get_session_client
from ..models import (
    SEVERITY_RULES_VERSION,
    AuditStatus,
    CriticFinding,
    CritiqueReport,
    FindingCategory,
    Jurisdiction,
    NodeName,
    RequirementScope,
    ScopeStatus,
    Severity,
    SOWDocument,
    TechnicalBlueprint,
    calibrate_severity_decision,
    compute_grounding,
    score_from_findings,
    verify_missing_clause_findings,
)
from ..observability.logging import get_logger
from ..policy import Decision, Snapshot, evaluate_publication
from ..rag.pipeline import RagPipeline, get_pipeline
from ..review.audit_status import (
    QUALITY_PASS_THRESHOLD,
    audit_passed_value,
    audit_report_is_complete,
    audit_report_passed,
    unified_audit_status,
    verdict_layers_of,
)
from ..telemetry import tracker
from ..tools.executor import ToolExecutor
from ..tools.planner import ToolCallPlan, plan_tool_calls
from ..tools.registry import ToolRegistry, build_default_registry
from .prompts import (
    build_architect_messages,
    build_critic_messages,
    build_legal_messages,
    build_triage_messages,
)
from .state import (
    TERMINAL_STATUSES,
    WAITING_STATUSES,
    GraphState,
    RunStatus,
    Stage,
    StepEvent,
)

log = get_logger(__name__)

#: Clarification rounds before the scope is accepted with documented assumptions.
MAX_CLARIFICATION_ROUNDS = 3

#: Maps a node name onto the UI stage it belongs to (some nodes share a stage).
_STAGE_BY_NODE: dict[str, Stage] = {
    "triage": Stage.TRIAGE,
    "clarify": Stage.CLARIFY,
    "architect": Stage.ARCHITECT,
    "legal": Stage.LEGAL,
    "critic": Stage.CRITIC,
    "plan_tools": Stage.APPROVAL,
    "approval": Stage.APPROVAL,
    "tools": Stage.TOOLS,
    "finalize": Stage.FINALIZE,
}


def _event(
    node: str,
    stage: Stage,
    title: str,
    *,
    detail: str = "",
    status: str = "completed",
    duration_ms: float = 0.0,
    response: Any = None,
    payload: dict[str, Any] | None = None,
) -> StepEvent:
    """Build a step-telemetry record for the UI trace."""
    event: StepEvent = {
        "node": node,
        "stage": stage.value,
        "title": title,
        "detail": detail,
        "status": status,
        "duration_ms": round(duration_ms, 1),
        "payload": payload or {},
    }
    if response is not None:
        event["provider"] = getattr(response, "provider", "")
        event["model"] = getattr(response, "model", "")
        event["tokens"] = getattr(response, "total_tokens", 0)
        event["cost_usd"] = getattr(response, "cost_usd", 0.0)
    return event


def _cost_snapshot(session_id: str) -> dict[str, Any]:
    return tracker.get_ledger(session_id).report().model_dump(mode="json")


def _working_parent(store: Any, run_id: str, before_number: int, preferred: int = 0) -> Any:
    """The actual working parent revision: the latest non-rejected revision before this candidate (Phase 5).

    A rejected revision is kept in history but never used as the comparison base. When the candidate already
    records its parent number, that parent is used if it is still a non-rejected revision.
    """
    if preferred:
        row = store.get_revision(run_id, preferred)
        if row is not None and row.document and row.status != "rejected":
            return row
    for number in range(before_number - 1, 0, -1):
        row = store.get_revision(run_id, number)
        if row is not None and row.document and row.status != "rejected":
            return row
    return None


class AgentNodes:
    """Binds one session's clients and services to the graph's node callables."""

    def __init__(
        self,
        session_id: str,
        *,
        client: BaseLLMClient | None = None,
        pipeline: RagPipeline | None = None,
        registry: ToolRegistry | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.session_id = session_id
        self.settings = settings or get_settings()
        self.client = client or get_session_client(session_id, self.settings)
        self.critic_client = self._resolve_critic_client(client)
        self.pipeline = pipeline or get_pipeline(self.settings)
        # The settings have to reach the connectors, or a caller that configured dry-run still
        # writes to the live workspace.
        self.registry = registry or build_default_registry(self.settings)
        self.router = ModelRouter(session_id, self.settings)
        self.executor = ToolExecutor(
            self.registry,
            dry_run=self.settings.publication_mode == "dry_run",
            store=getattr(self.settings, "run_store", None),
        )

    def _resolve_critic_client(self, injected: BaseLLMClient | None) -> BaseLLMClient:
        """Give the Critic its own client when it runs on a different provider.

        Judge independence is only real if the request actually reaches another vendor.
        Without this, setting ``critic_model`` to an OpenAI id while the reasoning tier
        resolved to Anthropic would post that id to the Anthropic API and fail.

        The **same** ``session_id`` is passed deliberately: the cost ledger is keyed by
        session, so a separate id would hide the Critic's spend from the dashboard.
        """
        if injected is not None:
            # A caller-injected client (tests, custom wiring) serves every node.
            return injected

        critic_provider = self.settings.resolved_critic_provider
        if critic_provider is self.settings.resolved_llm_provider:
            return self.client

        log.info(
            "nodes.critic_provider_split",
            reasoning=self.settings.resolved_llm_provider.value,
            critic=critic_provider.value,
        )
        return build_llm_client(
            self.session_id, self.settings, provider=critic_provider
        )

    # ------------------------------------------------------------------ helpers
    def _halted(self, state: GraphState) -> bool:
        return str(state.get("status", "")) in TERMINAL_STATUSES

    def _halt(self, state: GraphState, exc: Exception, node: str, stage: Stage | None = None) -> dict[str, Any]:
        """Convert an exception into a terminal state update."""
        resolved_stage = stage or _STAGE_BY_NODE.get(node, Stage.START)
        if isinstance(exc, BudgetExceededError):
            log.warning("node.budget_exceeded", node=node, spent=exc.spent, budget=exc.budget)
            return {
                "status": RunStatus.BUDGET_EXCEEDED.value,
                "halt_reason": str(exc),
                "errors": [f"[{node}] {exc}"],
                "events": [
                    _event(node, resolved_stage, "Budget exhausted", detail=str(exc), status="failed")
                ],
                "cost": _cost_snapshot(self.session_id),
            }
        log.error("node.failed", node=node, error=str(exc))
        return {
            "status": RunStatus.FAILED.value,
            "halt_reason": f"{type(exc).__name__}: {exc}",
            "errors": [f"[{node}] {type(exc).__name__}: {exc}"],
            "events": [
                _event(node, resolved_stage, "Agent failed", detail=str(exc), status="failed")
            ],
            "cost": _cost_snapshot(self.session_id),
        }

    # ------------------------------------------------------------------ triage
    def triage(self, state: GraphState) -> dict[str, Any]:
        """Parse the raw requirement into a normalised, validated scope."""
        if self._halted(state):
            return {}
        started = time.perf_counter()
        try:
            prior = state.get("scope")
            messages = build_triage_messages(
                state.get("raw_requirement", ""),
                prior_scope=prior,
                clarification_answers=state.get("clarification_answers", ""),
                round_number=int(state.get("triage_rounds", 0)),
            )
            response = self.client.complete(
                messages,
                schema=RequirementScope,
                node="triage",
                tier=self.router.tier_for("triage"),
                max_tokens=self.router.max_tokens_for("triage"),
            )
        except (BudgetExceededError, LLMError) as exc:
            return self._halt(state, exc, "triage")

        scope = response.parsed
        if not isinstance(scope, RequirementScope):
            return self._halt(state, LLMError("Triage returned no valid RequirementScope"), "triage")

        # Trust the UI toggle over model inference: the operator chose the regime.
        requested = state.get("jurisdiction")
        if requested:
            # Tolerates UI variants ("EU+US", "dual", lowercase). An unrecognised value
            # must not discard a valid inferred regime, so coerce falls back quietly.
            scope.jurisdiction = Jurisdiction.coerce(requested, default=scope.jurisdiction)

        duration = (time.perf_counter() - started) * 1000.0
        update: dict[str, Any] = {
            "scope": scope.model_dump(mode="json"),
            "clarification_answers": "",
            "stage": Stage.TRIAGE.value,
            "pending_questions": [q.model_dump(mode="json") for q in scope.clarifying_questions],
            "triage_rounds": int(state.get("triage_rounds", 0)) + 1,
            "events": [
                _event(
                    "triage",
                    Stage.TRIAGE,
                    f"Scope parsed — {scope.status.value}",
                    detail=(
                        f"{len(scope.deliverables)} deliverables · "
                        f"{len(scope.compliance_flags)} compliance trigger(s) · "
                        f"confidence {scope.confidence:.0%}"
                    ),
                    duration_ms=duration,
                    response=response,
                    payload={
                        "title": scope.title,
                        "jurisdiction": scope.jurisdiction.value,
                        "missing": scope.missing_variables,
                    },
                )
            ],
            "cost": _cost_snapshot(self.session_id),
        }
        if scope.status is ScopeStatus.INCOMPLETE:
            update["status"] = RunStatus.AWAITING_CLARIFICATION.value
            update["route"] = "clarify"
        else:
            update["status"] = RunStatus.RUNNING.value
            update["route"] = "architect"
        return update

    # ------------------------------------------------------------------ clarify
    def clarify(self, state: GraphState) -> dict[str, Any]:
        """Ask the human exactly three questions and fold the answers back in.

        Nothing happens before :func:`interrupt`, so re-execution on resume is free.
        """
        if self._halted(state):
            return {}

        from langgraph.types import interrupt

        questions = state.get("pending_questions") or []
        answers = interrupt(
            {
                "type": "clarification",
                "round": int(state.get("triage_rounds", 0)),
                "questions": questions,
            }
        )
        if isinstance(answers, dict):
            answers = answers.get("answers", "")
        answers_text = str(answers or "").strip()

        # Re-run triage with the answers folded in. This is a genuine second analysis,
        # not a replay, so the cost is legitimate.
        started = time.perf_counter()
        try:
            messages = build_triage_messages(
                state.get("raw_requirement", ""),
                prior_scope=state.get("scope"),
                clarification_answers=answers_text,
                round_number=int(state.get("triage_rounds", 0)),
            )
            response = self.client.complete(
                messages,
                schema=RequirementScope,
                node="triage",
                tier=self.router.tier_for("triage"),
                max_tokens=self.router.max_tokens_for("triage"),
            )
        except (BudgetExceededError, LLMError) as exc:
            return self._halt(state, exc, "clarify")

        scope = response.parsed
        if not isinstance(scope, RequirementScope):
            return self._halt(state, LLMError("Clarify returned no valid RequirementScope"), "clarify")

        requested = state.get("jurisdiction")
        if requested:
            # Tolerates UI variants ("EU+US", "dual", lowercase). An unrecognised value
            # must not discard a valid inferred regime, so coerce falls back quietly.
            scope.jurisdiction = Jurisdiction.coerce(requested, default=scope.jurisdiction)

        rounds = int(state.get("triage_rounds", 0)) + 1
        exhausted = rounds >= MAX_CLARIFICATION_ROUNDS

        if scope.status is ScopeStatus.INCOMPLETE and exhausted:
            # Stop blocking: convert the residual gaps into explicit assumptions so the
            # contract can still be drafted and reviewed by a human.
            scope.assumptions = list(
                dict.fromkeys(
                    [
                        *scope.assumptions,
                        *[
                            f"To be confirmed at kick-off: {var.replace('_', ' ')}."
                            for var in scope.missing_variables
                        ],
                    ]
                )
            )
            scope.status = ScopeStatus.COMPLETE
            scope.clarifying_questions = []

        duration = (time.perf_counter() - started) * 1000.0
        update: dict[str, Any] = {
            "scope": scope.model_dump(mode="json"),
            "clarification_answers": "",
            "pending_questions": [q.model_dump(mode="json") for q in scope.clarifying_questions],
            "triage_rounds": rounds,
            "stage": Stage.CLARIFY.value,
            "events": [
                _event(
                    "clarify",
                    Stage.CLARIFY,
                    f"Clarification round {rounds} merged — {scope.status.value}",
                    detail=(
                        f"consumer answers folded in; "
                        f"{len(scope.missing_variables)} variable(s) still open"
                        if scope.missing_variables
                        else "all critical variables resolved"
                    ),
                    duration_ms=duration,
                    response=response,
                )
            ],
            "cost": _cost_snapshot(self.session_id),
        }
        if scope.status is ScopeStatus.INCOMPLETE and not exhausted:
            update["status"] = RunStatus.AWAITING_CLARIFICATION.value
            update["route"] = "clarify"
        else:
            update["status"] = RunStatus.RUNNING.value
            update["route"] = "architect"
        return update

    # ------------------------------------------------------------------ architect
    def architect(self, state: GraphState) -> dict[str, Any]:
        """Decompose the validated scope into milestones, epics and user stories."""
        if self._halted(state):
            return {}
        started = time.perf_counter()

        repair: list[str] = []
        critique = state.get("critique")
        if isinstance(critique, dict) and str(state.get("repair_target")) == NodeName.ARCHITECT.value:
            repair = [str(item) for item in critique.get("repair_instructions", [])]

        try:
            messages = build_architect_messages(
                state.get("scope") or {}, repair_instructions=repair,
                previous_plan=state.get("blueprint") if repair else None,
            )
            response = self.client.complete(
                messages,
                schema=TechnicalBlueprint,
                node="architect",
                tier=self.router.tier_for("architect"),
                max_tokens=self.router.max_tokens_for("architect"),
            )
        except (BudgetExceededError, LLMError) as exc:
            return self._halt(state, exc, "architect")

        blueprint = response.parsed
        if not isinstance(blueprint, TechnicalBlueprint):
            return self._halt(state, LLMError("Architect returned no valid TechnicalBlueprint"), "architect")

        blueprint.recompute_totals()
        duration = (time.perf_counter() - started) * 1000.0
        return {
            "blueprint": blueprint.model_dump(mode="json"),
            "stage": Stage.ARCHITECT.value,
            "status": RunStatus.RUNNING.value,
            "repair_target": "",
            "events": [
                _event(
                    "architect",
                    Stage.ARCHITECT,
                    f"Blueprint ready — {len(blueprint.milestones)} milestones",
                    detail=(
                        f"{len(blueprint.all_stories())} user stories · "
                        f"{blueprint.estimated_total_points} story points · "
                        f"{blueprint.estimated_duration_weeks} weeks"
                    ),
                    duration_ms=duration,
                    response=response,
                    payload={
                        "milestones": [m.name for m in blueprint.milestones],
                        "stories": len(blueprint.all_stories()),
                    },
                )
            ],
            "cost": _cost_snapshot(self.session_id),
        }

    # ------------------------------------------------------------------ legal
    def legal(self, state: GraphState) -> dict[str, Any]:
        """Retrieve jurisdiction-filtered compliance evidence and draft the SOW."""
        if self._halted(state):
            return {}
        started = time.perf_counter()

        scope_payload = state.get("scope") or {}
        blueprint_payload = state.get("blueprint")
        critique = state.get("critique")
        is_repair = (
            isinstance(critique, dict)
            and not critique.get("passed", True)
            and str(state.get("repair_target")) in (NodeName.LEGAL.value, NodeName.ARCHITECT.value)
        )

        # --- retrieval ---------------------------------------------------------
        evidence = state.get("evidence", "")
        retrieval_diag: dict[str, Any] = state.get("retrieval_diagnostics", {})
        try:
            scope = RequirementScope.model_validate(scope_payload)
            blueprint = (
                TechnicalBlueprint.model_validate(blueprint_payload) if blueprint_payload else None
            )
            jurisdiction = Jurisdiction.coerce(
                state.get("jurisdiction") or scope.jurisdiction, default=scope.jurisdiction
            )
            result = self.pipeline.retrieve_for_scope(scope, blueprint, jurisdiction=jurisdiction)
            evidence = result.render_evidence()
            retrieval_diag = result.diagnostics.as_dict() if result.diagnostics else {}
        except Exception as exc:
            log.warning("legal.retrieval_failed", error=str(exc))
            # AR-13: a failed retrieval must never fall back to the evidence of an earlier step; the request
            # carries an explicit unavailable marker instead, and no citation may be invented.
            evidence = "(retrieval unavailable)"

        # --- repair: structured targeted edits first (AI-REPAIR-01 #325/#326) ---
        structured_used = False
        if is_repair and state.get("draft_sow"):
            from ..models import RepairProposal
            from ..review.repair import apply_proposal, parse_proposal_edits
            from .prompts import build_repair_messages, build_repair_retry_messages

            try:
                repair_messages = build_repair_messages(
                    scope_payload,
                    blueprint_payload,
                    evidence,
                    str(state.get("jurisdiction", "EU")),
                    critique or {},
                    state.get("draft_sow") or {},
                )
                proposal_response = self.client.complete(
                    repair_messages,
                    schema=RepairProposal,
                    node="legal",
                    tier=self.router.tier_for("legal"),
                    max_tokens=self.router.max_tokens_for("legal"),
                )
                proposal = proposal_response.parsed
                if (
                    isinstance(proposal, RepairProposal)
                    and not proposal.structural_rework_required
                    and proposal.edits
                ):
                    edits, malformed = parse_proposal_edits([edit.model_dump() for edit in proposal.edits])
                    outcome = apply_proposal(state.get("draft_sow") or {}, edits)
                    if malformed:
                        # A malformed element must not discard valid edits; it goes to the bounded retry (#P1).
                        outcome = type(outcome)(
                            candidate=outcome.candidate,
                            applied=outcome.applied,
                            rejected=(*outcome.rejected, *malformed),
                            verifications=outcome.verifications,
                        )
                    outcome = apply_proposal(state.get("draft_sow") or {}, edits)
                    if outcome.applied:
                        # Valid independent edits (or whole dependent groups) are kept even if other edits fail (#P1).
                        response = proposal_response
                        sow = SOWDocument.model_validate(outcome.candidate)
                        structured_used = True
                        log.info(
                            "legal.structured_repair_applied",
                            applied=len(outcome.applied),
                            rejected=len(outcome.rejected),
                        )
                    if outcome.rejected:
                        log.warning(
                            "legal.repair_edits_rejected",
                            rejected=[(item.edit.finding_id, item.reason) for item in outcome.rejected],
                        )
                        # One bounded re-ask for rejected edits only, inside the same cycle (#P1).
                        try:
                            retry_response = self.client.complete(
                                build_repair_retry_messages(repair_messages, list(outcome.rejected)),
                                schema=RepairProposal,
                                node="legal",
                                tier=self.router.tier_for("legal"),
                                max_tokens=self.router.max_tokens_for("legal"),
                            )
                        except (BudgetExceededError, LLMError) as exc:
                            return self._halt(state, exc, "legal")
                        retry_proposal = retry_response.parsed
                        retry_rejected: list[Any] = []
                        if (
                            isinstance(retry_proposal, RepairProposal)
                            and not retry_proposal.structural_rework_required
                            and retry_proposal.edits
                        ):
                            retry_edits, retry_malformed = parse_proposal_edits([edit.model_dump() for edit in retry_proposal.edits])
                            retry_outcome = apply_proposal(outcome.candidate, retry_edits)
                            retry_rejected = [*retry_outcome.rejected, *retry_malformed]
                            if retry_outcome.applied:
                                outcome = type(outcome)(
                                    candidate=retry_outcome.candidate,
                                    applied=(*outcome.applied, *retry_outcome.applied),
                                    rejected=retry_outcome.rejected,
                                    verifications=(*outcome.verifications, *retry_outcome.verifications),
                                )
                                response = proposal_response
                                sow = SOWDocument.model_validate(outcome.candidate)
                                structured_used = True
                        log.info(
                            "legal.repair_retry",
                            applied=len(outcome.applied),
                            rejected=[(item.edit.finding_id, item.reason) for item in retry_rejected],
                        )
                elif isinstance(proposal, RepairProposal):
                    log.info(
                        "legal.structural_rework",
                        reason=proposal.structural_rework_reason or "no targeted edits",
                    )
            except (BudgetExceededError, LLMError) as exc:
                return self._halt(state, exc, "legal")
            except Exception as exc:
                log.warning("legal.structured_repair_failed", error=str(exc))

        # --- drafting (full regeneration: initial draft, or fallback when targeted repair cannot apply) ---
        if not structured_used:
            try:
                messages = build_legal_messages(
                    scope_payload,
                    blueprint_payload,
                    evidence,
                    str(state.get("jurisdiction", "EU")),
                    critique=critique if is_repair else None,
                    previous_draft=state.get("draft_sow") if is_repair else None,
                )
                response = self.client.complete(
                    messages,
                    schema=SOWDocument,
                    node="legal",
                    tier=self.router.tier_for("legal"),
                    max_tokens=self.router.max_tokens_for("legal"),
                )
            except (BudgetExceededError, LLMError) as exc:
                return self._halt(state, exc, "legal")
            sow = response.parsed

        if not isinstance(sow, SOWDocument):
            return self._halt(state, LLMError("Legal returned no valid SOWDocument"), "legal", Stage.LEGAL)

        sow.jurisdiction = Jurisdiction.coerce(
            state.get("jurisdiction") or sow.jurisdiction, default=sow.jurisdiction
        )

        # Automatic corrections obey the same lock enforcement as manual revisions (AI-REPAIR-01 AR-06): a
        # locked clause is restored verbatim from the parent, and the candidate becomes the next revision.
        if is_repair and state.get("draft_sow"):
            try:
                from ..llm.offline import enforce_lock

                previous = SOWDocument.model_validate(state["draft_sow"])
                sow, restored_locks = enforce_lock(previous, sow)
                sow.revision = int(previous.revision) + 1
                if restored_locks:
                    log.warning("legal.locked_clause_restored", clauses=restored_locks)
            except Exception as exc:
                # Fail-closed (#328): if preservation of protected terms cannot be confirmed, the candidate
                # must not proceed to review or approval.
                log.error("legal.lock_enforcement_failed", error=str(exc))
                return self._halt(
                    state,
                    LLMError(f"Lock enforcement could not be confirmed: {exc}"),
                    "legal",
                    Stage.LEGAL,
                )
        citation_jurisdiction = str(state.get("jurisdiction", "EU"))
        # Evidence Grounding & Citation Repair (#P1.3): address-specific retrieval + structured citations.
        if is_repair and state.get("draft_sow"):
            try:
                sow, evidence = self._repair_citations(sow, evidence, citation_jurisdiction, state)
            except (BudgetExceededError, LLMError) as exc:
                return self._halt(state, exc, "legal")
            except Exception as exc:
                log.warning("legal.citation_repair_failed", error=str(exc))
        # Deterministic completeness (Phase 5.3): attach Schedule 1 from the approved delivery blueprint when the
        # document references it; other missing schedules stay missing and are reported by the critic.
        try:
            from ..review.completeness import attach_generated_schedules

            enriched = attach_generated_schedules(sow.model_dump(mode="json"), blueprint_payload)
            if enriched.get("schedules") != (sow.model_dump(mode="json").get("schedules") or []):
                sow = SOWDocument.model_validate(enriched)
        except Exception as exc:
            log.warning("legal.schedule_attachment_failed", error=str(exc))
        duration = (time.perf_counter() - started) * 1000.0
        return {
            "draft_sow": sow.model_dump(mode="json"),
            "evidence": evidence,
            "retrieval_diagnostics": retrieval_diag,
            "stage": Stage.LEGAL.value,
            "status": RunStatus.RUNNING.value,
            "events": [
                _event(
                    "legal",
                    Stage.LEGAL,
                    ("SOW revised" if is_repair else "SOW drafted")
                    + f" — {len(sow.clauses)} clauses",
                    detail=(
                        f"{sow.word_count()} words · {len(sow.retrieved_evidence_ids)} evidence "
                        f"link(s) · {retrieval_diag.get('returned', 0)} passage(s) retrieved under "
                        f"{state.get('jurisdiction', 'EU')} filter"
                    ),
                    duration_ms=duration,
                    response=response,
                    payload={"retrieval": retrieval_diag, "repair": is_repair},
                )
            ],
            "cost": _cost_snapshot(self.session_id),
        }

    # ------------------------------------------------------------------ critic
    def _repair_target(self, report: Any, assessments: int, current_digest: str = "",
                       history: list[str] | None = None) -> tuple[str, list[str]]:
        """(target, history): one decision, with progress and cycle detection (AI-REPAIR-01 AR-07/AR-08)."""
        return _repair_decision(
            findings=report.model_dump(mode="json").get("findings", []),
            passed=bool(getattr(report, "passed", False)),
            assessments=assessments,
            limit=int(self.settings.max_critic_retries),
            current_digest=current_digest,
            history=list(history or []),
        )

    def _persist_audited_revision(
        self, state: GraphState, report: Any, audit_payload: dict[str, Any] | None = None
    ) -> str:
        """Save the audited draft as its own revision with the fresh audit (#322).

        Returns an error string when the report could not be persisted.  The caller records that as
        ``audit_status=ERROR``; a persistence failure must never let the verdict pass by omission.
        """
        store = getattr(self.settings, "run_store", None)
        if store is None:
            return ""
        from ..storage.store import RevisionRecord

        payload = audit_payload if isinstance(audit_payload, dict) else report.model_dump(mode="json")
        try:
            draft = state.get("draft_sow") or {}
            snapshot = _snapshot(state)
            store.save_revision(
                RevisionRecord(
                    run_id=str(state.get("run_id") or self.session_id),
                    number=int(draft.get("revision") or 0) + 1,
                    snapshot_hash=snapshot.digest,
                    audit_passed=audit_passed_value(payload),
                    audit_report=payload,
                    plan_hash=snapshot.plan_hash,
                    mode=str(state.get("publication_mode") or self.settings.publication_mode),
                    destinations=list(snapshot.destinations),
                    document=dict(draft),
                    audit_id=snapshot.audit_id,
                    status="audited",
                )
            )
        except Exception as exc:
            log.warning("critic.revision_not_persisted", error=str(exc))
            return f"{type(exc).__name__}: {exc}"
        return ""

    def _record_acceptance_after_audit(
        self, state: GraphState, report: Any, audit_payload: dict[str, Any] | None = None
    ) -> None:
        """Evaluate the repair candidate right after every fresh audit (Phase 4 P1, in-cycle).

        Manual revisions are evaluated by select_revision in revise(); automatic candidates are recorded here so the
        decision exists immediately after the audit, and approval re-reads it. A rejected candidate's status is kept
        and the approval gate refuses it.
        """
        if state.get("manual_revision"):
            return (False, None)
        store = getattr(self.settings, "run_store", None)
        if store is None:
            return (False, None)
        draft = state.get("draft_sow") or {}
        if int(draft.get("revision") or 0) == 0:
            return (False, None)
        from dataclasses import replace

        from ..review.acceptance import evaluate_candidate

        run_id = str(state.get("run_id") or self.session_id)
        try:
            stored = store.get_revision(run_id, int(draft.get("revision") or 0) + 1)
            if stored is None:
                return (False, None)
            parent = _working_parent(store, run_id, int(stored.number), int(getattr(stored, "parent_number", 0) or 0))
            if parent is None or not parent.document:
                return (False, None)
            parent_doc = dict(parent.document)
            locked = {str(c.get("number")): c.get("body") for c in (parent_doc.get("clauses") or []) if c.get("locked")}
            by_number = {str(c.get("number")): c for c in (draft.get("clauses") or [])}
            protected_ok = all(
                by_number.get(num) is not None and by_number[num].get("body") == body for num, body in locked.items()
            )
            critique = (
                audit_payload if isinstance(audit_payload, dict) else report.model_dump(mode="json")
            )
            decision = evaluate_candidate(
                parent=list((parent.audit_report or {}).get("findings") or []),
                candidate=list(critique.get("findings") or []),
                fresh_audit_complete=audit_report_is_complete(critique),
                audit_passed=audit_report_passed(critique) is True,
                protected_terms_intact=protected_ok,
                use_tracking=True,
            )
            acceptance = {
                "accepted": bool(decision.accepted),
                "reason": decision.reason,
                "audit_status": critique.get("audit_status"),
                "candidate_acceptance_status": "ACCEPTED" if decision.accepted else "REJECTED",
                "new_blockers": list(decision.new_blockers),
                "removed": list(decision.removed),
            }
            store.save_revision(replace(
                stored,
                status="accepted" if decision.accepted else "rejected",
                reason=decision.reason,
                audit_passed=audit_passed_value(critique),
                audit_report={
                    **dict(stored.audit_report or {}),
                    "candidate_acceptance": acceptance,
                    "candidate_acceptance_status": acceptance["candidate_acceptance_status"],
                },
                parent_number=int(parent.number),
                parent_digest=str(parent.snapshot_hash),
                parent_audit_id=str(getattr(parent, "audit_id", "") or ""),
            ))
            log.info("critic.candidate_acceptance", candidate=int(stored.number), accepted=decision.accepted,
                     reason=decision.reason, new_blockers=len(decision.new_blockers), removed=len(decision.removed))
            if decision.accepted:
                return (True, None)
            # Rejected: the next repair must start from the last accepted revision, never from this candidate.
            base = None
            for number in range(int(stored.number) - 1, 0, -1):
                row = store.get_revision(run_id, number)
                if row is not None and row.document and row.status != "rejected":
                    # Keep revision numbers unique: restarting content from the last accepted revision must not
                    # reuse the number of a rejected candidate already in history.
                    base = {**dict(row.document), "revision": int(stored.number) - 1}
                    break
            return (False, base)
        except Exception as exc:
            log.warning("critic.candidate_acceptance_failed", error=str(exc))
            return (False, None)

    def _record_candidate_acceptance(self, state: GraphState, stored: Any) -> Any:
        """Automatic Candidate Acceptance (#P1.4) for a repair candidate at approval time.

        Same rules as manual revision: fresh full audit, target defect confirmed removed, no new blocking defect,
        protected (locked) terms intact and no material regression. The decision is written to the stored revision;
        a rejected candidate may not be approved or published, while further repair stays possible.
        """
        store = getattr(self.settings, "run_store", None)
        draft = state.get("draft_sow") or {}
        critique = state.get("critique") or {}
        if store is None or int(draft.get("revision") or 0) == 0 or not isinstance(critique, dict):
            return stored
        from dataclasses import replace

        from ..review.acceptance import evaluate_candidate

        run_id = str(state.get("run_id") or self.session_id)
        try:
            parent = _working_parent(store, run_id, int(stored.number), int(getattr(stored, "parent_number", 0) or 0))
            if parent is None or not parent.document:
                return stored
            parent_doc = dict(parent.document)
            parent_locked = {
                str(c.get("number")): c.get("body")
                for c in (parent_doc.get("clauses") or []) if c.get("locked")
            }
            candidate_by_number = {str(c.get("number")): c for c in (draft.get("clauses") or [])}
            protected_ok = all(
                candidate_by_number.get(number_) is not None
                and candidate_by_number[number_].get("body") == body
                for number_, body in parent_locked.items()
            )
            decision = evaluate_candidate(
                parent=list((parent.audit_report or {}).get("findings") or []),
                candidate=list(critique.get("findings") or []),
                fresh_audit_complete=audit_report_is_complete(critique),
                audit_passed=audit_report_passed(critique) is True,
                protected_terms_intact=protected_ok,
                use_tracking=True,
            )
            acceptance = {
                "accepted": bool(decision.accepted),
                "reason": decision.reason,
                "audit_status": critique.get("audit_status"),
                "candidate_acceptance_status": "ACCEPTED" if decision.accepted else "REJECTED",
                "new_blockers": list(decision.new_blockers),
                "removed": list(decision.removed),
            }
            updated = replace(
                stored,
                status="accepted" if decision.accepted else "rejected",
                reason=decision.reason,
                audit_passed=audit_passed_value(critique),
                audit_report={
                    **dict(stored.audit_report or {}),
                    "candidate_acceptance": acceptance,
                    "candidate_acceptance_status": acceptance["candidate_acceptance_status"],
                },
                parent_number=int(parent.number),
                parent_digest=str(parent.snapshot_hash),
                parent_audit_id=str(getattr(parent, "audit_id", "") or ""),
            )
            store.save_revision(updated)
            log.info(
                "critic.candidate_acceptance",
                candidate=int(stored.number),
                accepted=decision.accepted,
                reason=decision.reason,
                new_blockers=len(decision.new_blockers),
                removed=len(decision.removed),
            )
            return updated
        except Exception as exc:
            log.warning("critic.candidate_acceptance_failed", error=str(exc))
            return stored

    def _repair_citations(
        self, sow: Any, evidence: str, jurisdiction: Any, state: GraphState
    ) -> tuple[Any, str]:
        """Address-specific retrieval and structured citation repair for ungrounded clauses (#P1.3).

        One bounded proposal call per repair invocation; only ids from the actual retrieval are accepted and source
        text must overlap the claim; clauses the evidence cannot support stay open for a human. Grounding rules are
        unchanged.
        """
        from ..models import CitationProposal, SOWDocument
        from ..review.citations import (
            CitationEdit,
            apply_citation_edits,
            parse_evidence,
            ungrounded_clauses,
        )
        from .prompts import build_citation_messages

        draft = sow.model_dump(mode="json")
        gaps = ungrounded_clauses(draft)
        if not gaps or evidence == "(retrieval unavailable)":
            return sow, evidence
        by_number = {str(c.get("number")): c for c in draft.get("clauses") or []}
        # Address-specific retrieval: query the retrieval pipeline with each ungrounded clause's own statement.
        existing_ids = set(parse_evidence(evidence))
        extra_blocks: list[str] = []
        extra_ids: list[str] = []
        for number in gaps[:5]:
            clause = by_number.get(number) or {}
            query = f"{clause.get('heading', '')}: {str(clause.get('body', ''))[:300]}"
            try:
                result = self.pipeline.retrieve(query, jurisdiction=jurisdiction, final_k=4)
            except Exception as exc:
                log.warning("legal.targeted_retrieval_failed", clause=number, error=str(exc))
                continue
            for chunk in result.chunks:
                if chunk.chunk_id in existing_ids or chunk.chunk_id in extra_ids:
                    continue
                extra_ids.append(chunk.chunk_id)
                extra_blocks.append(chunk.to_context_block(len(existing_ids) + len(extra_ids)))
        evidence_for_repair = evidence
        draft_for_repair = draft
        if extra_blocks:
            import copy as _copy

            evidence_for_repair = evidence + "\n\n" + "\n\n".join(extra_blocks)
            draft_for_repair = _copy.deepcopy(draft)
            draft_for_repair["retrieved_evidence_ids"] = list(
                dict.fromkeys([*(draft_for_repair.get("retrieved_evidence_ids") or []), *extra_ids])
            )
        gap_payload = [
            {"number": n, "heading": (by_number.get(n) or {}).get("heading", ""),
             "body": (by_number.get(n) or {}).get("body", "")}
            for n in gaps
        ]
        try:
            response = self.client.complete(
                build_citation_messages(draft_for_repair, gap_payload, evidence_for_repair),
                schema=CitationProposal,
                node="legal",
                tier=self.router.tier_for("legal"),
                max_tokens=self.router.max_tokens_for("legal"),
            )
        except BudgetExceededError:
            raise
        except LLMError as exc:
            # Citation repair is additive: an unavailable proposal leaves the citation gap open for a human.
            log.warning("legal.citation_repair_unavailable", error=str(exc))
            return sow, evidence
        proposal = response.parsed
        if not isinstance(proposal, CitationProposal):
            log.info("legal.citation_repair_unavailable")
            return sow, evidence
        edits = [
            CitationEdit(
                finding_id=edit.finding_id,
                target_clause_id=edit.target_clause_id,
                claim_text=edit.claim_text,
                source_ids=tuple(edit.source_ids),
                support_text=edit.support_text,
                required_correction=edit.required_correction,
            )
            for edit in proposal.edits
        ]
        if edits:
            application = apply_citation_edits(draft_for_repair, edits, evidence_for_repair)
            if application.applied:
                sow = SOWDocument.model_validate(application.candidate)
                sow.retrieved_evidence_ids = list(draft_for_repair.get("retrieved_evidence_ids") or [])
                evidence = evidence_for_repair
                log.info(
                    "legal.citation_repair_applied",
                    applied=len(application.applied),
                    rejected=[(v.edit.finding_id, v.reason) for v in application.rejected],
                    grounding_before=application.grounding_before,
                    grounding_after=application.grounding_after,
                )
            else:
                log.warning(
                    "legal.citation_repair_rejected",
                    rejected=[(v.edit.finding_id, v.reason) for v in application.rejected],
                )
            open_gaps = list(application.remaining_gaps)
        else:
            open_gaps = gaps
        open_gaps = list(dict.fromkeys([*open_gaps, *proposal.unresolved_clause_ids]))
        if open_gaps:
            log.warning("legal.citation_repair_open", clauses=open_gaps)
        return sow, evidence

    def critic(self, state: GraphState) -> dict[str, Any]:
        """Run the adversarial quality audit."""
        if self._halted(state):
            return {}
        started = time.perf_counter()
        attempt = int(state.get("critique_attempts", 0))

        try:
            messages = build_critic_messages(
                state.get("draft_sow") or {},
                state.get("evidence", ""),
                str(state.get("jurisdiction", "EU")),
                blueprint=state.get("blueprint"),
                attempt=attempt,
                required_clauses=_required_clause_headings(state.get("jurisdiction", "EU")),
            )
            response = self.critic_client.complete(
                messages,
                schema=CritiqueReport,
                node="critic",
                tier=self.router.tier_for("critic"),
                max_tokens=self.router.max_tokens_for("critic"),
            )
        except (BudgetExceededError, LLMError) as exc:
            return self._halt(state, exc, "critic")

        report = response.parsed
        if not isinstance(report, CritiqueReport):
            return self._halt(state, LLMError("Critic returned no valid CritiqueReport"), "critic")

        # Persist the structured response exactly as parsed, before normalisation, calibration, verification
        # and deterministic checks can change it. This is the audit's raw evidence.
        raw_structured_response = report.model_dump(mode="json")
        report.attempt = attempt
        for _internal in (
            "audit_status",
            "audit_status_reason",
            "audit_error",
            "findings_complete",
            "audit_identifiers",
            "audit_trace",
            "candidate_acceptance",
        ):
            raw_structured_response.pop(_internal, None)
        normalization: dict[str, Any] = {"changed": 0, "error": "", "moved_locations": []}
        try:
            from ..review.locations import normalize_report_locations

            draft_clauses = [str(c.get("number")) for c in (state.get("draft_sow") or {}).get("clauses") or []
                             if c.get("number")]
            before_locations = [str(finding.location or "") for finding in report.findings]
            changed_locations = normalize_report_locations(report, draft_clauses)
            normalization["changed"] = int(changed_locations)
            normalization["moved_locations"] = [
                {"before": before, "after": str(finding.location or "")}
                for before, finding in zip(before_locations, report.findings, strict=False)
                if before != str(finding.location or "")
            ]
            if changed_locations:
                log.info("critic.locations_normalized", findings=changed_locations)
        except Exception as exc:
            normalization["error"] = f"{type(exc).__name__}: {exc}"
            log.warning("critic.location_normalization_failed", error=str(exc))

        # If the pipeline is running on a cloud provider but the audit fell back to the
        # deterministic engine, the verdict is not a judgement of this contract. The
        # offline critic matches headings against a fixed template: handed a document
        # drafted by a language model, it reports every clause as missing and scores the
        # contract 0.00. That is a failure of the audit, not of the contract, and
        # presenting it as a verdict sends the repair loop chasing defects that do not
        # exist. Record it so the interface can say so.
        configured = str(getattr(self.settings, "resolved_critic_provider", "")).split(".")[-1].lower()
        used = str(getattr(self.critic_client, "provider", "")).lower()
        if used == "offline" and configured not in ("mock", "offline", ""):
            report.degraded = True
            report.degradation_reason = (
                f"the judge ({configured}) was unreachable, so this verdict comes from "
                "the deterministic offline checker, which matches clause headings "
                "against a fixed template. Treat the score and the findings as "
                "unreliable and re-run the audit."
            )
            log.warning(
                "critic.degraded_audit",
                configured=configured,
                findings=len(report.findings),
                score=report.quality_score,
            )

        # Calibrate severity before the verdict is trusted. A judge model is reliable
        # about *what* is wrong and inconsistent about *how much it matters*, so the
        # blocking decision comes from the finding category rather than from the
        # model's own severity label.
        original_blocking = len(report.blocking_findings)
        original_score = report.quality_score
        original_findings = len(report.findings)
        calibration: dict[str, Any] = {
            "judge_findings": original_findings,
            "judge_blocking": original_blocking,
            "judge_quality_score": original_score,
            "judge_grounding_estimate": report.judge_grounding_estimate,
            "findings_after_calibration": None,
            "blocking_after_calibration": None,
            "dismissed": 0,
            "measured_grounding": None,
            "final_findings": None,
            "final_blocking": None,
            "final_quality_score": None,
            "verdict_before_status_gate": None,
        }
        calibrated_findings = []
        severity_decisions = []
        for finding in report.findings:
            decision = calibrate_severity_decision(finding)
            calibrated_findings.append(decision.finding)
            severity_decisions.append(decision.as_dict())
        report.findings = calibrated_findings
        calibration["severity_rules_version"] = SEVERITY_RULES_VERSION
        calibration["severity_decisions"] = severity_decisions
        calibration["findings_after_calibration"] = len(report.findings)
        calibration["blocking_after_calibration"] = len(report.blocking_findings)

        # Then cross-check any 'missing clause' claim against the document itself.
        # A judge can report a clause absent when it is present, and a CRITICAL such
        # finding halts the run for nothing.
        draft = _validate_sow(state.get("draft_sow"))
        if draft is not None:
            report.findings, contradicted = verify_missing_clause_findings(
                draft, report.findings
            )
            if contradicted:
                report.dismissed = contradicted
                calibration["dismissed"] = len(contradicted)
                log.warning("critic.missing_clause_contradicted", notes=contradicted)

            # Replace the judge's estimate of grounding with the exact count.
            #
            # The judge is asked for "the share of substantive clauses whose citations all
            # exist in the evidence block" — a quantity the document answers precisely, since
            # it records what each clause cites and what was retrieved. Asking a language
            # model to estimate it made a hard cap on the score depend on a number nobody
            # could reproduce, and the estimate ran both ways: a live audit reported 0.333
            # for a document whose citations counted lower still.
            #
            # The estimate is kept rather than discarded, because a judge that is
            # consistently generous or harsh about grounding is worth knowing about.
            measured = compute_grounding(draft)
            if measured.has_evidence:
                judge_estimate = report.grounding_ratio
                report.grounding_ratio = measured.ratio
                report.measured_grounding = measured.ratio
                report.judge_grounding_estimate = judge_estimate
                calibration["judge_grounding_estimate"] = judge_estimate
                calibration["measured_grounding"] = measured.ratio
                from ..llm.nlp import dedupe

                report.unsupported_citations = dedupe(
                    list(report.unsupported_citations) + measured.unsupported
                )
                # Low grounding must appear as a finding, not only as a cap.
                #
                # The cap silently lowers the score, so a reader sees "1 medium finding"
                # beside FAILED and cannot tell why. The offline checker already raises
                # this finding; the cloud judge raises it only sometimes. Adding it
                # whenever the measured ratio is poor makes the verdict explainable from
                # the list printed next to it, whatever the judge noticed.
                has_grounding_finding = any(
                    f.category is FindingCategory.UNSUPPORTED_CLAIM for f in report.findings
                )
                if measured.ratio < 0.5 and not has_grounding_finding:
                    report.findings.append(
                        CriticFinding(
                            category=FindingCategory.UNSUPPORTED_CLAIM,
                            severity=Severity.MEDIUM,
                            location=", ".join(measured.ungrounded[:4]) or "global",
                            description=(
                                f"Only {measured.ratio:.0%} of substantive clauses cite "
                                "retrieved compliance evidence."
                            ),
                            evidence=(
                                f"{len(measured.considered)} clause(s) considered, "
                                f"{len(measured.grounded)} traceable."
                            ),
                            remediation=(
                                "Bind the listed clauses to the retrieved passages via "
                                "`citations`."
                            ),
                        )
                    )
                    log.info(
                        "critic.grounding_finding_added",
                        ratio=measured.ratio,
                        ungrounded=len(measured.ungrounded),
                    )

                if abs(judge_estimate - measured.ratio) >= 0.2:
                    log.warning(
                        "critic.grounding_estimate_off",
                        judge=round(judge_estimate, 3),
                        measured=measured.ratio,
                        grounded=len(measured.grounded),
                        considered=len(measured.considered),
                        unsupported=len(measured.unsupported),
                    )

        # Deterministic blueprint conformance and schedule completeness are MANDATORY audit checks. They
        # run before the verdict is recomputed, so a formalisable violation fails the audit even if the
        # judge missed it. A check that raises (or emits an unknown category/severity) is recorded as an
        # ERROR and can never yield a positive verdict or disappear into a warning.
        from ..review.completeness import schedule_completeness_findings
        from ..review.conformance import check_blueprint_conformance

        known_findings = {(f.category.value, f.location, f.description) for f in report.findings}
        deterministic_checks: list[dict[str, Any]] = []
        mandatory_errors: list[str] = []

        def run_deterministic_check(name: str, callback: Callable[[], list[dict[str, Any]]]) -> None:
            record: dict[str, Any] = {
                "name": name,
                "status": "completed",
                "findings": [],
                "added": 0,
                "error": "",
            }
            deterministic_checks.append(record)
            try:
                raw_findings = list(callback())
            except Exception as exc:
                record["status"] = "error"
                record["error"] = f"{type(exc).__name__}: {exc}"
                mandatory_errors.append(f"{name}: {record['error']}")
                log.warning("critic.deterministic_check_failed", check=name, error=record["error"])
                return
            for item in raw_findings:
                try:
                    category = FindingCategory(item["category"])
                    severity = Severity(item["severity"])
                except Exception as exc:
                    record["status"] = "error"
                    record["error"] = (
                        f"{name} emitted an invalid category/severity for {item.get('location')!r}: {exc}"
                    )
                    mandatory_errors.append(f"{name}: {record['error']}")
                    log.warning(
                        "critic.deterministic_check_failed", check=name, error=record["error"]
                    )
                    return
                finding = CriticFinding(
                    category=category,
                    severity=severity,
                    location=item["location"],
                    description=item["description"],
                    evidence="Deterministic check against the approved blueprint.",
                    remediation=item["remediation"],
                )
                record["findings"].append({
                    "category": category.value,
                    "severity": severity.value,
                    "location": finding.location,
                    "description": finding.description,
                    "remediation": finding.remediation,
                })
                key = (category.value, finding.location, finding.description)
                if key not in known_findings:
                    report.findings.append(finding)
                    known_findings.add(key)
                    record["added"] += 1
            if record["added"]:
                log.info("critic.deterministic_conformance", check=name, added=record["added"])

        run_deterministic_check(
            "blueprint_conformance",
            lambda: check_blueprint_conformance(
                state.get("draft_sow") or {}, state.get("blueprint") or {}
            ),
        )
        run_deterministic_check(
            "schedule_completeness",
            lambda: schedule_completeness_findings(state.get("draft_sow") or {}),
        )

        # Recompute the score from the findings that survived, ALWAYS — not only when
        # something was dismissed.
        #
        # The judge's score is a holistic judgement made before calibration and before
        # contradiction checks, so it is not reproducible from the finding list a reader
        # sees. That produced two numbers for one set of findings: a run reporting 0.78
        # beside "1 high, 3 medium, 2 low" when the documented formula gives 0.50. Both
        # said FAILED, so nothing was broken yet — but a score that cannot be reconstructed
        # from its own findings cannot be argued with, tuned, or trusted, and the moment
        # someone moves a threshold the two definitions disagree about the outcome.
        #
        # The judge's own number is kept in `raw_quality_score` rather than discarded: the
        # gap between the two is worth seeing, and hiding it would trade one unexplained
        # number for a missing one.
        report.raw_quality_score = original_score
        report.quality_score = score_from_findings(report)
        # Phase 5.8A: a complete audit with any active finding is a document-quality FAIL.  The threshold is
        # unchanged (0.72); what changed is that a passing score can no longer stand beside a non-empty finding
        # list.  Execution status is reported separately from this verdict.
        report.passed = (
            not report.findings
            and not report.blocking_findings
            and report.quality_score >= QUALITY_PASS_THRESHOLD
        )
        calibration["final_findings"] = len(report.findings)
        calibration["final_blocking"] = len(report.blocking_findings)
        calibration["final_quality_score"] = report.quality_score
        calibration["verdict_before_status_gate"] = bool(report.passed)

        # Explicit audit status (Phase 5.7, P0.2; strengthened by Phase 5.8A). PASS requires every mandatory
        # check to have completed successfully, a complete report (including a summary) and no active finding;
        # INCOMPLETE/ERROR execution is never positive.  A complete audit with findings is FAIL.
        if mandatory_errors:
            status = AuditStatus.ERROR
            status_reason = "mandatory deterministic audit check(s) failed: " + "; ".join(mandatory_errors)
        elif report.degraded:
            status = AuditStatus.ERROR
            status_reason = report.degradation_reason or "the configured Critic was unavailable; verdict degraded"
        elif report.passed and not str(report.summary or "").strip():
            status = AuditStatus.INCOMPLETE
            status_reason = "the Critic returned no summary; the report cannot support a PASS verdict"
        elif report.passed:
            status = AuditStatus.PASS
            status_reason = (
                "all mandatory checks completed; agreed thresholds met; no active findings"
            )
        else:
            status = AuditStatus.FAIL
            status_reason = (
                "all mandatory checks completed but the document-quality verdict failed"
                if not report.findings
                else "all mandatory checks completed; active findings remain"
            )
        report.passed = status is AuditStatus.PASS

        snapshot = _snapshot(state)
        audit_identifiers = {
            "run_id": str(state.get("run_id") or self.session_id),
            "session_id": str(self.session_id),
            "revision": int((state.get("draft_sow") or {}).get("revision") or 0) + 1,
            "audit_id": str(getattr(snapshot, "audit_id", "") or ""),
            "snapshot_hash": str(getattr(snapshot, "digest", "") or ""),
            "model": str(getattr(response, "model", "") or ""),
            "provider": str(getattr(response, "provider", "") or ""),
            "configured_provider": str(configured),
            "used_provider": str(used),
            "prompt_tokens": int(getattr(response, "prompt_tokens", 0) or 0),
            "completion_tokens": int(getattr(response, "completion_tokens", 0) or 0),
            "cost_usd": float(getattr(response, "cost_usd", 0.0) or 0.0),
        }
        audit_payload = report.model_dump(mode="json")
        audit_payload.update(
            {
                "audit_status": status.value,
                "audit_status_reason": status_reason,
                "audit_error": "; ".join(mandatory_errors),
                "findings_complete": not mandatory_errors,
                "findings": list((report.findings and audit_payload.get("findings")) or []),
                "audit_identifiers": audit_identifiers,
                "audit_trace": {
                    "audit_status": status.value,
                    "audit_status_reason": status_reason,
                    "raw_structured_response": raw_structured_response,
                    "raw_response_text": str(getattr(response, "text", "") or ""),
                    "raw_finish_reason": str(getattr(response, "finish_reason", "") or ""),
                    "normalization": normalization,
                    "calibration": calibration,
                    "deterministic_checks": deterministic_checks,
                    "mandatory_checks_complete": not mandatory_errors,
                    "errors": list(mandatory_errors),
                    "identifiers": audit_identifiers,
                },
            }
        )
        # Phase 5.8A: keep the raw model verdict, calibration record and final programmatic verdict in separate
        # layers and persist the five independent status fields.  Positive quality never sets approval or
        # publication eligibility.
        verdict_layers = verdict_layers_of(audit_payload)
        audit_payload["raw_audit_verdict"] = verdict_layers["raw"]
        audit_payload["calibration_record"] = verdict_layers["calibration"]
        audit_payload["final_audit_verdict"] = verdict_layers["final"]
        audit_payload.update(unified_audit_status(audit_payload))
        persistence_error = self._persist_audited_revision(
            state, report, audit_payload=audit_payload
        )
        if persistence_error:
            # A report that could not be stored cannot verify the candidate. Record the failure in the
            # in-memory envelope and try once more to persist the ERROR state (no model call).
            status = AuditStatus.ERROR
            status_reason = f"audit report persistence failed: {persistence_error}"
            report.passed = False
            audit_payload["passed"] = False
            audit_payload["audit_status"] = status.value
            audit_payload["audit_status_reason"] = status_reason
            audit_payload["audit_error"] = status_reason
            audit_payload.setdefault("audit_trace", {})["audit_status"] = status.value
            audit_payload["audit_trace"]["audit_status_reason"] = status_reason
            audit_payload["audit_trace"].setdefault("errors", []).append(status_reason)
            audit_payload["audit_execution_status"] = "ERROR"
            audit_payload["document_quality_status"] = "UNVERIFIED"
            audit_payload["publication_eligibility"] = "NOT_ELIGIBLE"
            audit_payload["final_audit_verdict"] = {
                "passed": False,
                "quality_score": report.quality_score,
                "findings_count": len(report.findings),
                "audit_execution_status": "ERROR",
                "document_quality_status": "UNVERIFIED",
            }
            retry_error = self._persist_audited_revision(
                state, report, audit_payload=audit_payload
            )
            if retry_error:
                audit_payload["audit_persistence_error"] = retry_error

        if len(report.findings) != original_findings:
            log.info(
                "critic.verdict_recomputed",
                node="critic",
                findings_before=original_findings,
                findings_after=len(report.findings),
                blocking_before=original_blocking,
                blocking_after=len(report.blocking_findings),
                score_before=original_score,
                score_after=report.quality_score,
                passed=report.passed,
            )
        elif len(report.blocking_findings) != original_blocking:
            log.info(
                "critic.severity_calibrated",
                node="critic",
                before=original_blocking,
                after=len(report.blocking_findings),
                passed=report.passed,
            )
        else:
            log.info(
                "critic.score_derived_from_findings",
                node="critic",
                judge_score=original_score,
                derived_score=report.quality_score,
                findings=len(report.findings),
                blocking=len(report.blocking_findings),
                passed=report.passed,
            )

        duration = (time.perf_counter() - started) * 1000.0
        candidate_accepted, repair_base = self._record_acceptance_after_audit(
            state, report, audit_payload=audit_payload
        )
        repair_target = self._repair_target(
            report, attempt + 1, _content_digest(state), state.get("repair_history") or []
        )[0]
        if status in (AuditStatus.INCOMPLETE, AuditStatus.ERROR):
            # No automatic repair loop from an unverified audit; the missing/erroring evidence must be fixed
            # or the customer consulted first.
            repair_target = ""
        clarification_payloads: list[dict[str, Any]] = []
        try:
            from ..review.acceptance import finding_key
            from ..review.clarification_workflow import ClarificationStore, question_payloads

            run_id_for_clar = str(state.get("run_id") or self.session_id)
            findings_json = report.model_dump(mode="json").get("findings") or []
            store_clar = ClarificationStore()
            try:
                store_clar.requests_from_findings(run_id_for_clar, findings_json,
                                                  [finding_key(f) for f in findings_json])
                open_clar = store_clar.open_requests(run_id_for_clar)
            finally:
                store_clar.close()
            if open_clar:
                clarification_payloads = question_payloads(open_clar)
                # Stop automatic repair while the customer's answer is outstanding, rather than inventing terms.
                repair_target = ""
                log.warning("critic.clarification_required", run_id=run_id_for_clar,
                            open_questions=len(clarification_payloads))
        except Exception as exc:
            log.warning("critic.clarification_workflow_failed", error=str(exc))
        update: dict[str, Any] = {
            "critique": audit_payload,
            "critique_attempts": attempt + 1,
            "repair_target": repair_target,
            "repair_history": self._repair_target(
                report, attempt + 1, _content_digest(state), state.get("repair_history") or []
            )[1],
            "stage": Stage.CRITIC.value,
            "status": RunStatus.RUNNING.value,
            "events": [
                _event(
                    "critic",
                    Stage.CRITIC,
                    f"Quality audit {'PASSED' if report.passed else 'FAILED'} — "
                    f"score {report.quality_score:.2f}",
                    detail=(
                        f"grounding {report.grounding_ratio:.0%} · "
                        f"hallucination {report.hallucination_score:.0%} · "
                        f"{len(report.findings)} finding(s), "
                        f"{len(report.blocking_findings)} blocking"
                    ),
                    status="completed" if report.passed else "failed",
                    duration_ms=duration,
                    response=response,
                    payload={
                        "audit_status": status.value,
                        "audit_status_reason": status_reason,
                        "findings": [
                            {
                                "severity": f.severity.value,
                                "category": f.category.value,
                                "location": f.location,
                            }
                            for f in report.findings
                        ],
                    },
                )
            ],
            "cost": _cost_snapshot(self.session_id),
        }
        if clarification_payloads:
            update["pending_questions"] = clarification_payloads
        if not candidate_accepted and repair_target and repair_base:
            log.warning("critic.repair_from_last_accepted", base_revision=repair_base.get("revision"))
            update["draft_sow"] = repair_base
        return update

    # ------------------------------------------------------------------ plan tools
    def plan_tools(self, state: GraphState) -> dict[str, Any]:
        """Ask the model for the function-call batch that provisions the workspace."""
        if self._halted(state):
            return {}
        started = time.perf_counter()

        plan = plan_tool_calls(
            self.client,
            blueprint=state.get("blueprint") or {},
            sow=state.get("draft_sow"),
            registry=self.registry,
            session_id=self.session_id,
        )
        duration = (time.perf_counter() - started) * 1000.0
        preview = self.executor.preview(plan)
        return {
            "tool_calls": [call.model_dump(mode="json") for call in plan.calls],
            "stage": Stage.APPROVAL.value,
            "events": [
                _event(
                    "plan_tools",
                    Stage.APPROVAL,
                    f"Integration plan — {len(plan.calls)} function call(s)",
                    detail=plan.summary or "no calls planned",
                    duration_ms=duration,
                    payload={"preview": preview[:12], "histogram": plan.tool_histogram()},
                )
            ],
            "cost": _cost_snapshot(self.session_id),
        }

    # ------------------------------------------------------------------ approval
    def approval(self, state: GraphState) -> dict[str, Any]:
        """Human sign-off gate before any external system is touched."""
        if self._halted(state):
            return {}

        from langgraph.types import interrupt

        from ..storage.store import RevisionRecord

        run_id = str(state.get("run_id") or self.session_id)
        store = getattr(self.settings, "run_store", None)
        before = _snapshot(state)
        try:
            if store is None:
                raise RuntimeError("the run store is not configured")
            existing = store.get_revision(run_id, int(before.version))
            if existing is None:
                store.save_revision(
                    RevisionRecord(
                        run_id=run_id,
                        number=int(before.version),
                        snapshot_hash=before.digest,
                        audit_passed=_audit_passed(state),
                        audit_report=dict(state.get("critique") or {}),
                        plan_hash=before.plan_hash,
                        mode=str(state.get("publication_mode", "dry_run")),
                        destinations=list(before.destinations),
                    )
                )
            elif existing.snapshot_hash != before.digest or (
                existing.plan_hash and existing.plan_hash != before.plan_hash
            ):
                # An audited revision saved before the tool plan existed has the same document but a different plan
                # digest. If the stored document is identical to the current draft, attach the final snapshot digest to
                # that revision instead of blocking; a changed document still blocks (AI-REPAIR-01 #322).
                same_document = bool(existing.document) and dict(existing.document) == dict(state.get("draft_sow") or {})
                if same_document and existing.status in ("", "audited", "accepted", "rejected"):
                    store.save_revision(
                        RevisionRecord(
                            run_id=run_id,
                            number=int(before.version),
                            snapshot_hash=before.digest,
                            audit_passed=_audit_passed(state),
                            audit_report=dict(state.get("critique") or existing.audit_report),
                            plan_hash=before.plan_hash,
                            mode=str(state.get("publication_mode", "dry_run")),
                            destinations=list(before.destinations),
                            document=existing.document,
                            parent_digest=existing.parent_digest,
                            parent_number=existing.parent_number,
                            parent_audit_id=existing.parent_audit_id,
                            audit_id=existing.audit_id or before.audit_id,
                            status=existing.status or "audited",
                            reason=existing.reason,
                        )
                    )
                    log.info("approval.revision_digest_updated", run_id=run_id, number=int(before.version))
                elif existing.status == "rejected":
                    # A rejected candidate may not be approved; do not turn the missing reconciliation into a halt.
                    log.warning("approval.rejected_candidate_not_reconciled", run_id=run_id, number=int(before.version))
                else:
                    # A repeat run of this node, or a changed document, must not overwrite a different revision.
                    log.error("approval.revision_conflict", run_id=run_id)
                    return {
                        "status": "failed",
                        "halt_reason": "the saved revision differs from the current document; approval is blocked",
                        "approved": False,
                        "approved_snapshot": "",
                    }
        except Exception as exc:  # the approval gate must not open without a persisted revision
            log.error("approval.revision_not_persisted", run_id=run_id, error=str(exc))
            return {
                "status": "failed",
                "halt_reason": f"the document revision could not be saved, so approval is unavailable: {exc}",
                "approved": False,
                "approved_snapshot": "",
            }

        decision = interrupt(
            {
                "type": "approval",
                "tool_calls": state.get("tool_calls", []),
                "critique": state.get("critique"),
            }
        )
        approved = bool(decision)
        # Open clarification questions block approval and publication until the customer answers (Phase 5.1 P1.1).
        try:
            from ..review.clarification_workflow import clarification_blocks_approval

            if clarification_blocks_approval(run_id):
                log.warning("approval.clarification_open", run_id=run_id)
                approved = False
        except Exception as exc:
            log.warning("approval.clarification_check_failed", run_id=run_id, error=str(exc))
            approved = False

        current = _snapshot(state)
        try:
            stored = store.get_revision(run_id, int(current.version)) if store is not None else None
            if stored is not None:
                stored = self._record_candidate_acceptance(state, stored)
            if stored is None or stored.snapshot_hash != current.digest or (
                stored.plan_hash and stored.plan_hash != current.plan_hash
            ):
                # The document or plan changed after the approval request: the old approval is invalid.
                log.warning("approval.revision_changed_after_request", run_id=run_id)
                approved = False
            elif stored.status == "rejected":
                # Candidate Acceptance rejected this revision (#P1.4): it may not be approved or published.
                log.warning("approval.candidate_rejected", run_id=run_id, reason=stored.reason)
                approved = False
        except Exception as exc:
            log.error("approval.revision_recheck_failed", run_id=run_id, error=str(exc))
            approved = False

        # Issue #449 remediation (F-1): a Workspace-managed run's only authority is the Workspace
        # decision/publication ledger, not the legacy review_state.  A legacy approval cannot
        # authorise a Workspace-managed graph resume; the session-bound gate must pass (provisioning
        # is checked separately at the tools boundary).
        workspace_managed = False
        workspace_block_detail = ""
        workspace_config = getattr(self.executor, "workspace_config", None)
        workspace_auth = getattr(self.executor, "auth_context", None)
        try:
            from ..workspace.live_boundary import (
                evaluate_workspace_live_gate,
                workspace_run_managed,
            )

            workspace_managed, workspace_error = workspace_run_managed(run_id, workspace_config)
        except Exception as exc:  # a missing gate is never an authorisation for a live write
            workspace_managed, workspace_error = True, f"the Workspace live gate is unavailable ({exc})"
        if workspace_managed:
            if workspace_error:
                approved = False
                review_outstanding = 1
                workspace_block_detail = f"the Workspace store could not be verified: {workspace_error}"
            else:
                workspace_gate = evaluate_workspace_live_gate(
                    run_id,
                    revision=current.digest,
                    require_provisioning=False,
                    config=workspace_config,
                    auth_context=workspace_auth,
                )
                if not workspace_gate.allowed:
                    approved = False
                    review_outstanding = 1
                    workspace_block_detail = (
                        "the Workspace publication gate blocked approval "
                        f"({workspace_gate.code}): {workspace_gate.reason}"
                    )
                else:
                    review_outstanding = 0
        else:
            # The Workspace is the only source of the review state: decisions and a final approval for exactly this
            # run and snapshot digest. Anything missing, undecided or stale yields None, which the policy blocks.
            try:
                from ..review.sow_review import workspace_review_state

                review_db = os.environ.get("SOWSPRINT_REVIEW_DB", "data/review_workflow.db")
                review_outstanding = workspace_review_state(
                    decisions_path=review_db, approvals_path=review_db,
                    review_id=str(state.get("run_id") or ""), revision=current.digest,
                    critique=state.get("critique"),
                )
            except Exception:  # an unavailable review store is unknown state, never zero
                review_outstanding = None
        publication = evaluate_publication(
            mode=state.get("publication_mode", "dry_run"),
            audit_passed=_audit_passed(state),
            audit_degraded=_audit_degraded(state),
            approved=approved,
            approved_snapshot=current.digest if approved else None,
            current_snapshot=current,
            review_outstanding=review_outstanding,
        )
        if publication.blocked and approved:
            log.warning(
                "approval.blocked_after_consent",
                code=publication.code.value if publication.code else None,
                reason=publication.reason,
            )

        return {
            "approved": approved,
            "approved_snapshot": current.digest if approved else "",
            "snapshot": {
                "digest": current.digest,
                "short": current.short,
                "version": current.version,
                "plan_hash": current.plan_hash,
                "destinations": list(current.destinations),
            },
            "publication": publication.as_dict(),
            "review_outstanding": review_outstanding,
            "stage": Stage.APPROVAL.value,
            "status": RunStatus.RUNNING.value if approved else RunStatus.FAILED.value,
            "halt_reason": (
                ""
                if approved
                else (
                    workspace_block_detail
                    or "Contract rejected by the reviewer at the approval gate."
                )
            ),
            "events": [
                _event(
                    "approval",
                    Stage.APPROVAL,
                    "Contract approved" if approved else "Contract rejected",
                    detail=(
                        "proceeding to workspace provisioning"
                        if approved
                        else "no external system was modified"
                    ),
                    status="completed" if approved else "failed",
                )
            ],
        }

    # ------------------------------------------------------------------ tools
    def tools(self, state: GraphState) -> dict[str, Any]:
        """Execute the approved function-call batch against Jira/Notion."""
        if self._halted(state):
            return {}
        started = time.perf_counter()

        calls = state.get("tool_calls") or []
        plan = ToolCallPlan.model_validate({"summary": "", "calls": calls})

        # R1.4: the same policy the approval gate applied, evaluated again at the point of
        # writing. Re-checking is not redundant: state can be resumed from a checkpoint, and a
        # checkpoint written before an edit describes a document that no longer exists.
        current = _snapshot(state)
        run_id = str(state.get("run_id") or "")
        workspace_config = getattr(self.executor, "workspace_config", None)
        workspace_auth = getattr(self.executor, "auth_context", None)
        try:
            from ..workspace.live_boundary import (
                evaluate_workspace_live_gate,
                workspace_run_managed,
            )

            workspace_managed, workspace_error = workspace_run_managed(run_id, workspace_config)
        except Exception as exc:  # a missing gate is never an authorisation for a live write
            workspace_managed, workspace_error = True, f"the Workspace live gate is unavailable ({exc})"
        if workspace_managed:
            # F-1: for a Workspace-managed run, the tools boundary consumes the trusted Workspace
            # gate.  Live mode also requires the separate session-bound provisioning confirmation.
            if workspace_error:
                decision = Decision(
                    allowed=False,
                    reason=f"the Workspace store that manages this run could not be verified: {workspace_error}",
                )
            else:
                workspace_gate = evaluate_workspace_live_gate(
                    run_id,
                    revision=current.digest,
                    require_provisioning=not self.executor.dry_run,
                    config=workspace_config,
                    auth_context=workspace_auth,
                )
                decision = (
                    workspace_gate.publication
                    if workspace_gate.publication is not None
                    else workspace_gate
                )
                if not workspace_gate.allowed:
                    log.warning(
                        "tools.workspace_gate_blocked",
                        run_id=run_id,
                        code=workspace_gate.code,
                        reason=workspace_gate.reason,
                    )
        else:
            decision = evaluate_publication(
                mode=state.get("publication_mode", "dry_run"),
                audit_passed=_audit_passed(state),
                audit_degraded=_audit_degraded(state),
                approved=bool(state.get("approved")),
                approved_snapshot=str(state.get("approved_snapshot") or "") or None,
                current_snapshot=current,
                completed=bool(state.get("integrations")),
                review_outstanding=state.get("review_outstanding"),
            )
            if self.executor.dry_run:
                # Dry-run validates and sends nothing; the policy has nothing to refuse.
                decision.allowed = True
                decision.code = None
                decision.reason = ""

        report = self.executor.execute(
            plan, decision=decision, run_id=str(state.get("run_id") or ""), revision=current.digest
        )

        # R3.4: the counts a reader can act on. "25 of 25" in the interface used to mean
        # nothing — it could be objects this run created, objects that already existed, or a
        # count of the whole project. The journal separates them, and names the ones whose
        # outcome is unknown, which are the only ones that need a human.
        journal_summary: dict[str, Any] = {}
        if getattr(report, "journal", None) is not None:
            summary = report.journal.summary(report.target)
            journal_summary = summary.as_dict()
            # R5 / addendum 01: the combined row cannot say which destination took what, so the
            # split travels with the result.
            journal_summary["by_destination"] = report.journal.per_destination()
            journal_summary["next_action"] = report.journal.next_action(report.dry_run)
        duration = (time.perf_counter() - started) * 1000.0
        if getattr(report, "refused", False):
            return {
                "integrations": [report.as_dict()],
                "publication": decision.as_dict(),
                "stage": Stage.TOOLS.value,
                "events": [
                    _event(
                        "tools",
                        Stage.TOOLS,
                        "Provisioning blocked",
                        detail=report.refused_reason,
                        status="blocked",
                        duration_ms=duration,
                        payload={"code": report.refused_code},
                    )
                ],
            }

        return {
            "integrations": [report.as_dict()],
            "operation_summary": journal_summary,
            "stage": Stage.TOOLS.value,
            "events": [
                _event(
                    "tools",
                    Stage.TOOLS,
                    f"Workspace provisioning — {report.created_count} call(s) succeeded",
                    detail=report.summary(),
                    status="completed" if report.failed_count == 0 else "failed",
                    duration_ms=duration,
                    payload={
                        "created": [
                            {"tool": r.tool, "key": r.resource_key, "url": r.resource_url}
                            for r in report.created[:20]
                        ],
                        "failed": [
                            {"tool": r.tool, "error": r.error} for r in report.failed[:10]
                        ],
                        "dry_run": report.dry_run,
                    },
                )
            ],
            "cost": _cost_snapshot(self.session_id),
        }

    # ------------------------------------------------------------------ finalize
    def finalize(self, state: GraphState) -> dict[str, Any]:
        """Render the deliverables and close the run."""
        if self._halted(state) and str(state.get("status")) != RunStatus.FAILED.value:
            return {}

        started = time.perf_counter()
        artifacts: list[dict[str, Any]] = []
        errors: list[str] = []

        try:
            from ..export.bundle import render_deliverables

            artifacts = render_deliverables(
                session_id=self.session_id,
                run_id=str(state.get("run_id", "run")),
                scope=state.get("scope"),
                blueprint=state.get("blueprint"),
                sow=state.get("draft_sow"),
                critique=state.get("critique"),
                integrations=state.get("integrations"),
                cost=_cost_snapshot(self.session_id),
            )
        except Exception as exc:
            log.error("finalize.export_failed", error=str(exc))
            errors.append(f"[finalize] export failed: {type(exc).__name__}: {exc}")

        duration = (time.perf_counter() - started) * 1000.0
        rejected = str(state.get("status")) == RunStatus.FAILED.value
        return {
            "artifacts": artifacts,
            "stage": Stage.FINALIZE.value,
            "status": RunStatus.FAILED.value if rejected else RunStatus.COMPLETED.value,
            "errors": errors,
            "events": [
                _event(
                    "finalize",
                    Stage.FINALIZE,
                    f"Deliverables rendered — {len(artifacts)} artefact(s)",
                    detail=", ".join(a.get("label", "") for a in artifacts) or "no artefacts",
                    status="completed" if not errors else "failed",
                    duration_ms=duration,
                    payload={"artifacts": artifacts},
                )
            ],
            "cost": _cost_snapshot(self.session_id),
        }


# --------------------------------------------------------------------------------------
# Routing
# --------------------------------------------------------------------------------------


def _audit_passed(state: GraphState) -> bool | None:
    """The verdict: True only for PASS, False for FAIL, None when unverified (INCOMPLETE/ERROR/missing).

    A missing report is not a clean report.  Only PASS may proceed to approval consideration; INCOMPLETE
    and ERROR leave the candidate unverified.
    """
    return audit_report_passed(state.get("critique"))



def _required_clause_headings(jurisdiction: Any) -> list[str]:
    """The required-clause headings the Critic needs in order to check a template at all."""
    from ..llm.offline import _REQUIRED_CLAUSES
    from ..models import Jurisdiction

    resolved = jurisdiction if isinstance(jurisdiction, Jurisdiction) else None
    if resolved is None:
        try:
            resolved = Jurisdiction(str(jurisdiction).upper())
        except ValueError:
            resolved = Jurisdiction.EU
    if str(jurisdiction).upper() == "BOTH":
        # A dual-regime contract is checked against the **union** of both required-clause sets. The table is
        # keyed EU and US only, so `get(BOTH)` returned empty and the audit still said the template was absent.
        headings = list(_REQUIRED_CLAUSES.get(Jurisdiction.EU, [])) + list(
            _REQUIRED_CLAUSES.get(Jurisdiction.US, [])
        )
    else:
        headings = list(_REQUIRED_CLAUSES.get(resolved, []))
    seen: list[str] = []
    for heading in headings:
        text = str(heading)
        if text not in seen:
            seen.append(text)
    return seen


def _audit_degraded(state: GraphState) -> bool:
    """True when the audit fell back and its findings cannot be trusted."""
    critique = state.get("critique")
    return bool(isinstance(critique, dict) and critique.get("degraded"))


def _content_digest(state: GraphState) -> str:
    """Digest of the document content for progress/cycle detection (AI-REPAIR-01 AR-07/AR-08).

    The revision counter and generation timestamp are excluded: a candidate that changes only those is the same
    content, and an A -> B -> A cycle must be recognised even though each repair bumps the revision.
    """
    import hashlib
    import json

    sow = dict(state.get("draft_sow") or {})
    sow.pop("revision", None)
    sow.pop("generated_at", None)
    basis = json.dumps({"sow": sow, "blueprint": state.get("blueprint") or {}}, sort_keys=True, default=str)
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()


def _audit_id(*, sow: Any, backlog: Any, calls: list[Any], destinations: list[str], version: int) -> str:
    """A stable audit id bound to this revision's content (#328).

    Unique per (content, revision): the same content and revision produce the same id on every replay; a changed
    document, plan, backlog, destination set or revision produces a different id.
    """
    import hashlib
    import json

    basis = json.dumps(
        {"sow": sow, "backlog": backlog, "calls": calls, "destinations": destinations, "version": version},
        sort_keys=True,
        default=str,
    )
    return f"audit-{hashlib.sha256(basis.encode('utf-8')).hexdigest()[:16]}"


def _snapshot(state: GraphState) -> Snapshot:
    """The canonical snapshot of what this run would publish.

    Built from the SOW, the backlog and the planned calls. Destinations are derived from the
    plan rather than from configuration, so a plan that grew a Notion call while Notion was
    off cannot be approved under the old, narrower description.
    """
    calls = state.get("tool_calls") or []
    destinations = sorted(
        {
            "jira" if str(call.get("tool", "")).startswith("create_jira") else "notion"
            for call in calls
            if str(call.get("tool", "")).startswith(("create_jira", "create_notion"))
        }
    )
    blueprint = state.get("blueprint") or {}
    version = int((state.get("draft_sow") or {}).get("revision") or 0) + 1
    return Snapshot.build(
        sow=state.get("draft_sow"),
        backlog=blueprint,
        plan={"calls": calls},
        destinations=destinations,
        # The revision number is the document's own revision -- never the audit attempt (AI-REPAIR-01 E).
        version=version,
        audit_id=_audit_id(sow=state.get("draft_sow"), backlog=blueprint, calls=calls,
                           destinations=destinations, version=version),
    )


def _repair_decision(*, findings: list[dict[str, Any]], passed: bool, assessments: int, limit: int,
                     current_digest: str, history: list[str]) -> tuple[str, list[str]]:
    """The critic's single routing decision, including the progress rule.

    No correction when the audit passed, when the effective limit is reached, or when the candidate's content
    digest was already assessed (unchanged response, or an A -> B -> A cycle). Otherwise the most severe
    high/critical finding owns the target; a finding without a target goes to Legal.
    """
    updated = [*history, current_digest] if current_digest else list(history)
    if passed or assessments > limit or (current_digest and current_digest in history):
        return "", updated
    for finding in findings:
        if str(finding.get("severity")) in ("high", "critical"):
            candidate = str(finding.get("target_node") or "legal")
            return ("architect" if candidate == "architect" else "legal"), updated
    return "legal", updated


def _terminal(state: GraphState) -> bool:
    return str(state.get("status", "")) in TERMINAL_STATUSES


def make_routers() -> dict[str, Callable[[GraphState], str]]:
    """Build the conditional-edge functions.

    Kept as a factory so the graph builder and the tests share one definition of the
    transition table rather than duplicating the logic.
    """

    def after_triage(state: GraphState) -> str:
        if _terminal(state):
            return "end"
        if str(state.get("status")) == RunStatus.AWAITING_CLARIFICATION.value:
            return "clarify"
        return "architect"

    def after_clarify(state: GraphState) -> str:
        if _terminal(state):
            return "end"
        if str(state.get("status")) == RunStatus.AWAITING_CLARIFICATION.value:
            return "clarify"
        return "architect"

    def after_architect(state: GraphState) -> str:
        return "end" if _terminal(state) else "legal"

    def after_legal(state: GraphState) -> str:
        return "end" if _terminal(state) else "critic"

    def after_critic(state: GraphState) -> str:
        """Self-correction loop: execute the target the critic already persisted in the state.

        The critic decides once (with the session's retry limit) and writes `repair_target`; this router only
        reads it -- no second decision and no global settings here.
        """
        if _terminal(state):
            return "end"
        if bool((state.get("critique") or {}).get("passed")):
            return "plan_tools"
        target = str(state.get("repair_target") or "")
        if target == NodeName.ARCHITECT.value:
            return "architect"
        if target == NodeName.LEGAL.value:
            return "legal"
        return "plan_tools"

    def after_plan_tools(state: GraphState) -> str:
        """The gate that `auto_deploy` used to jump over.

        Release 2.1, R1.4: automatic execution is allowed for dry-run and local export only.
        A live run reaches Jira and Notion through a human decision and nothing else — before
        this, `auto_deploy=True` went from the plan straight to the executor, so a contract
        whose audit had failed could be provisioned in one uninterrupted step.

        Dry-run keeps the shortcut because it writes nothing: requiring a click to validate a
        plan that is thrown away would remove the one operation that is safe by construction.
        """
        if _terminal(state):
            return "end"

        live = state.get("publication_mode", "dry_run") == "live"
        if live:
            return "approval"
        return "tools" if state.get("auto_deploy") else "approval"

    def after_approval(state: GraphState) -> str:
        """A decision recorded in the state is not permission to write.

        The approval node records what a person chose. This router asks the publication policy
        whether that choice still applies to *this* document — an approval granted for version
        3 does not authorise version 4, and the state alone cannot tell the difference.
        """
        if str(state.get("status")) == RunStatus.FAILED.value:
            return "finalize"
        if not state.get("approved"):
            return "finalize"
        decision = state.get("publication") or {}
        return "tools" if decision.get("allowed") else "finalize"

    def after_tools(state: GraphState) -> str:
        return "finalize"

    def after_finalize(state: GraphState) -> str:
        return "end"

    return {
        "after_triage": after_triage,
        "after_clarify": after_clarify,
        "after_architect": after_architect,
        "after_legal": after_legal,
        "after_critic": after_critic,
        "after_plan_tools": after_plan_tools,
        "after_approval": after_approval,
        "after_tools": after_tools,
        "after_finalize": after_finalize,
    }


def is_waiting(state: GraphState) -> bool:
    """True when the graph has handed control back to the human."""
    return str(state.get("status", "")) in WAITING_STATUSES

def _validate_sow(payload: Any) -> SOWDocument | None:
    """Re-validate the drafted contract from graph state, tolerating absence."""
    if not payload:
        return None
    try:
        return SOWDocument.model_validate(payload)
    except Exception:
        return None
