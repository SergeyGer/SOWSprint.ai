"""The evidence panel: what a reviewer reads before deciding, and the decision itself.

Why the panel exists at all
---------------------------
A single confidence number invites trust it has not earned. "0.87" tells a reviewer nothing they can
check, and a reviewer who cannot check is not reviewing — they are ratifying.

So the panel shows the claim, the exact quote it rests on, where that quote lives, and which version
it came from. Where evidence argues the other way it appears **beside** the supporting evidence, not
instead of it: a reviewer comparing two panes is being asked to compare, and one comparing a pane to
their memory is being asked to remember.

The decision is part of the panel, not a separate screen
--------------------------------------------------------
Approve / flag / request revision sit with the evidence that justifies them. A decision button on a
different page is a decision made without the material in front of you.
"""

from __future__ import annotations

from dataclasses import dataclass

from .design import DEFAULT, Design, card, chip, empty_state, escape, section


@dataclass(frozen=True)
class Filter:
    """How the reviewer narrowed the list."""

    severity: str = ""
    status: str = ""

    @property
    def active(self) -> bool:
        return bool(self.severity or self.status)

    def describe(self) -> str:
        parts = []
        if self.severity:
            parts.append(f"severity: {self.severity}")
        if self.status:
            parts.append(f"status: {self.status}")
        return " · ".join(parts)


def filter_results(results, *, severity: str = "", status: str = "") -> list:
    """Filter, with unresolved first.

    The specification asks for unresolved first and it is the right default: the findings a reviewer
    can do least about are the ones most likely to be overlooked.
    """
    selected = [
        result
        for result in results
        if (not severity or result.severity == severity) and (not status or result.status == status)
    ]
    return sorted(selected, key=lambda result: (result.inspectable, not result.detail))


def render_filters(results, *, current: Filter, design: Design = DEFAULT) -> str:
    """The filter row, with counts so a reviewer knows what they are hiding."""
    severities: dict[str, int] = {}
    statuses: dict[str, int] = {}
    for result in results:
        severities[result.severity] = severities.get(result.severity, 0) + 1
        statuses[result.status] = statuses.get(result.status, 0) + 1

    def row(label: str, values: dict[str, int], selected: str, key: str) -> str:
        parts = [
            chip(
                f"all ({sum(values.values())})",
                tone="accent" if not selected else "neutral",
                design=design,
            )
        ]
        for value, count in sorted(values.items()):
            parts.append(chip(f"{value} ({count})", tone="accent" if value == selected else "neutral", design=design))
        return (
            f'<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;'
            f'margin:{design.spacing.xs} 0">'
            f'<span style="font-size:{design.type.label_size};color:{design.palette.text_muted};'
            f'min-width:60px">{escape(label)}</span>{"".join(parts)}</div>'
        )

    # The active filter is stated in words as well as being the accented chip: an accented chip is
    # invisible to a reader who cannot distinguish the accent colour.
    active = ""
    if current.active:
        active = (
            f'<div style="font-size:{design.type.label_size};color:{design.palette.neutral};'
            f'margin-top:{design.spacing.xs}">Filtered by {escape(current.describe())}</div>'
        )
    return (
        row("Severity", severities, current.severity, "severity")
        + row("Status", statuses, current.status, "status")
        + active
    )


def render_quote(
    *,
    text: str,
    citation: str,
    version: str = "",
    heading: str = "",
    source_class: str = "",
    current: bool = True,
    design: Design = DEFAULT,
) -> str:
    """One quoted span, with everything a reviewer needs to find it themselves."""
    meta = " · ".join(
        part for part in (heading, citation, f"v{version}" if version else "", source_class) if part
    )
    marks = "" if current else chip("outdated version", tone="warning", design=design)
    return (
        f'<div style="background:{design.palette.surface};border-left:2px solid '
        f'{design.palette.accent if current else design.palette.warning};'
        f'padding:{design.spacing.sm};margin:{design.spacing.xs} 0;'
        f'border-radius:{design.radii.sm}">'
        f'<div style="font-size:{design.type.label_size};color:{design.palette.text_muted};'
        f'display:flex;gap:8px;align-items:center;flex-wrap:wrap">{escape(meta)}{marks}</div>'
        f'<div style="font-size:{design.type.body_size};color:{design.palette.text};'
        f'margin-top:{design.spacing.xs};font-style:italic">“{escape(text)}”</div>'
        "</div>"
    )


