"""Run approval — the Workspace view of a real run waiting for a reviewer decision (#266).

Reads the run store: the revision saved before the approval interrupt, its snapshot digest and the audit report.
Reviewer decisions, correction outcomes and the final approval are written under the pair the publication path
looks up -- (run_id, digest). The publication status comes from `workspace_review_state`, so the page and the
approval node share one rule.
"""

from __future__ import annotations

import pathlib
import sys

import streamlit as st

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "demo"))

from navigation import render_sidebar  # noqa: E402

from sowsprint.cases import pending_approval_cases  # noqa: E402
from sowsprint.provisioning import ProvisioningLedger  # noqa: E402
from sowsprint.review.decisions import ACTIONS, ReviewerDecisions  # noqa: E402
from sowsprint.review.report import ExportRow, build_export, docx_bytes, pdf_bytes  # noqa: E402
from sowsprint.review.sow_review import workspace_review_state  # noqa: E402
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
DB = ROOT / "data" / "review_workflow.db"
RUNS = ROOT / "data" / "runs.db"

st.set_page_config(page_title="SOWSprint.ai — Run approval", layout="wide")
render_sidebar("Run approvals")
st.title("Runs awaiting approval")
st.caption("Review the findings of a generated Statement of Work, record decisions and approve this revision.")

cases = pending_approval_cases(RUNS)
if not cases:
    st.info(
        "No run is waiting for approval with a saved revision. Start a draft in the conversational interface; "
        "the revision is saved before the approval request and appears here."
    )
    st.stop()

labels = {c["run_id"]: f"{c['title'][:70]} — {c['revision']} · {c['run_id']}" for c in cases}
run_id = st.selectbox("Run", list(labels), format_func=lambda rid: labels[rid])
case = next(c for c in cases if c["run_id"] == run_id)
revision = case["digest"]
raw_findings = (case.get("critique") or {}).get("findings") or []
finding_ids = [f"F-{i}" for i in range(1, len(raw_findings) + 1)]

store = ReviewerDecisions(DB)
res_store = CorrectionResolutions(DB)
approval_ledger = ApprovalLedger(DB)
persisted = {d.finding_id: d for d in store.for_review(run_id, revision=revision)}
actions = {fid: d.action for fid, d in persisted.items()}
resolutions = res_store.for_review(run_id, revision=revision)
summary = summarise_workflow(finding_ids=finding_ids, decisions=actions, resolutions=resolutions)
review_outstanding = workspace_review_state(decisions_path=DB, approvals_path=DB, review_id=run_id,
                                            revision=revision, critique=case.get("critique"))
allowed, reason = approval_allowed(summary, workflow="sow_draft", approved_revision="",
                                   current_revision=revision)

st.caption(f"Customer context is preserved from the run: **{case['title'][:60]}** · digest `{revision}`")
cols = st.columns(4)
cols[0].metric("Awaiting reviewer decision", summary.counts["awaiting_decision"])
cols[1].metric("Awaiting correction", summary.counts["awaiting_correction"])
cols[2].metric("Resolved findings", summary.counts["resolved"])
cols[3].metric("Total outstanding", summary.counts["outstanding"])

if review_outstanding == 0:
    st.success("Publication eligible — every finding is resolved and this revision is approved.")
elif summary.total_outstanding:
    st.warning(f"{summary.total_outstanding} finding(s) require action. Publication is blocked until they are resolved and this revision is approved.")
else:
    st.info("Review complete — record the approval for this revision to make publication eligible.")

st.subheader("Findings — automated assessment, reviewer decision and workflow status")
for index, raw in enumerate(raw_findings):
    fid = finding_ids[index]
    decision = persisted.get(fid)
    if fid in summary.resolved:
        status = "Resolved"
    elif fid in summary.awaiting_correction:
        status = "Awaiting correction"
    else:
        status = "Awaiting reviewer decision"
    decision_text = DECISION_LABELS.get(decision.action, decision.action) if decision else "Not decided"
    if decision and decision.reason:
        decision_text += f" — {decision.reason}"
    with st.container(border=True):
        st.markdown(f"**{fid}** — {str(raw.get('description') or raw.get('claim') or '')[:200]}")
        c1, c2, c3 = st.columns(3)
        c1.markdown(f"Automated assessment  \n**{str(raw.get('severity') or raw.get('category') or 'see report').capitalize()}**")
        c2.markdown(f"Reviewer decision  \n**{decision_text}**")
        c3.markdown(f"Workflow status  \n**{status}**")

