"""Phase 5.17E — browser tests for the new Workspace views at desktop and 390 px.

The real contour is a temporary isolated copy refreshed from the live Scenario B store.  Tests do
not approve, reject or provision the real document.  Synthetic fixtures are clearly labelled
``SYNTHETIC TEST STATE`` and are used only for gate/decision demonstrations.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

playwright_api = pytest.importorskip(
    "playwright.sync_api", reason="NOT RUN: playwright is not installed"
)

from sowsprint.models import SEVERITY_RULES_VERSION  # noqa: E402
from sowsprint.review.scenario_b_audit_trail import write_audit_record  # noqa: E402
from sowsprint.review.scenario_b_rules import SCENARIO_B_RULES_VERSION  # noqa: E402
from sowsprint.workspace.browser import launch_chromium  # noqa: E402
from sowsprint.workspace.config import WorkspaceConfig  # noqa: E402
from sowsprint.workspace.insights import (  # noqa: E402
    consolidate_findings,
    load_audit_bundle,
    load_plan_binding,
)
from sowsprint.workspace.local_auth import (  # noqa: E402
    create_local_accounts,
    load_local_accounts,
)
from sowsprint.workspace.refresh import refresh_real_workspace  # noqa: E402
from sowsprint.workspace.roles import OWNER_DEMO_ROLES  # noqa: E402
from sowsprint.workspace.service import WorkspaceService  # noqa: E402
from sowsprint.workspace.synthetic import (  # noqa: E402
    CLARIFICATION,
    READY_A,
    READY_C,
    REVIEW_REQUIRED,
    build_workspace,
    reset_synthetic_decisions,
)

ROOT = Path(__file__).resolve().parents[1]
# Frozen Revision 7 fixture from 8071198 (kept on Rev7 while Phase 5.18 advances the live store).
LIVE = ROOT / "tests" / "fixtures" / "uat_workspace_517" / "scenario_b_live"
ACCOUNTS = [
    {"username": "owner", "display_name": "Owner Account", "role": OWNER_DEMO_ROLES},
]
VIEWPORTS = [
    pytest.param({"width": 1440, "height": 1000}, id="desktop"),
    pytest.param({"width": 390, "height": 844}, id="mobile"),
]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _start_server(target: Path, root: Path) -> dict:
    port = _free_port()
    log_path = target / "streamlit-test.log"
    log = log_path.open("w", encoding="utf-8")
    process = subprocess.Popen(
        [
            sys.executable,
            str(ROOT / "scripts" / "phase516d_workspace_launch.py"),
            "--target",
            str(target),
            "--root",
            str(root),
            "--port",
            str(port),
        ],
        cwd=ROOT,
        env=os.environ.copy(),
        stdout=log,
        stderr=subprocess.STDOUT,
        text=True,
    )
    url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 120
    ready = False
    while time.monotonic() < deadline:
        if process.poll() is not None:
            break
        try:
            with urllib.request.urlopen(url, timeout=5) as response:
                if response.status == 200:
                    ready = True
                    break
        except Exception:
            time.sleep(1)
    if not ready:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
        log.flush()
        log.close()
        tail = log_path.read_text(encoding="utf-8", errors="replace")[-2000:]
        pytest.fail(f"Workspace did not become ready at {url}.\n{tail}")
    credentials = {
        entry["username"]: entry for entry in load_local_accounts(root / "local-auth-credentials.json")
    }
    return {
        "target": target,
        "root": root,
        "url": url,
        "credentials": credentials,
        "process": process,
        "log": log,
    }


def _stop_server(running: dict) -> None:
    process = running["process"]
    process.terminate()
    try:
        process.wait(timeout=20)
    except subprocess.TimeoutExpired:
        process.kill()
    running["log"].close()


def _config(target: Path, *, synthetic: bool = False) -> WorkspaceConfig:
    return WorkspaceConfig(
        store_root=target,
        runs_db=target / "runs.db",
        clarifications_db=target / "clarifications.db",
        review_db=target / "review_workflow.db",
        provisioning_db=target / "provisioning.db",
        checkpoint_url=f"sqlite:///{target / 'checkpoints.db'}",
        audit_trail=target / "audit-trail",
        label="SYNTHETIC TEST STATE" if synthetic else "REAL SCENARIO B REVIEW CONTOUR",
        synthetic=synthetic,
    )


def _build_synthetic_diagnostic_block(target: Path) -> dict:
    """A SYNTHETIC TEST STATE fixture: primary PASS, diagnostics complete but with findings.

    This isolates the server-side rule that unresolved diagnostic findings block approval even
    when the primary audit itself passes.  The fixture is built only inside a pytest temporary
    directory and uses the synthetic builder's own labelled stores.
    """
    build_workspace(target, copy_live=False, live_root=LIVE)
    runs_db = target / "runs.db"
    connection = sqlite3.connect(runs_db)
    try:
        row = connection.execute(
            "SELECT audit_report, document, snapshot_hash, audit_id FROM revisions "
            "WHERE run_id = ?",
            (READY_A,),
        ).fetchone()
        assert row is not None
        report = json.loads(row[0])
        document = json.loads(row[1])
        digest = str(row[2])
        audit_id = str(row[3])
        report.pop("audit_group", None)
        findings = [
            {
                "category": "ambiguity",
                "severity": "medium",
                "location": "Synthetic diagnostic clause 1",
                "description": (
                    "SYNTHETIC TEST STATE — diagnostic finding 1; not a finding about the real "
                    "Scenario B document."
                ),
                "evidence": "Synthetic fixture only.",
                "remediation": "Synthetic fixture only.",
            },
            {
                "category": "commercial_risk",
                "severity": "medium",
                "location": "Synthetic diagnostic clause 2",
                "description": (
                    "SYNTHETIC TEST STATE — diagnostic finding 2; not a finding about the real "
                    "Scenario B document."
                ),
                "evidence": "Synthetic fixture only.",
                "remediation": "Synthetic fixture only.",
            },
        ]
        audit_root = target / "audit-trail"
        shutil.rmtree(audit_root, ignore_errors=True)
        audit_root.mkdir(parents=True)
        group_id = "synthetic-diagnostic-block-group"
        entries: list[dict] = []
        for ordinal, role in ((1, "primary"), (2, "diagnostic"), (3, "diagnostic")):
            diagnostic = role == "diagnostic"
            execution = "PASS"
            quality = "PASS"
            acceptance = "ACCEPTED"
            verdict_findings = [findings[ordinal - 2]] if diagnostic else []
            final_verdict = {
                **report,
                "audit_execution_status": execution,
                "document_quality_status": quality,
                "candidate_acceptance_status": acceptance,
                "audit_status": "FAIL" if diagnostic else report.get("audit_status", "PASS"),
                "audit_status_reason": (
                    "SYNTHETIC TEST STATE — diagnostic findings remain" if diagnostic else ""
                ),
                "findings": verdict_findings,
                "human_approval_status": "NOT_REQUESTED",
                "publication_eligibility": "NOT_ELIGIBLE",
                "synthetic": True,
            }
            record = write_audit_record(
                audit_root,
                audit_id=audit_id,
                run_id=READY_A,
                revision_number=5,
                attempt=ordinal,
                input_document=document,
                blueprint={"synthetic": True},
                evidence_block="SYNTHETIC TEST STATE — diagnostic-block fixture.",
                template_rules={
                    "rules_version": SCENARIO_B_RULES_VERSION,
                    "synthetic": True,
                },
                critic_request={"synthetic": True, "audit_role": role},
                raw_response_text="SYNTHETIC TEST STATE — diagnostic-block fixture.",
                parsed_response={"synthetic": True, "audit_role": role},
                calibration={
                    "severity_rules_version": SEVERITY_RULES_VERSION,
                    "synthetic": True,
                },
                deterministic_checks=[],
                final_verdict=final_verdict,
                snapshot_digest=digest,
                identifiers={
                    "run_id": READY_A,
                    "session_id": f"synthetic-diagnostic-block-{ordinal}",
                    "revision": 5,
                    "audit_role": role,
                    "audit_ordinal": ordinal,
                    "primary_or_diagnostic": role,
                    "audit_id": audit_id,
                    "audit_group_id": group_id,
                    "snapshot_hash": digest,
                    "model": "SYNTHETIC TEST STATE — no model was called",
                    "synthetic": True,
                },
                cost={"synthetic": True, "cost_usd": 0.0},
                provenance={"synthetic_test_state": True, "audit_role": role},
            )
            blocking = sum(
                1
                for item in verdict_findings
                if str(item.get("severity") or "").lower() in {"high", "critical"}
            )
            entries.append(
                {
                    "role": role,
                    "audit_entry_id": record["audit_entry_id"],
                    "audit_id": audit_id,
                    "snapshot_digest": digest,
                    "rules_version": SCENARIO_B_RULES_VERSION,
                    "severity_rules_version": SEVERITY_RULES_VERSION,
                    "results": {
                        "audit_execution_status": execution,
                        "document_quality_status": quality,
                        "candidate_acceptance_status": acceptance,
                        "findings_count": len(verdict_findings),
                        "blocking_findings_count": blocking,
                        "quality_score": 0.95,
                        "grounding_ratio": 1.0,
                    },
                }
            )
        report["audit_group"] = {
            "audit_group_id": group_id,
            "audit_id": audit_id,
            "primary_audit_entry_id": entries[0]["audit_entry_id"],
            "diagnostic_audit_entry_ids": [
                item["audit_entry_id"] for item in entries[1:]
            ],
            "snapshot_digest": digest,
            "rules_version": SCENARIO_B_RULES_VERSION,
            "severity_rules_version": SEVERITY_RULES_VERSION,
            "audits": entries,
        }
        connection.execute(
            "UPDATE revisions SET audit_report = ? WHERE run_id = ?",
            (json.dumps(report, ensure_ascii=False), READY_A),
        )
        connection.execute(
            "UPDATE runs SET title = ? WHERE run_id = ?",
            (
                "SYNTHETIC TEST STATE — Primary PASS, diagnostic findings block",
                READY_A,
            ),
        )
        connection.commit()
    finally:
        connection.close()
    return {"audit_group_id": group_id, "diagnostic_findings": 2}


@pytest.fixture(scope="module")
def real_running(tmp_path_factory: pytest.TempPathFactory) -> dict:
    root = tmp_path_factory.mktemp("phase517e-real-browser")
    target = root / "real"
    refresh_real_workspace(target, live_root=LIVE)
    create_local_accounts(
        root / "local-auth-credentials.json",
        root / "local-auth-users.json",
        ACCOUNTS,
    )
    running = _start_server(target, root)
    try:
        yield running
    finally:
        _stop_server(running)


@pytest.fixture(scope="module")
def synthetic_running(tmp_path_factory: pytest.TempPathFactory) -> dict:
    root = tmp_path_factory.mktemp("phase517e-synthetic-browser")
    target = root / "synthetic"
    build_workspace(target, copy_live=False, live_root=LIVE)
    create_local_accounts(
        root / "local-auth-credentials.json",
        root / "local-auth-users.json",
        ACCOUNTS,
    )
    running = _start_server(target, root)
    try:
        yield running
    finally:
        _stop_server(running)


@pytest.fixture(scope="module")
def diagnostic_running(tmp_path_factory: pytest.TempPathFactory) -> dict:
    root = tmp_path_factory.mktemp("phase517e-diagnostic-browser")
    target = root / "synthetic"
    fixture = _build_synthetic_diagnostic_block(target)
    create_local_accounts(
        root / "local-auth-credentials.json",
        root / "local-auth-users.json",
        ACCOUNTS,
    )
    running = _start_server(target, root)
    running["fixture"] = fixture
    try:
        yield running
    finally:
        _stop_server(running)


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright

    playwright = sync_playwright().start()
    instance = None
    try:
        try:
            instance = launch_chromium(playwright)
        except Exception as exc:  # pragma: no cover - host without a browser
            pytest.skip(f"NOT RUN: cannot launch Chromium ({exc})")
        yield instance
        if instance is not None:
            instance.close()
    finally:
        playwright.stop()


@pytest.fixture(autouse=True)
def _reset_synthetic(synthetic_running) -> None:
    reset_synthetic_decisions(
        synthetic_running["target"], run_ids=(READY_C, REVIEW_REQUIRED, CLARIFICATION)
    )
    yield
    reset_synthetic_decisions(
        synthetic_running["target"], run_ids=(READY_C, REVIEW_REQUIRED, CLARIFICATION)
    )


def _wait_text(page, text: str, timeout: int = 30000) -> None:
    page.wait_for_function(
        "(text) => document.body && document.body.innerText.includes(text)",
        arg=text,
        timeout=timeout,
    )


def _login(page, running: dict) -> None:
    page.goto(
        running["url"].rstrip("/") + "/Run_Approval",
        wait_until="load",
        timeout=120000,
    )
    page.wait_for_timeout(4000)
    _wait_text(page, "Sign in to review")
    credentials = running["credentials"]["owner"]
    page.get_by_label("Username").fill(credentials["username"])
    page.get_by_label("Password").first.fill(credentials["password"])
    page.get_by_role("button", name="Sign in").click()
    page.wait_for_timeout(6000)
    _wait_text(page, "Signed in as")


def _new_page(browser, viewport: dict):
    context = browser.new_context(
        viewport=viewport,
        is_mobile=viewport["width"] < 500,
        has_touch=viewport["width"] < 500,
        accept_downloads=True,
    )
    return context, context.new_page()


def _assert_no_horizontal_overflow(page, width: int) -> None:
    dimensions = page.evaluate(
        "() => ({scroll: document.documentElement.scrollWidth, "
        "client: document.documentElement.clientWidth})"
    )
    assert dimensions["client"] == width
    assert dimensions["scroll"] <= dimensions["client"] + 1, dimensions


def _expected_real(running: dict):
    target = running["target"]
    config = _config(target)
    service = WorkspaceService(config)
    case = service.case(service.runs()[0].run_id)
    assert case is not None
    bundle = load_audit_bundle(config, case)
    return service, case, bundle


def _open_summary(page, text: str) -> None:
    summary = page.locator("summary").filter(has_text=text).first
    summary.wait_for(timeout=15000)
    summary.scroll_into_view_if_needed()
    summary.click()
    page.wait_for_timeout(800)


def _select_run(page, title_fragment: str, expected_text: str) -> None:
    selectbox = page.locator('[data-testid="stSelectbox"]').first
    selectbox.wait_for(state="visible", timeout=30000)
    selectbox.scroll_into_view_if_needed()
    selectbox.click()
    option = page.get_by_role("option").filter(has_text=title_fragment).first
    option.wait_for(timeout=15000)
    option.scroll_into_view_if_needed()
    option.click()
    page.wait_for_timeout(3500)
    _wait_text(page, expected_text)


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_real_three_audits_and_consolidated_findings(
    browser, real_running, viewport
) -> None:
    context, page = _new_page(browser, viewport)
    try:
        _login(page, real_running)
        _wait_text(page, "REAL SCENARIO B REVIEW CONTOUR")
        _, case, bundle = _expected_real(real_running)
        body = page.inner_text("body")
        assert case.revision_label in body
        assert case.business_status in body
        # The internal hash is hidden from the primary view and remains available in the
        # collapsed technical details (Phase 5.17 UAT UX).
        _open_summary(page, "Technical details — revision index, digest and run id")
        body = page.inner_text("body")
        assert case.snapshot_digest in body
        assert "Primary audit (audit 1)" in body
        assert "Diagnostic audits (audits 2 and 3)" in body
        assert "Approved by" not in body
        approve = page.get_by_role("button", name="Approve this revision")
        if approve.count():
            assert approve.is_disabled()
        if bundle.diagnostic_findings and any(
            "diagnostic" in f"{check.code} {check.label}".lower() and not check.ok
            for check in case.gate.checks
        ):
            assert "Diagnostic audits block approval" in body

        page.get_by_role("tab", name="Three audits").click()
        _wait_text(page, "Three audits — primary and diagnostics")
        page.wait_for_timeout(1200)
        body = page.inner_text("body")
        assert f"`{bundle.primary.entry_id}`" in body or bundle.primary.entry_id in body
        for diagnostic in bundle.diagnostics:
            assert diagnostic.label in body
        if bundle.diagnostics[0].found:
            _open_summary(page, "Diagnostic audit 1")
            body = page.inner_text("body")
            assert bundle.diagnostics[0].entry_id in body
            assert "Raw verdict" in body and "Deterministic verdict" in body
        if bundle.diagnostics[1].found:
            _open_summary(page, "Diagnostic audit 2")
            body = page.inner_text("body")
            assert bundle.diagnostics[1].entry_id in body

        page.get_by_role("tab", name="Consolidated findings").click()
        _wait_text(page, "Consolidated findings")
        page.wait_for_timeout(1200)
        body = page.inner_text("body")
        findings = consolidate_findings(bundle)
        for finding in findings[:4]:
            assert finding.finding_id in body
        if findings:
            assert "Severity" in body and "Classification" in body
            assert "Sources" in body
        _assert_no_horizontal_overflow(page, viewport["width"])
    finally:
        context.close()


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_real_checks_plan_downloads_and_clarification_history(
    browser, real_running, viewport
) -> None:
    from docx import Document

    context, page = _new_page(browser, viewport)
    try:
        _login(page, real_running)
        _, case, bundle = _expected_real(real_running)
        plan = load_plan_binding(_config(real_running["target"]), case, bundle)
        page.get_by_role("tab", name="Checks & dry-run plan").click()
        _wait_text(page, "Mandatory checks — status dashboard")
        page.wait_for_timeout(1200)
        body = page.inner_text("body")
        for label in (
            "Deterministic checks",
            "Semantic evidence",
            "Audit-trail integrity",
            "Commercial integrity",
            "PDF / Word consistency",
            "Approval gates (server-side)",
            "Jira/Notion dry-run plan — preliminary",
        ):
            assert label in body
        assert plan.available and plan.bound
        assert "BOUND" in body
        assert case.snapshot_digest in body
        assert plan.freeze_entry_id in body

        page.get_by_role("tab", name="Review & decision").click()
        page.wait_for_timeout(1500)
        _wait_text(page, "Downloads")
        with page.expect_download(timeout=60000) as info:
            page.get_by_role("button", name="Download contract PDF", exact=True).click()
        pdf = info.value
        pdf_bytes = Path(pdf.path()).read_bytes()
        assert pdf_bytes.startswith(b"%PDF-") and len(pdf_bytes) > 10_000
        with page.expect_download(timeout=60000) as info:
            page.get_by_role("button", name="Download contract Word", exact=True).click()
        word_download = info.value
        word_bytes = Path(word_download.path()).read_bytes()
        assert word_bytes.startswith(b"PK") and len(word_bytes) > 10_000
        word = Document(io.BytesIO(word_bytes))
        word_text = "\n".join(paragraph.text for paragraph in word.paragraphs)
        assert f"User-facing Workspace revision: {case.revision_label}" in word_text
        assert (
            "This editable Word rendering is generated from the same canonical SOW content"
            in word_text
        )
        assert str((case.revision.document or {}).get("title") or "") in word_text

        _wait_text(page, "Clarification question/answer history")
        _open_summary(page, "Answered / closed requests")
        page.wait_for_timeout(1000)
        body = page.inner_text("body")
        assert "Decision mapping:" in body
        requests, error = WorkspaceService(_config(real_running["target"])).clarifications(
            case.run_id
        )
        assert error == ""
        assert f"Clarification question/answer history ({len(requests)})" in body
        _assert_no_horizontal_overflow(page, viewport["width"])
    finally:
        context.close()


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_real_revision_diff_presets_for_latest_and_first_revision(
    browser, real_running, viewport
) -> None:
    context, page = _new_page(browser, viewport)
    try:
        _login(page, real_running)
        _, case, _ = _expected_real(real_running)
        latest = case.revision_number
        assert latest >= 2
        assert latest == 7, "the working real contour should be on Scenario B Revision 7"
        page.get_by_role("tab", name="Revision history & diffs").click()
        _wait_text(page, "Diff between revisions")
        page.wait_for_timeout(1200)
        page.get_by_role(
            "button", name=f"Show Revision {latest - 1} → Revision {latest}", exact=True
        ).click()
        page.get_by_role(
            "heading", name=f"Revision {latest - 1} → Revision {latest}", exact=True
        ).wait_for(timeout=30000)
        page.wait_for_timeout(500)
        assert f"Revision {latest - 1} → Revision {latest}" in page.inner_text("body")

        page.get_by_role(
            "button", name=f"Show Revision 1 → Revision {latest}", exact=True
        ).click()
        page.get_by_role(
            "heading", name=f"Revision 1 → Revision {latest}", exact=True
        ).wait_for(timeout=30000)
        page.wait_for_timeout(500)
        assert f"Revision 1 → Revision {latest}" in page.inner_text("body")
        _assert_no_horizontal_overflow(page, viewport["width"])
    finally:
        context.close()


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_synthetic_primary_pass_with_diagnostic_findings_is_blocked(
    browser, diagnostic_running, viewport
) -> None:
    context, page = _new_page(browser, viewport)
    try:
        _login(page, diagnostic_running)
        _select_run(
            page,
            "Primary PASS, diagnostic findings block",
            "Review required",
        )
        body = page.inner_text("body")
        assert "SYNTHETIC TEST STATE" in body
        assert "Diagnostic audits block approval" in body
        assert "2 unresolved diagnostic finding(s)" in body
        approve = page.get_by_role("button", name="Approve this revision")
        if approve.count():
            assert approve.is_disabled()
        page.get_by_role("tab", name="Three audits").click()
        _wait_text(page, "Audit group and cost")
        page.wait_for_timeout(1000)
        body = page.inner_text("body")
        assert "Primary audit" in body
        assert "Diagnostic audit 1" in body and "Diagnostic audit 2" in body
        assert "explicit binding: PASS" in body
        assert "1 finding(s)" in body
        _assert_no_horizontal_overflow(page, viewport["width"])
    finally:
        context.close()


def test_synthetic_positive_state_is_labelled_and_approvable(
    browser, synthetic_running
) -> None:
    context, page = _new_page(browser, {"width": 1440, "height": 1000})
    try:
        _login(page, synthetic_running)
        _wait_text(page, "SYNTHETIC TEST STATE")
        for _attempt in range(3):
            selectbox = page.locator('[data-testid="stSelectbox"]').first
            selectbox.click()
            try:
                page.get_by_role("option").first.wait_for(timeout=5000)
                break
            except Exception:
                page.wait_for_timeout(1000)
        page.get_by_role("option").filter(has_text="Ready for approval C").first.click()
        page.wait_for_timeout(3000)
        _wait_text(page, "Ready for approval")
        body = page.inner_text("body")
        assert "SYNTHETIC TEST STATE" in body
        approve = page.get_by_role("button", name="Approve this revision")
        assert approve.count() == 1 and approve.is_enabled()
        assert "Diagnostic audits (audits 2 and 3)" in body
        page.get_by_role("tab", name="Three audits").click()
        _wait_text(page, "Audit group and cost")
        page.wait_for_timeout(1000)
        body = page.inner_text("body")
        assert "Diagnostic audit 1" in body and "Diagnostic audit 2" in body
        assert "not present" not in body.lower()
        assert "Diagnostic audits block approval" not in body
    finally:
        context.close()
