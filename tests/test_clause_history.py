"""Clause-level revision history: a series, who changed what, and a restore that isolates.

The issue's three "done when" conditions are the three sections below, because each is a distinct
property: the timeline exists, the interface shows it, and a restore disturbs nothing else.
"""

from __future__ import annotations

import pytest

from sowsprint.history import Change, SOWHistory, build_history
from sowsprint.models import SOWClause, SOWDocument
from sowsprint.ui.history import (
    render_clause_timeline,
    render_restore_confirmation,
    render_series_overview,
)


def _document(revision: int, notice: str = "thirty (30) days", liability: str = "capped") -> SOWDocument:
    return SOWDocument(
        title="Statement of work",
        client_name="Customer",
        vendor_name="Supplier",
        revision=revision,
        clauses=[
            SOWClause(number="7.2", heading="Notice period", body=notice),
            SOWClause(number="8.1", heading="Liability", body=liability),
        ],
    )


@pytest.fixture()
def series() -> SOWHistory:
    history = SOWHistory()
    history.add(_document(1), instruction="initial draft", actor="architect")
    history.add(_document(2, notice="sixty (60) days"), instruction="client asked for 60", actor="architect")
    history.add(_document(3, notice="sixty (60) days"), instruction="no change this round", actor="architect")
    return history


class TestTheTimeline:
    def test_history_returns_every_revision_of_the_clause(self, series: SOWHistory) -> None:
        assert [entry.revision for entry in series.history("7.2")] == [1, 2, 3]

    def test_every_entry_carries_its_instruction(self, series: SOWHistory) -> None:
        assert [entry.instruction for entry in series.history("7.2")] == [
            "initial draft",
            "client asked for 60",
            "no change this round",
        ]

    def test_every_entry_carries_who_changed_it(self, series: SOWHistory) -> None:
        assert all(entry.actor == "architect" for entry in series.history("7.2"))

    def test_the_first_revision_is_an_origin_not_an_edit(self, series: SOWHistory) -> None:
        assert series.history("7.2")[0].change is Change.ORIGIN

    def test_a_changed_body_is_marked_modified(self, series: SOWHistory) -> None:
        assert series.history("7.2")[1].change is Change.MODIFIED

    def test_an_identical_body_is_marked_unchanged(self, series: SOWHistory) -> None:
        assert series.history("7.2")[2].change is Change.UNCHANGED

    def test_the_bodies_are_preserved_per_revision(self, series: SOWHistory) -> None:
        assert series.history("7.2")[0].body == "thirty (30) days"
        assert series.history("7.2")[1].body == "sixty (60) days"

    def test_an_untouched_clause_has_its_own_timeline(self, series: SOWHistory) -> None:
        entries = series.history("8.1")
        assert [entry.change for entry in entries] == [Change.ORIGIN, Change.UNCHANGED, Change.UNCHANGED]

    def test_rounds_of_counts_only_real_appearances(self, series: SOWHistory) -> None:
        assert series.rounds_of("7.2") == 3

    def test_changed_clauses_names_only_what_moved(self, series: SOWHistory) -> None:
        assert series.changed_clauses() == ["7.2"]

    def test_an_unknown_clause_has_no_history(self, series: SOWHistory) -> None:
        assert series.history("99.9") == []


class TestTheSeries:
    def test_a_revision_out_of_order_is_refused(self, series: SOWHistory) -> None:
        with pytest.raises(ValueError, match="does not follow"):
            series.add(_document(2), instruction="late")

    def test_the_same_revision_number_twice_is_refused(self, series: SOWHistory) -> None:
        with pytest.raises(ValueError):
            series.add(_document(3))

    def test_the_latest_revision_is_exposed(self, series: SOWHistory) -> None:
        assert series.latest is not None
        assert series.latest.revision == 3

    def test_a_series_can_be_built_from_documents(self) -> None:
        history = build_history([_document(2, notice="b"), _document(1)], ["second", "first"])
        assert [entry.revision for entry in history.history("7.2")] == [1, 2]
        assert history.history("7.2")[0].instruction == "second"

    def test_an_empty_series_has_no_latest(self) -> None:
        assert SOWHistory().latest is None


