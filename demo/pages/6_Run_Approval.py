"""Workspace review & approval — the Scenario B review contour (Phase 5.16D).

The page reads the Scenario B run/revision, clarification and audit-trail stores through the
env-configured :mod:`sowsprint.workspace` service, never the Scenario A working stores.  It records
reviewer decisions under the authenticated identity, bound to the exact ``(run_id, snapshot_digest)``
of the shown revision.  Approval and provisioning are separate human actions: approving never writes to
an external system, and provisioning needs its own explicit confirmation by a Provisioning Authorizer.

Phase 5.16D adds server-enforced roles (Viewer, Reviewer, Approver, Provisioning Authorizer), the full
SOW, the contract PDF, a separate review report, revision history and diffs, and the offline publication
eligibility handoff with mandatory audit-trail integrity verification.  The real Scenario B document is
never approved here; the real review contour is a read-only isolated copy and the demo states are
clearly labelled ``SYNTHETIC TEST STATE``.
"""

from __future__ import annotations

import json
import pathlib
import sys
import tempfile

import streamlit as st

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "demo"))

from navigation import render_sidebar  # noqa: E402
from workspace_auth import current_identity, render_sign_in  # noqa: E402

from sowsprint.export.sow_markdown import render_sow_markdown  # noqa: E402
from sowsprint.export.sow_pdf import render_sow_pdf  # noqa: E402
from sowsprint.models import SOWDocument  # noqa: E402
from sowsprint.review.report import docx_bytes, pdf_bytes  # noqa: E402
from sowsprint.workspace.config import get_workspace_config  # noqa: E402
from sowsprint.workspace.decisions import (  # noqa: E402
    ApprovalBlockedError,
    StaleDigestError,
    UnauthenticatedDecisionError,
    WorkspaceDecisionError,
)
from sowsprint.workspace.export import (  # noqa: E402
    review_export_content,
    revision_diff_markdown,
)
from sowsprint.workspace.publication import (  # noqa: E402
    evaluate_workspace_publication,
)
from sowsprint.workspace.revisions import describe_mapping  # noqa: E402
from sowsprint.workspace.roles import (  # noqa: E402
    WorkspacePermission,
    WorkspacePermissionError,
    describe_account_roles,
    has_permission,
    parse_workspace_roles,
)
from sowsprint.workspace.service import (  # noqa: E402
    PROVISIONING_DESTINATIONS,
    WorkspaceCase,
    WorkspaceService,
)
from sowsprint.workspace.store import WorkspaceStoreError  # noqa: E402

PAGE_TITLE = "Workspace review & approval"
SIGNED_IN_NOTE = (
    "Review decisions are recorded under the signed-in identity. A deployment without authentication "
    "has no reviewer and cannot approve or reject."
)

# A narrow-window pass so the controls and the decision remain usable at 390 px.  This is presentation
# only; every permission and gate decision is made on the server.
_MOBILE_CSS = """
<style>
@media (max-width: 640px) {
  .block-container { padding-left: 0.75rem; padding-right: 0.75rem; padding-top: 1.5rem; }
  [data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; }
  [data-testid="stHorizontalBlock"] > div { min-width: 100% !important; width: 100% !important; }
  [data-testid="stMetricValue"] { font-size: 1.35rem; }
  h1 { font-size: 1.65rem !important; }
  h2 { font-size: 1.25rem !important; }
  h3 { font-size: 1.05rem !important; }
  .stMarkdown, .stCaption, p, li { overflow-wrap: anywhere; word-break: break-word; }
  code { white-space: pre-wrap !important; word-break: break-all; }
  .stTabs [data-baseweb="tab-list"] { overflow-x: auto; }
  table { display: block; overflow-x: auto; }
}
</style>
"""


def _decision_error(exc: Exception) -> None:
    if isinstance(
        exc,
        (
            WorkspacePermissionError,
            ApprovalBlockedError,
            StaleDigestError,
            UnauthenticatedDecisionError,
            WorkspaceDecisionError,
        ),
    ):
        st.error(str(exc))
    else:
        st.error(f"The action failed ({type(exc).__name__}). No decision was recorded.")


