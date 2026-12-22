"""Controlled replay of saved Run B: frozen inputs and dry-run guard (Phase 5)."""

from __future__ import annotations

import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("replay_run_b", ROOT / "scripts" / "replay_run_b.py")
replay = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(replay)


def test_the_frozen_replay_inputs_match_their_hashes() -> None:
    inputs = replay.json.loads(replay.INPUTS_PATH.read_text(encoding="utf-8"))
    for key, expected in inputs["sha256"].items():
        assert replay._sha(inputs[key]) == expected, f"frozen input changed: {key}"
    assert inputs["source_run"] == "run-20c8c8f229f8"
    assert inputs["initial_document"] and inputs["critique"] and inputs["blueprint"]
    assert inputs["evidence"] and inputs["instruction"]


def test_both_replay_arms_use_the_frozen_inputs_and_different_legal_models() -> None:
    inputs = replay.json.loads(replay.INPUTS_PATH.read_text(encoding="utf-8"))
    assert replay.ARMS == {"sonnet": "claude-sonnet-5-5", "opus": "claude-opus-5-5"}
    # both arms read the same frozen dict; the only difference is the Legal model
    assert inputs["sha256"]["initial_document"] == replay._sha(inputs["initial_document"])
    assert replay.check() == 0


def test_the_replay_run_path_cannot_start_without_the_experiment_dry_run_guard() -> None:
    import inspect

    source = inspect.getsource(replay.main)
    assert "require_dry_run" in source
    assert "--experiment" in inspect.getsource(replay)
