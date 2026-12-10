"""Resuming a provisioning run must not create anything twice.

The mechanism is the operation journal: it claims an intent **before** the call and records the
result after it. A crash between the two leaves "attempted, outcome unknown", which is recoverable;
claiming afterwards would leave "nothing was attempted" and the retry would duplicate.

An argument is not evidence. These tests drive the executor through a crash and a resume against a
client that records every object it creates and counts what appears more than once.
"""

from __future__ import annotations

import contextlib
import importlib.util
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "provisioning_resume_rehearsal.py"
sys.path.insert(0, str(SCRIPT.parent))

spec = importlib.util.spec_from_file_location("provisioning_resume_rehearsal", SCRIPT)
rehearsal = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(rehearsal)


class TestTheRehearsal:
    def test_a_crash_and_resume_creates_no_duplicate(self) -> None:
        result = rehearsal.rehearsal()
        assert result["ok"], result
        assert result["duplicates"] == []

    def test_work_actually_happened_before_the_crash(self) -> None:
        """Otherwise "no duplicates" is a statement about an empty list."""
        result = rehearsal.rehearsal()
        assert result["created_before_crash"]

    def test_the_resume_finished_the_remaining_work(self) -> None:
        result = rehearsal.rehearsal()
        assert result["created_after_resume"]

    def test_the_two_halves_do_not_overlap(self) -> None:
        result = rehearsal.rehearsal()
        assert not set(result["created_before_crash"]) & set(result["created_after_resume"])

    def test_the_journal_records_every_operation(self) -> None:
        result = rehearsal.rehearsal()
        assert result["operations_in_journal"] == len(rehearsal._plan().calls)

    def test_the_run_is_not_vacuous(self) -> None:
        """The first version was blocked by the publication policy and reported success over nothing."""
        assert rehearsal.rehearsal()["vacuous"] is False


class TestTheGuardsThatMakeItEvidence:
    def test_a_blocked_batch_is_not_a_pass(self) -> None:
        """A rehearsal in which nothing was created proves nothing, and says so."""
        result = rehearsal.rehearsal()
        assert result["ok"] or result.get("vacuous")

    def test_the_recording_client_counts_duplicates(self) -> None:
        client = rehearsal.RecordingClient()
        client.create_jira_issue(client_ref="STORY-1")
        client.create_jira_issue(client_ref="STORY-1")
        assert client.created.count("STORY-1") == 2

    def test_the_client_can_be_told_to_fail(self) -> None:
        client = rehearsal.RecordingClient()
        client.fail_after = 1
        client.create_jira_issue(client_ref="STORY-1")
        with contextlib.suppress(RuntimeError):
            client.create_jira_issue(client_ref="STORY-2")
        assert client.created == ["STORY-1"]
