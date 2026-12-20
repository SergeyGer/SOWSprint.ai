# AI-REPAIR-01 Phase 2 — readiness report and cost estimate (#311, #323)

**Status: READY — requesting the owner's decision on one additional controlled live run.** All deterministic
acceptance criteria are met: 18/18 AR, green regression, three targeted defect types with diffs, a rejected worsening
candidate, a correct no-progress stop, zero automatic external writes, Candidate Acceptance wired in, revision
history and the cumulative cost ledger in place. Structured targeted repair is wired into the Legal repair mode
(#366): the model proposes structured edits, deterministic code validates/applies/verifies them, and full regeneration
happens only for a justified structural rework. No live run is started until the owner grants the budget.

## Admission criteria

| Criterion | Status | Evidence |
| :-- | :-- | :-- |
| 18 of 18 AR-01..AR-18 | **PASS** | `docs/repair-01-ar-matrix.md`; full deterministic suite **1566 passed, 36 skipped** |
| Regression suite | **PASS** | `.venv/bin/python -m pytest tests/ -o addopts="" -q` |
| At least three different defect types repaired targetedly | **PASS (3)** | `docs/fin-509/repair-01-examples.md`: milestone set (M5 -> M4), notice/timing (DPIA before processing), undefined legal term (Confidential Information); all verified, with diffs |
| Rejected worsening candidate | **PASS** | examples example 3 / AR-05: M6 blocker rejected, parent stays |
| Correct stop without progress | **PASS** | examples example 4 / AR-07, AR-08 |
| Original vs corrected revision comparison | **PASS** | unified diffs in `repair-01-examples.md`; revision records and audit reports for the 3 live attempts and 3 revisions in `docs/fin-509/attempt-*` and the local run store |
| Zero automatic external writes | **PASS** | examples call no integration; all three live attempts recorded `integrations=0`; executor gate (#305) refuses without the provision confirmation |
| Revision history and cost ledger | **PASS** | initial draft = revision 1, candidates with document/parent digest/audit ID/status/reason; cumulative cost across restores and in exported reports (#357-#363) |
| Wiring of Targeted Clause Repair, Candidate Acceptance and revision history into the cycle | **PASS** | Candidate Acceptance in `revise()` (#353); revision history with document, parent digest, audit ID, status and reason (#357, #359, #360); cumulative cost (#362, #363); structured `RepairEdit`/validate/apply/verify in Legal repair mode with justified-fallback-only full regeneration (#365, #366) |

## Cost estimate for one future controlled live run

Configuration permitted by the owner: one generation, up to three internal correction cycles, four audits in total,
within the existing financial limit.

**Observed data (recorded in `data/artifacts/<run>/run_report.json`):**

| Run | Recorded cost | Recorded calls |
| :-- | :-- | :-- |
| `run-6521f215cc54` (attempt 1) | **$0.0349** | 1 (critic) |
| `run-7e0941225880` (attempt 2, one automatic repair) | **$0.0422** | 1 (critic) |
| `run-8edd9ef439d9` (attempt 3) | no `run_report.json` was written | unknown |

**Important limitation (now understood and fixed for future runs):** the historical reports only recorded one process's critic calls because the in-process ledger was lost on restore and the report was overwritten; cumulative cost is now persisted with the run and merged into exports (#362, #363). The historical figures remain a lower bound; the next controlled run will record its full total in `runs.cost_usd` and `run_report.json`.

**Estimate for one controlled run:** per-call critic cost is ~$0.035-0.042; a run with four assessments and up to
three repair cycles adds one generation plus up to three Legal/Architect repair calls per cycle. Without a complete
provider cost ledger the honest estimate is a **range**:

* lower bound (recorded critic cost only, 4 assessments): **~$0.14-0.17**;
* expected full run with drafting and repair calls (not in the saved ledger): **~$0.30-0.80**;
* hard ceiling: the existing session budget cap (`SOWSPRINT_SESSION_BUDGET_USD`, **$2.50** in the current setup).
  The budget machinery stops a run at the cap; no increase or reset on resume is permitted.

A precise estimate requires the cost ledger to include the second provider; that gap is recorded as an open item
for the readiness work.

## Remaining work

1. Owner decision on the live budget (one generation, up to three internal correction cycles, four audits in total, within the existing cost limit).
2. After the run: record the real cumulative cost from `runs.cost_usd`/`run_report.json`; verify the produced objects against the approved delivery plan; keep #298/#303/#272/FIN-509 open until their acceptance requirements are satisfied.

## Preserved constraints

No audit threshold, critic rule, finding or evidence check was changed. The independent verifier acceptance
**FAIL 0.643** is unchanged. No Jira or Notion write was made without a separate human confirmation. Film V3 is not
published. All failed live attempts and their reports are preserved.
