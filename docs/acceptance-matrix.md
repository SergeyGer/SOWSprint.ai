# Release acceptance matrix

One authoritative table mapping every release task to its issue, implementation, acceptance criterion, test
command, executed result and remaining limitation. Statuses are **PASS**, **FAIL**, **NOT RUN**, **BLOCKED**
and are used consistently: a task is PASS only when its acceptance criterion was executed successfully.

Last updated: 2026-12-13 · release baseline **v2.5.0** (unchanged; no new stable release is published until
the mandatory P0 gates pass).

---

## Phase E1 — verification quality (P0)

| Task | Issue | Acceptance criterion | Test command | Executed result | Status |
| :-- | :-- | :-- | :-- | :-- | :-- |
| RAG-109 Evidence relevance / sufficiency | #185 | `NOT_FOUND` no longer confused with insufficient evidence | `pytest -q && python scripts/eval_golden.py` | `NOT_FOUND` recall **0.07 → 0.73**; correct 177 → 197 | **PASS** (partial scope) |
| RAG-110 Semantic entailment / contradiction | #186 | Contradicting quantities detected regardless of written form | `pytest -q tests/test_verification*.py` | `GBP 500,000` vs `GBP 1,000,000` and `14:00–19:00` vs `07:00–19:00` now contradict; correct 197 → **199**, false-supported 13 → **11** | **PASS** (partial scope) |
| RAG-109 Evidence relevance / sufficiency | #185 | `NOT_FOUND` no longer confused with insufficient evidence | `python scripts/eval_acceptance.py --split dev` | **generalises to unseen families: 8/8** on the independent dev split | **PASS** |
| RAG-111 Missing evidence and abstention | #187 | Absence and insufficiency are distinct verdicts | `python scripts/experiment_assessors.py --split dev` | Lexical features cannot separate the classes (measured); a **structured component contract plus a 32b assessor** reaches `requires_review` recall **0.57** and macro-F1 **0.821** on dev | **FAIL** (0.57 < 0.75 gate) |
| RAG-113 Independent acceptance dataset | #189 | Frozen protocol, 90 cases, per-class metrics | `python scripts/eval_acceptance.py --split dev` | Dataset complete and independent (family overlap **0**); **test split not run** | **NOT RUN** |
| RAG-112 Multi-source conflict resolution | #188 | Conflict verdicts name their arbitration rule | `pytest -q` | Precedence hypothesis tested and **reverted**; 6 over-eager conflicts remain, cause narrowed to exception semantics | **FAIL** |
| RAG-113 Independent acceptance benchmark | #189 | Frozen protocol, independent dataset, per-class metrics | — | Not authored yet | **NOT RUN** |

### Mandatory acceptance targets

| Target | Required | Current | Status |
| :-- | --: | --: | :-- |
| Retrieval Recall@10 | ≥ 90% | 100% (structural 86.1%, discourse 100% on frozen set) | **PASS on frozen set**, needs re-run on acceptance set |
| Citation precision | ≥ 95% | not measured on the acceptance set | **NOT RUN** |
| Claim extraction recall | ≥ 90% | not measured as its own metric | **NOT RUN** |
| Verdict macro-F1 | ≥ 0.80 | **0.821 on development split** (32b assessor); 0.693 with the deterministic verifier alone; 0.725 on the old 240-case benchmark | **NOT ACCEPTANCE** — dev figure above the bar, per-class gates below, frozen test split unopened |
| False-supported rate | ≤ 5% | **4.6%** (11/240) | **PASS** |
| Fabricated accepted citations in negative controls | 0 | covered by verifier tests | **PASS** on current controls, needs acceptance-set confirmation |
| `NOT_FOUND` recall | ≥ 80% | 1.00 deterministic / 0.88 with assessor (dev) | **PENDING ACCEPTANCE RUN** |
| `NOT_FOUND` precision | ≥ 80% | 0.57 deterministic (dev) | **FAIL** |
| `REQUIRES_REVIEW` recall | ≥ 75% | 0.57 with the 32b assessor (dev); 0.00 without it | **FAIL** |
| Invalid structured output rate | reported | 7% (32b), 0% (7b) | measured, routed to review |

