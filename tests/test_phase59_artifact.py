"""Phase 5.9 offline artifacts: candidate JSON, full PDF appendices and C2 check."""

from __future__ import annotations

import json
from pathlib import Path

from pypdf import PdfReader

from sowsprint.review.pdf_consistency import verify_pdf_consistency

ROOT = Path(__file__).resolve().parent.parent
LIABILITY_MARKER = "TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW"
CANDIDATE = ROOT / "docs" / "fin-509" / "phase5.9-revision-5-candidate.json"
PDF = ROOT / "docs" / "fin-509" / "phase5.9-revision-5-candidate.pdf"
REPORT = ROOT / "docs" / "fin-509" / "phase5.9-readiness-report.md"


def _artifact() -> dict:
    return json.loads(CANDIDATE.read_text(encoding="utf-8"))


def test_candidate_artifact_is_candidate_only_and_keeps_historical_integrity() -> None:
    artifact = _artifact()
    assert artifact["candidate_revision"] == 5
    assert artifact["candidate_only"] is True
    assert artifact["audited"] is False
    assert artifact["promoted"] is False
    assert artifact["accepted"] is False
    assert artifact["human_approval_status"] == "NOT_REQUESTED"
    assert artifact["publication_eligibility"] == "NOT_ELIGIBLE"
    assert artifact["llm_calls"] == 0
    assert artifact["live_calls"] == 0
    assert artifact["network_calls"] == 0
    assert artifact["spend_usd"] == 0.0
    assert artifact["revision4_remains_rejected"] is True
    assert artifact["historical_integrity"]["unchanged"] is True
    assert artifact["historical_integrity"]["answer_count"] == 9
    assert artifact["historical_integrity"]["all_answers_answered"] is True
    assert artifact["all_deterministic_checks_passed"] is True
    assert artifact["candidate_summary"]["works_council_source_available"] is False


def test_candidate_artifact_covers_the_seven_targets_and_commercial_evidence() -> None:
    artifact = _artifact()
    targets = artifact["validations"]["target_coverage"]["targets"]
    assert [item["target_id"] for item in targets] == [
        "P58-01", "P58-02", "P58-03", "P58-04", "P58-05", "P58-06", "P58-07"
    ]
    assert all(item["ok"] for item in targets)
    assert artifact["validations"]["phase59_targeted_validation"]["ok"] is True
    assert artifact["validations"]["phase59_targeted_validation"]["unauthorised_changes"] == []
    assert artifact["validations"]["carried_fix_revalidation"]["ok"] is True
    commercial = artifact["validations"]["commercial_integrity"]
    assert commercial["ok"] is True
    assert commercial["expected_total_eur"] == 120000
    assert commercial["observed_payment_amounts"] == [18000, 24000, 30000, 18000, 24000, 6000]
    assert commercial["observed_payment_percentages"] == [15.0, 20.0, 25.0, 15.0, 20.0, 5.0]
    assert commercial["total_value_usd_is_evidence"] is False
    assert "120000" in commercial["total_value_eur_evidence"].replace(",", "")
    assert artifact["validations"]["recurrence_control"]["ok"] is True


def test_candidate_artifact_classification_does_not_weaken_history_or_acceptance() -> None:
    artifact = _artifact()
    c1 = artifact["validations"]["c1_revision_4_origin_classification"]
    assert c1["diagnostic_only"] is True
    assert c1["candidate_acceptance_changed"] is False
    assert c1["history_changed"] is False
    assert c1["summary"] == {
        "persisting_defect": 3,
        "newly_detected_existing_defect": 3,
        "introduced_regression": 1,
    }
    assert c1["clause_10_2g_identical"] is True
    assert c1["clause_22_identical"] is True
    assert c1["section_identity_revision_1_vs_4"]["Schedule 5"]["identical"] is True


def test_candidate_changed_surfaces_are_exactly_the_authorised_ones() -> None:
    artifact = _artifact()
    surfaces = artifact["changed_surfaces"]
    assert surfaces["clauses"] == ["2", "3", "4", "6", "10", "13", "14", "15", "19", "20", "22", "23"]
    assert surfaces["citation_clauses"] == ["6", "14", "15", "18"]
    assert surfaces["structured_fields"] == [
        "acceptance_process",
        "data_protection",
        "intellectual_property",
        "termination",
    ]
    assert surfaces["payment_triggers"] == [0, 1, 2, 3, 4, 5]
    assert surfaces["schedules"] == ["3", "5"]
    assert surfaces["compliance_notes"] == [0, 1, 2, 5, 8, 9, 12, 15]
    assert "1" not in surfaces["clauses"]


def test_candidate_pdf_renders_all_five_appendices_and_passes_c2_check() -> None:
    artifact = _artifact()
    assert PDF.exists() and PDF.stat().st_size > 0
    reader = PdfReader(str(PDF))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    result = verify_pdf_consistency(artifact["document"], text, require_all_schedules=True)
    assert result["ok"] is True, [check for check in result["checks"] if not check["ok"]]
    assert result["schedules_checked"] == 5
    assert artifact["pdf_consistency"]["ok"] is True
    for identifier in ("Schedule 1", "Schedule 2", "Schedule 3", "Schedule 4", "Schedule 5"):
        assert identifier in text


def test_c2_check_catches_a_pdf_that_drops_an_appendix_value() -> None:
    artifact = _artifact()
    reader = PdfReader(str(PDF))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    needle = "No sub-processor names, locations, authorities or contracts are asserted in this Schedule"
    assert needle in " ".join(text.split())
    damaged = " ".join(text.split()).replace(needle, "REDACTED")
    result = verify_pdf_consistency(artifact["document"], damaged, require_all_schedules=True)
    assert result["ok"] is False
    missing = next(check for check in result["checks"] if check["name"] == "attached_schedules_present")
    assert "Schedule 3" in missing["detail"]


def test_owner_decisions_and_readiness_report_are_present_and_labelled() -> None:
    owner = (ROOT / "docs" / "fin-509" / "phase5.9-owner-decisions.md").read_text(encoding="utf-8")
    assert "Synthetic demonstration policy — not real legal advice" in owner
    assert LIABILITY_MARKER in owner
    report = REPORT.read_text(encoding="utf-8")
    assert "candidate only: not audited, not promoted" in report
    assert "Estimated cost of one fresh full audit" in report
    assert "EU AI Act" in report and "works council" in report.lower()

