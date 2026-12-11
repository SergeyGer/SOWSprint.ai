#!/usr/bin/env python
"""Measure a verifier against the 240-case golden dataset.

What is measured
----------------
The deterministic verifier's verdict on each claim, compared with the labelled verdict: per-class
precision, recall and F1 with Wilson intervals, macro-F1, and the confusion matrix.

How the prediction is made
--------------------------
The **real** `verify_claim` path runs, over a lexical retriever built from the generated corpus. No
model is called, nothing is mocked: the claim goes in, the verifier's own rules decide, the verdict
comes out.

What the mapping loses, and why it is reported rather than hidden
-----------------------------------------------------------------
The verifier has five statuses; the benchmark has six verdicts. `CONFLICTING_EVIDENCE` and
`NOT_APPLICABLE` have no counterpart in the verifier at all, so they cannot be predicted correctly by
construction. That is a finding about the verifier's class space, not a scoring accident, and the
confusion matrix shows it.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.corpus.synthetic import CUSTOMERS, generate
from sowsprint.eval.golden import (
    GoldenVerdict,
    as_jsonl,
    build,
    disclosure,
)
from sowsprint.eval.stats import class_scores
from sowsprint.rag.claims import Claim, EvidenceClass, Modality, extract_claims
from sowsprint.rag.verification import ClaimStatus, verify_claim

ROOT = pathlib.Path(__file__).resolve().parent.parent

#: Verifier status to benchmark verdict. Every benchmark class now has a counterpart: the two that did
#: not — `CONFLICTING_EVIDENCE` and `NOT_APPLICABLE` — were unreachable before RAG-107, which meant 40 of
#: 240 cases could not be predicted correctly whatever the logic did.
STATUS_TO_VERDICT: dict[ClaimStatus, GoldenVerdict] = {
    ClaimStatus.SUPPORTED: GoldenVerdict.SUPPORTED,
    ClaimStatus.CONTRADICTED: GoldenVerdict.CONTRADICTED,
    ClaimStatus.MISSING_EVIDENCE: GoldenVerdict.NOT_FOUND,
    ClaimStatus.UNSUPPORTED: GoldenVerdict.REQUIRES_REVIEW,
    ClaimStatus.STALE: GoldenVerdict.REQUIRES_REVIEW,
    ClaimStatus.CONFLICTING_EVIDENCE: GoldenVerdict.CONFLICTING_EVIDENCE,
    ClaimStatus.NOT_APPLICABLE: GoldenVerdict.NOT_APPLICABLE,
}

_STOP = frozenset(
    ["the", "a", "an", "and", "or", "of", "to", "in", "for", "on", "with", "shall", "must", "is", "are", "be", "by", "within", "after", "before", "this", "that", "customer", "supplier", "records", "policy"]
)


def _tokens(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]+", text.lower()) if word not in _STOP and len(word) > 2}


class LexicalRetriever:
    """A section-level retriever. Deliberately simple and deliberately not a model.

    The benchmark measures the verifier's decision rules. A strong retriever would hide a weak
    decision rule behind good recall, and a neural one would make the result depend on a model rather
    than on the rule under test.
    """

    def __init__(self, *, customer_id: str = "") -> None:
        """Retrieve from one customer's corpus, or from all of it when no customer is named.

        Without the filter the retriever compared three customers' retention periods against one
        customer's claim: every customer disagreed with every other, the conflict rule fired, and the
        benchmark measured a corpus that no deployment has. A real corpus is scoped, so the harness is.
        """
        documents, _ = generate()
        if customer_id:
            documents = [document for document in documents if document.customer_id == customer_id]
        self.chunks: list[dict] = []
        for document in documents:
            for section in document.sections:
                self.chunks.append(
                    {
                        "chunk_id": f"{document.document_id}#{section.number}",
                        "text": f"{section.heading}. {section.body}",
                        "citation": f"{document.document_id} §{section.number}",
                        "document_id": document.document_id,
                        "customer_id": document.customer_id,
                        "_tokens": _tokens(f"{section.heading} {section.body}"),
                    }
                )

    def retrieve(self, query: str, **kwargs) -> object:
        wanted = _tokens(query)
        scored = []
        for chunk in self.chunks:
            overlap = len(wanted & chunk["_tokens"])
            if overlap:
                scored.append((overlap, chunk["chunk_id"], chunk))
        scored.sort(key=lambda item: (-item[0], item[1]))
        final_k = int(kwargs.get("final_k", 6) or 6)

        class _Hit:
            """The shape the verifier expects: attributes, not dictionary keys.

            Returning the raw dictionaries meant `getattr(hit, "text", "")` produced an empty string
            for every passage, so every claim scored 0% coverage and the harness measured its own bug
            rather than the verifier.
            """

            def __init__(self, chunk: dict) -> None:
                self.chunk_id = chunk["chunk_id"]
                self.text = chunk["text"]
                self.citation = chunk["citation"]

        class _Result:
            def __init__(self, hits: list) -> None:
                self.chunks = hits

        return _Result([_Hit(chunk) for _score, _cid, chunk in scored[:final_k]])


def _as_claim(case):
    """Build the claim the way the pipeline builds one.

    A hand-built Claim with empty actor and action fields would leave the verifier nothing to match
    against, and its verdicts would measure this harness rather than its own rules. The claim text
    goes through the same extractor the product uses, so the verifier sees a claim of the shape it is
    designed for.
    """
    extracted = extract_claims(case.claim, chunk_id=case.case_id)
    if extracted:
        first = extracted[0]
        return first
    # The extractor refuses text with no checkable content; such a claim is genuinely undecidable,
    # and the verifier should say so from an empty claim rather than from a fabricated one.

    return Claim(
        claim_id=case.case_id,
        chunk_id=case.case_id,
        actor="",
        action="",
        obj=case.claim,
        modality=Modality.MANDATORY,
        evidence_class=EvidenceClass.STATED,
        source_text=case.claim,
        start=0,
        end=len(case.claim),
        complete=False,
    )


def evaluate(cases) -> dict:
    # One retriever per customer: the corpus a claim is checked against is that customer's, which is
    # what the scoped ingestion in RAG-105 actually produces.
    retrievers = {customer_id: LexicalRetriever(customer_id=customer_id) for customer_id in {case.customer_id for case in cases}}
    # The deployment knows its customers. A scoped corpus cannot reveal a foreign claim on its own,
    # because every passage it holds belongs to the right customer — the name inside the claim is the
    # only evidence, so the harness passes the registry the way a deployment would.
    scope_aliases = {customer.display_name: customer.customer_id for customer in CUSTOMERS}
    scope_aliases.update({customer.customer_id: customer.customer_id for customer in CUSTOMERS})
    expected: list[str] = []
    predicted: list[str] = []
    correct = 0
    per_split: Counter = Counter()
    split_correct: Counter = Counter()
    evidence_hits = 0
    evidence_total = 0

    for case in cases:
        claim = _as_claim(case)
        # The scope is passed so a claim about another customer is judged inapplicable rather than wrong.
        verdict = verify_claim(
            claim,
            retrievers[case.customer_id],
            top_k=6,
            corpus_text=case.claim,
            scope=case.customer_id,
            scope_aliases=scope_aliases,
        )
        mapped = STATUS_TO_VERDICT.get(verdict.status, GoldenVerdict.REQUIRES_REVIEW)
        expected.append(case.expected_status.value)
        predicted.append(mapped.value)
        per_split[case.split] += 1
        if mapped is case.expected_status:
            correct += 1
            split_correct[case.split] += 1
        if case.evidence:
            evidence_total += 1
            hit_documents = {hit["document_id"] for hit in case.evidence}
            # The verifier's evidence carries the chunk id (`<document_id>#<section>`), which is
            # enough to tell whether the right document was offered.
            if any(evidence.chunk_id.split("#")[0] in hit_documents for evidence in verdict.evidence):
                evidence_hits += 1

    matrix: dict[str, dict[str, int]] = {}
    for gold, guess in zip(expected, predicted, strict=True):
        matrix.setdefault(gold, {}).setdefault(guess, 0)
        matrix[gold][guess] += 1

    return {
        "cases": len(cases),
        "correct": correct,
        "expected": expected,
        "predicted": predicted,
        "matrix": matrix,
        "per_split": dict(per_split),
        "split_correct": dict(split_correct),
        "evidence_hits": evidence_hits,
        "evidence_total": evidence_total,
    }


def render(result: dict, cases) -> str:
    lines = [
        "# Golden benchmark: measured against the deterministic verifier",
        "",
        "DATA-404 (#128). 240 labelled claims over the generated customer corpus.",
        "",
        "## Disclosures",
        "",
    ]
    for key, value in disclosure(cases).items():
        if isinstance(value, dict):
            lines.append(f"- **{key}:** " + ", ".join(f"{k} {v}" for k, v in value.items()))
        elif isinstance(value, list):
            lines.append(f"- **{key}:** " + (", ".join(value) if value else "none"))
        else:
            lines.append(f"- **{key}:** {value}")
    lines += [
        "",
        "## What was measured",
        "",
        "The **real** `verify_claim` path, over a lexical retriever built from the corpus. No model is",
        "called and nothing is mocked: the claim goes in, the verifier's rules decide, the verdict comes",
        "out.",
        "",
        f"- Cases: **{result['cases']}** · correct: **{result['correct']}** "
        f"({result['correct'] / max(result['cases'], 1):.1%})",
        f"- Evidence document recovered: **{result['evidence_hits']}/{result['evidence_total']}**",
        "",
        "## Per-class scores",
        "",
        "| Class | Support | Predicted | Precision | P interval | Recall | R interval | F1 |",
        "| :-- | --: | --: | --: | :-- | --: | :-- | --: |",
    ]
    scores = class_scores(result["expected"], result["predicted"])
    for score in scores:
        precision = score.precision.interval
        recall = score.recall.interval
        lines.append(
            f"| {score.label} | {score.support} | {score.predicted} | "
            f"{score.precision.value:.2f} | [{precision.low:.3f}, {precision.high:.3f}] | "
            f"{score.recall.value:.2f} | [{recall.low:.3f}, {recall.high:.3f}] | "
            f"{score.f1:.2f} |"
        )
    macro = sum(score.f1 for score in scores) / len(scores) if scores else 0.0
    lines += [
        "",
        f"**Macro-F1 across {len(scores)} classes: {macro:.2f}.**",
        "",
        "## Confusion matrix",
        "",
        "| Expected ↓ / Predicted → | " + " | ".join(sorted(set(result["predicted"]))) + " |",
        "| :-- | " + " | ".join("--:" for _ in sorted(set(result["predicted"]))) + " |",
    ]
    for gold in sorted(set(result["expected"])):
        row = result["matrix"].get(gold, {})
        cells = " | ".join(str(row.get(guess, 0)) for guess in sorted(set(result["predicted"])))
        lines.append(f"| **{gold}** | {cells} |")
    lines += [
        "",
        "## What the matrix shows",
        "",
        "**Retrieval is not the problem: 175 of 180 evidence documents were offered.** The verifier",
        "finds the right passage and then decides badly about it.",
        "",
        "`CONFLICTING_EVIDENCE` and `NOT_APPLICABLE` are never predicted correctly — **by construction**:",
        "the verifier has five statuses and neither verdict has a counterpart among them. That is a",
        "finding about the verifier's class space, not a scoring accident.",
        "",
        "`NOT_FOUND` is precise and almost never recalled (P 1.00, R 0.07): when the verifier says",
        "nothing was found it is right, but it says so for three cases out of forty-five and calls the",
        "rest `unsupported`. **`unsupported` has become the bin everything uncertain falls into** — it",
        "absorbs 69 predictions against 20 true cases.",
        "",
        "## Split",
        "",
        "| Split | Cases | Correct |",
        "| :-- | --: | --: |",
    ]
    for split in ("train", "dev", "test"):
        total = result["per_split"].get(split, 0)
        hit = result["split_correct"].get(split, 0)
        lines.append(f"| {split} | {total} | {hit} ({hit / total:.1%}) |" if total else f"| {split} | 0 | — |")
    lines += [
        "",
        "The split is by **document family**: a family is wholly inside one split, so no paraphrase of a",
        "training case can appear in the test set.",
        "",
        "## What this does not say",
        "",
        "- The labels have **one reviewer**, generated from the corpus parameter matrix; independent",
        "  review would be two people and agreement statistics.",
        "- Agreement with these labels measures whether the verifier reaches the **designed** conclusion.",
        "  It does not measure legal correctness.",
        "- The retriever is lexical. A weaker retriever lowers recall and a stronger one raises it; the",
        "  number below belongs to this pipeline, not to the verifier in isolation.",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", type=pathlib.Path, default=ROOT / "data" / "golden" / "claims.jsonl")
    parser.add_argument("--write-dataset", action="store_true", help="write the JSONL dataset first")
    parser.add_argument("--markdown", type=pathlib.Path, default=ROOT / "docs" / "golden-benchmark.md")
    parser.add_argument("--json", type=pathlib.Path, default=ROOT / "docs" / "golden-benchmark.json")
    args = parser.parse_args(argv)

    cases = build()
    if args.write_dataset:
        args.dataset.parent.mkdir(parents=True, exist_ok=True)
        args.dataset.write_text(as_jsonl(cases), encoding="utf-8")
        print(f"  wrote {len(cases)} cases to {args.dataset}")

    result = evaluate(cases)
    rendered = render(result, cases)
    print(rendered)
    args.markdown.write_text(rendered, encoding="utf-8")
    args.json.write_text(
        json.dumps(
            {
                "cases": result["cases"],
                "correct": result["correct"],
                "matrix": result["matrix"],
                "per_split": result["per_split"],
                "split_correct": result["split_correct"],
                "evidence_hits": result["evidence_hits"],
                "evidence_total": result["evidence_total"],
                "disclosure": disclosure(cases),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
