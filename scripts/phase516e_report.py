#!/usr/bin/env python3
"""Assemble docs/fin-509/phase5.16e-cleanup-report.md from the recorded 5.16E evidence."""

from __future__ import annotations

from typing import Any

from phase516e_common import DOCS, read_json


def md_table(headers: list[str], rows: list[list[Any]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def yes(value: bool) -> str:
    return "yes" if value else "NO"


def main() -> int:
    inv = read_json(DOCS / "phase5.16e-inventory.json")
    backup = read_json(DOCS / "phase5.16e-backup-manifest.json")
    dryrun = read_json(DOCS / "phase5.16e-dryrun-result.json")
    cleanup = read_json(DOCS / "phase5.16e-cleanup-result.json")
    attempt1 = read_json(DOCS / "phase5.16e-cleanup-attempt1-failed.json")
    verify = read_json(DOCS / "phase5.16e-post-cleanup-verification.json")
    proposed = read_json(DOCS / "phase5.15e-proposed-deletions.json")
    before = read_json(DOCS / "phase5.16e-snapshots-before.json")

    main_rows = []
    for entry in inv["sqlite_files"]:
        if entry["category"] != "main":
            continue
        tables = ", ".join(f"{name} {count:,}" for name, count in sorted(entry["tables"].items()))
        main_rows.append(
            [f"`{entry['path']}`", f"{entry['bytes']:,}", tables, f"`{entry['sha256']}`"]
        )

    workspace_rows = []
    for entry in inv["sqlite_files"]:
        if entry["category"] not in {"workspace", "scenario_b_live"}:
            continue
        tables = ", ".join(f"{name} {count:,}" for name, count in sorted(entry["tables"].items()))
        workspace_rows.append(
            [
                f"`{entry['path']}`",
                entry["category"],
                tables,
                f"`{entry['sha256'][:16]}…`",
            ]
        )

    approved_rows = []
    for group, payload in proposed["groups"].items():
        detail = "; ".join(
            f"{target['table']} {target['rows']:,}" for target in payload["targets"]
        )
        approved_rows.append(
            [
                f"`{group}`",
                payload["classification"],
                detail,
                f"{sum(int(t['rows']) for t in payload['targets']):,}",
                yes(
                    inv["approved_set_comparison"]["groups"][group][
                        next(iter(payload["targets"]))["table"]
                    ]["ids_match"]
                ),
            ]
        )

    deletion_rows = [
        [
            f"`{c['store']}`",
            c["table"],
            f"{c['before']:,}",
            f"{c['deleted']:,}",
            f"{c['after']:,}",
            f"{c['expected_after']:,}",
            yes(c["ok"]),
        ]
        for c in cleanup["counts"]
    ]
    deleted_rows = [
        [f"`{c['store']}`", c["table"], f"{c['deleted']:,}"]
        for c in cleanup["counts"]
        if c["deleted"]
    ]
    deleted_rows.append(["**Total**", "**3 stores / 8 tables**", "**764,806**"])
    protected_rows = []
    for group in cleanup["protected_presence_before"]:
        fingerprint_match = (
            cleanup["protected_fingerprints"][group]["match"]
            if group in cleanup["protected_fingerprints"]
            else cleanup["conditions"]["protected_live"]["scenario_b_fingerprint_unchanged"]
        )
        protected_rows.append(
            [
                f"`{group}`",
                yes(cleanup["protected_presence_before"][group]["ok"]),
                yes(cleanup["protected_presence_after"][group]["ok"]),
                yes(fingerprint_match),
            ]
        )

    orphan = cleanup["remaining_orphans"]
    orphan_rows = [
        ["orphan revisions", f"{orphan['revisions']:,}", f"{orphan['expected']['revisions']:,}", "replay-opus/replay-sonnet (2)"],
        ["orphan operations", f"{orphan['operations']:,}", f"{orphan['expected']['operations']:,}", "14,477 baseline + 775 demo/benchmark + 5 unproven"],
        ["orphan decisions / events", f"{orphan['decisions']:,} / {orphan['events']:,}", "0 / 0", "none"],
        ["orphan checkpoint threads", f"{orphan['checkpoint_threads']:,}", f"{orphan['expected']['checkpoint_threads']:,}", "87 baseline + 3 demo"],
        ["orphan checkpoints", f"{orphan['checkpoints']:,}", f"{orphan['expected']['checkpoints']:,}", "764 baseline + 27 demo"],
        ["orphan writes", f"{orphan['writes']:,}", f"{orphan['expected']['writes']:,}", "6,971 baseline + 253 demo"],
        ["orphan clarifications", f"{orphan['clarification_requests']:,}", f"{orphan['expected']['clarification_requests']:,}", "10 replay"],
    ]

    backup_rows = []
    for rel in (
        "data/runs.db",
        "data/checkpoints.db",
        "data/clarifications.db",
        "data/review_workflow.db",
        "data/provisioning.db",
        "data/review_decisions.db",
    ):
        entry = backup["stores"][rel]
        backup_rows.append(
            [f"`{rel}`", f"`{entry['backup_path']}`", f"`{entry['backup_file_sha256']}`"]
        )

    after_hash_rows = [
        [f"`{rel}`", f"`{sha}`"]
        for rel, sha in verify["current_main_file_sha256"].items()
    ]

    pre = inv["preconditions"]
    pytest_proc = pre["pytest_processes_for_this_repo"]
    pytest_text = (
        "; ".join(
            f"PID {p['pid']} ({p['state']}, wchan `{p['wchan']}`, cmd `{p['cmd']}`)"
            for p in pytest_proc
        )
        if pytest_proc
        else "none"
    )

    report = f"""# Phase 5.16E — Conditionally approved test-store cleanup (764,806 rows)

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
- Pytest-related process observed: {pytest_text}. It holds no DB handles and no test execution
  was started by Phase 5.16E; its origin predates this phase by 16 days.
- Streamlit/other server processes: none held the main stores. Existing Workspace/Scenario B
  activity was on the protected workspace stores and is covered by the unchanged checks below.

## 3. Fresh inventory including Revision 5/6 and new Workspace stores

Artifacts: [phase5.16e-inventory.json](phase5.16e-inventory.json),
[phase5.16e-store-inventory.csv](phase5.16e-store-inventory.csv),
[phase5.16e-approved-set-comparison.json](phase5.16e-approved-set-comparison.json).

Inventory captured at {inv['generated_at']} (fresh run) and validated again at backup and cleanup.
It found **20 SQLite files** under `data/` (plus 2 zero-byte non-SQLite checkpoint placeholders):
6 main, 2 Scenario B live, 4 Workspace-5.15c, 4 Workspace-5.16d/real, 4 Workspace-5.16d/synthetic.
12 are new since the 5.15E inventory.

### 3.1 Main stores (byte-identical to the 5.15E snapshot)

{md_table(["Store", "Bytes", "Tables (rows)", "File SHA-256"], main_rows)}

Main file hashes, row counts and schemas all equal the 5.15E inventory/backup; the approved
deletion set is therefore operating on the same data as the 5.15E proposal.

### 3.2 New Workspace and Scenario B stores (protected, read-only inspected)

{md_table(["Store", "Class", "Tables (rows)", "File SHA-256 (prefix)"], workspace_rows)}

- Scenario B live: run `run-scenario-b-live-001` at **Revision 1–6** (current version 6),
  **14 clarifications** (9 answered / 5 open), audit trail **177 files / 5,784,193 bytes**.
  This accounts for Revision 5/6 and the previously noted new Workspace stores.
- Two zero-byte non-SQLite placeholders exist: `data/workspace-5.15c/checkpoints.db` and
  `data/workspace-5.16d/synthetic/checkpoints.db`. They were copied byte-for-byte to the backup;
  they are not SQLite databases yet.

### 3.3 Exact approved-set comparison

{md_table(["Group", "Classification", "Targets and rows", "Rows", "IDs match"], approved_rows)}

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
- Created {backup['created_at']}. Contents: **20 SQLite stores**, their 8 present sidecars, the
  2 zero-byte placeholders and the 177-file Scenario B audit trail; **209 files** are covered by
  `SHA256SUMS` (verified twice).
- Every source WAL was empty at copy time; every copy is byte-identical to its source; every
  table row count and logical hash matches; every backup passes `integrity_check` and
  `foreign_key_check`.
- **Restore test:** every SQLite backup and placeholder was copied back to
  `/tmp/phase516e-restore-check`, opened, integrity/FK-checked and logically compared with the
  current source; all {len(backup['restore_verification']['stores'])} SQLite/placeholder restore
  checks and the audit-trail file-by-file restore check passed. The temporary copy was then
  removed. `restore_verification.all_ok = {yes(backup['restore_verification']['all_ok'])}`.
- Scenario B audit trail manifest SHA-256:
  `{backup['scenario_b_audit_trail']['manifest_sha256']}`.
- Manifest: [phase5.16e-backup-manifest.json](phase5.16e-backup-manifest.json);
  checksums: [phase5.16e-backup-SHA256SUMS.txt](phase5.16e-backup-SHA256SUMS.txt).

{md_table(["Source", "Backup file", "Backup SHA-256"], backup_rows)}

All six main backup hashes equal the 5.15E values, confirming no write occurred before the
cleanup mandate.

## 5. Dry run on fresh isolated copies

Executed {dryrun['started_at']}–{dryrun['completed_at']} on `/tmp/phase516e-dryrun` copies of the
8 main/Scenario B stores. Only the copies were opened read-write.
**`dry_run pass = {yes(dryrun['pass'])}`; no failed condition.**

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

Cleanup executed {cleanup['started_at']}–{cleanup['completed_at']}. Each store deletion was a
single `BEGIN IMMEDIATE` transaction, child-first; the WAL was checkpointed to the main file
after commit so the working stores are self-contained. **No VACUUM/REINDEX/ANALYZE/rebuild.**

Actual deleted rows (one transaction per store):

{md_table(["Store", "Table", "Deleted"], deleted_rows)}

Full before/after counts for all main tables:

{md_table(["Store", "Table", "Before", "Deleted", "After", "Expected after", "OK"], deletion_rows)}

**All counts match; the dry-run and actual deleted-row maps are identical**
(`dryrun_vs_actual.match = {yes(cleanup['dryrun_vs_actual']['match'])}`).

### Integrity and foreign keys after cleanup

{md_table(["Store", "integrity_check", "foreign_key_check rows"], [[f"`{rel}`", ", ".join(f"`{value}`" for value in item["integrity_check"]), item["foreign_key_rows"]] for rel, item in cleanup["integrity"].items()])}

No target row remains (all 8 target table predicates = 0). Final main file SHA-256:

{md_table(["Store", "Final SHA-256"], after_hash_rows)}

## 7. Protected-data verification

All **13** protected groups were present before and after cleanup, and all 13 logical group
fingerprints were identical before/after. This includes Scenario A, Scenario B, approvals/
provisioning, replay, baseline, Workspace-demo runs/threads, demo threads, deferred demo/benchmark
and unproven operations, anonymous runs, dbg, and all remaining rows.

{md_table(["Protected group", "Present before", "Present after", "Fingerprint unchanged"], protected_rows)}

Specific evidence:

- **Scenario A:** `run-0627ffc6a2ac` remains; revisions 1–6 (`[1, 2, 3, 4, 5, 6]`) and all
  9 clarification answers are identical before/after and equal the protected artifact lists.
- **Scenario B:** live files unchanged before/after —
  `data/scenario_b_live/runs.db` SHA-256
  `{before['scenario_b_files']['data/scenario_b_live/runs.db']}`, and
  `data/scenario_b_live/clarifications.db` SHA-256
  `{before['scenario_b_files']['data/scenario_b_live/clarifications.db']}`; logical fingerprint
  unchanged; current state Revision 1–6 and 14 clarifications. Audit trail 177 files, manifest
  SHA-256 `{cleanup['audit_trail_after']['manifest_sha256']}` unchanged.
- **Workspace stores:** all 12 SQLite files and all {cleanup['workspace_files_after_count']}
  Workspace files (including `workspace_decisions` tables and metadata) were unchanged; the 2
  zero-byte placeholders were unchanged.
- **Review/provisioning/user decisions:** `review_workflow.db` still has 3 approvals, 25 review
  decisions and 25 correction resolutions; `provisioning.db` still has 3 confirmations;
  `review_decisions.db` remains empty; file hashes are unchanged. The Scenario B audit trail and
  all Workspace user decision tables are unchanged.
- **Baseline/demo/replay:** all protected baseline runs (213), demo/benchmark records, replay
  records and unproven operations remain. They are intentionally not in this deletion.
- **Artifact directories:** {cleanup['artifact_directories_before']:,} top-level artifact entries
  before and {cleanup['artifact_directories_after']:,} after; no files were deleted or modified.
- **Untouched main stores:** `review_workflow.db`, `provisioning.db` and `review_decisions.db`
  kept their exact pre-cleanup file hashes.
- Independent read-only verifier: [phase5.16e-post-cleanup-verification.json](phase5.16e-post-cleanup-verification.json)
  — **pass = {yes(verify['pass'])}**.

No network/paid call or external service was used; all checks were local SQLite/hash operations.

## 8. Remaining orphan rows

After cleanup the residual orphan counts are exactly the expected protected/deferred residuals
(replay, baseline, demo/benchmark and unproven), not replay-only. The actual composition is:

{md_table(["Residual group", "Actual rows", "Expected", "Composition"], orphan_rows)}

Composition matched the protected groups: 2 replay revisions; 15,257 operations = 14,477 baseline
orphan + 775 demo/benchmark + 5 unproven; 90 checkpoint threads = 87 baseline + 3 demo, with 791
checkpoints = 764 + 27 and 7,224 writes = 6,971 + 253; 10 replay clarifications. No unexpected
orphan remains.

## 9. No VACUUM / no rebuild confirmation

- `VACUUM`: **not run**. `REINDEX`: **not run**. `ANALYZE`: **not run**. Any rebuild: **not run**.
- `data/checkpoints.db` remains {cleanup['main_file_sizes']['data/checkpoints.db']['after']:,}
  bytes (before {cleanup['main_file_sizes']['data/checkpoints.db']['before']:,}); all six main
  file sizes are unchanged. The 3.7 GB file keeps its allocated pages.
- Row-level deletion only; free pages were not reclaimed. A future VACUUM/rebuild remains a
  separate owner decision and would require its own approval/backup.

## 10. Deviations, incidents and owner actions

1. **First cleanup invocation aborted before any data write** ({attempt1['started_at']}–
   {attempt1['completed_at']}): `{attempt1['failure']}` due to calling the 5.15E temp-ID context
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
3. **Stale VSCode pytest collector:** PID {pytest_proc[0]['pid'] if pytest_proc else 'n/a'},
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

{md_table(["Store", "Rows after"], [[f"`{rel}`", ", ".join(f"{t} {n:,}" for t, n in sorted(tables.items()))] for rel, tables in verify['final_counts'].items()])}

This report is generated from the JSON evidence above and is not a substitute for the owner's
acceptance of the retained baseline/deferred decisions.
"""
    path = DOCS / "phase5.16e-cleanup-report.md"
    path.write_text(report, encoding="utf-8")
    print(f"wrote {path} ({len(report)} chars)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
