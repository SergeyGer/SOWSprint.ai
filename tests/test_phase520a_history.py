"""Phase 5.20A historical invariants: Rev8, audits, live rows, Workspace, budget."""

from __future__ import annotations

import contextlib
import hashlib
import json
import sqlite3
from pathlib import Path

import pytest

from sowsprint.review import scenario_b_audit_trail as trail
from sowsprint.review.scenario_b_fixtures import canonical_digest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
INVARIANTS = DOCS / "phase5.20a-historical-invariants.json"
HISTORICAL_REPRO = DOCS / "phase5.20a-historical-repro.json"
PROVENANCE = DOCS / "phase5.20a-clarification-provenance.json"
CANDIDATE = DOCS / "phase5.20a-revision-9-candidate.json"
SAVED_PARENT = DOCS / "phase5.18-revision-8-candidate.json"
CORRECTED = DOCS / "phase5.19-correction-revision-8-candidate.json"
LEDGER = DOCS / "phase5.12b-budget.json"
LIVE_DB = ROOT / "data" / "scenario_b_live" / "runs.db"
CLARIFICATION_DB = ROOT / "data" / "scenario_b_live" / "clarifications.db"
WORKSPACE_DB = ROOT / "data" / "workspace-5.16d" / "real" / "runs.db"
AUDIT_ROOT = ROOT / "data" / "scenario_b_live" / "audit-trail" / "audits"
CONFIG_V160 = DOCS / "scenario-b" / "controlled-live-config.json"
CONFIG_V170 = DOCS / "scenario-b" / "controlled-live-config-v1.7.0-pending.json"
COMMERCIAL_518 = DOCS / "scenario-b" / "commercial-terms.json"
MATRIX_518 = DOCS / "scenario-b" / "semantic-support-matrix.json"
EVIDENCE_519 = DOCS / "phase5.19-correction-evidence.txt"

SAVED_PARENT_SHA = "58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d"
CORRECTED_SHA = "c64efa0b59f360b724bc4b8acaf1d2b1e926a024cf38a02c099369dcd5f71023"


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


def test_invariants_artifact_is_green_and_checks_history() -> None:
    invariants = _read(INVARIANTS)
    assert invariants["ok"] is True
    assert invariants["errors"] == []
    assert all(invariants["checks"].values())
    assert invariants["no_paid_calls"] is True
    assert invariants["no_audits"] is True
    assert invariants["no_audit_trail_entries"] is True
    assert invariants["no_live_revision_row"] is True
    assert invariants["no_external_writes"] is True
    assert _read(HISTORICAL_REPRO)["ok"] is True


