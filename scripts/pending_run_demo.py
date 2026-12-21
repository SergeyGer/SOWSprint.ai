"""Create one real offline run that stops at the approval gate, for the Workspace run-approval walkthrough (#266).

Uses the deterministic offline providers and the default run store (`sqlite:///data/runs.db`), so the run and
the revision saved before the approval interrupt appear in the local store. No live provider and nothing is
provisioned (dry-run; the run stops at the approval interrupt).
"""

from __future__ import annotations

import argparse
import pathlib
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
    parser.add_argument("--real", action="store_true",
                        help="use the live generation providers from the environment instead of the offline mock")
    parser.add_argument("--brief", default="", help="path to the business brief file to use")
    parser.add_argument("--record", default="", help="write attempt metadata (brief, commit, config, outcome) to this JSON path")
    parser.add_argument("--experiment", action="store_true",
                        help="controlled experiment: refuses to start unless dry-run integrations are confirmed")
    args = parser.parse_args()
    if args.real:
        from sowsprint.security.experiment import require_dry_run

        # An experiment always uses confirmed dry-run integrations; the effective Settings is checked.
        settings = Settings(dry_run_integrations=not args.live or args.experiment, log_json=False)
        require_dry_run(settings, experiment=args.experiment)
    else:
        settings = Settings(
            vector_backend=VectorBackend.MEMORY,
            embedding_provider="hash",
            rerank_provider="heuristic",
            llm_provider="mock",
            embedding_dim=128,
            dry_run_integrations=not args.live,
            log_json=False,
        )
    integrations_mode = require_dry_run(settings, experiment=args.experiment)
    pipeline = RagPipeline(settings)
    pipeline.ensure_indexed()
    # The configured default brief is the one the earlier live journey used and passed the audit with.
    brief_path = args.brief or ""
    if brief_path:
        brief = pathlib.Path(brief_path).read_text(encoding="utf-8")
    else:
        brief = (getattr(settings, "default_brief", "") or BRIEF).strip()
    session = ScopingSession("workspace-approval-demo", settings=settings, pipeline=pipeline)
    outcome = session.start(brief, jurisdiction="EU")
    answers = [
        "Use aggregate active-user counts for adoption; team size 4 engineers and 1 delivery lead; "
        "weekly measurement.",
        "The dashboard is read-only for warehouse staff; the system of record stays PostgreSQL.",
        "Go live for six distribution centres at once, with a two-week hypercare period.",
    ]
    rounds = 0
    while outcome.awaiting_clarification and rounds < len(answers):
        rounds += 1
        outcome = session.resume_clarification(answers[rounds - 1])
    audit = getattr(outcome.critique, "passed", None) if outcome.critique else None
    print(f"run_id={outcome.run_id} status={outcome.status} awaiting={outcome.awaiting_approval} "
          f"mode={settings.publication_mode} integrations={len(outcome.integrations)} "
          f"findings={len(outcome.critique.findings) if outcome.critique else 0} "
          f"audit_passed={audit} clarifications={rounds}")
    if args.record:
        import hashlib
        import json
        import subprocess

        commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
        from sowsprint.security.publish import public_config

        config = public_config(settings.model_dump())
        cost = session.cost_report()
        offline_nodes = {
            node: names for node, names in cost.providers_by_node.items()
            if any(name in ("offline", "mock") for name in names)
        }
        meta = {
            "run_id": outcome.run_id,
            "brief_file": brief_path or str(ROOT / "demo" / "default_brief.md"),
            "brief_sha256": hashlib.sha256(brief.encode("utf-8")).hexdigest(),
            "commit": commit,
            "config": config,
            "audit_passed": audit,
            "findings": len(outcome.critique.findings) if outcome.critique else 0,
            "grounding_ratio": getattr(outcome.critique, "grounding_ratio", None),
            "hallucination_score": getattr(outcome.critique, "hallucination_score", None),
            "status": outcome.status,
            "integrations_mode": integrations_mode,
            "dry_run_confirmed": bool(settings.dry_run_integrations),
            "actual_models_by_node": cost.models_by_node,
            "actual_providers_by_node": cost.providers_by_node,
            "cost_usd": cost.cost_usd,
            "calls": cost.calls,
            "prompt_tokens": cost.prompt_tokens,
            "completion_tokens": cost.completion_tokens,
            "budget_usd": cost.budget_usd,
            "offline_or_mock_nodes": offline_nodes,
        }
        if offline_nodes:
            print("MODEL REGISTRATION FAILURE: offline/mock engine used by", sorted(offline_nodes))
            raise SystemExit(3)
        pathlib.Path(args.record).write_text(json.dumps(meta, indent=2, default=str), encoding="utf-8")
        print("attempt metadata written to", args.record)
    return 0 if outcome.awaiting_approval else 1


if __name__ == "__main__":
    raise SystemExit(main())
