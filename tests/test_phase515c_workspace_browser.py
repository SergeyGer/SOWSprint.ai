"""Phase 5.15C — real browser tests for the running Workspace review & approval flow.

A module-scoped fixture builds an isolated synthetic Workspace, starts the real Streamlit app through
``scripts/phase515c_workspace_launch.py`` on a free localhost port, and signs in through the existing
``SOWSPRINT_AUTH_*`` login form with the generated local-only synthetic account.  Nothing in the real
Scenario B or Scenario A stores is touched.

A skip is NOT RUN, not PASS.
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

playwright_api = pytest.importorskip(
    "playwright.sync_api", reason="NOT RUN: playwright is not installed"
)

from sowsprint.workspace.browser import launch_chromium  # noqa: E402
from sowsprint.workspace.config import WorkspaceConfig  # noqa: E402
from sowsprint.workspace.local_auth import (  # noqa: E402
    create_local_account,
    load_local_account,
)
from sowsprint.workspace.service import WorkspaceService  # noqa: E402
from sowsprint.workspace.synthetic import (  # noqa: E402
    AUDIT_INCOMPLETE,
    CLARIFICATION,
    CORRECTIONS,
    READY_A,
    READY_B,
    READY_D,
    build_workspace,
    reset_synthetic_decisions,
    synthetic_run_title,
    write_synthetic_audit_group,
)
from sowsprint.workspace.synthetic import (  # noqa: E402
    REVIEW_REQUIRED as REVIEW_REQUIRED_RUN,
)

ROOT = Path(__file__).resolve().parents[1]
SYNTHETIC_LABEL = "SYNTHETIC TEST STATE — browser-test isolated workspace"
READY_PHRASE = "Ready for approval"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _service(target: Path) -> WorkspaceService:
    return WorkspaceService(
        WorkspaceConfig(
            store_root=target,
            runs_db=target / "runs.db",
            clarifications_db=target / "clarifications.db",
            review_db=target / "review_workflow.db",
            provisioning_db=target / "provisioning.db",
            checkpoint_url=f"sqlite:///{target / 'checkpoints.db'}",
            audit_trail=target / "audit-trail",
            label=SYNTHETIC_LABEL,
            synthetic=True,
        )
    )


@pytest.fixture(scope="module")
def running_workspace(tmp_path_factory: pytest.TempPathFactory) -> dict:
    target = tmp_path_factory.mktemp("phase515c-browser") / "workspace"
    build_workspace(target, copy_live=False)
    create_local_account(
        target / "local-auth-credentials.json",
        target / "local-auth-users.json",
        role="approver,provisioning_authorizer",
    )
    port = _free_port()
    log_path = target / "streamlit-test.log"
    log = log_path.open("w", encoding="utf-8")
    process = subprocess.Popen(
        [
            sys.executable,
            str(ROOT / "scripts" / "phase515c_workspace_launch.py"),
            "--target",
            str(target),
            "--port",
            str(port),
            "--label",
            SYNTHETIC_LABEL,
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
    credentials = load_local_account(target / "local-auth-credentials.json")
    try:
        yield {"target": target, "url": url, "credentials": credentials, "port": port}
    finally:
        process.terminate()
        try:
            process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            process.kill()
        log.close()


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright

    playwright = sync_playwright().start()
    try:
        try:
            instance = launch_chromium(playwright)
        except Exception as exc:  # pragma: no cover - host without a browser
            pytest.skip(f"NOT RUN: cannot launch Chromium ({exc})")
        yield instance
        instance.close()
    finally:
        playwright.stop()


@pytest.fixture
def page(browser, running_workspace):
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    yield page
    page.close()


@pytest.fixture(autouse=True)
def _clean_synthetic_decisions(running_workspace):
    reset_synthetic_decisions(running_workspace["target"])


def _wait_text(page, text: str, timeout: int = 30000) -> None:
    page.wait_for_function(
        "(text) => document.body && document.body.innerText.includes(text)",
        arg=text,
        timeout=timeout,
    )


def _login(page, running_workspace) -> None:
    credentials = running_workspace["credentials"]
    page.goto(
        running_workspace["url"].rstrip("/") + "/Run_Approval",
        wait_until="load",
        timeout=120000,
    )
    page.wait_for_timeout(4000)
    _wait_text(page, "Sign in to review")
    page.get_by_label("Username").fill(credentials["username"])
    page.get_by_label("Password").first.fill(credentials["password"])
    page.get_by_role("button", name="Sign in").click()
    page.wait_for_timeout(5000)
    _wait_text(page, "Signed in as")


def _open_run_options(page) -> None:
    for _attempt in range(3):
        selectbox = page.locator('[data-testid="stSelectbox"]').first
        selectbox.scroll_into_view_if_needed()
        selectbox.click()
        try:
            page.get_by_role("option").first.wait_for(timeout=5000)
            return
        except Exception:
            page.wait_for_timeout(1000)
    raise AssertionError("the Run selector did not open")


def _select_run(page, title_fragment: str, expected_text: str) -> None:
    _open_run_options(page)
    option = page.get_by_role("option").filter(has_text=title_fragment).first
    option.wait_for(timeout=15000)
    option.scroll_into_view_if_needed()
    option.click()
    page.wait_for_timeout(2500)
    _wait_text(page, expected_text)


def _add_new_revision(target: Path, run_id: str, title: str, number: int = 6) -> str:
    import hashlib

    digest = hashlib.sha256(f"browser-test|{run_id}|{number}".encode()).hexdigest()
    report = {
        "audit_execution_status": "PASS",
        "document_quality_status": "PASS",
        "candidate_acceptance_status": "ACCEPTED",
        "candidate_acceptance": {
            "accepted": True,
            "candidate_acceptance_status": "ACCEPTED",
            "reason": "removed 1 specific defect(s); no new blockers",
        },
        "findings": [],
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
    }
    document = {"revision": number - 1, "title": title, "clauses": []}
    report["audit_group"] = write_synthetic_audit_group(
        target / "audit-trail",
        run_id=run_id,
        audit_id="audit-browser-new",
        digest=digest,
        revision_number=number,
        document=document,
        audit_execution_status="PASS",
        document_quality_status="PASS",
        candidate_acceptance_status="ACCEPTED",
        findings=[],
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
                "audit-browser-new",
                "accepted",
                "SYNTHETIC TEST STATE — new revision",
                "2026-12-26T00:00:00+00:00",
            ),
        )
        connection.execute(
            "UPDATE runs SET current_version = ? WHERE run_id = ?", (number, run_id)
        )
    return digest


def test_the_workspace_blocks_before_sign_in(page, running_workspace) -> None:
    page.goto(
        running_workspace["url"].rstrip("/") + "/Run_Approval",
        wait_until="load",
        timeout=120000,
    )
    page.wait_for_timeout(4000)
    _wait_text(page, "Sign in to review")
    assert page.get_by_role("button", name="Sign in").count() == 1
    assert page.get_by_role("button", name="Approve this revision").count() == 0
    assert page.get_by_role("button", name="Request changes").count() == 0
    assert "Not signed in" in page.inner_text("body")


def test_a_wrong_password_does_not_sign_in(page, running_workspace) -> None:
    credentials = running_workspace["credentials"]
    page.goto(
        running_workspace["url"].rstrip("/") + "/Run_Approval",
        wait_until="load",
        timeout=120000,
    )
    page.wait_for_timeout(4000)
    page.get_by_label("Username").fill(credentials["username"])
    page.get_by_label("Password").first.fill("definitely-not-the-password")
    page.get_by_role("button", name="Sign in").click()
    _wait_text(page, "Sign-in failed")
    assert page.get_by_role("button", name="Approve this revision").count() == 0


def test_ready_for_approval_shows_controls_and_canonical_numbering(page, running_workspace) -> None:
    _login(page, running_workspace)
    _select_run(page, "Ready for approval C", READY_PHRASE)
    body = page.inner_text("body")
    assert "SYNTHETIC TEST STATE" in body
    assert "Revision 5 · internal document index 4 (0-based)" in body
    assert "Candidate Acceptance reason (not a human approval)" in body
    assert "Maya Chen" not in body
    approve = page.get_by_role("button", name="Approve this revision")
    assert approve.count() == 1 and approve.is_enabled()
    assert page.get_by_role("button", name="Request changes").count() == 1
    assert page.get_by_label("Reason for requesting changes (required)").count() == 1


@pytest.mark.parametrize(
    ("run_id", "label"),
    [
        (CORRECTIONS, "Corrections applied — issues remain"),
        (CLARIFICATION, "Awaiting clarification"),
        (REVIEW_REQUIRED_RUN, "Review required"),
        (AUDIT_INCOMPLETE, "Review required"),
    ],
)
def test_blocked_states_disable_approval(page, running_workspace, run_id, label) -> None:
    _login(page, running_workspace)
    _select_run(page, synthetic_run_title(run_id).replace("SYNTHETIC TEST STATE — ", "")[:50], label)
    approve = page.get_by_role("button", name="Approve this revision")
    assert approve.count() == 1 and approve.is_disabled()
    assert "Approve is unavailable" in page.inner_text("body")


def test_approve_uses_the_signed_in_identity_and_does_not_provision(page, running_workspace) -> None:
    _login(page, running_workspace)
    _select_run(page, "Ready for approval A", READY_PHRASE)
    page.get_by_role("button", name="Approve this revision").click()
    page.wait_for_timeout(4000)
    _wait_text(page, "Awaiting provisioning confirmation")
    body = page.inner_text("body")
    assert "Approved by synthetic-reviewer for Revision 5" in body
    service = _service(running_workspace["target"])
    history = service.decision_history(READY_A)
    assert len(history) == 1
    assert history[0].decision == "approve"
    assert history[0].actor_id == running_workspace["credentials"]["username"]
    assert history[0].synthetic is True
    case = service.case(READY_A)
    assert case is not None
    assert case.provisioning_confirmation is None
    assert case.provisioning_status == "Awaiting provisioning confirmation"

    # The separate confirmation must be explicit: an empty form must not record anything.
    page.get_by_role("button", name="Confirm provisioning").click()
    page.wait_for_timeout(2000)
    _wait_text(page, "Provisioning requires a separate explicit confirmation")
    assert service.case(READY_A).provisioning_confirmation is None

    page.get_by_label("Destinations (local recording only; nothing is sent)").click()
    page.wait_for_timeout(500)
    page.get_by_role("option", name="Jira").click()
    page.wait_for_timeout(500)
    page.get_by_text(
        "I explicitly confirm provisioning for this exact revision and snapshot digest.", exact=True
    ).click()
    page.get_by_role("button", name="Confirm provisioning").click()
    page.wait_for_timeout(4000)
    _wait_text(page, "Provisioning confirmed for this revision")
    confirmation = service.case(READY_A).provisioning_confirmation
    assert confirmation is not None
    assert confirmation.reviewer == running_workspace["credentials"]["username"]
    assert confirmation.destinations == ("Jira",)


def test_reject_requires_a_reason_and_stores_the_final_status(page, running_workspace) -> None:
    _login(page, running_workspace)
    _select_run(page, "Ready for approval B", READY_PHRASE)
    page.get_by_role("button", name="Request changes").click()
    page.wait_for_timeout(2000)
    _wait_text(page, "A rejection requires a reason.")
    service = _service(running_workspace["target"])
    assert service.decision_history(READY_B) == ()
    page.get_by_label("Reason for requesting changes (required)").fill(
        "Align the synthetic payment clause before approval."
    )
    page.get_by_role("button", name="Request changes").click()
    page.wait_for_timeout(4000)
    _wait_text(page, "Changes requested")
    history = service.decision_history(READY_B)
    assert len(history) == 1
    decision = history[0]
    assert decision.decision == "reject"
    assert decision.actor_id == running_workspace["credentials"]["username"]
    assert decision.human_reason == "Align the synthetic payment clause before approval."
    assert decision.status_label == "Changes requested"
    assert "removed 1 specific defect(s); no new blockers" not in decision.status_reason
    assert "Changes requested by synthetic-reviewer" in decision.status_reason
    assert decision.synthetic is True


def test_a_new_revision_invalidates_the_approval_in_the_ui(page, running_workspace) -> None:
    _login(page, running_workspace)
    _select_run(page, "Ready for approval D", READY_PHRASE)
    page.get_by_role("button", name="Approve this revision").click()
    page.wait_for_timeout(4000)
    _wait_text(page, "Approved")
    service = _service(running_workspace["target"])
    old = service.case(READY_D)
    assert old is not None and old.is_approved
    old_digest = old.snapshot_digest
    title = old.revision.title
    try:
        _add_new_revision(running_workspace["target"], READY_D, title)
        page.reload(wait_until="load")
        page.wait_for_timeout(5000)
        if "Sign in to review" in page.inner_text("body"):
            _login(page, running_workspace)
        _select_run(page, "Ready for approval D", READY_PHRASE)
        _wait_text(page, "no longer valid for Revision 6")
        body = page.inner_text("body")
        assert "Revision 6" in body
        assert "Approval recorded for Revision 5" in body
        approve = page.get_by_role("button", name="Approve this revision")
        assert approve.count() == 1 and approve.is_enabled()
        latest = service.case(READY_D)
        assert latest is not None
        assert latest.revision_number == 6
        assert latest.decision is None
        assert latest.stale_approvals
        assert latest.stale_approvals[0].snapshot_digest == old_digest
        assert latest.is_approved is False
    finally:
        with sqlite3.connect(running_workspace["target"] / "runs.db") as connection:
            connection.execute(
                "DELETE FROM revisions WHERE run_id = ? AND number = 6", (READY_D,)
            )
            connection.execute(
                "UPDATE runs SET current_version = 5 WHERE run_id = ?", (READY_D,)
            )
