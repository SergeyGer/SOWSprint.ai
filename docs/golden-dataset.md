# The golden benchmark

DATA-404 (#128). 240 labelled claims over the generated customer corpus.

---

## What it is

A benchmark, not a fixture. Each case states a claim, the verdict a careful reader should reach, and
the **exact spans** that justify it. The claims are derived from the generated corpus, so the answer
is known because the corpus was built from a parameter matrix — not because somebody wrote a label
next to a sentence.

## The targets, met exactly

| Verdict | Target | Delivered |
| :-- | --: | --: |
| SUPPORTED | 80 | **80** |
| CONTRADICTED | 55 | **55** |
| NOT_FOUND | 45 | **45** |
| CONFLICTING_EVIDENCE | 25 | **25** |
| REQUIRES_REVIEW | 20 | **20** |
| NOT_APPLICABLE | 15 | **15** |
| **Total** | **240** | **240** |

## The split is by document family

60 / 20 / 20 — **144 / 48 / 48**.

A family is wholly inside one split, so **no paraphrase of a training case can appear in the test
set**. Splitting claims rather than families is the standard way to publish a split that measures
memorisation.

```
leakage: none
```

## The measurement: the verifier's F1 0.23 is real

The **real** `verify_claim` path runs over a lexical retriever built from the corpus. No model is
called and nothing is mocked.

| Figure | Value |
| :-- | --: |
| Cases correct | 92 / 240 (**38.3%**) |
| **Evidence document recovered** | **175 / 180 (97.2%)** |
| **Macro-F1 across 6 classes** | **0.23** |

**The previously published 0.23 was not a fixture artefact — it reproduces on a 240-case benchmark
over a real corpus.**

### Per class

| Class | Support | Precision | Recall | F1 |
| :-- | --: | --: | --: | --: |
| SUPPORTED | 80 | 0.54 | 0.74 | 0.62 |
| CONTRADICTED | 55 | 0.21 | 0.22 | 0.21 |
| NOT_FOUND | 45 | **1.00** | **0.07** | 0.12 |
| REQUIRES_REVIEW | 20 | 0.26 | **0.90** | 0.40 |
| CONFLICTING_EVIDENCE | 25 | 0.00 | 0.00 | 0.00 |
| NOT_APPLICABLE | 15 | 0.00 | 0.00 | 0.00 |

### What the numbers say

**Retrieval is not the problem.** 175 of 180 evidence documents were offered; the verifier finds the
right passage and then decides badly about it.

**`unsupported` has become the bin everything uncertain falls into** — 69 predictions against 20 true
cases. `NOT_FOUND` is precise and almost never recalled (P 1.00, R 0.07): when the verifier says
nothing was found it is right, but it says so for three cases out of forty-five and calls the rest
`unsupported`.

**`CONFLICTING_EVIDENCE` and `NOT_APPLICABLE` are never predicted — by construction.** The verifier
has five statuses and neither verdict has a counterpart among them. That is a finding about the
verifier's class space, not a scoring accident.

## A defect in the harness, found and fixed

The first run reported macro-F1 **0.05** and evidence recovery 0/180. That was not the verifier: the
lexical retriever returned **dictionaries**, while the verifier reads attributes (`getattr(hit,
"text", "")`), so every passage arrived as an empty string and every claim scored 0% coverage.

Publishing 0.05 would have been a number about my harness presented as a number about the verifier.
The fix moved the figure to 0.23 and evidence recovery to 97.2%.

## Disclosure

| Fact | Value |
| :-- | :-- |
| Reviewers | **1** |
| Independent review | **no** |
| Derived from | the generated synthetic corpus |
| Split unit | document family |

The specification asks for two reviewers on held-out and disputed cases and allows a single reviewer
**only if the benchmark says so**. The `disclosure` block is that statement — it is generated into
every report, not written once into this page.

**Agreement with these labels measures whether the verifier reaches the designed conclusion. It does
not measure legal correctness.**

## Reproducing it

```bash
python scripts/eval_golden.py --write-dataset
```

Writes `data/golden/claims.jsonl` (the dataset), `docs/golden-benchmark.md` and `.json`.

## What is not done

| Missing | Consequence |
| :-- | :-- |
| Two independent reviewers | the labels have one; agreement statistics would need the second |
| Claim extraction P/R/F1 | the benchmark measures verdicts, not the extraction step |
| Span exactness as a figure | quotes are stored and tested; the metric is not yet published |
| The `Fully Local` mode run | the benchmark runs over the offline path only |
