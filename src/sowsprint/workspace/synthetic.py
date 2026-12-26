"""Build an isolated, clearly-labelled synthetic Workspace (Phase 5.15C).

The real Scenario B store is never modified.  :func:`build_workspace` optionally copies it (read only) and
then adds ``SYNTHETIC TEST STATE`` runs exercising each business status.  It writes a marker file so the UI
shows the synthetic banner and tests can prove they wrote only under a temporary workspace root.

Every synthetic run is labelled at every surface:

* its title starts with ``SYNTHETIC TEST STATE —``;
* the store root carries the ``SYNTHETIC_TEST_STATE`` marker;
* the launch label says the same;
* a decision recorded in one of these states is marked ``synthetic`` in the ledger.

No approval is fabricated for the real Scenario B run; its copied rows stay undecided.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .config import DEFAULT_SCENARIO_B_ROOT, SYNTHETIC_MARKER

SYNTHETIC_TITLE_PREFIX = "SYNTHETIC TEST STATE — "
SYNTHETIC_RUN_PREFIX = "synthetic-5.15c-"

#: Stable ids so tests and the screenshot script can select a state without parsing titles.
READY_A = f"{SYNTHETIC_RUN_PREFIX}ready-a"
READY_B = f"{SYNTHETIC_RUN_PREFIX}ready-b"
READY_C = f"{SYNTHETIC_RUN_PREFIX}ready-c"
READY_D = f"{SYNTHETIC_RUN_PREFIX}ready-d-invalidation"
CORRECTIONS = f"{SYNTHETIC_RUN_PREFIX}corrections"
CLARIFICATION = f"{SYNTHETIC_RUN_PREFIX}clarification"
REVIEW_REQUIRED = f"{SYNTHETIC_RUN_PREFIX}review-required"
AUDIT_INCOMPLETE = f"{SYNTHETIC_RUN_PREFIX}audit-incomplete"

READY_RUNS = (READY_A, READY_B, READY_C, READY_D)
ALL_SYNTHETIC_RUNS = (
    READY_A,
    READY_B,
    READY_C,
    READY_D,
    CORRECTIONS,
    CLARIFICATION,
    REVIEW_REQUIRED,
    AUDIT_INCOMPLETE,
)

_RUNS_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    title TEXT,
    owner_id TEXT,
    reviewer_id TEXT,
    status TEXT,
    stage TEXT,
    current_version INTEGER,
    publication_mode TEXT,
    jurisdiction TEXT,
    customer_scope TEXT,
    brief TEXT,
    halt_reason TEXT,
    cost_usd REAL,
    created_at TEXT,
    updated_at TEXT
);
CREATE TABLE IF NOT EXISTS revisions (
    run_id TEXT NOT NULL,
    number INTEGER NOT NULL,
    snapshot_hash TEXT NOT NULL,
    audit_passed INTEGER,
    audit_report TEXT NOT NULL DEFAULT '{}',
    plan_hash TEXT NOT NULL DEFAULT '',
    mode TEXT NOT NULL DEFAULT 'dry_run',
    destinations TEXT NOT NULL DEFAULT '[]',
    artifacts TEXT NOT NULL DEFAULT '[]',
    document TEXT NOT NULL DEFAULT '{}',
    parent_digest TEXT NOT NULL DEFAULT '',
    parent_number INTEGER NOT NULL DEFAULT 0,
    parent_audit_id TEXT NOT NULL DEFAULT '',
    audit_id TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT '',
    reason TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (run_id, number)
);
"""

_CLARIFICATIONS_SCHEMA = """
CREATE TABLE IF NOT EXISTS clarification_requests (
    request_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    finding_key TEXT NOT NULL,
    category TEXT NOT NULL,
    location TEXT NOT NULL,
    question TEXT NOT NULL,
    why TEXT NOT NULL,
    status TEXT NOT NULL,
    answer TEXT NOT NULL DEFAULT '',
    answered_by TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    answered_at TEXT NOT NULL DEFAULT '',
    source_revision INTEGER NOT NULL DEFAULT 0,
    origin TEXT NOT NULL DEFAULT ''
);
"""

