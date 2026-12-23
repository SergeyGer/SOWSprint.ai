"""Workspace — clarification questions that block commercial/organisational terms (Phase 5.1 P1.1)."""

from __future__ import annotations

import pathlib
import sys

import streamlit as st

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from demo.navigation import render_sidebar  # noqa: E402

from sowsprint.review.clarification_workflow import ClarificationStore  # noqa: E402

st.set_page_config(page_title="SOWSprint.ai — Clarifications", page_icon="💬", layout="wide")
render_sidebar("Clarifications")
st.title("Clarifications")
st.caption(
    "Questions the contract cannot answer on its own. The system never invents prices, payment terms, requisites "
    "or obligations of the parties; your answers are stored verbatim and become requirements for the next revision."
)

store = ClarificationStore()
open_requests = store.all_open()
if not open_requests:
    st.info("No open clarification questions. New questions appear here when an audit finds missing commercial or "
            "organisational data, or a contradiction that needs the customer's decision.")

for request in open_requests:
    with st.container(border=True):
        st.subheader(f"{request.location or 'Document'} — {request.category.replace('_', ' ')}")
        st.markdown(f"**Question:** {request.question}")
        st.caption(f"Why: {request.why} · run {request.run_id}")
        with st.form(key=f"clarification-{request.request_id}"):
            answer = st.text_area("Your answer", key=f"answer-{request.request_id}",
                                  placeholder="State the commercial or organisational term in your own words.")
            author = st.text_input("Your name", value="Maya Chen", key=f"author-{request.request_id}")
            if st.form_submit_button("Save answer"):
                try:
                    updated = store.answer(request.request_id, answer, answered_by=author)
                    st.success("Answer saved verbatim. It will be used as a requirement for the next revision.")
                    st.session_state["last_answered_run"] = updated.run_id
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

answered_runs = store.answered_run_ids()
if answered_runs:
    st.divider()
    st.subheader("Answered clarifications — requirements addendum")
    selected = st.selectbox("Run", answered_runs)
    addendum = store.requirements_addendum(selected)
    st.text_area("Requirements addendum (verbatim customer answers)", addendum, height=180)
    st.caption(
        "The next revision must include this addendum: create the revision, regenerate the affected clauses only, "
        "and run a fresh audit. Until then approval and publication stay blocked."
    )
