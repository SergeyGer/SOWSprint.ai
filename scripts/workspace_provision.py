"""Provision an approved-and-confirmed Workspace run into the live Jira/Notion integrations (#298).

The Workspace records the approval and the separate provisioning confirmation under (run_id, digest). This
script checks both, restores the run's graph at the approval gate, and resumes it with live settings, so the
actual tool calls are made by the same graph the Workspace authorised. It refuses when the review state is not a
known zero or when this exact revision has no provisioning confirmation.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.agents import ScopingSession  # noqa: E402
from sowsprint.config import Settings, VectorBackend  # noqa: E402
from sowsprint.provisioning import ProvisioningLedger  # noqa: E402
from sowsprint.rag.pipeline import RagPipeline  # noqa: E402
from sowsprint.review.sow_review import workspace_review_state  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id")
    parser.add_argument("revision")
    parser.add_argument("--review-db", default=str(ROOT / "data" / "review_workflow.db"))
    parser.add_argument("--provisioning-db", default=str(ROOT / "data" / "provisioning.db"))
    args = parser.parse_args()

    import sqlite3

    with sqlite3.connect(ROOT / "data" / "runs.db") as c:
        row = c.execute("SELECT snapshot_hash FROM revisions WHERE run_id = ? AND snapshot_hash = ?",
                        (args.run_id, args.revision)).fetchone()
        if row is None:
            print(f"revision {args.revision} is not a saved revision of {args.run_id}", file=sys.stderr)
            return 2
        row = c.execute("SELECT audit_report FROM revisions WHERE run_id = ? AND snapshot_hash = ?",
                        (args.run_id, args.revision)).fetchone()
    critique = json.loads(row[0] or "{}")
    state = workspace_review_state(decisions_path=args.review_db, approvals_path=args.review_db,
                                   review_id=args.run_id, revision=args.revision, critique=critique)
    if state != 0:
        print("refused: the Workspace review state is not a known zero (approval + all findings resolved)",
              file=sys.stderr)
        return 2
    if not ProvisioningLedger(args.provisioning_db).confirmed(args.run_id, args.revision):
        print("refused: no explicit provisioning confirmation for this exact revision", file=sys.stderr)
        return 2

    # Live settings: real integration credentials from the environment/.env; the generation providers stay the
    # deterministic offline ones because no generation happens after the approval gate.
    settings = Settings(
        vector_backend=VectorBackend.MEMORY,
        embedding_provider="hash",
        rerank_provider="heuristic",
        llm_provider="mock",
        embedding_dim=128,
        dry_run_integrations=False,
        log_json=False,
    )
    pipeline = RagPipeline(settings)
    pipeline.ensure_indexed()
    session = ScopingSession.restore(args.run_id, settings=settings, pipeline=pipeline,
                                     session_id="workspace-approval-demo")
    outcome = session.resume_approval(True)
    print(f"status={outcome.status} stage={outcome.stage} integrations={len(outcome.integrations)} "
          f"tool_calls={len(outcome.tool_calls)}")
    pathlib.Path("/tmp/workspace_provision_outcome.json").write_text(json.dumps({
        "run_id": args.run_id, "revision": args.revision, "status": outcome.status,
        "stage": outcome.stage, "integrations": outcome.integrations, "artifacts": [a.path for a in outcome.artifacts],
        "tool_calls": outcome.tool_calls,
    }, indent=2, default=str), encoding="utf-8")
    return 0 if outcome.status in ("completed", "published", "awaiting_approval") else 1


if __name__ == "__main__":
    raise SystemExit(main())
