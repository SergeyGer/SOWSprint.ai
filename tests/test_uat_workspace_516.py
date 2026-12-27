"""Independent regression checks for SOWSprint.ai PR 445 / a4edd08.

Place in tests/ beside test_phase516d_workspace_browser.py. Run from project root:
    python -m pytest -q tests/test_uat_workspace_516.py
Requires the Workspace dev/browser dependencies, PyMuPDF and python-docx.
Set UAT_CHROMIUM_EXECUTABLE to a working Chromium if required.
All data used for mutations are copies under tmp_path. No remote URL or real login.
The failing assertions describe the requested behaviour, without xfail.
"""
from __future__ import annotations

import importlib.util
import io
import os
import json
import shutil
import sqlite3
from pathlib import Path

import pytest

from sowsprint.review.clarification_workflow import ClarificationStore
from sowsprint.review.report import docx_bytes, pdf_bytes
from sowsprint.workspace.config import SYNTHETIC_MARKER, WorkspaceConfig
from sowsprint.workspace.export import review_export_content
from sowsprint.workspace.refresh import refresh_real_workspace
from sowsprint.workspace.service import WorkspaceService
from sowsprint.workspace.synthetic import READY_A, build_workspace

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tests" / "fixtures" / "uat_workspace_516" / "scenario_b_live"  # adapted: frozen a4edd08 snapshot (PR #445) for deterministic UAT
SCENARIO_RUN = "run-scenario-b-live-001"


def settings(folder):
    return WorkspaceConfig(
        store_root=folder,
        runs_db=folder / "runs.db",
        clarifications_db=folder / "clarifications.db",
        review_db=folder / "review_workflow.db",
        provisioning_db=folder / "provisioning.db",
        checkpoint_url=f"sqlite:///{folder / 'checkpoints.db'}",
        audit_trail=folder / "audit-trail",
        label="UAT local",
        synthetic=(folder / SYNTHETIC_MARKER).exists(),
    )


@pytest.fixture
def scenario(tmp_path):
    # Pin to the PR's frozen Scenario B. No writes to the repository's databases.
    src, dst = tmp_path / "input", tmp_path / "display"
    src.mkdir()
    for name in ("runs.db", "clarifications.db"):
        shutil.copy2(SOURCE / name, src / name)
    shutil.copytree(SOURCE / "audit-trail", src / "audit-trail")
    meta = refresh_real_workspace(dst, live_root=src)
    assert meta["latest_revision"] == 6, "Use the Scenario B snapshot from a4edd08"
    assert meta["latest_snapshot_digest"].startswith("81da638331ae")
    case = WorkspaceService(settings(dst)).case(SCENARIO_RUN)
    assert case is not None
    return src, dst, case


def test_rejected_revision_6_is_blocked(scenario):
    _, _, case = scenario
    assert len(case.open_clarifications) == 5
    assert not case.gate.allowed and not case.approvable and case.decision is None


@pytest.mark.parametrize("status,expected", [
    # Phase 5.17F P0 requirement change: `audited` is no longer approvable; only `accepted` is.
    # The prior Phase 5.16 result (audited expected True, 12/12 at PR #445/#447) is preserved in
    # docs/fin-509/phase5.17f-requirement-change.md; this check now pins the new product rule.
    ("audited", False), ("rejected", False), ("paused", False),
    ("unrecognised_state", False), ("", False),
])
def test_revision_status_must_permit_approval(tmp_path, status, expected):
    root = tmp_path / "synthetic"
    build_workspace(root, copy_live=False, live_root=SOURCE)
    cfg = settings(root)
    assert cfg.synthetic
    svc = WorkspaceService(cfg)
    number = svc.case(READY_A).revision_number
    with sqlite3.connect(cfg.runs_db) as db:
        db.execute("UPDATE revisions SET status=? WHERE run_id=? AND number=?",
                   (status, READY_A, number))
    case = svc.case(READY_A)
    assert case.approvable is expected, (status, case.business_status)


def test_primary_audit_is_bound_to_displayed_revision(scenario):
    _, dst, case = scenario
    primary = "0010-audit-14a898e3385500ea"
    entry = (case.audit_trail_entry or {}).get("entry_id")
    assert entry == primary, f"Expected primary {primary}, got {entry}"
    verdict = json.loads((dst / "audit-trail" / "audits" / entry /
                          "final-verdict.json").read_text(encoding="utf-8"))
    assert [f["description"] for f in case.revision.findings] == [
        f["description"] for f in verdict["findings"]
    ]


