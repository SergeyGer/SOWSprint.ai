"""Phase 5.11 deterministic Revision 6 preparation for the synthetic SOW scenario.

The module turns the Phase 5.11A owner decisions into versioned clause/schedule
templates on top of the preserved Revision 5 content, while keeping the working
Revision 1 lineage and all historical rows untouched.  It makes no model call.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any

from .clause_templates import (
    PHASE511_RULES_VERSION,
    render_acceptance_process_phase511,
    render_clause_1_phase511,
    render_clause_2_phase511,
    render_clause_3_phase511,
    render_clause_4_phase511,
    render_clause_5_phase511,
    render_clause_6_phase511,
    render_clause_8_phase511,
    render_clause_10_phase511,
    render_clause_13_phase511,
    render_clause_14_phase511,
    render_clause_15_phase511,
    render_clause_16_phase511,
    render_clause_18_phase511,
    render_clause_21_phase511,
    render_clause_22_phase511,
    render_clause_23_phase511,
    render_clause_24_phase511,
    render_data_protection_field_phase511,
    render_intellectual_property_field_phase511,
    render_liability_reference_phase511,
    render_payment_triggers_phase511,
    render_phase511_compliance_notes,
    render_schedule_1_phase511,
    render_schedule_2_phase511,
    render_schedule_4_phase511,
    render_schedule_5_phase511,
    render_termination_field_phase511,
)
from .phase59 import (
    EXPECTED_PAYMENT_AMOUNTS,
    EXPECTED_PAYMENT_PERCENTAGES,
    EXPECTED_TOTAL_EUR,
    _eur_amounts,
    _org_names,
    _schedule1,
    _schedule_map,
    commercial_integrity_report,
    validate_phase59_targets,
)

PHASE511_RULES_VERSION_LOCAL = PHASE511_RULES_VERSION
BLUEPRINT_ID = "TECH-BLUEPRINT-DEMO-FIN-001"
BLUEPRINT_BASELINE_VERSION = "1.0"
BLUEPRINT_VERSION = "1.1"
BLUEPRINT_BASELINE_SHA256 = "e456fe3bc03d8830156e1df0f9c29433f69f233b5b76b93ad283a4a7b91818b2"
CANDIDATE_REVISION = 6
CANDIDATE_DOCUMENT_REVISION = 5
BLUEPRINT_SCHEDULE_ID = "Schedule 6"

LIABILITY_COMMERCIAL_STATUS = "confirmed by synthetic owner"
LIABILITY_LEGAL_STATUS = "pending"
SIGNATURE_ELIGIBILITY = "blocked until mandatory conditions met"

OWNER_DECISIONS: tuple[dict[str, Any], ...] = (
    {
        "id": "OD-7",
        "record_version": "5.11-1",
        "title": "LG-3 liability caps — commercial parameter confirmation",
        "refines_answers": [],
        "refines_owner_decisions": ["OD-4"],
        "decision": (
            "Confirm for the synthetic demonstration the commercial parameters General aggregate EUR 120,000, "
            "Data protection & international transfers EUR 240,000, and Confidentiality & IP EUR 240,000. Keep "
            "the existing responsibility allocation, combined-incident rules, no double recovery and "
            "exclusions/limitations carve-outs. Record commercial_confirmation_status = confirmed by synthetic "
            "owner, legal_review_status = pending and signature_eligibility = blocked until mandatory conditions "
            "met. This closes commercial-parameter uncertainty for the demo but does not confirm legal "
            "applicability or replace qualified legal review."
        ),
        "implementation": (
            "Clause 22, Schedule 5, Clauses 19.7 and 20.6, REL-5, structured data_protection and "
            "intellectual_property summaries, compliance notes and PDF."
        ),
        "legal_gate": "LG-3 qualified legal review remains pending; signature eligibility remains blocked.",
        "commercial_change": False,
        "status": "commercially_confirmed_for_synthetic_demo_legal_review_pending",
    },
    {
        "id": "OD-8",
        "record_version": "5.11-1",
        "title": "Clause 6 acceptance and Definition of Done",
        "refines_answers": ["clar-323b50ff0748e6ea", "clar-ad69c1e5bea8c09c"],
        "refines_owner_decisions": [],
        "decision": (
            "Acceptance requires all mandatory milestone deliverables supplied, all Acceptance Criteria of the "
            "relevant stories met and all applicable Definition of Done requirements met. Minor observations may "
            "be recorded for later correction only when all mandatory criteria are met. Any exception to an "
            "agreed criterion requires a prior written change by authorised representatives and cannot override "
            "mandatory legal or regulatory requirements. Deemed acceptance only after all mandatory criteria and "
            "the previously agreed notice procedure; deemed acceptance does not replace mandatory regulatory "
            "approvals. Customer use of an individual deliverable is not acceptance of the whole milestone. Keep "
            "the 10-Business-Day review, 5-Business-Day reminder and pro-rata methodology; post-go-live success "
            "targets remain separate."
        ),
        "implementation": (
            "Clause 3.2, Clauses 6.2–6.4 and 6.8, structured acceptance_process, payment triggers M1–M5, "
            "Schedule 1 and related representations."
        ),
        "legal_gate": "None added; mandatory legal and regulatory approvals remain unaffected.",
        "commercial_change": False,
        "status": "implemented",
    },
    {
        "id": "OD-9",
        "record_version": "5.11-1",
        "title": "Technical Blueprint attachment and versioning",
        "refines_answers": ["clar-80d62c766a0c9674", "clar-2f49050f177f1b51"],
        "refines_owner_decisions": [],
        "decision": (
            "Approve the Phase 5.10 Technical Blueprint as the baseline specification. Assign stable identifier "
            f"{BLUEPRINT_ID}, version {BLUEPRINT_VERSION} and SHA-256, and attach the full Blueprint as Schedule 6 "
            "with all milestones, epics, stories, story points, dependencies, Acceptance Criteria, NFRs and "
            "Definition of Done. Synchronise references in Clauses 1, 2, 3, 6 and 23 and bind the pro-rata "
            "calculation to the Blueprint version. Any Blueprint change creates a new revision and invalidates "
            "the relevant prior approval."
        ),
        "implementation": (
            "Schedule 6 — Technical Blueprint; document blueprint_id/version/SHA-256 fields; Clauses 1.4, 2.3, "
            "2.5, 3.1, 3.2, 6.1, 8, 23.3; structured change_control, termination and compliance notes; all "
            "supported exports."
        ),
        "legal_gate": (
            "Blueprint is a technical baseline, not a legal opinion. The owner-decision synchronisation of REL-4 "
            "and REL-5 is recorded; no legal approval is simulated."
        ),
        "commercial_change": False,
        "status": "implemented",
    },
    {
        "id": "OD-10",
        "record_version": "5.11-1",
        "title": "LG-4 works council gate",
        "refines_answers": ["clar-323b50ff0748e6ea"],
        "refines_owner_decisions": ["OD-6"],
        "decision": (
            "Amend Clause 13.5: where co-determination law applies, production usage analytics is allowed only "
            "after a documented Works Council agreement or an applicable conciliation-committee decision; where it "
            "does not apply, a documented and legally reviewed justification is required; until the applicable "
            "confirmation, usage analytics stays disabled in production. Sync Clause 13.5, REL-4, go-live "
            "checklist, compliance notes and statuses. Never invent actual agreements or present synthetic test "
            "records as real documents."
        ),
        "implementation": (
            "Clause 13.5, Clause 4.4(c), Clause 5(h), Blueprint REL-4 and employment NFR, Schedule 1 post-delivery "
            "dependencies, structured data_protection, compliance notes."
        ),
        "legal_gate": (
            "LG-4 remains open: Customer-specific agreement, conciliation-committee decision or legally reviewed "
            "non-applicability justification."
        ),
        "commercial_change": False,
        "status": "implemented_legal_gate_open",
    },
    {
        "id": "OD-11",
        "record_version": "5.11-1",
        "title": "Clause 10.2(b) unlawful-instruction notification",
        "refines_answers": ["clar-9bbfd39d702b5748"],
        "refines_owner_decisions": [],
        "decision": (
            "Notification to the controller of a suspected unlawful instruction must be immediate; 24 hours may "
            "remain only as a maximum contractual limit, never permission to delay. Customer confirmation of an "
            "instruction is not permission for unlawful processing. Resume processing only after the unlawfulness "
            "is removed and an applicable documented instruction is received. Align Clause 10.5."
        ),
        "implementation": "Clause 10.2(b), Clause 10.5(b)-(c), structured data_protection, compliance notes.",
        "legal_gate": "LG-1 sub-processor authorisation remains open; no sub-processor is authorised.",
        "commercial_change": False,
        "status": "implemented",
    },
    {
        "id": "OD-12",
        "record_version": "5.11-1",
        "title": "Effective Date",
        "refines_answers": [],
        "refines_owner_decisions": [],
        "decision": (
            "The Effective Date is the last signature date. An unsigned contract must not automatically receive "
            "today's date. A planned project start date may be stored separately. The actual Effective Date is "
            "set only by the relevant signature event. Relative milestone periods and calendar dates are clearly "
            "distinguished. A date change must not silently alter the approved schedule. Preserve backward "
            "compatibility for historical revisions and fix model, serialization, Workspace and export."
        ),
        "implementation": (
            "SOWDocument effective_date nullable with no date default; effective_date_basis, "
            "planned_project_start_date and schedule_basis fields; clauses 1.1, 1.2, 3.1, 3.5; PDF, Markdown, "
            "structured exports and Workspace serialization."
        ),
        "legal_gate": "None added; the date is a factual signature event.",
        "commercial_change": False,
        "status": "implemented",
    },
    {
        "id": "OD-13",
        "record_version": "5.11-1",
        "title": "Financial reporting controls",
        "refines_answers": ["clar-80d62c766a0c9674"],
        "refines_owner_decisions": [],
        "decision": (
            "Confirm Clause 16 technical requirements as synthetic Customer/Blueprint requirements (SAP "
            "reconciliation, unreconciled-period flags, variance reporting, export reproducibility, "
            "screen-versus-export parity and audit trail), linked to relevant stories and Acceptance Criteria. "
            "Do not attribute a normative origin without a supporting source. Accounting decisions and financial "
            "reporting responsibility remain with the Customer."
        ),
        "implementation": "Clause 16.6; Blueprint NFR and stories INT-3, MET-3, DASH-3 and SEC-2; compliance notes.",
        "legal_gate": "No normative origin asserted; HGB evidence gap remains recorded.",
        "commercial_change": False,
        "status": "implemented",
    },
    {
        "id": "OD-14",
        "record_version": "5.11-1",
        "title": "Warranty and governing law",
        "refines_answers": [],
        "refines_owner_decisions": ["OD-4"],
        "decision": (
            "Confirm for the demo the 90-day contractual Warranty Period, existing severity-based fix times, "
            "existing commercial warranty-support terms, German law and Berlin court jurisdiction subject to "
            "mandatory law. The 90-day contractual support period must not be presented as automatically "
            "shortening statutory rights or limitation periods. Legal review of applicability remains a separate "
            "mandatory status."
        ),
        "implementation": (
            "Clauses 21.5–21.6, 24.2, 24.4, governing_law summary, assumptions, warranty/governing-law compliance "
            "notes."
        ),
        "legal_gate": (
            "Qualified legal review of warranty/statutory limitation interaction and governing-law applicability "
            "remains pending."
        ),
        "commercial_change": False,
        "status": "confirmed_for_synthetic_demo_legal_review_pending",
    },
    {
        "id": "OD-15",
        "record_version": "5.11-1",
        "title": "LG-1, LG-2 and GDPR deliverables — prior rules stand",
        "refines_answers": ["clar-9bbfd39d702b5748"],
        "refines_owner_decisions": ["OD-1", "OD-2", "OD-3", "OD-6"],
        "decision": (
            "Prior rules stand: no fictitious sub-processors; no production AI activation until mandatory "
            "conditions are met; do not simulate Customer DPO or Compliance Lead approval; the Article 30 "
            "processing register and retention schedule remain contractual project deliverables with an agreed "
            "review and approval procedure."
        ),
        "implementation": (
            "Clauses 10.3, 14.1, 14.3, 14.4 and 15.6; structured data_protection; compliance notes; gate ledger."
        ),
        "legal_gate": (
            "LG-1 sub-processor authorisation, LG-2 AI risk classification and production approval, and Customer "
            "DPO/Compliance Lead approvals remain open."
        ),
        "commercial_change": False,
        "status": "unchanged_gates_open",
    },
)

LEGAL_GATES: tuple[dict[str, Any], ...] = (
    {
        "id": "LG-1",
        "requirement": "Sub-processor authorisation",
        "status": "OPEN",
        "detail": "No sub-processor is authorised. Prior written Customer approval with legal name, location, purposes, data categories and authority is required before any sub-processor handles Customer Personal Data.",
    },
    {
        "id": "LG-2",
        "requirement": "AI Act risk classification and production approval",
        "status": "OPEN",
        "detail": "The risk classification, responsibility allocation, blocker closure evidence and written Compliance Lead confirmation remain outstanding; production usage remains blocked.",
    },
    {
        "id": "LG-3",
        "requirement": "Liability-cap commercial confirmation and legal applicability",
        "status": "OPEN_LEGAL_REVIEW",
        "commercial_confirmation_status": LIABILITY_COMMERCIAL_STATUS,
        "legal_review_status": LIABILITY_LEGAL_STATUS,
        "signature_eligibility": SIGNATURE_ELIGIBILITY,
        "detail": "Commercial parameters are confirmed by the synthetic owner for this synthetic demonstration only. Qualified legal review of applicability remains pending and signature eligibility remains blocked until mandatory conditions are met.",
    },
    {
        "id": "LG-4",
        "requirement": "Works council agreement, conciliation-committee decision or legally reviewed non-applicability justification",
        "status": "OPEN",
        "detail": "Usage analytics remains disabled in production until the Customer provides the applicable agreement, decision or documented and legally reviewed justification. No agreement or decision is invented or simulated.",
    },
    {
        "id": "LG-5",
        "requirement": "Warranty and statutory limitation interaction",
        "status": "OPEN_LEGAL_REVIEW",
        "detail": "The 90-day contractual Warranty Period and severity-based fix times are confirmed commercial terms for the demo. Qualified legal review of their interaction with statutory rights and limitation periods remains pending.",
    },
    {
        "id": "LG-6",
        "requirement": "Governing-law and mandatory-law applicability",
        "status": "OPEN_LEGAL_REVIEW",
        "detail": "German law and Berlin court jurisdiction are confirmed demo parameters subject to mandatory law. Qualified legal review of applicability, including mandatory-law questions, remains pending.",
    },
)


def _sha(value: object) -> str:
    if isinstance(value, str):
        material = value
    else:
        material = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def blueprint_sha(blueprint: Mapping[str, Any]) -> str:
    """Canonical blueprint SHA-256 (the same canonicalisation as the Phase 5.10 evidence)."""
    return _sha(dict(blueprint))


def _find_story(blueprint: dict[str, Any], key: str) -> dict[str, Any]:
    for milestone in blueprint.get("milestones") or []:
        for epic in milestone.get("epics") or []:
            for story in epic.get("stories") or []:
                if str(story.get("key")) == key:
                    return story
    raise ValueError(f"blueprint story not found: {key}")


BASELINE_OPEN_ITEMS = (
    "Open items that need client input are the availability percentage, the liability cap and the AI Act risk "
    "classification, and each is modelled as an explicit configurable or flagged field rather than guessed."
)
UPDATED_OPEN_ITEMS = (
    "Open items that need further input are the availability percentage and the AI Act risk classification; the "
    "liability caps are commercially confirmed for this synthetic demonstration with legal review pending. Each "
    "open parameter is modelled as an explicit configurable or flagged field rather than guessed."
)


def apply_phase511_blueprint_decisions(baseline: Mapping[str, Any]) -> dict[str, Any]:
    """Apply only the owner-decision-required Blueprint synchronisations to the 5.10 baseline."""
    blueprint = copy.deepcopy(dict(baseline))
    overview = str(blueprint.get("solution_overview") or "")
    if BASELINE_OPEN_ITEMS not in overview:
        raise ValueError("baseline blueprint solution overview does not contain the expected open-items sentence")
    blueprint["solution_overview"] = overview.replace(BASELINE_OPEN_ITEMS, UPDATED_OPEN_ITEMS, 1)
    rel4 = _find_story(blueprint, "REL-4")
    rel4["acceptance_criteria"] = [
        {
            "given": "usage events recorded as pseudonymous logins",
            "when": "the adoption report is generated",
            "then": "it shows the monthly count of distinct active users (at least 1 login) per site and in total against the target of 150 of 200, with no user-level rows",
        },
        {
            "given": "usage analytics are to be enabled in production",
            "when": "the go-live checklist is completed",
            "then": (
                "where co-determination law applies, a documented Works Council agreement or an applicable "
                "conciliation-committee decision is attached; where co-determination law does not apply, a "
                "documented and legally reviewed justification is attached; until the applicable confirmation is "
                "provided, usage analytics remain disabled in production; and the processing is listed in the ROPA"
            ),
        },
    ]
    rel5 = _find_story(blueprint, "REL-5")
    rel5["acceptance_criteria"] = [
        {
            "given": "the list of contractual deliverables",
            "when": "the pack is compiled",
            "then": "it contains a separate clause or schedule for each of confidentiality, IP assignment, warranty, limitation of liability, termination rights and governing law",
        },
        {
            "given": "the liability caps and governing law addressed in this revision",
            "when": "the pack is issued",
            "then": (
                "Schedule 5 shows commercial confirmation status confirmed by synthetic owner, legal review status "
                "pending and signature eligibility blocked until mandatory conditions met; German law and the "
                "courts of Berlin are shown as confirmed demo parameters subject to mandatory law and qualified "
                "legal review; and the pack is marked as requiring review by qualified counsel"
            ),
        },
    ]
    nfr = list(blueprint.get("non_functional_requirements") or [])
    for index, item in enumerate(nfr):
        text = str(item)
        if text.startswith("Employment data:"):
            nfr[index] = (
                "Employment data: usage and adoption analytics use pseudonymous identifiers, are reported only "
                "in aggregate, and remain disabled in production until a documented Works Council agreement or an "
                "applicable conciliation-committee decision, or a documented and legally reviewed justification "
                "that co-determination does not apply, is in place."
            )
            break
    blueprint["non_functional_requirements"] = nfr
    return blueprint


def _flatten_paths(value: object, prefix: str = "") -> dict[str, object]:
    paths: dict[str, object] = {}
    if isinstance(value, Mapping):
        for key, nested in value.items():
            child = f"{prefix}.{key}" if prefix else str(key)
            paths.update(_flatten_paths(nested, child))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            child = f"{prefix}[{index}]" if prefix else f"[{index}]"
            paths.update(_flatten_paths(item, child))
    else:
        paths[prefix] = value
    return paths


def validate_blueprint_change(
    baseline: Mapping[str, Any], updated: Mapping[str, Any]
) -> dict[str, Any]:
    """Prove that only the owner-decision REL-4/REL-5/NFR synchronisation changed."""
    baseline_sha = blueprint_sha(baseline)
    changed_paths: list[str] = []
    before = _flatten_paths(dict(baseline))
    after = _flatten_paths(dict(updated))
    for key in sorted(set(before) | set(after)):
        if before.get(key) != after.get(key):
            changed_paths.append(key)
    allowed_prefixes = (
        "milestones[4].epics[0].stories[3].acceptance_criteria",
        "milestones[4].epics[0].stories[4].acceptance_criteria",
        "non_functional_requirements",
        "solution_overview",
    )
    unauthorised = [
        path
        for path in changed_paths
        if not any(path.startswith(prefix) for prefix in allowed_prefixes)
    ]
    # Story points, durations, dependencies, NFR count and Definition of Done must remain identical.
    checks = {
        "baseline_sha_known": baseline_sha == BLUEPRINT_BASELINE_SHA256,
        "only_allowed_paths_changed": not unauthorised,
        "story_points_unchanged": [
            story.get("story_points")
            for milestone in baseline.get("milestones") or []
            for epic in milestone.get("epics") or []
            for story in epic.get("stories") or []
        ]
        == [
            story.get("story_points")
            for milestone in updated.get("milestones") or []
            for epic in milestone.get("epics") or []
            for story in epic.get("stories") or []
        ],
        "dependencies_unchanged": [
            story.get("depends_on")
            for milestone in baseline.get("milestones") or []
            for epic in milestone.get("epics") or []
            for story in epic.get("stories") or []
        ]
        == [
            story.get("depends_on")
            for milestone in updated.get("milestones") or []
            for epic in milestone.get("epics") or []
            for story in epic.get("stories") or []
        ],
        "solution_overview_only_owner_sync": str(updated.get("solution_overview") or "")
        == str(baseline.get("solution_overview") or "").replace(BASELINE_OPEN_ITEMS, UPDATED_OPEN_ITEMS, 1),
        "definition_of_done_unchanged": baseline.get("definition_of_done")
        == updated.get("definition_of_done"),
        "estimated_totals_unchanged": (
            baseline.get("estimated_total_points"),
            baseline.get("estimated_duration_weeks"),
        )
        == (updated.get("estimated_total_points"), updated.get("estimated_duration_weeks")),
    }
    return {
        "ok": all(checks.values()),
        "checks": checks,
        "baseline_sha256": baseline_sha,
        "candidate_sha256": blueprint_sha(updated),
        "changed_paths": changed_paths,
        "unauthorised_changed_paths": unauthorised,
    }


def blueprint_identity(blueprint: Mapping[str, Any]) -> dict[str, str]:
    return {
        "blueprint_id": BLUEPRINT_ID,
        "blueprint_version": BLUEPRINT_VERSION,
        "blueprint_sha256": blueprint_sha(blueprint),
        "baseline_blueprint_version": BLUEPRINT_BASELINE_VERSION,
        "baseline_blueprint_sha256": BLUEPRINT_BASELINE_SHA256,
    }


def _criterion_text(criterion: object) -> str:
    if isinstance(criterion, Mapping):
        if criterion.get("text"):
            return str(criterion.get("text"))
        return (
            f"GIVEN {criterion.get('given', '')} WHEN {criterion.get('when', '')} "
            f"THEN {criterion.get('then', '')}"
        )
    return str(criterion)


def build_schedule_6(blueprint: Mapping[str, Any]) -> dict[str, Any]:
    """The full Technical Blueprint as Schedule 6, with stable identity and canonical SHA-256."""
    identity = blueprint_identity(blueprint)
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
            "This version is the approved baseline for this revision. Any change to Schedule 6 requires a new "
            "revision and invalidates any prior approval of the changed Blueprint version."
        ),
        "canonicalization": (
            "SHA-256 of the canonical JSON blueprint (sorted keys, compact separators, acceptance criteria as "
            "given/when/then objects). The contract schedule expresses acceptance criteria as rendered strings."
        ),
        "solution_overview": blueprint.get("solution_overview"),
        "architecture_style": blueprint.get("architecture_style"),
        "tech_stack": copy.deepcopy(blueprint.get("tech_stack") or []),
        "milestones": milestones,
        "non_functional_requirements": list(blueprint.get("non_functional_requirements") or []),
        "definition_of_done": list(blueprint.get("definition_of_done") or []),
        "estimated_total_points": blueprint.get("estimated_total_points"),
        "estimated_duration_weeks": blueprint.get("estimated_duration_weeks"),
        "change_summary": [
            "REL-4 acceptance criteria synchronised with the Clause 13.5 works-council gate (LG-4).",
            "REL-5 acceptance criteria synchronised with the confirmed commercial parameters and pending legal review of the liability caps and governing law.",
            "Employment-data non-functional requirement synchronised with the works-council gate.",
            "Solution overview open-items sentence synchronised with the confirmed commercial caps and pending legal review.",
            "All story points, durations, dependencies, Acceptance Criteria other than REL-4/REL-5 and the Definition of Done are unchanged from the Phase 5.10 baseline.",
        ],
    }


def _update_assumptions(items: Sequence[object], identity: Mapping[str, str]) -> list[str]:
    updated: list[str] = []
    for item in items:
        text = str(item)
        if text.startswith("Governing law is German law"):
            text = (
                "German law and the courts of Berlin are confirmed as demo parameters for this synthetic "
                "demonstration by the synthetic owner, subject to mandatory law. Qualified legal review of "
                "applicability remains pending and is mandatory before signature (Clauses 24.2 and 24.4)."
            )
        elif text.startswith("The 90-day Warranty Period, the SLA support terms"):
            text = (
                "The 90-day contractual Warranty Period and the existing severity-based fix times and commercial "
                "warranty-support terms are confirmed for this synthetic demonstration. The 90-day period is not "
                "presented as automatically shortening statutory rights or limitation periods; legal review of the "
                "statutory interaction remains pending. The availability target and service-credit amounts remain "
                "subject to the separate Customer confirmations stated in Clause 5(g) and Schedule 4. Operation of "
                "the platform after the Warranty Period requires a separate agreement."
            )
        elif text.startswith("The availability target is 99.5%"):
            text = (
                "The availability target is 99.5% unless the Customer confirms a different figure under Clause "
                "5(g)(ii). The service-credit terms require written Customer confirmation under Clause 5(g)(v) and "
                "do not take effect until confirmed."
            )
        elif text.startswith("The Effective Date is the date of the last signature"):
            text = (
                "The Effective Date is the date of the last signature, and week numbering runs from that date. No "
                "Effective Date is assigned before signature; a planned project start date, if recorded, is "
                "separate and does not set the Effective Date."
            )
        updated.append(text)
    updated.append(
        "The Technical Blueprint is attached in full as Schedule 6 — Technical Blueprint, identifier "
        f"{identity['blueprint_id']}, version {identity['blueprint_version']}, SHA-256 "
        f"{identity['blueprint_sha256']}; any further Blueprint change requires a new revision."
    )
    return updated


def build_revision6_document(
    rev5_document: Mapping[str, Any],
    *,
    baseline_blueprint: Mapping[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build the Revision 6 candidate and its updated Blueprint (no model or store call)."""
    candidate = copy.deepcopy(dict(rev5_document))
    blueprint = apply_phase511_blueprint_decisions(baseline_blueprint)
    identity = blueprint_identity(blueprint)
    clauses = {
        str(clause.get("number")): clause
        for clause in candidate.get("clauses") or []
        if isinstance(clause, dict)
    }
    blue_kwargs = {
        "blueprint_id": identity["blueprint_id"],
        "blueprint_version": identity["blueprint_version"],
        "blueprint_sha256": identity["blueprint_sha256"],
    }
    clauses["1"]["body"] = render_clause_1_phase511(str(clauses["1"]["body"]), **blue_kwargs)
    clauses["2"]["body"] = render_clause_2_phase511(str(clauses["2"]["body"]), **blue_kwargs)
    clauses["3"]["body"] = render_clause_3_phase511(str(clauses["3"]["body"]), **blue_kwargs)
    clauses["4"]["body"] = render_clause_4_phase511(str(clauses["4"]["body"]))
    clauses["5"]["body"] = render_clause_5_phase511(str(clauses["5"]["body"]))
    clauses["6"]["body"] = render_clause_6_phase511(str(clauses["6"]["body"]), **blue_kwargs)
    clauses["8"]["body"] = render_clause_8_phase511(str(clauses["8"]["body"]))
    clauses["10"]["body"] = render_clause_10_phase511(str(clauses["10"]["body"]))
    clauses["13"]["body"] = render_clause_13_phase511(str(clauses["13"]["body"]))
    clauses["14"]["body"] = render_clause_14_phase511(str(clauses["14"]["body"]))
    clauses["15"]["body"] = render_clause_15_phase511(str(clauses["15"]["body"]))
    clauses["16"]["body"] = render_clause_16_phase511(str(clauses["16"]["body"]))
    clauses["18"]["body"] = render_clause_18_phase511(str(clauses["18"]["body"]))
    clauses["19"]["body"] = render_liability_reference_phase511(
        str(clauses["19"]["body"]), template="phase511-clause-19.7"
    )
    clauses["20"]["body"] = render_liability_reference_phase511(
        str(clauses["20"]["body"]), template="phase511-clause-20.6"
    )
    clauses["21"]["body"] = render_clause_21_phase511(str(clauses["21"]["body"]))
    clauses["22"]["body"] = render_clause_22_phase511(str(clauses["22"]["body"]))
    clauses["23"]["body"] = render_clause_23_phase511(str(clauses["23"]["body"]), **blue_kwargs)
    clauses["24"]["body"] = render_clause_24_phase511(str(clauses["24"]["body"]))
    for clause in candidate.get("clauses") or []:
        if isinstance(clause, dict):
            clause.update(clauses.get(str(clause.get("number")), {}))

    candidate["acceptance_process"] = render_acceptance_process_phase511(
        str(candidate.get("acceptance_process") or ""), **blue_kwargs
    )
    candidate["payment_schedule"] = render_payment_triggers_phase511(
        list(candidate.get("payment_schedule") or [])
    )

    schedules = [
        copy.deepcopy(item)
        for item in candidate.get("schedules") or []
        if isinstance(item, dict) and str(item.get("schedule") or item.get("id") or "") != "6"
        and str(item.get("schedule") or item.get("id") or "") != "Schedule 6"
    ]
    rebuilt: list[dict[str, Any]] = []
    for schedule in schedules:
        identifier = str(schedule.get("schedule") or "")
        if identifier == "1":
            rebuilt.append(render_schedule_1_phase511(schedule, **blue_kwargs))
        elif identifier == "2":
            rebuilt.append(render_schedule_2_phase511(schedule))
        elif identifier == "4":
            rebuilt.append(render_schedule_4_phase511(schedule))
        elif identifier == "5":
            rebuilt.append(render_schedule_5_phase511(schedule))
        else:
            rebuilt.append(schedule)
    rebuilt.append(build_schedule_6(blueprint))
    candidate["schedules"] = rebuilt

    candidate["data_protection"] = render_data_protection_field_phase511(
        str(candidate.get("data_protection") or "")
    )
    candidate["intellectual_property"] = render_intellectual_property_field_phase511(
        str(candidate.get("intellectual_property") or "")
    )
    candidate["termination"] = render_termination_field_phase511(
        str(candidate.get("termination") or ""), **blue_kwargs
    )
    candidate["compliance_notes"] = render_phase511_compliance_notes(candidate, **blue_kwargs)
    candidate["assumptions_and_dependencies"] = _update_assumptions(
        candidate.get("assumptions_and_dependencies") or [], identity
    )
    candidate["effective_date"] = None
    candidate["effective_date_basis"] = "date_of_last_signature"
    candidate["planned_project_start_date"] = candidate.get("planned_project_start_date")
    candidate["schedule_basis"] = "relative_weeks_from_effective_date"
    candidate.update(
        {
            "blueprint_id": identity["blueprint_id"],
            "blueprint_version": identity["blueprint_version"],
            "blueprint_sha256": identity["blueprint_sha256"],
        }
    )
    candidate["governing_law"] = (
        "Laws of the Federal Republic of Germany, excluding the UN Convention on Contracts for the International "
        "Sale of Goods (CISG). Exclusive jurisdiction: the courts of Berlin, Germany, subject to mandatory law. "
        "German law and the Berlin courts are confirmed as demo parameters by the synthetic owner for this "
        "synthetic demonstration; qualified legal review of applicability remains pending and is mandatory before "
        "signature (Clauses 24.2 and 24.4)."
    )
    summary = str(candidate.get("executive_summary") or "").rstrip()
    summary += (
        " The Technical Blueprint is attached in full as Schedule 6 — Technical Blueprint "
        f"(identifier {identity['blueprint_id']}, version {identity['blueprint_version']}). The Effective Date is "
        "the date of the last signature; no Effective Date is assigned before signature."
    )
    candidate["executive_summary"] = summary
    candidate["change_control"] = (
        str(candidate.get("change_control") or "").rstrip()
        + "\n\n5. Blueprint change. Any change to Schedule 6 — Technical Blueprint requires a new revision of "
        "this SOW. A changed Blueprint version invalidates any prior approval of the changed Blueprint version "
        "and does not apply silently."
    )
    candidate["revision"] = CANDIDATE_DOCUMENT_REVISION
    return candidate, blueprint


