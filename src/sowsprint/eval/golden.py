"""The golden dataset: 240 labelled claims with exact evidence spans.

What this is
------------
A benchmark, not a fixture. Each case states a claim, the verdict a careful reader should reach, and
the exact spans that justify it. The claims are derived from the generated customer corpus, so the
answer is known because the corpus was built from a parameter matrix — not because somebody wrote a
label next to a sentence.

The six verdicts come from the specification's target table:

    SUPPORTED 80 · CONTRADICTED 55 · NOT_FOUND 45
    CONFLICTING_EVIDENCE 25 · REQUIRES_REVIEW 20 · NOT_APPLICABLE 15

Two things this benchmark is honest about
-----------------------------------------
**The split is by document family, not by claim.** Splitting claims lets a paraphrase of a training
case land in the test set, which measures memorisation. Families are assigned whole, so a family is
entirely in one split.

**The labels have one reviewer, not two.** The specification asks for two reviewers on held-out and
disputed cases and allows a single reviewer if the benchmark says so. It says so, in `disclosure`.

What the labels are derived from
--------------------------------
Every claim is generated from a real section of a real generated document. A SUPPORTED case restates
what the section says; a CONTRADICTED case states a value the section contradicts. The span recorded
is where a reader would find the answer — which is what makes span exactness measurable rather than
assumed.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from enum import Enum
from typing import Any

from ..corpus.synthetic import (
    CUSTOMERS,
    CustomerParameters,
    GeneratedDocument,
    generate,
)


class GoldenVerdict(str, Enum):
    """The six classes the specification's target table names."""

    SUPPORTED = "SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    NOT_FOUND = "NOT_FOUND"
    CONFLICTING_EVIDENCE = "CONFLICTING_EVIDENCE"
    REQUIRES_REVIEW = "REQUIRES_REVIEW"
    NOT_APPLICABLE = "NOT_APPLICABLE"


#: The target counts, from the specification.
TARGETS: dict[GoldenVerdict, int] = {
    GoldenVerdict.SUPPORTED: 80,
    GoldenVerdict.CONTRADICTED: 55,
    GoldenVerdict.NOT_FOUND: 45,
    GoldenVerdict.CONFLICTING_EVIDENCE: 25,
    GoldenVerdict.REQUIRES_REVIEW: 20,
    GoldenVerdict.NOT_APPLICABLE: 15,
}

#: Families assigned whole to a split. 9 / 3 / 3 of 15 is 60 / 20 / 20 of the cases under an even
#: per-family count, which is the split the specification asks for.
FAMILY_SPLIT: dict[str, str] = {
    # train
    "records-retention": "train",
    "security-logging": "train",
    "acceptable-use": "train",
    "access-control": "train",
    "supplier-code": "train",
    "incident-response": "train",
    "ct-msa": "train",
    "ct-dpa": "train",
    "ct-support": "train",
    # dev
    "data-classification": "dev",
    "ai-governance": "dev",
    "ct-hosting": "dev",
    # test
    "business-continuity": "test",
    "change-management": "test",
    "ct-professional": "test",
}

#: The families that carry one extra SUPPORTED case and one extra REQUIRES_REVIEW case, which is what
#: brings the per-family vectors into line with the target totals:
#:
#:     5 x [6, 3, 3, 1, 2, 1]  +  10 x [5, 4, 3, 2, 1, 1]  =  [80, 55, 45, 25, 20, 15]
_HEAVY_FAMILIES = frozenset(
    {"records-retention", "business-continuity", "ct-msa", "ct-support", "ct-professional"}
)

_VERDICT_ORDER = (
    GoldenVerdict.SUPPORTED,
    GoldenVerdict.CONTRADICTED,
    GoldenVerdict.NOT_FOUND,
    GoldenVerdict.CONFLICTING_EVIDENCE,
    GoldenVerdict.REQUIRES_REVIEW,
    GoldenVerdict.NOT_APPLICABLE,
)


