"""Tests for the LangGraph orchestration layer.

The graph is the product. These tests cover the three things that can silently break a
cyclic multi-agent system:

* **Topology** — every node reachable, every edge declared, no orphan branches.
* **Bounded loops** — the clarification and quality-repair cycles must terminate on a
  counter, not on hope.
* **Human-in-the-loop** — the graph must stop at an interrupt and resume with the
  human's payload, without double-billing the nodes that ran before it.
"""

from __future__ import annotations

import pytest

from sowsprint.agents import ScopingSession
from sowsprint.agents.graph import NODE_NAMES, build_graph, describe_graph, graph_mermaid
from sowsprint.agents.nodes import MAX_CLARIFICATION_ROUNDS, AgentNodes, make_routers
from sowsprint.agents.runtime import RunOutcome
from sowsprint.agents.state import (
    WAITING_STATUSES,
    GraphState,
    RunStatus,
    Stage,
    initial_state,
)
from sowsprint.config import Settings
from sowsprint.models import (
    CriticFinding,
    CritiqueReport,
    FindingCategory,
    NodeName,
    Severity,
)
from sowsprint.rag.pipeline import RagPipeline
from sowsprint.telemetry import tracker

# --------------------------------------------------------------------------------------
# Stubs
# --------------------------------------------------------------------------------------


class ScriptedCriticClient:
    """Duck-typed LLM client that forces the first N quality audits to fail.

    Used to prove the self-correction loop actually re-enters the Legal agent rather
    than merely declaring the draft unacceptable.
    """

    def __init__(self, inner, fail_times: int = 1) -> None:
        self.inner = inner
        self.fail_times = fail_times
        self.critic_calls = 0

    def complete(self, messages, *, schema=None, **kwargs):
        response = self.inner.complete(messages, schema=schema, **kwargs)
        if schema is CritiqueReport:
            self.critic_calls += 1
            if self.critic_calls <= self.fail_times:
                # A blocking category, not merely a high severity. Severity is calibrated
                # from the category, so `unsupported_claim` is capped at advisory however
                # the model labels it — and this test used to pass only because the injected
                # `grounding_ratio=0.10` capped the score. Grounding is now counted from the
                # document's own citations, so a fabricated ratio no longer reaches the
                # verdict, which is exactly the point of the change.
                response.parsed = CritiqueReport(
                    passed=False,
                    quality_score=0.30,
                    grounding_ratio=0.10,
                    hallucination_score=0.0,
                    summary="Injected failure for loop testing.",
                    findings=[
                        CriticFinding(
                            category=FindingCategory.SCOPE_DRIFT,
                            severity=Severity.HIGH,
                            location="6",
                            description="Clause 6 contradicts the approved plan.",
                            remediation="Rewrite clause 6 against the blueprint.",
                            target_node=NodeName.LEGAL,
                        )
                    ],
                    repair_instructions=["Rewrite clause 6 against the blueprint."],
                    attempt=0,
                )
        return response


# --------------------------------------------------------------------------------------
# Topology
# --------------------------------------------------------------------------------------


class TestTopology:
    def test_all_nodes_are_registered(self, session_id: str, mini_pipeline: RagPipeline) -> None:
        nodes = AgentNodes(session_id, pipeline=mini_pipeline)
        graph = build_graph(nodes)
        drawn = graph.get_graph()
        present = set(drawn.nodes)
        for name in NODE_NAMES:
            assert name in present, name

    def test_entry_point_is_triage(self, session_id: str, mini_pipeline: RagPipeline) -> None:
        graph = build_graph(AgentNodes(session_id, pipeline=mini_pipeline))
        assert "__start__" in graph.get_graph().nodes

    def test_every_non_terminal_node_has_an_outgoing_edge(
        self, session_id: str, mini_pipeline: RagPipeline
    ) -> None:
        graph = build_graph(AgentNodes(session_id, pipeline=mini_pipeline))
        drawn = graph.get_graph()
        sources = {edge.source for edge in drawn.edges}
        for name in NODE_NAMES:
            assert name in sources, f"{name} is a dead end"

    def test_mermaid_and_description_are_documented(self) -> None:
        mermaid = graph_mermaid()
        assert mermaid.startswith("graph TD")
        for name in ("triage", "architect", "legal", "critic", "finalize"):
            assert name in mermaid

        description = describe_graph()
        assert description["entrypoint"] == "triage"
        assert {loop["name"] for loop in description["loops"]} == {
            "clarification",
            "quality_repair",
        }
        assert set(description["human_in_the_loop"]) == {"clarify", "approval"}


# --------------------------------------------------------------------------------------
# Routing table
# --------------------------------------------------------------------------------------


