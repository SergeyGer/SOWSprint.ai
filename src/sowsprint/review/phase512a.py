"""Phase 5.12A deterministic Revision 7 preparation for the synthetic SOW scenario.

The module implements owner decisions A1 to A8 as versioned templates on top of
the carried Revision 6 content while preserving the working Revision 1 lineage.
It makes no model, network or store call, and it never simulates a legal or
Customer confirmation.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Mapping, Sequence
from decimal import ROUND_FLOOR, Decimal
from typing import Any

from .clause_templates import (
    PHASE512A_RULES_VERSION,
    render_acceptance_process_phase512a,
    render_clause_3_phase512a,
    render_clause_4_phase512a,
    render_clause_5_phase512a,
    render_clause_6_phase512a,
    render_clause_10_phase512a,
    render_clause_18_phase512a,
    render_clause_21_phase512a,
    render_clause_23_phase512a,
    render_data_protection_field_phase512a,
    render_payment_triggers_phase512a,
    render_phase512a_compliance_notes,
    render_schedule_1_phase512a,
    render_schedule_4_phase512a,
    render_termination_field_phase512a,
)
from .phase59 import (
    EXPECTED_PAYMENT_AMOUNTS,
    EXPECTED_PAYMENT_PERCENTAGES,
    EXPECTED_TOTAL_EUR,
    _eur_amounts,
    _percentages,
    commercial_integrity_report,
)
from .phase511 import (
    BLUEPRINT_BASELINE_SHA256,
    BLUEPRINT_ID,
    LEGAL_GATES,
    UPDATED_OPEN_ITEMS,
    _criterion_text,
    _flatten_paths,
    _legacy_targets_phase511,
    _schedule,
    _schedule1,
    blueprint_sha,
    recurrence_control_report_phase511,
)

PHASE512A_RECORD_VERSION = "5.12A-1"
BLUEPRINT_BASELINE_VERSION = "1.0"
BLUEPRINT_PREVIOUS_VERSION = "1.1"
BLUEPRINT_VERSION = "1.2"
BLUEPRINT_PREVIOUS_SHA256 = "7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae"
BLUEPRINT_SCHEDULE_ID = "Schedule 6"
CANDIDATE_REVISION = 7
CANDIDATE_DOCUMENT_REVISION = 6
TARGET_REVISION = 1
CARRIED_REFERENCE_REVISION = 6
SERVICE_CREDIT_RATE_EUR = 500
SERVICE_CREDIT_STEP_PP = Decimal("0.1")
SERVICE_CREDIT_MONTHLY_CAP_EUR = 3_000
SERVICE_CREDIT_TARGET_PERCENT = Decimal("99.5")

PHASE512A_OPEN_ITEMS = (
    "Open items that need further input are limited to the AI Act risk classification; the liability caps are "
    "commercially confirmed for this synthetic demonstration with legal review pending, and the 99.5% monthly "
    "availability target and service credits are confirmed for this synthetic demonstration. Each open parameter "
    "is modelled as an explicit configurable or flagged field rather than guessed."
)

OBJECTIVE_DEFINITION_OF_DONE = (
    "All acceptance criteria of the story pass in an automated test or are verified in a documented manual test "
    "with evidence attached.",
    "Code is peer-reviewed, merged to main through CI with all quality gates green, and deployed to staging.",
    "No new critical or high security findings; the schema deny-list and no-identifier scans pass.",
    "Relevant documentation (API docs, runbooks, compliance artefacts) is updated and versioned in the repository.",
    "Audit logging is in place for any new security-relevant action.",
)

OLD_PRODUCT_OWNER_DOD = "The product owner has accepted the story in the milestone demo."

OWNER_DECISIONS: tuple[dict[str, Any], ...] = (
    {
        "id": "A1",
        "record_version": PHASE512A_RECORD_VERSION,
        "title": "Definition of Done, product-owner acceptance and payment entitlement",
        "refines_answers": ["clar-323b50ff0748e6ea", "clar-ad69c1e5bea8c09c"],
        "refines_owner_decisions": ["OD-8", "OD-9"],
        "refines_findings": ["phase5.11 audit-2 finding 1 (DoD / product-owner acceptance)"],
        "decision": (
            "Issue Blueprint v1.2 while preserving version 1.0 and 1.1 with their SHA-256 values and change "
            "history. Separate technical story readiness, completion of Acceptance Criteria and technical "
            "Definition of Done, demonstration, milestone business acceptance by the Customer and entitlement to "
            "the corresponding payment. Remove the mandatory product-owner decision at the demonstration from the "
            "technical story-completion criteria and move it to business acceptance; all objective technical "
            "criteria remain mandatory. Keep the 10-Business-Day review, written reminder, additional "
            "5-Business-Day period and deemed acceptance only when all mandatory conditions are met and no "
            "reasoned rejection was given. Customer silence cannot cure unmet technical criteria or mandatory "
            "legal approvals. Remove the circularity where milestone completion required product-owner "
            "acceptance while acceptance required a completed milestone. Keep 30 stories, 163 story points, five "
            "milestones, cost and duration."
        ),
        "implementation": (
            "Blueprint v1.2 Definition of Done (five objective technical items; product-owner item removed); "
            "Clauses 3.2, 3.3, 6.1, 6.2, 6.4 and 6.9; structured acceptance_process; payment triggers M1–M5; "
            "Schedule 1; Schedule 6; compliance notes; PDF. Clauses 1, 2, 3, 6 and 23 reference Blueprint v1.2."
        ),
        "legal_gate": "None added; mandatory legal and regulatory approvals remain separate and unaffected.",
        "commercial_change": False,
        "status": "implemented_in_revision_7_candidate",
    },
    {
        "id": "A2",
        "record_version": PHASE512A_RECORD_VERSION,
        "title": "Availability 99.5% monthly as a confirmed mandatory demo metric",
        "refines_answers": [],
        "refines_owner_decisions": [],
        "refines_findings": [
            "phase5.11 audit-1 finding 4 (availability / service-credit ambiguity)",
            "phase5.11 audit-2 finding 2 (availability target vs Blueprint REL-3)",
        ],
        "decision": (
            "Confirm 99.5% monthly availability as a mandatory metric for the synthetic demonstration. Remove "
            "wording that it is preliminary or requires renewed commercial confirmation. Keep the existing "
            "measurement methods and exclusions. The post-launch actual availability result remains separate and "
            "is not an M5 acceptance condition."
        ),
        "implementation": (
            "Blueprint REL-3 acceptance criteria and availability NFR; Clauses 3.3, 5, 18.2 and 21.6; "
            "Schedule 4; assumptions; compliance notes; Schedule 6; PDF. Availability is no longer a Customer "
            "confirmation dependency under Clause 5(g)."
        ),
        "legal_gate": "None added; measurement, exclusions and statutory rights remain unaffected.",
        "commercial_change": False,
        "status": "confirmed_for_synthetic_demo",
    },
    {
        "id": "A3",
        "record_version": PHASE512A_RECORD_VERSION,
        "title": "Service credits confirmed and calculated automatically",
        "refines_answers": [],
        "refines_owner_decisions": [],
        "refines_findings": [
            "phase5.11 audit-1 finding 4 (service-credit no-credit fallback)",
            "phase5.11 open owner decision 5 (service-credit confirmation)",
        ],
        "decision": (
            "Confirm EUR 500 for each full 0.1 percentage point below the agreed SLA, a maximum of EUR 3,000 per "
            "calendar month, the agreed downtime exclusions and the existing termination rights. Confirm that the "
            "credits are calculated automatically and require no separate Customer confirmation. Add automatic "
            "calculation tests including boundary values, a partial month and the maximum compensation."
        ),
        "implementation": (
            "Clauses 5(g), 18.8 and 21.6; Schedule 4 rate, cap, formula, partial-month and termination-rights "
            "fields; compliance notes; deterministic calculate_service_credit function; tests. No change to "
            "EUR 120,000 or the six payments."
        ),
        "legal_gate": "None added; the sole-financial-remedy wording and termination rights are preserved.",
        "commercial_change": False,
        "status": "confirmed_for_synthetic_demo",
    },
    {
        "id": "A4",
        "record_version": PHASE512A_RECORD_VERSION,
        "title": "Clause 4.6(d) shared, external and disputed causes",
        "refines_answers": ["clar-cc97f81c4a5bbb0d", "clar-0ebadc4b9000ef47"],
        "refines_owner_decisions": ["OD-5"],
        "refines_findings": ["phase5.11 audit-2 finding 4 (Clause 4.6(d) disputed-cause fallback)"],
        "decision": (
            "Undisputed parts are paid on time. The Steering Committee reviews a written escalation within "
            "5 Business Days. If no agreement is reached, the disputed part is referred to an independent expert "
            "who determines it within 10 Business Days after appointment under a predefined appointment mechanism "
            "that applies absent party agreement. The expert allocates the disputed amount on the documented "
            "performance, causes of data unavailability and party responsibility. Keep the prior "
            "Customer-dependency and Vendor-failure rules. No automatic payment of 100% of a disputed amount "
            "merely because no decision is reached."
        ),
        "implementation": (
            "Clause 4.6(d) and 4.6(f); payment trigger 6; compliance notes; PDF. Clauses 4.6(b) and 4.6(c) are "
            "preserved. The predefined mechanism uses the President of the Chamber of Commerce and Industry for "
            "Berlin, with the DIS sole-expert appointment procedure as fallback."
        ),
        "legal_gate": "No legal applicability is asserted for the expert mechanism; no new citation is added.",
        "commercial_change": False,
        "status": "implemented_in_revision_7_candidate",
    },
    {
        "id": "A5",
        "record_version": PHASE512A_RECORD_VERSION,
        "title": "Clause 23.3 Success Measurement Report on Customer termination without Vendor breach",
        "refines_answers": ["clar-2f49050f177f1b51", "clar-cc97f81c4a5bbb0d"],
        "refines_owner_decisions": ["OD-5"],
        "refines_findings": ["phase5.11 audit-2 finding 5 (Clause 23.3 success-report fee)"],
        "decision": (
            "A fully prepared, delivered and compliant Success Measurement Report is EUR 6,000, subject to "
            "Clause 4.6. A partially completed report pays the objectively completed and delivered components: data "
            "preparation and validation 25% / EUR 1,500; monthly-close performance analysis 25% / EUR 1,500; "
            "adoption metrics analysis 25% / EUR 1,500; final report preparation and delivery 25% / EUR 1,500. "
            "Unavailable metrics follow the prior documentation and allocation rules. No double payment, no "
            "payment for unperformed Vendor obligations, and the total never exceeds EUR 6,000. The overall "
            "contract budget remains EUR 120,000."
        ),
        "implementation": (
            "Clause 23.3(c); Clause 4.6(f); termination summary; payment trigger 6; compliance notes; PDF. The "
            "EUR 6,000 is the same report fee as the payment schedule, not an additional fee."
        ),
        "legal_gate": "No new legal gate; the provision is a contractual payment allocation.",
        "commercial_change": True,
        "commercial_effect": (
            "Adds a component allocation inside the existing EUR 6,000 report fee; total contract value and the "
            "six-payment schedule are unchanged."
        ),
        "status": "implemented_in_revision_7_candidate",
    },
    {
        "id": "A6",
        "record_version": PHASE512A_RECORD_VERSION,
        "title": "Clause 10.2(h) audit rights",
        "refines_answers": ["clar-9bbfd39d702b5748"],
        "refines_owner_decisions": ["OD-15"],
        "refines_findings": ["phase5.11 audit-2 finding 3 (Clause 10.2(h) audit rights)"],
        "decision": (
            "Keep the ordinary annual audit schedule. Additionally allow reasonably necessary audits where there "
            "are indications of non-compliance, after personal-data incidents, to verify Article 28 GDPR "
            "obligations, or at a competent supervisory authority's request. The standard prior-notice period "
            "must not prevent or delay an urgent mandatory audit."
        ),
        "implementation": (
            "Clause 10.2(h); structured data_protection field; compliance notes; PDF. No new citation is added."
        ),
        "legal_gate": (
            "No legal approval is asserted; qualified legal review of the audit terms remains part of the "
            "separate legal conditions."
        ),
        "commercial_change": False,
        "status": "implemented_in_revision_7_candidate",
    },
    {
        "id": "A7",
        "record_version": PHASE512A_RECORD_VERSION,
        "title": "Legal confirmations remain separate and are never simulated",
        "refines_answers": ["clar-9bbfd39d702b5748"],
        "refines_owner_decisions": [
            "OD-1",
            "OD-2",
            "OD-3",
            "OD-6",
            "OD-7",
            "OD-10",
            "OD-11",
            "OD-14",
            "OD-15",
        ],
        "refines_findings": ["phase5.11 open legal gates LG-1 to LG-4 and DPO approvals"],
        "decision": (
            "LG-1 to LG-4, qualified legal review and the actual Customer DPO confirmations remain separate "
            "conditions. Never simulate them. Revision 7 closes no legal gate and records no legal confirmation, "
            "DPO approval, Compliance Lead sign-off or legal-counsel confirmation."
        ),
        "implementation": (
            "Owner-decision record, legal-gates block, compliance notes and Schedule 5 retain the separate "
            "statuses. LG-3 legal review remains pending and signature eligibility remains blocked."
        ),
        "legal_gate": (
            "LG-1 OPEN; LG-2 OPEN; LG-3 legal review pending; LG-4 OPEN; qualified legal review and actual "
            "Customer DPO approvals remain open conditions."
        ),
        "commercial_change": False,
        "status": "recorded_no_gate_closed",
    },
    {
        "id": "A8",
        "record_version": PHASE512A_RECORD_VERSION,
        "title": "Deterministic Revision 7 candidate preparation",
        "refines_answers": [],
        "refines_owner_decisions": [
            "OD-1",
            "OD-2",
            "OD-3",
            "OD-4",
            "OD-5",
            "OD-6",
            "OD-7",
            "OD-8",
            "OD-9",
            "OD-10",
            "OD-11",
            "OD-12",
            "OD-13",
            "OD-14",
            "OD-15",
        ],
        "refines_findings": ["phase5.11 open owner decisions 1 to 5"],
        "decision": (
            "Build Revision 7 deterministically from the Revision 1 lineage and the confirmed Revision 6 "
            "content carried forward, with preserved lineage and versioned A1 to A7 decisions. Keep Revisions 1 "
            "to 6 unchanged. Revision 7 remains a candidate: not audited by any paid call, not accepted, not "
            "working. Preserve all prior confirmed fixes and commercial protections: EUR 120,000; six payments "
            "18/24/30/18/24/6k; 100%; pro-rata rules; confirmed demo caps with legal review pending; Schedule 6 "
            "Blueprint v1.2; all six appendices in the PDF."
        ),
        "implementation": (
            "Phase 5.12A deterministic builder, templates, validations, Revision 7 candidate JSON and PDF with "
            "six appendices, diffs, findings/commercial matrix, Blueprint v1.2 artifact, regression tests and "
            "report. No revision row is inserted; no historical row or artifact is modified."
        ),
        "legal_gate": "No gate closed and no approval or publication requested.",
        "commercial_change": False,
        "status": "candidate_only_not_audited_not_working",
    },
)

FINDINGS_MATRIX: tuple[dict[str, Any], ...] = (
    {
        "id": "P511-A2-F1",
        "source": "Phase 5.11 audit 2 finding 1",
        "finding": "Definition of Done required product-owner acceptance at the demo while Clause 6.9 allowed a story-level deemed decision; Clause 3.2 completion and Clause 6.4 acceptance were circular.",
        "decision": "A1",
        "treatment": "Blueprint v1.2 removes the product-owner item from the technical Definition of Done; product-owner acceptance is part of milestone business acceptance; Clause 3.2 and Clause 6 separate technical readiness, completion, demonstration, business acceptance and payment entitlement.",
        "status": "addressed_in_revision_7_candidate",
    },
    {
        "id": "P511-A1-F4",
        "source": "Phase 5.11 audit 1 finding 4",
        "finding": "Availability and service-credit wording was ambiguous and required Customer confirmation.",
        "decision": "A2, A3",
        "treatment": "99.5% monthly availability and the EUR 500 / EUR 3,000 service-credit terms are confirmed for the synthetic demonstration and calculated automatically; all Customer-confirmation fallback wording is removed.",
        "status": "addressed_in_revision_7_candidate",
    },
    {
        "id": "P511-A2-F2",
        "source": "Phase 5.11 audit 2 finding 2",
        "finding": "Clause 18.2 / Schedule 4 and Blueprint REL-3 disagreed on whether 99.5% was binding or required confirmation.",
        "decision": "A2",
        "treatment": "REL-3, the availability NFR, Clause 18.2, Clause 21.6, Schedule 4, assumptions and notes now state the same confirmed mandatory 99.5% monthly target.",
        "status": "addressed_in_revision_7_candidate",
    },
    {
        "id": "P511-A2-F3",
        "source": "Phase 5.11 audit 2 finding 3",
        "finding": "Clause 10.2(h) allowed only one annual audit plus post-breach audits.",
        "decision": "A6",
        "treatment": "The annual audit is retained and additional reasonably necessary audits are allowed on indications of non-compliance, after personal-data incidents, to verify Article 28 or at a supervisory authority's request; urgent mandatory audits override the notice period.",
        "status": "addressed_in_revision_7_candidate",
    },
    {
        "id": "P511-A2-F4",
        "source": "Phase 5.11 audit 2 finding 4",
        "finding": "Clause 4.6(d) shared/external/disputed causes had no resolution deadline or objective fallback allocation.",
        "decision": "A4",
        "treatment": "Undisputed parts are paid on time; Steering Committee review within 5 Business Days; predefined independent-expert appointment; determination within 10 Business Days after appointment; no automatic 100% payment.",
        "status": "addressed_in_revision_7_candidate",
    },
    {
        "id": "P511-A2-F5",
        "source": "Phase 5.11 audit 2 finding 5",
        "finding": "Clause 23.3 did not state the fee for a delivered or partially completed Success Measurement Report on convenience termination.",
        "decision": "A5",
        "treatment": "Clause 23.3(c) states EUR 6,000 for a compliant delivered report and four objectively completed and delivered components at EUR 1,500 / 25% each; no double payment and a EUR 6,000 ceiling.",
        "status": "addressed_in_revision_7_candidate",
    },
    {
        "id": "P511-OPEN-5",
        "source": "Phase 5.11 report open owner decision 5",
        "finding": "The service-credit confirmation itself remained outstanding.",
        "decision": "A3",
        "treatment": "Confirmed for the synthetic demo; automatic formula, calendar-month cap, exclusions, partial-month rule and termination rights synchronised; boundary tests added.",
        "status": "addressed_in_revision_7_candidate",
    },
    {
        "id": "P511-LEGAL",
        "source": "Phase 5.11 open legal gates",
        "finding": "LG-1 to LG-4, qualified legal review and actual Customer DPO/Compliance Lead/Legal Counsel confirmations remain open.",
        "decision": "A7",
        "treatment": "No legal gate is closed, no approval is simulated and signature eligibility remains blocked until mandatory conditions are met.",
        "status": "remains_open_not_simulated",
    },
)


def _sha(value: object) -> str:
    if isinstance(value, str):
        material = value
    else:
        material = json.dumps(
            value, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False
        )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def calculate_service_credit(
    *,
    availability_percent: float | Decimal | None = None,
    period_minutes: int | None = None,
    downtime_minutes: int | None = None,
    partial_month: bool = False,
    target_percent: float | Decimal = SERVICE_CREDIT_TARGET_PERCENT,
    rate_eur: int = SERVICE_CREDIT_RATE_EUR,
    step_percentage_points: float | Decimal = SERVICE_CREDIT_STEP_PP,
    monthly_cap_eur: int = SERVICE_CREDIT_MONTHLY_CAP_EUR,
) -> dict[str, Any]:
    """Calculate the Clause 18.8 service credit deterministically.

    Availability is either supplied directly or derived from the applicable
    measurement minutes and excluded downtime minutes.  For a partial calendar
    month the denominator is the applicable time in that part of the month; the
    credit is not extrapolated to a full month.  The formula counts only full
    0.1-percentage-point steps and applies the calendar-month cap.
    """
    if availability_percent is None:
        if period_minutes is None or downtime_minutes is None:
            raise ValueError("provide availability_percent or both period_minutes and downtime_minutes")
        if period_minutes <= 0:
            raise ValueError("period_minutes must be positive")
        if downtime_minutes < 0:
            raise ValueError("downtime_minutes must not be negative")
        if downtime_minutes > period_minutes:
            raise ValueError("downtime_minutes must not exceed period_minutes")
        availability = (
            (Decimal(period_minutes) - Decimal(downtime_minutes))
            / Decimal(period_minutes)
            * Decimal(100)
        )
    else:
        availability = Decimal(str(availability_percent))
    target = Decimal(str(target_percent))
    step = Decimal(str(step_percentage_points))
    if step <= 0:
        raise ValueError("step_percentage_points must be positive")
    shortfall = max(Decimal(0), target - availability)
    full_steps = int((shortfall / step).to_integral_value(rounding=ROUND_FLOOR))
    calculated = full_steps * rate_eur
    credit = min(calculated, monthly_cap_eur)
    return {
        "availability_percent": float(availability),
        "target_percent": float(target),
        "shortfall_percentage_points": float(shortfall),
        "full_steps": full_steps,
        "rate_eur": rate_eur,
        "calculated_credit_eur": calculated,
        "monthly_cap_eur": monthly_cap_eur,
        "credit_eur": credit,
        "cap_applied": calculated > monthly_cap_eur,
        "partial_month": partial_month,
        "period_minutes": period_minutes,
        "downtime_minutes": downtime_minutes,
    }


def apply_phase512a_blueprint_decisions(previous_blueprint: Mapping[str, Any]) -> dict[str, Any]:
    """Build Blueprint v1.2 from the carried v1.1 content (A1, A2, A3)."""
    previous = copy.deepcopy(dict(previous_blueprint))
    previous_sha = blueprint_sha(previous)
    if previous_sha != BLUEPRINT_PREVIOUS_SHA256:
        raise ValueError("the carried Blueprint is not the expected version 1.1 content")
    if UPDATED_OPEN_ITEMS not in str(previous.get("solution_overview") or ""):
        raise ValueError("previous Blueprint solution overview does not contain the expected open-items sentence")
    blueprint = previous

    overview = str(blueprint.get("solution_overview") or "")
    blueprint["solution_overview"] = overview.replace(UPDATED_OPEN_ITEMS, PHASE512A_OPEN_ITEMS, 1)

    rel3 = _find_story(blueprint, "REL-3")
    criteria = list(rel3.get("acceptance_criteria") or [])
    if not criteria or "99.5% monthly target is proposed" not in json.dumps(criteria[0]):
        raise ValueError("REL-3 does not carry the expected preliminary availability wording")
    rel3["acceptance_criteria"] = [
        {
            "given": "the 99.5% monthly availability target confirmed for this synthetic demonstration",
            "when": "the SLA is drafted",
            "then": (
                "it states the mandatory 99.5% target, the 60-second probe measurement method, the Clause 18.4 "
                "exclusions, support hours, incident response times and remedies including the service credits "
                "of EUR 500 per full 0.1 percentage point below target capped at EUR 3,000 per calendar month, "
                "and no figure is left blank or left to renewed confirmation"
            ),
        },
        *criteria[1:],
    ]

    nfr = list(blueprint.get("non_functional_requirements") or [])
    availability_index = next(
        (index for index, item in enumerate(nfr) if str(item).startswith("Availability:")), None
    )
    if availability_index is None or "99.5% proposed" not in str(nfr[availability_index]):
        raise ValueError("Blueprint availability NFR does not carry the expected preliminary wording")
    nfr[availability_index] = (
        "Availability: monthly availability is a confirmed mandatory 99.5% target for this synthetic "
        "demonstration, measured by 60-second synthetic probes with the Clause 18.4 exclusions; the target is "
        "not preliminary and requires no renewed confirmation; RPO of 15 minutes or less (point-in-time "
        "recovery) and RTO of 4 hours or less."
    )
    blueprint["non_functional_requirements"] = nfr

    dod = list(blueprint.get("definition_of_done") or [])
    if OLD_PRODUCT_OWNER_DOD not in dod or len(dod) != 6:
        raise ValueError("Definition of Done does not carry the expected product-owner item")
    blueprint["definition_of_done"] = [item for item in dod if item != OLD_PRODUCT_OWNER_DOD]
    if blueprint["definition_of_done"] != list(OBJECTIVE_DEFINITION_OF_DONE):
        raise ValueError("the five objective Definition of Done items are not unchanged")

    blueprint["version"] = BLUEPRINT_VERSION
    blueprint["version_history"] = [
        {
            "version": BLUEPRINT_BASELINE_VERSION,
            "sha256": BLUEPRINT_BASELINE_SHA256,
            "recorded_in": "Phase 5.10 Technical Blueprint baseline",
            "status": "superseded; preserved for history",
        },
        {
            "version": BLUEPRINT_PREVIOUS_VERSION,
            "sha256": BLUEPRINT_PREVIOUS_SHA256,
            "recorded_in": "Phase 5.11 Revision 6 Schedule 6",
            "status": "superseded by version 1.2; preserved for history",
        },
    ]
    blueprint["change_history"] = [
        {
            "version": BLUEPRINT_VERSION,
            "phase": "5.12A",
            "prior_version": BLUEPRINT_PREVIOUS_VERSION,
            "prior_sha256": BLUEPRINT_PREVIOUS_SHA256,
            "owner_decisions": ["A1", "A2", "A3"],
            "changes": [
                (
                    "Definition of Done: removed the mandatory product-owner acceptance item from technical "
                    "story-completion criteria and moved product-owner acceptance to milestone business acceptance "
                    "under Clause 6; the five objective technical criteria remain mandatory."
                ),
                (
                    "REL-3: confirmed the 99.5% monthly availability target as mandatory for this synthetic "
                    "demonstration, removed preliminary/renewed-confirmation wording and recorded the confirmed "
                    "service credits."
                ),
                (
                    "Non-functional requirements: availability changed from a proposed/pending target to the "
                    "confirmed mandatory 99.5% monthly target."
                ),
                (
                    "Solution overview: the only remaining open input is the AI Act risk classification; the "
                    "liability caps, availability target and service credits are confirmed for the synthetic "
                    "demonstration with legal review of the caps pending."
                ),
            ],
        }
    ]
    return blueprint


def _find_story(blueprint: Mapping[str, Any], key: str) -> dict[str, Any]:
    for milestone in blueprint.get("milestones") or []:
        for epic in milestone.get("epics") or []:
            for story in epic.get("stories") or []:
                if str(story.get("key")) == key:
                    return story
    raise ValueError(f"blueprint story not found: {key}")


def blueprint_identity_phase512a(blueprint: Mapping[str, Any]) -> dict[str, str]:
    return {
        "blueprint_id": BLUEPRINT_ID,
        "blueprint_version": BLUEPRINT_VERSION,
        "blueprint_sha256": blueprint_sha(blueprint),
        "previous_blueprint_version": BLUEPRINT_PREVIOUS_VERSION,
        "previous_blueprint_sha256": BLUEPRINT_PREVIOUS_SHA256,
        "baseline_blueprint_version": BLUEPRINT_BASELINE_VERSION,
        "baseline_blueprint_sha256": BLUEPRINT_BASELINE_SHA256,
    }


def validate_blueprint_change_phase512a(
    previous: Mapping[str, Any], updated: Mapping[str, Any]
) -> dict[str, Any]:
    """Prove that v1.2 changes only the A1/A2/A3 Blueprint surfaces."""
    before = _flatten_paths(dict(previous))
    after = _flatten_paths(dict(updated))
    changed_paths = [
        key for key in sorted(set(before) | set(after)) if before.get(key) != after.get(key)
    ]
    allowed_prefixes = (
        "version",
        "version_history",
        "change_history",
        "definition_of_done",
        "milestones[4].epics[0].stories[2].acceptance_criteria",
        "non_functional_requirements",
        "solution_overview",
    )
    unauthorised = [
        path
        for path in changed_paths
        if not any(path.startswith(prefix) for prefix in allowed_prefixes)
    ]
    previous_stories = _stories(previous)
    updated_stories = _stories(updated)
    previous_dod = list(previous.get("definition_of_done") or [])
    updated_dod = list(updated.get("definition_of_done") or [])
    expected_dod = [item for item in previous_dod if item != OLD_PRODUCT_OWNER_DOD]
    previous_nfr = list(previous.get("non_functional_requirements") or [])
    updated_nfr = list(updated.get("non_functional_requirements") or [])
    changed_nfr = [
        index for index, (old, new) in enumerate(zip(previous_nfr, updated_nfr, strict=False)) if old != new
    ]
    all_non_rel3_content_unchanged = all(
        old == new
        for old, new in zip(previous_stories, updated_stories, strict=False)
        if old.get("key") != "REL-3"
    )
    checks = {
        "previous_sha_known": blueprint_sha(previous) == BLUEPRINT_PREVIOUS_SHA256,
        "only_allowed_paths_changed": not unauthorised,
        "version_is_1_2": updated.get("version") == BLUEPRINT_VERSION,
        "version_history_preserves_1_0_and_1_1": updated.get("version_history")
        == [
            {
                "version": BLUEPRINT_BASELINE_VERSION,
                "sha256": BLUEPRINT_BASELINE_SHA256,
                "recorded_in": "Phase 5.10 Technical Blueprint baseline",
                "status": "superseded; preserved for history",
            },
            {
                "version": BLUEPRINT_PREVIOUS_VERSION,
                "sha256": BLUEPRINT_PREVIOUS_SHA256,
                "recorded_in": "Phase 5.11 Revision 6 Schedule 6",
                "status": "superseded by version 1.2; preserved for history",
            },
        ],
        "definition_of_done_is_five_objective_items": updated_dod
        == expected_dod
        == list(OBJECTIVE_DEFINITION_OF_DONE),
        "definition_of_done_removed_only_product_owner_item": len(previous_dod) == len(updated_dod) + 1
        and OLD_PRODUCT_OWNER_DOD in previous_dod
        and OLD_PRODUCT_OWNER_DOD not in updated_dod,
        "only_availability_nfr_changed": len(previous_nfr) == len(updated_nfr) and changed_nfr == [7],
        "story_points_unchanged": [story.get("story_points") for story in previous_stories]
        == [story.get("story_points") for story in updated_stories],
        "dependencies_unchanged": [story.get("depends_on") for story in previous_stories]
        == [story.get("depends_on") for story in updated_stories],
        "story_count_and_keys_unchanged": [story.get("key") for story in previous_stories]
        == [story.get("key") for story in updated_stories],
        "non_rel3_story_content_unchanged": all_non_rel3_content_unchanged,
        "rel3_key_unchanged": "REL-3" in [story.get("key") for story in updated_stories],
        "solution_overview_only_owner_sync": str(updated.get("solution_overview") or "")
        == str(previous.get("solution_overview") or "").replace(
            UPDATED_OPEN_ITEMS, PHASE512A_OPEN_ITEMS, 1
        ),
        "milestones_and_estimates_unchanged": (
            updated.get("estimated_total_points"),
            updated.get("estimated_duration_weeks"),
            len(updated.get("milestones") or []),
        )
        == (
            previous.get("estimated_total_points"),
            previous.get("estimated_duration_weeks"),
            len(previous.get("milestones") or []),
        ),
        "change_history_names_a1_a2_a3": updated.get("change_history")
        and updated["change_history"][0].get("owner_decisions") == ["A1", "A2", "A3"],
    }
    return {
        "ok": all(checks.values()),
        "checks": checks,
        "previous_sha256": blueprint_sha(previous),
        "candidate_sha256": blueprint_sha(updated),
        "changed_paths": changed_paths,
        "unauthorised_changed_paths": unauthorised,
    }


def _stories(blueprint: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [
        story
        for milestone in blueprint.get("milestones") or []
        for epic in milestone.get("epics") or []
        for story in epic.get("stories") or []
    ]


def build_schedule_6_phase512a(blueprint: Mapping[str, Any]) -> dict[str, Any]:
    identity = blueprint_identity_phase512a(blueprint)
    milestones: list[dict[str, Any]] = []
    for index, milestone in enumerate(blueprint.get("milestones") or [], start=1):
        epics: list[dict[str, Any]] = []
        for epic in milestone.get("epics") or []:
            stories = []
            for story in epic.get("stories") or []:
                stories.append(
                    {
                        "key": story.get("key"),
                        "title": story.get("title"),
                        "statement": (
                            f"As a {story.get('as_a', '')}, I want {story.get('i_want', '')}, "
                            f"so that {story.get('so_that', '')}."
                        ),
                        "story_points": story.get("story_points"),
                        "priority": story.get("priority"),
                        "labels": list(story.get("labels") or []),
                        "depends_on": list(story.get("depends_on") or []),
                        "acceptance_criteria": [
                            _criterion_text(item) for item in story.get("acceptance_criteria") or []
                        ],
                    }
                )
            epics.append(
                {
                    "key": epic.get("key"),
                    "name": epic.get("name"),
                    "objective": epic.get("objective"),
                    "story_points": sum(int(item.get("story_points") or 0) for item in stories),
                    "stories": stories,
                }
            )
        milestones.append(
            {
                "id": f"M{index}",
                "name": milestone.get("name"),
                "objective": milestone.get("objective"),
                "duration_weeks": milestone.get("duration_weeks"),
                "story_points": sum(int(item.get("story_points") or 0) for item in epics),
                "epics": epics,
            }
        )
    return {
        "schedule": "6",
        "id": BLUEPRINT_SCHEDULE_ID,
        "title": "Technical Blueprint",
        "source": "approved_technical_blueprint",
        **identity,
        "approval_rule": (
            "This version 1.2 is the baseline for Revision 7 and is not approved until that revision is accepted "
            "and human approval is granted. Any change to Schedule 6 requires a new revision and invalidates any "
            "prior approval of the changed Blueprint version."
        ),
        "canonicalization": (
            "SHA-256 of the canonical JSON blueprint (sorted keys, compact separators, acceptance criteria as "
            "given/when/then objects). The contract schedule expresses acceptance criteria as rendered strings."
        ),
        "version_history": copy.deepcopy(blueprint.get("version_history") or []),
        "change_history": copy.deepcopy(blueprint.get("change_history") or []),
        "solution_overview": blueprint.get("solution_overview"),
        "architecture_style": blueprint.get("architecture_style"),
        "tech_stack": copy.deepcopy(blueprint.get("tech_stack") or []),
        "milestones": milestones,
        "non_functional_requirements": list(blueprint.get("non_functional_requirements") or []),
        "definition_of_done": list(blueprint.get("definition_of_done") or []),
        "estimated_total_points": blueprint.get("estimated_total_points"),
        "estimated_duration_weeks": blueprint.get("estimated_duration_weeks"),
        "change_summary": copy.deepcopy(
            (blueprint.get("change_history") or [{}])[0].get("changes") or []
        ),
    }


def _sync_blueprint_identity(
    text: str, *, blueprint_id: str, blueprint_version: str, blueprint_sha256: str
) -> str:
    return (
        str(text or "")
        .replace(f"version {BLUEPRINT_PREVIOUS_VERSION}", f"version {blueprint_version}")
        .replace(BLUEPRINT_PREVIOUS_SHA256, blueprint_sha256)
        .replace(BLUEPRINT_ID, blueprint_id)
    )


def _update_assumptions_phase512a(
    items: Sequence[object], *, blueprint_id: str, blueprint_version: str, blueprint_sha256: str
) -> list[str]:
    updated: list[str] = []
    for item in items:
        text = _sync_blueprint_identity(
            str(item),
            blueprint_id=blueprint_id,
            blueprint_version=blueprint_version,
            blueprint_sha256=blueprint_sha256,
        )
        if text.startswith("The availability target is 99.5% unless"):
            text = (
                "The availability target is 99.5% monthly and is mandatory for this synthetic demonstration. The "
                "service-credit terms are confirmed and calculated automatically under Clause 18.8. Neither is "
                "preliminary and neither requires a separate or renewed Customer confirmation."
            )
        elif text.startswith("The 90-day contractual Warranty Period and the existing"):
            text = (
                "The 90-day contractual Warranty Period and the existing severity-based fix times and "
                "commercial warranty-support terms are confirmed for this synthetic demonstration. The 90-day "
                "period is not presented as automatically shortening statutory rights or limitation periods; "
                "legal review of the statutory interaction remains pending. The 99.5% availability target and the "
                "service credits are confirmed for this synthetic demonstration under Clause 18 and Schedule 4; "
                "no separate or renewed Customer confirmation is required. Operation of the platform after the "
                "Warranty Period requires a separate agreement."
            )
        updated.append(text)
    return updated


def build_revision7_document(
    rev6_document: Mapping[str, Any],
    *,
    previous_blueprint: Mapping[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build the Revision 7 candidate document and Blueprint v1.2 (no model call)."""
    candidate = copy.deepcopy(dict(rev6_document))
    blueprint = apply_phase512a_blueprint_decisions(previous_blueprint)
    identity = blueprint_identity_phase512a(blueprint)
    blue_kwargs = {
        "blueprint_id": identity["blueprint_id"],
        "blueprint_version": identity["blueprint_version"],
        "blueprint_sha256": identity["blueprint_sha256"],
    }
    clauses = {
        str(clause.get("number")): clause
        for clause in candidate.get("clauses") or []
        if isinstance(clause, dict)
    }
    clauses["3"]["body"] = render_clause_3_phase512a(str(clauses["3"]["body"]), **blue_kwargs)
    clauses["4"]["body"] = render_clause_4_phase512a(str(clauses["4"]["body"]))
    clauses["5"]["body"] = render_clause_5_phase512a(str(clauses["5"]["body"]))
    clauses["6"]["body"] = render_clause_6_phase512a(str(clauses["6"]["body"]), **blue_kwargs)
    clauses["10"]["body"] = render_clause_10_phase512a(str(clauses["10"]["body"]))
    clauses["18"]["body"] = render_clause_18_phase512a(str(clauses["18"]["body"]))
    clauses["21"]["body"] = render_clause_21_phase512a(str(clauses["21"]["body"]))
    clauses["23"]["body"] = render_clause_23_phase512a(str(clauses["23"]["body"]))
    for number in ("1", "2", "3", "6", "23"):
        clauses[number]["body"] = _sync_blueprint_identity(
            str(clauses[number]["body"]), **blue_kwargs
        )
    for clause in candidate.get("clauses") or []:
        if isinstance(clause, dict):
            clause.update(clauses.get(str(clause.get("number")), {}))

    candidate["acceptance_process"] = render_acceptance_process_phase512a(
        str(candidate.get("acceptance_process") or ""), **blue_kwargs
    )
    candidate["payment_schedule"] = render_payment_triggers_phase512a(
        list(candidate.get("payment_schedule") or [])
    )

    schedules = [
        copy.deepcopy(item)
        for item in candidate.get("schedules") or []
        if isinstance(item, dict)
        and str(item.get("schedule") or item.get("id") or "")
        not in {"6", "Schedule 6"}
    ]
    rebuilt: list[dict[str, Any]] = []
    for schedule in schedules:
        identifier = str(schedule.get("schedule") or "")
        if identifier == "1":
            rebuilt.append(render_schedule_1_phase512a(schedule, **blue_kwargs))
        elif identifier == "4":
            rebuilt.append(render_schedule_4_phase512a(schedule))
        else:
            rebuilt.append(schedule)
    rebuilt.append(build_schedule_6_phase512a(blueprint))
    candidate["schedules"] = rebuilt

    candidate["data_protection"] = render_data_protection_field_phase512a(
        str(candidate.get("data_protection") or "")
    )
    candidate["termination"] = render_termination_field_phase512a(
        str(candidate.get("termination") or "")
    )
    candidate["termination"] = _sync_blueprint_identity(str(candidate["termination"]), **blue_kwargs)
    candidate["compliance_notes"] = render_phase512a_compliance_notes(candidate, **blue_kwargs)
    candidate["assumptions_and_dependencies"] = _update_assumptions_phase512a(
        candidate.get("assumptions_and_dependencies") or [], **blue_kwargs
    )
    candidate["executive_summary"] = _sync_blueprint_identity(
        str(candidate.get("executive_summary") or ""), **blue_kwargs
    )
    candidate["effective_date"] = None
    candidate["effective_date_basis"] = "date_of_last_signature"
    candidate["schedule_basis"] = "relative_weeks_from_effective_date"
    candidate.update(
        {
            "blueprint_id": identity["blueprint_id"],
            "blueprint_version": identity["blueprint_version"],
            "blueprint_sha256": identity["blueprint_sha256"],
        }
    )
    candidate["revision"] = CANDIDATE_DOCUMENT_REVISION
    return candidate, blueprint


