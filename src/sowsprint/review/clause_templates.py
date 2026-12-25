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


# =====================================================================================
# Phase 5.11 — Revision 6 deterministic owner-decision templates
# =====================================================================================
#
# These templates refine the Phase 5.9 owner decisions for the synthetic demonstration.
# They do not loosen any legal gate: the commercial parameters may be confirmed for the
# demo while qualified legal review and signature eligibility remain separate statuses.

PHASE511_RULES_VERSION = "5.11A-F-1"
LIABILITY_COMMERCIAL_STATUS = "confirmed by synthetic owner"
LIABILITY_LEGAL_STATUS = "pending"
SIGNATURE_ELIGIBILITY_STATUS = "blocked until mandatory conditions met"
LIABILITY_CONFIRMATION_PREAMBLE_511 = (
    "COMMERCIAL PARAMETER STATUS — SYNTHETIC DEMONSTRATION ONLY: The caps in this Clause and in Schedule 5 "
    "were confirmed as commercial parameters for this synthetic demonstration by the synthetic owner. "
    "Commercial confirmation status: confirmed by synthetic owner. Legal review status: pending. Signature "
    "eligibility: blocked until mandatory conditions are met. The confirmation does not determine legal "
    "applicability, does not replace qualified legal review by qualified legal counsel for the Customer, "
    "and is not legal advice. No amount in this Clause or Schedule 5 is presented as legally approved.\n\n"
)


def _require_and_replace(text: str, old: str, new: str, *, template: str) -> str:
    _require(text, old, template=template)
    return text.replace(old, new, 1)


def render_clause_1_phase511(
    base_body: str, *, blueprint_id: str, blueprint_version: str, blueprint_sha256: str
) -> str:
    body = str(base_body or "")
    body = _require_and_replace(
        body,
        "1.1 'Effective Date' means the date of the last signature of this SOW.",
        "1.1 'Effective Date' means the date of the last signature of this SOW. It is not the date of "
        "generation, import or a planned project start date. Until the last signature this SOW is not effective "
        "and no Effective Date is assigned.",
        template="phase511-clause-1.1",
    )
    body = _require_and_replace(
        body,
        "1.2 'Week N' means the Nth period of seven calendar days starting on the Effective Date.",
        "1.2 'Week N' means the Nth period of seven calendar days starting on the Effective Date. Milestone "
        "periods in this SOW are expressed as relative Week periods. Any calendar date derived from the Effective "
        "Date is informational unless expressly stated; a change to the Effective Date requires a new revision "
        "and does not silently amend the approved milestone schedule.",
        template="phase511-clause-1.2",
    )
    body = _require_and_replace(
        body,
        "1.4 'Blueprint' means the technical blueprint for this engagement. It defines Milestones M1 to M5, the "
        "epics and stories identified by their story keys (for example PLAT-1 and SEC-2), the non-functional "
        "requirements and the Definition of Done.",
        "1.4 'Blueprint' means the Technical Blueprint attached as Schedule 6 — Technical Blueprint, identifier "
        f"{blueprint_id}, version {blueprint_version}, SHA-256 {blueprint_sha256}. It defines Milestones M1 to M5, "
        "the epics and stories identified by their story keys (for example PLAT-1 and SEC-2), the story points, "
        "dependencies, Acceptance Criteria, non-functional requirements and the Definition of Done. Any change to "
        "Schedule 6 requires a new revision under Clause 8 and invalidates any prior approval of the changed "
        "Blueprint version; it does not take effect by silently updating this SOW.",
        template="phase511-clause-1.4",
    )
    body = _require_and_replace(
        body,
        "1.5 'Acceptance Criteria' means, for each story, the given/when/then criteria stated in the Blueprint "
        "together with the Blueprint's Definition of Done.",
        "1.5 'Acceptance Criteria' means, for each story, the given/when/then criteria stated in the Blueprint, "
        "together with all applicable requirements of the Blueprint's Definition of Done.",
        template="phase511-clause-1.5",
    )
    return body


def render_clause_2_phase511(
    base_body: str, *, blueprint_id: str, blueprint_version: str, blueprint_sha256: str
) -> str:
    body = str(base_body or "")
    body = _require_and_replace(
        body,
        "2.3 Precedence. Clause 2.1 is a high-level scope summary. Omission of an individual activity from that "
        "summary shall not exclude an obligation expressly included in the approved Blueprint. The detailed "
        "Blueprint requirements shall prevail over omissions in the high-level scope summary. Any direct "
        "contradiction with an express contractual exclusion shall be escalated for written resolution before the "
        "affected work proceeds.",
        "2.3 Precedence. Clause 2.1 is a high-level scope summary. Omission of an individual activity from that "
        "summary shall not exclude an obligation expressly included in the Blueprint attached as Schedule 6 — "
        f"Technical Blueprint, identifier {blueprint_id}, version {blueprint_version}, SHA-256 {blueprint_sha256}. "
        "The detailed Blueprint requirements shall prevail over omissions in the high-level scope summary. Any "
        "direct contradiction with an express contractual exclusion shall be escalated for written resolution "
        "before the affected work proceeds. Any change to the Blueprint is a Change Request under Clause 8 and "
        "creates a new revision; it does not apply silently.",
        template="phase511-clause-2.3",
    )
    body = _require_and_replace(
        body,
        "2.4 Change Orders. A paid Change Order under Clause 8 is required only for genuinely additional or changed "
        "requirements outside the agreed baseline scope. Correction of defects, completion of agreed deliverables "
        "and remediation of failures against existing acceptance criteria shall not constitute additional chargeable "
        "work. Any Change Order affecting price, scope or delivery dates requires prior written approval by "
        "authorised representatives of both parties.",
        "2.4 Change Orders. A paid Change Order under Clause 8 is required only for genuinely additional or changed "
        "requirements outside the agreed baseline scope. Correction of defects, completion of agreed deliverables "
        "and remediation of failures against existing acceptance criteria shall not constitute additional chargeable "
        "work. Any Change Order affecting price, scope, the Blueprint or delivery dates requires prior written "
        "approval by authorised representatives of both parties.",
        template="phase511-clause-2.4",
    )
    body = _require_and_replace(
        body,
        "2.5 Price coverage. The agreed fixed contract price in Clause 7.1 covers the complete delivery scope "
        "defined by this Clause 2, the approved Blueprint, all M1–M5 milestones, associated epics and stories, "
        "acceptance criteria, non-functional requirements and the Definition of Done.",
        "2.5 Price coverage. The agreed fixed contract price in Clause 7.1 covers the complete delivery scope "
        "defined by this Clause 2, the Blueprint attached as Schedule 6 — Technical Blueprint, identifier "
        f"{blueprint_id}, version {blueprint_version}, SHA-256 {blueprint_sha256}, all M1–M5 milestones, "
        "associated epics and stories, acceptance criteria, non-functional requirements and the Definition of Done.",
        template="phase511-clause-2.5",
    )
    return body


def render_clause_3_phase511(
    base_body: str, *, blueprint_id: str, blueprint_version: str, blueprint_sha256: str
) -> str:
    body = str(base_body or "")
    body = _require_and_replace(
        body,
        "3.1 Milestone schedule. The Vendor shall deliver the milestones below, which match the Blueprint exactly:",
        "3.1 Milestone schedule. The Vendor shall deliver the milestones below, which match the Blueprint attached "
        f"as Schedule 6 — Technical Blueprint, identifier {blueprint_id}, version {blueprint_version}, SHA-256 "
        f"{blueprint_sha256}, exactly. All milestone periods are relative to the Effective Date; no calendar "
        "milestone date is fixed by this revision except through the Effective Date.",
        template="phase511-clause-3.1",
    )
    body = _require_and_replace(
        body,
        "3.2 Completion and acceptance. Completion and acceptance are separate events. A milestone is complete "
        "when the Vendor has delivered the required work, including all mandatory deliverables, and demonstrated "
        "conformity with the agreed material acceptance criteria of the stories in it. Acceptance is the subsequent "
        "Customer decision or the outcome of the applicable deemed acceptance procedure under Clause 6. M5 "
        "additionally requires the agreed Go-Live condition.",
        "3.2 Completion and acceptance. Completion and acceptance are separate events. A milestone is complete "
        "when the Vendor has delivered the required work, including all mandatory milestone deliverables, and "
        "demonstrated conformity with all Acceptance Criteria of the relevant stories and all applicable "
        "requirements of the Definition of Done in the Blueprint attached as Schedule 6 — Technical Blueprint "
        f"(identifier {blueprint_id}, version {blueprint_version}, SHA-256 {blueprint_sha256}). Acceptance is the "
        "subsequent Customer decision or the outcome of the applicable deemed acceptance procedure under Clause 6. "
        "M5 additionally requires the agreed Go-Live condition.",
        template="phase511-clause-3.2",
    )
    body = _require_and_replace(
        body,
        "Only achievement of the targets and results in paragraphs (a) to (c) is excluded.",
        "Only achievement of the targets and results in paragraphs (a) to (c) is excluded; they are not M1–M5 "
        "Acceptance Criteria and must not be used as a condition of Completion or Acceptance.",
        template="phase511-clause-3.3",
    )
    body = body.rstrip() + (
        "\n\n"
        "3.5 Calendar dates and changes. Any calendar date shown for a milestone in Workspace or an export is "
        "derived from the Effective Date and is not part of the approved schedule unless expressly stated. A change "
        "to the Effective Date or to a displayed calendar date does not silently alter the approved milestone "
        "schedule: it requires a new revision and any applicable Change Order."
    )
    return body


def render_clause_4_phase511(base_body: str) -> str:
    return _require_and_replace(
        str(base_body or ""),
        "(c) providing the works council evidence or recorded decision under Clause 13.5 before usage analytics are "
        "enabled; and",
        "(c) providing the applicable Works Council agreement, conciliation-committee decision, or documented and "
        "legally reviewed non-applicability justification under Clause 13.5 before usage analytics are enabled; and",
        template="phase511-clause-4.4c",
    )


def render_clause_5_phase511(base_body: str) -> str:
    body = _require_and_replace(
        str(base_body or ""),
        "(h) By end of Week 11: works council evidence or a recorded decision under Clause 13.5.",
        "(h) By end of Week 11: the applicable Works Council agreement, an applicable conciliation-committee "
        "decision, or a documented and legally reviewed justification that co-determination law does not apply "
        "under Clause 13.5. Until that confirmation is provided, usage analytics remain disabled in production.",
        template="phase511-clause-5h",
    )
    body = _require_and_replace(
        body,
        "(iv) the Customer Compliance Lead's sign-off decision on the AI Act assessment.",
        "(iv) the Customer Compliance Lead's sign-off decision on the AI Act assessment; and\n"
        "(v) written confirmation of the service-credit terms in Clause 18.8 and Schedule 4. If no confirmation is "
        "received, those service-credit terms do not take effect.",
        template="phase511-clause-5g-v",
    )
    return body.rstrip() + (
        "\n\nThe Customer approvals in paragraph (g) are real Customer decisions. No synthetic record, milestone "
        "acceptance or deemed acceptance simulates them."
    )


