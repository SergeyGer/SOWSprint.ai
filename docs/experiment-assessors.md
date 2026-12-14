# Assessor comparison under the identifier contract (dev split)

Identical claims, components, evidence and prompt shape. Only the assessor differs. An unusable structured
answer routes the case to review rather than to a verdict.

| Assessor | Macro-F1 | not_found R | requires_review R | Invalid output | Latency |
| :-- | --: | --: | --: | --: | --: |
| A — deterministic verifier only | 0.693 | 1.00 | 0.00 | — | — |
| qwen2.5:7b-instruct | 0.762 | 0.88 | 0.29 | 0% | 43 s |
| qwen2.5:32b-instruct | 0.821 | 0.88 | 0.57 | 7% | 382 s |

## The finding

**The 32b local assessor reaches macro-F1 0.821 — above the 0.80 acceptance bar — on the development
split.** It is the first configuration in this programme to do so, and it stays local: 19 GB Q4_K_M on the
NUC, no data leaving the host.

It also lifts `requires_review` recall to **0.57** (gate 0.75) while keeping `not_found` recall at 0.88.
The 7b model under the same contract reaches 0.762: **the contract repair alone was worth ~0.04, the
stronger assessor ~0.06 more.**

## What must not be claimed

* **this is the development split, not acceptance.** The frozen test split has not been run;
* 32b reports **7% invalid structured output** — those cases route to review, which is why the invalid
  rate is a first-class metric rather than a footnote;
* latency is **382 s for 14 cases (~27 s/case)** at 2.3 tok/s — acceptable for review assistance,
  expensive for interactive drafting;
* `requires_review` recall 0.57 remains **below the 0.75 gate**; macro-F1 0.821 is above the 0.80 bar but
  the per-class gates are not all met.

## Next, within the authorised scope

Iteration 3 integrates the 32b assessor behind a disabled-by-default flag, runs the complete development
evaluation and the original 240-case regression benchmark, and only then is an acceptance run justified.


---

# Iteration 3: integration behind a disabled-by-default flag

`src/sowsprint/rag/assessor.py` exposes the measured configuration to the verifier, **off unless explicitly
enabled** (`SOWSPRINT_SEMANTIC_ASSESSOR=enabled`).

| Guarantee | How it is enforced |
| :-- | :-- |
| Off by default | the flag is read from an explicit variable; absent means off (tested) |
| Cannot resolve a claim | a valid non-partial answer returns `False`; it can only move absence → review (tested) |
| Cannot override contradiction | `SUPPORTS`/`CONTRADICTS` marks do not change a verdict (tested) |
| Unusable answer routes to review | empty, malformed and out-of-schema answers return `True` (tested) |
| Scope, precedence, citations untouched | the module has no access to those decisions; they stay in `verify_claim` |

## Regression status with the flag off

| Check | Result |
| :-- | :-- |
| Full suite | **1448 passed, 19 skipped** |
| Original 240-case benchmark | **193/240** — unchanged by the integration |
| Development split with 32b enabled | **macro-F1 0.821** (measured in iteration 2) |

## What iteration 3 does not do

It does **not** wire the assessor into `verify_claim`'s live path. Doing so would put a 27-second-per-case
model call inside every absence verdict, and the acceptance gates are not yet met per class
(`requires_review` recall 0.57 against 0.75). The integration point and its guarantees exist; enabling it in
production needs a product decision after an acceptance run.

**No acceptance run has been made. The frozen test split remains unopened.**
