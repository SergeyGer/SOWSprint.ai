"""Phase 5.19 — browser test for server-side Workspace session expiry (Issue #449 remediation).

The bearer token lives only in server-side ``st.session_state``; once its trusted session expires,
the next Streamlit rerun must ask the user to sign in again.  This test launches the real Workspace
against a temporary copy of the frozen Revision 7 fixture with a short session TTL, signs in as the
local owner, and triggers a harmless server rerun (the revision-history diff button) after expiry.
No approval, rejection, clarification answer, provisioning or external call is performed.

Role-downgrade/removal and replay/revocation are covered at the service and fake-Streamlit-wiring
level in ``tests/test_phase519_issue449_remediation.py``; they cannot be driven through one browser
page without a role-change hook that restarts/reloads the account store.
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

pytest.importorskip("playwright.sync_api", reason="NOT RUN: playwright is not installed")

from sowsprint.workspace.browser import launch_chromium
from sowsprint.workspace.local_auth import create_local_accounts, load_local_accounts
from sowsprint.workspace.refresh import refresh_real_workspace
from sowsprint.workspace.roles import OWNER_DEMO_ROLES

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "uat_workspace_517" / "scenario_b_live"
ACCOUNTS = [{"username": "owner", "display_name": "Owner Account", "role": OWNER_DEMO_ROLES}]
TRUSTED_SESSION_TTL_SECONDS = 5


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _start_server(target: Path, root: Path) -> dict:
    port = _free_port()
    log_path = target / "streamlit-expiry-test.log"
    log = log_path.open("w", encoding="utf-8")
    env = os.environ.copy()
    env["SOWSPRINT_WORKSPACE_SESSION_TTL_SECONDS"] = str(TRUSTED_SESSION_TTL_SECONDS)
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
        env=env,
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
def short_ttl_running(tmp_path_factory: pytest.TempPathFactory) -> dict:
    root = tmp_path_factory.mktemp("phase519-auth-expiry-browser")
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


def _wait_text(page, text: str, timeout: int = 30000) -> None:
    page.wait_for_function(
        "(text) => document.body && document.body.innerText.includes(text)",
        arg=text,
        timeout=timeout,
    )


def test_expired_server_session_requires_sign_in_again(short_ttl_running: dict) -> None:
    from playwright.sync_api import sync_playwright

    playwright = sync_playwright().start()
    instance = None
    try:
        try:
            instance = launch_chromium(playwright)
        except Exception as exc:  # pragma: no cover - host without a browser
            pytest.skip(f"NOT RUN: cannot launch Chromium ({exc})")
        context = instance.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()
        try:
            page.goto(
                short_ttl_running["url"].rstrip("/") + "/Run_Approval",
                wait_until="load",
                timeout=120000,
            )
            page.wait_for_timeout(3000)
            _wait_text(page, "Sign in to review")
            credentials = short_ttl_running["credentials"]["owner"]
            page.get_by_label("Username").fill(credentials["username"])
            page.get_by_label("Password").first.fill(credentials["password"])
            page.get_by_role("button", name="Sign in").click()
            _wait_text(page, "Signed in as")
            # A harmless server-side rerun trigger available on the review page.
            page.get_by_role("tab", name=re.compile("Revision history")).click()
            page.wait_for_timeout(600)
            show_diff = page.get_by_role(
                "button", name=re.compile("Show Revision .* → Revision .*")
            ).first
            show_diff.wait_for(timeout=20000)
            # Wait past the short trusted-session TTL, then trigger the rerun.
            page.wait_for_timeout((TRUSTED_SESSION_TTL_SECONDS + 2) * 1000)
            show_diff.click()
            _wait_text(page, "Sign in to review", timeout=60000)
            body = page.inner_text("body")
            assert "Signed in as" not in body
        finally:
            context.close()
    finally:
        if instance is not None:
            instance.close()
        playwright.stop()
