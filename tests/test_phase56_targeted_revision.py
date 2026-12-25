"""Structured targeted revision: deterministic application, validation ordering and acceptance (Phase 5.6A)."""

from __future__ import annotations

import copy

from sowsprint.agents import ScopingSession
from sowsprint.agents.nodes import _snapshot
from sowsprint.agents.targeted import apply_targeted_proposal
from sowsprint.models import RepairProposal
from sowsprint.review.acceptance import select_revision
from sowsprint.review.change_plan import (
    build_change_plan,
    commercial_terms_intact_for_plan,
    validate_targeted_changes,
)
from sowsprint.review.clarification_workflow import ClarificationRequest
from sowsprint.review.commercial_terms import commercial_terms_report
from sowsprint.review.repair import RepairEdit
from sowsprint.telemetry import tracker

BRIEF = """# Test Platform
Build a React dashboard for 200 warehouse staff.
Our goal is faster monthly reporting for operations.
Delivery in 8 weeks. Integrate with SAP for shipment events.
Success means 20 percent faster reporting. Budget: EUR 50k."""

PARENT = {
    "clauses": [
        {"number": "1", "heading": "Definitions", "body": "Defined terms apply.", "locked": False},
        {"number": "3", "heading": "Delivery", "body": "3.2 Each story passes. 3.3 For M3 and M5 only two capabilities.",
         "locked": False},
        {"number": "6", "heading": "Acceptance", "body": "6.4 Deemed acceptance. 6.5 Business use means acceptance.",
         "locked": False},
        {"number": "10", "heading": "Data Protection", "body": "10.1 Processor duties apply.", "locked": False},
        {"number": "15", "heading": "AI Act", "body": "15.6 The production gate applies.", "locked": False},
        {"number": "22", "heading": "Liability", "body": "22.1 Liability is capped.", "locked": False},
    ],
    "payment_schedule": [
        {"name": "M1", "trigger": "Acceptance of M1 under Clause 6.", "percentage": 15.0, "amount_usd": 18000.0},
        {"name": "Report", "trigger": "Delivery of the report under Clause 3.", "percentage": 5.0, "amount_usd": 6000.0},
    ],
    "acceptance_process": "Deemed acceptance after 10 Business Days.",
    "total_value_usd": 120000.0,
    "currency": "EUR",
}


def _request(location: str = "3, 6 and payment_schedule", **overrides):
    values = {
        "request_id": "clar-test",
        "run_id": "run-test",
        "finding_key": "x :: y",
        "category": "missing_commercial_or_organisational_data",
        "location": location,
        "question": "q",
        "why": "w",
        "status": "answered",
        "answer": "Satisfaction of all material criteria is required. Payment triggers shall align with Clauses 3 and 6.",
        "source_revision": 1,
    }
    values.update(overrides)
    return ClarificationRequest(**values)


def _plan(parent=PARENT):
    return build_change_plan(
        run_id="run-test",
        working_revision=1,
        requests=[_request()],
        findings=[
            {"finding_id": "F-A", "location": "3", "description": "d", "remediation": "Amend 3.3",
             "severity": "medium", "category": "ambiguity"},
            {"finding_id": "F-B", "location": "6", "description": "e", "remediation": "Amend 6.5",
             "severity": "high", "category": "commercial_risk"},
        ],
        parent_document=parent,
    )


def _edit(target: str, original: str, replacement: str, finding: str = "F-A") -> RepairEdit:
    return RepairEdit(
        finding_id=finding,
        target_clause_id=target,
        original_text=original,
        required_correction="Apply the authorised clarification.",
        proposed_replacement=replacement,
        supporting_evidence="Stored customer answer.",
    )