def render_clause_6_phase511(
    base_body: str, *, blueprint_id: str, blueprint_version: str, blueprint_sha256: str
) -> str:
    body = str(base_body or "")
    body = _require_and_replace(
        body,
        "6.1 Completion notice. On completing a milestone, the Vendor Delivery Lead shall issue a written Milestone "
        "Completion Notice to the Customer Project Sponsor. The notice shall attach:",
        "6.1 Completion notice. On completing a milestone, the Vendor Delivery Lead shall issue a written Milestone "
        "Completion Notice to the Customer Project Sponsor against the Acceptance Criteria and Definition of Done "
        f"in Schedule 6 — Technical Blueprint (identifier {blueprint_id}, version {blueprint_version}, SHA-256 "
        f"{blueprint_sha256}). The notice shall attach:",
        template="phase511-clause-6.1",
    )
    body = _require_and_replace(
        body,
        "(b) the evidence required by the Definition of Done; and\n(c) a map of each Acceptance Criterion to its "
        "evidence.",
        "(b) the evidence required by all applicable Definition of Done requirements; and\n(c) a map of each "
        "Acceptance Criterion and each applicable Definition of Done requirement to its evidence.",
        template="phase511-clause-6.1b",
    )
    body = _require_and_replace(
        body,
        "6.2 Customer decision. Acceptance shall be assessed separately for each milestone against its agreed "
        "acceptance criteria and required deliverables. All mandatory deliverables must have been supplied and all "
        "material acceptance criteria satisfied before the milestone can be accepted.",
        "6.2 Customer decision. Acceptance shall be assessed separately for each milestone against its agreed "
        "acceptance criteria and required deliverables. All mandatory milestone deliverables must have been "
        "supplied, all Acceptance Criteria of the relevant stories must have been met, and all applicable "
        "Definition of Done requirements must have been met before the milestone can be accepted.",
        template="phase511-clause-6.2",
    )
    body = _require_and_replace(
        body,
        "The Customer may reject only for non-conformity with the Acceptance Criteria. Minor defects that do not "
        "materially impair the agreed functionality may be recorded for subsequent correction without preventing "
        "acceptance.",
        "The Customer may reject for non-conformity with any Acceptance Criterion or any applicable Definition of "
        "Done requirement. Minor observations that are not non-conformities with a mandatory Acceptance Criterion "
        "or an applicable Definition of Done requirement may be recorded for later correction only when all "
        "mandatory deliverables, all mandatory Acceptance Criteria and all applicable Definition of Done "
        "requirements have been met; they do not prevent acceptance. Any exception to an agreed Acceptance Criterion "
        "requires a prior written change of that requirement by authorised representatives of both parties under "
        "Clause 8. An exception cannot override a mandatory legal or regulatory requirement.",
        template="phase511-clause-6.2b",
    )
    body = _require_and_replace(
        body,
        "6.4 Non-response and deemed acceptance. If the milestone is complete under Clause 3.2 and the Customer "
        "issues neither an acceptance nor a rejection within the 10-Business-Day review period, the following "
        "steps apply:",
        "6.4 Non-response and deemed acceptance. If the milestone is complete under Clause 3.2, all mandatory "
        "deliverables have been supplied, all Acceptance Criteria of the relevant stories and all applicable "
        "Definition of Done requirements have been met, and the Customer issues neither an acceptance nor a "
        "rejection within the 10-Business-Day review period, the following steps apply:",
        template="phase511-clause-6.4",
    )
    body = _require_and_replace(
        body,
        "Satisfaction of all material acceptance criteria and delivery of all mandatory deliverables are "
        "prerequisites for both explicit and deemed acceptance of each milestone. Silence, an offered "
        "demonstration, partial delivery or operational use alone shall not establish deemed acceptance where "
        "material acceptance criteria remain unsatisfied. All applicable mandatory statutory provisions remain "
        "unaffected.",
        "Satisfaction of all Acceptance Criteria of the relevant stories, all applicable Definition of Done "
        "requirements and delivery of all mandatory milestone deliverables are prerequisites for both explicit and "
        "deemed acceptance of each milestone. Silence, an offered demonstration, partial delivery or operational "
        "use alone shall not establish deemed acceptance where any mandatory criterion remains unsatisfied. All "
        "applicable mandatory statutory provisions remain unaffected. Deemed acceptance does not replace any "
        "mandatory regulatory, data-protection or other approval required by law.",
        template="phase511-clause-6.4b",
    )
    body = _require_and_replace(
        body,
        "6.6 Limits of deemed acceptance. Deemed acceptance releases payment only. It does not constitute any of "
        "the following regulatory approvals:",
        "6.6 Limits of deemed acceptance. Deemed acceptance releases payment only and does not replace any "
        "mandatory regulatory approval. It does not constitute any of the following regulatory approvals:",
        template="phase511-clause-6.6",
    )
    body = body.rstrip() + (
        "\n\n"
        "6.8 Exceptions. Any exception to an agreed Acceptance Criterion or applicable Definition of Done "
        "requirement requires a prior written change of the requirement by authorised representatives of both "
        "parties under Clause 8. It cannot override a mandatory legal or regulatory requirement. A minor "
        "observation recorded under Clause 6.2 is not an exception to a mandatory criterion.\n\n"
        "6.9 Story-level Definition of Done decisions. Where the Definition of Done requires product-owner "
        "acceptance of a story, that story-level decision is recorded by the Customer's product owner or another "
        "authorised Customer representative at the milestone demo or within the same 10-Business-Day review "
        "period under Clause 6.2. If the Customer records neither acceptance nor rejection of the story within "
        "that period, the Vendor may issue the same Reminder Notice under Clause 6.4(a), and the 5-Business-Day "
        "cure period and silence rule in Clause 6.4(b)-(c) apply to that story-level decision. Silence at the end "
        "of that procedure is treated as story-level acceptance for that Definition of Done item, but does not "
        "waive any other mandatory criterion and does not replace any mandatory regulatory approval. A story-level "
        "decision under this Clause does not by itself establish milestone completion or milestone deemed "
        "acceptance; Clause 3.2 and Clause 6.4 still require all mandatory milestone deliverables and all other "
        "applicable criteria. A story-level acceptance is not a separate payment trigger; payment remains "
        "milestone-based. A dispute about a story-level decision follows Clauses 6.3 and 6.7."
    )
    return body


def render_acceptance_process_phase511(
    base_text: str, *, blueprint_id: str, blueprint_version: str, blueprint_sha256: str
) -> str:
    _require(str(base_text or ""), "1. Notice.", template="phase511-acceptance-process")
    return (
        "1. Notice. The Vendor Delivery Lead issues a Milestone Completion Notice with evidence mapped to each "
        "Acceptance Criterion and each applicable Definition of Done requirement in Schedule 6 — Technical "
        f"Blueprint (identifier {blueprint_id}, version {blueprint_version}, SHA-256 {blueprint_sha256}).\n\n"
        "2. Demo. The milestone demo is held within 3 Business Days of the notice.\n\n"
        "3. Decision. Acceptance is assessed separately for each milestone. All mandatory milestone deliverables "
        "must be supplied, all Acceptance Criteria of the relevant stories met, and all applicable Definition of "
        "Done requirements met before acceptance. Within 10 Business Days, starting only after a valid notice, "
        "delivery of the required evidence and a reasonable opportunity to inspect, the Customer Project Sponsor "
        "either accepts in writing, or rejects in writing listing each failed Acceptance Criterion or Definition of "
        "Done requirement by story key. Minor observations that are not non-conformities with a mandatory "
        "criterion may be recorded for later correction only when all mandatory criteria are met; they do not "
        "prevent acceptance. Any exception to an agreed Acceptance Criterion requires a prior written change of "
        "the requirement by authorised representatives under Clause 8 and cannot override a mandatory legal or "
        "regulatory requirement. Where the Definition of Done requires product-owner acceptance of a story, that "
        "story-level decision is exercised within the same demo and 10-Business-Day review period; if no "
        "story-level decision is recorded, Clause 6.9 applies the same Reminder Notice and 5-Business-Day cure "
        "procedure. It does not create a separate payment trigger or replace any mandatory regulatory approval.\n\n"
        "4. Remediation. The Vendor fixes rejected items and resubmits within 10 Business Days.\n\n"
        "5. Non-response. If the Customer gives no decision within 10 Business Days, the Vendor issues a written "
        "Reminder Notice. The Customer then has a 5 Business Day cure period. If it still does not respond, the "
        "milestone is deemed accepted on the next Business Day. Deemed acceptance requires a completed milestone, "
        "all mandatory deliverables supplied, all Acceptance Criteria of the relevant stories and all applicable "
        "Definition of Done requirements met, and the previously agreed notice procedure followed. Silence, an "
        "offered demonstration, partial delivery or operational use alone does not establish it. Mandatory "
        "statutory provisions remain unaffected, and deemed acceptance does not replace any mandatory regulatory "
        "approval.\n\n"
        "6. No acceptance by use. Testing, pilot deployment, partial operational use or business use of an "
        "individual deliverable does not, by itself, constitute acceptance of the entire milestone or trigger its "
        "payment. Remedies for undisclosed defects are preserved.\n\n"
        "7. Limits. Deemed acceptance releases payment only. It is not a regulatory approval by the Customer DPO, "
        "Customer Compliance Lead or Customer Legal Counsel.\n\n"
        "8. Escalation. A third rejection of the same milestone escalates to the Steering Committee.\n\n"
        "9. Success targets. The 40% close-time and 150-of-200 adoption targets are measured separately after "
        "go-live (Clause 4). They are never M1–M5 acceptance criteria."
    )


