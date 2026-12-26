#!/usr/bin/env python3
"""Shared helpers for the Phase 5.16E conditionally approved test-store cleanup.

Reads of working stores always use the Phase 5.15E helpers (``mode=ro&immutable=1`` with an
assertion that the WAL is empty).  The only read-write connections in this phase are to
``/tmp/phase516e-dryrun`` copies; the actual deletion runs in
``phase516e_cleanup.py`` under an explicit owner mandate.
"""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path
from typing import Any

from phase515e_common import (  # noqa: F401
    DATA,
    DOCS,
    ROOT,
    SCENARIO_B_AUDIT_TRAIL,
    artifact_sessions,
    audit_trail_manifest,
    copy_audit_trail,
    copy_store_with_sidecars,
    ensure_wal_empty,
    parse_checkpoint_session,
    quote_ident,
    read_json,
    ro_connect,
    schema_fingerprint,
    session_class,
    sha256_file,
    sha256_text,
    sidecar_state,
    sqlite_magic_files,
    store_file_state,
    store_snapshot,
    table_hash,
    table_names,
    table_row_counts,
    utc_now,
    write_csv,
    write_json,
    zero_fill_manifest,
)

BACKUP_DIR = Path("/root/projects/SOWSprint-backups/phase516")
DRYRUN_DIR = Path("/tmp/phase516e-dryrun")
RESTORE_CHECK_DIR = Path("/tmp/phase516e-restore-check")

MAIN_STORES: tuple[str, ...] = (
    "data/runs.db",
    "data/checkpoints.db",
    "data/clarifications.db",
    "data/review_workflow.db",
    "data/provisioning.db",
    "data/review_decisions.db",
)
AFFECTED_STORES: tuple[str, ...] = (
    "data/runs.db",
    "data/checkpoints.db",
    "data/clarifications.db",
)
UNTOUCHED_MAIN_STORES: tuple[str, ...] = (
    "data/review_workflow.db",
    "data/provisioning.db",
    "data/review_decisions.db",
)
SCENARIO_B_STORES: tuple[str, ...] = (
    "data/scenario_b_live/runs.db",
    "data/scenario_b_live/clarifications.db",
)
WORKSPACE_PREFIXES: tuple[str, ...] = (
    "data/workspace-5.15c/",
    "data/workspace-5.16d/",
)
KNOWN_WORKSPACE_STORES: tuple[str, ...] = (
    "data/workspace-5.15c/runs.db",
    "data/workspace-5.15c/clarifications.db",
    "data/workspace-5.15c/provisioning.db",
    "data/workspace-5.15c/review_workflow.db",
    "data/workspace-5.16d/real/runs.db",
    "data/workspace-5.16d/real/clarifications.db",
    "data/workspace-5.16d/real/provisioning.db",
    "data/workspace-5.16d/real/review_workflow.db",
    "data/workspace-5.16d/synthetic/runs.db",
    "data/workspace-5.16d/synthetic/clarifications.db",
    "data/workspace-5.16d/synthetic/provisioning.db",
    "data/workspace-5.16d/synthetic/review_workflow.db",
)
ZERO_BYTE_PLACEHOLDERS: tuple[str, ...] = (
    "data/workspace-5.15c/checkpoints.db",
    "data/workspace-5.16d/synthetic/checkpoints.db",
)

DRYRUN_DELETION_ORDER = {
    "data/runs.db": ("operations", "events", "decisions", "revisions", "runs"),
    "data/checkpoints.db": ("writes", "checkpoints"),
    "data/clarifications.db": ("clarification_requests",),
}


def backup_name(rel: str) -> str:
    """Flatten a data-relative path into a unique backup filename."""
    return rel.removeprefix("data/").replace("/", "-")


def classify_store(rel: str) -> str:
    if rel in MAIN_STORES:
        return "main"
    if rel in SCENARIO_B_STORES:
        return "scenario_b_live"
    if rel in KNOWN_WORKSPACE_STORES or rel.startswith(WORKSPACE_PREFIXES):
        return "workspace"
    return "other"


def discover_sqlite_stores() -> list[str]:
    """All SQLite magic files under data/ (excluding symlinks), fresh every call."""
    return sqlite_magic_files()


def process_table() -> list[dict[str, Any]]:
    result = subprocess.run(
        ["ps", "-eo", "pid,ppid,etime,stat,cmd"],
        check=False,
        capture_output=True,
        text=True,
    )
    rows: list[dict[str, Any]] = []
    for line in result.stdout.splitlines()[1:]:
        parts = line.split(None, 4)
        if len(parts) < 5:
            continue
        pid, ppid, etime, stat, cmd = parts
        rows.append(
            {
                "pid": int(pid),
                "ppid": int(ppid),
                "etime": etime,
                "stat": stat,
                "cmd": cmd,
            }
        )
    return rows


