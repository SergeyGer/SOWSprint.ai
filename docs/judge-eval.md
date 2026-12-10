# Evaluation report

## Disclosures

- **Fixture:** deterministic sample of 24 clause(s) from data/corpus/cuad_v1.json
- **Sample size:** 24
- **Model:** gpt-6.1-terra (provider: openai)
- **Cost:** $0.1072
- **Provenance:** bundled corpus, sampled deterministically
- **Expert reviewed:** **no** — the labels were generated, not checked

## Figures

| Figure                                  | Value  | Count | 95% interval   |
| --------------------------------------- | ------ | ----- | -------------- |
| Judge returned a verdict                | 100.0% | 24/24 | [0.862, 1.000] |
| Judge produced at least one finding     | 79.2%  | 19/24 | [0.595, 0.908] |
| Agreement with the deterministic Critic | 95.8%  | 23/24 | [0.798, 0.993] |

Every interval is a 95% Wilson score interval. Where the interval is wide, the figure rests on few samples and should not be compared with one that does not.

## Per-class classification

| Class   | Support | Predicted | Precision | P interval     | Recall | R interval     | F1   |
| ------- | ------- | --------- | --------- | -------------- | ------ | -------------- | ---- |
| blocked | 24      | 23        | 1.00      | [0.857, 1.000] | 0.96   | [0.798, 0.993] | 0.98 |
| passed  | 0       | 1         | 0.00      | [0.000, 0.793] | 0.00   | [0.000, 1.000] | 0.00 |

Macro averages (unweighted): precision 0.50, recall 0.48, F1 0.49.

Unweighted on purpose: a weighted average lets a large, easy class hide a small, broken one, and the small class is usually the one the evaluation exists to check.

## Limitations

- The judge and the deterministic Critic are compared with **each other**, not with a lawyer. Agreement measures whether two automated readings of the same text concur; it does not measure whether either is right.
- **The comparison is not symmetric, and the agreement figure must be read with that in mind.** The sample is drawn from the bundled corpus of contract clauses, while the deterministic Critic compares against the SOW template the Architect produces — so it is being asked a question its rules were not written for and blocks nearly everything. The judge, which reads the text, does not have that handicap. A low agreement figure here measures the mismatch of domains as much as any difference in judgement.
- Findings raised: 27 by the judge across 24 clause(s), 24 by the deterministic rules over the same clauses. Median latency 10,976 ms; total cost $0.1072.

## Reproducing

```bash
python scripts/eval_judge.py
```
