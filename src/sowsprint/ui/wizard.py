"""The guided flow: two journeys, four steps each, none of them requiring a slash command.

Why a wizard and not a prompt box
---------------------------------
The prompt box is the honest interface for someone who already knows what the system does. It is a
poor one for everybody else: the first thing a new user must type is a legal brief, and the first
thing they must discover is that the corpus, the jurisdiction and the publication mode were
decisions they were never shown.

So the flow opens on a **task** — "write a new SOW" or "check a contract I already have" — and makes
the three settings that change the answer visible before anything runs.

What is deliberately not in the flow
------------------------------------
Model choice, provider, temperature, chunk size. They are real settings and they stay available, but
a first-time user has no basis for choosing between them and being asked to is how a good default
looks broken. The specification calls for them collapsed, and collapsed means *not on the path*.

The two journeys are not symmetrical
------------------------------------
A draft starts blank and the pipeline writes it. An audit starts with a document somebody else wrote
and the pipeline never writes anything: no plan, no provisioning. The interface says so at the point
of choice rather than letting a user discover it at the end.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from .design import (
    DEFAULT,
    Design,
    card,
    chip,
    empty_state,
    escape,
    section,
    tile,
)


class Journey(str, Enum):
    """What the user came to do."""

    DRAFT = "draft"
    AUDIT = "audit"

    @property
    def label(self) -> str:
        return "Write a statement of work" if self is Journey.DRAFT else "Check an existing contract"

    @property
    def description(self) -> str:
        return {
            Journey.DRAFT: (
                "Describe what needs scoping. The pipeline reads it, asks anything it cannot infer, "
                "drafts the contract and audits it against the compliance corpus."
            ),
            Journey.AUDIT: (
                "Upload or paste a contract somebody else wrote. The pipeline reads it and reports "
                "what is wrong with the text. It never edits the document and never provisions "
                "anything."
            ),
        }[self]

    @property
    def input_hint(self) -> str:
        return {
            Journey.DRAFT: "Describe the work as you would to a supplier. Voice or text.",
            Journey.AUDIT: "Paste the contract, or upload a .md, .txt or .docx file.",
        }[self]

    @property
    def accepts_upload(self) -> bool:
        return self is Journey.AUDIT


#: The journeys in the order they are offered. Explicit rather than `for journey in Journey`:
#: the order is part of the interface, and a tuple says so.
JOURNEYS: tuple[Journey, ...] = (Journey.DRAFT, Journey.AUDIT)


class Step(str, Enum):
    INPUT = "input"
    SOURCES = "sources"
    RUN = "run"
    RESULT = "result"

    @property
    def label(self) -> str:
        return {
            Step.INPUT: "Your input",
            Step.SOURCES: "What it will use",
            Step.RUN: "Running",
            Step.RESULT: "Results",
        }[self]

    @property
    def index(self) -> int:
        return STEPS.index(self)


#: The four steps in flow order.
STEPS: tuple[Step, ...] = (Step.INPUT, Step.SOURCES, Step.RUN, Step.RESULT)


SOURCES_NOTICE = (
    "These are the inputs that change the answer. They are shown before the run so that a wrong "
    "jurisdiction is a decision you can still change, not something you discover in the output."
)


@dataclass
class WizardState:
    """Everything the sources step has to disclose before a run starts."""

    journey: Journey = Journey.DRAFT
    jurisdiction: str = "EU"
    corpus: str = "bundled"
    mode: str = "dry_run"
    brief: str = ""

    @property
    def mode_label(self) -> str:
        return "live — will provision" if self.mode == "live" else "dry run — nothing provisioned"

    @property
    def corpus_label(self) -> str:
        return {
            "bundled": "Bundled compliance corpus",
            "customer": "Customer corpus",
            "none": "No corpus",
        }.get(self.corpus, self.corpus)


def render_journey_choice(*, design: Design = DEFAULT) -> str:
    """The first screen: two tasks, each saying what it will and will not do."""
    choices = []
    for journey in JOURNEYS:
        body = (
            f'<div style="font-size:14px;font-weight:600;color:{design.palette.text_strong}">'
            f"{escape(journey.label)}</div>"
            f'<div style="font-size:{design.type.body_size};color:{design.palette.text_muted};'
            f'margin-top:{design.spacing.xs}">{escape(journey.description)}</div>'
        )
        choices.append(card(body, design=design))
    return section(
        "What would you like to do?",
        "".join(choices),
        hint="No commands to remember — both journeys are buttons.",
        design=design,
    )


def render_sources_review(state: WizardState, *, design: Design = DEFAULT) -> str:
    """Everything that changes the answer, before anything runs."""
    tiles = "".join(
        [
            tile("Compliance regime", state.jurisdiction, design=design),
            tile("Corpus", state.corpus_label, design=design),
            tile("Mode", state.mode_label, design=design),
        ]
    )
    header = (
        f'<div style="font-size:{design.type.body_size};color:{design.palette.text_muted};'
        f'margin-bottom:{design.spacing.sm}">{escape(SOURCES_NOTICE)}</div>'
    )
    advanced = (
        f'<div style="font-size:{design.type.label_size};color:{design.palette.neutral};'
        f'margin-top:{design.spacing.sm}">Model and provider settings are under Settings; '
        f"the defaults suit most work.</div>"
    )
    return section(
        "What it will use",
        header + tiles + advanced,
        design=design,
    )


def render_audit_limits(*, design: Design = DEFAULT) -> str:
    """What an audit will not do, stated at the point of choice rather than after."""
    return card(
        f'<div style="font-size:{design.type.body_size};color:{design.palette.text_muted}">'
        f"An audit reads and reports. It does not edit the document, does not generate a delivery "
        f"plan, and does not provision anything. Suggested changes are text you can act on.</div>",
        title="What an audit does not do",
        design=design,
    )


def render_step_indicator(step: Step, *, design: Design = DEFAULT) -> str:
    """Where the user is in the four-step flow."""
    parts: list[str] = []
    for candidate in STEPS:
        if candidate.index < step.index:
            colour, marker = design.palette.success, "✓"
        elif candidate.index == step.index:
            colour, marker = design.palette.accent, "●"
        else:
            colour, marker = design.palette.neutral, "○"
        parts.append(
            f'<span style="color:{colour};margin-right:12px;font-size:{design.type.body_size}">'
            f"{marker} {escape(candidate.label)}</span>"
        )
    return f'<div style="margin:{design.spacing.sm} 0">{"".join(parts)}</div>'


@dataclass(frozen=True)
class ResultSummary:
    """The overview a reader sees before reading anything long."""

    title: str
    status: str
    version: int = 1
    jurisdiction: str = "EU"
    audit_passed: bool | None = None
    quality_score: float | None = None
    clause_count: int = 0
    finding_count: int = 0
    artefacts: tuple[str, ...] = field(default_factory=tuple)


def render_result_overview(summary: ResultSummary, *, design: Design = DEFAULT) -> str:
    """The sticky summary: what this is, whether it passed, and what exists."""
    from .design import status_chip

    verdict = ""
    if summary.audit_passed is True:
        verdict = chip("audit passed", tone="success", design=design)
    elif summary.audit_passed is False:
        verdict = chip("audit blocked", tone="danger", design=design)
    score = (
        tile("Quality", f"{summary.quality_score:.2f}", design=design)
        if summary.quality_score is not None
        else ""
    )
    tiles = (
        f'<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:{design.spacing.sm}">'
        f"{tile('Version', f'v{summary.version}', design=design)}"
        f"{tile('Clauses', str(summary.clause_count), design=design)}"
        f"{tile('Findings', str(summary.finding_count), design=design)}"
        f"{score}</div>"
    )
    head = (
        f'<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">'
        f'<span style="font-size:16px;font-weight:600;color:{design.palette.text_strong}">'
        f"{escape(summary.title)}</span>"
        f"{status_chip(summary.status, design=design)}"
        f'{chip(summary.jurisdiction, tone="accent", design=design)}{verdict}</div>'
    )
    artefacts = ""
    if summary.artefacts:
        listed = ", ".join(summary.artefacts)
        artefacts = (
            f'<div style="font-size:{design.type.label_size};color:{design.palette.neutral};'
            f'margin-top:{design.spacing.sm}">Artefacts: {escape(listed)}</div>'
        )
    return head + tiles + artefacts


def render_result_tabs(*, journey: Journey, design: Design = DEFAULT) -> str:
    """Which sections a result has. An audit has no delivery plan, and saying so here is cheaper
    than a user looking for one."""
    tabs = ["Overview", "Document", "Findings", "Evidence"]
    if journey is Journey.DRAFT:
        tabs += ["Delivery plan", "Export"]
    else:
        tabs += ["Export"]
    rendered = " · ".join(
        f'<span style="color:{design.palette.text_muted};font-size:{design.type.body_size}">'
        f"{escape(tab)}</span>"
        for tab in tabs
    )
    note = ""
    if journey is Journey.AUDIT:
        note = (
            f'<div style="font-size:{design.type.label_size};color:{design.palette.neutral};'
            f'margin-top:{design.spacing.xs}">An audit has no delivery plan: nothing was drafted, '
            f"so there is nothing to plan.</div>"
        )
    return f"<div>{rendered}{note}</div>"


def render_input_prompt(state: WizardState, *, design: Design = DEFAULT) -> str:
    """The input step, worded for the journey the user chose."""
    accepts = "upload or paste" if state.journey.accepts_upload else "type or dictate"
    body = (
        f'<div style="font-size:{design.type.body_size};color:{design.palette.text_muted}">'
        f"{escape(state.journey.input_hint)}</div>"
        f'<div style="font-size:{design.type.label_size};color:{design.palette.neutral};'
        f'margin-top:{design.spacing.xs}">You can {accepts}.</div>'
    )
    return section(state.journey.label, body, design=design)


def render_no_document_state(*, design: Design = DEFAULT) -> str:
    """What an audit says when it was given nothing to read — distinct from "no evidence"."""
    return empty_state(
        "There is no document to audit yet.",
        hint="Paste the contract text, or upload a .md, .txt or .docx file.",
        design=design,
    )


def render_sticky_summary(state: WizardState, *, design: Design = DEFAULT) -> str:
    """The summary that stays visible while the document scrolls."""
    return (
        f'<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;'
        f'padding:{design.spacing.xs} 0;border-bottom:1px solid {design.palette.border}">'
        f"{chip(state.journey.label, tone='accent', design=design)}"
        f"{chip(state.jurisdiction, design=design)}"
        f"{chip(state.mode_label, design=design)}"
        f"</div>"
    )


def render_export_options(*, journey: Journey, artefacts: tuple[str, ...] = (), design: Design = DEFAULT) -> str:
    """Export, worded by journey: an audit exports a report, a draft exports a contract."""
    if not artefacts:
        return card(
            f'<div style="color:{design.palette.text_muted}">Nothing to export yet.</div>',
            design=design,
        )
    listed = "".join(
        f'<div style="font-size:{design.type.body_size};color:{design.palette.text}">'
        f"{escape(name)}</div>"
        for name in artefacts
    )
    heading = "Audit report" if journey is Journey.AUDIT else "Contract and backlog"
    return card(listed, title=heading, design=design)
