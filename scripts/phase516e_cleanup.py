#!/usr/bin/env python3
"""Phase 5.16E conditionally approved test-store cleanup.

Deletes exactly the approved 764,806 rows from ``data/runs.db``, ``data/checkpoints.db`` and
``data/clarifications.db`` using one transaction per store in child-first order.  A fresh backup
with verified restore is required.  No VACUUM/REINDEX/rebuild is run and no protected store is
written.  Integrity/protected failures trigger automatic restore of the affected stores from the
fresh backup.
"""

from __future__ import annotations

import contextlib
import os
import shutil
import sqlite3
from pathlib import Path
from typing import Any

from phase515e_dryrun import (
    CLARIFICATION_STORE,
    RUNS_STORE,
    count_for_ids,
    group_fingerprint,
    protected_presence,
    scenario_b_fingerprint,
    target_plan,
    temp_ids,
)
from phase516e_common import (
    AFFECTED_STORES,
    BACKUP_DIR,
    DOCS,
    DRYRUN_DELETION_ORDER,
    MAIN_STORES,
    ROOT,
    SCENARIO_B_STORES,
    UNTOUCHED_MAIN_STORES,
    audit_trail_summary,
    discover_sqlite_stores,
    process_precondition,
    quote_ident,
    read_json,
    refresh_readonly,
    ro_connect,
    sha256_file,
    store_snapshot,
    table_hash,
    table_names,
    utc_now,
    workspace_file_snapshot,
    write_csv,
    write_json,
)
from phase516e_dryrun import compute_orphan_composition

CHECKPOINT_STORE = "data/checkpoints.db"


def table_row_counts(conn: sqlite3.Connection) -> dict[str, int]:
    return {
        table: int(conn.execute(f"SELECT COUNT(*) FROM {quote_ident(table)}").fetchone()[0])
        for table in table_names(conn)
    }


def verify_backup_sums() -> dict[str, Any]:
    sums_path = BACKUP_DIR / "SHA256SUMS"
    docs_path = DOCS / "phase5.16e-backup-SHA256SUMS.txt"
    lines = sums_path.read_text(encoding="utf-8").splitlines()
    verified = 0
    for line in lines:
        digest, name = line.split("  ", 1)
        if sha256_file(BACKUP_DIR / name) != digest:
            raise RuntimeError(f"backup SHA256SUMS verification failed for {name}")
        verified += 1
    docs_match = docs_path.read_text(encoding="utf-8") == sums_path.read_text(encoding="utf-8")
    if not docs_match:
        raise RuntimeError("docs backup SHA256SUMS copy differs from the backup directory")
    return {
        "path": str(sums_path),
        "files_verified": verified,
        "docs_copy_matches": docs_match,
    }


def before_state(
    proposed: dict[str, Any], protected: dict[str, Any], connections: dict[str, sqlite3.Connection]
) -> dict[str, Any]:
    """Capture protected IDs/fingerprints and target-row counts before deletion."""
    presence = protected_presence(connections, protected)
    fingerprints = {
        group_name: group_fingerprint(connections, group)
        for group_name, group in protected.items()
        if isinstance(group, dict) and group_name != "scenario_b"
    }
    sb = scenario_b_fingerprint(connections)
    scenario_a = protected["scenario_a"]
    scenario_a_extra = {
        "run_id": scenario_a["run_ids"][0],
        "revision_numbers": [
            row[0]
            for row in connections[RUNS_STORE].execute(
                "SELECT number FROM revisions WHERE run_id = ? ORDER BY number",
                (scenario_a["run_ids"][0],),
            )
        ],
        "clarification_request_ids": [
            row[0]
            for row in connections[CLARIFICATION_STORE].execute(
                "SELECT request_id FROM clarification_requests WHERE run_id = ? "
                "ORDER BY request_id",
                (scenario_a["run_ids"][0],),
            )
        ],
    }
    target_checks = []
    for group, payload in proposed["groups"].items():
        for item in payload["targets"]:
            actual = count_for_ids(
                connections[item["store"]], item["table"], item["key_column"], item["ids"]
            )
            target_checks.append(
                {
                    "group": group,
                    "store": item["store"],
                    "table": item["table"],
                    "expected_rows": item["rows"],
                    "actual_rows": actual,
                    "ok": actual == item["rows"],
                }
            )
    main_counts = {rel: table_row_counts(connections[rel]) for rel in MAIN_STORES}
    return {
        "protected_presence": presence,
        "protected_fingerprints": fingerprints,
        "scenario_b_fingerprint": sb,
        "scenario_a_extra": scenario_a_extra,
        "target_row_checks": target_checks,
        "main_row_counts": main_counts,
    }


class CommittedStoreError(Exception):
    """The store transaction committed, but post-commit verification failed."""

    def __init__(self, rel: str, report: dict[str, Any], original: Exception) -> None:
        self.rel = rel
        self.report = report
        self.original = original
        super().__init__(f"{rel} committed but post-commit verification failed: {original}")