_SYNTHETIC_ACCEPTANCE_REASON = "removed 1 specific defect(s); no new blockers"


class SyntheticWorkspaceError(RuntimeError):
    """Refused to write outside an isolated workspace directory."""


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _digest(run_id: str, number: int) -> str:
    return hashlib.sha256(f"synthetic-5.15c|{run_id}|{number}".encode()).hexdigest()


def _audit_id(run_id: str) -> str:
    return "audit-" + hashlib.sha256(f"synthetic-audit|{run_id}".encode()).hexdigest()[:16]


def _finding(index: int) -> dict[str, Any]:
    return {
        "category": "ambiguity",
        "severity": "medium",
        "location": f"Synthetic clause {index}",
        "description": (
            f"SYNTHETIC TEST STATE — simulated unresolved finding {index}; not a finding about the real "
            "Scenario B document."
        ),
        "evidence": "Synthetic fixture only; no real document evidence.",
        "remediation": "Synthetic fixture only.",
    }


def _audit_report(
    *,
    run_id: str,
    audit_execution_status: str,
    document_quality_status: str,
    candidate_acceptance_status: str,
    findings: list[dict[str, Any]],
    revision_number: int,
    acceptance_reason: str = _SYNTHETIC_ACCEPTANCE_REASON,
    audit_group: dict[str, Any] | None = None,
) -> dict[str, Any]:
    digest = _digest(run_id, revision_number)
    return {
        "audit_group": audit_group or {},
        "attempt": 1,
        "audit_error": (
            "simulated incomplete audit for SYNTHETIC TEST STATE"
            if audit_execution_status == "INCOMPLETE"
            else ""
        ),
        "audit_execution_status": audit_execution_status,
        "audit_status": "PASS" if document_quality_status == "PASS" else "FAIL",
        "audit_status_reason": "SYNTHETIC TEST STATE — simulated audit status",
        "document_quality_status": document_quality_status,
        "candidate_acceptance_status": candidate_acceptance_status,
        "candidate_acceptance": {
            "accepted": candidate_acceptance_status == "ACCEPTED",
            "candidate_acceptance_status": candidate_acceptance_status,
            "reason": acceptance_reason,
            "removed": ["SYNTHETIC TEST STATE — simulated removed defect"],
            "persisting": [],
            "new_findings": [],
            "new_blockers": [],
        },
        "audit_identifiers": {
            "audit_id": _audit_id(run_id),
            "run_id": run_id,
            "revision": revision_number,
            "snapshot_hash": digest,
            "model": "SYNTHETIC TEST STATE — no model was called",
        },
        "findings": findings,
        "findings_complete": True,
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
        "quality_score": 0.95 if document_quality_status == "PASS" else 0.60,
        "grounding_ratio": 1.0,
        "hallucination_score": 0.0,
        "summary": (
            "SYNTHETIC TEST STATE — generated fixture, not a real audit, not an approval and not a "
            "publication."
        ),
    }


