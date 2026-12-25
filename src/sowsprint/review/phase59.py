"""Phase 5.9A–E offline candidate preparation for the synthetic SOW scenario.

Implements the Phase 5.8E architecture as concrete deterministic code for Revision 5:
versioned clause templates, carried-fix revalidation, dependent-field synchronisation,
recurrence probes, separate commercial/legal/technical ledgers and the seven Phase
5.8C target checks.  Nothing here calls a model, writes a revision or promotes a
candidate.  Revision 5 is prepared as a candidate artifact only.
"""

from __future__ import annotations

import copy
import hashlib
import re
from collections.abc import Mapping, Sequence
from typing import Any

from ..models import SOWDocument
from .change_plan import (
    _protected_pro_rata_reasons,
    build_change_plan_for_run,
    validate_targeted_changes,
)
from .clause_templates import (
    AI_ACT_SOURCE_GROUPS,
    LIABILITY_CONFIRMATION_MARKER,
    TEMPLATE_REGISTRY,
    render_clause_4,
    render_clause_10,
    render_clause_14,
    render_clause_15,
    render_clause_22,
    render_clause_23,
    render_compliance_notes,
    render_data_protection_field,
    render_intellectual_property_field,
    render_liability_reference,
    render_payment_trigger_5,
    render_schedule_3,
    render_schedule_5,
    render_termination_field,
)
from .commercial_terms import total_value_intact
from .origin import (
    classify_finding_origins,
    verify_section_unchanged,
)
from .pdf_consistency import verify_pdf_consistency
from .phase58 import (
    build_phase58_change_plan,
    build_phase58_change_plan_for_run,
    compliance_notes_consistent,
)

PHASE59_RULES_VERSION = "5.9A-E-1"
CANDIDATE_REVISION = 5
CANDIDATE_DOCUMENT_REVISION = 4

EXPECTED_TOTAL_EUR = 120_000
EXPECTED_PAYMENT_AMOUNTS = (18_000, 24_000, 30_000, 18_000, 24_000, 6_000)
EXPECTED_PAYMENT_PERCENTAGES = (15.0, 20.0, 25.0, 15.0, 20.0, 5.0)
#: The reference order used by the Phase 5.7C/5.8 answer matrix.
DOCUMENTED_ANSWER_ORDER = (
    "clar-2f49050f177f1b51",
    "clar-323b50ff0748e6ea",
    "clar-9bbfd39d702b5748",
    "clar-afed73dfe80e95a5",
    "clar-ad69c1e5bea8c09c",
    "clar-80d62c766a0c9674",
    "clar-cc97f81c4a5bbb0d",
    "clar-cfe3a5c23ef78b56",
    "clar-0ebadc4b9000ef47",
)

OWNER_DECISIONS: tuple[dict[str, Any], ...] = (
    {
        "id": "OD-1",
        "title": "Sub-processors (Clause 10 + Schedule 3)",
        "category": "legal_confirmation_and_technical_fix",
        "commercial_change": False,
        "decision": (
            "No sub-processor is authorised for Customer personal-data processing at project start; until prior "
            "written Customer permission the sandbox uses synthetic data only; any sub-processor requires prior "
            "written Customer approval with legal name, location, processing purposes, data categories and "
            "authority defined; equivalent data-protection obligations flow down. No names or permissions are "
            "invented."
        ),
        "implemented_by": "clause-10-subprocessors",
        "human_gate": (
            "Customer prior written approval of each named sub-processor, with its legal name, location, purposes, "
            "data categories and authority. No approval is simulated."
        ),
    },
    {
        "id": "OD-2",
        "title": "Return/deletion (Clause 10.2(g))",
        "category": "technical_fix",
        "commercial_change": False,
        "decision": (
            "At the end of processing the Vendor returns or deletes personal data at the Customer's choice; in both "
            "cases existing copies are deleted with written confirmation, except legally required retention; the "
            "existing 30-day period is kept and Clause 23.5 is synchronised."
        ),
        "implemented_by": "clause-10-return-deletion",
        "human_gate": "",
    },
    {
        "id": "OD-3",
        "title": "AI production gate (Clause 15.6)",
        "category": "legal_confirmation_and_technical_fix",
        "commercial_change": False,
        "decision": (
            "Production use of the relevant AI functionality is prohibited until all applicable mandatory conditions "
            "are met and documentable evidence covers the risk classification, responsibility allocation, resolution "
            "of all mandatory blockers regardless of responsible party, and written Compliance Lead confirmation with "
            "a qualified legal specialist. Unknown classification or unresolved mandatory requirements keep "
            "production blocked. Synthetic demonstration is allowed without simulating real production approval."
        ),
        "implemented_by": "clause-15-ai-production-gate",
        "human_gate": (
            "AI risk classification, responsibility allocation and written Compliance Lead confirmation with "
            "qualified legal specialist involvement. Production remains blocked until then; no approval is simulated."
        ),
    },
    {
        "id": "OD-4",
        "title": "Liability caps (Clause 22, Schedule 5, REL-5)",
        "category": "commercial_confirmation_pending_and_legal_review",
        "commercial_change": False,
        "decision": (
            "The existing proposed cap amounts are kept unchanged. Until separate Customer confirmation they are "
            "marked 'TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW' and are never presented as agreed "
            "terms. Clauses 19.7 and 20.6, structured fields, appendices and the PDF are checked/synchronised. Legal "
            "review and written Customer confirmation remain mandatory and are not simulated."
        ),
        "implemented_by": "clause-22-liability-marker",
        "human_gate": (
            "Written Customer confirmation of each cap and qualified legal review. The caps remain proposed limits "
            "in this candidate; no confirmation is simulated."
        ),
    },
    {
        "id": "OD-5",
        "title": "Clause 4 — both stored clarifications",
        "category": "commercial_decision_applied_technically",
        "commercial_change": False,
        "decision": (
            "Apply clar-cc97f81c4a5bbb0d and clar-0ebadc4b9000ef47 fully, including the case where the Measurement "
            "Month close is recorded but an adoption metric is unavailable. Synchronise Clause 4 and payment trigger "
            "5; keep EUR 6,000 and all other commercial terms."
        ),
        "implemented_by": "clause-4-success-measurement",
        "human_gate": "",
    },
    {
        "id": "OD-6",
        "title": "Clause 14 + Compliance Notes",
        "category": "technical_fix_and_evidence_completeness",
        "commercial_change": False,
        "decision": (
            "Add the verified source 44eac8566c68 only after its content supports the one-month deadline and "
            "extension; remove contradictions between the text, evidence and Compliance Notes; explicitly record "
            "missing evidence and never compensate with invented or merely formal citations."
        ),
        "implemented_by": "clause-14-deadline",
        "human_gate": (
            "German works-council evidence or recorded decision under Clause 13.5 remains with the Customer; the "
            "local corpus contains no such source. AI classification remains pending story AI-1."
        ),
    },
)

