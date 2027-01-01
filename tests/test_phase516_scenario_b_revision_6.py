"""Phase 5.16A/B Scenario B tests: B13-B18, Revision 6, new checks and prepared severity rule."""

from __future__ import annotations

import copy
import hashlib
import json
import sqlite3
from pathlib import Path

import pytest

from sowsprint.models import (
    LEGACY_SEVERITY_RULES_VERSION,
    PREPARED_SEVERITY_RULES_VERSION,
    SEVERITY_RULES_VERSION,
    CriticFinding,
    FindingCategory,
    Severity,
    calibrate_severity_decision,
)
from sowsprint.review import scenario_b as sb
from sowsprint.review import scenario_b_live as sbl
from sowsprint.review import scenario_b_rules as rules
from sowsprint.review import scenario_b_upgrade as upgrade

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
ARCHIVE = DOCS / "scenario-b" / "archive"
CLARIFICATION_DB = ROOT / "data" / "scenario_b_live" / "clarifications.db"
CANDIDATE = DOCS / "phase5.16b-revision-6-candidate.json"
CHECKS = DOCS / "phase5.16b-deterministic-checks.json"
OWNER = DOCS / "phase5.17a-owner-decisions.json"
CLOSURES = DOCS / "phase5.16a-clarification-closures.json"
REGRESSION = DOCS / "phase5.16b-historical-repro-checks.json"
SEVERITY = DOCS / "phase5.16b-severity-rule-change.json"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _inputs() -> dict:
    """Revision 6 historical context: the archived 5.16A-1/v1.2.0 inputs."""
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
    return inputs


def _rev6() -> dict:
    return _read(CANDIDATE)["document"]


def _rev5() -> dict:
    return upgrade.load_saved_revision_document(revision_number=5)["document"]


def _clause(document: dict, number: str) -> str:
    return next(
        str(item.get("body") or "")
        for item in document.get("clauses") or []
        if str(item.get("number")) == number
    )


def _checks(document: dict, *, with_surfaces: bool = False) -> dict:
    inputs = _inputs()
    plan_text = json.dumps(inputs["test_plan"], ensure_ascii=False, sort_keys=True)
    return rules.advanced_deterministic_checks_516(
        document,
        inputs["commercial"],
        blueprint_fixture=inputs["blueprint_fixture"],
        manifest=inputs["manifest"],
        evidence_text=sbl.build_evidence(inputs)[0],
        pdf_text=sbl._live_pdf_text(document) if with_surfaces else None,
        word_text=sbl.word_surface_text(document) if with_surfaces else None,
        plan_text=plan_text,
    )


def test_b13_b18_owner_decisions_are_versioned_and_preserve_history() -> None:
    commercial = sb.load_scenario_b()["commercial"]
    blueprint = sb.load_scenario_b()["blueprint"]
    owner = _read(OWNER)
    archived = _read(ARCHIVE / "commercial-terms-v5.16A-1.json")
    old_blueprint = _read(ARCHIVE / "technical-blueprint-v1.2.0.json")
    assert commercial["commercial_record_version"] == "5.18A-1"
    assert commercial["previous_commercial_record_version"] == "5.17A-1"
    assert archived["commercial_record_version"] == "5.16A-1"
    assert blueprint["version"] == "1.4.0"
    assert old_blueprint["version"] == "1.2.0"
    assert owner["record_version"] == "5.17A-1"
    assert owner["decision_ids"] == ["B19", "B20", "B21", "B22", "B23", "B24", "B25"]
    assert owner["prior_history"]["previous_decisions"] == [
        "B7", "B8", "B9", "B10", "B11", "B12", "B13", "B14", "B15", "B16", "B17", "B18"
    ]
    assert owner["prior_history"]["all_previous_decisions_remain_valid"] is True
    assert owner["prior_history"]["historical_revisions_1_to_6_preserved"] is True
    assert any(
        item.get("version") == "1.2.0"
        and item.get("sha256") == old_blueprint["sha256"]
        for item in blueprint["change_history"]
    )
    assert rules.validate_commercial_record(commercial, require_current=True) == []
    assert rules.validate_commercial_text_fields(commercial) == []


