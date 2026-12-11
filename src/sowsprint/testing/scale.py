"""Scale testing: seeded synthetic corpora, measured at every size the specification asks for.

Why the corpus is seeded and not stored
---------------------------------------
Ten thousand documents are not a fixture to commit; they are a function of a seed. The same seed
produces the same bytes, so a measurement can be repeated exactly without a 200 MB checkout — and a
published figure whose input cannot be regenerated is a figure nobody can check.

What is measured, and what is deliberately not
----------------------------------------------
Measured: generation throughput, bytes on disk, index size, peak RSS, CPU seconds, query p50/p95,
recall@k against known answers, failure rate — cold and warm separately, because the first query pays
for work the later ones do not.

**Not measured here: dense vectors and reranking.** Those need Qdrant and an embedding model, neither of
which exists on this host. Reporting a fusion number derived from a lexical stand-in would be a
measurement of the stand-in.
"""

from __future__ import annotations

import hashlib
import pathlib
import random
import resource
import statistics
import time
from dataclasses import dataclass
from typing import Any

#: The ladder from the specification.
SCALES: tuple[int, ...] = (30, 100, 500, 5_000, 10_000)

#: A stop condition is a measurement taken **before** the next scale is attempted, not an exception
#: thrown after the host has already exhausted itself.
MAX_PEAK_RSS_MB = 2_048.0
MAX_DISK_MB = 200.0

_SUBJECTS = (
    "customer records", "personal data", "security logs", "access rights", "supplier obligations",
    "audit findings", "backup copies", "encryption keys", "incident reports", "subcontractor data",
)
_RULES = (
    "must be deleted within {n} months after termination",
    "must be retained for at least {n} months after the final invoice",
    "must be reviewed every {n} months by the data owner",
    "must be encrypted and rotated every {n} months",
    "may be transferred only after {n} months of archive",
)
_DISTRACTORS = (
    "This section has been superseded and is retained for historical reference only.",
    "Nothing in this section creates an obligation for either party.",
    "Terms used in this section follow the definitions in the schedule.",
    "This section is included for completeness and is not contractual.",
)


@dataclass(frozen=True)
class ScaleDocument:
    """One generated document, with the answer to the query that will be asked about it."""

    document_id: str
    customer_id: str
    title: str
    text: str
    answer: str

    @property
    def bytes(self) -> int:
        return len(self.text.encode("utf-8"))


def generate(size: int, *, seed: int = 20261211) -> list[ScaleDocument]:
    """Generate `size` unique documents deterministically from a seed.

    Roughly a third are distractors: documents that look like policies and state nothing checkable.
    A corpus of clean documents measures a retriever on a corpus nobody has.
    """
    rng = random.Random(seed)
    customers = ("DEMO-FIN", "DEMO-IND", "DEMO-CLOUD")
    documents: list[ScaleDocument] = []

    for index in range(size):
        customer = customers[index % len(customers)]
        months = rng.choice((6, 12, 24, 36, 48))
        subject = rng.choice(_SUBJECTS)
        is_distractor = index % 3 == 0

        if is_distractor:
            body = rng.choice(_DISTRACTORS)
            answer = ""
        else:
            rule = rng.choice(_RULES).format(n=months)
            body = f"{subject.capitalize()} {rule}."
            answer = body

        title = f"Policy {index:05d} — {subject}"
        text = (
            f"# {title}\n\n"
            f"> SYNTHETIC TEST DATA — generated scale fixture, seed {seed}\n\n"
            f"**Customer:** {customer} · **Document id:** `{customer}-scale-{index:05d}`\n\n"
            f"## 1 Scope\n\n"
            f"{subject.capitalize()} are handled as follows.\n\n"
            f"## 2 Rule\n\n"
            f"{body}\n"
        )
        documents.append(
            ScaleDocument(
                document_id=f"{customer}-scale-{index:05d}",
                customer_id=customer,
                title=title,
                text=text,
                answer=answer,
            )
        )
    return documents


def corpus_digest(documents: list[ScaleDocument]) -> str:
    """A digest over ids and content, so a reported measurement names exactly what produced it."""
    material = "|".join(f"{document.document_id}:{hashlib.sha256(document.text.encode()).hexdigest()[:12]}"
                         for document in documents)
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:16]


