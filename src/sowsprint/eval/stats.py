"""Statistics for evaluation figures: intervals, and the honest way to report a small sample.

Why intervals are not optional here
-----------------------------------
A recall of 91.2% over 34 samples and a recall of 91.2% over 3400 samples are different claims. The
first has a confidence interval roughly 20 points wide, which means it is compatible with almost any
plausible truth; the second is a measurement.

Reporting the point estimate alone invites a reader to compare two numbers that are not comparable,
and the smaller the corpus the more confidently wrong the comparison becomes.

Why Wilson and not the textbook interval
----------------------------------------
The normal approximation (`p ± 1.96·√(p(1−p)/n)`) breaks down exactly where these evaluations live:
small samples and proportions near 0 or 1. It produces intervals that extend below zero or above one,
and it collapses to zero width when p is 0 or 1 — reporting perfect certainty from a handful of
observations.

The Wilson interval stays inside [0, 1] and keeps a sensible width at the extremes. It is the right
default for a document set of tens, not thousands.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

#: 95%, the only level this module reports. A second level invites a comparison between two published
#: figures that quietly used different ones.
Z_95 = 1.959963984540054


@dataclass(frozen=True)
class Interval:
    """A point estimate with its bounds."""

    low: float
    high: float

    @property
    def width(self) -> float:
        return self.high - self.low

    def __str__(self) -> str:
        return f"[{self.low:.3f}, {self.high:.3f}]"


@dataclass(frozen=True)
class Estimate:
    """One measured proportion, with the sample it came from.

    ``n`` is stored beside the value on purpose: a proportion without its denominator cannot be
    interpreted, and every figure the evaluation publishes has to be able to say how many
    observations it rests on.
    """

    successes: int
    total: int

    @property
    def value(self) -> float:
        if self.total <= 0:
            return 0.0
        return self.successes / self.total

    @property
    def interval(self) -> Interval:
        return wilson_interval(self.successes, self.total)

    def __str__(self) -> str:
        return f"{self.value:.1%} ({self.successes}/{self.total}) {self.interval}"


def wilson_interval(successes: int, total: int, *, z: float = Z_95) -> Interval:
    """Wilson score interval for a binomial proportion.

    Returns a degenerate interval for an empty sample rather than 0.0 — an empty sample has no
    estimate, and printing one that looks like a measurement is the defect this avoids.
    """
    if total <= 0:
        return Interval(0.0, 1.0)

    p = max(0.0, min(1.0, successes / total))
    denominator = 1.0 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    margin = (
        z
        * math.sqrt((p * (1 - p) + z * z / (4 * total)) / total)
        / denominator
    )
    return Interval(max(0.0, centre - margin), min(1.0, centre + margin))


@dataclass(frozen=True)
class ClassScore:
    """Precision, recall and F1 for one class, with the counts they came from."""

    label: str
    true_positives: int
    false_positives: int
    false_negatives: int

    @property
    def support(self) -> int:
        return self.true_positives + self.false_negatives

    @property
    def predicted(self) -> int:
        return self.true_positives + self.false_positives

    @property
    def precision(self) -> Estimate:
        return Estimate(self.true_positives, self.predicted)

    @property
    def recall(self) -> Estimate:
        return Estimate(self.true_positives, self.support)

    @property
    def f1(self) -> float:
        precision = self.precision.value
        recall = self.recall.value
        if precision + recall == 0:
            return 0.0
        return 2 * precision * recall / (precision + recall)


def class_scores(expected: list[str], predicted: list[str]) -> list[ClassScore]:
    """Per-class scores for a multi-class classification, including classes never predicted.

    A class that appears in the truth and is **never predicted** is the most important row in the
    table and the easiest to omit: it has recall 0, it drags the macro average down, and a
    report built only from what was predicted makes it invisible.
    """
    labels = sorted(set(expected) | set(predicted))
    scores: list[ClassScore] = []
    for label in labels:
        tp = sum(1 for truth, guess in zip(expected, predicted, strict=False) if truth == label and guess == label)
        fp = sum(1 for truth, guess in zip(expected, predicted, strict=False) if truth != label and guess == label)
        fn = sum(1 for truth, guess in zip(expected, predicted, strict=False) if truth == label and guess != label)
        scores.append(ClassScore(label=label, true_positives=tp, false_positives=fp, false_negatives=fn))
    return scores


def macro_average(scores: list[ClassScore]) -> dict[str, float]:
    """Unweighted mean of the per-class figures.

    Unweighted is deliberate: a weighted average over classes lets a large, easy class hide a small,
    broken one, and the small class is usually the one the evaluation exists to check.
    """
    if not scores:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0}
    return {
        "precision": sum(score.precision.value for score in scores) / len(scores),
        "recall": sum(score.recall.value for score in scores) / len(scores),
        "f1": sum(score.f1 for score in scores) / len(scores),
    }


def format_table(rows: list[list[str]], headers: list[str]) -> str:
    """A markdown table. Plain text so it can be pasted into an issue or a document unchanged."""
    # A bare `max(a, *empty)` passes an int as the only argument, and max() reads a single argument
    # as the iterable to walk. A table with no rows hit exactly that.
    widths = [
        max([len(headers[index])] + [len(row[index]) for row in rows])
        for index in range(len(headers))
    ]
    header = "| " + " | ".join(headers[index].ljust(widths[index]) for index in range(len(headers))) + " |"
    divider = "| " + " | ".join("-" * widths[index] for index in range(len(headers))) + " |"
    body = [
        "| " + " | ".join(row[index].ljust(widths[index]) for index in range(len(headers))) + " |"
        for row in rows
    ]
    return "\n".join([header, divider, *body])