def _status_card(case: WorkspaceCase) -> None:
    with st.container(border=True):
        st.markdown(f"## {case.business_status}")
        st.caption(
            f"{case.revision_label} · snapshot digest `{case.snapshot_digest}` · run `{case.run_id}`"
        )
        st.markdown(f"**Status reason:** {case.status_reason}")
        st.markdown(f"**Provisioning:** {case.provisioning_status}")
        if case.synthetic:
            st.caption(
                "SYNTHETIC TEST STATE — this revision is a test fixture, not a real approval, "
                "publication or legal opinion."
            )
        else:
            st.caption(
                "Real Scenario B review contour — isolated read-only copy. No real human approval, "
                "publication or provisioning is recorded for the Scenario B document."
            )


def _backend_columns(case: WorkspaceCase) -> None:
    revision = case.revision
    human = case.decision.decision.upper() if case.decision else "NOT_REQUESTED"
    open_text = "UNVERIFIED" if case.clarifications_error else str(len(case.open_clarifications))
    metrics = [
        ("Audit execution", case.state.audit_execution_upper),
        ("Document quality", case.state.document_quality_upper),
        ("Candidate Acceptance", case.state.candidate_acceptance_upper),
        ("Human decision", human.replace("_", " ")),
        ("Open clarifications", open_text),
        (
            "Active findings",
            "UNVERIFIED" if case.revision.findings is None else str(len(case.revision.findings)),
        ),
    ]
    for index in range(0, len(metrics), 2):
        cols = st.columns(2)
        for offset, (label, value) in enumerate(metrics[index : index + 2]):
            cols[offset].metric(label, value)
    st.caption(describe_mapping(revision.number))
    if revision.candidate_acceptance_reason:
        st.caption(
            "Candidate Acceptance reason (not a human approval): "
            f"{revision.candidate_acceptance_reason}"
        )
    if case.audit_trail_detail:
        st.caption(f"Audit trail provenance: {case.audit_trail_detail}")


def _gate_panel(case: WorkspaceCase) -> None:
    with st.expander("Approval gate checks", expanded=True):
        for check in case.gate.checks:
            mark = "✅" if check.ok else "❌"
            st.markdown(f"{mark} **{check.label}** — {check.detail}")
        if not case.gate.allowed:
            st.error(case.gate.reason)


def _publication_panel(config, run_id: str) -> None:
    with st.expander("Publication eligibility — offline handoff gate", expanded=False):
        st.caption(
            "The Workspace decision ledger is the single source of active decisions. External "
            "publication also needs the mandatory audit-trail integrity check, a real (not synthetic) "
            "approval by the Approver role, and a separate provisioning confirmation. No external "
            "system is called by this check."
        )
        decision = evaluate_workspace_publication(
            config, run_id=run_id, require_provisioning=True
        )
        if decision.allowed:
            st.success(f"ELIGIBLE — {decision.reason}")
        else:
            st.error(f"NOT ELIGIBLE — {decision.code}: {decision.reason}")
        if decision.reasons:
            for reason in decision.reasons:
                st.markdown(f"- {reason}")
        if decision.audit_trail is not None:
            trail = decision.audit_trail
            st.markdown(
                f"**Audit-trail integrity:** {'PASS' if trail.ok else 'FAIL'} — "
                f"{trail.checked_files} artifact hashes in {trail.records} records checked; "
                f"matching entry `{trail.entry_id or 'none'}`."
            )
            if trail.errors:
                for error in trail.errors:
                    st.caption(f"Audit-trail error: {error}")
        st.caption(
            f"Revision {decision.revision_number or 'n/a'} · approval decision "
            f"{decision.approval_decision_id or 'none'} · approval actor "
            f"{decision.approval_actor or 'none'} · approval roles "
            f"{', '.join(decision.approval_roles) or 'none'} · legacy Chainlit approvals ignored "
            f"{decision.legacy_approvals_ignored} · shared policy "
            f"{'allowed' if decision.policy_allowed else 'blocked'}"
            f"{' (' + decision.policy_code + ')' if decision.policy_code else ''} · provisioning "
            f"{'confirmed' if decision.provisioning_confirmed else 'not confirmed'}"
        )


