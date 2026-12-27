"""Independent offline follow-up for SOWSprint.ai at 8071198 (PR 447).

Put this file under tests/ in a disposable checkout with the Workspace test dependencies.
Run python -m pytest -q tests/test_workspace_pr447_followup.py

The proposed acceptance policy requires revision status ACCEPTED plus every other check.
This supersedes the one historic 5.16 expectation that AUDITED could be approved.
Use the frozen Revision 7 data for export tests. For later commits, copy the frozen
scenario_b_live directory from 8071198 into tests/fixtures/uat_workspace_517/.
All mutations are confined to pytest temporary folders. Approval tests use synthetic
fixtures only. The publication function evaluates eligibility offline.
"""

from __future__ import annotations

import io
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pymupdf
import pytest
from docx import Document

from sowsprint.review.report import docx_bytes, pdf_bytes
from sowsprint.workspace.config import SYNTHETIC_MARKER, WorkspaceConfig
from sowsprint.workspace.decisions import ApprovalBlockedError
from sowsprint.workspace.export import review_export_content
from sowsprint.workspace.insights import consolidate_findings, load_audit_bundle
from sowsprint.workspace.publication import evaluate_workspace_publication
from sowsprint.workspace.refresh import refresh_real_workspace
from sowsprint.workspace.service import WorkspaceService
from sowsprint.workspace.synthetic import READY_A, build_workspace

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
REV6 = FIXTURES / "uat_workspace_516" / "scenario_b_live"
REV7 = FIXTURES / "uat_workspace_517" / "scenario_b_live"
if not REV7.exists():
    REV7 = ROOT / "data" / "scenario_b_live"
DIGEST = "873c1b5fcfd6432a95a6ef4344d8c94824518608c0d8b037ad7eda367eb3d94b"
RUN = "run-scenario-b-live-001"


def settings(root: Path) -> WorkspaceConfig:
    return WorkspaceConfig(
        store_root=root,
        runs_db=root / "runs.db",
        clarifications_db=root / "clarifications.db",
        review_db=root / "review_workflow.db",
        provisioning_db=root / "provisioning.db",
        checkpoint_url=f"sqlite:///{root / 'checkpoints.db'}",
        audit_trail=root / "audit-trail",
        label="Offline UAT 447",
        synthetic=(root / SYNTHETIC_MARKER).exists(),
    )


@pytest.fixture
def ready(tmp_path):
    root = tmp_path / "synthetic"
    build_workspace(root, copy_live=False, live_root=REV6)
    cfg = settings(root)
    assert cfg.synthetic and cfg.runs_db.resolve().is_relative_to(tmp_path.resolve())
    svc = WorkspaceService(cfg)
    case = svc.case(READY_A)
    assert case.approvable and case.decision is None
    return cfg, svc, case


def set_status(cfg, case, status):
    assert cfg.synthetic and case.run_id == READY_A
    with closing(sqlite3.connect(cfg.runs_db)) as db, db:
        changed = db.execute(
            "UPDATE revisions SET status=? WHERE run_id=? AND number=?",
            (status, READY_A, case.revision_number),
        )
        assert changed.rowcount == 1


def approve_synthetic(svc, shown):
    assert svc.config.synthetic and shown.run_id == READY_A
    return svc.approve(
        run_id=READY_A,
        revision_number=shown.revision_number,
        snapshot_digest=shown.snapshot_digest,
        actor_id="synthetic-uat",
        actor_role="approver",
    )


def test_accepted_positive_control(ready):
    cfg, svc, shown = ready
    set_status(cfg, shown, "accepted")
    result = approve_synthetic(svc, shown)
    assert result.is_approved and result.decision.synthetic


@pytest.mark.parametrize("status", ["paused", "rejected", "audited"])
def test_status_rechecked_when_approver_clicks(ready, status):
    cfg, svc, shown = ready
    set_status(cfg, shown, status)
    with pytest.raises(ApprovalBlockedError):
        approve_synthetic(svc, shown)
    assert not svc.case(READY_A).approvable
    assert not svc.decision_history(READY_A)


def test_audited_is_not_ready_for_approval(ready):
    cfg, svc, shown = ready
    set_status(cfg, shown, "audited")
    current = svc.case(READY_A)
    assert not current.approvable, current.business_status


@pytest.mark.parametrize("status", ["paused", "audited"])
def test_publication_rechecks_revision_status(ready, status):
    cfg, svc, shown = ready
    set_status(cfg, shown, "accepted")
    assert approve_synthetic(svc, shown).is_approved
    set_status(cfg, shown, status)
    result = evaluate_workspace_publication(cfg, run_id=READY_A, require_provisioning=False)
    assert result.synthetic and not result.allowed
    # Synthetic state already prevents publication. Check the revision gate separately.
    assert not result.gate_ok, "The revision status should also block the approval gate"


@pytest.fixture
def rev7(tmp_path):
    src, dst = tmp_path / "snapshot", tmp_path / "display"
    src.mkdir()
    for name in ("runs.db", "clarifications.db"):
        shutil.copyfile(REV7 / name, src / name)
    shutil.copytree(REV7 / "audit-trail", src / "audit-trail")
    refresh_real_workspace(dst, live_root=src)
    cfg = settings(dst)
    case = WorkspaceService(cfg).case(RUN)
    assert case.revision_number == 7 and case.snapshot_digest == DIGEST
    assert not case.approvable and not case.gate.allowed and case.decision is None
    bundle = load_audit_bundle(cfg, case)
    assert [
        (a.audit_entry_label[:4], a.audit_execution_status,
         a.document_quality_status, a.final_findings_count)
        for a in bundle.audits
    ] == [("0016", "PASS", "FAIL", 1), ("0018", "PASS", "PASS", 0), ("0020", "PASS", "FAIL", 2)]
    issues = consolidate_findings(bundle)
    assert {i.finding_id for i in issues} == {"CF-01", "CF-02"}
    return case, issues


def test_completed_audit_is_not_incomplete(rev7):
    case, _ = rev7
    messages = [case.status_reason, case.gate.reason, *(x.detail for x in case.gate.checks)]
    assert "diagnostic audit incomplete" not in " ".join(messages).lower()


def report_text(case, fmt):
    content = review_export_content(case)
    if fmt == "pdf":
        with pymupdf.open(stream=pdf_bytes(content), filetype="pdf") as doc:
            return " ".join(" ".join(page.get_text() for page in doc).split())
    doc = Document(io.BytesIO(docx_bytes(content)))
    parts = [p.text for p in doc.paragraphs]
    parts.extend(c.text for t in doc.tables for r in t.rows for c in r.cells)
    return " ".join(" ".join(parts).split())


@pytest.mark.parametrize("fmt", ["pdf", "docx"])
def test_report_describes_both_unique_issues(rev7, fmt):
    case, issues = rev7
    text = report_text(case, fmt)
    missing = [i.finding_id for i in issues if " ".join(i.title.split()) not in text]
    assert not missing, f"{fmt} omits full descriptions of {missing}"


@pytest.mark.parametrize("fmt", ["pdf", "docx"])
def test_report_distinguishes_execution_from_quality(rev7, fmt):
    case, _ = rev7
    text = report_text(case, fmt)
    assert "diagnostic audit incomplete" not in text.lower()
