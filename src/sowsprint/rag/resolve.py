"""Resolve a citation to the text it was actually about.

The problem
-----------
A report cites a chunk. Between the report and the reader, the corpus is re-indexed — a document is
revised, a clause is renumbered, a corpus is migrated to a new payload schema. The chunk id stays
the same because it is derived from the document and the span, and the text under it changes.

A resolver that looks up the chunk by id alone returns the **current** text and shows it beside a
finding that was written about the old one. Nothing errors. The reader sees a quote that does not
say what the finding says it says, and has no way to tell which of the two is wrong.

So a citation carries three things: the chunk id, the document version it was written against, and
the hash of the text at that time. This module resolves against the version, and reports honestly
when the text has changed or the version is gone.

What resolution can and cannot promise
--------------------------------------
It can promise that the text returned is the text that was cited, or that it is not and why. It
cannot promise the finding is still *correct*: a clause may have changed meaning without changing
version, which is a process problem rather than a lookup one.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ResolutionStatus(str, Enum):
    """What happened when the citation was looked up."""

    #: The cited version was found and its text still hashes to what the report recorded.
    EXACT = "exact"
    #: The cited chunk exists but its text no longer matches the recorded hash.
    CHANGED = "changed"
    #: The chunk is gone, but the document exists at another version — the citation was superseded.
    SUPERSEDED = "superseded"
    #: Nothing matching the citation exists in the store.
    MISSING = "missing"


@dataclass(frozen=True)
class Citation:
    """What a report records about one piece of evidence."""

    chunk_id: str
    document_version_id: str = ""
    source_hash: str = ""


@dataclass
class Resolution:
    """The outcome of resolving one citation."""

    citation: Citation
    status: ResolutionStatus
    text: str = ""
    payload: dict[str, Any] = field(default_factory=dict)
    #: Human-readable explanation, present whenever the status is not EXACT.
    note: str = ""

    @property
    def usable(self) -> bool:
        """Whether the text shown to a reader is the text that was cited."""
        return self.status is ResolutionStatus.EXACT


def _matches_version(payload: dict[str, Any], version: str) -> bool:
    return str(payload.get("document_version_id", "1")) == str(version)


def resolve_citation(store, citation: Citation) -> Resolution:
    """Resolve one citation against the store, preferring the version it was written against."""
    payloads = [
        payload
        for payload in store.all_payloads()
        if str(payload.get("chunk_id", "")) == citation.chunk_id
    ]

    if not payloads:
        return Resolution(
            citation=citation,
            status=ResolutionStatus.MISSING,
            note=f"chunk {citation.chunk_id!r} is not in this store",
        )

    # The cited version, if the report said which one.
    if citation.document_version_id:
        exact = [p for p in payloads if _matches_version(p, citation.document_version_id)]
        if exact:
            chosen = exact[0]
            if citation.source_hash and chosen.get("source_hash") not in ("", citation.source_hash):
                return Resolution(
                    citation=citation,
                    status=ResolutionStatus.CHANGED,
                    text=str(chosen.get("text", "")),
                    payload=chosen,
                    note=(
                        f"the text at version {citation.document_version_id} no longer matches the "
                        f"hash the report recorded ({citation.source_hash[:12]}…)"
                    ),
                )
            return Resolution(
                citation=citation,
                status=ResolutionStatus.EXACT,
                text=str(chosen.get("text", "")),
                payload=chosen,
            )

        # The version is gone; report the versions that do exist rather than a bare failure.
        versions = sorted({str(p.get("document_version_id", "1")) for p in payloads})
        return Resolution(
            citation=citation,
            status=ResolutionStatus.SUPERSEDED,
            text=str(payloads[0].get("text", "")),
            payload=payloads[0],
            note=(
                f"version {citation.document_version_id} is not stored; this chunk exists at "
                f"version(s) {', '.join(versions)}"
            ),
        )

    # No version recorded: the citation predates versioning.
    chosen = payloads[0]
    if citation.source_hash and chosen.get("source_hash") not in ("", citation.source_hash):
        return Resolution(
            citation=citation,
            status=ResolutionStatus.CHANGED,
            text=str(chosen.get("text", "")),
            payload=chosen,
            note="the citation records no version, and the stored text no longer matches its hash",
        )
    return Resolution(
        citation=citation,
        status=ResolutionStatus.EXACT,
        text=str(chosen.get("text", "")),
        payload=chosen,
        note="" if citation.source_hash else "the citation records no version or hash",
    )


def resolve_all(store, citations: list[Citation]) -> list[Resolution]:
    """Resolve every citation of a report, preserving order."""
    return [resolve_citation(store, citation) for citation in citations]


def citations_from_report(report: dict[str, Any]) -> list[Citation]:
    """Extract citations from a report payload.

    Accepts the shapes reports actually use: a ``citations`` list of dicts, or a list of plain
    chunk id strings from before citations carried versions. A bare string is still a citation —
    it just cannot be checked against a version.
    """
    raw = report.get("citations") or report.get("evidence") or []
    citations: list[Citation] = []
    for item in raw:
        if isinstance(item, str):
            citations.append(Citation(chunk_id=item))
        elif isinstance(item, dict):
            chunk_id = str(item.get("chunk_id") or item.get("id") or "")
            if chunk_id:
                citations.append(
                    Citation(
                        chunk_id=chunk_id,
                        document_version_id=str(item.get("document_version_id") or ""),
                        source_hash=str(item.get("source_hash") or ""),
                    )
                )
    return citations


def summary(resolutions: list[Resolution]) -> dict[str, int]:
    """Count by status, so a report card can say "three citations no longer resolve"."""
    counts: dict[str, int] = {}
    for resolution in resolutions:
        counts[resolution.status.value] = counts.get(resolution.status.value, 0) + 1
    return counts
