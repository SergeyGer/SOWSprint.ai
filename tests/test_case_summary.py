"""The Contract Workspace summary comes from real case records."""

from __future__ import annotations

import sqlite3

from sowsprint.cases import case_summary, recent_cases


def _db(tmp_path, statuses):
    path = tmp_path / "runs.db"
    with sqlite3.connect(path) as c:
        c.execute("CREATE TABLE runs (run_id TEXT, status TEXT)")
        for i, status in enumerate(statuses):
            c.execute("INSERT INTO runs VALUES (?, ?)", (f"r{i}", status))
    return path


def test_summary_counts_real_records_by_state(tmp_path) -> None:
    db = _db(tmp_path, ["awaiting_approval", "awaiting_clarification", "awaiting_clarification",
                        "completed", "completed", "failed"])
    assert case_summary(db) == {"active": 3, "awaiting_review": 1, "requiring_action": 2, "completed": 2}


def test_missing_store_is_zero_not_invented_statistics(tmp_path) -> None:
    assert case_summary(tmp_path / "absent.db") == {"active": 0, "awaiting_review": 0,
                                                    "requiring_action": 0, "completed": 0}


def test_recent_cases_are_real_records_newest_first(tmp_path) -> None:
    path = tmp_path / "runs.db"
    with sqlite3.connect(path) as c:
        c.execute("CREATE TABLE runs (run_id TEXT, title TEXT, status TEXT, created_at TEXT)")
        c.execute("INSERT INTO runs VALUES ('r1','Old','completed','2026-12-10')")
        c.execute("INSERT INTO runs VALUES ('r2','New','awaiting_approval','2026-12-16')")
    cases = recent_cases(path, limit=5)
    assert [c["run_id"] for c in cases] == ["r2", "r1"]
    assert cases[0]["status"] == "Awaiting review"
    assert recent_cases(tmp_path / "absent.db") == []