def write_synthetic_audit_group(
    audit_root: Path,
    *,
    run_id: str,
    audit_id: str = "",
    digest: str,
    revision_number: int,
    document: dict[str, Any],
    audit_execution_status: str,
    document_quality_status: str,
    candidate_acceptance_status: str,
    findings: list[dict[str, Any]],
) -> dict[str, Any]:
    """Write the three immutable fixture audit entries and return the explicit binding.

    Phase 5.17B P0.2: the synthetic Workspace must exercise the same explicit
    primary/diagnostic binding as the real three-audit protocol.
    """
    from ..models import SEVERITY_RULES_VERSION
    from ..review.scenario_b_audit_trail import write_audit_record
    from ..review.scenario_b_rules import SCENARIO_B_RULES_VERSION

    audit_id = audit_id or _audit_id(run_id)
    group_id = f"synthetic-audit-group-{run_id}-{revision_number}"
    entries: list[dict[str, Any]] = []
    for ordinal, role in ((1, "primary"), (2, "diagnostic"), (3, "diagnostic")):
        if role == "primary":
            execution = audit_execution_status
            quality = document_quality_status
            acceptance = candidate_acceptance_status
            verdict_findings = findings
        else:
            execution = "PASS"
            quality = "PASS"
            acceptance = "ACCEPTED"
            verdict_findings = []
        final_verdict = {
            "audit_execution_status": execution,
            "document_quality_status": quality,
            "candidate_acceptance_status": acceptance,
            "findings": verdict_findings,
            "human_approval_status": "NOT_REQUESTED",
            "publication_eligibility": "NOT_ELIGIBLE",
            "synthetic": True,
        }
        record = write_audit_record(
            audit_root,
            audit_id=audit_id,
            run_id=run_id,
            revision_number=revision_number,
            attempt=ordinal,
            input_document=document,
            blueprint={"synthetic": True, "scenario": "SYNTHETIC TEST STATE"},
            evidence_block=(
                "SYNTHETIC TEST STATE — generated fixture evidence; not a real audit."
            ),
            template_rules={
                "rules_version": SCENARIO_B_RULES_VERSION,
                "synthetic": True,
            },
            critic_request={"synthetic": True, "audit_role": role},
            raw_response_text="SYNTHETIC TEST STATE — simulated audit response.",
            parsed_response={"synthetic": True, "audit_role": role},
            calibration={
                "severity_rules_version": SEVERITY_RULES_VERSION,
                "synthetic": True,
            },
            deterministic_checks=[],
            final_verdict=final_verdict,
            snapshot_digest=digest,
            identifiers={
                "run_id": run_id,
                "session_id": f"synthetic-workspace-audit-{ordinal}",
                "revision": revision_number,
                "audit_role": role,
                "audit_ordinal": ordinal,
                "primary_or_diagnostic": role,
                "audit_id": audit_id,
                "audit_group_id": group_id,
                "snapshot_hash": digest,
                "model": "SYNTHETIC TEST STATE — no model was called",
                "synthetic": True,
            },
            cost={"synthetic": True, "cost_usd": 0.0},
            provenance={"synthetic_test_state": True, "audit_role": role},
        )
        blocking = sum(
            1
            for item in verdict_findings
            if str(item.get("severity") or "").lower() in {"high", "critical"}
        )
        entries.append(
            {
                "role": role,
                "audit_entry_id": record["audit_entry_id"],
                "audit_id": audit_id,
                "snapshot_digest": digest,
                "rules_version": SCENARIO_B_RULES_VERSION,
                "severity_rules_version": SEVERITY_RULES_VERSION,
                "results": {
                    "audit_execution_status": execution,
                    "document_quality_status": quality,
                    "candidate_acceptance_status": acceptance,
                    "findings_count": len(verdict_findings),
                    "blocking_findings_count": blocking,
                    "quality_score": 0.95 if quality == "PASS" else 0.60,
                    "grounding_ratio": 1.0,
                },
            }
        )
    primary = next(item for item in entries if item["role"] == "primary")
    diagnostics = [item for item in entries if item["role"] == "diagnostic"]
    return {
        "audit_group_id": group_id,
        "audit_id": audit_id,
        "primary_audit_entry_id": primary["audit_entry_id"],
        "diagnostic_audit_entry_ids": [item["audit_entry_id"] for item in diagnostics],
        "snapshot_digest": digest,
        "rules_version": SCENARIO_B_RULES_VERSION,
        "severity_rules_version": SEVERITY_RULES_VERSION,
        "audits": entries,
    }


def _document(*, title: str, revision_number: int) -> dict[str, Any]:
    return {
        "revision": revision_number - 1,
        "title": title,
        "client_name": "SYNTHETIC TEST STATE — not a real customer",
        "vendor_name": "SYNTHETIC TEST STATE — not a real supplier",
        "clauses": [],
        "assumptions_and_dependencies": [
            "SYNTHETIC TEST STATE — this document exists only to exercise the Workspace UI."
        ],
        "generated_at": _now(),
    }


