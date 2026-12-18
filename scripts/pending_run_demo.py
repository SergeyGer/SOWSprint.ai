"""Create one real offline run that stops at the approval gate, for the Workspace run-approval walkthrough (#266).

Uses the deterministic offline providers and the default run store (`sqlite:///data/runs.db`), so the run and
the revision saved before the approval interrupt appear in the local store. No live provider and nothing is
provisioned (dry-run; the run stops at the approval interrupt).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.agents import ScopingSession  # noqa: E402
from sowsprint.config import Settings, VectorBackend  # noqa: E402
from sowsprint.rag.pipeline import RagPipeline  # noqa: E402

BRIEF = """# Customer Analytics Platform
Nordwind Logistics GmbH (Berlin) requires a customer analytics platform for our operations organisation.
- Build a React dashboard used by 200 warehouse staff across 6 distribution centres
- Develop a Python FastAPI backend with PostgreSQL as the system of record
- Integrate with Salesforce for account data and SAP for shipment events
- Deliver GDPR-compliant audit logging that satisfies our Data Protection Officer
Budget: EUR 120k. Delivery within 12 weeks. Success means 40% faster monthly close.
The platform processes personal data of EU employees."""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true",
                        help="create the run in live publication mode (still stops at the approval gate)")
    args = parser.parse_args()
    settings = Settings(
        vector_backend=VectorBackend.MEMORY,
        embedding_provider="hash",
        rerank_provider="heuristic",
        llm_provider="mock",
        embedding_dim=128,
        dry_run_integrations=not args.live,
        log_json=False,
    )
    pipeline = RagPipeline(settings)
    pipeline.ensure_indexed()
    session = ScopingSession("workspace-approval-demo", settings=settings, pipeline=pipeline)
    outcome = session.start(BRIEF, jurisdiction="EU")
    print(f"run_id={outcome.run_id} status={outcome.status} awaiting={outcome.awaiting_approval} "
          f"mode={settings.publication_mode} integrations={len(outcome.integrations)} "
          f"findings={len(outcome.critique.findings) if outcome.critique else 0}")
    return 0 if outcome.awaiting_approval else 1


if __name__ == "__main__":
    raise SystemExit(main())
