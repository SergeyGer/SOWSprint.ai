"""Phase 5.17B P0 workspace gate tests: allow-list, explicit binding, trail integrity."""

from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path

import pytest

from sowsprint.workspace.audit_binding import verify_audit_binding
from sowsprint.workspace.config import WorkspaceConfig
from sowsprint.workspace.decisions import ApprovalBlockedError
from sowsprint.workspace.service import WorkspaceService
from sowsprint.workspace.status import (
    READY_FOR_APPROVAL,
    BackendState,
    business_status,
    evaluate_gate,
)
from sowsprint.workspace.synthetic import (
    READY_A,
    build_workspace,
)

ROOT = Path(__file__).resolve().parents[1]
LIVE = ROOT / "data" / "scenario_b_live"


def _config(target: Path) -> WorkspaceConfig:
    return WorkspaceConfig(
        store_root=target,
        runs_db=target / "runs.db",
        clarifications_db=target / "clarifications.db",
        review_db=target / "review_workflow.db",
        provisioning_db=target / "provisioning.db",
        checkpoint_url=f"sqlite:///{target / 'checkpoints.db'}",
        audit_trail=target / "audit-trail",
        label="TEST WORKSPACE",
        synthetic=True,
    )


def _workspace(tmp_path: Path, *, copy_live: bool = False) -> tuple[Path, WorkspaceService]:
    target = tmp_path / "workspace"
    build_workspace(target, copy_live=copy_live, live_root=LIVE)
    return target, WorkspaceService(_config(target))


def _passing_state(**overrides: object) -> BackendState:
    values = {
        "revision_number": 7,
        "snapshot_digest": "d" * 64,
        "revision_status": "accepted",
        "audit_execution_status": "PASS",
        "document_quality_status": "PASS",
        "candidate_acceptance_status": "ACCEPTED",
        "findings_count": 0,
        "blocking_findings_count": 0,
        "open_clarifications": 0,
        "revision_numbering_consistent": True,
        "latest": True,
        "audit_binding_ok": True,
        "diagnostic_audits_executed": True,
        "diagnostic_audits_positive": True,
        "diagnostic_findings_count": 0,
        "audit_trail_ok": True,
    }
    values.update(overrides)
    return BackendState(**values)


def test_allow_list_blocks_paused_rejected_failed_incomplete_superseded_empty_unknown() -> None:
    for status in (
        "PAUSED",
        "REJECTED",
        "FAILED",
        "INCOMPLETE",
        "SUPERSEDED",
        "WITHDRAWN",
        "ARCHIVED",
        "",
        "SOMETHING_UNKNOWN",
    ):
        state = _passing_state(revision_status=status)
        gate = evaluate_gate(state)
        assert not gate.allowed, status
        assert "revision_status" in [check.code for check in gate.failed]
    # Phase 5.17F P0: the explicit allow-list is ACCEPTED only.  The historic `audited` status is
    # blocked at display, decision save and publication even when every other gate passes.
    for status in ("accepted", "ACCEPTED", "Accepted"):
        allowed = _passing_state(revision_status=status)
        assert evaluate_gate(allowed).allowed, status
        assert business_status(allowed, human_decision=None) == READY_FOR_APPROVAL
    for status in ("audited", "AUDITED", "Audited"):
        blocked = _passing_state(revision_status=status)
        gate = evaluate_gate(blocked)
        assert not gate.allowed, status
        assert "revision_status" in [check.code for check in gate.failed]
        assert business_status(blocked, human_decision=None) != READY_FOR_APPROVAL


@pytest.mark.parametrize(
    "override",
    [
        {"audit_execution_status": "FAIL"},
        {"document_quality_status": "FAIL"},
        {"candidate_acceptance_status": "REJECTED"},
        {"findings_count": 1},
        {"open_clarifications": 1},
        {"open_clarifications": None},
        {"latest": False},
        {"revision_numbering_consistent": False},
        {"audit_binding_ok": False},
        {"diagnostic_audits_executed": False},
        {"diagnostic_audits_positive": False},
        {"diagnostic_findings_count": 1},
        {"audit_trail_ok": False},
    ],
)
def test_accepted_status_still_requires_every_mandatory_gate(override) -> None:
    state = _passing_state(revision_status="accepted", **override)
    gate = evaluate_gate(state)
    assert not gate.allowed, override
    assert "revision_status" not in [check.code for check in gate.failed]


def test_primary_pass_with_unresolved_or_incomplete_diagnostics_blocks() -> None:
    unresolved = _passing_state(diagnostic_findings_count=2)
    gate = evaluate_gate(unresolved)
    assert not gate.allowed
    assert "diagnostic_findings" in [check.code for check in gate.failed]
    not_positive = _passing_state(diagnostic_audits_positive=False)
    gate = evaluate_gate(not_positive)
    assert not gate.allowed
    assert "diagnostic_audits" in [check.code for check in gate.failed]
    not_executed = _passing_state(
        diagnostic_audits_executed=False, diagnostic_audits_positive=False
    )
    gate = evaluate_gate(not_executed)
    assert not gate.allowed
    assert "diagnostic_audit_execution" in [check.code for check in gate.failed]
    assert "diagnostic_audits" in [check.code for check in gate.failed]
    missing_binding = _passing_state(audit_binding_ok=False)
    gate = evaluate_gate(missing_binding)
    assert not gate.allowed
    assert "audit_binding" in [check.code for check in gate.failed]
    bad_trail = _passing_state(audit_trail_ok=False)
    gate = evaluate_gate(bad_trail)
    assert not gate.allowed
    assert "audit_trail_integrity" in [check.code for check in gate.failed]


