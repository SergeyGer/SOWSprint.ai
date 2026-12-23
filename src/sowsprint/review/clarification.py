"""Human-in-the-loop clarification for findings that cannot be auto-fixed (Phase 4 P1).

Every finding is classified by how it must be resolved. Only document errors, blueprint errors and insufficient
sources can be worked on by the repair loop. Missing commercial/organisational data and contradictions that need a
customer decision must become clarification questions: the system never invents prices, payment terms, requisites or
obligations of the parties.
"""

from __future__ import annotations

from dataclasses import dataclass

AUTO_FIXABLE_DOCUMENT = "document_error"
BLUEPRINT_ERROR = "blueprint_error"
INSUFFICIENT_SOURCES = "insufficient_sources"
MISSING_COMMERCIAL_OR_ORG_DATA = "missing_commercial_or_organisational_data"
CUSTOMER_CONTRADICTION = "customer_contradiction"
CATEGORIES = (
    AUTO_FIXABLE_DOCUMENT,
    BLUEPRINT_ERROR,
    INSUFFICIENT_SOURCES,
    MISSING_COMMERCIAL_OR_ORG_DATA,
    CUSTOMER_CONTRADICTION,
)
#: Categories the repair loop must not answer on its own.
HUMAN_CATEGORIES = (MISSING_COMMERCIAL_OR_ORG_DATA, CUSTOMER_CONTRADICTION)

_BLUEPRINT_WORDS = ("blueprint", "gantt", "milestone", "dependency", "work breakdown", "epic", "delivery plan", "timeline")
_SOURCE_WORDS = ("grounding", "citation", "source", "evidence", "unsupported", "hallucinat", "not supported by")
_COMMERCIAL_WORDS = (
    "commercial", "price", "pricing", "fee", "fees", "payment", "budget", "invoice", "currency", "vat",
    "company name", "legal entity", "registered address", "requisites", "requisite", "signatory", "customer data",
    "client data", "organisational data", "organizational data", "tax",
)
_CONTRADICTION_WORDS = ("contradict", "conflict", "inconsistent with", "contradictory", "customer decision", "client decision", "two clauses disagree")


@dataclass(frozen=True)
class Classification:
    finding: dict
    category: str
    needs_human: bool
    reason: str


@dataclass(frozen=True)
class ClarificationQuestion:
    finding: dict
    category: str
    question: str
    why: str


def _text(finding: dict) -> str:
    return " ".join(str(finding.get(k) or "") for k in ("category", "description", "recommendation", "location")).lower()


def classify_finding(finding: dict) -> Classification:
    """Classify a finding by the way it must be resolved; human categories are never auto-answered."""
    text = _text(finding)
    category = str(finding.get("category") or "").strip().lower()
    # Commercial data and contradictions that need the customer come first: they must never be auto-answered.
    if category == "commercial_risk" or any(word in text for word in _COMMERCIAL_WORDS):
        return Classification(finding, MISSING_COMMERCIAL_OR_ORG_DATA, True, "the required commercial or organisational data is not in the brief")
    if any(word in text for word in _SOURCE_WORDS):
        return Classification(finding, INSUFFICIENT_SOURCES, False, "a document statement lacks supporting evidence")
    if any(word in text for word in _BLUEPRINT_WORDS):
        return Classification(finding, BLUEPRINT_ERROR, False, "the defect is in the blueprint the document follows")
    # A scope-drift finding that "contradicts the approved plan" is a document defect against the blueprint, not a
    # customer contradiction; only consistency/commercial findings can require a customer decision.
    if category != "scope_drift" and any(word in text for word in _CONTRADICTION_WORDS):
        return Classification(finding, CUSTOMER_CONTRADICTION, True, "two requirements or clauses need a customer decision")
    return Classification(finding, AUTO_FIXABLE_DOCUMENT, False, "a document defect the repair loop can correct")


def classify_findings(findings: list[dict]) -> list[Classification]:
    return [classify_finding(f) for f in findings]


def build_clarification_questions(findings: list[dict]) -> list[ClarificationQuestion]:
    """Questions for findings in HUMAN_CATEGORIES only; no commercial term or requisite is invented."""
    questions: list[ClarificationQuestion] = []
    for finding in findings:
        verdict = classify_finding(finding)
        if not verdict.needs_human:
            continue
        location = str(finding.get("location") or "the document")
        if verdict.category == CUSTOMER_CONTRADICTION:
            question = (
                f"Which requirement should the contract follow at {location}? "
                f"The audit reports a contradiction that needs the customer's decision: {finding.get('description', '')}"
            )
        else:
            question = (
                f"The contract cannot state the commercial or organisational terms at {location} without customer "
                f"input. Please provide the missing data the audit asks for: {finding.get('description', '')}"
            )
        questions.append(ClarificationQuestion(finding, verdict.category, question.strip(), verdict.reason))
    return questions


def route_findings(findings: list[dict]) -> dict[str, list[dict]]:
    """Partition findings into repair-loop work and human clarification work."""
    routed: dict[str, list[dict]] = {category: [] for category in CATEGORIES}
    for finding in findings:
        routed[classify_finding(finding).category].append(finding)
    return routed
