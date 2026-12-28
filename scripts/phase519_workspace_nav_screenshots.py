#!/usr/bin/env python
"""Capture Phase 5.19 UX-01 consolidated-findings navigation screenshots.

The captures come from the loopback REAL Scenario B Revision 7 Workspace contour (frozen Revision 7
copy, read-only).  The script records the before/after one-click state at 1440x1000 and 390x844,
proves the ``Consolidated findings`` heading is inside the viewport without a second scroll, checks
the horizontal overflow invariant, and stores a secret-free manifest.

It never approves, rejects, answers, provisions, publishes, runs a paid model or prints a password,
session token or external address.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from datetime import UTC, datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.workspace.browser import launch_chromium  # noqa: E402
from sowsprint.workspace.local_auth import load_local_account  # noqa: E402

DEFAULT_URL = "http://127.0.0.1:8517"
DEFAULT_CREDENTIALS = ROOT / "data" / "workspace-5.16d" / "local-auth-credentials.json"
DEFAULT_OUT = ROOT / "docs" / "fin-509" / "workspace-5.19-nav"
VIEWPORTS = (("desktop", 1440, 1000), ("mobile", 390, 844))
SHORTCUT = re.compile(
    r"^(?:Open|Jump to|View|Review) (?:the )?(?:\d+ )?(?:consolidated )?findings\b", re.I
)
HEADING = re.compile(r"^Consolidated findings\b", re.I)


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


def _heading_metrics(page) -> dict[str, object]:
    return_page = page.locator('[data-testid="stMain"]').get_by_role(
        "heading", name=HEADING
    ).first
    return_page.wait_for(state="visible", timeout=15000)
    page.wait_for_timeout(1200)
    metrics = return_page.evaluate(
        """(el) => {
            const r = el.getBoundingClientRect();
            const vh = window.innerHeight || document.documentElement.clientHeight;
            const visible = Math.max(0, Math.min(r.bottom, vh) - Math.max(r.top, 0));
            return {
                y: Math.round(r.top),
                height: Math.round(r.height),
                visible_ratio: r.height > 0 ? visible / r.height : 0,
                text: (el.textContent || '').trim(),
            };
        }"""
    )
    active = page.evaluate(
        """() => {
            const el = document.activeElement;
            return {
                tag: el ? el.tagName : '',
                text: el && el.textContent ? el.textContent.trim().slice(0, 160) : '',
                id: el && el.id ? el.id : '',
            };
        }"""
    )
    metrics["focused_element"] = active
    overflow = page.evaluate(
        "() => ({scroll: document.documentElement.scrollWidth, "
        "client: document.documentElement.clientWidth})"
    )
    metrics["horizontal_overflow"] = overflow
    return metrics


def _capture(
    page,
    out_dir: pathlib.Path,
    manifest: list[dict],
    name: str,
    *,
    viewport: str,
    width: int,
    height: int,
    state: str,
    metrics: dict | None = None,
) -> None:
    path = out_dir / f"{name}.png"
    page.screenshot(path=str(path), full_page=False)
    entry = {
        "file": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
        "name": name,
        "viewport": viewport,
        "width": width,
        "height": height,
        "state": state,
    }
    if metrics is not None:
        entry.update(metrics)
    manifest.append(entry)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--credentials", default=str(DEFAULT_CREDENTIALS))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--pid", type=int, default=0, help="loopback app PID for the manifest")
    args = parser.parse_args(argv)
    if not args.url.startswith("http://127.0.0.1:"):
        raise SystemExit("refusing a non-loopback URL")
    credentials = load_local_account(args.credentials)
    out_dir = pathlib.Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest: list[dict] = []

    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = launch_chromium(playwright)
        try:
            for label, width, height in VIEWPORTS:
                context, page = _new_context(browser, width, height)
                try:
                    _login(page, args.url, credentials)
                    _wait_text(page, "2 unique findings")
                    page.evaluate("window.scrollTo(0, 0)")
                    page.wait_for_timeout(800)
                    _capture(
                        page,
                        out_dir,
                        manifest,
                        f"01-real-rev7-before-open-{label}",
                        viewport=label,
                        width=width,
                        height=height,
                        state=(
                            "REAL Revision 7 first screen before any click: Rev7 status, 2 unique "
                            "findings, one Open consolidated findings action"
                        ),
                    )
                    main = page.locator('[data-testid="stMain"]')
                    shortcut = main.get_by_role("button", name=SHORTCUT).or_(
                        main.get_by_role("link", name=SHORTCUT)
                    ).first
                    shortcut.wait_for(state="visible", timeout=15000)
                    shortcut.click()
                    metrics = _heading_metrics(page)
                    if float(metrics["visible_ratio"]) < 0.5:
                        raise SystemExit(
                            f"heading not in viewport on {label}: {metrics['visible_ratio']}"
                        )
                    overflow = metrics["horizontal_overflow"]
                    if int(overflow["scroll"]) > int(overflow["client"]) + 1:
                        raise SystemExit(f"horizontal overflow on {label}: {overflow}")
                    _capture(
                        page,
                        out_dir,
                        manifest,
                        f"02-real-rev7-after-open-{label}",
                        viewport=label,
                        width=width,
                        height=height,
                        state=(
                            "REAL Revision 7 immediately after ONE click on Open consolidated "
                            "findings: the heading is in the viewport (no second scroll) and "
                            "receives focus"
                        ),
                        metrics=metrics,
                    )
                    close = page.get_by_role("button", name="Close consolidated findings")
                    close.wait_for(state="visible", timeout=15000)
                    close.click()
                    page.wait_for_timeout(1500)
                    _wait_text(page, "At a glance")
                    _capture(
                        page,
                        out_dir,
                        manifest,
                        f"03-real-rev7-closed-{label}",
                        viewport=label,
                        width=width,
                        height=height,
                        state=(
                            "REAL Revision 7 after Close consolidated findings: back to the "
                            "status / next-step / At a glance first screen"
                        ),
                    )
                finally:
                    context.close()
        finally:
            browser.close()

    payload = {
        "captured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "app_url": args.url,
        "app_pid": args.pid,
        "contour": "REAL Scenario B Revision 7 frozen fixture copy (read-only; no writes)",
        "visual_contract": {
            "shortcut": "one Open consolidated findings action per place (no duplicate Jump to button)",
            "after_one_click": "Consolidated findings heading rendered at the top of the main content",
            "viewport_requirement": "heading visible ratio >= 0.5 on 1440x1000 and 390x844",
            "horizontal_overflow": "none",
            "focus": "heading receives focus when supported by the browser",
            "return": "Close consolidated findings returns to the summary",
        },
        "screenshots": manifest,
        "secrets": "none: no password, token, API key or external address is recorded",
    }
    (out_dir / "screenshot-manifest.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"captured {len(manifest)} screenshots in {out_dir}")
    for entry in manifest:
        if "visible_ratio" in entry:
            print(
                f"{entry['name']}: y={entry['y']} ratio={entry['visible_ratio']:.2f} "
                f"focus={entry.get('focused_element', {}).get('text', '')[:40]!r}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
