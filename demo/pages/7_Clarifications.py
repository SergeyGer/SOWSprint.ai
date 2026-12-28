"""Workspace — clarification questions that block commercial/organisational terms (Phase 5.1 P1.1).

Phase 5.17 UAT remediation: the page is filtered to one Scenario B case through ``?run=...``; the
single server-side write path is :meth:`WorkspaceService.answer_clarification`, which enforces
``answer_clarifications`` (Reviewer / Approver only — Viewer is read-only).  A read-only snapshot
copy removes the save form and points at the working Workspace form.  Every question and answer
shows the clause/appendix it relates to, and questions about the same payment milestone are linked.
"""

from __future__ import annotations

import pathlib
import sys
from urllib.parse import urlsplit

import streamlit as st

ROOT = pathlib.Path(__file__).resolve().parents[2]
for entry in (ROOT / "src", ROOT / "demo", ROOT):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from navigation import render_sidebar  # noqa: E402
from workspace_auth import (  # noqa: E402
    current_identity,
    current_session_token,
    render_sign_in,
)

from sowsprint.workspace.clarification_context import (  # noqa: E402
    location_context,
    payment_topics,
    related_questions,
)
from sowsprint.workspace.config import get_workspace_config  # noqa: E402
from sowsprint.workspace.insights import clarification_decision_mapping  # noqa: E402
from sowsprint.workspace.roles import WorkspacePermission, has_permission  # noqa: E402
from sowsprint.workspace.service import WorkspaceService  # noqa: E402

st.set_page_config(
    page_title="SOWSprint.ai — Clarifications", page_icon="💬", layout="wide"
)
render_sidebar("Clarifications")
st.title("Clarifications")
st.caption(
    "Questions the contract cannot answer on its own. The system never invents prices, payment "
    "terms, requisites or obligations of the parties; your answers are stored verbatim and become "
    "requirements for the next revision."
)

config = get_workspace_config()
if config.synthetic:
    st.warning(
        "**SYNTHETIC TEST STATE** — this clarification store is an isolated demonstration copy; "
        "answers recorded here are not real customer instructions."
    )

identity = current_identity()
if identity is None:
    st.subheader("Sign in to answer")
    render_sign_in(
        key="workspace_clarifications_login",
        intro="Sign in with the deployment's existing account configuration to answer a clarification.",
    )
    st.stop()

service = WorkspaceService(config)
session_token = current_session_token()
can_answer = has_permission(identity.role, WorkspacePermission.ANSWER_CLARIFICATIONS)
writable, read_only_reason = service.clarification_write_status()

selected_run = str(st.query_params.get("run") or "").strip()

# Read-only history through the service reader: visiting this page must never migrate or modify
# any working clarification store (P1-06's applied_revision column is added only when an answer
# is actually saved through WorkspaceService.answer_clarification).
all_rows, history_error = service.clarification_history()
if history_error:
    st.warning(f"Clarification store: {history_error}")
open_rows: list[dict] = []
closed_by_run: dict[str, list[dict]] = {}
for row in all_rows:
    if str(row.get("status") or "").strip().lower() in {"open", "partially_answered"}:
        open_rows.append(row)
    else:
        closed_by_run.setdefault(str(row.get("run_id") or ""), []).append(row)
answered_runs = sorted(closed_by_run)

open_by_run: dict[str, list[dict]] = {}
for row in open_rows:
    open_by_run.setdefault(str(row.get("run_id") or ""), []).append(row)

saved_message = st.session_state.pop("clarification_saved_message", "")
if saved_message:
    st.success(saved_message)

if selected_run:
    st.info(
        "Showing clarification questions for this Scenario B case only. "
        "Use the link below to return to its review and approval screen."
    )
    st.page_link(
        "pages/6_Run_Approval.py",
        label="Back to this case — review & approval",
        query_params={"run": selected_run},
    )
    run_ids = [selected_run]
else:
    st.caption(
        "Showing all runs. Open a case from 'Scenario B — review & approval' to filter this page "
        "to one case and its questions."
    )
    run_ids = sorted(set(open_by_run) | (set(closed_by_run) if closed_by_run else set()))

if not can_answer:
    st.info(
        "Your Viewer role is read-only on clarifications: you can read the questions and answers "
        "but cannot save an answer. Answering clarifications requires the Reviewer or Approver role."
    )
if not writable:
    st.warning(read_only_reason)
    working_url = config.working_form_url()
    if working_url:
        parsed = urlsplit(working_url)
        if parsed.scheme in {"http", "https"} and parsed.hostname in {
            "127.0.0.1",
            "localhost",
            "::1",
        }:
            st.link_button("Open the working clarification form", working_url)
        else:
            st.caption(
                "The configured working-form URL is not a loopback address, so it is not shown "
                "as a link. Open the working Workspace deployment directly."
            )
    else:
        st.caption(
            "Open the working Workspace deployment (not this read-only snapshot) to answer "
            "clarifications."
        )


def _request_technical_details(request: dict) -> None:
    with st.expander("Technical details — request id, status, provenance", expanded=False):
        st.caption(
            f"Internal request id `{request.get('request_id') or 'n/a'}` · status "
            f"`{request.get('status') or 'unknown'}` · source revision "
            f"{request.get('source_revision')} · applied revision "
            f"{request.get('applied_revision')} · origin "
            f"{request.get('origin') or 'not recorded'}"
        )


def _mapping_caption(request: dict) -> None:
    mapping = clarification_decision_mapping(request)
    if mapping:
        st.caption("Decision mapping: " + ", ".join(mapping))
    elif str(request.get("status") or "").lower() in {"open", "partially_answered"}:
        st.caption("Decision mapping: none yet — owner/customer input is still required")
    else:
        st.caption("Decision mapping: none recorded in this row")


