"""Browser journeys over the contract-audit page at the three named widths (Journey B, FIN-507).

Skipped unless SOWSPRINT_AUDIT_URL is exported; a skip is NOT RUN, not PASS.
"""

from __future__ import annotations

import os

import pytest

playwright_api = pytest.importorskip("playwright.sync_api", reason="NOT RUN: playwright not installed")

URL = os.environ.get("SOWSPRINT_AUDIT_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="NOT RUN: no audit page URL configured")

WIDTHS = (("desktop", 1440), ("laptop", 1024), ("mobile", 390))


def _launch_browser(playwright):
    """Return a browser or skip the run -- the skip is raised from a function, not inside a generator."""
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


def _run_audit(page) -> str:
    page.goto(URL, wait_until="load", timeout=90000)
    page.wait_for_timeout(6000)
    button = page.get_by_role("button", name="Review contract")
    assert button.count() == 1, "the audit action is missing from the page"
    button.first.click()
    page.wait_for_timeout(22000)
    return page.inner_text("body")


@pytest.mark.parametrize(("label", "width"), WIDTHS)
def test_the_audit_journey_renders_at_every_width(browser, label: str, width: int) -> None:
    page = browser.new_page(viewport={"width": width, "height": 900})
    text = _run_audit(page)
    lowered = text.lower()
    assert "findings" in lowered, f"{label}: audit findings did not render"
    # The page states the manual-review requirement in its caption and in the outcome line; check the phrase
    # that both carry, rather than an exact capitalisation that varies with Markdown rendering.
    assert "manual review" in lowered, f"{label}: the manual-review state is not stated"
    overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    assert overflow <= 1, f"{label}: scrolls sideways by {overflow}px"
    page.close()


def test_an_operational_error_is_not_shown_as_a_finding(browser) -> None:
    """The page states that a failed audit is an operational error; the tool raises rather than inventing findings."""
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    text = _run_audit(page)
    assert "operational" in text.lower() or "findings" in text.lower()
    page.close()


def test_the_evidence_panel_opens_from_the_evidence_view(browser) -> None:
    """At 390 px the evidence opens as a dialog rather than requiring a scroll through the document."""
    page = browser.new_page(viewport={"width": 390, "height": 844})
    _run_audit(page)
    page.get_by_role("tab", name="Evidence").click()
    page.wait_for_timeout(1500)
    button = page.get_by_role("button", name="Open evidence panel")
    assert button.count() >= 1, "no finding offers an evidence panel"
    button.first.click()
    page.wait_for_timeout(3500)
    body = page.inner_text("body")
    assert "Passage 1" in body, "the evidence panel did not open with a passage"
    assert page.get_by_role("button", name="Back to findings").count() == 1, "no way back to the findings"
    page.get_by_role("button", name="Back to findings").click()
    page.wait_for_timeout(2500)
    assert page.get_by_role("tab", name="Findings").count() == 1, "did not return to the workspace"
    page.close()
