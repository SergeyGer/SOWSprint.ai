"""Contract Workspace — the Home page of the public demo.

Two equal primary journeys, human-readable names, and a management summary derived from the real run store
(`case_summary`); no illustrative statistics. Experimental preview status is stated on the page.
"""

from __future__ import annotations

import pathlib
import sys

import streamlit as st

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "demo"))

from navigation import render_sidebar  # noqa: E402

from sowsprint.cases import case_summary, recent_cases  # noqa: E402
from sowsprint.workspace.config import get_workspace_config  # noqa: E402

st.set_page_config(page_title="SOWSprint.ai — Contract Workspace", layout="wide")
render_sidebar("Contract Workspace")
st.title("Contract Workspace")
st.caption(
    "Experimental preview. Automated findings assist human review; nothing here is auto-approved, and the "
    "verification acceptance criteria for this release have not been satisfied."
)

left, right = st.columns(2)
with left, st.container(border=True):
    st.subheader("Draft a Statement of Work")
    st.write("Turn a client brief into a statement of work, a delivery plan and a compliance audit.")
    st.page_link("streamlit_app.py", label="Draft a SOW →", icon="📝")
with right, st.container(border=True):
    st.subheader("Audit an Existing Contract")
    st.write("Review a sample contract against the approved reference documents; inspect each finding's evidence.")
    st.page_link("pages/2_Audit_an_Existing_Contract.py", label="Audit a contract →", icon="🔎")

workspace_config = get_workspace_config()
st.subheader("Management summary")
st.caption(
    "Counts are derived on every render from the configured Scenario B workspace run store "
    f"(`{workspace_config.runs_db}`), not the Scenario A working store."
)
summary = case_summary(workspace_config.runs_db)
cols = st.columns(4)
cols[0].metric("Active cases", summary["active"])
cols[1].metric("Cases awaiting review", summary["awaiting_review"])
cols[2].metric("Cases requiring action", summary["requiring_action"])
cols[3].metric("Completed reviews", summary["completed"])

st.subheader("Recent cases")
st.caption("The most recent case records, newest first.")
for case in recent_cases(workspace_config.runs_db, limit=5):
    st.markdown(f"- **{case['title']}** — {case['status']} · `{case['run_id']}` · {case['created_at'][:10]}")
