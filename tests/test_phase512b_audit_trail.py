"""Phase 5.12D audit-trail history protection tests.

The Phase 5.11 failure mode was concrete: the audit-1 input path was superseded by the
audit-2 input, so the exact audit-1 document was no longer retrievable. These tests prove
that the new immutable store keeps both audits' inputs and hashes separate.
"""

from __future__ import annotations

import copy
import hashlib
import socket
import sqlite3
from pathlib import Path

import pytest

from sowsprint.review import scenario_b_audit_trail as trail


def _document(marker: str) -> dict:
    return {
        "title": f"Synthetic SOW {marker}",
        "clauses": [{"number": "1", "heading": "Test", "body": marker}],
    }


def _write(root: Path, *, audit_id: str, marker: str, attempt: int = 1, **overrides):
    payload = {
        "audit_id": audit_id,
        "run_id": "run-scenario-b-live-001",
        "revision_number": 1,
        "attempt": attempt,
        "input_document": _document(marker),
        "blueprint": {"id": "SOWB-BLUEPRINT-001", "marker": marker},
        "evidence_block": f"evidence for {marker}",
        "template_rules": {"rules_version": "5.12B-test", "marker": marker},
        "critic_request": [{"role": "user", "content": f"audit {marker}"}],
        "raw_response_text": f'{{"passed": false, "marker": "{marker}"}}\n',
        "parsed_response": {"passed": False, "marker": marker},
        "calibration": {"marker": marker, "final_quality_score": 0.5},
        "deterministic_checks": [{"name": "semantic_support", "marker": marker}],
        "final_verdict": {"passed": False, "marker": marker},
        "snapshot_digest": hashlib.sha256(marker.encode()).hexdigest(),
        "identifiers": {"model": "gpt-6.1-terra", "provider": "openai"},
        "cost": {"usd": 0.01},
        "provenance": {"source": "test"},
    }
    payload.update(overrides)
    return trail.write_audit_record(root, **payload)


def test_two_audits_on_two_inputs_both_remain_retrievable_and_unchanged(tmp_path) -> None:
    root = tmp_path / "audit-root"
    first = _write(root, audit_id="audit-one", marker="AUDIT-ONE-INPUT")
    second = _write(root, audit_id="audit-two", marker="AUDIT-TWO-INPUT")

    records = trail.list_audit_records(root)
    assert [record["audit_entry_id"] for record in records] == [
        first["audit_entry_id"],
        second["audit_entry_id"],
    ]
    assert records[0]["audit_id"] == "audit-one"
    assert records[1]["audit_id"] == "audit-two"

    first_input = trail.artifact_path(root, first["audit_entry_id"], "input_document")
    second_input = trail.artifact_path(root, second["audit_entry_id"], "input_document")
    assert first_input.read_bytes() != second_input.read_bytes()
    assert b"AUDIT-ONE-INPUT" in first_input.read_bytes()
    assert b"AUDIT-TWO-INPUT" in second_input.read_bytes()
    assert first["input_document_sha256"] == hashlib.sha256(first_input.read_bytes()).hexdigest()
    assert second["input_document_sha256"] == hashlib.sha256(second_input.read_bytes()).hexdigest()

    loaded = trail.load_audit_record(root, first["audit_entry_id"])
    assert loaded["audit_id"] == "audit-one"
    assert loaded["snapshot_digest"] == first["snapshot_digest"]
    assert trail.verify_audit_store(root)["ok"] is True


def test_phase_511_superseded_input_mode_cannot_overwrite_audit_1(tmp_path) -> None:
    """Simulate the Phase 5.11 path: a shared input file is overwritten by audit 2.

    The legacy shared path now holds audit 2's input, but the immutable store still holds
    audit 1's original input with its original hash.
    """
    root = tmp_path / "audit-root"
    legacy = tmp_path / "legacy-audited-input.json"
    first_input = _document("AUDIT-ONE-ORIGINAL")
    legacy.write_text(__import__("json").dumps(first_input), encoding="utf-8")
    first = _write(root, audit_id="audit-one", marker="AUDIT-ONE-ORIGINAL")
    original_store_hash = first["input_document_sha256"]

    # This is the Phase 5.11 failure: audit 2's preparation overwrites the same shared path.
    second_input = _document("AUDIT-TWO-FIXED")
    legacy.write_text(__import__("json").dumps(second_input), encoding="utf-8")
    second = _write(root, audit_id="audit-two", marker="AUDIT-TWO-FIXED")

    stored_first = trail.artifact_path(root, first["audit_entry_id"], "input_document")
    assert b"AUDIT-ONE-ORIGINAL" in stored_first.read_bytes()
    assert hashlib.sha256(stored_first.read_bytes()).hexdigest() == original_store_hash
    assert b"AUDIT-TWO-FIXED" not in stored_first.read_bytes()
    assert b"AUDIT-TWO-FIXED" in legacy.read_bytes()
    assert b"AUDIT-ONE-ORIGINAL" not in legacy.read_bytes()

    stored_second = trail.artifact_path(root, second["audit_entry_id"], "input_document")
    assert b"AUDIT-TWO-FIXED" in stored_second.read_bytes()
    assert second["input_document_sha256"] != first["input_document_sha256"]
    assert trail.verify_audit_store(root)["ok"] is True


