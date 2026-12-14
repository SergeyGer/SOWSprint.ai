#!/usr/bin/env python
"""Compare semantic assessors under the identifier-based contract (RAG E1, iteration 2).

Each ambiguous development case is decomposed into components with **immutable ids**, the assessor answers
`<id>: <MARK>` using only those ids, and `parse_assessment` validates the answer. An unusable answer routes the
case to review instead of producing a verdict.

Assessors compared on identical inputs: the same components, evidence and prompt shape.

Run:
    python scripts/experiment_assessors.py --split dev --assessors 7b,32b
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.rag.components import ClaimComponent, parse_assessment

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "acceptance"
LABELS = ["supported", "contradicted", "not_found", "requires_review", "conflicting_evidence", "not_applicable"]
SSH = ["ssh", "-p", "2223", "-i", str(ROOT / ".internal" / "keys" / "nuc_lab"),
       "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null", "-o", "ConnectTimeout=15",
       "root@127.0.0.1"]
MODELS = {"7b": "qwen2.5:7b-instruct", "32b": "qwen2.5:32b-instruct"}

PROMPT = """You are a contract analyst. Assess each numbered component of the claim against the evidence.
Answer one line per component, exactly `<id>: <MARK>`, where MARK is one of SUPPORTS, CONTRADICTS, PARTIAL,
AMBIGUOUS, ABSENT. Do not add commentary.

Components:
{components}

