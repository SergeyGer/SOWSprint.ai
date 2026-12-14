# Acceptance protocol (RAG-113) — v2, owner-approved

**Frozen before any run.** The point of freezing is that the metrics cannot be chosen after seeing the
result — the defect that produced a published 0.71 on the corpus its thresholds were tuned on, against an
honest held-out 68.8%.

`protocol.json` SHA-256: `1477d3b46dd2a0a7f28ea61dc8dde00d1dc40a91b3aaadc185baad40558b9c94`

**Approved 2026-12-13.** Minimums are mandatory release acceptance criteria; targets are improvement
objectives. They are not adjusted after observing results.

---

## Approved thresholds

| Metric | Minimum | Target |
| :-- | --: | --: |
| NOT_FOUND recall | **≥ 0.80** | ≥ 0.90 |
| NOT_FOUND precision | **≥ 0.80** | ≥ 0.90 |
| REQUIRES_REVIEW recall | **≥ 0.75** | ≥ 0.85 |
| Verdict macro-F1 | **≥ 0.80** | ≥ 0.90 |
| False-supported rate | **≤ 0.05** | ≤ 0.02 |
| Retrieval Recall@10 | **≥ 0.90** | ≥ 0.95 |
| Citation precision | **≥ 0.95** | ≥ 0.98 |
| Claim extraction recall | **≥ 0.90** | ≥ 0.95 |
| Cross-customer data leakage | **0** | 0 |
| Fabricated accepted citations | **0** | 0 |

## Dataset composition (90 new cases)

| Verdict | Test | Dev |
| :-- | --: | --: |
| SUPPORTED | 10 | 5 |
| CONTRADICTED | 10 | 5 |
| NOT_FOUND | 15 | 8 |
| REQUIRES_REVIEW | 15 | 7 |
| CONFLICTING_EVIDENCE | 5 | 3 |
| NOT_APPLICABLE | 5 | 2 |
| **Total** | **60** | **30** |

`NOT_FOUND` means **verifiable absence of relevant evidence within the authorised corpus snapshot** — not a
retrieval failure and not an unavailable service.

## Review methodology, disclosed

| | |
| :-- | :-- |
| Human reviewers | **1** |
| AI-assisted critical review | **yes** |

AI-assisted review is recorded as such. **It is not described as independent human validation or legally
validated ground truth.** Disagreements are logged and disputed cases are marked for optional human review.

## Execution integrity

- unavailable services and failed executions are **NOT RUN**, never converted into `NOT_FOUND` verdicts
  and never counted as successful tests;
- manifest and checksums frozen before the run; model versions, prompts, thresholds and retrieval
  configuration recorded with the run;
- full confusion matrix, per-class P/R/F1, absolute counts, confidence intervals and false-supported rate;
- **accuracy is never substituted for macro-F1**;
- if the run fails, the original results are preserved and remediation continues on development data.

## Amendment rule

Any change after the first run requires a new `protocol_version` and a **full** re-run. A partial re-run is
not acceptance evidence.
