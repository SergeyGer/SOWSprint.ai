"""The knowledge base manager: list, upload, confirm, and say what a deletion costs.

Why the confirmations are built here rather than in the template
----------------------------------------------------------------
A delete confirmation that says "are you sure?" tells the reader nothing they did not already know.
The one that helps says **which reports cited the document**, **what will be removed** and **what will
survive** — and then asks for a role that is allowed to accept that.

The same applies to the public demo: "no private upload here" is a property of the rendered screen,
not a promise in a deployment note, so it is a function that returns the screen.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

from .design import Design, card, chip, divider, empty_state, escape, section

#: Roles that may change the corpus. Anyone else may read it.
WRITE_ROLES = frozenset({"corpus-owner", "corpus-admin"})


class UploadStep(str, Enum):
    """The wizard's steps, in order. The labels are what the reviewer sees."""

    CHOOSE = "Choose a file"
    DESCRIBE = "State scope, owner, authority and dates"
    PREVIEW = "Preview what will be indexed"
    CONFIRM = "Confirm and submit"

    @property
    def index(self) -> int:
        return list(UploadStep).index(self)


STEPS: tuple[UploadStep, ...] = tuple(UploadStep)


def state_chip(state: str, design: Design | None = None) -> str:
    """A coloured chip for a document state. Attention states are not the same colour as ready ones."""
    design = design or Design()
    tones = {
        "ready": "success",
        "pending": "warning",
        "failed": "danger",
        "retired": "neutral",
    }
    label = {
        "ready": "Ready",
        "pending": "Pending review",
        "failed": "Failed",
        "retired": "Retired",
    }.get(state, state)
    return chip(label, tone=tones.get(state, "neutral"), design=design)


def render_document_table(rows: list[dict[str, Any]], *, design: Design | None = None) -> str:
    """The list screen: one row per document, attention first.

    The order is decided by the caller (the lifecycle sorts failed and pending first), because a
    screen that hides a failed upload below thirty ready ones is a screen where the failure is not
    seen.
    """
    design = design or Design()
    if not rows:
        return empty_state(
            "No sources yet",
            hint="Upload a Markdown, DOCX or TXT document to build the knowledge base.",
            design=design,
        )

    header = (
        "| Document | Type | Version | Jurisdiction | Owner | State | Last indexed | Scope |\n"
        "| :-- | :-- | --: | :-- | :-- | :-- | :-- | :-- |"
    )
    lines = [header]
    for row in rows:
        lines.append(
            "| {filename} | {type} | {version} | {jurisdiction} | {owner} | {state} | {indexed} | {scope} |".format(
                filename=escape(str(row.get("filename", ""))),
                type=escape(str(row.get("source_type", ""))),
                version=row.get("version", 1),
                jurisdiction=escape(str(row.get("jurisdiction", ""))),
                owner=escape(str(row.get("owner_id", ""))),
                state=escape(str(row.get("state", ""))),
                indexed=escape(str(row.get("last_indexed") or "—")),
                scope=escape(str(row.get("scope", ""))),
            )
        )
    return section("Sources", "\n".join(lines), design=design)


def render_upload_wizard(step: UploadStep, *, design: Design | None = None, completed: int = 0) -> str:
    """The upload wizard: where the reviewer is, and what is still required."""
    design = design or Design()
    lines = []
    for candidate in STEPS:
        if candidate.index < step.index:
            mark = "✓"
        elif candidate is step:
            mark = "→"
        else:
            mark = "·"
        lines.append(f"{mark} {candidate.index + 1}. {candidate.value}")
    body = "\n".join(lines)
    if step is UploadStep.DESCRIBE:
        body += (
            "\n\n**Every field below is required.** Scope, owner, authority type, jurisdiction and "
            "effective date are not defaulted: a jurisdiction nobody chose is inherited by every "
            "answer that follows."
        )
    if step is UploadStep.PREVIEW:
        body += (
            "\n\nCheck the extracted text before indexing. A document whose text was parsed wrongly "
            "produces citations that point at the wrong words."
        )
    return section("Upload a source", body, design=design)


