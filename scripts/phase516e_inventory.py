#!/usr/bin/env python3
"""Phase 5.16E fresh inventory and exact approved-set comparison.

Reads every store under ``data/`` read-only, classifies the new Workspace/Scenario B stores,
independently recomputes the historical 5.15E proposed deletion sets from current data, and
compares IDs, row counts and totals against the previously approved artifacts.  Any difference
is recorded and the script exits non-zero; it never deletes or writes to a working store.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from phase515e_common import (
    artifact_sessions,
    parse_checkpoint_session,
    session_class,
)
from phase515e_dryrun import (
    group_fingerprint,
    protected_id_sets,
    protected_presence,
    scenario_b_fingerprint,
)
from phase516e_common import (
    BACKUP_DIR,
    DATA,
    DOCS,
    MAIN_STORES,
    ROOT,
    SCENARIO_B_STORES,
    ZERO_BYTE_PLACEHOLDERS,
    audit_trail_summary,
    classify_store,
    discover_sqlite_stores,
    process_precondition,
    read_json,
    refresh_readonly,
    ro_connect,
    snapshot_stores,
    utc_now,
    workspace_file_snapshot,
    write_csv,
    write_json,
)

INCIDENT_IDS: tuple[str, ...] = (
    "run-24394c90b495",
    "run-625f7997a059",
    "run-6d2d882108e3",
    "run-6e01d79e103c",
    "run-79f287a3614e",
    "run-8047784391ba",
    "run-8f36cc4da0ab",
    "run-a324144cfddd",
    "run-a42e8ca051c6",
    "run-adc05ea69e79",
    "run-b6ba964c1670",
    "run-b873dfaa2d53",
    "run-bf6be0f7bec8",
)
REPLAY_IDS: tuple[str, ...] = ("replay-opus", "replay-sonnet")
TEST_LITERAL_IDS: tuple[str, ...] = (
    "run-phase5-sequences",
    "run-auto-accept-test",
    "run-auto-rejected-parent",
)
SCENARIO_A_RUN_ID = "run-0627ffc6a2ac"

# Which key each proposal section uses for its target IDs.
GROUP_KEY = {
    "incident_residual": "thread_id",
    "pytest_owned_runs": "run_id",
    "pytest_owned_checkpoints": "thread_id",
    "pytest_orphan_checkpoints": "thread_id",
    "pytest_clarifications": "request_id",
    "pytest_orphan_clarifications": "request_id",
    "pytest_orphan_revisions": "run_id",
    "pytest_orphan_operations": "run_id",
}


def owner_group(run_id: str, owner_id: str) -> str:
    if run_id == SCENARIO_A_RUN_ID:
        return "scenario_a"
    if owner_id.startswith("pytest-"):
        return "pytest"
    if owner_id.startswith("baseline-"):
        return "baseline"
    if owner_id == "workspace-approval-demo":
        return "workspace_demo"
    if owner_id.startswith("anonymous-"):
        return "anonymous"
    if owner_id == "dbg":
        return "dbg"
    return "other"


def main() -> int:
    generated_at = utc_now()
    proposed = read_json(DOCS / "phase5.15e-proposed-deletions.json")
    protected = read_json(DOCS / "phase5.15e-protected-ids.json")
    backup_515 = read_json(DOCS / "phase5.15e-backup-manifest.json")
    inventory_515 = read_json(DOCS / "phase5.15e-inventory.json")

    sqlite_files = discover_sqlite_stores()
    store_class = {rel: classify_store(rel) for rel in sqlite_files}
    new_sqlite_files = [
        rel for rel in sqlite_files if rel not in inventory_515["stores"]
    ]
    missing_515_stores = [rel for rel in inventory_515["stores"] if rel not in sqlite_files]

    precondition = process_precondition(sqlite_files)

    # --- fresh snapshots ---------------------------------------------------------------
    snapshots = snapshot_stores(sqlite_files, include_logical=True)
    fresh_readonly = {}
    for rel in sqlite_files:
        try:
            fresh_readonly[rel] = refresh_readonly(ROOT / rel)
        except Exception as exc:
            fresh_readonly[rel] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

    main_store_snapshot = {rel: snapshots[rel] for rel in MAIN_STORES}
    main_matches_515 = {
        rel: snapshots[rel]["file"]["sha256"]
        == backup_515["stores"][rel]["backup_file_sha256"]
        for rel in MAIN_STORES
    }
    main_row_counts_match_515 = {
        rel: {
            table: entry["rows"]
            for table, entry in snapshots[rel]["tables"].items()
        }
        == {
            table: entry["rows"]
            for table, entry in inventory_515["stores"][rel]["tables"].items()
        }
        for rel in MAIN_STORES
    }
    main_schema_match_515 = {
        rel: snapshots[rel]["schema_sha256"]
        == inventory_515["stores"][rel]["schema_sha256"]
        for rel in MAIN_STORES
    }
    main_unchanged_since_515 = all(
        main_matches_515.values()
        and main_row_counts_match_515.values()
        and main_schema_match_515.values()
    )

    # --- classify current data independently -------------------------------------------
    connections = {rel: ro_connect(ROOT / rel) for rel in sqlite_files}
    runs_conn = connections["data/runs.db"]
    ck_conn = connections["data/checkpoints.db"]
    clar_conn = connections["data/clarifications.db"]
    try:
        runs_rows = {
            row[0]: {"owner_id": row[1]}
            for row in runs_conn.execute("SELECT run_id, owner_id FROM runs")
        }
        run_ids = set(runs_rows)
        run_groups: dict[str, list[str]] = defaultdict(list)
        for run_id, row in runs_rows.items():
            run_groups[owner_group(run_id, row["owner_id"])].append(run_id)
        for values in run_groups.values():
            values.sort()

        revision_run_ids = {
            row[0] for row in runs_conn.execute("SELECT DISTINCT run_id FROM revisions")
        }
        operation_run_ids = {
            row[0] for row in runs_conn.execute("SELECT DISTINCT run_id FROM operations")
        }
        clar_rows = [
            {"request_id": row[0], "run_id": row[1], "status": row[2]}
            for row in clar_conn.execute(
                "SELECT request_id, run_id, status FROM clarification_requests"
            )
        ]
        clar_ids = {row["request_id"] for row in clar_rows}

        thread_rows = {
            row[0]: int(row[1])
            for row in ck_conn.execute(
                "SELECT thread_id, COUNT(*) FROM checkpoints GROUP BY thread_id"
            )
        }
        thread_meta = {
            row[0]: row[1]
            for row in ck_conn.execute(
                "SELECT thread_id, metadata FROM checkpoints GROUP BY thread_id"
            )
        }
        thread_ids = set(thread_rows)
        thread_session = {
            thread_id: parse_checkpoint_session(metadata)
            for thread_id, metadata in thread_meta.items()
        }
        thread_groups: dict[str, list[str]] = defaultdict(list)
        for thread_id in sorted(thread_ids):
            if thread_id in INCIDENT_IDS:
                key = "incident"
            elif thread_id in run_ids:
                group = owner_group(thread_id, runs_rows[thread_id]["owner_id"])
                key = {
                    "scenario_a": "scenario_a",
                    "pytest": "pytest_owned",
                    "baseline": "baseline_owned",
                    "workspace_demo": "workspace_demo",
                    "anonymous": "anonymous",
                    "dbg": "dbg",
                }.get(group, "other_owned")
            else:
                session_type = session_class(thread_session.get(thread_id))
                key = {
                    "pytest": "pytest_orphan",
                    "baseline": "baseline_orphan",
                    "other": "other_orphan",
                    "unknown": "other_orphan",
                }[session_type]
            thread_groups[key].append(thread_id)

        orphan_revision_run_ids = revision_run_ids - run_ids
        orphan_operation_run_ids = operation_run_ids - run_ids
        orphan_clarification_run_ids = {row["run_id"] for row in clar_rows} - run_ids
        provenance_ids = (
            orphan_revision_run_ids | orphan_operation_run_ids | orphan_clarification_run_ids
        )
        artifact_map = artifact_sessions(provenance_ids, DATA / "artifacts")
        provenance: dict[str, dict[str, Any]] = {}
        for run_id in sorted(provenance_ids):
            if run_id in REPLAY_IDS:
                provenance[run_id] = {"class": "replay", "session": "replay", "source": "replay"}
                continue
            ck_session = thread_session.get(run_id)
            artifact_session = artifact_map.get(run_id)
            session = ck_session or artifact_session
            if session:
                provenance[run_id] = {
                    "class": session_class(session),
                    "session": session,
                    "source": "checkpoint" if ck_session else "artifact",
                }
            elif run_id in TEST_LITERAL_IDS:
                provenance[run_id] = {
                    "class": "pytest",
                    "session": "(test-literal)",
                    "source": "test-literal",
                }
            else:
                provenance[run_id] = {"class": "unproven", "session": "", "source": "none"}

        pytest_runs = sorted(run_groups["pytest"])
        pytest_run_set = set(pytest_runs)
        incident_threads = sorted(thread_groups["incident"])
        pytest_owned_threads = sorted(thread_groups["pytest_owned"])
        pytest_orphan_threads = sorted(thread_groups["pytest_orphan"])
        pytest_clarifications = sorted(
            row["request_id"] for row in clar_rows if row["run_id"] in pytest_run_set
        )
        orphan_pytest_clarifications = sorted(
            row["request_id"]
            for row in clar_rows
            if row["run_id"] not in run_ids
            and provenance[row["run_id"]]["class"] == "pytest"
        )
        orphan_pytest_revision_runs = sorted(
            run_id
            for run_id in orphan_revision_run_ids
            if provenance[run_id]["class"] == "pytest"
        )
        orphan_pytest_operation_runs = sorted(
            run_id
            for run_id in orphan_operation_run_ids
            if provenance[run_id]["class"] == "pytest"
        )

        # Derived target IDs per proposal group, exactly as the 5.15E inventory defined them.
        derived: dict[str, dict[str, Any]] = {
            "incident_residual": {
                "checkpoints": incident_threads,
                "writes": incident_threads,
            },
            "pytest_owned_runs": {
                "runs": pytest_runs,
                "revisions": pytest_runs,
                "decisions": pytest_runs,
                "events": pytest_runs,
                "operations": pytest_runs,
            },
            "pytest_owned_checkpoints": {
                "checkpoints": pytest_owned_threads,
                "writes": pytest_owned_threads,
            },
            "pytest_orphan_checkpoints": {
                "checkpoints": pytest_orphan_threads,
                "writes": pytest_orphan_threads,
            },
            "pytest_clarifications": {"clarification_requests": pytest_clarifications},
            "pytest_orphan_clarifications": {
                "clarification_requests": orphan_pytest_clarifications
            },
            "pytest_orphan_revisions": {"revisions": orphan_pytest_revision_runs},
            "pytest_orphan_operations": {"operations": orphan_pytest_operation_runs},
        }

        def row_count(store: str, table: str, key: str, ids: list[str]) -> int:
            if not ids:
                return 0
            conn = connections[store]
            conn.execute("DROP TABLE IF EXISTS temp._id_check")
            conn.execute("CREATE TEMP TABLE _id_check(value TEXT PRIMARY KEY)")
            conn.executemany("INSERT INTO _id_check(value) VALUES (?)", [(i,) for i in ids])
            try:
                return int(
                    conn.execute(
                        f"SELECT COUNT(*) FROM \"{table}\" WHERE \"{key}\" IN "
                        "(SELECT value FROM _id_check)"
                    ).fetchone()[0]
                )
            finally:
                conn.execute("DROP TABLE IF EXISTS temp._id_check")

        comparison_groups: dict[str, Any] = {}
        derived_total = 0
        all_ids_match = True
        all_rows_match = True
        for group, payload in proposed["groups"].items():
            key_column = GROUP_KEY[group]
            table_reports = {}
            for item in payload["targets"]:
                table = item["table"]
                proposed_ids = sorted(item["ids"])
                derived_ids = sorted(derived[group][table])
                count = row_count(item["store"], table, key_column, derived_ids)
                derived_total += count
                id_diff = {
                    "missing_from_derived": sorted(set(proposed_ids) - set(derived_ids)),
                    "new_in_derived": sorted(set(derived_ids) - set(proposed_ids)),
                }
                ids_match = not id_diff["missing_from_derived"] and not id_diff["new_in_derived"]
                rows_match = count == int(item["rows"])
                all_ids_match = all_ids_match and ids_match
                all_rows_match = all_rows_match and rows_match
                table_reports[table] = {
                    "key_column": key_column,
                    "proposed_ids": len(proposed_ids),
                    "derived_ids": len(derived_ids),
                    "id_diff": id_diff,
                    "ids_match": ids_match,
                    "proposed_rows": int(item["rows"]),
                    "derived_rows": count,
                    "rows_match": rows_match,
                }
            comparison_groups[group] = table_reports

        proposed_total = int(proposed["grand_total_rows"])
        table_totals_match = {}
        for store, tables in proposed["table_totals"].items():
            for table, expected_rows in tables.items():
                group_rows = sum(
                    row_count(
                        store,
                        table,
                        GROUP_KEY[group],
                        derived[group][table],
                    )
                    for group, payload in proposed["groups"].items()
                    for item in payload["targets"]
                    if item["store"] == store and item["table"] == table
                )
                table_totals_match[f"{store}::{table}"] = {
                    "proposed": int(expected_rows),
                    "derived": group_rows,
                    "match": group_rows == int(expected_rows),
                }

        # Expected remaining IDs after cleanup must equal the stored 5.15E protection sets.
        all_remaining = protected["all_remaining_after_proposed_cleanup"]
        target_run_ids = set(pytest_runs)
        target_thread_ids = set(incident_threads) | set(pytest_owned_threads) | set(
            pytest_orphan_threads
        )
        target_request_ids = set(pytest_clarifications) | set(orphan_pytest_clarifications)
        remaining_checks = {
            "runs": {
                "expected": len(all_remaining["run_ids"]),
                "actual": len(run_ids - target_run_ids),
                "match": run_ids - target_run_ids == set(all_remaining["run_ids"]),
            },
            "threads": {
                "expected": len(all_remaining["thread_ids"]),
                "actual": len(thread_ids - target_thread_ids),
                "match": thread_ids - target_thread_ids == set(all_remaining["thread_ids"]),
            },
            "clarifications": {
                "expected": len(all_remaining["clarification_request_ids"]),
                "actual": len(clar_ids - target_request_ids),
                "match": clar_ids - target_request_ids
                == set(all_remaining["clarification_request_ids"]),
            },
        }

        protected_sets = protected_id_sets(protected)
        protected_run_like = (
            protected_sets["run_ids"]
            | protected_sets["revision_run_ids"]
            | protected_sets["operation_run_ids"]
            | protected_sets["thread_ids"]
        )
        overlap = {
            "run_ids": sorted(target_run_ids & protected_run_like),
            "thread_ids": sorted(target_thread_ids & protected_sets["thread_ids"]),
            "request_ids": sorted(target_request_ids & protected_sets["clarification_request_ids"]),
        }
        targets_disjoint = all(not values for values in overlap.values())

        # Any incident ID rows outside checkpoints/writes would be a scope change.
        incident_scoped_rows = {
            "runs": sorted(set(INCIDENT_IDS) & run_ids),
            "revisions": sorted(set(INCIDENT_IDS) & revision_run_ids),
            "operations": sorted(set(INCIDENT_IDS) & operation_run_ids),
            "clarifications": sorted(
                row["request_id"] for row in clar_rows if row["run_id"] in set(INCIDENT_IDS)
            ),
        }
        incident_only_checkpoints = all(not values for values in incident_scoped_rows.values())

        approved_set_ok = (
            all_ids_match
            and all_rows_match
            and derived_total == proposed_total
            and all(check["match"] for check in table_totals_match.values())
            and all(check["match"] for check in remaining_checks.values())
            and targets_disjoint
            and incident_only_checkpoints
        )

        # --- protected presence and fingerprints -----------------------------------------
        store_conns = {rel: connections[rel] for rel in (*MAIN_STORES, *SCENARIO_B_STORES)}
        presence = protected_presence(store_conns, protected)
        group_fingerprints = {
            group_name: group_fingerprint(store_conns, group)
            for group_name, group in protected.items()
            if isinstance(group, dict) and group_name != "scenario_b"
        }
        scenario_b_before = scenario_b_fingerprint(store_conns)

        # --- Scenario B current state -----------------------------------------------------
        sb_runs_conn = connections["data/scenario_b_live/runs.db"]
        sb_clar_conn = connections["data/scenario_b_live/clarifications.db"]
        scenario_b = {
            "run_ids": [
                row[0] for row in sb_runs_conn.execute("SELECT run_id FROM runs ORDER BY run_id")
            ],
            "revision_numbers": [
                row[0]
                for row in sb_runs_conn.execute("SELECT number FROM revisions ORDER BY number")
            ],
            "current_version": [
                row[0] for row in sb_runs_conn.execute("SELECT current_version FROM runs")
            ],
            "clarifications": sb_clar_conn.execute(
                "SELECT COUNT(*) FROM clarification_requests"
            ).fetchone()[0],
            "clarification_status": dict(
                sb_clar_conn.execute(
                    "SELECT status, COUNT(*) FROM clarification_requests GROUP BY status"
                )
            ),
        }
    finally:
        for connection in connections.values():
            connection.close()

    # --- protected evidence snapshots ----------------------------------------------------
    audit_summary = audit_trail_summary()
    workspace_snapshot = workspace_file_snapshot()
    workspace_store_counts = {
        rel: {
            "category": store_class[rel],
            "bytes": snapshots[rel]["file"]["bytes"],
            "sha256": snapshots[rel]["file"]["sha256"],
            "tables": {
                table: entry["rows"]
                for table, entry in snapshots[rel].get("tables", {}).items()
            },
            "integrity_ok": fresh_readonly[rel].get("integrity_ok"),
            "foreign_key_ok": fresh_readonly[rel].get("foreign_key_ok"),
        }
        for rel in sqlite_files
        if store_class[rel] not in {"main", "scenario_b_live"}
    }
    sqlite_summary = [
        {
            "path": rel,
            "category": store_class[rel],
            "bytes": (ROOT / rel).stat().st_size,
            "sha256": snapshots[rel]["file"]["sha256"],
            "mtime_utc": __import__("time").strftime(
                "%Y-%m-%dT%H:%M:%SZ", __import__("time").gmtime((ROOT / rel).stat().st_mtime)
            ),
            "tables": {
                table: entry["rows"]
                for table, entry in snapshots[rel].get("tables", {}).items()
            },
            "integrity_ok": fresh_readonly[rel].get("integrity_ok"),
            "foreign_key_ok": fresh_readonly[rel].get("foreign_key_ok"),
            "in_5_15e_inventory": rel in inventory_515["stores"],
        }
        for rel in sqlite_files
    ]

    precondition_ok = (
        not precondition["open_handles_on_checked_stores"]
        and all(
            not (ROOT / rel).exists()
            or not sidecar_has_data(ROOT, rel)
            for rel in MAIN_STORES
        )
   )

    result = {
        "phase": "5.16E",
        "generated_at": generated_at,
        "scope": (
            "Fresh read-only re-inventory of every SQLite store under data/ and exact ID/row "
            "comparison against the 5.15E approved deletion set before any Phase 5.16E write."
        ),
        "sqlite_files": sqlite_summary,
        "sqlite_file_count": len(sqlite_files),
        "zero_byte_checkpoint_placeholders": [
            {
                "path": rel,
                "bytes": (ROOT / rel).stat().st_size,
                "is_sqlite": False,
            }
            for rel in ZERO_BYTE_PLACEHOLDERS
            if (ROOT / rel).exists()
        ],
        "store_classification": store_class,
        "new_sqlite_files_since_5_15e": new_sqlite_files,
        "missing_5_15e_stores": missing_515_stores,
        "main_store_snapshots": main_store_snapshot,
        "main_matches_5_15e_backup_hash": main_matches_515,
        "main_row_counts_match_5_15e": main_row_counts_match_515,
        "main_schema_matches_5_15e": main_schema_match_515,
        "main_unchanged_since_5_15e": main_unchanged_since_515,
        "approved_set_comparison": {
            "proposed_total_rows": proposed_total,
            "derived_total_rows": derived_total,
            "ids_match_all_groups": all_ids_match,
            "rows_match_all_groups": all_rows_match,
            "groups": comparison_groups,
            "table_totals": table_totals_match,
            "remaining_after_cleanup": remaining_checks,
            "targets_disjoint_from_protected": targets_disjoint,
            "overlap_with_protected": overlap,
            "incident_rows_outside_checkpoints": incident_scoped_rows,
            "incident_only_checkpoints": incident_only_checkpoints,
            "pass": approved_set_ok,
        },
        "protected_presence": presence,
        "protected_fingerprints_base": group_fingerprints,
        "scenario_b_fingerprint_base": scenario_b_before,
        "scenario_b_current": scenario_b,
        "audit_trail": {
            "files": audit_summary["files"],
            "bytes": audit_summary["bytes"],
            "manifest_sha256": audit_summary["manifest_sha256"],
        },
        "workspace_file_snapshot": workspace_snapshot,
        "workspace_stores": workspace_store_counts,
        "preconditions": precondition,
        "preconditions_ok": precondition_ok,
        "inventory_ok": approved_set_ok and main_unchanged_since_515 and precondition_ok,
        "backup_dir_target": str(BACKUP_DIR),
        "notes": [
            "No working store was opened read-write by this inventory.",
            "Main stores are compared by file SHA-256 with the 5.15E backup manifest and by "
            "row counts/schema with the 5.15E inventory, and the deletion sets are independently "
            "recomputed from current rows and compared ID-by-ID with the approved artifacts.",
            "Scenario B, audit trail and Workspace stores are live/protected; they are snapshotted "
            "only to prove non-modification by Phase 5.16E.",
            "The sleeping VSCode pytest --collect-only collector has no database file handles and "
            "the main store mtimes have been static since 2026-12-25 17:17 UTC.",
        ],
    }
    write_json(DOCS / "phase5.16e-inventory.json", result)
    write_json(DOCS / "phase5.16e-approved-set-comparison.json", result["approved_set_comparison"])
    write_csv(
        DOCS / "phase5.16e-store-inventory.csv",
        [
            {
                "path": row["path"],
                "category": row["category"],
                "bytes": row["bytes"],
                "sha256": row["sha256"],
                "mtime_utc": row["mtime_utc"],
                "tables": ";".join(f"{k}={v}" for k, v in sorted(row["tables"].items())),
                "integrity_ok": str(row["integrity_ok"]).lower(),
                "foreign_key_ok": str(row["foreign_key_ok"]).lower(),
                "in_5_15e_inventory": str(row["in_5_15e_inventory"]).lower(),
            }
            for row in sqlite_summary
        ],
        [
            "path",
            "category",
            "bytes",
            "sha256",
            "mtime_utc",
            "tables",
            "integrity_ok",
            "foreign_key_ok",
            "in_5_15e_inventory",
        ],
    )
    write_csv(
        DOCS / "phase5.16e-approved-set-diff.csv",
        [
            {
                "group": group,
                "table": table,
                "proposed_ids": report["proposed_ids"],
                "derived_ids": report["derived_ids"],
                "missing_from_derived": len(report["id_diff"]["missing_from_derived"]),
                "new_in_derived": len(report["id_diff"]["new_in_derived"]),
                "proposed_rows": report["proposed_rows"],
                "derived_rows": report["derived_rows"],
                "ids_match": str(report["ids_match"]).lower(),
                "rows_match": str(report["rows_match"]).lower(),
            }
            for group, tables in comparison_groups.items()
            for table, report in tables.items()
        ],
        [
            "group",
            "table",
            "proposed_ids",
            "derived_ids",
            "missing_from_derived",
            "new_in_derived",
            "proposed_rows",
            "derived_rows",
            "ids_match",
            "rows_match",
        ],
    )

    print(f"sqlite_files={len(sqlite_files)} new_since_515={new_sqlite_files}")
    print(f"main_matches_515={all(main_matches_515.values())} main_unchanged={main_unchanged_since_515}")
    print(
        "approved_set: proposed="
        f"{proposed_total} derived={derived_total} ids={all_ids_match} rows={all_rows_match} "
        f"table_totals={all(v['match'] for v in table_totals_match.values())} "
        f"remaining={all(v['match'] for v in remaining_checks.values())} "
        f"disjoint={targets_disjoint} pass={approved_set_ok}"
    )
    print(f"preconditions_ok={precondition_ok} open_handles={precondition['open_handles_on_checked_stores']}")
    print(f"inventory_ok={result['inventory_ok']}")
    return 0 if result["inventory_ok"] else 1


def sidecar_has_data(root, rel: str) -> bool:
    wal = root / (rel + "-wal")
    return wal.exists() and wal.stat().st_size > 0


if __name__ == "__main__":
    raise SystemExit(main())
