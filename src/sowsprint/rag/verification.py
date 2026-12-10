"""Check every claim against evidence, and say so when there is none.

The rule this module is built around
------------------------------------
**No claim is ever "supported" by default.** The failure mode of a verification system is not that it
says nothing — it is that it says "supported" because nothing contradicted the claim. A missing
liability cap then passes because nobody looked.

So every claim receives an explicit status, and the status set has no comfortable default:

| Status | Meaning |
| :-- | :-- |
| `supported` | evidence was found and it backs the claim |
| `contradicted` | evidence was found and it says something different |
| `unsupported` | evidence was found but it does not address the claim |
| `missing_evidence` | nothing was retrieved — the claim is **not** presumed true |
| `stale` | the only evidence is for a document version that is no longer current |

Coverage
--------
Three figures, because they fail differently:

* **claim coverage** — how many claims reached a verdict at all;
* **key coverage** — how many *mandatory* claims are supported. A contract can have 90% of its
  claims covered and still be missing the one that matters;
* **role coverage** — separately for obligations, conditions and exceptions. Exceptions are the
  ones that get lost: they are shorter, they sit in subordinate clauses, and a search for the
  obligation finds the obligation, not the thing that limits it.

Determinism
-----------
No model. Support is measured by term overlap and numeric agreement between the claim and the
retrieved text; contradiction is a conflicting number for the same actor and action. That is a
crude reading of "does this support that", and it is honest about being crude: a claim it cannot
judge comes back `unsupported`, never `supported`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Protocol

from .claims import Claim, EvidenceClass, Modality

#: Words that carry no discriminating power when comparing a claim to evidence.
_STOPWORDS = frozenset(
    ["a", "an", "the", "and", "or", "but", "if", "then", "than", "that", "this", "these", "those", "of", "to", "in", "on", "at", "for", "from", "with", "without", "by", "as", "is", "are", "was", "were", "be", "been", "being", "shall", "must", "may", "should", "will", "would", "can", "could", "not", "no", "nor", "only", "such", "each", "any", "all", "its", "their", "his", "her", "it", "they", "them", "we", "our", "you", "your", "party", "parties", "client", "supplier", "provider", "customer", "agreement", "contract", "clause", "section", "provided", "subject"]
)

_TOKEN = re.compile(r"[a-z0-9]+(?:[.\-][a-z0-9]+)*")

#: Numbers with a unit, used to detect a contradiction between two statements about the same thing.
_MEASURE = re.compile(
    r"(\d[\d,]*(?:\.\d+)?)\s*(business\s+days?|days?|weeks?|months?|years?|hours?|%|eur|usd|gbp)",
    re.I,
)

#: Threshold on term overlap for evidence to count as support. Calibrated so that a paraphrase with
#: the same actors and object passes, and a clause about a different obligation does not.
SUPPORT_THRESHOLD = 0.55


class ClaimStatus(str, Enum):
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    UNSUPPORTED = "unsupported"
    MISSING_EVIDENCE = "missing_evidence"
    STALE = "stale"


@dataclass(frozen=True)
class Evidence:
    """One piece of evidence offered for a claim."""

    chunk_id: str
    text: str
    citation: str
    score: float
    #: False when the evidence was resolved against a document version that is no longer current.
    usable: bool = True
    note: str = ""


@dataclass
class ClaimVerdict:
    """What was decided about one claim, and on what basis."""

    claim: Claim
    status: ClaimStatus
    evidence: list[Evidence] = field(default_factory=list)
    rationale: str = ""

    @property
    def supported(self) -> bool:
        return self.status is ClaimStatus.SUPPORTED

    @property
    def decisive(self) -> bool:
        """Whether this claim reached a verdict that can be reported as a result."""
        return self.status in {ClaimStatus.SUPPORTED, ClaimStatus.CONTRADICTED}


@dataclass
class VerificationThresholds:
    """What counts as a passing verification.

    The defaults are deliberately not 1.0: a contract is not expected to state every claim, only to
    support the ones that bind. They are recorded in the report so a reader knows what "passed"
    meant rather than having to infer it.
    """

    claim_coverage: float = 0.80
    key_coverage: float = 0.90
    role_coverage: float = 0.70


@dataclass
class VerificationReport:
    """The outcome of verifying a document's claims."""

    verdicts: list[ClaimVerdict]
    thresholds: VerificationThresholds = field(default_factory=VerificationThresholds)

    # ---------------------------------------------------------------- coverage
    @property
    def claim_coverage(self) -> float:
        """Share of claims that reached a definitive verdict."""
        if not self.verdicts:
            return 0.0
        return sum(1 for v in self.verdicts if v.decisive) / len(self.verdicts)

    @property
    def key_coverage(self) -> float:
        """Share of mandatory claims that are supported.

        Separate from claim coverage because a document can have most of its claims covered and
        still be missing the one that binds it.
        """
        keys = [v for v in self.verdicts if v.claim.modality is Modality.MANDATORY]
        if not keys:
            return 1.0
        return sum(1 for v in keys if v.supported) / len(keys)

    def role_coverage(self) -> dict[str, float]:
        """Coverage per discourse role. Exceptions are the ones that go missing."""
        by_role: dict[str, list[ClaimVerdict]] = {}
        for verdict in self.verdicts:
            for role in verdict.claim.roles or ("unclassified",):
                by_role.setdefault(role, []).append(verdict)
        return {
            role: sum(1 for v in verdicts if v.decisive) / len(verdicts)
            for role, verdicts in by_role.items()
        }

    # ---------------------------------------------------------------- verdict
    @property
    def failures(self) -> list[str]:
        problems: list[str] = []
        if self.claim_coverage < self.thresholds.claim_coverage:
            problems.append(
                f"claim coverage {self.claim_coverage:.2f} below {self.thresholds.claim_coverage:.2f}"
            )
        if self.key_coverage < self.thresholds.key_coverage:
            problems.append(
                f"key coverage {self.key_coverage:.2f} below {self.thresholds.key_coverage:.2f}"
            )
        for role, value in self.role_coverage().items():
            if value < self.thresholds.role_coverage:
                problems.append(
                    f"{role} coverage {value:.2f} below {self.thresholds.role_coverage:.2f}"
                )
        return problems

    @property
    def passed(self) -> bool:
        return not self.failures

    def counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for verdict in self.verdicts:
            counts[verdict.status.value] = counts.get(verdict.status.value, 0) + 1
        return counts

    def summary(self) -> str:
        parts = [f"{len(self.verdicts)} claim(s)"]
        parts += [f"{count} {status}" for status, count in sorted(self.counts().items())]
        return ", ".join(parts)


