"""Document-first navigation: the contract is the object, the conversation is how you got there.

Why this is not the chat log
----------------------------
The interface this replaces opened on a description of the pipeline and then a chat transcript. Every
value in the product — a Statement of Work, its version, its audit verdict, who approved it — existed
only as a message somewhere in that transcript, and finding last week's contract meant scrolling.

A document-first interface opens on the **documents**. Each one carries the facts a reviewer needs
to decide whether to open it: title, status, jurisdiction, version, when it last moved. The
conversation remains, one level down, as the history of how a document reached its current state.

What a summary deliberately does not carry
------------------------------------------
No cost, no token counts, no agent names. Those belong to the run, and putting them on the document
card makes the card a dashboard. A reviewer deciding *which contract* needs none of it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .design import DEFAULT, Design, card, chip, code, empty_state, escape, section, status_chip

#: Statuses that mean "this needs a person". They sort first, because a list nobody has to scan is
#: worth more than a list in creation order.
ATTENTION = frozenset({"awaiting_approval", "needs_review", "blocked", "failed", "halted"})

#: How a run status is presented. The domain status is the source; this is only its label.
_STATUS_LABEL = {
    "running": "in progress",
    "completed": "completed",
    "awaiting_approval": "awaiting approval",
    "needs_review": "needs review",
    "blocked": "blocked",
    "failed": "failed",
    "halted": "halted",
}


@dataclass(frozen=True)
class DocumentSummary:
    """One contract as it appears in the index."""

    document_id: str
    title: str
    status: str = "running"
    jurisdiction: str = "EU"
    version: int = 1
    mode: str = "dry_run"
    stage: str = ""
    updated_at: str = ""

    @property
    def needs_attention(self) -> bool:
        return self.status.lower() in ATTENTION

    @property
    def label(self) -> str:
        return _STATUS_LABEL.get(self.status.lower(), self.status.replace("_", " "))

    @property
    def display_title(self) -> str:
        """An untitled document is still identifiable — by its id, not by the word "untitled"."""
        return (self.title or "").strip() or f"Untitled · {self.document_id}"


def from_run_record(record: Any) -> DocumentSummary:
    """Adapt a stored run to the index. Tolerant of missing fields on purpose.

    An older record may predate every field this reads; an index that raises on one old row is
    worse than an index that shows that row with less detail.
    """
    return DocumentSummary(
        document_id=str(getattr(record, "run_id", "") or ""),
        title=str(getattr(record, "title", "") or ""),
        status=str(getattr(record, "status", "running") or "running"),
        jurisdiction=str(getattr(record, "jurisdiction", "EU") or "EU"),
        version=int(getattr(record, "current_version", 1) or 1),
        mode=str(getattr(record, "publication_mode", "dry_run") or "dry_run"),
        stage=str(getattr(record, "stage", "") or ""),
        updated_at=str(getattr(record, "updated_at", "") or ""),
    )


def order_documents(documents: list[DocumentSummary]) -> list[DocumentSummary]:
    """Documents needing a person first, then most recently moved.

    Sorting by recency alone buries the one that is blocked and has been for a week — the oldest
    item is the one most likely to need attention, which is exactly backwards.
    """
    return sorted(
        documents,
        key=lambda doc: (not doc.needs_attention, _recency_key(doc.updated_at)),
    )


def _recency_key(value: str) -> str:
    """Largest-first string key for an ISO timestamp; empty sorts last."""
    return value[:19] if value else ""


def document_card(document: DocumentSummary, *, design: Design = DEFAULT) -> str:
    """One document as a card."""
    mode = "live" if document.mode == "live" else "dry run"
    meta = " · ".join(
        part
        for part in (
            f"v{document.version}",
            mode,
            document.jurisdiction,
            document.updated_at[:19].replace("T", " ") + " UTC" if document.updated_at else "",
        )
        if part
    )
    head = (
        f'<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">'
        f'<span style="font-weight:600;color:{design.palette.text_strong}">'
        f"{escape(document.display_title)}</span>"
        f"{status_chip(document.status, design=design)}"
        "</div>"
    )
    meta_line = (
        f'<div style="font-size:{design.type.body_size};color:{design.palette.text_muted};'
        f'margin-top:{design.spacing.xs}">{escape(meta)}</div>'
    )
    identifier = (
        f'<div style="font-size:{design.type.label_size};color:{design.palette.neutral};'
        f'margin-top:{design.spacing.xs}">open with {code(document.document_id, design=design)}</div>'
    )
    return card(
        head + meta_line + identifier,
        accent=design.status_colour(document.status),
        design=design,
    )


def render_document_index(
    documents: list[DocumentSummary],
    *,
    heading: str = "Your contracts",
    design: Design = DEFAULT,
) -> str:
    """The landing page: the documents, and what to do when there are none."""
    if not documents:
        return section(
            heading,
            empty_state(
                "No contracts yet.",
                hint="Describe what needs scoping and the first one is created.",
                design=design,
            ),
            design=design,
        )

    ordered = order_documents(documents)
    attention = [doc for doc in ordered if doc.needs_attention]
    body = "".join(document_card(doc, design=design) for doc in ordered)

    hint = ""
    if attention:
        hint = f"{len(attention)} need{'s' if len(attention) == 1 else ''} your attention."
    return section(heading, body, hint=hint, design=design)


def render_breadcrumb(parts: list[str], *, design: Design = DEFAULT) -> str:
    """Where the reader is. A document-first interface has depth, and depth needs breadcrumbs."""
    if not parts:
        return ""
    crumbs = (
        f'<span style="color:{design.palette.neutral};margin:0 6px">›</span>'
    ).join(
        f'<span style="color:{design.palette.text_muted}">{escape(part)}</span>' for part in parts[:-1]
    )
    last = f'<span style="color:{design.palette.text_strong}">{escape(parts[-1])}</span>'
    return (
        f'<div style="font-size:{design.type.body_size};margin-bottom:{design.spacing.sm}">'
        f"{crumbs}{crumbs and ''}{last}</div>"
    )


def render_document_header(
    document: DocumentSummary,
    *,
    design: Design = DEFAULT,
) -> str:
    """The top of a document page: what this is, and what state it is in."""
    return "".join(
        [
            render_breadcrumb(["Contracts", document.display_title], design=design),
            card(
                f'<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">'
                f'<span style="font-size:18px;font-weight:600;color:{design.palette.text_strong}">'
                f"{escape(document.display_title)}</span>"
                f"{status_chip(document.status, design=design)}"
                f"{chip(document.jurisdiction, tone='accent', design=design)}"
                "</div>"
                f'<div style="font-size:{design.type.body_size};color:{design.palette.text_muted};'
                f'margin-top:{design.spacing.xs}">Version {document.version} · '
                f"{escape('live' if document.mode == 'live' else 'dry run')} · "
                f"updated {escape(document.updated_at[:19].replace('T', ' '))} UTC</div>",
                design=design,
            ),
        ]
    )
