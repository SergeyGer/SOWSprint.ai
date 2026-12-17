"""Reviewer Assistance demo: audit an existing contract (Journey B).

A small Streamlit page over the same `audit_contract` tool the MCP server exposes. It is deliberately
separate from the SOW demo: a reviewer opening this page already has a contract and wants the findings,
the evidence for each of them and the limitations — not a drafting workspace.

No credentials are required. Everything runs on the bundled synthetic corpus.
"""

from __future__ import annotations

import json
import pathlib
import sys
from dataclasses import asdict

import streamlit as st

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "demo"))

from navigation import render_sidebar  # noqa: E402

from sowsprint.corpus.synthetic import CUSTOMERS  # noqa: E402
from sowsprint.mcp.tools import ToolError, audit_contract  # noqa: E402
from sowsprint.review.decisions import ACTIONS, ReviewerDecisions  # noqa: E402
from sowsprint.review.report import ExportRow, build_export, docx_bytes, pdf_bytes  # noqa: E402
from sowsprint.review.workflow import (  # noqa: E402
    CorrectionResolutions,
    approval_allowed,
    document_revision,
    summarise_workflow,
)
from sowsprint.review_dto import ReviewView, build_review_view  # noqa: E402

CONTRACTS = {
    "DEMO-FIN master services agreement": ROOT / "data/customer_corpus/synthetic/DEMO-FIN/contracts/DEMO-FIN-ct-msa.md",
    "DEMO-FIN support services": ROOT / "data/customer_corpus/synthetic/DEMO-FIN/contracts/DEMO-FIN-ct-support.md",
    "DEMO-FIN hosting services": ROOT / "data/customer_corpus/synthetic/DEMO-FIN/contracts/DEMO-FIN-ct-hosting.md",
    "DEMO-FIN professional services": ROOT / "data/customer_corpus/synthetic/DEMO-FIN/contracts/DEMO-FIN-ct-professional.md",
}

DECISIONS_DB = ROOT / "data" / "review_decisions.db"

def _evidence_panel(finding, view) -> None:
    """Full-screen evidence view: one finding, its verdict, and the exact passages it rests on."""
    st.title("Evidence")
    st.markdown(f"**{finding.finding_id} — {finding.claim}**")
    st.markdown(
        f"Machine verdict: **{finding.public_verdict.replace('_', ' ')}** · severity: **{finding.severity}** · "
        f"next action: {finding.action}"
    )
    if finding.note:
        st.caption(finding.note)
    if not finding.evidence:
        st.warning("No passage is cited for this finding. The verdict rests on manual review.")
    for index, passage in enumerate(finding.evidence, start=1):
        st.markdown(f"**Passage {index} · `{passage.citation}` · {passage.role}**")
        st.markdown(f"> {passage.text}")
    for item in view.limitations:
        st.caption(f"Limitation: {item}")


st.set_page_config(page_title="SOWSprint.ai — audit an existing contract", layout="wide")
render_sidebar("Audit a contract")
st.title("Audit an Existing Contract")
st.caption(
    "Sample contract and approved synthetic reference documents. Findings are evidence-based and **require "
    "human review**. Automated findings assist human review. Conflict detection is experimental and may miss "
    "incompatible requirements. This is an experimental preview, not a legally validated audit."
)

ORGANISATIONS = {item.customer_id: item.display_name for item in CUSTOMERS}
DECISION_LABELS = {
    "confirm_finding": "Finding confirmed",
    "request_correction": "Correction requested",
    "refer_to_specialist": "Referred to specialist",
    "dismiss_with_reason": "Dismissed with reason",
    "mark_reviewed_with_reason": "Reviewed with justification",
}
customer = st.selectbox(
    "Approved reference documents",
    ["DEMO-FIN", "DEMO-IND", "DEMO-CLOUD"],
    format_func=lambda cid: ORGANISATIONS.get(cid, cid),
    help="The audit may cite evidence only from this organisation's approved documents.",
)
choice = st.selectbox("Sample contract", list(CONTRACTS))
uploaded = st.file_uploader("…or upload a sample contract (Markdown/plain text)", type=["md", "txt"])

