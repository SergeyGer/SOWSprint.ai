"""Apply a targeted revision to an existing run through the normal revision workflow and re-audit (#298)."""

from __future__ import annotations

import argparse
import json
import pathlib
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.agents import ScopingSession  # noqa: E402
from sowsprint.config import Settings, VectorBackend  # noqa: E402
from sowsprint.rag.pipeline import RagPipeline  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id")
    parser.add_argument("instruction_file")
    parser.add_argument("--record", default="")
    args = parser.parse_args()
    instruction = pathlib.Path(args.instruction_file).read_text(encoding="utf-8")
    settings = Settings(
        vector_backend=VectorBackend.MEMORY, embedding_provider="hash", rerank_provider="heuristic",
        llm_provider="mock", embedding_dim=128, dry_run_integrations=False, log_json=False,
    )
    pipeline = RagPipeline(settings)
    pipeline.ensure_indexed()
    session = ScopingSession.restore(args.run_id, settings=settings, pipeline=pipeline,
                                     session_id="workspace-approval-demo")
    events = list(session.revise(instruction))
    outcome = session.last_outcome
    revision = None
    with sqlite3.connect(ROOT / "data" / "runs.db") as c:
        row = c.execute("SELECT number, snapshot_hash, audit_report FROM revisions WHERE run_id = ? ORDER BY number DESC LIMIT 1",
                        (args.run_id,)).fetchone()
        if row:
            revision = {"number": row[0], "digest": row[1], "report": json.loads(row[2] or "{}")}
    report = (revision or {}).get("report") or {}
    print(f"status={outcome.status if outcome else None} events={len(events)} revision={(revision or {}).get('number')} "
          f"digest={str((revision or {}).get('digest'))[:16]} audit_passed={report.get('passed')} "
          f"findings={len(report.get('findings') or [])} grounding={report.get('grounding_ratio')}")
    for i, f in enumerate(report.get("findings") or [], 1):
        print(f"{i}. [{f.get('severity')}/{f.get('category')}] @ {f.get('location')}: {str(f.get('description'))[:140]}")
    if args.record:
        meta = {
            "run_id": args.run_id, "revision": revision, "instruction_file": args.instruction_file,
            "audit_passed": report.get("passed"), "findings": len(report.get("findings") or []),
            "grounding_ratio": report.get("grounding_ratio"),
            "hallucination_score": report.get("hallucination_score"),
        }
        pathlib.Path(args.record).write_text(json.dumps(meta, indent=2, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
