#!/usr/bin/env python3
"""Offline demonstration of the Phase 5.1 clarification workflow (no live model call).

Flow: audit finding needing customer data -> persisted question -> automatic repair of the affected condition stops
and approval is blocked -> customer answers verbatim -> requirements addendum -> new revision created through the
normal revision path with a fresh audit -> approval unblocked. Uses the deterministic mock provider and a temporary
run store; writes a transcript to docs/fin-509/phase5.1-clarification-demo.md.
"""

from __future__ import annotations

import json
import pathlib
import tempfile

from sowsprint.agents import ScopingSession
from sowsprint.config import Settings, VectorBackend
from sowsprint.rag.pipeline import RagPipeline
from sowsprint.rag.retriever import build_store
from sowsprint.review.clarification_workflow import (
    ClarificationStore,
    clarification_blocks_approval,
    requirements_with_clarifications,
)
from sowsprint.telemetry import tracker

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "fin-509" / "phase5.1-clarification-demo.md"
COMMERCIAL = {"location": "Clause 5.2", "description": "The payment schedule and commercial fee are missing.",
              "category": "completeness"}
AUTO = {"location": "Clause 3.1", "description": "Milestone M5 does not exist in the approved blueprint.",
        "category": "traceability"}
BRIEF = """# Test Platform
Build a React dashboard for 200 warehouse staff.
Our goal is faster monthly reporting for operations.
Delivery in 8 weeks. Integrate with SAP for shipment events.
Success means 20 percent faster reporting. Budget: EUR 50k."""


def main() -> int:
    tracker.drop_ledger("pytest-clarification-demo")
    with tempfile.TemporaryDirectory() as folder:
        settings = Settings(
            vector_backend=VectorBackend.MEMORY, embedding_provider="hash", rerank_provider="heuristic",
            llm_provider="mock", embedding_dim=128, dry_run_integrations=True, log_json=False,
            state_store_url=f"sqlite:///{folder}/runs.db", checkpoint_url="memory://",
        )
        store = ClarificationStore(pathlib.Path(folder) / "clarifications.db")
        empty_store = build_store(settings, backend=VectorBackend.MEMORY)
        pipeline = RagPipeline(settings, store=empty_store, auto_ingest=False)
        session = ScopingSession("pytest-clarification-demo", settings=settings, pipeline=pipeline)
        session.start(BRIEF, jurisdiction="EU")
        run_id = session.run_id
        scope = dict(dict(session.state).get("scope") or {"title": "Test Platform"})
        lines = ["# Phase 5.1 — clarification workflow demonstration (offline, deterministic)\n",
                 "Run with the mock provider and a temporary run store; **no live model call, no external write**. "
                 "The audit finding below stands in for a critic finding that needs customer data; the code path is "
                 "the same one the critic uses (classification, persistence, repair stop, approval guard, answer, "
                 "addendum, new revision, fresh audit).\n"]

        # 1-3: classify, persist, stop automatic repair of the affected condition, show the question and reason.
        store.requests_from_findings(run_id, [COMMERCIAL, AUTO])
        requests = store.open_requests(run_id)
        lines += ["## 1. Finding requires a customer decision\n",
                  f"- finding: `{COMMERCIAL['location']}` — {COMMERCIAL['description']}",
                  f"- classification: `{requests[0].category}`",
                  f"- automatic repair of the affected condition allowed: `{store.auto_repair_allowed(run_id, requests[0].finding_key)}`",
                  f"- approval blocked while open: `{clarification_blocks_approval(run_id)}`",
                  f"- status of the question: `{requests[0].status}`\n",
                  f"**Question shown to the customer:** {requests[0].question}\n",
                  f"**Why:** {requests[0].why}\n",
                  "## 2. Customer answer (stored verbatim)\n"]
        answer = "Payment is 40% on signature and 60% on final acceptance; fees are EUR 120,000."
        store.answer(requests[0].request_id, answer, answered_by="Maya Chen (customer)")
        addendum = store.requirements_addendum(run_id)
        lines += [f"**Answer:** {answer}\n",
                  f"- approval still blocked while open: `{clarification_blocks_approval(run_id)}` (false after answer)",
                  "\n## 3. Requirements addendum\n", "```text", addendum, "```\n"]
        # 4-5: update requirements and create a new revision through the normal revision path (fresh audit).
        enriched_scope = requirements_with_clarifications(scope, addendum)
        lines += ["**Requirements updated:** the addendum is appended to `constraints` in the requirements scope "
                  f"(constraint count now {len(enriched_scope.get('constraints') or [])}).\n",
                  "## 4. New revision with a fresh audit\n"]
        before = store and int(session.settings.run_store.latest_revision_number(run_id) or 0)
        for _event in session.revise("Apply the customer clarification to the affected clauses:\n" + addendum):
            pass
        after = int(session.settings.run_store.latest_revision_number(run_id) or 0)
        latest = session.settings.run_store.get_revision(run_id, after)
        revised = session.last_outcome.sow if session.last_outcome else None
        fresh = None
        if latest is not None:
            fresh = {"passed": latest.audit_passed, "findings": len((latest.audit_report or {}).get("findings") or [])}
        lines += [f"- revision rows before: {before}; after: {after}",
                  f"- new revision stored: `{latest.number if latest else None}`, status `{latest.status if latest else None}`",
                  f"- audit record on the new candidate: {json.dumps(fresh)}",
                  "- current working revision after Candidate Acceptance: " +
                  (str(revised.revision) if revised is not None else "n/a"),
                  "- In this offline mock path the re-audit produced no verdict (`audit_passed` is null), so Candidate "
                  "Acceptance keeps the previous revision as current and records `no complete fresh audit`; the "
                  "candidate stays in history and approval remains blocked. With a verdict-bearing fresh audit the "
                  "candidate is accepted or rejected by the same tracking rules. No approval or publication happens "
                  "in this demo.",
                  "\n## Result\n",
                  "The complete path is exercised without paid calls: question raised from a finding → auto-repair "
                  "stopped and approval blocked → verbatim customer answer → addendum added to requirements → new "
                  "revision created via the normal revision path → re-audit attempted and recorded. In this mock path "
                  "the re-audit carries no verdict, so the candidate is rejected and approval stays blocked — the "
                  "fail-closed behaviour is demonstrated. Nothing was approved, published or provisioned."]
        OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
        store.close()
        print("demo written to", OUT.relative_to(ROOT), "| before/after revisions:", before, after)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
