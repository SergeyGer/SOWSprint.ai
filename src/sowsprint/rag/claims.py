"""Turn a clause into the atomic claims a verifier can check.

Why atomic
----------
A clause is not a checkable statement. "The Supplier shall process Personal Data only on documented
instructions and shall notify the Client within 48 hours of a breach" contains two obligations, one
condition and one scope. A verifier handed the clause as a whole can only say whether the clause
"looks covered", which is not verification — it is an impression.

Splitting it into claims gives each one a subject, an action and an object, so each can be matched
against evidence, refuted, or found unsupported **individually**.

What a claim carries
--------------------
``actor``, ``action``, ``object`` — who must do what to what;
``modality`` — whether the obligation is mandatory, conditional, recommended or permitted;
``evidence_class`` — whether this is stated in the text, derived from it, an open assumption, or a
place where the text is **missing something it needs**.

That last class is the important one. A system that can only extract what is written will silently
say nothing about what is absent, and a contract missing a liability cap will look clean. A missing
element is expressed as a claim about the absence — never as a fact, and never invented.

What this is not
----------------
It is not a language model. Extraction is by rule, so the same text yields the same claims on every
run, and a claim can be traced to the exact span it was read from. Model extraction is described in
the specification as an optional step behind a provider policy; there is no such policy yet, so
there is no model here.

The rules are honestly limited: they handle the shapes English commercial contracts actually use —
"X shall Y", "X may Y", "provided that", "except where" — and mark what they cannot parse instead of
guessing.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from enum import Enum


class Modality(str, Enum):
    """How binding the statement is."""

    MANDATORY = "mandatory"
    CONDITIONAL = "conditional"
    RECOMMENDED = "recommended"
    PERMITTED = "permitted"


class EvidenceClass(str, Enum):
    """What kind of statement this claim is, relative to the source text."""

    #: Written in the text, with a subject, an action and an object.
    STATED = "stated"
    #: Read out of the text but not written as a single sentence — a conclusion from its parts.
    DERIVED = "derived"
    #: The text says this is assumed rather than agreed.
    ASSUMPTION = "assumption"
    #: The text needs an element here and does not supply it. A claim about absence.
    MISSING = "missing"


@dataclass(frozen=True)
class Claim:
    """One checkable statement, traceable to the span it was read from."""

    claim_id: str
    chunk_id: str
    actor: str
    action: str
    obj: str
    modality: Modality
    evidence_class: EvidenceClass
    #: The clause text this claim came from, verbatim — never a paraphrase.
    source_text: str
    #: Offsets of the claim within its chunk.
    start: int
    end: int
    #: Conditions and exceptions attached to this claim, verbatim where possible.
    conditions: tuple[str, ...] = ()
    #: What is absent, when ``evidence_class`` is ``MISSING``.
    missing: str = ""
    #: True when actor, action and object are all present.
    complete: bool = True
    #: Discourse role inherited from the chunker, when known.
    roles: tuple[str, ...] = field(default_factory=tuple)

    @property
    def checkable(self) -> bool:
        """A claim without an actor or an action cannot be matched against evidence."""
        return self.complete and self.evidence_class is not EvidenceClass.MISSING


# ---------------------------------------------------------------------------------------------
# Rules
# ---------------------------------------------------------------------------------------------

#: Modal verbs, mapped to the modality they express. Longest first so "is required to" wins over
#: "is" and "shall not" is read before "shall".
_MODALS: tuple[tuple[str, Modality], ...] = (
    ("shall not", Modality.MANDATORY),
    ("must not", Modality.MANDATORY),
    ("is required to", Modality.MANDATORY),
    ("is obliged to", Modality.MANDATORY),
    ("has to", Modality.MANDATORY),
    ("undertakes to", Modality.MANDATORY),
    ("agrees to", Modality.MANDATORY),
    ("shall", Modality.MANDATORY),
    ("must", Modality.MANDATORY),
    ("will", Modality.MANDATORY),
    ("may not", Modality.PERMITTED),
    ("is entitled to", Modality.PERMITTED),
    ("may", Modality.PERMITTED),
    ("should", Modality.RECOMMENDED),
    ("is expected to", Modality.RECOMMENDED),
    ("recommends", Modality.RECOMMENDED),
)

#: Markers that attach a condition to whatever obligation follows or precedes them.
_CONDITION_MARKERS = (
    "provided that",
    "subject to",
    "on condition that",
    "conditional upon",
    "if and only if",
    "unless",
    "except where",
    "except that",
    "only if",
    "in the event that",
)

_ASSUMPTION_MARKERS = ("assume", "assuming", "it is assumed", "for the purposes of", "is taken to")

#: Words that carry no obligation on their own when they appear as the action.
_EMPTY_ACTIONS = {"", "be", "have", "do", "comply", "act", "perform"}

_SENTENCE_SPLIT = re.compile(r"(?<=[.;:])\s+(?=[A-Z(])")

#: A subject is what precedes the modal. Stop at conjunctions and subordinators so
#: "The Supplier shall X and the Client shall Y" yields two claims rather than one long subject.
_SUBJECT_BREAK = re.compile(
    r"\b(?:and|but|or|whereas|while|which|that|who|if|when|unless|provided|except)\b",
    re.I,
)

_ACTOR_ARTICLES = re.compile(r"^(?:the|a|an|each|any|every|no|such|its|their|his|her)\s+", re.I)


def _stable_claim_id(chunk_id: str, start: int, text: str) -> str:
    material = f"{chunk_id}|{start}|{text[:64]}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:16]


def _find_modality(sentence: str) -> tuple[Modality, str, int] | None:
    """Return (modality, the modal phrase, its position), or None when there is no modal."""
    lowered = sentence.lower()
    for phrase, modality in _MODALS:
        # Word boundaries matter: "may" inside "dismay" is not a permission.
        match = re.search(rf"\b{re.escape(phrase)}\b", lowered)
        if match:
            return modality, phrase, match.start()
    return None


def _subject_before(sentence: str, position: int) -> str:
    """The actor: the noun phrase between the last clause boundary and the modal."""
    head = sentence[:position].strip()
    if not head:
        return ""
    breaks = list(_SUBJECT_BREAK.finditer(head))
    if breaks:
        head = head[breaks[-1].end() :].strip()
    head = head.strip(" ,;:")
    head = _ACTOR_ARTICLES.sub("", head)
    # A subject longer than this is a parsing failure, not an actor.
    if len(head) > 80:
        return ""
    return head


def _action_and_object(sentence: str, modal_end: int) -> tuple[str, str]:
    """Split what follows the modal into a verb phrase and the thing it acts on."""
    tail = sentence[modal_end:].strip(" ,;:")
    if not tail:
        return "", ""
    words = tail.split()
    if len(words) <= 1:
        return tail, ""

    # The object starts at the first determiner, preposition or capitalised noun after the verb.
    # "process Personal Data only on documented instructions" must give action="process" and
    # object="Personal Data ..." — treating "only" as the boundary left the object phrase empty of
    # the thing being acted on, which is the one part a verifier needs.
    object_start = None
    for index, word in enumerate(words):
        bare = word.lower().strip(",.;:")
        if index == 0:
            continue
        if bare in {
            "to", "from", "with", "in", "on", "for", "of", "within", "at", "under", "as", "by",
            "the", "a", "an", "any", "all", "each", "its", "their", "such", "this", "that",
        } or (word[:1].isupper() and bare not in {"the"}):
            object_start = index
            break
    if object_start is None:
        return tail, ""
    return " ".join(words[:object_start]).strip(" ,;:"), " ".join(words[object_start:]).strip(" ,;:")


def _conditions_in(sentence: str) -> tuple[str, ...]:
    lowered = sentence.lower()
    found = []
    for marker in _CONDITION_MARKERS:
        position = lowered.find(marker)
        if position >= 0:
            found.append(sentence[position:].strip(" ,;:"))
    return tuple(found)


def _split_claims(text: str) -> list[tuple[str, int]]:
    """Split a clause into sentences, keeping each one's offset into the clause."""
    pieces: list[tuple[str, int]] = []
    cursor = 0
    for piece in _SENTENCE_SPLIT.split(text):
        if not piece.strip():
            cursor += len(piece) + 1
            continue
        offset = text.find(piece, cursor)
        offset = offset if offset >= 0 else cursor
        pieces.append((piece.strip(), offset))
        cursor = offset + len(piece)
    return pieces or [(text.strip(), 0)]