def clean_store(
    rel: str,
    targets_by_table: dict[tuple[str, str], dict[str, Any]],
    expected_deleted: dict[str, int],
    expected_remaining_hashes: dict[str, Any],
) -> dict[str, Any]:
    path = ROOT / rel
    size_before = path.stat().st_size
    connection = sqlite3.connect(str(path))
    connection.isolation_level = None
    deleted: dict[str, int] = {}
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        journal_mode = connection.execute("PRAGMA journal_mode").fetchone()[0]
        connection.execute("BEGIN IMMEDIATE")
        for table in DRYRUN_DELETION_ORDER[rel]:
            info = targets_by_table.get((rel, table))
            if info is None:
                continue
            expected = expected_deleted[f"{rel}::{table}"]
            with temp_ids(connection, info["ids"]):
                pre_rows = int(
                    connection.execute(
                        f"SELECT COUNT(*) FROM {quote_ident(table)} WHERE "
                        f"{quote_ident(info['key'])} IN (SELECT value FROM _phase515e_ids)"
                    ).fetchone()[0]
                )
                if pre_rows != expected:
                    raise RuntimeError(
                        f"{rel}::{table} target rows {pre_rows} != approved {expected}"
                    )
                cursor = connection.execute(
                    f"DELETE FROM {quote_ident(table)} WHERE "
                    f"{quote_ident(info['key'])} IN (SELECT value FROM _phase515e_ids)"
                )
                actual = int(cursor.rowcount)
                deleted[f"{rel}::{table}"] = actual
                if actual != expected:
                    raise RuntimeError(
                        f"{rel}::{table} deleted rows {actual} != approved {expected}"
                    )
        # Pre-commit proof: target rows are gone and every table hash equals the dry-run plan.
        for table in table_names(connection):
            expected_hash = expected_remaining_hashes[f"{rel}::{table}"]
            rows, digest = table_hash(connection, table)
            if rows != expected_hash["rows"] or digest != expected_hash["logical_sha256"]:
                raise RuntimeError(
                    f"pre-commit remaining hash mismatch for {rel}::{table}: "
                    f"rows={rows} expected={expected_hash['rows']}"
                )
        for table in DRYRUN_DELETION_ORDER[rel]:
            info = targets_by_table.get((rel, table))
            if info is None:
                continue
            remaining = count_for_ids(connection, table, info["key"], info["ids"])
            if remaining:
                raise RuntimeError(
                    f"pre-commit target rows remain for {rel}::{table}: {remaining}"
                )
        connection.execute("COMMIT")
    except Exception:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        connection.close()
        raise

    report: dict[str, Any] = {
        "store": rel,
        "journal_mode": journal_mode,
        "deleted_rows": deleted,
        "deleted_total": sum(deleted.values()),
        "size_before": size_before,
        "committed": True,
    }
    try:
        # The stores are WAL-mode (empty WAL at rest).  Explicitly checkpoint so all committed
        # rows are in the main file and the WAL is empty before read-only evidence is collected.
        # This is not VACUUM/REINDEX/rebuild; it is the normal durability step for WAL commits.
        checkpoint = None
        if journal_mode.lower() == "wal":
            row = connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            checkpoint = {
                "busy": int(row[0]),
                "log_frames": int(row[1]),
                "checkpointed_frames": int(row[2]),
            }
            if row[0] != 0:
                raise RuntimeError(f"WAL checkpoint busy for {rel}: {checkpoint}")
        connection.close()
        wal_path = Path(str(path) + "-wal")
        wal_size = wal_path.stat().st_size if wal_path.exists() else 0
        report["wal_checkpoint"] = checkpoint
        report["wal_size_after"] = wal_size
        if wal_size:
            raise RuntimeError(f"WAL is non-empty after checkpoint for {rel}: {wal_size}")
        size_after = path.stat().st_size
        checks = refresh_readonly(path)
        report.update(
            {
                "size_after": size_after,
                "size_unchanged": size_before == size_after,
                "integrity_check": checks["integrity_check"],
                "integrity_ok": checks["integrity_ok"],
                "foreign_key_rows": len(checks["foreign_key_rows"]),
                "foreign_key_ok": checks["foreign_key_ok"],
                "tables_after": checks["tables"],
            }
        )
        if not checks["integrity_ok"] or not checks["foreign_key_ok"]:
            raise RuntimeError(f"post-commit integrity/FK failure for {rel}: {checks}")
        return report
    except Exception as exc:
        with contextlib.suppress(Exception):
            connection.close()
        raise CommittedStoreError(rel, report, exc) from exc


def restore_stores(
    rels: list[str],
    backup: dict[str, Any],
) -> list[dict[str, Any]]:
    """Restore processed stores from the fresh backup and verify the restored bytes."""
    results: list[dict[str, Any]] = []
    handles = process_precondition(rels)["open_handles_on_checked_stores"]
    if handles:
        raise RuntimeError(f"cannot restore while stores are open: {handles}")
    for rel in rels:
        backup_path = BACKUP_DIR / backup["stores"][rel]["backup_path"]
        expected_sha = backup["stores"][rel]["backup_file_sha256"]
        if sha256_file(backup_path) != expected_sha:
            raise RuntimeError(f"backup file SHA mismatch before restore of {rel}")
        target = ROOT / rel
        temp = target.with_name(target.name + ".phase516e-restore.tmp")
        shutil.copyfile(backup_path, temp)
        if sha256_file(temp) != expected_sha:
            temp.unlink(missing_ok=True)
            raise RuntimeError(f"restore temp file SHA mismatch for {rel}")
        os.replace(temp, target)
        for suffix in ("-wal", "-shm"):
            sidecar = Path(str(target) + suffix)
            if sidecar.exists():
                sidecar.unlink()
        restored_sha = sha256_file(target)
        checks = refresh_readonly(target)
        snapshot = store_snapshot(rel, include_logical=True)
        tables_match = all(
            snapshot["tables"][table]["rows"]
            == backup["stores"][rel]["tables"][table]["source_rows"]
            and snapshot["tables"][table]["logical_sha256"]
            == backup["stores"][rel]["tables"][table]["source_logical_sha256"]
            for table in snapshot["tables"]
        )
        results.append(
            {
                "store": rel,
                "restored_from": str(backup_path),
                "backup_sha256": expected_sha,
                "restored_sha256": restored_sha,
                "file_matches_backup": restored_sha == expected_sha,
                "integrity_check": checks["integrity_check"],
                "integrity_ok": checks["integrity_ok"],
                "foreign_key_rows": len(checks["foreign_key_rows"]),
                "logical_tables_match_backup": tables_match,
                "ok": restored_sha == expected_sha
                and checks["integrity_ok"]
                and checks["foreign_key_ok"]
                and tables_match,
            }
        )
        if not results[-1]["ok"]:
            raise RuntimeError(f"restore verification failed for {rel}: {results[-1]}")
    return results


