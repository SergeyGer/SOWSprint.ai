"""Deterministic blueprint conformance checks (#327)."""

from __future__ import annotations

from sowsprint.review.conformance import check_blueprint_conformance, expected_milestones

BLUEPRINT = {
    "milestones": [
        {"name": "M1 Discovery"},
        {"name": "M2 Integration"},
        {"name": "M3 Dashboard"},
        {"name": "M4 Handover"},
    ]
}


def _sow(text: str, payments: list[dict] | None = None) -> dict:
    return {
        "clauses": [{"number": "3.1", "heading": "Delivery", "body": text}],
        "payment_schedule": payments if payments is not None else [
            {"trigger": "acceptance of M1", "percentage": 30},
            {"trigger": "acceptance of M2", "percentage": 30},
            {"trigger": "acceptance of M3", "percentage": 25},
            {"trigger": "acceptance of M4", "percentage": 15},
        ],
    }


def test_milestone_ids_come_from_the_blueprint() -> None:
    assert expected_milestones(BLUEPRINT) == ["M1", "M2", "M3", "M4"]


def test_a_fifth_milestone_in_the_document_is_detected_without_the_critic() -> None:
    findings = check_blueprint_conformance(_sow("Delivery ends at M5; M4 is handover."), BLUEPRINT)
    assert len(findings) == 1
    f = findings[0]
    assert f["category"] == "scope_drift" and f["severity"] == "high"
    assert "M5" in f["description"] and "M1, M2, M3, M4" in f["description"]
    assert f["source"] == "deterministic_conformance" and f["target_node"] == "legal"


def test_a_conformant_document_has_no_deterministic_findings() -> None:
    assert check_blueprint_conformance(_sow("Delivery is M1, M2, M3 to M4."), BLUEPRINT) == []


def test_payment_percentages_must_sum_to_one_hundred() -> None:
    payments = [
        {"trigger": "acceptance of M1", "percentage": 30},
        {"trigger": "acceptance of M2", "percentage": 30},
        {"trigger": "acceptance of M3", "percentage": 25},
        {"trigger": "acceptance of M4", "percentage": 10},
    ]
    findings = check_blueprint_conformance(_sow("Milestones M1 to M4.", payments), BLUEPRINT)
    assert any(f["category"] == "commercial_risk" and "95%" in f["description"] for f in findings)


def test_a_payment_triggered_by_an_undefined_milestone_is_detected() -> None:
    payments = [
        {"trigger": "acceptance of M5", "percentage": 100},
    ]
    findings = check_blueprint_conformance(_sow("Milestones M1 to M4.", payments), BLUEPRINT)
    described = " ".join(f["description"] for f in findings)
    assert "M5" in described
