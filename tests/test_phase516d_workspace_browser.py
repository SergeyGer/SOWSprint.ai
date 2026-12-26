"""Phase 5.16D — real browser tests for the Workspace (desktop 1440 px and mobile 390 px).

Two isolated servers are started with the Phase 5.16D launcher:

* ``real`` — a read-only isolated copy refreshed from the current live Scenario B store.  No real
  decision is recorded; the tests only view its current not-approved state, full SOW, downloads,
  revision history and diff.
* ``synthetic`` — clearly labelled ``SYNTHETIC TEST STATE`` fixtures with local-only RBAC accounts
  (owner, viewer, reviewer, approver, no-role).  Approval/request-changes tests run only here.

The tests prove that role enforcement, the full SOW, both downloads, the revision diff and the
controls work at both viewports.  A skip is NOT RUN, not PASS.
"""

from __future__ import annotations

import json
import os
import socket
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
from sowsprint.workspace.local_auth import (  # noqa: E402
    create_local_accounts,
    load_local_accounts,
)
from sowsprint.workspace.refresh import refresh_real_workspace  # noqa: E402
from sowsprint.workspace.roles import OWNER_DEMO_ROLES  # noqa: E402
from sowsprint.workspace.synthetic import (  # noqa: E402
    build_workspace,
    reset_synthetic_decisions,
)

ROOT = Path(__file__).resolve().parents[1]
LIVE = ROOT / "data" / "scenario_b_live"

VIEWPORTS = [
    pytest.param({"width": 1440, "height": 1000}, id="desktop"),
    pytest.param({"width": 390, "height": 844}, id="mobile"),
]

ACCOUNTS = [
    {"username": "owner", "display_name": "Owner Account", "role": OWNER_DEMO_ROLES},
    {"username": "viewer", "display_name": "Viewer Account", "role": "viewer"},
    {"username": "reviewer", "display_name": "Reviewer Account", "role": "reviewer"},
    {"username": "approver", "display_name": "Approver Account", "role": "approver"},
    {
        "username": "provisioner",
        "display_name": "Provisioning Account",
        "role": "provisioning_authorizer",
    },
    {"username": "norole", "display_name": "No Workspace Role", "role": "service"},
]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _start_server(target: Path, root: Path, label: str) -> dict:
    port = _free_port()
    log_path = target / "streamlit-test.log"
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
    return {
        "target": target,
        "root": root,
        "url": url,
        "port": port,
        "credentials": credentials,
        "process": process,
        "log": log,
        "label": label,
    }


def _stop_server(running: dict) -> None:
    process = running["process"]
    process.terminate()
    try:
        process.wait(timeout=20)
    except subprocess.TimeoutExpired:
        process.kill()
    running["log"].close()


@pytest.fixture(scope="module")
def real_running(tmp_path_factory: pytest.TempPathFactory) -> dict:
    root = tmp_path_factory.mktemp("phase516d-real-browser")
    target = root / "real"
    refresh_real_workspace(target, live_root=LIVE)
    create_local_accounts(
        root / "local-auth-credentials.json",
        root / "local-auth-users.json",
        ACCOUNTS,
    )
    running = _start_server(target, root, "real")
    try:
        yield running
    finally:
        _stop_server(running)


@pytest.fixture(scope="module")
def synthetic_running(tmp_path_factory: pytest.TempPathFactory) -> dict:
    root = tmp_path_factory.mktemp("phase516d-synthetic-browser")
    target = root / "synthetic"
    build_workspace(target, copy_live=False, live_root=LIVE)
    create_local_accounts(
        root / "local-auth-credentials.json",
        root / "local-auth-users.json",
        ACCOUNTS,
    )
    running = _start_server(target, root, "synthetic")
    try:
        yield running
    finally:
        _stop_server(running)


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


@pytest.fixture(autouse=True)
def _reset_synthetic_decisions(synthetic_running):
    reset_synthetic_decisions(synthetic_running["target"])
    yield
    reset_synthetic_decisions(synthetic_running["target"])


def _wait_text(page, text: str, timeout: int = 30000) -> None:
    page.wait_for_function(
        "(text) => document.body && document.body.innerText.includes(text)",
        arg=text,
        timeout=timeout,
    )


def _login(page, running: dict, username: str = "owner") -> None:
    page.goto(
        running["url"].rstrip("/") + "/Run_Approval",
        wait_until="load",
        timeout=120000,
    )
    page.wait_for_timeout(4000)
    _wait_text(page, "Sign in to review")
    credentials = running["credentials"][username]
    page.get_by_label("Username").fill(credentials["username"])
    page.get_by_label("Password").first.fill(credentials["password"])
    page.get_by_role("button", name="Sign in").click()
    page.wait_for_timeout(4000)
    _wait_text(page, "Signed in as")
    page.wait_for_timeout(1200)