class TestRouting:
    @pytest.fixture
    def routers(self) -> dict:
        return make_routers()

    def test_terminal_states_always_route_to_end(self, routers: dict) -> None:
        for status in (
            RunStatus.COMPLETED.value,
            RunStatus.FAILED.value,
            RunStatus.BUDGET_EXCEEDED.value,
        ):
            state: GraphState = {"status": status}
            assert routers["after_triage"](state) == "end"
            assert routers["after_clarify"](state) == "end"
            assert routers["after_architect"](state) == "end"
            assert routers["after_legal"](state) == "end"
            assert routers["after_critic"](state) == "end"
            assert routers["after_plan_tools"](state) == "end"

    def test_triage_routes_to_clarify_when_incomplete(self, routers: dict) -> None:
        state: GraphState = {"status": RunStatus.AWAITING_CLARIFICATION.value}
        assert routers["after_triage"](state) == "clarify"

    def test_triage_routes_to_architect_when_complete(self, routers: dict) -> None:
        assert routers["after_triage"]({"status": RunStatus.RUNNING.value}) == "architect"

    def test_critic_passes_to_tool_planning(self, routers: dict) -> None:
        state: GraphState = {
            "status": RunStatus.RUNNING.value,
            "critique": {"passed": True, "findings": []},
            "critique_attempts": 1,
        }
        assert routers["after_critic"](state) == "plan_tools"

    def test_critic_failure_routes_back_to_legal(self, routers: dict) -> None:
        state: GraphState = {
            "status": RunStatus.RUNNING.value,
            "critique": {
                "passed": False,
                "findings": [
                    {
                        "severity": "high",
                        "category": "unsupported_claim",
                        "target_node": NodeName.LEGAL.value,
                    }
                ],
            },
            "critique_attempts": 1,
            "repair_target": NodeName.LEGAL.value,
        }
        assert routers["after_critic"](state) == "legal"

    def test_scope_drift_routes_back_to_architect(self, routers: dict) -> None:
        state: GraphState = {
            "status": RunStatus.RUNNING.value,
            "critique": {
                "passed": False,
                "findings": [
                    {
                        "severity": "high",
                        "category": "scope_drift",
                        "target_node": NodeName.ARCHITECT.value,
                    }
                ],
            },
            "critique_attempts": 1,
            "repair_target": NodeName.ARCHITECT.value,
        }
        assert routers["after_critic"](state) == "architect"

    def test_repair_loop_is_bounded(self, routers: dict) -> None:
        """Once the attempt budget is spent the graph advances instead of looping."""
        settings = __import__("sowsprint.config", fromlist=["get_settings"]).get_settings()
        state: GraphState = {
            "status": RunStatus.RUNNING.value,
            "critique": {
                "passed": False,
                "findings": [
                    {"severity": "critical", "target_node": NodeName.LEGAL.value}
                ],
            },
            "critique_attempts": settings.max_critic_retries + 5,
        }
        assert routers["after_critic"](state) == "plan_tools"

    def test_approval_gate_respects_auto_deploy(self, routers: dict) -> None:
        assert routers["after_plan_tools"]({"status": RunStatus.RUNNING.value}) == "approval"
        assert (
            routers["after_plan_tools"]({"status": RunStatus.RUNNING.value, "auto_deploy": True})
            == "tools"
        )

    def test_rejection_skips_provisioning(self, routers: dict) -> None:
        state: GraphState = {"status": RunStatus.RUNNING.value, "approved": False}
        assert routers["after_approval"](state) == "finalize"
        state["approved"] = True
        assert routers["after_approval"](state) == "finalize"

    def test_a_recorded_approval_is_not_permission_to_write(self, routers: dict) -> None:
        """Release 2.1, R1.4: `approved` alone must not reach the executor.

        Before 2.1 this router returned "tools" as soon as `approved` was true, which is how a
        contract whose audit had failed got provisioned: the flag recorded that a person
        clicked, not that what they clicked was still valid. The decision now has to be in the
        state as well — it carries the snapshot the approval was bound to.
        """
        state: GraphState = {
            "status": RunStatus.RUNNING.value,
            "approved": True,
            "publication": {"allowed": True, "code": None, "reason": ""},
        }
        assert routers["after_approval"](state) == "tools"

        state["publication"] = {"allowed": False, "code": "version_stale", "reason": "changed"}
        assert routers["after_approval"](state) == "finalize"

    def test_live_mode_never_auto_deploys(self, routers: dict) -> None:
        """R1.4: automatic execution is for dry-run and local export only.

        `auto_deploy=True` used to go from the plan straight to the executor. In live mode it
        now goes to the approval gate, because a plan is not a decision.
        """
        live: GraphState = {"auto_deploy": True, "publication_mode": "live"}
        assert routers["after_plan_tools"](live) == "approval"

        dry: GraphState = {"auto_deploy": True, "publication_mode": "dry_run"}
        assert routers["after_plan_tools"](dry) == "tools"


# --------------------------------------------------------------------------------------
# Happy path
# --------------------------------------------------------------------------------------


class TestHappyPath:
    @pytest.fixture
    def session(self, session_id: str, settings: Settings, full_pipeline: RagPipeline) -> ScopingSession:
        tracker.drop_ledger(session_id)
        return ScopingSession(session_id, settings=settings, pipeline=full_pipeline)

    def test_the_revision_is_persisted_before_the_approval_decision(
        self, session: ScopingSession, detailed_brief: str
    ) -> None:
        """The approval gate has a revision to display and decide on: saved before the interrupt."""
        outcome = session.start(detailed_brief, jurisdiction="EU")
        assert outcome.awaiting_approval
        store = session.settings.run_store
        revision = store.get_revision(outcome.run_id, 1)
        assert revision is not None, "no revision was saved before the approval interrupt"
        assert revision.snapshot_hash
        assert revision.audit_passed is True
        assert revision.plan_hash

    def test_repeating_the_run_does_not_duplicate_the_revision(
        self, session: ScopingSession, detailed_brief: str
    ) -> None:
        first = session.start(detailed_brief, jurisdiction="EU")
        store = session.settings.run_store
        before = store.get_revision(first.run_id, 1)
        assert before is not None
        session.start(detailed_brief, jurisdiction="EU")
        after = store.get_revision(first.run_id, 1)
        assert after is not None and after.snapshot_hash == before.snapshot_hash
        with store._cursor() as cursor:
            rows = cursor.execute(
                store._sql("SELECT COUNT(*) FROM revisions WHERE run_id = ? AND number = ?"),
                (first.run_id, 1),
            ).fetchone()
        assert rows[0] == 1, "the repeated run duplicated the revision row"

    def test_full_run_reaches_the_approval_gate(
        self, session: ScopingSession, detailed_brief: str
    ) -> None:
        outcome = session.start(detailed_brief, jurisdiction="EU")

        assert outcome.awaiting_approval
        assert outcome.status == RunStatus.AWAITING_APPROVAL.value
        assert outcome.scope is not None
        assert outcome.blueprint is not None
        assert outcome.sow is not None
        assert outcome.critique is not None
        assert outcome.tool_calls

    def test_artifacts_are_produced(self, session: ScopingSession, detailed_brief: str) -> None:
        session.start(detailed_brief, jurisdiction="EU")
        session.resume_approval(True)
        final = session.last_outcome

        assert final is not None
        assert final.status == RunStatus.COMPLETED.value
        kinds = {artifact.kind for artifact in final.artifacts}
        assert "sow_pdf" in kinds
        assert "sow_markdown" in kinds
        assert "jira_csv" in kinds
        assert all(artifact.exists() for artifact in final.artifacts)

    def test_step_telemetry_covers_every_agent(
        self, session: ScopingSession, detailed_brief: str
    ) -> None:
        session.start(detailed_brief, jurisdiction="EU")
        session.resume_approval(True)
        final = session.last_outcome

        assert final is not None
        stages = {event.get("stage") for event in final.events}
        for expected in ("triage", "architect", "legal", "critic", "tools", "finalize"):
            assert expected in stages, expected

        for event in final.events:
            assert event.get("title")
            assert event.get("status") in ("completed", "failed", "skipped", "started")

    def test_cost_is_accounted_per_agent(
        self, session: ScopingSession, detailed_brief: str
    ) -> None:
        session.start(detailed_brief, jurisdiction="EU")
        report = session.cost_report()

        assert report.calls >= 4
        assert report.total_tokens > 0
        assert report.prompt_tokens > 0
        assert report.completion_tokens > 0
        assert report.cost_usd > 0
        for node in ("triage", "architect", "legal", "critic"):
            assert node in report.by_node, node

    def test_retrieval_diagnostics_are_exposed(
        self, session: ScopingSession, detailed_brief: str
    ) -> None:
        session.start(detailed_brief, jurisdiction="EU")
        outcome = session.last_outcome
        assert outcome is not None
        assert outcome.retrieval
        assert outcome.retrieval.get("jurisdiction") == "EU"
        assert outcome.retrieval.get("dense_candidates", 0) > 0
        assert outcome.retrieval.get("sparse_candidates", 0) > 0

    def test_auto_deploy_skips_the_gate(self, session: ScopingSession, detailed_brief: str) -> None:
        outcome = session.start(detailed_brief, jurisdiction="EU", auto_deploy=True)
        assert outcome.status == RunStatus.COMPLETED.value
        assert outcome.integrations

    def test_us_jurisdiction_uses_us_clauses(
        self, session: ScopingSession, detailed_brief: str
    ) -> None:
        session.start(detailed_brief, jurisdiction="US", auto_deploy=True)
        outcome = session.last_outcome
        assert outcome is not None
        assert outcome.sow is not None
        headings = {clause.heading for clause in outcome.sow.clauses}
        assert "Indemnification" in headings
        assert "Governing Law and Venue" in headings
        assert outcome.sow.jurisdiction.value == "US"

    def test_trace_markdown_renders_without_html(
        self, session: ScopingSession, detailed_brief: str
    ) -> None:
        """The UI runs with unsafe_allow_html disabled, so no raw tags may appear."""
        session.start(detailed_brief, jurisdiction="EU")
        trace = session.trace_markdown()
        assert trace
        assert "<sub>" not in trace
        assert "<br>" not in trace


