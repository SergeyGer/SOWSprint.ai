"""Phase 5.17F — final Workspace UAT remediation checks.

Frozen Revision 7 (commit 8071198) is copied from ``tests/fixtures/uat_workspace_517`` into a
temporary Workspace; no working store is written and no real decision, approval, provisioning,
publication or external call is made.  Synthetic fixtures exercise the status and authorization
rules only.
"""

from __future__ import annotations

import io
import json
import shutil
import sqlite3
from pathlib import Path

import pymupdf
import pytest
from docx import Document

from sowsprint.review.report import docx_bytes, pdf_bytes
from sowsprint.workspace.audit_binding import (
    AuditBindingVerification,
    AuditResult,
    audit_result_detail,
    diagnostic_execution_detail,
    diagnostic_quality_detail,
)
from sowsprint.workspace.auth_context import (
    ServerAuthContext,
    TrustedAuthContextError,
    TrustedRoleClaimError,
)
from sowsprint.workspace.auth_session import WorkspaceSessionStore
from sowsprint.workspace.config import SYNTHETIC_MARKER, WorkspaceConfig
from sowsprint.workspace.decisions import (
    ApprovalBlockedError,
    UnauthenticatedDecisionError,
    WorkspaceDecisionLedger,
)
from sowsprint.workspace.export import review_export_content
from sowsprint.workspace.insights import consolidate_findings, load_audit_bundle
from sowsprint.workspace.publication import PublicationCode, evaluate_workspace_publication
from sowsprint.workspace.refresh import refresh_real_workspace
from sowsprint.workspace.roles import (
    OWNER_DEMO_ROLES,
    WorkspacePermissionError,
)
from sowsprint.workspace.service import WorkspaceService
from sowsprint.workspace.status import (
    READY_FOR_APPROVAL,
    BackendState,
    evaluate_gate,
)
from sowsprint.workspace.synthetic import READY_A, READY_C, build_workspace

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "uat_workspace_517" / "scenario_b_live"
RUN = "run-scenario-b-live-001"
DIGEST = "873c1b5fcfd6432a95a6ef4344d8c94824518608c0d8b037ad7eda367eb3d94b"
OWNER_ROLES = OWNER_DEMO_ROLES


def settings(folder: Path, *, synthetic: bool = False, label: str = "TEST") -> WorkspaceConfig:
    return WorkspaceConfig(
        store_root=folder,
        runs_db=folder / "runs.db",
        clarifications_db=folder / "clarifications.db",
        review_db=folder / "review_workflow.db",
        provisioning_db=folder / "provisioning.db",
        checkpoint_url=f"sqlite:///{folder / 'checkpoints.db'}",
        audit_trail=folder / "audit-trail",
        label=label,
        synthetic=synthetic,
    )


def _rev7(tmp_path: Path) -> tuple[WorkspaceConfig, WorkspaceService, object, object, tuple]:
    source = tmp_path / "rev7-source"
    target = tmp_path / "rev7-display"
    source.mkdir()
    for name in ("runs.db", "clarifications.db"):
        shutil.copy2(FIXTURE / name, source / name)
    shutil.copytree(FIXTURE / "audit-trail", source / "audit-trail")
    refresh_real_workspace(target, live_root=source)
    config = settings(target, label="Offline 5.17F")
    service = WorkspaceService(config)
    case = service.case(RUN)
    assert case is not None
    assert case.revision_number == 7 and case.snapshot_digest == DIGEST
    bundle = load_audit_bundle(config, case)
    issues = consolidate_findings(bundle)
    return config, service, case, bundle, issues


def _synthetic(tmp_path: Path, *, auth: ServerAuthContext | None = None) -> tuple[Path, WorkspaceService, WorkspaceConfig]:
    target = tmp_path / "synthetic"
    build_workspace(target, copy_live=False, live_root=FIXTURE)
    config = settings(target, synthetic=True, label="SYNTHETIC TEST STATE — 5.17F")
    return target, WorkspaceService(config, auth_context=auth), config


def _set_status(config: WorkspaceConfig, run_id: str, status: str, *, revision: int = 5) -> None:
    with sqlite3.connect(config.runs_db) as db:
        changed = db.execute(
            "UPDATE revisions SET status=? WHERE run_id=? AND number=?",
            (status, run_id, revision),
        )
        assert changed.rowcount == 1