def _open_run_options(page) -> None:
    page.locator('[data-testid="stSelectbox"]').first.wait_for(state="visible", timeout=30000)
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


def _assert_no_horizontal_overflow(page, width: int) -> None:
    dimensions = page.evaluate(
        "() => ({scroll: document.documentElement.scrollWidth, "
        "client: document.documentElement.clientWidth})"
    )
    assert dimensions["client"] == width
    assert dimensions["scroll"] <= dimensions["client"] + 1, dimensions


def _new_page(browser, viewport: dict):
    context = browser.new_context(
        viewport=viewport,
        is_mobile=viewport["width"] < 500,
        has_touch=viewport["width"] < 500,
        accept_downloads=True,
    )
    return context, context.new_page()


# --- real current Scenario B state ---------------------------------------------------------
@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_real_contour_shows_current_revision_and_no_human_approval(browser, real_running, viewport) -> None:
    context, page = _new_page(browser, viewport)
    try:
        _login(page, real_running, "owner")
        page.wait_for_timeout(1500)
        _wait_text(page, "REAL SCENARIO B REVIEW CONTOUR")
        meta = json.loads((real_running["target"] / "workspace-meta.json").read_text("utf-8"))
        body = page.inner_text("body")
        assert f"Revision {meta['latest_revision']}" in body
        assert "NO REAL HUMAN APPROVAL" in body or "No real human approval" in body
        assert "Audit execution" in body and "Document quality" in body
        assert "Approved by" not in body
        approve = page.get_by_role("button", name="Approve this revision")
        if approve.count():
            assert approve.is_disabled()
        _assert_no_horizontal_overflow(page, viewport["width"])
    finally:
        context.close()


# --- full SOW and downloads ----------------------------------------------------------------
@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_owner_can_open_full_sow_and_download_contract_and_review_report(
    browser, real_running, viewport
) -> None:
    context, page = _new_page(browser, viewport)
    try:
        _login(page, real_running, "owner")
        page.get_by_role("tab", name="Full SOW").click()
        _wait_text(page, "Full Statement of Work")
        _wait_text(page, "Parties and Synthetic Fixture Notice")
        body = page.inner_text("body")
        assert "clauses" in body and "attached schedule" in body
        page.get_by_role("tab", name="Review & decision").click()
        page.wait_for_timeout(1500)
        contract = page.get_by_role("button", name="Download contract PDF")
        assert contract.count() == 1
        with page.expect_download(timeout=60000) as download_info:
            contract.click()
        download = download_info.value
        contract_bytes = Path(download.path()).read_bytes()
        assert contract_bytes.startswith(b"%PDF-")
        assert len(contract_bytes) > 10_000
        assert download.suggested_filename.startswith("scenario-b-revision-")
        review = page.get_by_role("button", name="Download review report — PDF")
        assert review.count() == 1
        with page.expect_download(timeout=60000) as download_info:
            review.click()
        download = download_info.value
        review_bytes = Path(download.path()).read_bytes()
        assert review_bytes.startswith(b"%PDF-")
        assert len(review_bytes) > 1_000
        word = page.get_by_role("button", name="Download review report — Word")
        assert word.count() == 1
        assert "Downloads" in page.inner_text("body")
        _assert_no_horizontal_overflow(page, viewport["width"])
    finally:
        context.close()


# --- revision history and canonical diff ---------------------------------------------------
@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_revision_history_and_canonical_diff_are_visible(browser, real_running, viewport) -> None:
    context, page = _new_page(browser, viewport)
    try:
        _login(page, real_running, "owner")
        page.get_by_role("tab", name="Revision history & diffs").click()
        _wait_text(page, "Revision history")
        _wait_text(page, "Diff between revisions")
        body = page.inner_text("body")
        meta = json.loads((real_running["target"] / "workspace-meta.json").read_text("utf-8"))
        latest = int(meta["latest_revision"])
        assert "Compare from" in body and "Compare to" in body
        assert "→" in body
        assert "Edited clauses" in body or "Clause" in body
        # The diff's heading must use the canonical labels, never the 0-based document index.
        assert f"Revision {latest - 1} → Revision {latest}" in body
        assert "internal document index" in body
        assert "No human decision is recorded for this run." in body
        _assert_no_horizontal_overflow(page, viewport["width"])
    finally:
        context.close()


