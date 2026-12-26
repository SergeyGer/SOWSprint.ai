"""Phase 5.9 saved-run integration tests (skipped when local saved data is absent)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sowsprint.review.acceptance import evaluate_candidate
from sowsprint.review.change_plan import build_change_plan_for_run
from sowsprint.review.evidence59 import (
    build_evidence_block,
    estimate_one_fresh_audit,
    evidence_completeness_report,
)
from sowsprint.review.origin import classify_finding_origins
from sowsprint.review.phase58 import build_phase58_change_plan_for_run
from sowsprint.review.phase59 import (
    build_phase59_change_plan,
    build_revision5_document,
    build_revision5_stage_a,
    prepare_revision5_candidate,
)

ROOT = Path(__file__).resolve().parent.parent
SAVED = ROOT / "data" / "runs.db"
CLARIFICATIONS = ROOT / "data" / "clarifications.db"

pytestmark = pytest.mark.skipif(
    not (SAVED.exists() and CLARIFICATIONS.exists()),
    reason="saved run data is local and not tracked in CI",
)


@pytest.fixture(scope="module")
def saved(read_only_run_store, read_only_clarification_store) -> dict:
    store = read_only_run_store(SAVED)
    clarification_store = read_only_clarification_store(CLARIFICATIONS)
    parent = store.get_revision("run-0627ffc6a2ac", 1)
    reference = store.get_revision("run-0627ffc6a2ac", 4)
    assert parent is not None and reference is not None
    try:
        base_plan = build_change_plan_for_run(
            "run-0627ffc6a2ac",
            working_revision=1,
            clarification_store=clarification_store,
            run_store=store,
            findings=[],
        )
        phase58_plan = build_phase58_change_plan_for_run(
            "run-0627ffc6a2ac",
            working_revision=1,
            reference_revision=4,
            clarification_store=clarification_store,
            run_store=store,
        )
    finally:
        clarification_store.close()
    phase59_plan = build_phase59_change_plan(
        run_id="run-0627ffc6a2ac",
        working_revision=1,
        reference_revision=4,
        findings=reference.audit_report.get("findings") or [],
        phase58_plan=phase58_plan,
        base_plan=base_plan,
    )
    stage_a = build_revision5_stage_a(parent.document, reference.document)
    candidate = build_revision5_document(parent.document, reference.document)
    artifact = prepare_revision5_candidate(
        run_id="run-0627ffc6a2ac",
        parent_document=parent.document,
        reference_document=reference.document,
        base_plan=base_plan,
        phase59_plan=phase59_plan,
        base_evidence_block=build_evidence_block(stage_a["retrieved_evidence_ids"]),
        final_evidence_block=build_evidence_block(candidate["retrieved_evidence_ids"]),
        parent_findings=parent.audit_report.get("findings") or [],
        reference_findings=reference.audit_report.get("findings") or [],
    )
    return {
        "store": store,
        "parent": parent,
        "reference": reference,
        "base_plan": base_plan,
        "phase59_plan": phase59_plan,
        "stage_a": stage_a,
        "candidate": candidate,
        "artifact": artifact,
    }


def test_saved_run_candidate_builds_offline_with_all_checks_passing(saved) -> None:
    artifact = saved["artifact"]
    assert artifact["candidate_only"] is True
    assert artifact["audited"] is False
    assert artifact["promoted"] is False
    assert artifact["accepted"] is False
    assert artifact["llm_calls"] == 0 and artifact["live_calls"] == 0 and artifact["spend_usd"] == 0.0
    assert artifact["all_deterministic_checks_passed"] is True
    assert artifact["validations"]["carried_fix_revalidation"]["ok"] is True
    assert artifact["validations"]["phase59_targeted_validation"]["ok"] is True
    assert artifact["validations"]["phase59_targeted_validation"]["unauthorised_changes"] == []
    assert all(item["ok"] for item in artifact["validations"]["target_coverage"]["targets"])
    assert artifact["validations"]["commercial_integrity"]["ok"] is True
    assert artifact["validations"]["recurrence_control"]["ok"] is True


def test_saved_run_candidate_has_the_expected_changed_surfaces(saved) -> None:
    artifact = saved["artifact"]
    assert artifact["changed_surfaces"]["clauses"] == [
        "2", "3", "4", "6", "10", "13", "14", "15", "19", "20", "22", "23"
    ]
    assert artifact["changed_surfaces"]["structured_fields"] == [
        "acceptance_process",
        "data_protection",
        "intellectual_property",
        "termination",
    ]
    assert artifact["changed_surfaces"]["schedules"] == ["3", "5"]
    assert artifact["changed_surfaces"]["payment_triggers"] == [0, 1, 2, 3, 4, 5]


def test_saved_run_c1_classification_and_section_identity(saved) -> None:
    artifact = saved["artifact"]
    c1 = artifact["validations"]["c1_revision_4_origin_classification"]
    assert c1["summary"] == {
        "persisting_defect": 3,
        "newly_detected_existing_defect": 3,
        "introduced_regression": 1,
    }
    by_location = {item["location"]: item["origin"] for item in c1["findings"]}
    assert by_location["15"] == "persisting_defect"
    assert by_location["10"] == "newly_detected_existing_defect"
    assert by_location["10 and Schedule 3"] == "persisting_defect"
    assert by_location["4"] == "newly_detected_existing_defect"
    assert by_location["22 and Schedule 5"] == "persisting_defect"
    assert by_location["14"] == "newly_detected_existing_defect"
    assert by_location["Compliance notes: EU AI Act flag"] == "introduced_regression"
    assert c1["clause_10_2g_identical"] is True
    assert c1["clause_22_identical"] is True
    assert c1["section_identity_revision_1_vs_4"]["Schedule 5"]["identical"] is True


def test_saved_run_c1_does_not_change_candidate_acceptance(saved) -> None:
    parent = saved["parent"]
    reference = saved["reference"]
    parent_findings = list(parent.audit_report.get("findings") or [])
    reference_findings = list(reference.audit_report.get("findings") or [])
    kwargs = {
        "parent": parent_findings,
        "candidate": reference_findings,
        "fresh_audit_complete": True,
        "audit_passed": False,
        "protected_terms_intact": True,
        "material_regression": False,
        "use_tracking": True,
    }
    before = evaluate_candidate(**kwargs)
    classify_finding_origins(
        parent_document=parent.document,
        candidate_document=reference.document,
        parent_findings=parent_findings,
        candidate_findings=reference_findings,
    )
    after = evaluate_candidate(**kwargs)
    assert before == after
    assert before.reason == after.reason
    # C1 is diagnostic only: the corrected Phase 5.8B severity calibration, which rejects Revision 4, is tested
    # separately and is not changed by this classifier.


def test_saved_run_commercial_integrity_is_explicit(saved) -> None:
    commercial = saved["artifact"]["validations"]["commercial_integrity"]
    assert commercial["ok"] is True
    assert commercial["total_value_eur_evidence"] == (
        "Schedule 1 total_eur=120000 and six payment amounts sum to 120000 EUR"
    )
    assert commercial["total_value_usd_is_evidence"] is False
    assert commercial["observed_payment_amounts"] == [18000, 24000, 30000, 18000, 24000, 6000]
    assert sum(commercial["observed_payment_percentages"]) == 100.0
    assert commercial["schedule1_total_eur"] == 120000
    assert commercial["total_value_usd"] is None


def test_saved_run_c4_evidence_and_cost_estimate(saved) -> None:
    parent = saved["parent"]
    reference = saved["reference"]
    candidate = saved["artifact"]["document"]
    report = evidence_completeness_report(
        parent_document=parent.document,
        reference_document=reference.document,
        candidate_document=candidate,
        parent_audit=parent.audit_report,
        reference_audit=reference.audit_report,
    )
    assert report["eu_ai_act"]["available_in_local_corpus"] is True
    assert report["eu_ai_act"]["chunk_count"] == 14
    assert len(report["eu_ai_act"]["retrieved_in_revision_1"]) == 0
    assert len(report["eu_ai_act"]["retrieved_in_revision_4"]) == 1
    assert len(report["eu_ai_act"]["retrieved_in_revision_5_candidate"]) == 14
    assert report["eu_ai_act"]["declared_source_groups_match_corpus"] is True
    assert report["german_works_council"]["available"] is True
    assert any(
        hit["id"] == "de-betrvg-87-works-council"
        for hit in report["german_works_council"]["hits"]
    )
    assert report["source_verification"]["clause_14"]["verified"] is True
    assert report["source_verification"]["clause_15"]["verified"] is True
    assert "applicability" in report["german_works_council"]["gap"].lower()
    cost = estimate_one_fresh_audit(
        reference_document=reference.document,
        reference_evidence_block=build_evidence_block(reference.document["retrieved_evidence_ids"]),
        candidate_document=candidate,
        candidate_evidence_block=build_evidence_block(candidate["retrieved_evidence_ids"]),
        blueprint=json.loads(
            (ROOT / "data" / "artifacts" / "run-0627ffc6a2ac" / "backlog.json").read_text(encoding="utf-8")
        ),
    )
    assert cost["live_call_made"] is False
    assert cost["model"] == "gpt-6.1-terra"
    assert cost["max_tokens"] == 12000
    assert cost["prompt"]["anchor_actual_prompt_tokens"] == 36196
    assert cost["prompt"]["calibrated_candidate_prompt_tokens"] > 30000
    assert 0 < cost["estimate_usd"] < cost["worst_case_usd"]
    assert cost["budget"]["approved_usd"] == 24.0
    assert cost["budget"]["remaining_usd"] == 10.432743
    assert cost["budget"]["headroom_after_worst_case_usd"] > 10.0
    assert cost["budget"]["phase_5_9_spend_usd"] == 0.0


def test_saved_run_historical_artifact_integrity_is_unchanged() -> None:
    saved_artifact = json.loads(
        (ROOT / "docs" / "fin-509" / "phase5.9-revision-5-candidate.json").read_text(encoding="utf-8")
    )
    assert saved_artifact["historical_integrity"]["unchanged"] is True
    assert saved_artifact["historical_integrity"]["answers_unchanged"] is True
    assert saved_artifact["historical_integrity"]["revisions_unchanged"] is True
    assert saved_artifact["historical_integrity"]["revision_status"] == {
        "1": "audited", "2": "rejected", "3": "rejected", "4": "rejected"
    }
    assert saved_artifact["historical_integrity"]["all_answers_answered"] is True
    assert saved_artifact["historical_integrity"]["answer_count"] == 9
