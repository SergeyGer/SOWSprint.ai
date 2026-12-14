#!/usr/bin/env python
"""Controlled experiment: lexical verifier alone versus model-assisted sufficiency (FIN/RAG E1 §5).

Config A: the deterministic verifier as it is.
Config D: the same verifier, but where it concludes *absence*, a local model is asked whether the retrieved
          evidence is **partial** for the claim. A model answer of PARTIAL re-routes the verdict to
          `requires_review`; anything else leaves the deterministic verdict untouched.

**The model is advisory only.** It cannot override scope, applicability, precedence or contradiction -- it can
only say "this evidence is relevant but incomplete", which the deterministic rule then has to accept.

Run:
    python scripts/experiment_sufficiency.py --split dev
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "acceptance"
LABELS = ["supported", "contradicted", "not_found", "requires_review", "conflicting_evidence", "not_applicable"]
SSH = ["ssh", "-p", "2223", "-i", str(ROOT / ".internal" / "keys" / "nuc_lab"),
       "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null", "-o", "ConnectTimeout=15",
       "root@127.0.0.1"]
MODEL = "qwen2.5:7b-instruct"

PROMPT = """You are a contract analyst. Decide whether the evidence is RELEVANT to the claim.
Answer with exactly one word:
COMPLETE - the evidence states what the claim states or contradicts it
PARTIAL - the evidence is about the same obligation but does not settle this claim
IRRELEVANT - the evidence is about a different obligation

Claim: {claim}
Evidence: {evidence}
Answer:"""


def _load():
    spec = importlib.util.spec_from_file_location("ea", ROOT / "scripts" / "eval_acceptance.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _model_answers(cases: list[dict], evidence: dict[str, str]) -> dict[str, str]:
    """One batched call to the NUC: the model sees every ambiguous case at once."""
    payload = [
        {"case_id": case["case_id"], "prompt": PROMPT.format(claim=case["claim_text"], evidence=evidence.get(case["case_id"], ""))}
        for case in cases
    ]
    script = (
        "python3 - <<'PYEOF'\nimport json, urllib.request\n"
        f"items = {json.dumps(payload)!r}\n"
        "items = json.loads(items)\n"
        "out = {}\n"
        "for item in items:\n"
        "    body = json.dumps({'model': '" + MODEL + "', 'prompt': item['prompt'], 'stream': False,\n"
        "                       'options': {'temperature': 0, 'num_predict': 8}}).encode()\n"
        "    req = urllib.request.Request('http://127.0.0.1:11434/api/generate', data=body,\n"
        "                                 headers={'Content-Type': 'application/json'})\n"
        "    try:\n"
        "        with urllib.request.urlopen(req, timeout=180) as response:\n"
        "            text = json.loads(response.read()).get('response', '').upper()\n"
        "        out[item['case_id']] = next((w for w in ('COMPLETE', 'PARTIAL', 'IRRELEVANT') if w in text), 'UNPARSED')\n"
        "    except Exception as exc:\n"
        "        out[item['case_id']] = 'ERROR'\n"
        "print(json.dumps(out))\n"
        "PYEOF"
    )
    result = subprocess.run([*SSH, script], capture_output=True, text=True, timeout=900)
    try:
        return json.loads(result.stdout.strip().splitlines()[-1])
    except Exception:
        return {}


def run(split: str) -> dict:
    ea = _load()
    all_cases = [json.loads(line) for line in (DATA / "cases.jsonl").read_text().splitlines()]
    cases = [c for c in all_cases if c["split"] == split]
    aliases = {}
    for row in all_cases:
        aliases[row.get("customer_display_name", "")] = row["customer_scope"]
        aliases[row["customer_scope"]] = row["customer_scope"]
    documents = ea._documents()

    config_a: list[str] = []
    evidence_for_model: dict[str, str] = {}
    ambiguous: list[dict] = []
    for case in cases:
        retriever = ea.AcceptanceRetriever(documents.get(case["family_id"], {}), "s")
        verdict = ea.verify_claim(ea._claim(case), retriever, scope=case["customer_scope"], scope_aliases=aliases)
        label = ea.STATUS_TO_LABEL.get(verdict.status.value, "requires_review")
        config_a.append(label)
        if label == "not_found":
            ambiguous.append(case)
            evidence_for_model[case["case_id"]] = (verdict.evidence[0].text if verdict.evidence else "")

    answers = _model_answers(ambiguous, evidence_for_model) if ambiguous else {}
    config_d = list(config_a)
    id_to_index = {case["case_id"]: index for index, case in enumerate(cases)}
    rerouted = 0
    for case in ambiguous:
        if answers.get(case["case_id"]) == "PARTIAL":
            config_d[id_to_index[case["case_id"]]] = "requires_review"
            rerouted += 1

    expected = [case["expected_status"] for case in cases]
    return {"split": split, "expected": expected, "config_a": config_a, "config_d": config_d,
            "answers": answers, "ambiguous": len(ambiguous), "rerouted": rerouted,
            "model": MODEL}


def score(expected: list[str], predicted: list[str]) -> dict:
    matrix = {e: dict.fromkeys(LABELS, 0) for e in LABELS}
    for exp, pred in zip(expected, predicted, strict=False):
        matrix[exp][pred] += 1
    per_class, f1s = {}, []
    for label in LABELS:
        tp = matrix[label][label]
        predicted_n = sum(matrix[e][label] for e in LABELS)
        expected_n = sum(matrix[label].values())
        precision = tp / predicted_n if predicted_n else 0.0
        recall = tp / expected_n if expected_n else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[label] = {"precision": round(precision, 3), "recall": round(recall, 3),
                            "f1": round(f1, 3), "n": expected_n}
        f1s.append(f1)
    non_supported = [(e, p) for e, p in zip(expected, predicted, strict=False) if e != "supported"]
    false_supported = sum(1 for _e, p in non_supported if p == "supported")
    return {"per_class": per_class, "macro_f1": round(sum(f1s) / len(f1s), 3),
            "false_supported": false_supported,
            "false_supported_rate": round(false_supported / len(non_supported), 3) if non_supported else 0.0,
            "matrix": matrix}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", choices=("dev", "test"), default="dev")
    parser.add_argument("--out", type=pathlib.Path, default=DATA / "experiment-sufficiency.json")
    args = parser.parse_args(argv)
    result = run(args.split)
    result["scores"] = {"A": score(result["expected"], result["config_a"]),
                        "D": score(result["expected"], result["config_d"])}
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for name in ("A", "D"):
        data = result["scores"][name]
        print(f"  config {name}: macro-F1 {data['macro_f1']:.3f} | false-supported {data['false_supported_rate']:.1%}")
        for label, values in data["per_class"].items():
            print(f"    {label:<22} P={values['precision']:.2f} R={values['recall']:.2f} F1={values['f1']:.2f}")
    print(f"  ambiguous (not_found) cases sent to the model: {result['ambiguous']} | rerouted to requires_review: {result['rerouted']}")
    print(f"  answers: {result['answers']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
