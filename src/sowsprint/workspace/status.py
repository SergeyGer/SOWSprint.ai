"""Business status, approval gates and the single status-reason source of truth (Phase 5.15C).

The backend keeps five independent statuses (audit execution, document quality, Candidate Acceptance,
human approval, publication eligibility).  A reviewer must not have to translate those into "may I
approve this?".  :func:`business_status` maps them to the business labels the Workspace shows, and
:func:`evaluate_gate` lists every reason approval is unavailable.

The status labels, in the order they are chosen:

========================================  ============================================================
Label                                     Backend condition
========================================  ============================================================
``Approved``                              a human approved the current snapshot digest
``Changes requested``                     a human rejected the current snapshot digest
``Awaiting clarification``                one or more clarification requests are open
``Corrections applied — issues remain``   Candidate Acceptance ACCEPTED, but document quality is FAIL or
                                          active findings remain
``Ready for approval``                    every gate passes and no human decision exists yet
``Review required``                       anything else (audit incomplete/error, findings, rejected
                                          candidate, stale/superseded revision, numbering mismatch)
``Awaiting provisioning confirmation``    displayed separately after approval: the snapshot is approved
                                          and no explicit provisioning confirmation has been recorded
========================================  ============================================================

**One reason source of truth.**  :func:`gate_reason` and :func:`final_status_reason` are the only
functions that turn backend state into reviewer-facing prose.  The UI displays them and the decision
ledger stores the same string.  The positive Candidate Acceptance sentence (``removed N specific
defect(s); no new blockers``) is never used as a final status reason: acceptance is not approval and can
be ACCEPTED while the document-quality verdict is FAIL.
"""

from __future__ import annotations

from dataclasses import dataclass

CORRECTIONS_APPLIED = "Corrections applied — issues remain"
REVIEW_REQUIRED = "Review required"
AWAITING_CLARIFICATION = "Awaiting clarification"
READY_FOR_APPROVAL = "Ready for approval"
APPROVED = "Approved"
CHANGES_REQUESTED = "Changes requested"
AWAITING_PROVISIONING_CONFIRMATION = "Awaiting provisioning confirmation"
PROVISIONING_CONFIRMED = "Provisioning confirmed — no external writes"

#: Public, ordered mapping shown in the report and available to tests.
BUSINESS_STATUS_LABELS = (
    CORRECTIONS_APPLIED,
    REVIEW_REQUIRED,
    AWAITING_CLARIFICATION,
    READY_FOR_APPROVAL,
    APPROVED,
    CHANGES_REQUESTED,
    AWAITING_PROVISIONING_CONFIRMATION,
)

#: Phase 5.17B P0.1 + Phase 5.17F P0: approval uses an explicit allow-list, never a forbidden-status
#: list.  The ONLY row status that may accompany a human approval is ``accepted`` (the accepted
#: working revision).  ``audited`` means the revision was audited but has not been explicitly
#: accepted; it is insufficient even when every other gate passes, and it is blocked at display,
#: decision save and publication eligibility.  The status is necessary but never sufficient: every
#: other mandatory gate (audit execution PASS, document quality PASS, Candidate Acceptance ACCEPTED,
#: zero active findings, no open clarifications, explicit primary/diagnostic audit binding, positive
#: diagnostic audits, verified audit-trail integrity and current numbering) must also pass.
#: PAUSED, REJECTED, FAILED, INCOMPLETE, SUPERSEDED, empty, unknown and every other state fail closed.
ALLOWED_REVISION_STATUSES = frozenset({"ACCEPTED"})
_ALLOWED_REVISION_STATUSES = ALLOWED_REVISION_STATUSES

#: Retained for human-readable diagnostics; approval never relies on this list.
_BLOCKED_REVISION_STATUSES = frozenset(
    {"REJECTED", "FAILED", "SUPERSEDED", "ARCHIVED", "WITHDRAWN", "PAUSED", "INCOMPLETE"}
)


def _upper(value: object) -> str:
    return str(value or "").strip().upper()


