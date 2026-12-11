# Scale limits

DATA-406 (#130). Measured at 30 → 100 → 500 → 5 000 → 10 000 documents.

---

## The figures

| Documents | Disk MB | Index MB | Peak RSS MB | CPU s | Build s | p50 ms | p95 ms | R@5 | R@10 |
| --: | --: | --: | --: | --: | --: | --: | --: | --: | --: |
| 30 | 0.0 | 0.0 | 20 | 0.1 | 0.00 | 0.05 | 0.11 | **100%** | **100%** |
| 100 | 0.0 | 0.1 | 20 | 0.1 | 0.01 | 0.12 | 0.16 | **100%** | **100%** |
| 500 | 0.1 | 0.2 | 22 | 0.2 | 0.03 | 0.73 | 1.36 | 70% | 100% |
| 5 000 | 1.5 | 2.4 | 40 | 1.6 | 0.46 | 11.52 | 17.69 | **8%** | 14% |
| 10 000 | 2.9 | 4.9 | 60 | 4.2 | 0.77 | 22.46 | 42.87 | **4%** | 8% |

Zero failures at every scale. Neither stop condition was reached: peak RSS 60 MB against a 2 048 MB
limit, disk 2.9 MB against 200 MB.

**The dense path is not measured.** It needs Qdrant and an embedding model, neither of which exists on
this host. A fusion figure derived from a lexical stand-in would measure the stand-in.

## The finding: recall collapses between 500 and 5 000

This is the number the issue exists to produce, and it is not a retrieval bug.

The query for each sampled document is **that document's own rule sentence**, and the corpus is
deliberately near-duplicate: every document is the same template with a different subject and period.
So the question the measurement answers is *can this scoring function separate near-identical documents
at scale?* — and at 5 000 documents the answer is **no**, with the target returning 8% of the time at
k=10.

Two things follow, and the second is the one that matters:

1. **The corpus is a stress fixture, not a benchmark.** A real corpus has more vocabulary spread, and
   the golden benchmark from DATA-404 measures the verifier on realistic material.
2. **A lexical score that works at 100 documents and fails at 5 000 is exactly the failure mode only a
   scale test finds.** No test at 30 documents would ever have shown it, and the p50 latency growth
   (0.05 → 22 ms) hides it behind a healthy-looking curve.

## Why the corpus is a seed and not a checkout

Ten thousand documents are not a fixture to commit. `generate(size, seed=20261211)` produces the same
bytes on any host, so a reader can regenerate exactly what was measured — and a published figure whose
input cannot be regenerated is a figure nobody can check.

The corpus digest in `docs/scale-report.json` names what each row was measured on.

## Stop conditions are checked between scales

```
if peak_rss >= 2048 MB or disk >= 200 MB:
    do not attempt the next scale
```

A run that discovers the limit by exhausting the host is not a measurement, it is an outage.

## Reproducing it

```bash
python scripts/scale_benchmark.py                       # the full ladder
python scripts/scale_benchmark.py --scales 30,100,500   # a quick pass
```

The full ladder takes about 10 seconds of wall time on this host because the sparse index is built in
process. Adding embeddings would change that by orders of magnitude.

## What is not covered

| Missing | Consequence |
| :-- | :-- |
| Dense vectors and reranking | the largest part of the production index is unmeasured |
| Cold vs warm separately | both are reported as one run; the first query's page-cache cost is not isolated |
| A real Qdrant collection's disk footprint | the index figure is an estimate from postings, not a measured collection size |
| Cleanup of generated documents | each run writes to a temporary directory; large runs are not swept automatically |
| Recall against a realistic corpus | the near-duplicate fixture answers a different question |
