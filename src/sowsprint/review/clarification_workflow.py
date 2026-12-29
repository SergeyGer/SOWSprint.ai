"""Clarification Questions workflow state (Phase 5.1, P1.1).

Persists the questions a run must ask the customer before any commercial or organisational term can be written,
stores the customer's answer verbatim, and builds a requirements addendum from the answers. It never invents prices,
payment terms, requisites or obligations: only the customer's own words are recorded and fed back to the requirements.
The Workspace UI and the correction-cycle hook call this store; the deterministic gate stops automatic repair of the
affected findings while a question is open.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import sqlite3
import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from .clarification import build_clarification_questions, classify_finding

DEFAULT_DB = "data/clarifications.db"
OPEN = "open"
PARTIAL = "partially_answered"
ANSWERED = "answered"


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


@dataclass(frozen=True)
class ClarificationRequest:
    request_id: str
    run_id: str
    finding_key: str
    category: str
    location: str
    question: str
    why: str
    status: str = OPEN
    answer: str = ""
    answered_by: str = ""
    created_at: str = ""
    answered_at: str = ""
    source_revision: int = 0
    origin: str = ""


def request_id_for(run_id: str, finding_key: str) -> str:
    return "clar-" + hashlib.sha256(f"{run_id}|{finding_key}".encode()).hexdigest()[:16]


class ClarificationStore:
    """SQLite persistence for clarification requests and answers, one row per (run, finding)."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = str(path or os.environ.get("SOWSPRINT_CLARIFICATION_DB", DEFAULT_DB))
        self._lock = threading.Lock()
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        with self._lock:
            self._db.execute(
                """CREATE TABLE IF NOT EXISTS clarification_requests (
                    request_id TEXT PRIMARY KEY, run_id TEXT NOT NULL, finding_key TEXT NOT NULL,
                    category TEXT NOT NULL, location TEXT NOT NULL, question TEXT NOT NULL, why TEXT NOT NULL,
                    status TEXT NOT NULL, answer TEXT NOT NULL DEFAULT '', answered_by TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL, answered_at TEXT NOT NULL DEFAULT '',
                    source_revision INTEGER NOT NULL DEFAULT 0, origin TEXT NOT NULL DEFAULT '',
                    applied_revision INTEGER NOT NULL DEFAULT 0
                )"""
            )
            columns = {row["name"] for row in self._db.execute("PRAGMA table_info(clarification_requests)")}
            if "source_revision" not in columns:
                self._db.execute(
                    "ALTER TABLE clarification_requests ADD COLUMN source_revision INTEGER NOT NULL DEFAULT 0"
                )
            if "origin" not in columns:
                self._db.execute("ALTER TABLE clarification_requests ADD COLUMN origin TEXT NOT NULL DEFAULT ''")
            if "applied_revision" not in columns:
                self._db.execute(
                    "ALTER TABLE clarification_requests ADD COLUMN applied_revision INTEGER NOT NULL DEFAULT 0"
                )
            self._db.execute(
                """CREATE TABLE IF NOT EXISTS clarification_provenance (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    request_id TEXT NOT NULL DEFAULT '',
                    event TEXT NOT NULL,
                    recorded_at TEXT NOT NULL,
                    source_revision INTEGER NOT NULL DEFAULT 0,
                    origin TEXT NOT NULL DEFAULT '',
                    audit_entry_id TEXT NOT NULL DEFAULT '',
                    audit_role TEXT NOT NULL DEFAULT '',
                    finding_id TEXT NOT NULL DEFAULT '',
                    finding_key TEXT NOT NULL DEFAULT '',
                    answer_sha256 TEXT NOT NULL DEFAULT '',
                    applied_revision INTEGER NOT NULL DEFAULT 0,
                    verified_revision INTEGER NOT NULL DEFAULT 0,
                    verified_document_sha256 TEXT NOT NULL DEFAULT '',
                    verification_note TEXT NOT NULL DEFAULT '',
                    previous_json TEXT NOT NULL DEFAULT '{}',
                    details_json TEXT NOT NULL DEFAULT '{}'
                )"""
            )
            self._db.commit()

    def close(self) -> None:
        self._db.close()

    @staticmethod
    def _row(row: sqlite3.Row) -> ClarificationRequest:
        # Later schema additions (applied_revision) are deliberately not dataclass fields: the
        # historical Scenario B row hashes include the dataclass fields, and answering must not
        # change what a saved question looks like.  Use ``applied_revision_of`` to read it.
        allowed = {field.name for field in dataclasses.fields(ClarificationRequest)}
        return ClarificationRequest(
            **{key: value for key, value in dict(row).items() if key in allowed}
        )

    def request_from_finding(
        self,
        run_id: str,
        finding: dict,
        finding_key: str,
        *,
        source_revision: int | None = None,
        origin: str | None = None,
        audit_entry_id: str | None = None,
        audit_role: str | None = None,
        finding_id: str | None = None,
    ) -> ClarificationRequest:
        """Create (or return the existing) question for a finding that needs a customer answer.

        Phase 5.20A OD-4: provenance is part of creation, not a later repair.  The caller may
        pass the revision/audit/finding explicitly, or the finding may carry the metadata
        keys ``source_revision``, ``origin``, ``audit_entry_id``, ``audit_role`` and
        ``finding_id``.  When only audit/finding identifiers are available, a stable origin
        string is composed so the row remains traceable.  A legacy caller with no metadata
        keeps the historical defaults (0 / empty) and no provenance row is added.
        """
        questions = build_clarification_questions([finding])
        if not questions:
            raise ValueError("the finding does not require a customer clarification")
        q = questions[0]
        request_id = request_id_for(run_id, finding_key)
        resolved_source = int(
            source_revision
            if source_revision is not None
            else (finding.get("source_revision") or 0)
        )
        resolved_origin = str(
            origin if origin is not None else (finding.get("origin") or "")
        ).strip()
        resolved_audit = str(
            audit_entry_id
            if audit_entry_id is not None
            else (finding.get("audit_entry_id") or "")
        ).strip()
        resolved_role = str(
            audit_role
            if audit_role is not None
            else (finding.get("audit_role") or "")
        ).strip()
        resolved_finding = str(
            finding_id
            if finding_id is not None
            else (finding.get("finding_id") or "")
        ).strip()
        if not resolved_origin and (resolved_audit or resolved_finding):
            parts = []
            if resolved_source:
                parts.append(f"Revision {resolved_source}")
            if resolved_role:
                parts.append(f"{resolved_role} audit")
            if resolved_audit:
                parts.append(resolved_audit)
            if resolved_finding:
                parts.append(f"finding {resolved_finding}")
            resolved_origin = ", ".join(parts)
        with self._lock:
            existing = self._db.execute(
                "SELECT * FROM clarification_requests WHERE request_id = ?", (request_id,)
            ).fetchone()
            if existing is not None:
                return self._row(existing)
            self._db.execute(
                "INSERT INTO clarification_requests (request_id, run_id, finding_key, category, location, question, why, status, created_at, source_revision, origin) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (request_id, run_id, finding_key, q.category, str(finding.get("location") or ""),
                 q.question, q.why, OPEN, _now(), resolved_source, resolved_origin),
            )
            if resolved_source or resolved_origin or resolved_audit or resolved_finding:
                self._insert_provenance(
                    request_id=request_id,
                    event="created",
                    source_revision=resolved_source,
                    origin=resolved_origin,
                    audit_entry_id=resolved_audit,
                    audit_role=resolved_role,
                    finding_id=resolved_finding,
                    finding_key=finding_key,
                    details={"status": OPEN},
                )
            self._db.commit()
            row = self._db.execute(
                "SELECT * FROM clarification_requests WHERE request_id = ?", (request_id,)
            ).fetchone()
            return self._row(row)

    def requests_from_findings(
        self,
        run_id: str,
        findings: list[dict],
        keys: list[str] | None = None,
        *,
        source_revision: int | None = None,
        origin: str | None = None,
        audit_entry_id: str | None = None,
        audit_role: str | None = None,
        finding_id: str | None = None,
    ) -> list[ClarificationRequest]:
        """Persist one question per human-category finding; other findings are ignored.

        Provenance defaults may be supplied once for the whole batch; per-finding metadata
        keys override them.
        """
        out: list[ClarificationRequest] = []
        for index, finding in enumerate(findings):
            if not classify_finding(finding).needs_human:
                continue
            key = keys[index] if keys and index < len(keys) else (
                f"{str(finding.get('location') or '').strip()} :: {str(finding.get('description') or '').strip()}"
            )
            out.append(
                self.request_from_finding(
                    run_id,
                    finding,
                    key,
                    source_revision=source_revision,
                    origin=origin,
                    audit_entry_id=audit_entry_id,
                    audit_role=audit_role,
                    finding_id=finding_id,
                )
            )
        return out

    def _insert_provenance(
        self,
        *,
        request_id: str = "",
        event: str,
        source_revision: int = 0,
        origin: str = "",
        audit_entry_id: str = "",
        audit_role: str = "",
        finding_id: str = "",
        finding_key: str = "",
        answer: str = "",
        applied_revision: int = 0,
        verified_revision: int = 0,
        verified_document_sha256: str = "",
        verification_note: str = "",
        previous: dict | None = None,
        details: dict | None = None,
        recorded_at: str = "",
    ) -> None:
        """Append one immutable provenance/history event (caller holds the lock)."""
        self._db.execute(
            "INSERT INTO clarification_provenance (request_id, event, recorded_at, source_revision, origin, "
            "audit_entry_id, audit_role, finding_id, finding_key, answer_sha256, applied_revision, "
            "verified_revision, verified_document_sha256, verification_note, previous_json, details_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                request_id,
                event,
                recorded_at or _now(),
                int(source_revision or 0),
                str(origin or ""),
                str(audit_entry_id or ""),
                str(audit_role or ""),
                str(finding_id or ""),
                str(finding_key or ""),
                hashlib.sha256(str(answer).encode("utf-8")).hexdigest() if answer else "",
                int(applied_revision or 0),
                int(verified_revision or 0),
                str(verified_document_sha256 or ""),
                str(verification_note or ""),
                json.dumps(previous or {}, sort_keys=True, ensure_ascii=False),
                json.dumps(details or {}, sort_keys=True, ensure_ascii=False),
            ),
        )

    def record_provenance(
        self,
        *,
        request_id: str = "",
        event: str,
        source_revision: int = 0,
        origin: str = "",
        audit_entry_id: str = "",
        audit_role: str = "",
        finding_id: str = "",
        finding_key: str = "",
        answer: str = "",
        applied_revision: int = 0,
        verified_revision: int = 0,
        verified_document_sha256: str = "",
        verification_note: str = "",
        previous: dict | None = None,
        details: dict | None = None,
        recorded_at: str = "",
    ) -> None:
        """Append a provenance event publicly (for history-preserving provenance repair)."""
        with self._lock:
            self._insert_provenance(
                request_id=request_id,
                event=event,
                source_revision=source_revision,
                origin=origin,
                audit_entry_id=audit_entry_id,
                audit_role=audit_role,
                finding_id=finding_id,
                finding_key=finding_key,
                answer=answer,
                applied_revision=applied_revision,
                verified_revision=verified_revision,
                verified_document_sha256=verified_document_sha256,
                verification_note=verification_note,
                previous=previous,
                details=details,
                recorded_at=recorded_at,
            )
            self._db.commit()

    def raw_row(self, request_id: str) -> dict | None:
        """Return every persisted column of a request (including applied_revision)."""
        with self._lock:
            row = self._db.execute(
                "SELECT * FROM clarification_requests WHERE request_id = ?", (request_id,)
            ).fetchone()
        return None if row is None else dict(row)

    def provenance_rows(self, request_id: str | None = None) -> list[dict]:
        """Return append-only provenance events, oldest first."""
        with self._lock:
            if request_id is None:
                rows = self._db.execute(
                    "SELECT * FROM clarification_provenance ORDER BY id"
                ).fetchall()
            else:
                rows = self._db.execute(
                    "SELECT * FROM clarification_provenance WHERE request_id = ? ORDER BY id",
                    (request_id,),
                ).fetchall()
        return [dict(row) for row in rows]

    def list_requests(self, run_id: str) -> list[ClarificationRequest]:
        with self._lock:
            rows = self._db.execute(
                "SELECT * FROM clarification_requests WHERE run_id = ? ORDER BY created_at, request_id", (run_id,)
            ).fetchall()
        return [self._row(row) for row in rows]

    def open_requests(self, run_id: str) -> list[ClarificationRequest]:
        """Open and partially answered questions: both continue to block approval and automatic repair."""
        return [r for r in self.list_requests(run_id) if r.status in (OPEN, PARTIAL)]

    def all_open(self) -> list[ClarificationRequest]:
        """Every open question across runs, oldest first (Workspace list)."""
        with self._lock:
            rows = self._db.execute(
                "SELECT * FROM clarification_requests WHERE status IN (?, ?) ORDER BY created_at, request_id",
                (OPEN, PARTIAL),
            ).fetchall()
        return [self._row(row) for row in rows]

    def answered_run_ids(self) -> list[str]:
        """Runs that have at least one answered question, for addendum display and revision follow-up."""
        with self._lock:
            rows = self._db.execute(
                "SELECT DISTINCT run_id FROM clarification_requests WHERE status = ? ORDER BY run_id", (ANSWERED,)
            ).fetchall()
        return [row["run_id"] for row in rows]

    def get_request(self, request_id: str) -> ClarificationRequest | None:
        """Read one request by its stable request id."""
        with self._lock:
            row = self._db.execute(
                "SELECT * FROM clarification_requests WHERE request_id = ?", (request_id,)
            ).fetchone()
        return None if row is None else self._row(row)

    def answer(
        self,
        request_id: str,
        answer: str,
        *,
        answered_by: str = "",
        complete: bool = True,
        revision: int = 0,
        origin: str | None = None,
        source_revision: int | None = None,
        applied_revision: int | None = None,
        answered_at: str | None = None,
    ) -> ClarificationRequest:
        """Store the customer's answer verbatim; an empty answer is refused, never invented.

        ``complete=False`` stores a partially answered question: it remains open for approval and automatic repair.

        Phase 5.17 UAT P1-06: answering never severs the question's link to the revision that
        asked it.  The existing ``source_revision`` and ``origin`` are preserved unless an explicit
        non-empty value is supplied.  The revision in which the answer is recorded is stored
        separately in ``applied_revision`` (``applied_revision`` wins over the legacy ``revision``
        keyword, which older callers used for the same purpose).
        """
        text = str(answer or "").strip()
        if not text:
            raise ValueError("a clarification answer cannot be empty")
        with self._lock:
            row = self._db.execute(
                "SELECT * FROM clarification_requests WHERE request_id = ?", (request_id,)
            ).fetchone()
            if row is None:
                raise KeyError(f"clarification request {request_id} does not exist")
            kept_source = int(row["source_revision"] or 0)
            kept_origin = str(row["origin"] or "")
            new_source = kept_source
            if source_revision is not None and int(source_revision) > 0:
                new_source = int(source_revision)
            new_origin = kept_origin
            if origin is not None and str(origin).strip():
                new_origin = str(origin).strip()
            applied = int(
                applied_revision
                if applied_revision is not None
                else (revision if revision else int(row["applied_revision"] or 0))
            )
            self._db.execute(
                "UPDATE clarification_requests SET status = ?, answer = ?, answered_by = ?, answered_at = ?, "
                "source_revision = ?, origin = ?, applied_revision = ? WHERE request_id = ?",
                (
                    ANSWERED if complete else PARTIAL,
                    text,
                    answered_by,
                    answered_at or _now(),
                    new_source,
                    new_origin,
                    applied,
                    request_id,
                ),
            )
            self._db.commit()
            updated = self._db.execute(
                "SELECT * FROM clarification_requests WHERE request_id = ?", (request_id,)
            ).fetchone()
            return self._row(updated)

    def applied_revision_of(self, request_id: str) -> int:
        """The revision in which the answer was recorded in the Workspace (0 when unknown)."""
        with self._lock:
            row = self._db.execute(
                "SELECT applied_revision FROM clarification_requests WHERE request_id = ?",
                (request_id,),
            ).fetchone()
        if row is None:
            raise KeyError(f"clarification request {request_id} does not exist")
        return int(row["applied_revision"] or 0)

    def auto_repair_allowed(self, run_id: str, finding_key: str) -> bool:
        """Automatic repair of a question's affected findings stops while its answer is open."""
        with self._lock:
            row = self._db.execute(
                "SELECT status FROM clarification_requests WHERE request_id = ?",
                (request_id_for(run_id, finding_key),),
            ).fetchone()
        return row is None or row["status"] == ANSWERED

    def requirements_addendum(self, run_id: str) -> str:
        """Customer answers in their own words, ready to update the requirements and trigger a new revision."""
        answered = [r for r in self.list_requests(run_id) if r.status == ANSWERED]
        if not answered:
            return ""
        lines = ["Customer clarifications (verbatim answers; no terms were inferred):"]
        for r in answered:
            lines.append(
                f"- [{r.location}] {r.question} (source revision {r.source_revision})\n  Customer answer: {r.answer}"
            )
        return "\n".join(lines)


