"""Phase 5.9B: versioned deterministic clause templates (pure tests)."""

from __future__ import annotations

import copy

from sowsprint.review.clause_templates import (
    AI_ACT_SOURCE_GROUPS,
    LIABILITY_CONFIRMATION_MARKER,
    TEMPLATE_REGISTRY,
    render_clause_4,
    render_clause_10,
    render_clause_14,
    render_clause_15,
    render_clause_22,
    render_clause_23,
    render_compliance_notes,
    render_data_protection_field,
    render_intellectual_property_field,
    render_liability_reference,
    render_payment_trigger_5,
    render_schedule_3,
    render_schedule_5,
    render_termination_field,
)


def _clause_10_body() -> str:
    return (
        "10.1 Roles. The Customer is the controller and the Vendor is the processor.\n\n"
        "10.2 Vendor obligations. The Vendor shall:\n\n"
        "(a) process Personal Data only on documented instructions;\n\n"
        "(g) at the end of the services, at the Customer's choice, return or delete all Personal Data within 30 days "
        "and certify the deletion in writing, unless Union or Member State law requires storage; and\n\n"
        "(h) make available all information necessary to demonstrate compliance with Article 28.\n\n"
        "10.3 Sub-processors. The Vendor shall engage only the sub-processors listed in the DPA, with the Customer's "
        "prior written authorisation. It shall give 30 days' written notice of any intended change, during which the "
        "Customer may object.\n\n"
        "10.4 No processing for the Vendor's own purposes."
    )


def _clause_14_body() -> str:
    return (
        "14.1 Records of processing. The Vendor shall deliver the register.\n\n"
        "14.2 Access and erasure procedures. (d) the procedure document defines the one-month response deadline, the "
        "identity verification steps, the owner (the Customer DPO, with execution by a user holding the admin role) "
        "and the escalation path to the Steering Committee."
    )


def _clause_15_body() -> str:
    return (
        "15.5 Prohibited classification. The prediction feature shall be disabled immediately.\n\n"
        "15.6 High-risk classification. If the classification is high-risk, the prediction feature shall remain "
        "disabled in production until the Customer Compliance Lead confirms in writing that all gaps assigned to the "
        "Customer are closed. Remediation of gaps assigned to the Vendor beyond the controls in AI-2 and AI-3 is "
        "subject to Clause 8.\n\n"
        "15.7 Reassessment. Any change triggers a written reassessment."
    )


def test_template_registry_is_versioned_and_covers_the_seven_targets() -> None:
    ids = {entry["template_id"] for entry in TEMPLATE_REGISTRY}
    assert {
        "clause-4-success-measurement",
        "clause-10-return-deletion",
        "clause-10-subprocessors",
        "clause-14-deadline",
        "clause-15-ai-production-gate",
        "clause-22-liability-marker",
        "compliance-notes-sync",
    }.issubset(ids)
    assert all(entry["version"] for entry in TEMPLATE_REGISTRY)
    assert all(entry["authority"] for entry in TEMPLATE_REGISTRY)


def test_clause_4_template_covers_close_recorded_with_unavailable_adoption_and_keeps_amounts() -> None:
    body = render_clause_4()
    assert "close_completed_at is recorded" in body
    assert "including where one or more adoption metrics remain unavailable" in body
    assert "within 5 Business Days" in body
    assert "20th Business Day" in body
    assert "EUR 6,000" in body
    assert "does not automatically extend the reporting deadline" in body
    assert "Payment shall not depend on achieving the 40%" in body
    trigger = render_payment_trigger_5()
    assert "Clause 4.6" in trigger
    assert "not conditional on achieving the 40% or 150-of-200 targets" in trigger


def test_clause_10_template_requires_copy_deletion_and_subprocessor_approval_without_names() -> None:
    body = render_clause_10(_clause_10_body())
    assert "delete any existing copies after return" in body
    assert "within 30 days" in body
    assert "certify the deletion in writing" in body
    assert "No sub-processor is authorised" in body
    assert "synthetic data only" in body
    assert "prior written approval" in body
    assert "legal name" in body and "authority" in body
    assert "equivalent" in body
    assert "GmbH" not in body and "Ltd" not in body
    # The existing 30-day retention exception and the 10.4 prohibition remain.
    assert "retention required by Union or Member State law" in body
    assert "10.4 No processing for the Vendor's own purposes" in body


def test_clause_15_template_is_a_full_production_gate() -> None:
    body = render_clause_15(_clause_15_body())
    gate = body[body.index("15.6 ") : body.index("15.7 ")]
    assert "all applicable mandatory conditions" in gate
    assert "risk classification" in gate
    assert "responsibility" in gate
    assert "Customer and the Vendor" in gate
    assert "regardless" in gate
    assert "qualified legal specialist" in gate
    assert "Compliance Lead" in gate
    assert "undetermined" in gate
    assert "Synthetic demonstration" in gate
    assert "until the Customer Compliance Lead confirms in writing that all gaps assigned to the Customer are closed" not in gate


def test_clause_14_template_states_the_verified_extension_conditions() -> None:
    body = render_clause_14(_clause_14_body())
    assert "one-month response deadline" in body
    assert "two further months" in body
    assert "complex requests with notice to the data subject" in body


