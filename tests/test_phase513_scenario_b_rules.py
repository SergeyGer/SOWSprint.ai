"""Phase 5.13B deterministic Scenario B rule tests.

The rules accept semantically equivalent drafting and still reject wrong amounts, meaning
inversions, contradictions and missing obligations.  These tests compare the new structured
checks with the three Revision 2 false positives and with real negative mutations.
"""

from __future__ import annotations

import copy

from sowsprint.review import scenario_b as sb
from sowsprint.review import scenario_b_rules as rules
from sowsprint.review import scenario_b_upgrade as upgrade


def _document() -> dict:
    return copy.deepcopy(sb.load_scenario_b()["candidate_artifact"]["document"])


def _descriptions(findings: list[dict]) -> str:
    return " | ".join(str(item["description"]) for item in findings)


def _replace_clause(document: dict, number: str, body: str) -> dict:
    clause = next(item for item in document["clauses"] if item["number"] == number)
    clause["body"] = body
    return document


def _clause(document: dict, number: str) -> str:
    return next(item["body"] for item in document["clauses"] if item["number"] == number)


def test_rule_version_is_the_new_structured_version() -> None:
    assert sb.SCENARIO_B_RULES_VERSION == "5.16A-1"
    assert rules.SCENARIO_B_RULES_VERSION == "5.16A-1"


def test_revision_2_false_positives_are_cleared_with_the_saved_parameters() -> None:
    saved = upgrade.load_saved_revision_document()
    archived = sb._read_json(
        sb.scenario_b_dir() / "archive", "commercial-terms-v5.12B-1.json"
    )
    assert rules.consistency_findings(saved["document"], archived) == []


def test_revision_2_recompute_under_new_owner_decisions_finds_real_gaps() -> None:
    saved = upgrade.load_saved_revision_document()
    # Revision 2 is a Phase 5.13 historical revision; validate it against the archived
    # B7-B9 commercial record it was audited against, not the later B10-B12 record.
    commercial = sb._read_json(
        sb.scenario_b_dir() / "archive", "commercial-terms-v5.14B-1.json"
    )
    findings = rules.consistency_findings(saved["document"], commercial)
    assert len(findings) >= 6
    text = _descriptions(findings)
    assert "B7 liability position" in text
    assert "B8 P1 position" in text
    assert "B9 retention" in text
    assert "Severity 1" in text or "B9 service-level" in text
    assert "Signature Page" in text
    assert all(item["location"] != "5" for item in findings)


def test_equivalent_liability_caps_and_non_additive_structure_are_accepted() -> None:
    document = _document()
    _replace_clause(
        document,
        "9",
        (
            "Each Party's general aggregate liability for all claims is limited to USD 480,000 "
            "and is fixed and independent of payments made. Claims for data-protection breaches, "
            "IP infringement and confidentiality breaches are subject to one combined ceiling of "
            "USD 960,000. Those ceilings are not cumulative; in total, each Party's limited "
            "liability across all categories will not exceed USD 960,000 and never USD "
            "1,440,000; the general cap is a sub-limit within that combined ceiling. There is no "
            "double recovery: the same damage is counted once. The limitations do not apply to "
            "grossly negligent acts, willful misconduct, death or bodily injury, or where "
            "limitation is prohibited by applicable law. Neither Party is liable for indirect or "
            "consequential loss except where mandatory law prevents that exclusion."
        ),
    )
    commercial = sb.load_scenario_b()["commercial"]
    assert rules.consistency_findings(document, commercial) == []


def test_equivalent_single_start_point_and_non_circularity_are_accepted() -> None:
    document = _document()
    _replace_clause(
        document,
        "5",
        (
            "Final Acceptance occurs only after M4 acceptance and complete acceptance-pack "
            "handover. Final Acceptance begins the 30-calendar-day hypercare and the "
            "90-calendar-day warranty and releases the final payment. No intermediate milestone "
            "acceptance starts hypercare or the warranty. Final Acceptance does not depend on "
            "the start of the warranty or on payment. Each milestone acceptance review has a "
            "ten business days deadline. "
            + rules.B12_ACCEPTANCE_DEMONSTRATION_STATEMENT
        ),
    )
    commercial = sb.load_scenario_b()["commercial"]
    assert rules.consistency_findings(document, commercial) == []


