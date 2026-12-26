# Phase 5.14A — SQLite test-DB incident report

**Date:** 2026-12-26 (UTC)  
**Scope:** Phase 5.14A only. No paid/live LLM call, no network integration call, no commit, no restore, no approval/publication/Jira/Notion/Film/verifier/customer contact, and no historical row or Scenario A/B artifact was modified.

## 1. Bottom line

- **Protected `data/runs.db` row incident: CLOSED without restore.** Current `data/runs.db` is
  logically equal to the pre-cleanup forensic copy minus **exactly 13 test-session runs and 95
  related rows** (13 revisions, 2 decisions, 4 events, 76 operations). It is row-for-row equal
  to the independent cleanup copy. The Scenario A run row, Revisions 1–6 and all 9 clarification
  answers match their recorded Phase 5.12A hashes.
- **The supplied “original pre-incident backup” is not a `data/runs.db` backup.** It is a
  Scenario B live-store snapshot taken before Revision 3 (1 run, revisions 1–2; schema identical
  to `data/scenario_b_live/runs.db`). No true pre-incident copy of `data/runs.db` exists in the
  inspected locations. This is an evidence gap, not an unexplained data difference, and the
  incident was not restored from it.
- **Residual test-data hygiene: OPEN.** The same 5.13C full-suite attempt also wrote checkpoint
  state for the 13 removed run IDs into `data/checkpoints.db`: **107 checkpoint rows and 1,114
  writes** remain. More broadly, thousands of older test-suite rows exist in `data/runs.db`,
  `data/checkpoints.db` and `data/clarifications.db`. They were **not** deleted in this phase,
  per the instruction not to modify historical rows.
- **Pytest isolation and a hard production-store write guard are now in place**, and the full
  suite passed with every working store byte-for-byte and logically unchanged.

## 2. Persistent backups and evidence (outside the git checkout)

Location: `/root/projects/SOWSprint-backups/phase514/` (`SHA256SUMS.txt` records every file).
Nothing here is tracked by git.

| File | Bytes | SHA-256 | Provenance / note |
|---|---:|---|---|
| `runs.db.before-5.13c` | 229,376 | `4964c138febce411d0dc6927301d394a80ffc0bbbe811fabb12bcef6ac7502af` | Copied from `/tmp/phase513c-backup/`. **Mislabelled**: it is a Scenario B live snapshot before Rev 3, not `data/runs.db`. |
| `runs.current-at-5.14a.db` | 128,036,864 | `6caa6ef97511c2b85ae97805c77d26530a14039b2e97936e23f1a1a4411ee6c6` | Exact copy of current `data/runs.db` at start of 5.14A, with its WAL/SHM companions. |
| `runs.before-cleanup-with-13-test-runs.db` | 128,036,864 | `0a85590e070e38ffc1b09d63ea318954bb4c751f757a33a29c71e12446b874a4` | `/tmp/phase513c-runs-current-before-cleanup.db` forensic copy (7,252 runs). |
| `runs.after-cleanup-copy.db` | 125,513,728 | `1a0ad280ede4b89d5741cfad0b16dae1d66847f8bc0cee0971eabe4cd827c876` | `/tmp/phase513c-runs-cleanup-test.db` copy (7,239 runs). |
| `audit-trail.before-5.13c/` | — | directory | Scenario B audit-trail backup found beside the mislabelled backup. |
| `store-hashes-before-full-suite.json` / `store-hashes-after-full-suite.json` | — | recorded in `SHA256SUMS.txt` | Phase 5.14A store hash evidence. |
| `sqlite-integrity-after-full-suite.json` | — | recorded in `SHA256SUMS.txt` | Integrity results. |
| `full-suite-5.14a.log` | — | recorded in `SHA256SUMS.txt` | Full-suite output. |

The original `/tmp/phase513c-backup/runs.db.before-5.13c` remains in place. No backup was restored
or overwritten over `data/runs.db`.

## 3. Full logical comparison

**Method.** Read-only SQLite connections (`mode=ro&immutable=1`) and Python `sqlite3`. Schema
from `sqlite_master`; per-table row hashes by streaming type-tagged SHA-256 over rows ordered
by primary key; set differences over canonical JSON tuples of every column. No production
connection was opened read-write. The current DB was never modified by this comparison.

