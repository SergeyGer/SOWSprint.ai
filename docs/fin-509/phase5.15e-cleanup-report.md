# Phase 5.15E — Test-store pollution inventory, proposed deletion list and dry-run cleanup

**Date:** 2026-12-26 (UTC)  
**Scope:** Phase 5.15E only. Inventory, classification, backup, proposed deletion list and dry-run on
isolated copies. **No deletion from a working store, no restore/overwrite of a working store, no
commit, no paid/network call, and no approval/publication/Jira/Notion/Film/verifier/customer
contact.** Scenario B, Workspace and Revision 5 work owned by other agents was not modified.

## 1. Bottom line

- The start-of-phase inventory found **8 SQLite stores** with 20 application tables plus two
  `sqlite_sequence` tables. Store hashes at inventory, backup and dry-run source were identical
  for all six main stores.
- **764,806 rows are proposed for a future write-enabled cleanup**, all test-only, orphan with
  confirmed pytest/demonstration provenance, or the exact 13-incident checkpoint residual:
  - 13 incident IDs: **107 checkpoints / 1,114 writes** in `data/checkpoints.db`; no other rows.
  - 6,997 `pytest-*` runs with closure: **6,997 runs, 9,535 revisions, 1,694 decisions, 2,879
    events, 42,468 operations**; **6,024 matching checkpoint threads = 53,656 checkpoints /
    527,149 writes**.
  - 1,206 orphan pytest checkpoint threads: **8,162 checkpoints / 84,165 writes**.
  - 63 pytest clarifications (attached to pytest runs) + 47 orphan clarifications with artifact
    session `pytest-clarification-demo`: **110 clarification rows**.
  - Orphan test revisions: **246**; orphan test operations: **26,524**.
  - The 213 `baseline-*` runs (49,125 rows of closure if eventually approved), demo/debug/benchmark
    records, replay records, Scenario A, Scenario B, approvals and provisioning records are
    **protected / deferred**, not in the proposed list.
- Backups are in `/root/projects/SOWSprint-backups/phase515/` with `SHA256SUMS` (76 files verified),
  byte-equal store copies, per-table logical hashes, all `PRAGMA integrity_check = ok` and all
  `PRAGMA foreign_key_check` clean.
- The isolated dry run deleted exactly the proposed rows from `/tmp/phase515e-dryrun/` copies:
  **764,806 rows**. All post-deletion integrity and foreign-key checks pass; every protected ID
  remains present and logically unchanged; no proposed target remains; the only remaining orphans
  are the intentionally retained baseline/demo/replay/deferred rows.
- **No working store was cleaned.** The six main stores were byte-for-byte unchanged from
  inventory start to final verification. Scenario B is live and was changed by other agents during
  this phase (Rev 4 → Rev 5, 7 → 9 clarifications, audit trail 62 → 87 files); those changes are
  recorded as external, not caused or touched by 5.15E. New `data/workspace-5.15c/*.db` stores also
  appeared after the phase inventory and are outside this snapshot.

## 2. Method and access hygiene

- All working-store reads used SQLite URI `mode=ro&immutable=1` after verifying each WAL was empty;
  no working store was opened read-write. The only read-write connections were to the `/tmp` copies.
- Logical table hashes reproduce the Phase 5.14A type-tagged, primary-key-ordered algorithm, so the
  start hashes can be compared directly with the earlier incident report.
- Scripts (uncommitted):
  - `scripts/phase515e_common.py`
  - `scripts/phase515e_inventory.py`
  - `scripts/phase515e_backup.py`
  - `scripts/phase515e_dryrun.py`
  - `scripts/phase515e_verify.py`
- `ruff check scripts/phase515e_*.py` passes.

**Sidecar hygiene note.** The first exploratory read used `mode=ro` without `immutable=1`. SQLite
created empty WAL/SHM companions for `data/checkpoints.db` and `data/scenario_b_live/runs.db`
(WALs 0 bytes) and touched the pre-existing `data/runs.db-shm`. No main database byte changed.
The four newly created sidecar files were removed at 12:35 UTC after checking no process held them;
all subsequent inspection and all phase scripts used `immutable=1`. The `runs.db-shm` companion
already existed before the phase; `runs.db` SHA-256 remained unchanged.

