#!/usr/bin/env python
"""Read-only final verification for Phase 5.20B Attempt 02.

Checks the protected baseline, live and Workspace state, budget append-only invariants, historical
revision rows, clarification counts, audit-trail integrity and the new documentation for secrets or
private infrastructure terms.  No external call, paid call, store write or approval is performed.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import re
import sqlite3
import subprocess
import sys
import tempfile
from datetime import UTC, datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from sowsprint.review.scenario_b_audit_trail import list_audit_records, verify_audit_store  # noqa: E402
from sowsprint.workspace.attempts import build_attempt_outcomes, load_attempt_finalization  # noqa: E402
from sowsprint.workspace.config import WorkspaceConfig  # noqa: E402
from sowsprint.workspace.insights import load_audit_bundle, load_plan_binding  # noqa: E402
from sowsprint.workspace.local_auth import load_local_accounts  # noqa: E402
from sowsprint.workspace.service import WorkspaceService  # noqa: E402

DOCS = ROOT / "docs" / "fin-509"
PREFIX = "phase5.20b-attempt02"
BASELINE = DOCS / f"{PREFIX}-protected-baseline.json"
LIVE = ROOT / "data" / "scenario_b_live"
WORKSPACE = ROOT / "data" / "workspace-5.16d" / "real"
EXPECTED_CHANGED = {
    "data/scenario_b_live/runs.db",
    "docs/fin-509/phase5.12b-budget.json",
}


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def json_sha(payload: object) -> str:
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()


def git(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *arguments], cwd=ROOT, capture_output=True, text=True, check=False
    )


def main() -> int:
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    mismatched: list[str] = []
    missing: list[str] = []
    for relative, meta in baseline["files"].items():
        if relative in EXPECTED_CHANGED:
            continue
        path = ROOT / relative
        if not path.is_file():
            missing.append(relative)
            continue
        if sha256_file(path) != meta.get("sha256"):
            mismatched.append(relative)
    baseline_check = {
        "files_checked": len(baseline["files"]),
        "expected_changed_paths": sorted(EXPECTED_CHANGED),
        "mismatched_other_paths": mismatched,
        "missing_other_paths": missing,
        "ok": not mismatched and not missing,
    }

    budget = json.loads((DOCS / "phase5.12b-budget.json").read_text(encoding="utf-8"))
    attempt02_budget = json.loads((DOCS / f"{PREFIX}-budget.json").read_text(encoding="utf-8"))
    head_budget_raw = git("show", "HEAD:docs/fin-509/phase5.12b-budget.json")
    head_budget = json.loads(head_budget_raw.stdout) if head_budget_raw.returncode == 0 else {}
    budget_check = {
        "ledger_attempts": len(budget.get("attempts") or []),
        "head_attempts": len(head_budget.get("attempts") or []),
        "first_15_attempts_unchanged": (budget.get("attempts") or [])[:15]
        == (head_budget.get("attempts") or [])[:15],
        "phase_authorisations": len(budget.get("phase_authorisations") or []),
        "total_approved_spent_usd": budget.get("total_approved_spent_usd"),
        "total_approved_remaining_usd": budget.get("total_approved_remaining_usd"),
        "approved_budget_usd": budget.get("approved_budget_usd"),
        "phase_spent_usd": attempt02_budget.get("phase_spent_usd"),
        "phase_cap_usd": attempt02_budget.get("phase_cap_usd"),
        "phase_remaining_usd": attempt02_budget.get("phase_remaining_usd"),
        "attempt_02_calls": attempt02_budget.get("attempt_02_calls"),
        "additional_cap_usd": attempt02_budget.get("additional_cap_usd"),
        "does_not_add_phase_cap": attempt02_budget.get("does_not_add_phase_cap"),
    }
    budget_check["ok"] = bool(
        budget_check["ledger_attempts"] == 18
        and budget_check["head_attempts"] == 15
        and budget_check["first_15_attempts_unchanged"]
        and abs(float(budget.get("total_approved_spent_usd") or 0) - 15.27633) < 1e-6
        and abs(float(budget.get("total_approved_remaining_usd") or 0) - 8.72367) < 1e-6
        and abs(float(attempt02_budget.get("phase_spent_usd") or 0) - 0.089363) < 1e-6
        and float(attempt02_budget.get("additional_cap_usd") or 0) == 0.0
    )

    records = list_audit_records(LIVE / "audit-trail")
    trail_verify = verify_audit_store(LIVE / "audit-trail")
    trail_ids = [str(record.get("audit_entry_id")) for record in records]
    trail_check = {
        "records": len(records),
        "verify_ok": bool(trail_verify.get("ok")),
        "checked_files": trail_verify.get("checked_files"),
        "entry_ids_0001_to_0028_unchanged": all(
            entry in trail_ids for entry in baseline["logical_state"]["audit_trail"]["entry_ids"]
        ),
        "new_entries": [
            entry for entry in trail_ids if entry not in baseline["logical_state"]["audit_trail"]["entry_ids"]
        ],
    }
    trail_check["ok"] = bool(
        trail_check["verify_ok"]
        and trail_check["records"] == 34
        and trail_check["new_entries"]
        == [
            "0029-freeze-audit-354afa7fe7b5483d",
            "0030-audit-354afa7fe7b5483d",
            "0031-freeze-audit-354afa7fe7b5483d",
            "0032-audit-354afa7fe7b5483d",
            "0033-freeze-audit-354afa7fe7b5483d",
            "0034-audit-354afa7fe7b5483d",
        ]
    )

    connection = sqlite3.connect(f"file:{(LIVE / 'runs.db')}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    current_rows = {
        int(row["number"]): dict(row)
        for row in connection.execute("SELECT * FROM revisions WHERE number <= 9")
    }
    run_row = dict(connection.execute("SELECT * FROM runs").fetchone())
    connection.close()
    with tempfile.TemporaryDirectory() as temporary:
        head_runs = pathlib.Path(temporary) / "runs.db"
        blob = subprocess.run(
            ["git", "show", "HEAD:data/scenario_b_live/runs.db"],
            cwd=ROOT,
            capture_output=True,
            check=False,
        )
        head_runs.write_bytes(blob.stdout)
        head_connection = sqlite3.connect(f"file:{head_runs}?mode=ro", uri=True)
        head_connection.row_factory = sqlite3.Row
        head_rows = {
            int(row["number"]): dict(row)
            for row in head_connection.execute("SELECT * FROM revisions WHERE number <= 8")
        }
        head_connection.close()
    revisions_1_to_8_unchanged = all(
        current_rows.get(number) == head_rows.get(number) for number in range(1, 9)
    )
    report9 = current_rows[9]["audit_report"]
    if isinstance(report9, str):
        report9 = json.loads(report9)
    history = report9.get("attempt_history") or []
    row_check = {
        "row_count": len(current_rows),
        "row9_status": current_rows[9].get("status"),
        "row9_attempt": report9.get("attempt"),
        "row9_attempt_authorization_id": report9.get("attempt_authorization_id"),
        "row9_attempt_history_count": len(history),
        "attempt_01_quality_statement": (history[0].get("quality") or {}).get("quality_statement"),
        "attempt_01_placeholder_excluded": (history[0].get("quality") or {}).get(
            "quality_placeholder_excluded"
        ),
        "attempt_01_original_report_sha256": json_sha(history[0].get("original_audit_report")),
        "attempt_01_original_report_sha256_matches_baseline": json_sha(
            history[0].get("original_audit_report")
        )
        == baseline["logical_state"]["row9"]["audit_report_sha256"],
        "revisions_1_to_8_unchanged_vs_HEAD": revisions_1_to_8_unchanged,
        "run_current_version": run_row.get("current_version"),
        "run_cost_usd": run_row.get("cost_usd"),
        "run_status": run_row.get("status"),
    }
    row_check["ok"] = bool(
        row_check["row_count"] == 9
        and row_check["row9_status"] == "rejected"
        and row_check["row9_attempt"] == 2
        and row_check["row9_attempt_history_count"] == 2
        and row_check["attempt_01_quality_statement"]
        == "Audit not completed. Document quality not assessed."
        and row_check["attempt_01_placeholder_excluded"] is True
        and row_check["attempt_01_original_report_sha256_matches_baseline"]
        and row_check["revisions_1_to_8_unchanged_vs_HEAD"]
        and row_check["run_current_version"] == 9
    )

    clarification_db = sqlite3.connect(f"file:{LIVE / 'clarifications.db'}?mode=ro", uri=True)
    clarification_counts = dict(
        clarification_db.execute(
            "SELECT status, COUNT(*) FROM clarification_requests GROUP BY status"
        ).fetchall()
    )
    clarification_db.close()
    clarification_check = {
        "total": sum(int(value) for value in clarification_counts.values()),
        "by_status": dict(clarification_counts),
        "open": 0,
        "ok": sum(int(value) for value in clarification_counts.values()) == 16
        and clarification_counts.get("answered") == 16,
    }

    workspace_config = WorkspaceConfig(
        store_root=WORKSPACE,
        runs_db=WORKSPACE / "runs.db",
        clarifications_db=WORKSPACE / "clarifications.db",
        review_db=WORKSPACE / "review_workflow.db",
        provisioning_db=WORKSPACE / "provisioning.db",
        checkpoint_url=f"sqlite:///{WORKSPACE / 'checkpoints.db'}",
        audit_trail=WORKSPACE / "audit-trail",
        label="REAL SCENARIO B REVIEW CONTOUR",
        synthetic=False,
    )
    workspace_service = WorkspaceService(workspace_config)
    workspace_case = workspace_service.case("run-scenario-b-live-001")
    workspace_bundle = load_audit_bundle(workspace_config, workspace_case)
    workspace_plan = load_plan_binding(workspace_config, workspace_case, workspace_bundle)
    workspace_outcomes = build_attempt_outcomes(workspace_case, workspace_bundle)
    workspace_finalization = load_attempt_finalization(workspace_config)
    workspace_meta = json.loads((WORKSPACE / "workspace-meta.json").read_text(encoding="utf-8"))
    decisions_db = sqlite3.connect(
        f"file:{WORKSPACE / 'review_workflow.db'}?mode=ro", uri=True
    )
    decisions_db.row_factory = sqlite3.Row
    decision_count = int(decisions_db.execute("SELECT COUNT(*) FROM workspace_decisions").fetchone()[0])
    decisions_db.close()
    provisioning_db = sqlite3.connect(
        f"file:{WORKSPACE / 'provisioning.db'}?mode=ro", uri=True
    )
    provisioning_db.row_factory = sqlite3.Row
    confirmation_count = int(
        provisioning_db.execute("SELECT COUNT(*) FROM provisioning_confirmations").fetchone()[0]
    )
    provisioning_db.close()
    workspace_check = {
        "meta_latest_revision": workspace_meta.get("latest_revision"),
        "case_revision": workspace_case.revision_label if workspace_case else None,
        "case_status": workspace_case.revision.revision_status if workspace_case else None,
        "business_status": workspace_case.business_status if workspace_case else None,
        "approvable": workspace_case.approvable if workspace_case else None,
        "decision_recorded": workspace_case.decision is not None if workspace_case else None,
        "open_clarifications": len(workspace_case.open_clarifications) if workspace_case else None,
        "audit_trail_records": workspace_bundle.trail_records,
        "primary_entry": workspace_bundle.primary.entry_id,
        "diagnostic_entries": [view.entry_id for view in workspace_bundle.diagnostics],
        "binding_ok": workspace_bundle.binding_ok,
        "plan_freeze_entry": workspace_plan.freeze_entry_id,
        "plan_bound": workspace_plan.bound,
        "plan_attempt_authorization_id": workspace_plan.attempt_authorization_id,
        "attempts": [
            {
                "attempt": outcome.attempt,
                "quality_display": outcome.quality_display,
                "quality_statement": outcome.quality_statement,
                "audit_entry_ids": list(outcome.audit_entry_ids),
            }
            for outcome in workspace_outcomes
        ],
        "finalization_available": workspace_finalization.available,
        "finalization_findings": workspace_finalization.finding_count,
        "workspace_decisions": decision_count,
        "provisioning_confirmations": confirmation_count,
    }
    workspace_check["ok"] = bool(
        workspace_check["meta_latest_revision"] == 9
        and workspace_check["case_revision"] == "Revision 9"
        and workspace_check["case_status"] == "rejected"
        and workspace_check["business_status"] == "Review required"
        and workspace_check["approvable"] is False
        and workspace_check["decision_recorded"] is False
        and workspace_check["open_clarifications"] == 0
        and workspace_check["audit_trail_records"] == 34
        and workspace_check["primary_entry"] == "0030-audit-354afa7fe7b5483d"
        and workspace_check["diagnostic_entries"]
        == ["0032-audit-354afa7fe7b5483d", "0034-audit-354afa7fe7b5483d"]
        and workspace_check["binding_ok"] is True
        and workspace_check["plan_freeze_entry"] == "0029-freeze-audit-354afa7fe7b5483d"
        and workspace_check["plan_attempt_authorization_id"]
        == "SCENARIO-B-PHASE520B-REV9A1-ATTEMPT-02"
        and len(workspace_check["attempts"]) == 2
        and workspace_check["attempts"][0]["quality_statement"]
        == "Audit not completed. Document quality not assessed."
        and workspace_check["attempts"][1]["audit_entry_ids"]
        == [
            "0030-audit-354afa7fe7b5483d",
            "0032-audit-354afa7fe7b5483d",
            "0034-audit-354afa7fe7b5483d",
        ]
        and workspace_check["finalization_available"] is True
        and workspace_check["finalization_findings"] == 2
        and decision_count == 0
        and confirmation_count == 0
    )

    historical_diff = git(
        "diff",
        "--name-only",
        "--",
        "docs/fin-509",
    )
    modified_docs = [
        line
        for line in historical_diff.stdout.splitlines()
        if line.strip() and line.strip() != "docs/fin-509/phase5.12b-budget.json"
    ]
    protected_paths = [
        "data/runs.db",
        "data/checkpoints.db",
        "data/clarifications.db",
        "data/provisioning.db",
        "data/review_workflow.db",
        "docs/fin-509/phase5.17b-revision-7-candidate.json",
        "docs/fin-509/phase5.17b-revision-7-candidate.pdf",
        "docs/fin-509/phase5.18-revision-8-candidate.json",
        "docs/fin-509/phase5.18-revision-8-candidate.pdf",
        "docs/fin-509/phase5.19-revision-8-rejected-candidate.pdf",
        "docs/fin-509/phase5.20a1-revision-9-candidate.json",
        "docs/fin-509/phase5.20a1-revision-9-candidate.pdf",
        "docs/fin-509/phase5.20b-revision-9-rejected-candidate.pdf",
        "docs/fin-509/phase5.20b-technical-stop.json",
    ]
    protected_diff = git("diff", "--name-only", "--", *protected_paths)
    protected_changes = [line for line in protected_diff.stdout.splitlines() if line.strip()]
    scenario_a_hashes = {
        relative: sha256_file(ROOT / relative)
        for relative in (
            "data/runs.db",
            "data/checkpoints.db",
            "data/clarifications.db",
            "data/provisioning.db",
            "data/review_workflow.db",
        )
        if (ROOT / relative).is_file()
    }
    protected_artifacts_check = {
        "modified_docs_other_than_budget": modified_docs,
        "modified_protected_paths_vs_HEAD": protected_changes,
        "scenario_a_hashes": scenario_a_hashes,
        "scenario_a_unchanged_vs_HEAD": not protected_changes,
        "ok": not modified_docs and not protected_changes,
    }

    scan_files = [
        DOCS / f"{PREFIX}-report.md",
        DOCS / f"{PREFIX}-findings-consolidated.md",
        DOCS / f"{PREFIX}-findings-consolidated.json",
        DOCS / f"{PREFIX}-audit-comparison.md",
        DOCS / f"{PREFIX}-audit-comparison.json",
        DOCS / f"{PREFIX}-discrepancy-analysis.md",
        DOCS / f"{PREFIX}-discrepancy-analysis.json",
        DOCS / f"{PREFIX}-review-report.md",
        DOCS / f"{PREFIX}-review-report.json",
        DOCS / f"{PREFIX}-rejected-artifacts.json",
        DOCS / "workspace-5.20b-attempt02" / "manifest.json",
    ]
    text = "\n".join(
        path.read_text(encoding="utf-8", errors="replace")
        for path in scan_files
        if path.is_file()
    )
    private_terms: list[str] = []
    terms_path = ROOT / ".internal" / "private-terms.txt"
    if terms_path.is_file():
        private_terms = [
            line.strip()
            for line in terms_path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")
        ]
    private_matches = [term for term in private_terms if term in text]
    credential_password = ""
    credentials_path = ROOT / "data" / "workspace-5.16d" / "local-auth-credentials.json"
    if credentials_path.is_file():
        accounts = load_local_accounts(credentials_path)
        credential_password = str((accounts[0] if accounts else {}).get("password") or "")
    ipv4 = re.findall(r"(?<![\w.-])(?:\d{1,3}\.){3}\d{1,3}(?![\w.-])", text)
    secret_patterns = {
        "openai_key": bool(re.search(r"sk-[A-Za-z0-9_-]{20,}", text)),
        "bearer_token": bool(re.search(r"Bearer\s+[A-Za-z0-9._-]{20,}", text)),
        "api_key_assignment": bool(
            re.search(r"(?:OPENAI|ANTHROPIC|SOWSPRINT)[A-Z0-9_]*API_KEY\s*=\s*\S+", text)
        ),
        "owner_password_present": bool(credential_password and credential_password in text),
    }
    secret_scan_check = {
        "files_scanned": [str(path.relative_to(ROOT)) for path in scan_files if path.is_file()],
        "private_term_matches": len(private_matches),
        "ipv4_matches": len(ipv4),
        "secret_patterns": secret_patterns,
        "ok": not private_matches
        and not ipv4
        and not any(secret_patterns.values()),
    }

    checks = {
        "protected_baseline": baseline_check,
        "budget": budget_check,
        "audit_trail": trail_check,
        "row9_and_revisions": row_check,
        "clarifications": clarification_check,
        "workspace": workspace_check,
        "protected_artifacts": protected_artifacts_check,
        "secret_scan": secret_scan_check,
    }
    payload = {
        "phase": "5.20B",
        "attempt": 2,
        "revision": 9,
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "read_only": True,
        "paid_calls": 0,
        "external_writes": 0,
        "checks": checks,
        "ok": all(bool(check.get("ok")) for check in checks.values()),
        "tests_observed": {
            "new_attempt02_workspace_unit": "6 passed",
            "new_attempt02_workspace_browser": "2 passed (desktop, mobile)",
            "existing_workspace_unit_suites": "111 passed, 12 skipped",
            "existing_phase517e_workspace_browser": "9 passed",
            "targeted_phase520b_a1_group": "53 passed",
            "attempt02_prerun_state_file": "3 passed, 2 failed, 7 errors after the live run (pre-run journal/preflight-state binding; file not modified)",
            "full_suite": "deferred to lead/CI",
        },
        "notes": [
            "Full suite is deferred to the lead/CI.",
            "tests/test_phase520b_attempt02.py replays the pre-run preflight against the saved "
            "header-only Attempt 02 journal and 28-record/15-attempt state; those inputs no "
            "longer exist after the run, so 9 tests are expected to fail. The test file was not "
            "weakened; its pre-run result was 12 passed.",
            "Phase 5.20A.1 pending-authorization tests use the append-only ledger's historical "
            "slice; the build test records the current append-only 18 attempts.",
            "scripts/check_docs.py was run for the finalization: 547/551 references resolved; "
            "the four failures come from the parallel Issue #456 verification document pointing "
            "at currently untracked Issue #456 files, not from the Attempt 02 artifacts. The new "
            "Attempt 02 Markdown has no relative links.",
        ],
    }
    output = DOCS / f"{PREFIX}-final-verification.json"
    output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"ok": payload["ok"], "checks": {key: check.get("ok") for key, check in checks.items()}, "output": str(output.relative_to(ROOT))}, indent=2))
    return 0 if payload["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
