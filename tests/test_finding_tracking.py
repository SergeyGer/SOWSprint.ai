"""Reliable finding tracking across revisions (Phase 4 P1)."""

from __future__ import annotations

from sowsprint.review.tracking import (
    NEW,
    PERSISTING,
    REINTRODUCED,
    REQUIRES_CLARIFICATION,
    RESOLVED,
    UNCERTAIN,
    track_transition,
)


def _f(loc: str, desc: str, severity: str = "medium", category: str = "completeness") -> dict:
    return {"location": loc, "description": desc, "severity": severity, "category": category}


MISSING_DPIA = _f("Clause 6.4", "The agreement omits the requirement to complete a data protection impact assessment before processing.")
REWORDED = _f("Clause 14", "No data protection impact assessment is required prior to any processing of personal data.")
UNRELATED = _f("Clause 9.1", "Confidential information has no defined term and no survival period after termination.")
PAYMENT = _f("Clause 5.2", "The payment schedule is missing and the customer must confirm the commercial payment terms.")


def test_a_reworded_and_renumbered_defect_is_not_counted_as_resolved() -> None:
    outcomes = track_transition([MISSING_DPIA], [REWORDED])
    current = [o for o in outcomes if o.status in (PERSISTING, UNCERTAIN)]
    assert current, "a reworded, renumbered defect must not be reported as resolved"
    assert any(o.status == PERSISTING for o in current) or any(o.status == UNCERTAIN for o in current)
    assert not any(o.status == RESOLVED for o in outcomes)


def test_a_genuinely_fixed_defect_is_resolved() -> None:
    other = _f("Clause 3.1", "Milestone M5 is referenced but the plan has only four milestones.")
    outcomes = track_transition([MISSING_DPIA, other], [other])
    resolved = [o for o in outcomes if o.status == RESOLVED]
    assert len(resolved) == 1 and "impact assessment" in resolved[0].finding["description"]


def test_a_defect_that_returns_after_absence_is_reintroduced() -> None:
    other = _f("Clause 3.1", "Milestone M5 is referenced but the plan has only four milestones.")
    outcomes = track_transition([other], [MISSING_DPIA], earlier=[MISSING_DPIA])
    assert any(o.status == REINTRODUCED for o in outcomes)


def test_a_new_defect_is_new() -> None:
    other = _f("Clause 3.1", "Milestone M5 is referenced but the plan has only four milestones.")
    outcomes = track_transition([other], [UNRELATED])
    assert any(o.status == NEW for o in outcomes) and not any(o.status == REINTRODUCED for o in outcomes)


def test_a_defect_needing_customer_data_requires_clarification_not_a_new_document_error() -> None:
    outcomes = track_transition([], [PAYMENT])
    assert [o.status for o in outcomes] == [REQUIRES_CLARIFICATION]
