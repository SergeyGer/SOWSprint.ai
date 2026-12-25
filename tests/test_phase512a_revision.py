"""Phase 5.12A deterministic Revision 7 regressions.

These tests are offline. They verify the owner decisions A1 to A8, the Blueprint
v1.2 identity and change history, the commercial protections, the PDF with all
six appendices and the previously fixed defects.  The saved-run persistence
checks live in ``test_phase512a_saved_run.py``.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

from pypdf import PdfReader

from sowsprint.review.pdf_consistency import verify_pdf_consistency
from sowsprint.review.phase511 import (
    BLUEPRINT_BASELINE_SHA256,
    blueprint_sha,
)
from sowsprint.review.phase512a import (
    BLUEPRINT_ID,
    BLUEPRINT_PREVIOUS_SHA256,
    BLUEPRINT_VERSION,
    CANDIDATE_DOCUMENT_REVISION,
    CANDIDATE_REVISION,
    OBJECTIVE_DEFINITION_OF_DONE,
    OLD_PRODUCT_OWNER_DOD,
    OWNER_DECISIONS,
    PHASE512A_RECORD_VERSION,
    build_revision7_document,
    calculate_service_credit,
    recurrence_control_report_phase512a,
    validate_blueprint_change_phase512a,
)

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs" / "fin-509"
CANDIDATE = DOCS / "phase5.12a-revision-7-candidate.json"
CANDIDATE_PDF = DOCS / "phase5.12a-revision-7-candidate.pdf"
BLUEPRINT = DOCS / "phase5.12a-blueprint-v1.2.json"
OWNER = DOCS / "phase5.12a-owner-decisions.json"
COMMERCIAL = DOCS / "phase5.12a-commercial-integrity.json"
DIFF = DOCS / "phase5.12a-revision-7-diff.md"
FINDINGS = DOCS / "phase5.12a-findings-matrix.md"
REV6_INPUT = DOCS / "phase5.11-revision-6-audit2-input.json"
REV6_BLUEPRINT = DOCS / "phase5.11-blueprint.json"


def _artifact() -> dict:
    return json.loads(CANDIDATE.read_text(encoding="utf-8"))


def _document() -> dict:
    return _artifact()["document"]


def _clause(document: dict, number: str) -> str:
    return next(
        str(item.get("body") or "")
        for item in document.get("clauses") or []
        if str(item.get("number")) == number
    )


def _schedule(document: dict, identifier: str) -> dict:
    return next(
        item
        for item in document.get("schedules") or []
        if str(item.get("schedule") or item.get("id")) == identifier
    )


def _blueprint_payload() -> dict:
    return _artifact()["blueprint"]


def _stories(blueprint: dict) -> list[dict]:
    return [
        story
        for milestone in blueprint.get("milestones") or []
        for epic in milestone.get("epics") or []
        for story in epic.get("stories") or []
    ]


def _canonical_sha(value: object) -> str:
    material = json.dumps(
        value, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def test_candidate_is_prepared_only_and_all_deterministic_checks_pass() -> None:
    artifact = _artifact()
    assert artifact["phase"] == "5.12A"
    assert artifact["candidate_revision"] == CANDIDATE_REVISION == 7
    assert artifact["document_revision_field"] == CANDIDATE_DOCUMENT_REVISION == 6
    assert artifact["base_working_revision"] == 1
    assert artifact["carried_reference_revision"] == 6
    assert artifact["candidate_only"] is True
    assert artifact["audited"] is False
    assert artifact["accepted"] is False
    assert artifact["working"] is False
    assert artifact["promoted"] is False
    assert artifact["revisions_1_6_remain_unchanged"] is True
    assert artifact["human_approval_status"] == "NOT_REQUESTED"
    assert artifact["publication_eligibility"] == "NOT_ELIGIBLE"
    assert artifact["llm_calls"] == 0
    assert artifact["live_calls"] == 0
    assert artifact["network_calls"] == 0
    assert artifact["paid_calls"] == 0
    assert artifact["spend_usd"] == 0.0
    assert artifact["all_deterministic_checks_passed"] is True
    assert artifact["document_sha256"] == _canonical_sha(artifact["document"])
    assert artifact["validations"]["phase512a_targets"]["ok"] is True
    assert artifact["validations"]["recurrence_control"]["ok"] is True
    assert artifact["validations"]["commercial_integrity"]["ok"] is True
    assert artifact["validations"]["blueprint_change"]["ok"] is True
    assert artifact["validations"]["model_validation"]["ok"] is True
    assert artifact["validations"]["pdf_consistency"]["ok"] is True
    assert artifact["validations"]["six_appendices"]["ok"] is True
    assert artifact["validations"]["historical_integrity"]["unchanged"] is True
    assert artifact["validations"]["historical_integrity"]["candidate_persisted"] is False


def test_blueprint_v12_preserves_versions_hashes_and_change_history() -> None:
    blueprint = _blueprint_payload()
    blueprint_file = json.loads(BLUEPRINT.read_text(encoding="utf-8"))
    assert blueprint_file["blueprint_id"] == BLUEPRINT_ID
    assert blueprint_file["blueprint_version"] == BLUEPRINT_VERSION == "1.2"
    assert blueprint_file["blueprint_sha256"] == blueprint_sha(blueprint)
    assert blueprint_file["previous_versions"][0]["version"] == "1.0"
    assert blueprint_file["previous_versions"][0]["sha256"] == BLUEPRINT_BASELINE_SHA256
    assert blueprint_file["previous_versions"][1]["version"] == "1.1"
    assert blueprint_file["previous_versions"][1]["sha256"] == BLUEPRINT_PREVIOUS_SHA256
    assert blueprint["version"] == "1.2"
    assert blueprint["version_history"][0]["sha256"] == BLUEPRINT_BASELINE_SHA256
    assert blueprint["version_history"][1]["sha256"] == BLUEPRINT_PREVIOUS_SHA256
    assert blueprint["change_history"][0]["version"] == "1.2"
    assert blueprint["change_history"][0]["owner_decisions"] == ["A1", "A2", "A3"]
    assert blueprint["change_history"][0]["prior_sha256"] == BLUEPRINT_PREVIOUS_SHA256
    stories = _stories(blueprint)
    assert len(stories) == 30
    assert sum(int(story["story_points"]) for story in stories) == 163
    assert len(blueprint["milestones"]) == 5
    assert blueprint["estimated_total_points"] == 163
    assert blueprint["estimated_duration_weeks"] == 12
    assert blueprint["definition_of_done"] == list(OBJECTIVE_DEFINITION_OF_DONE)
    assert len(blueprint["definition_of_done"]) == 5
    assert OLD_PRODUCT_OWNER_DOD not in json.dumps(blueprint)
    assert "99.5% monthly target is proposed" not in json.dumps(blueprint)
    assert "to be confirmed by the client" not in json.dumps(blueprint).lower()

    schedule6 = _schedule(_document(), "6")
    assert schedule6["blueprint_version"] == "1.2"
    assert schedule6["blueprint_sha256"] == blueprint_sha(blueprint)
    assert schedule6["previous_blueprint_sha256"] == BLUEPRINT_PREVIOUS_SHA256
    assert schedule6["baseline_blueprint_sha256"] == BLUEPRINT_BASELINE_SHA256
    assert schedule6["version_history"] == blueprint["version_history"]
    assert schedule6["change_history"] == blueprint["change_history"]
    assert schedule6["definition_of_done"] == list(OBJECTIVE_DEFINITION_OF_DONE)
    assert _document()["blueprint_id"] == BLUEPRINT_ID
    assert _document()["blueprint_version"] == "1.2"
    assert _document()["blueprint_sha256"] == blueprint_sha(blueprint)


def test_blueprint_v12_change_validation_and_deterministic_build() -> None:
    previous = json.loads(REV6_BLUEPRINT.read_text(encoding="utf-8"))["payload"]
    blueprint = _blueprint_payload()
    assert blueprint_sha(previous) == BLUEPRINT_PREVIOUS_SHA256
    change = validate_blueprint_change_phase512a(previous, blueprint)
    assert change["ok"] is True
    assert change["unauthorised_changed_paths"] == []
    assert change["candidate_sha256"] == blueprint_sha(blueprint)

    changed = copy.deepcopy(blueprint)
    changed["milestones"][0]["epics"][0]["stories"][0]["story_points"] += 1
    assert validate_blueprint_change_phase512a(previous, changed)["ok"] is False
    changed = copy.deepcopy(blueprint)
    changed["definition_of_done"].append("A new product-owner condition.")
    assert validate_blueprint_change_phase512a(previous, changed)["ok"] is False
    changed = copy.deepcopy(blueprint)
    changed["version_history"][1]["sha256"] = "0" * 64
    assert validate_blueprint_change_phase512a(previous, changed)["ok"] is False

    rev6 = json.loads(REV6_INPUT.read_text(encoding="utf-8"))["document"]
    rebuilt_document, rebuilt_blueprint = build_revision7_document(
        rev6, previous_blueprint=previous
    )
    assert rebuilt_document == _document()
    assert rebuilt_blueprint == blueprint
    assert _canonical_sha(rebuilt_document) == _artifact()["document_sha256"]


def test_clause_3_6_blueprint_acceptance_and_payment_triggers_are_consistent() -> None:
    document = _document()
    clause3 = _clause(document, "3")
    clause6 = _clause(document, "6")
    process = str(document.get("acceptance_process") or "")
    for text in (clause3, clause6, process):
        assert "Definition of Done" in text
    assert "Completion and acceptance are separate events" in clause3
    assert "technical story readiness" in clause3
    assert "milestone completion" in clause3
    assert "demonstration" in clause3
    assert "milestone business acceptance" in clause3
    assert "entitlement to payment" in clause3
    assert "milestone completion does not require the Customer's product-owner acceptance" in clause3
    assert "Technical completion, demonstration or use alone does not entitle the Vendor to payment" in clause3
    assert "product-owner's acceptance of the stories is exercised as part of the Customer's milestone business acceptance decision" in clause6
    assert "is not a condition of technical story readiness or milestone completion" in clause6
    assert "10-Business-Day review period" in clause6
    assert "Reminder Notice" in clause6
    assert "5-Business-Day cure period" in clause6
    assert "deemed accepted" in clause6
    assert "Silence cannot cure an unmet Acceptance Criterion, an unmet Definition of Done requirement or a missing mandatory legal or regulatory approval" in clause6
    assert "10 Business Days" in process
    assert "5 Business Day cure period" in process
    assert "Silence cannot cure an unmet technical criterion or a missing mandatory legal or regulatory approval" in process
    assert "product-owner's acceptance of the stories is part of this milestone business acceptance decision" in process
    assert "all material acceptance criteria" not in clause3
    assert "all material acceptance criteria" not in clause6
    assert "Minor defects that do not materially impair" not in clause6
    assert OLD_PRODUCT_OWNER_DOD not in json.dumps(document)
    assert len(_schedule(document, "6")["definition_of_done"]) == 5
    assert "story-level Definition of Done decisions" not in clause6.lower()
    triggers = [str(item.get("trigger") or "") for item in document["payment_schedule"][:5]]
    assert all("Acceptance of M" in item for item in triggers)
    assert all("milestone business acceptance event" in item for item in triggers)
    assert all("Technical completion or demonstration alone does not trigger payment" in item for item in triggers)
    assert all("product-owner's story acceptance is part of this business acceptance event" in item for item in triggers)
    assert all("all mandatory milestone deliverables" in item for item in triggers)
    assert all("all Acceptance Criteria of the relevant stories" in item for item in triggers)
    assert all("all applicable Definition of Done requirements" in item for item in triggers)
    assert all("milestone demonstration held" in item for item in triggers)
    assert all("partial or operational use alone does not trigger payment" in item.lower() for item in triggers)
    schedule1 = _schedule(document, "1")
    assert "milestone business acceptance" in schedule1["payment_entitlement"].lower()
    assert "Technical completion and demonstration alone do not entitle payment" in schedule1["acceptance_basis"]
    assert "product-owner acceptance is part of business acceptance" in schedule1["completion_basis"]


def test_availability_99_5_is_mandatory_everywhere() -> None:
    document = _document()
    clause5 = _clause(document, "5")
    clause18 = _clause(document, "18")
    clause21 = _clause(document, "21")
    clause3 = _clause(document, "3")
    schedule4 = _schedule(document, "4")
    process = str(document.get("acceptance_process") or "")
    blueprint = _blueprint_payload()
    assert "18.2 Availability target. The agreed SLA is a 99.5% monthly availability target" in clause18
    assert "mandatory for this synthetic demonstration" in clause18
    assert "not preliminary and requires no separate or renewed Customer confirmation" in clause18
    assert "99.5%" in clause5
    assert "99.5% monthly" in clause21
    assert "Clause 5(g)(ii)" not in json.dumps(document)
    assert "Clause 5(g)(v)" not in json.dumps(document)
    assert "written confirmation of the availability target" not in clause5
    assert "written confirmation of the service-credit terms" not in clause5
    assert "99.5% applies by default" not in json.dumps(document)
    assert "requires renewed commercial confirmation" not in json.dumps(document)
    assert schedule4["availability_target"] == "99.5% monthly (mandatory for this synthetic demonstration)"
    assert "confirmed" in schedule4["availability_status"]
    assert "mandatory service level" in schedule4["availability_status"]
    assert "no separate or renewed Customer confirmation" in schedule4["availability_status"]
    assert "post-launch actual availability result is not an M5 acceptance condition" in clause3
    assert "post-launch actual availability result is not an M5 acceptance condition" in process
    nfr = next(item for item in blueprint["non_functional_requirements"] if item.startswith("Availability:"))
    assert "confirmed mandatory 99.5% target" in nfr
    assert "not preliminary" in nfr
    rel3 = next(story for story in _stories(blueprint) if story["key"] == "REL-3")
    assert any("mandatory 99.5% target" in str(item.get("then")) for item in rel3["acceptance_criteria"])
    notes = [str(note) for note in document.get("compliance_notes") or []]
    note18 = next(note for note in notes if note.startswith("EVIDENCE GAP for Clause 18"))
    assert "confirmed as a mandatory service level" in note18
    assert "no renewed or separate Customer confirmation" in note18


def test_service_credit_calculation_boundaries_partial_month_and_cap() -> None:
    assert calculate_service_credit(availability_percent=99.5)["credit_eur"] == 0
    assert calculate_service_credit(availability_percent=99.6)["credit_eur"] == 0
    assert calculate_service_credit(availability_percent=99.499)["credit_eur"] == 0
    assert calculate_service_credit(availability_percent=99.4)["credit_eur"] == 500
    assert calculate_service_credit(availability_percent=99.39)["credit_eur"] == 500
    assert calculate_service_credit(availability_percent=99.3)["credit_eur"] == 1_000
    assert calculate_service_credit(availability_percent=99.0)["credit_eur"] == 2_500
    assert calculate_service_credit(availability_percent=98.9)["credit_eur"] == 3_000
    assert calculate_service_credit(availability_percent=98.9)["cap_applied"] is False
    assert calculate_service_credit(availability_percent=98.8)["credit_eur"] == 3_000
    assert calculate_service_credit(availability_percent=98.8)["cap_applied"] is True
    assert calculate_service_credit(availability_percent=0)["credit_eur"] == 3_000

    partial = calculate_service_credit(
        period_minutes=14_400, downtime_minutes=144, partial_month=True
    )
    assert partial["availability_percent"] == 99.0
    assert partial["full_steps"] == 5
    assert partial["credit_eur"] == 2_500
    assert partial["cap_applied"] is False
    assert partial["partial_month"] is True
    assert partial["period_minutes"] == 14_400
    capped_partial = calculate_service_credit(
        period_minutes=14_400, downtime_minutes=288, partial_month=True
    )
    assert capped_partial["availability_percent"] == 98.0
    assert capped_partial["full_steps"] == 15
    assert capped_partial["credit_eur"] == 3_000
    assert capped_partial["cap_applied"] is True

    document = _document()
    clause18 = _clause(document, "18")
    schedule4 = _schedule(document, "4")
    assert "EUR 500" in clause18
    assert "maximum of EUR 3,000 per calendar month" in clause18
    assert "Only downtime not excluded under Clause 18.4 counts" in clause18
    assert "calculated automatically" in clause18
    assert "For a partial calendar month" in clause18
    assert "no extrapolation to a full month is used" in clause18
    assert "do not affect the Customer's termination rights under Clause 23" in clause18
    assert "no service credit accrues" not in clause18
    assert "become binding only once the Customer confirms" not in clause18
    assert schedule4["service_credit_rate_eur"] == 500
    assert schedule4["service_credit_cap_eur"] == 3_000
    assert "partial calendar month" in schedule4["service_credit_partial_month"].lower()
    assert "Clause 23" in schedule4["termination_rights"]


def test_clause_4_6_d_has_deadlines_expert_mechanism_and_no_automatic_100_percent() -> None:
    document = _document()
    clause4 = _clause(document, "4")
    trigger = str(document["payment_schedule"][5]["trigger"])
    for phrase in (
        "The undisputed part of the affected payment remains payable",
        "shall be paid on time",
        "review the disputed part within 5 Business Days",
        "refer the disputed part to an independent expert",
        "determine the disputed part within 10 Business Days after appointment",
        "President of the Chamber of Commerce and Industry for Berlin",
        "appointment procedure of the German Arbitration Institute",
        "documented performance",
        "documented causes of data unavailability",
        "responsibility of each party",
        "no payment of 100% of it, occurs automatically merely because no decision is reached",
        "Where measurement is prevented solely by a documented Customer dependency",
        "Where Vendor failure prevents measurement",
        "subject to paragraphs (b) to (f)",
        "same EUR 6,000 report payment",
    ):
        assert phrase in clause4, phrase
    assert "no payment of 100% of a disputed amount occurs automatically" in trigger
    assert "Steering Committee reviews within 5 Business Days" in trigger
    assert "independent expert determines the disputed part within 10 Business Days after appointment" in trigger


def test_clause_23_3_success_report_components_cap_and_no_double_payment() -> None:
    document = _document()
    clause23 = _clause(document, "23")
    clause4 = _clause(document, "4")
    trigger = str(document["payment_schedule"][5]["trigger"])
    assert "Where the Customer terminates for convenience under this Clause 23.3" in clause23
    assert "termination is not caused by a Vendor breach" in clause23
    assert "EUR 6,000 for a fully prepared, delivered and compliant Success Measurement Report, subject to Clause 4.6" in clause23
    assert "each valued at EUR 1,500" in clause23
    assert clause23.count("(25%)") == 4
    assert "data preparation and validation (25%)" in clause23
    assert "monthly-close performance analysis (25%)" in clause23
    assert "adoption metrics analysis (25%)" in clause23
    assert "final report preparation and delivery (25%)" in clause23
    assert "A component is payable only if it was objectively completed and delivered" in clause23
    assert "Unavailable metrics follow the documentation and allocation rules in Clauses 4.5 and 4.6" in clause23
    assert "No double payment applies" in clause23
    assert "shall never exceed EUR 6,000" in clause23
    assert "nothing is payable for Vendor obligations not performed" in clause23
    assert "No amount is payable for a Vendor obligation that was not performed" in clause4
    assert "same EUR 6,000 report payment" in clause4
    assert "Clause 23.3(c)" in clause4
    assert "Clause 23.3(c)" in trigger
    assert "never exceeds EUR 6,000" in trigger
    schedule1 = _schedule(document, "1")
    assert schedule1["total_eur"] == 120_000
    assert [item["amount_eur"] for item in schedule1["milestones"]] == [18_000, 24_000, 30_000, 18_000, 24_000]
    assert schedule1["post_delivery"]["amount_eur"] == 6_000


def test_audit_rights_triggers_and_urgent_override() -> None:
    document = _document()
    clause10 = _clause(document, "10")
    start = clause10.index("(h) make available")
    end = clause10.index("10.3 Sub-processors")
    audit = clause10[start:end]
    assert "once per calendar year on at least 10 Business Days' written notice" in audit
    assert "indications of non-compliance" in audit
    assert "after any personal-data incident or personal data breach" in audit
    assert "verify the Vendor's Article 28 GDPR obligations" in audit
    assert "at the request of a competent supervisory authority" in audit
    assert "does not prevent or delay an urgent audit required by a competent supervisory authority" in audit
    assert "by mandatory law" in audit
    assert "notice shall be given as soon as practicable" in audit
    assert "once per year and additionally after any personal data breach" not in clause10
    assert "audit rights under Clause 10.2(h)" in str(document.get("data_protection") or "")
    assert "indications of non-compliance" in str(document.get("data_protection") or "")
    assert "urgent mandatory audit" in str(document.get("data_protection") or "")


def test_commercial_integrity_total_six_payments_100_percent_and_caps() -> None:
    artifact = _artifact()
    report = artifact["validations"]["commercial_integrity"]
    assert report["ok"] is True
    assert all(item["ok"] for item in report["checks"])
    assert report["expected_total_eur"] == 120_000
    assert report["expected_payment_amounts"] == [18_000, 24_000, 30_000, 18_000, 24_000, 6_000]
    assert report["expected_payment_percentages"] == [15.0, 20.0, 25.0, 15.0, 20.0, 5.0]
    assert sum(report["expected_payment_percentages"]) == 100.0
    assert report["observed_payment_amounts"] == [18_000, 24_000, 30_000, 18_000, 24_000, 6_000]
    assert report["observed_payment_percentages"] == [15.0, 20.0, 25.0, 15.0, 20.0, 5.0]
    document = _document()
    schedule5 = _schedule(document, "5")
    assert schedule5["general_cap_eur"] == 120_000
    assert schedule5["data_protection_and_transfer_cap_eur"] == 240_000
    assert schedule5["confidentiality_and_ip_cap_eur"] == 240_000
    assert schedule5["commercial_confirmation_status"] == "confirmed by synthetic owner"
    assert schedule5["legal_review_status"] == "pending"
    assert schedule5["signature_eligibility"] == "blocked until mandatory conditions met"
    assert "pro-rata" in _clause(document, "23")
    assert "15 Business Days" in _clause(document, "23")
    assert "no loss is recovered twice" in _clause(document, "22").lower()
    assert "Nothing in this SOW limits liability" in _clause(document, "22")
    assert "TO BE CONFIRMED BY CLIENT" not in json.dumps(document)
    checks = {item["name"]: item for item in report["checks"]}
    assert checks["distinct_eur_amounts_reconciled_for_a5_components"]["ok"] is True
    assert checks["distinct_percentages_reconciled_for_a5_components"]["ok"] is True
    assert report["phase512a_reconciliation"]["new_eur_amounts"] == [1_500]
    assert report["phase512a_reconciliation"]["new_percentages"] == [25.0]
    assert checks["single_success_report_payment"]["ok"] is True
    assert checks["report_fee_no_double_payment"]["ok"] is True
    assert checks["no_automatic_100_percent_disputed_payment"]["ok"] is True


def test_all_six_appendices_present_in_pdf_and_structured_consistency() -> None:
    artifact = _artifact()
    document = artifact["document"]
    reader = PdfReader(str(CANDIDATE_PDF))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    result = verify_pdf_consistency(
        document,
        text,
        require_all_schedules=True,
        expected_schedules=tuple(f"Schedule {number}" for number in range(1, 7)),
    )
    assert result["ok"] is True, [item for item in result["checks"] if not item["ok"]]
    assert result["schedules_checked"] == 6
    for identifier in (
        "Schedule 1",
        "Schedule 2",
        "Schedule 3",
        "Schedule 4",
        "Schedule 5",
        "Schedule 6",
    ):
        assert identifier in text
    assert len(reader.pages) == artifact["pdf"]["pages"]
    assert hashlib.sha256(CANDIDATE_PDF.read_bytes()).hexdigest() == artifact["pdf"]["sha256"]
    assert artifact["pdf"]["all_appendices_checked"] is True
    assert artifact["pdf"]["schedules_rendered"] == 6
    assert "REVISION 7 CANDIDATE" in text
    assert "NOT AUDITED" in text
    schedule6 = _schedule(document, "6")
    assert len(
        [
            story
            for milestone in schedule6["milestones"]
            for epic in milestone["epics"]
            for story in epic["stories"]
        ]
    ) == 30
    assert schedule6["estimated_total_points"] == 163
    assert len(schedule6["milestones"]) == 5
    assert len(schedule6["definition_of_done"]) == 5
    assert schedule6["version_history"][0]["sha256"] == BLUEPRINT_BASELINE_SHA256
    assert schedule6["version_history"][1]["sha256"] == BLUEPRINT_PREVIOUS_SHA256


def test_previously_fixed_defects_remain_fixed() -> None:
    document = _document()
    clause14 = _clause(document, "14")
    clause10 = _clause(document, "10")
    clause13 = _clause(document, "13")
    clause15 = _clause(document, "15")
    clause20 = _clause(document, "20")
    clause21 = _clause(document, "21")
    clause24 = _clause(document, "24")
    clause14_citations = next(
        list(item.get("citations") or [])
        for item in document.get("clauses") or []
        if str(item.get("number")) == "14"
    )
    assert "44eac8566c68" in clause14_citations
    assert "two further months" in clause14
    assert "20th Business Day" in _clause(document, "4")
    assert "all applicable mandatory conditions" in clause15
    assert "No sub-processor is authorised" in clause10
    assert "unlawfulness has been removed" in clause10
    assert "Customer confirmation of an instruction is not permission for unlawful processing" in clause10
    assert "exclusive, worldwide rights of use" in clause20
    assert "outright assignment" in clause20.lower()
    assert "restricted GDPR compliance workflow" in clause13
    assert "documented Works Council agreement" in clause13
    assert "usage analytics remain disabled in production" in clause13
    assert "No acceptance by use" in _clause(document, "6")
    assert "where no legal retention obligation applies" in clause14
    assert "Union or Member State law requires the Vendor to retain records" in clause14
    assert "If the Vendor receives a data subject request directly" in clause10
    assert "forward that request to the Customer without undue delay" in clause10
    assert "not presented as automatically shortening any statutory right or limitation period" in clause21
    assert "legal review status: pending" in clause21
    assert "subject to mandatory law" in clause24
    assert "Legal review of applicability remains pending" in clause24
    recurrence = recurrence_control_report_phase512a(document)
    assert recurrence["ok"] is True
    assert all(probe["ok"] for probe in recurrence["probes"])
    assert any(probe.get("open") for probe in recurrence["probes"])
    assert "version 1.2" in recurrence["probes"][7]["requirement"]


def test_owner_decisions_a1_to_a8_are_versioned_linked_and_do_not_simulate_legal_confirmations() -> None:
    payload = json.loads(OWNER.read_text(encoding="utf-8"))
    assert payload["record_version"] == PHASE512A_RECORD_VERSION == "5.12A-1"
    assert payload["synthetic_demo_only"] is True
    assert payload["not_legal_advice"] is True
    assert payload["all_previous_decisions_remain_valid"] is True
    assert payload["decision_count"] == 8
    assert [item["id"] for item in payload["decisions"]] == [
        "A1",
        "A2",
        "A3",
        "A4",
        "A5",
        "A6",
        "A7",
        "A8",
    ]
    by_id = {item["id"]: item for item in OWNER_DECISIONS}
    assert "clar-323b50ff0748e6ea" in by_id["A1"]["refines_answers"]
    assert "OD-8" in by_id["A1"]["refines_owner_decisions"]
    assert "clar-cc97f81c4a5bbb0d" in by_id["A4"]["refines_answers"]
    assert "OD-5" in by_id["A4"]["refines_owner_decisions"]
    assert "clar-2f49050f177f1b51" in by_id["A5"]["refines_answers"]
    assert "OD-15" in by_id["A6"]["refines_owner_decisions"]
    assert "LG-1" in by_id["A7"]["decision"]
    assert "not audited" in by_id["A8"]["decision"]
    assert payload["legal_separation"]["status"] == "separate_conditions_not_simulated"
    assert any("LG-1" in item for item in payload["legal_separation"]["gates"])
    assert any("DPO" in item for item in payload["legal_separation"]["gates"])
    assert payload["commercial_integrity"]["total_eur"] == 120_000
    assert payload["commercial_integrity"]["payment_amounts_eur"] == [
        18_000,
        24_000,
        30_000,
        18_000,
        24_000,
        6_000,
    ]
    assert sum(payload["commercial_integrity"]["payment_percentages"]) == 100.0
    assert payload["commercial_integrity"]["total_changed"] is False
    assert payload["commercial_integrity"]["payment_schedule_changed"] is False
    assert payload["revision_7"]["candidate_revision"] == 7
    assert payload["revision_7"]["status"] == "candidate_only_not_audited_not_accepted_not_working"
    assert payload["blueprint"]["blueprint_version"] == "1.2"
    assert payload["blueprint"]["blueprint_sha256"] == blueprint_sha(_blueprint_payload())


def test_artifacts_include_diff_findings_and_commercial_matrix() -> None:
    diff = DIFF.read_text(encoding="utf-8")
    assert "Revision 1 → Revision 7" in diff
    assert "Revision 6 → Revision 7" in diff
    assert "Blueprint v1.1 → v1.2" in diff
    assert "### Clause 3" in diff
    assert "### Clause 6" in diff
    assert "### Clause 23" in diff
    assert "### Schedule 6" in diff
    assert "Changed clauses:" in diff
    findings = FINDINGS.read_text(encoding="utf-8")
    for decision in ("A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8"):
        assert f"| {decision} |" in findings
    assert "P511-A2-F1" in findings
    assert "P511-A2-F5" in findings
    assert "Commercial integrity checks" in findings
    assert "Previously fixed defects (recurrence controls)" in findings
    commercial = json.loads(COMMERCIAL.read_text(encoding="utf-8"))
    assert commercial["ok"] is True
    assert commercial["phase512a_rules_version"] == "5.12A-1"
    assert commercial["expected_total_eur"] == 120_000
    assert commercial["phase512a_reconciliation"]["allowed_new_eur_amounts"] == [1_500]
    assert commercial["phase512a_reconciliation"]["allowed_new_percentages"] == [25.0]