def _clause_body(document: Mapping[str, Any], number: str) -> str:
    return str(
        next(
            (
                clause.get("body")
                for clause in document.get("clauses") or []
                if isinstance(clause, dict) and str(clause.get("number")) == number
            ),
            "",
        )
        or ""
    )


def _schedule(document: Mapping[str, Any], identifier: str) -> dict[str, Any]:
    for item in document.get("schedules") or []:
        if isinstance(item, dict) and str(item.get("schedule") or item.get("id") or "") in {
            identifier,
            f"Schedule {identifier}",
        }:
            return item
    return {}


def commercial_integrity_report_phase511(
    parent_document: Mapping[str, Any], candidate_document: Mapping[str, Any]
) -> dict[str, Any]:
    """Commercial checks with Schedule 6 excluded from the global price/percentage scans.

    Schedule 6 is a technical Blueprint: its NFRs legitimately contain non-commercial
    percentages (availability, coverage, p95).  The commercial surface is still checked
    against the working parent, and Schedule 6 is separately checked for identity and
    completeness.
    """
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
    schedule6 = _schedule(candidate_document, "6")
    commercial_like_keys = [
        key
        for key in schedule6
        if str(key).endswith("_eur")
        or str(key) in {"amount_eur", "general_cap_eur", "total_eur", "payment_percentage"}
    ]
    report["checks"].append(
        {
            "name": "schedule6_is_technical_blueprint",
            "ok": bool(schedule6) and not commercial_like_keys,
            "detail": "Schedule 6 is present and holds no payment, cap or amount fields.",
        }
    )
    report["checks"].append(
        {
            "name": "schedule6_identity_present",
            "ok": schedule6.get("blueprint_id") == BLUEPRINT_ID
            and schedule6.get("blueprint_version") == BLUEPRINT_VERSION
            and bool(schedule6.get("blueprint_sha256")),
            "detail": "Schedule 6 carries the stable Blueprint identifier, version and SHA-256.",
        }
    )
    report["ok"] = all(item["ok"] for item in report["checks"])
    report["phase511_excluded_schedule"] = "Schedule 6 (technical Blueprint; checked separately)"
    return report