### 3.1 Current vs the 5.13C pre-cleanup and cleanup copies

Schema is identical across current, `runs.before-cleanup-with-13-test-runs` and
`runs.after-cleanup-copy`: same 5 tables and 3 indexes. All current rows are present in the
pre-cleanup copy; the only rows removed are:

- **13 runs**, all with `owner_id = 'pytest-session'`, created 2026-12-25T17:12:48–17:12:59Z:
  `run-24394c90b495`, `run-625f7997a059`, `run-6d2d882108e3`, `run-6e01d79e103c`,
  `run-79f287a3614e`, `run-8047784391ba`, `run-8f36cc4da0ab`, `run-a324144cfddd`,
  `run-a42e8ca051c6`, `run-adc05ea69e79`, `run-b6ba964c1670`, `run-b873dfaa2d53`,
  `run-bf6be0f7bec8`.
- **95 related rows:** 13 revisions (across 12 of those runs), 2 decisions, 4 events, 76
  operations. `13 + 95 = 108` removed rows in total.

Counts before → after: runs 7,252 → 7,239; revisions 9,957 → 9,944; decisions 1,696 → 1,694;
events 2,883 → 2,879; operations 90,962 → 90,886. Current equals the cleanup copy row-for-row
in all five tables, and no row for any of the 13 run IDs remains in any table.

### 3.2 Current vs `/tmp/phase513c-backup/runs.db.before-5.13c`

The comparison cannot validate `data/runs.db`, because the backup contains a different store:

| Table | Current `data/runs.db` | “Backup” |
|---|---:|---:|
| runs | 7,239 | 1 (`run-scenario-b-live-001`, `current_version=2`) |
| revisions | 9,944 | 2 (Scenario B revs 1–2) |
| decisions | 1,694 | 0 |
| events | 2,879 | 0 |
| operations | 90,886 | 0 |

- The backup schema is **identical to `data/scenario_b_live/runs.db`** (same tables, columns,
  indexes); it is not identical to `data/runs.db` (runs/revisions column order differs there).
- Backup revisions 1–2 are exactly present in current `data/scenario_b_live/runs.db`; the
  backup run row is its pre-Rev 3 state (`current_version=2`), while the live store now has
  Revision 3 and `current_version=3`.
- The backup has no row in common with `data/runs.db`; its Scenario B run is absent from
  `data/runs.db`. This is explained by its identity, not by a restore error.

**Conclusion:** every difference against this file is explained by the backup being a Scenario B
pre-Rev 3 snapshot. No unexplained difference was found.

### 3.3 Recorded Scenario A and Scenario B hashes

Using the canonical row-hash reproduction from `phase5.12a-artifact-hashes.json`:

- Scenario A run `run-0627ffc6a2ac`: row hash matches `run_row_sha256`
  (`356c5fa314475989ffe83d274ebd266679530879e801e7898b62d701d498d4aa`).
- Revisions 1–6: all six row hashes match `revision_1_to_6_hashes`; revision numbers are
  exactly `[1,2,3,4,5,6]`; no revision 7; parent/digest/audit links are part of those hashes and
  remain intact. No Scenario A decision row exists (run is `awaiting_approval`).
- Nine clarification answer rows: all request-ID hashes match `answer_hashes`; all are
  `answered`; no Scenario A answer was removed.
- Scenario B live revisions 1–2: both dataclass row hashes match the recorded
  `phase5.13c-protected-baseline.json` values; revision 3 is present as expected from 5.13C.

## 4. Schema comparison

- `data/runs.db` vs 5.13C pre-cleanup/cleanup copies: identical schemas (tables, columns,
  indexes, SQL).
- `data/runs.db` vs the mislabelled backup: same table/index set, same column sets, but
  `runs` and `revisions` column order differs (current has the migrated order: `brief` before
  `customer_scope`/`created_at`, etc.). Backup schema is byte-identical to
  `data/scenario_b_live/runs.db`.
- No table or column is missing from the current protected store.

## 5. SQLite integrity checks

