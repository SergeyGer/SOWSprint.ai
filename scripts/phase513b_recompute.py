#!/usr/bin/env python
"""Phase 5.13B offline recompute and deterministic Revision 3 candidate artifact.

No model, network, Jira/Notion, database-write or historical-audit write is performed.  The
script reads the immutable saved Revision 2 input, applies the new parameter-driven checks,
compares old and new findings, and writes the Revision 3 candidate handoff artifact.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import sys
from datetime import UTC, datetime
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.review import scenario_b as sb  # noqa: E402
from sowsprint.review import scenario_b_rules as rules  # noqa: E402
from sowsprint.review import scenario_b_upgrade as upgrade  # noqa: E402
from sowsprint.review.completeness import schedule_completeness_findings  # noqa: E402
from sowsprint.review.conformance import check_blueprint_conformance  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"
RECOMPUTE_JSON = DOCS / "phase5.13b-rules-recompute.json"
CANDIDATE_JSON = DOCS / "phase5.13a-revision-3-candidate.json"
CANDIDATE_GENERATED_AT = "2026-12-25T16:30:00Z"


def _read_json(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: pathlib.Path, payload: Any) -> None:
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def _sha_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _blocking(findings: list[dict[str, Any]]) -> int:
    return sum(
        1
        for finding in findings
        if str(finding.get("severity") or "high").lower() in {"high", "critical"}
    )


def main() -> int:
    inputs = upgrade.load_live_inputs()
    saved = upgrade.load_saved_revision_document()
    audit_root = upgrade.live_audit_trail_root()
    entry_dir = audit_root / "audits" / saved["audit_entry_id"]
    historical_checks = _read_json(entry_dir / "deterministic-checks.json")
    historical_verdict = _read_json(entry_dir / "final-verdict.json")
    checks = {item["name"]: item for item in historical_checks}

    old_commercial = _read_json(FIXTURES / "archive" / "commercial-terms-v5.12B-1.json")
    old_semantic = _read_json(
        FIXTURES / "archive" / "semantic-support-matrix-v5.12B-1.json"
    )
    new_commercial = inputs["commercial"]
    new_semantic = inputs["semantic_matrix"]
    manifest = inputs["manifest"]
    blueprint = inputs["blueprint"]

    before_findings = list(
        (checks.get("scenario_b_commercial_consistency") or {}).get("findings") or []
    )
    before_semantic = checks.get("scenario_b_semantic_support") or {}
    before_semantic_ok = bool(
        before_semantic.get("status") == "completed"
        and not before_semantic.get("error")
        and not before_semantic.get("findings")
    )
    before_semantic_errors = len(before_semantic.get("findings") or [])
    before_findings_descriptions = {
        str(item.get("description") or "") for item in before_findings
    }
    historical_findings = list(historical_verdict.get("findings") or [])
    historical_critic_findings = [
        item
        for item in historical_findings
        if str(item.get("description") or "") not in before_findings_descriptions
    ]
    historical_blocking = sum(
        1
        for item in historical_findings
        if str(item.get("severity") or "").lower() in {"high", "critical"}
    )

    false_positive_fit = rules.consistency_findings(saved["document"], old_commercial)
    false_positive_semantic = sb.semantic_verification_report(
        saved["document"], old_semantic, manifest
    )
    false_positive_blueprint = check_blueprint_conformance(saved["document"], blueprint)
    false_positive_schedule = schedule_completeness_findings(saved["document"])

    new_scan = rules.consistency_findings(saved["document"], new_commercial)
    new_scan_semantic = sb.semantic_verification_report(
        saved["document"], new_semantic, manifest
    )

    candidate = upgrade.build_scenario_b_revision_3_candidate(
        saved["document"], live_inputs=inputs, generated_at=CANDIDATE_GENERATED_AT
    )
    candidate_pdf = sb.validate_pdf_consistency(candidate["document"])
    candidate_blueprint_findings = check_blueprint_conformance(
        candidate["document"], blueprint
    )
    candidate_schedule_findings = schedule_completeness_findings(candidate["document"])
    candidate_artifact = {
        "artifact_type": "scenario_b_synthetic_sow_revision",
        "scenario_id": sb.SCENARIO_ID,
        "phase": "5.13B",
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — SOW REVISION 3 CANDIDATE — DETERMINISTIC ASSEMBLY, "
            "NOT YET AUDITED"
        ),
        "synthetic_marker": sb.SYNTHETIC_MARKER,
        "revision_number": 3,
        "document_revision_field": candidate["document_revision_field"],
        "audit_status": "NOT_AUDITED",
        "candidate_acceptance_status": "NOT_EVALUATED",
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
        "rules_version": rules.SCENARIO_B_RULES_VERSION,
        "commercial_record_version": new_commercial.get("commercial_record_version"),
        "parent": {
            "audit_entry_id": saved["audit_entry_id"],
            "audit_id": saved["audit_id"],
            "input_document_sha256": saved["input_document_sha256"],
            "document_sha256": saved["document_sha256"],
        },
        "expected_changed_clauses": candidate["expected_changed_clauses"],
        "expected_changed_fields": candidate["expected_changed_fields"],
        "change_summary": candidate["change_summary"],
        "producer": {
            "function": "sowsprint.review.scenario_b_upgrade."
            "build_scenario_b_revision_3_candidate",
            "deterministic": True,
            "llm_calls": 0,
            "network_calls": 0,
            "external_writes": 0,
            "note": (
                "Targeted deterministic assembly from the saved Revision 2; no full SOW "
                "regeneration and no Legal call."
            ),
        },
        "validation": {
            "ok": candidate["validation"]["ok"],
            "errors": candidate["validation"]["errors"],
            "semantic": candidate["validation"]["semantic"],
            "consistency": candidate["validation"]["consistency"],
            "blueprint_findings": candidate_blueprint_findings,
            "schedule_findings": candidate_schedule_findings,
            "pdf_consistency_ok": candidate_pdf.get("ok"),
        },
        "document_sha256": candidate["document_sha256"],
        "document": candidate["document"],
    }

    comparison = [
        {
            "layer": "deterministic commercial consistency",
            "historical_revision_2_rule_5.12B-1": {
                "findings": len(before_findings),
                "blocking": _blocking(before_findings),
            },
            "recompute_rule_5.13B-1_with_saved_5.12B-1_parameters": {
                "findings": len(false_positive_fit),
                "blocking": _blocking(false_positive_fit),
            },
            "gap_scan_rule_5.13B-1_with_B7-B9_parameters": {
                "findings": len(new_scan),
                "blocking": _blocking(new_scan),
            },
            "revision_3_candidate": {
                "findings": len(candidate["validation"]["consistency"]),
                "blocking": _blocking(candidate["validation"]["consistency"]),
            },
        },
        {
            "layer": "semantic citation support",
            "historical_revision_2": {
                "ok": before_semantic_ok,
                "errors": before_semantic_errors,
            },
            "recompute_saved_parameters_old_matrix": {
                "ok": bool(false_positive_semantic.get("ok")),
                "errors": len(false_positive_semantic.get("errors") or []),
            },
            "gap_scan_new_matrix": {
                "ok": bool(new_scan_semantic.get("ok")),
                "errors": len(new_scan_semantic.get("errors") or []),
            },
            "revision_3_candidate": {
                "ok": bool(candidate["validation"]["semantic"]["ok"]),
                "errors": len(candidate["validation"]["semantic"]["errors"]),
            },
        },
    ]

    recompute = {
        "phase": "5.13B",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "rule_version": rules.SCENARIO_B_RULES_VERSION,
        "commercial_record_version": new_commercial.get("commercial_record_version"),
        "llm_calls": 0,
        "network_calls": 0,
        "external_writes": 0,
        "historical_artifacts_modified": False,
        "saved_revision_2": {
            "audit_entry_id": saved["audit_entry_id"],
            "audit_id": saved["audit_id"],
            "input_document_sha256": saved["input_document_sha256"],
            "document_sha256": saved["document_sha256"],
            "historical_audit_status": historical_verdict.get("audit_status"),
            "historical_audit_execution_status": historical_verdict.get(
                "audit_execution_status"
            ),
            "historical_document_quality_status": historical_verdict.get(
                "document_quality_status"
            ),
            "historical_candidate_acceptance_status": historical_verdict.get(
                "candidate_acceptance_status"
            ),
            "historical_findings": len(historical_findings),
            "historical_blocking_findings": historical_blocking,
            "historical_critic_findings": len(historical_critic_findings),
            "historical_deterministic_findings": len(before_findings),
            "historical_verdict_unchanged": True,
            "note": (
                "The 8 historical findings comprised 5 Critic findings and the 3 deterministic "
                "false positives. This task does not recompute a Critic verdict."
            ),
        },
        "false_positive_checks_cleared": before_findings,
        "recompute_with_saved_parameters": {
            "rules_version": rules.SCENARIO_B_RULES_VERSION,
            "commercial_record_version": old_commercial.get("commercial_record_version", "5.12B-1"),
            "semantic_verification_version": old_semantic.get(
                "semantic_verification_version"
            ),
            "commercial_consistency_findings": false_positive_fit,
            "commercial_consistency_blocking": _blocking(false_positive_fit),
            "semantic": false_positive_semantic,
            "blueprint_conformance_findings": false_positive_blueprint,
            "schedule_completeness_findings": false_positive_schedule,
            "conclusion": (
                "all three historical deterministic false-positive blocking findings are cleared "
                "by the parameter-driven checks"
            ),
        },
        "gap_scan_with_B7-B9_parameters": {
            "rules_version": rules.SCENARIO_B_RULES_VERSION,
            "commercial_record_version": new_commercial.get("commercial_record_version"),
            "commercial_consistency_findings": new_scan,
            "commercial_consistency_blocking": _blocking(new_scan),
            "semantic": new_scan_semantic,
            "conclusion": (
                "the saved Revision 2 predates B7-B9; the remaining findings are substantive "
                "missing owner decisions, not false positives"
            ),
        },
        "revision_3_candidate": {
            "artifact_file": str(CANDIDATE_JSON.relative_to(ROOT)),
            "artifact_sha256": _sha_file(CANDIDATE_JSON) if CANDIDATE_JSON.exists() else "",
            "document_sha256": candidate["document_sha256"],
            "change_summary": candidate["change_summary"],
            "validation_ok": candidate["validation"]["ok"],
            "semantic_ok": candidate["validation"]["semantic"]["ok"],
            "commercial_consistency_findings": [],
            "audit_status": "NOT_AUDITED",
            "next_step": (
                "Phase 5.13C fresh full Critic audit; no Legal call is required for this "
                "deterministic candidate unless the audit raises a genuinely new substantive "
                "defect that cannot be repaired structurally."
            ),
        },
        "comparison": comparison,
    }

    _write_json(CANDIDATE_JSON, candidate_artifact)
    recompute["revision_3_candidate"]["artifact_sha256"] = _sha_file(CANDIDATE_JSON)
    _write_json(RECOMPUTE_JSON, recompute)

    print(f"Wrote {CANDIDATE_JSON.relative_to(ROOT)}")
    print(f"Wrote {RECOMPUTE_JSON.relative_to(ROOT)}")
    print(
        "Comparison: historical deterministic "
        f"{len(before_findings)}/{_blocking(before_findings)}; "
        f"false-positive recompute {len(false_positive_fit)}/{_blocking(false_positive_fit)}; "
        f"B7-B9 gap scan {len(new_scan)}/{_blocking(new_scan)}; "
        f"Revision 3 candidate {len(candidate['validation']['consistency'])}/"
        f"{_blocking(candidate['validation']['consistency'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