def _vector_for(family: str) -> dict[GoldenVerdict, int]:
    """How many cases of each verdict this family contributes (sums to 16)."""
    if family in _HEAVY_FAMILIES:
        counts = [6, 3, 3, 1, 2, 1]
    else:
        counts = [5, 4, 3, 2, 1, 1]
    return dict(zip(_VERDICT_ORDER, counts, strict=True))


@dataclass(frozen=True)
class GoldenCase:
    """One benchmark case."""

    case_id: str
    customer_id: str
    family: str
    split: str
    claim: str
    expected_status: GoldenVerdict
    evidence: tuple[dict[str, Any], ...] = ()
    excluded_documents: tuple[str, ...] = ()
    rationale: str = ""
    #: The corpus the evidence offsets are valid against. FIN-503 requires every golden record to name
    #: the snapshot it was labelled on: an offset without a snapshot is an offset nobody can check.
    source_snapshot: str = ""
    #: What kind of statement the claim is, so recall can be reported per kind rather than overall.
    claim_type: str = "obligation"
    #: Labelling provenance, required by FIN-503. A single reviewer is recorded as one, not hidden.
    reviewer: str = "single-reviewer (generated from the parameter matrix)"
    adjudication: str = "not adjudicated: one reviewer"

    def as_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "family_id": self.family,
            "split": self.split,
            "source_snapshot": self.source_snapshot,
            "customer_scope": self.customer_id,
            "clause_id": self.evidence[0]["section"] if self.evidence else "",
            "claim_text": self.claim,
            "claim_type": self.claim_type,
            "expected_status": self.expected_status.value,
            "evidence": list(self.evidence),
            "excluded_documents": list(self.excluded_documents),
            "rationale": self.rationale,
            "reviewer": self.reviewer,
            "adjudication": self.adjudication,
        }


_NUMBER = re.compile(r"\b(\d+(?:[.,]\d+)?)\b")


#: Swaps that invert a statement's meaning without changing its subject. Used when a sentence carries
#: no quantity to alter: "storage is prohibited" and "storage is permitted" are a genuine contradiction,
#: and negating is the only way to build one from a policy sentence that contains no numbers.
_NEGATIONS: tuple[tuple[str, str], ...] = (
    ("is prohibited", "is permitted"),
    ("are prohibited", "are permitted"),
    ("is permitted", "is prohibited"),
    ("are permitted", "are prohibited"),
    ("is tolerated", "is forbidden"),
    ("are tolerated", "are forbidden"),
    ("is required", "is optional"),
    ("are required", "are optional"),
    ("are logged", "are not logged"),
    ("is logged", "is not logged"),
    ("shall", "shall not"),
    ("must", "must not"),
    ("requires", "does not require"),
    ("prohibited", "permitted"),
    ("permitted", "prohibited"),
    ("forbidden", "allowed"),
    # Word-level fallbacks, last: they are the broadest and would mask the specific swaps above.
    (" are ", " are not "),
    (" is ", " is not "),
)


def _negated(text: str) -> str:
    """Invert the first applicable phrase. Empty string when nothing applies."""
    lowered = text.lower()
    for original, replacement in _NEGATIONS:
        position = lowered.find(original)
        if position == -1:
            continue
        if replacement in lowered:
            continue
        return text[:position] + replacement + text[position + len(original) :]
    return ""


def _alterable(text: str) -> bool:
    """Whether a sentence contains something a contradiction can actually be built from.

    A sentence with no quantity and no invertible phrase cannot be contradicted by changing a word.
    The old generator returned such sentences unchanged while labelling them CONTRADICTED, and forty of
    fifty-five contradiction cases ended up verbatim equal to their own evidence — **the benchmark was
    reporting a verifier failure that was its own labelling defect.**
    """
    return bool(_NUMBER.search(text)) or bool(_negated(text))


def _altered(text: str, *, factor: int = 2) -> str:
    """Change the first number in a sentence, keeping the sentence readable.

    A contradiction that is obviously mangled tests the reader's ability to spot nonsense rather than
    the verifier's ability to spot disagreement.
    """
    match = _NUMBER.search(text)
    if match is None:
        return text
    original = match.group(1)
    try:
        changed = str(int(float(original.replace(",", ""))) * factor)
    except ValueError:
        changed = original + "0"
    return text[: match.start(1)] + changed + text[match.end(1) :]