def _blueprint_schedule_checks_phase512a(
    schedule6: Mapping[str, Any], blueprint: Mapping[str, Any]
) -> dict[str, Any]:
    expected_stories = _stories(blueprint)
    actual_stories = [
        story
        for milestone in schedule6.get("milestones") or []
        for epic in milestone.get("epics") or []
        for story in epic.get("stories") or []
    ]
    expected_points = sum(int(item.get("story_points") or 0) for item in expected_stories)
    actual_points = sum(int(item.get("story_points") or 0) for item in actual_stories)
    missing_criteria: list[str] = []
    for expected in expected_stories:
        actual = next(
            (item for item in actual_stories if str(item.get("key")) == str(expected.get("key"))),
            None,
        )
        if actual is None:
            missing_criteria.append(f"story {expected.get('key')} missing")
            continue
        for criterion in expected.get("acceptance_criteria") or []:
            if _criterion_text(criterion) not in (actual.get("acceptance_criteria") or []):
                missing_criteria.append(f"story {expected.get('key')} criterion missing")
    return {
        "ok": (
            len(actual_stories) == 30
            and actual_points == 163
            and not missing_criteria
            and schedule6.get("non_functional_requirements")
            == list(blueprint.get("non_functional_requirements") or [])
            and schedule6.get("definition_of_done")
            == list(blueprint.get("definition_of_done") or [])
            and schedule6.get("blueprint_sha256") == blueprint_sha(blueprint)
            and schedule6.get("version_history") == blueprint.get("version_history")
            and schedule6.get("change_history") == blueprint.get("change_history")
            and len(schedule6.get("milestones") or []) == 5
            and schedule6.get("estimated_total_points") == 163
            and schedule6.get("estimated_duration_weeks") == 12
        ),
        "story_count": len(actual_stories),
        "expected_story_count": len(expected_stories),
        "story_points": actual_points,
        "expected_story_points": expected_points,
        "milestone_count": len(schedule6.get("milestones") or []),
        "missing_criteria": missing_criteria,
    }


