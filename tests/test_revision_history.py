"""Revision history fields and legacy-table migration (#322)."""

from __future__ import annotations

import sqlite3

from sowsprint.storage.store import RevisionRecord, RunStore


def test_revision_history_fields_round_trip(tmp_path) -> None:
    store = RunStore.sqlite(str(tmp_path / "runs.db"))
    store.save_revision(RevisionRecord(
        run_id="run-1", number=2, snapshot_hash="digest-2", audit_passed=False,
        audit_report={"findings": [{"description": "x"}]}, document={"title": "SOW", "revision": 1},
        parent_digest="digest-1", audit_id="audit-a1", status="rejected", reason="new blocker",
    ))
    stored = store.get_revision("run-1", 2)
    assert stored is not None
    assert stored.document == {"title": "SOW", "revision": 1}
    assert stored.parent_digest == "digest-1"
    assert stored.audit_id == "audit-a1"
    assert stored.status == "rejected" and stored.reason == "new blocker"


def test_a_legacy_revisions_table_gets_the_new_columns(tmp_path) -> None:
    path = tmp_path / "legacy.db"
    with sqlite3.connect(path) as connection:
        connection.execute(
            "CREATE TABLE revisions (run_id TEXT NOT NULL, number INTEGER NOT NULL, snapshot_hash TEXT NOT NULL,"
            " audit_passed INTEGER, audit_report TEXT NOT NULL DEFAULT '{}', plan_hash TEXT NOT NULL DEFAULT '',"
            " mode TEXT NOT NULL DEFAULT 'dry_run', destinations TEXT NOT NULL DEFAULT '[]',"
            " artifacts TEXT NOT NULL DEFAULT '[]', created_at TEXT NOT NULL, PRIMARY KEY (run_id, number))"
        )
        connection.execute("INSERT INTO revisions VALUES ('old', 1, 'd', 1, '{}', '', 'dry_run', '[]', '[]', 't')")
    store = RunStore.sqlite(str(path))
    got = store.get_revision("old", 1)
    assert got is not None and got.document == {} and got.parent_digest == ""
    store.save_revision(RevisionRecord(run_id="new", number=1, snapshot_hash="x", document={"a": 1},
                                       audit_id="aud-1", status="candidate"))
    saved = store.get_revision("new", 1)
    assert saved is not None and saved.document == {"a": 1} and saved.audit_id == "aud-1"


def test_a_later_save_without_history_fields_does_not_wipe_them(tmp_path) -> None:
    store = RunStore.sqlite(str(tmp_path / "runs.db"))
    store.save_revision(RevisionRecord(
        run_id="run-1", number=1, snapshot_hash="digest-a", document={"title": "SOW"},
        audit_id="audit-1", status="audited", reason="initial",
    ))
    # the approval node saves the same revision with the final snapshot digest but no history fields
    store.save_revision(RevisionRecord(run_id="run-1", number=1, snapshot_hash="digest-b"))
    stored = store.get_revision("run-1", 1)
    assert stored is not None
    assert stored.snapshot_hash == "digest-b", "the snapshot digest is updated"
    assert stored.document == {"title": "SOW"}, "the document history is kept"
    assert stored.audit_id == "audit-1" and stored.status == "audited" and stored.reason == "initial"
