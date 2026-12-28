"""Phase 5.19 — Issue #449 independent-verification remediation tests.

Covers findings F-1..F-5 of
``docs/fin-509/phase5.19-issue449-independent-verification.md``:

* F-1: every live provisioning boundary (``ToolExecutor``, the legacy provisioning script, graph
  nodes via ``live_boundary``) consumes the trusted, session-bound Workspace publication gate for
  Workspace-managed runs; raw/legacy rows never authorise a live tool call.
* F-2: ``refresh._import_ledger_rows`` migrates a pre-#449 provisioning schema and preserves rows.
* F-3: legacy approval/provisioning rows can be superseded by fresh session-bound records, with
  history preserved and no false success.
* F-4: fabricated ``auth_method``/``session_id`` fields do not satisfy publication because a server
  HMAC proof bound to action/run/revision/digest/actor/role/session/expiry is re-verified.
* F-5: duplicate ``SOWSPRINT_AUTH_USERS`` usernames are rejected consistently by both parsers; the
  fake-Streamlit wiring is tested for expiry, role downgrade/removal and replay/revocation.

All stores are temporary; no real Workspace, Scenario B live store, frozen fixture or external
system is written.  No secrets are printed.
"""

from __future__ import annotations

import importlib.util
import json
import sqlite3
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from sowsprint.agents.nodes import AgentNodes
from sowsprint.config import get_settings, reset_settings_cache
from sowsprint.provisioning import (
    ProvisioningConfirmation,
    ProvisioningLedger,
    has_valid_session_proof,
)
from sowsprint.security.auth import AuthConfigError, Authenticator, hash_password
from sowsprint.tools.executor import ToolExecutor
from sowsprint.tools.planner import PlannedToolCall, ToolCallPlan
from sowsprint.tools.types import ToolExecutionResult
from sowsprint.workspace.auth_context import ServerAuthContext, TrustedAuthContextError
from sowsprint.workspace.auth_session import (
    WorkspaceSessionInvalidError,
    WorkspaceSessionRoleChangedError,
    WorkspaceSessionStore,
    default_session_store,
    reset_default_session_store,
)
from sowsprint.workspace.config import SYNTHETIC_MARKER, WorkspaceConfig
from sowsprint.workspace.decisions import WorkspaceDecisionLedger
from sowsprint.workspace.live_boundary import (
    evaluate_workspace_live_gate,
    workspace_run_managed,
)
from sowsprint.workspace.publication import PublicationCode, evaluate_workspace_publication
from sowsprint.workspace.refresh import _import_ledger_rows
from sowsprint.workspace.roles import OWNER_DEMO_ROLES
from sowsprint.workspace.service import WorkspaceService
from sowsprint.workspace.session_proof import sign_session_proof, verify_session_proof
from sowsprint.workspace.synthetic import READY_C, build_workspace

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "uat_workspace_517" / "scenario_b_live"