def test_liability_markers_are_exact_and_amounts_are_untouched() -> None:
    base = "22.1 General cap. Liability shall not exceed EUR 120,000.\n\n22.2 Data protection cap. EUR 240,000."
    rendered = render_clause_22(base)
    assert LIABILITY_CONFIRMATION_MARKER in rendered
    assert LIABILITY_CONFIRMATION_MARKER == "TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW"
    assert base in rendered
    assert "qualified legal counsel" in rendered
    schedule = {
        "schedule": "5",
        "general_cap_eur": 120000,
        "data_protection_and_transfer_cap_eur": 240000,
        "confidentiality_and_ip_cap_eur": 240000,
    }
    changed = render_schedule_5(schedule)
    assert changed["general_cap_eur"] == 120000
    assert changed["data_protection_and_transfer_cap_eur"] == 240000
    assert changed["confidentiality_and_ip_cap_eur"] == 240000
    assert changed["confirmation_status"] == LIABILITY_CONFIRMATION_MARKER
    assert "Qualified legal counsel" in changed["legal_review_note"]
    assert render_liability_reference(
        "19.7 Liability. Liability for breach of this Clause is capped under Clause 22.",
        template="clause-19-liability-reference",
    ).count(LIABILITY_CONFIRMATION_MARKER) == 1


def test_clause_23_and_structured_fields_synchronise_copy_deletion() -> None:
    body = render_clause_23(
        "(a) the Vendor shall return or delete Customer Data under Clause 10.2(g) within 30 days and certify the "
        "deletion in writing; and"
    )
    assert "delete any existing copies after return or deletion" in body
    termination = render_termination_field(
        "7. Exit. The Vendor returns or deletes Customer Data within 30 days and certifies the deletion in writing."
    )
    assert "deletes any existing copies" in termination
    data_protection = render_data_protection_field(
        "3. Sub-processors and audits. Sub-processors require prior written authorisation. The Customer has audit rights.\n\n"
        "8. Documentation and tooling. The Vendor delivers the records of processing register, the access and erasure "
        "tooling (one-month deadline), and the retention schedule with a daily purge.\n\n"
        "10. Liability. Data protection and transfer breaches carry their own cap of EUR 240,000 per party."
    )
    assert "No sub-processor is authorised" in data_protection
    assert "two-month extension" in data_protection
    assert data_protection.count(LIABILITY_CONFIRMATION_MARKER) == 1
    intellectual_property = render_intellectual_property_field(
        "6. Liability. IP infringement and confidentiality liability share a separate cap of EUR 240,000 per party."
    )
    assert LIABILITY_CONFIRMATION_MARKER in intellectual_property


def test_schedule_3_template_does_not_invent_a_subprocessor() -> None:
    schedule = {
        "schedule": "3",
        "sub_processors": "As listed in the DPA under story GDPR-4, with the Customer's prior written authorisation.",
    }
    changed = render_schedule_3(schedule)
    assert changed["schedule"] == "3"
    assert "No sub-processor is authorised" in changed["sub_processors"]
    assert "legal name" in changed["sub_processors"]
    assert "GmbH" not in changed["sub_processors"]
    assert schedule["sub_processors"].startswith("As listed")


def test_compliance_notes_sync_uses_actual_citations_and_records_gaps() -> None:
    document = {
        "clauses": [
            {"number": "6", "citations": ["fd9b26a56d42"], "body": ""},
            {"number": "10", "citations": ["881f0c3b186b"], "body": ""},
            {"number": "11", "citations": ["dbac3ab782d4"], "body": ""},
            {"number": "12", "citations": ["4f9483fda419"], "body": ""},
            {"number": "13", "citations": ["881f0c3b186b"], "body": ""},
            {"number": "14", "citations": ["881f0c3b186b", "44eac8566c68"], "body": ""},
            {"number": "15", "citations": ["259c8c06b6f5"], "body": ""},
            {"number": "18", "citations": ["884cdc7eefd9", "352286f16377"], "body": ""},
        ],
        "compliance_notes": [
            "Personal data (GDPR) flag: addressed in Clauses 10, 11, 12 and 14, and in Schedule 3.",
            "Employment data flag: addressed in Clause 13.",
            "EU AI Act flag: addressed in Clause 15. EVIDENCE GAP: Clause 15 has no citation.",
            "EVIDENCE GAP for Clause 6 (Acceptance): old wording.",
            "EVIDENCE GAP for Clause 14 (GDPR Documentation): old wording.",
            "EVIDENCE GAP for Clause 18 (Service Levels): old wording.",
            "Departure from evidence on liability (Clause 22): old wording.",
            "Data protection timing: M2 processes data from the Customer sandboxes before the DPA.",
        ],
    }
    notes = render_compliance_notes(document, ai_groups=[{"title": "High-risk classification", "ids": ["259c8c06b6f5"]}])
    joined = " ".join(notes)
    assert "Clause 15 cites 259c8c06b6f5" in notes[2]
    assert "works-council" in notes[2]
    assert "44eac8566c68" in notes[0]
    assert "fd9b26a56d42" in notes[3]
    assert "884cdc7eefd9" in notes[5]
    assert LIABILITY_CONFIRMATION_MARKER in notes[6]
    assert "synthetic data only" in notes[7]
    assert "no citation" not in notes[2].lower()
    assert "Clause 15 has no citation" not in joined
    assert len(notes) == 8
    assert AI_ACT_SOURCE_GROUPS  # registry is importable and populated


def test_render_functions_do_not_mutate_the_base_document() -> None:
    base = {"clauses": [{"number": "22", "body": "22.1 Cap EUR 120,000."}], "schedules": [{"schedule": "5"}]}
    before = copy.deepcopy(base)
    render_clause_22(base["clauses"][0]["body"])
    assert base == before
