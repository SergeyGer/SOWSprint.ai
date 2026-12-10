"""Superseding document versions, with the dates that decide which rule applies.

Why a version needs an effective date and not just a number
-----------------------------------------------------------
"Version 2 says 24 months" is not a fact about a contract; it is a fact about a document. What a
reader needs is **which rule applied on the date in question** — and a later approved revision applies
only from its effective date, not retroactively.

A corpus that stores versions as an ordered list without dates can answer "what does the policy say
now" and cannot answer "what did it say then", which is the question an audit asks.
"""

from __future__ import annotations

from dataclasses import dataclass

from .synthetic import (
    CUSTOMERS,
    GeneratedDocument,
    Section,
    _render,
)


@dataclass(frozen=True)
class VersionChange:
    """One supersession: which section changed, from what, to what, and when."""

    document_id: str
    section: str
    previous: str
    current: str
    effective_date: str
    approval: str = "approved"

    def as_dict(self) -> dict:
        return {
            "document_id": self.document_id,
            "section": self.section,
            "previous": self.previous,
            "current": self.current,
            "effective_date": self.effective_date,
            "approval": self.approval,
        }


#: A revision that changes the retention period for every customer. The change is the point: a claim
#: about 12 months is true before 2026-07-01 and false after it, and both statements are correct about
#: their own date.
_SUPERSESSION_EFFECTIVE = "2026-07-01"


def superseding_versions() -> tuple[list[GeneratedDocument], list[VersionChange]]:
    """Version 2 of the records retention policy, with the change recorded per section."""
    documents: list[GeneratedDocument] = []
    changes: list[VersionChange] = []

    for customer in CUSTOMERS:
        previous_months = customer.retention_months
        current_months = previous_months * 2
        sections = (
            Section("4.1", "Scope", "This policy covers customer records held in production, backup and archive systems."),
            Section(
                "4.2",
                "General rule",
                f"Customer records must be deleted within {current_months} months after contract "
                f"termination. This supersedes the {previous_months}-month period in version 1.",
            ),
            Section(
                "4.3",
                "Legal hold exception",
                "If a documented legal hold applies, deletion is suspended until the hold is released. "
                "The hold takes precedence over 4.2.",
            ),
            Section(
                "4.4",
                "Supersession",
                "A later approved revision of this policy applies only from its effective date. Records "
                "deleted under an earlier revision are not restored.",
            ),
            Section(
                "4.5",
                "Transitional arrangements",
                f"Records that became deletable under version 1 remain deletable until "
                f"{_SUPERSESSION_EFFECTIVE}; after that date the period in 4.2 applies.",
            ),
        )
        document = _render(
            document_id=f"{customer.customer_id}-records-retention",
            customer=customer,
            title=f"Records Retention Policy — {customer.display_name}",
            kind="records-retention",
            sections=sections,
            version=2,
            status="approved",
            effective_date=_SUPERSESSION_EFFECTIVE,
        )
        documents.append(document)
        changes.append(
            VersionChange(
                document_id=document.document_id,
                section="4.2",
                previous=f"{previous_months} months",
                current=f"{current_months} months",
                effective_date=_SUPERSESSION_EFFECTIVE,
            )
        )

    return documents, changes


def applicable_version(
    versions: list[GeneratedDocument], *, on_date: str
) -> GeneratedDocument | None:
    """The version in force on a date.

    Ordered by effective date, not by version number: a version approved later but effective earlier
    governs earlier dates. Version numbers are labels; dates are the rule.
    """
    in_force = [version for version in versions if version.effective_date <= on_date]
    if not in_force:
        return None
    return max(in_force, key=lambda version: version.effective_date)