def _report_text(case, fmt: str) -> str:
    content = review_export_content(case)
    if fmt == "pdf":
        with pymupdf.open(stream=pdf_bytes(content), filetype="pdf") as document:
            return " ".join(" ".join(page.get_text() for page in document).split())
    word = Document(io.BytesIO(docx_bytes(content)))
    parts = [paragraph.text for paragraph in word.paragraphs]
    parts.extend(cell.text for table in word.tables for row in table.rows for cell in row.cells)
    return " ".join(" ".join(parts).split())


def _audit_result(
    *,
    role: str = "diagnostic",
    execution: str = "PASS",
    quality: str = "PASS",
    acceptance: str = "ACCEPTED",
    findings: int = 0,
) -> AuditResult:
    return AuditResult(
        role=role,
        audit_entry_id="0099-audit-test",
        audit_id="audit-test",
        snapshot_digest="d" * 64,
        rules_version="r",
        severity_rules_version="s",
        audit_execution_status=execution,
        document_quality_status=quality,
        candidate_acceptance_status=acceptance,
        findings_count=findings,
        blocking_findings_count=0,
    )


# --- P0: only ACCEPTED may be approved -------------------------------------------------------
def test_audited_is_blocked_at_display_and_decision_save_with_positive_control(tmp_path: Path) -> None:
    _target, service, config = _synthetic(tmp_path)
    case = service.case(READY_A)
    assert case is not None and case.approvable
    _set_status(config, READY_A, "audited")
    audited = service.case(READY_A)
    assert audited is not None and not audited.approvable
    assert audited.business_status != READY_FOR_APPROVAL
    assert "revision_status" in [check.code for check in audited.gate.failed]
    with pytest.raises(ApprovalBlockedError):
        service.approve(
            run_id=READY_A,
            revision_number=audited.revision_number,
            snapshot_digest=audited.snapshot_digest,
            actor_id="synthetic-uat",
            actor_role="approver",
        )
    assert service.decision_history(READY_A) == ()
    _set_status(config, READY_A, "accepted")
    accepted = service.case(READY_A)
    assert accepted is not None and accepted.approvable
    approved = service.approve(
        run_id=READY_A,
        revision_number=accepted.revision_number,
        snapshot_digest=accepted.snapshot_digest,
        actor_id="synthetic-uat",
        actor_role="approver",
    )
    assert approved.is_approved


@pytest.mark.parametrize("status", ["audited", "paused", "rejected"])
def test_publication_rechecks_accepted_only_after_approval(tmp_path: Path, status: str) -> None:
    _target, service, config = _synthetic(tmp_path)
    case = service.case(READY_A)
    assert case is not None
    service.approve(
        run_id=READY_A,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        actor_id="synthetic-uat",
        actor_role="approver",
    )
    _set_status(config, READY_A, status)
    decision = evaluate_workspace_publication(
        config, run_id=READY_A, require_provisioning=False
    )
    assert decision.synthetic and not decision.allowed
    assert not decision.gate_ok


def test_requirement_change_document_preserves_prior_uat_results() -> None:
    text = (ROOT / "docs" / "fin-509" / "phase5.17f-requirement-change.md").read_text(
        encoding="utf-8"
    )
    for token in ("audited", "accepted", "12/12", "3/12", "5.16", "5.17"):
        assert token in text, token


# --- P1: diagnostic execution vs quality ----------------------------------------------------
def test_rev7_diagnostic_0020_is_completed_quality_fail_not_incomplete(tmp_path: Path) -> None:
    _config, _service, case, bundle, _issues = _rev7(tmp_path)
    assert [
        (
            view.audit_entry_label[:4],
            view.audit_execution_status,
            view.document_quality_status,
            view.final_findings_count,
        )
        for view in bundle.audits
    ] == [("0016", "PASS", "FAIL", 1), ("0018", "PASS", "PASS", 0), ("0020", "PASS", "FAIL", 2)]
    assert "diagnostic audit incomplete" not in case.status_reason.lower()
    assert "Audit completed. Document quality FAIL. 2 findings." in case.status_reason
    assert "Audit execution: PASS" in _report_text(case, "docx")
    assert case.audit_binding is not None
    assert case.audit_binding.diagnostics_executed is True
    assert case.audit_binding.diagnostics_positive is False
    assert case.audit_binding.diagnostics_complete is True
    failed = {check.code: check for check in case.gate.failed}
    assert "diagnostic_audits" in failed
    assert "diagnostic_audit_execution" not in failed
    assert "Audit completed. Document quality FAIL. 2 findings." in failed["diagnostic_audits"].detail
    executed = next(c for c in case.gate.checks if c.code == "diagnostic_audit_execution")
    assert executed.ok and "0018" in executed.detail and "0020" in executed.detail


