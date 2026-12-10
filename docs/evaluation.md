# Independent evaluation and observability

RAG-104 (#69).

---

## The gap this closes

The Roadmap has carried one gap since 2.1: **the cloud judge is not measured at all.** Everything the
project says about audit quality rests on the deterministic engine, and nothing says how the judge
behaves when a provider is configured.

This publishes what can be measured today, with the intervals that make it interpretable, and names
what cannot.

## The first run found the verifier is weak

Which is what an evaluation is for.

| Class | Support | Predicted | Precision | Recall | F1 |
| :-- | --: | --: | --: | --: | --: |
| `supported` | 90 | 135 | 0.67 | 1.00 | 0.80 |
| `contradicted` | 14 | 1 | 1.00 | **0.07** | 0.13 |
| `not_found` | 41 | 0 | **0.00** | **0.00** | **0.00** |
| `requires_review` | 32 | 41 | 0.00 | 0.00 | 0.00 |

**Macro F1: 0.23.** The deterministic verifier over-predicts `supported` (135 predictions for 90
true cases) and never predicts `not_found` at all.

That is not a surprise in hindsight — support is measured by term overlap, and a claim extracted from
a document will overlap with its own source text — but it is the kind of weakness that a narrative
report hides and a table with per-class counts exposes.

**It is recorded rather than fixed here**, because fixing it is a change to `rag/verification.py` and
this issue is about measuring, not about improving. The measurement is what makes the fix
answerable.

## A tautology caught before publication

The first version of the classification measured the fixture's **labels against themselves**. Every
cell was 1.00, the macro average was perfect, and it measured nothing.

A perfect table is not a strong result — it is the most misleading thing that can be published, and
the only reason it did not ship is that the measurement was read before it was committed. The
pipeline now runs each fixture claim through the real verifier.

## Every figure carries its interval

Intervals are 95% **Wilson score** intervals, not the normal approximation. At these sample sizes the
difference matters: the normal approximation reports zero width at p = 1, which is certainty from a
handful of observations. Wilson keeps a sensible width at 0 and 1 and stays inside [0, 1].

```
34 of 34    100.0%  [0.898, 1.000]     — not certainty
789 of 865   91.2%  [0.891, 0.929]
0 of 34       0.0%  [0.000, 0.102]     — not impossibility
```

## Disclosures are structural, not a paragraph

A number without its sample size, fixture and model is a claim with the evidence removed. The
disclosures live in the same object as the figures, so there is no path that emits one without the
other:

| Disclosed | Why |
| :-- | :-- |
| Fixture and provenance | which documents the figure rests on |
| Sample size | 177 claims, 32 documents |
| Model and provider | the deterministic engine, named |
| Cost | $0.0000 — a legitimate and informative answer |
| **Expert reviewed: no** | the labels were generated, not checked |

The last row is the one a reader most needs: the labels describe what the generator intended, not
what a lawyer would conclude.

## Macro averages are unweighted

A weighted average lets a large, easy class hide a small, broken one — and the small class is usually
the one the evaluation exists to check. Here `not_found` has 41 cases and a recall of zero; a
weighted average would have buried it under `supported`'s 90.

## Reproducing

```bash
python scripts/publish_eval.py
```

Deterministic engine, committed fixture, no network.

## The cloud judge, now measured

The gap this issue was created to close, and it needed credentials rather than code.

| Figure | Value | Interval |
| :-- | --: | :-- |
| Judge returned a parsable verdict | 24/24 | [0.862, 1.000] |
| Judge raised at least one finding | 19/24 | [0.595, 0.908] |
| **Agreement with the deterministic Critic** | **23/24** | [0.798, 0.993] |

Model **`gpt-6.1-terra`**, cost **$0.1072** for the sample, median latency 8 s.

### The comparison that makes the figure mean something

The same harness run against `claude-haiku-5-5` agreed with the rules **45.8%** of the time; against
`gpt-6.1-terra` it agrees **95.8%**. Two judges, one task, a difference of fifty points — which is
the reason the figure had to be measured rather than assumed.

### What it still does not say

Neither judge is compared with a lawyer. Agreement measures whether two automated readings of the
same text concur. That `gpt-6.1-terra` agrees with the rules is not evidence that the rules are
right — it may equally mean it inherited their blind spots.

## What is still not measured

| Missing | Why it matters |
| :-- | :-- |
| **Whether either judge is correct** | requires a human-labelled set, which does not exist yet |
| Held-out claim recall at chunker level | the figure published is claim counts in the held-out split, not retrieval recall |
| Node-level latency, retries and incomplete runs | telemetry records cost and retrieval; per-node latency is not instrumented |
| Independence of the judge | `judge_is_independent` exists as a setting; no figure measures whether it changes outcomes |

These are named because an evaluation that lists only what it covers is a sales document.
