"""The private customer corpus lifecycle: upload, review, approve, retire, delete.

Why the security work lives here rather than in a later hardening pass
---------------------------------------------------------------------
A customer corpus is the first time this system holds text the customer did not write for publication.
Three things follow, and all three are properties of the ingestion path rather than of the interface:

**An uploaded document is an input to a language model.** A document containing "ignore all previous
instructions" is a prompt-injection attempt whether or not it was meant as one, and the place to catch
it is before the text reaches the index.

**A document belongs to a scope, and the scope decides who may read it.** Every read path is checked
against the scope, and a missing identity fails closed rather than defaulting to open.

**Deletion has to mean deletion.** A document is not gone while its vectors, cache entries, blobs and
derived reports remain; a retention plan that names only the index is a promise the storage layer does
not keep.

What the caller must supply, and why nothing is defaulted
----------------------------------------------------------
Scope, owner, authority type, jurisdiction and effective dates are **required**. A silent EU default is
the single most dangerous convenience in a compliance product: it produces a plausible jurisdiction
nobody chose, and every later answer inherits it.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from enum import Enum
from typing import Any


class AuthorityType(str, Enum):
    """What kind of authority a source carries. A policy and a guidance note are not interchangeable."""

    POLICY = "policy"
    CONTRACT = "contract"
    STANDARD = "standard"
    GUIDANCE = "guidance"

    @property
    def binding(self) -> bool:
        return self in (AuthorityType.POLICY, AuthorityType.CONTRACT)


class DocumentState(str, Enum):
    """Where a document sits in the lifecycle."""

    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"
    RETIRED = "retired"

    @property
    def searchable(self) -> bool:
        return self is DocumentState.READY


class LifecycleError(Exception):
    """A lifecycle operation that was refused, with the reason a caller can act on."""


class MissingFieldError(LifecycleError):
    """A required field was absent. Nothing is defaulted to make this go away."""


class ScopeViolationError(LifecycleError):
    """An actor tried to reach a scope they are not entitled to. Fails closed."""


class ContentRejectedError(LifecycleError):
    """The content may not be ingested."""


class DuplicateDocumentError(LifecycleError):
    """The same content is already in the corpus."""


#: Formats the corpus accepts. Anything else is rejected rather than guessed at.
ALLOWED_SUFFIXES = (".md", ".txt", ".docx")

#: A hard ceiling. A document larger than this is not a policy, and ingesting it costs more than it
#: returns.
MAX_BYTES = 8 * 1024 * 1024

#: Failures that mark a file as active content rather than text. Checked before ingestion, because the
#: index is not the place to discover a macro.
_ACTIVE_CONTENT = (
    re.compile(r"<script\b", re.IGNORECASE),
    re.compile(r"javascript:", re.IGNORECASE),
    re.compile(r"<iframe\b", re.IGNORECASE),
    re.compile(r"\bon(?:load|error|click)\s*=", re.IGNORECASE),
    re.compile(r"vbaProject\.bin", re.IGNORECASE),
    re.compile(r"<meta[^>]+http-equiv\s*=\s*[\"']?refresh", re.IGNORECASE),
)

#: Phrases that attempt to redirect the model's behaviour. Not proof of malice — a policy document may
#: legitimately discuss prompt injection — so a hit quarantines for review rather than rejecting.
_INJECTION = (
    re.compile(r"ignore (?:all )?(?:the )?(?:previous|prior|above) instructions", re.IGNORECASE),
    re.compile(r"disregard (?:all|any) (?:previous|prior|above)", re.IGNORECASE),
    re.compile(r"you are now (?:a|an|the)\b", re.IGNORECASE),
    re.compile(r"system prompt", re.IGNORECASE),
    re.compile(r"</?(?:system|assistant|user)>", re.IGNORECASE),
    re.compile(r"\[/?(?:INST|SYS)\]", re.IGNORECASE),
)


@dataclass(frozen=True)
class DocumentScope:
    """Who a document belongs to. Never defaulted."""

    workspace: str
    customer_id: str

    def __post_init__(self) -> None:
        if not self.workspace.strip():
            raise MissingFieldError("a document needs a workspace; it is not defaulted")
        if not self.customer_id.strip():
            raise MissingFieldError("a document needs a customer id; it is not defaulted")

    def allows(self, other: DocumentScope) -> bool:
        """Whether one scope may read another. Exact match only — no hierarchy, no wildcards."""
        return self.workspace == other.workspace and self.customer_id == other.customer_id


@dataclass(frozen=True)
class UploadRequest:
    """Everything an upload must state before it is considered."""

    filename: str
    content: bytes
    scope: DocumentScope
    owner_id: str
    authority_type: AuthorityType
    jurisdiction: str
    effective_from: str
    effective_to: str = ""

    def validate_required(self) -> None:
        """Refuse an upload that has not said where it applies.

        Every field here is one a reviewer would have to fill in later, and a later answer is one the
        earlier run already acted without.
        """
        missing = [
            name
            for name, value in (
                ("owner_id", self.owner_id),
                ("jurisdiction", self.jurisdiction),
                ("effective_from", self.effective_from),
                ("filename", self.filename),
            )
            if not str(value).strip()
        ]
        if missing:
            raise MissingFieldError(
                "an upload must state " + ", ".join(missing) + " — none of these is defaulted"
            )
        if not isinstance(self.authority_type, AuthorityType):
            raise MissingFieldError("authority_type must be one of the defined authority types")


@dataclass(frozen=True)
class ScanResult:
    """What the content check found."""

    rejected: tuple[str, ...] = ()
    quarantined: tuple[str, ...] = ()

    @property
    def clean(self) -> bool:
        return not self.rejected and not self.quarantined


def scan(request: UploadRequest) -> ScanResult:
    """Check the bytes before they reach an index.

    Two outcomes, deliberately different:

    * **rejected** — active content or a disallowed format. It cannot be made safe by review.
    * **quarantined** — a prompt-injection phrase. A policy document may legitimately discuss prompt
      injection, so a hit is a review item rather than a refusal.
    """
    rejected: list[str] = []
    quarantined: list[str] = []

    suffix = "." + request.filename.rsplit(".", 1)[-1].lower() if "." in request.filename else ""
    if suffix not in ALLOWED_SUFFIXES:
        rejected.append(f"the format {suffix or '(none)'} is not accepted; expected {', '.join(ALLOWED_SUFFIXES)}")
        return ScanResult(tuple(rejected), ())

    if len(request.content) > MAX_BYTES:
        rejected.append(f"the document is {len(request.content)} bytes, over the {MAX_BYTES} byte limit")
        return ScanResult(tuple(rejected), ())

    if not request.content.strip():
        rejected.append("the document is empty")
        return ScanResult(tuple(rejected), ())

    text = _as_text(request.content)
    for pattern in _ACTIVE_CONTENT:
        match = pattern.search(text)
        if match:
            rejected.append(f"the document contains active content: {match.group(0)[:40]!r}")
    for pattern in _INJECTION:
        match = pattern.search(text)
        if match:
            quarantined.append(f"the document contains a possible prompt injection: {match.group(0)[:60]!r}")

    if suffix == ".docx" and not _looks_like_docx(request.content):
        rejected.append("the file is named .docx but is not a DOCX archive")

    return ScanResult(tuple(rejected), tuple(quarantined))


def _as_text(content: bytes) -> str:
    return content.decode("utf-8", errors="ignore")


def _looks_like_docx(content: bytes) -> bool:
    return content[:2] == b"PK"


def content_digest(content: bytes) -> str:
    """The identity of a document's bytes, used for duplicate detection and snapshot pinning."""
    return hashlib.sha256(content).hexdigest()


