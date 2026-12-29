"""Phase 5.20A OD-4 clarification provenance and creation-path tests."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

from sowsprint.review import scenario_b_revision9 as r9
from sowsprint.review.clarification_workflow import ClarificationStore
from sowsprint.review.scenario_b_clarifications import (
    apply_owner_answer_preserving_history,
    record_finding_clarifications,
)

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "fin-509"
PROVENANCE = DOCS / "phase5.20a-clarification-provenance.json"
CANDIDATE = DOCS / "phase5.20a-revision-9-candidate.json"
DB = ROOT / "data" / "scenario_b_live" / "clarifications.db"
REQUEST_A = "clar-44a952d9f2e239bf"
REQUEST_B = "clar-794216999d1297a9"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def test_database_rows_carry_od2_answers_and_audit_finding_origin() -> None:
    provenance = _read(PROVENANCE)
    candidate = _read(CANDIDATE)
    assert provenance["ok"] is True
    assert provenance["owner_decision"] == "OD-4"
    assert provenance["open_before"] == sorted([REQUEST_A, REQUEST_B])
    assert provenance["open_after"] == []
    assert provenance["rows_before"] == 16
    assert provenance["candidate_document_sha256"] == candidate["document_sha256"]
    assert provenance["no_customer_contact"] is True
    with sqlite3.connect(f"file:{DB}?mode=ro", uri=True) as connection:
        connection.row_factory = sqlite3.Row
        rows = {
            row["request_id"]: dict(row)
            for row in connection.execute(
                "SELECT * FROM clarification_requests WHERE request_id IN (?, ?)",
                (REQUEST_A, REQUEST_B),
            )
        }
        count = connection.execute(
            "SELECT COUNT(*) FROM clarification_requests"
        ).fetchone()[0]
        open_count = connection.execute(
            "SELECT COUNT(*) FROM clarification_requests WHERE status IN ('open', 'partially_answered')"
        ).fetchone()[0]
        events = [
            dict(row)
            for row in connection.execute(
                "SELECT * FROM clarification_provenance ORDER BY id"
            )
        ]
    assert count == 16
    assert open_count == 0
    assert set(rows) == {REQUEST_A, REQUEST_B}
    expected_audit = {
        REQUEST_A: ("0022-audit-f2d51a2ab527fc2d", "primary"),
        REQUEST_B: ("0024-audit-f2d51a2ab527fc2d", "diagnostic"),
    }
    for request_id, row in rows.items():
        audit_entry, role = expected_audit[request_id]
        assert row["status"] == "answered"
        assert row["answer"] == r9.OD2_ANSWER
        assert row["answered_by"].startswith("SYNTHETIC OWNER DECISION OD-2")
        assert row["answered_at"] == "2026-12-29T16:00:00.000000Z"
        assert row["source_revision"] == 8
        assert row["applied_revision"] == 9
        assert row["origin"]
        assert "Revision 8" in row["origin"]
        assert audit_entry in row["origin"]
        assert role in row["origin"]
        assert "REV8-FINDING-01" in row["origin"]
        assert row["question"].startswith("The contract cannot state")
    assert len(events) == 3
    answer_events = [item for item in events if item["event"] == "answer_applied"]
    assert {(item["request_id"], item["finding_id"]) for item in answer_events} == {
        (REQUEST_A, "REV8-FINDING-01"),
        (REQUEST_B, "REV8-FINDING-01"),
    }
    for event in answer_events:
        previous = json.loads(event["previous_json"])
        assert previous["status"] == "open"
        assert previous["source_revision"] == 0
        assert previous["origin"] == ""
        assert previous["applied_revision"] == 0
        assert event["source_revision"] == 8
        assert event["applied_revision"] == 9
        assert event["verified_revision"] == 9
        assert event["verified_document_sha256"] == candidate["document_sha256"]
        assert event["answer_sha256"] == _sha_text(r9.OD2_ANSWER)
    od3_events = [item for item in events if item["event"] == "owner_decision_recorded"]
    assert len(od3_events) == 1
    od3 = od3_events[0]
    assert od3["request_id"] == ""
    assert od3["finding_id"] == "REV8-FINDING-02"
    assert od3["audit_entry_id"] == "0024-audit-f2d51a2ab527fc2d"
    assert od3["source_revision"] == 8
    assert od3["applied_revision"] == 9
    assert od3["verified_revision"] == 9
    assert od3["answer_sha256"] == _sha_text(r9.OD3_TEXT)


def test_provenance_artifact_preserves_original_values_and_history() -> None:
    provenance = _read(PROVENANCE)
    history = provenance["history_preservation"]
    assert history["all_other_rows_unchanged"] is True
    assert history["question_unchanged"] is True
    assert history["created_at_unchanged"] is True
    assert history["original_values_recorded_in_provenance_table"] is True
    assert set(history["original_open_rows"]) == {REQUEST_A, REQUEST_B}
    for original in history["original_open_rows"].values():
        assert original["status"] == "open"
        assert original["source_revision"] == 0
        assert original["origin"] == ""
        assert original["applied_revision"] == 0
        assert original["question"]
        assert original["created_at"]
    for item in provenance["answered_requests"].values():
        assert item["status_before"] == "open"
        assert item["status_after"] == "answered"
        assert item["source_revision_before"] == 0
        assert item["source_revision_after"] == 8
        assert item["origin_before"] == ""
        assert item["origin_after"]
        assert item["answer_exact_od2"] is True
        assert item["applied_revision"] == 9
        assert item["question_unchanged"] is True
        assert item["created_at_unchanged"] is True


def test_creation_path_assigns_source_revision_and_audit_finding_origin(tmp_path) -> None:
    store = ClarificationStore(tmp_path / "clarifications.db")
    finding = {
        "location": "4, 15 and Schedule 2",
        "description": (
            "The payment schedule and commercial fee are missing from the draft."
        ),
        "category": "commercial_risk",
    }
    created = record_finding_clarifications(
        store,
        "run-520a",
        [finding],
        source_revision=8,
        audit_entry_id="0022-audit-f2d51a2ab527fc2d",
        audit_role="primary",
        finding_ids=["REV8-FINDING-01"],
    )
    assert len(created) == 1
    request = created[0]
    assert request.source_revision == 8
    assert "Revision 8" in request.origin
    assert "0022-audit-f2d51a2ab527fc2d" in request.origin
    assert "REV8-FINDING-01" in request.origin
    row = store.raw_row(request.request_id)
    assert row is not None
    assert row["source_revision"] == 8
    assert row["origin"] == request.origin
    events = store.provenance_rows(request.request_id)
    assert len(events) == 1
    assert events[0]["event"] == "created"
    assert events[0]["audit_entry_id"] == "0022-audit-f2d51a2ab527fc2d"
    assert events[0]["finding_id"] == "REV8-FINDING-01"
    # Existing row is returned unchanged on a repeated creation call.
    again = store.requests_from_findings("run-520a", [finding])
    assert again[0].request_id == request.request_id
    assert len(store.provenance_rows(request.request_id)) == 1
    store.close()


def test_creation_path_accepts_per_finding_metadata_and_legacy_default(tmp_path) -> None:
    store = ClarificationStore(tmp_path / "clarifications.db")
    finding = {
        "location": "15",
        "description": "The payment terms and invoice schedule are missing.",
        "category": "missing_commercial_or_organisational_data",
    }
    legacy = store.requests_from_findings("run-legacy", [finding])[0]
    assert legacy.source_revision == 0
    assert legacy.origin == ""
    enriched = dict(finding)
    enriched.update(
        {
            "source_revision": 8,
            "audit_entry_id": "0024-audit-f2d51a2ab527fc2d",
            "audit_role": "diagnostic",
            "finding_id": "REV8-FINDING-02",
            "origin": "Revision 8, diagnostic audit 0024, finding REV8-FINDING-02",
        }
    )
    created = store.requests_from_findings("run-enriched", [enriched])[0]
    assert created.source_revision == 8
    assert "REV8-FINDING-02" in created.origin
    store.close()


def test_history_preserving_answer_records_previous_values(tmp_path) -> None:
    store = ClarificationStore(tmp_path / "clarifications.db")
    finding = {
        "location": "15",
        "description": "The payment reconciliation terms are missing.",
        "category": "commercial_risk",
    }
    request = store.requests_from_findings("run-history", [finding])[0]
    assert request.source_revision == 0
    after = apply_owner_answer_preserving_history(
        store,
        request.request_id,
        r9.OD2_ANSWER,
        answered_by="SYNTHETIC OWNER DECISION OD-2 — PHASE 5.20A",
        source_revision=8,
        origin="Revision 8, diagnostic audit 0024, finding REV8-FINDING-01",
        applied_revision=9,
        audit_entry_id="0024-audit-f2d51a2ab527fc2d",
        audit_role="diagnostic",
        finding_id="REV8-FINDING-01",
        finding_key=request.finding_key,
        verified_revision=9,
        verified_document_sha256="a" * 64,
        verification_note="test verification",
        answered_at="2026-12-29T16:00:00.000000Z",
    )
    assert after["status"] == "answered"
    assert after["source_revision"] == 8
    assert after["origin"].startswith("Revision 8")
    assert after["applied_revision"] == 9
    events = store.provenance_rows(request.request_id)
    assert len(events) == 1
    previous = json.loads(events[0]["previous_json"])
    assert previous["status"] == "open"
    assert previous["source_revision"] == 0
    assert previous["origin"] == ""
    assert previous["applied_revision"] == 0
    # Idempotent re-application does not append another event or change the row.
    again = apply_owner_answer_preserving_history(
        store,
        request.request_id,
        r9.OD2_ANSWER,
        answered_by="SYNTHETIC OWNER DECISION OD-2 — PHASE 5.20A",
        source_revision=8,
        origin="Revision 8, diagnostic audit 0024, finding REV8-FINDING-01",
        applied_revision=9,
        audit_entry_id="0024-audit-f2d51a2ab527fc2d",
        audit_role="diagnostic",
        finding_id="REV8-FINDING-01",
        finding_key=request.finding_key,
        verified_revision=9,
        verified_document_sha256="a" * 64,
        verification_note="test verification",
        answered_at="2026-12-29T16:00:00.000000Z",
    )
    assert again["answered_at"] == "2026-12-29T16:00:00.000000Z"
    assert len(store.provenance_rows(request.request_id)) == 1
    store.close()