def test_a_new_audit_never_alters_prior_record_files_and_tampering_is_detected(tmp_path) -> None:
    root = tmp_path / "audit-root"
    first = _write(root, audit_id="audit-one", marker="AUDIT-ONE")
    first_input = trail.artifact_path(root, first["audit_entry_id"], "input_document")
    first_blueprint = trail.artifact_path(root, first["audit_entry_id"], "blueprint")
    before = {
        "input": first_input.read_bytes(),
        "blueprint": first_blueprint.read_bytes(),
        "provenance": Path(first["path"]).read_bytes(),
    }

    _write(root, audit_id="audit-two", marker="AUDIT-TWO")
    _write(root, audit_id="audit-three", marker="AUDIT-THREE")

    assert first_input.read_bytes() == before["input"]
    assert first_blueprint.read_bytes() == before["blueprint"]
    assert Path(first["path"]).read_bytes() == before["provenance"]
    assert trail.verify_audit_store(root)["ok"] is True

    # Tamper with a stored artifact and prove verification catches it.
    first_input.write_bytes(b'{"tampered": true}\n')
    verified = trail.verify_audit_store(root)
    assert verified["ok"] is False
    assert any("input-document.json" in error for error in verified["errors"])


def test_records_are_sequential_and_never_reuse_an_entry_directory(tmp_path) -> None:
    root = tmp_path / "audit-root"
    entries = [
        _write(root, audit_id="same-audit-id", marker=f"MARKER-{index}", attempt=index)
        for index in range(1, 4)
    ]
    assert [entry["audit_entry_id"] for entry in entries] == [
        "0001-same-audit-id",
        "0002-same-audit-id",
        "0003-same-audit-id",
    ]
    assert entries[0]["directory"] != entries[1]["directory"] != entries[2]["directory"]
    assert len(trail.list_audit_records(root)) == 3
    assert trail.verify_audit_store(root) == {
        "ok": True,
        "errors": [],
        "records": 3,
        "checked_files": 30,
        "audit_entry_ids": [
            "0001-same-audit-id",
            "0002-same-audit-id",
            "0003-same-audit-id",
        ],
    }


def test_write_and_verify_make_no_network_or_database_call(tmp_path, monkeypatch) -> None:
    def forbidden(*_args, **_kwargs):
        raise AssertionError("a network or database call was attempted")

    monkeypatch.setattr(sqlite3, "connect", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)

    root = tmp_path / "audit-root"
    record = _write(root, audit_id="audit-offline", marker="OFFLINE-ONLY")
    assert trail.load_audit_record(root, record["audit_entry_id"])["audit_id"] == "audit-offline"
    assert trail.verify_audit_store(root)["ok"] is True


def test_raw_critic_response_is_preserved_verbatim(tmp_path) -> None:
    root = tmp_path / "audit-root"
    raw = '{\n  "passed": false,\n  "summary": "line 1\\nline 2"\n}\n'
    record = _write(
        root,
        audit_id="audit-raw",
        marker="RAW",
        raw_response_text=raw,
    )
    stored = trail.artifact_path(root, record["audit_entry_id"], "raw_response")
    assert stored.read_text(encoding="utf-8") == raw
    assert record["raw_response_sha256"] == hashlib.sha256(raw.encode("utf-8")).hexdigest()


def test_duplicate_write_sequence_can_be_retried_after_a_failure(tmp_path, monkeypatch) -> None:
    root = tmp_path / "audit-root"
    original_rename = Path.rename
    calls = {"count": 0}

    def fail_first_rename(self, target):
        calls["count"] += 1
        if calls["count"] == 1:
            raise OSError("simulated rename failure")
        return original_rename(self, target)

    monkeypatch.setattr(Path, "rename", fail_first_rename)
    with pytest.raises(OSError):
        _write(root, audit_id="audit-retry", marker="RETRY")
    # No partial final record exists after the failed write.
    assert trail.list_audit_records(root) == []
    record = _write(root, audit_id="audit-retry", marker="RETRY")
    assert record["audit_entry_id"].endswith("audit-retry")
    assert trail.verify_audit_store(root)["ok"] is True


def test_loaded_record_metadata_is_independent_copy(tmp_path) -> None:
    root = tmp_path / "audit-root"
    record = _write(root, audit_id="audit-copy", marker="COPY")
    loaded = trail.load_audit_record(root, record["audit_entry_id"])
    loaded_copy = copy.deepcopy(loaded)
    loaded["audit_id"] = "changed-in-memory"
    assert loaded_copy["audit_id"] == "audit-copy"
    assert trail.list_audit_records(root)[0]["audit_id"] == "audit-copy"