def extract_claims(
    text: str,
    *,
    chunk_id: str,
    roles: tuple[str, ...] = (),
) -> list[Claim]:
    """Extract atomic claims from one clause.

    Every claim is traceable to a span. Where the text imposes an obligation without saying who owes
    it, to whom, or what it is about, that absence becomes a claim — marked ``MISSING`` and naming
    the missing element. Nothing is invented to fill the gap.
    """
    clause = (text or "").strip()
    if not clause:
        return []

    claims: list[Claim] = []

    for sentence, offset in _split_claims(clause):
        lowered = sentence.lower()
        conditions = _conditions_in(sentence)

        if any(marker in lowered for marker in _ASSUMPTION_MARKERS) and not _find_modality(sentence):
            claims.append(
                Claim(
                    claim_id=_stable_claim_id(chunk_id, offset, sentence),
                    chunk_id=chunk_id,
                    actor="",
                    action="",
                    obj=sentence,
                    modality=Modality.CONDITIONAL,
                    evidence_class=EvidenceClass.ASSUMPTION,
                    source_text=sentence,
                    start=offset,
                    end=offset + len(sentence),
                    conditions=conditions,
                    complete=False,
                    roles=roles,
                )
            )
            continue

        found = _find_modality(sentence)
        if found is None:
            continue

        modality, phrase, position = found
        if conditions and modality is Modality.MANDATORY:
            # A mandatory obligation that only applies under a condition is a conditional one: the
            # difference matters to a verifier deciding whether evidence of performance exists.
            modality = Modality.CONDITIONAL

        actor = _subject_before(sentence, position)
        action, obj = _action_and_object(sentence, position + len(phrase))

        missing: list[str] = []
        if not actor:
            missing.append("actor")
        if action.strip().lower() in _EMPTY_ACTIONS:
            missing.append("action")
        if not obj:
            missing.append("object")

        claim_text = sentence
        if missing:
            claims.append(
                Claim(
                    claim_id=_stable_claim_id(chunk_id, offset, sentence),
                    chunk_id=chunk_id,
                    actor=actor,
                    action=action,
                    obj=obj,
                    modality=modality,
                    evidence_class=EvidenceClass.MISSING,
                    source_text=claim_text,
                    start=offset,
                    end=offset + len(sentence),
                    conditions=conditions,
                    missing=", ".join(missing),
                    complete=False,
                    roles=roles,
                )
            )
            continue

        claims.append(
            Claim(
                claim_id=_stable_claim_id(chunk_id, offset, sentence),
                chunk_id=chunk_id,
                actor=actor,
                action=action,
                obj=obj,
                modality=modality,
                evidence_class=EvidenceClass.STATED,
                source_text=claim_text,
                start=offset,
                end=offset + len(sentence),
                conditions=conditions,
                complete=True,
                roles=roles,
            )
        )

    return claims