def _segment(body: str, start: str, end: str = "") -> str:
    begin = body.find(start)
    if begin < 0:
        return ""
    if not end:
        return body[begin:]
    finish = body.find(end, begin + len(start))
    return body[begin:finish] if finish >= 0 else body[begin:]


def commercial_integrity_report_phase512a(
    parent_document: Mapping[str, Any], candidate_document: Mapping[str, Any]
) -> dict[str, Any]:
    filtered = copy.deepcopy(dict(candidate_document))
    filtered["schedules"] = [
        copy.deepcopy(item)
        for item in filtered.get("schedules") or []
        if not (
            isinstance(item, dict)
            and str(item.get("schedule") or item.get("id") or "") in {"6", "Schedule 6"}
        )
    ]
    report = commercial_integrity_report(parent_document, filtered)
    parent_amounts = _eur_amounts(parent_document)
    candidate_amounts = _eur_amounts(filtered)
    new_amounts = candidate_amounts - parent_amounts
    removed_amounts = parent_amounts - candidate_amounts
    parent_percentages = _percentages(parent_document)
    candidate_percentages = _percentages(filtered)
    new_percentages = candidate_percentages - parent_percentages
    removed_percentages = parent_percentages - candidate_percentages

    checks: list[dict[str, Any]] = []
    superseded: list[str] = []
    for item in report["checks"]:
        if item["name"] == "distinct_eur_amounts_unchanged":
            superseded.append(item["name"])
            checks.append(
                {
                    "name": "distinct_eur_amounts_reconciled_for_a5_components",
                    "ok": removed_amounts == set() and new_amounts == {1_500},
                    "detail": (
                        "only the four A5 report components introduce EUR 1,500; all earlier EUR amounts remain"
                    ),
                }
            )
        elif item["name"] == "distinct_percentages_unchanged":
            superseded.append(item["name"])
            checks.append(
                {
                    "name": "distinct_percentages_reconciled_for_a5_components",
                    "ok": removed_percentages == set() and new_percentages == {25.0},
                    "detail": (
                        "only the 25% A5 report-component allocation is new; all earlier percentages remain"
                    ),
                }
            )
        else:
            checks.append(item)

    clauses = {
        str(clause.get("number")): str(clause.get("body") or "")
        for clause in candidate_document.get("clauses") or []
        if isinstance(clause, dict)
    }
    body23 = clauses.get("23", "")
    body4 = clauses.get("4", "")
    schedule6 = _schedule(candidate_document, "6")
    payments = list(candidate_document.get("payment_schedule") or [])
    report_fee = sum(
        1
        for payment in payments
        if isinstance(payment, dict) and "Success Measurement Report" in str(payment.get("name") or "")
    )
    checks.extend(
        [
            {
                "name": "single_success_report_payment",
                "ok": len(payments) == 6 and report_fee == 1,
                "detail": "the six-payment schedule still contains exactly one EUR 6,000 report payment",
            },
            {
                "name": "report_fee_components_are_1500_each",
                "ok": body23.count("EUR 1,500") >= 1
                and body23.count("(25%)") == 4
                and "total payable for the Success Measurement Report shall never exceed EUR 6,000" in body23,
                "detail": "Clause 23.3(c) has four 25% components valued at EUR 1,500 and a EUR 6,000 ceiling",
            },
            {
                "name": "report_fee_no_double_payment",
                "ok": "No double payment applies" in body23
                and "same EUR 6,000 report payment" in body4
                and "shall never exceed EUR 6,000" in body4
                and "never exceeds EUR 6,000" in str(payments[5].get("trigger") or ""),
                "detail": "Clause 4.6(f), Clause 23.3(c) and payment trigger 6 exclude double recovery",
            },
            {
                "name": "report_fee_no_payment_for_unperformed_obligations",
                "ok": "nothing is payable for Vendor obligations not performed" in body23
                and "No amount is payable for a Vendor obligation that was not performed" in body4,
                "detail": "no payment for unperformed Vendor obligations",
            },
            {
                "name": "no_automatic_100_percent_disputed_payment",
                "ok": "no payment of 100% of it, occurs automatically merely because no decision is reached" in body4
                and "no payment of 100% of a disputed amount occurs automatically" in str(
                    payments[5].get("trigger") or ""
                ),
                "detail": "Clause 4.6(d) and trigger 6 prohibit automatic payment of 100% of a disputed amount",
            },
            {
                "name": "blueprint_v12_identity_and_technical_schedule",
                "ok": candidate_document.get("blueprint_version") == BLUEPRINT_VERSION
                and schedule6.get("blueprint_version") == BLUEPRINT_VERSION
                and schedule6.get("blueprint_id") == BLUEPRINT_ID
                and bool(schedule6.get("blueprint_sha256"))
                and not [
                    key
                    for key in schedule6
                    if str(key).endswith("_eur")
                    or str(key) in {"amount_eur", "general_cap_eur", "total_eur", "payment_percentage"}
                ],
                "detail": "Schedule 6 carries Blueprint identifier, version 1.2 and SHA-256 and no commercial fields",
            },
        ]
    )
    report["checks"] = checks
    report["ok"] = all(item["ok"] for item in report["checks"])
    report["phase512a_rules_version"] = PHASE512A_RULES_VERSION
    report["phase59_checks_superseded"] = superseded
    report["phase512a_reconciliation"] = {
        "parent_eur_amounts": sorted(parent_amounts),
        "candidate_eur_amounts": sorted(candidate_amounts),
        "new_eur_amounts": sorted(new_amounts),
        "removed_eur_amounts": sorted(removed_amounts),
        "parent_percentages": sorted(parent_percentages),
        "candidate_percentages": sorted(candidate_percentages),
        "new_percentages": sorted(new_percentages),
        "removed_percentages": sorted(removed_percentages),
        "allowed_new_eur_amounts": [1_500],
        "allowed_new_percentages": [25.0],
    }
    return report


