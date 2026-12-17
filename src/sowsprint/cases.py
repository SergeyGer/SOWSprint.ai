"""Case summary derived from the run store -- no illustrative figures (UX-FIX-01 approval, Home)."""

from __future__ import annotations

import sqlite3
from pathlib import Path


def case_summary(db_path: str | Path) -> dict[str, int]:
    """Count real case records by state.

    The run store is the application's case ledger: `awaiting_clarification` needs the customer's answer,
    `awaiting_approval` is a case awaiting review, `completed` is a completed review, and the remaining runs are
    in flight or have failed. Figures are derived on every render; nothing is hardcoded.
    """
    path = Path(db_path)
    if not path.exists():
        return {"active": 0, "awaiting_review": 0, "requiring_action": 0, "completed": 0}
    with sqlite3.connect(path) as connection:
        rows = connection.execute("SELECT status, COUNT(*) FROM runs GROUP BY status").fetchall()
    counts = dict(rows)
    requiring_action = counts.get("awaiting_clarification", 0)
    awaiting_review = counts.get("awaiting_approval", 0)
    in_flight = counts.get("running", 0) + counts.get("draft", 0)
    return {
        "active": requiring_action + awaiting_review + in_flight,
        "awaiting_review": awaiting_review,
        "requiring_action": requiring_action,
        "completed": counts.get("completed", 0),
    }


_STATUS_LABELS = {
    "awaiting_clarification": "Requires action",
    "awaiting_approval": "Awaiting review",
    "completed": "Completed",
    "failed": "Failed",
}


def recent_cases(db_path: str | Path, limit: int = 5) -> list[dict[str, str]]:
    """The most recent real case records for the Home screen, newest first."""
    path = Path(db_path)
    if not path.exists():
        return []
    with sqlite3.connect(path) as connection:
        rows = connection.execute(
            "SELECT run_id, title, status, created_at FROM runs ORDER BY created_at DESC, rowid DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [
        {"run_id": run_id, "title": title or "Untitled case",
         "status": _STATUS_LABELS.get(status, status or "Unknown"), "created_at": created_at or ""}
        for run_id, title, status, created_at in rows
    ]


def case_from_run(db_path: str | Path, run_id: str) -> dict | None:
    """A Workspace case built from a real run: run id, title, revision number and snapshot digest.

    The digest is the run's `revisions.snapshot_hash` -- the same value the publication policy binds approval to --
    so the Workspace records a reviewer decision or approval under exactly the pair the approval node looks up.
    """
    import json

    path = Path(db_path)
    if not path.exists():
        return None
    with sqlite3.connect(path) as connection:
        connection.row_factory = sqlite3.Row
        run = connection.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
        if run is None:
            return None
        revision = connection.execute(
            "SELECT number, snapshot_hash, audit_passed, audit_report FROM revisions"
            " WHERE run_id = ? ORDER BY number DESC LIMIT 1",
            (run_id,),
        ).fetchone()
    if revision is None:
        return None
    critique = None
    raw = revision["audit_report"]
    if raw:
        try:
            critique = json.loads(raw)
        except (TypeError, ValueError):
            critique = None
    return {
        "run_id": run["run_id"],
        "title": run["title"] or "Untitled case",
        "workflow": "Draft a Statement of Work",
        "revision": f"Revision {revision['number']}",
        "digest": revision["snapshot_hash"] or "",
        "status": _STATUS_LABELS.get(run["status"], run["status"] or "Unknown"),
        "critique": critique,
        "audit_passed": bool(revision["audit_passed"]),
    }


def pending_approval_cases(db_path: str | Path) -> list[dict]:
    """Runs waiting for approval that have a persisted revision -- the cases the Workspace can decide on."""
    path = Path(db_path)
    if not path.exists():
        return []
    with sqlite3.connect(path) as connection:
        run_ids = [row[0] for row in connection.execute(
            "SELECT run_id FROM runs WHERE status = 'awaiting_approval' ORDER BY created_at DESC"
        ).fetchall()]
    cases = []
    for run_id in run_ids:
        case = case_from_run(path, run_id)
        if case is not None and case.get("digest"):
            cases.append(case)
    return cases
