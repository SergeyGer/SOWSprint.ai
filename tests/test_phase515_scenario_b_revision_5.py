"""Phase 5.15A/B/D Scenario B tests: B10-B12, Revision 5, classification and checks."""

from __future__ import annotations

import copy
import hashlib
import json
import sqlite3
from pathlib import Path

import pytest

from sowsprint.models import SEVERITY_RULES_VERSION
from sowsprint.review import scenario_b as sb
from sowsprint.review import scenario_b_audit_trail as trail
from sowsprint.review import scenario_b_live as sbl
from sowsprint.review import scenario_b_rules as rules
from sowsprint.review import scenario_b_upgrade as upgrade
from sowsprint.review.acceptance import (
    FINDING_ORIGIN_STATUSES,
    INTRODUCED_REGRESSION,
    NEWLY_DETECTED_EXISTING,
    PERSISTING,
    RESOLVED,
    UNCERTAIN,
    classify_finding_origin,
    finding_key,
)

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
ARCHIVE = DOCS / "scenario-b" / "archive"
AUDIT_ROOT = ROOT / "data" / "scenario_b_live" / "audit-trail"
RUNS_DB = ROOT / "data" / "scenario_b_live" / "runs.db"
CLARIFICATION_DB = ROOT / "data" / "scenario_b_live" / "clarifications.db"
CANDIDATE = DOCS / "phase5.15b-revision-5-candidate.json"
CHECKS = DOCS / "phase5.15b-deterministic-checks.json"
CLASSIFICATION = DOCS / "phase5.15b-rev4-finding-classification.json"
POST_CLASSIFICATION = DOCS / "phase5.15d-finding-classification.json"
OWNER_DECISIONS = DOCS / "phase5.15a-owner-decisions.json"
CLOSURES = DOCS / "phase5.15a-clarification-closures.json"
SNAPSHOT = DOCS / "phase5.15a-pre-change-snapshot.json"
PHASE514_BASELINE = DOCS / "phase5.14-protected-baseline.json"
POST_CLEANUP = DOCS / "phase5.16e-post-cleanup-verification.json"
SEVERITY_ANALYSIS = DOCS / "phase5.15b-severity-downgrade-analysis.md"
LIVE_RESULT = DOCS / "phase5.15-live-result.json"
AUDIT_REPORT = DOCS / "phase5.15-audit-report.json"
COMPARISON = DOCS / "phase5.15-revision-comparison.json"
INTEGRITY = DOCS / "phase5.15-integrity-verification.json"
BUDGET_SUMMARY = DOCS / "phase5.15-budget.json"
BUDGET_LEDGER = DOCS / "phase5.12b-budget.json"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)


def _row_sha(row: dict) -> str:
    return hashlib.sha256(_canonical(row).encode("utf-8")).hexdigest()


def _inputs() -> dict:
    return sbl.load_live_inputs()


def _candidate() -> dict:
    return _read(CANDIDATE)["document"]


def _clause(document: dict, number: str) -> str:
    return next(
        str(clause.get("body") or "")
        for clause in document.get("clauses") or []
        if str(clause.get("number")) == number
    )


