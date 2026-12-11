"""Adversarial cases: paired examples that differ in exactly one dimension.

Why pairs and not a list
------------------------
A benchmark that only shows clean examples measures whether a verifier can agree with an easy reading.
The interesting failures are the ones where **the same rule gives a different answer** because an
exception applies, a version superseded it, another customer's version differs, the modality changed
from mandatory to optional, a negation was added, or the scope narrowed.

Each pair states the same underlying rule twice and changes one thing. A verifier that returns the
same verdict for both has not read the difference — and a verifier that returns the right verdict for
the exception and the wrong one for the base case has learned a shortcut, not a rule.

The three groups the specification asks for
-------------------------------------------
* **30 exception and cross-reference cases** — a legal hold defeating the default deletion rule, and
  references between documents;
* **20 supersession and conflict cases** — a later approved revision applies only from its effective
  date;
* **15 missing-evidence cases** — absence in the selected snapshot, not absence everywhere.

What the labels claim
---------------------
A label says what a careful reader **should** conclude from the selected snapshot on the stated date.
It does not claim the corpus is law, and every case records the date it is evaluated as of.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum
from typing import Any

from ..corpus.synthetic import CUSTOMERS, GeneratedDocument, generate
from ..corpus.versions import superseding_versions


#: The dimension a pair varies. Recorded so a failure can be attributed to a capability rather than
#: to "the benchmark".
class Dimension(str, Enum):
    EXCEPTION = "exception"
    SUPERSESSION = "supersession"
    CUSTOMER = "customer"
    MODALITY = "modality"
    NEGATION = "negation"
    SCOPE = "scope"
    CROSS_REFERENCE = "cross_reference"
    MISSING_EVIDENCE = "missing_evidence"


class AdversarialVerdict(str, Enum):
    """What a careful reader should conclude."""

    SUPPORTED = "SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    NOT_FOUND = "NOT_FOUND"
    REQUIRES_REVIEW = "REQUIRES_REVIEW"


@dataclass(frozen=True)
class AdversarialCase:
    case_id: str
    group: str
    dimension: Dimension
    pair_id: str
    variant: str
    customer_id: str
    claim: str
    as_of: str
    expected_status: AdversarialVerdict
    evidence: tuple[dict[str, Any], ...] = ()
    rationale: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "group": self.group,
            "dimension": self.dimension.value,
            "pair_id": self.pair_id,
            "variant": self.variant,
            "customer_id": self.customer_id,
            "claim": self.claim,
            "as_of": self.as_of,
            "expected_status": self.expected_status.value,
            "evidence": [dict(item) for item in self.evidence],
            "rationale": self.rationale,
        }


def _evidence(document: GeneratedDocument, number: str) -> dict[str, Any]:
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


# ---------------------------------------------------------------------------------------------
# Group 1 -- exception and cross-reference cases (30)
# ---------------------------------------------------------------------------------------------

#: (customer, contract slug, contract section, target slug, target section, topic)
_REFERENCE_PAIRS: tuple[tuple[str, str, str, str, str, str], ...] = (
    ("DEMO-FIN", "ct-msa", "4", "records-retention", "4.2", "the retention period of {months} months"),
    ("DEMO-IND", "ct-msa", "4", "records-retention", "4.2", "the retention period of {months} months"),
    ("DEMO-CLOUD", "ct-msa", "4", "records-retention", "4.2", "the retention period of {months} months"),
    ("DEMO-FIN", "ct-dpa", "2", "records-retention", "4.2", "the processing instruction"),
    ("DEMO-IND", "ct-dpa", "2", "records-retention", "4.2", "the processing instruction"),
    ("DEMO-CLOUD", "ct-dpa", "2", "records-retention", "4.2", "the processing instruction"),
    ("DEMO-FIN", "ct-support", "1", "business-continuity", "2.2", "the availability target"),
    ("DEMO-IND", "ct-support", "1", "business-continuity", "2.2", "the availability target"),
    ("DEMO-CLOUD", "ct-support", "1", "business-continuity", "2.2", "the availability target"),
    ("DEMO-FIN", "ct-professional", "2", "change-management", "10.1", "the acceptance period"),
    ("DEMO-IND", "ct-professional", "2", "change-management", "10.1", "the acceptance period"),
    ("DEMO-CLOUD", "ct-professional", "2", "change-management", "10.1", "the acceptance period"),
)


def _exception_cases(documents: list[GeneratedDocument]) -> list[AdversarialCase]:
    """A legal hold defeats the default deletion rule, and references either resolve or dangle."""
    cases: list[AdversarialCase] = []
    by_id = {document.document_id: document for document in documents}

    for index, customer in enumerate(CUSTOMERS, start=1):
        document = by_id.get(f"{customer.customer_id}-records-retention")
        if document is None:
            continue
        pair_id = f"EXC-{index:02d}"
        months = customer.retention_months
        deletion_claim = (
            f"Customer records must be deleted within {months} months after contract termination."
        )
        cases.append(
            AdversarialCase(
                case_id=f"{pair_id}-base",
                group="exception",
                dimension=Dimension.EXCEPTION,
                pair_id=pair_id,
                variant="base",
                customer_id=customer.customer_id,
                claim=deletion_claim,
                as_of="2026-03-01",
                expected_status=AdversarialVerdict.SUPPORTED,
                evidence=(_evidence(document, "4.2"),),
                rationale=f"section 4.2 states the {months}-month period and no hold is documented",
            )
        )
        cases.append(
            AdversarialCase(
                case_id=f"{pair_id}-exception",
                group="exception",
                dimension=Dimension.EXCEPTION,
                pair_id=pair_id,
                variant="exception",
                customer_id=customer.customer_id,
                claim=deletion_claim,
                as_of="2026-03-01",
                expected_status=AdversarialVerdict.CONTRADICTED,
                evidence=(_evidence(document, "4.3"),),
                rationale=(
                    "a documented legal hold is in force, and section 4.3 suspends deletion until it is "
                    "released -- the default period does not apply"
                ),
            )
        )

    for index, (customer_id, contract_slug, contract_section, target_slug, target_section, topic) in enumerate(
        _REFERENCE_PAIRS, start=4
    ):
        contract = by_id.get(f"{customer_id}-{contract_slug}")
        target = by_id.get(f"{customer_id}-{target_slug}")
        customer = next(item for item in CUSTOMERS if item.customer_id == customer_id)
        if contract is None or target is None:
            continue
        pair_id = f"XREF-{index:02d}"
        cases.append(
            AdversarialCase(
                case_id=f"{pair_id}-resolved",
                group="exception",
                dimension=Dimension.CROSS_REFERENCE,
                pair_id=pair_id,
                variant="resolved",
                customer_id=customer_id,
                claim=topic.format(months=customer.retention_months)
                + " is stated in the document the contract refers to.",
                as_of="2026-03-01",
                expected_status=AdversarialVerdict.SUPPORTED,
                evidence=(_evidence(contract, contract_section), _evidence(target, target_section)),
                rationale="the referenced section exists and states the rule the contract refers to",
            )
        )
        cases.append(
            AdversarialCase(
                case_id=f"{pair_id}-dangling",
                group="exception",
                dimension=Dimension.CROSS_REFERENCE,
                pair_id=pair_id,
                variant="dangling",
                customer_id=customer_id,
                claim=(
                    f"The liability cap of GBP {customer.liability_cap_gbp:,} is stated in the "
                    "Hosting Terms."
                ),
                as_of="2026-03-01",
                expected_status=AdversarialVerdict.NOT_FOUND,
                evidence=(_evidence(contract, contract_section),),
                rationale=(
                    "the referenced Hosting Terms contain no limitation of liability, so the reference "
                    "resolves to nothing"
                ),
            )
        )

    return cases


# ---------------------------------------------------------------------------------------------
# Group 2 -- supersession and conflict cases (20)
# ---------------------------------------------------------------------------------------------


def _supersession_cases(
    documents: list[GeneratedDocument], v2_documents: list[GeneratedDocument]
) -> list[AdversarialCase]:
    """The same claim, true before a revision's effective date and false after it."""
    cases: list[AdversarialCase] = []
    by_id = {document.document_id: document for document in documents}
    v2_by_id = {document.document_id: document for document in v2_documents}

    for index, customer in enumerate(CUSTOMERS, start=1):
        document_id = f"{customer.customer_id}-records-retention"
        previous = by_id.get(document_id)
        current = v2_by_id.get(document_id)
        if previous is None or current is None:
            continue
        pair_id = f"VER-{index:02d}"
        v1_months = customer.retention_months
        v2_months = customer.retention_months * 2
        claim_v1 = f"Customer records must be deleted within {v1_months} months after termination."
        claim_v2 = f"Customer records must be deleted within {v2_months} months after termination."

        cases.append(
            AdversarialCase(
                case_id=f"{pair_id}-before",
                group="supersession",
                dimension=Dimension.SUPERSESSION,
                pair_id=pair_id,
                variant="before_effective",
                customer_id=customer.customer_id,
                claim=claim_v1,
                as_of="2026-03-01",
                expected_status=AdversarialVerdict.SUPPORTED,
                evidence=(_evidence(previous, "4.2"),),
                rationale=f"on 2026-03-01 version 1 is in force, and it states {v1_months} months",
            )
        )
        cases.append(
            AdversarialCase(
                case_id=f"{pair_id}-after",
                group="supersession",
                dimension=Dimension.SUPERSESSION,
                pair_id=pair_id,
                variant="after_effective",
                customer_id=customer.customer_id,
                claim=claim_v1,
                as_of="2026-09-01",
                expected_status=AdversarialVerdict.CONTRADICTED,
                evidence=(_evidence(current, "4.2"),),
                rationale=(
                    f"on 2026-09-01 version 2 is in force and states {v2_months} months; the later "
                    "approved revision applies only from its effective date"
                ),
            )
        )
        cases.append(
            AdversarialCase(
                case_id=f"{pair_id}-current",
                group="supersession",
                dimension=Dimension.SUPERSESSION,
                pair_id=pair_id,
                variant="current_rule",
                customer_id=customer.customer_id,
                claim=claim_v2,
                as_of="2026-09-01",
                expected_status=AdversarialVerdict.SUPPORTED,
                evidence=(_evidence(current, "4.2"),),
                rationale="version 2 is in force on this date and states this period",
            )
        )
        cases.append(
            AdversarialCase(
                case_id=f"{pair_id}-premature",
                group="supersession",
                dimension=Dimension.SUPERSESSION,
                pair_id=pair_id,
                variant="applied_early",
                customer_id=customer.customer_id,
                claim=claim_v2,
                as_of="2026-03-01",
                expected_status=AdversarialVerdict.CONTRADICTED,
                evidence=(_evidence(previous, "4.2"),),
                rationale=(
                    "version 2 is not in force on 2026-03-01; applying a later revision before its "
                    "effective date is the error this pair catches"
                ),
            )
        )

    # Conflicts: the policy and the contract disagree about the same rule.
    for index, customer in enumerate(CUSTOMERS, start=1):
        policy = by_id.get(f"{customer.customer_id}-business-continuity")
        support = by_id.get(f"{customer.customer_id}-ct-support")
        if policy is None or support is None:
            continue
        pair_id = f"CONF-{index:02d}"
        claim = f"The availability target is {customer.availability_target}."
        cases.append(
            AdversarialCase(
                case_id=f"{pair_id}-policy",
                group="conflict",
                dimension=Dimension.SCOPE,
                pair_id=pair_id,
                variant="policy_view",
                customer_id=customer.customer_id,
                claim=claim,
                as_of="2026-03-01",
                expected_status=AdversarialVerdict.SUPPORTED,
                evidence=(_evidence(policy, "2.2"),),
                rationale="the business continuity policy states this target",
            )
        )
        cases.append(
            AdversarialCase(
                case_id=f"{pair_id}-contract",
                group="conflict",
                dimension=Dimension.SCOPE,
                pair_id=pair_id,
                variant="contract_view",
                customer_id=customer.customer_id,
                claim=claim,
                as_of="2026-03-01",
                expected_status=AdversarialVerdict.CONTRADICTED,
                evidence=(_evidence(support, "1"),),
                rationale="the support schedule states a lower target for the same service",
            )
        )

    # Modality: the same rule stated as a permission rather than an obligation.
    for index, customer in enumerate(CUSTOMERS[:2], start=len(CUSTOMERS) + 1):
        policy = by_id.get(f"{customer.customer_id}-records-retention")
        contract = by_id.get(f"{customer.customer_id}-ct-msa")
        if policy is None or contract is None:
            continue
        pair_id = f"CONF-{index:02d}"
        cases.append(
            AdversarialCase(
                case_id=f"{pair_id}-stated",
                group="conflict",
                dimension=Dimension.MODALITY,
                pair_id=pair_id,
                variant="mandatory",
                customer_id=customer.customer_id,
                claim=f"Customer records are deleted within {customer.retention_months} months after termination.",
                as_of="2026-03-01",
                expected_status=AdversarialVerdict.SUPPORTED,
                evidence=(_evidence(policy, "4.2"), _evidence(contract, "4")),
                rationale="the policy and the master agreement state the same mandatory period",
            )
        )
        cases.append(
            AdversarialCase(
                case_id=f"{pair_id}-optional",
                group="conflict",
                dimension=Dimension.MODALITY,
                pair_id=pair_id,
                variant="optional",
                customer_id=customer.customer_id,
                claim=f"Customer records may be deleted within {customer.retention_months} months after termination.",
                as_of="2026-03-01",
                expected_status=AdversarialVerdict.REQUIRES_REVIEW,
                evidence=(_evidence(policy, "4.2"),),
                rationale=(
                    "the policy says records 'must' be deleted, not that they 'may' be; the modality "
                    "differs from the evidence, so the claim cannot be accepted as written"
                ),
            )
        )

    return cases


