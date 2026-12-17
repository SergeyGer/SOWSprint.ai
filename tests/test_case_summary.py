"""The Contract Workspace summary comes from real case records."""

from __future__ import annotations

import sqlite3

from sowsprint.cases import case_from_run, case_summary, pending_approval_cases, recent_cases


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


def test_case_from_run_carries_the_run_id_and_the_snapshot_digest(tmp_path) -> None:
    import json

    path = tmp_path / "runs.db"
    with sqlite3.connect(path) as c:
        c.execute("CREATE TABLE runs (run_id TEXT, title TEXT, status TEXT, current_version INTEGER, created_at TEXT)")
        c.execute("CREATE TABLE revisions (run_id TEXT, number INTEGER, snapshot_hash TEXT, audit_passed INTEGER,"
                  " audit_report TEXT)")
        c.execute("INSERT INTO runs VALUES ('run-1','Customer Analytics Platform','awaiting_approval',1,'2026-12-17')")
        c.execute("INSERT INTO revisions VALUES ('run-1', 1, 'sha256:abc', 1, ?)",
                  (json.dumps({"findings": [{"description": "a"}]}),))
    case = case_from_run(path, "run-1")
    assert case is not None
    assert case["run_id"] == "run-1" and case["digest"] == "sha256:abc"
    assert case["revision"] == "Revision 1" and case["status"] == "Awaiting review"
    assert case["critique"]["findings"][0]["description"] == "a"
    assert case_from_run(path, "run-missing") is None


def test_pending_approval_cases_lists_only_runs_with_a_persisted_revision(tmp_path) -> None:
    import json

    path = tmp_path / "runs.db"
    with sqlite3.connect(path) as c:
        c.execute("CREATE TABLE runs (run_id TEXT, title TEXT, status TEXT, current_version INTEGER, created_at TEXT)")
        c.execute("CREATE TABLE revisions (run_id TEXT, number INTEGER, snapshot_hash TEXT, audit_passed INTEGER,"
                  " audit_report TEXT)")
        c.execute("INSERT INTO runs VALUES ('run-ready','With revision','awaiting_approval',1,'2026-12-17')")
        c.execute("INSERT INTO runs VALUES ('run-norev','No revision yet','awaiting_approval',1,'2026-12-16')")
        c.execute("INSERT INTO runs VALUES ('run-done','Completed','completed',1,'2026-12-15')")
        c.execute("INSERT INTO revisions VALUES ('run-ready', 1, 'snap-1', 1, ?)",
                  (json.dumps({"findings": [{"description": "a"}]}),))
    cases = pending_approval_cases(path)
    assert [c["run_id"] for c in cases] == ["run-ready"]
    assert cases[0]["digest"] == "snap-1"
