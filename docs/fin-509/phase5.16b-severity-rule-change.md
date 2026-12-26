# Phase 5.16B — prepared HIGH→MEDIUM severity rule change

**Status: prepared only. NOT activated for the Phase 5.16C audits.**

- Active severity rules version: `5.8B-1` (unchanged).
- Prepared version: `5.16B-1`.
- Prepared rule: `acceptance_payment_blocking_contradiction`.

## Change

A finding that (1) identifies a contradiction, circularity, conflict or
unresolvable condition, (2) touches acceptance, Final Acceptance, a payment, a
milestone, Hypercare or Warranty and (3) uses blocking/prevention language is
kept at HIGH. It no longer receives the automatic advisory-category HIGH→MEDIUM
ceiling. Genuine stylistic ambiguity still receives the ceiling.

## Positive and negative tests

| Example | Default 5.8B-1 | Prepared 5.16B-1 |
|---|---|---|
| positive_acceptance_blocking_contradiction | medium | high |
| positive_payment_blocking_contradiction | medium | high |
| negative_stylistic_ambiguity | medium | medium |
| negative_acceptance_style_not_blocking | medium | medium |

The positive examples are downgraded to MEDIUM under the active rule and remain
HIGH under the prepared rule. The negative stylistic examples remain MEDIUM
under both. The current calibration, quality thresholds, grounding formula and
Candidate Acceptance are unchanged and remain active for the three audits.