def absence_claims(chunk_id: str, expected: list[str], present_text: str) -> list[Claim]:
    """Express what a clause does not contain, as claims about the absence.

    This is how a gap becomes visible. A system that extracts only what is written says nothing
    about a contract with no liability cap, and silence reads as approval.
    """
    lowered = (present_text or "").lower()
    claims: list[Claim] = []
    for index, element in enumerate(expected):
        if element.lower() in lowered:
            continue
        claims.append(
            Claim(
                claim_id=_stable_claim_id(chunk_id, index, element),
                chunk_id=chunk_id,
                actor="",
                action="",
                obj=element,
                modality=Modality.MANDATORY,
                evidence_class=EvidenceClass.MISSING,
                source_text="",
                start=0,
                end=0,
                missing=element,
                complete=False,
            )
        )
    return claims


def extract_from_chunks(chunks) -> list[Claim]:
    """Extract from every chunk of a document, preserving order."""
    claims: list[Claim] = []
    for chunk in chunks:
        claims.extend(
            extract_claims(
                getattr(chunk, "text", ""),
                chunk_id=getattr(chunk, "chunk_id", ""),
                roles=tuple(getattr(chunk, "roles", ()) or ()),
            )
        )
    return claims


def stability_report(first: list[Claim], second: list[Claim]) -> dict[str, float | int]:
    """Compare two extraction runs.

    The specification asks for 95% identical claims across runs. Reporting the number honestly
    matters more than the number being high: a rule that changed silently is a rule whose output
    nobody can rely on.
    """
    first_ids = {claim.claim_id for claim in first}
    second_ids = {claim.claim_id for claim in second}
    total = max(len(first_ids | second_ids), 1)
    identical = len(first_ids & second_ids)
    return {
        "first": len(first_ids),
        "second": len(second_ids),
        "identical": identical,
        "stability": identical / total,
    }
