# Phase 5.20B — Revision 9 mandate fix and paid-audit attempt

**Status: TECHNICAL STOP before any paid call — Revision 9 REJECTED — not approved, not published.**
**Paid calls authorised: exactly 3. Paid calls actually made: 0. Cost: USD 0.00.**
**Overall remaining budget: USD 8.813033 (unchanged). Phase cap residual: USD 3.00.**

This report is a truthful record of a stopped experiment. The mandate, the 15/15 gate and the
mandatory validation were completed. The authorised Critic audits were **not** completed because
the executor hit a technical error in its own pre-call request reconstruction, before the provider
was contacted. Per the owner mandate there was **no retry, no repair, no regeneration, no Legal
call and no additional audit**. No document-quality conclusion about Revision 9 can be drawn from
this attempt.

## 1. STEP 1 — mandatory pre-fix (offline) — PASSED

The attached test file was copied verbatim to `tests/test_pr453_audit_mandate.py`
(SHA-256 `f710f0ed68c360deadafb51c728bae9f61da3060a7631a3be278641250d393ba`).

- Baseline at `bdf31ea`: **5 passed, 10 failed**.
- After the fix: **15 passed** (`docs/fin-509/phase5.20b-mandate-tests.log`).
- No test was weakened or edited.
- Additional validator tests: `tests/test_phase520a1_preflight.py` (6) +
  `tests/test_phase520b_mandate.py` (19) = **25 passed**
  (`docs/fin-509/phase5.20b-validator-tests.log`).

The strict consistency logic in `src/sowsprint/review/scenario_b_revision9_a1_preflight.py`
now rejects, for an AUTHORIZED record: a wrong document SHA, audit group, build ID, record
snapshot, audit-plan snapshot, request SHA or config-file SHA; a call count other than exactly
three (0/4 or any mismatch with the 1 primary + 2 diagnostic plan); retry, repair, Legal, extra
audit, regeneration, integration or token-increase grants; contradictory status flags; unknown
authorization fields; and any cap or projected cost above USD 3.00. The pending record still
blocks with `AUTHORIZATION_PENDING`.

A separate mandatory validator and restart-safe journal were added in
`src/sowsprint/review/scenario_b_phase520b_mandate.py`. `validate_call_mandate` is called before
each paid call and before reservation; `begin_call` refuses unless the validator returns ready,
then reserves the next ordinal in an append-only JSONL journal; `settle_call` writes actual
usage. Cumulative calls, used ordinals and spend survive a process restart. An unsettled
reservation or a failed call blocks all further calls. The tests cover restart cumulativity,
budget exhaustion, failed-call stop, ordinal reuse and "no begin_call without a passing validator".

## 2. Owner authorization record

`docs/fin-509/phase5.20b-owner-authorization.json` is the separate owner-authorization record.
The pending record `docs/fin-509/phase5.20a1-authorization-pending.json` and the v1.9.0 pending
configuration are preserved unchanged.

| Item | Value |
|---|---|
| Authorization ID | `SCENARIO-B-PHASE520B-REV9A1-THREE-CRITIC-AUDITS` |
| Status | `AUTHORIZED` (conditional on the 15/15 gate, which passed) |
| Document SHA-256 | `6896fba83059bc202a3c32791977a00b76dab9ec65ecd3cc68d77783eae3c7dc` |
| Snapshot digest | `d61262794521a6cd3c266f4dbe693add299ec5638f2aec21c22f8f9d0bfb5e85` |
| Build ID | `scenario-b-revision-9-build-5.20A1-d61262794521` |
| Audit group | `audit-group-d61262794521a6cd` |
| Canonical Critic request SHA-256 | `1d455c9ea375cb29e8760bcbe48ae8a16cfe51466f2d4252e7bec949cbd7870e` |
| Config v1.9.0 pending SHA-256 | `d777bd419736ac776d60ae6b7aafbffc74a6804ed6dd245b14987c1f5450817b` |
| Critic | GPT-6.1-Terra / OpenAI, max output 12,000 per call |
| Calls | exactly 3: ordinal 1 primary, ordinals 2 and 3 diagnostic, pre-assigned |
| Phase cap | USD 3.00; total project USD 24.00; remaining before run USD 8.813033 |
| Retries / repair / Legal / extra audits | 0 |

The preflight validator and the mandatory validator both returned ready before the run
(`docs/fin-509/phase5.20b-preflight.json`, `phase5.20b-mandate-preflight.json`,
`phase5.20b-mandate-authorization.json`). The pre-run guard passed with zero paid calls.

## 3. What actually happened in the paid-audit attempt

The executor started audit ordinal 1. It wrote freeze entry `0027-freeze-audit-354afa7fe7b5483d`,
then failed in its **own pre-call request reconstruction**:

```
NameError: name 'CritiqueReport' is not defined
```

