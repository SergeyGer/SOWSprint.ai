#!/usr/bin/env python
"""Capture real screenshots of the running Phase 5.15C Workspace (synthetic isolated state).

The script connects to the Streamlit server launched by ``scripts/phase515c_workspace_launch.py``, signs
in with the local synthetic account (the password is read from the permission-restricted file and never
printed), and exercises the labelled synthetic states: blocked/corrections, awaiting clarification,
review required, audit incomplete, ready-for-approval controls, a human rejection (changes requested), an
approval awaiting provisioning confirmation, and the copied real Revision 4 which is left undecided.

It writes PNGs to ``docs/fin-509/workspace-5.15/``.  The exact URL, launch command and login instructions
are in ``docs/fin-509/phase5.15c-workspace-report.md``.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.workspace.browser import launch_chromium  # noqa: E402
from sowsprint.workspace.local_auth import load_local_account  # noqa: E402
from sowsprint.workspace.synthetic import (  # noqa: E402
    AUDIT_INCOMPLETE,
    CLARIFICATION,
    CORRECTIONS,
    READY_A,
    READY_B,
    READY_C,
    REVIEW_REQUIRED,
    reset_synthetic_decisions,
    synthetic_run_title,
)

DEFAULT_TARGET = ROOT / "data" / "workspace-5.15c"
DEFAULT_OUT = ROOT / "docs" / "fin-509" / "workspace-5.15"


def _wait_text(page, text: str, timeout: int = 30000) -> None:
    page.wait_for_function(
        "(text) => document.body && document.body.innerText.includes(text)",
        arg=text,
        timeout=timeout,
    )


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
    raise RuntimeError("the run selector did not open")


def _select_run(page, title_fragment: str, expected_status: str) -> None:
    _open_run_options(page)
    option = page.get_by_role("option").filter(has_text=title_fragment).first
    option.wait_for(timeout=15000)
    option.scroll_into_view_if_needed()
    option.click()
    page.wait_for_timeout(3000)
    if expected_status:
        _wait_text(page, expected_status)


def _screenshot(page, out_dir: pathlib.Path, name: str, *, scroll_top: bool = True) -> pathlib.Path:
    if scroll_top:
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(400)
    path = out_dir / name
    page.screenshot(path=str(path), full_page=True)
    return path


def _login(page, url: str, credentials: dict[str, str]) -> None:
    page.goto(url.rstrip("/") + "/Run_Approval", wait_until="load", timeout=120000)
    page.wait_for_timeout(5000)
    _wait_text(page, "Sign in to review")
    page.get_by_label("Username").fill(credentials["username"])
    page.get_by_label("Password").first.fill(credentials["password"])
    page.get_by_role("button", name="Sign in").click()
    page.wait_for_timeout(5000)
    _wait_text(page, "Workspace review & approval")
    _wait_text(page, "Run")
    # Signed-in identity is shown; the login form must be gone.
    if page.get_by_role("button", name="Sign in").count():
        raise RuntimeError("sign-in did not complete")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="")
    parser.add_argument("--target", default=str(DEFAULT_TARGET))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument(
        "--no-reset",
        action="store_true",
        help="do not clear synthetic decisions (the copied real rows are never touched either way)",
    )
    args = parser.parse_args(argv)
    target = pathlib.Path(args.target)
    out_dir = pathlib.Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    runtime_path = target / "runtime.json"
    runtime = json.loads(runtime_path.read_text(encoding="utf-8")) if runtime_path.exists() else {}
    url = args.url or str(runtime.get("url") or "")
    if not url:
        raise SystemExit("no --url and no runtime.json with a url")
    credentials = load_local_account(target / "local-auth-credentials.json")
    if not args.no_reset:
        removed = reset_synthetic_decisions(target)
        print(f"reset synthetic decisions: {removed}")

    with urllib.request.urlopen(url, timeout=30) as response:
        if response.status != 200:
            raise SystemExit(f"Workspace URL returned HTTP {response.status}")
        print(f"HTTP {response.status} from {url}")

    from playwright.sync_api import sync_playwright

    captured: list[str] = []
    with sync_playwright() as playwright:
        browser = launch_chromium(playwright)
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        _login(page, url, credentials)

        # (a) negative/blocked: Candidate Acceptance accepted but document quality FAIL.
        _select_run(page, synthetic_run_title(CORRECTIONS), "Corrections applied — issues remain")
        captured.append(
            str(_screenshot(page, out_dir, "01-blocked-corrections-applied-issues-remain.png"))
        )

        # (b) Awaiting clarification (synthetic open request).
        _select_run(page, synthetic_run_title(CLARIFICATION), "Awaiting clarification")
        captured.append(str(_screenshot(page, out_dir, "02-awaiting-clarification.png")))

        # Review required: candidate rejected, findings remain.
        _select_run(page, synthetic_run_title(REVIEW_REQUIRED), "Review required")
        captured.append(str(_screenshot(page, out_dir, "03-review-required-blocked.png")))

        # Audit execution incomplete; approval blocked.
        _select_run(page, synthetic_run_title(AUDIT_INCOMPLETE), "Audit execution is INCOMPLETE")
        captured.append(
            str(_screenshot(page, out_dir, "04-audit-execution-incomplete-blocked.png"))
        )

        # (c) Ready for approval with Approve and Reject controls.  READY_C stays undecided.
        _select_run(page, synthetic_run_title(READY_C), "Ready for approval")
        if not page.get_by_role("button", name="Approve this revision").is_enabled():
            raise RuntimeError("Ready-for-approval fixture does not enable the Approve action")
        captured.append(
            str(_screenshot(page, out_dir, "05-ready-for-approval-status.png"))
        )
        approve = page.get_by_role("button", name="Approve this revision")
        approve.scroll_into_view_if_needed()
        page.wait_for_timeout(800)
        captured.append(
            str(
                _screenshot(
                    page,
                    out_dir,
                    "05b-ready-for-approval-approve-reject-controls.png",
                    scroll_top=False,
                )
            )
        )

        # (d) Changes requested — reject READY_B with a required reason.
        _select_run(page, synthetic_run_title(READY_B), "Ready for approval")
        page.get_by_label("Reason for requesting changes (required)").fill(
            "SYNTHETIC TEST STATE — example reviewer reason: align the synthetic payment clause."
        )
        page.get_by_role("button", name="Request changes").click()
        page.wait_for_timeout(4000)
        _wait_text(page, "Changes requested")
        captured.append(str(_screenshot(page, out_dir, "06-changes-requested.png")))

        # Approved, with the separate Awaiting provisioning confirmation state.
        _select_run(page, synthetic_run_title(READY_A), "Ready for approval")
        page.get_by_role("button", name="Approve this revision").click()
        page.wait_for_timeout(4000)
        _wait_text(page, "Approved")
        _wait_text(page, "Awaiting provisioning confirmation")
        captured.append(
            str(_screenshot(page, out_dir, "07-approved-awaiting-provisioning-confirmation.png"))
        )

        # The explicit separate provisioning confirmation (local ledger only; no external call).
        page.get_by_label("Destinations (local recording only; nothing is sent)").click()
        page.wait_for_timeout(500)
        page.get_by_role("option", name="Jira").click()
        page.wait_for_timeout(500)
        page.get_by_text(
            "I explicitly confirm provisioning for this exact revision and snapshot digest.", exact=True
        ).click()
        page.wait_for_timeout(500)
        page.get_by_role("button", name="Confirm provisioning").click()
        page.wait_for_timeout(4000)
        _wait_text(page, "Provisioning confirmed for this revision")
        captured.append(
            str(_screenshot(page, out_dir, "08-provisioning-confirmed-no-external-writes.png"))
        )

        # The copied real Scenario B Revision 4: negative and deliberately left undecided.  Select by
        # its title without relying on a synthetic state.  No approval/rejection is recorded here.
        page.wait_for_timeout(1500)
        _open_run_options(page)
        option = page.get_by_role("option").filter(has_text="Scenario B Synthetic Customer").first
        option.wait_for(timeout=15000)
        option.scroll_into_view_if_needed()
        option.click()
        page.wait_for_timeout(4000)
        _wait_text(page, "Awaiting clarification")
        if page.get_by_text("Approved by", exact=False).count():
            raise RuntimeError("the copied real Revision 4 unexpectedly shows an approval")
        captured.append(
            str(_screenshot(page, out_dir, "09-real-revision-4-copy-negative-undecided.png"))
        )
        browser.close()
    for path in captured:
        print(f"screenshot: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
