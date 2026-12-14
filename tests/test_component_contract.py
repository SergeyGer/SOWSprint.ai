"""The semantic assessment contract must not depend on the order a model writes its answers (RAG E1 it.1)."""

from __future__ import annotations

import pytest

from sowsprint.rag.components import (
    ClaimComponent,
    is_sufficient,
    parse_assessment,
)

COMPONENTS = [
    ClaimComponent("c_subject", "subject_object", "the rolling reserve"),
    ClaimComponent("c_action", "action", "is retained"),
    ClaimComponent("c_quantity", "quantities", "8 percent of monthly volume"),
    ClaimComponent("c_exception", "exceptions", "", material=False),
]


def test_reordering_the_answers_cannot_change_the_verdict() -> None:
    """The defect this contract removes: position was the only link between answer and component."""
    forwards = "c_subject: SUPPORTS\nc_action: SUPPORTS\nc_quantity: PARTIAL\nc_exception: ABSENT"
    backwards = "c_exception: ABSENT\nc_quantity: PARTIAL\nc_action: SUPPORTS\nc_subject: SUPPORTS"

    first = parse_assessment(forwards, COMPONENTS)
    second = parse_assessment(backwards, COMPONENTS)

    assert first.usable and second.usable
    assert first.marks == second.marks
    assert is_sufficient(first) is is_sufficient(second) is False


def test_a_missing_component_makes_the_assessment_unusable() -> None:
    assessment = parse_assessment("c_subject: SUPPORTS\nc_action: SUPPORTS", COMPONENTS)
    assert not assessment.usable
    assert any("missing components" in problem for problem in assessment.invalid)
    assert is_sufficient(assessment) is None  # routes to review, never to a verdict


def test_a_duplicated_component_is_rejected() -> None:
    assessment = parse_assessment(
        "c_subject: SUPPORTS\nc_subject: ABSENT\nc_action: SUPPORTS\nc_quantity: ABSENT\nc_exception: ABSENT",
        COMPONENTS,
    )
    assert not assessment.usable
    assert any("duplicated" in problem for problem in assessment.invalid)


def test_an_unknown_component_is_rejected() -> None:
    assessment = parse_assessment(
        "c_subject: SUPPORTS\nc_action: SUPPORTS\nc_quantity: ABSENT\nc_exception: ABSENT\nc_invented: ABSENT",
        COMPONENTS,
    )
    assert not assessment.usable
    assert any("unknown component id" in problem for problem in assessment.invalid)


def test_a_mark_outside_the_schema_is_rejected() -> None:
    assessment = parse_assessment(
        "c_subject: MAYBE\nc_action: SUPPORTS\nc_quantity: ABSENT\nc_exception: ABSENT", COMPONENTS
    )
    assert not assessment.usable
    assert any("invalid mark" in problem for problem in assessment.invalid)


def test_an_empty_response_routes_to_review() -> None:
    assert is_sufficient(parse_assessment("", COMPONENTS)) is None


def test_a_complete_assessment_without_partials_is_sufficient() -> None:
    assessment = parse_assessment(
        "c_subject: SUPPORTS\nc_action: SUPPORTS\nc_quantity: SUPPORTS\nc_exception: ABSENT", COMPONENTS
    )
    assert assessment.usable
    assert is_sufficient(assessment) is True


def test_an_invalid_component_definition_is_refused() -> None:
    with pytest.raises(ValueError):
        ClaimComponent("bad id", "subject_object", "x")
    with pytest.raises(ValueError):
        ClaimComponent("c_x", "not_a_type", "x")
