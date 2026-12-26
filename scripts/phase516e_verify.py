#!/usr/bin/env python3
"""Independent read-only post-cleanup verification for Phase 5.16E.

Re-opens the cleaned stores read-only (mode=ro&immutable=1), checks final table counts/hashes,
no target rows, integrity/foreign keys, protected IDs/fingerprints, Scenario A/B and Workspace/
audit-trail hashes, and remaining orphans against the fresh 5.16E evidence.
"""

from __future__ import annotations

from typing import Any

from phase515e_dryrun import (
    CLARIFICATION_STORE,
    RUNS_STORE,
    count_for_ids,
    group_fingerprint,
    protected_presence,
    scenario_b_fingerprint,
    target_plan,
)
from phase516e_common import (
    AFFECTED_STORES,
    DOCS,
    MAIN_STORES,
    ROOT,
    SCENARIO_B_STORES,
    UNTOUCHED_MAIN_STORES,
    audit_trail_summary,
    discover_sqlite_stores,
    read_json,
    refresh_readonly,
    ro_connect,
    sha256_file,
    table_hash,
    table_names,
    utc_now,
    workspace_file_snapshot,
    write_json,
)
from phase516e_dryrun import compute_orphan_composition

CHECKPOINT_STORE = "data/checkpoints.db"


def row_counts(conn) -> dict[str, int]:
    return {
        table: int(conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])
        for table in table_names(conn)
    }