@st.cache_data(show_spinner=False, max_entries=8)
def _contract_pdf_bytes(document_json: str, status_note: str) -> bytes:
    sow = SOWDocument.model_validate(json.loads(document_json))
    with tempfile.TemporaryDirectory() as directory:
        path = render_sow_pdf(
            sow, pathlib.Path(directory) / "contract.pdf", status_note=status_note
        )
        return path.read_bytes()


def _downloads_panel(case: WorkspaceCase) -> None:
    st.subheader("Downloads")
    content = review_export_content(case)
    st.caption(
        f"Both downloads carry **{case.revision_label}** and the current business status "
        f"**{case.business_status}**. The review report is a separate document from the contract."
    )
    document = case.revision.document
    if isinstance(document, dict):
        try:
            document_json = json.dumps(document, ensure_ascii=False, sort_keys=True)
            status_note = (
                f"{case.revision_label} · {case.business_status} · "
                + (
                    "SYNTHETIC TEST STATE — test fixture, not a real approval or publication"
                    if case.synthetic
                    else "REAL SCENARIO B copy — not approved for publication; no real human "
                    "approval recorded"
                )
            )
            pdf = _contract_pdf_bytes(document_json, status_note)
            st.download_button(
                "Download contract PDF",
                pdf,
                file_name=f"scenario-b-{case.revision_label.lower().replace(' ', '-')}.pdf",
                mime="application/pdf",
                key="workspace_contract_pdf",
            )
        except Exception as exc:
            st.warning(f"The contract PDF could not be rendered ({type(exc).__name__}).")
            st.caption(f"Document parse/render error: {exc}")
    else:
        st.warning("The revision has no readable document, so no contract PDF is offered.")
    st.download_button(
        "Download review report — PDF",
        pdf_bytes(content),
        file_name="workspace-review.pdf",
        mime="application/pdf",
        key="workspace_review_pdf",
    )
    st.download_button(
        "Download review report — Word",
        docx_bytes(content),
        file_name="workspace-review.docx",
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        key="workspace_review_docx",
    )


def _full_sow_panel(case: WorkspaceCase) -> None:
    st.subheader(f"Full Statement of Work — {case.revision_label}")
    document = case.revision.document
    if not isinstance(document, dict):
        st.warning(
            "The saved revision has no readable SOW document "
            f"({case.revision.document_error or 'not an object'})."
        )
        return
    try:
        sow = SOWDocument.model_validate(document)
    except Exception as exc:
        st.warning(f"The SOW document could not be parsed for display ({type(exc).__name__}).")
        st.caption(str(exc)[:500])
        return
    st.caption(
        f"{case.revision_label} · {len(sow.clauses)} clauses · {sow.word_count():,} words · "
        f"{len(sow.schedules)} attached schedule(s) · run `{case.run_id}`"
    )
    st.markdown(render_sow_markdown(sow))


def _findings_panel(case: WorkspaceCase) -> None:
    findings = case.revision.findings
    if findings is None:
        st.warning("The audit report does not contain a readable findings list; approval is blocked.")
        return
    st.subheader(f"Findings for {case.revision_label} ({len(findings)})")
    if not findings:
        st.success("No active findings remain in this revision's audit report.")
        return
    for index, finding in enumerate(findings, start=1):
        with st.container(border=True):
            st.markdown(
                f"**F-{index} · {str(finding.get('severity') or 'unknown').capitalize()}** — "
                f"{finding.get('location') or 'location not recorded'!s}"
            )
            st.write(str(finding.get("description") or finding.get("claim") or "No description."))
            if finding.get("remediation"):
                st.caption(f"Suggested remediation: {finding['remediation']}")


def _clarifications_panel(service: WorkspaceService, case: WorkspaceCase) -> None:
    requests, error = service.clarifications(case.run_id)
    if error:
        st.warning(f"Clarification store: {error}")
        return
    open_requests = [
        request
        for request in requests
        if str(request.get("status") or "").strip().lower() in {"open", "partially_answered"}
    ]
    st.subheader(f"Clarification requests ({len(requests)})")
    if not requests:
        st.caption("No clarification requests are recorded for this run.")
        return
    if open_requests:
        st.markdown("**Open requests**")
        for request in open_requests:
            with st.container(border=True):
                st.markdown(f"**{request.get('location') or 'Document'} — {request.get('category')}**")
                st.write(str(request.get("question") or ""))
                st.caption(f"Status: {request.get('status')} · {request.get('request_id')}")
    closed = [request for request in requests if request not in open_requests]
    if closed:
        with st.expander(f"Answered / closed requests ({len(closed)})", expanded=False):
            for request in closed:
                st.markdown(
                    f"- **{request.get('location') or 'Document'} — {request.get('category')}** · "
                    f"status `{request.get('status')}` · {request.get('question') or ''}"
                )
                if request.get("answer"):
                    st.caption(f"Answer: {request.get('answer')}")


