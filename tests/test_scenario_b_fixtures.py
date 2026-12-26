"""Scenario B fixture tests: completeness, synthetic labels, dry-run plan, independence."""

from __future__ import annotations

import copy
import shutil
import socket

import pytest

from sowsprint.review import scenario_b as sb
from sowsprint.review.scenario_b_fixtures import blueprint_digest

EXPECTED_BLUEPRINT_SHA256 = "eb1d8f063d2ec1d92d6a524b2c2a89bb29cb003ba28a165c24f7d3e064089a47"
PREVIOUS_BLUEPRINT_V1_1_0_SHA256 = "5c768162fb89df3e841c443ca5d56af24880bfbd40135e54c0fd674be29c6eaf"
PREVIOUS_BLUEPRINT_SHA256 = "a0b754b9478eb8bd19269fa3052325cd04a75be02a65ce9ecc19787331a457dd"


@pytest.fixture(scope="module")
def scenario() -> dict:
    return sb.load_scenario_b()


# --------------------------------------------------------------------------------------
# (a) Fully specified requirements and a fixed Blueprint
# --------------------------------------------------------------------------------------


def test_blueprint_has_a_stable_id_version_and_sha256(scenario: dict) -> None:
    fixture = scenario["blueprint"]
    assert fixture["id"] == "SOWB-BLUEPRINT-001"
    assert fixture["version"] == "1.3.0"
    assert fixture["status"] == "FIXED_BASELINE"
    assert fixture["synthetic"] is True
    assert fixture["sha256"] == EXPECTED_BLUEPRINT_SHA256
    assert fixture["sha256"] == blueprint_digest(fixture)
    assert len(fixture["sha256"]) == 64
    assert sb.validate_blueprint(fixture) == []
    archived = sb._read_json(
        sb.scenario_b_dir() / "archive", "technical-blueprint-v1.0.0.json"
    )
    assert archived["version"] == "1.0.0"
    assert archived["sha256"] == PREVIOUS_BLUEPRINT_SHA256
    archived_v1_1 = sb._read_json(
        sb.scenario_b_dir() / "archive", "technical-blueprint-v1.1.0.json"
    )
    assert archived_v1_1["version"] == "1.1.0"
    assert archived_v1_1["sha256"] == PREVIOUS_BLUEPRINT_V1_1_0_SHA256
    assert any(
        item.get("version") == "1.0.0"
        and item.get("sha256") == PREVIOUS_BLUEPRINT_SHA256
        for item in fixture.get("change_history") or []
    )
    assert any(
        item.get("version") == "1.1.0"
        and item.get("sha256") == PREVIOUS_BLUEPRINT_V1_1_0_SHA256
        for item in fixture.get("change_history") or []
    )


def test_blueprint_fully_specifies_milestones_epics_stories_points_ac_nfr_and_dod(
    scenario: dict,
) -> None:
    blueprint = scenario["blueprint"]["blueprint"]
    stories = [
        story
        for milestone in blueprint["milestones"]
        for epic in milestone["epics"]
        for story in epic["stories"]
    ]
    assert len(blueprint["milestones"]) == 4
    assert len(stories) == 13
    assert blueprint["estimated_total_points"] == 73
    assert blueprint["estimated_duration_weeks"] == 16
    assert len(blueprint["non_functional_requirements"]) == 8
    assert len(blueprint["definition_of_done"]) == 16
    assert blueprint["tech_stack"]
    story_keys = {story["key"] for story in stories}
    assert len(story_keys) == 13
    for story in stories:
        assert story["title"]
        assert story["as_a"] and story["i_want"] and story["so_that"]
        assert story["story_points"] > 0
        assert story["acceptance_criteria"]
        for criterion in story["acceptance_criteria"]:
            assert criterion["given"] and criterion["when"] and criterion["then"]
        for dependency in story["depends_on"]:
            assert dependency in story_keys
    assert all(blueprint["non_functional_requirements"])
    assert all(blueprint["definition_of_done"])


