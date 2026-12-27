"""Workspace review/approval service (Phase 5.15C).

This is the single application-level entry point the Streamlit screens use.  It joins the read-only
Scenario B revision/clarification/audit-trail stores with the separate approve/reject and provisioning
ledgers, evaluates the approval gate, and enforces identity, digest binding, invalidation and the
provisioning separation on the server side — buttons in the UI are only a convenience.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..provisioning import ProvisioningConfirmation, ProvisioningLedger
from ..review.clarification_workflow import ClarificationRequest, ClarificationStore
from .audit_binding import AuditBindingVerification, verify_audit_binding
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
from .roles import WorkspacePermission, ensure_permission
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


class WorkspaceService:
    """Server-side review/approval rules over the configured isolated Scenario B stores."""

    def __init__(self, config: WorkspaceConfig | None = None) -> None:
        self.config = config or get_workspace_config()
        self.reader = WorkspaceReader(self.config)
        self.decisions = WorkspaceDecisionLedger(self.config.review_db)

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
        actor_role: str,
        complete: bool = True,
    ) -> ClarificationRequest:
        """Answer one clarification request after enforcing the ``answer_clarifications`` permission."""
        actor = self._require_actor(actor_id)
        ensure_permission(
            actor_role,
            WorkspacePermission.ANSWER_CLARIFICATIONS,
            action="answer a clarification",
        )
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
        elif binding.diagnostics_complete:
            diagnostic_detail = (
                "both independent diagnostic audits completed with PASS/PASS/ACCEPTED and "
                f"{diagnostic_findings or 0} active finding(s)"
            )
        else:
            failed = [
                item.role
                for item in binding.diagnostics
                if not item.complete
            ]
            diagnostic_detail = (
                "diagnostic audit incomplete: "
                + ", ".join(failed or ["missing diagnostic audit"])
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
            diagnostic_audits_complete=binding.diagnostics_complete
            if binding.binding_ok
            else False,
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
    ) -> WorkspaceCase:
        actor = self._require_actor(actor_id)
        ensure_permission(actor_role, WorkspacePermission.APPROVE, action="approve a revision")
        case = self._require_current(
            self.case(run_id),
            run_id=run_id,
            revision_number=revision_number,
            snapshot_digest=snapshot_digest,
        )
        if case.decision is not None:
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
            actor_role=actor_role,
            status_label=APPROVED,
            status_reason=reason,
            synthetic=case.synthetic,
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
    ) -> WorkspaceCase:
        actor = self._require_actor(actor_id)
        ensure_permission(actor_role, WorkspacePermission.REJECT, action="request changes")
        human_reason = (reason or "").strip()
        if not human_reason:
            raise WorkspaceDecisionError("A rejection requires a reason.")
        case = self._require_current(
            self.case(run_id),
            run_id=run_id,
            revision_number=revision_number,
            snapshot_digest=snapshot_digest,
        )
        if case.decision is not None:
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
            actor_role=actor_role,
            status_label=CHANGES_REQUESTED,
            status_reason=status_reason,
            human_reason=human_reason,
            synthetic=case.synthetic,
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
    ) -> WorkspaceCase:
        """Record the separate, explicit provisioning confirmation.  No external system is called."""
        actor = self._require_actor(actor_id)
        ensure_permission(
            actor_role,
            WorkspacePermission.PROVISION,
            action="confirm provisioning",
        )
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
        ProvisioningLedger(self.config.provisioning_db).confirm(
            run_id=run_id,
            revision=case.snapshot_digest,
            reviewer=actor,
            destinations=cleaned,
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
