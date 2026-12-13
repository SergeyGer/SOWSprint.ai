# Release 2.5.0 — evidence and remaining limitations

Four milestones closed. This page records what was built, what was measured, and **what is still not
known** — because a release note that lists only the first two is a sales document.

---

## What shipped

| Milestone | Theme | Closed |
| :-- | :-- | --: |
| **A — 2.2.0** | secure baseline | 9 |
| **B — 2.3.0** | evidence and claim verification | 10 |
| **C — 2.4.0** | customer corpus and evaluation | 14 |
| **D — 2.5.0** | depth | 3 |

All four milestones are at **zero open issues**.

---

## Test evidence

| Figure | Value |
| :-- | --: |
| Tests | **1428** passing |
| Lint | clean (`ruff`, no suppressions) |
| Tracked files | 480 |
| Public-repository checks | no Office documents, no public addresses, English only |

Run it yourself:

```bash
python -m pytest tests/ -q
```

---

## The measurements that matter, including the bad ones

### The verifier is the weak component, and it is measured

| Figure | Value |
| :-- | --: |
| Macro-F1 across six verdict classes | **0.71** (0.23 at release, 0.38 after RAG-107) |
| Evidence document recovered | **180/180 (100%)** |
| Cases correct | 183/240 (76.2%) |

**The original 0.23 was two problems wearing one number.** Forty of fifty-five contradiction cases were
mislabelled — the claim equalled its own evidence — and the verifier could not detect negations. RAG-107
fixed both: `CONTRADICTED` F1 went 0.21 -> 0.91 and `SUPPORTED` 0.62 -> 0.88.

### The cloud judge, measured rather than assumed

| Figure | Value |
| :-- | --: |
| Agreement with the deterministic Critic (`gpt-6.1-terra`) | **23/24 (95.8%)** |
| Same harness against `claude-haiku-5-5` | 45.8% |
| Cost for the sample | $0.1072 |

**Two judges, one task, fifty points apart.** That is why the figure had to be measured instead of
assumed — and it is not evidence that either is right, only that they agree.

### Scale: the finding only a scale test could produce

Recall@10 against a document's own rule sentence:

| Documents | 30 | 100 | 500 | 5 000 | 10 000 |
| --: | --: | --: | --: | --: | --: |
| Recall@10 | 100% | 100% | 100% | **14%** | **8%** |

A lexical score that works at 100 documents and fails at 5 000. No test at 30 documents would have
shown it, and the p50 growth (0.05 → 22 ms) hides it behind a healthy-looking curve.

---

## Customer isolation: what is enforced

The deployment model is **single-team, multi-customer** — one installation, one delivery team, several
of that team's customers. **It is not multi-tenant software.**

| Boundary | Enforcement |
| :-- | :-- |
| Documents and retrieval | cross-scope read raises; cross-scope listing returns nothing |
| Run store | `customer_scope` recorded; unscoped and mismatched reads fail closed |
| LangGraph checkpoints | thread id namespaced `acme/DEMO-FIN::run-1` — a wrong-scope caller cannot construct it |
| Caches | keyed by scope and corpus revision |
| Exports | scanned for another scope's canary strings |
| Revision history | belongs to a document, which belongs to a scope |
| MCP tools | reach only the bundled synthetic corpus |
| Backup/restore | per-scope export; a restored record fails closed in another scope |

30 tests cover these, including the negative directions.

---

## What is still not known, or not built

### Isolation

| Limitation | Why it remains |
| :-- | :-- |
| **Legacy records are unscoped** | rows written before scoping have no scope and are readable by id; they cannot be protected retroactively |
| **No authenticated identity in the scope check** | a scope is a claim the caller makes, not one the server verifies against an identity provider |
| **MCP server is unauthenticated** | any process that can spawn it can call the tools; it reaches only the synthetic corpus |
| **No per-tenant encryption keys** | disk encryption only |
| **Shared database** | isolation by query, not by physical separation |

