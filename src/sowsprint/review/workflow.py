"""Review workflow states and approval gating (P0-01).

Counters answer four separate questions the earlier screen conflated:

* **Awaiting reviewer decision** -- no recorded decision yet, or referred to a specialist and still awaiting it;
* **Awaiting correction** -- a correction was requested and has not been verified, nor has an authorised
  exception been recorded with justification;
* **Resolved findings** -- confirmed, dismissed with reason, marked reviewed with reason, or a correction that
  was verified / covered by a recorded exception;
* **Total outstanding** -- awaiting decision + awaiting correction.

A recorded decision does **not** automatically resolve a finding: a correction request remains open until it is
verified or an exception is explicitly recorded. Approval is allowed only when the total outstanding count is
zero for the exact document revision; a new revision starts with no decisions and no resolutions.

Auditing an existing contract never approves it: approval gating applies to the SOW workflow only.
"""

from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

#: Decisions that close a finding without a further step. **Confirming a finding is not one of them**: it agrees
#: with the assessment and leaves the issue open until a corrected revision is verified or an authorised
#: exception with justification is recorded.
_RESOLVING = {"dismiss_with_reason", "mark_reviewed_with_reason"}

#: The workflow kinds that may be approved. A contract audit is not one of them.
APPROVABLE_WORKFLOWS = ("sow_draft",)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS correction_resolutions (
    resolution_id INTEGER PRIMARY KEY AUTOINCREMENT,
    review_id TEXT NOT NULL,
    finding_id TEXT NOT NULL,
    revision TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('verified', 'exception')),
    justification TEXT NOT NULL,
    reviewer TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


@dataclass(frozen=True)
class WorkflowSummary:
    awaiting_decision: tuple[str, ...] = field(default_factory=tuple)
    awaiting_correction: tuple[str, ...] = field(default_factory=tuple)
    resolved: tuple[str, ...] = field(default_factory=tuple)

    @property
    def total_outstanding(self) -> int:
        return len(self.awaiting_decision) + len(self.awaiting_correction)

    @property
    def counts(self) -> dict[str, int]:
        return {
            "awaiting_decision": len(self.awaiting_decision),
            "awaiting_correction": len(self.awaiting_correction),
            "resolved": len(self.resolved),
            "outstanding": self.total_outstanding,
        }


def approval_allowed(summary: WorkflowSummary, *, workflow: str, approved_revision: str,
                     current_revision: str, automated_blocking: int = 0) -> tuple[bool, str]:
    """Whether approval may be recorded now, with the reason when it may not.

    Four conditions, in order: the workflow kind is approvable (an existing-contract audit never is); the
    approval is not stale for another revision; no reviewer-level finding is outstanding; and no blocking
    finding from the automated assessment remains. Enforced for the interface *and* the application logic.
    """
    if workflow not in APPROVABLE_WORKFLOWS:
        return False, "this workflow does not use approval; a contract audit never approves the contract"
    if approved_revision and approved_revision != current_revision:
        return False, "the document changed after approval; approve the current revision again"
    if summary.total_outstanding > 0:
        return False, f"{summary.total_outstanding} finding(s) are still outstanding"
    if automated_blocking > 0:
        return False, f"{automated_blocking} blocking finding(s) remain from the automated assessment"
    return True, "all findings are resolved for this revision"