## 3. Inventory

Evidence: [phase5.15e-inventory.json](phase5.15e-inventory.json),
[phase5.15e-store-inventory.csv](phase5.15e-store-inventory.csv),
[phase5.15e-classification.csv](phase5.15e-classification.csv).

### 3.1 Stores, tables and row counts at inventory (2026-12-26T12:42:55Z)

| Store | Bytes | Tables (rows) | File SHA-256 |
|---|---:|---|---|
| `data/runs.db` | 128,036,864 | runs 7,239; revisions 9,944; decisions 1,694; events 2,879; operations 90,886 | `6caa6ef97511c2b85ae97805c77d26530a14039b2e97936e23f1a1a4411ee6c6` |
| `data/checkpoints.db` | 3,715,903,488 | checkpoints 64,788; writes 639,205 | `506178c1ce67032c0f228dffc5dfd3f3ca547dc549157eae9db8543197f435e6` |
| `data/clarifications.db` | 122,880 | clarification_requests 129 | `991c5c7783bc90faa167e51579620dc28284fca0360ecc01bba779ab6a9b79e2` |
| `data/review_workflow.db` | 20,480 | approvals 3; review_decisions 25; correction_resolutions 25; `sqlite_sequence` 3 | `a6064a34d3be8b887431aa54d1ced58f50010f67144ce627139439e51eaec43c` |
| `data/provisioning.db` | 12,288 | provisioning_confirmations 3 | `57c378c421eb3fc59afe1bf3cc8799bb328fd4a4e63aa8b427c97f4d8bea3b28` |
| `data/review_decisions.db` | 16,384 | review_decisions 0; correction_resolutions 0; `sqlite_sequence` 0 | `8f95635f958b8493f93b554ec1dbc1506ccf074e3fa2e113208f6dd4fba51754` |
| `data/scenario_b_live/runs.db` | 380,928 | runs 1; revisions 4; decisions/events/operations 0 | `0b00921aef385394dcd5f70e0f6d0da4abda6868eefa89dab72e88de5ce9d242` |
| `data/scenario_b_live/clarifications.db` | 32,768 | clarification_requests 7 | `43a547d2c8028d110fc70fe9f0c8ff33990dcc214a2f552329d82ac307bdeeb9` |

The stored SQLite magic scan at inventory found exactly these eight files. Schemas are recorded in
the JSON/CSV artifacts. These counts match Phase 5.14A for the six main stores
(`counts_match_5_14a_all = true`).

### 3.2 Classification

| Group | Rows / objects | Classification | Proposed? |
|---|---|---|---:|
| 13 incident run IDs, checkpoint residual | 107 checkpoints; 1,114 writes | incident-residual | yes |
| 6,997 pytest-owned runs + closure | 6,997 runs; 9,535 revisions; 1,694 decisions; 2,879 events; 42,468 operations | test-only-deletable | yes |
| 6,024 checkpoint threads matching pytest runs | 53,656 checkpoints; 527,149 writes | test-only-deletable | yes |
| 1,206 orphan pytest checkpoint threads | 8,162 checkpoints; 84,165 writes | orphan (pytest provenance) | yes |
| 63 clarifications attached to pytest runs | 63 | test-only-deletable | yes |
| 47 orphan clarifications from `pytest-clarification-demo` artifacts | 47 | orphan (pytest provenance) | yes |
| 246 orphan pytest revisions | 246 | orphan (pytest provenance) | yes |
| 26,524 orphan pytest operations | 26,524 | orphan (pytest provenance) | yes |
| 213 `baseline-*` runs + closure | 213 runs; 129 revisions; 21,080 operations; 2,681 checkpoints; 25,022 writes | needs owner decision | no |
| 3 demo/benchmark orphan threads + 775 orphan operations | 27 checkpoints; 253 writes; 775 operations | needs owner decision | no |
| 5 unproven orphan operations (2026-11-05) | 5 | needs owner decision | no |
| Scenario A | 1 run; 6 revisions; 9 clarifications; 11 checkpoints; 87 writes | protected | no |
| 13 other `workspace-approval-demo` runs | 13 runs; 24 revisions; 13 threads; 135 checkpoints; 1,324 writes | protected | no |
| 2 orphan workspace-approval-demo threads | 18 checkpoints; 172 writes | protected | no |
| 1 demo thread (`demo-1797513336`) | 9 checkpoints; 81 writes | needs owner decision | no |
| 1 `dbg` run | 1 run; 2 revisions; 9 checkpoints; 91 writes | needs owner decision | no |
| 14 anonymous runs | 14 runs; 34 operations | protected (non-test) | no |
| Replay records (`replay-opus`, `replay-sonnet`) | 2 revisions; 10 clarifications | protected (historical replay) | no |
| Approval/provisioning records | 3 approvals; 25 review decisions; 25 correction resolutions; 3 provisioning confirmations | protected | no |
| Scenario B live stores | 1 run; 4 revisions; 7 clarifications at inventory | protected | no |
| `review_decisions.db` | 0 rows | protected/empty | no |

