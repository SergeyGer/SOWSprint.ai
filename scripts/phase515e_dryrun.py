#!/usr/bin/env python3
"""Phase 5.15E dry-run cleanup on isolated copies under /tmp/phase515e-dryrun.

The script copies the eight working SQLite stores, deletes exactly the proposed rows from the
copies only, checks integrity/foreign keys/logical closure, and verifies protected records before
and after.  It never opens a working store read-write and never touches data/.
"""

from __future__ import annotations

import shutil
import sqlite3
from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from phase515e_common import (
    BACKUP_NAMES,
    DOCS,
    DRYRUN_DIR,
    ROOT,
    STORES,
    audit_trail_manifest,
    ensure_wal_empty,
    quote_ident,
    read_json,
    sha256_file,
    table_hash,
    table_names,
    utc_now,
    write_csv,
    write_json,
    zero_fill_manifest,
)

RUN_TABLES = ("runs", "revisions", "decisions", "events", "operations")
CHECKPOINT_TABLES = ("checkpoints", "writes")
AFFECTED_STORES = ("data/runs.db", "data/checkpoints.db", "data/clarifications.db")
MAIN_STORES = (
    "data/runs.db",
    "data/checkpoints.db",
    "data/clarifications.db",
    "data/review_workflow.db",
    "data/provisioning.db",
    "data/review_decisions.db",
)
SCENARIO_B_STORES = ("data/scenario_b_live/runs.db", "data/scenario_b_live/clarifications.db")
DELETION_ORDER = {
    "data/runs.db": ("operations", "events", "decisions", "revisions", "runs"),
    "data/checkpoints.db": ("writes", "checkpoints"),
    "data/clarifications.db": ("clarification_requests",),
}
RUNS_STORE = "data/runs.db"
CHECKPOINT_STORE = "data/checkpoints.db"
CLARIFICATION_STORE = "data/clarifications.db"