def test_business_brief_has_fully_specified_requirements_with_no_open_questions(
    scenario: dict,
) -> None:
    brief = scenario["business_brief"]
    blueprint = scenario["blueprint"]["blueprint"]
    story_keys = {
        story["key"]
        for milestone in blueprint["milestones"]
        for epic in milestone["epics"]
        for story in epic["stories"]
    }
    assert brief["synthetic"] is True
    assert brief["synthetic_marker"] == sb.SYNTHETIC_MARKER
    assert brief["scenario_id"] == sb.SCENARIO_ID
    assert brief["scenario_family"] == "B"
    assert not brief["open_questions"]
    scope = brief["requirement_scope"]
    assert scope["status"] == "COMPLETE"
    assert scope["confidence"] == 1.0
    assert scope["clarifying_questions"] == []
    assert scope["missing_variables"] == []
    assert scope["jurisdiction"] == "EU"
    assert scope["timeline_weeks"] == 16
    assert scope["team_size"] == 8
    for field in (
        "deliverables",
        "out_of_scope",
        "constraints",
        "integrations",
        "target_users",
        "success_metrics",
        "assumptions",
        "risks",
        "compliance_flags",
    ):
        assert scope[field], f"requirement_scope.{field} must be populated"
    requirements = brief["requirements"]
    assert len(requirements) >= 5
    mapped: set[str] = set()
    for item in requirements:
        assert item["id"] and item["statement"] and item["priority"]
        assert item["acceptance_criteria"] and item["verification"]
        mapped.update(item["mapped_stories"])
    assert mapped == story_keys
    assert sb.validate_requirements(brief, blueprint) == []


def test_schedule_1_preserves_every_blueprint_story_point_and_criterion(
    scenario: dict,
) -> None:
    blueprint = scenario["blueprint"]["blueprint"]
    document = scenario["candidate_artifact"]["document"]
    schedule = next(
        item for item in document["schedules"] if str(item.get("schedule") or item.get("id")) == "1"
    )
    assert schedule["estimated_total_points"] == blueprint["estimated_total_points"]
    assert schedule["estimated_duration_weeks"] == blueprint["estimated_duration_weeks"]
    assert schedule["non_functional_requirements"] == blueprint["non_functional_requirements"]
    assert schedule["definition_of_done"] == blueprint["definition_of_done"]
    by_milestone = {milestone["id"]: milestone for milestone in schedule["milestones"]}
    for milestone in blueprint["milestones"]:
        milestone_id = milestone["name"].split(" ", 1)[0]
        scheduled_milestone = by_milestone[milestone_id]
        by_epic = {epic["key"]: epic for epic in scheduled_milestone["epics"]}
        for epic in milestone["epics"]:
            scheduled_epic = by_epic[epic["key"]]
            by_title = {story["title"]: story for story in scheduled_epic["stories"]}
            for story in epic["stories"]:
                scheduled_story = by_title[f"{story['key']} - {story['title']}"]
                assert scheduled_story["points"] == story["story_points"]
                statement = (
                    f"As a {story['as_a']}, I want {story['i_want']}, so that {story['so_that']}."
                )
                expected = [statement]
                expected.extend(
                    f"GIVEN {criterion['given']} WHEN {criterion['when']} THEN {criterion['then']}."
                    for criterion in story["acceptance_criteria"]
                )
                assert scheduled_story["acceptance_criteria"] == expected


# --------------------------------------------------------------------------------------
# (b) Commercial terms
# --------------------------------------------------------------------------------------


