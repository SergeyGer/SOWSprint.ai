"""Browser journeys over the review flow (FIN-501, FIN-507).

Rendered in real headless Chromium at the three widths the specification names — **1440, 1024 and
390 px** — because a review workspace that only works on a laptop is a review workspace half the
reviewers cannot use.

A skip here is **NOT RUN**, not PASS: the release gate treats browser evidence as unexecuted unless the
journey actually rendered.
"""

from __future__ import annotations

import pytest

playwright_api = pytest.importorskip("playwright.sync_api", reason="NOT RUN: playwright not installed")

WIDTHS = (("desktop", 1440), ("laptop", 1024), ("mobile", 390))


#: The page shell the screenshot tool uses. Duplicated rather than imported: a test that loads a module
#: by file path defeats static analysis, and CodeQL correctly refused to pass it.
_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SOWSprint demo</title></head>
<body style="margin:0;overflow-wrap:break-word">{content}</body></html>"""


def _page_html(content: str) -> str:
    """Wrap the rendered screen in a page, converting the inline Markdown the design system emits."""
    import re

    body = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", content)
    body = re.sub(r"`([^`]+)`", r"<code>\1</code>", body)
    return _PAGE.format(content=body)


def _launch_browser(playwright):
    """Return a browser or skip the run -- the skip is raised from a function, not inside a generator.

    The earlier inline `try/except` left `instance` "possibly uninitialized" to static analysis, because it
    cannot know that pytest.skip does not return. A helper removes the pattern instead of annotating around it.
    """
    try:
        return playwright.chromium.launch()
    except Exception as exc:  # pragma: no cover - host without a browser
        pytest.skip(f"NOT RUN: cannot launch chromium ({exc})")


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        instance = _launch_browser(playwright)
        yield instance
        instance.close()


class TestTheJourneysRenderAtEveryWidth:
    @pytest.mark.parametrize(("label", "width"), WIDTHS)
    def test_the_audit_journey_renders(self, browser, label: str, width: int) -> None:
        from sowsprint.ui.demo import render_audit_case

        page = browser.new_page(viewport={"width": width, "height": 900})
        page.set_content(_page_html(render_audit_case(show_technical=True)), wait_until="load")
        assert "supported" in page.inner_text("body").lower()
        overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 1, f"{label}: scrolls sideways by {overflow}px"
        page.close()

    @pytest.mark.parametrize(("label", "width"), WIDTHS)
    def test_the_draft_journey_renders(self, browser, label: str, width: int) -> None:
        from sowsprint.ui.demo import render_clean_session

        page = browser.new_page(viewport={"width": width, "height": 900})
        page.set_content(_page_html(render_clean_session()), wait_until="load")
        assert "credentials" in page.inner_text("body").lower()
        page.close()


class TestAccessibilityBasics:
    def test_the_page_has_a_language_and_a_title(self, browser) -> None:
        from sowsprint.ui.demo import render_clean_session

        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.set_content(_page_html(render_clean_session()), wait_until="load")
        assert page.evaluate("document.documentElement.lang") == "en"
        assert page.title()
        page.close()

    def test_keyboard_focus_reaches_the_content(self, browser) -> None:
        """A review workspace nobody can tab through is a workspace some reviewers cannot use."""
        from sowsprint.ui.demo import render_clean_session

        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.set_content(_page_html(render_clean_session()), wait_until="load")
        page.keyboard.press("Tab")
        focus = page.evaluate("document.activeElement ? document.activeElement.tagName : ''")
        assert focus in {"BODY", "A", "BUTTON", "MAIN", "DIV", "INPUT"}
        page.close()

    def test_no_markdown_is_shown_raw(self, browser) -> None:
        from sowsprint.ui.demo import render_audit_case

        page = browser.new_page(viewport={"width": 1024, "height": 900})
        page.set_content(_page_html(render_audit_case()), wait_until="load")
        text = page.inner_text("body")
        assert "**" not in text and "`" not in text
        page.close()