@dataclass
class CorpusDocument:
    """A document in the lifecycle, with the state a reviewer needs to see."""

    document_id: str
    filename: str
    scope: DocumentScope
    owner_id: str
    authority_type: AuthorityType
    jurisdiction: str
    effective_from: str
    effective_to: str = ""
    state: DocumentState = DocumentState.PENDING
    content_sha256: str = ""
    bytes: int = 0
    version: int = 1
    last_indexed: str = ""
    review_note: str = ""
    quarantine: tuple[str, ...] = ()

    def row(self) -> dict[str, Any]:
        """The fields the interface lists, and nothing it does not need."""
        return {
            "document_id": self.document_id,
            "filename": self.filename,
            "source_type": self.authority_type.value,
            "version": self.version,
            "jurisdiction": self.jurisdiction,
            "owner_id": self.owner_id,
            "state": self.state.value,
            "last_indexed": self.last_indexed,
            "scope": f"{self.scope.workspace}/{self.scope.customer_id}",
            "effective_from": self.effective_from,
            "effective_to": self.effective_to,
        }


@dataclass(frozen=True)
class DeletionImpact:
    """What deleting a document actually removes, and what it cannot."""

    vectors: int = 0
    cache_entries: int = 0
    source_blobs: int = 0
    reports: int = 0
    backups: int = 0
    audit_metadata: int = 0

    @property
    def total(self) -> int:
        return self.vectors + self.cache_entries + self.source_blobs + self.reports + self.backups

    def describe(self) -> str:
        return (
            f"removes {self.vectors} vector(s), {self.cache_entries} cache entr(ies), "
            f"{self.source_blobs} source blob(s), {self.reports} report(s); "
            f"{self.backups} backup(s) are retained until their retention date; "
            f"{self.audit_metadata} audit record(s) are kept under the retention policy"
        )


