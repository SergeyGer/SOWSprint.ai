"""Versioned deterministic clause templates for the Phase 5.9 synthetic scenario.

These templates are the narrow, auditable instance promised by the Phase 5.8E
architecture: each template owns a standard clause/schedule surface, names the
stored answer or owner decision that authorises it, and refuses to render when the
parent text it expects is missing.  They never call a model, never invent an
organisation name or a legal conclusion, and never change a price, fee, currency,
payment percentage or liability amount.
"""

from __future__ import annotations

import copy
from typing import Any

#: The exact wording required by the Phase 5.9A owner decision for unconfirmed caps.
LIABILITY_CONFIRMATION_MARKER = "TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW"

LIABILITY_LEGAL_REVIEW_NOTE = (
    "The caps and the allocation between them are proposed limits only. Qualified legal counsel for the Customer "
    "must review them before signature; no liability figure is approved until the Customer confirms it in writing."
)

LIABILITY_PREAMBLE = (
    "NOTICE — UNCONFIRMED LIMITS: The liability caps in this Clause and in Schedule 5 are proposed limits only and are "
    f"{LIABILITY_CONFIRMATION_MARKER}. They must be reviewed by qualified legal counsel for the Customer before "
    "signature and are not agreed operative terms until confirmed by the Customer in writing. No amount in this "
    "Clause or Schedule 5 is approved by this revision.\n\n"
)

#: Verified EU AI Act source chunks from the locally bundled corpus.  The compliance
#: note lists only ids that were actually retrieved and whose text was inspected.
AI_ACT_SOURCE_GROUPS: tuple[dict[str, Any], ...] = (
    {
        "title": "Prohibited artificial intelligence practices",
        "ids": ["b87da921029d", "6e0d879b4a4d", "2d6699aba251"],
    },
    {
        "title": "High-risk classification and value chain responsibilities",
        "ids": ["31c03812ceac", "259c8c06b6f5"],
    },
    {
        "title": "Provider obligations for high-risk AI systems",
        "ids": ["e0f312e9b2e9", "fb536b3f9634", "fdbedf260a86"],
    },
    {
        "title": "Transparency duties and human oversight measures",
        "ids": ["30f3c2403f26", "5d818e93f681"],
    },
    {
        "title": "Technical documentation and automatic logging obligations",
        "ids": ["41ce0ae7e37c", "396fe37e72cf"],
    },
    {
        "title": "Deployer obligations and fundamental rights impact assessment",
        "ids": ["dc39b96932fb", "b8ac43af7ba6"],
    },
)

#: Every template is versioned and carries its authority.  The candidate artifact
#: records this registry so a later reviewer can see exactly what was deterministic.
TEMPLATE_REGISTRY: tuple[dict[str, Any], ...] = (
    {
        "template_id": "clause-4-success-measurement",
        "version": "5.9-1",
        "scope": "clause 4 and payment trigger 5",
        "authority": "stored answers clar-cc97f81c4a5bbb0d + clar-0ebadc4b9000ef47; owner decision OD-5",
    },
    {
        "template_id": "clause-10-return-deletion",
        "version": "5.9-1",
        "scope": "clause 10.2(g), clause 23.5 and termination summary",
        "authority": "owner decision OD-2; source 7f7fa2b892b1",
    },
    {
        "template_id": "clause-10-subprocessors",
        "version": "5.9-1",
        "scope": "clause 10.3, Schedule 3 and data_protection summary",
        "authority": "owner decision OD-1; no sub-processor names or permissions asserted",
    },
    {
        "template_id": "clause-14-deadline",
        "version": "5.9-1",
        "scope": "clause 14.2(d) and citation",
        "authority": "owner decision OD-6; verified source 44eac8566c68",
    },
    {
        "template_id": "clause-15-ai-production-gate",
        "version": "5.9-1",
        "scope": "clause 15.6",
        "authority": "owner decision OD-3; source 259c8c06b6f5",
    },
    {
        "template_id": "clause-22-liability-marker",
        "version": "5.9-1",
        "scope": "clause 22, clauses 19.7/20.6, Schedule 5, liability summaries",
        "authority": "owner decision OD-4; amounts unchanged; no confirmation simulated",
    },
    {
        "template_id": "compliance-notes-sync",
        "version": "5.9-1",
        "scope": "compliance notes",
        "authority": "owner decision OD-6; actual clause citations and inspected corpus sources",
    },
)