@pytest.mark.parametrize("execution", ["FAIL", "ERROR", "INCOMPLETE"])
def test_diagnostic_execution_error_or_incomplete_blocks(execution: str) -> None:
    result = _audit_result(execution=execution)
    assert not result.executed and not result.positive and not result.complete
    detail = audit_result_detail(result)
    assert f"Audit execution {execution}" in detail
    assert "did not complete" in detail
    binding = AuditBindingVerification(
        ok=False, binding_ok=True, trail_ok=True, detail="", diagnostics=(result,)
    )
    assert binding.diagnostics_executed is False
    assert binding.diagnostics_positive is False
    assert "did not complete" in diagnostic_execution_detail(binding)
    assert "Audit completed" not in diagnostic_execution_detail(binding)
    gate = evaluate_gate(
        BackendState(
            revision_number=1,
            snapshot_digest="d" * 64,
            revision_status="accepted",
            audit_execution_status="PASS",
            document_quality_status="PASS",
            candidate_acceptance_status="ACCEPTED",
            findings_count=0,
            blocking_findings_count=0,
            open_clarifications=0,
            revision_numbering_consistent=True,
            latest=True,
            audit_binding_ok=True,
            diagnostic_audits_executed=False,
            diagnostic_audits_positive=False,
            audit_trail_ok=True,
        )
    )
    assert not gate.allowed
    assert {"diagnostic_audit_execution", "diagnostic_audits"} <= {
        check.code for check in gate.failed
    }


@pytest.mark.parametrize(
    "quality,acceptance",
    [
        ("FAIL", "ACCEPTED"),
        ("ERROR", "ACCEPTED"),
        ("INCOMPLETE", "ACCEPTED"),
        ("PASS", "REJECTED"),
        ("PASS", "NOT_EVALUATED"),
        ("PASS", "ERROR"),
    ],
)
def test_negative_quality_or_missing_mandatory_result_blocks(
    quality: str, acceptance: str
) -> None:
    result = _audit_result(quality=quality, acceptance=acceptance, findings=1)
    assert result.executed is True  # execution completed; result is still not positive
    assert result.positive is False
    detail = audit_result_detail(result)
    assert "Audit completed" in detail
    binding = AuditBindingVerification(
        ok=False, binding_ok=True, trail_ok=True, detail="", diagnostics=(result,)
    )
    assert binding.diagnostics_executed is True
    assert binding.diagnostics_positive is False
    assert "Audit completed" in diagnostic_quality_detail(binding)
    assert diagnostic_quality_detail(binding)


def test_missing_diagnostic_audit_blocks_with_specific_reason() -> None:
    binding = AuditBindingVerification(
        ok=False, binding_ok=False, trail_ok=False, detail="", diagnostics=()
    )
    assert binding.diagnostics_executed is False
    assert binding.diagnostics_positive is False
    assert "no diagnostic audit results" in diagnostic_execution_detail(binding)
    assert "no diagnostic audit results" in diagnostic_quality_detail(binding)


# --- P1: consolidated findings completeness -------------------------------------------------
def test_rev7_has_two_unique_findings_with_sources_and_primary_separate(tmp_path: Path) -> None:
    _config, _service, case, _bundle, issues = _rev7(tmp_path)
    assert len(issues) == 2
    by_id = {issue.finding_id: issue for issue in issues}
    assert set(by_id) == {"CF-01", "CF-02"}
    cf1 = by_id["CF-01"]
    assert {member.audit_ordinal for member in cf1.members} == {1, 3}
    assert cf1.sources == ("Primary", "Diagnostic 2")
    assert by_id["CF-02"].sources == ("Diagnostic 2",)
    assert by_id["CF-02"].members[0].audit_ordinal == 3
    assert len(case.revision.findings or []) == 1  # primary audit remains separately readable
    content = review_export_content(case)
    assert len(content.rows) == 1
    assert len(content.consolidated_rows) == 2
    assert content.outstanding == 2
    assert len(content.audits) == 3
    assert content.approval_label == "BLOCKED"