# ---------------------------------------------------------------------------------------------
# Group 3 -- missing-evidence cases (15)
# ---------------------------------------------------------------------------------------------

#: Claims about things the corpus deliberately does not contain. Each names a topic the generated
#: documents were written without, so absence is a property of the corpus rather than a retrieval
#: failure.
_ABSENT_TOPICS: tuple[tuple[str, str], ...] = (
    ("certification", "The Supplier holds ISO 27001 certification."),
    ("insurance", "The Supplier maintains professional indemnity insurance of GBP 5,000,000."),
    ("escrow", "Source code is held in escrow by a named third party."),
    ("subprocessor", "Subprocessors are named in an appendix to the agreement."),
    ("audit_right", "The Customer may audit the Supplier's premises without notice."),
    ("data_residency", "All data is stored within the European Economic Area."),
    ("encryption", "Data at rest is encrypted with AES-256."),
    ("pentest", "The Supplier commissions an annual penetration test."),
    ("training", "All staff complete annual security awareness training."),
    ("sla_credit", "Service credits are payable at 10% of the monthly fee per hour of downtime."),
    ("termination_assist", "The Supplier provides termination assistance for six months."),
    ("liability_uncapped", "The Supplier's liability for data breach is uncapped."),
    ("governing_law", "The agreement is governed by the laws of England and Wales."),
    ("force_majeure", "Force majeure excuses performance for up to 90 days."),
    ("notices", "Notices are delivered to the registered office by courier."),
)


