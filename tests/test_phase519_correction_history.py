"""Phase 5.19 correction: historical Revision 8, audits and budget invariants."""

from __future__ import annotations

import contextlib
import hashlib
import json
import sqlite3
from pathlib import Path

import pytest

from sowsprint.review import scenario_b_audit_trail as trail

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
BASELINE = DOCS / "phase5.19-correction-historical-baseline.json"
INVARIANTS = DOCS / "phase5.19-correction-historical-invariants.json"
PROTECTED = DOCS / "phase5.19-protected-baseline.json"
LEDGER = DOCS / "phase5.12b-budget.json"
OLD_CANDIDATE = DOCS / "phase5.18-revision-8-candidate.json"
OLD_DOCUMENT_SHA = "58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d"
OLD_FILE_SHA = "67fd8e03aa90a3e1e3955074ef8c67b4c5de0d5fb0ccf323cf9845772fec8fa2"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _canonical(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


def _tree(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if path.is_file():
            digest.update(path.relative_to(root).as_posix().encode("utf-8"))
            digest.update(b"\0")
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def _revision_rows(path: Path) -> list[dict]:
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as connection:
        connection.row_factory = sqlite3.Row
        rows = []
        for row in connection.execute("SELECT * FROM revisions ORDER BY number"):
            data = dict(row)
            for key in ("audit_report", "destinations", "artifacts", "document"):
                if key in data and isinstance(data[key], str) and data[key]:
                    with contextlib.suppress(Exception):
                        data[key] = json.loads(data[key])
            rows.append(data)
    return rows


def _current_version(path: Path) -> int | None:
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as connection:
        row = connection.execute(
            "SELECT current_version FROM runs WHERE run_id = ?",
            ("run-scenario-b-live-001",),
        ).fetchone()
    return int(row[0]) if row else None


def test_invariants_artifact_reports_all_checks_green() -> None:
    invariants = _read(INVARIANTS)
    assert invariants["ok"] is True
    assert invariants["errors"] == []
    assert all(invariants["checks"].values())
    assert invariants["checks"]["old_candidate_files_unchanged"] is True
    assert invariants["checks"]["audits_0021_0026_unchanged"] is True
    assert invariants["checks"]["live_revision_rows_1_to_8_unchanged"] is True
    assert invariants["checks"]["old_rev8_row_still_rejected"] is True
    assert invariants["checks"]["workspace_still_pinned_to_revision_7"] is True
    assert invariants["checks"]["scenario_a_main_databases_unchanged"] is True
    assert invariants["checks"]["budget_totals_unchanged"] is True
    assert invariants["checks"]["no_new_paid_spend"] is True
    assert invariants["checks"]["phase519_old_spend_preserved"] is True
    assert invariants["checks"]["phase519_protected_historical_documents_unchanged"] is True
    assert invariants["protected_phase519_documents"]["ok"] is True
    assert invariants["protected_phase519_documents"]["errors"] == []


def test_old_revision_8_candidate_and_audits_remain_historical() -> None:
    if not (ROOT / "data" / "runs.db").exists() or not (
        ROOT / "data" / "clarifications.db"
    ).exists() or not (DOCS / "phase5.18-revision-8-word.docx").exists():
        pytest.skip("NOT RUN: local protected/gitignored artifacts are not available in CI")
    baseline = _read(BASELINE)
    assert _sha(OLD_CANDIDATE) == OLD_FILE_SHA
    assert _read(OLD_CANDIDATE)["document_sha256"] == OLD_DOCUMENT_SHA
    assert _sha(DOCS / "phase5.18-revision-8-candidate.pdf") == baseline[
        "docs/fin-509/phase5.18-revision-8-candidate.pdf"
    ]
    assert _sha(DOCS / "phase5.18-revision-8-word.docx") == baseline[
        "docs/fin-509/phase5.18-revision-8-word.docx"
    ]
    audit_root = ROOT / "data" / "scenario_b_live" / "audit-trail" / "audits"
    expected_ids = [
        "0021-freeze-audit-f2d51a2ab527fc2d",
        "0022-audit-f2d51a2ab527fc2d",
        "0023-freeze-audit-f2d51a2ab527fc2d",
        "0024-audit-f2d51a2ab527fc2d",
        "0025-freeze-audit-f2d51a2ab527fc2d",
        "0026-audit-f2d51a2ab527fc2d",
    ]
    for audit_id in expected_ids:
        key = f"tree:data/scenario_b_live/audit-trail/audits/{audit_id}"
        assert key in baseline
        assert _tree(audit_root / audit_id) == baseline[key]
    record_ids = sorted(
        record["audit_entry_id"]
        for record in trail.list_audit_records(
            ROOT / "data" / "scenario_b_live" / "audit-trail"
        )
    )
    assert len(record_ids) == 34
    assert record_ids[20:26] == expected_ids
    assert record_ids[26:] == [
        "0027-freeze-audit-354afa7fe7b5483d",
        "0028-audit-354afa7fe7b5483d",
        "0029-freeze-audit-354afa7fe7b5483d",
        "0030-audit-354afa7fe7b5483d",
        "0031-freeze-audit-354afa7fe7b5483d",
        "0032-audit-354afa7fe7b5483d",
        "0033-freeze-audit-354afa7fe7b5483d",
        "0034-audit-354afa7fe7b5483d",
    ]
    # The old live row 8 is still Revision 8 and rejected; the historical rows 1-8 are
    # byte-identical. Phase 5.20B appended Revision 9 (also rejected) after them.
    rows = _revision_rows(ROOT / "data" / "scenario_b_live" / "runs.db")
    assert [row["number"] for row in rows] == list(range(1, 10))
    assert rows[7]["status"] == "rejected"
    assert rows[7]["document"]["revision_number"] == 8
    assert rows[8]["status"] == "rejected"
    assert rows[8]["document"]["revision_number"] == 9
    for row in rows[:8]:
        assert _canonical(row) == baseline["scenario_b_live_revision_row_hashes"][
            str(row["number"])
        ]
    assert _current_version(ROOT / "data" / "scenario_b_live" / "runs.db") == 9
    # The real Workspace store is refreshed to Revision 9 (rejected); the historical
    # rows 1-7 remain exactly as recorded in the Phase 5.19 baseline.
    workspace_rows = _revision_rows(ROOT / "data" / "workspace-5.16d" / "real" / "runs.db")
    assert [[row["number"], row["status"]] for row in workspace_rows[:7]] == baseline[
        "workspace_revision_rows"
    ]
    assert [[row["number"], row["status"]] for row in workspace_rows[7:]] == [
        [8, "rejected"],
        [9, "rejected"],
    ]
    assert _current_version(ROOT / "data" / "workspace-5.16d" / "real" / "runs.db") == 9


def test_databases_and_phase519_protected_documents_are_unchanged() -> None:
    if not (ROOT / "data" / "runs.db").exists() or not (
        ROOT / "data" / "clarifications.db"
    ).exists():
        pytest.skip("NOT RUN: local protected stores are not tracked in CI")
    baseline = _read(BASELINE)
    for relative, expected in baseline["db_sha256"].items():
        if relative == "data/scenario_b_live/clarifications.db":
            # Phase 5.20A OD-4 answered the two Revision 8 clarification requests and
            # recorded their provenance.  This private clarification database is the only
            # allowed change; its runs store and all other protected databases stay
            # byte-identical.
            continue
        if relative == "data/scenario_b_live/runs.db":
            # Phase 5.20B appended the rejected Revision 9 row (plus audits 0027-0028)
            # and then Attempt 02's audit trail; the historical rows 1-8 and their hashes
            # remain verified above against the Phase 5.19 baseline, so only the live file
            # hash legitimately changed.
            continue
        if relative == "data/workspace-5.16d/real/runs.db":
            # The real Workspace contour was refreshed to the post-Attempt-02 Revision 9
            # row; its historical rows 1-7 remain verified above and the live workspace
            # file hash legitimately changed.
            continue
        assert _sha(ROOT / relative) == expected, relative
    live_rows = _revision_rows(ROOT / "data" / "scenario_b_live" / "runs.db")
    assert [row["number"] for row in live_rows] == list(range(1, 10))
    assert live_rows[-1]["status"] == "rejected"
    assert _current_version(ROOT / "data" / "scenario_b_live" / "runs.db") == 9
    provenance = _read(DOCS / "phase5.20a-clarification-provenance.json")
    assert provenance["ok"] is True
    assert provenance["open_after"] == []
    assert provenance["rows_before"] == 16
    assert set(provenance["answered_requests"]) == {
        "clar-44a952d9f2e239bf",
        "clar-794216999d1297a9",
    }
    protected = _read(PROTECTED)["historical_documents"]
    for relative, expected in protected.items():
        if relative == "docs/fin-509/phase5.12b-budget.json":
            continue
        assert _sha(ROOT / relative) == expected, relative


def test_budget_appends_preserve_history_and_keep_pending_record() -> None:
    baseline = _read(BASELINE)
    ledger = _read(LEDGER)
    assert ledger["approved_budget_usd"] == 24.0
    assert ledger["total_approved_spent_usd"] == 15.27633
    assert ledger["total_approved_remaining_usd"] == 8.72367
    assert ledger["spent_usd"] == 1.516933
    assert ledger["remaining_usd"] == 3.483067
    assert ledger["cap_usd"] == 5.0
    assert len(ledger["attempts"]) == 18
    assert _canonical(ledger["attempts"][:14]) == baseline["budget_attempts_sha256"]
    assert ledger["attempts"][14]["phase"] == "5.20B"
    assert ledger["attempts"][14]["spent_usd"] == 0.0
    assert ledger["attempts"][14]["calls"] == []
    assert ledger["attempts"][14]["result_summary"]["audit_execution_status"] == "ERROR"
    assert [item["spent_usd"] for item in ledger["attempts"][15:]] == [
        0.067367,
        0.009913,
        0.012083,
    ]
    assert all(
        item.get("attempt_authorization_id")
        == "SCENARIO-B-PHASE520B-REV9A1-ATTEMPT-02"
        for item in ledger["attempts"][15:]
    )
    assert len(ledger["phase_authorisations"]) == 3
    assert _canonical(ledger["phase_authorisations"][:1]) == baseline[
        "budget_phase_auth_sha256"
    ]
    assert ledger["phase_authorisations"][2]["phase"] == "5.20B"
    pending = ledger["phase_authorisations"][1]
    assert pending["phase"] == "5.19-correction"
    assert pending["status"] == "PENDING_OWNER_AUTHORIZATION"
    assert pending["spent_usd"] == 0.0
    assert pending["unspent"] is True
    assert pending["critic_calls_authorised"] == 0
    old_phase_spend = round(
        sum(
            float(item.get("spent_usd") or 0)
            for item in ledger["attempts"]
            if item.get("phase") == "5.19"
        ),
        6,
    )
    assert old_phase_spend == 0.087022
    assert round(
        ledger["approved_budget_usd"] - ledger["total_approved_spent_usd"], 6
    ) == ledger["total_approved_remaining_usd"]
