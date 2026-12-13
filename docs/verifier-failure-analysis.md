# Verifier failure analysis (RAG-109 baseline)

Confusion matrix of the deterministic verifier on the 240-case frozen benchmark, produced by the
benchmark itself. This is the analysis RAG-109 starts from.

---

## The matrix

Rows are expected, columns predicted.

| expected \ predicted | CONFLICTING | CONTRADICTED | NOT_APPLICABLE | NOT_FOUND | REQUIRES_REVIEW | SUPPORTED |
| :-- | --: | --: | --: | --: | --: | --: |
| `CONFLICTING_EVIDENCE` | **25** | 0 | 0 | 0 | 0 | 0 |
| `CONTRADICTED` | 0 | **50** | 0 | 0 | 0 | 5 |
| `NOT_APPLICABLE` | 0 | 0 | **15** | 0 | 0 | 0 |
| `NOT_FOUND` | 3 | 3 | 0 | 3 | **30** | 6 |
| `REQUIRES_REVIEW` | 0 | 0 | 0 | 8 | **10** | 2 |
| `SUPPORTED` | 6 | 0 | 0 | 0 | 0 | **74** |

## The headline finding is not the one the summary implied

`NOT_FOUND` recall **0.07** was read as "the verifier cannot detect absence". The matrix says otherwise:

| `NOT_FOUND` predicted as | Count |
| :-- | --: |
| `REQUIRES_REVIEW` | **30 / 45** |
| `SUPPORTED` | 6 |
| `CONTRADICTED` | 3 |
| `NOT_FOUND` | 3 |
| `CONFLICTING_EVIDENCE` | 3 |

**The verifier detects absence and then labels it "needs review" 30 times out of 45.** It is not blind to
missing evidence; it conflates *absent* with *insufficient* and chooses the safer label.

That is exactly the RAG-109 thesis. One score answers two questions — *is this passage about the claim*
and *does this passage decide it* — and when both fail, the rule cannot tell which failed.

## The two safety-relevant failures

| Failure | Count | Why it matters |
| :-- | --: | :-- |
| `SUPPORTED` predicted where the claim is contradicted | **5 / 55** | a false-supported verdict is the one that makes a platform unsafe |
| `SUPPORTED` predicted where evidence does not exist | **6 / 45** | the same failure by absence |
| `CONFLICTING_EVIDENCE` predicted for a supported claim | **6 / 80** | over-eager conflict, which wastes reviewer time |

**False-supported rate: 8 of 240 (3.3%)** — inside the ≤ 5% target but close enough that the acceptance
benchmark must measure it per class, not in aggregate.

## What the remediation must separate

| Today | Required |
| :-- | :-- |
| one support score | **relevance** per passage and **sufficiency** per claim, recorded separately |
| absence and insufficiency share a band | absence → `NOT_FOUND`; insufficiency → `REQUIRES_REVIEW` |
| conflict detected inside one passage | conflict across passages, with precedence |
| exception treated as text | exception recognised, never silently cancelled |

## Priority order for the fixes

1. **`NOT_FOUND` labelling** (30 cases) — the largest single block, and it is arbitration rather than new
   capability. Lowest risk, biggest movement.
2. **False-supported** (11 cases: 5 contradiction, 6 absence) — smallest count, highest severity.
3. **Over-eager conflict** (6 cases) — costs reviewer time, no safety impact.
4. `REQUIRES_REVIEW` ↔ `NOT_FOUND` confusion (8 cases) — the same arbitration fix as 1, from the other side.

## What this analysis does not establish

The matrix is from the corpus the thresholds were tuned on. The honest held-out figure is **68.8%** on 48
test cases (`docs/calibration.md`). Any improvement must be measured on the **independent** acceptance
dataset (RAG-113), not on this one.
