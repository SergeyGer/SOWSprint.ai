#!/usr/bin/env python
"""Evaluate Reviewer Assistance Mode under its own versioned protocol.

Maps the internal six-class verdicts to the public five-class view **without touching the gold labels**, and
reports the restricted-profile metrics: five-class macro-F1, Manual Review Required recall and precision,
CONTRADICTED recall and precision, false-supported rate.

Run:
    python scripts/eval_reviewer_assistance.py --split dev
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.rag.presentation import PUBLIC_VERDICTS, to_public

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "acceptance"
TARGETS = {"macro_f1": 0.80, "manual_review_recall": 0.90, "manual_review_precision": 0.80,
           "contradicted_recall": 0.80, "contradicted_precision": 0.80, "false_supported_rate": 0.05}


def _gate_or_exit(split: str) -> None:
    """An acceptance run must be preceded by reproducible development evidence for **this** tree.

    `--split dev` records that evidence; `--split test` requires it. Without this, an acceptance figure can be
    produced on a tree that no development result ever described -- which is exactly what happened once.
    """
    from sowsprint.evaluation.gate import AcceptanceRefusedError, check_preconditions, record_gate
    from sowsprint.evaluation.manifest import build_manifest

    manifest = build_manifest(
        dataset_dir=DATA,
        scripts=[pathlib.Path(__file__), ROOT / "scripts" / "eval_acceptance.py"],
        model_identifier="deterministic-verifier",
        configuration={"split": "development-gate"},
    )
    if split == "dev":
        record_gate(manifest, DATA / "dev-gate.json")
        print("  development-gate record written")
        return
    try:
        check_preconditions(acceptance_dir=DATA, manifest=manifest)
    except AcceptanceRefusedError as exc:
        print(f"  ACCEPTANCE REFUSED: {exc}")
        raise SystemExit(3) from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", default="dev")
    parser.add_argument("--out", type=pathlib.Path, default=DATA / "reviewer-assistance.json")
    args = parser.parse_args(argv)

    spec = importlib.util.spec_from_file_location("ea", ROOT / "scripts" / "eval_acceptance.py")
    ea = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(ea)

    _gate_or_exit(args.split)
    all_cases = [json.loads(line) for line in (DATA / "cases.jsonl").read_text().splitlines()]
    cases = [c for c in all_cases if c["split"] == args.split]
    aliases = {}
    for row in all_cases:
        aliases[row.get("customer_display_name", "")] = row["customer_scope"]
        aliases[row["customer_scope"]] = row["customer_scope"]
    documents = ea._documents()

    gold, predicted = [], []
    for case in cases:
        retriever = ea.AcceptanceRetriever(documents.get(case["family_id"], {}), "s")
        verdict = ea.verify_claim(ea._claim(case), retriever, scope=case["customer_scope"], scope_aliases=aliases)
        gold.append(to_public(case["expected_status"]).value)
        predicted.append(to_public(ea.STATUS_TO_LABEL.get(verdict.status.value, "requires_review")).value)

    matrix = {g: dict.fromkeys(PUBLIC_VERDICTS, 0) for g in PUBLIC_VERDICTS}
    for g, p in zip(gold, predicted, strict=True):
        matrix[g][p] += 1
    per, f1s = {}, []
    for label in PUBLIC_VERDICTS:
        tp = matrix[label][label]
        predicted_n = sum(matrix[g][label] for g in PUBLIC_VERDICTS)
        gold_n = sum(matrix[label].values())
        precision = tp / predicted_n if predicted_n else 0.0
        recall = tp / gold_n if gold_n else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per[label] = {"precision": round(precision, 3), "recall": round(recall, 3), "f1": round(f1, 3), "n": gold_n}
        f1s.append(f1)
    non_supported = [(g, p) for g, p in zip(gold, predicted, strict=False) if g != "supported"]
    false_supported = sum(1 for _g, p in non_supported if p == "supported")
    result = {
        "split": args.split,
        "cases": len(cases),
        "macro_f1": round(sum(f1s) / len(f1s), 3),
        "manual_review_recall": per["manual_review"]["recall"],
        "manual_review_precision": per["manual_review"]["precision"],
        "contradicted_recall": per["contradicted"]["recall"],
        "contradicted_precision": per["contradicted"]["precision"],
        "false_supported_rate": round(false_supported / len(non_supported), 3) if non_supported else 0.0,
        "per_class": per, "matrix": matrix,
    }
    result["meets"] = {key: result[key] >= target if key != "false_supported_rate" else result[key] <= target
                       for key, target in TARGETS.items()}
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"  Reviewer Assistance Mode ({args.split}): macro-F1 {result['macro_f1']:.3f} "
          f"(target {TARGETS['macro_f1']:.2f})")
    for label, values in per.items():
        print(f"    {label:<22} P={values['precision']:.2f} R={values['recall']:.2f} F1={values['f1']:.2f} n={values['n']}")
    print(f"  manual_review R={result['manual_review_recall']:.2f} (target 0.90) "
          f"P={result['manual_review_precision']:.2f} (target 0.80)")
    print(f"  false-supported {result['false_supported_rate']:.1%} (target <=5%)")
    print(f"  meets: {result['meets']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
