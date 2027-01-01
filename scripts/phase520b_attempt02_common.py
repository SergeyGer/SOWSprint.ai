"""Paths and isolated-copy helpers for Phase 5.20B Attempt 02."""

from __future__ import annotations

import contextlib
import json
import pathlib
import shutil
import sqlite3
import sys
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import phase520b_common as common  # noqa: E402
import phase520b_run as base_runner  # noqa: E402

from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_phase520b_attempt02 as attempt  # noqa: E402

DOCS = common.DOCS

ATTEMPT02_AUTHORIZATION = DOCS / "phase5.20b-attempt02-authorization.json"
ATTEMPT02_JOURNAL = DOCS / "phase5.20b-attempt02-call-journal.jsonl"
ATTEMPT02_PREFLIGHT = DOCS / "phase5.20b-attempt02-preflight.json"
ATTEMPT02_LIVE_RESULT = DOCS / "phase5.20b-attempt02-live-result.json"
ATTEMPT02_AUDIT_REPORT = DOCS / "phase5.20b-attempt02-audit-report.json"
ATTEMPT02_BUDGET = DOCS / "phase5.20b-attempt02-budget.json"
ATTEMPT02_HISTORY = DOCS / "phase5.20b-attempt02-attempt-history.jsonl"
ATTEMPT02_OFFLINE_DRYRUN = DOCS / "phase5.20b-attempt02-offline-dryrun.json"
ATTEMPT02_PROTECTED_BASELINE = DOCS / "phase5.20b-attempt02-protected-baseline.json"
ATTEMPT02_READINESS_JSON = DOCS / "phase5.20b-attempt02-readiness.json"
ATTEMPT02_READINESS_MD = DOCS / "phase5.20b-attempt02-readiness-report.md"
ATTEMPT02_WORKSPACE_STATUS = DOCS / "phase5.20b-attempt02-workspace-status.json"
ATTEMPT02_OWNER_DECISION = pathlib.Path(
    "/root/.dsh/attachments/v1/files/d4/"
    "d42d918e6a34dab940103c20247943f5bf62dfb500a37c8076204acbd860c11f/"
    "SOWSprint_PR455_Decision_RU.md"
)
ATTEMPT02_ATTACHED_TEST_SHA256 = (
    "c370b3415e327636b33ef9c0836f4caa01497e71e9b4746b101cad7b2c1ae62f"
)

CALL_CAPTURE = {
    ordinal: DOCS / f"phase5.20b-attempt02-audit-call-{ordinal}.json"
    for ordinal in (1, 2, 3)
}
AUDIT_REPORT_ORDINAL = {
    ordinal: DOCS / f"phase5.20b-attempt02-audit-{ordinal}-report.json"
    for ordinal in (1, 2, 3)
}
INPUT_FREEZE_SUMMARY = {
    ordinal: DOCS / f"phase5.20b-attempt02-input-freeze-{ordinal}.json"
    for ordinal in (1, 2, 3)
}
MANDATE_PREFLIGHT_ORDINAL = {
    ordinal: DOCS / f"phase5.20b-attempt02-mandate-preflight-{ordinal}.json"
    for ordinal in (1, 2, 3)
}


@dataclass(frozen=True)
class Attempt02Paths:
    """All mutable and read-only paths needed by one Attempt 02 cycle."""

    state_root: pathlib.Path
    runs_db: pathlib.Path
    clarifications_db: pathlib.Path
    review_db: pathlib.Path
    provisioning_db: pathlib.Path
    audit_root: pathlib.Path
    budget_ledger: pathlib.Path
    old_authorization: pathlib.Path
    old_journal: pathlib.Path
    old_preflight: pathlib.Path
    new_authorization: pathlib.Path
    new_journal: pathlib.Path
    new_preflight: pathlib.Path
    new_result: pathlib.Path
    new_audit_report: pathlib.Path
    new_budget: pathlib.Path
    new_history: pathlib.Path
    new_workspace_status: pathlib.Path
    call_captures: dict[int, pathlib.Path] = field(default_factory=dict)
    audit_reports: dict[int, pathlib.Path] = field(default_factory=dict)
    freeze_summaries: dict[int, pathlib.Path] = field(default_factory=dict)
    mandate_preflights: dict[int, pathlib.Path] = field(default_factory=dict)
    isolated: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "state_root": str(self.state_root),
            "runs_db": str(self.runs_db),
            "clarifications_db": str(self.clarifications_db),
            "review_db": str(self.review_db),
            "provisioning_db": str(self.provisioning_db),
            "audit_root": str(self.audit_root),
            "budget_ledger": str(self.budget_ledger),
            "old_authorization": str(self.old_authorization),
            "old_journal": str(self.old_journal),
            "old_preflight": str(self.old_preflight),
            "new_authorization": str(self.new_authorization),
            "new_journal": str(self.new_journal),
            "new_preflight": str(self.new_preflight),
            "new_result": str(self.new_result),
            "new_audit_report": str(self.new_audit_report),
            "new_budget": str(self.new_budget),
            "new_history": str(self.new_history),
            "new_workspace_status": str(self.new_workspace_status),
            "isolated": self.isolated,
        }


