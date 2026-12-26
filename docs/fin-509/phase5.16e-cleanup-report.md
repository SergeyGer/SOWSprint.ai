# Phase 5.16E — Conditionally approved test-store cleanup (764,806 rows)

**Date:** 2026-12-26 (UTC)
**Scope:** Phase 5.16E only — the conditionally approved deletion of the exact 764,806-row test-only
set from `data/runs.db`, `data/checkpoints.db` and `data/clarifications.db`, after fresh inventory,
fresh backup with restore verification and a fresh dry run. No paid/network call, no commit, no
approval/publication/Jira/Notion/Film/verifier, no pytest, no VACUUM/REINDEX/rebuild, and no
artifact-directory change.

## 1. Bottom line

- **PASS.** The approved set was independently recomputed from current data and is **exactly
  764,806 rows** with the same IDs, row counts, table totals and scope as the 5.15E list. No
  target was added, removed or changed.
- **Deleted exactly 764,806 rows** from the three affected stores: runs 6,997; revisions 9,781;
  decisions 1,694; events 2,879; operations 68,992; checkpoints 61,925; writes 612,428;
  clarifications 110.
- **Integrity:** `PRAGMA integrity_check = ok` and `PRAGMA foreign_key_check = 0 rows` on all six
  main stores after cleanup. No target row remains. All 13 protected groups present before and
  after with identical logical fingerprints.
- **Protected data unchanged:** Scenario A (`run-0627ffc6a2ac`, Revisions 1–6, 9 answers), the
  live Scenario B store (currently Revision 6, 14 clarifications), all 12 new Workspace SQLite
  stores, the 177-file audit trail, baseline/demo/replay records, approvals/provisioning records
  and all 9,429 artifact-directory entries were unchanged by this phase.
- **No VACUUM/REINDEX/ANALYZE/rebuild.** Main store file sizes are unchanged (the 3.7 GB
  checkpoints store stays allocated); no rows outside the approved set were deleted.
- **No restore was needed.** The fresh backup and its restore test are retained.
- **Deviation:** the first cleanup invocation aborted before any SQL write or commit because of a
  temp-table context-manager bug (`OperationalError: no such table: _phase515e_ids`); its evidence
  is preserved in [phase5.16e-cleanup-attempt1-failed.json](phase5.16e-cleanup-attempt1-failed.json).
  The retry succeeded. Details are in section 10.

## 2. Mandatory preconditions (owner 5.16E)

| Condition | Evidence | Verdict |
|---|---|---|
| 1. No parallel writer on the six main stores | No process held any main store open at inventory, backup or cleanup preflight; main WALs were empty; main mtimes were static since 2026-12-25 17:17 UTC until cleanup. The only pytest process was a 16-day-old sleeping VSCode `--collect-only` collector with no DB file descriptors; it was not started by this phase. | PASS |
| 2. Fresh re-inventory including Revision 5/6 and Workspace stores | 20 SQLite stores found (6 main, 2 Scenario B, 12 new Workspace), plus 2 zero-byte checkpoint placeholders; approved set recomputed exactly. | PASS |
| 3. Fresh full backup + SHA-256 manifest + restore test | `/root/projects/SOWSprint-backups/phase516/`, 20 SQLite stores + 8 sidecars + 2 placeholders + 177 audit files + manifest/README, 209 files in `SHA256SUMS`; restore test re-opened every backup and matched logical hashes. | PASS |
| 4. Dry run on fresh copies | 764,806 rows deleted on copies; integrity/FK, protected records, residual orphans and Scenario B/Workspace/audit-trail file hashes all passed. | PASS |
| 5. Approved-set identity and protected preservation | IDs/counts identical; target IDs disjoint from protected IDs; all protected groups present. | PASS |
| 6. Deletion in one transaction per store, child-first | runs.db: operations → events → decisions → revisions → runs; checkpoints.db: writes → checkpoints; clarifications.db: clarification_requests. No other stores written. | PASS |
| 7. Post-cleanup verification | Counts, hashes, integrity/FK, protected fingerprints, orphan residuals and protected live files all verified; independent verifier passed. | PASS |
| 8. Restore contingency | No integrity/protected failure occurred; no restore performed. Fresh backup retained. | n/a |

### Precondition 1 detail