def _require(text: str, needle: str, *, template: str) -> None:
    if needle not in text:
        raise ValueError(f"{template}: expected parent text not found: {needle[:120]!r}")


def render_clause_4() -> str:
    """Full Clause 4 template implementing both stored Clause 4 decisions."""
    return (
        "4.1 Separation from delivery. The close-time and adoption success metrics can only be measured after a "
        "calendar month has closed following the Go-Live Date. They are therefore measured separately from "
        "Milestones M1 to M5, on the later dates set out below.\n\n"
        "4.2 Measurement Month. The Measurement Month is the first full calendar month that starts after the "
        "Go-Live Date.\n\n"
        "4.3 Report content and due date. Where close_completed_at is recorded on the platform for the Measurement "
        "Month, the Vendor shall deliver the Success Measurement Report within 5 Business Days after that record, "
        "including where one or more adoption metrics remain unavailable. The report shall state:\n"
        "(a) the percentage reduction in close duration against the Customer-signed baseline, compared with the 40% "
        "target, calculated from close_started_at and close_completed_at; and\n"
        "(b) the count of distinct active users (at least 1 login in the Measurement Month), per site and in total, "
        "compared with the target of 150 of 200. This count is reported in aggregate only, with small-cell "
        "suppression under Clause 13.\n\n"
        "4.4 Customer dependencies. The report depends on the Customer doing all of the following:\n"
        "(a) signing off the baseline close duration, in working days, by the end of Week 10;\n"
        "(b) running the Measurement Month close on the platform;\n"
        "(c) providing the works council evidence or recorded decision under Clause 13.5 before usage analytics are "
        "enabled; and\n"
        "(d) provisioning users in its identity provider.\n\n"
        "4.5 Long-stop and unavailable metrics. The long-stop is the 20th Business Day following the end of the "
        "Measurement Month. If close_completed_at has not been recorded by that date, the Vendor shall submit the "
        "Success Measurement Report within the following 5 Business Days using all available reliable data. Whether "
        "the report is delivered under Clause 4.3 or Clause 4.5, for each unavailable or unmeasurable metric, "
        "including adoption, the report shall identify the actual documented cause, supporting evidence, responsible "
        "party, remediation action and expected resolution date. Causes shall be classified as Customer dependency, "
        "Vendor failure, shared responsibility, external dependency or unresolved cause. Missing information shall "
        "never automatically be attributed to the Customer.\n\n"
        "4.6 Payment basis.\n"
        "(a) Where the report is delivered under Clause 4.3 or Clause 4.5, the related payment is released on delivery "
        "of a compliant report, subject to paragraphs (b) to (e). Missing adoption data does not automatically extend "
        "the reporting deadline, establish Customer responsibility or release payment where Vendor failure prevented "
        "measurement.\n"
        "(b) Where measurement is prevented solely by a documented Customer dependency and the Vendor has fulfilled "
        "its obligations, delivery of a compliant report releases the EUR 6,000 report payment.\n"
        "(c) Where Vendor failure prevents measurement, the affected payment remains pending until the Vendor "
        "remedies the failure and submits a compliant report, at no additional cost to the Customer.\n"
        "(d) Shared, external or disputed causes shall be escalated for documented resolution by the Steering "
        "Committee. Any undisputed amount remains payable under the agreed payment terms.\n"
        "(e) Payment shall not depend on achieving the 40% monthly-close improvement or adoption by 150 of 200 "
        "staff. These remain business success targets."
    )