def validate_blueprint_change_phase512a_wrapper(
    previous: Mapping[str, Any], updated: Mapping[str, Any]
) -> dict[str, Any]:
    return validate_blueprint_change_phase512a(previous, updated)


def validate_phase512a_document(
    *,
    parent_document: Mapping[str, Any],
    rev6_document: Mapping[str, Any],
    candidate_document: Mapping[str, Any],
    previous_blueprint: Mapping[str, Any],
    blueprint: Mapping[str, Any],
) -> dict[str, Any]:
    """Deterministic checks for the Phase 5.12A owner decisions A1 to A8."""
    clauses = {
        str(clause.get("number")): str(clause.get("body") or "")
        for clause in candidate_document.get("clauses") or []
        if isinstance(clause, dict)
    }
    schedule6 = _schedule(candidate_document, "6")
    checks: list[dict[str, Any]] = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    blueprint_change = validate_blueprint_change_phase512a(previous_blueprint, blueprint)
    check(
        "blueprint_v12_change",
        bool(blueprint_change["ok"]),
        "only the A1/A2/A3 Blueprint surfaces changed; 30 stories/163 points/dependencies/DoD objective items preserved"
        if blueprint_change["ok"]
        else str(blueprint_change["unauthorised_changed_paths"]),
    )
    blueprint_checks = _blueprint_schedule_checks_phase512a(schedule6, blueprint)
    check(
        "schedule6_blueprint_v12_completeness",
        bool(blueprint_checks["ok"]),
        f"{blueprint_checks['story_count']} stories, {blueprint_checks['story_points']} points, 5 milestones, version history and DoD present"
        if blueprint_checks["ok"]
        else str(blueprint_checks),
    )
    check(
        "schedule6_identity_v12",
        schedule6.get("blueprint_id") == BLUEPRINT_ID
        and schedule6.get("blueprint_version") == BLUEPRINT_VERSION
        and schedule6.get("blueprint_sha256") == blueprint_sha(blueprint)
        and schedule6.get("previous_blueprint_sha256") == BLUEPRINT_PREVIOUS_SHA256
        and schedule6.get("baseline_blueprint_sha256") == BLUEPRINT_BASELINE_SHA256
        and candidate_document.get("blueprint_id") == BLUEPRINT_ID
        and candidate_document.get("blueprint_version") == BLUEPRINT_VERSION
        and candidate_document.get("blueprint_sha256") == blueprint_sha(blueprint),
        "stable identifier, version 1.2, current/previous/baseline SHA-256 values agree",
    )
    check(
        "blueprint_references_synchronised",
        all(f"version {BLUEPRINT_VERSION}" in clauses.get(number, "") for number in ("1", "2", "3", "6", "23"))
        and "new revision" in clauses.get("8", "").lower()
        and "invalidates any prior approval" in clauses.get("8", "").lower()
        and f"version {BLUEPRINT_VERSION}" in str(candidate_document.get("acceptance_process") or "")
        and f"version {BLUEPRINT_VERSION}" in str(candidate_document.get("termination") or ""),
        "Clauses 1, 2, 3, 6 and 23 plus structured fields reference Blueprint v1.2",
    )
    clause3 = clauses.get("3", "")
    clause6 = clauses.get("6", "")
    process = str(candidate_document.get("acceptance_process") or "")
    check(
        "acceptance_events_separated",
        "Completion and acceptance are separate events" in clause3
        and "technical story readiness" in clause3
        and "milestone completion" in clause3
        and "demonstration" in clause3
        and "milestone business acceptance" in clause3
        and "entitlement to payment" in clause3
        and "milestone completion does not require the Customer's product-owner acceptance" in clause3
        and "product-owner's acceptance of the stories demonstrated is part of that milestone business acceptance"
        in clause3
        and "Technical completion, demonstration or use alone does not entitle the Vendor to payment" in clause3,
        "Clause 3 separates technical readiness, completion, demonstration, business acceptance and payment entitlement",
    )
    check(
        "product_owner_acceptance_is_business_acceptance",
        "product-owner's acceptance of the stories is exercised as part of the Customer's milestone business acceptance decision"
        in clause6
        and "is not a condition of technical story readiness or milestone completion" in clause6
        and "6.9 Product-owner acceptance as business acceptance" in clause6
        and "A story-level acceptance or rejection is not a separate milestone acceptance" in clause6
        and "product-owner's acceptance of the stories is part of this milestone business acceptance decision"
        in process
        and "not a technical story-readiness or completion criterion" in process,
        "Clause 6 and the structured process move product-owner acceptance to business acceptance",
    )
    check(
        "no_product_owner_dod_or_circularity",
        OLD_PRODUCT_OWNER_DOD not in json.dumps(candidate_document)
        and OLD_PRODUCT_OWNER_DOD not in json.dumps(blueprint)
        and "story-level Definition of Done decisions" not in clause6.lower()
        and len(schedule6.get("definition_of_done") or []) == 5
        and list(schedule6.get("definition_of_done") or []) == list(OBJECTIVE_DEFINITION_OF_DONE)
        and "milestone completion does not require the Customer's product-owner acceptance, Customer acceptance or any payment decision"
        in clause3,
        "the product-owner item is gone from the Definition of Done and completion no longer requires acceptance",
    )
    check(
        "acceptance_procedure_preserved",
        "10 Business Days" in clause6
        and "Reminder Notice" in clause6
        and "5-Business-Day" in clause6
        and "deemed accepted" in clause6
        and "Silence cannot cure an unmet Acceptance Criterion, an unmet Definition of Done requirement or a missing mandatory legal or regulatory approval"
        in clause6
        and "10 Business Days" in process
        and "Reminder Notice" in process
        and "5 Business Day cure period" in process
        and "Silence cannot cure an unmet technical criterion or a missing mandatory legal or regulatory approval"
        in process,
        "10-Business-Day review, reminder, 5-Business-Day period and limited deemed acceptance are preserved",
    )
    check(
        "post_launch_availability_not_m5_condition",
        "post-launch actual availability result is not an M5 acceptance condition" in clause3
        and "post-launch actual availability result is not an M5 acceptance condition" in process
        and "not M1–M5 Acceptance Criteria" in clause3,
        "the actual post-launch availability result remains excluded from M1–M5 acceptance",
    )
    payment_checks = []
    for item in (candidate_document.get("payment_schedule") or [])[:6]:
        if not isinstance(item, dict):
            continue
        trigger = str(item.get("trigger") or "")
        if "Success Measurement Report" in trigger:
            payment_checks.append(
                "Clause 4.6" in trigger
                and "no payment of 100% of a disputed amount occurs automatically" in trigger
                and "no double payment" in trigger
                and "not conditional on achieving the 40% or 150-of-200 targets" in trigger
                and "EUR 23.3(c)" not in trigger
                and "Clause 23.3(c)" in trigger
            )
        else:
            payment_checks.append(
                "Acceptance of M" in trigger
                and "milestone business acceptance event" in trigger
                and "Technical completion or demonstration alone does not trigger payment" in trigger
                and "product-owner's story acceptance is part of this business acceptance event" in trigger
                and "all mandatory milestone deliverables" in trigger
                and "all Acceptance Criteria of the relevant stories" in trigger
                and "all applicable Definition of Done requirements" in trigger
                and "milestone demonstration held" in trigger
            )
    check(
        "payment_triggers_business_acceptance_and_report_rules",
        len(payment_checks) == 6 and all(payment_checks),
        "M1–M5 triggers require business acceptance and the report trigger implements A4 and A5",
    )
    schedule1 = _schedule1(candidate_document)
    check(
        "schedule1_payment_entitlement",
        "payment entitlement arises only on milestone business acceptance" in str(
            schedule1.get("payment_entitlement") or ""
        ).lower()
        and "technical completion and demonstration alone do not entitle payment" in str(
            schedule1.get("acceptance_basis") or ""
        ).lower()
        and "product-owner acceptance is part of business acceptance" in str(
            schedule1.get("completion_basis") or ""
        ).lower()
        and "Relative weeks from the Effective Date" in str(schedule1.get("schedule_basis") or ""),
        "Schedule 1 separates completion, demonstration, business acceptance and payment entitlement",
    )
    schedule4 = _schedule(candidate_document, "4")
    clause18 = clauses.get("18", "")
    check(
        "availability_99_5_mandatory",
        "18.2 Availability target. The agreed SLA is a 99.5% monthly availability target" in clause18
        and "mandatory for this synthetic demonstration" in clause18
        and "not preliminary and requires no separate or renewed Customer confirmation" in clause18
        and "99.5%" in clauses.get("5", "")
        and "99.5% monthly applies as a mandatory service level" in str(schedule4.get("availability_status") or "")
        and "mandatory for this synthetic demonstration" in str(schedule4.get("title") or "")
        and "Clause 5(g)(ii)" not in json.dumps(candidate_document)
        and "Clause 5(g)(v)" not in json.dumps(candidate_document)
        and "written confirmation of the availability target" not in clauses.get("5", "")
        and "99.5% applies by default" not in json.dumps(candidate_document)
        and not any(
            str(item).startswith("Availability:")
            and ("to be confirmed" in str(item).lower() or "proposed" in str(item).lower())
            for item in blueprint.get("non_functional_requirements") or []
        )
        and any(
            "mandatory 99.5% target" in str(
                criterion if isinstance(criterion, str) else criterion.get("then")
            )
            for milestone in blueprint.get("milestones") or []
            for epic in milestone.get("epics") or []
            for story in epic.get("stories") or []
            if str(story.get("key")) == "REL-3"
            for criterion in story.get("acceptance_criteria") or []
        ),
        "99.5% monthly availability is a confirmed mandatory demo metric across clauses, schedules and Blueprint",
    )
    check(
        "service_credits_confirmed_and_automatic",
        "For each full 0.1 percentage point" in clause18
        and "EUR 500" in clause18
        and "maximum of EUR 3,000 per calendar month" in clause18
        and "Only downtime not excluded under Clause 18.4 counts" in clause18
        and "calculated automatically" in clause18
        and "For a partial calendar month" in clause18
        and "no extrapolation to a full month is used" in clause18
        and "sole financial remedy for an availability shortfall" in clause18
        and "do not affect the Customer's termination rights under Clause 23" in clause18
        and "service-credit terms in this Clause and Schedule 4 become binding only once the Customer confirms"
        not in clause18
        and "no service credit accrues" not in clause18
        and schedule4.get("service_credit_status")
        == "confirmed; calculated automatically under Clause 18.8 from measured availability; no separate Customer confirmation is required"
        and schedule4.get("service_credit_rate_eur") == 500
        and schedule4.get("service_credit_cap_eur") == 3000
        and "partial calendar month" in str(schedule4.get("service_credit_partial_month") or "").lower()
        and calculate_service_credit(availability_percent=99.4)["credit_eur"] == 500
        and calculate_service_credit(availability_percent=98.9)["credit_eur"] == 3000
        and calculate_service_credit(availability_percent=98.8)["credit_eur"] == 3000
        and calculate_service_credit(
            period_minutes=14_400, downtime_minutes=144, partial_month=True
        )["credit_eur"]
        == 2_500,
        "service credits are confirmed, automatic, capped per calendar month and preserve exclusions and termination rights",
    )
    check(
        "clause_4_6_d_disputed_causes",
        "The undisputed part of the affected payment remains payable" in clauses.get("4", "")
        and "shall be paid on time" in clauses.get("4", "")
        and "review the disputed part within 5 Business Days" in clauses.get("4", "")
        and "refer the disputed part to an independent expert" in clauses.get("4", "")
        and "determine the disputed part within 10 Business Days after appointment" in clauses.get("4", "")
        and "appointment procedure of the German Arbitration Institute" in clauses.get("4", "")
        and "President of the Chamber of Commerce and Industry for Berlin" in clauses.get("4", "")
        and "documented performance" in clauses.get("4", "")
        and "documented causes of data unavailability" in clauses.get("4", "")
        and "responsibility of each party" in clauses.get("4", "")
        and "no payment of 100% of it, occurs automatically merely because no decision is reached"
        in clauses.get("4", "")
        and "Where measurement is prevented solely by a documented Customer dependency" in clauses.get("4", "")
        and "Where Vendor failure prevents measurement" in clauses.get("4", ""),
        "Clause 4.6(d) adds deadlines, a predefined expert mechanism and no automatic 100% payment while preserving (b) and (c)",
    )
    check(
        "clause_23_3_success_report_components",
        "Where the Customer terminates for convenience under this Clause 23.3" in clauses.get("23", "")
        and "termination is not caused by a Vendor breach" in clauses.get("23", "")
        and "EUR 6,000 for a fully prepared, delivered and compliant Success Measurement Report, subject to Clause 4.6"
        in clauses.get("23", "")
        and "each valued at EUR 1,500" in clauses.get("23", "")
        and clauses.get("23", "").count("(25%)") == 4
        and "data preparation and validation (25%)" in clauses.get("23", "")
        and "monthly-close performance analysis (25%)" in clauses.get("23", "")
        and "adoption metrics analysis (25%)" in clauses.get("23", "")
        and "final report preparation and delivery (25%)" in clauses.get("23", "")
        and "A component is payable only if it was objectively completed and delivered" in clauses.get("23", "")
        and "Unavailable metrics follow the documentation and allocation rules in Clauses 4.5 and 4.6"
        in clauses.get("23", "")
        and "No double payment applies" in clauses.get("23", "")
        and "shall never exceed EUR 6,000" in clauses.get("23", "")
        and "nothing is payable for Vendor obligations not performed" in clauses.get("23", ""),
        "Clause 23.3(c) prices the report and its four objectively completed components without double payment",
    )
    audit_rights = _segment(clauses.get("10", ""), "(h) make available", "10.3 Sub-processors")
    check(
        "audit_rights_triggers_and_urgent_override",
        "once per calendar year on at least 10 Business Days' written notice" in audit_rights
        and "indications of non-compliance" in audit_rights
        and "after any personal-data incident or personal data breach" in audit_rights
        and "verify the Vendor's Article 28 GDPR obligations" in audit_rights
        and "at the request of a competent supervisory authority" in audit_rights
        and "does not prevent or delay an urgent audit required by a competent supervisory authority" in audit_rights
        and "by mandatory law" in audit_rights
        and "notice shall be given as soon as practicable" in audit_rights
        and "audit rights under Clause 10.2(h)" in str(candidate_document.get("data_protection") or ""),
        "Clause 10.2(h) retains the annual audit, adds the A6 triggers and overrides notice for urgent mandatory audits",
    )
    schedule5 = _schedule(candidate_document, "5")
    check(
        "legal_gates_not_closed_or_simulated",
        schedule5.get("legal_review_status") == "pending"
        and schedule5.get("signature_eligibility") == "blocked until mandatory conditions met"
        and "legal review status: pending" in clauses.get("22", "").lower()
        and "Customer DPO's approval is a real Customer decision and is not simulated" in clauses.get("14", "")
        and "No synthetic demonstration, test record or milestone acceptance simulates" in clauses.get("15", "")
        and "Customer DPO approval of the register and retention schedule is not simulated"
        in str(candidate_document.get("data_protection") or ""),
        "no legal gate or DPO/Compliance Lead confirmation is simulated or closed",
    )
    check(
        "effective_date_left_open",
        candidate_document.get("effective_date") is None
        and candidate_document.get("effective_date_basis") == "date_of_last_signature"
        and candidate_document.get("schedule_basis") == "relative_weeks_from_effective_date",
        "the Effective Date remains null until the last signature",
    )
    check(
        "no_old_acceptance_or_availability_regressions",
        "all material acceptance criteria" not in clause3
        and "all material acceptance criteria" not in clause6
        and "Minor defects that do not materially impair" not in clause6
        and "TO BE CONFIRMED BY CLIENT" not in json.dumps(candidate_document)
        and "99.5% monthly target is proposed" not in json.dumps(candidate_document)
        and "requires renewed commercial confirmation" not in json.dumps(candidate_document),
        "the Phase 5.10/5.11 material-criteria, unconfirmed-cap and preliminary-availability wording is gone",
    )
    legacy = _legacy_targets_phase511(parent_document, candidate_document)
    check(
        "legacy_phase59_targets_preserved",
        bool(legacy["ok"]),
        "; ".join(
            f"{item['target_id']}={'ok' if item['ok'] else 'fail'}" for item in legacy["targets"]
        ),
    )
    recurrence = recurrence_control_report_phase512a(candidate_document)
    check(
        "previously_fixed_defects_still_fixed",
        bool(recurrence["ok"]),
        "; ".join(
            f"{probe['requirement'].split(' — ')[0]}={'ok' if probe['ok'] else 'fail'}"
            for probe in recurrence["probes"]
        ),
    )
    commercial = commercial_integrity_report_phase512a(parent_document, candidate_document)
    check(
        "commercial_integrity",
        bool(commercial["ok"]),
        "total, six payments, percentages, caps, pro-rata and A5 component allocation reconciled",
    )
    return {
        "rules_version": PHASE512A_RULES_VERSION,
        "ok": all(item["ok"] for item in checks),
        "checks": checks,
        "blueprint_change": blueprint_change,
        "blueprint_schedule": blueprint_checks,
        "commercial_integrity": commercial,
        "legacy_targets": legacy,
        "recurrence_control": recurrence,
    }