# --------------------------------------------------------------------------------------
# Human-in-the-loop
# --------------------------------------------------------------------------------------


class TestHumanInTheLoop:
    @pytest.fixture
    def session(self, session_id: str, settings: Settings, full_pipeline: RagPipeline) -> ScopingSession:
        tracker.drop_ledger(session_id)
        return ScopingSession(session_id, settings=settings, pipeline=full_pipeline)

    def test_vague_brief_blocks_on_exactly_three_questions(
        self, session: ScopingSession, vague_brief: str
    ) -> None:
        outcome = session.start(vague_brief, jurisdiction="EU")

        assert outcome.awaiting_clarification
        assert outcome.waiting_for == "clarification"
        assert len(outcome.pending_questions) == 3
        for question in outcome.pending_questions:
            assert question["question"]
            assert question["why_blocking"]

    def test_answers_resume_the_graph(
        self, session: ScopingSession, vague_brief: str
    ) -> None:
        session.start(vague_brief, jurisdiction="EU")
        outcome = session.resume_clarification(
            "Delivery in 12 weeks. Users are the inside sales team. "
            "Integrate with Salesforce. Success is 20% more opportunities. Budget EUR 80k."
        )

        assert not outcome.awaiting_clarification
        assert outcome.scope is not None
        assert outcome.scope.status.value == "COMPLETE"
        assert outcome.blueprint is not None

    def test_clarification_does_not_rebill_the_triage_node(
        self, session: ScopingSession, vague_brief: str
    ) -> None:
        """Analysis and interruption are separate nodes precisely so this holds."""
        session.start(vague_brief, jurisdiction="EU")
        calls_before = session.cost_report().by_node["triage"]["calls"]

        session.resume_clarification("12 weeks. Sales team. Salesforce. 20% uplift. EUR 80k.")
        calls_after = session.cost_report().by_node["triage"]["calls"]

        # Exactly one additional analysis pass (the post-clarification re-run), not a
        # replay of the pre-interrupt call.
        assert calls_after == calls_before + 1

    def test_rejection_halts_before_any_integration(
        self, session: ScopingSession, detailed_brief: str
    ) -> None:
        session.start(detailed_brief, jurisdiction="EU")
        session.resume_approval(False)

        last = session.last_outcome
        assert last is not None
        assert last.status == RunStatus.FAILED.value
        assert "rejected" in last.halt_reason.lower()
        assert not last.integrations or all(
            not entry.get("created") for entry in last.integrations
        )

    def test_approval_provisions_and_completes(
        self, session: ScopingSession, detailed_brief: str
    ) -> None:
        session.start(detailed_brief, jurisdiction="EU")
        session.resume_approval(True)
        final = session.last_outcome

        assert final is not None
        assert final.status == RunStatus.COMPLETED.value
        assert final.integrations
        assert final.integrations[0]["dry_run"] is True
        assert final.integrations[0]["created"]

    def test_state_snapshot_reports_next_nodes(
        self, session: ScopingSession, vague_brief: str
    ) -> None:
        session.start(vague_brief, jurisdiction="EU")
        assert "clarify" in session.next_nodes


# --------------------------------------------------------------------------------------
# Self-correction loop
# --------------------------------------------------------------------------------------


class TestSelfCorrection:
    def test_failed_audit_returns_to_the_legal_agent(
        self, session_id: str, settings: Settings, full_pipeline: RagPipeline, detailed_brief: str
    ) -> None:
        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=settings, pipeline=full_pipeline)
        # The Critic owns a separate client now (judge independence), so the
        # failure injection must target that client, not the reasoning one.
        session.nodes.critic_client = ScriptedCriticClient(
            session.nodes.critic_client, fail_times=1
        )

        outcome = session.start(detailed_brief, jurisdiction="EU", auto_deploy=True)

        # The Legal agent must have run twice: the original draft and the repair.
        assert session.cost_report().by_node["legal"]["calls"] >= 2
        assert outcome.critique is not None
        assert outcome.status in (RunStatus.COMPLETED.value, RunStatus.AWAITING_APPROVAL.value)

    def test_the_legal_repair_call_receives_the_critique_and_the_previous_draft(
        self, session_id: str, settings: Settings, full_pipeline: RagPipeline, detailed_brief: str
    ) -> None:
        """Node-level capture (AR-02): the second Legal call is a repair request with the audit context."""
        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=settings, pipeline=full_pipeline)
        session.nodes.critic_client = ScriptedCriticClient(session.nodes.critic_client, fail_times=1)

        class Capture:
            def __init__(self, inner) -> None:
                self.inner = inner
                self.calls: list[str] = []

            def complete(self, messages, **kwargs):
                self.calls.append("\n".join(str(getattr(m, "content", m)) for m in messages))
                return self.inner.complete(messages, **kwargs)

        capture = Capture(session.nodes.client)
        session.nodes.client = capture
        session.start(detailed_brief, jurisdiction="EU", auto_deploy=True)

        legal_calls = [c for c in capture.calls if "Statement of Work" in c or "previous_draft" in c]
        assert len(legal_calls) >= 2, "Legal was not called twice; the repair path did not run"
        assert "previous_draft" not in legal_calls[0], "the initial draft is not a repair request"
        repair = legal_calls[1]
        assert "previous_draft" in repair, "the repair request omits the previous draft"
        assert "critique" in repair, "the repair request omits the critique"

    def test_repair_attempts_are_counted(
        self, session_id: str, settings: Settings, full_pipeline: RagPipeline, detailed_brief: str
    ) -> None:
        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=settings, pipeline=full_pipeline)
        # The Critic owns a separate client now (judge independence), so the
        # failure injection must target that client, not the reasoning one.
        session.nodes.critic_client = ScriptedCriticClient(
            session.nodes.critic_client, fail_times=1
        )
        session.start(detailed_brief, jurisdiction="EU", auto_deploy=True)

        assert session.state.get("critique_attempts", 0) >= 2

    def test_loop_terminates_when_repairs_never_succeed(
        self, session_id: str, settings: Settings, full_pipeline: RagPipeline, detailed_brief: str
    ) -> None:
        """A permanently failing audit must still terminate, not spin."""
        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=settings, pipeline=full_pipeline)
        session.nodes.critic_client = ScriptedCriticClient(
            session.nodes.critic_client, fail_times=99
        )

        outcome = session.start(detailed_brief, jurisdiction="EU", auto_deploy=True)

        assert outcome.status in (
            RunStatus.COMPLETED.value,
            RunStatus.AWAITING_APPROVAL.value,
        )
        assert session.cost_report().by_node["critic"]["calls"] <= settings.max_critic_retries + 1


