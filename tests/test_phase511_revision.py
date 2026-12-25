"""Phase 5.11 deterministic Revision 6 owner-decision regressions.

These tests are offline and do not touch the saved run.  The saved-run
persistence assertions live in ``test_phase511_saved_run.py`` and are skipped
when the local databases are unavailable.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest
from pypdf import PdfReader

from sowsprint.export.sow_markdown import render_sow_markdown
from sowsprint.export.sow_pdf import render_sow_pdf, revision_status_note
from sowsprint.models import SOWDocument
from sowsprint.review.pdf_consistency import verify_pdf_consistency
from sowsprint.review.phase511 import (
    BLUEPRINT_BASELINE_SHA256,
    BLUEPRINT_ID,
    BLUEPRINT_VERSION,
    LIABILITY_COMMERCIAL_STATUS,
    LIABILITY_LEGAL_STATUS,
    OWNER_DECISIONS,
    SIGNATURE_ELIGIBILITY,
    apply_phase511_blueprint_decisions,
    blueprint_identity,
    blueprint_sha,
    build_schedule_6,
    recurrence_control_report_phase511,
    validate_blueprint_change,
)

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs" / "fin-509"
INPUT = DOCS / "phase5.11-revision-6-audited-input.json"
BASELINE = ROOT / "data" / "artifacts" / "run-0627ffc6a2ac" / "backlog.json"
OWNER = DOCS / "phase5.11-owner-decisions.json"


def _artifact() -> dict:
    return json.loads(INPUT.read_text(encoding="utf-8"))


def _document() -> dict:
    return _artifact()["document"]


def _blueprint() -> dict:
    return _artifact()["blueprint"]


def _baseline() -> dict:
    return json.loads(BASELINE.read_text(encoding="utf-8"))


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


def test_prepared_revision_6_is_candidate_only_and_all_deterministic_checks_pass() -> None:
    artifact = _artifact()
    assert artifact["phase"] == "5.11"
    assert artifact["candidate_revision"] == 6
    assert artifact["document_revision_field"] == 5
    assert artifact["base_working_revision"] == 1
    assert artifact["carried_reference_revision"] == 5
    assert artifact["candidate_only"] is True
    assert artifact["audited"] is False
    assert artifact["promoted"] is False
    assert artifact["revision_5_remains_rejected"] is True
    assert artifact["human_approval_status"] == "NOT_REQUESTED"
    assert artifact["publication_eligibility"] == "NOT_ELIGIBLE"
    assert artifact["llm_calls"] == 0 and artifact["network_calls"] == 0 and artifact["spend_usd"] == 0.0
    assert artifact["all_deterministic_checks_passed"] is True
    assert artifact["validations"]["phase511_targets"]["ok"] is True
    assert artifact["validations"]["commercial_integrity"]["ok"] is True
    assert artifact["validations"]["recurrence_control"]["ok"] is True
    assert artifact["validations"]["pdf_consistency"]["ok"] is True
    assert artifact["validations"]["six_appendices"]["ok"] is True
    assert artifact["validations"]["historical_integrity"]["unchanged"] is True


def test_clause_3_6_acceptance_process_and_m1_to_m5_triggers_are_consistent() -> None:
    document = _document()
    clause3 = _clause(document, "3")
    clause6 = _clause(document, "6")
    process = str(document.get("acceptance_process") or "")
    for text in (clause3, clause6, process):
        assert "all Acceptance Criteria of the relevant stories" in text
        assert "Definition of Done" in text
    assert "all mandatory milestone deliverables" in clause6
    assert "Minor observations" in clause6
    assert "prior written change" in clause6
    assert "cannot override a mandatory legal or regulatory requirement" in clause6
    assert "deemed acceptance does not replace" in clause6.lower()
    assert "business use of an individual deliverable" in clause6
    assert "not M1–M5 Acceptance Criteria" in clause3
    assert "10 Business Days" in process and "5 Business Day cure period" in process
    assert "pro-rata" in _clause(document, "23")
    triggers = [str(item.get("trigger") or "") for item in document["payment_schedule"][:5]]
    assert all("all mandatory milestone deliverables" in item for item in triggers)
    assert all("all Acceptance Criteria of the relevant stories" in item for item in triggers)
    assert all("all applicable Definition of Done requirements" in item for item in triggers)
    assert all("all material acceptance criteria" not in item for item in triggers)
    assert "all material acceptance criteria" not in clause3
    assert "all material acceptance criteria" not in process


def test_blueprint_is_attached_as_schedule_6_with_full_identity() -> None:
    document = _document()
    schedule6 = _schedule(document, "6")
    identity = blueprint_identity(_blueprint())
    assert schedule6["id"] == "Schedule 6"
    assert schedule6["title"] == "Technical Blueprint"
    assert schedule6["blueprint_id"] == BLUEPRINT_ID
    assert schedule6["blueprint_version"] == BLUEPRINT_VERSION
    assert schedule6["blueprint_sha256"] == blueprint_sha(_blueprint())
    assert schedule6["baseline_blueprint_sha256"] == BLUEPRINT_BASELINE_SHA256
    assert document["blueprint_id"] == schedule6["blueprint_id"]
    assert document["blueprint_version"] == schedule6["blueprint_version"]
    assert document["blueprint_sha256"] == schedule6["blueprint_sha256"]
    assert identity["blueprint_id"] == BLUEPRINT_ID
    for number in ("1", "2", "3", "6", "23"):
        assert f"version {BLUEPRINT_VERSION}" in _clause(document, number)
    assert "new revision" in _clause(document, "8").lower()
    assert "invalidates any prior approval" in _clause(document, "8").lower()
    stories = [
        story
        for milestone in schedule6["milestones"]
        for epic in milestone["epics"]
        for story in epic["stories"]
    ]
    assert len(stories) == 30
    assert sum(int(story["story_points"]) for story in stories) == 163
    assert all("acceptance_criteria" in story and story["acceptance_criteria"] for story in stories)
    assert all("depends_on" in story for story in stories)
    assert schedule6["non_functional_requirements"] and schedule6["definition_of_done"]


def test_commercial_confirmation_is_separate_from_legal_review() -> None:
    document = _document()
    clause22 = _clause(document, "22")
    clause19 = _clause(document, "19")
    clause20 = _clause(document, "20")
    schedule5 = _schedule(document, "5")
    assert schedule5["commercial_confirmation_status"] == LIABILITY_COMMERCIAL_STATUS
    assert schedule5["legal_review_status"] == LIABILITY_LEGAL_STATUS
    assert schedule5["signature_eligibility"] == SIGNATURE_ELIGIBILITY
    assert "Commercial confirmation status: confirmed by synthetic owner" in clause22
    assert "Legal review status: pending" in clause22
    assert "Signature eligibility: blocked until mandatory conditions are met" in clause22
    assert "No amount in this Clause or Schedule 5 is presented as legally approved" in clause22
    assert "qualified legal counsel" in clause22.lower()
    assert "Nothing in this SOW limits liability" in clause22
    assert "no loss is recovered twice" in clause22.lower()
    assert "death or personal injury" in clause22 and "fraud or fraudulent misrepresentation" in clause22
    assert "wilful misconduct" in clause22 and "cannot be limited under mandatory applicable law" in clause22
    assert "TO BE CONFIRMED BY CLIENT" not in clause22
    assert "TO BE CONFIRMED BY CLIENT" not in clause19 and "TO BE CONFIRMED BY CLIENT" not in clause20
    assert "not presented as legally approved" in clause19 and "not presented as legally approved" in clause20
    assert schedule5["general_cap_eur"] == 120000
    assert schedule5["data_protection_and_transfer_cap_eur"] == 240000
    assert schedule5["confidentiality_and_ip_cap_eur"] == 240000


def test_production_usage_analytics_stays_blocked_until_lg4_confirmation() -> None:
    document = _document()
    clause13 = _clause(document, "13")
    assert "documented Works Council agreement" in clause13
    assert "applicable conciliation-committee decision" in clause13
    assert "documented and legally reviewed justification" in clause13
    assert "usage analytics remain disabled in production" in clause13
    assert "No agreement, decision or justification is invented or simulated" in clause13
    assert "Works Council agreement" in _clause(document, "4")
    assert "Works Council agreement" in _clause(document, "5")
    assert "Works Council agreement" in str(document.get("data_protection") or "")
    schedule6 = _schedule(document, "6")
    rel4 = next(
        story
        for milestone in schedule6["milestones"]
        for epic in milestone["epics"]
        for story in epic["stories"]
        if story["key"] == "REL-4"
    )
    assert any("conciliation-committee decision" in item for item in rel4["acceptance_criteria"])
    assert any("conciliation-committee decision" in item for item in schedule6["non_functional_requirements"])


def test_effective_date_is_not_defaulted_and_historical_dates_still_parse() -> None:
    assert SOWDocument(title="T", client_name="C", vendor_name="V").effective_date is None
    default_dump = SOWDocument(title="T", client_name="C", vendor_name="V").model_dump(mode="json")
    assert default_dump["effective_date"] is None
    historical = SOWDocument.model_validate(
        {
            "title": "T",
            "client_name": "C",
            "vendor_name": "V",
            "effective_date": "2026-12-23",
        }
    )
    assert historical.effective_date is not None
    assert historical.effective_date.isoformat() == "2026-12-23"
    assert _document()["effective_date"] is None
    assert _document()["effective_date_basis"] == "date_of_last_signature"
    assert _document()["schedule_basis"] == "relative_weeks_from_effective_date"


def test_effective_date_basis_is_rendered_distinctly_in_pdf_and_markdown(tmp_path) -> None:
    document = SOWDocument(
        title="Effective date test",
        client_name="Nordwind Logistics GmbH",
        vendor_name="SOWSprint Delivery Team",
        clauses=[{"number": "1", "heading": "Definitions", "body": "Effective Date is the date of the last signature."}],
        effective_date_basis="date_of_last_signature",
        schedule_basis="relative_weeks_from_effective_date",
        planned_project_start_date="2027-01-11",
        blueprint_id=BLUEPRINT_ID,
        blueprint_version=BLUEPRINT_VERSION,
        blueprint_sha256=blueprint_sha(_blueprint()),
    )
    pdf = render_sow_pdf(document, tmp_path / "dated.pdf")
    text = " ".join(
        (page.extract_text() or "")
        for page in PdfReader(str(pdf)).pages
    )
    text = " ".join(text.split())
    assert "date of last signature (not yet signed)" in text
    assert "Planned project start: 2027-01-11" in text
    assert "Schedule basis: relative weeks from the Effective Date" in text
    assert "Effective date basis: date of last signature" in text
    markdown = render_sow_markdown(document)
    assert "date of last signature (not yet signed)" in markdown
    assert "Planned project start" in markdown
    assert "relative weeks from the Effective Date" in markdown
    signed = SOWDocument.model_validate(
        {**document.model_dump(mode="json"), "effective_date": "2027-02-01"}
    )
    signed_pdf = render_sow_pdf(signed, tmp_path / "signed.pdf")
    signed_text = " ".join(
        (page.extract_text() or "") for page in PdfReader(str(signed_pdf)).pages
    )
    assert "Effective 2027-02-01" in " ".join(signed_text.split())


@pytest.mark.skipif(not Path("data/artifacts/run-0627ffc6a2ac/backlog.json").exists(), reason="saved run artifacts are local and not tracked in CI")
def test_blueprint_change_validation_and_version_binding_detect_regressions() -> None:
    baseline = _baseline()
    updated = apply_phase511_blueprint_decisions(baseline)
    validation = validate_blueprint_change(baseline, updated)
    assert validation["ok"] is True
    assert validation["baseline_sha256"] == BLUEPRINT_BASELINE_SHA256
    assert updated["estimated_total_points"] == baseline["estimated_total_points"]
    assert updated["definition_of_done"] == baseline["definition_of_done"]
    changed = copy.deepcopy(updated)
    changed["milestones"][0]["epics"][0]["stories"][0]["story_points"] += 1
    assert validate_blueprint_change(baseline, changed)["ok"] is False
    changed2 = copy.deepcopy(updated)
    changed2["definition_of_done"].append("A new mandatory requirement.")
    assert validate_blueprint_change(baseline, changed2)["ok"] is False
    schedule = build_schedule_6(updated)
    assert schedule["blueprint_sha256"] == blueprint_sha(updated)


def test_all_six_appendices_render_fully_in_pdf_and_markdown(tmp_path) -> None:
    document = _document()
    sow = SOWDocument.model_validate(document)
    pdf = render_sow_pdf(
        sow,
        tmp_path / "rev6.pdf",
        status_note=revision_status_note(document, None),
    )
    text = "\n".join(page.extract_text() or "" for page in PdfReader(str(pdf)).pages)
    result = verify_pdf_consistency(
        document,
        text,
        require_all_schedules=True,
        expected_schedules=tuple(f"Schedule {number}" for number in range(1, 7)),
    )
    assert result["ok"] is True, [check for check in result["checks"] if not check["ok"]]
    assert result["schedules_checked"] == 6
    for identifier in ("Schedule 1", "Schedule 2", "Schedule 3", "Schedule 4", "Schedule 5", "Schedule 6"):
        assert identifier in text
    schedule6 = _schedule(document, "6")
    flat = " ".join(
        re.sub(r"SOWSprint\.ai — generated Statement of Work|\bPage \d+\b", " ", text).split()
    )
    for milestone in schedule6["milestones"]:
        for epic in milestone["epics"]:
            for story in epic["stories"]:
                assert story["key"] in flat
                for criterion in story["acceptance_criteria"]:
                    assert " ".join(criterion.split()) in flat
    for nfr in schedule6["non_functional_requirements"]:
        assert " ".join(nfr.split()) in flat
    for done in schedule6["definition_of_done"]:
        assert " ".join(done.split()) in flat
    markdown = render_sow_markdown(sow)
    assert "Schedule 6 — Technical Blueprint" in markdown
    for milestone in schedule6["milestones"]:
        for epic in milestone["epics"]:
            for story in epic["stories"]:
                assert story["key"] in markdown
                for criterion in story["acceptance_criteria"]:
                    assert criterion in markdown


def test_previously_resolved_defects_and_usable_revision_5_changes_stay_resolved() -> None:
    document = _document()
    clause14 = next(item for item in document["clauses"] if item["number"] == "14")
    assert "44eac8566c68" in clause14["citations"]
    assert "two further months" in _clause(document, "14")
    assert "20th Business Day" in _clause(document, "4")
    assert "all applicable mandatory conditions" in _clause(document, "15")
    assert "No sub-processor is authorised" in _clause(document, "10")
    assert "unlawfulness has been removed" in _clause(document, "10")
    assert "Customer confirmation of an instruction is not permission for unlawful processing" in _clause(document, "10")
    assert "exclusive, worldwide rights of use" in _clause(document, "20")
    assert "outright assignment" in _clause(document, "20").lower()
    assert "restricted GDPR compliance workflow" in _clause(document, "13")
    assert "No acceptance by use" in _clause(document, "6")
    assert "all material acceptance criteria" not in _clause(document, "6")
    assert "Minor defects that do not materially impair" not in _clause(document, "6")
    assert "TO BE CONFIRMED BY CLIENT" not in json.dumps(document)
    recurrence = recurrence_control_report_phase511(document)
    assert recurrence["ok"] is True
    assert any(probe.get("open") for probe in recurrence["probes"])


def test_financial_reporting_warranty_and_governing_law_are_separate_confirmations() -> None:
    document = _document()
    clause16 = _clause(document, "16")
    assert "stories INT-3, MET-3, DASH-3 and SEC-2" in clause16
    assert "SAP reconciliation" in clause16
    assert "unreconciled-period flags" in clause16
    assert "variance reporting" in clause16
    assert "export reproducibility" in clause16
    assert "screen-versus-export parity" in clause16
    assert "audit trail" in clause16
    assert "No normative origin" in clause16
    assert "Customer remains responsible for its accounting decisions" in clause16
    clause21 = _clause(document, "21")
    assert "90-day" in clause21
    assert "not presented as automatically shortening any statutory right or limitation period" in clause21
    assert "legal review status: pending" in clause21
    assert "Severity 1" in clause21 and "Severity 2" in clause21 and "Severity 3" in clause21
    clause24 = _clause(document, "24")
    assert "subject to mandatory law" in clause24
    assert "German law and the courts of Berlin" in clause24
    assert "Legal review of applicability remains pending" in clause24


def test_owner_decisions_are_versioned_linked_and_preserve_prior_decisions() -> None:
    payload = json.loads(OWNER.read_text(encoding="utf-8"))
    assert payload["record_version"] == "5.11-1"
    assert payload["synthetic_demo_only"] is True
    assert payload["not_legal_advice"] is True
    assert payload["all_previous_decisions_remain_valid"] is True
    assert payload["decision_count"] == 9
    assert len(payload["decisions"]) == 9
    assert [item["id"] for item in payload["decisions"]] == [
        "OD-7", "OD-8", "OD-9", "OD-10", "OD-11", "OD-12", "OD-13", "OD-14", "OD-15"
    ]
    by_id = {item["id"]: item for item in OWNER_DECISIONS}
    assert "clar-323b50ff0748e6ea" in by_id["OD-8"]["refines_answers"]
    assert "clar-ad69c1e5bea8c09c" in by_id["OD-8"]["refines_answers"]
    assert "OD-4" in by_id["OD-7"]["refines_owner_decisions"]
    assert payload["commercial_integrity"]["total_eur"] == 120000
    assert payload["commercial_integrity"]["payment_amounts_eur"] == [18000, 24000, 30000, 18000, 24000, 6000]
    assert sum(payload["commercial_integrity"]["payment_percentages"]) == 100.0


def test_commercial_integrity_values_are_exactly_preserved() -> None:
    document = _document()
    percentages = [item["percentage"] for item in document["payment_schedule"]]
    assert percentages == [15.0, 20.0, 25.0, 15.0, 20.0, 5.0]
    assert sum(percentages) == 100.0
    schedule1 = _schedule(document, "1")
    assert schedule1["total_eur"] == 120000
    assert [item["amount_eur"] for item in schedule1["milestones"]] == [18000, 24000, 30000, 18000, 24000]
    assert schedule1["post_delivery"]["amount_eur"] == 6000
    schedule5 = _schedule(document, "5")
    assert schedule5["general_cap_eur"] == 120000
    assert schedule5["data_protection_and_transfer_cap_eur"] == 240000
    assert schedule5["confidentiality_and_ip_cap_eur"] == 240000
    assert "pro-rata" in _clause(document, "23")
    assert "15 Business Days" in _clause(document, "23")


def test_audit_followup_fixes_are_present_and_consistent() -> None:
    document = _document()
    clause6 = _clause(document, "6")
    clause14 = _clause(document, "14")
    clause10 = _clause(document, "10")
    clause18 = _clause(document, "18")
    clause5 = _clause(document, "5")
    process = str(document.get("acceptance_process") or "")
    assert "6.9 Story-level Definition of Done decisions" in clause6
    assert "same Reminder Notice under Clause 6.4(a)" in clause6
    assert "5-Business-Day cure period" in clause6
    assert "does not by itself establish milestone completion" in clause6
    assert "not a separate payment trigger" in clause6
    assert "Clause 6.9" in process
    assert "where no legal retention obligation applies" in clause14
    assert "Union or Member State law requires the Vendor to retain records" in clause14
    assert "documented as a legal-retention exception" in clause14
    assert "deleted when the obligation ends" in clause14
    assert "If the Vendor receives a data subject request directly" in clause10
    assert "forward that request to the Customer without undue delay" in clause10
    assert "forward any data subject request received directly" in clause14
    assert "forwards any data subject request received directly" in str(document.get("data_protection") or "")
    assert "If no different figure is confirmed, 99.5% applies" in clause18
    assert "service-credit terms in this Clause and Schedule 4 become binding only once the Customer confirms" in clause18
    assert "no service credit accrues" in clause18
    assert "written confirmation of the service-credit terms" in clause5
    schedule4 = _schedule(document, "4")
    assert "99.5% applies by default under Clause 18.2" in schedule4["availability_status"]
    assert "binding only after written Customer confirmation under Clause 5(g)(v)" in schedule4["service_credit_status"]
    assert schedule4["warranty_support_confirmation_status"] == "confirmed for synthetic demonstration by synthetic owner"
    assert "warranty-support terms confirmed" in schedule4["title"]