def _auth() -> ServerAuthContext:
    return ServerAuthContext.from_accounts(
        [
            ("viewer", "viewer"),
            ("reviewer", "reviewer"),
            ("approver", "approver"),
            ("provisioner", "provisioning_authorizer"),
            ("owner", OWNER_DEMO_ROLES),
        ],
        source="remediation-test",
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


def _real_like(tmp_path: Path, name: str = "real-like") -> tuple[Path, WorkspaceConfig]:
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


class _RecordingRegistry:
    def __init__(self, *, dry_run: bool = False) -> None:
        self.calls: list[str] = []
        self.dry_run = dry_run

    def execute(self, tool: str, arguments: dict) -> ToolExecutionResult:
        self.calls.append(tool)
        return ToolExecutionResult(
            tool=tool, ok=True, dry_run=self.dry_run, request=dict(arguments)
        )


def _plan() -> ToolCallPlan:
    return ToolCallPlan(
        summary="remediation probe",
        calls=[PlannedToolCall(tool="probe_tool", arguments={"x": 1})],
    )


def _execute_live(
    config: WorkspaceConfig,
    *,
    revision: str,
    auth: ServerAuthContext | None = None,
    decision: object | None = None,
) -> tuple[object, _RecordingRegistry]:
    registry = _RecordingRegistry()
    executor = ToolExecutor(
        registry,
        dry_run=False,
        run_id=READY_C,
        workspace_config=config,
        auth_context=auth or _auth(),
    )
    report = executor.execute(
        _plan(),
        decision=decision if decision is not None else SimpleNamespace(allowed=True),
        run_id=READY_C,
        revision=revision,
    )
    return report, registry


def _approved_and_confirmed(
    tmp_path: Path,
    name: str,
) -> tuple[WorkspaceConfig, WorkspaceSessionStore, ServerAuthContext, str]:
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
    return config, store, auth, case.snapshot_digest


# --------------------------------------------------------------------------------------
# F-1: live provisioning boundary consumes the trusted session-bound Workspace gate
# --------------------------------------------------------------------------------------


def test_live_executor_refuses_raw_provisioning_row_even_with_valid_approval(
    tmp_path: Path,
) -> None:
    _target, config = _real_like(tmp_path, "f1-raw")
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
    # The raw/legacy row has no session proof and must not authorise a live tool call.
    ProvisioningLedger(config.provisioning_db).confirm(
        run_id=READY_C,
        revision=case.snapshot_digest,
        reviewer="provisioner",
        destinations=["Jira"],
        actor_role="provisioning_authorizer",
    )
    report, registry = _execute_live(config, revision=case.snapshot_digest)
    assert report.refused is True
    assert report.refused_code == PublicationCode.PROVISIONING_TRUST_REQUIRED.value
    assert registry.calls == []


def test_live_executor_refuses_legacy_approval_missing_session_and_forged_fields(
    tmp_path: Path,
) -> None:
    auth = _auth()
    # (a) A directly inserted approval without session proof is not authority.
    target_a, config_a = _real_like(tmp_path, "f1-legacy-approval")
    case_a = WorkspaceService(config_a, auth_context=auth).case(READY_C)
    assert case_a is not None
    WorkspaceDecisionLedger(config_a.review_db).record(
        run_id=READY_C,
        revision_number=case_a.revision_number,
        snapshot_digest=case_a.snapshot_digest,
        decision="approve",
        actor_id="approver",
        actor_role="approver",
        status_label="Approved",
        status_reason="legacy raw approval",
        synthetic=False,
    )
    ProvisioningLedger(config_a.provisioning_db).confirm(
        run_id=READY_C,
        revision=case_a.snapshot_digest,
        reviewer="provisioner",
        destinations=["Jira"],
        auth_method="session",
        actor_role="provisioning_authorizer",
        session_id="fabricated",
    )
    report, registry = _execute_live(config_a, revision=case_a.snapshot_digest)
    assert report.refused is True
    assert registry.calls == []
    assert report.refused_code == PublicationCode.APPROVAL_SESSION_REQUIRED.value
    assert target_a.exists()

    # (b) Fabricated session fields on an approval row do not satisfy the proof check.
    target_b, config_b = _real_like(tmp_path, "f1-forged")
    case_b = WorkspaceService(config_b, auth_context=auth).case(READY_C)
    assert case_b is not None
    WorkspaceDecisionLedger(config_b.review_db).record(
        run_id=READY_C,
        revision_number=case_b.revision_number,
        snapshot_digest=case_b.snapshot_digest,
        decision="approve",
        actor_id="approver",
        actor_role="approver",
        status_label="Approved",
        status_reason="fabricated session provenance",
        synthetic=False,
        auth_method="session",
        session_id="fabricated-session-id",
    )
    ProvisioningLedger(config_b.provisioning_db).confirm(
        run_id=READY_C,
        revision=case_b.snapshot_digest,
        reviewer="provisioner",
        destinations=["Jira"],
        auth_method="session",
        actor_role="provisioning_authorizer",
        session_id="fabricated-session-id",
    )
    report_b, registry_b = _execute_live(config_b, revision=case_b.snapshot_digest)
    assert report_b.refused is True
    assert registry_b.calls == []
    assert report_b.refused_code == PublicationCode.APPROVAL_SESSION_PROOF_INVALID.value
    assert target_b.exists()


def test_live_executor_refuses_missing_confirmation_stale_digest_and_missing_revision(
    tmp_path: Path,
) -> None:
    _target, config = _real_like(tmp_path, "f1-no-confirmation")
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
    report, registry = _execute_live(config, revision=case.snapshot_digest)
    assert report.refused is True
    assert report.refused_code == PublicationCode.PROVISIONING_NOT_CONFIRMED.value
    assert registry.calls == []

    # Fully authorised store, but a caller names a stale/other digest or no digest.
    config2, _store, _auth_ctx, digest = _approved_and_confirmed(tmp_path, "f1-stale")
    report_stale, registry_stale = _execute_live(config2, revision="0" * 64)
    assert report_stale.refused is True
    assert report_stale.refused_code == PublicationCode.STALE_REVISION.value
    assert registry_stale.calls == []
    report_missing, registry_missing = _execute_live(config2, revision="")
    assert report_missing.refused is True
    assert report_missing.refused_code == "workspace_revision_required"
    assert registry_missing.calls == []
    assert digest


def test_live_executor_allows_only_trusted_session_bound_approval_and_confirmation(
    tmp_path: Path,
) -> None:
    config, _store, auth, digest = _approved_and_confirmed(tmp_path, "f1-positive")
    report, registry = _execute_live(config, revision=digest, auth=auth)
    assert report.refused is False
    assert report.refused_code is None
    assert registry.calls == ["probe_tool"]
    decision = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=True, auth_context=auth
    )
    assert decision.allowed is True


