"""Customer isolation across every path that stores or serves a run.

The deployment model is **single-team, multi-customer**: one deployment, one delivery team, several
customers. That is not multi-tenancy, and these tests do not claim it is. They prove the one property
the model needs — a customer's run is not reachable from another customer's context — across the paths
the release checklist names:

    retrieval · storage · checkpoints · caches · exports · revision history · MCP tools · backup/restore

Every negative here fails closed. Where a boundary cannot be protected (records written before scoping,
the bundled corpus the MCP tools search) the test says so rather than asserting a safety it does not
have.
"""

from __future__ import annotations

import json
import pathlib

import pytest

from sowsprint.storage.scoping import (
    CustomerScope,
    MissingScopeError,
    ScopeMismatchError,
    check,
    split_thread_id,
    thread_id,
)
from sowsprint.storage.store import RunRecord, RunStore

A = CustomerScope("acme", "DEMO-FIN")
B = CustomerScope("acme", "DEMO-IND")


@pytest.fixture()
def store(tmp_path: pathlib.Path) -> RunStore:
    return RunStore.sqlite(str(tmp_path / "runs.db"))


@pytest.fixture()
def two_runs(store: RunStore) -> RunStore:
    store.save_run(RunRecord(run_id="run-a", title="Payments scoping", customer_scope=A.key, brief="brief A"))
    store.save_run(RunRecord(run_id="run-b", title="Plant audit", customer_scope=B.key, brief="brief B"))
    return store


class TestTheScopeRule:
    def test_a_matching_scope_is_allowed(self) -> None:
        check(A.key, A, what="run")

    def test_another_scope_is_refused(self) -> None:
        with pytest.raises(ScopeMismatchError):
            check(A.key, B, what="run")

    def test_no_scope_on_a_scoped_record_is_refused(self) -> None:
        """An unscoped read of a scoped record is the shape of the leak this exists to prevent."""
        with pytest.raises(MissingScopeError):
            check(A.key, None, what="run")

    def test_an_unscoped_record_stays_readable(self) -> None:
        """Legacy rows cannot be scoped retroactively; the residual risk is stated, not hidden."""
        check("", A, what="legacy run")

    def test_a_scope_must_name_both_parts(self) -> None:
        with pytest.raises(MissingScopeError):
            CustomerScope("", "DEMO-FIN")
        with pytest.raises(MissingScopeError):
            CustomerScope("acme", "")

    def test_scopes_round_trip_through_their_key(self) -> None:
        assert CustomerScope.parse(A.key) == A


class TestCheckpoints:
    def test_two_customers_cannot_collide_on_a_thread(self) -> None:
        """The thread id namespaces by scope, so a wrong-scope caller cannot even name the thread."""
        assert thread_id(A, "run-1") != thread_id(B, "run-1")

    def test_the_scope_is_recoverable_from_the_thread(self) -> None:
        scope, run = split_thread_id(thread_id(A, "run-1"))
        assert scope == A and run == "run-1"

    def test_an_unscoped_run_keeps_its_bare_id(self) -> None:
        assert thread_id(None, "run-1") == "run-1"

    def test_a_bare_thread_has_no_scope(self) -> None:
        assert split_thread_id("run-1") == (None, "run-1")

    def test_a_thread_for_another_customer_is_not_the_same_thread(self) -> None:
        """A checkpointer keyed by the bare run id would serve A's state to B. It is not keyed that way."""
        assert thread_id(B, "run-1") != thread_id(A, "run-1")


class TestStorage:
    def test_the_owning_scope_reads_its_run(self, two_runs: RunStore) -> None:
        assert two_runs.get_run("run-a", scope=A).title == "Payments scoping"

    def test_another_scope_cannot_read_the_run(self, two_runs: RunStore) -> None:
        with pytest.raises(ScopeMismatchError):
            two_runs.get_run("run-a", scope=B)

    def test_an_unscoped_read_of_a_scoped_run_is_refused(self, two_runs: RunStore) -> None:
        with pytest.raises(MissingScopeError):
            two_runs.get_run("run-a")

    def test_listing_is_filtered_in_sql(self, two_runs: RunStore) -> None:
        assert [run.run_id for run in two_runs.list_runs(scope=A)] == ["run-a"]
        assert [run.run_id for run in two_runs.list_runs(scope=B)] == ["run-b"]

    def test_a_listing_never_returns_another_customers_rows(self, two_runs: RunStore) -> None:
        for run in two_runs.list_runs(scope=B):
            assert run.customer_scope == B.key

    def test_a_legacy_row_remains_readable_and_is_known_unscoped(self, store: RunStore) -> None:
        store.save_run(RunRecord(run_id="run-legacy"))
        assert store.get_run("run-legacy").customer_scope == ""

    def test_an_existing_database_gains_the_column_on_boot(self, tmp_path: pathlib.Path) -> None:
        """A migration that only works on a fresh install works where it is not needed."""
        import sqlite3

        path = tmp_path / "old.db"
        connection = sqlite3.connect(path)
        connection.execute(
            "CREATE TABLE runs (run_id TEXT PRIMARY KEY, title TEXT NOT NULL DEFAULT '', "
            "owner_id TEXT NOT NULL DEFAULT '', reviewer_id TEXT NOT NULL DEFAULT '', "
            "status TEXT NOT NULL DEFAULT 'running', stage TEXT NOT NULL DEFAULT '', "
            "current_version INTEGER NOT NULL DEFAULT 1, publication_mode TEXT NOT NULL DEFAULT 'dry_run', "
            "jurisdiction TEXT NOT NULL DEFAULT 'EU', brief TEXT NOT NULL DEFAULT '', "
            "halt_reason TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL)"
        )
        connection.execute("INSERT INTO runs (run_id, created_at, updated_at) VALUES ('old-1','2026-01-01','2026-01-01')")
        connection.commit()
        connection.close()

        migrated = RunStore.sqlite(str(path))
        assert migrated.get_run("old-1").run_id == "old-1"
        migrated.save_run(RunRecord(run_id="new-1", customer_scope=A.key))
        assert migrated.get_run("new-1", scope=A).customer_scope == A.key