def test_b10_b11_b12_owner_decisions_are_versioned_and_preserve_prior_history() -> None:
    commercial = sb.load_scenario_b()["commercial"]
    blueprint = sb.load_scenario_b()["blueprint"]
    archive = _read(ARCHIVE / "commercial-terms-v5.15A-1.json")
    old_blueprint = _read(ARCHIVE / "technical-blueprint-v1.0.0.json")
    previous_blueprint = _read(ARCHIVE / "technical-blueprint-v1.1.0.json")
    assert commercial["commercial_record_version"] == "5.18A-1"
    assert commercial["previous_commercial_record_version"] == "5.17A-1"
    assert archive["commercial_record_version"] == "5.15A-1"
    assert archive["previous_commercial_record_version"] == "5.14B-1"
    assert blueprint["version"] == "1.4.0"
    assert old_blueprint["version"] == "1.0.0"
    assert previous_blueprint["version"] == "1.1.0"
    assert any(
        item.get("version") == "1.0.0" and item.get("sha256") == old_blueprint["sha256"]
        for item in blueprint["change_history"]
    )
    assert any(
        item.get("version") == "1.1.0" and item.get("sha256") == previous_blueprint["sha256"]
        for item in blueprint["change_history"]
    )
    owner = _read(OWNER_DECISIONS)
    assert owner["record_version"] == "5.15A-1"
    assert owner["decision_ids"] == ["B10", "B11", "B12"]
    assert owner["prior_history"]["all_previous_decisions_remain_valid"] is True
    assert rules.validate_commercial_record(commercial, require_current=True) == []
    assert rules.validate_commercial_text_fields(commercial) == []
    assert rules.B10_P1_TRIGGER_STATEMENT in commercial["payments"][0]["trigger"]
    assert rules.B11_FINAL_RECONCILIATION_STATEMENT in (
        commercial["termination_reconciliation"]["reconciliation"][
            "final_reconciliation_statement"
        ]
    )
    assert rules.B12_ACCEPTANCE_DEMONSTRATION_STATEMENT in (
        commercial["hypercare_acceptance_demonstration"]["statement"]
    )


def test_revision_5_synchronises_p1_trigger_clause_4_4_calendar_and_b11() -> None:
    document = _candidate()
    commercial = sb.load_scenario_b()["commercial"]
    assert rules.B10_P1_TRIGGER_STATEMENT in _clause(document, "4")
    assert rules.B10_P1_TRIGGER_STATEMENT in document["payment_schedule"][0]["trigger"]
    clause4 = _clause(document, "4")
    assert "P1 is earned only under Clause 4.2(a)" in clause4
    assert "a trigger references only M1, M2, M3 or M4" not in clause4
    clause15 = _clause(document, "15")
    assert rules.B11_FINAL_RECONCILIATION_STATEMENT in clause15
    assert "does not extend this refund period" in clause15
    assert "project calendar start" in document["schedule_basis"]
    assert "no separate offline demonstration is required" in document["schedule_basis"]
    assumptions = " ".join(document["assumptions_and_dependencies"])
    assert "project calendar starts" in assumptions
    assert "B10 to B12" in assumptions
    assert rules.B12_ACCEPTANCE_DEMONSTRATION_STATEMENT[1:] in _clause(document, "5")
    assert "does not start the Hypercare period" in _clause(document, "6")
    assert "does not start the Warranty period" in _clause(document, "8")
    schedule2 = next(
        item for item in document["schedules"] if str(item.get("schedule")) == "2"
    )
    assert rules.B10_P1_TRIGGER_STATEMENT in schedule2["p1_earning_statement"]
    assert rules.B11_FINAL_RECONCILIATION_STATEMENT in schedule2[
        "final_reconciliation_statement"
    ]
    assert commercial["payments"] and document["payment_schedule"]
    notes = " ".join(document["compliance_notes"])
    assert "ten (10) Business Days following the effective date" in notes
    assert "SOWB-13 is demonstrated by a controlled synthetic simulation" in notes


