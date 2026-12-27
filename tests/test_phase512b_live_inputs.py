"""Phase 5.12B live-input independence and deterministic live-helper tests."""

from __future__ import annotations

import copy
import json
import socket
import sqlite3
from pathlib import Path

from sowsprint.review import scenario_b as sb
from sowsprint.review import scenario_b_live as sbl

ROOT = Path(__file__).resolve().parents[1]
REVISION_6_CANDIDATE = ROOT / "docs" / "fin-509" / "phase5.16b-revision-6-candidate.json"
ARCHIVE = ROOT / "docs" / "fin-509" / "scenario-b" / "archive"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _inputs() -> dict:
    """Historical Revision 6 context: the archived 5.16A-1/v1.2.0 live inputs."""
    inputs = sbl.load_live_inputs()
    if inputs["commercial"].get("commercial_record_version") == "5.16A-1":
        return inputs
    inputs["commercial"] = _read(ARCHIVE / "commercial-terms-v5.16A-1.json")
    blueprint_fixture = _read(ARCHIVE / "technical-blueprint-v1.2.0.json")
    inputs["blueprint_fixture"] = blueprint_fixture
    inputs["blueprint"] = blueprint_fixture["blueprint"]
    inputs["manifest"] = _read(ARCHIVE / "synthetic-evidence-sources-v5.16A-1.json")
    inputs["semantic_matrix"] = _read(ARCHIVE / "semantic-support-matrix-v5.16A-1.json")
    inputs["confirmations"] = _read(ARCHIVE / "synthetic-confirmations-v5.16A-1.json")
    inputs["config"] = _read(ARCHIVE / "controlled-live-config-v1.3.0.json")
    inputs["test_plan"] = _read(ARCHIVE / "jira-notion-test-plan-v5.16A-1.json")
    inputs["business_brief"] = _read(ARCHIVE / "business-brief-v5.16A-1.json")
    inputs["live_business_brief"] = sbl._live_business_brief(inputs["business_brief"])
    inputs["scope"] = inputs["live_business_brief"]["requirement_scope"]
    return inputs


def _approved_revision_6_document() -> dict:
    return json.loads(REVISION_6_CANDIDATE.read_text(encoding="utf-8"))["document"]


def test_live_input_loader_returns_only_approved_inputs() -> None:
    inputs = _inputs()
    assert "parent_artifact" not in inputs
    assert "candidate_artifact" not in inputs
    assert "trail" not in inputs
    assert "approval" not in inputs
    assert inputs["config"]["offline_fixture_boundary"]["mock_audit_is_valid_live_evidence"] is False
    assert inputs["config"]["offline_fixture_boundary"]["allows_live_generation"] is False
    assert inputs["manifest"]["synthetic"] is True
    assert inputs["commercial"]["liability"]["general_cap_usd"] == 480000.0


def test_generation_and_audit_contexts_do_not_contain_offline_reference_sow_or_mock_verdict() -> None:
    inputs = _inputs()
    offline = sb.load_scenario_b()
    reference_bodies = [
        clause["body"] for clause in offline["candidate_artifact"]["document"]["clauses"]
    ]
    generation = sbl.build_generation_context(inputs)
    audit = sbl.build_audit_context(inputs)
    for body in reference_bodies:
        assert body not in generation
        assert body not in audit
    assert "MOCK AUDIT" not in audit
    assert "raw scripted judge" not in audit
    assert "expected verdict" not in audit.lower() or "no expected" in audit.lower()
    assert "no expected" in audit.lower()
    assert "offline reference sow" in generation.lower()
    assert "do not assume an expected audit verdict" in generation.lower()
    assert inputs["config"]["excluded_from_generator_and_critic"]
    assert "sow-revision-2-candidate.json" in inputs["config"][
        "excluded_from_generator_and_critic"
    ]


def test_evidence_is_built_deterministically_with_all_thirty_three_chunks() -> None:
    inputs = _inputs()
    block, result, chunks = sbl.build_evidence(inputs)
    assert len(result.chunks) == 33
    assert len(chunks) == 33
    assert block
    manifest_ids = {
        chunk_id
        for source in inputs["manifest"]["sources"]
        for chunk_id in source["chunk_ids"]
    }
    assert {chunk.chunk_id for chunk in result.chunks} == manifest_ids
    assert "id=SYN-WARRANTY-01-C1" in block
    assert "id=SYN-SLA-HYPERCARE-01-C1" in block
    assert "id=SYN-ACCEPTANCE-01-C2" in block
    assert "id=SYN-COMMERCIAL-VARIATION-01-C1" in block
    again = sbl.build_evidence(inputs)
    assert again[0] == block
    assert [chunk.chunk_id for chunk in again[1].chunks] == [
        chunk.chunk_id for chunk in result.chunks
    ]


