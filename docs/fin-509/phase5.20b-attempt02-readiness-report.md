# Phase 5.20B · Scenario B · Revision 9 · Attempt 02 — readiness report

**Verdict: READY to launch Attempt 02.** No precondition blocker remains. The lead launches the
actual three paid Critic calls after reviewing this evidence. **No paid LLM call, network call,
real audit-trail append, budget-ledger write or live Scenario B store write was made in this
step.** Approval, publication, provisioning, Jira/Notion, Film and customer contact were not
performed. Changes remain uncommitted.

## 1. Attempt authorization and journal

| Artifact | Path |
|---|---|
| New attempt authorization | `docs/fin-509/phase5.20b-attempt02-authorization.json` |
| New append-only journal (ordinals 1–3) | `docs/fin-509/phase5.20b-attempt02-call-journal.jsonl` |
| New preflight | `docs/fin-509/phase5.20b-attempt02-preflight.json` |
| Machine-readable readiness | `docs/fin-509/phase5.20b-attempt02-readiness.json` |
| Offline dry-run evidence | `docs/fin-509/phase5.20b-attempt02-offline-dryrun.json` |

The authorization is a separate record for **`SCENARIO-B-PHASE520B-REV9A1-ATTEMPT-02`**, attempt 2.
It binds the same frozen inputs (Revision 9/index 8, build
`scenario-b-revision-9-build-5.20A1-d61262794521`, document SHA
`6896fba83059bc202a3c32791977a00b76dab9ec65ecd3cc68d77783eae3c7dc`, snapshot
`d61262794521a6cd3c266f4dbe693add299ec5638f2aec21c22f8f9d0bfb5e85`, group
`audit-group-d61262794521a6cd`, config v1.9.0 SHA
`d777bd419736ac776d60ae6b7aafbffc74a6804ed6dd245b14987c1f5450817b`, canonical request SHA
`1d455c9ea375cb29e8760bcbe48ae8a16cfe51466f2d4252e7bec949cbd7870e`), Critic
`gpt-6.1-terra`/OpenAI, 12,000 output tokens per call, and one primary followed by two
diagnostics in separate new sessions. It closes Attempt 01 explicitly.

- **Old authorization refused:** the closed ID `SCENARIO-B-PHASE520B-REV9A1-THREE-CRITIC-AUDITS`
  is rejected as an Attempt 02 authorization (`OLD_AUTHORIZATION_NOT_ACCEPTED`); the validator
  does not accept it for calls.
- **Attempt-01 ordinals 2 and 3 are non-reusable:** the old journal has only ordinal 1 reserved and
  settled (ERROR, USD 0.00); ordinals 2/3 are recorded as closed and are never used by Attempt 02.
  Attempt 02 has its own ordinals 1–3 in its own journal.
- **One shared cap:** both attempts share the single Phase 5.20B USD 3.00 cap.
  `additional_cap_usd` is 0.0, `does_not_add_phase_cap` is true, and no second cap row was added to
  the budget ledger. The overall USD 24.00 budget is counted once.
- **Journal starts header-only:** 0 calls used, 0 reserved settled, 0 failed, USD 0.00. It has not
  reserved any real ordinal. Reservation and settlement are append-only and file-locked; a
  restart re-reads the same journal.

## 2. Launching from the actual post-0028 state

The active launch path is:

```bash
.venv/bin/python scripts/phase520b_attempt02_run.py --verify   # read-only guard
.venv/bin/python scripts/phase520b_attempt02_run.py --live     # lead runs the actual 3 calls
```

The old `scripts/phase520b_run.py --live` remains the closed Attempt 01 historical runner and is
**not** the Attempt 02 launch path. It expects Attempt 01 state and must not be used.

The Attempt 02 preflight was generated from the actual state and verifies:

- live store: 9 revision rows, `current_version` 9, row 9 is the original rejected Attempt 01
  result (audit execution ERROR, no Critic response, `audit_passed` null) with existing original
  audit group;
- audit trail: 28 records; revision-9 entries exactly
  `0027-freeze-audit-354afa7fe7b5483d` and `0028-audit-354afa7fe7b5483d`; store verification OK;
- budget ledger: 15 attempts (14 historical + Attempt 01), Phase 5.20B spent USD 0.00, overall
  spent USD 15.186967 / remaining USD 8.813033; 3 ledger authorization rows total (2 historical
  plus the closed Attempt 01), no Attempt 02 cap row;
- clarifications: 16 total, 0 open;
- two attempt authorization files (closed Attempt 01 + Attempt 02);
- expected new audit entries for a complete Attempt 02: **0029–0034** (three freeze/audit pairs).

Launch selection uses the group, exact attempt ID, exact existing entry IDs and the expected new
entry pair; any ambiguity or changed fingerprint stops the launch before a paid call. The per-call
validator runs before each freeze and again immediately before reserving each ordinal. The
reservation is persisted before the network call; an unsettled/failed call blocks the next call.
A technical error on call 1 prevents calls 2 and 3. No retry, Legal, repair, regeneration, extra
audit, failed-model fallback or integration call is implemented.