def render_payment_triggers_phase511(payments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    updated = copy.deepcopy(payments)
    for index, payment in enumerate(updated[:5]):
        if not isinstance(payment, dict):
            continue
        trigger = str(payment.get("trigger") or "")
        trigger = _require_and_replace(
            trigger,
            "all mandatory deliverables supplied and all material acceptance criteria satisfied",
            "all mandatory milestone deliverables supplied, all Acceptance Criteria of the relevant stories met and "
            "all applicable Definition of Done requirements met",
            template=f"phase511-payment-trigger-{index + 1}",
        )
        payment["trigger"] = trigger
    return updated


def render_clause_8_phase511(base_body: str) -> str:
    body = _require_and_replace(
        str(base_body or ""),
        "(a) scope, milestones, Acceptance Criteria or fees;",
        "(a) scope, milestones, Acceptance Criteria, Definition of Done, the Blueprint (including Schedule 6) or "
        "fees;",
        template="phase511-clause-8.1",
    )
    body = _require_and_replace(
        body,
        "(e) the compliance impact, including whether the controller and processor allocation in Clause 10 and "
        "the AI Act classification in Clause 15 must be reassessed.",
        "(e) the compliance impact, including whether the controller and processor allocation in Clause 10 and "
        "the AI Act classification in Clause 15 must be reassessed; and\n(f) the impact on the Blueprint version "
        "and SHA-256 recorded in Schedule 6.",
        template="phase511-clause-8.2",
    )
    body = _require_and_replace(
        body,
        "8.4 Change Orders. A change becomes binding only when the Customer Project Sponsor and the Vendor "
        "Delivery Lead have both signed a Change Order. No work on a change starts before signature.",
        "8.4 Change Orders. A change becomes binding only when the Customer Project Sponsor and the Vendor "
        "Delivery Lead have both signed a Change Order. No work on a change starts before signature. Any change to "
        "Schedule 6 — Technical Blueprint requires a new revision of this SOW. A changed Blueprint creates a new "
        "Blueprint version and invalidates any prior approval or audit of the changed Blueprint version; it takes "
        "effect only through that new revision and any required Change Order. No Blueprint change is applied "
        "silently.",
        template="phase511-clause-8.4",
    )
    return body


def render_clause_10_phase511(base_body: str) -> str:
    body = _require_and_replace(
        str(base_body or ""),
        "inform the Customer DPO within 24 hours if, in its opinion, an instruction infringes the GDPR or other "
        "Union or Member State data protection law. The Vendor shall not execute that instruction until the "
        "Customer confirms or amends it in writing;",
        "inform the Customer DPO immediately, and in any event within 24 hours as a maximum, if, in its opinion, "
        "an instruction infringes the GDPR or other Union or Member State data protection law. The 24-hour maximum "
        "is not permission to delay and does not make a delayed notification compliant. The Vendor shall not "
        "execute that instruction. Customer confirmation of an instruction is not permission for unlawful "
        "processing. The Vendor shall resume the affected processing only after the unlawfulness has been removed "
        "and an applicable documented instruction has been received;",
        template="phase511-clause-10.2b",
    )
    body = _require_and_replace(
        body,
        "(b) notify the Customer DPO within 24 hours; and",
        "(b) notify the Customer DPO immediately and in any event within 24 hours as a maximum; and",
        template="phase511-clause-10.5b",
    )
    body = _require_and_replace(
        body,
        "(c) resume the affected processing only on the Customer's written instruction.",
        "(c) resume the affected processing only after the unlawfulness has been removed and an applicable "
        "documented instruction has been received.",
        template="phase511-clause-10.5c",
    )
    body = _require_and_replace(
        body,
        "(e) assist the Customer with data subject requests by providing the export and erasure tooling under "
        "story GDPR-2, and respond to each assistance request within 3 Business Days;",
        "(e) assist the Customer with data subject requests by providing the export and erasure tooling under "
        "story GDPR-2, and respond to each assistance request within 3 Business Days. If the Vendor receives a "
        "data subject request directly, it shall forward that request to the Customer without undue delay and "
        "shall not respond independently except on the Customer's documented instructions or where required by "
        "law;",
        template="phase511-clause-10.2e",
    )
    return body


def render_clause_13_phase511(base_body: str) -> str:
    old = (
        "13.5 Works council gate. Section 87(1) No. 6 of the German Works Constitution Act (BetrVG) provides for "
        "works-council co-determination in the introduction and use of technical devices intended to monitor "
        "employee behaviour or performance. This clause records the gate; it does not determine whether the "
        "Customer has a works council or whether consultation is required. The Vendor shall not enable the "
        "collection of usage analytics in production until the Customer provides either:\n"
        "(a) documented evidence of consultation with the Works Council (Betriebsrat); or\n"
        "(b) a recorded decision that such consultation is not required.\n\n"
        "If this evidence or decision is not provided by the go-live checklist, the platform goes live with usage "
        "analytics disabled, and the REL-4 go-live checklist item is recorded as open against the Customer."
    )
    new = (
        "13.5 Works council gate. Section 87(1) No. 6 of the German Works Constitution Act (BetrVG) provides for "
        "works-council co-determination in the introduction and use of technical devices intended to monitor "
        "employee behaviour or performance. Where co-determination law applies, the Vendor shall not enable the "
        "collection of usage analytics in production until the Customer provides a documented Works Council "
        "agreement (Betriebsratsvereinbarung) or an applicable conciliation-committee decision (Einigungsstelle) "
        "covering that introduction and use. Where co-determination law does not apply, a documented and legally "
        "reviewed justification that it does not apply is required. Until the applicable agreement, decision or "
        "justification is provided and recorded in the go-live checklist, usage analytics remain disabled in "
        "production. This clause does not determine whether the Customer has a works council or whether "
        "co-determination applies; that determination requires the Customer's documented legal review. No "
        "agreement, decision or justification is invented or simulated. If the required confirmation is not "
        "provided by the go-live checklist, the platform goes live with usage analytics disabled, and the REL-4 "
        "go-live checklist item is recorded as open against the Customer."
    )
    return _require_and_replace(str(base_body or ""), old, new, template="phase511-clause-13.5")


def render_clause_14_phase511(base_body: str) -> str:
    body = _require_and_replace(
        str(base_body or ""),
        "Acceptance of the register requires the Customer DPO's written approval, which shall be recorded in the "
        "repository. If that approval cannot be obtained, the matter shall be handled through the documented "
        "change process in Clause 8.",
        "Acceptance of the register requires the Customer DPO's written approval, which shall be recorded in the "
        "repository. The Customer DPO's approval is a real Customer decision and is not simulated by any synthetic "
        "record, milestone acceptance or deemed acceptance. If that approval cannot be obtained, the matter shall "
        "be handled through the documented change process in Clause 8.",
        template="phase511-clause-14.1",
    )
    body = _require_and_replace(
        body,
        "The retention periods take effect once the Customer DPO approves them.",
        "The retention schedule shall be submitted for Customer DPO review and approval using the documented "
        "review and approval procedure for the processing register. The retention periods take effect only on "
        "that approval. The approval is a real Customer decision and is not simulated by any synthetic record, "
        "milestone acceptance or deemed acceptance.",
        template="phase511-clause-14.3",
    )
    body = _require_and_replace(
        body,
        "(b) a verified erasure request leaves 0 identifying rows across all schemas, and audit_log retains only a "
        "pseudonymous reference;",
        "(b) where no legal retention obligation applies, a verified erasure request leaves 0 identifying rows "
        "across all schemas, and audit_log retains only a pseudonymous reference. Where Union or Member State law "
        "requires the Vendor to retain records, the retained records shall be limited to the data, purpose and "
        "period required by that law, documented as a legal-retention exception, isolated from operational use "
        "and deleted when the obligation ends; an erasure request shall not require deletion that would breach "
        "that law;",
        template="phase511-clause-14.2b",
    )
    body = _require_and_replace(
        body,
        "and the escalation path to the Steering Committee.",
        "and the escalation path to the Steering Committee. The procedure document shall also require the Vendor "
        "to forward any data subject request received directly by the Vendor to the Customer without undue delay "
        "and not to respond independently except on the Customer's documented instructions or where required by "
        "law.",
        template="phase511-clause-14.2d",
    )
    return body


def render_clause_15_phase511(base_body: str) -> str:
    return _require_and_replace(
        str(base_body or ""),
        "Synthetic demonstration of the prediction functionality is permitted without simulating or representing "
        "real production approval.",
        "Synthetic demonstration of the prediction functionality is permitted without simulating or representing "
        "real production approval. No synthetic demonstration, test record or milestone acceptance simulates the "
        "Customer Compliance Lead's confirmation.",
        template="phase511-clause-15.6",
    )


def render_clause_16_phase511(base_body: str) -> str:
    body = str(base_body or "").rstrip()
    return body + (
        "\n\n"
        "16.6 Origin and responsibility. The controls in this Clause are confirmed for this synthetic "
        "demonstration as Customer/Blueprint requirements linked to stories INT-3, MET-3, DASH-3 and SEC-2 and "
        "the financial-reporting non-functional requirement in Schedule 6 — Technical Blueprint. They cover SAP "
        "reconciliation, unreconciled-period flags, variance reporting, export reproducibility, screen-versus-export "
        "parity and the audit trail. No normative origin (including HGB §§ 238 or 257) is attributed because no "
        "supporting passage was retrieved. The Customer remains responsible for its accounting decisions and its "
        "financial statements; the Vendor provides the technical controls only."
    )


def render_liability_reference_phase511(base_body: str, *, template: str) -> str:
    old = (
        "The caps in Clause 22 and Schedule 5 are proposed limits only and are TO BE CONFIRMED BY CLIENT — SUBJECT "
        "TO QUALIFIED LEGAL REVIEW; qualified legal counsel for the Customer must review them before signature."
    )
    new = (
        "The caps in Clause 22 and Schedule 5 are commercially confirmed for this synthetic demonstration by the "
        "synthetic owner; legal review status is pending and signature eligibility is blocked until mandatory "
        "conditions are met. They are not presented as legally approved."
    )
    return _require_and_replace(str(base_body or ""), old, new, template=template)


def render_clause_18_phase511(base_body: str) -> str:
    body = _require_and_replace(
        str(base_body or ""),
        "18.2 Availability target. The monthly availability target is 99.5%, or the figure the Customer confirms "
        "under Clause 5(g).",
        "18.2 Availability target. The monthly availability target is 99.5%, or the figure the Customer confirms "
        "under Clause 5(g)(ii). If no different figure is confirmed, 99.5% applies.",
        template="phase511-clause-18.2",
    )
    body = _require_and_replace(
        body,
        "18.8 Service credits. For each full 0.1 percentage point by which availability falls below the target, "
        "the Vendor shall credit EUR 500, up to a maximum of EUR 3,000 per month. Service credits are the sole "
        "financial remedy for an availability shortfall. They do not affect Clause 23.",
        "18.8 Service credits. For each full 0.1 percentage point by which availability falls below the target, "
        "the Vendor shall credit EUR 500, up to a maximum of EUR 3,000 per month. Service credits are the sole "
        "financial remedy for an availability shortfall. They do not affect Clause 23. The service-credit terms "
        "in this Clause and Schedule 4 become binding only once the Customer confirms them in writing under "
        "Clause 5(g)(v). If they are not confirmed, no service credit accrues and no service credit is deemed "
        "agreed by silence.",
        template="phase511-clause-18.8",
    )
    return body


def render_clause_21_phase511(base_body: str) -> str:
    body = str(base_body or "").rstrip()
    return body + (
        "\n\n"
        "21.5 Statutory rights and limitation periods. The 90-day Warranty Period is a contractual period and is "
        "not presented as automatically shortening any statutory right or limitation period. Statutory rights and "
        "mandatory limitation periods remain unaffected to the extent mandatory law provides. The interaction "
        "between this Clause and statutory rights and limitation periods remains subject to qualified legal "
        "review; legal review status: pending. This synthetic demonstration is not legal advice.\n\n"
        "21.6 Commercial warranty-support terms. The existing severity-based fix times and support hours and "
        "response times remain as confirmed commercial terms for this synthetic demonstration. The availability "
        "target is 99.5% unless the Customer confirms a different figure under Clause 5(g)(ii); the service-credit "
        "amounts require written Customer confirmation under Clause 5(g)(v) and do not take effect until confirmed. "
        "No legal review is simulated."
    )


def render_clause_22_phase511(base_body: str) -> str:
    body = str(base_body or "")
    if LIABILITY_PREAMBLE in body:
        body = body.replace(LIABILITY_PREAMBLE, "", 1)
    return LIABILITY_CONFIRMATION_PREAMBLE_511 + body.lstrip()


def render_clause_23_phase511(
    base_body: str, *, blueprint_id: str, blueprint_version: str, blueprint_sha256: str
) -> str:
    return _require_and_replace(
        str(base_body or ""),
        "a pro-rata amount calculated as story points completed and meeting their Acceptance Criteria, divided by "
        "the total story points of that milestone, multiplied by that milestone's fee.",
        "a pro-rata amount calculated as story points completed and meeting their Acceptance Criteria, divided by "
        "the total story points of that milestone, multiplied by that milestone's fee. The story points for that "
        "milestone are those recorded in Schedule 6 — Technical Blueprint, identifier "
        f"{blueprint_id}, version {blueprint_version}, SHA-256 {blueprint_sha256}; that version is fixed for this "
        "SOW and any Blueprint change requires a new revision under Clause 8.",
        template="phase511-clause-23.3",
    )


def render_clause_24_phase511(base_body: str) -> str:
    body = _require_and_replace(
        str(base_body or ""),
        "24.2 Jurisdiction. The courts of Berlin, Germany have exclusive jurisdiction over any dispute arising from "
        "this SOW.",
        "24.2 Jurisdiction. The courts of Berlin, Germany have exclusive jurisdiction over any dispute arising from "
        "this SOW, subject to mandatory law.",
        template="phase511-clause-24.2",
    )
    body = _require_and_replace(
        body,
        "24.4 Confirmation. German law is assumed in the scope. The Customer shall confirm the choice of law in "
        "writing before signature.",
        "24.4 Confirmation and legal review. For this synthetic demonstration, German law and the courts of Berlin "
        "are confirmed as demo parameters by the synthetic owner, subject to mandatory law. Legal review of "
        "applicability remains pending and is a mandatory status before signature. This confirmation does not "
        "replace qualified legal advice or waive mandatory-law protections.",
        template="phase511-clause-24.4",
    )
    return body


def render_schedule_1_phase511(
    schedule: dict[str, Any], *, blueprint_id: str, blueprint_version: str, blueprint_sha256: str
) -> dict[str, Any]:
    result = copy.deepcopy(schedule)
    result["acceptance_basis"] = (
        "All mandatory milestone deliverables supplied; all Acceptance Criteria of the relevant stories met; all "
        "applicable Definition of Done requirements met (Schedule 6 — Technical Blueprint, version "
        f"{blueprint_version})."
    )
    result["blueprint_reference"] = (
        f"Schedule 6 — Technical Blueprint, identifier {blueprint_id}, version {blueprint_version}, SHA-256 "
        f"{blueprint_sha256}"
    )
    result["schedule_basis"] = (
        "Relative weeks from the Effective Date; no fixed calendar milestone dates in this revision."
    )
    post_delivery = result.get("post_delivery")
    if isinstance(post_delivery, dict):
        dependencies = list(post_delivery.get("customer_dependencies") or [])
        replaced = []
        for item in dependencies:
            text = str(item)
            if "Works council" in text or "works council" in text:
                text = (
                    "Documented Works Council agreement, applicable conciliation-committee decision, or documented "
                    "and legally reviewed non-applicability justification under Clause 13.5"
                )
            replaced.append(text)
        post_delivery["customer_dependencies"] = replaced
    return result


def render_schedule_2_phase511(schedule: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(schedule)
    roles = []
    for role in result.get("governance_roles") or []:
        if not isinstance(role, dict):
            roles.append(role)
            continue
        name = str(role.get("role") or "")
        if name == "Customer Compliance Lead":
            role["permissions"] = (
                "Signs off the AI Act assessment. Confirms in writing, with a qualified legal specialist, that all "
                "applicable mandatory conditions and legally required pre-deployment gaps are closed before "
                "predictions are enabled in production. No approval is simulated."
            )
        elif name == "Customer Legal Counsel":
            role["permissions"] = (
                "Comments on the DPA and the contractual schedules. Reviews governing law and the liability caps. "
                "The synthetic owner's demo confirmations do not replace the Customer's qualified legal review or "
                "signature conditions."
            )
        elif name == "Works Council (Betriebsrat)":
            role["permissions"] = (
                "No system access. Where co-determination law applies, the Customer provides a documented Works "
                "Council agreement or an applicable conciliation-committee decision; where it does not apply, a "
                "documented and legally reviewed justification is provided. Until that confirmation, usage "
                "analytics remain disabled in production. No agreement or decision is invented or simulated."
            )
        roles.append(role)
    result["governance_roles"] = roles
    return result


def render_schedule_4_phase511(schedule: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(schedule)
    result["title"] = (
        "Service Level Schedule (warranty-support terms confirmed for this synthetic demo; availability 99.5% "
        "default; service credits subject to Customer confirmation)"
    )
    result["warranty_support_confirmation_status"] = "confirmed for synthetic demonstration by synthetic owner"
    result["warranty_legal_review_status"] = "pending"
    result["availability_status"] = (
        "99.5% applies by default under Clause 18.2 until the Customer confirms a different figure under Clause "
        "5(g)(ii)"
    )
    result["service_credit_status"] = (
        "proposed; binding only after written Customer confirmation under Clause 5(g)(v); no service credit accrues "
        "until then"
    )
    return result


def render_schedule_5_phase511(schedule: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(schedule)
    result["commercial_confirmation_status"] = LIABILITY_COMMERCIAL_STATUS
    result["legal_review_status"] = LIABILITY_LEGAL_STATUS
    result["signature_eligibility"] = SIGNATURE_ELIGIBILITY_STATUS
    result["confirmation_status"] = (
        "COMMERCIAL PARAMETERS CONFIRMED FOR SYNTHETIC DEMONSTRATION BY SYNTHETIC OWNER — LEGAL REVIEW PENDING"
    )
    result["confirmation_basis"] = "Synthetic owner decision OD-7 (Phase 5.11A); synthetic demonstration only."
    result["legal_review_note"] = (
        "The caps and the allocation between them are commercially confirmed for this synthetic demonstration "
        "only. They are not legal advice and are not presented as legally approved. Qualified legal counsel for the "
        "Customer must review their applicability before signature; legal review is pending and signature "
        "eligibility is blocked until mandatory conditions are met."
    )
    return result


def render_data_protection_field_phase511(value: str) -> str:
    text = str(value or "")
    text = _require_and_replace(
        text,
        "7. Usage analytics. Usage analytics stay disabled until the works council evidence or recorded decision "
        "is provided.",
        "7. Usage analytics. Usage analytics remain disabled in production until a documented Works Council "
        "agreement or an applicable conciliation-committee decision, or a documented and legally reviewed "
        "justification that co-determination law does not apply, is provided under Clause 13.5.",
        template="phase511-data-protection-usage",
    )
    text = _require_and_replace(
        text,
        "8. Documentation and tooling. The Vendor delivers the records of processing register, the access and "
        "erasure tooling (one-month deadline, with the two-month extension for complex requests on notice to the "
        "data subject), and the retention schedule with a daily purge.",
        "8. Documentation and tooling. The Vendor delivers the records of processing register, the access and "
        "erasure tooling (one-month deadline, with the two-month extension for complex requests on notice to the "
        "data subject), and the retention schedule with a daily purge. Customer DPO approval of the register and "
        "retention schedule is not simulated. The Vendor forwards any data subject request received directly to the "
        "Customer without undue delay and does not respond independently except on documented instructions or "
        "where required by law.",
        template="phase511-data-protection-dpo",
    )
    text = _require_and_replace(
        text,
        "9. Unlawful processing. Any unlawful processing or transfer stops immediately, with no grace period.",
        "9. Unlawful processing. Any unlawful processing or transfer stops immediately, with no grace period. "
        "Notification to the Customer DPO is immediate and in any event within 24 hours as a maximum, never "
        "permission to delay. Processing resumes only after the unlawfulness is removed and an applicable "
        "documented instruction is received.",
        template="phase511-data-protection-unlawful",
    )
    text = _require_and_replace(
        text,
        "10. Liability. Data protection and transfer breaches carry their own cap of EUR 240,000 per party. The "
        "caps in Clause 22 and Schedule 5 are TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW and "
        "remain proposed limits only.",
        "10. Liability. Data protection and transfer breaches carry their own cap of EUR 240,000 per party. The "
        "caps in Clause 22 and Schedule 5 are commercially confirmed for this synthetic demonstration by the "
        "synthetic owner; legal review status is pending and signature eligibility is blocked until mandatory "
        "conditions are met. They are not presented as legally approved.",
        template="phase511-data-protection-liability",
    )
    return text


def render_intellectual_property_field_phase511(value: str) -> str:
    return _require_and_replace(
        str(value or ""),
        "6. Liability. IP infringement and confidentiality liability share a separate cap of EUR 240,000 per party. "
        "The caps in Clause 22 and Schedule 5 are TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW "
        "and remain proposed limits only.",
        "6. Liability. IP infringement and confidentiality liability share a separate cap of EUR 240,000 per "
        "party. The caps in Clause 22 and Schedule 5 are commercially confirmed for this synthetic demonstration by "
        "the synthetic owner; legal review status is pending and signature eligibility is blocked until mandatory "
        "conditions are met. They are not presented as legally approved.",
        template="phase511-intellectual-property-liability",
    )


def render_termination_field_phase511(
    value: str, *, blueprint_id: str, blueprint_version: str, blueprint_sha256: str
) -> str:
    return _require_and_replace(
        str(value or ""),
        "5. Convenience. The Customer may terminate on 15 Business Days' notice. It pays for accepted milestones, "
        "plus a pro-rata fee for the milestone in progress based on completed story points.",
        "5. Convenience. The Customer may terminate on 15 Business Days' notice. It pays for accepted milestones, "
        "plus a pro-rata fee for the milestone in progress based on completed story points and their Acceptance "
        "Criteria, using the story points in Schedule 6 — Technical Blueprint, identifier "
        f"{blueprint_id}, version {blueprint_version}, SHA-256 {blueprint_sha256}.",
        template="phase511-termination-convenience",
    )


def render_phase511_compliance_notes(
    document: dict[str, Any], *, blueprint_id: str, blueprint_version: str, blueprint_sha256: str
) -> list[str]:
    """Synchronise the notes whose claims changed in Phase 5.11 without inventing new sources."""
    clauses = {
        str(clause.get("number")): clause
        for clause in document.get("clauses") or []
        if isinstance(clause, dict)
    }

    def cites(number: str) -> str:
        ids = [str(item) for item in (clauses.get(number) or {}).get("citations") or []]
        return ", ".join(ids) if ids else "no citation"

    notes = [str(note) for note in document.get("compliance_notes") or []]
    updated: list[str] = []
    for note in notes:
        if note.startswith("Employment data flag:"):
            updated.append(
                "Employment data flag: addressed in Clause 13 through aggregate-only reporting, the deny-list scan, "
                "small-cell suppression, pseudonymous usage identifiers and the works council gate. The "
                "works-council co-determination right is supported by BetrVG § 87(1) No. 6 (a5ab3e6a21a9, "
                "07bdfc169549). Clause 13.5 now requires, where co-determination law applies, a documented Works "
                "Council agreement or an applicable conciliation-committee decision, and outside that scope a "
                "documented and legally reviewed non-applicability justification. Until that confirmation, usage "
                "analytics remain disabled in production. LG-4 remains open. The aggregate-only, "
                "small-cell-suppression and pseudonymisation elements remain drafting terms; no citation is claimed "
                "for them."
            )
        elif note.startswith("EU AI Act flag:"):
            updated.append(
                "EU AI Act flag: addressed in Clause 15. Clause 15 cites "
                f"{cites('15')}. The approved corpus also contains available EU AI Act passages. They are available "
                "for the Clause 15 assessment; they do not all support every statement in Clause 15 and are not all "
                "cited by it. The risk classification remains undetermined until story AI-1 is complete. The German "
                "works-council source BetrVG § 87 is cited in Clause 13.5 for LG-4; the Customer-specific "
                "agreement, conciliation-committee decision or legally reviewed non-applicability justification "
                "remains a Customer gate (LG-4 open)."
            )
        elif note.startswith("Financial reporting flag:"):
            updated.append(
                "Financial reporting flag: addressed in Clause 16 and confirmed for this synthetic demonstration as "
                "Customer/Blueprint requirements linked to stories INT-3, MET-3, DASH-3 and SEC-2 and the "
                "financial-reporting non-functional requirement in Schedule 6 — Technical Blueprint. No HGB or "
                "other normative origin is attributed: HGB §§ 238 and 257 were checked and concern a merchant's "
                "bookkeeping and record-retention duties, not the platform's monthly reconciliation, variance "
                "reporting, audit trail or export reproducibility. Clause 16 has no citation. The Customer remains "
                "responsible for accounting judgements and financial statements."
            )
        elif note.startswith("EVIDENCE GAP for Clause 6 (Acceptance):"):
            updated.append(
                "EVIDENCE GAP for Clause 6 (Acceptance): Clause 6 cites "
                f"{cites('6')}, which covers acceptance testing, deemed acceptance and warranty periods. The cited "
                "passage uses a 30-day acceptance-testing period; Clause 6's 10-Business-Day review and "
                "5-Business-Day reminder periods remain drafting terms. The Phase 5.11 acceptance alignment (all "
                "mandatory deliverables, all Acceptance Criteria of the relevant stories and all applicable "
                "Definition of Done requirements) is a contractual alignment to the Blueprint, not a claim of "
                "statutory support."
            )
        elif note.startswith("EVIDENCE GAP for Clause 14 (GDPR Documentation):"):
            updated.append(
                "EVIDENCE GAP for Clause 14 (GDPR Documentation): Clause 14 cites "
                f"{cites('14')}. The one-month response deadline and the two-month extension for complex requests "
                "with notice to the data subject are supported by 44eac8566c68. The records of processing register "
                "under Article 30 and the retention schedule have no supporting passage; EVIDENCE GAP remains for "
                "those elements. The procedure requires any data subject request received directly by the Vendor "
                "to be forwarded to the Customer without undue delay, and qualifies erasure to preserve records "
                "that Union or Member State law requires the Vendor to retain. These are drafting terms aligned "
                "with story GDPR-2 and the processor evidence. The Customer DPO's written approval of the register "
                "and retention schedule remains a deliverable gate; no Customer approval is simulated."
            )
        elif note.startswith("EVIDENCE GAP for Clause 18 (Service Levels):"):
            updated.append(
                "EVIDENCE GAP for Clause 18 (Service Levels): Clause 18 cites "
                f"{cites('18')}. 884cdc7eefd9 covers service levels, measurement and service credits; "
                "352286f16377 covers service-credit application and the sole-financial-remedy wording. The 99.5% "
                "availability target applies by default under Clause 18.2 until the Customer confirms a different "
                "figure under Clause 5(g)(ii). The response times, exclusions and support hours are confirmed "
                "commercial warranty-support terms for this synthetic demonstration; the service-credit amounts "
                "require written Customer confirmation under Clause 5(g)(v) and do not take effect until then. No "
                "service credit is deemed agreed by silence."
            )
        elif note.startswith("EVIDENCE GAP for Clause 21 (Warranty):"):
            updated.append(
                "EVIDENCE GAP for Clause 21 (Warranty): BGB §§ 434, 437, 634 and 634a were checked. The 90-day "
                "contractual Warranty Period, severity-specific fix times and exclusions are confirmed commercial "
                "terms for this synthetic demonstration; the 90-day period is not presented as automatically "
                "shortening statutory rights or limitation periods. Their interaction with statutory rights and "
                "limitation periods remains subject to qualified legal review (status: pending). Schedule 4 "
                "distinguishes the confirmed warranty-support terms from the 99.5% availability default and the "
                "service-credit terms that require Customer confirmation. No warranty citation was added; the gap "
                "remains explicit."
            )
        elif note.startswith("Governing-law basis (Clause 24):"):
            updated.append(
                "Governing-law basis (Clause 24): Clause 24 cites "
                f"{cites('24')} (Rome I Article 3 freedom of choice). For this synthetic demonstration, German law "
                "and the Berlin courts are confirmed as demo parameters by the synthetic owner, subject to mandatory "
                "law. Legal review of applicability (including Article 3(3)-(4) mandatory-law questions) remains "
                "pending; no Customer confirmation is simulated and this is not legal advice."
            )
        elif note.startswith("Unconfirmed liability limits (Clause 22 and Schedule 5):"):
            updated.append(
                "Liability parameters (Clause 22 and Schedule 5): the caps remain the existing amounts — EUR "
                "120,000 general, EUR 240,000 for data protection and transfers, and EUR 240,000 for confidentiality "
                "and IP — with the existing responsibility allocation, combined-incident rule, no-double-recovery "
                "rule and unlimited-liability carve-outs unchanged. Commercial confirmation status: confirmed by "
                "synthetic owner for this synthetic demonstration only. Legal review status: pending. Signature "
                "eligibility: blocked until mandatory conditions are met. This closes the commercial-parameter "
                "uncertainty for the demo only; it does not confirm legal applicability or replace qualified legal "
                "review. The figures replace the evidence-based 12-month-fees cap in e352c88b55d7 as a departure."
            )
        elif note.startswith("Unlawful processing or transfers stop immediately, with no grace window."):
            updated.append(
                "Unlawful processing or transfers stop immediately, with no grace window. Notification to the "
                "Customer DPO is immediate and in any event within 24 hours as a maximum, never permission to "
                "delay. Processing resumes only after the unlawfulness is removed and an applicable documented "
                "instruction is received. See Clauses 10.5, 11.5, 13.6 and 15.5."
            )
        elif note.startswith("Deemed acceptance under Clause 6 releases payment only."):
            updated.append(
                "Deemed acceptance under Clause 6 releases payment only and does not replace mandatory regulatory "
                "approvals. It applies only after all mandatory milestone deliverables, all Acceptance Criteria of "
                "the relevant stories and all applicable Definition of Done requirements are met and the agreed "
                "notice procedure has been followed. It never substitutes for the regulatory approvals of the "
                "Customer DPO, the Customer Compliance Lead or the Customer Legal Counsel."
            )
        elif note.startswith("Data protection timing:"):
            updated.append(
                "Data protection timing: M2 sandbox processing precedes delivery of the DPA under story GDPR-4 in "
                "M4. Clause 10.3 authorises no sub-processor at the project start and requires synthetic data only "
                "until the Customer gives prior written permission. The Article 28 terms are binding from the "
                "Effective Date; the full DPA must be signed before production Personal Data is ingested. Customer "
                "DPO and Compliance Lead approvals are not simulated."
            )
        else:
            updated.append(note)
    updated.append(
        "Technical Blueprint (Schedule 6): attached in full as Schedule 6 — Technical Blueprint, identifier "
        f"{blueprint_id}, version {blueprint_version}, SHA-256 {blueprint_sha256}. The Phase 5.10 baseline "
        "version 1.0 (SHA-256 e456fe3bc03d8830156e1df0f9c29433f69f233b5b76b93ad283a4a7b91818b2) was approved as the "
        "baseline specification and amended only for the owner-decision synchronisation of REL-4 and REL-5 and the "
        "employment-data non-functional requirement. Story points, durations, dependencies and the Definition of "
        "Done are unchanged. Any further Blueprint change requires a new revision and invalidates prior approval of "
        "the changed Blueprint version."
    )
    updated.append(
        "Effective Date and schedule: the Effective Date is the date of the last signature. No date is assigned at "
        "generation, import or planned project start. Milestone periods are relative weeks from the Effective Date; "
        "a date change requires a new revision and does not silently alter the approved schedule."
    )
    return updated


# ---------------------------------------------------------------------------
# Phase 5.12A — Revision 7 owner decisions A1 to A6
# ---------------------------------------------------------------------------

PHASE512A_RULES_VERSION = "5.12A-1"

PHASE512A_TEMPLATE_REGISTRY: tuple[dict[str, Any], ...] = (
    {
        "template_id": "clause-3-acceptance-events",
        "version": "5.12A-1",
        "scope": "clause 3.2 and 3.3",
        "authority": "owner decision A1; Blueprint v1.2 Definition of Done",
    },
    {
        "template_id": "clause-4-disputed-causes",
        "version": "5.12A-1",
        "scope": "clauses 4.6(d) and 4.6(f)",
        "authority": "owner decision A4; answers clar-cc97f81c4a5bbb0d and clar-0ebadc4b9000ef47",
    },
    {
        "template_id": "clause-5-customer-dependencies",
        "version": "5.12A-1",
        "scope": "clause 5(g) and confirmation note",
        "authority": "owner decisions A2 and A3",
    },
    {
        "template_id": "clause-6-acceptance-procedure",
        "version": "5.12A-1",
        "scope": "clauses 6.1, 6.2, 6.4 and 6.9; structured acceptance_process",
        "authority": "owner decision A1; Blueprint v1.2 Definition of Done",
    },
    {
        "template_id": "clause-10-audit-rights",
        "version": "5.12A-1",
        "scope": "clause 10.2(h) and data_protection summary",
        "authority": "owner decision A6",
    },
    {
        "template_id": "clause-18-availability-credits",
        "version": "5.12A-1",
        "scope": "clauses 18.2 and 18.8; Schedule 4; clause 21.6",
        "authority": "owner decisions A2 and A3",
    },
    {
        "template_id": "clause-23-success-report-fee",
        "version": "5.12A-1",
        "scope": "clause 23.3(c) and termination summary",
        "authority": "owner decision A5; answer clar-2f49050f177f1b51",
    },
    {
        "template_id": "payment-triggers-business-acceptance",
        "version": "5.12A-1",
        "scope": "payment triggers M1–M5 and the report trigger",
        "authority": "owner decisions A1, A4 and A5",
    },
    {
        "template_id": "compliance-notes-512a",
        "version": "5.12A-1",
        "scope": "compliance notes, Schedule 1 and Schedule 4 synchronisation",
        "authority": "owner decisions A1–A6; no new citation asserted",
    },
)


def render_clause_3_phase512a(
    base_body: str, *, blueprint_id: str, blueprint_version: str, blueprint_sha256: str
) -> str:
    body = str(base_body or "")
    old_32 = (
        "3.2 Completion and acceptance. Completion and acceptance are separate events. A milestone is complete "
        "when the Vendor has delivered the required work, including all mandatory milestone deliverables, and "
        "demonstrated conformity with all Acceptance Criteria of the relevant stories and all applicable "
        "requirements of the Definition of Done in the Blueprint attached as Schedule 6 — Technical Blueprint "
        "(identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.1, SHA-256 "
        "7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae). Acceptance is the subsequent "
        "Customer decision or the outcome of the applicable deemed acceptance procedure under Clause 6. M5 "
        "additionally requires the agreed Go-Live condition."
    )
    new_32 = (
        "3.2 Completion, demonstration and acceptance. Completion and acceptance are separate events. The "
        "following events are distinct:\n"
        "(a) technical story readiness: a story is technically ready when all of the story's Acceptance Criteria "
        "and all requirements of the Definition of Done in the Blueprint attached as Schedule 6 — Technical Blueprint "
        f"(identifier {blueprint_id}, version {blueprint_version}, SHA-256 {blueprint_sha256}) have been met and "
        "evidenced;\n"
        "(b) milestone completion: a milestone is complete when the Vendor has delivered the required work, "
        "including all mandatory milestone deliverables, and all stories in the milestone are technically ready; "
        "milestone completion does not require the Customer's product-owner acceptance, Customer acceptance or "
        "any payment decision;\n"
        "(c) demonstration: after milestone completion the Vendor issues the Milestone Completion Notice and "
        "demonstrates the completed milestone under Clause 6.1; the demonstration does not itself establish "
        "milestone business acceptance or payment entitlement;\n"
        "(d) milestone business acceptance: the Customer's milestone acceptance decision, or the outcome of the "
        "applicable deemed acceptance procedure under Clause 6, is the separate business acceptance event. The "
        "product-owner's acceptance of the stories demonstrated is part of that milestone business acceptance and "
        "is not a condition of technical story readiness or milestone completion; and\n"
        "(e) entitlement to payment: acceptance of the milestone under Clause 6, whether actual or deemed, "
        "entitles the Vendor to the corresponding milestone payment. Technical completion, demonstration or use "
        "alone does not entitle the Vendor to payment. M5 additionally requires the agreed Go-Live condition."
    )
    body = _require_and_replace(body, old_32, new_32, template="phase512a-clause-3.2")
    old_exclusion = (
        "Only achievement of the targets and results in paragraphs (a) to (c) is excluded; they are not M1–M5 "
        "Acceptance Criteria and must not be used as a condition of Completion or Acceptance."
    )
    new_exclusion = (
        old_exclusion
        + " The 99.5% monthly availability target is a mandatory service level for this synthetic demonstration; "
        "the post-launch actual availability result is not an M5 acceptance condition and is measured separately "
        "for service credits under Clause 18."
    )
    return _require_and_replace(
        body, old_exclusion, new_exclusion, template="phase512a-clause-3.3"
    )


def render_clause_4_phase512a(base_body: str) -> str:
    body = str(base_body or "")
    old_d = (
        "(d) Shared, external or disputed causes shall be escalated for documented resolution by the Steering "
        "Committee. Any undisputed amount remains payable under the agreed payment terms."
    )
    new_d = (
        "(d) Shared, external or disputed causes. The undisputed part of the affected payment remains payable "
        "under the agreed payment terms and shall be paid on time; a dispute about the remainder does not suspend "
        "it. Either party may escalate the disputed part in writing to the Steering Committee. The Steering "
        "Committee shall review the disputed part within 5 Business Days of the written escalation. If the "
        "Steering Committee does not reach agreement within 10 Business Days after the written escalation (or "
        "such longer period as the parties agree in writing), either party may refer the disputed part to an "
        "independent expert. If the parties do not agree on the expert within 5 Business Days after the referral "
        "notice, the expert is appointed on the written request of either party by the President of the Chamber "
        "of Commerce and Industry for Berlin (Industrie- und Handelskammer zu Berlin); if that appointment is "
        "unavailable, the appointment is made under the appointment procedure of the German Arbitration "
        "Institute (Deutsche Institution für Schiedsgerichtsbarkeit, DIS) for a sole expert. The expert shall be "
        "independent of both parties, shall determine the disputed part within 10 Business Days after "
        "appointment, and shall allocate it on the basis of the documented performance, the documented causes of "
        "data unavailability and the responsibility of each party. The expert's determination is final and "
        "binding except for manifest error. Each party bears its own costs and the expert's costs are shared "
        "equally unless the expert determines otherwise. Pending determination, the disputed part remains "
        "withheld without prejudice, and no payment of the disputed part, and in particular no payment of 100% "
        "of it, occurs automatically merely because no decision is reached. The allocated amount is payable "
        "within 5 Business Days after the determination. This paragraph does not alter paragraphs (b) and (c)."
    )
    body = _require_and_replace(body, old_d, new_d, template="phase512a-clause-4.6d")
    old_e = (
        "(e) Payment shall not depend on achieving the 40% monthly-close improvement or adoption by 150 of 200 "
        "staff. These remain business success targets."
    )
    new_e = (
        old_e
        + "\n\n(f) No double payment. The Success Measurement Report payment under this Clause is the same "
        "EUR 6,000 report payment as the amount addressed in Clause 23.3(c). Payment under either provision "
        "discharges the other to the extent of the amount paid. No amount is payable for a Vendor obligation that "
        "was not performed, and the total payable for the Success Measurement Report shall never exceed "
        "EUR 6,000. Where a partial report is delivered, Clause 23.3(c) applies."
    )
    body = _require_and_replace(body, old_e, new_e, template="phase512a-clause-4.6f")
    return _require_and_replace(
        body,
        "subject to paragraphs (b) to (e)",
        "subject to paragraphs (b) to (f)",
        template="phase512a-clause-4.6a-reference",
    )


def render_clause_5_phase512a(base_body: str) -> str:
    body = str(base_body or "")
    old_g = (
        "(g) By end of Week 10, all of the following:\n"
        "(i) the signed baseline close duration;\n"
        "(ii) written confirmation of the availability target. If no confirmation is received, 99.5% applies;\n"
        "(iii) the Customer DPO's approval decision on the records of processing register; and\n"
        "(iv) the Customer Compliance Lead's sign-off decision on the AI Act assessment; and\n"
        "(v) written confirmation of the service-credit terms in Clause 18.8 and Schedule 4. If no confirmation "
        "is received, those service-credit terms do not take effect."
    )
    new_g = (
        "(g) By end of Week 10, all of the following:\n"
        "(i) the signed baseline close duration;\n"
        "(ii) the Customer DPO's approval decision on the records of processing register; and\n"
        "(iii) the Customer Compliance Lead's sign-off decision on the AI Act assessment."
    )
    body = _require_and_replace(body, old_g, new_g, template="phase512a-clause-5g")
    old_note = (
        "The Customer approvals in paragraph (g) are real Customer decisions. No synthetic record, milestone "
        "acceptance or deemed acceptance simulates them."
    )
    new_note = (
        old_note
        + " The 99.5% monthly availability target in Clause 18.2 and the service-credit terms in Clause 18.8 are "
        "confirmed for this synthetic demonstration and require no separate or renewed Customer confirmation."
    )
    return _require_and_replace(body, old_note, new_note, template="phase512a-clause-5-note")


def render_clause_6_phase512a(
    base_body: str, *, blueprint_id: str, blueprint_version: str, blueprint_sha256: str
) -> str:
    body = str(base_body or "")
    body = _require_and_replace(
        body,
        "The milestone demo shall be held within 3 Business Days of the notice.",
        "The milestone demo shall be held within 3 Business Days of the notice. The demo is a separate event and "
        "does not by itself establish milestone business acceptance or payment entitlement.",
        template="phase512a-clause-6.1-demo",
    )
    body = _require_and_replace(
        body,
        "The 10-Business-Day review period commences only after a valid Milestone Completion Notice, delivery of "
        "the required evidence and a reasonable opportunity to inspect the completed work.",
        "The 10-Business-Day review period commences only after a valid Milestone Completion Notice, delivery of "
        "the required evidence, the milestone demonstration and a reasonable opportunity to inspect the completed "
        "work. The product-owner's acceptance of the stories is exercised as part of the Customer's milestone "
        "business acceptance decision under this Clause 6; it is not a condition of technical story readiness or "
        "milestone completion.",
        template="phase512a-clause-6.2-review-start",
    )
    body = _require_and_replace(
        body,
        "Silence, an offered demonstration, partial delivery or operational use alone shall not establish deemed "
        "acceptance where any mandatory criterion remains unsatisfied.",
        "Silence, an offered demonstration, partial delivery or operational use alone shall not establish deemed "
        "acceptance where any mandatory criterion remains unsatisfied. Silence cannot cure an unmet Acceptance "
        "Criterion, an unmet Definition of Done requirement or a missing mandatory legal or regulatory approval.",
        template="phase512a-clause-6.4-silence",
    )
    old_69 = (
        "6.9 Story-level Definition of Done decisions. Where the Definition of Done requires product-owner "
        "acceptance of a story, that story-level decision is recorded by the Customer's product owner or another "
        "authorised Customer representative at the milestone demo or within the same 10-Business-Day review period "
        "under Clause 6.2. If the Customer records neither acceptance nor rejection of the story within that "
        "period, the Vendor may issue the same Reminder Notice under Clause 6.4(a), and the 5-Business-Day cure "
        "period and silence rule in Clause 6.4(b)-(c) apply to that story-level decision. Silence at the end of "
        "that procedure is treated as story-level acceptance for that Definition of Done item, but does not waive "
        "any other mandatory criterion and does not replace any mandatory regulatory approval. A story-level "
        "decision under this Clause does not by itself establish milestone completion or milestone deemed "
        "acceptance; Clause 3.2 and Clause 6.4 still require all mandatory milestone deliverables and all other "
        "applicable criteria. A story-level acceptance is not a separate payment trigger; payment remains "
        "milestone-based. A dispute about a story-level decision follows Clauses 6.3 and 6.7."
    )
    new_69 = (
        "6.9 Product-owner acceptance as business acceptance. The product-owner's acceptance decision on the "
        "stories in a milestone is part of the Customer's milestone business acceptance under this Clause 6. It "
        "is not a condition of technical story readiness or milestone completion under Clause 3.2 and is not a "
        "separate payment trigger. If the product owner records neither acceptance nor rejection of the stories "
        "within the Clause 6.2 review period, the Reminder Notice, 5-Business-Day cure period and deemed "
        "acceptance rule in Clause 6.4 apply to the milestone as a whole, but only if all mandatory deliverables, "
        "all Acceptance Criteria and all objective technical Definition of Done requirements have been met. "
        "Silence cannot cure an unmet Acceptance Criterion, an unmet Definition of Done requirement or a missing "
        "mandatory legal or regulatory approval. A story-level acceptance or rejection is not a separate "
        "milestone acceptance; milestone business acceptance remains a single milestone-level decision under this "
        "Clause 6."
    )
    return _require_and_replace(body, old_69, new_69, template="phase512a-clause-6.9")


def render_acceptance_process_phase512a(
    base_text: str, *, blueprint_id: str, blueprint_version: str, blueprint_sha256: str
) -> str:
    _require(str(base_text or ""), "1. Notice.", template="phase512a-acceptance-process")
    return (
        "1. Notice. The Vendor Delivery Lead issues a Milestone Completion Notice with evidence mapped to each "
        "Acceptance Criterion and each applicable Definition of Done requirement in Schedule 6 — Technical "
        f"Blueprint (identifier {blueprint_id}, version {blueprint_version}, SHA-256 {blueprint_sha256}). The "
        "notice confirms milestone completion; it is not a Customer acceptance decision.\n\n"
        "2. Demo. The milestone demo is held within 3 Business Days of the notice. The demo is a separate event "
        "and does not itself establish milestone business acceptance or payment entitlement.\n\n"
        "3. Decision. Acceptance is assessed separately for each milestone. All mandatory milestone deliverables "
        "must be supplied, all Acceptance Criteria of the relevant stories met, and all applicable Definition of "
        "Done requirements met before acceptance. Within 10 Business Days, starting only after a valid notice, "
        "delivery of the required evidence, the milestone demonstration and a reasonable opportunity to inspect, "
        "the Customer Project Sponsor either accepts in writing, or rejects in writing listing each failed "
        "Acceptance Criterion or Definition of Done requirement by story key. The product-owner's acceptance of "
        "the stories is part of this milestone business acceptance decision, not a technical story-readiness or "
        "completion criterion. Minor observations that are not non-conformities with a mandatory criterion may be "
        "recorded for later correction only when all mandatory criteria are met; they do not prevent acceptance. "
        "Any exception to an agreed Acceptance Criterion requires a prior written change of the requirement by "
        "authorised representatives under Clause 8 and cannot override a mandatory legal or regulatory "
        "requirement.\n\n"
        "4. Remediation. The Vendor fixes rejected items and resubmits within 10 Business Days.\n\n"
        "5. Non-response. If the Customer gives no decision within 10 Business Days, the Vendor issues a written "
        "Reminder Notice. The Customer then has a 5 Business Day cure period. If it still does not respond, the "
        "milestone is deemed accepted on the next Business Day. Deemed acceptance requires a completed milestone, "
        "all mandatory deliverables supplied, all Acceptance Criteria of the relevant stories, all applicable "
        "Definition of Done requirements met, the milestone demonstration held and the previously agreed notice "
        "procedure followed. Silence cannot cure an unmet technical criterion or a missing mandatory legal or "
        "regulatory approval. Mandatory statutory provisions remain unaffected, and deemed acceptance does not "
        "replace any mandatory regulatory approval.\n\n"
        "6. No acceptance by use. Testing, pilot deployment, partial operational use or business use of an "
        "individual deliverable does not, by itself, constitute acceptance of the entire milestone or trigger its "
        "payment. Remedies for undisclosed defects are preserved.\n\n"
        "7. Limits. Deemed acceptance releases payment only. It is not a regulatory approval by the Customer DPO, "
        "Customer Compliance Lead or Customer Legal Counsel.\n\n"
        "8. Escalation. A third rejection of the same milestone escalates to the Steering Committee.\n\n"
        "9. Success targets. The 40% close-time and 150-of-200 adoption targets are measured separately after "
        "go-live (Clause 4). They are never M1–M5 acceptance criteria. The post-launch actual availability result "
        "is not an M5 acceptance condition."
    )


def render_payment_triggers_phase512a(payments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    updated = copy.deepcopy(payments)
    for index, payment in enumerate(updated[:5]):
        if not isinstance(payment, dict):
            continue
        trigger = str(payment.get("trigger") or "")
        milestone = f"M{index + 1}"
        if index == 4:
            old = (
                f"Acceptance of {milestone} under Clause 6, whether actual or deemed, with all mandatory "
                "milestone deliverables supplied, all Acceptance Criteria of the relevant stories met and all "
                "applicable Definition of Done requirements met (partial or operational use alone does not "
                "trigger payment), and occurrence of the Go-Live Date."
            )
            new = (
                f"Acceptance of {milestone} under Clause 6, whether actual or deemed, is the milestone business "
                "acceptance event. Payment requires all mandatory milestone deliverables supplied, all Acceptance "
                "Criteria of the relevant stories met, all applicable Definition of Done requirements met, the "
                "milestone demonstration held and occurrence of the Go-Live Date. Technical completion or "
                "demonstration alone does not trigger payment. The product-owner's story acceptance is part of "
                "this business acceptance event. Partial or operational use alone does not trigger payment."
            )
        else:
            old = (
                f"Acceptance of {milestone} under Clause 6, whether actual or deemed, with all mandatory "
                "milestone deliverables supplied, all Acceptance Criteria of the relevant stories met and all "
                "applicable Definition of Done requirements met."
            )
            new = (
                f"Acceptance of {milestone} under Clause 6, whether actual or deemed, is the milestone business "
                "acceptance event. Payment requires all mandatory milestone deliverables supplied, all Acceptance "
                "Criteria of the relevant stories met, all applicable Definition of Done requirements met and the "
                "milestone demonstration held. Technical completion or demonstration alone does not trigger "
                "payment. The product-owner's story acceptance is part of this business acceptance event."
            )
        payment["trigger"] = _require_and_replace(
            trigger, old, new, template=f"phase512a-payment-trigger-{index + 1}"
        )
    if len(updated) >= 6 and isinstance(updated[5], dict):
        old_report = (
            "Payment follows Clause 4.6: a documented Customer dependency may release the report payment; "
            "Vendor failure keeps the affected payment pending; shared, external or disputed causes are "
            "escalated for documented resolution; payment is not conditional on achieving the 40% or "
            "150-of-200 targets."
        )
        new_report = (
            "Payment follows Clause 4.6: a documented Customer dependency may release the report payment; "
            "Vendor failure keeps the affected payment pending; for shared, external or disputed causes the "
            "undisputed part is paid on time, the Steering Committee reviews within 5 Business Days of written "
            "escalation and, absent agreement, an independent expert determines the disputed part within "
            "10 Business Days after appointment under the predefined appointment mechanism; no payment of 100% "
            "of a disputed amount occurs automatically merely because no decision is reached; payment is not "
            "conditional on achieving the 40% or 150-of-200 targets. The report payment is the same EUR 6,000 "
            "amount as Clause 23.3(c); no double payment and the total for the report never exceeds EUR 6,000."
        )
        updated[5]["trigger"] = _require_and_replace(
            str(updated[5].get("trigger") or ""),
            old_report,
            new_report,
            template="phase512a-payment-trigger-6",
        )
    return updated


def render_clause_10_phase512a(base_body: str) -> str:
    old = (
        "(h) make available all information necessary to demonstrate compliance with Article 28. The Vendor "
        "shall also allow audits by the Customer or its mandated auditor on 10 Business Days' notice, once per "
        "year and additionally after any personal data breach."
    )
    new = (
        "(h) make available all information necessary to demonstrate compliance with Article 28. The Vendor "
        "shall allow audits by the Customer or its mandated auditor:\n"
        "(i) once per calendar year on at least 10 Business Days' written notice;\n"
        "(ii) additionally, where reasonably necessary, where there are indications of non-compliance with this "
        "SOW or Article 28 GDPR, after any personal-data incident or personal data breach, or to verify the "
        "Vendor's Article 28 GDPR obligations;\n"
        "(iii) at the request of a competent supervisory authority; and\n"
        "(iv) the 10-Business-Day notice period does not prevent or delay an urgent audit required by a competent "
        "supervisory authority, by mandatory law, or to contain or investigate a personal-data incident; in such "
        "a case notice shall be given as soon as practicable and may be shortened or dispensed with to the extent "
        "required.\n"
        "Audits shall be conducted during Business Days with reasonable notice, shall not unreasonably interfere "
        "with the services, and the Vendor shall cooperate and provide the requested information and access. "
        "This paragraph does not limit any audit or information right required by law."
    )
    return _require_and_replace(str(base_body or ""), old, new, template="phase512a-clause-10.2h")


def render_clause_18_phase512a(base_body: str) -> str:
    body = str(base_body or "")
    body = _require_and_replace(
        body,
        "18.2 Availability target. The monthly availability target is 99.5%, or the figure the Customer confirms "
        "under Clause 5(g)(ii). If no different figure is confirmed, 99.5% applies.",
        "18.2 Availability target. The agreed SLA is a 99.5% monthly availability target. It is mandatory for this "
        "synthetic demonstration, is confirmed, is not preliminary and requires no separate or renewed Customer "
        "confirmation.",
        template="phase512a-clause-18.2",
    )
    old_188 = (
        "18.8 Service credits. For each full 0.1 percentage point by which availability falls below the target, "
        "the Vendor shall credit EUR 500, up to a maximum of EUR 3,000 per month. Service credits are the sole "
        "financial remedy for an availability shortfall. They do not affect Clause 23. The service-credit terms "
        "in this Clause and Schedule 4 become binding only once the Customer confirms them in writing under "
        "Clause 5(g)(v). If they are not confirmed, no service credit accrues and no service credit is deemed "
        "agreed by silence."
    )
    new_188 = (
        "18.8 Service credits. For each full 0.1 percentage point by which the measured monthly availability "
        "falls below the agreed 99.5% target, the Vendor shall credit EUR 500, up to a maximum of EUR 3,000 per "
        "calendar month. Only downtime not excluded under Clause 18.4 counts. Service credits are calculated "
        "automatically from the monthly availability figure measured under Clause 18.3; no Customer claim or "
        "separate confirmation is required. The number of full 0.1 percentage points is determined from the "
        "measured shortfall, disregarding any part below 0.1 percentage point. For a partial calendar month, "
        "availability is calculated over the minutes in the applicable part of that month and the same formula "
        "and monthly cap apply; no extrapolation to a full month is used. Service credits are the sole financial "
        "remedy for an availability shortfall and do not affect the Customer's termination rights under Clause 23 "
        "or any other right or remedy for breach."
    )
    return _require_and_replace(body, old_188, new_188, template="phase512a-clause-18.8")


def render_clause_21_phase512a(base_body: str) -> str:
    old = (
        "21.6 Commercial warranty-support terms. The existing severity-based fix times and support hours and "
        "response times remain as confirmed commercial terms for this synthetic demonstration. The availability "
        "target is 99.5% unless the Customer confirms a different figure under Clause 5(g)(ii); the service-credit "
        "amounts require written Customer confirmation under Clause 5(g)(v) and do not take effect until "
        "confirmed. No legal review is simulated."
    )
    new = (
        "21.6 Commercial warranty-support terms. The existing severity-based fix times and support hours and "
        "response times remain as confirmed commercial terms for this synthetic demonstration. The availability "
        "target is 99.5% monthly and the service credits in Clause 18.8 are confirmed for this synthetic "
        "demonstration; neither is preliminary and neither requires a separate or renewed Customer confirmation. "
        "No legal review is simulated."
    )
    return _require_and_replace(str(base_body or ""), old, new, template="phase512a-clause-21.6")


def render_clause_23_phase512a(base_body: str) -> str:
    marker = "23.4 Unlawful processing."
    new_c = (
        "(c) Where the Customer terminates for convenience under this Clause 23.3 and the termination is not "
        "caused by a Vendor breach, and the Success Measurement Report under Clause 4 has been delivered or is in "
        "progress, the Customer shall pay for the report work:\n"
        "(i) EUR 6,000 for a fully prepared, delivered and compliant Success Measurement Report, subject to "
        "Clause 4.6; or\n"
        "(ii) where the report is partially completed, the sum of the objectively completed and delivered "
        "components, each valued at EUR 1,500: data preparation and validation (25%); monthly-close performance "
        "analysis (25%); adoption metrics analysis (25%); and final report preparation and delivery (25%).\n"
        "A component is payable only if it was objectively completed and delivered. Unavailable metrics follow "
        "the documentation and allocation rules in Clauses 4.5 and 4.6. No double payment applies: amounts paid "
        "for the same report under Clause 4 or any other provision reduce the amount payable under this paragraph "
        "(c), the total payable for the Success Measurement Report shall never exceed EUR 6,000, and nothing is "
        "payable for Vendor obligations not performed. Payment under this paragraph (c) does not limit any other "
        "payment due under paragraphs (a) and (b) for other work.\n\n"
        "23.4 Unlawful processing."
    )
    return _require_and_replace(str(base_body or ""), marker, new_c, template="phase512a-clause-23.3c")


def render_schedule_1_phase512a(
    schedule: dict[str, Any], *, blueprint_id: str, blueprint_version: str, blueprint_sha256: str
) -> dict[str, Any]:
    result = copy.deepcopy(schedule)
    result["acceptance_basis"] = (
        "All mandatory milestone deliverables supplied; all Acceptance Criteria of the relevant stories and all "
        "applicable Definition of Done requirements met; the milestone demonstration held; and the Customer's "
        "milestone business acceptance (actual or deemed under Clause 6) completed before payment. Technical "
        "completion and demonstration alone do not entitle payment. Product-owner acceptance is part of business "
        "acceptance, not a technical completion criterion (Schedule 6 — Technical Blueprint, version "
        f"{blueprint_version})."
    )
    result["completion_basis"] = (
        "Technical story readiness and milestone completion are determined by all Acceptance Criteria and all "
        "applicable Definition of Done requirements; product-owner acceptance is part of business acceptance, not "
        "a technical completion criterion."
    )
    result["payment_entitlement"] = (
        "Payment entitlement arises only on milestone business acceptance under Clause 6, actual or deemed; "
        "technical completion or demonstration alone does not entitle payment."
    )
    result["blueprint_reference"] = (
        f"Schedule 6 — Technical Blueprint, identifier {blueprint_id}, version {blueprint_version}, SHA-256 "
        f"{blueprint_sha256}"
    )
    result["schedule_basis"] = (
        "Relative weeks from the Effective Date; no fixed calendar milestone dates in this revision."
    )
    post_delivery = result.get("post_delivery")
    if isinstance(post_delivery, dict):
        dependencies = list(post_delivery.get("customer_dependencies") or [])
        replaced = []
        for item in dependencies:
            text = str(item)
            if "Works council" in text or "works council" in text:
                text = (
                    "Documented Works Council agreement, applicable conciliation-committee decision, or documented "
                    "and legally reviewed non-applicability justification under Clause 13.5"
                )
            replaced.append(text)
        post_delivery["customer_dependencies"] = replaced
    return result


def render_schedule_4_phase512a(schedule: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(schedule)
    result["title"] = (
        "Service Level Schedule (availability 99.5% mandatory for this synthetic demonstration; service credits "
        "confirmed and calculated automatically)"
    )
    result["warranty_support_confirmation_status"] = "confirmed for synthetic demonstration by synthetic owner"
    result["warranty_legal_review_status"] = "pending"
    result["availability_target"] = "99.5% monthly (mandatory for this synthetic demonstration)"
    result["availability_status"] = (
        "confirmed; 99.5% monthly applies as a mandatory service level under Clause 18.2; not preliminary and no "
        "separate or renewed Customer confirmation is required"
    )
    result["service_credit_status"] = (
        "confirmed; calculated automatically under Clause 18.8 from measured availability; no separate Customer "
        "confirmation is required"
    )
    result["service_credit"] = (
        "EUR 500 per full 0.1 percentage point below the 99.5% monthly target, capped at EUR 3,000 per calendar "
        "month; the Clause 18.4 exclusions apply"
    )
    result["service_credit_rate_eur"] = 500
    result["service_credit_cap_eur"] = 3000
    result["service_credit_calculation"] = (
        "A service credit is EUR 500 multiplied by the number of full 0.1 percentage points by which measured "
        "monthly availability falls below 99.5%, subject to the EUR 3,000 calendar-month cap; only downtime not "
        "excluded under Clause 18.4 counts; no Customer claim or separate confirmation is required"
    )
    result["service_credit_partial_month"] = (
        "For a partial calendar month, availability is calculated over the minutes in the applicable part of that "
        "month and the same formula and monthly cap apply; no extrapolation to a full month is used"
    )
    result["termination_rights"] = (
        "Service credits are the sole financial remedy for an availability shortfall but do not affect the "
        "Customer's termination rights under Clause 23 or any other right or remedy for breach"
    )
    return result


def render_data_protection_field_phase512a(value: str) -> str:
    return _require_and_replace(
        str(value or ""),
        "The Customer has audit rights.",
        "The Customer has audit rights under Clause 10.2(h): an ordinary annual audit on at least 10 Business "
        "Days' written notice, and additional reasonably necessary audits where there are indications of "
        "non-compliance, after any personal-data incident or personal data breach, to verify Article 28 GDPR "
        "obligations, or at the request of a competent supervisory authority. The notice period does not prevent "
        "or delay an urgent mandatory audit.",
        template="phase512a-data-protection-audit",
    )


def render_termination_field_phase512a(value: str) -> str:
    marker = (
        "5. Convenience. The Customer may terminate on 15 Business Days' notice. It pays for accepted milestones, "
        "plus a pro-rata fee for the milestone in progress based on completed story points and their Acceptance "
        "Criteria, using the story points in Schedule 6 — Technical Blueprint, identifier "
        "TECH-BLUEPRINT-DEMO-FIN-001, version 1.1, SHA-256 "
        "7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae."
    )
    new = (
        marker
        + " On such a termination, where the Success Measurement Report under Clause 4 has been delivered or is in "
        "progress and the termination is not caused by a Vendor breach, Clause 23.3(c) applies: EUR 6,000 for a "
        "fully prepared, delivered and compliant report, or the objectively completed and delivered components at "
        "EUR 1,500 each as listed in Clause 23.3(c); no double payment, no payment for unperformed obligations and "
        "total never above EUR 6,000."
    )
    return _require_and_replace(str(value or ""), marker, new, template="phase512a-termination-convenience")


def render_phase512a_compliance_notes(
    document: dict[str, Any], *, blueprint_id: str, blueprint_version: str, blueprint_sha256: str
) -> list[str]:
    """Synchronise the notes whose claims changed in Phase 5.12A without inventing sources."""
    notes = [str(note) for note in document.get("compliance_notes") or []]
    updated: list[str] = []
    for note in notes:
        if note.startswith("EVIDENCE GAP for Clause 6 (Acceptance):"):
            updated.append(
                "EVIDENCE GAP for Clause 6 (Acceptance): Clause 6 cites fd9b26a56d42, which covers acceptance "
                "testing, deemed acceptance and warranty periods. The Phase 5.12A alignment (A1) separates "
                "technical story readiness, milestone completion, demonstration, milestone business acceptance and "
                "payment entitlement. Product-owner acceptance is part of milestone business acceptance and is "
                "not a technical story-readiness or completion criterion; all objective technical Definition of "
                "Done requirements and all Acceptance Criteria remain mandatory. The 10-Business-Day review, "
                "5-Business-Day reminder and deemed acceptance procedure remain drafting terms; silence cannot "
                "cure an unmet technical criterion or a missing mandatory legal or regulatory approval. The "
                "Blueprint v1.2 Definition of Done change is a contractual alignment to the Blueprint, not a "
                "claim of statutory support. No additional citation is asserted."
            )
        elif note.startswith("EVIDENCE GAP for Clause 18 (Service Levels):"):
            updated.append(
                "EVIDENCE GAP for Clause 18 (Service Levels): Clause 18 cites 884cdc7eefd9, 352286f16377. "
                "884cdc7eefd9 covers service levels, measurement and service credits; 352286f16377 covers "
                "service-credit application and the sole-financial-remedy wording. The 99.5% monthly availability "
                "target is confirmed as a mandatory service level for this synthetic demonstration under Clause "
                "18.2; it is not preliminary and no renewed or separate Customer confirmation is required. The "
                "service credits are confirmed and calculated automatically at EUR 500 per full 0.1 percentage "
                "point below the target, capped at EUR 3,000 per calendar month, with the Clause 18.4 exclusions "
                "applied; no separate confirmation is required. The response times, exclusions and support hours "
                "remain confirmed commercial terms. No new citation is asserted."
            )
        elif note.startswith("EVIDENCE GAP for Clause 21 (Warranty):"):
            updated.append(
                "EVIDENCE GAP for Clause 21 (Warranty): BGB §§ 434, 437, 634 and 634a were checked. The 90-day "
                "contractual Warranty Period, severity-specific fix times and exclusions are confirmed commercial "
                "terms for this synthetic demonstration; the 90-day period is not presented as automatically "
                "shortening statutory rights or limitation periods. Their interaction with statutory rights and "
                "limitation periods remains subject to qualified legal review (status: pending). Schedule 4 now "
                "states the confirmed mandatory 99.5% availability target and confirmed automatic service credits; "
                "the earlier default/pending-confirmation wording has been removed. No warranty citation was "
                "added; the gap remains explicit."
            )
        elif note.startswith("Technical Blueprint (Schedule 6):"):
            updated.append(
                "Technical Blueprint (Schedule 6): attached in full as Schedule 6 — Technical Blueprint, identifier "
                f"{blueprint_id}, version {blueprint_version}, SHA-256 {blueprint_sha256}. Version history is "
                "preserved: version 1.0 (SHA-256 e456fe3bc03d8830156e1df0f9c29433f69f233b5b76b93ad283a4a7b91818b2) "
                "and version 1.1 (SHA-256 7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae) remain "
                "recorded; version 1.2 applies to this Revision 7 candidate and is not accepted until the revision "
                "is accepted. Version 1.2 changes only the Definition of Done (removing the mandatory "
                "product-owner acceptance item from technical story-completion criteria and moving product-owner "
                "acceptance to milestone business acceptance), the REL-3 acceptance criteria and the "
                "availability/service-credit non-functional requirement, and the recorded version and change "
                "history. Story count (30), story points (163), milestones, dependencies, duration (12 weeks) and "
                "commercial parameters are unchanged. Any further Blueprint change requires a new revision and "
                "invalidates prior approval of the changed version."
            )
        elif note.startswith("Deemed acceptance under Clause 6 releases payment only."):
            updated.append(
                "Deemed acceptance under Clause 6 releases payment only and does not replace mandatory regulatory "
                "approvals. It applies only after all mandatory milestone deliverables, all Acceptance Criteria of "
                "the relevant stories, all applicable Definition of Done requirements and the milestone "
                "demonstration are complete, and the agreed notice procedure has been followed. Product-owner "
                "acceptance is part of business acceptance; silence cannot cure an unmet technical criterion or a "
                "missing mandatory legal or regulatory approval. It never substitutes for the regulatory approvals "
                "of the Customer DPO, the Customer Compliance Lead or the Customer Legal Counsel."
            )
        else:
            updated.append(note)
    updated.extend(
        [
            "Clause 4.6(d) — shared, external and disputed causes: the undisputed part remains payable on time; "
            "written escalation to the Steering Committee; review within 5 Business Days; absent agreement, an "
            "independent expert; predefined appointment mechanism (the President of the Chamber of Commerce and "
            "Industry for Berlin, with the DIS sole-expert appointment procedure as fallback); expert "
            "determination within 10 Business Days after appointment on the basis of documented performance, "
            "documented causes of data unavailability and party responsibility; the disputed part remains "
            "withheld pending determination and no payment of 100% occurs automatically merely because no "
            "decision is reached. This is a contractual drafting allocation; no new legal citation is asserted.",
            "Clause 23.3(c) — Success Measurement Report on Customer termination without Vendor breach: a fully "
            "prepared, delivered and compliant report is EUR 6,000 (subject to Clause 4.6); a partially completed "
            "report pays objectively completed and delivered components, each EUR 1,500: data preparation and "
            "validation (25%), monthly-close performance analysis (25%), adoption metrics analysis (25%) and "
            "final report preparation and delivery (25%); unavailable metrics follow Clauses 4.5 and 4.6; no "
            "double payment, no payment for unperformed obligations and total never above EUR 6,000. This is the "
            "same report fee as the payment schedule, not an additional fee; overall contract value EUR 120,000 "
            "unchanged. No new legal citation is asserted.",
            "Clause 10.2(h) — audit rights: the ordinary annual audit on at least 10 Business Days' written notice "
            "is retained; additional reasonably necessary audits are allowed where there are indications of "
            "non-compliance, after any personal-data incident or personal data breach, to verify Article 28 GDPR "
            "obligations, or at the request of a competent supervisory authority; the standard notice period does "
            "not prevent or delay an urgent mandatory audit. No new legal citation is asserted.",
            "Legal confirmations (A7): LG-1 sub-processor authorisation, LG-2 AI Act risk classification and "
            "production approval, LG-3 legal applicability of the liability caps, LG-4 Works Council agreement, "
            "conciliation-committee decision or legally reviewed non-applicability justification, qualified legal "
            "review and the actual Customer DPO confirmations remain separate conditions. No legal confirmation, "
            "approval or DPO decision is simulated by Revision 7, its schedules or its owner decisions. Signature "
            "eligibility remains blocked until mandatory conditions are met.",
        ]
    )
    return updated


__all__.extend(
    [
        "LIABILITY_COMMERCIAL_STATUS",
        "LIABILITY_CONFIRMATION_PREAMBLE_511",
        "LIABILITY_LEGAL_STATUS",
        "PHASE511_RULES_VERSION",
        "PHASE512A_RULES_VERSION",
        "PHASE512A_TEMPLATE_REGISTRY",
        "SIGNATURE_ELIGIBILITY_STATUS",
        "render_acceptance_process_phase511",
        "render_acceptance_process_phase512a",
        "render_clause_1_phase511",
        "render_clause_2_phase511",
        "render_clause_3_phase511",
        "render_clause_3_phase512a",
        "render_clause_4_phase511",
        "render_clause_4_phase512a",
        "render_clause_5_phase511",
        "render_clause_5_phase512a",
        "render_clause_6_phase511",
        "render_clause_6_phase512a",
        "render_clause_8_phase511",
        "render_clause_10_phase511",
        "render_clause_10_phase512a",
        "render_clause_13_phase511",
        "render_clause_14_phase511",
        "render_clause_15_phase511",
        "render_clause_16_phase511",
        "render_clause_18_phase511",
        "render_clause_18_phase512a",
        "render_clause_21_phase511",
        "render_clause_21_phase512a",
        "render_clause_22_phase511",
        "render_clause_23_phase511",
        "render_clause_23_phase512a",
        "render_clause_24_phase511",
        "render_data_protection_field_phase511",
        "render_data_protection_field_phase512a",
        "render_intellectual_property_field_phase511",
        "render_liability_reference_phase511",
        "render_payment_triggers_phase511",
        "render_payment_triggers_phase512a",
        "render_phase511_compliance_notes",
        "render_phase512a_compliance_notes",
        "render_schedule_1_phase511",
        "render_schedule_1_phase512a",
        "render_schedule_2_phase511",
        "render_schedule_4_phase511",
        "render_schedule_4_phase512a",
        "render_schedule_5_phase511",
        "render_termination_field_phase511",
        "render_termination_field_phase512a",
    ]
)