def test_allowed_clause_and_trigger_edits_apply_and_other_clauses_stay_byte_identical() -> None:
    plan = _plan()
    edits = [
        _edit("3", "For M3 and M5 only two capabilities.", "Only the post-go-live targets are excluded; all other criteria apply."),
        _edit("6", "Business use means acceptance.", "Business use of one deliverable does not mean acceptance.", "F-B"),
        _edit("payment_schedule[0].trigger", "Acceptance of M1 under Clause 6.",
              "Acceptance of M1 under Clause 6 after all mandatory deliverables.", "F-B"),
        _edit("payment_schedule[1].trigger", "Delivery of the report under Clause 3.",
              "Delivery of the compliant report under Clause 3.", "F-A"),
        _edit("acceptance_process", "Deemed acceptance after 10 Business Days.",
              "Deemed acceptance only after completion and review.", "F-B"),
    ]
    application = apply_targeted_proposal(PARENT, edits, plan)
    assert application.ok, (application.validation["reasons"], application.rejected)
    candidate = application.candidate
    assert candidate is not None
    assert "Only the post-go-live targets are excluded" in candidate["clauses"][1]["body"]
    assert "Business use of one deliverable" in candidate["clauses"][2]["body"]
    assert candidate["payment_schedule"][0]["trigger"].startswith("Acceptance of M1 under Clause 6 after")
    assert candidate["payment_schedule"][1]["trigger"].startswith("Delivery of the compliant report")
    assert candidate["acceptance_process"].startswith("Deemed acceptance only")
    # Clause 1, 10, 15 and 22 are untouched, byte-for-byte.
    for number in ("1", "10", "15", "22"):
        before = next(c for c in PARENT["clauses"] if c["number"] == number)
        after = next(c for c in candidate["clauses"] if c["number"] == number)
        assert after == before
    # Payment amounts/percentages/names are untouched.
    for index, item in enumerate(PARENT["payment_schedule"]):
        for field in ("name", "percentage", "amount_usd"):
            assert candidate["payment_schedule"][index][field] == item[field]


def test_an_edit_to_clause_15_is_rejected_before_application() -> None:
    plan = _plan()
    application = apply_targeted_proposal(
        PARENT, [_edit("15", "15.6 The production gate applies.", "15.6 A changed gate.", "F-4")], plan
    )
    assert application.ok is False
    assert application.candidate is None
    assert application.applied == ()
    assert any(item.edit.target_clause_id == "15" for item in application.rejected)
    assert any("forbidden" in item.reason for item in application.rejected if item.edit.target_clause_id == "15")


def test_payment_amount_change_is_rejected_by_the_plan_validator() -> None:
    plan = _plan()
    candidate = copy.deepcopy(PARENT)
    candidate["payment_schedule"][0]["amount_usd"] = 1.0
    validation = validate_targeted_changes(PARENT, candidate, plan)
    assert validation["ok"] is False
    assert any("amount_usd" in reason for reason in validation["reasons"])


def test_an_atomic_group_with_one_bad_edit_is_not_partially_applied() -> None:
    plan = _plan()
    # First edit is valid, second names text that is absent from clause 3: the whole clause-3 group must fail.
    application = apply_targeted_proposal(
        PARENT,
        [
            _edit("3", "For M3 and M5 only two capabilities.", "A valid replacement."),
            _edit("3", "NOT PRESENT IN CLAUSE 3", "A second replacement."),
        ],
        plan,
    )
    assert application.candidate is None
    assert application.applied == ()
    assert len(application.rejected) == 2
    # A valid independent clause-6 group still survives when a different group is bad.
    mixed = apply_targeted_proposal(
        PARENT,
        [
            _edit("3", "NOT PRESENT IN CLAUSE 3", "bad"),
            _edit("6", "Business use means acceptance.", "Business use does not mean acceptance.", "F-B"),
        ],
        plan,
    )
    assert mixed.candidate is not None
    assert "Business use does not mean acceptance" in mixed.candidate["clauses"][2]["body"]
    assert mixed.candidate["clauses"][1] == PARENT["clauses"][1]


