"""The semantic assessor must be off by default and unable to resolve a claim (RAG E1 it.3)."""

from __future__ import annotations

import pytest

from sowsprint.rag import assessor
from sowsprint.rag.components import COMPONENT_TYPES


def test_the_assessor_is_disabled_by_default() -> None:
    """Off unless the environment explicitly says otherwise: a feature flag that defaults on is not a flag."""
    assert assessor.is_enabled() is False


def test_components_carry_ids_from_the_specification() -> None:
    components = assessor.components_for("The Supplier retains a reserve of 8 percent.")
    assert [c.component_id for c in components] == [
        "c_subject", "c_action", "c_conditions", "c_quantities", "c_exceptions"
    ]
    assert {c.component_type for c in components} <= set(COMPONENT_TYPES)


def test_a_partial_material_component_raises_to_review() -> None:
    answer = (
        "c_subject: PARTIAL\nc_action: ABSENT\nc_conditions: ABSENT\n"
        "c_quantities: ABSENT\nc_exceptions: ABSENT"
    )
    assert assessor.raises_to_review(answer, "claim") is True


def test_a_full_absence_answer_does_not_raise() -> None:
    answer = (
        "c_subject: ABSENT\nc_action: ABSENT\nc_conditions: ABSENT\n"
        "c_quantities: ABSENT\nc_exceptions: ABSENT"
    )
    assert assessor.raises_to_review(answer, "claim") is False


def test_an_invalid_answer_raises_to_review_rather_than_resolving() -> None:
    """An unusable assessment is the safe state's job: never a verdict."""
    assert assessor.raises_to_review("", "claim") is True
    assert assessor.raises_to_review("c_subject: MAYBE", "claim") is True


@pytest.mark.parametrize("mark", ["SUPPORTS", "CONTRADICTS"])
def test_the_assessor_cannot_resolve_a_claim(mark: str) -> None:
    """Enabling it can only move absence to review; it never turns absence into support or contradiction."""
    answer = (
        f"c_subject: {mark}\nc_action: {mark}\nc_conditions: {mark}\n"
        f"c_quantities: {mark}\nc_exceptions: {mark}"
    )
    assert assessor.raises_to_review(answer, "claim") is False


def test_a_partial_exception_alone_does_not_raise() -> None:
    """A partial exception is not insufficiency for a claim whose material components are absent."""
    answer = (
        "c_subject: ABSENT\nc_action: ABSENT\nc_conditions: ABSENT\n"
        "c_quantities: ABSENT\nc_exceptions: PARTIAL"
    )
    assert assessor.raises_to_review(answer, "claim") is False