def test_graph_tools_node_uses_workspace_gate_for_managed_run(tmp_path: Path) -> None:
    config, _store, auth, _digest = _approved_and_confirmed(tmp_path, "f1-nodes")
    registry = _RecordingRegistry()
    executor = ToolExecutor(
        registry,
        dry_run=False,
        run_id=READY_C,
        workspace_config=config,
        auth_context=auth,
    )
    node = object.__new__(AgentNodes)
    node.session_id = READY_C
    node.executor = executor
    state = {
        "status": "running",
        "run_id": READY_C,
        "draft_sow": {"title": "a different document"},
        "blueprint": {},
        "tool_calls": [{"tool": "probe_tool", "arguments": {}}],
        "publication_mode": "live",
        "approved": True,
        "approved_snapshot": "not-the-workspace-digest",
    }
    out = node.tools(state)
    # The legacy review/policy path would have reported a generic not_approved; the managed
    # Workspace gate names the stale/mismatched digest instead and sends no tool call.
    assert registry.calls == []
    assert out["events"][0]["payload"]["code"] == PublicationCode.STALE_REVISION.value


def test_workspace_live_gate_refuses_non_workspace_and_raw_row_paths(tmp_path: Path) -> None:
    _target, config = _real_like(tmp_path, "f1-raw-gate")
    auth = _auth()
    test_case = WorkspaceService(config, auth_context=auth).case(READY_C)
    assert test_case is not None
    assert workspace_run_managed(READY_C, config) == (True, "")
    gate = evaluate_workspace_live_gate(
        READY_C, revision=test_case.snapshot_digest, require_provisioning=True, config=config,
        auth_context=auth,
    )
    assert gate.managed is True and gate.allowed is False
    assert gate.code == PublicationCode.APPROVAL_REQUIRED.value
    # A run that is not in the configured Workspace store is not claimed by this gate.
    other = evaluate_workspace_live_gate(
        "not-a-workspace-run", revision="x", config=config, auth_context=auth
    )
    assert other.managed is False
    assert other.code == "not_workspace_managed"


