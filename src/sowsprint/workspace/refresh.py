"""Safe, in-place Workspace refresh (Phase 5.16D).

Two contours are kept strictly separate under the Workspace root:

* ``real/`` — an isolated **read-only copy** of the current real Scenario B runs, clarifications and
  audit trail.  It is refreshed in place when the live Scenario B store gains a revision.  The review
  and provisioning ledgers, the personal owner account and the runtime metadata are never deleted.
* ``synthetic/`` — clearly labelled ``SYNTHETIC TEST STATE`` demo fixtures with their own review and
  provisioning ledgers.  They never share a run id, digest or ledger with the real contour.

Refreshing never deletes the active target directory (unlike the Phase 5.15C builder, which started
from an empty directory).  A refresh:

1. copies the live SQLite stores with SQLite's online backup API into temporary files, then replaces
   the target files atomically;
2. copies **new** immutable audit-trail entries only (never removes existing history) and verifies
   every stored artifact hash in the target;
3. leaves ``review_workflow.db`` and ``provisioning.db`` (and therefore every registered decision,
   provisioning confirmation and decision history) untouched;
4. records the latest pinned revision, digest and a refresh history entry in ``workspace-meta.json``
   and appends one line to ``refresh-history.jsonl``.

The live Scenario B store is opened read-only; no function here writes it.
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import sqlite3
import tempfile
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..review.scenario_b_audit_trail import list_audit_records, verify_audit_store
from .config import DEFAULT_SCENARIO_B_ROOT, SYNTHETIC_MARKER, WorkspaceConfig
from .revisions import revision_label
from .store import WorkspaceReader
from .synthetic import SYNTHETIC_TITLE_PREFIX, build_workspace

#: Real-contour marker written by a refresh; it is deliberately *not* the synthetic marker.
REAL_CONTOUR_MARKER = "REAL_SCENARIO_B_REVIEW_CONTOUR"
REAL_CONTOUR_LABEL = (
    "SCENARIO B — real review contour (isolated copy, real document; no synthetic fixtures)"
)
SYNTHETIC_CONTOUR_LABEL = (
    "SYNTHETIC TEST STATE — demo fixtures only — not the real Scenario B document"
)
META_FILE = "workspace-meta.json"
REFRESH_LOG = "refresh-history.jsonl"


class WorkspaceRefreshError(RuntimeError):
    """The refresh refused or could not establish a verified isolated copy."""


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _assert_workspace_target(target: Path, live_root: Path) -> None:
    resolved = target.resolve()
    live = live_root.resolve()
    if resolved == live or live in resolved.parents or resolved in live.parents:
        raise WorkspaceRefreshError(
            f"refusing to refresh {resolved}: it overlaps the live Scenario B store {live}"
        )
    if resolved in {Path("/").resolve(), Path.cwd().resolve()}:
        raise WorkspaceRefreshError(f"refusing to use {resolved} as a Workspace root")


def _connect_read_only(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True, timeout=5.0)
    connection.row_factory = sqlite3.Row
    return connection


def _atomic_sqlite_copy(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".tmp", dir=str(destination.parent)
    )
    os.close(handle)
    temp = Path(temp_name)
    try:
        with _connect_read_only(source) as reader, sqlite3.connect(temp) as writer:
            reader.backup(writer)
        os.replace(temp, destination)
    except Exception:
        with contextlib.suppress(OSError):
            temp.unlink()
        raise



#: Clarification fields that make up a local answer and must survive a refresh (P0-03/P1-06).
_ANSWER_FIELDS = (
    "status",
    "answer",
    "answered_by",
    "answered_at",
    "source_revision",
    "origin",
    "applied_revision",
)
_ANSWER_IDENTITY_FIELDS = ("status", "answer", "answered_by", "source_revision", "origin")


def _clarification_rows(path: Path) -> dict[str, dict[str, Any]]:
    """Read clarification rows read-only (never create or migrate the file)."""
    if not path.exists():
        return {}
    try:
        with _connect_read_only(path) as connection:
            tables = {
                str(row[0])
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                ).fetchall()
            }
            if "clarification_requests" not in tables:
                return {}
            rows = connection.execute("SELECT * FROM clarification_requests").fetchall()
    except sqlite3.Error as exc:
        raise WorkspaceRefreshError(f"could not read clarifications from {path}: {exc}") from exc
    return {str(row["request_id"]): dict(row) for row in rows}


def _is_answered(row: dict[str, Any]) -> bool:
    return str(row.get("status") or "").strip().lower() in {"answered", "partially_answered"}


def _answer_signature(row: dict[str, Any]) -> tuple[str, ...]:
    def clean(value: Any) -> str:
        return " ".join(str(value or "").split())

    return tuple(clean(row.get(field, "")) for field in _ANSWER_IDENTITY_FIELDS)


def _clarification_merge_plan(
    target_clarifications: Path, live_clarifications: Path
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Decide which local answers survive, and refuse divergent local/source answers.

    The local Workspace copy may hold answers recorded through the Workspace form.  A refresh must
    never silently overwrite them with the live source's open rows.  Matching local answers are
    carried over (every answer field, including provenance and ``applied_revision``); local
    answered rows that no longer exist in the source are kept so no answer is lost; a new source
    question still appears.  If both sides hold an answer for the same request id and their
    content differs, refresh stops before writing anything and the local copy stays intact.
    """
    live_rows = _clarification_rows(live_clarifications)
    target_rows = _clarification_rows(target_clarifications)
    updates: dict[str, dict[str, Any]] = {}
    conflicts: list[str] = []
    for request_id, live_row in live_rows.items():
        local_row = target_rows.get(request_id)
        if local_row is None or not _is_answered(local_row):
            continue
        if _is_answered(live_row) and _answer_signature(local_row) != _answer_signature(live_row):
            conflicts.append(request_id)
            continue
        updates[request_id] = {
            field: local_row.get(field) for field in _ANSWER_FIELDS if field in local_row
        }
    extras = [
        row
        for request_id, row in target_rows.items()
        if request_id not in live_rows and _is_answered(row)
    ]
    if conflicts:
        shown = ", ".join(sorted(conflicts)[:5])
        more = f" (+{len(conflicts) - 5} more)" if len(conflicts) > 5 else ""
        raise WorkspaceRefreshError(
            "clarification answer conflict: the local Workspace copy and the live source both "
            f"hold different answers for {shown}{more}. Refresh stopped; the local copy is intact. "
            "Resolve the conflict explicitly (export the local answer, or clear it in the source) "
            "and run the refresh again."
        )
    stats = {
        "answers_preserved": len(updates),
        "orphan_answers_preserved": len(extras),
        "preserved_request_ids": sorted(updates),
    }
    return updates, extras, stats


