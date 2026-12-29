"""Phase 5.17 Scenario B tests: B19-B25, Revision 7, seven checks and severity activation."""

from __future__ import annotations

import copy
import json
import sqlite3
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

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
FIXTURES = DOCS / "scenario-b"
ARCHIVE = FIXTURES / "archive"
CANDIDATE = DOCS / "phase5.17b-revision-7-candidate.json"
CHECKS = DOCS / "phase5.17b-deterministic-checks.json"
REGRESSION = DOCS / "phase5.17b-historical-repro-checks.json"
OWNER = DOCS / "phase5.17a-owner-decisions.json"
CLOSURES = DOCS / "phase5.17a-clarification-closures.json"
SEVERITY_RECALC = DOCS / "phase5.17b-severity-recalc.json"
CLARIFICATION_DB = ROOT / "data" / "scenario_b_live" / "clarifications.db"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _rev7() -> dict:
    return _read(CANDIDATE)["document"]


def _rev7_inputs() -> dict:
    """Historical Revision 7 context: the archived 5.17A-1/v1.3.0 inputs."""
    inputs = sbl.load_live_inputs()
    if (
        inputs["commercial"].get("commercial_record_version") == "5.17A-1"
        and inputs["blueprint_fixture"].get("version") == "1.3.0"
    ):
        return inputs
    base = ARCHIVE / "phase5.17A-1"
    blueprint_fixture = _read(ARCHIVE / "technical-blueprint-v1.3.0.json")
    inputs["root"] = base
    inputs["commercial"] = _read(ARCHIVE / "commercial-terms-v5.17A-1.json")
    inputs["blueprint_fixture"] = blueprint_fixture
    inputs["blueprint"] = blueprint_fixture["blueprint"]
    inputs["manifest"] = _read(ARCHIVE / "synthetic-evidence-sources-v5.17A-1.json")
    inputs["semantic_matrix"] = _read(ARCHIVE / "semantic-support-matrix-v5.17A-1.json")
    inputs["confirmations"] = _read(ARCHIVE / "synthetic-confirmations-v5.17A-1.json")
    inputs["config"] = _read(ARCHIVE / "controlled-live-config-v1.4.0.json")
    inputs["test_plan"] = _read(ARCHIVE / "jira-notion-test-plan-v5.17A-1.json")
    inputs["business_brief"] = _read(ARCHIVE / "business-brief-v5.17A-1.json")
    inputs["live_business_brief"] = sbl._live_business_brief(inputs["business_brief"])
    inputs["scope"] = inputs["live_business_brief"]["requirement_scope"]
    return inputs


def _clause(document: dict, number: str) -> str:
    return next(
        str(item.get("body") or "")
        for item in document.get("clauses") or []
        if str(item.get("number")) == number
    )


def test_b19_b25_commercial_record_and_blueprint_are_versioned_with_history() -> None:
    commercial = sb.load_scenario_b()["commercial"]
    blueprint = sb.load_scenario_b()["blueprint"]
    owner = _read(OWNER)
    assert commercial["commercial_record_version"] == "5.18A-1"
    assert commercial["previous_commercial_record_version"] == "5.17A-1"
    assert commercial["previous_commercial_record_file"] == (
        "archive/commercial-terms-v5.17A-1.json"
    )
    assert blueprint["version"] == "1.4.0"
    assert blueprint["previous_version"] == "1.3.0"
    archived_blueprint = _read(ARCHIVE / "technical-blueprint-v1.3.0.json")
    assert archived_blueprint["version"] == "1.3.0"
    assert archived_blueprint["sha256"] == "eb1d8f063d2ec1d92d6a524b2c2a89bb29cb003ba28a165c24f7d3e064089a47"
    assert any(
        item.get("version") == "1.3.0" and item.get("sha256") == archived_blueprint["sha256"]
        for item in blueprint["change_history"]
    )
    assert owner["record_version"] == "5.17A-1"
    assert owner["decision_ids"] == ["B19", "B20", "B21", "B22", "B23", "B24", "B25"]
    assert owner["prior_history"]["historical_revisions_1_to_6_preserved"] is True
    assert rules.validate_commercial_record(commercial, require_current=True) == []
    assert rules.validate_commercial_text_fields(commercial) == []
    assert commercial["owner_decisions"]["clarification_links"]["B19"] == "clar-c0c9f3c13af1f6dc"
    assert commercial["owner_decisions"]["secondary_clarification_links"]["B19"] == "clar-63f6172e067c6d6c"
    assert [item["id"] for item in owner["decisions"]] == [
        "B19", "B20", "B21", "B22", "B23", "B24", "B25"
    ]


