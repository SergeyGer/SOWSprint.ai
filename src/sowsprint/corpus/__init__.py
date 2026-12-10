"""Provenance for a customer corpus: sources, documents, versions, spans and quarantine.

Why this module exists before any corpus does
---------------------------------------------
A corpus is a set of claims about where text came from. "This chunk supports that obligation" is only
checkable if the chunk knows which document version it was cut from, at which offsets, under which
licence, and whether anything about that document was still under review when it was indexed.

Building the documents first and the provenance second is how a benchmark ends up unable to say what
its own labels are about.

The four rules this enforces
----------------------------
**Every chunk resolves to a version and a span.** Not to a document — a *version*. A clause that says
"30 days" and a revision that says "60 days" are the same document at different points, and evidence
that cannot name which one it is cannot be cited.

**Re-ingestion is idempotent.** The same input produces the same ids and no duplicates. That is what
makes a rerun safe rather than a second corpus.

**A new version never silently replaces evidence a report already cites.** The old version stays
addressable; a citation resolves against the version it was written about, which the resolution
module already knows how to do.

**Unknown licences and parse failures are quarantined, not dropped.** A document nobody classified is
a decision waiting to be made, and a document silently omitted is a gap nobody knows about.
"""

from __future__ import annotations

import hashlib
import pathlib
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

#: Schema version of the provenance records themselves.
PROVENANCE_VERSION = 1


class SourceKind(str, Enum):
    """Where a source came from. The kind decides what the corpus may do with it."""

    PUBLIC_REFERENCE = "public_reference"
    SYNTHETIC_CUSTOMER = "synthetic_customer"

    @property
    def licensed_for_publication(self) -> bool:
        """Whether text from this kind may appear in a published artefact.

        Synthetic material is ours. Public reference material is **not**: public access is not
        unrestricted reuse, and the licences differ per source.
        """
        return self is SourceKind.SYNTHETIC_CUSTOMER


class CorpusStatus(str, Enum):
    """Whether a corpus may be queried."""

    DRAFT = "draft"
    READY = "ready"
    QUARANTINED = "quarantined"

    @property
    def searchable(self) -> bool:
        return self is CorpusStatus.READY


class QuarantineReason(str, Enum):
    UNKNOWN_LICENCE = "unknown_licence"
    PARSE_ERROR = "parse_error"
    UNCLEAR_AUTHORITY = "unclear_authority"
    CHECKSUM_MISMATCH = "checksum_mismatch"
    NO_SPANS = "no_spans"

    @property
    def explanation(self) -> str:
        return {
            QuarantineReason.UNKNOWN_LICENCE: "no licence recorded, so reuse cannot be justified",
            QuarantineReason.PARSE_ERROR: "the document could not be parsed into spans",
            QuarantineReason.UNCLEAR_AUTHORITY: "it is unclear whose policy this is",
            QuarantineReason.CHECKSUM_MISMATCH: "the bytes do not match the recorded hash",
            QuarantineReason.NO_SPANS: "the document parsed to nothing citable",
        }[self]


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Span:
    """An exact region of the original text.

    Offsets are into the **original** document, not the normalised one, so a citation can be checked
    against the file the customer sent rather than against our processing of it.
    """

    start: int
    end: int
    heading: str = ""
    page: int | None = None

    @property
    def length(self) -> int:
        return max(0, self.end - self.start)

    def extract(self, text: str) -> str:
        return text[self.start : self.end]

    def covers(self, other: Span) -> bool:
        return self.start <= other.start and other.end <= self.end


@dataclass(frozen=True)
class DocumentVersion:
    """One immutable version of a document."""

    version_id: str
    document_id: str
    number: int
    raw_sha256: str
    normalised_sha256: str
    effective_date: str = ""
    status: str = "active"
    owner_id: str = ""
    source_path: str = ""

    @classmethod
    def build(
        cls,
        *,
        document_id: str,
        number: int,
        raw_text: str,
        normalised_text: str,
        **kwargs: Any,
    ) -> DocumentVersion:
        """Create a version whose id is derived from its content.

        Two identical versions get the same id and the ingestion is a no-op; two different texts get
        different ids and both stay addressable. That is the whole of idempotency here.
        """
        raw_digest = _digest(raw_text)
        normalised_digest = _digest(normalised_text)
        version_id = f"{document_id}@v{number}-{normalised_digest[:12]}"
        return cls(
            version_id=version_id,
            document_id=document_id,
            number=number,
            raw_sha256=raw_digest,
            normalised_sha256=normalised_digest,
            **kwargs,
        )


@dataclass(frozen=True)
class ChunkRecord:
    """One citable unit, with everything needed to find it again."""

    chunk_id: str
    document_id: str
    version_id: str
    span: Span
    text: str
    heading_path: tuple[str, ...] = ()

    @property
    def text_sha256(self) -> str:
        return _digest(self.text)

    def locator(self) -> str:
        """A human-readable location: headings, then the character range."""
        heading = " › ".join(self.heading_path) if self.heading_path else "(preamble)"
        return f"{heading} [{self.span.start}:{self.span.end}]"


