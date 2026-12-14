# Acceptance run — dev

**This is the development split. It is not acceptance evidence.**

Cases: **30** · unresolved (NOT RUN): **0**

## Confusion matrix

| expected \ predicted | supported | contradicted | not_found | requires_review | conflicting_evidence | not_applicable |
| :-- | --: | --: | --: | --: | --: | --: |
| `supported` | 5 | 0 | 0 | 0 | 0 | 0 |
| `contradicted` | 1 | 3 | 0 | 0 | 1 | 0 |
| `not_found` | 0 | 0 | 8 | 0 | 0 | 0 |
| `requires_review` | 0 | 1 | 6 | 0 | 0 | 0 |
| `conflicting_evidence` | 0 | 0 | 0 | 0 | 3 | 0 |
| `not_applicable` | 0 | 0 | 0 | 0 | 0 | 2 |

## Per-class

| Class | Precision | Recall | F1 | n |
| :-- | --: | --: | --: | --: |
| `supported` | 0.83 | 1.00 | 0.91 | 5 |
| `contradicted` | 0.75 | 0.60 | 0.67 | 5 |
| `not_found` | 0.57 | 1.00 | 0.73 | 8 |
| `requires_review` | 0.00 | 0.00 | 0.00 | 7 |
| `conflicting_evidence` | 0.75 | 1.00 | 0.86 | 3 |
| `not_applicable` | 1.00 | 1.00 | 1.00 | 2 |

## Frozen metrics

- **Verdict macro-F1 (all six classes): 0.693**
- False-supported rate: 1/25 = **4.0%** (95% interval 0.7%–19.5%)
- NOT_FOUND recall: 8/8

Accuracy is not reported as a primary figure; macro-F1 is.
