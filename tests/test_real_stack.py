"""Integration negatives against real Qdrant and PostgreSQL (FIN-501 / FIN-502).

These tests are skipped unless the endpoints are exported. **A skip is NOT RUN, not PASS** -- the
release gate treats them as unexecuted rather than satisfied, which is the distinction the
specification asks for.

    SOWSPRINT_TEST_QDRANT=http://127.0.0.1:16333
    SOWSPRINT_TEST_POSTGRES=postgresql://user:pass@host:port/db
"""

from __future__ import annotations

import os

import pytest

QDRANT_URL = os.environ.get("SOWSPRINT_TEST_QDRANT", "")
POSTGRES_URL = os.environ.get("SOWSPRINT_TEST_POSTGRES", "")

requires_qdrant = pytest.mark.skipif(not QDRANT_URL, reason="NOT RUN: no real Qdrant configured")
requires_postgres = pytest.mark.skipif(not POSTGRES_URL, reason="NOT RUN: no real PostgreSQL configured")


@requires_qdrant
class TestRealQdrant:
    """FIN-501: the pipeline stores and serves the corpus on a real Qdrant server."""

    def test_the_corpus_indexes_into_a_real_collection(self) -> None:
        from sowsprint.config import Settings, VectorBackend
        from sowsprint.rag.pipeline import RagPipeline

        settings = Settings(vector_backend=VectorBackend.QDRANT, embedding_dim=768, log_json=False)
        settings.qdrant_url = QDRANT_URL
        pipeline = RagPipeline(settings)
        stats = pipeline.ensure_indexed()
        assert pipeline.retriever.store.count() > 0, stats.summary()

    def test_retrieval_returns_citations_from_the_real_collection(self) -> None:
        from sowsprint.config import Settings, VectorBackend
        from sowsprint.rag.pipeline import RagPipeline

        settings = Settings(vector_backend=VectorBackend.QDRANT, embedding_dim=768, log_json=False)
        settings.qdrant_url = QDRANT_URL
        pipeline = RagPipeline(settings)
        pipeline.ensure_indexed()
        result = pipeline.retriever.retrieve("records retention and deletion obligations", final_k=5)
        chunks = list(getattr(result, "chunks", []) or [])
        assert chunks, "a real collection returned nothing for a retention query"
        assert all(getattr(chunk, "citation", "") for chunk in chunks)


@requires_postgres
class TestRealPostgres:
    """FIN-502: the scope rules hold on a real server, not only on SQLite."""

    def test_a_foreign_scope_is_refused(self, tmp_path) -> None:
        from sowsprint.storage.scoping import CustomerScope, ScopeMismatchError
        from sowsprint.storage.store import RunRecord, RunStore

        store = RunStore.postgres(POSTGRES_URL)
        run_id = f"it-foreign-{os.getpid()}"
        store.save_run(RunRecord(run_id=run_id, title="isolation", customer_scope="acme/DEMO-FIN"))
        with pytest.raises(ScopeMismatchError):
            store.get_run(run_id, scope=CustomerScope("acme", "DEMO-IND"))

    def test_an_unscoped_read_is_refused(self) -> None:
        from sowsprint.storage.scoping import MissingScopeError
        from sowsprint.storage.store import RunStore

        store = RunStore.postgres(POSTGRES_URL)
        run_id = f"it-unscoped-{os.getpid()}"
        from sowsprint.storage.store import RunRecord

        store.save_run(RunRecord(run_id=run_id, title="isolation", customer_scope="acme/DEMO-FIN"))
        with pytest.raises(MissingScopeError):
            store.get_run(run_id)

    def test_the_listing_filter_runs_in_sql(self) -> None:
        from sowsprint.storage.scoping import CustomerScope
        from sowsprint.storage.store import RunRecord, RunStore

        store = RunStore.postgres(POSTGRES_URL)
        store.save_run(RunRecord(run_id=f"it-a-{os.getpid()}", customer_scope="acme/DEMO-FIN"))
        store.save_run(RunRecord(run_id=f"it-b-{os.getpid()}", customer_scope="acme/DEMO-IND"))
        a = {run.run_id for run in store.list_runs(scope=CustomerScope("acme", "DEMO-FIN"))}
        assert f"it-a-{os.getpid()}" in a
        assert f"it-b-{os.getpid()}" not in a

    def test_isolation_survives_a_reconnect(self) -> None:
        """A restart must not lose the scope: it is a property of stored data."""
        from sowsprint.storage.scoping import CustomerScope, ScopeMismatchError
        from sowsprint.storage.store import RunRecord, RunStore

        run_id = f"it-restart-{os.getpid()}"
        RunStore.postgres(POSTGRES_URL).save_run(
            RunRecord(run_id=run_id, title="restart", customer_scope="acme/DEMO-FIN")
        )
        reopened = RunStore.postgres(POSTGRES_URL)
        with pytest.raises(ScopeMismatchError):
            reopened.get_run(run_id, scope=CustomerScope("acme", "DEMO-IND"))

    def test_the_checkpointer_connects(self) -> None:
        from sowsprint.storage.checkpointer import build_checkpointer

        assert build_checkpointer(POSTGRES_URL) is not None
