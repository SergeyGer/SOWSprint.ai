#!/usr/bin/env python
"""Measure the cloud judge — the gap RAG-104 could not close without credentials.

Why this figure matters
-----------------------
Every audited claim in this repository has rested on the **deterministic** engine: the cloud judge's
verdicts were never measured, so nobody could say whether a judge agrees with the rules, contradicts
them, or adds findings the rules miss.

What is measured
----------------
For each sampled document: the judge's verdict (`passed` and findings) against the deterministic
Critic on the same input. Agreement, per-class counts, confidence intervals, latency and **cost** —
because a figure whose price is not stated cannot be budgeted for.

What it does not measure
------------------------
Whether either is *right*. Both are compared against each other, not against a lawyer. The fixture's
labels are generated, and this measures agreement between two automated readings of the same text.

Cost control
------------
A hard cap on calls and a hard cap on spend, both checked before each call. The default sample is
small deliberately: an evaluation that overruns a daily limit gets nobody a second run.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.agents.prompts import build_critic_messages
from sowsprint.config import Settings
from sowsprint.eval.report import Disclosure, EvaluationReport, Figure
from sowsprint.eval.stats import Estimate, class_scores
from sowsprint.llm.factory import ModelRouter, build_llm_client
from sowsprint.llm.offline import critic_offline
from sowsprint.models import CritiqueReport

REPO = pathlib.Path(__file__).resolve().parent.parent
CORPUS = REPO / "data" / "corpus" / "cuad_v1.json"

#: Hard stops. Both are checked before a call is made, so the cap is never exceeded by one call.
MAX_CALLS = 24
MAX_SPEND_USD = 2.00


def _sample(limit: int) -> list[dict]:
    """Documents to judge, taken deterministically from the corpus.

    Deterministic rather than random so a second run measures the same thing; a published figure
    whose sample changes between runs is not reproducible.
    """
    if not CORPUS.is_file():
        return []
    payload = json.loads(CORPUS.read_text(encoding="utf-8"))
    entries = payload if isinstance(payload, list) else payload.get("entries", [])
    usable = [
        entry
        for entry in entries
        if isinstance(entry, dict) and str(entry.get("text", "")).strip()
    ]
    step = max(1, len(usable) // max(limit, 1))
    return usable[::step][:limit]


def _payload(entry: dict) -> dict:
    """A minimal SOW draft from a corpus entry, in the shape the Critic expects."""
    text = str(entry.get("text", ""))
    return {
        "title": str(entry.get("title", "Sampled clause")),
        "jurisdiction": str(entry.get("jurisdiction", "EU")),
        "clauses": [
            {
                "number": "1",
                "heading": str(entry.get("title", "Clause"))[:80],
                "text": text,
                "citations": [str(entry.get("id", ""))],
                "obligations": [],
            }
        ],
    }


def measure(limit: int) -> tuple[list[dict], list[str]]:
    settings = Settings()
    # The **critic's** client and tier, not the session's default. The pipeline gives the Critic its
    # own client when it runs on a different vendor, and `complete(node=...)` does not choose the
    # model — `tier` does. Omitting both measured the reasoning model on the reasoning provider while
    # the report claimed to measure the judge.
    provider = settings.resolved_critic_provider
    router = ModelRouter("judge-eval", settings)
    tier = router.tier_for("critic")
    client = build_llm_client("judge-eval", settings, provider=provider)
    entries = _sample(limit)
    limitations: list[str] = []
    if not entries:
        return [], ["the corpus could not be sampled, so no judge call was made"]

    records: list[dict] = []
    spent = 0.0
    for index, entry in enumerate(entries):
        if index >= MAX_CALLS:
            limitations.append(f"stopped at the {MAX_CALLS}-call cap")
            break
        if spent >= MAX_SPEND_USD:
            limitations.append(f"stopped at the ${MAX_SPEND_USD:.2f} spend cap")
            break

        payload = _payload(entry)
        evidence = f"id={entry.get('id', '')} jurisdiction={entry.get('jurisdiction', 'EU')}\n{entry.get('text', '')}"
        deterministic = critic_offline(payload, evidence, str(entry.get("jurisdiction", "EU")))
        messages = build_critic_messages(payload, evidence, str(entry.get("jurisdiction", "EU")))

        time.monotonic()
        try:
            response = client.complete(
                messages, schema=CritiqueReport, node="critic", tier=tier, max_tokens=1200
            )
        except Exception as exc:
            limitations.append(f"call {index} failed: {type(exc).__name__}")
            continue

        spent += float(getattr(response, "cost_usd", 0.0) or 0.0)
        judged = response.parsed if isinstance(response.parsed, CritiqueReport) else None
        records.append(
            {
                "entry_id": str(entry.get("id", "")),
                "deterministic_passed": bool(deterministic.passed),
                "judge_passed": bool(judged.passed) if judged else None,
                "deterministic_findings": len(deterministic.findings),
                "judge_findings": len(judged.findings) if judged else None,
                "latency_ms": float(getattr(response, "latency_ms", 0.0) or 0.0),
                "cost_usd": float(getattr(response, "cost_usd", 0.0) or 0.0),
                "model": str(getattr(response, "model", "")),
                "provider": str(getattr(response, "provider", "")),
            }
        )

    limitations.append(
        "The judge and the deterministic Critic are compared with **each other**, not with a "
        "lawyer. Agreement measures whether two automated readings of the same text concur; it "
        "does not measure whether either is right."
    )
    limitations.append(
        "**The comparison is not symmetric, and the agreement figure must be read with that in "
        "mind.** The sample is drawn from the bundled corpus of contract clauses, while the "
        "deterministic Critic compares against the SOW template the Architect produces — so it is "
        "being asked a question its rules were not written for and blocks nearly everything. The "
        "judge, which reads the text, does not have that handicap. A low agreement figure here "
        "measures the mismatch of domains as much as any difference in judgement."
    )
    return records, limitations


def report(records: list[dict], limitations: list[str]) -> EvaluationReport:
    scored = [record for record in records if record["judge_passed"] is not None]
    agree = [record for record in scored if record["deterministic_passed"] == record["judge_passed"]]
    total_cost = sum(record["cost_usd"] for record in records)
    model = scored[0]["model"] if scored else "unknown"
    provider = scored[0]["provider"] if scored else "unknown"

    latencies = sorted(record["latency_ms"] for record in records if record["latency_ms"] > 0)
    median_latency = latencies[len(latencies) // 2] if latencies else 0.0
    findings_by_judge = sum(record["judge_findings"] or 0 for record in scored)
    findings_by_rules = sum(record["deterministic_findings"] for record in scored)

    figures = [
        Figure(
            "Judge returned a verdict",
            Estimate(len(scored), len(records) or 1),
            "calls that produced a parsable CritiqueReport",
        ),
        Figure(
            "Judge produced at least one finding",
            Estimate(sum(1 for r in scored if (r["judge_findings"] or 0) > 0), len(scored) or 1),
            f"median latency {median_latency:,.0f} ms",
        ),
        Figure(
            "Agreement with the deterministic Critic",
            Estimate(len(agree), len(scored) or 1),
            "same passed/blocked verdict — see the asymmetry note",
        ),
    ]

    # Recomputed cost per call is worth publishing: a figure whose price is not stated cannot be
    # budgeted for, and an evaluation that costs more than it looks is one nobody re-runs.
    limitations.append(
        f"Findings raised: {findings_by_judge} by the judge across {len(scored)} clause(s), "
        f"{findings_by_rules} by the deterministic rules over the same clauses. "
        f"Median latency {median_latency:,.0f} ms; total cost ${total_cost:.4f}."
    )

    expected = ["passed" if record["deterministic_passed"] else "blocked" for record in scored]
    predicted = ["passed" if record["judge_passed"] else "blocked" for record in scored]

    disclosure = Disclosure(
        fixture=f"deterministic sample of {len(records)} clause(s) from data/corpus/cuad_v1.json",
        sample_size=len(scored),
        model=model,
        provider=provider,
        cost_usd=total_cost,
        limitations=limitations,
        expert_reviewed=False,
        provenance="bundled corpus, sampled deterministically",
    )
    return EvaluationReport(
        disclosure=disclosure,
        figures=figures,
        class_scores=class_scores(expected, predicted),
        generated_by="scripts/eval_judge.py",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=16, help="documents to judge")
    parser.add_argument("--markdown", type=pathlib.Path, default=pathlib.Path("docs/judge-eval.md"))
    parser.add_argument("--json", type=pathlib.Path, default=pathlib.Path("docs/judge-eval.json"))
    args = parser.parse_args(argv)

    records, limitations = measure(args.limit)
    if not records:
        print("  no calls were made: " + "; ".join(limitations), file=sys.stderr)
        return 1

    rendered = report(records, limitations)
    print(rendered.render())

    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.write_text(rendered.render() + "\n", encoding="utf-8")
    args.json.write_text(json.dumps(rendered.as_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"\nwritten to {args.markdown} and {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
