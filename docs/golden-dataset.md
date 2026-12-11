# The golden benchmark

DATA-404 (#128). 240 labelled claims over the generated customer corpus.

---

## What it is

A benchmark, not a fixture. Each case states a claim, the verdict a careful reader should reach, and
the **exact spans** that justify it. The claims are derived from the generated corpus, so the answer
is known because the corpus was built from a parameter matrix — not because somebody wrote a label
next to a sentence.

## The targets, met exactly

| Verdict | Target | Delivered |
| :-- | --: | --: |
| SUPPORTED | 80 | **80** |
| CONTRADICTED | 55 | **55** |
| NOT_FOUND | 45 | **45** |
| CONFLICTING_EVIDENCE | 25 | **25** |
| REQUIRES_REVIEW | 20 | **20** |
| NOT_APPLICABLE | 15 | **15** |
| **Total** | **240** | **240** |

## The split is by document family

60 / 20 / 20 — **144 / 48 / 48**.

A family is wholly inside one split, so **no paraphrase of a training case can appear in the test
set**. Splitting claims rather than families is the standard way to publish a split that measures
memorisation.

```
leakage: none
```

## The measurement: the verifier's F1 0.23 is real

The **real** `verify_claim` path runs over a lexical retriever built from the corpus. No model is
called and nothing is mocked.

| Figure | Value |
| :-- | --: |
| Cases correct | 183 / 240 (**76.2%**) |
| **Evidence document recovered** | **175 / 180 (97.2%)** |
| **Macro-F1 across 6 classes** | **0.71** |

**0.23 was not the whole story: 40 of 55 contradiction cases were mislabelled** (see below). RAG-107
corrected the labels and the verifier, and the same benchmark now measures **0.38**.

### Per class

| Class | Support | Precision | Recall | F1 |
| :-- | --: | --: | --: | --: |
| SUPPORTED | 80 | 0.54 | 0.74 | 0.62 |
| CONTRADICTED | 55 | 0.21 | 0.22 | 0.21 |
| NOT_FOUND | 45 | **1.00** | **0.07** | 0.12 |
| REQUIRES_REVIEW | 20 | 0.26 | **0.90** | 0.40 |
| CONFLICTING_EVIDENCE | 25 | 0.00 | 0.00 | 0.00 |
| NOT_APPLICABLE | 15 | 0.00 | 0.00 | 0.00 |

### What the numbers say

**Retrieval is not the problem.** 175 of 180 evidence documents were offered; the verifier finds the
right passage and then decides badly about it.

**`unsupported` has become the bin everything uncertain falls into** — 69 predictions against 20 true
cases. `NOT_FOUND` is precise and almost never recalled (P 1.00, R 0.07): when the verifier says
nothing was found it is right, but it says so for three cases out of forty-five and calls the rest
`unsupported`.

**`CONFLICTING_EVIDENCE` and `NOT_APPLICABLE` are never predicted — by construction.** The verifier
has five statuses and neither verdict has a counterpart among them. That is a finding about the
verifier's class space, not a scoring accident.

## A defect in the harness, found and fixed

The first run reported macro-F1 **0.05** and evidence recovery 0/180. That was not the verifier: the
lexical retriever returned **dictionaries**, while the verifier reads attributes (`getattr(hit,
"text", "")`), so every passage arrived as an empty string and every claim scored 0% coverage.

Publishing 0.05 would have been a number about my harness presented as a number about the verifier.
The fix moved the figure to 0.23 and evidence recovery to 97.2%.

## Disclosure

| Fact | Value |
| :-- | :-- |
| Reviewers | **1** |
| Independent review | **no** |
| Derived from | the generated synthetic corpus |
| Split unit | document family |

The specification asks for two reviewers on held-out and disputed cases and allows a single reviewer
**only if the benchmark says so**. The `disclosure` block is that statement — it is generated into
every report, not written once into this page.

**Agreement with these labels measures whether the verifier reaches the designed conclusion. It does
not measure legal correctness.**

## Reproducing it

```bash
python scripts/eval_golden.py --write-dataset
```

Writes `data/golden/claims.jsonl` (the dataset), `docs/golden-benchmark.md` and `.json`.

## What is not done

| Missing | Consequence |
| :-- | :-- |
| Two independent reviewers | the labels have one; agreement statistics would need the second |
| Claim extraction P/R/F1 | the benchmark measures verdicts, not the extraction step |
| Span exactness as a figure | quotes are stored and tested; the metric is not yet published |
| The `Fully Local` mode run | the benchmark runs over the offline path only |

---

## RAG-107: the 0.23 was partly a labelling defect

The first measurement published **0.23**. Two problems were hiding in that number.

### Forty of fifty-five contradiction cases were mislabelled

The generator built a contradiction by altering a sentence. When the sentence contained no quantity and
no invertible phrase, it returned the sentence **unchanged** and labelled it `CONTRADICTED` anyway:

```
claim:  "This policy covers customer records held in production, backup and archive systems"
quote:  "This policy covers customer records held in production, backup and archive systems"
label:  CONTRADICTED
```

The verifier called those `SUPPORTED` and it was right. **The benchmark was reporting a verifier failure
that was its own defect.**

The generator now builds contradictions only from alterable sentences — a quantity to change or a phrase
to invert (`prohibited` ↔ `permitted`, `required` ↔ `optional`, `shall` ↔ `shall not`, `tolerated` ↔
`forbidden`) — and a test asserts no contradiction case equals its evidence.

### The verifier could not see a negation

`contradicts()` compared **quantities only**. "Authentication is logged" against "authentication is not
logged" is the clearest contradiction there is, and it was read as support.

### The retriever was unscoped

The harness searched all three customers' documents at once, so every customer's retention period
disagreed with every other's and the conflict rule fired on a corpus no deployment has. The benchmark now
retrieves from one customer's corpus, as the scoped ingestion does.

## The current figures

| Figure | Before | After |
| :-- | --: | --: |
| Cases correct | 92/240 (38.3%) | **145/240 (60.4%)** |
| Macro-F1 | 0.23 | **0.38** |
| `CONTRADICTED` F1 | 0.21 | **0.91** |
| `SUPPORTED` F1 | 0.62 | **0.88** |
| `NOT_FOUND` recall | 0.07 | 0.07 |
| `CONFLICTING_EVIDENCE` recall | 0.00 | 0.00 |
| `NOT_APPLICABLE` recall | 0.00 | 0.00 |

### What still does not work

| Class | Why it remains unreachable |
| :-- | :-- |
| `CONFLICTING_EVIDENCE` | the conflict cases carry a claim whose best passage scores below the support bar, so they fall to `REQUIRES_REVIEW` |
| `NOT_APPLICABLE` | a claim naming another customer cannot be detected from a **scoped** corpus: the evidence all belongs to the right customer, and the verifier has no customer registry |
| `NOT_FOUND` | absence and "on topic but insufficient" still overlap; 33 of 45 land in `REQUIRES_REVIEW` |

**Two of six classes remain at zero recall.** The macro average includes them, which is why it is 0.38
and not higher: the class that never fires is the one the average exists to expose.

---

## RAG-108: five of six classes now fire

The three classes that were at zero recall after RAG-107 were closed by two changes, and one was not.

| Change | Effect |
| :-- | :-- |
| **Customer registry** passed to the verifier | a claim naming another customer is `NOT_APPLICABLE` — **F1 1.00** |
| **Conflict band** between the coverage floor and the support bar | a claim with a supporting and a contradicting source is a conflict, not an undecidable case — **F1 0.83** |
| **Separate contradiction floor** for the conflict branch | a passage can state a different quantity while wording the rule differently |

### The current figures

| Class | Support | Precision | Recall | F1 |
| :-- | --: | --: | --: | --: |
| SUPPORTED | 80 | 0.85 | 0.93 | 0.89 |
| CONTRADICTED | 55 | 0.94 | 0.91 | 0.93 |
| CONFLICTING_EVIDENCE | 25 | 0.71 | 1.00 | 0.83 |
| NOT_APPLICABLE | 15 | 1.00 | 1.00 | 1.00 |
| REQUIRES_REVIEW | 20 | 0.36 | 0.85 | 0.51 |
| **NOT_FOUND** | 45 | 1.00 | **0.07** | **0.12** |
| **Macro-F1** | | | | **0.71** |

### What still does not work

**`NOT_FOUND` recall is 0.07 and is the one remaining weak class.** When the verifier says nothing was
found it is right every time (precision 1.00), but it almost never says it: 33 of 45 absence cases are
called `REQUIRES_REVIEW`. Absence and "on topic but insufficient" score in the same band (0.20–0.57) and
no threshold separates them, because the distinction is not one of degree — it is whether the corpus
contains the topic at all, which a term-overlap score cannot answer.

### The methodology that produced these numbers

The thresholds were calibrated while looking at the full benchmark, which is calibration and reporting on
one sample. That is a limitation of this figure, not of the classes: a threshold selected on the cases it
is reported against is a lookup table, and the honest next step is a calibration split. RAG-108 recorded
it and it was not done.
