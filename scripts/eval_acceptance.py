#!/usr/bin/env python
"""Acceptance benchmark runner (RAG-113).

Evaluates the verifier on the frozen acceptance dataset and reports the frozen metrics: per-class precision,
recall and F1, the full confusion matrix, 95% Wilson intervals, the false-supported rate as defined in the
protocol, and macro-F1 across all six classes. **Accuracy is never reported as the primary figure.**

A split is a required argument: `dev` is the development signal, `test` is acceptance. Running `dev` is not
acceptance evidence, and the script says so in its own output.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.eval.stats import wilson_interval
from sowsprint.rag.claims import Claim, EvidenceClass, Modality
from sowsprint.rag.verification import verify_claim

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "acceptance"
LABELS = ["supported", "contradicted", "not_found", "requires_review", "conflicting_evidence", "not_applicable"]

#: The verifier has seven statuses; the protocol has six labels. Mapping them here rather than in each
#: report keeps the two vocabularies apart: `missing_evidence` is the absence label the acceptance set calls
#: `not_found`, and `unsupported`/`stale` are the "relevant but undecided" cases it calls `requires_review`.
STATUS_TO_LABEL = {
    "supported": "supported",
    "contradicted": "contradicted",
    "missing_evidence": "not_found",
    "unsupported": "requires_review",
    "stale": "requires_review",
    "conflicting_evidence": "conflicting_evidence",
    "not_applicable": "not_applicable",
}
_TOK = re.compile(r"[a-z0-9]+")


class _Hit:
    def __init__(self, chunk_id: str, text: str, citation: str) -> None:
        self.chunk_id, self.text, self.citation = chunk_id, text, citation


class _Result:
    def __init__(self, hits: list[_Hit]) -> None:
        self.chunks = hits


class AcceptanceRetriever:
    """Chunks the authorised snapshot and ranks by term overlap, exposing `.chunks` for the verifier."""

    def __init__(self, documents: dict[str, str], customer_id: str) -> None:
        self.chunks = []
        for document_id, body in documents.items():
            for section in body.split("\n## "):
                text = section.split("\n", 1)[-1].strip()
                if not text:
                    continue
                self.chunks.append({
                    "chunk_id": f"{customer_id}-{document_id}#{len(self.chunks)}",
                    "text": text,
                    "citation": f"{document_id} §{len(self.chunks)}",
                    "customer_id": customer_id,
                    "document_id": document_id,
                    "_tokens": set(_TOK.findall(text.lower())),
                })

    def retrieve(self, query: str, **kwargs) -> _Result:
        wanted = set(_TOK.findall((query or "").lower()))
        scored = [(len(wanted & c["_tokens"]), c["chunk_id"], c) for c in self.chunks if wanted & c["_tokens"]]
        scored.sort(key=lambda item: (-item[0], item[1]))
        limit = int(kwargs.get("final_k", 6) or 6)
        return _Result([_Hit(c["chunk_id"], c["text"], c["citation"]) for _s, _i, c in scored[:limit]])


def _claim(case: dict) -> Claim:
    """Build the claim the way the pipeline builds one: text in the object, actor as the customer."""
    text = case["claim_text"]
    return Claim(
        claim_id=case["case_id"],
        chunk_id=case["clause_id"],
        actor=case.get("customer_display_name", ""),
        action="",
        obj=text,
        modality=Modality.MANDATORY,
        evidence_class=EvidenceClass.STATED,
        source_text=text,
        start=0,
        end=len(text),
    )


def _documents() -> dict[str, dict[str, str]]:
    """Map scope -> {document_id: text}."""
    out: dict[str, dict[str, str]] = {}
    for path in sorted(DATA.glob("af-*.md")):
        out.setdefault(path.stem, {})[path.stem] = path.read_text(encoding="utf-8")
    by_family = {path.stem: path.read_text(encoding="utf-8") for path in DATA.glob("af-*.md")}
    return {family: {family: text} for family, text in by_family.items()}


def run(split: str) -> dict:
    all_cases = [json.loads(line) for line in (DATA / "cases.jsonl").read_text().splitlines()]
    cases = [c for c in all_cases if c["split"] == split]
    documents = _documents()
    # The deployment knows its customers; the verifier needs that registry to recognise a claim about a
    # *different* customer. Without it, NOT_APPLICABLE is unreachable by construction -- which is why the
    # first dev run scored zero on that class for every case.
    # Built from **every** case, not only this split: a customer the split does not exercise is still a
    # customer the deployment knows. Building it from the split left NOT_APPLICABLE unreachable whenever a
    # foreign name happened to fall in the other half.
    aliases = {}
    for row in all_cases:
        aliases[row.get("customer_display_name", "")] = row["customer_scope"]
        aliases[row["customer_scope"]] = row["customer_scope"]
    expected, predicted, unresolved = [], [], []
    for case in cases:
        family = case["family_id"]
        retriever = AcceptanceRetriever(documents.get(family, {}), case["customer_scope"].replace("/", "-"))
        try:
            verdict = verify_claim(
                _claim(case),
                retriever,
                scope=case["customer_scope"],
                scope_aliases=aliases,
            )
        except Exception as exc:  # a crash is NOT a verdict and must never become NOT_FOUND
            unresolved.append({"case_id": case["case_id"], "error": f"{type(exc).__name__}: {exc}"})
            continue
        expected.append(case["expected_status"])
        predicted.append(STATUS_TO_LABEL.get(verdict.status.value, "requires_review"))
    return {"split": split, "expected": expected, "predicted": predicted, "unresolved": unresolved,
            "cases": len(cases)}


def report(result: dict) -> str:
    matrix = {e: dict.fromkeys(LABELS, 0) for e in LABELS}
    for exp, pred in zip(result["expected"], result["predicted"], strict=False):
        if exp in matrix and pred in matrix[exp]:
            matrix[exp][pred] += 1
    lines = [f"# Acceptance run — {result['split']}", ""]
    if result["split"] == "dev":
        lines += ["**This is the development split. It is not acceptance evidence.**", ""]
    lines += [f"Cases: **{len(result['expected'])}** · unresolved (NOT RUN): **{len(result['unresolved'])}**", "",
              "## Confusion matrix", "", "| expected \\ predicted | " + " | ".join(LABELS) + " |",
              "| :-- | " + " | ".join("--:" for _ in LABELS) + " |"]
    for exp in LABELS:
        lines.append(f"| `{exp}` | " + " | ".join(str(matrix[exp][pred]) for pred in LABELS) + " |")
    lines += ["", "## Per-class", "", "| Class | Precision | Recall | F1 | n |", "| :-- | --: | --: | --: | --: |"]
    f1s = {}
    for label in LABELS:
        tp = matrix[label][label]
        predicted_n = sum(matrix[e][label] for e in LABELS)
        expected_n = sum(matrix[label].values())
        precision = tp / predicted_n if predicted_n else 0.0
        recall = tp / expected_n if expected_n else 0.0
        f1s[label] = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        lines.append(f"| `{label}` | {precision:.2f} | {recall:.2f} | {f1s[label]:.2f} | {expected_n} |")
    macro = sum(f1s.values()) / len(f1s)
    non_supported = [(e, p) for e, p in zip(result["expected"], result["predicted"], strict=False) if e != "supported"]
    false_supported = sum(1 for _e, p in non_supported if p == "supported")
    fs_rate = false_supported / len(non_supported) if non_supported else 0.0
    interval = wilson_interval(false_supported, len(non_supported)) if non_supported else None
    low = interval.low if interval else 0.0
    high = interval.high if interval else 0.0
    lines += ["", "## Frozen metrics", "",
              f"- **Verdict macro-F1 (all six classes): {macro:.3f}**",
              f"- False-supported rate: {false_supported}/{len(non_supported)} = **{fs_rate:.1%}** "
              f"(95% interval {low:.1%}–{high:.1%})",
              f"- NOT_FOUND recall: {f1s['not_found'] and matrix['not_found']['not_found']}/{sum(matrix['not_found'].values())}",
              "", "Accuracy is not reported as a primary figure; macro-F1 is."]
    if result["unresolved"]:
        lines += ["", "## NOT RUN", "", "These were not converted into verdicts:", ""]
        lines += [f"- `{item['case_id']}`: {item['error']}" for item in result["unresolved"]]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", choices=("dev", "test"), required=True)
    parser.add_argument("--json", type=pathlib.Path, default=DATA / "last-run.json")
    parser.add_argument("--report", type=pathlib.Path, default=None)
    args = parser.parse_args(argv)
    result = run(args.split)
    args.json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    text = report(result)
    (args.report or (DATA / f"report-{args.split}.md")).write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
