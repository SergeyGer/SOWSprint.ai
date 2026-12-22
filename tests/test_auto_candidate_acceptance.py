"""Automatic Candidate Acceptance at approval time (#P1.4)."""

from __future__ import annotations

from sowsprint.agents import ScopingSession
from sowsprint.storage.store import RevisionRecord

PARENT_DOC = {
    "revision": 0,
    "clauses": [
        {"number": "3.1", "heading": "Delivery", "body": "Delivery is in five milestones M1 to M5.", "locked": False},
        {"number": "9.1", "heading": "Data", "body": "Personal data is not processed.", "locked": True},
    ],
}
CANDIDATE_DOC = {
    "revision": 1,
    "clauses": [
        {"number": "3.1", "heading": "Delivery", "body": "Delivery is in four milestones M1 to M4.", "locked": False},
        {"number": "9.1", "heading": "Data", "body": "Personal data is not processed.", "locked": True},
    ],
}
BLOCKER = {"severity": "high", "location": "Clause 3.1", "description": "M5 does not exist in the plan"}


def _setup(settings, mini_pipeline):
    session = ScopingSession("pytest-auto-accept", settings=settings, pipeline=mini_pipeline)
    run_id = "run-auto-accept-test"
    store = settings.run_store
    store.save_revision(RevisionRecord(
        run_id=run_id, number=1, snapshot_hash="p" * 64, audit_passed=False,
        audit_report={"passed": False, "findings": [BLOCKER]}, document=PARENT_DOC,
    ))
    store.save_revision(RevisionRecord(
        run_id=run_id, number=2, snapshot_hash="c" * 64, audit_passed=False,
        audit_report={"passed": False, "findings": []}, document=CANDIDATE_DOC, status="audited",
    ))
    return session.nodes, store, run_id


def _state(run_id: str, critique: dict, document: dict | None = None) -> dict:
    return {"run_id": run_id, "draft_sow": document or CANDIDATE_DOC, "critique": critique}


def _critique(passed: bool, findings: list[dict]) -> dict:
    return {"passed": passed, "findings": findings, "summary": "fresh audit"}


def test_a_candidate_that_removes_the_blocker_with_a_fresh_pass_is_accepted(settings, mini_pipeline) -> None:
    nodes, store, run_id = _setup(settings, mini_pipeline)
    stored = store.get_revision(run_id, 2)
    updated = nodes._record_candidate_acceptance(_state(run_id, _critique(True, [])), stored)
    assert updated is not None and updated.status == "accepted" and updated.reason
    assert store.get_revision(run_id, 2).status == "accepted"


def test_a_candidate_that_keeps_the_blocker_is_rejected_and_stays_in_history(settings, mini_pipeline) -> None:
    nodes, store, run_id = _setup(settings, mini_pipeline)
    stored = store.get_revision(run_id, 2)
    updated = nodes._record_candidate_acceptance(_state(run_id, _critique(False, [BLOCKER])), stored)
    assert updated is not None and updated.status == "rejected"
    assert "blocking" in updated.reason.lower() or "defect" in updated.reason.lower()
    parent = store.get_revision(run_id, 1)
    assert parent is not None and parent.status != "rejected", "the parent remains the current revision"


def test_a_candidate_that_breaks_a_locked_clause_is_rejected(settings, mini_pipeline) -> None:
    nodes, store, run_id = _setup(settings, mini_pipeline)
    broken = dict(CANDIDATE_DOC)
    broken["clauses"] = [dict(CANDIDATE_DOC["clauses"][0]),
                         {**CANDIDATE_DOC["clauses"][1], "body": "Personal data is processed."}]
    stored = store.get_revision(run_id, 2)
    updated = nodes._record_candidate_acceptance(_state(run_id, _critique(True, []), broken), stored)
    assert updated is not None and updated.status == "rejected"
    assert "protected" in updated.reason.lower() or "lock" in updated.reason.lower()


def test_an_initial_draft_is_not_a_candidate(settings, mini_pipeline) -> None:
    nodes, store, run_id = _setup(settings, mini_pipeline)
    stored = store.get_revision(run_id, 2)
    initial = _state(run_id, _critique(True, []), {**CANDIDATE_DOC, "revision": 0})
    assert nodes._record_candidate_acceptance(initial, stored) is stored
    assert store.get_revision(run_id, 2).status == "audited"


def test_the_decision_is_recorded_right_after_the_fresh_audit_in_the_cycle(settings, mini_pipeline) -> None:
    import types

    nodes, store, run_id = _setup(settings, mini_pipeline)
    report = types.SimpleNamespace(
        passed=True, model_dump=lambda mode="json": {"passed": True, "findings": [], "summary": "fresh audit"}
    )
    state = {"run_id": run_id, "draft_sow": CANDIDATE_DOC, "critique": {}}
    nodes._record_acceptance_after_audit(state, report)
    stored = store.get_revision(run_id, 2)
    assert stored is not None and stored.status == "accepted" and stored.reason