def test_a_malformed_edit_poisons_its_atomic_group() -> None:
    plan = _plan()
    raw = [
        {
            "finding_id": "F-A",
            "target_clause_id": "3",
            "original_text": "For M3 and M5 only two capabilities.",
            "required_correction": "Apply the clarification.",
            "proposed_replacement": "A valid replacement.",
            "supporting_evidence": "Stored answer.",
        },
        {
            "finding_id": "F-A",
            "target_clause_id": "3",
            "original_text": "For M3 and M5 only two capabilities.",
            "required_correction": "Missing supporting evidence.",
            "proposed_replacement": "Another replacement.",
            "supporting_evidence": "   ",
        },
    ]
    application = apply_targeted_proposal(PARENT, raw, plan)
    assert application.candidate is None
    assert application.applied == ()
    assert len(application.rejected) == 2


def test_acceptance_rejects_an_unauthorised_commercial_change() -> None:
    plan = _plan()
    candidate = copy.deepcopy(PARENT)
    candidate["clauses"][5]["body"] = "22.1 Liability is unlimited."
    commercial = commercial_terms_report(PARENT, candidate)
    assert commercial["intact"] is False
    assert commercial_terms_intact_for_plan(PARENT, candidate, plan) is False
    selection = select_revision(
        parent_document=PARENT,
        parent_critique={"passed": False, "findings": [{"location": "22", "description": "cap"}]},
        candidate_document=candidate,
        candidate_critique={
            "passed": True,
            "quality_score": 1.0,
            "grounding_ratio": 1.0,
            "hallucination_score": 0.0,
            "summary": "fresh audit with no findings",
            "findings": [],
            "degraded": False,
        },
        protected_terms_intact=commercial_terms_intact_for_plan(PARENT, candidate, plan),
    )
    assert selection.candidate_accepted is False
    assert selection.current_document == PARENT


def _isolated_settings(settings, tmp_path):
    return settings.model_copy(
        update={
            "state_store_url": f"sqlite:///{tmp_path / 'runs.db'}",
            "checkpoint_url": f"sqlite:///{tmp_path / 'checkpoints.db'}",
        }
    )


def _session(settings, mini_pipeline, tmp_path, sid: str) -> ScopingSession:
    tracker.drop_ledger(sid)
    session = ScopingSession(
        sid, settings=_isolated_settings(settings, tmp_path), pipeline=mini_pipeline
    )
    session.start(BRIEF, jurisdiction="EU")
    return session


def _fake_legal(session, edits: list[RepairEdit]):
    calls = []

    class _Response:
        provider = "stub"
        model = "stub"
        total_tokens = 0
        cost_usd = 0.0

        def __init__(self, parsed):
            self.parsed = parsed

    def complete(messages, **kwargs):
        calls.append(kwargs.get("schema"))
        return _Response(RepairProposal(edits=[edit.__dict__ for edit in edits]))

    session.nodes.client.complete = complete
    return calls


def _fresh_pass(_state):
    return {
        "critique": {
            "passed": True,
            "quality_score": 1.0,
            "grounding_ratio": 1.0,
            "hallucination_score": 0.0,
            "summary": "Fresh audit of the targeted candidate: PASS.",
            "findings": [],
            "degraded": False,
        },
        "events": [],
    }


def _plan_for_session(session, location="2"):
    parent = dict(session.state)["draft_sow"]
    baseline = session.working_revision_number
    request = ClarificationRequest(
        request_id="clar-session",
        run_id=session.run_id,
        finding_key="2 :: test",
        category="missing_commercial_or_organisational_data",
        location=location,
        question="q",
        why="w",
        status="answered",
        answer="Clause 2 shall reflect the agreed blueprint scope.",
        source_revision=baseline,
    )
    plan = build_change_plan(
        run_id=session.run_id,
        working_revision=baseline,
        requests=[request],
        findings=list((dict(session.state).get("critique") or {}).get("findings") or []),
        parent_document=parent,
    )
    return plan, parent, baseline