def test_blueprint_v1_1_0_changes_only_the_b12_objective_and_criterion() -> None:
    blueprint = _read(ARCHIVE / "technical-blueprint-v1.1.0.json")
    from sowsprint.review.scenario_b_fixtures import blueprint_digest

    assert blueprint_digest(blueprint) == blueprint["sha256"]
    assert blueprint["version"] == "1.1.0"
    old = _read(ARCHIVE / "technical-blueprint-v1.0.0.json")
    new_payload = blueprint["blueprint"]
    old_payload = old["blueprint"]
    assert new_payload["estimated_total_points"] == old_payload["estimated_total_points"] == 73
    assert new_payload["estimated_duration_weeks"] == old_payload["estimated_duration_weeks"] == 16
    assert len(new_payload["milestones"]) == len(old_payload["milestones"]) == 4
    stories = [
        story
        for milestone in new_payload["milestones"]
        for epic in milestone["epics"]
        for story in epic["stories"]
    ]
    assert len(stories) == 13
    assert sum(story["story_points"] for story in stories) == 73
    m4 = new_payload["milestones"][3]
    assert "without starting either period" in m4["objective"]
    assert "hypercare, and the acceptance pack" not in m4["objective"]
    sowb13 = next(
        story
        for milestone in new_payload["milestones"]
        for epic in milestone["epics"]
        for story in epic["stories"]
        if story["key"] == "SOWB-13"
    )
    criteria = " ".join(
        " ".join(criterion.values()) for criterion in sowb13["acceptance_criteria"]
    )
    assert "controlled synthetic simulation" in criteria
    assert "without starting actual Hypercare or Warranty" in criteria
    assert "Final Acceptance remains the sole start point" in criteria
    assert m4["objective"] != old_payload["milestones"][3]["objective"]


def test_revision_5_build_is_deterministic_and_resolves_all_three_rev4_findings() -> None:
    parent = upgrade.load_saved_revision_document(revision_number=4)["document"]
    bundle = upgrade.build_scenario_b_revision_5_candidate(parent)
    artifact = _read(CANDIDATE)
    assert bundle["document"] == artifact["document"]
    assert bundle["document_sha256"] == artifact["document_sha256"]
    assert artifact["revision_number"] == 5
    assert artifact["document_revision_field"] == 4
    assert artifact["parent"]["revision_number"] == 4
    assert artifact["parent"]["audit_entry_id"] == "0006-audit-462a27e9677a3d32"
    assert bundle["change_summary"]["changed_clause_numbers"] == sorted(
        upgrade.REVISION_5_CHANGED_CLAUSES
    )
    assert bundle["change_summary"]["changed_fields"] == sorted(
        upgrade.REVISION_5_CHANGED_FIELDS
    )
    assert bundle["change_summary"]["unexpected_changed_fields"] == []
    assert bundle["change_summary"]["unexpected_changed_clause_numbers"] == []
    assert bundle["change_summary"]["material_regression"] is False
    assert bundle["validation"]["ok"] is True
    assert bundle["validation"]["consistency"] == []
    assert bundle["validation"]["semantic"]["claims_verified"] == 38
    assert bundle["validation"]["semantic"]["claims"] == 38
    resolution = rules.revision_4_finding_resolution(
        bundle["document"],
        _inputs()["commercial"],
        _inputs()["blueprint_fixture"],
    )
    assert resolution["all_resolved"] is True
    for key in ("5; Schedule 1, SOWB-13", "4; payment_schedule.P1", "15"):
        assert resolution[key]["resolved"] is True
    checks = _read(CHECKS)
    assert checks["five_deterministic_checks"]["ok"] is True
    assert checks["deterministic_findings_count"] == 0


def test_historical_revision_3_and_4_rebuild_hashes_remain_unchanged() -> None:
    rev2 = upgrade.load_saved_revision_document(revision_number=2)["document"]
    rebuilt3 = upgrade.build_scenario_b_revision_3_candidate(
        rev2, generated_at="2026-12-25T16:30:00Z"
    )
    assert rebuilt3["document_sha256"] == (
        "f8e1bae4a21483f28a37bc4c334009ade60acf374ca37d4e6b4d230a677e35f7"
    )
    rev3 = upgrade.load_saved_revision_document(revision_number=3)["document"]
    rebuilt4 = upgrade.build_scenario_b_revision_4_candidate(rev3)
    assert rebuilt4["document_sha256"] == (
        "3e932e475801502b2db39a2c635538424476161f007529de8f1b1dcd4bdd94cc"
    )