def _blueprint_schedule_checks(
    schedule6: Mapping[str, Any], blueprint: Mapping[str, Any]
) -> dict[str, Any]:
    expected_stories = [
        story
        for milestone in blueprint.get("milestones") or []
        for epic in milestone.get("epics") or []
        for story in epic.get("stories") or []
    ]
    actual_stories = [
        story
        for milestone in schedule6.get("milestones") or []
        for epic in milestone.get("epics") or []
        for story in epic.get("stories") or []
    ]
    expected_points = sum(int(item.get("story_points") or 0) for item in expected_stories)
    actual_points = sum(int(item.get("story_points") or 0) for item in actual_stories)
    missing_criteria = []
    for expected in expected_stories:
        actual = next(
            (item for item in actual_stories if str(item.get("key")) == str(expected.get("key"))),
            None,
        )
        if actual is None:
            missing_criteria.append(f"story {expected.get('key')} missing")
            continue
        for criterion in expected.get("acceptance_criteria") or []:
            text = _criterion_text(criterion)
            if text not in (actual.get("acceptance_criteria") or []):
                missing_criteria.append(f"story {expected.get('key')} criterion missing")
    return {
        "ok": (
            len(actual_stories) == len(expected_stories)
            and actual_points == expected_points
            and not missing_criteria
            and schedule6.get("non_functional_requirements")
            == list(blueprint.get("non_functional_requirements") or [])
            and schedule6.get("definition_of_done")
            == list(blueprint.get("definition_of_done") or [])
            and schedule6.get("blueprint_sha256") == blueprint_sha(blueprint)
        ),
        "story_count": len(actual_stories),
        "expected_story_count": len(expected_stories),
        "story_points": actual_points,
        "expected_story_points": expected_points,
        "missing_criteria": missing_criteria,
    }


