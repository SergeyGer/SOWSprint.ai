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