def render_payment_trigger_5() -> str:
    return (
        "Delivery of the Success Measurement Report under Clause 4, due within 5 Business Days after "
        "close_completed_at is recorded for the Measurement Month (including where one or more adoption metrics are "
        "unavailable), or within 5 Business Days after the 20-Business-Day long-stop in Clause 4.5 where "
        "close_completed_at has not been recorded. Payment follows Clause 4.6: a documented Customer dependency may "
        "release the report payment; Vendor failure keeps the affected payment pending; shared, external or disputed "
        "causes are escalated for documented resolution; payment is not conditional on achieving the 40% or "
        "150-of-200 targets."
    )


def render_clause_10(base_body: str) -> str:
    body = str(base_body or "")
    old_g = (
        "(g) at the end of the services, at the Customer's choice, return or delete all Personal Data within 30 days "
        "and certify the deletion in writing, unless Union or Member State law requires storage; and"
    )
    new_g = (
        "(g) at the end of the services, at the Customer's choice, return or delete all Personal Data within 30 days. "
        "Where the Customer chooses return, the Vendor shall delete any existing copies after return; where the "
        "Customer chooses deletion, the Vendor shall delete all copies. In both cases deletion is subject only to "
        "retention required by Union or Member State law, and the Vendor shall certify the deletion in writing; and"
    )
    _require(body, old_g, template="clause-10-return-deletion")
    body = body.replace(old_g, new_g)

    old_sub = (
        "10.3 Sub-processors. The Vendor shall engage only the sub-processors listed in the DPA, with the Customer's "
        "prior written authorisation. It shall give 30 days' written notice of any intended change, during which the "
        "Customer may object."
    )
    new_sub = (
        "10.3 Sub-processors. No sub-processor is authorised for the processing of Customer Personal Data at the "
        "project start. Until the Customer gives prior written permission for a named sub-processor, all sandbox "
        "processing shall use synthetic data only and no Customer Personal Data shall be disclosed to any "
        "sub-processor. Any sub-processor that will process Customer Personal Data requires the Customer's prior "
        "written approval. Before approval, the Vendor shall provide the sub-processor's legal name, location, "
        "processing purposes, data categories and authority. The Vendor shall impose on each sub-processor "
        "obligations equivalent to those in this Clause and Article 28 GDPR, including confidentiality, security, "
        "assistance, deletion and audit obligations. The Vendor shall give 30 days' written notice of any intended "
        "change to an approved sub-processor, during which the Customer may object. The Vendor remains liable for "
        "its sub-processors' acts and omissions."
    )
    _require(body, old_sub, template="clause-10-subprocessors")
    return body.replace(old_sub, new_sub)


def render_clause_14(base_body: str) -> str:
    body = str(base_body or "")
    old = (
        "(d) the procedure document defines the one-month response deadline, the identity verification steps,"
    )
    new = (
        "(d) the procedure document defines the one-month response deadline, the conditions for extending it by two "
        "further months for complex requests with notice to the data subject, the identity verification steps,"
    )
    _require(body, old, template="clause-14-deadline")
    return body.replace(old, new)


def render_clause_15(base_body: str) -> str:
    body = str(base_body or "")
    old = (
        "15.6 High-risk classification. If the classification is high-risk, the prediction feature shall remain "
        "disabled in production until the Customer Compliance Lead confirms in writing that all gaps assigned to the "
        "Customer are closed. Remediation of gaps assigned to the Vendor beyond the controls in AI-2 and AI-3 is "
        "subject to Clause 8."
    )
    new = (
        "15.6 High-risk classification and production gate. The prediction feature shall not be enabled in production "
        "until all applicable mandatory conditions are met and all of the following are documented: (a) the "
        "applicable risk classification has been determined with written reasoning; (b) responsibility for each "
        "mandatory requirement and pre-deployment blocker has been allocated between the Customer and the Vendor; "
        "(c) all mandatory requirements and blockers to production deployment have been resolved, regardless of "
        "whether they are assigned to the Customer or the Vendor; and (d) the Customer Compliance Lead has confirmed "
        "in writing, with the involvement of a qualified legal specialist (qualified legal counsel), that all "
        "applicable mandatory conditions have been met and all legally required pre-deployment gaps are closed. An "
        "undetermined risk classification or any unresolved mandatory requirement or blocker keeps production "
        "deployment blocked. Synthetic demonstration of the prediction functionality is permitted without simulating "
        "or representing real production approval. Remediation of gaps assigned to the Vendor beyond the controls in "
        "AI-2 and AI-3 remains subject to Clause 8."
    )
    _require(body, old, template="clause-15-ai-production-gate")
    return body.replace(old, new)


