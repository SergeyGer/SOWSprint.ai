# Cloud vs local model qualification (FIN-505)

Same frozen claims, same prompt, temperature 0, same output constraint. The only variable is the model.

---

> **Read `docs/model-prompt-sensitivity.md` first.** The 81.1% figure below is prompt-dependent: the same
> model scores 74.4% under a faithful prompt. Only the per-class `SUPPORTED` and `CONTRADICTED` results
> held across all three prompt shapes.

## The full run: local model on all 180 claims with evidence

`qwen2.5:7b-instruct` on the NUC, 180 claims, **162.2 s** (0.90 s per claim), **$0** — **with all five
labels offered**.

| Expected → predicted | Count |
| :-- | --: |
| `SUPPORTED → SUPPORTED` | **80 / 80** |
| `CONTRADICTED → CONTRADICTED` | **54 / 55** |
| `CONTRADICTED → SUPPORTED` | 1 |
| `REQUIRES_REVIEW → REQUIRES_REVIEW` | **12 / 20** |
| `REQUIRES_REVIEW → SUPPORTED` | 6 |
| `REQUIRES_REVIEW → NOT_FOUND` | 2 |
| `CONFLICTING_EVIDENCE → SUPPORTED` | 25 |

**146 / 180 correct (81.1%)** — above the deterministic verifier's 76.2% on the full 240.

## Two harness defects, found in that order

**First:** the prompt offered only three labels, so `CONFLICTING_EVIDENCE` and `REQUIRES_REVIEW` could not
be answered at all. Those rows measured the question, not the model. With all five offered,
`REQUIRES_REVIEW` went from 0/20 to **12/20**.

**Second, and still open:** the prompt passes **one** evidence passage. `CONFLICTING_EVIDENCE` is by
definition a disagreement *between sources*, so a model given a single source cannot detect it. That 25-row
zero is a harness limitation with the same shape as the first — **a benchmark reporting a failure that was
its own question** — and it is not yet fixed.

## The earlier paired sample

| Model | Correct | Wall | Cost |
| :-- | --: | --: | --: |
| `qwen2.5:7b-instruct` (NUC) | 9/12 | 17.0 s | $0 |
| `gpt-6.1-terra` (cloud) | 9/12 | 41.1 s | $0.0011 |

**9/12 vs 9/12 is one claim from a tie and one from a reversal** — a qualification signal, not a ranking.

## Against the deterministic verifier

| System | `SUPPORTED` | `CONTRADICTED` |
| :-- | :-- | :-- |
| deterministic verifier | 0.93 recall | 0.91 recall |
| local 7b (this run) | **80/80** | **54/55** |

**The local model is not the weak component.** The deterministic verifier's own `NOT_FOUND` recall of 0.07
remains the weakest result in the project, and the local model does not fix it — it produces `NOT_FOUND`
for 14 of 20 `REQUIRES_REVIEW` cases, which is a different error, not an absence of one.

## What is still not established

| Not established | Why |
| :-- | :-- |
| A four-label run | the prompt defect above; needs re-running with every class offered |
| The 32b model on the full set | measured once at 2.3 tok/s |
| Extraction and citation correctness | only verdicts were scored |
| Concurrent load | measured one call at a time |
| A ranking against the cloud model | the samples taken do not separate them |

## Reproducing it

The claims are the frozen dataset (`data/golden/FROZEN.json`), so the sample is a function of the corpus
rather than of what happened to be available. The local run is a single `ollama /api/generate` loop over
the claims file.
