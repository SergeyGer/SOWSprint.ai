#!/usr/bin/env python3
"""Phase 5.8D deterministic reprocessing of saved Revision 4 (no model, network or live calls).

Reads the persisted Revision 1 and Revision 4 audits, applies the Phase 5.8A/B rules to the saved raw Critic
result, re-evaluates Candidate Acceptance diagnostically and writes a derived JSON report.  It never modifies a
revision, an audit, a clarification or a historical report.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.review.phase58 import build_phase58_change_plan_for_run  # noqa: E402
from sowsprint.review.reprocess import reprocess_revision  # noqa: E402
from sowsprint.storage.store import RunStore  # noqa: E402

RUN_ID = "run-0627ffc6a2ac"
OUT = ROOT / "docs" / "fin-509" / "phase5.8d-reprocessed-rev4.json"
PHASE57_REPORT = ROOT / "docs" / "fin-509" / "phase5.7-continuation.json"


def _sha(payload: object) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    ).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=pathlib.Path, default=OUT)
    args = parser.parse_args()

    store = RunStore.from_url(f"sqlite:///{ROOT / 'data' / 'runs.db'}")
    parent = store.get_revision(RUN_ID, 1)
    candidate = store.get_revision(RUN_ID, 4)
    if parent is None or candidate is None:
        print("saved Revision 1 or 4 not found", file=sys.stderr)
        return 2
    plan = build_phase58_change_plan_for_run(
        RUN_ID, working_revision=1, reference_revision=4, run_store=store
    )
    historical = json.loads(PHASE57_REPORT.read_text(encoding="utf-8"))
    report = reprocess_revision(
        candidate_revision=4,
        parent_revision=1,
        candidate_critique=candidate.audit_report,
        parent_critique=parent.audit_report,
        candidate_document=candidate.document,
        parent_document=parent.document,
        candidate_audit_sha256=_sha(candidate.audit_report),
        candidate_document_sha256=_sha(candidate.document),
        saved_validation=historical.get("validation") or {},
        saved_consistency=historical.get("consistency") or {},
        phase58_plan=plan,
    )
    report["source"]["candidate_snapshot_hash"] = candidate.snapshot_hash
    report["source"]["parent_snapshot_hash"] = parent.snapshot_hash
    report["source"]["phase57_report_sha256"] = _sha(historical)
    report["prepared_plan"] = {
        "plan_id": plan.get("plan_id"),
        "plan_hash": plan.get("plan_hash"),
        "rules_version": plan.get("rules_version"),
        "technical_target_ids": plan.get("technical_target_ids"),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    final = report["final_programmatic_verdict"]
    print(
        f"wrote {args.out.relative_to(ROOT)}: execution={final['audit_execution_status']} "
        f"document_quality={final['document_quality_status']} "
        f"candidate_acceptance={final['candidate_acceptance_status']} "
        f"new_blockers={len(report['new_blockers'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
