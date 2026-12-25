"""Phase 5.9C controls: C1 origin classification and C3 negative tests."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from sowsprint.review.origin import classify_finding_origins
from sowsprint.review.phase59 import commercial_integrity_report

ROOT = Path(__file__).resolve().parent.parent
CANDIDATE = ROOT / "docs" / "fin-509" / "phase5.9-revision-5-candidate.json"


def _parent_document() -> dict:
    return {
        "clauses": [
            {
                "number": "4",
                "body": (
                    "4.5 Long-stop. If close_completed_at has not been recorded by the 20th Business Day, the Vendor "
                    "shall deliver the adoption report within 5 Business Days. Payment follows the report."
                ),
            },
            {
                "number": "10",
                "body": (
                    "10.2(g) at the end of the services, at the Customer's choice, return or delete all Personal Data "
                    "within 30 days and certify the deletion in writing, unless Union or Member State law requires "
                    "storage. 10.3 Sub-processors. The Vendor shall engage only the sub-processors listed in the DPA."
                ),
            },
            {
                "number": "15",
                "body": (
                    "15.6 High-risk classification. The prediction feature shall remain disabled in production until "
                    "the Customer Compliance Lead confirms in writing that all gaps assigned to the Customer are closed."
                ),
            },
            {
                "number": "22",
                "body": "22.1 General cap. Liability shall not exceed EUR 120,000.",
            },
        ],
        "schedules": [{"schedule": "5", "general_cap_eur": 120000}],
        "compliance_notes": [
            "EU AI Act flag: addressed in Clause 15. EVIDENCE GAP: Clause 15 has no citation because no EU AI Act "
            "passage was retrieved."
        ],
        "retrieved_evidence_ids": [],
        "acceptance_process": "Acceptance is assessed.",
    }


def _candidate_document() -> dict:
    candidate = copy.deepcopy(_parent_document())
    candidate["clauses"][0]["body"] = (
        "4.5 Long-stop. The long-stop applies only when close_completed_at has not been recorded by the 20th Business "
        "Day; the adoption report and payment have no mechanism when the close is complete but adoption is "
        "unavailable."
    )
    candidate["clauses"][2]["citations"] = ["259c8c06b6f5"]
    candidate["retrieved_evidence_ids"] = ["259c8c06b6f5"]
    return candidate


def _finding(location: str, description: str, *, evidence: str = "") -> dict:
    return {
        "location": location,
        "description": description,
        "evidence": evidence,
        "remediation": "",
        "category": "compliance_gap",
        "severity": "medium",
    }


def test_c1_distinguishes_introduced_newly_detected_and_persisting_defects() -> None:
    parent_document = _parent_document()
    candidate_document = _candidate_document()
    parent_findings = [
        _finding("15", "The high-risk production gate requires closure only of Customer-assigned gaps."),
        _finding(
            "14, 15; REL-5",
            "The draft replaces REL-5's unconfirmed cap placeholder and records approvals instead of required sign-offs.",
            evidence="REL-5",
        ),
    ]
    candidate_findings = [
        _finding("15", "The high-risk production gate requires closure only of Customer-assigned gaps."),
        _finding(
            "10",
            "The return-or-delete provision does not require deletion of existing copies when the Customer chooses "
            "return.",
        ),
        _finding(
            "4",
            "The long-stop applies only when close_completed_at has not been recorded, so the adoption report and "
            "payment have no mechanism when the close is completed but adoption is unavailable.",
        ),
        _finding(
            "22 and Schedule 5",
            "The draft states fixed liability caps as operative terms while REL-5 requires an unconfirmed cap marker.",
            evidence="REL-5",
        ),
        _finding(
            "Compliance notes: EU AI Act flag",
            "The notes say Clause 15 has no citation although Clause 15 cites 259c8c06b6f5.",
        ),
    ]
    result = classify_finding_origins(
        parent_document=parent_document,
        candidate_document=candidate_document,
        parent_findings=parent_findings,
        candidate_findings=candidate_findings,
    )
    assert result["summary"] == {
        "persisting_defect": 2,
        "newly_detected_existing_defect": 2,
        "introduced_regression": 1,
    }
    by_location = {item["location"]: item["origin"] for item in result["findings"]}
    assert by_location["15"] == "persisting_defect"
    assert by_location["22 and Schedule 5"] == "persisting_defect"
    assert by_location["10"] == "newly_detected_existing_defect"
    assert by_location["4"] == "newly_detected_existing_defect"
    assert by_location["Compliance notes: EU AI Act flag"] == "introduced_regression"
    assert result["diagnostic_only"] is True
    assert result["candidate_acceptance_changed"] is False
    assert result["history_changed"] is False


def test_commercial_integrity_rejects_a_changed_payment_percentage_or_liability_cap() -> None:
    candidate = json.loads(CANDIDATE.read_text(encoding="utf-8"))["document"]
    parent = copy.deepcopy(candidate)
    assert commercial_integrity_report(parent, candidate)["ok"] is True

    changed_percentage = copy.deepcopy(candidate)
    changed_percentage["payment_schedule"][0]["percentage"] = 16.0
    result = commercial_integrity_report(parent, changed_percentage)
    assert result["ok"] is False
    assert any(check["name"] == "six_payments" and not check["ok"] for check in result["checks"])

    changed_cap = copy.deepcopy(candidate)
    schedule5 = next(item for item in changed_cap["schedules"] if item["schedule"] == "5")
    schedule5["general_cap_eur"] = 240000
    result = commercial_integrity_report(parent, changed_cap)
    assert result["ok"] is False
    assert any(check["name"] == "liability_caps_unchanged" and not check["ok"] for check in result["checks"])


def test_commercial_integrity_keeps_null_total_value_but_does_not_use_it_as_evidence() -> None:
    candidate = json.loads(CANDIDATE.read_text(encoding="utf-8"))["document"]
    result = commercial_integrity_report(copy.deepcopy(candidate), candidate)
    assert result["ok"] is True
    assert result["total_value_usd"] is None
    assert result["total_value_usd_is_evidence"] is False
    assert "120000" in result["total_value_eur_evidence"].replace(",", "")