def test_commercial_terms_are_complete_and_reconcile_to_the_sow(scenario: dict) -> None:
    commercial = scenario["commercial"]
    assert commercial["is_real_agreement"] is False
    assert "NOT A REAL AGREEMENT" in commercial["baseline_status"]
    assert commercial["currency"] == "USD"
    assert commercial["total_value_usd"] == 480000.0
    assert commercial["payment_count"] == 6
    payments = commercial["payments"]
    assert len(payments) == 6
    assert [payment["percentage"] for payment in payments] == [10.0, 15.0, 20.0, 20.0, 20.0, 15.0]
    assert sum(payment["percentage"] for payment in payments) == 100.0
    assert sum(payment["amount_usd"] for payment in payments) == 480000.0
    assert all(payment["trigger"] and payment["name"] for payment in payments)
    assert commercial["warranty_days"] == 90
    assert "Federal Republic of Germany" in commercial["governing_law"]
    assert commercial["place_of_jurisdiction"] == "Berlin, Germany"
    assert commercial["jurisdiction_city"] == "Berlin"
    assert commercial["liability"]["general_cap_usd"] == 480000.0
    assert commercial["liability"]["confirmation_status"] == sb.SYNTHETIC_MARKER
    assert commercial["liability"]["is_real_legal_opinion"] is False
    assert commercial["liability"]["is_real_approval"] is False
    assert commercial["pro_rata"]["partial_milestone_basis"]
    assert sb.validate_commercial_terms(commercial, scenario["blueprint"]["blueprint"]) == []
    for artifact_key in ("parent_artifact", "candidate_artifact"):
        payment_schedule = scenario[artifact_key]["document"]["payment_schedule"]
        assert len(payment_schedule) == 6
        assert payment_schedule == [
            {
                "name": payment["name"],
                "trigger": payment["trigger"],
                "percentage": payment["percentage"],
                "amount_usd": payment["amount_usd"],
            }
            for payment in payments
        ]


# --------------------------------------------------------------------------------------
# (c) Synthetic evidence and confirmations
# --------------------------------------------------------------------------------------


def test_synthetic_confirmations_are_unambiguous_test_fixtures(scenario: dict) -> None:
    confirmations = scenario["confirmations"]
    records = confirmations["confirmations"]
    assert len(records) == 5
    assert {record["role"] for record in records} == set(sb.REQUIRED_CONFIRMATION_ROLES)
    assert (
        sb.validate_synthetic_evidence(scenario["evidence"], confirmations, sb.scenario_b_dir())
        == []
    )
    for record in records:
        assert record["status"] == sb.SYNTHETIC_MARKER
        assert record["label"] == sb.SYNTHETIC_MARKER
        assert "SYNTHETIC" in record["confirming_party"].upper()
        assert record["is_real_legal_opinion"] is False
        assert record["is_real_approval"] is False
        assert record["usable_as_real_confirmation"] is False
        assert "NOT A REAL LEGAL OPINION" in record["label"]
        assert "NOT REAL APPROVAL" in record["label"]
    manifest = scenario["evidence"]
    for source in manifest["sources"]:
        path = sb.scenario_b_dir() / source["file"]
        text = path.read_text(encoding="utf-8")
        assert text.startswith(sb.SYNTHETIC_MARKER)
        assert source["is_real_legal_source"] is False
        assert source["is_real_legal_opinion"] is False
        assert source["synthetic"] is True


def test_tampering_with_a_confirmation_label_is_detected(scenario: dict) -> None:
    confirmations = copy.deepcopy(scenario["confirmations"])
    target = confirmations["confirmations"][0]
    target["label"] = "Real approval"
    target["status"] = "APPROVED"
    target["is_real_approval"] = True
    errors = sb.validate_confirmations(confirmations, scenario["evidence"])
    assert errors
    assert any("status" in error or "label" in error for error in errors)
    assert any("real opinion or approval" in error for error in errors)


def test_tampering_with_a_synthetic_source_file_is_detected(scenario: dict, tmp_path) -> None:
    copied = tmp_path / "scenario-b"
    shutil.copytree(sb.scenario_b_dir(), copied)
    source = copied / "synthetic-sources" / "SYN-DPO-01.md"
    source.write_text(
        "This is a real legal opinion from a real DPO.\n",
        encoding="utf-8",
    )
    errors = sb.validate_synthetic_evidence(scenario["evidence"], scenario["confirmations"], copied)
    assert errors
    assert any("sha256 does not match" in error for error in errors)
    assert any("must start with the synthetic marker" in error for error in errors)