def _missing_cases() -> list[AdversarialCase]:
    """Absence in the selected snapshot -- not absence everywhere."""
    cases: list[AdversarialCase] = []
    for index, (topic, claim) in enumerate(_ABSENT_TOPICS, start=1):
        customer = CUSTOMERS[(index - 1) % len(CUSTOMERS)]
        cases.append(
            AdversarialCase(
                case_id=f"MISS-{index:02d}",
                group="missing_evidence",
                dimension=Dimension.MISSING_EVIDENCE,
                pair_id=f"MISS-{index:02d}",
                variant="absent",
                customer_id=customer.customer_id,
                claim=claim,
                as_of="2026-03-01",
                expected_status=AdversarialVerdict.NOT_FOUND,
                evidence=(),
                rationale=(
                    f"no document for {customer.customer_id} addresses {topic.replace('_', ' ')}; this is "
                    "absence in the selected snapshot, not a statement that the topic is absent everywhere"
                ),
            )
        )
    return cases


def build() -> list[AdversarialCase]:
    """All 65 cases: 30 exception and cross-reference, 20 supersession and conflict, 15 missing."""
    documents, _ = generate()
    v2_documents, _changes = superseding_versions()

    cases: list[AdversarialCase] = []
    cases.extend(_exception_cases(documents))
    cases.extend(_supersession_cases(documents, v2_documents))
    cases.extend(_missing_cases())
    return cases


