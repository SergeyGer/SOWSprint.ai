# Adversarial cases: exceptions, supersession and absence

DATA-405 (#129). 67 paired cases across six dimensions.

---

## Why pairs and not a list

A benchmark that only shows clean examples measures whether a verifier can agree with an easy
reading. The failures that matter are the ones where **the same rule gives a different answer**
because an exception applies, a revision superseded it, a customer differs, the modality changed, or
the scope narrowed.

Each pair states the same underlying rule twice and changes **one thing**. A verifier that returns
the same verdict for both has not read the difference.

> A pair whose two variants get the same verdict is not testing the dimension it names. `pair_integrity`
> enforces this, and the build fails if a pair is degenerate.

## The counts

| Group | Required | Delivered |
| :-- | --: | --: |
| Exception and cross-reference | ≥ 30 | **30** |
| Supersession and conflict | ≥ 20 | **22** |
| Missing evidence | ≥ 15 | **15** |
| **Total** | | **67** |

## Dimensions

| Dimension | What changes between the variants |
| :-- | :-- |
| `exception` | a documented legal hold suspends the default deletion rule |
| `cross_reference` | a reference resolves to a document that states the rule, or to one that is silent |
| `supersession` | the effective date of a later approved revision |
| `scope` | the policy's availability target against the contract's |
| `modality` | "must" against "may" |
| `missing_evidence` | absence in the selected snapshot |

## The case the specification names first

> A valid legal hold defeats the default deletion rule.

```
EXC-01-base       "Records must be deleted within 12 months after termination."   SUPPORTED
EXC-01-exception  the same claim, with a documented legal hold in force           CONTRADICTED
```

The two cases carry **the same claim text**. Only the circumstances differ — which is exactly the
distinction a verifier that matches keywords cannot make.

## Supersession is a date question, not a version number

`Records Retention Policy` version 2 changes the period from 12 to 24 months, effective **2026-07-01**.

| Variant | As of | Claim | Verdict |
| :-- | :-- | :-- | :-- |
| `before_effective` | 2026-03-01 | 12 months | **SUPPORTED** |
| `after_effective` | 2026-09-01 | 12 months | **CONTRADICTED** |
| `current_rule` | 2026-09-01 | 24 months | **SUPPORTED** |
| `applied_early` | 2026-03-01 | 24 months | **CONTRADICTED** |

`applicable_version` picks the version **in force on the date**, not the highest version number: a
version approved later but effective earlier governs earlier dates. Version numbers are labels; dates
are the rule.

## Modality is not a synonym

```
CONF-01-stated    "Records are deleted within 12 months."   SUPPORTED
CONF-01-optional  "Records may be deleted within 12 months." REQUIRES_REVIEW
```

The policy says *must*. A claim that says *may* is not supported by it, and it is not contradicted
either — it asserts a permission the evidence does not grant.

## Absence is about the snapshot

Every missing-evidence case states in its rationale that the topic is absent **from the selected
snapshot**, not from the world. The corpus was generated without fifteen named topics — ISO 27001
certification, escrow, data residency — so absence is a property of the corpus rather than a retrieval
failure.

## What the labels claim

Each case records `as_of`: the date it is evaluated as of. A label says what a careful reader **should**
conclude from the snapshot on that date. It does not claim the corpus is law.

One reviewer, not two — recorded in `disclosure`, generated into the metadata file.

## Files

```
data/golden/adversarial.jsonl       one case per line
data/golden/adversarial.meta.json   counts, minimums, dimensions, disclosure
```

## What is not done

| Missing | Consequence |
| :-- | :-- |
| A measured run against the verifier | the cases exist; no baseline figure published for them |
| A second reviewer | one |
| Version 3 and later | two versions demonstrate the mechanism; more would test the ordering, not the rule |
| Negation pairs | the dimension is defined but no pair uses it — the corpus has no negated obligation to pair against |
