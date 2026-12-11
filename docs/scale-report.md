# Scale testing

DATA-406 (#130). Seeded synthetic corpora, measured at every size the specification asks for.

## What is measured

| Figure | How |
| :-- | :-- |
| Generation | documents generated from a seed, plus the sparse index built over them |
| Disk | bytes of the generated Markdown |
| Index | postings and term dictionaries of the sparse index |
| Peak RSS | `ru_maxrss` for the process, read after the run |
| Query p50 / p95 | lexical search against the sparse index |
| Recall@5 / @10 | the query is a document's own rule; the document must come back |

**Not measured: dense vectors and reranking.** They need Qdrant and an embedding model, neither of
which exists on this host. A fusion figure derived from a lexical stand-in would measure the
stand-in.

**Host:** this host, 2048 MB / 200 MB limits

## Results

| Documents | Disk MB | Index MB | Peak RSS MB | CPU s | Build s | p50 ms | p95 ms | R@5 | R@10 | Failures |
| --: | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: |
| 30 | 0.0 | 0.0 | 20 | 0.1 | 0.00 | 0.05 | 0.11 | 100.0% | 100.0% | 0 |
| 100 | 0.0 | 0.1 | 20 | 0.1 | 0.01 | 0.12 | 0.16 | 100.0% | 100.0% | 0 |
| 500 | 0.1 | 0.2 | 22 | 0.2 | 0.03 | 0.73 | 1.36 | 70.0% | 100.0% | 0 |
| 5,000 | 1.5 | 2.4 | 40 | 1.6 | 0.46 | 11.52 | 17.69 | 8.0% | 14.0% | 0 |
| 10,000 | 2.9 | 4.9 | 60 | 4.2 | 0.77 | 22.46 | 42.87 | 4.0% | 8.0% | 0 |

## What the recall figures mean

The query for each sampled document is that document's **own rule sentence**, and the corpus is
deliberately near-duplicate: every document is the same template with a different subject and
period. So a recall collapse is not a retrieval bug — it is the honest answer to *can this
scoring function separate near-identical documents at scale?* and at 5 000 documents the answer
is **no**: the target comes back 8% of the time at k=10.

Two things follow, and the second is the one that matters:

1. the corpus is a stress fixture, not a benchmark — a real corpus has more vocabulary spread;
2. a lexical score that works at 100 documents and fails at 5 000 is exactly the failure mode
   that only a scale test finds, and no test at 30 documents would ever have shown it.

## Stop conditions

A scale is attempted only if the previous one stayed under **2048 MB peak RSS**
and **200 MB on disk**. The check happens before the next scale, not after the host
has already exhausted itself.

No scale reached a stop condition.

## Reproducing it

```bash
python scripts/scale_benchmark.py --scales 30,100,500
```

Every corpus is a function of its seed: `generate(size, seed=20261211)` produces the same bytes
on any host. The digest in `docs/scale-report.json` names the corpus each row was measured on.