def test_revision8_corrected_intermediate_and_revision9_are_separate() -> None:
    if not (DOCS / "phase5.18-revision-8-word.docx").exists() or not (
        DOCS / "phase5.19-correction-revision-8-word.docx"
    ).exists():
        pytest.skip("NOT RUN: generated DOCX files are gitignored and not available in CI")
    saved = _read(SAVED_PARENT)
    corrected = _read(CORRECTED)
    candidate = _read(CANDIDATE)
    assert saved["document_sha256"] == SAVED_PARENT_SHA
    assert corrected["document_sha256"] == CORRECTED_SHA
    assert candidate["document_sha256"] != SAVED_PARENT_SHA
    assert candidate["document_sha256"] != CORRECTED_SHA
    assert candidate["parent"]["document_sha256"] == SAVED_PARENT_SHA
    assert candidate["revision_9"]["corrected_intermediate"]["document_sha256"] == CORRECTED_SHA
    # The old rejected Revision 8 live row remains the saved SHA and status.
    rows = {int(row["number"]): row for row in _revision_rows(LIVE_DB)}
    assert set(rows) == set(range(1, 10))
    assert rows[8]["status"] == "rejected"
    assert canonical_digest(rows[8]["document"]) == SAVED_PARENT_SHA
    assert rows[8]["document"]["revision_number"] == 8
    # Phase 5.20B appended the Revision 9 row after the historical Revision 8 row.
    assert rows[9]["status"] == "rejected"
    assert rows[9]["parent_number"] == 8
    assert rows[9]["audit_id"] == "audit-354afa7fe7b5483d"
    # Row 9 carries the Phase 5.20A1 corrected Revision 9 document, not either Rev8.
    assert canonical_digest(rows[9]["document"]) == (
        "6896fba83059bc202a3c32791977a00b76dab9ec65ecd3cc68d77783eae3c7dc"
    )
    assert _current_version(LIVE_DB) == 9
    # The historical file bindings are preserved against the repro snapshot.
    repro = _read(HISTORICAL_REPRO)["comparison"]["before"]["artifacts"]
    assert _sha(SAVED_PARENT) == repro["docs/fin-509/phase5.18-revision-8-candidate.json"]
    assert _sha(CORRECTED) == repro["docs/fin-509/phase5.19-correction-revision-8-candidate.json"]
    assert _sha(DOCS / "phase5.18-revision-8-candidate.pdf") == repro[
        "docs/fin-509/phase5.18-revision-8-candidate.pdf"
    ]
    assert _sha(DOCS / "phase5.18-revision-8-word.docx") == repro[
        "docs/fin-509/phase5.18-revision-8-word.docx"
    ]
    assert _sha(DOCS / "phase5.19-correction-revision-8-candidate.pdf") == repro[
        "docs/fin-509/phase5.19-correction-revision-8-candidate.pdf"
    ]
    assert _sha(DOCS / "phase5.19-correction-revision-8-word.docx") == repro[
        "docs/fin-509/phase5.19-correction-revision-8-word.docx"
    ]


def test_audits_0021_to_0026_and_live_store_unchanged() -> None:
    baseline = _read(HISTORICAL_REPRO)["comparison"]["before"]
    audit_dir = (
        ROOT / "data" / "scenario_b_live" / "audit-trail" / "audits"
    )
    for audit_id, expected in baseline["audits"].items():
        assert _tree(audit_dir / audit_id) == expected
    records = trail.list_audit_records(ROOT / "data" / "scenario_b_live" / "audit-trail")
    assert len(records) == 34
    assert {
        "0027-freeze-audit-354afa7fe7b5483d",
        "0028-audit-354afa7fe7b5483d",
        "0029-freeze-audit-354afa7fe7b5483d",
        "0030-audit-354afa7fe7b5483d",
        "0031-freeze-audit-354afa7fe7b5483d",
        "0032-audit-354afa7fe7b5483d",
        "0033-freeze-audit-354afa7fe7b5483d",
        "0034-audit-354afa7fe7b5483d",
    } <= {record["audit_entry_id"] for record in records}
    rows = _revision_rows(LIVE_DB)
    assert len(rows) == 9
    for row in rows[:8]:
        assert _canonical(row) == baseline["scenario_b_live"]["revision_row_hashes"][
            str(row["number"])
        ]
    assert rows[8]["status"] == "rejected"
    assert _current_version(LIVE_DB) == 9
    assert baseline["scenario_b_live"]["current_version"] == 8


def test_workspace_historical_revision7_rows_are_preserved_and_main_databases_unchanged() -> None:
    if not (ROOT / "data" / "runs.db").exists() or not WORKSPACE_DB.exists():
        pytest.skip("NOT RUN: local protected stores are not tracked in CI")
    baseline = _read(HISTORICAL_REPRO)["comparison"]["before"]
    workspace_rows = _revision_rows(WORKSPACE_DB)
    assert [[row["number"], row["status"]] for row in workspace_rows[:7]] == [
        [1, "audited"],
        [2, "rejected"],
        [3, "rejected"],
        [4, "rejected"],
        [5, "rejected"],
        [6, "rejected"],
        [7, "rejected"],
    ]
    # The real Workspace contour was refreshed to Revision 9 after Attempt 02; the
    # historical rows 1-7 above remain byte-identical.
    assert [[row["number"], row["status"]] for row in workspace_rows[7:]] == [
        [8, "rejected"],
        [9, "rejected"],
    ]
    assert _current_version(WORKSPACE_DB) == 9
    assert _sha(ROOT / "data" / "runs.db") == baseline["databases"]["data/runs.db"]
    assert _sha(ROOT / "data" / "clarifications.db") == baseline["databases"][
        "data/clarifications.db"
    ]
    # Phase 5.20B appended Revision 9 to the Scenario B live store. The historical
    # baseline file hash is preserved for the row/entry checks above (rows 1-8 and
    # audits 0021-0026), while the live file itself now contains the new row.
    assert _sha(LIVE_DB) != baseline["databases"]["data/scenario_b_live/runs.db"]
    assert [row["number"] for row in _revision_rows(LIVE_DB)] == list(range(1, 10))
    assert _current_version(LIVE_DB) == 9


