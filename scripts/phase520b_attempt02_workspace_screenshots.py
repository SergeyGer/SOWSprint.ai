#!/usr/bin/env python
"""Capture Attempt 02 Workspace screenshots (real contour, desktop and 390 px).

Read-only navigation of the already-running real Workspace.  The script logs in with the local
owner account, never prints the credentials, makes no approval/rejection/provisioning action and
downloads the contract PDF/Word plus the separate review report only to verify content.

Usage::

    .venv/bin/python scripts/phase520b_attempt02_workspace_screenshots.py \
        --url http://127.0.0.1:8517
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.workspace.browser import launch_chromium  # noqa: E402
from sowsprint.workspace.local_auth import load_local_accounts  # noqa: E402

DEFAULT_OUT = ROOT / "docs" / "fin-509" / "workspace-5.20b-attempt02"
DEFAULT_CREDENTIALS = ROOT / "data" / "workspace-5.16d" / "local-auth-credentials.json"
VIEWPORTS = (("desktop", 1440, 1000), ("mobile", 390, 844))


def _wait_text(page, text: str, timeout: int = 30000) -> None:
    page.wait_for_function(
        "(text) => document.body && document.body.innerText.includes(text)",
        arg=text,
        timeout=timeout,
    )


def _scroll_text(page, text: str, *, top: bool = False) -> None:
    locator = page.get_by_text(text, exact=False).first
    locator.wait_for(timeout=30000)
    locator.scroll_into_view_if_needed(timeout=20000)
    if top:
        locator.evaluate(
            "(el) => { el.scrollIntoView({block: 'start'}); window.scrollBy(0, -110); }"
        )
    page.wait_for_timeout(900)


def _open_tab(page, name: str, expected: str) -> None:
    page.get_by_role("tab", name=name).click()
    _wait_text(page, expected)
    page.wait_for_timeout(1100)


def _login(page, url: str, credentials: dict[str, str]) -> None:
    page.goto(url.rstrip("/") + "/Run_Approval", wait_until="load", timeout=120000)
    page.wait_for_timeout(4000)
    _wait_text(page, "Sign in to review")
    page.get_by_label("Username").fill(credentials["username"])
    page.get_by_label("Password").first.fill(credentials["password"])
    page.get_by_role("button", name="Sign in").click()
    page.wait_for_timeout(6000)
    _wait_text(page, "Signed in as")


def _capture(page, out_dir: pathlib.Path, manifest: list[dict[str, Any]], name: str, **meta) -> None:
    path = out_dir / f"{name}.png"
    page.screenshot(path=str(path), full_page=False)
    manifest.append(
        {
            "file": str(path.relative_to(ROOT)),
            "name": name,
            **meta,
        }
    )


def _no_overflow(page, width: int, label: str) -> dict[str, Any]:
    dimensions = page.evaluate(
        "() => ({scroll: document.documentElement.scrollWidth, "
        "client: document.documentElement.clientWidth})"
    )
    if dimensions["client"] != width or dimensions["scroll"] > dimensions["client"] + 1:
        raise AssertionError(f"horizontal overflow at {label}: {dimensions}")
    return dimensions


def _pdf_text(payload: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(payload))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _contract_checks(page) -> dict[str, Any]:
    checks: dict[str, Any] = {}
    with page.expect_download(timeout=60000) as info:
        page.get_by_role("button", name="Download contract PDF").click()
    pdf = pathlib.Path(info.value.path()).read_bytes()
    text = _pdf_text(pdf)
    if not pdf.startswith(b"%PDF-") or "Revision 9" not in text:
        raise AssertionError("contract PDF is not Revision 9")
    if "REJECTED" not in text.upper() and "REVIEW REQUIRED" not in text.upper():
        raise AssertionError("contract PDF does not carry a rejected/review-required status note")
    checks["contract_pdf"] = {
        "bytes": len(pdf),
        "sha256": hashlib.sha256(pdf).hexdigest(),
        "contains_revision_9": True,
        "contains_review_required": "REVIEW REQUIRED" in text.upper(),
        "contains_rejected": "REJECTED" in text.upper(),
    }
    with page.expect_download(timeout=60000) as info:
        page.get_by_role("button", name="Download contract Word").click()
    word = pathlib.Path(info.value.path()).read_bytes()
    from docx import Document

    document = Document(io.BytesIO(word))
    word_text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    if "Revision 9" not in word_text:
        raise AssertionError("contract Word is not Revision 9")
    checks["contract_word"] = {
        "bytes": len(word),
        "sha256": hashlib.sha256(word).hexdigest(),
        "paragraphs": len(document.paragraphs),
        "contains_revision_9": True,
    }
    with page.expect_download(timeout=60000) as info:
        page.get_by_role("button", name="Download review report — PDF").click()
    review = pathlib.Path(info.value.path()).read_bytes()
    review_text = _pdf_text(review)
    if "Audit attempt history" not in review_text:
        raise AssertionError("review report does not list the audit attempt history")
    if "Attempt 01" not in review_text or "Attempt 02" not in review_text:
        raise AssertionError("review report does not show both attempts")
    checks["review_report_pdf"] = {
        "bytes": len(review),
        "sha256": hashlib.sha256(review).hexdigest(),
        "contains_attempt_history": True,
        "contains_both_attempts": True,
    }
    return checks


def _capture_viewport(browser, url: str, credentials: dict[str, str], out_dir, manifest, label, width, height) -> dict[str, Any]:
    context = browser.new_context(
        viewport={"width": width, "height": height},
        is_mobile=width < 500,
        has_touch=width < 500,
        accept_downloads=True,
    )
    page = context.new_page()
    meta = {"viewport": label, "width": width, "height": height, "synthetic": False, "revision": 9, "attempt": 2}
    checks: dict[str, Any] = {}
    try:
        _login(page, url, credentials)
        _wait_text(page, "REAL SCENARIO B REVIEW CONTOUR")
        _wait_text(page, "Revision 9")
        _wait_text(page, "Review required")
        _wait_text(page, "Audit attempt history — both attempts retained")
        body = page.inner_text("body")
        for expected in (
            "Attempt 01",
            "Attempt 02",
            "Audit not completed. Document quality not assessed.",
            "Audit not completed. Document quality not assessed.",
            "0030-audit-354afa7fe7b5483d",
            "0032-audit-354afa7fe7b5483d",
            "0034-audit-354afa7fe7b5483d",
            "Approval blocked",
        ):
            if expected not in body:
                raise AssertionError(f"missing expected text on Review tab: {expected}")
        approve = page.get_by_role("button", name="Approve this revision")
        if approve.count() and not approve.is_disabled():
            raise AssertionError("Approve is enabled on the rejected revision")
        checks["review_no_approval"] = True
        checks["review_overflow"] = _no_overflow(page, width, "review")

        _scroll_text(page, "Audit attempt history — both attempts retained", top=True)
        _capture(page, out_dir, manifest, f"01-attempt-history-{label}", state="both Revision 9 attempts retained; Attempt 01 technical stop, Attempt 02 three audits", **meta)
        _scroll_text(page, "Audit completed; document quality FAIL.", top=True)
        _capture(page, out_dir, manifest, f"01b-attempt-02-result-{label}", state="current Attempt 02: three audits PASS execution, quality FAIL, acceptance split, tokens and cost", **meta)
        _scroll_text(page, "Human decision", top=True)
        _capture(page, out_dir, manifest, f"02-blocked-approval-{label}", state="approval blocked; Approve disabled; no real decision recorded", **meta)
        checks["blocked_approval"] = True

        _open_tab(page, "Three audits", "Three audits — primary and diagnostics")
        _wait_text(page, "Diagnostic audit 2 · execution")
        _scroll_text(page, "Three audits — primary and diagnostics", top=True)
        _capture(page, out_dir, manifest, f"03-three-audits-{label}", state="primary 0030 and diagnostics 0032/0034 displayed separately", **meta)
        checks["three_audits_overflow"] = _no_overflow(page, width, "three-audits")

        _open_tab(page, "Consolidated findings", "Attempt 02 finalization — consolidated findings")
        _wait_text(page, "REV9-A2-FINDING-01")
        _scroll_text(page, "Attempt 02 finalization — consolidated findings", top=True)
        _capture(page, out_dir, manifest, f"04-consolidated-findings-{label}", state="finalized findings REV9-A2-FINDING-01/02 with sources 0030/0032/0034 and classification", **meta)
        _scroll_text(page, "Proposed action: Obtain an explicit", top=True)
        _capture(page, out_dir, manifest, f"05-contract-quotes-actions-{label}", state="contract quote and proposed action for the shared Definition of Done finding", **meta)
        _scroll_text(page, "Attempt 02 discrepancy analysis", top=True)
        _capture(page, out_dir, manifest, f"06-discrepancy-owner-questions-{label}", state="judge divergence, wording errors and owner/legal questions", **meta)
        checks["findings_overflow"] = _no_overflow(page, width, "findings")

        _open_tab(page, "Checks & dry-run plan", "Mandatory checks — status dashboard")
        _wait_text(page, "PLAN STATUS: NOT PREPARED / BLOCKED")
        _scroll_text(page, "Mandatory checks — status dashboard", top=True)
        _capture(page, out_dir, manifest, f"07-mandatory-checks-{label}", state="mandatory-check dashboard for the rejected revision", **meta)
        _scroll_text(page, "Jira/Notion dry-run plan — preliminary", top=True)
        _capture(page, out_dir, manifest, f"08-plan-not-prepared-{label}", state="Jira/Notion plan NOT PREPARED/BLOCKED; frozen plan is audit-input evidence only, bound to Attempt 02 freeze 0029", **meta)
        checks["plan_blocked_overflow"] = _no_overflow(page, width, "checks")

        _open_tab(page, "Revision history & diffs", "Diff between revisions")
        _scroll_text(page, "Revision history", top=True)
        _wait_text(page, "Attempt 01")
        _capture(page, out_dir, manifest, f"09-history-both-attempts-{label}", state="revision history includes both Attempt 01 and Attempt 02 outcomes", **meta)
        button = page.get_by_role("button", name="Show Revision 8 → Revision 9", exact=True)
        if button.count():
            button.scroll_into_view_if_needed()
            button.click()
            _wait_text(page, "Revision 8 → Revision 9")
            page.wait_for_timeout(900)
            _scroll_text(page, "Diff between revisions", top=True)
            _capture(page, out_dir, manifest, f"10-diff-rev8-rev9-{label}", state="Revision 8 → Revision 9 diff", **meta)
        checks["history_overflow"] = _no_overflow(page, width, "history")

        _open_tab(page, "Full SOW", "Full Statement of Work — Revision 9")
        _scroll_text(page, "Full Statement of Work — Revision 9", top=True)
        _capture(page, out_dir, manifest, f"11-full-sow-{label}", state="full Revision 9 SOW with PDF/Word/review-report downloads available in Review tab", **meta)
        checks["sow_overflow"] = _no_overflow(page, width, "sow")

        _open_tab(page, "Review & decision", "Downloads")
        _scroll_text(page, "Downloads", top=True)
        _capture(page, out_dir, manifest, f"12-downloads-{label}", state="separate contract PDF/Word and review-report download controls", **meta)
        checks[f"downloads_{label}"] = _contract_checks(page)
        checks["downloads_overflow"] = _no_overflow(page, width, "downloads")
    finally:
        context.close()
    return checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8517")
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--credentials", default=str(DEFAULT_CREDENTIALS))
    args = parser.parse_args(argv)
    out_dir = pathlib.Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    credentials = load_local_accounts(args.credentials)[0]
    manifest: list[dict[str, Any]] = []
    verification: dict[str, Any] = {}
    from playwright.sync_api import sync_playwright

    playwright = sync_playwright().start()
    browser = None
    try:
        browser = launch_chromium(playwright)
        for label, width, height in VIEWPORTS:
            verification[label] = _capture_viewport(
                browser, args.url, credentials, out_dir, manifest, label, width, height
            )
    finally:
        if browser is not None:
            browser.close()
        playwright.stop()
    payload = {
        "phase": "5.20B",
        "attempt": 2,
        "revision": 9,
        "revision_status": "rejected",
        "attempt_history": ["Attempt 01 technical stop (no quality assessment)", "Attempt 02 three audits"],
        "screenshots": manifest,
        "checks": verification,
        "no_secret_or_ip_recorded": True,
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({"screenshots": len(manifest), "out": str(out_dir), "checks": sorted(verification)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