**Not accepted:** macro-F1 is below the bar and two work packages are open. Accuracy is not substituted for
macro-F1 anywhere in this table.

---

## Phase E2 — FIN-501 / FIN-502 (P0)

| Task | Issue | Criterion | Test command | Executed result | Status |
| :-- | :-- | :-- | :-- | :-- | :-- |
| FIN-501 Real-stack integration | #151 | Indexing and retrieval on real Qdrant | `SOWSPRINT_TEST_QDRANT=… pytest tests/test_real_stack.py -q` | **7 passed** | **PASS** |
| FIN-501 Browser journeys | #151 | Both primary journeys render at 3 widths | `PLAYWRIGHT_BROWSERS_PATH=… pytest tests/test_browser_journeys.py -q` | **9 passed** (1440/1024/390) | **PASS** (rendering only) |
| FIN-501 Journey A live, with provisioning | #151 | SOW generation through the running application, approval gate, real Jira/Notion provisioning, export | browser journey on the live app (run-936e7ff18911) | **executed**: audit passed (0.8), approval clicked, **34 calls succeeded — Jira project NWLANA, NWLANA-1…32, one Notion page** | **PASS** |
| FIN-501 Journey B contract audit | #151 | Audit an existing contract with the authorised corpus | `SOWSPRINT_AUDIT_URL=… pytest tests/test_audit_page.py -q` | **4 passed** at 1440/1024/390; page `demo/audit_contract_app.py`; customer-scoped evidence (`customer=` on `audit_contract`) | **PASS** (Streamlit page; not the Chainlit journey) |
| FIN-501 live Qdrant/PostgreSQL in the journey | #151 | The live run exercises the deployed store | — | the live journey used the memory/hash configuration; the stack itself is covered by the integration suites | **NOT RUN** |
| FIN-502 Scope isolation | #152 | Foreign and unscoped reads refused | `SOWSPRINT_TEST_POSTGRES=… pytest tests/test_real_stack.py -q` | **7 passed** | **PASS** |
| FIN-502 Isolation after restart and recovery | #152 | Negatives hold after restart and cold start | `python scripts/restart_restore_evidence.py` | All refusals hold; corpus preserved | **PASS** |
| FIN-502 Checkpoint isolation | #152 | Scoped thread ids isolate state on real PostgreSQL | `pytest tests/test_checkpoint_isolation.py -q` | **3 passed** | **PASS** |
| FIN-502 Backup and restore | #152 | Every record survives a backup and a restore | `python scripts/postgres_rehearsal.py --dsn …` | `every record survived a backup and restore` (17 records) | **PASS** |
| FIN-502 Dense and sparse retrieval isolation | #152 | Both retrieval paths respect scope | — | Only dense path exercised | **NOT RUN** |
| FIN-502 Exports, revision history, caches, MCP | #152 | Each surface respects scope | — | Not executed against the real stack | **NOT RUN** |
| Qdrant client/server version mismatch | #152 | Client and server on compatible versions | — | Client 1.19.1 against server 1.12.4, unresolved | **FAIL** |

**FIN-501 and FIN-502 stay open**: the mandatory live-application journeys and several isolation surfaces are
NOT RUN.

---

## Phase E3 — retrieval and model qualification

| Task | Issue | Criterion | Executed result | Status |
| :-- | :-- | :-- | :-- | :-- |
| FIN-504 Chunking comparison | #154 | Paired evaluation on frozen data | structural 86.1% vs discourse **100%** recall@10 | **PASS** (frozen set only) |
| FIN-504 Hybrid pipeline comparison | #154 | Sparse, dense, hybrid, rerank, discourse expansion | Only structural vs discursive measured | **NOT RUN** |
| FIN-504 Scale ladder (100/500/5k/10k) | #154 | Recall, latency, memory at each scale | Earlier: 100% / 100% / 14% / **8%** recall@10 | **PASS measured, FAIL target** |
| FIN-505 Local vs cloud qualification | #155 | Same tasks, evidence and labels for both | `SUPPORTED` 80/80, `CONTRADICTED` 54/55 across three prompts; conflict **0/25** | **PASS** (limits established) |
| FIN-505 Full-set comparison with every verdict class | #155 | All classes offered, all sources passed | 146/180 under one prompt, 134/180 under another — **prompt-dependent** | **FAIL** |