The failure occurred before any provider/network call. Evidence:

- The call capture `docs/fin-509/phase5.20b-audit-call-1.json` has empty messages, no tokens,
  no model/provider, no cost and `error = "NameError: name 'CritiqueReport' is not defined"`;
  no provider response exists.
- The journal `docs/fin-509/phase5.20b-call-journal.jsonl` contains exactly:
  - `reserve` ordinal 1 at worst-case USD 0.28657;
  - `settle` ordinal 1 with `actual_cost_usd: 0.0`, `success: false`,
    `audit_execution_status: ERROR`.
- The audit record `0028-audit-354afa7fe7b5483d` is `ERROR`; it is not a completed Critic FAIL.
- No `0029`–`0032` entries exist because audits 2 and 3 were not started. Their not-run records
  are preserved as `docs/fin-509/phase5.20b-audit-2-report.json` and
  `phase5.20b-audit-3-report.json`.

**No retry was made.** The executor's guards would in any case refuse to continue: the journal
has a failed ordinal, and the phase is stopped. The remaining authorized ordinals 2 and 3 are
unused but are **not reusable** under this authorization.

## 4. Three-audit table

No payload from GPT-6.1-Terra was received. Raw/calibrated scores therefore do not exist; the
zeros below are failure-audit placeholders, **not measurements**.

| # | Role | Freeze / Audit entry | Execution | Raw → Calibrated | Blocking / Advisory | Grounding / Hallucination | Quality | Cost USD | Actual model |
|---|---|---|---|---|---|---|---|---:|---|
| 1 | primary | `0027-freeze-…` / `0028-audit-…` | **ERROR** | not available → not available | 0 / 0 | not measured / not measured | 0.0 (placeholder, FAIL) | 0.00 | none (provider not called) |
| 2 | diagnostic | not created | **NOT_RUN** | not available | — | — | UNVERIFIED | 0.00 | none |
| 3 | diagnostic | not created | **NOT_RUN** | not available | — | — | UNVERIFIED | 0.00 | none |

Plan compliance: 1 primary + 2 diagnostics were pre-assigned; only the primary attempt was
started, and it stopped before the provider call. No result from any audit was substituted for
another.

## 5. Jaccard / reproducibility

- Finding-set Jaccard across the three audits is **not computable**: audit 1 is an ERROR with no
  findings and audits 2/3 did not run. There is no reproducibility sample. The reported
  "0 findings" is an error placeholder, not agreement between judges.
- The frozen-input reproducibility was verified offline before the attempt: the canonical
  request reproduced SHA `1d455c9e…` and the snapshot reproduced `d6126279…`. The failure
  happened after that verification and before sending the request, so model reproducibility was
  not tested.

## 6. Consolidated findings and discrepancy analysis

`docs/fin-509/phase5.20b-findings-consolidated.json` contains **0 findings**. This is not a
quality verdict: no judge response exists. There are no real-defect, possible-false-positive or
prior-fix confirmations/refutations to consolidate.

`docs/fin-509/phase5.20b-discrepancy-analysis.json` and `.md` preserve that state and add a
`520B-OD-0` owner-decision question: fix the executor defect and decide whether to authorize a
fresh attempt. The deterministic preflight checks for Revision 9 remained green; CF-01/CF-02
remain confirmed as resolved on Revision 9, exactly as before the attempt.

## 7. Five statuses

| Status | Value |
|---|---|
| Audit execution | **INCOMPLETE** (phase); primary audit `ERROR` |
| Document quality | **FAIL** (not assessed; failure-audit placeholder) |
| Candidate acceptance | **REJECTED** |
| Human approval | **NOT_REQUESTED** |
| Publication eligibility | **NOT_ELIGIBLE** |

Revision 9 was persisted in the live store as **rejected** row 9, parent row 8
(snapshot `44cf6f11…`, parent primary audit `0022-audit-f2d51a2ab527fc2d`), snapshot
`d61262794521a6cd3c266f4dbe693add299ec5638f2aec21c22f8f9d0bfb5e85`, audit
`audit-354afa7fe7b5483d`, audit group `audit-group-d61262794521a6cd`. The run is `failed`,
stage `critic`. `audit_passed` is unverified (`NULL`), consistent with the ERROR execution.

## 8. Budget actuals

- Paid calls made: **0** of 3.
- Cost: **USD 0.00**; phase spent USD 0.00; phase cap residual USD 3.00.
- Overall approved spent USD 15.186967; remaining USD 8.813033 (unchanged).
- Ledger: 14 historical attempts preserved; one appended Phase 5.20B attempt row at USD 0.00
  with status ERROR; two historical phase authorisations preserved; one appended Phase 5.20B
  authorization row. No historical row was deleted or edited.
- Authorization remaining: ordinals 2 and 3 unused but not reused; ordinal 1 is consumed as a
  failed reserve/settle. No retry, repair, regeneration, Legal, embedding or integration cost.