def _clarifications_with_preserved_answers(
    source: Path,
    destination: Path,
    updates: dict[str, dict[str, Any]],
    extras: list[dict[str, Any]],
) -> None:
    """Copy the source clarification DB, then restore local answers in the same atomic replace."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".tmp", dir=str(destination.parent)
    )
    os.close(handle)
    temp = Path(temp_name)
    try:
        with _connect_read_only(source) as reader, sqlite3.connect(temp) as writer:
            reader.backup(writer)
        writer = sqlite3.connect(temp)
        try:
            writer.row_factory = sqlite3.Row
            columns = {
                str(row[1])
                for row in writer.execute("PRAGMA table_info(clarification_requests)").fetchall()
            }
            for name, definition in (
                ("source_revision", "INTEGER NOT NULL DEFAULT 0"),
                ("origin", "TEXT NOT NULL DEFAULT ''"),
                ("applied_revision", "INTEGER NOT NULL DEFAULT 0"),
            ):
                if name not in columns:
                    writer.execute(
                        f"ALTER TABLE clarification_requests ADD COLUMN {name} {definition}"
                    )
                    columns.add(name)
            for request_id, values in updates.items():
                usable = {key: value for key, value in values.items() if key in columns}
                if not usable:
                    continue
                assignments = ", ".join(f"{key} = ?" for key in usable)
                writer.execute(
                    f"UPDATE clarification_requests SET {assignments} WHERE request_id = ?",
                    (*usable.values(), request_id),
                )
            for row in extras:
                usable = {
                    key: value
                    for key, value in row.items()
                    if key in columns and key != "request_id"
                }
                names = ["request_id", *usable]
                placeholders = ", ".join("?" for _ in names)
                writer.execute(
                    f"INSERT OR REPLACE INTO clarification_requests ({', '.join(names)}) "
                    f"VALUES ({placeholders})",
                    (row["request_id"], *usable.values()),
                )
            writer.commit()
        finally:
            writer.close()
        os.replace(temp, destination)
    except Exception:
        with contextlib.suppress(OSError):
            temp.unlink()
        raise

def _table_columns(path: Path, table: str) -> set[str]:
    if not path.exists():
        return set()
    try:
        with _connect_read_only(path) as connection:
            return {
                str(row[1]) for row in connection.execute(f"PRAGMA table_info({table})").fetchall()
            }
    except sqlite3.Error:
        return set()


def _ledger_count(path: Path, table: str) -> int:
    if not _table_columns(path, table):
        return 0
    try:
        with _connect_read_only(path) as connection:
            row = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
            return int(row[0]) if row else 0
    except sqlite3.Error:
        return 0


def _run_ids(path: Path, *, synthetic: bool) -> list[str]:
    """Run ids in the target runs store, split by the SYNTHETIC TEST STATE title prefix."""
    if not path.exists():
        return []
    try:
        with _connect_read_only(path) as connection:
            tables = {
                str(row[0])
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                ).fetchall()
            }
            if "runs" not in tables:
                return []
            rows = connection.execute("SELECT run_id, title FROM runs").fetchall()
    except sqlite3.Error as exc:
        raise WorkspaceRefreshError(f"could not read runs from {path}: {exc}") from exc
    wanted = []
    for row in rows:
        title = str(row["title"] or "")
        is_synthetic = title.upper().startswith(SYNTHETIC_TITLE_PREFIX.strip().upper()) or (
            SYNTHETIC_TITLE_PREFIX.upper() in title.upper()
        )
        if is_synthetic == synthetic:
            wanted.append(str(row["run_id"]))
    return wanted


def _copy_audit_trail_merge(source_root: Path, target_root: Path) -> list[str]:
    """Copy immutable audit entries that are missing from the target; never remove old history."""
    source_audits = source_root / "audits"
    target_audits = target_root / "audits"
    if not source_audits.is_dir():
        return []
    target_audits.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    for entry in sorted(source_audits.iterdir(), key=lambda item: item.name):
        if not entry.is_dir():
            continue
        if not (entry / "provenance.json").is_file():
            continue
        destination = target_audits / entry.name
        if destination.exists():
            # An incomplete target entry from an interrupted prior run is replaced by the source
            # entry; a complete immutable entry is left untouched.
            if (destination / "provenance.json").is_file():
                continue
            shutil.rmtree(destination)
        temp = target_audits / f".{entry.name}.copy-{uuid.uuid4().hex}"
        try:
            shutil.copytree(entry, temp, ignore=shutil.ignore_patterns(".audit-store.lock"))
            os.replace(temp, destination)
        finally:
            if temp.exists():
                shutil.rmtree(temp, ignore_errors=True)
        copied.append(entry.name)
    return copied


def _matching_audit_record(
    root: Path,
    *,
    run_id: str,
    revision_number: int,
    snapshot_digest: str,
    audit_id: str,
    audit_report: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Return the primary audit entry, never the last diagnostic entry with the same audit id.

    Phase 5.17B P0.2: the three audits can share an audit id and snapshot digest.  Prefer the
    explicit ``audit_group.primary_audit_entry_id``; for legacy rows without a group, accept a
    stored primary-role entry.  Returning a diagnostic as the Workspace's primary was the bug
    this helper avoids.
    """
    try:
        records = list_audit_records(root)
    except Exception:
        return None
    matches: list[dict[str, Any]] = []
    for record in records:
        try:
            number = int(record.get("revision_number"))
        except (TypeError, ValueError):
            continue
        if (
            record.get("run_id") == run_id
            and number == int(revision_number)
            and record.get("snapshot_digest") == snapshot_digest
            and record.get("audit_id") == audit_id
            and str(record.get("calibration_sha256") or "").strip()
        ):
            matches.append(record)
    if not matches:
        return None
    group = (audit_report or {}).get("audit_group")
    explicit_id = ""
    if isinstance(group, dict):
        explicit_id = str(group.get("primary_audit_entry_id") or "").strip()
    if explicit_id:
        for record in matches:
            if record.get("audit_entry_id") == explicit_id:
                return record
        return None
    primary_matches: list[dict[str, Any]] = []
    for record in matches:
        identifiers = record.get("identifiers") or {}
        role = str(
            identifiers.get("audit_role")
            or identifiers.get("primary_or_diagnostic")
            or ""
        ).strip().lower()
        ordinal = identifiers.get("audit_ordinal")
        if role == "primary" or str(ordinal) == "1":
            primary_matches.append(record)
    if primary_matches:
        return sorted(
            primary_matches, key=lambda record: int(record.get("sequence") or 0)
        )[0]
    if len(matches) == 1:
        return matches[0]
    return None