def test_synthetic_dry_run_does_not_require_live_session_proof(tmp_path: Path) -> None:
    target = tmp_path / "synthetic"
    build_workspace(target, copy_live=False, live_root=FIXTURE)
    config = _config(target, synthetic=True)
    registry = _RecordingRegistry(dry_run=True)
    executor = ToolExecutor(
        registry, dry_run=True, run_id=READY_C, workspace_config=config, auth_context=_auth()
    )
    report = executor.execute(_plan(), decision=None, run_id=READY_C, revision="")
    assert report.refused is False
    assert registry.calls == ["probe_tool"]
    assert report.dry_run is True


def test_legacy_workspace_script_refuses_live_and_checks_read_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spec = importlib.util.spec_from_file_location(
        "phase519_workspace_provision", ROOT / "scripts" / "workspace_provision.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # No --check: refused immediately, no external system reached.
    assert module.main(["run-1", "digest-1"]) == 2

    # --check for a Workspace-managed run uses the trusted gate and never provisions.
    config, _store, _auth_ctx, digest = _approved_and_confirmed(tmp_path, "f1-script")
    users = [
        {"username": "approver", "role": "approver", "password_hash": "scrypt.fake"},
        {
            "username": "provisioner",
            "role": "provisioning_authorizer",
            "password_hash": "scrypt.fake",
        },
    ]
    with monkeypatch.context() as context:
        context.setenv("SOWSPRINT_WORKSPACE_STORE_ROOT", str(config.store_root))
        context.setenv("SOWSPRINT_AUTH_ENABLED", "true")
        context.setenv("SOWSPRINT_AUTH_USERS", json.dumps(users))
        context.setenv("SOWSPRINT_AUTH_API_KEYS", "")
        reset_settings_cache()
        try:
            assert module.main([READY_C, digest, "--check"]) == 0
            # A stale digest is refused by the same gate.
            assert module.main([READY_C, "0" * 64, "--check"]) == 2
        finally:
            reset_settings_cache()
    reset_settings_cache()


# --------------------------------------------------------------------------------------
# F-2: backward-compatible refresh migration
# --------------------------------------------------------------------------------------


def test_refresh_import_migrates_pre_449_schemas_and_preserves_rows(tmp_path: Path) -> None:
    source = tmp_path / "source"
    target = tmp_path / "target"
    source.mkdir()
    target.mkdir()
    with sqlite3.connect(source / "provisioning.db") as db:
        db.execute(
            "CREATE TABLE provisioning_confirmations (run_id TEXT NOT NULL, revision TEXT NOT NULL, "
            "reviewer TEXT NOT NULL, destinations TEXT NOT NULL, created_at TEXT NOT NULL, "
            "PRIMARY KEY (run_id, revision))"
        )
        db.execute(
            "INSERT INTO provisioning_confirmations VALUES "
            "('migrated-run','migrated-digest','legacy-reviewer','Jira,Notion','2026-01-01T00:00:00')"
        )
    with sqlite3.connect(source / "review_workflow.db") as db:
        db.execute(
            "CREATE TABLE workspace_decisions (decision_id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "run_id TEXT NOT NULL, revision_number INTEGER NOT NULL, snapshot_digest TEXT NOT NULL, "
            "decision TEXT NOT NULL, actor_id TEXT NOT NULL, actor_role TEXT NOT NULL DEFAULT '', "
            "human_reason TEXT NOT NULL DEFAULT '', status_label TEXT NOT NULL, "
            "status_reason TEXT NOT NULL, created_at TEXT NOT NULL, "
            "synthetic INTEGER NOT NULL DEFAULT 0)"
        )
        db.execute(
            "INSERT INTO workspace_decisions (run_id, revision_number, snapshot_digest, decision, "
            "actor_id, actor_role, status_label, status_reason, created_at) VALUES "
            "('migrated-run',1,'migrated-digest','approve','legacy-actor','approver',"
            "'Approved','legacy reason','2026-01-01T00:00:00')"
        )
    result = _import_ledger_rows(source, target, ["migrated-run"])
    assert result == {"workspace_decisions": 1, "provisioning_confirmations": 1}

    confirmation = ProvisioningLedger(target / "provisioning.db").latest(
        "migrated-run", "migrated-digest"
    )
    assert confirmation is not None
    assert confirmation.reviewer == "legacy-reviewer"
    assert confirmation.destinations == ("Jira", "Notion")
    assert confirmation.auth_method == "" and confirmation.session_proof == ""
    with sqlite3.connect(target / "provisioning.db") as db:
        columns = {str(row[1]) for row in db.execute("PRAGMA table_info(provisioning_confirmations)")}
    assert {"auth_method", "actor_role", "session_id", "auth_source", "session_proof"} <= columns

    decisions = WorkspaceDecisionLedger(target / "review_workflow.db").history("migrated-run")
    assert len(decisions) == 1
    assert decisions[0].actor_id == "legacy-actor"
    assert decisions[0].auth_method == "" and decisions[0].session_proof == ""
    assert decisions[0].supersedes_decision_id is None

    # The provisioning ledger itself migrates an old file on open without rewriting the row.
    legacy = tmp_path / "legacy-provisioning.db"
    with sqlite3.connect(legacy) as db:
        db.execute(
            "CREATE TABLE provisioning_confirmations (run_id TEXT NOT NULL, revision TEXT NOT NULL, "
            "reviewer TEXT NOT NULL, destinations TEXT NOT NULL, created_at TEXT NOT NULL, "
            "PRIMARY KEY (run_id, revision))"
        )
        db.execute(
            "INSERT INTO provisioning_confirmations VALUES ('old','d','old-reviewer','Jira','then')"
        )
    migrated = ProvisioningLedger(legacy).latest("old", "d")
    assert migrated is not None and migrated.reviewer == "old-reviewer"
    assert migrated.auth_method == "" and migrated.session_proof == ""


# --------------------------------------------------------------------------------------
# F-3: explicit legacy-row remediation / supersede semantics
# --------------------------------------------------------------------------------------


def test_legacy_approval_is_superseded_by_fresh_session_bound_approval(tmp_path: Path) -> None:
    _target, config = _real_like(tmp_path, "f3-approval")
    auth = _auth()
    store = WorkspaceSessionStore()
    service = WorkspaceService(config, auth_context=auth, session_store=store)
    case = service.case(READY_C)
    assert case is not None
    legacy = WorkspaceDecisionLedger(config.review_db).record(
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
    blocked = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=False, auth_context=auth
    )
    assert not blocked.allowed
    assert blocked.code == PublicationCode.APPROVAL_SESSION_REQUIRED.value

    updated = service.approve(
        run_id=READY_C,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        actor_id="approver",
        session_token=store.issue("approver", auth).token,
    )
    assert updated.decision is not None
    assert updated.decision.decision == "approve"
    assert updated.decision.auth_method == "session"
    assert updated.decision.session_proof
    assert updated.decision.supersedes_decision_id == legacy.decision_id
    assert len(service.decision_history(READY_C)) == 2
    allowed = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=False, auth_context=auth
    )
    assert allowed.allowed is True

    # A trusted session-bound approval is never replaced by a second approval.
    from sowsprint.workspace.decisions import WorkspaceDecisionError

    with pytest.raises(WorkspaceDecisionError):
        service.approve(
            run_id=READY_C,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="approver",
            session_token=store.issue("approver", auth).token,
        )


