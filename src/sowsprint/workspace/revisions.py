"""Canonical revision numbering for the Workspace (Phase 5.15C).

There are two numbers for every Scenario B revision, and earlier phases showed both without consistently
saying which was which:

* the **user-facing revision** is the 1-based ``revisions.number`` row. It is what the PDF, the Workspace,
  the approval ledger and the decision record show as ``Revision N``;
* the **internal document index** is the 0-based ``document["revision"]`` field inside the saved SOW
  document. It is an implementation detail and is never the number shown to a reviewer.

``Revision 4`` therefore means the 1-based row number 4, which corresponds to internal index 3. Every
surface (PDF export, UI, approval record) obtains its label from :func:`revision_label`; approval decisions
store the row number. A mismatch between the row number and the document index blocks approval instead of
displaying two different revision numbers.
"""

from __future__ import annotations

from typing import Any


def user_facing_revision(revision_row_number: int) -> int:
    """Return the canonical, 1-based user-facing revision number."""
    number = int(revision_row_number)
    if number < 1:
        raise ValueError("a revision row number is 1-based and must be at least 1")
    return number


def internal_document_index(user_facing: int) -> int:
    """Return the 0-based internal ``SOWDocument.revision`` index for a user-facing revision."""
    return user_facing_revision(user_facing) - 1


def user_facing_from_document_index(document_index: int) -> int:
    """Convert the 0-based internal document index to the user-facing, 1-based revision."""
    index = int(document_index)
    if index < 0:
        raise ValueError("the internal document revision index must not be negative")
    return index + 1


def revision_label(user_facing: int) -> str:
    """The one label used by the PDF, the UI and the approval record."""
    return f"Revision {user_facing_revision(user_facing)}"


def describe_mapping(user_facing: int) -> str:
    """A transparent caption for the screen, e.g. ``Revision 4 · internal document index 3``."""
    number = user_facing_revision(user_facing)
    return f"{revision_label(number)} · internal document index {internal_document_index(number)} (0-based)"


def validate_revision_mapping(document: dict[str, Any] | None, *, revision_row_number: int) -> tuple[bool, str]:
    """Check that the saved document carries the expected 0-based internal index.

    Returns ``(ok, detail)``. A missing or non-numeric field is a mismatch: refusing it is safer than
    guessing which number the reviewer is being asked to approve.
    """
    expected = internal_document_index(revision_row_number)
    raw = None if not isinstance(document, dict) else document.get("revision")
    try:
        actual = int(raw)
    except (TypeError, ValueError):
        return False, (
            f"{revision_label(revision_row_number)} has no usable internal document index "
            f"(expected {expected}); the document numbering cannot be verified"
        )
    if actual != expected:
        return False, (
            f"document internal index {actual} does not match {revision_label(revision_row_number)} "
            f"(expected 0-based index {expected})"
        )
    return True, (
        f"{revision_label(revision_row_number)} matches internal document index {expected} (0-based)"
    )
