#!/usr/bin/env python3
"""Shared read-only helpers for the Phase 5.15E SQLite store inventory.

Everything here is deliberately standard-library only.  Working stores are opened with
``mode=ro&immutable=1`` so an inspection cannot create WAL/SHM sidecars or take locks.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import shutil
import sqlite3
import struct
import time
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DOCS = ROOT / "docs" / "fin-509"
BACKUP_DIR = Path("/root/projects/SOWSprint-backups/phase515")
DRYRUN_DIR = Path("/tmp/phase515e-dryrun")
SCENARIO_B_AUDIT_TRAIL = DATA / "scenario_b_live" / "audit-trail"

STORES: tuple[str, ...] = (
    "data/runs.db",
    "data/checkpoints.db",
    "data/clarifications.db",
    "data/review_workflow.db",
    "data/provisioning.db",
    "data/review_decisions.db",
    "data/scenario_b_live/runs.db",
    "data/scenario_b_live/clarifications.db",
)

BACKUP_NAMES: dict[str, str] = {
    "data/runs.db": "runs.db",
    "data/checkpoints.db": "checkpoints.db",
    "data/clarifications.db": "clarifications.db",
    "data/review_workflow.db": "review_workflow.db",
    "data/provisioning.db": "provisioning.db",
    "data/review_decisions.db": "review_decisions.db",
    "data/scenario_b_live/runs.db": "scenario_b_live-runs.db",
    "data/scenario_b_live/clarifications.db": "scenario_b_live-clarifications.db",
}


def utc_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def feed_value(digest: Any, value: Any) -> None:
    """Type-tagged value encoding used by the Phase 5.14 logical table hash."""
    if value is None:
        digest.update(b"N")
        return
    if isinstance(value, bool):
        encoded = b"1" if value else b"0"
        digest.update(b"B" + struct.pack(">Q", len(encoded)) + encoded)
        return
    if isinstance(value, int):
        encoded = str(value).encode()
        digest.update(b"I" + struct.pack(">Q", len(encoded)) + encoded)
        return
    if isinstance(value, float):
        encoded = repr(value).encode()
        digest.update(b"F" + struct.pack(">Q", len(encoded)) + encoded)
        return
    if isinstance(value, str):
        encoded = value.encode("utf-8")
        digest.update(b"S" + struct.pack(">Q", len(encoded)) + encoded)
        return
    if isinstance(value, (bytes, bytearray, memoryview)):
        encoded = bytes(value)
        digest.update(b"B" + struct.pack(">Q", len(encoded)) + encoded)
        return
    encoded = repr(value).encode()
    digest.update(b"R" + struct.pack(">Q", len(encoded)) + encoded)


def quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def table_columns(conn: sqlite3.Connection, table: str) -> list[sqlite3.Row | tuple[Any, ...]]:
    return conn.execute(f"PRAGMA table_info({quote_ident(table)})").fetchall()


def primary_key_columns(conn: sqlite3.Connection, table: str) -> list[str]:
    rows = conn.execute(f"PRAGMA table_info({quote_ident(table)})").fetchall()
    return [row[1] for row in sorted((row for row in rows if row[5]), key=lambda row: row[5])]


def table_hash(
    conn: sqlite3.Connection,
    table: str,
    *,
    where: str = "",
    params: Sequence[Any] = (),
) -> tuple[int, str]:
    """Return (rows, logical SHA-256) with the Phase 5.14 type-tagged row encoding."""
    pk = primary_key_columns(conn, table)
    order = ",".join(quote_ident(column) for column in pk) if pk else "rowid"
    sql = f"SELECT * FROM {quote_ident(table)}"
    if where:
        sql += f" WHERE {where}"
    sql += f" ORDER BY {order}"
    digest = hashlib.sha256()
    rows = 0
    for row in conn.execute(sql, params):
        digest.update(b"ROW")
        for value in row:
            feed_value(digest, value)
        rows += 1
    return rows, digest.hexdigest()


def schema_fingerprint(conn: sqlite3.Connection) -> str:
    rows = conn.execute(
        "SELECT type, name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' "
        "ORDER BY type, name"
    ).fetchall()
    payload = [list(row) for row in rows]
    return sha256_text(json.dumps(payload, sort_keys=True, separators=(",", ":")))


def table_names(conn: sqlite3.Connection, *, include_internal: bool = False) -> list[str]:
    sql = "SELECT name FROM sqlite_master WHERE type='table'"
    if not include_internal:
        sql += " AND name NOT LIKE 'sqlite_%'"
    sql += " ORDER BY name"
    return [row[0] for row in conn.execute(sql)]


def wal_path(path: Path) -> Path:
    return Path(str(path) + "-wal")


def ensure_wal_empty(path: Path) -> None:
    """Refuse to snapshot a store whose committed data may still be in its WAL."""
    sidecar = wal_path(path)
    if sidecar.exists() and sidecar.stat().st_size:
        raise RuntimeError(
            f"{path} has a non-empty WAL ({sidecar.stat().st_size} bytes); "
            "do not checkpoint a working store during Phase 5.15E"
        )


def ro_connect(path: Path) -> sqlite3.Connection:
    """Open a working store read-only without creating lock/WAL sidecars."""
    ensure_wal_empty(path)
    uri = f"file:{quote(path.resolve().as_posix(), safe='/')}?mode=ro&immutable=1"
    return sqlite3.connect(uri, uri=True)


def table_row_counts(conn: sqlite3.Connection, *, include_internal: bool = False) -> dict[str, int]:
    return {
        table: int(conn.execute(f"SELECT COUNT(*) FROM {quote_ident(table)}").fetchone()[0])
        for table in table_names(conn, include_internal=include_internal)
    }


def sidecar_state(path: Path) -> dict[str, dict[str, Any]]:
    state: dict[str, dict[str, Any]] = {}
    for suffix in ("-wal", "-shm"):
        sidecar = Path(str(path) + suffix)
        if sidecar.exists():
            state[suffix] = {"bytes": sidecar.stat().st_size, "sha256": sha256_file(sidecar)}
    return state


def store_file_state(rel: str, root: Path = ROOT) -> dict[str, Any]:
    path = root / rel
    stat = path.stat()
    return {
        "path": rel,
        "bytes": stat.st_size,
        "mtime_ns": stat.st_mtime_ns,
        "sha256": sha256_file(path),
        "sidecars": sidecar_state(path),
    }


def store_snapshot(rel: str, *, include_logical: bool = False, root: Path = ROOT) -> dict[str, Any]:
    path = root / rel
    file_state = store_file_state(rel, root=root)
    conn = ro_connect(path)
    try:
        tables: dict[str, Any] = {}
        for table in table_names(conn):
            entry: dict[str, Any] = {
                "rows": int(conn.execute(f"SELECT COUNT(*) FROM {quote_ident(table)}").fetchone()[0])
            }
            if include_logical:
                started = time.time()
                rows, digest = table_hash(conn, table)
                entry["rows"] = rows
                entry["logical_sha256"] = digest
                entry["seconds"] = round(time.time() - started, 2)
            tables[table] = entry
        internal_tables = {
            table: int(conn.execute(f"SELECT COUNT(*) FROM {quote_ident(table)}").fetchone()[0])
            for table in table_names(conn, include_internal=True)
            if table.startswith("sqlite_")
        }
        return {
            "file": file_state,
            "schema_sha256": schema_fingerprint(conn),
            "user_version": conn.execute("PRAGMA user_version").fetchone()[0],
            "tables": tables,
            "internal_tables": internal_tables,
        }
    finally:
        conn.close()


def sqlite_magic_files(root: Path = DATA) -> list[str]:
    magic = b"SQLite format 3\x00"
    found: list[str] = []
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            path = Path(dirpath) / name
            if path.is_symlink() or not path.is_file():
                continue
            try:
                with path.open("rb") as handle:
                    if handle.read(16) == magic:
                        found.append(path.relative_to(ROOT).as_posix())
            except OSError:
                continue
    return sorted(found)


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_csv(path: Path, rows: Iterable[dict[str, Any]], fieldnames: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fieldnames), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def parse_checkpoint_session(metadata: Any) -> str | None:
    if isinstance(metadata, (bytes, bytearray, memoryview)):
        text = bytes(metadata).decode("utf-8", errors="replace")
    else:
        text = str(metadata)
    match = re.search(r'"session_id":\s*"([^"]+)"', text)
    return match.group(1) if match else None


def session_class(session: str | None) -> str:
    if not session:
        return "unknown"
    if session.startswith("pytest-"):
        return "pytest"
    if session.startswith("baseline-"):
        return "baseline"
    return "other"


def artifact_sessions(run_ids: Iterable[str], artifacts_dir: Path) -> dict[str, str]:
    """Read only ``session_id`` from each artifact report for the given run ids."""
    sessions: dict[str, str] = {}
    for run_id in run_ids:
        if not re.fullmatch(r"[A-Za-z0-9._-]+", run_id):
            continue
        report = artifacts_dir / run_id / "run_report.json"
        if not report.is_file():
            continue
        try:
            payload = json.loads(report.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        value = payload.get("session_id")
        if isinstance(value, str):
            sessions[run_id] = value
    return sessions


def audit_trail_manifest(root: Path = SCENARIO_B_AUDIT_TRAIL) -> list[dict[str, Any]]:
    manifest: list[dict[str, Any]] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        manifest.append(
            {
                "path": path.relative_to(root).as_posix(),
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
        )
    return manifest


def copy_store_with_sidecars(src: Path, dst: Path) -> list[str]:
    """Copy a store and any present sidecars after asserting the WAL is empty."""
    ensure_wal_empty(src)
    dst.parent.mkdir(parents=True, exist_ok=True)
    copied = [dst.name]
    shutil.copyfile(src, dst)
    for suffix in ("-wal", "-shm"):
        sidecar = Path(str(src) + suffix)
        if sidecar.exists():
            target = Path(str(dst) + suffix)
            shutil.copyfile(sidecar, target)
            copied.append(target.name)
    return copied


def copy_audit_trail(dst: Path, src: Path = SCENARIO_B_AUDIT_TRAIL) -> None:
    if dst.exists():
        raise RuntimeError(f"audit-trail backup target already exists: {dst}")
    shutil.copytree(src, dst)


def zero_fill_manifest(manifest: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Small helper for comparing file manifests regardless of order."""
    return {
        item["path"]: {"bytes": item["bytes"], "sha256": item["sha256"]} for item in manifest
    }
