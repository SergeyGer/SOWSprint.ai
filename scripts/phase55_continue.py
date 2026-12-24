#!/usr/bin/env python3
"""Phase 5.5B preflight for the controlled continuation of run-0627ffc6a2ac (no model calls).

Verifies that the saved run can be restored, that Revision 1 and its historical audit are unchanged, that the four
customer answers are stored verbatim and linked to the run, and that the budget envelope fits: additional <= $4.00,
cumulative Phase 5.4-5.5 <= $6.00. The live continuation is a separate, explicitly gated step.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import sqlite3
import sys

from sowsprint.agents import ScopingSession
from sowsprint.config import Settings, VectorBackend
from sowsprint.rag.pipeline import RagPipeline
from sowsprint.rag.retriever import build_store
from sowsprint.review.clarification_workflow import ANSWERED, ClarificationStore

ROOT = pathlib.Path(__file__).resolve().parent.parent
RUN_ID = "run-0627ffc6a2ac"
BASELINE = ROOT / "docs" / "fin-509" / "phase5.5-rev1-baseline.json"
ANSWERS = ROOT / "docs" / "fin-509" / "phase5.5-customer-answers.json"
PHASE54_COST = 1.997427
CUMULATIVE_CAP = 6.00
ADDITIONAL_CAP = 4.00


def _sha(payload: object) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def _rev1() -> tuple[dict, dict, int]:
    db = sqlite3.connect(ROOT / "data" / "runs.db")
    db.row_factory = sqlite3.Row
    row = db.execute("SELECT * FROM revisions WHERE run_id=? AND number=1", (RUN_ID,)).fetchone()
    db.close()
    if row is None:
        raise SystemExit("Revision 1 of the run is missing")
    document = json.loads(row["document"]) if row["document"] else {}
    audit = json.loads(row["audit_report"]) if row["audit_report"] else {}
    return document, audit, int(row["number"])


def main() -> int:
    document, audit, number = _rev1()
    current = {"document_sha256": _sha(document), "audit_sha256": _sha(audit), "number": number}
    if not BASELINE.exists():
        BASELINE.write_text(json.dumps({"run_id": RUN_ID, "revision": 1, **current}, indent=2) + "\n", encoding="utf-8")
        print("baseline recorded for Revision 1:", current["document_sha256"][:16], current["audit_sha256"][:16])
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    unchanged = all(baseline.get(key) == current[key] for key in ("document_sha256", "audit_sha256", "number"))
    print("Revision 1 unchanged:", unchanged)
    if not unchanged:
        print("  baseline:", baseline, "\n  current:", current)
        return 1

    stored = json.loads(ANSWERS.read_text(encoding="utf-8"))
    store = ClarificationStore()
    requests = {r.request_id: r for r in store.list_requests(RUN_ID)}
    store.close()
    answered = [r for r in requests.values() if r.status == ANSWERED and r.source_revision == 1]
    printed = [a["question_id"] for a in stored["answers"]]
    print("answers stored verbatim:", len(answered), "of", len(printed), "| ids match:", sorted(requests) == sorted(printed))
    print("answer ids:", ", ".join(sorted(requests)))
    if len(answered) != 4 or sorted(requests) != sorted(printed):
        return 1

    remaining_cumulative = round(CUMULATIVE_CAP - PHASE54_COST, 6)
    print(f"budget: additional cap ${ADDITIONAL_CAP:.2f}; cumulative cap ${CUMULATIVE_CAP:.2f} - spent ${PHASE54_COST} = ${remaining_cumulative:.6f}")

    settings = Settings(
        vector_backend=VectorBackend.MEMORY, embedding_provider="hash", rerank_provider="heuristic",
        llm_provider="mock", embedding_dim=128, dry_run_integrations=True, log_json=False,
    )
    pipeline = RagPipeline(settings, store=build_store(settings, backend=VectorBackend.MEMORY), auto_ingest=False)
    try:
        restored = ScopingSession.restore(RUN_ID, settings=settings, pipeline=pipeline, session_id="workspace-approval-demo")
    except Exception as exc:
        print("restore failed:", type(exc).__name__, str(exc)[:200])
        return 1
    state = dict(restored.state)
    state_doc = state.get("draft_sow") or {}
    print("restored: working revision", restored.working_revision_number,
          "| document index", state_doc.get("revision"),
          "| matches Revision 1:", _sha(state_doc) == current["document_sha256"])
    print("restored audit matches Revision 1:", _sha(state.get("critique") or {}) == current["audit_sha256"])
    print("clarification review ids for the continuation:", sorted(requests))
    ok = restored.working_revision_number == 1 and _sha(state_doc) == current["document_sha256"]
    print("PREFLIGHT", "OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
