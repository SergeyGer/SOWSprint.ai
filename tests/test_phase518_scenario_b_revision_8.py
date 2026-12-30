"""Phase 5.18 Scenario B Revision 8 tests: CF-01, CF-02, historical reproduction and state."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from pypdf import PdfReader

from sowsprint.review import scenario_b as sb
from sowsprint.review import scenario_b_live as sbl
from sowsprint.review import scenario_b_rules as rules
from sowsprint.review import scenario_b_upgrade as upgrade

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"
ARCHIVE = FIXTURES / "archive"
REV7_FIXTURE = ROOT / "tests" / "fixtures" / "phase518_rev7"
CANDIDATE = DOCS / "phase5.18-revision-8-candidate.json"
CHECKS = DOCS / "phase5.18-deterministic-checks.json"
HISTORICAL = DOCS / "phase5.18-historical-repro-checks.json"
REGRESSION = DOCS / "phase5.18-regression-results.json"
PREFLIGHT = DOCS / "phase5.18-preflight.json"
READINESS = DOCS / "phase5.18-readiness.json"
OWNER = DOCS / "phase5.18-owner-decisions.json"
DIFF = DOCS / "phase5.18-revision-7-to-8-diff.json"
REPORT = DOCS / "phase5.18-readiness-report.md"
PROTECTED = DOCS / "phase5.18-protected-verification.json"
REV7_DOCUMENT_SHA256 = (
    "e58e16c7324eb51ce7f8b25f2dcd4197334659a5cbda8ee044c52a86dbf0b142"
)
REV8_DOCUMENT_SHA256 = (
    "58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d"
)


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _fixture_inputs() -> dict:
    root = REV7_FIXTURE
    blueprint_fixture = _read(root / "technical-blueprint.json")
    return {
        "root": root,
        "commercial": _read(root / "commercial-terms.json"),
        "blueprint_fixture": blueprint_fixture,
        "blueprint": blueprint_fixture["blueprint"],
        "business_brief": _read(root / "business-brief.json"),
        "test_plan": _read(root / "jira-notion-test-plan.json"),
        "config": _read(root / "controlled-live-config.json"),
        "manifest": _read(root / "synthetic-evidence-sources.json"),
        "semantic_matrix": _read(root / "semantic-support-matrix.json"),
        "confirmations": _read(root / "synthetic-confirmations.json"),
    }


def _rev7_document() -> dict:
    return _read(REV7_FIXTURE / "revision-7-candidate.json")["document"]


def _rev7_pdf_text() -> str:
    reader = PdfReader(str(REV7_FIXTURE / "revision-7-candidate.pdf"))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _active_inputs() -> dict:
    return sbl.load_live_inputs()


def _candidate() -> dict:
    return _read(CANDIDATE)


def _clause(document: dict, number: str) -> str:
    return next(
        str(clause.get("body") or "")
        for clause in document.get("clauses") or []
        if str(clause.get("number")) == number
    )


def _schedule(document: dict, number: str) -> dict:
    return next(
        item
        for item in document.get("schedules") or []
        if str(item.get("schedule")) == number
    )


def _story(document: dict, key: str) -> dict:
    for milestone in _schedule(document, "1").get("milestones") or []:
        for epic in milestone.get("epics") or []:
            for story in epic.get("stories") or []:
                if str(story.get("title") or "").startswith(key):
                    return story
    raise AssertionError(f"story {key} missing")


def _cf_checks(document: dict, inputs: dict, pdf_text: str, word_text: str) -> dict:
    return rules.advanced_deterministic_checks_518(
        document,
        inputs["commercial"],
        blueprint_fixture=inputs["blueprint_fixture"],
        brief=inputs["business_brief"],
        plan=inputs["test_plan"],
        config=inputs["config"],
        evidence_text=sbl.build_evidence(inputs)[0],
        pdf_text=pdf_text,
        word_text=word_text,
    )


def test_cf01_and_cf02_owner_versions_and_archived_history() -> None:
    commercial = sb.load_scenario_b()["commercial"]
    blueprint = sb.load_scenario_b()["blueprint"]
    owner = _read(OWNER)
    archived = _read(ARCHIVE / "commercial-terms-v5.17A-1.json")
    old_blueprint = _read(ARCHIVE / "technical-blueprint-v1.3.0.json")
    assert commercial["commercial_record_version"] == "5.18A-1"
    assert commercial["previous_commercial_record_version"] == "5.17A-1"
    assert commercial["previous_commercial_record_file"] == (
        "archive/commercial-terms-v5.17A-1.json"
    )
    assert archived["commercial_record_version"] == "5.17A-1"
    assert archived["previous_commercial_record_version"] == "5.16A-1"
    assert blueprint["version"] == "1.4.0"
    assert blueprint["previous_version"] == "1.3.0"
    assert old_blueprint["version"] == "1.3.0"
    assert old_blueprint["sha256"] == (
        "eb1d8f063d2ec1d92d6a524b2c2a89bb29cb003ba28a165c24f7d3e064089a47"
    )
    assert any(
        item.get("version") == "1.3.0"
        and item.get("sha256") == old_blueprint["sha256"]
        for item in blueprint["change_history"]
    )
    assert owner["record_version"] == "5.18A-1"
    assert owner["decision_ids"] == ["CF-01", "CF-02"]
    assert owner["prior_history"]["previous_record_version"] == "5.17A-1"
    assert owner["prior_history"]["prior_decisions"] == [
        "B7", "B8", "B9", "B10", "B11", "B12", "B13", "B14", "B15", "B16", "B17",
        "B18", "B19", "B20", "B21", "B22", "B23", "B24", "B25",
    ]
    assert owner["prior_history"]["all_previous_decisions_remain_valid"] is True
    assert owner["prior_history"]["historical_revisions_1_to_7_preserved"] is True
    assert owner["blueprint"]["sha256"] == blueprint["sha256"]
    assert owner["blueprint"]["previous_sha256"] == old_blueprint["sha256"]
    assert [item["id"] for item in owner["decisions"]] == ["CF-01", "CF-02"]
    assert rules.validate_commercial_record(commercial, require_current=True) == []
    assert rules.validate_commercial_text_fields(commercial) == []
    # The complete pre-5.18 active fixture snapshot preserves prior files.
    assert (ARCHIVE / "phase5.17A-1" / "SHA256SUMS.txt").is_file()
    assert (ARCHIVE / "phase5.17A-1" / "commercial-terms.json").is_file()


def test_revision_8_builds_deterministically_from_frozen_revision_7() -> None:
    inputs = _active_inputs()
    rebuilt = upgrade.build_scenario_b_revision_8_candidate(
        _rev7_document(), live_inputs=inputs, generated_at=None
    )
    artifact = _candidate()
    assert rebuilt["document_sha256"] == REV8_DOCUMENT_SHA256
    assert rebuilt["document_sha256"] == artifact["document_sha256"]
    assert sb.canonical_digest(artifact["document"]) == artifact["document_sha256"]
    assert set(rebuilt["expected_changed_clauses"]) == {"2", "3", "5", "7"}
    assert set(rebuilt["expected_changed_fields"]) == {
        "acceptance_process",
        "assumptions_and_dependencies",
        "blueprint_sha256",
        "blueprint_version",
        "change_control",
        "compliance_notes",
        "executive_summary",
        "revision_index",
        "revision_label",
        "revision_number",
        "schedules",
    }
    assert rebuilt["change_summary"]["material_regression"] is False
    assert artifact["parent_revision"] == 7
    assert artifact["parent"]["document_sha256"] == REV7_DOCUMENT_SHA256
    assert artifact["revision_number"] == 8
    assert artifact["document_revision_field"] == 7
    assert artifact["document"]["revision_index"] == 7
    assert artifact["document"]["revision_number"] == 8
    assert artifact["document"]["revision_label"] == "Revision 8"
    assert artifact["document"]["blueprint_version"] == "1.4.0"
    assert artifact["candidate_state"] == (
        "CANDIDATE_READY_FOR_SEPARATE_PAID_AUDIT_AUTHORISATION"
    )
    assert artifact["audited"] is False
    assert artifact["approved"] is False
    assert artifact["published"] is False
    assert artifact["paid_audits_completed"] == 0
    assert artifact["live_store_revision_row_inserted"] is False
    assert artifact["workspace_revision_pinned"] == 7


def test_cf01_and_cf02_are_reproduced_on_rev7_and_pass_on_rev8() -> None:
    historical_inputs = _fixture_inputs()
    historical = _cf_checks(
        _rev7_document(),
        historical_inputs,
        _rev7_pdf_text(),
        sbl.word_surface_text(_rev7_document()),
    )
    assert historical["ok"] is False
    assert historical["checks"]["cf01_b23_four_grounds_consistency"]["findings"]
    assert historical["checks"]["cf02_zero_external_calls"]["findings"]
    assert "stated non-conformities" in _clause(
        _rev7_document(), "2"
    ) or "stated non-conformities" in str(_rev7_document()["acceptance_process"])
    assert "zero external calls" not in " ".join(
        _story(_rev7_document(), "SOWB-9")["acceptance_criteria"]
    ).lower()

    inputs = _active_inputs()
    candidate = _candidate()["document"]
    current = _cf_checks(
        candidate,
        inputs,
        _candidate()["pdf"]["text"],
        sbl.word_surface_text(candidate),
    )
    assert current["ok"] is True
    assert current["checks"]["cf01_b23_four_grounds_consistency"]["findings"] == []
    assert current["checks"]["cf02_zero_external_calls"]["findings"] == []
    assert rules.CF02_EXTERNAL_CALL_POLICY_STATEMENT in _clause(candidate, "2")
    assert rules.CF02_EXTERNAL_CALL_POLICY_STATEMENT in _clause(candidate, "5")
    assert rules.CF02_EXTERNAL_CALL_POLICY_STATEMENT in " ".join(
        _story(candidate, "SOWB-9")["acceptance_criteria"]
    )
    assert rules.CF02_EXTERNAL_CALL_POLICY_STATEMENT in str(
        candidate["executive_summary"]
    )
    assert rules.CF02_EXTERNAL_CALL_POLICY_STATEMENT in str(
        candidate["acceptance_process"]
    )
    assert rules.CF02_EXTERNAL_CALL_POLICY_STATEMENT in " ".join(
        candidate["compliance_notes"]
    )
    assert rules.CF02_EXTERNAL_CALL_POLICY_STATEMENT in _schedule(candidate, "2")[
        "acceptance_process"
    ]
    historical_summary = _read(HISTORICAL)
    assert historical_summary["all_reproduced"] is True
    for name in (
        "cf01_b23_four_grounds_consistency",
        "cf02_zero_external_calls",
    ):
        assert historical_summary["checks"][name]["findings_on_revision_7"] > 0
        assert historical_summary["checks"][name]["findings_on_revision_8"] == 0
        assert historical_summary["checks"][name]["reproduces_defect"] is True
    assert historical_summary["witnesses"]["cf01_rev7_acceptance_process_has_residual"]
    assert not historical_summary["witnesses"]["cf01_rev8_acceptance_process_has_residual"]
    assert not historical_summary["witnesses"]["cf02_rev7_sowb9_states_zero_external_calls"]
    assert historical_summary["witnesses"]["cf02_rev8_sowb9_states_zero_external_calls"]
    assert not historical_summary["witnesses"]["cf02_rev7_has_exact_policy"]
    assert historical_summary["witnesses"]["cf02_rev8_has_exact_policy"]


def test_cf01_all_surfaces_align_and_no_residual_limitation_remains() -> None:
    candidate = _candidate()["document"]
    commercial = _active_inputs()["commercial"]
    acceptance = str(candidate["acceptance_process"])
    clause5 = _clause(candidate, "5")
    schedule2 = _schedule(candidate, "2")
    for forbidden in rules.CF01_FORBIDDEN_RESIDUAL_PHRASES:
        for text in (
            acceptance,
            clause5,
            str(schedule2["acceptance_process"]),
            str(schedule2["final_acceptance_definition"]),
            str(candidate["executive_summary"]),
            " ".join(candidate["compliance_notes"]),
            " ".join(candidate["assumptions_and_dependencies"]),
        ):
            assert forbidden not in text.lower()
    for text in (
        acceptance,
        clause5,
        schedule2["acceptance_process"],
        schedule2["final_acceptance_definition"],
        candidate["executive_summary"],
        " ".join(candidate["assumptions_and_dependencies"]),
        " ".join(candidate["compliance_notes"]),
    ):
        lowered = " ".join(str(text).lower().split())
        for required in (
            "previously registered defect was not fully fixed",
            "new material defect or regression",
            "objectively could not have been detected",
            "violated a related acceptance criterion or mandatory requirement",
        ):
            assert required in lowered
    assert list(commercial["repeated_rejection"]["grounds"]) == list(
        rules.B23_REPEATED_REJECTION_GROUNDS
    )
    assert commercial["repeated_rejection"]["four_grounds_only"] is True
    assert list(schedule2["repeated_rejection"]["grounds"]) == list(
        rules.B23_REPEATED_REJECTION_GROUNDS
    )
    assert "repeated-rejection grounds in clause 5.4 (b23)" in clause5.lower()


def test_cf02_forbidden_wording_removed_and_plan_brief_config_aligned() -> None:
    candidate = _candidate()["document"]
    inputs = _active_inputs()
    text = json.dumps(candidate, ensure_ascii=False, sort_keys=True).lower()
    statement = rules.CF02_EXTERNAL_CALL_POLICY_STATEMENT
    normalized = " ".join(text.split()).replace(" ".join(statement.lower().split()), " ")
    for forbidden in (
        "without external writes",
        "no external writes",
        "no live writes",
        "no external jira or notion write occurs without",
    ):
        assert forbidden not in normalized
    for surface in (
        inputs["business_brief"],
        inputs["test_plan"],
        inputs["config"],
    ):
        assert statement in " ".join(
            json.dumps(surface, ensure_ascii=False, sort_keys=True).split()
        )
    plan = inputs["test_plan"]
    assert plan["external_calls_executed"] == 0
    assert plan["external_read_calls_executed"] == 0
    assert plan["external_writes_executed"] == 0
    assert plan["integration_mode"] == "local_synthetic_data_and_simulation"
    assert plan["external_calls_policy"] == statement
    assert plan["live_execution_allowed"] is False
    config = inputs["config"]
    assert config["live_authorisation"]["external_calls"] == 0
    assert config["live_authorisation"]["external_read_calls"] == 0
    assert config["live_authorisation"]["external_writes"] == 0
    assert config["offline_fixture_boundary"]["allows_external_calls"] is False
    assert config["offline_fixture_boundary"]["allows_read_only_external_calls"] is False
    assert config["external_calls_policy"]["includes_read_only_calls"] is True
    brief = inputs["business_brief"]
    assert brief["pre_fixed_blueprint_version"] == "1.4.0"
    assert statement in json.dumps(brief, ensure_ascii=False, sort_keys=True)
    policy = inputs["commercial"]["external_calls_policy"]
    for flag, expected in (
        ("prohibits_external_calls", True),
        ("includes_read_only_calls", True),
        ("zero_external_calls", True),
        ("zero_external_writes", True),
        ("external_access_permitted", False),
        ("local_synthetic_data_only", True),
        ("integration_simulation_only", True),
    ):
        assert policy[flag] is expected
    schedule2 = _schedule(candidate, "2")
    assert schedule2["external_calls_policy"]["statement"] == statement
    blueprint = inputs["blueprint_fixture"]
    assert blueprint["version"] == "1.4.0"
    assert statement in json.dumps(blueprint, ensure_ascii=False, sort_keys=True)


def test_active_live_brief_view_removes_offline_constraints_and_keeps_cf02() -> None:
    inputs = _active_inputs()
    raw = inputs["business_brief"]
    live = inputs["live_business_brief"]
    scope = live["requirement_scope"]
    assert all(
        not str(item).startswith("Offline-only validation")
        for item in scope["constraints"]
    )
    assert all(
        not str(item).startswith("Live LLM generation, paid provider calls")
        for item in scope["out_of_scope"]
    )
    live_text = json.dumps(live, ensure_ascii=False, sort_keys=True)
    assert rules.CF02_EXTERNAL_CALL_POLICY_STATEMENT in live_text
    assert scope["deliverables"] == raw["requirement_scope"]["deliverables"]
    assert any(
        rules.CF02_EXTERNAL_CALL_POLICY_STATEMENT in str(item)
        for item in scope["success_metrics"]
    )
    assert any(
        "external call (including any read-only external call)" in str(item)
        for item in scope["out_of_scope"]
    )


def test_all_deterministic_layers_semantic_pdf_word_and_plan_are_green() -> None:
    checks = _read(CHECKS)
    assert checks["phase518_checks"]["ok"] is True
    assert checks["phase517_checks"]["ok"] is True
    assert checks["phase516_checks"]["ok"] is True
    assert checks["advanced_5_15_checks"]["ok"] is True
    assert checks["deterministic_findings_count"] == 0
    assert checks["live_validation_ok"] is True
    assert checks["revision_7_findings_resolved"]["all_resolved"] is True
    assert checks["prior_revision_findings_all_resolved"] is True
    assert checks["semantic_claims"] == checks["semantic_claims_verified"] == 54
    assert checks["semantic_verification"]["ok"] is True
    assert checks["semantic_verification"]["grounding_ratio"] == 1.0
    assert checks["pdf_consistency"]["ok"] is True
    assert checks["word_surface"]["checked"] is True
    assert checks["jira_notion_plan"]["checked"] is True
    assert checks["historical_repro"]["all_reproduced"] is True
    assert checks["protected_baseline"]["ok"] is True
    regression = _read(REGRESSION)
    assert regression["all_previous_deterministic_checks_green"] is True
    assert regression["revision_7_findings_resolved"] is True
    assert all(regression["prior_revision_findings"].values())
    assert regression["protected_baseline_ok"] is True
    artifact = _candidate()
    assert sbl.validate_live_document(artifact["document"], _active_inputs())["ok"] is True


def test_historical_preflight_invariants_and_current_revision_8_state() -> None:
    protected = _read(PROTECTED)
    assert protected["ok"] is True
    assert protected["scenario_b_audit_entries"] == [
        f"{index:04d}-" + suffix
        for index, suffix in enumerate(
            [
                "audit-18f09d8a59c1638e",
                "audit-d08d8040e4a26621",
                "freeze-audit-5180ab6de428e31b",
                "audit-5180ab6de428e31b",
                "freeze-audit-462a27e9677a3d32",
                "audit-462a27e9677a3d32",
                "freeze-audit-11faa7aab9b44f38",
                "audit-11faa7aab9b44f38",
                "freeze-audit-14a898e3385500ea",
                "audit-14a898e3385500ea",
                "freeze-audit-14a898e3385500ea",
                "audit-14a898e3385500ea",
                "freeze-audit-14a898e3385500ea",
                "audit-14a898e3385500ea",
                "freeze-audit-0f797511301e994b",
                "audit-0f797511301e994b",
                "freeze-audit-0f797511301e994b",
                "audit-0f797511301e994b",
                "freeze-audit-0f797511301e994b",
                "audit-0f797511301e994b",
            ],
            start=1,
        )
    ]
    preflight = _read(PREFLIGHT)
    assert preflight["paid_audit_authorised"] is False
    assert preflight["paid_calls"] == 0
    assert preflight["paid_audits_completed"] == 0
    assert preflight["external_writes"] == 0
    assert preflight["budget"]["total_approved_spent_usd"] == 15.099945
    assert preflight["budget"]["total_approved_remaining_usd"] == 8.900055
    assert preflight["budget"]["phase_5_18_spent_usd"] == 0.0
    assert preflight["budget"]["phase_5_18_paid_phase_recorded"] is False
    assert preflight["protected_invariants"]["live_store"]["revision_rows"] == 7
    assert preflight["protected_invariants"]["live_store"]["latest_revision"] == 7
    assert preflight["protected_invariants"]["live_store"]["current_version"] == 7
    workspace_pin = preflight["protected_invariants"]["live_store"][
        "workspace_real_store_pin"
    ]
    assert workspace_pin["latest_revision"] == 7
    assert workspace_pin["current_version"] == 7
    assert preflight["candidate_state"] == (
        "CANDIDATE_READY_FOR_SEPARATE_PAID_AUDIT_AUTHORISATION"
    )
    with sqlite3.connect(
        f"file:{ROOT / 'data' / 'scenario_b_live' / 'runs.db'}?mode=ro", uri=True
    ) as connection:
        numbers = [
            int(row[0])
            for row in connection.execute(
                "SELECT number FROM revisions ORDER BY number"
            ).fetchall()
        ]
        current = connection.execute(
            "SELECT current_version FROM runs WHERE run_id = ?", (sb.LIVE_RUN_ID,)
        ).fetchone()
    # Phase 5.18's preflight artifact remains the historical snapshot (7 revisions,
    # $8.900055 remaining). The live store subsequently received the Phase 5.19
    # Revision 8 audit and the Phase 5.20B Revision 9 technical stop: nine revisions,
    # current_version 9, Revision 8 and Revision 9 both rejected.
    assert numbers == list(range(1, 10))
    assert current[0] == 9
    with sqlite3.connect(
        f"file:{ROOT / 'data' / 'scenario_b_live' / 'runs.db'}?mode=ro", uri=True
    ) as connection:
        rev8 = connection.execute(
            "SELECT status FROM revisions WHERE run_id = ? AND number = 8",
            (sb.LIVE_RUN_ID,),
        ).fetchone()
        rev9 = connection.execute(
            "SELECT status, audit_id FROM revisions WHERE run_id = ? AND number = 9",
            (sb.LIVE_RUN_ID,),
        ).fetchone()
    assert rev8 == ("rejected",)
    assert rev9 == ("rejected", "audit-354afa7fe7b5483d")
    assert not list(DOCS.glob("phase5.18-*budget*.json"))
    readiness = _read(READINESS)
    assert readiness["verdict"].startswith("READY for a separately authorised paid audit")
    assert readiness["paid_audit_authorised"] is False
    assert all(readiness["checklist"].values())


def test_candidate_artifacts_and_readiness_report_exist_and_agree() -> None:
    artifact = _candidate()
    pdf = DOCS / "phase5.18-revision-8-candidate.pdf"
    word = DOCS / "phase5.18-revision-8-word.docx"
    assert pdf.is_file()
    assert sb.canonical_digest(artifact["document"]) == artifact["document_sha256"]
    assert artifact["document_sha256"] == REV8_DOCUMENT_SHA256
    assert artifact["pdf"]["sha256"] == __import__("hashlib").sha256(
        pdf.read_bytes()
    ).hexdigest()
    # Word artifacts are intentionally gitignored (Office files are not published);
    # verify the recorded surface hash locally when the generated file is present.
    assert artifact["word_surface"]["sha256"]
    if word.is_file():
        assert artifact["word_surface"]["sha256"] == __import__("hashlib").sha256(
            word.read_bytes()
        ).hexdigest()
    diff = _read(DIFF)
    assert diff["document_sha256_before"] == REV7_DOCUMENT_SHA256
    assert diff["document_sha256_after"] == REV8_DOCUMENT_SHA256
    assert set(diff["changed_clauses"]) == {"2", "3", "5", "7"}
    assert REPORT.is_file()
    report = REPORT.read_text(encoding="utf-8").lower()
    for required in (
        "cf-01",
        "cf-02",
        REV8_DOCUMENT_SHA256,
        REV7_DOCUMENT_SHA256,
        "candidate_ready_for_separate_paid_audit_authorisation",
        "8.900055",
        "separate",
        "no paid",
    ):
        assert required in report
    # The report must not claim that an audit, approval or publication happened.
    assert "paid audits completed: 0" in report or "paid audits completed" not in report