def _specifications() -> list[dict[str, Any]]:
    """The synthetic states, one per business-label / blocked-gate condition."""
    return [
        {
            "run_id": READY_A,
            "title": SYNTHETIC_TITLE_PREFIX + "Ready for approval A (approve, then awaiting provisioning)",
            "run_status": "awaiting_approval",
            "revision_status": "accepted",
            "row_reason": "SYNTHETIC TEST STATE — all checks passed; awaiting a human decision",
            "audit_execution_status": "PASS",
            "document_quality_status": "PASS",
            "candidate_acceptance_status": "ACCEPTED",
            "findings": [],
        },
        {
            "run_id": READY_B,
            "title": SYNTHETIC_TITLE_PREFIX + "Ready for approval B (reject to request changes)",
            "run_status": "awaiting_approval",
            "revision_status": "accepted",
            "row_reason": "SYNTHETIC TEST STATE — all checks passed; awaiting a human decision",
            "audit_execution_status": "PASS",
            "document_quality_status": "PASS",
            "candidate_acceptance_status": "ACCEPTED",
            "findings": [],
        },
        {
            "run_id": READY_C,
            "title": SYNTHETIC_TITLE_PREFIX + "Ready for approval C (left undecided)",
            "run_status": "awaiting_approval",
            "revision_status": "accepted",
            "row_reason": "SYNTHETIC TEST STATE — all checks passed; awaiting a human decision",
            "audit_execution_status": "PASS",
            "document_quality_status": "PASS",
            "candidate_acceptance_status": "ACCEPTED",
            "findings": [],
        },
        {
            "run_id": READY_D,
            "title": SYNTHETIC_TITLE_PREFIX + "Ready for approval D (revision-invalidation fixture)",
            "run_status": "awaiting_approval",
            "revision_status": "accepted",
            "row_reason": "SYNTHETIC TEST STATE — all checks passed; awaiting a human decision",
            "audit_execution_status": "PASS",
            "document_quality_status": "PASS",
            "candidate_acceptance_status": "ACCEPTED",
            "findings": [],
        },
        {
            "run_id": CORRECTIONS,
            "title": SYNTHETIC_TITLE_PREFIX + "Corrections applied — issues remain",
            "run_status": "failed",
            "revision_status": "rejected",
            # Deliberately the old inconsistency: a positive Candidate Acceptance sentence on a
            # rejected row.  The Workspace must not use it as the final status reason.
            "row_reason": _SYNTHETIC_ACCEPTANCE_REASON,
            "audit_execution_status": "PASS",
            "document_quality_status": "FAIL",
            "candidate_acceptance_status": "ACCEPTED",
            "findings": [_finding(1), _finding(2)],
        },
        {
            "run_id": REVIEW_REQUIRED,
            "title": SYNTHETIC_TITLE_PREFIX + "Review required (candidate rejected, findings remain)",
            "run_status": "failed",
            "revision_status": "rejected",
            "row_reason": "SYNTHETIC TEST STATE — candidate rejected; findings remain",
            "audit_execution_status": "PASS",
            "document_quality_status": "FAIL",
            "candidate_acceptance_status": "REJECTED",
            "findings": [_finding(1)],
        },
        {
            "run_id": AUDIT_INCOMPLETE,
            "title": SYNTHETIC_TITLE_PREFIX + "Audit execution incomplete (approval blocked)",
            "run_status": "failed",
            "revision_status": "audited",
            "row_reason": "SYNTHETIC TEST STATE — simulated incomplete audit",
            "audit_execution_status": "INCOMPLETE",
            "document_quality_status": "INCOMPLETE",
            "candidate_acceptance_status": "NOT_EVALUATED",
            "findings": [],
        },
        {
            "run_id": CLARIFICATION,
            "title": SYNTHETIC_TITLE_PREFIX + "Awaiting clarification (open synthetic request)",
            "run_status": "awaiting_clarification",
            "revision_status": "accepted",
            "row_reason": "SYNTHETIC TEST STATE — an open clarification blocks approval",
            "audit_execution_status": "PASS",
            "document_quality_status": "PASS",
            "candidate_acceptance_status": "ACCEPTED",
            "findings": [],
        },
    ]