def validate_phase511_document(
    *,
    parent_document: Mapping[str, Any],
    rev5_document: Mapping[str, Any],
    candidate_document: Mapping[str, Any],
    baseline_blueprint: Mapping[str, Any],
    blueprint: Mapping[str, Any],
) -> dict[str, Any]:
    """Deterministic checks for the Phase 5.11 owner decisions and carried fixes."""
    clauses = {
        str(clause.get("number")): str(clause.get("body") or "")
        for clause in candidate_document.get("clauses") or []
        if isinstance(clause, dict)
    }
    schedule6 = _schedule(candidate_document, "6")
    checks: list[dict[str, Any]] = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    blueprint_change = validate_blueprint_change(baseline_blueprint, blueprint)
    check(
        "blueprint_baseline_and_allowed_change",
        bool(blueprint_change["ok"]),
        "only REL-4/REL-5 acceptance criteria and the employment-data NFR changed; points, dependencies, DoD and totals unchanged"
        if blueprint_change["ok"]
        else str(blueprint_change["unauthorised_changed_paths"]),
    )
    blueprint_checks = _blueprint_schedule_checks(schedule6, blueprint)
    check(
        "schedule6_blueprint_completeness",
        bool(blueprint_checks["ok"]),
        f"{blueprint_checks['story_count']} stories, {blueprint_checks['story_points']} points, all criteria / NFR / DoD present"
        if blueprint_checks["ok"]
        else str(blueprint_checks),
    )
    check(
        "schedule6_identity",
        schedule6.get("blueprint_id") == BLUEPRINT_ID
        and schedule6.get("blueprint_version") == BLUEPRINT_VERSION
        and schedule6.get("blueprint_sha256") == blueprint_sha(blueprint)
        and candidate_document.get("blueprint_id") == BLUEPRINT_ID
        and candidate_document.get("blueprint_version") == BLUEPRINT_VERSION
        and candidate_document.get("blueprint_sha256") == blueprint_sha(blueprint),
        "stable identifier, version and SHA-256 agree across the document and Schedule 6",
    )
    check(
        "blueprint_references_synchronised",
        f"version {BLUEPRINT_VERSION}" in clauses.get("1", "")
        and f"version {BLUEPRINT_VERSION}" in clauses.get("2", "")
        and f"version {BLUEPRINT_VERSION}" in clauses.get("3", "")
        and f"version {BLUEPRINT_VERSION}" in clauses.get("6", "")
        and f"version {BLUEPRINT_VERSION}" in clauses.get("23", "")
        and "new revision" in clauses.get("8", "").lower()
        and "invalidates any prior approval" in clauses.get("8", "").lower(),
        "Clauses 1, 2, 3, 6, 8 and 23 reference the Blueprint version and change rule",
    )
    check(
        "acceptance_all_mandatory_criteria",
        "all mandatory milestone deliverables" in clauses.get("6", "")
        and "all Acceptance Criteria of the relevant stories" in clauses.get("6", "")
        and "all applicable Definition of Done requirements" in clauses.get("6", "")
        and "Minor observations" in clauses.get("6", "")
        and "prior written change" in clauses.get("6", "")
        and "cannot override a mandatory legal or regulatory requirement" in clauses.get("6", "")
        and "Deemed acceptance does not replace" in clauses.get("6", "")
        and "acceptance of the entire milestone" in clauses.get("6", ""),
        "Clause 6 fixes acceptance, minor observations, exceptions, deemed acceptance and no acceptance by use",
    )
    check(
        "clause3_acceptance_alignment",
        "all Acceptance Criteria of the relevant stories" in clauses.get("3", "")
        and "Definition of Done" in clauses.get("3", "")
        and "not M1–M5 Acceptance Criteria" in clauses.get("3", ""),
        "Clause 3 completion/acceptance and post-go-live separation align with Clause 6",
    )
    check(
        "payment_triggers_m1_to_m5",
        all(
            "all mandatory milestone deliverables" in str(item.get("trigger") or "")
            and "all Acceptance Criteria of the relevant stories" in str(item.get("trigger") or "")
            and "all applicable Definition of Done requirements" in str(item.get("trigger") or "")
            for item in (candidate_document.get("payment_schedule") or [])[:5]
            if isinstance(item, dict)
        ),
        "M1–M5 payment triggers require all mandatory deliverables, all story Acceptance Criteria and all applicable Definition of Done requirements",
    )
    check(
        "acceptance_process_consistent",
        "all mandatory milestone deliverables" in str(candidate_document.get("acceptance_process") or "").lower()
        and "Definition of Done" in str(candidate_document.get("acceptance_process") or "")
        and "policy" not in str(candidate_document.get("acceptance_process") or "").lower(),
        "structured acceptance_process mirrors Clause 6",
    )
    schedule1 = _schedule1(candidate_document)
    check(
        "schedule1_acceptance_basis",
        "All mandatory milestone deliverables" in str(schedule1.get("acceptance_basis") or "")
        and "Definition of Done" in str(schedule1.get("acceptance_basis") or "")
        and "Relative weeks from the Effective Date" in str(schedule1.get("schedule_basis") or ""),
        "Schedule 1 carries the acceptance basis and relative-week schedule basis",
    )
    schedule5 = _schedule(candidate_document, "5")
    check(
        "commercial_confirmation_separate_from_legal_review",
        schedule5.get("commercial_confirmation_status") == LIABILITY_COMMERCIAL_STATUS
        and schedule5.get("legal_review_status") == LIABILITY_LEGAL_STATUS
        and schedule5.get("signature_eligibility") == SIGNATURE_ELIGIBILITY
        and "commercial confirmation status: confirmed by synthetic owner" in clauses.get("22", "").lower()
        and "legal review status: pending" in clauses.get("22", "").lower()
        and "signature eligibility: blocked until mandatory conditions are met" in clauses.get("22", "").lower()
        and "no amount in this clause or schedule 5 is presented as legally approved"
        in clauses.get("22", "").lower()
        and "TO BE CONFIRMED BY CLIENT" not in clauses.get("22", "")
        and "TO BE CONFIRMED BY CLIENT" not in str(schedule5),
        "Schedule 5 and Clause 22 record commercial confirmation, pending legal review and blocked signature eligibility",
    )
    check(
        "liability_legal_blocks_preserved",
        "Nothing in this SOW limits liability" in clauses.get("22", "")
        and "no loss is recovered twice" in clauses.get("22", "").lower()
        and "death or personal injury" in clauses.get("22", "")
        and "fraud or fraudulent misrepresentation" in clauses.get("22", "")
        and "wilful misconduct" in clauses.get("22", "")
        and "cannot be limited under mandatory applicable law" in clauses.get("22", ""),
        "responsibility allocation, combined-incident, no-double-recovery and unlimited-liability carve-outs are preserved",
    )
    check(
        "old_liability_marker_removed_consistently",
        "TO BE CONFIRMED BY CLIENT" not in clauses.get("19", "")
        and "TO BE CONFIRMED BY CLIENT" not in clauses.get("20", "")
        and "TO BE CONFIRMED BY CLIENT" not in str(candidate_document.get("data_protection") or "")
        and "TO BE CONFIRMED BY CLIENT" not in str(candidate_document.get("intellectual_property") or "")
        and not any(
            "TO BE CONFIRMED BY CLIENT" in str(note)
            for note in candidate_document.get("compliance_notes") or []
        ),
        "the superseded unconfirmed-cap marker is gone from clauses, structured fields and notes",
    )
    check(
        "production_usage_analytics_block",
        "documented Works Council agreement" in clauses.get("13", "")
        and "applicable conciliation-committee decision" in clauses.get("13", "")
        and "legally reviewed justification" in clauses.get("13", "")
        and "usage analytics remain disabled in production" in clauses.get("13", "")
        and "No agreement, decision or justification is invented or simulated" in clauses.get("13", ""),
        "Clause 13.5 implements the LG-4 works-council gate",
    )
    check(
        "works_council_references_synced",
        "Works Council agreement" in clauses.get("4", "")
        and "Works Council agreement" in clauses.get("5", "")
        and "Works Council agreement" in str(candidate_document.get("data_protection") or "")
        and "Works Council agreement" in json.dumps(schedule1)
        and "Works Council agreement" in json.dumps(schedule6),
        "Clauses 4 and 5, structured field, Schedule 1 and Schedule 6 reference the same gate",
    )
    check(
        "unlawful_instruction_immediate",
        "immediately, and in any event within 24 hours as a maximum" in clauses.get("10", "")
        and "not permission to delay" in clauses.get("10", "")
        and "Customer confirmation of an instruction is not permission for unlawful processing" in clauses.get("10", "")
        and "only after the unlawfulness has been removed and an applicable documented instruction has been received"
        in clauses.get("10", ""),
        "Clause 10.2(b) and 10.5 use immediate notification with 24 hours as a maximum and a lawful resumption condition",
    )
    check(
        "effective_date_not_prefilled",
        candidate_document.get("effective_date") is None
        and candidate_document.get("effective_date_basis") == "date_of_last_signature"
        and candidate_document.get("schedule_basis") == "relative_weeks_from_effective_date"
        and "date of the last signature" in clauses.get("1", "")
        and "no Effective Date is assigned" in clauses.get("1", ""),
        "Revision 6 leaves effective_date null and uses relative weeks from the last signature date",
    )
    check(
        "financial_reporting_controls",
        "stories INT-3, MET-3, DASH-3 and SEC-2" in clauses.get("16", "")
        and "screen-versus-export parity" in clauses.get("16", "")
        and "No normative origin" in clauses.get("16", "")
        and "Customer remains responsible for its accounting decisions" in clauses.get("16", ""),
        "Clause 16 confirms the synthetic Customer/Blueprint controls without inventing a normative origin",
    )
    check(
        "warranty_and_governing_law_status",
        "not presented as automatically shortening any statutory right or limitation period" in clauses.get("21", "")
        and "legal review status: pending" in clauses.get("21", "")
        and "subject to mandatory law" in clauses.get("24", "")
        and "Legal review of applicability remains pending" in clauses.get("24", "")
        and _schedule(candidate_document, "4").get("warranty_support_confirmation_status")
        == "confirmed for synthetic demonstration by synthetic owner"
        and "99.5% applies by default under Clause 18.2" in str(
            _schedule(candidate_document, "4").get("availability_status") or ""
        )
        and "binding only after written Customer confirmation under Clause 5(g)(v)"
        in str(_schedule(candidate_document, "4").get("service_credit_status") or "")
        and _schedule(candidate_document, "4").get("warranty_legal_review_status") == "pending",
        "Warranty and governing-law confirmations keep the legal-review status separate and Schedule 4 distinguishes confirmed support terms from proposed availability/credits",
    )
    schedule2_text = json.dumps(_schedule(candidate_document, "2"))
    check(
        "schedule2_role_matrix_synchronised",
        "documented Works Council agreement" in schedule2_text
        and "applicable conciliation-committee decision" in schedule2_text
        and "usage analytics remain disabled in production" in schedule2_text
        and "qualified legal specialist" in schedule2_text
        and "do not replace the Customer's qualified legal review" in schedule2_text,
        "Schedule 2 role permissions reflect the works-council, AI and legal-review gates",
    )
    check(
        "gates_and_dpo_not_simulated",
        "no synthetic record, milestone acceptance or deemed acceptance simulates them"
        in clauses.get("5", "").lower()
        and "is not simulated" in clauses.get("14", "")
        and "no synthetic demonstration, test record or milestone acceptance simulates"
        in clauses.get("15", "").lower(),
        "Customer DPO/Compliance Lead approvals are not simulated",
    )
    check(
        "no_invented_subprocessors",
        "No sub-processor is authorised" in clauses.get("10", "")
        and _org_names(
            " ".join(
                [
                    clauses.get("10", ""),
                    str(candidate_document.get("data_protection") or ""),
                    str(_schedule(candidate_document, "3").get("sub_processors") or ""),
                ]
            )
        )
        - _org_names(
            " ".join(
                [
                    _clause_body(parent_document, "10"),
                    str(parent_document.get("data_protection") or ""),
                    str(_schedule(parent_document, "3").get("sub_processors") or ""),
                ]
            )
        )
        == set(),
        "no sub-processor name was invented",
    )
    check(
        "story_level_dod_procedure",
        "6.9 Story-level Definition of Done decisions" in clauses.get("6", "")
        and "same Reminder Notice under Clause 6.4(a)" in clauses.get("6", "")
        and "5-Business-Day cure period" in clauses.get("6", "")
        and "does not by itself establish milestone completion" in clauses.get("6", "")
        and "not a separate payment trigger" in clauses.get("6", "")
        and "Clause 6.9" in str(candidate_document.get("acceptance_process") or ""),
        "Clause 6.9 gives a time-bound story-level review and non-response procedure that aligns with the Definition of Done and milestone deemed acceptance",
    )
    check(
        "erasure_preserves_legal_retention",
        "where no legal retention obligation applies" in clauses.get("14", "")
        and "Union or Member State law requires the Vendor to retain records" in clauses.get("14", "")
        and "documented as a legal-retention exception" in clauses.get("14", "")
        and "deleted when the obligation ends" in clauses.get("14", ""),
        "Clause 14.2(b) aligns the erasure test with the GDPR-2 legal-retention qualifier",
    )
    check(
        "direct_data_subject_request_forwarding",
        "If the Vendor receives a data subject request directly" in clauses.get("10", "")
        and "forward that request to the Customer without undue delay" in clauses.get("10", "")
        and "forward any data subject request received directly" in clauses.get("14", "")
        and "forwards any data subject request received directly"
        in str(candidate_document.get("data_protection") or ""),
        "Clauses 10.2(e) and 14.2 require direct data subject requests to be forwarded without undue delay",
    )
    check(
        "availability_default_and_service_credit_fallback",
        "18.2 Availability target" in clauses.get("18", "")
        and "If no different figure is confirmed, 99.5% applies" in clauses.get("18", "")
        and "service-credit terms in this Clause and Schedule 4 become binding only once the Customer confirms"
        in clauses.get("18", "")
        and "no service credit accrues" in clauses.get("18", "")
        and "written confirmation of the service-credit terms" in clauses.get("5", ""),
        "Clause 18 states the 99.5% availability default and the no-service-credit fallback until confirmation",
    )
    check(
        "legacy_phase59_targets_preserved",
        bool(_legacy_targets_phase511(parent_document, candidate_document)["ok"]),
        "; ".join(
            f"{item['target_id']}={'ok' if item['ok'] else 'fail'}"
            for item in _legacy_targets_phase511(parent_document, candidate_document)["targets"]
        ),
    )
    commercial = commercial_integrity_report_phase511(parent_document, candidate_document)
    check("commercial_integrity", bool(commercial["ok"]), "commercial terms and caps unchanged; Schedule 6 excluded from commercial scans")
    check(
        "no_old_acceptance_regression",
        "all material acceptance criteria" not in clauses.get("6", "")
        and "Minor defects that do not materially impair" not in clauses.get("6", "")
        and "all material acceptance criteria" not in clauses.get("3", "")
        and "agreed material acceptance criteria" not in clauses.get("3", ""),
        "the Phase 5.10 Clause 6 material-criteria regression is removed",
    )
    check(
        "rev5_useful_changes_carried",
        "Material safety" not in clauses.get("6", "")
        and "specific defect" not in clauses.get("6", "")
        and "20th Business Day" in clauses.get("4", "")
        and "two further months" in clauses.get("14", "")
        and "No sub-processor is authorised" in clauses.get("10", "")
        and "all applicable mandatory conditions" in clauses.get("15", "")
        and "all material acceptance criteria" not in clauses.get("22", ""),
        "the useful Phase 5.9/5.10 content remains carried into Revision 6",
    )
    check(
        "statuses_structured",
        candidate_document.get("commercial_confirmation_status") is None
        and schedule5.get("commercial_confirmation_status") == LIABILITY_COMMERCIAL_STATUS
        and schedule5.get("legal_review_status") == LIABILITY_LEGAL_STATUS
        and schedule5.get("signature_eligibility") == SIGNATURE_ELIGIBILITY,
        "the three LG-3 status fields are present on Schedule 5",
    )
    # Continue with targeted changes relative to the rejected Revision 5 candidate: all revisions are expected.
    return {
        "rules_version": PHASE511_RULES_VERSION,
        "ok": all(item["ok"] for item in checks),
        "checks": checks,
        "blueprint_change": blueprint_change,
        "blueprint_schedule": blueprint_checks,
        "commercial_integrity": commercial,
    }