def _question_card(
    index: int,
    request: dict,
    open_group: list[dict],
    document: dict,
    *,
    can_save: bool,
) -> None:
    context = location_context(document, str(request.get("location") or ""))
    topics = payment_topics(request)
    with st.container(border=True):
        st.markdown(f"#### Question {index} — {context['summary']}")
        st.caption(f"Location: {request.get('location') or 'not recorded'}")
        st.markdown(f"**Question:** {request.get('question') or ''}")
        if request.get("why"):
            st.caption(f"Why it matters: {request.get('why')}")
        if topics:
            st.caption("Payment / acceptance topic: " + ", ".join(topics))
        for other_index, shared in related_questions(open_group, index - 1):
            st.markdown(
                f"**Related — [Question {other_index + 1}](#clarification-question-{other_index + 1})** "
                f"asks about the same payment milestone ({', '.join(shared)})."
            )
        _mapping_caption(request)
        _request_technical_details(request)
        if not can_save:
            st.caption("Read-only: your role cannot save an answer.")
            return
        with st.form(key=f"clarification-{request.get('request_id')}"):
            answer = st.text_area(
                "Your answer",
                key=f"answer-{request.get('request_id')}",
                placeholder="State the commercial or organisational term in your own words.",
            )
            st.caption(f"Answering as **{identity.label}**.")
            if st.form_submit_button("Save answer"):
                try:
                    updated = service.answer_clarification(
                        str(request.get("request_id")),
                        answer,
                        actor_id=identity.username,
                        session_token=session_token,
                    )
                    st.session_state["clarification_saved_message"] = (
                        "Answer saved verbatim. It will be used as a requirement for the next "
                        "revision."
                    )
                    st.session_state["last_answered_run"] = updated.run_id
                    st.rerun()
                except Exception as exc:  # ValueError, KeyError, permission or read-only refusal
                    st.error(str(exc))


total_open = 0
for run_id in run_ids:
    open_group = open_by_run.get(run_id, [])
    closed_group = closed_by_run.get(run_id, [])
    if not open_group and not closed_group:
        continue
    case = service.case(run_id)
    document = (
        case.revision.document if case is not None and isinstance(case.revision.document, dict) else {}
    )
    title = case.revision.title if case is not None else run_id
    label = case.revision_label if case is not None else ""
    with st.container(border=True):
        st.markdown(f"**{title}**")
        if label:
            st.caption(f"{label} · {len(open_group)} open question(s) · {len(closed_group)} answered")
        if selected_run:
            st.page_link(
                "pages/6_Run_Approval.py",
                label="Open this case's review & approval",
                query_params={"run": run_id},
            )
    if open_group:
        total_open += len(open_group)
        st.markdown(f"**Open questions ({len(open_group)})**")
        for index, request in enumerate(open_group, start=1):
            st.markdown(
                f'<a id="clarification-question-{index}"></a>',
                unsafe_allow_html=True,
            )
            _question_card(
                index,
                request,
                open_group,
                document,
                can_save=bool(can_answer and writable),
            )
    elif selected_run:
        st.info(
            "No open clarification questions for this case. Answered questions are kept below "
            "for the decision history."
        )
    if closed_group:
        with st.expander(
            f"Answered clarifications — requirements addendum ({len(closed_group)})",
            expanded=False,
        ):
            for index, request in enumerate(closed_group, start=1):
                context = location_context(document, str(request.get("location") or ""))
                with st.container(border=True):
                    st.markdown(f"**Answered {index} — {context['summary']}**")
                    st.caption(f"Location: {request.get('location') or 'not recorded'}")
                    st.markdown(f"**Question:** {request.get('question') or ''}")
                    st.markdown(
                        f"**Answer:** {request.get('answer') or '_No answer text recorded._'}"
                    )
                    st.caption(
                        f"Answered by {request.get('answered_by') or 'not recorded'} · "
                        f"answered at {request.get('answered_at') or 'not recorded'}"
                    )
                    _mapping_caption(request)
                    _request_technical_details(request)

if not selected_run and not total_open:
    st.info(
        "No open clarification questions. New questions appear here when an audit finds missing "
        "commercial or organisational data, or a contradiction that needs the customer's decision."
    )

if answered_runs:
    st.divider()
    st.subheader("Requirements addendum (verbatim customer answers)")
    addendum_runs = (
        [selected_run]
        if selected_run and selected_run in answered_runs
        else ([] if selected_run else answered_runs)
    )
    if addendum_runs:
        selected = (
            addendum_runs[0] if len(addendum_runs) == 1 else st.selectbox("Run", addendum_runs)
        )
        answered_rows = [
            row
            for row in closed_by_run.get(selected, [])
            if str(row.get("status") or "").strip().lower() == "answered"
        ]
        addendum_lines = [
            "Customer clarifications (verbatim answers; no terms were inferred):"
        ]
        for row in answered_rows:
            addendum_lines.append(
                f"- [{row.get('location') or ''}] {row.get('question') or ''} "
                f"(source revision {row.get('source_revision')})\n"
                f"  Customer answer: {row.get('answer') or ''}"
            )
        addendum = "\n".join(addendum_lines) if answered_rows else ""
        st.text_area("Requirements addendum", addendum, height=180)
        st.caption(
            "The next revision must include this addendum: create the revision, regenerate the "
            "affected clauses only, and run a fresh audit. Until then approval and publication stay "
            "blocked."
        )
