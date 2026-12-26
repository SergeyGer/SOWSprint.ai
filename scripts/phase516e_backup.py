#!/usr/bin/env python3
"""Phase 5.16E fresh full backup of all SQLite stores under data/ plus the Scenario B audit trail.

The backup is outside the git checkout (``/root/projects/SOWSprint-backups/phase516``), is
byte-for-byte, records per-table logical hashes and SQLite integrity checks, and is restore-tested
by copying the backup files back into a temporary directory and comparing logical hashes.
Working stores are only read through ``mode=ro&immutable=1``.
"""

from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Any

from phase516e_common import (
    BACKUP_DIR,
    DOCS,
    MAIN_STORES,
    RESTORE_CHECK_DIR,
    ROOT,
    ZERO_BYTE_PLACEHOLDERS,
    audit_trail_summary,
    backup_name,
    classify_store,
    copy_audit_trail,
    copy_store_with_sidecars,
    discover_sqlite_stores,
    ensure_wal_empty,
    process_precondition,
    read_json,
    ro_connect,
    sha256_file,
    sha256_text,
    sidecar_state,
    store_snapshot,
    utc_now,
    write_json,
)


def sqlite_checks(path: Path) -> dict[str, Any]:
    connection = ro_connect(path)
    try:
        integrity = [row[0] for row in connection.execute("PRAGMA integrity_check")]
        foreign_keys = [list(row) for row in connection.execute("PRAGMA foreign_key_check")]
        return {
            "integrity_check": integrity,
            "integrity_ok": integrity == ["ok"],
            "foreign_key_check": foreign_keys,
            "foreign_key_rows": len(foreign_keys),
        }
    finally:
        connection.close()


def manifest_of(root: Path) -> dict[str, Any]:
    from phase516e_common import audit_trail_manifest

    manifest = audit_trail_manifest(root)
    return {
        "files": len(manifest),
        "bytes": sum(item["bytes"] for item in manifest),
        "manifest": manifest,
        "manifest_sha256": sha256_text(
            "".join(
                f"{item['path']}\t{item['bytes']}\t{item['sha256']}\n"
                for item in manifest
            )
        ),
    }


def remove_own_dir(path: Path) -> None:
    """Remove only Phase 5.16E working directories, after checking the resolved path."""
    resolved = path.resolve()
    allowed = {
        Path("/tmp/phase516e-dryrun").resolve(),
        Path("/tmp/phase516e-restore-check").resolve(),
    }
    if resolved not in allowed:
        raise RuntimeError(f"refusing to remove unexpected directory: {resolved}")
    if resolved.exists():
        shutil.rmtree(resolved)


def wal_empty(rel: str) -> bool:
    wal = Path(str(ROOT / rel) + "-wal")
    return not wal.exists() or wal.stat().st_size == 0


