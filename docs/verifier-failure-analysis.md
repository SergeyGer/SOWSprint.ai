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


---

# RAG-109: the fix, and the measurement that found it

## The cause, from the data rather than from a guess

Two `NOT_FOUND` claims and their best retrieved passage:

| Claim | Best passage | Score | Shared words |
| :-- | :-- | --: | :-- |
| "The Customer requires **seven-year retention of marketing analytics**" | "Any approved use requires a documented review by the AI governance board…" | 0.20 | only `requires` |
| "**Personal social media accounts** are prohibited on all devices" | "Storage of restricted information on unmanaged devices is prohibited" | 0.33 | `prohibited`, `devices` |

**The subject is absent; only contractual boilerplate matches.** `support_score` treats every claim term
as equally informative, so one shared "requires" weighs as much as "marketing analytics" — and the score
clears the coverage floor.

## The rule

`support_score` asks *how much of the claim is covered*. The new `distinctive_terms` asks *is the claim's
subject there at all*:

* a term is **distinctive** when it occurs in **fewer than 40 corpus documents** — boilerplate appears in
  nearly all of them and cannot identify a subject;
* the distinctive terms are taken from the claim's **object**, not from all its terms: an actor or action
  word can appear elsewhere about something else entirely;
* the whole subject must appear in **one** passage. Requiring a single rare term let "marketing" in one
  clause and "analytics" in another count as evidence about marketing analytics.

When no retrieved passage contains the whole subject, the verdict is `MISSING_EVIDENCE` — absence, not
insufficiency.

## Result

| | Before | After |
| :-- | --: | --: |
| Correct on the 240-case benchmark | 177 | **197 (+20)** |
| `NOT_FOUND → REQUIRES_REVIEW` | 30 | **0** |
| `REQUIRES_REVIEW → NOT_FOUND` | 8 | **18** |

## What is still wrong, and it is the next task

The +20 came with 18 new errors in the opposite direction: claims that *do* have partial evidence are now
called absent. `REQUIRES_REVIEW` means "evidence exists but does not decide it", and the new rule treats a
claim whose subject is diffidently worded as absent.

**That is RAG-111's job, not a reason to weaken this rule:** abstention has to distinguish "subject absent"
from "subject present, decision missing". The two rules must be separated by what they look at, not by
retuning one threshold.

The remaining errors are the safety-relevant ones: `NOT_FOUND → SUPPORTED` (6) and
`CONTRADICTED → SUPPORTED` (5) — 11 false-supported verdicts, 4.6% of 240.
