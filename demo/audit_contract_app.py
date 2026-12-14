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

import streamlit as st

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.mcp.tools import ToolError, audit_contract  # noqa: E402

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
        st.error(f"The audit could not run: {exc}. **This is an operational error, not a finding.**")
        result = None
    if result is not None:
        data = result.as_dict()
        st.session_state["audit"] = data

data = st.session_state.get("audit")
if data:
    st.subheader("Outcome")
    st.write(data.get("summary", ""))
    st.caption(
        f"engine: `{data.get('engine')}` · customer: **{customer}** · provisioned: **{data.get('provisioned')}** · "
        "**Manual review required** — this audit never approves anything."
    )
    findings = data.get("findings") or []
    st.subheader(f"Findings ({len(findings)})")
    for finding in findings:
        severity = str(finding.get("severity", "")).upper()
        with st.expander(f"[{severity}] {str(finding.get('claim') or finding.get('text') or '')[:90]}"):
            st.markdown(f"**Status:** `{finding.get('status')}`")
            for key in ("claim", "rationale", "location", "remediation"):
                if finding.get(key):
                    st.markdown(f"**{key}:** {finding[key]}")
    st.subheader("Evidence")
    for passage in (data.get("evidence") or [])[:10]:
        st.markdown(f"- {passage if isinstance(passage, str) else json.dumps(passage)[:400]}")
    st.subheader("Limitations")
    for item in data.get("limitations") or []:
        st.markdown(f"- {item}")
    st.download_button("Export this audit as JSON", json.dumps(data, indent=2), file_name="audit.json")
