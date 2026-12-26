#!/usr/bin/env python3
"""Phase 5.16E dry run of the conditionally approved 764,806-row deletion on fresh copies.

The eight main/Scenario B stores are copied to ``/tmp/phase516e-dryrun``; only the copies are
opened read-write.  The script verifies the fresh copies, deletes exactly the approved rows with
one transaction per store in child-first order, and checks integrity, foreign keys, protected
records, expected remaining hashes and orphan residuals.  It never writes a working store.
"""

from __future__ import annotations

import shutil
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Any

from phase515e_dryrun import (
    CHECKPOINT_STORE,
    CLARIFICATION_STORE,
    RUNS_STORE,
    group_fingerprint,
    protected_id_sets,
    protected_presence,
    scenario_b_fingerprint,
    target_plan,
)
from phase516e_common import (
    AFFECTED_STORES,
    DOCS,
    DRYRUN_DELETION_ORDER,
    DRYRUN_DIR,
    MAIN_STORES,
    ROOT,
    SCENARIO_B_STORES,
    audit_trail_summary,
    backup_name,
    discover_sqlite_stores,
    ensure_wal_empty,
    quote_ident,
    read_json,
    sha256_file,
    table_hash,
    table_names,
    utc_now,
    workspace_file_snapshot,
    write_csv,
    write_json,
)

COPY_STORES = (*MAIN_STORES, *SCENARIO_B_STORES)


def remove_own_dryrun() -> None:
    resolved = DRYRUN_DIR.resolve()
    if resolved != Path("/tmp/phase516e-dryrun").resolve():
        raise RuntimeError(f"refusing to remove unexpected directory: {resolved}")
    if resolved.exists():
        shutil.rmtree(resolved)


