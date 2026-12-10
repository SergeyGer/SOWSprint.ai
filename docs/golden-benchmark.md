# Golden benchmark: measured against the deterministic verifier

DATA-404 (#128). 240 labelled claims over the generated customer corpus.

## Disclosures

- **reviewers:** 1
- **independent_review:** False
- **note:** The labels were generated from the corpus parameter matrix by one reviewer, not labelled independently by two. The specification allows this only if the benchmark says so, and this field is that statement. Agreement between machines and these labels measures whether a verifier reaches the designed conclusion; it does not measure legal correctness.
- **derived_from:** the generated synthetic customer corpus (DATA-402)
- **split_unit:** document family — a family is wholly inside one split, so no paraphrase of a training case can appear in the test set
- **counts:** SUPPORTED 80, CONTRADICTED 55, NOT_FOUND 45, CONFLICTING_EVIDENCE 25, REQUIRES_REVIEW 20, NOT_APPLICABLE 15
- **split_counts:** train 144, dev 48, test 48
- **leakage:** none

## What was measured

The **real** `verify_claim` path, over a lexical retriever built from the corpus. No model is
called and nothing is mocked: the claim goes in, the verifier's rules decide, the verdict comes
out.

- Cases: **240** · correct: **92** (38.3%)
- Evidence document recovered: **175/180**

## Per-class scores

| Class | Support | Predicted | Precision | P interval | Recall | R interval | F1 |
| :-- | --: | --: | --: | :-- | --: | :-- | --: |
| CONFLICTING_EVIDENCE | 25 | 0 | 0.00 | [0.000, 1.000] | 0.00 | [0.000, 0.133] | 0.00 |
| CONTRADICTED | 55 | 58 | 0.21 | [0.123, 0.328] | 0.22 | [0.129, 0.344] | 0.21 |
| NOT_APPLICABLE | 15 | 0 | 0.00 | [0.000, 1.000] | 0.00 | [0.000, 0.204] | 0.00 |
| NOT_FOUND | 45 | 3 | 1.00 | [0.439, 1.000] | 0.07 | [0.023, 0.179] | 0.12 |
| REQUIRES_REVIEW | 20 | 69 | 0.26 | [0.172, 0.375] | 0.90 | [0.699, 0.972] | 0.40 |
| SUPPORTED | 80 | 110 | 0.54 | [0.444, 0.627] | 0.74 | [0.632, 0.821] | 0.62 |

**Macro-F1 across 6 classes: 0.23.**

## Confusion matrix

| Expected ↓ / Predicted → | CONTRADICTED | NOT_FOUND | REQUIRES_REVIEW | SUPPORTED |
| :-- | --: | --: | --: | --: |
| **CONFLICTING_EVIDENCE** | 25 | 0 | 0 | 0 |
| **CONTRADICTED** | 12 | 0 | 0 | 43 |
| **NOT_APPLICABLE** | 0 | 0 | 15 | 0 |
| **NOT_FOUND** | 0 | 3 | 36 | 6 |
| **REQUIRES_REVIEW** | 0 | 0 | 18 | 2 |
| **SUPPORTED** | 21 | 0 | 0 | 59 |

## What the matrix shows

**Retrieval is not the problem: 175 of 180 evidence documents were offered.** The verifier
finds the right passage and then decides badly about it.

`CONFLICTING_EVIDENCE` and `NOT_APPLICABLE` are never predicted correctly — **by construction**:
the verifier has five statuses and neither verdict has a counterpart among them. That is a
finding about the verifier's class space, not a scoring accident.

`NOT_FOUND` is precise and almost never recalled (P 1.00, R 0.07): when the verifier says
nothing was found it is right, but it says so for three cases out of forty-five and calls the
rest `unsupported`. **`unsupported` has become the bin everything uncertain falls into** — it
absorbs 69 predictions against 20 true cases.

## Split

| Split | Cases | Correct |
| :-- | --: | --: |
| train | 144 | 58 (40.3%) |
| dev | 48 | 18 (37.5%) |
| test | 48 | 16 (33.3%) |

The split is by **document family**: a family is wholly inside one split, so no paraphrase of a
training case can appear in the test set.

## What this does not say

- The labels have **one reviewer**, generated from the corpus parameter matrix; independent
  review would be two people and agreement statistics.
- Agreement with these labels measures whether the verifier reaches the **designed** conclusion.
  It does not measure legal correctness.
- The retriever is lexical. A weaker retriever lowers recall and a stronger one raises it; the
  number below belongs to this pipeline, not to the verifier in isolation.