def test_accepted_targeted_revision_updates_working_state_and_restore(settings, mini_pipeline, tmp_path) -> None:
    session = _session(settings, mini_pipeline, tmp_path, "pytest-targeted-accepted")
    store, run_id = session.settings.run_store, session.run_id
    plan, parent, baseline = _plan_for_session(session)
    clause = next(item for item in parent["clauses"] if item["number"] == "2")
    edits = [
        _edit(
            "2",
            clause["body"],
            clause["body"] + " Clarified under the stored customer answer.",
            "clar-session",
        )
    ]
    legal_calls = _fake_legal(session, edits)
    critic_calls = []

    def critic(state):
        critic_calls.append(state)
        return _fresh_pass(state)

    session.nodes.critic = critic
    events = list(
        session.revise_targeted(
            plan, clarification_request_ids=["clar-session"], repair_citations=False
        )
    )
    assert events, "the targeted revision should emit a revision event"
    assert critic_calls, "the accepted path must run one fresh audit"
    assert legal_calls and legal_calls[0] is RepairProposal, "Legal must be called with RepairProposal, not SOWDocument"
    after = baseline + 1
    row = store.get_revision(run_id, after)
    parent_row = store.get_revision(run_id, baseline)
    assert row is not None and row.status == "accepted"
    assert parent_row is not None
    assert row.parent_number == parent_row.number
    assert row.parent_digest == parent_row.snapshot_hash
    assert row.parent_audit_id == parent_row.audit_id
    assert session.working_revision_number == after
    assert int(session.last_outcome.sow.revision) == after - 1
    assert session.last_outcome.sow.model_dump(mode="json") == row.document
    assert _snapshot(session.state).digest == row.snapshot_hash
    assert session.last_outcome.critique is not None and session.last_outcome.critique.passed is True

    restored = ScopingSession.restore(
        run_id,
        settings=session.settings,
        pipeline=mini_pipeline,
        session_id="pytest-targeted-accepted-restored",
    )
    assert restored.working_revision_number == after
    assert dict(restored.state)["draft_sow"] == row.document


def test_unauthorised_clause_15_is_rejected_before_the_critic_call(settings, mini_pipeline, tmp_path) -> None:
    session = _session(settings, mini_pipeline, tmp_path, "pytest-targeted-forbidden")
    store, run_id = session.settings.run_store, session.run_id
    plan, parent, baseline = _plan_for_session(session)
    latest = store.latest_revision_number(run_id)
    clause = next(item for item in parent["clauses"] if item["number"] == "15")
    edits = [_edit("15", clause["body"], clause["body"] + " Unauthorised change.", "F-4")]
    _fake_legal(session, edits)
    critic_calls = []

    def critic(state):
        critic_calls.append(state)
        return _fresh_pass(state)

    session.nodes.critic = critic
    events = list(
        session.revise_targeted(
            plan, clarification_request_ids=["clar-session"], repair_citations=False
        )
    )
    assert events == []
    assert critic_calls == [], "no paid Critic call may happen after an unauthorised target"
    assert store.latest_revision_number(run_id) == latest
    assert session.working_revision_number == baseline
    assert dict(session.state)["draft_sow"] == parent


