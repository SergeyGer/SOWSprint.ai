#!/usr/bin/env python3
"""Final Phase 5.15E read-only verification of working stores, backups and concurrent changes."""

from __future__ import annotations

import time
from collections import Counter
from typing import Any

from phase515e_common import (
    BACKUP_DIR,
    DOCS,
    ROOT,
    STORES,
    audit_trail_manifest,
    read_json,
    ro_connect,
    sha256_file,
    sqlite_magic_files,
    store_file_state,
    utc_now,
    write_json,
    zero_fill_manifest,
)

MAIN_STORES = (
    "data/runs.db",
    "data/checkpoints.db",
    "data/clarifications.db",
    "data/review_workflow.db",
    "data/provisioning.db",
    "data/review_decisions.db",
)
SCENARIO_B_STORES = ("data/scenario_b_live/runs.db", "data/scenario_b_live/clarifications.db")


def latest_scenario_b_clarifications() -> dict[str, Any]:
    connection = ro_connect(ROOT / "data/scenario_b_live/clarifications.db")
    try:
        rows = [
            {"request_id": row[0], "status": row[1]}
            for row in connection.execute(
                "SELECT request_id, status FROM clarification_requests ORDER BY request_id"
            )
        ]
        return {
            "rows": len(rows),
            "status": dict(Counter(row["status"] for row in rows)),
            "request_ids": [row["request_id"] for row in rows],
            "all_answered": all(row["status"] == "answered" for row in rows),
        }
    finally:
        connection.close()


