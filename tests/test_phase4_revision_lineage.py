"""AI-REPAIR-01 regression checks for SOWSprint.ai at 2be8dbb.

Copy into tests/ in a configured SOWSprint.ai checkout and run
    python -m pytest -q tests/test_phase4_revision_lineage.py

The tests use the project's acceptance functions and in-memory fixtures.
No network calls, paid model calls, database writes or approval actions.
A and B are synthetic blockers. The only eligible parent is revision 1.
Revision 2 is rejected. Revision 3 is a sibling of revision 2, not its child.
These checks cover working-revision selection, not publication.
"""
from __future__ import annotations

import unittest
from types import SimpleNamespace

from sowsprint.agents.nodes import AgentNodes
from sowsprint.review.acceptance import evaluate_candidate
from sowsprint.storage.store import RevisionRecord

A = {"severity": "high", "location": "19.1", "description": "Missing deadline for urgent incident response"}
B = {"severity": "high", "location": "13.1", "description": "Supplier processing exceeds aggregated datasets"}


def revision(number, findings, text):
    return RevisionRecord(
        run_id="synthetic-lineage",
        number=number,
        snapshot_hash=str(number) * 64,
        parent_digest="" if number == 1 else "1" * 64,
        audit_id=f"audit-{number}",
        audit_passed=not findings,
        audit_report={"passed": not findings, "summary": "Fresh audit", "findings": findings},
        status="audited",
        document={"revision": number - 1, "clauses": [{"number": "1", "body": text, "locked": False}]},
    )


class MemoryStore:
    def __init__(self, rows):
        self.rows = {row.number: row for row in rows}

    def get_revision(self, run_id, number):
        row = self.rows.get(number)
        return row if row is not None and row.run_id == run_id else None

    def save_revision(self, row):
        self.rows[row.number] = row


def state(row):
    return {"run_id": row.run_id, "draft_sow": row.document, "critique": row.audit_report}


def after_audit(node, row):
    report = SimpleNamespace(passed=row.audit_passed, model_dump=lambda **kwargs: row.audit_report)
    return AgentNodes._record_acceptance_after_audit(node, state(row), report)


class TestRepairLineage(unittest.TestCase):
    def setUp(self):
        self.root = revision(1, [A], "Only aggregated data. An incident response deadline is missing.")
        bad = revision(2, [A, B], "Source rows allowed. An incident response deadline is missing.")
        self.store = MemoryStore([self.root, bad])
        self.node = SimpleNamespace(settings=SimpleNamespace(run_store=self.store), session_id=self.root.run_id)
        accepted, base = after_audit(self.node, bad)
        self.assertFalse(accepted)
        self.assertEqual(self.store.rows[2].status, "rejected")
        self.assertEqual(base["clauses"], self.root.document["clauses"])

    def try_sibling(self, findings, text):
        row = revision(3, findings, text)
        self.store.save_revision(row)
        accepted, _ = after_audit(self.node, row)
        self.assertEqual(self.store.rows[2].status, "rejected")
        return accepted

    def test_rejected_sibling_cannot_hide_new_blocker(self):
        # A -> A+B rejected -> B. B is new relative to the real parent.
        self.assertFalse(self.try_sibling([B], "Source rows allowed. Respond within one hour."))

    def test_unchanged_findings_are_not_progress(self):
        # A -> A+B rejected -> A. Removing B from a rejected sibling is no improvement.
        self.assertFalse(self.try_sibling([A], "Aggregates only. No response deadline."))

    def test_approval_recheck_uses_real_parent(self):
        row = revision(3, [B], "Source rows allowed. Respond within one hour.")
        self.store.save_revision(row)
        checked = AgentNodes._record_candidate_acceptance(self.node, state(row), row)
        self.assertEqual(checked.status, "rejected")

    def test_genuine_fix_is_allowed(self):
        self.assertTrue(self.try_sibling([], "Only aggregated data. Respond within one hour."))

    def test_existing_blocker_can_remain_if_another_is_fixed(self):
        decision = evaluate_candidate(
            parent=[A, B], candidate=[B], fresh_audit_complete=True, audit_passed=False,
            protected_terms_intact=True, use_tracking=True,
        )
        self.assertTrue(decision.accepted)

    def test_advisory_escalating_to_blocking_is_a_regression(self):
        decision = evaluate_candidate(
            parent=[A, {**B, "severity": "medium"}], candidate=[B],
            fresh_audit_complete=True, audit_passed=False, protected_terms_intact=True, use_tracking=True,
        )
        self.assertFalse(decision.accepted, "A medium finding became a high blocker")


if __name__ == "__main__":
    unittest.main()