- Main stores at inventory and before cleanup: `data/runs.db` 2026-12-25T17:15:56Z,
  `data/checkpoints.db` 2026-12-25T17:17:24Z, `data/clarifications.db` 2026-12-25T13:50:34Z,
  `data/review_workflow.db` / `data/provisioning.db` 2026-12-18T10:15:47Z,
  `data/review_decisions.db` 2026-12-16T19:00:07Z.
- Open-handle scan through `/proc/*/fd`: **no handles** on any main store.
- Main WALs: empty at every pre-write check; main stores are WAL-mode. After the cleanup checkpoint the WAL was empty; the pre-existing tracked 0-byte `runs.db-wal` / `runs.db-shm` were restored from the fresh backup, so no non-empty main WAL remains.
- Pytest-related process observed: PID 710408 (S (sleeping), wchan `wait_for_partner`, cmd `/root/projects/SOWSprint/.venv/bin/python -m pytest -p vscode_pytest --collect-only tests -o addopts= -q --rootdir=/root/projects/SOWSprint`). It holds no DB handles and no test execution
  was started by Phase 5.16E; its origin predates this phase by 16 days.
- Streamlit/other server processes: none held the main stores. Existing Workspace/Scenario B
  activity was on the protected workspace stores and is covered by the unchanged checks below.

## 3. Fresh inventory including Revision 5/6 and new Workspace stores

Artifacts: [phase5.16e-inventory.json](phase5.16e-inventory.json),
[phase5.16e-store-inventory.csv](phase5.16e-store-inventory.csv),
[phase5.16e-approved-set-comparison.json](phase5.16e-approved-set-comparison.json).

Inventory captured at 2026-12-26T14:39:03Z (fresh run) and validated again at backup and cleanup.
It found **20 SQLite files** under `data/` (plus 2 zero-byte non-SQLite checkpoint placeholders):
6 main, 2 Scenario B live, 4 Workspace-5.15c, 4 Workspace-5.16d/real, 4 Workspace-5.16d/synthetic.
12 are new since the 5.15E inventory.

### 3.1 Main stores (byte-identical to the 5.15E snapshot)

| Store | Bytes | Tables (rows) | File SHA-256 |
|---|---|---|---|
| `data/checkpoints.db` | 3,715,903,488 | checkpoints 64,788, writes 639,205 | `506178c1ce67032c0f228dffc5dfd3f3ca547dc549157eae9db8543197f435e6` |
| `data/clarifications.db` | 122,880 | clarification_requests 129 | `991c5c7783bc90faa167e51579620dc28284fca0360ecc01bba779ab6a9b79e2` |
| `data/provisioning.db` | 12,288 | provisioning_confirmations 3 | `57c378c421eb3fc59afe1bf3cc8799bb328fd4a4e63aa8b427c97f4d8bea3b28` |
| `data/review_decisions.db` | 16,384 | correction_resolutions 0, review_decisions 0 | `8f95635f958b8493f93b554ec1dbc1506ccf074e3fa2e113208f6dd4fba51754` |
| `data/review_workflow.db` | 20,480 | approvals 3, correction_resolutions 25, review_decisions 25 | `a6064a34d3be8b887431aa54d1ced58f50010f67144ce627139439e51eaec43c` |
| `data/runs.db` | 128,036,864 | decisions 1,694, events 2,879, operations 90,886, revisions 9,944, runs 7,239 | `6caa6ef97511c2b85ae97805c77d26530a14039b2e97936e23f1a1a4411ee6c6` |

Main file hashes, row counts and schemas all equal the 5.15E inventory/backup; the approved
deletion set is therefore operating on the same data as the 5.15E proposal.

### 3.2 New Workspace and Scenario B stores (protected, read-only inspected)

