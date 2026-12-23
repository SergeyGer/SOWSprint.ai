"""Accepted/rejected revision consistency across store row, document, checkpoint and restore (Phase 5.5A.2)."""

from __future__ import annotations

from sowsprint.agents import ScopingSession
from sowsprint.agents.nodes import _snapshot
from sowsprint.telemetry import tracker

BRIEF = """# Test Platform
Build a React dashboard for 200 warehouse staff.
Our goal is faster monthly reporting for operations.
Delivery in 8 weeks. Integrate with SAP for shipment events.
Success means 20 percent faster reporting. Budget: EUR 50k."""


def _pass(_state):
    return {"critique": {"passed": True, "quality_score": 1.0, "grounding_ratio": 1.0, "hallucination_score": 0.0,
                         "summary": "Offline scripted fresh audit: PASS.", "findings": [], "degraded": False},
            "events": []}


def _session(settings, mini_pipeline, sid):
    tracker.drop_ledger(sid)
    offline = settings.model_copy(update={"llm_provider": "mock"})
    session = ScopingSession(sid, settings=offline, pipeline=mini_pipeline)
    session.start(BRIEF, jurisdiction="EU")
    return session


def test_accepted_revision_is_working_and_restores_consistently(settings, mini_pipeline) -> None:
    session = _session(settings, mini_pipeline, "pytest-rev-consistency-accepted")
    store, run_id = session.settings.run_store, session.run_id
    baseline = int(store.latest_revision_number(run_id))
    assert session.working_revision_number == baseline, "after start the working revision is the latest non-rejected row"
    session.nodes.critic = _pass
    for _event in session.revise("Clarify the reporting goal in clause 1."):
        pass
    after = baseline + 1
    assert store.latest_revision_number(run_id) == after
    row2 = store.get_revision(run_id, after)
    assert row2 is not None and row2.status == "accepted"
    assert session.working_revision_number == after, "accepted candidate is the working revision"
    assert int(session.last_outcome.sow.revision) == after - 1, "document index stays row-1 (attached-test convention)"
    assert session.last_outcome.sow.model_dump(mode="json") == row2.document, "outcome is the accepted row"
    assert _snapshot(session.state).digest == row2.snapshot_hash, "checkpoint digest matches the accepted row"
    assert session.last_outcome.critique is not None and session.last_outcome.critique.passed is True
    restored = ScopingSession.restore(run_id, settings=session.settings, pipeline=mini_pipeline, session_id="pytest-rev-consistency-restored")
    assert restored.working_revision_number == after
    assert dict(restored.state)["draft_sow"] == row2.document, "restart resumes the accepted revision"


def test_rejected_revision_keeps_the_parent_as_working(settings, mini_pipeline) -> None:
    session = _session(settings, mini_pipeline, "pytest-rev-consistency-rejected")
    store, run_id = session.settings.run_store, session.run_id
    baseline = int(store.latest_revision_number(run_id))
    session.nodes.critic = lambda _state: {"events": []}
    for _event in session.revise("Clarify the reporting goal in clause 1."):
        pass
    candidate_no = baseline + 1
    assert store.latest_revision_number(run_id) == candidate_no
    row2 = store.get_revision(run_id, candidate_no)
    row1 = store.get_revision(run_id, baseline)
    assert row2 is not None and row2.status == "rejected" and row2.audit_passed is None
    assert session.working_revision_number == baseline, "a rejected candidate never becomes the working revision"
    assert session.last_outcome.sow.model_dump(mode="json") == row1.document
    assert "revision_rejected_reason" in dict(session.state)
    restored = ScopingSession.restore(run_id, settings=session.settings, pipeline=mini_pipeline, session_id="pytest-rev-consistency-restored-rej")
    assert restored.working_revision_number == baseline