def test_equivalent_severity_classification_and_sla_wording_are_accepted() -> None:
    document = _document()
    body = _clause(document, "6")
    body = body.replace(
        "6.1 Hypercare period. Hypercare starts on Final Acceptance and lasts 30 calendar days.",
        "6.1 Hypercare period. The 30-calendar-day hypercare period begins upon Final Acceptance.",
    )
    body = body.replace(
        "measured from the incident's registration",
        "measured from registration of the incident",
    )
    body = body.replace(
        "total system unavailability, critical data loss or corruption, or unavailability of a "
        "critical function with no acceptable workaround",
        "unavailability of the entire system, loss or corruption of critical data, or a critical "
        "function unavailable with no acceptable workaround",
    )
    body = body.replace(
        "The responsible Service Manager classifies each incident initially. If the "
        "classification is disputed, the higher criticality applies pending agreement between "
        "the Parties.",
        "The responsible Service Manager initially classifies each incident. If the severity is "
        "disputed, the higher severity applies pending agreement.",
    )
    body = body.replace(
        "restoration of every Severity 1 incident within 1 Business Day",
        "1-business-day restoration of every Severity 1 incident",
    )
    _replace_clause(document, "6", body)
    commercial = sb.load_scenario_b()["commercial"]
    assert rules.consistency_findings(document, commercial) == []


def test_equivalent_retention_and_precedence_wording_are_accepted() -> None:
    document = _document()
    body = _clause(document, "10")
    body = body.replace(
        "Synthetic test data is deleted 90 calendar days after Final Acceptance or 30 calendar "
        "days after early termination, whichever applicable period occurs earlier.",
        "Synthetic test data is purged 90 calendar days after Final Acceptance or 30 calendar "
        "days after early termination, whichever is earlier.",
    )
    body = body.replace(
        "Archiving is permitted only as an intermediate operation before the mandatory deletion "
        "and does not replace or extend deletion. Each deletion, including deletion of archived "
        "data, is logged in the audit trail.",
        "Archiving is allowed only as a transitional step before deletion and does not replace "
        "deletion. Every deletion, including deletion of archived data, is recorded in the "
        "audit trail.",
    )
    _replace_clause(document, "10", body)
    _replace_clause(
        document,
        "17",
        (
            "If the documents conflict, the order of precedence is: the signature page; then "
            "Schedule 2 (Commercial Terms); then the clauses of this SOW; then Schedule 1 "
            "(Delivery Blueprint); and finally the fixed Blueprint SOWB-BLUEPRINT-001. All "
            "documents are synthetic test fixtures and create no real legal obligation."
        ),
    )
    commercial = sb.load_scenario_b()["commercial"]
    assert rules.consistency_findings(document, commercial) == []


def test_wrong_general_cap_amount_is_rejected() -> None:
    document = _document()
    body = _clause(document, "9").replace("USD 480,000", "USD 960,000")
    _replace_clause(document, "9", body)
    findings = rules.consistency_findings(document, sb.load_scenario_b()["commercial"])
    text = _descriptions(findings)
    assert "general" in text
    assert "USD 480,000" in text or "different amount" in text


def test_additive_cap_meaning_inversion_is_rejected() -> None:
    document = _document()
    body = _clause(document, "9") + " The caps add to USD 1,440,000."
    _replace_clause(document, "9", body)
    findings = rules.consistency_findings(document, sb.load_scenario_b()["commercial"])
    assert "additive" in _descriptions(findings)


def test_missing_increased_aggregate_cap_is_rejected() -> None:
    document = _document()
    body = _clause(document, "9").replace("USD 960,000", "USD 480,000")
    _replace_clause(document, "9", body)
    findings = rules.consistency_findings(document, sb.load_scenario_b()["commercial"])
    assert "combined increased aggregate cap" in _descriptions(findings)


