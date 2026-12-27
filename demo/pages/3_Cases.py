"""Cases — the implemented case list, rendered from the single demonstration dataset (UX-03).

Automated findings and outstanding human actions are separate columns; owners and roles are the named fictional
people from `demo_data`; summary indicators are derived from the same records and filter with the list.
"""

from __future__ import annotations

import pathlib
import sys

import streamlit as st

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "demo"))

from navigation import render_sidebar  # noqa: E402

from sowsprint.demo_data import PEOPLE, WORKSPACE, case_summaries  # noqa: E402
from sowsprint.demo_data import REVIEWER as DEMO_REVIEWER  # noqa: E402
from sowsprint.workspace.config import get_workspace_config  # noqa: E402
from sowsprint.workspace.service import WorkspaceService  # noqa: E402

st.set_page_config(page_title="SOWSprint.ai — Cases", layout="wide")
render_sidebar("Cases (demo fixtures)")
st.title("Cases")
st.caption(f"{WORKSPACE}")

rows = case_summaries()
requiring = sum(1 for r in rows if r["outstanding"] > 0)
awaiting_review = sum(1 for r in rows if r["status"] == "Ready for approval")
completed = sum(1 for r in rows if r["status"] == "Review complete")

cols = st.columns(4)
cols[0].metric("Requires attention", requiring)
cols[1].metric("Awaiting review", awaiting_review)
cols[2].metric("Completed", completed)
cols[3].metric("Total cases", len(rows))

with st.container(border=True):
    st.subheader("Current Scenario B case")
    st.caption(
        "The real Scenario B review contour. This is the only current case; the Northwind rows "
        "below are clearly labelled fictional demo fixtures."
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
        st.markdown(f"**{current_case.revision.title}**")
        st.caption(
            f"{current_case.revision_label} · {current_case.business_status} · "
            f"{len(current_case.open_clarifications)} open question(s) · "
            f"{len(current_case.revision.findings or [])} finding(s)"
        )
        link_cols = st.columns(2)
        with link_cols[0]:
            st.page_link(
                "pages/6_Run_Approval.py",
                label="Open the current Scenario B case",
                query_params={"run": current_case.run_id},
            )
        with link_cols[1]:
            st.page_link(
                "pages/7_Clarifications.py",
                label="Answer this case's questions",
                query_params={"run": current_case.run_id},
            )
    else:
        st.caption("No Scenario B revision is available in the configured Workspace store.")

if st.button("New case", type="primary"):
    st.info("A new case starts from a brief or a sample contract in this demonstration.")

st.subheader("Demo fixtures — fictional Northwind Logistics cases")
st.caption(
    "These demonstration cases are not the current Scenario B case and are unrelated to it."
)
workflows = sorted({r["workflow"] for r in rows})
statuses = ["Requires attention", "Awaiting review", "Review complete"]
search_col, flow_col, status_col, assign_col = st.columns([2, 1, 1, 1])
query = search_col.text_input("Search cases", placeholder="Customer, title or owner")
workflow = flow_col.selectbox("Workflow", ["All workflows", *workflows])
status_filter = status_col.selectbox("Workflow status", ["All statuses", *statuses])
assigned = assign_col.checkbox("Assigned to me")

filtered = []
for row in rows:
    if query and query.lower() not in f"{row['title']} {row['owner']}".lower():
        continue
    if workflow != "All workflows" and row["workflow"] != workflow:
        continue
    if status_filter == "Requires attention" and row["outstanding"] == 0:
        continue
    if status_filter in ("Awaiting review", "Review complete") and row["status"] != status_filter:
        continue
    if assigned and row["assigned_to"] != DEMO_REVIEWER:
        continue
    filtered.append(row)

st.caption(f"Showing {len(filtered)} of {len(rows)} cases")
for row in filtered:
    with st.container(border=True):
        head, status_badge = st.columns([3, 1])
        head.markdown(f"**{row['title']}**  ")
        head.caption(f"{row['revision']} · {row['workflow']} · Owner: {row['owner']} ({PEOPLE[row['owner']]})")
        status_badge.markdown(f"**{row['status']}**")
        counts = row["counts"]
        st.markdown(
            f"Automated findings: **{counts['contradicted']} contradiction · {counts['manual_review']} manual "
            f"review · {counts['supported']} supported**  "
        )
        st.markdown(
            f"Outstanding action: **{row['outstanding_action']}**"
            + (f" (assigned to {row['assigned_to']}, {PEOPLE[row['assigned_to']]})" if row["outstanding"] else "")
        )
