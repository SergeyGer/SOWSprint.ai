# Atomic claims

Turning a clause into statements a verifier can check individually. RAG-103A (#66).

---

## Why atomic

A clause is not a checkable statement. This one:

> The Supplier shall process Personal Data only on documented instructions and shall notify the
> Client within 48 hours of a breach.

contains **two obligations, one condition and one scope**. A verifier handed the clause as a whole
can only say whether it "looks covered", which is not verification — it is an impression.

Splitting it gives each claim a subject, an action and an object, so each can be matched against
evidence, refuted, or found unsupported **individually**.

## What a claim carries

| Field | Meaning |
| :-- | :-- |
| `actor` | who owes it — `Supplier`, not `The Supplier` |
| `action` | the verb phrase — `process`, `pay`, `notify` |
| `obj` | what it acts on — `Personal Data …`, `EUR 120,000 …` |
| `modality` | mandatory, conditional, recommended or permitted |
| `evidence_class` | stated, derived, assumption, or **missing** |
| `source_text` | the clause verbatim — never a paraphrase |
| `start` / `end` | offsets into the chunk, so the claim can be checked |
| `conditions` | attached conditions, verbatim |

## The claim about absence

This is the part that matters most. A system that extracts only what is written says **nothing**
about a contract with no liability cap — and silence reads as approval.

So an obligation missing an element becomes a claim that says so:

```
"The Supplier shall comply."
  → evidence_class=missing, missing="object", checkable=False
```

`absence_claims()` does the same for whole categories: given the elements a contract of this kind
should contain and the text it actually has, it emits one claim per absent element.

A missing element is expressed **as a claim about the absence**, never as a fact, and never
invented to fill the gap.

## Modality

| Text | Modality |
| :-- | :-- |
| `shall`, `must`, `is required to`, `undertakes to` | mandatory |
| `shall … provided that …`, `unless`, `subject to` | **conditional** — a mandatory obligation that applies only under a condition is conditional: the difference decides whether evidence of performance exists |
| `may`, `is entitled to` | permitted |
| `should`, `is expected to`, `recommends` | recommended |

## What it will not do

* **No model.** Extraction is by rule over the text, so the same input yields the same claims and
  each claim traces to the span it was read from. Model extraction is described in the
  specification as an optional step **behind a provider policy**; there is no such policy yet.
* **No claim from a statement of fact.** `Personal Data means any information about a person.`
  yields nothing — inventing an obligation from a definition would be worse than missing one.
* **No paraphrase.** `source_text` is the clause as written.

## Stability

The specification asks for ≥95% identical claims across runs. The rules are deterministic, so the
measured figure is 100%. `stability_report()` compares two runs and **reports the number honestly** —
a rule that changed silently is a rule whose output nobody can rely on, even when it is right.

## Defects found while building it

| Symptom | Cause |
| :-- | :-- |
| the object of an obligation came back empty of the thing being acted on | "only" was treated as the object boundary, so `process Personal Data only on …` produced action=`process Personal Data`, object=`only on …`. The boundary now starts at a determiner, preposition or capitalised noun |
| a test asserted a phrase was absent from text that never contained it | the test was wrong, not the code — fixed by making the input actually contain the phrase |

## Where it is used

Nothing consumes claims yet. **RAG-103B** builds the evidence search and the verification subgraph
on top of them; this module is the extraction layer and nothing more.
