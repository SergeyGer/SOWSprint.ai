"""SOWSprint.ai, Scenario B. Offline regression for the findings shortcut, PR 448.

Place in tests/ alongside test_phase517f_workspace_browser.py and its frozen Revision 7.
Run with the same dependencies and local Chromium as the project's browser suite:
    python -m pytest -q tests/test_pr448_findings_navigation.py --tb=short

The page must bring the findings into the viewport after one click, without a second
scroll. A heading in a hidden tab or a section farther down the page is insufficient.
No answer, review decision, publication or external integration is requested.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

# CI installs no browser stack; local acceptance runs require Chromium. Only this
# environment guard differs from the attached test, so the two viewport assertions
# remain verbatim where Playwright is available.
pytest.importorskip("playwright.sync_api", reason="NOT RUN: playwright is not installed")

from playwright.sync_api import expect

HELPER_PATH = Path(__file__).with_name("test_phase517f_workspace_browser.py")
SPEC = importlib.util.spec_from_file_location("pr448_local_workspace_helpers", HELPER_PATH)
assert SPEC and SPEC.loader
helpers = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(helpers)
browser = helpers.browser
rev7_running = helpers.rev7_running

SHORTCUT = re.compile(r"^(?:Open|Jump to|View|Review) (?:the )?(?:\d+ )?(?:consolidated )?findings\b", re.I)
HEADING = re.compile(r"^Consolidated findings\b", re.I)


@pytest.mark.parametrize("viewport", helpers.VIEWPORTS)
def test_findings_reached_in_one_click(browser, rev7_running, viewport):
    """Use the first shortcut that the owner actually sees on Revision 7."""
    assert rev7_running["url"].startswith("http://127.0.0.1:")
    context, page = helpers._new_page(browser, viewport)
    try:
        helpers._login(page, rev7_running)
        helpers._wait_text(page, "2 unique findings")
        main = page.locator('[data-testid="stMain"]')
        top = main.get_by_role("button", name=SHORTCUT).or_(
            main.get_by_role("link", name=SHORTCUT)
        ).first
        expect(top).to_be_in_viewport(timeout=10000)
        top.click()
        # Match only a rendered heading. Inactive tabs may have the same text.
        heading = main.get_by_role("heading", name=HEADING).first
        expect(heading).to_be_visible(timeout=15000)
        expect(heading).to_be_in_viewport(ratio=0.5, timeout=5000)
        helpers._assert_no_horizontal_overflow(page, viewport["width"])
    finally:
        context.close()