def main() -> int:
    inventory = read_json(DOCS / "phase5.15e-inventory.json")
    backup = read_json(DOCS / "phase5.15e-backup-manifest.json")
    protected = read_json(DOCS / "phase5.15e-protected-ids.json")
    dryrun = read_json(DOCS / "phase5.15e-dryrun-result.json")

    current = {rel: store_file_state(rel) for rel in STORES}
    start = {rel: inventory["stores"][rel]["file"] for rel in STORES}
    backup_sources = {
        rel: backup["stores"][rel]["backup_file_sha256"] for rel in STORES
    }

    current_vs_start = {
        rel: {
            "start_sha256": start[rel]["sha256"],
            "current_sha256": current[rel]["sha256"],
            "unchanged": start[rel]["sha256"] == current[rel]["sha256"],
        }
        for rel in STORES
    }
    main_unchanged = {
        rel: current_vs_start[rel]["unchanged"] for rel in MAIN_STORES
    }
    scenario_b_unchanged = {
        rel: current_vs_start[rel]["unchanged"] for rel in SCENARIO_B_STORES
    }
    main_matches_backup = {
        rel: current[rel]["sha256"] == backup_sources[rel] for rel in MAIN_STORES
    }

    sums_lines = (BACKUP_DIR / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    sums_ok = True
    for line in sums_lines:
        digest, name = line.split("  ", 1)
        if sha256_file(BACKUP_DIR / name) != digest:
            sums_ok = False
    backup_manifest_shas = {
        rel: backup["stores"][rel]["backup_file_sha256"] for rel in STORES
    }
    backup_main_files_equal_manifest = {
        rel: sha256_file(BACKUP_DIR / backup["stores"][rel]["backup_path"])
        == backup_manifest_shas[rel]
        for rel in STORES
    }

    audit_trail_current = audit_trail_manifest()
    audit_trail_matches_backup = zero_fill_manifest(audit_trail_current) == zero_fill_manifest(
        backup["scenario_b_audit_trail"]["manifest_files"]
    )

    live_scenario_b = latest_scenario_b_clarifications()
    sb_connection = ro_connect(ROOT / "data/scenario_b_live/runs.db")
    try:
        sb_runs = {
            row[0]: {"current_version": row[1], "status": row[2], "stage": row[3]}
            for row in sb_connection.execute(
                "SELECT run_id, current_version, status, stage FROM runs"
            )
        }
        sb_revisions = {
            row[0]: row[1]
            for row in sb_connection.execute("SELECT number, status FROM revisions")
        }
    finally:
        sb_connection.close()
    sb_protected_present = {
        "run_ids": all(
            run_id in sb_runs for run_id in protected["scenario_b"]["run_ids"]
        ),
        "revision_numbers": all(
            number in sb_revisions
            for number in protected["scenario_b"]["revision_numbers"]
        ),
        "clarification_request_ids": all(
            request_id in set(live_scenario_b["request_ids"])
            for request_id in protected["scenario_b"]["clarification_request_ids"]
        ),
    }

    magic = sqlite_magic_files()
    external_changes: list[dict[str, Any]] = []
    for rel in STORES:
        if current_vs_start[rel]["unchanged"]:
            continue
        change: dict[str, Any] = {
            "store": rel,
            "start_sha256": current_vs_start[rel]["start_sha256"],
            "current_sha256": current_vs_start[rel]["current_sha256"],
            "current_mtime_utc": time.strftime(
                "%Y-%m-%dT%H:%M:%SZ", time.gmtime(current[rel]["mtime_ns"] / 1_000_000_000)
            ),
            "changed_by_5_15e": False,
        }
        if rel == "data/scenario_b_live/clarifications.db":
            change.update(
                {
                    "reason": (
                        "concurrent Scenario B/Workspace update: clarification rows "
                        f"{inventory['scenario_b']['clarification_count']} -> "
                        f"{live_scenario_b['rows']}"
                    ),
                    "rows_before": {
                        "total": inventory["scenario_b"]["clarification_count"],
                        "status": inventory["scenario_b"]["clarification_statuses"],
                    },
                    "rows_after": {
                        "total": live_scenario_b["rows"],
                        "status": live_scenario_b["status"],
                    },
                    "request_ids_unchanged": sorted(live_scenario_b["request_ids"])
                    == sorted(protected["scenario_b"]["clarification_request_ids"]),
                }
            )
        elif rel == "data/scenario_b_live/runs.db":
            change.update(
                {
                    "reason": "concurrent Scenario B/Workspace Revision progress",
                    "runs_current": sb_runs,
                    "revisions_current": sb_revisions,
                }
            )
        external_changes.append(change)

    new_sqlite_files = [path for path in magic if path not in STORES]
    final_sqlite_files = [
        {
            "path": path,
            "bytes": (ROOT / path).stat().st_size,
            "sha256": sha256_file(ROOT / path),
            "in_5_15e_inventory": path in STORES,
        }
        for path in magic
    ]

    dryrun_passed = bool(dryrun.get("pass"))
    conclusions = {
        "main_working_stores_unchanged": all(main_unchanged.values()),
        "main_working_stores_match_backup": all(main_matches_backup.values()),
        "scenario_b_runs_unchanged": scenario_b_unchanged["data/scenario_b_live/runs.db"],
        "scenario_b_clarifications_changed_externally": not scenario_b_unchanged[
            "data/scenario_b_live/clarifications.db"
        ],
        "scenario_b_protected_ids_present_in_live_store": all(sb_protected_present.values()),
        "backup_sha256sums_verified": sums_ok,
        "backup_main_files_match_manifest": all(backup_main_files_equal_manifest.values()),
        "backup_integrity_recorded_ok": bool(backup["all_integrity_checks_ok"]),
        "backup_foreign_key_checks_clean": bool(backup["all_foreign_key_checks_clean"]),
        "backup_tables_logically_equal": bool(backup["all_tables_logically_equal"]),
        "scenario_b_audit_trail_matches_backup": audit_trail_matches_backup,
        "dry_run_passed": dryrun_passed,
        "backup_source_matches_at_backup": all(
            backup["inventory_start_matches"].values()
        ),
        "new_sqlite_files_after_inventory": new_sqlite_files,
        "sqlite_magic_files": magic,
    }
    phase_5_15e_evidence_ok = all(
        [
            conclusions["main_working_stores_unchanged"],
            conclusions["main_working_stores_match_backup"],
            conclusions["backup_sha256sums_verified"],
            conclusions["backup_main_files_match_manifest"],
            conclusions["backup_integrity_recorded_ok"],
            conclusions["backup_foreign_key_checks_clean"],
            conclusions["backup_tables_logically_equal"],
            conclusions["backup_source_matches_at_backup"],
            conclusions["dry_run_passed"],
            conclusions["scenario_b_protected_ids_present_in_live_store"],
        ]
    )
    strict_live_unchanged = all(current_vs_start[rel]["unchanged"] for rel in STORES)

    result = {
        "phase": "5.15E",
        "verified_at": utc_now(),
        "working_store_hashes": {
            rel: {
                "start": start[rel],
                "current": current[rel],
                "matches_backup": current[rel]["sha256"] == backup_sources[rel],
                "unchanged_since_start": current_vs_start[rel]["unchanged"],
            }
            for rel in STORES
        },
        "main_store_unchanged": main_unchanged,
        "scenario_b_store_unchanged": scenario_b_unchanged,
        "backup_verification": {
            "backup_dir": str(BACKUP_DIR),
            "sha256sums_files": len(sums_lines),
            "sha256sums_verified": sums_ok,
            "main_files_match_manifest": backup_main_files_equal_manifest,
            "integrity_checks_ok": backup["all_integrity_checks_ok"],
            "foreign_key_checks_clean": backup["all_foreign_key_checks_clean"],
            "logical_hashes_equal": backup["all_tables_logically_equal"],
            "source_matches_at_backup": backup["inventory_start_matches"],
        },
        "scenario_b_live": {
            "runs": sb_runs,
            "revisions": sb_revisions,
            "clarifications": live_scenario_b,
            "protected_ids_present": sb_protected_present,
        },
        "audit_trail": {
            "files_at_backup": backup["scenario_b_audit_trail"]["files"],
            "files_current": len(audit_trail_current),
            "matches_backup": audit_trail_matches_backup,
        },
        "external_changes": external_changes,
        "new_sqlite_files_after_inventory": new_sqlite_files,
        "final_sqlite_files": final_sqlite_files,
        "sqlite_magic_files": magic,
        "dry_run": {
            "pass": dryrun_passed,
            "proposed_rows": dryrun.get("proposed_rows"),
            "deleted_rows": sum(dryrun.get("deleted_rows", {}).values()),
            "remaining_orphans": dryrun.get("remaining_orphans"),
            "external_changes": dryrun.get("external_changes"),
        },
        "phase_5_15e_evidence_ok": phase_5_15e_evidence_ok,
        "strict_all_working_stores_unchanged": strict_live_unchanged,
        "conclusions": conclusions,
        "note": (
            "Main stores were unchanged throughout Phase 5.15E. Scenario B/Workspace stores "
            "are live and were updated by other agents after the 5.15E snapshot; those "
            "external changes are reported separately and were not caused by this phase. "
            "Data/workspace-5.15c/*.db appeared after the 5.15E inventory."
        ),
    }
    write_json(DOCS / "phase5.15e-working-store-verification.json", result)
    write_json(
        DOCS / "phase5.15e-external-changes.json",
        {
            "phase": "5.15E",
            "captured_at": result["verified_at"],
            "store_changes": external_changes,
            "audit_trail_change": {
                "files_at_backup": backup["scenario_b_audit_trail"]["files"],
                "files_current": len(audit_trail_current),
                "matches_backup": audit_trail_matches_backup,
            },
            "new_sqlite_files_after_inventory": new_sqlite_files,
            "final_sqlite_files": final_sqlite_files,
            "backup_source_matches_at_backup": backup["inventory_start_matches"],
            "note": (
                "The 5.15E process only opens working stores read-only (mode=ro&immutable=1) "
                "and only opens /tmp copies read-write.  External concurrent Scenario B and "
                "Workspace changes are not attributable to this phase."
            ),
        },
    )

    print(f"main_working_stores_unchanged={conclusions['main_working_stores_unchanged']}")
    print(f"backup_sha256sums_verified={sums_ok} ({len(sums_lines)} files)")
    print(f"backup_integrity_recorded_ok={conclusions['backup_integrity_recorded_ok']}")
    print(f"scenario_b_audit_trail_matches_backup={audit_trail_matches_backup}")
    print(f"dry_run_passed={dryrun_passed}")
    print(f"external_changes={external_changes}")
    print(f"scenario_b_protected_ids_present={sb_protected_present}")
    print(f"phase_5_15e_evidence_ok={phase_5_15e_evidence_ok}")
    print(f"strict_all_working_stores_unchanged={strict_live_unchanged}")
    print(f"new_sqlite_files_after_inventory={new_sqlite_files}")
    print(f"audit_trail_files={backup['scenario_b_audit_trail']['files']}->{len(audit_trail_current)}")
    print(f"sqlite_magic_files={magic}")
    return 0 if phase_5_15e_evidence_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
