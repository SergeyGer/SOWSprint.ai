#!/usr/bin/env python3
"""Phase 5.15E read-only inventory and classification of the working SQLite stores.

This script never opens a working store read-write.  It writes its evidence under
``docs/fin-509/phase5.15e-*`` and leaves all cleanup decisions to a future mandate.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from phase515e_common import (
    DATA,
    DOCS,
    ROOT,
    SCENARIO_B_AUDIT_TRAIL,
    STORES,
    artifact_sessions,
    audit_trail_manifest,
    parse_checkpoint_session,
    ro_connect,
    session_class,
    sqlite_magic_files,
    store_snapshot,
    utc_now,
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

EXPECTED_5_14A = {
    "data/runs.db": {
        "runs": 7239,
        "revisions": 9944,
        "decisions": 1694,
        "events": 2879,
        "operations": 90886,
    },
    "data/checkpoints.db": {"checkpoints": 64788, "writes": 639205},
    "data/clarifications.db": {"clarification_requests": 129},
    "data/review_workflow.db": {
        "approvals": 3,
        "correction_resolutions": 25,
        "review_decisions": 25,
    },
    "data/provisioning.db": {"provisioning_confirmations": 3},
    "data/review_decisions.db": {"correction_resolutions": 0, "review_decisions": 0},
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


def sum_counter(counter: Counter[str], ids: list[str] | tuple[str, ...]) -> int:
    return sum(counter.get(item, 0) for item in ids)


def main() -> int:
    generated_at = utc_now()
    store_data = {rel: store_snapshot(rel) for rel in STORES}
    magic = sqlite_magic_files()
    audit_manifest = audit_trail_manifest(SCENARIO_B_AUDIT_TRAIL)

    connections = {rel: ro_connect(ROOT / rel) for rel in STORES}
    runs_conn = connections["data/runs.db"]
    ck_conn = connections["data/checkpoints.db"]
    clar_conn = connections["data/clarifications.db"]
    review_conn = connections["data/review_workflow.db"]
    provisioning_conn = connections["data/provisioning.db"]
    sb_runs_conn = connections["data/scenario_b_live/runs.db"]
    sb_clar_conn = connections["data/scenario_b_live/clarifications.db"]
    try:
        # --- run ownership and closure counters ------------------------------------------------
        runs_rows = {
            row[0]: {
                "owner_id": row[1],
                "status": row[2],
                "stage": row[3],
                "created_at": row[4],
            }
            for row in runs_conn.execute(
                "SELECT run_id, owner_id, status, stage, created_at FROM runs"
            )
        }
        run_ids = set(runs_rows)
        run_groups: dict[str, list[str]] = defaultdict(list)
        for run_id, row in runs_rows.items():
            run_groups[owner_group(run_id, row["owner_id"])].append(run_id)
        for values in run_groups.values():
            values.sort()

        child_counters = {
            table: Counter(
                row[0]
                for row in runs_conn.execute(f"SELECT run_id FROM {table}")
            )
            for table in ("revisions", "decisions", "events", "operations")
        }
        clar_rows = [
            {"request_id": row[0], "run_id": row[1], "status": row[2]}
            for row in clar_conn.execute(
                "SELECT request_id, run_id, status FROM clarification_requests"
            )
        ]
        clar_by_run: Counter[str] = Counter(row["run_id"] for row in clar_rows)

        def run_stats(ids: list[str]) -> dict[str, int]:
            return {
                "runs": len(ids),
                "revisions": sum_counter(child_counters["revisions"], ids),
                "decisions": sum_counter(child_counters["decisions"], ids),
                "events": sum_counter(child_counters["events"], ids),
                "operations": sum_counter(child_counters["operations"], ids),
                "clarifications": sum(clar_by_run.get(run_id, 0) for run_id in ids),
            }

        run_group_stats = {group: run_stats(ids) for group, ids in run_groups.items()}

        # --- checkpoint thread classification ------------------------------------------------
        thread_counts = dict(
            ck_conn.execute("SELECT thread_id, COUNT(*) FROM checkpoints GROUP BY thread_id")
        )
        write_counts = dict(
            ck_conn.execute("SELECT thread_id, COUNT(*) FROM writes GROUP BY thread_id")
        )
        thread_meta = {
            row[0]: parse_checkpoint_session(row[1])
            for row in ck_conn.execute(
                "SELECT thread_id, metadata FROM checkpoints GROUP BY thread_id"
            )
        }
        thread_ids = set(thread_counts)

        thread_groups: dict[str, list[str]] = defaultdict(list)
        for thread_id in sorted(thread_ids):
            if thread_id in INCIDENT_IDS:
                key = "incident"
            elif thread_id in run_ids:
                run_group = owner_group(thread_id, runs_rows[thread_id]["owner_id"])
                key = {
                    "scenario_a": "scenario_a",
                    "pytest": "pytest_owned",
                    "baseline": "baseline_owned",
                    "workspace_demo": "workspace_demo",
                    "anonymous": "anonymous",
                    "dbg": "dbg",
                }.get(run_group, "other_owned")
            else:
                session_type = session_class(thread_meta.get(thread_id))
                key = {
                    "pytest": "pytest_orphan",
                    "baseline": "baseline_orphan",
                    "other": "other_orphan",
                    "unknown": "other_orphan",
                }[session_type]
            thread_groups[key].append(thread_id)

        def thread_stats(ids: list[str]) -> dict[str, int]:
            return {
                "threads": len(ids),
                "checkpoints": sum(thread_counts.get(item, 0) for item in ids),
                "writes": sum(write_counts.get(item, 0) for item in ids),
            }

        thread_group_stats = {group: thread_stats(ids) for group, ids in thread_groups.items()}
        orphan_thread_group_stats = {
            group: thread_group_stats[group]
            for group in ("incident", "pytest_orphan", "baseline_orphan", "other_orphan")
        }

        # --- provenance for all orphan child/clarification run ids ----------------------------
        orphan_revision_run_ids = {
            run_id for run_id in child_counters["revisions"] if run_id not in run_ids
        }
        orphan_operation_run_ids = {
            run_id for run_id in child_counters["operations"] if run_id not in run_ids
        }
        orphan_clarification_run_ids = {
            row["run_id"] for row in clar_rows if row["run_id"] not in run_ids
        }
        provenance_ids = (
            orphan_revision_run_ids | orphan_operation_run_ids | orphan_clarification_run_ids
        )
        artifact_map = artifact_sessions(provenance_ids, DATA / "artifacts")
        provenance: dict[str, dict[str, Any]] = {}
        session_conflicts: list[dict[str, str]] = []
        for run_id in sorted(provenance_ids):
            if run_id in REPLAY_IDS:
                provenance[run_id] = {
                    "class": "replay",
                    "session": "replay",
                    "source": "phase-5.2-replay",
                }
                continue
            ck_session = thread_meta.get(run_id)
            artifact_session = artifact_map.get(run_id)
            if ck_session and artifact_session and ck_session != artifact_session:
                session_conflicts.append(
                    {"run_id": run_id, "checkpoint": ck_session, "artifact": artifact_session}
                )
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

        def class_counts(
            source_ids: set[str], counter: Counter[str]
        ) -> tuple[dict[str, int], dict[str, list[str]]]:
            rows: dict[str, int] = defaultdict(int)
            ids: dict[str, list[str]] = defaultdict(list)
            for run_id in sorted(source_ids):
                category = provenance[run_id]["class"]
                rows[category] += counter.get(run_id, 0)
                ids[category].append(run_id)
            return dict(rows), dict(ids)

        orphan_revision_rows, orphan_revision_ids_by_class = class_counts(
            orphan_revision_run_ids, child_counters["revisions"]
        )
        orphan_operation_rows, orphan_operation_ids_by_class = class_counts(
            orphan_operation_run_ids, child_counters["operations"]
        )

        other_operation_sessions: Counter[str] = Counter()
        for run_id in orphan_operation_ids_by_class.get("other", []):
            session = provenance[run_id]["session"] or "UNKNOWN"
            other_operation_sessions[session] += child_counters["operations"].get(run_id, 0)

        # --- clarification classification ----------------------------------------------------
        clarification_groups: dict[str, list[str]] = defaultdict(list)
        for row in clar_rows:
            run_id = row["run_id"]
            if run_id in run_ids:
                group = owner_group(run_id, runs_rows[run_id]["owner_id"])
            else:
                group = "orphan_" + provenance[run_id]["class"]
            clarification_groups[group].append(row["request_id"])
        for values in clarification_groups.values():
            values.sort()

        # --- review / provisioning records ---------------------------------------------------
        review_tables: dict[str, list[dict[str, Any]]] = {}
        review_table_counts: dict[str, int] = {}
        for table in ("approvals", "review_decisions", "correction_resolutions"):
            columns = [row[1] for row in review_conn.execute(f"PRAGMA table_info({table})")]
            rows = [
                dict(zip(columns, row, strict=True))
                for row in review_conn.execute(f"SELECT * FROM {table}")
            ]
            review_tables[table] = rows
            review_table_counts[table] = len(rows)
        provisioning_columns = [
            row[1] for row in provisioning_conn.execute("PRAGMA table_info(provisioning_confirmations)")
        ]
        provisioning_rows = [
            dict(zip(provisioning_columns, row, strict=True))
            for row in provisioning_conn.execute("SELECT * FROM provisioning_confirmations")
        ]
        review_ids = sorted(
            {row["review_id"] for rows in review_tables.values() for row in rows}
        )
        review_id_counts = {
            table: dict(Counter(row["review_id"] for row in rows))
            for table, rows in review_tables.items()
        }
        review_markers: list[dict[str, Any]] = []
        for table in ("approvals", "review_decisions", "correction_resolutions"):
            columns = [row[1] for row in review_conn.execute(f"PRAGMA table_info({table})")]
            for column in columns:
                count = review_conn.execute(
                    f"SELECT COUNT(*) FROM {table} WHERE CAST({column} AS TEXT) LIKE '%pytest%' "
                    f"OR CAST({column} AS TEXT) LIKE '%baseline-%'"
                ).fetchone()[0]
                if count:
                    review_markers.append({"store": "data/review_workflow.db", "table": table,
                                           "column": column, "rows": count})
        for column in provisioning_columns:
            count = provisioning_conn.execute(
                f"SELECT COUNT(*) FROM provisioning_confirmations WHERE CAST({column} AS TEXT) "
                f"LIKE '%pytest%' OR CAST({column} AS TEXT) LIKE '%baseline-%'"
            ).fetchone()[0]
            if count:
                review_markers.append(
                    {"store": "data/provisioning.db", "table": "provisioning_confirmations",
                     "column": column, "rows": count}
                )
        review_orphan_ids = sorted(set(review_ids) - run_ids)
        review_groups = {
            review_id: (
                "orphan"
                if review_id not in run_ids
                else owner_group(review_id, runs_rows[review_id]["owner_id"])
            )
            for review_id in review_ids
        }

        # --- scenario B ----------------------------------------------------------------------
        sb_run_rows = [
            {"run_id": row[0], "current_version": row[1], "status": row[2], "stage": row[3]}
            for row in sb_runs_conn.execute(
                "SELECT run_id, current_version, status, stage FROM runs"
            )
        ]
        sb_revisions = [
            {"run_id": row[0], "number": row[1], "status": row[2]}
            for row in sb_runs_conn.execute(
                "SELECT run_id, number, status FROM revisions ORDER BY number"
            )
        ]
        sb_clarifications = [
            {"request_id": row[0], "run_id": row[1], "status": row[2]}
            for row in sb_clar_conn.execute(
                "SELECT request_id, run_id, status FROM clarification_requests"
            )
        ]
        sb_clar_run_ids = {row["run_id"] for row in sb_clarifications}
        sb_revision_run_ids = {row["run_id"] for row in sb_revisions}

        # --- incident checks ----------------------------------------------------------------
        incident_set = set(INCIDENT_IDS)
        incident_counts = {
            "runs": len(incident_set & run_ids),
            "revisions": sum_counter(child_counters["revisions"], INCIDENT_IDS),
            "decisions": sum_counter(child_counters["decisions"], INCIDENT_IDS),
            "events": sum_counter(child_counters["events"], INCIDENT_IDS),
            "operations": sum_counter(child_counters["operations"], INCIDENT_IDS),
            "checkpoints": sum(thread_counts.get(item, 0) for item in INCIDENT_IDS),
            "writes": sum(write_counts.get(item, 0) for item in INCIDENT_IDS),
            "clarification_requests": sum(clar_by_run.get(item, 0) for item in INCIDENT_IDS),
        }

        # --- expected deletion groups / totals ----------------------------------------------
        pytest_runs = run_groups.get("pytest", [])
        pytest_run_stats = run_group_stats.get("pytest", {})
        pytest_owned_threads = thread_groups.get("pytest_owned", [])
        pytest_orphan_threads = thread_groups.get("pytest_orphan", [])
        incident_threads = thread_groups.get("incident", [])
        sorted_pytest_clar_ids = clarification_groups.get("pytest", [])
        sorted_orphan_pytest_clar_ids = clarification_groups.get("orphan_pytest", [])

        pytest_orphan_revision_run_ids = orphan_revision_ids_by_class.get("pytest", [])
        pytest_orphan_operation_run_ids = orphan_operation_ids_by_class.get("pytest", [])
        incident = thread_group_stats.get("incident", {"threads": 0, "checkpoints": 0, "writes": 0})

        def target(
            store: str,
            table: str,
            key_column: str,
            ids: list[str],
            rows: int,
            closure: str,
        ) -> dict[str, Any]:
            return {
                "store": store,
                "table": table,
                "key_column": key_column,
                "ids": sorted(ids),
                "rows": rows,
                "closure": closure,
            }

        proposed_groups: dict[str, dict[str, Any]] = {
            "incident_residual": {
                "classification": "incident-residual",
                "proposed": True,
                "rationale": (
                    "The 13 run IDs removed from data/runs.db in 5.13C; only their checkpoint "
                    "rows and writes remain (no run/revision/decision/event/operation/clarification)."
                ),
                "targets": [
                    target(
                        "data/checkpoints.db",
                        "checkpoints",
                        "thread_id",
                        incident_threads,
                        incident["checkpoints"],
                        "all checkpoints for the 13 thread IDs",
                    ),
                    target(
                        "data/checkpoints.db",
                        "writes",
                        "thread_id",
                        incident_threads,
                        incident["writes"],
                        "all writes for the 13 thread IDs",
                    ),
                ],
            },
            "pytest_owned_runs": {
                "classification": "test-only-deletable",
                "proposed": True,
                "rationale": (
                    "owner_id begins with pytest-; repeated test-session records; closure through "
                    "runs.db child tables.  No docs reference, approval or provisioning link."
                ),
                "targets": [
                    target("data/runs.db", "runs", "run_id", pytest_runs, pytest_run_stats["runs"],
                           "all pytest-owned run rows"),
                    target("data/runs.db", "revisions", "run_id", pytest_runs,
                           pytest_run_stats["revisions"], "all revisions for pytest-owned run ids"),
                    target("data/runs.db", "decisions", "run_id", pytest_runs,
                           pytest_run_stats["decisions"], "all decisions for pytest-owned run ids"),
                    target("data/runs.db", "events", "run_id", pytest_runs,
                           pytest_run_stats["events"], "all events for pytest-owned run ids"),
                    target("data/runs.db", "operations", "run_id", pytest_runs,
                           pytest_run_stats["operations"], "all operations for pytest-owned run ids"),
                ],
            },
            "pytest_owned_checkpoints": {
                "classification": "test-only-deletable",
                "proposed": True,
                "rationale": (
                    "checkpoint thread ID joins a pytest-owned run; thread metadata session_id is "
                    "pytest-*.  Writes close over the same thread IDs."
                ),
                "targets": [
                    target("data/checkpoints.db", "checkpoints", "thread_id", pytest_owned_threads,
                           thread_group_stats["pytest_owned"]["checkpoints"],
                           "all checkpoints for pytest-owned thread IDs"),
                    target("data/checkpoints.db", "writes", "thread_id", pytest_owned_threads,
                           thread_group_stats["pytest_owned"]["writes"],
                           "all writes for pytest-owned thread IDs"),
                ],
            },
            "pytest_orphan_checkpoints": {
                "classification": "orphan",
                "proposed": True,
                "rationale": (
                    "1,206 orphan checkpoint threads whose input metadata session_id begins with "
                    "pytest-.  Test provenance confirmed; no run row (already absent)."
                ),
                "targets": [
                    target("data/checkpoints.db", "checkpoints", "thread_id", pytest_orphan_threads,
                           thread_group_stats["pytest_orphan"]["checkpoints"],
                           "all checkpoints for orphan pytest thread IDs"),
                    target("data/checkpoints.db", "writes", "thread_id", pytest_orphan_threads,
                           thread_group_stats["pytest_orphan"]["writes"],
                           "all writes for orphan pytest thread IDs"),
                ],
            },
            "pytest_clarifications": {
                "classification": "test-only-deletable",
                "proposed": True,
                "rationale": "clarification rows join pytest-owned runs (63 distinct run ids).",
                "targets": [
                    target("data/clarifications.db", "clarification_requests", "request_id",
                           sorted_pytest_clar_ids, len(sorted_pytest_clar_ids),
                           "delete exact clarification request ids"),
                ],
            },
            "pytest_orphan_clarifications": {
                "classification": "orphan",
                "proposed": True,
                "rationale": (
                    "47 orphan clarification rows across 10 run ids whose data/artifacts report "
                    "session_id is pytest-clarification-demo; no run row."
                ),
                "targets": [
                    target("data/clarifications.db", "clarification_requests", "request_id",
                           sorted_orphan_pytest_clar_ids, len(sorted_orphan_pytest_clar_ids),
                           "delete exact clarification request ids"),
                ],
            },
            "pytest_orphan_revisions": {
                "classification": "orphan",
                "proposed": True,
                "rationale": (
                    "Orphan revisions whose run IDs are pytest session threads (checkpoint metadata) "
                    "or test-literal run ids in tests; replay-opus/sonnet excluded and protected."
                ),
                "targets": [
                    target("data/runs.db", "revisions", "run_id", pytest_orphan_revision_run_ids,
                           sum_counter(child_counters["revisions"], pytest_orphan_revision_run_ids),
                           "all revisions for the orphan pytest run ids"),
                ],
            },
            "pytest_orphan_operations": {
                "classification": "orphan",
                "proposed": True,
                "rationale": (
                    "Orphan operation rows whose run IDs have pytest session provenance in "
                    "checkpoint metadata or artifact reports; 26,524 rows."
                ),
                "targets": [
                    target("data/runs.db", "operations", "run_id", pytest_orphan_operation_run_ids,
                           sum_counter(child_counters["operations"], pytest_orphan_operation_run_ids),
                           "all operations for the orphan pytest run ids"),
                ],
            },
        }

        table_totals: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        deletion_group_rows: dict[str, int] = {}
        for group, payload in proposed_groups.items():
            total = 0
            for item in payload["targets"]:
                table_totals[item["store"]][item["table"]] += int(item["rows"])
                total += int(item["rows"])
            deletion_group_rows[group] = total
        grand_total_rows = sum(deletion_group_rows.values())

        expected_remaining: dict[str, dict[str, int]] = {}
        for rel in STORES:
            expected_remaining[rel] = {}
            for table, entry in store_data[rel]["tables"].items():
                expected_remaining[rel][table] = int(entry["rows"]) - int(
                    table_totals.get(rel, {}).get(table, 0)
                )

        # --- protected / deferred sets -------------------------------------------------------
        scenario_a_ids = run_groups.get("scenario_a", [])
        scenario_a_threads = thread_groups.get("scenario_a", [])
        scenario_a_clar_ids = sorted(
            row["request_id"] for row in clar_rows if row["run_id"] == SCENARIO_A_RUN_ID
        )
        scenario_a_revision_numbers = sorted(
            row[0]
            for row in runs_conn.execute(
                "SELECT number FROM revisions WHERE run_id = ?", (SCENARIO_A_RUN_ID,)
            )
        )
        workspace_other_ids = run_groups.get("workspace_demo", [])
        workspace_other_threads = thread_groups.get("workspace_demo", [])
        workspace_orphan_threads = sorted(
            thread_id
            for thread_id in thread_groups.get("other_orphan", [])
            if (thread_meta.get(thread_id) or "").startswith("workspace-approval-demo")
        )
        demo_orphan_threads = sorted(
            thread_id
            for thread_id in thread_groups.get("other_orphan", [])
            if thread_id not in workspace_orphan_threads
        )
        dbg_run_ids = run_groups.get("dbg", [])
        dbg_threads = thread_groups.get("dbg", [])
        anonymous_run_ids = run_groups.get("anonymous", [])
        baseline_run_ids = run_groups.get("baseline", [])
        baseline_thread_ids = sorted(
            thread_groups.get("baseline_owned", []) + thread_groups.get("baseline_orphan", [])
        )
        baseline_orphan_operation_run_ids = orphan_operation_ids_by_class.get("baseline", [])
        other_orphan_operation_run_ids = orphan_operation_ids_by_class.get("other", [])
        unproven_operation_run_ids = orphan_operation_ids_by_class.get("unproven", [])
        replay_revision_run_ids = orphan_revision_ids_by_class.get("replay", [])
        replay_clar_ids = clarification_groups.get("orphan_replay", [])
        review_approval_ids = sorted(row["approval_id"] for row in review_tables["approvals"])
        review_decision_ids = sorted(
            row["decision_id"] for row in review_tables["review_decisions"]
        )
        review_resolution_ids = sorted(
            row["resolution_id"] for row in review_tables["correction_resolutions"]
        )
        provisioning_keys = sorted(
            [row["run_id"], row["revision"]] for row in provisioning_rows
        )
        review_workflow_snapshot = store_data["data/review_workflow.db"]
        provisioning_snapshot = store_data["data/provisioning.db"]
        review_decisions_snapshot = store_data["data/review_decisions.db"]

        protected_ids: dict[str, Any] = {
            "phase": "5.15E",
            "captured_at": generated_at,
            "rule": "These IDs must not be deleted by a future cleanup mandate without explicit owner approval.",
            "scenario_a": {
                "run_ids": scenario_a_ids,
                "thread_ids": scenario_a_threads,
                "clarification_request_ids": scenario_a_clar_ids,
                "revision_numbers": scenario_a_revision_numbers,
                "counts": {
                    "runs": len(scenario_a_ids),
                    "revisions": len(scenario_a_revision_numbers),
                    "clarifications": len(scenario_a_clar_ids),
                    "checkpoints": sum(thread_counts.get(item, 0) for item in scenario_a_threads),
                    "writes": sum(write_counts.get(item, 0) for item in scenario_a_threads),
                },
            },
            "scenario_b": {
                "run_ids": [row["run_id"] for row in sb_run_rows],
                "revision_numbers": [row["number"] for row in sb_revisions],
                "clarification_request_ids": [row["request_id"] for row in sb_clarifications],
                "store_files": {
                    "data/scenario_b_live/runs.db": store_data[
                        "data/scenario_b_live/runs.db"
                    ]["file"]["sha256"],
                    "data/scenario_b_live/clarifications.db": store_data[
                        "data/scenario_b_live/clarifications.db"
                    ]["file"]["sha256"],
                },
                "audit_trail_manifest": "phase5.15e-scenario-b-audit-manifest.json",
                "audit_trail_files": len(audit_manifest),
            },
            "approvals_provisioning": {
                "review_ids": review_ids,
                "review_groups": review_groups,
                "orphan_review_ids": review_orphan_ids,
                "approval_ids": review_approval_ids,
                "review_decision_ids": review_decision_ids,
                "correction_resolution_ids": review_resolution_ids,
                "provisioning_keys": provisioning_keys,
                "counts": {
                    "approvals": review_table_counts["approvals"],
                    "review_decisions": review_table_counts["review_decisions"],
                    "correction_resolutions": review_table_counts["correction_resolutions"],
                    "provisioning_confirmations": len(provisioning_rows),
                },
                "store_files": {
                    "data/review_workflow.db": review_workflow_snapshot["file"]["sha256"],
                    "data/provisioning.db": provisioning_snapshot["file"]["sha256"],
                    "data/review_decisions.db": review_decisions_snapshot["file"]["sha256"],
                },
            },
            "replay": {
                "revision_run_ids": replay_revision_run_ids,
                "clarification_request_ids": replay_clar_ids,
                "revision_keys": [
                    [row[0], row[1]]
                    for row in runs_conn.execute(
                        "SELECT run_id, number FROM revisions WHERE run_id IN (?, ?) "
                        "ORDER BY run_id, number",
                        REPLAY_IDS,
                    )
                ],
            },
            "baseline_pending_owner_decision": {
                "run_ids": sorted(baseline_run_ids),
                "thread_ids": baseline_thread_ids,
                "orphan_operation_run_ids": sorted(baseline_orphan_operation_run_ids),
                "counts": {
                    "runs": run_group_stats.get("baseline", {}).get("runs", 0),
                    "revisions": run_group_stats.get("baseline", {}).get("revisions", 0),
                    "operations_attached": run_group_stats.get("baseline", {}).get("operations", 0),
                    "operations_orphan": sum_counter(
                        child_counters["operations"], baseline_orphan_operation_run_ids
                    ),
                    "threads": len(baseline_thread_ids),
                    "checkpoints": sum(
                        thread_counts.get(item, 0) for item in baseline_thread_ids
                    ),
                    "writes": sum(write_counts.get(item, 0) for item in baseline_thread_ids),
                },
                "note": (
                    "Generated repeatedly by tests/test_eval_baseline.py.  No committed report or "
                    "doc names a baseline-* run id; the committed baseline is docs/eval-baseline.json. "
                    "Kept out of the proposed deletion list because the owner named historical "
                    "baseline records as protected."
                ),
            },
            "workspace_approval_demo_other": {
                "run_ids": sorted(workspace_other_ids),
                "thread_ids": sorted(workspace_other_threads),
                "counts": run_group_stats.get("workspace_demo", {}),
            },
            "workspace_approval_demo_orphan_threads": {
                "thread_ids": workspace_orphan_threads,
                "counts": {
                    "threads": len(workspace_orphan_threads),
                    "checkpoints": sum(
                        thread_counts.get(item, 0) for item in workspace_orphan_threads
                    ),
                    "writes": sum(
                        write_counts.get(item, 0) for item in workspace_orphan_threads
                    ),
                },
            },
            "demo_orphan_threads": {
                "thread_ids": demo_orphan_threads,
                "counts": {
                    "threads": len(demo_orphan_threads),
                    "checkpoints": sum(
                        thread_counts.get(item, 0) for item in demo_orphan_threads
                    ),
                    "writes": sum(write_counts.get(item, 0) for item in demo_orphan_threads),
                },
            },
            "deferred_demo_benchmark_orphan_operations": {
                "operation_run_ids": sorted(other_orphan_operation_run_ids),
                "sessions": dict(other_operation_sessions),
                "counts": {
                    "operations": sum_counter(
                        child_counters["operations"], other_orphan_operation_run_ids
                    )
                },
            },
            "unproven_orphan_operations": {
                "operation_run_ids": sorted(unproven_operation_run_ids),
                "counts": {
                    "operations": sum_counter(
                        child_counters["operations"], unproven_operation_run_ids
                    )
                },
            },
            "anonymous_runs": {"run_ids": sorted(anonymous_run_ids)},
            "dbg_run": {
                "run_ids": sorted(dbg_run_ids),
                "thread_ids": sorted(dbg_threads),
                "counts": {
                    "runs": len(dbg_run_ids),
                    "checkpoints": sum(thread_counts.get(item, 0) for item in dbg_threads),
                    "writes": sum(write_counts.get(item, 0) for item in dbg_threads),
                },
            },
            "all_remaining_after_proposed_cleanup": {
                "run_ids": sorted(run_ids - set(pytest_runs)),
                "thread_ids": sorted(
                    thread_ids
                    - set(pytest_owned_threads)
                    - set(pytest_orphan_threads)
                    - set(incident_threads)
                ),
                "clarification_request_ids": sorted(
                    {
                        row["request_id"]
                        for row in clar_rows
                        if row["request_id"]
                        not in set(sorted_pytest_clar_ids) | set(sorted_orphan_pytest_clar_ids)
                    }
                ),
            },
        }

        # --- owner decisions artifact --------------------------------------------------------
        baseline_stats = protected_ids["baseline_pending_owner_decision"]["counts"]
        owner_decisions = {
            "phase": "5.15E",
            "captured_at": generated_at,
            "decisions": [
                {
                    "id": "approve_future_cleanup_mandate",
                    "question": (
                        "Approve a later write-enabled cleanup mandate for the proposed test-only "
                        "deletion list (6,997 pytest-owned runs plus closures, 1,206 orphan pytest "
                        "checkpoint threads, 13 incident thread residuals and 110 test clarifications)?"
                    ),
                    "recommendation": "yes, with backups retained and post-cleanup integrity checks",
                    "proposed_rows": grand_total_rows,
                },
                {
                    "id": "baseline_records",
                    "question": (
                        "Should the 213 baseline-0/baseline-1 runs and their 300 checkpoint threads be "
                        "kept as historical baseline records or added to a future cleanup?"
                    ),
                    "recommendation": (
                        "They are emitted by tests/test_eval_baseline.py and no report names them; "
                        "treat as test-only after explicit owner confirmation."
                    ),
                    "counts": baseline_stats,
                },
                {
                    "id": "deferred_demo_benchmark_orphans",
                    "question": (
                        "Keep the pre-existing orphan demo/debug/benchmark operations and the 3 demo "
                        "checkpoint threads (including the approval run-6098de66f0a9 thread)?"
                    ),
                    "recommendation": "keep; they are non-test historical/demo evidence",
                    "counts": {
                        "threads": protected_ids["demo_orphan_threads"]["counts"]["threads"]
                        + protected_ids["workspace_approval_demo_orphan_threads"]["counts"][
                            "threads"
                        ],
                        "operations": protected_ids["deferred_demo_benchmark_orphan_operations"][
                            "counts"
                        ]["operations"],
                    },
                },
                {
                    "id": "unproven_orphan_operations",
                    "question": (
                        "Five orphan operation rows dated 2026-11-05 have no checkpoint, artifact or "
                        "run-row provenance.  Keep them out of cleanup?"
                    ),
                    "recommendation": "keep pending evidence; do not delete",
                    "counts": protected_ids["unproven_orphan_operations"]["counts"],
                },
                {
                    "id": "artifact_directories",
                    "question": (
                        "Cleanup only addresses SQLite rows; data/artifacts/run-* directories for "
                        "deleted test runs are outside this proposal."
                    ),
                    "recommendation": "separate owner decision after the SQLite cleanup",
                },
                {
                    "id": "vacuum_or_rebuild",
                    "question": (
                        "Row deletion does not shrink data/checkpoints.db (3.7 GB) or other stores; "
                        "should a later approved cleanup VACUUM or rebuild after verification?"
                    ),
                    "recommendation": "decide after row-level cleanup and a fresh backup",
                },
            ],
        }

        # --- classification rows ------------------------------------------------------------
        classification_rows: list[dict[str, Any]] = []

        def add_classification(
            group: str,
            store: str,
            table: str,
            rows: int,
            classification: str,
            proposed: bool,
            rationale: str,
        ) -> None:
            classification_rows.append(
                {
                    "group": group,
                    "store": store,
                    "table": table,
                    "rows": rows,
                    "classification": classification,
                    "proposed": "yes" if proposed else "no",
                    "rationale": rationale,
                }
            )

        add_classification(
            "incident_residual", "data/checkpoints.db", "checkpoints",
            incident["checkpoints"], "incident-residual", True,
            "13 incident thread IDs (5.14A); exact residual only",
        )
        add_classification(
            "incident_residual", "data/checkpoints.db", "writes",
            incident["writes"], "incident-residual", True,
            "13 incident thread IDs (5.14A); exact residual only",
        )
        for table in ("runs", "revisions", "decisions", "events", "operations"):
            add_classification(
                "pytest_owned_runs", "data/runs.db", table, pytest_run_stats.get(table, 0),
                "test-only-deletable", True, "owner_id pytest-*; no docs/approval linkage",
            )
        add_classification(
            "pytest_owned_checkpoints", "data/checkpoints.db", "checkpoints",
            thread_group_stats["pytest_owned"]["checkpoints"], "test-only-deletable", True,
            "thread ID joins a pytest-owned run; session pytest-*",
        )
        add_classification(
            "pytest_owned_checkpoints", "data/checkpoints.db", "writes",
            thread_group_stats["pytest_owned"]["writes"], "test-only-deletable", True,
            "writes close over the pytest-owned thread IDs",
        )
        add_classification(
            "pytest_orphan_checkpoints", "data/checkpoints.db", "checkpoints",
            thread_group_stats["pytest_orphan"]["checkpoints"], "orphan", True,
            "orphan thread with checkpoint metadata session_id pytest-*",
        )
        add_classification(
            "pytest_orphan_checkpoints", "data/checkpoints.db", "writes",
            thread_group_stats["pytest_orphan"]["writes"], "orphan", True,
            "writes close over orphan pytest thread IDs",
        )
        add_classification(
            "pytest_clarifications", "data/clarifications.db", "clarification_requests",
            len(sorted_pytest_clar_ids), "test-only-deletable", True,
            "rows join pytest-owned runs",
        )
        add_classification(
            "pytest_orphan_clarifications", "data/clarifications.db", "clarification_requests",
            len(sorted_orphan_pytest_clar_ids), "orphan", True,
            "artifact session_id pytest-clarification-demo; no run row",
        )
        add_classification(
            "pytest_orphan_revisions", "data/runs.db", "revisions",
            sum_counter(child_counters["revisions"], pytest_orphan_revision_run_ids),
            "orphan", True, "checkpoint pytest provenance / test-literal run IDs",
        )
        add_classification(
            "pytest_orphan_operations", "data/runs.db", "operations",
            sum_counter(child_counters["operations"], pytest_orphan_operation_run_ids),
            "orphan", True, "checkpoint/artifact pytest provenance; no run row",
        )
        baseline_run_stats = run_group_stats.get("baseline", {})
        for table in ("runs", "revisions", "decisions", "events", "operations"):
            add_classification(
                "baseline_owned_runs", "data/runs.db", table, baseline_run_stats.get(table, 0),
                "needs owner decision", False,
                "owner_id baseline-*; generated by tests/test_eval_baseline.py; deferred",
            )
        for group_name, thread_group in (
            ("baseline_owned_checkpoints", "baseline_owned"),
            ("baseline_orphan_checkpoints", "baseline_orphan"),
        ):
            stats = thread_group_stats[thread_group]
            add_classification(
                group_name, "data/checkpoints.db", "checkpoints", stats["checkpoints"],
                "needs owner decision", False, "baseline session provenance; deferred with baseline",
            )
            add_classification(
                group_name, "data/checkpoints.db", "writes", stats["writes"],
                "needs owner decision", False, "baseline-session writes; deferred with baseline",
            )
        add_classification(
            "baseline_orphan_operations", "data/runs.db", "operations",
            sum_counter(child_counters["operations"], baseline_orphan_operation_run_ids),
            "needs owner decision", False,
            "orphan baseline-session operations; deferred with baseline",
        )
        scenario_a_stats = run_group_stats.get("scenario_a", {})
        for table in ("runs", "revisions", "decisions", "events", "operations"):
            add_classification(
                "scenario_a", "data/runs.db", table, scenario_a_stats.get(table, 0),
                "protected", False, "Scenario A run-0627ffc6a2ac and its revisions",
            )
        add_classification(
            "scenario_a", "data/clarifications.db", "clarification_requests",
            len(scenario_a_clar_ids), "protected", False,
            "9 answered Scenario A clarifications",
        )
        add_classification(
            "scenario_a", "data/checkpoints.db", "checkpoints",
            thread_group_stats["scenario_a"]["checkpoints"], "protected", False,
            "Scenario A checkpoint thread",
        )
        add_classification(
            "scenario_a", "data/checkpoints.db", "writes",
            thread_group_stats["scenario_a"]["writes"], "protected", False,
            "Scenario A checkpoint writes",
        )
        for table, count in (
            ("runs", len(sb_run_rows)),
            ("revisions", len(sb_revisions)),
            ("clarification_requests", len(sb_clarifications)),
        ):
            add_classification(
                "scenario_b", "data/scenario_b_live/"
                + ("runs.db" if table != "clarification_requests" else "clarifications.db"),
                table, count, "protected", False,
                "Scenario B private live store; current Rev 4 snapshot",
            )
        workspace_stats = run_group_stats.get("workspace_demo", {})
        for table in ("runs", "revisions", "decisions", "events", "operations"):
            add_classification(
                "workspace_approval_demo_other", "data/runs.db", table,
                workspace_stats.get(table, 0), "protected", False,
                "workspace-approval-demo history (excluding Scenario A)",
            )
        add_classification(
            "workspace_approval_demo_other", "data/checkpoints.db", "checkpoints",
            thread_group_stats["workspace_demo"]["checkpoints"], "protected", False,
            "workspace-approval-demo checkpoint threads",
        )
        add_classification(
            "workspace_approval_demo_other", "data/checkpoints.db", "writes",
            thread_group_stats["workspace_demo"]["writes"], "protected", False,
            "workspace-approval-demo checkpoint writes",
        )
        add_classification(
            "workspace_approval_demo_orphan_threads", "data/checkpoints.db", "checkpoints",
            protected_ids["workspace_approval_demo_orphan_threads"]["counts"]["checkpoints"],
            "protected", False, "orphan workspace-approval-demo checkpoint threads",
        )
        add_classification(
            "workspace_approval_demo_orphan_threads", "data/checkpoints.db", "writes",
            protected_ids["workspace_approval_demo_orphan_threads"]["counts"]["writes"],
            "protected", False, "orphan workspace-approval-demo writes",
        )
        add_classification(
            "replay", "data/runs.db", "revisions",
            len(protected_ids["replay"]["revision_keys"]), "protected", False,
            "replay-opus and replay-sonnet historical replay revisions",
        )
        add_classification(
            "replay", "data/clarifications.db", "clarification_requests", len(replay_clar_ids),
            "protected", False, "replay-opus and replay-sonnet clarification questions",
        )
        add_classification(
            "approvals_provisioning", "data/review_workflow.db", "approvals",
            review_table_counts["approvals"], "protected", False,
            "3 historical approval records; no pytest markers",
        )
        add_classification(
            "approvals_provisioning", "data/review_workflow.db", "review_decisions",
            review_table_counts["review_decisions"], "protected", False,
            "25 review decisions linked to the 3 approval review ids",
        )
        add_classification(
            "approvals_provisioning", "data/review_workflow.db", "correction_resolutions",
            review_table_counts["correction_resolutions"], "protected", False,
            "25 correction resolutions linked to the 3 approval review ids",
        )
        add_classification(
            "approvals_provisioning", "data/provisioning.db", "provisioning_confirmations",
            len(provisioning_rows), "protected", False,
            "3 provisioning confirmations linked to the 3 approval review ids",
        )
        add_classification(
            "review_decisions_empty", "data/review_decisions.db", "review_decisions", 0,
            "protected", False, "empty store; no test rows",
        )
        add_classification(
            "review_decisions_empty", "data/review_decisions.db", "correction_resolutions", 0,
            "protected", False, "empty store; no test rows",
        )
        anonymous_stats = run_group_stats.get("anonymous", {})
        add_classification(
            "anonymous_runs", "data/runs.db", "runs", anonymous_stats.get("runs", 0),
            "protected", False, "manual anonymous sessions; not test-owned",
        )
        add_classification(
            "anonymous_runs", "data/runs.db", "operations", anonymous_stats.get("operations", 0),
            "protected", False, "operations attached to anonymous demo runs",
        )
        add_classification(
            "dbg_run", "data/runs.db", "runs", run_group_stats.get("dbg", {}).get("runs", 0),
            "needs owner decision", False, "owner dbg; debug/demo run; not deleted",
        )
        add_classification(
            "dbg_run", "data/runs.db", "revisions",
            run_group_stats.get("dbg", {}).get("revisions", 0), "needs owner decision", False,
            "dbg run revisions; not deleted",
        )
        add_classification(
            "dbg_run", "data/checkpoints.db", "checkpoints",
            thread_group_stats.get("dbg", {}).get("checkpoints", 0), "needs owner decision",
            False, "dbg checkpoint thread; not deleted",
        )
        add_classification(
            "dbg_run", "data/checkpoints.db", "writes",
            thread_group_stats.get("dbg", {}).get("writes", 0), "needs owner decision", False,
            "dbg checkpoint writes; not deleted",
        )
        add_classification(
            "demo_orphan_threads", "data/checkpoints.db", "checkpoints",
            sum(thread_counts.get(item, 0) for item in demo_orphan_threads),
            "needs owner decision", False, "demo-1797513336 orphan checkpoint thread",
        )
        add_classification(
            "demo_orphan_threads", "data/checkpoints.db", "writes",
            sum(write_counts.get(item, 0) for item in demo_orphan_threads),
            "needs owner decision", False, "demo-1797513336 orphan checkpoint writes",
        )
        add_classification(
            "demo_benchmark_orphan_operations", "data/runs.db", "operations",
            protected_ids["deferred_demo_benchmark_orphan_operations"]["counts"]["operations"],
            "needs owner decision", False,
            "capacity/demo/debug orphan operations; keep pending owner decision",
        )
        add_classification(
            "unproven_orphan_operations", "data/runs.db", "operations",
            protected_ids["unproven_orphan_operations"]["counts"]["operations"],
            "needs owner decision", False,
            "5 early orphan operation rows without provenance; keep",
        )

        # --- store inventory CSV rows -------------------------------------------------------
        inventory_rows: list[dict[str, Any]] = []
        for rel, snapshot in store_data.items():
            for table, entry in snapshot["tables"].items():
                inventory_rows.append(
                    {
                        "store": rel,
                        "table": table,
                        "rows": entry["rows"],
                        "file_bytes": snapshot["file"]["bytes"],
                        "file_sha256": snapshot["file"]["sha256"],
                        "schema_sha256": snapshot["schema_sha256"],
                        "internal": "no",
                    }
                )
            for table, rows in snapshot.get("internal_tables", {}).items():
                inventory_rows.append(
                    {
                        "store": rel,
                        "table": table,
                        "rows": rows,
                        "file_bytes": snapshot["file"]["bytes"],
                        "file_sha256": snapshot["file"]["sha256"],
                        "schema_sha256": snapshot["schema_sha256"],
                        "internal": "yes",
                    }
                )

        # --- orphan summary rows ------------------------------------------------------------
        orphan_rows: list[dict[str, Any]] = []

        def add_orphan(
            store: str,
            table: str,
            category: str,
            root_count: int,
            rows: int,
            classification: str,
            proposed: bool,
            evidence: str,
        ) -> None:
            orphan_rows.append(
                {
                    "store": store,
                    "table": table,
                    "category": category,
                    "root_count": root_count,
                    "rows": rows,
                    "classification": classification,
                    "proposed": "yes" if proposed else "no",
                    "evidence": evidence,
                }
            )

        add_orphan(
            "data/runs.db", "revisions", "pytest", len(pytest_orphan_revision_run_ids),
            sum_counter(child_counters["revisions"], pytest_orphan_revision_run_ids),
            "orphan", True, "pytest checkpoint/test-literal provenance",
        )
        add_orphan(
            "data/runs.db", "revisions", "replay", len(replay_revision_run_ids),
            sum_counter(child_counters["revisions"], replay_revision_run_ids),
            "protected", False, "replay-opus/replay-sonnet",
        )
        for category, ids in (
            ("pytest", pytest_orphan_operation_run_ids),
            ("baseline", baseline_orphan_operation_run_ids),
            ("demo_benchmark", other_orphan_operation_run_ids),
            ("unproven", unproven_operation_run_ids),
        ):
            classification = {
                "pytest": "orphan",
                "baseline": "needs owner decision",
                "demo_benchmark": "needs owner decision",
                "unproven": "needs owner decision",
            }[category]
            add_orphan(
                "data/runs.db", "operations", category, len(ids),
                sum_counter(child_counters["operations"], ids), classification, category == "pytest",
                {
                    "pytest": "checkpoint/artifact pytest provenance",
                    "baseline": "baseline session provenance; deferred",
                    "demo_benchmark": "capacity/demo/debug orphan sessions; deferred",
                    "unproven": "no provenance; keep",
                }[category],
            )
        for category, group in (
            ("incident", "incident"),
            ("pytest", "pytest_orphan"),
            ("baseline", "baseline_orphan"),
            ("demo_benchmark", "other_orphan"),
        ):
            stats = thread_group_stats[group]
            classification = {
                "incident": "incident-residual",
                "pytest": "orphan",
                "baseline": "needs owner decision",
                "demo_benchmark": "needs owner decision",
            }[category]
            add_orphan(
                "data/checkpoints.db", "checkpoints", category, stats["threads"],
                stats["checkpoints"], classification, category in {"incident", "pytest"},
                "checkpoint thread has no runs row; session metadata used",
            )
            add_orphan(
                "data/checkpoints.db", "writes", category, stats["threads"], stats["writes"],
                classification, category in {"incident", "pytest"},
                "checkpoint thread has no runs row; session metadata used",
            )
        add_orphan(
            "data/clarifications.db", "clarification_requests", "pytest",
            len(sorted_orphan_pytest_clar_ids), len(sorted_orphan_pytest_clar_ids), "orphan", True,
            "artifact session_id pytest-clarification-demo",
        )
        add_orphan(
            "data/clarifications.db", "clarification_requests", "replay",
            len({row["run_id"] for row in clar_rows if row["request_id"] in set(replay_clar_ids)}),
            len(replay_clar_ids), "protected", False, "replay-opus/replay-sonnet",
        )
        approval_orphan_rows = sum(
            count for review_id, count in review_id_counts["approvals"].items()
            if review_id in review_orphan_ids
        )
        add_orphan(
            "data/review_workflow.db", "approvals", "approval-provisioning",
            len(review_orphan_ids), approval_orphan_rows, "protected", False,
            "orphan review id run-6098de66f0a9 is a real approval record",
        )
        add_orphan(
            "data/provisioning.db", "provisioning_confirmations", "approval-provisioning",
            len(review_orphan_ids),
            sum(1 for row in provisioning_rows if row["run_id"] in review_orphan_ids),
            "protected", False, "orphan review id run-6098de66f0a9 has a provisioning record",
        )
        add_orphan(
            "data/runs.db", "decisions", "none", 0, 0, "none", False,
            "no orphan decision rows",
        )
        add_orphan(
            "data/runs.db", "events", "none", 0, 0, "none", False, "no orphan event rows",
        )

        # --- report-friendly summary ---------------------------------------------------------
        counts_match = {
            rel: {
                table: store_data[rel]["tables"].get(table, {}).get("rows") == expected
                for table, expected in tables.items()
            }
            for rel, tables in EXPECTED_5_14A.items()
        }
        counts_match_5_14a = all(all(checks.values()) for checks in counts_match.values())
        inventory = {
            "phase": "5.15E",
            "generated_at": generated_at,
            "scope": {
                "working_stores": list(STORES),
                "sqlite_magic_files": magic,
                "sidecars_at_inventory": {
                    rel: store_data[rel]["file"]["sidecars"] for rel in STORES
                },
                "scenario_b_audit_trail": {
                    "path": str(SCENARIO_B_AUDIT_TRAIL.relative_to(DATA.parent)),
                    "files": len(audit_manifest),
                    "bytes": sum(item["bytes"] for item in audit_manifest),
                },
            },
            "stores": store_data,
            "counts_match_5_14a": counts_match,
            "counts_match_5_14a_all": counts_match_5_14a,
            "run_groups": {
                group: {"run_ids": ids, "counts": run_group_stats[group]}
                for group, ids in run_groups.items()
            },
            "thread_groups": {
                group: {"thread_ids": ids, "counts": thread_group_stats[group]}
                for group, ids in thread_groups.items()
            },
            "clarification_groups": {
                group: {
                    "request_ids": ids,
                    "rows": len(ids),
                    "run_ids": sorted(
                        {
                            row["run_id"]
                            for row in clar_rows
                            if row["request_id"] in set(ids)
                        }
                    ),
                }
                for group, ids in clarification_groups.items()
            },
            "orphan_summary": orphan_rows,
            "orphan_provenance": {
                "revision": {
                    "rows_by_class": orphan_revision_rows,
                    "run_ids_by_class": dict(orphan_revision_ids_by_class.items()),
                },
                "operation": {
                    "rows_by_class": orphan_operation_rows,
                    "run_ids_by_class": dict(orphan_operation_ids_by_class.items()),
                    "other_sessions": dict(other_operation_sessions),
                },
                "clarification": {
                    "rows": sum(1 for row in clar_rows if row["run_id"] not in run_ids),
                    "run_count": len(orphan_clarification_run_ids),
                    "run_ids": sorted(orphan_clarification_run_ids),
                    "pytest_rows": len(sorted_orphan_pytest_clar_ids),
                    "replay_rows": len(replay_clar_ids),
                },
                "checkpoint_threads": orphan_thread_group_stats,
                "session_conflicts": session_conflicts,
            },
            "incident_ids": list(INCIDENT_IDS),
            "incident_checks": {
                "rows": incident_counts,
                "expected_checkpoints": 107,
                "expected_writes": 1114,
                "matches_5_14a": incident_counts["checkpoints"] == 107
                and incident_counts["writes"] == 1114,
                "only_checkpoint_residual": all(
                    value == 0
                    for key, value in incident_counts.items()
                    if key not in {"checkpoints", "writes"}
                ),
            },
            "scenario_b": {
                "runs": sb_run_rows,
                "revision_count": len(sb_revisions),
                "revision_numbers": [row["number"] for row in sb_revisions],
                "revision_statuses": [row["status"] for row in sb_revisions],
                "clarification_count": len(sb_clarifications),
                "clarification_statuses": dict(
                    Counter(row["status"] for row in sb_clarifications)
                ),
                "clarification_run_ids": sorted(sb_clar_run_ids),
                "revision_run_ids": sorted(sb_revision_run_ids),
                "audit_trail_files": len(audit_manifest),
                "audit_trail_bytes": sum(item["bytes"] for item in audit_manifest),
            },
            "review_provisioning": {
                "review_ids": review_ids,
                "review_groups": review_groups,
                "orphan_review_ids": review_orphan_ids,
                "review_id_counts": review_id_counts,
                "provisioning_rows": len(provisioning_rows),
                "provisioning_run_ids": sorted({row["run_id"] for row in provisioning_rows}),
                "text_markers": review_markers,
                "review_decisions_db_tables": store_data["data/review_decisions.db"]["tables"],
                "internal_tables": {
                    "data/review_workflow.db": store_data["data/review_workflow.db"][
                        "internal_tables"
                    ],
                    "data/review_decisions.db": store_data["data/review_decisions.db"][
                        "internal_tables"
                    ],
                },
            },
            "classification_rows": classification_rows,
            "proposed_deletion": {
                "groups": proposed_groups,
                "group_rows": deletion_group_rows,
                "table_totals": {
                    store: dict(tables) for store, tables in table_totals.items()
                },
                "grand_total_rows": grand_total_rows,
                "expected_remaining": expected_remaining,
            },
            "protected_ids_artifact": "phase5.15e-protected-ids.json",
            "owner_decisions_artifact": "phase5.15e-owner-decisions.json",
            "notes": [
                "No working store was opened read-write in this phase.",
                "Clarification orphan rows with replay-* run ids are Phase 5.2 replay records and are protected.",
                "data/checkpoints.db is WAL-mode; every connection used mode=ro&immutable=1.",
            ],
        }

        # --- write artifacts -----------------------------------------------------------------
        write_json(DOCS / "phase5.15e-inventory.json", inventory)
        write_json(DOCS / "phase5.15e-proposed-deletions.json", {
            "phase": "5.15E",
            "generated_at": generated_at,
            "groups": proposed_groups,
            "group_rows": deletion_group_rows,
            "table_totals": {store: dict(tables) for store, tables in table_totals.items()},
            "grand_total_rows": grand_total_rows,
            "expected_remaining": expected_remaining,
            "note": (
                "Proposed only.  IDs are roots; child-table closure is defined by the listed key "
                "column and SQL predicate.  Protected IDs are in phase5.15e-protected-ids.json."
            ),
        })
        write_json(DOCS / "phase5.15e-protected-ids.json", protected_ids)
        write_json(DOCS / "phase5.15e-owner-decisions.json", owner_decisions)
        write_json(DOCS / "phase5.15e-scenario-b-audit-manifest.json", {
            "phase": "5.15E",
            "generated_at": generated_at,
            "root": "data/scenario_b_live/audit-trail",
            "files": audit_manifest,
        })
        write_json(DOCS / "phase5.15e-store-hashes-start.json", {
            "phase": "5.15E",
            "captured_at": generated_at,
            "stores": store_data,
        })
        write_csv(
            DOCS / "phase5.15e-store-inventory.csv",
            inventory_rows,
            ["store", "table", "rows", "file_bytes", "file_sha256", "schema_sha256", "internal"],
        )
        write_csv(
            DOCS / "phase5.15e-classification.csv",
            classification_rows,
            ["group", "store", "table", "rows", "classification", "proposed", "rationale"],
        )
        write_csv(
            DOCS / "phase5.15e-orphan-rows.csv",
            orphan_rows,
            [
                "store", "table", "category", "root_count", "rows", "classification", "proposed",
                "evidence",
            ],
        )
        deletion_counts = []
        for group, payload in proposed_groups.items():
            for item in payload["targets"]:
                deletion_counts.append(
                    {
                        "group": group,
                        "classification": payload["classification"],
                        "store": item["store"],
                        "table": item["table"],
                        "rows": item["rows"],
                    }
                )
        write_csv(
            DOCS / "phase5.15e-proposed-deletion-counts.csv",
            deletion_counts,
            ["group", "classification", "store", "table", "rows"],
        )
        deletion_roots = [
            {
                "group": group,
                "store": item["store"],
                "table": item["table"],
                "key_column": item["key_column"],
                "root_id": root_id,
            }
            for group, payload in proposed_groups.items()
            for item in payload["targets"]
            for root_id in item["ids"]
        ]
        write_csv(
            DOCS / "phase5.15e-proposed-deletion-roots.csv",
            deletion_roots,
            ["group", "store", "table", "key_column", "root_id"],
        )

        print(f"inventory generated_at={generated_at}")
        print(f"stores={len(store_data)} sqlite_magic_files={len(magic)}")
        print(f"counts_match_5_14a={counts_match_5_14a}")
        print(f"incident_counts={incident_counts} matches={inventory['incident_checks']['matches_5_14a']}")
        print(f"run_groups={ {g: s['runs'] for g, s in run_group_stats.items()} }")
        print(
            f"orphan_threads={orphan_thread_group_stats} "
            f"orphan_rev_rows={orphan_revision_rows} orphan_op_rows={orphan_operation_rows}"
        )
        print(
            f"clar_groups={ {g: len(ids) for g, ids in clarification_groups.items()} } "
            f"review_ids={review_ids} markers={review_markers}"
        )
        print(f"proposed_group_rows={deletion_group_rows}")
        print(f"proposed_total_rows={grand_total_rows}")
        print(f"classification_rows={len(classification_rows)} orphan_rows={len(orphan_rows)}")
        return 0
    finally:
        for connection in connections.values():
            connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
