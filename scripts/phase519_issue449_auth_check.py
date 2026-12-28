#!/usr/bin/env python
"""Independent offline verification of Issue #449 session-bound Workspace authorization.

Runs only against a temporary real-like Workspace built from the frozen Revision 7 fixture.  No
working store is written, no real login/password is used and no external system is called.  It
prints a secret-free PASS summary for the protocol's negative and positive checks.
"""

from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.provisioning import ProvisioningLedger  # noqa: E402
from sowsprint.security.auth import AuthConfigError, Authenticator  # noqa: E402
from sowsprint.tools.executor import ToolExecutor  # noqa: E402
from sowsprint.tools.planner import PlannedToolCall, ToolCallPlan  # noqa: E402
from sowsprint.tools.types import ToolExecutionResult  # noqa: E402
from sowsprint.workspace.auth_context import (  # noqa: E402
    ServerAuthContext,
    TrustedAuthContextError,
    TrustedRoleClaimError,
)
from sowsprint.workspace.auth_session import (  # noqa: E402
    WorkspaceSessionExpiredError,
    WorkspaceSessionIdentityMismatchError,
    WorkspaceSessionInvalidError,
    WorkspaceSessionRequiredError,
    WorkspaceSessionRoleChangedError,
    WorkspaceSessionStore,
)
from sowsprint.workspace.config import SYNTHETIC_MARKER, WorkspaceConfig  # noqa: E402
from sowsprint.workspace.decisions import WorkspaceDecisionLedger  # noqa: E402
from sowsprint.workspace.publication import (  # noqa: E402
    PublicationCode,
    evaluate_workspace_publication,
)
from sowsprint.workspace.refresh import _import_ledger_rows  # noqa: E402
from sowsprint.workspace.roles import OWNER_DEMO_ROLES, WorkspacePermissionError  # noqa: E402
from sowsprint.workspace.service import WorkspaceService  # noqa: E402
from sowsprint.workspace.synthetic import READY_C, build_workspace  # noqa: E402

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
        source="offline-check",
    )


def _real_like(root: Path) -> WorkspaceConfig:
    target = root / "real-like"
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
    return WorkspaceConfig(
        store_root=target,
        runs_db=target / "runs.db",
        clarifications_db=target / "clarifications.db",
        review_db=target / "review_workflow.db",
        provisioning_db=target / "provisioning.db",
        checkpoint_url=f"sqlite:///{target / 'checkpoints.db'}",
        audit_trail=target / "audit-trail",
        label="Offline Issue 449 check",
        synthetic=False,
    )


class _RecordingRegistry:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def execute(self, tool: str, arguments: dict):
        self.calls.append(tool)
        return ToolExecutionResult(
            tool=tool, ok=True, dry_run=False, request=dict(arguments)
        )


def _provisioning_plan() -> ToolCallPlan:
    return ToolCallPlan(
        summary="offline check",
        calls=[PlannedToolCall(tool="probe_tool", arguments={})],
    )


def _expect(exception_type, call, checks: list[tuple[str, bool]], name: str) -> None:
    try:
        call()
    except exception_type:
        checks.append((name, True))
    except Exception as exc:
        checks.append((f"{name} (unexpected {type(exc).__name__})", False))
    else:
        checks.append((f"{name} (no exception)", False))