@pytest.mark.parametrize("fmt", ["pdf", "docx"])
def test_report_has_both_unique_findings_sources_clauses_remediation_and_no_double_count(
    tmp_path: Path, fmt: str
) -> None:
    _config, _service, case, _bundle, issues = _rev7(tmp_path)
    text = _report_text(case, fmt)
    assert "diagnostic audit incomplete" not in text.lower()
    assert "Outstanding findings: 2 (unique consolidated findings; not double-counted)" in text
    assert "Consolidated findings — unique across the primary and diagnostic audits" in text
    assert "Findings — primary audit" in text
    assert "Audit results — primary and diagnostic audits are separate" in text
    assert "Revision approval: BLOCKED" in text
    assert "Audit execution: PASS" in text and "Document quality: FAIL" in text
    assert "Findings: 2" in text
    assert "SOWB-9" in text  # CF-02 clause/location and description
    expected_sources = {"0016-audit-0f797511301e994b", "0020-audit-0f797511301e994b"}
    assert all(source in text for source in expected_sources)
    for issue in issues:
        assert " ".join(issue.title.split()) in text
        assert text.count(f"{issue.finding_id} —") == 1, f"{fmt} double-counts {issue.finding_id}"
        for member in issue.members:
            assert " ".join(member.finding.description.split()) in text
            assert " ".join(member.finding.location.split()) in text
            if member.finding.remediation:
                assert " ".join(member.finding.remediation.split()) in text
    # CF-01 is reported by primary 0016 and diagnostic 0020; CF-02 only by diagnostic 0020.
    assert "CF-01" in text and "CF-02" in text
    assert "Primary audit — entry 0016-audit-0f797511301e994b" in text
    assert "Diagnostic audit 2 — entry 0020-audit-0f797511301e994b" in text


# --- P1: trusted server-side authorization context -----------------------------------------
def _auth() -> ServerAuthContext:
    return ServerAuthContext.from_accounts(
        [
            ("viewer", "viewer"),
            ("approver", "approver"),
            ("provisioner", "provisioning_authorizer"),
            ("owner", OWNER_ROLES),
        ]
    )


def test_forged_approver_claim_with_viewer_identity_is_rejected(tmp_path: Path) -> None:
    _target, service, config = _synthetic(tmp_path, auth=_auth())
    case = service.case(READY_A)
    assert case is not None
    with pytest.raises(TrustedRoleClaimError):
        service.approve(
            run_id=READY_A,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="viewer",
            actor_role="approver",
        )
    with pytest.raises(WorkspacePermissionError):
        service.approve(
            run_id=READY_A,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="viewer",
            actor_role="viewer",
        )
    assert service.decision_history(READY_A) == ()
    assert not evaluate_workspace_publication(
        config, run_id=READY_A, require_provisioning=False
    ).allowed


def test_provisioning_authorizer_claim_mismatch_is_rejected(tmp_path: Path) -> None:
    _target, service, _config = _synthetic(tmp_path, auth=_auth())
    case = service.case(READY_A)
    assert case is not None
    approved = service.approve(
        run_id=READY_A,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        actor_id="approver",
        actor_role="approver",
    )
    assert approved.is_approved
    with pytest.raises(TrustedRoleClaimError):
        service.confirm_provisioning(
            run_id=READY_A,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="approver",
            actor_role="provisioning_authorizer",
            destinations=["Jira"],
            confirmed=True,
        )
    assert service.case(READY_A).provisioning_confirmation is None
    confirmed = service.confirm_provisioning(
        run_id=READY_A,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        actor_id="provisioner",
        actor_role="provisioning_authorizer",
        destinations=["Jira"],
        confirmed=True,
    )
    assert confirmed.provisioning_confirmation is not None


