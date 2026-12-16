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

from sowsprint.mcp.tools import ToolError, audit_contract  # noqa: E402
from sowsprint.review_dto import ReviewView, build_review_view  # noqa: E402

CONTRACTS = {
    "DEMO-FIN master services agreement": ROOT / "data/customer_corpus/synthetic/DEMO-FIN/contracts/DEMO-FIN-ct-msa.md",
    "DEMO-FIN support services": ROOT / "data/customer_corpus/synthetic/DEMO-FIN/contracts/DEMO-FIN-ct-support.md",
    "DEMO-FIN hosting services": ROOT / "data/customer_corpus/synthetic/DEMO-FIN/contracts/DEMO-FIN-ct-hosting.md",
    "DEMO-FIN professional services": ROOT / "data/customer_corpus/synthetic/DEMO-FIN/contracts/DEMO-FIN-ct-professional.md",
}

st.set_page_config(page_title="SOWSprint.ai — audit an existing contract", layout="wide")
st.title("Audit an existing contract")
st.caption(
    "Synthetic demonstration fixture. Findings are evidence-based and **require human review**; the "
    "verification acceptance criteria for this release have not been satisfied and this is not a "
    "legally validated audit."
)

customer = st.selectbox(
    "Authorised customer corpus",
    ["DEMO-FIN", "DEMO-IND", "DEMO-CLOUD"],
    help="The audit may cite evidence only from this customer's documents.",
)
choice = st.selectbox("Contract from the authorised synthetic corpus", list(CONTRACTS))
uploaded = st.file_uploader("…or upload a contract (Markdown/plain text)", type=["md", "txt"])

text = uploaded.getvalue().decode("utf-8", "ignore") if uploaded is not None else CONTRACTS[choice].read_text()
if uploaded is None:
    st.download_button("Download the selected contract", text, file_name=CONTRACTS[choice].name)

if st.button("Audit this contract", type="primary"):
    try:
        result = audit_contract(text, customer=customer)
    except ToolError as exc:
        # An operational failure is not a finding: record it as such and never show a findings list.
        failed = build_review_view({}, document_name=(uploaded.name if uploaded is not None
                                                       else CONTRACTS[choice].name),
                                   customer_scope=customer, jurisdiction="EU")
        st.session_state["review"] = ReviewView(
            **{**asdict(failed), "operational_detail": str(exc), "operational_state": "unavailable"}
        )
    else:
        st.session_state["review"] = build_review_view(
            result.as_dict(),
            document_name=(uploaded.name if uploaded is not None else CONTRACTS[choice].name),
            customer_scope=customer,
            jurisdiction="EU",
        )

view = st.session_state.get("review")
if view is not None:
    if not view.usable:
        st.error(
            f"The audit could not run: {view.operational_detail or 'no result'}. "
            "**This is an operational error, not a finding** — nothing was checked, and nothing is approved."
        )
    st.subheader("Outcome")
    st.caption(
        f"engine: `{view.engine or '—'}` · customer: **{view.customer_scope}** · "
        "**Manual review required** — this audit never approves anything."
    )
    if view.usable:
        findings = view.findings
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
        if view.unlinked_evidence:
            st.subheader("Unlinked evidence")
            st.caption("Passages returned by retrieval that are not attached to any finding.")
            for passage in view.unlinked_evidence[:10]:
                st.markdown(f"- `{passage.citation}`: {passage.text[:300]}")
        st.subheader("Limitations")
        for item in view.limitations:
            st.markdown(f"- {item}")
        report = asdict(view)
        report["public_verdicts"] = view.public_verdicts
        st.download_button("Export the review as JSON", json.dumps(report, indent=2), file_name="contract-review.json")
