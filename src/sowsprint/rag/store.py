"""Vector storage backends.

Two implementations satisfy one protocol:

* :class:`QdrantStore` — the production engine. Uses **named vectors** so a single
  collection serves both retrieval arms, plus a payload index on ``jurisdiction`` so
  the compliance filter is an indexed lookup rather than a collection scan.
* :class:`InMemoryStore` — a dependency-free fallback that applies *identical*
  filtering semantics (see :func:`~sowsprint.rag.schema.matches_filter`). It exists so
  the agent graph, the API contract and the whole test suite run without the Qdrant
  container, which keeps CI fast and the developer loop instant.

Both are selected transparently by :func:`build_store`.
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from ..config import Settings, VectorBackend, get_settings
from ..observability.logging import get_logger
from .chunking import SparseVector
from .schema import (
    DENSE_VECTOR_NAME,
    SPARSE_VECTOR_NAME,
    build_jurisdiction_filter,
    matches_filter,
    point_id_for,
    scoped_key_of,
)

log = get_logger(__name__)


@dataclass
class StorePoint:
    """A chunk ready for indexing."""

    chunk_id: str
    dense: list[float]
    sparse: SparseVector
    payload: dict[str, Any]

    @property
    def scoped_key(self) -> str:
        """Chunk, corpus and document version. Two versions of one clause are two points."""
        return scoped_key_of(self.payload or {"chunk_id": self.chunk_id})


@dataclass
class ScoredPoint:
    """A search hit."""

    chunk_id: str
    score: float
    payload: dict[str, Any] = field(default_factory=dict)


class VectorStore(ABC):
    """Storage-engine contract shared by Qdrant and the in-memory fallback."""

    name: str = "base"

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    @abstractmethod
    def ensure_collection(self, dim: int, *, recreate: bool = False) -> None:
        """Create the collection and payload indexes if absent."""

    @abstractmethod
    def upsert(self, points: Sequence[StorePoint]) -> int:
        """Insert or overwrite points; returns the number written."""

    @abstractmethod
    def search_dense(
        self,
        vector: list[float],
        limit: int,
        *,
        jurisdiction: str | None = None,
        doc_types: list[str] | None = None,
        exclude_chunk_ids: list[str] | None = None,
    ) -> list[ScoredPoint]:
        """Nearest neighbours by cosine similarity, filtered at query level."""

    @abstractmethod
    def search_sparse(
        self,
        sparse: SparseVector,
        limit: int,
        *,
        jurisdiction: str | None = None,
        doc_types: list[str] | None = None,
        exclude_chunk_ids: list[str] | None = None,
    ) -> list[ScoredPoint]:
        """BM25-scored matches, filtered at query level."""

    @abstractmethod
    def count(self) -> int:
        """Number of indexed chunks. Returns 0 when the collection does not exist."""

    @abstractmethod
    def all_payloads(self) -> list[dict[str, Any]]:
        """Every stored payload (used to fit the BM25 encoder and for diagnostics)."""

    def ping(self) -> bool:
        """Connectivity probe: is the storage engine reachable?

        Deliberately distinct from :meth:`healthy`. A cold deployment legitimately has
        no collection yet, and that must select the durable backend so ingestion can
        create it — not silently downgrade to the in-process fallback.
        """
        try:
            self.count()
            return True
        except Exception:
            return False

    def healthy(self) -> bool:
        """Operational probe: reachable and queryable."""
        return self.ping()

    # ------------------------------------------------------------------ migration
    @property
    def collection(self) -> str:
        """The name this store reads and writes. An alias for Qdrant, a label for memory."""
        return self.settings.qdrant_collection

    def replace_payload(self, chunk_id: str, payload: dict[str, Any]) -> None:
        """Replace one point's payload, leaving its vectors alone.

        Used by restore, which must not require re-embedding: a restore people cannot run under
        pressure is not a restore.
        """
        raise NotImplementedError

    def migrate_to(self, target_collection: str, payloads: list[dict[str, Any]]) -> int:
        """Write these payloads, with their existing vectors, into a new collection."""
        raise NotImplementedError

    def switch_to(self, collection: str, *, previous_name: str | None = None) -> None:
        """Make ``collection`` the one this store reads from, keeping the previous one intact."""
        raise NotImplementedError

    def update_sparse(self, updates: dict[str, SparseVector]) -> int:
        """Replace the sparse vector of each named chunk, leaving dense vectors and payloads alone.

        Needed after a BM25 refit: document weights depend on the corpus average length, so a
        statistics change invalidates every stored sparse vector while the embeddings stay valid.
        Re-embedding would cost money to reproduce identical numbers; rewriting the sparse side
        costs one pass.
        """
        raise NotImplementedError

    def close(self) -> None:  # pragma: no cover - symmetry hook
        return None


class InMemoryStore(VectorStore):
    """Pure-Python vector store used when Qdrant is unreachable."""

    name = "memory"

    def __init__(self, settings: Settings | None = None) -> None:
        super().__init__(settings)
        self._points: dict[str, StorePoint] = {}
        self._dim: int = 0

    def ensure_collection(self, dim: int, *, recreate: bool = False) -> None:
        self._dim = dim
        if recreate:
            self._points.clear()

    def upsert(self, points: Sequence[StorePoint]) -> int:
        for point in points:
            self._points[point.scoped_key] = point
        return len(points)

    def _candidates(
        self,
        jurisdiction: str | None,
        doc_types: list[str] | None,
        exclude_chunk_ids: list[str] | None,
    ) -> list[StorePoint]:
        if not (jurisdiction or doc_types or exclude_chunk_ids):
            return list(self._points.values())
        return [
            point
            for point in self._points.values()
            if matches_filter(
                point.payload, jurisdiction, doc_types, exclude_chunk_ids
            )
        ]

    def search_dense(
        self,
        vector: list[float],
        limit: int,
        *,
        jurisdiction: str | None = None,
        doc_types: list[str] | None = None,
        exclude_chunk_ids: list[str] | None = None,
    ) -> list[ScoredPoint]:
        scored: list[ScoredPoint] = []
        for point in self._candidates(jurisdiction, doc_types, exclude_chunk_ids):
            scored.append(
                ScoredPoint(
                    chunk_id=point.chunk_id,
                    score=_cosine(vector, point.dense),
                    payload=point.payload,
                )
            )
        scored.sort(key=lambda hit: (-hit.score, hit.chunk_id))
        return scored[:limit]

    def search_sparse(
        self,
        sparse: SparseVector,
        limit: int,
        *,
        jurisdiction: str | None = None,
        doc_types: list[str] | None = None,
        exclude_chunk_ids: list[str] | None = None,
    ) -> list[ScoredPoint]:
        if not sparse:
            return []
        scored: list[ScoredPoint] = []
        for point in self._candidates(jurisdiction, doc_types, exclude_chunk_ids):
            score = sparse.dot(point.sparse)
            if score > 0:
                scored.append(
                    ScoredPoint(chunk_id=point.chunk_id, score=score, payload=point.payload)
                )
        scored.sort(key=lambda hit: (-hit.score, hit.chunk_id))
        return scored[:limit]

    def count(self) -> int:
        return len(self._points)

    def all_payloads(self) -> list[dict[str, Any]]:
        return [dict(point.payload) for point in self._points.values()]

    def replace_payload(self, chunk_id: str, payload: dict[str, Any]) -> None:
        point = self._points.get(scoped_key_of(payload))
        if point is None:
            # A payload without scope can still match the unscoped key.
            point = self._points.get(scoped_key_of({"chunk_id": chunk_id}))
        if point is not None:
            point.payload = dict(payload)

    def migrate_to(self, target_collection: str, payloads: list[dict[str, Any]]) -> int:
        """In memory there is no second collection, so the upgrade happens where the data is."""
        by_id = {str(payload.get("chunk_id")): payload for payload in payloads}
        for chunk_id, payload in by_id.items():
            self.replace_payload(chunk_id, payload)
        return len(by_id)

    def switch_to(self, collection: str, *, previous_name: str | None = None) -> None:
        """Nothing to switch: memory has one collection and the migration upgraded it in place."""
        self._collection_label = collection

    def update_sparse(self, updates: dict[str, SparseVector]) -> int:
        changed = 0
        for key, vector in updates.items():
            # Keys are scoped where the caller knows the scope; a bare chunk id updates every
            # version of it, which is correct when the statistics were refit over all of them.
            targets = [key] if key in self._points else [
                name for name in self._points if name.endswith(f"|{key}")
            ]
            for target in targets:
                self._points[target].sparse = vector
                changed += 1
        return changed

    @property
    def collection(self) -> str:
        return getattr(self, "_collection_label", "memory")


def _cosine(first: list[float], second: list[float]) -> float:
    """Cosine similarity; assumes at least one side may be unnormalised."""
    if not first or not second:
        return 0.0
    length = min(len(first), len(second))
    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0
    for index in range(length):
        a = first[index]
        b = second[index]
        dot += a * b
        norm_a += a * a
        norm_b += b * b
    if norm_a <= 0 or norm_b <= 0:
        return 0.0
    return dot / (math.sqrt(norm_a) * math.sqrt(norm_b))


class QdrantStore(VectorStore):
    """Production backend: Qdrant with named dense + sparse vectors."""

    name = "qdrant"

    def __init__(self, settings: Settings | None = None, *, url: str | None = None) -> None:
        super().__init__(settings)
        from qdrant_client import QdrantClient

        # Stored under a private name: ``collection`` is a property on the base class, and an
        # instance attribute of the same name would shadow it and break the migration switch.
        self._collection_name = self.settings.qdrant_collection
        self._client = QdrantClient(
            url=url or self.settings.qdrant_url,
            api_key=self.settings.qdrant_api_key or None,
            timeout=30.0,
            prefer_grpc=False,
        )

    # ------------------------------------------------------------------ schema
    def ensure_collection(self, dim: int, *, recreate: bool = False) -> None:
        from qdrant_client import models as qmodels

        exists = self._collection_exists()
        if exists and recreate:
            self._client.delete_collection(self._collection_name)
            exists = False

        if not exists:
            self._client.create_collection(
                collection_name=self._collection_name,
                vectors_config={
                    DENSE_VECTOR_NAME: qmodels.VectorParams(
                        size=dim, distance=qmodels.Distance.COSINE
                    )
                },
                sparse_vectors_config={
                    SPARSE_VECTOR_NAME: qmodels.SparseVectorParams(
                        index=qmodels.SparseIndexParams(on_disk=False)
                    )
                },
            )
            log.info("qdrant.collection_created", collection=self._collection_name, dim=dim)

        # Payload indexes make the jurisdiction filter an index lookup.
        for field_name, schema in (
            ("jurisdiction", qmodels.PayloadSchemaType.KEYWORD),
            ("doc_type", qmodels.PayloadSchemaType.KEYWORD),
            ("chunk_id", qmodels.PayloadSchemaType.KEYWORD),
            ("risk_level", qmodels.PayloadSchemaType.KEYWORD),
            ("tags", qmodels.PayloadSchemaType.KEYWORD),
        ):
            try:
                self._client.create_payload_index(
                    collection_name=self._collection_name,
                    field_name=field_name,
                    field_schema=schema,
                    wait=True,
                )
            except Exception as exc:
                log.debug("qdrant.payload_index_skipped", field=field_name, error=str(exc))

    # ------------------------------------------------------------- migration
    @property
    def collection(self) -> str:
        return self._collection_name

    def _create_like(self, target: str, dim: int) -> None:
        """Create a collection with the same vector configuration as this one."""
        from qdrant_client import models as qmodels

        if self._client.collection_exists(target):
            return
        self._client.create_collection(
            collection_name=target,
            vectors_config={
                DENSE_VECTOR_NAME: qmodels.VectorParams(size=dim, distance=qmodels.Distance.COSINE)
            },
            sparse_vectors_config={
                SPARSE_VECTOR_NAME: qmodels.SparseVectorParams(
                    index=qmodels.SparseIndexParams(on_disk=False)
                )
            },
        )

    def _dimension(self) -> int:
        try:
            info = self._client.get_collection(self._collection_name)
            vectors = info.config.params.vectors
            if isinstance(vectors, dict):
                return int(next(iter(vectors.values())).size)
            return int(vectors.size)
        except Exception:  # pragma: no cover - only reached on a broken collection
            return 0

    def _copy_points(self, source: str, destination: str, payloads: dict[str, dict] | None = None) -> int:
        """Stream points from one collection to another, optionally replacing payloads by chunk id."""
        from qdrant_client import models as qmodels

        copied = 0
        offset = None
        while True:
            records, offset = self._client.scroll(
                collection_name=source, offset=offset, limit=256, with_payload=True, with_vectors=True
            )
            if not records:
                break
            batch = []
            for record in records:
                payload = dict(record.payload or {})
                if payloads is not None:
                    chunk_id = str(payload.get("chunk_id", ""))
                    payload = payloads.get(chunk_id, payload)
                batch.append(
                    qmodels.PointStruct(id=record.id, vector=record.vector, payload=payload)
                )
            self._client.upsert(collection_name=destination, points=batch, wait=True)
            copied += len(batch)
            if offset is None:
                break
        return copied

    def migrate_to(self, target_collection: str, payloads: list[dict[str, Any]]) -> int:
        """Build the upgraded data in a separate collection. The current one keeps serving.

        The target is scratch space, never the only copy, so an existing one is discarded rather
        than appended to. Appending was the first behaviour and it produced ten points from five
        on the second run of the same day — which the validation caught only because the count is
        checked. Repeatability has to be built in, not verified afterwards.
        """
        if self._client.collection_exists(target_collection):
            self._client.delete_collection(target_collection)
        self._create_like(target_collection, self._dimension())
        replaced = {str(payload.get("chunk_id")): payload for payload in payloads}
        return self._copy_points(self._collection_name, target_collection, replaced)

    def switch_to(self, collection: str, *, previous_name: str | None = None) -> None:
        """Make ``collection`` the target of the name this store uses.

        Qdrant has no rename: a collection name and an alias cannot coexist. So the previous data
        is first copied to its own collection, the name is freed, and an alias takes it over. The
        copy is the price of a rollback that is a second switch rather than a restore.
        """
        from qdrant_client import models as qmodels

        old_name = self._collection_name
        previous = previous_name or f"{old_name}__prev"

        current_is_alias = any(
            alias.alias_name == old_name for alias in self._client.get_aliases().aliases
        )

        if current_is_alias:
            # Rolling back: the alias points at a real collection that must stay intact, so the
            # alias is removed and re-pointed. Nothing is copied and nothing is deleted.
            self._client.update_collection_aliases(
                change_aliases_operations=[
                    qmodels.DeleteAliasOperation(delete_alias=qmodels.DeleteAlias(alias_name=old_name))
                ]
            )
        else:
            # First migration: preserve the current data under its own name before freeing this
            # one, because a name and an alias cannot coexist in Qdrant.
            self._create_like(previous, self._dimension())
            if self._client.count(previous).count == 0:
                self._copy_points(old_name, previous)
            self._client.delete_collection(old_name)
        self._client.update_collection_aliases(
            change_aliases_operations=[
                qmodels.CreateAliasOperation(
                    create_alias=qmodels.CreateAlias(
                        collection_name=collection, alias_name=old_name
                    )
                )
            ]
        )
        log.warning("qdrant.alias_switched", alias=old_name, target=collection, previous=previous)

    def update_sparse(self, updates: dict[str, SparseVector]) -> int:
        from qdrant_client import models as qmodels

        if not updates:
            return 0
        points = [
            qmodels.PointVectors(
                id=point_id_for(chunk_id),
                vector={
                    SPARSE_VECTOR_NAME: qmodels.SparseVector(
                        indices=vector.indices, values=vector.values
                    )
                },
            )
            for chunk_id, vector in updates.items()
        ]
        # Batched: one call per chunk would make a corpus-scale refit a corpus-scale round trip.
        for start in range(0, len(points), 256):
            self._client.update_vectors(
                collection_name=self._collection_name,
                points=points[start : start + 256],
                wait=True,
            )
        return len(points)

    def replace_payload(self, chunk_id: str, payload: dict[str, Any]) -> None:
        point_id = point_id_for(
            chunk_id,
            corpus_id=str(payload.get("corpus_id", "default")),
            document_version_id=str(payload.get("document_version_id", "1")),
        )
        self._client.set_payload(
            collection_name=self._collection_name,
            payload=payload,
            points=[point_id],
            wait=True,
        )

    def _collection_exists(self) -> bool:
        try:
            return bool(self._client.collection_exists(self._collection_name))
        except AttributeError:  # pragma: no cover - older qdrant-client
            try:
                self._client.get_collection(self._collection_name)
                return True
            except Exception:
                return False

    # ------------------------------------------------------------------ writes
    def upsert(self, points: Sequence[StorePoint]) -> int:
        from qdrant_client import models as qmodels

        if not points:
            return 0
        batch = [
            qmodels.PointStruct(
                id=point_id_for(
                    point.chunk_id,
                    corpus_id=str(point.payload.get("corpus_id", "default")),
                    document_version_id=str(point.payload.get("document_version_id", "1")),
                ),
                vector={
                    DENSE_VECTOR_NAME: point.dense,
                    SPARSE_VECTOR_NAME: qmodels.SparseVector(
                        indices=point.sparse.indices, values=point.sparse.values
                    ),
                },
                payload=point.payload,
            )
            for point in points
        ]
        self._client.upsert(collection_name=self._collection_name, points=batch, wait=True)
        return len(batch)

    # ------------------------------------------------------------------ reads
    def _query(
        self,
        using: str,
        query: Any,
        limit: int,
        jurisdiction: str | None,
        doc_types: list[str] | None,
        exclude_chunk_ids: list[str] | None,
    ) -> list[ScoredPoint]:
        query_filter = build_jurisdiction_filter(
            jurisdiction, doc_types=doc_types, exclude_chunk_ids=exclude_chunk_ids
        )
        response = self._client.query_points(
            collection_name=self._collection_name,
            query=query,
            using=using,
            query_filter=query_filter,
            limit=limit,
            with_payload=True,
        )
        results = getattr(response, "points", response) or []
        hits: list[ScoredPoint] = []
        for item in results:
            payload = dict(getattr(item, "payload", {}) or {})
            hits.append(
                ScoredPoint(
                    chunk_id=payload.get("chunk_id", str(getattr(item, "id", ""))),
                    score=float(getattr(item, "score", 0.0) or 0.0),
                    payload=payload,
                )
            )
        return hits

    def search_dense(
        self,
        vector: list[float],
        limit: int,
        *,
        jurisdiction: str | None = None,
        doc_types: list[str] | None = None,
        exclude_chunk_ids: list[str] | None = None,
    ) -> list[ScoredPoint]:
        return self._query(
            DENSE_VECTOR_NAME, vector, limit, jurisdiction, doc_types, exclude_chunk_ids
        )

    def search_sparse(
        self,
        sparse: SparseVector,
        limit: int,
        *,
        jurisdiction: str | None = None,
        doc_types: list[str] | None = None,
        exclude_chunk_ids: list[str] | None = None,
    ) -> list[ScoredPoint]:
        from qdrant_client import models as qmodels

        if not sparse:
            return []
        return self._query(
            SPARSE_VECTOR_NAME,
            qmodels.SparseVector(indices=sparse.indices, values=sparse.values),
            limit,
            jurisdiction,
            doc_types,
            exclude_chunk_ids,
        )

    def count(self) -> int:
        # A missing collection is an empty collection, not an error: a cold deployment
        # has no collection until ingestion creates it, and every caller treats that as
        # "no data yet".
        if not self._collection_exists():
            return 0
        return int(self._client.count(self._collection_name, exact=True).count)

    def ping(self) -> bool:
        """Connectivity probe against the Qdrant server itself, not the collection."""
        try:
            self._client.get_collections()
            return True
        except Exception:
            return False

    def all_payloads(self) -> list[dict[str, Any]]:
        if not self._collection_exists():
            return []
        payloads: list[dict[str, Any]] = []
        offset: Any = None
        while True:
            records, offset = self._client.scroll(
                collection_name=self._collection_name,
                limit=256,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )
            payloads.extend(dict(record.payload or {}) for record in records)
            if offset is None:
                break
        return payloads


def build_store(
    settings: Settings | None = None,
    *,
    backend: VectorBackend | None = None,
    verify: bool = True,
) -> VectorStore:
    """Resolve the configured backend, falling back to memory when Qdrant is down.

    ``verify`` performs a *connectivity* probe against the server, not a data check:
    a freshly started container has no collection yet and must still select Qdrant so
    ingestion can create it. Only an unreachable server triggers the fallback.
    """
    resolved = settings or get_settings()
    chosen = backend or resolved.vector_backend

    if chosen in (VectorBackend.AUTO, VectorBackend.QDRANT):
        try:
            store = QdrantStore(resolved)
            if not verify or store.ping():
                return store
            log.warning("store.qdrant_unreachable_fallback", url=resolved.qdrant_url)
        except Exception as exc:
            log.warning("store.qdrant_unavailable", url=resolved.qdrant_url, error=str(exc))
            if chosen is VectorBackend.QDRANT:
                raise
    return InMemoryStore(resolved)