def render_clause_22(base_body: str) -> str:
    body = str(base_body or "")
    if LIABILITY_PREAMBLE in body:
        return body
    return LIABILITY_PREAMBLE + body


def render_liability_reference(base_body: str, *, template: str) -> str:
    """Append the unconfirmed-cap cross-reference after an existing Clause 22 reference."""
    body = str(base_body or "")
    marker = "The caps in Clause 22 and Schedule 5 are proposed limits only and are " + LIABILITY_CONFIRMATION_MARKER + (
        "; qualified legal counsel for the Customer must review them before signature."
    )
    if marker in body:
        return body
    if template == "clause-19-liability-reference":
        old = "19.7 Liability. Liability for breach of this Clause is capped under Clause 22."
    elif template == "clause-20-liability-reference":
        old = "20.6 Liability. Infringement liability is capped under Clause 22."
    else:  # pragma: no cover - defensive
        raise ValueError(f"unknown liability reference template {template!r}")
    _require(body, old, template=template)
    return body.replace(old, f"{old} {marker}")


def render_clause_23(base_body: str) -> str:
    body = str(base_body or "")
    old = (
        "(a) the Vendor shall return or delete Customer Data under Clause 10.2(g) within 30 days and certify the "
        "deletion in writing; and"
    )
    new = (
        "(a) the Vendor shall return or delete Customer Data under Clause 10.2(g) within 30 days, delete any "
        "existing copies after return or deletion (subject only to retention required by Union or Member State "
        "law), and certify the deletion in writing; and"
    )
    _require(body, old, template="clause-23-return-deletion")
    return body.replace(old, new)