def _import_ledger_rows(
    source_workspace: Path, target_workspace: Path, run_ids: list[str]
) -> dict[str, int]:
    """Import matching decision/provisioning history from another isolated Workspace.

    Only rows for the target contour's run ids are considered.  Existing rows are kept; rows are
    matched on their content so re-running an import is idempotent and no decision is duplicated.
    """
    imported = {"workspace_decisions": 0, "provisioning_confirmations": 0}
    if not run_ids:
        return imported
    source_review = Path(source_workspace) / "review_workflow.db"
    target_review = Path(target_workspace) / "review_workflow.db"
    if source_review.exists() and source_review.resolve() != target_review.resolve():
        source_columns = _table_columns(source_review, "workspace_decisions")
        target_columns = _table_columns(target_review, "workspace_decisions")
        if source_columns and not target_columns:
            # The target ledger may not exist yet; create it with the source schema's columns.
            target_review.parent.mkdir(parents=True, exist_ok=True)
            with sqlite3.connect(target_review) as connection:
                connection.execute(
                    "CREATE TABLE IF NOT EXISTS workspace_decisions ("
                    "decision_id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL, "
                    "revision_number INTEGER NOT NULL, snapshot_digest TEXT NOT NULL, "
                    "decision TEXT NOT NULL, actor_id TEXT NOT NULL, "
                    "actor_role TEXT NOT NULL DEFAULT '', human_reason TEXT NOT NULL DEFAULT '', "
                    "status_label TEXT NOT NULL, status_reason TEXT NOT NULL, "
                    "created_at TEXT NOT NULL, synthetic INTEGER NOT NULL DEFAULT 0)"
                )
        target_columns = _table_columns(target_review, "workspace_decisions")
        if target_columns and target_review.exists():
            with sqlite3.connect(target_review) as connection:
                for name, definition in (
                    ("auth_method", "TEXT NOT NULL DEFAULT ''"),
                    ("session_id", "TEXT NOT NULL DEFAULT ''"),
                    ("auth_source", "TEXT NOT NULL DEFAULT ''"),
                    ("session_proof", "TEXT NOT NULL DEFAULT ''"),
                    ("supersedes_decision_id", "INTEGER"),
                ):
                    if name not in target_columns:
                        connection.execute(
                            f"ALTER TABLE workspace_decisions ADD COLUMN {name} {definition}"
                        )
            target_columns = _table_columns(target_review, "workspace_decisions")
        wanted = [
            "run_id",
            "revision_number",
            "snapshot_digest",
            "decision",
            "actor_id",
            "actor_role",
            "human_reason",
            "status_label",
            "status_reason",
            "created_at",
            "synthetic",
            "auth_method",
            "session_id",
            "auth_source",
            "session_proof",
            "supersedes_decision_id",
        ]
        shared = [column for column in wanted if column in source_columns and column in target_columns]
        if shared and "run_id" in shared:
            placeholders = ",".join("?" for _ in run_ids)
            with _connect_read_only(source_review) as source, sqlite3.connect(target_review) as target:
                rows = source.execute(
                    f"SELECT {', '.join(shared)} FROM workspace_decisions "
                    f"WHERE run_id IN ({placeholders}) ORDER BY decision_id",
                    tuple(run_ids),
                ).fetchall()
                for row in rows:
                    values = [row[column] for column in shared]
                    checks = " AND ".join(f"{column} = ?" for column in shared)
                    exists = target.execute(
                        f"SELECT 1 FROM workspace_decisions WHERE {checks} LIMIT 1", values
                    ).fetchone()
                    if exists:
                        continue
                    cursor = target.execute(
                        f"INSERT INTO workspace_decisions ({', '.join(shared)}) "
                        f"VALUES ({', '.join('?' for _ in shared)})",
                        values,
                    )
                    if cursor.rowcount:
                        imported["workspace_decisions"] += 1
    source_provisioning = Path(source_workspace) / "provisioning.db"
    target_provisioning = Path(target_workspace) / "provisioning.db"
    source_provisioning_columns = _table_columns(source_provisioning, "provisioning_confirmations")
    if (
        source_provisioning.exists()
        and source_provisioning.resolve() != target_provisioning.resolve()
        and source_provisioning_columns
    ):
        placeholders = ",".join("?" for _ in run_ids)
        with _connect_read_only(source_provisioning) as source, sqlite3.connect(
            target_provisioning
        ) as target:
            target.execute(
                "CREATE TABLE IF NOT EXISTS provisioning_confirmations ("
                "run_id TEXT NOT NULL, revision TEXT NOT NULL, reviewer TEXT NOT NULL, "
                "destinations TEXT NOT NULL, created_at TEXT NOT NULL, "
                "PRIMARY KEY (run_id, revision))"
            )
            columns = {
                "run_id": "TEXT",
                "revision": "TEXT",
                "reviewer": "TEXT",
                "destinations": "TEXT",
                "created_at": "TEXT",
                "auth_method": "TEXT",
                "actor_role": "TEXT",
                "session_id": "TEXT",
                "auth_source": "TEXT",
                "session_proof": "TEXT",
            }
            target_cols = _table_columns(target_provisioning, "provisioning_confirmations")
            if target_cols:
                with sqlite3.connect(target_provisioning) as connection:
                    for name in (
                        "auth_method",
                        "actor_role",
                        "session_id",
                        "auth_source",
                        "session_proof",
                    ):
                        if name not in target_cols:
                            connection.execute(
                                f"ALTER TABLE provisioning_confirmations ADD COLUMN {name} "
                                "TEXT NOT NULL DEFAULT ''"
                            )
                target_cols = _table_columns(target_provisioning, "provisioning_confirmations")
            # F-2: only select columns the *source* actually has.  A pre-#449 provisioning DB has
            # no auth_method/session_proof columns; intersecting with source columns keeps the
            # migration working and preserves the existing rows with empty provenance.
            available = [
                name
                for name in columns
                if name in source_provisioning_columns and name in target_cols
            ]
            rows = source.execute(
                f"SELECT {', '.join(available)} FROM provisioning_confirmations "
                f"WHERE run_id IN ({placeholders})",
                tuple(run_ids),
            ).fetchall()
            for row in rows:
                values = [row[column] for column in available]
                cursor = target.execute(
                    f"INSERT OR IGNORE INTO provisioning_confirmations ({', '.join(available)}) "
                    f"VALUES ({', '.join('?' for _ in available)})",
                    values,
                )
                if cursor.rowcount:
                    imported["provisioning_confirmations"] += 1
    return imported