@dataclass(frozen=True)
class SourceRecord:
    """A registered source, with its licence and the hash of what was fetched."""

    source_id: str
    title: str
    kind: SourceKind
    licence: str
    licence_url: str = ""
    download_url: str = ""
    sha256: str = ""
    bytes_fetched: int = 0
    #: A hash the publisher attested, as opposed to one computed here. The distinction matters:
    #: one proves the file has not changed, the other proves it is the file.
    expected_sha256: str = ""

    @property
    def publisher_attested(self) -> bool:
        return bool(self.expected_sha256)

    def licence_known(self) -> bool:
        return bool(self.licence.strip()) and self.licence.strip().lower() not in {"unknown", "tbd", ""}


@dataclass(frozen=True)
class QuarantineEntry:
    """Something that could not be admitted, and why. Never silently dropped."""

    item: str
    reason: QuarantineReason
    detail: str = ""

    def describe(self) -> str:
        return f"{self.item}: {self.reason.explanation}" + (f" — {self.detail}" if self.detail else "")


@dataclass
class CorpusManifest:
    """The record of what a corpus contains and whether it may be used."""

    corpus_id: str
    customer_scope: str
    jurisdiction: str = "EU"
    version: int = 1
    status: CorpusStatus = CorpusStatus.DRAFT
    sources: dict[str, SourceRecord] = field(default_factory=dict)
    versions: dict[str, DocumentVersion] = field(default_factory=dict)
    chunks: dict[str, ChunkRecord] = field(default_factory=dict)
    quarantine: list[QuarantineEntry] = field(default_factory=list)

    # ---------------------------------------------------------------- admission
    def add_source(self, source: SourceRecord) -> QuarantineEntry | None:
        """Register a source, quarantining it when its licence is unknown."""
        if not source.licence_known():
            entry = QuarantineEntry(
                item=source.source_id,
                reason=QuarantineReason.UNKNOWN_LICENCE,
                detail=f"licence field was {source.licence!r}",
            )
            self.quarantine.append(entry)
            return entry
        self.sources[source.source_id] = source
        return None

    def add_version(self, version: DocumentVersion) -> DocumentVersion:
        """Admit a version. Re-admitting the identical version is a no-op.

        Idempotent by content: the version id is derived from the normalised text, so a rerun of an
        unchanged ingestion produces the same key and does not create a second version.
        """
        existing = self.versions.get(version.version_id)
        if existing is not None:
            return existing
        # A new version of a document must not replace an older one, but it must be able to coexist:
        # a report citing version 1 resolves against version 1 even after version 2 exists.
        self.versions[version.version_id] = version
        return version

    def versions_of(self, document_id: str) -> list[DocumentVersion]:
        return sorted(
            (version for version in self.versions.values() if version.document_id == document_id),
            key=lambda version: version.number,
        )

    def latest_version(self, document_id: str) -> DocumentVersion | None:
        versions = self.versions_of(document_id)
        return versions[-1] if versions else None

    def add_chunk(self, chunk: ChunkRecord) -> ChunkRecord:
        """Admit a chunk. The version it claims must exist and the span must be inside it."""
        if chunk.version_id not in self.versions:
            raise ValueError(
                f"chunk {chunk.chunk_id} cites version {chunk.version_id}, which is not in the manifest"
            )
        if chunk.span.end <= chunk.span.start:
            raise ValueError(f"chunk {chunk.chunk_id} has an empty span")
        self.chunks[chunk.chunk_id] = chunk
        return chunk

    def quarantine_version(self, version_id: str, reason: QuarantineReason, detail: str = "") -> None:
        self.quarantine.append(QuarantineEntry(item=version_id, reason=reason, detail=detail))

    # ---------------------------------------------------------------- readiness
    def validate(self) -> list[str]:
        """Everything that must be true before the corpus may be called READY.

        Returns the problems found. An empty list is the only state that may be promoted: a corpus
        with a quarantined document is not ready, it is nearly ready, and the difference is a
        decision somebody has to record.
        """
        problems: list[str] = []
        if not self.sources:
            problems.append("the corpus has no registered sources")
        if not self.versions:
            problems.append("the corpus has no document versions")
        if self.quarantine:
            problems.append(
                f"{len(self.quarantine)} item(s) are quarantined — resolve or record them before "
                "marking the corpus ready"
            )
        for version in self.versions.values():
            if not version.raw_sha256 or not version.normalised_sha256:
                problems.append(f"{version.version_id} is missing a content hash")
        for chunk in self.chunks.values():
            version = self.versions.get(chunk.version_id)
            if version is None:
                problems.append(f"chunk {chunk.chunk_id} cites a version that is not present")
                continue
            if chunk.document_id != version.document_id:
                problems.append(f"chunk {chunk.chunk_id} belongs to {chunk.document_id}, not {version.document_id}")
        return problems

    def promote(self) -> CorpusStatus:
        """Mark the corpus READY, or refuse and stay DRAFT.

        Refusing rather than warning is the point: a corpus that is 'ready with caveats' is a corpus
        whose caveats nobody reads.
        """
        problems = self.validate()
        if problems:
            self.status = CorpusStatus.DRAFT
            return self.status
        self.status = CorpusStatus.READY
        return self.status

    # ---------------------------------------------------------------- reporting
    def as_dict(self) -> dict[str, Any]:
        return {
            "provenance_version": PROVENANCE_VERSION,
            "corpus_id": self.corpus_id,
            "customer_scope": self.customer_scope,
            "jurisdiction": self.jurisdiction,
            "version": self.version,
            "status": self.status.value,
            "counts": {
                "sources": len(self.sources),
                "documents": len({version.document_id for version in self.versions.values()}),
                "versions": len(self.versions),
                "chunks": len(self.chunks),
                "quarantined": len(self.quarantine),
            },
            "quarantine": [
                {"item": entry.item, "reason": entry.reason.value, "detail": entry.detail}
                for entry in self.quarantine
            ],
        }


