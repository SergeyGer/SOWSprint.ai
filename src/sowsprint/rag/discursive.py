"""Chunk a contract by its discourse structure, not by its length.

Why this exists
---------------
The structural chunker (`chunking.chunk_document`) splits on clause boundaries and then packs by
size. It is good at producing retrievable units of a predictable length, and it is blind to what
those units *are*.

That blindness costs twice in an audit. A condition attached to an obligation ends up in a
different chunk, so a verifier reading the obligation cannot see the "provided that" that limits
it. A definition lives in section 1 and an obligation using the term lives in section 7, with no
link between them — the retriever may surface the obligation and never the definition, and nothing
records that anything is missing.

This chunker keeps what the text says about its own structure: offsets into the source, the section
path, the paragraph it came from, the discourse role of each span, and the cross-references that
actually resolve.

What it is not
--------------
It does not read the corpus and it does not call a model. Every tag is produced by a rule over the
text, so the output is deterministic and can be checked by reading the span it points at. Model
labelling is described in the specification as a later, optional step behind a provider policy;
there is no policy for that yet, so there is no model here.

Unknown is a valid label. A rule that guessed would put "obligation" on a clause that merely
mentions the word, and a verifier trusting that label would be wrong with no way to tell.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------------------------
# Discourse roles
# ---------------------------------------------------------------------------------------------

#: Ordered: the first rule that matches wins, and the order encodes precedence. A sentence that
#: both excepts and obliges is an exception, because that is the part a reader must not miss.
_ROLE_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("exception", re.compile(r"\b(except|unless|other than|save (?:for|that)|excluding)\b", re.I)),
    ("condition", re.compile(r"\b(provided that|subject to|on condition|conditional upon|if and only if|where the)\b", re.I)),
    ("exclusion", re.compile(r"\b(shall not|may not|does not include|is not (?:obliged|required)|no\s+\w+\s+shall)\b", re.I)),
    ("definition", re.compile(r"(\bmeans\b|\bis defined as\b|\brefers to\b|\bhas the meaning\b|\bin this (?:agreement|section|clause)\b)", re.I)),
    ("assumption", re.compile(r"\b(assum\w+|it is assumed|for the purposes of|is taken to)\b", re.I)),
    ("deliverable", re.compile(r"\b(deliver\w*|provide|supply|milestone|deliverable|hand over)\b", re.I)),
    ("obligation", re.compile(r"\b(shall|must|is required to|undertakes? to|agrees? to)\b", re.I)),
]

#: A cross-reference that names a location. Deliberately narrow: "Section 5", "Clause 3.2",
#: "Article 7", "§ 4", "paragraph 2". A reference to "the Agreement" is not a link to a chunk.
_REFERENCE_RE = re.compile(
    r"\b(?:Section|Clause|Article|paragraph|Schedule|Annex|Exhibit|§)\s+(\d+(?:\.\d+)*)",
    re.I,
)

#: Where a clause starts. Kept in step with the document audit so both agree about structure.
_HEADING_RE = re.compile(
    r"^\s*(?:(?P<hash>#{1,6})\s+(?P<hashed>.+)"
    r"|(?P<number>\d+(?:\.\d+)*)\.?\s+(?P<numbered>.+)"
    r"|(?P<article>(?:Article|Section|Clause)\s+\d+(?:\.\d+)*)\.?\s*(?:[—:-]\s*)?(?P<articleTitle>.+)?)\s*$",
    re.I,
)

_SENTENCE_SPLIT = re.compile(r"(?<=[.;:])\s+(?=[A-Z(])")

#: A chunk longer than this is split on sentence boundaries and keeps a parent link. The limit is
#: a budget, not a semantic boundary, so the pieces remember where they came from.
MAX_CHUNK_CHARS = 1400

#: Below this, a fragment is merged forward rather than indexed alone — a dangling "provided that"
#: with no rule to qualify is worse than no chunk at all.
MIN_CHUNK_CHARS = 80


@dataclass(frozen=True)
class Link:
    """An explicit relationship the text itself states.

    Four kinds, and each one is only created where the text supports it:

    * ``refers_to`` — a named clause reference ("Section 5") and whether it resolves;
    * ``defined_by`` — a term used in this span is defined in another one;
    * ``conditions`` — this span puts a condition on another;
    * ``limits`` — this span excepts from another.

    The last two are not inferred from meaning. They are attached only when both spans are in the
    same section and the second one carries an exception or condition role — a structural fact, not
    an interpretation.
    """

    kind: str
    target: str = ""  #: the clause number or the defined term, as written
    resolved: bool = True  #: whether the target exists in this document
    #: The chunk this link points at, when it points at one. Empty for an unresolved clause number.
    target_chunk_id: str = ""


@dataclass(frozen=True)
class DiscursiveChunk:
    """One retrievable span, with everything the text knows about itself."""

    chunk_id: str
    parent_id: str
    text: str
    #: Exact offsets into the normalised source, so a citation can quote and be checked.
    start: int
    end: int
    #: Headings from the document root down to this span, outermost first.
    section_path: tuple[str, ...]
    #: 0-based index of the paragraph the span came from.
    paragraph_index: int
    #: Discourse roles detected by rule. May be empty — unknown is valid.
    roles: tuple[str, ...]
    links: tuple[Link, ...]
    #: Set when this chunk is a piece of an oversized span; points at the whole.
    parent_chunk_id: str | None = None
    #: 0-based position among the chunks of this document.
    chunk_index: int = 0

    @property
    def section(self) -> str:
        return self.section_path[-1] if self.section_path else ""


def _stable_id(parent_id: str, section_path: tuple[str, ...], start: int, text: str) -> str:
    """Deterministic identity: the same document and span always produce the same id."""
    material = f"{parent_id}|{'/'.join(section_path)}|{start}|{text[:96]}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:20]


def _roles_for(text: str) -> tuple[str, ...]:
    """Every rule that fires, in precedence order. Empty means the rules did not recognise it."""
    found = [name for name, pattern in _ROLE_RULES if pattern.search(text)]
    return tuple(found)


def _links_for(text: str, known: set[str]) -> tuple[Link, ...]:
    """Cross-references that actually resolve. An unresolved one is still recorded, flagged."""
    links: list[Link] = []
    seen: set[str] = set()
    for match in _REFERENCE_RE.finditer(text):
        target = match.group(1)
        if target in seen:
            continue
        seen.add(target)
        links.append(Link(kind="refers_to", target=target, resolved=target in known))
    return tuple(links)


#: A definition names a term and says what it means. Kept deliberately narrow: "means" and its
#: close synonyms, with the term in quotes or capitalised before it.
_DEFINITION_RE = re.compile(
    r"""(?:"([^"]{2,60})"|\u201c([^\u201d]{2,60})\u201d|\b([A-Z][\w\s\-]{1,50}?))\s+
        (?:means|shall mean|is defined as|refers to|has the meaning)""",
    re.X,
)


def defined_term(text: str) -> str:
    """The term this span defines, or an empty string when it defines nothing."""
    match = _DEFINITION_RE.search(text or "")
    if not match:
        return ""
    return next((group for group in match.groups() if group), "").strip()


def link_chunks(chunks: list[DiscursiveChunk]) -> list[DiscursiveChunk]:
    """Attach the relationships the text supports, without inventing any.

    Two kinds that the first version of this module did not produce:

    ``defined_by``
        a definition in section 1 and an obligation in section 7 that uses the term have no textual
        connection, so a retriever can surface the obligation and never the definition. The link is
        created from the *use* to the *definition*, and only when the term appears verbatim.

    ``conditions`` / ``limits``
        an obligation and the exception that limits it. The link is created only when both are in
        the same section and the second carries the corresponding role — a structural fact. Anything
        beyond that would be interpretation, and the specification forbids inventing relationships.

    Chunks with no relationships keep their links unchanged; nothing is dropped.
    """
    definitions: dict[str, str] = {}
    for chunk in chunks:
        term = defined_term(chunk.text)
        if term:
            definitions[term] = chunk.chunk_id

    enriched: list[DiscursiveChunk] = []
    previous_by_section: dict[tuple[str, ...], DiscursiveChunk] = {}

    for chunk in chunks:
        links = list(chunk.links)

        # A use of a defined term points at its definition.
        for term, definition_id in definitions.items():
            if definition_id == chunk.chunk_id:
                continue
            if term.lower() in chunk.text.lower():
                links.append(
                    Link(kind="defined_by", target=term, resolved=True, target_chunk_id=definition_id)
                )

        # An exception or a condition points at the obligation it qualifies in the same section.
        previous = previous_by_section.get(chunk.section_path)
        if previous is not None and previous.chunk_id != chunk.chunk_id:
            if "exception" in chunk.roles or "exclusion" in chunk.roles:
                links.append(
                    Link(kind="limits", target=previous.chunk_id, target_chunk_id=previous.chunk_id)
                )
            elif "condition" in chunk.roles:
                links.append(
                    Link(kind="conditions", target=previous.chunk_id, target_chunk_id=previous.chunk_id)
                )

        previous_by_section[chunk.section_path] = chunk
        enriched.append(
            DiscursiveChunk(
                chunk_id=chunk.chunk_id,
                parent_id=chunk.parent_id,
                text=chunk.text,
                start=chunk.start,
                end=chunk.end,
                section_path=chunk.section_path,
                paragraph_index=chunk.paragraph_index,
                roles=chunk.roles,
                links=tuple(links),
                parent_chunk_id=chunk.parent_chunk_id,
                chunk_index=chunk.chunk_index,
            )
        )
    return enriched


@dataclass
class _Section:
    """A heading and the body lines under it."""

    path: tuple[str, ...]
    lines: list[tuple[str, int]] = field(default_factory=list)  # (line, offset)


def _heading_for(line: str) -> tuple[int, str] | None:
    """Decide whether a line is a heading, and at what level.

    The distinction that matters: "2. Obligations" is a heading, and "2.1 The Supplier shall
    process Personal Data" is a *clause* that happens to start with a number. The first version of
    this function treated both as headings, which turned every numbered clause into an empty
    section and lost the document.

    A heading is short, does not end in a full stop, and does not carry a verb of obligation.
    """
    stripped = line.strip()
    if not stripped:
        return None

    if stripped.startswith("#"):
        level = len(stripped) - len(stripped.lstrip("#"))
        return min(level, 6), stripped.lstrip("#").strip()

    if len(stripped) > 90 or stripped.endswith((".", ";")):
        return None
    if re.search(r"\b(shall|must|will|may|is|are|agrees?|undertakes?)\b", stripped, re.I):
        return None

    numbered = re.match(r"^(\d+(?:\.\d+)*)\.?\s+(\S.*)$", stripped)
    if numbered:
        depth = numbered.group(1).count(".") + 1
        return depth + 1, f"{numbered.group(1)}. {numbered.group(2)}"

    article = re.match(r"^(Article|Section|Clause)\s+\d+(?:\.\d+)*\.?\s*(?:[—:-]\s*)?(.*)$", stripped, re.I)
    if article:
        tail = (article.group(2) or "").strip()
        title = article.group(1).title() + " " + stripped.split()[1].rstrip(".")
        return 2, f"{title} — {tail}" if tail else title

    if stripped.isupper() and 3 < len(stripped) < 90:
        return 2, stripped
    return None


@dataclass
class _Block:
    """A paragraph of body text with the offset of its first character."""

    text: str
    start: int
    section_path: tuple[str, ...]


def _blocks(text: str) -> tuple[list[_Block], set[str]]:
    """Split the document into headed paragraphs, keeping exact offsets.

    Blank lines end a paragraph. A heading starts a new section and is not itself a block — it
    becomes part of the section path of everything under it.
    """
    blocks: list[_Block] = []
    stack: list[tuple[int, str]] = []
    buffer: list[str] = []
    buffer_start = 0
    cursor = 0

    def flush() -> None:
        nonlocal buffer, buffer_start
        body = " ".join(" ".join(buffer).split()).strip()
        buffer = []
        if body:
            blocks.append(
                _Block(text=body, start=buffer_start, section_path=tuple(item[1] for item in stack))
            )

    for line in text.splitlines():
        stripped = line.strip()
        heading = _heading_for(stripped) if stripped else None
        if heading:
            flush()
            level, title = heading
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, title))
            cursor += len(line) + 1
            buffer_start = cursor
            continue
        if not stripped:
            flush()
            cursor += len(line) + 1
            buffer_start = cursor
            continue
        if not buffer:
            buffer_start = cursor
        buffer.append(stripped)
        cursor += len(line) + 1
    flush()

    known: set[str] = set()
    for _, title in stack:
        number = re.match(r"^(\d+(?:\.\d+)*)\.", title)
        if number:
            known.add(number.group(1))
    # Every heading seen, not only the ones still on the stack at the end.
    for line in text.splitlines():
        heading = _heading_for(line.strip())
        if heading:
            number = re.match(r"^(\d+(?:\.\d+)*)\.", heading[1])
            if number:
                known.add(number.group(1))
    return blocks, known


def chunk_discursive(
    text: str,
    *,
    parent_id: str,
    max_chars: int = MAX_CHUNK_CHARS,
    min_chars: int = MIN_CHUNK_CHARS,
) -> list[DiscursiveChunk]:
    """Split a document into spans that carry their own structure.

    Preamble before the first heading is kept with an empty section path: it usually holds the
    parties and the effective date, which is the only place the document says who it binds.
    """
    source = (text or "").strip()
    if not source:
        return []

    blocks, known_numbers = _blocks(source)

    # Merge fragments too short to stand alone into the following block of the same section, so a
    # dangling "provided that" never becomes a chunk without the rule it qualifies.
    merged: list[_Block] = []
    carry: _Block | None = None
    for block in blocks:
        if carry is not None:
            if carry.section_path == block.section_path:
                block = _Block(
                    text=f"{carry.text} {block.text}",
                    start=carry.start,
                    section_path=block.section_path,
                )
                carry = None
            else:
                merged.append(carry)
                carry = None
        if len(block.text) < min_chars:
            carry = block
            continue
        merged.append(block)
    if carry is not None:
        merged.append(carry)

    chunks: list[DiscursiveChunk] = []
    for paragraph_index, block in enumerate(merged):
        pieces = [block.text]
        if len(block.text) > max_chars:
            pieces = _split_sentences(block.text, max_chars)
        whole_id = (
            _stable_id(parent_id, block.section_path, block.start, block.text)
            if len(pieces) > 1
            else None
        )
        offset = block.start
        for piece in pieces:
            chunks.append(
                DiscursiveChunk(
                    chunk_id=_stable_id(parent_id, block.section_path, offset, piece),
                    parent_id=parent_id,
                    text=piece,
                    start=offset,
                    end=offset + len(piece),
                    section_path=block.section_path,
                    paragraph_index=paragraph_index,
                    roles=_roles_for(piece),
                    links=_links_for(piece, known_numbers),
                    parent_chunk_id=whole_id,
                    chunk_index=len(chunks),
                )
            )
            offset += len(piece) + 1
    return link_chunks(chunks)


def _split_sentences(text: str, max_chars: int) -> list[str]:
    """Bound an oversized span on sentence boundaries so the pieces still read."""
    sentences = [s.strip() for s in _SENTENCE_SPLIT.split(text) if s.strip()] or [text]
    pieces: list[str] = []
    buffer = ""
    for sentence in sentences:
        candidate = f"{buffer} {sentence}".strip() if buffer else sentence
        if len(candidate) > max_chars and buffer:
            pieces.append(buffer)
            buffer = sentence
        else:
            buffer = candidate
    if buffer:
        pieces.append(buffer)
    return pieces


def chunk_for_index(
    text: str,
    *,
    parent_id: str,
    strategy: str = "structural",
    chunk_size: int = 1100,
    overlap: int = 150,
):
    """Produce indexable chunks under the requested strategy, with a recorded fallback.

    The two chunkers return different types, so this converts the discursive one into the shape
    the ingester already understands. That keeps the store schema and the retriever unchanged:
    the roles and offsets travel with the chunk and are simply ignored by callers that do not read
    them.

    A discursive pass that produces nothing — a document with no recognisable structure — falls
    back to the structural splitter rather than indexing an empty document. The caller can tell
    which ran from the returned strategy name.
    """
    from .chunking import TextChunk, chunk_document

    if strategy == "discursive":
        spans = chunk_discursive(text, parent_id=parent_id)
        if spans:
            return (
                [
                    TextChunk(
                        chunk_id=span.chunk_id,
                        parent_id=span.parent_id,
                        text=span.text,
                        chunk_index=span.chunk_index,
                        section=span.section,
                        start=span.start,
                        end=span.end,
                        section_path=span.section_path,
                        roles=span.roles,
                        links=tuple(
                            (link.kind, link.target, link.resolved) for link in span.links
                        ),
                    )
                    for span in spans
                ],
                "discursive",
            )

    return (
        chunk_document(
            text,
            parent_id=parent_id,
            chunk_size=chunk_size,
            overlap=overlap,
        ),
        "structural",
    )