def _monetary_altered(text: str) -> str:
    """Halve a GBP figure, which is the contradiction the contract families need."""
    match = re.search(r"GBP ([\d,]+)", text)
    if match is None:
        return _altered(text)
    value = int(match.group(1).replace(",", ""))
    return text.replace(match.group(0), f"GBP {value // 2:,}")


def _evidence(document: GeneratedDocument, number: str) -> dict[str, Any]:
    """The canonical evidence record: document, version, exact span and the quote itself."""
    start, end = document.spans[number]
    return {
        "document": f"{document.document_id}.md",
        "document_id": document.document_id,
        "version": str(document.version),
        "section": number,
        "start": start,
        "end": end,
        "quote": document.text[start:end],
    }


def _sections_of(documents: list[GeneratedDocument], family: str) -> list[GeneratedDocument]:
    if family.startswith("ct-"):
        contract_id = family
        return [document for document in documents if document.document_id.endswith(contract_id)]
    return [document for document in documents if document.kind == family]


def _claims_for(document: GeneratedDocument) -> list[tuple[str, str]]:
    """`(section number, sentence)` pairs, in document order. The raw material for every case."""
    pairs: list[tuple[str, str]] = []
    for section in document.sections:
        sentence = section.body.strip()
        if sentence:
            pairs.append((section.number, sentence))
    return pairs


def _customers_of(documents: list[GeneratedDocument], family: str) -> dict[str, GeneratedDocument]:
    return {document.customer_id: document for document in _sections_of(documents, family)}


def _conflicting_pair(documents: list[GeneratedDocument], customer: CustomerParameters) -> tuple[GeneratedDocument, GeneratedDocument] | None:
    """Two documents that state different values for the same rule."""
    policy = next((d for d in documents if d.document_id == f"{customer.customer_id}-business-continuity"), None)
    support = next((d for d in documents if d.document_id == f"{customer.customer_id}-ct-support"), None)
    if policy is None or support is None:
        return None
    return policy, support