def test_budget_configs_and_active_518_inputs_unchanged() -> None:
    baseline = _read(HISTORICAL_REPRO)["comparison"]["before"]
    ledger = _read(LEDGER)
    assert ledger["approved_budget_usd"] == 24.0
    assert ledger["total_approved_spent_usd"] == 15.27633
    assert ledger["total_approved_remaining_usd"] == 8.72367
    # The historical ledger file hash changed with Phase 5.20B's Attempt 01 and Attempt 02
    # append-only entries; the preserved prefix and current totals are checked explicitly.
    assert _sha(LEDGER) != baseline["budget"]["sha256"]
    assert len(ledger["attempts"]) == 18
    assert len(ledger["phase_authorisations"]) == 3
    assert _canonical(ledger["attempts"][:14]) == baseline["budget"]["attempts_sha256"]
    assert _canonical(ledger["phase_authorisations"][:2]) == baseline["budget"][
        "phase_authorisations_sha256"
    ]
    assert ledger["attempts"][14]["phase"] == "5.20B"
    assert ledger["attempts"][14]["calls"] == []
    assert ledger["attempts"][14]["spent_usd"] == 0.0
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
    assert ledger["phase_authorisations"][2]["phase"] == "5.20B"
    assert _sha(CONFIG_V160) == baseline["configs"]["active_v1.6.0"]["sha256"]
    assert _sha(CONFIG_V170) == baseline["configs"]["pending_v1.7.0"]["sha256"]
    assert _sha(COMMERCIAL_518) == baseline["configs"]["active_commercial_5.18A-1"]["sha256"]
    assert _sha(MATRIX_518) == baseline["configs"]["active_semantic_matrix_5.18A-1"]["sha256"]
    assert _sha(EVIDENCE_519) == baseline["configs"]["corrected_evidence_5.19"]["sha256"]


def test_clarification_rows_preserved_except_two_od4_repairs() -> None:
    provenance = _read(PROVENANCE)
    baseline_rows = _read(HISTORICAL_REPRO)["comparison"]["before"]["clarifications"][
        "rows"
    ]
    with sqlite3.connect(f"file:{CLARIFICATION_DB}?mode=ro", uri=True) as connection:
        connection.row_factory = sqlite3.Row
        current = {
            row["request_id"]: dict(row)
            for row in connection.execute("SELECT * FROM clarification_requests")
        }
    assert len(current) == 16
    targets = set(provenance["answered_requests"])
    assert targets == {"clar-44a952d9f2e239bf", "clar-794216999d1297a9"}
    for request_id, digest in baseline_rows.items():
        if request_id in targets:
            continue
        assert _canonical(current[request_id]) == digest
    for request_id in targets:
        row = current[request_id]
        assert row["status"] == "answered"
        assert row["source_revision"] == 8
        assert row["applied_revision"] == 9
        assert row["origin"]
    with sqlite3.connect(f"file:{CLARIFICATION_DB}?mode=ro", uri=True) as connection:
        events = connection.execute(
            "SELECT event, request_id, finding_id, applied_revision FROM clarification_provenance ORDER BY id"
        ).fetchall()
    assert events == [
        ("answer_applied", "clar-44a952d9f2e239bf", "REV8-FINDING-01", 9),
        ("answer_applied", "clar-794216999d1297a9", "REV8-FINDING-01", 9),
        ("owner_decision_recorded", "", "REV8-FINDING-02", 9),
    ]
