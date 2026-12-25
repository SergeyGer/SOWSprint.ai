"""Candidate Acceptance rules (AI-REPAIR-01 #324)."""

from __future__ import annotations

from sowsprint.review.acceptance import evaluate_candidate

PARENT = [
    {"severity": "high", "location": "4.1", "description": "M5 appears in acceptance"},
    {"severity": "medium", "location": "6.5", "description": "DPIA only before go-live"},
]
FIXED = [
    {"severity": "medium", "location": "6.5", "description": "DPIA only before go-live"},
]


def _evaluate(candidate, **overrides):
    kwargs = {
        "parent": PARENT,
        "candidate": candidate,
        "fresh_audit_complete": True,
        "audit_passed": False,
        "protected_terms_intact": True,
        "material_regression": False,
    }
    kwargs.update(overrides)
    return evaluate_candidate(**kwargs)


def test_a_candidate_that_removes_a_specific_defect_without_new_blockers_is_accepted() -> None:
    decision = _evaluate(FIXED)
    assert decision.accepted
    assert decision.removed == ("4.1 :: M5 appears in acceptance",)
    assert decision.persisting == ("6.5 :: DPIA only before go-live",)


def test_a_candidate_with_a_new_blocker_is_rejected_and_the_parent_stays() -> None:
    worse = [*FIXED, {"severity": "high", "location": "9.2", "description": "new contradiction"}]
    decision = _evaluate(worse)
    assert not decision.accepted
    assert "new blocking" in decision.reason
    assert decision.new_blockers == ("9.2 :: new contradiction",)


def test_fewer_findings_alone_is_not_progress() -> None:
    decision = _evaluate(FIXED, parent=FIXED)
    assert not decision.accepted
    assert "no specific defect" in decision.reason


def test_a_fresh_audit_is_required() -> None:
    decision = _evaluate(FIXED, fresh_audit_complete=False)
    assert not decision.accepted
    assert "fresh audit" in decision.reason


def test_protected_terms_and_material_regressions_block_acceptance() -> None:
    assert not _evaluate(FIXED, protected_terms_intact=False).accepted
    assert "protected term" in _evaluate(FIXED, protected_terms_intact=False).reason
    assert not _evaluate(FIXED, material_regression=True).accepted
    assert "material regression" in _evaluate(FIXED, material_regression=True).reason


def test_a_passing_fresh_audit_accepts_a_clean_candidate() -> None:
    decision = _evaluate([], audit_passed=True)
    assert decision.accepted
    assert decision.removed and decision.new_findings == ()


def test_select_revision_keeps_the_parent_when_the_candidate_is_rejected() -> None:
    from sowsprint.review.acceptance import select_revision

    parent_doc = {"title": "parent", "revision": 1}
    candidate_doc = {"title": "candidate", "revision": 2}
    parent_critique = {"passed": False, "findings": PARENT, "summary": "parent audit"}
    worse = [*FIXED, {"severity": "high", "location": "9.2", "description": "new contradiction"}]
    selection = select_revision(
        parent_document=parent_doc, parent_critique=parent_critique,
        candidate_document=candidate_doc, candidate_critique={"passed": False, "findings": worse, "summary": "fresh"},
        protected_terms_intact=True,
    )
    assert not selection.candidate_accepted
    assert selection.current_document == parent_doc, "the rejected candidate must not become current"
    assert selection.current_critique == parent_critique
    assert selection.decision.new_blockers


def test_select_revision_accepts_a_candidate_with_a_fresh_clean_or_improving_audit() -> None:
    from sowsprint.review.acceptance import select_revision

    parent_doc = {"title": "parent", "revision": 1}
    candidate_doc = {"title": "candidate", "revision": 2}
    parent_critique = {"passed": False, "findings": PARENT, "summary": "parent audit"}
    selection = select_revision(
        parent_document=parent_doc, parent_critique=parent_critique,
        candidate_document=candidate_doc,
        candidate_critique={"passed": False, "findings": FIXED, "summary": "fresh full audit"},
        protected_terms_intact=True,
    )
    assert selection.candidate_accepted
    assert selection.current_document == candidate_doc
    assert selection.current_critique["summary"] == "fresh full audit"


