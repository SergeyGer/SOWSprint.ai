"""Optional semantic assessor integration (RAG E1, iteration 3).

The assessor is **disabled by default** and changes nothing unless explicitly enabled. When enabled it may
only raise a verdict from "absence" to "review required": it cannot resolve a claim, override a contradiction,
change applicability, move a customer scope, reorder source precedence or validate its own citation.

The contract it must satisfy is in `components.py`: every assessment names a component id, and an answer that
cannot be validated routes the case to review instead of producing a verdict.

Measured on the development split (see `docs/experiment-assessors.md`):

    deterministic verifier alone        macro-F1 0.693
    + qwen2.5:7b under the contract     macro-F1 0.762
    + qwen2.5:32b under the contract    macro-F1 0.821

These are **development** figures. The frozen acceptance split has not been run.
"""

from __future__ import annotations

import os

from .components import ClaimComponent, ComponentMark, is_sufficient, parse_assessment

#: Disabled by default. Enabling it is a deliberate decision, not an environment accident: the flag is read
#: once at import from an explicit variable whose absence means off.
ENABLED = os.environ.get("SOWSPRINT_SEMANTIC_ASSESSOR", "").strip().lower() == "enabled"

#: A model answer may be retried this many times before the case is routed to review.
MAX_RETRIES = 1


def components_for(claim_text: str) -> list[ClaimComponent]:
    """The components the assessor is asked about, with ids that never depend on ordering."""
    return [
        ClaimComponent("c_subject", "subject_object", claim_text),
        ClaimComponent("c_action", "action", claim_text),
        ClaimComponent("c_conditions", "conditions", claim_text, material=False),
        ClaimComponent("c_quantities", "quantities", claim_text),
        ClaimComponent("c_exceptions", "exceptions", claim_text, material=False),
    ]


def raises_to_review(answer: str, claim_text: str) -> bool:
    """Whether an assessor answer should turn an absence verdict into `requires_review`.

    Returns True only when the answer is **valid** and marks a material component PARTIAL or AMBIGUOUS. An
    invalid answer returns True as well: the safe state for an unusable assessment is review, never a verdict.
    """
    assessment = parse_assessment(answer, components_for(claim_text))
    if not assessment.usable:
        return True
    sufficient = is_sufficient(assessment)
    if sufficient is None:
        return True
    partial = any(
        mark in (ComponentMark.PARTIAL, ComponentMark.AMBIGUOUS)
        for component_id, mark in assessment.marks.items()
        if component_id != "c_exceptions"
    )
    return partial


def is_enabled() -> bool:
    return ENABLED