def connect_copy(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(str(path))
    connection.isolation_level = None
    return connection


def temp_ids(connection: sqlite3.Connection, ids: list[str] | set[str]):
    connection.execute("DROP TABLE IF EXISTS temp._phase516e_ids")
    connection.execute("CREATE TEMP TABLE _phase516e_ids(value TEXT PRIMARY KEY)")
    connection.executemany(
        "INSERT OR IGNORE INTO _phase516e_ids(value) VALUES (?)",
        ((str(item),) for item in sorted(ids)),
    )


def count_for_ids(connection: sqlite3.Connection, table: str, key: str, ids: list[str] | set[str]) -> int:
    if not ids:
        return 0
    temp_ids(connection, ids)
    try:
        return int(
            connection.execute(
                f"SELECT COUNT(*) FROM {quote_ident(table)} WHERE "
                f"{quote_ident(key)} IN (SELECT value FROM _phase516e_ids)"
            ).fetchone()[0]
        )
    finally:
        connection.execute("DROP TABLE IF EXISTS temp._phase516e_ids")


def fingerprint(
    connection: sqlite3.Connection, table: str, key: str, ids: list[str] | set[str]
) -> dict[str, Any]:
    if not ids:
        return {"rows": 0, "logical_sha256": table_hash(connection, table, where="0")[1]}
    temp_ids(connection, ids)
    try:
        rows, digest = table_hash(
            connection,
            table,
            where=f"{quote_ident(key)} IN (SELECT value FROM _phase516e_ids)",
        )
    finally:
        connection.execute("DROP TABLE IF EXISTS temp._phase516e_ids")
    return {"rows": rows, "logical_sha256": digest}


def remaining_fingerprint(
    connection: sqlite3.Connection, table: str, key: str, ids: set[str]
) -> dict[str, Any]:
    if not ids:
        rows, digest = table_hash(connection, table)
        return {"rows": rows, "logical_sha256": digest}
    temp_ids(connection, ids)
    try:
        rows, digest = table_hash(
            connection,
            table,
            where=f"{quote_ident(key)} NOT IN (SELECT value FROM _phase516e_ids)",
        )
    finally:
        connection.execute("DROP TABLE IF EXISTS temp._phase516e_ids")
    return {"rows": rows, "logical_sha256": digest}


def copy_source_file(rel: str, dest: Path) -> None:
    ensure_wal_empty(ROOT / rel)
    shutil.copyfile(ROOT / rel, dest)


def main() -> int:
    started_at = utc_now()
    proposed = read_json(DOCS / "phase5.15e-proposed-deletions.json")
    protected = read_json(DOCS / "phase5.15e-protected-ids.json")
    inventory = read_json(DOCS / "phase5.16e-inventory.json")
    backup = read_json(DOCS / "phase5.16e-backup-manifest.json")
    inventory_515 = read_json(DOCS / "phase5.15e-inventory.json")

    if not inventory.get("inventory_ok"):
        raise RuntimeError("fresh inventory did not pass; refusing dry run")
    approved = inventory["approved_set_comparison"]
    if not (
        approved["pass"]
        and approved["proposed_total_rows"] == 764806
        and approved["derived_total_rows"] == 764806
    ):
        raise RuntimeError("approved deletion set is not exactly 764,806 rows; refusing dry run")

    # Preconditions: current main stores match inventory/backup; no one else is writing them.
    current_main = {rel: sha256_file(ROOT / rel) for rel in MAIN_STORES}
    main_matches_inventory = {
        rel: current_main[rel]
        == inventory["main_store_snapshots"][rel]["file"]["sha256"]
        for rel in MAIN_STORES
    }
    main_matches_backup = {
        rel: current_main[rel] == backup["stores"][rel]["backup_file_sha256"]
        for rel in MAIN_STORES
    }
    if not all(main_matches_inventory.values()) or not all(main_matches_backup.values()):
        raise RuntimeError(
            f"main store changed since inventory/backup: inventory={main_matches_inventory} "
            f"backup={main_matches_backup}"
        )

    source_before = {rel: sha256_file(ROOT / rel) for rel in discover_sqlite_stores()}
    scenario_b_files_before = {rel: sha256_file(ROOT / rel) for rel in SCENARIO_B_STORES}
    workspace_before = workspace_file_snapshot()
    audit_before = audit_trail_summary()

    remove_own_dryrun()
    DRYRUN_DIR.mkdir(parents=True, exist_ok=True)
    for rel in COPY_STORES:
        dest = DRYRUN_DIR / backup_name(rel)
        copy_source_file(rel, dest)
        if sha256_file(dest) != source_before[rel]:
            raise RuntimeError(f"dry-run copy of {rel} does not match source")
    copy_sha_before = {rel: sha256_file(DRYRUN_DIR / backup_name(rel)) for rel in COPY_STORES}
    if copy_sha_before != {rel: source_before[rel] for rel in COPY_STORES}:
        raise RuntimeError("dry-run copy SHA mismatch")

    targets_by_table, target_ids = target_plan(proposed)
    protected_sets = protected_id_sets(protected)
    protected_run_like = (
        protected_sets["run_ids"]
        | protected_sets["revision_run_ids"]
        | protected_sets["operation_run_ids"]
        | protected_sets["thread_ids"]
    )
    overlap = {
        "run_ids": sorted(target_ids["run_id"] & protected_run_like),
        "thread_ids": sorted(target_ids["thread_id"] & protected_sets["thread_ids"]),
        "request_ids": sorted(
            target_ids["request_id"] & protected_sets["clarification_request_ids"]
        ),
    }
    if any(overlap.values()):
        raise RuntimeError(f"target IDs overlap protected IDs: {overlap}")

    conns: dict[str, sqlite3.Connection] = {
        rel: connect_copy(DRYRUN_DIR / backup_name(rel)) for rel in COPY_STORES
    }
    try:
        counts_before = {
            rel: {
                table: int(
                    conns[rel].execute(f"SELECT COUNT(*) FROM {quote_ident(table)}").fetchone()[0]
                )
                for table in table_names(conns[rel])
            }
            for rel in COPY_STORES
        }
        main_counts_match_inventory = {
            rel: counts_before[rel]
            == {
                table: entry["rows"]
                for table, entry in inventory["main_store_snapshots"][rel]["tables"].items()
            }
            for rel in MAIN_STORES
        }

        target_group_checks = []
        for group, payload in proposed["groups"].items():
            for item in payload["targets"]:
                actual = count_for_ids(
                    conns[item["store"]], item["table"], item["key_column"], item["ids"]
                )
                target_group_checks.append(
                    {
                        "group": group,
                        "store": item["store"],
                        "table": item["table"],
                        "expected": item["rows"],
                        "actual": actual,
                        "ok": actual == item["rows"],
                    }
                )
        if not all(check["ok"] for check in target_group_checks):
            raise RuntimeError("target group rows do not match the approved plan")

        remaining_expected: dict[str, Any] = {}
        for rel in COPY_STORES:
            for table in table_names(conns[rel]):
                key = (rel, table)
                if key in targets_by_table:
                    info = targets_by_table[key]
                    remaining_expected[f"{rel}::{table}"] = remaining_fingerprint(
                        conns[rel], table, info["key"], info["ids"]
                    )
                else:
                    rows, digest = table_hash(conns[rel], table)
                    remaining_expected[f"{rel}::{table}"] = {
                        "rows": rows,
                        "logical_sha256": digest,
                    }

        presence_before = protected_presence(conns, protected)
        fingerprints_before = {
            group_name: group_fingerprint(conns, group)
            for group_name, group in protected.items()
            if isinstance(group, dict) and group_name != "scenario_b"
        }
        scenario_b_before = scenario_b_fingerprint(conns)
        scenario_a = protected["scenario_a"]
        scenario_a_extra_before = {
            "revision_numbers": [
                row[0]
                for row in conns[RUNS_STORE].execute(
                    "SELECT number FROM revisions WHERE run_id = ? ORDER BY number",
                    (scenario_a["run_ids"][0],),
                )
            ],
            "clarification_request_ids": [
                row[0]
                for row in conns[CLARIFICATION_STORE].execute(
                    "SELECT request_id FROM clarification_requests WHERE run_id = ? "
                    "ORDER BY request_id",
                    (scenario_a["run_ids"][0],),
                )
            ],
        }

        # --- apply the approved deletions to the copies only ---------------------------
        deleted_rows: dict[str, int] = {}
        for rel in AFFECTED_STORES:
            connection = conns[rel]
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("BEGIN IMMEDIATE")
            for table in DRYRUN_DELETION_ORDER[rel]:
                info = targets_by_table.get((rel, table))
                if info is None:
                    continue
                temp_ids(connection, info["ids"])
                cursor = connection.execute(
                    f"DELETE FROM {quote_ident(table)} WHERE "
                    f"{quote_ident(info['key'])} IN (SELECT value FROM _phase516e_ids)"
                )
                deleted_rows[f"{rel}::{table}"] = int(cursor.rowcount)
                connection.execute("DROP TABLE IF EXISTS temp._phase516e_ids")
            connection.execute("COMMIT")

        # --- post-deletion validation on the copies ------------------------------------
        counts_after = {
            rel: {
                table: int(
                    conns[rel].execute(f"SELECT COUNT(*) FROM {quote_ident(table)}").fetchone()[0]
                )
                for table in table_names(conns[rel])
            }
            for rel in COPY_STORES
        }
        target_remaining_checks = []
        for group, payload in proposed["groups"].items():
            for item in payload["targets"]:
                remaining = count_for_ids(
                    conns[item["store"]], item["table"], item["key_column"], item["ids"]
                )
                target_remaining_checks.append(
                    {
                        "group": group,
                        "store": item["store"],
                        "table": item["table"],
                        "remaining": remaining,
                    }
                )
        remaining_hashes: dict[str, Any] = {}
        for rel in COPY_STORES:
            for table in table_names(conns[rel]):
                rows, digest = table_hash(conns[rel], table)
                remaining_hashes[f"{rel}::{table}"] = {
                    "rows": rows,
                    "logical_sha256": digest,
                }
        remaining_hash_checks = {
            key: {
                "expected_before": before,
                "actual_after": remaining_hashes.get(key),
                "match": remaining_hashes.get(key) == before,
            }
            for key, before in remaining_expected.items()
        }

        presence_after = protected_presence(conns, protected)
        fingerprints_after = {
            group_name: group_fingerprint(conns, group)
            for group_name, group in protected.items()
            if isinstance(group, dict) and group_name != "scenario_b"
        }
        scenario_b_after = scenario_b_fingerprint(conns)
        scenario_a_revisions_after = [
            row[0]
            for row in conns[RUNS_STORE].execute(
                "SELECT number FROM revisions WHERE run_id = ? ORDER BY number",
                (scenario_a["run_ids"][0],),
            )
        ]
        scenario_a_answers_after = [
            row[0]
            for row in conns[CLARIFICATION_STORE].execute(
                "SELECT request_id FROM clarification_requests WHERE run_id = ? "
                "ORDER BY request_id",
                (scenario_a["run_ids"][0],),
            )
        ]
        scenario_a_extra_ok = (
            scenario_a_extra_before["revision_numbers"]
            == scenario_a_revisions_after
            == scenario_a["revision_numbers"]
            and scenario_a_extra_before["clarification_request_ids"]
            == scenario_a_answers_after
            == scenario_a["clarification_request_ids"]
        )
        group_fingerprint_checks = {
            group_name: {
                "before": fingerprints_before[group_name],
                "after": fingerprints_after[group_name],
                "match": fingerprints_before[group_name] == fingerprints_after[group_name],
            }
            for group_name in fingerprints_before
        }

        # --- integrity and closure checks ---------------------------------------------
        integrity: dict[str, Any] = {}
        for rel in COPY_STORES:
            connection = conns[rel]
            integrity_rows = [row[0] for row in connection.execute("PRAGMA integrity_check")]
            fk_rows = [list(row) for row in connection.execute("PRAGMA foreign_key_check")]
            integrity[rel] = {
                "integrity_check": integrity_rows,
                "integrity_ok": integrity_rows == ["ok"],
                "foreign_key_rows": len(fk_rows),
                "foreign_key_check": fk_rows,
            }
        if any(not item["integrity_ok"] or item["foreign_key_rows"] for item in integrity.values()):
            raise RuntimeError(f"integrity/foreign-key failure in dry-run copies: {integrity}")

        # Expected orphan residuals (from the approved 5.15E classification).
        expected_orphan_rows: dict[tuple[str, str], int] = defaultdict(int)
        for row in inventory_515["orphan_summary"]:
            if row["proposed"] == "no" and row["table"] in {
                "revisions",
                "operations",
                "checkpoints",
                "writes",
                "clarification_requests",
            }:
                expected_orphan_rows[(row["store"], row["table"])] += int(row["rows"])
        runs_ids = {row[0] for row in conns[RUNS_STORE].execute("SELECT run_id FROM runs")}
        thread_rows = {
            row[0]: int(row[1])
            for row in conns[CHECKPOINT_STORE].execute(
                "SELECT thread_id, COUNT(*) FROM checkpoints GROUP BY thread_id"
            )
        }
        write_rows = {
            row[0]: int(row[1])
            for row in conns[CHECKPOINT_STORE].execute(
                "SELECT thread_id, COUNT(*) FROM writes GROUP BY thread_id"
            )
        }
        orphan_thread_ids = set(thread_rows) - runs_ids
        orphan_thread_cps = sum(thread_rows[item] for item in orphan_thread_ids)
        orphan_thread_writes = sum(write_rows.get(item, 0) for item in orphan_thread_ids)
        orphan_revision_rows = int(
            conns[RUNS_STORE].execute(
                "SELECT COUNT(*) FROM revisions WHERE run_id NOT IN (SELECT run_id FROM runs)"
            ).fetchone()[0]
        )
        orphan_operation_rows = int(
            conns[RUNS_STORE].execute(
                "SELECT COUNT(*) FROM operations WHERE run_id NOT IN (SELECT run_id FROM runs)"
            ).fetchone()[0]
        )
        orphan_decision_rows = int(
            conns[RUNS_STORE].execute(
                "SELECT COUNT(*) FROM decisions WHERE run_id NOT IN (SELECT run_id FROM runs)"
            ).fetchone()[0]
        )
        orphan_event_rows = int(
            conns[RUNS_STORE].execute(
                "SELECT COUNT(*) FROM events WHERE run_id NOT IN (SELECT run_id FROM runs)"
            ).fetchone()[0]
        )
        conns[CLARIFICATION_STORE].execute(
            "ATTACH DATABASE ? AS dryruns",
            (str(DRYRUN_DIR / backup_name(RUNS_STORE)),),
        )
        orphan_clarification_rows = int(
            conns[CLARIFICATION_STORE].execute(
                "SELECT COUNT(*) FROM clarification_requests "
                "WHERE run_id NOT IN (SELECT run_id FROM dryruns.runs)"
            ).fetchone()[0]
        )
        conns[CLARIFICATION_STORE].execute("DETACH DATABASE dryruns")

        expected_orphan_threads = sum(
            int(row["root_count"])
            for row in inventory_515["orphan_summary"]
            if row["proposed"] == "no"
            and row["table"] == "checkpoints"
            and row["store"] == CHECKPOINT_STORE
        )
        orphan_composition = compute_orphan_composition(
            conns, protected, orphan_thread_ids, orphan_clarification_rows
        )
        target_remaining_zero = all(item["remaining"] == 0 for item in target_remaining_checks)
        remaining_orphan = {
            "revisions": orphan_revision_rows,
            "operations": orphan_operation_rows,
            "decisions": orphan_decision_rows,
            "events": orphan_event_rows,
            "clarification_requests": orphan_clarification_rows,
            "checkpoint_threads": len(orphan_thread_ids),
            "checkpoints": orphan_thread_cps,
            "writes": orphan_thread_writes,
            "expected": {
                "revisions": expected_orphan_rows[(RUNS_STORE, "revisions")],
                "operations": expected_orphan_rows[(RUNS_STORE, "operations")],
                "checkpoint_threads": expected_orphan_threads,
                "checkpoints": expected_orphan_rows[(CHECKPOINT_STORE, "checkpoints")],
                "writes": expected_orphan_rows[(CHECKPOINT_STORE, "writes")],
                "clarification_requests": expected_orphan_rows[
                    (CLARIFICATION_STORE, "clarification_requests")
                ],
            },
        }
        orphan_ok = (
            orphan_revision_rows == expected_orphan_rows[(RUNS_STORE, "revisions")]
            and orphan_operation_rows == expected_orphan_rows[(RUNS_STORE, "operations")]
            and orphan_thread_cps == expected_orphan_rows[(CHECKPOINT_STORE, "checkpoints")]
            and orphan_thread_writes == expected_orphan_rows[(CHECKPOINT_STORE, "writes")]
            and orphan_clarification_rows
            == expected_orphan_rows[(CLARIFICATION_STORE, "clarification_requests")]
            and orphan_decision_rows == 0
            and orphan_event_rows == 0
            and len(orphan_thread_ids) == expected_orphan_threads
        )

        # all_remaining_after_proposed_cleanup exact ID equality on the copies.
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
                    conns[CLARIFICATION_STORE].execute(
                        "SELECT COUNT(*) FROM clarification_requests"
                    ).fetchone()[0]
                ),
                "match": {
                    row[0]
                    for row in conns[CLARIFICATION_STORE].execute(
                        "SELECT request_id FROM clarification_requests"
                    )
                }
                == set(remaining_spec["clarification_request_ids"]),
            },
        }
    finally:
        for connection in conns.values():
            connection.close()

    # --- file-level evidence ----------------------------------------------------------
    copy_sha_after = {rel: sha256_file(DRYRUN_DIR / backup_name(rel)) for rel in COPY_STORES}
    source_after = {rel: sha256_file(ROOT / rel) for rel in discover_sqlite_stores()}
    source_unchanged = {rel: source_before.get(rel) == source_after.get(rel) for rel in source_after}
    scenario_b_files_after = {rel: sha256_file(ROOT / rel) for rel in SCENARIO_B_STORES}
    workspace_after = workspace_file_snapshot()
    audit_after = audit_trail_summary()
    untouched_copies = [
        rel for rel in COPY_STORES if rel not in AFFECTED_STORES
    ]
    untouched_copy_unchanged = {
        rel: copy_sha_before[rel] == copy_sha_after[rel] for rel in untouched_copies
    }
    protected_external_unchanged = {
        "scenario_b_files": scenario_b_files_before == scenario_b_files_after,
        "workspace_files": workspace_before == workspace_after,
        "audit_trail": audit_before["manifest_sha256"] == audit_after["manifest_sha256"],
    }

    expected_remaining = proposed["expected_remaining"]
    counts_csv_rows = []
    dynamic_expected_counts_ok = True
    main_expected_remaining_ok = True
    for rel in COPY_STORES:
        for table in sorted(counts_before[rel]):
            before = counts_before[rel][table]
            after = counts_after[rel][table]
            expected_after = before
            target_info = targets_by_table.get((rel, table))
            if target_info is not None:
                expected_after = before - sum(
                    int(item["rows"])
                    for group, payload in proposed["groups"].items()
                    for item in payload["targets"]
                    if item["store"] == rel and item["table"] == table
                )
            dynamic_expected_counts_ok = dynamic_expected_counts_ok and after == expected_after
            if rel in AFFECTED_STORES or rel in MAIN_STORES:
                proposed_expected = int(expected_remaining[rel][table])
                main_expected_remaining_ok = main_expected_remaining_ok and after == proposed_expected
            counts_csv_rows.append(
                {
                    "store": rel,
                    "table": table,
                    "before": before,
                    "deleted": before - after,
                    "after": after,
                    "expected_after": expected_after,
                    "proposed_expected_after": expected_remaining.get(rel, {}).get(table, ""),
                    "ok": str(after == expected_after).lower(),
                }
            )
    deleted_expected = {
        f"{store}::{table}": rows
        for store, tables in proposed["table_totals"].items()
        for table, rows in tables.items()
    }
    deleted_counts_ok = all(
        deleted_rows.get(key, 0) == expected for key, expected in deleted_expected.items()
    )

    pass_conditions = {
        "approved_set_exactly_764806": approved["pass"]
        and approved["proposed_total_rows"] == 764806
        and approved["derived_total_rows"] == 764806,
        "main_store_counts_match_inventory": all(main_counts_match_inventory.values()),
        "target_group_rows_match_approved_plan": all(
            check["ok"] for check in target_group_checks
        ),
        "targets_disjoint_from_protected": not any(overlap.values()),
        "deleted_counts_match_approved_table_totals": deleted_counts_ok,
        "counts_after_match_dynamic_expected": dynamic_expected_counts_ok,
        "main_counts_after_match_5_15e_expected_remaining": main_expected_remaining_ok,
        "no_target_rows_remain": target_remaining_zero,
        "protected_presence_before": all(check["ok"] for check in presence_before.values()),
        "protected_presence_after": all(check["ok"] for check in presence_after.values()),
        "protected_fingerprints_unchanged": all(
            check["match"] for check in group_fingerprint_checks.values()
        ),
        "scenario_a_revisions_and_answers_unchanged": scenario_a_extra_ok,
        "scenario_b_fingerprint_unchanged": scenario_b_before == scenario_b_after,
        "remaining_table_hashes_match": all(
            check["match"] for check in remaining_hash_checks.values()
        ),
        "integrity_checks_ok": all(item["integrity_ok"] for item in integrity.values()),
        "foreign_key_checks_clean": all(item["foreign_key_rows"] == 0 for item in integrity.values()),
        "remaining_orphans_match_expected_residuals": orphan_ok,
        "remaining_orphans_id_sets_exact": all(
            check["match"] for check in remaining_ids_after.values()
        ),
        "untouched_copies_unchanged": all(untouched_copy_unchanged.values()),
        "main_working_stores_unchanged_during_dry_run": all(
            source_unchanged.get(rel) for rel in MAIN_STORES
        ),
        "protected_live_files_unchanged_since_dry_run_start": all(
            protected_external_unchanged.values()
        ),
    }
    passed = all(pass_conditions.values())

    result = {
        "phase": "5.16E",
        "started_at": started_at,
        "completed_at": utc_now(),
        "copy_dir": str(DRYRUN_DIR),
        "proposed_rows": approved["proposed_total_rows"],
        "pass": passed,
        "pass_conditions": pass_conditions,
        "source_checks": {
            "sha256_before": source_before,
            "sha256_after": source_after,
            "main_matches_inventory": main_matches_inventory,
            "main_matches_backup": main_matches_backup,
            "unchanged_during_dry_run": source_unchanged,
            "scenario_b_files_before": scenario_b_files_before,
            "scenario_b_files_after": scenario_b_files_after,
            "protected_external_unchanged": protected_external_unchanged,
            "audit_trail_files": audit_after["files"],
            "audit_trail_manifest_sha256": audit_after["manifest_sha256"],
        },
        "copy_files": {
            "sha256_before": copy_sha_before,
            "sha256_after": copy_sha_after,
            "untouched_unchanged": untouched_copy_unchanged,
        },
        "target_group_checks": target_group_checks,
        "deleted_rows": deleted_rows,
        "deleted_counts_match": deleted_counts_ok,
        "counts": counts_csv_rows,
        "remaining_expected_hashes": remaining_expected,
        "remaining_hashes": remaining_hashes,
        "remaining_hash_checks": remaining_hash_checks,
        "protected_presence_before": presence_before,
        "protected_presence_after": presence_after,
        "protected_fingerprints": group_fingerprint_checks,
        "scenario_a_extra_before": scenario_a_extra_before,
        "scenario_a_extra_after": {
            "revision_numbers": scenario_a_revisions_after,
            "clarification_request_ids": scenario_a_answers_after,
        },
        "scenario_b_before": scenario_b_before,
        "scenario_b_after": scenario_b_after,
        "integrity": integrity,
        "target_remaining_zero": target_remaining_zero,
        "remaining_orphans": remaining_orphan,
        "remaining_orphan_composition": orphan_composition,
        "remaining_orphans_ok": orphan_ok,
        "remaining_ids_after": remaining_ids_after,
        "scenario_b_audit_trail_unchanged": protected_external_unchanged["audit_trail"],
    }
    write_json(DOCS / "phase5.16e-dryrun-result.json", result)
    write_json(
        DOCS / "phase5.16e-protected-verification.json",
        {
            "phase": "5.16E",
            "generated_at": utc_now(),
            "protected_presence_before": presence_before,
            "protected_presence_after": presence_after,
            "protected_fingerprints": group_fingerprint_checks,
            "scenario_a_extra_before": scenario_a_extra_before,
            "scenario_a_extra_after": {
                "revision_numbers": scenario_a_revisions_after,
                "clarification_request_ids": scenario_a_answers_after,
            },
            "scenario_b_before": scenario_b_before,
            "scenario_b_after": scenario_b_after,
            "protected_external_unchanged": protected_external_unchanged,
            "all_ok": pass_conditions["protected_presence_before"]
            and pass_conditions["protected_presence_after"]
            and pass_conditions["protected_fingerprints_unchanged"]
            and pass_conditions["scenario_a_revisions_and_answers_unchanged"]
            and pass_conditions["scenario_b_fingerprint_unchanged"]
            and pass_conditions["protected_live_files_unchanged_since_dry_run_start"],
        },
    )
    write_csv(
        DOCS / "phase5.16e-dryrun-counts.csv",
        counts_csv_rows,
        [
            "store",
            "table",
            "before",
            "deleted",
            "after",
            "expected_after",
            "proposed_expected_after",
            "ok",
        ],
    )
    write_json(
        DOCS / "phase5.16e-dryrun-integrity.json",
        {
            "phase": "5.16E",
            "generated_at": utc_now(),
            "integrity": integrity,
            "pass": pass_conditions["integrity_checks_ok"]
            and pass_conditions["foreign_key_checks_clean"],
        },
    )

    print(f"dry-run pass={passed}")
    for name, ok in pass_conditions.items():
        if not ok:
            print(f"  FAIL {name}")
    print(f"deleted_rows={sum(deleted_rows.values())} expected={proposed['grand_total_rows']}")
    print(
        "remaining_orphans="
        f"{ {key: value for key, value in remaining_orphan.items() if key != 'expected'} }"
    )
    print("integrity=" f"{ {rel: item['integrity_check'] for rel, item in integrity.items()} }")
    print(f"protected_external_unchanged={protected_external_unchanged}")
    print(
        "protected_all_ok="
        f"{pass_conditions['protected_presence_before'] and pass_conditions['protected_presence_after'] and pass_conditions['protected_fingerprints_unchanged'] and pass_conditions['scenario_b_fingerprint_unchanged']}"
    )
    return 0 if passed else 1