text = uploaded.getvalue().decode("utf-8", "ignore") if uploaded is not None else CONTRACTS[choice].read_text()
if uploaded is None:
    st.download_button("Download the selected contract", text, file_name=CONTRACTS[choice].name)

document_label = (uploaded.name if uploaded is not None else choice).rsplit(".", 1)[0]
document_valid = bool(text.strip())
if not document_valid:
    st.error("Invalid document — the selected file is empty. Nothing was checked, and nothing is approved.")
with st.expander("Preview contract"):
    st.text(text[:2000] + ("…" if len(text) > 2000 else ""))
revision = document_revision(text)
config = (customer, document_label, revision)
if st.session_state.get("review_config") != config:
    # A change of customer, document or revision invalidates the previous review result.
    st.session_state.pop("review", None)
    st.session_state.pop("review_config", None)
    st.session_state.pop("evidence_finding", None)

if st.button("Review contract", type="primary", disabled=not document_valid):
    try:
        with st.spinner("Reviewing the contract against the approved reference documents…"):
            result = audit_contract(text, customer=customer)
    except Exception as exc:
        # An operational failure is not a finding: record it as such and never show a findings list.
        failed = build_review_view({}, document_name=document_label,
                                   customer_scope=customer, jurisdiction="EU")
        st.session_state["review"] = ReviewView(
            **{**asdict(failed), "operational_detail": str(exc),
            "operational_state": ("denied" if "not an authorised reference source" in str(exc)
                                   else "unavailable" if isinstance(exc, ToolError) else "interrupted")}
        )
    else:
        st.session_state["review"] = build_review_view(
            result.as_dict(),
            document_name=document_label,
            customer_scope=customer,
            jurisdiction="EU",
        )

# Remember the configuration this review was produced for: the next rerun compares against it.
st.session_state["review_config"] = config

