"""Persistent application shell for the demo: navigation, workspace context and user identity.

The current **Scenario B Workspace** and the fictional **Northwind demo fixtures** are deliberately
separate groups so a business user cannot mistake a demo case ("Customer Analytics Platform —
Revision 2") for the current case.  Streamlit renders a sidebar as a collapsible interactive
drawer on narrow screens, so this is the real mobile navigation (no demonstration block). In the
multipage demo the entries are page links; when a page runs standalone (the audit page can), the
links degrade to plain labels instead of failing.
"""

from __future__ import annotations

import streamlit as st

try:
    from workspace_auth import render_identity_control
except ModuleNotFoundError:  # imported as ``demo.navigation`` without demo/ on sys.path
    from demo.workspace_auth import render_identity_control

#: Current Scenario B route (the only review & approval route for the real case).
WORKSPACE_PAGES = (
    ("Contract Workspace", "pages/1_Contract_Workspace.py"),
    ("Scenario B — review & approval", "pages/6_Run_Approval.py"),
    ("Clarifications", "pages/7_Clarifications.py"),
)

#: Fictional Northwind demo fixtures.  Explicitly labelled so they cannot look like the current case.
DEMO_PAGES = (
    ("Cases (demo fixtures)", "pages/3_Cases.py"),
    ("Review & approval (demo fixtures)", "pages/5_Review_Approval.py"),
    ("Delivery plan (demo fixtures)", "pages/4_Delivery_Plan.py"),
    ("Draft a SOW", "streamlit_app.py"),
    ("Audit a contract", "pages/2_Audit_an_Existing_Contract.py"),
)

PAGES = WORKSPACE_PAGES + DEMO_PAGES


def _page_link(label: str, target: str, current: str) -> None:
    if label == current:
        st.markdown(f"**{label}**")
        return
    try:
        st.page_link(target, label=label)
    except Exception:  # standalone page: keep the shell label without a dead link
        st.markdown(f"- {label}")


def render_sidebar(current: str) -> None:
    with st.sidebar:
        st.markdown("### SOWSprint.ai")
        st.caption("Current Scenario B case — isolated Workspace")
        for label, target in WORKSPACE_PAGES:
            _page_link(label, target, current)
        st.divider()
        st.caption("Demo fixtures — fictional Northwind cases, not the current Scenario B case")
        for label, target in DEMO_PAGES:
            _page_link(label, target, current)
        st.divider()
        st.caption("Experimental preview")
    render_identity_control()