**Test-owned runs.** 7,210 runs are test-owned: **6,997 `pytest-*`** (proposed) and **213
`baseline-*`** (deferred). Every baseline run is emitted by the
`tests/test_eval_baseline.py` fixture, repeated in pairs over eight days, with no committed report
or document naming any `baseline-*` run ID. The committed baseline artifact is
`docs/eval-baseline.json`; it does not depend on these DB rows. Because the owner named historical
baseline records as protected, all 213 remain outside the proposed deletion list pending an explicit
decision. Their full closure would be 49,125 rows (213 runs, 129 revisions, 21,080 operations,
2,681 checkpoints, 25,022 writes).

**Orphan checkpoint threads (1,309).** They split as 1,206 pytest (proposed), 13 incident
(proposed, exact residual), 87 baseline (deferred) and 3 demo/benchmark (deferred). The 13 incident
IDs are a subset of the 1,309 orphan threads and are listed separately to avoid double counting.
Their provenance came from the first checkpoint metadata (`session_id`); 1,206 pytest threads
resolve to pytest sessions, 87 to baseline sessions and 3 to demo/workspace sessions.

**Orphan clarifications (57).** 47 rows across 10 run IDs have artifact `run_report.json`
`session_id = pytest-clarification-demo` and no run row (test pollution); 10 rows belong to
`replay-opus`/`replay-sonnet` (protected Phase 5.2 replay records). No other orphan clarifications
exist.

**Remaining orphan rows.** Besides the above checkpoint/clarification orphans, `data/runs.db`
contains 248 orphan revisions (246 pytest-provenance + 2 replay) and 41,781 orphan operations
(26,524 pytest + 14,477 baseline + 775 demo/benchmark + 5 unproven), plus no orphan decisions or
events. Orphan review/provisioning rows are the protected approval review ID
`run-6098de66f0a9`: 1 approval, 8 review decisions, 8 correction resolutions and 1 provisioning
confirmation. Scenario B has no orphan rows.

**Review/provisioning verification.** `review_workflow.db` and `provisioning.db` contain no
`pytest` or `baseline-` markers in any column. All three review IDs (two linked to
`workspace-approval-demo` runs, one orphan historical approval record) are protected. The empty
`review_decisions.db` has no test records.

### 3.3 Exact incident IDs

```
run-24394c90b495  run-625f7997a059  run-6d2d882108e3
run-6e01d79e103c  run-79f287a3614e  run-8047784391ba
run-8f36cc4da0ab  run-a324144cfddd  run-a42e8ca051c6
run-adc05ea69e79  run-b6ba964c1670  run-b873dfaa2d53
run-bf6be0f7bec8
```

Observed only in `data/checkpoints.db`: 107 checkpoint rows and 1,114 writes. There are zero rows in
`runs`, `revisions`, `decisions`, `events`, `operations`, `clarifications`, `review_workflow`,
`provisioning` or Scenario B for these IDs.

### 3.4 Protected records

- **Scenario A** `run-0627ffc6a2ac`: 1 run, Revisions 1–6, 9 answered clarifications, 1 checkpoint
  thread (11 checkpoints / 87 writes). No decisions; all 9 clarification requests are included in
  the protected-ID file.