def test_finding_origin_taxonomy_covers_the_five_requested_states() -> None:
    assert tuple(FINDING_ORIGIN_STATUSES) == (
        "Resolved",
        "Persisting",
        "Newly detected existing",
        "Introduced regression",
        "Uncertain",
    )
    same = {
        "location": "9",
        "description": "The fixed general liability cap is missing entirely.",
    }
    assert [
        item.status
        for item in classify_finding_origin(previous=[same], current=[same])
    ] == [PERSISTING]
    new_existing = {
        "location": "15",
        "description": "The final reconciliation statement has no Supplier deadline.",
    }
    assert [
        item.status
        for item in classify_finding_origin(
            previous=[],
            current=[new_existing],
            pre_existing={finding_key(new_existing): True},
        )
    ] == [NEWLY_DETECTED_EXISTING]
    introduced = {
        "location": "4",
        "description": "A brand-new offline-demonstration condition was introduced.",
    }
    assert [
        item.status
        for item in classify_finding_origin(
            previous=[],
            current=[introduced],
            pre_existing={finding_key(introduced): False},
        )
    ] == [INTRODUCED_REGRESSION]
    uncertain = {
        "location": "5",
        "description": "A new-looking ambiguity without verified origin evidence.",
    }
    assert [
        item.status
        for item in classify_finding_origin(previous=[], current=[uncertain])
    ] == [UNCERTAIN]
    old = {
        "location": "7",
        "description": "An old change-control ambiguity removed by the candidate.",
    }
    assert [
        item.status for item in classify_finding_origin(previous=[old], current=[])
    ] == [RESOLVED]


def test_offline_reclassification_of_revision_4_findings_without_rewriting_history() -> None:
    artifact = _read(CLASSIFICATION)
    assert artifact["historical_audit_modified"] is False
    assert artifact["historical_audit_sha256"] == _sha(
        DOCS / "phase5.14-audit-report.json"
    )
    assert artifact["summary"] == {"Newly detected existing": 3, "Resolved": 1}
    assert artifact["pre_existing_verification"]["all_pre_existing"] is True
    for item in artifact["classifications"]:
        if item["status"] == "Newly detected existing":
            assert item["location"] in {
                "5; Schedule 1, SOWB-13",
                "4; payment_schedule.P1",
                "15",
            }
            assert item["rationale"].startswith(
                "the audited wording already existed in the parent revision"
            )
        elif item["status"] == "Resolved":
            assert item["location"].startswith("intellectual_property")


@pytest.mark.parametrize(
    ("check_name", "mutate"),
    [
        (
            "dependency_circularity",
            lambda document: next(
                clause
                for clause in document["clauses"]
                if clause["number"] == "5"
            ).__setitem__(
                "body",
                next(
                    clause
                    for clause in document["clauses"]
                    if clause["number"] == "5"
                )["body"].replace(
                    "synthetic simulation", "synthetic rehearsal"
                ),
            ),
        ),
        (
            "payment_terms_consistency",
            lambda document: next(
                clause
                for clause in document["clauses"]
                if clause["number"] == "4"
            ).__setitem__(
                "body",
                next(
                    clause
                    for clause in document["clauses"]
                    if clause["number"] == "4"
                )["body"].replace(
                    "P1 — 10% (USD 48,000)", "P1 — 20% (USD 96,000)"
                ),
            ),
        ),
        (
            "financial_deadlines",
            lambda document: next(
                clause
                for clause in document["clauses"]
                if clause["number"] == "15"
            ).__setitem__(
                "body",
                next(
                    clause
                    for clause in document["clauses"]
                    if clause["number"] == "15"
                )["body"].replace(
                    rules.B11_FINAL_RECONCILIATION_STATEMENT, ""
                ),
            ),
        ),
        (
            "resolved_defect_recurrence",
            lambda document: document.__setitem__(
                "intellectual_property",
                "Foreground IP in synthetic deliverables is assigned on milestone payment.",
            ),
        ),
        (
            "cross_surface_consistency",
            lambda document: next(
                milestone
                for schedule in document["schedules"]
                if str(schedule.get("schedule")) == "1"
                for milestone in schedule["milestones"]
                if milestone["id"] == "M4"
            ).__setitem__(
                "objective",
                "Complete synthetic compliance fixtures, hardening, cutover, hypercare, and the acceptance package.",
            ),
        ),
    ],
)
def test_regression_negative_mutations_are_caught_by_the_five_checks(
    check_name: str, mutate
) -> None:
    document = copy.deepcopy(_candidate())
    mutate(document)
    inputs = _inputs()
    result = rules.advanced_deterministic_checks(
        document,
        inputs["commercial"],
        blueprint_fixture=inputs["blueprint_fixture"],
        manifest=inputs["manifest"],
    )
    assert result["checks"][check_name]["ok"] is False
    assert result["checks"][check_name]["findings"]
    assert result["ok"] is False