The live launch persists the three calls, audit result, row-9 Attempt 02 outcome and both-attempt
history, and records Workspace-visible statuses. Preparing the accepted PDF, Word, review report,
Revision 8 comparison and Workspace refresh after a successful real run remains the follow-on
finalization step; it is not performed by this precondition runner, and no automatic approval or
publication is ever performed.

## 3. History preservation (row 9 has both outcomes)

Before row 9 is updated, the complete original Attempt 01 row is appended to the append-only
history file. The single row 9 then carries the Attempt 02 outcome while embedding both attempts
in `audit_report.attempt_history`; the saved Attempt 02 row is appended to the same history file
afterwards. If the history cannot be written first, the row is not overwritten. A row already
marked Attempt 02 refuses a second overwrite. The original Attempt 01 audit report is retained in
the row history entry and its full row snapshot is in the history file.

- Attempt 01 stays a technical stop with **"Audit not completed. Document quality not assessed."**
  (`Audit not completed. Document quality not assessed.`), no Critic response and no findings-based
  quality confirmation. Its placeholder `quality_score = 0.0` is displayed as not assessed and is
  excluded from quality comparisons and correction statistics.
- Attempt 02 quality is assessed only when a real Critic response exists. A technical stop on
  Attempt 02 is likewise marked not assessed and does not confirm quality.
