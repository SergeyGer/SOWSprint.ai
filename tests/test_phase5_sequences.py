"""Phase 5: Rejected -> Rejected -> Rejected / Accepted sequences and restart persistence."""

from __future__ import annotations

import types

from sowsprint.agents import ScopingSession
from sowsprint.storage.store import RevisionRecord

PARENT_DOC = {
    "revision": 0,
    "clauses": [
        {"number": "3.1", "heading": "Delivery", "body": "Delivery is in five milestones M1 to M5.", "locked": False},
        {"number": "9.1", "heading": "Data", "body": "Personal data is not processed.", "locked": True},
    ],
}
FIXED_DOC = {
    **PARENT_DOC,
    "clauses": [
        {"number": "3.1", "heading": "Delivery", "body": "Delivery is in four milestones M1 to M4.", "locked": False},
        PARENT_DOC["clauses"][1],
    ],
}
BLOCKER = {"severity": "high", "location": "3.1", "description": "M5 does not exist in the delivery plan"}
NEW_ONE = {"severity": "high", "location": "9.2", "description": "new contradiction about retention"}
NEW_TWO = {"severity": "high", "location": "12.4", "description": "new contradiction about subprocessors"}


def _report(findings: list[dict], passed: bool = False) -> types.SimpleNamespace:
    payload = {"passed": passed, "summary": "Fresh audit", "findings": findings}
    return types.SimpleNamespace(passed=passed, model_dump=lambda **kwargs: payload)


def _row(store, run_id: str, number: int, document: dict, findings: list[dict], status: str = "audited") -> RevisionRecord:
    row = RevisionRecord(
        run_id=run_id, number=number, snapshot_hash=str(number) * 64,
        audit_passed=not findings, audit_report={"passed": not findings, "summary": "Fresh audit", "findings": findings},
        document=document, status=status,
    )
    store.save_revision(row)
    return row


def _evaluate(nodes, run_id: str, row: RevisionRecord, findings: list[dict]):
    return nodes._record_acceptance_after_audit(
        {"run_id": run_id, "draft_sow": row.document, "critique": {}}, _report(findings),
    )


def test_rejected_rejected_rejected_then_accepted_and_restart_keeps_the_real_parent(settings, mini_pipeline) -> None:
    session = ScopingSession("pytest-phase5-seq", settings=settings, pipeline=mini_pipeline)
    nodes, store, run_id = session.nodes, settings.run_store, "run-phase5-sequences"
    base = _row(store, run_id, 1, PARENT_DOC, [BLOCKER], status="audited")
    # Rejected -> Rejected -> Rejected: each candidate adds a new blocker relative to the real parent,
    # and never becomes the comparison base for the next candidate.
    for number, findings in ((2, [BLOCKER, NEW_ONE]), (3, [NEW_ONE, NEW_TWO]), (4, [BLOCKER, NEW_ONE])):
        row = _row(store, run_id, number, {**FIXED_DOC, "revision": number - 1}, findings)
        accepted, next_base = _evaluate(nodes, run_id, row, findings)
        assert accepted is False
        assert next_base is not None and next_base["clauses"] == PARENT_DOC["clauses"]
        assert store.get_revision(run_id, number).status == "rejected"
        assert store.get_revision(run_id, number).parent_number == 1
    # Accepted: a fresh audit that removes the parent's blocker with no new blockers.
    good = _row(store, run_id, 5, {**FIXED_DOC, "revision": 4}, [])
    accepted, next_base = _evaluate(nodes, run_id, good, [])
    stored = store.get_revision(run_id, 5)
    assert accepted is True and next_base is None
    assert stored.status == "accepted" and stored.parent_number == base.number
    assert stored.parent_digest == base.snapshot_hash and stored.parent_audit_id == base.audit_id
    # Restart: a fresh session object (new process in production) reads the same store and still uses revision 1.
    restarted = ScopingSession("pytest-phase5-seq", settings=settings, pipeline=mini_pipeline)
    again = _row(store, run_id, 6, {**FIXED_DOC, "revision": 5}, [BLOCKER])
    accepted_after_restart, base_after_restart = _evaluate(restarted.nodes, run_id, again, [BLOCKER])
    assert accepted_after_restart is False
    # after the restart the working parent is the accepted revision 5, not the initial draft and not a rejected row
    assert base_after_restart is not None and base_after_restart["clauses"] == FIXED_DOC["clauses"]
    assert store.get_revision(run_id, 6).status == "rejected"
    assert store.get_revision(run_id, 6).parent_number == 5
    # History survives the restart; accepted revision 5 is not overwritten and rejected ones stay excluded.
    assert [store.get_revision(run_id, n).status for n in (2, 3, 4, 5, 6)] == ["rejected", "rejected", "rejected", "accepted", "rejected"]
    assert store.get_revision(run_id, 5).snapshot_hash == "5" * 64
