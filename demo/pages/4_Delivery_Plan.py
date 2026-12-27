"""Delivery plan — implemented from the single demonstration dataset (UX-01 / UX-03).

A shared twelve-column timeline grid: the W1-W12 labels and the milestone bars use the same columns, so each bar
starts and ends on its scheduled week. Summary metrics are derived from the same records.
"""

from __future__ import annotations

import pathlib
import sys

import streamlit as st

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "demo"))

from navigation import render_sidebar  # noqa: E402

from sowsprint.demo_data import (  # noqa: E402
    ACCEPTANCE_CRITERIA,
    CUSTOMER,
    JURISDICTION,
    MILESTONES,
    PEOPLE,
    SELECTED_MILESTONE,
    WORKSPACE,
)

st.set_page_config(page_title="SOWSprint.ai — Delivery plan", layout="wide")
render_sidebar("Delivery plan (demo fixtures)")

CSS = """
<style>
.dp-tg{display:grid;grid-template-columns:minmax(180px,240px) repeat(12,minmax(0,1fr));gap:0 2px;align-items:center}
.dp-tg .dp-wk{font-size:10px;color:#526477;text-align:center;padding-bottom:6px}
.dp-tg .dp-label{font-size:13px;padding:8px 6px 8px 0;border-top:1px solid #D9E2E9;line-height:1.3}
.dp-tg .dp-cell{display:grid;grid-template-columns:repeat(12,1fr);gap:0 2px;height:30px;align-items:center;border-top:1px solid #D9E2E9}
.dp-tg .dp-bar{height:14px;border-radius:4px;display:block}
.dp-bar.accepted{background:#0E7490}.dp-bar.active{background:#D97706}.dp-bar.planned{background:#CBD5E1}.dp-bar.blocked{background:#DC2626}
.dp-meta{font-size:12px;color:#526477}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

st.title("Delivery plan")
st.caption(f"{WORKSPACE} · {CUSTOMER} · {JURISDICTION} · Statement of Work · Revision 2")

accepted = sum(1 for m in MILESTONES if m["status"] == "accepted")
open_milestones = len(MILESTONES) - accepted
cols = st.columns(4)
cols[0].metric("Milestones", len(MILESTONES))
cols[1].metric("Delivery window", "12 weeks")
cols[2].metric("Accepted milestones", accepted)
cols[3].metric("Open milestones", open_milestones)

weeks = "".join(f'<div class="dp-wk">W{i}</div>' for i in range(1, 13))


def _row(m: dict) -> str:
    owner = f"{m['owner']} · {PEOPLE.get(m['owner'], '')}".rstrip(" ·")
    depends = m["depends_on"] or "—"
    label = (f'<div class="dp-label"><b>{m["id"]} · {m["name"]}</b>'
             f'<div class="dp-meta">Weeks {m["start"]}–{m["end"]} · {owner} · depends on {depends} · '
             f'{m["status"].capitalize()}</div></div>')
    cell = (f'<div class="dp-cell" style="grid-column:2 / span 12"><span class="dp-bar {m["status"]}" '
            f'style="grid-column:{m["start"]}/{m["end"] + 1}"></span></div>')
    return label + cell


st.subheader("Milestone timeline — weeks 1 to 12")
st.markdown(
    '<div class="dp-tg"><div></div>' + weeks + "".join(_row(m) for m in MILESTONES) + "</div>",
    unsafe_allow_html=True,
)
st.caption("Legend: accepted (teal), active (amber), planned (grey), blocked (red).")

selected = next(m for m in MILESTONES if m["id"] == SELECTED_MILESTONE)
st.subheader(f"Selected milestone — {selected['id']} {selected['name']}")
st.caption(
    f"Owner: {selected['owner']} ({PEOPLE.get(selected['owner'], '')}) · Weeks {selected['start']}–{selected['end']} · "
    f"Status: {selected['status'].capitalize()}"
)
for criterion in ACCEPTANCE_CRITERIA:
    st.markdown(
        f"**{criterion['id']} · {criterion['criterion']}** — planned evidence: {criterion['evidence']} · "
        f"status: **{criterion['status']}**"
    )
st.caption(
    "The post-go-live adoption measurement (two closed months) does not gate delivery or payment inside the "
    "12-week window."
)
