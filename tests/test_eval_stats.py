"""Evaluation statistics: intervals that stay honest at small samples.

The figures this repository publishes rest on tens of documents, not thousands. At that size the
normal approximation breaks down exactly where it is most dangerous — proportions near 0 and 1 — and
reports certainty from a handful of observations.
"""

from __future__ import annotations

import pytest

from sowsprint.eval.report import Disclosure, EvaluationReport, Figure
from sowsprint.eval.stats import (
    ClassScore,
    Estimate,
    class_scores,
    format_table,
    macro_average,
    wilson_interval,
)


class TestWilsonInterval:
    def test_a_perfect_score_is_not_certainty(self) -> None:
        """34 out of 34 is evidence, not proof, and the interval has to say so."""
        interval = wilson_interval(34, 34)
        assert interval.low < 0.95
        assert interval.high == pytest.approx(1.0)

    def test_a_zero_score_has_an_upper_bound(self) -> None:
        interval = wilson_interval(0, 34)
        assert interval.low == 0.0
        assert interval.high > 0.0

    def test_the_interval_stays_inside_zero_and_one(self) -> None:
        for successes, total in ((0, 5), (1, 5), (4, 5), (5, 5), (0, 200), (200, 200)):
            interval = wilson_interval(successes, total)
            assert 0.0 <= interval.low <= interval.high <= 1.0

    def test_it_does_not_collapse_at_the_extremes(self) -> None:
        """The normal approximation reports zero width at p=1; Wilson does not."""
        assert wilson_interval(10, 10).width > 0
        assert wilson_interval(0, 10).width > 0

    def test_a_larger_sample_narrows_the_interval(self) -> None:
        small = wilson_interval(20, 30)
        large = wilson_interval(2000, 3000)
        assert large.width < small.width

    def test_an_empty_sample_reports_no_estimate(self) -> None:
        """An empty sample has no estimate, and printing 0.0 looks like a measurement."""
        interval = wilson_interval(0, 0)
        assert interval == type(interval)(0.0, 1.0)

    def test_the_interval_brackets_the_point_estimate(self) -> None:
        interval = wilson_interval(790, 1000)
        assert interval.low < 0.79 < interval.high


class TestEstimate:
    def test_it_keeps_its_denominator(self) -> None:
        """A proportion without its sample cannot be interpreted."""
        estimate = Estimate(789, 865)
        assert estimate.total == 865
        assert "789/865" in str(estimate)

    def test_an_empty_estimate_is_zero_not_an_error(self) -> None:
        assert Estimate(0, 0).value == 0.0

    def test_it_renders_its_interval(self) -> None:
        assert "[" in str(Estimate(9, 10))


class TestClassScores:
    def test_a_class_never_predicted_appears_with_recall_zero(self) -> None:
        """The most important row in the table and the easiest to omit."""
        scores = class_scores(["a", "b"], ["a", "a"])
        by_label = {score.label: score for score in scores}
        assert by_label["b"].recall.value == 0.0
        assert by_label["b"].support == 1

    def test_perfect_prediction_scores_one(self) -> None:
        scores = class_scores(["a", "b"], ["a", "b"])
        assert all(score.f1 == 1.0 for score in scores)

    def test_support_and_predicted_counts_are_reported(self) -> None:
        score = ClassScore("a", true_positives=3, false_positives=2, false_negatives=1)
        assert score.support == 4
        assert score.predicted == 5

    def test_f1_is_zero_when_precision_and_recall_are(self) -> None:
        assert ClassScore("a", 0, 0, 5).f1 == 0.0


class TestMacroAverage:
    def test_it_is_unweighted(self) -> None:
        """A weighted average lets a large class hide a small, broken one."""
        scores = [
            ClassScore("big", true_positives=100, false_positives=0, false_negatives=0),
            ClassScore("small", true_positives=0, false_positives=0, false_negatives=10),
        ]
        macro = macro_average(scores)
        assert macro["recall"] == pytest.approx(0.5)

    def test_no_classes_is_zero_not_an_error(self) -> None:
        assert macro_average([])["f1"] == 0.0


class TestReportRendering:
    def _report(self, limitations: list[str] | None = None) -> EvaluationReport:
        return EvaluationReport(
            disclosure=Disclosure(
                fixture="data/eval/claim_fixture.json",
                sample_size=177,
                model="deterministic offline engine",
                limitations=limitations or ["the sample is small"],
            ),
            figures=[Figure("recall@5", Estimate(9, 10))],
            class_scores=class_scores(["a", "b"], ["a", "b"]),
        )

    def test_every_figure_carries_its_interval(self) -> None:
        rendered = self._report().render()
        assert "95% interval" in rendered
        assert "[0." in rendered

    def test_the_disclosures_appear_before_the_figures(self) -> None:
        """A number without its sample size is a claim with the evidence removed."""
        rendered = self._report().render()
        assert rendered.index("Disclosures") < rendered.index("## Figures")

    def test_the_sample_size_is_published(self) -> None:
        assert "177" in self._report().render()

    def test_an_unreviewed_fixture_is_declared(self) -> None:
        assert "Expert reviewed:** **no**" in self._report().render()

    def test_an_empty_limitations_list_is_called_a_defect(self) -> None:
        report = EvaluationReport(
            disclosure=Disclosure(fixture="f", sample_size=1, model="m"),
        )
        assert "defect in this report" in report.render()

    def test_it_serialises_for_an_artefact(self) -> None:
        payload = self._report().as_dict()
        assert payload["disclosure"]["sample_size"] == 177
        assert payload["figures"][0]["interval"]["high"] <= 1.0
        assert payload["figures"][0]["successes"] == 9


class TestTables:
    def test_a_table_aligns_its_columns(self) -> None:
        rendered = format_table([["a", "1"], ["bbb", "22"]], ["x", "y"])
        lines = rendered.splitlines()
        assert len(lines) == 4
        assert lines[0].index("|", 2) == lines[1].index("|", 2)