- **Scenario B** at the 5.15E snapshot: `run-scenario-b-live-001`, Revisions 1–4, 7 clarifications
  (5 answered / 2 open), 62 audit-trail files. The backup records that exact snapshot. Scenario B
  remained protected throughout; later external changes are described in section 6.
- **Approvals/provisioning**: 3 approvals, 25 review decisions, 25 correction resolutions and 3
  provisioning confirmations; review IDs `run-6098de66f0a9`, `run-61a406b17967`,
  `run-84bfa751fec9`. The first has no run row and is deliberately retained.
- **Replay**: `replay-opus` and `replay-sonnet` each retain one revision; 10 clarifications.
- **Baseline**: 213 runs, 129 revisions, 300 threads (213 attached + 87 orphan), 2,681 checkpoints,
  25,022 writes, 21,080 operations. Deferred, protected pending owner decision.
- **Other non-test/demo**: 13 other workspace-approval-demo runs (24 revisions; 13 threads;
  135 checkpoints; 1,324 writes), 2 workspace-approval-demo orphan threads (18/172), 1
  `demo-1797513336` thread (9/81), 1 `dbg` run (2 revisions; 9/91 writes), 14 anonymous runs
  (34 operations), 3 demo/benchmark orphan threads (27/253) and 775 demo/benchmark operations.
- **Explicit ID lists** are in [phase5.15e-protected-ids.json](phase5.15e-protected-ids.json);
  the full exclusion set is repeated under `all_remaining_after_proposed_cleanup`.

## 4. Proposed deletion list and closure

Artifacts: [phase5.15e-proposed-deletions.json](phase5.15e-proposed-deletions.json),
[phase5.15e-proposed-deletion-counts.csv](phase5.15e-proposed-deletion-counts.csv),
[phase5.15e-proposed-deletion-roots.csv](phase5.15e-proposed-deletion-roots.csv).

| Group | Store / table | Rows |
|---|---|---:|
| incident-residual | checkpoints.db / checkpoints | 107 |
| incident-residual | checkpoints.db / writes | 1,114 |
| pytest-owned runs | runs.db / runs | 6,997 |
| pytest-owned runs | runs.db / revisions | 9,535 |
| pytest-owned runs | runs.db / decisions | 1,694 |
| pytest-owned runs | runs.db / events | 2,879 |
| pytest-owned runs | runs.db / operations | 42,468 |
| pytest-owned checkpoints | checkpoints.db / checkpoints | 53,656 |
| pytest-owned checkpoints | checkpoints.db / writes | 527,149 |
| orphan pytest checkpoints | checkpoints.db / checkpoints | 8,162 |
| orphan pytest checkpoints | checkpoints.db / writes | 84,165 |
| pytest clarifications | clarifications.db / clarification_requests | 63 |
| orphan pytest clarifications | clarifications.db / clarification_requests | 47 |
| orphan pytest revisions | runs.db / revisions | 246 |
| orphan pytest operations | runs.db / operations | 26,524 |
| **Total** | **3 stores / 8 tables** | **764,806** |

Per-table totals: `runs` 6,997; `revisions` 9,781; `decisions` 1,694; `events` 2,879;
`operations` 68,992; `checkpoints` 61,925; `writes` 612,428; `clarification_requests` 110.

**Closure rule.** The schema declares no SQLite foreign keys; closure is logical and was applied
child-first: `writes` before `checkpoints`; `operations`, `events`, `decisions`, `revisions` before
`runs`; clarifications by exact request ID. The child predicates are `run_id IN (pytest run IDs)`,
`thread_id IN (target thread IDs)` and exact clarification request IDs. The JSON root lists are the
exact IDs for each group. Dry-run target-group counts matched every proposed group count.

**Risk notes.**

- The 13 incident IDs are removed only from checkpoints/writes; any other row would be a new
  finding, and none was found.
- Replay records, approvals, provisioning, Scenario A, Scenario B, workspace-approval-demo,
  baseline and anonymous/demo history are excluded. The replay records are the key protection
  against mistaking "orphan" for "disposable".