---

## Phase E2 remainder — fully local mode (FIN-506)

| Task | Issue | Criterion | Executed result | Status |
| :-- | :-- | :-- | :-- | :-- |
| FIN-506 Local configuration | #156 | Zero egress channels | `safe: True · channels: 0` | **PASS** |
| FIN-506 Kernel-level denial | #156 | Egress denied in an isolated namespace | `unshare -n`: endpoint unreachable, `enforce()` refuses | **PASS** |
| FIN-506 On the NUC (WSL2) | #156 | Full local stack under default-deny | Not executed — needs a WSL2 networking window | **BLOCKED** |

---

## Presentation — FIN-507 … FIN-509

| Task | Issue | Criterion | Executed result | Status |
| :-- | :-- | :-- | :-- | :-- |
| FIN-507 Three viewport widths (implemented pages) | #157 | No sideways scroll at 1440/1024/390 | 5 audit + 8 workspace browser tests pass; overflow 0 px measured in the captured screens for audit, Cases, Delivery Plan, Review & Approval, workspace/drawer; screenshots in `docs/media/ux-fix-01/implemented/` | **PASS (scope: the implemented pages; Reference Library and Export Centre have no implemented screen yet)** |
| UX-FIX-01 implemented manager workspace | #207 | Approved layouts implemented on real data: Cases, Delivery Plan, Review & Approval, application shell, audit page, PDF/DOCX exports | one dataset (`sowsprint/demo_data.py`); gating via `approval_allowed`; revision-bound approval ledger; browser tests 5 + 8; package `docs/ux-fix-01-implementation-package.md` | **PARTIAL — full SOW drafting→approval demonstration and the Chainlit approval gate remain open** |
| FIN-507 Keyboard and actionable errors | #157 | Keyboard journey verified | Basic focus check only | **NOT RUN** |
| FIN-508 Public demo | #158 | Two journeys, synthetic data, no credentials | Public URL shows both pages in the sidebar (owner screenshot); audit behaviour verified **locally** by 4 browser tests; workspace pages implemented from the dataset; public audit run **NOT VERIFIED** (headless sessions returned an empty body) | **PARTIAL** |
| FIN-509 Film | #159 | Real screen recordings, owner approval; recorded after the redesigned UI | Real screen recordings exist (`docs/media/fin-509/raw/`) and a 56.2 s cut from them passes technical QC, but **the owner refused publication**: narration was synthetic (espeak-ng), not a human-like professional voice. The final film is to be recorded only after the redesigned application and both journeys are verified. | **FAIL — not published; re-record pending** |

---

## Limitations that apply across the table

| Limitation | Effect |
| :-- | :-- |
| Benchmark thresholds were tuned on the corpus they are reported on | honest held-out figure is **68.8%** on 48 test cases, not 76.2% |
| No independent acceptance dataset exists | every quality figure above is from the tuning corpus |
| `REQUIRES_REVIEW` recall is 0.00 | a verdict class is effectively unusable |
| Local model neither replaces nor improves the deterministic policy | measured: it fails exactly where the verifier's conflict rules are careful |
| No owner approval recorded for the film | do not infer approval from technical QC |


---

# Update after the final bounded research cycle

| Configuration | Development macro-F1 | Status |
| :-- | --: | :-- |
| Deterministic verifier alone | 0.693 | baseline |
| + qwen2.5:7b under the component contract | 0.762 | advisory only |
| **+ qwen2.5:32b under the component contract** | **0.821** | above the 0.80 bar, per-class gates not met |

**This is a development result on the independent dataset, not acceptance evidence.** The frozen test split
has not been opened, and `requires_review` recall (0.57 against 0.75) still fails its gate. The assessor is
integrated behind a **disabled-by-default** flag and is not in the live verdict path.

## What the cycle changed in the product

* the assessment interface is now **identifier-based**: a reordered model answer cannot change a verdict
  (8 regression tests);