def test_both_revision_5_clarifications_are_closed_with_history() -> None:
    closures = _read(CLOSURES)
    assert closures["open_before"] == 2
    assert closures["open_after"] == 0
    assert closures["closed_request_ids"] == [
        "clar-3de6027021e7a282",
        "clar-11d9a3a2664814fe",
    ]
    assert all(item["status_after"] == "answered" for item in closures["mappings"])
    assert all(item["history_preserved"]["question_unchanged"] for item in closures["mappings"])
    assert all(item["history_preserved"]["created_at_unchanged"] for item in closures["mappings"])
    uri = CLARIFICATION_DB.resolve().as_uri() + "?mode=ro&immutable=1"
    with sqlite3.connect(uri, uri=True) as connection:
        rows = {
            str(row[0]): (str(row[1]), int(row[2] or 0))
            for row in connection.execute(
                "SELECT request_id, status, source_revision FROM clarification_requests "
                "WHERE run_id = ?",
                (sb.LIVE_RUN_ID,),
            )
        }
    assert rows["clar-3de6027021e7a282"] == ("answered", 6)
    assert rows["clar-11d9a3a2664814fe"] == ("answered", 6)
    assert rows["clar-27044a5c96ee520f"][0] == "answered"
    assert rows["clar-973239f3b694b20c"][0] == "answered"


def test_revision_6_builds_deterministically_from_saved_revision_5() -> None:
    artifact = _read(CANDIDATE)
    rebuilt = upgrade.build_scenario_b_revision_6_candidate(
        _rev5(), live_inputs=_inputs(), generated_at=None
    )
    assert rebuilt["document_sha256"] == artifact["document_sha256"]
    assert set(rebuilt["expected_changed_clauses"]) == {
        "2",
        "3",
        "4",
        "5",
        "7",
        "10",
        "15",
    }
    assert set(rebuilt["expected_changed_fields"]) == {
        "acceptance_process",
        "assumptions_and_dependencies",
        "blueprint_sha256",
        "blueprint_version",
        "change_control",
        "compliance_notes",
        "data_protection",
        "executive_summary",
        "payment_schedule",
        "schedule_basis",
        "schedules",
        "termination",
    }
    assert rebuilt["change_summary"]["material_regression"] is False
    assert artifact["parent_revision"] == 5
    assert artifact["revision_number"] == 6
    assert artifact["document_revision_field"] == 5


def test_revision_5_findings_are_deterministically_resolved() -> None:
    checks = _read(CHECKS)
    resolution = checks["revision_5_findings_resolved"]
    assert resolution["all_resolved"] is True
    assert resolution["checks"]["5; Schedule 1, SOWB-13"]["resolved"] is True
    assert resolution["checks"]["2"]["resolved"] is True
    assert resolution["checks"]["3; schedule_basis"]["resolved"] is True
    assert resolution["checks"]["5"]["resolved"] is True
    assert resolution["checks"]["4; 15"]["resolved"] is True
    assert checks["phase516_checks"]["ok"] is True
    assert checks["deterministic_findings_count"] == 0


def test_phase_5_16_checks_reproduce_revision_5_defects_and_pass_revision_6() -> None:
    historical = _checks(_rev5())
    current = _checks(_rev6())
    assert all(not check["ok"] for check in historical["checks"].values())
    assert all(check["ok"] for check in current["checks"].values())
    regression = _read(REGRESSION)
    assert regression["all_reproduced"] is True
    for name, item in regression["checks"].items():
        assert item["findings_on_revision_5"] > 0, name
        assert item["findings_on_revision_6"] == 0, name


