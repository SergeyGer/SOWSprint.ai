# Experiment A vs D — model-assisted sufficiency (dev split)

Configuration A is the deterministic verifier. Configuration D adds one **advisory** model question:
where the verifier concludes absence, a local model is asked whether the retrieved evidence is
`PARTIAL` for the claim. A PARTIAL answer re-routes to `requires_review`; the model cannot override
scope, applicability, precedence or contradiction.

| Metric | A: lexical | D: + sufficiency |
| :-- | --: | --: |
| **Macro-F1** | 0.693 | **0.726** |
| False-supported rate | 4.0% | 4.0% |

Ambiguous (`not_found`) cases sent to the model: **14** · re-routed to `requires_review`: **2**

## Per class

| Class | A P | A R | A F1 | D P | D R | D F1 |
| :-- | --: | --: | --: | --: | --: | --: |
| `supported` | 0.83 | 1.00 | 0.91 | 0.83 | 1.00 | 0.91 |
| `contradicted` | 0.75 | 0.60 | 0.67 | 0.75 | 0.60 | 0.67 |
| `not_found` | 0.57 | 1.00 | 0.73 | 0.58 | 0.88 | 0.70 |
| `requires_review` | 0.00 | 0.00 | 0.00 | 0.50 | 0.14 | 0.22 |
| `conflicting_evidence` | 0.75 | 1.00 | 0.86 | 0.75 | 1.00 | 0.86 |
| `not_applicable` | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |

## What the experiment establishes

* a **bounded, advisory** model signal moves `requires_review` off zero (**0.00 → 0.22 F1**) without
  touching any deterministic safeguard and without changing the false-supported rate;
* `not_found` precision rises 0.57 → 0.58 while recall falls 1.00 → 0.88: **the two classes trade
  against each other**, which is the separation problem stated numerically;
* the gain is small (**+0.033 macro-F1**) and still far from the 0.80 gate.

## What it does not establish

* that the distinction is reliable: 2 of 14 ambiguous cases were re-routed, and 1 of 7
  `requires_review` cases was recovered;
* that a 7b model's one-word judgement is a sufficient assessment — this is a smoke experiment,
  not the semantic claim decomposition the specification asks for;
* anything about the acceptance split: **the test split was not run.**
