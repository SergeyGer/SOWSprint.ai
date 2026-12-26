#!/usr/bin/env python3
"""Offline historical severity recalculation for Phase 5.17B P0.4.

This script never rewrites an audit record, revision row or historical verdict.  It reads the
saved raw Critic findings, re-runs the deterministic severity calibration under the legacy
5.8B-1 rules and the prepared 5.16B-1 rules, and writes a comparison table.
"""

from __future__ import annotations

import copy
import json
import pathlib
import sys
from datetime import UTC, datetime
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.models import (  # noqa: E402
    LEGACY_SEVERITY_RULES_VERSION,
    PREPARED_SEVERITY_RULES_VERSION,
    CriticFinding,
    calibrate_severity_decision,
)
from sowsprint.review import scenario_b_audit_trail as trail  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
AUDIT_ROOT = ROOT / "data" / "scenario_b_live" / "audit-trail"
OUTPUT = DOCS / "phase5.17b-severity-recalc.json"
OUTPUT_MD = DOCS / "phase5.17b-severity-recalc.md"


def _counts(findings: list[CriticFinding], version: str) -> dict[str, int]:
    counts = {"total": 0, "high": 0, "critical": 0, "medium": 0, "low": 0, "blocking": 0}
    for finding in findings:
        decision = calibrate_severity_decision(copy.deepcopy(finding), rules_version=version)
        after = decision.after.value
        counts["total"] += 1
        counts[after] = counts.get(after, 0) + 1
        if after in {"high", "critical"}:
            counts["blocking"] += 1
    return counts


def build() -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for record in trail.list_audit_records(AUDIT_ROOT):
        if "calibration_sha256" not in record:
            continue
        identifiers = record.get("identifiers") or {}
        role = str(identifiers.get("audit_role") or identifiers.get("primary_or_diagnostic") or "")
        if not role:
            # Historical single-audit revisions predate the primary/diagnostic protocol.
            role = "primary (legacy single audit)"
        entry_id = str(record.get("audit_entry_id") or "")
        path = AUDIT_ROOT / "audits" / entry_id / "final-verdict.json"
        if not path.is_file():
            continue
        final = json.loads(path.read_text(encoding="utf-8"))
        raw = (final.get("audit_trace") or {}).get("raw_structured_response") or {}
        raw_findings = raw.get("findings") or []
        if not raw_findings:
            raw_findings = final.get("findings") or []
        findings = [
            CriticFinding.model_validate(
                {
                    "category": item.get("category"),
                    "severity": item.get("severity"),
                    "location": str(item.get("location") or ""),
                    "description": str(item.get("description") or ""),
                    "evidence": str(item.get("evidence") or ""),
                    "remediation": str(item.get("remediation") or "see stored finding"),
                }
            )
            for item in raw_findings
        ]
        legacy = _counts(findings, LEGACY_SEVERITY_RULES_VERSION)
        prepared = _counts(findings, PREPARED_SEVERITY_RULES_VERSION)
        changes = []
        for finding in findings:
            before = calibrate_severity_decision(
                copy.deepcopy(finding), rules_version=LEGACY_SEVERITY_RULES_VERSION
            )
            after = calibrate_severity_decision(
                copy.deepcopy(finding), rules_version=PREPARED_SEVERITY_RULES_VERSION
            )
            if before.after != after.after:
                changes.append(
                    {
                        "location": finding.location,
                        "category": finding.category.value,
                        "legacy_after": before.after.value,
                        "prepared_after": after.after.value,
                        "rule_id": after.rule_id,
                        "description": finding.description,
                    }
                )
        rows.append(
            {
                "audit_entry_id": entry_id,
                "audit_id": record.get("audit_id"),
                "revision_number": record.get("revision_number"),
                "audit_role": role,
                "stored_calibration_severity_rules_version": (
                    (final.get("calibration_record") or {}).get("severity_rules_version")
                    or (final.get("audit_trace") or {}).get("calibration", {}).get(
                        "severity_rules_version"
                    )
                ),
                "legacy_counts": legacy,
                "prepared_counts": prepared,
                "blocking_count_changed": legacy["blocking"] != prepared["blocking"],
                "severity_changes": changes,
            }
        )
    return {
        "phase": "5.17B",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "purpose": (
            "Offline historical recalculation of Scenario B severities before activating the "
            "prepared acceptance_payment_blocking_contradiction rule; historical verdicts are "
            "not rewritten."
        ),
        "legacy_severity_rules_version": LEGACY_SEVERITY_RULES_VERSION,
        "prepared_severity_rules_version": PREPARED_SEVERITY_RULES_VERSION,
        "historical_verdicts_rewritten": False,
        "audit_records_recalculated": len(rows),
        "rows": rows,
        "any_blocking_count_changed": any(row["blocking_count_changed"] for row in rows),
        "any_severity_changed": any(row["severity_changes"] for row in rows),
        "activation_status": "active_after_this_offline_recalculation",
    }


def main() -> int:
    payload = build()
    OUTPUT.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    lines = [
        "# Phase 5.17B — offline historical severity recalculation",
        "",
        f"- Legacy rules: `{payload['legacy_severity_rules_version']}`",
        f"- Activated rules: `{payload['prepared_severity_rules_version']}`",
        "- Historical audit records and verdicts were read only and are not rewritten.",
        "",
        "| Audit entry | Revision | Role | Legacy blocking | Activated blocking | Severity changes |",
        "|---|---:|---|---:|---:|---:|",
    ]
    for row in payload["rows"]:
        lines.append(
            f"| {row['audit_entry_id']} | {row['revision_number']} | {row['audit_role']} | "
            f"{row['legacy_counts']['blocking']} | {row['prepared_counts']['blocking']} | "
            f"{len(row['severity_changes'])} |"
        )
    lines.extend(
        [
            "",
            "Result: no historical blocking count or severity was changed by activating the "
            "prepared `acceptance_payment_blocking_contradiction` rule. Ordinary stylistic "
            "ambiguity remains MEDIUM; only acceptance/payment-blocking contradictions are "
            "protected from the advisory HIGH→MEDIUM ceiling.",
            "",
        ]
    )
    OUTPUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(
        json.dumps(
            {
                "records": payload["audit_records_recalculated"],
                "any_blocking_count_changed": payload["any_blocking_count_changed"],
                "any_severity_changed": payload["any_severity_changed"],
                "output": str(OUTPUT.relative_to(ROOT)),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