def test_b13_individual_story_acceptance_procedure_and_limits() -> None:
    clause5 = _clause(_rev6(), "5")
    for text in (
        "5.1A Individual story acceptance for SOWB-13 prerequisites",
        "SOWB-10, SOWB-11 and SOWB-12 are individually accepted",
        "five (5) Business Days",
        "ten (10) Business Days",
        "new five (5) Business-Day review period",
        "two (2) additional Business Days",
        "authorised Customer representative",
        "solely for the purpose of satisfying the SOWB-13 prerequisite",
        "not M4 acceptance, Final Acceptance or authorisation of P5 or P6",
        "does not create financial confirmation of story points",
        "pro-rata calculation on early termination counts only story points accepted by the "
        "Customer in writing",
        "SOWB-13 is accepted together with M4 and needs no separate preliminary acceptance",
        "For SOWB-1 to SOWB-9",
        "audit trail with the story ID and a timestamp",
    ):
        assert text in clause5
    assert "accepted story points" not in clause5
    assert rules.revision_5_finding_resolution(
        _rev6(), _inputs()["commercial"], _inputs()["blueprint_fixture"]
    )["all_resolved"] is True


def test_b14_exact_third_party_wording_is_synchronised() -> None:
    statement = rules.B14_THIRD_PARTY_COST_STATEMENT
    document = _rev6()
    commercial = _inputs()["commercial"]
    schedule2 = next(
        item for item in document["schedules"] if str(item.get("schedule")) == "2"
    )
    assert statement in _clause(document, "4")
    assert statement in _clause(document, "15")
    assert statement in json.dumps(schedule2, ensure_ascii=False)
    assert commercial["pro_rata"]["third_party_costs"] == statement
    assert commercial["third_party_costs"]["statement"] == statement
    assert commercial["third_party_costs"]["no_double_recovery"] is True
    assert statement in sbl.build_evidence(_inputs())[0]
    assert statement in sbl._live_pdf_text(document)
    assert "non-cancellable" not in json.dumps(document).lower()


def test_b15_all_active_blueprint_references_use_one_current_version() -> None:
    inputs = _inputs()
    version = inputs["blueprint_fixture"]["version"]
    document = _rev6()
    assert version == "1.2.0"
    assert f"SOWB-BLUEPRINT-001 version {version}" in _clause(document, "2")
    plan_text = json.dumps(inputs["test_plan"], ensure_ascii=False, sort_keys=True)
    assert "SOWB-BLUEPRINT-001 v1.2.0" in plan_text
    assert "SOWB-BLUEPRINT-001 v1.1.0" not in plan_text
    assert "SOWB-BLUEPRINT-001 version 1.2.0" in sbl.word_surface_text(document)
    assert "SOWB-BLUEPRINT-001 version 1.2.0" in sbl._live_pdf_text(document)
    assert _read(ARCHIVE / "technical-blueprint-v1.1.0.json")["version"] == "1.1.0"


def test_b16_calendar_computation_covers_all_acceptance_outcomes() -> None:
    commercial = _inputs()["commercial"]
    timely = rules.compute_delivery_calendar_schedule(commercial)
    no_response = rules.compute_delivery_calendar_schedule(
        commercial, {"M1": {"outcome": "no_response"}}
    )
    early = rules.compute_delivery_calendar_schedule(
        commercial, {"M1": {"outcome": "early", "acceptance_business_days": 2}}
    )
    rejection = rules.compute_delivery_calendar_schedule(
        commercial,
        {
            "M2": {
                "outcome": "rejection",
                "fix_business_days": 10,
                "re_review_business_days": 10,
            }
        },
    )
    resubmission = rules.compute_delivery_calendar_schedule(
        commercial,
        {
            "M3": {
                "outcome": "rejection",
                "fix_business_days": 10,
                "re_review_business_days": 10,
                "resubmission_outcome": "early",
                "early_acceptance_business_days": 3,
            }
        },
    )
    assert timely["total_work_business_days"] == 80
    assert timely["total_review_business_days"] == 40
    assert timely["elapsed_calendar_days"] == 172
    assert no_response["milestones"][0]["acceptance_date"] == timely["milestones"][0][
        "acceptance_date"
    ]
    assert no_response["milestones"][0]["deemed_acceptance"] is True
    assert early["elapsed_calendar_days"] < timely["elapsed_calendar_days"]
    assert rejection["elapsed_calendar_days"] > timely["elapsed_calendar_days"]
    assert rejection["total_review_business_days"] == 60
    assert resubmission["elapsed_calendar_days"] > timely["elapsed_calendar_days"]
    assert resubmission["elapsed_calendar_days"] < rejection["elapsed_calendar_days"]
    for result in (timely, no_response, early, rejection, resubmission):
        assert [item["work_week_start"] for item in result["milestones"]] == [1, 4, 8, 13]
        assert [item["work_week_end"] for item in result["milestones"]] == [3, 7, 12, 16]
        assert result["review_periods_included"] is True
        assert result["parallel_activities_double_counted"] is False