def test_clarifications_b10_and_b11_are_closed_with_history_preserved(
    read_only_clarification_store,
) -> None:
    closure = _read(CLOSURES)
    store = read_only_clarification_store(CLARIFICATION_DB)
    try:
        rows = {request.request_id: request for request in store.list_requests(sb.LIVE_RUN_ID)}
    finally:
        store.close()
    assert closure["open_before"] == 2
    assert closure["open_after"] == 0
    assert closure["closed_request_ids"] == [
        "clar-27044a5c96ee520f",
        "clar-973239f3b694b20c",
    ]
    mappings = {item["request_id"]: item for item in closure["mappings"]}
    assert mappings["clar-27044a5c96ee520f"]["matching_owner_decision"] == "B10"
    assert mappings["clar-973239f3b694b20c"]["matching_owner_decision"] == "B11"
    for item in closure["mappings"]:
        assert item["status_after"] == "answered"
        assert item["history_preserved"]["question_unchanged"] is True
        assert item["history_preserved"]["created_at_unchanged"] is True
        assert item["implementation_verification"]
    for request_id in ("clar-27044a5c96ee520f", "clar-973239f3b694b20c"):
        assert rows[request_id].status == "answered"
        assert rows[request_id].source_revision == 5
    snapshot = _read(SNAPSHOT)
    historical = snapshot["scenario_b_clarifications"]["historical_answered"]
    for request_id, expected in historical.items():
        row = rows[request_id]
        assert row.status == expected["status"]
        assert _row_sha(dict(row.__dict__)) == expected["sha256"]


def test_severity_downgrade_analysis_is_present_and_rules_unchanged() -> None:
    assert SEVERITY_RULES_VERSION == "5.16B-1"
    analysis = SEVERITY_ANALYSIS.read_text(encoding="utf-8")
    assert "not justified" in analysis.lower()
    assert "rules were not changed" in analysis.lower()
    assert "candidate acceptance" in analysis.lower()
    checks = _read(CHECKS)
    assert checks["severity_policy"]["changed"] is False


@pytest.mark.skipif(not Path("data/runs.db").exists(), reason="protected local runtime stores are not tracked in CI")
def test_historical_audit_store_clarification_and_budget_invariants() -> None:
    snapshot = _read(SNAPSHOT)
    records = {
        record["audit_entry_id"]: record for record in trail.list_audit_records(AUDIT_ROOT)
    }
    for entry_id, expected in snapshot["audit_trail_entries"].items():
        record = records[entry_id]
        directory = Path(record["directory"])
        for filename, digest in expected["files"].items():
            assert _sha(directory / filename) == digest, (entry_id, filename)
        assert _sha(Path(record["path"])) == expected["provenance_sha256"]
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
    for expected in snapshot["scenario_b_store"]["revisions"]:
        number = expected["number"]
        assert _row_sha(rows[number]) == expected["sha256"]
    budget = _read(DOCS / "phase5.12b-budget.json")
    attempts = budget["attempts"]
    assert hashlib.sha256(_canonical(attempts[:4]).encode("utf-8")).hexdigest() == (
        snapshot["budget_attempts_sha256"]
    )
    baseline = _read(PHASE514_BASELINE)
    post_cleanup = _read(POST_CLEANUP)
    assert post_cleanup["pass"] is True
    for relative in ("data/runs.db", "data/clarifications.db"):
        # Approved Phase 5.16E cleanup removed only test-only rows from these shared
        # stores; lock the approved post-cleanup file hashes rather than the superseded
        # pre-cleanup baseline hashes.
        assert _sha(ROOT / relative) == post_cleanup["current_main_file_sha256"][relative]
    for relative, expected in baseline["protected_files"].items():
        if relative.startswith("data/artifacts/run-0627ffc6a2ac"):
            assert _sha(ROOT / relative) == expected["sha256"], relative