- The 213 baseline runs are **not** in the proposed list because they could be read as historical
  baseline records; the evidence indicates they are test-fixture output. This is an owner decision.
- The 5 unproven orphan operations are not in the list; they have no checkpoint/artifact/run-row
  provenance.
- No cleanup was performed; a future write-enabled mandate must approve the exact list and produce
  a fresh backup immediately before writing.

## 5. Backups and hashes

Location: `/root/projects/SOWSprint-backups/phase515/` (outside the git checkout).
`SHA256SUMS` verifies **76 files** (stores, sidecars, 62 Scenario B audit-trail files, README and
manifest). All copies are byte-equal to their source and pass `PRAGMA integrity_check = ok` and
`PRAGMA foreign_key_check` (0 rows); every table row count and logical hash matches the source.

| Source | Backup file | Bytes | SHA-256 |
|---|---|---:|---|
| `data/runs.db` | `runs.db` | 128,036,864 | `6caa6ef97511c2b85ae97805c77d26530a14039b2e97936e23f1a1a4411ee6c6` |
| `data/checkpoints.db` | `checkpoints.db` | 3,715,903,488 | `506178c1ce67032c0f228dffc5dfd3f3ca547dc549157eae9db8543197f435e6` |
| `data/clarifications.db` | `clarifications.db` | 122,880 | `991c5c7783bc90faa167e51579620dc28284fca0360ecc01bba779ab6a9b79e2` |
| `data/review_workflow.db` | `review_workflow.db` | 20,480 | `a6064a34d3be8b887431aa54d1ced58f50010f67144ce627139439e51eaec43c` |
| `data/provisioning.db` | `provisioning.db` | 12,288 | `57c378c421eb3fc59afe1bf3cc8799bb328fd4a4e63aa8b427c97f4d8bea3b28` |
| `data/review_decisions.db` | `review_decisions.db` | 16,384 | `8f95635f958b8493f93b554ec1dbc1506ccf074e3fa2e113208f6dd4fba51754` |
| `data/scenario_b_live/runs.db` | `scenario_b_live-runs.db` | 380,928 | `0b00921aef385394dcd5f70e0f6d0da4abda6868eefa89dab72e88de5ce9d242` |
| `data/scenario_b_live/clarifications.db` | `scenario_b_live-clarifications.db` | 32,768 | `43a547d2c8028d110fc70fe9f0c8ff33990dcc214a2f552329d82ac307bdeeb9` |

The Scenario B audit trail was copied to `scenario_b_live-audit-trail/` (62 files, 1,674,111
bytes). Full source/backup metadata and SHA-256 values are in
[phase5.15e-backup-manifest.json](phase5.15e-backup-manifest.json); a copy of the checksum list is
[phase5.15e-backup-SHA256SUMS.txt](phase5.15e-backup-SHA256SUMS.txt).

### Per-table logical hashes (before = backup)