Claim: {claim}
Evidence: {evidence}
Answer:"""


def _ea():
    spec = importlib.util.spec_from_file_location("ea", ROOT / "scripts" / "eval_acceptance.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _components(case: dict) -> list[ClaimComponent]:
    claim = case["claim_text"]
    return [
        ClaimComponent("c_subject", "subject_object", claim),
        ClaimComponent("c_action", "action", claim),
        ClaimComponent("c_conditions", "conditions", claim, material=False),
        ClaimComponent("c_quantities", "quantities", claim),
        ClaimComponent("c_exceptions", "exceptions", claim, material=False),
    ]


def _ask(items: list[dict], model: str) -> tuple[dict[str, str], float]:
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
        json.dump([{"case_id": i["case_id"], "prompt": i["prompt"]} for i in items], handle)
        local = pathlib.Path(handle.name)
    remote = "/tmp/fin-assessor-items.json"
    subprocess.run(["scp", "-q", "-P", "2223", "-i", str(ROOT / ".internal" / "keys" / "nuc_lab"),
                    "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
                    str(local), f"root@127.0.0.1:{remote}"], capture_output=True, timeout=120)
    script = (
        "python3 - <<'PYEOF'\nimport json, urllib.request\n"
        f"items = json.load(open('{remote}'))\n"
        "out = {}\n"
        "for item in items:\n"
        "    body = json.dumps({'model': '" + model + "', 'prompt': item['prompt'], 'stream': False,\n"
        "                       'options': {'temperature': 0, 'num_predict': 140}}).encode()\n"
        "    req = urllib.request.Request('http://127.0.0.1:11434/api/generate', data=body,\n"
        "                                 headers={'Content-Type': 'application/json'})\n"
        "    try:\n"
        "        with urllib.request.urlopen(req, timeout=600) as response:\n"
        "            out[item['case_id']] = json.loads(response.read()).get('response', '')\n"
        "    except Exception as exc:\n"
        "        out[item['case_id']] = 'ERROR:' + type(exc).__name__\n"
        "print(json.dumps(out))\n"
        "PYEOF"
    )
    started = time.monotonic()
    result = subprocess.run([*SSH, script], capture_output=True, text=True, timeout=3600)
    elapsed = time.monotonic() - started
    try:
        return json.loads(result.stdout.strip().splitlines()[-1]), elapsed
    except Exception:
        return {}, elapsed


def _score(expected: list[str], predicted: list[str]) -> dict:
    matrix = {e: dict.fromkeys(LABELS, 0) for e in LABELS}
    for exp, pred in zip(expected, predicted, strict=False):
        matrix[exp][pred] += 1
    per, f1s = {}, []
    for label in LABELS:
        tp = matrix[label][label]
        predicted_n = sum(matrix[e][label] for e in LABELS)
        expected_n = sum(matrix[label].values())
        precision = tp / predicted_n if predicted_n else 0.0
        recall = tp / expected_n if expected_n else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per[label] = {"precision": round(precision, 3), "recall": round(recall, 3), "f1": round(f1, 3), "n": expected_n}
        f1s.append(f1)
    non_supported = [(e, p) for e, p in zip(expected, predicted, strict=False) if e != "supported"]
    false_supported = sum(1 for _e, p in non_supported if p == "supported")
    return {"per_class": per, "macro_f1": round(sum(f1s) / len(f1s), 3),
            "false_supported_rate": round(false_supported / len(non_supported), 3) if non_supported else 0.0}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", default="dev")
    parser.add_argument("--assessors", default="7b")
    parser.add_argument("--out", type=pathlib.Path, default=DATA / "experiment-assessors.json")
    args = parser.parse_args(argv)
    ea = _ea()
    all_cases = [json.loads(line) for line in (DATA / "cases.jsonl").read_text().splitlines()]
    cases = [c for c in all_cases if c["split"] == args.split]
    aliases = {}
    for row in all_cases:
        aliases[row.get("customer_display_name", "")] = row["customer_scope"]
        aliases[row["customer_scope"]] = row["customer_scope"]
    documents = ea._documents()

    baseline, ambiguous, items = [], [], []
    for case in cases:
        retriever = ea.AcceptanceRetriever(documents.get(case["family_id"], {}), "s")
        verdict = ea.verify_claim(ea._claim(case), retriever, scope=case["customer_scope"], scope_aliases=aliases)
        label = ea.STATUS_TO_LABEL.get(verdict.status.value, "requires_review")
        baseline.append(label)
        if label == "not_found":
            components = _components(case)
            evidence = " ".join(item.text for item in verdict.evidence[:2])
            listing = "\n".join(f"{c.component_id} ({c.component_type}): {c.text}" for c in components)
            ambiguous.append({"case": case, "components": components})
            items.append({"case_id": case["case_id"], "prompt": PROMPT.format(
                components=listing, claim=case["claim_text"], evidence=evidence)})

    result: dict = {"split": args.split, "baseline": _score([c["expected_status"] for c in cases], baseline),
                    "ambiguous": len(ambiguous), "assessors": {}}
    for name in args.assessors.split(","):
        model = MODELS.get(name, name)
        answers, elapsed = _ask(items, model)
        if not answers:
            result["assessors"][name] = {"NOT_RUN": True, "model": model}
            print(f"  {name}: NOT RUN (no responses)")
            continue
        predicted = list(baseline)
        index = {c["case_id"]: i for i, c in enumerate(cases)}
        invalid = rerouted = 0
        for entry in ambiguous:
            case = entry["case"]
            assessment = parse_assessment(answers.get(case["case_id"], ""), entry["components"])
            if not assessment.usable:
                invalid += 1
                # Unusable assessment: safest reachable state is review, never a verdict.
                predicted[index[case["case_id"]]] = "requires_review"
                rerouted += 1
                continue
            partial = any(m.value in ("PARTIAL", "AMBIGUOUS") for m in assessment.marks.values())
            if partial:
                predicted[index[case["case_id"]]] = "requires_review"
                rerouted += 1
        score = _score([c["expected_status"] for c in cases], predicted)
        result["assessors"][name] = {"model": model, "scores": score, "invalid_assessments": invalid,
                                     "invalid_rate": round(invalid / len(ambiguous), 3) if ambiguous else 0.0,
                                     "rerouted": rerouted, "latency_s": round(elapsed, 1),
                                     "answers": {k: v[:400] for k, v in answers.items()}}
        print(f"  {name} ({model}): macro-F1 {score['macro_f1']:.3f} | requires_review "
              f"R={score['per_class']['requires_review']['recall']:.2f} | not_found "
              f"R={score['per_class']['not_found']['recall']:.2f} | invalid {result['assessors'][name]['invalid_rate']:.0%} | {elapsed:.0f}s")
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"  written to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