@dataclass(frozen=True)
class BackendState:
    """The status values that decide whether (and how) a revision may be shown as approvable."""

    revision_number: int
    snapshot_digest: str
    revision_status: str
    audit_execution_status: str
    document_quality_status: str
    candidate_acceptance_status: str
    findings_count: int | None
    blocking_findings_count: int
    open_clarifications: int | None
    revision_numbering_consistent: bool
    revision_numbering_detail: str = ""
    latest: bool = True
    clarifications_error: str = ""
    audit_report_error: str = ""
    #: P0.1/P0.2/P0.3: explicit audit binding, diagnostics and whole-store trail integrity.
    #: The defaults are fail-closed so a caller that forgets to populate them cannot approve.
    audit_binding_ok: bool = False
    audit_binding_detail: str = ""
    diagnostic_audits_executed: bool = False
    diagnostic_audits_positive: bool = False
    diagnostic_execution_detail: str = ""
    diagnostic_findings_count: int | None = None
    diagnostic_detail: str = ""
    audit_trail_ok: bool = False
    audit_trail_detail: str = ""

    @property
    def revision_status_upper(self) -> str:
        return _upper(self.revision_status)

    @property
    def audit_execution_upper(self) -> str:
        return _upper(self.audit_execution_status) or "INCOMPLETE"

    @property
    def document_quality_upper(self) -> str:
        return _upper(self.document_quality_status) or "INCOMPLETE"

    @property
    def candidate_acceptance_upper(self) -> str:
        return _upper(self.candidate_acceptance_status) or "NOT_EVALUATED"


@dataclass(frozen=True)
class GateCheck:
    code: str
    label: str
    ok: bool
    detail: str


@dataclass(frozen=True)
class GateResult:
    checks: tuple[GateCheck, ...]

    @property
    def allowed(self) -> bool:
        return all(check.ok for check in self.checks)

    @property
    def failed(self) -> tuple[GateCheck, ...]:
        return tuple(check for check in self.checks if not check.ok)

    @property
    def code(self) -> str:
        """The first failing check code, or ``allowed`` when every check passes."""
        return self.failed[0].code if self.failed else "allowed"

    @property
    def reason(self) -> str:
        return gate_reason(self)


