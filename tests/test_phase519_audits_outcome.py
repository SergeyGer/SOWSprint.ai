"""Phase 5.19 frozen Revision 8 audits, outcome, findings and historical invariants."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

import pytest

from sowsprint.review import scenario_b_audit_trail as trail
from sowsprint.storage.store import RevisionRecord

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
AUDIT_ROOT = ROOT / "data" / "scenario_b_live" / "audit-trail"
LIVE_RUN_ID = "run-scenario-b-live-001"
EXPECTED_IDS = [
    "0021-freeze-audit-f2d51a2ab527fc2d",
    "0022-audit-f2d51a2ab527fc2d",
    "0023-freeze-audit-f2d51a2ab527fc2d",
    "0024-audit-f2d51a2ab527fc2d",
    "0025-freeze-audit-f2d51a2ab527fc2d",
    "0026-audit-f2d51a2ab527fc2d",
]
AUDIT_IDS = [
    "0022-audit-f2d51a2ab527fc2d",
    "0024-audit-f2d51a2ab527fc2d",
    "0026-audit-f2d51a2ab527fc2d",
]
FREEZE_IDS = [
    "0021-freeze-audit-f2d51a2ab527fc2d",
    "0023-freeze-audit-f2d51a2ab527fc2d",
    "0025-freeze-audit-f2d51a2ab527fc2d",
]


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _canonical(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()


def _records() -> dict[str, dict]:
    return {
        record["audit_entry_id"]: record
        for record in trail.list_audit_records(AUDIT_ROOT)
    }


def _final_verdict(records: dict[str, dict], entry_id: str) -> dict:
    return _read(Path(records[entry_id]["directory"]) / "final-verdict.json")


def _revision_from_sql(row: sqlite3.Row) -> RevisionRecord:
    data = dict(row)
    data["audit_passed"] = (
        None if data["audit_passed"] is None else bool(data["audit_passed"])
    )
    data["audit_report"] = json.loads(data["audit_report"])
    data["destinations"] = json.loads(data["destinations"])
    data["artifacts"] = json.loads(data["artifacts"])
    data["document"] = json.loads(data.get("document") or "{}")
    return RevisionRecord(**data)


def _run_row(connection: sqlite3.Connection) -> sqlite3.Row:
    return connection.execute(
        "SELECT * FROM runs WHERE run_id = ?", (LIVE_RUN_ID,)
    ).fetchone()


def _revision_row(connection: sqlite3.Connection, number: int) -> sqlite3.Row:
    return connection.execute(
        "SELECT * FROM revisions WHERE run_id = ? AND number = ?",
        (LIVE_RUN_ID, number),
    ).fetchone()


def test_exactly_six_new_entries_and_three_independent_audits() -> None:
    records = _records()
    assert len(records) == 34
    assert sorted(records)[20:26] == EXPECTED_IDS
    assert sorted(records)[26:] == [
        "0027-freeze-audit-354afa7fe7b5483d",
        "0028-audit-354afa7fe7b5483d",
        "0029-freeze-audit-354afa7fe7b5483d",
        "0030-audit-354afa7fe7b5483d",
        "0031-freeze-audit-354afa7fe7b5483d",
        "0032-audit-354afa7fe7b5483d",
        "0033-freeze-audit-354afa7fe7b5483d",
        "0034-audit-354afa7fe7b5483d",
    ]
    assert trail.verify_audit_store(AUDIT_ROOT)["ok"] is True
    for ordinal, freeze_id, audit_id in (
        (1, FREEZE_IDS[0], AUDIT_IDS[0]),
        (2, FREEZE_IDS[1], AUDIT_IDS[1]),
        (3, FREEZE_IDS[2], AUDIT_IDS[2]),
    ):
        freeze = records[freeze_id]
        audit = records[audit_id]
        assert freeze["record_type"] == "input_freeze"
        assert audit.get("record_type") != "input_freeze"
        assert freeze["identifiers"]["audit_group_id"] == (
            "audit-group-44cf6f11bc2ee5c4"
        )
        assert freeze["identifiers"]["audit_role"] == (
            "primary" if ordinal == 1 else "diagnostic"
        )
        assert freeze["identifiers"]["audit_ordinal"] == ordinal
        assert freeze["identifiers"]["phase_audit_calls"] == 3
        assert audit["identifiers"]["audit_role"] == (
            "primary" if ordinal == 1 else "diagnostic"
        )
        assert audit["identifiers"]["audit_ordinal"] == ordinal
        assert audit["identifiers"]["audit_group_id"] == (
            "audit-group-44cf6f11bc2ee5c4"
        )
        assert audit["identifiers"]["phase_audit_calls"] == 3
        assert audit["identifiers"]["parent_primary_audit_entry_id"] == (
            "0016-audit-0f797511301e994b"
        )
        assert audit["identifiers"]["parent_text_source_audit_entry_id"] == (
            "0020-audit-0f797511301e994b"
        )
        assert audit["identifiers"]["parent_audit_inputs_byte_identical"] is True
        assert audit["audit_id"] == "audit-f2d51a2ab527fc2d"
        assert audit["snapshot_digest"] == (
            "44cf6f11bc2ee5c4dd9132e02ae117f282eb7970d99b55a0983620fd4d268ff1"
        )
        audit_dir = Path(audit["directory"])
        freeze_dir = Path(freeze["directory"])
        assert (audit_dir / "input-document.json").read_bytes() == (
            freeze_dir / "input-document.json"
        ).read_bytes()
        # The substantive prompt messages are identical; the client resolves the model
        # from settings, so the request metadata field is not the source of the model.
        freeze_request = _read(freeze_dir / "critic-request.json")
        audit_request = _read(audit_dir / "critic-request.json")
        assert freeze_request["messages"] == audit_request["messages"]
    input_hashes = {records[entry]["input_document_sha256"] for entry in AUDIT_IDS}
    assert input_hashes == {
        "55209d3757cb7e5a98dfd5ba207714544584429f11b1dbc6162f679344e0637d"
    }
    assert len({records[entry]["files"]["input-document.json"] for entry in FREEZE_IDS}) == 1
    assert len({records[entry]["files"]["input-document.json"] for entry in AUDIT_IDS}) == 1
    assert len({records[entry]["files"]["critic-request.json"] for entry in FREEZE_IDS}) == 1
    assert len({records[entry]["files"]["critic-request.json"] for entry in AUDIT_IDS}) == 1
    assert len({records[entry]["files"]["template-rules.json"] for entry in AUDIT_IDS}) == 1
    assert len({records[entry]["evidence_block_sha256"] for entry in AUDIT_IDS}) == 1
    assert len({records[entry]["blueprint_sha256"] for entry in AUDIT_IDS}) == 1
    calls = [records[entry]["cost"] for entry in AUDIT_IDS]
    assert all(call["model"] == "gpt-6.1-terra" for call in calls)
    assert all(call["provider"] == "openai" for call in calls)
    assert round(sum(call["cost_usd"] for call in calls), 6) == 0.087022


def test_audit_verdicts_raw_calibrated_and_five_statuses() -> None:
    records = _records()
    expected = [
        {
            "raw_passed": False,
            "raw_quality": 0.78,
            "quality": 0.7,
            "blocking": 1,
            "advisory": 0,
            "execution": "PASS",
            "document": "FAIL",
            "acceptance": "REJECTED",
            "cost": 0.064185,
            "prompt_tokens": 52565,
            "completion_tokens": 2324,
            "cached_tokens": 0,
        },
        {
            "raw_passed": False,
            "raw_quality": 0.82,
            "quality": 0.9,
            "blocking": 0,
            "advisory": 2,
            "execution": "PASS",
            "document": "FAIL",
            "acceptance": "ACCEPTED",
            "cost": 0.015186,
            "prompt_tokens": 52565,
            "completion_tokens": 2511,
            "cached_tokens": 52562,
        },
        {
            "raw_passed": True,
            "raw_quality": 1.0,
            "quality": 1.0,
            "blocking": 0,
            "advisory": 0,
            "execution": "PASS",
            "document": "PASS",
            "acceptance": "ACCEPTED",
            "cost": 0.007651,
            "prompt_tokens": 52565,
            "completion_tokens": 1004,
            "cached_tokens": 52562,
        },
    ]
    for entry_id, expected_values in zip(AUDIT_IDS, expected, strict=True):
        verdict = _final_verdict(records, entry_id)
        assert verdict["raw_audit_verdict"]["passed"] is expected_values["raw_passed"]
        assert verdict["raw_quality_score"] == expected_values["raw_quality"]
        assert verdict["quality_score"] == expected_values["quality"]
        assert verdict["audit_execution_status"] == expected_values["execution"]
        assert verdict["document_quality_status"] == expected_values["document"]
        assert verdict["candidate_acceptance_status"] == expected_values["acceptance"]
        assert verdict["human_approval_status"] == "NOT_REQUESTED"
        assert verdict["publication_eligibility"] == "NOT_ELIGIBLE"
        assert verdict["grounding_ratio"] == 1.0
        assert verdict["hallucination_score"] == 0.0
        findings = verdict.get("findings") or []
        assert sum(
            1 for item in findings if item.get("severity") in {"high", "critical"}
        ) == expected_values["blocking"]
        assert len(findings) == expected_values["blocking"] + expected_values["advisory"]
        cost = records[entry_id]["cost"]
        assert cost["cost_usd"] == expected_values["cost"]
        assert cost["prompt_tokens"] == expected_values["prompt_tokens"]
        assert cost["completion_tokens"] == expected_values["completion_tokens"]
        assert cost["cached_tokens"] == expected_values["cached_tokens"]


def test_revision_8_is_rejected_with_parent_lineage_and_no_approval() -> None:
    live = _read(DOCS / "phase5.19-live-result.json")
    assert live["status"] == "rejected"
    assert live["outcome"] == "REJECTED_CANDIDATE"
    assert live["revision_status"] == "rejected"
    assert live["all_three_audits_pass"] is False
    assert live["primary_ok"] is False
    assert live["diagnostics_complete"] is True
    assert live["primary_outcome"] == "FAIL"
    assert live["five_statuses"] == {
        "audit_execution_status": "PASS",
        "document_quality_status": "FAIL",
        "candidate_acceptance_status": "REJECTED",
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
    }
    assert live["open_clarifications_after_audit"] == [
        "clar-44a952d9f2e239bf",
        "clar-794216999d1297a9",
    ]
    assert live["review_report"] is None
    assert live["acceptance_pack"] is None
    assert live["jira_notion_dry_run_plan"] is None
    assert live["audit_trail_verification"]["ok"] is True
    assert live["audit_trail_verification"]["records"] == 26
    assert live["historical_invariants"]["ok"] is True
    assert "No audit was re-run" in live["postprocessing_note"]
    assert live["final_pdf"]["path"] == (
        "docs/fin-509/phase5.19-revision-8-rejected-candidate.pdf"
    )
    assert live["final_pdf"]["consistency_ok"] is True
    assert (DOCS / "phase5.19-revision-8-rejected-candidate.pdf").is_file()
    # Generated DOCX is gitignored; verify locally when present.
    if (DOCS / "phase5.19-revision-8-word.docx").exists():
        assert (DOCS / "phase5.19-revision-8-word.docx").is_file()
    assert not (DOCS / "phase5.19-revision-8-accepted.pdf").exists()
    assert not (DOCS / "phase5.19-review-report.pdf").exists()
    assert not (DOCS / "phase5.19-acceptance-pack.json").exists()
    assert not (DOCS / "phase5.19-jira-notion-dry-run-plan.json").exists()
    with sqlite3.connect(
        f"file:{ROOT / 'data/scenario_b_live/runs.db'}?mode=ro", uri=True
    ) as connection:
        connection.row_factory = sqlite3.Row
        row = _revision_from_sql(_revision_row(connection, 8))
        row9 = _revision_from_sql(_revision_row(connection, 9))
        run = _run_row(connection)
    assert row is not None and row9 is not None and run is not None
    assert row.status == "rejected"
    assert row.parent_number == 7
    assert row.parent_digest == (
        "873c1b5fcfd6432a95a6ef4344d8c94824518608c0d8b037ad7eda367eb3d94b"
    )
    assert row.parent_audit_id == "audit-0f797511301e994b"
    assert row.audit_id == "audit-f2d51a2ab527fc2d"
    assert row.snapshot_hash == (
        "44cf6f11bc2ee5c4dd9132e02ae117f282eb7970d99b55a0983620fd4d268ff1"
    )
    assert row.audit_passed is False
    assert row.audit_report["audit_group"]["audit_group_id"] == (
        "audit-group-44cf6f11bc2ee5c4"
    )
    assert row.audit_report["audit_group"]["primary_audit_entry_id"] == AUDIT_IDS[0]
    assert row.audit_report["audit_group"]["diagnostic_audit_entry_ids"] == AUDIT_IDS[1:]
    assert row.audit_report["audit_group"]["parent"][
        "primary_verdict_entry_id"
    ] == "0016-audit-0f797511301e994b"
    assert row.audit_report["audit_group"]["parent"][
        "document_text_source_entry_id"
    ] == "0020-audit-0f797511301e994b"
    # Phase 5.20B appended Revision 9 and advanced the run; the Revision 8 row above
    # and the historical 5.19 live result remain unchanged.
    assert row9.status == "rejected"
    assert row9.parent_number == 8
    assert row9.parent_digest == row.snapshot_hash
    assert row9.audit_id == "audit-354afa7fe7b5483d"
    assert row9.snapshot_hash == (
        "d61262794521a6cd3c266f4dbe693add299ec5638f2aec21c22f8f9d0bfb5e85"
    )
    report = row9.audit_report
    assert report["audit_execution_status"] == "PASS"
    assert report["audit_status"] == "FAIL"
    assert report["attempt"] == 2
    assert report["attempt_authorization_id"] == (
        "SCENARIO-B-PHASE520B-REV9A1-ATTEMPT-02"
    )
    assert report["audit_group"]["audit_group_id"] == (
        "audit-group-d61262794521a6cd"
    )
    history = report["attempt_history"]
    assert [item["attempt"] for item in history] == [1, 2]
    original = history[0]["original_audit_report"]
    assert original["audit_execution_status"] == "ERROR"
    assert "CritiqueReport" in original["audit_error"]
    assert run["status"] == "failed"
    assert run["current_version"] == 9
    assert round(run["cost_usd"], 6) == 1.516933
    assert "Attempt 02 did not satisfy" in (run["halt_reason"] or "")


def test_consolidated_findings_classification_cf_and_discrepancies() -> None:
    comparison = _read(DOCS / "phase5.19-audit-comparison.json")
    assert comparison["unique_findings_count"] == 2
    assert comparison["all_three_audits_pass"] is False
    assert comparison["revision_status"] == "rejected"
    findings = {
        item["finding_id"]: item for item in comparison["consolidated_unique_findings"]
    }
    assert set(findings) == {"REV8-FINDING-01", "REV8-FINDING-02"}
    payment = findings["REV8-FINDING-01"]
    assert payment["issue_family"] == "payment_trigger_termination_reconciliation"
    assert payment["classification"] == "newly detected existing"
    assert set(payment["source_audits"]) == {"primary", "diagnostic"}
    assert set(payment["source_ordinals"]) == {1, 2}
    assert payment["severity"] == ["high", "medium"]
    assert payment["origin_statuses"] == ["Uncertain"]
    assert payment["parent_text_evidence"]["parent_text_verified"] is True
    assert payment["parent_text_evidence"]["referenced_clauses"] == ["15", "4"]
    assert payment["parent_text_evidence"]["referenced_clauses_unchanged"] is True
    cure = findings["REV8-FINDING-02"]
    assert cure["issue_family"] == "termination_cure_period"
    assert cure["classification"] == "newly detected existing"
    assert cure["source_audits"] == ["diagnostic"]
    assert cure["source_ordinals"] == [2]
    assert cure["severity"] == ["medium"]
    assert cure["parent_text_evidence"]["quoted_phrases"] == [
        "by written notice after a 30-day cure period"
    ]
    assert cure["parent_text_evidence"]["parent_text_verified"] is True
    cf = comparison["cf_01_cf_02_resolution"]
    assert cf["preflight_all_reproduced"] is True
    assert cf["preflight_candidate_all_resolved"] is True
    assert cf["audit_cf01_cf02_findings"] == 0
    assert cf["audit_confirms_no_cf01_cf02_findings"] is True
    assert cf["confirmed"] is True
    kinds = {item["kind"] for item in comparison["discrepancies"]}
    assert "finding_count_mismatch" in kinds
    assert "document_quality_verdict_discrepancy" in kinds
    assert "severity_discrepancy" in kinds
    assert any(
        item.get("finding_id") == "REV8-FINDING-01"
        and item["kind"] == "severity_discrepancy"
        for item in comparison["discrepancies"]
    )
    assert comparison["five_statuses"]["candidate_acceptance_status"] == "REJECTED"


def test_discrepancy_analysis_and_open_clarifications() -> None:
    analysis = _read(DOCS / "phase5.19-discrepancy-analysis.json")
    assert analysis["revision_status"] == "rejected"
    assert analysis["all_three_audits_pass"] is False
    assert analysis["counts"] == {
        "real_document_defects": 2,
        "possible_false_positives": 0,
        "owner_decisions_required": 4,
    }
    assert {
        item["decision_id"] for item in analysis["categories"]["owner_decisions_required"]
    } == {"OD-1", "OD-2", "OD-3", "OD-4"}
    assert analysis["categories"]["possible_false_positives"] == []
    assert analysis["open_clarification_ids"] == [
        "clar-44a952d9f2e239bf",
        "clar-794216999d1297a9",
    ]
    assert (DOCS / "phase5.19-discrepancy-analysis.md").is_file()
    # Phase 5.20A OD-4 later answered both requests.  The historical 5.19 discrepancy
    # analysis above is preserved, while the current database state must show the repaired
    # provenance and application in Revision 9.
    with sqlite3.connect(
        f"file:{ROOT / 'data/scenario_b_live/clarifications.db'}?mode=ro", uri=True
    ) as connection:
        rows = connection.execute(
            "SELECT request_id, status, source_revision, applied_revision FROM "
            "clarification_requests WHERE request_id IN (?, ?) ORDER BY request_id",
            ("clar-44a952d9f2e239bf", "clar-794216999d1297a9"),
        ).fetchall()
        open_rows = connection.execute(
            "SELECT request_id FROM clarification_requests "
            "WHERE run_id = ? AND status IN ('open', 'partially_answered')",
            (LIVE_RUN_ID,),
        ).fetchall()
    assert open_rows == []
    assert rows == [
        ("clar-44a952d9f2e239bf", "answered", 8, 9),
        ("clar-794216999d1297a9", "answered", 8, 9),
    ]


def test_historical_invariants_unchanged_and_frozen_artifacts_bound() -> None:
    if not (ROOT / "data" / "runs.db").exists() or not (
        ROOT / "data" / "clarifications.db"
    ).exists():
        pytest.skip("NOT RUN: local protected stores are not tracked in CI")
    baseline = _read(DOCS / "phase5.19-protected-baseline.json")
    after = _read(DOCS / "phase5.19-historical-invariants-after.json")
    assert after["comparison"]["ok"] is True
    assert after["comparison"]["errors"] == []
    records = _records()
    for entry_id, expected in baseline["audit_trail_entries"].items():
        record = records[entry_id]
        assert record["files"] == expected["files"]
        assert _sha(Path(record["path"])) == expected["provenance_sha256"]
    # Historical Scenario B revisions 1-7 are byte-equivalent at the row level.
    with sqlite3.connect(
        f"file:{ROOT / 'data/scenario_b_live/runs.db'}?mode=ro", uri=True
    ) as connection:
        connection.row_factory = sqlite3.Row
        for number in range(1, 8):
            row = _revision_from_sql(_revision_row(connection, number))
            assert row is not None
            assert _canonical(row.__dict__) == baseline["store_revisions"][str(number)][
                "sha256"
            ]
    for path, digest in baseline["scenario_a"].items():
        assert _sha(ROOT / path) == digest
    for path, digest in baseline["historical_documents"].items():
        if path == "docs/fin-509/phase5.12b-budget.json":
            continue
        assert _sha(ROOT / path) == digest, path
    # Existing clarification rows keep their original 14-column values; the append-only
    # schema added applied_revision and two new open rows from the audit findings.
    with sqlite3.connect(
        f"file:{ROOT / 'data/scenario_b_live/clarifications.db'}?mode=ro", uri=True
    ) as connection:
        connection.row_factory = sqlite3.Row
        current = {
            row["request_id"]: dict(row)
            for row in connection.execute(
                "SELECT * FROM clarification_requests WHERE run_id = ?", (LIVE_RUN_ID,)
            )
        }
    assert len(current) == 16
    for request_id, expected_hash in baseline["clarifications"]["rows"].items():
        row = dict(current[request_id])
        row.pop("applied_revision", None)
        assert _canonical(row) == expected_hash, request_id
    # Budget ledger prior attempts and authorisation remain preserved.
    ledger = _read(DOCS / "phase5.12b-budget.json")
    assert ledger["attempts"][: len(baseline["budget_prior"]["attempts"])] == (
        baseline["budget_prior"]["attempts"]
    )
    assert ledger["phase_authorisations"][:1] == baseline["budget_prior"][
        "phase_authorisations"
    ]
    # Evidence summary and live result bind the final artifacts by digest.
    evidence = _read(DOCS / "phase5.19-evidence-audit-summary.json")
    for binding in evidence["artifacts"].values():
        if isinstance(binding, dict) and "path" in binding:
            assert _sha(ROOT / binding["path"]) == binding["sha256"]
    live = _read(DOCS / "phase5.19-live-result.json")
    for key in ("final_pdf", "final_word", "evidence_audit_summary", "comparison"):
        binding = live[key]
        assert _sha(ROOT / binding["path"]) == binding["sha256"]
    assert (DOCS / "phase5.19-report.md").is_file()