@pytest.mark.parametrize("fmt", ["pdf", "docx"])
def test_every_finding_is_complete_in_download(scenario, fmt):
    _, _, case = scenario
    export = review_export_content(case)
    if fmt == "pdf":
        import pymupdf
        with pymupdf.open(stream=pdf_bytes(export), filetype="pdf") as doc:
            text = " ".join(page.get_text() for page in doc)
    else:
        from docx import Document
        doc = Document(io.BytesIO(docx_bytes(export)))
        lines = [p.text for p in doc.paragraphs]
        lines.extend(c.text for t in doc.tables for r in t.rows for c in r.cells)
        text = " ".join(lines)
    joined = " ".join(text.split())
    missing = [i for i, f in enumerate(case.revision.findings, 1)
               if " ".join(f["description"].split()) not in joined]
    assert not missing, f"Incomplete findings in {fmt}: {missing}"


def test_refresh_preserves_saved_test_answer(scenario):
    src, dst, _ = scenario
    # Two exclusively temporary SQLite copies. Add a new, test-only question.
    qid = "clar-uat-refresh-only"
    with sqlite3.connect(src / "clarifications.db") as db:
        db.execute(
            "INSERT INTO clarification_requests "
            "(request_id,run_id,finding_key,category,location,question,why,status,"
            "created_at,source_revision,origin) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (qid, "run-uat-test", "test-only", "commercial", "X", "UAT?", "test",
             "open", "2026-12-20", 5, "synthetic"),
        )
    refresh_real_workspace(dst, live_root=src)
    store = ClarificationStore(dst / "clarifications.db")
    try:
        store.answer(qid, "UAT test reply", answered_by="test_owner")
    finally:
        store.close()
    refresh_real_workspace(dst, live_root=src)
    with sqlite3.connect(dst / "clarifications.db") as db:
        row = db.execute("SELECT status, answer, answered_by FROM clarification_requests "
                         "WHERE request_id=?", (qid,)).fetchone()
    assert row == ("answered", "UAT test reply", "test_owner"), row


def test_viewer_must_not_be_offered_save_answer(tmp_path, monkeypatch):
    # Use only the PR's test-launch helpers and a synthetic fixture on loopback.
    if chrome := os.environ.get("UAT_CHROMIUM_EXECUTABLE"):
        monkeypatch.setenv("SOWSPRINT_CHROMIUM_EXECUTABLE", chrome)
    spec = importlib.util.spec_from_file_location(
        "local_browser_helpers", Path(__file__).with_name("test_phase516d_workspace_browser.py"))
    h = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(h)
    target = tmp_path / "synthetic"
    build_workspace(target, copy_live=False, live_root=SOURCE)
    assert settings(target).synthetic
    h.create_local_accounts(tmp_path / "local-auth-credentials.json",
                            tmp_path / "local-auth-users.json", h.ACCOUNTS)
    server = h._start_server(target, tmp_path, "synthetic")
    try:
        assert server["url"].startswith("http://127.0.0.1:")
        with h.playwright_api.sync_playwright() as pw:
            browser = h.launch_chromium(pw)
            try:
                page = browser.new_page(viewport={"width": 1440, "height": 1000})
                h._login(page, server, "viewer")
                page.locator('a').filter(has_text="Clarifications").last.click()
                page.wait_for_function(
                    """() => {
                    const t = document.body.innerText.toLowerCase();
                    return t.includes('synthetic clause 1') || t.includes('permission')
                        || t.includes('not authorized') || t.includes('access denied')
                        || t.includes('not authorised') || t.includes('read-only role');
                    }""", timeout=12000
                )
                page.wait_for_timeout(500)
                assert not page.locator('[data-testid="stException"]').count()
                saves = page.get_by_role("button", name="Save answer").all()
                assert not any(btn.is_enabled() for btn in saves), "Viewer can save an answer"
            finally:
                browser.close()
    finally:
        h._stop_server(server)


def test_answer_keeps_revision_and_origin(tmp_path):
    root = tmp_path / "synthetic"
    build_workspace(root, copy_live=False, live_root=SOURCE)
    cfg = settings(root)
    assert cfg.synthetic
    with sqlite3.connect(cfg.clarifications_db) as db:
        sql = "SELECT request_id, source_revision, origin FROM clarification_requests"
        qid, rev, origin = db.execute(sql).fetchone()
    assert rev and origin
    store = ClarificationStore(cfg.clarifications_db)
    try:
        store.answer(qid, "Local UAT test only", answered_by="test_owner")
    finally:
        store.close()
    with sqlite3.connect(cfg.clarifications_db) as db:
        updated = db.execute(sql + " WHERE request_id=?", (qid,)).fetchone()
    assert updated == (qid, rev, origin), updated
