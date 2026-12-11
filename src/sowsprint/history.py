"""Clause-level revision history across negotiation rounds.

Why a series and not a diff
---------------------------
`diff_sow` compares two points. A reviewer holding that diff can see what changed **since the last
revision** and cannot see how a clause got there — which, after five rounds, is the question that
matters: *was this always sixty days, or did it move, and who moved it?*

So the unit here is the **revision series**: every revision of a document, each with the instruction
that produced it. A clause's history is a projection of that series, and restoring one clause is an
operation on the series rather than an edit to the current document.

What restore must not do
------------------------
Restoring clause 7.2 to its second revision must not rewind anything else. The operation therefore
produces a **new revision** in which exactly one clause changed — so the other clauses' timelines gain
an entry that says "unchanged", rather than silently losing the rounds that followed.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from .models import SOWDocument


class Change(str, Enum):
    """A clause's fate in one revision."""

    ADDED = "added"
    REMOVED = "removed"
    MODIFIED = "modified"
    UNCHANGED = "unchanged"
    LOCKED = "locked"
    #: The revision in which the clause first appears in the series at all.
    ORIGIN = "origin"


@dataclass(frozen=True)
class Round:
    """One negotiation round: a document, and why it was revised."""

    document: SOWDocument
    instruction: str = ""
    actor: str = "system"
    at: str = ""

    @property
    def revision(self) -> int:
        return self.document.revision


@dataclass(frozen=True)
class ClauseEntry:
    """One entry in a clause's timeline — what it said in one revision, and why it said it."""

    clause_number: str
    revision: int
    heading: str
    body: str
    change: Change
    instruction: str = ""
    actor: str = "system"
    at: str = ""
    citations: tuple[str, ...] = ()

    def describe(self) -> str:
        reason = f" — {self.instruction}" if self.instruction else ""
        return f"r{self.revision} {self.change.value} by {self.actor}{reason}"


