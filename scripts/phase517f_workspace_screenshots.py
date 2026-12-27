#!/usr/bin/env python
"""Capture Phase 5.17F Workspace UAT remediation screenshots.

Real captures come from the running loopback Workspace contours (Revision 7 real copy at
``data/workspace-5.16d/real`` and the synthetic demo at ``data/workspace-5.16d/synthetic``).  A
temporary synthetic copy is used only to show an ``audited`` (not accepted) revision with all other
synthetic gates passing.  The script never approves, rejects, answers, provisions, publishes or
prints a password, token or external address.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.workspace.browser import launch_chromium  # noqa: E402
from sowsprint.workspace.local_auth import (  # noqa: E402
    create_local_accounts,
    load_local_account,
    load_local_accounts,
)
from sowsprint.workspace.roles import OWNER_DEMO_ROLES  # noqa: E402
from sowsprint.workspace.synthetic import READY_C, build_workspace  # noqa: E402

DEFAULT_ROOT = ROOT / "data" / "workspace-5.16d"
DEFAULT_OUT = ROOT / "docs" / "fin-509" / "workspace-5.17f"
FIXTURE = ROOT / "tests" / "fixtures" / "uat_workspace_517" / "scenario_b_live"
VIEWPORTS = (("desktop", 1440, 1000), ("mobile", 390, 844))
ACCOUNTS = [{"username": "owner", "display_name": "Owner Account", "role": OWNER_DEMO_ROLES}]


def _wait_text(page, text: str, timeout: int = 45000) -> None:
    page.wait_for_function(
        "(text) => document.body && document.body.innerText.includes(text)",
        arg=text,
        timeout=timeout,
    )


def _login(page, url: str, credentials: dict[str, str]) -> None:
    page.goto(url.rstrip("/") + "/Run_Approval", wait_until="load", timeout=120000)
    page.wait_for_timeout(4000)
    _wait_text(page, "Sign in to review")
    page.get_by_label("Username").fill(credentials["username"])
    page.get_by_label("Password").first.fill(credentials["password"])
    page.get_by_role("button", name="Sign in").click()
    page.wait_for_timeout(6000)
    _wait_text(page, "Signed in as")


def _new_context(browser, width: int, height: int):
    context = browser.new_context(
        viewport={"width": width, "height": height},
        is_mobile=width < 500,
        has_touch=width < 500,
        accept_downloads=True,
    )
    return context, context.new_page()


def _open_summary(page, text: str) -> None:
    summary = page.locator("summary").filter(has_text=text).first
    summary.wait_for(timeout=15000)
    summary.scroll_into_view_if_needed()
    summary.click()
    page.wait_for_timeout(800)


def _open_summary_last(page, text: str) -> None:
    summary = page.locator("summary").filter(has_text=text).last
    summary.wait_for(timeout=15000)
    summary.scroll_into_view_if_needed()
    summary.click()
    page.wait_for_timeout(800)


def _select_run(page, title_fragment: str, expected_text: str) -> None:
    selectbox = page.locator('[data-testid="stSelectbox"]').first
    selectbox.wait_for(state="visible", timeout=30000)
    selectbox.scroll_into_view_if_needed()
    selectbox.click()
    option = page.get_by_role("option").filter(has_text=title_fragment).first
    option.wait_for(timeout=15000)
    option.scroll_into_view_if_needed()
    option.click()
    page.wait_for_timeout(3500)
    _wait_text(page, expected_text)


def _capture(page, out_dir: pathlib.Path, manifest: list[dict], name: str, **meta) -> None:
    path = out_dir / f"{name}.png"
    page.screenshot(path=str(path), full_page=False)
    manifest.append(
        {
            "file": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
            "name": name,
            **meta,
        }
    )


def _real_captures(browser, url: str, credentials: dict[str, str], out_dir, manifest) -> None:
    for label, width, height in VIEWPORTS:
        context, page = _new_context(browser, width, height)
        try:
            _login(page, url, credentials)
            _wait_text(page, "REAL SCENARIO B REVIEW CONTOUR")
            _wait_text(page, "At a glance")
            _wait_text(page, "2 unique findings")
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(800)
            _capture(
                page,
                out_dir,
                manifest,
                f"01-real-rev7-first-screen-status-unique-findings-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state=(
                    "REAL Revision 7 first screen: compact mode marker, document status, 2 unique "
                    "consolidated findings, next available action and direct jump"
                ),
            )
            page.get_by_role("button", name="Open consolidated findings — 2 unique").first.click()
            _wait_text(page, "Consolidated findings — unique across the three audits")
            _wait_text(page, "Primary (0016-audit-0f797511301e994b)")
            _wait_text(page, "Diagnostic 2 (0020-audit-0f797511301e994b)")
            page.wait_for_timeout(800)
            page.evaluate("window.scrollTo(0, 0)")
            _capture(
                page,
                out_dir,
                manifest,
                f"02-real-rev7-first-screen-consolidated-jump-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state=(
                    "REAL Revision 7 after the direct jump: CF-01 (sources 0016 and 0020) and "
                    "CF-02 (source 0020), unique count 2"
                ),
            )
            expander = page.locator("summary").filter(
                has_text="About this Workspace — storage, roles and technical limitations"
            ).first
            expander.wait_for(timeout=15000)
            expander.scroll_into_view_if_needed()
            expander.click()
            page.wait_for_timeout(800)
            _wait_text(page, "Scenario B isolated stores only:")
            _capture(
                page,
                out_dir,
                manifest,
                f"03-real-rev7-mobile-expander-open-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state=(
                    "REAL Revision 7: long storage/roles/technical-limitations text inside the "
                    "collapsed expander (shown open here); visible mode marker retained"
                ),
            )
            page.get_by_role("tab", name="Three audits").click()
            _wait_text(page, "Audit group and cost")
            page.wait_for_timeout(800)
            _open_summary(page, "Diagnostic audit 2")
            page.wait_for_timeout(500)
            page.get_by_text(
                "Audit result: Audit completed. Document quality FAIL. 2 findings.", exact=True
            ).last.scroll_into_view_if_needed()
            page.wait_for_timeout(300)
            _capture(
                page,
                out_dir,
                manifest,
                f"04-real-rev7-three-audits-diagnostic-0020-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state=(
                    "REAL Revision 7 Three audits: diagnostic 0020 shows Audit execution PASS, "
                    "Document quality FAIL, Findings 2 and revision Approval BLOCKED (not "
                    "'diagnostic audit incomplete')"
                ),
            )
            page.get_by_role("tab", name="Consolidated findings").click()
            _wait_text(page, "Consolidated findings — unique across the three audits")
            page.wait_for_timeout(800)
            _open_summary_last(page, "CF-01")
            page.wait_for_timeout(500)
            page.get_by_text("Sources: Primary (0016-", exact=False).last.scroll_into_view_if_needed()
            page.wait_for_timeout(300)
            _capture(
                page,
                out_dir,
                manifest,
                f"05-real-rev7-consolidated-cf01-sources-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state=(
                    "REAL Revision 7 consolidated findings: CF-01 sources Primary 0016 and "
                    "Diagnostic 2 0020, full description, clause/location and remediation"
                ),
            )
        finally:
            context.close()


def _synthetic_accepted_captures(browser, out_dir, manifest) -> None:
    """Temporary isolated synthetic copy: READY_C accepted (ready for approval)."""
    with tempfile.TemporaryDirectory(prefix="sowsprint-517f-accepted-") as temporary:
        root = pathlib.Path(temporary)
        target = root / "synthetic"
        build_workspace(target, copy_live=False, live_root=FIXTURE)
        create_local_accounts(
            root / "local-auth-credentials.json", root / "local-auth-users.json", ACCOUNTS
        )
        credentials = load_local_account(root / "local-auth-credentials.json")
        port = _free_port()
        log_path = root / "accepted-streamlit.log"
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
            stdout=log,
            stderr=subprocess.STDOUT,
            text=True,
        )
        url = f"http://127.0.0.1:{port}"
        try:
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
                raise RuntimeError("the accepted synthetic fixture server did not become ready")
            for label, width, height in VIEWPORTS:
                context, page = _new_context(browser, width, height)
                try:
                    _login(page, url, credentials)
                    _wait_text(page, "SYNTHETIC TEST STATE")
                    _select_run(page, "Ready for approval C", "Ready for approval")
                    page.wait_for_timeout(800)
                    body = page.inner_text("body")
                    assert "Approve this revision" in body
                    assert page.get_by_role("button", name="Approve this revision").first.is_enabled()
                    page.evaluate("window.scrollTo(0, 0)")
                    _capture(
                        page,
                        out_dir,
                        manifest,
                        f"06-synthetic-accepted-ready-{label}",
                        viewport=label,
                        width=width,
                        height=height,
                        synthetic=True,
                        fixture_state="temporary synthetic copy, READY_C revision_status=accepted",
                        state=(
                            "SYNTHETIC TEST STATE accepted revision C: ready for approval; nothing "
                            "was approved, rejected or provisioned"
                        ),
                    )
                finally:
                    context.close()
        finally:
            process.terminate()
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
            log.close()



def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _audited_synthetic_captures(browser, out_dir, manifest) -> None:
    with tempfile.TemporaryDirectory(prefix="sowsprint-517f-audited-") as temporary:
        root = pathlib.Path(temporary)
        target = root / "synthetic"
        build_workspace(target, copy_live=False, live_root=FIXTURE)
        with sqlite3.connect(target / "runs.db") as connection:
            connection.execute(
                "UPDATE revisions SET status='audited' WHERE run_id=?", (READY_C,)
            )
        create_local_accounts(
            root / "local-auth-credentials.json", root / "local-auth-users.json", ACCOUNTS
        )
        credentials = {
            entry["username"]: entry
            for entry in load_local_accounts(root / "local-auth-credentials.json")
        }
        port = _free_port()
        log_path = root / "audited-streamlit.log"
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
            stdout=log,
            stderr=subprocess.STDOUT,
            text=True,
        )
        url = f"http://127.0.0.1:{port}"
        try:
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
                raise RuntimeError("the audited synthetic fixture server did not become ready")
            for label, width, height in VIEWPORTS:
                context, page = _new_context(browser, width, height)
                try:
                    _login(page, url, credentials["owner"])
                    _wait_text(page, "SYNTHETIC TEST STATE")
                    _select_run(page, "Ready for approval C", "Approval blocked")
                    _wait_text(page, "saved revision row is marked AUDITED")
                    page.wait_for_timeout(800)
                    body = page.inner_text("body")
                    assert "Revision accepted" in body
                    approve = page.get_by_role("button", name="Approve this revision")
                    if approve.count():
                        assert approve.first.is_disabled()
                    page.evaluate("window.scrollTo(0, 0)")
                    _capture(
                        page,
                        out_dir,
                        manifest,
                        f"07-synthetic-audited-blocked-{label}",
                        viewport=label,
                        width=width,
                        height=height,
                        synthetic=True,
                        fixture_state="temporary synthetic copy, READY_C revision_status=audited",
                        state=(
                            "SYNTHETIC TEST STATE audited revision with all other synthetic gates "
                            "passing: approval blocked; Approve disabled; decision not recorded"
                        ),
                    )
                    _open_summary(page, "Approval gate checks")
                    page.wait_for_timeout(500)
                    page.locator("summary").filter(has_text="Approval gate checks").first.scroll_into_view_if_needed()
                    _capture(
                        page,
                        out_dir,
                        manifest,
                        f"08-synthetic-audited-gate-reason-{label}",
                        viewport=label,
                        width=width,
                        height=height,
                        synthetic=True,
                        fixture_state="temporary synthetic copy, READY_C revision_status=audited",
                        state=(
                            "SYNTHETIC TEST STATE audited revision: the approval gate lists the "
                            "revision_status failure requiring an explicitly accepted revision"
                        ),
                    )
                finally:
                    context.close()
        finally:
            process.terminate()
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
            log.close()


def _runtime_url(target: pathlib.Path, explicit: str) -> str:
    if explicit:
        return explicit
    runtime = target / "runtime.json"
    if runtime.exists():
        payload = json.loads(runtime.read_text(encoding="utf-8"))
        if payload.get("url"):
            return str(payload["url"])
    return ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(DEFAULT_ROOT))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--real-url", default="")
    parser.add_argument("--synthetic-url", default="")
    args = parser.parse_args(argv)
    root = pathlib.Path(args.root)
    out_dir = pathlib.Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    real_url = _runtime_url(root / "real", args.real_url)
    if not real_url:
        raise SystemExit("the real Workspace URL is required")
    real_credentials = load_local_account(root / "local-auth-credentials.json")
    manifest: list[dict] = []
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = launch_chromium(playwright)
        try:
            _real_captures(browser, real_url, real_credentials, out_dir, manifest)
            _synthetic_accepted_captures(browser, out_dir, manifest)
            _audited_synthetic_captures(browser, out_dir, manifest)
        finally:
            browser.close()
    payload = {
        "phase": "5.17F Workspace UAT remediation",
        "note": (
            "Real captures of the running Revision 7 Workspace (data/workspace-5.16d/real) and "
            "temporary isolated synthetic copies on loopback ports for the accepted and "
            "audited-but-not-accepted states. No password, token or external "
            "address is included. No real approval, rejection, answer, publication or provisioning "
            "was recorded; no decision form was submitted."
        ),
        "real_url": real_url,
        "screenshots": manifest,
    }
    (out_dir / "screenshot-manifest.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"captured {len(manifest)} screenshots into {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