def main() -> int:
    started_at = utc_now()
    proposed = read_json(DOCS / "phase5.15e-proposed-deletions.json")
    protected = read_json(DOCS / "phase5.15e-protected-ids.json")
    inventory = read_json(DOCS / "phase5.16e-inventory.json")
    backup = read_json(DOCS / "phase5.16e-backup-manifest.json")
    dryrun = read_json(DOCS / "phase5.16e-dryrun-result.json")

    preflight: dict[str, Any] = {
        "inventory_ok": bool(inventory.get("inventory_ok")),
        "approved_set_exactly_764806": bool(
            inventory["approved_set_comparison"].get("pass")
            and inventory["approved_set_comparison"].get("proposed_total_rows") == 764806
            and inventory["approved_set_comparison"].get("derived_total_rows") == 764806
        ),
        "dryrun_pass": bool(dryrun.get("pass")),
        "backup_restore_all_ok": bool(
            backup["restore_verification"].get("all_ok")
            and backup.get("all_store_backups_equal_source")
            and backup.get("all_integrity_checks_ok")
            and backup.get("all_foreign_key_checks_clean")
            and backup.get("all_tables_logically_equal")
        ),
    }
    if not all(preflight.values()):
        raise RuntimeError(f"preflight failed: {preflight}")
    sums_check = verify_backup_sums()

    sqlite_files = discover_sqlite_stores()
    current_main = {rel: sha256_file(ROOT / rel) for rel in MAIN_STORES}
    main_matches_inventory = {
        rel: current_main[rel] == inventory["main_store_snapshots"][rel]["file"]["sha256"]
        for rel in MAIN_STORES
    }
    main_matches_backup = {
        rel: current_main[rel] == backup["stores"][rel]["backup_file_sha256"]
        for rel in MAIN_STORES
    }
    main_wal_empty = {
        rel: not (
            Path(str(ROOT / rel) + "-wal").exists()
            and Path(str(ROOT / rel) + "-wal").stat().st_size
        )
        for rel in MAIN_STORES
    }
    precondition = process_precondition(sqlite_files)
    if not (
        all(main_matches_inventory.values())
        and all(main_matches_backup.values())
        and all(main_wal_empty.values())
        and not precondition["open_handles_on_checked_stores"]
    ):
        raise RuntimeError(
            "cleanup preconditions failed: "
            f"inventory={main_matches_inventory} backup={main_matches_backup} "
            f"wal={main_wal_empty} handles={precondition['open_handles_on_checked_stores']}"
        )

    # --- protected live snapshots at cleanup start --------------------------------------
    scenario_b_files_before = {rel: sha256_file(ROOT / rel) for rel in SCENARIO_B_STORES}
    workspace_before = workspace_file_snapshot()
    audit_before = audit_trail_summary()
    untouched_files_before = {
        rel: sha256_file(ROOT / rel) for rel in UNTOUCHED_MAIN_STORES
    }
    sidecars_before = {
        rel: {
            suffix: (
                (Path(str(ROOT / rel) + suffix).stat().st_size,
                 sha256_file(Path(str(ROOT / rel) + suffix)))
                if Path(str(ROOT / rel) + suffix).exists()
                else None
            )
            for suffix in ("-wal", "-shm")
        }
        for rel in MAIN_STORES
    }
    artifact_dirs_before = len(list((ROOT / "data" / "artifacts").iterdir()))

    connections = {rel: ro_connect(ROOT / rel) for rel in (*MAIN_STORES, *SCENARIO_B_STORES)}
    try:
        before = before_state(proposed, protected, connections)
    finally:
        for connection in connections.values():
            connection.close()
    if not all(check["ok"] for check in before["protected_presence"].values()):
        raise RuntimeError("protected IDs are missing before cleanup")
    if not all(check["ok"] for check in before["target_row_checks"]):
        raise RuntimeError("approved target row counts do not match before cleanup")

    before_snapshot = {
        "phase": "5.16E",
        "captured_at": utc_now(),
        "main_file_sha256": current_main,
        "main_table_hashes": {
            rel: {
                table: {
                    "rows": entry["rows"],
                    "logical_sha256": entry["logical_sha256"],
                }
                for table, entry in inventory["main_store_snapshots"][rel]["tables"].items()
            }
            for rel in MAIN_STORES
        },
        "main_file_sizes": {rel: (ROOT / rel).stat().st_size for rel in MAIN_STORES},
        "protected_presence": before["protected_presence"],
        "protected_fingerprints": before["protected_fingerprints"],
        "scenario_a_extra": before["scenario_a_extra"],
        "scenario_b_fingerprint": before["scenario_b_fingerprint"],
        "scenario_b_files": scenario_b_files_before,
        "audit_trail": {
            "files": audit_before["files"],
            "bytes": audit_before["bytes"],
            "manifest_sha256": audit_before["manifest_sha256"],
        },
        "workspace_files": {
            rel: {"bytes": entry["bytes"], "sha256": entry["sha256"]}
            for rel, entry in workspace_before.items()
        },
        "untouched_main_files": untouched_files_before,
        "sidecars": sidecars_before,
        "artifact_directories": artifact_dirs_before,
        "sums_check": sums_check,
    }
    write_json(DOCS / "phase5.16e-snapshots-before.json", before_snapshot)

    targets_by_table, _target_ids = target_plan(proposed)
    expected_deleted = {
        f"{store}::{table}": int(rows)
        for store, tables in proposed["table_totals"].items()
        for table, rows in tables.items()
    }
    expected_remaining_hashes = dryrun["remaining_expected_hashes"]

    processed: list[str] = []
    store_reports: dict[str, Any] = {}
    deleted_rows: dict[str, int] = {}
    failure: str | None = None
    restore_results: list[dict[str, Any]] = []
    try:
        for rel in AFFECTED_STORES:
            if sha256_file(ROOT / rel) != current_main[rel]:
                raise RuntimeError(f"{rel} changed between preflight and deletion")
            report = clean_store(
                rel, targets_by_table, expected_deleted, expected_remaining_hashes
            )
            processed.append(rel)
            store_reports[rel] = report
            deleted_rows.update(report["deleted_rows"])
    except CommittedStoreError as exc:
        processed.append(exc.rel)
        store_reports[exc.rel] = exc.report
        deleted_rows.update(exc.report["deleted_rows"])
        failure = f"COMMITTED_STORE_ERROR: {exc}"
        try:
            restore_results = restore_stores(processed, backup)
        except Exception as restore_exc:
            failure += f"; RESTORE FAILED: {type(restore_exc).__name__}: {restore_exc}"
        result = {
            "phase": "5.16E",
            "started_at": started_at,
            "completed_at": utc_now(),
            "pass": False,
            "failure": failure,
            "processed_stores": processed,
            "deleted_rows": deleted_rows,
            "deleted_total": sum(deleted_rows.values()),
            "store_reports": store_reports,
            "restore": restore_results,
            "preconditions": {
                "sums_check": sums_check,
                "main_matches_inventory": main_matches_inventory,
                "main_matches_backup": main_matches_backup,
                "main_wal_empty": main_wal_empty,
                "process": precondition,
            },
            "note": "Cleanup aborted after commit; all processed stores were restored from the fresh backup.",
        }
        write_json(DOCS / "phase5.16e-cleanup-result.json", result)
        print(f"FAILED {failure}")
        return 2
    except Exception as exc:
        failure = f"{type(exc).__name__}: {exc}"
        try:
            restore_results = restore_stores(processed, backup)
        except Exception as restore_exc:
            failure += f"; RESTORE FAILED: {type(restore_exc).__name__}: {restore_exc}"
        result = {
            "phase": "5.16E",
            "started_at": started_at,
            "completed_at": utc_now(),
            "pass": False,
            "failure": failure,
            "processed_stores": processed,
            "deleted_rows": deleted_rows,
            "deleted_total": sum(deleted_rows.values()),
            "store_reports": store_reports,
            "restore": restore_results,
            "preconditions": {
                "sums_check": sums_check,
                "main_matches_inventory": main_matches_inventory,
                "main_matches_backup": main_matches_backup,
                "main_wal_empty": main_wal_empty,
                "process": precondition,
            },
            "note": "Cleanup aborted; previously processed stores were restored from the fresh backup.",
        }
        write_json(DOCS / "phase5.16e-cleanup-result.json", result)
        print(f"FAILED {failure}")
        return 2

    # --- post-cleanup verification ------------------------------------------------------
    after_snapshots = {
        rel: store_snapshot(rel, include_logical=True) for rel in MAIN_STORES
    }
    after_checks = {rel: refresh_readonly(ROOT / rel) for rel in MAIN_STORES}
    after_main_files = {rel: sha256_file(ROOT / rel) for rel in MAIN_STORES}

    connections = {rel: ro_connect(ROOT / rel) for rel in (*MAIN_STORES, *SCENARIO_B_STORES)}
    try:
        after = before_state(proposed, protected, connections)
        target_remaining_checks = []
        for group, payload in proposed["groups"].items():
            for item in payload["targets"]:
                remaining = count_for_ids(
                    connections[item["store"]],
                    item["table"],
                    item["key_column"],
                    item["ids"],
                )
                target_remaining_checks.append(
                    {
                        "group": group,
                        "store": item["store"],
                        "table": item["table"],
                        "remaining": remaining,
                    }
                )
        # main counts and orphan residuals
        after_counts = {rel: table_row_counts(connections[rel]) for rel in MAIN_STORES}
        runs_ids = {row[0] for row in connections[RUNS_STORE].execute("SELECT run_id FROM runs")}
        thread_rows = {
            row[0]: int(row[1])
            for row in connections[CHECKPOINT_STORE].execute(
                "SELECT thread_id, COUNT(*) FROM checkpoints GROUP BY thread_id"
            )
        }
        write_rows = {
            row[0]: int(row[1])
            for row in connections[CHECKPOINT_STORE].execute(
                "SELECT thread_id, COUNT(*) FROM writes GROUP BY thread_id"
            )
        }
        orphan_thread_ids = set(thread_rows) - runs_ids
        orphan_thread_cps = sum(thread_rows[item] for item in orphan_thread_ids)
        orphan_thread_writes = sum(write_rows.get(item, 0) for item in orphan_thread_ids)
        orphan_revision_rows = int(
            connections[RUNS_STORE]
            .execute(
                "SELECT COUNT(*) FROM revisions WHERE run_id NOT IN (SELECT run_id FROM runs)"
            )
            .fetchone()[0]
        )
        orphan_operation_rows = int(
            connections[RUNS_STORE]
            .execute(
                "SELECT COUNT(*) FROM operations WHERE run_id NOT IN (SELECT run_id FROM runs)"
            )
            .fetchone()[0]
        )
        orphan_decision_rows = int(
            connections[RUNS_STORE]
            .execute(
                "SELECT COUNT(*) FROM decisions WHERE run_id NOT IN (SELECT run_id FROM runs)"
            )
            .fetchone()[0]
        )
        orphan_event_rows = int(
            connections[RUNS_STORE]
            .execute(
                "SELECT COUNT(*) FROM events WHERE run_id NOT IN (SELECT run_id FROM runs)"
            )
            .fetchone()[0]
        )
        # Orphan clarifications without opening another store read-write.
        connections[CLARIFICATION_STORE].execute(
            "DROP TABLE IF EXISTS temp._phase516e_runs"
        )
        connections[CLARIFICATION_STORE].execute(
            "CREATE TEMP TABLE _phase516e_runs(value TEXT PRIMARY KEY)"
        )
        connections[CLARIFICATION_STORE].executemany(
            "INSERT OR IGNORE INTO _phase516e_runs(value) VALUES (?)",
            ((run_id,) for run_id in runs_ids),
        )
        orphan_clarification_rows = int(
            connections[CLARIFICATION_STORE]
            .execute(
                "SELECT COUNT(*) FROM clarification_requests WHERE run_id NOT IN "
                "(SELECT value FROM _phase516e_runs)"
            )
            .fetchone()[0]
        )
        connections[CLARIFICATION_STORE].execute("DROP TABLE IF EXISTS temp._phase516e_runs")
        orphan_composition = compute_orphan_composition(
            connections, protected, orphan_thread_ids, orphan_clarification_rows
        )
        remaining_spec = protected["all_remaining_after_proposed_cleanup"]
        remaining_ids_after = {
            "runs": {
                "expected": len(remaining_spec["run_ids"]),
                "actual": len(runs_ids),
                "match": runs_ids == set(remaining_spec["run_ids"]),
            },
            "threads": {
                "expected": len(remaining_spec["thread_ids"]),
                "actual": len(set(thread_rows)),
                "match": set(thread_rows) == set(remaining_spec["thread_ids"]),
            },
            "clarifications": {
                "expected": len(remaining_spec["clarification_request_ids"]),
                "actual": int(
                    connections[CLARIFICATION_STORE]
                    .execute("SELECT COUNT(*) FROM clarification_requests")
                    .fetchone()[0]
                ),
                "match": {
                    row[0]
                    for row in connections[CLARIFICATION_STORE].execute(
                        "SELECT request_id FROM clarification_requests"
                    )
                }
                == set(remaining_spec["clarification_request_ids"]),
            },
        }
    finally:
        for connection in connections.values():
            connection.close()

    scenario_b_files_after = {rel: sha256_file(ROOT / rel) for rel in SCENARIO_B_STORES}
    workspace_after = workspace_file_snapshot()
    audit_after = audit_trail_summary()
    untouched_files_after = {rel: sha256_file(ROOT / rel) for rel in UNTOUCHED_MAIN_STORES}
    artifact_dirs_after = len(list((ROOT / "data" / "artifacts").iterdir()))

    # --- compare expected/actual --------------------------------------------------------
    expected_orphan_rows = {
        "revisions": 2,
        "operations": 15257,
        "checkpoint_threads": 90,
        "checkpoints": 791,
        "writes": 7224,
        "clarification_requests": 10,
        "decisions": 0,
        "events": 0,
    }
    orphan_composition_ok = (
        orphan_composition["orphan_revisions"]["total_rows"] == 2
        and orphan_composition["orphan_revisions"]["other_run_ids"] == []
        and orphan_composition["orphan_operations"]["total_rows"] == 15257
        and orphan_composition["orphan_operations"]["baseline_orphan_rows"] == 14477
        and orphan_composition["orphan_operations"]["demo_benchmark_rows"] == 775
        and orphan_composition["orphan_operations"]["unproven_rows"] == 5
        and orphan_composition["orphan_operations"]["other_rows"] == 0
        and orphan_composition["orphan_threads"]["total_threads"] == 90
        and orphan_composition["orphan_threads"]["baseline_threads"] == 87
        and orphan_composition["orphan_threads"]["other_threads"] == 3
        and orphan_composition["orphan_threads"]["baseline_checkpoints"] == 764
        and orphan_composition["orphan_threads"]["other_checkpoints"] == 27
        and orphan_composition["orphan_threads"]["baseline_writes"] == 6971
        and orphan_composition["orphan_threads"]["other_writes"] == 253
        and orphan_composition["orphan_clarifications"]["total_rows"] == 10
    )
    orphan_ok = (
        orphan_revision_rows == expected_orphan_rows["revisions"]
        and orphan_operation_rows == expected_orphan_rows["operations"]
        and orphan_thread_cps == expected_orphan_rows["checkpoints"]
        and orphan_thread_writes == expected_orphan_rows["writes"]
        and len(orphan_thread_ids) == expected_orphan_rows["checkpoint_threads"]
        and orphan_clarification_rows == expected_orphan_rows["clarification_requests"]
        and orphan_decision_rows == 0
        and orphan_event_rows == 0
        and orphan_composition_ok
    )

    deleted_counts_match = all(
        deleted_rows.get(key, 0) == expected
        for key, expected in expected_deleted.items()
    ) and sum(deleted_rows.values()) == 764806
    counts_csv_rows = []
    table_count_checks = []
    for rel in MAIN_STORES:
        for table in sorted(after_counts[rel]):
            before_rows = before["main_row_counts"][rel][table]
            after_rows = after_counts[rel][table]
            expected_after = before_rows - expected_deleted.get(f"{rel}::{table}", 0)
            ok = after_rows == expected_after
            table_count_checks.append(
                {
                    "store": rel,
                    "table": table,
                    "before": before_rows,
                    "after": after_rows,
                    "deleted": before_rows - after_rows,
                    "expected_after": expected_after,
                    "ok": ok,
                }
            )
            counts_csv_rows.append(table_count_checks[-1])
    counts_ok = all(check["ok"] for check in table_count_checks)

    affected_hash_checks = {}
    for rel in AFFECTED_STORES:
        for table, entry in after_snapshots[rel]["tables"].items():
            expected = dryrun["remaining_hashes"].get(f"{rel}::{table}")
            affected_hash_checks[f"{rel}::{table}"] = {
                "rows": entry["rows"],
                "logical_sha256": entry["logical_sha256"],
                "expected_dryrun_remaining": expected,
                "match": expected is not None
                and entry["rows"] == expected["rows"]
                and entry["logical_sha256"] == expected["logical_sha256"],
            }
    untouched_hash_checks = {}
    for rel in UNTOUCHED_MAIN_STORES:
        for table, entry in after_snapshots[rel]["tables"].items():
            expected = backup["stores"][rel]["tables"][table]
            untouched_hash_checks[f"{rel}::{table}"] = {
                "rows": entry["rows"],
                "logical_sha256": entry["logical_sha256"],
                "match": entry["rows"] == expected["source_rows"]
                and entry["logical_sha256"] == expected["source_logical_sha256"],
            }

    protected_fingerprint_checks = {
        group: {
            "before": before["protected_fingerprints"][group],
            "after": after["protected_fingerprints"][group],
            "match": before["protected_fingerprints"][group]
            == after["protected_fingerprints"][group],
        }
        for group in before["protected_fingerprints"]
    }
    scenario_a_extra_ok = (
        before["scenario_a_extra"] == after["scenario_a_extra"]
        and after["scenario_a_extra"]["revision_numbers"]
        == protected["scenario_a"]["revision_numbers"]
        and after["scenario_a_extra"]["clarification_request_ids"]
        == protected["scenario_a"]["clarification_request_ids"]
    )
    live_checks = {
        "scenario_b_files_unchanged": scenario_b_files_before == scenario_b_files_after,
        "scenario_b_fingerprint_unchanged": before["scenario_b_fingerprint"]
        == after["scenario_b_fingerprint"],
        "workspace_files_unchanged": workspace_before == workspace_after,
        "audit_trail_unchanged": audit_before["manifest_sha256"]
        == audit_after["manifest_sha256"],
        "untouched_main_files_unchanged": untouched_files_before == untouched_files_after,
        "artifact_directories_unchanged": artifact_dirs_before == artifact_dirs_after,
    }
    core_conditions = {
        "sums_verified": True,
        "deleted_counts_match_approved": deleted_counts_match,
        "counts_after_match_expected": counts_ok,
        "no_target_rows_remain": all(
            check["remaining"] == 0 for check in target_remaining_checks
        ),
        "affected_remaining_hashes_match_dryrun": all(
            check["match"] for check in affected_hash_checks.values()
        ),
        "untouched_main_hashes_match_backup": all(
            check["match"] for check in untouched_hash_checks.values()
        ),
        "remaining_ids_exact": all(check["match"] for check in remaining_ids_after.values()),
        "integrity_all_ok": all(
            check["integrity_ok"] for check in after_checks.values()
        ),
        "foreign_keys_all_clean": all(
            check["foreign_key_ok"] for check in after_checks.values()
        ),
        "protected_presence_before": all(
            check["ok"] for check in before["protected_presence"].values()
        ),
        "protected_presence_after": all(
            check["ok"] for check in after["protected_presence"].values()
        ),
        "protected_fingerprints_unchanged": all(
            check["match"] for check in protected_fingerprint_checks.values()
        ),
        "scenario_a_revisions_answers_unchanged": scenario_a_extra_ok,
        "remaining_orphans_match_expected_residuals": orphan_ok,
        "remaining_orphan_composition_matches_protected_groups": orphan_composition_ok,
    }
    core_ok = all(core_conditions.values())
    live_ok = all(live_checks.values())
    pass_ok = core_ok and live_ok

    if not core_ok:
        # Integrity/protected failure: stop and restore all cleaned stores from the fresh backup.
        try:
            restore_results = restore_stores(processed, backup)
        except Exception as exc:
            restore_results = [{"error": f"{type(exc).__name__}: {exc}"}]
        failure_conditions = [key for key, ok in core_conditions.items() if not ok]
        result = {
            "phase": "5.16E",
            "started_at": started_at,
            "completed_at": utc_now(),
            "pass": False,
            "failure": f"core verification failed: {failure_conditions}",
            "processed_stores": processed,
            "deleted_rows": deleted_rows,
            "deleted_total": sum(deleted_rows.values()),
            "store_reports": store_reports,
            "restore": restore_results,
            "core_conditions": core_conditions,
            "live_checks": live_checks,
            "target_remaining_checks": target_remaining_checks,
            "after_counts": after_counts,
            "integrity": {
                rel: {
                    "integrity_check": after_checks[rel]["integrity_check"],
                    "foreign_key_rows": len(after_checks[rel]["foreign_key_rows"]),
                }
                for rel in MAIN_STORES
            },
            "note": (
                "Core verification failed; cleaned stores were restored from the fresh backup "
                "and the phase must stop for owner review."
            ),
        }
        write_json(DOCS / "phase5.16e-cleanup-result.json", result)
        print(f"CORE FAILURE {failure_conditions}; restored={bool(restore_results)}")
        return 3

    # --- success evidence ---------------------------------------------------------------
    after_snapshot = {
        "phase": "5.16E",
        "captured_at": utc_now(),
        "main_file_sha256": after_main_files,
        "main_table_hashes": {
            rel: {
                table: {
                    "rows": entry["rows"],
                    "logical_sha256": entry["logical_sha256"],
                }
                for table, entry in after_snapshots[rel]["tables"].items()
            }
            for rel in MAIN_STORES
        },
        "main_file_sizes": {rel: (ROOT / rel).stat().st_size for rel in MAIN_STORES},
        "main_integrity": {
            rel: {
                "integrity_check": after_checks[rel]["integrity_check"],
                "foreign_key_rows": len(after_checks[rel]["foreign_key_rows"]),
            }
            for rel in MAIN_STORES
        },
        "protected_presence": after["protected_presence"],
        "protected_fingerprints": after["protected_fingerprints"],
        "scenario_a_extra": after["scenario_a_extra"],
        "scenario_b_fingerprint": after["scenario_b_fingerprint"],
        "scenario_b_files": scenario_b_files_after,
        "audit_trail": {
            "files": audit_after["files"],
            "bytes": audit_after["bytes"],
            "manifest_sha256": audit_after["manifest_sha256"],
        },
        "workspace_files": {
            rel: {"bytes": entry["bytes"], "sha256": entry["sha256"]}
            for rel, entry in workspace_after.items()
        },
        "untouched_main_files": untouched_files_after,
        "artifact_directories": artifact_dirs_after,
        "remaining_orphans": {
            "revisions": orphan_revision_rows,
            "operations": orphan_operation_rows,
            "decisions": orphan_decision_rows,
            "events": orphan_event_rows,
            "clarification_requests": orphan_clarification_rows,
            "checkpoint_threads": len(orphan_thread_ids),
            "checkpoints": orphan_thread_cps,
            "writes": orphan_thread_writes,
            "expected": expected_orphan_rows,
            "composition": orphan_composition,
        },
        "remaining_ids": remaining_ids_after,
    }
    write_json(DOCS / "phase5.16e-snapshots-after.json", after_snapshot)

    sidecars_after = {
        rel: {
            suffix: (
                (Path(str(ROOT / rel) + suffix).stat().st_size,
                 sha256_file(Path(str(ROOT / rel) + suffix)))
                if Path(str(ROOT / rel) + suffix).exists()
                else None
            )
            for suffix in ("-wal", "-shm")
        }
        for rel in MAIN_STORES
    }
    result = {
        "phase": "5.16E",
        "started_at": started_at,
        "completed_at": utc_now(),
        "pass": pass_ok,
        "deleted_rows": deleted_rows,
        "deleted_total": sum(deleted_rows.values()),
        "dryrun_vs_actual": {
            "dryrun_pass": bool(dryrun.get("pass")),
            "dryrun_deleted_rows": dryrun.get("deleted_rows"),
            "dryrun_deleted_total": sum(dryrun.get("deleted_rows", {}).values()),
            "actual_deleted_rows": deleted_rows,
            "actual_deleted_total": sum(deleted_rows.values()),
            "match": dryrun.get("deleted_rows") == deleted_rows,
        },
        "store_reports": store_reports,
        "counts": table_count_checks,
        "counts_csv": "phase5.16e-cleanup-counts.csv",
        "affected_remaining_hash_checks": affected_hash_checks,
        "untouched_main_hash_checks": untouched_hash_checks,
        "target_remaining_checks": target_remaining_checks,
        "target_row_checks_after": after["target_row_checks"],
        "protected_presence_before": before["protected_presence"],
        "protected_presence_after": after["protected_presence"],
        "protected_fingerprints": protected_fingerprint_checks,
        "scenario_a_extra_before": before["scenario_a_extra"],
        "scenario_a_extra_after": after["scenario_a_extra"],
        "scenario_b_fingerprint_before": before["scenario_b_fingerprint"],
        "scenario_b_fingerprint_after": after["scenario_b_fingerprint"],
        "scenario_b_files_before": scenario_b_files_before,
        "scenario_b_files_after": scenario_b_files_after,
        "audit_trail_before": {
            "files": audit_before["files"],
            "bytes": audit_before["bytes"],
            "manifest_sha256": audit_before["manifest_sha256"],
        },
        "audit_trail_after": {
            "files": audit_after["files"],
            "bytes": audit_after["bytes"],
            "manifest_sha256": audit_after["manifest_sha256"],
        },
        "workspace_files_before_count": len(workspace_before),
        "workspace_files_after_count": len(workspace_after),
        "untouched_main_files_before": untouched_files_before,
        "untouched_main_files_after": untouched_files_after,
        "integrity": {
            rel: {
                "integrity_check": after_checks[rel]["integrity_check"],
                "integrity_ok": after_checks[rel]["integrity_ok"],
                "foreign_key_rows": len(after_checks[rel]["foreign_key_rows"]),
                "foreign_key_ok": after_checks[rel]["foreign_key_ok"],
            }
            for rel in MAIN_STORES
        },
        "remaining_orphans": {
            "revisions": orphan_revision_rows,
            "operations": orphan_operation_rows,
            "decisions": orphan_decision_rows,
            "events": orphan_event_rows,
            "clarification_requests": orphan_clarification_rows,
            "checkpoint_threads": len(orphan_thread_ids),
            "checkpoints": orphan_thread_cps,
            "writes": orphan_thread_writes,
            "expected": expected_orphan_rows,
            "ok": orphan_ok,
            "composition": orphan_composition,
        },
        "remaining_ids": remaining_ids_after,
        "main_file_sizes": {
            rel: {
                "before": before_snapshot["main_file_sizes"][rel],
                "after": (ROOT / rel).stat().st_size,
                "unchanged": before_snapshot["main_file_sizes"][rel]
                == (ROOT / rel).stat().st_size,
            }
            for rel in MAIN_STORES
        },
        "sidecars_before": sidecars_before,
        "sidecars_after": sidecars_after,
        "no_vacuum": True,
        "no_reindex": True,
        "no_analyze": True,
        "no_rebuild": True,
        "artifact_directories_before": artifact_dirs_before,
        "artifact_directories_after": artifact_dirs_after,
        "backup": {
            "directory": str(BACKUP_DIR),
            "sha256sums": str(BACKUP_DIR / "SHA256SUMS"),
            "sha256sums_docs_copy": str(DOCS / "phase5.16e-backup-SHA256SUMS.txt"),
            "files_verified": sums_check["files_verified"],
            "restore_verification_all_ok": backup["restore_verification"]["all_ok"],
            "store_backup_sha256": {
                rel: backup["stores"][rel]["backup_file_sha256"] for rel in MAIN_STORES
            },
        },
        "preconditions": {
            "inventory_ok": preflight["inventory_ok"],
            "approved_set_exactly_764806": preflight["approved_set_exactly_764806"],
            "dryrun_pass": preflight["dryrun_pass"],
            "backup_restore_all_ok": preflight["backup_restore_all_ok"],
            "sums_check": sums_check,
            "main_matches_inventory": main_matches_inventory,
            "main_matches_backup": main_matches_backup,
            "main_wal_empty": main_wal_empty,
            "process": precondition,
        },
        "conditions": {
            "core": core_conditions,
            "protected_live": live_checks,
        },
        "before_snapshot": "phase5.16e-snapshots-before.json",
        "after_snapshot": "phase5.16e-snapshots-after.json",
        "dryrun_result": "phase5.16e-dryrun-result.json",
        "report": "phase5.16e-cleanup-report.md",
        "note": (
            "One transaction per store, child-first. No VACUUM, REINDEX, ANALYZE or rebuild. "
            "The approved 764,806 test rows were deleted only from runs/checkpoints/clarifications; "
            "all other stores, audit trail, artifacts and protected rows were untouched."
        ),
    }
    write_json(DOCS / "phase5.16e-cleanup-result.json", result)
    write_csv(
        DOCS / "phase5.16e-cleanup-counts.csv",
        counts_csv_rows,
        ["store", "table", "before", "after", "deleted", "expected_after", "ok"],
    )

    print(f"pass={pass_ok} core_ok={core_ok} live_ok={live_ok}")
    print(f"deleted_rows={sum(deleted_rows.values())} per_table={deleted_rows}")
    for name, ok in core_conditions.items():
        if not ok:
            print(f"  CORE FAIL {name}")
    for name, ok in live_checks.items():
        if not ok:
            print(f"  LIVE FAIL {name}")
    print(f"remaining_orphans={ {k: v for k, v in after_snapshot['remaining_orphans'].items() if k != 'expected'} }")
    print(
        "integrity="
        f"{ {rel: after_checks[rel]['integrity_check'] for rel in MAIN_STORES} } "
        f"fk_rows={ {rel: len(after_checks[rel]['foreign_key_rows']) for rel in MAIN_STORES} }"
    )
    print(f"main_files_changed={ [rel for rel in MAIN_STORES if after_main_files[rel] != current_main[rel]] }")
    print(f"sidecars_changed={ {rel: sidecars_before[rel] != sidecars_after[rel] for rel in MAIN_STORES} }")
    return 0 if pass_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