#: Characters that are whitespace for the purpose of normalisation but carry meaning in a contract.
#: Collapsing them would move every span after them, so normalisation preserves length where it can.
_WS = re.compile(r"[ \t]+")


def normalise(text: str) -> str:
    """Normalise text without changing its length.

    Tabs and runs of spaces become spaces; nothing is removed and nothing is added. A normalisation
    that shortens the text shifts every offset after the collapse, and a span that points at the
    wrong characters is worse than no span.

    Line endings are the one exception: CRLF becomes LF, which does change length, so the caller is
    expected to normalise line endings **before** recording spans. `prepare` does that.
    """
    return _WS.sub(lambda match: " " * len(match.group(0)), text)


def prepare(text: str) -> str:
    """Line-ending normalisation, applied before any span is recorded."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


# ---------------------------------------------------------------------------------------------
# The acquisition registry
# ---------------------------------------------------------------------------------------------


def load_acquisition(
    registry_path: str | pathlib.Path,
    *,
    report_path: str | pathlib.Path | None = None,
    corpus_id: str = "public-reference",
) -> CorpusManifest:
    """Build a manifest from the acquisition kit's registry and, when present, its download report.

    Two files, two jobs. The registry says what *should* be there and under which licence; the report
    says what actually came back, with the hash the fetch produced. Reading only the registry would
    describe an intention, and reading only the report would lose the licence — the manifest needs
    both, and a source with one and not the other is quarantined rather than half-admitted.

    Nothing here reads the downloaded bytes: provenance is established from the recorded hashes, and
    the bytes are only needed by the parser.
    """
    import json

    registry = json.loads(pathlib.Path(registry_path).read_text(encoding="utf-8"))
    fetched: dict[str, dict] = {}
    if report_path is not None:
        report_file = pathlib.Path(report_path)
        if report_file.is_file():
            report = json.loads(report_file.read_text(encoding="utf-8"))
            fetched = {item["id"]: item for item in report.get("results", [])}

    manifest = CorpusManifest(
        corpus_id=corpus_id,
        customer_scope="public",
        jurisdiction="N/A",
    )

    for entry in registry.get("sources", []):
        source_id = str(entry.get("id", ""))
        record = SourceRecord(
            source_id=source_id,
            title=str(entry.get("title", "")),
            kind=SourceKind.PUBLIC_REFERENCE,
            licence=str(entry.get("license", "") or ""),
            licence_url=str(entry.get("license_url", "") or ""),
            download_url=str(entry.get("download_url", "") or entry.get("source_url", "")),
            expected_sha256=str(entry.get("expected_sha256", "") or ""),
        )
        reported = fetched.get(source_id)
        if reported is not None:
            record = SourceRecord(
                **{
                    **record.__dict__,
                    "sha256": str(reported.get("sha256", "") or ""),
                    "bytes_fetched": int(reported.get("bytes", 0) or 0),
                }
            )
        elif manifest_status(entry) != "DOWNLOADED":
            # Registered but not fetched: recorded, not admitted. A corpus cannot cite a source whose
            # bytes are absent, and pretending otherwise is how a report cites a file nobody has.
            manifest.quarantine_version(
                source_id, QuarantineReason.CHECKSUM_MISMATCH, "registered but not fetched"
            )
            continue
        entry_quarantine = manifest.add_source(record)
        if entry_quarantine is None and reported is None:
            manifest.quarantine_version(
                source_id, QuarantineReason.CHECKSUM_MISMATCH, "no download report for this source"
            )

    return manifest


def manifest_status(entry: dict) -> str:
    """The registry's own status field, defaulting to NOT_DOWNLOADED."""
    return str(entry.get("status", "NOT_DOWNLOADED") or "NOT_DOWNLOADED")
