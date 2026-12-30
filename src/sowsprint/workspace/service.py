"""Workspace review/approval service (Phase 5.15C).

This is the single application-level entry point the Streamlit screens use.  It joins the read-only
Scenario B revision/clarification/audit-trail stores with the separate approve/reject and provisioning
ledgers, evaluates the approval gate, and enforces identity, digest binding, invalidation and the
provisioning separation on the server side — buttons in the UI are only a convenience.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..provisioning import (
    ProvisioningConfirmation,
    ProvisioningConfirmationConflictError,
    ProvisioningLedger,
    read_provisioning_history,
)
from ..review.clarification_workflow import ClarificationRequest, ClarificationStore
from .audit_binding import (
    AuditBindingVerification,
    diagnostic_execution_detail,
    diagnostic_quality_detail,
    verify_audit_binding,
)
from .auth_context import (
    ServerAuthContext,
    TrustedAuthContextError,
    TrustedRoleClaimError,
)
from .auth_session import (
    WorkspaceSessionIdentityMismatchError,
    WorkspaceSessionRequiredError,
    WorkspaceSessionStore,
    default_session_store,
)
from .config import WorkspaceConfig, get_workspace_config
from .decisions import (
    ApprovalBlockedError,
    ProvisioningConfirmationRequiredError,
    StaleDigestError,
    UnauthenticatedDecisionError,
    WorkspaceDecision,
    WorkspaceDecisionError,
    WorkspaceDecisionLedger,
    read_provisioning_confirmation,
)
from .roles import WorkspacePermission, WorkspaceRole, ensure_permission, parse_workspace_roles
from .session_proof import (
    is_session_auth_method,
    sign_session_proof,
    verify_session_proof,
)
from .status import (
    APPROVED,
    AWAITING_PROVISIONING_CONFIRMATION,
    CHANGES_REQUESTED,
    BackendState,
    GateResult,
    business_status,
    evaluate_gate,
    final_status_reason,
    provisioning_status,
)
from .store import RevisionRecord, RunSummary, WorkspaceReader

PROVISIONING_DESTINATIONS = ("Jira", "Notion")


@dataclass(frozen=True)
class WorkspaceCase:
    """Everything a screen needs to show one revision and whether it may be acted on."""

    revision: RevisionRecord
    state: BackendState
    gate: GateResult
    business_status: str
    provisioning_status: str
    status_reason: str
    decision: WorkspaceDecision | None
    stale_decisions: tuple[WorkspaceDecision, ...]
    open_clarifications: tuple[dict, ...]
    clarifications_error: str
    audit_trail_entry: dict | None
    audit_trail_detail: str
    provisioning_confirmation: ProvisioningConfirmation | None
    synthetic: bool
    audit_binding: AuditBindingVerification | None = None
    #: Store locations for read-only context helpers (for example consolidated export loading).
    #: Never used to authorise a write; roles are resolved separately from the trusted auth store.
    store_config: WorkspaceConfig | None = None

    @property
    def run_id(self) -> str:
        return self.revision.run_id

    @property
    def revision_number(self) -> int:
        return self.revision.number

    @property
    def revision_label(self) -> str:
        return self.revision.revision_label

    @property
    def snapshot_digest(self) -> str:
        return self.revision.snapshot_digest

    @property
    def latest(self) -> bool:
        return self.revision.is_latest

    @property
    def is_approved(self) -> bool:
        return self.decision is not None and self.decision.decision == "approve"

    @property
    def decision_required(self) -> bool:
        return self.latest and self.decision is None

    @property
    def approvable(self) -> bool:
        return self.decision_required and self.gate.allowed

    @property
    def can_reject(self) -> bool:
        return self.decision_required

    @property
    def stale_approvals(self) -> tuple[WorkspaceDecision, ...]:
        return tuple(decision for decision in self.stale_decisions if decision.is_approval)

    @property
    def primary_audit_result(self) -> dict | None:
        binding = self.audit_binding
        return binding.primary.as_dict() if binding and binding.primary else None

    @property
    def diagnostic_audit_results(self) -> tuple[dict, ...]:
        binding = self.audit_binding
        return tuple(item.as_dict() for item in (binding.diagnostics if binding else ()))

    @property
    def audit_summary(self) -> dict:
        binding = self.audit_binding
        return binding.as_dict() if binding else {"ok": False, "errors": ["binding unavailable"]}


@dataclass(frozen=True)
class _AuthorizedWrite:
    """Authoritative principal data resolved by :meth:`WorkspaceService._authorize_write`."""

    actor: str
    role: str
    auth_method: str
    session_id: str = ""
    auth_source: str = ""
    session_issued_at: float = 0.0
    session_expires_at: float = 0.0


class WorkspaceService:
    """Server-side review/approval rules over the configured isolated Scenario B stores."""

    def __init__(
        self,
        config: WorkspaceConfig | None = None,
        *,
        auth_context: ServerAuthContext | None = None,
        session_store: WorkspaceSessionStore | None = None,
    ) -> None:
        self.config = config or get_workspace_config()
        self.reader = WorkspaceReader(self.config)
        self.decisions = WorkspaceDecisionLedger(self.config.review_db)
        self._provided_auth_context = auth_context
        self._provided_session_store = session_store

    # -- trusted identity -----------------------------------------------------------------
    def auth_context(self) -> ServerAuthContext:
        """The trusted server-side identity context used for every write action."""
        if self._provided_auth_context is not None:
            return self._provided_auth_context
        return ServerAuthContext.from_settings()

    def session_store(self) -> WorkspaceSessionStore:
        """The server-side session store that validates presented principal tokens."""
        if self._provided_session_store is not None:
            return self._provided_session_store
        return default_session_store()

    def _synthetic_contour(self) -> bool:
        return bool(self.config.synthetic or self.config.marker)

    def _authorize_write(
        self,
        actor_id: str,
        actor_role: str,
        permission: WorkspacePermission,
        *,
        action: str,
        session_token: str | None = None,
    ) -> _AuthorizedWrite:
        """Authorize a write from a trusted session principal, failing closed.

        Issue #449: the primary path is a server-issued session token presented by the UI.  The
        token is validated against the trusted server-side account store; the recorded actor and
        role come from that session, never from the caller's strings.  A real (non-synthetic)
        contour has **no** fallback: a username/role pair without a live session is refused.

        The historical explicit test-role fallback remains only for synthetic fixtures, so the
        independent synthetic product tests keep working.  When a trusted account store is
        configured for a synthetic contour the caller's claim is still checked against it.
        """
        context = self.auth_context()
        token = (session_token or "").strip()
        if token:
            principal = self.session_store().validate(token, context)
            supplied = (actor_id or "").strip()
            if supplied and supplied != principal.username:
                raise WorkspaceSessionIdentityMismatchError(
                    f"The presented Workspace session belongs to {principal.username!r}, not "
                    f"{supplied!r}. The session principal is authoritative; no action was recorded."
                )
            claimed = parse_workspace_roles(actor_role)
            trusted = parse_workspace_roles(principal.roles)
            forged = claimed - trusted
            if forged:
                raise TrustedRoleClaimError(
                    f"The role claim for {principal.username!r} includes "
                    + ", ".join(sorted(role.value for role in forged))
                    + " which the server-side account does not hold. The trusted roles are: "
                    + (", ".join(sorted(role.value for role in trusted)) or "none")
                    + ". No action was recorded."
                )
            ensure_permission(principal.roles, permission, action=action)
            return _AuthorizedWrite(
                actor=principal.username,
                role=principal.roles,
                auth_method="session",
                session_id=principal.session_id,
                auth_source=principal.auth_source,
                session_issued_at=principal.issued_at,
                session_expires_at=principal.expires_at,
            )
        if not self._synthetic_contour():
            if not context.configured or context.error:
                raise TrustedAuthContextError(
                    f"A trusted server-side authentication context is required to {action} in a "
                    "real Workspace contour, but the configured account store is unavailable. No "
                    "decision was recorded."
                )
            raise WorkspaceSessionRequiredError(
                f"A server-issued Workspace session is required to {action} in a real Workspace "
                "contour. Sign in through the Workspace UI; a username or role string alone is not "
                "accepted. No decision was recorded."
            )
        # Documented synthetic-fixture fallback (test/diagnostic only).
        actor = self._require_actor(actor_id)
        if context.configured:
            trusted_roles = context.roles_for(actor)
            if trusted_roles is None:
                raise UnauthenticatedDecisionError(
                    f"Signed-in identity {actor!r} is not present in the trusted server-side account "
                    "store"
                    + (f" ({context.error})" if context.error else "")
                    + ". No decision was recorded."
                )
            claimed = parse_workspace_roles(actor_role)
            trusted = parse_workspace_roles(trusted_roles)
            forged = claimed - trusted
            if forged:
                raise TrustedRoleClaimError(
                    f"The role claim for {actor!r} includes "
                    + ", ".join(sorted(role.value for role in forged))
                    + " which the server-side account does not hold. The trusted roles are: "
                    + (", ".join(sorted(role.value for role in trusted)) or "none")
                    + ". No decision was recorded."
                )
            ensure_permission(trusted_roles, permission, action=action)
            return _AuthorizedWrite(
                actor=actor,
                role=trusted_roles,
                auth_method="explicit_test",
                auth_source=context.source,
            )
        ensure_permission(actor_role, permission, action=action)
        return _AuthorizedWrite(actor=actor, role=(actor_role or "").strip(), auth_method="explicit_test")

    def _session_action_proof(
        self,
        authorized: _AuthorizedWrite,
        *,
        action: str,
        run_id: str,
        revision_number: int | None,
        snapshot_digest: str,
        destinations: tuple[str, ...] = (),
    ) -> str:
        """Create the server-verifiable proof for a session-authorised ledger row (F-4)."""
        if authorized.auth_method != "session":
            return ""
        return sign_session_proof(
            action=action,
            run_id=run_id,
            revision_number=revision_number,
            snapshot_digest=snapshot_digest,
            actor_id=authorized.actor,
            actor_role=authorized.role,
            session_id=authorized.session_id,
            auth_source=authorized.auth_source,
            issued_at=authorized.session_issued_at,
            expires_at=authorized.session_expires_at,
            destinations=destinations,
        )

    def _approval_is_trusted(self, decision: WorkspaceDecision) -> bool:
        """Whether an existing approval has a live, trusted, server-verifiable session proof.

        Used only to decide whether a new session-bound decision may supersede an old row (F-3) and
        to report which rows publication can trust.  It mirrors the publication checks: signed
        proof, current trusted account, Approver role, claimed roles within trust, unexpired proof.
        """
        if not is_session_auth_method(decision.auth_method) or not (
            decision.session_id or ""
        ).strip():
            return False
        if not verify_session_proof(
            decision.session_proof,
            action=decision.decision,
            run_id=decision.run_id,
            revision_number=decision.revision_number,
            snapshot_digest=decision.snapshot_digest,
            actor_id=decision.actor_id,
            actor_role=decision.actor_role,
            session_id=decision.session_id,
            auth_source=decision.auth_source,
        ):
            return False
        context = self.auth_context()
        trusted_roles_text = context.roles_for(decision.actor_id)
        if trusted_roles_text is None:
            return False
        trusted_roles = parse_workspace_roles(trusted_roles_text)
        claimed_roles = parse_workspace_roles(decision.actor_role)
        if claimed_roles - trusted_roles:
            return False
        return WorkspaceRole.APPROVER in trusted_roles

    def _replaceable_decision(
        self, decision: WorkspaceDecision | None, authorized: _AuthorizedWrite
    ) -> bool:
        """F-3 remediation: only a session-bound write may supersede an untrusted approval row.

        A legacy/raw approval (or one whose session proof expired or whose actor no longer holds the
        Approver role) would otherwise block publication forever because approvals are append-only.
        Rejections and trusted approvals are never replaced.
        """
        if decision is None or authorized.auth_method != "session":
            return False
        if decision.decision != "approve":
            return False
        return not self._approval_is_trusted(decision)

    def confirmation_is_trusted(
        self, confirmation: ProvisioningConfirmation | None
    ) -> bool:
        """Whether a provisioning confirmation authorises real publication under the current store.

        Issue #451 (R-1): mirrors the publication checks, including the *current* trusted account
        and Provisioning Authorizer role, not merely the cryptographic validity of the proof.  A
        confirmation whose author lost the role is therefore replaceable by a fresh session-bound
        confirmation.  Synthetic fixtures keep their historical local semantics (never real
        authority).
        """
        if confirmation is None:
            return False
        if self._synthetic_contour():
            return True
        if not is_session_auth_method(confirmation.auth_method) or not (
            confirmation.session_id or ""
        ).strip():
            return False
        if not verify_session_proof(
            confirmation.session_proof,
            action="confirm_provisioning",
            run_id=confirmation.run_id,
            snapshot_digest=confirmation.revision,
            actor_id=confirmation.reviewer,
            actor_role=confirmation.actor_role,
            session_id=confirmation.session_id,
            auth_source=confirmation.auth_source,
            destinations=confirmation.destinations,
        ):
            return False
        trusted_roles_text = self.auth_context().roles_for(confirmation.reviewer)
        if trusted_roles_text is None:
            return False
        trusted_roles = parse_workspace_roles(trusted_roles_text)
        claimed_roles = parse_workspace_roles(confirmation.actor_role)
        if claimed_roles - trusted_roles:
            return False
        return WorkspaceRole.PROVISIONING_AUTHORIZER in trusted_roles

    def decision_remediation_reason(self, case: WorkspaceCase) -> str:
        """Explain why a recorded approval cannot authorise publication, or return ``""``.

        Issue #451 UI path: a legacy/expired/no-longer-trusted approval is replaceable by a fresh
        session-bound decision through the service.  The Streamlit screen uses this to surface the
        remediation instead of silently returning early.  A rejection is not replaceable here; a
        new revision is required.
        """
        decision = case.decision
        if decision is None or case.synthetic or not decision.is_approval:
            return ""
        if self._approval_is_trusted(decision):
            return ""
        return (
            "The recorded approval for this revision cannot authorise publication: it is a legacy "
            "row without a server-verified session proof, its session has expired, or its "
            "actor/role is no longer trusted. Record a new session-bound approval to supersede it; "
            "the old row remains in the audit history."
        )

    def provisioning_remediation_reason(self, case: WorkspaceCase) -> str:
        """Explain why a recorded provisioning confirmation is not authoritative, or return ``""``."""
        confirmation = case.provisioning_confirmation
        if confirmation is None or case.synthetic:
            return ""
        if self.confirmation_is_trusted(confirmation):
            return ""
        return (
            "The recorded provisioning confirmation cannot authorise publication: it is a legacy "
            "row without a server-verified session proof, its session has expired, or its confirmer "
            "no longer holds the trusted Provisioning Authorizer role. Record a new session-bound "
            "confirmation to supersede it; the old row is preserved in the confirmation history."
        )

    # -- read ---------------------------------------------------------------------------
    def runs(self) -> tuple[RunSummary, ...]:
        return self.reader.runs()

    #: The single Workspace write path for clarification answers is
    #: :meth:`WorkspaceService.answer_clarification`.  The Streamlit screen never calls
    #: :class:`ClarificationStore.answer` directly; the permission check, read-only check, actor
    #: identity and applied revision are all enforced here on the server side.
    def answer_clarification(
        self,
        request_id: str,
        answer: str,
        *,
        actor_id: str,
        actor_role: str = "",
        complete: bool = True,
        session_token: str | None = None,
    ) -> ClarificationRequest:
        """Answer one clarification request after enforcing the ``answer_clarifications`` permission."""
        authorized = self._authorize_write(
            actor_id,
            actor_role,
            WorkspacePermission.ANSWER_CLARIFICATIONS,
            action="answer a clarification",
            session_token=session_token,
        )
        actor = authorized.actor
        if self.config.read_only:
            raise WorkspaceDecisionError(
                "This Workspace copy is read-only; clarification answers cannot be saved here. "
                "Use the working Workspace form for this run."
            )
        store = ClarificationStore(self.config.clarifications_db)
        try:
            request = store.get_request(request_id)
            if request is None:
                raise KeyError(f"clarification request {request_id} does not exist")
            latest = self.reader.latest_revision(request.run_id)
            applied_revision = latest.number if latest is not None else 0
            return store.answer(
                request_id,
                answer,
                answered_by=actor,
                complete=complete,
                applied_revision=applied_revision,
                # Explicitly carry the original provenance; the store also preserves it by default.
                source_revision=request.source_revision or None,
                origin=request.origin or None,
            )
        finally:
            store.close()

    def clarification_write_status(self) -> tuple[bool, str]:
        """Whether clarification answers may be saved in this contour, with a readable reason."""
        if self.config.read_only:
            return (
                False,
                "This Workspace copy is read-only. Answer clarifications in the working Workspace "
                "deployment, not in this snapshot.",
            )
        return True, ""

    def case(self, run_id: str, revision_number: int | None = None) -> WorkspaceCase | None:
        if revision_number is None:
            revision = self.reader.latest_revision(run_id)
        else:
            revision = self.reader.revision(run_id, int(revision_number))
        return None if revision is None else self._build_case(revision)

    def latest_case(self, run_id: str) -> WorkspaceCase | None:
        return self.case(run_id)

    def revisions(self, run_id: str) -> tuple[RevisionRecord, ...]:
        return tuple(rev for rev in self.reader.revisions() if rev.run_id == run_id)

    def clarifications(self, run_id: str) -> tuple[tuple[dict, ...], str]:
        """All clarification requests for the run (open and closed)."""
        return self.reader.clarification_requests(run_id)

    def clarification_history(self) -> tuple[tuple[dict, ...], str]:
        """All clarification requests across runs, read only (no store migration)."""
        return self.reader.all_clarifications()

    def decision_history(self, run_id: str) -> tuple[WorkspaceDecision, ...]:
        return self.decisions.history(run_id)

    def provisioning_history(
        self, run_id: str, revision: str | None = None
    ) -> tuple[ProvisioningConfirmation, ...]:
        """Archived/superseded provisioning confirmations for a run (read-only, issue #454 UI).

        Legacy/untrusted rows replaced by a session-bound confirmation are preserved in
        ``provisioning_confirmation_history``; the Workspace shows them so the supersede is
        auditable and old rows are never silently lost.  Missing files/tables read as empty.
        """
        return read_provisioning_history(self.config.provisioning_db, run_id, revision)

    def _build_case(self, revision: RevisionRecord) -> WorkspaceCase:
        open_requests, clarifications_error = self.reader.open_clarifications(revision.run_id)
        open_count = None if clarifications_error else len(open_requests)
        findings = revision.findings
        binding = verify_audit_binding(
            revision.audit_report,
            audit_root=self.config.audit_trail,
            expected_audit_id=revision.audit_id,
            expected_snapshot_digest=revision.snapshot_digest,
            expected_revision_number=revision.number,
        )
        diagnostic_findings = (
            binding.diagnostic_findings_count
            if binding.binding_ok and binding.diagnostics
            else None
        )
        if not binding.binding_ok:
            diagnostic_detail = "diagnostic audit results are unavailable without a verified binding"
            diagnostic_execution_detail_text = diagnostic_detail
        else:
            # Phase 5.17F P1: execution completion and quality are separate axes.  A completed
            # diagnostic audit with document quality FAIL is reported as exactly that, never as
            # "incomplete".
            diagnostic_execution_detail_text = diagnostic_execution_detail(binding)
            diagnostic_detail = diagnostic_quality_detail(binding)
            if binding.diagnostics_positive:
                diagnostic_detail = (
                    "both independent diagnostic audits completed with PASS/PASS/ACCEPTED and "
                    f"{diagnostic_findings or 0} finding(s)"
                )
        state = BackendState(
            revision_number=revision.number,
            snapshot_digest=revision.snapshot_digest,
            revision_status=revision.revision_status,
            audit_execution_status=revision.audit_execution_status,
            document_quality_status=revision.document_quality_status,
            candidate_acceptance_status=revision.candidate_acceptance_status,
            findings_count=None if findings is None else len(findings),
            blocking_findings_count=revision.blocking_findings_count,
            open_clarifications=open_count,
            revision_numbering_consistent=revision.numbering_consistent,
            revision_numbering_detail=revision.numbering_detail,
            latest=revision.is_latest,
            clarifications_error=clarifications_error,
            audit_report_error=revision.audit_report_error,
            audit_binding_ok=binding.binding_ok,
            audit_binding_detail=(
                binding.detail
                if binding.binding_ok
                else "the audit report has no verified explicit primary/diagnostic binding: "
                + "; ".join(binding.errors[:3])
            ),
            diagnostic_audits_executed=binding.diagnostics_executed
            if binding.binding_ok
            else False,
            diagnostic_audits_positive=binding.diagnostics_positive
            if binding.binding_ok
            else False,
            diagnostic_execution_detail=diagnostic_execution_detail_text,
            diagnostic_findings_count=diagnostic_findings,
            diagnostic_detail=diagnostic_detail,
            audit_trail_ok=binding.trail_ok,
            audit_trail_detail=binding.detail if binding.trail_ok else
            "the whole audit-trail integrity could not be verified: "
            + "; ".join(error for error in binding.errors if "artifact" in error or "audit trail" in error)[:300],
        )
        gate = evaluate_gate(state)
        history = self.decisions.history(revision.run_id)
        applicable = (
            self.decisions.latest_for_digest(revision.run_id, revision.snapshot_digest)
            if revision.is_latest
            else None
        )
        stale_decisions = tuple(
            decision
            for decision in history
            if decision.decision_id != (applicable.decision_id if applicable else None)
        )
        label = revision.revision_label
        if applicable is not None:
            reason = final_status_reason(
                state,
                human_decision=applicable.decision,
                actor_id=applicable.actor_id,
                human_reason=applicable.human_reason,
                revision_label=label,
            )
            status = business_status(state, human_decision=applicable.decision)
            approved = applicable.decision == "approve"
        else:
            reason = final_status_reason(state, human_decision=None, revision_label=label)
            status = business_status(state, human_decision=None)
            approved = False
        confirmation = read_provisioning_confirmation(
            self.config.provisioning_db, revision.run_id, revision.snapshot_digest
        )
        if binding.primary_entry_id and binding.binding_ok:
            trail_entry = {
                "entry_id": binding.primary_entry_id,
                "sequence": binding.primary_sequence,
            }
            trail_detail = (
                f"audit trail entry {binding.primary_entry_id} is the explicitly bound primary "
                f"audit for audit group {binding.audit_group_id}"
            )
        elif binding.primary_entry_id:
            trail_entry = {
                "entry_id": binding.primary_entry_id,
                "sequence": binding.primary_sequence,
            }
            trail_detail = (
                f"audit trail entry {binding.primary_entry_id} is the legacy primary audit "
                "resolved by stored role for display only; the explicit audit-group binding is "
                "missing, so approval remains blocked"
            )
        else:
            trail_entry, trail_detail = self.reader.audit_trail_entry(
                revision.audit_id, revision.snapshot_digest
            )
        return WorkspaceCase(
            revision=revision,
            state=state,
            gate=gate,
            business_status=status,
            provisioning_status=provisioning_status(
                approved=approved and revision.is_latest, confirmed=confirmation is not None
            ),
            status_reason=reason,
            decision=applicable,
            stale_decisions=stale_decisions,
            open_clarifications=open_requests,
            clarifications_error=clarifications_error,
            audit_trail_entry=trail_entry,
            audit_trail_detail=trail_detail,
            provisioning_confirmation=confirmation,
            synthetic=self.config.synthetic or revision.synthetic,
            audit_binding=binding,
            store_config=self.config,
        )

    # -- write --------------------------------------------------------------------------
    @staticmethod
    def _require_actor(actor_id: str) -> str:
        actor = (actor_id or "").strip()
        if not actor:
            raise UnauthenticatedDecisionError(
                "Sign in with an authenticated account before recording a review action. "
                "No reviewer is assumed and no fallback identity is used."
            )
        return actor

    def _require_current(
        self, case: WorkspaceCase | None, *, run_id: str, revision_number: int, snapshot_digest: str
    ) -> WorkspaceCase:
        if case is None:
            raise WorkspaceDecisionError(f"run {run_id!r} has no saved revision")
        if case.revision_number != int(revision_number):
            raise StaleDigestError(
                f"Revision {revision_number} is no longer current; the latest is "
                f"{case.revision_label}. Reload and review the current revision."
            )
        if case.snapshot_digest != snapshot_digest:
            raise StaleDigestError(
                "The snapshot digest changed since this page was loaded. The document was modified; "
                "reload and review the current revision before deciding."
            )
        return case

    def approve(
        self,
        *,
        run_id: str,
        revision_number: int,
        snapshot_digest: str,
        actor_id: str,
        actor_role: str = "",
        session_token: str | None = None,
    ) -> WorkspaceCase:
        authorized = self._authorize_write(
            actor_id,
            actor_role,
            WorkspacePermission.APPROVE,
            action="approve a revision",
            session_token=session_token,
        )
        actor = authorized.actor
        trusted_role = authorized.role
        case = self._require_current(
            self.case(run_id),
            run_id=run_id,
            revision_number=revision_number,
            snapshot_digest=snapshot_digest,
        )
        supersedes: WorkspaceDecision | None = None
        if case.decision is not None:
            if self._replaceable_decision(case.decision, authorized):
                supersedes = case.decision
            else:
                raise WorkspaceDecisionError(
                    f"this revision already has a recorded decision ({case.decision.decision})"
                )
        if not case.latest:
            raise StaleDigestError("a superseded revision cannot be approved; review the latest one")
        if not case.gate.allowed:
            raise ApprovalBlockedError(case.gate.reason)
        # P0.3: verify the whole audit trail and the explicit binding again immediately before
        # the real approval is recorded.  A store tampered with after the page loaded must not
        # be approvable.
        live_binding = verify_audit_binding(
            case.revision.audit_report,
            audit_root=self.config.audit_trail,
            expected_audit_id=case.revision.audit_id,
            expected_snapshot_digest=case.snapshot_digest,
            expected_revision_number=case.revision_number,
        )
        if not live_binding.ok:
            raise ApprovalBlockedError(
                "Approval blocked immediately before recording: the audit trail or explicit "
                "audit binding failed verification. " + live_binding.detail
            )
        # P0-02: re-read the revision row immediately before recording so a status change between
        # showing the form and clicking Approve (for example to PAUSED or REJECTED) fails closed.
        latest_case = self.case(run_id)
        if latest_case is None or not latest_case.gate.allowed:
            raise ApprovalBlockedError(
                "Approval blocked immediately before recording: "
                + (latest_case.gate.reason if latest_case is not None else "the revision disappeared")
            )
        reason = final_status_reason(
            case.state,
            human_decision="approve",
            actor_id=actor,
            revision_label=case.revision_label,
        )
        self.decisions.record(
            run_id=run_id,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            decision="approve",
            actor_id=actor,
            actor_role=trusted_role,
            status_label=APPROVED,
            status_reason=reason,
            synthetic=case.synthetic,
            auth_method=authorized.auth_method,
            session_id=authorized.session_id,
            auth_source=authorized.auth_source,
            session_proof=self._session_action_proof(
                authorized,
                action="approve",
                run_id=run_id,
                revision_number=case.revision_number,
                snapshot_digest=case.snapshot_digest,
            ),
            supersedes_decision_id=supersedes.decision_id if supersedes is not None else None,
        )
        updated = self.case(run_id)
        if updated is None:  # pragma: no cover - the revision cannot disappear between two reads
            raise WorkspaceDecisionError("the revision disappeared after the approval")
        return updated

    def reject(
        self,
        *,
        run_id: str,
        revision_number: int,
        snapshot_digest: str,
        actor_id: str,
        reason: str,
        actor_role: str = "",
        session_token: str | None = None,
    ) -> WorkspaceCase:
        authorized = self._authorize_write(
            actor_id,
            actor_role,
            WorkspacePermission.REJECT,
            action="request changes",
            session_token=session_token,
        )
        actor = authorized.actor
        trusted_role = authorized.role
        human_reason = (reason or "").strip()
        if not human_reason:
            raise WorkspaceDecisionError("A rejection requires a reason.")
        case = self._require_current(
            self.case(run_id),
            run_id=run_id,
            revision_number=revision_number,
            snapshot_digest=snapshot_digest,
        )
        supersedes: WorkspaceDecision | None = None
        if case.decision is not None:
            if self._replaceable_decision(case.decision, authorized):
                supersedes = case.decision
            else:
                raise WorkspaceDecisionError(
                    f"this revision already has a recorded decision ({case.decision.decision})"
                )
        if not case.latest:
            raise StaleDigestError("a superseded revision cannot be rejected; review the latest one")
        status_reason = final_status_reason(
            case.state,
            human_decision="reject",
            actor_id=actor,
            human_reason=human_reason,
            revision_label=case.revision_label,
        )
        self.decisions.record(
            run_id=run_id,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            decision="reject",
            actor_id=actor,
            actor_role=trusted_role,
            status_label=CHANGES_REQUESTED,
            status_reason=status_reason,
            human_reason=human_reason,
            synthetic=case.synthetic,
            auth_method=authorized.auth_method,
            session_id=authorized.session_id,
            auth_source=authorized.auth_source,
            session_proof=self._session_action_proof(
                authorized,
                action="reject",
                run_id=run_id,
                revision_number=case.revision_number,
                snapshot_digest=case.snapshot_digest,
            ),
            supersedes_decision_id=supersedes.decision_id if supersedes is not None else None,
        )
        updated = self.case(run_id)
        if updated is None:  # pragma: no cover
            raise WorkspaceDecisionError("the revision disappeared after the rejection")
        return updated

    def confirm_provisioning(
        self,
        *,
        run_id: str,
        revision_number: int,
        snapshot_digest: str,
        actor_id: str,
        destinations: tuple[str, ...] | list[str],
        actor_role: str = "",
        confirmed: bool = False,
        session_token: str | None = None,
    ) -> WorkspaceCase:
        """Record the separate, explicit provisioning confirmation.  No external system is called."""
        authorized = self._authorize_write(
            actor_id,
            actor_role,
            WorkspacePermission.PROVISION,
            action="confirm provisioning",
            session_token=session_token,
        )
        actor = authorized.actor
        if not confirmed:
            raise ProvisioningConfirmationRequiredError(
                "Provisioning requires a separate explicit confirmation; approval alone does not "
                "authorise it."
            )
        case = self._require_current(
            self.case(run_id),
            run_id=run_id,
            revision_number=revision_number,
            snapshot_digest=snapshot_digest,
        )
        if not case.is_approved:
            raise WorkspaceDecisionError(
                "Provisioning confirmation requires a human approval of this exact revision."
            )
        if not case.gate.allowed:
            raise ApprovalBlockedError(
                "Provisioning is blocked while an approval gate fails: " + case.gate.reason
            )
        cleaned = tuple(dict.fromkeys(str(item).strip() for item in destinations if str(item).strip()))
        if not cleaned:
            raise WorkspaceDecisionError("A provisioning confirmation needs at least one destination.")
        ledger = ProvisioningLedger(self.config.provisioning_db)
        try:
            confirmation = ledger.confirm(
                run_id=run_id,
                revision=case.snapshot_digest,
                reviewer=actor,
                destinations=cleaned,
                auth_method=authorized.auth_method,
                actor_role=authorized.role,
                session_id=authorized.session_id,
                auth_source=authorized.auth_source,
                session_proof=self._session_action_proof(
                    authorized,
                    action="confirm_provisioning",
                    run_id=run_id,
                    revision_number=None,
                    snapshot_digest=case.snapshot_digest,
                    destinations=cleaned,
                ),
                # R-1: the ledger must know whether a cryptographically valid old row is still
                # trusted under the *current* account store before deciding it cannot be replaced.
                existing_is_trusted=self.confirmation_is_trusted,
            )
        except ProvisioningConfirmationConflictError as exc:
            raise WorkspaceDecisionError(str(exc)) from exc
        if authorized.auth_method == "session":
            # F-3/R-1: never report success while the authoritative row is untrusted or records a
            # different destination set than the one requested.
            if not self.confirmation_is_trusted(confirmation):
                raise WorkspaceDecisionError(
                    "The provisioning confirmation could not be recorded as a trusted session-bound "
                    "record; an older legacy or no-longer-trusted row is still present. No "
                    "provisioning was authorised."
                )
            recorded_destinations = {
                str(item).strip() for item in confirmation.destinations if str(item).strip()
            }
            if recorded_destinations != set(cleaned):
                raise WorkspaceDecisionError(
                    "The requested provisioning destinations were not recorded as the authoritative "
                    "confirmation. No provisioning was authorised."
                )
        updated = self.case(run_id)
        if updated is None:  # pragma: no cover
            raise WorkspaceDecisionError("the revision disappeared after the confirmation")
        return updated

    def require_awaiting_provisioning(self, case: WorkspaceCase) -> bool:
        """True only for an approved current revision whose provisioning is still unconfirmed."""
        return (
            case.latest
            and case.is_approved
            and case.provisioning_confirmation is None
            and case.provisioning_status == AWAITING_PROVISIONING_CONFIRMATION
        )