def live_paths() -> Attempt02Paths:
    state_root = ROOT / "data" / "scenario_b_live"
    return Attempt02Paths(
        state_root=state_root,
        runs_db=common.RUNS_DB,
        clarifications_db=common.CLARIFICATION_DB,
        review_db=state_root / "review_workflow.db",
        provisioning_db=state_root / "provisioning.db",
        audit_root=common.AUDIT_ROOT,
        budget_ledger=common.BUDGET_LEDGER,
        old_authorization=DOCS / "phase5.20b-owner-authorization.json",
        old_journal=DOCS / "phase5.20b-call-journal.jsonl",
        old_preflight=DOCS / "phase5.20b-preflight.json",
        new_authorization=ATTEMPT02_AUTHORIZATION,
        new_journal=ATTEMPT02_JOURNAL,
        new_preflight=ATTEMPT02_PREFLIGHT,
        new_result=ATTEMPT02_LIVE_RESULT,
        new_audit_report=ATTEMPT02_AUDIT_REPORT,
        new_budget=ATTEMPT02_BUDGET,
        new_history=ATTEMPT02_HISTORY,
        new_workspace_status=ATTEMPT02_WORKSPACE_STATUS,
        call_captures=dict(CALL_CAPTURE),
        audit_reports=dict(AUDIT_REPORT_ORDINAL),
        freeze_summaries=dict(INPUT_FREEZE_SUMMARY),
        mandate_preflights=dict(MANDATE_PREFLIGHT_ORDINAL),
        isolated=False,
    )


def _copy_sqlite_read_only(source: pathlib.Path, destination: pathlib.Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    source_uri = f"file:{source.resolve().as_posix()}?mode=ro"
    source_connection = sqlite3.connect(source_uri, uri=True)
    destination_connection = sqlite3.connect(destination)
    try:
        source_connection.backup(destination_connection)
    finally:
        destination_connection.close()
        source_connection.close()


def _copy_if_exists(source: pathlib.Path, destination: pathlib.Path) -> None:
    if source.is_file():
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)


def isolated_paths(live: Attempt02Paths, root: str | pathlib.Path) -> Attempt02Paths:
    """Build a fully isolated copy of the post-0028 state under ``root``."""
    base = pathlib.Path(root)
    state = base / "state"
    out = base / "out"
    if state.exists():
        shutil.rmtree(state)
    if out.exists():
        shutil.rmtree(out)
    state.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    _copy_sqlite_read_only(live.runs_db, state / "runs.db")
    _copy_sqlite_read_only(live.clarifications_db, state / "clarifications.db")
    shutil.copytree(live.audit_root, state / "audit-trail")
    _copy_if_exists(live.review_db, state / "review_workflow.db")
    _copy_if_exists(live.provisioning_db, state / "provisioning.db")
    _copy_if_exists(live.budget_ledger, state / "phase5.12b-budget.json")
    _copy_if_exists(live.old_authorization, state / "attempt01-authorization.json")
    _copy_if_exists(live.old_journal, state / "attempt01-call-journal.jsonl")
    _copy_if_exists(live.old_preflight, state / "attempt01-preflight.json")
    _copy_if_exists(live.new_authorization, state / "attempt02-authorization.json")
    _copy_if_exists(live.new_journal, state / "attempt02-call-journal.jsonl")
    _copy_if_exists(live.new_preflight, state / "attempt02-preflight.json")
    result = Attempt02Paths(
        state_root=state,
        runs_db=state / "runs.db",
        clarifications_db=state / "clarifications.db",
        review_db=state / "review_workflow.db",
        provisioning_db=state / "provisioning.db",
        audit_root=state / "audit-trail",
        budget_ledger=state / "phase5.12b-budget.json",
        old_authorization=state / "attempt01-authorization.json",
        old_journal=state / "attempt01-call-journal.jsonl",
        old_preflight=state / "attempt01-preflight.json",
        new_authorization=state / "attempt02-authorization.json",
        new_journal=state / "attempt02-call-journal.jsonl",
        new_preflight=state / "attempt02-preflight.json",
        new_result=out / ATTEMPT02_LIVE_RESULT.name,
        new_audit_report=out / ATTEMPT02_AUDIT_REPORT.name,
        new_budget=out / ATTEMPT02_BUDGET.name,
        new_history=out / ATTEMPT02_HISTORY.name,
        new_workspace_status=out / ATTEMPT02_WORKSPACE_STATUS.name,
        call_captures={k: out / CALL_CAPTURE[k].name for k in CALL_CAPTURE},
        audit_reports={k: out / AUDIT_REPORT_ORDINAL[k].name for k in AUDIT_REPORT_ORDINAL},
        freeze_summaries={k: out / INPUT_FREEZE_SUMMARY[k].name for k in INPUT_FREEZE_SUMMARY},
        mandate_preflights={k: out / MANDATE_PREFLIGHT_ORDINAL[k].name for k in MANDATE_PREFLIGHT_ORDINAL},
        isolated=True,
    )
    return result