LEGAL_CONFIRMATION_GATES: tuple[dict[str, Any], ...] = (
    {
        "id": "LG-1",
        "requirement": "Sub-processor authorisation",
        "status": "OPEN",
        "simulated": False,
        "owner": "Customer",
        "detail": "No sub-processor is authorised. Prior written approval, with legal name, location, purposes, data categories and authority, is required before any sub-processor handles Customer Personal Data.",
    },
    {
        "id": "LG-2",
        "requirement": "AI risk classification and production approval",
        "status": "OPEN",
        "simulated": False,
        "owner": "Customer Compliance Lead with qualified legal specialist",
        "detail": "The risk classification, responsibility allocation, blocker closure evidence and written Compliance Lead confirmation remain outstanding; production deployment stays blocked.",
    },
    {
        "id": "LG-3",
        "requirement": "Liability-cap Customer confirmation and legal review",
        "status": "OPEN",
        "simulated": False,
        "owner": "Customer and qualified legal counsel",
        "detail": "The proposed caps are marked TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW. No amount is approved until written Customer confirmation after legal review.",
    },
    {
        "id": "LG-4",
        "requirement": "German works-council evidence or recorded decision",
        "status": "OPEN",
        "simulated": False,
        "owner": "Customer",
        "detail": "Clause 13.5 requires Customer evidence of works-council consultation or a recorded decision. The local corpus contains no German works-council source; no citation was invented.",
    },
)

_ORG_NAME = re.compile(
    r"\b(?:[A-Z][A-Za-z0-9&.\-]*\s+){0,3}"
    r"(?:GmbH|Ltd\.?|Limited|Inc\.?|LLC|B\.V\.|N\.V\.|S\.A\.|AG|PLC)\b"
)
_EMAIL = re.compile(r"[\w.+-]+@[\w.-]+")
_URL = re.compile(r"https?://", re.IGNORECASE)
_EUR_AMOUNT = re.compile(r"EUR\s*(\d[\d,]*(?:\.\d+)?)")
_PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*%")
_OTHER_CURRENCY = re.compile(r"\b(?:USD|GBP|CHF)\s*\d|\s[$£¥]\s*\d")


def _clause_map(document: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(clause.get("number")): dict(clause)
        for clause in document.get("clauses") or []
        if isinstance(clause, Mapping)
    }


def _schedule_map(document: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(schedule.get("schedule")): dict(schedule)
        for schedule in document.get("schedules") or []
        if isinstance(schedule, Mapping)
    }


def _clause_body(document: Mapping[str, Any], number: str) -> str:
    return str((_clause_map(document).get(str(number)) or {}).get("body") or "")


def _fields(document: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "data_protection": str(document.get("data_protection") or ""),
        "intellectual_property": str(document.get("intellectual_property") or ""),
    }