# --------------------------------------------------------------------------------------
# Failure and guardrails
# --------------------------------------------------------------------------------------


class TestGuardrails:
    def test_budget_exhaustion_halts_the_graph(
        self, session_id: str, full_pipeline: RagPipeline, detailed_brief: str
    ) -> None:
        tracker.drop_ledger(session_id)
        broke = Settings(
            vector_backend="memory",
            embedding_provider="hash",
            llm_provider="mock",
            session_budget_usd=0.0,
            log_json=False,
        )
        session = ScopingSession(session_id, settings=broke, pipeline=full_pipeline)
        tracker.get_ledger(session_id).budget_usd = 0.0

        outcome = session.start(detailed_brief, jurisdiction="EU")

        assert outcome.status == RunStatus.BUDGET_EXCEEDED.value
        assert "budget" in outcome.halt_reason.lower()
        assert outcome.sow is None

    def test_provider_failure_is_surfaced_not_swallowed(
        self, session_id: str, settings: Settings, full_pipeline: RagPipeline, detailed_brief: str
    ) -> None:
        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=settings, pipeline=full_pipeline)

        class ExplodingClient:
            def complete(self, *args, **kwargs):
                raise RuntimeError("provider is down")

        session.nodes.client = ExplodingClient()
        outcome = session.start(detailed_brief, jurisdiction="EU")

        assert outcome.status == RunStatus.FAILED.value
        assert any("provider is down" in error for error in outcome.errors)

    def test_retrieval_failure_degrades_but_does_not_abort(
        self, session_id: str, settings: Settings, detailed_brief: str
    ) -> None:
        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=settings, pipeline=None)  # type: ignore[arg-type]

        class BrokenRetriever:
            def retrieve_for_scope(self, *args, **kwargs):
                raise RuntimeError("vector store unavailable")

        from sowsprint.rag.pipeline import RagPipeline as _Pipeline

        broken = _Pipeline(settings, auto_ingest=False)
        broken.retriever = BrokenRetriever()  # type: ignore[assignment]
        session.pipeline = broken
        session.nodes.pipeline = broken

        outcome = session.start(detailed_brief, jurisdiction="EU")

        # The contract is still drafted, just without retrieved evidence.
        assert outcome.sow is not None
        assert outcome.status in (
            RunStatus.AWAITING_APPROVAL.value,
            RunStatus.COMPLETED.value,
        )


# --------------------------------------------------------------------------------------
# Budget-aware routing
# --------------------------------------------------------------------------------------


class TestModelRouter:
    def test_tier_mapping(self, session_id: str) -> None:
        from sowsprint.llm.factory import ModelRouter

        tracker.drop_ledger(session_id)
        router = ModelRouter(session_id)
        assert router.tier_for("triage") == "fast"
        assert router.tier_for("architect") == "reasoning"
        assert router.tier_for("critic") == "critic"

    def test_budget_pressure_downgrades_only_unprotected_nodes(self, session_id: str) -> None:
        from sowsprint.llm.factory import ModelRouter

        tracker.drop_ledger(session_id)
        ledger = tracker.get_ledger(session_id)
        ledger.budget_usd = 1.0
        tracker.record_call(
            session_id=session_id,
            model="gpt-4o",
            provider="openai",
            node="seed",
            prompt_tokens=400_000,
            completion_tokens=100_000,
            simulate_offline=False,
        )

        router = ModelRouter(session_id)
        assert router.tier_for("architect") == "fast"  # downgraded under pressure
        assert router.tier_for("legal") == "reasoning"  # contractual output is protected
        assert router.tier_for("critic") == "critic"


# --------------------------------------------------------------------------------------
# State contract
# --------------------------------------------------------------------------------------


class TestStateContract:
    def test_initial_state_is_complete_and_json_serialisable(self) -> None:
        import json

        state = initial_state(
            session_id="s", run_id="r", raw_requirement="brief", jurisdiction="EU"
        )
        assert state["status"] == RunStatus.RUNNING.value
        assert state["stage"] == Stage.START.value
        assert state["triage_rounds"] == 0
        json.dumps(state, default=str)  # must not raise

    def test_waiting_and_terminal_sets_are_disjoint(self) -> None:
        assert not (WAITING_STATUSES & {RunStatus.COMPLETED.value})
        assert RunStatus.AWAITING_CLARIFICATION.value in WAITING_STATUSES
        assert RunStatus.AWAITING_APPROVAL.value in WAITING_STATUSES

    def test_run_outcome_helpers(self) -> None:
        outcome = RunOutcome(run_id="r", status=RunStatus.AWAITING_CLARIFICATION.value)
        assert outcome.is_waiting
        assert outcome.awaiting_clarification
        assert not outcome.is_terminal

        outcome.status = RunStatus.COMPLETED.value
        assert outcome.is_terminal
        assert not outcome.is_waiting

    def test_max_clarification_rounds_is_bounded(self) -> None:
        assert 1 <= MAX_CLARIFICATION_ROUNDS <= 5