@contextlib.contextmanager
def isolated_environment(paths: Attempt02Paths) -> Iterator[None]:
    """Point the real runner helpers at one isolated store cohort for the duration.

    The runner module's module-level constants are historical Attempt 01 defaults.
    Attempt 02 reuses the real freeze/call/audit/capture helpers, so every mutable
    path and the authorization/session identifiers are scoped explicitly and
    restored afterwards.  This is also what makes the offline dry-run go through
    the same code path as a future real launch.
    """
    saved_common = {
        name: getattr(common, name)
        for name in (
            "RUNS_DB",
            "AUDIT_ROOT",
            "CLARIFICATION_DB",
            "BUDGET_LEDGER",
            "PHASE_AUTHORISATION_ID",
            "CRITIC_SESSION_IDS",
            "CALL_CAPTURE",
            "INPUT_FREEZE_SUMMARY",
            "AUDIT_REPORT_ORDINAL",
        )
    }
    saved_runner = {
        name: getattr(base_runner, name)
        for name in (
            "RUNS_DB",
            "CLARIFICATION_DB",
            "AUDIT_ROOT",
            "BUDGET_LEDGER_JSON",
            "PREFLIGHT_JSON",
            "AUTHORISATION_JSON",
            "LIVE_RESULT_JSON",
            "AUDIT_REPORT_JSON",
            "BUDGET_SUMMARY_JSON",
        )
    }
    try:
        common.RUNS_DB = paths.runs_db
        common.AUDIT_ROOT = paths.audit_root
        common.CLARIFICATION_DB = paths.clarifications_db
        common.BUDGET_LEDGER = paths.budget_ledger
        common.PHASE_AUTHORISATION_ID = attempt.ATTEMPT_ID
        common.CRITIC_SESSION_IDS = dict(attempt.ATTEMPT_SESSION_IDS)
        common.CALL_CAPTURE = dict(paths.call_captures)
        common.INPUT_FREEZE_SUMMARY = dict(paths.freeze_summaries)
        common.AUDIT_REPORT_ORDINAL = dict(paths.audit_reports)
        base_runner.RUNS_DB = paths.runs_db
        base_runner.CLARIFICATION_DB = paths.clarifications_db
        base_runner.AUDIT_ROOT = paths.audit_root
        base_runner.BUDGET_LEDGER_JSON = paths.budget_ledger
        base_runner.PREFLIGHT_JSON = paths.new_preflight
        base_runner.AUTHORISATION_JSON = paths.new_authorization
        base_runner.LIVE_RESULT_JSON = paths.new_result
        base_runner.AUDIT_REPORT_JSON = paths.new_audit_report
        base_runner.BUDGET_SUMMARY_JSON = paths.new_budget
        yield
    finally:
        for name, value in saved_common.items():
            setattr(common, name, value)
        for name, value in saved_runner.items():
            setattr(base_runner, name, value)


def read_json(path: str | pathlib.Path) -> dict[str, Any]:
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def write_json(path: str | pathlib.Path, payload: Any) -> None:
    target = pathlib.Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def sha256_file(path: str | pathlib.Path) -> str:
    import hashlib

    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def sha256_tree(root: str | pathlib.Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    for path in sorted(pathlib.Path(root).rglob("*")):
        if not path.is_file():
            continue
        digest.update(str(path.relative_to(root)).encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def live_state_hashes(paths: Attempt02Paths) -> dict[str, Any]:
    """Byte hashes of the protected state; read-only, no SQLite side effects."""
    audit_files = [
        path for path in sorted(paths.audit_root.rglob("*")) if path.is_file()
    ]
    return {
        "runs_db_sha256": sha256_file(paths.runs_db),
        "clarifications_db_sha256": sha256_file(paths.clarifications_db),
        "audit_trail_sha256": sha256_tree(paths.audit_root),
        "audit_trail_files": len(audit_files),
        "budget_ledger_sha256": sha256_file(paths.budget_ledger),
        "old_authorization_sha256": sha256_file(paths.old_authorization),
        "old_journal_sha256": sha256_file(paths.old_journal),
        "old_preflight_sha256": sha256_file(paths.old_preflight),
    }


def run_id() -> str:
    return sb.LIVE_RUN_ID


def json_sha(value: Any) -> str:
    import hashlib

    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


__all__ = [
    "ATTEMPT02_ATTACHED_TEST_SHA256",
    "ATTEMPT02_AUDIT_REPORT",
    "ATTEMPT02_AUTHORIZATION",
    "ATTEMPT02_BUDGET",
    "ATTEMPT02_HISTORY",
    "ATTEMPT02_JOURNAL",
    "ATTEMPT02_LIVE_RESULT",
    "ATTEMPT02_OFFLINE_DRYRUN",
    "ATTEMPT02_OWNER_DECISION",
    "ATTEMPT02_PREFLIGHT",
    "ATTEMPT02_PROTECTED_BASELINE",
    "ATTEMPT02_READINESS_JSON",
    "ATTEMPT02_READINESS_MD",
    "ATTEMPT02_WORKSPACE_STATUS",
    "Attempt02Paths",
    "isolated_environment",
    "isolated_paths",
    "live_paths",
    "live_state_hashes",
    "run_id",
    "sha256_file",
    "sha256_tree",
]