def test_estimated_worst_case_fits_the_authorised_phase_cap() -> None:
    inputs = _inputs()
    estimate = sbl.build_budget_estimate(
        inputs,
        max_retries=1,
        phase_spent_usd=0.0,
        phase_cap_usd=5.0,
        approved_budget_usd=24.0,
        prior_total_spent_usd=13.759397,
    )
    assert estimate["fits"] is True
    assert estimate["fits_phase_cap"] is True
    assert estimate["worst_case_usd"] < 5.0
    assert estimate["generation_worst_case_usd"] > 0
    assert estimate["embedding_cost_usd"] == 0.0
    assert estimate["authorised_sequence"] == {
        "full_generations": 1,
        "initial_full_audits": 1,
        "targeted_repair_cycles": 2,
        "additional_full_audits": 2,
        "second_full_regeneration_allowed": False,
    }


def test_live_deterministic_validator_accepts_the_approved_offline_sow_shape() -> None:
    """The current approved shape passes; the pre-B13-B18 historical shape does not.

    Revision 6 is the current approved deterministic Scenario B shape after B13-B18 and
    Revision 6. The old offline candidate (Revision 2) is retained as history and must
    now be rejected for the mandatory procedures/versions added by the new rules.
    """
    inputs = _inputs()
    candidate = _approved_revision_6_document()
    report = sbl.validate_live_document(candidate, inputs)
    assert report["ok"], report["errors"]
    assert report["semantic"]["ok"] is True
    assert report["consistency"] == []

    historical = sb.load_scenario_b()["candidate_artifact"]["document"]
    historical_report = sbl.validate_live_document(historical, inputs)
    assert historical_report["ok"] is False
    assert any(
        "mandatory_prerequisite_procedures" in error
        for error in historical_report["errors"]
    )
    assert any(
        "blueprint_reference_consistency" in error
        for error in historical_report["errors"]
    )

    tampered = copy.deepcopy(candidate)
    clause8 = next(clause for clause in tampered["clauses"] if clause["number"] == "8")
    clause8["citations"] = ["SYN-LIABILITY-CAP-01-C1"]
    bad = sbl.validate_live_document(tampered, inputs)
    assert bad["ok"] is False
    assert any("SYN-LIABILITY-CAP-01-C1" in error for error in bad["errors"])


def test_conditional_schedules_are_attached_without_rewriting_generated_clauses() -> None:
    inputs = _inputs()
    scenario = sb.load_scenario_b()
    source = scenario["candidate_artifact"]["document"]
    source_without_schedules = copy.deepcopy(source)
    source_without_schedules["schedules"] = []
    source_without_schedules["payment_schedule"] = []
    source_without_schedules["retrieved_evidence_ids"] = []
    normalized = sbl.normalize_generated_document(
        source_without_schedules, inputs, revision=4, generated_at="2027-01-04T09:00:00"
    )
    assert [clause["body"] for clause in normalized["clauses"]] == [
        clause["body"] for clause in source_without_schedules["clauses"]
    ]
    assert normalized["revision"] == 4
    assert len(normalized["schedules"]) == 2
    assert normalized["payment_schedule"] == [
        {
            "name": payment["name"],
            "trigger": payment["trigger"],
            "percentage": payment["percentage"],
            "amount_usd": payment["amount_usd"],
        }
        for payment in inputs["commercial"]["payments"]
    ]
    assert normalized["retrieved_evidence_ids"] == [
        chunk_id
        for source_entry in inputs["manifest"]["sources"]
        for chunk_id in source_entry["chunk_ids"]
    ]