Command equivalent: `PRAGMA integrity_check;` and `PRAGMA foreign_key_check;` on each store via
read-only immutable connections after the full suite.

| Store | `integrity_check` | `foreign_key_check` rows |
|---|---|---:|
| `data/runs.db` | `ok` | 0 |
| `data/checkpoints.db` | `ok` | 0 |
| `data/clarifications.db` | `ok` | 0 |
| `data/review_workflow.db` | `ok` | 0 |
| `data/provisioning.db` | `ok` | 0 |
| `data/review_decisions.db` | `ok` | 0 |
| `data/scenario_b_live/runs.db` | `ok` | 0 |
| `data/scenario_b_live/clarifications.db` | `ok` | 0 |

## 6. Other working stores — audit

Only the eight SQLite files below exist under `data/` (found by filename scan).

| Store | Tables and row counts | Test / unexpected records |
|---|---|---|
| `data/runs.db` | runs 7,239; revisions 9,944; decisions 1,694; events 2,879; operations 90,886 | **7,210 test-owned runs** (6,997 `pytest-*` + 213 `baseline-*`) of 7,239; 9,664 test-owned revisions; all 1,694 decisions and 2,879 events belong to test-owned runs; 49,071 test-owned operations. Only 29 runs are non-test-ish (14 `workspace-approval-demo`, 14 `anonymous-*`, 1 `dbg`). The 13 incident runs are absent. |
| `data/checkpoints.db` | checkpoints 64,788; writes 639,205; 7,561 distinct thread IDs | **6,237 test/baseline-owned threads** (6,024 `pytest-*` + 213 `baseline-*`) = 55,573 checkpoints / 545,200 writes; **1,309 orphan thread IDs** with no runs row = 9,060 checkpoints / 92,503 writes. **13 incident thread IDs remain = 107 checkpoints / 1,114 writes.** Only 14 workspace-demo threads (146/1,411) and 1 `dbg` thread (9/91) are not test-like/orphan. |
| `data/clarifications.db` | 129 rows | 9 Scenario A answers (expected); **63 rows** join to `pytest-session` runs; **57 orphan rows** with no runs row (12 run IDs, including `replay-opus`/`replay-sonnet`); no incident-run rows. |
| `data/review_workflow.db` | approvals 3; correction_resolutions 25; review_decisions 25 | 3 review IDs, reviewer “Maya Chen”; 2 join `workspace-approval-demo`, 1 (`run-6098de66f0a9`) has no runs row. No pytest/test-session markers; historical demo/approval data. |
| `data/provisioning.db` | 3 confirmations | Same 3 review IDs/2 linked + 1 orphan; no pytest markers; historical demo data. |
| `data/review_decisions.db` | 0 rows in both tables | Unused/empty; no test rows. |
| `data/scenario_b_live/runs.db` | 1 run; 3 revisions; other tables empty | Expected Scenario B live history (Rev 3 rejected). No test-session markers. |
| `data/scenario_b_live/clarifications.db` | 5 rows | All `run-scenario-b-live-001` (2 answered, 3 open); expected Scenario B data. |

**Interpretation.** Scenario A, Scenario B live, the approval-demo records and their checkpoints
are expected historical/demo data. The 5.13C incident rows were exactly the 13 runs removed from
`data/runs.db`; however, their checkpoint rows **were not removed by 5.13C** and are still
present. Thousands of older pytest/baseline rows in `runs.db`, `checkpoints.db` and
`clarifications.db` predate 5.13C (latest pytest-owned run timestamps 2026-12-25T14:55Z; the
5.13C incident runs were at 17:12Z) and represent pre-existing test pollution. No rows were
altered, deleted or vacuumed in 5.14A.

## 7. Pytest isolation mechanism (implemented)

All changes are in test infrastructure; production code was not changed.

