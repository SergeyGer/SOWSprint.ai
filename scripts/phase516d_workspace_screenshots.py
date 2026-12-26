#!/usr/bin/env python
"""Capture real desktop and 390 px mobile screenshots of the Phase 5.16D Workspace.

Two running servers are used:

* the real Scenario B review contour (isolated read-only copy; this script never approves or rejects
  the real document);
* the synthetic demo contour (clearly labelled ``SYNTHETIC TEST STATE``), where approve / request
  changes / awaiting-provisioning screenshots are produced with local test decisions only.

The owner password is read from the mode-600 local credentials file and never printed, saved into a
screenshot, or included in the manifest.  Screenshots are written under
``docs/fin-509/workspace-5.16/`` and a secret-free manifest is written beside them.

Usage::

    .venv/bin/python scripts/phase516d_workspace_screenshots.py
    .venv/bin/python scripts/phase516d_workspace_screenshots.py --skip-synthetic
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.workspace.browser import launch_chromium  # noqa: E402
from sowsprint.workspace.local_auth import load_local_account  # noqa: E402
from sowsprint.workspace.synthetic import (  # noqa: E402
    READY_C,
    READY_D,
    reset_synthetic_decisions,
)

DEFAULT_ROOT = ROOT / "data" / "workspace-5.16d"
DEFAULT_OUT = ROOT / "docs" / "fin-509" / "workspace-5.16"
VIEWPORTS = (("desktop", 1440, 1000), ("mobile", 390, 844))


def _wait_text(page, text: str, timeout: int = 30000) -> None:
    page.wait_for_function(
        "(text) => document.body && document.body.innerText.includes(text)",
        arg=text,
        timeout=timeout,
    )


def _scroll_to(page, text: str) -> None:
    locator = page.get_by_text(text, exact=False).first
    locator.scroll_into_view_if_needed(timeout=20000)
    page.wait_for_timeout(700)


def _login(page, url: str, credentials: dict[str, str]) -> None:
    page.goto(url.rstrip("/") + "/Run_Approval", wait_until="load", timeout=120000)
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
    raise RuntimeError("the Run selector did not open")


def _select_run(page, title_fragment: str, expected_text: str) -> None:
    _open_run_options(page)
    option = page.get_by_role("option").filter(has_text=title_fragment).first
    option.wait_for(timeout=15000)
    option.scroll_into_view_if_needed()
    option.click()
    page.wait_for_timeout(3000)
    if expected_text:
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


def _verify_download(page, label: str, *, minimum: int, starts: bytes) -> dict[str, object]:
    with page.expect_download(timeout=60000) as info:
        page.get_by_role("button", name=label).click()
    download = info.value
    path = download.path()
    payload = pathlib.Path(path).read_bytes()
    if not payload.startswith(starts) or len(payload) < minimum:
        raise AssertionError(f"{label} did not produce the expected document")
    return {
        "label": label,
        "suggested_filename": download.suggested_filename,
        "bytes": len(payload),
    }


def _real_contour(
    browser, url: str, credentials: dict[str, str], out_dir: pathlib.Path, manifest: list[dict]
) -> list[dict]:
    downloads: list[dict] = []
    for label, width, height in VIEWPORTS:
        context = browser.new_context(
            viewport={"width": width, "height": height},
            is_mobile=width < 500,
            has_touch=width < 500,
            accept_downloads=True,
        )
        page = context.new_page()
        try:
            _login(page, url, credentials)
            _wait_text(page, "REAL SCENARIO B REVIEW CONTOUR")
            _scroll_to(page, "Workspace review & approval")
            _capture(
                page,
                out_dir,
                manifest,
                f"01-real-current-state-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state="current real Scenario B state (not approved)",
            )
            # Publication-eligibility handoff with the mandatory audit-trail integrity result.
            page.get_by_text("Publication eligibility — offline handoff gate", exact=False).click()
            page.wait_for_timeout(1200)
            _wait_text(page, "Audit-trail integrity:")
            _scroll_to(page, "Audit-trail integrity:")
            _capture(
                page,
                out_dir,
                manifest,
                f"02-real-publication-eligibility-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state="publication eligibility and audit-trail integrity (not eligible)",
            )
            page.get_by_role("tab", name="Full SOW").click()
            _wait_text(page, "Full Statement of Work")
            _scroll_to(page, "Full Statement of Work")
            _capture(
                page,
                out_dir,
                manifest,
                f"03-real-full-sow-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state="full SOW open in the Workspace",
            )
            page.get_by_role("tab", name="Review & decision").click()
            page.wait_for_timeout(1500)
            _scroll_to(page, "Downloads")
            _capture(
                page,
                out_dir,
                manifest,
                f"04-real-downloads-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state="contract PDF and separate review-report download controls",
            )
            downloads.append(
                {
                    "viewport": label,
                    "contract": _verify_download(
                        page, "Download contract PDF", minimum=10_000, starts=b"%PDF-"
                    ),
                    "review_report": _verify_download(
                        page, "Download review report — PDF", minimum=1_000, starts=b"%PDF-"
                    ),
                }
            )
            _scroll_to(page, "Clarification requests")
            _capture(
                page,
                out_dir,
                manifest,
                f"05-real-findings-clarifications-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state="current real findings and clarification requests",
            )
            page.get_by_role("tab", name="Revision history & diffs").click()
            _wait_text(page, "Diff between revisions")
            _scroll_to(page, "Diff between revisions")
            _capture(
                page,
                out_dir,
                manifest,
                f"06-real-revision-history-diff-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state="revision history and canonical revision diff",
            )
        finally:
            context.close()
    return downloads


def _synthetic_contour(
    browser,
    url: str,
    credentials: dict[str, str],
    target: pathlib.Path,
    out_dir: pathlib.Path,
    manifest: list[dict],
) -> None:
    actor = credentials["username"]
    for label, width, height in VIEWPORTS:
        # Only the two fixture runs used for the demo screenshots are reset; the migrated READY_A /
        # READY_B decision history in the synthetic contour is preserved.
        reset_synthetic_decisions(target, run_ids=(READY_C, READY_D))
        context = browser.new_context(
            viewport={"width": width, "height": height},
            is_mobile=width < 500,
            has_touch=width < 500,
            accept_downloads=True,
        )
        page = context.new_page()
        try:
            _login(page, url, credentials)
            _wait_text(page, "SYNTHETIC TEST STATE")
            _select_run(page, "Ready for approval C", "Ready for approval")
            _scroll_to(page, "Approve this revision")
            _capture(
                page,
                out_dir,
                manifest,
                f"07-synthetic-approve-request-controls-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=True,
                state="SYNTHETIC TEST STATE — approve and request-changes controls",
            )
            page.get_by_role("button", name="Approve this revision").click()
            _wait_text(page, "Confirm provisioning")
            _wait_text(page, "Awaiting provisioning confirmation")
            _scroll_to(page, "Awaiting provisioning confirmation")
            _capture(
                page,
                out_dir,
                manifest,
                f"08-synthetic-approved-awaiting-provisioning-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=True,
                state="SYNTHETIC TEST STATE — human approval recorded; awaiting separate provisioning confirmation",
            )
            _select_run(page, "Ready for approval D", "Ready for approval")
            page.get_by_label("Reason for requesting changes (required)").fill(
                "SYNTHETIC TEST STATE — example reviewer reason: align the synthetic payment clause."
            )
            page.get_by_role("button", name="Request changes").click()
            _wait_text(page, f"Changes requested by {actor}")
            _scroll_to(page, f"Changes requested by {actor}")
            _capture(
                page,
                out_dir,
                manifest,
                f"09-synthetic-changes-requested-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=True,
                state="SYNTHETIC TEST STATE — human Request changes recorded with reason",
            )
        finally:
            context.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(DEFAULT_ROOT))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--real-url", default="")
    parser.add_argument("--synthetic-url", default="")
    parser.add_argument("--skip-real", action="store_true")
    parser.add_argument("--skip-synthetic", action="store_true")
    args = parser.parse_args(argv)
    root = pathlib.Path(args.root)
    out_dir = pathlib.Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    real_target = root / "real"
    synthetic_target = root / "synthetic"

    def runtime_url(target: pathlib.Path, explicit: str) -> str:
        if explicit:
            return explicit
        runtime = target / "runtime.json"
        if runtime.exists():
            payload = json.loads(runtime.read_text(encoding="utf-8"))
            if payload.get("url"):
                return str(payload["url"])
        return ""

    real_url = runtime_url(real_target, args.real_url)
    synthetic_url = runtime_url(synthetic_target, args.synthetic_url)
    credentials = load_local_account(root / "local-auth-credentials.json")
    manifest: list[dict] = []
    downloads: list[dict] = []
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = launch_chromium(playwright)
        try:
            if not args.skip_real:
                if not real_url:
                    raise SystemExit("the real Workspace URL is not available")
                downloads = _real_contour(browser, real_url, credentials, out_dir, manifest)
            if not args.skip_synthetic:
                if not synthetic_url:
                    raise SystemExit("the synthetic Workspace URL is not available")
                _synthetic_contour(
                    browser, synthetic_url, credentials, synthetic_target, out_dir, manifest
                )
        finally:
            browser.close()
    payload = {
        "phase": "5.16D",
        "note": (
            "Real captures of the running Workspace. Synthetic screenshots are labelled "
            "SYNTHETIC TEST STATE; they are test fixtures, not a real approval, publication or "
            "legal opinion. No password, hash or token is included."
        ),
        "real_url": real_url,
        "synthetic_url": synthetic_url,
        "screenshots": manifest,
        "download_verification": downloads,
    }
    (out_dir / "screenshot-manifest.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"captured {len(manifest)} screenshots under {out_dir}")
    for item in manifest:
        print(f"  {item['file']}")
    for item in downloads:
        print(
            f"downloads at {item['viewport']}: "
            f"{item['contract']['suggested_filename']} ({item['contract']['bytes']} bytes), "
            f"{item['review_report']['suggested_filename']} ({item['review_report']['bytes']} bytes)"
        )
    print("no secret was printed or written to the manifest")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
