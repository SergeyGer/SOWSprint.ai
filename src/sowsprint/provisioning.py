"""Explicit provisioning confirmation -- a separate human action from approving the document (#298).

Approval says "this revision is fit to publish". It never authorises writing to external systems on its own.
Provisioning needs a second, explicit confirmation bound to the same revision; a changed revision makes an old
confirmation stale. The ledger stores who confirmed what, when, and to which destinations.
"""

from __future__ import annotations

import sqlite3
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


class ProvisioningLedger:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS provisioning_confirmations ("
                "run_id TEXT NOT NULL, revision TEXT NOT NULL, reviewer TEXT NOT NULL, "
                "destinations TEXT NOT NULL, created_at TEXT NOT NULL, "
                "PRIMARY KEY (run_id, revision))"
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def confirm(self, *, run_id: str, revision: str, reviewer: str,
                destinations: list[str] | tuple[str, ...]) -> ProvisioningConfirmation:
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
        )
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO provisioning_confirmations (run_id, revision, reviewer, destinations, created_at) "
                "VALUES (?, ?, ?, ?, ?) ON CONFLICT (run_id, revision) DO NOTHING",
                (record.run_id, record.revision, record.reviewer, ",".join(record.destinations), record.created_at),
            )
        return self.latest(run_id, revision) or record

    def latest(self, run_id: str, revision: str | None = None) -> ProvisioningConfirmation | None:
        query = "SELECT run_id, revision, reviewer, destinations, created_at FROM provisioning_confirmations WHERE run_id = ?"
        args: list[str] = [run_id]
        if revision is not None:
            query += " AND revision = ?"
            args.append(revision)
        query += " ORDER BY created_at DESC LIMIT 1"
        with self._connect() as connection:
            row = connection.execute(query, args).fetchone()
        if row is None:
            return None
        return ProvisioningConfirmation(row[0], row[1], row[2], tuple(row[3].split(",")), row[4])

    def confirmed(self, run_id: str, revision: str) -> bool:
        return self.latest(run_id, revision) is not None