class CorrectionResolutions:
    """Verified corrections and authorised exceptions, bound to review + finding + revision."""

    def __init__(self, path: str | Path) -> None:
        self._path = str(path)
        with sqlite3.connect(self._path) as db:
            db.executescript(_SCHEMA)

    def record(self, *, review_id: str, finding_id: str, revision: str, kind: str,
               reviewer: str, justification: str = "") -> None:
        if kind not in ("verified", "exception"):
            raise ValueError(f"unknown resolution kind: {kind!r}")
        if not reviewer:
            raise ValueError("a resolution must name the reviewer")
        if kind == "exception" and not justification.strip():
            raise ValueError("an exception requires a justification")
        with sqlite3.connect(self._path) as db:
            db.execute(
                "INSERT INTO correction_resolutions (review_id, finding_id, revision, kind, justification,"
                " reviewer, created_at) VALUES (?,?,?,?,?,?,?)",
                (review_id, finding_id, revision, kind, justification.strip(), reviewer,
                 datetime.now(UTC).isoformat(timespec="seconds")),
            )

    def for_review(self, review_id: str, *, revision: str) -> dict[str, str]:
        """finding_id -> resolution kind for this revision only."""
        with sqlite3.connect(self._path) as db:
            rows = db.execute(
                "SELECT finding_id, kind FROM correction_resolutions WHERE review_id = ? AND revision = ?"
                " ORDER BY resolution_id",
                (review_id, revision),
            ).fetchall()
        return dict(rows)


def summarise_workflow(*, finding_ids: list[str], decisions: dict[str, str],
                       resolutions: dict[str, str]) -> WorkflowSummary:
    """Derive the four counters from decisions and resolutions for one revision."""
    awaiting_decision: list[str] = []
    awaiting_correction: list[str] = []
    resolved: list[str] = []
    for finding_id in finding_ids:
        action = decisions.get(finding_id)
        if action is None or action == "refer_to_specialist":
            awaiting_decision.append(finding_id)
        elif action in ("confirm_finding", "request_correction"):
            # Confirming or requesting a correction agrees the issue is real; it is resolved only by a verified
            # correction or an authorised exception -- never by the decision alone.
            if finding_id in resolutions:
                resolved.append(finding_id)
            else:
                awaiting_correction.append(finding_id)
        elif action in _RESOLVING:
            resolved.append(finding_id)
        else:
            awaiting_decision.append(finding_id)
    return WorkflowSummary(
        awaiting_decision=tuple(awaiting_decision),
        awaiting_correction=tuple(awaiting_correction),
        resolved=tuple(resolved),
    )


def document_revision(text: str) -> str:
    """The document revision a review is bound to: a content hash, not a filename or a counter."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def revision_change(previous_revision: str, new_text: str) -> tuple[str, bool]:
    """A content-changing correction produces a new revision and requires the review again.

    Returns (new_revision, changed). Any approval recorded for the previous revision is stale by construction:
    `approval_allowed(..., approved_revision=previous, current_revision=new)` refuses it.
    """
    revision = document_revision(new_text)
    return revision, revision != previous_revision


_APPROVAL_SCHEMA = """
CREATE TABLE IF NOT EXISTS approvals (
    approval_id INTEGER PRIMARY KEY AUTOINCREMENT,
    review_id TEXT NOT NULL,
    revision TEXT NOT NULL,
    reviewer TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


class ApprovalLedger:
    """Recorded approvals, each bound to exactly one document revision.

    An approval never transfers to a later revision: the page compares the recorded revisions with the current one
    and presents any earlier approval as no longer valid.
    """

    def __init__(self, path: str | Path) -> None:
        self._path = str(path)
        with sqlite3.connect(self._path) as db:
            db.executescript(_APPROVAL_SCHEMA)

    def record(self, *, review_id: str, revision: str, reviewer: str) -> None:
        if not reviewer:
            raise ValueError("an approval must name the reviewer")
        with sqlite3.connect(self._path) as db:
            db.execute(
                "INSERT INTO approvals (review_id, revision, reviewer, created_at) VALUES (?,?,?,?)",
                (review_id, revision, reviewer,
                 datetime.now(UTC).isoformat(timespec="seconds")),
            )

    def approvals(self, review_id: str) -> list[tuple[str, str, str]]:
        """(revision, reviewer, created_at) for this review, oldest first."""
        with sqlite3.connect(self._path) as db:
            rows = db.execute(
                "SELECT revision, reviewer, created_at FROM approvals WHERE review_id = ? ORDER BY approval_id",
                (review_id,),
            ).fetchall()
        return [(revision, reviewer, created_at) for revision, reviewer, created_at in rows]