def test_live_helpers_make_no_network_or_database_call(monkeypatch) -> None:
    def forbidden(*_args, **_kwargs):
        raise AssertionError("a network or database call was attempted")

    monkeypatch.setattr(sqlite3, "connect", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    inputs = _inputs()
    sbl.build_evidence(inputs)
    sbl.build_generation_context(inputs)
    sbl.build_audit_context(inputs)
    sbl.build_budget_estimate(
        inputs,
        max_retries=1,
        phase_spent_usd=0.0,
        phase_cap_usd=5.0,
        approved_budget_usd=24.0,
        prior_total_spent_usd=13.759397,
    )


def test_live_brief_view_removes_offline_and_mock_criteria_but_preserves_scope() -> None:
    inputs = _inputs()
    raw = inputs["business_brief"]
    live = inputs["live_business_brief"]
    raw_text = __import__("json").dumps(raw)
    live_text = __import__("json").dumps(live)
    assert "Offline-only validation; no network calls." not in live_text
    assert "Live LLM generation, paid provider calls, or real API writes." not in live_text
    assert "deterministic mock audit" not in live_text
    assert "after removing one specific defect" not in live_text
    assert "offline demonstration only" not in live_text
    assert "MOCK AUDIT" not in live_text
    assert "Offline-only validation; no network calls." in raw_text
    assert live["requirement_scope"]["deliverables"] == raw["requirement_scope"]["deliverables"]
    assert [item["id"] for item in live["requirements"]] == [
        item["id"] for item in raw["requirements"]
    ]
    assert live["requirement_scope"]["success_metrics"]
    assert any("real full Critic audit" in item for item in live["requirement_scope"]["success_metrics"])
    assert any(
        "30-calendar-day hypercare" in item["statement"]
        for item in live["requirements"]
        if item["id"] == "REQ-B-06"
    )


def test_generation_retry_plus_no_retry_repairs_still_fits_the_phase_cap() -> None:
    inputs = _inputs()
    estimate = sbl.build_budget_estimate(
        inputs,
        max_retries=1,
        generation_max_retries=2,
        phase_spent_usd=0.0,
        phase_cap_usd=5.0,
        approved_budget_usd=24.0,
        prior_total_spent_usd=13.759397,
    )
    assert estimate["fits"] is True
    assert estimate["generation_max_retries"] == 2
    assert estimate["other_max_retries"] == 1
    assert estimate["worst_case_usd"] < 5.0


def test_pruning_removes_only_irrelevant_citations_and_restores_semantic_pass() -> None:
    inputs = _inputs()
    document = copy.deepcopy(_approved_revision_6_document())
    original_clause8 = next(
        clause for clause in document["clauses"] if clause["number"] == "8"
    )
    original_citations = list(original_clause8["citations"])
    original_clause8["citations"] = [
        *original_clause8["citations"],
        "SYN-LIABILITY-CAP-01-C1",
    ]
    rejected = sbl.validate_live_document(document, inputs)
    assert rejected["ok"] is False
    assert any(
        "existing but substantively irrelevant evidence" in error
        and "SYN-LIABILITY-CAP-01-C1" in error
        for error in rejected["errors"]
    )
    pruned, removed = sbl.prune_irrelevant_citations(
        document, inputs["semantic_matrix"]
    )
    assert removed == {"8": ["SYN-LIABILITY-CAP-01-C1"]}
    pruned_clause8 = next(
        clause for clause in pruned["clauses"] if clause["number"] == "8"
    )
    assert pruned_clause8["citations"] == original_citations
    assert "SYN-LIABILITY-CAP-01-C1" not in pruned_clause8["citations"]
    for clause in pruned["clauses"]:
        if clause["number"] != "8":
            original = next(
                item for item in document["clauses"] if item["number"] == clause["number"]
            )
            assert clause["citations"] == original["citations"]
    after_pruning = sbl.validate_live_document(pruned, inputs)
    assert after_pruning["ok"] is True, after_pruning["errors"]
    assert after_pruning["semantic"]["ok"] is True

    # The historical pre-B13-B18 shape still fails even if a stray citation is pruned.
    historical = sb.load_scenario_b()["candidate_artifact"]["document"]
    assert sbl.validate_live_document(historical, inputs)["ok"] is False
    historical_pruned, _ = sbl.prune_irrelevant_citations(
        historical, inputs["semantic_matrix"]
    )
    assert sbl.validate_live_document(historical_pruned, inputs)["ok"] is False


def test_live_schedule_carries_fixed_blueprint_story_dependencies() -> None:
    inputs = _inputs()
    schedule = sbl.live_schedule_1(inputs["blueprint"])
    stories = [
        story
        for milestone in schedule["milestones"]
        for epic in milestone["epics"]
        for story in epic["stories"]
    ]
    with_dependencies = [story for story in stories if story.get("dependencies")]
    assert with_dependencies
    for story in with_dependencies:
        key = story["title"].split(" - ", 1)[0]
        expected = [
            dependency
            for milestone in inputs["blueprint"]["milestones"]
            for epic in milestone["epics"]
            for blueprint_story in epic["stories"]
            if blueprint_story["key"] == key
            for dependency in blueprint_story["depends_on"]
        ]
        assert story["dependencies"] == expected


def test_model_degradation_flag_is_cleared_only_for_a_real_completed_provider() -> None:
    payload = {
        "degraded": True,
        "degradation_reason": "could not run checks",
        "audit_identifiers": {
            "used_provider": "openai",
            "configured_provider": "openai",
        },
    }
    result = sbl.clear_model_reported_degradation(payload)
    assert result["changed"] is True
    assert payload["degraded"] is False
    assert payload["audit_trace"]["model_self_reported_degraded"] is True
    offline = {
        "degraded": True,
        "degradation_reason": "provider unreachable",
        "audit_identifiers": {
            "used_provider": "offline",
            "configured_provider": "openai",
        },
    }
    assert sbl.clear_model_reported_degradation(offline)["changed"] is False
    assert offline["degraded"] is True


def test_approved_deterministic_schedule_change_is_not_a_material_regression() -> None:
    from sowsprint.review.scenario_b import sow_change_summary

    scenario = sb.load_scenario_b()
    parent = scenario["parent_artifact"]["document"]
    candidate = copy.deepcopy(scenario["candidate_artifact"]["document"])
    candidate["schedules"] = [{"schedule": "1", "title": "different approved projection"}]
    without_exception = sow_change_summary(
        parent, candidate, expected_changed_clauses={"3"}
    )
    assert without_exception["material_regression"] is True
    assert without_exception["unexpected_changed_fields"] == ["schedules"]
    with_exception = sow_change_summary(
        parent,
        candidate,
        expected_changed_clauses={"3"},
        expected_changed_fields={"schedules"},
    )
    assert with_exception["material_regression"] is False
    assert with_exception["unexpected_changed_fields"] == []