def _legacy_targets_phase511(
    parent_document: Mapping[str, Any], candidate_document: Mapping[str, Any]
) -> dict[str, Any]:
    """Use the Phase 5.9 targets but evolve P58-06 to the confirmed-commercial-parameter state."""
    legacy = validate_phase59_targets(parent_document, candidate_document)
    schedules = _schedule_map(candidate_document)
    schedule5 = schedules.get("5") or {}
    body22 = _clause_body(candidate_document, "22")
    body19 = _clause_body(candidate_document, "19")
    body20 = _clause_body(candidate_document, "20")
    for target in legacy["targets"]:
        if target["target_id"] != "P58-06":
            continue
        target["purpose"] = (
            "Clause 22 and Schedule 5 — commercial parameters confirmed for the synthetic demo while legal "
            "review and signature eligibility remain separate"
        )
        target["ok"] = (
            schedule5.get("commercial_confirmation_status") == LIABILITY_COMMERCIAL_STATUS
            and schedule5.get("legal_review_status") == LIABILITY_LEGAL_STATUS
            and schedule5.get("signature_eligibility") == SIGNATURE_ELIGIBILITY
            and "qualified legal counsel" in body22.lower()
            and "legal review status: pending" in body22.lower()
            and "signature eligibility: blocked" in body22.lower()
            and "not presented as legally approved" in body19
            and "not presented as legally approved" in body20
            and "TO BE CONFIRMED BY CLIENT" not in body22
            and "TO BE CONFIRMED BY CLIENT" not in body19
            and "TO BE CONFIRMED BY CLIENT" not in body20
            and _eur_amounts(body22) == _eur_amounts(_clause_body(parent_document, "22"))
        )
    legacy["ok"] = all(item["ok"] for item in legacy["targets"])
    return legacy