def test_b17_final_acceptance_review_starts_on_later_event() -> None:
    clause5 = _clause(_rev6(), "5")
    assert rules.B17_FINAL_ACCEPTANCE_REVIEW_STATEMENT in clause5
    assert "5.5A Final deemed acceptance" in clause5
    assert "A Final Acceptance Pack delivered before M4 acceptance remains valid if current and " in clause5
    assert "The correction and re-review rules in Clause 5.4 apply" in clause5
    assert "Final Acceptance is the sole trigger for the 30-calendar-day Hypercare period" in clause5
    commercial = _inputs()["commercial"]
    assert commercial["final_acceptance_review"]["exact_wording"] == (
        rules.B17_FINAL_ACCEPTANCE_REVIEW_STATEMENT
    )


def test_b18_retention_simulation_breaks_the_circularity() -> None:
    clause10 = _clause(_rev6(), "10")
    assert "10.3A Retention-period simulation" in clause10
    for text in (
        "isolated time simulation",
        "retention-period expiry",
        "mandatory deletion",
        "temporary archiving",
        "deletion-event logging",
        "must not change actual retention periods",
        "delete working data",
        "create Final Acceptance",
        "90 calendar days after Final Acceptance",
        "30 calendar days after early termination",
        "Final deletion is mandatory",
    ):
        assert text in clause10
    s1 = next(item for item in _rev6()["schedules"] if str(item.get("schedule")) == "1")
    m4 = next(m for m in s1["milestones"] if m["id"] == "M4")
    stories = [star for epic in m4["epics"] for star in epic["stories"]]
    sowb10 = next(star for star in stories if star["title"].startswith("SOWB-10"))
    assert any(
        "isolated time simulation" in criterion
        and "must not change actual retention periods" in criterion
        for criterion in sowb10["acceptance_criteria"]
    )
    assert _checks(_rev6())["checks"]["acceptance_dependency_circularity"]["ok"] is True


def test_prepared_high_to_medium_rule_is_active_for_audits() -> None:
    assert SEVERITY_RULES_VERSION == "5.16B-1"
    assert PREPARED_SEVERITY_RULES_VERSION == "5.16B-1"
    positive = CriticFinding(
        category=FindingCategory.AMBIGUITY,
        severity=Severity.HIGH,
        location="5",
        description=(
            "Clause 5 requires SOWB-10 to be accepted but provides no timed procedure, so the "
            "Customer can withhold acceptance and block payment P5 and Final Acceptance."
        ),
        remediation="add the procedure",
    )
    default = calibrate_severity_decision(
        copy.deepcopy(positive), rules_version=LEGACY_SEVERITY_RULES_VERSION
    )
    prepared = calibrate_severity_decision(
        copy.deepcopy(positive), rules_version=PREPARED_SEVERITY_RULES_VERSION
    )
    assert default.after == Severity.MEDIUM
    assert prepared.after == Severity.HIGH
    assert prepared.rule_id == "acceptance_payment_blocking_contradiction"
    negative = CriticFinding(
        category=FindingCategory.AMBIGUITY,
        severity=Severity.HIGH,
        location="12",
        description="The term 'timely' is stylistically ambiguous in Clause 12.",
        remediation="define timely",
    )
    assert calibrate_severity_decision(
        copy.deepcopy(negative), rules_version=PREPARED_SEVERITY_RULES_VERSION
    ).after == Severity.MEDIUM
    artifact = _read(SEVERITY)
    assert artifact["activated_for_phase_5_16c_audits"] is False
    assert artifact["tests"]["positive_rule_keeps_high"] is True
    assert artifact["tests"]["negative_examples_stay_advisory"] is True
    assert artifact["tests"]["default_rule_still_downgrades_positive_examples"] is True


