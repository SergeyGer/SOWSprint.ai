# Reviewer Assistance Mode — acceptance protocol v3

A **separate, versioned protocol** for the restricted product profile. The original six-class protocol is
unchanged and its status remains **NOT ACCEPTED**.

`protocol-reviewer-assistance.json` SHA-256: `503103fc10d49d17f43ae2222fba9ff7e6305dfa7fcd7db08681ef47dcea42a7`

---

## The mapping

| Internal verdict | User-facing verdict |
| :-- | :-- |
| SUPPORTED | Supported |
| CONTRADICTED | Contradicted |
| CONFLICTING_EVIDENCE | Conflicting evidence |
| NOT_FOUND | **Manual review required** |
| REQUIRES_REVIEW | **Manual review required** |
| NOT_APPLICABLE | Not applicable |

**A presentation layer, not a change to the model.** `NOT_FOUND` and `REQUIRES_REVIEW` are shown together
because both require the same reviewer action — **not because this programme established that they are the
same finding.** It measured that they cannot be separated reliably on current data, and the internal status,
evidence and diagnostic reason codes are preserved verbatim for research and troubleshooting.

Operational states — retrieval failure, unavailable service, invalid assessment — are **not verdicts**. They
are shown as an operational error and never silently converted into a missing-evidence finding.

## Thresholds

| Metric | Minimum |
| :-- | --: |
| Five-class macro-F1 | ≥ 0.80 |
| Manual Review Required recall | ≥ 0.90 |
| Manual Review Required precision | ≥ 0.80 |
| CONTRADICTED recall | ≥ 0.80 |
| CONTRADICTED precision | ≥ 0.80 |
| False-supported rate | ≤ 5% |
| Retrieval Recall@10 | ≥ 90% |
| Citation precision | ≥ 95% |
| Claim extraction recall | ≥ 90% |
| Fabricated accepted citations | 0 |
| Cross-customer data leakage | 0 |
| Unapproved live provisioning | 0 |

## Development result (NOT acceptance)

| Metric | Result | Target | Met |
| :-- | --: | --: | :-- |
| Five-class macro-F1 | **0.880** | 0.80 | ✅ |
| Manual Review recall | **0.93** | 0.90 | ✅ |
| Manual Review precision | **1.00** | 0.80 | ✅ |
| False-supported | **4.0%** | ≤5% | ✅ |
| CONTRADICTED recall | **0.60** | 0.80 | ❌ |
| CONTRADICTED precision | 0.75 | 0.80 | ❌ |

**Two criteria are unmet on development data, so the independent acceptance run is not justified yet.**

## Rules

Tuning against held-out results, retroactive criteria changes, and presenting development figures as
acceptance evidence are all forbidden. Manual Review Required is never approval and never authorisation for
live provisioning.
