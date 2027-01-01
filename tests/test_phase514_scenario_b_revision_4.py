"""Phase 5.14B-D Scenario B Revision 4 tests.

The deterministic Revision 4 corrects the single structured IP-summary contradiction,
synchronises every derived liability field from the commercial record, closes the three
open B7-B9 clarifications, and records the one authorised fresh audit.  The audit returned
three new medium findings and no blocking finding; document quality is FAIL, Candidate
Acceptance is ACCEPTED, and the revision is persisted rejected.  No Workspace success path
is fabricated.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

from sowsprint.review import scenario_b as sb
from sowsprint.review import scenario_b_audit_trail as trail
from sowsprint.review import scenario_b_commercial_sync as sync
from sowsprint.review import scenario_b_live as sbl
from sowsprint.review import scenario_b_rules as rules
from sowsprint.review import scenario_b_upgrade as upgrade
from sowsprint.review.acceptance import evaluate_candidate, finding_key

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
AUDIT_ROOT = ROOT / "data" / "scenario_b_live" / "audit-trail"
CANDIDATE = DOCS / "phase5.14b-revision-4-candidate.json"
DIFF = DOCS / "phase5.14b-revision-3-to-4-diff.json"
CLOSURES = DOCS / "phase5.14c-clarification-closures.json"
LIVE_RESULT = DOCS / "phase5.14-live-result.json"
BUDGET = DOCS / "phase5.12b-budget.json"
BUDGET_SUMMARY = DOCS / "phase5.14-budget.json"
PHASE513C_BASELINE = DOCS / "phase5.13c-protected-baseline.json"
PHASE514_BASELINE = DOCS / "phase5.14-protected-baseline.json"
CLARIFICATION_DB = ROOT / "data" / "scenario_b_live" / "clarifications.db"
RUNS_DB = ROOT / "data" / "scenario_b_live" / "runs.db"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rev4_document() -> dict:
    return _read(CANDIDATE)["document"]


def _saved_rev3() -> dict:
    return upgrade.load_saved_revision_document(revision_number=3)["document"]


def _findings_for(document: dict) -> list[dict]:
    return rules.consistency_findings(document, sb.load_scenario_b()["commercial"])


# --------------------------------------------------------------------------------------
# Single structured source and Revision 4
# --------------------------------------------------------------------------------------


def test_commercial_record_5_14b_1_carries_the_approved_exact_ip_text_and_preserves_history() -> None:
    # Later phases advanced the active record; the 5.14B-1 record is preserved
    # byte-for-byte in the archive and this historical assertion still applies to it.
    assert sb.load_scenario_b()["commercial"]["commercial_record_version"] == "5.18A-1"
    commercial = sb._read_json(
        sb.scenario_b_dir() / "archive", "commercial-terms-v5.14B-1.json"
    )
    assert commercial["commercial_record_version"] == "5.14B-1"
    assert commercial["previous_commercial_record_version"] == "5.13A-2"
    assert commercial["previous_commercial_record_file"] == (
        "archive/commercial-terms-v5.13A-2.json"
    )
    assert commercial["liability"]["intellectual_property_liability_statement"] == (
        rules.APPROVED_IP_LIABILITY_STATEMENT
    )
    assert rules.APPROVED_IP_LIABILITY_STATEMENT == (
        "Liability for intellectual-property infringement is subject to the combined, "
        "non-additive aggregate liability cap of USD 960,000 applicable to data-protection "
        "breaches, intellectual-property infringement and confidentiality breaches, subject to "
        "the exceptions set out in Clause 9.4. The same damage shall not be recovered more "
        "than once."
    )
    archived = sb._read_json(
        sb.scenario_b_dir() / "archive", "commercial-terms-v5.13A-2.json"
    )
    baseline = _read(PHASE513C_BASELINE)
    assert _sha(sb.scenario_b_dir() / "archive" / "commercial-terms-v5.13A-2.json") == (
        baseline["protected_files"]["docs/fin-509/scenario-b/commercial-terms.json"][
            "sha256"
        ]
    )
    assert archived["commercial_record_version"] == "5.13A-2"
    assert "intellectual_property_liability_statement" not in archived["liability"]
    # All B7-B9 commercial decisions are unchanged; only the version pointers and the new
    # approved IP field differ.
    previous_liability = copy.deepcopy(archived["liability"])
    current_liability = copy.deepcopy(commercial["liability"])
    del current_liability["intellectual_property_liability_statement"]
    assert previous_liability == current_liability
    for key in (
        "payments",
        "payment_terms",
        "acceptance_process",
        "final_acceptance_definition",
        "pro_rata",
        "termination_reconciliation",
        "retention",
        "service_levels",
        "precedence",
        "variation_record",
        "warranty_days",
        "warranty_scope",
        "hypercare_days",
        "service_credits",
        "defect_remediation",
    ):
        assert commercial.get(key) == archived.get(key), key
    assert rules.validate_commercial_record(commercial) == []


def test_revision_4_builder_changes_only_the_structured_ip_summary() -> None:
    parent = _saved_rev3()
    bundle = upgrade.build_scenario_b_revision_4_candidate(parent)
    candidate = bundle["document"]
    artifact = _read(CANDIDATE)
    assert candidate == artifact["document"]
    assert bundle["document_sha256"] == artifact["document_sha256"]
    assert artifact["document_sha256"] == sb.canonical_digest(candidate)
    assert artifact["revision_number"] == 4
    assert artifact["document_revision_field"] == 3
    assert artifact["parent"]["revision_number"] == 3
    assert artifact["parent"]["audit_entry_id"] == "0004-audit-5180ab6de428e31b"
    assert bundle["change_summary"]["changed_fields"] == ["intellectual_property"]
    assert bundle["change_summary"]["changed_clause_numbers"] == []
    assert bundle["change_summary"]["unexpected_changed_fields"] == []
    assert bundle["change_summary"]["unexpected_changed_clause_numbers"] == []
    assert bundle["change_summary"]["material_regression"] is False
    assert bundle["sync_report"]["changed"] == ["intellectual_property"]
    assert bundle["sync_report"]["unchanged"] == [
        "executive_summary",
        "compliance_notes",
        "clause_9",
        "clause_14_5",
        "schedule_2",
    ]
    assert rules.APPROVED_IP_LIABILITY_STATEMENT in candidate["intellectual_property"]
    assert "sits outside the USD 480,000 cap" not in candidate["intellectual_property"]
    # Every other field is identical to Revision 3 except the revision metadata.
    for key in parent:
        if key in {"revision", "generated_at", "intellectual_property"}:
            continue
        assert candidate[key] == parent[key], key
    assert candidate["revision"] == 3
    assert bundle["validation"]["ok"] is True
    assert bundle["validation"]["consistency"] == []
    assert bundle["validation"]["semantic"]["ok"] is True
    assert bundle["validation"]["semantic"]["claims_verified"] == 37
    assert artifact["validation"]["pdf_consistency_ok"] is True
    assert artifact["b7_b8_b9_preserved_vs_5.13A-2"]["all_preserved"] is True
    rebuilt = upgrade.build_scenario_b_revision_4_candidate(
        parent, generated_at=str(candidate["generated_at"])
    )
    assert rebuilt["document_sha256"] == bundle["document_sha256"]


def test_rev3_defect_is_reproduced_and_caught_before_any_critic_call() -> None:
    saved_rev3 = _saved_rev3()
    findings = _findings_for(saved_rev3)
    assert findings
    assert any(
        finding["location"] == "intellectual_property"
        and "approved exact IP liability statement" in finding["description"]
        for finding in findings
    )
    # Revision 4 was audited against the archived 5.14B-1 record and Blueprint v1.0.0.
    current = upgrade._revision_4_historical_inputs(None)
    validation = sbl.validate_live_document(saved_rev3, current)
    assert validation["ok"] is False
    assert any(
        "intellectual-property" in error and "SOW consistency" in error
        for error in validation["errors"]
    )
    rev4 = _rev4_document()
    assert sbl.validate_live_document(rev4, current)["ok"] is True
    assert rules.consistency_findings(rev4, current["commercial"]) == []
    preflight = _read(DOCS / "phase5.14-preflight.json")
    assert preflight["ready_for_live"] is True
    assert preflight["validation"]["open_clarifications"] == []
    assert preflight["validation"]["approved_ip_statement_present"] is True
    assert preflight["validation"]["pdf_consistency"]["ok"] is True
    assert preflight["validation"]["revision_numbering"]["user_facing_revision"] == 4


def test_revision_3_rebuild_and_historical_candidate_hash_are_unchanged() -> None:
    saved_rev2 = upgrade.load_saved_revision_document(revision_number=2)
    rebuilt = upgrade.build_scenario_b_revision_3_candidate(
        saved_rev2["document"], generated_at="2026-12-25T16:30:00Z"
    )
    assert rebuilt["document_sha256"] == (
        "f8e1bae4a21483f28a37bc4c334009ade60acf374ca37d4e6b4d230a677e35f7"
    )
    assert rebuilt["validation"]["ok"] is True
    assert rebuilt["validation"]["consistency"] == []


@pytest.mark.parametrize(
    ("name", "mutate", "expected_location", "expected_text"),
    [
        (
            "wrong_ip_cap",
            lambda d: d.__setitem__(
                "intellectual_property",
                d["intellectual_property"].replace("USD 960,000", "USD 480,000"),
            ),
            "intellectual_property",
            "combined increased aggregate cap",
        ),
        (
            "missing_ip_cap",
            lambda d: d.__setitem__(
                "intellectual_property",
                d["intellectual_property"].replace("USD 960,000", "USD [amount]"),
            ),
            "intellectual_property",
            "combined increased aggregate cap",
        ),
        (
            "contradictory_ip_exception",
            lambda d: d.__setitem__(
                "intellectual_property",
                d["intellectual_property"].replace(
                    "subject to the exceptions set out in Clause 9.4",
                    "except that intellectual-property infringement is excluded from the cap",
                ),
            ),
            "intellectual_property",
            "Clause 9.4 exceptions",
        ),
        (
            "executive_summary_cap_addition",
            lambda d: d.__setitem__(
                "executive_summary",
                d["executive_summary"].replace(
                    "the caps are not additive", "the caps add to USD 1,440,000"
                ),
            ),
            "executive_summary",
            "additive USD 1,440,000",
        ),
        (
            "compliance_note_cap_addition",
            lambda d: d.__setitem__(
                "compliance_notes",
                [
                    note.replace(
                        "the caps do not add to USD 1,440,000",
                        "the caps add to USD 1,440,000",
                    )
                    for note in d["compliance_notes"]
                ],
            ),
            "compliance_notes",
            "additive USD 1,440,000",
        ),
        (
            "clause_9_extra_category_exception",
            lambda d: next(
                clause for clause in d["clauses"] if clause["number"] == "9"
            ).__setitem__(
                "body",
                next(
                    clause for clause in d["clauses"] if clause["number"] == "9"
                )["body"].replace(
                    "(d) liability to the extent that limitation is prohibited by applicable law",
                    "(d) liability to the extent that limitation is prohibited by applicable law; "
                    "and (e) intellectual-property infringement",
                ),
            ),
            "9",
            "Clause 9.4 treats",
        ),
        (
            "schedule_2_contradictory_exceptions",
            lambda d: d["schedules"][1].__setitem__(
                "liability_exception_heads",
                [
                    "gross negligence",
                    "wilful misconduct",
                    "death or personal injury",
                    "intellectual-property infringement",
                ],
            ),
            "Schedule 2",
            "liability exceptions",
        ),
        (
            "clause_14_5_outside_cap",
            lambda d: next(
                clause for clause in d["clauses"] if clause["number"] == "14"
            ).__setitem__(
                "body",
                next(
                    clause for clause in d["clauses"] if clause["number"] == "14"
                )["body"].replace(
                    "allocated under Clause 9.2",
                    "outside the USD 480,000 cap with no separate cap",
                ),
            ),
            "14.5",
            "Clause 14.5 contradicts",
        ),
    ],
)
def test_negative_mutations_are_caught(
    name: str, mutate, expected_location: str, expected_text: str
) -> None:
    document = copy.deepcopy(_rev4_document())
    mutate(document)
    findings = _findings_for(document)
    assert findings, name
    matching = [
        finding
        for finding in findings
        if str(finding.get("location") or "").startswith(expected_location)
    ]
    assert matching, (name, expected_location, findings)
    assert any(expected_text in finding["description"] for finding in matching), (
        name,
        expected_text,
        matching,
    )


def test_sync_renders_every_derived_liability_field_from_the_commercial_record() -> None:
    # The 5.14B-1 liability renderer is historical; use its archived record so the report
    # continues to prove the single-source liability design it was written for.
    commercial = copy.deepcopy(
        sb._read_json(
            sb.scenario_b_dir() / "archive", "commercial-terms-v5.14B-1.json"
        )
    )
    commercial["liability"]["general_cap_usd"] = 500000.0
    commercial["liability"]["increased_aggregate_cap_usd"] = 1000000.0
    commercial["liability"]["total_limited_liability_cap_usd"] = 1000000.0
    commercial["liability"]["intellectual_property_liability_statement"] = (
        "Liability for intellectual-property infringement is subject to the combined, "
        "non-additive aggregate liability cap of USD 1,000,000 for data-protection breaches, "
        "intellectual-property infringement and confidentiality breaches, subject to Clause 9.4."
    )
    document = copy.deepcopy(_rev4_document())
    result = sync.synchronise_scenario_b_commercial_text(document, commercial)
    changed = result["document"]
    statement = commercial["liability"]["intellectual_property_liability_statement"]
    assert statement in changed["intellectual_property"]
    assert "USD 1,000,000" in changed["executive_summary"]
    assert "USD 500,000" in changed["executive_summary"]
    assert any("USD 1,000,000" in note for note in changed["compliance_notes"])
    clause9 = next(clause for clause in changed["clauses"] if clause["number"] == "9")[
        "body"
    ]
    assert "USD 1,000,000" in clause9
    assert "USD 500,000" in clause9
    assert "USD 1,500,000" in clause9
    assert changed["schedules"][1]["liability_increased_aggregate_cap_usd"] == 1000000.0
    assert result["report"]["changed"] == [
        "intellectual_property",
        "executive_summary",
        "compliance_notes",
        "clause_9",
        "schedule_2",
    ]
    assert result["report"]["unchanged"] == ["clause_14_5"]


# --------------------------------------------------------------------------------------
# Clarification closure and classification dedupe
# --------------------------------------------------------------------------------------


def test_the_three_open_clarifications_are_answered_from_b7_b9_and_history_is_preserved(
    read_only_clarification_store,
) -> None:
    closure = _read(CLOSURES)
    store = read_only_clarification_store(CLARIFICATION_DB)
    try:
        rows = {request.request_id: request for request in store.list_requests(sb.LIVE_RUN_ID)}
    finally:
        store.close()
    for request_id in (
        "clar-82eaaedfe3a0552c",
        "clar-72bf433070f21ce2",
        "clar-6f79f88e3d6cff7f",
    ):
        row = rows[request_id]
        assert row.status == "answered"
        assert row.source_revision == 4
        assert "B7-B9 OWNER DECISION" in row.answered_by
        assert "No new commercial term was introduced" in row.answer
    assert {item["request_id"] for item in closure["mappings"]} == {
        "clar-82eaaedfe3a0552c",
        "clar-72bf433070f21ce2",
        "clar-6f79f88e3d6cff7f",
    }
    assert closure["open_before"] == 3
    assert closure["open_after"] == 0
    assert closure["no_new_commercial_terms"] is True
    for item in closure["mappings"]:
        assert item["matching_owner_decision"] in {"B7", "B8"}
        assert item["source"]
        assert item["applied_wording"]
        assert item["implementation_verification"]
        assert item["status_after"] == "answered"
        assert item["history_preserved"]["question_unchanged"] is True
        assert item["history_preserved"]["created_at_unchanged"] is True
    # The two historical pre-B7 answers are unchanged.
    assert rows["clar-0a9e8c33df3a3d3a"].answer.startswith(
        "Answered from the pre-agreed synthetic commercial parameters only."
    )
    assert rows["clar-1d7b82796dc99df0"].answer.startswith(
        "Answered from the pre-agreed synthetic commercial parameters only."
    )
    historical = {item["request_id"]: item for item in closure["historical_rows"]}
    assert set(historical) == {"clar-0a9e8c33df3a3d3a", "clar-1d7b82796dc99df0"}
    # The failed Revision 4 audit created two later requests. Phase 5.15A closed them from
    # B10 and B11; this historical 5.14 artifact remains unchanged and still records the
    # three B7-B9 closures only.
    later = {
        "clar-27044a5c96ee520f": ("4; payment_schedule.P1", "B10"),
        "clar-973239f3b694b20c": ("15", "B11"),
    }
    later_closure = _read(DOCS / "phase5.15a-clarification-closures.json")
    later_mapping = {
        item["request_id"]: item for item in later_closure["mappings"]
    }
    for request_id, (location, decision) in later.items():
        assert request_id in rows
        assert rows[request_id].status == "answered"
        assert rows[request_id].source_revision == 5
        assert rows[request_id].location == location
        assert later_mapping[request_id]["matching_owner_decision"] == decision
        assert rows[request_id].answer
    assert later_closure["open_before"] == 2
    assert later_closure["open_after"] == 0


def test_candidate_classification_counts_each_finding_once_not_persisting_and_new() -> None:
    rev2_audit = _read(
        AUDIT_ROOT
        / "audits"
        / "0002-audit-d08d8040e4a26621"
        / "final-verdict.json"
    )
    rev3_audit = _read(
        AUDIT_ROOT
        / "audits"
        / "0004-audit-5180ab6de428e31b"
        / "final-verdict.json"
    )
    decision = evaluate_candidate(
        parent=rev2_audit["findings"],
        candidate=rev3_audit["findings"],
        fresh_audit_complete=True,
        audit_passed=False,
        protected_terms_intact=True,
        use_tracking=True,
    )
    assert decision.persisting == ()
    assert len(decision.new_findings) == 1
    assert set(decision.persisting).isdisjoint(decision.new_findings)
    candidate_keys = {finding_key(finding) for finding in rev3_audit["findings"]}
    assert set(decision.persisting) | set(decision.new_findings) == candidate_keys
    # The historical 5.13C accepted result is not rewritten.
    historical = _read(DOCS / "phase5.13c-live-result.json")["acceptance"]
    assert len(historical["persisting"]) == 1
    assert len(historical["new_findings"]) == 1


# --------------------------------------------------------------------------------------
# The one authorised audit: failure is recorded honestly
# --------------------------------------------------------------------------------------


def test_revision_4_audit_failure_is_recorded_without_a_success_only_workspace() -> None:
    result = _read(LIVE_RESULT)
    assert result["status"] == "rejected"
    assert result["final_success"] is False
    assert result["five_statuses"] == {
        "audit_execution_status": "PASS",
        "document_quality_status": "FAIL",
        "candidate_acceptance_status": "ACCEPTED",
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
    }
    assert result["quality_score"] == pytest.approx(0.85)
    assert result["raw_quality_score"] == pytest.approx(0.58)
    assert result["grounding_ratio"] == pytest.approx(1.0)
    assert result["hallucination_score"] == pytest.approx(0.0)
    findings = result["findings"]
    assert len(findings) == 3
    assert result["blocking_findings_count"] == 0
    assert {finding["severity"] for finding in findings} == {"medium"}
    assert any(
        "SOWB-13" in finding["location"] and "hypercare" in finding["description"].lower()
        for finding in findings
    )
    assert any(
        "payment_schedule.P1" in finding["location"]
        and "offline demonstration" in finding["description"].lower()
        for finding in findings
    )
    assert any(
        "no deadline" in finding["description"].lower() for finding in findings
    )
    acceptance = result["acceptance"]
    assert acceptance["accepted"] is True
    assert len(acceptance["removed"]) == 1
    assert acceptance["persisting"] == []
    assert len(acceptance["new_findings"]) == 3
    assert acceptance["new_blockers"] == []
    assert result["open_clarifications_after_audit"] == [
        "clar-27044a5c96ee520f",
        "clar-973239f3b694b20c",
    ]
    assert not (DOCS / "phase5.14-workspace").exists()
    assert not (DOCS / "phase5.14-final-sow.pdf").exists()
    assert not (DOCS / "phase5.14-screenshots").exists()
    assert not (ROOT / "data" / "scenario_b_live" / "review_workflow.db").exists()
    assert not (ROOT / "data" / "scenario_b_live" / "provisioning.db").exists()
    assert result.get("workspace") in ({}, None)


def test_fresh_audit_entry_and_freeze_are_separate_and_preserve_entries_0001_to_0004() -> None:
    records = {
        record["audit_entry_id"]: record
        for record in trail.list_audit_records(AUDIT_ROOT)
    }
    freeze = records["0005-freeze-audit-462a27e9677a3d32"]
    audit = records["0006-audit-462a27e9677a3d32"]
    assert freeze["record_type"] == "input_freeze"
    assert audit["revision_number"] == 4
    assert audit["audit_id"] == freeze["audit_id"] == "audit-462a27e9677a3d32"
    assert audit["snapshot_digest"] == freeze["snapshot_digest"]
    frozen_request = _read(Path(freeze["directory"]) / "critic-request.json")
    actual_request = _read(Path(audit["directory"]) / "critic-request.json")
    assert frozen_request["messages"] == actual_request["messages"]
    assert (audit.get("provenance") or {}).get("critic_request_matches_freeze") is True
    verification = trail.verify_audit_store(AUDIT_ROOT)
    assert verification["ok"] is True
    assert verification["records"] >= 6
    assert verification["checked_files"] >= 55
    assert verification["audit_entry_ids"][:4] == [
        "0001-audit-18f09d8a59c1638e",
        "0002-audit-d08d8040e4a26621",
        "0003-freeze-audit-5180ab6de428e31b",
        "0004-audit-5180ab6de428e31b",
    ]
    # The old entries keep every file hash recorded by the Phase 5.13C baseline.
    baseline = _read(PHASE513C_BASELINE)
    current = {
        record["audit_entry_id"]: record for record in trail.list_audit_records(AUDIT_ROOT)
    }
    for entry_id, expected in baseline["audit_trail"]["entries"].items():
        for filename, digest in expected["files"].items():
            assert _sha(Path(current[entry_id]["directory"]) / filename) == digest


def test_revision_4_is_persisted_rejected_with_parent_revision_3(
    read_only_run_store,
) -> None:
    store = read_only_run_store(RUNS_DB)
    rows = {
        number: store.get_revision(sb.LIVE_RUN_ID, number) for number in (1, 2, 3, 4)
    }
    assert all(row is not None for row in rows.values())
    assert rows[1].status == "audited"
    assert rows[2].status == "rejected"
    assert rows[3].status == "rejected"
    assert rows[3].snapshot_hash == (
        "8c3d66a2e899a772a02a652e4c202813277264168e9f23973b205d5458d39756"
    )
    rev4 = rows[4]
    assert rev4.status == "rejected"
    assert rev4.parent_number == 3
    assert rev4.parent_digest == rows[3].snapshot_hash
    assert rev4.parent_audit_id == rows[3].audit_id == "audit-5180ab6de428e31b"
    assert rev4.audit_id == "audit-462a27e9677a3d32"
    assert rev4.snapshot_hash == (
        "b18b67528b0e6426c0fbeb39f38469a34345abc8d5fd5928e29df8ed04f0ee12"
    )
    assert rev4.audit_report["audit_execution_status"] == "PASS"
    assert rev4.audit_report["document_quality_status"] == "FAIL"
    assert rev4.audit_report["candidate_acceptance_status"] == "ACCEPTED"
    assert rev4.audit_report["human_approval_status"] == "NOT_REQUESTED"
    assert rev4.audit_report["publication_eligibility"] == "NOT_ELIGIBLE"
    run = store.get_run(sb.LIVE_RUN_ID)
    assert run is not None
    assert run.status == "failed"
    # Phase 5.20B advanced the run to Revision 9; the Revision 4 row above is unchanged.
    assert run.current_version == 9


def test_the_single_phase_5_14d_call_cost_and_budget_are_recorded() -> None:
    ledger = _read(BUDGET)
    summary = _read(BUDGET_SUMMARY)
    result = _read(LIVE_RESULT)
    attempts = ledger["attempts"]
    assert len(attempts) >= 4
    attempt = attempts[3]
    assert attempt["phase"] == "5.14D"
    assert len(attempt["calls"]) == 1
    call = attempt["calls"][0]
    assert call["label"] == "critic"
    assert call["success"] is True
    assert call["model"] == "gpt-6.1-terra"
    assert call["provider"] == "openai"
    assert call["prompt_tokens"] == 29210
    assert call["completion_tokens"] == 2522
    assert call["cost_usd"] == pytest.approx(0.04182)
    assert attempt["result_summary"]["fresh_audits_used"] == 1
    assert attempt["result_summary"]["legal_calls_used"] == 0
    assert attempt["result_summary"]["targeted_repairs_used"] == 0
    assert attempt["phase514_authorisation_cap_usd"] == 3.0
    assert attempt["phase514_remaining_after_usd"] == pytest.approx(2.95818)
    if len(attempts) == 4:
        assert ledger["spent_usd"] == pytest.approx(1.123025)
        assert ledger["remaining_usd"] == pytest.approx(3.876975)
        assert ledger["total_approved_spent_usd"] == pytest.approx(14.882422)
        assert ledger["total_approved_remaining_usd"] == pytest.approx(9.117578)
    else:
        assert attempts[4]["phase"] == "5.15D"
        assert [item.get("phase") for item in attempts[5:]] == [
            "5.16C",
            "5.16C",
            "5.16C",
            "5.17D",
            "5.17D",
            "5.17D",
            "5.19",
            "5.19",
            "5.19",
            "5.20B",
            "5.20B",
            "5.20B",
            "5.20B",
        ]
        # Phase 5.19 appended three Revision 8 audit attempts; Phase 5.20B then appended
        # one zero-spend Attempt 01 technical stop plus Attempt 02's three paid audits.
        # These are the current overarching totals after all 18 attempts.
        assert ledger["spent_usd"] == pytest.approx(1.516933)
        assert ledger["remaining_usd"] == pytest.approx(3.483067)
        assert ledger["total_approved_spent_usd"] == pytest.approx(15.27633)
        assert ledger["total_approved_remaining_usd"] == pytest.approx(8.72367)
    # Historical attempts 1-3 are unchanged and still precede the new row.
    assert [item["attempt_label"].split("-")[0] for item in attempts[:3]] == [
        "phase512b",
        "phase512b",
        "phase513c",
    ]
    assert summary["phase"] == "5.14D"
    assert summary["critic_calls"] == 1
    assert summary["critic_cost_usd"] == pytest.approx(0.04182)
    assert summary["phase514_authorisation_cap_usd"] == 3.0
    assert summary["phase514_remaining_after_usd"] == pytest.approx(2.95818)
    assert summary["total_approved_remaining_usd"] == pytest.approx(9.117578)
    assert summary["legal_cost_usd"] == 0.0
    assert summary["targeted_repair_cost_usd"] == 0.0
    assert summary["embedding_cost_usd"] == 0.0
    assert result["calls"][0]["cost_usd"] == pytest.approx(0.04182)
    assert result["calls"][0]["prompt_tokens"] == 29210
    assert result["calls"][0]["completion_tokens"] == 2522


def test_phase_5_14_protected_baseline_final_check_passes() -> None:
    result = _read(LIVE_RESULT)
    assert result["baseline_after_freeze"]["ok"] is True
    assert result["baseline_final"]["ok"] is True
    assert result["baseline_final"]["budget_attempts_preserved"] is True
    assert result["baseline_final"]["protected_files_checked"] >= 145
    baseline = _read(PHASE514_BASELINE)
    assert baseline["scenario_b_store"]["revisions"]["3"]["status"] == "rejected"
