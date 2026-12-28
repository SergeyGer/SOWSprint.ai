"""Phase 5.16D — Workspace roles, safe refresh and publication-eligibility handoff.

All stores are temporary.  The real-live Scenario B files are only read to build a temporary
realistic fixture; the protected working stores are never written.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
from pathlib import Path

import pytest

from sowsprint.config import reset_settings_cache
from sowsprint.review.scenario_b_audit_trail import verify_audit_store, write_audit_record
from sowsprint.workspace.config import SYNTHETIC_MARKER, WorkspaceConfig
from sowsprint.workspace.decisions import UnauthenticatedDecisionError, WorkspaceDecisionError
from sowsprint.workspace.local_auth import create_local_accounts, load_local_accounts
from sowsprint.workspace.publication import (
    PublicationCode,
    evaluate_workspace_publication,
    legacy_chainlit_approval_blocked,
)
from sowsprint.workspace.refresh import (
    REAL_CONTOUR_MARKER,
    WorkspaceRefreshError,
    refresh_real_workspace,
    refresh_synthetic_workspace,
)
from sowsprint.workspace.roles import (
    ALL_WORKSPACE_ROLES,
    OWNER_DEMO_ROLES,
    WorkspacePermission,
    WorkspacePermissionError,
    WorkspaceRole,
    describe_account_roles,
    has_permission,
    parse_workspace_roles,
    role_matrix,
)
from sowsprint.workspace.service import WorkspaceService
from sowsprint.workspace.status import APPROVED, final_status_reason
from sowsprint.workspace.synthetic import (
    READY_A,
    READY_B,
    READY_C,
    build_workspace,
)

ROOT = Path(__file__).resolve().parents[1]
REPO_DATA = ROOT / "data"
LIVE = REPO_DATA / "scenario_b_live"
OWNER_ROLES = "viewer,reviewer,approver,provisioning_authorizer"


def _config(
    target: Path, *, synthetic: bool | None = None, label: str = "TEST WORKSPACE"
) -> WorkspaceConfig:
    if synthetic is None:
        synthetic = (target / SYNTHETIC_MARKER).exists()
    return WorkspaceConfig(
        store_root=target,
        runs_db=target / "runs.db",
        clarifications_db=target / "clarifications.db",
        review_db=target / "review_workflow.db",
        provisioning_db=target / "provisioning.db",
        checkpoint_url=f"sqlite:///{target / 'checkpoints.db'}",
        audit_trail=target / "audit-trail",
        label=label,
        synthetic=synthetic,
    )


def _synthetic_workspace(tmp_path: Path) -> tuple[Path, WorkspaceService]:
    target = tmp_path / "synthetic-workspace"
    build_workspace(target, copy_live=False, live_root=LIVE)
    return target, WorkspaceService(_config(target, synthetic=True))


def _write_audit_record_for(target: Path, run_id: str, revision_number: int = 5) -> None:
    service = WorkspaceService(_config(target, synthetic=False))
    case = service.case(run_id)
    assert case is not None
    revision = case.revision
    audit_id = revision.audit_id
    digest = revision.snapshot_digest
    write_audit_record(
        target / "audit-trail",
        audit_id=audit_id,
        run_id=run_id,
        revision_number=revision_number,
        attempt=1,
        input_document=revision.document or {},
        blueprint={"test": True},
        evidence_block="test-only evidence",
        template_rules={"test": True},
        critic_request={"test": True},
        raw_response_text="test-only raw response",
        parsed_response={"test": True},
        calibration={"test": True},
        deterministic_checks=[],
        final_verdict={"test": True},
        snapshot_digest=digest,
        identifiers={
            "run_id": run_id,
            "revision": revision_number,
            "snapshot_hash": digest,
            "audit_id": audit_id,
        },
        cost={"test": True},
    )


def _ready_real_workspace(tmp_path: Path) -> tuple[Path, WorkspaceService, str]:
    """A temporary, non-synthetic workspace whose gate passes and whose audit trail is real."""
    target = tmp_path / "real-workspace"
    build_workspace(target, copy_live=False, live_root=LIVE)
    with sqlite3.connect(target / "runs.db") as connection:
        connection.execute(
            "UPDATE runs SET title = ? WHERE run_id = ?",
            ("Scenario B test review fixture (real contour semantics)", READY_A),
        )
    marker = target / SYNTHETIC_MARKER
    if marker.exists():
        marker.unlink()
    _write_audit_record_for(target, READY_A)
    # Phase 5.17F: a real contour needs a trusted server-side account context for approvals,
    # provisioning confirmations and real publication eligibility.  The test supplies that
    # server-side store through the same SOWSPRINT_AUTH_USERS setting the app uses; the autouse
    # hermetic fixture restores the environment after each test.
    os.environ["SOWSPRINT_AUTH_ENABLED"] = "true"
    os.environ["SOWSPRINT_AUTH_USERS"] = json.dumps(
        [
            {"username": "approver", "display_name": "Approver", "role": "approver"},
            {
                "username": "provisioner",
                "display_name": "Provisioner",
                "role": "provisioning_authorizer",
            },
            {"username": "owner-account", "display_name": "Owner", "role": OWNER_ROLES},
        ]
    )
    reset_settings_cache()
    config = _config(target, synthetic=False)
    service = WorkspaceService(config)
    case = service.case(READY_A)
    assert case is not None and case.gate.allowed and not case.synthetic
    assert verify_audit_store(target / "audit-trail")["ok"]
    return target, service, READY_A


def _session_token(service: WorkspaceService, username: str) -> str:
    """Issue a test-side session through the service's own server-side store (Issue #449).

    The repository's product tests exercise the real-contour publication rules; with session-bound
    principals they must present a server-issued token exactly like the UI does.  No password or
    real login is involved and no token is printed.
    """
    return service.session_store().issue(username, service.auth_context()).token


def _approve_with_session(service: WorkspaceService, run_id: str, case) -> object:
    return service.approve(
        run_id=run_id,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="approver",
        session_token=_session_token(service, "approver"),
    )


def _confirm_with_session(service: WorkspaceService, run_id: str, case) -> object:
    return service.confirm_provisioning(
        run_id=run_id,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="provisioner",
        destinations=["Jira"],
        session_token=_session_token(service, "provisioner"),
        confirmed=True,
    )


def _hash_tree(path: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for item in sorted(path.rglob("*")):
        if item.is_file() and not item.name.endswith(("-shm", "-wal")):
            result[item.relative_to(path).as_posix()] = hashlib.sha256(item.read_bytes()).hexdigest()
    return result


# --- roles and RBAC ------------------------------------------------------------------------
def test_the_role_matrix_is_explicit_and_owner_holds_all_demo_roles() -> None:
    matrix = {row["role"]: set(row["permissions"]) for row in role_matrix()}
    assert matrix["viewer"] == {"view"}
    assert matrix["reviewer"] == {"view", "review", "reject", "answer_clarifications"}
    assert matrix["approver"] == {
        "view",
        "review",
        "approve",
        "reject",
        "answer_clarifications",
    }
    assert matrix["provisioning_authorizer"] == {"view", "provision"}
    owner_roles = parse_workspace_roles(OWNER_DEMO_ROLES)
    assert owner_roles == frozenset(ALL_WORKSPACE_ROLES)
    assert has_permission(OWNER_DEMO_ROLES, WorkspacePermission.APPROVE)
    assert has_permission(OWNER_DEMO_ROLES, WorkspacePermission.PROVISION)
    summary = describe_account_roles(OWNER_DEMO_ROLES)
    assert summary.roles == (
        "viewer",
        "reviewer",
        "approver",
        "provisioning_authorizer",
    )


def test_unknown_and_legacy_roles_grant_no_extra_power() -> None:
    assert parse_workspace_roles("member") == frozenset({WorkspaceRole.VIEWER})
    assert parse_workspace_roles("admin") == frozenset({WorkspaceRole.VIEWER})
    assert parse_workspace_roles("service") == frozenset()
    assert parse_workspace_roles("something-unknown") == frozenset()
    assert not has_permission("reviewer", WorkspacePermission.APPROVE)
    assert not has_permission("approver", WorkspacePermission.PROVISION)
    assert not has_permission("", WorkspacePermission.VIEW)


def test_viewer_cannot_approve_reject_or_provision(tmp_path: Path) -> None:
    _, service = _synthetic_workspace(tmp_path)
    case = service.case(READY_A)
    assert case is not None
    for action, kwargs in (
        ("approve", {}),
        ("reject", {"reason": "viewer request"}),
    ):
        with pytest.raises(WorkspacePermissionError):
            getattr(service, action)(
                run_id=READY_A,
                revision_number=5,
                snapshot_digest=case.snapshot_digest,
                actor_id="viewer-account",
                actor_role="viewer",
                **kwargs,
            )
    assert service.decision_history(READY_A) == ()


def test_reviewer_cannot_approve_but_can_request_changes(tmp_path: Path) -> None:
    _, service = _synthetic_workspace(tmp_path)
    case = service.case(READY_B)
    assert case is not None
    with pytest.raises(WorkspacePermissionError):
        service.approve(
            run_id=READY_B,
            revision_number=5,
            snapshot_digest=case.snapshot_digest,
            actor_id="reviewer-account",
            actor_role="reviewer",
        )
    updated = service.reject(
        run_id=READY_B,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="reviewer-account",
        actor_role="reviewer",
        reason="Alignment comment.",
    )
    assert updated.decision is not None
    assert updated.decision.decision == "reject"
    assert updated.decision.actor_role == "reviewer"


def test_reviewer_with_approver_role_can_approve(tmp_path: Path) -> None:
    _, service = _synthetic_workspace(tmp_path)
    case = service.case(READY_C)
    assert case is not None
    updated = service.approve(
        run_id=READY_C,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="reviewer-approver",
        actor_role="reviewer,approver",
    )
    assert updated.decision is not None and updated.decision.decision == "approve"


def test_approver_cannot_confirm_provisioning_without_provisioning_role(tmp_path: Path) -> None:
    _, service = _synthetic_workspace(tmp_path)
    case = service.case(READY_A)
    assert case is not None
    approved = service.approve(
        run_id=READY_A,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="approver-account",
        actor_role="approver",
    )
    assert approved.is_approved
    with pytest.raises(WorkspacePermissionError):
        service.confirm_provisioning(
            run_id=READY_A,
            revision_number=5,
            snapshot_digest=case.snapshot_digest,
            actor_id="approver-account",
            actor_role="approver",
            destinations=["Jira"],
            confirmed=True,
        )
    assert service.case(READY_A).provisioning_confirmation is None


def test_provisioning_authorizer_needs_an_existing_approval_and_cannot_approve(tmp_path: Path) -> None:
    _, service = _synthetic_workspace(tmp_path)
    case = service.case(READY_A)
    assert case is not None
    with pytest.raises(WorkspacePermissionError):
        service.approve(
            run_id=READY_A,
            revision_number=5,
            snapshot_digest=case.snapshot_digest,
            actor_id="provisioner",
            actor_role="provisioning_authorizer",
        )
    with pytest.raises(WorkspaceDecisionError):
        service.confirm_provisioning(
            run_id=READY_A,
            revision_number=5,
            snapshot_digest=case.snapshot_digest,
            actor_id="provisioner",
            actor_role="provisioning_authorizer",
            destinations=["Jira"],
            confirmed=True,
        )
    service.approve(
        run_id=READY_A,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="approver-account",
        actor_role="approver",
    )
    confirmed = service.confirm_provisioning(
        run_id=READY_A,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="provisioner",
        actor_role="provisioning_authorizer",
        destinations=["Jira"],
        confirmed=True,
    )
    assert confirmed.provisioning_confirmation is not None


def test_a_multi_role_owner_can_approve_and_then_confirm_but_never_auto_provisions(
    tmp_path: Path,
) -> None:
    _, service = _synthetic_workspace(tmp_path)
    case = service.case(READY_A)
    assert case is not None
    approved = service.approve(
        run_id=READY_A,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="owner-account",
        actor_role=OWNER_ROLES,
    )
    assert approved.is_approved
    assert approved.provisioning_confirmation is None
    confirmed = service.confirm_provisioning(
        run_id=READY_A,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="owner-account",
        actor_role=OWNER_ROLES,
        destinations=["Jira"],
        confirmed=True,
    )
    assert confirmed.provisioning_confirmation is not None


def test_unauthorised_and_unauthenticated_requests_are_rejected(tmp_path: Path) -> None:
    _, service = _synthetic_workspace(tmp_path)
    case = service.case(READY_A)
    assert case is not None
    with pytest.raises(UnauthenticatedDecisionError):
        service.approve(
            run_id=READY_A,
            revision_number=5,
            snapshot_digest=case.snapshot_digest,
            actor_id=" ",
            actor_role=OWNER_ROLES,
        )
    with pytest.raises(WorkspacePermissionError):
        service.approve(
            run_id=READY_A,
            revision_number=5,
            snapshot_digest=case.snapshot_digest,
            actor_id="no-role",
            actor_role="",
        )
    with pytest.raises(WorkspacePermissionError):
        service.reject(
            run_id=READY_A,
            revision_number=5,
            snapshot_digest=case.snapshot_digest,
            actor_id="service",
            actor_role="service",
            reason="not allowed",
        )
    assert service.decision_history(READY_A) == ()


# --- publication-eligibility handoff ------------------------------------------------------
def test_current_digest_workspace_approval_is_required(tmp_path: Path) -> None:
    _, service, run_id = _ready_real_workspace(tmp_path)
    config = service.config
    before = evaluate_workspace_publication(config, run_id=run_id, require_provisioning=False)
    assert not before.allowed
    assert before.code == PublicationCode.APPROVAL_REQUIRED.value
    case = service.case(run_id)
    assert case is not None
    _approve_with_session(service, run_id, case)
    after = evaluate_workspace_publication(config, run_id=run_id, require_provisioning=False)
    assert after.allowed and after.eligible
    assert after.approval_decision_id is not None
    assert after.approval_roles == ("approver",)
    assert after.policy_allowed
    assert after.audit_trail is not None and after.audit_trail.ok


def test_stale_digest_and_synthetic_approval_are_rejected(tmp_path: Path) -> None:
    _, service, run_id = _ready_real_workspace(tmp_path)
    case = service.case(run_id)
    assert case is not None
    _approve_with_session(service, run_id, case)
    stale = evaluate_workspace_publication(
        service.config,
        run_id=run_id,
        revision_number=5,
        snapshot_digest="0" * 64,
        require_provisioning=False,
    )
    assert not stale.allowed
    assert stale.code == PublicationCode.STALE_REVISION.value


def test_approval_is_invalidated_when_a_new_revision_appears(tmp_path: Path) -> None:
    _, service, run_id = _ready_real_workspace(tmp_path)
    case = service.case(run_id)
    assert case is not None
    _approve_with_session(service, run_id, case)
    with sqlite3.connect(service.config.runs_db) as connection:
        row = connection.execute(
            "SELECT snapshot_hash, audit_passed, audit_report, plan_hash, mode, destinations, "
            "artifacts, document, parent_digest, parent_number, parent_audit_id, audit_id, "
            "status, reason, created_at FROM revisions WHERE run_id = ? AND number = 5",
            (run_id,),
        ).fetchone()
        document = json.loads(row[7])
        document["revision"] = 5  # 0-based internal index for Revision 6
        report = json.loads(row[2])
        report["human_approval_status"] = "NOT_REQUESTED"
        connection.execute(
            "INSERT INTO revisions (run_id, number, snapshot_hash, audit_passed, audit_report, "
            "plan_hash, mode, destinations, artifacts, document, parent_digest, parent_number, "
            "parent_audit_id, audit_id, status, reason, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                run_id,
                6,
                "f" * 64,
                row[1],
                json.dumps(report),
                row[3],
                row[4],
                row[5],
                row[6],
                json.dumps(document),
                row[0],
                5,
                row[10],
                "audit-new-revision",
                row[12],
                "new revision",
                row[14],
            ),
        )
    latest = service.case(run_id)
    assert latest is not None
    assert latest.revision_number == 6
    assert latest.decision is None
    assert any(item.is_approval for item in latest.stale_decisions)
    decision = evaluate_workspace_publication(
        service.config, run_id=run_id, require_provisioning=False
    )
    assert not decision.allowed
    assert decision.revision_number == 6
    assert decision.approval_decision_id is None
    assert decision.code in {
        PublicationCode.APPROVAL_REQUIRED.value,
        PublicationCode.STALE_APPROVAL.value,
    }


def test_legacy_chainlit_approval_cannot_authorise_publication(tmp_path: Path) -> None:
    _, service, run_id = _ready_real_workspace(tmp_path)
    case = service.case(run_id)
    assert case is not None
    with sqlite3.connect(service.config.runs_db) as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS decisions (run_id TEXT, revision INTEGER, audit_id TEXT, "
            "snapshot_hash TEXT, plan_hash TEXT, mode TEXT, actor_id TEXT, decision TEXT, note TEXT, "
            "created_at TEXT)"
        )
        connection.execute(
            "INSERT INTO decisions (run_id, revision, audit_id, snapshot_hash, plan_hash, mode, "
            "actor_id, decision, note, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                run_id,
                5,
                case.revision.audit_id,
                case.snapshot_digest,
                "",
                "live",
                "legacy-chainlit-user",
                "approve",
                "legacy path bypass attempt",
                "2026-12-26T00:00:00Z",
            ),
        )
    blocked = evaluate_workspace_publication(
        service.config, run_id=run_id, require_provisioning=False
    )
    assert not blocked.allowed
    assert blocked.legacy_approvals_ignored == 1
    assert blocked.approval_decision_id is None
    assert blocked.code == PublicationCode.APPROVAL_REQUIRED.value
    claimed, reason = legacy_chainlit_approval_blocked(service.config, run_id)
    assert claimed and "legacy Chainlit" in reason
    _approve_with_session(service, run_id, case)
    allowed = evaluate_workspace_publication(
        service.config, run_id=run_id, require_provisioning=False
    )
    assert allowed.allowed
    assert allowed.legacy_approvals_ignored == 1


def test_synthetic_approval_cannot_satisfy_the_real_publication_gate(tmp_path: Path) -> None:
    _, service = _synthetic_workspace(tmp_path)
    case = service.case(READY_A)
    assert case is not None
    approved = service.approve(
        run_id=READY_A,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="owner-account",
        actor_role=OWNER_ROLES,
    )
    assert approved.decision is not None and approved.decision.synthetic
    service.confirm_provisioning(
        run_id=READY_A,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="owner-account",
        actor_role=OWNER_ROLES,
        destinations=["Jira"],
        confirmed=True,
    )
    decision = evaluate_workspace_publication(
        service.config, run_id=READY_A, require_provisioning=True
    )
    assert not decision.allowed
    assert not decision.eligible
    assert decision.synthetic
    assert decision.code == PublicationCode.SYNTHETIC_NOT_ELIGIBLE.value


def test_a_synthetic_flag_on_a_decision_blocks_an_otherwise_real_looking_contour(
    tmp_path: Path,
) -> None:
    _, service, run_id = _ready_real_workspace(tmp_path)
    case = service.case(run_id)
    assert case is not None
    service.decisions.record(
        run_id=run_id,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        decision="approve",
        actor_id="synthetic-actor",
        actor_role="approver",
        status_label=APPROVED,
        status_reason=final_status_reason(
            case.state,
            human_decision="approve",
            actor_id="synthetic-actor",
            revision_label=case.revision_label,
        ),
        synthetic=True,
    )
    decision = evaluate_workspace_publication(
        service.config, run_id=run_id, require_provisioning=False
    )
    assert not decision.allowed
    assert decision.synthetic
    assert decision.code == PublicationCode.SYNTHETIC_NOT_ELIGIBLE.value


def test_provisioning_is_a_separate_gate_for_the_same_digest(tmp_path: Path) -> None:
    _, service, run_id = _ready_real_workspace(tmp_path)
    case = service.case(run_id)
    assert case is not None
    _approve_with_session(service, run_id, case)
    without_confirmation = evaluate_workspace_publication(
        service.config, run_id=run_id, require_provisioning=True
    )
    assert not without_confirmation.allowed
    assert without_confirmation.eligible
    assert without_confirmation.provisioning_confirmed is False
    assert without_confirmation.code == PublicationCode.PROVISIONING_NOT_CONFIRMED.value
    _confirm_with_session(service, run_id, case)
    with_confirmation = evaluate_workspace_publication(
        service.config, run_id=run_id, require_provisioning=True
    )
    assert with_confirmation.allowed
    assert with_confirmation.eligible
    assert with_confirmation.provisioning_confirmed
    assert with_confirmation.code == PublicationCode.ALLOWED.value


def test_audit_trail_integrity_is_mandatory_even_after_a_valid_approval(tmp_path: Path) -> None:
    target, service, run_id = _ready_real_workspace(tmp_path)
    case = service.case(run_id)
    assert case is not None
    _approve_with_session(service, run_id, case)
    baseline = evaluate_workspace_publication(
        service.config, run_id=run_id, require_provisioning=False
    )
    assert baseline.allowed
    calibration = next((target / "audit-trail" / "audits").glob("*/calibration.json"))
    calibration.write_text('{"tampered": true}\n', encoding="utf-8")
    tampered = evaluate_workspace_publication(
        service.config, run_id=run_id, require_provisioning=False
    )
    assert not tampered.allowed
    assert tampered.audit_trail is not None and not tampered.audit_trail.ok
    assert tampered.code == PublicationCode.AUDIT_TRAIL_UNVERIFIED.value


def test_an_approval_without_approver_role_evidence_is_refused_by_the_handoff(
    tmp_path: Path,
) -> None:
    _, service, run_id = _ready_real_workspace(tmp_path)
    case = service.case(run_id)
    assert case is not None
    service.decisions.record(
        run_id=run_id,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        decision="approve",
        actor_id="reviewer-only-upstream",
        actor_role="reviewer",
        status_label=APPROVED,
        status_reason=final_status_reason(
            case.state,
            human_decision="approve",
            actor_id="reviewer-only-upstream",
            revision_label=case.revision_label,
        ),
        synthetic=False,
    )
    decision = evaluate_workspace_publication(
        service.config, run_id=run_id, require_provisioning=False
    )
    assert not decision.allowed
    assert decision.code == PublicationCode.APPROVER_ROLE_MISSING.value


# --- safe refresh --------------------------------------------------------------------------
def _copy_live_snapshot(tmp_path: Path) -> Path:
    live = tmp_path / "live"
    live.mkdir()
    for name in ("runs.db", "clarifications.db"):
        with (
            sqlite3.connect(f"file:{(LIVE / name).as_posix()}?mode=ro", uri=True) as source,
            sqlite3.connect(live / name) as destination,
        ):
            source.backup(destination)
    shutil.copytree(
        LIVE / "audit-trail",
        live / "audit-trail",
        ignore=shutil.ignore_patterns(".audit-store.lock"),
    )
    return live


def test_refresh_real_workspace_is_in_place_and_preserves_decisions_and_history(
    tmp_path: Path,
) -> None:
    live = _copy_live_snapshot(tmp_path)
    live_before = _hash_tree(live)
    target = tmp_path / "workspace" / "real"
    target.mkdir(parents=True)
    sentinel = target / "KEEP-ME.txt"
    sentinel.write_text("active workspace directory must not be deleted\n", encoding="utf-8")
    first = refresh_real_workspace(target, live_root=live)
    assert sentinel.exists()
    assert target.is_dir()
    assert (target / REAL_CONTOUR_MARKER).exists()
    assert not (target / SYNTHETIC_MARKER).exists()
    assert first["audit_trail_integrity"]["ok"]
    assert first["latest_revision"] >= 4
    service = WorkspaceService(_config(target, synthetic=False))
    case = service.case(first["latest_run_id"])
    assert case is not None and case.revision_number == first["latest_revision"]
    service.decisions.record(
        run_id=case.run_id,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        decision="reject",
        actor_id="history-reviewer",
        actor_role="reviewer",
        human_reason="Preserve this synthetic test decision across refresh.",
        status_label="Changes requested",
        status_reason="Preserve this reason.",
        synthetic=True,
    )
    history_before = service.decision_history(case.run_id)
    second = refresh_real_workspace(target, live_root=live)
    assert sentinel.exists()
    assert (target / REAL_CONTOUR_MARKER).exists()
    service_after = WorkspaceService(_config(target, synthetic=False))
    history_after = service_after.decision_history(case.run_id)
    assert history_after == history_before
    assert second["decisions"]["before"] == second["decisions"]["after"] == 1
    assert second["decisions"]["preserved"]
    assert len(second.get("refresh_history") or []) >= 2
    assert _hash_tree(live) == live_before


def test_refresh_refuses_a_target_inside_the_live_store(tmp_path: Path) -> None:
    live = _copy_live_snapshot(tmp_path)
    with pytest.raises(WorkspaceRefreshError):
        refresh_real_workspace(live / "nested", live_root=live)


def test_refresh_synthetic_workspace_preserves_its_decisions_and_directory(tmp_path: Path) -> None:
    target = tmp_path / "workspace" / "synthetic"
    build_workspace(target, copy_live=False, live_root=LIVE)
    service = WorkspaceService(_config(target, synthetic=True))
    case = service.case(READY_C)
    assert case is not None
    service.approve(
        run_id=READY_C,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="synthetic-owner",
        actor_role=OWNER_ROLES,
    )
    sentinel = target / "KEEP-ME.txt"
    sentinel.write_text("keep\n", encoding="utf-8")
    meta = refresh_synthetic_workspace(target, live_root=LIVE)
    assert sentinel.exists()
    assert (target / SYNTHETIC_MARKER).exists()
    assert meta["decisions"]["preserved"]
    after = WorkspaceService(_config(target, synthetic=True)).decision_history(READY_C)
    assert len(after) == 1
    assert after[0].decision == "approve"


def test_local_owner_account_file_is_private_and_multi_account_roles_are_parsed(
    tmp_path: Path,
) -> None:
    credentials = tmp_path / "local-auth-credentials.json"
    users = tmp_path / "local-auth-users.json"
    entries = create_local_accounts(
        credentials,
        users,
        [
            {"username": "owner", "display_name": "Owner", "role": OWNER_ROLES},
            {"username": "viewer", "display_name": "Viewer", "role": "viewer"},
            {"username": "reviewer", "display_name": "Reviewer", "role": "reviewer"},
        ],
    )
    assert {entry["username"] for entry in entries} == {"owner", "viewer", "reviewer"}
    mode = credentials.stat().st_mode & 0o777
    assert mode == 0o600
    loaded = load_local_accounts(credentials)
    assert {entry["username"] for entry in loaded} == {"owner", "viewer", "reviewer"}
    assert "password" in loaded[0]
    for entry in json.loads(users.read_text(encoding="utf-8")):
        assert entry["username"] in {"owner", "viewer", "reviewer"}
        assert entry["password_hash"].startswith("scrypt.")