def recurrence_control_report_phase511(candidate_document: Mapping[str, Any]) -> dict[str, Any]:
    """Regression probes for the resolved defects, updated for the Phase 5.11 fixes."""
    clauses = {
        str(clause.get("number")): str(clause.get("body") or "")
        for clause in candidate_document.get("clauses") or []
        if isinstance(clause, dict)
    }
    probes = [
        {
            "requirement": "R1 — completion and acceptance separated; all AC plus DoD required",
            "ok": "Completion and acceptance are separate events" in clauses.get("3", "")
            and "all Acceptance Criteria of the relevant stories" in clauses.get("3", "")
            and "Definition of Done" in clauses.get("3", ""),
            "detail": "Clause 3 carries the completion/acceptance separation and the mandatory criteria.",
        },
        {
            "requirement": "R2 — per-milestone acceptance; business use is not acceptance",
            "ok": "Acceptance shall be assessed separately for each milestone" in clauses.get("6", "")
            and "business use of an individual deliverable" in clauses.get("6", ""),
            "detail": "Clause 6 keeps the per-milestone decision and rejects acceptance by use.",
        },
        {
            "requirement": "R3 — employee identification prohibition reconciled with the GDPR access workflow",
            "ok": "13.8 GDPR compliance workflow" in clauses.get("13", "")
            and "restricted GDPR compliance workflow" in clauses.get("13", "")
            and "13.8" in clauses.get("2", ""),
            "detail": "Clause 13.8 and Clause 2.2 preserve the restricted access workflow.",
        },
        {
            "requirement": "R4 — bespoke foreground IP rights with an assignment/rights-of-use fallback",
            "ok": "exclusive, worldwide rights of use" in clauses.get("20", "")
            and "outright assignment" in clauses.get("20", "").lower(),
            "detail": "Clause 20.2 keeps the exclusive rights and the assignment fallback.",
        },
        {
            "requirement": "R5 — DPO/Compliance Lead approvals remain; commercial cap confirmation does not close legal review",
            "ok": "Customer DPO's written approval" in clauses.get("14", "")
            and "Customer Compliance Lead's sign-off decision" in clauses.get("15", "")
            and "legal review status: pending" in clauses.get("22", "").lower()
            and "signature eligibility: blocked" in clauses.get("22", "").lower(),
            "detail": "The approval elements remain; LG-3 legal review and signature eligibility remain open.",
            "open": True,
        },
        {
            "requirement": "R6 — Confidential Information defined by nature/circumstances",
            "ok": "'Confidential Information' means" in clauses.get("19", "")
            and "regardless of whether it is marked" in clauses.get("19", ""),
            "detail": "Clause 19.1 keeps the definition and exclusions.",
        },
        {
            "requirement": "R7 — Clause 6 no material-criteria regression",
            "ok": "all material acceptance criteria" not in clauses.get("6", "")
            and "Minor defects that do not materially impair" not in clauses.get("6", "")
            and "Minor observations" in clauses.get("6", ""),
            "detail": "Clause 6 now requires all mandatory criteria and only records minor observations after they are met.",
        },
        {
            "requirement": "R8 — Blueprint version bound and change-controlled",
            "ok": "version 1.1" in clauses.get("1", "")
            and "version 1.1" in clauses.get("3", "")
            and "version 1.1" in clauses.get("23", "")
            and "new revision" in clauses.get("8", "").lower(),
            "detail": "The Blueprint is attached as Schedule 6 and bound to the pro-rata calculation.",
        },
        {
            "requirement": "R9 — LG-4 usage analytics gate",
            "ok": "documented Works Council agreement" in clauses.get("13", "")
            and "usage analytics remain disabled in production" in clauses.get("13", ""),
            "detail": "Clause 13.5 keeps production usage analytics disabled until the applicable confirmation.",
        },
        {
            "requirement": "R10 — Effective Date is the last signature date, not generation",
            "ok": candidate_document.get("effective_date") is None
            and candidate_document.get("effective_date_basis") == "date_of_last_signature"
            and "date of the last signature" in clauses.get("1", ""),
            "detail": "No date is assigned before signature.",
        },
        {
            "requirement": "R11 — Clause 10.2(b) immediate notification and lawful resumption",
            "ok": "immediately, and in any event within 24 hours as a maximum" in clauses.get("10", "")
            and "not permission to delay" in clauses.get("10", ""),
            "detail": "24 hours is a maximum, not permission to delay.",
        },
        {
            "requirement": "R12 — LG-1 / LG-2 / GDPR approvals remain open and not simulated",
            "ok": "Customer DPO's approval is a real Customer decision and is not simulated"
            in clauses.get("14", "")
            and "No synthetic demonstration, test record or milestone acceptance simulates" in clauses.get("15", ""),
            "detail": "Customer approvals remain real gates.",
            "open": True,
        },
    ]
    return {
        "rules_version": PHASE511_RULES_VERSION,
        "ok": all(item["ok"] for item in probes),
        "probes": probes,
        "resolved_requirements_checked": len(probes),
        "requirement_identity_note": (
            "R5 and R12 are intentionally retained as open legal/regulatory gates; a stale 'resolved' label is "
            "not used for them."
        ),
    }


