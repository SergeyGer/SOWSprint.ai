"""Phase 5.13C input-freeze / audit-trail preservation tests.

The frozen inputs of a paid audit must be retained before the call, in their own immutable
row, and the later audit record must be a separate row. Neither row may alter the other.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from sowsprint.review import scenario_b_audit_trail as trail


def _freeze(root: Path, marker: str = "FROZEN-INPUT"):
    return trail.write_input_freeze_record(
        root,
        audit_id="audit-freeze",
        run_id="run-scenario-b-live-001",
        revision_number=3,
        attempt=2,
        input_document={"revision": 2, "marker": marker},
        blueprint={"id": "SOWB-BLUEPRINT-001", "marker": marker},
        evidence_block=f"evidence {marker}",
        template_rules={"rules_version": "5.13B-1", "marker": marker},
        critic_request=[{"role": "user", "content": f"audit {marker}"}],
        snapshot_digest=hashlib.sha256(marker.encode()).hexdigest(),
        identifiers={"revision": 3, "model": "gpt-6.1-terra"},
        cost_guard={"worst_case_usd": 0.201483},
        extra_files={"input-pdf.pdf": b"%PDF-frozen"},
        provenance={"no_expected_verdict": True},
    )


def _audit(root: Path, marker: str = "AUDIT-RESPONSE"):
    return trail.write_audit_record(
        root,
        audit_id="audit-freeze",
        run_id="run-scenario-b-live-001",
        revision_number=3,
        attempt=2,
        input_document={"revision": 2, "marker": "FROZEN-INPUT"},
        blueprint={"id": "SOWB-BLUEPRINT-001", "marker": "FROZEN-INPUT"},
        evidence_block="evidence FROZEN-INPUT",
        template_rules={"rules_version": "5.13B-1", "marker": "FROZEN-INPUT"},
        critic_request=[{"role": "user", "content": "audit FROZEN-INPUT"}],
        raw_response_text=f'{{"marker": "{marker}"}}\n',
        parsed_response={"marker": marker},
        calibration={"marker": marker},
        deterministic_checks=[{"name": "scenario_b_semantic_support", "marker": marker}],
        final_verdict={"marker": marker},
        snapshot_digest=hashlib.sha256(b"FROZEN-INPUT").hexdigest(),
        identifiers={"revision": 3},
        cost={"cost_usd": 0.04},
    )


def test_freeze_is_its_own_immutable_row_and_the_audit_is_added_separately(tmp_path) -> None:
    root = tmp_path / "audit-root"
    freeze = _freeze(root)
    audit = _audit(root)

    assert freeze["audit_entry_id"] == "0001-freeze-audit-freeze"
    assert audit["audit_entry_id"] == "0002-audit-freeze"
    assert freeze["record_type"] == "input_freeze"
    assert "record_type" not in audit
    assert trail.verify_audit_store(root) == {
        "ok": True,
        "errors": [],
        "records": 2,
        "checked_files": 16,
        "audit_entry_ids": ["0001-freeze-audit-freeze", "0002-audit-freeze"],
    }

    freeze_input = trail.artifact_path(root, freeze["audit_entry_id"], "input_document")
    audit_input = trail.artifact_path(root, audit["audit_entry_id"], "input_document")
    assert freeze_input.read_bytes() == audit_input.read_bytes()
    assert freeze["files"]["input-document.json"] == audit["files"]["input-document.json"]
    assert (Path(freeze["directory"]) / "input-pdf.pdf").read_bytes() == b"%PDF-frozen"
    assert not (Path(freeze["directory"]) / "final-verdict.json").exists()


def test_a_later_audit_never_changes_the_frozen_inputs(tmp_path) -> None:
    root = tmp_path / "audit-root"
    freeze = _freeze(root)
    before = {
        name: (Path(freeze["directory"]) / name).read_bytes()
        for name in freeze["files"]
    }
    before_provenance = Path(freeze["path"]).read_bytes()

    _audit(root)
    _audit(root, marker="ANOTHER-RESPONSE")

    for name, payload in before.items():
        assert (Path(freeze["directory"]) / name).read_bytes() == payload
    assert Path(freeze["path"]).read_bytes() == before_provenance
    assert trail.verify_audit_store(root)["ok"] is True
    assert [record.get("record_type", "") for record in trail.list_audit_records(root)] == [
        "input_freeze",
        "",
        "",
    ]


def test_tampering_with_the_frozen_pdf_is_detected(tmp_path) -> None:
    root = tmp_path / "audit-root"
    freeze = _freeze(root)
    (Path(freeze["directory"]) / "input-pdf.pdf").write_bytes(b"%PDF-tampered")
    verified = trail.verify_audit_store(root)
    assert verified["ok"] is False
    assert any("input-pdf.pdf" in error for error in verified["errors"])


def test_freeze_rejects_unsafe_or_colliding_extra_file_names(tmp_path) -> None:
    import pytest

    root = tmp_path / "audit-root"
    for name in ("../escape.pdf", "input-document.json"):
        with pytest.raises(trail.AuditTrailError):
            trail.write_input_freeze_record(
                root,
                audit_id="audit-freeze",
                run_id="run",
                revision_number=3,
                attempt=2,
                input_document={},
                blueprint={},
                evidence_block="",
                template_rules={},
                critic_request=[],
                snapshot_digest="",
                identifiers={},
                cost_guard={},
                extra_files={name: b"x"},
            )
