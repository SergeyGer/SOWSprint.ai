#!/usr/bin/env python3
"""Correct the Revision 7 rejection summary to the primary document-quality failure.

The audit verdicts, audit rows, historical revisions and budget are not changed.  Only the
Revision 7 revision-row reason and the run halt reason are corrected, matching the Phase
5.16C reason-correction practice.
"""

from __future__ import annotations

import json
import pathlib
import sqlite3
import sys
from datetime import UTC, datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from sowsprint.review import scenario_b as sb  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
LIVE_RESULT = DOCS / "phase5.17-live-result.json"
OUTPUT = DOCS / "phase5.17c-reason-correction.json"
RUNS_DB = ROOT / sb.LIVE_STORE_PATH


def main() -> int:
    result = json.loads(LIVE_RESULT.read_text(encoding="utf-8"))
    summaries = result.get("audit_summaries") or []
    primary = next(item for item in summaries if item["audit_role"] == "primary")
    diagnostics = [item for item in summaries if item["audit_role"] == "diagnostic"]
    diagnosis = "; ".join(
        f"diagnostic audit {item['audit_ordinal']} document quality "
        f"{item['document_quality_status']} with {len(item['findings'])} active finding(s)"
        for item in diagnostics
    )
    reason = (
        f"Primary Critic audit execution {primary['audit_execution_status']} but document "
        f"quality {primary['document_quality_status']} with {len(primary['findings'])} active "
        f"finding(s) ({primary.get('blocking_findings_count', 0)} high/critical blocking); "
        f"Candidate Acceptance {primary['candidate_acceptance_status']} relative to Revision 6; "
        f"Revision 7 rejected. {diagnosis}. "
        f"{len(result.get('new_material_diagnostic_findings') or [])} "
        "new material diagnostic finding(s). No retry or additional paid call was made."
    )
    with sqlite3.connect(RUNS_DB) as connection:
        before_revision = connection.execute(
            "SELECT reason FROM revisions WHERE run_id = ? AND number = 7",
            (sb.LIVE_RUN_ID,),
        ).fetchone()
        before_run = connection.execute(
            "SELECT halt_reason FROM runs WHERE run_id = ?", (sb.LIVE_RUN_ID,)
        ).fetchone()
        connection.execute(
            "UPDATE revisions SET reason = ? WHERE run_id = ? AND number = 7",
            (reason, sb.LIVE_RUN_ID),
        )
        connection.execute(
            "UPDATE runs SET halt_reason = ? WHERE run_id = ?", (reason, sb.LIVE_RUN_ID)
        )
    payload = {
        "phase": "5.17C",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "revision": 7,
        "run_id": sb.LIVE_RUN_ID,
        "reason_before_revision_row": before_revision[0] if before_revision else "",
        "reason_before_run_halt": before_run[0] if before_run else "",
        "reason_after": reason,
        "audit_verdicts_unchanged": True,
        "audit_rows_unchanged": True,
        "historical_revisions_unchanged": True,
        "budget_unchanged": True,
        "revision_status": "rejected",
        "primary_outcome": "FAIL",
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
    }
    OUTPUT.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