def test_revision_7_builds_deterministically_and_passes_all_check_layers() -> None:
    inputs = _rev7_inputs()
    parent = upgrade.load_saved_revision_document(revision_number=6)
    bundle = upgrade.build_scenario_b_revision_7_candidate(parent["document"], live_inputs=inputs)
    artifact = _read(CANDIDATE)
    assert bundle["document_sha256"] == artifact["document_sha256"]
    assert bundle["record_revision"] == 7
    assert bundle["document_revision_field"] == 6
    assert bundle["change_summary"]["material_regression"] is False
    assert artifact["parent"]["document_sha256"] == parent["document_sha256"]
    assert rules.advanced_deterministic_checks_517(
        bundle["document"],
        inputs["commercial"],
        blueprint_fixture=inputs["blueprint_fixture"],
        evidence_text=sbl.build_evidence(inputs)[0],
    )["ok"]
    assert rules.advanced_deterministic_checks_516(
        bundle["document"],
        inputs["commercial"],
        blueprint_fixture=inputs["blueprint_fixture"],
        manifest=inputs["manifest"],
        evidence_text=sbl.build_evidence(inputs)[0],
        pdf_text=sbl._live_pdf_text(bundle["document"]),
        word_text=sbl.word_surface_text(bundle["document"]),
        plan_text=json.dumps(inputs["test_plan"], sort_keys=True),
    )["ok"]
    assert sbl.validate_live_document(bundle["document"], inputs)["ok"]


def test_all_seven_revision_6_findings_are_resolved_and_reproduced() -> None:
    checks = _read(CHECKS)
    assert checks["revision_6_findings_resolved"]["all_resolved"] is True
    assert checks["phase517_checks"]["ok"] is True
    assert checks["deterministic_findings_count"] == 0
    regression = _read(REGRESSION)
    assert regression["all_reproduced"] is True
    assert len(regression["checks"]) == 7
    for name, item in regression["checks"].items():
        assert item["findings_on_revision_6"] > 0, name
        assert item["findings_on_revision_7"] == 0, name


def test_b20_invoice_cap_worked_examples() -> None:
    cases = [
        (480_000, 0, 480_000, 0, 0),
        (480_000, 30_000, 470_000, 20_000, 0),
        (480_000, 30_000, 480_000, 30_000, 0),
        (480_000, 0, 450_000, 0, 30_000),
    ]
    for invoices, credits, earned, expected_additional, expected_credit_note in cases:
        result = rules.invoice_reconciliation(
            earned_amount_usd=earned,
            total_invoices_usd=invoices,
            valid_credit_notes_usd=credits,
        )
        assert result["additional_invoice_usd"] == expected_additional
        assert result["credit_note_usd"] == expected_credit_note
        assert result["net_invoiced_usd"] == invoices - credits
        assert result["net_cap_breached_after_additional_invoice"] is False
        assert result["earned_cap_breached"] is False


def test_b21_business_day_weekends_berlin_holidays_rollover_and_dst() -> None:
    friday = date(2026, 12, 24)
    assert rules.next_business_day(friday) == date(2026, 12, 28)
    assert rules._is_business_day(date(2026, 12, 25)) is False
    assert rules._is_business_day(date(2026, 12, 26)) is False
    assert rules._is_business_day(date(2026, 12, 27)) is False
    assert rules._is_business_day(date(2026, 5, 14)) is False  # Ascension Day
    assert rules._is_business_day(date(2026, 3, 8)) is False  # Women's Day
    assert rules._is_business_day(date(2027, 1, 1)) is False
    assert rules.next_business_day(date(2026, 12, 31)) == date(2027, 1, 4)
    before = rules.business_day_deadline(date(2026, 3, 27))
    after = rules.business_day_deadline(date(2026, 3, 30))
    assert before.hour == 17 and before.minute == 0
    assert before.utcoffset().total_seconds() == 3600
    assert after.utcoffset().total_seconds() == 7200
    local = datetime(2026, 12, 24, 10, 30, tzinfo=ZoneInfo("Europe/Berlin"))
    restored = rules.severity1_restoration_deadline(local)
    assert restored.date() == date(2026, 12, 28)
    assert restored.hour == 10 and restored.minute == 30
    assert restored.tzinfo is not None
    for year in (2026, 2027):
        assert tuple(
            sorted(item.isoformat() for item in rules.berlin_public_holidays(year))
        ) == rules.BERLIN_PUBLIC_HOLIDAY_TABLE[year]


def test_b22_revision_traceability_fields_clause_and_surfaces() -> None:
    document = _rev7()
    assert document["revision"] == 6
    assert document["revision_index"] == 6
    assert document["revision_number"] == 7
    assert document["revision_label"] == "Revision 7"
    clause7 = _clause(document, "7")
    assert "first applied in Revision 4" in clause7
    assert "first applied in Revision 6" in clause7
    assert "first applied in Revision 7" in clause7
    assert "not retroactively changed" in clause7
    assert "persist" in clause7
    assert "Revision 7" in sbl.word_surface_text(document)
    assert "Revision 7" in sbl._live_pdf_text(document)
    assert "Revision 7" in sbl.build_evidence(_rev7_inputs())[0]
    assert _read(CANDIDATE)["revision_label"] == "Revision 7"


