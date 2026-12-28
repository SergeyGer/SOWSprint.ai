"""Phase 5.19 — Issue #449 session-bound trusted authorization.

Every write path (approval, rejection, clarification answer, provisioning confirmation) must be
authorised by a server-issued, short-lived session token bound to the authenticated username and to
the roles resolved from the trusted server-side account store.  A caller-supplied username or
``actor_role`` alone must not authorise a real write.  The real publication handoff re-verifies the
session provenance recorded in the ledger and the separate provisioning confirmation.

All stores are temporary; no real Scenario B store, no frozen fixture and no external system is
written.  Synthetic fixtures keep their documented explicit test-role fallback (marked
``auth_method="explicit_test"``), which this file pins.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from sowsprint.provisioning import ProvisioningLedger
from sowsprint.workspace.auth_context import (
    ServerAuthContext,
    TrustedAuthContextError,
    TrustedRoleClaimError,
)
from sowsprint.workspace.auth_session import (
    WorkspaceSessionExpiredError,
    WorkspaceSessionIdentityMismatchError,
    WorkspaceSessionInvalidError,
    WorkspaceSessionRequiredError,
    WorkspaceSessionRoleChangedError,
    WorkspaceSessionStore,
)
from sowsprint.workspace.config import SYNTHETIC_MARKER, WorkspaceConfig
from sowsprint.workspace.decisions import WorkspaceDecisionLedger
from sowsprint.workspace.publication import PublicationCode, evaluate_workspace_publication
from sowsprint.workspace.roles import OWNER_DEMO_ROLES, WorkspacePermissionError
from sowsprint.workspace.service import WorkspaceService
from sowsprint.workspace.synthetic import READY_A, READY_B, READY_C, build_workspace

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "uat_workspace_517" / "scenario_b_live"
OWNER_ROLES = OWNER_DEMO_ROLES


def settings(folder: Path, *, synthetic: bool) -> WorkspaceConfig:
    return WorkspaceConfig(
        store_root=folder,
        runs_db=folder / "runs.db",
        clarifications_db=folder / "clarifications.db",
        review_db=folder / "review_workflow.db",
        provisioning_db=folder / "provisioning.db",
        checkpoint_url=f"sqlite:///{folder / 'checkpoints.db'}",
        audit_trail=folder / "audit-trail",
        label="SYNTHETIC TEST STATE — Issue 449" if synthetic else "Real-like Issue 449",
        synthetic=synthetic,
    )


def _auth() -> ServerAuthContext:
    return ServerAuthContext.from_accounts(
        [
            ("viewer", "viewer"),
            ("reviewer", "reviewer"),
            ("approver", "approver"),
            ("provisioner", "provisioning_authorizer"),
            ("owner", OWNER_ROLES),
        ]
    )


def _real_like(tmp_path: Path, name: str = "real-like") -> tuple[Path, WorkspaceConfig]:
    """A temporary non-synthetic workspace whose READY_C gate passes (no real store touched)."""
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
    return target, settings(target, synthetic=False)


def _synthetic(tmp_path: Path, name: str = "synthetic") -> tuple[Path, WorkspaceConfig]:
    target = tmp_path / name
    build_workspace(target, copy_live=False, live_root=FIXTURE)
    return target, settings(target, synthetic=True)


def _case(service: WorkspaceService, run_id: str):
    case = service.case(run_id)
    assert case is not None
    return case


def test_real_write_without_session_is_rejected_even_for_known_approver(tmp_path: Path) -> None:
    _target, config = _real_like(tmp_path)
    auth = _auth()
    store = WorkspaceSessionStore()
    service = WorkspaceService(config, auth_context=auth, session_store=store)
    case = _case(service, READY_C)
    with pytest.raises(WorkspaceSessionRequiredError):
        service.approve(
            run_id=READY_C,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="approver",
            actor_role="approver",
        )
    with pytest.raises(WorkspaceSessionRequiredError):
        service.reject(
            run_id=READY_C,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="owner",
            actor_role=OWNER_ROLES,
            reason="should not be recorded",
        )
    with pytest.raises(WorkspaceSessionRequiredError):
        service.confirm_provisioning(
            run_id=READY_C,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="provisioner",
            actor_role="provisioning_authorizer",
            destinations=["Jira"],
            confirmed=True,
        )
    # Authorization is checked before the request id is looked up, so any id proves the boundary.
    with pytest.raises(WorkspaceSessionRequiredError):
        service.answer_clarification(
            "clar-any", "should not be recorded", actor_id="reviewer", actor_role="reviewer"
        )
    assert service.decision_history(READY_C) == ()
    assert case.provisioning_confirmation is None


def test_real_write_without_trusted_context_fails_closed(tmp_path: Path) -> None:
    _target, config = _real_like(tmp_path)
    service = WorkspaceService(
        config, auth_context=ServerAuthContext(), session_store=WorkspaceSessionStore()
    )
    case = _case(service, READY_C)
    with pytest.raises(TrustedAuthContextError):
        service.approve(
            run_id=READY_C,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="approver",
            actor_role="approver",
        )
    assert service.decision_history(READY_C) == ()


def test_valid_session_authorizes_real_approval_and_records_only_public_proof(tmp_path: Path) -> None:
    _target, config = _real_like(tmp_path)
    auth = _auth()
    store = WorkspaceSessionStore()
    service = WorkspaceService(config, auth_context=auth, session_store=store)
    case = _case(service, READY_C)
    issued = store.issue("approver", auth)
    approved = service.approve(
        run_id=READY_C,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        actor_id="approver",
        session_token=issued.token,
    )
    decision = approved.decision
    assert decision is not None and decision.is_approval
    assert decision.actor_id == "approver"
    assert decision.actor_role == "approver"
    assert decision.auth_method == "session"
    assert decision.session_id == issued.principal.session_id
    assert decision.auth_source == auth.source
    # The bearer token is never stored or shown; only the public session id is recorded.
    assert issued.token not in repr(decision)
    assert issued.token.encode() not in (config.review_db).read_bytes()
    assert decision.session_id in (config.review_db).read_bytes().decode("latin-1")
    # Publication re-verifies the session-bound approval produced by the service.
    publication = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=False, auth_context=auth
    )
    assert publication.allowed, publication.reason


def test_forged_tampered_and_stolen_tokens_are_rejected(tmp_path: Path) -> None:
    _target, config = _real_like(tmp_path)
    auth = _auth()
    store = WorkspaceSessionStore()
    service = WorkspaceService(config, auth_context=auth, session_store=store)
    case = _case(service, READY_C)
    issued = store.issue("approver", auth)
    for bad in ("forged-token", issued.token + "x", issued.token[:-1]):
        with pytest.raises(WorkspaceSessionInvalidError):
            service.approve(
                run_id=READY_C,
                revision_number=case.revision_number,
                snapshot_digest=case.snapshot_digest,
                actor_id="approver",
                session_token=bad,
            )
    # A token issued by another server store is unknown here (single-process fail-closed).
    foreign = WorkspaceSessionStore().issue("approver", auth)
    with pytest.raises(WorkspaceSessionInvalidError):
        service.approve(
            run_id=READY_C,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="approver",
            session_token=foreign.token,
        )
    # A token stolen for one account cannot be replayed with a different actor identity.
    with pytest.raises(WorkspaceSessionIdentityMismatchError):
        service.approve(
            run_id=READY_C,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="owner",
            session_token=issued.token,
        )
    assert service.decision_history(READY_C) == ()


def test_expired_token_is_rejected(tmp_path: Path) -> None:
    _target, config = _real_like(tmp_path)
    auth = _auth()
    now = [1000.0]
    store = WorkspaceSessionStore(ttl_seconds=30, clock=lambda: now[0])
    service = WorkspaceService(config, auth_context=auth, session_store=store)
    case = _case(service, READY_C)
    issued = store.issue("approver", auth)
    assert store.active_count == 1
    now[0] += 31
    with pytest.raises(WorkspaceSessionExpiredError):
        service.approve(
            run_id=READY_C,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="approver",
            session_token=issued.token,
        )
    assert service.decision_history(READY_C) == ()
    assert store.active_count == 0


def test_role_claim_exceeding_the_session_is_rejected(tmp_path: Path) -> None:
    _target, config = _real_like(tmp_path)
    auth = _auth()
    store = WorkspaceSessionStore()
    service = WorkspaceService(config, auth_context=auth, session_store=store)
    case = _case(service, READY_C)
    viewer_token = store.issue("viewer", auth).token
    with pytest.raises(TrustedRoleClaimError):
        service.approve(
            run_id=READY_C,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="viewer",
            actor_role="approver",
            session_token=viewer_token,
        )
    with pytest.raises(WorkspacePermissionError):
        service.approve(
            run_id=READY_C,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="viewer",
            session_token=viewer_token,
        )
    reviewer_token = store.issue("reviewer", auth).token
    with pytest.raises(WorkspacePermissionError):
        service.confirm_provisioning(
            run_id=READY_C,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="reviewer",
            destinations=["Jira"],
            session_token=reviewer_token,
            confirmed=True,
        )
    assert service.decision_history(READY_C) == ()


def test_role_change_or_account_removal_invalidates_an_existing_session(tmp_path: Path) -> None:
    _target, config = _real_like(tmp_path)
    store = WorkspaceSessionStore()
    before = ServerAuthContext.from_accounts([("owner", OWNER_ROLES)], source="before")
    token = store.issue("owner", before).token
    downgraded = ServerAuthContext.from_accounts([("owner", "viewer")], source="after")
    service = WorkspaceService(config, auth_context=downgraded, session_store=store)
    case = _case(service, READY_C)
    with pytest.raises(WorkspaceSessionRoleChangedError):
        service.approve(
            run_id=READY_C,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="owner",
            session_token=token,
        )
    assert service.decision_history(READY_C) == ()
    # The invalidated token stays invalid even if the account later regains the role.
    restored = ServerAuthContext.from_accounts([("owner", OWNER_ROLES)], source="restored")
    with pytest.raises(WorkspaceSessionInvalidError):
        store.validate(token, restored)


def test_viewer_reviewer_approver_and_provisioner_are_separated_with_sessions(tmp_path: Path) -> None:
    _target, config = _synthetic(tmp_path)
    auth = _auth()
    store = WorkspaceSessionStore()
    service = WorkspaceService(config, auth_context=auth, session_store=store)

    def token(user: str) -> str:
        return store.issue(user, auth).token

    case_a = _case(service, READY_A)
    case_c = _case(service, READY_C)

    # Viewer: no approval, rejection, clarification answer or provisioning confirmation.
    for action in (
        lambda: service.approve(
            run_id=READY_A,
            revision_number=case_a.revision_number,
            snapshot_digest=case_a.snapshot_digest,
            actor_id="viewer",
            session_token=token("viewer"),
        ),
        lambda: service.reject(
            run_id=READY_A,
            revision_number=case_a.revision_number,
            snapshot_digest=case_a.snapshot_digest,
            actor_id="viewer",
            reason="no",
            session_token=token("viewer"),
        ),
        lambda: service.answer_clarification(
            "clar-any", "no", actor_id="viewer", session_token=token("viewer")
        ),
        lambda: service.confirm_provisioning(
            run_id=READY_A,
            revision_number=case_a.revision_number,
            snapshot_digest=case_a.snapshot_digest,
            actor_id="viewer",
            destinations=["Jira"],
            confirmed=True,
            session_token=token("viewer"),
        ),
    ):
        with pytest.raises(WorkspacePermissionError):
            action()

    # Reviewer: cannot approve or provision; can request changes.
    with pytest.raises(WorkspacePermissionError):
        service.approve(
            run_id=READY_A,
            revision_number=case_a.revision_number,
            snapshot_digest=case_a.snapshot_digest,
            actor_id="reviewer",
            session_token=token("reviewer"),
        )
    rejected = service.reject(
        run_id=READY_C,
        revision_number=case_c.revision_number,
        snapshot_digest=case_c.snapshot_digest,
        actor_id="reviewer",
        reason="reviewer return with session",
        session_token=token("reviewer"),
    )
    assert rejected.decision is not None and rejected.decision.actor_id == "reviewer"
    assert rejected.decision.actor_role == "reviewer"

    # Approver: can approve; cannot confirm provisioning without the separate role.
    approved = service.approve(
        run_id=READY_A,
        revision_number=case_a.revision_number,
        snapshot_digest=case_a.snapshot_digest,
        actor_id="approver",
        session_token=token("approver"),
    )
    assert approved.decision is not None and approved.decision.actor_id == "approver"
    with pytest.raises(WorkspacePermissionError):
        service.confirm_provisioning(
            run_id=READY_A,
            revision_number=case_a.revision_number,
            snapshot_digest=case_a.snapshot_digest,
            actor_id="approver",
            destinations=["Jira"],
            confirmed=True,
            session_token=token("approver"),
        )
    # Provisioning Authorizer: cannot approve, but can confirm the approved revision.
    with pytest.raises(WorkspacePermissionError):
        service.approve(
            run_id=READY_B,
            revision_number=5,
            snapshot_digest=_case(service, READY_B).snapshot_digest,
            actor_id="provisioner",
            session_token=token("provisioner"),
        )
    confirmed = service.confirm_provisioning(
        run_id=READY_A,
        revision_number=case_a.revision_number,
        snapshot_digest=case_a.snapshot_digest,
        actor_id="provisioner",
        destinations=["Jira"],
        confirmed=True,
        session_token=token("provisioner"),
    )
    confirmation = confirmed.provisioning_confirmation
    assert confirmation is not None and confirmation.reviewer == "provisioner"
    assert confirmation.auth_method == "session"
    assert confirmation.actor_role == "provisioning_authorizer"


def test_publication_rejects_forged_and_tampered_session_provenance(tmp_path: Path) -> None:
    _target, config = _real_like(tmp_path, "forged")
    auth = _auth()
    case = WorkspaceService(config, auth_context=auth).case(READY_C)
    assert case is not None
    assert not case.synthetic
    # A direct ledger row with a real Approver account and role but no session proof is refused.
    WorkspaceDecisionLedger(config.review_db).record(
        run_id=READY_C,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        decision="approve",
        actor_id="approver",
        actor_role="approver",
        status_label="Approved",
        status_reason="forged row without session",
        synthetic=False,
    )
    forged = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=False, auth_context=auth
    )
    assert not forged.allowed
    assert forged.code == PublicationCode.APPROVAL_SESSION_REQUIRED.value

    # A genuine session-bound approval is eligible; stripping or changing its session proof,
    # actor identity or role claim makes the handoff fail closed.
    _target2, config2 = _real_like(tmp_path, "tamper")
    store = WorkspaceSessionStore()
    service = WorkspaceService(config2, auth_context=auth, session_store=store)
    case2 = _case(service, READY_C)
    issued = store.issue("approver", auth)
    approved = service.approve(
        run_id=READY_C,
        revision_number=case2.revision_number,
        snapshot_digest=case2.snapshot_digest,
        actor_id="approver",
        session_token=issued.token,
    )
    assert approved.decision is not None
    decision_id = approved.decision.decision_id
    assert evaluate_workspace_publication(
        config2, run_id=READY_C, require_provisioning=False, auth_context=auth
    ).allowed
    with sqlite3.connect(config2.review_db) as db:
        db.execute(
            "UPDATE workspace_decisions SET session_id='' WHERE decision_id=?", (decision_id,)
        )
    stripped = evaluate_workspace_publication(
        config2, run_id=READY_C, require_provisioning=False, auth_context=auth
    )
    assert not stripped.allowed
    assert stripped.code == PublicationCode.APPROVAL_SESSION_REQUIRED.value
    with sqlite3.connect(config2.review_db) as db:
        db.execute(
            "UPDATE workspace_decisions SET session_id=?, actor_id='unknown-identity' "
            "WHERE decision_id=?",
            (issued.principal.session_id, decision_id),
        )
    unknown = evaluate_workspace_publication(
        config2, run_id=READY_C, require_provisioning=False, auth_context=auth
    )
    assert not unknown.allowed
    assert unknown.code == PublicationCode.TRUSTED_IDENTITY_REQUIRED.value


def test_publication_requires_trusted_session_bound_provisioning_confirmation(tmp_path: Path) -> None:
    _target, config = _real_like(tmp_path, "prov-forged")
    auth = _auth()
    store = WorkspaceSessionStore()
    service = WorkspaceService(config, auth_context=auth, session_store=store)
    case = _case(service, READY_C)
    approved = service.approve(
        run_id=READY_C,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        actor_id="approver",
        session_token=store.issue("approver", auth).token,
    )
    assert approved.is_approved
    # A raw provisioning row for a trusted real Provisioning Authorizer still lacks session proof.
    ProvisioningLedger(config.provisioning_db).confirm(
        run_id=READY_C,
        revision=case.snapshot_digest,
        reviewer="provisioner",
        destinations=["Jira"],
        actor_role="provisioning_authorizer",
    )
    forged = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=True, auth_context=auth
    )
    assert not forged.allowed
    assert forged.code == PublicationCode.PROVISIONING_TRUST_REQUIRED.value
    assert not forged.provisioning_trusted


def test_synthetic_explicit_test_fallback_is_marked_and_never_publication_authority(
    tmp_path: Path,
) -> None:
    _target, config = _synthetic(tmp_path, "synthetic-fallback")
    service = WorkspaceService(config)
    case = _case(service, READY_C)
    approved = service.approve(
        run_id=READY_C,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        actor_id="synthetic-uat",
        actor_role="approver",
    )
    assert approved.decision is not None
    assert approved.decision.auth_method == "explicit_test"
    assert approved.decision.session_id == ""
    publication = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=False
    )
    assert not publication.allowed
    assert publication.synthetic
    assert publication.code == PublicationCode.SYNTHETIC_NOT_ELIGIBLE.value