def main() -> int:
    checks: list[tuple[str, bool]] = []
    with tempfile.TemporaryDirectory(prefix="phase519-auth-check-") as temp:
        root = Path(temp)
        config = _real_like(root)
        auth = _auth()
        store = WorkspaceSessionStore()
        service = WorkspaceService(config, auth_context=auth, session_store=store)
        case = service.case(READY_C)
        assert case is not None
        approve_kwargs = {
            "run_id": READY_C,
            "revision_number": case.revision_number,
            "snapshot_digest": case.snapshot_digest,
            "actor_id": "approver",
        }

        _expect(
            WorkspaceSessionRequiredError,
            lambda: service.approve(**approve_kwargs, actor_role="approver"),
            checks,
            "real write with username+role but no session is rejected",
        )
        _expect(
            WorkspaceSessionInvalidError,
            lambda: service.approve(**approve_kwargs, session_token="forged-token"),
            checks,
            "forged token is rejected",
        )

        now = [1000.0]
        short_store = WorkspaceSessionStore(ttl_seconds=10, clock=lambda: now[0])
        short_service = WorkspaceService(config, auth_context=auth, session_store=short_store)
        short = short_store.issue("approver", auth)
        now[0] += 11
        _expect(
            WorkspaceSessionExpiredError,
            lambda: short_service.approve(**approve_kwargs, session_token=short.token),
            checks,
            "expired token is rejected",
        )

        issued = store.issue("approver", auth)
        _expect(
            WorkspaceSessionIdentityMismatchError,
            lambda: service.approve(
                **{**approve_kwargs, "actor_id": "owner"}, session_token=issued.token
            ),
            checks,
            "token username mismatch is rejected",
        )
        viewer_token = store.issue("viewer", auth).token
        _expect(
            TrustedRoleClaimError,
            lambda: service.approve(
                **{**approve_kwargs, "actor_id": "viewer"},
                actor_role="approver",
                session_token=viewer_token,
            ),
            checks,
            "role claim exceeding session roles is rejected",
        )
        _expect(
            WorkspacePermissionError,
            lambda: service.confirm_provisioning(
                run_id=READY_C,
                revision_number=case.revision_number,
                snapshot_digest=case.snapshot_digest,
                actor_id="approver",
                destinations=["Jira"],
                confirmed=True,
                session_token=store.issue("approver", auth).token,
            ),
            checks,
            "Approver without Provisioning Authorizer cannot confirm provisioning",
        )

        before = WorkspaceSessionStore()
        token = before.issue("owner", ServerAuthContext.from_accounts([("owner", OWNER_DEMO_ROLES)])).token
        downgraded = ServerAuthContext.from_accounts([("owner", "viewer")], source="downgraded")
        downgraded_service = WorkspaceService(
            config, auth_context=downgraded, session_store=before
        )
        _expect(
            WorkspaceSessionRoleChangedError,
            lambda: downgraded_service.approve(
                **{**approve_kwargs, "actor_id": "owner"},
                session_token=token,
            ),
            checks,
            "role downgrade invalidates an existing session",
        )

        approved = service.approve(**approve_kwargs, session_token=issued.token)
        decision = approved.decision
        checks.append(
            (
                "valid session approves; actor/role come from the trusted session",
                bool(
                    decision is not None
                    and decision.actor_id == "approver"
                    and decision.actor_role == "approver"
                    and decision.auth_method == "session"
                    and decision.session_id == issued.principal.session_id
                ),
            )
        )
        publication = evaluate_workspace_publication(
            config, run_id=READY_C, require_provisioning=False, auth_context=auth
        )
        checks.append(("session-bound real approval is publication-eligible", publication.allowed))

        forged_config = _real_like(root / "forged")
        forged_case = WorkspaceService(forged_config, auth_context=auth).case(READY_C)
        assert forged_case is not None
        WorkspaceDecisionLedger(forged_config.review_db).record(
            run_id=READY_C,
            revision_number=forged_case.revision_number,
            snapshot_digest=forged_case.snapshot_digest,
            decision="approve",
            actor_id="approver",
            actor_role="approver",
            status_label="Approved",
            status_reason="raw row without session",
            synthetic=False,
        )
        forged = evaluate_workspace_publication(
            forged_config, run_id=READY_C, require_provisioning=False, auth_context=auth
        )
        checks.append(
            (
                "raw ledger row without session proof cannot authorise real publication",
                not forged.allowed
                and forged.code == PublicationCode.APPROVAL_SESSION_REQUIRED.value,
            )
        )

        no_context = WorkspaceService(
            _real_like(root / "no-context"),
            auth_context=ServerAuthContext(),
            session_store=WorkspaceSessionStore(),
        )
        no_context_case = no_context.case(READY_C)
        assert no_context_case is not None
        _expect(
            TrustedAuthContextError,
            lambda: no_context.approve(
                run_id=READY_C,
                revision_number=no_context_case.revision_number,
                snapshot_digest=no_context_case.snapshot_digest,
                actor_id="approver",
                actor_role="approver",
            ),
            checks,
            "real write without trusted context fails closed",
        )

    # ------------------------------------------------------------------ F-1 live provisioning boundary
    raw_exec_config = _real_like(root / "executor-raw")
    raw_case = WorkspaceService(raw_exec_config, auth_context=auth).case(READY_C)
    assert raw_case is not None
    raw_prov_db = root / "raw-executor-provisioning.db"
    ProvisioningLedger(raw_prov_db).confirm(
        run_id=READY_C,
        revision=raw_case.snapshot_digest,
        reviewer="provisioner",
        destinations=["Jira"],
    )
    raw_registry = _RecordingRegistry()
    raw_report = ToolExecutor(
        raw_registry,
        dry_run=False,
        run_id=READY_C,
        workspace_config=raw_exec_config,
        auth_context=auth,
    ).execute(
        _provisioning_plan(),
        decision=SimpleNamespace(allowed=True),
        run_id=READY_C,
        revision=raw_case.snapshot_digest,
    )
    checks.append(
        (
            "live ToolExecutor refuses a raw provisioning row for a Workspace-managed run",
            bool(raw_report.refused and not raw_registry.calls),
        )
    )

    positive_config = _real_like(root / "executor-positive")
    positive_store = WorkspaceSessionStore()
    positive_service = WorkspaceService(
        positive_config, auth_context=auth, session_store=positive_store
    )
    positive_case = positive_service.case(READY_C)
    assert positive_case is not None
    positive_service.approve(
        run_id=READY_C,
        revision_number=positive_case.revision_number,
        snapshot_digest=positive_case.snapshot_digest,
        actor_id="approver",
        session_token=positive_store.issue("approver", auth).token,
    )
    positive_service.confirm_provisioning(
        run_id=READY_C,
        revision_number=positive_case.revision_number,
        snapshot_digest=positive_case.snapshot_digest,
        actor_id="provisioner",
        destinations=["Jira"],
        confirmed=True,
        session_token=positive_store.issue("provisioner", auth).token,
    )
    positive_registry = _RecordingRegistry()
    positive_report = ToolExecutor(
        positive_registry,
        dry_run=False,
        run_id=READY_C,
        workspace_config=positive_config,
        auth_context=auth,
    ).execute(
        _provisioning_plan(),
        decision=SimpleNamespace(allowed=True),
        run_id=READY_C,
        revision=positive_case.snapshot_digest,
    )
    checks.append(
        (
            "live ToolExecutor allows only the trusted session-bound approval + confirmation",
            bool(not positive_report.refused and positive_registry.calls == ["probe_tool"]),
        )
    )
    stale_registry = _RecordingRegistry()
    stale_report = ToolExecutor(
        stale_registry,
        dry_run=False,
        run_id=READY_C,
        workspace_config=positive_config,
        auth_context=auth,
    ).execute(
        _provisioning_plan(),
        decision=SimpleNamespace(allowed=True),
        run_id=READY_C,
        revision="0" * 64,
    )
    checks.append(
        (
            "live ToolExecutor refuses a stale digest even with approvals present",
            bool(stale_report.refused and not stale_registry.calls),
        )
    )

    # ------------------------------------------------------------------ F-2 migration
    migration_source = root / "migration-source"
    migration_target = root / "migration-target"
    migration_source.mkdir()
    migration_target.mkdir()
    with sqlite3.connect(migration_source / "provisioning.db") as db:
        db.execute(
            "CREATE TABLE provisioning_confirmations (run_id TEXT NOT NULL, revision TEXT NOT NULL, "
            "reviewer TEXT NOT NULL, destinations TEXT NOT NULL, created_at TEXT NOT NULL, "
            "PRIMARY KEY (run_id, revision))"
        )
        db.execute(
            "INSERT INTO provisioning_confirmations VALUES "
            "('migration-run','migration-digest','legacy-reviewer','Jira','then')"
        )
    try:
        migrated = _import_ledger_rows(
            migration_source, migration_target, ["migration-run"]
        )
        migrated_row = ProvisioningLedger(migration_target / "provisioning.db").latest(
            "migration-run", "migration-digest"
        )
        checks.append(
            (
                "refresh migrates a pre-#449 provisioning schema and preserves the row",
                bool(
                    migrated["provisioning_confirmations"] == 1
                    and migrated_row is not None
                    and migrated_row.reviewer == "legacy-reviewer"
                    and migrated_row.auth_method == ""
                    and migrated_row.session_proof == ""
                ),
            )
        )
    except Exception as exc:
        checks.append((f"refresh migration from a pre-#449 schema failed ({exc})", False))

    # ------------------------------------------------------------------ F-3 remediation / supersede
    remediation_config = _real_like(root / "remediation")
    remediation_case = WorkspaceService(remediation_config, auth_context=auth).case(READY_C)
    assert remediation_case is not None
    WorkspaceDecisionLedger(remediation_config.review_db).record(
        run_id=READY_C,
        revision_number=remediation_case.revision_number,
        snapshot_digest=remediation_case.snapshot_digest,
        decision="approve",
        actor_id="approver",
        actor_role="approver",
        status_label="Approved",
        status_reason="legacy approval",
        synthetic=False,
    )
    remediation_store = WorkspaceSessionStore()
    remediation_service = WorkspaceService(
        remediation_config, auth_context=auth, session_store=remediation_store
    )
    remediation_updated = remediation_service.approve(
        run_id=READY_C,
        revision_number=remediation_case.revision_number,
        snapshot_digest=remediation_case.snapshot_digest,
        actor_id="approver",
        session_token=remediation_store.issue("approver", auth).token,
    )
    checks.append(
        (
            "a fresh session-bound approval supersedes a legacy approval row",
            bool(
                remediation_updated.decision is not None
                and remediation_updated.decision.auth_method == "session"
                and remediation_updated.decision.session_proof
                and remediation_updated.decision.supersedes_decision_id is not None
            ),
        )
    )
    ProvisioningLedger(remediation_config.provisioning_db).confirm(
        run_id=READY_C,
        revision=remediation_case.snapshot_digest,
        reviewer="provisioner",
        destinations=["Jira"],
        actor_role="provisioning_authorizer",
    )
    remediation_confirmed = remediation_service.confirm_provisioning(
        run_id=READY_C,
        revision_number=remediation_case.revision_number,
        snapshot_digest=remediation_case.snapshot_digest,
        actor_id="provisioner",
        destinations=["Jira"],
        confirmed=True,
        session_token=remediation_store.issue("provisioner", auth).token,
    )
    remediation_publication = evaluate_workspace_publication(
        remediation_config, run_id=READY_C, require_provisioning=True, auth_context=auth
    )
    checks.append(
        (
            "a fresh session-bound confirmation supersedes a legacy provisioning row",
            bool(
                remediation_confirmed.provisioning_confirmation is not None
                and remediation_confirmed.provisioning_confirmation.auth_method == "session"
                and bool(remediation_confirmed.provisioning_confirmation.session_proof)
                and remediation_publication.allowed
            ),
        )
    )

    # ------------------------------------------------------------------ F-4 forged proof
    forged_proof_config = _real_like(root / "forged-proof")
    forged_proof_case = WorkspaceService(forged_proof_config, auth_context=auth).case(READY_C)
    assert forged_proof_case is not None
    WorkspaceDecisionLedger(forged_proof_config.review_db).record(
        run_id=READY_C,
        revision_number=forged_proof_case.revision_number,
        snapshot_digest=forged_proof_case.snapshot_digest,
        decision="approve",
        actor_id="approver",
        actor_role="approver",
        status_label="Approved",
        status_reason="fabricated session proof",
        synthetic=False,
        auth_method="session",
        session_id="fabricated-session-id",
    )
    forged_proof_pub = evaluate_workspace_publication(
        forged_proof_config, run_id=READY_C, require_provisioning=False, auth_context=auth
    )
    checks.append(
        (
            "fabricated auth_method=session + session_id is rejected without a valid proof",
            bool(
                not forged_proof_pub.allowed
                and forged_proof_pub.code
                == PublicationCode.APPROVAL_SESSION_PROOF_INVALID.value
            ),
        )
    )

    # ------------------------------------------------------------------ F-5 duplicate usernames
    duplicate_users = json.dumps(
        [
            {"username": "dup", "role": "approver", "password_hash": "scrypt.fake"},
            {"username": "dup", "role": "viewer", "password_hash": "scrypt.fake"},
        ]
    )
    try:
        Authenticator.from_settings(
            SimpleNamespace(
                auth_enabled=True, auth_users=duplicate_users, auth_api_keys=""
            )
        )
    except AuthConfigError:
        checks.append(("duplicate usernames are rejected by the Authenticator", True))
    except Exception as exc:
        checks.append((f"duplicate usernames raised unexpected {type(exc).__name__}", False))
    else:
        checks.append(("duplicate usernames are rejected by the Authenticator", False))
    duplicate_context = ServerAuthContext.from_raw_users(duplicate_users)
    checks.append(
        (
            "duplicate usernames fail closed in the trusted auth context",
            bool(duplicate_context.configured and "duplicate" in duplicate_context.error),
        )
    )

    failed = [name for name, ok in checks if not ok]
    for name, ok in checks:
        print(f"{'PASS' if ok else 'FAIL'}: {name}")
    print(f"{len(checks) - len(failed)}/{len(checks)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
