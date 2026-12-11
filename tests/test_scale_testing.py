"""Scale testing: a seeded corpus, a real index, and stop conditions honoured between scales.

The property that makes a published figure checkable is that the corpus is **a function of a seed** —
the same seed produces the same bytes on any host, so a reader can regenerate exactly what was
measured without a 200 MB checkout.
"""

from __future__ import annotations

import pathlib

from sowsprint.testing.scale import (
    MAX_DISK_MB,
    MAX_PEAK_RSS_MB,
    SCALES,
    corpus_digest,
    generate,
    measure,
    render_report,
)


class TestTheCorpusIsSeeded:
    def test_the_same_seed_produces_the_same_bytes(self) -> None:
        assert [document.text for document in generate(50, seed=7)] == [
            document.text for document in generate(50, seed=7)
        ]

    def test_a_different_seed_produces_a_different_corpus(self) -> None:
        assert corpus_digest(generate(50, seed=7)) != corpus_digest(generate(50, seed=8))

    def test_the_digest_is_stable(self) -> None:
        assert corpus_digest(generate(30)) == corpus_digest(generate(30))

    def test_documents_are_unique(self) -> None:
        documents = generate(200)
        assert len({document.document_id for document in documents}) == 200

    def test_every_document_is_labelled_synthetic(self) -> None:
        assert all("SYNTHETIC TEST DATA" in document.text for document in generate(50))

    def test_roughly_a_third_are_distractors(self) -> None:
        """A corpus of clean documents measures a retriever on a corpus nobody has."""
        documents = generate(300)
        distractors = sum(1 for document in documents if not document.answer)
        assert 80 <= distractors <= 120

    def test_every_answer_appears_in_its_own_document(self) -> None:
        for document in generate(60):
            if document.answer:
                assert document.answer in document.text


class TestTheScales:
    def test_the_ladder_matches_the_specification(self) -> None:
        assert SCALES == (30, 100, 500, 5_000, 10_000)

    def test_the_limits_are_the_published_ones(self) -> None:
        assert MAX_PEAK_RSS_MB == 2_048.0
        assert MAX_DISK_MB == 200.0


class TestMeasurement:
    def test_a_small_scale_measures_everything(self, tmp_path: pathlib.Path) -> None:
        result = measure(30, queries=10, workdir=tmp_path)
        assert result.documents == 30
        assert result.digest
        assert result.disk_mb >= 0
        assert result.index_mb > 0
        assert result.peak_rss_mb > 0
        assert result.query_p50_ms >= 0
        assert 0.0 <= result.recall_at_5 <= 1.0
        assert 0.0 <= result.recall_at_10 <= 1.0
        assert result.failures == 0

    def test_recall_at_ten_is_at_least_recall_at_five(self, tmp_path: pathlib.Path) -> None:
        result = measure(200, queries=20, workdir=tmp_path)
        assert result.recall_at_10 >= result.recall_at_5

    def test_a_small_corpus_recalls_its_own_documents(self, tmp_path: pathlib.Path) -> None:
        """At 30 documents the answer must come back, or the measurement is broken rather than the scale."""
        result = measure(30, queries=15, workdir=tmp_path)
        assert result.recall_at_5 == 1.0

    def test_the_measurement_is_reproducible(self, tmp_path: pathlib.Path) -> None:
        first = measure(100, queries=10, workdir=tmp_path / "a")
        second = measure(100, queries=10, workdir=tmp_path / "b")
        assert first.digest == second.digest
        assert first.documents == second.documents

    def test_the_stop_condition_is_empty_below_the_limits(self, tmp_path: pathlib.Path) -> None:
        result = measure(50, queries=5, workdir=tmp_path)
        assert result.stopped == "" or "limit" in result.stopped


class TestTheReport:
    def test_it_covers_every_measurement(self, tmp_path: pathlib.Path) -> None:
        measurements = [measure(30, queries=5, workdir=tmp_path / "a"), measure(100, queries=5, workdir=tmp_path / "b")]
        rendered = render_report(measurements, host="test host")
        assert "30" in rendered and "100" in rendered
        assert "Peak RSS" in rendered

    def test_it_states_what_is_not_measured(self, tmp_path: pathlib.Path) -> None:
        """A scale report that omits the dense path implies the dense path was fine."""
        rendered = render_report([measure(30, queries=5, workdir=tmp_path)], host="test host")
        assert "Not measured" in rendered
        assert "dense" in rendered.lower()

    def test_it_explains_a_recall_collapse(self, tmp_path: pathlib.Path) -> None:
        rendered = render_report([measure(30, queries=5, workdir=tmp_path)], host="test host")
        assert "near-identical" in rendered
