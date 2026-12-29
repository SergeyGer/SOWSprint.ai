"""Phase 5.20A — Issue #451 follow-up: R-1 confirmation authority, R-2 legacy path, UI remediation.

All stores are temporary and built from the frozen Revision 7 fixture (or empty temp paths).  No real
Workspace, Scenario B live store, frozen fixture, external system or paid model is touched.  No
secrets are printed.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest

from sowsprint.config import reset_settings_cache
from sowsprint.provisioning import (
    ProvisioningConfirmation,
    ProvisioningConfirmationConflictError,
    ProvisioningLedger,
)
from sowsprint.tools.executor import (
    LEGACY_RAW_PROVISIONING_DISABLED,
    LEGACY_RAW_PROVISIONING_ENV,
    ToolExecutor,
)
from sowsprint.tools.planner import PlannedToolCall, ToolCallPlan
from sowsprint.tools.types import ToolExecutionResult
from sowsprint.workspace.auth_context import ServerAuthContext
from sowsprint.workspace.auth_session import WorkspaceSessionStore
from sowsprint.workspace.config import SYNTHETIC_MARKER, WorkspaceConfig
from sowsprint.workspace.decisions import WorkspaceDecisionError, WorkspaceDecisionLedger
from sowsprint.workspace.publication import PublicationCode, evaluate_workspace_publication
from sowsprint.workspace.roles import OWNER_DEMO_ROLES
from sowsprint.workspace.service import WorkspaceService
from sowsprint.workspace.synthetic import READY_C, build_workspace

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "uat_workspace_517" / "scenario_b_live"


@pytest.fixture(autouse=True)
def _development_auth_environment(monkeypatch: pytest.MonkeyPatch):
    """Keep R-1/R-2 tests on documented development defaults and restore after each test."""
    for name in (
        "SOWSPRINT_ENVIRONMENT",
        LEGACY_RAW_PROVISIONING_ENV,
        "SOWSPRINT_WORKSPACE_SESSION_SECRET",
        "SOWSPRINT_WORKSPACE_SESSION_SECRET_PREVIOUS",
        "SOWSPRINT_WORKSPACE_SESSION_KEY_FILE",
        "SOWSPRINT_WORKSPACE_SESSION_DB",
        "SOWSPRINT_WORKSPACE_SESSION_TTL_SECONDS",
    ):
        monkeypatch.delenv(name, raising=False)
    reset_settings_cache()
    yield
    reset_settings_cache()


def _auth() -> ServerAuthContext:
    return ServerAuthContext.from_accounts(
        [
            ("viewer", "viewer"),
            ("reviewer", "reviewer"),
            ("approver", "approver"),
            ("provisioner", "provisioning_authorizer"),
            ("owner", OWNER_DEMO_ROLES),
        ],
        source="issue451-remediation-test",
    )


def _downgraded_auth() -> ServerAuthContext:
    return ServerAuthContext.from_accounts(
        [
            ("viewer", "viewer"),
            ("reviewer", "reviewer"),
            ("approver", "approver"),
            ("provisioner", "viewer"),
            ("owner", OWNER_DEMO_ROLES),
        ],
        source="issue451-downgraded",
    )


def _config(folder: Path, *, synthetic: bool = False) -> WorkspaceConfig:
    return WorkspaceConfig(
        store_root=folder,
        runs_db=folder / "runs.db",
        clarifications_db=folder / "clarifications.db",
        review_db=folder / "review_workflow.db",
        provisioning_db=folder / "provisioning.db",
        checkpoint_url=f"sqlite:///{folder / 'checkpoints.db'}",
        audit_trail=folder / "audit-trail",
        label="TEST",
        synthetic=synthetic,
    )


def _real_like(tmp_path: Path, name: str) -> tuple[Path, WorkspaceConfig]:
    target = tmp_path / name
    build_workspace(target, copy_live=False, live_root=FIXTURE)
    with sqlite3.connect(target / "runs.db") as db:
        db.execute("UPDATE runs SET title=? WHERE run_id=?", ("Scenario B test review", READY_C))
        row = db.execute(
            "SELECT document FROM revisions WHERE run_id=? AND number=5", (READY_C,)
        ).fetchone()
        document = json.loads(row[0])
        document["title"] = "Scenario B test review"
        db.execute(
            "UPDATE revisions SET document=? WHERE run_id=? AND number=5",
            (json.dumps(document), READY_C),
        )
    marker = target / SYNTHETIC_MARKER
    if marker.exists():
        marker.unlink()
    return target, _config(target, synthetic=False)


def _approved_and_confirmed(
    tmp_path: Path, name: str
) -> tuple[WorkspaceConfig, WorkspaceSessionStore, ServerAuthContext, int, str]:
    _target, config = _real_like(tmp_path, name)
    auth = _auth()
    store = WorkspaceSessionStore()
    service = WorkspaceService(config, auth_context=auth, session_store=store)
    case = service.case(READY_C)
    assert case is not None
    service.approve(
        run_id=READY_C,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        actor_id="approver",
        session_token=store.issue("approver", auth).token,
    )
    service.confirm_provisioning(
        run_id=READY_C,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        actor_id="provisioner",
        destinations=["Jira"],
        confirmed=True,
        session_token=store.issue("provisioner", auth).token,
    )
    return config, store, auth, case.revision_number, case.snapshot_digest


# --------------------------------------------------------------------------------------
# R-1: authoritative/atomic confirmation; explicit errors and correct supersede
# --------------------------------------------------------------------------------------


def test_confirmation_is_superseded_when_existing_author_loses_the_role(tmp_path: Path) -> None:
    config, store, auth, revision, digest = _approved_and_confirmed(tmp_path, "r1-lost-role")
    ledger = ProvisioningLedger(config.provisioning_db)
    old = ledger.latest(READY_C, digest)
    assert old is not None and old.reviewer == "provisioner" and old.session_proof
    allowed = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=True, auth_context=auth
    )
    assert allowed.allowed is True

    downgraded = _downgraded_auth()
    service2 = WorkspaceService(config, auth_context=downgraded, session_store=store)
    # Same destination set: the reason to supersede is purely that the old author lost the role.
    updated = service2.confirm_provisioning(
        run_id=READY_C,
        revision_number=revision,
        snapshot_digest=digest,
        actor_id="owner",
        destinations=["Jira"],
        confirmed=True,
        session_token=store.issue("owner", downgraded).token,
    )
    confirmation = updated.provisioning_confirmation
    assert confirmation is not None
    assert confirmation.reviewer == "owner"
    assert confirmation.auth_method == "session"
    assert confirmation.session_proof
    history = ledger.history(READY_C, digest)
    assert len(history) == 1
    assert history[0].reviewer == "provisioner"
    assert history[0].session_proof == old.session_proof
    publication = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=True, auth_context=downgraded
    )
    assert publication.allowed is True


def test_destination_mismatch_against_trusted_confirmation_is_an_explicit_error(
    tmp_path: Path,
) -> None:
    config, store, auth, revision, digest = _approved_and_confirmed(tmp_path, "r1-destination")
    ledger = ProvisioningLedger(config.provisioning_db)
    before = ledger.latest(READY_C, digest)
    assert before is not None
    service = WorkspaceService(config, auth_context=auth, session_store=store)

    with pytest.raises(WorkspaceDecisionError, match="trusted provisioning confirmation already exists"):
        service.confirm_provisioning(
            run_id=READY_C,
            revision_number=revision,
            snapshot_digest=digest,
            actor_id="provisioner",
            destinations=["Notion"],
            confirmed=True,
            session_token=store.issue("provisioner", auth).token,
        )

    after = ledger.latest(READY_C, digest)
    assert after is not None and after.reviewer == before.reviewer
    assert after.destinations == ("Jira",)
    assert after.session_proof == before.session_proof
    assert ledger.history(READY_C, digest) == ()
    publication = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=True, auth_context=auth
    )
    assert publication.allowed is True


def test_same_destination_reconfirmation_is_idempotent_and_keeps_a_trusted_row(
    tmp_path: Path,
) -> None:
    config, store, auth, revision, digest = _approved_and_confirmed(tmp_path, "r1-idempotent")
    ledger = ProvisioningLedger(config.provisioning_db)
    before = ledger.latest(READY_C, digest)
    assert before is not None
    service = WorkspaceService(config, auth_context=auth, session_store=store)
    # A different trusted Provisioning Authorizer confirms the same destination set: the existing
    # trusted row already satisfies the request and is preserved (no overwrite, no duplicate).
    updated = service.confirm_provisioning(
        run_id=READY_C,
        revision_number=revision,
        snapshot_digest=digest,
        actor_id="owner",
        destinations=["Jira"],
        confirmed=True,
        session_token=store.issue("owner", auth).token,
    )
    confirmation = updated.provisioning_confirmation
    assert confirmation is not None
    assert confirmation.reviewer == before.reviewer
    assert confirmation.session_proof == before.session_proof
    assert ledger.history(READY_C, digest) == ()


def test_failed_supersede_update_rolls_back_the_archive_atomically(tmp_path: Path) -> None:
    _target, config = _real_like(tmp_path, "r1-atomic")
    auth = _auth()
    store = WorkspaceSessionStore()
    service = WorkspaceService(config, auth_context=auth, session_store=store)
    case = service.case(READY_C)
    assert case is not None
    service.approve(
        run_id=READY_C,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        actor_id="approver",
        session_token=store.issue("approver", auth).token,
    )
    ledger = ProvisioningLedger(config.provisioning_db)
    legacy = ledger.confirm(
        run_id=READY_C,
        revision=case.snapshot_digest,
        reviewer="legacy-provisioner",
        destinations=["Jira"],
        actor_role="provisioning_authorizer",
    )
    with sqlite3.connect(config.provisioning_db) as db:
        db.execute(
            "CREATE TRIGGER fail_provisioning_update BEFORE UPDATE ON provisioning_confirmations "
            "BEGIN SELECT RAISE(ABORT, 'simulated update failure'); END"
        )

    with pytest.raises(sqlite3.DatabaseError):
        service.confirm_provisioning(
            run_id=READY_C,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="provisioner",
            destinations=["Jira"],
            confirmed=True,
            session_token=store.issue("provisioner", auth).token,
        )

    # The archive insert and the update share one transaction: neither half survives the failure.
    remaining = ledger.latest(READY_C, case.snapshot_digest)
    assert remaining is not None and remaining.reviewer == legacy.reviewer
    assert remaining.auth_method == ""
    assert ledger.history(READY_C, case.snapshot_digest) == ()
    with sqlite3.connect(config.provisioning_db) as db:
        db.execute("DROP TRIGGER fail_provisioning_update")

    updated = service.confirm_provisioning(
        run_id=READY_C,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        actor_id="provisioner",
        destinations=["Jira"],
        confirmed=True,
        session_token=store.issue("provisioner", auth).token,
    )
    confirmation = updated.provisioning_confirmation
    assert confirmation is not None and confirmation.auth_method == "session"
    assert len(ledger.history(READY_C, case.snapshot_digest)) == 1


def test_service_remediation_reasons_drive_the_ui_supersede_path(tmp_path: Path) -> None:
    _target, config = _real_like(tmp_path, "r1-ui-path")
    auth = _auth()
    store = WorkspaceSessionStore()
    service = WorkspaceService(config, auth_context=auth, session_store=store)
    case = service.case(READY_C)
    assert case is not None
    WorkspaceDecisionLedger(config.review_db).record(
        run_id=READY_C,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        decision="approve",
        actor_id="approver",
        actor_role="approver",
        status_label="Approved",
        status_reason="legacy raw approval",
        synthetic=False,
    )
    ProvisioningLedger(config.provisioning_db).confirm(
        run_id=READY_C,
        revision=case.snapshot_digest,
        reviewer="provisioner",
        destinations=["Jira"],
        actor_role="provisioning_authorizer",
    )
    legacy_case = service.case(READY_C)
    assert legacy_case is not None
    assert service.decision_remediation_reason(legacy_case)
    assert service.provisioning_remediation_reason(legacy_case)
    blocked = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=True, auth_context=auth
    )
    assert not blocked.allowed

    service.approve(
        run_id=READY_C,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        actor_id="approver",
        session_token=store.issue("approver", auth).token,
    )
    updated = service.confirm_provisioning(
        run_id=READY_C,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        actor_id="provisioner",
        destinations=["Jira"],
        confirmed=True,
        session_token=store.issue("provisioner", auth).token,
    )
    assert service.decision_remediation_reason(updated) == ""
    assert service.provisioning_remediation_reason(updated) == ""
    allowed = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=True, auth_context=auth
    )
    assert allowed.allowed is True


# --------------------------------------------------------------------------------------
# R-2: legacy/non-Workspace raw-confirmation path is gated by default
# --------------------------------------------------------------------------------------


def _plan() -> ToolCallPlan:
    return ToolCallPlan(
        summary="issue451 legacy probe",
        calls=[PlannedToolCall(tool="probe_tool", arguments={"x": 1})],
    )


class _RecordingRegistry:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def execute(self, tool: str, arguments: dict) -> ToolExecutionResult:
        self.calls.append(tool)
        return ToolExecutionResult(
            tool=tool, ok=True, dry_run=False, request=dict(arguments)
        )


def _legacy_store(tmp_path: Path) -> WorkspaceConfig:
    folder = tmp_path / "empty-workspace"
    return _config(folder, synthetic=False)


def _execute_legacy(registry, config: WorkspaceConfig, run_id: str, revision: str):
    executor = ToolExecutor(
        registry,
        dry_run=False,
        run_id=run_id,
        workspace_config=config,
        auth_context=_auth(),
    )
    return executor.execute(
        _plan(),
        decision=SimpleNamespace(allowed=True),
        run_id=run_id,
        revision=revision,
    )


def test_unmanaged_run_raw_confirmation_is_refused_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = _legacy_store(tmp_path)
    provisioning_db = tmp_path / "legacy-provisioning.db"
    monkeypatch.setenv("SOWSPRINT_PROVISIONING_DB", str(provisioning_db))
    ProvisioningLedger(provisioning_db).confirm(
        run_id="legacy-run", revision="snap-1", reviewer="Maya", destinations=["Jira"]
    )
    registry = _RecordingRegistry()
    report = _execute_legacy(registry, config, "legacy-run", "snap-1")
    assert report.refused is True
    assert report.refused_code == LEGACY_RAW_PROVISIONING_DISABLED
    assert registry.calls == []


def test_legacy_raw_path_requires_explicit_opt_in_and_confirmation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = _legacy_store(tmp_path)
    provisioning_db = tmp_path / "legacy-provisioning.db"
    monkeypatch.setenv("SOWSPRINT_PROVISIONING_DB", str(provisioning_db))
    monkeypatch.setenv(LEGACY_RAW_PROVISIONING_ENV, "1")
    registry = _RecordingRegistry()
    # Explicit opt-in alone is not a confirmation.
    report = _execute_legacy(registry, config, "legacy-run", "snap-1")
    assert report.refused is True
    assert report.refused_code == "provisioning_not_confirmed"
    assert registry.calls == []

    ProvisioningLedger(provisioning_db).confirm(
        run_id="legacy-run", revision="snap-1", reviewer="Maya", destinations=["Jira"]
    )
    report = _execute_legacy(registry, config, "legacy-run", "snap-1")
    assert report.refused is False
    assert registry.calls == ["probe_tool"]


def test_legacy_opt_in_cannot_bypass_the_workspace_managed_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _target, config = _real_like(tmp_path, "r2-managed-bypass")
    monkeypatch.setenv(LEGACY_RAW_PROVISIONING_ENV, "1")
    provisioning_db = tmp_path / "managed-raw-provisioning.db"
    monkeypatch.setenv("SOWSPRINT_PROVISIONING_DB", str(provisioning_db))
    case = WorkspaceService(config, auth_context=_auth()).case(READY_C)
    assert case is not None
    ProvisioningLedger(provisioning_db).confirm(
        run_id=READY_C,
        revision=case.snapshot_digest,
        reviewer="provisioner",
        destinations=["Jira"],
        actor_role="provisioning_authorizer",
    )
    registry = _RecordingRegistry()
    report = _execute_legacy(registry, config, READY_C, case.snapshot_digest)
    assert report.refused is True
    assert report.refused_code == PublicationCode.APPROVAL_REQUIRED.value
    assert report.refused_code != LEGACY_RAW_PROVISIONING_DISABLED
    assert registry.calls == []


def test_legacy_opt_in_is_refused_in_production(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = _legacy_store(tmp_path)
    provisioning_db = tmp_path / "legacy-provisioning.db"
    monkeypatch.setenv("SOWSPRINT_PROVISIONING_DB", str(provisioning_db))
    monkeypatch.setenv(LEGACY_RAW_PROVISIONING_ENV, "1")
    monkeypatch.setenv("SOWSPRINT_ENVIRONMENT", "production")
    reset_settings_cache()
    ProvisioningLedger(provisioning_db).confirm(
        run_id="legacy-run", revision="snap-1", reviewer="Maya", destinations=["Jira"]
    )
    registry = _RecordingRegistry()
    report = _execute_legacy(registry, config, "legacy-run", "snap-1")
    assert report.refused is True
    assert report.refused_code == LEGACY_RAW_PROVISIONING_DISABLED
    assert registry.calls == []


def test_conflict_error_is_exported_for_library_callers() -> None:
    assert issubclass(ProvisioningConfirmationConflictError, ValueError)
    assert ProvisioningConfirmation  # imported public record type remains available