def test_revision_5_audit_failed_and_is_persisted_rejected(
    read_only_run_store,
) -> None:
    result = _read(LIVE_RESULT)
    assert result["status"] == "rejected"
    assert result["final_success"] is False
    assert result["five_statuses"] == {
        "audit_execution_status": "PASS",
        "document_quality_status": "FAIL",
        "candidate_acceptance_status": "REJECTED",
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
    }
    assert result["quality_score"] == pytest.approx(0.50)
    assert result["raw_quality_score"] == pytest.approx(0.58)
    assert result["grounding_ratio"] == pytest.approx(1.0)
    assert result["hallucination_score"] == pytest.approx(0.0)
    assert len(result["findings"]) == 5
    assert result["blocking_findings_count"] == 1
    assert any(
        finding["severity"] == "high"
        and finding["location"] == "5; Schedule 1, SOWB-13"
        for finding in result["findings"]
    )
    acceptance = result["acceptance"]
    assert acceptance["accepted"] is False
    assert acceptance["candidate_acceptance_status"] == "REJECTED"
    assert acceptance["new_blockers"]
    assert acceptance["reason"] == "the candidate introduces new blocking findings"
    assert result["open_clarifications_after_audit"] == [
        "clar-11d9a3a2664814fe",
        "clar-3de6027021e7a282",
    ]
    assert result["revision_4_findings_resolved"]["all_resolved"] is True
    assert not (DOCS / "phase5.15-revision-5-accepted-working.pdf").exists()
    assert not (DOCS / "phase5.15-final-sow.pdf").exists()
    assert not (DOCS / "phase5.15-workspace").exists()
    store = read_only_run_store(RUNS_DB)
    rows = {number: store.get_revision(sb.LIVE_RUN_ID, number) for number in (1, 2, 3, 4, 5)}
    assert rows[5] is not None
    assert rows[5].status == "rejected"
    assert rows[5].parent_number == 4
    assert rows[5].parent_digest == rows[4].snapshot_hash
    assert rows[5].parent_audit_id == rows[4].audit_id == "audit-462a27e9677a3d32"
    run = store.get_run(sb.LIVE_RUN_ID)
    assert run is not None
    assert run.status == "failed"
    # Phase 5.20B advanced the run to Revision 9; the Revision 5 row above is unchanged.
    assert run.current_version == 9
    assert run.publication_mode == "dry_run"


