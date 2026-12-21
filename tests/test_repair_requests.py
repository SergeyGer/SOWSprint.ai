"""Capture the requests sent to the repair agents (AI-REPAIR-01 AR-02/AR-03, negative control).

The builders are the boundary where the structured messages reaching the model are assembled; these tests assert
that the critique, the previous draft and the repair instructions are actually present -- and absent when the
request is not a repair.
"""

from __future__ import annotations

from sowsprint.agents.prompts import build_architect_messages, build_legal_messages


def _text(messages) -> str:
    return "\n".join(str(getattr(m, "content", m)) for m in messages)


SCOPE = {"project_title": "Operations Analytics Dashboard", "customer": "Nordwind Logistics GmbH"}
CRITIQUE = {
    "passed": False,
    "findings": [{"description": "FINDING-SCOPE-DRIFT-XYZ", "severity": "high"}],
    "repair_instructions": ["INSTRUCTION-FIX-MILESTONE-ABC"],
}
DRAFT = {"title": "DRAFT-TITLE-PREVIOUS-123", "revision": 1}


def test_legal_repair_request_carries_the_critique_and_the_previous_draft() -> None:
    text = _text(build_legal_messages(SCOPE, None, "EVIDENCE-PASSAGE-1", "EU", critique=CRITIQUE,
                                      previous_draft=DRAFT))
    assert "FINDING-SCOPE-DRIFT-XYZ" in text
    assert "INSTRUCTION-FIX-MILESTONE-ABC" in text
    assert "DRAFT-TITLE-PREVIOUS-123" in text
    assert "revise" in text.lower() or "previous" in text.lower()


def test_a_normal_legal_request_does_not_carry_a_critique_or_previous_draft() -> None:
    text = _text(build_legal_messages(SCOPE, None, "EVIDENCE-PASSAGE-1", "EU"))
    assert "FINDING-SCOPE-DRIFT-XYZ" not in text
    assert "DRAFT-TITLE-PREVIOUS-123" not in text


def test_architect_repair_request_carries_the_instructions() -> None:
    repaired = _text(build_architect_messages(SCOPE, repair_instructions=["INSTRUCTION-FIX-DEPENDENCY-ABC"]))
    assert "INSTRUCTION-FIX-DEPENDENCY-ABC" in repaired
    normal = _text(build_architect_messages(SCOPE))
    assert "INSTRUCTION-FIX-DEPENDENCY-ABC" not in normal


def _f(target: str = "legal", severity: str = "high") -> list[dict]:
    return [{"severity": severity, "target_node": target}]


def test_unchanged_candidate_stops_after_the_first_response() -> None:
    from sowsprint.agents.nodes import _repair_decision

    target, history = _repair_decision(findings=_f(), passed=False, assessments=1, limit=3,
                                       current_digest="digest-A", history=[])
    assert target == "legal" and history == ["digest-A"]
    target, history = _repair_decision(findings=_f(), passed=False, assessments=2, limit=3,
                                       current_digest="digest-A", history=history)
    assert target == "", "an unchanged candidate must stop the cycle"
    assert history == ["digest-A", "digest-A"]


def test_an_a_b_a_cycle_is_detected() -> None:
    from sowsprint.agents.nodes import _repair_decision

    target, history = _repair_decision(findings=_f(), passed=False, assessments=1, limit=3,
                                       current_digest="A", history=[])
    assert target == "legal"
    target, history = _repair_decision(findings=_f(target="architect", severity="high"), passed=False,
                                       assessments=2, limit=3, current_digest="B", history=history)
    assert target == "architect"
    target, history = _repair_decision(findings=_f(), passed=False, assessments=3, limit=3,
                                       current_digest="A", history=history)
    assert target == "", "returning to an already assessed draft must stop the cycle"


def test_retry_limits_allow_at_most_0_1_and_3_corrections() -> None:
    from sowsprint.agents.nodes import _repair_decision

    for limit, corrections in ((0, 0), (1, 1), (3, 3)):
        allowed = 0
        for assessment in range(1, 6):
            target, _ = _repair_decision(findings=_f(), passed=False, assessments=assessment, limit=limit,
                                         current_digest=f"digest-{assessment}", history=[])
            allowed += bool(target)
        assert allowed == corrections, f"limit {limit} permitted {allowed} corrections"


