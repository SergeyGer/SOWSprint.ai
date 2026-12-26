"""Phase 5.8D deterministic reprocessing of the saved Revision 4 audit."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sowsprint.review.phase58 import build_phase58_change_plan_for_run
from sowsprint.review.reprocess import reprocess_revision

ROOT = Path(__file__).resolve().parent.parent
SAVED = ROOT / "data" / "runs.db"
PHASE57_REPORT = ROOT / "docs" / "fin-509" / "phase5.7-continuation.json"
DERIVED = ROOT / "docs" / "fin-509" / "phase5.8d-reprocessed-rev4.json"


def _sha(payload: object) -> str:
    import hashlib

    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    ).hexdigest()


@pytest.mark.skipif(
    not (SAVED.exists() and (ROOT / "data" / "clarifications.db").exists()),
    reason="saved run data is local and not tracked in CI",
)
def test_saved_revision_4_reprocesses_to_execution_pass_quality_fail_and_rejects_new_blockers(
    read_only_run_store, read_only_clarification_store
) -> None:
    store = read_only_run_store(SAVED)
    plan = build_phase58_change_plan_for_run(
        "run-0627ffc6a2ac",
        working_revision=1,
        reference_revision=4,
        clarification_store=read_only_clarification_store(
            ROOT / "data" / "clarifications.db"
        ),
        run_store=store,
    )
    parent = store.get_revision("run-0627ffc6a2ac", 1)
    candidate = store.get_revision("run-0627ffc6a2ac", 4)
    assert parent is not None and candidate is not None
    historical = json.loads(PHASE57_REPORT.read_text(encoding="utf-8"))
    report = reprocess_revision(
        candidate_revision=4,
        parent_revision=1,
        candidate_critique=candidate.audit_report,
        parent_critique=parent.audit_report,
        candidate_document=candidate.document,
        parent_document=parent.document,
        candidate_audit_sha256=_sha(candidate.audit_report),
        candidate_document_sha256=_sha(candidate.document),
        saved_validation=historical["validation"],
        saved_consistency=historical["consistency"],
        phase58_plan=plan,
    )

    assert report["rules_version"] == "5.8D-1"
    raw = report["raw_model_verdict"]
    assert raw["passed"] is False
    assert raw["quality_score"] == 0.58
    assert raw["blocking_findings"] == 1
    assert raw["findings_count"] == 7

    only_58a = report["calibration_5_8a_only"]
    assert only_58a["document_quality_status"] == "FAIL"
    assert only_58a["candidate_acceptance"]["accepted"] is True
    assert only_58a["candidate_acceptance"]["removed"]

    corrected = report["calibration_5_8b"]
    assert corrected["verdict"]["blocking_findings"] == 4
    assert corrected["verdict"]["quality_score"] == 0.0
    assert corrected["document_quality_status"] == "FAIL"
    assert corrected["candidate_acceptance"]["accepted"] is False
    assert corrected["candidate_acceptance"]["reason"] == "the candidate introduces new blocking findings"
    assert len(report["new_blockers"]) == 2
    assert any("10.2(g)" in item for item in report["new_blockers"])
    assert any("22 and Schedule 5" in item for item in report["new_blockers"])

    mapping = report["status_mapping"]
    assert mapping == {
        "audit_execution_status": "PASS",
        "document_quality_status": "FAIL",
        "candidate_acceptance_status": "REJECTED",
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
    }
    assert report["material_regression"]["detected"] is False
    assert report["rel5_tracking"]["appears_in_resolved"] is True
    assert report["rel5_tracking"]["appears_in_persisting"] is True
    assert report["rel5_tracking"]["classification"] == "partially_resolved"
    assert report["rel5_tracking"]["tracker"]["old_combined_finding_status"] == "Resolved"
    assert report["rel5_tracking"]["tracker"]["candidate_liability_finding_status"] == "New"

    by_id = {item["finding_id"]: item for item in report["remaining_findings"]}
    assert len(by_id) == 7
    assert by_id["F-1"]["classification"] == "deterministically_fixable"
    assert by_id["F-3"]["classification"] == "needs_human_decision"
    assert by_id["F-3"]["human_confirmation_required"] is True
    assert by_id["F-4"]["classification"] == "needs_llm"
    assert by_id["F-5"]["target_id"] == "P58-06"


def test_checked_in_reprocessed_report_keeps_the_expected_status_mapping() -> None:
    assert DERIVED.exists()
    report = json.loads(DERIVED.read_text(encoding="utf-8"))
    assert report["rules_version"] == "5.8D-1"
    assert report["final_programmatic_verdict"]["audit_execution_status"] == "PASS"
    assert report["final_programmatic_verdict"]["document_quality_status"] == "FAIL"
    assert report["final_programmatic_verdict"]["candidate_acceptance_status"] == "REJECTED"
    assert report["historical_rows_modified"] is False
    assert report["live_calls"] == 0
