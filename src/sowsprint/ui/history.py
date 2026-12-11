"""The clause timeline: how a clause evolved, rather than only how it last changed.

A reviewer looking at a two-point diff sees "sixty days" and cannot tell whether it was always sixty or
moved during negotiation. The timeline answers the second question, and it is the one that decides
whether a position was conceded deliberately.
"""

from __future__ import annotations

from ..history import Change, ClauseEntry, SOWHistory
from .design import Design, card, empty_state, escape, section

#: How each change is labelled. "Origin" is not "added": the first time a clause appears in a series is
#: where the history starts, not a change somebody made.
_LABELS = {
    Change.ORIGIN: "origin",
    Change.ADDED: "added",
    Change.MODIFIED: "changed",
    Change.UNCHANGED: "unchanged",
    Change.LOCKED: "locked",
    Change.REMOVED: "removed",
}

_TONES = {
    Change.ORIGIN: "neutral",
    Change.ADDED: "accent",
    Change.MODIFIED: "warning",
    Change.UNCHANGED: "neutral",
    Change.LOCKED: "success",
    Change.REMOVED: "danger",
}


def render_clause_timeline(
    history: SOWHistory, clause_number: str, *, design: Design | None = None, show_unchanged: bool = False
) -> str:
    """The timeline for one clause: every revision, what it said, and why.

    Unchanged revisions are hidden by default — a five-round negotiation where a clause moved twice
    should not make the reader scan three identical entries to find the two that matter. The count is
    stated, so hiding them does not hide the number of rounds.
    """
    design = design or Design()
    entries = history.history(clause_number)
    if not entries:
        return empty_state(
            f"Clause {clause_number} has no history",
            hint="It may never have existed in this series, or it may be numbered differently.",
            design=design,
        )

    visible = entries if show_unchanged else [entry for entry in entries if entry.change is not Change.UNCHANGED]
    hidden = len(entries) - len(visible)
    heading = visible[-1].heading if visible else entries[-1].heading

    lines = [f"**{escape(clause_number)} · {escape(heading)}**", ""]
    for entry in visible:
        marker = _LABELS[entry.change]
        line = f"- **r{entry.revision}** · {marker}"
        if entry.instruction:
            line += f" — “{escape(entry.instruction)}”"
        if entry.actor:
            line += f" · {escape(entry.actor)}"
        lines.append(line)
        if entry.change in (Change.MODIFIED, Change.ADDED, Change.ORIGIN, Change.REMOVED) and entry.body:
            lines.append("")
            lines.append(f"  > {escape(entry.body)}")
            lines.append("")
    if hidden:
        lines += ["", f"_{hidden} revision(s) unchanged and hidden._"]
    return section(f"Timeline — clause {clause_number}", "\n".join(lines), design=design)


def render_series_overview(history: SOWHistory, *, design: Design | None = None) -> str:
    """The rounds, and which clauses moved in each."""
    design = design or Design()
    if not history.rounds:
        return empty_state("No revisions yet", hint="Revise the document to start a history.", design=design)
    lines = []
    for round_ in history.rounds:
        changed = sum(
            1
            for clause in round_.document.clauses
            if len(history.history(clause.number)) > 1
            and history.history(clause.number)[-1].revision == round_.revision
            and history.history(clause.number)[-1].change in (Change.MODIFIED, Change.ADDED, Change.REMOVED)
        )
        reason = f" — “{escape(round_.instruction)}”" if round_.instruction else ""
        lines.append(f"- **r{round_.revision}** · {changed} clause(s) changed{reason}")
    return section("Negotiation rounds", "\n".join(lines), design=design)


def render_restore_confirmation(
    clause_number: str, *, from_revision: int, current: ClauseEntry, target: ClauseEntry, design: Design | None = None
) -> str:
    """What restoring a clause will and will not do. A restore that silently rewinds is a trap."""
    design = design or Design()
    body = "\n".join(
        [
            f"Restore clause **{escape(clause_number)}** to revision **r{from_revision}**.",
            "",
            f"- Current body (r{current.revision}): “{escape(current.body)}”",
            f"- Restored body (r{from_revision}): “{escape(target.body)}”",
            "",
            "**No other clause changes.** The restore becomes a new revision, so the other clauses' "
            "timelines record that this round left them alone rather than losing the rounds after it.",
        ]
    )
    return card(body, title="Restore a clause", design=design)
