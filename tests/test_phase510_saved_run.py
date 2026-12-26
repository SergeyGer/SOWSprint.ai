"""Phase 5.10 saved-run integration checks (skipped when local saved data is absent)."""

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
INPUT = DOCS / "phase5.10-revision-5-audited-input.json"
RESULT = DOCS / "phase5.10-audit-result.json"
FINAL = DOCS / "phase5.10-final-state.json"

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
    return json.loads(RESULT.read_text(encoding="utf-8"))


def test_revision_5_is_persisted_rejected_with_correct_parent_lineage(
    read_only_run_store,
) -> None:
    store = read_only_run_store(SAVED)
    parent = store.get_revision(RUN_ID, 1)
    revision = store.get_revision(RUN_ID, 5)
    assert parent is not None and revision is not None
    assert revision.status == "rejected"
    assert revision.parent_number == 1
    assert revision.parent_digest == parent.snapshot_hash
    assert revision.parent_audit_id == parent.audit_id
    assert revision.audit_passed is False
    result = _result()
    assert revision.audit_id == result["audit_id"]
    assert revision.snapshot_hash == result["snapshot_hash"]
    assert revision.audit_report["audit_status"] == "FAIL"
    assert revision.audit_report["audit_execution_status"] == "PASS"
    assert revision.audit_report["document_quality_status"] == "FAIL"
    assert revision.audit_report["candidate_acceptance_status"] == "REJECTED"
    assert revision.audit_report["human_approval_status"] == "NOT_REQUESTED"
    assert revision.audit_report["publication_eligibility"] == "NOT_ELIGIBLE"
    assert revision.audit_report["candidate_acceptance"]["accepted"] is False
    assert revision.audit_report["raw_audit_verdict"]["quality_score"] == 0.38
    assert revision.audit_report["audit_trace"]["raw_structured_response"]
    assert revision.audit_report["audit_trace"]["calibration"]["blocking_after_calibration"] == 1
    assert revision.document == _input()["document"]
    assert store.working_revision_number(RUN_ID) == 1


def test_historical_revisions_answers_and_budget_inputs_are_unchanged() -> None:
    artifact = _input()
    historical = artifact["validations"]["historical_integrity"]
    revisions = _rows(
        SAVED,
        "SELECT * FROM revisions WHERE run_id = ? AND number BETWEEN 1 AND 4 ORDER BY number",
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
    assert (
        _rows(SAVED, "SELECT COUNT(*) AS n FROM operations WHERE run_id = ?", (RUN_ID,))[0]["n"]
        == 0
    )
    assert (
        _rows(SAVED, "SELECT COUNT(*) AS n FROM decisions WHERE run_id = ?", (RUN_ID,))[0]["n"] == 0
    )


def test_checkpoint_still_points_at_working_revision_1(read_only_checkpointer) -> None:
    settings = Settings(
        dry_run_integrations=True,
        vector_backend=VectorBackend.MEMORY,
        embedding_provider=EmbeddingProvider.HASH,
        log_json=False,
    )
    session = ScopingSession.restore(
        RUN_ID,
        settings=settings,
        session_id="phase510-test-checkpoint",
        pipeline=_DummyPipeline(),
        checkpointer=read_only_checkpointer(ROOT / "data" / "checkpoints.db"),
    )
    state = dict(session.state)
    assert state["draft_sow"]["revision"] == 0
    assert session.working_revision_number == 1
    assert state.get("critique")


def test_budget_records_match_the_audit_and_final_state() -> None:
    budget = json.loads((DOCS / "phase5.10-budget.json").read_text(encoding="utf-8"))
    result = _result()
    final = json.loads(FINAL.read_text(encoding="utf-8"))
    assert len(budget["attempts"]) == 1
    attempt = budget["attempts"][0]
    assert budget["spent_usd"] == attempt["actual_cost_usd"] == result["call"]["actual_cost_usd"]
    assert budget["remaining_usd"] == round(3.0 - budget["spent_usd"], 6)
    assert budget["total_approved_spent_usd"] == round(13.567257 + budget["spent_usd"], 6)
    assert budget["total_approved_remaining_usd"] == round(
        24.0 - budget["total_approved_spent_usd"], 6
    )
    assert final["budget"]["phase_5_10_spent_usd"] == budget["spent_usd"]
    assert final["budget"]["phase_5_10_remaining_usd"] == budget["remaining_usd"]
    assert final["budget"]["actual_calls"] == 1
    assert final["additional_audits"] == 0
    assert final["deterministic_fixes_applied"] == 0
