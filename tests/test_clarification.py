"""Human-in-the-loop clarification classification (Phase 4 P1)."""

from __future__ import annotations

from sowsprint.review.clarification import (
    AUTO_FIXABLE_DOCUMENT,
    BLUEPRINT_ERROR,
    CUSTOMER_CONTRADICTION,
    INSUFFICIENT_SOURCES,
    MISSING_COMMERCIAL_OR_ORG_DATA,
    build_clarification_questions,
    classify_finding,
    route_findings,
)

PAYMENT = {"location": "Clause 5.2", "description": "The payment schedule and commercial fee are missing.", "category": "completeness"}
SOURCES = {"location": "Clause 8.1", "description": "The clause is not supported by any retrieved source citation.", "category": "grounding"}
BLUEPRINT = {"location": "Clause 3.1", "description": "The document names milestone M5 that does not exist in the blueprint.", "category": "traceability"}
DOC = {"location": "Clause 9.1", "description": "The confidentiality definition is incomplete and lacks a survival period.", "category": "completeness"}
CONFLICT = {"location": "Clauses 4.2 and 9.3", "description": "The two clauses contradict each other on data retention.", "category": "consistency"}


def test_each_category_is_classified() -> None:
    assert classify_finding(DOC).category == AUTO_FIXABLE_DOCUMENT
    assert classify_finding(BLUEPRINT).category == BLUEPRINT_ERROR
    assert classify_finding(SOURCES).category == INSUFFICIENT_SOURCES
    assert classify_finding(PAYMENT).category == MISSING_COMMERCIAL_OR_ORG_DATA
    assert classify_finding(CONFLICT).category == CUSTOMER_CONTRADICTION


def test_only_missing_data_and_customer_contradiction_need_a_human_question() -> None:
    assert classify_finding(PAYMENT).needs_human and classify_finding(CONFLICT).needs_human
    assert not classify_finding(DOC).needs_human
    assert not classify_finding(BLUEPRINT).needs_human
    assert not classify_finding(SOURCES).needs_human
    questions = build_clarification_questions([PAYMENT, CONFLICT, DOC, BLUEPRINT, SOURCES])
    assert [q.category for q in questions] == [MISSING_COMMERCIAL_OR_ORG_DATA, CUSTOMER_CONTRADICTION]
    assert all("customer" in q.question.lower() for q in questions)
    assert all(q.question and q.why for q in questions)


def test_routing_keeps_human_categories_out_of_the_repair_work() -> None:
    routed = route_findings([PAYMENT, CONFLICT, DOC, BLUEPRINT, SOURCES])
    assert len(routed[MISSING_COMMERCIAL_OR_ORG_DATA]) == 1 and len(routed[CUSTOMER_CONTRADICTION]) == 1
    assert len(routed[AUTO_FIXABLE_DOCUMENT]) == 1 and len(routed[BLUEPRINT_ERROR]) == 1 and len(routed[INSUFFICIENT_SOURCES]) == 1