def render_states(design: Design | None = None) -> str:
    """The four states, explained where a reader meets them."""
    design = design or Design()
    explanation = {
        "ready": "indexed and searchable; may be cited",
        "pending": "uploaded but not approved; not searchable",
        "failed": "rejected or the job failed; a retry is safe",
        "retired": "superseded or withdrawn; no longer searchable, still citable by earlier runs",
    }
    lines = [f"- {state_chip(state, design)} — {text}" for state, text in explanation.items()]
    return section("What the states mean", "\n".join(lines), design=design)


@dataclass(frozen=True)
class DeleteConfirmation:
    """What a delete screen must show before it is allowed to be confirmed."""

    document_id: str
    filename: str
    role: str
    impact: str
    affected_reports: tuple[str, ...] = ()
    reversible: bool = False

    @property
    def allowed(self) -> bool:
        return self.role in WRITE_ROLES

    def render(self, *, design: Design | None = None) -> str:
        design = design or Design()
        if not self.allowed:
            return card(
                f"Deleting a source requires one of {', '.join(sorted(WRITE_ROLES))}. "
                f"Your role is {escape(self.role)}.",
                title="Not permitted",
                accent=(design or Design()).palette.danger,
                design=design or Design(),
            )
        lines = [
            f"**{escape(self.filename)}** (`{escape(self.document_id)}`)",
            "",
            f"- {escape(self.impact)}",
            f"- This cannot be undone: {'no' if not self.reversible else 'it is reversible'}.",
        ]
        if self.affected_reports:
            lines.append(
                "- These reviews cited it and will no longer be reproducible from the corpus: "
                + ", ".join(escape(report) for report in self.affected_reports)
            )
        else:
            lines.append("- No recorded review cites it.")
        lines += ["", "Type the document id to confirm."]
        return card("\n".join(lines), title="Delete a source", accent=design.palette.danger, design=design)


def render_source_preview(document: dict[str, Any], *, design: Design | None = None) -> str:
    """The authorised preview the evidence drawer opens. Metadata first, then the quotable text."""
    design = design or Design()
    fields = [
        f"- **Type:** {escape(str(document.get('source_type', '')))}",
        f"- **Version:** {document.get('version', 1)}",
        f"- **Jurisdiction:** {escape(str(document.get('jurisdiction', '')))}",
        f"- **Owner:** {escape(str(document.get('owner_id', '')))}",
        f"- **Effective from:** {escape(str(document.get('effective_from', '')))}",
        f"- **Scope:** {escape(str(document.get('scope', '')))}",
        f"- **State:** {escape(str(document.get('state', '')))}",
    ]
    body = "\n".join(fields)
    excerpt = str(document.get("quote", ""))
    if excerpt:
        body += "\n\n> " + escape(excerpt)
    return section(escape(str(document.get("filename", "Source"))), body, design=design)


def render_public_demo_block(*, design: Design | None = None) -> str:
    """The screen the public demo shows where an upload would be.

    No private upload in the public demo — as a rendered fact rather than a deployment note.
    """
    design = design or Design()
    return empty_state(
        "Uploads are disabled in the public demo",
        hint="This instance demonstrates the review flow on synthetic sources only. "
        "Private upload requires a workspace of your own.",
        design=design,
    )


def render_failed_job(row: dict[str, Any], *, design: Design | None = None) -> str:
    """A failed ingestion, with what to do about it. A dead end with no retry is a support ticket."""
    design = design or Design()
    return (
        card(
            escape(str(row.get("note", "") or "The reason was not recorded.")),
            title=f"{escape(str(row.get('filename', 'A source')))} failed to index",
            accent=design.palette.danger,
            design=design,
        )
        + "\n\n"
        + divider(design=design)
        + "\n\nRetrying is safe: a partially indexed document is replaced, not duplicated."
    )
