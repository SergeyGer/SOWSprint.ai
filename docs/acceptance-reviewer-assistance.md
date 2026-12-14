# Reviewer Assistance Mode — independent acceptance run

Executed on the **frozen test split (60 cases)** after the development criteria were met. This is the
first independent acceptance result in the programme, and it is reported exactly as measured.

## Result: **FAIL**

| Metric | Result | Minimum | Met |
| :-- | --: | --: | :-- |
| **Five-class macro-F1** | **0.643** | 0.80 | **FAIL** |
| Manual Review recall | 1.00 | 0.90 | PASS |
| Manual Review precision | 0.81 | 0.80 | PASS |
| CONTRADICTED recall | 0.80 | 0.80 | PASS |
| CONTRADICTED precision | 1.00 | 0.80 | PASS |
| False-supported rate | 4.0% | <=5% | PASS |

## Per class

| Class | Precision | Recall | F1 | n |
| :-- | --: | --: | --: | --: |
| `supported` | 0.82 | 0.90 | 0.86 | 10 |
| `contradicted` | 1.00 | 0.80 | 0.89 | 10 |
| `conflicting_evidence` | 0.00 | 0.00 | 0.00 | 5 |
| `manual_review` | 0.81 | 1.00 | 0.90 | 30 |
| `not_applicable` | 1.00 | 0.40 | 0.57 | 5 |

## Where the development-to-acceptance gap came from

**Two classes collapsed on unseen data, and they are the two the development split could not stress:**

* `conflicting_evidence`: **0 of 5 detected** (F1 0.00). The development split had 3 such cases and all
  were caught; the acceptance split's 5 are not.
* `not_applicable`: recall **0.40** — 3 of 5 missed, while precision stayed 1.00.

The five criteria that pass — manual review recall and precision, CONTRADICTED recall and precision,
false-supported — pass on data the implementation was not tuned against, which is the one reassuring
result here.

## What happened between the two runs, in numbers

| Split | Macro-F1 |
| :-- | --: |
| development (30) | 0.925 |
| **acceptance (60)** | **0.643** |

A **28-point gap**. The development figures were not acceptance evidence, and this is the measurement
that says so.

## Protocol compliance

* the acceptance run was executed **once**, after the development criteria were met and the
  configuration frozen;
* **no tuning against these results was performed**, and the criteria were not changed;
* the original six-class protocol remains **NOT ACCEPTED** and unchanged;
* these results are preserved as measured and are not superseded by later development work.

## Conclusion

**Reviewer Assistance Mode is not accepted for release on this evidence.** Five of the six listed criteria pass on
independent data and the macro-F1 criterion fails by a wide margin, driven by two verdict classes that
did not generalise. Under the directive, this is a product decision point, not a reason to start another
research cycle.