def main() -> int:
    started_at = utc_now()
    inventory = read_json(DOCS / "phase5.16e-inventory.json")
    if not inventory.get("inventory_ok"):
        raise RuntimeError("fresh inventory did not pass; refusing to take cleanup backup")
    inventory_start = {
        rel: inventory["main_store_snapshots"][rel]["file"]["sha256"] for rel in MAIN_STORES
    }

    if BACKUP_DIR.exists() and any(BACKUP_DIR.iterdir()):
        raise RuntimeError(
            f"backup directory is not empty: {BACKUP_DIR}; refusing to overwrite a backup"
        )
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    remove_own_dir(RESTORE_CHECK_DIR)
    RESTORE_CHECK_DIR.mkdir(parents=True, exist_ok=True)

    sqlite_files = discover_sqlite_stores()
    if sorted(sqlite_files) != sorted(inventory["store_classification"]):
        raise RuntimeError("SQLite file set changed since the fresh inventory")
    placeholders = [rel for rel in ZERO_BYTE_PLACEHOLDERS if (ROOT / rel).exists()]

    # Preconditions: no process holds a store, main hashes unchanged, main WALs empty.
    precondition = process_precondition((*sqlite_files, *placeholders))
    main_before = {rel: sha256_file(ROOT / rel) for rel in MAIN_STORES}
    main_unchanged = {rel: main_before[rel] == inventory_start[rel] for rel in MAIN_STORES}
    if not all(main_unchanged.values()):
        raise RuntimeError(f"main store changed since inventory: {main_unchanged}")
    if precondition["open_handles_on_checked_stores"]:
        raise RuntimeError(
            "a process currently holds a store open: "
            f"{precondition['open_handles_on_checked_stores']}"
        )
    if not all(wal_empty(rel) for rel in MAIN_STORES):
        raise RuntimeError("a main store WAL is not empty; refusing backup")

    source_snapshots: dict[str, dict[str, Any]] = {
        rel: inventory["main_store_snapshots"][rel] for rel in MAIN_STORES
    }

    # --- Scenario B audit trail copy (protected evidence) --------------------------------
    audit_backup = BACKUP_DIR / "scenario_b_live-audit-trail"
    audit_after_copy: dict[str, Any] | None = None
    for _attempt in range(1, 6):
        if audit_backup.exists():
            shutil.rmtree(audit_backup)
        before = audit_trail_summary()
        copy_audit_trail(audit_backup)
        after = audit_trail_summary()
        copied = manifest_of(audit_backup)
        if (
            before["manifest_sha256"] == after["manifest_sha256"]
            and before["manifest_sha256"] == copied["manifest_sha256"]
        ):
            audit_before = before
            audit_after_copy = after
            break
        time.sleep(2)
    if audit_after_copy is None:
        raise RuntimeError("Scenario B audit trail kept changing during backup; retry later")

    # --- store copies --------------------------------------------------------------------
    stores: dict[str, Any] = {}
    for rel in sqlite_files:
        category = classify_store(rel)
        backup_rel = backup_name(rel)
        backup_path = BACKUP_DIR / backup_rel
        last_error: Exception | None = None
        for _attempt in range(1, 6):
            try:
                ensure_wal_empty(ROOT / rel)
                if category == "main":
                    source_snapshot = source_snapshots[rel]
                else:
                    source_snapshot = store_snapshot(rel, include_logical=True)
                    source_snapshots[rel] = source_snapshot
                source_before = source_snapshot["file"]["sha256"]
                if sha256_file(ROOT / rel) != source_before:
                    raise RuntimeError(f"{rel} changed after its source snapshot")
                if backup_path.exists():
                    backup_path.unlink()
                    for suffix in ("-wal", "-shm"):
                        sidecar = Path(str(backup_path) + suffix)
                        if sidecar.exists():
                            sidecar.unlink()
                copy_store_with_sidecars(ROOT / rel, backup_path)
                source_after = sha256_file(ROOT / rel)
                backup_sha = sha256_file(backup_path)
                sidecars_before = sidecar_state(ROOT / rel)
                if source_before != source_after:
                    raise RuntimeError(f"{rel} changed while being copied")
                if backup_sha != source_before:
                    raise RuntimeError(f"backup copy SHA mismatch for {rel}")
                backup_snapshot = store_snapshot(
                    backup_rel, include_logical=True, root=BACKUP_DIR
                )
                checks = sqlite_checks(backup_path)
                if sha256_file(backup_path) != backup_sha:
                    raise RuntimeError(f"backup file changed after copy for {rel}")
                if sidecar_state(ROOT / rel) != sidecars_before:
                    raise RuntimeError(f"source sidecars changed during copy for {rel}")
                if source_snapshot["schema_sha256"] != backup_snapshot["schema_sha256"]:
                    raise RuntimeError(f"schema mismatch for {rel}")
                if not checks["integrity_ok"] or checks["foreign_key_rows"]:
                    raise RuntimeError(f"backup integrity/FK failure for {rel}: {checks}")
                table_checks: dict[str, Any] = {}
                for table, source_entry in source_snapshot["tables"].items():
                    backup_entry = backup_snapshot["tables"].get(table)
                    match = (
                        backup_entry is not None
                        and source_entry["rows"] == backup_entry["rows"]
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
                last_error = None
                break
            except RuntimeError as exc:
                last_error = exc
                if category == "main":
                    raise
                time.sleep(2)
        if last_error is not None:
            raise RuntimeError(f"could not copy {rel}: {last_error}")

        stores[rel] = {
            "category": category,
            "source_path": rel,
            "backup_path": backup_rel,
            "source_file_sha256": source_before,
            "backup_file_sha256": backup_sha,
            "source_file": source_snapshot["file"],
            "backup_file": backup_snapshot["file"],
            "source_sidecars": sidecar_state(ROOT / rel),
            "backup_sidecars": sidecar_state(backup_path),
            "schema_sha256": source_snapshot["schema_sha256"],
            "schema_matches": source_snapshot["schema_sha256"]
            == backup_snapshot["schema_sha256"],
            "tables": table_checks,
            "integrity_check": checks["integrity_check"],
            "integrity_ok": checks["integrity_ok"],
            "foreign_key_check_rows": checks["foreign_key_rows"],
        }
        print(
            f"backed up {rel} -> {backup_rel} bytes={source_snapshot['file']['bytes']} "
            f"integrity={checks['integrity_check']} fk={checks['foreign_key_rows']}",
            flush=True,
        )

    # Zero-byte checkpoint placeholders are not SQLite yet, but are store files in Workspace.
    placeholders_manifest = {}
    for rel in placeholders:
        backup_rel = backup_name(rel)
        shutil.copyfile(ROOT / rel, BACKUP_DIR / backup_rel)
        placeholders_manifest[rel] = {
            "backup_path": backup_rel,
            "bytes": (ROOT / rel).stat().st_size,
            "sha256": sha256_file(ROOT / rel),
            "backup_sha256": sha256_file(BACKUP_DIR / backup_rel),
            "is_sqlite": False,
        }

    # --- restore test: copy backups back to a temp dir and verify ------------------------
    restore_checks: dict[str, Any] = {}
    for rel in sqlite_files:
        backup_path = BACKUP_DIR / backup_name(rel)
        restore_path = RESTORE_CHECK_DIR / backup_name(rel)
        shutil.copyfile(backup_path, restore_path)
        restore_sha = sha256_file(restore_path)
        restored = store_snapshot(backup_name(rel), include_logical=True, root=RESTORE_CHECK_DIR)
        checks = sqlite_checks(restore_path)
        source_snapshot = source_snapshots[rel]
        tables_match = all(
            restored["tables"].get(table, {}).get("logical_sha256")
            == source_snapshot["tables"][table]["logical_sha256"]
            and restored["tables"].get(table, {}).get("rows")
            == source_snapshot["tables"][table]["rows"]
            for table in source_snapshot["tables"]
        )
        ok = (
            restore_sha == stores[rel]["backup_file_sha256"]
            and restored["file"]["sha256"] == restore_sha
            and checks["integrity_ok"]
            and checks["foreign_key_rows"] == 0
            and tables_match
        )
        restore_checks[rel] = {
            "restore_copy_sha256": restore_sha,
            "matches_backup": restore_sha == stores[rel]["backup_file_sha256"],
            "integrity_check": checks["integrity_check"],
            "integrity_ok": checks["integrity_ok"],
            "foreign_key_rows": checks["foreign_key_rows"],
            "logical_tables_match_source": tables_match,
            "ok": ok,
        }
        if not ok:
            raise RuntimeError(f"restore verification failed for {rel}: {restore_checks[rel]}")
    for rel in placeholders:
        backup_path = BACKUP_DIR / backup_name(rel)
        restore_path = RESTORE_CHECK_DIR / backup_name(rel)
        shutil.copyfile(backup_path, restore_path)
        ok = sha256_file(restore_path) == placeholders_manifest[rel]["sha256"]
        restore_checks[rel] = {
            "restore_copy_sha256": sha256_file(restore_path),
            "matches_backup": ok,
            "integrity_check": None,
            "integrity_ok": None,
            "foreign_key_rows": None,
            "logical_tables_match_source": None,
            "ok": ok,
            "note": "zero-byte placeholder is not a SQLite database",
        }
        if not ok:
            raise RuntimeError(f"restore verification failed for placeholder {rel}")

    restore_audit = RESTORE_CHECK_DIR / "scenario_b_live-audit-trail"
    shutil.copytree(audit_backup, restore_audit)
    restored_audit = manifest_of(restore_audit)
    restore_audit_ok = restored_audit["manifest_sha256"] == audit_after_copy["manifest_sha256"]
    if not restore_audit_ok:
        raise RuntimeError("audit-trail restore verification failed")

    # Working stores must be unchanged through the backup/restore test.
    main_after = {rel: sha256_file(ROOT / rel) for rel in MAIN_STORES}
    main_stable = {rel: main_after[rel] == main_before[rel] for rel in MAIN_STORES}
    if not all(main_stable.values()):
        raise RuntimeError(f"main store changed during backup: {main_stable}")

    completed_at = utc_now()
    manifest = {
        "phase": "5.16E",
        "created_at": completed_at,
        "started_at": started_at,
        "backup_dir": str(BACKUP_DIR),
        "source_root": str(ROOT),
        "sqlite_stores": len(sqlite_files),
        "stores": stores,
        "zero_byte_placeholders": placeholders_manifest,
        "scenario_b_audit_trail": {
            "source_path": "data/scenario_b_live/audit-trail",
            "backup_path": "scenario_b_live-audit-trail",
            "files": audit_before["files"],
            "bytes": audit_before["bytes"],
            "manifest_sha256": audit_before["manifest_sha256"],
            "source_unchanged_during_copy": audit_before["manifest_sha256"]
            == audit_after_copy["manifest_sha256"],
            "backup_equals_source": audit_before["manifest_sha256"]
            == manifest_of(audit_backup)["manifest_sha256"],
            "restore_manifest_sha256": restored_audit["manifest_sha256"],
        },
        "restore_verification": {
            "temp_dir": str(RESTORE_CHECK_DIR),
            "checked_at": utc_now(),
            "stores": restore_checks,
            "audit_trail_restored_ok": restore_audit_ok,
            "all_ok": all(check["ok"] for check in restore_checks.values()) and restore_audit_ok,
        },
        "preconditions": {
            "process": precondition,
            "main_store_hashes_unchanged_from_inventory": main_unchanged,
            "main_store_hashes_unchanged_during_backup": main_stable,
            "main_wal_verified_empty": {rel: wal_empty(rel) for rel in MAIN_STORES},
        },
        "all_store_backups_equal_source": all(
            entry["source_file_sha256"] == entry["backup_file_sha256"]
            for entry in stores.values()
        ),
        "all_integrity_checks_ok": all(entry["integrity_ok"] for entry in stores.values()),
        "all_foreign_key_checks_clean": all(
            entry["foreign_key_check_rows"] == 0 for entry in stores.values()
        ),
        "all_tables_logically_equal": all(
            all(table["match"] for table in entry["tables"].values())
            for entry in stores.values()
        ),
        "sha256sums": "SHA256SUMS",
        "notes": [
            "No working store was restored, overwritten or opened read-write.",
            "Every source WAL was verified empty before copying; copies are complete.",
            "Main six stores are byte-identical to the 5.15E snapshot and the fresh inventory.",
            "Scenario B live stores and all Workspace-5.15c/5.16d SQLite stores are included for "
            "safety; they were read-only snapshotted, not modified.",
            "Workspace auth-credential files were not copied; only SQLite stores and the audit trail.",
            "The restore test copied the backups to /tmp/phase516e-restore-check and compared "
            "integrity, foreign keys and per-table logical hashes before removing the temp copy.",
        ],
    }
    write_json(BACKUP_DIR / "phase5.16e-backup-manifest.json", manifest)
    write_json(DOCS / "phase5.16e-backup-manifest.json", manifest)

    readme = """# Phase 5.16E SQLite backups (outside git checkout)

Created """ + completed_at + """ for Phase 5.16E. Not tracked by git.

No working store was restored, overwritten or modified by this backup.

## Store copies

| Source | Backup |
|---|---|
""" + "\n".join(
        f"| `{rel}` | `{entry['backup_path']}` |" for rel, entry in stores.items()
    ) + """

## Verification

- Byte-for-byte SHA-256 equality for every store copy.
- Every SQLite backup passes `PRAGMA integrity_check` and `PRAGMA foreign_key_check`.
- Every table's row count and logical SHA-256 match its source.
- A restore test copied every backup back into `/tmp/phase516e-restore-check`, re-ran integrity/FK
  and compared logical hashes, then removed the temporary copy.
- Scenario B audit trail was copied and restore-tested file-by-file.
- Full metadata: `phase5.16e-backup-manifest.json`; all file hashes: `SHA256SUMS`.

## Restore caution

Stop writers, verify the backup SHA against the manifest, copy the main `.db` file into place,
and remove stale `-wal`/`-shm` sidecars. The backup was taken while all WALs were empty, so the
main file is complete. Restoring `/data` requires owner approval.
"""
    (BACKUP_DIR / "PHASE516E-README.md").write_text(readme, encoding="utf-8")

    def write_sums() -> str:
        files: dict[str, str] = {}
        for path in sorted(BACKUP_DIR.rglob("*")):
            if not path.is_file() or path.name == "SHA256SUMS":
                continue
            files[path.relative_to(BACKUP_DIR).as_posix()] = sha256_file(path)
        text = "".join(f"{digest}  {name}\n" for name, digest in sorted(files.items()))
        (BACKUP_DIR / "SHA256SUMS").write_text(text, encoding="utf-8")
        (DOCS / "phase5.16e-backup-SHA256SUMS.txt").write_text(text, encoding="utf-8")
        for line in text.splitlines():
            digest, name = line.split("  ", 1)
            if sha256_file(BACKUP_DIR / name) != digest:
                raise RuntimeError(f"SHA256SUMS verification failed for {name}")
        return text

    sums_text = write_sums()

    # Remove the temporary restore copy only; backups remain.
    remove_own_dir(RESTORE_CHECK_DIR)
    manifest["restore_verification"]["temp_dir_removed"] = True
    manifest["sha256sums_files_verified"] = len(sums_text.splitlines())
    write_json(BACKUP_DIR / "phase5.16e-backup-manifest.json", manifest)
    write_json(DOCS / "phase5.16e-backup-manifest.json", manifest)
    sums_text = write_sums()

    print(
        f"backup_dir={BACKUP_DIR} stores={len(stores)} "
        f"files_verified={len(sums_text.splitlines())}"
    )
    print(
        f"all_equal={manifest['all_store_backups_equal_source']} "
        f"integrity={manifest['all_integrity_checks_ok']} "
        f"fk={manifest['all_foreign_key_checks_clean']} "
        f"logical={manifest['all_tables_logically_equal']}"
    )
    print(f"restore_all_ok={manifest['restore_verification']['all_ok']}")
    print(f"main_unchanged={all(main_stable.values())} audit_files={audit_before['files']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