| Store | Class | Tables (rows) | File SHA-256 (prefix) |
|---|---|---|---|
| `data/scenario_b_live/clarifications.db` | scenario_b_live | clarification_requests 14 | `cd69cf3381423b19…` |
| `data/scenario_b_live/runs.db` | scenario_b_live | decisions 0, events 0, operations 0, revisions 6, runs 1 | `ced91de590139057…` |
| `data/workspace-5.15c/clarifications.db` | workspace | clarification_requests 8 | `39e8eb379e92d6e3…` |
| `data/workspace-5.15c/provisioning.db` | workspace | provisioning_confirmations 1 | `b33cfb5b9e2a8d69…` |
| `data/workspace-5.15c/review_workflow.db` | workspace | workspace_decisions 2 | `f0fba1a34c971e6b…` |
| `data/workspace-5.15c/runs.db` | workspace | decisions 0, events 0, operations 0, revisions 12, runs 9 | `8f66aa34bb8d3d2c…` |
| `data/workspace-5.16d/real/clarifications.db` | workspace | clarification_requests 14 | `41e76baa29c3e299…` |
| `data/workspace-5.16d/real/provisioning.db` | workspace | provisioning_confirmations 0 | `c69254d2f9cada44…` |
| `data/workspace-5.16d/real/review_workflow.db` | workspace | workspace_decisions 0 | `57c386ce19335195…` |
| `data/workspace-5.16d/real/runs.db` | workspace | decisions 0, events 0, operations 0, revisions 6, runs 1 | `6657b6cc575cf5f3…` |
| `data/workspace-5.16d/synthetic/clarifications.db` | workspace | clarification_requests 1 | `8d1d4854d408ef95…` |
| `data/workspace-5.16d/synthetic/provisioning.db` | workspace | provisioning_confirmations 1 | `4c419c35934a4c7a…` |
| `data/workspace-5.16d/synthetic/review_workflow.db` | workspace | workspace_decisions 4 | `715c8e578d10209a…` |
| `data/workspace-5.16d/synthetic/runs.db` | workspace | revisions 8, runs 8 | `b2c7d2a0a9841ba6…` |

- Scenario B live: run `run-scenario-b-live-001` at **Revision 1–6** (current version 6),
  **14 clarifications** (9 answered / 5 open), audit trail **177 files / 5,784,193 bytes**.
  This accounts for Revision 5/6 and the previously noted new Workspace stores.
- Two zero-byte non-SQLite placeholders exist: `data/workspace-5.15c/checkpoints.db` and
  `data/workspace-5.16d/synthetic/checkpoints.db`. They were copied byte-for-byte to the backup;
  they are not SQLite databases yet.

### 3.3 Exact approved-set comparison

| Group | Classification | Targets and rows | Rows | IDs match |
|---|---|---|---|---|
| `incident_residual` | incident-residual | checkpoints 107; writes 1,114 | 1,221 | yes |
| `pytest_owned_runs` | test-only-deletable | runs 6,997; revisions 9,535; decisions 1,694; events 2,879; operations 42,468 | 63,573 | yes |
| `pytest_owned_checkpoints` | test-only-deletable | checkpoints 53,656; writes 527,149 | 580,805 | yes |
| `pytest_orphan_checkpoints` | orphan | checkpoints 8,162; writes 84,165 | 92,327 | yes |
| `pytest_clarifications` | test-only-deletable | clarification_requests 63 | 63 | yes |
| `pytest_orphan_clarifications` | orphan | clarification_requests 47 | 47 | yes |
| `pytest_orphan_revisions` | orphan | revisions 246 | 246 | yes |
| `pytest_orphan_operations` | orphan | operations 26,524 | 26,524 | yes |

**Derived total = 764,806; proposed total = 764,806.** Every target ID list matches exactly
(no missing IDs, no new IDs); every target row count and table total matches; the remaining-after
run/thread/clarification ID sets equal the 5.15E protected `all_remaining` sets (242 runs, 318
checkpoint threads, 19 clarifications); target IDs have zero overlap with protected IDs; and the
13 incident IDs have rows only in checkpoints/writes. **Verdict: the approved deletion set in the
main stores is exactly the previously approved 764,806 rows; no STOP condition.**

## 4. Fresh backup, SHA-256 manifest and restore verification

- Location: `/root/projects/SOWSprint-backups/phase516/` (outside `/tmp` and outside the git
  checkout). The 5.15E directory `/root/projects/SOWSprint-backups/phase515/` was **not
  overwritten**.
- Created 2026-12-26T14:50:10Z. Contents: **20 SQLite stores**, their 8 present sidecars, the
  2 zero-byte placeholders and the 177-file Scenario B audit trail; **209 files** are covered by
  `SHA256SUMS` (verified twice).
- Every source WAL was empty at copy time; every copy is byte-identical to its source; every
  table row count and logical hash matches; every backup passes `integrity_check` and
  `foreign_key_check`.
