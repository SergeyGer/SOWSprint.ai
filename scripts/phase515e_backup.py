#!/usr/bin/env python3
"""Phase 5.15E backup of every working SQLite store, outside the git checkout.

The backup is a byte-for-byte snapshot (plus empty WAL/SHM companions when present), recorded
with SHA-256, table-level logical hashes and SQLite integrity checks.  Working stores are opened
only through ``mode=ro&immutable=1``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from phase515e_common import (
    BACKUP_DIR,
    BACKUP_NAMES,
    DOCS,
    ROOT,
    SCENARIO_B_AUDIT_TRAIL,
    STORES,
    audit_trail_manifest,
    copy_audit_trail,
    copy_store_with_sidecars,
    read_json,
    ro_connect,
    sha256_file,
    sidecar_state,
    store_snapshot,
    table_names,
    utc_now,
    write_json,
    zero_fill_manifest,
)


def sqlite_checks(path: Path) -> dict[str, Any]:
    conn = ro_connect(path)
    try:
        integrity = [row[0] for row in conn.execute("PRAGMA integrity_check")]
        foreign_keys = [list(row) for row in conn.execute("PRAGMA foreign_key_check")]
        tables = table_names(conn)
        return {
            "integrity_check": integrity,
            "integrity_ok": integrity == ["ok"],
            "foreign_key_check": foreign_keys,
            "foreign_key_rows": len(foreign_keys),
            "tables": tables,
        }
    finally:
        conn.close()


def main() -> int:
    started_at = utc_now()
    if BACKUP_DIR.exists() and any(BACKUP_DIR.iterdir()):
        raise RuntimeError(
            f"backup directory is not empty: {BACKUP_DIR}; refusing to overwrite an existing backup"
        )
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    inventory_start_path = DOCS / "phase5.15e-store-hashes-start.json"
    inventory_start = read_json(inventory_start_path) if inventory_start_path.exists() else None

    print("taking source snapshots (file, schema and logical hashes)", flush=True)
    source_snapshots = {
        rel: store_snapshot(rel, include_logical=True)
        for rel in STORES
    }

    # Scenario B audit trail is protected evidence, not a SQLite store; back it up as well.
    audit_trail_source_before = audit_trail_manifest(SCENARIO_B_AUDIT_TRAIL)
    backup_audit_trail = BACKUP_DIR / "scenario_b_live-audit-trail"
    copy_audit_trail(backup_audit_trail)
    audit_trail_source_after = audit_trail_manifest(SCENARIO_B_AUDIT_TRAIL)
    audit_trail_backup = audit_trail_manifest(backup_audit_trail)
    audit_trail_unchanged = (
        zero_fill_manifest(audit_trail_source_before)
        == zero_fill_manifest(audit_trail_source_after)
    )
    audit_trail_copied_equal = (
        zero_fill_manifest(audit_trail_source_before)
        == zero_fill_manifest(audit_trail_backup)
    )
    if not audit_trail_unchanged or not audit_trail_copied_equal:
        raise RuntimeError(
            "Scenario B audit trail changed during backup or differs from its copy; "
            "do not treat this backup as verified"
        )

    stores: dict[str, Any] = {}
    for rel in STORES:
        source_path = ROOT / rel
        backup_name = BACKUP_NAMES[rel]
        backup_path = BACKUP_DIR / backup_name
        source_before = sha256_file(source_path)
        source_snapshot = source_snapshots[rel]
        if source_snapshot["file"]["sha256"] != source_before:
            raise RuntimeError(f"{rel} changed after its source snapshot; aborting backup")
        print(f"copying {rel} -> {backup_name}", flush=True)
        copy_store_with_sidecars(source_path, backup_path)
        source_after = sha256_file(source_path)
        backup_sha = sha256_file(backup_path)
        if source_before != source_after:
            raise RuntimeError(f"{rel} changed while being copied; refusing to certify backup")
        if backup_sha != source_before:
            raise RuntimeError(f"backup copy of {rel} does not match the source SHA-256")

        sidecars_before = sidecar_state(source_path)
        backup_snapshot = store_snapshot(
            backup_name, include_logical=True, root=BACKUP_DIR
        )
        integrity = sqlite_checks(backup_path)
        if not integrity["integrity_ok"]:
            raise RuntimeError(f"backup integrity_check failed for {backup_name}: {integrity}")
        if integrity["foreign_key_rows"]:
            raise RuntimeError(f"backup foreign_key_check failed for {backup_name}: {integrity}")
        if source_snapshot["schema_sha256"] != backup_snapshot["schema_sha256"]:
            raise RuntimeError(f"schema mismatch between source and backup for {rel}")

        table_checks: dict[str, Any] = {}
        for table, source_entry in source_snapshot["tables"].items():
            backup_entry = backup_snapshot["tables"].get(table)
            if backup_entry is None:
                raise RuntimeError(f"backup for {rel} is missing table {table}")
            match = (
                source_entry["rows"] == backup_entry["rows"]
                and source_entry["logical_sha256"] == backup_entry["logical_sha256"]
            )
            if not match:
                raise RuntimeError(f"logical hash mismatch for {rel} table {table}")
            table_checks[table] = {
                "source_rows": source_entry["rows"],
                "backup_rows": backup_entry["rows"],
                "source_logical_sha256": source_entry["logical_sha256"],
                "backup_logical_sha256": backup_entry["logical_sha256"],
                "match": match,
            }

        sidecars_after = sidecar_state(source_path)
        if sidecars_before != sidecars_after:
            raise RuntimeError(f"sidecars changed during backup for {rel}")
        stores[rel] = {
            "source_path": rel,
            "backup_path": backup_name,
            "source_file": source_snapshot["file"],
            "backup_file": backup_snapshot["file"],
            "source_file_sha256_before": source_before,
            "source_file_sha256_after": source_after,
            "backup_file_sha256": backup_sha,
            "source_unchanged_during_copy": source_before == source_after,
            "backup_equals_source": backup_sha == source_before,
            "source_sidecars": sidecars_before,
            "backup_sidecars": backup_snapshot["file"]["sidecars"],
            "schema_sha256": source_snapshot["schema_sha256"],
            "schema_matches": source_snapshot["schema_sha256"] == backup_snapshot["schema_sha256"],
            "user_version": source_snapshot["user_version"],
            "tables": table_checks,
            "integrity_check": integrity["integrity_check"],
            "integrity_ok": integrity["integrity_ok"],
            "foreign_key_check_rows": integrity["foreign_key_rows"],
            "matches_inventory_start": (
                None
                if inventory_start is None
                else inventory_start["stores"][rel]["file"]["sha256"] == source_before
            ),
        }
        print(
            f"  verified {rel}: file={source_before[:16]}... tables={len(table_checks)} "
            f"integrity={integrity['integrity_check']} foreign_keys={integrity['foreign_key_rows']}",
            flush=True,
        )

    backup_created_at = utc_now()
    manifest = {
        "phase": "5.15E",
        "created_at": backup_created_at,
        "started_at": started_at,
        "backup_dir": str(BACKUP_DIR),
        "source_root": str(ROOT),
        "stores": stores,
        "scenario_b_audit_trail": {
            "source_path": "data/scenario_b_live/audit-trail",
            "backup_path": "scenario_b_live-audit-trail",
            "files": len(audit_trail_backup),
            "bytes": sum(item["bytes"] for item in audit_trail_backup),
            "source_unchanged_during_copy": audit_trail_unchanged,
            "backup_equals_source": audit_trail_copied_equal,
            "manifest_files": audit_trail_backup,
        },
        "all_store_backups_equal_source": all(
            entry["backup_equals_source"] for entry in stores.values()
        ),
        "all_integrity_checks_ok": all(entry["integrity_ok"] for entry in stores.values()),
        "all_foreign_key_checks_clean": all(
            entry["foreign_key_check_rows"] == 0 for entry in stores.values()
        ),
        "all_tables_logically_equal": all(
            all(table["match"] for table in entry["tables"].values())
            for entry in stores.values()
        ),
        "inventory_start_matches": {
            rel: entry["matches_inventory_start"] for rel, entry in stores.items()
        },
        "sha256sums": "SHA256SUMS",
        "notes": [
            "No working store was restored, overwritten or opened read-write.",
            "Every source WAL was verified empty before copying; byte-for-byte copies are complete.",
            "Backup files include the source's -wal/-shm companions when present; restore should "
            "prefer the main file and discard stale sidecars (see the report recovery steps).",
            "Scenario B live stores and audit trail were backed up read-only; current Rev 4.",
        ],
    }
    write_json(BACKUP_DIR / "phase5.15e-backup-manifest.json", manifest)
    write_json(DOCS / "phase5.15e-backup-manifest.json", manifest)

    readme = """# Phase 5.15E SQLite backups (outside git checkout)

