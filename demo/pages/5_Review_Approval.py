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

from sowsprint.demo_data import CASES, FINDINGS, PEOPLE, WORKSPACE  # noqa: E402
from sowsprint.review.workflow import approval_allowed, summarise_workflow  # noqa: E402

st.set_page_config(page_title="SOWSprint.ai — Review & approval", layout="wide")
render_sidebar("Review & approval")

sow_cases = [c for c in CASES if c["workflow"] == "Draft a Statement of Work"]
labels = {c["id"]: f"{c['title']} — {c['revision']}" for c in sow_cases}
choice = st.selectbox("Statement of Work case", list(labels), format_func=lambda cid: labels[cid])
case = next(c for c in sow_cases if c["id"] == choice)
findings = FINDINGS[choice]

actions = {f["id"]: f["action"] for f in findings if f["action"]}
resolutions = {f["id"]: f["resolution"] for f in findings if f["resolution"]}
summary = summarise_workflow(finding_ids=[f["id"] for f in findings], decisions=actions, resolutions=resolutions)
allowed, reason = approval_allowed(summary, workflow="sow_draft", approved_revision="", current_revision=case["revision"])

st.title("Review & approval")
st.caption(f"{WORKSPACE} · {case['title']} · {case['revision']}")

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
            c2.markdown(f"Reviewer decision  \n**{finding['decision']}**")
            c3.markdown(f"Workflow status  \n**{finding['status']}**")
            if finding["justification"]:
                st.caption(f"Recorded justification: {finding['justification']}")
with right:
    st.subheader("Approval")
    if summary.total_outstanding:
        if st.button("Resolve remaining findings", type="primary"):
            st.info("Every finding needs a recorded decision; corrections stay open until verified or covered by an authorised exception.")
    else:
        if st.button("Approve this revision", type="primary"):
            st.info("Approval records a human decision for this revision only and authorises no external action.")
    if not allowed:
        st.error(f"Approval unavailable — {reason}.")
    st.caption("Approval applies to this revision only. A contract audit is never approved.")
    st.caption("Owners: " + ", ".join(f"{name} ({role})" for name, role in PEOPLE.items()))
