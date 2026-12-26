"""Phase 5.8C: prepared targeted fixes, commercial guardrails and deterministic edits."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from sowsprint.review.change_plan import build_change_plan, target_authorised
from sowsprint.review.phase58 import (
    PHASE58_RULES_VERSION,
    apply_phase58_deterministic_edits,
    build_phase58_change_plan,
    build_phase58_change_plan_for_run,
    compliance_notes_consistent,
    render_phase58_instruction,
    validate_phase58_targeted_changes,
)

EVIDENCE = (
    "[1] Processor duties (jurisdiction=EU) id=881f0c3b186b\n"
    "The processor assists with data subject access requests, erasure, records of processing and security measures.\n\n"
    "[2] Return and deletion (jurisdiction=EU) id=7f7fa2b892b1\n"
    "At the end of the services the processor must return or delete personal data and delete existing copies unless "
    "Union or Member State law requires storage.\n\n"
    "[3] Data subject deadline (jurisdiction=EU) id=44eac8566c68\n"
    "A verified data subject access request has a one-month response deadline, with a possible extension for complex "
    "requests; the procedure document defines identity verification and escalation.\n"
)


def _document() -> dict[str, Any]:
    return {
        "title": "Phase 5.8C test SOW",
        "client_name": "Customer",
        "vendor_name": "Vendor",
        "jurisdiction": "EU",
        "clauses": [
            {"number": "1", "heading": "Definitions", "body": "Defined terms are used here.",
             "citations": [], "locked": False},
            {"number": "10", "heading": "Data Protection",
             "body": (
                 "10.1 Roles. The Customer is the controller and the Vendor is the processor.\n\n"
                 "10.2 Vendor obligations. The Vendor shall:\n\n"
                 "(a) process Personal Data only on documented instructions;\n\n"
                 "(g) at the end of the services, at the Customer's choice, return or delete all Personal Data "
                 "within 30 days and certify the deletion in writing, unless Union or Member State law requires "
                 "storage; and\n\n"
                 "(h) make available all information necessary to demonstrate compliance with Article 28.\n\n"
                 "10.3 Sub-processors. The Vendor shall engage only the sub-processors listed in the DPA, with the "
                 "Customer's prior written authorisation.\n\n"
                 "10.4 No processing for the Vendor's own purposes."
             ),
             "citations": ["881f0c3b186b", "7f7fa2b892b1"], "locked": False},
            {"number": "14", "heading": "GDPR Documentation",
             "body": (
                 "14.1 Records of processing. The Vendor shall deliver the register.\n\n"
                 "14.2 Access and erasure procedures. The procedure document defines the one-month response "
                 "deadline, the identity verification steps, the owner (the Customer DPO, with execution by a user "
                 "holding the admin role) and the escalation path to the Steering Committee."
             ),
             "citations": ["881f0c3b186b", "7f7fa2b892b1"], "locked": False},
            {"number": "15", "heading": "EU AI Act: Planning Predictions",
             "body": (
                 "15.5 Prohibited classification. The prediction feature shall be disabled immediately.\n\n"
                 "15.6 High-risk classification. If the classification is high-risk, the prediction feature shall "
                 "remain disabled in production until the Customer Compliance Lead confirms in writing that all gaps "
                 "assigned to the Customer are closed. Remediation of gaps assigned to the Vendor beyond the controls "
                 "in AI-2 and AI-3 is subject to Clause 8.\n\n"
                 "15.7 Reassessment. Any change triggers a written reassessment."
             ),
             "citations": ["259c8c06b6f5"], "locked": False},
            {"number": "22", "heading": "Limitation of Liability",
             "body": (
                 "22.1 General cap. Each party's total aggregate liability shall not exceed EUR 120,000.\n\n"
                 "22.2 Data protection cap. Liability for breach of Clauses 10 to 14 is subject to a separate "
                 "aggregate cap of EUR 240,000 per party.\n\n"
                 "22.3 Confidentiality and IP cap. Liability for confidentiality and IP is subject to a separate "
                 "aggregate cap of EUR 240,000 per party."
             ),
             "citations": ["e352c88b55d7"], "locked": False},
        ],
        "schedules": [
            {"schedule": "3", "title": "Article 28 Processing Particulars",
             "sub_processors": "As listed in the DPA under story GDPR-4, with the Customer's prior written "
                               "authorisation.",
             "location": "EU only."},
            {"schedule": "5", "title": "Liability Caps", "general_cap_eur": 120000,
             "data_protection_and_transfer_cap_eur": 240000, "confidentiality_and_ip_cap_eur": 240000,
             "unlimited": ["Death or personal injury caused by negligence", "Fraud"]},
        ],
        "compliance_notes": [
            "Personal data (GDPR) flag: addressed in Clause 10 and Clause 14.",
            "EU AI Act flag: addressed in Clause 15. EVIDENCE GAP: Clause 15 has no citation because the corpus "
            "returned no EU AI Act passage. Retrieval needs to cover risk classification, Annex III point 4, "
            "Articles 9 to 15, transparency and human oversight.",
        ],
        "retrieved_evidence_ids": [
            "881f0c3b186b", "7f7fa2b892b1", "259c8c06b6f5", "44eac8566c68", "e352c88b55d7",
        ],
        "total_value_usd": 120000.0,
        "currency": "EUR",
        "payment_schedule": [
            {"name": "M1", "percentage": 50.0, "amount_usd": 60000.0, "trigger": "Acceptance of M1."},
            {"name": "M2", "percentage": 50.0, "amount_usd": 60000.0, "trigger": "Acceptance of M2."},
        ],
    }


def _plan() -> dict[str, Any]:
    parent = _document()
    base = build_change_plan(
        run_id="run-test",
        working_revision=1,
        requests=[],
        findings=[],
        parent_document=parent,
    )
    return build_phase58_change_plan(
        run_id="run-test",
        working_revision=1,
        reference_revision=2,
        findings=[],
        base_plan=base,
    )


def _valid_candidate() -> dict[str, Any]:
    return apply_phase58_deterministic_edits(_document())


def test_plan_targets_only_the_authorised_purposes() -> None:
    plan = _plan()
    assert plan["prepared_only"] is True
    assert plan["applied"] is False
    assert plan["rules_version"] == PHASE58_RULES_VERSION
    assert {"10", "15", "22"}.issubset(set(plan["allowed_clauses"]))
    assert plan["forbidden_clauses"] == ["1"]
    assert plan["allowed_schedules"] == ["3", "5"]
    assert plan["technical_schedule_targets"] == ["5"]
    assert plan["allowed_document_fields"] == ["compliance_notes"]
    assert [target["target_id"] for target in plan["technical_targets"]] == [
        "P58-01", "P58-02", "P58-03", "P58-04", "P58-05", "P58-06", "P58-07"
    ]
    assert all(target["status"] == "prepared_not_applied" for target in plan["technical_targets"])
    document = _document()
    assert target_authorised(plan, document, "15")[0] is True
    assert target_authorised(plan, document, "22")[0] is True
    assert target_authorised(plan, document, "1")[0] is False
    instruction = render_phase58_instruction(plan)
    assert "do not apply as a live run" in instruction
    assert "P58-07" in instruction
    assert "Do not approve any liability limit" in instruction


def test_deterministic_edits_add_only_source_derivable_markers_and_keep_figures() -> None:
    parent = _document()
    candidate = _valid_candidate()
    clause_10 = next(c for c in candidate["clauses"] if c["number"] == "10")
    assert "delete any existing copies after return or deletion" in clause_10["body"]
    assert "unless Union or Member State law requires storage" in clause_10["body"]
    clause_15 = next(c for c in candidate["clauses"] if c["number"] == "15")
    assert "regardless of whether they are assigned to the Customer or the Vendor" in clause_15["body"]
    assert "qualified legal counsel" in clause_15["body"]
    clause_22 = next(c for c in candidate["clauses"] if c["number"] == "22")
    assert "TO BE CONFIRMED BY CLIENT" in clause_22["body"]
    assert "qualified legal counsel" in clause_22["body"]
    schedule_5 = next(s for s in candidate["schedules"] if s["schedule"] == "5")
    assert schedule_5["general_cap_eur"] == parent["schedules"][1]["general_cap_eur"]
    assert schedule_5["data_protection_and_transfer_cap_eur"] == 240000
    assert schedule_5["confirmation_status"].startswith("TO BE CONFIRMED BY CLIENT")
    clause_14 = next(c for c in candidate["clauses"] if c["number"] == "14")
    assert "44eac8566c68" in clause_14["citations"]
    assert "Clause 15 cites 259c8c06b6f5" in candidate["compliance_notes"][1]
    assert compliance_notes_consistent(candidate) == []


def test_deterministic_candidate_passes_the_prepared_validator() -> None:
    validation = validate_phase58_targeted_changes(
        _document(), _valid_candidate(), _plan(), evidence=EVIDENCE
    )
    assert validation["ok"] is True, validation["reasons"]
    assert validation["phase58_target_reasons"] == []


@pytest.mark.parametrize(
    ("mutate", "expected"),
    [
        (lambda doc: doc.__setitem__("total_value_usd", 120001.0), "total_value_usd changed"),
        (lambda doc: doc.__setitem__("currency", "USD"), "currency changed"),
        (
            lambda doc: doc["payment_schedule"][0].__setitem__("percentage", 60.0),
            "payment schedule item 0 changed percentage",
        ),
        (lambda doc: doc["clauses"][0].__setitem__("body", "A different scope."), "clause 1 is explicitly forbidden"),
    ],
)
def test_price_currency_payment_and_forbidden_clause_changes_fail(mutate, expected: str) -> None:
    candidate = _valid_candidate()
    mutate(candidate)
    validation = validate_phase58_targeted_changes(_document(), candidate, _plan(), evidence=EVIDENCE)
    assert validation["ok"] is False
    assert any(expected in reason for reason in validation["reasons"])


def test_liability_amount_and_schedule_5_figure_changes_fail() -> None:
    candidate = _valid_candidate()
    clause_22 = next(c for c in candidate["clauses"] if c["number"] == "22")
    clause_22["body"] = clause_22["body"].replace("EUR 120,000", "EUR 240,000")
    validation = validate_phase58_targeted_changes(_document(), candidate, _plan(), evidence=EVIDENCE)
    assert validation["ok"] is False
    assert any("clause 22 changed" in reason for reason in validation["phase58_target_reasons"])

    candidate = _valid_candidate()
    schedule_5 = next(s for s in candidate["schedules"] if s["schedule"] == "5")
    schedule_5["general_cap_eur"] = 240000
    validation = validate_phase58_targeted_changes(_document(), candidate, _plan(), evidence=EVIDENCE)
    assert validation["ok"] is False
    assert any("protected_schedule_changed" in item["kind"] for item in validation["unauthorised_changes"])


def test_weakened_ai_gate_and_invented_subprocessor_name_fail() -> None:
    candidate = _valid_candidate()
    clause_15 = next(c for c in candidate["clauses"] if c["number"] == "15")
    clause_15["body"] = clause_15["body"].replace(
        "regardless of whether they are assigned to the Customer or the Vendor", ""
    ).replace(
        "all applicable mandatory conditions have been met and all legally required pre-deployment gaps are closed",
        "all gaps assigned to the Customer are closed",
    )
    validation = validate_phase58_targeted_changes(_document(), candidate, _plan(), evidence=EVIDENCE)
    assert validation["ok"] is False
    assert any("Clause 15.6" in reason or "clause 15.6" in reason for reason in validation["phase58_target_reasons"])

    candidate = _valid_candidate()
    schedule_3 = next(s for s in candidate["schedules"] if s["schedule"] == "3")
    schedule_3["sub_processors"] = "Acme Data GmbH, authorised for hosting."
    validation = validate_phase58_targeted_changes(_document(), candidate, _plan(), evidence=EVIDENCE)
    assert validation["ok"] is False
    assert any("invented sub-processor name" in reason for reason in validation["phase58_target_reasons"])


@pytest.mark.skipif(
    not (Path("data/runs.db").exists() and Path("data/clarifications.db").exists()),
    reason="saved run data is local and not tracked in CI",
)
def test_saved_run_plan_uses_nine_answers_and_deterministic_rev4_fixes_validate(
    read_only_run_store, read_only_clarification_store
) -> None:
    store = read_only_run_store(Path("data/runs.db"))
    plan = build_phase58_change_plan_for_run(
        "run-0627ffc6a2ac",
        working_revision=1,
        reference_revision=4,
        clarification_store=read_only_clarification_store(Path("data/clarifications.db")),
        run_store=store,
    )
    assert len(plan["answers"]) == 9
    assert len(plan["technical_targets"]) == 7
    assert {"10", "15", "22"}.issubset(set(plan["allowed_clauses"]))
    parent = store.get_revision("run-0627ffc6a2ac", 4)
    assert parent is not None
    candidate = apply_phase58_deterministic_edits(parent.document)
    validation = validate_phase58_targeted_changes(parent.document, candidate, plan, evidence=EVIDENCE)
    assert validation["ok"] is True, validation["reasons"]