# ---------------------------------------------------------------------------------------------
# Matching
# ---------------------------------------------------------------------------------------------


def _terms(text: str) -> set[str]:
    return {
        token
        for token in _TOKEN.findall((text or "").lower())
        if token not in _STOPWORDS and len(token) > 2
    }


#: Party names are stopwords for matching (every clause has one) but **not** for contradiction:
#: "the Client shall pay within 30 days" against "the audit log is kept for 90 days" is not a
#: contradiction, and the only thing distinguishing them is which party each is about.
_PARTIES = frozenset({"client", "supplier", "party", "parties", "provider", "customer", "either"})


def _actor_terms(text: str) -> set[str]:
    return {token for token in _TOKEN.findall((text or "").lower()) if token in _PARTIES}


def _claim_terms(claim: Claim) -> set[str]:
    """The parts of a claim that evidence has to match: who, what, to what."""
    return _terms(f"{claim.actor} {claim.action} {claim.obj}")


def support_score(claim: Claim, text: str) -> float:
    """How much of the claim the text covers, on 0..1.

    Recall-oriented: it measures how much of what the claim asserts appears in the evidence, not the
    other way round. Evidence that says *more* than the claim is still evidence for it.
    """
    wanted = _claim_terms(claim)
    if not wanted:
        return 0.0
    return len(wanted & _terms(text)) / len(wanted)


def _measures(text: str) -> list[tuple[float, str]]:
    found: list[tuple[float, str]] = []
    for match in _MEASURE.finditer(text or ""):
        raw = match.group(1).replace(",", "")
        try:
            found.append((float(raw), match.group(2).lower().rstrip("s")))
        except ValueError:
            continue
    return found


def contradicts(claim: Claim, text: str) -> bool:
    """True when the text states a different quantity for the same obligation.

    Crude on purpose. "The Supplier shall pay within 30 days" against "the Supplier shall pay within
    60 days" is a contradiction; two unrelated durations in one clause are not, so the actor has to
    appear in the evidence as well.
    """
    claim_measures = _measures(f"{claim.action} {claim.obj}")
    text_measures = _measures(text)
    if not claim_measures or not text_measures:
        return False

    actors = _actor_terms(claim.actor)
    if actors and not (actors & _actor_terms(text)):
        return False

    claim_units = {unit for _, unit in claim_measures}
    for value, unit in text_measures:
        if unit in claim_units and not any(abs(value - other) < 1e-9 for other, other_unit in claim_measures if other_unit == unit):
            return True
    return False