def test_a_passing_audit_never_requests_a_correction() -> None:
    from sowsprint.agents.nodes import _repair_decision

    target, _ = _repair_decision(findings=_f(), passed=True, assessments=1, limit=3,
                                 current_digest="A", history=[])
    assert target == ""


def test_audit_id_is_stable_for_the_same_revision_content_and_changes_with_it() -> None:
    from sowsprint.agents.nodes import _audit_id

    base = {
        "sow": {"title": "Operations Analytics Dashboard", "revision": 1},
        "backlog": {"milestones": ["M1"]},
        "calls": [{"tool": "create_jira_project"}],
        "destinations": ["jira"],
        "version": 1,
    }
    first = _audit_id(**base)
    assert first == _audit_id(**base), "the same content and revision must produce the same audit id"
    assert first.startswith("audit-") and len(first) == 22
    assert _audit_id(**{**base, "version": 2}) != first, "a new revision must get a new audit id"
    assert _audit_id(**{**base, "sow": {"title": "Changed", "revision": 1}}) != first
    assert _audit_id(**{**base, "destinations": ["jira", "notion"]}) != first
    assert _audit_id(**{**base, "calls": []}) != first


def test_architect_repair_request_carries_the_previous_plan() -> None:
    text = _text(build_architect_messages(SCOPE, repair_instructions=["Reorder M2 and M3."],
                                        previous_plan={"milestones": [{"name": "M1"}, {"name": "PREV-PLAN-MARKER"}]}))
    assert "previous_plan" in text and "PREV-PLAN-MARKER" in text
    assert "Reorder M2 and M3." in text


def test_the_repair_prompt_carries_the_draft_critique_and_targeted_edit_instruction() -> None:
    from sowsprint.agents.prompts import build_repair_messages

    text = _text(build_repair_messages(SCOPE, None, "EVIDENCE-1", "EU", CRITIQUE, DRAFT))
    assert "FINDING-SCOPE-DRIFT-XYZ" in text and "INSTRUCTION-FIX-MILESTONE-ABC" in text
    assert "DRAFT-TITLE-PREVIOUS-123" in text
    assert "targeted" in text.lower() and "structural_rework_required" in text


def test_a_repair_proposal_parses_the_structured_edits() -> None:
    from sowsprint.models import RepairProposal

    proposal = RepairProposal.model_validate({
        "edits": [{
            "finding_id": "F-1", "target_clause_id": "3.1", "original_text": "M5",
            "required_correction": "keep four milestones", "proposed_replacement": "M4",
            "supporting_evidence": "blueprint M1-M4",
        }],
        "structural_rework_required": False, "structural_rework_reason": "",
    })
    assert len(proposal.edits) == 1 and proposal.edits[0].finding_id == "F-1"
    assert proposal.structural_rework_required is False


def test_the_repair_prompt_lists_the_only_allowed_clause_ids() -> None:
    from sowsprint.agents.prompts import build_repair_messages

    draft = {"title": "T", "clauses": [{"number": "3.1", "body": "A"}, {"number": "9.1", "body": "B"}]}
    text = _text(build_repair_messages(SCOPE, None, "EVIDENCE-1", "EU", CRITIQUE, draft))
    assert "allowed_clause_ids" in text and "3.1" in text and "9.1" in text
    assert "never invent" in text.lower()


def test_the_citation_prompt_lists_ungrounded_clauses_and_only_real_sources() -> None:
    from sowsprint.agents.prompts import build_citation_messages
    from sowsprint.models import CitationProposal

    evidence = "[1] GDPR Art. 5 (jurisdiction=EU) id=gdpr-5\nPersonal data shall be processed lawfully."
    draft = {"title": "T", "clauses": [{"number": "1", "heading": "Data", "body": "Personal data is processed lawfully.",
                                        "citations": []}]}
    messages = build_citation_messages(draft, [{"number": "1", "heading": "Data", "body": "Personal data is processed lawfully."}], evidence)
    text = _text(messages)
    assert "clauses_without_support" in text and "gdpr-5" in text
    assert "unresolved_clause_ids" in text and "never invent" in text.lower()
    proposal = CitationProposal.model_validate({
        "edits": [{"finding_id": "F-1", "target_clause_id": "1", "claim_text": "Personal data is processed lawfully.",
                   "source_ids": ["gdpr-5"], "support_text": "processed lawfully", "required_correction": "add"}],
        "unresolved_clause_ids": ["2"],
    })
    assert proposal.edits[0].source_ids == ["gdpr-5"] and proposal.unresolved_clause_ids == ["2"]
