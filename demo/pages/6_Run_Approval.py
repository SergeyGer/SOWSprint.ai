"""Workspace review & approval — the Scenario B isolated workspace (Phase 5.15C).

The page reads the Scenario B run/revision, clarification and audit-trail stores through the
env-configured :mod:`sowsprint.workspace` service, never the Scenario A working stores.  It records
reviewer decisions under the authenticated identity, bound to the exact ``(run_id, snapshot_digest)`` of
the shown revision.  Approval and provisioning are separate human actions: approving never writes to an
external system, and provisioning needs its own explicit confirmation.

The real Scenario B document is never approved here; the screen is exercised with clearly labelled
``SYNTHETIC TEST STATE`` fixtures and an isolated copy (see the report and
``scripts/phase515c_workspace_setup.py``).
"""

from __future__ import annotations

import pathlib
import sys

import streamlit as st

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "demo"))

from navigation import render_sidebar  # noqa: E402
from workspace_auth import current_identity, render_sign_in  # noqa: E402

from sowsprint.review.report import docx_bytes, pdf_bytes  # noqa: E402
from sowsprint.workspace.config import get_workspace_config  # noqa: E402
from sowsprint.workspace.decisions import (  # noqa: E402
    ApprovalBlockedError,
    StaleDigestError,
    UnauthenticatedDecisionError,
    WorkspaceDecisionError,
)
from sowsprint.workspace.export import review_export_content  # noqa: E402
from sowsprint.workspace.revisions import describe_mapping  # noqa: E402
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


def _decision_error(exc: Exception) -> None:
    if isinstance(
        exc, (ApprovalBlockedError, StaleDigestError, UnauthenticatedDecisionError, WorkspaceDecisionError)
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


def _backend_columns(case: WorkspaceCase) -> None:
    revision = case.revision
    human = case.decision.decision.upper() if case.decision else "NOT_REQUESTED"
    cols = st.columns(5)
    cols[0].metric("Audit execution", case.state.audit_execution_upper)
    cols[1].metric("Document quality", case.state.document_quality_upper)
    cols[2].metric("Candidate Acceptance", case.state.candidate_acceptance_upper)
    cols[3].metric("Human decision", human.replace("_", " "))
    cols[4].metric("Open clarifications", len(case.open_clarifications))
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


def _clarifications_panel(case: WorkspaceCase) -> None:
    if case.clarifications_error:
        st.warning(f"Clarification store: {case.clarifications_error}")
        return
    if not case.open_clarifications:
        return
    st.subheader("Open clarification requests")
    for request in case.open_clarifications:
        with st.container(border=True):
            st.markdown(f"**{request.get('location') or 'Document'} — {request.get('category')}**")
            st.write(str(request.get("question") or ""))
            st.caption(f"Status: {request.get('status')} · {request.get('request_id')}")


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

    st.write("Approve the current revision, or request changes with a reason.")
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


def _provisioning_panel(
    service: WorkspaceService, case: WorkspaceCase, actor_id: str, actor_role: str
) -> None:
    st.subheader("Provisioning")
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
    with st.expander("Revision history", expanded=False):
        for revision in service.revisions(case.run_id):
            marker = " **(current)**" if revision.is_latest else ""
            st.markdown(
                f"- **{revision.revision_label}**{marker} · internal document index "
                f"{revision.internal_document_index} · status `{revision.revision_status or 'unknown'}` "
                f"· digest `{revision.snapshot_digest[:12]}…`"
            )
        history = service.decision_history(case.run_id)
        if history:
            st.caption(
                "Recorded decisions: "
                + "; ".join(
                    f"Revision {item.revision_number} {item.decision} by {item.actor_id} at "
                    f"{item.created_at}"
                    for item in history
                )
            )


def _export_panel(case: WorkspaceCase) -> None:
    st.subheader("Export this review")
    content = review_export_content(case)
    st.caption(
        f"PDF/Word revision label: **{case.revision_label}** (internal index "
        f"{case.revision.internal_document_index})"
    )
    st.download_button(
        "Download review report — PDF",
        pdf_bytes(content),
        file_name="workspace-review.pdf",
        mime="application/pdf",
    )
    st.download_button(
        "Download review report — Word",
        docx_bytes(content),
        file_name="workspace-review.docx",
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


st.set_page_config(page_title=f"SOWSprint.ai — {PAGE_TITLE}", layout="wide")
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

st.caption(f"Signed in as **{identity.label}** ({identity.role or 'account'}).")
try:
    service = WorkspaceService(config)
    runs = service.runs()
except WorkspaceStoreError as exc:
    st.error(f"The configured Scenario B runs store is unavailable: {exc}")
    st.stop()

if not runs:
    st.info(
        "No Scenario B revision is available in the configured store. Point SOWSPRINT_WORKSPACE_* at "
        "an isolated workspace copy (see scripts/phase515c_workspace_setup.py) or the Scenario B store."
    )
    st.stop()

run_labels = {run.run_id: f"{run.title} · latest {run.latest_label}" for run in runs}
run_id = st.selectbox(
    "Run", list(run_labels), format_func=lambda value: run_labels[value], key="workspace_run"
)
case = service.case(run_id)
if case is None:
    st.info("This run has no saved revision to review.")
    st.stop()

_stale_decisions(case)
_status_card(case)
_backend_columns(case)
_gate_panel(case)
_clarifications_panel(case)
_findings_panel(case)
_decision_panel(service, case, identity.username, identity.role)
_provisioning_panel(service, case, identity.username, identity.role)
_history_panel(service, case)
_export_panel(case)