def _stale_decisions(case: WorkspaceCase) -> None:
    if not case.stale_decisions:
        return
    for decision in case.stale_decisions:
        verb = "Approval" if decision.is_approval else "Rejection"
        st.warning(
            f"{verb} recorded for Revision {decision.revision_number} "
            f"(snapshot digest `{decision.snapshot_digest[:12]}…`) is no longer valid for "
            f"{case.revision_label}: the document changed. A new human decision is required for the "
            "current revision."
        )


def _decision_panel(
    service: WorkspaceService, case: WorkspaceCase, actor_id: str, actor_role: str
) -> None:
    st.subheader("Human decision")
    can_approve = has_permission(actor_role, WorkspacePermission.APPROVE)
    can_reject = has_permission(actor_role, WorkspacePermission.REJECT)
    if case.decision is not None:
        decision = case.decision
        if decision.is_approval:
            st.success(
                f"**Approved** by {decision.actor_id} for {case.revision_label} "
                f"(recorded {decision.created_at})."
            )
        else:
            st.warning(
                f"**Changes requested** by {decision.actor_id} for {case.revision_label} "
                f"(recorded {decision.created_at})."
            )
        if decision.human_reason:
            st.markdown(f"**Reviewer reason:** {decision.human_reason}")
        st.caption(f"Stored status reason: {decision.status_reason}")
        st.caption(
            f"Bound to run `{decision.run_id}` and snapshot digest `{decision.snapshot_digest}`. "
            "Any new revision invalidates this decision."
        )
        if decision.synthetic:
            st.caption("This decision belongs to a SYNTHETIC TEST STATE fixture.")
        return

    if not case.latest:
        st.info("This revision is superseded; decisions apply only to the latest revision.")
        return
    if not can_approve and not can_reject:
        st.info(
            "Your signed-in account has view-only access to this review. The Reviewer role can "
            "request changes; the Approver role can approve or reject."
        )
        return

    st.write("Approve the current revision, or request changes with a reason.")
    if case.synthetic:
        st.warning(
            "**SYNTHETIC TEST STATE** — these controls act on a test fixture only, never on the real "
            "Scenario B document."
        )
    if can_approve:
        if case.approvable:
            if st.button("Approve this revision", type="primary", key="workspace_approve"):
                try:
                    service.approve(
                        run_id=case.run_id,
                        revision_number=case.revision_number,
                        snapshot_digest=case.snapshot_digest,
                        actor_id=actor_id,
                        actor_role=actor_role,
                    )
                except Exception as exc:
                    _decision_error(exc)
                else:
                    st.rerun()
        else:
            st.button("Approve this revision", disabled=True, key="workspace_approve_disabled")
            st.caption("Approve is unavailable — every gate check must pass first.")
    else:
        st.info("Approval requires the Approver role; your account cannot approve this revision.")
    if can_reject:
        with st.form("workspace_reject_form"):
            reason = st.text_area(
                "Reason for requesting changes (required)",
                key="workspace_reject_reason",
                placeholder="Explain the correction the author must make.",
            )
            reject = st.form_submit_button("Request changes")
        if reject:
            try:
                service.reject(
                    run_id=case.run_id,
                    revision_number=case.revision_number,
                    snapshot_digest=case.snapshot_digest,
                    actor_id=actor_id,
                    reason=reason,
                    actor_role=actor_role,
                )
            except Exception as exc:
                _decision_error(exc)
            else:
                st.rerun()
    else:
        st.info("Requesting changes requires the Reviewer or Approver role.")


