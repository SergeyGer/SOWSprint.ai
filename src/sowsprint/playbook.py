"""Negotiation playbooks: what to do about each clause when the other side pushes.

Why the audit is not enough
---------------------------
An audit says what is wrong with a clause. A legal operations team needs the next sentence: *if they
reject this, what do we accept instead, and who has to approve it?*

So each clause gets a position — the drafted text, a weaker but acceptable form taken from the corpus,
and the point past which the weaker form stops being acceptable. The last one is the field that makes a
playbook worth having: a fallback without an escalation trigger is an invitation to concede past the
compliance line.

What "cited from the corpus" means
----------------------------------
The fallback language is **retrieved**, not invented: it is a passage from the same corpus the contract
cites, carrying the same citation discipline. A fallback written by the model would read plausibly and
be untraceable, which is the failure mode of every generated playbook.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from .models import SOWClause, SOWDocument


class Negotiability(str, Enum):
    """How much room a clause has."""

    PREFERRED = "preferred"
    NEGOTIABLE = "negotiable"
    NON_NEGOTIABLE = "non_negotiable"

    @property
    def may_concede(self) -> bool:
        return self is not Negotiability.NON_NEGOTIABLE


#: Language that softens an obligation. A fallback is a passage that says the same thing with less
#: force, so the search prefers passages containing one of these.
_SOFTENERS = (
    "may",
    "should",
    "reasonable efforts",
    "where practicable",
    "where possible",
    "by agreement",
    "may be varied",
)

#: Language that makes an obligation unconditional.
_HARDENERS = ("shall", "must", "will", "is required to", "prohibited")


@dataclass(frozen=True)
class CorpusPassage:
    """A passage the playbook may cite as fallback language."""

    chunk_id: str
    citation: str
    text: str
    document_id: str = ""
    section: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {"chunk_id": self.chunk_id, "citation": self.citation, "text": self.text}


@dataclass(frozen=True)
class ClausePlaybook:
    """One clause's position: what we want, what we would accept, and where we stop."""

    clause_number: str
    heading: str
    preferred: str
    negotiability: Negotiability
    fallback: str = ""
    fallback_citations: tuple[str, ...] = ()
    escalation_trigger: str = ""
    reason: str = ""

    @property
    def has_fallback(self) -> bool:
        return bool(self.fallback and self.fallback_citations)

    def as_dict(self) -> dict[str, Any]:
        return {
            "clause_number": self.clause_number,
            "heading": self.heading,
            "preferred": self.preferred,
            "negotiability": self.negotiability.value,
            "fallback": self.fallback,
            "fallback_citations": list(self.fallback_citations),
            "escalation_trigger": self.escalation_trigger,
            "reason": self.reason,
        }


