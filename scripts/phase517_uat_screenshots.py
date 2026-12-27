#!/usr/bin/env python
"""Capture Phase 5.17 UAT remediation screenshots (real current + frozen Rev6 + synthetic).

The real current Scenario B contour (Revision 7) and the synthetic demo contour are captured from
the running loopback Workspace apps without approving, rejecting, provisioning or answering
anything.  A temporary copy of the frozen PR #445 / a4edd08 Revision 6 snapshot is launched on its
own loopback port to show the exact independent-UAT state: the next-step button, the filtered
question page and the Viewer read-only form.  The temporary copy never touches the repository's
data stores or the tracked fixture.

Screenshots are written under ``docs/fin-509/workspace-5.17-uat/`` with a secret-free manifest.
The local owner credential is read from the mode-600 file and is never printed or written to a
manifest or screenshot.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import socket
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
from sowsprint.workspace.refresh import refresh_real_workspace  # noqa: E402
from sowsprint.workspace.roles import OWNER_DEMO_ROLES  # noqa: E402

DEFAULT_ROOT = ROOT / "data" / "workspace-5.16d"
DEFAULT_OUT = ROOT / "docs" / "fin-509" / "workspace-5.17-uat"
FIXTURE = ROOT / "tests" / "fixtures" / "uat_workspace_516" / "scenario_b_live"
VIEWPORTS = (("desktop", 1440, 1000), ("mobile", 390, 844))
ACCOUNTS = [
    {"username": "owner", "display_name": "Owner Account", "role": OWNER_DEMO_ROLES},
    {"username": "viewer", "display_name": "Viewer Account", "role": "viewer"},
]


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


def _sidebar_link(page, label: str) -> None:
    link = page.locator('[data-testid="stSidebar"] a').filter(has_text=label).first
    link.wait_for(timeout=20000)
    box = link.bounding_box()
    if box is None or box["x"] < 0:
        expand = page.locator('[data-testid="stExpandSidebarButton"]')
        if expand.count():
            expand.first.click()
            page.wait_for_timeout(1000)
    link.click()
    page.wait_for_timeout(4000)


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


def _new_context(browser, width: int, height: int):
    context = browser.new_context(
        viewport={"width": width, "height": height},
        is_mobile=width < 500,
        has_touch=width < 500,
        accept_downloads=True,
    )
    return context, context.new_page()


def _real_ux(browser, url: str, credentials: dict[str, str], out_dir, manifest) -> None:
    for label, width, height in VIEWPORTS:
        context, page = _new_context(browser, width, height)
        try:
            _login(page, url, credentials)
            _wait_text(page, "REAL SCENARIO B REVIEW CONTOUR")
            _wait_text(page, "Next step")
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(800)
            _capture(
                page,
                out_dir,
                manifest,
                f"14-real-uat-first-screen-next-step-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state=(
                    "REAL Scenario B current state (Revision 7): concise headline, clear next step, "
                    "grouped current/demo navigation; no approval or answer was recorded"
                ),
            )
            button = page.get_by_role(
                "button", name=re.compile("Answer .* questions|Open clarification history")
            )
            if button.count():
                button.first.scroll_into_view_if_needed()
                button.first.click()
                _wait_text(page, "Showing clarification questions for this Scenario B case only")
                page.wait_for_timeout(1200)
                page.evaluate("window.scrollTo(0, 0)")
                _capture(
                    page,
                    out_dir,
                    manifest,
                    f"15-real-clarifications-filtered-{label}",
                    viewport=label,
                    width=width,
                    height=height,
                    synthetic=False,
                    state=(
                        "REAL Scenario B clarification page filtered to the current case through "
                        "the next-step button; clause context shown"
                    ),
                )
            _sidebar_link(page, "Cases (demo fixtures)")
            _wait_text(page, "Current Scenario B case")
            page.wait_for_timeout(800)
            _capture(
                page,
                out_dir,
                manifest,
                f"16-real-cases-current-vs-demo-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state=(
                    "REAL Scenario B current case listed first; fictional Northwind demo fixtures "
                    "clearly separated"
                ),
            )
            _sidebar_link(page, "Review & approval (demo fixtures)")
            _wait_text(page, "Current Scenario B case — not a demo fixture")
            page.wait_for_timeout(800)
            _capture(
                page,
                out_dir,
                manifest,
                f"17-real-review-demo-labelled-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state=(
                    "Demo fixture Review & approval page; current Scenario B case shown separately "
                    "and the Northwind demonstration case marked as a demo fixture"
                ),
            )
        finally:
            context.close()


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _start_frozen_server(root: pathlib.Path, target: pathlib.Path) -> tuple[dict, subprocess.Popen, object]:
    port = _free_port()
    log_path = root / "frozen-uat-streamlit.log"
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
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        if process.poll() is not None:
            break
        try:
            with urllib.request.urlopen(url, timeout=5) as response:
                if response.status == 200:
                    return (
                        {"url": url, "log": log, "process": process, "root": root},
                        process,
                        None,
                    )
        except Exception:
            time.sleep(1)
    process.terminate()
    log.close()
    raise RuntimeError("the frozen Revision 6 fixture server did not become ready")


def _frozen_fixture(browser, out_dir, manifest) -> None:
    with tempfile.TemporaryDirectory(prefix="sowsprint-uat-frozen-") as temporary:
        root = pathlib.Path(temporary)
        source = root / "source"
        target = root / "target"
        source.mkdir()
        for name in ("runs.db", "clarifications.db"):
            shutil.copy2(FIXTURE / name, source / name)
        shutil.copytree(FIXTURE / "audit-trail", source / "audit-trail")
        refresh_real_workspace(target, live_root=source)
        create_local_accounts(
            root / "local-auth-credentials.json", root / "local-auth-users.json", ACCOUNTS
        )
        running, process, _ = _start_frozen_server(root, target)
        credentials = {
            entry["username"]: entry
            for entry in load_local_accounts(root / "local-auth-credentials.json")
        }
        try:
            for label, width, height in VIEWPORTS:
                context, page = _new_context(browser, width, height)
                try:
                    _login(page, running["url"], credentials["owner"])
                    _wait_text(page, "REAL SCENARIO B REVIEW CONTOUR")
                    _wait_text(
                        page,
                        "Revision 6. Approval blocked. 5 open questions and 5 findings.",
                    )
                    page.evaluate("window.scrollTo(0, 0)")
                    page.wait_for_timeout(800)
                    _capture(
                        page,
                        out_dir,
                        manifest,
                        f"18-frozen-rev6-uat-first-screen-{label}",
                        viewport=label,
                        width=width,
                        height=height,
                        synthetic=True,
                        frozen_fixture=True,
                        state=(
                            "FROZEN Revision 6 UAT FIXTURE (a4edd08) — temporary isolated copy, "
                            "not the current live store; exact UAT headline and next step"
                        ),
                    )
                    page.get_by_role("button", name="Answer 5 questions").click()
                    _wait_text(page, "Showing clarification questions for this Scenario B case only")
                    _wait_text(page, "Open questions (5)")
                    page.wait_for_timeout(1200)
                    page.evaluate("window.scrollTo(0, 0)")
                    _capture(
                        page,
                        out_dir,
                        manifest,
                        f"19-frozen-rev6-questions-filtered-{label}",
                        viewport=label,
                        width=width,
                        height=height,
                        synthetic=True,
                        frozen_fixture=True,
                        state=(
                            "FROZEN Revision 6 UAT FIXTURE — questions filtered to the current "
                            "case, with clause context and linked P6 questions"
                        ),
                    )
                finally:
                    context.close()
            context, page = _new_context(browser, 1440, 1000)
            try:
                _login(page, running["url"], credentials["viewer"])
                _sidebar_link(page, "Clarifications")
                _wait_text(page, "Viewer role is read-only")
                page.wait_for_timeout(1000)
                page.evaluate("window.scrollTo(0, 0)")
                _capture(
                    page,
                    out_dir,
                    manifest,
                    "20-frozen-rev6-viewer-readonly-clarifications-desktop",
                    viewport="desktop",
                    width=1440,
                    height=1000,
                    synthetic=True,
                    frozen_fixture=True,
                    user_role="viewer",
                    state=(
                        "FROZEN Revision 6 UAT FIXTURE — signed in as Viewer; read-only "
                        "clarifications, no save form"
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
            running["log"].close()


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
    args = parser.parse_args(argv)
    root = pathlib.Path(args.root)
    out_dir = pathlib.Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    real_url = _runtime_url(root / "real", args.real_url)
    if not real_url:
        raise SystemExit("the real Workspace URL is not available")
    credentials = load_local_account(root / "local-auth-credentials.json")
    manifest: list[dict] = []
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = launch_chromium(playwright)
        try:
            _real_ux(browser, real_url, credentials, out_dir, manifest)
            _frozen_fixture(browser, out_dir, manifest)
        finally:
            browser.close()
    payload = {
        "phase": "5.17 UAT remediation",
        "note": (
            "Real captures of the running Workspace current Revision 7, plus a temporary isolated "
            "copy of the frozen PR #445 / a4edd08 Revision 6 UAT fixture, labelled as such. "
            "Synthetic/frozen screenshots are test states, not real approval, publication or legal "
            "advice. No password, token or private infrastructure address is included. No real "
            "approval, answer, publication or provisioning was recorded by this script."
        ),
        "real_url": real_url,
        "screenshots": manifest,
    }
    (out_dir / "screenshot-manifest-ux.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"captured {len(manifest)} UAT remediation screenshots under {out_dir}")
    for item in manifest:
        print(f"  {item['file']}")
    print("no secret was printed or written to the manifest")


if __name__ == "__main__":
    raise SystemExit(main())
