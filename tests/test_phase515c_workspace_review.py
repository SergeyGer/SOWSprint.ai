"""Phase 5.15C — Workspace review & approval service fixes.

These tests pin the server-side rules independently of the Streamlit layer:

1. authenticated identity only (no hard-coded reviewer, no fallback);
2. isolated Scenario B store configuration (never the Scenario A working stores);
3. one canonical user-facing revision number (row number = internal index + 1);
4. every approval-blocking condition;
5-7. explicit human decisions bound to run + snapshot digest and invalidated by a new revision;
8. provisioning is a separate explicit confirmation, never an approval side effect;
9. the backend-to-business status label mapping;
10. the final status reason never borrows the positive Candidate Acceptance sentence;
11. synthetic states are marked and isolated.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import sqlite3
from dataclasses import replace
from pathlib import Path

import pytest

from sowsprint.workspace.config import WorkspaceConfig, get_workspace_config
from sowsprint.workspace.decisions import (
    ApprovalBlockedError,
    ProvisioningConfirmationRequiredError,
    StaleDigestError,
    UnauthenticatedDecisionError,
    WorkspaceDecisionError,
)
from sowsprint.workspace.export import review_export_content
from sowsprint.workspace.revisions import (
    describe_mapping,
    internal_document_index,
    revision_label,
    user_facing_from_document_index,
    user_facing_revision,
    validate_revision_mapping,
)
from sowsprint.workspace.service import PROVISIONING_DESTINATIONS, WorkspaceService
from sowsprint.workspace.status import (
    APPROVED,
    AWAITING_CLARIFICATION,
    AWAITING_PROVISIONING_CONFIRMATION,
    BUSINESS_STATUS_LABELS,
    CHANGES_REQUESTED,
    CORRECTIONS_APPLIED,
    READY_FOR_APPROVAL,
    REVIEW_REQUIRED,
    BackendState,
    business_status,
    evaluate_gate,
)
from sowsprint.workspace.store import WorkspaceReader
from sowsprint.workspace.synthetic import (
    ALL_SYNTHETIC_RUNS,
    AUDIT_INCOMPLETE,
    CLARIFICATION,
    CORRECTIONS,
    READY_A,
    READY_B,
    READY_C,
    READY_D,
    SYNTHETIC_TITLE_PREFIX,
    SyntheticWorkspaceError,
    build_workspace,
    reset_synthetic_decisions,
    write_synthetic_audit_group,
)
from sowsprint.workspace.synthetic import (
    REVIEW_REQUIRED as REVIEW_REQUIRED_RUN,
)

ROOT = Path(__file__).resolve().parents[1]
REPO_DATA = ROOT / "data"


def _build(target: Path, *, copy_live: bool = False) -> Path:
    build_workspace(target, copy_live=copy_live, live_root=REPO_DATA / "scenario_b_live")
    return target


@pytest.fixture
def target(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    workspace = _build(tmp_path / "workspace")
    for name in (
        "SOWSPRINT_WORKSPACE_RUNS_DB",
        "SOWSPRINT_RUN_STORE_DB",
        "SOWSPRINT_WORKSPACE_CLARIFICATIONS_DB",
        "SOWSPRINT_WORKSPACE_REVIEW_DB",
        "SOWSPRINT_REVIEW_WORKFLOW_DB",
        "SOWSPRINT_WORKSPACE_PROVISIONING_DB",
        "SOWSPRINT_WORKSPACE_AUDIT_TRAIL",
        "SOWSPRINT_WORKSPACE_LABEL",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("SOWSPRINT_WORKSPACE_STORE_ROOT", str(workspace))
    return workspace


def _service(monkeypatch: pytest.MonkeyPatch, target: Path) -> WorkspaceService:
    monkeypatch.setenv("SOWSPRINT_WORKSPACE_STORE_ROOT", str(target))
    return WorkspaceService(get_workspace_config())


def _mutate_revision(
    target: Path,
    run_id: str,
    *,
    report: dict | None = None,
    status: str | None = None,
    document: dict | None = None,
    revision_number: int = 5,
) -> None:
    with sqlite3.connect(target / "runs.db") as connection:
        row = connection.execute(
            "SELECT audit_report, document FROM revisions WHERE run_id = ? AND number = ?",
            (run_id, revision_number),
        ).fetchone()
        assert row is not None
        audit = json.loads(row[0])
        doc = json.loads(row[1])
        audit.update(report or {})
        doc.update(document or {})
        connection.execute(
            "UPDATE revisions SET audit_report = ?, document = ?, status = COALESCE(?, status) "
            "WHERE run_id = ? AND number = ?",
            (json.dumps(audit), json.dumps(doc), status, run_id, revision_number),
        )


def _add_revision(
    target: Path,
    run_id: str,
    number: int,
    *,
    title: str,
    status: str = "accepted",
    audit_execution_status: str = "PASS",
    document_quality_status: str = "PASS",
    candidate_acceptance_status: str = "ACCEPTED",
    findings: list | None = None,
) -> str:
    title = title or f"{SYNTHETIC_TITLE_PREFIX}Revision {number}"
    digest = hashlib.sha256(f"test-new-revision|{run_id}|{number}".encode()).hexdigest()
    report = {
        "audit_execution_status": audit_execution_status,
        "document_quality_status": document_quality_status,
        "candidate_acceptance_status": candidate_acceptance_status,
        "candidate_acceptance": {
            "accepted": candidate_acceptance_status == "ACCEPTED",
            "candidate_acceptance_status": candidate_acceptance_status,
            "reason": "removed 1 specific defect(s); no new blockers",
        },
        "findings": findings or [],
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
        "summary": "SYNTHETIC TEST STATE — new revision fixture",
    }
    document = {"revision": number - 1, "title": title, "clauses": []}
    report["audit_group"] = write_synthetic_audit_group(
        target / "audit-trail",
        run_id=run_id,
        audit_id="audit-synthetic-new",
        digest=digest,
        revision_number=number,
        document=document,
        audit_execution_status=audit_execution_status,
        document_quality_status=document_quality_status,
        candidate_acceptance_status=candidate_acceptance_status,
        findings=findings or [],
    )
    with sqlite3.connect(target / "runs.db") as connection:
        connection.execute(
            "INSERT OR REPLACE INTO revisions (run_id, number, snapshot_hash, audit_passed, "
            "audit_report, plan_hash, mode, destinations, artifacts, document, parent_digest, "
            "parent_number, parent_audit_id, audit_id, status, reason, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                run_id,
                number,
                digest,
                0,
                json.dumps(report),
                "",
                "dry_run",
                "[]",
                "[]",
                json.dumps(document),
                "",
                0,
                "",
                "audit-synthetic-new",
                status,
                "SYNTHETIC TEST STATE — new revision",
                "2026-12-26T00:00:00+00:00",
            ),
        )
        connection.execute(
            "UPDATE runs SET current_version = ? WHERE run_id = ?", (number, run_id)
        )
    return digest


def _current_digest(service: WorkspaceService, run_id: str) -> str:
    case = service.case(run_id)
    assert case is not None
    return case.snapshot_digest


# --- 1. authenticated identity -------------------------------------------------------------
def test_approval_and_rejection_block_without_an_authenticated_identity(target, monkeypatch) -> None:
    service = _service(monkeypatch, target)
    case = service.case(READY_A)
    assert case is not None
    with pytest.raises(UnauthenticatedDecisionError):
        service.approve(
            run_id=READY_A,
            revision_number=5,
            snapshot_digest=case.snapshot_digest,
            actor_id="",
        actor_role="approver",
    )
    with pytest.raises(UnauthenticatedDecisionError):
        service.reject(
            run_id=READY_A,
            revision_number=5,
            snapshot_digest=case.snapshot_digest,
            actor_id="   ",
            reason="missing identity",
        actor_role="approver",
    )
    assert service.decision_history(READY_A) == ()


def test_the_signed_in_actor_is_the_recorded_reviewer(target, monkeypatch) -> None:
    service = _service(monkeypatch, target)
    case = service.case(READY_C)
    assert case is not None
    updated = service.approve(
        run_id=READY_C,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="workspace-reviewer",
        actor_role="approver",
    )
    assert updated.decision is not None
    assert updated.decision.actor_id == "workspace-reviewer"
    assert updated.decision.status_label == APPROVED
    assert "Approved by workspace-reviewer" in updated.status_reason
    assert "Maya Chen" not in updated.status_reason


def test_actor_is_required_by_the_service_signature_and_no_reviewer_literal_is_registered() -> None:
    signature = inspect.signature(WorkspaceService.approve)
    assert signature.parameters["actor_id"].default is inspect.Parameter.empty
    source_files = [
        ROOT / "demo" / "pages" / "5_Review_Approval.py",
        ROOT / "demo" / "pages" / "6_Run_Approval.py",
        ROOT / "demo" / "pages" / "7_Clarifications.py",
        ROOT / "demo" / "navigation.py",
        ROOT / "demo" / "workspace_auth.py",
    ]
    for path in source_files:
        text = path.read_text(encoding="utf-8")
        assert "Maya Chen" not in text, f"hard-coded reviewer found in {path}"
        assert 'reviewer="Maya Chen"' not in text
        assert 'value="Maya Chen"' not in text


# --- 2. isolation configuration --------------------------------------------------------------
def test_configuration_defaults_to_the_scenario_b_isolated_stores(monkeypatch) -> None:
    for name in ["SOWSPRINT_WORKSPACE_STORE_ROOT", "SOWSPRINT_WORKSPACE_RUNS_DB",
                      "SOWSPRINT_RUN_STORE_DB", "SOWSPRINT_WORKSPACE_REVIEW_DB",
                      "SOWSPRINT_REVIEW_WORKFLOW_DB", "SOWSPRINT_WORKSPACE_CLARIFICATIONS_DB",
                      "SOWSPRINT_WORKSPACE_PROVISIONING_DB"]:
        monkeypatch.delenv(name, raising=False)
    config = get_workspace_config()
    assert config.runs_db.as_posix().endswith("data/scenario_b_live/runs.db")
    assert config.clarifications_db.as_posix().endswith("data/scenario_b_live/clarifications.db")
    assert config.review_db.as_posix().endswith("data/scenario_b_live/review_workflow.db")
    assert config.provisioning_db.as_posix().endswith("data/scenario_b_live/provisioning.db")
    assert "data/runs.db" not in config.runs_db.as_posix()
    assert "data/clarifications.db" not in config.clarifications_db.as_posix()


def test_the_env_root_isolates_every_workspace_store_under_the_temporary_directory(tmp_path, monkeypatch) -> None:
    workspace = tmp_path / "ws"
    monkeypatch.setenv("SOWSPRINT_WORKSPACE_STORE_ROOT", str(workspace))
    for name in ("SOWSPRINT_WORKSPACE_RUNS_DB", "SOWSPRINT_RUN_STORE_DB",
                 "SOWSPRINT_WORKSPACE_CLARIFICATIONS_DB", "SOWSPRINT_WORKSPACE_REVIEW_DB",
                 "SOWSPRINT_REVIEW_WORKFLOW_DB", "SOWSPRINT_WORKSPACE_PROVISIONING_DB",
                 "SOWSPRINT_WORKSPACE_AUDIT_TRAIL"):
        monkeypatch.delenv(name, raising=False)
    config = get_workspace_config()
    assert config.is_isolated_copy
    for path in (config.runs_db, config.clarifications_db, config.review_db,
                 config.provisioning_db, config.audit_trail):
        assert path.resolve().is_relative_to(workspace.resolve())
    assert config.checkpoint_url.endswith(str(workspace / "checkpoints.db"))


def test_a_synthetic_decision_does_not_write_the_read_only_runs_or_clarification_stores(target, monkeypatch) -> None:
    before = {
        name: hashlib.sha256((target / name).read_bytes()).hexdigest()
        for name in ("runs.db", "clarifications.db")
    }
    service = _service(monkeypatch, target)
    case = service.case(READY_A)
    assert case is not None
    service.approve(
        run_id=READY_A,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="workspace-reviewer",
        actor_role="approver",
    )
    service.confirm_provisioning(
        run_id=READY_A,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="workspace-reviewer",
        destinations=["Jira"],
        confirmed=True,
        actor_role="provisioning_authorizer",
    )
    after = {
        name: hashlib.sha256((target / name).read_bytes()).hexdigest()
        for name in ("runs.db", "clarifications.db")
    }
    assert before == after
    assert (target / "review_workflow.db").exists()
    assert (target / "provisioning.db").exists()


def test_the_builder_copies_the_live_store_read_only(tmp_path) -> None:
    fake_live = _build(tmp_path / "fake-live")
    before = {
        name: (fake_live / name).read_bytes() for name in ("runs.db", "clarifications.db")
    }
    build_workspace(tmp_path / "copy", copy_live=True, live_root=fake_live)
    after = {name: (fake_live / name).read_bytes() for name in ("runs.db", "clarifications.db")}
    assert before == after
    with pytest.raises(SyntheticWorkspaceError):
        build_workspace(fake_live, copy_live=False, live_root=fake_live)


# --- 3. canonical revision numbering ---------------------------------------------------------
def test_one_canonical_revision_number_is_used_everywhere() -> None:
    assert user_facing_revision(4) == 4
    assert internal_document_index(4) == 3
    assert user_facing_from_document_index(3) == 4
    assert revision_label(4) == "Revision 4"
    assert describe_mapping(4) == "Revision 4 · internal document index 3 (0-based)"
    ok, _ = validate_revision_mapping({"revision": 3}, revision_row_number=4)
    assert ok
    mismatch, detail = validate_revision_mapping({"revision": 4}, revision_row_number=4)
    assert not mismatch and "does not match Revision 4" in detail
    with pytest.raises(ValueError):
        user_facing_revision(0)
    with pytest.raises(ValueError):
        user_facing_from_document_index(-1)


def test_the_case_label_and_approval_record_use_the_canonical_revision_number(target, monkeypatch) -> None:
    service = _service(monkeypatch, target)
    case = service.case(READY_C)
    assert case is not None
    assert case.revision_label == "Revision 5"
    assert case.revision.internal_document_index == 4
    updated = service.approve(
        run_id=READY_C,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="workspace-reviewer",
        actor_role="approver",
    )
    assert updated.decision is not None
    assert updated.decision.revision_number == 5
    assert "Revision 5" in updated.decision.status_reason


def test_the_review_export_uses_the_same_canonical_revision_label(target, monkeypatch) -> None:
    from sowsprint.review.report import docx_bytes, pdf_bytes

    service = _service(monkeypatch, target)
    case = service.case(READY_C)
    assert case is not None
    content = review_export_content(case)
    assert content.revision == revision_label(5) == "Revision 5"
    assert "Ready for approval" in content.status_line
    assert content.document == case.revision.title
    assert pdf_bytes(content).startswith(b"%PDF")
    assert docx_bytes(content).startswith(b"PK")


def test_a_document_index_mismatch_blocks_approval(target, monkeypatch) -> None:
    _mutate_revision(target, READY_C, document={"revision": 9})
    service = _service(monkeypatch, target)
    case = service.case(READY_C)
    assert case is not None
    assert case.gate.code == "revision_numbering"
    assert case.business_status == REVIEW_REQUIRED
    with pytest.raises(ApprovalBlockedError, match="Revision 5"):
        service.approve(
            run_id=READY_C,
            revision_number=5,
            snapshot_digest=case.snapshot_digest,
            actor_id="workspace-reviewer",
        actor_role="approver",
    )


def test_the_real_scenario_b_revision_4_uses_the_canonical_numbering(tmp_path) -> None:
    live = REPO_DATA / "scenario_b_live"
    if not (live / "runs.db").exists():
        pytest.skip("NOT RUN: Scenario B private store is not present")
    config = WorkspaceConfig(
        store_root=None,
        runs_db=live / "runs.db",
        clarifications_db=live / "clarifications.db",
        review_db=tmp_path / "unused-review.db",
        provisioning_db=tmp_path / "unused-provisioning.db",
        checkpoint_url=f"sqlite:///{tmp_path / 'unused-checkpoints.db'}",
        audit_trail=live / "audit-trail",
        label="",
        synthetic=False,
    )
    revision = WorkspaceReader(config).revision("run-scenario-b-live-001", 4)
    if revision is None:
        pytest.skip("NOT RUN: Scenario B Revision 4 is not present")
    assert revision.revision_label == "Revision 4"
    assert revision.internal_document_index == 3
    assert revision.numbering_consistent


# --- 4. approval blocking --------------------------------------------------------------------
def _assert_blocked(target, monkeypatch, run_id: str, expected_code: str) -> None:
    service = _service(monkeypatch, target)
    case = service.case(run_id)
    assert case is not None
    assert not case.gate.allowed
    assert expected_code in [check.code for check in case.gate.failed]
    assert not case.approvable
    with pytest.raises(ApprovalBlockedError):
        service.approve(
            run_id=run_id,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="workspace-reviewer",
        actor_role="approver",
    )
    assert service.decision_history(run_id) == ()


@pytest.mark.parametrize("status", ["FAIL", "ERROR", "INCOMPLETE"])
def test_audit_execution_not_pass_blocks_approval(target, monkeypatch, status: str) -> None:
    _mutate_revision(
        target,
        READY_C,
        report={"audit_execution_status": status, "document_quality_status": "PASS",
                "candidate_acceptance_status": "ACCEPTED", "findings": []},
    )
    _assert_blocked(target, monkeypatch, READY_C, "audit_execution")


def test_document_quality_fail_blocks_approval(target, monkeypatch) -> None:
    _mutate_revision(
        target,
        READY_C,
        report={"audit_execution_status": "PASS", "document_quality_status": "FAIL",
                "candidate_acceptance_status": "ACCEPTED", "findings": []},
    )
    _assert_blocked(target, monkeypatch, READY_C, "document_quality")


def test_candidate_rejected_blocks_approval(target, monkeypatch) -> None:
    _mutate_revision(
        target,
        READY_C,
        report={"audit_execution_status": "PASS", "document_quality_status": "PASS",
                "candidate_acceptance_status": "REJECTED", "findings": []},
        status="rejected",
    )
    _assert_blocked(target, monkeypatch, READY_C, "candidate_acceptance")


def test_open_clarification_requests_block_approval(target, monkeypatch) -> None:
    _assert_blocked(target, monkeypatch, CLARIFICATION, "open_clarifications")


def test_unresolved_findings_block_approval(target, monkeypatch) -> None:
    _mutate_revision(
        target,
        READY_C,
        report={"audit_execution_status": "PASS", "document_quality_status": "PASS",
                "candidate_acceptance_status": "ACCEPTED",
                "findings": [{"location": "1", "description": "synthetic finding", "severity": "medium"}]},
    )
    _assert_blocked(target, monkeypatch, READY_C, "unresolved_findings")


def test_a_rejected_revision_row_blocks_approval(target, monkeypatch) -> None:
    _mutate_revision(target, READY_C, status="rejected")
    _assert_blocked(target, monkeypatch, READY_C, "revision_status")


def test_ready_for_approval_requires_all_checks_and_candidate_acceptance(target, monkeypatch) -> None:
    service = _service(monkeypatch, target)
    case = service.case(READY_C)
    assert case is not None
    assert case.business_status == READY_FOR_APPROVAL
    assert case.gate.allowed
    assert case.approvable
    backend = BackendState(
        revision_number=5,
        snapshot_digest="d" * 64,
        revision_status="audited",
        audit_execution_status="PASS",
        document_quality_status="PASS",
        candidate_acceptance_status="NOT_EVALUATED",
        findings_count=0,
        blocking_findings_count=0,
        open_clarifications=0,
        revision_numbering_consistent=True,
    )
    assert not evaluate_gate(backend).allowed
    assert business_status(backend, human_decision=None) == REVIEW_REQUIRED


# --- 5-7. explicit decisions, digest binding, invalidation -----------------------------------
def test_reject_requires_a_reason_and_records_the_actor_reason_and_final_status(target, monkeypatch) -> None:
    service = _service(monkeypatch, target)
    case = service.case(READY_B)
    assert case is not None
    with pytest.raises(WorkspaceDecisionError, match="reason"):
        service.reject(
            run_id=READY_B,
            revision_number=5,
            snapshot_digest=case.snapshot_digest,
            actor_id="workspace-reviewer",
            reason="   ",
        actor_role="approver",
    )
    assert service.decision_history(READY_B) == ()
    updated = service.reject(
        run_id=READY_B,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="workspace-reviewer",
        reason="Align the synthetic payment clause.",
        actor_role="approver",
    )
    assert updated.business_status == CHANGES_REQUESTED
    assert updated.decision is not None
    assert updated.decision.actor_id == "workspace-reviewer"
    assert updated.decision.human_reason == "Align the synthetic payment clause."
    assert "Changes requested by workspace-reviewer" in updated.decision.status_reason
    assert "removed 1 specific defect(s); no new blockers" not in updated.decision.status_reason


def test_a_decision_with_another_or_changed_digest_cannot_be_recorded(target, monkeypatch) -> None:
    service = _service(monkeypatch, target)
    case = service.case(READY_C)
    assert case is not None
    other_digest = service.case(READY_D)
    assert other_digest is not None
    for digest in ("0" * 64, other_digest.snapshot_digest, case.snapshot_digest + "x"):
        with pytest.raises(StaleDigestError):
            service.approve(
                run_id=READY_C,
                revision_number=5,
                snapshot_digest=digest,
                actor_id="workspace-reviewer",
        actor_role="approver",
    )
    with pytest.raises(StaleDigestError):
        service.approve(
            run_id=READY_C,
            revision_number=4,
            snapshot_digest=case.snapshot_digest,
            actor_id="workspace-reviewer",
        actor_role="approver",
    )
    assert service.decision_history(READY_C) == ()


def test_a_new_revision_invalidates_the_earlier_approval_and_requires_a_new_decision(target, monkeypatch) -> None:
    service = _service(monkeypatch, target)
    case = service.case(READY_D)
    assert case is not None
    old_digest = case.snapshot_digest
    service.approve(
        run_id=READY_D,
        revision_number=5,
        snapshot_digest=old_digest,
        actor_id="workspace-reviewer",
        actor_role="approver",
    )
    new_digest = _add_revision(target, READY_D, 6, title=case.revision.title)
    refreshed = _service(monkeypatch, target)
    latest = refreshed.case(READY_D)
    assert latest is not None
    assert latest.revision_number == 6
    assert latest.snapshot_digest == new_digest
    assert latest.decision is None
    assert latest.business_status == READY_FOR_APPROVAL
    assert latest.stale_approvals and latest.stale_approvals[0].snapshot_digest == old_digest
    assert latest.approvable
    assert latest.provisioning_status != AWAITING_PROVISIONING_CONFIRMATION
    with pytest.raises(StaleDigestError):
        refreshed.approve(
            run_id=READY_D,
            revision_number=5,
            snapshot_digest=old_digest,
            actor_id="workspace-reviewer",
        actor_role="approver",
    )
    approved = refreshed.approve(
        run_id=READY_D,
        revision_number=6,
        snapshot_digest=new_digest,
        actor_id="workspace-reviewer",
        actor_role="approver",
    )
    assert approved.business_status == APPROVED
    assert approved.decision is not None
    assert approved.decision.revision_number == 6


def test_a_superseded_revision_cannot_be_approved_or_rejected(target, monkeypatch) -> None:
    service = _service(monkeypatch, target)
    case = service.case(READY_D)
    assert case is not None
    _add_revision(target, READY_D, 6, title=case.revision.title)
    old = service.case(READY_D, 5)
    assert old is not None and old.revision_number == 5
    assert old.latest is False
    with pytest.raises(StaleDigestError):
        service.approve(
            run_id=READY_D,
            revision_number=5,
            snapshot_digest=old.snapshot_digest,
            actor_id="workspace-reviewer",
        actor_role="approver",
    )
    with pytest.raises(StaleDigestError):
        service.reject(
            run_id=READY_D,
            revision_number=5,
            snapshot_digest=old.snapshot_digest,
            actor_id="workspace-reviewer",
            reason="superseded",
        actor_role="approver",
    )


# --- 8. provisioning separation --------------------------------------------------------------
def test_approval_alone_never_provisions_and_confirmation_is_explicit(target, monkeypatch) -> None:
    service = _service(monkeypatch, target)
    case = service.case(READY_A)
    assert case is not None
    approved = service.approve(
        run_id=READY_A,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="workspace-reviewer",
        actor_role="approver",
    )
    assert approved.business_status == APPROVED
    assert approved.provisioning_status == AWAITING_PROVISIONING_CONFIRMATION
    assert approved.provisioning_confirmation is None
    with pytest.raises(ProvisioningConfirmationRequiredError):
        service.confirm_provisioning(
            run_id=READY_A,
            revision_number=5,
            snapshot_digest=case.snapshot_digest,
            actor_id="workspace-reviewer",
            destinations=PROVISIONING_DESTINATIONS[:1],
            confirmed=False,
        actor_role="provisioning_authorizer",
    )
    assert service.case(READY_A).provisioning_confirmation is None
    with pytest.raises(UnauthenticatedDecisionError):
        service.confirm_provisioning(
            run_id=READY_A,
            revision_number=5,
            snapshot_digest=case.snapshot_digest,
            actor_id="",
            destinations=PROVISIONING_DESTINATIONS[:1],
            confirmed=True,
        actor_role="provisioning_authorizer",
    )
    with pytest.raises(WorkspaceDecisionError, match="destination"):
        service.confirm_provisioning(
            run_id=READY_A,
            revision_number=5,
            snapshot_digest=case.snapshot_digest,
            actor_id="workspace-reviewer",
            destinations=[],
            confirmed=True,
        actor_role="provisioning_authorizer",
    )
    confirmed = service.confirm_provisioning(
        run_id=READY_A,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="workspace-reviewer",
        destinations=["Jira", "Notion"],
        confirmed=True,
        actor_role="provisioning_authorizer",
    )
    assert confirmed.provisioning_status.startswith("Provisioning confirmed")
    assert confirmed.provisioning_confirmation is not None
    assert confirmed.provisioning_confirmation.reviewer == "workspace-reviewer"
    assert confirmed.provisioning_confirmation.destinations == ("Jira", "Notion")


def test_provisioning_confirmation_requires_approval_and_the_current_digest(target, monkeypatch) -> None:
    service = _service(monkeypatch, target)
    case = service.case(READY_B)
    assert case is not None
    with pytest.raises(WorkspaceDecisionError, match="approval"):
        service.confirm_provisioning(
            run_id=READY_B,
            revision_number=5,
            snapshot_digest=case.snapshot_digest,
            actor_id="workspace-reviewer",
            destinations=["Jira"],
            confirmed=True,
        actor_role="provisioning_authorizer",
    )
    with pytest.raises(StaleDigestError):
        service.confirm_provisioning(
            run_id=READY_B,
            revision_number=5,
            snapshot_digest="f" * 64,
            actor_id="workspace-reviewer",
            destinations=["Jira"],
            confirmed=True,
        actor_role="provisioning_authorizer",
    )


# --- 9. business status mapping --------------------------------------------------------------
def test_business_status_mapping_and_labels(target, monkeypatch) -> None:
    assert set(BUSINESS_STATUS_LABELS) == {
        CORRECTIONS_APPLIED,
        REVIEW_REQUIRED,
        AWAITING_CLARIFICATION,
        READY_FOR_APPROVAL,
        APPROVED,
        CHANGES_REQUESTED,
        AWAITING_PROVISIONING_CONFIRMATION,
    }
    service = _service(monkeypatch, target)
    assert service.case(CORRECTIONS).business_status == CORRECTIONS_APPLIED
    assert service.case(REVIEW_REQUIRED_RUN).business_status == REVIEW_REQUIRED
    assert service.case(AUDIT_INCOMPLETE).business_status == REVIEW_REQUIRED
    assert service.case(CLARIFICATION).business_status == AWAITING_CLARIFICATION
    assert service.case(READY_C).business_status == READY_FOR_APPROVAL
    ready = service.case(READY_C)
    assert ready is not None
    approved = service.approve(
        run_id=READY_C,
        revision_number=5,
        snapshot_digest=ready.snapshot_digest,
        actor_id="workspace-reviewer",
        actor_role="approver",
    )
    assert approved.business_status == APPROVED
    assert approved.provisioning_status == AWAITING_PROVISIONING_CONFIRMATION
    rejected_case = service.case(READY_B)
    assert rejected_case is not None
    rejected = service.reject(
        run_id=READY_B,
        revision_number=5,
        snapshot_digest=rejected_case.snapshot_digest,
        actor_id="workspace-reviewer",
        reason="synthetic reviewer request",
        actor_role="approver",
    )
    assert rejected.business_status == CHANGES_REQUESTED


def test_awaiting_clarification_takes_precedence_over_corrections_and_review() -> None:
    state = BackendState(
        revision_number=4,
        snapshot_digest="d" * 64,
        revision_status="rejected",
        audit_execution_status="PASS",
        document_quality_status="FAIL",
        candidate_acceptance_status="ACCEPTED",
        findings_count=3,
        blocking_findings_count=0,
        open_clarifications=2,
        revision_numbering_consistent=True,
    )
    assert business_status(state, human_decision=None) == AWAITING_CLARIFICATION
    without_clarifications = replace(state, open_clarifications=0)
    assert business_status(without_clarifications, human_decision=None) == CORRECTIONS_APPLIED
    rejected_candidate = replace(
        state, open_clarifications=0, candidate_acceptance_status="REJECTED"
    )
    assert business_status(rejected_candidate, human_decision=None) == REVIEW_REQUIRED


# --- 10. one reason source of truth ----------------------------------------------------------
def test_the_positive_candidate_acceptance_sentence_is_never_the_final_status_reason(target, monkeypatch) -> None:
    service = _service(monkeypatch, target)
    case = service.case(CORRECTIONS)
    assert case is not None
    assert case.revision.row_reason == "removed 1 specific defect(s); no new blockers"
    assert case.revision.revision_status == "rejected"
    assert "removed 1 specific defect(s); no new blockers" not in case.status_reason
    assert "Candidate Acceptance status is ACCEPTED" in case.status_reason
    assert "not human approval" in case.status_reason
    assert "document-quality FAIL" in case.status_reason
    assert "2 active finding(s)" in case.status_reason


def test_an_approval_reason_reflects_approval_not_the_pending_wording(target, monkeypatch) -> None:
    service = _service(monkeypatch, target)
    case = service.case(READY_C)
    assert case is not None
    assert "Awaiting human approval" in case.status_reason
    approved = service.approve(
        run_id=READY_C,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="workspace-reviewer",
        actor_role="approver",
    )
    assert approved.decision is not None
    assert "Awaiting human approval" not in approved.decision.status_reason
    assert "removed 1 specific defect(s); no new blockers" not in approved.decision.status_reason
    assert approved.decision.status_reason.startswith(
        "Approved by workspace-reviewer for Revision 5."
    )


def test_the_real_revision_4_positive_row_reason_is_not_used_as_the_final_reason(tmp_path) -> None:
    live = REPO_DATA / "scenario_b_live"
    if not (live / "runs.db").exists():
        pytest.skip("NOT RUN: Scenario B private store is not present")
    config = WorkspaceConfig(
        store_root=None,
        runs_db=live / "runs.db",
        clarifications_db=live / "clarifications.db",
        review_db=tmp_path / "review.db",
        provisioning_db=tmp_path / "provisioning.db",
        checkpoint_url=f"sqlite:///{tmp_path / 'checkpoints.db'}",
        audit_trail=live / "audit-trail",
        label="",
        synthetic=False,
    )
    revision = WorkspaceReader(config).revision("run-scenario-b-live-001", 4)
    if revision is None:
        pytest.skip("NOT RUN: Scenario B Revision 4 is not present")
    assert revision.revision_status == "rejected"
    assert revision.row_reason == "removed 1 specific defect(s); no new blockers"
    case = WorkspaceService(config).case("run-scenario-b-live-001", 4)
    assert case is not None
    assert case.decision is None
    # The live clarification state may move with the parallel Revision 5 work; the rejected
    # row and its positive row reason are historical and must not become the final reason.
    assert case.business_status in {AWAITING_CLARIFICATION, CORRECTIONS_APPLIED}
    assert "removed 1 specific defect(s); no new blockers" not in case.status_reason
    assert case.gate.allowed is False


# --- 11. synthetic states are marked and isolated --------------------------------------------
def test_synthetic_workspace_is_marked_labelled_and_leaves_the_copied_real_run_undecided(target, monkeypatch) -> None:
    assert (target / "SYNTHETIC_TEST_STATE").exists()
    config = get_workspace_config()
    assert config.synthetic is True
    assert config.label.startswith("SYNTHETIC TEST STATE")
    service = WorkspaceService(config)
    for run_id in ALL_SYNTHETIC_RUNS:
        case = service.case(run_id)
        assert case is not None
        assert case.synthetic
        assert case.revision.title.startswith(SYNTHETIC_TITLE_PREFIX)
        assert case.decision is None
        assert case.provisioning_confirmation is None
    assert service.case("run-scenario-b-live-001") is None  # no live copy in a synthetic-only build


def test_synthetic_decisions_are_marked_and_reset_only_removes_synthetic_rows(tmp_path, monkeypatch) -> None:
    workspace = build_workspace(tmp_path / "ws", copy_live=True, live_root=REPO_DATA / "scenario_b_live")
    monkeypatch.setenv("SOWSPRINT_WORKSPACE_STORE_ROOT", str(tmp_path / "ws"))
    service = WorkspaceService(get_workspace_config())
    case = service.case(READY_C)
    assert case is not None
    updated = service.approve(
        run_id=READY_C,
        revision_number=5,
        snapshot_digest=case.snapshot_digest,
        actor_id="workspace-reviewer",
        actor_role="approver",
    )
    assert updated.decision is not None and updated.decision.synthetic is True
    removed = reset_synthetic_decisions(tmp_path / "ws")
    assert removed["workspace_decisions"] == 1
    assert service.decision_history(READY_C) == ()
    with pytest.raises(SyntheticWorkspaceError):
        reset_synthetic_decisions(tmp_path / "not-a-workspace")
    assert workspace["label"] == "SYNTHETIC TEST STATE"
