"""Corpus provenance: versions, spans, idempotency, quarantine and readiness.

The four rules DATA-403 exists to enforce, each tested against the failure it prevents:

* a chunk that cannot name its version cannot be cited;
* a rerun that creates duplicates is not idempotent;
* a new version that replaces the old one destroys the evidence a report cited;
* a quarantined document that is dropped instead of recorded is a gap nobody knows about.
"""

from __future__ import annotations

import json
import pathlib

import pytest

from sowsprint.corpus import (
    ChunkRecord,
    CorpusManifest,
    CorpusStatus,
    DocumentVersion,
    QuarantineReason,
    SourceKind,
    SourceRecord,
    Span,
    load_acquisition,
    normalise,
    prepare,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAYMENT = "The Supplier shall pay EUR 120,000 within 30 days of each invoice."


def _version(number: int = 1, text: str = PAYMENT, document_id: str = "DOC-1") -> DocumentVersion:
    return DocumentVersion.build(
        document_id=document_id,
        number=number,
        raw_text=text,
        normalised_text=normalise(prepare(text)),
    )


def _manifest() -> CorpusManifest:
    manifest = CorpusManifest("corpus-1", "DEMO-FIN")
    manifest.add_source(SourceRecord("SRC-1", "Synthetic policy", SourceKind.SYNTHETIC_CUSTOMER, "MIT"))
    return manifest


class TestVersionsAndSpans:
    def test_a_chunk_names_its_version_and_span(self) -> None:
        manifest = _manifest()
        version = manifest.add_version(_version())
        chunk = manifest.add_chunk(
            ChunkRecord("c1", "DOC-1", version.version_id, Span(0, 41, "1. Fees"), PAYMENT[:41])
        )
        assert chunk.version_id == version.version_id
        assert chunk.span.extract(PAYMENT) == chunk.text

    def test_a_chunk_citing_an_absent_version_is_refused(self) -> None:
        manifest = _manifest()
        with pytest.raises(ValueError, match="not in the manifest"):
            manifest.add_chunk(ChunkRecord("c1", "DOC-1", "DOC-1@v9-deadbeef", Span(0, 10), PAYMENT[:10]))

    def test_an_empty_span_is_refused(self) -> None:
        manifest = _manifest()
        version = manifest.add_version(_version())
        with pytest.raises(ValueError, match="empty span"):
            manifest.add_chunk(ChunkRecord("c1", "DOC-1", version.version_id, Span(5, 5), ""))

    def test_the_locator_is_readable(self) -> None:
        span = Span(10, 30, "")
        chunk = ChunkRecord("c1", "DOC-1", "v", span, "", ("1. Fees", "1.2 Payment"))
        assert "1. Fees › 1.2 Payment" in chunk.locator()
        assert "[10:30]" in chunk.locator()

    def test_offsets_are_into_the_original_not_the_normalised_text(self) -> None:
        """A span that points at the wrong characters is worse than no span."""
        original = "a\t\tb c"
        assert len(normalise(original)) == len(original)
        assert normalise(original)[0] == "a"


class TestIdempotency:
    def test_re_ingesting_the_same_text_produces_the_same_version(self) -> None:
        manifest = _manifest()
        first = manifest.add_version(_version())
        second = manifest.add_version(_version())
        assert first.version_id == second.version_id
        assert len(manifest.versions) == 1

    def test_a_different_text_produces_a_different_version(self) -> None:
        manifest = _manifest()
        first = manifest.add_version(_version(1))
        second = manifest.add_version(_version(2, PAYMENT.replace("30", "60")))
        assert first.version_id != second.version_id
        assert len(manifest.versions) == 2


class TestVersionsCoexist:
    def test_the_older_version_stays_addressable(self) -> None:
        """A report citing version 1 must resolve against version 1 after version 2 exists."""
        manifest = _manifest()
        first = manifest.add_version(_version(1))
        manifest.add_version(_version(2, PAYMENT.replace("30", "60")))
        assert first.version_id in manifest.versions
        assert manifest.latest_version("DOC-1").number == 2

    def test_versions_of_a_document_are_ordered(self) -> None:
        manifest = _manifest()
        manifest.add_version(_version(1))
        manifest.add_version(_version(2, PAYMENT.replace("30", "60")))
        assert [version.number for version in manifest.versions_of("DOC-1")] == [1, 2]

    def test_content_hashes_are_both_recorded(self) -> None:
        """Raw proves the file has not changed; normalised proves the text has not."""
        version = _version()
        assert version.raw_sha256
        assert version.normalised_sha256
        assert version.raw_sha256 != version.raw_sha256[:10]


class TestQuarantine:
    def test_an_unknown_licence_is_quarantined_not_dropped(self) -> None:
        manifest = CorpusManifest("c", "DEMO-FIN")
        entry = manifest.add_source(SourceRecord("S-1", "Unknown", SourceKind.PUBLIC_REFERENCE, ""))
        assert entry is not None
        assert entry.reason is QuarantineReason.UNKNOWN_LICENCE
        assert "S-1" not in manifest.sources
        assert manifest.quarantine

    def test_the_explanation_says_why(self) -> None:
        manifest = CorpusManifest("c", "DEMO-FIN")
        entry = manifest.add_source(SourceRecord("S-1", "Unknown", SourceKind.PUBLIC_REFERENCE, "TBD"))
        assert "licence" in entry.describe().lower()

    def test_a_known_licence_is_admitted(self) -> None:
        manifest = CorpusManifest("c", "DEMO-FIN")
        assert manifest.add_source(SourceRecord("S-1", "Known", SourceKind.PUBLIC_REFERENCE, "CC BY 4.0")) is None
        assert "S-1" in manifest.sources


class TestReadiness:
    def test_a_corpus_with_quarantine_cannot_be_promoted(self) -> None:
        manifest = CorpusManifest("c", "DEMO-FIN")
        manifest.add_version(_version())
        manifest.add_source(SourceRecord("S-1", "Unknown", SourceKind.PUBLIC_REFERENCE, ""))
        assert manifest.promote() is CorpusStatus.DRAFT

    def test_a_clean_corpus_promotes(self) -> None:
        manifest = _manifest()
        version = manifest.add_version(_version())
        manifest.add_chunk(ChunkRecord("c1", "DOC-1", version.version_id, Span(0, 41), PAYMENT[:41]))
        assert manifest.promote() is CorpusStatus.READY
        assert manifest.status.searchable

    def test_an_empty_corpus_is_not_ready(self) -> None:
        """No sources and no versions is a corpus that has not been built, not one that passes."""
        assert CorpusManifest("c", "DEMO-FIN").promote() is CorpusStatus.DRAFT

    def test_a_chunk_from_the_wrong_document_is_caught(self) -> None:
        manifest = _manifest()
        version = manifest.add_version(_version())
        manifest.chunks["c1"] = ChunkRecord("c1", "OTHER-DOC", version.version_id, Span(0, 10), "text")
        assert any("belongs to" in problem for problem in manifest.validate())


class TestLicensing:
    def test_public_reference_material_is_not_licensed_for_publication(self) -> None:
        """Public access is not unrestricted reuse."""
        assert not SourceKind.PUBLIC_REFERENCE.licensed_for_publication
        assert SourceKind.SYNTHETIC_CUSTOMER.licensed_for_publication

    def test_a_publisher_attested_hash_is_distinguished_from_a_local_one(self) -> None:
        """One proves the file has not changed; the other proves it is the file."""
        local = SourceRecord("S-1", "T", SourceKind.PUBLIC_REFERENCE, "MIT", sha256="abc")
        attested = SourceRecord("S-2", "T", SourceKind.PUBLIC_REFERENCE, "MIT", sha256="abc", expected_sha256="abc")
        assert not local.publisher_attested
        assert attested.publisher_attested


class TestTheRealAcquisition:
    """The loader against the eight sources that were actually fetched."""

    def test_all_eight_are_admitted(self) -> None:
        manifest = load_acquisition(
            ROOT / "data/public_corpus/manifest.json",
            report_path=ROOT / "data/public_corpus/raw_review/download_report.json",
        )
        assert len(manifest.sources) == 8
        assert manifest.quarantine == []

    def test_every_source_carries_a_licence(self) -> None:
        manifest = load_acquisition(
            ROOT / "data/public_corpus/manifest.json",
            report_path=ROOT / "data/public_corpus/raw_review/download_report.json",
        )
        assert all(source.licence_known() for source in manifest.sources.values())

    def test_only_cuad_has_a_publisher_attested_hash(self) -> None:
        manifest = load_acquisition(
            ROOT / "data/public_corpus/manifest.json",
            report_path=ROOT / "data/public_corpus/raw_review/download_report.json",
        )
        attested = [sid for sid, source in manifest.sources.items() if source.publisher_attested]
        assert attested == ["CUAD-01"]

    def test_a_registry_without_a_report_quarantines_everything(self, tmp_path: pathlib.Path) -> None:
        """A source whose bytes nobody fetched cannot be cited."""
        registry = json.loads((ROOT / "data/public_corpus/manifest.json").read_text(encoding="utf-8"))
        path = tmp_path / "manifest.json"
        path.write_text(json.dumps(registry), encoding="utf-8")
        manifest = load_acquisition(path)
        assert not manifest.sources
        assert len(manifest.quarantine) == 8
