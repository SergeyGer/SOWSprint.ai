"""Offline Workspace → shared publication-eligibility gate (Phase 5.16D).

The Workspace review ledger is the **single source of active human decisions**.  This module is the
handoff from that ledger into the deployment's shared publication policy
(:func:`sowsprint.policy.evaluate_publication`).  It does not call Jira, Notion, Film, a verifier, a
customer, or any network service and it never writes an external system.

What it enforces, in order:

1. the requested revision/digest is the current latest revision — a decision for an older digest never
   transfers to a changed document;
2. every Workspace approval-gate check passes (audit execution, document quality, acceptance, findings,
   clarifications, numbering);
3. the active decision is an **approval** recorded in ``workspace_decisions`` for the exact
   ``run_id``, 1-based revision number and snapshot digest;
4. the approval was recorded by an account holding the Approver role (Reviewer and Viewer cannot
   authorise publication);
5. a real publication cannot use a synthetic store, a synthetic revision, or a synthetic decision;
6. the audit trail is verified in full (every stored artifact hash) and a provenance record must match
   this run, revision, snapshot digest and audit id;
7. the shared ``evaluate_publication`` policy allows it;
8. external operations still need the **separate** provisioning confirmation for the same digest.

Legacy Chainlit approvals are deliberately not read as authority.  A legacy approval recorded in the
run store's ``decisions`` table is counted as ignored, and the only way to become eligible is a
Workspace approval.  :func:`legacy_chainlit_approval_blocked` lets the legacy UI refuse the action for
a Workspace-managed run instead of pretending it can authorise publication.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from enum import Enum
from typing import Any

from ..policy import Decision as PolicyDecision
from ..policy import PublicationMode, Snapshot, evaluate_publication
from ..review.scenario_b_audit_trail import load_audit_record
from .audit_binding import verify_audit_binding
from .auth_context import ServerAuthContext
from .config import WorkspaceConfig
from .decisions import WorkspaceDecision
from .roles import WorkspaceRole, parse_workspace_roles
from .service import WorkspaceCase, WorkspaceService
from .session_proof import is_session_auth_method, verify_session_proof

#: The audit-trail integrity detail is stable for tests and reports.
AUDIT_TRAIL_MATCH_FIELDS = ("audit_id", "snapshot_digest", "run_id", "revision_number", "calibration_sha256")


class PublicationCode(str, Enum):
    """Stable reasons the handoff refuses.  No external call is ever made."""

    ALLOWED = "allowed"
    NO_REVISION = "no_revision"
    STALE_REVISION = "stale_revision"
    NOT_LATEST = "not_latest_revision"
    GATE_BLOCKED = "approval_gate_blocked"
    APPROVAL_REQUIRED = "workspace_approval_required"
    STALE_APPROVAL = "workspace_approval_stale"
    CHANGES_REQUESTED = "changes_requested"
    SYNTHETIC_NOT_ELIGIBLE = "synthetic_not_eligible"
    APPROVER_ROLE_MISSING = "approver_role_missing"
    AUDIT_TRAIL_UNVERIFIED = "audit_trail_unverified"
    AUDIT_TRAIL_MISSING = "audit_trail_missing"
    POLICY_BLOCKED = "publication_policy_blocked"
    PROVISIONING_NOT_CONFIRMED = "provisioning_not_confirmed"
    STORE_UNREADABLE = "workspace_store_unreadable"
    TRUSTED_IDENTITY_REQUIRED = "trusted_identity_required"
    TRUSTED_ROLE_CLAIM_MISMATCH = "trusted_role_claim_mismatch"
    APPROVAL_SESSION_REQUIRED = "approval_session_required"
    PROVISIONING_TRUST_REQUIRED = "provisioning_trust_required"
    APPROVAL_SESSION_PROOF_INVALID = "approval_session_proof_invalid"
    PROVISIONING_SESSION_PROOF_INVALID = "provisioning_session_proof_invalid"


@dataclass(frozen=True)
class AuditTrailVerification:
    """Result of the mandatory whole-store and matching-entry verification."""

    ok: bool
    checked_files: int
    records: int
    errors: tuple[str, ...] = ()
    entry_id: str = ""
    sequence: int | None = None
    calibration_sha256: str = ""
    matched: bool = False
    detail: str = ""

    @property
    def code(self) -> str:
        return PublicationCode.AUDIT_TRAIL_UNVERIFIED.value if not self.ok else PublicationCode.ALLOWED.value


@dataclass(frozen=True)
class WorkspacePublicationDecision:
    """The offline handoff decision.  ``allowed`` is eligibility, never an external write."""

    allowed: bool
    eligible: bool
    code: str
    reason: str
    reasons: tuple[str, ...]
    run_id: str
    revision_number: int | None
    snapshot_digest: str
    audit_id: str
    approval_eligible: bool
    gate_ok: bool
    latest: bool
    synthetic: bool
    approval_decision_id: int | None
    approval_actor: str
    approval_roles: tuple[str, ...]
    legacy_approvals_ignored: int
    audit_trail: AuditTrailVerification | None
    provisioning_required: bool
    provisioning_confirmed: bool
    provisioning_actor: str
    policy_allowed: bool
    policy_code: str
    policy_reason: str
    requested_revision_number: int | None
    requested_snapshot_digest: str
    #: Issue #449: whether an existing provisioning confirmation carries a valid trusted
    #: server-side identity/session proof.  True when there is no confirmation to doubt.
    provisioning_trusted: bool = True
    provisioning_roles: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "eligible": self.eligible,
            "code": self.code,
            "reason": self.reason,
            "reasons": list(self.reasons),
            "run_id": self.run_id,
            "revision_number": self.revision_number,
            "snapshot_digest": self.snapshot_digest,
            "audit_id": self.audit_id,
            "approval_eligible": self.approval_eligible,
            "gate_ok": self.gate_ok,
            "latest": self.latest,
            "synthetic": self.synthetic,
            "approval_decision_id": self.approval_decision_id,
            "approval_actor": self.approval_actor,
            "approval_roles": list(self.approval_roles),
            "legacy_approvals_ignored": self.legacy_approvals_ignored,
            "audit_trail": (
                {
                    "ok": self.audit_trail.ok,
                    "matched": self.audit_trail.matched,
                    "entry_id": self.audit_trail.entry_id,
                    "checked_files": self.audit_trail.checked_files,
                    "records": self.audit_trail.records,
                    "errors": list(self.audit_trail.errors),
                }
                if self.audit_trail
                else None
            ),
            "provisioning_required": self.provisioning_required,
            "provisioning_confirmed": self.provisioning_confirmed,
            "provisioning_actor": self.provisioning_actor,
            "policy_allowed": self.policy_allowed,
            "policy_code": self.policy_code,
            "policy_reason": self.policy_reason,
            "requested_revision_number": self.requested_revision_number,
            "requested_snapshot_digest": self.requested_snapshot_digest,
            "provisioning_trusted": self.provisioning_trusted,
            "provisioning_roles": list(self.provisioning_roles),
        }


def _decision_roles(decision: WorkspaceDecision | None) -> frozenset[WorkspaceRole]:
    return parse_workspace_roles(decision.actor_role if decision else "")


def _legacy_approvals(config: WorkspaceConfig, run_id: str, snapshot_digest: str) -> int:
    """Count legacy Chainlit/run-store approvals for this digest.  They are never authority."""
    path = config.runs_db
    try:
        with sqlite3.connect(f"file:{path!s}?mode=ro", uri=True) as connection:
            tables = {
                str(row[0])
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                ).fetchall()
            }
            if "decisions" not in tables:
                return 0
            columns = {
                str(row[1]) for row in connection.execute("PRAGMA table_info(decisions)").fetchall()
            }
            if not {"run_id", "snapshot_hash", "decision"} <= columns:
                return 0
            row = connection.execute(
                "SELECT COUNT(*) FROM decisions WHERE run_id = ? AND snapshot_hash = ? "
                "AND lower(decision) = 'approve'",
                (run_id, snapshot_digest),
            ).fetchone()
            return int(row[0]) if row else 0
    except sqlite3.Error:
        # A missing legacy table is not an approval.  An unreadable one is also never one.
        return 0


def _audit_trail_verification(
    config: WorkspaceConfig,
    *,
    run_id: str,
    revision_number: int,
    snapshot_digest: str,
    audit_id: str,
    audit_report: dict[str, Any] | None = None,
) -> AuditTrailVerification:
    """Verify the explicit primary/diagnostic binding and the whole audit trail.

    Phase 5.17B P0.2/P0.3: the primary entry is resolved from the explicit binding, never by
    ``matches[-1]``; the same verification also checks both diagnostic entries and every
    stored artifact hash.
    """
    binding = verify_audit_binding(
        audit_report,
        audit_root=config.audit_trail,
        expected_audit_id=audit_id,
        expected_snapshot_digest=snapshot_digest,
        expected_revision_number=revision_number,
    )
    calibration_sha256 = ""
    if binding.primary_entry_id:
        try:
            record = load_audit_record(config.audit_trail, binding.primary_entry_id)
            calibration_sha256 = str(record.get("calibration_sha256") or "")
        except Exception:
            calibration_sha256 = ""
    if not binding.ok:
        return AuditTrailVerification(
            ok=False,
            checked_files=binding.trail_checked_files,
            records=binding.trail_records,
            errors=binding.errors,
            entry_id=binding.primary_entry_id,
            sequence=binding.primary_sequence,
            calibration_sha256=calibration_sha256,
            matched=bool(binding.primary_entry_id),
            detail=binding.detail,
        )
    return AuditTrailVerification(
        ok=True,
        checked_files=binding.trail_checked_files,
        records=binding.trail_records,
        errors=(),
        entry_id=binding.primary_entry_id,
        sequence=binding.primary_sequence,
        calibration_sha256=calibration_sha256,
        matched=True,
        detail=(
            f"audit trail explicit binding {binding.audit_group_id} verified: primary entry "
            f"{binding.primary_entry_id}, two diagnostic entries, "
            f"{binding.trail_checked_files} artifact hashes checked"
        ),
    )


def _policy_decision(
    case: WorkspaceCase,
    *,
    approval_ok: bool,
    audit_passed: bool,
    gate_ok: bool,
) -> PolicyDecision:
    snapshot = Snapshot(
        digest=case.snapshot_digest,
        short=case.snapshot_digest[:12],
        version=case.revision_number,
        audit_id=case.revision.audit_id,
        plan_hash="",
        destinations=(),
    )
    return evaluate_publication(
        mode=PublicationMode.LIVE,
        audit_passed=audit_passed,
        audit_degraded=case.state.audit_execution_upper != "PASS",
        approved=approval_ok,
        approved_snapshot=case.snapshot_digest,
        current_snapshot=snapshot,
        completed=False,
        verification_complete=True,
        verification_contradicted=0,
        review_outstanding=0 if gate_ok else 1,
    )


def evaluate_workspace_publication(
    config: WorkspaceConfig,
    *,
    run_id: str,
    revision_number: int | None = None,
    snapshot_digest: str | None = None,
    require_provisioning: bool = True,
    auth_context: ServerAuthContext | None = None,
) -> WorkspacePublicationDecision:
    """Evaluate publication eligibility from the Workspace decision ledger (offline).

    ``allowed`` answers "may this exact revision be handed to a real publication operation?".
    Provisioning is a separate axis: when ``require_provisioning`` is true a confirmed
    provisioning record for the same digest is also required.  No external system is called.

    Phase 5.17F: for a real (non-synthetic) contour the active approval identity is re-bound to
    the trusted server-side account store.  An approval row alone is not sufficient evidence of an
    authenticated Approver.  Pass an explicit ``auth_context`` only from server wiring/tests; the
    default resolves ``SOWSPRINT_AUTH_USERS`` through the process settings.
    """
    reasons: list[str] = []
    code = PublicationCode.ALLOWED.value
    requested_revision = revision_number
    requested_digest = snapshot_digest or ""
    service = WorkspaceService(config)
    try:
        case = service.case(run_id)
    except Exception as exc:
        return WorkspacePublicationDecision(
            allowed=False,
            eligible=False,
            code=PublicationCode.STORE_UNREADABLE.value,
            reason=f"the Workspace store could not be read ({type(exc).__name__})",
            reasons=(f"the Workspace store could not be read ({type(exc).__name__})",),
            run_id=run_id,
            revision_number=None,
            snapshot_digest="",
            audit_id="",
            approval_eligible=False,
            gate_ok=False,
            latest=False,
            synthetic=bool(config.synthetic),
            approval_decision_id=None,
            approval_actor="",
            approval_roles=(),
            legacy_approvals_ignored=0,
            audit_trail=None,
            provisioning_required=require_provisioning,
            provisioning_confirmed=False,
            provisioning_actor="",
            policy_allowed=False,
            policy_code="",
            policy_reason="",
            requested_revision_number=requested_revision,
            requested_snapshot_digest=requested_digest,
        )
    if case is None:
        return WorkspacePublicationDecision(
            allowed=False,
            eligible=False,
            code=PublicationCode.NO_REVISION.value,
            reason=f"run {run_id!r} has no saved revision in the Workspace store",
            reasons=(f"run {run_id!r} has no saved revision in the Workspace store",),
            run_id=run_id,
            revision_number=None,
            snapshot_digest="",
            audit_id="",
            approval_eligible=False,
            gate_ok=False,
            latest=False,
            synthetic=bool(config.synthetic),
            approval_decision_id=None,
            approval_actor="",
            approval_roles=(),
            legacy_approvals_ignored=0,
            audit_trail=None,
            provisioning_required=require_provisioning,
            provisioning_confirmed=False,
            provisioning_actor="",
            policy_allowed=False,
            policy_code="",
            policy_reason="",
            requested_revision_number=requested_revision,
            requested_snapshot_digest=requested_digest,
        )

    latest = case.latest
    gate_ok = case.gate.allowed
    decision = case.decision
    synthetic = bool(
        config.synthetic
        or config.marker
        or case.synthetic
        or case.revision.synthetic
        or (decision is not None and decision.synthetic)
    )
    legacy_ignored = _legacy_approvals(config, run_id, case.snapshot_digest)

    # 1. The request must describe the current revision and exact digest.
    request_ok = True
    if requested_revision is not None and int(requested_revision) != case.revision_number:
        request_ok = False
        if code == PublicationCode.ALLOWED.value:
            code = PublicationCode.STALE_REVISION.value
        reasons.append(
            f"requested Revision {requested_revision} is not the current "
            f"{case.revision_label}; decisions apply only to the latest revision"
        )
    if requested_digest and requested_digest != case.snapshot_digest:
        request_ok = False
        if code == PublicationCode.ALLOWED.value:
            code = PublicationCode.STALE_REVISION.value
        reasons.append(
            "the requested snapshot digest does not match the current document; an approval for a "
            "stale digest cannot be used"
        )
    if not latest:
        reasons.append("the revision is superseded by a newer revision")
    if service.decisions.decisions_for_digest(run_id, case.snapshot_digest) != () and decision is None:
        reasons.append("a decision exists but is not active for the current digest")

    # 2. The Workspace approval gate itself.
    if not gate_ok:
        reasons.append("the approval gate is blocked: " + case.gate.reason)

    # 3. The single source of active decisions: the Workspace ledger.
    approval_ok = False
    if decision is None:
        stale = [item for item in case.stale_decisions if item.is_approval]
        if stale and not reasons:
            code = PublicationCode.STALE_APPROVAL.value
        else:
            code = PublicationCode.APPROVAL_REQUIRED.value
        reasons.append(
            "no active Workspace approval exists for this exact snapshot digest"
            + (" (an approval exists only for an earlier revision/digest)" if stale else "")
        )
    elif decision.decision == "reject":
        code = PublicationCode.CHANGES_REQUESTED.value
        reasons.append("the active Workspace decision requests changes; the revision is not approved")
    elif decision.decision == "approve":
        if decision.revision_number != case.revision_number:
            code = PublicationCode.STALE_REVISION.value
            reasons.append("the recorded approval is bound to a different revision number")
        elif decision.snapshot_digest != case.snapshot_digest:
            code = PublicationCode.STALE_REVISION.value
            reasons.append("the recorded approval is bound to a different snapshot digest")
        else:
            approval_ok = True

    # 4. Explicit role evidence on the approval record.
    approval_roles = _decision_roles(decision)
    if approval_ok and WorkspaceRole.APPROVER not in approval_roles:
        approval_ok = False
        if code == PublicationCode.ALLOWED.value:
            code = PublicationCode.APPROVER_ROLE_MISSING.value
        reasons.append(
            "the approval was not recorded by an account holding the Approver role"
        )

    # 4b. Re-bind a real approval to the trusted server-side identity context.  This rejects a
    # ledger row forged with an approver claim for an identity that is unknown or not an Approver.
    if approval_ok and not synthetic:
        trusted_context = auth_context or ServerAuthContext.from_settings()
        trusted_roles_text = (
            trusted_context.roles_for(decision.actor_id) if decision is not None else None
        )
        if trusted_roles_text is None:
            approval_ok = False
            if code == PublicationCode.ALLOWED.value:
                code = PublicationCode.TRUSTED_IDENTITY_REQUIRED.value
            reasons.append(
                "the approval actor is not present in the trusted server-side authentication "
                "context, or that context is unavailable; a recorded role string alone cannot "
                "authorise publication"
                + (f" ({trusted_context.error})" if trusted_context.error else "")
            )
        else:
            trusted_roles = parse_workspace_roles(trusted_roles_text)
            claimed_roles = parse_workspace_roles(decision.actor_role if decision else "")
            if claimed_roles - trusted_roles:
                approval_ok = False
                if code == PublicationCode.ALLOWED.value:
                    code = PublicationCode.TRUSTED_ROLE_CLAIM_MISMATCH.value
                reasons.append(
                    "the approval's recorded role claim exceeds the roles held by the trusted "
                    "server-side account"
                )
            elif WorkspaceRole.APPROVER not in trusted_roles:
                approval_ok = False
                if code == PublicationCode.ALLOWED.value:
                    code = PublicationCode.APPROVER_ROLE_MISSING.value
                reasons.append(
                    "the approval actor's trusted server-side account does not hold the Approver role"
                )

    # 4c. Issue #449: a real approval must have been written by the service through a live,
    # server-issued session.  A row created directly in the ledger (or by the old explicit test
    # fallback) has no session proof and cannot authorise publication, even for a real Approver.
    if approval_ok and not synthetic:
        if not is_session_auth_method(decision.auth_method) or not (
            decision.session_id or ""
        ).strip():
            approval_ok = False
            if code == PublicationCode.ALLOWED.value:
                code = PublicationCode.APPROVAL_SESSION_REQUIRED.value
            reasons.append(
                "the approval has no server-issued session binding; it was not recorded through "
                "an authenticated Workspace session"
            )
        elif not verify_session_proof(
            decision.session_proof,
            action=decision.decision,
            run_id=run_id,
            revision_number=decision.revision_number,
            snapshot_digest=decision.snapshot_digest,
            actor_id=decision.actor_id,
            actor_role=decision.actor_role,
            session_id=decision.session_id,
            auth_source=decision.auth_source,
        ):
            # F-4: a fabricated auth_method/session_id pair has no valid server-side proof.
            approval_ok = False
            if code == PublicationCode.ALLOWED.value:
                code = PublicationCode.APPROVAL_SESSION_PROOF_INVALID.value
            reasons.append(
                "the approval's session proof is missing, invalid, expired, or bound to different "
                "run/revision/digest/actor/role/session values; the row cannot authorise publication"
            )

    # 5. Real publication cannot use synthetic state, even if every other field says approved.
    if synthetic:
        approval_ok = False
        if code == PublicationCode.ALLOWED.value:
            code = PublicationCode.SYNTHETIC_NOT_ELIGIBLE.value
        reasons.append(
            "SYNTHETIC TEST STATE cannot satisfy the real publication gate: the store, revision or "
            "decision is marked synthetic"
        )

    # 6. Mandatory audit-trail integrity verification.
    trail = _audit_trail_verification(
        config,
        run_id=run_id,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        audit_id=case.revision.audit_id,
        audit_report=case.revision.audit_report,
    )
    audit_ok = trail.ok
    if not audit_ok:
        if code == PublicationCode.ALLOWED.value:
            code = (
                PublicationCode.AUDIT_TRAIL_MISSING.value
                if not trail.matched
                else PublicationCode.AUDIT_TRAIL_UNVERIFIED.value
            )
        reasons.append("mandatory audit-trail integrity verification failed: " + trail.detail)

    # 7. Shared publication policy handoff.  The Workspace handoff only allows a live policy
    # evaluation when the approval is genuinely usable; the policy is the final shared layer.
    gate_policy_input = gate_ok and approval_ok and audit_ok and not synthetic
    audit_passed = case.state.document_quality_upper == "PASS"
    policy = _policy_decision(
        case,
        approval_ok=gate_policy_input,
        audit_passed=audit_passed,
        gate_ok=gate_ok,
    )
    if not policy.allowed:
        approval_ok = False
        if code == PublicationCode.ALLOWED.value:
            code = PublicationCode.POLICY_BLOCKED.value
        reasons.append(
            "the shared publication policy refused: "
            + (policy.reason or (policy.code.value if policy.code else "blocked"))
        )

    # 8. Separate provisioning confirmation, bound to the same digest.  Issue #449: a real
    # confirmation is re-bound to the trusted server-side account store and must carry the
    # separate Provisioning Authorizer role and a session proof.
    confirmation = case.provisioning_confirmation
    provisioning_confirmed = confirmation is not None
    provisioning_trusted = True
    provisioning_roles: tuple[str, ...] = ()
    if require_provisioning and not provisioning_confirmed:
        if code == PublicationCode.ALLOWED.value:
            code = PublicationCode.PROVISIONING_NOT_CONFIRMED.value
        reasons.append(
            "provisioning is separate and has not been explicitly confirmed for this exact snapshot digest"
        )
    if confirmation is not None and not synthetic:
        provisioning_roles = tuple(
            role.value
            for role in sorted(
                parse_workspace_roles(confirmation.actor_role), key=lambda role: role.value
            )
        )
        trusted_provisioning_context = auth_context or ServerAuthContext.from_settings()
        trusted_provisioner_roles = trusted_provisioning_context.roles_for(confirmation.reviewer)
        if trusted_provisioner_roles is None:
            provisioning_trusted = False
            if code == PublicationCode.ALLOWED.value:
                code = PublicationCode.PROVISIONING_TRUST_REQUIRED.value
            reasons.append(
                "the provisioning confirmer is not present in the trusted server-side account "
                "store, or that context is unavailable"
            )
        else:
            trusted_roles = parse_workspace_roles(trusted_provisioner_roles)
            claimed_roles = parse_workspace_roles(confirmation.actor_role)
            if claimed_roles - trusted_roles:
                provisioning_trusted = False
                if code == PublicationCode.ALLOWED.value:
                    code = PublicationCode.PROVISIONING_TRUST_REQUIRED.value
                reasons.append(
                    "the provisioning role claim exceeds the roles held by the trusted "
                    "server-side account"
                )
            elif WorkspaceRole.PROVISIONING_AUTHORIZER not in trusted_roles:
                provisioning_trusted = False
                if code == PublicationCode.ALLOWED.value:
                    code = PublicationCode.PROVISIONING_TRUST_REQUIRED.value
                reasons.append(
                    "the provisioning confirmer's trusted server-side account does not hold the "
                    "Provisioning Authorizer role"
                )
            elif not is_session_auth_method(confirmation.auth_method) or not (
                confirmation.session_id or ""
            ).strip():
                provisioning_trusted = False
                if code == PublicationCode.ALLOWED.value:
                    code = PublicationCode.PROVISIONING_TRUST_REQUIRED.value
                reasons.append(
                    "the provisioning confirmation has no trusted session binding; a raw "
                    "ledger row cannot authorise publication"
                )
            elif not verify_session_proof(
                confirmation.session_proof,
                action="confirm_provisioning",
                run_id=run_id,
                snapshot_digest=confirmation.revision,
                actor_id=confirmation.reviewer,
                actor_role=confirmation.actor_role,
                session_id=confirmation.session_id,
                auth_source=confirmation.auth_source,
                destinations=confirmation.destinations,
            ):
                provisioning_trusted = False
                if code == PublicationCode.ALLOWED.value:
                    code = PublicationCode.PROVISIONING_SESSION_PROOF_INVALID.value
                reasons.append(
                    "the provisioning confirmation's session proof is missing, invalid, expired, "
                    "or bound to different run/revision/digest/actor/role/session values; the row "
                    "cannot authorise publication"
                )

    approval_eligible = bool(
        request_ok
        and gate_ok
        and approval_ok
        and audit_ok
        and not synthetic
        and policy.allowed
    )
    allowed = bool(
        approval_eligible
        and (not require_provisioning or provisioning_confirmed)
        and provisioning_trusted
    )
    if allowed:
        code = PublicationCode.ALLOWED.value
        reasons = []
    elif code == PublicationCode.ALLOWED.value:
        code = PublicationCode.APPROVAL_REQUIRED.value
    reason = (
        "Eligible for a separately authorised publication operation (no external call is made here)."
        if allowed
        else "; ".join(dict.fromkeys(reasons)) or "not eligible"
    )
    return WorkspacePublicationDecision(
        allowed=allowed,
        eligible=approval_eligible,
        code=code,
        reason=reason,
        reasons=tuple(dict.fromkeys(reasons)),
        run_id=run_id,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        audit_id=case.revision.audit_id,
        approval_eligible=approval_eligible,
        gate_ok=gate_ok,
        latest=latest,
        synthetic=synthetic,
        approval_decision_id=decision.decision_id if decision else None,
        approval_actor=decision.actor_id if decision else "",
        approval_roles=tuple(
            role.value for role in sorted(approval_roles, key=lambda role: role.value)
        ),
        legacy_approvals_ignored=legacy_ignored,
        audit_trail=trail,
        provisioning_required=require_provisioning,
        provisioning_confirmed=provisioning_confirmed,
        provisioning_actor=confirmation.reviewer if confirmation else "",
        policy_allowed=bool(policy.allowed),
        policy_code=policy.code.value if policy.code else "",
        policy_reason=policy.reason,
        requested_revision_number=requested_revision,
        requested_snapshot_digest=requested_digest,
        provisioning_trusted=provisioning_trusted,
        provisioning_roles=provisioning_roles,
    )


def legacy_chainlit_approval_blocked(config: WorkspaceConfig, run_id: str) -> tuple[bool, str]:
    """Whether the legacy Chainlit approval path must refuse this run.

    A run with any saved revision in the configured Workspace contour is Workspace-managed.  Its
    publication authority is the Workspace decision ledger; the legacy "Approve & provision" path is
    not allowed to bypass it.  Read-only: a missing store simply does not claim the run.
    """
    if not run_id:
        return False, ""
    try:
        latest = WorkspaceService(config).reader.latest_revision(run_id)
    except Exception:
        return False, ""
    if latest is None:
        return False, ""
    return True, (
        f"Run {run_id!r} is managed by the Workspace review contour ({latest.revision_label}). "
        "The legacy Chainlit approval path cannot authorise publication; record the decision in "
        "the Workspace review & approval screen. No external system was called."
    )


__all__ = [
    "AUDIT_TRAIL_MATCH_FIELDS",
    "AuditTrailVerification",
    "PublicationCode",
    "WorkspacePublicationDecision",
    "evaluate_workspace_publication",
    "legacy_chainlit_approval_blocked",
]