def render_schedule_3(schedule: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(schedule)
    result["sub_processors"] = (
        "No sub-processor is authorised for Customer Personal Data processing at the project start. Until the "
        "Customer gives prior written permission, the sandbox uses synthetic data only and no Customer Personal "
        "Data is disclosed to any sub-processor. Any sub-processor for Customer Personal Data processing requires "
        "the Customer's prior written approval and must be identified by legal name, location, processing purposes, "
        "data categories and authority. Each authorised sub-processor must be bound by obligations equivalent to "
        "this Schedule, Clause 10 and Article 28 GDPR. No sub-processor names, locations, authorities or contracts "
        "are asserted in this Schedule; the Vendor must obtain them through the approval process."
    )
    return result


def render_schedule_5(schedule: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(schedule)
    result["confirmation_status"] = LIABILITY_CONFIRMATION_MARKER
    result["legal_review_note"] = LIABILITY_LEGAL_REVIEW_NOTE
    return result


def render_intellectual_property_field(value: str) -> str:
    text = str(value or "")
    old = "6. Liability. IP infringement and confidentiality liability share a separate cap of EUR 240,000 per party."
    new = (
        "6. Liability. IP infringement and confidentiality liability share a separate cap of EUR 240,000 per party. "
        "The caps in Clause 22 and Schedule 5 are " + LIABILITY_CONFIRMATION_MARKER + " and remain proposed limits "
        "only."
    )
    _require(text, old, template="intellectual_property-liability")
    return text.replace(old, new)


def render_data_protection_field(value: str) -> str:
    text = str(value or "")
    old_sub = "3. Sub-processors and audits. Sub-processors require prior written authorisation. The Customer has audit rights."
    new_sub = (
        "3. Sub-processors and audits. No sub-processor is authorised for Customer Personal Data processing at the "
        "project start; any sub-processor requires the Customer's prior written approval and obligations equivalent "
        "to Clause 10 and Article 28 GDPR. Until that permission, sandbox processing uses synthetic data only. No "
        "sub-processor names or authorities are asserted. The Customer has audit rights."
    )
    _require(text, old_sub, template="data_protection-subprocessors")
    text = text.replace(old_sub, new_sub)
    old_tool = "the access and erasure tooling (one-month deadline)"
    new_tool = (
        "the access and erasure tooling (one-month deadline, with the two-month extension for complex requests on "
        "notice to the data subject)"
    )
    _require(text, old_tool, template="data_protection-deadline")
    text = text.replace(old_tool, new_tool)
    old_liab = "10. Liability. Data protection and transfer breaches carry their own cap of EUR 240,000 per party."
    new_liab = (
        "10. Liability. Data protection and transfer breaches carry their own cap of EUR 240,000 per party. The caps "
        "in Clause 22 and Schedule 5 are " + LIABILITY_CONFIRMATION_MARKER + " and remain proposed limits only."
    )
    _require(text, old_liab, template="data_protection-liability")
    return text.replace(old_liab, new_liab)


def render_termination_field(value: str) -> str:
    text = str(value or "")
    old = "7. Exit. The Vendor returns or deletes Customer Data within 30 days and certifies the deletion in writing."
    new = (
        "7. Exit. The Vendor returns or deletes Customer Data within 30 days, deletes any existing copies after "
        "return or deletion (subject only to retention required by Union or Member State law), and certifies the "
        "deletion in writing."
    )
    _require(text, old, template="termination-return-deletion")
    return text.replace(old, new)


def _cites(clauses: dict[str, dict[str, Any]], number: str) -> str:
    citations = [str(item) for item in (clauses.get(number) or {}).get("citations") or []]
    return ", ".join(citations) if citations else "no citation"


def render_compliance_notes(
    document: dict[str, Any],
    *,
    ai_groups: tuple[dict[str, Any], ...] | list[dict[str, Any]] | None = None,
) -> list[str]:
    """Rewrite only the notes whose claims changed, using actual citations and inspected sources."""
    clauses = {
        str(clause.get("number")): clause
        for clause in document.get("clauses") or []
        if isinstance(clause, dict)
    }
    groups = list(ai_groups or AI_ACT_SOURCE_GROUPS)
    ai_summary = "; ".join(
        f"{group['title']} ({', '.join(group['ids'])})" for group in groups if group.get("ids")
    )
    notes = [str(note) for note in document.get("compliance_notes") or []]
    updated: list[str] = []
    for note in notes:
        if note.startswith("Personal data (GDPR) flag:"):
            updated.append(
                "Personal data (GDPR) flag: addressed in Clauses 10 (cites "
                f"{_cites(clauses, '10')}), 11 (cites {_cites(clauses, '11')}), 12 (cites "
                f"{_cites(clauses, '12')}) and 14 (cites {_cites(clauses, '14')}), and in Schedule 3."
            )
        elif note.startswith("Employment data flag:"):
            updated.append(
                "Employment data flag: addressed in Clause 13 through aggregate-only reporting, the deny-list scan, "
                "small-cell suppression, pseudonymous usage identifiers and the works council gate. Only the "
                f"pseudonymisation element is supported by evidence ({_cites(clauses, '13')}). EVIDENCE GAP: the "
                "approved corpus contains no German works-council (Betriebsrat), employee-monitoring or "
                "small-cell-suppression source; those elements require Customer evidence and no citation is claimed "
                "for them."
            )
        elif note.startswith("EU AI Act flag:"):
            updated.append(
                "EU AI Act flag: addressed in Clause 15. Clause 15 cites "
                f"{_cites(clauses, '15')}. The approved corpus also contains available EU AI Act passages: "
                f"{ai_summary}. These passages are available for the Clause 15 assessment; they do not all support "
                "every statement in Clause 15 and are not all cited by it. The risk classification remains "
                "undetermined until story AI-1 is complete. EVIDENCE GAP: the approved corpus contains no German "
                "works-council (Betriebsrat) source; Clause 13.5 requires Customer evidence or a recorded decision."
            )
        elif note.startswith("EVIDENCE GAP for Clause 6 (Acceptance):"):
            updated.append(
                "EVIDENCE GAP for Clause 6 (Acceptance): Clause 6 cites "
                f"{_cites(clauses, '6')}, which covers acceptance testing, deemed acceptance and warranty periods. "
                "The cited passage uses a 30-day acceptance-testing period; Clause 6's 10-Business-Day review and "
                "5-Business-Day reminder periods remain drafting terms. EVIDENCE GAP remains for the non-response "
                "and cure-period mechanics."
            )
        elif note.startswith("EVIDENCE GAP for Clause 14 (GDPR Documentation):"):
            updated.append(
                "EVIDENCE GAP for Clause 14 (GDPR Documentation): Clause 14 cites "
                f"{_cites(clauses, '14')}. The one-month response deadline and the two-month extension for complex "
                "requests with notice to the data subject are supported by 44eac8566c68. The records of processing "
                "register under Article 30 and the retention schedule have no supporting passage; EVIDENCE GAP "
                "remains for those elements."
            )
        elif note.startswith("EVIDENCE GAP for Clause 18 (Service Levels):"):
            updated.append(
                "EVIDENCE GAP for Clause 18 (Service Levels): Clause 18 cites "
                f"{_cites(clauses, '18')}. 884cdc7eefd9 covers service levels, measurement and service credits; "
                "352286f16377 covers service-credit application and the sole-financial-remedy wording. The cited "
                "passage states a higher monthly availability commitment than the SOW's 99.5% Blueprint figure; the "
                "SOW's 99.5% target and the response times, exclusions and credit amounts remain proposed drafting "
                "terms for Customer confirmation."
            )
        elif note.startswith("Departure from evidence on liability (Clause 22):"):
            updated.append(
                "Unconfirmed liability limits (Clause 22 and Schedule 5): the proposed caps remain the existing "
                "amounts — EUR 120,000 general, EUR 240,000 for data protection and transfers, and EUR 240,000 for "
                "confidentiality and IP — with the existing combined-incident allocation and unlimited-liability "
                "carve-outs unchanged. They are " + LIABILITY_CONFIRMATION_MARKER + " and are not agreed operative "
                "terms until the Customer confirms them in writing after qualified legal counsel review. The "
                "figures replace the evidence-based 12-month-fees cap in e352c88b55d7 as a departure; REL-5 remains "
                "open until that confirmation."
            )
        elif note.startswith("Data protection timing:"):
            updated.append(
                "Data protection timing: M2 sandbox processing precedes delivery of the DPA under story GDPR-4 in "
                "M4. Clause 10.3 authorises no sub-processor at the project start and requires synthetic data only "
                "until the Customer gives prior written permission. The Article 28 terms are binding from the "
                "Effective Date; the full DPA must be signed before production Personal Data is ingested."
            )
        else:
            updated.append(note)
    return updated


__all__ = [
    "AI_ACT_SOURCE_GROUPS",
    "LIABILITY_CONFIRMATION_MARKER",
    "LIABILITY_LEGAL_REVIEW_NOTE",
    "LIABILITY_PREAMBLE",
    "TEMPLATE_REGISTRY",
    "render_clause_4",
    "render_clause_10",
    "render_clause_14",
    "render_clause_15",
    "render_clause_22",
    "render_clause_23",
    "render_compliance_notes",
    "render_data_protection_field",
    "render_intellectual_property_field",
    "render_liability_reference",
    "render_payment_trigger_5",
    "render_schedule_3",
    "render_schedule_5",
    "render_termination_field",
]