with st.form("run_decision"):
    finding_id = st.selectbox("Finding", finding_ids)
    action = st.selectbox("Decision", list(ACTIONS), format_func=lambda a: DECISION_LABELS.get(a, a))
    reviewer = st.text_input("Reviewer name", placeholder="e.g. Maya Chen")
    reason = st.text_input("Reason or justification")
    if st.form_submit_button("Record decision"):
        try:
            store.record(review_id=run_id, finding_id=finding_id, revision=revision,
                         reviewer=reviewer.strip(), action=action, reason=reason)
        except ValueError as exc:
            st.error(f"The decision was not recorded: {exc}")
        else:
            st.rerun()

if summary.awaiting_correction:
    with st.form("run_correction"):
        corr_finding = st.selectbox("Finding awaiting correction", list(summary.awaiting_correction))
        corr_kind = st.selectbox("Outcome", ["verified", "exception"])
        corr_reviewer = st.text_input("Reviewer name", key="run_corr_reviewer")
        corr_just = st.text_input("Justification (required for an exception)")
        if st.form_submit_button("Record correction outcome"):
            try:
                res_store.record(review_id=run_id, finding_id=corr_finding, revision=revision,
                                 kind=corr_kind, reviewer=corr_reviewer.strip(), justification=corr_just)
            except ValueError as exc:
                st.error(f"The outcome was not recorded: {exc}")
            else:
                st.rerun()

approved_current = any(rev == revision for rev, _, _ in approval_ledger.approvals(run_id))
if approved_current:
    st.success(f"Approved for this revision (`{revision}`).")
elif summary.total_outstanding == 0:
    if st.button("Approve this revision", type="primary"):
        approval_ledger.record(review_id=run_id, revision=revision, reviewer="Maya Chen")
        st.rerun()
else:
    st.button("Approve this revision", disabled=True)
    st.caption(f"Approval unavailable — {reason}.")
st.caption("Approval applies to this revision only and never provisions external systems by itself.")

# Separate explicit provisioning confirmation (#298): approval says the revision is fit to publish; writing to
# external systems is a second, separate human action bound to the same revision.
PROVISIONING_DB = ROOT / "data" / "provisioning.db"
provisioning = ProvisioningLedger(PROVISIONING_DB)
confirmation = provisioning.latest(run_id, revision)
st.subheader("Provisioning")
st.caption("Approval never writes to external systems. Provisioning requires a separate confirmation for this revision.")
if confirmation:
    st.success(
        f"Provisioning confirmed for this revision by **{confirmation.reviewer}** "
        f"to {', '.join(confirmation.destinations)}."
    )
elif approved_current:
    with st.form("provisioning_confirmation"):
        destinations = st.multiselect("Destinations", ["Jira", "Notion"], default=["Jira", "Notion"])
        confirming = st.text_input("Confirming reviewer", placeholder="e.g. Maya Chen")
        agree = st.checkbox("I confirm provisioning of this revision to the selected external systems.")
        if st.form_submit_button("Confirm provisioning"):
            if not agree:
                st.error("Tick the confirmation box to confirm provisioning.")
            elif not confirming.strip():
                st.error("A named reviewer is required to confirm provisioning.")
            elif not destinations:
                st.error("Select at least one destination.")
            else:
                provisioning.confirm(run_id=run_id, revision=revision, reviewer=confirming.strip(),
                                     destinations=destinations)
                st.rerun()
else:
    st.info("Provisioning becomes available once this revision is approved.")

# Manager-facing export from the same records the page shows (UX-06).
export_rows = []
for index, raw in enumerate(raw_findings):
    fid = finding_ids[index]
    decision = persisted.get(fid)
    action = decision.action if decision else None
    status = ("Resolved" if fid in summary.resolved
              else "Awaiting correction" if fid in summary.awaiting_correction
              else "Awaiting reviewer decision")
    decision_text = DECISION_LABELS.get(action, action) if action else "Not decided"
    if decision:
        decision_text += f" ({decision.reviewer})"
        if decision.reason:
            decision_text += f" — justification: {decision.reason}"
    export_rows.append(
        ExportRow(fid, str(raw.get("description") or raw.get("claim") or "")[:200],
                  str(raw.get("severity") or raw.get("category") or "see report"), decision_text, status)
    )
export_content = build_export(
    customer="Northwind Logistics",
    document=case["title"],
    revision=revision,
    workflow="sow_draft",
    approved=approved_current,
    rows=export_rows,
    outstanding=summary.counts["outstanding"],
    limitations=list((case.get("critique") or {}).get("limitations") or []),
)
st.subheader("Export")
export_word = "Approved" if approved_current else ("Completed" if summary.counts["outstanding"] == 0 else "Draft")
st.download_button(f"Download {export_word} review — PDF", pdf_bytes(export_content),
                   file_name="review-report.pdf", mime="application/pdf")
st.download_button(f"Download {export_word} review — Word", docx_bytes(export_content),
                   file_name="review-report.docx",
                   mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