- `tests/conftest.py` now installs a pytest hook (`pytest_configure`) **before test collection**:
  - saves ambient `SOWSPRINT_*` environment, removes live browser URLs
    (`SOWSPRINT_DEMO_URL`, `SOWSPRINT_AUDIT_URL`) so browser tests that can mutate the demo
    stores stay skipped during normal isolated runs;
  - creates a session temporary directory and points default stores there via
    `SOWSPRINT_STATE_STORE_URL`, `SOWSPRINT_CHECKPOINT_URL`, `SOWSPRINT_CLARIFICATION_DB`,
    `SOWSPRINT_REVIEW_DB`, `SOWSPRINT_PROVISIONING_DB`;
  - disables the `.env` file for `Settings` (`env_file=None`);
  - redirects `sowsprint.config.ARTIFACT_DIR` and every loaded `ARTIFACT_DIR`/`BM25_STATS_PATH`
    binding to a temporary artifacts directory;
  - installs a hard write guard around `sqlite3.connect` and `sqlite3.dbapi2.connect`.
- Session autouse fixture `_isolated_session_stores` restores the session temp environment
  after the existing hermetic-env stripping. Per-test autouse fixture `_isolate_settings` gives
  every test a fresh `tmp_path/sowsprint-stores/` path for all five default stores, so tests
  cannot share or write production stores.
- The guard resolves plain paths and `file:` URIs, and while `PYTEST_CURRENT_TEST` is set raises
  `RuntimeError` for any **non-read-only** connection to these protected files:
  `data/runs.db`, `data/checkpoints.db`, `data/clarifications.db`,
  `data/review_workflow.db`, `data/provisioning.db`, `data/review_decisions.db`,
  `data/scenario_b_live/runs.db`, `data/scenario_b_live/clarifications.db`.
  Read-only `mode=ro` URIs remain allowed for intentional saved-data inspection.
- Read-only test helpers in `conftest.py` open existing saved stores with `mode=ro&immutable=1`
  and skip schema creation: `read_only_run_store`, `read_only_clarification_store` and
  `read_only_checkpointer` (for `data/checkpoints.db`).
- Saved-data tests now use those explicit read-only helpers instead of `RunStore.from_url` /
  `ClarificationStore(...)` (which would run `CREATE TABLE`) and pass read-only stores into
  `build_change_plan_for_run` / `build_phase58_change_plan_for_run` rather than relying on
  default production paths. Existing read-only tests were not weakened.

Modified test files:
`tests/conftest.py`, `tests/test_phase510_saved_run.py`, `tests/test_phase511_saved_run.py`,
`tests/test_phase512a_saved_run.py`, `tests/test_phase513c_audit_result.py`,
`tests/test_phase56_change_plan.py`, `tests/test_phase57_remediation.py`,
`tests/test_phase58_reprocessing.py`, `tests/test_phase58_targeted_fixes.py`,
`tests/test_phase59_saved_run.py`, and new `tests/test_phase514a_test_isolation.py`.

## 8. Guard and isolation self-tests

`tests/test_phase514a_test_isolation.py` — **14 passed**:

- direct read-write connections to each of the eight protected stores (plain path and
  `?mode=rwc` URI) raise the guard;
- explicit production paths through normal store code (`RunStore.from_url`,
  `ClarificationStore`, `build_checkpointer`, `ProvisioningLedger`) raise;
- default `Settings()` writes a run into a per-test temporary store and no matching run appears
  in production `data/runs.db`;
- all default store environment variables resolve under `tmp_path`; `ClarificationStore()`
  writes a temporary database;
- `ARTIFACT_DIR` and `BM25_STATS_PATH` are outside the repository `data/`;
- read-only saved-store access via `mode=ro` and `read_only_run_store` still works;
- the guard reports the current `PYTEST_CURRENT_TEST` context.

Targeted saved-data suites + self-tests: **77 passed**.

## 9. Full suite in isolation

Command: `.venv/bin/python -m pytest tests/ -o addopts="" -q`

```
1932 passed, 36 skipped, 1 warning in 254.99s (0:04:14)
START 2026-12-26T09:01:21Z
EXIT:0
END 2026-12-26T09:05:40Z
```

The one warning is the existing Qdrant client server-version probe; no paid/live LLM provider
call occurred. `ruff check src tests app.py scripts` → **All checks passed!**

### Store before/after hashes (before = after; full snapshots in the backup directory)

### Store file hashes

