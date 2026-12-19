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