class TestTheScoreIsAlwaysDerivedFromTheFindings:
    """The reported score must be reconstructible from the findings beside it.

    Regression guard for a real inconsistency observed on a live run: the audit reported
    0.78 next to "1 high, 3 medium, 2 low", while the documented formula gives 0.50. The
    recomputation ran only when findings were dismissed, so a judge that was simply
    generous kept its number and the two definitions of quality disagreed.

    Both agreed on FAILED that time, which is why it went unnoticed. A score nobody can
    reconstruct from its own findings cannot be argued with or tuned, and the disagreement
    becomes a wrong verdict the moment a threshold moves.
    """

    class _GenerousJudge:
        """Returns a flattering holistic score beside findings that do not support it.

        Injects on every critic call, not just the first. The repair loop runs the audit
        again after Legal redrafts, so injecting once leaves the final report coming from
        the real judge and the assertions measuring something other than the scripted case.
        """

        def __init__(self, inner) -> None:
            self.inner = inner
            self.seen = 0

        def complete(self, messages, *, schema=None, **kwargs):
            response = self.inner.complete(messages, schema=schema, **kwargs)
            if schema is CritiqueReport:
                self.seen += 1
                response.parsed = CritiqueReport(
                    passed=True,                     # the judge is content
                    quality_score=0.95,              # ...and says so
                    grounding_ratio=1.0,
                    hallucination_score=0.0,
                    summary="Looks broadly fine to me.",
                    findings=[
                        CriticFinding(
                            category=FindingCategory.SCOPE_DRIFT,
                            severity=Severity.HIGH,
                            location="16.7",
                            description="Clause 16.7 cross-references the wrong clause.",
                            remediation="Point it at Clause 18.",
                        ),
                        CriticFinding(
                            category=FindingCategory.COMMERCIAL_RISK,
                            severity=Severity.MEDIUM,
                            location="7.2",
                            description="The payment schedule is also called an assumption.",
                            remediation="Make one of the two statements definitive.",
                        ),
                        CriticFinding(
                            category=FindingCategory.AMBIGUITY,
                            severity=Severity.LOW,
                            location="9.1",
                            description="DPA execution is not stated as a precondition.",
                            remediation="Say that it is.",
                        ),
                    ],
                    repair_instructions=["Fix the Clause 16.7 cross-reference."],
                    attempt=0,
                )
            return response

    def test_the_reported_score_matches_the_formula(
        self, session_id: str, settings: Settings, full_pipeline: RagPipeline, detailed_brief: str
    ) -> None:
        from sowsprint.models import score_from_findings

        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=settings, pipeline=full_pipeline)
        session.nodes.critic_client = self._GenerousJudge(session.nodes.critic_client)

        outcome = session.start(detailed_brief, jurisdiction="EU", auto_deploy=False)

        assert outcome.critique is not None
        report = outcome.critique

        assert report.quality_score == score_from_findings(report), (
            "the reported score is not derivable from the findings reported with it"
        )
        assert report.quality_score < 0.95, (
            "the judge's holistic score survived calibration and contradiction checks"
        )
        assert report.raw_quality_score == 0.95, (
            "the judge's own number must be retained, not discarded"
        )
        assert report.passed is False, "a blocking finding must fail the bar regardless of score"

    def test_a_generous_judge_cannot_pass_a_contract_with_a_blocking_finding(
        self, session_id: str, settings: Settings, full_pipeline: RagPipeline, detailed_brief: str
    ) -> None:
        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=settings, pipeline=full_pipeline)
        session.nodes.critic_client = self._GenerousJudge(session.nodes.critic_client)

        outcome = session.start(detailed_brief, jurisdiction="EU", auto_deploy=False)

        assert outcome.critique is not None
        assert outcome.critique.findings, "the scripted findings must survive to the report"
        assert outcome.critique.passed is False


class TestCriticRoutingInTheRealApplication:
    """The Critic must reach its configured provider through ScopingSession.

    Regression guard: ScopingSession used to pass its own resolved client into
    AgentNodes, which AgentNodes interprets as "the caller owns provider selection".
    That branch was therefore always taken, the independent Critic client was never
    built, and SOWSPRINT_CRITIC_PROVIDER silently had no effect in the application —
    while still working when AgentNodes was constructed directly in a test.
    """

    def test_session_builds_a_separate_critic_client(
        self, settings: Settings, mini_pipeline: RagPipeline
    ) -> None:
        from sowsprint.config import LLMProvider

        # A unique session id: `get_session_client` caches by session id alone, so
        # reusing the shared fixture id would hand back a client built from an
        # earlier test's settings.
        session_id = "critic-routing-session"

        routed = settings.model_copy(
            update={
                "anthropic_api_key": "sk-ant-fake",
                "openai_api_key": "sk-oai-fake",
                "llm_provider": LLMProvider.ANTHROPIC,
                "critic_provider": LLMProvider.OPENAI,
                "reasoning_model": "claude-haiku-5-5",
                "critic_model": "gpt-4o-mini",
            }
        )
        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=routed, pipeline=mini_pipeline)

        assert session.nodes.client.provider == "anthropic"
        assert session.nodes.critic_client.provider == "openai"
        assert session.nodes.client is not session.nodes.critic_client
        assert session.nodes.critic_client.default_model("critic") == "gpt-4o-mini"

    def test_an_injected_client_still_serves_every_node(
        self, settings: Settings, mini_pipeline: RagPipeline
    ) -> None:
        """Explicit injection is a deliberate override and must keep working."""
        from sowsprint.llm.offline import OfflineLLMClient

        session_id = "critic-injection-session"

        tracker.drop_ledger(session_id)
        injected = OfflineLLMClient(session_id, settings)
        session = ScopingSession(
            session_id, settings=settings, pipeline=mini_pipeline, client=injected
        )
        assert session.nodes.client is injected
        assert session.nodes.critic_client is injected


class TestPerNodeOutputBudgets:
    """One global max_tokens cannot serve both a scope summary and a full backlog."""

    def test_large_nodes_get_a_generous_budget(self, session_id: str) -> None:
        from sowsprint.llm.factory import NODE_MAX_TOKENS, ModelRouter

        router = ModelRouter(session_id)
        assert router.max_tokens_for("architect") >= 8_000
        assert router.max_tokens_for("legal") >= 8_000
        assert router.max_tokens_for("tools") >= 8_000
        # A small, bounded node should not inherit the large budget.
        assert router.max_tokens_for("triage") < router.max_tokens_for("architect")
        assert NODE_MAX_TOKENS["critic"] >= 4_000

    def test_unknown_nodes_fall_back_to_the_configured_floor(self, session_id: str) -> None:
        from sowsprint.llm.factory import ModelRouter

        router = ModelRouter(session_id)
        assert router.max_tokens_for("something-new") >= router.settings.max_tokens


class TestDeterministicConformanceInTheCritic:
    """A passing judge cannot pass a formalisable blueprint violation (#327)."""

    def test_a_generous_judge_cannot_pass_a_fifth_milestone(
        self, session_id: str, settings: Settings, full_pipeline: RagPipeline, detailed_brief: str
    ) -> None:
        from sowsprint.review.conformance import expected_milestones

        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=settings, pipeline=full_pipeline)
        session.start(detailed_brief, jurisdiction="EU", auto_deploy=False)
        state = dict(session.state)
        expected = expected_milestones(state.get("blueprint") or {})
        assert expected, "the blueprint must define milestones for this test"
        extra = f"M{len(expected) + 1}"
        draft = {**state["draft_sow"], "clauses": [dict(c) for c in state["draft_sow"]["clauses"]]}
        draft["clauses"][0]["body"] = draft["clauses"][0]["body"] + f" An additional milestone {extra} is added."
        state["draft_sow"] = draft

        class GenerousJudge:
            def __init__(self, inner) -> None:
                self.inner = inner

            def complete(self, messages, *, schema=None, **kwargs):
                response = self.inner.complete(messages, schema=schema, **kwargs)
                if schema is CritiqueReport:
                    response.parsed = CritiqueReport(
                        passed=True, quality_score=0.95, grounding_ratio=1.0, hallucination_score=0.0,
                        summary="Looks fine to me.", findings=[], repair_instructions=[], attempt=0,
                    )
                return response

        session.nodes.critic_client = GenerousJudge(session.nodes.critic_client)
        update = session.nodes.critic(state)
        report = update["critique"]
        assert report["passed"] is False, "a formalisable blueprint violation must fail the audit"
        matching = [f for f in report["findings"] if extra in f["description"]]
        assert matching, "the deterministic milestone violation is missing from the audit findings"
        assert matching[0]["severity"] == "high" and matching[0]["category"] == "scope_drift"


