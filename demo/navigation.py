"""Persistent application shell for the demo: navigation, workspace context and user identity.

Streamlit renders a sidebar as a collapsible interactive drawer on narrow screens, so this is the real mobile
navigation (no demonstration block). In the multipage demo the entries are page links; when a page runs
standalone (the audit page can), the links degrade to plain labels instead of failing.
"""

from __future__ import annotations

import streamlit as st

PAGES = (
    ("Contract Workspace", "pages/1_Contract_Workspace.py"),
    ("Cases", "pages/1_Contract_Workspace.py#cases"),
    ("Reference library", "pages/2_Audit_an_Existing_Contract.py"),
    ("Draft a SOW", "streamlit_app.py"),
    ("Audit a contract", "pages/2_Audit_an_Existing_Contract.py"),
)


def render_sidebar(current: str) -> None:
    with st.sidebar:
        st.markdown("### SOWSprint.ai")
        st.caption("Northwind Logistics · Contract Workspace")
        for label, target in PAGES:
            if label == current:
                st.markdown(f"**{label}**")
                continue
            try:
                target_path, _, _anchor = target.partition("#")
                if _anchor:
                    st.caption(f"— {label}")
                else:
                    st.page_link(target_path, label=label)
            except Exception:  # standalone page: keep the shell label without a dead link
                st.markdown(f"- {label}")
        st.divider()
        st.caption("Maya Chen · Contract Manager")
        st.caption("Experimental preview")
