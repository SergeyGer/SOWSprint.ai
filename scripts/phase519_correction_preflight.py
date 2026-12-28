#!/usr/bin/env python3
"""Preflight CLI for the pending B28-corrected Revision 8 audit.

Reads the prepared pending config, pending authorization, ledger, corrected candidate and
corrected evidence; evaluates blockers; and, with ``--live``, refuses unless every blocker
is clear.  No paid, network, store or audit-trail call is made.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.review import scenario_b_b28 as b28  # noqa: E402
from sowsprint.review import scenario_b_correction_preflight as gate  # noqa: E402
from sowsprint.review.scenario_b_fixtures import canonical_digest  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
CONFIG = DOCS / "scenario-b" / "controlled-live-config-v1.7.0-pending.json"
AUTHORIZATION = DOCS / "phase5.19-correction-authorization-pending.json"
LEDGER = DOCS / "phase5.12b-budget.json"
CANDIDATE = DOCS / "phase5.19-correction-revision-8-candidate.json"
EVIDENCE = DOCS / "phase5.19-correction-evidence.txt"
EVIDENCE_CHECK = DOCS / "phase5.19-correction-b28-checks.json"


def _read(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha(path: pathlib.Path) -> str:
    return __import__("hashlib").sha256(path.read_bytes()).hexdigest()


def build_preflight() -> dict:
    config = _read(CONFIG)
    authorization = _read(AUTHORIZATION)
    ledger = _read(LEDGER)
    candidate = _read(CANDIDATE)
    corrected_sha = canonical_digest(candidate["document"])
    evidence = EVIDENCE.read_text(encoding="utf-8")
    b28_check = b28.check_b28_history(
        candidate["document"],
        artifact=candidate,
        pdf_text=candidate["pdf"]["text"],
        evidence_text=evidence,
    )
    evidence_check = b28.check_b28_history(candidate["document"], evidence_text=evidence)
    projected = float(
        (config.get("b28_correction") or {}).get("projected_worst_case_total_usd") or 0
    )
    per_call = float(
        (config.get("b28_correction") or {}).get("projected_worst_case_per_call_usd") or 0
    )
    group = (config.get("live_authorisation") or {}).get("audit_group_id")
    result = gate.evaluate_preflight(
        config=config,
        authorization=authorization,
        ledger=ledger,
        candidate=candidate,
        candidate_document_sha256=corrected_sha,
        candidate_file_sha256=_sha(CANDIDATE),
        corrected_evidence_sha256=_sha(EVIDENCE),
        corrected_evidence_check=evidence_check,
        b28_check=b28_check,
        projected_worst_case_total_usd=projected,
        projected_worst_case_per_call_usd=per_call,
        audit_group_id=group,
        shown_digest=corrected_sha,
        historical_invariants_ok=True,
        expected_audit_group_id=group,
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="attempt the live paid-audit gate")
    parser.add_argument("--json", action="store_true", help="print the complete preflight JSON")
    args = parser.parse_args(argv)
    result = build_preflight()
    if args.live:
        try:
            gate.assert_live_allowed(result)
        except gate.LiveCallRefused as exc:
            payload = {
                "live_path": "--live",
                "refused": True,
                "ready_for_live": False,
                "blocker_codes": result["blocker_codes"],
                "blockers": result["blockers"],
                "exception": str(exc),
                "paid_calls_made": 0,
                "network_calls_made": 0,
            }
            print(json.dumps(payload, indent=2, sort_keys=True))
            return 2
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(
            json.dumps(
                {
                    "ready_for_live": result["ready_for_live"],
                    "status": result["status"],
                    "blocker_codes": result["blocker_codes"],
                    "paid_calls_made_by_preflight": result[
                        "paid_calls_made_by_preflight"
                    ],
                    "network_calls_made_by_preflight": result[
                        "network_calls_made_by_preflight"
                    ],
                },
                indent=2,
                sort_keys=True,
            )
        )
    return 0 if result["ready_for_live"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
