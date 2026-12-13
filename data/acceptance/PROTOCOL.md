# Acceptance protocol (RAG-113)

**Frozen before any run.** The point of freezing is that the metrics cannot be chosen after seeing the
result — the defect that produced a published 0.71 on a corpus the thresholds were tuned on, against an
honest held-out 68.8%.

`protocol.json` SHA-256: `e9f4675f482e41904be759c4bd65f45c3f226a6664ced3f07d9ab406f605d120`

Any change after the first run requires a new `protocol_version` and a **full** re-run. A partial re-run is
not acceptance evidence.

---

## Dataset

| | |
| :-- | :-- |
| Split | dev 30 · **test 60** |
| Independence | document families must not appear in the existing frozen benchmark |
| `NOT_FOUND` | subject **provably absent**, recorded in the case rationale |
| `REQUIRES_REVIEW` | **partial** evidence, recorded in the case rationale |
| Separation rule | the two are authored separately, **never relabelled from one another** |
| Review | two reviewers per case; disagreements adjudicated; adjudicator recorded |

The last two rows exist because the current corpus cannot separate `NOT_FOUND` from `REQUIRES_REVIEW` —
measured three ways on #187, with the two classes indistinguishable on every evidence-side feature. The new
dataset separates them **by construction**, which is the only way to learn whether the verifier can.

## Metrics

**Primary:** verdict macro-F1. Accuracy is never reported as primary.

**Always reported:** per-class precision, recall, F1 and the full confusion matrix. **95% Wilson interval**
for every proportion.

**Secondary:** Recall@10, citation precision, extraction recall, false-supported rate, fabricated accepted
citations in the negative controls.

## Targets

| Metric | Required |
| :-- | :-- |
| Retrieval Recall@10 | ≥ 0.90 |
| Citation precision | ≥ 0.95 |
| Claim extraction recall | ≥ 0.90 |
| **Verdict macro-F1** | **≥ 0.80** |
| False-supported rate | ≤ 0.05 |
| Fabricated accepted citations | = 0 |
| `NOT_FOUND` recall | **owner approval required before the run** |

## What may not be claimed until it passes

Any macro-F1 from the tuning corpus; any accuracy figure; any result measured on a subset smaller than the
frozen 60-case test split.

## Regression comparison

The existing benchmark (`data/golden/claims.jsonl`) is **never modified** and is reported alongside as a
regression figure — not as acceptance.
