"""Phase 5.17D tests: three frozen-Revision-7 audits, binding, budget and persistence."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from sowsprint.workspace.audit_binding import (
    diagnostic_quality_detail,
    verify_audit_binding,
)
from sowsprint.workspace.config import WorkspaceConfig
from sowsprint.workspace.service import WorkspaceService

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
# Frozen Revision 7 fixture from 8071198: the workspace UAT must stay on Rev7 even while the
# parallel Phase 5.18 work advances the live Scenario B store.
LIVE = ROOT / "tests" / "fixtures" / "uat_workspace_517" / "scenario_b_live"
AUDIT_REPORT = DOCS / "phase5.17-audit-report.json"
LIVE_RESULT = DOCS / "phase5.17-live-result.json"
BUDGET = DOCS / "phase5.17-budget.json"
COMPARISON = DOCS / "phase5.17d-audit-comparison.json"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_exactly_three_independent_audits_and_immutable_group() -> None:
    report = _read(AUDIT_REPORT)
    result = _read(LIVE_RESULT)
    audits = sorted(report["audits"], key=lambda item: item["audit_ordinal"])
    assert [item["audit_role"] for item in audits] == ["primary", "diagnostic", "diagnostic"]
    assert [item["audit_ordinal"] for item in audits] == [1, 2, 3]
    assert [item["audit_entry_id"] for item in audits] == [
        "0016-audit-0f797511301e994b",
        "0018-audit-0f797511301e994b",
        "0020-audit-0f797511301e994b",
    ]
    assert {item["audit_id"] for item in audits} == {"audit-0f797511301e994b"}
    assert {item["snapshot_digest"] for item in audits} == {
        "873c1b5fcfd6432a95a6ef4344d8c94824518608c0d8b037ad7eda367eb3d94b"
    }
    group = report["audit_group"]
    assert group["audit_group_id"] == "audit-group-873c1b5fcfd6432a"
    assert group["primary_audit_entry_id"] == "0016-audit-0f797511301e994b"
    assert group["diagnostic_audit_entry_ids"] == [
        "0018-audit-0f797511301e994b",
        "0020-audit-0f797511301e994b",
    ]
    assert len(result["calls"]) == 3
    assert result["primary_outcome"] == "FAIL"
    assert result["revision_status"] == "rejected"
    assert result["primary_ok"] is False
    assert result["diagnostics_complete"] is True
    assert len(result["new_material_diagnostic_findings"]) == 2
    assert all(item["finish_reason"] == "stop" for item in result["calls"])
    assert all(item["success"] for item in result["calls"])


def test_audit_results_scores_and_conservative_outcome() -> None:
    report = _read(AUDIT_REPORT)
    audits = {item["audit_ordinal"]: item for item in report["audits"]}
    assert audits[1]["audit_execution_status"] == "PASS"
    assert audits[1]["document_quality_status"] == "FAIL"
    assert audits[1]["candidate_acceptance_status"] == "ACCEPTED"
    assert audits[1]["quality_score"] == 0.95
    assert len(audits[1]["findings"]) == 1
    assert audits[1]["blocking_findings_count"] == 0
    assert audits[2]["audit_execution_status"] == "PASS"
    assert audits[2]["document_quality_status"] == "PASS"
    assert audits[2]["quality_score"] == 1.0
    assert audits[2]["findings"] == []
    assert audits[3]["audit_execution_status"] == "PASS"
    assert audits[3]["document_quality_status"] == "FAIL"
    assert audits[3]["quality_score"] == 0.9
    assert len(audits[3]["findings"]) == 2
    assert all(item["candidate_acceptance_status"] == "ACCEPTED" for item in audits.values())
    assert all(item["human_approval_status"] == "NOT_REQUESTED" for item in audits.values())
    assert all(item["publication_eligibility"] == "NOT_ELIGIBLE" for item in audits.values())
    assert all(item["grounding_ratio"] == 1.0 for item in audits.values())


def test_consolidated_unique_findings_are_two_medium_findings() -> None:
    comparison = _read(COMPARISON)
    findings = comparison["consolidated_unique_findings"]
    assert len(findings) == 2
    classifications = {item["classification"] for item in findings}
    assert classifications == {
        "repeated_rejection_contradiction",
        "sowb9_external_calls",
    }
    for item in findings:
        assert item["severity"] == "medium"
        assert item["source_audits"]
        assert item["descriptions"]
    repeated = next(
        item
        for item in findings
        if item["classification"] == "repeated_rejection_contradiction"
    )
    assert set(repeated["source_audits"]) == {"primary", "diagnostic"}
    assert any("acceptance" in item or "summary" in item for item in repeated["descriptions"])
    external = next(
        item for item in findings if item["classification"] == "sowb9_external_calls"
    )
    assert external["source_audits"] == ["diagnostic"]
    assert comparison["primary_outcome"] == "FAIL"
    assert comparison["revision_status"] == "rejected"


def test_revision_7_is_rejected_with_explicit_binding_and_no_approval() -> None:
    with sqlite3.connect(f"file:{LIVE / 'runs.db'}?mode=ro", uri=True) as connection:
        row = connection.execute(
            "SELECT status, audit_report, document, snapshot_hash FROM revisions "
            "WHERE run_id = ? AND number = 7",
            ("run-scenario-b-live-001",),
        ).fetchone()
        run = connection.execute(
            "SELECT status, current_version, halt_reason FROM runs WHERE run_id = ?",
            ("run-scenario-b-live-001",),
        ).fetchone()
    assert row is not None and run is not None
    status, raw_report, _raw_document, snapshot = row
    report = json.loads(raw_report)
    assert status == "rejected"
    assert run[0] == "failed" and run[1] == 7
    assert report["human_approval_status"] == "NOT_REQUESTED"
    assert report["publication_eligibility"] == "NOT_ELIGIBLE"
    assert report["audit_group"]["audit_group_id"] == "audit-group-873c1b5fcfd6432a"
    assert report["audit_group"]["primary_audit_entry_id"] == "0016-audit-0f797511301e994b"
    assert len(report["audit_group"]["diagnostic_audit_entry_ids"]) == 2
    verification = verify_audit_binding(
        report,
        audit_root=LIVE / "audit-trail",
        expected_audit_id="audit-0f797511301e994b",
        expected_snapshot_digest=snapshot,
        expected_revision_number=7,
    )
    assert verification.ok is True
    # Phase 5.17F P1: completion (execution) and quality are separate.  Both diagnostics executed
    # (complete), but diagnostic 3 did not pass quality, so the positive result is False.
    assert verification.diagnostics_complete is True
    assert verification.diagnostics_executed is True
    assert verification.diagnostics_positive is False
    assert verification.diagnostic_findings_count == 2
    assert "Audit completed. Document quality FAIL. 2 findings." in diagnostic_quality_detail(
        verification
    )
    assert "Revision 7 rejected" in (run[2] or "")
    assert "removed 4 specific defect(s); no new blockers" not in (run[2] or "")


def test_workspace_gate_blocks_revision_7_and_shows_diagnostics_separately(tmp_path: Path) -> None:
    # The Workspace reads the real isolated store read-only for this gate check.
    live_config = WorkspaceConfig(
        store_root=None,
        runs_db=LIVE / "runs.db",
        clarifications_db=LIVE / "clarifications.db",
        review_db=tmp_path / "review.db",
        provisioning_db=tmp_path / "provisioning.db",
        checkpoint_url=f"sqlite:///{tmp_path / 'checkpoints.db'}",
        audit_trail=LIVE / "audit-trail",
        label="LIVE READ ONLY",
        synthetic=False,
    )
    case = WorkspaceService(live_config).case("run-scenario-b-live-001")
    assert case is not None
    assert case.revision_number == 7
    assert not case.gate.allowed
    failed = [check.code for check in case.gate.failed]
    for code in (
        "document_quality",
        "revision_status",
        "diagnostic_audits",
        "diagnostic_findings",
        "unresolved_findings",
    ):
        assert code in failed
    assert "audit_trail_integrity" not in failed
    assert "diagnostic_audit_execution" not in failed  # both executed; quality is the block
    assert "diagnostic audit incomplete" not in case.status_reason.lower()
    assert "Audit completed. Document quality FAIL. 2 findings." in case.status_reason
    assert case.state.diagnostic_audits_executed is True
    assert case.state.diagnostic_audits_positive is False
    assert case.audit_binding is not None and case.audit_binding.binding_ok
    assert case.audit_trail_entry["entry_id"] == "0016-audit-0f797511301e994b"
    assert case.primary_audit_result["role"] == "primary"
    assert len(case.diagnostic_audit_results) == 2
    assert [item["audit_entry_id"] for item in case.diagnostic_audit_results] == [
        "0018-audit-0f797511301e994b",
        "0020-audit-0f797511301e994b",
    ]


def test_budget_and_historical_invariants() -> None:
    budget = _read(BUDGET)
    assert budget["critic_calls"] == 3
    assert round(budget["critic_cost_usd"], 6) == 0.082176
    assert budget["legal_cost_usd"] == 0.0
    assert budget["embedding_cost_usd"] == 0.0
    assert round(budget["total_approved_spent_usd"], 6) == 15.099945
    assert round(budget["total_approved_remaining_usd"], 6) == 8.900055
    assert budget["phase517_authorisation_cap_usd"] == 3.0
    assert round(budget["phase517_spent_this_phase_usd"], 6) == 0.082176
    result = _read(LIVE_RESULT)
    assert result["baseline_final"]["ok"] is True
    assert result["audit_trail_verification"]["ok"] is True
    assert result["audit_trail_verification"]["records"] == 20
    with sqlite3.connect(f"file:{LIVE / 'runs.db'}?mode=ro", uri=True) as connection:
        rows = connection.execute(
            "SELECT number, snapshot_hash, status, audit_id FROM revisions ORDER BY number"
        ).fetchall()
    expected_hashes = {
        1: "ae1b3d2a17d1dd26fcedbf027e1ffa5d8dd2fda436b5eca8c01e0e4c6b05c6b7",
        2: "866feb4d04603eeab8eff7896c70f96f83f9a63358fa72e735f559be6ed5b983",
        3: "8c3d66a2e899a772a02a652e4c202813277264168e9f23973b205d5458d39756",
        4: "b18b67528b0e6426c0fbeb39f38469a34345abc8d5fd5928e29df8ed04f0ee12",
        5: "83342afb87fea04ccda2396a9acec7d4a02256f04ebb61fc11b1506f62b3e624",
        6: "81da638331ae173e852d3d8ecaef7f86a2611d6df2dde93a9f524a587f89b856",
    }
    assert len(rows) == 7
    for number, digest, _status, _audit in rows[:6]:
        assert digest == expected_hashes[number]
    assert rows[6][2] == "rejected"
    assert rows[6][3] == "audit-0f797511301e994b"
    with sqlite3.connect(f"file:{LIVE / 'clarifications.db'}?mode=ro", uri=True) as connection:
        open_count = connection.execute(
            "SELECT COUNT(*) FROM clarification_requests WHERE status = 'open'"
        ).fetchone()[0]
    assert open_count == 0
