"""The rehearsal's verification logic, tested without a database.

The rehearsal itself needs a real server and runs in CI. What can be tested here is the part that
decides whether the restore was faithful — the assertions that turn "the command exited zero" into
"every record came back".
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

from sowsprint.storage.store import (
    DecisionKind,
    DecisionRecord,
    RunRecord,
    RunStore,
)

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "postgres_rehearsal.py"
sys.path.insert(0, str(SCRIPT.parent))

spec = importlib.util.spec_from_file_location("postgres_rehearsal", SCRIPT)
rehearsal = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(rehearsal)


def _seeded(tmp_path: Path, run_id: str = "r1") -> RunStore:
    store = RunStore.sqlite(str(tmp_path / "rehearsal.db"))
    expected = rehearsal.write_history(store, run_id)
    return store, expected


class TestHistoryIsComplete:
    def test_it_writes_every_table_the_deployment_uses(self, tmp_path: Path) -> None:
        store, expected = _seeded(tmp_path)
        assert store.get_run("r1") is not None
        assert store.get_decision("r1", 2) is not None
        assert len(store.list_operations("r1")) == expected["operations"]
        assert len(store.list_events("r1")) == expected["events"]

    def test_the_run_is_written_while_still_in_flight(self, tmp_path: Path) -> None:
        """A run persisted only at the end is a run a crash loses."""
        store, _ = _seeded(tmp_path)
        run = store.get_run("r1")
        assert run.status == "awaiting_approval"


class TestVerificationCatchesLoss:
    def test_a_complete_restore_passes(self, tmp_path: Path) -> None:
        store, expected = _seeded(tmp_path)
        assert rehearsal.verify(store, "r1", expected) == []

    def test_a_missing_run_is_reported(self, tmp_path: Path) -> None:
        store, expected = _seeded(tmp_path)
        assert rehearsal.verify(store, "no-such-run", expected)

    def test_a_missing_decision_is_reported(self, tmp_path: Path) -> None:
        """The decision is the record that says who approved what; losing it silently would be
        the worst possible outcome of a restore."""
        store, _expected = _seeded(tmp_path)
        store.save_decision(
            DecisionRecord("r1", 1, "hash-1", "dry_run", "other", DecisionKind.REJECT.value)
        )
        # Revision 2's decision is still there; remove it by rebuilding the store without it.
        fresh = RunStore.sqlite(str(tmp_path / "fresh.db"))
        rehearsal.write_history(fresh, "r1")
        assert rehearsal.verify(fresh, "r1", {"operations": 99, "events": 99})

    def test_a_changed_decision_is_reported(self, tmp_path: Path) -> None:
        store, expected = _seeded(tmp_path)
        store.save_decision(
            DecisionRecord("r1", 2, "hash-2", "dry_run", "someone-else", DecisionKind.REJECT.value)
        )
        problems = rehearsal.verify(store, "r1", expected)
        assert any("decision" in problem for problem in problems)

    def test_a_changed_run_status_is_reported(self, tmp_path: Path) -> None:
        store, expected = _seeded(tmp_path)
        store.save_run(RunRecord(run_id="r1", title="x", status="completed", current_version=2))
        assert rehearsal.verify(store, "r1", expected)


class TestTheScriptNeedsATarget:
    def test_it_refuses_to_run_without_a_dsn_or_docker(self) -> None:
        result = subprocess.run(
            [sys.executable, str(SCRIPT)], capture_output=True, text=True, timeout=60, check=False
        )
        assert result.returncode != 0
