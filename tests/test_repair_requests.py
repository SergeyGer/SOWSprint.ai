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