- **Restore test:** every SQLite backup and placeholder was copied back to
  `/tmp/phase516e-restore-check`, opened, integrity/FK-checked and logically compared with the
  current source; all 22 SQLite/placeholder restore
  checks and the audit-trail file-by-file restore check passed. The temporary copy was then
  removed. `restore_verification.all_ok = yes`.
- Scenario B audit trail manifest SHA-256:
  `873aacb10a87863d98e1b2acf575bc3e9849aa597b377681b4017fe87a0f647a`.
- Manifest: [phase5.16e-backup-manifest.json](phase5.16e-backup-manifest.json);
  checksums: [phase5.16e-backup-SHA256SUMS.txt](phase5.16e-backup-SHA256SUMS.txt).

| Source | Backup file | Backup SHA-256 |
|---|---|---|
| `data/runs.db` | `runs.db` | `6caa6ef97511c2b85ae97805c77d26530a14039b2e97936e23f1a1a4411ee6c6` |
| `data/checkpoints.db` | `checkpoints.db` | `506178c1ce67032c0f228dffc5dfd3f3ca547dc549157eae9db8543197f435e6` |
| `data/clarifications.db` | `clarifications.db` | `991c5c7783bc90faa167e51579620dc28284fca0360ecc01bba779ab6a9b79e2` |
| `data/review_workflow.db` | `review_workflow.db` | `a6064a34d3be8b887431aa54d1ced58f50010f67144ce627139439e51eaec43c` |
| `data/provisioning.db` | `provisioning.db` | `57c378c421eb3fc59afe1bf3cc8799bb328fd4a4e63aa8b427c97f4d8bea3b28` |
| `data/review_decisions.db` | `review_decisions.db` | `8f95635f958b8493f93b554ec1dbc1506ccf074e3fa2e113208f6dd4fba51754` |

All six main backup hashes equal the 5.15E values, confirming no write occurred before the
cleanup mandate.

## 5. Dry run on fresh isolated copies

Executed 2026-12-26T14:52:14Z–2026-12-26T14:57:08Z on `/tmp/phase516e-dryrun` copies of the
8 main/Scenario B stores. Only the copies were opened read-write.
**`dry_run pass = yes`; no failed condition.**

- Applied exactly the approved deletion set; **764,806 rows** deleted on copies, matching every
  group and table total.
- All 8 copies: `integrity_check = ok`, `foreign_key_check = 0`.
- No target row remained; remaining table hashes matched the exact expected rows.
- Protected IDs/fingerprints (including Scenario A revisions 1–6/answers), Scenario B copies,
  audit trail, Workspace files and all main source hashes were unchanged during the dry run.
- Residual orphans after the dry run exactly matched the expected protected/deferred residuals:
  2 replay revisions; 15,257 operations (14,477 baseline + 775 demo/benchmark + 5 unproven);
  90 checkpoint threads (87 baseline + 3 demo) with 791 checkpoints / 7,224 writes; and 10 replay
  clarifications.
- Dry-run evidence: [phase5.16e-dryrun-result.json](phase5.16e-dryrun-result.json),
  [phase5.16e-dryrun-counts.csv](phase5.16e-dryrun-counts.csv),
  [phase5.16e-dryrun-integrity.json](phase5.16e-dryrun-integrity.json),
  [phase5.16e-protected-verification.json](phase5.16e-protected-verification.json).

## 6. Actual deletion counts and before/after row counts

Cleanup executed 2026-12-26T15:00:29Z–2026-12-26T15:03:48Z. Each store deletion was a
single `BEGIN IMMEDIATE` transaction, child-first; the WAL was checkpointed to the main file
after commit so the working stores are self-contained. **No VACUUM/REINDEX/ANALYZE/rebuild.**

Actual deleted rows (one transaction per store):

| Store | Table | Deleted |
|---|---|---|
| `data/runs.db` | decisions | 1,694 |
| `data/runs.db` | events | 2,879 |
| `data/runs.db` | operations | 68,992 |
| `data/runs.db` | revisions | 9,781 |
| `data/runs.db` | runs | 6,997 |
| `data/checkpoints.db` | checkpoints | 61,925 |
| `data/checkpoints.db` | writes | 612,428 |
| `data/clarifications.db` | clarification_requests | 110 |
| **Total** | **3 stores / 8 tables** | **764,806** |

Full before/after counts for all main tables:

| Store | Table | Before | Deleted | After | Expected after | OK |
|---|---|---|---|---|---|---|
| `data/runs.db` | decisions | 1,694 | 1,694 | 0 | 0 | yes |
| `data/runs.db` | events | 2,879 | 2,879 | 0 | 0 | yes |
| `data/runs.db` | operations | 90,886 | 68,992 | 21,894 | 21,894 | yes |
| `data/runs.db` | revisions | 9,944 | 9,781 | 163 | 163 | yes |
| `data/runs.db` | runs | 7,239 | 6,997 | 242 | 242 | yes |
| `data/checkpoints.db` | checkpoints | 64,788 | 61,925 | 2,863 | 2,863 | yes |
| `data/checkpoints.db` | writes | 639,205 | 612,428 | 26,777 | 26,777 | yes |
| `data/clarifications.db` | clarification_requests | 129 | 110 | 19 | 19 | yes |
| `data/review_workflow.db` | approvals | 3 | 0 | 3 | 3 | yes |
| `data/review_workflow.db` | correction_resolutions | 25 | 0 | 25 | 25 | yes |
| `data/review_workflow.db` | review_decisions | 25 | 0 | 25 | 25 | yes |
| `data/provisioning.db` | provisioning_confirmations | 3 | 0 | 3 | 3 | yes |
| `data/review_decisions.db` | correction_resolutions | 0 | 0 | 0 | 0 | yes |
| `data/review_decisions.db` | review_decisions | 0 | 0 | 0 | 0 | yes |

**All counts match; the dry-run and actual deleted-row maps are identical**
(`dryrun_vs_actual.match = yes`).

### Integrity and foreign keys after cleanup

| Store | integrity_check | foreign_key_check rows |
|---|---|---|
| `data/runs.db` | `ok` | 0 |
| `data/checkpoints.db` | `ok` | 0 |
| `data/clarifications.db` | `ok` | 0 |
| `data/review_workflow.db` | `ok` | 0 |
| `data/provisioning.db` | `ok` | 0 |
| `data/review_decisions.db` | `ok` | 0 |

No target row remains (all 8 target table predicates = 0). Final main file SHA-256:

| Store | Final SHA-256 |
|---|---|
| `data/runs.db` | `6b1d57d4d1a9299f89ca2416bba4b97577b40ccdc4910d1a93486dc636f9ba61` |
| `data/checkpoints.db` | `943c9a8fa62564f5125f2f9f88db0dac89c31492a2c7a0065afa0ea1acd4b12e` |
| `data/clarifications.db` | `7339759d5df5a7d60b6ff585d2b8f87aeb672d282c725cd2431098b0e2306223` |
| `data/review_workflow.db` | `a6064a34d3be8b887431aa54d1ced58f50010f67144ce627139439e51eaec43c` |
| `data/provisioning.db` | `57c378c421eb3fc59afe1bf3cc8799bb328fd4a4e63aa8b427c97f4d8bea3b28` |
| `data/review_decisions.db` | `8f95635f958b8493f93b554ec1dbc1506ccf074e3fa2e113208f6dd4fba51754` |

## 7. Protected-data verification

All **13** protected groups were present before and after cleanup, and all 13 logical group
fingerprints were identical before/after. This includes Scenario A, Scenario B, approvals/
provisioning, replay, baseline, Workspace-demo runs/threads, demo threads, deferred demo/benchmark
and unproven operations, anonymous runs, dbg, and all remaining rows.

| Protected group | Present before | Present after | Fingerprint unchanged |
|---|---|---|---|
| `scenario_a` | yes | yes | yes |
| `scenario_b` | yes | yes | yes |
| `approvals_provisioning` | yes | yes | yes |
| `replay` | yes | yes | yes |
| `baseline_pending_owner_decision` | yes | yes | yes |
| `workspace_approval_demo_other` | yes | yes | yes |
| `workspace_approval_demo_orphan_threads` | yes | yes | yes |
| `demo_orphan_threads` | yes | yes | yes |
| `deferred_demo_benchmark_orphan_operations` | yes | yes | yes |
| `unproven_orphan_operations` | yes | yes | yes |
| `anonymous_runs` | yes | yes | yes |
| `dbg_run` | yes | yes | yes |
| `all_remaining_after_proposed_cleanup` | yes | yes | yes |

Specific evidence:

- **Scenario A:** `run-0627ffc6a2ac` remains; revisions 1–6 (`[1, 2, 3, 4, 5, 6]`) and all
  9 clarification answers are identical before/after and equal the protected artifact lists.