def connect_copy(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(str(path))
    connection.isolation_level = None
    return connection


@contextmanager
def temp_ids(connection: sqlite3.Connection, ids: set[str] | list[str]):
    connection.execute("DROP TABLE IF EXISTS temp._phase515e_ids")
    connection.execute("CREATE TEMP TABLE _phase515e_ids(value TEXT PRIMARY KEY)")
    connection.executemany(
        "INSERT OR IGNORE INTO _phase515e_ids(value) VALUES (?)",
        ((str(item),) for item in sorted(ids)),
    )
    try:
        yield
    finally:
        connection.execute("DROP TABLE IF EXISTS temp._phase515e_ids")


def count_for_ids(
    connection: sqlite3.Connection, table: str, key: str, ids: set[str] | list[str]
) -> int:
    if not ids:
        return 0
    with temp_ids(connection, ids):
        return int(
            connection.execute(
                f"SELECT COUNT(*) FROM {quote_ident(table)} "
                "WHERE " + quote_ident(key) + " IN (SELECT value FROM _phase515e_ids)"
            ).fetchone()[0]
        )


def fingerprint(
    connection: sqlite3.Connection, table: str, key: str, ids: set[str] | list[str]
) -> dict[str, Any]:
    if not ids:
        return {"rows": 0, "logical_sha256": table_hash(connection, table, where="0")[1]}
    with temp_ids(connection, ids):
        rows, digest = table_hash(
            connection,
            table,
            where=f"{quote_ident(key)} IN (SELECT value FROM _phase515e_ids)",
        )
    return {"rows": rows, "logical_sha256": digest}


def remaining_fingerprint(
    connection: sqlite3.Connection, table: str, key: str, ids: set[str]
) -> dict[str, Any]:
    if not ids:
        rows, digest = table_hash(connection, table)
        return {"rows": rows, "logical_sha256": digest}
    with temp_ids(connection, ids):
        rows, digest = table_hash(
            connection,
            table,
            where=f"{quote_ident(key)} NOT IN (SELECT value FROM _phase515e_ids)",
        )
    return {"rows": rows, "logical_sha256": digest}


def target_plan(proposed: dict[str, Any]) -> tuple[dict[tuple[str, str], dict[str, Any]], dict[str, set[str]]]:
    by_table: dict[tuple[str, str], dict[str, Any]] = {}
    target_ids: dict[str, set[str]] = {"run_id": set(), "thread_id": set(), "request_id": set()}
    for group, payload in proposed["groups"].items():
        for item in payload["targets"]:
            key = (item["store"], item["table"])
            entry = by_table.setdefault(
                key,
                {"key": item["key_column"], "ids": set(), "groups": []},
            )
            if entry["key"] != item["key_column"]:
                raise RuntimeError(f"inconsistent key columns for {key}")
            entry["ids"].update(item["ids"])
            entry["groups"].append((group, item["rows"], item["ids"]))
            target_ids[item["key_column"]].update(item["ids"])
    return by_table, target_ids


def protected_id_sets(protected: dict[str, Any]) -> dict[str, set[str]]:
    sets: dict[str, set[str]] = {
        "run_ids": set(),
        "revision_run_ids": set(),
        "operation_run_ids": set(),
        "thread_ids": set(),
        "clarification_request_ids": set(),
    }
    for group in protected.values():
        if not isinstance(group, dict):
            continue
        for key in sets:
            sets[key].update(group.get(key, []))
    return sets


def protected_presence(conns: dict[str, sqlite3.Connection], protected: dict[str, Any]) -> dict[str, Any]:
    run_ids = {row[0] for row in conns[RUNS_STORE].execute("SELECT run_id FROM runs")}
    revision_run_ids = {row[0] for row in conns[RUNS_STORE].execute("SELECT run_id FROM revisions")}
    operation_run_ids = {
        row[0] for row in conns[RUNS_STORE].execute("SELECT run_id FROM operations")
    }
    thread_ids = {
        row[0] for row in conns[CHECKPOINT_STORE].execute("SELECT thread_id FROM checkpoints")
    }
    clarification_ids = {
        row[0]
        for row in conns[CLARIFICATION_STORE].execute(
            "SELECT request_id FROM clarification_requests"
        )
    }
    approval_review_ids = {
        row[0] for row in conns["data/review_workflow.db"].execute("SELECT review_id FROM approvals")
    }
    decision_review_ids = {
        row[0]
        for row in conns["data/review_workflow.db"].execute(
            "SELECT review_id FROM review_decisions"
        )
    }
    resolution_review_ids = {
        row[0]
        for row in conns["data/review_workflow.db"].execute(
            "SELECT review_id FROM correction_resolutions"
        )
    }
    approval_ids = {
        row[0] for row in conns["data/review_workflow.db"].execute("SELECT approval_id FROM approvals")
    }
    decision_ids = {
        row[0]
        for row in conns["data/review_workflow.db"].execute(
            "SELECT decision_id FROM review_decisions"
        )
    }
    resolution_ids = {
        row[0]
        for row in conns["data/review_workflow.db"].execute(
            "SELECT resolution_id FROM correction_resolutions"
        )
    }
    provisioning_keys = {
        (row[0], row[1])
        for row in conns["data/provisioning.db"].execute(
            "SELECT run_id, revision FROM provisioning_confirmations"
        )
    }
    provisioning_run_ids = {row[0] for row in provisioning_keys}

    sb_run_ids = {
        row[0] for row in conns["data/scenario_b_live/runs.db"].execute("SELECT run_id FROM runs")
    }
    sb_revision_numbers = {
        row[0]
        for row in conns["data/scenario_b_live/runs.db"].execute("SELECT number FROM revisions")
    }
    sb_clarification_ids = {
        row[0]
        for row in conns["data/scenario_b_live/clarifications.db"].execute(
            "SELECT request_id FROM clarification_requests"
        )
    }

    def missing(expected: set[str], actual: set[str]) -> list[str]:
        return sorted(expected - actual)

    results: dict[str, Any] = {}
    for group_name, group in protected.items():
        if not isinstance(group, dict):
            continue
        checks: dict[str, Any] = {}
        generic_group = group_name != "scenario_b"
        if generic_group and "run_ids" in group:
            checks["run_ids"] = {
                "expected": len(group["run_ids"]),
                "missing": missing(set(group["run_ids"]), run_ids),
            }
        if generic_group and "revision_run_ids" in group:
            checks["revision_run_ids"] = {
                "expected": len(group["revision_run_ids"]),
                "missing": missing(set(group["revision_run_ids"]), revision_run_ids),
            }
        if generic_group and "operation_run_ids" in group:
            checks["operation_run_ids"] = {
                "expected": len(group["operation_run_ids"]),
                "missing": missing(set(group["operation_run_ids"]), operation_run_ids),
            }
        if generic_group and "thread_ids" in group:
            checks["thread_ids"] = {
                "expected": len(group["thread_ids"]),
                "missing": missing(set(group["thread_ids"]), thread_ids),
            }
        if generic_group and "clarification_request_ids" in group:
            checks["clarification_request_ids"] = {
                "expected": len(group["clarification_request_ids"]),
                "missing": missing(
                    set(group["clarification_request_ids"]), clarification_ids
                ),
            }
        if generic_group and "review_ids" in group:
            checks["review_ids"] = {
                "expected": len(group["review_ids"]),
                "missing_approvals": missing(set(group["review_ids"]), approval_review_ids),
                "missing_decisions": missing(set(group["review_ids"]), decision_review_ids),
                "missing_resolutions": missing(set(group["review_ids"]), resolution_review_ids),
                "missing_provisioning": missing(
                    set(group["review_ids"]), provisioning_run_ids
                ),
            }
        if generic_group and "approval_ids" in group:
            checks["approval_ids"] = {
                "expected": len(group["approval_ids"]),
                "missing": missing(set(group["approval_ids"]), approval_ids),
            }
        if generic_group and "review_decision_ids" in group:
            checks["review_decision_ids"] = {
                "expected": len(group["review_decision_ids"]),
                "missing": missing(set(group["review_decision_ids"]), decision_ids),
            }
        if generic_group and "correction_resolution_ids" in group:
            checks["correction_resolution_ids"] = {
                "expected": len(group["correction_resolution_ids"]),
                "missing": missing(set(group["correction_resolution_ids"]), resolution_ids),
            }
        if generic_group and "provisioning_keys" in group:
            checks["provisioning_keys"] = {
                "expected": len(group["provisioning_keys"]),
                "missing": sorted(
                    tuple(item) for item in (
                        set(map(tuple, group["provisioning_keys"])) - provisioning_keys
                    )
                ),
            }
        if generic_group and "revision_keys" in group:
            checks["revision_keys"] = {
                "expected": len(group["revision_keys"]),
                "missing": [
                    [run_id, number]
                    for run_id, number in group["revision_keys"]
                    if (run_id, number)
                    not in {
                        (row[0], row[1])
                        for row in conns[RUNS_STORE].execute(
                            "SELECT run_id, number FROM revisions"
                        )
                    }
                ],
            }
        if group_name == "scenario_b":
            checks["scenario_b"] = {
                "missing_runs": missing(set(group["run_ids"]), sb_run_ids),
                "missing_revision_numbers": sorted(
                    set(group["revision_numbers"]) - sb_revision_numbers
                ),
                "missing_clarifications": missing(
                    set(group["clarification_request_ids"]), sb_clarification_ids
                ),
            }
        checks["ok"] = all(
            not check.get("missing")
            and not check.get("missing_approvals")
            and not check.get("missing_decisions")
            and not check.get("missing_resolutions")
            and not check.get("missing_provisioning")
            and not check.get("missing_runs")
            and not check.get("missing_revision_numbers")
            and not check.get("missing_clarifications")
            for check in checks.values()
            if isinstance(check, dict)
        )
        results[group_name] = checks
    return results


def group_fingerprint(conns: dict[str, sqlite3.Connection], group: dict[str, Any]) -> dict[str, Any]:
    parts: dict[str, Any] = {}
    run_ids = set(group.get("run_ids", []))
    revision_run_ids = set(group.get("revision_run_ids", []))
    operation_run_ids = set(group.get("operation_run_ids", []))
    for table in RUN_TABLES:
        ids = set()
        if table == "runs":
            ids = run_ids
        elif table == "revisions":
            ids = run_ids | revision_run_ids
        elif table == "operations":
            ids = run_ids | operation_run_ids
        else:
            ids = run_ids
        if ids:
            parts[f"{RUNS_STORE}::{table}"] = fingerprint(
                conns[RUNS_STORE], table, "run_id", ids
            )
    threads = set(group.get("thread_ids", []))
    if threads:
        for table in CHECKPOINT_TABLES:
            parts[f"{CHECKPOINT_STORE}::{table}"] = fingerprint(
                conns[CHECKPOINT_STORE], table, "thread_id", threads
            )
    clarifications = set(group.get("clarification_request_ids", []))
    if clarifications:
        parts[f"{CLARIFICATION_STORE}::clarification_requests"] = fingerprint(
            conns[CLARIFICATION_STORE],
            "clarification_requests",
            "request_id",
            clarifications,
        )
    review_ids = set(group.get("review_ids", []))
    if review_ids:
        for table in ("approvals", "review_decisions", "correction_resolutions"):
            parts[f"data/review_workflow.db::{table}"] = fingerprint(
                conns["data/review_workflow.db"], table, "review_id", review_ids
            )
        parts["data/provisioning.db::provisioning_confirmations"] = fingerprint(
            conns["data/provisioning.db"], "provisioning_confirmations", "run_id", review_ids
        )
    return parts


def scenario_b_fingerprint(conns: dict[str, sqlite3.Connection]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for rel, _key in (
        ("data/scenario_b_live/runs.db", "runs"),
        ("data/scenario_b_live/clarifications.db", "clarifications"),
    ):
        connection = conns[rel]
        for table in table_names(connection):
            rows, digest = table_hash(connection, table)
            result[f"{rel}::{table}"] = {"rows": rows, "logical_sha256": digest}
    return result


def file_hashes(root: Path) -> dict[str, str]:
    return {rel: sha256_file(root / BACKUP_NAMES[rel]) for rel in STORES}


def main() -> int:
    started_at = utc_now()
    proposed = read_json(DOCS / "phase5.15e-proposed-deletions.json")
    protected = read_json(DOCS / "phase5.15e-protected-ids.json")
    backup = read_json(DOCS / "phase5.15e-backup-manifest.json")
    inventory = read_json(DOCS / "phase5.15e-inventory.json")

    if DRYRUN_DIR.exists() and any(DRYRUN_DIR.iterdir()):
        raise RuntimeError(
            f"dry-run directory is not empty: {DRYRUN_DIR}; refusing to reuse stale copies"
        )
    DRYRUN_DIR.mkdir(parents=True, exist_ok=True)

    source_before = {rel: sha256_file(ROOT / rel) for rel in STORES}
    backup_sources = {
        rel: backup["stores"][rel]["backup_file_sha256"] for rel in STORES
    }
    source_matches_backup = {rel: source_before[rel] == backup_sources[rel] for rel in STORES}
    main_matches_backup = all(source_matches_backup[rel] for rel in MAIN_STORES)
    if not main_matches_backup:
        raise RuntimeError(
            "a main working store changed after the Phase 5.15E backup; dry run aborted: "
            f"{ {rel: ok for rel, ok in source_matches_backup.items() if not ok and rel in MAIN_STORES} }"
        )
    backup_mismatches = [rel for rel in STORES if not source_matches_backup[rel]]

    for rel in STORES:
        ensure_wal_empty(ROOT / rel)
        shutil.copyfile(ROOT / rel, DRYRUN_DIR / BACKUP_NAMES[rel])
    copy_sha_before = file_hashes(DRYRUN_DIR)
    if copy_sha_before != source_before:
        raise RuntimeError("dry-run copy SHA-256 does not match the source working store")

    targets_by_table, target_ids = target_plan(proposed)
    protected_sets = protected_id_sets(protected)
    protected_run_like = (
        protected_sets["run_ids"]
        | protected_sets["revision_run_ids"]
        | protected_sets["operation_run_ids"]
        | protected_sets["thread_ids"]
    )
    disjoint = {
        "run_ids": sorted(target_ids["run_id"] & protected_run_like),
        "thread_ids": sorted(target_ids["thread_id"] & protected_sets["thread_ids"]),
        "request_ids": sorted(
            target_ids["request_id"] & protected_sets["clarification_request_ids"]
        ),
        "scenario_b_run_ids": sorted(
            target_ids["run_id"] & set(protected["scenario_b"]["run_ids"])
        ),
    }
    targets_disjoint = all(not values for values in disjoint.values())
    if not targets_disjoint:
        raise RuntimeError(f"proposed target IDs overlap protected IDs: {disjoint}")

    conns: dict[str, sqlite3.Connection] = {
        rel: connect_copy(DRYRUN_DIR / BACKUP_NAMES[rel]) for rel in STORES
    }
    try:
        # --- pre-deletion validation and fingerprints -----------------------------------------
        counts_before = {
            rel: {
                table: int(
                    conns[rel].execute(f"SELECT COUNT(*) FROM {quote_ident(table)}").fetchone()[0]
                )
                for table in table_names(conns[rel])
            }
            for rel in STORES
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
            raise RuntimeError("target group rows do not match the proposed plan")

        remaining_expected: dict[str, Any] = {}
        for rel in STORES:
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

        protected_presence_before = protected_presence(conns, protected)
        group_fingerprints_before = {
            group_name: group_fingerprint(conns, group)
            for group_name, group in protected.items()
            if isinstance(group, dict) and group_name != "scenario_b"
        }
        scenario_b_before = scenario_b_fingerprint(conns)

        # --- apply the proposed deletion to the COPIES only -----------------------------------
        deleted_rows: dict[str, int] = {}
        for rel in AFFECTED_STORES:
            connection = conns[rel]
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("BEGIN IMMEDIATE")
            for table in DELETION_ORDER[rel]:
                info = targets_by_table.get((rel, table))
                if info is None:
                    continue
                with temp_ids(connection, info["ids"]):
                    cursor = connection.execute(
                        f"DELETE FROM {quote_ident(table)} WHERE "
                        f"{quote_ident(info['key'])} IN (SELECT value FROM _phase515e_ids)"
                    )
                    deleted_rows[f"{rel}::{table}"] = int(cursor.rowcount)
                    connection.execute("DROP TABLE IF EXISTS temp._phase515e_ids")
            connection.execute("COMMIT")

        # --- post-deletion validation ---------------------------------------------------------
        counts_after = {
            rel: {
                table: int(
                    conns[rel].execute(f"SELECT COUNT(*) FROM {quote_ident(table)}").fetchone()[0]
                )
                for table in table_names(conns[rel])
            }
            for rel in STORES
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
        for rel in STORES:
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
        if not all(check["match"] for check in remaining_hash_checks.values()):
            raise RuntimeError("post-deletion tables do not equal the expected remaining rows")

        protected_presence_after = protected_presence(conns, protected)
        group_fingerprints_after = {
            group_name: group_fingerprint(conns, group)
            for group_name, group in protected.items()
            if isinstance(group, dict) and group_name != "scenario_b"
        }
        scenario_b_after = scenario_b_fingerprint(conns)
        group_fingerprint_checks = {
            group_name: {
                "before": group_fingerprints_before[group_name],
                "after": group_fingerprints_after[group_name],
                "match": group_fingerprints_before[group_name]
                == group_fingerprints_after[group_name],
            }
            for group_name in group_fingerprints_before
        }

        # --- integrity and closure checks ----------------------------------------------------
        integrity: dict[str, Any] = {}
        for rel in STORES:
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

        # Logical orphan counts after deletion, compared with the deferred orphan groups.
        expected_orphan_rows = defaultdict(int)
        for row in inventory["orphan_summary"]:
            if row["proposed"] == "no" and row["table"] in {
                "revisions", "operations", "checkpoints", "writes", "clarification_requests"
            }:
                expected_orphan_rows[(row["store"], row["table"])] += int(row["rows"])
        runs_ids = {
            row[0] for row in conns[RUNS_STORE].execute("SELECT run_id FROM runs")
        }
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
        # The clarification DB is separate; attach the dry-run runs copy for the orphan query.
        conns[CLARIFICATION_STORE].execute(
            "ATTACH DATABASE ? AS dryruns",
            (str(DRYRUN_DIR / BACKUP_NAMES[RUNS_STORE]),),
        )
        orphan_clarification_rows = int(
            conns[CLARIFICATION_STORE].execute(
                "SELECT COUNT(*) FROM clarification_requests "
                "WHERE run_id NOT IN (SELECT run_id FROM dryruns.runs)"
            ).fetchone()[0]
        )
        conns[CLARIFICATION_STORE].execute("DETACH DATABASE dryruns")

        # The checkpoint orphan thread count expected is the sum of the two root counts.
        expected_orphan_threads = sum(
            int(row["root_count"])
            for row in inventory["orphan_summary"]
            if row["proposed"] == "no"
            and row["table"] == "checkpoints"
            and row["store"] == CHECKPOINT_STORE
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
            orphan_revision_rows
            == expected_orphan_rows[(RUNS_STORE, "revisions")]
            and orphan_operation_rows
            == expected_orphan_rows[(RUNS_STORE, "operations")]
            and orphan_thread_cps
            == expected_orphan_rows[(CHECKPOINT_STORE, "checkpoints")]
            and orphan_thread_writes
            == expected_orphan_rows[(CHECKPOINT_STORE, "writes")]
            and orphan_clarification_rows
            == expected_orphan_rows[(CLARIFICATION_STORE, "clarification_requests")]
            and len(orphan_thread_ids) == expected_orphan_threads
        )
        expected_review_orphans = {
            "review_id": protected["approvals_provisioning"]["orphan_review_ids"][0]
        }
        review_orphan_counts = {
            "approvals": int(
                conns["data/review_workflow.db"].execute(
                    "SELECT COUNT(*) FROM approvals WHERE review_id = ?",
                    (expected_review_orphans["review_id"],),
                ).fetchone()[0]
            ),
            "review_decisions": int(
                conns["data/review_workflow.db"].execute(
                    "SELECT COUNT(*) FROM review_decisions WHERE review_id = ?",
                    (expected_review_orphans["review_id"],),
                ).fetchone()[0]
            ),
            "correction_resolutions": int(
                conns["data/review_workflow.db"].execute(
                    "SELECT COUNT(*) FROM correction_resolutions WHERE review_id = ?",
                    (expected_review_orphans["review_id"],),
                ).fetchone()[0]
            ),
            "provisioning_confirmations": int(
                conns["data/provisioning.db"].execute(
                    "SELECT COUNT(*) FROM provisioning_confirmations WHERE run_id = ?",
                    (expected_review_orphans["review_id"],),
                ).fetchone()[0]
            ),
        }
    finally:
        for connection in conns.values():
            connection.close()

    # --- file-level evidence --------------------------------------------------------------
    copy_sha_after = file_hashes(DRYRUN_DIR)
    source_after = {rel: sha256_file(ROOT / rel) for rel in STORES}
    source_unchanged = {rel: source_before[rel] == source_after[rel] for rel in STORES}
    untouched_stores = [
        rel for rel in STORES if rel not in AFFECTED_STORES
    ]
    untouched_copy_unchanged = {
        rel: copy_sha_before[rel] == copy_sha_after[rel] for rel in untouched_stores
    }
    external_changes = {
        "backup_mismatches_before_dry_run": backup_mismatches,
        "changed_during_dry_run": [
            rel for rel in STORES if not source_unchanged[rel]
        ],
        "main_store_unchanged": all(source_unchanged[rel] for rel in MAIN_STORES),
        "scenario_b_unchanged": all(source_unchanged[rel] for rel in SCENARIO_B_STORES),
        "note": (
            "Scenario B is a live store used by other agents.  A mismatch with the 5.15E "
            "backup or a change during this dry run is reported as external, never written "
            "by this phase."
        ),
    }
    audit_trail_after = audit_trail_manifest()
    audit_trail_unchanged = zero_fill_manifest(audit_trail_after) == zero_fill_manifest(
        backup["scenario_b_audit_trail"]["manifest_files"]
    )

    expected_remaining = proposed["expected_remaining"]
    counts_csv_rows = []
    counts_ok = True
    for rel in STORES:
        for table in sorted(counts_before[rel]):
            before = counts_before[rel][table]
            after = counts_after[rel][table]
            expected = int(expected_remaining[rel][table])
            ok = after == expected
            counts_ok = counts_ok and ok
            counts_csv_rows.append(
                {
                    "store": rel,
                    "table": table,
                    "before": before,
                    "deleted": before - after,
                    "after": after,
                    "expected_after": expected,
                    "ok": str(ok).lower(),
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
        "target_group_rows_match_proposed_plan": all(
            check["ok"] for check in target_group_checks
        ),
        "targets_disjoint_from_protected": targets_disjoint,
        "deleted_counts_match_proposed_table_totals": deleted_counts_ok,
        "counts_after_match_expected_remaining": counts_ok,
        "no_target_rows_remain": target_remaining_zero,
        "protected_presence_before": all(
            check["ok"] for check in protected_presence_before.values()
        ),
        "protected_presence_after": all(
            check["ok"] for check in protected_presence_after.values()
        ),
        "protected_fingerprints_unchanged": all(
            check["match"] for check in group_fingerprint_checks.values()
        ),
        "scenario_b_fingerprint_unchanged": scenario_b_before == scenario_b_after,
        "remaining_table_hashes_match": all(
            check["match"] for check in remaining_hash_checks.values()
        ),
        "integrity_checks_ok": all(item["integrity_ok"] for item in integrity.values()),
        "foreign_key_checks_clean": all(
            item["foreign_key_rows"] == 0 for item in integrity.values()
        ),
        "remaining_orphans_match_deferred_groups": orphan_ok,
        "untouched_copies_unchanged": all(untouched_copy_unchanged.values()),
        "main_working_stores_unchanged_during_dry_run": all(
            source_unchanged[rel] for rel in MAIN_STORES
        ),
        "scenario_b_audit_trail_unchanged_since_backup": audit_trail_unchanged,
    }
    passed = all(pass_conditions.values())

    result = {
        "phase": "5.15E",
        "started_at": started_at,
        "completed_at": utc_now(),
        "copy_dir": str(DRYRUN_DIR),
        "proposed_rows": proposed["grand_total_rows"],
        "pass": passed,
        "pass_conditions": pass_conditions,
        "source_checks": {
            "sha256_before": source_before,
            "sha256_after": source_after,
            "matches_backup": {
                rel: source_before[rel] == backup_sources[rel] for rel in STORES
            },
            "unchanged_during_dry_run": source_unchanged,
            "main_stores_unchanged": all(source_unchanged[rel] for rel in MAIN_STORES),
            "scenario_b_stores_unchanged": all(
                source_unchanged[rel] for rel in SCENARIO_B_STORES
            ),
            "backup_mismatches_before_dry_run": backup_mismatches,
        },
        "external_changes": external_changes,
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
        "protected_presence_before": protected_presence_before,
        "protected_presence_after": protected_presence_after,
        "protected_fingerprints": group_fingerprint_checks,
        "scenario_b_before": scenario_b_before,
        "scenario_b_after": scenario_b_after,
        "integrity": integrity,
        "target_remaining_zero": target_remaining_zero,
        "remaining_orphans": remaining_orphan,
        "remaining_orphans_ok": orphan_ok,
        "review_orphan_counts": review_orphan_counts,
        "expected_review_orphan_review_id": expected_review_orphans["review_id"],
        "scenario_b_audit_trail_unchanged": audit_trail_unchanged,
    }
    write_json(DOCS / "phase5.15e-dryrun-result.json", result)
    write_json(
        DOCS / "phase5.15e-protected-verification.json",
        {
            "phase": "5.15E",
            "generated_at": utc_now(),
            "protected_presence_before": protected_presence_before,
            "protected_presence_after": protected_presence_after,
            "protected_fingerprints": group_fingerprint_checks,
            "scenario_b_before": scenario_b_before,
            "scenario_b_after": scenario_b_after,
            "scenario_b_audit_trail_unchanged": audit_trail_unchanged,
            "all_ok": pass_conditions["protected_presence_before"]
            and pass_conditions["protected_presence_after"]
            and pass_conditions["protected_fingerprints_unchanged"]
            and pass_conditions["scenario_b_fingerprint_unchanged"]
            and pass_conditions["scenario_b_audit_trail_unchanged_since_backup"],
        },
    )
    write_csv(
        DOCS / "phase5.15e-dryrun-counts.csv",
        counts_csv_rows,
        ["store", "table", "before", "deleted", "after", "expected_after", "ok"],
    )
    write_json(
        DOCS / "phase5.15e-dryrun-integrity.json",
        {
            "phase": "5.15E",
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
    print(
        "integrity="
        f"{ {rel: item['integrity_check'] for rel, item in integrity.items()} }"
    )
    print(
        "protected_all_ok="
        f"{pass_conditions['protected_presence_after'] and pass_conditions['protected_fingerprints_unchanged'] and pass_conditions['scenario_b_fingerprint_unchanged']} "
        f"scenario_b_audit_trail_unchanged={audit_trail_unchanged}"
    )
    print(f"main_stores_unchanged={all(source_unchanged[rel] for rel in MAIN_STORES)}")
    print(
        "scenario_b_unchanged="
        f"{all(source_unchanged[rel] for rel in SCENARIO_B_STORES)} "
        f"external={external_changes}"
    )
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