def clarification_gate(store: ClarificationStore, run_id: str, findings: list[dict]) -> dict:
    """Stop automatic repair of human-category findings while their question is unanswered; raise new questions."""
    created = store.requests_from_findings(run_id, findings)
    open_requests = store.open_requests(run_id)
    blocked = {r.finding_key for r in open_requests}
    auto = [f for f in findings if classify_finding(f).category not in ("missing_commercial_or_organisational_data", "customer_contradiction")]
    return {
        "created": created,
        "open": open_requests,
        "blocked_finding_keys": sorted(blocked),
        "auto_repair_findings": auto,
        "requires_customer_answer": bool(open_requests),
    }


def open_questions_for(run_id: str, path: str | Path | None = None) -> list[ClarificationRequest]:
    """Open questions for a run, read through a short-lived store connection."""
    store = ClarificationStore(path)
    try:
        return store.open_requests(run_id)
    finally:
        store.close()


def question_payloads(requests: list[ClarificationRequest]) -> list[dict]:
    """JSON-serialisable question payloads for graph state and the Workspace."""
    return [
        {"request_id": r.request_id, "run_id": r.run_id, "finding_key": r.finding_key, "category": r.category,
         "location": r.location, "question": r.question, "why": r.why, "status": r.status}
        for r in requests
    ]


def clarification_blocks_approval(run_id: str, path: str | Path | None = None) -> bool:
    """True while any clarification question for the run is unanswered."""
    return bool(open_questions_for(run_id, path))


def requirements_with_clarifications(scope: dict, addendum: str) -> dict:
    """Return a copy of the requirements scope with the customer's verbatim answers included as constraints."""
    enriched = dict(scope)
    constraints = list(enriched.get("constraints") or [])
    if addendum and addendum not in constraints:
        constraints.append(addendum)
    enriched["constraints"] = constraints
    return enriched
