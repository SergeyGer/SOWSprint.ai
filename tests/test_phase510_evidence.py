"""Phase 5.10A evidence additions, audited input and rejected Revision 5 outcome.

These checks are offline and read the committed Phase 5.9/5.10 artifacts.  Tests that
need the local saved run store live in ``test_phase510_saved_run.py`` and are skipped
when the store is absent (CI).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from pypdf import PdfReader

from sowsprint.review.evidence59 import build_evidence_block, works_council_search
from sowsprint.review.evidence510 import (
    apply_phase510_evidence_edits,
    official_source_entries,
    phase510_evidence_ids,
    phase510_source_chunks,
    verify_phase510_sources,
)
from sowsprint.review.pdf_consistency import verify_pdf_consistency
from sowsprint.review.phase58 import compliance_notes_consistent

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs" / "fin-509"
PHASE59 = DOCS / "phase5.9-revision-5-candidate.json"
PHASE510_INPUT = DOCS / "phase5.10-revision-5-audited-input.json"
PHASE510_INPUT_PDF = DOCS / "phase5.10-revision-5-audited-input.pdf"
AUDIT_RESULT = DOCS / "phase5.10-audit-result.json"
FINAL_STATE = DOCS / "phase5.10-final-state.json"
FINAL_PDF = DOCS / "phase5.10-revision-5-final.pdf"
BUDGET = DOCS / "phase5.10-budget.json"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_official_sources_are_added_with_verifiable_provenance() -> None:
    entries = official_source_entries()
    assert {item["id"] for item in entries} >= {
        "de-betrvg-87-works-council",
        "eu-gdpr-article-30-records-of-processing",
        "eu-gdpr-article-5-storage-limitation",
        "eu-rome-i-article-3-freedom-of-choice",
    }
    for entry in entries:
        assert entry["official_url"].startswith("https://")
        assert len(entry["official_document_sha256"]) == 64
        assert len(entry["text"]) > 500
        assert entry["applicability"]
        assert entry["retrieved_at"] == "2026-12-25T12:40:00Z"
    works = works_council_search()
    assert works["available"] is True
    assert any(hit["id"] == "de-betrvg-87-works-council" for hit in works["hits"])


def test_works_council_abs_1_nr_6_is_in_the_critic_evidence_block() -> None:
    evidence = build_evidence_block(phase510_evidence_ids())
    groups = phase510_source_chunks()
    works = groups["german_works_council"]
    for source_id in works["all_ids"]:
        assert f"id={source_id}" in evidence
    assert "Einführung und Anwendung von technischen Einrichtungen" in evidence
    assert "Unofficial English working translation" in evidence
    assert "6. the introduction and use of technical devices" in evidence
    assert verify_phase510_sources(evidence)["all_verified"] is True


def test_gdpr_article_30_retention_and_rome_i_are_in_the_evidence_block() -> None:
    evidence = build_evidence_block(phase510_evidence_ids())
    assert "Each controller" in evidence
    assert "record of processing activities" in evidence
    assert "no longer than is necessary" in evidence
    assert "A contract shall be governed by the law chosen by the parties" in evidence
    verification = verify_phase510_sources(evidence)
    assert verification["all_verified"] is True
    keys = {item["key"] for item in verification["sources"]}
    assert keys == {
        "german_works_council",
        "gdpr_article_30",
        "gdpr_article_5_retention",
        "rome_i_article_3",
    }
    assert all(item["citation_chunks_in_evidence_block"] for item in verification["sources"])


def test_phase510_edits_bind_sources_without_changing_commercial_terms() -> None:
    before = _load(PHASE59)["document"]
    after = apply_phase510_evidence_edits(before)
    clauses_before = {str(c["number"]): c for c in before["clauses"]}
    clauses_after = {str(c["number"]): c for c in after["clauses"]}
    groups = phase510_source_chunks()
    for source_id in groups["german_works_council"]["citation_ids"]:
        assert source_id in clauses_after["13"]["citations"]
    for source_id in (
        groups["gdpr_article_30"]["citation_ids"]
        + groups["gdpr_article_5_retention"]["citation_ids"]
    ):
        assert source_id in clauses_after["14"]["citations"]
    for source_id in groups["rome_i_article_3"]["citation_ids"]:
        assert source_id in clauses_after["24"]["citations"]
    # No commercial surface changed.
    assert after["payment_schedule"] == before["payment_schedule"]
    assert after["total_value_usd"] == before["total_value_usd"]
    assert after["schedules"] == before["schedules"]
    assert clauses_after["22"] == clauses_before["22"]
    assert compliance_notes_consistent(after) == []
    # The works-council source does not close LG-4: the Customer gate remains.
    assert "recorded decision that such consultation is not required" in clauses_after["13"]["body"]


def test_phase510_input_artifact_is_prepared_not_audited_and_pdf_is_complete() -> None:
    artifact = _load(PHASE510_INPUT)
    assert artifact["phase"] == "5.10"
    assert artifact["candidate_only"] is True
    assert artifact["audited"] is False
    assert artifact["accepted"] is False
    assert artifact["promoted"] is False
    assert artifact["human_approval_status"] == "NOT_REQUESTED"
    assert artifact["publication_eligibility"] == "NOT_ELIGIBLE"
    assert artifact["all_deterministic_checks_passed"] is True
    assert artifact["validations"]["commercial_integrity"]["ok"] is True
    assert artifact["validations"]["phase59_targeted_validation"]["ok"] is True
    assert artifact["validations"]["target_coverage"]["ok"] is True
    assert artifact["validations"]["phase510_evidence_targets"]["ok"] is True
    assert artifact["validations"]["pdf_consistency"]["ok"] is True
    assert artifact["validations"]["historical_integrity"]["unchanged"] is True
    assert artifact["input_hashes"]["phase59_artifact_sha256"] == _sha_file(PHASE59)
    sidecar = _load(DOCS / "phase5.10-audit-input-files.json")
    assert _sha_file(PHASE510_INPUT_PDF) == sidecar["candidate_pdf_sha256"]
    text = "\n".join(page.extract_text() or "" for page in PdfReader(str(PHASE510_INPUT_PDF)).pages)
    result = verify_pdf_consistency(artifact["document"], text, require_all_schedules=True)
    assert result["ok"] is True
    assert result["schedules_checked"] == 5
    assert "NOT YET AUDITED" in text
    assert "Working revision remains Revision 1" in text


def test_phase510_audit_result_records_all_layers_and_statuses() -> None:
    result = _load(AUDIT_RESULT)
    assert result["model"] == "gpt-6.1-terra"
    assert result["provider"] == "openai"
    assert result["statuses"] == {
        "audit_execution_status": "PASS",
        "document_quality_status": "FAIL",
        "candidate_acceptance_status": "REJECTED",
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
    }
    assert result["quality"] == {
        "quality_score": 0.5,
        "grounding_ratio": 0.7895,
        "hallucination_score": 0.0,
        "blocking_findings": 1,
        "advisory_findings": 5,
        "findings_count": 6,
    }
    assert result["raw_audit_verdict"]["passed"] is False
    assert result["raw_audit_verdict"]["quality_score"] == 0.38
    assert result["raw_audit_verdict"]["blocking_findings"] == 3
    assert result["calibration"]["blocking_after_calibration"] == 1
    assert result["calibration"]["severity_rules_version"] == "5.8B-1"
    assert result["final_audit_verdict"]["passed"] is False
    assert result["final_decision"]["accepted"] is False
    assert result["all_mandatory_checks_passed"] is True
    assert all(item["ok"] for item in result["mandatory_checks"])
    assert result["raw_structured_response"]
    assert result["normalization"]["changed"] == 5
    assert any(
        item["location"] == "22; Schedule 5" and item["severity"] == "high"
        for item in result["audit_report"]["findings"]
    )
    assert result["call"]["actual_cost_usd"] > 0
    assert result["budget"]["spent_usd"] >= result["call"]["actual_cost_usd"] - 1e-9


def test_phase510_final_state_is_rejected_and_revision_1_remains_working() -> None:
    state = _load(FINAL_STATE)
    assert state["final_status"] == "rejected"
    assert state["working_revision"] == 1
    assert state["revision_1_is_working"] is True
    assert state["revision_5"]["status"] == "rejected"
    assert state["revision_5"]["parent_number"] == 1
    assert state["revision_5"]["parent_audit_id"] == "audit-f066654e7476edcb"
    assert state["revision_5"]["audit_passed"] is False
    assert state["statuses"]["candidate_acceptance_status"] == "REJECTED"
    assert state["approval_publication"]["human_approval_status"] == "NOT_REQUESTED"
    assert state["approval_publication"]["publication_eligibility"] == "NOT_ELIGIBLE"
    assert state["additional_audits"] == 0
    assert state["deterministic_fixes_applied"] == 0
    assert state["budget"]["phase_5_10_spent_usd"] > 0
    assert (
        round(
            state["budget"]["phase_5_10_remaining_usd"] + state["budget"]["phase_5_10_spent_usd"], 6
        )
        == 3.0
    )
    assert state["historical_integrity"]["revisions_1_4_unchanged"] is True
    assert state["historical_integrity"]["answers_unchanged"] is True
    assert state["historical_integrity"]["phase59_artifacts_unchanged"] is True
    assert state["final_pdf"]["pdf_consistency_ok"] is True
    assert state["final_pdf"]["schedules_checked"] == 5
    assert "Audit: FAIL" in state["final_pdf"]["status_note"]
    assert "not approved; not published" in state["final_pdf"]["status_note"]
    assert FINAL_PDF.is_file()
    text = "\n".join(page.extract_text() or "" for page in PdfReader(str(FINAL_PDF)).pages)
    assert "Audit: FAIL" in text
    assert "not approved; not published" in text


def test_phase510_budget_was_consistent_before_and_after_the_call() -> None:
    budget = _load(BUDGET)
    assert budget["cap_usd"] == 3.0
    assert budget["spent_usd"] == 0.05452
    assert budget["remaining_usd"] == 2.94548
    assert budget["prior_total_spent_usd"] == 13.567257
    assert budget["total_approved_spent_usd"] == 13.621777
    assert budget["total_approved_remaining_usd"] == 10.378223
    assert len(budget["attempts"]) == 1
    attempt = budget["attempts"][0]
    assert attempt["called"] is True
    assert attempt["pre_call"]["fits_remaining"] is True
    assert attempt["pre_call"]["max_cost_pre_call_guard_usd"] <= 3.0
    assert attempt["actual_cost_usd"] == 0.05452
    assert attempt["phase_5_10_spent_before_usd"] == 0.0
    assert attempt["phase_5_10_remaining_after_usd"] == 2.94548
    result = _load(AUDIT_RESULT)
    assert result["call"]["actual_cost_usd"] == attempt["actual_cost_usd"]