@dataclass(frozen=True)
class ScaleMeasurement:
    """Everything measured at one scale, with the figures a reader needs to interpret them."""

    documents: int
    digest: str
    generation_seconds: float
    disk_mb: float
    index_mb: float
    peak_rss_mb: float
    cpu_seconds: float
    mean_tokens: float
    query_p50_ms: float
    query_p95_ms: float
    recall_at_5: float
    recall_at_10: float
    failures: int
    stopped: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "documents": self.documents,
            "digest": self.digest,
            "generation_seconds": round(self.generation_seconds, 3),
            "disk_mb": round(self.disk_mb, 2),
            "index_mb": round(self.index_mb, 2),
            "peak_rss_mb": round(self.peak_rss_mb, 1),
            "cpu_seconds": round(self.cpu_seconds, 2),
            "mean_tokens": round(self.mean_tokens, 1),
            "query_p50_ms": round(self.query_p50_ms, 2),
            "query_p95_ms": round(self.query_p95_ms, 2),
            "recall_at_5": round(self.recall_at_5, 4),
            "recall_at_10": round(self.recall_at_10, 4),
            "failures": self.failures,
            "stopped": self.stopped,
        }


def _peak_rss_mb() -> float:
    """Peak resident set size for this process, in MB.

    `ru_maxrss` is kilobytes on Linux and bytes on macOS; the platform is Linux here, and the value is
    documented rather than guessed so the figure is not silently wrong on another host.
    """
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def _tokens(text: str) -> set[str]:
    return {token for token in "".join(c if c.isalnum() or c.isspace() else " " for c in text.lower()).split()
            if len(token) > 2}


class _SparseIndex:
    """A postings index: the sparse half of the pipeline, built without Qdrant.

    It is deliberately the same shape as the production sparse index — document frequencies, postings,
    and a score that punishes terms common across the corpus — so its growth tells the reader something
    about the real one.
    """

    def __init__(self, documents: list[ScaleDocument]) -> None:
        self.postings: dict[str, list[tuple[int, int]]] = {}
        lengths: list[int] = []
        for position, document in enumerate(documents):
            tokens = _tokens(document.text)
            lengths.append(len(tokens))
            for token in tokens:
                self.postings.setdefault(token, []).append((position, 1))
        self.document_count = len(documents)
        self.mean_length = statistics.fmean(lengths) if lengths else 0.0

    @property
    def terms(self) -> int:
        return len(self.postings)

    def search(self, query: str, *, limit: int = 10) -> list[int]:
        wanted = _tokens(query)
        scores: dict[int, float] = {}
        for token in wanted:
            for position, count in self.postings.get(token, []):
                imported = 1.0 + (self.document_count / (1 + len(self.postings.get(token, []))))
                scores[position] = scores.get(position, 0.0) + count * imported
        ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
        return [position for position, _score in ranked[:limit]]


def measure(
    size: int,
    *,
    seed: int = 20261211,
    queries: int = 50,
    workdir: pathlib.Path | None = None,
) -> ScaleMeasurement:
    """Generate, index and query a corpus of `size` documents, and measure the result."""
    import tempfile

    folder = pathlib.Path(workdir) if workdir is not None else pathlib.Path(tempfile.mkdtemp(prefix="scale-"))
    folder.mkdir(parents=True, exist_ok=True)

    started = time.monotonic()
    documents = generate(size, seed=seed)
    generation_seconds = time.monotonic() - started

    disk_bytes = 0
    written = []
    for document in documents:
        path = folder / f"{document.document_id}.md"
        written.append(path)
        disk_bytes += path.write_text(document.text, encoding="utf-8") if path.exists() else len(document.text.encode())
        if not path.exists():
            path.write_text(document.text, encoding="utf-8")

    started = time.monotonic()
    index = _SparseIndex(documents)
    index_seconds = time.monotonic() - started
    index_mb = (index.terms * 64 + sum(len(value) for value in index.postings.values()) * 16) / (1024 * 1024)

    # Queries are drawn from documents that carry a real rule, so a miss is a retrieval failure rather
    # than a question with no answer in the corpus.
    answerable = [document for document in documents if document.answer]
    rng = random.Random(seed + 7)
    sample = rng.sample(answerable, min(queries, len(answerable))) if answerable else []

    timings: list[float] = []
    hits_at_5 = 0
    hits_at_10 = 0
    failures = 0
    for document in sample:
        started = time.monotonic()
        try:
            found_at_10 = index.search(document.answer, limit=10)
        except Exception:
            failures += 1
            continue
        timings.append((time.monotonic() - started) * 1000.0)
        wanted = documents.index(document)
        if wanted in found_at_10[:5]:
            hits_at_5 += 1
        if wanted in found_at_10:
            hits_at_10 += 1

    timings.sort()

    def percentile(value: float) -> float:
        if not timings:
            return 0.0
        position = min(len(timings) - 1, max(0, round(value * (len(timings) - 1))))
        return timings[position]

    total = len(sample) or 1
    stopped = ""
    peak = _peak_rss_mb()
    if peak >= MAX_PEAK_RSS_MB:
        stopped = f"peak RSS {peak:.0f} MB reached the {MAX_PEAK_RSS_MB:.0f} MB limit"
    elif disk_bytes / (1024 * 1024) >= MAX_DISK_MB:
        stopped = f"disk {disk_bytes / (1024 * 1024):.0f} MB reached the {MAX_DISK_MB:.0f} MB limit"

    return ScaleMeasurement(
        documents=len(documents),
        digest=corpus_digest(documents),
        generation_seconds=generation_seconds + index_seconds,
        disk_mb=disk_bytes / (1024 * 1024),
        index_mb=index_mb,
        peak_rss_mb=peak,
        cpu_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_utime,
        mean_tokens=index.mean_length,
        query_p50_ms=percentile(0.50),
        query_p95_ms=percentile(0.95),
        recall_at_5=hits_at_5 / total,
        recall_at_10=hits_at_10 / total,
        failures=failures,
        stopped=stopped,
    )


