"""The evidence panel: filters, side-by-side evidence, and the states that are not "fine"."""

from __future__ import annotations

from sowsprint.rag.resolve import Citation, Resolution, ResolutionStatus
from sowsprint.review import InspectionResult
from sowsprint.ui.inspection import (
    Filter,
    filter_results,
    render_decision_panel,
    render_inspection,
    render_pending_state,
    render_quote,
    render_rerun_action,
)


def _exact(chunk_id: str, text: str = "The Client shall pay within 30 days.") -> tuple:
    return (
        Citation(chunk_id, "2"),
        Resolution(
            Citation(chunk_id, "2"),
            ResolutionStatus.EXACT,
            text=text,
            payload={"citation": "Clause 4", "document_version_id": "2", "doc_type": "contract_clause"},
        ),
    )


def _stale(chunk_id: str = "c9") -> tuple:
    return (
        Citation(chunk_id, "1"),
        Resolution(Citation(chunk_id, "1"), ResolutionStatus.SUPERSEDED, text="old", note="version gone"),
    )


def _result(**kwargs) -> InspectionResult:
    defaults = {"clause_id": "c1", "detail": "detail", "severity": "high", "status": "supported"}
    defaults.update(kwargs)
    return InspectionResult(**defaults)


class TestFiltering:
    def test_unresolved_come_first(self) -> None:
        results = [_result(supporting=[_exact("c1")]), _result(clause_id="c2", supporting=[])]
        ordered = filter_results(results)
        assert ordered[0].clause_id == "c2"

    def test_filtering_by_severity(self) -> None:
        results = [_result(severity="high"), _result(clause_id="c2", severity="advisory")]
        assert [r.clause_id for r in filter_results(results, severity="advisory")] == ["c2"]

    def test_filtering_by_status(self) -> None:
        results = [_result(status="supported"), _result(clause_id="c2", status="missing_evidence")]
        assert [r.clause_id for r in filter_results(results, status="missing_evidence")] == ["c2"]

    def test_the_filter_describes_itself(self) -> None:
        """An accented chip is invisible to a reader who cannot see the accent."""
        assert "severity: high" in Filter(severity="high").describe()

    def test_an_empty_filter_says_nothing(self) -> None:
        assert Filter().describe() == ""


class TestEvidenceSideBySide:
    def test_supporting_and_contrary_are_both_shown(self) -> None:
        result = _result(supporting=[_exact("c1")], contrary=[_stale()])
        rendered = render_inspection([result])
        assert "Supporting evidence" in rendered
        assert "Contrary evidence" in rendered

    def test_a_missing_pane_says_none_found_rather_than_vanishing(self) -> None:
        rendered = render_inspection([_result(supporting=[_exact("c1")])])
        assert "None found" in rendered

    def test_an_unresolved_citation_is_stated_in_words(self) -> None:
        rendered = render_inspection([_result(supporting=[_exact("c1")], contrary=[_stale()])])
        assert "do not resolve" in rendered

    def test_the_quote_carries_its_heading_and_version(self) -> None:
        rendered = render_quote(text="quote", citation="Clause 4", version="2", heading="Fees")
        assert "Clause 4" in rendered
        assert "v2" in rendered
        assert "Fees" in rendered

    def test_an_outdated_quote_is_marked(self) -> None:
        assert "outdated version" in render_quote(text="q", citation="c", current=False)


class TestDecisionPanel:
    def test_acceptance_is_unavailable_with_the_reason(self) -> None:
        rendered = render_decision_panel(available=False, reason="the audit blocked this revision")
        assert "unavailable" in rendered
        assert "the audit blocked this revision" in rendered

    def test_a_flag_is_never_unavailable(self) -> None:
        """Blocking an approval must not block the reviewer from recording a problem."""
        rendered = render_decision_panel(available=False, reason="x")
        assert "Flag for discussion" in rendered
        assert "Flag for discussion (unavailable)" not in rendered

    def test_the_panel_names_the_revision(self) -> None:
        assert "revision 4" in render_decision_panel(available=True, revision=4)

    def test_it_names_the_reviewer_when_known(self) -> None:
        assert "anna" in render_decision_panel(available=True, actor="anna")


class TestExplicitStates:
    def test_pending_partial_and_error_are_distinct(self) -> None:
        assert "Pending" in render_pending_state()
        assert "Partial" in render_pending_state(partial=True)
        assert "could not complete" in render_pending_state(error="timeout")

    def test_a_partial_result_does_not_read_as_final(self) -> None:
        assert "incomplete, not final" in render_pending_state(partial=True)

    def test_an_error_says_what_to_do(self) -> None:
        assert "Re-run" in render_pending_state(error="timeout")

    def test_a_changed_document_offers_a_rerun(self) -> None:
        assert "Re-run" in render_rerun_action()


class TestInspectability:
    def test_a_finding_with_no_evidence_is_not_inspectable(self) -> None:
        """Calling "no evidence" resolved is how an approval gets recorded over nothing."""
        assert not _result().inspectable

    def test_a_document_level_finding_is_inspectable_without_a_quote(self) -> None:
        """Otherwise every missing-category finding blocks approval forever."""
        assert _result(document_span=True).inspectable

    def test_an_unresolved_citation_makes_it_uninspectable(self) -> None:
        assert not _result(supporting=[_exact("c1")], contrary=[_stale()]).inspectable

    def test_clean_evidence_is_inspectable(self) -> None:
        assert _result(supporting=[_exact("c1")]).inspectable