The Workspace module is intentionally untouched (it is owned by the parallel Issue #456 work).
Both outcomes are embedded in row 9 `audit_report.attempt_history` and exposed by the read-only
Workspace status helper; rendering them in an existing Workspace screen requires the
workspace-owning agent/lead to consume that field.

- `WorkspaceService.case` reads the row: the all-PASS isolated cycle produced business status
  **"Ready for approval"**, `approvable = true`, Candidate Acceptance ACCEPTED, human approval
  **NOT_REQUESTED**, publication **NOT_ELIGIBLE**, and the complete audit binding OK. The
  technical-error cycle produced **"Review required"**, `approvable = false`, still human approval
  NOT_REQUESTED. Workspace was read only; no approval or publication action was taken.

## 4. Offline dry-run evidence

Run on isolated copies of the post-0028 state with the local fake OpenAI SDK replacement (no
network, no real key, synthetic responses clearly labelled). The real runner path was exercised:
preflight → attempt authorization/validator → freeze → reserve ordinal → actual request
reconstruction and frozen request-SHA check → fake provider → response processing → cost
calculation → audit-trail persistence → budget attempt persistence → row 9 attempt history save →
Workspace status read.

| Scenario | Result | Audit trail | Synthetic provider calls | Real paid calls | Network | Workspace |
|---|---|---|---|---|---|---|
| All-PASS | accepted, 3/3 PASS/PASS/ACCEPTED, 0 findings | 0029–0034 | 3 | 0 | 0 | Ready for approval; human NOT_REQUESTED |
| Technical error on call 1 | rejected, only primary ERROR; calls 2/3 not started | 0029–0030 | 1 | 0 | 0 | Review required; human NOT_REQUESTED |

- All-PASS fake cost: USD 0.070628 per call, total USD 0.211884; phase spend USD 0.211884,
  phase remaining USD 2.788116; overall spent USD 15.398851 / remaining USD 8.601149. This is
  **synthetic** cost in an isolated copy; live budget remains USD 15.186967 / USD 8.813033.
- Technical-error fake cost: USD 0.00; phase remaining USD 3.00; no fake calls 2/3.
- Both attempt outcomes are present in the isolated history files, and both rows are retained.
- The `RuntimeNetworkProbe` observed zero network/process/browser activity. The live protected
  hashes were identical before and after the dry-run. Synthetic labels are present on responses,
  results, audit data and history.
- Audit-trail entries for Attempt 02 and row 9 changes exist only inside the isolated copies. The
  live audit trail is still 28 records and live row 9 is still Attempt 01.

## 5. Negative-case matrix

All 10 exercised negative cases blocked:

| Case | Expected | Observed | Primary blocker |
|---|---|---|---|
| Old authorization | block | block | `OLD_AUTHORIZATION_NOT_ACCEPTED` |
| Old authorization ordinals 2/3 closed | block | block | old authorization refused; old journal used [1], unused [2,3] |
| Repeated ordinal | block | block | `CALL_ORDINAL` |
| Request SHA mismatch | block | block | `ATTEMPT_AUTHORIZATION_FROZEN_INPUT` |
| Attempt membership mismatch | block | block | `ATTEMPT_NUMBER_MISMATCH` |
| Extra phase cap | block | block | `ATTEMPT_AUTHORIZATION_CAP` |
| Reserved call repeated after restart | block | block | `CALL_ORDINAL` |
| Reserved-call uncertainty after restart | block | block | `CALL_ORDINAL` (unsettled reservation) |
| Budget exceed | block | block | `BUDGET_EXCEEDED` |
| Technical error on first call | block | block | `PREVIOUS_CALL_FAILED` |

The journal reader also rejects duplicate `attempt_open` headers, a second authorization ID and
non-attempt events. The attached Critic test independently covers the wrong request-SHA case for
all three sessions.

## 6. Tests and lint

| Check | Result | Log |
|---|---|---|
| Attached `tests/test_pr455_critic_offline.py` (verbatim SHA `c370b341…1ae62f`) | **6 passed** | `docs/fin-509/phase5.20b-attempt02-attached-tests.log` |
| Original authorization mandate (`test_pr453_audit_mandate.py`) | **15 passed** | `docs/fin-509/phase5.20b-attempt02-mandate-15-tests.log` |
| Validator/journal + preflight + precall (`test_phase520b_mandate.py`, `test_phase520a1_preflight.py`, `test_phase520b_precall_offline.py`) | **26 passed** | `docs/fin-509/phase5.20b-attempt02-validator-preflight-tests.log` |
| New Attempt 02 tests (`test_phase520b_attempt02.py`) | **12 passed** | `docs/fin-509/phase5.20b-attempt02-new-tests.log` |
| Targeted total | **59 passed** | — |
| Ruff on changed/new files | **All checks passed!** | `docs/fin-509/phase5.20b-attempt02-ruff.log` |

The full test suite was not run in this step; it is deferred to the lead/CI. Tests were not
weakened. The attached Critic test file is byte-identical to the supplied attachment.

## 7. Protected data and budget comparison

| Protected item | Before / after |
|---|---|
| Live runs DB SHA-256 | `afe944e4d888d6c04e49a1b7533a84bbab5e9fa50fa0a61061971a3b3b73016f` (unchanged) |
| Live clarifications DB SHA-256 | `9716e56a8964412391efdd976085fb44dc6268246dc320823cbbb2b9f20fa9ec` (unchanged) |
| Audit-trail tree SHA-256 | `c3aedf3c8f47eb5048a957b02e4340a70092bdfdfad7de4b7b719bccb675aae7` (unchanged; 28 records) |
| Budget ledger SHA-256 | `3dfd7dd3a1af33dc16455d7066729ddd3243b2f720990bed011ca9c714c5b8ef` (unchanged) |
| Old authorization SHA-256 | `61b1bc0edab9374b5befc1f8875a144579701b6a9523327ee5645bf9f78679ee` (unchanged) |
| Old journal SHA-256 | `9b5faa0ae81c31074d6604a93a758643bf2543ffb064829ba261327d417d00d6` (unchanged) |
| Row 9 logical state | original Attempt 01 ERROR row, `audit_report` SHA-256 `2934b2e112783767ea60d00c46ce02061eabe00f27cf0d589ee08a01efbcaa3d` (unchanged) |

The before/after manifest covers 498 protected files (live state, audit trail, budget, frozen
inputs and all Attempt 01 artifacts). No changed, missing or added protected file. Full details:
`docs/fin-509/phase5.20b-attempt02-protected-baseline.json` and
`docs/fin-509/phase5.20b-attempt02-protected-comparison.json`.

- Phase 5.20B total spent remains **USD 0.00** of the shared **USD 3.00** cap; cap unspent.
- Overall total remains **USD 15.186967** spent, **USD 8.813033** remaining of **USD 24.00**.
- Continuation cap remains USD 5.00 with USD 1.42757 spent / USD 3.57243 remaining; no cap or
  remaining-budget increase was made.
- Ledger remains 15 attempts and 3 phase-authorization rows; no Attempt 02 cap row was added.

Transient empty SQLite `-wal`/`-shm` sidecars created by test-time read connections to the live
`runs.db` were removed after verification. The `runs.db`, clarifications DB, audit trail, budget
and logical row-9 state remain unchanged.

## 8. Checklist

- [x] Separate Attempt 02 authorization + journal with ordinals 1–3
- [x] Old authorization ID refused; Attempt 01 ordinals 2/3 closed and non-reusable
- [x] Exact frozen inputs/hashes, 3 calls (1 primary + 2 diagnostics), 12,000 tokens/call
- [x] Single shared USD 3.00 phase cap; no additional cap; overall USD 24.00 unchanged
- [x] Post-0028 launch selection by group, attempt ID and exact entry IDs; ambiguity blocks
- [x] Attempt 01 and both outcomes preserved; technical-stop quality semantics and 0.0 exclusion
- [x] Full three-call offline cycle on isolated copies through the real runner helpers
- [x] Synthetic provider responses, clearly labelled; zero network; zero live store writes
- [x] All-PASS Workspace status Ready for approval; human approval NOT_REQUESTED
- [x] Technical error on call 1 stops calls 2/3; history and Workspace status tested
- [x] Negative matrix (old auth, ordinal reuse, SHA, reserved ambiguity, budget, technical error)
- [x] Attached 6/6, mandate 15/15, validator/preflight 26/26, new 12/12; Ruff clean
- [x] Protected data and budget unchanged; live audit-trail entries 0029–0034 not appended here
- [x] No paid call, no external write, no commit

**Lead next step:** review this evidence, then run the actual Attempt 02 launch with
`.venv/bin/python scripts/phase520b_attempt02_run.py --live`. If the real run returns a technical
error, incomplete response or limit violation, it stops and records the remainder; a further
attempt requires a new owner decision.
