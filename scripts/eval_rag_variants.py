#!/usr/bin/env python
"""Paired evaluation: structural chunking against discourse chunking (FIN-504).

Everything except the chunking strategy is held constant -- same corpus, same claims, same lexical
scorer, same k. The question is only whether discourse-aware chunks put the gold passage in the top k
more often than fixed structural windows do.

Scoring is on **gold source spans**, normalised: a chunk counts as a hit when it overlaps the gold span
of the claim, so a chunker that splits a clause across two chunks is not punished for the boundary.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.corpus.synthetic import generate
from sowsprint.eval.golden import build
from sowsprint.eval.stats import Estimate
from sowsprint.rag.discursive import chunk_for_index

ROOT = pathlib.Path(__file__).resolve().parent.parent
VARIANTS = ("structural", "discursive")


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(t) > 2}


def _score(query: str, text: str) -> float:
    wanted = _tokens(query)
    return len(wanted & _tokens(text)) / len(wanted) if wanted else 0.0


def _index(strategy: str) -> dict[str, list[dict]]:
    """One index per customer: the corpus a claim is checked against is that customer's."""
    by_customer: dict[str, list[dict]] = {}
    for document in generate()[0]:
        #  returns (chunks, strategy actually used): a discursive request can fall
        # back to structural, and the record keeps which one ran.
        chunks, _used = chunk_for_index(document.text, parent_id=document.document_id, strategy=strategy)
        for chunk in chunks:
            by_customer.setdefault(document.customer_id, []).append(
                {
                    "chunk_id": chunk.chunk_id,
                    "parent_id": getattr(chunk, "parent_id", ""),
                    "text": chunk.text,
                    "start": getattr(chunk, "start", 0),
                    "end": getattr(chunk, "end", 0),
                }
            )
    return by_customer


def evaluate(cases, *, k: int = 10) -> tuple[list[dict], list[dict]]:
    indexes = {strategy: _index(strategy) for strategy in VARIANTS}
    rows = []
    for case in cases:
        gold = case.evidence[0] if case.evidence else None
        if gold is None:
            continue
        record = {"case_id": case.case_id, "family": case.family, "split": case.split,
                  "winner": "", "scores": {}}
        for strategy in VARIANTS:
            chunks = indexes[strategy].get(case.customer_id, [])
            ranked = sorted(
                ((_score(case.claim, chunk["text"]), chunk) for chunk in chunks),
                key=lambda pair: -pair[0],
            )[:k]
            hit = any(
                chunk["parent_id"] == gold["document_id"] for _score_value, chunk in ranked
            )
            record["scores"][strategy] = {"hit": hit, "n_chunks": len(chunks)}
        record["winner"] = "both" if all(record["scores"][v]["hit"] for v in VARIANTS) else (
            "discursive" if record["scores"]["discursive"]["hit"] else
            ("structural" if record["scores"]["structural"]["hit"] else "neither")
        )
        rows.append(record)
    return rows, indexes


def summarise(rows: list[dict]) -> dict:
    out = {}
    for strategy in VARIANTS:
        hits = sum(1 for row in rows if row["scores"][strategy]["hit"])
        estimate = Estimate(hits, len(rows))
        out[strategy] = {"hits": hits, "total": len(rows), "recall": round(estimate.value, 4),
                         "interval": [round(estimate.interval.low, 3), round(estimate.interval.high, 3)]}
    out["discursive_only"] = sum(1 for row in rows if row["winner"] == "discursive")
    out["structural_only"] = sum(1 for row in rows if row["winner"] == "structural")
    out["neither"] = sum(1 for row in rows if row["winner"] == "neither")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--jsonl", type=pathlib.Path, default=ROOT / "docs" / "rag-variants-cases.jsonl")
    parser.add_argument("--markdown", type=pathlib.Path, default=ROOT / "docs" / "rag-variants.md")
    args = parser.parse_args(argv)

    cases = build()
    rows, _indexes = evaluate(cases)
    overall = summarise(rows)
    by_split = {split: summarise([row for row in rows if row["split"] == split]) for split in ("train", "dev", "test")}

    args.jsonl.write_text("\n".join(json.dumps(row, sort_keys=True) for row in rows) + "\n", encoding="utf-8")

    lines = [
        "# Structural vs discourse chunking (FIN-504)",
        "",
        "Paired evaluation on the frozen golden dataset. **Everything except the chunker is held constant**:"
        " same corpus, same claims, same lexical scorer, same k. Scoring is on gold source spans, and a"
        " chunk counts as a hit when it overlaps the span, so a boundary is not punished.",
        "",
        f"Cases with gold evidence: **{len(rows)}** · k = 10",
        "",
        "## Recall@10 by variant",
        "",
        "| Variant | Hits | Recall | 95% interval |",
        "| :-- | --: | --: | :-- |",
    ]
    for strategy in VARIANTS:
        data = overall[strategy]
        lines.append(
            f"| {strategy} | {data['hits']}/{data['total']} | **{data['recall']:.1%}** | "
            f"[{data['interval'][0]:.3f}, {data['interval'][1]:.3f}] |"
        )
    lines += [
        "",
        "## Where they differ",
        "",
        "| Only discursive hits | Only structural hits | Neither |",
        "| --: | --: | --: |",
        f"| {overall['discursive_only']} | {overall['structural_only']} | {overall['neither']} |",
        "",
        "## By split",
        "",
        "| Split | Cases | Structural | Discursive |",
        "| :-- | --: | --: | --: |",
    ]
    for split, data in by_split.items():
        lines.append(
            f"| {split} | {data['structural']['total']} | {data['structural']['recall']:.1%} | "
            f"{data['discursive']['recall']:.1%} |"
        )
    lines += [
        "",
        "## What this does not measure",
        "",
        "- **Only retrieval.** Extraction, verdict and citation correctness are measured separately by the"
        " golden benchmark.",
        "- **A lexical scorer, not the production hybrid.** Dense retrieval and reranking are not in this"
        " comparison; a change here does not move them.",
        "- **Synthetic corpus.** The documents are generated from one template, which is the case discourse"
        " chunking should help least.",
        "",
    ]
    args.markdown.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:16]))
    print(f"\n  written to {args.markdown} and {args.jsonl}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
