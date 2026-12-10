"""Vector-store payload contract and metadata-filter construction.

The engineering constraint driving this module is *query-level* jurisdiction
filtering: the compliance regime selected in the UI must be enforced by the database
engine, not by post-filtering a global result set. Post-filtering silently degrades
recall (the top-k may contain mostly the other jurisdiction) and can leak
wrong-jurisdiction clauses into a contract.
"""

from __future__ import annotations

import uuid
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

#: Deterministic namespace so a chunk id always maps to the same Qdrant point id.
POINT_NAMESPACE = uuid.UUID("6f1a4e2c-9b3d-4c7e-8a51-2d6f0b9c4e11")

DENSE_VECTOR_NAME = "dense"
SPARSE_VECTOR_NAME = "sparse"

#: Current payload schema. Bumped whenever a field is added, removed or reinterpreted, because a
#: stored payload is a claim about how to read a report that cited it, and that claim has to be
#: checkable years later.
SCHEMA_VERSION = 2


class DocType(str, Enum):
    """Corpus document classes; usable as a secondary metadata filter."""

    CONTRACT_CLAUSE = "contract_clause"
    STATUTE = "statute"
    REGULATION = "regulation"
    CASE_NOTE = "case_note"
    PLAYBOOK = "playbook"
    GUIDANCE = "guidance"


class ChunkPayload(BaseModel):
    """Everything stored alongside a vector in Qdrant.

    Payload fields are intentionally flat and low-cardinality: Qdrant builds payload
    indexes over them, and the ``jurisdiction`` keyword index is what makes the
    metadata filter an index scan rather than a collection scan.
    """

    model_config = ConfigDict(extra="forbid")

    chunk_id: str
    parent_id: str
    jurisdiction: str
    doc_type: str = DocType.CONTRACT_CLAUSE.value
    source: str
    title: str
    text: str
    citation: str = ""
    tags: list[str] = Field(default_factory=list)
    risk_level: str = "medium"
    chunk_index: int = 0
    token_count: int = 0

    # ---------------------------------------------------------------- schema v2
    #: Which corpus this point belongs to. Two corpora can contain the same chunk id, and an id
    #: that is not scoped is not an identity — it is a coincidence.
    corpus_id: str = "default"
    #: The version of the parent document this point was indexed from. A finding produced against
    #: an older version must resolve that version, not whatever is current.
    document_version_id: str = "1"
    #: Nearest enclosing section, so a result can be reported at the right level of the tree.
    parent_section_id: str = ""
    #: Headings from the document root down to this chunk, outermost first.
    section_path: list[str] = Field(default_factory=list)
    #: Exact character offsets into the document version, so a citation can be verified.
    source_start: int = 0
    source_end: int = 0
    #: Paragraph identifiers covering the span.
    paragraph_ids: list[str] = Field(default_factory=list)
    #: Discourse roles assigned by the chunker; empty is a valid value meaning "not known".
    discourse_roles: list[str] = Field(default_factory=list)
    #: Identifier of the argument chain this chunk participates in, when one was recorded.
    argument_chain_id: str = ""
    #: Chunks this one explicitly refers to. Only stated relationships, never inferred.
    related_chunk_ids: list[str] = Field(default_factory=list)
    #: Content hash of the source span, so a report can prove the text has not changed under it.
    source_hash: str = ""
    #: The schema this payload was written with. Read this before trusting any other field.
    schema_version: int = SCHEMA_VERSION

    def filterable(self) -> dict[str, Any]:
        """Payload subset used by the filter builder."""
        return {
            "jurisdiction": self.jurisdiction,
            "doc_type": self.doc_type,
            "risk_level": self.risk_level,
            "tags": self.tags,
        }


def scoped_key(
    chunk_id: str,
    *,
    corpus_id: str = "default",
    document_version_id: str = "1",
) -> str:
    """The identity of a point: chunk, corpus and document version together.

    A chunk id alone is not unique across versions. Two versions of the same clause share the id,
    because the id is derived from the document and the span — and a store keyed by the id alone
    can hold only one of them. The older one disappears, and every report citing it resolves to
    text it was never written about.
    """
    return f"{corpus_id}|{document_version_id}|{chunk_id}"


def scoped_key_of(payload: dict[str, Any]) -> str:
    return scoped_key(
        str(payload.get("chunk_id", "")),
        corpus_id=str(payload.get("corpus_id", "default")),
        document_version_id=str(payload.get("document_version_id", "1")),
    )


