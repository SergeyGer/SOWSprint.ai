#!/usr/bin/env python
"""Capture Phase 5.17E Workspace screenshots (real Rev7 state + synthetic test states).

The real Scenario B review contour is captured without approving, rejecting or provisioning the
document.  Synthetic screenshots are clearly labelled ``SYNTHETIC TEST STATE`` and only use the
synthetic demo contour; no real decision, publication or external write is made.

Screenshots are written under ``docs/fin-509/workspace-5.17/`` with a secret-free manifest.  The
owner password is read from the mode-600 local credentials file and never printed or recorded.
"""

from __future__ import annotations

import argparse
import io
import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.workspace.browser import launch_chromium  # noqa: E402
from sowsprint.workspace.local_auth import load_local_account  # noqa: E402

DEFAULT_ROOT = ROOT / "data" / "workspace-5.16d"
DEFAULT_OUT = ROOT / "docs" / "fin-509" / "workspace-5.17"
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


def _scroll_summary(page, text: str) -> None:
    summary = page.locator("summary").filter(has_text=text).first
    summary.scroll_into_view_if_needed(timeout=20000)
    page.wait_for_timeout(600)


def _scroll_summary_top(page, text: str) -> None:
    summary = page.locator("summary").filter(has_text=text).first
    summary.wait_for(timeout=20000)
    summary.evaluate(
        "(el) => { el.scrollIntoView({block: 'start'}); window.scrollBy(0, -95); }"
    )
    page.wait_for_timeout(700)


def _login(page, url: str, credentials: dict[str, str]) -> None:
    page.goto(url.rstrip("/") + "/Run_Approval", wait_until="load", timeout=120000)
    page.wait_for_timeout(4000)
    _wait_text(page, "Sign in to review")
    page.get_by_label("Username").fill(credentials["username"])
    page.get_by_label("Password").first.fill(credentials["password"])
    page.get_by_role("button", name="Sign in").click()
    page.wait_for_timeout(6000)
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
    page.wait_for_timeout(3500)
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


def _verify_contract_word(page, revision_label: str) -> dict[str, Any]:
    from docx import Document

    with page.expect_download(timeout=60000) as info:
        page.get_by_role("button", name="Download contract Word").click()
    download = info.value
    payload = pathlib.Path(download.path()).read_bytes()
    if not payload.startswith(b"PK") or len(payload) < 10_000:
        raise AssertionError("the contract Word download did not produce a real DOCX")
    word = Document(io.BytesIO(payload))
    text = "\n".join(paragraph.text for paragraph in word.paragraphs)
    if f"User-facing Workspace revision: {revision_label}" not in text:
        raise AssertionError("the contract Word file has no matching Workspace revision label")
    if not ("clauses" in text.lower() or "Clause" in text):
        raise AssertionError("the contract Word file has no contract clauses")
    return {
        "label": "Download contract Word",
        "suggested_filename": download.suggested_filename,
        "bytes": len(payload),
        "paragraphs": len(word.paragraphs),
        "has_revision_label": True,
        "revision_label": revision_label,
    }


