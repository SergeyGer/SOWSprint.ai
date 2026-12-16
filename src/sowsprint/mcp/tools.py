"""The three tools, implemented as plain functions with no protocol attached.

Why the protocol is not part of them
------------------------------------
A tool that can only be exercised through a JSON-RPC handshake is a tool that is hard to test and
impossible to use from a script. These are ordinary functions; the server wraps them. The test suite
calls them directly, which is why the behaviours below are checked without a protocol mock in sight.

The three design constraints, each of which is a property of these functions
---------------------------------------------------------------------------
**No provisioning.** `draft_sow` returns a *plan*. It never calls Jira or Notion, and no tool here can:
the only path to provisioning remains the human approval gate. A tool call is not a human approval.

**No credentials required.** Every tool is backed by the deterministic engine, so a client can try it
before configuring a key.

**Answers carry their evidence.** `get_evidence` exists so a calling agent can check the claim rather
than trust it, and `audit_contract` returns the passages it relied on.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

#: The jurisdictions the pipeline supports. A value outside this set is refused rather than coerced.
JURISDICTIONS = ("EU", "US", "BOTH")


class ToolError(Exception):
    """A tool refused its input, with a reason the calling agent can act on."""


class Verdict(str, Enum):
    SUPPORTED = "SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    NOT_FOUND = "NOT_FOUND"
    REQUIRES_REVIEW = "REQUIRES_REVIEW"


@dataclass(frozen=True)
class Passage:
    """One retrieved passage, with enough to cite it."""

    chunk_id: str
    citation: str
    text: str
    score: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "citation": self.citation,
            "text": self.text,
            "score": round(self.score, 3),
        }


@dataclass(frozen=True)
class Finding:
    claim: str
    verdict: str
    evidence: tuple[Passage, ...] = ()
    note: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "claim": self.claim,
            "verdict": self.verdict,
            "evidence": [passage.as_dict() for passage in self.evidence],
            "note": self.note,
        }


@dataclass
class ToolResult:
    """What every tool returns: the answer, its evidence, and what it could not check."""

    summary: str
    findings: list[Finding] = field(default_factory=list)
    evidence: list[Passage] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    plan: list[str] = field(default_factory=list)
    engine: str = "offline"

    def as_dict(self) -> dict[str, Any]:
        return {
            "summary": self.summary,
            "findings": [finding.as_dict() for finding in self.findings],
            "evidence": [passage.as_dict() for passage in self.evidence],
            "limitations": list(self.limitations),
            "plan": list(self.plan),
            "engine": self.engine,
            "provisioned": False,
        }


def _check_jurisdiction(jurisdiction: str) -> str:
    value = (jurisdiction or "").strip().upper()
    if value not in JURISDICTIONS:
        raise ToolError(
            f"jurisdiction {jurisdiction!r} is not supported; expected one of {', '.join(JURISDICTIONS)}"
        )
    return value


#: The bundled passages the deterministic engine searches. Imported lazily so the tool module stays
#: importable without the RAG stack, which matters for a host that only wants the schema.
def _corpus() -> list[Passage]:
    from ..corpus.synthetic import generate

    passages: list[Passage] = []
    for document in generate()[0]:
        for section in document.sections:
            passages.append(
                Passage(
                    chunk_id=f"{document.document_id}#{section.number}",
                    citation=f"{document.document_id} §{section.number}",
                    text=f"{section.heading}. {section.body}",
                )
            )
    return passages


def _tokens(text: str) -> set[str]:
    return {
        token
        for token in "".join(c if c.isalnum() or c.isspace() else " " for c in text.lower()).split()
        if len(token) > 2
    }


def _search(query: str, *, limit: int = 5, customer: str = "") -> list[Passage]:
    """A lexical search over the bundled synthetic corpus.

    Deliberately the same shape as the retriever the audit tool uses, so `get_evidence` returns what the
    audit would actually cite rather than a different, flattering answer.
    """
    wanted = _tokens(query)
    if not wanted:
        return []
    scored: list[tuple[float, Passage]] = []
    for passage in _corpus():
        # Authorised-corpus selection: a customer's audit sees only that customer's documents. The chunk id
        # begins with the customer id, the same convention the scoped retriever uses.
        if customer and not passage.chunk_id.startswith(customer):
            continue
        terms = _tokens(passage.text)
        overlap = len(wanted & terms)
        if overlap:
            scored.append((overlap / len(wanted), passage))
    scored.sort(key=lambda item: (-item[0], item[1].chunk_id))
    return [
        Passage(chunk_id=passage.chunk_id, citation=passage.citation, text=passage.text, score=score)
        for score, passage in scored[:limit]
    ]


def get_evidence(clause_text: str, *, jurisdiction: str = "EU", limit: int = 5) -> ToolResult:
    """The passages the engine would cite for a clause. The point is checkability, not confidence."""
    if not (clause_text or "").strip():
        raise ToolError("clause_text is empty; there is nothing to search for")
    _check_jurisdiction(jurisdiction)
    passages = _search(clause_text, limit=max(1, min(limit, 20)))
    return ToolResult(
        summary=(
            f"{len(passages)} passage(s) retrieved for the clause."
            if passages
            else "No passage matched the clause."
        ),
        evidence=passages,
        limitations=[
            "Retrieval is lexical over the bundled synthetic corpus.",
            "A passage being retrieved does not mean it supports the clause — check the text.",
        ],
    )


def audit_contract(document_text: str, *, jurisdiction: str = "EU", customer: str = "") -> ToolResult:
    """Check claims read out of a document against the corpus, with the evidence for each verdict."""
    if not (document_text or "").strip():
        raise ToolError("document_text is empty; there is nothing to audit")
    _check_jurisdiction(jurisdiction)
    if customer:
        from ..corpus.synthetic import CUSTOMERS

        authorised = {item.customer_id for item in CUSTOMERS}
        if customer not in authorised:
            raise ToolError(
                f"{customer!r} is not an authorised reference source; the audit may cite only approved documents"
            )

    from ..rag.claims import extract_claims
    from ..rag.verification import ClaimStatus, verify_claim

    claims = extract_claims(document_text, chunk_id="mcp-input")
    if not claims:
        return ToolResult(
            summary="No checkable claim could be extracted from the document.",
            limitations=[
                "The extension point is claim extraction: a document whose obligations are phrased "
                "unusually yields nothing, and nothing is not a clean bill of health.",
            ],
        )

    findings: list[Finding] = []
    all_evidence: list[Passage] = []

    class _Retriever:
        def retrieve(self, query: str, **kwargs: Any) -> Any:
            passages = _search(query, limit=5, customer=customer)

            class _Hit:
                def __init__(self, passage: Passage) -> None:
                    self.chunk_id = passage.chunk_id
                    self.text = passage.text
                    self.citation = passage.citation

            class _Result:
                def __init__(self, hits: list) -> None:
                    self.chunks = hits

            return _Result([_Hit(passage) for passage in passages])

    mapping = {
        ClaimStatus.SUPPORTED: Verdict.SUPPORTED,
        ClaimStatus.CONTRADICTED: Verdict.CONTRADICTED,
        ClaimStatus.MISSING_EVIDENCE: Verdict.NOT_FOUND,
        ClaimStatus.UNSUPPORTED: Verdict.REQUIRES_REVIEW,
        ClaimStatus.STALE: Verdict.REQUIRES_REVIEW,
    }
    for claim in claims:
        verdict = verify_claim(claim, _Retriever(), jurisdiction=jurisdiction, corpus_text=document_text)
        evidence = tuple(
            Passage(chunk_id=item.chunk_id, citation=item.citation, text=item.text, score=item.score)
            for item in verdict.evidence
        )
        all_evidence.extend(evidence)
        findings.append(
            Finding(
                claim=" ".join(part for part in (claim.actor, claim.action, claim.obj) if part).strip(),
                verdict=mapping.get(verdict.status, Verdict.REQUIRES_REVIEW).value,
                evidence=evidence,
                note=verdict.rationale,
            )
        )

    tally: dict[str, int] = {}
    for finding in findings:
        tally[finding.verdict] = tally.get(finding.verdict, 0) + 1
    summary = f"{len(findings)} claim(s) checked: " + ", ".join(
        f"{count} {name.lower()}" for name, count in sorted(tally.items())
    )
    return ToolResult(
        summary=summary,
        findings=findings,
        evidence=all_evidence[:20],
        limitations=[
            "Verdicts come from the deterministic verifier, whose macro-F1 is measured at 0.23 on the "
            + "240-case golden benchmark; treat them as leads, not conclusions.",
            "The corpus is the bundled synthetic set, not your customer's own policies.",
            "Nothing here is legal advice, and no person reviewed these verdicts.",
        ],
    )


def draft_sow(brief: str, *, jurisdiction: str = "EU") -> ToolResult:
    """Draft a plan for a statement of work. **Returns a plan — never provisions anything.**

    A tool call is not a human approval. The approval gate is the product's main virtue, and exposing
    the pipeline to an agent host must not remove it: this tool therefore stops at the plan, and the
    only way to provision remains a person accepting it in the application.
    """
    if not (brief or "").strip():
        raise ToolError("brief is empty; there is nothing to scope")
    jurisdiction = _check_jurisdiction(jurisdiction)

    words = len(brief.split())
    gaps: list[str] = []
    if words < 25:
        gaps.append("the brief is short — deliverables, dates and acceptance criteria are likely unstated")
    for marker, gap in (
        ("payment", "payment terms"),
        ("termination", "termination and notice"),
        ("data", "data protection and retention"),
        ("sla", "service levels"),
    ):
        if marker not in brief.lower():
            gaps.append(f"the brief does not mention {gap}")

    plan = [
        "Triage the brief and classify the engagement",
        "Ask the clarification questions listed under limitations",
        "Draft the statement of work with numbered clauses",
        "Check each clause against the compliance corpus",
        "Plan the delivery backlog",
        "Stop at the approval gate — provisioning requires a person to accept the result",
    ]
    return ToolResult(
        summary=(
            f"A scoping plan for a {jurisdiction} engagement ({words} word brief). "
            "Nothing has been drafted or provisioned; this is the plan the pipeline would follow."
        ),
        plan=plan,
        limitations=gaps or ["The brief covers the expected ground; the pipeline would still ask to confirm."],
        engine="offline",
    )