def test_a_manual_revision_is_not_evaluated_by_the_in_cycle_hook(settings, mini_pipeline) -> None:
    import types

    nodes, store, run_id = _setup(settings, mini_pipeline)
    report = types.SimpleNamespace(
        passed=True, model_dump=lambda mode="json": {"passed": True, "findings": [], "summary": "fresh audit"}
    )
    state = {"run_id": run_id, "draft_sow": CANDIDATE_DOC, "critique": {}, "manual_revision": True}
    nodes._record_acceptance_after_audit(state, report)
    stored = store.get_revision(run_id, 2)
    assert stored is not None and stored.status == "audited", "manual revisions stay under select_revision"


def test_a_rejected_candidate_is_not_the_basis_of_the_next_repair(settings, mini_pipeline) -> None:
    import types

    nodes, store, run_id = _setup(settings, mini_pipeline)
    # the candidate introduces a new blocking defect beyond the parent's blocker
    new_blocker = {"severity": "high", "location": "9.2", "description": "new contradiction about retention"}
    report = types.SimpleNamespace(
        passed=False,
        model_dump=lambda mode="json": {"passed": False, "findings": [BLOCKER, new_blocker], "summary": "fresh audit"},
    )
    state = {"run_id": run_id, "draft_sow": CANDIDATE_DOC, "critique": {}}
    accepted, base = nodes._record_acceptance_after_audit(state, report)
    assert accepted is False
    assert base is not None and base["clauses"] == PARENT_DOC["clauses"], (
        "the next repair must start from the last accepted revision, not the rejected candidate"
    )
    assert base["revision"] == 1, "the repair base carries a fresh unique revision number for the next candidate"
    stored = store.get_revision(run_id, 2)
    assert stored is not None and stored.status == "rejected"
    parent = store.get_revision(run_id, 1)
    assert parent is not None and parent.status != "rejected"


def test_a_rejected_previous_revision_is_not_the_working_parent_when_a_later_candidate_is_evaluated(settings, mini_pipeline) -> None:
    """Rejected -> Rejected -> Accepted: the comparison base is the last non-rejected revision, not number-1."""
    import types

    from sowsprint.storage.store import RevisionRecord

    from sowsprint.agents import ScopingSession

    session = ScopingSession("pytest-auto-accept", settings=settings, pipeline=mini_pipeline)
    nodes, store, run_id = session.nodes, settings.run_store, "run-auto-rejected-parent"
    store.save_revision(RevisionRecord(
        run_id=run_id, number=1, snapshot_hash="p" * 64, audit_passed=False,
        audit_report={"passed": False, "findings": [BLOCKER]}, document=PARENT_DOC,
    ))
    rejected_doc = {**CANDIDATE_DOC, "revision": 2}
    store.save_revision(RevisionRecord(
        run_id=run_id, number=3, snapshot_hash="r" * 64, audit_passed=False,
        audit_report={"passed": False, "findings": [BLOCKER]}, document=rejected_doc, status="rejected",
        parent_number=1, reason="new blocker",
    ))
    third_doc = {**PARENT_DOC, "revision": 3}
    store.save_revision(RevisionRecord(
        run_id=run_id, number=4, snapshot_hash="t" * 64, audit_passed=False,
        audit_report={"passed": False, "findings": []}, document=third_doc, status="audited",
    ))
    report = types.SimpleNamespace(
        passed=True, model_dump=lambda mode="json": {"passed": True, "findings": [], "summary": "fresh audit"}
    )
    accepted, base = nodes._record_acceptance_after_audit(
        {"run_id": run_id, "draft_sow": third_doc, "critique": {}}, report
    )
    assert accepted is True and base is None
    stored = store.get_revision(run_id, 4)
    assert stored is not None and stored.status == "accepted"
    assert stored.parent_number == 1, "the rejected revision 3 must not be used as the parent"
    assert stored.parent_digest == "p" * 64 and stored.parent_audit_id == ""
    assert store.get_revision(run_id, 3).status == "rejected", "the rejected revision stays in history"


def test_an_advisory_finding_escalated_to_blocking_is_a_regression() -> None:
    from sowsprint.review.acceptance import evaluate_candidate

    parent = [
        {"severity": "high", "location": "4.1", "description": "M5 appears in acceptance"},
        {"severity": "medium", "location": "6.5", "description": "DPIA only before go-live"},
    ]
    candidate = [
        {"severity": "high", "location": "6.5", "description": "DPIA only before go-live"},
    ]
    decision = evaluate_candidate(parent=parent, candidate=candidate, fresh_audit_complete=True,
                                  audit_passed=False, protected_terms_intact=True, use_tracking=True)
    assert not decision.accepted
    assert "new blocking" in decision.reason
    assert "6.5 :: DPIA only before go-live" in decision.new_blockers