# ---------------------------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------------------------


class Retriever(Protocol):
    """The one method verification needs; the real retriever satisfies it structurally."""

    def retrieve(self, query: str, **kwargs: Any) -> Any:
        """Return passages for the query. The real retriever satisfies this structurally."""


def _evidence_from_hit(hit: Any, *, claim: Claim) -> Evidence:
    text = str(getattr(hit, "text", ""))
    chunk_id = str(getattr(hit, "chunk_id", ""))
    return Evidence(
        chunk_id=chunk_id,
        text=text,
        citation=str(getattr(hit, "citation", "")),
        score=support_score(claim, text),
    )


def verify_claim(
    claim: Claim,
    retriever: Retriever | None,
    *,
    top_k: int = 6,
    jurisdiction: str = "EU",
    corpus_text: str = "",
) -> ClaimVerdict:
    """Decide the status of one claim.

    ``corpus_text`` is the whole document the claims came from. It matters for claims about absence:
    a top-k search cannot prove that something is missing, but a scan of the document under audit can.
    """
    # A claim about absence is checked against the document itself, not against retrieval: absence
    # cannot be established by failing to find something in the top six results.
    if claim.evidence_class is EvidenceClass.MISSING:
        element = claim.missing or claim.obj
        if corpus_text and element and element.lower() in corpus_text.lower():
            return ClaimVerdict(
                claim=claim,
                status=ClaimStatus.CONTRADICTED,
                rationale=f"the document does state {element!r}, contrary to the absence claim",
            )
        return ClaimVerdict(
            claim=claim,
            status=ClaimStatus.MISSING_EVIDENCE,
            rationale=f"nothing in the document supplies {element or 'the missing element'}",
        )

    if retriever is None:
        return ClaimVerdict(
            claim=claim,
            status=ClaimStatus.MISSING_EVIDENCE,
            rationale="no retriever was configured, so no evidence was searched for",
        )

    query = " ".join(part for part in (claim.actor, claim.action, claim.obj) if part).strip()
    try:
        result = retriever.retrieve(query, jurisdiction=jurisdiction, final_k=top_k)
        hits = list(getattr(result, "chunks", []) or [])
    except Exception as exc:  # pragma: no cover - a broken retriever must not lose the verdict
        return ClaimVerdict(
            claim=claim,
            status=ClaimStatus.MISSING_EVIDENCE,
            rationale=f"the evidence search failed: {exc}",
        )

    if not hits:
        return ClaimVerdict(
            claim=claim,
            status=ClaimStatus.MISSING_EVIDENCE,
            rationale="no passage was retrieved for this claim",
        )

    evidence = sorted(
        (_evidence_from_hit(hit, claim=claim) for hit in hits),
        key=lambda item: item.score,
        reverse=True,
    )

    for item in evidence:
        if contradicts(claim, item.text):
            return ClaimVerdict(
                claim=claim,
                status=ClaimStatus.CONTRADICTED,
                evidence=evidence[:3],
                rationale=f"{item.chunk_id} states a different quantity for the same obligation",
            )

    best = evidence[0]
    if best.score >= SUPPORT_THRESHOLD:
        return ClaimVerdict(
            claim=claim,
            status=ClaimStatus.SUPPORTED,
            evidence=evidence[:3],
            rationale=f"{best.chunk_id} covers {best.score:.0%} of the claim's terms",
        )

    return ClaimVerdict(
        claim=claim,
        status=ClaimStatus.UNSUPPORTED,
        evidence=evidence[:3],
        rationale=(
            f"the closest passage ({best.chunk_id}) covers only {best.score:.0%} of the claim"
        ),
    )


def verify_claims(
    claims: list[Claim],
    retriever: Retriever | None = None,
    *,
    corpus_text: str = "",
    jurisdiction: str = "EU",
    top_k: int = 6,
    thresholds: VerificationThresholds | None = None,
) -> VerificationReport:
    """Verify every claim. No claim is dropped: an unverifiable one gets a status saying so."""
    verdicts = [
        verify_claim(
            claim,
            retriever,
            top_k=top_k,
            jurisdiction=jurisdiction,
            corpus_text=corpus_text,
        )
        for claim in claims
    ]
    return VerificationReport(verdicts=verdicts, thresholds=thresholds or VerificationThresholds())