@dataclass
class Playbook:
    """The playbook for one document, and what it could not cover."""

    title: str
    jurisdiction: str
    entries: list[ClausePlaybook] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)

    # ------------------------------------------------------------------ coverage
    @property
    def coverage(self) -> float:
        if not self.entries:
            return 0.0
        return sum(1 for entry in self.entries if entry.has_fallback) / len(self.entries)

    def missing(self) -> list[ClausePlaybook]:
        """Entries with no fallback — each states why, so a gap is a decision rather than an omission."""
        return [entry for entry in self.entries if not entry.has_fallback]

    def non_negotiable(self) -> list[ClausePlaybook]:
        return [entry for entry in self.entries if entry.negotiability is Negotiability.NON_NEGOTIABLE]

    # ------------------------------------------------------------------ export
    def as_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "jurisdiction": self.jurisdiction,
            "coverage": round(self.coverage, 4),
            "clauses": [entry.as_dict() for entry in self.entries],
            "limitations": list(self.limitations),
        }

    def as_json(self) -> str:
        return json.dumps(self.as_dict(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"

    def as_markdown(self) -> str:
        lines = [
            f"# Negotiation playbook — {self.title}",
            "",
            f"Jurisdiction: **{self.jurisdiction}** · clauses covered: "
            f"**{sum(1 for entry in self.entries if entry.has_fallback)}/{len(self.entries)}**",
            "",
            "## Positions",
            "",
            "| Clause | Negotiability | Preferred | Fallback | Escalation trigger |",
            "| :-- | :-- | :-- | :-- | :-- |",
        ]
        for entry in self.entries:
            fallback = entry.fallback if entry.has_fallback else f"_none — {entry.reason}_"
            lines.append(
                f"| {entry.clause_number} | {entry.negotiability.value} | "
                f"{_short(entry.preferred)} | {_short(fallback)} | {_short(entry.escalation_trigger)} |"
            )
        lines += ["", "## Fallback language, by citation", ""]
        for entry in self.entries:
            if not entry.has_fallback:
                continue
            lines.append(f"### {entry.clause_number} {entry.heading}")
            lines.append("")
            lines.append(f"> {entry.fallback}")
            lines.append("")
            lines.append("Citations: " + ", ".join(f"`{citation}`" for citation in entry.fallback_citations))
            lines.append("")
        if self.limitations:
            lines += ["## Limitations", ""] + [f"- {item}" for item in self.limitations] + [""]
        return "\n".join(lines) + "\n"


def _short(text: str, limit: int = 60) -> str:
    flat = " ".join((text or "").split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


def _tokens(text: str) -> set[str]:
    return {
        token
        for token in "".join(c if c.isalnum() or c.isspace() else " " for c in (text or "").lower()).split()
        if len(token) > 3
    }


def _corpus_passages() -> list[CorpusPassage]:
    """The corpus the contract cites, as citable passages."""
    from .corpus.synthetic import generate

    passages: list[CorpusPassage] = []
    for document in generate()[0]:
        for section in document.sections:
            passages.append(
                CorpusPassage(
                    chunk_id=f"{document.document_id}#{section.number}",
                    citation=f"{document.document_id} §{section.number}",
                    text=f"{section.heading}. {section.body}",
                    document_id=document.document_id,
                    section=section.number,
                )
            )
    return passages


def _is_soft(text: str) -> bool:
    lowered = text.lower()
    return any(marker in lowered for marker in _SOFTENERS)


def _is_hard(text: str) -> bool:
    lowered = text.lower()
    return any(marker in lowered for marker in _HARDENERS)


def _find_fallback(clause: SOWClause, passages: list[CorpusPassage]) -> CorpusPassage | None:
    """The best passage that says something close to the clause, with **less force**.

    Ranking is softness first, overlap second — the opposite of the obvious order, and deliberately so.
    Ranking by overlap first produced a "fallback" that was the clause's own hard obligation quoted
    back: the most topically similar passage is usually the one we already used, and a fallback that
    restates the preferred position is not a concession.

    A passage identical to the clause body is skipped for the same reason.
    """
    wanted = _tokens(f"{clause.heading} {clause.body}")
    if not wanted:
        return None
    clause_text = " ".join(clause.body.lower().split())
    best: tuple[tuple[int, int], CorpusPassage] | None = None
    for passage in passages:
        overlap = len(wanted & _tokens(passage.text))
        if overlap < 2:
            continue
        candidate = " ".join(passage.text.lower().split())
        if clause_text and clause_text in candidate:
            # The passage merely contains the preferred text; it cannot be a weaker form of it.
            continue
        rank = (1 if _is_soft(passage.text) else 0, overlap)
        if best is None or rank > best[0]:
            best = (rank, passage)
    return best[1] if best else None


def _find_best_topical(clause: SOWClause, passages: list[CorpusPassage]) -> CorpusPassage | None:
    """The passage with the most overlap, used only to judge how binding a clause is."""
    wanted = _tokens(f"{clause.heading} {clause.body}")
    if not wanted:
        return None
    best: tuple[int, CorpusPassage] | None = None
    for passage in passages:
        overlap = len(wanted & _tokens(passage.text))
        if overlap >= 2 and (best is None or overlap > best[0]):
            best = (overlap, passage)
    return best[1] if best else None


def _negotiability(clause: SOWClause, passages: list[CorpusPassage]) -> tuple[Negotiability, str]:
    """Decide whether the clause may be conceded, and say why.

    A clause whose supporting corpus passage states an unconditional obligation in a jurisdiction the
    product treats as mandatory is not a negotiating position; it is a requirement. The rule is
    deliberately conservative: assuming negotiability when uncertain is what produces a concession the
    compliance team finds out about afterwards.
    """
    cited = [passage for passage in passages if passage.chunk_id in set(clause.citations)]
    if not cited:
        # No citation means the document was not built against this corpus. Deciding from the best
        # topical passage is still better than assuming negotiability, which is the assumption that
        # produces a concession the compliance team hears about afterwards.
        topical = _find_best_topical(clause, passages)
        if topical is not None and _is_hard(topical.text) and not _is_soft(topical.text):
            return (
                Negotiability.NON_NEGOTIABLE,
                "the clause carries no citation, and the closest corpus passage states an "
                "unconditional obligation — treat it as a requirement until reviewed",
            )
        return Negotiability.NEGOTIABLE, "no cited passage marks this clause as mandatory"
    if any(_is_hard(passage.text) and not _is_soft(passage.text) for passage in cited):
        return (
            Negotiability.NON_NEGOTIABLE,
            "the cited passage states an unconditional obligation, so this is a requirement rather than a position",
        )
    return Negotiability.NEGOTIABLE, "the cited passage permits a weaker form"


def _escalation(clause: SOWClause, negotiability: Negotiability, fallback: CorpusPassage | None) -> str:
    """The point past which the fallback stops being acceptable."""
    if negotiability is Negotiability.NON_NEGOTIABLE:
        return (
            "any weakening: the cited obligation is unconditional, so a concession needs legal sign-off "
            "before it is offered"
        )
    if fallback is None:
        return "no fallback identified, so no concession can be offered without review"
    return (
        "escalate if the other side asks for terms stricter or broader than the fallback passage; "
        "beyond it the clause no longer matches the cited source"
    )


def build(sow: SOWDocument, *, passages: list[CorpusPassage] | None = None) -> Playbook:
    """Build the playbook for a document. Every clause gets an entry, with or without a fallback."""
    corpus = passages if passages is not None else _corpus_passages()
    playbook = Playbook(title=sow.title, jurisdiction=sow.jurisdiction.value)
    covered = 0

    for clause in sow.clauses:
        negotiability, reason = _negotiability(clause, corpus)
        fallback = _find_fallback(clause, corpus) if negotiability.may_concede else None
        if fallback is not None:
            covered += 1
        playbook.entries.append(
            ClausePlaybook(
                clause_number=clause.number,
                heading=clause.heading,
                preferred=clause.body,
                negotiability=negotiability,
                fallback=fallback.text if fallback else "",
                fallback_citations=(fallback.citation,) if fallback else (),
                escalation_trigger=_escalation(clause, negotiability, fallback),
                reason="" if fallback else reason or "no corpus passage is close enough to cite as a fallback",
            )
        )

    if covered < len(playbook.entries):
        playbook.limitations.append(
            f"{len(playbook.entries) - covered} clause(s) have no citable fallback; each entry says why, "
            "and a gap is a decision for a person rather than an omission"
        )
    playbook.limitations.extend(
        [
            "Fallback language is retrieved from the bundled corpus, not written for this engagement.",
            "Negotiability is inferred from the modality of the cited passage; it is not a legal opinion.",
            "A playbook prepared without a lawyer is a starting position, not advice.",
        ]
    )
    return playbook
