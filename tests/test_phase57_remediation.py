"""Phase 5.7 engineering remediation: audit integrity, citation permission and the 8th answer."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest

from sowsprint.agents import ScopingSession
from sowsprint.agents.nodes import _audit_passed
from sowsprint.agents.state import initial_state
from sowsprint.config import Settings
from sowsprint.models import (
    AuditStatus,
    CritiqueReport,
    FindingCategory,
    Severity,
    SOWDocument,
)
from sowsprint.review.acceptance import select_revision
from sowsprint.review.audit_status import (
    audit_passed_value,
    audit_report_is_complete,
    audit_status_of,
    error_audit_payload,
)
from sowsprint.review.change_plan import (
    build_change_plan,
    build_change_plan_for_run,
    target_authorised,
    validate_targeted_changes,
)
from sowsprint.review.citations import CitationEdit, apply_citation_edits
from sowsprint.review.clarification_workflow import ClarificationRequest
from sowsprint.review.completeness import (
    attached_schedule_ids,
    missing_schedules,
    schedule_completeness_findings,
)
from sowsprint.review.conformance import check_blueprint_conformance
from sowsprint.storage.store import RunStore

EVIDENCE = (
    "[1] AI Act Art. 6 (jurisdiction=EU) id=ai-1\n"
    "Providers of high-risk AI systems shall implement human oversight and keep automatically generated logs.\n\n"
    "[2] SLA (jurisdiction=EU) id=sla-1\n"
    "Service credits are payable when availability falls below the agreed service level."
)


def _citation_doc() -> dict[str, Any]:
    return {
        "clauses": [
            {"number": "2", "heading": "Scope", "body": "Scope of the services.", "citations": [],
             "locked": False},
            {"number": "15", "heading": "AI Act",
             "body": "High-risk systems require human oversight and automatic logging.",
             "citations": [], "locked": False},
            {"number": "18", "heading": "Service Levels",
             "body": "Service credits are payable when availability falls below the agreed target.",
             "citations": [], "locked": False},
        ],
        "retrieved_evidence_ids": ["ai-1", "sla-1"],
        "total_value_usd": 100.0,
        "currency": "EUR",
        "payment_schedule": [],
    }


def _citation_plan() -> dict[str, Any]:
    request = ClarificationRequest(
        request_id="clar-citation",
        run_id="run-test",
        finding_key="2 :: x",
        category="missing_commercial_or_organisational_data",
        location="2",
        question="q",
        why="w",
        status="answered",
        answer="Clause 2 reflects the agreed scope.",
        source_revision=1,
    )
    return build_change_plan(
        run_id="run-test",
        working_revision=1,
        requests=[request],
        findings=[],
        parent_document=_citation_doc(),
    )


def test_citation_only_change_is_allowed_in_a_forbidden_commercial_clause() -> None:
    parent = _citation_doc()
    plan = _citation_plan()
    candidate = copy.deepcopy(parent)
    candidate["clauses"][1]["citations"] = ["ai-1"]   # clause 15: forbidden for TEXT edits
    candidate["clauses"][2]["citations"] = ["sla-1"]  # clause 18: commercial
    validation = validate_targeted_changes(parent, candidate, plan, evidence=EVIDENCE)
    assert validation["ok"] is True, validation["reasons"]
    assert validation["citation_only_changes"] == ["15", "18"]
    assert validation["changed_clauses"] == []
    assert validation["changed_commercial_clauses"] == []


def test_body_change_to_a_protected_clause_is_still_rejected_with_a_citation_change() -> None:
    parent = _citation_doc()
    plan = _citation_plan()
    candidate = copy.deepcopy(parent)
    clause = candidate["clauses"][1]
    clause["citations"] = ["ai-1"]
    clause["body"] = clause["body"] + " The Vendor may change the gate without approval."
    validation = validate_targeted_changes(parent, candidate, plan, evidence=EVIDENCE)
    assert validation["ok"] is False
    assert any("clause 15" in reason for reason in validation["reasons"])
    assert validation["invalid_citation_changes"] == []


def test_invalid_citation_is_rejected_while_a_valid_independent_fix_is_kept() -> None:
    parent = _citation_doc()
    good = CitationEdit("F-1", "15", parent["clauses"][1]["body"], ("ai-1",), "human oversight")
    bad = CitationEdit("F-2", "18", parent["clauses"][2]["body"], ("fake-999",), "service credits")
    application = apply_citation_edits(parent, [good, bad], EVIDENCE)
    assert [edit.finding_id for edit in application.applied] == ["F-1"]
    assert [verdict.edit.finding_id for verdict in application.rejected] == ["F-2"]
    validation = validate_targeted_changes(
        parent, application.candidate, _citation_plan(), evidence=EVIDENCE
    )
    assert validation["ok"] is True, validation["reasons"]
    assert validation["citation_only_changes"] == ["15"]
    # The invalid edit was not silently folded into the clause.
    assert application.candidate["clauses"][2]["citations"] == []


def test_unknown_citation_reference_is_rejected_by_the_validator() -> None:
    parent = _citation_doc()
    candidate = copy.deepcopy(parent)
    candidate["clauses"][2]["citations"] = ["not-retrieved"]
    validation = validate_targeted_changes(parent, candidate, _citation_plan(), evidence=EVIDENCE)
    assert validation["ok"] is False
    assert validation["invalid_citation_changes"] == ["18"]
    assert any("approved corpus" in reason for reason in validation["reasons"])


def test_locked_clause_citation_change_is_rejected() -> None:
    parent = _citation_doc()
    parent["clauses"][2]["locked"] = True
    plan = build_change_plan(
        run_id="run-test", working_revision=1, requests=[], findings=[], parent_document=parent
    )
    candidate = copy.deepcopy(parent)
    candidate["clauses"][2]["citations"] = ["sla-1"]
    validation = validate_targeted_changes(parent, candidate, plan, evidence=EVIDENCE)
    assert validation["ok"] is False
    assert validation["changed_locked_clauses"] == ["18"]


def _minimal_document() -> dict[str, Any]:
    return SOWDocument(
        title="Phase 5.7 test SOW",
        client_name="Customer",
        vendor_name="Vendor",
        jurisdiction="EU",
        clauses=[
            {"number": "1", "heading": "Scope", "body": "The services are scoped here.",
             "citations": ["source-1"], "locked": False},
            {"number": "2", "heading": "Payment", "body": "Payment falls due on acceptance.",
             "citations": ["source-1"], "locked": False},
        ],
        payment_schedule=[
            {"name": "M1", "trigger": "Acceptance of M1.", "percentage": 50.0},
            {"name": "M2", "trigger": "Acceptance of M2.", "percentage": 50.0},
        ],
        total_value_usd=100.0,
        retrieved_evidence_ids=["source-1"],
        revision=0,
    ).model_dump(mode="json")


def _critic_state(session: ScopingSession) -> dict[str, Any]:
    state = initial_state(
        session_id=session.session_id,
        run_id=session.run_id,
        raw_requirement="Phase 5.7 test requirement.",
        jurisdiction="EU",
        publication_mode="dry_run",
    )
    state.update(
        {
            "draft_sow": _minimal_document(),
            "blueprint": {"milestones": [{"name": "M1"}, {"name": "M2"}]},
            "evidence": "[1] Source (jurisdiction=EU) id=source-1\nThe services are scoped and payment falls due on acceptance.",
            "status": "running",
            "stage": "legal",
            "critique_attempts": 0,
            "repair_history": [],
        }
    )
    return state


class _FakeResponse:
    def __init__(self, report: CritiqueReport) -> None:
        self.parsed = report
        self.model = "fake-critic-model"
        self.provider = "fake-provider"
        self.prompt_tokens = 11
        self.completion_tokens = 7
        self.cost_usd = 0.0123
        self.text = report.model_dump_json()
        self.finish_reason = "stop"


class _FakeCritic:
    provider = "fake-provider"

    def __init__(self, report: CritiqueReport) -> None:
        self.report = report

    def complete(self, messages, *, schema=None, **kwargs):
        return _FakeResponse(self.report)


def _session(settings: Settings, tmp_path, session_id: str):
    monkeypatch_settings = settings.model_copy(
        update={
            "state_store_url": f"sqlite:///{tmp_path / 'runs.db'}",
            "checkpoint_url": "memory://",
        }
    )
    object.__setattr__(monkeypatch_settings, "_run_store_cache", None)
    return ScopingSession(session_id, settings=monkeypatch_settings, pipeline=object())


def _report(**overrides: Any) -> CritiqueReport:
    values = {
        "passed": True,
        "quality_score": 0.95,
        "grounding_ratio": 1.0,
        "hallucination_score": 0.0,
        "summary": "All mandatory checks completed and no blocking defect remains.",
        "findings": [],
        "attempt": 0,
    }
    values.update(overrides)
    return CritiqueReport(**values)


def test_empty_summary_is_persisted_as_incomplete_not_discarded(settings, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SOWSPRINT_CLARIFICATION_DB", str(tmp_path / "clarifications.db"))
    session = _session(settings, tmp_path, "pytest-phase57-empty-summary")
    state = _critic_state(session)
    session.nodes.critic_client = _FakeCritic(_report(summary=""))
    update = session.nodes.critic(state)
    report = update["critique"]
    assert report["audit_status"] == AuditStatus.INCOMPLETE.value
    assert report["passed"] is False
    assert report["audit_status_reason"]
    assert report["audit_trace"]["raw_structured_response"]["summary"] == ""
    assert report["audit_trace"]["raw_structured_response"]["passed"] is True
    assert audit_passed_value(report) is None
    stored = session.settings.run_store.get_revision(session.run_id, 1)
    assert stored is not None
    assert stored.audit_passed is None
    assert stored.audit_report["audit_status"] == AuditStatus.INCOMPLETE.value
    assert stored.audit_report["audit_trace"]["raw_structured_response"]["summary"] == ""
    # A summary-less PASS report is not a complete fresh audit.
    selection = select_revision(
        parent_document=_minimal_document(),
        parent_critique=None,
        candidate_document=_minimal_document(),
        candidate_critique=report,
        protected_terms_intact=True,
    )
    assert selection.candidate_accepted is False
    assert "no complete fresh audit" in selection.decision.reason


def test_report_with_findings_is_document_quality_fail_with_separate_verdict_layers(
    settings, tmp_path, monkeypatch
) -> None:
    monkeypatch.setenv("SOWSPRINT_CLARIFICATION_DB", str(tmp_path / "clarifications.db"))
    session = _session(settings, tmp_path, "pytest-phase58-layers")
    state = _critic_state(session)
    session.nodes.critic_client = _FakeCritic(
        _report(
            passed=True,
            quality_score=0.95,
            findings=[
                {
                    "category": "ambiguity",
                    "severity": "medium",
                    "location": "1",
                    "description": "A residual ambiguity remains in the scope clause.",
                    "remediation": "Clarify the scope.",
                }
            ],
        )
    )
    update = session.nodes.critic(state)
    report = update["critique"]
    assert report["audit_status"] == AuditStatus.FAIL.value
    assert report["passed"] is False
    assert report["audit_execution_status"] == "PASS"
    assert report["document_quality_status"] == "FAIL"
    assert report["candidate_acceptance_status"] == "NOT_EVALUATED"
    assert report["human_approval_status"] == "NOT_REQUESTED"
    assert report["publication_eligibility"] == "NOT_ELIGIBLE"
    # Raw, calibration and final programmatic verdict remain separate layers.
    assert report["raw_audit_verdict"]["passed"] is True
    assert report["raw_audit_verdict"]["quality_score"] == 0.95
    assert report["calibration_record"]["judge_findings"] == 1
    assert report["final_audit_verdict"]["document_quality_status"] == "FAIL"
    assert report["audit_trace"]["calibration"]["severity_decisions"]
    stored = session.settings.run_store.get_revision(session.run_id, 1)
    assert stored is not None and stored.audit_passed is False


def test_conformance_check_failure_cannot_yield_a_positive_verdict(settings, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SOWSPRINT_CLARIFICATION_DB", str(tmp_path / "clarifications.db"))
    import sowsprint.review.conformance as conformance

    def unavailable(*args, **kwargs):
        raise RuntimeError("deterministic conformance unavailable")

    monkeypatch.setattr(conformance, "check_blueprint_conformance", unavailable)
    session = _session(settings, tmp_path, "pytest-phase57-conformance-error")
    state = _critic_state(session)
    session.nodes.critic_client = _FakeCritic(_report())
    update = session.nodes.critic(state)
    report = update["critique"]
    assert report["passed"] is False
    assert report["audit_status"] == AuditStatus.ERROR.value
    check = next(
        item for item in report["audit_trace"]["deterministic_checks"]
        if item["name"] == "blueprint_conformance"
    )
    assert check["status"] == "error"
    assert "deterministic conformance unavailable" in check["error"]
    assert report["audit_trace"]["mandatory_checks_complete"] is False
    assert _audit_passed({"critique": report}) is None
    stored = session.settings.run_store.get_revision(session.run_id, 1)
    assert stored is not None and stored.audit_passed is None
    assert stored.audit_report["audit_status"] == AuditStatus.ERROR.value
    assert stored.audit_report["findings"] == []


def test_persistence_failure_is_recorded_as_error_and_keeps_intermediate_results(settings, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SOWSPRINT_CLARIFICATION_DB", str(tmp_path / "clarifications.db"))
    session = _session(settings, tmp_path, "pytest-phase57-persistence-error")
    store = session.settings.run_store

    def boom(*args, **kwargs):
        raise RuntimeError("run store unavailable")

    monkeypatch.setattr(store, "save_revision", boom)
    state = _critic_state(session)
    session.nodes.critic_client = _FakeCritic(
        _report(passed=False, quality_score=0.4, summary="A finding remains.",
                findings=[{"category": "ambiguity", "severity": "medium", "location": "1",
                           "description": "The scope is ambiguous.", "remediation": "Clarify."}])
    )
    update = session.nodes.critic(state)
    report = update["critique"]
    assert report["audit_status"] == AuditStatus.ERROR.value
    assert "persistence failed" in report["audit_status_reason"]
    assert report["findings"], "intermediate findings must survive a persistence failure"
    assert report["audit_trace"]["raw_structured_response"]["summary"] == "A finding remains."
    assert report["audit_trace"]["deterministic_checks"]
    # It remains unverified in memory even though the row could not be written.
    assert audit_report_is_complete(report) is False
    assert _audit_passed({"critique": report}) is None


def test_restart_recovery_keeps_a_persisted_audit_and_an_empty_candidate_cannot_wipe_it(settings, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SOWSPRINT_CLARIFICATION_DB", str(tmp_path / "clarifications.db"))
    session = _session(settings, tmp_path, "pytest-phase57-restart")
    state = _critic_state(session)
    session.nodes.critic_client = _FakeCritic(_report())
    update = session.nodes.critic(state)
    assert update["critique"]["audit_status"] == AuditStatus.PASS.value
    store = session.settings.run_store
    stored = store.get_revision(session.run_id, 1)
    assert stored is not None and stored.audit_passed is True

    # Simulate the Phase 5.6B overwrite: candidate persistence with an empty critique. The stored report and
    # verdict must survive.
    empty_state = {
        **state,
        "draft_sow": _minimal_document(),
        "critique": {},
        "stage": "legal",
    }
    session._persist_revision_candidate(empty_state, parent_state=state, status="candidate")
    preserved = store.get_revision(session.run_id, 1)
    assert preserved is not None
    assert preserved.audit_report["audit_status"] == AuditStatus.PASS.value
    assert preserved.audit_report["audit_trace"]["raw_structured_response"]["summary"]
    assert preserved.audit_report["audit_trace"]["deterministic_checks"]
    assert preserved.audit_passed is True

    # "Restart": a fresh store on the same database sees the same audit.
    restarted = RunStore.from_url(f"sqlite:///{tmp_path / 'runs.db'}")
    reloaded = restarted.get_revision(session.run_id, 1)
    assert reloaded is not None
    assert reloaded.audit_report["audit_status"] == AuditStatus.PASS.value
    assert audit_status_of(reloaded.audit_report) is AuditStatus.PASS


def test_missing_report_is_not_a_clean_report() -> None:
    assert audit_status_of(None) is None
    assert audit_report_is_complete(None) is False
    assert audit_passed_value(None) is None
    assert audit_passed_value({"findings": [], "passed": True, "summary": ""}) is None
    assert audit_report_is_complete({"findings": [], "passed": True, "summary": ""}) is False
    error = error_audit_payload("boom", run_id="r", revision=2)
    assert error["audit_status"] == AuditStatus.ERROR.value
    assert error["findings"] is None
    assert error["findings_complete"] is False
    assert audit_passed_value(error) is None


def test_attached_schedules_use_the_schedule_field_and_saved_rows_have_no_false_missing() -> None:
    document = {
        "clauses": [{"number": "1", "heading": "Scope",
                     "body": "See Schedule 2 and Schedule 3.", "citations": []}],
        "schedules": [
            {"schedule": "1", "title": "Milestones"},
            {"schedule": "2", "title": "Roles"},
            {"id": "Schedule 3", "title": "Processing"},
        ],
    }
    assert attached_schedule_ids(document) == ["Schedule 1", "Schedule 2", "Schedule 3"]
    assert missing_schedules(document) == []
    assert schedule_completeness_findings(document) == []


@pytest.mark.skipif(not (Path("data/runs.db").exists() and Path("data/clarifications.db").exists()), reason="saved run data is local and not tracked in CI")
def test_saved_revision_1_and_3_schedules_are_attached_after_the_fix(
    read_only_run_store,
) -> None:
    import pathlib

    root = pathlib.Path(__file__).resolve().parent.parent
    if not (root / "data" / "runs.db").exists():
        pytest.skip("saved run store is not present")
    store = read_only_run_store(root / "data" / "runs.db")
    for number in (1, 3):
        row = store.get_revision("run-0627ffc6a2ac", number)
        assert row is not None
        assert attached_schedule_ids(row.document) == [
            "Schedule 1", "Schedule 2", "Schedule 3", "Schedule 4", "Schedule 5"
        ]
        assert missing_schedules(row.document) == []
        assert schedule_completeness_findings(row.document) == []


def test_missing_appendix_emits_a_valid_blocking_finding() -> None:
    document = {
        "clauses": [{"number": "1", "heading": "Scope", "body": "See Schedule 9.", "citations": []}],
        "schedules": [{"schedule": "1", "title": "Milestones"}],
    }
    findings = schedule_completeness_findings(document)
    assert findings and findings[0]["location"] == "Schedule 9"
    category = FindingCategory(findings[0]["category"])
    assert category is FindingCategory.MISSING_CLAUSE
    assert Severity(findings[0]["severity"]) is Severity.HIGH


def test_every_deterministic_finding_category_and_severity_is_valid() -> None:
    sow = {
        "clauses": [
            {"number": "1", "heading": "Scope", "body": "Milestone M9 is required. See Schedule 9.",
             "citations": []}
        ],
        "payment_schedule": [
            {"name": "M9", "trigger": "Acceptance of M9.", "percentage": 90.0}
        ],
    }
    blueprint = {"milestones": [{"name": "M1"}, {"name": "M2"}]}
    findings = [
        *check_blueprint_conformance(sow, blueprint),
        *schedule_completeness_findings(sow),
    ]
    assert {item["source"] for item in findings} == {
        "deterministic_conformance", "deterministic_completeness"
    }
    for item in findings:
        FindingCategory(item["category"])
        Severity(item["severity"])


@pytest.mark.skipif(not (Path("data/runs.db").exists() and Path("data/clarifications.db").exists()), reason="saved run data is local and not tracked in CI")
def test_plan_uses_all_nine_answers_and_authorises_the_eighth_structured_fields(
    read_only_run_store, read_only_clarification_store
) -> None:
    import pathlib

    root = pathlib.Path(__file__).resolve().parent.parent
    if not (root / "data" / "runs.db").exists():
        pytest.skip("saved run store is not present")
    run_store = read_only_run_store(root / "data" / "runs.db")
    clarification_store = read_only_clarification_store(root / "data" / "clarifications.db")
    plan = build_change_plan_for_run(
        "run-0627ffc6a2ac",
        working_revision=1,
        clarification_store=clarification_store,
        run_store=run_store,
    )
    assert len(plan["answers"]) == 9
    assert "clar-2f49050f177f1b51" in plan["answered_request_ids"]
    assert "clar-0ebadc4b9000ef47" in plan["answered_request_ids"]
    assert {"20", "23"}.issubset(set(plan["allowed_clauses"]))
    assert {"intellectual_property", "termination"}.issubset(set(plan["allowed_fields"]))
    assert plan["intellectual_property_allowed"] and plan["termination_allowed"]
    answer8 = next(
        change for change in plan["clarification_changes"]
        if change["change_id"] == "clar-2f49050f177f1b51"
    )
    assert answer8["allowed_clauses"] == ["20", "23"]
    assert answer8["allowed_fields"] == ["intellectual_property", "termination"]
    answer9 = next(
        change for change in plan["clarification_changes"]
        if change["change_id"] == "clar-0ebadc4b9000ef47"
    )
    assert answer9["allowed_clauses"] == ["4"]
    assert answer9["allowed_fields"] == ["payment_schedule[*].trigger"]
    # Map all nine answers separately.
    assert len(plan["clarification_changes"]) == 9
    assert all(change["answers"] for change in plan["clarification_changes"])

    store = run_store
    parent = store.get_revision("run-0627ffc6a2ac", 1)
    assert parent is not None
    assert target_authorised(plan, parent.document, "intellectual_property")[0] is True
    assert target_authorised(plan, parent.document, "termination")[0] is True
    assert target_authorised(plan, parent.document, "1")[0] is False
    assert target_authorised(plan, parent.document, "15")[0] is False
    assert target_authorised(plan, parent.document, "22")[0] is False


@pytest.mark.skipif(not (Path("data/runs.db").exists() and Path("data/clarifications.db").exists()), reason="saved run data is local and not tracked in CI")
def test_pro_rata_methodology_and_convenience_notice_are_protected_terms(
    read_only_run_store, read_only_clarification_store
) -> None:
    import pathlib

    root = pathlib.Path(__file__).resolve().parent.parent
    if not (root / "data" / "runs.db").exists():
        pytest.skip("saved run store is not present")
    store = read_only_run_store(root / "data" / "runs.db")
    plan = build_change_plan_for_run(
        "run-0627ffc6a2ac",
        working_revision=1,
        clarification_store=read_only_clarification_store(
            root / "data" / "clarifications.db"
        ),
        run_store=store,
    )
    parent = store.get_revision("run-0627ffc6a2ac", 1)
    assert parent is not None
    candidate = copy.deepcopy(parent.document)
    clause = next(item for item in candidate["clauses"] if item["number"] == "23")
    clause["body"] = clause["body"].replace("15 Business Days", "30 Business Days")
    validation = validate_targeted_changes(parent.document, candidate, plan)
    assert validation["ok"] is False
    assert validation["protected_pro_rata_methodology_intact"] is False
    assert any("Business-Day" in reason for reason in validation["reasons"])


def _aligned_document() -> dict[str, Any]:
    return {
        "clauses": [
            {"number": "20", "heading": "Intellectual Property",
             "body": (
                 "On termination for convenience the Customer receives rights in completed deliverables "
                 "meeting their Acceptance Criteria on payment of the pro-rata fee."
             ), "citations": [], "locked": False},
            {"number": "23", "heading": "Termination",
             "body": (
                 "23.3 The Customer may terminate for convenience on 15 Business Days' notice and pay a "
                 "pro-rata amount calculated as story points completed and meeting their Acceptance "
                 "Criteria, divided by the total story points of that milestone, multiplied by that "
                 "milestone's fee. Payment transfers the Clause 20 rights in the completed work."
             ), "citations": [], "locked": False},
        ],
        "intellectual_property": (
            "On termination for convenience, the Customer receives rights in completed deliverables "
            "meeting their Acceptance Criteria on payment of the pro-rata fee."
        ),
        "termination": (
            "Convenience: the Customer terminates on 15 Business Days' notice and receives the Clause 20 "
            "rights in completed work after paying the pro-rata fee."
        ),
        "schedules": [{"schedule": "2", "title": "Roles"}],
    }


def test_consistency_verification_covers_text_fields_appendices_and_pdf() -> None:
    from sowsprint.review.consistency import verify_revision_consistency

    document = _aligned_document()
    pdf_text = (
        "Intellectual Property Termination Intellectual property Termination "
        "Attached schedules Roles"
    )
    result = verify_revision_consistency(document, document, pdf_text=pdf_text)
    assert result["ok"] is True, result["checks"]
    assert result["pdf_checked"] is True
    assert result["missing_schedules"] == []

    inconsistent = copy.deepcopy(document)
    inconsistent["intellectual_property"] = "The Vendor keeps all rights."
    result = verify_revision_consistency(document, inconsistent)
    assert result["ok"] is False
    assert any(
        check["name"] == "alignment:intellectual_property" and not check["ok"]
        for check in result["checks"]
    )


@pytest.mark.skipif(not (Path("data/runs.db").exists() and Path("data/clarifications.db").exists()), reason="saved run data is local and not tracked in CI")
def test_structured_ip_and_termination_edits_apply_only_with_the_eighth_answer(
    read_only_run_store, read_only_clarification_store
) -> None:
    import pathlib

    from sowsprint.agents.targeted import apply_targeted_proposal
    from sowsprint.review.repair import RepairEdit

    root = pathlib.Path(__file__).resolve().parent.parent
    if not (root / "data" / "runs.db").exists():
        pytest.skip("saved run store is not present")
    store = read_only_run_store(root / "data" / "runs.db")
    clarification_store = read_only_clarification_store(root / "data" / "clarifications.db")
    parent = store.get_revision("run-0627ffc6a2ac", 1)
    assert parent is not None
    plan = build_change_plan_for_run(
        "run-0627ffc6a2ac",
        working_revision=1,
        clarification_store=clarification_store,
        run_store=store,
    )
    document = parent.document
    ip_original = (
        "2. Foreground IP. Rights in deliverables created for the Customer vest in the Customer when the "
        "related milestone fee is paid. The Vendor assigns those rights with full title guarantee."
    )
    termination_original = (
        "5. Convenience. The Customer may terminate on 15 Business Days' notice. It pays for accepted "
        "milestones, plus a pro-rata fee for the milestone in progress based on completed story points."
    )
    edits = [
        RepairEdit(
            finding_id="clar-2f49050f177f1b51",
            target_clause_id="intellectual_property",
            original_text=ip_original,
            required_correction="Align the IP summary with the eighth customer decision.",
            proposed_replacement=ip_original
            + " On termination for convenience, payment of the pro-rata fee for completed stories "
            "meeting their Acceptance Criteria transfers the same rights in those deliverables.",
            supporting_evidence="Eighth stored customer answer.",
        ),
        RepairEdit(
            finding_id="clar-2f49050f177f1b51",
            target_clause_id="termination",
            original_text=termination_original,
            required_correction="Align the termination summary with the eighth customer decision.",
            proposed_replacement=termination_original
            + " Payment of the pro-rata fee for completed paid-for stories constitutes full payment for "
            "the Clause 20 rights in those deliverables.",
            supporting_evidence="Eighth stored customer answer.",
        ),
    ]
    application = apply_targeted_proposal(document, edits, plan)
    assert application.ok, (application.validation["reasons"], application.rejected)
    assert application.candidate is not None
    assert application.candidate["intellectual_property"] != document["intellectual_property"]
    assert application.candidate["termination"] != document["termination"]

    seven_ids = [item for item in plan["answered_request_ids"] if item != "clar-2f49050f177f1b51"]
    plan_without_eighth = build_change_plan_for_run(
        "run-0627ffc6a2ac",
        working_revision=1,
        request_ids=seven_ids,
        clarification_store=clarification_store,
        run_store=store,
    )
    allowed, reason = target_authorised(plan_without_eighth, document, "termination")
    assert allowed is False and "clause 23" in reason