def test_workspace_shows_primary_and_diagnostics_separately(tmp_path: Path) -> None:
    _, service = _workspace(tmp_path)
    case = service.case(READY_A)
    assert case is not None
    assert case.gate.allowed
    assert case.primary_audit_result is not None
    assert case.primary_audit_result["role"] == "primary"
    assert len(case.diagnostic_audit_results) == 2
    assert all(item["role"] == "diagnostic" for item in case.diagnostic_audit_results)
    assert case.audit_binding is not None and case.audit_binding.binding_ok
    assert case.audit_binding.audit_group_id
    assert case.audit_binding.primary.audit_entry_id == case.audit_trail_entry["entry_id"]


def test_primary_selection_is_never_matches_last(tmp_path: Path) -> None:
    target, _ = _workspace(tmp_path, copy_live=True)
    service = WorkspaceService(_config(target))
    case = service.case("run-scenario-b-live-001", 6)
    assert case is not None
    assert case.audit_trail_entry is not None
    # Revision 6 has entries 0010 (primary), 0012 and 0014 (diagnostics).  The old
    # matches[-1] bug returned 0014; the explicit/role-aware selection must return 0010.
    assert case.audit_trail_entry["entry_id"] == "0010-audit-14a898e3385500ea"
    assert not case.gate.allowed  # Rev6 has no explicit binding and is rejected anyway
    assert "audit_binding" in [check.code for check in case.gate.failed]


def test_missing_and_corrupt_trail_block_approval(tmp_path: Path) -> None:
    target, service = _workspace(tmp_path)
    case = service.case(READY_A)
    assert case is not None and case.gate.allowed
    # Corrupt one referenced audit artifact after the case was built; approve() re-verifies.
    entry_id = case.audit_trail_entry["entry_id"]
    artifact = target / "audit-trail" / "audits" / entry_id / "raw-response.txt"
    artifact.write_text("tampered", encoding="utf-8")
    with pytest.raises(ApprovalBlockedError):
        service.approve(
            run_id=READY_A,
            revision_number=5,
            snapshot_digest=case.snapshot_digest,
            actor_id="workspace-reviewer",
            actor_role="approver",
        )
    assert service.case(READY_A).gate.code in {
        "audit_trail_integrity",
        "audit_binding",
    }
    # Missing trail also blocks.
    shutil.move(str(target / "audit-trail"), str(target / "audit-trail-moved"))
    assert not service.case(READY_A).gate.allowed


def test_ambiguous_binding_without_explicit_group_is_rejected(tmp_path: Path) -> None:
    target, service = _workspace(tmp_path)
    case = service.case(READY_A)
    assert case is not None
    report = case.revision.audit_report or {}
    report_without_group = {key: value for key, value in report.items() if key != "audit_group"}
    with sqlite3.connect(target / "runs.db") as connection:
        connection.execute(
            "UPDATE revisions SET audit_report = ? WHERE run_id = ? AND number = 5",
            (json.dumps(report_without_group), READY_A),
        )
    refreshed = service.case(READY_A)
    assert refreshed is not None
    assert not refreshed.gate.allowed
    assert "audit_binding" in [check.code for check in refreshed.gate.failed]
    verification = verify_audit_binding(
        report_without_group,
        audit_root=target / "audit-trail",
        expected_audit_id=case.revision.audit_id,
        expected_snapshot_digest=case.snapshot_digest,
        expected_revision_number=5,
    )
    assert verification.ok is False
    assert verification.binding_ok is False


def test_rev7_like_diagnostic_result_failure_blocks_but_primary_alone_would_pass() -> None:
    # A diagnostic audit that did not complete blocks even though the primary audit is PASS.
    summary = _passing_state(
        diagnostic_audits_positive=False, diagnostic_findings_count=None
    )
    gate = evaluate_gate(summary)
    assert not gate.allowed
    assert "diagnostic_audits" in [check.code for check in gate.failed]
    # Both diagnostic entries exist but one contains an active finding.
    finding = _passing_state(diagnostic_findings_count=1)
    assert "diagnostic_findings" in [check.code for check in evaluate_gate(finding).failed]


def test_explicit_binding_has_all_required_fields(tmp_path: Path) -> None:
    _target, service = _workspace(tmp_path)
    case = service.case(READY_A)
    assert case is not None
    report = case.revision.audit_report
    assert isinstance(report, dict)
    group = report["audit_group"]
    assert group["audit_group_id"]
    assert group["primary_audit_entry_id"]
    assert len(group["diagnostic_audit_entry_ids"]) == 2
    assert group["snapshot_digest"] == case.snapshot_digest
    assert len(group["audits"]) == 3
    for item in group["audits"]:
        assert item["rules_version"]
        assert item["severity_rules_version"]
        assert item["results"]["audit_execution_status"]
        assert "findings_count" in item["results"]
