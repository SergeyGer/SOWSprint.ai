# Local model qualification (FIN-505)

Cloud against local inference on the same task, on the NUC. Measured 2026-12-11.

---

## The hardware and the models

| | |
| :-- | :-- |
| Host | **NUC-MINI** — 12 cores, 47 GB RAM (45 available) |
| Runtime | Ollama, models already pulled |
| Context | `qwen2.5:32b-instruct` 32 768 tokens, Q4_K_M |

| Model | Size | Quantisation |
| :-- | --: | :-- |
| `qwen2.5:7b-instruct` | 4.7 GB | Q4 |
| `qwen2.5:32b-instruct` | 19 GB | Q4_K_M |
| `nomic-embed-text` | 274 MB | embeddings |

## The task

One contradiction: the claim says records are deleted within **24 months**, the evidence says **12**.
The answer must be `contradicted` with a rationale — the same task the cloud judge was given.

## The measurements

| Model | Wall time | Tokens | Throughput | Verdict |
| :-- | --: | --: | --: | :-- |
| `qwen2.5:7b-instruct` | **14.4 s** | 67 | **10.5 tok/s** | `contradicted` ✓ |
| `qwen2.5:32b-instruct` | **65.2 s** | 72 | **2.3 tok/s** | `contradicted` ✓ |
| cloud judge (`gpt-6.1-terra`) | ~8 s | ~350 | — | `contradicted` ✓ |

**All three reach the same verdict.** The 7b model is the practical local choice: 4.5× faster than the 32b
and 4.5× the throughput, at 4.7 GB instead of 19 GB.

These figures reproduce the earlier baseline measurements (7b 10.3 tok/s, 32b 2.4 tok/s), so they are a
property of the hardware rather than of one run.

## What this does and does not establish

| Establishes | Does not establish |
| :-- | :-- |
| Local inference works on this NUC | quality on the **full** frozen evaluation set |
| Both local models reach the right verdict on one task | that they match the cloud model across 240 claims |
| The 7b is the practical profile | behaviour under concurrent load |

**One task is a smoke test, not a qualification.** The specification asks for the frozen evaluation set,
and this is the first executed measurement toward it — not the completed table.

## The smallest qualified model, so far

`qwen2.5:7b-instruct`: 4.7 GB, 10.5 tok/s, correct on the first contradictory case. It is the candidate for
the Fully Local profile, pending the full-set run.

## Honest status

**FIN-505 remains open.** The paired full-set comparison (`qwen2.5:7b` and `32b` against the cloud model
across the frozen claims, with extraction, verdict and citation correctness scored separately) has not
been run.
