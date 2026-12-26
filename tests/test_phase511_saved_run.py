"""Phase 5.11 saved-run persistence checks (skipped when local saved data is absent)."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

import pytest

from sowsprint.agents import ScopingSession
from sowsprint.config import EmbeddingProvider, Settings, VectorBackend

ROOT = Path(__file__).resolve().parent.parent
SAVED = ROOT / "data" / "runs.db"
CLARIFICATIONS = ROOT / "data" / "clarifications.db"
DOCS = ROOT / "docs" / "fin-509"
INPUT = DOCS / "phase5.11-revision-6-audit2-input.json"
AUDIT1 = DOCS / "phase5.11-audit-result.json"
AUDIT2 = DOCS / "phase5.11-audit-result-2.json"
FINAL = DOCS / "phase5.11-final-state.json"
BUDGET = DOCS / "phase5.11-budget.json"
FINAL_PDF = DOCS / "phase5.11-revision-6-final.pdf"
RUN_ID = "run-0627ffc6a2ac"

pytestmark = pytest.mark.skipif(
    not (SAVED.exists() and CLARIFICATIONS.exists()),
    reason="saved run data is local and not tracked in CI",
)


class _DummyPipeline:
    auto_ingest = False
    is_indexed = False


def _sha(value: object) -> str:
    if isinstance(value, str):
        material = value
    else:
        material = json.dumps(
            value, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False
        )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _rows(path: Path, query: str, params: tuple) -> list[dict]:
    connection = sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        return [dict(row) for row in connection.execute(query, params).fetchall()]
    finally:
        connection.close()


def _input() -> dict:
    return json.loads(INPUT.read_text(encoding="utf-8"))


def _result() -> dict:
    return json.loads(AUDIT2.read_text(encoding="utf-8"))


def test_revision_6_is_persisted_rejected_with_parent_revision_1_and_audit_lineage(
    read_only_run_store,
) -> None:
    store = read_only_run_store(SAVED)
    parent = store.get_revision(RUN_ID, 1)
    revision = store.get_revision(RUN_ID, 6)
    assert parent is not None and revision is not None
    assert revision.status == "rejected"
    assert revision.parent_number == 1
    assert revision.parent_digest == parent.snapshot_hash
    assert revision.parent_audit_id == parent.audit_id
    assert revision.audit_passed is False
    result = _result()
    assert revision.audit_id == result["audit_id"] == "audit-9eac1dbb2c7a3c80"
    assert revision.snapshot_hash == result["snapshot_hash"]
    assert revision.audit_report["audit_status"] == "FAIL"
    assert revision.audit_report["audit_execution_status"] == "PASS"
    assert revision.audit_report["document_quality_status"] == "FAIL"
    assert revision.audit_report["candidate_acceptance_status"] == "REJECTED"
    assert revision.audit_report["human_approval_status"] == "NOT_REQUESTED"
    assert revision.audit_report["publication_eligibility"] == "NOT_ELIGIBLE"
    assert revision.document == _input()["document"]
    assert store.working_revision_number(RUN_ID) == 1
    assert store.get_revision(RUN_ID, 5).status == "rejected"


def test_historical_revisions_answers_and_phase510_artifacts_are_unchanged() -> None:
    artifact = _input()
    historical = artifact["validations"]["historical_integrity"]
    revisions = _rows(
        SAVED,
        "SELECT * FROM revisions WHERE run_id = ? AND number BETWEEN 1 AND 5 ORDER BY number",
        (RUN_ID,),
    )
    answers = _rows(
        CLARIFICATIONS,
        "SELECT * FROM clarification_requests WHERE run_id = ? ORDER BY request_id",
        (RUN_ID,),
    )
    assert {str(row["number"]): _sha(row) for row in revisions} == historical["revision_hashes"]
    assert {row["request_id"]: _sha(row) for row in answers} == historical["answer_hashes"]
    assert len(answers) == 9
    assert all(row["status"] == "answered" for row in answers)
    assert len(revisions) == 5
    for name, digest in historical["phase5_10_artifacts_sha256"].items():
        path = DOCS / name
        assert path.is_file()
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest


def test_checkpoint_still_points_at_working_revision_1_and_run_row_is_unchanged(
    read_only_checkpointer,
) -> None:
    settings = Settings(
        dry_run_integrations=True,
        vector_backend=VectorBackend.MEMORY,
        embedding_provider=EmbeddingProvider.HASH,
        log_json=False,
    )
    session = ScopingSession.restore(
        RUN_ID,
        settings=settings,
        session_id="phase511-test-checkpoint",
        pipeline=_DummyPipeline(),
        checkpointer=read_only_checkpointer(ROOT / "data" / "checkpoints.db"),
    )
    state = dict(session.state)
    assert state["draft_sow"]["revision"] == 0
    assert session.working_revision_number == 1
    assert state.get("critique")
    run = _rows(SAVED, "SELECT * FROM runs WHERE run_id = ?", (RUN_ID,))[0]
    assert run["status"] == "awaiting_approval"
    assert run["current_version"] == 1
    assert run["cost_usd"] == 1.997427


def test_audit_results_budget_and_final_state_are_consistent() -> None:
    audit1 = json.loads(AUDIT1.read_text(encoding="utf-8"))
    audit2 = _result()
    final = json.loads(FINAL.read_text(encoding="utf-8"))
    budget = json.loads(BUDGET.read_text(encoding="utf-8"))
    assert audit1["phase"] == "5.11" and audit2["phase"] == "5.11"
    assert audit1["attempt"] == 1 and audit2["attempt"] == 2
    assert audit1["statuses"]["audit_execution_status"] == "PASS"
    assert audit2["statuses"]["audit_execution_status"] == "PASS"
    assert audit1["quality"]["findings_count"] == 4
    assert audit2["quality"]["findings_count"] == 5
    assert audit2["call"]["actual_cost_usd"] == 0.067697
    assert len(budget["attempts"]) == 2
    assert budget["spent_usd"] == round(
        sum(item["actual_cost_usd"] for item in budget["attempts"]), 6
    )
    assert budget["remaining_usd"] == round(3.0 - budget["spent_usd"], 6)
    assert final["final_status"] == "rejected"
    assert final["working_revision"] == 1
    assert final["budget"]["phase_5_11_spent_usd"] == budget["spent_usd"]
    assert final["budget"]["phase_5_11_remaining_usd"] == budget["remaining_usd"]
    assert final["budget"]["attempts"] == 2
    assert final["budget"]["additional_audits_remaining"] == 1


def test_final_pdf_has_all_six_appendices_and_failed_status_marker() -> None:
    from pypdf import PdfReader

    from sowsprint.review.pdf_consistency import verify_pdf_consistency

    artifact = _input()
    final = json.loads(FINAL.read_text(encoding="utf-8"))
    reader = PdfReader(str(FINAL_PDF))
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    result = verify_pdf_consistency(
        artifact["document"],
        text,
        require_all_schedules=True,
        expected_schedules=tuple(f"Schedule {number}" for number in range(1, 7)),
    )
    assert result["ok"] is True
    assert result["schedules_checked"] == 6
    assert "Revision 6 · Audit: FAIL" in text
    assert final["final_pdf"]["sha256"] == hashlib.sha256(FINAL_PDF.read_bytes()).hexdigest()
    assert final["final_pdf"]["schedules_checked"] == 6