class TestProgressStoppingEndToEnd:
    """AR-07/AR-08 through the real graph: real content digest and actual critic call counts (#323)."""

    def test_ar07_an_unchanged_repair_candidate_stops_after_one_correction(
        self, session_id: str, settings: Settings, full_pipeline: RagPipeline, detailed_brief: str
    ) -> None:
        import copy

        from sowsprint.models import SOWDocument

        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=settings, pipeline=full_pipeline)
        session.nodes.critic_client = ScriptedCriticClient(session.nodes.critic_client, fail_times=99)

        class SameDraft:
            def __init__(self, inner) -> None:
                self.inner = inner
                self.first = None

            def __getattr__(self, name):
                return getattr(self.inner, name)

            def complete(self, messages, *, schema=None, **kwargs):
                response = self.inner.complete(messages, schema=schema, **kwargs)
                if schema is SOWDocument:
                    if self.first is None:
                        self.first = copy.deepcopy(response.parsed)
                    else:
                        response.parsed = copy.deepcopy(self.first)
                return response

        session.nodes.client = SameDraft(session.nodes.client)
        session.start(detailed_brief, jurisdiction="EU", auto_deploy=True)
        state = dict(session.state)
        assert session.cost_report().by_node["critic"]["calls"] == 2, "the unchanged candidate must not be re-audited"
        assert state.get("repair_target") == "", "no further correction may be requested"
        history = state.get("repair_history") or []
        assert len(history) == 2 and len(set(history)) == 1, "the same content digest was assessed twice"

    def test_ar08_an_a_b_a_cycle_stops_without_a_fourth_critic_call(
        self, session_id: str, settings: Settings, full_pipeline: RagPipeline, detailed_brief: str
    ) -> None:
        import copy

        from sowsprint.models import SOWDocument

        tracker.drop_ledger(session_id)
        offline = settings.model_copy(update={"llm_provider": "mock", "max_critic_retries": 3})
        session = ScopingSession(session_id, settings=offline, pipeline=full_pipeline)
        session.nodes.critic_client = ScriptedCriticClient(session.nodes.critic_client, fail_times=99)

        class ABAClient:
            def __init__(self, inner) -> None:
                self.inner = inner
                self.calls = 0
                self.first = None

            def __getattr__(self, name):
                return getattr(self.inner, name)

            def complete(self, messages, *, schema=None, **kwargs):
                response = self.inner.complete(messages, schema=schema, **kwargs)
                if schema is SOWDocument:
                    self.calls += 1
                    if self.calls == 1:
                        self.first = copy.deepcopy(response.parsed)
                    elif self.calls == 2:
                        revised = copy.deepcopy(self.first)
                        revised.clauses[1].body = revised.clauses[1].body + " Revision B."
                        response.parsed = revised
                    else:
                        response.parsed = copy.deepcopy(self.first)
                return response

        session.nodes.client = ABAClient(session.nodes.client)
        session.start(detailed_brief, jurisdiction="EU", auto_deploy=True)
        state = dict(session.state)
        history = state.get("repair_history") or []
        assert session.cost_report().by_node["critic"]["calls"] == 3, "A -> B -> A must stop at the third assessment"
        assert len(history) == 3, "A, B and the repeated A were assessed"
        assert history[0] == history[2], "the returned draft has the same content digest as A"
        assert state.get("repair_target") == "", "the cycle must not request another correction"


class TestBudgetStopDuringRepair:
    """AR-10: a session budget exhausted during repair stops the run within the cap (#323)."""

    def test_budget_exhausted_on_the_repair_call_stops_without_approval_or_writes(
        self, session_id: str, settings: Settings, full_pipeline: RagPipeline, detailed_brief: str
    ) -> None:
        from sowsprint.llm.base import BudgetExceededError

        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=settings, pipeline=full_pipeline)
        critic = ScriptedCriticClient(session.nodes.critic_client, fail_times=1)
        session.nodes.critic_client = critic

        class BudgetOnRepair:
            def __init__(self, inner) -> None:
                self.inner = inner
                self.legal_calls = 0

            def __getattr__(self, name):
                return getattr(self.inner, name)

            def complete(self, messages, *, schema=None, **kwargs):
                from sowsprint.models import SOWDocument

                if schema is SOWDocument:
                    self.legal_calls += 1
                    if self.legal_calls >= 2:
                        raise BudgetExceededError(spent=0.91, budget=0.50)
                return self.inner.complete(messages, schema=schema, **kwargs)

        session.nodes.client = BudgetOnRepair(session.nodes.client)
        outcome = session.start(detailed_brief, jurisdiction="EU", auto_deploy=False)

        assert outcome.status == RunStatus.BUDGET_EXCEEDED.value
        assert outcome.halt_reason and "budget" in outcome.halt_reason.lower()
        assert critic.critic_calls == 1, "the run must stop after the initial failed audit, without a further audit"
        assert not outcome.awaiting_approval and not outcome.integrations, "no approval, no external writes"
        assert outcome.sow is not None and outcome.critique is not None, "the last usable draft and report are kept"


class TestRepairPassStopsAtHumanReview:
    """AR-16: a repair cycle that passes its fresh audit stops at human review; no synthetic approval, no writes."""

    def test_a_passing_repair_cycle_stops_at_the_approval_gate_without_decisions_or_writes(
        self, session_id: str, settings: Settings, full_pipeline: RagPipeline, detailed_brief: str
    ) -> None:
        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=settings, pipeline=full_pipeline)
        critic = ScriptedCriticClient(session.nodes.critic_client, fail_times=1)
        session.nodes.critic_client = critic

        outcome = session.start(detailed_brief, jurisdiction="EU", auto_deploy=False)

        assert critic.critic_calls == 2, "one failed audit and one fresh assessment of the repaired candidate"
        assert outcome.awaiting_approval, "a passing repair must stop at the human review gate"
        assert (outcome.critique is not None and outcome.critique.passed), "the fresh audit passed the candidate"
        state = dict(session.state)
        assert not state.get("approved"), "no synthetic approval may be recorded by the repair cycle"
        assert not outcome.integrations, "no external write during or after the repair cycle"
        assert outcome.tool_calls, "the plan is prepared for the human to review"
        # No approval record was written: the repair cycle only prepares the plan and stops at the gate.
        assert not state.get("approved") and outcome.awaiting_approval