Created 2026-12-26 for Phase 5.15E. These files are not tracked by git.

No working store was restored, overwritten or modified by the backup procedure.

## Store copies

| Source | Backup |
|---|---|
""" + "\n".join(
        f"| `{rel}` | `{entry['backup_path']}` |" for rel, entry in stores.items()
    ) + """

## Verification

- Byte-for-byte source SHA-256 equals backup SHA-256 for every store.
- Every backup opens and passes `PRAGMA integrity_check` and `PRAGMA foreign_key_check`.
- Every table's row count and logical SHA-256 match its source.
- The Scenario B audit trail is copied to `scenario_b_live-audit-trail/` and compared file-by-file.
- Full metadata, per-table hashes and source hashes are in
  `phase5.15e-backup-manifest.json`; file hashes for the whole directory are in
  `SHA256SUMS` (SHA256SUMS itself excluded).

## Restore caution

The copies are snapshots. Stop writers, then restore the main `.db` files; remove stale
`-wal`/`-shm` sidecars in the destination before opening a restored store. On the backup
snapshot every WAL was verified empty, so the main file is complete. Do not restore over
`data/` without explicit owner approval; see `docs/fin-509/phase5.15e-cleanup-report.md`.
"""
    (BACKUP_DIR / "PHASE515E-README.md").write_text(readme, encoding="utf-8")

    files: dict[str, str] = {}
    for path in sorted(BACKUP_DIR.rglob("*")):
        if not path.is_file() or path.name == "SHA256SUMS":
            continue
        files[path.relative_to(BACKUP_DIR).as_posix()] = sha256_file(path)
    sums_text = "".join(f"{digest}  {name}\n" for name, digest in sorted(files.items()))
    (BACKUP_DIR / "SHA256SUMS").write_text(sums_text, encoding="utf-8")
    (DOCS / "phase5.15e-backup-SHA256SUMS.txt").write_text(sums_text, encoding="utf-8")

    # Independent re-read of SHA256SUMS: every listed file must still match.
    verified = 0
    for line in (BACKUP_DIR / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        if sha256_file(BACKUP_DIR / name) != digest:
            raise RuntimeError(f"SHA256SUMS verification failed for {name}")
        verified += 1
    manifest["sha256sums_files_verified"] = verified
    write_json(BACKUP_DIR / "phase5.15e-backup-manifest.json", manifest)
    write_json(DOCS / "phase5.15e-backup-manifest.json", manifest)
    # The manifest changed after SHA256SUMS was written; recompute and re-verify once more.
    files = {}
    for path in sorted(BACKUP_DIR.rglob("*")):
        if not path.is_file() or path.name == "SHA256SUMS":
            continue
        files[path.relative_to(BACKUP_DIR).as_posix()] = sha256_file(path)
    sums_text = "".join(f"{digest}  {name}\n" for name, digest in sorted(files.items()))
    (BACKUP_DIR / "SHA256SUMS").write_text(sums_text, encoding="utf-8")
    (DOCS / "phase5.15e-backup-SHA256SUMS.txt").write_text(sums_text, encoding="utf-8")
    for line in (BACKUP_DIR / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        if sha256_file(BACKUP_DIR / name) != digest:
            raise RuntimeError(f"SHA256SUMS verification failed after manifest refresh for {name}")

    print(f"backup complete: {BACKUP_DIR}", flush=True)
    print(f"stores={len(stores)} audit_trail_files={len(audit_trail_backup)}", flush=True)
    print(
        f"all_equal={manifest['all_store_backups_equal_source']} "
        f"integrity_ok={manifest['all_integrity_checks_ok']} "
        f"fk_clean={manifest['all_foreign_key_checks_clean']} "
        f"logical_equal={manifest['all_tables_logically_equal']}",
        flush=True,
    )
    for rel, entry in stores.items():
        print(f"{rel} sha256={entry['backup_file_sha256']}", flush=True)
    print(f"audit_trail_backup={backup_audit_trail}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