def evaluate_gate(state: BackendState) -> GateResult:
    """Every condition that must hold before a human may approve this exact revision.

    Approval is unavailable when the audit execution is not PASS, document quality is not PASS,
    Candidate Acceptance is not ACCEPTED, the revision row itself is rejected, any active finding
    remains, any clarification request is open, the revision is not the latest one, or the revision
    numbering does not agree.  An unreadable store is a failed check, never a silent pass.
    """
    checks: list[GateCheck] = [
        GateCheck(
            "revision_numbering",
            "Revision numbering consistent",
            state.revision_numbering_consistent,
            state.revision_numbering_detail or "revision numbering could not be verified",
        ),
        GateCheck(
            "audit_execution",
            "Audit execution PASS",
            state.audit_execution_upper == "PASS",
            f"Audit execution is {state.audit_execution_upper}"
            + (f" ({state.audit_report_error})" if state.audit_report_error else ""),
        ),
        GateCheck(
            "document_quality",
            "Document quality PASS",
            state.document_quality_upper == "PASS",
            f"Document quality is {state.document_quality_upper}",
        ),
        GateCheck(
            "candidate_acceptance",
            "Candidate Acceptance ACCEPTED",
            state.candidate_acceptance_upper == "ACCEPTED",
            f"Candidate Acceptance is {state.candidate_acceptance_upper}",
        ),
        GateCheck(
            "revision_status",
            "Revision accepted",
            state.revision_status_upper in _ALLOWED_REVISION_STATUSES,
            f"Revision row status is {state.revision_status_upper or 'MISSING'}; human approval "
            "requires the revision to be explicitly accepted (allowed statuses: "
            + ", ".join(sorted(_ALLOWED_REVISION_STATUSES))
            + "; audited is not sufficient) and every other gate must still pass",
        ),
        GateCheck(
            "audit_binding",
            "Explicit primary/diagnostic audit binding",
            state.audit_binding_ok,
            state.audit_binding_detail
            or "the audit report has no verified explicit primary/diagnostic binding",
        ),
        GateCheck(
            "diagnostic_audit_execution",
            "Diagnostic audits executed",
            state.diagnostic_audits_executed,
            state.diagnostic_execution_detail
            or "the two diagnostic audits must execute successfully",
        ),
        GateCheck(
            "diagnostic_audits",
            "Diagnostic audits document quality PASS",
            state.diagnostic_audits_positive,
            state.diagnostic_detail
            or "both independent diagnostic audits must complete with PASS/PASS/ACCEPTED",
        ),
        GateCheck(
            "diagnostic_findings",
            "No unresolved diagnostic findings",
            state.diagnostic_findings_count == 0,
            (
                "diagnostic findings could not be read"
                if state.diagnostic_findings_count is None
                else f"{state.diagnostic_findings_count} unresolved diagnostic finding(s)"
            ),
        ),
        GateCheck(
            "audit_trail_integrity",
            "Audit trail integrity verified",
            state.audit_trail_ok,
            state.audit_trail_detail
            or "the whole audit trail could not be verified before approval",
        ),
        GateCheck(
            "unresolved_findings",
            "No unresolved findings",
            state.findings_count == 0,
            (
                "Findings could not be read from the audit report"
                if state.findings_count is None
                else f"{state.findings_count} active finding(s) remain"
                + (
                    f" ({state.blocking_findings_count} blocking)"
                    if state.blocking_findings_count
                    else ""
                )
            ),
        ),
        GateCheck(
            "open_clarifications",
            "No open clarification requests",
            state.open_clarifications == 0,
            (
                state.clarifications_error
                or "the clarification store could not be verified"
                if state.open_clarifications is None
                else f"{state.open_clarifications} open clarification request(s)"
            ),
        ),
        GateCheck(
            "latest_revision",
            "Current revision (not superseded)",
            state.latest,
            "a newer revision exists; decisions on this revision no longer apply"
            if not state.latest
            else "this is the latest revision",
        ),
    ]
    return GateResult(checks=tuple(checks))


def _join_details(parts: list[str] | tuple[str, ...]) -> str:
    """Join details as complete sentences, preserving each specific reason verbatim.

    Each failed check already contains a full explanation; some end with a full stop and some do
    not.  Normalising each to a sentence keeps the exact per-check text (including
    "Audit completed. Document quality FAIL. 2 findings.") readable in the combined reason.
    """
    sentences: list[str] = []
    for part in parts:
        text = part.strip()
        if not text:
            continue
        sentences.append(text if text.endswith(".") else text + ".")
    return " ".join(sentences)


def gate_reason(gate: GateResult) -> str:
    """The complete, deterministic explanation of every failed gate check."""
    if gate.allowed:
        return "All checks passed."
    return "Approval unavailable — " + _join_details([check.detail for check in gate.failed])


def business_status(state: BackendState, *, human_decision: str | None) -> str:
    """Map backend statuses (and the current human decision, if any) to the business label."""
    if human_decision == "approve":
        return APPROVED
    if human_decision == "reject":
        return CHANGES_REQUESTED
    if state.open_clarifications is None:
        return REVIEW_REQUIRED
    if state.open_clarifications > 0:
        return AWAITING_CLARIFICATION
    accepted = state.candidate_acceptance_upper == "ACCEPTED"
    issues_remain = state.document_quality_upper != "PASS" or (state.findings_count or 0) > 0
    if accepted and issues_remain:
        return CORRECTIONS_APPLIED
    if evaluate_gate(state).allowed:
        return READY_FOR_APPROVAL
    return REVIEW_REQUIRED


def provisioning_status(*, approved: bool, confirmed: bool) -> str:
    """The separate provisioning axis: approval never implies provisioning."""
    if not approved:
        return "Provisioning is unavailable until the current revision is approved"
    if not confirmed:
        return AWAITING_PROVISIONING_CONFIRMATION
    return PROVISIONING_CONFIRMED