def test_revision_5_audit_report_entry_0007_0008_and_prior_entries_are_preserved() -> None:
    report = _read(AUDIT_REPORT)
    assert report["audit_entry_id"] == "0008-audit-11faa7aab9b44f38"
    assert report["audit_id"] == "audit-11faa7aab9b44f38"
    assert report["revision_number"] == 5
    assert report["five_statuses"] == {
        "audit_execution_status": "PASS",
        "document_quality_status": "FAIL",
        "candidate_acceptance_status": "REJECTED",
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
    }
    assert report["cost"]["cost_usd"] == pytest.approx(0.051536)
    assert report["cost"]["prompt_tokens"] == 32971
    assert report["cost"]["completion_tokens"] == 3713
    records = {
        record["audit_entry_id"]: record for record in trail.list_audit_records(AUDIT_ROOT)
    }
    assert "0007-freeze-audit-11faa7aab9b44f38" in records
    assert "0008-audit-11faa7aab9b44f38" in records
    verification = trail.verify_audit_store(AUDIT_ROOT)
    assert verification["ok"] is True
    assert verification["records"] == 34
    # Entries 0001-0020 from Phases 5.12B-5.17D remain preserved in order within the
    # 34-record trail; Phase 5.19 appended the Revision 8 group 0021-0026, Phase 5.20B
    # Attempt 01 appended 0027-0028, and Attempt 02 appended 0029-0034.
    assert verification["audit_entry_ids"][:20] == [
        "0001-audit-18f09d8a59c1638e",
        "0002-audit-d08d8040e4a26621",
        "0003-freeze-audit-5180ab6de428e31b",
        "0004-audit-5180ab6de428e31b",
        "0005-freeze-audit-462a27e9677a3d32",
        "0006-audit-462a27e9677a3d32",
        "0007-freeze-audit-11faa7aab9b44f38",
        "0008-audit-11faa7aab9b44f38",
        "0009-freeze-audit-14a898e3385500ea",
        "0010-audit-14a898e3385500ea",
        "0011-freeze-audit-14a898e3385500ea",
        "0012-audit-14a898e3385500ea",
        "0013-freeze-audit-14a898e3385500ea",
        "0014-audit-14a898e3385500ea",
        "0015-freeze-audit-0f797511301e994b",
        "0016-audit-0f797511301e994b",
        "0017-freeze-audit-0f797511301e994b",
        "0018-audit-0f797511301e994b",
        "0019-freeze-audit-0f797511301e994b",
        "0020-audit-0f797511301e994b",
    ]
    assert verification["audit_entry_ids"][20:26] == [
        "0021-freeze-audit-f2d51a2ab527fc2d",
        "0022-audit-f2d51a2ab527fc2d",
        "0023-freeze-audit-f2d51a2ab527fc2d",
        "0024-audit-f2d51a2ab527fc2d",
        "0025-freeze-audit-f2d51a2ab527fc2d",
        "0026-audit-f2d51a2ab527fc2d",
    ]
    assert verification["audit_entry_ids"][26:] == [
        "0027-freeze-audit-354afa7fe7b5483d",
        "0028-audit-354afa7fe7b5483d",
        "0029-freeze-audit-354afa7fe7b5483d",
        "0030-audit-354afa7fe7b5483d",
        "0031-freeze-audit-354afa7fe7b5483d",
        "0032-audit-354afa7fe7b5483d",
        "0033-freeze-audit-354afa7fe7b5483d",
        "0034-audit-354afa7fe7b5483d",
    ]
    freeze = records["0007-freeze-audit-11faa7aab9b44f38"]
    audit = records["0008-audit-11faa7aab9b44f38"]
    frozen_request = _read(Path(freeze["directory"]) / "critic-request.json")
    actual_request = _read(Path(audit["directory"]) / "critic-request.json")
    assert frozen_request["messages"] == actual_request["messages"]
    assert (audit.get("provenance") or {}).get("critic_request_matches_freeze") is True
    # Freeze carries every required surface: document, PDF, Blueprint, evidence, rules,
    # commercial record, semantic matrix, owner decisions, closures and Critic request.
    assert {
        "input-document.json",
        "input-pdf.pdf",
        "blueprint.json",
        "technical-blueprint.json",
        "evidence-block.txt",
        "template-rules.json",
        "critic-request.json",
        "commercial-terms.json",
        "semantic-support-matrix.json",
        "owner-decisions.json",
        "clarification-closures.json",
        "deterministic-checks.json",
    } <= set(freeze["files"])


