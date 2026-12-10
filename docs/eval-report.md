# Evaluation report

## Disclosures

- **Fixture:** data/eval/claim_fixture.json
- **Sample size:** 177
- **Model:** deterministic offline engine (provider: offline)
- **Cost:** $0.0000
- **Provenance:** generated fixture
- **Expert reviewed:** **no** — the labels were generated, not checked

## Figures

| Figure                | Value  | Count | 95% interval   |
| --------------------- | ------ | ----- | -------------- |
| Chunks — structural   | 100.0% | 37/37 | [0.906, 1.000] |
| Chunks — discursive   | 86.5%  | 32/37 | [0.720, 0.941] |
| Held-out claim recall | 100.0% | 60/60 | [0.940, 1.000] |

Every interval is a 95% Wilson score interval. Where the interval is wide, the figure rests on few samples and should not be compared with one that does not.

## Per-class classification

| Class           | Support | Predicted | Precision | P interval     | Recall | R interval     | F1   |
| --------------- | ------- | --------- | --------- | -------------- | ------ | -------------- | ---- |
| contradicted    | 14      | 1         | 1.00      | [0.207, 1.000] | 0.07   | [0.013, 0.315] | 0.13 |
| not_found       | 41      | 0         | 0.00      | [0.000, 1.000] | 0.00   | [0.000, 0.086] | 0.00 |
| requires_review | 32      | 41        | 0.00      | [0.000, 0.086] | 0.00   | [0.000, 0.107] | 0.00 |
| supported       | 90      | 135       | 0.67      | [0.584, 0.741] | 1.00   | [0.959, 1.000] | 0.80 |

Macro averages (unweighted): precision 0.42, recall 0.27, F1 0.23.

Unweighted on purpose: a weighted average lets a large, easy class hide a small, broken one, and the small class is usually the one the evaluation exists to check.

## Limitations

- Classification measures the **deterministic verifier** against generated labels, not a language model's judgement. A cloud judge is not measured here at all.
- The fixture was generated (scripts/build_claim_fixture.py, seed 20261209) and has **not** been reviewed by a person. Its labels describe what the generator intended, not what a lawyer would conclude.
- Intervals are wide because the sample is small. A figure on 177 claims should not be compared with one on thousands.
- Fixture composition: by_split={'tuning': 117, 'heldout': 60}, by_status={'supported': 90, 'not_found': 41, 'requires_review': 32, 'contradicted': 14}, claims=177, documents=32, documents_by_split={'tuning': 21, 'heldout': 11}.

## Reproducing

```bash
python scripts/publish_eval.py
```
