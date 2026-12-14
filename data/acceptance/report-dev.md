# Acceptance run — dev

**This is the development split. It is not acceptance evidence.**

Cases: **30** · unresolved (NOT RUN): **0**

## Confusion matrix

| expected \ predicted | supported | contradicted | not_found | requires_review | conflicting_evidence | not_applicable |
| :-- | --: | --: | --: | --: | --: | --: |
| `supported` | 5 | 0 | 0 | 0 | 0 | 0 |
| `contradicted` | 3 | 2 | 0 | 0 | 0 | 0 |
| `not_found` | 0 | 0 | 8 | 0 | 0 | 0 |
| `requires_review` | 0 | 1 | 6 | 0 | 0 | 0 |
| `conflicting_evidence` | 1 | 0 | 2 | 0 | 0 | 0 |
| `not_applicable` | 0 | 0 | 0 | 0 | 0 | 2 |

## Per-class

| Class | Precision | Recall | F1 | n |
| :-- | --: | --: | --: | --: |
| `supported` | 0.56 | 1.00 | 0.71 | 5 |
| `contradicted` | 0.67 | 0.40 | 0.50 | 5 |
| `not_found` | 0.50 | 1.00 | 0.67 | 8 |
| `requires_review` | 0.00 | 0.00 | 0.00 | 7 |
| `conflicting_evidence` | 0.00 | 0.00 | 0.00 | 3 |
| `not_applicable` | 1.00 | 1.00 | 1.00 | 2 |

## Frozen metrics

- **Verdict macro-F1 (all six classes): 0.480**
- False-supported rate: 4/25 = **16.0%** (95% interval 6.4%–34.7%)
- NOT_FOUND recall: 8/8

Accuracy is not reported as a primary figure; macro-F1 is.