def main() -> int:
    proposed = read_json(DOCS / "phase5.15e-proposed-deletions.json")
    protected = read_json(DOCS / "phase5.15e-protected-ids.json")
    inventory = read_json(DOCS / "phase5.16e-inventory.json")
    dryrun = read_json(DOCS / "phase5.16e-dryrun-result.json")
    cleanup = read_json(DOCS / "phase5.16e-cleanup-result.json")
    before = read_json(DOCS / "phase5.16e-snapshots-before.json")
    after_snapshot = read_json(DOCS / "phase5.16e-snapshots-after.json")
    backup = read_json(DOCS / "phase5.16e-backup-manifest.json")

    current_sqlite = discover_sqlite_stores()
    current_main_files = {rel: sha256_file(ROOT / rel) for rel in MAIN_STORES}
    current_sb_files = {rel: sha256_file(ROOT / rel) for rel in SCENARIO_B_STORES}
    current_workspace = workspace_file_snapshot()
    current_audit = audit_trail_summary()

    file_checks = {
        "main_files_match_cleanup_after": {
            rel: current_main_files[rel] == after_snapshot["main_file_sha256"][rel]
            for rel in MAIN_STORES
        },
        "affected_main_files_changed_from_before": {
            rel: current_main_files[rel] != before["main_file_sha256"][rel]
            for rel in AFFECTED_STORES
        },
        "untouched_main_files_unchanged": {
            rel: current_main_files[rel] == before["untouched_main_files"][rel]
            for rel in UNTOUCHED_MAIN_STORES
        },
        "scenario_b_files_unchanged": current_sb_files == before["scenario_b_files"],
        "workspace_files_unchanged": {
            rel: {"bytes": entry["bytes"], "sha256": entry["sha256"]}
            for rel, entry in current_workspace.items()
        }
        == before["workspace_files"],
        "audit_trail_unchanged": current_audit["manifest_sha256"]
        == before["audit_trail"]["manifest_sha256"],
        "sqlite_file_set_unchanged": sorted(current_sqlite)
        == sorted(
            r["path"] for r in inventory["sqlite_files"]
        ),
        "cleanup_used_no_vacuum": bool(
            cleanup.get("no_vacuum")
            and cleanup.get("no_reindex")
            and cleanup.get("no_analyze")
            and cleanup.get("no_rebuild")
        ),
        "main_file_sizes_unchanged": {
            rel: (ROOT / rel).stat().st_size == before["main_file_sizes"][rel]
            for rel in MAIN_STORES
        },
        "artifact_directories_unchanged": len(
            list((ROOT / "data" / "artifacts").iterdir())
        )
        == before["artifact_directories"],
    }

    connections = {rel: ro_connect(ROOT / rel) for rel in (*MAIN_STORES, *SCENARIO_B_STORES)}
    try:
        after_counts = {rel: row_counts(connections[rel]) for rel in MAIN_STORES}
        readonly = {rel: refresh_readonly(ROOT / rel) for rel in MAIN_STORES}
        target_info, _ = target_plan(proposed)
        target_remaining = {}
        for (store, table), info in target_info.items():
            target_remaining[f"{store}::{table}"] = count_for_ids(
                connections[store], table, info["key"], info["ids"]
            )
        affected_hash_checks = {}
        for rel in AFFECTED_STORES:
            for table in table_names(connections[rel]):
                rows, digest = table_hash(connections[rel], table)
                expected = dryrun["remaining_hashes"][f"{rel}::{table}"]
                affected_hash_checks[f"{rel}::{table}"] = {
                    "rows": rows,
                    "logical_sha256": digest,
                    "expected": expected,
                    "match": rows == expected["rows"]
                    and digest == expected["logical_sha256"],
                }
        protected_now_presence = protected_presence(connections, protected)
        protected_now_fingerprints = {
            group_name: group_fingerprint(connections, group)
            for group_name, group in protected.items()
            if isinstance(group, dict) and group_name != "scenario_b"
        }
        sb_now = scenario_b_fingerprint(connections)
        scenario_a = protected["scenario_a"]
        scenario_a_now = {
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
            .execute("SELECT COUNT(*) FROM revisions WHERE run_id NOT IN (SELECT run_id FROM runs)")
            .fetchone()[0]
        )
        orphan_operation_rows = int(
            connections[RUNS_STORE]
            .execute("SELECT COUNT(*) FROM operations WHERE run_id NOT IN (SELECT run_id FROM runs)")
            .fetchone()[0]
        )
        orphan_decision_rows = int(
            connections[RUNS_STORE]
            .execute("SELECT COUNT(*) FROM decisions WHERE run_id NOT IN (SELECT run_id FROM runs)")
            .fetchone()[0]
        )
        orphan_event_rows = int(
            connections[RUNS_STORE]
            .execute("SELECT COUNT(*) FROM events WHERE run_id NOT IN (SELECT run_id FROM runs)")
            .fetchone()[0]
        )
        connections[CLARIFICATION_STORE].execute("DROP TABLE IF EXISTS temp._verify_runs")
        connections[CLARIFICATION_STORE].execute(
            "CREATE TEMP TABLE _verify_runs(value TEXT PRIMARY KEY)"
        )
        connections[CLARIFICATION_STORE].executemany(
            "INSERT OR IGNORE INTO _verify_runs(value) VALUES (?)",
            ((run_id,) for run_id in runs_ids),
        )
        orphan_clarification_rows = int(
            connections[CLARIFICATION_STORE]
            .execute(
                "SELECT COUNT(*) FROM clarification_requests WHERE run_id NOT IN "
                "(SELECT value FROM _verify_runs)"
            )
            .fetchone()[0]
        )
        connections[CLARIFICATION_STORE].execute("DROP TABLE IF EXISTS temp._verify_runs")
        composition = compute_orphan_composition(
            connections, protected, orphan_thread_ids, orphan_clarification_rows
        )
        remaining_spec = protected["all_remaining_after_proposed_cleanup"]
        remaining_ids = {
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

    expected_counts = {
        "data/runs.db": {"decisions": 0, "events": 0, "operations": 21894, "revisions": 163, "runs": 242},
        "data/checkpoints.db": {"checkpoints": 2863, "writes": 26777},
        "data/clarifications.db": {"clarification_requests": 19},
        "data/review_workflow.db": {"approvals": 3, "correction_resolutions": 25, "review_decisions": 25},
        "data/provisioning.db": {"provisioning_confirmations": 3},
        "data/review_decisions.db": {"correction_resolutions": 0, "review_decisions": 0},
    }
    count_checks = {
        f"{rel}::{table}": {
            "actual": after_counts[rel][table],
            "expected": expected,
            "match": after_counts[rel][table] == expected,
        }
        for rel, tables in expected_counts.items()
        for table, expected in tables.items()
    }
    orphan_checks = {
        "revisions": {"actual": orphan_revision_rows, "expected": 2},
        "operations": {"actual": orphan_operation_rows, "expected": 15257},
        "decisions": {"actual": orphan_decision_rows, "expected": 0},
        "events": {"actual": orphan_event_rows, "expected": 0},
        "clarification_requests": {"actual": orphan_clarification_rows, "expected": 10},
        "checkpoint_threads": {"actual": len(orphan_thread_ids), "expected": 90},
        "checkpoints": {"actual": orphan_thread_cps, "expected": 791},
        "writes": {"actual": orphan_thread_writes, "expected": 7224},
    }
    orphan_checks_ok = all(
        check["actual"] == check["expected"] for check in orphan_checks.values()
    ) and (
        composition["orphan_operations"]["baseline_orphan_rows"] == 14477
        and composition["orphan_operations"]["demo_benchmark_rows"] == 775
        and composition["orphan_operations"]["unproven_rows"] == 5
        and composition["orphan_operations"]["other_rows"] == 0
        and composition["orphan_threads"]["baseline_threads"] == 87
        and composition["orphan_threads"]["other_threads"] == 3
        and composition["orphan_threads"]["baseline_checkpoints"] == 764
        and composition["orphan_threads"]["other_checkpoints"] == 27
        and composition["orphan_threads"]["baseline_writes"] == 6971
        and composition["orphan_threads"]["other_writes"] == 253
        and composition["orphan_revisions"]["total_rows"] == 2
        and composition["orphan_clarifications"]["total_rows"] == 10
    )

    checks = {
        "files": file_checks,
        "target_remaining_zero": all(value == 0 for value in target_remaining.values()),
        "counts_match_expected": all(check["match"] for check in count_checks.values()),
        "affected_hashes_match_dryrun_remaining": all(
            check["match"] for check in affected_hash_checks.values()
        ),
        "integrity_all_ok": all(item["integrity_ok"] for item in readonly.values()),
        "foreign_keys_all_clean": all(item["foreign_key_ok"] for item in readonly.values()),
        "protected_presence_now": all(
            check["ok"] for check in protected_now_presence.values()
        ),
        "protected_presence_unchanged_from_before": protected_now_presence
        == before["protected_presence"],
        "protected_fingerprints_unchanged_from_before": protected_now_fingerprints
        == before["protected_fingerprints"],
        "scenario_a_revisions_answers_unchanged": scenario_a_now
        == before["scenario_a_extra"]
        and scenario_a_now["revision_numbers"]
        == protected["scenario_a"]["revision_numbers"]
        and scenario_a_now["clarification_request_ids"]
        == protected["scenario_a"]["clarification_request_ids"],
        "scenario_b_fingerprint_unchanged": sb_now == before["scenario_b_fingerprint"],
        "remaining_ids_exact": all(check["match"] for check in remaining_ids.values()),
        "orphans_match_expected_residuals": orphan_checks_ok,
        "cleanup_result_pass": bool(cleanup.get("pass")),
        "deleted_total_764806": cleanup.get("deleted_total") == 764806,
        "dryrun_actual_equal": cleanup.get("dryrun_vs_actual", {}).get("match") is True,
    }
    # Scenario B current state, for the report.
    sb_conn = ro_connect(ROOT / "data/scenario_b_live/runs.db")
    try:
        sb_state = {
            "runs": sb_conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0],
            "revisions": [
                row[0] for row in sb_conn.execute("SELECT number FROM revisions ORDER BY number")
            ],
            "current_version": [
                row[0] for row in sb_conn.execute("SELECT current_version FROM runs")
            ],
        }
    finally:
        sb_conn.close()
    sb_clar = ro_connect(ROOT / "data/scenario_b_live/clarifications.db")
    try:
        sb_state["clarifications"] = sb_clar.execute(
            "SELECT COUNT(*) FROM clarification_requests"
        ).fetchone()[0]
        sb_state["clarification_status"] = dict(
            sb_clar.execute(
                "SELECT status, COUNT(*) FROM clarification_requests GROUP BY status"
            )
        )
    finally:
        sb_clar.close()

    def all_true(value: Any) -> bool:
        if isinstance(value, dict):
            return all(all_true(item) for item in value.values())
        if isinstance(value, (list, tuple)):
            return all(all_true(item) for item in value)
        return bool(value)

    passed = all_true(checks)
    result = {
        "phase": "5.16E",
        "verified_at": utc_now(),
        "pass": passed,
        "checks": checks,
        "final_counts": after_counts,
        "count_checks": count_checks,
        "affected_hash_checks": affected_hash_checks,
        "integrity": {
            rel: {
                "integrity_check": readonly[rel]["integrity_check"],
                "foreign_key_rows": len(readonly[rel]["foreign_key_rows"]),
            }
            for rel in MAIN_STORES
        },
        "protected_presence": protected_now_presence,
        "protected_fingerprints": protected_now_fingerprints,
        "scenario_a": scenario_a_now,
        "scenario_b": sb_state,
        "remaining_orphans": orphan_checks,
        "remaining_orphan_composition": composition,
        "remaining_ids": remaining_ids,
        "current_main_file_sha256": current_main_files,
        "current_scenario_b_file_sha256": current_sb_files,
        "audit_trail": {
            "files": current_audit["files"],
            "bytes": current_audit["bytes"],
            "manifest_sha256": current_audit["manifest_sha256"],
        },
        "workspace_file_count": len(current_workspace),
        "sqlite_file_count": len(current_sqlite),
        "artifact_directories": len(list((ROOT / "data" / "artifacts").iterdir())),
        "backup_restore_verification_all_ok": backup["restore_verification"]["all_ok"],
        "note": (
            "Independent read-only verification after the actual cleanup; it did not modify "
            "any working store."
        ),
    }
    write_json(DOCS / "phase5.16e-post-cleanup-verification.json", result)
    print(f"verification pass={passed}")
    for name, check in checks.items():
        if isinstance(check, dict):
            if not all(check.values()) and name != "files":
                print(f"  FAIL {name}: {check}")
            if name == "files":
                for sub, value in check.items():
                    if (isinstance(value, dict) and not all(value.values())) or (not isinstance(value, dict) and not value):
                        print(f"  FAIL files.{sub}: {value}")
        elif not check:
            print(f"  FAIL {name}")
    print(
        "final_counts="
        f"{ {rel: after_counts[rel] for rel in MAIN_STORES} }"
    )
    print(f"integrity={ {rel: readonly[rel]['integrity_check'] for rel in MAIN_STORES} }")
    print(f"target_remaining={target_remaining}")
    print(f"orphans={orphan_checks}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
