"""Review & approval — implemented from the single demonstration dataset (UX-02).

Separate columns for the automated assessment, the reviewer decision and the workflow status. Approval follows
`approval_allowed`: it is unavailable while any finding is outstanding, applies to the exact revision, and is never
available for a contract audit.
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

from sowsprint.demo_data import CASES, FINDINGS, PRIOR_APPROVALS, WORKSPACE  # noqa: E402
from sowsprint.review.decisions import ACTIONS, ReviewerDecisions  # noqa: E402
from sowsprint.review.workflow import (  # noqa: E402
    ApprovalLedger,
    CorrectionResolutions,
    approval_allowed,
    summarise_workflow,
)

DECISION_LABELS = {
    "confirm_finding": "Finding confirmed",
    "request_correction": "Correction requested",
    "refer_to_specialist": "Referred to specialist",
    "dismiss_with_reason": "Dismissed with reason",
    "mark_reviewed_with_reason": "Reviewed with justification",
}
from sowsprint.workspace.config import get_workspace_config  # noqa: E402
from sowsprint.workspace.service import WorkspaceService  # noqa: E402

DECISIONS_DB = get_workspace_config().review_db


st.set_page_config(page_title="SOWSprint.ai — Review & approval", layout="wide")
render_sidebar("Review & approval (demo fixtures)")

st.title("Review & approval — demo fixtures")
st.caption(
    "Fictional Northwind Logistics demonstration fixtures. The current Scenario B case is shown "
    "first and has its own review screen; this page never presents a demo case as the current case."
)

with st.container(border=True):
    st.markdown("### Current Scenario B case — not a demo fixture")
    st.caption(
        "The current Scenario B contract is reviewed on its own screen. The Northwind case below "
        "is a fictional demonstration fixture and is unrelated to it."
    )
    try:
        workspace_service = WorkspaceService(get_workspace_config())
        workspace_runs = workspace_service.runs()
        current_case = (
            workspace_service.case(workspace_runs[0].run_id) if workspace_runs else None
        )
    except Exception as exc:
        current_case = None
        st.caption(f"The Scenario B workspace store is unavailable ({type(exc).__name__}).")
    if current_case is not None:
        st.markdown(f"**{current_case.revision.title}** — {current_case.revision_label}")
        st.caption(
            f"{current_case.business_status} · {len(current_case.open_clarifications)} open "
            f"question(s) · {len(current_case.revision.findings or [])} finding(s)"
        )
        st.page_link(
            "pages/6_Run_Approval.py",
            label="Open Scenario B — review & approval",
            query_params={"run": current_case.run_id},
        )
    else:
        st.caption("No Scenario B revision is available in the configured Workspace store.")

st.markdown("### Demo fixture selection — fictional Northwind Logistics case")
st.caption(f"{WORKSPACE} · demo fixture")
st.caption(
    "Demonstration dataset (fictional cases). Review decisions and approvals are recorded under the "
    "signed-in identity in the configured Workspace review ledger — never a hard-coded reviewer."
)
sow_cases = [c for c in CASES if c["workflow"] == "Draft a Statement of Work"]
labels = {c["id"]: f"{c['title']} — {c['revision']}" for c in sow_cases}
choice = st.selectbox("Statement of Work case", list(labels), format_func=lambda cid: labels[cid])
case = next(c for c in sow_cases if c["id"] == choice)
findings = FINDINGS[choice]

store = ReviewerDecisions(DECISIONS_DB)
res_store = CorrectionResolutions(DECISIONS_DB)
approval_ledger = ApprovalLedger(DECISIONS_DB)
persisted = {d.finding_id: d for d in store.for_review(case["run_id"], revision=case["digest"])}
actions = {f["id"]: f["action"] for f in findings if f["action"]}
resolutions = {f["id"]: f["resolution"] for f in findings if f["resolution"]}
for finding_id, decision in persisted.items():
    actions[finding_id] = decision.action
resolutions.update(res_store.for_review(case["run_id"], revision=case["digest"]))
summary = summarise_workflow(finding_ids=[f["id"] for f in findings], decisions=actions, resolutions=resolutions)
allowed, reason = approval_allowed(summary, workflow="sow_draft", approved_revision="", current_revision=case["revision"])

recorded_approvals = [(rev, who, when) for rev, who, when in approval_ledger.approvals(case["run_id"])]
prior = PRIOR_APPROVALS.get(choice)
if prior:
    recorded_approvals.append((prior["digest"], prior["reviewer"], prior["revision"]))
current_approved = any(rev == case["digest"] for rev, _, _ in recorded_approvals)
stale_approvals = [label or rev for rev, _, label in recorded_approvals if rev != case["digest"]]



identity = current_identity()
if identity is None:
    st.subheader("Sign in to review")
    render_sign_in(
        key="workspace_review_approval_login",
        intro="Sign in with the deployment's existing account configuration to record decisions.",
    )
    st.stop()

if stale_approvals:
    st.warning(
        "Approval for " + ", ".join(sorted(set(stale_approvals))) + " is no longer valid for "
        + case["revision"] + ": the document changed. Approve this revision again."
    )

if summary.total_outstanding:
    st.warning(f"{summary.total_outstanding} finding(s) require action. Approval is available when no findings are outstanding.")
else:
    st.success(f"Review complete — all {len(findings)} findings are resolved for this revision.")

cols = st.columns(4)
cols[0].metric("Awaiting reviewer decision", summary.counts["awaiting_decision"])
cols[1].metric("Awaiting correction", summary.counts["awaiting_correction"])
cols[2].metric("Resolved findings", summary.counts["resolved"])
cols[3].metric("Total outstanding", summary.counts["outstanding"])

left, right = st.columns([7, 3])
with left:
    st.subheader("Findings and decisions")
    for finding in findings:
        with st.container(border=True):
            st.markdown(f"**{finding['id']} · {finding['claim']}** — § {finding['section']}")
            c1, c2, c3 = st.columns(3)
            c1.markdown(f"Automated assessment  \n**{finding['assessment'].replace('_', ' ').capitalize()}**")
            recorded = persisted.get(finding["id"])
            decision_text = DECISION_LABELS.get(recorded.action, recorded.action) if recorded else finding["decision"]
            if recorded and recorded.reason:
                decision_text += f" — {recorded.reason}"
            c2.markdown(f"Reviewer decision  \n**{decision_text}**")
            if summary.resolved and finding["id"] in summary.resolved:
                effective_status = "Resolved"
            elif finding["id"] in summary.awaiting_correction:
                effective_status = "Awaiting correction"
            else:
                effective_status = "Awaiting reviewer decision"
            c3.markdown(f"Workflow status  \n**{effective_status}**")
            if finding["justification"]:
                st.caption(f"Recorded justification: {finding['justification']}")
with right:
    st.subheader("Approval")
    if summary.total_outstanding:
        if st.button("Resolve remaining findings", type="primary"):
            st.info("Every finding needs a recorded decision; corrections stay open until verified or covered by an authorised exception.")
    else:
        if current_approved:
            st.success(f"Approved for {case['revision']}.")
        elif st.button("Approve this revision", type="primary"):
            approval_ledger.record(review_id=case["run_id"], revision=case["digest"],
                                   reviewer=identity.username)
            st.rerun()
    if not allowed:
        st.error(f"Approval unavailable — {reason}.")
    st.caption("Approval applies to this revision only. A contract audit is never approved.")

st.divider()
st.subheader("Record a reviewer decision")
with st.form("reviewer_decision"):
    finding_id = st.selectbox("Finding", [f["id"] for f in findings])
    action = st.selectbox("Decision", list(ACTIONS), format_func=lambda a: DECISION_LABELS.get(a, a))
    reason = st.text_input("Reason or justification")
    submitted = st.form_submit_button("Record decision")
if submitted:
    try:
        store.record(review_id=case["run_id"], finding_id=finding_id, revision=case["digest"],
                     reviewer=identity.username, action=action, reason=reason)
    except ValueError as exc:
        st.error(f"The decision was not recorded: {exc}")
    else:
        st.success("Decision recorded for this revision.")
        st.rerun()

awaiting_corrections = [f["id"] for f in findings
                        if actions.get(f["id"]) == "request_correction" and f["id"] not in resolutions]
if awaiting_corrections:
    st.subheader("Correction outcomes")
    with st.form("correction_outcome"):
        corr_finding = st.selectbox("Finding awaiting correction", awaiting_corrections)
        corr_kind = st.selectbox("Outcome", ["verified", "exception"])
        corr_justification = st.text_input("Justification (required for an exception)")
        corr_submitted = st.form_submit_button("Record correction outcome")
    if corr_submitted:
        try:
            res_store.record(review_id=case["run_id"], finding_id=corr_finding, revision=case["digest"],
                             kind=corr_kind, reviewer=identity.username,
                             justification=corr_justification)
        except ValueError as exc:
            st.error(f"The outcome was not recorded: {exc}")
        else:
            st.success("Correction outcome recorded for this revision.")
            st.rerun()