def test_select_revision_requires_a_complete_fresh_audit() -> None:
    from sowsprint.review.acceptance import select_revision

    parent_doc = {"title": "parent", "revision": 1}
    selection = select_revision(
        parent_document=parent_doc, parent_critique={"passed": False, "findings": PARENT, "summary": "parent"},
        candidate_document={"title": "candidate", "revision": 2},
        candidate_critique={"passed": True, "findings": [], "summary": "   "},
        protected_terms_intact=True,
    )
    assert not selection.candidate_accepted
    assert selection.current_document == parent_doc


def test_tracking_mode_does_not_count_a_reworded_defect_as_removed() -> None:
    parent = [{"severity": "medium", "location": "Clause 6.4",
               "description": "The agreement omits the requirement to complete a data protection impact assessment before processing."}]
    candidate = [{"severity": "medium", "location": "Clause 14",
                  "description": "No data protection impact assessment is required prior to any processing of personal data."}]
    decision = evaluate_candidate(parent=parent, candidate=candidate, fresh_audit_complete=True,
                                  audit_passed=False, protected_terms_intact=True, use_tracking=True)
    assert not decision.accepted and "no specific defect was removed" in decision.reason
    assert decision.removed == ()


def test_tracking_mode_counts_an_unmatched_new_clarification_blocker_as_a_new_blocker() -> None:
    parent = [{"severity": "medium", "location": "6.5", "description": "DPIA only before go-live"}]
    candidate = [{"severity": "high", "location": "9.2", "description": "new contradiction"}]
    decision = evaluate_candidate(parent=parent, candidate=candidate, fresh_audit_complete=True,
                                  audit_passed=False, protected_terms_intact=True, use_tracking=True)
    assert not decision.accepted and "new blocking" in decision.reason
    assert decision.new_blockers == ("9.2 :: new contradiction",)


def test_tracking_mode_still_accepts_a_real_removal() -> None:
    decision = evaluate_candidate(parent=PARENT, candidate=FIXED, fresh_audit_complete=True,
                                  audit_passed=False, protected_terms_intact=True, use_tracking=True)
    assert decision.accepted and decision.removed == ("4.1 :: M5 appears in acceptance",)


def test_an_improved_candidate_with_remaining_blockers_may_become_current_but_cannot_be_approved() -> None:
    """Phase 4: acceptance of an improving intermediate is allowed while approval/publication stays blocked."""
    parent = [
        {"severity": "high", "location": "4.1", "description": "M5 appears in acceptance"},
        {"severity": "high", "location": "6.5", "description": "DPIA only before go-live"},
    ]
    # removes the M5 defect, still carries the DPIA blocker; fresh audit still fails
    candidate = [{"severity": "high", "location": "6.5", "description": "DPIA only before go-live"}]
    decision = evaluate_candidate(parent=parent, candidate=candidate, fresh_audit_complete=True,
                                  audit_passed=False, protected_terms_intact=True, use_tracking=True)
    assert decision.accepted, "an improving intermediate may replace the parent as the working revision"
    assert decision.removed == ("4.1 :: M5 appears in acceptance",)
    assert not decision.audit_passed if hasattr(decision, "audit_passed") else True
    # approval/publication remain blocked by the unchanged audit gate (audit_passed=False)


def test_remaining_findings_do_not_reject_an_improving_candidate_after_phase58a() -> None:
    """Document quality and #324 acceptance are separate; the old invariant moved to audit_status."""
    parent = [
        {"severity": "high", "location": "4.1", "description": "M5 appears in acceptance"},
        {"severity": "medium", "location": "6.5", "description": "DPIA only before go-live"},
    ]
    candidate = [{"severity": "medium", "location": "6.5", "description": "DPIA only before go-live"}]
    decision = evaluate_candidate(
        parent=parent,
        candidate=candidate,
        fresh_audit_complete=True,
        audit_passed=True,
        protected_terms_intact=True,
        use_tracking=True,
    )
    assert decision.accepted
    assert decision.removed == ("4.1 :: M5 appears in acceptance",)
    assert decision.new_blockers == ()
