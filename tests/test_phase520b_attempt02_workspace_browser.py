"""Phase 5.20B Attempt 02 — browser checks for both attempts and blocked approval.

The real post-Attempt-02 stores are copied into a temporary isolated Workspace.  Tests never approve,
reject, provision or mutate the live store, and they make no external call.
"""

from __future__ import annotations

import os
import shutil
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

ROOT = Path(__file__).resolve().parents[1]
LIVE = ROOT / "data" / "scenario_b_live"
DOCS = ROOT / "docs" / "fin-509"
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
    log_path = target / "streamlit-attempt02-test.log"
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
def attempt02_running(tmp_path_factory: pytest.TempPathFactory) -> dict:
    root = tmp_path_factory.mktemp("phase520b-attempt02-browser")
    target = root / "real"
    refresh_real_workspace(target, live_root=LIVE)
    analysis = target / "attempt-analysis"
    analysis.mkdir(parents=True, exist_ok=True)
    for filename in (
        "phase5.20b-attempt02-findings-consolidated.json",
        "phase5.20b-attempt02-audit-comparison.json",
        "phase5.20b-attempt02-discrepancy-analysis.json",
    ):
        shutil.copyfile(DOCS / filename, analysis / filename)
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


def _assert_no_horizontal_overflow(page, width: int) -> None:
    dimensions = page.evaluate(
        "() => ({scroll: document.documentElement.scrollWidth, "
        "client: document.documentElement.clientWidth})"
    )
    assert dimensions["client"] == width, dimensions
    assert dimensions["scroll"] <= dimensions["client"] + 1, dimensions


def _open_tab(page, name: str, expected: str) -> None:
    page.get_by_role("tab", name=name).click()
    _wait_text(page, expected)
    page.wait_for_timeout(800)


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_attempt_02_both_attempts_findings_and_blocked_approval(
    browser, attempt02_running, viewport
) -> None:
    context = browser.new_context(
        viewport=viewport,
        is_mobile=viewport["width"] < 500,
        has_touch=viewport["width"] < 500,
        accept_downloads=True,
    )
    page = context.new_page()
    try:
        _login(page, attempt02_running)
        _wait_text(page, "REAL SCENARIO B REVIEW CONTOUR")
        _wait_text(page, "Revision 9")
        _wait_text(page, "Review required")
        _wait_text(page, "Audit attempt history — both attempts retained")
        body = page.inner_text("body")
        assert "Attempt 01" in body and "Attempt 02" in body
        assert "Audit not completed. Document quality not assessed." in body
        assert "Audit not completed. Document quality not assessed." in body
        assert "0030-audit-354afa7fe7b5483d" in body
        assert "0032-audit-354afa7fe7b5483d" in body
        assert "0034-audit-354afa7fe7b5483d" in body
        assert "0028-audit-354afa7fe7b5483d" in body
        assert "REJECTED" in body and "ACCEPTED" in body
        assert "Approval blocked" in body
        assert "PLAN STATUS: NOT PREPARED / BLOCKED" not in body
        assert "Approved by" not in body
        approve = page.get_by_role("button", name="Approve this revision")
        if approve.count():
            assert approve.is_disabled()
        _assert_no_horizontal_overflow(page, viewport["width"])

        _open_tab(page, "Three audits", "Three audits — primary and diagnostics")
        _wait_text(page, "Diagnostic audit 2 · execution")
        body = page.inner_text("body")
        assert "Audit group and cost" in body
        assert "Primary audit · execution" in body
        assert "Diagnostic audit 2 · execution" in body
        assert "0034-audit-354afa7fe7b5483d" in body
        _assert_no_horizontal_overflow(page, viewport["width"])

        _open_tab(
            page,
            "Consolidated findings",
            "Attempt 02 finalization — consolidated findings",
        )
        body = page.inner_text("body")
        assert "REV9-A2-FINDING-01" in body
        assert "REV9-A2-FINDING-02" in body
        assert "Common to all 3 audits" in body
        assert "new regression" in body
        assert "newly detected existing" in body
        assert "Clause 6.2" in body
        assert "Proposed action:" in body
        assert "Judge divergence" in body
        assert "OD-A2-1" in body
        _assert_no_horizontal_overflow(page, viewport["width"])

        _open_tab(page, "Checks & dry-run plan", "Mandatory checks — status dashboard")
        body = page.inner_text("body")
        assert "PLAN STATUS: NOT PREPARED / BLOCKED" in body
        assert "0029-freeze-audit-354afa7fe7b5483d" in body
        assert "SCENARIO-B-PHASE520B-REV9A1-ATTEMPT-02" in body
        _assert_no_horizontal_overflow(page, viewport["width"])

        _open_tab(page, "Revision history & diffs", "Diff between revisions")
        body = page.inner_text("body")
        assert "Revision history" in body
        assert "Attempt 01" in body and "Attempt 02" in body
        assert "Revision 8" in body and "Revision 9" in body
        _assert_no_horizontal_overflow(page, viewport["width"])

        _open_tab(page, "Full SOW", "Full Statement of Work — Revision 9")
        body = page.inner_text("body")
        assert "Revision 9" in body
        assert "Revision 8" in body
        assert "Approved by" not in body
        _assert_no_horizontal_overflow(page, viewport["width"])
    finally:
        context.close()