view = st.session_state.get("review")
if view is not None:
    if not view.usable:
        st.error(
            f"{'Permission denied' if view.operational_state == 'denied' else 'The review was interrupted' if view.operational_state == 'interrupted' else 'The audit could not run'}: {view.operational_detail or 'no result'}. "
            "**This is an operational error, not a finding** — nothing was checked, and nothing is approved."
        )
        if st.button("Retry review"):
            st.session_state.pop("review", None)
            st.rerun()
    st.subheader("Outcome")
    st.caption(
        f"engine: `{view.engine or '—'}` · organisation: **{ORGANISATIONS.get(view.customer_scope, view.customer_scope)}** · revision: `{revision}` · "
        "**Manual review required** — this review never approves anything."
    )
    if view.usable and st.session_state.get("evidence_finding"):
        target = next(
            (f for f in view.findings if f.finding_id == st.session_state["evidence_finding"]), None
        )
        if target is not None:
            if st.button("← Back to findings"):
                st.session_state.pop("evidence_finding", None)
                st.rerun()
            _evidence_panel(target, view)
            st.stop()
        st.session_state.pop("evidence_finding", None)

    if view.usable:
        findings = view.findings
        counts = view.public_verdicts
        claims_checked = len(findings)
        report = asdict(view)
        report["public_verdicts"] = view.public_verdicts
        store = ReviewerDecisions(DECISIONS_DB)
        decisions = {d.finding_id: d for d in store.for_review(view.review_id, revision=revision)}
        stale = store.stale_decisions(view.review_id, revision=revision)
        resolutions_store = CorrectionResolutions(DECISIONS_DB)
        resolutions = resolutions_store.for_review(view.review_id, revision=revision)
        workflow = summarise_workflow(
            finding_ids=[f.finding_id for f in findings],
            decisions={fid: d.action for fid, d in decisions.items()},
            resolutions=resolutions,
        )
        _, approval_reason = approval_allowed(workflow, workflow="contract_audit", approved_revision="",
                                               current_revision=revision)
        export_rows = []
        for finding in findings:
            decision = decisions.get(finding.finding_id)
            action = decision.action if decision else None
            if action == "request_correction":
                status = "Resolved" if finding.finding_id in resolutions else "Awaiting correction"
            elif action is None or action == "refer_to_specialist":
                status = "Awaiting reviewer decision"
            else:
                status = "Resolved"
            decision_text = DECISION_LABELS.get(action, "Not decided") if action else "Not decided"
            if decision:
                decision_text += f" ({decision.reviewer})"
                if decision.reason:
                    decision_text += f" — justification: {decision.reason}"
            export_rows.append(ExportRow(finding.finding_id, finding.claim, finding.public_verdict,
                                         decision_text, status))
        export_content = build_export(
            customer=ORGANISATIONS.get(view.customer_scope, view.customer_scope),
            document=view.title, revision=revision, workflow="contract_audit", approved=False,
            rows=export_rows, outstanding=workflow.total_outstanding, limitations=view.limitations,
            decisions=tuple(f"{f.finding_id} {DECISION_LABELS.get(d.action, d.action)}"
                            for f in findings if (d := decisions.get(f.finding_id))),
        )

        overview, findings_tab, document_tab, evidence_tab, history_tab = st.tabs(
            ["Overview", "Findings", "Document", "Evidence", "History"]
        )
        with overview:
            st.caption(
                "Automated findings assist human review. Conflict detection is experimental and may miss "
                "incompatible requirements."
            )
            cols = st.columns(4)
            cols[0].metric("Claims checked", claims_checked)
            cols[1].metric("Contradictions detected", counts.get("contradicted", 0))
            cols[2].metric("Manual review required", counts.get("manual_review", 0))
            cols[3].metric("Supported by available evidence", counts.get("supported", 0))
            st.caption(
                f"{claims_checked} claim(s) were checked; {len(findings)} finding(s) are displayed. "
                "A finding is shown only when the verifier could decide on it. "
                "The absence of a detected contradiction is not proof that none exists."
            )
            st.divider()
            st.subheader("Review workflow")
            wf = st.columns(4)
            wf[0].metric("Awaiting reviewer decision", workflow.counts["awaiting_decision"])
            wf[1].metric("Awaiting correction", workflow.counts["awaiting_correction"])
            wf[2].metric("Resolved findings", workflow.counts["resolved"])
            wf[3].metric("Outstanding findings", workflow.counts["outstanding"])
            if workflow.total_outstanding:
                st.warning(f"{workflow.total_outstanding} finding(s) remain outstanding. Resolve remaining findings.")
            else:
                st.success("Review complete — every finding has a recorded decision for this revision. A contract audit does not approve the contract.")
            st.caption(f"Approval: not applicable — {approval_reason}.")
            export_word = "Draft" if workflow.total_outstanding else "Completed"
            st.download_button(f"Download {export_word} review — PDF", pdf_bytes(export_content),
                               file_name="review-report.pdf", mime="application/pdf")
            st.download_button(f"Download {export_word} review — Word", docx_bytes(export_content),
                               file_name="review-report.docx",
                               mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
            with st.expander("Advanced exports"):
                st.download_button("Download technical export — JSON", json.dumps(report, indent=2),
                                   file_name="review.json")

        with findings_tab:
            st.subheader(f"Findings ({len(findings)})")
            for finding in findings:
                label = f"[{finding.severity.upper()}] {finding.public_verdict.replace('_', ' ')} — {finding.claim[:84]}"
                with st.expander(label):
                    st.markdown(
                        f"**Verdict:** `{finding.public_verdict}` · **Severity:** `{finding.severity}` · "
                        f"**Next action:** {finding.action}"
                    )
                    if finding.note:
                        st.markdown(f"**Why:** {finding.note}")
                    st.markdown("**Evidence**")
                    for passage in finding.evidence:
                        st.markdown(f"- `{passage.citation}` ({passage.role}): {passage.text[:360]}")
                    if not finding.evidence:
                        st.markdown("- _No passage is cited for this finding._")

        with document_tab:
            st.subheader("Document under review")
            st.caption(f"Original text · read-only · revision `{revision}`")
            st.text(text)

        with evidence_tab:
            st.subheader("Evidence")
            selected_id = st.selectbox(
                "Finding", [f.finding_id for f in findings], key="selected_finding",
                format_func=lambda fid: next(
                    (f"{fid} — {f.claim[:70]}" for f in findings if f.finding_id == fid), fid),
                help="The selected finding is kept while you navigate between findings and sections.",
            )
            selected = next(f for f in findings if f.finding_id == selected_id)
            st.markdown(f"**Selected — {selected.finding_id} · {selected.claim[:90]}**")
            if not selected.evidence:
                st.markdown("- _No passage is cited for this finding; the verdict rests on manual review._")
            for passage in selected.evidence:
                st.markdown(f"- `{passage.citation}` ({passage.role}): {passage.text[:420]}")
            st.divider()
            for finding in findings:
                st.markdown(f"**{finding.finding_id} · {finding.claim[:80]}**")
                if st.button("Open evidence panel", key=f"evidence-{finding.finding_id}"):
                    st.session_state["evidence_finding"] = finding.finding_id
                    st.rerun()
                if not finding.evidence:
                    st.markdown("- _No passage is cited for this finding; the verdict rests on manual review._")
                for passage in finding.evidence:
                    st.markdown(f"- `{passage.citation}` ({passage.role}): {passage.text[:420]}")
            if view.unlinked_evidence:
                st.subheader("Unlinked evidence")
                st.caption("Passages returned by retrieval that are not attached to any finding.")
                for passage in view.unlinked_evidence[:10]:
                    st.markdown(f"- `{passage.citation}`: {passage.text[:300]}")
            st.subheader("Limitations")
            for item in view.limitations:
                st.markdown(f"- {item}")

        with history_tab:
            st.subheader("Reviewer decisions")
            if stale:
                st.warning(
                    f"{len(stale)} decision(s) were recorded against another revision of this document. "
                    "They are stale and are not applied."
                )
            for finding in findings:
                decision = decisions.get(finding.finding_id)
                state = (f"{DECISION_LABELS.get(decision.action, decision.action)} by {decision.reviewer}"
                         if decision else "Pending")
                st.markdown(
                    f"- **{finding.finding_id}** {finding.claim[:70]} — automated assessment "
                    f"`{finding.public_verdict}` · reviewer decision **{state}**"
                )
                if decision and decision.reason:
                    st.caption(f"Recorded justification: {decision.reason}")
            with st.form("reviewer_decision"):
                finding_id = st.selectbox("Finding", [f.finding_id for f in findings])
                reviewer = st.text_input("Reviewer", placeholder="Your name")
                action = st.selectbox("Action", list(ACTIONS),
                                      format_func=lambda a: DECISION_LABELS.get(a, a))
                reason = st.text_input("Reason (required for dismiss / mark reviewed)")
                submitted = st.form_submit_button("Record decision")
            if submitted:
                try:
                    store.record(review_id=view.review_id, finding_id=finding_id, revision=revision,
                                 reviewer=reviewer.strip(), action=action, reason=reason)
                except ValueError as exc:
                    st.error(f"The decision was not recorded: {exc}")
                else:
                    st.success("Decision recorded against this revision. It does not authorise any external action.")
                    st.rerun()
            st.subheader("Correction outcomes")
            if workflow.awaiting_correction:
                with st.form("correction_outcome"):
                    corr_finding = st.selectbox("Finding awaiting correction", list(workflow.awaiting_correction))
                    corr_kind = st.selectbox("Outcome", ["verified", "exception"])
                    corr_reviewer = st.text_input("Reviewer", key="corr_reviewer")
                    corr_just = st.text_input("Justification (required for an exception)")
                    corr_submitted = st.form_submit_button("Record correction outcome")
                if corr_submitted:
                    try:
                        resolutions_store.record(review_id=view.review_id, finding_id=corr_finding,
                                                 revision=revision, kind=corr_kind,
                                                 reviewer=corr_reviewer.strip(), justification=corr_just)
                    except ValueError as exc:
                        st.error(f"The outcome was not recorded: {exc}")
                    else:
                        st.success("Correction outcome recorded against this revision.")
                        st.rerun()
            else:
                st.caption("No finding is awaiting correction.")
