"""The public demo: two sample cases, no keys, and figures that come from the checked-in sample.

Why the demo is a sample rather than a live system
--------------------------------------------------
A visitor arriving with a clean browser profile has no credentials, and an interface that silently
degrades to an offline engine while its labels still say "GPT" is a lie the visitor cannot check.

So the demo declares what it is: **synthetic sources, deterministic engine, zero keys**. What it shows
is computed from the checked-in sample at render time, which is what makes the acceptance criterion —
*every figure it displays is reproducible from the checked-in sample* — a testable property rather than
a claim.

The two cases
-------------
**Draft** shows the pipeline producing a statement of work.

**Audit** shows evidence being checked, and it is deliberately not a success story: it contains
confirmed, contradicted and **missing** evidence, because a demo that only shows findings being
confirmed teaches the visitor nothing about what the tool is for.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from enum import Enum
from typing import Any

from .design import Design, card, chip, divider, escape, section


class DemoCase(str, Enum):
    """The two things a visitor can do."""

    DRAFT = "draft"
    AUDIT = "audit"


@dataclass(frozen=True)
class EvidenceItem:
    """One piece of evidence in the audit case, with its verdict."""

    claim: str
    status: str
    document: str
    section: str
    excerpt: str
    note: str = ""


@dataclass(frozen=True)
class SampleCase:
    """A case the demo can run without credentials."""

    case: DemoCase
    title: str
    summary: str
    jurisdiction: str
    evidence: tuple[EvidenceItem, ...] = ()
    deliverables: tuple[str, ...] = ()

    @property
    def digest(self) -> str:
        """A digest over the sample, so a displayed figure can be tied to what produced it."""
        material = "|".join(f"{item.claim}:{item.status}" for item in self.evidence) + "|" + "|".join(self.deliverables)
        return hashlib.sha256(material.encode("utf-8")).hexdigest()[:16]


#: The draft case: what the pipeline produces. No evidence claims, because nothing is being audited.
DRAFT_CASE = SampleCase(
    case=DemoCase.DRAFT,
    title="Draft a statement of work",
    summary=(
        "A financial-services customer needs a payments integration scoped. The pipeline triages the "
        "request, asks what is missing, drafts the statement of work under EU jurisdiction, and plans "
        "the delivery backlog."
    ),
    jurisdiction="EU",
    deliverables=(
        "Statement of work with numbered clauses",
        "Technical blueprint",
        "Delivery backlog",
    ),
)

#: The audit case: all three verdicts, because a demo that only confirms findings teaches nothing.
AUDIT_CASE = SampleCase(
    case=DemoCase.AUDIT,
    title="Audit a supplier contract",
    summary=(
        "A contract is checked against the customer's own retention policy. Three claims are examined: "
        "one the policy confirms, one it contradicts, and one the policy simply does not address."
    ),
    jurisdiction="EU",
    evidence=(
        EvidenceItem(
            claim="Records are deleted within 12 months after termination.",
            status="supported",
            document="DEMO-FIN-records-retention.md",
            section="4.2",
            excerpt="Customer records must be deleted within 12 months after contract termination.",
            note="the policy states this directly",
        ),
        EvidenceItem(
            claim="Records are deleted within 24 months after termination.",
            status="contradicted",
            document="DEMO-FIN-records-retention.md",
            section="4.2",
            excerpt="Customer records must be deleted within 12 months after contract termination.",
            note="the contract says 24 months; the policy in force says 12",
        ),
        EvidenceItem(
            claim="The Supplier holds ISO 27001 certification.",
            status="missing_evidence",
            document="",
            section="",
            excerpt="",
            note="no document in the selected snapshot addresses certification — absence, not a failure to find",
        ),
    ),
    deliverables=("Review export with evidence and limitations",),
)

CASES: tuple[SampleCase, ...] = (DRAFT_CASE, AUDIT_CASE)

#: Every figure the demo can display. Computed from the sample rather than written down, so a figure
#: that drifts from the sample fails a test rather than misleading a visitor.
def figures() -> dict[str, Any]:
    supported = sum(1 for item in AUDIT_CASE.evidence if item.status == "supported")
    contradicted = sum(1 for item in AUDIT_CASE.evidence if item.status == "contradicted")
    missing = sum(1 for item in AUDIT_CASE.evidence if item.status == "missing_evidence")
    return {
        "cases": len(CASES),
        "audit_claims": len(AUDIT_CASE.evidence),
        "supported": supported,
        "contradicted": contradicted,
        "missing_evidence": missing,
        "draft_deliverables": len(DRAFT_CASE.deliverables),
        "sample_digest": hashlib.sha256(
            (DRAFT_CASE.digest + AUDIT_CASE.digest).encode("utf-8")
        ).hexdigest()[:16],
    }


def render_demo_notice(*, design: Design | None = None) -> str:
    """The banner a visitor sees first: what this demo is, and what it is not."""
    design = design or Design()
    facts = figures()
    body = "\n".join(
        [
            "This is a **sample**, not a live system.",
            "",
            "- Synthetic sources only — no customer data, no private corpus.",
            "- Deterministic engine — **no cloud model is called**, and no API key is needed.",
            f"- {facts['cases']} cases: draft and audit.",
            f"- Every figure on these screens is computed from the checked-in sample "
            f"(digest `{facts['sample_digest']}`).",
            "",
            "Uploads are disabled here. Private upload requires a workspace of your own.",
        ]
    )
    return card(body, title="Public demo", subtitle="zero keys · synthetic sources · deterministic engine", design=design)


def render_case_choice(*, design: Design | None = None) -> str:
    """The two cases, with what each one demonstrates."""
    design = design or Design()
    lines = []
    for sample in CASES:
        lines.append(f"**{sample.title}**")
        lines.append("")
        lines.append(sample.summary)
        lines.append("")
    return section("Choose a case", "\n".join(lines), design=design)


def render_audit_case(*, design: Design | None = None, show_technical: bool = False) -> str:
    """The audit result: three verdicts, each with its evidence and its limitation."""
    design = design or Design()
    lines = ["A contract checked against the customer's retention policy.", ""]
    for item in AUDIT_CASE.evidence:
        lines.append(f"**{escape(item.claim)}**")
        lines.append("")
        lines.append(f"- Verdict: `{item.status}`")
        if item.document:
            lines.append(f"- Source: {escape(item.document)} §{escape(item.section)}")
            lines.append(f"- Quote: “{escape(item.excerpt)}”")
        else:
            lines.append("- Source: none — the claim is absent from the snapshot")
        lines.append(f"- Why: {escape(item.note)}")
        lines.append("")
    rendered = section("Audit result", "\n".join(lines), design=design)
    if show_technical:
        rendered += "\n" + render_technical_details(design=design)
    return rendered


def render_technical_details(*, design: Design | None = None) -> str:
    """Retrieval diagnostics, collapsed. A visitor who wants them can open them; everyone else is not
    given a wall of numbers where they expected an answer."""
    design = design or Design()
    facts = figures()
    body = "\n".join(
        [
            "Collapsed by default: these are diagnostics, not conclusions.",
            "",
            f"- Claims examined: {facts['audit_claims']}",
            f"- Supported: {facts['supported']} · contradicted: {facts['contradicted']} · "
            f"missing evidence: {facts['missing_evidence']}",
            "- Retriever: lexical, over the checked-in sample",
            f"- Sample digest: `{facts['sample_digest']}`",
        ]
    )
    return section("Technical details", body, design=design)


def render_draft_case(*, design: Design | None = None) -> str:
    design = design or Design()
    body = "\n".join(
        [DRAFT_CASE.summary, ""]
        + [f"- {escape(item)}" for item in DRAFT_CASE.deliverables]
        + ["", "The drafted clauses are illustrative; the demo does not call a model, so the text is fixed."]
    )
    return section("Draft result", body, design=design)


def render_coverage(*, design: Design | None = None) -> str:
    """Accurate coverage: what the audit covered, and what it did not."""
    design = design or Design()
    facts = figures()
    body = "\n".join(
        [
            f"{facts['audit_claims']} claim(s) examined against the selected snapshot.",
            "",
            "- Coverage is **of the selected snapshot**, not of the world.",
            "- A claim marked `missing_evidence` means nothing in the snapshot supplies it — it does not "
            + "mean the claim is false.",
            "- No person reviewed this output; the demo shows what the deterministic rules conclude.",
        ]
    )
    return section("Coverage", body, design=design)


def render_clean_session(*, design: Design | None = None) -> str:
    """What a visitor sees when nothing is configured — which is the normal case."""
    design = design or Design()
    return (
        render_demo_notice(design=design)
        + "\n\n"
        + render_case_choice(design=design)
        + "\n\n"
        + divider(design=design)
        + "\n\n"
        + chip("No credentials required", tone="success", design=design)
    )