**This is not production-grade multi-tenant isolation.** Multi-tenancy (#26) is a **deferred P3** item.

### Quality

| Limitation | Consequence |
| :-- | :-- |
| Verifier macro-F1 **0.23** | verdicts are leads, not conclusions; every response says so |
| Golden labels have **one reviewer** | no inter-annotator agreement statistics |
| Dense retrieval and reranking unmeasured at scale | the largest part of the production index has no scale figure |
| No human-labelled legal ground truth | agreement with designed labels is not legal correctness |

### Product surface

| Limitation | Consequence |
| :-- | :-- |
| Streamlit demo wiring | `ui/demo.py` is the content; `app.py` does not render it |
| MCP directory listings | not submitted |
| `draft_sow` returns a plan | the drafting pipeline is not wired into the MCP path |
| No narrated demo video | a silent capture would not be the deliverable |
| Reconciliation loop not wired into the graph | recorded in RAG-103C |

---

## Documentation of the deployment model

- [Deployment model](wiki/Deployment-Model.md) — supported scope, enforcement points, five residual risks.
- [Data boundary](data-boundary.md) — egress channels per deployment profile.
- [Isolation testing](isolation-testing.md) — the nine surfaces and the canary method.
- [Golden dataset](golden-dataset.md) — the benchmark and its measured result.
- [Scale limits](scale-limits.md) — the ladder and the recall collapse.

---

## The honest summary

The pipeline works end to end, the compliance evidence is cited rather than asserted, and the human
approval gate has not been removed anywhere — including on the MCP surface.

**Its weakest component is the verifier, it is measured at macro-F1 0.23, and nothing in this release
changes that.** The next piece of work worth doing is the verifier, not another surface.

---

# Post-release evidence (finalization programme)

Measurements taken after the 2.5.0 tag, under FIN-500…FIN-510. Each replaces or extends a figure above.

## Verification quality, after RAG-107 and RAG-108

| Figure | At release | Now |
| :-- | --: | --: |
| Verdict macro-F1 (240 frozen claims) | 0.23 | **0.71** |
| **Held-out accuracy (48 test cases, thresholds selected on the other 192)** | — | **68.8%** |
| Cases correct | 92/240 (38.3%) | **183/240 (76.2%)** |
| `CONTRADICTED` F1 | 0.21 | **0.93** |
| `SUPPORTED` F1 | 0.62 | **0.89** |
| Classes at zero recall | 2 | **0** |

**Half of the original 0.23 was a measurement defect**: 40 of 55 contradiction cases were mislabelled —
the claim was verbatim equal to its own evidence. The verifier was right to call them supported.

**Both numbers belong together.** 0.71 was produced by thresholds chosen against the whole benchmark and
reported on the whole benchmark — a lookup table. Re-calibrating on train+dev (192 cases) and reporting once
on test (48 cases) gives **68.8%**: the honest cost of tuning on data. The thresholds are not strongly
overfit (the grid found no better point), but the published figure **overstates held-out performance by
about 7 points**.

Still weak: `NOT_FOUND` recall **0.07**. Absence and "on topic but insufficient" score in the same band,
and the distinction is not one of degree — it needs a different signal, not another threshold.

## Retrieval, paired comparison

| Variant | Recall@10 |
| :-- | --: |
| structural chunking | 155/180 — 86.1% |
| discourse chunking | 180/180 — **100%** |

**A lower bound, not a headline**: the synthetic corpus is one template, the case discourse chunking
should help least.

## Real services, not mocks

| Surface | Result |
| :-- | :-- |
| Qdrant 1.12.4 — index and retrieve | **7 integration tests pass** |
| PostgreSQL 16.4 — scope isolation | **7 integration tests pass** |
| Isolation after restart and cold start | **negatives hold** |
| **Backup and restore** | **every record survives** (17 restored) |
| Browser journeys at 1440/1024/390 | **9 pass** |

### A data-integrity defect found and fixed

The restore path **lost everything**. Three layers hid it: CI failed on a docker container name before
reaching the restore; `check=False` swallowed `pg_restore`'s error; and the container ran without `-i`,
so `pg_restore` read an empty stream.

`Postgres rehearsed: every record survived a backup and restore` is now an executed result, not a claim.

## Local inference on the NUC

| Model | Wall | Throughput | Verdict |
| :-- | --: | --: | :-- |
| `qwen2.5:7b-instruct` | 14.4 s | **10.5 tok/s** | correct |
| `qwen2.5:32b-instruct` | 65.2 s | 2.3 tok/s | correct |
| cloud `gpt-6.1-terra` | ~8 s | — | correct |

**One task is a smoke test, not a qualification** — the full frozen-set run has not been done.

## Still not established

| Missing | Consequence |
| :-- | :-- |
| `NOT_FOUND` detection | 0.07 recall; absence needs a signal the current scorer does not have |
| Full FIN-501 live-app journey | browser tests render the review screens, not the running pipeline end to end |
| Checkpoint isolation on a full graph run | only the connection is asserted |
| FIN-505 full-set comparison | measured on one task |
| FIN-506 fully local egress | not started |
| FIN-509 film | storyboard only |
| Thresholds calibrated on train, reported on dev+test | the current 0.71 is calibrated and reported on one sample |

**The release gate is not passed.** FIN-501 and FIN-502 stay open until the mandatory P0 matrix is
executed in full, and this page states that rather than implying otherwise.