def backend_status_reason(state: BackendState) -> str:
    """Business-readable explanation of the backend statuses, independent of any human decision."""
    parts: list[str] = []
    if state.open_clarifications is None:
        parts.append(
            "open clarification requests could not be verified"
            + (f" ({state.clarifications_error})" if state.clarifications_error else "")
        )
    elif state.open_clarifications > 0:
        parts.append(
            f"{state.open_clarifications} open clarification request(s) must be answered before approval"
        )
    if state.audit_report_error:
        parts.append(f"the audit report could not be read ({state.audit_report_error})")
    if state.revision_numbering_consistent is False:
        parts.append(
            state.revision_numbering_detail or "the revision numbering does not agree with the document"
        )
    if state.revision_status_upper not in _ALLOWED_REVISION_STATUSES:
        parts.append(
            f"the saved revision row is marked {state.revision_status_upper or 'MISSING'}; "
            "human approval requires an explicitly accepted revision (allowed statuses: "
            + ", ".join(sorted(_ALLOWED_REVISION_STATUSES))
            + "); audited is not sufficient"
        )
    if not state.audit_binding_ok:
        parts.append(
            state.audit_binding_detail
            or "the audit report has no verified explicit primary/diagnostic binding"
        )
    if not state.audit_trail_ok:
        parts.append(
            state.audit_trail_detail or "the whole audit-trail integrity could not be verified"
        )
    if not state.diagnostic_audits_executed:
        parts.append(
            state.diagnostic_execution_detail
            or "the two diagnostic audits did not execute successfully"
        )
    if not state.diagnostic_audits_positive:
        parts.append(
            state.diagnostic_detail
            or "both independent diagnostic audits must complete with PASS/PASS/ACCEPTED"
        )
    if state.diagnostic_findings_count is None:
        parts.append("diagnostic findings could not be read")
    elif state.diagnostic_findings_count > 0:
        parts.append(
            f"{state.diagnostic_findings_count} unresolved diagnostic finding(s)"
        )
    if state.audit_execution_upper != "PASS":
        parts.append(f"audit execution is {state.audit_execution_upper}")
    if state.document_quality_upper != "PASS":
        if state.candidate_acceptance_upper == "ACCEPTED":
            parts.append(
                "Candidate Acceptance status is ACCEPTED, which is not human approval and does not "
                f"override the document-quality {state.document_quality_upper}"
            )
        else:
            parts.append(f"document quality is {state.document_quality_upper}")
    if state.findings_count is None:
        parts.append("active findings could not be read")
    elif state.findings_count > 0:
        parts.append(f"{state.findings_count} active finding(s) remain unresolved")
    if state.candidate_acceptance_upper != "ACCEPTED":
        parts.append(f"Candidate Acceptance is {state.candidate_acceptance_upper}")
    if not parts:
        return (
            "All checks passed: audit execution PASS, document quality PASS, Candidate Acceptance "
            "ACCEPTED, no unresolved findings, no open clarifications. Awaiting human approval."
        )
    return "Approval blocked: " + _join_details(parts)


def final_status_reason(
    state: BackendState,
    *,
    human_decision: str | None,
    actor_id: str = "",
    human_reason: str = "",
    revision_label: str = "",
) -> str:
    """The single reason string displayed and stored for a revision's current status.

    For a human approval/rejection it names the human actor and their reason; the backend context is
    still the canonical explanation.  For every other state it is :func:`backend_status_reason`.
    """
    backend = backend_status_reason(state)
    label = revision_label or f"Revision {state.revision_number}"
    if human_decision == "approve":
        actor = actor_id or "an authenticated reviewer"
        if backend.startswith("All checks passed"):
            backend = "All checks passed at the time of approval."
        return f"Approved by {actor} for {label}. {backend}"
    if human_decision == "reject":
        actor = actor_id or "an authenticated reviewer"
        reason = human_reason.strip() or "no reason recorded"
        if backend.startswith("All checks passed"):
            backend = "All automated checks had passed before the reviewer requested changes."
        return (
            f"Changes requested by {actor}. Reviewer reason: {reason.rstrip('.')}. "
            f"Current document status: {backend}"
        )
    return backend