# --------------------------------------------------------------------------------------
# (f) Jira / Notion payload plan: dry-run only and no external calls
# --------------------------------------------------------------------------------------


def test_jira_notion_plan_is_test_only_and_dry_run(scenario: dict) -> None:
    plan = scenario["test_plan"]
    assert plan["environment"] == "TEST_ONLY"
    assert plan["dry_run"] is True
    assert plan["live_execution_allowed"] is False
    assert plan["external_calls_executed"] == 0
    assert plan["owner_authorisation_required"] is True
    assert plan["target"]["credentials_used"] is False
    assert plan["target"]["jira"]["project_key"] == "SOWBTEST"
    assert plan["target"]["notion"]["parent_page_id"] == "TEST-ONLY-NOTION-PARENT-PLACEHOLDER"
    assert plan["counts"] == {
        "jira_projects": 1,
        "jira_epics": 4,
        "jira_stories": 13,
        "notion_pages": 1,
        "total_calls": 19,
    }
    assert sb.validate_jira_notion_plan(plan, scenario["blueprint"]["blueprint"]) == []
    preview = sb.dry_run_preview(plan)
    assert len(preview) == 19
    assert preview[0]["tool"] == "create_jira_project_workspace"
    assert preview[-1]["tool"] == "create_notion_page"


def test_jira_notion_plan_rejects_a_live_switch_and_unknown_tools(scenario: dict) -> None:
    plan = copy.deepcopy(scenario["test_plan"])
    plan["environment"] = "PRODUCTION"
    plan["dry_run"] = False
    plan["live_execution_allowed"] = True
    plan["external_calls_executed"] = 1
    plan["plan"]["calls"].append(
        {"tool": "update_jira_issue", "arguments": {"issue_key": "SOWBTEST-1", "fields": {}}}
    )
    errors = sb.validate_jira_notion_plan(plan, scenario["blueprint"]["blueprint"])
    assert errors
    assert any("TEST_ONLY" in error for error in errors)
    assert any("dry-run" in error for error in errors)
    assert any("live execution" in error for error in errors)
    assert any("zero external calls" in error for error in errors)
    assert any("unknown tools" in error for error in errors)


def test_plan_validation_and_preview_make_no_network_calls(scenario: dict, monkeypatch) -> None:
    def no_network(*_args, **_kwargs):
        raise AssertionError("a network call was attempted")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket, "create_connection", no_network)
    assert (
        sb.validate_jira_notion_plan(scenario["test_plan"], scenario["blueprint"]["blueprint"])
        == []
    )
    assert len(sb.dry_run_preview(scenario["test_plan"])) == 19


# --------------------------------------------------------------------------------------
# (g) Scenario A and B stay independent
# --------------------------------------------------------------------------------------


def test_scenario_b_identifiers_and_fixtures_do_not_reference_scenario_a(
    scenario: dict,
) -> None:
    assert scenario["business_brief"]["scenario_id"].startswith("scenario-b")
    assert scenario["business_brief"]["scenario_family"] == "B"
    assert scenario["trail"]["run_id"].startswith("run-scenario-b")
    assert scenario["approval"]["review_id"].startswith("run-scenario-b")
    assert sb.SCENARIO_ID.startswith("scenario-b")
    base = sb.scenario_b_dir()
    assert base.name == "scenario-b"
    assert not (base / "scenario-a").exists()
    for path in base.rglob("*.json"):
        lowered = path.read_text(encoding="utf-8").lower()
        assert "scenario-a" not in lowered, f"{path} references Scenario A state"
        assert "scenario_a" not in lowered, f"{path} references Scenario A state"
    for path in (base / "synthetic-sources").glob("*.md"):
        lowered = path.read_text(encoding="utf-8").lower()
        assert "scenario-a" not in lowered
        assert "scenario_a" not in lowered


# --------------------------------------------------------------------------------------
# (h) Phase 5.12B — B2/B3/B4 data fixes and B5 semantic evidence
# --------------------------------------------------------------------------------------


