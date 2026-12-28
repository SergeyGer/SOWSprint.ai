"""Reviewer decisions and provisioning-state readers for the Workspace (Phase 5.15C).

A decision is an explicit human action bound to a ``(run_id, snapshot_digest)`` pair and to the 1-based
user-facing revision number.  One row is appended per action; the newest row for the current digest is the
decision that applies.  A decision for another digest never applies to a changed document — it is shown
as invalidated and the reviewer is asked again.

The stored ``status_reason`` comes from :mod:`sowsprint.workspace.status`, not from the Candidate
Acceptance sentence: a positive acceptance message on a rejected document was the inconsistency this
phase fixes.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from ..provisioning import ProvisioningConfirmation


class WorkspaceDecisionError(ValueError):
    """A review/approval action that the Workspace refuses."""


class UnauthenticatedDecisionError(WorkspaceDecisionError):
    """No authenticated user identity was supplied for a review action."""


class StaleDigestError(WorkspaceDecisionError):
    """The reviewed revision or its exact snapshot digest is no longer current."""


class ApprovalBlockedError(WorkspaceDecisionError):
    """A gate condition blocks approval; the message lists every failed condition."""


class ProvisioningConfirmationRequiredError(WorkspaceDecisionError):
    """Provisioning was requested without the separate explicit confirmation."""


_SCHEMA = """
CREATE TABLE IF NOT EXISTS workspace_decisions (
    decision_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    revision_number INTEGER NOT NULL,
    snapshot_digest TEXT NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('approve', 'reject')),
    actor_id TEXT NOT NULL,
    actor_role TEXT NOT NULL DEFAULT '',
    human_reason TEXT NOT NULL DEFAULT '',
    status_label TEXT NOT NULL,
    status_reason TEXT NOT NULL,
    created_at TEXT NOT NULL,
    synthetic INTEGER NOT NULL DEFAULT 0,
    auth_method TEXT NOT NULL DEFAULT '',
    session_id TEXT NOT NULL DEFAULT '',
    auth_source TEXT NOT NULL DEFAULT '',
    session_proof TEXT NOT NULL DEFAULT '',
    supersedes_decision_id INTEGER
);
CREATE INDEX IF NOT EXISTS idx_workspace_decisions_run
    ON workspace_decisions (run_id, snapshot_digest, decision_id);
