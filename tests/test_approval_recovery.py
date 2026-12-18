"""Recovering a pending approval through the Workspace, across a restart and a changed revision (#268, #266).

The run store carries the revision persisted before the approval interrupt; the Workspace records decisions and
the approval under the same (run_id, digest); the publication policy then sees a known zero. These tests use
the real record schemas and the real stores on a temporary database.
"""

from __future__ import annotations

import json
import sqlite3

from sowsprint.cases import case_from_run
from sowsprint.policy import BlockCode, evaluate_publication
from sowsprint.review.decisions import ReviewerDecisions
from sowsprint.review.sow_review import workspace_review_state
from sowsprint.review.workflow import ApprovalLedger


def _run_store(tmp_path):
    path = tmp_path / "runs.db"
    with sqlite3.connect(path) as c:
        c.execute("CREATE TABLE runs (run_id TEXT, title TEXT, status TEXT, current_version INTEGER, created_at TEXT)")
        c.execute("CREATE TABLE revisions (run_id TEXT, number INTEGER, snapshot_hash TEXT, audit_passed INTEGER,"
                  " audit_report TEXT)")
        c.execute("INSERT INTO runs VALUES ('run-1','Customer Analytics Platform','awaiting_approval',1,'2026-12-17')")
        c.execute("INSERT INTO revisions VALUES ('run-1', 1, 'snap-1', 1, ?)",
                  (json.dumps({"findings": [{"description": "a"}]}),))
    return path


def _workspace_records(tmp_path):
    return tmp_path / "workflow.db", tmp_path / "approvals.db"


def test_a_pending_approval_is_recovered_through_the_workspace_and_survives_a_restart(tmp_path) -> None:
    runs = _run_store(tmp_path)
    decisions_db, approvals_db = _workspace_records(tmp_path)
    case = case_from_run(runs, "run-1")
    assert case is not None and case["run_id"] == "run-1" and case["digest"] == "snap-1"

    # pending: nothing recorded in the Workspace yet -> publication blocked
    state = workspace_review_state(decisions_path=decisions_db, approvals_path=approvals_db,
                                   review_id=case["run_id"], revision=case["digest"], critique=case["critique"])
    assert state is None
    assert not evaluate_publication(mode="live", audit_passed=True, approved=True,
                                    review_outstanding=state).allowed

    # the reviewer decides the finding and approves this exact revision
    ReviewerDecisions(decisions_db).record(review_id=case["run_id"], finding_id="F-1",
                                           revision=case["digest"], reviewer="Maya Chen",
                                           action="mark_reviewed_with_reason", reason="reviewed by legal")
    ApprovalLedger(approvals_db).record(review_id=case["run_id"], revision=case["digest"], reviewer="Maya Chen")

    # "restart": fresh stores on the same files, the case read again from the run store
    case_again = case_from_run(runs, "run-1")
    state = workspace_review_state(decisions_path=decisions_db, approvals_path=approvals_db,
                                   review_id=case_again["run_id"], revision=case_again["digest"],
                                   critique=case_again["critique"])
    assert state == 0
    assert evaluate_publication(mode="live", audit_passed=True, approved=True,
                                review_outstanding=state).allowed


def test_a_document_change_invalidates_the_workspace_approval(tmp_path) -> None:
    runs = _run_store(tmp_path)
    decisions_db, approvals_db = _workspace_records(tmp_path)
    case = case_from_run(runs, "run-1")
    ReviewerDecisions(decisions_db).record(review_id=case["run_id"], finding_id="F-1",
                                           revision=case["digest"], reviewer="Maya Chen",
                                           action="mark_reviewed_with_reason", reason="reviewed by legal")
    ApprovalLedger(approvals_db).record(review_id=case["run_id"], revision=case["digest"], reviewer="Maya Chen")

    with sqlite3.connect(runs) as c:
        c.execute("UPDATE revisions SET snapshot_hash = 'snap-2' WHERE run_id = 'run-1'")
    changed = case_from_run(runs, "run-1")
    assert changed["digest"] == "snap-2"
    state = workspace_review_state(decisions_path=decisions_db, approvals_path=approvals_db,
                                   review_id=changed["run_id"], revision=changed["digest"],
                                   critique=changed["critique"])
    assert state is None
    decision = evaluate_publication(mode="live", audit_passed=True, approved=True, review_outstanding=state)
    assert not decision.allowed and decision.code is BlockCode.REVIEW_STATE_MISSING