def _real_contour(
    browser,
    url: str,
    credentials: dict[str, str],
    target: pathlib.Path,
    out_dir: pathlib.Path,
    manifest: list[dict],
) -> list[dict]:
    meta = json.loads((target / "workspace-meta.json").read_text(encoding="utf-8"))
    latest = int(meta["latest_revision"])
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
            _wait_text(page, f"Revision {latest}")
            page.wait_for_timeout(1000)
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(800)
            _capture(
                page,
                out_dir,
                manifest,
                f"01-real-current-state-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state="real current Scenario B state, primary/diagnostic separation and server gate",
            )

            page.get_by_role("tab", name="Three audits").click()
            _wait_text(page, "Three audits — primary and diagnostics")
            _scroll_to(page, "Audit group and cost")
            _capture(
                page,
                out_dir,
                manifest,
                f"02-real-three-audits-overview-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state="three-audit group: primary and both diagnostics, roles, verdicts and cost",
            )
            _scroll_summary_top(page, "Primary audit")
            _capture(
                page,
                out_dir,
                manifest,
                f"02b-real-primary-audit-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state="primary audit (entry 0016) opened separately with raw/calibrated/deterministic verdicts and its finding",
            )
            diagnostic = page.locator("summary").filter(has_text="Diagnostic audit 1").first
            if diagnostic.count():
                diagnostic.click()
                page.wait_for_timeout(900)
                _scroll_summary_top(page, "Diagnostic audit 1")
                _capture(
                    page,
                    out_dir,
                    manifest,
                    f"03-real-diagnostic-audit-1-{label}",
                    viewport=label,
                    width=width,
                    height=height,
                    synthetic=False,
                    state="diagnostic audit 1 opened separately with raw/calibrated/deterministic verdicts and findings",
                )
                diagnostic2 = page.locator("summary").filter(has_text="Diagnostic audit 2").first
                if diagnostic2.count():
                    diagnostic2.click()
                    page.wait_for_timeout(900)
                    _scroll_summary_top(page, "Diagnostic audit 2")
                    _capture(
                        page,
                        out_dir,
                        manifest,
                        f"03b-real-diagnostic-audit-2-{label}",
                        viewport=label,
                        width=width,
                        height=height,
                        synthetic=False,
                        state="diagnostic audit 2 opened separately with its own verdicts and findings",
                    )

            page.get_by_role("tab", name="Consolidated findings").click()
            _wait_text(page, "Consolidated findings")
            _scroll_to(page, "CF-01")
            _capture(
                page,
                out_dir,
                manifest,
                f"04-real-consolidated-findings-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state="consolidated findings table with IDs, sources, severity, classification and per-audit occurrence",
            )

            page.get_by_role("tab", name="Checks & dry-run plan").click()
            _wait_text(page, "Mandatory checks — status dashboard")
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(700)
            _capture(
                page,
                out_dir,
                manifest,
                f"05-real-checks-dashboard-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state="mandatory-check dashboard (deterministic, semantic, audit trail, commercial, PDF/Word, server gate)",
            )
            _scroll_to(page, "Jira/Notion dry-run plan — preliminary")
            _capture(
                page,
                out_dir,
                manifest,
                f"06-real-jira-notion-plan-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state="Jira/Notion dry-run plan bound to the exact final revision digest",
            )

            page.get_by_role("tab", name="Review & decision").click()
            page.wait_for_timeout(1500)
            _scroll_to(page, "Downloads")
            _capture(
                page,
                out_dir,
                manifest,
                f"07-real-downloads-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state="contract PDF and Word plus separate review-report download controls",
            )
            with page.expect_download(timeout=60000) as info:
                page.get_by_role("button", name="Download contract PDF").click()
            contract_pdf = info.value
            contract_pdf_bytes = pathlib.Path(contract_pdf.path()).read_bytes()
            if not contract_pdf_bytes.startswith(b"%PDF-") or len(contract_pdf_bytes) < 10_000:
                raise AssertionError("the contract PDF download did not produce a real PDF")
            word_check = _verify_contract_word(page, f"Revision {latest}")
            with page.expect_download(timeout=60000) as info:
                page.get_by_role("button", name="Download review report — PDF").click()
            review = info.value
            review_bytes = pathlib.Path(review.path()).read_bytes()
            if not review_bytes.startswith(b"%PDF-") or len(review_bytes) < 1_000:
                raise AssertionError("the review report PDF download did not produce a real PDF")
            downloads.append(
                {
                    "viewport": label,
                    "contract_pdf": {
                        "suggested_filename": contract_pdf.suggested_filename,
                        "bytes": len(contract_pdf_bytes),
                    },
                    "contract_word": word_check,
                    "review_report_pdf": {
                        "suggested_filename": review.suggested_filename,
                        "bytes": len(review_bytes),
                    },
                }
            )

            _scroll_to(page, "Clarification question/answer history")
            _capture(
                page,
                out_dir,
                manifest,
                f"08-real-clarification-history-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state="clarification question/answer history with decision mapping",
            )
            closed_summary = page.locator("summary").filter(
                has_text="Answered / closed requests"
            ).first
            if closed_summary.count():
                closed_summary.click()
                page.wait_for_timeout(900)
                _scroll_summary(page, "Answered / closed requests")
                question = page.get_by_text("Question:", exact=False).first
                question.scroll_into_view_if_needed(timeout=20000)
                page.wait_for_timeout(700)
                _capture(
                    page,
                    out_dir,
                    manifest,
                    f"08b-real-clarification-closed-history-{label}",
                    viewport=label,
                    width=width,
                    height=height,
                    synthetic=False,
                    state="all closed clarification questions and answers, origin and decision mapping",
                )

            page.get_by_role("tab", name="Revision history & diffs").click()
            _wait_text(page, "Diff between revisions")
            latest_button = page.get_by_role(
                "button", name=f"Show Revision {latest - 1} → Revision {latest}", exact=True
            )
            latest_button.scroll_into_view_if_needed()
            latest_button.click()
            page.get_by_role(
                "heading", name=f"Revision {latest - 1} → Revision {latest}", exact=True
            ).wait_for(timeout=30000)
            page.wait_for_timeout(500)
            _scroll_to(page, "Diff between revisions")
            _capture(
                page,
                out_dir,
                manifest,
                f"09-real-diff-latest-pair-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state=f"canonical revision diff Revision {latest - 1} → Revision {latest}",
            )
            first_button = page.get_by_role(
                "button", name=f"Show Revision 1 → Revision {latest}", exact=True
            )
            first_button.scroll_into_view_if_needed()
            first_button.click()
            page.get_by_role(
                "heading", name=f"Revision 1 → Revision {latest}", exact=True
            ).wait_for(timeout=30000)
            page.wait_for_timeout(500)
            _scroll_to(page, "Diff between revisions")
            _capture(
                page,
                out_dir,
                manifest,
                f"10-real-diff-first-to-latest-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=False,
                state=f"canonical revision diff Revision 1 → Revision {latest}",
            )
        finally:
            context.close()
    return downloads