- **Scenario B:** live files unchanged before/after —
  `data/scenario_b_live/runs.db` SHA-256
  `ced91de5901390573ff28f2a961b4fbec52a94b63ab2c6c8c11b4182558ba56f`, and
  `data/scenario_b_live/clarifications.db` SHA-256
  `cd69cf3381423b19dc7e7c870aaff4020a8d8cae01831667ee9243e5c6c529bd`; logical fingerprint
  unchanged; current state Revision 1–6 and 14 clarifications. Audit trail 177 files, manifest
  SHA-256 `873aacb10a87863d98e1b2acf575bc3e9849aa597b377681b4017fe87a0f647a` unchanged.
- **Workspace stores:** all 12 SQLite files and all 270
  Workspace files (including `workspace_decisions` tables and metadata) were unchanged; the 2
  zero-byte placeholders were unchanged.
- **Review/provisioning/user decisions:** `review_workflow.db` still has 3 approvals, 25 review
  decisions and 25 correction resolutions; `provisioning.db` still has 3 confirmations;
  `review_decisions.db` remains empty; file hashes are unchanged. The Scenario B audit trail and
  all Workspace user decision tables are unchanged.
- **Baseline/demo/replay:** all protected baseline runs (213), demo/benchmark records, replay
  records and unproven operations remain. They are intentionally not in this deletion.
- **Artifact directories:** 9,429 top-level artifact entries
  before and 9,429 after; no files were deleted or modified.
- **Untouched main stores:** `review_workflow.db`, `provisioning.db` and `review_decisions.db`
  kept their exact pre-cleanup file hashes.
- Independent read-only verifier: [phase5.16e-post-cleanup-verification.json](phase5.16e-post-cleanup-verification.json)
  — **pass = yes**.

No network/paid call or external service was used; all checks were local SQLite/hash operations.

## 8. Remaining orphan rows

After cleanup the residual orphan counts are exactly the expected protected/deferred residuals
(replay, baseline, demo/benchmark and unproven), not replay-only. The actual composition is:

| Residual group | Actual rows | Expected | Composition |
|---|---|---|---|
| orphan revisions | 2 | 2 | replay-opus/replay-sonnet (2) |
| orphan operations | 15,257 | 15,257 | 14,477 baseline + 775 demo/benchmark + 5 unproven |
| orphan decisions / events | 0 / 0 | 0 / 0 | none |
| orphan checkpoint threads | 90 | 90 | 87 baseline + 3 demo |
| orphan checkpoints | 791 | 791 | 764 baseline + 27 demo |
| orphan writes | 7,224 | 7,224 | 6,971 baseline + 253 demo |
| orphan clarifications | 10 | 10 | 10 replay |

Composition matched the protected groups: 2 replay revisions; 15,257 operations = 14,477 baseline
orphan + 775 demo/benchmark + 5 unproven; 90 checkpoint threads = 87 baseline + 3 demo, with 791
checkpoints = 764 + 27 and 7,224 writes = 6,971 + 253; 10 replay clarifications. No unexpected
orphan remains.

## 9. No VACUUM / no rebuild confirmation

- `VACUUM`: **not run**. `REINDEX`: **not run**. `ANALYZE`: **not run**. Any rebuild: **not run**.
- `data/checkpoints.db` remains 3,715,903,488
  bytes (before 3,715,903,488); all six main
  file sizes are unchanged. The 3.7 GB file keeps its allocated pages.
- Row-level deletion only; free pages were not reclaimed. A future VACUUM/rebuild remains a
  separate owner decision and would require its own approval/backup.

## 10. Deviations, incidents and owner actions

1. **First cleanup invocation aborted before any data write** (2026-12-26T14:58:10Z–
   2026-12-26T14:59:20Z): `OperationalError: no such table: _phase515e_ids` due to calling the 5.15E temp-ID context
   manager as a plain function. `processed_stores=[]`, `deleted_total=0`, no restore. All six main
   store file hashes remained identical to inventory. Preserved:
   [phase5.16e-cleanup-attempt1-failed.json](phase5.16e-cleanup-attempt1-failed.json) and
   [phase5.16e-cleanup-attempt1.log](phase5.16e-cleanup-attempt1.log). The retry succeeded.
