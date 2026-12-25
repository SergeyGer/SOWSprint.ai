#!/usr/bin/env python
"""Validate Scenario B offline and print the mock-audit/approval preparation report.

Read-only: no provider, network, Jira/Notion, or production store is called.  Exit code 0 means
the fixtures, deterministic checks, expected trail, and dry-run plan all validate; 1 means a
gap was found.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.review.scenario_b import offline_demonstration  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="print the complete JSON report")
    args = parser.parse_args(argv)
    demonstration = offline_demonstration()
    report = demonstration["validation"]
    if args.json:
        print(json.dumps(demonstration, indent=2, ensure_ascii=False))
        return 0 if report["ok"] else 1
    blueprint = report.get("blueprint") or {}
    commercial = report.get("commercial") or {}
    plan = report.get("test_plan") or {}
    audit = report.get("audit_demo") or {}
    print("Scenario B offline validation")
    print(f"  result: {'READY (offline)' if report['ok'] else 'NOT READY'}")
    print(
        f"  blueprint: {blueprint.get('id')} v{blueprint.get('version')} sha256={blueprint.get('sha256')}"
    )
    print(
        "  commercial: "
        f"{commercial.get('currency')} {commercial.get('total_value_usd')} "
        f"in {commercial.get('payment_count')} payments "
        f"({commercial.get('percentage_total')}%)"
    )
    print(
        "  audit demo: "
        f"parent={audit.get('parent_document_quality')} "
        f"candidate={audit.get('candidate_document_quality')} "
        f"acceptance={audit.get('candidate_acceptance')} "
        f"human_approval={audit.get('human_approval')} "
        f"publication={audit.get('publication_eligibility')}"
    )
    print(
        "  test plan: "
        f"environment={plan.get('environment')} dry_run={plan.get('dry_run')} "
        f"calls={plan.get('calls')} counts={plan.get('counts')}"
    )
    print(f"  approval binding digest: {report.get('approval_binding_digest')}")
    print(f"  dry-run preview entries: {demonstration.get('dry_run_preview_count')}")
    for item in report.get("checks") or []:
        status = "ok" if item["ok"] else "FAIL"
        print(f"  [{status}] {item['name']}")
        for error in item["errors"]:
            print(f"       {error}")
    if report["ok"]:
        return 0
    print("Errors:")
    for error in report.get("errors") or []:
        print(f"  - {error}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