# --------------------------------------------------------------------------------------
# Phase 5.16C — three independent audits of one frozen Revision 6
# --------------------------------------------------------------------------------------

ROOT2 = Path(__file__).resolve().parents[1]
AUDIT_REPORT_516 = ROOT2 / "docs" / "fin-509" / "phase5.16-audit-report.json"
LIVE_516 = ROOT2 / "docs" / "fin-509" / "phase5.16-live-result.json"
BUDGET_516 = ROOT2 / "docs" / "fin-509" / "phase5.16-budget.json"
COMPARISON_516 = ROOT2 / "docs" / "fin-509" / "phase5.16c-audit-comparison.json"
INTEGRITY_516 = ROOT2 / "docs" / "fin-509" / "phase5.16-integrity-verification.json"
AUDIT_ROOT_516 = ROOT2 / "data" / "scenario_b_live" / "audit-trail"


def test_three_audits_are_independent_archives_of_one_frozen_revision() -> None:
    from sowsprint.review import scenario_b_audit_trail as trail

    report = _read(AUDIT_REPORT_516)
    audits = report["audits"]
    assert len(audits) == 3
    assert [item["audit_ordinal"] for item in audits] == [1, 2, 3]
    assert [item["audit_role"] for item in audits] == [
        "primary",
        "diagnostic",
        "diagnostic",
    ]
    assert len({item["audit_id"] for item in audits}) == 1
    records = {
        record["audit_entry_id"]: record
        for record in trail.list_audit_records(AUDIT_ROOT_516)
    }
    assert "0009-freeze-audit-14a898e3385500ea" in records
    assert "0010-audit-14a898e3385500ea" in records
    assert "0011-freeze-audit-14a898e3385500ea" in records
    assert "0012-audit-14a898e3385500ea" in records
    assert "0013-freeze-audit-14a898e3385500ea" in records
    assert "0014-audit-14a898e3385500ea" in records
    # Scope to explicit entry ids rather than assuming this Revision 6 group is the
    # latest: the Phase 5.17D entries 0015-0020, the Phase 5.19 Revision 8 entries
    # 0021-0026, and the Phase 5.20B Revision 9 entries 0027-0028 are preserved after it.
    assert {
        "0015-freeze-audit-0f797511301e994b",
        "0016-audit-0f797511301e994b",
        "0017-freeze-audit-0f797511301e994b",
        "0018-audit-0f797511301e994b",
        "0019-freeze-audit-0f797511301e994b",
        "0020-audit-0f797511301e994b",
    } <= set(records)
    assert {
        "0021-freeze-audit-f2d51a2ab527fc2d",
        "0022-audit-f2d51a2ab527fc2d",
        "0023-freeze-audit-f2d51a2ab527fc2d",
        "0024-audit-f2d51a2ab527fc2d",
        "0025-freeze-audit-f2d51a2ab527fc2d",
        "0026-audit-f2d51a2ab527fc2d",
    } <= set(records)
    assert {
        "0027-freeze-audit-354afa7fe7b5483d",
        "0028-audit-354afa7fe7b5483d",
    } <= set(records)
    assert {
        "0029-freeze-audit-354afa7fe7b5483d",
        "0030-audit-354afa7fe7b5483d",
        "0031-freeze-audit-354afa7fe7b5483d",
        "0032-audit-354afa7fe7b5483d",
        "0033-freeze-audit-354afa7fe7b5483d",
        "0034-audit-354afa7fe7b5483d",
    } <= set(records)
    assert len(records) == 34
    request_hashes = set()
    document_hashes = set()
    for entry in (
        "0009-freeze-audit-14a898e3385500ea",
        "0010-audit-14a898e3385500ea",
        "0011-freeze-audit-14a898e3385500ea",
        "0012-audit-14a898e3385500ea",
        "0013-freeze-audit-14a898e3385500ea",
        "0014-audit-14a898e3385500ea",
    ):
        directory = Path(records[entry]["directory"])
        request_hashes.add(
            hashlib.sha256((directory / "critic-request.json").read_bytes()).hexdigest()
        )
        document_hashes.add(
            hashlib.sha256((directory / "input-document.json").read_bytes()).hexdigest()
        )
        identifiers = records[entry].get("identifiers") or {}
        assert identifiers.get("revision") == 6
        assert identifiers.get("audit_role") in {"primary", "diagnostic"}
    assert len(request_hashes) == 1
    assert len(document_hashes) == 1
    for audit in audits:
        directory = Path(records[audit["audit_entry_id"]]["directory"])
        assert (directory / "raw-response.txt").is_file()
        assert (directory / "calibration.json").is_file()
        assert (directory / "deterministic-checks.json").is_file()
        assert (directory / "final-verdict.json").is_file()
        assert (directory / "provenance.json").is_file()