# --- findings and clarifications -----------------------------------------------------------
@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_findings_and_clarification_requests_are_visible(browser, real_running, viewport) -> None:
    context, page = _new_page(browser, viewport)
    try:
        _login(page, real_running, "owner")
        _wait_text(page, "Findings for Revision")
        body = page.inner_text("body")
        assert "Clarification question/answer history" in body
        assert "Approval gate checks" in body
        assert "Publication eligibility — offline handoff gate" in body
        _assert_no_horizontal_overflow(page, viewport["width"])
    finally:
        context.close()


# --- synthetic approval / return and role enforcement --------------------------------------
@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_owner_can_approve_synthetic_state_and_awaits_provisioning(
    browser, synthetic_running, viewport
) -> None:
    context, page = _new_page(browser, viewport)
    try:
        _login(page, synthetic_running, "owner")
        _wait_text(page, "SYNTHETIC TEST STATE")
        _select_run(page, "Ready for approval A", "Ready for approval")
        approve = page.get_by_role("button", name="Approve this revision")
        assert approve.count() == 1 and approve.is_enabled()
        approve.click()
        _wait_text(page, "Confirm provisioning")
        _wait_text(page, "Awaiting provisioning confirmation")
        body = page.inner_text("body")
        assert "Approved by owner for Revision 5" in body
        assert "SYNTHETIC TEST STATE" in body
        _assert_no_horizontal_overflow(page, viewport["width"])
    finally:
        context.close()


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_owner_can_request_changes_with_a_required_reason(
    browser, synthetic_running, viewport
) -> None:
    context, page = _new_page(browser, viewport)
    try:
        _login(page, synthetic_running, "owner")
        _select_run(page, "Ready for approval B", "Ready for approval")
        page.get_by_label("Reason for requesting changes (required)").fill(
            "Align the synthetic payment clause before approval."
        )
        page.get_by_role("button", name="Request changes").click()
        _wait_text(page, "Changes requested by owner")
        body = page.inner_text("body")
        assert "Align the synthetic payment clause before approval." in body
        assert "SYNTHETIC TEST STATE" in body
        _assert_no_horizontal_overflow(page, viewport["width"])
    finally:
        context.close()


def test_reviewer_cannot_approve_but_can_request_changes(browser, synthetic_running) -> None:
    context, page = _new_page(browser, {"width": 1440, "height": 1000})
    try:
        _login(page, synthetic_running, "reviewer")
        _wait_text(page, "Signed in as")
        _select_run(page, "Ready for approval B", "Ready for approval")
        assert page.get_by_role("button", name="Approve this revision").count() == 0
        assert page.get_by_role("button", name="Request changes").count() == 1
        assert "Approval requires the Approver role" in page.inner_text("body")
        page.get_by_label("Reason for requesting changes (required)").fill("Reviewer return reason.")
        page.get_by_role("button", name="Request changes").click()
        _wait_text(page, "Changes requested by reviewer")
    finally:
        context.close()


def test_viewer_cannot_see_decision_or_provisioning_controls(browser, synthetic_running) -> None:
    context, page = _new_page(browser, {"width": 1440, "height": 1000})
    try:
        _login(page, synthetic_running, "viewer")
        _wait_text(page, "Signed in as")
        _select_run(page, "Ready for approval A", "Ready for approval")
        assert page.get_by_role("button", name="Approve this revision").count() == 0
        assert page.get_by_role("button", name="Request changes").count() == 0
        assert page.get_by_role("button", name="Confirm provisioning").count() == 0
        assert "view-only access" in page.inner_text("body")
    finally:
        context.close()


def test_approver_without_provisioning_role_cannot_confirm_provisioning(
    browser, synthetic_running
) -> None:
    context, page = _new_page(browser, {"width": 1440, "height": 1000})
    try:
        _login(page, synthetic_running, "approver")
        _wait_text(page, "Signed in as")
        _select_run(page, "Ready for approval A", "Ready for approval")
        page.get_by_role("button", name="Approve this revision").click()
        _wait_text(page, "Approved by approver for Revision 5")
        _wait_text(page, "requires the separate Provisioning Authorizer role")
        body = page.inner_text("body")
        assert "Approved by approver for Revision 5" in body
        assert page.get_by_role("button", name="Confirm provisioning").count() == 0
    finally:
        context.close()


def test_no_role_account_is_signed_in_but_refused_workspace_access(browser, synthetic_running) -> None:
    context, page = _new_page(browser, {"width": 1440, "height": 1000})
    try:
        _login(page, synthetic_running, "norole")
        _wait_text(page, "no Workspace role")
        assert page.locator('[data-testid="stSelectbox"]').count() == 0
        assert page.get_by_role("button", name="Approve this revision").count() == 0
        assert page.get_by_role("button", name="Request changes").count() == 0
    finally:
        context.close()
