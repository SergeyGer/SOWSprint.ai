"""Persisted reviewer decisions, bound to a document revision (UX-FIX-01 approval, section 2/6).

The machine verdict and the reviewer's decision are separate records. A decision names the finding, the
reviewer, the action, the reason and the document revision it was taken against; a decision taken against a
different revision is **not** silently re-used. Confirming a finding is a review act only -- it never approves the
obligation and never authorises provisioning.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

#: The reviewer actions the approved design allows.
ACTIONS = ("confirm_finding", "request_correction", "refer_to_specialist",
           "dismiss_with_reason", "mark_reviewed_with_reason")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS review_decisions (
    decision_id INTEGER PRIMARY KEY AUTOINCREMENT,
    review_id TEXT NOT NULL,
    finding_id TEXT NOT NULL,
    revision TEXT NOT NULL,
    reviewer TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('confirm_finding','request_correction',
        'refer_to_specialist','dismiss_with_reason','mark_reviewed_with_reason')),
    reason TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
"""


@dataclass(frozen=True)
class ReviewDecision:
    review_id: str
    finding_id: str
    revision: str
    reviewer: str
    action: str
    reason: str
    created_at: str


class ReviewerDecisions:
    """A tiny SQLite ledger of reviewer decisions; the database is opened per operation."""

    def __init__(self, path: str | Path) -> None:
        self._path = str(path)
        with sqlite3.connect(self._path) as db:
            db.executescript(_SCHEMA)

    def record(self, *, review_id: str, finding_id: str, revision: str, reviewer: str,
               action: str, reason: str = "") -> ReviewDecision:
        if action not in ACTIONS:
            raise ValueError(f"unknown reviewer action: {action!r}")
        if not reviewer:
            raise ValueError("a reviewer decision must name the reviewer")
        if action in ("dismiss_with_reason", "mark_reviewed_with_reason") and not reason.strip():
            raise ValueError(f"{action} requires a reason")
        decision = ReviewDecision(
            review_id=review_id, finding_id=finding_id, revision=revision, reviewer=reviewer,
            action=action, reason=reason.strip(),
            created_at=datetime.now(UTC).isoformat(timespec="seconds"),
        )
        with sqlite3.connect(self._path) as db:
            db.execute(
                "INSERT INTO review_decisions (review_id, finding_id, revision, reviewer, action, reason,"
                " created_at) VALUES (?,?,?,?,?,?,?)",
                (decision.review_id, decision.finding_id, decision.revision, decision.reviewer,
                 decision.action, decision.reason, decision.created_at),
            )
        return decision

    def for_review(self, review_id: str, *, revision: str) -> list[ReviewDecision]:
        """Decisions for this review **against this revision only**; stale ones are not applied."""
        with sqlite3.connect(self._path) as db:
            rows = db.execute(
                "SELECT review_id, finding_id, revision, reviewer, action, reason, created_at"
                " FROM review_decisions WHERE review_id = ? AND revision = ? ORDER BY decision_id",
                (review_id, revision),
            ).fetchall()
        return [ReviewDecision(*row) for row in rows]

    def stale_decisions(self, review_id: str, *, revision: str) -> list[ReviewDecision]:
        """Decisions recorded against another revision — shown as stale, never used to resolve a finding."""
        with sqlite3.connect(self._path) as db:
            rows = db.execute(
                "SELECT review_id, finding_id, revision, reviewer, action, reason, created_at"
                " FROM review_decisions WHERE review_id = ? AND revision != ? ORDER BY decision_id",
                (review_id, revision),
            ).fetchall()
        return [ReviewDecision(*row) for row in rows]

    @staticmethod
    def as_json(decision: ReviewDecision) -> str:
        return json.dumps(asdict(decision), ensure_ascii=False)
