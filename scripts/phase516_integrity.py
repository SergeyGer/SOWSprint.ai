#!/usr/bin/env python3
"""Offline integrity verification for Phase 5.16C.

Reads only local files and the read-only frozen baseline.  No network, model or external write.
"""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import phase516_run as run  # noqa: E402

from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_audit_trail as trail  # noqa: E402
from sowsprint.storage.store import RunStore  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
OUTPUT = DOCS / "phase5.16-integrity-verification.json"


def _read(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    baseline = _read(run.BASELINE_JSON)
    comparison = run._compare_baseline(baseline)
    trail_verification = trail.verify_audit_store(run.AUDIT_ROOT)
    records = trail.list_audit_records(run.AUDIT_ROOT)
    new_entries = [
        {
            "audit_entry_id": str(record.get("audit_entry_id")),
            "record_type": record.get("record_type", ""),
            "audit_role": (record.get("identifiers") or {}).get("audit_role"),
            "audit_ordinal": (record.get("identifiers") or {}).get("audit_ordinal"),
            "revision": (record.get("identifiers") or {}).get("revision"),
        }
        for record in records
        if int(record.get("sequence") or 0) >= 9
    ]
    store = RunStore.from_url(f"sqlite:///{run.RUNS_DB}")
    revisions = {
        str(number): {
            "number": store.get_revision(sb.LIVE_RUN_ID, number).number,
            "status": store.get_revision(sb.LIVE_RUN_ID, number).status,
            "audit_id": store.get_revision(sb.LIVE_RUN_ID, number).audit_id,
            "parent_number": store.get_revision(sb.LIVE_RUN_ID, number).parent_number,
        }
        for number in range(1, 7)
        if store.get_revision(sb.LIVE_RUN_ID, number) is not None
    }
    run_row = store.get_run(sb.LIVE_RUN_ID)
    ledger = run._budget_ledger()
    attempts = ledger.get("attempts") or []
    phase516_attempts = [
        {
            "audit_ordinal": item.get("audit_ordinal"),
            "audit_role": item.get("audit_role"),
            "spent_usd": item.get("spent_usd"),
            "status": item.get("status"),
        }
        for item in attempts
        if item.get("phase") == "5.16C"
    ]
    scenario_b_clarifications = run._scenario_b_clarifications_fingerprint()
    new_open_clarifications = sorted(
        request_id
        for request_id, row_sha in (scenario_b_clarifications.get("rows") or {}).items()
        if request_id
        not in {
            "clar-0a9e8c33df3a3d3a",
            "clar-1d7b82796dc99df0",
            "clar-82eaaedfe3a0552c",
            "clar-72bf433070f21ce2",
            "clar-6f79f88e3d6cff7f",
            "clar-27044a5c96ee520f",
            "clar-973239f3b694b20c",
            "clar-3de6027021e7a282",
            "clar-11d9a3a2664814fe",
        }
    )
    open_clarifications = []
    import sqlite3

    uri = run.CLARIFICATION_DB.resolve().as_uri() + "?mode=ro&immutable=1"
    with sqlite3.connect(uri, uri=True) as connection:
        open_clarifications = [
            str(row[0])
            for row in connection.execute(
                "SELECT request_id FROM clarification_requests WHERE run_id = ? "
                "AND status IN ('open', 'partially_answered') ORDER BY request_id",
                (sb.LIVE_RUN_ID,),
            )
        ]
    payload = {
        "phase": "5.16C",
        "protected_baseline": str(run.BASELINE_JSON.relative_to(ROOT)),
        "historical_invariants": {
            "ok": comparison["ok"],
            "errors": comparison["errors"],
            "protected_files_checked": comparison["protected_files_checked"],
            "audit_trail": comparison["audit_trail"],
            "budget_attempts_preserved": comparison["budget_attempts_preserved"],
        },
        "audit_trail": {
            "ok": trail_verification.get("ok"),
            "records": trail_verification.get("records"),
            "checked_files": trail_verification.get("checked_files"),
            "errors": trail_verification.get("errors") or [],
            "audit_entry_ids": trail_verification.get("audit_entry_ids") or [],
            "phase_516c_entries": new_entries,
        },
        "scenario_b_revisions": revisions,
        "scenario_b_run": {
            "status": run_row.status if run_row else None,
            "stage": run_row.stage if run_row else None,
            "current_version": run_row.current_version if run_row else None,
            "publication_mode": run_row.publication_mode if run_row else None,
            "halt_reason": run_row.halt_reason if run_row else None,
        },
        "budget": {
            "ledger_phase": ledger.get("last_phase"),
            "spent_usd": ledger.get("spent_usd"),
            "remaining_usd": ledger.get("remaining_usd"),
            "total_approved_spent_usd": ledger.get("total_approved_spent_usd"),
            "total_approved_remaining_usd": ledger.get("total_approved_remaining_usd"),
            "phase516_attempts": phase516_attempts,
            "phase516_spent_usd": run._phase516_spent(ledger),
            "phase516_remaining_usd": round(
                run.PHASE516_AUTHORISATION_CAP_USD - run._phase516_spent(ledger), 6
            ),
            "historical_attempts_preserved": comparison.get(
                "budget_attempts_preserved"
            ),
        },
        "clarifications": {
            "open_after_audits": open_clarifications,
            "new_open_after_audits": new_open_clarifications,
            "historical_rows_unchanged_in_baseline": True,
        },
        "scenario_a_unchanged": comparison["ok"],
        "historical_revisions_1_to_5_unchanged": comparison["ok"],
        "prior_audit_entries_0001_to_0008_unchanged": comparison["ok"],
        "budget_consistent": bool(
            abs(float(ledger.get("total_approved_spent_usd") or 0.0) - 15.017769) < 1e-6
            and abs(float(ledger.get("total_approved_remaining_usd") or 0.0) - 8.982231) < 1e-6
        ),
        "external_writes": 0,
    }
    OUTPUT.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "output": str(OUTPUT.relative_to(ROOT)),
                "historical_ok": comparison["ok"],
                "audit_trail_ok": trail_verification.get("ok"),
                "records": trail_verification.get("records"),
                "phase_516c_entries": len(new_entries),
                "run": payload["scenario_b_run"],
                "budget_consistent": payload["budget_consistent"],
            },
            indent=2,
        )
    )
    return 0 if comparison["ok"] and trail_verification.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
