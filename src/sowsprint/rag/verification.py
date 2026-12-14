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
    r"(\d[\d,]*(?:\.\d+)?)\s*((?:business|calendar|working)\s+days?|days?|weeks?|months?|years?|hours?|degrees?|%|percent|per\s+cent|eur|usd|gbp)",
    re.I,
)

#: The same quantity written the other way round: `GBP 500,000` rather than `500,000 GBP`. Without this,
#: a liability cap and its witness in the other currency format produced **no measures at all**, so a
#: contradicting cap was reported `supported`. That is a false-supported verdict, the worst kind.
_MEASURE_PREFIX = re.compile(r"(eur|usd|gbp)\s*(\d[\d,]*(?:\.\d+)?)", re.I)

#: Support-hour ranges. `07:00-19:00 UTC` carries no unit keyword, so it produced no measures either and a
#: claim of `14:00-19:00` against it was reported supported.
_TIME_RANGE = re.compile(r"(\d{1,2}):(\d{2})\s*(?:[\u2013\u2014-]|to)\s*(\d{1,2}):(\d{2})", re.I)

#: Threshold on term overlap for evidence to count as support. Calibrated so that a paraphrase with
#: the same actors and object passes, and a clause about a different obligation does not.
SUPPORT_THRESHOLD = 0.55

#: How well a passage must match before it can contradict. Without a floor, a number that happens to
#: appear in an unrelated passage outranks a well-matched supporting one — `contradicts()` only asks
#: whether the quantities differ, not whether the passage is about the same thing.
CONTRADICT_MIN_SUPPORT = 0.30

#: Below this, the corpus does not cover the topic at all. That is **absence**, not an undecidable
#: claim: the two were sharing the `unsupported` status, which is why that status absorbed 69
#: predictions against 20 true cases.
COVERAGE_FLOOR = 0.20

#: Below the support bar but above this, a claim with both a supporting and a contradicting source is a
#: conflict between sources rather than an undecidable claim. Measured: conflict cases sit at 0.50.
CONFLICT_MIN_SUPPORT = 0.40

#: A contradiction only needs to be detectable, not well-worded, for the conflict branch: the claim is
#: already below the support bar, so a different quantity in the retrieved set is worth reporting.
CONFLICT_CONTRADICT_MIN_SUPPORT = 0.15


class ClaimStatus(str, Enum):
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    UNSUPPORTED = "unsupported"
    MISSING_EVIDENCE = "missing_evidence"
    STALE = "stale"
    #: Two or more well-matching passages state different quantities for the same obligation. The
    #: verifier used to return the first contradiction it met, which hid that the sources disagree.
    CONFLICTING_EVIDENCE = "conflicting_evidence"
    #: The evidence belongs to a different customer scope. A claim about customer B is not wrong when
    #: checked against customer A's corpus; it does not apply, which is a different thing.
    NOT_APPLICABLE = "not_applicable"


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


#: A term this common in the corpus carries no discriminating power: every clause contains it, so its
#: presence says nothing about whether the corpus **addresses the claim**. Measured on the frozen set:
#: `not_found` cases matched their best passage only on words like "requires", "prohibited" and
#: "devices", scoring 0.20-0.33 against a coverage floor of 0.20 -- absence passing as insufficiency.
_COMMON_TERM_FREQUENCY = 40


def _corpus_frequencies(retriever: Any) -> dict[str, int]:
    """Document frequency per term, when the retriever can expose its corpus.

    A retriever that cannot is not an error: the absence branch simply does not fire, which is the safe
    direction -- a claim is then judged on the same rules as before rather than being called absent.
    """
    chunks = getattr(retriever, "chunks", None)
    if not isinstance(chunks, (list, tuple)):
        return {}
    frequencies: dict[str, int] = {}
    for chunk in chunks:
        tokens = chunk.get("_tokens") if isinstance(chunk, dict) else None
        if not isinstance(tokens, (set, frozenset, list, tuple)):
            continue
        for token in tokens:
            frequencies[token] = frequencies.get(token, 0) + 1
    return frequencies