def test_intermediate_acceptance_and_circularity_inversions_are_rejected() -> None:
    document = _document()
    _replace_clause(
        document,
        "5",
        (
            "Intermediate milestone acceptance starts hypercare and the warranty. Final "
            "Acceptance is conditional on the start of the warranty and payment."
        ),
    )
    findings = rules.consistency_findings(document, sb.load_scenario_b()["commercial"])
    text = _descriptions(findings)
    assert "intermediate milestone acceptance" in text
    assert "circular dependency" in text


def test_missing_service_credit_prohibition_is_rejected() -> None:
    document = _document()
    body = _clause(document, "6")
    body = body.replace("6.5 No service credits.", "6.5 Service credits.")
    body = body.replace(
        "No monetary service credits apply during the synthetic hypercare period; no separate "
        "monthly run fee is defined.",
        "A 10% service credit of the monthly run fee applies.",
    )
    _replace_clause(document, "6", body)
    findings = rules.consistency_findings(document, sb.load_scenario_b()["commercial"])
    text = _descriptions(findings)
    assert "no monetary service credits" in text
    assert "monetary service-credit formula" in text


def test_missing_retention_period_is_rejected() -> None:
    document = _document()
    body = _clause(document, "10").replace(
        "10.3 Retention and deletion. Synthetic test data is deleted 90 calendar days after "
        "Final Acceptance or 30 calendar days after early termination, whichever applicable "
        "period occurs earlier. Archiving is permitted only as an intermediate operation before "
        "the mandatory deletion and does not replace or extend deletion. Each deletion, "
        "including deletion of archived data, is logged in the audit trail.",
        "10.3 Retention and deletion. Data is handled at the end of the test window.",
    )
    _replace_clause(document, "10", body)
    findings = rules.consistency_findings(document, sb.load_scenario_b()["commercial"])
    assert "B9 retention" in _descriptions(findings)


def test_wrong_precedence_order_is_rejected() -> None:
    document = _document()
    _replace_clause(
        document,
        "17",
        (
            "If the documents conflict, they apply in this order: the signature page; Schedule "
            "1 (Delivery Blueprint); Schedule 2 (Commercial Terms); the substantive clauses of "
            "this SOW; and the fixed Blueprint SOWB-BLUEPRINT-001."
        ),
    )
    findings = rules.consistency_findings(document, sb.load_scenario_b()["commercial"])
    assert "Clause 17 does not rank" in _descriptions(findings)


def test_missing_p1_kickoff_and_blueprint_condition_is_rejected() -> None:
    document = _document()
    body = _clause(document, "15").replace(
        "the project kick-off has been held and the initial version of the agreed Blueprint has "
        "been recorded",
        "the project kick-off has been held",
    )
    _replace_clause(document, "15", body)
    findings = rules.consistency_findings(document, sb.load_scenario_b()["commercial"])
    assert "B8 P1 position" in _descriptions(findings)


def test_structured_commercial_record_rejects_wrong_values_and_inversions() -> None:
    commercial = copy.deepcopy(sb.load_scenario_b()["commercial"])
    commercial["liability"]["general_cap_usd"] = 960000.0
    commercial["liability"]["increased_aggregate_cap_usd"] = 480000.0
    commercial["liability"]["caps_additive"] = True
    commercial["termination_reconciliation"]["p1"]["amount_usd"] = 40000.0
    commercial["retention"]["final_acceptance_days"] = 60
    commercial["service_levels"]["availability_percent"] = 99.5
    errors = rules.validate_commercial_record(commercial)
    text = " | ".join(errors)
    assert "B7 general cap must be USD 480,000" in text
    assert "B7 increased aggregate cap must be USD 960,000" in text
    assert "B7 caps must be recorded as non-additive" in text
    assert "B8 P1 must be USD 48,000" in text
    assert "B9 retention after Final Acceptance must be 90 calendar days" in text
    assert "B9 must keep availability at 99.0%" in text
