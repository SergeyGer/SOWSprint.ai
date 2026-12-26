#!/usr/bin/env python3
"""Assemble the Phase 5.14 audit report and Revision 1-4 comparison artifacts.

Read-only over the immutable audit trail and the Scenario B private store; no network, no
model call, no approval, no publication and no external write.
"""

from __future__ import annotations

import json
import pathlib
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_audit_trail as trail  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
AUDIT_ROOT = ROOT / "data" / "scenario_b_live" / "audit-trail"
AUDIT_ENTRY = "0006-audit-462a27e9677a3d32"
RUNS_DB = ROOT / "data" / "scenario_b_live" / "runs.db"


def _read(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _json(path: pathlib.Path, payload: dict) -> None:
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def build_audit_report() -> dict:
    record = trail.load_audit_record(AUDIT_ROOT, AUDIT_ENTRY)
    directory = pathlib.Path(record["directory"])
    raw = (directory / "raw-response.txt").read_text(encoding="utf-8")
    parsed = _read(directory / "parsed-response.json")
    calibration = _read(directory / "calibration.json")
    deterministic = _read(directory / "deterministic-checks.json")
    verdict = _read(directory / "final-verdict.json")
    report = {
        "phase": "5.14D",
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — SCENARIO B REVISION 4 REAL CRITIC AUDIT — NOT A REAL "
            "LEGAL OPINION OR HUMAN APPROVAL"
        ),
        "audit_entry_id": AUDIT_ENTRY,
        "audit_id": record["audit_id"],
        "revision_number": record["revision_number"],
        "snapshot_digest": record["snapshot_digest"],
        "input_document_sha256": record["input_document_sha256"],
        "identifiers": record.get("identifiers") or {},
        "cost": record.get("cost") or {},
        "provenance": record.get("provenance") or {},
        "files": record.get("files") or {},
        "raw_response_text": raw,
        "parsed_response": parsed,
        "calibration": calibration,
        "deterministic_checks": deterministic,
        "final_verdict": verdict,
        "raw_audit_verdict": verdict.get("raw_audit_verdict"),
        "calibration_trace": (verdict.get("audit_trace") or {}).get("calibration"),
        "five_statuses": {
            "audit_execution_status": verdict.get("audit_execution_status"),
            "document_quality_status": verdict.get("document_quality_status"),
            "candidate_acceptance_status": verdict.get("candidate_acceptance_status"),
            "human_approval_status": verdict.get("human_approval_status"),
            "publication_eligibility": verdict.get("publication_eligibility"),
        },
        "quality_score": verdict.get("quality_score"),
        "raw_quality_score": verdict.get("raw_quality_score"),
        "grounding_ratio": verdict.get("grounding_ratio"),
        "hallucination_score": verdict.get("hallucination_score"),
        "findings": verdict.get("findings") or [],
        "candidate_acceptance": verdict.get("candidate_acceptance"),
        "audit_trail_verification": trail.verify_audit_store(AUDIT_ROOT),
    }
    _json(DOCS / "phase5.14-audit-report.json", report)
    return report


def build_revision_comparison() -> dict:
    with sqlite3.connect(f"file:{RUNS_DB}?mode=ro&immutable=1", uri=True) as connection:
        connection.row_factory = sqlite3.Row
        rows = [
            dict(row)
            for row in connection.execute(
                "SELECT * FROM revisions WHERE run_id = ? ORDER BY number",
                (sb.LIVE_RUN_ID,),
            )
        ]
        run = dict(
            connection.execute(
                "SELECT * FROM runs WHERE run_id = ?", (sb.LIVE_RUN_ID,)
            ).fetchone()
        )
    revisions = []
    for row in rows:
        audit = json.loads(row["audit_report"] or "{}")
        findings = audit.get("findings") or []
        revisions.append(
            {
                "number": row["number"],
                "user_facing_revision": row["number"],
                "document_revision_index": int(
                    (json.loads(row["document"] or "{}") or {}).get("revision") or 0
                ),
                "kind": {
                    1: "initial live generation + initial real Critic audit",
                    2: "targeted structured repair candidate + fresh real Critic audit",
                    3: "deterministic B7-B9 assembly from Revision 2 + fresh real Critic audit",
                    4: "deterministic approved-IP-summary correction + fresh real Critic audit",
                }.get(row["number"], ""),
                "status": row["status"],
                "reason": row["reason"],
                "snapshot_digest": row["snapshot_hash"],
                "audit_id": row["audit_id"],
                "parent_number": row["parent_number"],
                "parent_digest": row["parent_digest"],
                "parent_audit_id": row["parent_audit_id"],
                "audit_execution_status": audit.get("audit_execution_status"),
                "document_quality_status": audit.get("document_quality_status"),
                "candidate_acceptance_status": audit.get("candidate_acceptance_status"),
                "human_approval_status": audit.get("human_approval_status"),
                "publication_eligibility": audit.get("publication_eligibility"),
                "quality_score": audit.get("quality_score"),
                "raw_quality_score": audit.get("raw_quality_score"),
                "grounding_ratio": audit.get("grounding_ratio"),
                "hallucination_score": audit.get("hallucination_score"),
                "findings_count": len(findings),
                "blocking_findings_count": sum(
                    1
                    for finding in findings
                    if str(finding.get("severity") or "").lower()
                    in {"high", "critical"}
                ),
                "document_sha256": sb.canonical_digest(
                    json.loads(row["document"] or "{}")
                ),
            }
        )
    payload = {
        "phase": "5.14F",
        "run_id": sb.LIVE_RUN_ID,
        "run_status": run["status"],
        "current_version": run["current_version"],
        "revisions": revisions,
        "working_revision": None,
        "note": (
            "Revisions 2-4 are rejected. No accepted/final working revision exists for "
            "Scenario B; the run is failed at current_version 4."
        ),
    }
    _json(DOCS / "phase5.14-revision-comparison.json", payload)
    return payload


def main() -> int:
    audit = build_audit_report()
    comparison = build_revision_comparison()
    print(
        json.dumps(
            {
                "audit_report": "docs/fin-509/phase5.14-audit-report.json",
                "revision_comparison": "docs/fin-509/phase5.14-revision-comparison.json",
                "audit_entry_id": audit["audit_entry_id"],
                "five_statuses": audit["five_statuses"],
                "revisions": [
                    (
                        item["number"],
                        item["status"],
                        item["document_quality_status"],
                        item["candidate_acceptance_status"],
                    )
                    for item in comparison["revisions"]
                ],
                "external_writes": 0,
                "paid_calls": 0,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
