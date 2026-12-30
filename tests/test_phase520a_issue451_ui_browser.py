"""Phase 5.20A — Issue #451 (updated by Issue #454) browser check for the legacy-row UI.

Launches the real Workspace against a temporary isolated copy of the frozen Revision 7 fixture,
seeds one legacy (unsigned) approval and one legacy provisioning row, then verifies that the review
screen surfaces the remediation and lets the signed-in owner supersede both rows with fresh
session-bound records.  Issue #454 extends the browser flow to actually use the provisioning
confirmation form and verify the archived legacy row is shown in the provisioning history.  The
temporary copy is refreshed per test module; the real Workspace and the real Scenario B stores are
never touched.  No external system is called.
"""

from __future__ import annotations

import json
import os
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api", reason="NOT RUN: playwright is not installed")

from sowsprint.provisioning import ProvisioningLedger
from sowsprint.workspace.auth_context import ServerAuthContext
from sowsprint.workspace.browser import launch_chromium
from sowsprint.workspace.config import SYNTHETIC_MARKER, WorkspaceConfig
from sowsprint.workspace.decisions import WorkspaceDecisionLedger
from sowsprint.workspace.local_auth import create_local_accounts, load_local_accounts
from sowsprint.workspace.publication import evaluate_workspace_publication
from sowsprint.workspace.refresh import REAL_CONTOUR_MARKER
from sowsprint.workspace.roles import OWNER_DEMO_ROLES
from sowsprint.workspace.service import WorkspaceService
from sowsprint.workspace.synthetic import READY_C, build_workspace

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "uat_workspace_517" / "scenario_b_live"
ACCOUNTS = [{"username": "owner", "display_name": "Owner Account", "role": OWNER_DEMO_ROLES}]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _config(target: Path) -> WorkspaceConfig:
    return WorkspaceConfig(
        store_root=target,
        runs_db=target / "runs.db",
        clarifications_db=target / "clarifications.db",
        review_db=target / "review_workflow.db",
        provisioning_db=target / "provisioning.db",
        checkpoint_url=f"sqlite:///{target / 'checkpoints.db'}",
        audit_trail=target / "audit-trail",
        label="REAL SCENARIO B review contour",
        synthetic=False,
    )


def _start_server(target: Path, root: Path) -> dict:
    port = _free_port()
    log_path = target / "streamlit-issue451-ui.log"
    log = log_path.open("w", encoding="utf-8")
    process = subprocess.Popen(
        [
            sys.executable,
            str(ROOT / "scripts" / "phase516d_workspace_launch.py"),
            "--target",
            str(target),
            "--root",
            str(root),
            "--port",
            str(port),
        ],
        cwd=ROOT,
        env=os.environ.copy(),
        stdout=log,
        stderr=subprocess.STDOUT,
        text=True,
    )
    url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 120
    ready = False
    while time.monotonic() < deadline:
        if process.poll() is not None:
            break
        try:
            with urllib.request.urlopen(url, timeout=5) as response:
                if response.status == 200:
                    ready = True
                    break
        except Exception:
            time.sleep(1)
    if not ready:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
        log.flush()
        log.close()
        tail = log_path.read_text(encoding="utf-8", errors="replace")[-2000:]
        pytest.fail(f"Workspace did not become ready at {url}.\n{tail}")
    credentials = {
        entry["username"]: entry for entry in load_local_accounts(root / "local-auth-credentials.json")
    }
    return {"url": url, "credentials": credentials, "process": process, "log": log, "target": target}


def _stop_server(running: dict) -> None:
    process = running["process"]
    process.terminate()
    try:
        process.wait(timeout=20)
    except subprocess.TimeoutExpired:
        process.kill()
    running["log"].close()


@pytest.fixture(scope="module")
def legacy_running(tmp_path_factory: pytest.TempPathFactory) -> dict:
    root = tmp_path_factory.mktemp("phase520a-issue451-ui")
    target = root / "real"
    # Same real-like temporary contour the service tests use: synthetic specifications from the
    # frozen fixture, marked as a real contour (non-synthetic) for the browser run.  No live store
    # or frozen fixture is written.
    build_workspace(target, copy_live=False, live_root=FIXTURE)
    # The same title adjustment the service-level real-like helper uses so the approval gate is
    # eligible; no audit material is modified.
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
    marker = target / SYNTHETIC_MARKER
    if marker.exists():
        marker.unlink()
    (target / REAL_CONTOUR_MARKER).write_text(
        "Temporary Issue #451 browser-test real-like contour; not the real Workspace.\n",
        encoding="utf-8",
    )
    config = _config(target)
    case = WorkspaceService(config).case(READY_C)
    assert case is not None
    assert case.gate.allowed
    WorkspaceDecisionLedger(config.review_db).record(
        run_id=READY_C,
        revision_number=case.revision_number,
        snapshot_digest=case.snapshot_digest,
        decision="approve",
        actor_id="legacy-approver",
        actor_role="approver",
        status_label="Approved",
        status_reason="legacy raw approval (browser remediation fixture)",
        synthetic=False,
    )
    ProvisioningLedger(config.provisioning_db).confirm(
        run_id=READY_C,
        revision=case.snapshot_digest,
        reviewer="legacy-provisioner",
        destinations=["Jira"],
        actor_role="provisioning_authorizer",
    )
    create_local_accounts(
        root / "local-auth-credentials.json",
        root / "local-auth-users.json",
        ACCOUNTS,
    )
    running = _start_server(target, root)
    running["config"] = config
    try:
        yield running
    finally:
        _stop_server(running)


