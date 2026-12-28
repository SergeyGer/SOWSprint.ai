"""Phase 5.17F — browser checks for the final Workspace UAT remediation.

The real contour is a temporary isolated copy refreshed from the frozen Revision 7 fixture.  Tests
only view the real revision (no real approval, rejection, provisioning or external call).
"""

from __future__ import annotations

import os
import re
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
from sowsprint.workspace.local_auth import create_local_accounts, load_local_accounts  # noqa: E402
from sowsprint.workspace.refresh import refresh_real_workspace  # noqa: E402
from sowsprint.workspace.roles import OWNER_DEMO_ROLES  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "uat_workspace_517" / "scenario_b_live"
ACCOUNTS = [{"username": "owner", "display_name": "Owner Account", "role": OWNER_DEMO_ROLES}]
VIEWPORTS = [
    pytest.param({"width": 1440, "height": 1000}, id="desktop"),
    pytest.param({"width": 390, "height": 844}, id="mobile"),
]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _start_server(target: Path, root: Path) -> dict:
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
        "credentials": credentials,
        "process": process,
        "log": log,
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
def rev7_running(tmp_path_factory: pytest.TempPathFactory) -> dict:
    root = tmp_path_factory.mktemp("phase517f-real-browser")
    target = root / "real"
    refresh_real_workspace(target, live_root=FIXTURE)
    create_local_accounts(
        root / "local-auth-credentials.json",
        root / "local-auth-users.json",
        ACCOUNTS,
    )
    running = _start_server(target, root)
    try:
        yield running
    finally:
        _stop_server(running)


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright

    playwright = sync_playwright().start()
    instance = None
    try:
        try:
            instance = launch_chromium(playwright)
        except Exception as exc:  # pragma: no cover - host without a browser
            pytest.skip(f"NOT RUN: cannot launch Chromium ({exc})")
        yield instance
        if instance is not None:
            instance.close()
    finally:
        playwright.stop()


def _wait_text(page, text: str, timeout: int = 30000) -> None:
    page.wait_for_function(
        "(text) => document.body && document.body.innerText.includes(text)",
        arg=text,
        timeout=timeout,
    )


def _login(page, running: dict) -> None:
    page.goto(
        running["url"].rstrip("/") + "/Run_Approval",
        wait_until="load",
        timeout=120000,
    )
    page.wait_for_timeout(4000)
    _wait_text(page, "Sign in to review")
    credentials = running["credentials"]["owner"]
    page.get_by_label("Username").fill(credentials["username"])
    page.get_by_label("Password").first.fill(credentials["password"])
    page.get_by_role("button", name="Sign in").click()
    page.wait_for_timeout(6000)
    _wait_text(page, "Signed in as")


def _new_page(browser, viewport: dict):
    context = browser.new_context(
        viewport=viewport,
        is_mobile=viewport["width"] < 500,
        has_touch=viewport["width"] < 500,
        accept_downloads=True,
    )
    return context, context.new_page()


def _assert_no_horizontal_overflow(page, width: int) -> None:
    dimensions = page.evaluate(
        "() => ({scroll: document.documentElement.scrollWidth, "
        "client: document.documentElement.clientWidth})"
    )
    assert dimensions["client"] == width
    assert dimensions["scroll"] <= dimensions["client"] + 1, dimensions


