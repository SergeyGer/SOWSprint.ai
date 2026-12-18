"""Browser checks for the implemented workspace screens (UX-FIX-01 implementation acceptance).

Runs against the multipage demo: SOWSPRINT_DEMO_URL=http://127.0.0.1:8503/
A skip is NOT RUN, not PASS.
"""

from __future__ import annotations

import os

import pytest

pytest.importorskip("playwright.sync_api", reason="NOT RUN: playwright not installed")

BASE = os.environ.get("SOWSPRINT_DEMO_URL", "")
pytestmark = pytest.mark.skipif(not BASE, reason="NOT RUN: no demo URL configured")


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        instance = None
        try:
            instance = playwright.chromium.launch()
        except Exception as exc:  # pragma: no cover - host without a browser
            pytest.skip(f"NOT RUN: cannot launch chromium ({exc})")
        assert instance is not None
        yield instance
        instance.close()


def _open(browser, path: str, width: int):
    page = browser.new_page(viewport={"width": width, "height": 1000})
    page.goto(BASE.rstrip("/") + path, wait_until="load", timeout=90000)
    page.wait_for_timeout(7000)
    return page


def _overflow(page) -> int:
    return page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")


@pytest.mark.parametrize("width", (1440, 390))
def test_cases_show_separate_findings_and_actions_without_overflow(browser, width: int) -> None:
    page = _open(browser, "/Cases", width)
    text = page.inner_text("body")
    assert "Cases" in text and "Requires attention" in text
    assert "Automated findings" in text and "Outstanding action" in text
    assert "1 contradiction" in text and "Daniel Okafor" in text
    assert _overflow(page) == 0
    page.close()


@pytest.mark.parametrize("width", (1440, 1024))
def test_delivery_timeline_bars_align_with_week_labels(browser, width: int) -> None:
    page = _open(browser, "/Delivery_Plan", width)
    weeks = page.locator(".dp-tg .dp-wk").evaluate_all(
        "els => els.map(e => {const r = e.getBoundingClientRect(); return [r.left, r.right]})"
    )
    bars = page.locator(".dp-tg .dp-bar").evaluate_all(
        "els => els.map(e => {const r = e.getBoundingClientRect(); return [r.left, r.right]})"
    )
    assert len(weeks) == 12 and len(bars) == 4
    spans = [(0, 2), (3, 6), (7, 9), (10, 11)]
    for index, (start, end) in enumerate(spans):
        assert abs(bars[index][0] - weeks[start][0]) <= 1.5, f"M{index + 1} start misaligned"
        assert abs(bars[index][1] - weeks[end][1]) <= 1.5, f"M{index + 1} end misaligned"
    assert _overflow(page) == 0
    page.close()


@pytest.mark.parametrize("width", (1440, 390))
def test_approval_is_unavailable_while_a_finding_is_outstanding(browser, width: int) -> None:
    page = _open(browser, "/Review_Approval", width)
    text = page.inner_text("body")
    assert "Approval unavailable" in text
    assert "Resolve remaining findings" in text
    assert "Awaiting correction" in text and "Awaiting reviewer decision" in text
    assert "Resolved findings" in text and "Total outstanding" in text
    assert page.get_by_role("button", name="Approve this revision").count() == 0
    assert _overflow(page) == 0
    page.close()


def test_a_clean_revision_offers_approval_and_shows_complete(browser) -> None:
    page = _open(browser, "/Review_Approval", 1440)
    page.locator('[data-testid="stSelectbox"]').first.click()
    page.wait_for_timeout(700)
    page.get_by_role("option", name="Supplier onboarding portal — Revision 1").click()
    page.wait_for_timeout(3000)
    text = page.inner_text("body")
    assert "Review complete" in text
    assert "Approval unavailable" not in text
    assert page.get_by_role("button", name="Approve this revision").count() == 1
    page.close()


def _metric(text: str, label: str) -> int:
    import re

    match = re.search(re.escape(label) + r"\s*\n\s*(\d+)", text)
    assert match, f"metric {label!r} not found in page text"
    return int(match.group(1))


