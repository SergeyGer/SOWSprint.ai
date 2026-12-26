"""Phase 5.13A owner decisions B7-B9 and deterministic Revision 3 assembly tests."""

from __future__ import annotations

import copy
import hashlib

from sowsprint.review import scenario_b as sb
from sowsprint.review import scenario_b_live as sbl
from sowsprint.review import scenario_b_rules as rules
from sowsprint.review import scenario_b_upgrade as upgrade


def _commercial() -> dict:
    return copy.deepcopy(sb.load_scenario_b()["commercial"])


def _reconcile(**overrides):
    values = {
        "kickoff_held": True,
        "blueprint_initial_version_recorded": True,
        "fully_accepted_milestones": (),
        "inflight_milestone": None,
        "accepted_story_points": 0,
        "final_acceptance": False,
        "acceptance_pack_transfer_conditions_met": False,
        "third_party_costs_usd": 0.0,
        "invoiced_usd": 0.0,
        "credited_usd": 0.0,
        "paid_usd": 0.0,
        "refunded_usd": 0.0,
    }
    values.update(overrides)
    return rules.termination_reconciliation(_commercial(), **values)


def test_commercial_record_is_versioned_and_keeps_the_prior_history() -> None:
    commercial = _commercial()
    assert commercial["commercial_record_version"] == "5.16A-1"
    assert commercial["previous_commercial_record_version"] == "5.15A-1"
    assert commercial["previous_commercial_record_file"] == (
        "archive/commercial-terms-v5.15A-1.json"
    )
    archived_path = sb.scenario_b_dir() / "archive" / "commercial-terms-v5.15A-1.json"
    assert archived_path.is_file()
    archived = sb._read_json(archived_path.parent, archived_path.name)
    assert archived["commercial_record_version"] == "5.15A-1"
    assert archived["liability"]["general_cap_usd"] == 480000.0
    assert "increased_aggregate_cap_usd" in archived["liability"]
    # The earlier 5.13A-2 snapshot is still preserved with the pre-IP-summary shape.
    older_history_path = (
        sb.scenario_b_dir() / "archive" / "commercial-terms-v5.13A-2.json"
    )
    older_history = sb._read_json(older_history_path.parent, older_history_path.name)
    assert older_history["commercial_record_version"] == "5.13A-2"
    assert "intellectual_property_liability_statement" not in older_history["liability"]
    older_path = sb.scenario_b_dir() / "archive" / "commercial-terms-v5.12B-1.json"
    older = sb._read_json(older_path.parent, older_path.name)
    assert "commercial_record_version" not in older
    assert "increased_aggregate_cap_usd" not in older["liability"]
    assert rules.validate_commercial_record(commercial, require_current=True) == []
    assert sb.validate_commercial_terms(commercial, sb.load_scenario_b()["blueprint"]["blueprint"]) == []


def test_b7_liability_parameters_are_recorded_without_payment_linkage() -> None:
    liability = _commercial()["liability"]
    assert liability["general_cap_usd"] == 480000.0
    assert liability["increased_aggregate_cap_usd"] == 960000.0
    assert liability["total_limited_liability_cap_usd"] == 960000.0
    assert liability["caps_additive"] is False
    assert liability["same_damage_counted_once"] is True
    assert liability["caps_fixed_independent_of_payments"] is True
    assert set(liability["increased_aggregate_categories"]) == {
        "data-protection breach",
        "intellectual-property infringement",
        "confidentiality breach",
    }
    assert "limitation is prohibited by applicable law" in " ".join(liability["excluded_heads"])
    assert _commercial()["total_value_usd"] == 480000.0
    assert [p["amount_usd"] for p in _commercial()["payments"]] == [
        48000.0,
        72000.0,
        96000.0,
        96000.0,
        96000.0,
        72000.0,
    ]


def test_b8_p1_and_reconciliation_are_recorded_in_terms_and_clauses() -> None:
    commercial = _commercial()
    termination = commercial["termination_reconciliation"]
    assert termination["p1"]["amount_usd"] == 48000.0
    assert termination["p1"]["standalone_mobilisation_fee"] is True
    assert termination["p1"]["conditions_conjunctive"] is True
    assert termination["maximum_aggregate_earned_usd"] == 480000.0
    assert termination["reconciliation"]["overpayment_refund_days"] == 30
    candidate = sb.load_scenario_b()["candidate_artifact"]["document"]
    clauses = {str(c["number"]): c["body"] for c in candidate["clauses"]}
    assert "P1 of USD 48,000" in clauses["15"]
    assert "project kick-off has been held" in clauses["15"]
    assert "initial version of the agreed Blueprint has been recorded" in clauses["15"]
    assert "Credit Note" in clauses["15"]
    assert "ten (10) Business Days following the effective date" in clauses["15"]
    assert "following the earlier of the delivery" in clauses["15"]
    assert "late delivery" in clauses["15"] and "does not extend" in clauses["15"]
    assert "carried forward" in clauses["15"]