def test_evidence_corpus_has_distinct_support_sources_for_every_required_topic(
    scenario: dict,
) -> None:
    manifest = scenario["evidence"]
    roles = {source["role"] for source in manifest["sources"]}
    for required in (
        "warranty",
        "service_levels",
        "acceptance_procedure",
        "commercial_terms",
        "payment_schedule",
        "intellectual_property",
        "termination",
        "confidentiality",
        "governance",
    ):
        assert required in roles, f"missing distinct evidence source role {required}"
    assert len(manifest["sources"]) >= 14
    assert all(source["is_real_legal_opinion"] is False for source in manifest["sources"])
    assert len(scenario["confirmations"]["confirmations"]) == 5
    for source in manifest["sources"]:
        if source["role"] in sb.REQUIRED_CONFIRMATION_ROLES:
            assert source["confirmation_id"]
        else:
            assert source["confirmation_id"] == ""
            assert source["evidence_only"] is True
    semantic = scenario["semantic_support"]
    assert semantic["semantic_verification_version"]
    assert semantic["grounding_formula"].startswith("compute_grounding")
    assert {entry["number"] for entry in semantic["clauses"]} == {
        "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15",
        "16", "17",
    }
    assert all(claim["material"] is True for claim in semantic["claims"])
    assert all(claim["supporting_chunk_ids"] for claim in semantic["claims"])


def test_liability_caps_are_b7_structured_without_a_fees_formula(scenario: dict) -> None:
    commercial = scenario["commercial"]
    assert commercial["commercial_record_version"] == "5.17A-1"
    assert commercial["previous_commercial_record_version"] == "5.16A-1"
    liability = commercial["liability"]
    assert liability["general_cap_usd"] == 480000.0
    assert liability["increased_aggregate_cap_usd"] == 960000.0
    assert liability["total_limited_liability_cap_usd"] == 960000.0
    assert liability["caps_additive"] is False
    assert liability["same_damage_counted_once"] is True
    assert liability["caps_fixed_independent_of_payments"] is True
    assert "USD 960,000" in liability["cap_basis"]
    for artifact_key in ("parent_artifact", "candidate_artifact"):
        clause9 = next(
            clause
            for clause in scenario[artifact_key]["document"]["clauses"]
            if clause["number"] == "9"
        )
        body = clause9["body"]
        assert "USD 480,000" in body
        assert "USD 960,000" in body
        assert "do not add" in body
        assert "1,440,000" in body
        assert "100% of the fees" not in body
        assert "twelve months" not in body
        assert "preceding the claim" not in body
    chunk = (
        sb.scenario_b_dir() / "synthetic-sources" / "SYN-LIABILITY-CAP-01.md"
    ).read_text(encoding="utf-8")
    assert "100% of fees" not in chunk
    assert "twelve months preceding" not in chunk
    assert "USD 960,000" in chunk


def test_service_credits_are_removed_but_sla_obligations_remain(scenario: dict) -> None:
    for artifact_key in ("parent_artifact", "candidate_artifact"):
        clause6 = next(
            clause
            for clause in scenario[artifact_key]["document"]["clauses"]
            if clause["number"] == "6"
        )
        body = clause6["body"].lower()
        assert "no monetary service credits" in body
        assert "no separate monthly run fee" in body
        assert "10%" not in body
        assert "99.0% availability" in body
        assert "4-hour response" in body
        assert "restoration" in body
        assert "1 business day" in body
        assert "defect-remediation" in body
    commercial = scenario["commercial"]
    assert "no monetary service credits" in commercial["service_credits"].lower()
    assert "no separate monthly run fee" in commercial["service_credits"].lower()