| Store | Table | Rows | Logical SHA-256 |
|---|---|---:|---|
| runs.db | decisions | 1,694 | `33b2d67318493a228e1bb0000dc16d2dbf7cbc29156260bdcd24e43d9e4099bc` |
| runs.db | events | 2,879 | `82b2cc7d384c60339ab303528ec3f487e7275607f5b12ce89f2d6d7018d2616a` |
| runs.db | operations | 90,886 | `3ec694b73dcee01e1a6dd4a1e229fb45292d0c2f0ce80f30016bbdd5a36369a0` |
| runs.db | revisions | 9,944 | `5c080180001e6d8de26c8fbac327a19c187f4c6b7209986d1a9844045a5e3e22` |
| runs.db | runs | 7,239 | `857e4097543f8ba1a12432e0efd536c0c627cb29d52ca4d49f53f797789db815` |
| checkpoints.db | checkpoints | 64,788 | `c5baead657312285f7c4503a5db20913da9ee3993e250195c9b3ebd16cca1a4b` |
| checkpoints.db | writes | 639,205 | `f757eccb5054565438ddc929611425bc12231354addf15f667f2f3b146ab3b0d` |
| clarifications.db | clarification_requests | 129 | `d28dbf4d8e33248a667d6aeed5a42457257dc1d2793a5a06f2470fa2705d1444` |
| review_workflow.db | approvals | 3 | `0bc4a848787382dcfbfbc53caf25286ecb96a0481ecfc98f94451fe3bcdc6432` |
| review_workflow.db | correction_resolutions | 25 | `864336ade7f68f6833adf63a0bc7696636569a65653223f15dd230953541873e` |
| review_workflow.db | review_decisions | 25 | `dec2ab663eca65217ff909cabee113ce84e4e9afc2634eb57bd9a9515e5c7ab0` |
| provisioning.db | provisioning_confirmations | 3 | `5ba5394d60d45a03e2af4e439471c57a582e187a651b55c34c962ecf97d47f16` |
| review_decisions.db | correction_resolutions | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| review_decisions.db | review_decisions | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| scenario B runs.db | decisions / events / operations | 0 each | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| scenario B runs.db | revisions | 4 | `515210c386a1088598f1b62dd4f891bf844c4b6ab23540dddca0cf3148a3dc34` |
| scenario B runs.db | runs | 1 | `2f4455c640aec9035f725c56745b0b8c797f5833d4453a3f9319d475234028ed` |
| scenario B clarifications.db | clarification_requests | 7 | `8c5af74d6e783653965b446fefea546635c86a770692297495e3b05199d6cae3` |

## 6. Dry run on isolated copies

Artifacts: [phase5.15e-dryrun-result.json](phase5.15e-dryrun-result.json),
[phase5.15e-dryrun-counts.csv](phase5.15e-dryrun-counts.csv),
[phase5.15e-protected-verification.json](phase5.15e-protected-verification.json),
[phase5.15e-dryrun-integrity.json](phase5.15e-dryrun-integrity.json).

Executed **2026-12-26T12:54:48Z–12:57:50Z** on copies at `/tmp/phase515e-dryrun/`. No working
store was opened read-write.

| Store / table | Before | Deleted | After |
|---|---:|---:|---:|
| runs.db / runs | 7,239 | 6,997 | 242 |
| runs.db / revisions | 9,944 | 9,781 | 163 |
| runs.db / decisions | 1,694 | 1,694 | 0 |
| runs.db / events | 2,879 | 2,879 | 0 |
| runs.db / operations | 90,886 | 68,992 | 21,894 |
| checkpoints.db / checkpoints | 64,788 | 61,925 | 2,863 |
| checkpoints.db / writes | 639,205 | 612,428 | 26,777 |
| clarifications.db / clarification_requests | 129 | 110 | 19 |
| review_workflow.db (all three tables) | 53 | 0 | 53 |
| provisioning.db | 3 | 0 | 3 |
| review_decisions.db | 0 | 0 | 0 |
| scenario B runs.db | 5 | 0 | 5 |
| scenario B clarifications.db | 7 | 0 | 7 |

- **764,806 rows deleted**, equal to the proposed total; every group/table count matched.
- **Integrity:** `PRAGMA integrity_check = ok` for all eight store copies; `PRAGMA
  foreign_key_check` returned 0 rows for every copy.
- **Closure:** no proposed target ID remains in any table. No new dangling child references were
  created. The only remaining orphans match the deferred/protected groups exactly: 2 replay
  revisions, 15,257 operations (14,477 baseline + 775 demo/benchmark + 5 unproven), 90 checkpoint
  threads (87 baseline + 3 demo) with 791 checkpoints / 7,224 writes, and 10 replay clarifications.
  The protected orphan approval record keeps its 1 approval, 8 decisions, 8 resolutions and 1
  provisioning confirmation.
- **Protected verification:** all 13 protected groups (Scenario A, Scenario B, approvals/
  provisioning, replay, baseline, workspace demo, anonymous, dbg, deferred demo operations,
  unproven operations, and the all-remaining set) were present before and after. All 12 group
  fingerprints are identical, and the pre-deletion remaining-row hashes equal the post-deletion
  full-table hashes. Scenario B’s snapshot copy was logically identical before/after.
