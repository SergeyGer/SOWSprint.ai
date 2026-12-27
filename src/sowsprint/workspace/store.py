"""Read-only access to the isolated Scenario B stores used by the Workspace (Phase 5.15C).

The Workspace reads runs/revisions, clarification requests and audit-trail provenance.  It never writes
those stores: every connection here uses SQLite's ``mode=ro`` URI.  Reviewer decisions and provisioning
confirmations live in separate ledgers under the same configured root (see :mod:`sowsprint.workspace.
decisions`).  If a store is missing or unreadable the reader returns an explicit problem instead of an
empty, approving-looking state.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import WorkspaceConfig
from .revisions import revision_label as label_for
from .revisions import validate_revision_mapping


class WorkspaceStoreError(RuntimeError):
    """The Scenario B runs store could not be read."""


def _connect_read_only(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(
        f"file:{path.resolve().as_posix()}?mode=ro", uri=True, timeout=5.0
    )
    connection.row_factory = sqlite3.Row
    return connection


def _field(row: sqlite3.Row, keys: set[str], name: str) -> Any:
    return row[name] if name in keys else None


def _json_object(raw: Any, field: str) -> tuple[dict[str, Any] | None, str]:
    if raw is None or raw == "":
        return None, f"{field} is empty"
    if isinstance(raw, dict):
        return raw, ""
    try:
        value = json.loads(raw)
    except (TypeError, ValueError) as exc:
        return None, f"{field} is not valid JSON ({type(exc).__name__})"
    if not isinstance(value, dict):
        return None, f"{field} is not a JSON object"
    return value, ""


def _upper(value: Any) -> str:
    return str(value or "").strip().upper()


@dataclass(frozen=True)
class RevisionRecord:
    """One saved Scenario B revision row plus the parts of its save the gate needs."""

    run_id: str
    title: str
    number: int
    snapshot_digest: str
    audit_id: str
    revision_status: str
    row_reason: str
    parent_digest: str
    audit_report: dict[str, Any] | None
    audit_report_error: str
    document: dict[str, Any] | None
    document_error: str
    is_latest: bool
    created_at: str = ""

    @property
    def revision_label(self) -> str:
        return label_for(self.number)

    @property
    def internal_document_index(self) -> int | None:
        if not isinstance(self.document, dict):
            return None
        raw = self.document.get("revision")
        try:
            return int(raw)
        except (TypeError, ValueError):
            return None

    @property
    def numbering_consistent(self) -> bool:
        return validate_revision_mapping(self.document, revision_row_number=self.number)[0]

    @property
    def numbering_detail(self) -> str:
        return validate_revision_mapping(self.document, revision_row_number=self.number)[1]

    @property
    def audit_execution_status(self) -> str:
        if self.audit_report is None:
            return "INCOMPLETE"
        raw = self.audit_report.get("audit_execution_status")
        if raw:
            return _upper(raw)
        if self.audit_report.get("audit_error"):
            return "ERROR"
        return "INCOMPLETE"

    @property
    def document_quality_status(self) -> str:
        if self.audit_report is None:
            return "INCOMPLETE"
        return _upper(self.audit_report.get("document_quality_status")) or "INCOMPLETE"

    @property
    def candidate_acceptance_status(self) -> str:
        if self.audit_report is None:
            return "NOT_EVALUATED"
        raw = self.audit_report.get("candidate_acceptance_status")
        if not raw:
            nested = self.audit_report.get("candidate_acceptance")
            if isinstance(nested, dict):
                raw = nested.get("candidate_acceptance_status")
        return _upper(raw) or "NOT_EVALUATED"

    @property
    def candidate_acceptance_reason(self) -> str:
        """The positive/negative Candidate Acceptance sentence, kept separate from human approval."""
        if not isinstance(self.audit_report, dict):
            return ""
        nested = self.audit_report.get("candidate_acceptance")
        if isinstance(nested, dict):
            return str(nested.get("reason") or "")
        return ""

    @property
    def candidate_acceptance_stored_status(self) -> str:
        if not isinstance(self.audit_report, dict):
            return ""
        nested = self.audit_report.get("candidate_acceptance")
        if isinstance(nested, dict):
            return str(nested.get("candidate_acceptance_status") or "")
        return ""

    @property
    def findings(self) -> list[dict[str, Any]] | None:
        if self.audit_report is None:
            return None
        raw = self.audit_report.get("findings")
        if raw is None:
            return None
        if not isinstance(raw, list):
            return None
        return [item for item in raw if isinstance(item, dict)]

    @property
    def blocking_findings_count(self) -> int:
        findings = self.findings or []
        return sum(
            1
            for finding in findings
            if str(finding.get("severity") or "").strip().lower() in {"high", "critical"}
        )

    @property
    def synthetic(self) -> bool:
        return self.title.upper().startswith("SYNTHETIC TEST STATE")

    @property
    def human_approval_status(self) -> str:
        if not isinstance(self.audit_report, dict):
            return "NOT_REQUESTED"
        return _upper(self.audit_report.get("human_approval_status")) or "NOT_REQUESTED"

    @property
    def publication_eligibility(self) -> str:
        if not isinstance(self.audit_report, dict):
            return "NOT_ELIGIBLE"
        return _upper(self.audit_report.get("publication_eligibility")) or "NOT_ELIGIBLE"


@dataclass(frozen=True)
class RunSummary:
    run_id: str
    title: str
    status: str
    latest_number: int
    revision_count: int
    created_at: str = ""

    @property
    def latest_label(self) -> str:
        return label_for(self.latest_number)

    @property
    def synthetic(self) -> bool:
        return self.title.upper().startswith("SYNTHETIC TEST STATE")


class WorkspaceReader:
    """Read-only reader for the configured Scenario B stores."""

    def __init__(self, config: WorkspaceConfig) -> None:
        self.config = config

    # -- runs and revisions -------------------------------------------------------------
    def revisions(self) -> tuple[RevisionRecord, ...]:
        path = self.config.runs_db
        if not path.exists():
            raise WorkspaceStoreError(f"Scenario B runs store not found at {path}")
        try:
            with _connect_read_only(path) as connection:
                columns = {
                    row["name"]
                    for row in connection.execute("PRAGMA table_info(revisions)").fetchall()
                }
                if not columns:
                    raise WorkspaceStoreError(f"the runs store {path} has no revisions table")
                wanted = [
                    "run_id",
                    "number",
                    "snapshot_hash",
                    "audit_report",
                    "document",
                    "audit_id",
                    "status",
                    "reason",
                    "parent_digest",
                    "created_at",
                ]
                available = [column for column in wanted if column in columns]
                sql = "SELECT " + ", ".join(available) + " FROM revisions ORDER BY run_id, number"
                rows = connection.execute(sql).fetchall()
                titles: dict[str, str] = {}
                if {row["name"] for row in connection.execute("PRAGMA table_info(runs)").fetchall()}:
                    for run in connection.execute("SELECT run_id, title FROM runs").fetchall():
                        titles[str(run["run_id"])] = str(run["title"] or "")
            latest: dict[str, int] = {}
            for row in rows:
                run_id = str(row["run_id"])
                latest[run_id] = max(latest.get(run_id, 0), int(row["number"]))
            records = []
            for row in rows:
                row_keys = set(row.keys())
                run_id = str(row["run_id"])
                number = int(row["number"])
                audit_report, audit_error = _json_object(
                    _field(row, row_keys, "audit_report"), "audit_report"
                )
                document, document_error = _json_object(
                    _field(row, row_keys, "document"), "document"
                )
                records.append(
                    RevisionRecord(
                        run_id=run_id,
                        title=titles.get(run_id) or run_id,
                        number=number,
                        snapshot_digest=str(_field(row, row_keys, "snapshot_hash") or ""),
                        audit_id=str(_field(row, row_keys, "audit_id") or ""),
                        revision_status=str(_field(row, row_keys, "status") or ""),
                        row_reason=str(_field(row, row_keys, "reason") or ""),
                        parent_digest=str(_field(row, row_keys, "parent_digest") or ""),
                        audit_report=audit_report,
                        audit_report_error=audit_error if _field(row, row_keys, "audit_report") else "",
                        document=document,
                        document_error=document_error if _field(row, row_keys, "document") else "",
                        is_latest=number == latest.get(run_id, number),
                        created_at=str(_field(row, row_keys, "created_at") or ""),
                    )
                )
            return tuple(records)
        except WorkspaceStoreError:
            raise
        except sqlite3.Error as exc:
            raise WorkspaceStoreError(
                f"the Scenario B runs store at {path} could not be read ({type(exc).__name__})"
            ) from exc

    def runs(self) -> tuple[RunSummary, ...]:
        revisions = self.revisions()
        summaries: dict[str, RunSummary] = {}
        try:
            with _connect_read_only(self.config.runs_db) as connection:
                columns = {
                    row["name"]
                    for row in connection.execute("PRAGMA table_info(runs)").fetchall()
                }
                if columns:
                    wanted = ["run_id", "title", "status", "created_at"]
                    available = [column for column in wanted if column in columns]
                    sql = "SELECT " + ", ".join(available) + " FROM runs"
                    for row in connection.execute(sql).fetchall():
                        run_id = str(row["run_id"])
                        summaries[run_id] = RunSummary(
                            run_id=run_id,
                            title=str(row["title"] or run_id) if "title" in available else run_id,
                            status=str(row["status"] or "") if "status" in available else "",
                            latest_number=0,
                            revision_count=0,
                            created_at=(
                                str(row["created_at"] or "") if "created_at" in available else ""
                            ),
                        )
        except sqlite3.Error:
            # Revisions remain the source of selectable runs; a missing runs-row is not fatal.
            pass

        grouped: dict[str, list[RevisionRecord]] = {}
        for revision in revisions:
            grouped.setdefault(revision.run_id, []).append(revision)
        result: list[RunSummary] = []
        for run_id, items in grouped.items():
            latest = max(items, key=lambda item: item.number)
            base = summaries.get(run_id)
            result.append(
                RunSummary(
                    run_id=run_id,
                    title=base.title if base else latest.title,
                    status=base.status if base else latest.revision_status,
                    latest_number=latest.number,
                    revision_count=len(items),
                    created_at=base.created_at if base and base.created_at else latest.created_at,
                )
            )
        # Newest first, so an isolated-copy run and its synthetic siblings are easy to find.
        result.sort(key=lambda item: (item.created_at, item.latest_number), reverse=True)
        return tuple(result)

    def latest_revision(self, run_id: str) -> RevisionRecord | None:
        candidates = [rev for rev in self.revisions() if rev.run_id == run_id]
        return max(candidates, key=lambda rev: rev.number) if candidates else None

    def revision(self, run_id: str, number: int) -> RevisionRecord | None:
        return next(
            (rev for rev in self.revisions() if rev.run_id == run_id and rev.number == number),
            None,
        )

    # -- clarifications -----------------------------------------------------------------
    def _clarification_select(self, connection: sqlite3.Connection) -> str:
        """Read-only column list; ``applied_revision`` is optional on older stores (P1-06)."""
        columns = {
            str(row[1])
            for row in connection.execute("PRAGMA table_info(clarification_requests)").fetchall()
        }
        names = [
            "request_id",
            "run_id",
            "finding_key",
            "category",
            "location",
            "question",
            "why",
            "status",
            "answer",
            "answered_by",
            "answered_at",
            "source_revision",
            "created_at",
            "origin",
        ]
        if "applied_revision" in columns:
            names.append("applied_revision")
        return ", ".join(names)

    def clarification_requests(self, run_id: str) -> tuple[tuple[dict[str, Any], ...], str]:
        """Every clarification request for a run (open, answered or closed), plus an error string."""
        path = self.config.clarifications_db
        if not path.exists():
            return (), f"clarification store not found at {path}"
        try:
            with _connect_read_only(path) as connection:
                tables = {
                    str(row[0])
                    for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'table'"
                    ).fetchall()
                }
                if "clarification_requests" not in tables:
                    return (), "the clarification store has no clarification_requests table"
                rows = connection.execute(
                    f"SELECT {self._clarification_select(connection)} "
                    "FROM clarification_requests WHERE run_id = ? "
                    "ORDER BY created_at, request_id",
                    (run_id,),
                ).fetchall()
            return tuple(dict(row) for row in rows), ""
        except sqlite3.Error as exc:
            return (), f"clarification store unavailable ({type(exc).__name__})"

    def all_clarifications(self) -> tuple[tuple[dict[str, Any], ...], str]:
        """Every clarification request across runs, read only (Workspace Clarifications page)."""
        path = self.config.clarifications_db
        if not path.exists():
            return (), f"clarification store not found at {path}"
        try:
            with _connect_read_only(path) as connection:
                tables = {
                    str(row[0])
                    for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'table'"
                    ).fetchall()
                }
                if "clarification_requests" not in tables:
                    return (), "the clarification store has no clarification_requests table"
                rows = connection.execute(
                    f"SELECT {self._clarification_select(connection)} "
                    "FROM clarification_requests ORDER BY created_at, request_id"
                ).fetchall()
            return tuple(dict(row) for row in rows), ""
        except sqlite3.Error as exc:
            return (), f"clarification store unavailable ({type(exc).__name__})"

    def open_clarifications(self, run_id: str) -> tuple[tuple[dict[str, Any], ...], str]:
        """Open/partially answered requests for a run, plus an error string when unverifiable."""
        requests, error = self.clarification_requests(run_id)
        if error:
            return (), error
        return (
            tuple(
                request
                for request in requests
                if str(request.get("status") or "").strip().lower()
                in {"open", "partially_answered"}
            ),
            "",
        )

    # -- audit trail provenance (read only) ---------------------------------------------
    def audit_trail_entry(
        self,
        audit_id: str,
        snapshot_digest: str,
        *,
        audit_report: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any] | None, str]:
        """Resolve the explicit primary audit entry, never ``matches[-1]``.

        Phase 5.17B P0.2: the audit id is shared by the primary and the two diagnostic
        entries.  A binding with ``primary_audit_entry_id`` is authoritative.  For legacy
        revisions the method accepts a unique entry whose provenance names the primary role;
        several equally plausible matches are ambiguous and return no entry.
        """
        if not audit_id or not snapshot_digest:
            return None, "the revision has no audit id or snapshot digest to verify"
        root = self.config.audit_trail
        if not root.exists():
            return None, f"audit trail not found at {root}"
        try:
            from ..review.scenario_b_audit_trail import list_audit_records

            records = list_audit_records(root)
        except Exception as exc:
            return None, f"audit trail could not be read ({type(exc).__name__})"
        matches = [
            record
            for record in records
            if record.get("audit_id") == audit_id
            and record.get("snapshot_digest") == snapshot_digest
            and "calibration_sha256" in record
        ]
        if not matches:
            return None, "no audit-trail entry matches this audit id and snapshot digest"
        binding = (
            (audit_report or {}).get("audit_group")
            if isinstance(audit_report, dict)
            else None
        )
        explicit_id = ""
        if isinstance(binding, dict):
            explicit_id = str(binding.get("primary_audit_entry_id") or "")
        if explicit_id:
            explicit = [
                record for record in matches if record.get("audit_entry_id") == explicit_id
            ]
            if len(explicit) != 1:
                return None, (
                    f"the explicit primary audit entry {explicit_id} could not be resolved "
                    "unambiguously"
                )
            record = explicit[0]
            return (
                {
                    "entry_id": record.get("audit_entry_id"),
                    "sequence": record.get("sequence"),
                },
                f"audit trail entry {record.get('audit_entry_id')} is the explicitly bound "
                "primary audit entry",
            )
        primary_matches = []
        for record in matches:
            identifiers = record.get("identifiers") or {}
            role = str(
                identifiers.get("audit_role")
                or identifiers.get("primary_or_diagnostic")
                or ""
            ).strip().lower()
            if role == "primary":
                primary_matches.append(record)
        if len(primary_matches) == 1:
            record = primary_matches[0]
            return (
                {
                    "entry_id": record.get("audit_entry_id"),
                    "sequence": record.get("sequence"),
                },
                f"audit trail entry {record.get('audit_entry_id')} is the unique primary audit "
                "entry matching this audit id and snapshot digest",
            )
        if len(matches) > 1:
            return None, (
                "the audit trail is ambiguous: several entries match this audit id and snapshot "
                "digest and no explicit primary binding exists"
            )
        record = matches[0]
        return (
            {"entry_id": record.get("audit_entry_id"), "sequence": record.get("sequence")},
            f"audit trail entry {record.get('audit_entry_id')} matches this audit id and snapshot digest",
        )
