#!/usr/bin/env python3
"""Re-count Run C / Run D findings with the unified tracking mechanism (Phase 5.1, P1.2).

Run C/D were produced before the numbering fix #393: intermediate rejected candidates overwrote each other in
`revisions`, so the recount compares the stored initial audit (revision 1) with the stored final candidate (revision 2)
using `track_transition`, not raw key differences. Historical audit reports are read-only inputs.
"""

from __future__ import annotations

import json
import pathlib
import sqlite3
from collections import Counter

from sowsprint.review.tracking import (
    track_transition,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent
RUNS = (("Run C", "run-3e7295529549"), ("Run D", "run-7c978b08584d"))
OUT = ROOT / "docs" / "fin-509" / "phase5.1-run-cd-recount.md"


def _findings(run_id: str, number: int) -> list[dict]:
    with sqlite3.connect(ROOT / "data" / "runs.db") as db:
        row = db.execute(
            "SELECT audit_report FROM revisions WHERE run_id=? AND number=?", (run_id, number)
        ).fetchone()
    return list(json.loads(row[0] or "{}").get("findings") or []) if row else []


def main() -> int:
    lines = [
        "# Phase 5.1 — Run C / Run D findings re-counted with unified tracking\n",
        "Supersedes the key-difference tables of the Phase 5 analysis for removed/new classification. Built only from "
        "saved `data/runs.db` revisions; no model call and no change to historical audit reports. The stored comparison is "
        "initial audit (rev 1) vs final stored candidate (rev 2): Run C/D ran before #393, so intermediate rejected "
        "candidates reused number 2 and were overwritten; their decisions stay in the logs and are not re-audited here.\n",
        "Rules: `Resolved` only when a previous finding has no match in the current audit; a reworded/renumbered/moved "
        "finding is `Persisting`/`Partially resolved`/`Uncertain`; a finding needing customer data or a decision is "
        "`Requires clarification`; `New`/`Reintroduced` only without a plausible match to the previous revision.\n",
    ]
    for label, run_id in RUNS:
        initial = _findings(run_id, 1)
        final = _findings(run_id, 2)
        outcomes = track_transition(initial, final)
        final_ids = {id(f) for f in final}
        current = [o for o in outcomes if id(o.finding) in final_ids]
        previous_only = [o for o in outcomes if id(o.finding) not in final_ids]
        counts = Counter(o.status for o in current)
        prev_counts = Counter(o.status for o in previous_only)
        lines += [f"\n## {label} (`{run_id}`)\n",
                  f"- initial findings: {len(initial)}; final audited candidate findings: {len(final)}",
                  f"- final-audit findings by tracking status: {dict(counts)}",
                  f"- initial findings no longer reported: {dict(prev_counts)}",
                  "\n### Final audited candidate findings\n",
                  "| # | Tracking status | Severity / category | Clause(s) | Critic finding | Reason |",
                  "|---|---|---|---|---|---|"]
        for i, o in enumerate(current, 1):
            f = o.finding
            desc = str(f.get("description") or "").replace("|", "/").replace("\n", " ")
            lines.append(f"| {i} | {o.status} | {f.get('severity')}/{f.get('category')} | {f.get('location')} | {desc} | {o.reason} |")
        lines += ["\n### Initial findings no longer reported in the final audit\n",
                  "| # | Tracking status | Severity / category | Clause(s) | Initial finding | Reason |",
                  "|---|---|---|---|---|---|"]
        for i, o in enumerate(previous_only, 1):
            f = o.finding
            desc = str(f.get("description") or "").replace("|", "/").replace("\n", " ")
            lines.append(f"| {i} | {o.status} | {f.get('severity')}/{f.get('category')} | {f.get('location')} | {desc} | {o.reason} |")
        schedule = [o for o in outcomes if "schedule a" in str(o.finding.get("description", "")).lower()]
        lines.append("\n**Schedule A (the double-count case):**")
        for o in schedule:
            side = "final" if id(o.finding) in final_ids else "initial"
            lines.append(f"- {side} finding at `{o.finding.get('location')}` → **{o.status}** (matched: `{o.matched_key[:80] or '—'}`): {o.reason}")
        lines.append("")
    lines += [
        "\n## What changed against the Phase 5 key-difference tables\n",
        "- The earlier tables counted a finding as removed when its exact `location :: description` key disappeared and "
        "as new when another key appeared. That made the missing Schedule A simultaneously 'removed' (initial wording "
        "`5.4, 19.1 and Schedule A`) and 'new' (final wording `5.4 and 19.1`) in Run C. Under tracking it is the same "
        "defect and is **Uncertain** (a plausible re-description of the initial finding), so it is neither resolved nor "
        "new and stays open for a human.",
        "- Counts in this report are authoritative for Run C/D until new live runs are produced with the Phase 5 "
        "tracking and unique numbering.",
        "- §13.1/§19.1 remain unresolved as described in the Phase 5 analysis: aggregated-data and incident-response "
        "requirements are present, both critics keep raising findings, and the Schedule A/severity/response-time gap is "
        "a commercial clarification item, not something the system may invent.",
    ]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("recount written to", OUT.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