The journal, call capture, technical-stop record and budget artifacts are:
`phase5.20b-call-journal.jsonl`, `phase5.20b-audit-call-1.json`,
`phase5.20b-technical-stop.json`, `phase5.20b-budget.json`.

## 9. Persistence and historical invariants

- Audit entries `0001`–`0026` are byte-identical; new entries are only
  `0027-freeze-audit-354afa7fe7b5483d` and `0028-audit-354afa7fe7b5483d`. Audit-store
  verification: **ok**.
- Revisions 1–8 are unchanged; Revision 9 is appended and rejected.
- Old candidates `8de7fb57…` (`phase5.20a-revision-9-candidate.json`), `c64efa0b…`
  (`phase5.19-correction-revision-8-candidate.json`) and the saved parent
  `58982c82…` remain unchanged.
- Clarifications: **16 rows**, 0 open, no new rows; no `source_revision=9` rows were created
  because no finding was produced.
- Historical comparison: **ok**; 595 historical documents, 26 old audit entries and 8 old store
  revisions checked; Scenario A/main database hashes unchanged.
- Baseline: `docs/fin-509/phase5.20b-protected-baseline.json`;
  after-state: `docs/fin-509/phase5.20b-historical-invariants-after.json`.
- The frozen Revision 8 → 9 diff/history remain the preserved Phase 5.20A1 artifacts
  (`phase5.20a1-revision-9-diff.json`, `.md`); the live `revision_history` is in
  `phase5.20b-live-result.json`.

## 10. Workspace / UAT readiness (negative)

- The Workspace remains at **Revision 7**. No Workspace refresh was run.
- Refresh is **not recommended** for this technical stop: row 9 is rejected with only one ERROR
  audit and no document-quality verdict. Showing it as a rejection would conflate a runner
  defect with a document judgement.
- If the lead chooses to display the rejected row anyway, the script's readiness check must not
  require three audits. Proposed command (only after the lead verifies the parallel Issue #454
  work is safe and chooses to refresh):
  `.venv/bin/python scripts/phase517e_workspace_refresh.py --contour real --require-revision 9`
- The normal accepted path remains
  `.venv/bin/python scripts/phase517e_workspace_refresh.py --contour real --require-revision 9 --require-audits 3`
  but is not applicable now.
- UAT is **not ready**; no acceptance pack, accepted PDF, review report or Jira/Notion dry-run
  plan was produced. Rejected PDF/Word were produced:
  `phase5.20b-revision-9-rejected-candidate.pdf` and `phase5.20b-revision-9-word.docx`.

## 11. Mandate-compliance statement

No commit; no human approval on the owner's behalf; no publication, provisioning, Jira, Notion,
Film, verifier or customer contact. External writes: **0**. No secret was printed. The other
agent's Issue #454 files (`src/sowsprint/workspace/*`, `demo/*`, provisioning/auth tests) and
`data/workspace-*` were not modified by this work. The owner authorization record is preserved;
the pending record and v1.9.0 configuration remain untouched.

## 12. Next owner decision and gaps

1. The immediate blocker is the executor's pre-call `NameError` (missing `CritiqueReport`
   import) and the post-run evidence-summary ordering issue. Both are fixed in the uncommitted
   scripts (`scripts/phase520b_run.py`): the import is added and the evidence summary tolerates
   the audit report being written after it (with the final binding refreshed at the end). These
   fixes were **not** exercised by another paid run.
2. Decide whether to issue a **new, separate** authorization for a fresh Phase 5.20B attempt
   (new authorization ID, new call journal/ordinals and a fresh preflight). Do not reuse the
   current authorization's remaining ordinals or the failed journal.
3. If authorised, re-run exactly 3 independent audits on the same frozen Revision 9 build, with
   no retry on technical error. Then follow the pass/fail branch in the original mandate.
4. Do not request human approval, approve, publish, provision or refresh Workspace/UAT on the
   basis of this technical stop.

**Gaps:** 0 paid calls; no Critic verdict; no raw/calibrated scores; no grounding/hallucination
measurement; no Jaccard/reproducibility result; no UAT-ready artifacts; no acceptance.

## 13. Post-stop offline verification (no paid retry)

After the technical stop, the two runner fixes were exercised offline only: `scripts/phase520b_precall_check.py` reconstructs the pre-call request from deep-sorted inputs/candidate for all three pre-assigned sessions under the prompt patches and compares it with the authorised canonical request SHA `1d455c9e…`. Result: **all three sessions match** (`docs/fin-509/phase5.20b-precall-offline-check.json`, test `tests/test_phase520b_precall_offline.py`); no provider/network call, no paid call, no retry, no document change. This confirms the `CritiqueReport` import path for a future separately authorised attempt but does not replace the fresh preflight/journal required by the owner decision.