def _read_meta(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    temp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(temp, path)


def _record_history(target: Path, meta: dict[str, Any], entry: dict[str, Any]) -> None:
    history = list(meta.get("refresh_history") or [])
    history.append(entry)
    meta["refresh_history"] = history[-50:]
    _write_json(target / META_FILE, meta)
    with (target / REFRESH_LOG).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _latest_real_summary(target: Path, real_run_ids: list[str]) -> dict[str, Any]:
    reader = WorkspaceReader(
        WorkspaceConfig(
            store_root=target,
            runs_db=target / "runs.db",
            clarifications_db=target / "clarifications.db",
            review_db=target / "review_workflow.db",
            provisioning_db=target / "provisioning.db",
            checkpoint_url=f"sqlite:///{target / 'checkpoints.db'}",
            audit_trail=target / "audit-trail",
            label=REAL_CONTOUR_LABEL,
            synthetic=False,
        )
    )
    if not real_run_ids:
        return {}
    candidates = [rev for rev in reader.revisions() if rev.run_id in set(real_run_ids)]
    if not candidates:
        return {}
    latest = max(candidates, key=lambda rev: (rev.created_at, rev.number))
    return {
        "run_id": latest.run_id,
        "latest_revision": latest.number,
        "latest_revision_label": revision_label(latest.number),
        "latest_snapshot_digest": latest.snapshot_digest,
        "latest_audit_id": latest.audit_id,
        "latest_revision_status": latest.revision_status,
        "revision_count": sum(1 for rev in candidates if rev.run_id == latest.run_id),
        "title": latest.title,
        "audit_report": latest.audit_report,
    }


def refresh_real_workspace(
    target: str | Path,
    *,
    live_root: str | Path = DEFAULT_SCENARIO_B_ROOT,
    migrate_from: str | Path | None = None,
    attempts: int = 3,
) -> dict[str, Any]:
    """Refresh the isolated real Scenario B contour in place.  No live write, no directory delete."""
    target_path = Path(target)
    live_path = Path(live_root)
    _assert_workspace_target(target_path, live_path)
    if (target_path / SYNTHETIC_MARKER).exists():
        raise WorkspaceRefreshError(
            f"refusing to mix the real contour into the synthetic Workspace at {target_path}"
        )
    live_runs = live_path / "runs.db"
    live_clarifications = live_path / "clarifications.db"
    if not live_runs.exists():
        raise WorkspaceRefreshError(f"live Scenario B runs store not found at {live_runs}")
    # P0-03: decide answer preservation and refuse divergent answers BEFORE any write, so a
    # conflict leaves the local Workspace copy fully intact.
    clarification_updates, clarification_extras, clarification_stats = _clarification_merge_plan(
        target_path / "clarifications.db", live_clarifications
    )
    target_path.mkdir(parents=True, exist_ok=True)
    (target_path / REAL_CONTOUR_MARKER).write_text(
        "Real Scenario B review contour — isolated read-only copy of the live runs, clarifications "
        "and audit trail. Refreshed in place; review decisions and provisioning confirmations are "
        "kept in separate local ledgers.\n",
        encoding="utf-8",
    )
    target_runs = target_path / "runs.db"
    target_clarifications = target_path / "clarifications.db"
    before_decisions = _ledger_count(target_path / "review_workflow.db", "workspace_decisions")
    before_provisioning = _ledger_count(
        target_path / "provisioning.db", "provisioning_confirmations"
    )

    copied_audit: list[str] = []
    latest_record: dict[str, Any] = {}
    verification: dict[str, Any] = {}
    matching_entry: dict[str, Any] | None = None
    last_error = ""
    for _attempt in range(max(1, attempts)):
        copied_audit += _copy_audit_trail_merge(live_path / "audit-trail", target_path / "audit-trail")
        verification = verify_audit_store(target_path / "audit-trail")
        if not verification.get("ok"):
            last_error = "; ".join(verification.get("errors") or ["audit trail verification failed"])
            time.sleep(1.0)
            continue
        _atomic_sqlite_copy(live_runs, target_runs)
        if live_clarifications.exists():
            _clarifications_with_preserved_answers(
                live_clarifications,
                target_clarifications,
                clarification_updates,
                clarification_extras,
            )
        else:
            target_clarifications.touch(exist_ok=True)
        real_ids = _run_ids(target_runs, synthetic=False)
        latest_record = _latest_real_summary(target_path, real_ids)
        if not latest_record:
            last_error = "the live runs store has no real Scenario B revision"
            break
        matching_entry = _matching_audit_record(
            target_path / "audit-trail",
            run_id=str(latest_record["run_id"]),
            revision_number=int(latest_record["latest_revision"]),
            snapshot_digest=str(latest_record["latest_snapshot_digest"]),
            audit_id=str(latest_record["latest_audit_id"]),
            audit_report=latest_record.get("audit_report"),
        )
        if matching_entry is not None:
            last_error = ""
            break
        last_error = (
            "the newest revision has no matching audit-trail record yet; waiting for the audit "
            "entry to settle"
        )
        time.sleep(1.5)
    if last_error:
        raise WorkspaceRefreshError(last_error)

    real_ids = _run_ids(target_runs, synthetic=False)
    imported = (
        _import_ledger_rows(Path(migrate_from), target_path, real_ids)
        if migrate_from is not None
        else {"workspace_decisions": 0, "provisioning_confirmations": 0}
    )
    after_decisions = _ledger_count(target_path / "review_workflow.db", "workspace_decisions")
    after_provisioning = _ledger_count(
        target_path / "provisioning.db", "provisioning_confirmations"
    )
    if imported["workspace_decisions"] and after_decisions < before_decisions:
        raise WorkspaceRefreshError("decision history would have been lost during refresh")
    latest_report = latest_record.get("audit_report")
    audit_group = (
        latest_report.get("audit_group") if isinstance(latest_report, dict) else None
    )
    audit_group = audit_group if isinstance(audit_group, dict) else {}
    diagnostic_ids = audit_group.get("diagnostic_audit_entry_ids")
    if not isinstance(diagnostic_ids, list):
        diagnostic_ids = []
    meta = _read_meta(target_path / META_FILE)
    meta.update(
        {
            "kind": "real_scenario_b_review_contour",
            "label": REAL_CONTOUR_LABEL,
            "synthetic": False,
            "target": str(target_path),
            "source_live": str(live_path),
            "latest_run_id": latest_record["run_id"],
            "latest_revision": latest_record["latest_revision"],
            "latest_revision_label": latest_record["latest_revision_label"],
            "latest_snapshot_digest": latest_record["latest_snapshot_digest"],
            "latest_audit_id": latest_record["latest_audit_id"],
            "latest_revision_status": latest_record["latest_revision_status"],
            "latest_title": latest_record["title"],
            "revision_count": latest_record["revision_count"],
            "audit_group_id": str(audit_group.get("audit_group_id") or ""),
            "primary_audit_entry_id": str(
                audit_group.get("primary_audit_entry_id")
                or (matching_entry or {}).get("audit_entry_id")
                or ""
            ),
            "diagnostic_audit_entry_ids": [str(item) for item in diagnostic_ids],
            "run_ids": real_ids,
            "refreshed_at": _now(),
            "audit_trail_integrity": {
                "ok": bool(verification.get("ok")),
                "records": int(verification.get("records") or 0),
                "checked_files": int(verification.get("checked_files") or 0),
                "matching_entry_id": str(matching_entry.get("audit_entry_id") or "")
                if matching_entry
                else "",
                "matching_audit_id": str(matching_entry.get("audit_id") or "")
                if matching_entry
                else "",
            },
            "new_audit_entries": copied_audit,
            "clarifications": clarification_stats,
            "decisions": {
                "before": before_decisions,
                "after": after_decisions,
                "migrated": imported["workspace_decisions"],
                "preserved": after_decisions >= before_decisions,
            },
            "provisioning_confirmations": {
                "before": before_provisioning,
                "after": after_provisioning,
                "migrated": imported["provisioning_confirmations"],
                "preserved": after_provisioning >= before_provisioning,
            },
            "preserved_files": [
                "review_workflow.db",
                "provisioning.db",
                "local-auth-credentials.json",
                "local-auth-users.json",
                "runtime.json",
            ],
        }
    )
    entry = {
        "refreshed_at": meta["refreshed_at"],
        "kind": "real",
        "latest_revision": meta["latest_revision"],
        "latest_snapshot_digest": meta["latest_snapshot_digest"],
        "latest_audit_id": meta["latest_audit_id"],
        "latest_revision_status": meta["latest_revision_status"],
        "audit_trail_ok": meta["audit_trail_integrity"]["ok"],
        "audit_entry": meta["audit_trail_integrity"]["matching_entry_id"],
        "decisions_preserved": meta["decisions"]["preserved"],
        "provisioning_preserved": meta["provisioning_confirmations"]["preserved"],
        "clarification_answers_preserved": meta["clarifications"]["answers_preserved"],
    }
    _record_history(target_path, meta, entry)
    return {**meta, "target": str(target_path), "history_entry": entry}


def refresh_synthetic_workspace(
    target: str | Path,
    *,
    live_root: str | Path = DEFAULT_SCENARIO_B_ROOT,
    migrate_from: str | Path | None = None,
) -> dict[str, Any]:
    """Rebuild the synthetic-only fixtures while preserving the target directory and its decisions."""
    target_path = Path(target)
    live_path = Path(live_root)
    _assert_workspace_target(target_path, live_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    staging = target_path.parent / f".{target_path.name}.synthetic-{uuid.uuid4().hex}"
    try:
        build_workspace(staging, copy_live=False, live_root=live_path)
        target_path.mkdir(parents=True, exist_ok=True)
        before_decisions = _ledger_count(
            target_path / "review_workflow.db", "workspace_decisions"
        )
        before_provisioning = _ledger_count(
            target_path / "provisioning.db", "provisioning_confirmations"
        )
        _atomic_sqlite_copy(staging / "runs.db", target_path / "runs.db")
        _atomic_sqlite_copy(staging / "clarifications.db", target_path / "clarifications.db")
        # Phase 5.17B's synthetic fixture builder writes a complete explicit primary/diagnostic
        # audit group.  Refresh copies those immutable synthetic audit entries into the target
        # audit trail.  Entries are deterministic fixture data; non-colliding older entries are
        # kept, so the synthetic contour never shares or erases the real contour's audit trail.
        source_audits = staging / "audit-trail" / "audits"
        target_audits = target_path / "audit-trail" / "audits"
        target_audits.mkdir(parents=True, exist_ok=True)
        for entry in sorted(source_audits.iterdir()) if source_audits.is_dir() else ():
            if not entry.is_dir():
                continue
            destination = target_audits / entry.name
            if destination.exists():
                shutil.rmtree(destination)
            shutil.copytree(
                entry, destination, ignore=shutil.ignore_patterns(".audit-store.lock")
            )
        shutil.copyfile(staging / SYNTHETIC_MARKER, target_path / SYNTHETIC_MARKER)
        for name in ("review_workflow.db", "provisioning.db", "checkpoints.db"):
            if not (target_path / name).exists():
                (target_path / name).touch()
        synthetic_ids = _run_ids(target_path / "runs.db", synthetic=True)
        imported = (
            _import_ledger_rows(Path(migrate_from), target_path, synthetic_ids)
            if migrate_from is not None
            else {"workspace_decisions": 0, "provisioning_confirmations": 0}
        )
        after_decisions = _ledger_count(
            target_path / "review_workflow.db", "workspace_decisions"
        )
        after_provisioning = _ledger_count(
            target_path / "provisioning.db", "provisioning_confirmations"
        )
        staging_meta = _read_meta(staging / META_FILE)
        meta = _read_meta(target_path / META_FILE)
        meta.update(
            {
                "kind": "synthetic_demo_contour",
                "label": SYNTHETIC_CONTOUR_LABEL,
                "synthetic": True,
                "target": str(target_path),
                "source_live": str(live_path),
                "run_ids": synthetic_ids,
                "refreshed_at": _now(),
                "decisions": {
                    "before": before_decisions,
                    "after": after_decisions,
                    "migrated": imported["workspace_decisions"],
                    "preserved": after_decisions >= before_decisions,
                },
                "provisioning_confirmations": {
                    "before": before_provisioning,
                    "after": after_provisioning,
                    "migrated": imported["provisioning_confirmations"],
                    "preserved": after_provisioning >= before_provisioning,
                },
                "synthetic_run_ids": staging_meta.get("synthetic_run_ids", synthetic_ids),
                "synthetic_revision_number": staging_meta.get("synthetic_revision_number", 5),
                "preserved_files": [
                    "review_workflow.db",
                    "provisioning.db",
                    "local-auth-credentials.json",
                    "local-auth-users.json",
                    "runtime.json",
                ],
            }
        )
        entry = {
            "refreshed_at": meta["refreshed_at"],
            "kind": "synthetic",
            "synthetic_runs": len(synthetic_ids),
            "decisions_preserved": meta["decisions"]["preserved"],
            "provisioning_preserved": meta["provisioning_confirmations"]["preserved"],
        }
        _record_history(target_path, meta, entry)
        return {**meta, "target": str(target_path), "history_entry": entry}
    finally:
        shutil.rmtree(staging, ignore_errors=True)


__all__ = [
    "REAL_CONTOUR_LABEL",
    "REAL_CONTOUR_MARKER",
    "SYNTHETIC_CONTOUR_LABEL",
    "WorkspaceRefreshError",
    "refresh_real_workspace",
    "refresh_synthetic_workspace",
]