def test_unauthenticated_and_unknown_identity_are_rejected(tmp_path: Path) -> None:
    _target, service, _config = _synthetic(tmp_path, auth=_auth())
    case = service.case(READY_A)
    assert case is not None
    with pytest.raises(UnauthenticatedDecisionError):
        service.approve(
            run_id=READY_A,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id=" ",
            actor_role="approver",
        )
    with pytest.raises(UnauthenticatedDecisionError):
        service.approve(
            run_id=READY_A,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="unknown-identity",
            actor_role="approver",
        )
    assert service.decision_history(READY_A) == ()


def test_real_contour_requires_trusted_context_and_publication_rebinds_identity(
    tmp_path: Path,
) -> None:
    target = tmp_path / "real-like"
    build_workspace(target, copy_live=False, live_root=FIXTURE)
    # Make the case non-synthetic without touching the real Scenario B store: retitle the run and
    # its revision and remove the synthetic marker in this temporary copy.
    with sqlite3.connect(target / "runs.db") as db:
        db.execute("UPDATE runs SET title=? WHERE run_id=?", ("Scenario B test review", READY_C))
        row = db.execute(
            "SELECT document FROM revisions WHERE run_id=? AND number=5", (READY_C,)
        ).fetchone()
        document = json.loads(row[0])
        document["title"] = "Scenario B test review"
        db.execute(
            "UPDATE revisions SET document=? WHERE run_id=? AND number=5",
            (json.dumps(document), READY_C),
        )
    (target / SYNTHETIC_MARKER).unlink()
    config = settings(target, synthetic=False)
    unauthenticated = WorkspaceService(config)
    case = unauthenticated.case(READY_C)
    assert case is not None and case.gate.allowed and not case.synthetic
    with pytest.raises(TrustedAuthContextError):
        unauthenticated.approve(
            run_id=READY_C,
            revision_number=case.revision_number,
            snapshot_digest=case.snapshot_digest,
            actor_id="approver",
            actor_role="approver",
        )
    assert unauthenticated.decision_history(READY_C) == ()

    auth = _auth()
    sessions = WorkspaceSessionStore()
    service = WorkspaceService(config, auth_context=auth, session_store=sessions)
    approved = service.approve(
        run_id=READY_C,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        actor_id="approver",
        session_token=sessions.issue("approver", auth).token,
    )
    assert approved.is_approved and approved.decision is not None
    assert approved.decision.actor_role == "approver"
    assert approved.decision.synthetic is False
    without_context = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=False
    )
    assert not without_context.allowed
    assert without_context.code == PublicationCode.TRUSTED_IDENTITY_REQUIRED.value
    with_context = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=False, auth_context=auth
    )
    assert with_context.allowed and with_context.gate_ok
    assert with_context.code == PublicationCode.ALLOWED.value

    # A forged ledger row (Viewer identity carrying an approver claim) cannot authorise publication
    # even though the recorded role string says approver.
    forged_target = tmp_path / "forged"
    shutil.copytree(target, forged_target)
    forged_config = settings(forged_target, synthetic=False)
    forged_config = WorkspaceConfig(
        store_root=forged_config.store_root,
        runs_db=forged_config.runs_db,
        clarifications_db=forged_config.clarifications_db,
        review_db=forged_target / "forged-review.db",
        provisioning_db=forged_target / "forged-provisioning.db",
        checkpoint_url=forged_config.checkpoint_url,
        audit_trail=forged_config.audit_trail,
        label=forged_config.label,
        synthetic=False,
    )
    forged_case = WorkspaceService(forged_config).case(READY_C)
    assert forged_case is not None
    WorkspaceDecisionLedger(forged_config.review_db).record(
        run_id=READY_C,
        revision_number=forged_case.revision_number,
        snapshot_digest=forged_case.snapshot_digest,
        decision="approve",
        actor_id="viewer",
        actor_role="approver",
        status_label="Approved",
        status_reason="forged ledger test",
        synthetic=False,
    )
    forged = evaluate_workspace_publication(
        forged_config, run_id=READY_C, require_provisioning=False, auth_context=auth
    )
    assert not forged.allowed
    assert forged.code == PublicationCode.TRUSTED_ROLE_CLAIM_MISMATCH.value
