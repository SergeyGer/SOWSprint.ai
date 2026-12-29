#!/usr/bin/env python3
"""Evaluate the Phase 5.20A/5.20B Revision 9 preflight gate.

Offline only.  The prepared state is pending owner authorization and must refuse the live
path.  ``--live`` never calls a model; it records the refusal with zero paid/network calls.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.review import scenario_b_revision9 as r9  # noqa: E402
from sowsprint.review import scenario_b_revision9_preflight as preflight_mod  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"
CONFIG = FIXTURES / "controlled-live-config-v1.8.0-pending.json"
AUTH = DOCS / "phase5.20a-authorization-pending.json"
LEDGER = DOCS / "phase5.12b-budget.json"
CANDIDATE = DOCS / "phase5.20a-revision-9-candidate.json"
EVIDENCE = DOCS / "phase5.20a-evidence.txt"
CHECKS = DOCS / "phase5.20a-checks.json"
HISTORICAL = DOCS / "phase5.20a-historical-invariants.json"
REFUSAL = DOCS / "phase5.20a-v1.7-refusal.json"
PROVENANCE = DOCS / "phase5.20a-clarification-provenance.json"
REQUEST = DOCS / "phase5.20a-critic-request.json"
LIVE_REFUSAL = DOCS / "phase5.20a-live-refusal.json"
PREFLIGHT = DOCS / "phase5.20a-preflight.json"


def read(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def evaluate() -> dict[str, Any]:
    config = read(CONFIG)
    authorization = read(AUTH)
    ledger = read(LEDGER)
    candidate = read(CANDIDATE)
    checks = read(CHECKS)
    historical = read(HISTORICAL)
    refusal = read(REFUSAL)
    provenance = read(PROVENANCE)
    request_artifact = read(REQUEST)
    request_check = r9.check_request_content(request_artifact.get("request") or {})
    audit_group = (config.get("live_authorisation") or {}).get("audit_group_id")
    projected = authorization.get("projected_worst_case_total_usd")
    return preflight_mod.evaluate_preflight(
        config=config,
        authorization=authorization,
        ledger=ledger,
        candidate=candidate,
        candidate_document_sha256=candidate["document_sha256"],
        evidence_sha256=hashlib_sha(EVIDENCE),
        expected_audit_group_id=audit_group,
        checks=checks,
        historical=historical,
        refusal_record=refusal,
        request_check=request_check,
        clarification_provenance=provenance,
        projected_worst_case_total_usd=projected,
        projected_worst_case_per_call_usd=authorization.get(
            "projected_worst_case_per_call_usd"
        ),
        shown_digest=candidate["document_sha256"],
    )


def hashlib_sha(path: pathlib.Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: pathlib.Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--live",
        action="store_true",
        help="request the paid live path; refused while authorization is pending",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="refresh phase5.20a-preflight.json with the evaluated result",
    )
    args = parser.parse_args()
    result = evaluate()
    if args.write:
        write_json(PREFLIGHT, result)
    if args.live:
        try:
            preflight_mod.assert_live_allowed(result)
        except preflight_mod.LiveCallRefused as exc:
            refusal = {
                "phase": preflight_mod.PHASE,
                "generated_at_utc": r9.FIXED_GENERATED_AT,
                "live_path": "--live",
                "refused": True,
                "ready_for_live": False,
                "blocker_codes": result["blocker_codes"],
                "blockers": result["blockers"],
                "exception": str(exc),
                "paid_calls_made": 0,
                "network_calls_made": 0,
                "audit_trail_entries_added": 0,
                "live_store_revision_rows_added": 0,
                "note": (
                    "The --live path refuses while the Revision 9 authorization is pending. "
                    "This record is produced by the preflight gate; no paid or network call "
                    "is attempted."
                ),
            }
            write_json(LIVE_REFUSAL, refusal)
            print(json.dumps(refusal, indent=2, sort_keys=True))
            return 2
        # A future owner-authorized runner would continue here.  Phase 5.20A deliberately
        # implements no live call path beyond the gate.
        print(
            json.dumps(
                {
                    "phase": preflight_mod.PHASE,
                    "live_path": "--live",
                    "refused": True,
                    "reason": "no live runner is implemented in Phase 5.20A",
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if not result["blocked"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