def _provisioning_panel(
    service: WorkspaceService, case: WorkspaceCase, actor_id: str, actor_role: str
) -> None:
    st.subheader("Provisioning")
    if case.synthetic:
        st.caption(
            "SYNTHETIC TEST STATE — provisioning confirmation here is a local test fixture record; "
            "no external system is called."
        )
    st.caption(
        "Approval never provisions anything. Provisioning is a separate explicit confirmation bound to "
        "the same run and snapshot digest; this Workspace does not call Jira, Notion or any external "
        "system."
    )
    if case.provisioning_confirmation is not None:
        confirmation = case.provisioning_confirmation
        st.success(
            f"Provisioning confirmed for this revision by **{confirmation.reviewer}** for "
            f"{', '.join(confirmation.destinations)}. No external system was called."
        )
        return
    if not case.is_approved:
        st.info("Provisioning is unavailable until the current revision is approved.")
        return
    if not has_permission(actor_role, WorkspacePermission.PROVISION):
        st.info(
            "The revision is approved, but confirming provisioning requires the separate "
            "Provisioning Authorizer role. Your account does not hold it."
        )
        return
    st.info(
        "**Awaiting provisioning confirmation** — the revision is approved, but no provisioning "
        "confirmation has been recorded."
    )
    with st.form("workspace_provisioning_form"):
        destinations = st.multiselect(
            "Destinations (local recording only; nothing is sent)",
            list(PROVISIONING_DESTINATIONS),
            key="workspace_provisioning_destinations",
        )
        confirmed = st.checkbox(
            "I explicitly confirm provisioning for this exact revision and snapshot digest.",
            key="workspace_provisioning_confirm",
        )
        submitted = st.form_submit_button("Confirm provisioning")
    if submitted:
        try:
            service.confirm_provisioning(
                run_id=case.run_id,
                revision_number=case.revision_number,
                snapshot_digest=case.snapshot_digest,
                actor_id=actor_id,
                destinations=destinations,
                actor_role=actor_role,
                confirmed=confirmed,
            )
        except Exception as exc:
            _decision_error(exc)
        else:
            st.rerun()


def _history_panel(service: WorkspaceService, case: WorkspaceCase) -> None:
    st.subheader("Revision history")
    revisions = service.revisions(case.run_id)
    for revision in revisions:
        marker = " **(current)**" if revision.is_latest else ""
        st.markdown(
            f"- **{revision.revision_label}**{marker} · internal document index "
            f"{revision.internal_document_index} · status `{revision.revision_status or 'unknown'}` "
            f"· digest `{revision.snapshot_digest[:16]}…` · audit `{revision.audit_id or 'none'}` "
            f"· {revision.created_at}"
        )
    history = service.decision_history(case.run_id)
    if history:
        st.markdown("**Recorded decisions**")
        for item in history:
            st.caption(
                f"Revision {item.revision_number} {item.decision} by {item.actor_id} "
                f"(roles: {item.actor_role or 'not recorded'}) at {item.created_at} — "
                f"synthetic={item.synthetic}"
            )
    else:
        st.caption("No human decision is recorded for this run.")
    _revision_diff_panel(revisions)


def _revision_diff_panel(revisions) -> None:
    ordered = sorted(revisions, key=lambda item: item.number)
    if len(ordered) < 2:
        st.info("A diff needs at least two saved revisions in this contour.")
        return
    st.markdown("### Diff between revisions")
    labels = {
        revision.number: (
            f"{revision.revision_label} · internal index {revision.internal_document_index} · "
            f"status {revision.revision_status or 'unknown'}"
        )
        for revision in ordered
    }
    numbers = [revision.number for revision in ordered]
    with st.form("workspace_diff_form"):
        cols = st.columns(2)
        previous_number = cols[0].selectbox(
            "Compare from",
            numbers,
            index=max(0, len(numbers) - 2),
            format_func=lambda value: labels[value],
            key="workspace_diff_from",
        )
        current_number = cols[1].selectbox(
            "Compare to",
            numbers,
            index=len(numbers) - 1,
            format_func=lambda value: labels[value],
            key="workspace_diff_to",
        )
        submitted = st.form_submit_button("Show diff")
    _ = submitted
    if previous_number == current_number:
        st.warning("Choose two different revisions to compare.")
        return
    previous = next(revision for revision in ordered if revision.number == previous_number)
    current = next(revision for revision in ordered if revision.number == current_number)
    try:
        previous_sow = SOWDocument.model_validate(previous.document or {})
        current_sow = SOWDocument.model_validate(current.document or {})
    except Exception as exc:
        st.warning(f"The selected revisions could not be parsed for comparison ({type(exc).__name__}).")
        return
    st.markdown(
        revision_diff_markdown(
            previous_sow,
            current_sow,
            previous_label=previous.revision_label,
            current_label=current.revision_label,
        )
    )