def test_phase_5_15_budget_and_single_call_are_recorded() -> None:
    ledger = _read(BUDGET_LEDGER)
    summary = _read(BUDGET_SUMMARY)
    result = _read(LIVE_RESULT)
    attempts = ledger["attempts"]
    assert len(attempts) == 18
    assert [item.get("phase") for item in attempts[5:]] == [
        "5.16C",
        "5.16C",
        "5.16C",
        "5.17D",
        "5.17D",
        "5.17D",
        "5.19",
        "5.19",
        "5.19",
        "5.20B",
        "5.20B",
        "5.20B",
        "5.20B",
    ]
    attempt = attempts[4]
    assert attempt["phase"] == "5.15D"
    assert len(attempt["calls"]) == 1
    call = attempt["calls"][0]
    assert call["success"] is True
    assert call["model"] == "gpt-6.1-terra"
    assert call["provider"] == "openai"
    assert call["prompt_tokens"] == 32971
    assert call["completion_tokens"] == 3713
    assert call["cost_usd"] == pytest.approx(0.051536)
    assert attempt["result_summary"]["fresh_audits_used"] == 1
    assert attempt["result_summary"]["legal_calls_used"] == 0
    assert attempt["result_summary"]["targeted_repairs_used"] == 0
    assert attempt["phase515_authorisation_cap_usd"] == 3.0
    assert attempt["phase515_remaining_after_usd"] == pytest.approx(2.948464)
    # Current overarching ledger totals include the Phase 5.19 Revision 8 audits, the
    # zero-spend Phase 5.20B Attempt 01 technical stop, and Attempt 02's three paid audits.
    assert ledger["spent_usd"] == pytest.approx(1.516933)
    assert ledger["remaining_usd"] == pytest.approx(3.483067)
    assert ledger["total_approved_spent_usd"] == pytest.approx(15.27633)
    assert ledger["total_approved_remaining_usd"] == pytest.approx(8.72367)
    assert [item.get("phase") for item in attempts[:4]] == [
        None,
        None,
        "5.13C",
        "5.14D",
    ]
    assert summary["phase"] == "5.15D"
    assert summary["critic_calls"] == 1
    assert summary["critic_cost_usd"] == pytest.approx(0.051536)
    assert summary["phase515_authorisation_cap_usd"] == 3.0
    assert summary["phase515_remaining_after_usd"] == pytest.approx(2.948464)
    assert summary["total_approved_remaining_usd"] == pytest.approx(9.066042)
    assert summary["legal_cost_usd"] == 0.0
    assert summary["targeted_repair_cost_usd"] == 0.0
    assert summary["embedding_cost_usd"] == 0.0
    assert result["calls"][0]["cost_usd"] == pytest.approx(0.051536)
    assert result["calls"][0]["prompt_tokens"] == 32971
    assert result["calls"][0]["completion_tokens"] == 3713


def test_post_audit_classification_comparison_and_integrity() -> None:
    classification = _read(POST_CLASSIFICATION)
    assert classification["summary"] == {
        "revision_4_resolved": 3,
        "revision_5_newly_detected_existing": 4,
        "revision_5_introduced_regression": 1,
        "revision_5_persisting": 0,
        "revision_5_uncertain": 0,
        "revision_5_total": 5,
    }
    statuses = {
        item["location"]: item["status"]
        for item in classification["revision_5_findings_classification"]
    }
    assert statuses["2"] == "Introduced regression"
    assert statuses["5; Schedule 1, SOWB-13"] == "Newly detected existing"
    assert statuses["3; schedule_basis"] == "Newly detected existing"
    assert statuses["5"] == "Newly detected existing"
    assert statuses["4; 15"] == "Newly detected existing"
    assert all(
        item["status"] == "Resolved"
        for item in classification["revision_4_findings_classification"]
    )
    comparison = _read(COMPARISON)
    assert comparison["current_version"] == 5
    assert comparison["run_status"] == "failed"
    assert comparison["working_revision"] is None
    rev5 = next(item for item in comparison["revisions"] if item["number"] == 5)
    assert rev5["status"] == "rejected"
    assert rev5["findings_count"] == 5
    assert rev5["blocking_findings_count"] == 1
    assert rev5["quality_score"] == pytest.approx(0.50)
    assert rev5["raw_quality_score"] == pytest.approx(0.58)
    integrity = _read(INTEGRITY)
    assert integrity["all_historical_invariants_ok"] is True
    assert integrity["current_open_clarifications"] == [
        "clar-11d9a3a2664814fe",
        "clar-3de6027021e7a282",
    ]