def distinctive_terms(claim: Claim, frequencies: dict[str, int]) -> set[str]:
    """The **object's** terms that are rare enough to identify what the claim is about.

    Deliberately the object and not every claim term: an actor or action word can appear elsewhere in the
    corpus about something else entirely -- "marketing" occurs in one document and "analytics" in another,
    and neither passage is about marketing analytics. The subject of a claim is its object.
    """
    if not frequencies:
        return set()
    return {
        term for term in _terms(claim.obj or "") if frequencies.get(term, 0) < _COMMON_TERM_FREQUENCY
    }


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
    text = text or ""
    for match in _MEASURE.finditer(text):
        raw = match.group(1).replace(",", "")
        try:
            found.append((float(raw), match.group(2).lower().rstrip("s")))
        except ValueError:
            continue
    for match in _MEASURE_PREFIX.finditer(text):
        try:
            found.append((float(match.group(2).replace(",", "")), match.group(1).lower()))
        except ValueError:
            continue
    for match in _TIME_RANGE.finditer(text):
        found.append((int(match.group(1)) + int(match.group(2)) / 60, "support-start"))
        found.append((int(match.group(3)) + int(match.group(4)) / 60, "support-end"))
    return found


def _scope_of(chunk_id: str) -> str:
    """The customer scope a chunk belongs to, when its id carries one.

    Chunk ids in a scoped corpus are `<scope>-<document>#<section>`; an id without the separator has no
    recoverable scope, and treating it as foreign would flag every unscoped corpus as inapplicable.
    """
    head = (chunk_id or "").split("#", 1)[0]
    for marker in ("-ct-", "-doc-"):
        if marker in head:
            return head.split(marker, 1)[0]
    return ""


#: Opposite pairs. A statement and its negation are a contradiction even when no quantity differs:
#: "authentication is logged" against "authentication is not logged" is the clearest contradiction
#: there is, and quantity-only detection called it support.
_NEGATION_PAIRS: tuple[tuple[str, str], ...] = (
    ("is not", "is"),
    ("are not", "are"),
    ("shall not", "shall"),
    ("must not", "must"),
    ("does not require", "requires"),
    ("prohibited", "permitted"),
    ("forbidden", "allowed"),
    ("forbidden", "tolerated"),
    ("optional", "required"),
    ("may", "must"),
)


def _negation_mismatch(claim_text: str, evidence_text: str) -> bool:
    """True when one side negates a phrase the other affirms.

    Checked in both directions, and only for phrases the evidence actually contains — a negation in the
    claim about a phrase the evidence never mentions is not a contradiction, it is a different statement.
    """
    claim_lower = f" {claim_text.lower()} "
    evidence_lower = f" {evidence_text.lower()} "
    for negative, positive in _NEGATION_PAIRS:
        claim_negates = negative in claim_lower
        claim_affirms = positive in claim_lower and not claim_negates
        evidence_negates = negative in evidence_lower
        evidence_affirms = positive in evidence_lower and not evidence_negates
        if claim_negates and evidence_affirms:
            return True
        if claim_affirms and evidence_negates:
            return True
    return False


def _disagree_with_each_other(evidence: list[Evidence]) -> bool:
    """Whether two passages state different quantities for the same unit.

    The claim is already contradicted by both; the question here is whether they contradict **each
    other**, which is the difference between "the sources agree and the claim is wrong" and "the
    sources disagree".
    """
    seen: dict[str, set[float]] = {}
    for item in evidence:
        for value, unit in _measures(item.text):
            seen.setdefault(unit, set()).add(round(value, 6))
    return any(len(values) > 1 for values in seen.values())


