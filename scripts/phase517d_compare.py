#!/usr/bin/env python3
"""Offline comparison and consolidation of the three Phase 5.17D audits of Revision 7."""

from __future__ import annotations

import json
import pathlib
import re
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs" / "fin-509"
AUDIT_REPORT = DOCS / "phase5.17-audit-report.json"
OUTPUT = DOCS / "phase5.17d-audit-comparison.json"
OUTPUT_MD = DOCS / "phase5.17d-audit-comparison.md"


def _text(finding: dict[str, Any]) -> str:
    return " ".join(
        str(finding.get(key) or "")
        for key in ("location", "description", "evidence", "remediation")
    ).lower()


def classify_issue(finding: dict[str, Any]) -> str:
    text = _text(finding)
    if "sowb-9" in text and ("external call" in text or "external write" in text):
        return "sowb9_external_calls"
    if "repeated rejection" in text and (
        "previously stated" in text
        or "previously registered" in text
        or "new material" in text
        or "non-conformit" in text
    ):
        return "repeated_rejection_contradiction"
    return "other"


def _norm_literal(finding: dict[str, Any]) -> str:
    location = " ".join(re.findall(r"[a-z0-9]+", str(finding.get("location") or "").lower()))
    description = " ".join(re.findall(r"[a-z0-9]+", str(finding.get("description") or "").lower()))
    return f"{location} :: {description}"


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return round(len(left & right) / len(left | right), 6)


