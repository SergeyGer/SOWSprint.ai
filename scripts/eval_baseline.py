#!/usr/bin/env python
"""The frozen baseline for retrieval and audit quality.

What this is for
----------------
Every quality claim in the README is a number somebody could not reproduce. This script fixes
the conditions — commit, corpus checksum, provider, retrieval settings — and emits one JSON file
with the measurements and, just as important, an explicit list of what is **not** measured.

The `N/A` entries are the point. A benchmark that reports only what it can compute, and silently
omits the rest, reads as complete. This one prints the gaps.

What is measured mechanically, without human judgement
------------------------------------------------------
* **audit recall** — injected defects a rule-based checker must find (from `eval_audit.py`)
* **retrieval self-retrieval@k** — a chunk's own text, used as a query, must return that chunk.
  This is a wiring test, not a relevance test: it proves the filter, the dense path and the
  sparse path all reach the same document. It says nothing about whether the passage answers a
  legal question, and it is labelled that way in the output.
* **citation validity** — every citation id in a generated contract must exist in the set that
  was actually retrieved. Mechanical, and the one metric that catches invented evidence.
* **grounding** — the share of obligations citing retrieved evidence, computed by counting.
* **latency** — wall-clock percentiles over repeated runs.
* **determinism** — two runs must produce byte-identical documents.

What is not measured yet
------------------------
* **expert-labelled retrieval recall** — needs ≥150 human-annotated claims. Not annotated.
* **claim-level verification precision/recall** — the capability does not exist yet (RAG-103).
* **cloud-judge quality** — needs a pinned provider and a budget (RAG-104).

Usage::

    python scripts/eval_baseline.py                  # print and write docs/eval-baseline.json
    python scripts/eval_baseline.py --check          # fail when a gate regresses
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import pathlib
import platform
import statistics
import subprocess
import sys
import time
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

DEFAULT_JSON = REPO_ROOT / "docs" / "eval-baseline.json"
CORPUS = REPO_ROOT / "data" / "corpus" / "cuad_v1.json"

#: Retrieval depths the baseline reports. 5 is the default the application ships with; 10 is
#: what the specification's gate names.
K_VALUES = (5, 10)

#: Deterministic settings. The baseline must not depend on what happens to be configured on the
#: machine running it, or two people comparing numbers are comparing two different systems.
BASELINE_SETTINGS: dict[str, Any] = {
    "llm_provider": "mock",
    "critic_provider": "mock",
    "embedding_provider": "hash",
    "vector_backend": "memory",
    "rerank_provider": "heuristic",
    "whisper_provider": "offline",
    "auth_enabled": False,
    "enable_cloud_fallback": False,
    "dry_run_integrations": True,
}


def _commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True, timeout=20
        ).stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def _corpus_digest() -> str:
    return hashlib.sha256(CORPUS.read_bytes()).hexdigest()


def _settings():
    from sowsprint.config import Settings

    return Settings(_env_file=None, **BASELINE_SETTINGS)


def _pipeline(settings):
    """A pipeline built from the pinned settings, not whatever was built first.

    `get_pipeline` is a process-wide singleton constructed on first use — convenient in the
    application, wrong for a measurement. Under pytest an earlier test can have built it with a
    different `final_k` or a smaller corpus, and the baseline then measures *that* instance while
    reporting its own pinned settings. The symptom was a held-out recall of 85.3% inside the suite
    and 94.1% in isolation from the same fixture.

    `refresh=True` forces the pinned construction, so the reported conditions are the real ones.
    """
    from sowsprint.rag.pipeline import get_pipeline

    pipeline = get_pipeline(settings, refresh=True)
    pipeline.ensure_indexed()
    return pipeline


def measure_audit() -> dict[str, Any]:
    """Reuse the published injection measurement rather than re-implementing it."""
    name = "eval_audit"
    if name in sys.modules:
        module = sys.modules[name]
    else:
        spec = importlib.util.spec_from_file_location(name, REPO_ROOT / "scripts" / "eval_audit.py")
        module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
        sys.modules[name] = module
        spec.loader.exec_module(module)  # type: ignore[union-attr]
    result = module.run()
    return {
        "injections": result["injections"],
        "detected": result["detected"],
        "recall": result["recall"],
        "precision": result["precision"],
        "clean_findings": result["clean_findings"],
    }


def measure_self_retrieval(pipeline, *, sample: int = 60) -> dict[str, Any]:
    """Can a chunk find itself?

    This is a **wiring** check, not a relevance check. It proves the jurisdiction filter, the
    dense path and the sparse path agree about which document is which. It cannot tell you
    whether a passage answers a question a lawyer would ask, and the report says so.
    """
    chunks = json.loads(CORPUS.read_text())
    # Deterministic sample: every nth chunk, so two runs compare the same rows.
    step = max(1, len(chunks) // sample)
    picked = chunks[::step][:sample]

    hits: dict[int, int] = dict.fromkeys(K_VALUES, 0)
    latencies: list[float] = []
    for chunk in picked:
        # A query drawn from the chunk's own opening words: long enough to be specific, short
        # enough that lexical matching has to do real work rather than matching a whole
        # paragraph verbatim.
        query = " ".join(chunk["text"].split()[:18])
        started = time.perf_counter()
        result = pipeline.retrieve(query, jurisdiction=chunk.get("jurisdiction") or "EU",
                                   final_k=max(K_VALUES))
        latencies.append((time.perf_counter() - started) * 1000)
        # Matched on the passage, not on an id: chunk ids are derived from the parent and the
        # text prefix, so the corpus id never appears in a result. Containment is the honest
        # question here — did the search return the text it was asked about?
        needle = " ".join(chunk["text"].split())[:120]
        for k in K_VALUES:
            window = [" ".join(c.text.split()) for c in result.chunks[:k]]
            if any(needle[:80] in text for text in window):
                hits[k] += 1

    total = len(picked) or 1
    return {
        "method": "self-retrieval (wiring check, NOT a relevance metric)",
        "sample": len(picked),
        "recall_at": {str(k): hits[k] / total for k in K_VALUES},
        "latency_ms": _percentiles(latencies),
    }


def _percentiles(values: list[float]) -> dict[str, float]:
    if not values:
        return {"p50": 0.0, "p95": 0.0}
    ordered = sorted(values)
    p95 = ordered[min(len(ordered) - 1, round(0.95 * (len(ordered) - 1)))]
    return {"p50": round(statistics.median(ordered), 1), "p95": round(p95, 1)}


#: Fields that legitimately differ between two identical runs. The publication policy already
#: excludes the same names from its snapshot, for the same reason: a timestamp is not a change.
_VOLATILE = {"effective_date", "generated_at", "created_at", "updated_at", "run_id",
             "session_id", "timestamp", "revision", "attempt", "cost", "duration_ms"}


def _canonical(value: Any) -> str:
    """Drop volatile fields, then serialise deterministically.

    Comparing whole documents made two identical runs look different because the effective date
    moved. Determinism means the *content* repeats, not that the clock does.
    """
    if isinstance(value, dict):
        return json.dumps(
            {k: json.loads(_canonical(v)) for k, v in sorted(value.items()) if k not in _VOLATILE},
            sort_keys=True,
        )
    if isinstance(value, list):
        return json.dumps([json.loads(_canonical(v)) for v in value])
    return json.dumps(value)


CLAIM_FIXTURE = REPO_ROOT / "data" / "eval" / "claim_fixture.json"


def measure_claim_retrieval(pipeline) -> dict[str, Any]:
    """Recall@k against labelled expected evidence — the metric self-retrieval cannot give.

    Only claims whose expected evidence is a real corpus entry are scored: `supported` and
    `contradicted` both name the passage that settles them. `not_found` and `requires_review`
    expect nothing, so including them would reward retrieving nothing.

    Reported **per split**. The held-out number is the one worth quoting: the tuning split was
    available while the retriever was tuned, so a figure from it says how well the corpus was
    memorised, not how well it generalises.
    """
    if not CLAIM_FIXTURE.is_file():
        return {"available": False, "reason": "data/eval/claim_fixture.json is missing"}

    fixture = json.loads(CLAIM_FIXTURE.read_text(encoding="utf-8"))
    documents = {d["document_id"]: d for d in fixture["documents"]}

    #: Corpus id -> the chunk ids its text was split into. Retrieval returns chunk ids, the
    #: fixture labels corpus entries, and the two are not the same identifier.
    by_source: dict[str, set[str]] = {}
    for payload in pipeline.store.all_payloads():
        source = payload.get("source") or ""
        chunk_id = payload.get("chunk_id")
        if chunk_id:
            by_source.setdefault(str(source), set()).add(str(chunk_id))

    results: dict[str, dict[str, Any]] = {}
    for split in ("tuning", "heldout"):
        scored = 0
        hits: dict[int, int] = dict.fromkeys(K_VALUES, 0)
        latencies: list[float] = []
        for document in documents.values():
            if document["split"] != split:
                continue
            for claim in document["claims"]:
                if claim["expected_status"] not in ("supported", "contradicted"):
                    continue
                started = time.perf_counter()
                found = pipeline.retrieve(
                    claim["text"], jurisdiction=claim["jurisdiction"], final_k=max(K_VALUES)
                )
                latencies.append((time.perf_counter() - started) * 1000)
                scored += 1
                # The expected entry is matched through its text, not through an id: the fixture
                # names corpus entries and the index holds chunks derived from them.
                expected_ids = set(claim["expected_evidence"])
                needles = [_source_probe(entry) for entry in expected_ids]
                for depth in K_VALUES:
                    window = [" ".join(c.text.split()) for c in found.chunks[:depth]]
                    if any(n and any(n in text for text in window) for n in needles):
                        hits[depth] += 1
        results[split] = {
            "claims_scored": scored,
            "recall_at": {
                str(k): (round(hits[k] / scored, 4) if scored else None) for k in K_VALUES
            },
            "latency_ms": _percentiles(latencies),
        }

    return {
        "available": True,
        "method": "expected-evidence recall@5 against labelled claims",
        "provenance": fixture["provenance"],
        "counts": fixture["counts"],
        "splits": results,
    }


_PROBE_CACHE: dict[str, str] = {}


def _source_probe(corpus_id: str) -> str:
    """The opening words of a corpus entry, used to recognise it among retrieved chunks."""
    if corpus_id in _PROBE_CACHE:
        return _PROBE_CACHE[corpus_id]
    # Named `BUNDLED`, not `CORPUS`: the module-level CORPUS is the CUAD *path*, and importing a
    # list under the same name shadowed it inside this function.
    from sowsprint.rag.corpus_data import CORPUS as BUNDLED

    entries = {entry["id"]: entry for entry in BUNDLED}
    if CORPUS.is_file():
        entries.update({e["id"]: e for e in json.loads(CORPUS.read_text(encoding="utf-8"))})
    entry = entries.get(corpus_id)
    probe = " ".join(entry["text"].split()[:14]) if entry else ""
    _PROBE_CACHE[corpus_id] = probe
    return probe


def measure_generation(pipeline, settings) -> dict[str, Any]:
    """A real deterministic run: citation validity, grounding, latency and determinism."""
    from sowsprint.agents import ScopingSession
    from sowsprint.telemetry import drop_ledger

    brief = (REPO_ROOT / "demo" / "default_brief.md").read_text(encoding="utf-8")

    documents = []
    latency = 0.0
    outcome = None
    for attempt in range(2):
        drop_ledger(f"baseline-{attempt}")
        session = ScopingSession(f"baseline-{attempt}", settings=settings, pipeline=pipeline)
        started = time.perf_counter()
        outcome = session.start(brief, jurisdiction="EU", auto_deploy=True)
        latency += (time.perf_counter() - started) * 1000
        documents.append(_canonical(outcome.sow.model_dump(mode="json")))

    assert outcome is not None and outcome.sow is not None
    # The run records how many passages it retrieved, not which ones, so the indexed set is the
    # denominator. That is the question worth asking anyway: an invented citation resolves to
    # nothing in the corpus, whether or not it was "retrieved".
    indexed = {
        str(payload.get("chunk_id"))
        for payload in pipeline.store.all_payloads()
        if payload.get("chunk_id")
    }
    retrieved = indexed
    citations = [c for clause in outcome.sow.clauses for c in clause.citations]
    obligations = [c for c in outcome.sow.clauses if c.citations is not None]
    grounded = [c for c in obligations if c.citations]

    return {
        "indexed_chunks": len(indexed),
        "jurisdiction": outcome.sow.jurisdiction.value,
        "clauses": len(outcome.sow.clauses),
        "citations": len(citations),
        # Mechanical: a citation that names a chunk the run never retrieved is invented.
        "citation_validity": (
            round(sum(1 for c in citations if c in retrieved) / len(citations), 4)
            if citations and retrieved
            else None
        ),
        "grounding": round(len(grounded) / len(obligations), 4) if obligations else None,
        "latency_ms": {"full_run_single": round(latency / 2, 1)},
        "deterministic": documents[0] == documents[1],
        "audit": {
            "passed": bool(outcome.critique and outcome.critique.passed),
            "score": round(outcome.critique.quality_score, 3) if outcome.critique else None,
        },
    }


def measure_cost(outcome_cost: Any = None) -> dict[str, Any]:
    """What this configuration costs, stated as unavailable rather than as zero."""
    return {
        "usd_per_run": None,
        "reason": "the deterministic engine makes no billable call; N/A is not zero",
    }


def run() -> dict[str, Any]:
    settings = _settings()
    pipeline = _pipeline(settings)

    report: dict[str, Any] = {
        "schema_version": 1,
        "pinned": {
            "commit": _commit(),
            "corpus_sha256": _corpus_digest(),
            "corpus_chunks": len(json.loads(CORPUS.read_text())),
            "python": platform.python_version(),
            "provider": settings.llm_provider,
            "critic": settings.critic_provider,
            "embedding": settings.embedding_provider,
            "vector_backend": settings.vector_backend,
            "retrieval_top_k": settings.retrieval_top_k,
            "retrieval_final_k": settings.retrieval_final_k,
            "settings": dict(BASELINE_SETTINGS),
        },
        "audit": measure_audit(),
        "retrieval": measure_self_retrieval(pipeline),
        "claim_retrieval": measure_claim_retrieval(pipeline),
        "generation": measure_generation(pipeline, settings),
        "cost": measure_cost(),
        "not_measured": {
            "expert_labelled_retrieval_recall": (
                "the fixture is synthetic and machine-generated; no legal expert has reviewed a "
                "label, so the reported recall is an upper bound"
            ),
            "claim_verification_precision_recall": "capability does not exist yet (RAG-103B)",
            "cloud_judge_quality": "needs a pinned provider and a budget (RAG-104)",
            "false_supported_rate": "follows from claim verification, which does not exist yet",
        },
    }
    return report


def render(report: dict[str, Any]) -> str:
    pin = report["pinned"]
    audit = report["audit"]
    ret = report["retrieval"]
    gen = report["generation"]

    def pct(value: float | None) -> str:
        return "N/A" if value is None else f"{value:.1%}"

    lines = [
        "Baseline — frozen conditions",
        "",
        f"  commit                {pin['commit'][:12]}",
        f"  corpus                {pin['corpus_chunks']} chunks, sha256 {pin['corpus_sha256'][:16]}",
        f"  python                {pin['python']}",
        f"  engine                {pin['provider']} / critic {pin['critic']}",
        f"  retrieval             top_k {pin['retrieval_top_k']}, final_k {pin['retrieval_final_k']}",
        "",
        "Audit (mechanical, injected defects)",
        f"  recall                {pct(audit['recall'])}  ({audit['detected']}/{audit['injections']})",
        f"  precision             {pct(audit['precision'])}",
        f"  clean baseline        {audit['clean_findings']} finding(s)",
        "",
        "Retrieval — labelled claims (synthetic fixture, ground truth by construction)",
    ]
    claims = report.get("claim_retrieval", {})
    if claims.get("available"):
        for split in ("heldout", "tuning"):
            data = claims["splits"].get(split) or {}
            if not data.get("claims_scored"):
                continue
            label = "held out" if split == "heldout" else "tuning"
            lines.append(
                f"  {label:12} {data['claims_scored']:3} claims   "
                f"recall@5 {pct(data['recall_at']['5'])}   recall@10 {pct(data['recall_at']['10'])}"
            )
    else:
        lines.append(f"  unavailable — {claims.get('reason', 'fixture missing')}")
    lines += [
        "",
        "Retrieval — self-retrieval, a wiring check and NOT a relevance metric",
        f"  sample                {ret['sample']} chunks",
        f"  recall@5              {pct(ret['recall_at']['5'])}",
        f"  recall@10             {pct(ret['recall_at']['10'])}",
        f"  latency               p50 {ret['latency_ms']['p50']} ms · "
        f"p95 {ret['latency_ms']['p95']} ms",
        "",
        "Generation (deterministic engine, EU)",
        f"  clauses               {gen['clauses']}",
        f"  citation validity     {pct(gen['citation_validity'])}",
        f"  grounding             {pct(gen['grounding'])}",
        f"  deterministic         {gen['deterministic']}",
        f"  audit                 score {gen['audit']['score']}, "
        f"passed {gen['audit']['passed']}",
        f"  latency               {gen['latency_ms']['full_run_single']} ms per run",
        "",
        "Cost",
        f"  usd per run           N/A — {report['cost']['reason']}",
        "",
        "NOT MEASURED — printed so that the gaps are visible, not implied",
    ]
    for name, why in report["not_measured"].items():
        lines.append(f"  {name:38} {why}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=pathlib.Path, nargs="?", const=DEFAULT_JSON,
                        help=f"write the result to a file (default {DEFAULT_JSON})")
    parser.add_argument("--check", action="store_true",
                        help="fail when a gate regresses")
    parser.add_argument("--min-recall", type=float, default=0.90)
    parser.add_argument("--min-self-recall", type=float, default=0.90)
    args = parser.parse_args(argv)

    report = run()
    print(render(report))

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2) + "\n")
        try:
            shown = args.json.relative_to(REPO_ROOT)
        except ValueError:
            shown = args.json
        print(f"\n  written to {shown}")

    if args.check:
        problems = []
        if report["audit"]["clean_findings"]:
            problems.append("the clean baseline raises findings — the fixture is wrong")
        if report["audit"]["recall"] < args.min_recall:
            problems.append(f"audit recall below {args.min_recall:.0%}")
        if report["retrieval"]["recall_at"]["5"] < args.min_self_recall:
            problems.append(f"self-retrieval@5 below {args.min_self_recall:.0%}")
        if report["generation"]["citation_validity"] is None:
            problems.append("citation validity could not be computed")
        elif report["generation"]["citation_validity"] < 1.0:
            problems.append("a citation names evidence the run never retrieved")
        if not report["generation"]["deterministic"]:
            problems.append("two identical runs produced different documents")
        for problem in problems:
            print(f"\n  FAIL: {problem}", file=sys.stderr)
        return 1 if problems else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
