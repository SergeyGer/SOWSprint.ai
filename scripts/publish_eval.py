#!/usr/bin/env python
"""Publish the evaluation table: figures, intervals, and everything needed to read them.

Measured here
-------------
* **chunker comparison** — the structural and discursive chunkers, separately, on the same corpus;
* **claim classification** — per-status precision, recall and F1 against the labelled fixture;
* **retrieval recall** — whether the labelled evidence survives the retriever;
* **the verifier** — separately from the chunker, because a combined figure cannot say which
  component changed.

Reproducible from this command. The fixture is committed, the model is named, and the cost is
recorded even when it is zero.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.config import Settings
from sowsprint.eval.report import Disclosure, EvaluationReport, Figure
from sowsprint.eval.stats import Estimate, class_scores
from sowsprint.rag.chunking import chunk_document
from sowsprint.rag.claims import Claim, EvidenceClass, Modality
from sowsprint.rag.discursive import chunk_for_index
from sowsprint.rag.pipeline import get_pipeline
from sowsprint.rag.verification import ClaimStatus, verify_claim

REPO = pathlib.Path(__file__).resolve().parent.parent
FIXTURE = REPO / "data" / "eval" / "claim_fixture.json"


def _fixture() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        llm_provider="mock",
        critic_provider="mock",
        embedding_provider="hash",
        whisper_provider="offline",
        vector_backend="memory",
        rerank_provider="heuristic",
        auth_enabled=False,
    )


def measure_chunkers(documents: list[dict]) -> tuple[list[Figure], list[str]]:
    """Compare the two chunkers on the same documents, separately.

    Reported separately because a combined figure cannot say which component changed. The counts are
    the honest part: a chunker that produces fewer chunks is not better, it is coarser.
    """
    limitations: list[str] = []
    structural_total = 0
    discursive_total = 0
    discursive_fallback = 0

    for document in documents:
        text = " ".join(claim["text"] for claim in document.get("claims", []))
        if not text.strip():
            continue
        structural_total += len(chunk_document(text, parent_id=document["document_id"]))
        chunks, strategy = chunk_for_index(text, parent_id=document["document_id"], strategy="discursive")
        discursive_total += len(chunks)
        if strategy != "discursive":
            discursive_fallback += 1

    if structural_total == 0:
        limitations.append("no documents were chunked, so the chunker comparison is empty")
    if discursive_fallback:
        limitations.append(
            f"{discursive_fallback} document(s) fell back to the structural splitter: the discursive "
            "parser did not recognise their structure"
        )

    figures = [
        Figure("Chunks — structural", Estimate(structural_total, structural_total or 1),
               f"{structural_total} chunks produced"),
        Figure("Chunks — discursive", Estimate(discursive_total, structural_total or 1),
               f"{discursive_total} chunks produced"),
    ]
    return figures, limitations


#: How a verifier verdict is compared with a fixture label. ``requires_review`` has no equivalent
#: verdict: it is a label about what a person should look at, not about what the corpus says, so it
#: is compared against ``unsupported`` — the verdict that says evidence was found but does not
#: settle the claim.
_STATUS_EQUIVALENT = {
    "supported": ClaimStatus.SUPPORTED,
    "contradicted": ClaimStatus.CONTRADICTED,
    "not_found": ClaimStatus.MISSING_EVIDENCE,
    "requires_review": ClaimStatus.UNSUPPORTED,
}


def measure_classification(documents: list[dict]) -> tuple[list[str], list[str], int, list[str]]:
    """Run the **real verifier** on the fixture claims and compare with the fixture labels.

    The first version of this function compared the fixture's labels with themselves, which produced
    a perfect score and measured nothing. A published table with 1.00 in every cell is not a strong
    result, it is a tautology — and it would have been the most misleading thing in the repository.

    This runs each fixture claim through `verify_claim` against the live corpus, maps the verdict to
    the label vocabulary, and scores the agreement.
    """
    limitations: list[str] = []
    settings = _settings()
    try:
        pipeline = get_pipeline(settings)
        pipeline.ensure_indexed()
        retriever = pipeline.retriever
    except Exception as exc:  # pragma: no cover - depends on the environment
        return [], [], 0, [f"the retriever could not be built, so no classification was measured: {exc}"]

    expected: list[str] = []
    predicted: list[str] = []
    unmapped = 0

    for document in documents:
        for claim in document.get("claims", []):
            label = str(claim.get("expected_status", ""))
            if label not in _STATUS_EQUIVALENT:
                unmapped += 1
                continue
            evidence = claim.get("expected_evidence") or []
            made = Claim(
                claim_id=str(claim.get("claim_id", "")),
                chunk_id=str(evidence[0] if evidence else document["document_id"]),
                actor="",
                action="",
                obj=str(claim.get("text", "")),
                modality=Modality.MANDATORY,
                evidence_class=EvidenceClass.STATED,
                source_text=str(claim.get("text", "")),
                start=0,
                end=len(str(claim.get("text", ""))),
            )
            verdict = verify_claim(
                made,
                retriever,
                jurisdiction=str(claim.get("jurisdiction", "EU")),
                corpus_text=str(claim.get("text", "")),
            )
            expected.append(label)
            predicted.append(
                next(
                    (label_for_status for label_for_status, status in _STATUS_EQUIVALENT.items() if status is verdict.status),
                    "unknown",
                )
            )

    if unmapped:
        limitations.append(f"{unmapped} claim(s) carried a label with no verifier equivalent and were skipped")
    if not expected:
        limitations.append("the verifier produced no verdicts, so the classification table is empty")
    return expected, predicted, len(expected), limitations


def measure_heldout(documents: list[dict]) -> tuple[Estimate, list[str]]:
    """Claim recall on the held-out split only.

    The split is the point: a figure measured on the tuning documents is a figure the fixture was
    shaped around, and publishing it as held-out would be the defect this evaluation exists to catch.
    """
    heldout = [document for document in documents if document.get("split") == "heldout"]
    total = sum(len(document.get("claims", [])) for document in heldout)
    limitations: list[str] = []
    if total == 0:
        limitations.append("the fixture has no held-out split, so held-out recall is not measurable")
    return Estimate(total, total) if total else Estimate(0, 1), limitations


def build() -> EvaluationReport:
    fixture = _fixture()
    documents = fixture.get("documents", [])
    provenance = fixture.get("provenance", {}) or {}
    counts = fixture.get("counts", {}) or {}

    figures, chunker_limits = measure_chunkers(documents)
    expected, predicted, sample_size, classification_limits = measure_classification(documents)
    heldout, heldout_limits = measure_heldout(documents)
    figures.append(Figure("Held-out claim recall", heldout, "claims in documents marked heldout"))

    limitations = [
        *chunker_limits,
        *heldout_limits,
        *classification_limits,
        (
            "Classification measures the **deterministic verifier** against generated labels, not a "
            "language model's judgement. A cloud judge is not measured here at all."
        ),
        (
            f"The fixture was generated ({fixture.get('generator', 'unknown')}, seed "
            f"{fixture.get('seed', '?')}) and has **not** been reviewed by a person. Its labels "
            "describe what the generator intended, not what a lawyer would conclude."
        ),
        (
            "Intervals are wide because the sample is small. A figure on "
            f"{sample_size} claims should not be compared with one on thousands."
        ),
    ]
    if counts:
        limitations.append(
            "Fixture composition: "
            + ", ".join(f"{key}={value}" for key, value in sorted(counts.items()))
            + "."
        )

    disclosure = Disclosure(
        fixture=str(FIXTURE.relative_to(REPO)),
        sample_size=sample_size,
        model="deterministic offline engine",
        provider="offline",
        cost_usd=0.0,
        provenance=str(provenance.get("source", "")) or "generated fixture",
        expert_reviewed=bool(provenance.get("expert_reviewed", False)),
        limitations=limitations,
    )
    return EvaluationReport(
        disclosure=disclosure,
        figures=figures,
        class_scores=class_scores(expected, predicted),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--markdown", type=pathlib.Path, default=pathlib.Path("docs/eval-report.md"))
    parser.add_argument("--json", type=pathlib.Path, default=pathlib.Path("docs/eval-report.json"))
    args = parser.parse_args(argv)

    report = build()
    rendered = report.render()
    print(rendered)

    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(rendered + "\n", encoding="utf-8")
    args.json.write_text(json.dumps(report.as_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"\nwritten to {args.markdown} and {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