| Store | Bytes | File SHA-256 before = after | Schema SHA-256 before = after |
|---|---:|---|---|
| `data/runs.db` | 128,036,864 | `6caa6ef97511c2b85ae97805c77d26530a14039b2e97936e23f1a1a4411ee6c6` | `2f928d910d2e2b272738c07b3992a8c569adab24d33cebfc76b984ebef06a0bf` |
| `data/checkpoints.db` | 3,715,903,488 | `506178c1ce67032c0f228dffc5dfd3f3ca547dc549157eae9db8543197f435e6` | `3ddfd220155c4513481299ef789407cbef05950457b74dcdfa810394955cc5c8` |
| `data/clarifications.db` | 122,880 | `991c5c7783bc90faa167e51579620dc28284fca0360ecc01bba779ab6a9b79e2` | `4b88e95b3029aed9c1fc1518dfed820d7f734267ec86bcfba09ec367a0c7aa56` |
| `data/review_workflow.db` | 20,480 | `a6064a34d3be8b887431aa54d1ced58f50010f67144ce627139439e51eaec43c` | `5ff4b44689d99a6341ca3669d8a735e9aca6e7760b5225418dd8e4210f9854b9` |
| `data/provisioning.db` | 12,288 | `57c378c421eb3fc59afe1bf3cc8799bb328fd4a4e63aa8b427c97f4d8bea3b28` | `21fd754a1994a43b9c43a20d3e14246877011d0b76760da32560c9e52a6c335c` |
| `data/review_decisions.db` | 16,384 | `8f95635f958b8493f93b554ec1dbc1506ccf074e3fa2e113208f6dd4fba51754` | `53dad34b5284a067b1c88dd892d7497bef84617dfd9967a348787b7cf862ef87` |
| `data/scenario_b_live/runs.db` | 299,008 | `7a581af477b86911bbcbeb7f48de98ba4ef2fcb5c111c624155ff139c7e1283e` | `927c0f67bff1b80d558ada2813537467985b2265c31c49bb08820e20ca528b5f` |
| `data/scenario_b_live/clarifications.db` | 20,480 | `55604f96950dfb32a50bdc70bd914379e0c0d78e084c64c9f53b8f674e1d1640` | `6b6a2019d859e9235f64b5e9bee058b273ae37853e24846b52edda1c6e60857e` |

### Per-table logical hashes

| Store | Table | Rows | Logical SHA-256 before = after |
|---|---|---:|---|
| `data/runs.db` | `decisions` | 1,694 | `33b2d67318493a228e1bb0000dc16d2dbf7cbc29156260bdcd24e43d9e4099bc` |
| `data/runs.db` | `events` | 2,879 | `82b2cc7d384c60339ab303528ec3f487e7275607f5b12ce89f2d6d7018d2616a` |
| `data/runs.db` | `operations` | 90,886 | `3ec694b73dcee01e1a6dd4a1e229fb45292d0c2f0ce80f30016bbdd5a36369a0` |
| `data/runs.db` | `revisions` | 9,944 | `5c080180001e6d8de26c8fbac327a19c187f4c6b7209986d1a9844045a5e3e22` |
| `data/runs.db` | `runs` | 7,239 | `857e4097543f8ba1a12432e0efd536c0c627cb29d52ca4d49f53f797789db815` |
| `data/checkpoints.db` | `checkpoints` | 64,788 | `c5baead657312285f7c4503a5db20913da9ee3993e250195c9b3ebd16cca1a4b` |
| `data/checkpoints.db` | `writes` | 639,205 | `f757eccb5054565438ddc929611425bc12231354addf15f667f2f3b146ab3b0d` |
| `data/clarifications.db` | `clarification_requests` | 129 | `d28dbf4d8e33248a667d6aeed5a42457257dc1d2793a5a06f2470fa2705d1444` |
| `data/review_workflow.db` | `approvals` | 3 | `0bc4a848787382dcfbfbc53caf25286ecb96a0481ecfc98f94451fe3bcdc6432` |
| `data/review_workflow.db` | `correction_resolutions` | 25 | `864336ade7f68f6833adf63a0bc7696636569a65653223f15dd230953541873e` |
| `data/review_workflow.db` | `review_decisions` | 25 | `dec2ab663eca65217ff909cabee113ce84e4e9afc2634eb57bd9a9515e5c7ab0` |
| `data/provisioning.db` | `provisioning_confirmations` | 3 | `5ba5394d60d45a03e2af4e439471c57a582e187a651b55c34c962ecf97d47f16` |
| `data/review_decisions.db` | `correction_resolutions` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `data/review_decisions.db` | `review_decisions` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `data/scenario_b_live/runs.db` | `decisions` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `data/scenario_b_live/runs.db` | `events` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `data/scenario_b_live/runs.db` | `operations` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `data/scenario_b_live/runs.db` | `revisions` | 3 | `9b995af95ddeaa437e3907ffe4d3599db6be3f5acd6f21ae239fd9604c1a8ef5` |
| `data/scenario_b_live/runs.db` | `runs` | 1 | `fad9cf1df6815f8e654086fff4a2cda6c5e407a0035bf70fa2e6b044ef30fd94` |
| `data/scenario_b_live/clarifications.db` | `clarification_requests` | 5 | `ea26ee448cc97bff40559a2f2cc2ff88b6eb2e146b6a775d7b58dafce9b753b9` |