* an unusable structured answer routes to **review**, never to a verdict;
* the assessor **cannot resolve a claim**, override a contradiction, or reach scope, precedence and citations.

## What did not change

No verdict class removed or merged. No threshold lowered. CONTRADICTED recall **0.60** stays in the
remediation register. The acceptance dataset was not tuned against.

---

## Product decision #261 — Workspace primary, Chainlit legacy (2026-12-17)

Recorded in `docs/adr/0002-workspace-primary-interface.md`; decision comment in issue #261.

* The **Workspace is the primary product interface** and the only place for reviewer decisions and final document
  approval; Chainlit is the **legacy conversational interface** (existing functionality, security/compat fixes,
  no duplicated decision workflow, no separate redesign).
* All publication/provisioning paths must enforce the same review and approval requirements:
  `review_outstanding_for_run` -> `GraphState.review_outstanding` -> `evaluate_publication`. Missing, stale or
  unavailable review state is **never** zero; legacy paths that cannot establish it stay blocked.
* Legacy approval never independently grants publication/provisioning authority; contract audits never approve or
  provision; external provisioning requires its own explicit confirmation.
* Implementation issues: **#266** Workspace end-to-end (P0) · **#267** shared enforcement (P0) · **#268**
  safeguard regression tests (P0) · **#269** revision/export integrity (P0) · **#270** responsive browser tests
  (P1) · **#271** README/Wiki/Quick Start re-orientation (P1) · **#272** new demonstration video using the
  Workspace (P1).

Release safety and verification limitations are unchanged: the verifier acceptance remains **FAIL 0.643**; no
threshold was lowered; the legacy audit gate is retained.


## AI-REPAIR-01 and the controlled live iteration (2026-12-18)

| Item | State | Evidence |
| :-- | :-- | :-- |
| AI-REPAIR-01 issue and plan | tracked | #311; `docs/repair-01-plan.md`; spec Office copy in `.internal/` only |
| Baseline checks A-E | diagnosed, A/B/C/D/E addressed or fixed | #313 (target in state, session limit), #314 (audit inheritance, revision persistence, revision number from the document), #315/#316 (critique + previous draft reach Legal; instructions reach Architect), #317 (unchanged/A->B->A stop; limits 0/1/3), #318 (locks in automatic repair), #319 (no overwrite on consecutive revisions; checkpoint kept current) |
| Repair-request tests | PASS (deterministic) | `tests/test_repair_requests.py` (7 tests); node-level capture in `tests/test_agents_graph.py`; router tests |
| AR-04/AR-05/AR-06, AR-10..AR-18 | **NOT RUN / not yet written** | proposed in the fallback report; AR-06 lock enforcement implemented (#318), deterministic test pending |
| Persist the initial draft and each automatic-repair candidate as its own revision | **OPEN** | fallback report item 1; candidate currently saved only at the approval gate |
| Controlled live attempts (3 of 3 used) | **FAIL** — audit not passed, no external writes | `run-6521f215cc54` (8 findings), `run-7e0941225880` (9 findings; auto-repair blocking 2->1), `run-8edd9ef439d9` (9 findings, brief v2; auto-repair blocking 4->3); records `docs/fin-509/attempt-{1,2,3}.json` |
| Revision workflow attempts | **FAIL** fresh audits; workflow itself verified | revision 1: 10 findings; revision 2: 12; revision 3: 12; `docs/fin-509/revision-{1,2,3}-operation-analytics.md`; revision 2 overwrite fixed in #319 |
| Workspace approval -> provisioning sequence (#298, #303) | **NOT DEMONSTRATED** (blocked by audit gate) | gate, confirmation ledger and UI step implemented and tested (#304, #305, #306); no live run passed the audit, so no Jira/Notion objects were created for this scenario |
| Independent verifier acceptance | **FAIL 0.643** — unchanged | not reopened; not lowered |
| Film FIN-509 / #272 | **not published** | V2 technical production accepted; public release withheld; V3 needs functional acceptance with real integration footage |
| Fallback root-cause report | delivered | `docs/fin-509/repair-01-fallback-report.md` (PR #320) |
