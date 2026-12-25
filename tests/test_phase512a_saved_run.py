"""Phase 5.12A saved-run integrity checks (skipped when local data is absent)."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

import pytest

from sowsprint.storage.store import RunStore

ROOT = Path(__file__).resolve().parent.parent
SAVED = ROOT / "data" / "runs.db"
CLARIFICATIONS = ROOT / "data" / "clarifications.db"
DOCS = ROOT / "docs" / "fin-509"
CANDIDATE = DOCS / "phase5.12a-revision-7-candidate.json"
REV6_INPUT = DOCS / "phase5.11-revision-6-audit2-input.json"
RUN_ID = "run-0627ffc6a2ac"

pytestmark = pytest.mark.skipif(
    not (SAVED.exists() and CLARIFICATIONS.exists()),
    reason="saved run data is local and not tracked in CI",
)


def _sha(value: object) -> str:
    if isinstance(value, str):
        material = value
    else:
        material = json.dumps(
            value, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False
        )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _rows(path: Path, query: str, params: tuple) -> list[dict]:
    connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        return [dict(row) for row in connection.execute(query, params).fetchall()]
    finally:
        connection.close()


def _artifact() -> dict:
    return json.loads(CANDIDATE.read_text(encoding="utf-8"))


def test_revisions_1_to_6_answers_run_row_and_historical_artifacts_are_unchanged() -> None:
    artifact = _artifact()
    historical = artifact["validations"]["historical_integrity"]
    revisions = _rows(
        SAVED,
        "SELECT * FROM revisions WHERE run_id = ? AND number BETWEEN 1 AND 6 ORDER BY number",
        (RUN_ID,),
    )
    answers = _rows(
        CLARIFICATIONS,
        "SELECT * FROM clarification_requests WHERE run_id = ? ORDER BY request_id",
        (RUN_ID,),
    )
    run = _rows(SAVED, "SELECT * FROM runs WHERE run_id = ?", (RUN_ID,))
    assert {str(row["number"]): _sha(row) for row in revisions} == historical["revision_hashes"]
    assert {row["request_id"]: _sha(row) for row in answers} == historical["answer_hashes"]
    assert _sha(run[0]) == historical["run_row_sha256"]
    assert len(revisions) == 6
    assert len(answers) == 9
    assert all(row["status"] == "answered" for row in answers)
    assert revisions[5]["status"] == "rejected"
    assert revisions[4]["status"] == "rejected"
    assert revisions[5]["parent_number"] == 1
    assert json.loads(revisions[5]["document"]) == json.loads(
        REV6_INPUT.read_text(encoding="utf-8")
    )["document"]
    assert _sha(json.loads(revisions[5]["document"])) == artifact["input_hashes"][
        "revision_6_document_sha256"
    ]
    assert _sha(json.loads(revisions[0]["document"])) == artifact["input_hashes"][
        "revision_1_document_sha256"
    ]

    for name, digest in historical["protected_artifacts_sha256"].items():
        path = DOCS / name
        assert path.is_file()
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest


def test_no_revision_7_row_was_inserted_and_revision_1_remains_working() -> None:
    artifact = _artifact()
    assert artifact["validations"]["historical_integrity"]["revision_7_row_absent_before_and_after"]
    assert _rows(
        SAVED, "SELECT * FROM revisions WHERE run_id = ? AND number = 7", (RUN_ID,)
    ) == []
    store = RunStore.from_url(f"sqlite:///{SAVED}")
    assert store.working_revision_number(RUN_ID) == 1
    assert store.get_revision(RUN_ID, 1) is not None
    revision_6 = store.get_revision(RUN_ID, 6)
    assert revision_6 is not None and revision_6.status == "rejected"
    run = _rows(SAVED, "SELECT * FROM runs WHERE run_id = ?", (RUN_ID,))[0]
    assert run["status"] == "awaiting_approval"
    assert run["current_version"] == 1
    assert run["cost_usd"] == 1.997427


def test_candidate_pdf_and_blueprint_hashes_match_the_candidate_artifact() -> None:
    artifact = _artifact()
    pdf = ROOT / artifact["pdf"]["path"]
    assert pdf.is_file()
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == artifact["pdf"]["sha256"]
    blueprint_file = DOCS / "phase5.12a-blueprint-v1.2.json"
    blueprint = json.loads(blueprint_file.read_text(encoding="utf-8"))
    assert blueprint["payload"] == artifact["blueprint"]
    assert blueprint["blueprint_sha256"] == artifact["blueprint_identity"]["blueprint_sha256"]
    assert blueprint_file.is_file()
