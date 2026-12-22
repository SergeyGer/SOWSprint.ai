"""Phase 5.1: Rejected -> Rejected -> Rejected at full-graph level, with restart."""

from __future__ import annotations

from sowsprint.agents import ScopingSession
from sowsprint.models import CriticFinding, CritiqueReport, FindingCategory, NodeName, Severity
from sowsprint.telemetry import tracker

A = "The notice period in clause 1 contradicts the approved plan."
B = "The liability cap in clause 1 contradicts the approved plan."
C = "The data retention period in clause 1 contradicts the approved plan."
D = "The service credit regime in clause 1 contradicts the approved plan."


def _finding(text: str) -> CriticFinding:
    return CriticFinding(
        category=FindingCategory.SCOPE_DRIFT, severity=Severity.HIGH, location="1", description=text,
        remediation="Rewrite clause 1 against the blueprint.", target_node=NodeName.LEGAL,
    )


class ThreeRejectionsClient:
    """Full-graph scripted critic: initial audit plus three candidates, each adding a new blocker relative to parent."""

    def __init__(self, inner) -> None:
        self.inner = inner
        self.calls = 0

    def complete(self, messages, *, schema=None, **kwargs):
        response = self.inner.complete(messages, schema=schema, **kwargs)
        if schema is CritiqueReport:
            self.calls += 1
            cumulative = {
                1: [A],
                2: [A, B],
                3: [A, B, C],
                4: [A, B, C, D],
            }
            text_list = cumulative.get(self.calls, [A, B, C, D])
            response.parsed = CritiqueReport(
                passed=False, quality_score=0.2, grounding_ratio=0.2, hallucination_score=0.0,
                summary=f"Injected rejection audit #{self.calls}.",
                findings=[_finding(t) for t in text_list],
                repair_instructions=[f"Address the findings (pass {self.calls})."],
                attempt=self.calls - 1,
            )
        return response


def test_three_consecutive_graph_rejections_keep_history_and_restart(settings, full_pipeline, detailed_brief) -> None:
    tracker.drop_ledger("pytest-phase51-graph")
    offline = settings.model_copy(update={"llm_provider": "mock", "max_critic_retries": 3})
    session = ScopingSession("pytest-phase51-graph", settings=offline, pipeline=full_pipeline)
    client = ThreeRejectionsClient(session.nodes.critic_client)
    session.nodes.critic_client = client

    outcome = session.start(detailed_brief, jurisdiction="EU", auto_deploy=False)
    state = dict(session.state)
    store = session.settings.run_store
    run_id = session.run_id

    assert not state.get("approved"), "a failed audit can never be approved"
    assert not outcome.integrations, "no external write"
    rows = {}
    for number in range(1, int(store.latest_revision_number(run_id)) + 1):
        row = store.get_revision(run_id, number)
        if row is not None:
            rows[number] = row
    rejected = [row for row in rows.values() if row.status == "rejected"]
    assert len(rejected) >= 2, f"expected consecutive rejections in history, got {[(r.number, r.status) for r in rows.values()]}"
    # The initial accepted revision is never rejected and is the working parent of every rejected candidate.
    base = rows[1]
    assert base.status != "rejected"
    for row in rejected:
        assert row.parent_number == 1, f"revision {row.number} points at {row.parent_number}, expected the working parent 1"
        assert row.parent_digest == base.snapshot_hash
        assert row.reason, "a rejected candidate keeps its reason"
    numbers = sorted(rows)
    assert len(numbers) == len(set(numbers)) and max(numbers) >= 3, "each candidate keeps a unique revision number"

    # Restart: a new process reads the same history; rejected rows stay rejected and excluded from the working base.
    restored = ScopingSession.restore(run_id, settings=offline, pipeline=full_pipeline,
                                      session_id="pytest-phase51-graph")
    restored_state = dict(restored.state)
    assert restored_state.get("approved") in (None, False)
    for row in rejected:
        again = store.get_revision(run_id, row.number)
        assert again is not None and again.status == "rejected" and again.parent_number == 1
    assert store.get_revision(run_id, 1).status != "rejected"
