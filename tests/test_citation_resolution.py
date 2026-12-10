"""Citations resolve against the version they were written about.

The failure this prevents has no error in it: a report cites a chunk, the corpus is re-indexed, and
the chunk id now points at different text. A resolver that looks up by id alone returns the current
text beside a finding written about the old one. The reader sees a quote that does not say what the
finding claims, and cannot tell which of the two is wrong.
"""

from __future__ import annotations

import pytest

from sowsprint.rag.chunking import SparseVector
from sowsprint.rag.resolve import (
    Citation,
    ResolutionStatus,
    citations_from_report,
    resolve_all,
    resolve_citation,
    summary,
)
from sowsprint.rag.store import InMemoryStore, StorePoint


def _versioned(store: InMemoryStore, version: str, text: str, digest: str) -> None:
    store.upsert(
        [
            StorePoint(
                chunk_id="clause-7",
                dense=[1.0, 0.0],
                sparse=SparseVector([1], [1.0]),
                payload={
                    "chunk_id": "clause-7",
                    "text": text,
                    "document_version_id": version,
                    "source_hash": digest,
                    "jurisdiction": "EU",
                },
            )
        ]
    )


@pytest.fixture
def store() -> InMemoryStore:
    memory = InMemoryStore()
    _versioned(memory, "1", "The Supplier shall pay within 30 days.", "hash-v1")
    _versioned(memory, "2", "The Supplier shall pay within 60 days.", "hash-v2")
    return memory


class TestResolvingTheCitedVersion:
    def test_the_old_version_is_returned_not_the_current_one(self, store: InMemoryStore) -> None:
        """This is the whole point: the report was written about version 1."""
        result = resolve_citation(store, Citation("clause-7", document_version_id="1", source_hash="hash-v1"))
        assert result.status is ResolutionStatus.EXACT
        assert "30 days" in result.text

    def test_the_new_version_resolves_to_its_own_text(self, store: InMemoryStore) -> None:
        result = resolve_citation(store, Citation("clause-7", document_version_id="2", source_hash="hash-v2"))
        assert result.status is ResolutionStatus.EXACT
        assert "60 days" in result.text

    def test_a_changed_hash_is_reported_as_changed(self, store: InMemoryStore) -> None:
        result = resolve_citation(store, Citation("clause-7", document_version_id="1", source_hash="other"))
        assert result.status is ResolutionStatus.CHANGED
        assert result.note

    def test_a_version_that_is_gone_is_reported_as_superseded(self, store: InMemoryStore) -> None:
        result = resolve_citation(store, Citation("clause-7", document_version_id="9"))
        assert result.status is ResolutionStatus.SUPERSEDED
        assert "9" in result.note
        assert "1" in result.note and "2" in result.note

    def test_a_chunk_that_never_existed_is_missing(self, store: InMemoryStore) -> None:
        result = resolve_citation(store, Citation("no-such-chunk", document_version_id="1"))
        assert result.status is ResolutionStatus.MISSING


class TestWhatIsUsable:
    def test_only_an_exact_resolution_is_usable_as_evidence(self, store: InMemoryStore) -> None:
        exact = resolve_citation(store, Citation("clause-7", "1", "hash-v1"))
        changed = resolve_citation(store, Citation("clause-7", "1", "other"))
        assert exact.usable
        assert not changed.usable


class TestReportsWithoutVersions:
    def test_a_citation_from_before_versioning_still_resolves(self) -> None:
        """Nobody is going to re-issue old reports to add a version field."""
        store = InMemoryStore()
        _versioned(store, "1", "text", "hash-v1")
        result = resolve_citation(store, Citation("clause-7"))
        assert result.status is ResolutionStatus.EXACT
        assert result.usable

    def test_an_unversioned_citation_says_so(self) -> None:
        store = InMemoryStore()
        _versioned(store, "1", "text", "hash-v1")
        assert "no version" in resolve_citation(store, Citation("clause-7")).note


class TestReportShapes:
    def test_citations_are_read_from_a_list_of_dicts(self) -> None:
        citations = citations_from_report(
            {"citations": [{"chunk_id": "a", "document_version_id": "2", "source_hash": "h"}]}
        )
        assert citations == [Citation("a", "2", "h")]

    def test_plain_chunk_ids_from_old_reports_are_accepted(self) -> None:
        citations = citations_from_report({"citations": ["a", "b"]})
        assert [c.chunk_id for c in citations] == ["a", "b"]

    def test_an_empty_report_yields_nothing(self) -> None:
        assert citations_from_report({}) == []

    def test_resolve_all_preserves_order(self, store: InMemoryStore) -> None:
        results = resolve_all(store, [Citation("clause-7", "2"), Citation("clause-7", "1")])
        assert "60 days" in results[0].text
        assert "30 days" in results[1].text

    def test_the_summary_counts_by_status(self, store: InMemoryStore) -> None:
        results = resolve_all(
            store,
            [Citation("clause-7", "1", "hash-v1"), Citation("clause-7", "9"), Citation("nope", "1")],
        )
        assert summary(results) == {"exact": 1, "superseded": 1, "missing": 1}