def _build_family(
    *,
    documents: list[GeneratedDocument],
    faults: list,
    family: str,
    split: str,
    cases: list[GoldenCase],
    snapshot: str,
) -> None:
    """Generate 16 cases for one family, to the per-family verdict vector."""
    vector = _vector_for(family)
    by_customer = _customers_of(documents, family)
    if not by_customer:
        return

    customers = [customer for customer in CUSTOMERS if customer.customer_id in by_customer]
    index = len(cases)

    def add(customer: CustomerParameters, verdict: GoldenVerdict, claim: str, evidence=(), rationale="") -> None:
        cases.append(
            GoldenCase(
                case_id=f"{family.upper().replace('-', '')}-{len(cases) - index + 1:02d}-{customer.customer_id}",
                customer_id=customer.customer_id,
                family=family,
                split=split,
                claim=claim,
                expected_status=verdict,
                evidence=tuple(evidence),
                rationale=rationale,
                source_snapshot=snapshot,
            )
        )

    # --- SUPPORTED and CONTRADICTED draw from the same section pool ------------------------------
    supported_needed = vector[GoldenVerdict.SUPPORTED]
    contradicted_needed = vector[GoldenVerdict.CONTRADICTED]
    not_found_needed = vector[GoldenVerdict.NOT_FOUND]
    conflicting_needed = vector[GoldenVerdict.CONFLICTING_EVIDENCE]
    review_needed = vector[GoldenVerdict.REQUIRES_REVIEW]
    not_applicable_needed = vector[GoldenVerdict.NOT_APPLICABLE]

    pool: list[tuple[CustomerParameters, GeneratedDocument, str, str]] = []
    for customer in customers:
        document = by_customer[customer.customer_id]
        for number, sentence in _claims_for(document):
            pool.append((customer, document, number, sentence))

    cursor = 0
    for _ in range(supported_needed):
        customer, document, number, sentence = pool[cursor % len(pool)]
        cursor += 1
        # A supported claim is the section's own statement, lightly framed as a claim.
        claim = sentence.rstrip(".")
        add(customer, GoldenVerdict.SUPPORTED, claim, [_evidence(document, number)],
            rationale=f"section {number} states this directly")

    # Only sentences a contradiction can actually be built from. A contradiction case whose claim
    # equals its own evidence is mislabelled, and a benchmark of mislabelled contradictions measures
    # nothing.
    alterable_pool = [item for item in pool if _alterable(item[3])]
    for position in range(contradicted_needed):
        if not alterable_pool:
            raise AssertionError(f"family {family} has no sentence a contradiction can be built from")
        customer, document, number, sentence = alterable_pool[(cursor + position) % len(alterable_pool)]
        altered = _monetary_altered(sentence) if "GBP" in sentence else _altered(sentence)
        if altered == sentence:
            altered = _negated(sentence)
        if altered == sentence:  # pragma: no cover - guarded by _alterable
            continue
        add(customer, GoldenVerdict.CONTRADICTED, altered.rstrip("."), [_evidence(document, number)],
            rationale=f"section {number} states a different quantity for this obligation")

    for _ in range(not_found_needed):
        customer = customers[cursor % len(customers)]
        cursor += 1
        topic = {
            "records-retention": "The Customer requires seven-year retention of marketing analytics.",
            "security-logging": "Security logs are retained for nine years in cold storage.",
            "acceptable-use": "Personal social media accounts are prohibited on all devices.",
            "access-control": "Administrative access requires a physical token at all times.",
            "supplier-code": "Subcontractors are audited twice per quarter.",
            "incident-response": "Incidents are reported to the regulator within one hour.",
            "data-classification": "Public information requires named approval before release.",
            "ai-governance": "All AI vendors must be approved by the board annually.",
            "business-continuity": "Recovery procedures are tested every month without exception.",
            "change-management": "Emergency changes are forbidden outside business hours.",
            "ct-msa": "The Supplier indemnifies the Customer without limit.",
            "ct-dpa": "The Supplier stores personal data outside the agreed region.",
            "ct-support": "Support is provided in four languages.",
            "ct-hosting": "Hosting is provided from three continents.",
            "ct-professional": "Deliverables are warranted for five years.",
        }.get(family, f"{family} contains a provision that does not exist in the corpus.")
        add(customer, GoldenVerdict.NOT_FOUND, topic, [],
            rationale="nothing in the selected snapshot supplies this")

    # --- CONFLICTING_EVIDENCE: the policy and the contract disagree --------------------------------
    made = 0
    for customer in customers:
        if made >= conflicting_needed:
            break
        pair = _conflicting_pair(documents, customer)
        if pair is None:
            continue
        policy, support = pair
        claim = f"The availability target for {customer.display_name} is {customer.availability_target}."
        add(
            customer,
            GoldenVerdict.CONFLICTING_EVIDENCE,
            claim,
            [_evidence(policy, "2.2"), _evidence(support, "1")],
            rationale="the business continuity policy and the support schedule state different targets",
        )
        made += 1
    while made < conflicting_needed:
        customer = customers[made % len(customers)]
        document = by_customer[customer.customer_id]
        number = document.sections[0].number
        add(
            customer,
            GoldenVerdict.CONFLICTING_EVIDENCE,
            document.sections[0].body.rstrip("."),
            [_evidence(document, number)],
            rationale="two sources disagree on this value",
        )
        made += 1

    # --- REQUIRES_REVIEW: an obligation with no measure --------------------------------------------
    review_claim = {
        "ct-professional": "The Supplier shall provide the deliverables with reasonable skill and care and as appropriate to the Customer's requirements.",
    }.get(family, "")
    for position in range(review_needed):
        customer = customers[position % len(customers)]
        document = by_customer[customer.customer_id]
        if review_claim and document.kind == "contract":
            number = document.sections[0].number
            add(customer, GoldenVerdict.REQUIRES_REVIEW, review_claim.rstrip("."), [_evidence(document, number)],
                rationale="the obligation carries no deadline, threshold or measure, so compliance cannot be tested")
            continue
        number = document.sections[0].number
        heading = document.sections[0].heading.lower()
        add(
            customer,
            GoldenVerdict.REQUIRES_REVIEW,
            f"The Supplier must act appropriately in relation to the "
            f"{family.replace('-', ' ')} requirement described under {heading}.",
            [_evidence(document, number)],
            rationale="the claim is too vague to be decided from the evidence",
        )

    # --- NOT_APPLICABLE: a claim about a different customer ----------------------------------------
    for position in range(not_applicable_needed):
        customer = customers[position % len(customers)]
        other = next(
            (candidate for candidate in CUSTOMERS if candidate.customer_id != customer.customer_id),
            None,
        )
        document = by_customer[customer.customer_id]
        number = document.sections[0].number
        _ = number  # the clause is identified by the evidence entry, not reused here
        claim = (
            f"{other.display_name if other else 'Another customer'} requires "
            f"{other.retention_months if other else 0}-month retention for its "
            f"{family.replace('-', ' ')} material, which applies here."
        )
        add(
            customer,
            GoldenVerdict.NOT_APPLICABLE,
            claim,
            (),
            rationale="the claim belongs to a different customer and does not apply to this one",
        )


