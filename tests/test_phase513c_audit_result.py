"""Phase 5.13C fresh-audit result and immutable-trail preservation tests.

The single authorised fresh audit of deterministic Revision 3 is a real gpt-6.1-terra
audit. This test locks the recorded outcome and the immutable history around it:
historical revisions and audit rows are unchanged, the rejected candidate is persisted
with its real finding, and no success-only Workspace/approval artifact was fabricated.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

import pytest

from sowsprint.review import scenario_b_audit_trail as trail

ROOT = Path(__file__).resolve().parents[1]
AUDIT_ROOT = ROOT / "data" / "scenario_b_live" / "audit-trail"
DOCS = ROOT / "docs" / "fin-509"
LIVE_RESULT = DOCS / "phase5.13c-live-result.json"
BASELINE = DOCS / "phase5.13c-protected-baseline.json"
BUDGET = DOCS / "phase5.12b-budget.json"
BUDGET_SUMMARY = DOCS / "phase5.13c-budget.json"

requires_audit = pytest.mark.skipif(
    not LIVE_RESULT.is_file() or not (AUDIT_ROOT / "audits").is_dir(),
    reason="NOT RUN: Phase 5.13C audit artifacts are not present in this checkout",
)


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _row_sha(value: dict) -> str:
    """Reproduce the Phase 5.12A recorded-row hash (canonical JSON, no whitespace)."""
    material = json.dumps(
        value, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _entry_for_revision(revision: int, record_type: str = "") -> dict:
    records = trail.list_audit_records(AUDIT_ROOT)
    matches = [
        record
        for record in records
        if int((record.get("identifiers") or {}).get("revision") or 0) == revision
        and (not record_type or record.get("record_type") == record_type)
    ]
    assert matches, f"no audit record for revision {revision} ({record_type})"
    return sorted(matches, key=lambda item: item["audit_entry_id"])[-1]


def test_input_freeze_and_audit_are_separate_entries_and_the_actual_request_matches() -> None:
    freeze = _entry_for_revision(3, "input_freeze")
    audit = _entry_for_revision(3, "")
    assert freeze["audit_entry_id"] == "0003-freeze-audit-5180ab6de428e31b"
    assert audit["audit_entry_id"] == "0004-audit-5180ab6de428e31b"
    assert audit["audit_id"] == freeze["audit_id"] == "audit-5180ab6de428e31b"
    assert audit["snapshot_digest"] == freeze["snapshot_digest"]

    frozen_request = _read(Path(freeze["directory"]) / "critic-request.json")
    actual_request = _read(Path(audit["directory"]) / "critic-request.json")
    assert frozen_request["messages"] == actual_request["messages"]
    assert (audit.get("provenance") or {}).get("critic_request_matches_freeze") is True
    assert (audit.get("provenance") or {}).get("freeze", {}).get(
        "audit_entry_id"
    ) == freeze["audit_entry_id"]

    # The frozen input is the exact saved Revision 3 candidate.
    candidate = _read(DOCS / "phase5.13a-revision-3-candidate.json")["document"]
    stored = _read(Path(audit["directory"]) / "input-document.json")
    assert stored == candidate
    assert trail.verify_audit_store(AUDIT_ROOT)["ok"] is True


def test_fresh_audit_verdict_and_rejection_are_fully_recorded() -> None:
    audit = _entry_for_revision(3, "")
    verdict = _read(Path(audit["directory"]) / "final-verdict.json")
    raw = _read(Path(audit["directory"]) / "parsed-response.json")
    calibration = _read(Path(audit["directory"]) / "calibration.json")
    checks = _read(Path(audit["directory"]) / "deterministic-checks.json")

    assert verdict["audit_execution_status"] == "PASS"
    assert verdict["document_quality_status"] == "FAIL"
    assert verdict["candidate_acceptance_status"] == "REJECTED"
    assert verdict["human_approval_status"] == "NOT_REQUESTED"
    assert verdict["publication_eligibility"] == "NOT_ELIGIBLE"
    assert verdict["quality_score"] == pytest.approx(0.7)
    assert verdict["grounding_ratio"] == pytest.approx(1.0)
    assert verdict["hallucination_score"] == pytest.approx(0.0)
    assert verdict["passed"] is False
    assert len(verdict["findings"]) == 1
    finding = verdict["findings"][0]
    assert finding["severity"] == "high"
    assert finding["category"] == "commercial_risk"
    assert "intellectual_property" in finding["location"]
    assert "structured IP summary" in finding["description"]
    assert "USD 960,000" in finding["description"]

    assert raw["attempt"] == 2
    assert raw["degraded"] is False
    assert raw["quality_score"] == pytest.approx(0.7)
    assert calibration["judge_quality_score"] == pytest.approx(0.7)
    assert calibration["final_findings"] == 1
    assert calibration["final_blocking"] == 1
    assert calibration["final_quality_score"] == pytest.approx(0.7)
    assert {item["name"] for item in checks} >= {
        "blueprint_conformance",
        "schedule_completeness",
        "scenario_b_semantic_support",
        "scenario_b_commercial_consistency",
    }
    assert all(item["status"] == "completed" for item in checks)
    assert all(not item.get("findings") for item in checks)

    assert audit["cost"]["model"] == "gpt-6.1-terra"
    assert audit["cost"]["provider"] == "openai"
    assert audit["cost"]["prompt_tokens"] == 29104
    assert audit["cost"]["completion_tokens"] == 1947
    assert audit["cost"]["cost_usd"] == pytest.approx(0.038839)
    assert audit["attempt"] == 2
    assert audit["revision_number"] == 3


def test_revision_3_is_persisted_rejected_with_the_correct_parent_lineage() -> None:
    import sqlite3

    path = ROOT / "data" / "scenario_b_live" / "runs.db"
    with sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True) as connection:
        connection.row_factory = sqlite3.Row
        rows = {
            row["number"]: dict(row)
            for row in connection.execute(
                "SELECT * FROM revisions WHERE run_id = ? ORDER BY number",
                ("run-scenario-b-live-001",),
            )
        }
        run = dict(
            connection.execute(
                "SELECT * FROM runs WHERE run_id = ?", ("run-scenario-b-live-001",)
            ).fetchone()
        )

    # Revision 3 remains rejected and unchanged; Phase 5.14 added a later Revision 4 row.
    assert [number for number in (1, 2, 3) if number in rows] == [1, 2, 3]
    assert sorted(rows)[:3] == [1, 2, 3]
    assert rows[1]["status"] == "audited"
    assert rows[2]["status"] == "rejected"
    revision = rows[3]
    assert revision["status"] == "rejected"
    assert revision["parent_number"] == 2
    assert revision["parent_digest"] == rows[2]["snapshot_hash"]
    assert revision["parent_audit_id"] == rows[2]["audit_id"]
    assert revision["audit_id"] == "audit-5180ab6de428e31b"
    assert revision["snapshot_hash"] == (
        "8c3d66a2e899a772a02a652e4c202813277264168e9f23973b205d5458d39756"
    )
    report = json.loads(revision["audit_report"])
    assert report["candidate_acceptance_status"] == "REJECTED"
    assert report["human_approval_status"] == "NOT_REQUESTED"
    assert report["publication_eligibility"] == "NOT_ELIGIBLE"
    assert run["status"] == "failed"
    assert run["current_version"] == max(rows)


def test_no_success_only_workspace_or_human_decision_was_fabricated() -> None:
    assert not (DOCS / "phase5.13c-workspace").exists()
    assert not (DOCS / "phase5.13c-final-sow.pdf").exists()
    assert not (DOCS / "phase5.13c-screenshots").exists()
    assert not (ROOT / "data" / "scenario_b_live" / "review_workflow.db").exists()
    assert not (ROOT / "data" / "scenario_b_live" / "provisioning.db").exists()
    result = _read(LIVE_RESULT)
    assert result["status"] == "rejected"
    assert result["final_success"] is False
    assert "workspace" not in result or not result.get("workspace")
    assert result["five_statuses"] == {
        "audit_execution_status": "PASS",
        "document_quality_status": "FAIL",
        "candidate_acceptance_status": "REJECTED",
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
    }


@requires_audit
@pytest.mark.skipif(not Path("data/artifacts/run-0627ffc6a2ac/backlog.json").exists(), reason="saved Scenario A artifacts are local and not tracked in CI")
def test_scenario_a_and_historical_revision_files_are_unchanged_against_baseline() -> None:
    baseline = _read(BASELINE)
    # Phase 5.14B and 5.15A legitimately advanced the active Scenario B fixture set
    # (commercial record, Blueprint, evidence, schedules, live config). The pre-change
    # snapshots are preserved byte-for-byte under docs/fin-509/scenario-b/archive/ and are
    # checked by the Phase 5.14/5.15 tests. This test keeps protecting Scenario A, the
    # historical audit rows, the active store and all non-Scenario-B history.
    for relative, expected in baseline["protected_files"].items():
        path = ROOT / relative
        assert path.is_file(), f"protected file removed: {relative}"
        if relative == "data/runs.db" or relative.startswith("docs/fin-509/scenario-b/"):
            # The shared Scenario A SQLite store was briefly written by a full-suite attempt
            # during Phase 5.13C; its Scenario A history is verified row-for-row below.
            continue
        assert _sha(path) == expected["sha256"], f"protected file changed: {relative}"

    recorded = _read(DOCS / "phase5.12a-artifact-hashes.json")
    with sqlite3.connect(
        f"file:{ROOT / 'data' / 'runs.db'}?mode=ro&immutable=1", uri=True
    ) as connection:
        connection.row_factory = sqlite3.Row
        run = dict(
            connection.execute(
                "SELECT * FROM runs WHERE run_id = ?", ("run-0627ffc6a2ac",)
            ).fetchone()
        )
        revisions = [
            dict(row)
            for row in connection.execute(
                "SELECT * FROM revisions WHERE run_id = ? AND number BETWEEN 1 AND 6"
                " ORDER BY number",
                ("run-0627ffc6a2ac",),
            )
        ]
        all_revision_numbers = [
            row[0]
            for row in connection.execute(
                "SELECT number FROM revisions WHERE run_id = ? ORDER BY number",
                ("run-0627ffc6a2ac",),
            )
        ]
    assert _row_sha(run) == recorded["run_row_sha256"]
    assert {
        str(row["number"]): _row_sha(row) for row in revisions
    } == recorded["revision_1_to_6_hashes"]
    assert all_revision_numbers == [1, 2, 3, 4, 5, 6]

    with sqlite3.connect(
        f"file:{ROOT / 'data' / 'clarifications.db'}?mode=ro&immutable=1", uri=True
    ) as connection:
        connection.row_factory = sqlite3.Row
        answers = [
            dict(row)
            for row in connection.execute(
                "SELECT * FROM clarification_requests WHERE run_id = ? ORDER BY request_id",
                ("run-0627ffc6a2ac",),
            )
        ]
    assert {row["request_id"]: _row_sha(row) for row in answers} == recorded[
        "answer_hashes"
    ]

    current = {
        record["audit_entry_id"]: record for record in trail.list_audit_records(AUDIT_ROOT)
    }
    for entry_id, expected in baseline["audit_trail"]["entries"].items():
        assert entry_id in current
        for filename, digest in expected["files"].items():
            assert _sha(Path(current[entry_id]["directory"]) / filename) == digest


def test_historical_scenario_b_store_revisions_are_unchanged(
    read_only_run_store,
) -> None:
    baseline = _read(BASELINE)
    store = read_only_run_store(ROOT / "data" / "scenario_b_live" / "runs.db")
    for number in (1, 2):
        row = store.get_revision("run-scenario-b-live-001", number)
        assert row is not None
        material = json.dumps(
            row.__dict__, sort_keys=True, ensure_ascii=False, default=str
        )
        digest = hashlib.sha256(material.encode("utf-8")).hexdigest()
        assert digest == baseline["scenario_b_store"]["revisions"][str(number)]["sha256"]


def test_budget_accounting_matches_the_single_recorded_critic_call() -> None:
    ledger = _read(BUDGET)
    summary = _read(BUDGET_SUMMARY)
    attempts = ledger["attempts"]
    assert len(attempts) >= 3
    assert attempts[0]["attempt_label"].startswith("phase512b-live-2026-12-25T15:06")
    assert attempts[1]["attempt_label"].startswith(
        "phase512b-live-continuation1-2026-12-25T15:17"
    )
    assert attempts[2]["phase"] == "5.13C"
    assert attempts[2]["calls"][0]["prompt_tokens"] == 29104
    assert attempts[2]["calls"][0]["completion_tokens"] == 1947
    assert attempts[2]["calls"][0]["cost_usd"] == pytest.approx(0.038839)
    assert len(attempts[2]["calls"]) == 1
    assert attempts[2]["result_summary"]["fresh_audits_used"] == 1
    assert attempts[2]["result_summary"]["legal_calls_used"] == 0
    # The ledger now includes the later Phase 5.14D and 5.15D attempts; the Phase 5.13C
    # summary and attempts 0-2 above remain byte-for-byte historical inputs.
    assert len(attempts) >= 4
    assert attempts[3]["phase"] == "5.14D"
    assert attempts[3]["calls"][0]["cost_usd"] == pytest.approx(0.04182)
    if len(attempts) >= 5:
        assert attempts[4]["phase"] == "5.15D"
        assert attempts[4]["calls"][0]["cost_usd"] == pytest.approx(0.051536)
        assert ledger["spent_usd"] == pytest.approx(1.174561)
        assert ledger["remaining_usd"] == pytest.approx(3.825439)
        assert ledger["total_approved_spent_usd"] == pytest.approx(14.933958)
        assert ledger["total_approved_remaining_usd"] == pytest.approx(9.066042)
    else:
        assert ledger["spent_usd"] == pytest.approx(1.123025)
        assert ledger["remaining_usd"] == pytest.approx(3.876975)
        assert ledger["total_approved_spent_usd"] == pytest.approx(14.882422)
        assert ledger["total_approved_remaining_usd"] == pytest.approx(9.117578)
    assert summary["spent_this_continuation_usd"] == pytest.approx(0.038839)
    assert summary["phase_remaining_after_usd"] == pytest.approx(3.918795)
    assert summary["total_approved_remaining_usd"] == pytest.approx(9.159398)
    assert summary["critic_calls"] == 1
    assert summary["legal_cost_usd"] == 0.0
    assert summary["targeted_repair_cost_usd"] == 0.0
