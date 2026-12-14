#!/usr/bin/env python
"""Experiment B: semantic claim decomposition (targeted verifier remediation, §2/§5).

The claim is split into the components the specification names -- subject/object, action or obligation,
conditions, quantities and time limits, exceptions -- and the local model marks each against the evidence:
SUPPORTS, CONTRADICTS, PARTIAL, AMBIGUOUS or ABSENT.

The deterministic rule then reads the components, and only where it had concluded *absence*:

* every material component ABSENT  -> stays `not_found` (the corpus does not address the claim);
* any component PARTIAL or AMBIGUOUS -> `requires_review` (relevant evidence exists, it does not settle it).

**The model remains advisory.** Components it marks CONTRADICTS do not change the verdict here: contradiction
stays with the deterministic rules, which the specification requires.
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
PROMPT = """You are a contract analyst. Assess the claim component by component against the evidence.
For each component answer one word: SUPPORTS, CONTRADICTS, PARTIAL, AMBIGUOUS or ABSENT.
Components: subject/object, action, conditions, quantities, exceptions.
Claim: {claim}
Evidence: {evidence}
Answer only lines like: subject/object=ABSENT
Answer:"""
MARKS = ("SUPPORTS", "CONTRADICTS", "PARTIAL", "AMBIGUOUS", "ABSENT")


def _ea():
    spec = importlib.util.spec_from_file_location("ea", ROOT / "scripts" / "eval_acceptance.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _assess(items: list[dict]) -> dict[str, list[str]]:
    """Send the prompts as a file, not as an inline heredoc.

    The first version embedded the JSON inside a quoted heredoc and every case failed silently -- the run
    reported 0 re-routed cases and looked like a result. A file transfer is the path that worked for the
    earlier local-model probes.
    """
    import tempfile

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
        json.dump(items, handle)
        local = pathlib.Path(handle.name)
    remote = "/tmp/fin-decomposition-items.json"
    subprocess.run(["scp", "-q", "-P", "2223", "-i", str(ROOT / ".internal" / "keys" / "nuc_lab"),
                    "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
                    str(local), f"root@127.0.0.1:{remote}"], capture_output=True, text=True, timeout=120)
    script = (
        "python3 - <<'PYEOF'\nimport json, re, urllib.request\n"
        f"items = json.load(open('{remote}'))\n"
        "out = {}\n"
        "for item in items:\n"
        "    body = json.dumps({'model': '" + MODEL + "', 'prompt': item['prompt'], 'stream': False,\n"
        "                       'options': {'temperature': 0, 'num_predict': 90}}).encode()\n"
        "    req = urllib.request.Request('http://127.0.0.1:11434/api/generate', data=body,\n"
        "                                 headers={'Content-Type': 'application/json'})\n"
        "    try:\n"
        "        with urllib.request.urlopen(req, timeout=300) as response:\n"
        "            text = json.loads(response.read()).get('response', '').upper()\n"
        "        out[item['case_id']] = re.findall(r'=(SUPPORTS|CONTRADICTS|PARTIAL|AMBIGUOUS|ABSENT)', text)\n"
        "    except Exception as exc:\n"
        "        out[item['case_id']] = ['ERROR:' + type(exc).__name__]\n"
        "print(json.dumps(out))\n"
        "PYEOF"
    )
    result = subprocess.run([*SSH, script], capture_output=True, text=True, timeout=1800)
    try:
        return json.loads(result.stdout.strip().splitlines()[-1])
    except Exception:
        return {}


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
    parser.add_argument("--out", type=pathlib.Path, default=DATA / "experiment-decomposition.json")
    args = parser.parse_args(argv)
    ea = _ea()
    all_cases = [json.loads(line) for line in (DATA / "cases.jsonl").read_text().splitlines()]
    cases = [c for c in all_cases if c["split"] == args.split]
    aliases = {}
    for row in all_cases:
        aliases[row.get("customer_display_name", "")] = row["customer_scope"]
        aliases[row["customer_scope"]] = row["customer_scope"]
    documents = ea._documents()

    config_a, ambiguous, prompt_items, evidence_text = [], [], [], {}
    for case in cases:
        retriever = ea.AcceptanceRetriever(documents.get(case["family_id"], {}), "s")
        verdict = ea.verify_claim(ea._claim(case), retriever, scope=case["customer_scope"], scope_aliases=aliases)
        label = ea.STATUS_TO_LABEL.get(verdict.status.value, "requires_review")
        config_a.append(label)
        if label == "not_found":
            ambiguous.append(case)
            evidence_text[case["case_id"]] = " ".join(item.text for item in verdict.evidence[:2])
            prompt_items.append({"case_id": case["case_id"],
                                 "prompt": PROMPT.format(claim=case["claim_text"], evidence=evidence_text[case["case_id"]])})

    marks = _assess(prompt_items) if prompt_items else {}
    # A silent transport failure must never read as "the model found nothing". The first run of this script
    # printed macro-F1 0.693 with 0 re-routed cases and looked like a result: every mark was missing because
    # the remote call returned nothing at all.
    if prompt_items and not marks:
        print("  NOT RUN: the model returned no assessments; this is not a result", file=sys.stderr)
        return 2
    index = {case["case_id"]: i for i, case in enumerate(cases)}
    config_b = list(config_a)
    config_c = list(config_a)
    rerouted = rerouted_c = 0
    # Config B re-routes on **any** partial component. Config C re-routes only when the partial component is
    # the subject/object or the action -- the two components that decide *what is being claimed*. A partial
    # condition or exception does not make an absent claim insufficient, which is why B collapsed not_found
    # recall to 0.25 while C is expected to keep it.
    for case in ambiguous:
        marks_for_case = marks.get(case["case_id"], [])
        if any(mark in ("PARTIAL", "AMBIGUOUS") for mark in marks_for_case):
            config_b[index[case["case_id"]]] = "requires_review"
            rerouted += 1
        material = marks_for_case[:2]
        if any(mark in ("PARTIAL", "AMBIGUOUS") for mark in material):
            config_c[index[case["case_id"]]] = "requires_review"
            rerouted_c += 1

    expected = [case["expected_status"] for case in cases]
    result = {"split": args.split, "model": MODEL, "ambiguous": len(ambiguous), "rerouted": rerouted,
              "marks": marks, "expected": expected, "config_a": config_a, "config_b": config_b,
              "config_c": config_c, "rerouted_c": rerouted_c,
              "scores": {"A": _score(expected, config_a), "B": _score(expected, config_b),
                         "C": _score(expected, config_c)}}
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for name in ("A", "B", "C"):
        data = result["scores"][name]
        print(f"  config {name}: macro-F1 {data['macro_f1']:.3f} | false-supported {data['false_supported_rate']:.1%}")
        for label, values in data["per_class"].items():
            print(f"    {label:<22} P={values['precision']:.2f} R={values['recall']:.2f} F1={values['f1']:.2f}")
    print(f"  ambiguous: {result['ambiguous']} | rerouted (B, any component): {result['rerouted']} | "
          f"rerouted (C, material only): {result['rerouted_c']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