def _wait_text(page, text: str, timeout: int = 30000) -> None:
    page.wait_for_function(
        "(text) => document.body && document.body.innerText.includes(text)",
        arg=text,
        timeout=timeout,
    )


def _login(page, running: dict) -> None:
    page.goto(
        running["url"].rstrip("/") + f"/Run_Approval?run={READY_C}",
        wait_until="load",
        timeout=120000,
    )
    page.wait_for_timeout(4000)
    _wait_text(page, "Sign in to review")
    credentials = running["credentials"]["owner"]
    page.get_by_label("Username").fill(credentials["username"])
    page.get_by_label("Password").first.fill(credentials["password"])
    page.get_by_role("button", name="Sign in").click()
    page.wait_for_timeout(5000)
    _wait_text(page, "Signed in as")


def test_legacy_rows_surface_remediation_and_both_supersedes(legacy_running: dict) -> None:
    from playwright.sync_api import sync_playwright

    playwright = sync_playwright().start()
    instance = None
    try:
        try:
            instance = launch_chromium(playwright)
        except Exception as exc:  # pragma: no cover - host without a browser
            pytest.skip(f"NOT RUN: cannot launch Chromium ({exc})")
        context = instance.new_context(viewport={"width": 1440, "height": 1000})
        page = context.new_page()
        try:
            _login(page, legacy_running)
            _wait_text(page, "The recorded approval for this revision cannot authorise publication")
            _wait_text(page, "The recorded provisioning confirmation cannot authorise publication")
            body = page.inner_text("body")
            assert "Record a new session-bound approval to supersede it" in body
            assert "Record a new session-bound confirmation to supersede it" in body
            assert page.get_by_role("button", name="Approve this revision").count() == 1

            page.get_by_role("button", name="Approve this revision").click()
            _wait_text(page, "Approved by owner for Revision 5")
            page.wait_for_timeout(2500)
            body = page.inner_text("body")
            assert "The recorded approval for this revision cannot authorise publication" not in body
            # The legacy provisioning row still requires remediation; the screen offers the
            # separate session-bound confirmation form (the service-level test performs the
            # provisioning supersede itself).
            assert (
                "The recorded provisioning confirmation cannot authorise publication" in body
            )
            assert page.get_by_role("button", name="Confirm provisioning").count() == 1
            assert page.get_by_label(
                "Destinations (local recording only; nothing is sent)"
            ).count() == 1
            assert "Record a new session-bound confirmation to supersede it" in body

            # Issue #454: actually use the provisioning form in the browser (not only service
            # tests): choose a destination, tick the explicit confirmation, submit, and verify
            # the legacy row is archived and shown in the provisioning history.
            # The multiselect is a react-aria combobox; focus it, open the list, filter to Jira
            # and select it.  This exercises the real form submission path in the browser.
            field = page.get_by_label("Destinations (local recording only; nothing is sent)")
            field.click()
            page.keyboard.press("ArrowDown")
            page.wait_for_timeout(1000)
            field.fill("Jira")
            page.wait_for_timeout(1000)
            page.keyboard.press("Enter")
            page.wait_for_timeout(800)
            page.get_by_text(
                "I explicitly confirm provisioning for this exact revision and snapshot digest.",
                exact=True,
            ).click()
            page.get_by_role("button", name="Confirm provisioning").click()
            _wait_text(page, "Provisioning confirmed for this revision")
            page.wait_for_timeout(2500)
            body = page.inner_text("body")
            assert (
                "The recorded provisioning confirmation cannot authorise publication" not in body
            )
            assert "Provisioning confirmation history (1)" in body
            assert "Archived/superseded confirmation" in body
            assert "legacy-provisioner" in body
            assert page.get_by_role("button", name="Confirm provisioning").count() == 0
        finally:
            context.close()
    finally:
        if instance is not None:
            instance.close()
        playwright.stop()

    # The local temporary ledgers now show the browser-superseded session-bound approval and
    # provisioning confirmation; the legacy rows are preserved in history, not deleted.
    config = legacy_running["config"]
    auth = ServerAuthContext.from_accounts([("owner", OWNER_DEMO_ROLES)], source="browser-test")
    publication = evaluate_workspace_publication(
        config, run_id=READY_C, require_provisioning=True, auth_context=auth
    )
    # The test process uses its own process-random proof key (the browser server process has a
    # different one), so cross-process proof verification fails closed as expected.  The browser
    # UI itself confirmed the record through the server's ledger, and the authoritative row is
    # now the session-bound one below.
    assert publication.allowed is False
    service = WorkspaceService(config, auth_context=auth)
    case = service.case(READY_C)
    assert case is not None
    assert case.decision is not None and case.decision.auth_method == "session"
    assert case.decision.session_proof
    assert case.decision.supersedes_decision_id is not None
    confirmation = case.provisioning_confirmation
    assert confirmation is not None
    assert confirmation.auth_method == "session"
    assert confirmation.reviewer == "owner"
    assert confirmation.destinations == ("Jira",)
    assert confirmation.session_proof.startswith("sp1.")
    history = ProvisioningLedger(config.provisioning_db).history(READY_C)
    assert len(history) == 1
    assert history[0].reviewer == "legacy-provisioner"
    assert history[0].auth_method == ""
    assert history[0].session_proof == ""
    assert history[0].destinations == ("Jira",)
    assert len(service.provisioning_history(READY_C)) == 1
    assert len(service.decision_history(READY_C)) == 2