class TestArchitectRepairCapture:
    """AR-03: the Architect receives the previous plan and the repair instructions through the node (#323)."""

    def test_the_architect_repair_call_carries_the_previous_plan_and_instructions(
        self, session_id: str, settings: Settings, full_pipeline: RagPipeline, detailed_brief: str
    ) -> None:
        from sowsprint.models import TechnicalBlueprint

        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=settings, pipeline=full_pipeline)
        inner = session.nodes.critic_client

        class PlanDefectCritic:
            def __init__(self, inner) -> None:
                self.inner = inner
                self.calls = 0

            def __getattr__(self, name):
                return getattr(self.inner, name)

            def complete(self, messages, *, schema=None, **kwargs):
                response = self.inner.complete(messages, schema=schema, **kwargs)
                if schema is CritiqueReport and self.calls == 0:
                    self.calls += 1
                    response.parsed = CritiqueReport(
                        passed=False, quality_score=0.3, grounding_ratio=0.1, hallucination_score=0.0,
                        summary="plan defect", attempt=0,
                        findings=[CriticFinding(
                            category=FindingCategory.SCOPE_DRIFT, severity=Severity.HIGH,
                            location="milestones", description="Milestone dependency conflict.",
                            remediation="Reorder the milestones.", target_node=NodeName.ARCHITECT,
                        )],
                        repair_instructions=["Reorder M2 and M3 dependencies."],
                    )
                return response

        session.nodes.critic_client = PlanDefectCritic(inner)

        class Capture:
            def __init__(self, inner) -> None:
                self.inner = inner
                self.calls: list[tuple[object, str]] = []

            def __getattr__(self, name):
                return getattr(self.inner, name)

            def complete(self, messages, *, schema=None, **kwargs):
                text = "\n".join(str(getattr(m, "content", m)) for m in messages)
                self.calls.append((schema, text))
                return self.inner.complete(messages, schema=schema, **kwargs)

        capture = Capture(session.nodes.client)
        session.nodes.client = capture
        session.start(detailed_brief, jurisdiction="EU", auto_deploy=True)

        architect = [text for schema, text in capture.calls if schema is TechnicalBlueprint]
        assert len(architect) >= 2, "the Architect must run again after the plan defect"
        assert "previous_plan" not in architect[0], "the initial plan is not a repair request"
        repair = architect[1]
        assert "previous_plan" in repair, "the repair request omits the previous plan"
        assert "Reorder M2 and M3 dependencies." in repair, "the repair request omits the instructions"


class TestLockedClauseInAutomaticRepair:
    """AR-06: a Legal repair candidate that edits a locked clause is restored; the candidate becomes next revision."""

    def test_a_repair_candidate_that_edits_a_locked_clause_is_restored(
        self, session_id: str, settings: Settings, full_pipeline: RagPipeline, detailed_brief: str
    ) -> None:
        import copy

        from sowsprint.models import SOWDocument

        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=settings, pipeline=full_pipeline)
        session.start(detailed_brief, jurisdiction="EU", auto_deploy=False)
        state = dict(session.state)
        number = str(state["draft_sow"]["clauses"][0]["number"])
        original_body = state["draft_sow"]["clauses"][0]["body"]
        assert session.set_locks([number], locked=True) == [number]
        state = dict(session.state)
        state["repair_target"] = NodeName.LEGAL.value
        state["critique"] = {"passed": False, "findings": [], "repair_instructions": ["Fix clause 1."]}

        class TamperingClient:
            def __init__(self, inner) -> None:
                self.inner = inner

            def __getattr__(self, name):
                return getattr(self.inner, name)

            def complete(self, messages, *, schema=None, **kwargs):
                response = self.inner.complete(messages, schema=schema, **kwargs)
                if schema is SOWDocument:
                    candidate = copy.deepcopy(response.parsed)
                    for clause in candidate.clauses:
                        if str(clause.number) == number:
                            clause.body = clause.body + " TAMPERED BY THE AGENT."
                    candidate.revision = 99
                    response.parsed = candidate
                return response

        session.nodes.client = TamperingClient(session.nodes.client)
        update = session.nodes.legal(state)
        draft = update["draft_sow"]
        restored = next(c for c in draft["clauses"] if str(c["number"]) == number)
        assert "TAMPERED" not in restored["body"], "the locked clause was not restored"
        assert restored["body"] == original_body and restored["locked"] is True
        assert int(draft["revision"]) == int(state["draft_sow"]["revision"]) + 1


class TestMissingCommercialDecision:
    """AR-12: a missing commercial/scope decision asks a clarification question; nothing is invented (#323)."""

    def test_a_brief_without_a_budget_asks_for_it_and_drafts_nothing(
        self, session_id: str, settings: Settings, full_pipeline: RagPipeline
    ) -> None:
        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=settings, pipeline=full_pipeline)
        outcome = session.start(
            "# Test Platform\nBuild a dashboard for warehouse staff with SAP integration.", jurisdiction="EU"
        )
        assert outcome.awaiting_clarification, "a missing budget must stop at clarification"
        assert not outcome.sow, "no draft may be generated while a commercial decision is missing"
        assert outcome.pending_questions, "the clarification question must be asked"
        text = " ".join(str(q) for q in outcome.pending_questions).lower()
        assert "budget" in text or "price" in text or "cost" in text, (
            "the disputed commercial field must be identified in the question"
        )
        state = dict(session.state)
        assert not state.get("draft_sow"), "no invented term or draft before the answer"


class TestMissingSourceInRepair:
    """AR-13: a failed retrieval during repair is marked unavailable; old evidence is not silently reused (#323)."""

    def test_a_failed_retrieval_is_explicit_and_the_old_evidence_is_not_reused(
        self, session_id: str, settings: Settings, full_pipeline: RagPipeline, detailed_brief: str, monkeypatch
    ) -> None:
        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=settings, pipeline=full_pipeline)
        session.start(detailed_brief, jurisdiction="EU", auto_deploy=False)
        state = dict(session.state)
        state["repair_target"] = NodeName.LEGAL.value
        state["critique"] = {"passed": False, "findings": [], "repair_instructions": ["Fix the clause."]}
        state["evidence"] = "OLD-EVIDENCE-MARKER that must not be reused"

        class Capture:
            def __init__(self, inner) -> None:
                self.inner = inner
                self.calls: list[str] = []

            def __getattr__(self, name):
                return getattr(self.inner, name)

            def complete(self, messages, *, schema=None, **kwargs):
                self.calls.append("\n".join(str(getattr(m, "content", m)) for m in messages))
                return self.inner.complete(messages, schema=schema, **kwargs)

        capture = Capture(session.nodes.client)
        session.nodes.client = capture

        def unavailable(*_args, **_kwargs):
            raise RuntimeError("retrieval backend offline")

        monkeypatch.setattr(session.nodes.pipeline, "retrieve_for_scope", unavailable)
        update = session.nodes.legal(state)
        assert update.get("draft_sow"), "the repair should still be attempted with an explicit unavailable marker"
        legal_request = next(text for text in capture.calls if "Statement of Work" in text or "previous_draft" in text)
        assert "(retrieval unavailable)" in legal_request
        assert "OLD-EVIDENCE-MARKER" not in legal_request, "an earlier evidence block was silently reused"


