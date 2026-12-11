"""The published evaluation table: figures, their intervals, and what they do not cover.

Why the disclosures live in the same object as the figures
----------------------------------------------------------
A number without its sample size, model and fixture is not a result — it is a claim about the world
with the evidence removed. Keeping the disclosures in the same structure as the figures means a
report cannot be published without them, because there is no path that emits one without the other.

What every figure must carry
----------------------------
``sample size``, ``the fixtures it ran on``, ``the model that produced the behaviour``, ``the cost``,
and ``the limitations``. The last is not boilerplate: it is where "this was measured on 34 held-out
documents and the interval is 20 points wide" gets written down, and it is the sentence a reader
needs to interpret everything above it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .stats import ClassScore, Estimate, format_table, macro_average


@dataclass(frozen=True)
class Disclosure:
    """Everything a reader needs to interpret the figures, and to decide whether to trust them."""

    #: What was measured and on what. Named, versioned, and not summarised.
    fixture: str
    #: How many independent samples the figures rest on.
    sample_size: int
    #: The model that produced the behaviour. "offline" is a model here: the deterministic engine is
    #: a real backend whose behaviour is what some figures describe.
    model: str
    #: The provider, when one was used.
    provider: str = "offline"
    #: What the run cost. Zero is a legitimate and informative answer.
    cost_usd: float = 0.0
    #: Prompt identity, when a model was prompted.
    prompt_version: str = ""
    #: What the figures do not cover. Written as sentences, not keywords.
    limitations: list[str] = field(default_factory=list)
    #: Where the fixture came from, and whether a person checked it.
    provenance: str = ""
    expert_reviewed: bool = False


@dataclass
class Figure:
    """One published number, with the interval and the counts behind it."""

    name: str
    estimate: Estimate
    note: str = ""

    def row(self) -> list[str]:
        return [
            self.name,
            f"{self.estimate.value:.1%}",
            f"{self.estimate.successes}/{self.estimate.total}",
            str(self.estimate.interval),
        ]


@dataclass
class EvaluationReport:
    """The table, the disclosures, and the classification scores."""

    disclosure: Disclosure
    figures: list[Figure] = field(default_factory=list)
    class_scores: list[ClassScore] = field(default_factory=list)
    generated_by: str = "scripts/publish_eval.py"

    # ---------------------------------------------------------------- rendering
    def figures_table(self) -> str:
        rows = [figure.row() for figure in self.figures]
        return format_table(rows, ["Figure", "Value", "Count", "95% interval"])

    def classes_table(self) -> str:
        rows = []
        for score in self.class_scores:
            rows.append(
                [
                    score.label,
                    str(score.support),
                    str(score.predicted),
                    f"{score.precision.value:.2f}",
                    str(score.precision.interval),
                    f"{score.recall.value:.2f}",
                    str(score.recall.interval),
                    f"{score.f1:.2f}",
                ]
            )
        return format_table(
            rows,
            ["Class", "Support", "Predicted", "Precision", "P interval", "Recall", "R interval", "F1"],
        )

    def macros(self) -> dict[str, float]:
        return macro_average(self.class_scores)

    def limitations_block(self) -> str:
        if not self.disclosure.limitations:
            return "**Limitations.** None recorded. That is a defect in this report, not a finding."
        return "\n".join(f"- {item}" for item in self.disclosure.limitations)

    def render(self) -> str:
        """The complete published document: figures, then everything needed to read them."""
        macros = self.macros()
        lines = [
            "# Evaluation report",
            "",
            "## Disclosures",
            "",
            f"- **Fixture:** {self.disclosure.fixture}",
            f"- **Sample size:** {self.disclosure.sample_size}",
            f"- **Model:** {self.disclosure.model} (provider: {self.disclosure.provider})",
            f"- **Cost:** ${self.disclosure.cost_usd:.4f}",
        ]
        if self.disclosure.prompt_version:
            lines.append(f"- **Prompt:** {self.disclosure.prompt_version}")
        if self.disclosure.provenance:
            lines.append(f"- **Provenance:** {self.disclosure.provenance}")
        lines.append(
            "- **Expert reviewed:** "
            + ("yes" if self.disclosure.expert_reviewed else "**no** — the labels were generated, not checked")
        )
        lines += [
            "",
            "## Figures",
            "",
            self.figures_table(),
            "",
            "Every interval is a 95% Wilson score interval. Where the interval is wide, the figure "
            + "rests on few samples and should not be compared with one that does not.",
            "",
            "## Per-class classification",
            "",
            self.classes_table(),
            "",
            f"Macro averages (unweighted): precision {macros['precision']:.2f}, "
            f"recall {macros['recall']:.2f}, F1 {macros['f1']:.2f}.",
            "",
            "Unweighted on purpose: a weighted average lets a large, easy class hide a small, broken "
            + "one, and the small class is usually the one the evaluation exists to check.",
            "",
            "## Limitations",
            "",
            self.limitations_block(),
            "",
            "## Reproducing",
            "",
            f"```bash\npython {self.generated_by}\n```",
        ]
        return "\n".join(lines)

    def as_dict(self) -> dict[str, Any]:
        return {
            "disclosure": {
                "fixture": self.disclosure.fixture,
                "sample_size": self.disclosure.sample_size,
                "model": self.disclosure.model,
                "provider": self.disclosure.provider,
                "cost_usd": self.disclosure.cost_usd,
                "prompt_version": self.disclosure.prompt_version,
                "provenance": self.disclosure.provenance,
                "expert_reviewed": self.disclosure.expert_reviewed,
                "limitations": self.disclosure.limitations,
            },
            "figures": [
                {
                    "name": figure.name,
                    "value": figure.estimate.value,
                    "successes": figure.estimate.successes,
                    "total": figure.estimate.total,
                    "interval": {
                        "low": figure.estimate.interval.low,
                        "high": figure.estimate.interval.high,
                    },
                    "note": figure.note,
                }
                for figure in self.figures
            ],
            "classes": [
                {
                    "label": score.label,
                    "support": score.support,
                    "predicted": score.predicted,
                    "precision": score.precision.value,
                    "precision_interval": {
                        "low": score.precision.interval.low,
                        "high": score.precision.interval.high,
                    },
                    "recall": score.recall.value,
                    "recall_interval": {
                        "low": score.recall.interval.low,
                        "high": score.recall.interval.high,
                    },
                    "f1": score.f1,
                }
                for score in self.class_scores
            ],
            "macros": self.macros(),
        }