def _sqlite_ro(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True, timeout=5.0)
    connection.row_factory = sqlite3.Row
    return connection


def _backup_sqlite(source: Path, destination: Path) -> None:
    with _sqlite_ro(source) as reader, sqlite3.connect(destination) as writer:
        reader.backup(writer)


def _ensure_schema(path: Path, schema: str) -> None:
    with sqlite3.connect(path) as connection:
        connection.executescript(schema)


def _assert_workspace_target(target: Path, live_root: Path) -> None:
    resolved = target.resolve()
    live = live_root.resolve()
    if resolved == live or live in resolved.parents:
        raise SyntheticWorkspaceError(
            f"refusing to write the synthetic workspace inside the real Scenario B store ({live})"
        )
    if resolved == Path.cwd().resolve() or resolved == Path("/"):
        raise SyntheticWorkspaceError(f"refusing to use {resolved} as a synthetic workspace root")


def _prepare_target(target: Path, *, live_root: Path) -> bool:
    _assert_workspace_target(target, live_root)
    if target.exists():
        if not (target / SYNTHETIC_MARKER).exists():
            if any(target.iterdir()):
                raise SyntheticWorkspaceError(
                    f"{target} already exists and is not marked as a synthetic workspace; refusing to "
                    "delete it"
                )
        else:
            shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)
    return True