@dataclass
class SOWHistory:
    """The revision series, and the projections a reviewer needs from it."""

    rounds: list[Round] = field(default_factory=list)

    # ------------------------------------------------------------------ construction
    @classmethod
    def from_documents(cls, documents: list[SOWDocument], instructions: list[str] | None = None) -> SOWHistory:
        """Build a series from documents in revision order.

        The instruction list is optional and positional: a revision without a recorded instruction is
        still a revision, and inventing one would be worse than leaving it blank.
        """
        ordered = sorted(documents, key=lambda document: document.revision)
        labels = list(instructions or [])
        rounds = []
        for position, document in enumerate(ordered):
            rounds.append(
                Round(
                    document=document,
                    instruction=labels[position] if position < len(labels) else "",
                    actor="system",
                )
            )
        return cls(rounds=rounds)

    def add(self, document: SOWDocument, *, instruction: str = "", actor: str = "system", at: str = "") -> Round:
        """Append a round. The series is ordered, and a round out of order is refused."""
        if self.rounds and document.revision <= self.rounds[-1].revision:
            raise ValueError(
                f"revision {document.revision} does not follow revision {self.rounds[-1].revision}"
            )
        round_ = Round(document=document, instruction=instruction, actor=actor, at=at)
        self.rounds.append(round_)
        return round_

    # ------------------------------------------------------------------ reads
    @property
    def latest(self) -> SOWDocument | None:
        return self.rounds[-1].document if self.rounds else None

    def history(self, clause_number: str) -> list[ClauseEntry]:
        """Every revision of one clause, with the instruction that produced each.

        Matching is by clause number, falling back to heading — the same rule `diff_sow` uses, so a
        renumbered clause is still recognised as the same clause rather than as a new one.
        """
        entries: list[ClauseEntry] = []
        heading_of: str = ""

        for position, round_ in enumerate(self.rounds):
            clause = _find(round_.document, clause_number, heading_of)
            if clause is None:
                if entries:
                    entries.append(
                        ClauseEntry(
                            clause_number=clause_number,
                            revision=round_.revision,
                            heading=heading_of,
                            body="",
                            change=Change.REMOVED,
                            instruction=round_.instruction,
                            actor=round_.actor,
                            at=round_.at,
                        )
                    )
                continue
            heading_of = clause.heading
            if not entries:
                change = Change.ORIGIN
            else:
                previous = _find(self.rounds[position - 1].document, clause_number, heading_of)
                if clause.locked:
                    change = Change.LOCKED
                elif previous is None:
                    change = Change.ADDED
                elif previous.body.strip() == clause.body.strip():
                    change = Change.UNCHANGED
                else:
                    change = Change.MODIFIED
            entries.append(
                ClauseEntry(
                    clause_number=clause.number,
                    revision=round_.revision,
                    heading=clause.heading,
                    body=clause.body,
                    change=change,
                    instruction=round_.instruction,
                    actor=round_.actor,
                    at=round_.at,
                    citations=tuple(clause.citations),
                )
            )
        return entries

    def changed_clauses(self) -> list[str]:
        """Every clause that changed at least once after it first appeared."""
        numbers = {clause.number for round_ in self.rounds for clause in round_.document.clauses}
        return sorted(
            number
            for number in numbers
            if any(
                entry.change in (Change.MODIFIED, Change.ADDED, Change.REMOVED)
                for entry in self.history(number)[1:]
            )
        )

    def rounds_of(self, clause_number: str) -> int:
        """How many times this clause appeared — the number a reviewer sees as "5 rounds"."""
        return sum(1 for entry in self.history(clause_number) if entry.change is not Change.REMOVED)

    # ------------------------------------------------------------------ restore
    def restore_clause(self, clause_number: str, *, revision: int, instruction: str = "", actor: str = "") -> SOWDocument:
        """Return a **new** document in which exactly one clause is restored to an earlier body.

        Everything else is copied from the latest revision, including every other clause's body. The
        returned document carries `revision = latest + 1`, so the restore itself becomes a round: the
        other clauses' timelines gain an "unchanged" entry rather than losing the rounds in between.
        """
        latest = self.latest
        if latest is None:
            raise ValueError("there is no revision to restore from")
        source_round = next((round_ for round_ in self.rounds if round_.revision == revision), None)
        if source_round is None:
            raise ValueError(f"revision {revision} is not in this series")
        source_clause = _find(source_round.document, clause_number, "")
        if source_clause is None:
            raise ValueError(f"clause {clause_number} is not present in revision {revision}")

        restored = copy.deepcopy(latest)
        restored.revision = latest.revision + 1
        for clause in restored.clauses:
            if clause.number == source_clause.number or clause.heading.casefold() == source_clause.heading.casefold():
                clause.body = source_clause.body
                clause.citations = list(source_clause.citations)
                # A restore is a deliberate act on an agreed clause; keeping the lock would make the
                # change invisible to the next diff.
                clause.locked = source_clause.locked
                break
        else:
            raise ValueError(f"clause {clause_number} is not present in the latest revision")

        self.add(restored, instruction=instruction or f"restore clause {clause_number} to r{revision}", actor=actor)
        return restored

    # ------------------------------------------------------------------ reporting
    def as_dict(self) -> dict[str, Any]:
        return {
            "rounds": [
                {
                    "revision": round_.revision,
                    "instruction": round_.instruction,
                    "actor": round_.actor,
                    "at": round_.at,
                    "clauses": len(round_.document.clauses),
                }
                for round_ in self.rounds
            ],
            "changed_clauses": self.changed_clauses(),
        }


def _find(document: SOWDocument, clause_number: str, heading: str):
    """Find a clause by number, then by heading. The same rule `diff_sow` uses."""
    for clause in document.clauses:
        if clause.number == clause_number:
            return clause
    if heading:
        for clause in document.clauses:
            if clause.heading.casefold() == heading.casefold():
                return clause
    return None


def build_history(documents: list[SOWDocument], instructions: list[str] | None = None) -> SOWHistory:
    """Convenience wrapper so a caller does not need to know the class name."""
    return SOWHistory.from_documents(documents, instructions)
