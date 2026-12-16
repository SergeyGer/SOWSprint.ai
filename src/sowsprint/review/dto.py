"""The shared audit / review DTO every view consumes (UX-FIX-02).

One contract between the audit service and any interface: the app shell, the Streamlit page and the film
fixtures all read the same object. It exists because the audit page previously printed raw tool output --
`summary`, JSON-dumped passages, a JSON download -- and no screen could reason about *which* passage supports
*which* finding, where the source came from, or whether the result is stale or an operational failure.

The DTO separates four dimensions that were one field before:

* **verdict** (machine result, public label),
* **severity** (how much it matters -- separate from the verdict),
* **source role** (what the text is: the customer's own document or an authorised policy/corpus passage),
* **operational state** (ok / unavailable / invalid) -- a failed run is never a finding.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

#: Internal verdict -> public label. Same mapping as Reviewer Assistance Mode; kept here so the DTO has no
#: dependency on the verifier internals.
_PUBLIC = {
    "SUPPORTED": "supported",
    "CONTRADICTED": "contradicted",
    "CONFLICTING_EVIDENCE": "conflicting_evidence",
    "NOT_FOUND": "manual_review",
    "REQUIRES_REVIEW": "manual_review",
    "NOT_APPLICABLE": "not_applicable",
    "MISSING_EVIDENCE": "manual_review",
    "UNSUPPORTED": "manual_review",
    "STALE": "manual_review",
}

#: What the reviewer is expected to do. Manual review is never approval.
_ACTIONS = {
    "supported": "accept",
    "contradicted": "reject or renegotiate",
    "conflicting_evidence": "resolve the source conflict",
    "manual_review": "review manually",
    "not_applicable": "exclude from scope",
}

SEVERITY_FOR_ACTION = {"contradicted": "high", "conflicting_evidence": "high", "manual_review": "medium",
                       "supported": "info", "not_applicable": "info"}


@dataclass(frozen=True)
class SourcePassage:
    """One cited passage, with its role and where it lives."""

    role: str            # "document" | "corpus"
    chunk_id: str
    citation: str
    text: str


@dataclass(frozen=True)
class ReviewFinding:
    finding_id: str
    claim: str
    internal_status: str
    public_verdict: str
    severity: str
    action: str
    note: str = ""
    evidence: tuple[SourcePassage, ...] = ()
    #: True when the finding can no longer be relied on because the draft changed after the audit.
    stale: bool = False


@dataclass
class ReviewView:
    """The whole review workspace state for one case, derived, never re-derived per screen."""

    review_id: str
    title: str
    customer_scope: str
    jurisdiction: str
    generated_at: str
    engine: str
    findings: list[ReviewFinding] = field(default_factory=list)
    unlinked_evidence: list[SourcePassage] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    #: "ok" | "unavailable" | "invalid" -- anything other than ok is an operational error, not a finding.
    operational_state: str = "ok"
    operational_detail: str = ""
    approval_granted: bool = False   # always false: this preview never auto-approves
    provisioned: bool = False

    @property
    def public_verdicts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for finding in self.findings:
            counts[finding.public_verdict] = counts.get(finding.public_verdict, 0) + 1
        return counts

    @property
    def usable(self) -> bool:
        return self.operational_state == "ok"


def _passage(item: dict, *, role: str) -> SourcePassage:
    return SourcePassage(
        role=role,
        chunk_id=str(item.get("chunk_id", "")),
        citation=str(item.get("citation", "")),
        text=str(item.get("text", "")),
    )


def _review_id(customer_scope: str, title: str) -> str:
    return f"{customer_scope}:{title}" if customer_scope else title


def build_review_view(result: dict, *, document_name: str, customer_scope: str = "",
                      jurisdiction: str = "") -> ReviewView:
    """Build the view from an `audit_contract` result dict.

    A failed or empty result becomes an **operational error** view with no findings -- a missing run must never
    read as 'no issues found'.
    """
    title = document_name or "Contract review"
    review_id = _review_id(customer_scope, title)
    now = datetime.now(UTC).isoformat(timespec="seconds")

    if not isinstance(result, dict) or not result:
        return ReviewView(review_id=review_id, title=title, customer_scope=customer_scope,
                          jurisdiction=jurisdiction, generated_at=now, engine="",
                          operational_state="unavailable",
                          operational_detail="the audit returned no result; nothing was checked")

    engine = str(result.get("engine", ""))
    rows = result.get("findings") or []
    findings: list[ReviewFinding] = []
    linked: set[str] = set()
    for index, row in enumerate(rows, start=1):
        internal = str(row.get("verdict", "")).upper()
        public = _PUBLIC.get(internal, "manual_review")
        passages = tuple(_passage(item, role="corpus") for item in (row.get("evidence") or []))
        linked.update(p.chunk_id for p in passages)
        findings.append(
            ReviewFinding(
                finding_id=f"F-{index}",
                claim=str(row.get("claim", "")),
                internal_status=internal,
                public_verdict=public,
                severity=SEVERITY_FOR_ACTION.get(public, "medium"),
                action=_ACTIONS.get(public, "review manually"),
                note=str(row.get("note", "")),
                evidence=passages,
            )
        )

    unlinked = [_passage(item, role="corpus") for item in (result.get("evidence") or [])
                if str(item.get("chunk_id", "")) not in linked]

    return ReviewView(
        review_id=review_id,
        title=title,
        customer_scope=customer_scope,
        jurisdiction=jurisdiction,
        generated_at=now,
        engine=engine,
        findings=findings,
        unlinked_evidence=unlinked,
        limitations=[str(x) for x in (result.get("limitations") or [])],
        operational_state="ok",
        provisioned=bool(result.get("provisioned", False)),
    )