def test_recording_a_correction_outcome_unlocks_approval_and_persists(browser) -> None:
    """A correction stays outstanding until verified; recording it changes the counters and survives a reload."""
    import pathlib

    ledger = pathlib.Path("data") / "review_workflow.db"
    for suffix in ("", "-wal", "-shm"):
        pathlib.Path(str(ledger) + suffix).unlink(missing_ok=True)
    try:
        page = _open(browser, "/Review_Approval", 1440)
        text = page.inner_text("body")
        assert _metric(text, "Awaiting correction") == 1
        assert _metric(text, "Awaiting reviewer decision") == 0
        assert _metric(text, "Resolved findings") == 2
        assert _metric(text, "Total outstanding") == 1
        assert page.get_by_role("button", name="Approve this revision").count() == 0
        assert "no longer valid for Revision 2" in text, "the earlier approval is not shown as invalid"

        page.get_by_label("Reviewer name").nth(1).fill("Maya Chen")
        page.get_by_role("button", name="Record correction outcome").click()
        page.wait_for_timeout(5000)
        text = page.inner_text("body")
        assert "Review complete" in text
        assert _metric(text, "Awaiting correction") == 0
        assert _metric(text, "Resolved findings") == 3
        assert _metric(text, "Total outstanding") == 0
        assert page.get_by_role("button", name="Approve this revision").count() == 1
        assert "Approval unavailable" not in text
        page.get_by_role("button", name="Approve this revision").click()
        page.wait_for_timeout(5000)
        approved = page.inner_text("body")
        assert "Approved for Revision 2" in approved
        assert "no longer valid for Revision 2" in approved

        page.reload(wait_until="load")
        page.wait_for_timeout(8000)
        reloaded = page.inner_text("body")
        assert "Review complete" in reloaded, "the recorded correction did not persist across a reload"
        assert _metric(reloaded, "Total outstanding") == 0
        page.close()
    finally:
        for suffix in ("", "-wal", "-shm"):
            pathlib.Path(str(ledger) + suffix).unlink(missing_ok=True)


def _reset_run_ledger() -> None:
    import pathlib

    for name in ("review_workflow.db", "provisioning.db"):
        for suffix in ("", "-wal", "-shm"):
            (pathlib.Path("data") / (name + suffix)).unlink(missing_ok=True)


def test_every_decision_is_recorded_in_the_browser_then_approval_makes_publication_eligible(browser) -> None:
    """The full Workspace loop on a real pending run: decide every finding in the UI, approve, become eligible."""
    import re

    _reset_run_ledger()
    try:
        page = _open(browser, "/Run_Approval", 1440)
        text = page.inner_text("body")
        if "No run is waiting for approval" in text:
            pytest.skip("NOT RUN: no pending run with a saved revision (run scripts/pending_run_demo.py first)")
        ids = sorted({int(m) for m in re.findall(r"F-(\d+)", text)})
        assert ids, "no findings shown for the pending run"
        for number in ids:
            finding_select = page.locator('[data-testid="stSelectbox"]').nth(1)
            finding_select.scroll_into_view_if_needed()
            page.wait_for_timeout(300)
            finding_select.click()
            page.wait_for_timeout(1500)
            page.locator('[role="option"]').filter(has_text=f"F-{number}").first.wait_for(timeout=15000)
            page.locator('[role="option"]').filter(has_text=f"F-{number}").first.click()
            page.wait_for_timeout(1000)
            page.get_by_label("Reviewer name").first.fill("Maya Chen")
            page.get_by_role("button", name="Record decision").click()
            page.wait_for_timeout(3000)

        # Confirming a finding leaves it awaiting correction (#297); record a verified outcome for each.
        for _ in ids:
            page.get_by_label("Reviewer name").last.fill("Maya Chen")
            page.get_by_role("button", name="Record correction outcome").click()
            page.wait_for_timeout(3000)

        text = page.inner_text("body")
        assert "Review complete" in text, "not every finding was recorded through the interface"
        assert page.get_by_role("button", name="Approve this revision").count() == 1
        page.get_by_role("button", name="Approve this revision").click()
        page.wait_for_timeout(4000)
        done = page.inner_text("body")
        assert "Publication eligible" in done
        assert "Approved for this revision" in done

        # approval alone does not provision: a separate explicit confirmation is required (#298)
        assert "Confirm provisioning" in done
        page.get_by_label("Confirming reviewer").first.fill("Maya Chen")
        page.locator('[data-testid="stCheckbox"]').last.click()
        page.get_by_role("button", name="Confirm provisioning").click()
        page.wait_for_timeout(4000)
        confirmed = page.inner_text("body")
        assert "Provisioning confirmed for this revision" in confirmed
        assert "Maya Chen" in confirmed
        page.close()
    finally:
        _reset_run_ledger()


@pytest.mark.parametrize("width", (1440, 1024, 390))
def test_run_approval_is_reachable_and_has_no_overflow_at_every_width(browser, width: int) -> None:
    page = _open(browser, "/Run_Approval", width)
    text = page.inner_text("body")
    if "No run is waiting for approval" in text:
        pytest.skip("NOT RUN: no pending run with a saved revision")
    assert "Runs awaiting approval" in text
    assert "Findings — automated assessment, reviewer decision and workflow status" in text
    assert _overflow(page) == 0
    keyboard_reachable = page.evaluate(
        "() => !!document.querySelector('[data-testid=\"stSelectbox\"]') && "
        "(() => { const el = document.querySelector('[data-testid=\"stSelectbox\"] input'); "
        "return !el || el.tabIndex >= 0; })()"
    )
    assert keyboard_reachable, "the run selector is not keyboard-reachable"
    page.close()
