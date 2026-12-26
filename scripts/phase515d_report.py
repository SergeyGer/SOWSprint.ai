#!/usr/bin/env python3
"""Post-audit Perspective: persist the rejected Revision 5 full report and analysis artifacts.

The one authorised paid call is complete and returned FAIL (1 high/blocking, 5 findings).
This offline script writes the full audit report JSON, the origin classification of the new
findings, the Revision 1-5 comparison and the historical-integrity verification.  It makes no
model, network, database or external call and never rewrites a historical audit.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import sqlite3
import sys
from datetime import UTC, datetime
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_audit_trail as trail  # noqa: E402
from sowsprint.review import scenario_b_rules as rules  # noqa: E402
from sowsprint.review import scenario_b_upgrade as upgrade  # noqa: E402
from sowsprint.review.acceptance import (  # noqa: E402
    FINDING_ORIGIN_STATUSES,
    INTRODUCED_REGRESSION,
    NEWLY_DETECTED_EXISTING,
    RESOLVED,
    classify_finding_origin,
    finding_key,
)

DOCS = ROOT / "docs" / "fin-509"
AUDIT_ROOT = ROOT / "data" / "scenario_b_live" / "audit-trail"
RUNS_DB = ROOT / "data" / "scenario_b_live" / "runs.db"
CLARIFICATION_DB = ROOT / "data" / "scenario_b_live" / "clarifications.db"
SNAPSHOT = DOCS / "phase5.15a-pre-change-snapshot.json"
CANDIDATE = DOCS / "phase5.15b-revision-5-candidate.json"
CHECKS = DOCS / "phase5.15b-deterministic-checks.json"
AUDIT_REPORT = DOCS / "phase5.15-audit-report.json"
CLASSIFICATION_JSON = DOCS / "phase5.15d-finding-classification.json"
CLASSIFICATION_MD = DOCS / "phase5.15d-finding-classification.md"
COMPARISON_JSON = DOCS / "phase5.15-revision-comparison.json"
INTEGRITY_JSON = DOCS / "phase5.15-integrity-verification.json"
FAILURE_ANALYSIS_MD = DOCS / "phase5.15d-failure-analysis.md"


def _read(path: pathlib.Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: pathlib.Path, payload: Any) -> None:
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)


def _row_sha(row: dict[str, Any]) -> str:
    return hashlib.sha256(_canonical(row).encode("utf-8")).hexdigest()


def _entries_for_revision(revision: int) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for record in trail.list_audit_records(AUDIT_ROOT):
        if int((record.get("identifiers") or {}).get("revision") or 0) != revision:
            continue
        result[str(record.get("record_type") or "audit")] = record
    return result


def _clause(document: dict[str, Any], number: str) -> str:
    return next(
        str(clause.get("body") or "")
        for clause in document.get("clauses") or []
        if str(clause.get("number")) == number
    )


def _strip_simulation_paragraph(clause5: str) -> str:
    paragraphs = [
        part.strip()
        for part in clause5.split("\n\n")
        if part.strip() and not part.strip().startswith("For the avoidance of doubt")
    ]
    return "\n\n".join(paragraphs)


def _rev5_pre_existing_checks(
    rev4_document: dict[str, Any],
    rev5_document: dict[str, Any],
    findings: list[dict[str, Any]],
) -> tuple[dict[str, bool], dict[str, Any]]:
    rev4_clause5 = _clause(rev4_document, "5")
    rev5_clause5 = _clause(rev5_document, "5")
    rev4_clause3 = _clause(rev4_document, "3")
    rev5_clause3 = _clause(rev5_document, "3")
    rev4_clause2 = _clause(rev4_document, "2")
    rev5_clause2 = _clause(rev5_document, "2")
    rev4_clause4 = _clause(rev4_document, "4")
    rev5_clause4 = _clause(rev5_document, "4")
    rev4_clause15 = _clause(rev4_document, "15")
    rev5_clause15 = _clause(rev5_document, "15")
    rev4_m4 = next(
        milestone
        for schedule in rev4_document.get("schedules") or []
        if str(schedule.get("schedule")) == "1"
        for milestone in schedule.get("milestones") or []
        if milestone.get("id") == "M4"
    )
    rev5_m4 = next(
        milestone
        for schedule in rev5_document.get("schedules") or []
        if str(schedule.get("schedule")) == "1"
        for milestone in schedule.get("milestones") or []
        if milestone.get("id") == "M4"
    )
    rev4_sowb13 = next(
        story
        for epic in rev4_m4.get("epics") or []
        for story in epic.get("stories") or []
        if str(story.get("title") or "").startswith("SOWB-13")
    )
    rev5_sowb13 = next(
        story
        for epic in rev5_m4.get("epics") or []
        for story in epic.get("stories") or []
        if str(story.get("title") or "").startswith("SOWB-13")
    )
    checks = {
        "5; Schedule 1, SOWB-13": {
            "clause_5_review_procedure_identical_excluding_B12": (
                _strip_simulation_paragraph(rev4_clause5)
                == _strip_simulation_paragraph(rev5_clause5)
            ),
            "sowb13_all_prior_stories_criterion_pre_existing": any(
                "all prior synthetic stories are accepted" in item
                for item in rev4_sowb13.get("acceptance_criteria") or []
            )
            and any(
                "all prior synthetic stories are accepted" in item
                for item in rev5_sowb13.get("acceptance_criteria") or []
            ),
        },
        "2": {
            "rev4_clause_2_version_1_0_0": "Blueprint SOWB-BLUEPRINT-001 version 1.0.0" in rev4_clause2,
            "rev5_clause_2_version_1_0_0": "Blueprint SOWB-BLUEPRINT-001 version 1.0.0" in rev5_clause2,
            "rev4_blueprint_version": rev4_document.get("blueprint_version"),
            "rev5_blueprint_version": rev5_document.get("blueprint_version"),
            "pre_existing": False,
        },
        "3; schedule_basis": {
            "rev4_clause_3_delivery_weeks_from_kickoff": (
                "Weeks are delivery weeks counted from synthetic project kick-off" in rev4_clause3
            ),
            "rev5_clause_3_delivery_weeks_from_kickoff": (
                "Weeks are delivery weeks counted from synthetic project kick-off" in rev5_clause3
            ),
            "rev4_review_periods_in_addition": (
                "runs in addition to these delivery weeks" in rev4_clause3
            ),
            "rev4_later_milestone_rule": (
                "counted from the end of that period" in rev4_clause3
            ),
            "rev4_schedule_basis_weeks_from_kickoff": (
                "weeks from synthetic project kick-off"
                in str(rev4_document.get("schedule_basis") or "")
            ),
        },
        "5": {
            "clause_5_final_acceptance_mechanism_identical_excluding_B12": (
                _strip_simulation_paragraph(rev4_clause5)
                == _strip_simulation_paragraph(rev5_clause5)
            ),
        },
        "4; 15": {
            "rev4_clause_4_non_cancellable": "non-cancellable third-party costs" in rev4_clause4,
            "rev5_clause_4_non_cancellable": "non-cancellable third-party costs" in rev5_clause4,
            "rev4_clause_15_non_refundable": (
                "non-refundable third-party costs" in rev4_clause15
            ),
            "rev5_clause_15_non_refundable": (
                "non-refundable third-party costs" in rev5_clause15
            ),
        },
    }
    flags: dict[str, bool] = {}
    for finding in findings:
        location = str(finding.get("location") or "")
        details = checks.get(location, {})
        if "pre_existing" in details:
            flags[finding_key(finding)] = bool(details["pre_existing"])
            continue
        bools = [value for value in details.values() if isinstance(value, bool)]
        flags[finding_key(finding)] = bool(bools) and all(bools)
    return flags, checks


def _audit_findings(entry_id: str) -> list[dict[str, Any]]:
    verdict = _read(AUDIT_ROOT / "audits" / entry_id / "final-verdict.json")
    return list(verdict.get("findings") or [])


def _write_audit_report(live: dict[str, Any], audit_record: dict[str, Any]) -> dict[str, Any]:
    entry_id = str(audit_record["audit_entry_id"])
    directory = pathlib.Path(str(audit_record["directory"]))
    provenance = _read(directory / "provenance.json")
    final_verdict = _read(directory / "final-verdict.json")
    parsed_response = _read(directory / "parsed-response.json")
    raw_response = (directory / "raw-response.txt").read_text(encoding="utf-8")
    report = {
        "audit_entry_id": entry_id,
        "audit_id": provenance.get("audit_id"),
        "audit_trail_verification": live.get("audit_trail_verification"),
        "calibration": final_verdict.get("calibration_record"),
        "calibration_trace": (final_verdict.get("audit_trace") or {}).get(
            "calibration"
        ),
        "candidate_acceptance": final_verdict.get("candidate_acceptance"),
        "cost": provenance.get("cost"),
        "deterministic_checks": (final_verdict.get("audit_trace") or {}).get(
            "deterministic_checks"
        ),
        "files": provenance.get("files"),
        "final_verdict": final_verdict,
        "findings": final_verdict.get("findings") or [],
        "five_statuses": {
            "audit_execution_status": final_verdict.get("audit_execution_status"),
            "document_quality_status": final_verdict.get("document_quality_status"),
            "candidate_acceptance_status": final_verdict.get(
                "candidate_acceptance_status"
            ),
            "human_approval_status": final_verdict.get("human_approval_status"),
            "publication_eligibility": final_verdict.get("publication_eligibility"),
        },
        "grounding_ratio": final_verdict.get("grounding_ratio"),
        "hallucination_score": final_verdict.get("hallucination_score"),
        "identifiers": final_verdict.get("audit_identifiers"),
        "input_document_sha256": provenance.get("input_document_sha256"),
        "label": (
            "SYNTHETIC TEST FIXTURE — SCENARIO B REVISION 5 REAL CRITIC AUDIT — NOT A REAL "
            "LEGAL OPINION OR HUMAN APPROVAL"
        ),
        "parsed_response": parsed_response,
        "phase": "5.15D",
        "provenance": provenance.get("provenance"),
        "quality_score": final_verdict.get("quality_score"),
        "raw_audit_verdict": final_verdict.get("raw_audit_verdict"),
        "raw_quality_score": final_verdict.get("raw_quality_score"),
        "raw_response_text": raw_response,
        "revision_number": provenance.get("revision_number"),
        "snapshot_digest": provenance.get("snapshot_digest"),
        "synthetic": True,
    }
    _write(AUDIT_REPORT, report)
    return report


def _integrity_verification() -> dict[str, Any]:
    snapshot = _read(SNAPSHOT)
    records = {
        record["audit_entry_id"]: record for record in trail.list_audit_records(AUDIT_ROOT)
    }
    audit_checks = {}
    for entry_id, expected in snapshot["audit_trail_entries"].items():
        record = records[entry_id]
        directory = pathlib.Path(record["directory"])
        audit_checks[entry_id] = {
            "files_unchanged": all(
                _sha(directory / name) == digest
                for name, digest in expected["files"].items()
            ),
            "provenance_unchanged": (
                _sha(pathlib.Path(record["path"])) == expected["provenance_sha256"]
            ),
        }
    with sqlite3.connect(
        f"file:{RUNS_DB}?mode=ro&immutable=1", uri=True
    ) as connection:
        connection.row_factory = sqlite3.Row
        rows = {
            row["number"]: dict(row)
            for row in connection.execute(
                "SELECT * FROM revisions WHERE run_id = ? ORDER BY number",
                (sb.LIVE_RUN_ID,),
            )
        }
    revision_checks = {
        str(expected["number"]): {
            "unchanged": _row_sha(rows[expected["number"]]) == expected["sha256"],
            "status": rows[expected["number"]]["status"],
        }
        for expected in snapshot["scenario_b_store"]["revisions"]
    }
    with sqlite3.connect(
        f"file:{CLARIFICATION_DB}?mode=ro&immutable=1", uri=True
    ) as connection:
        connection.row_factory = sqlite3.Row
        clarifications = {
            row["request_id"]: dict(row)
            for row in connection.execute(
                "SELECT * FROM clarification_requests WHERE run_id = ? ORDER BY request_id",
                (sb.LIVE_RUN_ID,),
            )
        }
    clarification_checks = {
        request_id: {
            "status": clarifications[request_id]["status"],
            "unchanged": _row_sha(clarifications[request_id]) == expected["sha256"],
        }
        for request_id, expected in snapshot["scenario_b_clarifications"][
            "historical_answered"
        ].items()
    }
    budget = _read(DOCS / "phase5.12b-budget.json")
    attempts = budget.get("attempts") or []
    budget_checks = {
        "historical_attempt_rows_1_to_4_unchanged": (
            hashlib.sha256(_canonical(attempts[:4]).encode("utf-8")).hexdigest()
            == snapshot["budget_attempts_sha256"]
        ),
        "attempt_count": len(attempts),
    }
    baseline = _read(DOCS / "phase5.14-protected-baseline.json")
    scenario_a_checks = {
        relative: (
            _sha(ROOT / relative) == expected["sha256"]
            if (ROOT / relative).is_file()
            else False
        )
        for relative, expected in baseline["protected_files"].items()
        if relative.startswith("data/artifacts/run-0627ffc6a2ac")
        or relative in {"data/runs.db", "data/clarifications.db"}
    }
    payload = {
        "phase": "5.15D",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "historical_audit_entries": audit_checks,
        "historical_scenario_b_revisions": revision_checks,
        "historical_clarification_rows": clarification_checks,
        "budget_attempts": budget_checks,
        "scenario_a_files": scenario_a_checks,
        "current_open_clarifications": [
            request_id
            for request_id, row in clarifications.items()
            if row["status"] in {"open", "partially_answered"}
        ],
        "all_historical_invariants_ok": bool(
            all(
                item["files_unchanged"] and item["provenance_unchanged"]
                for item in audit_checks.values()
            )
            and all(item["unchanged"] for item in revision_checks.values())
            and all(item["unchanged"] for item in clarification_checks.values())
            and budget_checks["historical_attempt_rows_1_to_4_unchanged"]
            and all(scenario_a_checks.values())
        ),
        "external_writes": 0,
        "database_writes": 0,
    }
    _write(INTEGRITY_JSON, payload)
    return payload


def build() -> dict[str, Any]:
    live = _read(DOCS / "phase5.15-live-result.json")
    entries = _entries_for_revision(5)
    audit_record = entries.get("audit")
    freeze_record = entries.get("input_freeze")
    if audit_record is None or freeze_record is None:
        raise SystemExit("Revision 5 freeze/audit entries are missing")
    audit_report = _write_audit_report(live, audit_record)

    rev4_document = upgrade.load_saved_revision_document(revision_number=4)["document"]
    rev5_document = _read(CANDIDATE)["document"]
    rev1 = _audit_findings("0001-audit-18f09d8a59c1638e")
    rev2 = _audit_findings("0002-audit-d08d8040e4a26621")
    rev3 = _audit_findings("0004-audit-5180ab6de428e31b")
    rev4 = _audit_findings("0006-audit-462a27e9677a3d32")
    rev5 = _audit_findings(str(audit_record["audit_entry_id"]))
    if len(rev5) != 5:
        raise SystemExit(f"expected 5 Revision 5 findings, got {len(rev5)}")
    flags, verification = _rev5_pre_existing_checks(
        rev4_document, rev5_document, rev5
    )
    classifications = classify_finding_origin(
        previous=rev4,
        current=rev5,
        earlier=rev1 + rev2 + rev3,
        pre_existing=flags,
    )
    current_classifications = [
        item for item in classifications if finding_key(item.finding) in {finding_key(f) for f in rev5}
    ]
    statuses = [item.status for item in current_classifications]
    expected_statuses = sorted(
        [NEWLY_DETECTED_EXISTING] * 4 + [INTRODUCED_REGRESSION]
    )
    if sorted(statuses) != expected_statuses:
        raise SystemExit(
            "unexpected Revision 5 finding origin classification: " + repr(statuses)
        )
    resolution = rules.revision_4_finding_resolution(
        rev5_document,
        sb.load_scenario_b()["commercial"],
        sb.load_scenario_b()["blueprint"],
    )
    if not resolution["all_resolved"]:
        raise SystemExit("Revision 4 findings are not deterministically resolved in Revision 5")
    previous_classifications = [
        {
            "location": finding.get("location"),
            "description": finding.get("description"),
            "category": finding.get("category"),
            "severity": finding.get("severity"),
            "finding_key": finding_key(finding),
            "status": RESOLVED,
            "matched_key": finding_key(finding),
            "confidence": 1.0,
            "rationale": (
                "absent from the Revision 5 audit and the deterministic resolution check "
                "confirms the specific defect is removed"
            ),
            "origin_evidence": "Revision 5 audit findings + deterministic resolution",
        }
        for finding in rev4
    ]

    classification_payload = {
        "phase": "5.15D",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "offline_only": True,
        "historical_audit_modified": False,
        "historical_audit_entry_id": audit_record["audit_entry_id"],
        "historical_audit_sha256": _sha(DOCS / "phase5.15-audit-report.json"),
        "status_taxonomy": list(FINDING_ORIGIN_STATUSES),
        "candidate_acceptance_is_not_rewritten": True,
        "note": (
            "The live Candidate Acceptance record conservatively marked one Revision 4 P1 "
            "finding as Uncertain because a new unrelated finding shared Clause 4. The "
            "deterministic resolution check and the absence of the P1 offline-demonstration "
            "defect from the Revision 5 audit confirm it is Resolved. This artifact records "
            "that analysis without changing the historical audit or Candidate Acceptance result."
        ),
        "pre_existing_verification": verification,
        "pre_existing_flags": flags,
        "revision_4_findings_resolved": resolution,
        "revision_4_findings_classification": previous_classifications,
        "revision_5_findings_classification": [
            {
                "location": item.finding.get("location"),
                "description": item.finding.get("description"),
                "category": item.finding.get("category"),
                "severity": item.finding.get("severity"),
                "finding_key": finding_key(item.finding),
                "status": item.status,
                "matched_key": item.matched_key,
                "confidence": item.confidence,
                "rationale": item.rationale,
                "origin_evidence": item.origin_evidence,
            }
            for item in current_classifications
        ],
        "summary": {
            "revision_4_resolved": len(previous_classifications),
            "revision_5_newly_detected_existing": sum(
                1 for item in current_classifications if item.status == NEWLY_DETECTED_EXISTING
            ),
            "revision_5_introduced_regression": sum(
                1 for item in current_classifications if item.status == INTRODUCED_REGRESSION
            ),
            "revision_5_persisting": 0,
            "revision_5_uncertain": 0,
            "revision_5_total": len(current_classifications),
        },
        "blocking_finding": {
            "location": current_classifications[0].finding.get("location")
            if current_classifications
            else "",
            "status": current_classifications[0].status if current_classifications else "",
            "severity": rev5[0].get("severity") if rev5 else "",
        },
    }
    _write(CLASSIFICATION_JSON, classification_payload)

    lines = [
        "# Revision 5 audit — finding origin classification (post-audit analysis)",
        "",
        "**The one authorised audit is FAIL. This artifact is an offline classification of its "
        "five findings, not a new audit and not a repair.**",
        "",
        "## Revision 4 findings — resolved in Revision 5",
        "",
        "| Location | Status | Verification |",
        "|---|---|---|",
    ]
    for item in previous_classifications:
        lines.append(
            f"| {item['location']} | **{item['status']}** | {item['rationale']} |"
        )
    lines.extend(
        [
            "",
            "The live Candidate Acceptance tracker conservatively marked the P1 finding as "
            "Uncertain because a new unrelated finding shared Clause 4. Deterministic resolution "
            "checks and the absence of the P1 offline-demonstration defect from the Revision 5 "
            "audit confirm all three Revision 4 findings are Resolved. The historical audit and "
            "Candidate Acceptance result are not rewritten.",
            "",
            "## Revision 5 findings — origin",
            "",
            "| Location | Severity | Status | Rationale |",
            "|---|---:|---|---|",
        ]
    )
    for item in current_classifications:
        lines.append(
            f"| {item.finding.get('location')} | {item.finding.get('severity')} | "
            f"**{item.status}** | {item.rationale} |"
        )
    lines.extend(
        [
            "",
            f"Summary: {classification_payload['summary']}.",
            "",
        ]
    )
    CLASSIFICATION_MD.write_text("\n".join(lines), encoding="utf-8")

    comparison = _read(DOCS / "phase5.14-revision-comparison.json")
    rev5_document_sha = _read(CANDIDATE)["document_sha256"]
    rev5_snapshot = audit_record.get("snapshot_digest")
    rev5_entry = {
        "audit_execution_status": audit_report["five_statuses"]["audit_execution_status"],
        "audit_id": audit_report["audit_id"],
        "blocking_findings_count": sum(
            1
            for finding in rev5
            if str(finding.get("severity") or "").lower() in {"high", "critical"}
        ),
        "candidate_acceptance_status": audit_report["five_statuses"][
            "candidate_acceptance_status"
        ],
        "document_quality_status": audit_report["five_statuses"]["document_quality_status"],
        "document_revision_index": 4,
        "document_sha256": rev5_document_sha,
        "findings_count": len(rev5),
        "grounding_ratio": audit_report["grounding_ratio"],
        "hallucination_score": audit_report["hallucination_score"],
        "human_approval_status": audit_report["five_statuses"]["human_approval_status"],
        "kind": (
            "deterministic B10-B12 owner decisions + Blueprint v1.1.0 + fresh full Critic audit"
        ),
        "number": 5,
        "parent_audit_id": "audit-462a27e9677a3d32",
        "parent_digest": "b18b67528b0e6426c0fbeb39f38469a34345abc8d5fd5928e29df8ed04f0ee12",
        "parent_number": 4,
        "publication_eligibility": audit_report["five_statuses"]["publication_eligibility"],
        "quality_score": audit_report["quality_score"],
        "raw_quality_score": audit_report["raw_quality_score"],
        "reason": "the candidate introduces new blocking findings",
        "snapshot_digest": rev5_snapshot,
        "status": "rejected",
        "user_facing_revision": 5,
    }
    comparison["revisions"] = [
        *[item for item in comparison["revisions"] if item.get("number") != 5],
        rev5_entry,
    ]
    comparison["current_version"] = 5
    comparison["phase"] = "5.15D"
    comparison["run_status"] = "failed"
    comparison["working_revision"] = None
    comparison["note"] = (
        "Revisions 2-5 are rejected. Revision 1 remains audited but is not an accepted/final "
        "working revision. No accepted/final working revision exists for Scenario B; the run is "
        "failed at current_version 5."
    )
    _write(COMPARISON_JSON, comparison)
    integrity = _integrity_verification()
    return {
        "audit_report": audit_report,
        "classification": classification_payload,
        "comparison": comparison,
        "integrity": integrity,
    }


def main() -> int:
    result = build()
    print(
        json.dumps(
            {
                "audit_entry_id": result["audit_report"]["audit_entry_id"],
                "status": result["comparison"]["revisions"][-1]["status"],
                "findings": result["comparison"]["revisions"][-1]["findings_count"],
                "blocking_findings": result["comparison"]["revisions"][-1][
                    "blocking_findings_count"
                ],
                "classification_summary": result["classification"]["summary"],
                "integrity_ok": result["integrity"]["all_historical_invariants_ok"],
                "external_writes": 0,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