def test_legacy_provisioning_row_is_superseded_by_session_bound_confirmation(
    tmp_path: Path,
) -> None:
    _target, config = _real_like(tmp_path, "f3-provisioning")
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
    ProvisioningLedger(config.provisioning_db).confirm(
        run_id=READY_C,
        revision=case.snapshot_digest,
        reviewer="provisioner",
        destinations=["Jira"],
        actor_role="provisioning_authorizer",
    )
    blocked = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=True, auth_context=auth
    )
    assert not blocked.allowed
    assert blocked.code == PublicationCode.PROVISIONING_TRUST_REQUIRED.value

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
    assert confirmation is not None
    assert confirmation.auth_method == "session"
    assert confirmation.session_proof
    assert has_valid_session_proof(confirmation)
    allowed = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=True, auth_context=auth
    )
    assert allowed.allowed is True

    ledger = ProvisioningLedger(config.provisioning_db)
    history = ledger.history(READY_C)
    assert len(history) == 1 and history[0].auth_method == ""
    # Re-running the legacy raw confirmation cannot weaken the trusted row.
    again = ledger.confirm(
        run_id=READY_C,
        revision=case.snapshot_digest,
        reviewer="other-reviewer",
        destinations=["Notion"],
    )
    assert again.reviewer == "provisioner"
    assert again.auth_method == "session"
    assert again.destinations == ("Jira",)