def _synthetic_contour(
    browser,
    url: str,
    credentials: dict[str, str],
    out_dir: pathlib.Path,
    manifest: list[dict],
) -> None:
    # The synthetic contour's own decision/provisioning history is preserved; these captures read
    # the existing clearly-labelled fixture states rather than deleting any test decision.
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
            _wait_text(page, "SYNTHETIC TEST STATE")
            _select_run(page, "Ready for approval A", "Provisioning confirmed")
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(800)
            _capture(
                page,
                out_dir,
                manifest,
                f"11-synthetic-positive-approved-provisioned-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=True,
                state="SYNTHETIC TEST STATE — positive: synthetic approval and separate provisioning confirmation recorded; not a real approval",
            )

            _select_run(page, "Review required (candidate rejected", "Review required")
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(700)
            _capture(
                page,
                out_dir,
                manifest,
                f"12-synthetic-negative-review-required-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=True,
                state="SYNTHETIC TEST STATE — negative: primary audit failure, approval blocked",
            )

            _select_run(page, "Awaiting clarification", "Awaiting clarification")
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(700)
            _capture(
                page,
                out_dir,
                manifest,
                f"13-synthetic-negative-awaiting-clarification-{label}",
                viewport=label,
                width=width,
                height=height,
                synthetic=True,
                state="SYNTHETIC TEST STATE — negative: open clarification, approval blocked",
            )
        finally:
            context.close()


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
    parser.add_argument("--skip-real", action="store_true")
    parser.add_argument("--skip-synthetic", action="store_true")
    args = parser.parse_args(argv)
    root = pathlib.Path(args.root)
    out_dir = pathlib.Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    real_target = root / "real"
    synthetic_target = root / "synthetic"
    real_url = _runtime_url(real_target, args.real_url)
    synthetic_url = _runtime_url(synthetic_target, args.synthetic_url)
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
                downloads = _real_contour(
                    browser, real_url, credentials, real_target, out_dir, manifest
                )
            if not args.skip_synthetic:
                if not synthetic_url:
                    raise SystemExit("the synthetic Workspace URL is not available")
                _synthetic_contour(browser, synthetic_url, credentials, out_dir, manifest)
        finally:
            browser.close()
    payload = {
        "phase": "5.17E",
        "note": (
            "Real captures of the running Workspace. Synthetic screenshots are labelled "
            "SYNTHETIC TEST STATE; they are test fixtures, not a real approval, publication or "
            "legal opinion. No password, token, VPS address or private infrastructure detail is "
            "included. No real approval, publication or provisioning was recorded by this script."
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
            f"{item['contract_pdf']['suggested_filename']} ({item['contract_pdf']['bytes']} bytes), "
            f"{item['contract_word']['suggested_filename']} ({item['contract_word']['bytes']} bytes), "
            f"{item['review_report_pdf']['suggested_filename']} "
            f"({item['review_report_pdf']['bytes']} bytes)"
        )
    print("no secret was printed or written to the manifest")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
