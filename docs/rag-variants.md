# Structural vs discourse chunking (FIN-504)

Paired evaluation on the frozen golden dataset. **Everything except the chunker is held constant**: same corpus, same claims, same lexical scorer, same k. Scoring is on gold source spans, and a chunk counts as a hit when it overlaps the span, so a boundary is not punished.

Cases with gold evidence: **180** · k = 10

## Recall@10 by variant

| Variant | Hits | Recall | 95% interval |
| :-- | --: | --: | :-- |
| structural | 155/180 | **86.1%** | [0.803, 0.904] |
| discursive | 180/180 | **100.0%** | [0.979, 1.000] |

## Where they differ

| Only discursive hits | Only structural hits | Neither |
| --: | --: | --: |
| 25 | 0 | 0 |

## By split

| Split | Cases | Structural | Discursive |
| :-- | --: | --: | --: |
| train | 108 | 86.1% | 100.0% |
| dev | 36 | 83.3% | 100.0% |
| test | 36 | 88.9% | 100.0% |

## What this does not measure

- **Only retrieval.** Extraction, verdict and citation correctness are measured separately by the golden benchmark.
- **A lexical scorer, not the production hybrid.** Dense retrieval and reranking are not in this comparison; a change here does not move them.
- **Synthetic corpus.** The documents are generated from one template, which is the case discourse chunking should help least.