def recurrence_control_report_phase512a(candidate_document: Mapping[str, Any]) -> dict[str, Any]:
    """Keep prior resolved defects fixed and move the Blueprint version probe to v1.2."""
    report = recurrence_control_report_phase511(candidate_document)
    clauses = {
        str(clause.get("number")): str(clause.get("body") or "")
        for clause in candidate_document.get("clauses") or []
        if isinstance(clause, dict)
    }
    for probe in report["probes"]:
        if probe["requirement"].startswith("R1"):
            probe["ok"] = (
                "Completion and acceptance are separate events" in clauses.get("3", "")
                and "all of the story's Acceptance Criteria" in clauses.get("3", "")
                and "Definition of Done" in clauses.get("3", "")
            )
            probe["detail"] = (
                "Clause 3 carries the completion/acceptance separation and the mandatory per-story criteria and "
                "Definition of Done for Revision 7."
            )
        if probe["requirement"].startswith("R8"):
            probe["requirement"] = "R8 — Blueprint version 1.2 bound and change-controlled"
            probe["ok"] = (
                "version 1.2" in clauses.get("1", "")
                and "version 1.2" in clauses.get("3", "")
                and "version 1.2" in clauses.get("23", "")
                and "new revision" in clauses.get("8", "").lower()
                and "invalidates any prior approval" in clauses.get("8", "").lower()
            )
            probe["detail"] = (
                "Blueprint v1.2 is attached as Schedule 6 and bound to the pro-rata calculation; any change "
                "requires a new revision."
            )
    report["rules_version"] = PHASE512A_RULES_VERSION
    report["ok"] = all(probe["ok"] for probe in report["probes"])
    report["phase512a_update"] = "R8 probe advanced from Blueprint v1.1 to v1.2."
    return report