def build_workspace(
    target: str | Path,
    *,
    copy_live: bool = True,
    live_root: str | Path = DEFAULT_SCENARIO_B_ROOT,
) -> dict[str, Any]:
    """Create an isolated workspace copy with synthetic states.

    With ``copy_live=True`` the current Scenario B runs/clarifications/audit-trail are copied read-only
    into ``target`` before synthetic runs are added.  With ``copy_live=False`` only synthetic data is
    written.  The real store is never opened for writing.
    """
    target_path = Path(target)
    live_path = Path(live_root)
    _prepare_target(target_path, live_root=live_path)
    runs_target = target_path / "runs.db"
    clarifications_target = target_path / "clarifications.db"
    audit_target = target_path / "audit-trail"

    source_audit_copied = False
    if copy_live:
        live_runs = live_path / "runs.db"
        live_clarifications = live_path / "clarifications.db"
        if live_runs.exists():
            _backup_sqlite(live_runs, runs_target)
        if live_clarifications.exists():
            _backup_sqlite(live_clarifications, clarifications_target)
        live_audit = live_path / "audit-trail"
        if live_audit.exists():
            source_audit_copied = True
            shutil.copytree(
                live_audit,
                audit_target,
                ignore=shutil.ignore_patterns(".audit-store.lock"),
            )
    runs_target.touch(exist_ok=True)
    clarifications_target.touch(exist_ok=True)
    audit_target.mkdir(parents=True, exist_ok=True)
    for name in ("review_workflow.db", "provisioning.db", "checkpoints.db"):
        (target_path / name).touch(exist_ok=True)

    _ensure_schema(runs_target, _RUNS_SCHEMA)
    _ensure_schema(clarifications_target, _CLARIFICATIONS_SCHEMA)
    # Copying an older schema may leave columns missing in the newly-created synthetic tables; the
    # Scenario B schema is the authority and the workspaces tests use the same MinimalStore columns.
    with sqlite3.connect(runs_target) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(revisions)").fetchall()}
        for name, declaration in (
            ("audit_report", "TEXT NOT NULL DEFAULT '{}'"),
            ("document", "TEXT NOT NULL DEFAULT '{}'"),
            ("status", "TEXT NOT NULL DEFAULT ''"),
            ("reason", "TEXT NOT NULL DEFAULT ''"),
            ("parent_digest", "TEXT NOT NULL DEFAULT ''"),
            ("audit_id", "TEXT NOT NULL DEFAULT ''"),
            ("snapshot_hash", "TEXT NOT NULL DEFAULT ''"),
            ("created_at", "TEXT NOT NULL DEFAULT ''"),
        ):
            if name not in columns:
                connection.execute(f"ALTER TABLE revisions ADD COLUMN {name} {declaration}")
        run_columns = {row[1] for row in connection.execute("PRAGMA table_info(runs)").fetchall()}
        for name, declaration in (
            ("owner_id", "TEXT NOT NULL DEFAULT ''"),
            ("reviewer_id", "TEXT NOT NULL DEFAULT ''"),
            ("status", "TEXT NOT NULL DEFAULT ''"),
            ("current_version", "INTEGER NOT NULL DEFAULT 0"),
            ("created_at", "TEXT NOT NULL DEFAULT ''"),
        ):
            if name not in run_columns:
                connection.execute(f"ALTER TABLE runs ADD COLUMN {name} {declaration}")

    clar_columns_exists = False
    with sqlite3.connect(clarifications_target) as connection:
        clar_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(clarification_requests)").fetchall()
        }
        clar_columns_exists = bool(clar_columns)
        if clar_columns:
            for name, declaration in (
                ("request_id", "TEXT"),
                ("finding_key", "TEXT NOT NULL DEFAULT ''"),
                ("category", "TEXT NOT NULL DEFAULT ''"),
                ("location", "TEXT NOT NULL DEFAULT ''"),
                ("question", "TEXT NOT NULL DEFAULT ''"),
                ("why", "TEXT NOT NULL DEFAULT ''"),
                ("created_at", "TEXT NOT NULL DEFAULT ''"),
                ("source_revision", "INTEGER NOT NULL DEFAULT 0"),
            ):
                if name not in clar_columns:
                    connection.execute(
                        f"ALTER TABLE clarification_requests ADD COLUMN {name} {declaration}"
                    )
    if not clar_columns_exists:
        _ensure_schema(clarifications_target, _CLARIFICATIONS_SCHEMA)

    created_at = _now()
    revision_number = 5
    synthetic_findings: dict[str, int] = {}
    with sqlite3.connect(runs_target) as connection:
        for spec in _specifications():
            run_id = spec["run_id"]
            title = spec["title"]
            document = _document(title=title, revision_number=revision_number)
            digest = _digest(run_id, revision_number)
            audit_group = write_synthetic_audit_group(
                audit_target,
                run_id=run_id,
                digest=digest,
                revision_number=revision_number,
                document=document,
                audit_execution_status=spec["audit_execution_status"],
                document_quality_status=spec["document_quality_status"],
                candidate_acceptance_status=spec["candidate_acceptance_status"],
                findings=spec["findings"],
            )
            report = _audit_report(
                run_id=run_id,
                audit_execution_status=spec["audit_execution_status"],
                document_quality_status=spec["document_quality_status"],
                candidate_acceptance_status=spec["candidate_acceptance_status"],
                findings=spec["findings"],
                revision_number=revision_number,
                audit_group=audit_group,
            )
            connection.execute(
                "INSERT OR REPLACE INTO runs (run_id, title, owner_id, reviewer_id, status, stage, "
                "current_version, publication_mode, jurisdiction, customer_scope, brief, halt_reason, "
                "cost_usd, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    run_id,
                    title,
                    "synthetic-test-owner",
                    "",
                    spec["run_status"],
                    "approval",
                    revision_number,
                    "dry_run",
                    "EU",
                    "SYNTHETIC TEST STATE — no real customer",
                    "SYNTHETIC TEST STATE — no real brief",
                    "",
                    0.0,
                    created_at,
                    created_at,
                ),
            )
            connection.execute(
                "INSERT OR REPLACE INTO revisions (run_id, number, snapshot_hash, audit_passed, "
                "audit_report, plan_hash, mode, destinations, artifacts, document, parent_digest, "
                "parent_number, parent_audit_id, audit_id, status, reason, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    run_id,
                    revision_number,
                    digest,
                    0,
                    json.dumps(report, ensure_ascii=False),
                    "",
                    "dry_run",
                    "[]",
                    "[]",
                    json.dumps(document, ensure_ascii=False),
                    "",
                    0,
                    "",
                    report["audit_identifiers"]["audit_id"],
                    spec["revision_status"],
                    spec["row_reason"],
                    created_at,
                ),
            )
            synthetic_findings[run_id] = len(spec["findings"])

    # Synthetic clarification rows: one run blocked by an open request.
    with sqlite3.connect(clarifications_target) as connection:
        connection.execute(
            "INSERT OR IGNORE INTO clarification_requests (request_id, run_id, finding_key, category, "
            "location, question, why, status, created_at, source_revision, origin) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                "clar-synthetic-5.15c-001",
                CLARIFICATION,
                "SYNTHETIC TEST STATE :: clarification",
                "commercial",
                "Synthetic clause 1",
                "SYNTHETIC TEST STATE — simulated customer question; not a real question.",
                "SYNTHETIC TEST STATE — exercises the Awaiting clarification status.",
                "open",
                created_at,
                revision_number,
                "synthetic",
            ),
        )

    marker = target_path / SYNTHETIC_MARKER
    marker.write_text(
        "SYNTHETIC TEST STATE — isolated Workspace copy built by scripts/phase515c_workspace_setup.py.\n"
        "No human approval, rejection or provisioning confirmation for the real Scenario B document exists\n"
        "in this directory. Synthetic runs are labelled in their titles.\n",
        encoding="utf-8",
    )
    meta = {
        "label": "SYNTHETIC TEST STATE",
        "built_at": created_at,
        "source_live_copy": copy_live,
        "live_source": str(live_path),
        "audit_trail_copied": source_audit_copied,
        "synthetic_run_ids": list(ALL_SYNTHETIC_RUNS),
        "synthetic_revision_number": revision_number,
        "read_only_sources": [
            str(live_path / "runs.db"),
            str(live_path / "clarifications.db"),
            str(live_path / "audit-trail"),
        ],
        "stores": {
            "runs_db": "runs.db",
            "clarifications_db": "clarifications.db",
            "review_db": "review_workflow.db",
            "provisioning_db": "provisioning.db",
            "checkpoints_db": "checkpoints.db",
            "audit_trail": "audit-trail",
        },
    }
    (target_path / "workspace-meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return meta | {"target": str(target_path), "marker": str(marker)}


def reset_synthetic_decisions(
    target: str | Path, *, run_ids: tuple[str, ...] = ALL_SYNTHETIC_RUNS, live_root: str | Path = DEFAULT_SCENARIO_B_ROOT
) -> dict[str, int]:
    """Delete only synthetic reviewer decisions and provisioning confirmations."""
    target_path = Path(target)
    _assert_workspace_target(target_path, Path(live_root))
    if not (target_path / SYNTHETIC_MARKER).exists():
        raise SyntheticWorkspaceError(
            f"{target_path} is not marked as a synthetic workspace; refusing to reset decisions"
        )
    removed = {"workspace_decisions": 0, "provisioning_confirmations": 0}
    if not run_ids:
        return removed
    placeholders = ",".join("?" for _ in run_ids)
    review_db = target_path / "review_workflow.db"
    if review_db.exists():
        with sqlite3.connect(review_db) as connection:
            tables = {
                row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            if "workspace_decisions" in tables:
                cursor = connection.execute(
                    f"DELETE FROM workspace_decisions WHERE run_id IN ({placeholders})", tuple(run_ids)
                )
                removed["workspace_decisions"] = cursor.rowcount
    provisioning_db = target_path / "provisioning.db"
    if provisioning_db.exists():
        with sqlite3.connect(provisioning_db) as connection:
            tables = {
                row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            if "provisioning_confirmations" in tables:
                cursor = connection.execute(
                    f"DELETE FROM provisioning_confirmations WHERE run_id IN ({placeholders})",
                    tuple(run_ids),
                )
                removed["provisioning_confirmations"] = cursor.rowcount
    return removed


def synthetic_run_title(run_id: str) -> str:
    for spec in _specifications():
        if spec["run_id"] == run_id:
            return str(spec["title"])
    raise KeyError(run_id)