def test_primary_failed_document_quality_and_revision_6_is_rejected(
    read_only_run_store,
) -> None:
    report = _read(AUDIT_REPORT_516)
    primary = report["audits"][0]
    diagnostic_2 = report["audits"][1]
    diagnostic_3 = report["audits"][2]
    assert report["primary_ok"] is False
    assert report["outcome"] == "rejected"
    assert report["revision_status"] == "rejected"
    assert primary["audit_execution_status"] == "PASS"
    assert primary["document_quality_status"] == "FAIL"
    assert primary["candidate_acceptance_status"] == "ACCEPTED"
    assert primary["human_approval_status"] == "NOT_REQUESTED"
    assert primary["publication_eligibility"] == "NOT_ELIGIBLE"
    assert len(primary["findings"]) == 5
    assert primary["blocking_findings_count"] == 0
    assert len(diagnostic_2["findings"]) == 4
    assert len(diagnostic_3["findings"]) == 3
    assert diagnostic_2["document_quality_status"] == "FAIL"
    assert diagnostic_3["document_quality_status"] == "FAIL"
    store = read_only_run_store(ROOT2 / "data" / "scenario_b_live" / "runs.db")
    revision = store.get_revision(sb.LIVE_RUN_ID, 6)
    assert revision is not None
    assert revision.status == "rejected"
    assert revision.parent_number == 5
    assert revision.audit_id == "audit-14a898e3385500ea"
    assert revision.audit_report["document_quality_status"] == "FAIL"
    assert revision.audit_report["candidate_acceptance_status"] == "ACCEPTED"
    run = store.get_run(sb.LIVE_RUN_ID)
    assert run is not None
    assert run.status == "failed"
    # Phase 5.20B advanced the run to Revision 9; the Revision 6 row above is unchanged.
    assert run.current_version == 9
    # The historical Phase 5.16 failure still records the document-quality rejection;
    # the run row's current halt_reason now belongs to Attempt 02 on Revision 9.
    assert "document quality FAIL" in _read(LIVE_516)["failure"]
    assert "Attempt 02 did not satisfy" in run.halt_reason