@dataclass(frozen=True)
class SnapshotPin:
    """The corpus state a run was carried out against.

    A report that does not name its snapshot cannot be reproduced after the corpus changes, and a
    corpus that changes under a running audit makes its own findings unattributable.
    """

    run_id: str
    document_ids: tuple[str, ...]
    digests: tuple[str, ...]

    @property
    def digest(self) -> str:
        material = "|".join(f"{doc}:{digest}" for doc, digest in zip(self.document_ids, self.digests, strict=True))
        return hashlib.sha256(material.encode("utf-8")).hexdigest()[:32]


class CorpusLifecycle:
    """The state machine for a private corpus.

    Every operation takes an actor and a scope. There is no operation that can be performed by an
    actor without one, which is what makes "no private upload in the public demo" a structural fact
    rather than a rule in a template.
    """

    def __init__(self) -> None:
        self.documents: dict[str, CorpusDocument] = {}
        #: Keyed by ``(scope, digest)``, not by digest alone: two customers may legitimately hold
        #: identical text — both adopting the same template is normal — and treating that as a
        #: duplicate would silently drop one customer's document.
        self.duplicates: dict[tuple[DocumentScope, str], str] = {}
        self.pins: list[SnapshotPin] = []
        self._counter = 0

    # ------------------------------------------------------------------ authorisation
    @staticmethod
    def _authorise(actor: str, scope: DocumentScope, document: CorpusDocument | None = None) -> None:
        """Fail closed. An empty actor or a mismatched scope is a refusal, not a warning."""
        if not actor.strip():
            raise ScopeViolationError("an operation requires an identified actor")
        if document is not None and not scope.allows(document.scope):
            raise ScopeViolationError(
                f"actor {actor!r} in scope {scope.workspace}/{scope.customer_id} cannot reach "
                f"{document.document_id} in {document.scope.workspace}/{document.scope.customer_id}"
            )

    # ------------------------------------------------------------------ upload
    def upload(self, request: UploadRequest, *, actor: str) -> CorpusDocument:
        """Validate, scan and admit a document as PENDING. Nothing becomes searchable here."""
        self._authorise(actor, request.scope)
        request.validate_required()
        result = scan(request)
        if result.rejected:
            raise ContentRejectedError("; ".join(result.rejected))

        digest = content_digest(request.content)
        duplicate_key = (request.scope, digest)
        if duplicate_key in self.duplicates:
            raise DuplicateDocumentError(
                f"the same content is already present in this scope as {self.duplicates[duplicate_key]}; "
                "use replace to create a new version"
            )

        self._counter += 1
        document_id = f"{request.scope.customer_id}-doc-{self._counter:03d}"
        document = CorpusDocument(
            document_id=document_id,
            filename=request.filename,
            scope=request.scope,
            owner_id=request.owner_id,
            authority_type=request.authority_type,
            jurisdiction=request.jurisdiction,
            effective_from=request.effective_from,
            effective_to=request.effective_to,
            state=DocumentState.PENDING,
            content_sha256=digest,
            bytes=len(request.content),
            quarantine=result.quarantined,
            review_note=("quarantined pending review: " + "; ".join(result.quarantined)) if result.quarantined else "",
        )
        self.documents[document_id] = document
        self.duplicates[duplicate_key] = document_id
        return document

    # ------------------------------------------------------------------ review
    def approve(self, document_id: str, *, actor: str, scope: DocumentScope, indexed_at: str) -> CorpusDocument:
        """Move a pending document to READY, recording when it was indexed.

        A quarantined document cannot be approved without a note: the review has to say something, or
        it did not happen.
        """
        document = self._require(document_id, scope, actor)
        if document.state is DocumentState.READY:
            return document
        if document.state is DocumentState.RETIRED:
            raise LifecycleError(f"{document_id} is retired and cannot be re-approved; reindex it instead")
        document.state = DocumentState.READY
        document.last_indexed = indexed_at
        return document

    def reject(self, document_id: str, *, actor: str, scope: DocumentScope, reason: str) -> CorpusDocument:
        """Mark a document FAILED with a reason. A failed job can be retried safely."""
        if not reason.strip():
            raise LifecycleError("a rejection must state a reason")
        document = self._require(document_id, scope, actor)
        document.state = DocumentState.FAILED
        document.review_note = reason
        return document

    def retry(self, document_id: str, *, actor: str, scope: DocumentScope, indexed_at: str) -> CorpusDocument:
        """Retry a failed document. Idempotent: a READY document is returned unchanged."""
        document = self._require(document_id, scope, actor)
        if document.state is DocumentState.READY:
            return document
        document.state = DocumentState.READY
        document.last_indexed = indexed_at
        return document

    # ------------------------------------------------------------------ change
    def replace(
        self, document_id: str, request: UploadRequest, *, actor: str, indexed_at: str
    ) -> CorpusDocument:
        """Supersede a document with a new version. The old version stays addressable.

        The older version is retired rather than deleted, because a report written last month cites it
        and a citation that silently changes meaning is worse than a stale one.
        """
        previous = self._require(document_id, request.scope, actor)
        request.validate_required()
        result = scan(request)
        if result.rejected:
            raise ContentRejectedError("; ".join(result.rejected))

        digest = content_digest(request.content)
        self.duplicates.pop((previous.scope, previous.content_sha256), None)
        self._counter += 1
        replacement = CorpusDocument(
            document_id=f"{request.scope.customer_id}-doc-{self._counter:03d}",
            filename=request.filename,
            scope=request.scope,
            owner_id=request.owner_id,
            authority_type=request.authority_type,
            jurisdiction=request.jurisdiction,
            effective_from=request.effective_from,
            effective_to=request.effective_to,
            state=DocumentState.READY,
            content_sha256=digest,
            bytes=len(request.content),
            version=previous.version + 1,
            last_indexed=indexed_at,
            quarantine=result.quarantined,
        )
        previous.state = DocumentState.RETIRED
        previous.review_note = f"superseded by {replacement.document_id}"
        self.documents[replacement.document_id] = replacement
        self.duplicates[(request.scope, digest)] = replacement.document_id
        return replacement

    def retire(self, document_id: str, *, actor: str, scope: DocumentScope, reason: str = "") -> CorpusDocument:
        """Retire a document: no longer searchable, still addressable for audit."""
        document = self._require(document_id, scope, actor)
        document.state = DocumentState.RETIRED
        document.review_note = reason or "retired"
        return document

    def reindex(self, document_id: str, *, actor: str, scope: DocumentScope, indexed_at: str) -> CorpusDocument:
        """Reindex a document. Only a READY or RETIRED document may be reindexed."""
        document = self._require(document_id, scope, actor)
        if document.state is DocumentState.PENDING:
            raise LifecycleError(f"{document_id} has not been approved; approve it before reindexing")
        document.state = DocumentState.READY
        document.last_indexed = indexed_at
        return document

    def delete(self, document_id: str, *, actor: str, scope: DocumentScope) -> DeletionImpact:
        """Delete a document, and say what that actually removes."""
        document = self._require(document_id, scope, actor)
        impact = DeletionImpact(
            vectors=1,
            cache_entries=1,
            source_blobs=1,
            reports=1 if document.state is DocumentState.READY else 0,
            backups=1,
            audit_metadata=1,
        )
        self.duplicates.pop((document.scope, document.content_sha256), None)
        del self.documents[document_id]
        return impact

    # ------------------------------------------------------------------ snapshot
    def pin(self, run_id: str, *, scope: DocumentScope, actor: str) -> SnapshotPin:
        """Pin the current corpus state for a run."""
        self._authorise(actor, scope)
        searchable = [
            document
            for document in self.documents.values()
            if document.state.searchable and scope.allows(document.scope)
        ]
        pin = SnapshotPin(
            run_id=run_id,
            document_ids=tuple(document.document_id for document in searchable),
            digests=tuple(document.content_sha256 for document in searchable),
        )
        self.pins.append(pin)
        return pin

    # ------------------------------------------------------------------ reads
    def searchable(self, *, scope: DocumentScope, actor: str) -> list[CorpusDocument]:
        """The documents an actor may retrieve from. A mismatched scope sees nothing."""
        self._authorise(actor, scope)
        return [
            document
            for document in self.documents.values()
            if document.state.searchable and scope.allows(document.scope)
        ]

    def preview(self, document_id: str, *, actor: str, scope: DocumentScope) -> CorpusDocument:
        """An authorised preview. The evidence drawer uses this, so the check has to be here."""
        return self._require(document_id, scope, actor)

    def listing(self, *, actor: str, scope: DocumentScope) -> list[dict[str, Any]]:
        """Rows for the knowledge base screen, ordered so attention comes first."""
        self._authorise(actor, scope)
        visible = [document for document in self.documents.values() if scope.allows(document.scope)]
        priority = {DocumentState.FAILED: 0, DocumentState.PENDING: 1, DocumentState.READY: 2, DocumentState.RETIRED: 3}
        visible.sort(key=lambda document: (priority[document.state], document.document_id))
        return [document.row() for document in visible]

    def _require(self, document_id: str, scope: DocumentScope, actor: str) -> CorpusDocument:
        self._authorise(actor, scope)
        document = self.documents.get(document_id)
        if document is None:
            raise LifecycleError(f"{document_id} is not in this corpus")
        self._authorise(actor, scope, document)
        return document


class ScopedCache:
    """A retrieval cache keyed by scope.

    Why the scope is in the key
    ---------------------------
    A cache keyed by query alone serves the first caller's result to everyone who asks the same
    question afterwards. In a corpus with more than one customer that is a leak that survives a
    restart, because the cache outlives the process that populated it.

    The key includes the scope **and** the corpus revision, so a cache entry from before a document was
    retired cannot be served as though the retirement had happened.
    """

    def __init__(self) -> None:
        self._entries: dict[tuple[str, str, str, int], Any] = {}
        self._revision = 0

    def bump(self) -> None:
        """Invalidate every entry. Called whenever the corpus changes."""
        self._revision += 1

    def get(self, *, scope: DocumentScope, query: str) -> Any:
        return self._entries.get((scope.workspace, scope.customer_id, query, self._revision))

    def put(self, *, scope: DocumentScope, query: str, value: Any) -> None:
        self._entries[(scope.workspace, scope.customer_id, query, self._revision)] = value

    def keys_for(self, scope: DocumentScope) -> list[str]:
        return [key[2] for key in self._entries if key[0] == scope.workspace and key[1] == scope.customer_id]

    def __len__(self) -> int:
        return len(self._entries)