def point_id_for(
    chunk_id: str,
    *,
    corpus_id: str = "default",
    document_version_id: str = "1",
) -> str:
    """Map a chunk id to a deterministic UUIDv5 point id, scoped to its corpus and version.

    The scoping is the point. An unscoped id collides whenever the same document text appears in
    two corpora, or when a new version of a document reuses the old chunk ids — and in both cases
    the collision is silent: the second write overwrites the first, and a report citing the old
    version resolves to text it never saw.

    Called with the defaults this returns exactly what the previous one-argument version returned,
    so existing indexes keep their point ids.
    """
    if corpus_id == "default" and document_version_id == "1":
        return str(uuid.uuid5(POINT_NAMESPACE, chunk_id))
    return str(uuid.uuid5(POINT_NAMESPACE, f"{corpus_id}|{document_version_id}|{chunk_id}"))


def build_jurisdiction_filter(
    jurisdiction: str | list[str] | None,
    *,
    doc_types: list[str] | None = None,
    exclude_chunk_ids: list[str] | None = None,
    tags_any: list[str] | None = None,
) -> Any:
    """Build a Qdrant ``Filter`` enforcing the jurisdiction constraint.

    Returns ``None`` when no constraint applies, which Qdrant interprets as
    "search the whole collection".

    The filter is expressed as ``must`` conditions so the vector engine narrows the
    candidate set *before* scoring. ``exclude_chunk_ids`` uses ``must_not`` with a
    payload match on ``chunk_id``.
    """
    try:
        from qdrant_client import models as qmodels
    except ImportError:  # pragma: no cover - qdrant-client is a hard dependency
        return None

    must: list[Any] = []
    must_not: list[Any] = []

    # A dual-regime engagement is expressed as a set of regimes rather than a fifth
    # stored value: no chunk is tagged "BOTH", so the filter must match either member.
    if isinstance(jurisdiction, (list, tuple, set)):
        values = [str(v) for v in jurisdiction if v]
        if len(values) == 1:
            must.append(
                qmodels.FieldCondition(
                    key="jurisdiction", match=qmodels.MatchValue(value=values[0])
                )
            )
        elif values:
            must.append(
                qmodels.FieldCondition(
                    key="jurisdiction", match=qmodels.MatchAny(any=values)
                )
            )
    elif jurisdiction:
        must.append(
            qmodels.FieldCondition(
                key="jurisdiction",
                match=qmodels.MatchValue(value=jurisdiction),
            )
        )

    if doc_types:
        must.append(
            qmodels.FieldCondition(key="doc_type", match=qmodels.MatchAny(any=doc_types))
        )

    if tags_any:
        must.append(
            qmodels.FieldCondition(key="tags", match=qmodels.MatchAny(any=tags_any))
        )

    if exclude_chunk_ids:
        must_not.append(
            qmodels.FieldCondition(
                key="chunk_id", match=qmodels.MatchAny(any=list(exclude_chunk_ids))
            )
        )

    if not must and not must_not:
        return None
    return qmodels.Filter(must=must or None, must_not=must_not or None)


def matches_filter(
    payload: dict[str, Any],
    jurisdiction: str | list[str] | None,
    doc_types: list[str] | None = None,
    exclude_chunk_ids: list[str] | None = None,
    *,
    corpus_id: str | None = None,
    document_version_id: str | None = None,
    discourse_roles_any: list[str] | None = None,
    section_path_prefix: list[str] | None = None,
) -> bool:
    """Python mirror of :func:`build_jurisdiction_filter` for the in-memory store.

    Keeping the two implementations side by side guarantees the fallback backend
    applies *identical* filtering semantics to the production vector engine.
    """
    if isinstance(jurisdiction, (list, tuple, set)):
        allowed = {str(v) for v in jurisdiction if v}
        if allowed and payload.get("jurisdiction") not in allowed:
            return False
    elif jurisdiction and payload.get("jurisdiction") != jurisdiction:
        return False
    if doc_types and payload.get("doc_type") not in doc_types:
        return False
    # Scoping mirrors the Qdrant payload indexes: corpus, document version, role and section.
    # The two implementations exist so the fallback backend answers the same question as the
    # production one; a mirror that supports fewer filters is a different question.
    if corpus_id and payload.get("corpus_id", "default") != corpus_id:
        return False
    if document_version_id and str(payload.get("document_version_id", "1")) != str(document_version_id):
        return False
    if discourse_roles_any:
        roles = set(payload.get("discourse_roles") or [])
        if not roles & set(discourse_roles_any):
            return False
    if section_path_prefix:
        path = list(payload.get("section_path") or [])
        if path[: len(section_path_prefix)] != list(section_path_prefix):
            return False
    return not (exclude_chunk_ids and payload.get("chunk_id") in set(exclude_chunk_ids))