def compute_orphan_composition(
    conns: dict[str, sqlite3.Connection],
    protected: dict[str, Any],
    orphan_thread_ids: set[str],
    orphan_clarification_rows: int,
) -> dict[str, Any]:
    """Break residual orphans into the protected 5.15E groups, for the report."""
    orphan_revision_runs = {
        row[0]
        for row in conns[RUNS_STORE].execute(
            "SELECT DISTINCT run_id FROM revisions WHERE run_id NOT IN (SELECT run_id FROM runs)"
        )
    }
    orphan_operation_runs = {
        row[0]
        for row in conns[RUNS_STORE].execute(
            "SELECT DISTINCT run_id FROM operations WHERE run_id NOT IN (SELECT run_id FROM runs)"
        )
    }
    baseline = protected["baseline_pending_owner_decision"]
    demo = protected["deferred_demo_benchmark_orphan_operations"]
    unproven = protected["unproven_orphan_operations"]
    replay = protected["replay"]
    baseline_threads = set(baseline["thread_ids"]) & orphan_thread_ids
    other_threads = orphan_thread_ids - baseline_threads
    baseline_op_ids = sorted(orphan_operation_runs & set(baseline["orphan_operation_run_ids"]))
    demo_op_ids = sorted(orphan_operation_runs & set(demo["operation_run_ids"]))
    unproven_op_ids = sorted(orphan_operation_runs & set(unproven["operation_run_ids"]))
    other_op_ids = sorted(
        orphan_operation_runs
        - set(baseline["orphan_operation_run_ids"])
        - set(demo["operation_run_ids"])
        - set(unproven["operation_run_ids"])
    )
    return {
        "orphan_revisions": {
            "total_rows": count_for_ids(
                conns[RUNS_STORE], "revisions", "run_id", orphan_revision_runs
            ),
            "replay_run_ids": sorted(
                orphan_revision_runs & set(replay["revision_run_ids"])
            ),
            "other_run_ids": sorted(
                orphan_revision_runs - set(replay["revision_run_ids"])
            ),
        },
        "orphan_operations": {
            "total_rows": count_for_ids(
                conns[RUNS_STORE], "operations", "run_id", orphan_operation_runs
            ),
            "baseline_orphan_rows": count_for_ids(
                conns[RUNS_STORE], "operations", "run_id", baseline_op_ids
            ),
            "demo_benchmark_rows": count_for_ids(
                conns[RUNS_STORE], "operations", "run_id", demo_op_ids
            ),
            "unproven_rows": count_for_ids(
                conns[RUNS_STORE], "operations", "run_id", unproven_op_ids
            ),
            "other_rows": count_for_ids(
                conns[RUNS_STORE], "operations", "run_id", other_op_ids
            ),
        },
        "orphan_threads": {
            "total_threads": len(orphan_thread_ids),
            "baseline_threads": len(baseline_threads),
            "other_threads": len(other_threads),
            "baseline_checkpoints": count_for_ids(
                conns[CHECKPOINT_STORE], "checkpoints", "thread_id", baseline_threads
            ),
            "other_checkpoints": count_for_ids(
                conns[CHECKPOINT_STORE], "checkpoints", "thread_id", other_threads
            ),
            "baseline_writes": count_for_ids(
                conns[CHECKPOINT_STORE], "writes", "thread_id", baseline_threads
            ),
            "other_writes": count_for_ids(
                conns[CHECKPOINT_STORE], "writes", "thread_id", other_threads
            ),
        },
        "orphan_clarifications": {
            "replay_run_ids": sorted(replay["revision_run_ids"]),
            "total_rows": orphan_clarification_rows,
        },
    }


if __name__ == "__main__":
    raise SystemExit(main())
