"""The acceptance gate must refuse to run without reproducible development evidence."""

from __future__ import annotations

import json
import pathlib

import pytest

from sowsprint.evaluation.gate import AcceptanceRefusedError, check_preconditions, record_gate
from sowsprint.evaluation.manifest import ExecutionManifest


def _manifest(**overrides) -> ExecutionManifest:
    base = {"commit": "a" * 40, "dirty": False, "dataset_checksums": {"cases.jsonl": "abc"}, "python_version": "3.x"}
    base.update(overrides)
    return ExecutionManifest(**base)


def test_a_missing_gate_record_refuses_the_run(tmp_path: pathlib.Path) -> None:
    with pytest.raises(AcceptanceRefusedError, match="no development-gate record"):
        check_preconditions(acceptance_dir=tmp_path, manifest=_manifest())


def test_a_dirty_development_tree_refuses_the_run(tmp_path: pathlib.Path) -> None:
    record_gate(_manifest(dirty=True), tmp_path / "dev-gate.json")
    with pytest.raises(AcceptanceRefusedError, match="not reproducible"):
        check_preconditions(acceptance_dir=tmp_path, manifest=_manifest())


def test_development_evidence_from_another_commit_refuses_the_run(tmp_path: pathlib.Path) -> None:
    record_gate(_manifest(commit="b" * 40), tmp_path / "dev-gate.json")
    with pytest.raises(AcceptanceRefusedError, match="produced on"):
        check_preconditions(acceptance_dir=tmp_path, manifest=_manifest())


def test_a_changed_dataset_refuses_the_run(tmp_path: pathlib.Path) -> None:
    record_gate(_manifest(), tmp_path / "dev-gate.json")
    with pytest.raises(AcceptanceRefusedError, match="dataset file changed"):
        check_preconditions(acceptance_dir=tmp_path,
                            manifest=_manifest(dataset_checksums={"cases.jsonl": "different"}))


def test_matching_evidence_lets_the_run_proceed(tmp_path: pathlib.Path) -> None:
    record_gate(_manifest(), tmp_path / "dev-gate.json")
    gate = check_preconditions(acceptance_dir=tmp_path, manifest=_manifest())
    assert gate["commit"] == "a" * 40


def test_the_gate_record_carries_the_reproducibility_verdict(tmp_path: pathlib.Path) -> None:
    record_gate(_manifest(), tmp_path / "dev-gate.json")
    stored = json.loads((tmp_path / "dev-gate.json").read_text())
    assert stored["reproducible"] is True
    assert stored["dataset_checksums"] == {"cases.jsonl": "abc"}