def owner_decision_payload_phase512a(blueprint: Mapping[str, Any]) -> dict[str, Any]:
    identity = blueprint_identity_phase512a(blueprint)
    return {
        "record": "phase5.12a-owner-decisions.json",
        "record_version": PHASE512A_RECORD_VERSION,
        "phase": "5.12A",
        "rules_version": PHASE512A_RULES_VERSION,
        "run_id": "run-0627ffc6a2ac",
        "synthetic_demo_only": True,
        "not_legal_advice": True,
        "refines": [
            "docs/fin-509/phase5.9-owner-decisions.md",
            "docs/fin-509/phase5.11-owner-decisions.md",
        ],
        "all_previous_decisions_remain_valid": True,
        "decision_count": len(OWNER_DECISIONS),
        "decisions": [dict(item) for item in OWNER_DECISIONS],
        "blueprint": identity,
        "blueprint_version_history": copy.deepcopy(blueprint.get("version_history") or []),
        "blueprint_change_history": copy.deepcopy(blueprint.get("change_history") or []),
        "legal_gates": [dict(item) for item in LEGAL_GATES],
        "legal_separation": {
            "status": "separate_conditions_not_simulated",
            "gates": [
                "LG-1 sub-processor authorisation remains OPEN",
                "LG-2 AI Act risk classification and production approval remain OPEN",
                "LG-3 legal applicability of the liability caps remains pending; signature eligibility remains blocked",
                "LG-4 Works Council agreement, conciliation-committee decision or legally reviewed non-applicability justification remains OPEN",
                "qualified legal review remains a separate condition",
                "actual Customer DPO confirmations of the records of processing register and retention schedule are not simulated",
                "Customer Compliance Lead AI Act sign-off and Customer Legal Counsel review are not simulated",
            ],
        },
        "commercial_integrity": {
            "total_eur": EXPECTED_TOTAL_EUR,
            "payment_amounts_eur": list(EXPECTED_PAYMENT_AMOUNTS),
            "payment_percentages": list(EXPECTED_PAYMENT_PERCENTAGES),
            "liability_caps_eur": {
                "general": 120_000,
                "data_protection_and_transfers": 240_000,
                "confidentiality_and_ip": 240_000,
            },
            "commercial_confirmation_status": "confirmed by synthetic owner",
            "legal_review_status": "pending",
            "signature_eligibility": "blocked until mandatory conditions are met",
            "success_report_fee_eur": 6_000,
            "success_report_components_eur": {
                "data_preparation_and_validation": 1_500,
                "monthly_close_performance_analysis": 1_500,
                "adoption_metrics_analysis": 1_500,
                "final_report_preparation_and_delivery": 1_500,
            },
            "success_report_component_percentages": {
                "data_preparation_and_validation": 25,
                "monthly_close_performance_analysis": 25,
                "adoption_metrics_analysis": 25,
                "final_report_preparation_and_delivery": 25,
            },
            "total_changed": False,
            "payment_schedule_changed": False,
        },
        "revision_7": {
            "candidate_revision": CANDIDATE_REVISION,
            "document_revision_field": CANDIDATE_DOCUMENT_REVISION,
            "base_working_revision": TARGET_REVISION,
            "carried_reference_revision": CARRIED_REFERENCE_REVISION,
            "status": "candidate_only_not_audited_not_accepted_not_working",
        },
        "findings_matrix": [dict(item) for item in FINDINGS_MATRIX],
    }