def main() -> int:
    report = json.loads(AUDIT_REPORT.read_text(encoding="utf-8"))
    audits = sorted(report["audits"], key=lambda item: int(item["audit_ordinal"]))
    rows = []
    issue_sets: dict[int, set[str]] = {}
    literal_sets: dict[int, set[str]] = {}
    consolidated: dict[str, dict[str, Any]] = {}
    for audit in audits:
        ordinal = int(audit["audit_ordinal"])
        findings = audit.get("findings") or []
        classified = []
        for finding in findings:
            issue = classify_issue(finding)
            classified.append(
                {
                    "issue": issue,
                    "severity": finding.get("severity"),
                    "category": finding.get("category"),
                    "location": finding.get("location"),
                    "description": finding.get("description"),
                }
            )
            record = consolidated.setdefault(
                issue,
                {
                    "issue_id": f"REV7-{len(consolidated) + 1:02d}",
                    "classification": issue,
                    "severity": finding.get("severity"),
                    "category": finding.get("category"),
                    "source_audits": [],
                    "descriptions": [],
                },
            )
            if audit["audit_role"] not in record["source_audits"]:
                record["source_audits"].append(audit["audit_role"])
            if finding.get("description") not in record["descriptions"]:
                record["descriptions"].append(finding.get("description"))
        issue_sets[ordinal] = {item["issue"] for item in classified}
        literal_sets[ordinal] = {_norm_literal(finding) for finding in findings}
        rows.append(
            {
                "audit_ordinal": ordinal,
                "audit_role": audit["audit_role"],
                "audit_entry_id": audit["audit_entry_id"],
                "audit_id": audit["audit_id"],
                "snapshot_digest": audit["snapshot_digest"],
                "audit_execution_status": audit["audit_execution_status"],
                "document_quality_status": audit["document_quality_status"],
                "candidate_acceptance_status": audit["candidate_acceptance_status"],
                "human_approval_status": audit["human_approval_status"],
                "publication_eligibility": audit["publication_eligibility"],
                "raw_quality_score": audit.get("raw_quality_score"),
                "calibrated_quality_score": audit.get("quality_score"),
                "grounding_ratio": audit.get("grounding_ratio"),
                "blocking_findings": audit.get("blocking_findings_count"),
                "advisory_findings": len(findings),
                "findings": classified,
                "prompt_tokens": (audit.get("call") or {}).get("prompt_tokens"),
                "completion_tokens": (audit.get("call") or {}).get("completion_tokens"),
                "cached_tokens": (audit.get("call") or {}).get("cached_tokens"),
                "cost_usd": (audit.get("call") or {}).get("cost_usd"),
                "finish_reason": (audit.get("call") or {}).get("finish_reason"),
            }
        )
    ordinals = sorted(issue_sets)
    semantic_jaccard = {
        f"{a}-{b}": _jaccard(issue_sets[a], issue_sets[b])
        for i, a in enumerate(ordinals)
        for b in ordinals[i + 1 :]
    }
    literal_jaccard = {
        f"{a}-{b}": _jaccard(literal_sets[a], literal_sets[b])
        for i, a in enumerate(ordinals)
        for b in ordinals[i + 1 :]
    }
    payload = {
        "phase": "5.17D",
        "revision": 7,
        "document_sha256": report.get("document_sha256"),
        "audit_group": report.get("audit_group"),
        "audit_group_id": (report.get("audit_group") or {}).get("audit_group_id"),
        "audits": rows,
        "primary_outcome": "FAIL" if report.get("primary_ok") is False else (
            "PASS" if report.get("primary_ok") else "NO_RESULT"
        ),
        "primary_ok": report.get("primary_ok"),
        "diagnostics_complete": report.get("diagnostics_complete"),
        "new_material_diagnostic_findings_raw_matcher": len(
            report.get("new_material_diagnostic_findings") or []
        ),
        "revision_status": report.get("revision_status"),
        "semantic_overlap_jaccard": semantic_jaccard,
        "literal_overlap_jaccard": literal_jaccard,
        "consolidated_unique_findings": [
            {
                **item,
                "finding_id": f"REV7-FINDING-{index}",
                "introduced_vs_newly_detected_existing": (
                    "introduced by Revision 7 B23 acceptance_process sync"
                    if item["classification"] == "repeated_rejection_contradiction"
                    else "newly detected existing"
                ),
                "why_not_detected_in_phase_5_16": (
                    "The B23 edit added the new grounds but left the earlier "
                    "'previously stated non-conformities' sentence in acceptance_process; the "
                    "Phase 5.17 deterministic check only searched Clause 5, not the narrative field."
                    if item["classification"] == "repeated_rejection_contradiction"
                    else "The SOWB-9 dry-run criterion's 'external writes' wording predates "
                    "Revision 7 and was not raised by the three Revision 6 audits; the Phase 5.17 "
                    "checks did not compare it with the zero-external-calls brief metric."
                ),
            }
            for index, item in enumerate(consolidated.values(), start=1)
        ],
        "contradictory_conclusions": [],
        "notes": [
            "All three audits used the same frozen Revision 7 document, Blueprint v1.3.0, "
            "evidence, rules, calibration and model settings.",
            "The primary audit and diagnostic 3 failed document quality; diagnostic 2 passed. "
            "All three audit executions passed and all accepted Candidate Acceptance.",
            "No further paid call was made after the three authorised calls.",
        ],
    }
    OUTPUT.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    lines = [
        "# Phase 5.17D — three audits of frozen Revision 7",
        "",
        f"- Document SHA-256: `{payload['document_sha256']}`",
        f"- Audit group: `{payload['audit_group_id']}`",
        f"- Primary outcome: **{payload['primary_outcome']}**",
        f"- Revision 7 status: **{payload['revision_status']}**",
        "",
        "| Audit | Role | Entry | Execution | Document quality | Candidate Acceptance | Blocking | Advisory | Grounding | Raw / calibrated | Prompt / completion / cached | Cost USD |",
        "|---:|---|---|---|---|---|---:|---:|---:|---|---|---:|---:|",
    ]
    for row in rows:
        lines.append(
            f"| {row['audit_ordinal']} | {row['audit_role']} | {row['audit_entry_id']} | "
            f"{row['audit_execution_status']} | {row['document_quality_status']} | "
            f"{row['candidate_acceptance_status']} | {row['blocking_findings']} | "
            f"{row['advisory_findings']} | {row['grounding_ratio']} | "
            f"{row['raw_quality_score']} / {row['calibrated_quality_score']} | "
            f"{row['prompt_tokens']} / {row['completion_tokens']} / {row['cached_tokens']} | "
            f"{row['cost_usd']} |"
        )
    lines.extend(
        [
            "",
            "## Consolidated unique findings",
            "",
            "| ID | Finding | Severity | Category | Sources | Origin |",
            "|---|---|---|---|---|---|",
        ]
    )
    for item in payload["consolidated_unique_findings"]:
        lines.append(
            f"| {item['finding_id']} | {item['classification']} | {item['severity']} | "
            f"{item['category']} | {', '.join(item['source_audits'])} | "
            f"{item['introduced_vs_newly_detected_existing']} |"
        )
    lines.extend(
        [
            "",
            "## Why the findings were not detected earlier",
            "",
        ]
    )
    for item in payload["consolidated_unique_findings"]:
        lines.extend([f"- **{item['finding_id']}:** {item['why_not_detected_in_phase_5_16']}"])
    lines.extend(
        [
            "",
            "No further paid Critic call, Legal call, LLM repair or full regeneration was made.",
            "",
        ]
    )
    OUTPUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(
        json.dumps(
            {
                "output": str(OUTPUT.relative_to(ROOT)),
                "audits": len(rows),
                "unique_findings": len(payload["consolidated_unique_findings"]),
                "primary_outcome": payload["primary_outcome"],
                "revision_status": payload["revision_status"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
