# AI-REPAIR-01 Phase 2 — readiness report and cost estimate (#311, #323)

**Status: NOT READY to request a new live budget.** All deterministic acceptance evidence is in place except the
integration of the new repair pieces into the live cycle (#322/#324/#325/#326), which the owner criteria require
together with this report. No live generation is requested now.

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
| Wiring of Targeted Clause Repair, Candidate Acceptance and revision history into the cycle | **OPEN** | modules and tests exist (#324, #325, #326, #322 helpers); the automatic repair/revise loop does not yet emit structured `RepairEdit`s, does not run `evaluate_candidate`, and does not persist the initial draft as its own revision |

## Cost estimate for one future controlled live run

Configuration permitted by the owner: one generation, up to three internal correction cycles, four audits in total,
within the existing financial limit.

**Observed data (recorded in `data/artifacts/<run>/run_report.json`):**

| Run | Recorded cost | Recorded calls |
| :-- | :-- | :-- |
| `run-6521f215cc54` (attempt 1) | **$0.0349** | 1 (critic) |
| `run-7e0941225880` (attempt 2, one automatic repair) | **$0.0422** | 1 (critic) |
| `run-8edd9ef439d9` (attempt 3) | no `run_report.json` was written | unknown |

**Important limitation:** the saved cost ledger only records the critic/completion side (one call, ~$0.035-0.042 per
run); the drafting/architect calls made through the other provider are **not** included in these numbers. The
recorded figures are therefore a lower bound, not the full run cost.

**Estimate for one controlled run:** per-call critic cost is ~$0.035-0.042; a run with four assessments and up to
three repair cycles adds one generation plus up to three Legal/Architect repair calls per cycle. Without a complete
provider cost ledger the honest estimate is a **range**:

* lower bound (recorded critic cost only, 4 assessments): **~$0.14-0.17**;
* expected full run with drafting and repair calls (not in the saved ledger): **~$0.30-0.80**;
* hard ceiling: the existing session budget cap (`SOWSPRINT_SESSION_BUDGET_USD`, **$2.50** in the current setup).
  The budget machinery stops a run at the cap; no increase or reset on resume is permitted.

A precise estimate requires the cost ledger to include the second provider; that gap is recorded as an open item
for the readiness work.

## Remaining work before the readiness report can be resubmitted

1. **Wire #326/#325/#324/#322 into the loop**: Legal repair mode returns structured `RepairEdit`s; deterministic
   validate/apply/verify; fresh audit; `evaluate_candidate` decides acceptance; a rejected candidate is kept in
   history with its reason and the parent stays current; the initial draft is revision 1 and every candidate its own
   revision (parent digest, audit ID, report).
2. **Complete the cost ledger** so a new estimate includes both providers, or record the actual spend of the run
   from the session ledger before requesting the budget.
3. Keep the 18/18 AR matrix and the full regression suite green after the wiring.

## Preserved constraints

No audit threshold, critic rule, finding or evidence check was changed. The independent verifier acceptance
**FAIL 0.643** is unchanged. No Jira or Notion write was made without a separate human confirmation. Film V3 is not
published. All failed live attempts and their reports are preserved.