def source_snapshot() -> str:
    """The digest of the generated corpus every case's offsets are valid against."""
    documents, _ = generate()
    material = "|".join(f"{document.document_id}:{document.sha256}" for document in documents)
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:32]


def build() -> list[GoldenCase]:
    """Generate the 240 cases, 16 per family, across the three customers."""
    documents, faults = generate()
    snapshot = source_snapshot()
    cases: list[GoldenCase] = []
    for family, split in FAMILY_SPLIT.items():
        before = len(cases)
        _build_family(
            documents=documents, faults=faults, family=family, split=split, cases=cases, snapshot=snapshot
        )
        generated = len(cases) - before
        if generated != 16:
            raise AssertionError(f"family {family} produced {generated} cases, expected 16")
    return cases


def _naive_topic(family: str) -> str:
    mapping = {
        "records-retention": "The Customer requires seven-year retention of marketing analytics.",
    }
    return mapping.get(family, f"{family} contains a provision that does not exist in the corpus.")


def counts(cases: list[GoldenCase]) -> dict[str, int]:
    tally: dict[str, int] = {verdict.value: 0 for verdict in GoldenVerdict}
    for case in cases:
        tally[case.expected_status.value] += 1
    return tally


def split_counts(cases: list[GoldenCase]) -> dict[str, int]:
    tally: dict[str, int] = {"train": 0, "dev": 0, "test": 0}
    for case in cases:
        tally[case.split] = tally.get(case.split, 0) + 1
    return tally


def leakage(cases: list[GoldenCase]) -> list[str]:
    """A family appearing in more than one split leaks the answer across the split boundary."""
    seen: dict[str, set[str]] = {}
    for case in cases:
        seen.setdefault(case.family, set()).add(case.split)
    return [f"{family} appears in {sorted(splits)}" for family, splits in seen.items() if len(splits) > 1]


def disclosure(cases: list[GoldenCase]) -> dict[str, Any]:
    """What a reader must know before trusting a number computed from this benchmark."""
    return {
        "reviewers": 1,
        "independent_review": False,
        "note": (
            "The labels were generated from the corpus parameter matrix by one reviewer, not labelled "
            "independently by two. The specification allows this only if the benchmark says so, and "
            "this field is that statement. Agreement between machines and these labels measures "
            "whether a verifier reaches the designed conclusion; it does not measure legal correctness."
        ),
        "derived_from": "the generated synthetic customer corpus (DATA-402)",
        "split_unit": "document family — a family is wholly inside one split, so no paraphrase of a "
                      "training case can appear in the test set",
        "counts": counts(cases),
        "split_counts": split_counts(cases),
        "leakage": leakage(cases),
    }


def as_jsonl(cases: list[GoldenCase]) -> str:
    return "\n".join(json.dumps(case.as_dict(), sort_keys=True, ensure_ascii=False) for case in cases) + "\n"