def test_service_does_not_report_success_when_a_legacy_row_remains(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _target, config = _real_like(tmp_path, "f3-false-success")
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
    legacy = ProvisioningConfirmation(
        run_id=READY_C,
        revision=case.snapshot_digest,
        reviewer="provisioner",
        destinations=("Jira",),
        created_at="2026-01-01T00:00:00+00:00",
        actor_role="provisioning_authorizer",
    )
    monkeypatch.setattr(
        "sowsprint.workspace.service.ProvisioningLedger.confirm",
        lambda self, **kwargs: legacy,
    )
    from sowsprint.workspace.decisions import WorkspaceDecisionError

    with pytest.raises(WorkspaceDecisionError):
        service.confirm_provisioning(
            run_id=READY_C,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="provisioner",
            destinations=["Jira"],
            confirmed=True,
            session_token=store.issue("provisioner", auth).token,
        )


# --------------------------------------------------------------------------------------
# F-4: server-verifiable session proof
# --------------------------------------------------------------------------------------


def test_publication_rejects_fabricated_and_expired_session_proofs(tmp_path: Path) -> None:
    auth = _auth()
    _target, config = _real_like(tmp_path, "f4-forged")
    service = WorkspaceService(config, auth_context=auth)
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
        status_reason="fabricated session fields",
        synthetic=False,
        auth_method="session",
        session_id="fabricated-session-id",
    )
    fabricated = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=False, auth_context=auth
    )
    assert not fabricated.allowed
    assert fabricated.code == PublicationCode.APPROVAL_SESSION_PROOF_INVALID.value

    _target2, config2 = _real_like(tmp_path, "f4-expired")
    case2 = WorkspaceService(config2, auth_context=auth).case(READY_C)
    assert case2 is not None
    now = time.time()
    expired_proof = sign_session_proof(
        action="approve",
        run_id=READY_C,
        revision_number=case2.revision_number,
        snapshot_digest=case2.snapshot_digest,
        actor_id="approver",
        actor_role="approver",
        session_id="expired-session",
        auth_source="test",
        issued_at=now - 100,
        expires_at=now - 1,
    )
    WorkspaceDecisionLedger(config2.review_db).record(
        run_id=READY_C,
        revision_number=case2.revision_number,
        snapshot_digest=case2.snapshot_digest,
        decision="approve",
        actor_id="approver",
        actor_role="approver",
        status_label="Approved",
        status_reason="expired server proof",
        synthetic=False,
        auth_method="session",
        session_id="expired-session",
        auth_source="test",
        session_proof=expired_proof,
    )
    expired = evaluate_workspace_publication(
        config2, run_id=READY_C, require_provisioning=False, auth_context=auth
    )
    assert not expired.allowed
    assert expired.code == PublicationCode.APPROVAL_SESSION_PROOF_INVALID.value

    # A genuine service approval is still eligible, and its proof is bound to action/run/digest.
    _target3, config3 = _real_like(tmp_path, "f4-genuine")
    store = WorkspaceSessionStore()
    service3 = WorkspaceService(config3, auth_context=auth, session_store=store)
    case3 = service3.case(READY_C)
    assert case3 is not None
    approved = service3.approve(
        run_id=READY_C,
        revision_number=case3.revision_number,
        snapshot_digest=case3.snapshot_digest,
        actor_id="approver",
        session_token=store.issue("approver", auth).token,
    )
    decision = approved.decision
    assert decision is not None and decision.session_proof
    assert verify_session_proof(
        decision.session_proof,
        action="approve",
        run_id=READY_C,
        revision_number=decision.revision_number,
        snapshot_digest=decision.snapshot_digest,
        actor_id=decision.actor_id,
        actor_role=decision.actor_role,
        session_id=decision.session_id,
        auth_source=decision.auth_source,
    )
    assert not verify_session_proof(
        decision.session_proof,
        action="confirm_provisioning",
        run_id=READY_C,
        revision_number=decision.revision_number,
        snapshot_digest=decision.snapshot_digest,
        actor_id=decision.actor_id,
        actor_role=decision.actor_role,
        session_id=decision.session_id,
        auth_source=decision.auth_source,
    )
    assert not verify_session_proof(
        decision.session_proof,
        action="approve",
        run_id="another-run",
        revision_number=decision.revision_number,
        snapshot_digest=decision.snapshot_digest,
        actor_id=decision.actor_id,
        actor_role=decision.actor_role,
        session_id=decision.session_id,
        auth_source=decision.auth_source,
    )
    assert evaluate_workspace_publication(
        config3, run_id=READY_C, require_provisioning=False, auth_context=auth
    ).allowed is True