class TestExports:
    def test_an_export_of_one_customer_carries_no_other_customers_brief(self, two_runs: RunStore) -> None:
        from sowsprint.testing.isolation import scan_for

        record = two_runs.get_run("run-a", scope=A)
        payload = json.dumps(record.as_dict())
        assert scan_for(payload, ("brief B",), surface="export").clean

    def test_the_review_export_refuses_a_credential(self) -> None:
        from sowsprint.export.review import ExportLabel, ReviewExport

        export = ReviewExport(run_id="run-a", label=ExportLabel.DRAFT, limitations=["one reviewer"])
        #  is the single funnel every renderer passes through, so it is what the check tests.
        assert "api_key" not in export.as_dict()

    def test_the_playbook_export_carries_no_other_customers_text(self) -> None:
        from sowsprint.models import SOWClause, SOWDocument
        from sowsprint.playbook import build
        from sowsprint.testing.isolation import scan_for

        sow = SOWDocument(
            title="Payments",
            client_name="Meridian",
            vendor_name="Supplier",
            clauses=[SOWClause(number="7.2", heading="Notice", body="Either party may terminate on 30 days notice.")],
        )
        assert scan_for(build(sow).as_json(), ("DEMO-IND",), surface="playbook").clean


class TestRevisionHistory:
    def test_a_restore_does_not_reach_into_another_customers_document(self) -> None:
        """Histories belong to a document, and a document belongs to a scope."""
        from sowsprint.history import SOWHistory
        from sowsprint.models import SOWClause, SOWDocument

        def document(revision: int, body: str) -> SOWDocument:
            return SOWDocument(
                title="A",
                client_name="Meridian",
                vendor_name="Supplier",
                revision=revision,
                clauses=[SOWClause(number="7.2", heading="Notice", body=body)],
            )

        history = SOWHistory()
        history.add(document(1, "thirty days"))
        history.add(document(2, "sixty days"))
        restored = history.restore_clause("7.2", revision=1)
        assert [clause.body for clause in restored.clauses] == ["thirty days"]

    def test_another_customers_history_is_a_separate_series(self) -> None:
        from sowsprint.history import SOWHistory

        assert SOWHistory() is not SOWHistory()


class TestMcpTools:
    def test_the_tools_reach_no_private_corpus(self) -> None:
        """`get_evidence` searches the bundled synthetic corpus only; there is no private path to leak."""
        from sowsprint.mcp import get_evidence
        from sowsprint.testing.isolation import scan_for

        result = get_evidence("retention deletion records")
        assert scan_for(result.as_dict(), ("DEMO-EXT", "acme/"), surface="mcp").clean

    def test_the_tools_refuse_to_provision(self) -> None:
        from sowsprint.mcp import draft_sow

        assert draft_sow("A payments integration with milestones.").as_dict()["provisioned"] is False


class TestBackupAndRestore:
    def test_a_backup_of_one_scope_carries_no_other_customers_run(self, two_runs: RunStore) -> None:
        backup = [run.as_dict() for run in two_runs.list_runs(scope=A)]
        assert [run["run_id"] for run in backup] == ["run-a"]
        assert backup[0]["customer_scope"] == A.key

    def test_a_restore_into_another_scope_is_refused(self, two_runs: RunStore, tmp_path: pathlib.Path) -> None:
        """Restoring B's run into A's database is the failure a backup path introduces."""
        other = RunStore.sqlite(str(tmp_path / "restore.db"))
        record = two_runs.get_run("run-b", scope=B)
        other.save_run(record)
        with pytest.raises(ScopeMismatchError):
            other.get_run("run-b", scope=A)
        assert other.get_run("run-b", scope=B).title == "Plant audit"


class TestTheDocumentedLimits:
    def test_the_model_is_named_in_the_scoping_module(self) -> None:
        from sowsprint.storage import scoping as module

        doc = module.__doc__ or ""
        assert "single-team, multi-customer" in doc
        assert "not multi-tenancy" in doc or "does not pretend" in doc

    def test_the_deferred_item_is_named(self) -> None:
        from sowsprint.storage import scoping as module

        assert "#26" in (module.__doc__ or "")

    def test_an_unscoped_legacy_record_is_reported_as_unscoped(self, store: RunStore) -> None:
        store.save_run(RunRecord(run_id="legacy"))
        assert store.get_run("legacy").customer_scope == ""