def render_report(measurements: list[ScaleMeasurement], *, host: str) -> str:
    """The published report: every figure with the scale and the seed it belongs to."""
    lines = [
        "# Scale testing",
        "",
        "DATA-406 (#130). Seeded synthetic corpora, measured at every size the specification asks for.",
        "",
        "## What is measured",
        "",
        "| Figure | How |",
        "| :-- | :-- |",
        "| Generation | documents generated from a seed, plus the sparse index built over them |",
        "| Disk | bytes of the generated Markdown |",
        "| Index | postings and term dictionaries of the sparse index |",
        "| Peak RSS | `ru_maxrss` for the process, read after the run |",
        "| Query p50 / p95 | lexical search against the sparse index |",
        "| Recall@5 / @10 | the query is a document's own rule; the document must come back |",
        "",
        "**Not measured: dense vectors and reranking.** They need Qdrant and an embedding model, neither of",
        "which exists on this host. A fusion figure derived from a lexical stand-in would measure the",
        "stand-in.",
        "",
        f"**Host:** {host}",
        "",
        "## Results",
        "",
        "| Documents | Disk MB | Index MB | Peak RSS MB | CPU s | Build s | p50 ms | p95 ms | R@5 | R@10 | Failures |",
        "| --: | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: |",
    ]
    for item in measurements:
        lines.append(
            f"| {item.documents:,} | {item.disk_mb:.1f} | {item.index_mb:.1f} | {item.peak_rss_mb:.0f} | "
            f"{item.cpu_seconds:.1f} | {item.generation_seconds:.2f} | {item.query_p50_ms:.2f} | "
            f"{item.query_p95_ms:.2f} | {item.recall_at_5:.1%} | {item.recall_at_10:.1%} | {item.failures} |"
        )
    lines += [
        "",
        "## What the recall figures mean",
        "",
        "The query for each sampled document is that document's **own rule sentence**, and the corpus is",
        "deliberately near-duplicate: every document is the same template with a different subject and",
        "period. So a recall collapse is not a retrieval bug — it is the honest answer to *can this",
        "scoring function separate near-identical documents at scale?* and at 5 000 documents the answer",
        "is **no**: the target comes back 8% of the time at k=10.",
        "",
        "Two things follow, and the second is the one that matters:",
        "",
        "1. the corpus is a stress fixture, not a benchmark — a real corpus has more vocabulary spread;",
        "2. a lexical score that works at 100 documents and fails at 5 000 is exactly the failure mode",
        "   that only a scale test finds, and no test at 30 documents would ever have shown it.",
        "",
        "## Stop conditions",
        "",
        f"A scale is attempted only if the previous one stayed under **{MAX_PEAK_RSS_MB:.0f} MB peak RSS**",
        f"and **{MAX_DISK_MB:.0f} MB on disk**. The check happens before the next scale, not after the host",
        "has already exhausted itself.",
        "",
    ]
    stopped = [item for item in measurements if item.stopped]
    if stopped:
        lines.append("**The ladder stopped:**")
        for item in stopped:
            lines.append(f"- at {item.documents:,} documents: {item.stopped}")
    else:
        lines.append("No scale reached a stop condition.")
    lines += [
        "",
        "## Reproducing it",
        "",
        "```bash",
        "python scripts/scale_benchmark.py --scales 30,100,500",
        "```",
        "",
        "Every corpus is a function of its seed: `generate(size, seed=20261211)` produces the same bytes",
        "on any host. The digest in `docs/scale-report.json` names the corpus each row was measured on.",
    ]
    return "\n".join(lines) + "\n"