def test_fabricated_provisioning_session_fields_are_rejected(tmp_path: Path) -> None:
    config, _store, auth, digest = _approved_and_confirmed(tmp_path, "f4-prov-genuine")
    # Replace the trusted confirmation with one that only carries fabricated magic fields.
    with sqlite3.connect(config.provisioning_db) as db:
        db.execute(
            "UPDATE provisioning_confirmations SET auth_method='session', "
            "session_id='fabricated-session', session_proof='' WHERE run_id=? AND revision=?",
            (READY_C, digest),
        )
    decision = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=True, auth_context=auth
    )
    assert not decision.allowed
    assert decision.code == PublicationCode.PROVISIONING_SESSION_PROOF_INVALID.value
    assert decision.provisioning_trusted is False


# --------------------------------------------------------------------------------------
# F-5 / low: duplicate usernames + fake-Streamlit expiry/downgrade/replay wiring
# --------------------------------------------------------------------------------------


def test_duplicate_usernames_are_rejected_by_both_parsers() -> None:
    raw = json.dumps(
        [
            {"username": "dup", "role": "approver", "password_hash": "scrypt.fake"},
            {"username": "dup", "role": "viewer", "password_hash": "scrypt.fake"},
        ]
    )
    with pytest.raises(AuthConfigError):
        Authenticator.from_settings(
            SimpleNamespace(auth_enabled=True, auth_users=raw, auth_api_keys="")
        )
    context = ServerAuthContext.from_raw_users(raw)
    assert context.configured is True
    assert "duplicate" in context.error
    assert context.roles_for("dup") is None
    with pytest.raises(TrustedAuthContextError):
        # no trusted role is resolvable from the malformed store; issuing fails closed
        WorkspaceSessionStore().issue("dup", context)
    duplicate_injected = ServerAuthContext.from_accounts([("dup", "approver"), ("dup", "viewer")])
    assert "duplicate" in duplicate_injected.error
    assert duplicate_injected.roles_for("dup") is None


class _FakeST:
    def __init__(self) -> None:
        self.session_state: dict[str, object] = {}

    def cache_resource(self, *args, **kwargs):
        def decorator(function):
            return function

        return decorator

    def rerun(self) -> None:
        pass