- The dry run saw the first external Scenario B change as a backup mismatch (7 clarifications
  all answered at 12:51:55Z) but Scenario B was stable during 12:54:48–12:57:50. A later external
  update occurred at 12:58:57Z, after this dry run completed.
- No `VACUUM` was run; the 3.7 GB checkpoint file keeps its allocated pages pending a later
  decision.

## 7. Working-store unchanged proof and concurrent external changes

Final read-only verification: [phase5.15e-working-store-verification.json](phase5.15e-working-store-verification.json),
[phase5.15e-external-changes.json](phase5.15e-external-changes.json).

**Six main stores: start = final (SHA-256), matching the 5.14A incident report.**

| Store | Start = final SHA-256 |
|---|---|
| `data/runs.db` | `6caa6ef97511c2b85ae97805c77d26530a14039b2e97936e23f1a1a4411ee6c6` |
| `data/checkpoints.db` | `506178c1ce67032c0f228dffc5dfd3f3ca547dc549157eae9db8543197f435e6` |
| `data/clarifications.db` | `991c5c7783bc90faa167e51579620dc28284fca0360ecc01bba779ab6a9b79e2` |
| `data/review_workflow.db` | `a6064a34d3be8b887431aa54d1ced58f50010f67144ce627139439e51eaec43c` |
| `data/provisioning.db` | `57c378c421eb3fc59afe1bf3cc8799bb328fd4a4e63aa8b427c97f4d8bea3b28` |
| `data/review_decisions.db` | `8f95635f958b8493f93b554ec1dbc1506ccf074e3fa2e113208f6dd4fba51754` |

**Scenario B live stores changed externally during 5.15E** (not by this phase; no 5.15E process
opened them read-write):

- `data/scenario_b_live/clarifications.db`: snapshot SHA `43a547d2…` (7 rows: 5 answered / 2 open)
  → 7 rows all answered at 12:51:55Z → 9 rows (7 answered / 2 open) at 12:58:57Z. Current SHA
  `8a197c59…`; all seven original request IDs remain present.
- `data/scenario_b_live/runs.db`: snapshot Rev 4 SHA `0b00921a…` → Rev 5 SHA `4e0f8de7…` at
  12:58:57Z; Revisions 1–4 remain present, Revision 5 was added.
- Scenario B audit trail: 62 files at backup → 87 files at final verification.
- `data/workspace-5.15c/{runs,clarifications,provisioning,review_workflow}.db` appeared after the
  inventory (4 new SQLite files; 12 total SQLite magic files at final verification). They belong to
  the concurrent Workspace/Revision 5 work and are **not part of this phase’s inventory, backup or
  classification**.

`phase_5_15e_evidence_ok = true` (main stores unchanged, backup checks pass, dry run passes,
original Scenario B protected IDs still present). `strict_all_working_stores_unchanged = false`
because of the external Scenario B/Workspace evolution above. The point-in-time Scenario B backup
must not be restored over the newer live store without owner approval and a fresh snapshot.

## 8. Recovery procedure and rollback

**Current phase:** no working-store write occurred, so no rollback is required. The backups remain
read-only evidence.

For a future approved cleanup, preserve these backups and take a fresh pre-write backup first.

1. Stop every writer (pytest, Streamlit/Workspace processes, browser/server jobs) and confirm no
   process has the store open. Do not checkpoint a working store merely to read it.
2. Verify the backup directory:
   ```bash
   cd /root/projects/SOWSprint-backups/phase515
   sha256sum -c SHA256SUMS
   ```
   `SHA256SUMS` must verify all 76 files; compare every source path/hash in
   `phase5.15e-backup-manifest.json`.
3. To restore a store, copy its backup **main file** to a temporary path on the same filesystem,
   verify its SHA against the manifest, then atomically replace the working file. Remove stale
   `<store>-wal` and `<store>-shm` sidecars before opening; all 5.15E backup WALs were empty, so
   the main file is complete.
4. Verify the restored state:
   ```bash
   sqlite3 data/runs.db 'PRAGMA integrity_check; PRAGMA foreign_key_check;'
   ```
   and recompute the per-table logical hashes from the backup manifest. For the main six stores
   those hashes are the inventory values in section 3 and 5.