"""


@dataclass(frozen=True)
class WorkspaceDecision:
    decision_id: int
    run_id: str
    revision_number: int
    snapshot_digest: str
    decision: str
    actor_id: str
    actor_role: str
    human_reason: str
    status_label: str
    status_reason: str
    created_at: str
    synthetic: bool = False
    #: Provenance of the authority: ``session`` for a server-issued session-bound principal,
    #: ``explicit_test`` for the documented synthetic fixture fallback, empty for legacy rows.
    auth_method: str = ""
    #: Public, non-secret session id recorded with a session-bound write (never the token).
    session_id: str = ""
    auth_source: str = ""
    #: Server-verifiable HMAC proof over the action/run/revision/digest/actor/role/session/expiry
    #: (Issue #449 remediation, F-4).  Empty for legacy rows; populated by WorkspaceService.
    session_proof: str = ""
    #: Set when a session-bound decision explicitly supersedes a legacy/untrusted decision for the
    #: same digest (Issue #449 remediation, F-3).  History rows are kept; the new row is latest.
    supersedes_decision_id: int | None = None

    @property
    def is_approval(self) -> bool:
        return self.decision == "approve"


def _read_rows(path: Path, query: str, args: tuple[object, ...]) -> list[sqlite3.Row]:
    if not path.exists():
        return []
    try:
        connection = sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True)
        connection.row_factory = sqlite3.Row
        try:
            tables = {
                str(row[0])
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                ).fetchall()
            }
            if "workspace_decisions" not in tables:
                return []
            return connection.execute(query, args).fetchall()
        finally:
            connection.close()
    except sqlite3.Error:
        return []


def _row(row: sqlite3.Row) -> WorkspaceDecision:
    available = set(row.keys())

    def _optional(name: str) -> str:
        # Older ledgers created before Issue #449 do not have the provenance columns.  Their rows
        # stay readable and are treated as having no session proof (fail closed for real writes).
        return str(row[name] or "") if name in available else ""

    return WorkspaceDecision(
        decision_id=int(row["decision_id"]),
        run_id=str(row["run_id"]),
        revision_number=int(row["revision_number"]),
        snapshot_digest=str(row["snapshot_digest"]),
        decision=str(row["decision"]),
        actor_id=str(row["actor_id"]),
        actor_role=str(row["actor_role"]),
        human_reason=str(row["human_reason"]),
        status_label=str(row["status_label"]),
        status_reason=str(row["status_reason"]),
        created_at=str(row["created_at"]),
        synthetic=bool(row["synthetic"]),
        auth_method=_optional("auth_method"),
        session_id=_optional("session_id"),
        auth_source=_optional("auth_source"),
        session_proof=_optional("session_proof"),
        supersedes_decision_id=(
            int(row["supersedes_decision_id"])
            if "supersedes_decision_id" in available and row["supersedes_decision_id"] is not None
            else None
        ),
    )


class WorkspaceDecisionLedger:
    """Append-only reviewer decisions in the configured review/workflow DB.

    Constructing the ledger does not create a file; the first write does.  Reads of a missing file or
    table return an empty history rather than creating anything.
    """

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def _ensure(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as connection:
            connection.executescript(_SCHEMA)
            columns = {
                str(row[1])
                for row in connection.execute("PRAGMA table_info(workspace_decisions)").fetchall()
            }
            for name, definition in (
                ("auth_method", "TEXT NOT NULL DEFAULT ''"),
                ("session_id", "TEXT NOT NULL DEFAULT ''"),
                ("auth_source", "TEXT NOT NULL DEFAULT ''"),
                ("session_proof", "TEXT NOT NULL DEFAULT ''"),
                ("supersedes_decision_id", "INTEGER"),
            ):
                if name not in columns:
                    connection.execute(
                        f"ALTER TABLE workspace_decisions ADD COLUMN {name} {definition}"
                    )

    def history(self, run_id: str) -> tuple[WorkspaceDecision, ...]:
        rows = _read_rows(
            self.path,
            "SELECT * FROM workspace_decisions WHERE run_id = ? ORDER BY decision_id",
            (run_id,),
        )
        return tuple(_row(row) for row in rows)

    def decisions_for_digest(self, run_id: str, snapshot_digest: str) -> tuple[WorkspaceDecision, ...]:
        rows = _read_rows(
            self.path,
            "SELECT * FROM workspace_decisions WHERE run_id = ? AND snapshot_digest = ? "
            "ORDER BY decision_id",
            (run_id, snapshot_digest),
        )
        return tuple(_row(row) for row in rows)

    def latest_for_digest(self, run_id: str, snapshot_digest: str) -> WorkspaceDecision | None:
        rows = self.decisions_for_digest(run_id, snapshot_digest)
        return rows[-1] if rows else None

    def record(
        self,
        *,
        run_id: str,
        revision_number: int,
        snapshot_digest: str,
        decision: str,
        actor_id: str,
        actor_role: str,
        status_label: str,
        status_reason: str,
        human_reason: str = "",
        synthetic: bool = False,
        auth_method: str = "",
        session_id: str = "",
        auth_source: str = "",
        session_proof: str = "",
        supersedes_decision_id: int | None = None,
    ) -> WorkspaceDecision:
        actor = (actor_id or "").strip()
        if not actor:
            raise UnauthenticatedDecisionError(
                "An authenticated user identity is required to record an approval or a rejection."
            )
        if decision not in {"approve", "reject"}:
            raise WorkspaceDecisionError(f"unknown decision: {decision!r}")
        if not run_id or not snapshot_digest:
            raise WorkspaceDecisionError("a decision needs the exact run id and snapshot digest")
        if int(revision_number) < 1:
            raise WorkspaceDecisionError("a decision needs the 1-based revision number")
        reason = (human_reason or "").strip()
        if decision == "reject" and not reason:
            raise WorkspaceDecisionError("A rejection requires a reason.")
        if not (status_reason or "").strip():
            raise WorkspaceDecisionError("a decision needs the canonical status reason")
        self._ensure()
        created_at = datetime.now(UTC).isoformat(timespec="seconds")
        with sqlite3.connect(self.path) as connection:
            cursor = connection.execute(
                "INSERT INTO workspace_decisions (run_id, revision_number, snapshot_digest, decision, "
                "actor_id, actor_role, human_reason, status_label, status_reason, created_at, synthetic, "
                "auth_method, session_id, auth_source, session_proof, supersedes_decision_id) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    run_id,
                    int(revision_number),
                    snapshot_digest,
                    decision,
                    actor,
                    (actor_role or "").strip(),
                    reason,
                    status_label,
                    status_reason.strip(),
                    created_at,
                    1 if synthetic else 0,
                    (auth_method or "").strip(),
                    (session_id or "").strip(),
                    (auth_source or "").strip(),
                    (session_proof or "").strip(),
                    int(supersedes_decision_id) if supersedes_decision_id is not None else None,
                ),
            )
            decision_id = int(cursor.lastrowid)
        return WorkspaceDecision(
            decision_id=decision_id,
            run_id=run_id,
            revision_number=int(revision_number),
            snapshot_digest=snapshot_digest,
            decision=decision,
            actor_id=actor,
            actor_role=(actor_role or "").strip(),
            human_reason=reason,
            status_label=status_label,
            status_reason=status_reason.strip(),
            created_at=created_at,
            synthetic=synthetic,
            auth_method=(auth_method or "").strip(),
            session_id=(session_id or "").strip(),
            auth_source=(auth_source or "").strip(),
            session_proof=(session_proof or "").strip(),
            supersedes_decision_id=(
                int(supersedes_decision_id) if supersedes_decision_id is not None else None
            ),
        )


def read_provisioning_confirmation(
    path: str | Path, run_id: str, snapshot_digest: str
) -> ProvisioningConfirmation | None:
    """Read one confirmation without creating the ledger or its table."""
    target = Path(path)
    if not target.exists():
        return None
    try:
        connection = sqlite3.connect(f"file:{target.resolve().as_posix()}?mode=ro", uri=True)
        connection.row_factory = sqlite3.Row
        try:
            tables = {
                str(row[0])
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                ).fetchall()
            }
            if "provisioning_confirmations" not in tables:
                return None
            columns = {
                str(item[1])
                for item in connection.execute(
                    "PRAGMA table_info(provisioning_confirmations)"
                ).fetchall()
            }
            optional = [
                name
                for name in (
                    "auth_method",
                    "actor_role",
                    "session_id",
                    "auth_source",
                    "session_proof",
                )
                if name in columns
            ]
            selected = "run_id, revision, reviewer, destinations, created_at"
            if optional:
                selected += ", " + ", ".join(optional)
            row = connection.execute(
                f"SELECT {selected} FROM provisioning_confirmations "
                "WHERE run_id = ? AND revision = ?",
                (run_id, snapshot_digest),
            ).fetchone()
        finally:
            connection.close()
    except sqlite3.Error:
        return None
    if row is None:
        return None
    available = set(row.keys())

    def _optional(name: str) -> str:
        return str(row[name] or "") if name in available else ""

    return ProvisioningConfirmation(
        run_id=str(row["run_id"]),
        revision=str(row["revision"]),
        reviewer=str(row["reviewer"]),
        destinations=tuple(str(row["destinations"]).split(",")) if row["destinations"] else (),
        created_at=str(row["created_at"]),
        auth_method=_optional("auth_method"),
        actor_role=_optional("actor_role"),
        session_id=_optional("session_id"),
        auth_source=_optional("auth_source"),
        session_proof=_optional("session_proof"),
    )