def _sha(value: object) -> str:
    if isinstance(value, str):
        material = value
    else:
        import json

        material = json.dumps(value, sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _strings(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, Mapping):
        return [text for nested in value.values() for text in _strings(nested)]
    if isinstance(value, (list, tuple)):
        return [text for item in value for text in _strings(item)]
    return []


def _eur_amounts(value: object) -> set[int]:
    text = " ".join(_strings(value))
    return {int(match.rstrip(",").replace(",", "")) for match in _EUR_AMOUNT.findall(text)}


def _percentages(value: object) -> set[float]:
    text = " ".join(_strings(value))
    return {float(match) for match in _PERCENT.findall(text)}


def _org_names(value: object) -> set[str]:
    return set(_ORG_NAME.findall(" ".join(_strings(value))))


def _segment(body: str, start: str, end: str = "") -> str:
    begin = body.find(start)
    if begin < 0:
        return ""
    if not end:
        return body[begin:]
    finish = body.find(end, begin + len(start))
    return body[begin:finish] if finish >= 0 else body[begin:]


def build_phase59_change_plan(
    *,
    run_id: str,
    working_revision: int = 1,
    reference_revision: int = 4,
    findings: Sequence[Mapping[str, Any]] | None = None,
    phase58_plan: Mapping[str, Any] | None = None,
    base_plan: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Extend the Phase 5.8C prepared plan with the six owner decisions (no model call)."""
    if phase58_plan is None:
        phase58_plan = build_phase58_change_plan(
            run_id=run_id,
            working_revision=working_revision,
            reference_revision=reference_revision,
            findings=list(findings or []),
            base_plan=base_plan,
        )
    plan = copy.deepcopy(dict(phase58_plan))
    plan["phase"] = "5.9"
    plan["rules_version"] = PHASE59_RULES_VERSION
    plan["owner_decisions"] = [dict(item) for item in OWNER_DECISIONS]
    plan["owner_decision_ids"] = [item["id"] for item in OWNER_DECISIONS]
    plan["legal_confirmation_gates"] = [dict(item) for item in LEGAL_CONFIRMATION_GATES]
    plan["allowed_document_fields"] = sorted(
        set(plan.get("allowed_document_fields") or []) | {"compliance_notes", "data_protection"}
    )
    plan["template_registry"] = [dict(item) for item in TEMPLATE_REGISTRY]
    plan["prepared_only"] = True
    plan["applied_to_candidate"] = False
    plan["applied_to_working_revision"] = False
    forbidden = list(plan.get("forbidden_changes") or [])
    forbidden.extend(
        [
            "Do not invent a sub-processor name, location, authority, contract or permission; no sub-processor is authorised at project start.",
            "Do not approve or simulate approval of any liability cap; keep every cap marked TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW.",
            "Do not approve or simulate AI production approval; an undetermined classification or unresolved mandatory blocker keeps production blocked.",
            "Do not change any price, currency, payment amount, payment percentage, liability amount, milestone name/order, or the pro-rata methodology.",
            "Do not treat Revision 4 as accepted, audited, promoted or a working base.",
        ]
    )
    plan["forbidden_changes"] = forbidden
    digest = hashlib.sha256(
        (
            f"{run_id}|{working_revision}|{reference_revision}|{PHASE59_RULES_VERSION}|"
            f"{phase58_plan.get('plan_hash', '')}|{','.join(plan['owner_decision_ids'])}"
        ).encode()
    ).hexdigest()[:16]
    plan["plan_id"] = f"plan-{digest}"
    plan["plan_hash"] = digest
    return plan


def build_phase59_change_plan_for_run(
    run_id: str,
    *,
    working_revision: int = 1,
    reference_revision: int = 4,
    clarification_store: Any | None = None,
    run_store: Any | None = None,
    findings: Sequence[Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    phase58_plan = build_phase58_change_plan_for_run(
        run_id,
        working_revision=working_revision,
        reference_revision=reference_revision,
        clarification_store=clarification_store,
        run_store=run_store,
        findings=findings,
    )
    base_plan = build_change_plan_for_run(
        run_id,
        working_revision=working_revision,
        clarification_store=clarification_store,
        run_store=run_store,
        findings=[],
    )
    return build_phase59_change_plan(
        run_id=run_id,
        working_revision=working_revision,
        reference_revision=reference_revision,
        findings=list(findings or []),
        phase58_plan=phase58_plan,
        base_plan=base_plan,
    )


CARRIED_ANSWER_CLAUSES = ("2", "3", "4", "6", "13", "14", "19", "20", "23")
CARRIED_CITATION_CLAUSES = ("15", "18")
CARRIED_STRUCTURED_FIELDS = ("acceptance_process", "intellectual_property", "termination")


def _copy_clause_surface(
    candidate: dict[str, Any],
    reference: Mapping[str, Any],
    number: str,
    *,
    citations_only: bool = False,
) -> None:
    target = next(
        (clause for clause in candidate.get("clauses") or [] if str(clause.get("number")) == str(number)),
        None,
    )
    source = next(
        (clause for clause in reference.get("clauses") or [] if str(clause.get("number")) == str(number)),
        None,
    )
    if target is None or source is None:
        raise ValueError(f"clause {number} is missing from parent or reference")
    if citations_only:
        target["citations"] = list(source.get("citations") or [])
    else:
        target["body"] = str(source.get("body") or "")
        target["citations"] = list(source.get("citations") or [])


def build_revision5_stage_a(
    parent_document: Mapping[str, Any],
    reference_document: Mapping[str, Any],
) -> dict[str, Any]:
    """Carry the answer-driven Revision 4 edits onto the working Revision 1.

    Only surfaces authorised by the nine stored answers are carried.  The rejected
    Revision 4 liability/data-protection text is not carried; those owner-decision
    templates are applied in stage B.  A citation-only change to clauses 15 and 18
    is carried with revalidation against the retrieved evidence.
    """
    candidate = copy.deepcopy(dict(parent_document))
    for number in CARRIED_ANSWER_CLAUSES:
        _copy_clause_surface(candidate, reference_document, number)
    for number in CARRIED_CITATION_CLAUSES:
        _copy_clause_surface(candidate, reference_document, number, citations_only=True)
    for field in CARRIED_STRUCTURED_FIELDS:
        if field in reference_document:
            candidate[field] = str(reference_document[field])
    parent_payments = list(candidate.get("payment_schedule") or [])
    reference_payments = list(reference_document.get("payment_schedule") or [])
    for index, payment in enumerate(parent_payments):
        if index < len(reference_payments) and isinstance(payment, dict):
            payment["trigger"] = str(reference_payments[index].get("trigger") or "")
    candidate["retrieved_evidence_ids"] = list(reference_document.get("retrieved_evidence_ids") or [])
    candidate["revision"] = int(reference_document.get("revision") or 3) + 1
    return candidate


def build_revision5_document(
    parent_document: Mapping[str, Any],
    reference_document: Mapping[str, Any],
    *,
    ai_groups: Sequence[Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Stage B: apply the six owner decisions deterministically to the stage-A document."""
    candidate = build_revision5_stage_a(parent_document, reference_document)
    clauses = {
        str(clause.get("number")): clause
        for clause in candidate.get("clauses") or []
        if isinstance(clause, dict)
    }
    clauses["4"]["body"] = render_clause_4()
    clauses["10"]["body"] = render_clause_10(str(clauses["10"].get("body") or ""))
    clauses["14"]["body"] = render_clause_14(str(clauses["14"].get("body") or ""))
    citations_14 = [str(item) for item in (clauses["14"].get("citations") or [])]
    if "44eac8566c68" not in citations_14:
        citations_14.append("44eac8566c68")
    clauses["14"]["citations"] = citations_14
    clauses["15"]["body"] = render_clause_15(str(clauses["15"].get("body") or ""))
    clauses["19"]["body"] = render_liability_reference(
        str(clauses["19"].get("body") or ""), template="clause-19-liability-reference"
    )
    clauses["20"]["body"] = render_liability_reference(
        str(clauses["20"].get("body") or ""), template="clause-20-liability-reference"
    )
    clauses["22"]["body"] = render_clause_22(str(clauses["22"].get("body") or ""))
    clauses["23"]["body"] = render_clause_23(str(clauses["23"].get("body") or ""))
    for index, schedule in enumerate(candidate.get("schedules") or []):
        if not isinstance(schedule, dict):
            continue
        identifier = str(schedule.get("schedule") or "")
        if identifier == "3":
            candidate["schedules"][index] = render_schedule_3(schedule)
        elif identifier == "5":
            candidate["schedules"][index] = render_schedule_5(schedule)
    candidate["data_protection"] = render_data_protection_field(candidate.get("data_protection") or "")
    candidate["intellectual_property"] = render_intellectual_property_field(candidate.get("intellectual_property") or "")
    candidate["termination"] = render_termination_field(candidate.get("termination") or "")
    payments = list(candidate.get("payment_schedule") or [])
    if len(payments) >= 6 and isinstance(payments[5], dict):
        payments[5]["trigger"] = render_payment_trigger_5()
    candidate["payment_schedule"] = payments
    evidence_ids = [str(item) for item in candidate.get("retrieved_evidence_ids") or []]
    groups = list(ai_groups or AI_ACT_SOURCE_GROUPS)
    for group in groups:
        for source_id in group.get("ids") or []:
            if str(source_id) not in evidence_ids:
                evidence_ids.append(str(source_id))
    candidate["retrieved_evidence_ids"] = evidence_ids
    candidate["compliance_notes"] = render_compliance_notes(candidate, ai_groups=groups)
    candidate["revision"] = CANDIDATE_DOCUMENT_REVISION
    return candidate


def validate_phase59_targets(
    parent_document: Mapping[str, Any],
    candidate_document: Mapping[str, Any],
) -> dict[str, Any]:
    """Explicit checks for the seven Phase 5.8C targets as implemented in Phase 5.9."""
    clauses = _clause_map(candidate_document)
    schedules = _schedule_map(candidate_document)
    parent_clauses = _clause_map(parent_document)
    body4 = str((clauses.get("4") or {}).get("body") or "")
    body10 = str((clauses.get("10") or {}).get("body") or "")
    body14 = str((clauses.get("14") or {}).get("body") or "")
    body15 = str((clauses.get("15") or {}).get("body") or "")
    body19 = str((clauses.get("19") or {}).get("body") or "")
    body20 = str((clauses.get("20") or {}).get("body") or "")
    body22 = str((clauses.get("22") or {}).get("body") or "")
    body23 = str((clauses.get("23") or {}).get("body") or "")
    trigger5 = ""
    payments = list(candidate_document.get("payment_schedule") or [])
    if len(payments) >= 6 and isinstance(payments[5], dict):
        trigger5 = str(payments[5].get("trigger") or "")
    schedule3 = schedules.get("3") or {}
    schedule5 = schedules.get("5") or {}
    data_protection = str(candidate_document.get("data_protection") or "")
    intellectual_property = str(candidate_document.get("intellectual_property") or "")
    termination_field = str(candidate_document.get("termination") or "")

    def has(text: str, phrases: Sequence[str]) -> bool:
        lowered = text.lower()
        return all(phrase.lower() in lowered for phrase in phrases)

    targets: list[dict[str, Any]] = []
    targets.append(
        {
            "target_id": "P58-01",
            "purpose": "Clause 4 — both stored clarifications and the corresponding payment trigger",
            "ok": has(
                body4,
                (
                    "close_completed_at is recorded",
                    "adoption metrics remain unavailable",
                    "within 5 business days",
                    "20th business day",
                    "customer dependency",
                    "vendor failure",
                    "shared responsibility",
                    "external dependency",
                    "unresolved cause",
                    "EUR 6,000",
                    "does not automatically extend the reporting deadline",
                ),
            )
            and has(
                trigger5,
                (
                    "success measurement report",
                    "clause 4.6",
                    "not conditional on achieving the 40% or 150-of-200 targets",
                ),
            ),
        }
    )
    targets.append(
        {
            "target_id": "P58-02",
            "purpose": "Clause 10 return/deletion, synchronised with Clause 23.5 and the termination summary",
            "ok": has(
                _segment(body10, "(g) at the end of the services", "(h) make available"),
                (
                    "existing copies",
                    "delete",
                    "30 days",
                    "certify the deletion in writing",
                    "retention required by union or member state law",
                ),
            )
            and has(body23, ("delete any existing copies", "certify the deletion in writing"))
            and has(termination_field, ("deletes any existing copies", "certifies the deletion in writing")),
        }
    )
    candidate_subprocessor_text = " ".join(
        [
            _segment(body10, "10.3 Sub-processors.", "10.4 "),
            str(schedule3.get("sub_processors") or ""),
            data_protection,
        ]
    )
    parent_subprocessor_text = " ".join(
        [
            _segment(str((parent_clauses.get("10") or {}).get("body") or ""), "10.3 Sub-processors.", "10.4 "),
            str((_schedule_map(parent_document).get("3") or {}).get("sub_processors") or ""),
            str(parent_document.get("data_protection") or ""),
        ]
    )
    no_invented_subprocessor = (
        _org_names(candidate_subprocessor_text) - _org_names(parent_subprocessor_text) == set()
        and not _EMAIL.search(candidate_subprocessor_text)
        and not _URL.search(candidate_subprocessor_text)
    )
    targets.append(
        {
            "target_id": "P58-03",
            "purpose": "Clause 10 and Schedule 3 — sub-processor obligations without invented names/authorities",
            "ok": has(
                candidate_subprocessor_text,
                (
                    "no sub-processor is authorised",
                    "prior written",
                    "legal name",
                    "location",
                    "processing purposes",
                    "data categories",
                    "authority",
                    "equivalent",
                    "synthetic data only",
                ),
            )
            and no_invented_subprocessor,
        }
    )
    retrieved = {str(item) for item in candidate_document.get("retrieved_evidence_ids") or []}
    targets.append(
        {
            "target_id": "P58-04",
            "purpose": "Clause 14 — verified source for the one-month deadline and extension",
            "ok": "44eac8566c68" in retrieved
            and "44eac8566c68" in [str(item) for item in (clauses.get("14") or {}).get("citations") or []]
            and has(
                body14,
                ("one-month response deadline", "two further months", "notice to the data subject"),
            ),
        }
    )
    targets.append(
        {
            "target_id": "P58-05",
            "purpose": "Clause 15.6 — production gate for the AI functionality",
            "ok": has(
                _segment(body15, "15.6 ", "15.7 "),
                (
                    "all applicable mandatory conditions",
                    "risk classification",
                    "responsibility",
                    "customer and the vendor",
                    "regardless",
                    "qualified legal specialist",
                    "compliance lead",
                    "not be enabled in production",
                    "undetermined",
                    "synthetic demonstration",
                ),
            )
            and "until the Customer Compliance Lead confirms in writing that all gaps assigned to the Customer are closed"
            not in body15,
        }
    )
    parent_schedule5 = _schedule_map(parent_document).get("5") or {}
    liability_amounts_ok = (
        _eur_amounts(body22) == _eur_amounts(str((parent_clauses.get("22") or {}).get("body") or ""))
        and all(
            schedule5.get(key) == parent_schedule5.get(key)
            for key in (
                "general_cap_eur",
                "data_protection_and_transfer_cap_eur",
                "confidentiality_and_ip_cap_eur",
            )
        )
    )
    targets.append(
        {
            "target_id": "P58-06",
            "purpose": "Clause 22 and Schedule 5 — unconfirmed liability limits and legal review",
            "ok": LIABILITY_CONFIRMATION_MARKER in body22
            and "qualified legal counsel" in body22.lower()
            and LIABILITY_CONFIRMATION_MARKER in str(schedule5.get("confirmation_status") or "")
            and "qualified legal counsel" in str(schedule5.get("legal_review_note") or "").lower()
            and LIABILITY_CONFIRMATION_MARKER in body19
            and LIABILITY_CONFIRMATION_MARKER in body20
            and LIABILITY_CONFIRMATION_MARKER in data_protection
            and LIABILITY_CONFIRMATION_MARKER in intellectual_property
            and liability_amounts_ok,
        }
    )
    notes = [str(note) for note in candidate_document.get("compliance_notes") or []]
    ai_notes = [note for note in notes if note.startswith("EU AI Act flag:")]
    targets.append(
        {
            "target_id": "P58-07",
            "purpose": "Compliance notes — synchronised with actually found sources",
            "ok": compliance_notes_consistent(candidate_document) == []
            and bool(ai_notes)
            and all("Clause 15 cites 259c8c06b6f5" in note for note in ai_notes)
            and all("works-council" in note.lower() for note in ai_notes)
            and not any(
                "clause 15 has no citation" in note.lower() or "no eu ai act passage" in note.lower()
                for note in notes
            ),
        }
    )
    return {
        "rules_version": PHASE59_RULES_VERSION,
        "ok": all(item["ok"] for item in targets),
        "targets": targets,
    }


def recurrence_control_report(candidate_document: Mapping[str, Any]) -> dict[str, Any]:
    """Requirement-level probes for defects already resolved in the parent audit.

    These are not new acceptance rules: they are regression probes that keep a
    previously removed requirement from silently returning under new wording.
    """
    clauses = _clause_map(candidate_document)
    body2 = str((clauses.get("2") or {}).get("body") or "")
    body3 = str((clauses.get("3") or {}).get("body") or "")
    body6 = str((clauses.get("6") or {}).get("body") or "")
    body13 = str((clauses.get("13") or {}).get("body") or "")
    body14 = str((clauses.get("14") or {}).get("body") or "")
    body15 = str((clauses.get("15") or {}).get("body") or "")
    body19 = str((clauses.get("19") or {}).get("body") or "")
    body20 = str((clauses.get("20") or {}).get("body") or "")
    body22 = str((clauses.get("22") or {}).get("body") or "")
    probes = [
        {
            "requirement": "R1 — completion and acceptance separated; M3/M5 criteria not conflicting",
            "ok": "Completion and acceptance are separate events" in body3
            and "agreed material acceptance criteria" in body3,
            "detail": "Clause 3 carries the completion/acceptance separation.",
        },
        {
            "requirement": "R2 — per-milestone acceptance; business use is not acceptance",
            "ok": "Acceptance shall be assessed separately for each milestone" in body6
            and "Business use of any one deliverable" not in body6
            and "business use of an individual deliverable shall not" in body6,
            "detail": "Clause 6 keeps the customer's per-milestone decision and rejects acceptance by use.",
        },
        {
            "requirement": "R3 — employee identification prohibition reconciled with the GDPR access workflow",
            "ok": "13.8 GDPR compliance workflow" in body13
            and "restricted GDPR compliance workflow" in body13
            and "13.8" in body2,
            "detail": "Clause 13.8 keeps the restricted access workflow; Clause 2.2 carves it out.",
        },
        {
            "requirement": "R4 — bespoke foreground IP rights with an assignment/rights-of-use fallback",
            "ok": "exclusive, worldwide rights of use" in body20
            and "outright assignment" in body20.lower(),
            "detail": "Clause 20.2 keeps the exclusive rights and the assignment fallback.",
        },
        {
            "requirement": "R5 (partially resolved) — DPO/Compliance Lead approvals recorded; liability element remains open",
            "ok": "Customer DPO's written approval" in body14
            and "Customer Compliance Lead's sign-off decision" in body15
            and LIABILITY_CONFIRMATION_MARKER in body22,
            "detail": "Approval elements remain; the unconfirmed-cap element is still expressly open at Clause 22/Schedule 5, so REL-5 is not treated as resolved.",
            "open": True,
        },
        {
            "requirement": "R6 — Confidential Information defined by nature/circumstances",
            "ok": "'Confidential Information' means" in body19
            and "regardless of whether it is marked" in body19,
            "detail": "Clause 19.1 keeps the definition and exclusions.",
        },
    ]
    return {
        "rules_version": PHASE59_RULES_VERSION,
        "ok": all(item["ok"] for item in probes),
        "probes": probes,
        "resolved_requirements_checked": len(probes),
        "requirement_identity_note": (
            "REL-5 is intentionally represented as partially resolved; recurrence control must not mark the "
            "unconfirmed liability-cap element resolved."
        ),
    }


def _schedule1(document: Mapping[str, Any]) -> dict[str, Any]:
    return _schedule_map(document).get("1") or {}


def _payment_amount_from_name(name: str) -> int | None:
    match = re.search(r"EUR\s*(\d[\d,]*)", str(name or ""))
    if not match:
        return None
    return int(match.group(1).replace(",", ""))


def _non_trigger_payment_fields_changed(
    before: Sequence[Mapping[str, Any]], after: Sequence[Mapping[str, Any]]
) -> list[str]:
    reasons: list[str] = []
    if len(before) != len(after):
        reasons.append("payment count changed")
        return reasons
    for index, (old, new) in enumerate(zip(before, after, strict=False)):
        if not isinstance(old, Mapping) or not isinstance(new, Mapping):
            reasons.append(f"payment {index} shape changed")
            continue
        changed = sorted(key for key in (set(old) | set(new)) - {"trigger"} if old.get(key) != new.get(key))
        if changed:
            reasons.append(f"payment {index} changed non-trigger fields: {', '.join(changed)}")
    return reasons


def commercial_integrity_report(
    parent_document: Mapping[str, Any], candidate_document: Mapping[str, Any]
) -> dict[str, Any]:
    """Explicit C3 commercial checks independent of the null ``total_value_usd`` field."""
    checks: list[dict[str, Any]] = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    payments = list(candidate_document.get("payment_schedule") or [])
    parent_payments = list(parent_document.get("payment_schedule") or [])
    schedule1 = _schedule1(candidate_document)
    milestones = [item for item in schedule1.get("milestones") or [] if isinstance(item, Mapping)]
    post_delivery = schedule1.get("post_delivery") if isinstance(schedule1.get("post_delivery"), Mapping) else {}
    schedule_amounts = [item.get("amount_eur") for item in milestones] + [
        post_delivery.get("amount_eur") if post_delivery else None
    ]
    schedule_percentages = [item.get("payment_percentage") for item in milestones] + [
        post_delivery.get("payment_percentage") if post_delivery else None
    ]
    name_amounts = [_payment_amount_from_name(payment.get("name") or "") for payment in payments]
    percentages = [payment.get("percentage") for payment in payments]

    check(
        "six_payments",
        len(payments) == 6
        and [float(item) for item in percentages] == list(EXPECTED_PAYMENT_PERCENTAGES)
        and [int(item) for item in name_amounts if item is not None] == list(EXPECTED_PAYMENT_AMOUNTS),
        f"count={len(payments)}; percentages={percentages}; amounts-from-names={name_amounts}",
    )
    check(
        "percentages_sum_100",
        sum(float(item) for item in percentages) == 100.0,
        f"sum={sum(float(item) for item in percentages)}",
    )
    check(
        "total_value_eur_120000",
        int(schedule1.get("total_eur") or 0) == EXPECTED_TOTAL_EUR
        and sum(int(item) for item in schedule_amounts if item is not None) == EXPECTED_TOTAL_EUR
        and sum(int(item) for item in name_amounts if item is not None) == EXPECTED_TOTAL_EUR,
        f"Schedule 1 total_eur={schedule1.get('total_eur')}; schedule amounts={schedule_amounts}; name amounts={name_amounts}",
    )
    check(
        "schedule1_amounts_and_percentages_match_payments",
        [int(item) for item in schedule_amounts if item is not None] == list(EXPECTED_PAYMENT_AMOUNTS)
        and [float(item) for item in schedule_percentages if item is not None]
        == list(EXPECTED_PAYMENT_PERCENTAGES)
        and [int(item) for item in name_amounts if item is not None] == list(EXPECTED_PAYMENT_AMOUNTS),
        f"schedule amounts={schedule_amounts}; schedule percentages={schedule_percentages}",
    )
    check(
        "amounts_equal_percentage_of_total",
        all(
            int(amount) == round(EXPECTED_TOTAL_EUR * float(percentage) / 100.0)
            for amount, percentage in zip(name_amounts, percentages, strict=False)
            if amount is not None and percentage is not None
        ),
        f"pairs={list(zip(name_amounts, percentages, strict=False))}",
    )
    check(
        "payment_names_and_order_preserved",
        [payment.get("name") for payment in payments] == [payment.get("name") for payment in parent_payments],
        "payment names and order are identical to Revision 1",
    )
    non_trigger = _non_trigger_payment_fields_changed(parent_payments, payments)
    check(
        "payment_non_trigger_fields_preserved",
        not non_trigger,
        "all non-trigger payment fields byte-identical" if not non_trigger else "; ".join(non_trigger),
    )
    check(
        "payment_trigger_mechanics_present",
        all("Acceptance of M" in str(payment.get("trigger") or "") for payment in payments[:5])
        and "Clause 4.6" in str(payments[5].get("trigger") or "")
        and "not conditional on achieving the 40% or 150-of-200 targets"
        in str(payments[5].get("trigger") or "")
        and not any("Business use of any one deliverable" in str(payment.get("trigger") or "") for payment in payments),
        "M1–M5 triggers remain acceptance-bound; the report trigger remains Clause 4/4.6-bound",
    )
    candidate_body = " ".join(str(value) for value in candidate_document.values())
    check(
        "clause_7_total_value",
        "EUR 120,000" in _clause_body(candidate_document, "7")
        and "EUR 120,000" in str(candidate_document.get("executive_summary") or ""),
        "Clause 7.1 and the executive summary state EUR 120,000",
    )
    caps_ok = all(
        _schedule_map(candidate_document).get("5", {}).get(key) == _schedule_map(parent_document).get("5", {}).get(key)
        for key in (
            "general_cap_eur",
            "data_protection_and_transfer_cap_eur",
            "confidentiality_and_ip_cap_eur",
        )
    )
    check("liability_caps_unchanged", caps_ok, "Schedule 5 cap values are unchanged from Revision 1")
    check(
        "clause_22_liability_amounts_unchanged",
        _eur_amounts(_clause_body(candidate_document, "22")) == _eur_amounts(_clause_body(parent_document, "22")),
        "Clause 22 monetary figures unchanged",
    )
    check(
        "service_credit_amounts_unchanged",
        _eur_amounts(_clause_body(candidate_document, "18")) == _eur_amounts(_clause_body(parent_document, "18"))
        and _eur_amounts(_schedule_map(candidate_document).get("4") or {})
        == _eur_amounts(_schedule_map(parent_document).get("4") or {}),
        "Clause 18.8 and Schedule 4 service-credit amounts unchanged",
    )
    check(
        "currency_eur_only",
        not _OTHER_CURRENCY.search(candidate_body)
        and candidate_document.get("currency", "<absent>") == parent_document.get("currency", "<absent>"),
        "no non-EUR monetary amount; currency field unchanged/absent",
    )
    check(
        "distinct_eur_amounts_unchanged",
        _eur_amounts(parent_document) == _eur_amounts(candidate_document),
        f"parent={sorted(_eur_amounts(parent_document))}; candidate={sorted(_eur_amounts(candidate_document))}",
    )
    check(
        "distinct_percentages_unchanged",
        _percentages(parent_document) == _percentages(candidate_document),
        f"parent={sorted(_percentages(parent_document))}; candidate={sorted(_percentages(candidate_document))}",
    )
    pro_rata = _protected_pro_rata_reasons(parent_document, candidate_document)
    check(
        "pro_rata_methodology_preserved",
        not pro_rata,
        "Clause 23 pro-rata basis and 15-Business-Day notice preserved" if not pro_rata else "; ".join(pro_rata),
    )
    check(
        "amount_usd_remains_null",
        all(payment.get("amount_usd") is None for payment in payments),
        "amount_usd fields remain null; EUR amounts are checked from Schedule 1 and payment names",
    )
    check(
        "total_value_usd_schema_field_unchanged",
        total_value_intact(dict(parent_document), dict(candidate_document)),
        "the null total_value_usd field is unchanged; this is a schema check, not evidence of the EUR 120,000 value",
    )
    return {
        "ok": all(item["ok"] for item in checks),
        "checks": checks,
        "expected_total_eur": EXPECTED_TOTAL_EUR,
        "expected_payment_amounts": list(EXPECTED_PAYMENT_AMOUNTS),
        "expected_payment_percentages": list(EXPECTED_PAYMENT_PERCENTAGES),
        "observed_payment_amounts": name_amounts,
        "observed_payment_percentages": percentages,
        "schedule1_total_eur": schedule1.get("total_eur"),
        "total_value_usd": candidate_document.get("total_value_usd"),
        "total_value_usd_is_evidence": False,
        "total_value_eur_evidence": (
            f"Schedule 1 total_eur={schedule1.get('total_eur')} and six payment amounts sum to "
            f"{sum(int(item) for item in name_amounts if item is not None)} EUR"
        ),
    }


def _answer_ids_for_clause(plan: Mapping[str, Any], clause: str) -> list[str]:
    ids: list[str] = []
    for change in plan.get("clarification_changes") or []:
        if clause in [str(item) for item in change.get("allowed_clauses") or []]:
            for record in change.get("answers") or []:
                question_id = str(record.get("question_id") or "")
                if question_id and question_id not in ids:
                    ids.append(question_id)
    return ids


def build_carried_fix_ledger(
    parent_document: Mapping[str, Any],
    stage_a_document: Mapping[str, Any],
    reference_document: Mapping[str, Any],
    base_plan: Mapping[str, Any],
    base_validation: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """A ledger of every Revision 4 edit carried onto Revision 1, with revalidation."""
    validation_ok = bool((base_validation or {}).get("ok"))
    entries: list[dict[str, Any]] = []
    parent_clauses = _clause_map(parent_document)
    stage_clauses = _clause_map(stage_a_document)
    for number in sorted(set(parent_clauses) | set(stage_clauses), key=lambda item: (len(item), item)):
        old = parent_clauses.get(number) or {}
        new = stage_clauses.get(number) or {}
        if old.get("body") == new.get("body") and old.get("citations") == new.get("citations"):
            continue
        citations_only = old.get("body") == new.get("body") and old.get("citations") != new.get("citations")
        answer_ids = _answer_ids_for_clause(base_plan, number)
        authority = (
            "Phase 5.7 accepted citation repair; source validated against retrieved corpus"
            if citations_only and not answer_ids
            else "stored customer answers: " + (", ".join(answer_ids) if answer_ids else "none")
        )
        entries.append(
            {
                "fix_id": f"CARRY-CLAUSE-{number}",
                "surface": f"clause {number}",
                "source_revision": 4,
                "source_surface_sha256": _sha(
                    {
                        "body": (next((c for c in reference_document.get("clauses") or [] if str(c.get("number")) == number), {}) or {}).get("body"),
                        "citations": (next((c for c in reference_document.get("clauses") or [] if str(c.get("number")) == number), {}) or {}).get("citations"),
                    }
                ),
                "before_sha256": _sha({"body": old.get("body"), "citations": old.get("citations")}),
                "after_sha256": _sha({"body": new.get("body"), "citations": new.get("citations")}),
                "authorized_by": authority,
                "citation_only": citations_only,
                "revalidated": validation_ok,
                "revalidation": "targeted change validation against the stored-answer plan",
            }
        )
    for field in CARRIED_STRUCTURED_FIELDS:
        if parent_document.get(field) == stage_a_document.get(field):
            continue
        answer_ids: list[str] = []
        for change in base_plan.get("clarification_changes") or []:
            if field in [str(item) for item in change.get("allowed_fields") or []]:
                for record in change.get("answers") or []:
                    question_id = str(record.get("question_id") or "")
                    if question_id and question_id not in answer_ids:
                        answer_ids.append(question_id)
        entries.append(
            {
                "fix_id": f"CARRY-FIELD-{field}",
                "surface": field,
                "source_revision": 4,
                "before_sha256": _sha(str(parent_document.get(field) or "")),
                "after_sha256": _sha(str(stage_a_document.get(field) or "")),
                "authorized_by": "stored customer answers: " + (", ".join(answer_ids) if answer_ids else "none"),
                "citation_only": False,
                "revalidated": validation_ok,
                "revalidation": "targeted change validation against the stored-answer plan",
            }
        )
    parent_payments = list(parent_document.get("payment_schedule") or [])
    stage_payments = list(stage_a_document.get("payment_schedule") or [])
    changed_indices = [
        index
        for index, (old, new) in enumerate(zip(parent_payments, stage_payments, strict=False))
        if isinstance(old, Mapping) and isinstance(new, Mapping) and old.get("trigger") != new.get("trigger")
    ]
    if changed_indices:
        trigger_answers: list[str] = []
        for change in base_plan.get("clarification_changes") or []:
            if "payment_schedule[*].trigger" in [str(item) for item in change.get("allowed_fields") or []]:
                for record in change.get("answers") or []:
                    question_id = str(record.get("question_id") or "")
                    if question_id and question_id not in trigger_answers:
                        trigger_answers.append(question_id)
        entries.append(
            {
                "fix_id": "CARRY-PAYMENT-TRIGGERS",
                "surface": "payment_schedule trigger text (indices " + ", ".join(str(i) for i in changed_indices) + ")",
                "source_revision": 4,
                "before_sha256": _sha([item.get("trigger") for item in parent_payments]),
                "after_sha256": _sha([item.get("trigger") for item in stage_payments]),
                "authorized_by": "stored customer answers: " + (", ".join(trigger_answers) if trigger_answers else "none"),
                "citation_only": False,
                "revalidated": validation_ok,
                "revalidation": "targeted change validation against the stored-answer plan",
            }
        )
    return entries


def build_owner_decision_ledger() -> list[dict[str, Any]]:
    return [
        {
            **dict(decision),
            "authority": "owner decision recorded in phase5.9-owner-decisions.md (synthetic demo policy)",
            "applied": True,
            "llm_used": False,
            "commercial_change": False,
            "verification": "phase59 target checks and deterministic candidate validation",
        }
        for decision in OWNER_DECISIONS
    ]


def build_commercial_decision_ledger(base_plan: Mapping[str, Any]) -> dict[str, Any]:
    answers = []
    records = list(base_plan.get("answers") or [])
    records.sort(
        key=lambda record: (
            DOCUMENTED_ANSWER_ORDER.index(str(record.get("question_id") or ""))
            if str(record.get("question_id") or "") in DOCUMENTED_ANSWER_ORDER
            else len(DOCUMENTED_ANSWER_ORDER),
            str(record.get("answered_at") or ""),
        )
    )
    for reference_index, record in enumerate(records, start=1):
        answers.append(
            {
                "reference_index": reference_index,
                "question_id": record.get("question_id"),
                "request_id": record.get("request_id"),
                "location": record.get("location"),
                "status": record.get("status"),
                "answer_sha256": record.get("answer_sha256"),
                "answer_excerpt": record.get("answer_excerpt"),
                "source_revision": record.get("source_revision"),
                "allowed_clauses": record.get("allowed_clauses"),
                "allowed_schedules": record.get("allowed_schedules"),
                "allowed_fields": record.get("allowed_fields"),
                "authority": "stored customer answer (verbatim)",
                "applied": True,
            }
        )
    return {
        "source": "data/clarifications.db (read-only)",
        "answer_count": len(answers),
        "answers": answers,
        "pending_commercial_confirmations": [
            {
                "id": "CC-1",
                "requirement": "Liability caps Customer confirmation",
                "status": "OPEN",
                "simulated": False,
                "detail": "The existing proposed caps are marked TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW and are not agreed terms.",
            }
        ],
    }


def build_technical_fix_ledger() -> list[dict[str, Any]]:
    return [
        {
            **dict(entry),
            "applied": True,
            "llm_used": False,
            "deterministic": True,
        }
        for entry in TEMPLATE_REGISTRY
    ]


def build_legal_confirmation_ledger() -> list[dict[str, Any]]:
    return [dict(gate) for gate in LEGAL_CONFIRMATION_GATES]


def build_c1_report(
    *,
    parent_document: Mapping[str, Any],
    reference_document: Mapping[str, Any],
    parent_findings: Sequence[Mapping[str, Any]],
    reference_findings: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    classification = classify_finding_origins(
        parent_document=parent_document,
        candidate_document=reference_document,
        parent_findings=parent_findings,
        candidate_findings=reference_findings,
    )
    section_identity = {
        "10.2(g)": verify_section_unchanged(
            parent_document,
            reference_document,
            clause_number="10",
            segment_start="(g) at the end of the services",
            segment_end="(h) make available",
        ),
        "22": verify_section_unchanged(parent_document, reference_document, clause_number="22"),
    }
    parent_s5 = _schedule_map(parent_document).get("5") or {}
    reference_s5 = _schedule_map(reference_document).get("5") or {}
    section_identity["Schedule 5"] = {
        "identical": bool(parent_s5) and parent_s5 == reference_s5,
        "parent_sha256": _sha(parent_s5),
        "candidate_sha256": _sha(reference_s5),
    }
    return {
        **classification,
        "section_identity_revision_1_vs_4": section_identity,
        "clause_10_2g_identical": bool(section_identity["10.2(g)"]["identical"]),
        "clause_22_identical": bool(section_identity["22"]["identical"]),
    }


def changed_surfaces_report(
    parent: Mapping[str, Any], candidate: Mapping[str, Any]
) -> dict[str, Any]:
    """List the surfaces that differ between the parent and the prepared candidate."""
    parent_clauses = _clause_map(parent)
    candidate_clauses = _clause_map(candidate)
    clauses: list[str] = []
    citations: list[str] = []
    for number in sorted(set(parent_clauses) | set(candidate_clauses), key=lambda item: (len(item), item)):
        old = parent_clauses.get(number) or {}
        new = candidate_clauses.get(number) or {}
        if old.get("body") != new.get("body"):
            clauses.append(number)
        if list(old.get("citations") or []) != list(new.get("citations") or []):
            citations.append(number)
    fields = [
        name
        for name in (
            "acceptance_process",
            "change_control",
            "data_protection",
            "intellectual_property",
            "termination",
            "executive_summary",
            "governing_law",
        )
        if parent.get(name) != candidate.get(name)
    ]
    triggers = [
        index
        for index, (old, new) in enumerate(
            zip(parent.get("payment_schedule") or [], candidate.get("payment_schedule") or [], strict=False)
        )
        if isinstance(old, Mapping) and isinstance(new, Mapping) and old.get("trigger") != new.get("trigger")
    ]
    schedules = [
        str(schedule.get("schedule"))
        for schedule in candidate.get("schedules") or []
        if isinstance(schedule, Mapping)
        and schedule != (_schedule_map(parent).get(str(schedule.get("schedule"))) or {})
    ]
    notes = [
        index
        for index, (old, new) in enumerate(
            zip(parent.get("compliance_notes") or [], candidate.get("compliance_notes") or [], strict=False)
        )
        if old != new
    ]
    added_evidence = [
        str(item)
        for item in candidate.get("retrieved_evidence_ids") or []
        if str(item) not in {str(value) for value in parent.get("retrieved_evidence_ids") or []}
    ]
    return {
        "clauses": clauses,
        "citation_clauses": citations,
        "structured_fields": fields,
        "payment_triggers": triggers,
        "schedules": schedules,
        "compliance_notes": notes,
        "added_evidence_ids": added_evidence,
    }


def prepare_revision5_candidate(
    *,
    run_id: str,
    parent_document: Mapping[str, Any],
    reference_document: Mapping[str, Any],
    base_plan: Mapping[str, Any],
    phase59_plan: Mapping[str, Any],
    base_evidence_block: str = "",
    final_evidence_block: str = "",
    parent_findings: Sequence[Mapping[str, Any]] = (),
    reference_findings: Sequence[Mapping[str, Any]] = (),
    ai_groups: Sequence[Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build and validate the Revision 5 candidate without touching any store."""
    stage_a = build_revision5_stage_a(parent_document, reference_document)
    candidate = build_revision5_document(parent_document, reference_document, ai_groups=ai_groups)
    base_validation = validate_targeted_changes(
        dict(parent_document), stage_a, dict(base_plan), evidence=base_evidence_block
    )
    phase59_validation = validate_targeted_changes(
        dict(parent_document), candidate, dict(phase59_plan), evidence=final_evidence_block
    )
    model_validation: dict[str, Any]
    try:
        SOWDocument.model_validate(candidate)
        model_validation = {"ok": True, "errors": []}
    except Exception as exc:  # pragma: no cover - surfaced in the artifact/report
        model_validation = {"ok": False, "errors": [str(exc)]}
    targets = validate_phase59_targets(parent_document, candidate)
    commercial = commercial_integrity_report(parent_document, candidate)
    recurrence = recurrence_control_report(candidate)
    carried = build_carried_fix_ledger(
        parent_document, stage_a, reference_document, base_plan, base_validation
    )
    c1 = build_c1_report(
        parent_document=parent_document,
        reference_document=reference_document,
        parent_findings=parent_findings,
        reference_findings=reference_findings,
    )
    artifact = {
        "phase": "5.9",
        "rules_version": PHASE59_RULES_VERSION,
        "run_id": run_id,
        "candidate_revision": CANDIDATE_REVISION,
        "document_revision_field": CANDIDATE_DOCUMENT_REVISION,
        "base_working_revision": 1,
        "reference_candidate_revision": 4,
        "status": "candidate_only_not_audited",
        "candidate_only": True,
        "audited": False,
        "accepted": False,
        "promoted": False,
        "revision4_remains_rejected": True,
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
        "llm_calls": 0,
        "live_calls": 0,
        "network_calls": 0,
        "spend_usd": 0.0,
        "plan": {
            "plan_id": phase59_plan.get("plan_id"),
            "plan_hash": phase59_plan.get("plan_hash"),
            "rules_version": phase59_plan.get("rules_version"),
            "allowed_clauses": phase59_plan.get("allowed_clauses"),
            "allowed_schedules": phase59_plan.get("allowed_schedules"),
            "allowed_document_fields": phase59_plan.get("allowed_document_fields"),
            "technical_target_ids": phase59_plan.get("technical_target_ids"),
            "owner_decision_ids": phase59_plan.get("owner_decision_ids"),
        },
        "document": candidate,
        "document_sha256": _sha(candidate),
        "changed_surfaces": changed_surfaces_report(parent_document, candidate),
        "stage_a_document_sha256": _sha(stage_a),
        "validations": {
            "carried_fix_revalidation": base_validation,
            "phase59_targeted_validation": phase59_validation,
            "model_validation": model_validation,
            "target_coverage": targets,
            "commercial_integrity": commercial,
            "recurrence_control": recurrence,
            "c1_revision_4_origin_classification": c1,
        },
        "fix_ledger": carried,
        "owner_decisions": build_owner_decision_ledger(),
        "ledgers": {
            "commercial_decisions": build_commercial_decision_ledger(base_plan),
            "legal_confirmations": build_legal_confirmation_ledger(),
            "technical_fixes": build_technical_fix_ledger(),
        },
        "templates": [dict(item) for item in TEMPLATE_REGISTRY],
    }
    artifact["all_deterministic_checks_passed"] = bool(
        base_validation.get("ok")
        and phase59_validation.get("ok")
        and model_validation["ok"]
        and targets["ok"]
        and commercial["ok"]
        and recurrence["ok"]
        and c1["clause_10_2g_identical"]
        and c1["clause_22_identical"]
    )
    return artifact


def attach_pdf_verification(artifact: dict[str, Any], pdf_text: str) -> dict[str, Any]:
    """Attach the C2 structured-document/PDF check to a prepared candidate artifact."""
    artifact["pdf_consistency"] = verify_pdf_consistency(
        artifact["document"], pdf_text, require_all_schedules=True
    )
    return artifact
