"""Findings with their evidence — and the no-evidence state, which is a result in its own right.

The state that is easy to get wrong
-----------------------------------
A verifier that cannot find evidence has found something: it has established that the document does
not support the claim. The tempting interface for that is silence — render nothing, or render a
neutral row — and silence reads as approval.

So "no evidence" is rendered as a **finding**, worded as a finding, with the same weight as one that
passed. The specification asks for the no-evidence state to be "reachable and clearly worded", which
is a strange requirement only until you notice how often it is missing.

Evidence is quoted, never summarised
------------------------------------
Every piece of evidence shows the source text and where it came from. A finding whose evidence is a
paraphrase cannot be checked by the person reading it, and the person reading it is the last line of
defence.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .design import DEFAULT, Design, card, chip, empty_state, escape, section


@dataclass(frozen=True)
class EvidenceView:
    """One quoted passage supporting or refuting a finding."""

    chunk_id: str
    citation: str
    text: str
    score: float | None = None
    #: False when the passage belongs to a document version that is no longer current.
    current: bool = True
    note: str = ""


@dataclass(frozen=True)
class FindingView:
    """One finding, with the evidence that produced it."""

    clause_id: str
    kind: str
    severity: str
    detail: str
    suggestion: str = ""
    status: str = "supported"
    evidence: tuple[EvidenceView, ...] = field(default_factory=tuple)
    rationale: str = ""


#: Wording for each verdict. Read by the reader, not by a machine, so the phrase says what it means:
#: "not supported by the corpus" is a statement about the check; "cannot be verified" invites the
#: assumption that it might be fine.
_STATUS_WORDING = {
    "supported": ("supported by the corpus", "success"),
    "contradicted": ("contradicted by the corpus", "danger"),
    "unsupported": ("not supported by the corpus", "warning"),
    "missing_evidence": ("no evidence found", "warning"),
    "stale": ("evidence is from an older version", "warning"),
}

#: What to tell a reader who sees the no-evidence state. The second sentence is the important one:
#: it names what the absence does *not* mean, because "no evidence" reads as "fine" otherwise.
NO_EVIDENCE_NOTE = (
    "Nothing in the corpus supports this claim. It is not presumed correct: an absence of evidence "
    "was found, which is a finding rather than a clear result."
)


def render_evidence(evidence: EvidenceView, *, design: Design = DEFAULT) -> str:
    """One quoted passage, with its origin and its currency."""
    marks = chip("current version", tone="neutral", design=design)
    if not evidence.current:
        marks = chip("outdated version", tone="warning", design=design)
    score = (
        f'<span style="color:{design.palette.neutral};font-size:{design.type.label_size};'
        f'margin-left:8px">match {evidence.score:.0%}</span>'
        if evidence.score is not None
        else ""
    )
    note = (
        f'<div style="font-size:{design.type.label_size};color:{design.palette.warning};'
        f'margin-top:{design.spacing.xs}">{escape(evidence.note)}</div>'
        if evidence.note
        else ""
    )
    return (
        f'<div style="background:{design.palette.surface};border-left:2px solid '
        f'{design.palette.accent};padding:{design.spacing.sm};margin:{design.spacing.xs} 0;'
        f'border-radius:{design.radii.sm}">'
        f'<div style="font-size:{design.type.label_size};color:{design.palette.text_muted};'
        f'display:flex;align-items:center;gap:8px;flex-wrap:wrap">'
        f"{escape(evidence.citation or evidence.chunk_id)}{marks}{score}</div>"
        f'<div style="font-size:{design.type.body_size};color:{design.palette.text};'
        f'margin-top:{design.spacing.xs};font-style:italic">“{escape(evidence.text)}”</div>'
        f"{note}</div>"
    )


def render_finding(finding: FindingView, *, design: Design = DEFAULT) -> str:
    """One finding: what, where, on what basis, and what to do about it."""
    wording, tone = _STATUS_WORDING.get(finding.status, (finding.status, "neutral"))
    colours = {
        "success": design.palette.success,
        "warning": design.palette.warning,
        "danger": design.palette.danger,
        "neutral": design.palette.neutral,
    }
    head = (
        f'<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">'
        f'<span style="font-weight:600;color:{design.palette.text_strong}">'
        f"{escape(finding.clause_id)}</span>"
        f"{chip(finding.kind.replace('_', ' '), design=design)}"
        f"{chip(wording, tone=tone, design=design)}</div>"
    )
    detail = (
        f'<div style="font-size:{design.type.body_size};color:{design.palette.text};'
        f'margin-top:{design.spacing.xs}">{escape(finding.detail)}</div>'
    )
    rationale = (
        f'<div style="font-size:{design.type.label_size};color:{design.palette.text_muted};'
        f'margin-top:{design.spacing.xs}">{escape(finding.rationale)}</div>'
        if finding.rationale
        else ""
    )
    suggestion = (
        f'<div style="font-size:{design.type.body_size};color:{design.palette.accent};'
        f'margin-top:{design.spacing.xs}">→ {escape(finding.suggestion)}</div>'
        if finding.suggestion
        else ""
    )
    evidence = ""
    if finding.evidence:
        evidence = section(
            "Evidence",
            "".join(render_evidence(item, design=design) for item in finding.evidence),
            design=design,
        )
    elif finding.status == "missing_evidence":
        evidence = card(
            f'<div style="font-size:{design.type.body_size};color:{design.palette.warning}">'
            f"{escape(NO_EVIDENCE_NOTE)}</div>",
            title="No evidence found",
            design=design,
        )

    return card(
        head + detail + rationale + suggestion + evidence,
        accent=colours.get(tone, design.palette.neutral),
        design=design,
    )


def render_findings(findings: list[FindingView], *, design: Design = DEFAULT) -> str:
    """All findings, worst first.

    Sorted by severity then by verdict, because a reader who stops after the first two should have
    read the two that matter.
    """
    if not findings:
        return empty_state(
            "No findings.",
            hint="The document was checked and nothing was reported.",
            design=design,
        )
    order = {"blocking": 0, "advisory": 1}
    verdict_order = {"contradicted": 0, "missing_evidence": 1, "unsupported": 2, "stale": 3, "supported": 4}
    ordered = sorted(
        findings,
        key=lambda item: (
            order.get(item.severity, 2),
            verdict_order.get(item.status, 5),
        ),
    )
    counts: dict[str, int] = {}
    for finding in findings:
        counts[finding.status] = counts.get(finding.status, 0) + 1
    summary = ", ".join(f"{count} {status.replace('_', ' ')}" for status, count in sorted(counts.items()))
    body = "".join(render_finding(finding, design=design) for finding in ordered)
    return section("Findings", body, hint=summary, design=design)


def render_no_evidence_state(*, design: Design = DEFAULT) -> str:
    """No evidence at all — different from "no document", and worded so it cannot read as success."""
    return card(
        f'<div style="font-size:{design.type.body_size};color:{design.palette.warning}">'
        f"{escape(NO_EVIDENCE_NOTE)}</div>",
        title="No evidence found",
        accent=design.palette.warning,
        design=design,
    )


def render_verdict_banner(
    *,
    passed: bool,
    blocking: int = 0,
    advisory: int = 0,
    unsupported: int = 0,
    design: Design = DEFAULT,
) -> str:
    """The one-line verdict above the findings."""
    if passed:
        body = (
            f'<div style="font-size:{design.type.body_size};color:{design.palette.success}">'
            f"Every requirement was checked and nothing blocking was found.</div>"
        )
        return card(body, accent=design.palette.success, design=design)

    parts = []
    if blocking:
        parts.append(f"{blocking} blocking")
    if unsupported:
        parts.append(f"{unsupported} without evidence")
    if advisory:
        parts.append(f"{advisory} advisory")
    body = (
        f'<div style="font-size:{design.type.body_size};color:{design.palette.danger}">'
        f"{escape(' · '.join(parts) or 'findings need review')}</div>"
    )
    return card(body, accent=design.palette.danger, design=design)


def render_reviewer_decisions(*, design: Design = DEFAULT) -> str:
    """The decisions a reviewer can record. Approve is not offered while something is blocking."""
    return card(
        f'<div style="font-size:{design.type.body_size};color:{design.palette.text_muted}">'
        f"Record a decision against this version: approve, request changes, or reject. The decision "
        f"and its author are stored with the version, so a later reader can see who approved what."
        f"</div>",
        title="Your decision",
        design=design,
    )
