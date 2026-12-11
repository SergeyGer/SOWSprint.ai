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