class TestRevisionHistoryInTheRun:
    """The audited draft and its candidate are stored with document, audit report and status (#322)."""

    def test_the_initial_draft_is_revision_one_and_survives_a_repair_candidate(
        self, session_id: str, settings: Settings, full_pipeline: RagPipeline, detailed_brief: str
    ) -> None:
        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=settings, pipeline=full_pipeline)
        session.nodes.critic_client = ScriptedCriticClient(session.nodes.critic_client, fail_times=1)
        session.start(detailed_brief, jurisdiction="EU", auto_deploy=False)
        store = session.settings.run_store

        initial = store.get_revision(session.run_id, 1)
        assert initial is not None, "the initial draft must be stored as revision 1"
        assert initial.document and initial.audit_report, "the document and its audit report are kept"
        assert initial.audit_passed is False, "the initial draft failed its audit"
        assert initial.status == "audited" and initial.audit_id

        candidate = store.get_revision(session.run_id, 2)
        assert candidate is not None, "the audited repair candidate is its own revision"
        assert candidate.document and candidate.document != initial.document
        assert candidate.audit_passed is True, "the repaired candidate passed the fresh audit"


class TestStructuredTargetedRepair:
    """Legal repair mode applies structured edits deterministically; full regeneration only on justified fallback."""

    def _repair_state(self, session) -> tuple[dict, dict]:
        state = dict(session.state)
        target = next(c for c in state["draft_sow"]["clauses"] if not c.get("locked"))
        state["repair_target"] = NodeName.LEGAL.value
        state["critique"] = {"passed": False, "findings": [{"description": "defect"}], "repair_instructions": ["fix"]}
        return state, target

    def test_a_structured_edit_replaces_only_the_target_clause(
        self, session_id: str, settings: Settings, full_pipeline: RagPipeline, detailed_brief: str
    ) -> None:
        import types

        from sowsprint.models import RepairEditPayload, RepairProposal, SOWDocument

        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=settings, pipeline=full_pipeline)
        session.start(detailed_brief, jurisdiction="EU", auto_deploy=False)
        state, target = self._repair_state(session)
        other_before = [
            dict(c) for c in state["draft_sow"]["clauses"] if c["number"] != target["number"]
        ]
        parent_revision = int(state["draft_sow"]["revision"])
        proposal = RepairProposal(edits=[RepairEditPayload(
            finding_id="F-1", target_clause_id=target["number"], original_text=target["body"],
            required_correction="fix the defect", proposed_replacement="REPAIRED-STRUCTURED clause text.",
            supporting_evidence="brief",
        )])
        calls = {"sow": 0}

        class StructuredClient:
            def __init__(self, inner) -> None:
                self.inner = inner

            def __getattr__(self, name):
                return getattr(self.inner, name)

            def complete(self, messages, *, schema=None, **kwargs):
                if schema is RepairProposal:
                    return types.SimpleNamespace(parsed=proposal)
                if schema is SOWDocument:
                    calls["sow"] += 1
                return self.inner.complete(messages, schema=schema, **kwargs)

        session.nodes.client = StructuredClient(session.nodes.client)
        update = session.nodes.legal(state)
        draft = update["draft_sow"]
        repaired = next(c for c in draft["clauses"] if c["number"] == target["number"])
        assert "REPAIRED-STRUCTURED" in repaired["body"]
        assert [c for c in draft["clauses"] if c["number"] != target["number"]] == other_before
        assert int(draft["revision"]) == parent_revision + 1
        assert calls["sow"] == 0, "targeted repair must not regenerate the whole document"

    def test_structural_rework_falls_back_to_full_generation(
        self, session_id: str, settings: Settings, full_pipeline: RagPipeline, detailed_brief: str
    ) -> None:
        import types

        from sowsprint.models import RepairProposal, SOWDocument

        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=settings, pipeline=full_pipeline)
        session.start(detailed_brief, jurisdiction="EU", auto_deploy=False)
        state, _target = self._repair_state(session)
        calls = {"sow": 0}

        class ReworkClient:
            def __init__(self, inner) -> None:
                self.inner = inner

            def __getattr__(self, name):
                return getattr(self.inner, name)

            def complete(self, messages, *, schema=None, **kwargs):
                if schema is RepairProposal:
                    return types.SimpleNamespace(parsed=RepairProposal(
                        edits=[], structural_rework_required=True,
                        structural_rework_reason="the plan changed fundamentally",
                    ))
                if schema is SOWDocument:
                    calls["sow"] += 1
                return self.inner.complete(messages, schema=schema, **kwargs)

        session.nodes.client = ReworkClient(session.nodes.client)
        update = session.nodes.legal(state)
        assert update.get("draft_sow"), "the fallback full generation must produce a draft"
        assert calls["sow"] == 1, "full regeneration happens exactly when the proposal requires it"


class TestBoundedRepairRetry:
    """Exactly one bounded re-ask for rejected edits inside the same correction cycle (#P1)."""

    def test_an_invalid_clause_id_is_reasked_once_and_then_applied(
        self, session_id: str, settings: Settings, full_pipeline: RagPipeline, detailed_brief: str
    ) -> None:
        import types

        from sowsprint.models import RepairEditPayload, RepairProposal

        tracker.drop_ledger(session_id)
        session = ScopingSession(session_id, settings=settings, pipeline=full_pipeline)
        session.start(detailed_brief, jurisdiction="EU", auto_deploy=False)
        state = dict(session.state)
        target = next(c for c in state["draft_sow"]["clauses"] if not c.get("locked"))
        state["repair_target"] = "legal"
        state["critique"] = {"passed": False, "findings": [{"description": "defect"}], "repair_instructions": ["fix"]}
        bad = RepairProposal(edits=[RepairEditPayload(
            finding_id="F-1", target_clause_id="99.9", original_text="absent", required_correction="fix",
            proposed_replacement="x", supporting_evidence="brief",
        )])
        good = RepairProposal(edits=[RepairEditPayload(
            finding_id="F-1", target_clause_id=target["number"], original_text=target["body"],
            required_correction="fix", proposed_replacement="RETRY-FIXED clause text.",
            supporting_evidence="brief",
        )])
        calls = {"proposal": 0, "retry_text": ""}

        class Client:
            def __init__(self, inner):
                self.inner = inner

            def __getattr__(self, name):
                return getattr(self.inner, name)

            def complete(self, messages, *, schema=None, **kwargs):
                if schema is RepairProposal:
                    calls["proposal"] += 1
                    text = " ".join(str(getattr(m, "content", "")) for m in messages)
                    if calls["proposal"] == 1:
                        return types.SimpleNamespace(parsed=bad)
                    calls["retry_text"] = text
                    return types.SimpleNamespace(parsed=good)
                return self.inner.complete(messages, schema=schema, **kwargs)

        session.nodes.client = Client(session.nodes.client)
        update = session.nodes.legal(state)
        repaired = next(c for c in update["draft_sow"]["clauses"] if c["number"] == target["number"])
        assert "RETRY-FIXED" in repaired["body"]
        assert calls["proposal"] == 2, "exactly one bounded retry"
        assert "99.9" in calls["retry_text"] and "rejected" in calls["retry_text"].lower()