def _open_summary(page, text: str) -> None:
    summary = page.locator("summary").filter(has_text=text).first
    summary.wait_for(timeout=15000)
    summary.scroll_into_view_if_needed()
    summary.click()
    page.wait_for_timeout(800)


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_first_screen_status_unique_findings_action_and_jump(
    browser, rev7_running, viewport
) -> None:
    context, page = _new_page(browser, viewport)
    try:
        _login(page, rev7_running)
        _wait_text(page, "REAL SCENARIO B REVIEW CONTOUR")
        _wait_text(page, "At a glance")
        page.wait_for_timeout(1000)
        body = page.inner_text("body")
        assert "mode: real" in body
        assert "Revision 7" in body
        assert "Corrections applied — issues remain" in body
        assert "2 unique findings" in body
        assert "Unique findings" in body
        assert "CF-01" in body and "CF-02" in body
        assert "0016-audit-0f797511301e994b" in body
        assert "0020-audit-0f797511301e994b" in body
        assert "Review the 2 unique consolidated finding(s)" in body
        # The first-screen counter is the unique consolidated count, not the primary-only "1".
        assert "1 finding" not in body.split("Primary audit findings")[0]
        # The long storage / roles / limitations prose is collapsed on both widths; a visible mode
        # marker and the first-screen status remain.
        expander_title = "About this Workspace — storage, roles and technical limitations"
        expander = page.locator("summary").filter(has_text=expander_title).first
        expander.wait_for(timeout=15000)
        assert page.locator("summary").filter(has_text="SYNTHETIC TEST STATE").count() == 0
        long_text = page.get_by_text("Scenario B isolated stores only:", exact=False).first
        assert not long_text.is_visible(), "long storage/roles text must be collapsed initially"
        glance_box = page.get_by_text("At a glance").first.bounding_box()
        expander_box = expander.bounding_box()
        assert glance_box is not None and expander_box is not None
        assert glance_box["y"] < expander_box["y"]
        expander.click()
        page.wait_for_timeout(800)
        assert long_text.is_visible()
        assert "Workspace roles:" in page.inner_text("body")
        # UX-01: exactly one explicit action per place; the old duplicate "Jump to" button is gone.
        assert page.get_by_role("button", name="Jump to consolidated findings").count() == 0
        shortcuts = page.get_by_role(
            "button",
            name=re.compile(
                r"^(?:Open|Jump to|View|Review) (?:the )?(?:\d+ )?(?:consolidated )?findings\b"
            ),
        )
        assert shortcuts.count() >= 1
        shortcuts.first.click()
        _wait_text(page, "Consolidated findings — unique across the three audits")
        page.wait_for_timeout(800)
        body = page.inner_text("body")
        assert "CF-01" in body and "CF-02" in body
        assert "Primary (0016-audit-0f797511301e994b)" in body
        assert "Diagnostic 2 (0020-audit-0f797511301e994b)" in body
        _assert_no_horizontal_overflow(page, viewport["width"])
    finally:
        context.close()


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_three_audits_show_execution_quality_findings_and_approval_separately(
    browser, rev7_running, viewport
) -> None:
    context, page = _new_page(browser, viewport)
    try:
        _login(page, rev7_running)
        _wait_text(page, "At a glance")
        body = page.inner_text("body")
        assert "Audit execution — PASS · Document quality — FAIL · Findings — 1 primary · Approval — BLOCKED" in body
        assert "Audit execution — PASS · Document quality — PASS · Findings — 0 · Approval — BLOCKED" in body
        assert "Audit execution — PASS · Document quality — FAIL · Findings — 2 · Approval — BLOCKED" in body
        page.get_by_role("tab", name="Three audits").click()
        _wait_text(page, "Audit group and cost")
        page.wait_for_timeout(1000)
        body = page.inner_text("body")
        assert "Primary audit · execution PASS · document quality FAIL · 1 primary finding(s) · approval BLOCKED" in body
        _open_summary(page, "Diagnostic audit 2")
        body = page.inner_text("body")
        assert "Diagnostic audit 2" in body
        assert "Audit result: Audit completed. Document quality FAIL. 2 findings." in body
        assert "Findings — 2" in body
        _open_summary(page, "Diagnostic audit 1")
        body = page.inner_text("body")
        assert "Audit result: Audit completed. Document quality PASS. 0 findings." in body
        assert "diagnostic audit incomplete" not in body.lower()
        page.get_by_role("tab", name="Consolidated findings").click()
        _wait_text(page, "Consolidated findings — unique across the three audits")
        page.wait_for_timeout(1000)
        _open_summary(page, "CF-01")
        body = page.inner_text("body")
        assert "Sources: Primary (0016-audit-0f797511301e994b)" in body
        assert "Diagnostic 2 (0020-audit-0f797511301e994b)" in body
        assert "Remediation:" in body
        _open_summary(page, "CF-02")
        body = page.inner_text("body")
        assert "Sources: Diagnostic 2 (0020-audit-0f797511301e994b)" in body
        assert "SOWB-9" in body
        _assert_no_horizontal_overflow(page, viewport["width"])
    finally:
        context.close()