5. Validate protected records using the exact IDs and fingerprints in
   [phase5.15e-protected-ids.json](phase5.15e-protected-ids.json): Scenario A run/revisions/answers,
   Scenario B, the three approval/provisioning review IDs, replay-opus/replay-sonnet, baseline and
   the remaining non-test records.
6. For **Scenario B**, do not use the 5.15E snapshot as a live restore: it predates Revision 5,
   the two additional clarifications and the 25 new audit-trail files. Obtain owner approval and
   take a fresh snapshot of the live Scenario B stores/audit trail first.

**Rollback plan for a future cleanup:** the pre-cleanup backup is the rollback source. Restore the
affected store(s) from the manifest, remove sidecars, verify SHA/integrity/logical hashes and the
protected-ID fingerprints, then re-run the relevant test gates. No live deletion is authorized by
this report.

## 9. Recommendation for a future cleanup mandate

1. Explicitly authorize a later write-enabled cleanup of the **764,806-row proposed list**; do not
   include the 213 baseline runs, demo/benchmark records, 5 unproven operations, replay records,
   approvals/provisioning, Scenario A or Scenario B unless separately approved.
2. Freeze or coordinate writers, take a fresh full backup, re-run inventory/dry-run counts and apply
   the deletion transactionally child-first. Re-run `integrity_check`, `foreign_key_check`, logical
   hash comparisons and protected-ID verification afterwards.
3. Ask the owner to decide separately on: baseline-* closure (49,125 rows), demo/benchmark and
   unproven orphan rows, artifact-directory cleanup (`data/artifacts/run-*`), and any VACUUM or
   rebuild of `data/checkpoints.db`.
4. Do not restore the phase-start Scenario B backup over the live Scenario B; re-snapshot the live
   store/audit trail and reconcile external Workspace changes first.
5. Re-inventory any newly created stores (for example `data/workspace-5.15c/`) before a future
   mandate; they are outside the 5.15E snapshot.

## 10. Evidence artifacts

- Inventory/classification: `phase5.15e-inventory.json`,
  `phase5.15e-store-inventory.csv`, `phase5.15e-classification.csv`,
  `phase5.15e-orphan-rows.csv`.
- Deletion plan: `phase5.15e-proposed-deletions.json`,
  `phase5.15e-proposed-deletion-counts.csv`, `phase5.15e-proposed-deletion-roots.csv`.
- Protection/decisions: `phase5.15e-protected-ids.json`, `phase5.15e-owner-decisions.json`,
  `phase5.15e-scenario-b-audit-manifest.json`.
- Backup: `phase5.15e-backup-manifest.json`, `phase5.15e-backup-SHA256SUMS.txt`; live copies and
  original `SHA256SUMS` under `/root/projects/SOWSprint-backups/phase515/`.
- Dry run: `phase5.15e-dryrun-result.json`, `phase5.15e-dryrun-counts.csv`,
  `phase5.15e-dryrun-integrity.json`, `phase5.15e-protected-verification.json`.
- Final verification: `phase5.15e-store-hashes-start.json`,
  `phase5.15e-working-store-verification.json`, `phase5.15e-external-changes.json`.

## 11. Gaps and caveats

- The 5.14A gap remains: no true pre-incident `data/runs.db` backup exists; the incident is closed
  for `runs.db` without restore. This phase does not change that.
- Scenario B/Workspace were actively updated by other agents during 5.15E (Rev 4 → Rev 5, audit
  trail 62 → 87 files) and `data/workspace-5.15c/*.db` appeared after inventory. Those files are not
  in the phase backup/classification and must be re-inventoried for any future cleanup.
- The baseline 213-run group is deliberately deferred; 5 unproven orphan operations are retained.
- SQLite row deletion will not shrink the 3.7 GB `data/checkpoints.db` allocation; no VACUUM was
  attempted.
- Test artifact directories under `data/artifacts/run-*` were not inventoried or proposed for
  deletion; only SQLite rows are in scope.
- The transient read-only sidecar creation described in section 2 was cleaned up; main store
  hashes were unaffected. All later reads used `immutable=1`.
- Changes are uncommitted. This phase made no git commit and no external/paid call.
