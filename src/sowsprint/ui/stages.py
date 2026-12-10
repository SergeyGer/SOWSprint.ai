"""Reader-facing progress: four stages, not nine agent names.

Why this exists
---------------
The pipeline has nine nodes with names that are meaningful to whoever wrote them: ``triage``,
``architect``, ``critic``, ``plan_tools``. Shown to a person waiting for a contract, those names
describe the machine's internals rather than what is happening to their document.

The specification asks for **Reading, Drafting, Checking, Ready** — a small number of stages a person
can hold in their head, each naming an outcome rather than a component. This module is the mapping
between the two, and it is deliberately total: every node belongs to a stage, so no event can arrive
without a stage to put it in.

Two details that matter more than they look
-------------------------------------------
**A stage is never shown going backwards** except for the repair loop, where it genuinely does. A
progress indicator that jumps backwards for no visible reason undermines every later estimate.

**The clarification loop is its own stage.** It is not progress — it is the pipeline stopping to ask
the user something, and presenting it as a step forward would leave the reader waiting for a run that
is actually waiting for them.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Stage(str, Enum):
    """What the reader is told is happening."""

    READING = "reading"
    ASKING = "asking"
    DRAFTING = "drafting"
    CHECKING = "checking"
    READY = "ready"

    @property
    def label(self) -> str:
        return {
            Stage.READING: "Reading",
            Stage.ASKING: "Needs your input",
            Stage.DRAFTING: "Drafting",
            Stage.CHECKING: "Checking",
            Stage.READY: "Ready",
        }[self]

    @property
    def description(self) -> str:
        return {
            Stage.READING: "Reading your brief and the compliance corpus",
            Stage.ASKING: "Waiting for you to answer a question",
            Stage.DRAFTING: "Writing the statement of work",
            Stage.CHECKING: "Auditing the draft against the corpus",
            Stage.READY: "The document is ready to review",
        }[self]


#: Every pipeline node mapped to a stage. Total by construction: the tests assert that every node
#: the graph declares appears here, so a new node cannot reach the interface unnamed.
NODE_STAGE: dict[str, Stage] = {
    "triage": Stage.READING,
    "clarify": Stage.ASKING,
    "architect": Stage.DRAFTING,
    "legal": Stage.DRAFTING,
    "critic": Stage.CHECKING,
    "plan_tools": Stage.CHECKING,
    "approval": Stage.CHECKING,
    "tools": Stage.READY,
    "finalize": Stage.READY,
}

#: The four stages a reader sees, in order. Explicit rather than iterating the class: the order is
#: the interface, and a tuple is what says so.
STAGES: tuple[Stage, ...] = (Stage.READING, Stage.DRAFTING, Stage.CHECKING, Stage.READY)


#: Order used to decide whether a move is progress. ASKING is out of the sequence on purpose: it is
#: a branch where the pipeline waits for a person, not a point on the way to Ready.
_ORDER = [Stage.READING, Stage.DRAFTING, Stage.CHECKING, Stage.READY]


def stage_for(node: str) -> Stage:
    """The stage for a node, defaulting to Checking for anything unknown.

    An unrecognised node is treated as work in progress rather than as Ready: guessing "ready" for a
    node nobody mapped would tell the reader the run finished when it has not.
    """
    return NODE_STAGE.get(node, Stage.CHECKING)


def is_progress(previous: Stage | None, current: Stage) -> bool:
    """Whether moving from one stage to another is forward movement.

    The repair loop genuinely goes back from Checking to Drafting, so a backwards move is not an
    error. It is reported as such, which is different from being hidden.
    """
    if previous is None or previous is Stage.ASKING or current is Stage.ASKING:
        return True
    if previous not in _ORDER or current not in _ORDER:
        return True
    return _ORDER.index(current) >= _ORDER.index(previous)


@dataclass(frozen=True)
class ProgressView:
    """What to render for a run in progress."""

    stage: Stage
    detail: str = ""
    attempt: int = 0
    repairing: bool = False

    @property
    def label(self) -> str:
        return self.stage.label

    @property
    def text(self) -> str:
        """One line a reader can act on or wait out."""
        if self.repairing:
            return f"{self.stage.label} — revising after an audit finding (attempt {self.attempt})"
        if self.detail:
            return f"{self.stage.label} — {self.detail}"
        return self.stage.description


def progress_for(node: str, *, attempt: int = 0, repairing: bool = False) -> ProgressView:
    """Build the view for a pipeline event."""
    return ProgressView(stage=stage_for(node), attempt=attempt, repairing=repairing)


def render_progress(view: ProgressView, *, design=None) -> str:
    """Render progress as a stage list, with the current one marked.

    All stages are shown rather than only the current one: "Checking" alone does not tell a reader
    whether the document has been written, and the whole point of naming stages is that the reader
    knows where they are in a sequence.
    """
    from .design import DEFAULT, escape, progress

    design = design or DEFAULT
    stages = list(STAGES)
    rows: list[str] = []
    current_index = stages.index(view.stage) if view.stage in stages else 0

    for index, stage in enumerate(stages):
        done = index < current_index
        active = index == current_index and view.stage is not Stage.ASKING
        colour = (
            design.palette.success
            if done
            else design.palette.accent
            if active
            else design.palette.neutral
        )
        mark = "●" if active else "✓" if done else "○"
        weight = "600" if active else "400"
        rows.append(
            f'<div style="display:flex;gap:8px;align-items:center;padding:2px 0">'
            f'<span style="color:{colour}">{mark}</span>'
            f'<span style="color:{colour};font-weight:{weight};'
            f'font-size:{design.type.body_size}">{escape(stage.label)}</span>'
            "</div>"
        )

    width = 100.0 * (current_index / max(len(stages) - 1, 1))
    bar = progress(width, colour=design.palette.accent, design=design)
    notice = ""
    if view.stage is Stage.ASKING:
        # The stage list has four entries and this is not one of them, so the label has to appear
        # in the notice or the reader sees a stalled bar with no explanation.
        notice = (
            f'<div style="margin-top:8px;color:{design.palette.warning};'
            f'font-size:{design.type.body_size};font-weight:600">{escape(view.stage.label)}</div>'
            f'<div style="color:{design.palette.text_muted};'
            f'font-size:{design.type.body_size}">{escape(view.text)}</div>'
        )
    return "".join(
        [
            f'<div style="margin:8px 0">{"".join(rows)}{bar}{notice}</div>',
        ]
    )