def owner_decision_payload(blueprint: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "record": "phase5.11-owner-decisions.json",
        "record_version": "5.11-1",
        "phase": "5.11A",
        "rules_version": PHASE511_RULES_VERSION,
        "run_id": "run-0627ffc6a2ac",
        "synthetic_demo_only": True,
        "not_legal_advice": True,
        "refines": ["docs/fin-509/phase5.9-owner-decisions.md"],
        "all_previous_decisions_remain_valid": True,
        "decision_count": len(OWNER_DECISIONS),
        "decisions": [dict(item) for item in OWNER_DECISIONS],
        "blueprint": blueprint_identity(blueprint),
        "legal_gates": [dict(item) for item in LEGAL_GATES],
        "commercial_integrity": {
            "total_eur": EXPECTED_TOTAL_EUR,
            "payment_amounts_eur": list(EXPECTED_PAYMENT_AMOUNTS),
            "payment_percentages": list(EXPECTED_PAYMENT_PERCENTAGES),
            "liability_caps_eur": {
                "general": 120_000,
                "data_protection_and_transfers": 240_000,
                "confidentiality_and_ip": 240_000,
            },
            "commercial_confirmation_status": LIABILITY_COMMERCIAL_STATUS,
            "legal_review_status": LIABILITY_LEGAL_STATUS,
            "signature_eligibility": SIGNATURE_ELIGIBILITY,
        },
    }


def statuses() -> dict[str, str]:
    return {
        "commercial_confirmation_status": LIABILITY_COMMERCIAL_STATUS,
        "legal_review_status": LIABILITY_LEGAL_STATUS,
        "signature_eligibility": SIGNATURE_ELIGIBILITY,
    }
