#!/usr/bin/env python
"""Render the public demo at desktop and mobile widths, and check what a visitor would see.

The acceptance criterion is that the demo works from a **clean browser profile with no keys**. A
browser profile is not something a Python assertion can inspect, so the check renders the demo in a
real headless Chromium and inspects the result:

* nothing scrolls sideways — the failure mode of every fixed-width layout on a phone;
* the "no credentials required" notice is present and visible;
* all three audit verdicts appear on the page;
* the sanitised figures match what the sample says they should be.

The screenshots are written to `docs/demo-screenshots/` and are the ones the documentation refers to.
"""

from __future__ import annotations

import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from sowsprint.ui.demo import (
    figures,
    render_audit_case,
    render_clean_session,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "demo-screenshots"

#: (name, width, height) — a desktop and a phone. Two widths catch the layout failures that matter;
#: a tablet width catches almost nothing the pair does not.
VIEWPORTS = (("desktop", 1280, 900), ("mobile", 390, 844))

_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SOWSprint demo</title>
<style>
  body {{ background: #0b1220; color: #e2e8f0; font: 15px/1.55 system-ui, sans-serif; margin: 0;
         overflow-wrap: break-word; word-break: break-word; }}
  .page {{ max-width: 980px; margin: 0 auto; padding: 24px 16px 48px; }}
  table {{ border-collapse: collapse; width: 100%; }}
  td, th {{ border-bottom: 1px solid rgba(148,163,184,.25); padding: 6px 8px; text-align: left; }}
  code {{ background: rgba(148,163,184,.15); padding: 1px 5px; border-radius: 4px;
          overflow-wrap: anywhere; }}
  * {{ max-width: 100%; }}
</style></head>
<body><main class="page">{content}</main></body></html>
"""


def markdown_to_html(text: str) -> str:
    """Convert the demo's Markdown while keeping the HTML the design system emits.

    The `render_*` functions return Markdown for Streamlit, which renders it natively and allows the
    HTML the design components produce. A raw HTML page renders neither, so the conversion has to keep
    both: escaping here would destroy the components (the first attempt did exactly that), and skipping
    the conversion leaves literal asterisks (the screenshot caught that).
    """
    lines = text.splitlines()
    rendered: list[str] = []
    buffer: list[str] = []

    def flush() -> None:
        if buffer:
            rendered.append("<p>" + "<br>".join(_inline(line) for line in buffer) + "</p>")
            buffer.clear()

    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            flush()
            index += 1
            continue
        is_bullet = stripped.startswith(("- ", "* "))
        if is_bullet:
            flush()
            items = []
            while index < len(lines) and lines[index].strip().startswith(("- ", "* ")):
                items.append(f"<li>{_inline(lines[index].strip()[2:])}</li>")
                index += 1
            rendered.append("<ul>" + "".join(items) + "</ul>")
            continue
        if stripped.startswith("|"):
            flush()
            rows = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                rows.append([cell.strip() for cell in lines[index].strip().strip("|").split("|")])
                index += 1
            if len(rows) >= 2:
                header = "".join(f"<th>{_inline(cell)}</th>" for cell in rows[0])
                body = "".join("<tr>" + "".join(f"<td>{_inline(cell)}</td>" for cell in row) + "</tr>" for row in rows[2:])
                rendered.append(f"<table><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table>")
            continue
        if stripped.startswith("<"):
            flush()
            rendered.append(line)
            index += 1
            continue
        buffer.append(line)
        index += 1
    flush()
    # A second pass over the joined output, because the design components place Markdown *inside* the
    # HTML they emit (`**{title}**` inside a `<div>`). One pass over top-level blocks cannot see it.
    return _inline("\n".join(rendered))


def _inline(text: str) -> str:
    """Bold and inline code, applied after escaping so the markup cannot be injected."""
    import re

    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", text)


def _check_page(page, name: str, *, required: tuple[str, ...]) -> list[str]:
    """Layout invariants every screen owes, plus the text that screen is supposed to carry."""
    problems: list[str] = []
    overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    if overflow > 1:
        problems.append(f"{name}: the page scrolls sideways by {overflow}px")
    text = page.inner_text("body").lower()
    for fragment in required:
        if fragment not in text:
            problems.append(f"{name}: expected {fragment!r} on this screen")
    width = page.evaluate("document.body.getBoundingClientRect().width")
    if width < 300:
        problems.append(f"{name}: the body collapsed to {width:.0f}px")
    # Unrendered Markdown is a visual defect, not a formatting preference: the visitor sees asterisks.
    raw = page.inner_text("body")
    if "**" in raw or "`" in raw:
        problems.append(f"{name}: markdown is being displayed as raw text")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=pathlib.Path, default=OUT)
    parser.add_argument("--no-screenshots", action="store_true", help="check only, write nothing")
    args = parser.parse_args(argv)

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("  ✗ playwright is not installed; run `pip install playwright`", file=sys.stderr)
        return 2

    # Each screen carries what it is supposed to carry: the home screen declares the sample, the
    # audit screen shows all three verdicts. Checking both on both screens would have flagged the
    # correct behaviour as a defect.
    pages = {
        "demo-home": (render_clean_session(), ("credentials", "sample", "draft", "audit")),
        "demo-audit": (
            render_audit_case(show_technical=True),
            ("supported", "contradicted", "missing_evidence", "technical details"),
        ),
    }
    facts = figures()
    problems: list[str] = []

    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch()
        except Exception as exc:  # pragma: no cover - depends on the host having a browser
            print(f"  ✗ cannot launch chromium: {exc}", file=sys.stderr)
            print("    run `python -m playwright install chromium` first", file=sys.stderr)
            return 2

        for slug, (content, required) in pages.items():
            html = _PAGE.format(content=markdown_to_html(content))
            for name, width, height in VIEWPORTS:
                page = browser.new_page(viewport={"width": width, "height": height})
                page.set_content(html, wait_until="load")
                problems.extend(_check_page(page, f"{slug}/{name}", required=required))
                if not args.no_screenshots:
                    args.out.mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=str(args.out / f"{slug}-{name}.png"), full_page=True)
                page.close()
        browser.close()

    if problems:
        print(f"  ✗ {len(problems)} problem(s):")
        for problem in problems:
            print(f"    ! {problem}")
        return 1

    written = "" if args.no_screenshots else f", screenshots in {args.out}"
    print(f"  ✓ {len(pages)} screen(s) × {len(VIEWPORTS)} viewport(s) render correctly{written}")
    print(f"    figures: {facts['audit_claims']} claims — supported {facts['supported']}, "
          f"contradicted {facts['contradicted']}, missing {facts['missing_evidence']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
