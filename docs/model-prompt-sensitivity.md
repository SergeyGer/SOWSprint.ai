# Prompt sensitivity: the same model scored 81.1% and 74.4%

FIN-505, third measurement. The point of this page is that **a single run of this harness is not a stable
number**, and the first two figures were not comparable.

---

## Three runs, one model, one dataset

`qwen2.5:7b-instruct` · 180 claims with evidence · temperature 0 · $0.

| Run | Prompt shape | Correct |
| :-- | :-- | --: |
| A | three labels offered | 134/180 (74.4%) |
| B | **all five labels offered** | **146/180 (81.1%)** |
| C | **all five labels, all sources passed** | 134/180 (74.4%) |

**Run B and run C differ only in the prompt.** The model did not change; the question did.

## Run C is the most faithful to the task, and it scores lowest

| Expected → predicted | A | B | C |
| :-- | --: | --: | --: |
| `SUPPORTED → SUPPORTED` | 80 | 80 | **80** |
| `CONTRADICTED → CONTRADICTED` | 54 | 54 | **54** |
| `REQUIRES_REVIEW → REQUIRES_REVIEW` | 0 | **12** | 0 |
| `CONFLICTING_EVIDENCE → CONFLICTING_EVIDENCE` | 0 | 0 | 0 |
| `CONFLICTING_EVIDENCE → CONTRADICTED` | 0 | 0 | **25** |

`SUPPORTED` and `CONTRADICTED` are **stable at 80/80 and 54/55 across all three prompts**. Those two
results are real.

Everything else moved with the wording, which means it was measuring the prompt.

## The two harness defects are now fixed, and the picture is worse, not better

**Fixed:** every label is offered (run B), and every source is passed (run C).

**Revealed as a genuine model limitation:** with multiple sources, `CONFLICTING_EVIDENCE` is predicted as
`CONTRADICTED` **25 times out of 25**. The model sees two sources disagreeing and calls it a contradiction.
That is a defensible reading of the facts and the wrong label for the product, but it is no longer the
harness's fault — **the failure survived the fix**, which is how a harness defect is distinguished from a
model limit.

**Revealed as prompt dependence:** `REQUIRES_REVIEW` scored 12/20 in run B and 0/20 in run C. The run-B
prompt happened to be shaped in a way that helped. **81.1% is not a robust figure and is not the headline.**

## What the release should say

| Claim | Supported by the evidence? |
| :-- | :-- |
| The local model is reliable on `SUPPORTED` and `CONTRADICTED` | **Yes** — 80/80 and 54/55 under three different prompts |
| The local model detects conflicting evidence | **No** — 0/25 under a faithful prompt |
| The local model's overall accuracy is ~81% | **No** — 74.4% under two prompts, 81.1% under one |
| A local model can replace the deterministic verifier | **No** — it fails exactly where the verifier's rules are careful |

The last row is the useful one: **the model adds nothing where the verifier is already right, and is wrong
where the verifier's conflict rules are careful.** That is an argument against swapping them, and it is a
conclusion the project could not have reached without fixing its own questions first.
