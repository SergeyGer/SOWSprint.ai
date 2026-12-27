"""Browser checks for the Phase 5.17 UAT remediation (desktop 1440 px and 390 px).

The frozen Revision 6 fixture from a4edd08 is copied into a temporary isolated Workspace, so the
first-screen headline, next-step filter, clause context and current-vs-demo routes are tested on
the exact revision the independent UAT examined.  Synthetic accounts cover the Viewer read-only
clarification form, a Reviewer save and the read-only-copy state.  No real store is modified.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import sqlite3
from pathlib import Path

import pytest

from sowsprint.workspace.config import READ_ONLY_COPY_MARKER
from sowsprint.workspace.refresh import refresh_real_workspace
from sowsprint.workspace.synthetic import build_workspace

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "uat_workspace_516" / "scenario_b_live"
VIEWPORTS = [
    pytest.param({"width": 1440, "height": 1000}, id="desktop"),
    pytest.param({"width": 390, "height": 844}, id="mobile"),
]
# Phase 5.17F: the first-screen counter is the unique consolidated finding count (7 across the
# primary and two diagnostics of the frozen Revision 6 fixture), not the primary-only 5.
HEADLINE = "Revision 6. Awaiting clarification. Approval blocked. 5 open questions and 7 unique findings."


def _helpers():
    spec = importlib.util.spec_from_file_location(
        "local_browser_helpers", Path(__file__).with_name("test_phase516d_workspace_browser.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


h = _helpers()


def _build_accounts(root: Path) -> None:
    h.create_local_accounts(
        root / "local-auth-credentials.json", root / "local-auth-users.json", h.ACCOUNTS
    )


@pytest.fixture(scope="module")
def frozen_running(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("uat-remediation-frozen")
    source = root / "source"
    target = root / "target"
    source.mkdir()
    for name in ("runs.db", "clarifications.db"):
        shutil.copy2(FIXTURE / name, source / name)
    shutil.copytree(FIXTURE / "audit-trail", source / "audit-trail")
    refresh_real_workspace(target, live_root=source)
    _build_accounts(root)
    running = h._start_server(target, root, "frozen-real")
    try:
        yield running
    finally:
        h._stop_server(running)


@pytest.fixture(scope="module")
def synthetic_running(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("uat-remediation-synthetic")
    target = root / "synthetic"
    build_workspace(target, copy_live=False, live_root=FIXTURE)
    _build_accounts(root)
    running = h._start_server(target, root, "synthetic")
    try:
        yield running
    finally:
        h._stop_server(running)


def _reset_open_question(target: Path) -> None:
    path = target / "clarifications.db"
    with sqlite3.connect(path) as db:
        columns = {row[1] for row in db.execute("PRAGMA table_info(clarification_requests)")}
        assignments = "status='open', answer='', answered_by='', answered_at=''"
        if "applied_revision" in columns:
            assignments += ", applied_revision=0"
        db.execute(
            f"UPDATE clarification_requests SET {assignments} "
            "WHERE run_id = 'synthetic-5.15c-clarification'"
        )


@pytest.fixture(autouse=True)
def _reset_synthetic_question(synthetic_running):
    _reset_open_question(synthetic_running["target"])
    yield
    _reset_open_question(synthetic_running["target"])


@pytest.fixture(scope="module")
def browser():
    if os.environ.get("UAT_CHROMIUM_EXECUTABLE"):
        os.environ["SOWSPRINT_CHROMIUM_EXECUTABLE"] = os.environ["UAT_CHROMIUM_EXECUTABLE"]
    with h.playwright_api.sync_playwright() as playwright:
        instance = h.launch_chromium(playwright)
        try:
            yield instance
        finally:
            instance.close()


def _new_page(browser, viewport: dict):
    context = browser.new_context(
        viewport=viewport,
        is_mobile=viewport["width"] < 500,
        has_touch=viewport["width"] < 500,
        accept_downloads=True,
    )
    return context, context.new_page()


def _wait_text(page, text: str, timeout: int = 45000) -> None:
    page.wait_for_function(
        "(text) => document.body && document.body.innerText.includes(text)",
        arg=text,
        timeout=timeout,
    )


def _sidebar_texts(page) -> list[str]:
    return [
        " ".join(text.split())
        for text in page.locator('[data-testid="stSidebar"] a').all_inner_texts()
    ]


def _open_clarifications_from_sidebar(page) -> None:
    link = page.locator('[data-testid="stSidebar"] a').filter(has_text="Clarifications").first
    link.wait_for(timeout=15000)
    link.click()
    page.wait_for_timeout(3500)


def _no_overflow(page, width: int) -> None:
    dimensions = page.evaluate(
        "() => ({scroll: document.documentElement.scrollWidth, "
        "client: document.documentElement.clientWidth})"
    )
    assert dimensions["client"] == width
    assert dimensions["scroll"] <= dimensions["client"] + 1, dimensions


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_frozen_rev6_first_screen_next_step_and_clause_context(
    browser, frozen_running, viewport
) -> None:
    context, page = _new_page(browser, viewport)
    try:
        h._login(page, frozen_running, "owner")
        _wait_text(page, "REAL SCENARIO B REVIEW CONTOUR")
        _wait_text(page, HEADLINE)
        body = page.inner_text("body")
        # The primary view hides internal ids/hashes; no auto duplicate navigation appears.
        assert "81da638331ae" not in body
        assert "clar-c0c9f3c13af1f6dc" not in body
        sidebar = _sidebar_texts(page)
        sidebar_text = page.locator('[data-testid="stSidebar"]').inner_text()
        assert "Scenario B — review & approval" in sidebar_text
        assert "Clarifications" in sidebar
        assert "Cases (demo fixtures)" in sidebar
        assert "Cases" not in sidebar and "Review Approval" not in sidebar
        # The next step is on the first screen and the Full SOW tab is last.
        answer = page.get_by_role("button", name="Answer 5 questions")
        assert answer.count() == 1 and answer.is_enabled()
        if viewport["width"] == 390:
            assert answer.bounding_box()["y"] < viewport["height"]
        tabs = [text.strip() for text in page.get_by_role("tab").all_inner_texts()]
        assert tabs[0] == "Review & decision" and tabs[-1] == "Full SOW"
        review_tab = page.get_by_role("tab", name="Review & decision")
        review_tab.click()
        page.wait_for_timeout(800)
        body = page.inner_text("body")
        assert "Clause 4 — Fees, Payment Schedule and Currency" in body
        assert "Schedule 2 — Commercial Terms" in body
        assert "asks about the same payment milestone (P6" in body
        assert body.index("Open requests") < body.index("Findings for Revision")
        assert body.index("Findings for Revision") < body.index("Human decision")
        _no_overflow(page, viewport["width"])

        answer.click()
        _wait_text(page, "Showing clarification questions for this Scenario B case only")
        _wait_text(page, "Open questions (5)")
        body = page.inner_text("body")
        assert "run=run-scenario-b-live-001" in page.url
        assert "Synthetic clause" not in body  # only this case's questions, not demo data
        assert "Location: 4, 5, Schedule 2 payment_schedule" in body
        assert "asks about the same payment milestone (P6" in body
        saves = page.get_by_role("button", name="Save answer").all()
        assert len(saves) == 5 and all(button.is_enabled() for button in saves)
        _no_overflow(page, viewport["width"])
    finally:
        context.close()


def test_viewer_is_read_only_and_reviewer_saves_with_provenance(browser, synthetic_running) -> None:
    target = synthetic_running["target"]
    viewer_context, viewer_page = _new_page(browser, {"width": 1440, "height": 1000})
    try:
        h._login(viewer_page, synthetic_running, "viewer")
        _open_clarifications_from_sidebar(viewer_page)
        _wait_text(viewer_page, "Synthetic clause 1")
        _wait_text(viewer_page, "read-only")
        assert viewer_page.get_by_role("button", name="Save answer").count() == 0
        assert viewer_page.get_by_label("Your answer").count() == 0
        with sqlite3.connect(target / "clarifications.db") as db:
            row = db.execute(
                "SELECT status, answer, answered_by FROM clarification_requests "
                "WHERE run_id = 'synthetic-5.15c-clarification'"
            ).fetchone()
        assert row == ("open", "", "")
    finally:
        viewer_context.close()

    reviewer_context, reviewer_page = _new_page(browser, {"width": 1440, "height": 1000})
    try:
        h._login(reviewer_page, synthetic_running, "reviewer")
        _open_clarifications_from_sidebar(reviewer_page)
        _wait_text(reviewer_page, "Clause")
        reviewer_page.get_by_label("Your answer").fill("Reviewer UAT answer — local test only.")
        reviewer_page.get_by_role("button", name="Save answer").click()
        _wait_text(reviewer_page, "Answer saved verbatim")
        with sqlite3.connect(target / "clarifications.db") as db:
            row = db.execute(
                "SELECT status, answer, answered_by, source_revision, origin, applied_revision "
                "FROM clarification_requests WHERE run_id = 'synthetic-5.15c-clarification'"
            ).fetchone()
        assert row == (
            "answered",
            "Reviewer UAT answer — local test only.",
            "reviewer",
            5,
            "synthetic",
            5,
        )
    finally:
        reviewer_context.close()


def test_read_only_copy_removes_save_and_points_to_working_form(browser, synthetic_running) -> None:
    target = synthetic_running["target"]
    marker = target / READ_ONLY_COPY_MARKER
    marker.write_text("read-only copy for the UAT\n", encoding="utf-8")
    context, page = _new_page(browser, {"width": 1440, "height": 1000})
    try:
        h._login(page, synthetic_running, "owner")
        _open_clarifications_from_sidebar(page)
        _wait_text(page, "This Workspace copy is read-only")
        assert page.get_by_role("button", name="Save answer").count() == 0
        assert page.get_by_label("Your answer").count() == 0
        body = page.inner_text("body")
        assert "working Workspace" in body
    finally:
        context.close()
        marker.unlink(missing_ok=True)


def test_cases_and_review_pages_separate_current_case_from_demo_fixtures(
    browser, frozen_running
) -> None:
    context, page = _new_page(browser, {"width": 1440, "height": 1000})
    try:
        h._login(page, frozen_running, "owner")
        page.locator('[data-testid="stSidebar"] a').filter(
            has_text="Cases (demo fixtures)"
        ).first.click()
        page.wait_for_timeout(3500)
        _wait_text(page, "Current Scenario B case")
        _wait_text(page, "Demo fixtures — fictional Northwind Logistics cases")
        body = page.inner_text("body")
        assert "Demo fixtures — fictional Northwind Logistics cases" in body
        assert body.index("Current Scenario B case") < body.index(
            "Demo fixtures — fictional Northwind Logistics cases"
        )
        assert "Requires attention" in body  # the demo fixture list remains available
        page.get_by_role("link", name="Open the current Scenario B case").click()
        _wait_text(page, HEADLINE)

        page.locator('[data-testid="stSidebar"] a').filter(
            has_text="Review & approval (demo fixtures)"
        ).first.click()
        page.wait_for_timeout(3500)
        _wait_text(page, "Current Scenario B case — not a demo fixture")
        _wait_text(page, "Review & approval — demo fixtures")
        body = page.inner_text("body")
        assert body.index("Current Scenario B case — not a demo fixture") < body.index(
            "Demo fixture selection — fictional Northwind Logistics case"
        )
        # The demo selector still defaults to the fictional Northwind case, but it is below the
        # explicit demo-fixture heading and is not presented as the current case.
        demo_value = (
            page.locator('[data-testid="stSelectbox"]').first.locator("input").first.input_value()
        )
        assert "Customer Analytics Platform" in demo_value and "Revision 2" in demo_value
        assert HEADLINE not in body
    finally:
        context.close()
