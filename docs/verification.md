# Verification: checking claims against evidence

The verification subgraph. RAG-103B (#67).

---

## The rule everything else follows from

**No claim is ever "supported" by default.**

The failure mode of a verification system is not that it says nothing — it is that it says
"supported" because nothing contradicted the claim. A missing liability cap then passes, with no
error, a green report card, and a contract nobody checked.

So every claim receives an explicit status, and the status set has no comfortable default:

| Status | Meaning |
| :-- | :-- |
| `supported` | evidence was found and it backs the claim |
| `contradicted` | evidence was found and it says something different |
| `unsupported` | evidence was found but does not address the claim |
| `missing_evidence` | nothing was retrieved — the claim is **not** presumed true |
| `stale` | evidence belongs to a document version that is no longer current |

## Coverage, measured three ways

They fail differently, so they are reported separately.

| Figure | What it catches |
| :-- | :-- |
| **Claim coverage** | how many claims reached a verdict at all |
| **Key coverage** | how many *mandatory* claims are supported — a document can have 90% of its claims covered and still be missing the one that binds it |
| **Role coverage** | separately for obligations, conditions and **exceptions** |

Exceptions are the ones that get lost: they are shorter, they sit in subordinate clauses, and a
search for the obligation finds the obligation, not the thing that limits it.

Thresholds default to 0.80 / 0.90 / 0.70 and are **recorded in the report**, so a reader knows what
"passed" meant rather than inferring it.

## How a claim is judged

No model. Two measurements, both crude and both honest about it:

**Support** — the share of the claim's terms (actor, action, object) that appear in the evidence.
Recall-oriented: evidence that says *more* than the claim is still evidence for it. Below the
threshold the verdict is `unsupported`, never `supported`.

**Contradiction** — a different quantity for the same obligation. "The Supplier shall pay within
30 days" against "…within 60 days" is a contradiction. Two unrelated durations in one clause are
not, so the party has to appear in the evidence as well.

Party names are stopwords when matching (every clause has one) but **not** when checking for a
contradiction — they are the only thing distinguishing two otherwise identical statements.

## Claims about absence

Absence cannot be established by a top-k search: failing to find something in the top six results
proves nothing. So an absence claim is checked by scanning the document under audit:

* the element **is** present → `contradicted`;
* the element is genuinely absent → `missing_evidence`, which is the honest name for "not proven".

It is never `supported`. A system that reports "no liability cap — supported" from a failed search
would be inventing a finding.

## Unclosed claims

Every claim receives a verdict. An unverifiable claim gets a status saying so; it is not dropped
from the report, because a report that silently omits what it could not check is worse than one that
admits it.

## What is not done

| Missing | Consequence |
| :-- | :-- |
| Regenerating claims when a clause changes | staleness is detectable through the payload's `source_hash`, but nothing re-runs extraction automatically |
| Semantic entailment | support is term overlap, not inference: a paraphrase with different words scores low and comes back `unsupported` — a false negative, deliberately preferred to a false positive |
| Evidence beyond the corpus | verification checks against the indexed corpus, not against external law |

## Defects found while building it

| Symptom | Cause |
| :-- | :-- |
| an unrelated clause was reported as contradicting a payment claim | party names (`client`, `supplier`) were stopwords, so the actor check had nothing to match and the contradiction fired on the duration alone |
| a test built an absence claim from text that contained the element | the test was wrong: an absence claim has to be built from a document that lacks it |