def test_hypercare_and_warranty_have_one_final_acceptance_start_point(scenario: dict) -> None:
    commercial = scenario["commercial"]
    assert commercial["hypercare_days"] == 30
    assert commercial["hypercare_start"] == "Final Acceptance"
    assert commercial["warranty_days"] == 90
    assert commercial["warranty_start"] == "Final Acceptance"
    assert "Final Acceptance" in commercial["acceptance_process"]
    assert "Final Acceptance" in commercial["final_acceptance_definition"]
    assert "start of the 90-day warranty" not in commercial["payments"][-1]["trigger"]
    for artifact_key in ("parent_artifact", "candidate_artifact"):
        clauses = {
            clause["number"]: clause["body"]
            for clause in scenario[artifact_key]["document"]["clauses"]
        }
        assert "Final Acceptance" in clauses["5"]
        assert "Intermediate milestone acceptance does not start" in clauses["5"]
        assert "not conditional on the start of the warranty" in clauses["5"]
        assert "Hypercare starts on Final Acceptance" in clauses["6"]
        assert "30 calendar days" in clauses["6"]
        assert "90 calendar days from Final Acceptance" in clauses["8"]
        assert "intermediate milestone acceptance does not start" in clauses["8"]
    findings = sb.scenario_b_consistency_findings(
        scenario["candidate_artifact"]["document"], commercial
    )
    assert findings == []


def test_existing_but_substantively_irrelevant_citation_is_rejected(scenario: dict) -> None:
    """B5 negative test: an id that exists in evidence is not automatically evidence.

    The grounding formula (existence only) is deliberately unchanged; the separate semantic
    verifier rejects the warranty clause citing the liability-cap chunk.
    """
    document = copy.deepcopy(scenario["candidate_artifact"]["document"])
    clause8 = next(clause for clause in document["clauses"] if clause["number"] == "8")
    clause8["citations"] = ["SYN-LIABILITY-CAP-01-C1"]
    errors = sb.validate_semantic_support(
        document, scenario["semantic_support"], scenario["evidence"]
    )
    assert errors
    assert any("SYN-LIABILITY-CAP-01-C1" in error for error in errors)
    assert any("substantively irrelevant" in error for error in errors)
    report = sb.semantic_verification_report(
        document, scenario["semantic_support"], scenario["evidence"]
    )
    assert report["ok"] is False
    # Grounding existence still counts the existing id, proving the two checks are separate.
    from sowsprint.models import SOWDocument, compute_grounding

    assert compute_grounding(SOWDocument.model_validate(document)).ratio == 1.0


def test_controlled_live_config_is_separate_versioned_and_test_only(scenario: dict) -> None:
    config = scenario["live_config"]
    assert config["live_config_id"] == sb.LIVE_CONFIG_ID
    assert config["live_config_version"] == sb.LIVE_CONFIG_VERSION
    assert config["execution_mode"] == "controlled_live"
    boundary = config["offline_fixture_boundary"]
    assert boundary["allows_live_generation"] is False
    assert boundary["allows_real_critic_audit"] is False
    assert boundary["allows_network"] is False
    assert boundary["mock_audit_is_valid_live_evidence"] is False
    assert config["live_authorisation"]["external_writes"] == 0
    assert config["live_authorisation"]["additional_cap_usd"] == 5.0
    assert config["live_authorisation"]["overall_remaining_usd"] == 10.240603
    assert config["models"]["legal"]["model"] == "claude-opus-5-5"
    assert config["models"]["critic"]["model"] == "gpt-6.1-terra"
    assert config["models"]["critic"]["provider"] == "openai"
    assert config["run"]["run_id"] == sb.LIVE_RUN_ID
    assert config["run"]["run_id"] != sb.RUN_ID
    assert config["run"]["private_run_store"] is True
    assert config["allowance"]["full_generations"] == 1
    assert config["allowance"]["second_full_regeneration_allowed"] is False
    assert "sow-revision-2-candidate.json" in config["excluded_from_generator_and_critic"]
    assert config["dry_run_tool_plan"]["planned_calls"] == 19
    assert (
        sb.validate_live_config(
            config,
            blueprint_fixture=scenario["blueprint"],
            commercial=scenario["commercial"],
            test_plan=scenario["test_plan"],
            semantic_matrix=scenario["semantic_support"],
        )
        == []
    )
