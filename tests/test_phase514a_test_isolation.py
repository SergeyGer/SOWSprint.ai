"""Phase 5.14A: the test suite cannot write the protected working stores.

These tests pin the systemic isolation that fixes the Phase 5.13C incident: default
Settings and stores resolve to per-test temporary paths, direct non-read-only SQLite
connections to protected stores are rejected, and read-only saved-data inspection still
works.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pytest

from sowsprint.config import ARTIFACT_DIR, Settings
from sowsprint.review.clarification_workflow import ClarificationStore
from sowsprint.storage.store import RunRecord

ROOT = Path(__file__).resolve().parents[1]
PROTECTED_STORES = (
    "data/runs.db",
    "data/checkpoints.db",
    "data/clarifications.db",
    "data/review_workflow.db",
    "data/provisioning.db",
    "data/review_decisions.db",
    "data/scenario_b_live/runs.db",
    "data/scenario_b_live/clarifications.db",
)


def _sqlite_path(url: str) -> Path:
    if url.startswith("sqlite:///"):
        return Path(url.removeprefix("sqlite:///"))
    return Path(url)


def _repo_data_directories() -> tuple[Path, ...]:
    return ((ROOT / "data").resolve(),)


@pytest.fixture(autouse=True)
def _store_environment_is_set() -> None:
    """Every test in this module runs with a real temporary store environment."""
    for key in (
        "SOWSPRINT_STATE_STORE_URL",
        "SOWSPRINT_CHECKPOINT_URL",
        "SOWSPRINT_CLARIFICATION_DB",
        "SOWSPRINT_REVIEW_DB",
        "SOWSPRINT_PROVISIONING_DB",
    ):
        assert os.environ.get(key), f"test store isolation did not set {key}"


@pytest.mark.parametrize("relative", PROTECTED_STORES)
def test_direct_write_connection_to_protected_store_raises(relative: str) -> None:
    target = ROOT / relative
    with pytest.raises(RuntimeError, match="test isolation guard"):
        sqlite3.connect(target)
    with pytest.raises(RuntimeError, match="test isolation guard"):
        sqlite3.connect(f"file:{target}?mode=rwc", uri=True)


def test_guard_is_keyed_to_the_running_test() -> None:
    current_test = os.environ.get("PYTEST_CURRENT_TEST", "")
    assert "test_phase514a_test_isolation.py" in current_test


def test_explicit_production_settings_path_is_blocked_in_the_normal_store_code() -> None:
    from sowsprint.provisioning import ProvisioningLedger
    from sowsprint.storage.checkpointer import build_checkpointer
    from sowsprint.storage.store import RunStore

    runs_url = f"sqlite:///{ROOT / 'data' / 'runs.db'}"
    with pytest.raises(RuntimeError, match="test isolation guard"):
        RunStore.from_url(runs_url)
    with pytest.raises(RuntimeError, match="test isolation guard"):
        ClarificationStore(ROOT / "data" / "clarifications.db")
    with pytest.raises(RuntimeError, match="test isolation guard"):
        build_checkpointer(f"sqlite:///{ROOT / 'data' / 'checkpoints.db'}")
    with pytest.raises(RuntimeError, match="test isolation guard"):
        ProvisioningLedger(ROOT / "data" / "provisioning.db")


def test_default_settings_write_lands_in_a_temporary_store(tmp_path: Path) -> None:
    settings = Settings(_env_file=None)
    runs_path = _sqlite_path(settings.state_store_url)
    checkpoint_path = _sqlite_path(settings.checkpoint_url)
    assert runs_path.resolve().is_relative_to(tmp_path.resolve())
    assert checkpoint_path.resolve().is_relative_to(tmp_path.resolve())
    assert not any(
        runs_path.resolve().is_relative_to(data_dir)
        for data_dir in _repo_data_directories()
    )

    run_id = "run-phase514a-isolation-self-test"
    settings.run_store.save_run(
        RunRecord(
            run_id=run_id,
            title="Phase 5.14A isolation self-test",
            owner_id="pytest-session",
            status="awaiting_approval",
        )
    )

    with sqlite3.connect(runs_path) as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM runs WHERE run_id = ?", (run_id,)
        ).fetchone()[0]
    assert count == 1

    # The same normal path did not leak into the protected store.
    production = ROOT / "data" / "runs.db"
    if production.exists():
        with sqlite3.connect(
            f"file:{production}?mode=ro&immutable=1", uri=True
        ) as connection:
            leaked = connection.execute(
                "SELECT COUNT(*) FROM runs WHERE run_id = ?", (run_id,)
            ).fetchone()[0]
        assert leaked == 0


def test_default_clarification_and_review_store_paths_are_temporary(tmp_path: Path) -> None:
    for variable in (
        "SOWSPRINT_CLARIFICATION_DB",
        "SOWSPRINT_REVIEW_DB",
        "SOWSPRINT_PROVISIONING_DB",
    ):
        path = Path(os.environ[variable]).resolve()
        assert path.is_relative_to(tmp_path.resolve()), (variable, path)

    clarification = ClarificationStore()
    try:
        assert Path(clarification.path).resolve().is_relative_to(tmp_path.resolve())
        assert Path(clarification.path).exists()
    finally:
        clarification.close()


def test_artifacts_and_bm25_statistics_are_redirected_away_from_the_checkout() -> None:
    from sowsprint.rag.ingest import BM25_STATS_PATH

    data_dir = (ROOT / "data").resolve()
    assert not Path(ARTIFACT_DIR).resolve().is_relative_to(data_dir)
    assert not Path(BM25_STATS_PATH).resolve().is_relative_to(data_dir)


@pytest.mark.skipif(
    not (ROOT / "data" / "runs.db").exists(),
    reason="saved local run data is not present in this checkout",
)
def test_read_only_saved_store_access_still_works(read_only_run_store) -> None:
    production = ROOT / "data" / "runs.db"
    with sqlite3.connect(
        f"file:{production}?mode=ro&immutable=1", uri=True
    ) as connection:
        assert connection.execute("SELECT COUNT(*) FROM runs").fetchone()[0] >= 0
    store = read_only_run_store(production)
    assert store.working_revision_number("run-0627ffc6a2ac") == 1