def _run_option_label(run, *, contour_synthetic: bool) -> str:
    kind = "SYNTHETIC TEST STATE" if (contour_synthetic or run.synthetic) else "REAL SCENARIO B"
    return f"[{kind}] {run.title} · latest {run.latest_label}"


st.set_page_config(page_title=f"SOWSprint.ai — {PAGE_TITLE}", layout="wide")
st.markdown(_MOBILE_CSS, unsafe_allow_html=True)
render_sidebar(PAGE_TITLE)

config = get_workspace_config()
identity = current_identity()

st.title(PAGE_TITLE)
st.caption(
    "Scenario B isolated stores only: revisions, clarifications and audit trail are read-only; "
    "review decisions and provisioning confirmations are separate local ledgers."
)
if config.synthetic:
    st.warning(
        "**SYNTHETIC TEST STATE** — this Workspace is an isolated demonstration with synthetic test "
        "states. Nothing shown or recorded here is a real human approval, publication, provisioning "
        "or legal opinion for the Scenario B document."
    )
else:
    st.info(
        "**REAL SCENARIO B REVIEW CONTOUR** — an isolated read-only copy of the current real "
        "Scenario B runs, clarifications and audit trail. No synthetic fixtures live in this store. "
        "No real human approval, publication or provisioning is recorded here."
    )

if identity is None:
    st.subheader("Sign in to review")
    render_sign_in(
        key="workspace_run_approval_login",
        intro=(
            "Sign in with the deployment's existing account configuration. No reviewer name is "
            "pre-filled and no identity is assumed. " + SIGNED_IN_NOTE
        ),
    )
    st.stop()

roles = parse_workspace_roles(identity.role)
role_summary = describe_account_roles(identity.role)
st.caption(f"Signed in as **{identity.label}** (account: {identity.username}).")
st.caption(
    "Workspace roles: "
    + (", ".join(role_summary.roles) if role_summary.roles else "none")
    + " · permissions: "
    + (", ".join(role_summary.permissions) if role_summary.permissions else "none")
)
if not roles:
    st.error(
        "Your signed-in account has no Workspace role (Viewer, Reviewer, Approver or Provisioning "
        "Authorizer), so it cannot view documents, reports or decisions here. Ask the operator to "
        "configure the account role."
    )
    st.stop()

try:
    service = WorkspaceService(config)
    runs = service.runs()
except WorkspaceStoreError as exc:
    st.error(f"The configured Scenario B runs store is unavailable: {exc}")
    st.stop()

if not runs:
    st.info(
        "No Scenario B revision is available in the configured store. Point SOWSPRINT_WORKSPACE_* at "
        "an isolated workspace copy (see scripts/phase516d_workspace_setup.py) or the Scenario B store."
    )
    st.stop()

run_labels = {
    run.run_id: _run_option_label(run, contour_synthetic=config.synthetic) for run in runs
}
run_id = st.selectbox(
    "Run", list(run_labels), format_func=lambda value: run_labels[value], key="workspace_run"
)
case = service.case(run_id)
if case is None:
    st.info("This run has no saved revision to review.")
    st.stop()

review_tab, sow_tab, history_tab = st.tabs(
    ["Review & decision", "Full SOW", "Revision history & diffs"]
)
with review_tab:
    _stale_decisions(case)
    _status_card(case)
    _backend_columns(case)
    _gate_panel(case)
    _publication_panel(config, run_id)
    _downloads_panel(case)
    _clarifications_panel(service, case)
    _findings_panel(case)
    _decision_panel(service, case, identity.username, identity.role)
    _provisioning_panel(service, case, identity.username, identity.role)
with sow_tab:
    _full_sow_panel(case)
with history_tab:
    _history_panel(service, case)