def test_b9_retention_severity_and_precedence_are_recorded() -> None:
    commercial = _commercial()
    assert commercial["retention"]["final_acceptance_days"] == 90
    assert commercial["retention"]["early_termination_days"] == 30
    assert commercial["retention"]["earlier_period_applies"] is True
    severity = commercial["service_levels"]["severity_1"]
    assert severity["response_hours"] == 4
    assert severity["restoration_business_days"] == 1
    assert severity["measured_from"] == "incident registration"
    assert commercial["precedence"] == [
        "signature page",
        "Schedule 2 (Commercial Terms)",
        "substantive SOW clauses",
        "Schedule 1 (Delivery Blueprint)",
        "fixed Blueprint SOWB-BLUEPRINT-001",
    ]
    candidate = sb.load_scenario_b()["candidate_artifact"]["document"]
    clauses = {str(c["number"]): c["body"] for c in candidate["clauses"]}
    assert "whichever applicable period occurs earlier" in clauses["10"]
    assert "no acceptable workaround" in clauses["6"]
    assert "responsible Service Manager" in clauses["6"]
    assert "substantive clauses of this Statement of Work" in clauses["17"]
    assert "99.0%" in clauses["6"]
    assert commercial["hypercare_days"] == 30
    assert commercial["warranty_days"] == 90


# B8 automatic reconciliation scenarios -------------------------------------------------


def test_p1_paid_after_conditions_and_no_story_points_has_no_refund() -> None:
    result = _reconcile(invoiced_usd=48000.0, paid_usd=48000.0)
    assert result["earned"]["p1_usd"] == 48000.0
    assert result["reconciliation"]["balance_usd"] == 0.0
    assert result["reconciliation"]["additional_invoice_usd"] == 0.0
    assert result["reconciliation"]["credit_note_usd"] == 0.0
    assert result["reconciliation"]["refund_due_usd"] == 0.0


def test_p1_paid_before_conditions_is_refunded_in_full() -> None:
    result = _reconcile(
        kickoff_held=False,
        blueprint_initial_version_recorded=False,
        invoiced_usd=48000.0,
        paid_usd=48000.0,
    )
    assert result["earned"]["p1_usd"] == 0.0
    assert result["reconciliation"]["credit_note_usd"] == 48000.0
    assert result["reconciliation"]["refund_due_usd"] == 48000.0


def test_p1_invoiced_before_conditions_but_unpaid_creates_credit_note_only() -> None:
    result = _reconcile(
        kickoff_held=False,
        blueprint_initial_version_recorded=False,
        invoiced_usd=48000.0,
        paid_usd=0.0,
    )
    assert result["reconciliation"]["credit_note_usd"] == 48000.0
    assert result["reconciliation"]["refund_due_usd"] == 0.0


def test_p1_paid_plus_m1_accepted_and_p2_not_invoiced_invoices_the_difference() -> None:
    result = _reconcile(
        fully_accepted_milestones=["M1"],
        invoiced_usd=48000.0,
        paid_usd=48000.0,
    )
    assert result["earned"]["earned_usd"] == 120000.0
    assert result["reconciliation"]["additional_invoice_usd"] == 72000.0
    assert result["reconciliation"]["credit_note_usd"] == 0.0
    assert result["reconciliation"]["refund_due_usd"] == 0.0


def test_all_obligations_complete_and_paid_reconciles_to_zero() -> None:
    result = _reconcile(
        fully_accepted_milestones=["M1", "M2", "M3", "M4"],
        final_acceptance=True,
        acceptance_pack_transfer_conditions_met=True,
        invoiced_usd=480000.0,
        paid_usd=480000.0,
    )
    assert result["earned"]["earned_usd"] == 480000.0
    assert result["reconciliation"]["balance_usd"] == 0.0
    assert result["reconciliation"]["additional_invoice_usd"] == 0.0
    assert result["reconciliation"]["credit_note_usd"] == 0.0
    assert result["reconciliation"]["refund_due_usd"] == 0.0


def test_earned_calculation_above_the_cap_is_capped() -> None:
    result = _reconcile(
        fully_accepted_milestones=["M1", "M2", "M3", "M4"],
        final_acceptance=True,
        acceptance_pack_transfer_conditions_met=True,
        third_party_costs_usd=20000.0,
        invoiced_usd=480000.0,
        paid_usd=480000.0,
    )
    assert result["earned"]["uncapped_total_usd"] == 500000.0
    assert result["earned"]["earned_usd"] == 480000.0
    assert result["earned"]["cap_applied"] is True


def test_tracking_keeps_earned_invoiced_credited_paid_and_refunded_separate() -> None:
    result = _reconcile(
        kickoff_held=False,
        blueprint_initial_version_recorded=False,
        invoiced_usd=48000.0,
        credited_usd=0.0,
        paid_usd=48000.0,
        refunded_usd=0.0,
    )
    assert result["tracking"] == {
        "earned_usd": 0.0,
        "invoiced_usd": 48000.0,
        "credited_usd": 0.0,
        "paid_usd": 48000.0,
        "refunded_usd": 0.0,
    }