2. **Tracked stale sidecars (resolved):** the failed open/close of the WAL-mode `data/runs.db`
   caused SQLite to remove its pre-existing tracked empty companions `data/runs.db-shm` and
   `data/runs.db-wal` (0-byte WAL). Main store bytes were unchanged by that attempt. Both files
   were restored byte-for-byte from the fresh backup at 2026-12-26T15:09:21Z; `runs.db` remained
   integrity/FK-clean and the restored sidecar hashes equal the pre-phase tracked files. Evidence:
   [phase5.16e-post-cleanup-sidecars.json](phase5.16e-post-cleanup-sidecars.json).
3. **Stale VSCode pytest collector:** PID 710408,
   sleeping in `wait_for_partner`, no DB handles. No pytest run was started by this phase; the
   collector was not killed.
4. **Scenario B is live and already at Revision 6 / 14 clarifications / 177 audit files.** These
   are pre-existing external changes, not caused by 5.16E; the fresh backup/tests use that current
   state. The 5.15E Scenario B snapshot is not used for restore.
5. **Intentionally retained:** 213 `baseline-*` runs and associated closures, demo/benchmark
   records, 5 unproven orphan operations, replay records, approvals/provisioning, Scenario A/B,
   and all Workspace stores. Their deletion would require a separate explicit mandate.
6. **Artifacts:** no `data/artifacts/run-*` directory was deleted or changed; artifact cleanup is
   a separate decision.
7. **Backup retention:** keep `/root/projects/SOWSprint-backups/phase515/` and the new
   `/root/projects/SOWSprint-backups/phase516/` until an owner accepts the cleanup.
8. **No restore was triggered** (integrity and protected checks passed). **No commit was made.**

## 11. Evidence and reproducibility

- Main cleanup manifest: [phase5.16e-cleanup-result.json](phase5.16e-cleanup-result.json)
  (per-table deleted rows, before/after snapshots, hashes, protected verification, backup paths/
  SHA-256 and dry-run-vs-actual).
- Before/after snapshots: [phase5.16e-snapshots-before.json](phase5.16e-snapshots-before.json),
  [phase5.16e-snapshots-after.json](phase5.16e-snapshots-after.json).
- Cleanup counts CSV: [phase5.16e-cleanup-counts.csv](phase5.16e-cleanup-counts.csv).
- Fresh inventory and comparison: [phase5.16e-inventory.json](phase5.16e-inventory.json),
  [phase5.16e-approved-set-comparison.json](phase5.16e-approved-set-comparison.json),
  [phase5.16e-approved-set-diff.csv](phase5.16e-approved-set-diff.csv).
- Backup: [phase5.16e-backup-manifest.json](phase5.16e-backup-manifest.json),
  [phase5.16e-backup-SHA256SUMS.txt](phase5.16e-backup-SHA256SUMS.txt).
- Dry run: [phase5.16e-dryrun-result.json](phase5.16e-dryrun-result.json),
  [phase5.16e-protected-verification.json](phase5.16e-protected-verification.json).
- Independent post-cleanup verification:
  [phase5.16e-post-cleanup-verification.json](phase5.16e-post-cleanup-verification.json).
- Tracked sidecar restoration:
  [phase5.16e-post-cleanup-sidecars.json](phase5.16e-post-cleanup-sidecars.json).
- Scripts (uncommitted): `scripts/phase516e_common.py`, `scripts/phase516e_inventory.py`,
  `scripts/phase516e_backup.py`, `scripts/phase516e_dryrun.py`,
  `scripts/phase516e_cleanup.py`, `scripts/phase516e_verify.py`,
  `scripts/phase516e_report.py`.
- Execution order: inventory → backup/restore test → dry run → cleanup → independent verify →
  report.

### Post-cleanup main-store row counts

| Store | Rows after |
|---|---|
| `data/runs.db` | decisions 0, events 0, operations 21,894, revisions 163, runs 242 |
| `data/checkpoints.db` | checkpoints 2,863, writes 26,777 |
| `data/clarifications.db` | clarification_requests 19 |
| `data/review_workflow.db` | approvals 3, correction_resolutions 25, review_decisions 25 |
| `data/provisioning.db` | provisioning_confirmations 3 |
| `data/review_decisions.db` | correction_resolutions 0, review_decisions 0 |

This report is generated from the JSON evidence above and is not a substitute for the owner's
acceptance of the retained baseline/deferred decisions.