def test_b23_repeated_rejection_and_b24_acceptance_pack_and_b25_gdpr() -> None:
    document = _rev7()
    inputs = _rev7_inputs()
    clause5 = _clause(document, "5")
    for ground in (
        "previously registered defect was not fully fixed",
        "new material defect or regression",
        "objectively could not have been detected",
        "violated a related acceptance criterion or mandatory requirement",
    ):
        assert ground in clause5
    assert "must not introduce new requirements outside the agreed scope" in clause5
    schedule2 = next(
        item for item in document["schedules"] if str(item.get("schedule")) == "2"
    )
    statement = rules.B24_ACCEPTANCE_PACK_STATEMENT
    assert document["acceptance_pack_statement"] == statement
    assert statement in clause5
    assert statement in " ".join(rules._sowb_13_criteria(document))
    assert statement in json.dumps(schedule2, ensure_ascii=False)
    assert rules.B25_GDPR_EVIDENCE_STATEMENT in _clause(document, "10")
    assert "GDPR principles are implemented" not in json.dumps(document)
    requirement = next(
        item
        for item in inputs["business_brief"]["requirements"]
        if item["id"] == "REQ-B-06"
    )
    assert statement in requirement["acceptance_criteria"]
    blueprint = inputs["blueprint_fixture"]
    assert statement in rules._blueprint_story_text(blueprint, "SOWB-13")


def test_five_clarifications_closed_with_history_preserved() -> None:
    payload = _read(CLOSURES)
    assert payload["open_before"] == 5
    assert payload["open_after"] == 0
    expected = {
        "clar-c0c9f3c13af1f6dc",
        "clar-63f6172e067c6d6c",
        "clar-92b960e9c5231cf6",
        "clar-6a1572c91b7aaf34",
        "clar-3d31703c9521380e",
    }
    assert set(payload["closed_request_ids"]) == expected
    assert all(item["status_after"] == "answered" for item in payload["mappings"])
    assert all(item["history_preserved"]["question_unchanged"] for item in payload["mappings"])
    assert all(item["history_preserved"]["created_at_unchanged"] for item in payload["mappings"])
    # The five B19-B22 requests stay answered. The later Revision 8 audits
    # raised two separate clarification requests, which are open without
    # reopening any of the five historical rows.
    uri = CLARIFICATION_DB.resolve().as_uri() + "?mode=ro&immutable=1"
    with sqlite3.connect(uri, uri=True) as connection:
        open_ids = {
            row[0]
            for row in connection.execute(
                "SELECT request_id FROM clarification_requests "
                "WHERE run_id = ? AND status = 'open'",
                (sb.LIVE_RUN_ID,),
            ).fetchall()
        }
        answered_ids = {
            row[0]
            for row in connection.execute(
                "SELECT request_id FROM clarification_requests "
                "WHERE run_id = ? AND status = 'answered'",
                (sb.LIVE_RUN_ID,),
            ).fetchall()
        }
    # Phase 5.20A OD-4 later answered the two Revision 8 requests; the five B19-B22
    # historical request rows above remain answered and untouched.
    assert expected <= answered_ids
    assert open_ids == set()
    assert {"clar-794216999d1297a9", "clar-44a952d9f2e239bf"} <= answered_ids
    assert not (open_ids & expected)


def test_p04_severity_rule_is_activated_and_historical_recalc_is_unchanged() -> None:
    assert SEVERITY_RULES_VERSION == "5.16B-1"
    assert PREPARED_SEVERITY_RULES_VERSION == "5.16B-1"
    assert LEGACY_SEVERITY_RULES_VERSION == "5.8B-1"
    recalc = _read(SEVERITY_RECALC)
    assert recalc["historical_verdicts_rewritten"] is False
    assert recalc["audit_records_recalculated"] == 8
    assert recalc["any_blocking_count_changed"] is False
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
    negative = CriticFinding(
        category=FindingCategory.AMBIGUITY,
        severity=Severity.HIGH,
        location="12",
        description="The term 'timely' is stylistically ambiguous in Clause 12.",
        remediation="define the term",
    )
    assert calibrate_severity_decision(copy.deepcopy(positive)).after == Severity.HIGH
    assert (
        calibrate_severity_decision(
            copy.deepcopy(positive), rules_version=LEGACY_SEVERITY_RULES_VERSION
        ).after
        == Severity.MEDIUM
    )
    assert calibrate_severity_decision(copy.deepcopy(negative)).after == Severity.MEDIUM