def _load_workspace_auth():
    spec = importlib.util.spec_from_file_location(
        "phase519_workspace_auth", ROOT / "demo" / "workspace_auth.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _user_entry(username: str, role: str, password: str) -> dict:
    return {"username": username, "role": role, "password_hash": hash_password(password)}


def test_fake_streamlit_sign_in_expiry_downgrade_removal_and_replay(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pytest.importorskip("streamlit", reason="NOT RUN: streamlit is not installed in CI")
    password = "Remediation-Pass-123456!"
    users = [
        _user_entry("owner", OWNER_DEMO_ROLES, password),
        _user_entry("approver", "approver", password),
    ]
    module = _load_workspace_auth()
    fake = _FakeST()
    monkeypatch.setattr(module, "st", fake)
    monkeypatch.setattr(
        module,
        "_auth_state",
        lambda: (Authenticator.from_settings(get_settings()), ""),
    )
    with monkeypatch.context() as context:
        context.setenv("SOWSPRINT_AUTH_ENABLED", "true")
        context.setenv("SOWSPRINT_AUTH_USERS", json.dumps(users))
        context.setenv("SOWSPRINT_AUTH_API_KEYS", "")
        context.setenv("SOWSPRINT_WORKSPACE_SESSION_TTL_SECONDS", "1")
        reset_settings_cache()
        reset_default_session_store()
        try:
            ok, _message = module.sign_in("approver", password)
            assert ok and module.current_identity() is not None
            # Expiry: the 1-second bearer session is rejected and cleared by the UI wiring.
            time.sleep(1.1)
            assert module.current_identity() is None
            assert module.current_session_token() is None
            assert default_session_store().active_count == 0

            # Role downgrade in the trusted store invalidates an already-issued session.
            context.setenv("SOWSPRINT_WORKSPACE_SESSION_TTL_SECONDS", "60")
            reset_default_session_store()
            reset_settings_cache()
            ok, _message = module.sign_in("owner", password)
            assert ok
            token = module.current_session_token()
            assert token is not None
            downgraded = [
                _user_entry("owner", "viewer", password),
                _user_entry("approver", "approver", password),
            ]
            context.setenv("SOWSPRINT_AUTH_USERS", json.dumps(downgraded))
            reset_settings_cache()
            with pytest.raises(WorkspaceSessionRoleChangedError):
                default_session_store().validate(token, ServerAuthContext.from_settings())
            assert module.current_identity() is None

            # Fresh sign-in revokes the previous browser token (replay of the old token fails).
            context.setenv("SOWSPRINT_AUTH_USERS", json.dumps(users))
            reset_settings_cache()
            reset_default_session_store()
            ok, _message = module.sign_in("approver", password)
            assert ok
            first_token = module.current_session_token()
            assert first_token is not None
            ok, _message = module.sign_in("approver", password)
            assert ok
            second_token = module.current_session_token()
            assert second_token is not None and second_token != first_token
            with pytest.raises(WorkspaceSessionInvalidError):
                default_session_store().validate(first_token, ServerAuthContext.from_settings())

            # Account removal fails closed for an existing session.
            removed_users = [_user_entry("owner", OWNER_DEMO_ROLES, password)]
            context.setenv("SOWSPRINT_AUTH_USERS", json.dumps(removed_users))
            reset_settings_cache()
            with pytest.raises(WorkspaceSessionRoleChangedError):
                default_session_store().validate(
                    second_token, ServerAuthContext.from_settings()
                )
            assert module.current_identity() is None

            # Sign-out revokes the current token.
            context.setenv("SOWSPRINT_AUTH_USERS", json.dumps(users))
            reset_settings_cache()
            reset_default_session_store()
            ok, _message = module.sign_in("approver", password)
            assert ok
            signed_out_token = module.current_session_token()
            assert signed_out_token is not None
            module.sign_out()
            assert module.current_identity() is None
            with pytest.raises(WorkspaceSessionInvalidError):
                default_session_store().validate(
                    signed_out_token, ServerAuthContext.from_settings()
                )
        finally:
            reset_settings_cache()
            reset_default_session_store()
    reset_settings_cache()
    reset_default_session_store()
