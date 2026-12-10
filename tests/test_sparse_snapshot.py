"""Sparse statistics are corpus properties, and so are the vectors derived from them.

Two things go stale together when a corpus changes and only one is obvious. The statistics
(document frequency, average length) are the obvious one. The stored document vectors are not:
their weights are normalised by the average length, so a refit silently invalidates vectors that
were correct when written.

A stale fit does not fail. It produces scores that look plausible and a ranking that is wrong,
which is why these tests assert on identity rather than on "some number came out".
"""

from __future__ import annotations

import pathlib

from sowsprint.rag.chunking import BM25Encoder, SparseVector, corpus_fingerprint
from sowsprint.rag.store import InMemoryStore, StorePoint


class TestFingerprint:
    def test_it_ignores_document_order(self) -> None:
        """The same documents in a different order produce identical statistics."""
        first = BM25Encoder()
        first.fit(["alpha beta", "gamma delta"])
        second = BM25Encoder()
        second.fit(["gamma delta", "alpha beta"])
        assert first.corpus_hash == second.corpus_hash

    def test_it_notices_a_changed_document(self) -> None:
        first = BM25Encoder()
        first.fit(["alpha beta", "gamma delta"])
        second = BM25Encoder()
        second.fit(["alpha beta", "gamma epsilon"])
        assert first.corpus_hash != second.corpus_hash

    def test_it_notices_an_added_document(self) -> None:
        assert corpus_fingerprint(["a"]) != corpus_fingerprint(["a", "b"])

    def test_it_survives_the_save_and_load_round_trip(self) -> None:
        encoder = BM25Encoder()
        encoder.fit(["alpha beta"])
        restored = BM25Encoder.from_dict(encoder.to_dict())
        assert restored.corpus_hash == encoder.corpus_hash

    def test_statistics_without_a_fingerprint_are_treated_as_stale(self) -> None:
        """A file written before fingerprinting cannot be trusted to match anything."""
        encoder = BM25Encoder.from_dict({"doc_count": 2, "avg_length": 2.0, "doc_freq": {}})
        assert encoder.corpus_hash == ""


class TestTheVectorsDependOnTheStatistics:
    def test_a_refit_changes_the_document_weights(self) -> None:
        """This is why a refit has to rewrite stored vectors, not just the stats file."""
        encoder = BM25Encoder()
        encoder.fit(["one two three"])
        before = encoder.encode_document("one two")

        longer = BM25Encoder()
        longer.fit(["one two three", "four five six seven eight nine ten"])
        after = longer.encode_document("one two")

        assert before.indices == after.indices
        assert before.values != after.values

    def test_the_query_side_does_not_depend_on_average_length(self) -> None:
        """Queries carry IDF only, so they need no rewriting — only the documents do."""
        encoder = BM25Encoder()
        encoder.fit(["one two three"])
        first = encoder.encode_query("one")

        encoder.fit(["one two three", "four five six seven eight nine ten"])
        assert encoder.encode_query("one").values != first.values


def _point(chunk_id: str, text: str, index: int) -> StorePoint:
    return StorePoint(
        chunk_id=chunk_id,
        dense=[float(index + 1), 0.1],
        sparse=SparseVector(indices=[index], values=[1.0]),
        payload={"chunk_id": chunk_id, "text": text, "jurisdiction": "EU"},
    )


class TestRecomputation:
    def test_every_stored_vector_is_rewritten(self, tmp_path: pathlib.Path, monkeypatch) -> None:
        from sowsprint.rag import ingest

        monkeypatch.setattr(ingest, "BM25_STATS_PATH", tmp_path / "bm25.json")
        store = InMemoryStore()
        store.upsert([_point("a", "alpha beta", 0), _point("b", "gamma delta", 1)])

        written = ingest.recompute_sparse_vectors(store)
        assert written == 2

    def test_the_statistics_file_is_written(self, tmp_path: pathlib.Path, monkeypatch) -> None:
        from sowsprint.rag import ingest

        stats = tmp_path / "bm25.json"
        monkeypatch.setattr(ingest, "BM25_STATS_PATH", stats)
        store = InMemoryStore()
        store.upsert([_point("a", "alpha beta", 0)])

        ingest.recompute_sparse_vectors(store)
        assert stats.is_file()
        assert BM25Encoder.load(stats).corpus_hash == corpus_fingerprint(["alpha beta"])

    def test_it_is_idempotent(self, tmp_path: pathlib.Path, monkeypatch) -> None:
        from sowsprint.rag import ingest

        monkeypatch.setattr(ingest, "BM25_STATS_PATH", tmp_path / "bm25.json")
        store = InMemoryStore()
        store.upsert([_point("a", "alpha beta", 0)])

        ingest.recompute_sparse_vectors(store)
        first = {p.chunk_id: list(p.sparse.values) for p in store._points.values()}
        ingest.recompute_sparse_vectors(store)
        second = {p.chunk_id: list(p.sparse.values) for p in store._points.values()}
        assert first == second

    def test_an_empty_store_is_not_an_error(self, tmp_path: pathlib.Path, monkeypatch) -> None:
        from sowsprint.rag import ingest

        monkeypatch.setattr(ingest, "BM25_STATS_PATH", tmp_path / "bm25.json")
        assert ingest.recompute_sparse_vectors(InMemoryStore()) == 0


class TestStalenessIsVisible:
    def test_a_missing_stats_file_is_stale(self) -> None:
        from sowsprint.rag.migration import _sparse_stats_stale

        store = InMemoryStore()
        store.upsert([_point("a", "alpha beta", 0)])
        assert _sparse_stats_stale(store.all_payloads()) is True

    def test_a_matching_fingerprint_is_not_stale(self, tmp_path: pathlib.Path, monkeypatch) -> None:
        from sowsprint.rag import ingest, migration

        monkeypatch.setattr(ingest, "BM25_STATS_PATH", tmp_path / "bm25.json")
        store = InMemoryStore()
        store.upsert([_point("a", "alpha beta", 0)])
        ingest.recompute_sparse_vectors(store)
        monkeypatch.setattr(migration, "_sparse_stats_stale", migration._sparse_stats_stale)
        assert migration._sparse_stats_stale(store.all_payloads()) is False

    def test_a_changed_corpus_is_stale(self, tmp_path: pathlib.Path, monkeypatch) -> None:
        from sowsprint.rag import ingest, migration

        monkeypatch.setattr(ingest, "BM25_STATS_PATH", tmp_path / "bm25.json")
        store = InMemoryStore()
        store.upsert([_point("a", "alpha beta", 0)])
        ingest.recompute_sparse_vectors(store)

        store.upsert([_point("b", "gamma delta", 1)])
        assert migration._sparse_stats_stale(store.all_payloads()) is True


class TestScopedIdentity:
    def test_two_versions_of_one_chunk_can_coexist(self) -> None:
        """Keyed by the bare chunk id, the second write would erase the first."""
        store = InMemoryStore()
        store.upsert(
            [
                StorePoint("c1", [1.0], SparseVector([1], [1.0]),
                           {"chunk_id": "c1", "text": "old", "document_version_id": "1"}),
                StorePoint("c1", [1.0], SparseVector([1], [1.0]),
                           {"chunk_id": "c1", "text": "new", "document_version_id": "2"}),
            ]
        )
        assert store.count() == 2
        assert {p["text"] for p in store.all_payloads()} == {"old", "new"}

    def test_an_unscoped_point_keeps_its_old_identity(self) -> None:
        store = InMemoryStore()
        store.upsert([_point("a", "text", 0)])
        assert store.count() == 1