def statuses() -> dict[str, str]:
    return {
        "candidate_revision": str(CANDIDATE_REVISION),
        "status": "candidate_only_not_audited_not_accepted_not_working",
        "working_revision": str(TARGET_REVISION),
        "human_approval_status": "NOT_REQUESTED",
        "publication_eligibility": "NOT_ELIGIBLE",
        "legal_review_status": "pending",
        "signature_eligibility": "blocked until mandatory conditions met",
    }


__all__ = [
    "BLUEPRINT_BASELINE_SHA256",
    "BLUEPRINT_BASELINE_VERSION",
    "BLUEPRINT_ID",
    "BLUEPRINT_PREVIOUS_SHA256",
    "BLUEPRINT_PREVIOUS_VERSION",
    "BLUEPRINT_VERSION",
    "CANDIDATE_DOCUMENT_REVISION",
    "CANDIDATE_REVISION",
    "CARRIED_REFERENCE_REVISION",
    "FINDINGS_MATRIX",
    "OBJECTIVE_DEFINITION_OF_DONE",
    "OLD_PRODUCT_OWNER_DOD",
    "OWNER_DECISIONS",
    "PHASE512A_RECORD_VERSION",
    "PHASE512A_RULES_VERSION",
    "TARGET_REVISION",
    "apply_phase512a_blueprint_decisions",
    "blueprint_identity_phase512a",
    "build_revision7_document",
    "build_schedule_6_phase512a",
    "calculate_service_credit",
    "commercial_integrity_report_phase512a",
    "owner_decision_payload_phase512a",
    "recurrence_control_report_phase512a",
    "statuses",
    "validate_blueprint_change_phase512a",
    "validate_phase512a_document",
]