def test_pro_rata_unfinished_milestone_uses_accepted_story_points() -> None:
    result = _reconcile(
        inflight_milestone="M2",
        accepted_story_points=9,
        invoiced_usd=48000.0,
        paid_usd=48000.0,
    )
    assert result["earned"]["pro_rata"]["pro_rata_usd"] == 48000.0
    assert result["earned"]["earned_usd"] == 96000.0
    assert result["reconciliation"]["additional_invoice_usd"] == 48000.0


# Deterministic Revision 3 assembly ----------------------------------------------------


def test_revision_3_builder_changes_only_the_decision_scoped_content() -> None:
    saved = upgrade.load_saved_revision_document()
    parent = saved["document"]
    bundle = upgrade.build_scenario_b_revision_3_candidate(
        parent,
        generated_at="2026-12-25T16:30:00Z",
    )
    summary = bundle["change_summary"]
    assert summary["changed_clause_numbers"] == sorted(rules.SCENARIO_B_RULES_VERSION and [
        "6",
        "7",
        "9",
        "10",
        "15",
        "17",
    ])
    assert summary["unexpected_changed_clause_numbers"] == []
    assert summary["unexpected_changed_fields"] == []
    assert summary["material_regression"] is False
    assert bundle["validation"]["ok"] is True
    assert bundle["validation"]["consistency"] == []
    assert bundle["validation"]["semantic"]["ok"] is True
    assert bundle["validation"]["semantic"]["claims_verified"] == 37
    parent_clauses = {c["number"]: c for c in parent["clauses"]}
    candidate_clauses = {c["number"]: c for c in bundle["document"]["clauses"]}
    assert candidate_clauses["5"]["body"] == parent_clauses["5"]["body"]
    assert candidate_clauses["8"]["body"] == parent_clauses["8"]["body"]
    assert candidate_clauses["4"]["body"] == parent_clauses["4"]["body"]
    assert candidate_clauses["15"]["body"] != parent_clauses["15"]["body"]
    assert candidate_clauses["15"]["citations"] != parent_clauses["15"]["citations"]
    assert bundle["document"]["payment_schedule"][0]["trigger"] != (
        parent["payment_schedule"][0]["trigger"]
    )
    assert bundle["document"]["schedules"][1]["liability_increased_aggregate_cap_usd"] == 960000.0


def test_revision_3_builder_is_deterministic_and_exposes_acceptance_expectations() -> None:
    saved = upgrade.load_saved_revision_document()
    first = upgrade.build_scenario_b_revision_3_candidate(
        saved["document"], generated_at="2026-12-25T16:30:00Z"
    )
    second = upgrade.build_scenario_b_revision_3_candidate(
        saved["document"], generated_at="2026-12-25T16:30:00Z"
    )
    assert first["document_sha256"] == second["document_sha256"]
    expectations = upgrade.revision_3_acceptance_expectations()
    assert expectations["expected_changed_clauses"] == set(first["expected_changed_clauses"])
    assert expectations["expected_changed_fields"] == set(first["expected_changed_fields"])
    assert expectations["document_revision_field"] == 2
    assert expectations["record_revision"] == 3


def test_revision_3_candidate_acceptance_signature_keeps_the_rule_exact() -> None:
    """Candidate Acceptance remains the unchanged real evaluator; expected fields are bound."""
    import inspect

    parameters = inspect.signature(sbl.candidate_acceptance).parameters
    assert "expected_changed_fields" in parameters
    assert parameters["expected_changed_fields"].default is None


def test_saved_revision_2_audit_history_is_still_verifiable() -> None:
    from sowsprint.review import scenario_b_audit_trail as trail

    saved = upgrade.load_saved_revision_document()
    verification = trail.verify_audit_store(
        upgrade.live_audit_trail_root()
    )
    assert verification["ok"] is True
    assert saved["audit_entry_id"].startswith("0002-")
    assert saved["document_sha256"]


def test_archived_priority_snapshots_are_byte_identical_to_the_preserved_hashes() -> None:
    archive = sb.scenario_b_dir() / "archive"
    expected = {
        "commercial-terms-v5.12B-1.json": (
            "3ff5c453e3b4abb574228a1ae16081c0ada3adc06f9a5d5340cfb23b9dc16458"
        ),
        "semantic-support-matrix-v5.12B-1.json": (
            "a67a5859facfd50cf2e34d53dd12dca3e261520d92ed4211e0a8b6d0d63b2c26"
        ),
        "controlled-live-config-v1.0.0.json": (
            "0857be2655565d34aed641c6b7030a54d7e3d4f576d9d34fd805150fb345a628"
        ),
    }
    for name, digest in expected.items():
        assert hashlib.sha256((archive / name).read_bytes()).hexdigest() == digest