def open_handles(paths: list[str] | tuple[str, ...]) -> list[dict[str, Any]]:
    """Find processes holding any of *paths* open (including deleted variants)."""
    targets = {os.path.realpath(str(ROOT / path)): path for path in paths}
    hits: list[dict[str, Any]] = []
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        fd_dir = f"/proc/{pid}/fd"
        try:
            fds = os.listdir(fd_dir)
        except OSError:
            continue
        for fd in fds:
            try:
                target = os.readlink(f"{fd_dir}/{fd}").removesuffix(" (deleted)")
            except OSError:
                continue
            resolved = os.path.realpath(target)
            if resolved in targets:
                try:
                    cmd = (
                        Path(f"/proc/{pid}/cmdline")
                        .read_bytes()
                        .replace(b"\0", b" ")
                        .decode("utf-8", "replace")[:300]
                    )
                except OSError:
                    cmd = ""
                hits.append(
                    {
                        "pid": int(pid),
                        "fd": fd,
                        "path": targets[resolved],
                        "cmd": cmd,
                    }
                )
                break
    return hits


def process_precondition(store_paths: list[str] | tuple[str, ...]) -> dict[str, Any]:
    processes = process_table()
    pytest_processes = [
        row for row in processes if "pytest" in row["cmd"] and "SOWSprint" in row["cmd"]
    ]
    for row in pytest_processes:
        try:
            row["wchan"] = Path(f"/proc/{row['pid']}/wchan").read_text(encoding="utf-8").strip()
        except OSError:
            row["wchan"] = ""
        try:
            row["state"] = next(
                line.split("\t", 1)[1].strip()
                for line in Path(f"/proc/{row['pid']}/status")
                .read_text(encoding="utf-8")
                .splitlines()
                if line.startswith("State:")
            )
        except (OSError, StopIteration):
            row["state"] = ""
    return {
        "captured_at": utc_now(),
        "processes_of_interest": [
            row
            for row in processes
            if any(
                token in row["cmd"].lower()
                for token in ("pytest", "streamlit", "uvicorn", "sowsprint")
            )
        ],
        "pytest_processes_for_this_repo": pytest_processes,
        "open_handles_on_checked_stores": open_handles(store_paths),
        "main_store_sidecars": {
            rel: sidecar_state(ROOT / rel) for rel in MAIN_STORES
        },
        "main_store_mtime_utc": {
            rel: time.strftime(
                "%Y-%m-%dT%H:%M:%SZ", time.gmtime((ROOT / rel).stat().st_mtime)
            )
            for rel in MAIN_STORES
        },
        "note": (
            "A sleeping VSCode `pytest --collect-only` collector may exist for this repository. "
            "It holds no database file descriptors; the condition enforced here is that no "
            "process has any main store open and that mtimes/hashes are stable. The Phase 5.16E "
            "agent never runs pytest."
        ),
    }


def audit_trail_summary() -> dict[str, Any]:
    manifest = audit_trail_manifest(SCENARIO_B_AUDIT_TRAIL)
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


def workspace_file_snapshot() -> dict[str, Any]:
    """File-level snapshot of the workspace store trees (no credentials copied)."""
    result: dict[str, Any] = {}
    for prefix in WORKSPACE_PREFIXES:
        root = ROOT / prefix
        if not root.exists():
            continue
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(ROOT).as_posix()
            result[rel] = {
                "bytes": path.stat().st_size,
                "mtime_ns": path.stat().st_mtime_ns,
                "sha256": sha256_file(path),
            }
    return result


def refresh_readonly(path: Path) -> dict[str, Any]:
    """Open an immutable snapshot of a store and report integrity, schema and tables."""
    connection = ro_connect(path)
    try:
        integrity = [row[0] for row in connection.execute("PRAGMA integrity_check")]
        foreign_keys = [list(row) for row in connection.execute("PRAGMA foreign_key_check")]
        tables = {
            table: int(
                connection.execute(f"SELECT COUNT(*) FROM {quote_ident(table)}").fetchone()[0]
            )
            for table in table_names(connection)
        }
        return {
            "integrity_check": integrity,
            "integrity_ok": integrity == ["ok"],
            "foreign_key_rows": foreign_keys,
            "foreign_key_ok": not foreign_keys,
            "tables": tables,
            "schema_sha256": schema_fingerprint(connection),
        }
    finally:
        connection.close()


def snapshot_store(rel: str, *, include_logical: bool = True) -> dict[str, Any]:
    try:
        snapshot = store_snapshot(rel, include_logical=include_logical)
        return {"ok": True, **snapshot}
    except Exception as exc:
        return {
            "ok": False,
            "error": f"{type(exc).__name__}: {exc}",
            "file": store_file_state(rel),
        }


def snapshot_stores(rels: list[str] | tuple[str, ...], *, include_logical: bool = True) -> dict[str, Any]:
    return {rel: snapshot_store(rel, include_logical=include_logical) for rel in rels}
