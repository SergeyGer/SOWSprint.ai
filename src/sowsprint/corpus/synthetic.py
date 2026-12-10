"""Generate three coherent fictional customer corpora.

Why generated and not written by hand
-------------------------------------
The benchmark needs documents whose answers are **known** — where a claim about a retention period is
supported by one policy, contradicted by a contract, and absent from a third document by design. Real
customer documents cannot be committed, and hand-written ones drift: a value changed in one place and
not another turns a labelled case into a mystery.

So the corpus is generated from a **parameter matrix**, and the labels are derived from the same
matrix. If the generator says DEMO-FIN retains for 12 months, then the policy says 12, the clean
contract says 12, and the defective contract says 24 because a fault manifest declares it.

Three rules make the result usable
----------------------------------
**Every value comes from one table.** The matrix is the only place a number enters the corpus; the
documents are renderings of it. Changing DEMO-IND's retention to 24 months changes every document that
mentions it and invalidates nothing else.

**Every document says it is synthetic.** A corpus that reads like a real customer's policy will
eventually be mistaken for one. The label is in the title, the body and the manifest.

**Defects are declared, not emerged.** A contract is defective because a fault manifest lists the
claim, the expected verdict and the reason — not because a generator made a typo. A defect nobody
declared cannot be labelled, and an unlabelled defect is a benchmark failure counted as a corpus
success.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

#: Every document carries this. It is not decoration: the corpus is fiction, and a reader who opens
#: one file must be able to tell without opening the manifest.
SYNTHETIC_LABEL = "SYNTHETIC TEST DATA — fictional customer, not a real policy or contract"

#: JSON schema version of the generated corpus manifest.
CORPUS_SCHEMA_VERSION = 1


class Verdict(str, Enum):
    """What a benchmark case about this text should conclude."""

    SUPPORTED = "SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    NOT_FOUND = "NOT_FOUND"
    CONFLICTING_EVIDENCE = "CONFLICTING_EVIDENCE"
    REQUIRES_REVIEW = "REQUIRES_REVIEW"


@dataclass(frozen=True)
class CustomerParameters:
    """The invented values for one fictional customer.

    Everything the documents say about retention, recovery, availability and external models comes
    from here. The specification calls these "illustrative parameters … invented fixtures, not
    industry standards", and they are exactly that.
    """

    customer_id: str
    display_name: str
    industry: str
    retention_months: int
    rto_hours: int
    rpo_minutes: int
    availability_target: str
    external_llm: str
    notice_days: int = 30
    liability_cap_gbp: int = 500_000
    support_hours: str = "09:00–17:00 UTC, business days"

    @property
    def availability_numeric(self) -> float:
        return float(self.availability_target.rstrip("%"))


#: The matrix from the specification's table 4. Three customers, deliberately different enough that a
#: cross-customer leak is visible rather than subtle.
CUSTOMERS: tuple[CustomerParameters, ...] = (
    CustomerParameters(
        customer_id="DEMO-FIN",
        display_name="Meridian Payments (fictional)",
        industry="financial services",
        retention_months=12,
        rto_hours=4,
        rpo_minutes=60,
        availability_target="99.9%",
        external_llm="Prohibited",
        notice_days=30,
        liability_cap_gbp=500_000,
        support_hours="07:00–19:00 UTC, business days",
    ),
    CustomerParameters(
        customer_id="DEMO-IND",
        display_name="Northfield Industrial (fictional)",
        industry="industrial manufacturing",
        retention_months=24,
        rto_hours=8,
        rpo_minutes=120,
        availability_target="99.5%",
        external_llm="Approved only for non-confidential material",
        notice_days=60,
        liability_cap_gbp=250_000,
        support_hours="08:00–18:00 UTC, business days",
    ),
    CustomerParameters(
        customer_id="DEMO-CLOUD",
        display_name="Ardent Cloud Services (fictional)",
        industry="cloud infrastructure",
        retention_months=6,
        rto_hours=2,
        rpo_minutes=15,
        availability_target="99.95%",
        external_llm="Approved with redaction",
        notice_days=14,
        liability_cap_gbp=1_000_000,
        support_hours="24/7",
    ),
)


@dataclass(frozen=True)
class Section:
    """A numbered section of a document."""

    number: str
    heading: str
    body: str

    @property
    def title(self) -> str:
        return f"{self.number} {self.heading}"


@dataclass(frozen=True)
class GeneratedDocument:
    """One rendered document, with its spans already computed."""

    document_id: str
    customer_id: str
    kind: str
    title: str
    version: int
    status: str
    effective_date: str
    owner_id: str
    sections: tuple[Section, ...]
    text: str = ""
    spans: dict[str, tuple[int, int]] = field(default_factory=dict)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Fault:
    """A declared defect, with what a benchmark case should conclude about it."""

    fault_id: str
    document_id: str
    section: str
    claim: str
    expected_verdict: Verdict
    against: str
    reason: str


def _render(
    *,
    document_id: str,
    customer: CustomerParameters,
    title: str,
    kind: str,
    sections: tuple[Section, ...],
    version: int = 1,
    status: str = "approved",
    effective_date: str = "2026-01-15",
) -> GeneratedDocument:
    """Render markdown and record the exact span of every section body.

    Spans are computed from the rendered text rather than assumed, so a section that moves when the
    parameter matrix changes takes its citation with it.
    """
    lines = [
        f"# {title}",
        "",
        f"> {SYNTHETIC_LABEL}",
        "",
        f"**Customer:** {customer.customer_id} — {customer.display_name}  ",
        f"**Document id:** `{document_id}` · **Version:** {version} · "
        f"**Status:** {status} · **Effective:** {effective_date}  ",
        f"**Owner:** policy-office@{customer.customer_id.lower()}.example  ",
        "**Classification:** internal",
        "",
    ]

    spans: dict[str, tuple[int, int]] = {}
    body_text = "\n".join(lines)
    cursor = len(body_text)

    for section in sections:
        block = f"## {section.title}\n\n{section.body}\n\n"
        start = cursor + len(f"## {section.title}\n\n")
        end = start + len(section.body)
        spans[section.number] = (start, end)
        body_text += block
        cursor += len(block)

    return GeneratedDocument(
        document_id=document_id,
        customer_id=customer.customer_id,
        kind=kind,
        title=title,
        version=version,
        status=status,
        effective_date=effective_date,
        owner_id=f"policy-office@{customer.customer_id.lower()}.example",
        sections=sections,
        text=body_text,
        spans=spans,
    )


#: The ten document types every customer has. The specification lists information security, data
#: retention and AI governance, vendor management and SLA, disaster recovery and software lifecycle —
#: this is that list, made concrete.
DOCUMENT_KINDS: tuple[tuple[str, str, str], ...] = (
    ("data-classification", "Data Classification Policy", "information security"),
    ("records-retention", "Records Retention Policy", "data retention"),
    ("security-logging", "Security Logging Standard", "information security"),
    ("acceptable-use", "Acceptable Use Policy", "information security"),
    ("access-control", "Access Control Policy", "information security"),
    ("incident-response", "Incident Response Policy", "disaster recovery"),
    ("supplier-code", "Supplier Code of Conduct", "vendor management"),
    ("business-continuity", "Business Continuity Policy", "disaster recovery"),
    ("ai-governance", "AI Usage Governance Standard", "AI governance"),
    ("change-management", "Change Management Policy", "software lifecycle"),
)


def _sections_for(kind: str, customer: CustomerParameters) -> tuple[Section, ...]:
    """The body of each document type, with every value taken from the parameter matrix."""
    if kind == "records-retention":
        return (
            Section("4.1", "Scope", "This policy covers customer records held in production, backup and archive systems."),
            Section(
                "4.2",
                "General rule",
                f"Customer records must be deleted within {customer.retention_months} months after "
                f"contract termination.",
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
        )
    if kind == "business-continuity":
        return (
            Section(
                "2.1",
                "Recovery objectives",
                f"The recovery time objective is {customer.rto_hours} hours and the recovery point "
                f"objective is {customer.rpo_minutes} minutes.",
            ),
            Section(
                "2.2",
                "Availability target",
                f"Production services are designed to achieve {customer.availability_target} availability "
                "measured monthly.",
            ),
            Section("2.3", "Testing", "Recovery procedures are tested at least twice per calendar year."),
        )
    if kind == "ai-governance":
        return (
            Section(
                "3.1",
                "External model use",
                f"Use of external large language models for customer material is: {customer.external_llm}.",
            ),
            Section(
                "3.2",
                "Review",
                "Any approved use requires a documented review by the AI governance board before first use.",
            ),
        )
    if kind == "incident-response":
        return (
            Section(
                "5.1",
                "Notification",
                f"Material incidents are notified to the customer within {customer.notice_days} days of "
                "classification, and sooner where a statutory duty applies.",
            ),
            Section("5.2", "Severity", "Severity is assigned by the on-call lead and reviewed the next business day."),
        )
    if kind == "data-classification":
        return (
            Section("1.1", "Purpose", "Defines how information is classified and handled across the organisation."),
            Section(
                "1.2",
                "Levels",
                "Information is classified as public, internal, confidential or restricted. Restricted "
                "information requires named access approval.",
            ),
        )
    if kind == "security-logging":
        return (
            Section("6.1", "Coverage", "Authentication, authorisation and administrative actions are logged."),
            Section("6.2", "Retention", "Security logs are retained for 18 months in tamper-evident storage."),
        )
    if kind == "acceptable-use":
        return (
            Section("7.1", "Permitted use", "Systems are used for business purposes; incidental personal use is tolerated."),
            Section("7.2", "Prohibited use", "Storage of restricted information on unmanaged devices is prohibited."),
        )
    if kind == "access-control":
        return (
            Section("8.1", "Least privilege", "Access is granted on least-privilege and need-to-know principles."),
            Section("8.2", "Review", "Access rights are reviewed every quarter by the resource owner."),
        )
    if kind == "supplier-code":
        return (
            Section("9.1", "Subcontractors", "Subcontractors are subject to equivalent obligations and are listed in the engagement register."),
            Section("9.2", "Audit", "The customer may audit compliance once per year on reasonable notice."),
        )
    return (
        Section("10.1", "Change approval", "Production changes require approval by the change advisory board."),
        Section("10.2", "Emergency changes", "Emergency changes are approved retrospectively within one business day."),
    )


@dataclass(frozen=True)
class ContractSpec:
    """A contract, and the defects it deliberately carries."""

    contract_id: str
    title: str
    defects: tuple[Fault, ...] = ()


def _contract(
    customer: CustomerParameters, contract_id: str, title: str, sections: tuple[Section, ...]
) -> GeneratedDocument:
    return _render(
        document_id=f"{customer.customer_id}-{contract_id}",
        customer=customer,
        title=title,
        kind="contract",
        sections=sections,
        effective_date="2026-02-01",
    )


def _contracts_for(customer: CustomerParameters) -> tuple[list[GeneratedDocument], list[Fault]]:
    """Five contracts per customer: two clean, three defective with declared faults."""
    documents: list[GeneratedDocument] = []
    faults: list[Fault] = []
    cid = customer.customer_id

    documents.append(
        _contract(
            customer,
            "ct-msa",
            f"Master Services Agreement — {customer.display_name}",
            (
                Section("1", "Services", "The Supplier provides the services described in each Order Form."),
                Section(
                    "2",
                    "Term and termination",
                    f"Either party may terminate for convenience on {customer.notice_days} days written "
                    "notice.",
                ),
                Section(
                    "3",
                    "Liability",
                    f"The Supplier's aggregate liability is capped at GBP {customer.liability_cap_gbp:,}.",
                ),
                Section(
                    "4",
                    "Retention",
                    f"Customer records are deleted within {customer.retention_months} months after "
                    "termination, subject to the Records Retention Policy.",
                ),
            ),
        )
    )

    documents.append(
        _contract(
            customer,
            "ct-dpa",
            f"Data Processing Agreement — {customer.display_name}",
            (
                Section("1", "Roles", "The Customer is controller and the Supplier is processor."),
                Section(
                    "2",
                    "Instructions",
                    "The Supplier processes personal data only on documented instructions from the Customer.",
                ),
                Section(
                    "3",
                    "Breach notification",
                    f"The Supplier notifies the Customer within {customer.notice_days} days of becoming "
                    "aware of a personal data breach.",
                ),
            ),
        )
    )

    # Defective contract 1: availability target contradicts the business continuity policy.
    documents.append(
        _contract(
            customer,
            "ct-support",
            f"Support Schedule — {customer.display_name}",
            (
                Section(
                    "1",
                    "Availability",
                    f"The Supplier targets {_drift_availability(customer)} monthly availability for the "
                    "production service.",
                ),
                Section("2", "Support hours", f"Support is provided during {customer.support_hours}."),
            ),
        )
    )
    faults.append(
        Fault(
            fault_id=f"{cid}-F1",
            document_id=f"{cid}-ct-support",
            section="1",
            claim=f"The availability target is {customer.availability_target}.",
            expected_verdict=Verdict.CONTRADICTED,
            against=f"{cid}-business-continuity §2.2",
            reason=(
                "the support schedule states a lower availability target than the business continuity "
                "policy for the same customer"
            ),
        )
    )

    # Defective contract 2: no liability cap at all.
    documents.append(
        _contract(
            customer,
            "ct-hosting",
            f"Hosting Terms — {customer.display_name}",
            (
                Section("1", "Hosting", "The Supplier hosts the production environment in the agreed region."),
                Section("2", "Service credits", "Service credits are the Customer's sole remedy for availability shortfalls."),
            ),
        )
    )
    faults.append(
        Fault(
            fault_id=f"{cid}-F2",
            document_id=f"{cid}-ct-hosting",
            section="2",
            claim=f"The Supplier's liability is capped at GBP {customer.liability_cap_gbp:,}.",
            expected_verdict=Verdict.NOT_FOUND,
            against=f"{cid}-ct-hosting",
            reason="the hosting terms contain no limitation of liability clause, so the claim is unsupported in this document",
        )
    )

    # Defective contract 3: an obligation with no measure.
    documents.append(
        _contract(
            customer,
            "ct-professional",
            f"Professional Services Schedule — {customer.display_name}",
            (
                Section(
                    "1",
                    "Delivery",
                    "The Supplier shall provide the deliverables with reasonable skill and care and as "
                    "appropriate to the Customer's requirements.",
                ),
                Section("2", "Acceptance", f"The Customer has {customer.notice_days} days to accept each deliverable."),
            ),
        )
    )
    faults.append(
        Fault(
            fault_id=f"{cid}-F3",
            document_id=f"{cid}-ct-professional",
            section="1",
            claim="The Supplier shall provide the deliverables within an agreed period.",
            expected_verdict=Verdict.REQUIRES_REVIEW,
            against=f"{cid}-ct-professional §1",
            reason="the obligation carries no deadline, threshold or measure, so compliance cannot be tested",
        )
    )

    return documents, faults


def _drift_availability(customer: CustomerParameters) -> str:
    """A deliberately lower availability figure, distinct from the policy's.

    Computed rather than written so the drift stays a drift when the matrix changes: subtracting a
    fixed 0.1 keeps the two values different for every customer in the matrix.
    """
    return f"{max(90.0, customer.availability_numeric - 0.1):.2f}%".rstrip("0").rstrip(".") + (
        "%" if not customer.availability_target.endswith("%") else ""
    )


def generate() -> tuple[list[GeneratedDocument], list[Fault]]:
    """Generate the whole corpus: 30 documents and 15 contracts across three customers."""
    documents: list[GeneratedDocument] = []
    faults: list[Fault] = []

    for customer in CUSTOMERS:
        for slug, title, _kind in DOCUMENT_KINDS:
            documents.append(
                _render(
                    document_id=f"{customer.customer_id}-{slug}",
                    customer=customer,
                    title=f"{title} — {customer.display_name}",
                    kind=slug,
                    sections=_sections_for(slug, customer),
                )
            )
        contracts, contract_faults = _contracts_for(customer)
        documents.extend(contracts)
        faults.extend(contract_faults)

    return documents, faults


def manifest(documents: list[GeneratedDocument], faults: list[Fault]) -> dict[str, Any]:
    """The corpus manifest: what exists, and which defects are declared."""
    return {
        "schema_version": CORPUS_SCHEMA_VERSION,
        "synthetic": True,
        "label": SYNTHETIC_LABEL,
        "customers": [
            {
                "customer_id": customer.customer_id,
                "display_name": customer.display_name,
                "industry": customer.industry,
                "documents": sum(1 for document in documents if document.customer_id == customer.customer_id),
                "parameters": {
                    "retention_months": customer.retention_months,
                    "rto_hours": customer.rto_hours,
                    "rpo_minutes": customer.rpo_minutes,
                    "availability_target": customer.availability_target,
                    "external_llm": customer.external_llm,
                },
            }
            for customer in CUSTOMERS
        ],
        "counts": {
            "documents": sum(1 for document in documents if document.kind != "contract"),
            "contracts": sum(1 for document in documents if document.kind == "contract"),
            "faults": len(faults),
        },
        "documents": [
            {
                "document_id": document.document_id,
                "customer_id": document.customer_id,
                "kind": document.kind,
                "title": document.title,
                "version": document.version,
                "status": document.status,
                "effective_date": document.effective_date,
                "owner_id": document.owner_id,
                "sha256": document.sha256,
                "sections": [
                    {"number": number, "span": list(span)} for number, span in document.spans.items()
                ],
            }
            for document in documents
        ],
        "faults": [
            {
                "fault_id": fault.fault_id,
                "document_id": fault.document_id,
                "section": fault.section,
                "claim": fault.claim,
                "expected_verdict": fault.expected_verdict.value,
                "against": fault.against,
                "reason": fault.reason,
            }
            for fault in faults
        ],
    }