def contradicts(claim: Claim, text: str) -> bool:
    """True when the text states a different quantity for the same obligation.

    Crude on purpose. "The Supplier shall pay within 30 days" against "the Supplier shall pay within
    60 days" is a contradiction; two unrelated durations in one clause are not, so the actor has to
    appear in the evidence as well.
    """
    claim_text = f"{claim.actor} {claim.action} {claim.obj}".strip()
    if _negation_mismatch(claim_text, text):
        return True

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
    scope: str = "",
    scope_aliases: dict[str, str] | None = None,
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

    if scope and scope_aliases:
        for alias, alias_scope in scope_aliases.items():
            haystack = f" {claim.actor} {claim.action} {claim.obj} ".lower()
            alias_text = (alias or "").lower()
            # The full alias, or its leading company token when that token is distinctive. A claim that says
            # 'Harborline' about 'Harborline Freight' is a claim about that customer.
            leading = alias_text.split()[0] if alias_text.split() else ""
            names_claim = bool(alias) and (
                alias_text in haystack or (len(leading) >= 5 and leading in haystack)
            )
            if names_claim and alias_scope != scope:
                return ClaimVerdict(
                        claim=claim,
                        status=ClaimStatus.NOT_APPLICABLE,
                        evidence=[],
                        rationale=(
                            f"the claim names {alias!r}, which belongs to {alias_scope}; this run is "
                            f"scoped to {scope}"
                        ),
                    )
                # Deliberately **no break**: the current customer's own name almost always appears in the
                # claim (`actor` is that customer), so breaking on the first match ended the loop before a
                # *foreign* name later in the same sentence could be examined. That made NOT_APPLICABLE
                # unreachable for every claim that names another customer — scored 0/2 on the dev split.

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

    # A claim that names a **known** other customer does not apply to this one. The registry is passed in
    # because a scoped corpus cannot tell on its own: every passage it holds belongs to the right
    # customer, so the only evidence of a foreign claim is the name inside it.
    # A claim whose evidence is entirely foreign is inapplicable too, when no registry is supplied.
    if scope:
        foreign = [item for item in evidence if _scope_of(item.chunk_id) and _scope_of(item.chunk_id) != scope]
        if foreign and len(foreign) == len(evidence):
            return ClaimVerdict(
                claim=claim,
                status=ClaimStatus.NOT_APPLICABLE,
                evidence=evidence[:3],
                rationale=(
                    f"every retrieved passage belongs to another scope (for example {foreign[0].chunk_id}), "
                    f"so this claim does not apply to {scope}"
                ),
            )

    # Contradiction has to come from a passage that is about the claim. Without the floor, the first
    # stray quantity in an unrelated passage outranked a well-matched supporting one, and
    # `CONTRADICTED` precision was 0.21.
    contradicting = [
        item for item in evidence if item.score >= CONTRADICT_MIN_SUPPORT and contradicts(claim, item.text)
    ]
    # A passage can state a different quantity for the same rule while wording the rule differently, and
    # its term overlap then misses the contradiction floor. For the conflict branch only, a weaker match
    # still counts: the claim is already below the support bar, so a contradicting quantity anywhere in the
    # retrieved set is the most useful thing the result can report.
    weak_contradicting = [
        item for item in evidence if item.score >= CONFLICT_CONTRADICT_MIN_SUPPORT and contradicts(claim, item.text)
    ]
    best = evidence[0]
    supported = best.score >= SUPPORT_THRESHOLD

    if weak_contradicting and not supported and best.score >= CONFLICT_MIN_SUPPORT:
        # The claim does not clear the support bar on any single passage, but a well-matching source and a
        # contradicting one are both present. That is a disagreement between sources, which the reader has
        # to see: reporting it as "cannot decide" hides the most useful thing the result contains.
        return ClaimVerdict(
            claim=claim,
            status=ClaimStatus.CONFLICTING_EVIDENCE,
            evidence=evidence[:3],
            rationale=(
                f"{best.chunk_id} covers {best.score:.0%} of the claim while "
                f"{weak_contradicting[0].chunk_id} states a different quantity for the same obligation"
            ),
        )

    if contradicting:
        # A well-matching source that supports the claim and another that contradicts it is a conflict,
        # not a verdict: the reader has to know the sources disagree. The earlier rule required two
        # contradicting passages, which meant a claim resting on one policy against one contract — the
        # commonest real conflict — was reported as a plain contradiction.
        if supported and not any(item is best for item in contradicting):
            return ClaimVerdict(
                claim=claim,
                status=ClaimStatus.CONFLICTING_EVIDENCE,
                evidence=evidence[:3],
                rationale=(
                    f"{best.chunk_id} supports the claim ({best.score:.0%}) while "
                    f"{contradicting[0].chunk_id} states a different quantity for the same obligation: "
                    "the sources disagree"
                ),
            )
        well_matched = [item for item in contradicting if item.score >= SUPPORT_THRESHOLD]
        if len(well_matched) >= 2 and _disagree_with_each_other(well_matched):
            return ClaimVerdict(
                claim=claim,
                status=ClaimStatus.CONFLICTING_EVIDENCE,
                evidence=evidence[:3],
                rationale=(
                    f"{len(well_matched)} well-matching passages state different quantities for the "
                    "same obligation, so the sources disagree"
                ),
            )
        return ClaimVerdict(
            claim=claim,
            status=ClaimStatus.CONTRADICTED,
            evidence=evidence[:3],
            rationale=(
                f"{contradicting[0].chunk_id} states a different quantity for the same obligation "
                f"(matched {contradicting[0].score:.0%} of the claim)"
            ),
        )

    if supported:
        return ClaimVerdict(
            claim=claim,
            status=ClaimStatus.SUPPORTED,
            evidence=evidence[:3],
            rationale=f"{best.chunk_id} covers {best.score:.0%} of the claim's terms",
        )

    # Sources that disagree with **each other** about the claim's own unit. This is the conflict a reader
    # most needs to see: the corpus itself is inconsistent, so no verdict drawn from one passage is safe.
    # The claim's text comes from `source_text` -- `Claim` has no `.text`, and an earlier attempt that
    # assumed one crashed every case rather than mis-scoring it.
    claim_text = claim.source_text or " ".join(part for part in (claim.actor, claim.action, claim.obj) if part)
    claim_units = {unit for _value, unit in _measures(claim_text)}
    unit_passages = [
        item for item in evidence
        if item.score >= CONFLICT_CONTRADICT_MIN_SUPPORT
        and any(unit in claim_units for _v, unit in _measures(item.text))
    ]
    sources_uniformly_contradict = bool(unit_passages) and all(
        contradicts(claim, item.text) for item in unit_passages
    )
    if (
        claim_units
        and len(unit_passages) >= 2
        and not sources_uniformly_contradict
        and _disagree_with_each_other(unit_passages)
    ):
        return ClaimVerdict(
            claim=claim,
            status=ClaimStatus.CONFLICTING_EVIDENCE,
            evidence=evidence[:3],
            rationale=(
                "the retrieved passages state different values for the same obligation: "
                "the sources disagree with each other"
            ),
        )

    # Absence asked as its own question: does any retrieved passage contain a term distinctive enough to
    # name the claim's subject? A passage sharing only "requires" and "prohibited" is about another
    # topic, and the full-term score cannot see that.
    frequencies = _corpus_frequencies(retriever) if retriever is not None else {}
    distinctive = distinctive_terms(claim, frequencies)
    if distinctive and best.score < SUPPORT_THRESHOLD:
        # Phrase-level, not bag-of-words: the whole subject has to appear in **one** passage. Requiring
        # only one rare term is what let "marketing" in one clause and "analytics" in another count as
        # evidence about marketing analytics.
        mentioned = any(distinctive <= _terms(item.text) for item in evidence)
        if not mentioned:
            return ClaimVerdict(
                claim=claim,
                status=ClaimStatus.MISSING_EVIDENCE,
                evidence=evidence[:3],
                rationale=(
                    "no retrieved passage mentions any distinctive term of the claim "
                    f"({', '.join(sorted(distinctive))}): the corpus does not address this claim"
                ),
            )

    # Below the floor the corpus simply does not cover the topic. Calling that `unsupported` is what
    # turned that status into a bin for every undecided claim.
    if best.score < COVERAGE_FLOOR:
        return ClaimVerdict(
            claim=claim,
            status=ClaimStatus.MISSING_EVIDENCE,
            evidence=evidence[:3],
            rationale=(
                f"the closest passage ({best.chunk_id}) covers only {best.score:.0%} of the claim, "
                "below the coverage floor: the corpus does not address this topic"
            ),
        )

    return ClaimVerdict(
        claim=claim,
        status=ClaimStatus.UNSUPPORTED,
        evidence=evidence[:3],
        rationale=(
            f"the closest passage ({best.chunk_id}) covers {best.score:.0%} of the claim: on topic, "
            "but not enough to support it"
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