def test_phase_5_16c_budget_three_calls_and_remaining_budget_are_recorded() -> None:
    ledger = _read(ROOT2 / "docs" / "fin-509" / "phase5.12b-budget.json")
    summary = _read(BUDGET_516)
    live = _read(LIVE_516)
    attempts = ledger["attempts"]
    assert len(attempts) == 18
    assert attempts[14]["phase"] == "5.20B"
    assert attempts[14]["spent_usd"] == 0.0
    assert attempts[14]["result_summary"]["audit_execution_status"] == "ERROR"
    assert all(
        item.get("attempt_authorization_id")
        == "SCENARIO-B-PHASE520B-REV9A1-ATTEMPT-02"
        for item in attempts[15:]
    )
    phase516_attempts = [item for item in attempts if item.get("phase") == "5.16C"]
    assert len(phase516_attempts) == 3
    assert [item["audit_ordinal"] for item in phase516_attempts] == [1, 2, 3]
    assert [item["audit_role"] for item in phase516_attempts] == [
        "primary",
        "diagnostic",
        "diagnostic",
    ]
    costs = [item["spent_usd"] for item in phase516_attempts]
    assert costs == pytest.approx([0.054531, 0.015395, 0.013885])
    # Current overarching ledger totals include the Phase 5.19 Revision 8 audits, the
    # zero-spend 5.20B Attempt 01 stop, and Attempt 02's three paid audits; the Phase
    # 5.16C per-attempt costs above and summary artifact below stay historical.
    assert ledger["spent_usd"] == pytest.approx(1.516933)
    assert ledger["remaining_usd"] == pytest.approx(3.483067)
    assert ledger["total_approved_spent_usd"] == pytest.approx(15.27633)
    assert ledger["total_approved_remaining_usd"] == pytest.approx(8.72367)
    assert summary["critic_calls"] == 3
    assert summary["critic_cost_usd"] == pytest.approx(0.083811)
    assert summary["phase516_spent_this_phase_usd"] == pytest.approx(0.083811)
    assert summary["phase516_remaining_after_usd"] == pytest.approx(2.916189)
    assert summary["total_approved_remaining_usd"] == pytest.approx(8.982231)
    assert summary["legal_cost_usd"] == 0.0
    assert summary["targeted_repair_cost_usd"] == 0.0
    assert summary["embedding_cost_usd"] == 0.0
    assert live["final_success"] is False
    assert live["revision_status"] == "rejected"
    assert live["revision_5_findings_resolved"]["all_resolved"] is True


def test_new_open_clarifications_are_reported_not_answered() -> None:
    integrity = _read(INTEGRITY_516)
    live = _read(LIVE_516)
    expected = {
        "clar-3d31703c9521380e",
        "clar-63f6172e067c6d6c",
        "clar-6a1572c91b7aaf34",
        "clar-92b960e9c5231cf6",
        "clar-c0c9f3c13af1f6dc",
    }
    assert set(integrity["clarifications"]["open_after_audits"]) == expected
    assert set(live["open_clarifications_after_audit"]) == expected
    assert integrity["clarifications"]["new_open_after_audits"] == sorted(expected)


def test_historical_revisions_and_prior_audit_entries_are_unchanged() -> None:
    integrity = _read(INTEGRITY_516)
    assert integrity["historical_invariants"]["ok"] is True
    assert integrity["scenario_a_unchanged"] is True
    assert integrity["historical_revisions_1_to_5_unchanged"] is True
    assert integrity["prior_audit_entries_0001_to_0008_unchanged"] is True
    assert integrity["budget_consistent"] is True
    assert integrity["audit_trail"]["records"] == 14
    assert integrity["audit_trail"]["ok"] is True
    assert integrity["scenario_b_revisions"]["6"]["status"] == "rejected"


def test_three_audit_comparison_and_pairwise_jaccard() -> None:
    comparison = _read(COMPARISON_516)
    assert comparison["frozen_revision"] == 6
    assert comparison["common_issues_all_three"] == [
        "p6_review_timing",
        "revision_traceability",
    ]
    assert comparison["unique_issues"] == {
        "1": ["business_day_definition", "invoice_cap_reconciliation"],
        "2": ["acceptance_pack_statement"],
        "3": ["gdpr_principles_evidence"],
    }
    assert comparison["pairwise_jaccard_normalised_issue_sets"] == {
        "1-2": 0.5,
        "1-3": 0.333333,
        "2-3": 0.4,
    }
    assert comparison["contradictory_conclusions"] is False
    assert all(item["severity_agrees"] for item in comparison["severity_agreement"])
    assert any(not item["category_agrees"] for item in comparison["severity_agreement"])
    assert comparison["per_audit"]["1"]["document_quality_status"] == "FAIL"
    assert comparison["per_audit"]["2"]["document_quality_status"] == "FAIL"
    assert comparison["per_audit"]["3"]["document_quality_status"] == "FAIL"
    assert comparison["primary_outcome"]["primary_ok"] is False
    assert comparison["previous_defect_origin"]["p6_review_timing"]["classification"] == (
        "introduced_by_revision_6"
    )
