# Controlled experiments A–D: development results

Three bounded iterations, as the directive allows. Identical claims, source snapshots and metric
definitions; only the configuration differs. **All figures are the development split.** The
acceptance split has not been run.

**Best development macro-F1: 0.726 (configuration D), not 0.706 (configuration B).**

| Config | Macro-F1 | not_found R/P | requires_review R/F1 | False-supported |
| :-- | --: | --: | --: | --: |
| A — lexical verifier | 0.693 | 1.00 / 0.57 | 0.00 / 0.00 | 4.0% |
| B — component decomposition (any partial) | 0.706 | 0.25 / 0.50 | 0.57 / 0.47 | 4.0% |
| C — component decomposition (material only) | 0.660 | 0.62 / 0.46 | 0.00 / 0.00 | 4.0% |
| D — one-word sufficiency question | 0.726 | 0.88 / 0.58 | 0.14 / 0.22 | 4.0% |

## What each iteration established

**D** proved a bounded, advisory model signal can move `requires_review` off zero without touching any
deterministic safeguard — but recovered only 1 of 7 cases.

**B** made the class genuinely measurable for the first time: `requires_review` recall **0.57**,
the closest any configuration has come to the 0.75 gate. It paid for that with `not_found` recall
(1.00 → 0.25) because 'any component partial' treats a partial condition as insufficiency.

**C** tested the obvious repair — re-route only on a partial **subject or action** — and **failed**:
3 cases re-routed, none of them truly `requires_review`. The model's component marks do not align with
the material components the rule needs.

## Root cause, as measured

The component order the model returns is not the component structure the claim has. Across B and C the
same assessments produced 10 re-routes under one mapping and 3 under another, with the true
`requires_review` cases split between them. **The bottleneck is the assessment's fidelity, not the
mapping rule.**

## What was not done, and must be said plainly

* no configuration reached **macro-F1 0.80** (best 0.726, configuration D; B reached 0.706);
* no configuration reached **requires_review recall 0.75** (best 0.57, configuration B) without destroying `not_found`;
* **CONTRADICTED recall remains 0.60 against the 0.80 macro bar** and stays in the remediation register.
* the model is a **7b one-shot question**, not a trained NLI model — the specification contemplated
  'an appropriate LLM or NLI model', and a stronger assessor is the untried lever;
* **no acceptance run was made** and none of these figures is acceptance evidence.

## The decision this requires

Three iterations did not establish a reliable distinction. The options, stated honestly:

1. a **stronger semantic assessor** (32b local model, or a purpose-built NLI model) with the same
   decomposition — the untried lever, and the only one that addresses the measured bottleneck;
2. **more `REQUIRES_REVIEW` development cases built from genuine partial evidence**, to test whether
   the class is separable at all before investing in an assessor;
3. **accept the product consequence**: if `requires_review` cannot be separated reliably, the honest
   output is one 'cannot decide' verdict — a smaller claim than the current six-class promise.

**No verdict class was removed, no threshold lowered, and the acceptance dataset untouched by tuning.**
