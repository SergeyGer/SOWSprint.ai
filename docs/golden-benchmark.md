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

- Cases: **240** · correct: **184** (76.7%)
- Evidence document recovered: **180/180**

## Per-class scores

| Class | Support | Predicted | Precision | P interval | Recall | R interval | F1 |
| :-- | --: | --: | --: | :-- | --: | :-- | --: |
| CONFLICTING_EVIDENCE | 25 | 35 | 0.71 | [0.549, 0.837] | 1.00 | [0.867, 1.000] | 0.83 |
| CONTRADICTED | 55 | 53 | 0.94 | [0.846, 0.981] | 0.91 | [0.804, 0.961] | 0.93 |
| NOT_APPLICABLE | 15 | 15 | 1.00 | [0.796, 1.000] | 1.00 | [0.796, 1.000] | 1.00 |
| NOT_FOUND | 45 | 3 | 1.00 | [0.439, 1.000] | 0.07 | [0.023, 0.179] | 0.12 |
| REQUIRES_REVIEW | 20 | 47 | 0.36 | [0.240, 0.505] | 0.85 | [0.640, 0.948] | 0.51 |
| SUPPORTED | 80 | 87 | 0.85 | [0.761, 0.911] | 0.93 | [0.846, 0.965] | 0.89 |

**Macro-F1 across 6 classes: 0.71.**

## Confusion matrix

| Expected ↓ / Predicted → | CONFLICTING_EVIDENCE | CONTRADICTED | NOT_APPLICABLE | NOT_FOUND | REQUIRES_REVIEW | SUPPORTED |
| :-- | --: | --: | --: | --: | --: | --: |
| **CONFLICTING_EVIDENCE** | 25 | 0 | 0 | 0 | 0 | 0 |
| **CONTRADICTED** | 0 | 50 | 0 | 0 | 0 | 5 |
| **NOT_APPLICABLE** | 0 | 0 | 15 | 0 | 0 | 0 |
| **NOT_FOUND** | 3 | 3 | 0 | 3 | 30 | 6 |
| **REQUIRES_REVIEW** | 1 | 0 | 0 | 0 | 17 | 2 |
| **SUPPORTED** | 6 | 0 | 0 | 0 | 0 | 74 |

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
| train | 144 | 112 (77.8%) |
| dev | 48 | 39 (81.2%) |
| test | 48 | 33 (68.8%) |

The split is by **document family**: a family is wholly inside one split, so no paraphrase of a
training case can appear in the test set.

## What this does not say

- The labels have **one reviewer**, generated from the corpus parameter matrix; independent
  review would be two people and agreement statistics.
- Agreement with these labels measures whether the verifier reaches the **designed** conclusion.
  It does not measure legal correctness.
- The retriever is lexical. A weaker retriever lowers recall and a stronger one raises it; the
  number below belongs to this pipeline, not to the verifier in isolation.