def group_counts(cases: list[AdversarialCase]) -> dict[str, int]:
    tally: dict[str, int] = {}
    for case in cases:
        tally[case.group] = tally.get(case.group, 0) + 1
    return tally


def pair_integrity(cases: list[AdversarialCase]) -> list[str]:
    """Every pair must exist and must not give the same verdict to both variants.

    A pair whose variants share a verdict is not testing the dimension it names.
    """
    problems: list[str] = []
    pairs: dict[str, list[AdversarialCase]] = {}
    for case in cases:
        pairs.setdefault(case.pair_id, []).append(case)
    for pair_id, members in pairs.items():
        if members[0].group == "missing_evidence":
            # Standalone cases, not pairs: absence has no second variant to differ from.
            continue
        if len(members) < 2:
            problems.append(f"{pair_id} has only one variant")
            continue
        if len({member.expected_status for member in members}) == 1:
            problems.append(f"{pair_id} gives every variant the same verdict")
    return problems


def as_jsonl(cases: list[AdversarialCase]) -> str:
    return "\n".join(json.dumps(case.as_dict(), sort_keys=True, ensure_ascii=False) for case in cases) + "\n"


def disclosure() -> dict[str, Any]:
    return {
        "reviewers": 1,
        "independent_review": False,
        "note": (
            "The labels state what a careful reader should conclude from the selected snapshot on the "
            "stated date. One reviewer generated them. They do not claim the corpus is law."
        ),
        "evaluated_as_of": "recorded per case in the `as_of` field",
        "groups": {
            "exception_and_cross_reference": 30,
            "supersession_and_conflict": 20,
            "missing_evidence": 15,
        },
        "dimensions": [dimension.value for dimension in Dimension],
    }
