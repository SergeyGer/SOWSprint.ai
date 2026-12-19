"""Reference scenarios for correction and candidate acceptance (AI-REPAIR-01 AR-01, AR-04, AR-05).

These compose the deterministic pieces: the repair decision, structured targeted repair with per-finding
verification, blueprint conformance checks and Candidate Acceptance. No model service is involved.
"""

from __future__ import annotations

from sowsprint.agents.nodes import _repair_decision
from sowsprint.review.acceptance import evaluate_candidate
from sowsprint.review.conformance import check_blueprint_conformance
from sowsprint.review.repair import RepairEdit, apply_edits

BLUEPRINT = {"milestones": [{"name": "M1 Discovery"}, {"name": "M2 Integration"},
                            {"name": "M3 Dashboard"}, {"name": "M4 Handover"}]}
PARENT = {
    "clauses": [
        {"number": "3.1", "heading": "Delivery", "body": "Delivery ends with milestone M5 after handover.",
         "locked": False},
        {"number": "5.2", "heading": "Acceptance", "body": "M4 acceptance includes the ten-day refresh proof.",
         "locked": False},
        {"number": "7.2", "heading": "Liability", "body": "Liability is capped at the contract value.",
         "locked": True},
    ]
}
# AR-01: an initial audit that passes requests no correction.
PASSING_AUDIT = {"passed": True, "findings": []}


def test_ar01_a_passing_initial_audit_requests_no_correction_and_no_edit() -> None:
    target, history = _repair_decision(findings=PASSING_AUDIT["findings"], passed=True, assessments=1, limit=3,
                                       current_digest="draft-A", history=[])
    assert target == ""
    assert history == ["draft-A"]


def test_ar04_a_structured_edit_removes_the_m5_defect_without_touching_other_clauses() -> None:
    parent_findings = check_blueprint_conformance(PARENT, BLUEPRINT)
    assert any("M5" in f["description"] for f in parent_findings), "fixture must start with the M5 defect"

    edit = RepairEdit(
        finding_id="F-1",
        target_clause_id="3.1",
        original_text="Delivery ends with milestone M5 after handover.",
        required_correction="There are four milestones M1-M4; the handover obligation belongs to M4.",
        proposed_replacement="Delivery ends with milestone M4; the ten-day refresh proof is part of M4.",
        supporting_evidence="Approved blueprint defines M1, M2, M3 and M4 only.",
    )
    candidate, verifications = apply_edits(PARENT, [edit])
    assert [v.verified for v in verifications] == [True], "the targeted edit must be verified"
    assert candidate["clauses"][1:] == PARENT["clauses"][1:], "unrelated and locked clauses are unchanged"

    candidate_findings = check_blueprint_conformance(candidate, BLUEPRINT)
    assert not any("M5" in f["description"] for f in candidate_findings), "the specific defect must be gone"

    decision = evaluate_candidate(parent=parent_findings, candidate=candidate_findings,
                                  fresh_audit_complete=True, audit_passed=not candidate_findings,
                                  protected_terms_intact=True)
    assert decision.accepted and decision.removed, "removing the concrete defect with a fresh audit is accepted"


def test_ar05_a_candidate_that_adds_a_new_blocker_is_rejected_and_the_parent_stays() -> None:
    parent_findings = check_blueprint_conformance(PARENT, BLUEPRINT)
    candidate = {**PARENT, "clauses": [dict(c) for c in PARENT["clauses"]]}
    candidate["clauses"][0]["body"] = "Delivery ends with milestone M4; a further milestone M6 is added."
    candidate_findings = check_blueprint_conformance(candidate, BLUEPRINT)
    decision = evaluate_candidate(parent=parent_findings, candidate=candidate_findings,
                                  fresh_audit_complete=True, audit_passed=False,
                                  protected_terms_intact=True)
    assert not decision.accepted
    assert decision.new_blockers, "the new M5 blocker must be recorded"
    assert any("M6" in item for item in decision.new_blockers)
    # the caller keeps the parent: the rejected candidate does not become the working revision
    assert PARENT["clauses"][0]["body"] == "Delivery ends with milestone M5 after handover.", "parent unchanged"