class TestRestoreIsolates:
    def test_restoring_returns_a_new_revision(self, series: SOWHistory) -> None:
        restored = series.restore_clause("7.2", revision=1, actor="reviewer")
        assert restored.revision == 4

    def test_the_restored_clause_has_the_old_body(self, series: SOWHistory) -> None:
        restored = series.restore_clause("7.2", revision=1)
        body = next(clause.body for clause in restored.clauses if clause.number == "7.2")
        assert body == "thirty (30) days"

    def test_other_clauses_keep_their_bodies(self, series: SOWHistory) -> None:
        restored = series.restore_clause("7.2", revision=1)
        body = next(clause.body for clause in restored.clauses if clause.number == "8.1")
        assert body == "capped"

    def test_other_clauses_histories_are_not_disturbed(self, series: SOWHistory) -> None:
        """The rounds after the restored one must not disappear from anyone else's timeline."""
        before = series.history("8.1")
        series.restore_clause("7.2", revision=1)
        after = series.history("8.1")
        assert [entry.revision for entry in before] == [1, 2, 3]
        assert [entry.revision for entry in after] == [1, 2, 3, 4]
        assert after[-1].change is Change.UNCHANGED

    def test_the_restore_appears_in_the_restored_clauses_timeline(self, series: SOWHistory) -> None:
        series.restore_clause("7.2", revision=1, actor="reviewer")
        entries = series.history("7.2")
        assert entries[-1].revision == 4
        assert entries[-1].change is Change.MODIFIED
        assert entries[-1].actor == "reviewer"

    def test_the_restore_records_its_instruction(self, series: SOWHistory) -> None:
        series.restore_clause("7.2", revision=1)
        assert "restore clause 7.2 to r1" in series.history("7.2")[-1].instruction

    def test_restoring_an_absent_revision_is_refused(self, series: SOWHistory) -> None:
        with pytest.raises(ValueError, match="not in this series"):
            series.restore_clause("7.2", revision=99)

    def test_restoring_a_clause_that_did_not_exist_is_refused(self, series: SOWHistory) -> None:
        with pytest.raises(ValueError, match="not present in revision"):
            series.restore_clause("99.9", revision=1)

    def test_an_empty_series_cannot_restore(self) -> None:
        with pytest.raises(ValueError, match="no revision"):
            SOWHistory().restore_clause("7.2", revision=1)


class TestTheInterface:
    def test_the_timeline_shows_every_changed_revision(self, series: SOWHistory) -> None:
        rendered = render_clause_timeline(series, "7.2")
        assert "r1" in rendered and "r2" in rendered

    def test_it_hides_unchanged_revisions_but_says_how_many(self, series: SOWHistory) -> None:
        rendered = render_clause_timeline(series, "7.2")
        assert "r3" not in rendered
        assert "unchanged and hidden" in rendered

    def test_unchanged_revisions_can_be_shown(self, series: SOWHistory) -> None:
        rendered = render_clause_timeline(series, "7.2", show_unchanged=True)
        assert "r3" in rendered

    def test_the_instruction_is_visible(self, series: SOWHistory) -> None:
        assert "client asked for 60" in render_clause_timeline(series, "7.2")

    def test_a_clause_without_history_says_so(self, series: SOWHistory) -> None:
        assert "no history" in render_clause_timeline(series, "99.9").lower()

    def test_the_series_overview_lists_the_rounds(self, series: SOWHistory) -> None:
        rendered = render_series_overview(series)
        for revision in ("r1", "r2", "r3"):
            assert revision in rendered

    def test_the_restore_confirmation_shows_both_bodies(self, series: SOWHistory) -> None:
        entries = series.history("7.2")
        rendered = render_restore_confirmation("7.2", from_revision=1, current=entries[-1], target=entries[0])
        assert "thirty (30) days" in rendered
        assert "No other clause changes" in rendered