def test_rejected_targeted_candidate_stays_rejected_and_working_stays_on_the_parent(settings, mini_pipeline, tmp_path) -> None:
    session = _session(settings, mini_pipeline, tmp_path, "pytest-targeted-rejected")
    store, run_id = session.settings.run_store, session.run_id
    plan, parent, baseline = _plan_for_session(session)
    clause = next(item for item in parent["clauses"] if item["number"] == "2")
    edits = [
        _edit(
            "2",
            clause["body"],
            clause["body"] + " Clarified, but the fresh audit still finds the same defect.",
            "clar-session",
        )
    ]
    _fake_legal(session, edits)
    parent_findings = list((dict(session.state).get("critique") or {}).get("findings") or [])

    def critic(_state):
        return {
            "critique": {
                "passed": False,
                "quality_score": 0.4,
                "grounding_ratio": 1.0,
                "hallucination_score": 0.0,
                "summary": "Fresh audit: the same defect persists.",
                "findings": parent_findings,
                "degraded": False,
            },
            "events": [],
        }

    session.nodes.critic = critic
    for _event in session.revise_targeted(
        plan, clarification_request_ids=["clar-session"], repair_citations=False
    ):
        pass
    after = baseline + 1
    row = store.get_revision(run_id, after)
    assert row is not None and row.status == "rejected"
    assert session.working_revision_number == baseline
    assert session.last_outcome.sow.model_dump(mode="json") == parent
    assert "revision_rejected_reason" in dict(session.state)
    restored = ScopingSession.restore(
        run_id,
        settings=session.settings,
        pipeline=mini_pipeline,
        session_id="pytest-targeted-rejected-restored",
    )
    assert restored.working_revision_number == baseline


def test_empty_summary_fresh_audit_is_persisted_with_findings_not_discarded(
    settings, mini_pipeline, tmp_path
) -> None:
    session = _session(settings, mini_pipeline, tmp_path, "pytest-targeted-empty-summary")
    store, run_id = session.settings.run_store, session.run_id
    plan, parent, baseline = _plan_for_session(session)
    clause = next(item for item in parent["clauses"] if item["number"] == "2")
    edits = [_edit("2", clause["body"], clause["body"] + " Clarified scope.", "clar-session")]
    _fake_legal(session, edits)

    def critic(_state):
        return {
            "critique": {
                "passed": True,
                "quality_score": 0.9,
                "grounding_ratio": 1.0,
                "hallucination_score": 0.0,
                "summary": "",
                "findings": [
                    {
                        "category": "ambiguity",
                        "severity": "low",
                        "location": "2",
                        "description": "A residual ambiguity remains.",
                        "remediation": "Clarify the wording.",
                    }
                ],
                "degraded": False,
                "audit_status": "INCOMPLETE",
                "audit_status_reason": "the Critic returned no summary",
            },
            "events": [],
        }

    session.nodes.critic = critic
    events = list(
        session.revise_targeted(
            plan, clarification_request_ids=["clar-session"], repair_citations=False
        )
    )
    assert events
    row = store.get_revision(run_id, baseline + 1)
    assert row is not None and row.status == "rejected"
    assert row.audit_report["audit_status"] == "INCOMPLETE"
    assert row.audit_report["findings"], "intermediate findings must survive an incomplete report"
    assert row.audit_report["summary"] == ""
    assert row.audit_passed is None
    assert session.working_revision_number == baseline
    assert session.last_outcome.critique is not None
    assert session.last_outcome.critique.passed is False


def test_targeted_critic_failure_records_an_explicit_error_report(
    settings, mini_pipeline, tmp_path
) -> None:
    session = _session(settings, mini_pipeline, tmp_path, "pytest-targeted-critic-error")
    store, run_id = session.settings.run_store, session.run_id
    plan, parent, baseline = _plan_for_session(session)
    clause = next(item for item in parent["clauses"] if item["number"] == "2")
    edits = [_edit("2", clause["body"], clause["body"] + " Clarified scope.", "clar-session")]
    _fake_legal(session, edits)

    def critic(_state):
        raise RuntimeError("Critic transport unavailable")

    session.nodes.critic = critic
    list(session.revise_targeted(plan, clarification_request_ids=["clar-session"], repair_citations=False))
    row = store.get_revision(run_id, baseline + 1)
    assert row is not None and row.status == "rejected"
    assert row.audit_passed is None
    assert row.audit_report["audit_status"] == "ERROR"
    assert row.audit_report["findings"] is None
    assert row.audit_report["findings_complete"] is False
    assert "Critic transport unavailable" in row.audit_report["audit_error"]
    assert session.working_revision_number == baseline
