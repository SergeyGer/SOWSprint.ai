"""Structured semantic assessment contract for claim components (RAG E1, iteration 1).

The earlier experiments asked a model to list assessments in an order and the rule read them **by position**.
That is an interface-contract defect, not only a model limitation: reordered or missing lines silently changed
the verdict, and different mappings over the same responses gave 10 re-routes and 3.

This module makes the contract explicit:

* every component carries an **immutable identifier**, its semantic type, its text and whether it is material;
* an assessment must **name the identifier** it is about;
* identifiers that are missing, duplicated, unknown or malformed are rejected rather than guessed;
* an assessment that cannot be used routes the case to a safe review state -- never to a verdict.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum

#: The semantic types the specification names.
COMPONENT_TYPES = ("subject_object", "action", "conditions", "quantities", "exceptions")

_ID_LINE = re.compile(r"^\s*(?P<id>[A-Za-z0-9_\-]+)\s*[:=]\s*(?P<mark>[A-Z_]+)\s*$")


class ComponentMark(str, Enum):
    SUPPORTS = "SUPPORTS"
    CONTRADICTS = "CONTRADICTS"
    PARTIAL = "PARTIAL"
    AMBIGUOUS = "AMBIGUOUS"
    ABSENT = "ABSENT"
    INVALID = "INVALID"


@dataclass(frozen=True)
class ClaimComponent:
    """One assessable part of a claim. The id is stable across every assessment of the same claim."""

    component_id: str
    component_type: str
    text: str
    material: bool = True

    def __post_init__(self) -> None:
        if self.component_type not in COMPONENT_TYPES:
            raise ValueError(f"unknown component type {self.component_type!r}")
        if not self.component_id or not self.component_id.isidentifier():
            raise ValueError(f"invalid component id {self.component_id!r}")


@dataclass
class Assessment:
    """Validated assessments for one claim, or the reason they could not be used."""

    marks: dict[str, ComponentMark] = field(default_factory=dict)
    invalid: list[str] = field(default_factory=list)

    @property
    def usable(self) -> bool:
        return bool(self.marks) and not self.invalid

    def mark_of(self, component_id: str) -> ComponentMark:
        return self.marks.get(component_id, ComponentMark.INVALID)


def parse_assessment(text: str, components: list[ClaimComponent]) -> Assessment:
    """Parse `id: MARK` lines against the component list, rejecting anything that cannot be trusted.

    Position is never used. A response that omits a component, repeats one, invents one or writes a mark
    outside the schema makes the whole assessment unusable -- the caller then routes to review rather than
    guessing which reading the model meant.
    """
    known = {component.component_id for component in components}
    marks: dict[str, ComponentMark] = {}
    invalid: list[str] = []

    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = _ID_LINE.match(line)
        if match is None:
            invalid.append(f"malformed line: {line[:60]}")
            continue
        component_id, raw_mark = match.group("id"), match.group("mark")
        if component_id not in known:
            invalid.append(f"unknown component id: {component_id}")
            continue
        if component_id in marks:
            invalid.append(f"duplicated component id: {component_id}")
            continue
        try:
            marks[component_id] = ComponentMark(raw_mark)
        except ValueError:
            invalid.append(f"invalid mark for {component_id}: {raw_mark}")

    missing = sorted(known - marks.keys())
    if missing:
        invalid.append(f"missing components: {', '.join(missing)}")

    return Assessment(marks=marks, invalid=invalid)


def is_sufficient(assessment: Assessment) -> bool | None:
    """Whether the evidence is sufficient to decide, or `None` when the assessment cannot say.

    `None` is a first-class answer: it routes to review. Returning a verdict from an unusable assessment is
    how a positional mismatch became a wrong verdict in the earlier experiments.
    """
    if not assessment.usable:
        return None
    partial_material = any(
        assessment.marks.get(component_id) in (ComponentMark.PARTIAL, ComponentMark.AMBIGUOUS)
        for component_id in assessment.marks
    )
    return not partial_material