def render_inspected_finding(result, *, design: Design = DEFAULT) -> str:
    """One finding with its supporting and contrary evidence side by side."""
    from ..rag.resolve import ResolutionStatus

    head = (
        f'<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">'
        f'<span style="font-weight:600;color:{design.palette.text_strong}">'
        f"{escape(result.clause_id)}</span>"
        f"{chip(result.severity, design=design)}"
        f"{chip(result.status.replace('_', ' '), design=design)}</div>"
        f'<div style="font-size:{design.type.body_size};color:{design.palette.text};'
        f'margin-top:{design.spacing.xs}">{escape(result.detail)}</div>'
    )

    def pane(title: str, pairs, tone: str) -> str:
        if not pairs:
            return card(
                f'<div style="color:{design.palette.text_muted};'
                f'font-size:{design.type.body_size}">None found.</div>',
                title=title,
                design=design,
            )
        quotes = "".join(
            render_quote(
                text=resolution.text,
                citation=resolution.payload.get("citation") or citation.chunk_id,
                version=str(resolution.payload.get("document_version_id", "")),
                heading=str(resolution.payload.get("title", "")),
                source_class=str(resolution.payload.get("doc_type", "")),
                current=resolution.status is ResolutionStatus.EXACT,
                design=design,
            )
            for citation, resolution in pairs
        )
        return card(quotes, title=title, accent=tone, design=design)

    panes = (
        f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:8px">'
        f"{pane('Supporting evidence', result.supporting, design.palette.success)}"
        f"{pane('Contrary evidence', result.contrary, design.palette.danger)}"
        "</div>"
    )
    unresolved = result.unresolved
    warning = ""
    if unresolved:
        warning = (
            f'<div style="font-size:{design.type.body_size};color:{design.palette.warning};'
            f'margin-top:{design.spacing.xs}">{unresolved} citation(s) do not resolve to a span in '
            f"this revision. The evidence below cannot be checked against the document as it "
            f"stands.</div>"
        )
    accent = design.palette.danger if unresolved else design.palette.neutral
    return card(head + warning + panes, accent=accent, design=design)


def render_inspection(results, *, current_filter: Filter | None = None, design: Design = DEFAULT) -> str:
    """The whole panel: filters, then the findings, unresolved first."""
    if not results:
        return empty_state(
            "No findings to inspect.",
            hint="The audit reported nothing, so there is no evidence to review.",
            design=design,
        )
    shown = filter_results(results, severity=(current_filter.severity if current_filter else ""),
                           status=(current_filter.status if current_filter else ""))
    if not shown:
        return empty_state(
            "No findings match this filter.",
            hint="Clear the filter to see the rest.",
            design=design,
        )
    body = "".join(render_inspected_finding(result, design=design) for result in shown)
    return section(
        "Evidence",
        render_filters(results, current=current_filter or Filter(), design=design) + body,
        hint=f"{len(shown)} of {len(results)} finding(s)",
        design=design,
    )


def render_decision_panel(
    *,
    available: bool,
    reason: str = "",
    actor: str = "",
    revision: int = 1,
    design: Design = DEFAULT,
) -> str:
    """The three decisions, with acceptance disabled and the reason stated when it is."""
    from ..review import Decision

    rows = []
    for decision in (Decision.ACCEPT, Decision.FLAG, Decision.REQUEST_REVISION):
        blocked = decision.blocks_approval and not available
        colour = design.palette.neutral if blocked else design.palette.accent
        suffix = " (unavailable)" if blocked else ""
        rows.append(
            f'<div style="font-size:{design.type.body_size};color:{colour};padding:2px 0">'
            f"{escape(decision.label + suffix)}</div>"
        )
    note = (
        f'<div style="font-size:{design.type.body_size};color:{design.palette.warning};'
        f'margin-top:{design.spacing.sm}">{escape(reason)}</div>'
        if reason and not available
        else ""
    )
    attribution = (
        f'<div style="font-size:{design.type.label_size};color:{design.palette.neutral};'
        f'margin-top:{design.spacing.sm}">Recorded against revision {revision}'
        f"{' by ' + escape(actor) if actor else ''}.</div>"
    )
    return card("".join(rows) + note + attribution, title="Your decision", design=design)


def render_pending_state(*, partial: bool = False, error: str = "", design: Design = DEFAULT) -> str:
    """Pending, partial and failed are distinct, and each says what to do.

    The specification asks for these to be explicit because the alternative — a spinner that never
    resolves — is indistinguishable from a slow run forever.
    """
    if error:
        return card(
            f'<div style="font-size:{design.type.body_size};color:{design.palette.danger}">'
            f"{escape(error)}</div>"
            f'<div style="font-size:{design.type.label_size};color:{design.palette.text_muted};'
            f'margin-top:{design.spacing.xs}">Re-run verification after fixing the input.</div>',
            title="Verification could not complete",
            accent=design.palette.danger,
            design=design,
        )
    if partial:
        return card(
            f'<div style="font-size:{design.type.body_size};color:{design.palette.warning}">'
            f"Some claims were not checked. The results below are incomplete, not final.</div>",
            title="Partial result",
            accent=design.palette.warning,
            design=design,
        )
    return card(
        f'<div style="font-size:{design.type.body_size};color:{design.palette.text_muted}">'
        f"Verification is running.</div>",
        title="Pending",
        design=design,
    )


def render_rerun_action(*, design: Design = DEFAULT) -> str:
    """After a revision, verification has to run again — and that has to be offerable."""
    return card(
        f'<div style="font-size:{design.type.body_size};color:{design.palette.text}">'
        f"The document changed after this verification. Re-run it before deciding: the evidence "
        f"below was resolved against an earlier revision.</div>",
        title="Re-run verification",
        accent=design.palette.warning,
        design=design,
    )
