"""Explicit provisioning confirmation -- a separate human action from approving the document (#298).

Approval says "this revision is fit to publish". It never authorises writing to external systems on its own.
Provisioning needs a second, explicit confirmation bound to the same revision; a changed revision makes an old
confirmation stale. The ledger stores who confirmed what, when, and to which destinations.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path


@dataclass(frozen=True)
class ProvisioningConfirmation:
    run_id: str
    revision: str
    reviewer: str
    destinations: tuple[str, ...]
    created_at: str
    #: Issue #449 provenance: ``session`` when a server-issued session authorised the confirmation,
    #: ``explicit_test`` for the synthetic fallback, empty for legacy rows.  The bearer token is
    #: never stored; only this public session id and the trusted role string.
    auth_method: str = ""
    actor_role: str = ""
    session_id: str = ""
    auth_source: str = ""
    #: Server-verifiable HMAC proof over the confirmation authority (Issue #449 remediation, F-4).
    #: Never contains a bearer token; legacy rows have an empty proof and fail closed for publication.
    session_proof: str = ""


def has_valid_session_proof(
    confirmation: ProvisioningConfirmation,
    *,
    now: float | None = None,
    require_unexpired: bool = True,
) -> bool:
    """Whether a confirmation carries a genuine session proof for its exact fields.

    This is a server-side cryptographic check only; the trusted-role binding remains the job of the
    publication evaluator (which re-resolves the confirmer from ``SOWSPRINT_AUTH_USERS``).
    """
    if (
        (confirmation.auth_method or "").strip() != "session"
        or not (confirmation.session_id or "").strip()
        or not (confirmation.session_proof or "").strip()
    ):
        return False
    from .workspace.session_proof import verify_session_proof

    return verify_session_proof(
        confirmation.session_proof,
        action="confirm_provisioning",
        run_id=confirmation.run_id,
        snapshot_digest=confirmation.revision,
        actor_id=confirmation.reviewer,
        actor_role=confirmation.actor_role,
        session_id=confirmation.session_id,
        auth_source=confirmation.auth_source,
        destinations=confirmation.destinations,
        now=now,
        require_unexpired=require_unexpired,
    )


class ProvisioningConfirmationConflictError(ValueError):
    """A currently trusted confirmation exists and the requested confirmation differs.

    Issue #451 (R-1): the caller must not receive success while leaving a different trusted row
    authoritative.  The row is never overwritten; a trusted confirmation becomes replaceable only
    after its session proof expires or its actor is no longer trusted.
    """


class ProvisioningLedger:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS provisioning_confirmations ("
                "run_id TEXT NOT NULL, revision TEXT NOT NULL, reviewer TEXT NOT NULL, "
                "destinations TEXT NOT NULL, created_at TEXT NOT NULL, "
                "auth_method TEXT NOT NULL DEFAULT '', actor_role TEXT NOT NULL DEFAULT '', "
                "session_id TEXT NOT NULL DEFAULT '', auth_source TEXT NOT NULL DEFAULT '', "
                "session_proof TEXT NOT NULL DEFAULT '', "
                "PRIMARY KEY (run_id, revision))"
            )
            columns = {
                str(row[1])
                for row in connection.execute(
                    "PRAGMA table_info(provisioning_confirmations)"
                ).fetchall()
            }
            for name in (
                "auth_method",
                "actor_role",
                "session_id",
                "auth_source",
                "session_proof",
            ):
                if name not in columns:
                    connection.execute(
                        f"ALTER TABLE provisioning_confirmations ADD COLUMN {name} "
                        "TEXT NOT NULL DEFAULT ''"
                    )
            # Remediation evidence for F-3: a legacy/untrusted row that is superseded by a fresh
            # session-bound confirmation is archived here before the authoritative row is updated.
            connection.execute(
                "CREATE TABLE IF NOT EXISTS provisioning_confirmation_history ("
                "run_id TEXT NOT NULL, revision TEXT NOT NULL, reviewer TEXT NOT NULL, "
                "destinations TEXT NOT NULL, created_at TEXT NOT NULL, "
                "auth_method TEXT NOT NULL DEFAULT '', actor_role TEXT NOT NULL DEFAULT '', "
                "session_id TEXT NOT NULL DEFAULT '', auth_source TEXT NOT NULL DEFAULT '', "
                "session_proof TEXT NOT NULL DEFAULT '', archived_at TEXT NOT NULL, "
                "archived_reason TEXT NOT NULL DEFAULT '')"
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    @contextmanager
    def _write_transaction(self) -> Iterator[sqlite3.Connection]:
        """One atomic read-check-write transaction; a failure rolls back archive and update."""
        connection = sqlite3.connect(self.path, timeout=5.0, isolation_level=None)
        connection.execute("PRAGMA busy_timeout = 5000")
        try:
            connection.execute("BEGIN IMMEDIATE")
            yield connection
            connection.execute("COMMIT")
        except BaseException:
            with suppress(sqlite3.Error):
                connection.execute("ROLLBACK")
            raise
        finally:
            connection.close()

    @staticmethod
    def _same_request(
        existing: ProvisioningConfirmation, record: ProvisioningConfirmation
    ) -> bool:
        existing_destinations = {
            str(item).strip() for item in existing.destinations if str(item).strip()
        }
        requested_destinations = {
            str(item).strip() for item in record.destinations if str(item).strip()
        }
        return existing_destinations == requested_destinations

    def confirm(
        self,
        *,
        run_id: str,
        revision: str,
        reviewer: str,
        destinations: list[str] | tuple[str, ...],
        auth_method: str = "",
        actor_role: str = "",
        session_id: str = "",
        auth_source: str = "",
        session_proof: str = "",
        existing_is_trusted: Callable[[ProvisioningConfirmation], bool] | None = None,
    ) -> ProvisioningConfirmation:
        """Record the explicit confirmation and return the authoritative row.

        Issue #449 remediation (F-3) plus Issue #451 (R-1): a legacy/raw row, or a row whose
        session proof is missing/invalid/expired **or whose author no longer holds the trusted
        role** (checked by ``existing_is_trusted`` when supplied), can be superseded by a fresh
        session-bound confirmation.  A currently trusted session-bound row is never overwritten:
        a request for the same destination set is idempotent, while different destinations raise
        :class:`ProvisioningConfirmationConflictError` instead of reporting false success.  A
        raw/legacy call never weakens a trusted row.  The superseded row is archived in
        ``provisioning_confirmation_history`` in the same transaction as the update, so a failed
        update cannot leave a partial archive behind.
        """
        reviewer = reviewer.strip()
        if not run_id or not revision:
            raise ValueError("a provisioning confirmation needs a run and a revision")
        if not reviewer:
            raise ValueError("a provisioning confirmation needs a named reviewer")
        if not destinations:
            raise ValueError("a provisioning confirmation needs at least one destination")
        record = ProvisioningConfirmation(
            run_id=run_id,
            revision=revision,
            reviewer=reviewer,
            destinations=tuple(destinations),
            created_at=datetime.now(UTC).isoformat(),
            auth_method=(auth_method or "").strip(),
            actor_role=(actor_role or "").strip(),
            session_id=(session_id or "").strip(),
            auth_source=(auth_source or "").strip(),
            session_proof=(session_proof or "").strip(),
        )
        new_is_trusted = has_valid_session_proof(record)
        with self._write_transaction() as connection:
            existing = self._select_confirmation(connection, run_id, revision)
            if existing is None:
                connection.execute(
                    "INSERT INTO provisioning_confirmations (run_id, revision, reviewer, "
                    "destinations, created_at, auth_method, actor_role, session_id, auth_source, "
                    "session_proof) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    self._values(record),
                )
            else:
                if existing_is_trusted is not None:
                    existing_trusted = bool(existing_is_trusted(existing))
                else:
                    existing_trusted = has_valid_session_proof(existing)
                if new_is_trusted and not existing_trusted:
                    # Explicit remediation: archive the legacy/untrusted row and let the fresh
                    # session-bound confirmation become the authoritative record.
                    connection.execute(
                        "INSERT INTO provisioning_confirmation_history (run_id, revision, reviewer, "
                        "destinations, created_at, auth_method, actor_role, session_id, auth_source, "
                        "session_proof, archived_at, archived_reason) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            *self._values(existing),
                            datetime.now(UTC).isoformat(),
                            "superseded by a session-bound provisioning confirmation",
                        ),
                    )
                    connection.execute(
                        "UPDATE provisioning_confirmations SET reviewer = ?, destinations = ?, "
                        "created_at = ?, auth_method = ?, actor_role = ?, session_id = ?, "
                        "auth_source = ?, session_proof = ? WHERE run_id = ? AND revision = ?",
                        (
                            record.reviewer,
                            ",".join(record.destinations),
                            record.created_at,
                            record.auth_method,
                            record.actor_role,
                            record.session_id,
                            record.auth_source,
                            record.session_proof,
                            record.run_id,
                            record.revision,
                        ),
                    )
                elif new_is_trusted and existing_trusted and not self._same_request(
                    existing, record
                ):
                    raise ProvisioningConfirmationConflictError(
                        "a trusted provisioning confirmation already exists for this run/revision "
                        f"(by {existing.reviewer!r} for "
                        f"{', '.join(existing.destinations) or 'no destinations'}); the requested "
                        f"destinations ({', '.join(record.destinations) or 'none'}) were not "
                        "recorded. A trusted confirmation is never overwritten; it becomes "
                        "replaceable only once its session proof expires or its author is no "
                        "longer trusted."
                    )
                # Otherwise keep the existing row: a trusted confirmation is never replaced by a
                # different write, and a raw/legacy call can never weaken one.
        return self.latest(run_id, revision) or record

    @staticmethod
    def _values(record: ProvisioningConfirmation) -> tuple[object, ...]:
        return (
            record.run_id,
            record.revision,
            record.reviewer,
            ",".join(record.destinations),
            record.created_at,
            record.auth_method,
            record.actor_role,
            record.session_id,
            record.auth_source,
            record.session_proof,
        )

    @staticmethod
    def _select_confirmation(
        connection: sqlite3.Connection, run_id: str, revision: str
    ) -> ProvisioningConfirmation | None:
        row = connection.execute(
            "SELECT run_id, revision, reviewer, destinations, created_at, auth_method, "
            "actor_role, session_id, auth_source, session_proof "
            "FROM provisioning_confirmations WHERE run_id = ? AND revision = ?",
            (run_id, revision),
        ).fetchone()
        return None if row is None else ProvisioningLedger._from_row(row)

    def latest(self, run_id: str, revision: str | None = None) -> ProvisioningConfirmation | None:
        query = (
            "SELECT run_id, revision, reviewer, destinations, created_at, auth_method, actor_role, "
            "session_id, auth_source, session_proof FROM provisioning_confirmations WHERE run_id = ?"
        )
        args: list[str] = [run_id]
        if revision is not None:
            query += " AND revision = ?"
            args.append(revision)
        query += " ORDER BY created_at DESC LIMIT 1"
        with self._connect() as connection:
            row = connection.execute(query, args).fetchone()
        return None if row is None else self._from_row(row)

    @staticmethod
    def _from_row(row: tuple[object, ...]) -> ProvisioningConfirmation:
        return ProvisioningConfirmation(
            str(row[0]),
            str(row[1]),
            str(row[2]),
            tuple(str(row[3]).split(",")) if row[3] else (),
            str(row[4]),
            auth_method=str(row[5] or ""),
            actor_role=str(row[6] or ""),
            session_id=str(row[7] or ""),
            auth_source=str(row[8] or ""),
            session_proof=str(row[9] or ""),
        )

    def history(self, run_id: str, revision: str | None = None) -> tuple[ProvisioningConfirmation, ...]:
        """Superseded legacy/untrusted rows archived by :meth:`confirm` (remediation evidence)."""
        query = (
            "SELECT run_id, revision, reviewer, destinations, created_at, auth_method, actor_role, "
            "session_id, auth_source, session_proof FROM provisioning_confirmation_history "
            "WHERE run_id = ?"
        )
        args: list[str] = [run_id]
        if revision is not None:
            query += " AND revision = ?"
            args.append(revision)
        query += " ORDER BY archived_at"
        try:
            with self._connect() as connection:
                rows = connection.execute(query, args).fetchall()
        except sqlite3.Error:
            return ()
        return tuple(self._from_row(row) for row in rows)

    def confirmed(self, run_id: str, revision: str) -> bool:
        return self.latest(run_id, revision) is not None