The before and after snapshot JSON files differ only in generation timestamps; all file,
schema and logical table hashes are identical. No new files were created under `data/` during
the suite, and `data/artifacts/bm25_stats.json` was not rewritten (mtime still
2026-12-25T17:12:48Z).

## 10. Incident status and recovery plan

**Status: CLOSED for the protected `data/runs.db` row incident (no restore); OPEN for residual
test-store hygiene.** The evidence supports closure of the 13-run/95-row removal without a
restore. Closure does **not** mean all working stores are free of test data.

Recovery plan if the owner wants the residual rows cleared (not executed; requires explicit
approval because it modifies historical rows):

1. Keep the current backups and do not restore from the mislabelled `runs.db.before-5.13c`.
2. For the 13 incident run IDs, verify/backup and then, if approved, remove only their
   `checkpoints`/`writes` rows from `data/checkpoints.db` (107/1,114 rows). This is the smallest
   directly attributable residual from the 5.13C incident.
3. For older pytest/baseline-owned rows in `data/runs.db`, `data/checkpoints.db` and
   `data/clarifications.db`, produce a manifest of run IDs by `owner_id` and exclude Scenario A,
   Scenario B live, workspace-approval-demo and anonymous/demo rows; delete only after owner
   approval and a verified backup. Do not delete Scenario A/B or demo history.
4. Re-run integrity checks and the recorded-hash assertions after any cleanup; only then update
   any protected baseline / closure record.

## 11. Remaining risks

- **No true pre-incident `data/runs.db` backup**: the only "before" file is a Scenario B live
  snapshot. The Phase 5.13C protected baseline file SHA for `data/runs.db`
  (`9ce6a568…`, 127,799,296 bytes) does not match current (`6caa6ef9…`, 128,036,864 bytes), and
  no copy of the 127,799,296-byte file was found. Current logical restoration is proven from the
  pre-cleanup/cleanup copies and recorded row hashes, not from that missing file.
- **Residual test data** remains in `data/checkpoints.db` (including 107 incident checkpoints /
  1,114 writes) and historical pytest/baseline rows in three stores; the suite now prevents
  further writes, but pre-existing rows are intentionally untouched.
- **Guard scope**: the SQLite guard is keyed to `PYTEST_CURRENT_TEST` and covers SQLite
  connections; it does not intercept arbitrary filesystem writes (e.g. direct artifact or
  audit-trail edits), and collection-time code outside a test is not guarded (though the
  configure-time env redirection is active before collection). Browser tests remain skipped by
  removal of live demo/audit URLs; a future browser test should use an isolated server.
- **Read-only saved-data tests use immutable snapshots**, which is appropriate for this local
  suite but would be unsuitable if production stores were being written concurrently.
- **Pre-existing test pollution** means `data/runs.db` is still 128 MB with 7,239 runs, almost
  all test/demo rows; a future cleanup decision and a fresh logical baseline are advisable.
