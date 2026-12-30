"""Deterministic source fixtures for the offline Scenario B positive workflow.

Scenario B is a self-contained, synthetic "happy path": a complete requirement set, a fixed
technical Blueprint, agreed commercial terms, explicitly labelled synthetic confirmations, a
repairable initial draft, and a clean final candidate.  Nothing in this module calls a model,
a network service, Jira, Notion, or a production database.  The generated fixtures are inputs
for the offline validation and mock-audit demonstration in ``scenario_b``.

The text of the fixtures deliberately carries the marker
``SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL``.  It must never be
used as a real legal opinion, a real approval, or a real customer commitment.
"""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import date
from typing import Any

from ..models import RequirementScope, SOWDocument, TechnicalBlueprint
from ..policy import canonical_json
from ..tools.planner import ToolCallPlan
from .conformance import check_blueprint_conformance
from .scenario_b_rules import (
    B19_P6_FINAL_ACCEPTANCE_STATEMENT,
    B20_ADDITIONAL_INVOICE_FORMULA,
    B20_CREDIT_NOTE_RULE,
    B20_MAXIMUM_NET_INVOICED_USD,
    B20_NET_INVOICED_FORMULA,
    B21_BUSINESS_DAY_DEFINITION,
    B21_BUSINESS_DAY_RULE,
    B22_OWNER_DECISION_HISTORY,
    B23_REPEATED_REJECTION_GROUNDS,
    B23_REPEATED_REJECTION_RULE,
    B24_ACCEPTANCE_PACK_STATEMENT,
    B25_GDPR_EVIDENCE_STATEMENT,
    BERLIN_PUBLIC_HOLIDAY_TABLE,
    CF01_OWNER_DECISION_RULE,
    CF02_EXTERNAL_CALL_POLICY_STATEMENT,
    CF_OWNER_DECISION_HISTORY,
    CF_OWNER_DECISION_IDS,
    compute_delivery_calendar_schedule,
)

SCENARIO_ID = "scenario-b-positive-complete-v1"
SCENARIO_LABEL = "SYNTHETIC TEST FIXTURE — SCENARIO B POSITIVE / COMPLETE SELF-CONTAINED WORKFLOW"
SYNTHETIC_MARKER = "SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL"
BLUEPRINT_ID = "SOWB-BLUEPRINT-001"
BLUEPRINT_VERSION = "1.4.0"
PREVIOUS_BLUEPRINT_VERSION = "1.3.0"
RUN_ID = "run-scenario-b-synthetic-001"
REVIEW_ID = RUN_ID
AUDIT_ID = "audit-scenario-b-rev2-mock-001"
PARENT_AUDIT_ID = "audit-scenario-b-rev1-mock-001"
JIRA_PROJECT_KEY = "SOWBTEST"
PROJECT_START = date(2027, 1, 4)
FIXTURE_DATE = "2027-01-04"

REQUIRED_CONFIRMATION_ROLES = (
    "dpo",
    "compliance_lead",
    "works_council",
    "liability_cap_confirmation",
    "legal_review",
)

#: Evidence-only source roles added in Phase 5.12B to substantiate the commercial, warranty,
#: SLA/hypercare, acceptance, payment, IP, termination and confidentiality clauses. They do
#: not carry a synthetic confirmation and are not part of ``REQUIRED_CONFIRMATION_ROLES``.
EVIDENCE_SUPPORT_ROLES = (
    "governance",
    "warranty",
    "service_levels",
    "acceptance_procedure",
    "commercial_terms",
    "payment_schedule",
    "intellectual_property",
    "termination",
    "confidentiality",
    "commercial_variation",
)

SEMANTIC_VERIFICATION_VERSION = "scenario-b-semantic-support-5.18A-1"
LIVE_CONFIG_ID = "SCENARIO-B-CONTROLLED-LIVE-001"
# Historical Phase 5.12C feed configuration (preserved for the offline fixture and archive).
LIVE_CONFIG_VERSION = "1.5.0"
# Effective Phase 5.19 configuration: three Critic audits only, no generation, repair, retry,
# extra audit or other stale Phase 5.12C permission. The old configuration is archived.
PHASE519_LIVE_CONFIG_VERSION = "1.6.0"
PHASE519_ADDITIONAL_CAP_USD = 3.0
PHASE519_PRIOR_TOTAL_SPENT_USD = 15.099945
PHASE519_OVERALL_REMAINING_USD = 8.900055
PHASE519_PRIMARY_AUDITS = 1
PHASE519_DIAGNOSTIC_AUDITS = 2
PHASE519_CRITIC_CALLS = PHASE519_PRIMARY_AUDITS + PHASE519_DIAGNOSTIC_AUDITS
LIVE_RUN_ID = "run-scenario-b-live-001"
LIVE_SESSION_ID = "phase512b-live-001"
LIVE_STORE_PATH = "data/scenario_b_live/runs.db"
LIVE_CLARIFICATION_DB = "data/scenario_b_live/clarifications.db"
APPROVED_BUDGET_USD = 24.0
PHASE512_ADDITIONAL_CAP_USD = 5.0
PRIOR_TOTAL_SPENT_USD = 13.759397
OVERALL_REMAINING_USD = round(APPROVED_BUDGET_USD - PRIOR_TOTAL_SPENT_USD, 6)


def dump_json(payload: Any) -> str:
    """The stable, human-readable JSON representation used for committed fixtures."""
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical_digest(payload: Any) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def blueprint_digest(fixture: dict[str, Any]) -> str:
    """SHA-256 of the complete Blueprint fixture excluding its own ``sha256`` field."""
    material = {key: value for key, value in fixture.items() if key != "sha256"}
    return canonical_digest(material)


# --------------------------------------------------------------------------------------
# Business brief and fixed Blueprint
# --------------------------------------------------------------------------------------


def _business_brief() -> dict[str, Any]:
    scope = RequirementScope.model_validate(
        {
            "title": "Synthetic Customer Operations Platform — Scenario B",
            "client_name": "SYNTHETIC TEST CUSTOMER GmbH — NOT A REAL CUSTOMER",
            "vendor_name": "SYNTHETIC TEST VENDOR — SOWSprint Demo",
            "business_goal": (
                "Stand up a synthetic customer-operations case-management platform with "
                "evidence-linked documents and a TEST ONLY Jira/Notion delivery-workspace plan."
            ),
            "problem_statement": (
                "The synthetic customer needs a deterministic, auditable positive scenario that "
                "exercises intake, assignment, SLA tracking, controlled document generation, and "
                "a test-only integration plan without real customer data or any external call "
                "(including any read-only external call) or external write."
            ),
            "deliverables": [
                "A fixed four-milestone delivery Blueprint with epics, stories, acceptance "
                "criteria, dependencies, story points, NFRs, and Definition of Done.",
                "A synthetic case-management application covering intake, assignment, SLA "
                "tracking, template versioning, and evidence-linked PDF generation.",
                "A complete SOW dataset with agreed commercial terms, six payments, pro-rata "
                "termination rules, a 90-day warranty, a liability cap, and German law.",
                "A TEST ONLY Jira and Notion dry-run payload plan with validation output, "
                  +
                "using only local synthetic data and simulation of integrations, with zero "
                  +
                "external calls (including any read-only external call) and zero external writes.",
                "A deterministic audit/acceptance trail and an approval-binding expectation for "
                  +
                "the exact final revision.",
            ],
            "out_of_scope": [
                "Any real customer, supplier, data subject, or personal data.",
                "Production Jira, Notion, or identity-provider configuration.",
                "Live LLM generation, paid provider calls, external calls (including any "
                "read-only external call) or real API writes.",
                "Real legal advice, real approvals, real signatures, or real payments.",
                "Production availability targets beyond the synthetic test window.",
            ],
            "constraints": [
                "Offline-only validation; no network calls or external calls (including no "
                "read-only external calls); local synthetic data and simulation of integrations "
                "only.",
                "All confirmations must be marked as synthetic test fixtures.",
                "The Blueprint is fixed before the workflow starts and must not drift.",
                "Commercial totals, payment percentages, warranty, liability cap, and pro-rata "
                "rules are fixed protected terms.",
            ],
            "integrations": [
                "Synthetic Jira TEST ONLY project placeholder (no real project).",
                "Synthetic Notion TEST ONLY parent-page placeholder (no real page).",
                "Synthetic identity provider for test users only.",
                "Synthetic evidence corpus with labelled chunk ids and a semantic support matrix.",
            ],
            "target_users": [
                "Synthetic operations administrator",
                "Synthetic case worker",
                "Synthetic compliance lead",
                "Synthetic DPO persona",
                "Synthetic delivery lead",
            ],
            "success_metrics": [
                "All 13 stories have testable Given/When/Then acceptance criteria.",
                "The final candidate passes blueprint conformance, schedule completeness, "
                "commercial consistency, PDF consistency, and the deterministic mock audit.",
                "The final candidate is accepted by the existing Candidate Acceptance function "
                "after removing one specific defect.",
                "No high or critical finding remains in the final audit.",
                CF02_EXTERNAL_CALL_POLICY_STATEMENT,
                "No approval is recorded automatically; the exact-revision approval remains "
                "pending a real human decision.",
            ],
            "assumptions": [
                "The scenario is a test fixture, not a real procurement.",
                "The fixed Blueprint and commercial terms are synthetic baselines.",
                "The synthetic evidence and confirmations are sufficient for the offline "
                "demonstration only.",
                "No external call or write is authorised by this fixture; any later live use is "
                "outside this SOW and requires separate owner authorisation.",
            ],
            "risks": [
                "A reader could mistake a synthetic confirmation for a real approval; every "
                "artifact therefore carries the synthetic marker and explicit non-real flags.",
                "A mock audit must never be mistaken for a real Critic call; it carries a MOCK "
                "AUDIT label and zero-call counters.",
                "The deterministic PDF check can be sensitive to unrendered schedule fields; the "
                "fixture schedules contain only fields the existing renderer emits.",
            ],
            "compliance_flags": [
                "GDPR",
                "German Works Council Constitution Act (BetrVG) section 87(1)(6)",
                "Data protection by design",
                "Synthetic test data only",
            ],
            "jurisdiction": "EU",
            "timeline_weeks": 16,
            "budget_range": "USD 480,000 fixed price — synthetic test fixture, not a real budget",
            "team_size": 8,
            "status": "COMPLETE",
            "confidence": 1.0,
            "clarifying_questions": [],
            "missing_variables": [],
            "detected_signals": {"scenario": ["scenario-b", "pre-fixed-blueprint"]},
            "revision": 0,
        }
    )
    return {
        "scenario_id": SCENARIO_ID,
        "scenario_family": "B",
        "scenario_kind": "positive_complete_synthetic_workflow",
        "synthetic": True,
        "label": SCENARIO_LABEL,
        "synthetic_marker": SYNTHETIC_MARKER,
        "synthetic_disclaimer": (
            "This is an offline test fixture. It is not a real customer requirement, not a real "
            "procurement, not legal advice, and not an approval."
        ),
        "requirement_scope": scope.model_dump(mode="json"),
        "requirements": [
            {
                "id": "REQ-B-01",
                "type": "functional",
                "priority": "Must",
                "statement": (
                    "Provide synthetic identity, role-based access, an immutable audit-event "
                    "backbone, and a reproducible offline test environment."
                ),
                "acceptance_criteria": [
                    "Synthetic test users can sign in and are restricted by role.",
                    "Every relevant case or document action creates an ordered audit event.",
                    "CI runs lint, unit, and synthetic smoke checks without live credentials.",
                ],
                "mapped_stories": ["SOWB-1", "SOWB-2", "SOWB-3"],
                "verification": "Story acceptance criteria and automated synthetic smoke tests.",
            },
            {
                "id": "REQ-B-02",
                "type": "functional",
                "priority": "Must",
                "statement": (
                    "Support synthetic case intake and validation, assignment to eligible test "
                    "users, and SLA clocks with pause/resume handling."
                ),
                "acceptance_criteria": [
                    "Invalid synthetic case payloads are rejected with clear errors.",
                    "Assignment changes status and records an audit event.",
                    "SLA due dates and alerts are deterministic under the test calendar.",
                ],
                "mapped_stories": ["SOWB-4", "SOWB-5", "SOWB-6"],
                "verification": "Story acceptance criteria and deterministic synthetic test cases.",
            },
            {
                "id": "REQ-B-03",
                "type": "functional",
                "priority": "Must",
                "statement": (
                    "Provide template versioning, evidence-linked PDF generation, and a TEST ONLY "
                    "Jira/Notion payload adapter that uses local synthetic data and simulation "
                    "of integrations only, with zero external calls (including read-only calls) "
                    "and zero external writes."
                ),
                "acceptance_criteria": [
                    "Template versions are immutable after publication.",
                    "The generated PDF contains every supplied synthetic clause and citation.",
                    CF02_EXTERNAL_CALL_POLICY_STATEMENT,
                ],
                "mapped_stories": ["SOWB-7", "SOWB-8", "SOWB-9"],
                "verification": (
                    "Story acceptance criteria, PDF consistency check, and plan preview with "
                    "zero external calls (including read-only calls) and zero external writes."
                ),
            },
            {
                "id": "REQ-B-04",
                "type": "compliance",
                "priority": "Must",
                "statement": (
                    "Apply synthetic data minimisation, retention, DPO consultation fixtures, and "
                    "a clearly labelled synthetic Works Council consultation record."
                ),
                "acceptance_criteria": [
                    "No real personal data is used and retention is test-only.",
                    "Every compliance confirmation is marked as a synthetic test fixture.",
                    "No synthetic confirmation is presented as a real legal opinion or approval.",
                ],
                "mapped_stories": ["SOWB-9", "SOWB-10", "SOWB-11"],
                "verification": "Evidence-manifest labels and synthetic-confirmation flags.",
            },
            {
                "id": "REQ-B-05",
                "type": "non_functional",
                "priority": "Must",
                "statement": (
                    "Meet the synthetic test profile for availability, API latency, security "
                    "hardening, accessibility, observability, and audit retention."
                ),
                "acceptance_criteria": [
                    "The synthetic test profile reports at least 99.0% availability.",
                    "p95 API latency is at most 400 ms for the synthetic test profile.",
                    "No critical vulnerability or secret is present, and synthetic traces carry ids.",
                ],
                "mapped_stories": ["SOWB-3", "SOWB-12"],
                "verification": "Story acceptance criteria and synthetic non-functional checks.",
            },
            {
                "id": "REQ-B-06",
                "type": "functional",
                "priority": "Must",
                "statement": (
                    "Deliver an acceptance pack, cutover plan, 30-calendar-day hypercare plan, and "
                    "90-calendar-day warranty process with a clear TEST ONLY notice."
                ),
                "acceptance_criteria": [
                    "The acceptance pack contains test results, open risks, and synthetic "
                    "confirmation statuses.",
                    "Final Acceptance is the sole start point for the 30-calendar-day hypercare "
                    "and the 90-calendar-day warranty, and the warranty is documented.",
                    B24_ACCEPTANCE_PACK_STATEMENT,
                ],
                "mapped_stories": ["SOWB-13"],
                "verification": "Story acceptance criteria and SOW structured fields.",
            },
        ],
        "open_questions": [],
        "clarification_rounds": 0,
        "pre_fixed_blueprint_id": BLUEPRINT_ID,
        "pre_fixed_blueprint_version": BLUEPRINT_VERSION,
        "commercial_terms_file": "commercial-terms.json",
        "evidence_manifest_file": "synthetic-evidence-sources.json",
    }


def _criterion(given: str, when: str, then: str) -> dict[str, str]:
    return {"given": given, "when": when, "then": then}


def _story(
    key: str,
    title: str,
    as_a: str,
    i_want: str,
    so_that: str,
    points: int,
    priority: str,
    labels: list[str],
    depends_on: list[str],
    criteria: list[dict[str, str]],
) -> dict[str, Any]:
    return {
        "key": key,
        "title": title,
        "as_a": as_a,
        "i_want": i_want,
        "so_that": so_that,
        "acceptance_criteria": criteria,
        "story_points": points,
        "priority": priority,
        "labels": labels,
        "depends_on": depends_on,
    }


def _blueprint_fixture() -> dict[str, Any]:
    blueprint = TechnicalBlueprint.model_validate(
        {
            "solution_overview": (
                "A synthetic modular case-management platform for an offline positive workflow. "
                "It demonstrates intake, assignment, SLA clocks, template versioning, "
                "evidence-linked PDF generation, and a TEST ONLY integration plan; it uses no "
                "real customer data and makes no external call (including any read-only external "
                "call) or external write."
            ),
            "architecture_style": (
                "Modular service-oriented application with event-driven workers, deployed to a "
                "synthetic test environment."
            ),
            "tech_stack": [
                {
                    "layer": "frontend",
                    "technology": "React 19 + TypeScript",
                    "rationale": "Component-level synthetic UI tests and typed contracts.",
                    "alternatives_considered": ["Vue 3", "SvelteKit"],
                },
                {
                    "layer": "backend",
                    "technology": "Python 3.12 + FastAPI",
                    "rationale": "Clean schema validation and deterministic test tooling.",
                    "alternatives_considered": ["Node.js NestJS", "Django"],
                },
                {
                    "layer": "data",
                    "technology": "PostgreSQL 16",
                    "rationale": "Transactional synthetic cases, audit events, and document metadata.",
                    "alternatives_considered": ["MySQL 8", "SQLite"],
                },
                {
                    "layer": "async",
                    "technology": "Celery workers on Redis",
                    "rationale": "SLA timers and document-rendering jobs in the synthetic profile.",
                    "alternatives_considered": ["Temporal", "Dramatiq"],
                },
                {
                    "layer": "documents",
                    "technology": "ReportLab synthetic PDF pipeline",
                    "rationale": "Offline PDF generation with deterministic consistency checks.",
                    "alternatives_considered": ["WeasyPrint", "LaTeX"],
                },
                {
                    "layer": "observability",
                    "technology": "Structured logs + synthetic trace ids",
                    "rationale": "Correlates every synthetic action without external telemetry.",
                    "alternatives_considered": ["Hosted APM"],
                },
            ],
            "milestones": [
                {
                    "name": "M1 Foundation and Discovery",
                    "objective": (
                        "Establish the synthetic test stack, identity baseline, audit-event backbone, "
                        "and delivery governance."
                    ),
                    "duration_weeks": 3,
                    "epics": [
                        {
                            "key": "SOWB-E1",
                            "name": "Platform Foundation",
                            "objective": "Secure, observable, reproducible foundation for the demo.",
                            "stories": [
                                _story(
                                    "SOWB-1",
                                    "Identity and SSO baseline",
                                    "synthetic operations administrator",
                                    "single sign-on and role-based access for test users",
                                    "only authorised synthetic personas can access test case data",
                                    5,
                                    "Highest",
                                    ["foundation", "identity"],
                                    [],
                                    [
                                        _criterion(
                                            "synthetic test users",
                                            "they sign in through the synthetic identity provider",
                                            "role-based access is enforced and audited",
                                        ),
                                        _criterion(
                                            "an unauthenticated request",
                                            "it reaches a protected endpoint",
                                            "access is denied and logged",
                                        ),
                                    ],
                                ),
                                _story(
                                    "SOWB-2",
                                    "Audit event backbone",
                                    "synthetic compliance lead",
                                    "an immutable audit trail",
                                    "test evidence can be reconstructed in order",
                                    5,
                                    "High",
                                    ["foundation", "audit"],
                                    ["SOWB-1"],
                                    [
                                        _criterion(
                                            "a synthetic case or document action",
                                            "it succeeds or fails",
                                            "an immutable audit event records actor, time, and target",
                                        ),
                                        _criterion(
                                            "audit events are searched by synthetic case",
                                            "the query is executed",
                                            "all related events are returned in order",
                                        ),
                                    ],
                                ),
                                _story(
                                    "SOWB-3",
                                    "Test environment and CI baseline",
                                    "synthetic delivery lead",
                                    "a reproducible offline test environment",
                                    "the demo can be validated without external calls or writes",
                                    3,
                                    "High",
                                    ["foundation", "ci"],
                                    ["SOWB-1"],
                                    [
                                        _criterion(
                                            "the repository",
                                            "CI runs",
                                            "lint, unit tests, and synthetic smoke checks execute without live credentials",
                                        ),
                                        _criterion(
                                            "the test environment",
                                            "it is provisioned",
                                            "it is labelled TEST ONLY and contains no production data",
                                        ),
                                    ],
                                ),
                            ],
                        }
                    ],
                },
                {
                    "name": "M2 Core Case Management",
                    "objective": "Deliver synthetic case intake, assignment, and SLA handling.",
                    "duration_weeks": 4,
                    "epics": [
                        {
                            "key": "SOWB-E2",
                            "name": "Case Lifecycle",
                            "objective": "Deterministic lifecycle for synthetic customer operations.",
                            "stories": [
                                _story(
                                    "SOWB-4",
                                    "Case intake and validation",
                                    "synthetic case worker",
                                    "to submit and validate synthetic cases",
                                    "only complete cases enter the workflow",
                                    8,
                                    "Highest",
                                    ["case", "validation"],
                                    ["SOWB-2"],
                                    [
                                        _criterion(
                                            "a synthetic case payload",
                                            "required fields are valid",
                                            "a case is created with a generated id and status New",
                                        ),
                                        _criterion(
                                            "a synthetic case payload with missing required fields",
                                            "it is submitted",
                                            "clear errors are returned and no case is created",
                                        ),
                                    ],
                                ),
                                _story(
                                    "SOWB-5",
                                    "Assignment workflow",
                                    "synthetic delivery lead",
                                    "to assign an eligible synthetic case worker",
                                    "work is owned and auditable",
                                    5,
                                    "High",
                                    ["case", "assignment"],
                                    ["SOWB-4"],
                                    [
                                        _criterion(
                                            "an unassigned synthetic case",
                                            "it is assigned to an eligible test user",
                                            "status becomes Assigned and an audit event is recorded",
                                        ),
                                        _criterion(
                                            "an ineligible synthetic user",
                                            "assignment is attempted",
                                            "the assignment is rejected",
                                        ),
                                    ],
                                ),
                                _story(
                                    "SOWB-6",
                                    "SLA clock and alerts",
                                    "synthetic case worker",
                                    "deterministic SLA clocks and alerts",
                                    "synthetic deadlines are transparent",
                                    5,
                                    "High",
                                    ["case", "sla"],
                                    ["SOWB-4", "SOWB-5"],
                                    [
                                        _criterion(
                                            "an active synthetic case",
                                            "its synthetic due date is reached",
                                            "an alert is raised with the case id",
                                        ),
                                        _criterion(
                                            "a customer dependency pauses a synthetic case",
                                            "the dependency is resolved",
                                            "the SLA clock resumes with the configured calendar",
                                        ),
                                    ],
                                ),
                            ],
                        }
                    ],
                },
                {
                    "name": "M3 Document Automation and Integrations",
                    "objective": (
                        "Deliver template versioning, evidence-linked PDF output, and a TEST ONLY "
                        "Jira/Notion payload adapter."
                    ),
                    "duration_weeks": 5,
                    "epics": [
                        {
                            "key": "SOWB-E3",
                            "name": "Document Automation",
                            "objective": "Controlled synthetic documents and integration payloads.",
                            "stories": [
                                _story(
                                    "SOWB-7",
                                    "Template versioning",
                                    "synthetic compliance lead",
                                    "immutable approved template versions",
                                    "documents always reference a known template",
                                    5,
                                    "High",
                                    ["document", "versioning"],
                                    ["SOWB-4"],
                                    [
                                        _criterion(
                                            "an approved synthetic template",
                                            "a newer version is published",
                                            "new documents use the new version and existing documents keep the original",
                                        ),
                                        _criterion(
                                            "a template version change",
                                            "it is published",
                                            "the new version is audited",
                                        ),
                                    ],
                                ),
                                _story(
                                    "SOWB-8",
                                    "Evidence-linked PDF generation",
                                    "synthetic case worker",
                                    "a PDF whose clauses and citations match the synthetic structure",
                                    "the demo proves deterministic document consistency",
                                    8,
                                    "Highest",
                                    ["document", "pdf"],
                                    ["SOWB-2", "SOWB-7"],
                                    [
                                        _criterion(
                                            "a synthetic case with citations",
                                            "its PDF is generated",
                                            "every rendered clause, field, payment, and attached schedule appears",
                                        ),
                                        _criterion(
                                            "a synthetic citation",
                                            "it is not present in the evidence manifest",
                                            "generation fails with a clear error",
                                        ),
                                    ],
                                ),
                                _story(
                                    "SOWB-9",
                                    "Jira and Notion test-environment adapter",
                                    "synthetic delivery lead",
                                    "a dry-run payload plan for TEST ONLY Jira and Notion placeholders, using local synthetic data and simulation of integrations",
                                    "integration structure is validated without any external call or write",
                                    8,
                                    "High",
                                    ["integration", "test-only"],
                                    ["SOWB-3", "SOWB-7"],
                                    [
                                        _criterion(
                                            "a dry-run payload plan",
                                            "it is validated in TEST ONLY mode",
                                            "every simulated call matches the tool schema, only local synthetic data is used, and zero external calls (including any read-only external call) and zero external writes occur. "
                                            + CF02_EXTERNAL_CALL_POLICY_STATEMENT,
                                        ),
                                        _criterion(
                                            "the adapter is asked to run live",
                                            "the test-only guard is absent",
                                            "the operation is refused",
                                        ),
                                    ],
                                ),
                            ],
                        }
                    ],
                },
                {
                    "name": "M4 Compliance, Hardening and Acceptance",
                    "objective": (
                        "Complete synthetic compliance fixtures, hardening, cutover and the M4 "
                        "acceptance pack; demonstrate SOWB-13 hypercare and warranty visibility "
                        "and retention-period expiry in isolated simulations without starting "
                        "Hypercare or Warranty, creating Final Acceptance or deleting working data."
                    ),
                    "duration_weeks": 4,
                    "epics": [
                        {
                            "key": "SOWB-E4",
                            "name": "Production Readiness",
                            "objective": "Evidence-backed readiness under synthetic constraints.",
                            "stories": [
                                _story(
                                    "SOWB-10",
                                    "GDPR retention and data-minimisation controls",
                                    "synthetic DPO persona",
                                    "test-only retention and minimisation controls",
                                    "the synthetic processing record is coherent",
                                    5,
                                    "High",
                                    ["compliance", "retention"],
                                    ["SOWB-2"],
                                    [
                                        _criterion(
                                            "synthetic personal data",
                                            "the test retention period elapses or, before M4 "
                                            "acceptance, an isolated time simulation of that "
                                            "period is run in an isolated test context",
                                            "retention-period expiry, data purge, temporary "
                                            "archiving and an audit event are verified; the "
                                            "simulation must not change actual retention periods, "
                                            "delete working data or create Final Acceptance",
                                        ),
                                        _criterion(
                                            "the synthetic processing record",
                                            "it is reviewed",
                                            "the data inventory matches the synthetic DPO fixture",
                                        ),
                                        _criterion(
                                            "the retention-period expiry is being demonstrated "
                                            "before M4 acceptance in an isolated test context",
                                            "an isolated time simulation of the 90-calendar-day "
                                            "or 30-calendar-day retention period is run",
                                            "retention-period expiry, mandatory deletion, "
                                            "temporary archiving and deletion-event logging in "
                                            "the audit trail are verified; the simulation must not "
                                            "change actual retention periods, delete working data "
                                            "or create Final Acceptance; actual retention remains "
                                            "90 calendar days after Final Acceptance or 30 calendar "
                                            "days after early termination, whichever is earlier, "
                                            "and final deletion remains mandatory",
                                        ),
                                    ],
                                ),
                                _story(
                                    "SOWB-11",
                                    "Works Council consultation record",
                                    "synthetic delivery lead",
                                    "a clearly labelled synthetic Works Council record",
                                    "the demo never claims a real consultation",
                                    3,
                                    "Medium",
                                    ["compliance", "works-council"],
                                    ["SOWB-10"],
                                    [
                                        _criterion(
                                            "the synthetic consultation fixture",
                                            "consultation status is checked",
                                            "the record carries the synthetic marker and makes no real-approval claim",
                                        ),
                                        _criterion(
                                            "the consultation record",
                                            "it is updated",
                                            "its version and change are audited",
                                        ),
                                    ],
                                ),
                                _story(
                                    "SOWB-12",
                                    "Security and performance hardening",
                                    "synthetic delivery lead",
                                    "the synthetic platform to meet its test security and latency profile",
                                    "the acceptance pack has deterministic performance evidence",
                                    8,
                                    "Highest",
                                    ["hardening", "security"],
                                    ["SOWB-1", "SOWB-4", "SOWB-8"],
                                    [
                                        _criterion(
                                            "the synthetic test load profile",
                                            "the p95 API latency check runs",
                                            "latency is at most 400 ms",
                                        ),
                                        _criterion(
                                            "the synthetic repository and test output",
                                            "the security scan runs",
                                            "no critical vulnerability, secret, or live credential is present",
                                        ),
                                    ],
                                ),
                                _story(
                                    "SOWB-13",
                                    "Cutover, hypercare and acceptance pack",
                                    "synthetic delivery lead",
                                    "an acceptance pack and cutover plan with a TEST ONLY notice",
                                    "the final candidate can be reviewed deterministically",
                                    5,
                                    "High",
                                    ["acceptance", "handover"],
                                    ["SOWB-10", "SOWB-11", "SOWB-12"],
                                    [
                                        _criterion(
                                            "SOWB-10, SOWB-11 and SOWB-12 are individually "
                                            "accepted under the SOW and all other prior synthetic "
                                            "stories are accepted through their milestone acceptance",
                                            "the SOWB-13 acceptance pack is assembled",
                                            "it contains test results, open risks, synthetic "
                                            "confirmations, a TEST ONLY notice, and the statement: "
                                            + B24_ACCEPTANCE_PACK_STATEMENT
                                            + " SOWB-13 is "
                                            "accepted together with M4 and needs no separate "
                                            "preliminary acceptance to form the pack",
                                        ),
                                        _criterion(
                                            "the M4 acceptance pack is being prepared in an "
                                            "isolated test context",
                                            "a controlled synthetic simulation of a future "
                                            "Hypercare start is run",
                                            "the availability of information on the "
                                            "30-calendar-day Hypercare, the 90-calendar-day "
                                            "Warranty, SLA and incident handling and the start "
                                            "conditions is demonstrated without starting actual "
                                            "Hypercare or Warranty, creating Final Acceptance, "
                                            "triggering P5 or P6, altering production records or "
                                            "calling external integrations; Final Acceptance "
                                            "remains the sole start point",
                                        ),
                                    ],
                                ),
                            ],
                        }
                    ],
                },
            ],
            "non_functional_requirements": [
                "Synthetic test-environment availability is at least 99.0% during the acceptance window.",
                "p95 API latency is at most 400 ms for the synthetic test profile.",
                "All substantive SOW clauses cite a synthetic evidence chunk id from the fixture manifest.",
                "Audit events are append-only and retained for the synthetic test period.",
                "No real personal data, production credential, or real customer record is used.",
                "Generated documents carry the synthetic fixture marker and a TEST ONLY notice.",
                "Synthetic UI flows target WCAG 2.2 AA for the tested views.",
                "Every synthetic run emits structured logs with a trace id.",
            ],
            "definition_of_done": [
                "All 13 stories are demonstrated with synthetic test evidence.",
                "Lint, unit tests, and synthetic smoke tests pass without live credentials or network calls.",
                "Blueprint conformance and schedule completeness deterministic checks pass on the final candidate.",
                "Commercial terms, payment schedule, and PDF consistency checks pass.",
                "No high or critical findings remain in the final mock audit.",
                "DPO, Compliance Lead, Works Council, liability-cap, and legal-review items are present only as clearly labelled synthetic test fixtures.",
                "The test environment and generated documents are labelled TEST ONLY.",
                "The 90-day warranty, liability cap, and pro-rata termination terms are documented.",
                "Milestone acceptance review, correction and re-review periods are automatically included in the calendar schedule; delivery weeks 1-3, 4-7, 8-12 and 13-16 are sequential work weeks and each dependent milestone starts only after completion of work and acceptance, including deemed acceptance, of the prior milestone.",
                "Individual story acceptance for SOWB-10 to SOWB-12 uses the approved five-Business-Day review, ten-Business-Day correction, five-Business-Day re-review and two-Business-Day escalation procedure, and deemed acceptance for sequencing is not financial confirmation of story points.",
                "The ten-Business-Day Final Acceptance review period starts on the later of M4 acceptance, including deemed acceptance, and delivery of the complete current Final Acceptance Pack.",
                B21_BUSINESS_DAY_DEFINITION
                + " Contractual deadlines use 17:00 Europe/Berlin on the last Business Day and the "
                "Berlin statutory public-holiday calendar.",
                "The final revision is traceable by revision_index 7, revision_number 8 and revision_label 'Revision 8', with owner-decision application history and no retroactive changes.",
                "The acceptance pack carries the B24 TEST ONLY statement: "
                + B24_ACCEPTANCE_PACK_STATEMENT,
                B23_REPEATED_REJECTION_RULE
                + " This rule applies to milestone acceptance, individual story acceptance and "
                "Final Acceptance; no narrower limitation applies.",
                CF02_EXTERNAL_CALL_POLICY_STATEMENT,
                "A real human approval for the exact final revision is recorded in the Workspace before any live provisioning.",
            ],
            "estimated_total_points": 0,
            "estimated_duration_weeks": 0,
        }
    )
    blueprint.recompute_totals()
    fixture: dict[str, Any] = {
        "id": BLUEPRINT_ID,
        "version": BLUEPRINT_VERSION,
        "status": "FIXED_BASELINE",
        "synthetic": True,
        "previous_version": PREVIOUS_BLUEPRINT_VERSION,
        "change_history": [
            {
                "version": "1.0.0",
                "sha256": "a0b754b9478eb8bd19269fa3052325cd04a75be02a65ce9ecc19787331a457dd",
                "status": "superseded_baseline_preserved_in_archive",
            },
            {
                "version": "1.1.0",
                "sha256": "5c768162fb89df3e841c443ca5d56af24880bfbd40135e54c0fd674be29c6eaf",
                "status": "superseded_baseline_preserved_in_archive",
                "change": (
                    "Phase 5.15A B12: clarified the M4 objective and the SOWB-13 acceptance "
                    "criterion so a controlled synthetic simulation of a future Hypercare start "
                    "in an isolated test context demonstrates the visibility of the "
                    "30-calendar-day Hypercare, 90-calendar-day Warranty, SLA and incident "
                    "handling and start conditions before M4 acceptance. The simulation does not "
                    "start actual Hypercare or Warranty, create Final Acceptance, trigger P5 or "
                    "P6, alter production records or call external integrations. Final Acceptance "
                    "remains the sole start point. Scope, four milestones, 13 stories, 73 story "
                    "points, the 16-week timeline and cost are unchanged."
                ),
            },
            {
                "version": "1.2.0",
                "sha256": "d24d1e6805feca68c1c41f3c6b9fde44bc8f332f1b42e5a33c5ad118a21b4553",
                "status": "superseded_baseline_preserved_in_archive",
                "change": (
                    "Phase 5.16A B13-B18: record individual acceptance of SOWB-10, SOWB-11 and "
                    "SOWB-12 before the SOWB-13 acceptance pack, with the approved 5/10/5/2 "
                    "Business-Day review, correction, re-review and escalation procedure and "
                    "deemed acceptance limited to sequencing (B13); permit an isolated time "
                    "simulation to verify retention-period expiry, mandatory deletion, temporary "
                    "archiving and deletion-event logging without changing actual retention, "
                    "deleting working data or creating Final Acceptance (B18); and record the "
                    "sequential work-week schedule, automatically included review periods and "
                    "the later-of Final Acceptance review start in the Definition of Done (B16/"
                    "B17). Scope, four milestones, 13 stories, 73 story points, the 16-week "
                    "delivery effort and cost are unchanged."
                ),
            },
            {
                "version": "1.3.0",
                "sha256": "eb1d8f063d2ec1d92d6a524b2c2a89bb29cb003ba28a165c24f7d3e064089a47",
                "status": "superseded_baseline_preserved_in_archive",
                "change": (
                    "Phase 5.17A B19-B25: require the B24 TEST ONLY acceptance-pack statement in "
                    "the SOWB-13 acceptance criteria; record the Berlin Business Day definition, "
                    "the Europe/Berlin 17:00 deadline rule and the Severity 1 restoration rule in "
                    "the Definition of Done (B21); and record explicit revision_index, "
                    "revision_number and revision_label traceability with decision application "
                    "history (B22). The B19 P6 timing, B20 net-invoiced cap, B23 repeated "
                    "rejection and B25 GDPR evidence decisions are commercial/document terms and "
                    "do not change the fixed Scope, four milestones, 13 stories, 73 story "
                    "points, the 16-week timeline or cost."
                ),
            },
            {
                "version": BLUEPRINT_VERSION,
                "change": (
                    "Phase 5.18 CF-01/CF-02: SOWB-9 now prohibits every external call, including "
                    "any read-only external call, and every external write; it uses only local "
                    "synthetic data and simulation of integrations. The Definition of Done "
                    "records the zero-external-calls policy and the B23 four-ground repeated-"
                    "rejection rule with no narrower limitation. Scope, four milestones, 13 "
                    "stories, 73 story points, the 16-week timeline and cost are unchanged."
                ),
            },
        ],
        "label": (
            "SYNTHETIC TEST FIXTURE — FIXED SCENARIO B TECHNICAL BLUEPRINT; NOT A REAL CLIENT "
            "APPROVAL"
        ),
        "approval_note": (
            "This fixed baseline is a synthetic scenario input, not a real client sign-off."
        ),
        "hash_algorithm": (
            "SHA-256 over canonical JSON of this fixture excluding the sha256 field"
        ),
        "blueprint": blueprint.model_dump(mode="json"),
    }
    fixture["sha256"] = blueprint_digest(fixture)
    return fixture


# --------------------------------------------------------------------------------------
# Commercial terms
# --------------------------------------------------------------------------------------


def _commercial_terms_5_16() -> dict[str, Any]:
    total = 480000.0
    percentages = [10.0, 15.0, 20.0, 20.0, 20.0, 15.0]
    names = [
        "P1 Synthetic kick-off and test baseline",
        "P2 M1 Foundation acceptance",
        "P3 M2 Core case management acceptance",
        "P4 M3 Document automation and integrations acceptance",
        "P5 M4 Functional acceptance",
        "P6 Final acceptance and handover",
    ]
    triggers = [
        (
            "P1 of USD 48,000 is earned upon completion of both the project kick-off and the "
            "recording of the initial agreed Blueprint version. No separate offline demonstration "
            "is required. P1 is a standalone mobilisation fee and becomes fully earned and "
            "non-refundable solely due to early termination once both conditions are met."
        ),
        "M1 acceptance certificate issued under clause 5, or M1 deemed acceptance under clause 5.",
        "M2 acceptance certificate issued under clause 5, or M2 deemed acceptance under clause 5.",
        "M3 acceptance certificate issued under clause 5, or M3 deemed acceptance under clause 5.",
        "M4 acceptance certificate issued under clause 5, or M4 deemed acceptance under clause 5.",
        "Final acceptance certificate or final deemed acceptance under clause 5 after the ten-Business-Day Final Acceptance review period that starts on the later of M4 acceptance, including deemed acceptance, and delivery of the complete Final Acceptance Pack; Final Acceptance starts the 30-calendar-day hypercare and the 90-calendar-day warranty and releases this payment.",
    ]
    milestone_ids = ["", "M1", "M2", "M3", "M4", ""]
    payments = [
        {
            "id": f"PAY-B-{index}",
            "name": name,
            "percentage": percentage,
            "amount_usd": round(total * percentage / 100.0, 2),
            "trigger": trigger,
            "milestone": milestone_ids[index - 1],
        }
        for index, (name, percentage, trigger) in enumerate(
            zip(names, percentages, triggers, strict=True), start=1
        )
    ]
    return {
        "scenario_id": SCENARIO_ID,
        "commercial_record_version": "5.16A-1",
        "previous_commercial_record_version": "5.15A-1",
        "previous_commercial_record_file": "archive/commercial-terms-v5.15A-1.json",
        "owner_decision_record": "docs/fin-509/phase5.16a-owner-decisions.json",
        "owner_decision_history": {
            "phase_5.13a": "docs/fin-509/phase5.13a-owner-decisions.json",
            "phase_5.15a": "docs/fin-509/phase5.15a-owner-decisions.json",
            "phase_5.16a": "docs/fin-509/phase5.16a-owner-decisions.json",
            "prior_decisions_preserved": [
                "B7", "B8", "B9", "B10", "B11", "B12"
            ],
            "new_decisions": ["B13", "B14", "B15", "B16", "B17", "B18"],
        },
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — COMMERCIAL TERMS — NOT A REAL AGREEMENT OR REAL PAYMENT"
        ),
        "synthetic_marker": SYNTHETIC_MARKER,
        "synthetic_disclaimer": (
            f"{SYNTHETIC_MARKER}. These commercial parameters are synthetic test data. They are "
            "not an offer, a real contract, a real invoice, or real legal advice."
        ),
        "baseline_status": "FIXED_SYNTHETIC_SCENARIO_TERMS — NOT A REAL AGREEMENT",
        "is_real_agreement": False,
        "currency": "USD",
        "total_value_usd": total,
        "payment_count": 6,
        "payments": payments,
        "payment_terms": (
            "Each payment is invoiced after its objective trigger is satisfied and is payable net "
            "30 days from a valid invoice. Amounts are fixed and exclusive of any synthetic tax "
            "placeholder."
        ),
        "payment_trigger_rule": (
            "Only the six triggers above release payment. P1 is earned only under Clause 4.2(a) "
            "and is not a milestone payment. P2, P3, P4 and P5 reference only M1, M2, M3 and M4 "
            "respectively, with deemed acceptance under Clause 5 available for each. P6 is "
            "released only on Final Acceptance and complete acceptance-pack handover under Clause "
            "5. No other trigger releases payment, and M5 or any later milestone is not part of "
            "the approved Blueprint."
        ),
        "acceptance_process": (
            "Each milestone requires a complete acceptance pack containing the deliverables, test "
            "results, open risks, synthetic confirmations, the TEST ONLY notice, and evidence "
            "that the applicable acceptance criteria and Definition of Done are met. The Customer "
            "has ten (10) Business Days to issue a written acceptance certificate or a written "
            "reasoned rejection. A rejection identifies the non-conforming items; the Supplier "
            "may remediate and resubmit within ten (10) Business Days, and the resubmission "
            "receives a new ten (10) Business-Day review. Deemed acceptance applies only after "
            "the review period. "
            "Final Acceptance occurs only after M4 acceptance and complete final acceptance-pack "
            "handover, and only then start hypercare and the warranty and release the final "
            "payment. For the M4 acceptance pack, the SOWB-13 visibility criterion is demonstrated "
            "by a controlled synthetic simulation of a future Hypercare start in an isolated test "
            "context. The simulation must not start actual Hypercare or Warranty, create Final "
            "Acceptance, trigger P5 or P6, alter production records or call external "
            "integrations. Final Acceptance remains the sole start point for Hypercare and "
            "Warranty. Before the SOWB-13 acceptance pack, SOWB-10, SOWB-11 and SOWB-12 are "
            "individually accepted: the Supplier delivers the story results, Given/When/Then "
            "acceptance criteria, test evidence and confirmation of the applicable Definition "
            "of Done elements; the Customer has five (5) Business Days to confirm acceptance in "
            "writing or send a written reasoned rejection listing the failed acceptance "
            "criteria; after a reasoned rejection the Supplier may fix the identified failures "
            "within ten (10) Business Days and resubmit, and the resubmission receives a new "
            "five (5) Business-Day review period; if the Customer does not respond, the story is "
            "escalated to an authorised Customer representative who has two (2) additional "
            "Business Days to respond; and if no reasoned rejection is sent by the end of the "
            "escalation period, the story is deemed accepted solely for the SOWB-13 prerequisite "
            "and forming the M4 acceptance pack. Individual story acceptance, including deemed "
            "acceptance, is not M4 acceptance, Final Acceptance or authorisation of P5 or P6, "
            "and automatic acceptance for sequencing does not create financial confirmation of "
            "story points; the pro-rata calculation on early termination counts only story "
            "points accepted by the Customer in writing. SOWB-13 is accepted together with M4 "
            "and needs no separate preliminary acceptance to form the M4 acceptance pack; for "
            "SOWB-1 to SOWB-9 the SOWB-13 prerequisite is confirmed by acceptance of the "
            "relevant prior milestones. The ten-Business-Day Final Acceptance review period "
            "shall commence on the later of the acceptance of Milestone M4, including deemed "
            "acceptance, and the delivery of the complete Final Acceptance Pack; a pack "
            "delivered before M4 acceptance remains valid if current and complete, and without "
            "a reasoned rejection or written acceptance in the period Final deemed acceptance "
            "occurs. The existing correction and re-review rules remain. An isolated time "
            "simulation in an isolated test context may verify retention-period expiry, "
            "mandatory deletion, temporary archiving and deletion-event logging in the audit "
            "trail; it must not change actual retention periods, delete working data or create "
            "Final Acceptance."
        ),
        "final_acceptance_definition": (
            "Final Acceptance occurs only after M4 acceptance, including deemed acceptance, and "
            "delivery of the complete Final Acceptance Pack, when the Customer issues the final "
            "acceptance certificate or final deemed acceptance occurs. The ten-Business-Day "
            "Final Acceptance review period shall commence on the later of the acceptance of "
            "Milestone M4, including deemed acceptance, and the delivery of the complete Final "
            "Acceptance Pack. A Final Acceptance Pack delivered before M4 acceptance remains "
            "valid if current and complete; the review period starts after M4 acceptance. "
            "Without a reasoned rejection or written acceptance in the period, Final deemed "
            "acceptance occurs on expiry of the review period. The existing correction and "
            "re-review rules remain. Final Acceptance starts hypercare and the warranty and "
            "releases the final payment. It is not conditional on warranty start or on payment. "
            "Final Acceptance remains the sole start point for Hypercare and Warranty; a "
            "controlled synthetic simulation under the acceptance procedure is not Final "
            "Acceptance."
        ),
        "hypercare_acceptance_demonstration": {
            "story": "SOWB-13",
            "milestone": "M4",
            "mechanism": (
                "controlled synthetic simulation of a future Hypercare start within the M4 "
                "demonstration"
            ),
            "context": "isolated test context",
            "statement": (
                "A controlled synthetic simulation of a future Hypercare start within the M4 "
                "demonstration, in an isolated test context, may be used to confirm the SOWB-13 "
                "acceptance criteria before M4 acceptance. The simulation must not start actual "
                "Hypercare or Warranty, create Final Acceptance, trigger P5 or P6, alter "
                "production records or call external integrations. Final Acceptance remains the "
                "sole start point for Hypercare and Warranty."
            ),
            "prohibited_effects": [
                "start actual Hypercare",
                "start actual Warranty",
                "create Final Acceptance",
                "trigger P5",
                "trigger P6",
                "alter production records",
                "call external integrations",
            ],
            "sole_start_point": "Final Acceptance",
        },
        "owner_decisions": {
            "record_version": "5.16A-1",
            "record_file": "docs/fin-509/phase5.16a-owner-decisions.json",
            "decision_ids": ["B13", "B14", "B15", "B16", "B17", "B18"],
            "synthetic": True,
            "is_real_approval": False,
            "is_real_legal_opinion": False,
            "clarification_links": {
                "B13": "clar-3de6027021e7a282",
                "B14": "clar-11d9a3a2664814fe",
            },
            "prior_clarification_links": {
                "B10": "clar-27044a5c96ee520f",
                "B11": "clar-973239f3b694b20c",
            },
            "prior_decision_ids_preserved": ["B7", "B8", "B9", "B10", "B11", "B12"],
        },
        "individual_story_acceptance": {
            "applies_before": "SOWB-13 acceptance pack",
            "stories": ["SOWB-10", "SOWB-11", "SOWB-12"],
            "supplier_delivery": [
                "story results",
                "Given/When/Then acceptance criteria",
                "test evidence",
                "confirmation of the applicable Definition of Done elements",
            ],
            "customer_review_business_days": 5,
            "customer_response": (
                "written acceptance confirmation or written reasoned rejection listing the "
                "failed acceptance criteria"
            ),
            "rejection_fix_business_days": 10,
            "resubmission_review_business_days": 5,
            "escalation_business_days": 2,
            "escalation_target": "authorised Customer representative",
            "deemed_acceptance_condition": (
                "no reasoned rejection after expiry of the escalation period"
            ),
            "deemed_acceptance_scope": (
                "solely the SOWB-13 prerequisite and forming the M4 acceptance pack"
            ),
            "deemed_acceptance_is_financial_confirmation": False,
            "pro_rata_basis": "only story points accepted in writing by the Customer",
            "is_m4_acceptance": False,
            "is_final_acceptance": False,
            "authorises_p5_or_p6": False,
            "sowb_13_acceptance": (
                "SOWB-13 is accepted together with M4 and needs no separate preliminary "
                "acceptance to form the M4 acceptance pack"
            ),
            "prior_stories_prerequisite": (
                "for SOWB-1 to SOWB-9 the SOWB-13 prerequisite is confirmed by acceptance of "
                "the relevant prior milestones"
            ),
            "recording": (
                "all decisions, rejections, deadlines and escalations are recorded in the audit "
                "trail with the story ID and a timestamp"
            ),
        },
        "third_party_costs": {
            "statement": "Documented non-refundable third-party costs at actual cost.",
            "treatment": (
                "reimbursed at actual cost on a termination for convenience under Clause 15"
            ),
            "no_double_recovery": True,
            "maximum_aggregate_earned_usd": 480000.0,
            "included_within_maximum_aggregate_earned": True,
        },
        "delivery_schedule": {
            "basis": "sequential_work_weeks",
            "kickoff_start": "M1 starts at the project kick-off",
            "work_week_ranges": [
                {"milestone": "M1", "start": 1, "end": 3, "duration_weeks": 3},
                {"milestone": "M2", "start": 4, "end": 7, "duration_weeks": 4},
                {"milestone": "M3", "start": 8, "end": 12, "duration_weeks": 5},
                {"milestone": "M4", "start": 13, "end": 16, "duration_weeks": 4},
            ],
            "total_work_weeks": 16,
            "next_milestone_start_rule": (
                "each next dependent milestone starts only after completion of the preceding "
                "milestone's work and acceptance of the preceding milestone, including deemed "
                "acceptance"
            ),
            "acceptance_review_business_days": 10,
            "acceptance_correction_rereview_periods_included": True,
            "acceptance_periods_extend_calendar_beyond_work_period": True,
            "parallel_activities_not_double_counted": True,
            "other_schedule_changes": "Clause 7 written variation",
        },
        "final_acceptance_review": {
            "review_period_business_days": 10,
            "commencement": (
                "later of formal or contractual deemed acceptance of M4, and delivery of the "
                "complete Final Acceptance Pack"
            ),
            "exact_wording": (
                "The ten-Business-Day Final Acceptance review period shall commence on the "
                "later of the acceptance of Milestone M4, including deemed acceptance, and the "
                "delivery of the complete Final Acceptance Pack."
            ),
            "early_pack": (
                "a Final Acceptance Pack delivered before M4 acceptance remains valid if current "
                "and complete; the review period starts after M4 acceptance"
            ),
            "deemed_acceptance": (
                "without a reasoned rejection or written acceptance in the period, Final deemed "
                "acceptance occurs on expiry of the review period"
            ),
            "correction_and_re_review": "existing Clause 5.4 rules remain",
            "sole_trigger_for": ["Hypercare", "Warranty", "P6"],
        },
        "hypercare_days": 30,
        "hypercare_start": "Final Acceptance",
        "warranty_start": "Final Acceptance",
        "service_credits": (
            "No monetary service credits apply during the synthetic hypercare period because no "
            "separate monthly run fee is defined. SLA, incident-response, restoration and "
            "defect-remediation obligations remain in force."
        ),
        "defect_remediation": (
            "The Supplier repairs or re-performs a notified non-conformity at no additional "
            "charge during the 90-calendar-day warranty period."
        ),
        "pro_rata": {
            "termination_for_convenience": (
                "The Customer may terminate for convenience on 30 days' written notice."
            ),
            "partial_milestone_basis": (
                "For the in-flight milestone, the Supplier invoices the milestone fee multiplied "
                "by story points accepted in writing by the Customer divided by the milestone's "
                "total story points; deemed acceptance for sequencing does not count as written "
                "acceptance."
            ),
            "third_party_costs": "Documented non-refundable third-party costs at actual cost.",
            "already_earned": (
                "The value of fully accepted milestones is earned and is included in the final "
                "reconciliation without double counting; earned milestone values are not reopened."
            ),
            "cap": (
                "The maximum aggregate earned amount and the total of all invoices under this "
                "fixture may not exceed USD 480,000."
            ),
        },
        "liability": {
            "general_cap_usd": total,
            "increased_aggregate_cap_usd": 960000.0,
            "increased_aggregate_categories": [
                "data-protection breach",
                "intellectual-property infringement",
                "confidentiality breach",
            ],
            "increased_aggregate_combined": True,
            "total_limited_liability_cap_usd": 960000.0,
            "caps_additive": False,
            "same_damage_counted_once": True,
            "caps_fixed_independent_of_payments": True,
            "cap_basis": (
                "Fixed general cap of USD 480,000 and one combined increased aggregate cap of "
                "USD 960,000, recorded in synthetic confirmation CONF-B-LIABILITY-CAP and "
                "synthetic variation SYN-COMMERCIAL-VARIATION-01. The caps are not additive."
            ),
            "intellectual_property_liability_statement": (
                "Liability for intellectual-property infringement is subject to the combined, "
                "non-additive aggregate liability cap of USD 960,000 applicable to "
                "data-protection breaches, intellectual-property infringement and "
                "confidentiality breaches, subject to the exceptions set out in Clause 9.4. "
                "The same damage shall not be recovered more than once."
            ),
            "excluded_heads": [
                "gross negligence",
                "wilful misconduct",
                "death or personal injury",
                "liability where limitation is prohibited by applicable law",
            ],
            "consequential_damages": (
                "No liability for indirect, consequential, special, or punitive damages or for "
                "loss of profit, revenue, or goodwill, except where mandatory German law "
                "prevents that exclusion."
            ),
            "confirmation_status": SYNTHETIC_MARKER,
            "confirmation_id": "CONF-B-LIABILITY-CAP",
            "confirmation_is_synthetic_fixture": True,
            "is_real_legal_opinion": False,
            "is_real_approval": False,
        },
        "termination_reconciliation": {
            "p1": {
                "payment_id": "PAY-B-1",
                "amount_usd": 48000.0,
                "standalone_mobilisation_fee": True,
                "earning_conditions": [
                    "project kick-off held",
                    "initial version of the agreed Blueprint recorded",
                ],
                "earning_statement": (
                    "P1 of USD 48,000 is earned upon completion of both the project kick-off and "
                    "the recording of the initial agreed Blueprint version. No separate offline "
                    "demonstration is required."
                ),
                "no_separate_offline_demonstration_required": True,
                "conditions_conjunctive": True,
                "fully_earned_once_conditions_met": True,
                "non_refundable_solely_due_to_early_termination_after_conditions": True,
            },
            "earned_components": [
                "P1 if the earning conditions are met",
                "value of fully accepted milestones",
                "pro-rata value of the unfinished milestone",
                "P6 only on Final Acceptance and acceptance-pack transfer conditions",
                "Documented non-refundable third-party costs at actual cost.",
            ],
            "milestone_fees": [
                {
                    "milestone": "M1",
                    "payment_id": "PAY-B-2",
                    "amount_usd": 72000.0,
                    "story_points": 13,
                },
                {
                    "milestone": "M2",
                    "payment_id": "PAY-B-3",
                    "amount_usd": 96000.0,
                    "story_points": 18,
                },
                {
                    "milestone": "M3",
                    "payment_id": "PAY-B-4",
                    "amount_usd": 96000.0,
                    "story_points": 21,
                },
                {
                    "milestone": "M4",
                    "payment_id": "PAY-B-5",
                    "amount_usd": 96000.0,
                    "story_points": 21,
                },
            ],
            "maximum_aggregate_earned_usd": 480000.0,
            "no_double_counting": True,
            "p6_conditions": [
                "Final Acceptance",
                "acceptance-pack transfer conditions",
            ],
            "reconciliation": {
                "track_separately": ["earned", "invoiced", "credited", "paid", "refunded"],
                "positive_balance": "additional invoice for the difference",
                "zero_balance": "no invoice",
                "negative_balance": "Credit Note reducing unpaid debt",
                "overpayment_refund_trigger": "amount actually paid above earned",
                "overpayment_refund_days": 30,
                "final_reconciliation_deadline_business_days": 10,
                "final_reconciliation_deadline_basis": (
                    "ten (10) Business Days following the effective date of termination for "
                    "convenience"
                ),
                "final_reconciliation_statement": (
                    "The Supplier shall prepare and deliver the final reconciliation statement to "
                    "the Customer within ten (10) Business Days following the effective date of "
                    "termination for convenience. Any actual overpayment shall be refunded within "
                    "thirty (30) calendar days following the earlier of the delivery of the final "
                    "reconciliation statement or the expiry of that ten-Business-Day period."
                ),
                "overpayment_refund_basis": (
                    "thirty (30) calendar days following the earlier of the delivery of the final "
                    "reconciliation statement or the expiry of the ten-Business-Day period"
                ),
                "late_reconciliation_does_not_extend_refund_deadline": True,
                "no_carry_forward": True,
            },
        },
        "retention": {
            "synthetic_test_data": True,
            "final_acceptance_days": 90,
            "early_termination_days": 30,
            "earlier_period_applies": True,
            "archiving_intermediate_only": True,
            "deletion_logged_in_audit_trail": True,
            "mandatory_final_deletion": True,
            "simulation": {
                "allowed": True,
                "context": "isolated test context",
                "mechanism": "isolated time simulation",
                "verifies": [
                    "retention-period expiry",
                    "mandatory deletion",
                    "temporary archiving",
                    "deletion-event logging in the audit trail",
                ],
                "must_not": [
                    "change actual retention periods",
                    "delete working data",
                    "create Final Acceptance",
                ],
                "actual_retention_unchanged": True,
                "final_deletion_mandatory": True,
                "statement": (
                    "Before M4 acceptance, an isolated time simulation in an isolated test "
                    "context may verify retention-period expiry, mandatory deletion, temporary "
                    "archiving and deletion-event logging in the audit trail. The simulation "
                    "must not change actual retention periods, delete working data or create "
                    "Final Acceptance. Synthetic test data is deleted 90 calendar days after "
                    "Final Acceptance or 30 calendar days after early termination, whichever "
                    "applicable period occurs earlier, and final deletion remains mandatory."
                ),
            },
        },
        "service_levels": {
            "availability_percent": 99.0,
            "severity_1": {
                "definition": [
                    "total system unavailability",
                    "critical data loss or corruption",
                    "unavailability of a critical function with no acceptable workaround",
                ],
                "initial_classifier": "responsible Service Manager",
                "dispute_rule": "higher criticality applies pending agreement",
                "response_hours": 4,
                "restoration_business_days": 1,
                "measured_from": "incident registration",
            },
            "monetary_service_credits": False,
            "separate_monthly_run_fee": False,
        },
        "precedence": [
            "signature page",
            "Schedule 2 (Commercial Terms)",
            "substantive SOW clauses",
            "Schedule 1 (Delivery Blueprint)",
            "fixed Blueprint SOWB-BLUEPRINT-001",
        ],
        "variation_record": {
            "id": "SYN-COMMERCIAL-VARIATION-01",
            "clause": "7",
            "decision_ids": [
                "B7", "B8", "B9", "B10", "B11", "B12", "B13", "B14", "B15", "B16", "B17", "B18"
            ],
            "previous_decision_ids": ["B7", "B8", "B9", "B10", "B11", "B12"],
            "additional_decision_record": "docs/fin-509/phase5.16a-owner-decisions.json",
            "synthetic": True,
            "real_signature": False,
            "real_legal_opinion": False,
            "real_approval": False,
            "note": (
                "Synthetic Clause 7 variation record for the offline demonstration; B10-B12 are "
                "recorded in the Phase 5.15A owner-decision record and B13-B18 in the Phase "
                "5.16A owner-decision record, and both are linked here. No real signature, "
                "approval or legal opinion is represented."
            ),
        },
        "warranty_days": 90,
        "warranty_scope": (
            "For 90 calendar days from Final Acceptance, the Supplier repairs or re-performs a "
            "notified non-conformity against the fixed Blueprint and the SOW at no additional "
            "charge. Intermediate milestone acceptance does not start the warranty."
        ),
        "governing_law": (
            "Federal Republic of Germany, excluding the UN Convention on Contracts for the "
            "International Sale of Goods (CISG) and conflict-of-laws rules."
        ),
        "place_of_jurisdiction": "Berlin, Germany",
        "jurisdiction_city": "Berlin",
        "commercial_change_control": (
            "No change to the total value, six-payment schedule, percentages, pro-rata rule, "
            "acceptance procedure, delivery schedule, final acceptance review, individual story "
            "acceptance, third-party cost treatment, hypercare, warranty, liability caps, "
            "retention, Severity 1 classification or order of precedence is effective without an "
            "explicit written variation under Clause 7. Synthetic owner decisions B7 to B9 are "
            "recorded as a synthetic written variation in SYN-COMMERCIAL-VARIATION-01. Phase "
            "5.15A owner decisions B10 to B12 and Phase 5.16A owner decisions B13 to B18 are "
            "recorded in their owner-decision records and applied in this fixture; they are "
            "synthetic and contain no real approval."
        ),
        "confirmation_ids": [
            "CONF-B-DPO",
            "CONF-B-COMPLIANCE",
            "CONF-B-WORKS-COUNCIL",
            "CONF-B-LIABILITY-CAP",
            "CONF-B-LEGAL-REVIEW",
        ],
    }


def _commercial_terms_5_17() -> dict[str, Any]:
    """Phase 5.17A record: preserve 5.16A-1 content and add B19-B25."""
    commercial = _commercial_terms_5_16()
    commercial["commercial_record_version"] = "5.17A-1"
    commercial["previous_commercial_record_version"] = "5.16A-1"
    commercial["previous_commercial_record_file"] = (
        "archive/commercial-terms-v5.16A-1.json"
    )
    commercial["owner_decision_record"] = "docs/fin-509/phase5.17a-owner-decisions.json"
    commercial["owner_decision_history"] = {
        "phase_5.13a": "docs/fin-509/phase5.13a-owner-decisions.json",
        "phase_5.15a": "docs/fin-509/phase5.15a-owner-decisions.json",
        "phase_5.16a": "docs/fin-509/phase5.16a-owner-decisions.json",
        "phase_5.17a": "docs/fin-509/phase5.17a-owner-decisions.json",
        "prior_decisions_preserved": [
            "B7", "B8", "B9", "B10", "B11", "B12", "B13", "B14", "B15", "B16", "B17", "B18"
        ],
        "new_decisions": ["B19", "B20", "B21", "B22", "B23", "B24", "B25"],
    }
    commercial["payments"][-1]["trigger"] = B19_P6_FINAL_ACCEPTANCE_STATEMENT
    commercial["payment_terms"] = (
        "Each payment is invoiced after its objective trigger is satisfied. Payment remains due "
        "within 30 calendar days following receipt of a valid invoice. Amounts are fixed and "
        "exclusive of any synthetic tax placeholder."
    )
    commercial["payment_trigger_rule"] = (
        "Only the six triggers above release payment. P1 is earned only under Clause 4.2(a) and "
        "is not a milestone payment. P2, P3, P4 and P5 reference only M1, M2, M3 and M4 "
        "respectively, with deemed acceptance under Clause 5 available for each. P6 is released "
        "only on Final Acceptance and complete acceptance-pack handover under Clause 5: "
        + B19_P6_FINAL_ACCEPTANCE_STATEMENT
        + " No other trigger releases payment, and M5 or any later milestone is not part of the "
        "approved Blueprint."
    )
    commercial["acceptance_process"] = (
        commercial["acceptance_process"].rstrip()
        + " "
        + B19_P6_FINAL_ACCEPTANCE_STATEMENT
        + " "
        + B23_REPEATED_REJECTION_RULE
        + " "
        + B24_ACCEPTANCE_PACK_STATEMENT
        + " Each review, correction, re-review and escalation deadline is 17:00 Europe/Berlin on "
        "the last Business Day, and the event day is excluded from the Business-Day count."
    )
    commercial["final_acceptance_definition"] = (
        commercial["final_acceptance_definition"].rstrip()
        + " "
        + B19_P6_FINAL_ACCEPTANCE_STATEMENT
        + " "
        + B23_REPEATED_REJECTION_RULE
        + " "
        + B24_ACCEPTANCE_PACK_STATEMENT
        + " Final Acceptance remains the sole trigger for Hypercare, Warranty and P6."
    )
    commercial["owner_decisions"] = {
        "record_version": "5.17A-1",
        "record_file": "docs/fin-509/phase5.17a-owner-decisions.json",
        "decision_ids": [
            "B13", "B14", "B15", "B16", "B17", "B18",
            "B19", "B20", "B21", "B22", "B23", "B24", "B25",
        ],
        "synthetic": True,
        "is_real_approval": False,
        "is_real_legal_opinion": False,
        "clarification_links": {
            "B13": "clar-3de6027021e7a282",
            "B14": "clar-11d9a3a2664814fe",
            "B19": "clar-c0c9f3c13af1f6dc",
            "B20": "clar-92b960e9c5231cf6",
            "B21": "clar-6a1572c91b7aaf34",
            "B22": "clar-3d31703c9521380e",
        },
        "secondary_clarification_links": {
            "B19": "clar-63f6172e067c6d6c",
        },
        "prior_clarification_links": {
            "B10": "clar-27044a5c96ee520f",
            "B11": "clar-973239f3b694b20c",
        },
        "prior_decision_ids_preserved": [
            "B7", "B8", "B9", "B10", "B11", "B12", "B13", "B14", "B15", "B16", "B17", "B18"
        ],
    }
    commercial["final_acceptance_invoicing"] = {
        "statement": B19_P6_FINAL_ACCEPTANCE_STATEMENT,
        "eligible_immediately_on_final_acceptance": True,
        "express_certificate_before_deadline": True,
        "deemed_acceptance_on_expiry": True,
        "prerequisites": ["M4 acceptance", "complete Final Acceptance Pack delivery"],
        "payment_due_calendar_days_after_valid_invoice": 30,
        "sole_event": "Final Acceptance",
    }
    commercial["invoice_cap"] = {
        "basis": "aggregate net invoiced after valid Credit Notes",
        "net_invoiced_formula": B20_NET_INVOICED_FORMULA,
        "maximum_net_invoiced_usd": B20_MAXIMUM_NET_INVOICED_USD,
        "additional_invoice_formula": B20_ADDITIONAL_INVOICE_FORMULA,
        "earned_amount_max_usd": 480000.0,
        "additional_invoice_cannot_breach_net_cap": True,
        "valid_credit_note_documented": True,
        "valid_credit_note_linked_to_corrected_accruals": True,
        "no_double_counting_of_credits_or_refunds": True,
        "credit_note_rule": B20_CREDIT_NOTE_RULE,
    }
    commercial["business_day"] = {
        "definition": B21_BUSINESS_DAY_DEFINITION,
        "timezone": "Europe/Berlin",
        "holiday_calendar": "Berlin statutory public holidays",
        "holiday_source": (
            "Berlin statutory public-holiday calendar (Gesetz über die Sonn- und Feiertage, "
            "Berlin), cross-checked for 2026 and 2027"
        ),
        "holidays_2026": list(BERLIN_PUBLIC_HOLIDAY_TABLE[2026]),
        "holidays_2027": list(BERLIN_PUBLIC_HOLIDAY_TABLE[2027]),
        "event_day_excluded": True,
        "count_starts_next_business_day": True,
        "document_deadline_local_time": "17:00",
        "severity_1_restoration": "corresponding local time on the next Business Day",
        "severity_1_response_continuous": True,
        "severity_1_response_hours": 4,
        "calendar_day_periods_unchanged": True,
    }
    commercial["revision_traceability"] = {
        "user_facing_numbering": "1-based",
        "internal_index": "0-based for backward compatibility",
        "current_revision_index": 6,
        "current_revision_number": 7,
        "current_revision_label": "Revision 7",
        "decision_application_history": [
            {
                "decision_group": "B7 to B9",
                "first_applied_revision": "Revision 3",
                "persists_through": "Revision 7 and every later revision",
            },
            {
                "decision_group": "B10 to B12",
                "first_applied_revision": "Revision 4",
                "persists_through": "Revision 7 and every later revision",
            },
            {
                "decision_group": "B13 to B18",
                "first_applied_revision": "Revision 6",
                "persists_through": "Revision 7 and every later revision",
            },
            {
                "decision_group": "B19 to B25",
                "first_applied_revision": "Revision 7",
                "persists_through": "Revision 7 and every later revision",
            },
        ],
        "no_retroactive_change_to_history": True,
    }
    commercial["repeated_rejection"] = {
        "grounds": list(B23_REPEATED_REJECTION_GROUNDS),
        "must_describe_violation": True,
        "must_cite_applicable_criterion": True,
        "no_new_requirements_outside_scope": True,
        "applies_to": [
            "individual stories",
            "milestone acceptance",
            "Final Acceptance",
        ],
        "periods_unchanged": True,
    }
    commercial["acceptance_pack_statement"] = {
        "statement": B24_ACCEPTANCE_PACK_STATEMENT,
        "confirmed_by_current_run_state": True,
        "real_customer_approval": False,
        "legal_approval": False,
        "external_provisioning": False,
        "jira_notion_write": False,
        "dynamic_at_generation": True,
    }
    commercial["gdpr_evidence"] = {
        "statement": B25_GDPR_EVIDENCE_STATEMENT,
        "claims_compliance_or_certification": False,
        "demonstrated_controls": [
            "data minimisation",
            "synthetic processing records",
            "retention-period simulation",
            "deletion-event logging",
        ],
        "dpo_fixture_preserved": True,
        "dpia_fixture_preserved": True,
        "synthetic_limits_preserved": True,
    }
    commercial["pro_rata"]["cap"] = (
        "The maximum aggregate earned amount and Maximum Net Invoiced are USD 480,000. "
        + B20_NET_INVOICED_FORMULA
        + "; "
        + B20_ADDITIONAL_INVOICE_FORMULA
        + "."
    )
    commercial["service_levels"]["severity_1"].update(
        {
            "response_continuous": True,
            "restoration_deadline": (
                "corresponding local time on the next Business Day (Europe/Berlin)"
            ),
        }
    )
    commercial["termination_reconciliation"]["reconciliation"].update(
        {
            "net_invoiced_formula": B20_NET_INVOICED_FORMULA,
            "maximum_net_invoiced_usd": B20_MAXIMUM_NET_INVOICED_USD,
            "additional_invoice_formula": B20_ADDITIONAL_INVOICE_FORMULA,
            "credit_note_rule": B20_CREDIT_NOTE_RULE,
            "additional_invoice_cannot_breach_net_cap": True,
        }
    )
    commercial["variation_record"]["decision_ids"] = [
        "B7", "B8", "B9", "B10", "B11", "B12", "B13", "B14", "B15", "B16", "B17", "B18",
        "B19", "B20", "B21", "B22", "B23", "B24", "B25",
    ]
    commercial["variation_record"]["previous_decision_ids"] = [
        "B7", "B8", "B9", "B10", "B11", "B12", "B13", "B14", "B15", "B16", "B17", "B18"
    ]
    commercial["variation_record"]["additional_decision_record"] = (
        "docs/fin-509/phase5.17a-owner-decisions.json"
    )
    commercial["variation_record"]["note"] = (
        "Synthetic Clause 7 variation record for the offline demonstration; B10-B12 are recorded "
        "in the Phase 5.15A owner-decision record, B13-B18 in the Phase 5.16A record and "
        "B19-B25 in the Phase 5.17A record. No real signature, approval or legal opinion is "
        "represented."
    )
    commercial["commercial_change_control"] = (
        commercial["commercial_change_control"].replace(
            "Phase 5.15A owner decisions B10 to B12 and Phase 5.16A owner decisions B13 to B18 "
            "are recorded in their owner-decision records and applied in this fixture; they are "
            "synthetic and contain no real approval.",
            "Phase 5.15A owner decisions B10 to B12, Phase 5.16A owner decisions B13 to B18 and "
            "Phase 5.17A owner decisions B19 to B25 are recorded in their owner-decision records "
            "and first applied in the corresponding revisions; they are synthetic and contain no "
            "real approval.",
        )
    )
    return commercial


def _commercial_terms() -> dict[str, Any]:
    """Phase 5.18 record: preserve 5.17A-1 content and add CF-01/CF-02."""
    commercial = _commercial_terms_5_17()
    commercial["commercial_record_version"] = "5.18A-1"
    commercial["previous_commercial_record_version"] = "5.17A-1"
    commercial["previous_commercial_record_file"] = (
        "archive/commercial-terms-v5.17A-1.json"
    )
    commercial["owner_decision_record"] = "docs/fin-509/phase5.18-owner-decisions.json"
    history = commercial.get("owner_decision_history") or {}
    history["phase_5.18"] = "docs/fin-509/phase5.18-owner-decisions.json"
    history["prior_decisions_preserved"] = [
        "B7", "B8", "B9", "B10", "B11", "B12", "B13", "B14", "B15", "B16", "B17", "B18",
        "B19", "B20", "B21", "B22", "B23", "B24", "B25",
    ]
    history["new_decisions"] = list(CF_OWNER_DECISION_IDS)
    commercial["owner_decision_history"] = history
    owner = commercial["owner_decisions"]
    owner["record_version"] = "5.18A-1"
    owner["record_file"] = "docs/fin-509/phase5.18-owner-decisions.json"
    owner["decision_ids"] = list(owner.get("decision_ids") or []) + list(CF_OWNER_DECISION_IDS)
    owner["prior_decision_ids_preserved"] = [
        "B7", "B8", "B9", "B10", "B11", "B12", "B13", "B14", "B15", "B16", "B17", "B18",
        "B19", "B20", "B21", "B22", "B23", "B24", "B25",
    ]
    owner["cf_decision_ids"] = list(CF_OWNER_DECISION_IDS)
    commercial["acceptance_process"] = (
        commercial["acceptance_process"].rstrip()
        + " "
        + CF02_EXTERNAL_CALL_POLICY_STATEMENT
    )
    commercial["final_acceptance_definition"] = (
        commercial["final_acceptance_definition"].rstrip()
        + " "
        + CF02_EXTERNAL_CALL_POLICY_STATEMENT
    )
    traceability = commercial["revision_traceability"]
    traceability["current_revision_index"] = 7
    traceability["current_revision_number"] = 8
    traceability["current_revision_label"] = "Revision 8"
    for item in traceability.get("decision_application_history") or []:
        item["persists_through"] = "Revision 8 and every later revision"
    traceability["decision_application_history"].append(
        {
            "decision_group": "CF-01 and CF-02",
            "first_applied_revision": "Revision 8",
            "persists_through": "Revision 8 and every later revision",
        }
    )
    commercial["repeated_rejection"]["four_grounds_only"] = True
    commercial["external_calls_policy"] = {
        "statement": CF02_EXTERNAL_CALL_POLICY_STATEMENT,
        "prohibits_external_calls": True,
        "includes_read_only_calls": True,
        "zero_external_calls": True,
        "zero_external_writes": True,
        "external_access_permitted": False,
        "local_synthetic_data_only": True,
        "integration_simulation_only": True,
        "applies_to": [
            "SOWB-9",
            "integration validation",
            "acceptance-pack validation",
            "dry-run plan",
        ],
    }
    variation = commercial["variation_record"]
    variation["decision_ids"] = list(variation.get("decision_ids") or []) + list(
        CF_OWNER_DECISION_IDS
    )
    variation["previous_decision_ids"] = [
        "B7", "B8", "B9", "B10", "B11", "B12", "B13", "B14", "B15", "B16", "B17", "B18",
        "B19", "B20", "B21", "B22", "B23", "B24", "B25",
    ]
    variation["additional_decision_record"] = (
        "docs/fin-509/phase5.18-owner-decisions.json"
    )
    variation["note"] = (
        "Synthetic Clause 7 variation record for the offline demonstration; B10-B12 are recorded "
        "in the Phase 5.15A owner-decision record, B13-B18 in the Phase 5.16A record, B19-B25 in "
        "the Phase 5.17A record, and CF-01/CF-02 in the Phase 5.18 record. No real signature, "
        "approval or legal opinion is represented."
    )
    commercial["commercial_change_control"] = commercial["commercial_change_control"].replace(
        "Phase 5.15A owner decisions B10 to B12, Phase 5.16A owner decisions B13 to B18 and "
        "Phase 5.17A owner decisions B19 to B25 are recorded in their owner-decision records "
        "and first applied in the corresponding revisions; they are synthetic and contain no "
        "real approval.",
        "Phase 5.15A owner decisions B10 to B12, Phase 5.16A owner decisions B13 to B18, "
        "Phase 5.17A owner decisions B19 to B25 and Phase 5.18 owner decisions CF-01 and "
        "CF-02 are recorded in their owner-decision records and first applied in the "
        "corresponding revisions; they are synthetic and contain no real approval.",
    )
    return commercial


# --------------------------------------------------------------------------------------
# Synthetic evidence sources and confirmations
# --------------------------------------------------------------------------------------


def _source_specs() -> list[dict[str, Any]]:
    """Every synthetic evidence source, including the Phase 5.12B support sources.

    The first five sources carry the required synthetic confirmations. The remaining sources
    are evidence-only support for warranty, SLA/hypercare, acceptance, commercial, payment,
    IP, termination, confidentiality and delivery-governance statements. No source is a real
    legal opinion, a real approval, or evidence of a real consultation.
    """
    return [
        {
            "id": "SYN-DPO-01",
            "role": "dpo",
            "role_label": "DPO",
            "title": "Synthetic DPO Consultation Record",
            "confirmation_id": "CONF-B-DPO",
            "chunks": {
                "SYN-DPO-01-C1": (
                    "The synthetic fact pattern requires the DPO to be consulted before the "
                    "synthetic go-live and a DPIA to be completed for the synthetic processing. "
                    "The DPO input is recorded only as synthetic confirmation CONF-B-DPO and is "
                    "not real legal advice."
                ),
                "SYN-DPO-01-C2": (
                    "The synthetic processing uses only synthetic records, applies data "
                    "minimisation, maintains processing records, and enforces a test retention "
                    "window. Synthetic test data is deleted 90 calendar days after Final "
                    "Acceptance or 30 calendar days after early termination, whichever applicable "
                    "period occurs earlier. Archiving is permitted only as an intermediate "
                    "operation before the mandatory deletion; archiving does not replace deletion, "
                    "deletion is mandatory and each deletion is logged in the audit trail. Before "
                    "M4 acceptance, an isolated time simulation in an isolated test context may "
                    "verify retention-period expiry, mandatory deletion, temporary archiving and "
                    "deletion-event logging in the audit trail. The simulation must not change "
                    "actual retention periods, delete working data or create Final Acceptance. "
                    + B25_GDPR_EVIDENCE_STATEMENT
                ),
            },
        },
        {
            "id": "SYN-COMPLIANCE-01",
            "role": "compliance_lead",
            "role_label": "Compliance Lead",
            "title": "Synthetic Compliance Lead Review Record",
            "confirmation_id": "CONF-B-COMPLIANCE",
            "chunks": {
                "SYN-COMPLIANCE-01-C1": (
                    "The synthetic Compliance Lead checks that every output is labelled TEST ONLY, "
                    "that audit events exist, and that no production data is used. "
                    + CF02_EXTERNAL_CALL_POLICY_STATEMENT
                ),
                "SYN-COMPLIANCE-01-C2": (
                    "The synthetic compliance review uses the evidence manifest, reviews the "
                    "synthetic evidence before final acceptance, and records the test-only "
                    "acceptance position without claiming a real approval. Every substantive "
                    "clause must be supported only by synthetic evidence from the manifest. Every "
                    "confirmation is a synthetic test fixture, not a real legal opinion or "
                    "approval. " + B24_ACCEPTANCE_PACK_STATEMENT
                ),
            },
        },
        {
            "id": "SYN-WORKS-COUNCIL-01",
            "role": "works_council",
            "role_label": "Works Council",
            "title": "Synthetic Works Council Consultation Record",
            "confirmation_id": "CONF-B-WORKS-COUNCIL",
            "chunks": {
                "SYN-WORKS-COUNCIL-01-C1": (
                    "The synthetic fact pattern assumes consultation under the German Works "
                    "Council Constitution Act (BetrVG), section 87(1)(6), before the synthetic "
                    "go-live."
                ),
                "SYN-WORKS-COUNCIL-01-C2": (
                    "The record is fabricated for the offline demonstration. It is not a real "
                    "works council opinion, agreement, or approval."
                ),
            },
        },
        {
            "id": "SYN-LIABILITY-CAP-01",
            "role": "liability_cap_confirmation",
            "role_label": "Liability-cap confirmation",
            "title": "Synthetic Liability-cap Confirmation",
            "confirmation_id": "CONF-B-LIABILITY-CAP",
            "chunks": {
                "SYN-LIABILITY-CAP-01-C1": (
                    "The synthetic general aggregate liability cap is fixed at USD 480,000. The "
                    "aggregate liability cap for data-protection breaches, intellectual-property "
                    "infringement and confidentiality breaches is USD 960,000 as one combined "
                    "aggregate. The caps are not additive: each party's total limited liability "
                    "across all categories does not exceed USD 960,000. The same damage is counted "
                    "once, and the fixed caps are independent of payments made."
                ),
                "SYN-LIABILITY-CAP-01-C2": (
                    "The synthetic exceptions to the liability caps are gross negligence, wilful "
                    "misconduct, death or personal injury, and liability where limitation is "
                    "prohibited by applicable law. Neither party is liable for indirect or "
                    "consequential loss except where mandatory German law prevents that exclusion."
                ),
            },
        },
        {
            "id": "SYN-LEGAL-REVIEW-01",
            "role": "legal_review",
            "role_label": "Legal review",
            "title": "Synthetic Legal Review Record",
            "confirmation_id": "CONF-B-LEGAL-REVIEW",
            "chunks": {
                "SYN-LEGAL-REVIEW-01-C1": (
                    "The synthetic review confirms that the fixture uses German law, Berlin "
                    "jurisdiction, and a clearly marked synthetic-only status. "
                    + B21_BUSINESS_DAY_DEFINITION
                ),
                "SYN-LEGAL-REVIEW-01-C2": (
                    "The synthetic review checks commercial consistency, the pro-rata method, "
                    "the change-control wording, and the fixed liability cap without giving real "
                    "legal advice."
                ),
            },
        },
        {
            "id": "SYN-GOVERNANCE-01",
            "role": "governance",
            "role_label": "Delivery governance",
            "title": "Synthetic Delivery Governance Record",
            "chunks": {
                "SYN-GOVERNANCE-01-C1": (
                    f"The engagement is organised into exactly four milestones, M1 through M4, "
                    f"exactly as defined in the fixed Blueprint SOWB-BLUEPRINT-001 version "
                    f"{BLUEPRINT_VERSION}. There is no M5 or later milestone. Milestones follow "
                    "the sequencing and dependencies in Schedule 1. Delivery weeks 1-3, 4-7, "
                    "8-12 and 13-16 are sequential work weeks, not elapsed calendar dates. M1 "
                    "starts at the project kick-off. Each next dependent milestone starts only "
                    "after completion of the preceding milestone's work and acceptance of the "
                    "preceding milestone, including permitted deemed acceptance. Acceptance, "
                    "correction and re-review periods under the acceptance clause are "
                    "automatically included in the calendar-schedule calculation and extend the "
                    "calendar project duration only beyond the corresponding work period; they "
                    "do not change the fixed work-week durations. Parallel activities are not "
                    "double-counted. Any other schedule change requires a written variation."
                ),
                "SYN-GOVERNANCE-01-C2": (
                    "The Blueprint is the fixed delivery baseline. Any change to the Blueprint "
                    "requires a written change request and an explicit written variation under "
                    "the change-control clause."
                ),
            },
        },
        {
            "id": "SYN-WARRANTY-01",
            "role": "warranty",
            "role_label": "Warranty",
            "title": "Synthetic Warranty Record",
            "chunks": {
                "SYN-WARRANTY-01-C1": (
                    "The Supplier warrants for 90 calendar days from Final Acceptance that the "
                    "delivered synthetic platform conforms to the fixed Blueprint and the "
                    "Statement of Work. The warranty period starts only on Final Acceptance; "
                    "intermediate milestone acceptance does not start the warranty."
                ),
                "SYN-WARRANTY-01-C2": (
                    "The Supplier repairs or re-performs a notified non-conformity at no "
                    "additional charge. The warranty is separate from the limitation of "
                    "liability."
                ),
            },
        },
        {
            "id": "SYN-SLA-HYPERCARE-01",
            "role": "service_levels",
            "role_label": "SLA and hypercare",
            "title": "Synthetic SLA and Hypercare Record",
            "chunks": {
                "SYN-SLA-HYPERCARE-01-C1": (
                    "Hypercare starts on Final Acceptance and lasts 30 calendar days. During "
                    "hypercare the test environment targets 99.0% availability, a 4-hour response "
                    "to every Severity 1 incident and restoration within 1 Business Day, each "
                    "measured from the incident's registration. A Severity 1 incident is total "
                    "system unavailability, critical data loss or corruption, or unavailability of "
                    "a critical function with no acceptable workaround. The responsible Service "
                    "Manager classifies initially; if disputed, the higher criticality applies "
                    "pending agreement. A controlled synthetic simulation used for the SOWB-13 "
                    "demonstration in an isolated test context does not start the actual "
                    "Hypercare or Warranty period. The 4-hour Severity 1 response remains "
                    "continuous. The one-Business-Day restoration deadline ends at the "
                    "corresponding local time on the next Business Day (Europe/Berlin), excluding "
                    "the registration day. " + B21_BUSINESS_DAY_RULE
                ),
                "SYN-SLA-HYPERCARE-01-C2": (
                    "No monetary service credits apply during the synthetic hypercare period "
                    "because no separate monthly run fee is defined. The SLA, incident-response, "
                    "restoration and defect-remediation obligations remain in force."
                ),
            },
        },
        {
            "id": "SYN-ACCEPTANCE-01",
            "role": "acceptance_procedure",
            "role_label": "Acceptance procedure",
            "title": "Synthetic Acceptance Procedure Record",
            "chunks": {
                "SYN-ACCEPTANCE-01-C1": (
                    "The Supplier submits a complete acceptance pack for each milestone. The pack "
                    "contains the deliverables, test results, open risks, synthetic confirmations, "
                    "the TEST ONLY notice, and evidence that the applicable acceptance criteria "
                    "and Definition of Done are met. The Customer has ten (10) Business Days "
                    "after a complete acceptance pack to accept or reject in writing; no response "
                    "in that period is deemed acceptance. Before the SOWB-13 acceptance pack, "
                    "SOWB-10, SOWB-11 and SOWB-12 are individually accepted: the Supplier "
                    "delivers the story results, Given/When/Then acceptance criteria, test "
                    "evidence and confirmation of the applicable Definition of Done elements; the "
                    "Customer has five (5) Business Days to confirm in writing or send a written "
                    "reasoned rejection listing the failed acceptance criteria; after a reasoned "
                    "rejection the Supplier may fix within ten (10) Business Days and resubmit, "
                    "with a new five (5) Business-Day review; if there is no response the story "
                    "is escalated to an authorised Customer representative for two (2) additional "
                    "Business Days; and if no reasoned rejection is sent by the end of that "
                    "period the story is deemed accepted solely for the SOWB-13 prerequisite and "
                    "forming the M4 acceptance pack. Individual story acceptance is not M4 "
                    "acceptance, Final Acceptance or authorisation of P5 or P6, and automatic "
                    "acceptance for sequencing does not create financial confirmation of story "
                    "points. The pro-rata calculation on early termination counts only story "
                    "points accepted by the Customer in writing. SOWB-13 is accepted with M4 and "
                    "needs no separate preliminary acceptance to form the pack; for SOWB-1 to "
                    "SOWB-9 the SOWB-13 prerequisite is confirmed by acceptance of the relevant "
                    "prior milestones. All decisions, rejections, deadlines and escalations are "
                    "recorded in the audit trail with the story ID and a timestamp. "
                    + B24_ACCEPTANCE_PACK_STATEMENT
                    + " "
                    + B23_REPEATED_REJECTION_RULE
                    + " "
                    + B21_BUSINESS_DAY_RULE
                    + " "
                    + CF02_EXTERNAL_CALL_POLICY_STATEMENT
                ),
                "SYN-ACCEPTANCE-01-C2": (
                    "Final Acceptance occurs only after M4 acceptance, including deemed "
                    "acceptance, and delivery of the complete Final Acceptance Pack, when the "
                    "Customer issues the final acceptance certificate or final deemed acceptance "
                    "occurs. The ten-Business-Day Final Acceptance review period shall commence "
                    "on the later of the acceptance of Milestone M4, including deemed "
                    "acceptance, and the delivery of the complete Final Acceptance Pack. A pack "
                    "delivered before M4 acceptance remains valid if current and complete; the "
                    "review period starts after M4 acceptance. Without a reasoned rejection or "
                    "written acceptance in the period, Final deemed acceptance occurs on expiry "
                    "of the review period. Final Acceptance starts the 30-calendar-day hypercare "
                    "period and the 90-calendar-day warranty and releases the final payment. It "
                    "is the sole trigger for those three consequences. Intermediate milestone "
                    "acceptance does not start hypercare or the warranty. Before M4 acceptance, "
                    "the SOWB-13 visibility criterion may be confirmed by a controlled synthetic "
                    "simulation of a future Hypercare start in an isolated test context; the "
                    "simulation must not start actual Hypercare or Warranty, create Final "
                    "Acceptance, trigger P5 or P6, alter production records or call external "
                    "integrations. Final Acceptance remains the sole actual start point. "
                    + B19_P6_FINAL_ACCEPTANCE_STATEMENT
                ),
                "SYN-ACCEPTANCE-01-C3": (
                    "The Customer may reject a pack in writing within ten (10) Business Days, "
                    "identifying the non-conforming items and the reasons. The Supplier may "
                    "remediate and resubmit within ten (10) Business Days; the resubmission "
                    "receives a new ten (10) Business-Day review period, and deemed acceptance "
                    "applies only after that period. The correction and re-review rules also "
                    "apply to a reasoned rejection of the Final Acceptance Pack. "
                    + B23_REPEATED_REJECTION_RULE
                    + " The final payment is invoiced after Final Acceptance and payment remains "
                    "due within 30 calendar days following receipt of a valid invoice."
                ),
            },
        },
        {
            "id": "SYN-COMMERCIAL-01",
            "role": "commercial_terms",
            "role_label": "Commercial terms",
            "title": "Synthetic Commercial Terms Record",
            "chunks": {
                "SYN-COMMERCIAL-01-C1": (
                    "The total fixed fee is USD 480,000 in USD. P1 of USD 48,000 is earned upon "
                    "completion of both the project kick-off and the recording of the initial "
                    "agreed Blueprint version; no separate offline demonstration is required. P1 "
                    "is a standalone mobilisation fee. P2 to P5 follow M1 to M4 acceptance and P6 "
                    "follows Final Acceptance. No other fee applies. Documented non-refundable "
                    "third-party costs at actual cost. They are reimbursable on a termination for "
                    "convenience, without double recovery and within the USD 480,000 maximum "
                    "aggregate earned amount. The invoice cap applies to aggregate Net Invoiced "
                    "after valid Credit Notes: " + B20_NET_INVOICED_FORMULA + "; Maximum Net "
                    "Invoiced = USD 480,000; " + B20_ADDITIONAL_INVOICE_FORMULA + ". "
                    + B20_CREDIT_NOTE_RULE
                ),
                "SYN-COMMERCIAL-01-C2": (
                    "No change to the total value, the six-payment schedule, the percentages, the "
                    "pro-rata rule, the warranty, the liability caps, retention, Severity 1 "
                    "classification or order of precedence is effective without a written change "
                    "request and an explicit written variation. Synthetic owner decisions B7 to B9 "
                    "are recorded as a synthetic written variation under Clause 7 in "
                    "SYN-COMMERCIAL-VARIATION-01; Phase 5.15A owner decisions B10 to B12 are "
                    "recorded in the Phase 5.15A owner-decision record, Phase 5.16A owner "
                    "decisions B13 to B18 in the Phase 5.16A owner-decision record and Phase 5.17A "
                    "owner decisions B19 to B25 in the Phase 5.17A owner-decision record, and all "
                    "are applied in this fixture. " + B22_OWNER_DECISION_HISTORY + " The order of "
                    "precedence is the signature page, "
                    "Schedule 2 "
                    "(Commercial Terms), the substantive SOW clauses, Schedule 1 (Delivery "
                    "Blueprint), then the fixed Blueprint SOWB-BLUEPRINT-001."
                ),
            },
        },
        {
            "id": "SYN-PAYMENTS-01",
            "role": "payment_schedule",
            "role_label": "Payment schedule",
            "title": "Synthetic Payment Schedule Record",
            "chunks": {
                "SYN-PAYMENTS-01-C1": (
                    "The fixed fee is paid in six payments: 10%, 15%, 20%, 20%, 20% and 15%, "
                    "summing to 100% of USD 480,000. P1 of USD 48,000 is earned upon completion of "
                    "both the project kick-off and the recording of the initial agreed Blueprint "
                    "version; no separate offline demonstration is required. P1 is a standalone "
                    "mobilisation fee. P2 to P5 are payable on M1 to M4 acceptance. "
                    + B19_P6_FINAL_ACCEPTANCE_STATEMENT
                ),
                "SYN-PAYMENTS-01-C2": (
                    "Each payment is invoiced after its objective trigger is satisfied. Payment "
                    "remains due within 30 calendar days following receipt of a valid invoice. "
                    "The final payment is released only after Final Acceptance and complete "
                    "acceptance-pack handover. " + B20_NET_INVOICED_FORMULA + "; Maximum Net "
                    "Invoiced = USD 480,000; " + B20_ADDITIONAL_INVOICE_FORMULA + ". Only the "
                    "six defined triggers release payment: P1 is not a milestone payment, P2 to "
                    "P5 reference M1 to M4, and P6 is released on Final Acceptance. There is no "
                    "M5 or later milestone."
                ),
            },
        },
        {
            "id": "SYN-IP-01",
            "role": "intellectual_property",
            "role_label": "Intellectual property",
            "title": "Synthetic Intellectual Property Record",
            "chunks": {
                "SYN-IP-01-C1": (
                    "The Customer receives a perpetual licence to the synthetic deliverables for "
                    "evaluation. Foreground intellectual property in the synthetic deliverables "
                    "is assigned to the Customer on payment of the fees for the relevant "
                    "milestone. The Supplier retains its pre-existing tools and test fixtures."
                ),
                "SYN-IP-01-C2": (
                    "On termination for convenience, licences for accepted milestones survive. "
                    "The intellectual-property terms do not change the pro-rata fee rule in the "
                    "termination clause."
                ),
            },
        },
        {
            "id": "SYN-TERMINATION-01",
            "role": "termination",
            "role_label": "Termination",
            "title": "Synthetic Termination Record",
            "chunks": {
                "SYN-TERMINATION-01-C1": (
                    "Either party may terminate for material breach after a 30-day cure period. "
                    "The Customer may terminate for convenience on 30 days' written notice."
                ),
                "SYN-TERMINATION-01-C2": (
                    "On termination for convenience, the earned total includes P1 of USD 48,000 "
                    "only after kick-off and initial Blueprint recording, the value of fully "
                    "accepted milestones, the pro-rata value of the unfinished milestone using "
                    "story points accepted in writing by the Customer over total story points "
                    "(deemed acceptance for sequencing does not count), P6 only after Final "
                    "Acceptance and acceptance-pack transfer, and Documented non-refundable "
                    "third-party costs at actual cost. There is no double recovery. The maximum "
                    "aggregate earned is USD 480,000. The invoice cap applies to aggregate Net "
                    "Invoiced after valid Credit Notes: " + B20_NET_INVOICED_FORMULA + "; Maximum "
                    "Net Invoiced = USD 480,000; " + B20_ADDITIONAL_INVOICE_FORMULA + ". A final "
                    "reconciliation tracks earned, invoiced, credited, paid and "
                    "refunded separately; a positive balance is additionally invoiced, a zero "
                    "balance is not invoiced, and a negative balance produces a Credit Note. The "
                    "Supplier shall prepare and deliver the final reconciliation statement to the "
                    "Customer within ten (10) Business Days following the effective date of "
                    "termination for convenience. Any actual overpayment shall be refunded within "
                    "thirty (30) calendar days following the earlier of the delivery of the final "
                    "reconciliation statement or the expiry of that ten-Business-Day period. A "
                    "late reconciliation does not extend the refund deadline. There is no "
                    "carry-forward. The final reconciliation deadline is 17:00 Europe/Berlin on "
                    "the last Business Day. " + B20_CREDIT_NOTE_RULE
                ),
            },
        },
        {
            "id": "SYN-CONFIDENTIALITY-01",
            "role": "confidentiality",
            "role_label": "Confidentiality",
            "title": "Synthetic Confidentiality Record",
            "chunks": {
                "SYN-CONFIDENTIALITY-01-C1": (
                    "Each party treats the other's non-public information as confidential for "
                    "five years after termination."
                ),
                "SYN-CONFIDENTIALITY-01-C2": (
                    "The confidentiality obligation does not apply to synthetic test fixtures, "
                    "public information, or information required to be disclosed by law or a "
                    "competent authority."
                ),
            },
        },
        {
            "id": "SYN-COMMERCIAL-VARIATION-01",
            "role": "commercial_variation",
            "role_label": "Commercial variation (synthetic owner decisions B7-B25)",
            "title": "Synthetic Clause 7 Commercial Variation Record — Owner Decisions B7-B25",
            "chunks": {
                "SYN-COMMERCIAL-VARIATION-01-C1": (
                    "B7 liability caps: the fixed general aggregate cap is USD 480,000. The "
                    "increased aggregate cap for data-protection breaches, intellectual-property "
                    "infringement and confidentiality breaches is USD 960,000 as one combined "
                    "aggregate for those three categories. Each party's total limited liability "
                    "across all categories does not exceed USD 960,000; the caps do not add to USD "
                    "1,440,000, the same damage is counted once, and the fixed amounts are "
                    "independent of payments made. The exceptions are gross negligence, wilful "
                    "misconduct, death or personal injury, and liability where limitation is "
                    "prohibited by applicable law. The total price and six-payment schedule are "
                    "unchanged."
                ),
                "SYN-COMMERCIAL-VARIATION-01-C2": (
                    "B8 termination reconciliation and P1: P1 is a standalone mobilisation fee of "
                    "USD 48,000, fully earned once both the project kick-off has been held and the "
                    "initial version of the agreed Blueprint has been recorded. After both "
                    "conditions, P1 is non-refundable solely due to early termination. The earned "
                    "total includes P1 if earned, fully accepted milestones, the pro-rata value of "
                    "the unfinished milestone, P6 only on Final Acceptance and acceptance-pack "
                    "transfer, and Documented non-refundable third-party costs at actual cost. "
                    "Maximum aggregate earned is USD 480,000 with no double counting. A final "
                    "reconciliation tracks earned, invoiced, credited, paid and refunded separately: "
                    "positive balance means an additional invoice for the difference, zero means no "
                    "invoice, negative means a Credit Note reducing unpaid debt, and overpayments "
                    "actually received above earned are returned within 30 calendar days after "
                    "final reconciliation; there is no carry-forward."
                ),
                "SYN-COMMERCIAL-VARIATION-01-C3": (
                    "B9 remaining points: synthetic test data is deleted 90 calendar days after "
                    "Final Acceptance or 30 calendar days after early termination, whichever "
                    "applicable period occurs earlier; archiving is allowed only as an intermediate "
                    "operation before mandatory deletion and deletion is logged in the audit trail. "
                    "Severity 1 is total system unavailability, critical data loss or corruption, "
                    "or unavailability of a critical function with no acceptable workaround; the "
                    "responsible Service Manager classifies initially, and in dispute the higher "
                    "criticality applies pending agreement. The Severity 1 SLA remains a 4-hour "
                    "response and 1 Business Day restoration from incident registration. The order "
                    "of precedence is Signature Page, Schedule 2, substantive SOW clauses, "
                    "Schedule 1, then the fixed Blueprint. Availability remains 99.0%, hypercare "
                    "30 days, warranty 90 days, no monetary service credits, and one Final "
                    "Acceptance start point."
                ),
                "SYN-COMMERCIAL-VARIATION-01-C4": (
                    "The B7 to B9 commercial decisions are recorded under the Clause 7 procedure as "
                    "a synthetic written variation for the offline demonstration. Phase 5.15A "
                    "owner decisions B10 to B12 are recorded in the Phase 5.15A owner-decision "
                    "record and applied in Revision 5: B10 confirms the P1 kick-off and initial "
                    "Blueprint earning conditions with no separate offline demonstration; B11 sets "
                    "the final-reconciliation and dependent refund deadlines; B12 permits an "
                    "isolated controlled synthetic simulation for the SOWB-13 visibility criterion "
                    "without starting actual Hypercare or Warranty. Phase 5.16A owner decisions "
                    "B13 to B18 are recorded in the Phase 5.16A owner-decision record and applied "
                    "in Revision 6: B13 adds individual acceptance of SOWB-10 to SOWB-12 before "
                    "the SOWB-13 pack; B14 confirms the exact third-party-cost wording with no "
                    "double recovery; B15 synchronises the Blueprint version source; B16 records "
                    "the sequential work-week and calendar-schedule rules; B17 fixes the "
                    "later-of Final Acceptance review start; and B18 permits an isolated time "
                    "simulation for retention-period expiry without changing actual retention, "
                    "deleting working data or creating Final Acceptance. Phase 5.17A owner "
                    "decisions B19 to B25 are recorded in the Phase 5.17A owner-decision record "
                    "and first applied in Revision 7: B19 makes P6 eligible immediately on Final "
                    "Acceptance; B20 applies the USD 480,000 cap to Net Invoiced after valid "
                    "Credit Notes; B21 defines Business Day with the Berlin holiday calendar and "
                    "Europe/Berlin time zone; B22 records revision_index 6, revision_number 7 and "
                    "revision_label 'Revision 7'; B23 limits repeated rejection to four grounds; "
                    "B24 requires the acceptance-pack TEST ONLY statement; and B25 narrows the "
                    "GDPR evidence statement to demonstrable controls. Phase 5.18 owner decisions "
                    "CF-01 and CF-02 are recorded in the Phase 5.18 owner-decision record and "
                    "first applied in Revision 8: " + CF01_OWNER_DECISION_RULE + " "
                    + CF02_EXTERNAL_CALL_POLICY_STATEMENT + " "
                    + B22_OWNER_DECISION_HISTORY + " " + CF_OWNER_DECISION_HISTORY
                    + " The records are fabricated, are not real variations, and contain no real "
                    "signature, no real approval and no real legal opinion."
                ),
            },
        },
    ]


def _source_markdown(spec: dict[str, Any]) -> str:
    lines = [
        SYNTHETIC_MARKER,
        "",
        f"# {spec['title']}",
        "",
        (
            "This is a fabricated offline test fixture. It records no advice from a real "
            "professional, no real approval, and no real organisation. Do not use it as a legal "
            "opinion or as evidence of a real consultation."
        ),
        "",
    ]
    for chunk_id, text in spec["chunks"].items():
        lines.extend([f"## {chunk_id}", "", text, ""])
    lines.extend(
        [
            "## Fixture status",
            "",
            f"{SYNTHETIC_MARKER} — offline demonstration only.",
            "",
        ]
    )
    return "\n".join(lines)


def _evidence_manifest(source_texts: dict[str, str]) -> dict[str, Any]:
    sources = []
    for spec in _source_specs():
        text = source_texts[spec["id"]]
        sources.append(
            {
                "id": spec["id"],
                "role": spec["role"],
                "role_label": spec["role_label"],
                "title": spec["title"],
                "file": f"synthetic-sources/{spec['id']}.md",
                "sha256": sha256_text(text),
                "jurisdiction": "EU / Germany (synthetic)",
                "source_type": "synthetic_test_fixture",
                "synthetic": True,
                "is_real_legal_source": False,
                "is_real_legal_opinion": False,
                "retrieval_date": FIXTURE_DATE,
                "chunk_ids": list(spec["chunks"]),
                "confirmation_id": spec.get("confirmation_id", ""),
                "evidence_only": "confirmation_id" not in spec,
            }
        )
    return {
        "scenario_id": SCENARIO_ID,
        "synthetic": True,
        "label": ("SYNTHETIC TEST FIXTURE — EVIDENCE SOURCES — NOT REAL LEGAL SOURCES OR OPINIONS"),
        "synthetic_marker": SYNTHETIC_MARKER,
        "synthetic_disclaimer": (
            "Every source below is fabricated for the offline demonstration. None is a real "
            "legal source, legal opinion, or compliance approval."
        ),
        "required_roles": list(REQUIRED_CONFIRMATION_ROLES),
        "support_roles": list(EVIDENCE_SUPPORT_ROLES),
        "sources": sources,
    }


def _confirmations(manifest: dict[str, Any]) -> dict[str, Any]:
    statements = {
        "dpo": ("Synthetic DPO input for the synthetic processing only; not real advice."),
        "compliance_lead": ("Synthetic Compliance Lead confirmation for the offline demo only."),
        "works_council": (
            "Synthetic Works Council consultation fixture; not a real consultation or approval."
        ),
        "liability_cap_confirmation": (
            "Synthetic liability-cap confirmation; not a real legal opinion or approval."
        ),
        "legal_review": (
            "Synthetic legal-review confirmation; not a real legal opinion or approval."
        ),
    }
    confirming_parties = {
        "dpo": "SYNTHETIC TEST FIXTURE — DPO TEST PERSONA (NOT A REAL DPO)",
        "compliance_lead": "SYNTHETIC TEST FIXTURE — COMPLIANCE LEAD TEST PERSONA (NOT A REAL PERSON)",
        "works_council": "SYNTHETIC TEST FIXTURE — WORKS COUNCIL TEST PERSONA (NOT A REAL BODY)",
        "liability_cap_confirmation": (
            "SYNTHETIC TEST FIXTURE — LIABILITY-CAP TEST PERSONA (NOT A REAL REVIEWER)"
        ),
        "legal_review": "SYNTHETIC TEST FIXTURE — LEGAL-REVIEW TEST PERSONA (NOT A REAL LAWYER)",
    }
    confirmations = []
    for source in manifest["sources"]:
        role = source["role"]
        if role not in statements:
            # Evidence-only support sources do not carry a confirmation.
            continue
        confirmations.append(
            {
                "id": source["confirmation_id"],
                "role": role,
                "role_label": source["role_label"],
                "confirming_party": confirming_parties[role],
                "status": SYNTHETIC_MARKER,
                "statement": statements[role],
                "scope": (
                    "Synthetic Scenario B offline fixture only; no real processing, contract, "
                    "works council matter, liability review, or legal engagement."
                ),
                "confirmation_date": FIXTURE_DATE,
                "source_evidence_ids": [source["id"]],
                "evidence_chunk_ids": list(source["chunk_ids"]),
                "label": SYNTHETIC_MARKER,
                "synthetic": True,
                "fixture_only": True,
                "is_real_legal_opinion": False,
                "is_real_approval": False,
                "usable_as_real_confirmation": False,
            }
        )
    return {
        "scenario_id": SCENARIO_ID,
        "synthetic": True,
        "label": ("SYNTHETIC TEST FIXTURE — CONFIRMATIONS — NOT REAL LEGAL OPINIONS OR APPROVALS"),
        "synthetic_marker": SYNTHETIC_MARKER,
        "synthetic_disclaimer": (
            "These confirmations are test fixtures only. They must never be presented as real "
            "legal opinions, real DPO input, real compliance approvals, a real Works Council "
            "position, a real liability-cap confirmation, or a real legal review."
        ),
        "required_roles": list(REQUIRED_CONFIRMATION_ROLES),
        "confirmations": confirmations,
    }


# --------------------------------------------------------------------------------------
# SOW revisions and schedules
# --------------------------------------------------------------------------------------


def _schedule_1(blueprint_payload: dict[str, Any]) -> dict[str, Any]:
    """A PDF-renderable Schedule 1 that still carries every Blueprint story and criterion.

    ``build_schedule_1`` copies the full story objects, including fields the PDF renderer does
    not emit (``as_a`` and dependency metadata).  The PDF consistency check requires every
    attached-schedule leaf value to be visible, so Scenario B uses this presentation-normalised
    projection: the story key is in the title, the user-story statement becomes an acceptance
    entry, and every original Given/When/Then criterion is retained verbatim.  The fixture tests
    compare it back to the Blueprint so no story, point, or criterion is lost.
    """
    milestones = []
    for milestone in blueprint_payload["milestones"]:
        epics = []
        for epic in milestone["epics"]:
            stories = []
            for story in epic["stories"]:
                statement = (
                    f"As a {story['as_a']}, I want {story['i_want']}, so that {story['so_that']}."
                )
                criteria = [statement]
                for criterion in story["acceptance_criteria"]:
                    criteria.append(
                        f"GIVEN {criterion['given']} WHEN {criterion['when']} "
                        f"THEN {criterion['then']}."
                    )
                stories.append(
                    {
                        "title": f"{story['key']} - {story['title']}",
                        "points": story["story_points"],
                        "acceptance_criteria": criteria,
                    }
                )
            epics.append(
                {
                    "key": epic["key"],
                    "name": epic["name"],
                    "objective": epic["objective"],
                    "stories": stories,
                }
            )
        milestones.append(
            {
                "id": milestone["name"].split(" ", 1)[0],
                "name": milestone["name"],
                "objective": milestone["objective"],
                "duration_weeks": milestone["duration_weeks"],
                "epics": epics,
            }
        )
    return {
        "schedule": "1",
        "title": "Delivery Blueprint",
        "source": "approved_delivery_blueprint",
        "milestones": milestones,
        "non_functional_requirements": copy.deepcopy(
            blueprint_payload["non_functional_requirements"]
        ),
        "definition_of_done": copy.deepcopy(blueprint_payload["definition_of_done"]),
        "estimated_total_points": blueprint_payload["estimated_total_points"],
        "estimated_duration_weeks": blueprint_payload["estimated_duration_weeks"],
    }


def _schedule_2(commercial: dict[str, Any]) -> dict[str, Any]:
    pro_rata = commercial["pro_rata"]
    return {
        "schedule": "2",
        "title": "Commercial Terms",
        "currency": commercial["currency"],
        "total_value_usd": commercial["total_value_usd"],
        "payment_count": commercial["payment_count"],
        "payment_percentage_total": sum(
            payment["percentage"] for payment in commercial["payments"]
        ),
        "payment_terms": commercial["payment_terms"],
        "pro_rata_rule": (
            f"{pro_rata['termination_for_convenience']} "
            f"{pro_rata['partial_milestone_basis']} "
            f"{pro_rata['third_party_costs']} "
            f"{pro_rata['already_earned']} "
            f"{pro_rata['cap']}"
        ),
        "liability_cap_usd": commercial["liability"]["general_cap_usd"],
        "liability_cap_basis": commercial["liability"]["cap_basis"],
        "liability_increased_aggregate_cap_usd": commercial["liability"][
            "increased_aggregate_cap_usd"
        ],
        "liability_increased_aggregate_categories": copy.deepcopy(
            commercial["liability"]["increased_aggregate_categories"]
        ),
        "liability_total_limited_liability_cap_usd": commercial["liability"][
            "total_limited_liability_cap_usd"
        ],
        "liability_caps_are_additive": commercial["liability"]["caps_additive"],
        "liability_same_damage_counted_once": commercial["liability"][
            "same_damage_counted_once"
        ],
        "liability_caps_fixed_independent_of_payments": commercial["liability"][
            "caps_fixed_independent_of_payments"
        ],
        "liability_exception_heads": copy.deepcopy(commercial["liability"]["excluded_heads"]),
        "p1_mobilisation_fee_usd": commercial["termination_reconciliation"]["p1"]["amount_usd"],
        "p1_earning_conditions": copy.deepcopy(
            commercial["termination_reconciliation"]["p1"]["earning_conditions"]
        ),
        **(
            {
                "p1_earning_statement": commercial["termination_reconciliation"]["p1"][
                    "earning_statement"
                ],
                "payment_schedule": [
                    {
                        "id": payment["id"],
                        "name": payment["name"],
                        "percentage": payment["percentage"],
                        "amount_usd": payment["amount_usd"],
                        "trigger": payment["trigger"],
                    }
                    for payment in commercial.get("payments") or []
                ],
                "payment_trigger_rule": commercial["payment_trigger_rule"],
                "final_reconciliation_deadline_business_days": commercial[
                    "termination_reconciliation"
                ]["reconciliation"]["final_reconciliation_deadline_business_days"],
                "final_reconciliation_deadline_basis": commercial[
                    "termination_reconciliation"
                ]["reconciliation"]["final_reconciliation_deadline_basis"],
                "final_reconciliation_statement": commercial[
                    "termination_reconciliation"
                ]["reconciliation"]["final_reconciliation_statement"],
                "overpayment_refund_basis": commercial["termination_reconciliation"][
                    "reconciliation"
                ]["overpayment_refund_basis"],
                "late_reconciliation_does_not_extend_refund_deadline": commercial[
                    "termination_reconciliation"
                ]["reconciliation"][
                    "late_reconciliation_does_not_extend_refund_deadline"
                ],
                "hypercare_acceptance_demonstration": copy.deepcopy(
                    commercial.get("hypercare_acceptance_demonstration") or {}
                ),
                "owner_decision_record_version": (
                    commercial.get("owner_decision_record_version")
                    or (commercial.get("owner_decisions") or {}).get("record_version")
                ),
                "variation_decision_ids": copy.deepcopy(
                    (commercial.get("variation_record") or {}).get("decision_ids") or []
                ),
            }
            if commercial.get("commercial_record_version")
            in {"5.15A-1", "5.16A-1", "5.17A-1", "5.18A-1", "5.20A-1", "5.20A1-1"}
            else {}
        ),
        **(
            {
                "current_owner_decision_record_version": str(
                    commercial.get("owner_decision_record_version") or "5.20A-1"
                ),
                "historical_owner_decision_record_version": str(
                    commercial.get("previous_owner_decision_record_version") or "5.18A-1"
                ),
                "owner_decision_record_version_history": [
                    {
                        "record_version": str(
                            commercial.get("previous_owner_decision_record_version")
                            or "5.18A-1"
                        ),
                        "role": "historical",
                        "status": "preserved_for_traceability",
                    },
                    {
                        "record_version": str(
                            commercial.get("owner_decision_record_version") or "5.20A-1"
                        ),
                        "role": "current",
                        "status": "visible_current_record",
                    },
                ],
            }
            if commercial.get("commercial_record_version") == "5.20A1-1"
            else {}
        ),
        **(
            {
                "individual_story_acceptance": copy.deepcopy(
                    commercial.get("individual_story_acceptance") or {}
                ),
                "third_party_costs": copy.deepcopy(
                    commercial.get("third_party_costs") or {}
                ),
                "delivery_schedule": copy.deepcopy(
                    commercial.get("delivery_schedule") or {}
                ),
                "final_acceptance_review": copy.deepcopy(
                    commercial.get("final_acceptance_review") or {}
                ),
                "retention": copy.deepcopy(commercial.get("retention") or {}),
            }
            if commercial.get("commercial_record_version")
            in {"5.16A-1", "5.17A-1", "5.18A-1", "5.20A-1", "5.20A1-1"}
            else {}
        ),
        **(
            {
                "final_acceptance_invoicing": copy.deepcopy(
                    commercial.get("final_acceptance_invoicing") or {}
                ),
                "invoice_cap": copy.deepcopy(commercial.get("invoice_cap") or {}),
                "business_day": copy.deepcopy(commercial.get("business_day") or {}),
                "revision_traceability": copy.deepcopy(
                    commercial.get("revision_traceability") or {}
                ),
                "repeated_rejection": copy.deepcopy(
                    commercial.get("repeated_rejection") or {}
                ),
                "acceptance_pack_statement": copy.deepcopy(
                    commercial.get("acceptance_pack_statement") or {}
                ),
                "gdpr_evidence": copy.deepcopy(commercial.get("gdpr_evidence") or {}),
            }
            if commercial.get("commercial_record_version") in {"5.17A-1", "5.18A-1", "5.20A-1", "5.20A1-1"}
            else {}
        ),
        **(
            {
                "external_calls_policy": copy.deepcopy(
                    commercial.get("external_calls_policy") or {}
                ),
            }
            if commercial.get("commercial_record_version") in {"5.18A-1", "5.20A-1", "5.20A1-1"}
            else {}
        ),
        "maximum_aggregate_earned_usd": commercial["termination_reconciliation"][
            "maximum_aggregate_earned_usd"
        ],
        "termination_reconciliation": copy.deepcopy(
            commercial["termination_reconciliation"]["reconciliation"]
        ),
        "liability_cap_confirmation_status": commercial["liability"]["confirmation_status"],
        "liability_cap_confirmation": (
            f"{commercial['liability']['confirmation_id']} — synthetic test fixture only"
        ),
        "acceptance_process": commercial["acceptance_process"],
        "final_acceptance_definition": commercial["final_acceptance_definition"],
        "hypercare_days": commercial["hypercare_days"],
        "hypercare_start": commercial["hypercare_start"],
        "warranty_days": commercial["warranty_days"],
        "warranty_start": commercial["warranty_start"],
        "warranty_scope": commercial["warranty_scope"],
        "service_credits": commercial["service_credits"],
        "defect_remediation": commercial["defect_remediation"],
        "governing_law": commercial["governing_law"],
        "place_of_jurisdiction": commercial["place_of_jurisdiction"],
        "confirmation_note": (
            "All DPO, Compliance Lead, Works Council, liability-cap, and legal-review "
            "confirmations are synthetic test fixtures and not real opinions or approvals."
        ),
    }


def _sow_clauses() -> list[dict[str, Any]]:
    return [
        {
            "number": "1",
            "heading": "Parties and Synthetic Fixture Notice",
            "body": (
                "This Statement of Work is a SYNTHETIC TEST FIXTURE prepared for an offline "
                "demonstration. The client and supplier names are fictitious. It is not an offer, "
                "not a real agreement, and not legal advice."
            ),
            "citations": ["SYN-LEGAL-REVIEW-01-C1", "SYN-COMPLIANCE-01-C1"],
            "jurisdiction_tags": ["EU"],
            "locked": True,
        },
        {
            "number": "2",
            "heading": "Scope and Deliverables",
            "body": (
                "The Supplier delivers the synthetic customer-operations platform described in "
                "the fixed Blueprint SOWB-BLUEPRINT-001, including case intake, assignment, SLA "
                "tracking, template-versioned document automation, evidence-linked PDF output, "
                "and TEST ONLY Jira and Notion payload planning. The delivery backlog in "
                "Schedule 1 is the fixed baseline. Real customer data, production integrations, "
                "live credential use, any external call (including any read-only external call) "
                "and any external write are out of scope. " + CF02_EXTERNAL_CALL_POLICY_STATEMENT
            ),
            "citations": ["SYN-GOVERNANCE-01-C1", "SYN-COMPLIANCE-01-C1"],
            "jurisdiction_tags": ["EU"],
            "locked": True,
        },
        {
            "number": "3",
            "heading": "Delivery Governance and Milestones",
            "body": (
                "The engagement is organised into five milestones, M1 through M5. M1 to M4 "
                "follow the fixed Blueprint SOWB-BLUEPRINT-001; M5 is an additional closing "
                "workshop that is not in the approved Blueprint."
            ),
            "citations": ["SYN-GOVERNANCE-01-C1"],
            "jurisdiction_tags": ["EU"],
            "locked": False,
        },
        {
            "number": "4",
            "heading": "Fees, Payment Schedule and Currency",
            "body": (
                "4.1 Fixed fee. The total fixed fee is USD 480,000, payable in USD. No other fee "
                "applies, except that documented non-cancellable third-party costs are reimbursed "
                "at cost on a termination for convenience under Clause 15.\n\n"
                "4.2 Payment schedule. The fixed fee is paid in six payments, totalling 100% "
                "(USD 480,000): (a) P1 — 10% (USD 48,000). Trigger: P1 of USD 48,000 is earned "
                "upon completion of both the project kick-off and the recording of the initial "
                "agreed Blueprint version. No separate offline demonstration is required. P1 is "
                "a standalone mobilisation fee and becomes fully earned and non-refundable "
                "solely due to early termination once both conditions are met. (b) P2 — 15% "
                "(USD 72,000). Trigger: the M1 acceptance certificate, or M1 deemed acceptance "
                "under Clause 5. (c) P3 — 20% (USD 96,000). Trigger: the M2 acceptance "
                "certificate, or M2 deemed acceptance under Clause 5. (d) P4 — 20% (USD 96,000). "
                "Trigger: the M3 acceptance certificate, or M3 deemed acceptance under Clause 5. "
                "(e) P5 — 20% (USD 96,000). Trigger: the M4 acceptance certificate, or M4 deemed "
                "acceptance under Clause 5. (f) P6 — 15% (USD 72,000). Trigger: the final "
                "acceptance certificate, or final deemed acceptance under Clause 5, following "
                "complete acceptance-pack handover.\n\n"
                "4.3 Invoicing and payment terms. Each payment is invoiced after its objective "
                "trigger is satisfied and is payable net 30 days from a valid invoice. Amounts "
                "are fixed and exclusive of any synthetic tax placeholder.\n\n"
                "4.4 Permitted triggers. Only the six triggers above release payment. P1 is "
                "earned only under Clause 4.2(a) and is not a milestone payment. P2, P3, P4 and "
                "P5 reference only M1, M2, M3 and M4 respectively, with deemed acceptance under "
                "Clause 5 available for each. P6 is released only on Final Acceptance and "
                "complete acceptance-pack handover under Clause 5. No other trigger releases "
                "payment, and M5 or any later milestone is not part of the approved "
                "Blueprint.\n\n"
                "4.5 Final payment. The final payment is released only after Final Acceptance "
                "and complete acceptance-pack handover. It does not require any separate "
                "warranty-start event. Hypercare service-level results are not a condition of "
                "it.\n\n"
                "4.6 Synthetic status. No real invoice or real payment is issued under this "
                "synthetic fixture."
            ),
            "citations": [
                "SYN-COMMERCIAL-01-C1",
                "SYN-PAYMENTS-01-C1",
                "SYN-PAYMENTS-01-C2",
            ],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
        {
            "number": "5",
            "heading": "Acceptance and Final Acceptance",
            "body": (
                "Each milestone requires a complete acceptance pack containing the deliverables, "
                "test results, open risks, synthetic confirmations, the TEST ONLY notice, and "
                "evidence that the applicable acceptance criteria and Definition of Done are "
                "met. The Customer has ten business days after a complete acceptance pack to "
                "issue a written acceptance certificate or a written reasoned rejection "
                "identifying the non-conforming items. If the Customer does not respond within "
                "that period, the milestone is deemed accepted. The Supplier may remediate a "
                "reasoned rejection and resubmit within ten business days; the resubmission "
                "receives a new ten-business-day review period, and deemed acceptance applies "
                "only after that period. Final Acceptance occurs only after M4 acceptance and "
                "complete final acceptance-pack handover, when the Customer issues the final "
                "acceptance certificate or final deemed acceptance. Final Acceptance starts the "
                "30-calendar-day hypercare period and the 90-calendar-day warranty and releases "
                "the final payment under Schedule 2. Intermediate milestone acceptance does not "
                "start hypercare or the warranty. Final Acceptance is not conditional on the "
                "start of the warranty or on payment. For the avoidance of doubt, a controlled "
                "synthetic simulation of a future Hypercare start within the M4 demonstration, in "
                "an isolated test context, may be used to confirm the SOWB-13 acceptance criteria "
                "before M4 acceptance. The simulation must not start actual Hypercare or "
                "Warranty, create Final Acceptance, trigger P5 or P6, alter production records or "
                "call external integrations. Final Acceptance remains the sole start point for "
                "Hypercare and Warranty."
            ),
            "citations": [
                "SYN-ACCEPTANCE-01-C1",
                "SYN-ACCEPTANCE-01-C2",
                "SYN-ACCEPTANCE-01-C3",
                "SYN-PAYMENTS-01-C2",
                "SYN-WARRANTY-01-C1",
                "SYN-SLA-HYPERCARE-01-C1",
            ],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
        {
            "number": "6",
            "heading": "Service Levels and Hypercare",
            "body": (
                "6.1 Hypercare period. Hypercare starts on Final Acceptance and lasts 30 calendar "
                "days. 6.2 Service levels. During hypercare the test environment targets 99.0% "
                "availability, a 4-hour response to every Severity 1 incident measured from the "
                "incident's registration, and restoration of every Severity 1 incident within 1 "
                "Business Day measured from the incident's registration. 6.3 Severity 1 "
                "definition. A Severity 1 incident is total system unavailability, critical data "
                "loss or corruption, or unavailability of a critical function with no acceptable "
                "workaround. 6.4 Incident classification. The responsible Service Manager "
                "classifies each incident initially. If the classification is disputed, the "
                "higher criticality applies pending agreement between the Parties. 6.5 No service "
                "credits. No monetary service credits apply during the synthetic hypercare "
                "period; no separate monthly run fee is defined. 6.6 Continuing obligations. The "
                "SLA, incident-response, restoration and defect-remediation obligations in this "
                "clause and clause 8 remain in force."
            ),
            "citations": [
                "SYN-SLA-HYPERCARE-01-C1",
                "SYN-SLA-HYPERCARE-01-C2",
                "SYN-WARRANTY-01-C2",
                "SYN-COMMERCIAL-VARIATION-01-C3",
            ],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
        {
            "number": "7",
            "heading": "Change Control",
            "body": (
                "No change to scope, total value, payment schedule, acceptance procedure, "
                "hypercare, warranty, liability caps, retention, Severity 1 classification, order "
                "of precedence, or other protected terms is effective without a written change "
                "request and an explicit written variation. The fixed Blueprint and Schedule 2 "
                "may be changed only through that process. Synthetic owner commercial decisions "
                "B7 to B9 are recorded as a synthetic written variation under this Clause 7 in "
                "SYN-COMMERCIAL-VARIATION-01; Phase 5.15A owner decisions B10 to B12 are recorded "
                "in the Phase 5.15A owner-decision record and applied in this fixture. Those "
                "records are test fixtures and contain no real signature, no real approval and no "
                "real legal opinion."
            ),
            "citations": [
                "SYN-COMMERCIAL-01-C2",
                "SYN-GOVERNANCE-01-C2",
                "SYN-COMMERCIAL-VARIATION-01-C4",
            ],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
        {
            "number": "8",
            "heading": "Warranty",
            "body": (
                "The Supplier warrants for 90 calendar days from Final Acceptance that the "
                "delivered synthetic platform conforms to the fixed Blueprint and this "
                "Statement of Work. The Supplier will repair or re-perform a notified "
                "non-conformity at no additional charge. The warranty period starts only on "
                "Final Acceptance; intermediate milestone acceptance does not start it. This "
                "warranty is separate from the limitation of liability in clause 9."
            ),
            "citations": [
                "SYN-WARRANTY-01-C1",
                "SYN-WARRANTY-01-C2",
            ],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
        {
            "number": "9",
            "heading": "Limitation of Liability",
            "body": (
                "9.1 General cap. Each Party's general aggregate liability under or in connection "
                "with this SOW is capped at the fixed amount of USD 480,000. The amount is fixed "
                "and independent of payments made. 9.2 Increased aggregate cap for data "
                "protection, intellectual property and confidentiality. The aggregate liability "
                "cap for data-protection breaches, intellectual-property infringement and "
                "confidentiality breaches is USD 960,000. This is one combined aggregate for "
                "those three categories. 9.3 Non-additive total. The caps do not add and are not "
                "cumulative. Each Party's total limited liability across all categories under or "
                "in connection with this SOW will not exceed USD 960,000. The general cap of USD "
                "480,000 is a sub-limit within, and not additional to, that USD 960,000 maximum. "
                "The caps do not add to USD 1,440,000. The same damage is counted once and may "
                "not be recovered twice. 9.4 Exceptions. The limitations in this Clause 9 do not "
                "apply to: (a) gross negligence; (b) wilful misconduct; (c) death or personal "
                "injury; and (d) liability to the extent that limitation is prohibited by "
                "applicable law. 9.5 Indirect and consequential loss. Neither Party is liable for "
                "indirect, consequential, special or punitive damages, or for loss of profit, "
                "revenue or goodwill, except where mandatory German law prevents that exclusion. "
                "9.6 Synthetic status. This liability position is recorded only as synthetic "
                "confirmation CONF-B-LIABILITY-CAP and synthetic variation "
                "SYN-COMMERCIAL-VARIATION-01. It is a synthetic test fixture, not a real legal "
                "opinion or approval."
            ),
            "citations": [
                "SYN-LIABILITY-CAP-01-C1",
                "SYN-LIABILITY-CAP-01-C2",
                "SYN-COMPLIANCE-01-C2",
                "SYN-COMMERCIAL-VARIATION-01-C1",
            ],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
        {
            "number": "10",
            "heading": "Data Protection, DPO and Records",
            "body": (
                "10.1 Synthetic records only. Processing under this SOW uses only synthetic "
                "records. No real personal data is used, and no production data is used. 10.2 "
                "Data protection by design. Data protection by design and the GDPR principles are "
                "implemented through data minimisation, a maintained synthetic processing record "
                "and a test retention window. 10.3 Retention and deletion. Synthetic test data is "
                "deleted 90 calendar days after Final Acceptance or 30 calendar days after early "
                "termination, whichever applicable period occurs earlier. Archiving is permitted "
                "only as an intermediate operation before the mandatory deletion and does not "
                "replace or extend deletion. Each deletion, including deletion of archived data, "
                "is logged in the audit trail. 10.4 Processing record review. When the Synthetic "
                "DPO Persona reviews the synthetic processing record, the data inventory must "
                "match the synthetic DPO fixture. 10.5 DPO consultation and DPIA. Before the "
                "synthetic go-live the DPO is consulted and a DPIA is completed. The DPO input is "
                "recorded only as synthetic confirmation CONF-B-DPO and is not real legal advice. "
                "10.6 Immediate stop. If real personal data is detected in any environment, or if "
                "any processing under this SOW would be unlawful, the affected processing stops "
                "immediately and an audit event records the stop. 10.7 No transfers. No transfer "
                "of personal data outside the EU is in scope."
            ),
            "citations": [
                "SYN-DPO-01-C1",
                "SYN-DPO-01-C2",
                "SYN-COMPLIANCE-01-C1",
                "SYN-COMMERCIAL-VARIATION-01-C3",
            ],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
        {
            "number": "11",
            "heading": "Works Council Consultation",
            "body": (
                "The synthetic fact pattern assumes consultation with a works council under the "
                "German Works Council Constitution Act (BetrVG), section 87(1)(6), before the "
                "synthetic go-live. The consultation record is recorded only as synthetic "
                "confirmation CONF-B-WORKS-COUNCIL and must not be presented as a real works "
                "council opinion or approval."
            ),
            "citations": ["SYN-WORKS-COUNCIL-01-C1", "SYN-WORKS-COUNCIL-01-C2"],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
        {
            "number": "12",
            "heading": "Compliance Lead and Evidence",
            "body": (
                "The Compliance Lead reviews the synthetic evidence manifest before final "
                "acceptance. Every substantive clause cites only synthetic evidence chunk ids "
                "from the fixture manifest, and each confirmation is marked 'SYNTHETIC TEST "
                "FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL'."
            ),
            "citations": ["SYN-COMPLIANCE-01-C1", "SYN-COMPLIANCE-01-C2"],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
        {
            "number": "13",
            "heading": "Confidentiality",
            "body": (
                "Each party treats the other's non-public information as confidential for five "
                "years after termination. This obligation does not apply to synthetic test "
                "fixtures, public information, or information required to be disclosed by law "
                "or a competent authority."
            ),
            "citations": ["SYN-CONFIDENTIALITY-01-C1", "SYN-CONFIDENTIALITY-01-C2"],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
        {
            "number": "14",
            "heading": "Intellectual Property",
            "body": (
                "The Customer receives a perpetual licence to the synthetic deliverables for "
                "evaluation. Foreground intellectual property in the synthetic deliverables is "
                "assigned to the Customer on payment of the fees for the relevant milestone. "
                "The Supplier retains its pre-existing tools and test fixtures. On termination "
                "for convenience, licences for accepted milestones remain and fees are pro-rated "
                "only under clause 15."
            ),
            "citations": ["SYN-IP-01-C1", "SYN-IP-01-C2"],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
        {
            "number": "15",
            "heading": "Termination and Pro-Rata",
            "body": (
                "15.1 Termination for material breach. Either Party may terminate this SOW for "
                "material breach by written notice after a 30-day cure period. 15.2 Termination "
                "for convenience. The Customer may terminate for convenience on 30 days' written "
                "notice. 15.3 Earned amounts on termination for convenience. The total earned "
                "amount is the sum, without double counting, of: (a) P1 of USD 48,000 if, before "
                "the termination takes effect, the project kick-off has been held and the initial "
                "version of the agreed Blueprint has been recorded. P1 is a standalone "
                "mobilisation fee and, once both conditions are met, is fully earned and "
                "non-refundable solely due to early termination; no separate offline demonstration "
                "is required; (b) the value of milestones "
                "fully accepted before termination; (c) the pro-rata value of the unfinished "
                "milestone under Clause 15.4; (d) P6 only if Final Acceptance has occurred and "
                "the acceptance-pack transfer conditions were satisfied before termination; and "
                "(e) documented non-refundable third-party costs at actual cost. The maximum "
                "aggregate earned amount is USD 480,000. The total of all invoices may not exceed "
                "USD 480,000. 15.4 Pro-rata calculation. The pro-rata share equals the in-flight "
                "milestone fee multiplied by its accepted story points, divided by that "
                "milestone's total story points: M1 is USD 72,000 with 13 points; M2 is USD "
                "96,000 with 18 points; M3 is USD 96,000 with 21 points; and M4 is USD 96,000 "
                "with 21 points. 15.5 Final reconciliation. The Supplier shall prepare and deliver "
                "the final reconciliation statement to the Customer within ten (10) Business Days "
                "following the effective date of termination for convenience. Any actual "
                "overpayment shall be refunded within thirty (30) calendar days following the "
                "earlier of the delivery of the final reconciliation statement or the expiry of "
                "that ten-Business-Day period. A late delivery of the final reconciliation "
                "statement does not extend this refund period. The final reconciliation statement "
                "tracks earned, invoiced, credited, paid and refunded amounts separately. If "
                "earned exceeds invoiced less credits, the Supplier issues an additional invoice "
                "for the difference. If they are equal, no invoice is issued. If invoiced less "
                "credits exceeds earned, the Supplier issues a Credit Note for the difference; the "
                "Credit Note reduces unpaid debt. No credit or overpayment is carried forward to "
                "any future project. 15.6 Earned milestone values are not reopened, "
                "but the final reconciliation and Credit Note rule apply. Schedule 2 states the "
                "same structured commercial position."
            ),
            "citations": [
                "SYN-TERMINATION-01-C1",
                "SYN-TERMINATION-01-C2",
                "SYN-COMMERCIAL-VARIATION-01-C2",
            ],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
        {
            "number": "16",
            "heading": "Governing Law and Jurisdiction",
            "body": (
                "This Statement of Work is governed by the laws of the Federal Republic of "
                "Germany, excluding the UN Convention on Contracts for the International Sale "
                "of Goods (CISG) and conflict-of-laws rules. The exclusive place of jurisdiction "
                "is Berlin, Germany."
            ),
            "citations": ["SYN-LEGAL-REVIEW-01-C1"],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
        {
            "number": "17",
            "heading": "Order of Precedence and Entire Agreement",
            "body": (
                "17.1 Order of precedence. If the documents conflict, they apply in the following "
                "order: (a) the signature page; (b) Schedule 2 (Commercial Terms); (c) the "
                "substantive clauses of this Statement of Work; (d) Schedule 1 (Delivery "
                "Blueprint); and (e) the fixed Blueprint SOWB-BLUEPRINT-001. 17.2 Entire "
                "agreement. This SOW, Schedule 1, Schedule 2 and the fixed Blueprint "
                "SOWB-BLUEPRINT-001 are the complete set of documents for this synthetic "
                "engagement. 17.3 Variations. Any variation takes effect only under Clause 7. "
                "17.4 Synthetic status. All of these documents are synthetic test fixtures and "
                "create no real legal obligation."
            ),
            "citations": [
                "SYN-COMMERCIAL-01-C2",
                "SYN-COMPLIANCE-01-C1",
                "SYN-LEGAL-REVIEW-01-C1",
                "SYN-COMMERCIAL-VARIATION-01-C3",
            ],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
    ]


def _sow_document(
    *,
    revision: int,
    generated_at: str,
    blueprint_payload: dict[str, Any],
    commercial: dict[str, Any],
    manifest: dict[str, Any],
    blueprint_fixture: dict[str, Any] | None = None,
) -> dict[str, Any]:
    evidence_ids = [chunk_id for source in manifest["sources"] for chunk_id in source["chunk_ids"]]
    clauses = _sow_clauses()
    total = commercial["total_value_usd"]
    payments = [
        {
            "name": payment["name"],
            "trigger": payment["trigger"],
            "percentage": payment["percentage"],
            "amount_usd": payment["amount_usd"],
        }
        for payment in commercial["payments"]
    ]
    acceptance_process = (
        "Acceptance follows clause 5. Each milestone requires a complete acceptance pack. "
        "The Customer has ten business days to accept or give a written reasoned rejection; "
        "the Supplier may remediate and resubmit, and deemed acceptance applies only after the "
        "review period. Final Acceptance occurs only after M4 acceptance and complete final "
        "acceptance-pack handover, and only then start the 30-calendar-day hypercare and the "
        "90-calendar-day warranty and release the final payment. Intermediate milestone "
        "acceptance starts neither period. For the M4 acceptance pack, SOWB-13 is demonstrated "
        "by a controlled synthetic simulation of a future Hypercare start in an isolated test "
        "context. The simulation must not start actual Hypercare or Warranty, create Final "
        "Acceptance, trigger P5 or P6, alter production records or call external integrations. "
        "Final Acceptance remains the sole start point for Hypercare and Warranty."
    )
    change_control = (
        "Changes require a written change request and an explicit written variation and may "
        "not alter the fixed Blueprint, total value, payment schedule, acceptance procedure, "
        "hypercare, warranty, liability caps, retention, Severity 1 classification, order of "
        "precedence, or pro-rata rule without explicit agreement. Synthetic owner decisions B7 "
        "to B9 are recorded as a synthetic written variation under Clause 7; Phase 5.15A owner "
        "decisions B10 to B12 and Phase 5.16A owner decisions B13 to B18 are recorded in their "
        "owner-decision records and applied in this fixture."
    )
    data_protection = (
        "Synthetic records only; DPO consultation and DPIA before synthetic go-live; synthetic "
        "test data deleted 90 calendar days after Final Acceptance or 30 calendar days after "
        "early termination, whichever applicable period occurs earlier; transitional archiving "
        "does not replace deletion and deletions are logged. DPO input is the synthetic fixture "
        "CONF-B-DPO, not real legal advice."
    )
    intellectual_property = (
        "Foreground IP in synthetic deliverables is assigned on milestone payment. The Supplier "
        "retains pre-existing tools. Accepted-milestone licences survive termination.\n\n"
        "Liability for intellectual-property infringement is subject to the combined, "
        "non-additive aggregate liability cap of USD 960,000 applicable to data-protection "
        "breaches, intellectual-property infringement and confidentiality breaches, subject to "
        "the exceptions set out in Clause 9.4. The same damage shall not be recovered more than "
        "once."
    )
    termination = (
        "Terminate for material breach after a 30-day cure, or for convenience on 30 days' "
        "notice. Earned amounts include P1 of USD 48,000 only after kick-off and initial "
        "Blueprint recording (no separate offline demonstration), fully accepted milestones, "
        "the pro-rata share of the in-flight milestone, P6 only on Final Acceptance and "
        "acceptance-pack transfer, and documented non-refundable third-party costs at actual "
        "cost. The Supplier prepares and delivers the final reconciliation statement within ten "
        "(10) Business Days following the effective date of termination for convenience; it "
        "tracks earned, invoiced, credited, paid and refunded separately; positive balances are "
        "invoiced, negative balances produce a Credit Note, and any actual overpayment is "
        "refunded within thirty (30) calendar days following the earlier of delivery of the "
        "final reconciliation statement or expiry of that ten-Business-Day period; no "
        "carry-forward and no extension for late reconciliation. Maximum aggregate earned is "
        "USD 480,000."
    )
    document = {
        "title": "Statement of Work - Synthetic Customer Operations Platform (Scenario B Test Fixture)",
        "client_name": "SYNTHETIC TEST CUSTOMER GmbH — NOT A REAL CUSTOMER",
        "vendor_name": "SYNTHETIC TEST VENDOR — SOWSprint Demo",
        "effective_date": FIXTURE_DATE,
        "blueprint_id": (blueprint_fixture or {}).get("id", BLUEPRINT_ID),
        "blueprint_version": (blueprint_fixture or {}).get("version", BLUEPRINT_VERSION),
        "blueprint_sha256": (blueprint_fixture or {}).get("sha256", ""),
        "jurisdiction": "EU",
        "governing_law": commercial["governing_law"],
        "executive_summary": (
            "Synthetic positive Scenario B: a fixed four-milestone Blueprint, six agreed "
            "payments totalling USD 480,000, German law and Berlin jurisdiction, and clearly "
            "labelled synthetic test confirmations. Not a real contract, legal opinion, or "
            "approval."
        ),
        "clauses": clauses,
        "payment_schedule": payments,
        "total_value_usd": total,
        "compliance_notes": [
            SYNTHETIC_MARKER,
            (
                "All evidence citations refer only to synthetic sources listed in "
                "synthetic-evidence-sources.json."
            ),
            (
                "GDPR and German Works Council items are simulated for the offline demo and are "
                "not legal advice or real approvals."
            ),
            (
                "No real customer data, production credential, external call (including any "
                "read-only call) or external write is used."
            ),
            (
                "All confirmations, including DPO, Compliance Lead, works council, liability cap, "
                "and legal review, are synthetic test fixtures."
            ),
            (
                "The fixed general liability cap is USD 480,000; the combined increased aggregate "
                "cap for data-protection, IP and confidentiality breaches is USD 960,000; total "
                "limited liability across all categories does not exceed USD 960,000 and the caps "
                "do not add to USD 1,440,000."
            ),
            (
                "No monetary service credits apply during hypercare; no separate monthly run fee "
                "is defined."
            ),
            (
                "Hypercare (30 calendar days) and warranty (90 calendar days) start only on "
                "Final Acceptance."
            ),
            (
                "P1 requires only the project kick-off and the recording of the initial agreed "
                "Blueprint version; no separate offline demonstration is required. The Supplier "
                "delivers the final reconciliation within ten (10) Business Days following the "
                "effective date of termination for convenience, and any overpayment is refunded "
                "within thirty (30) calendar days following the earlier of delivery or expiry of "
                "that period. SOWB-13 is demonstrated by an isolated synthetic simulation that "
                "starts neither Hypercare nor Warranty."
            ),
        ],
        "assumptions_and_dependencies": [
            "All customer, supplier, evidence, and confirmation content is a SYNTHETIC TEST FIXTURE and is not real.",
            (
                f"The fixed Blueprint SOWB-BLUEPRINT-001 v"
                f"{(blueprint_fixture or {}).get('version', BLUEPRINT_VERSION)} is the baseline "
                "for this scenario; no real client sign-off is claimed."
            ),
            (
                "Works Council consultation, DPO input, liability-cap confirmation, and legal "
                "review are synthetic fixtures only."
            ),
            (
                "Jira and Notion payloads target a TEST ONLY environment; no live credentials, "
                "no external call (including any read-only external call) and no external write "
                "are authorised. " + CF02_EXTERNAL_CALL_POLICY_STATEMENT
            ),
            (
                "Synthetic owner commercial decisions B7 to B9 are recorded as a synthetic written "
                "variation under Clause 7 in SYN-COMMERCIAL-VARIATION-01; Phase 5.15A owner "
                "decisions B10 to B12 are recorded in the Phase 5.15A owner-decision record and "
                "applied in this fixture; they contain no real signature, approval or legal "
                "opinion."
            ),
            (
                "A real human approval for the exact Workspace revision remains required before "
                "any live provisioning."
            ),
            (
                "Hypercare (30 calendar days) and warranty (90 calendar days) start only on "
                "Final Acceptance; the pro-rata rule uses the same commercial terms as "
                "Schedule 2."
            ),
            (
                "Payment amounts are in USD and inclusive of the fixed fee; any tax value is a "
                "synthetic placeholder."
            ),
            (
                "The project calendar starts on the date the synthetic project kick-off is held; "
                "P1 is earned only upon completion of both the project kick-off and the recording "
                "of the initial agreed Blueprint version, with no separate offline demonstration."
            ),
            (
                "The SOWB-13 hypercare and warranty visibility criterion is demonstrated before M4 "
                "acceptance by a controlled synthetic simulation in an isolated test context; the "
                "simulation does not start actual Hypercare or Warranty, create Final Acceptance, "
                "trigger P5 or P6, alter production records or call external integrations. Final "
                "Acceptance remains the sole start point."
            ),
        ],
        "acceptance_process": acceptance_process,
        "change_control": change_control,
        "termination": termination,
        "data_protection": data_protection,
        "intellectual_property": intellectual_property,
        "schedules": [
            _schedule_1(blueprint_payload),
            _schedule_2(commercial),
        ],
        "retrieved_evidence_ids": evidence_ids,
        "revision": revision,
        "generated_at": generated_at,
    }
    result = SOWDocument.model_validate(document).model_dump(mode="json")
    # Keep offline SOW fixtures byte-stable; B22/B24 fields only exist on Revision 7.
    for key in ("revision_index", "revision_number"):
        if document.get(key) is None:
            result.pop(key, None)
    for key in ("revision_label", "acceptance_pack_statement"):
        if not document.get(key):
            result.pop(key, None)
    return result


def _candidate_document(parent: dict[str, Any]) -> dict[str, Any]:
    candidate = copy.deepcopy(parent)
    clause = candidate["clauses"][2]
    assert clause["number"] == "3"
    clause["body"] = (
        "The engagement is organised into four milestones, M1 through M4, exactly as defined "
        "in the fixed Blueprint SOWB-BLUEPRINT-001. Milestones follow the sequencing and "
        "dependencies in Schedule 1."
    )
    candidate["revision"] = 1
    candidate["generated_at"] = "2027-01-05T09:00:00"
    return candidate


# --------------------------------------------------------------------------------------
# Jira / Notion TEST ONLY dry-run plan
# --------------------------------------------------------------------------------------


def _planned_calendar_windows(commercial: dict[str, Any]) -> dict[str, tuple[Any, Any]]:
    from datetime import date

    schedule = compute_delivery_calendar_schedule(commercial, kickoff_date=PROJECT_START)
    return {
        str(item["milestone"]): (
            date.fromisoformat(str(item["work_start_date"])),
            date.fromisoformat(str(item["work_completion_date"])),
        )
        for item in schedule["milestones"]
    }


def _notion_markdown(
    blueprint_fixture: dict[str, Any],
    commercial: dict[str, Any],
) -> str:
    blueprint = blueprint_fixture["blueprint"]
    payments = commercial["payments"]
    planned = _planned_calendar_windows(commercial)
    payment_lines = "\n".join(
        f"- {payment['name']}: {payment['percentage']:.0f}% / USD {payment['amount_usd']:,.0f}"
        for payment in payments
    )
    milestone_lines = "\n".join(
        f"- {milestone['name']} ({milestone['duration_weeks']} weeks, "
        f"{sum(story['story_points'] for epic in milestone['epics'] for story in epic['stories'])} points; "
        f"planned calendar {planned[milestone['name'].split(' ', 1)[0]][0].isoformat()} "
        f"to {planned[milestone['name'].split(' ', 1)[0]][1].isoformat()})"
        for milestone in blueprint["milestones"]
    )
    return "\n".join(
        [
            f"{SYNTHETIC_MARKER}",
            "",
            "# Scenario B Synthetic Engagement Summary - TEST ONLY",
            "",
            "This page is a dry-run payload fixture. No Notion API call has been made.",
            "",
            "## Fixed Blueprint",
            "",
            f"- Id: {blueprint_fixture['id']}",
            f"- Version: {blueprint_fixture['version']}",
            f"- SHA-256: {blueprint_fixture['sha256']}",
            "",
            "## Milestones",
            "",
            milestone_lines,
            "",
            "## Delivery schedule",
            "",
            "- Delivery weeks 1-3, 4-7, 8-12 and 13-16 are sequential work weeks.",
            "- Planned calendar dates include the contractual ten-Business-Day acceptance review periods; each dependent milestone starts after work completion and acceptance.",
            "",
            "## Commercial summary",
            "",
            f"- Currency: {commercial['currency']}",
            f"- Total: USD {commercial['total_value_usd']:,.0f}",
            f"- Payments: {commercial['payment_count']} (100%)",
            payment_lines,
            "",
            "## Compliance and confirmation status",
            "",
            "- All DPO, Compliance Lead, Works Council, liability-cap, and legal-review confirmations are SYNTHETIC TEST FIXTURES.",
            "- No real legal opinion, real approval, real customer, or real external call or write is represented.",
            "- A real human approval for the exact Workspace revision is still required before any controlled live run.",
            "- " + CF02_EXTERNAL_CALL_POLICY_STATEMENT,
            "",
            "## Test-environment guardrails",
            "",
            "- Environment: TEST ONLY",
            "- Dry-run: true",
            "- External calls (including read-only calls): none",
            "- External writes: none",
            "- Integration mode: local synthetic data and simulation of integrations only",
        ]
    )


def _test_plan(
    blueprint_fixture: dict[str, Any],
    commercial: dict[str, Any],
) -> dict[str, Any]:
    blueprint = blueprint_fixture["blueprint"]
    planned = _planned_calendar_windows(commercial)
    windows = [
        planned[milestone["name"].split(" ", 1)[0]]
        for milestone in blueprint["milestones"]
    ]
    calls: list[dict[str, Any]] = [
        {
            "tool": "create_jira_project_workspace",
            "arguments": {
                "project_key": JIRA_PROJECT_KEY,
                "name": "SOWBTEST Synthetic Scenario B - TEST ONLY",
                "description": (
                    f"{SYNTHETIC_MARKER}. Test-only Jira project placeholder for Scenario B. "
                    "No real project is created by this fixture."
                ),
            },
            "rationale": "Create a TEST ONLY Jira project placeholder for the dry-run plan.",
        }
    ]
    epic_count = 0
    story_count = 0
    for milestone, (start, due) in zip(blueprint["milestones"], windows, strict=True):
        milestone_id = milestone["name"].split(" ", 1)[0]
        for epic in milestone["epics"]:
            epic_count += 1
            calls.append(
                {
                    "tool": "create_jira_issue",
                    "arguments": {
                        "project_key": JIRA_PROJECT_KEY,
                        "summary": f"[{milestone_id}] {epic['name']}",
                        "description": (
                            f"{SYNTHETIC_MARKER}. TEST ONLY epic. Objective: {epic['objective']} "
                            f"Blueprint: {blueprint_fixture['id']} v{blueprint_fixture['version']}."
                        ),
                        "issue_type": "Epic",
                        "priority": "High",
                        "labels": ["scenario-b", "synthetic-test-fixture"],
                        "client_ref": epic["key"],
                        "start_date": start.isoformat(),
                        "due_date": due.isoformat(),
                    },
                    "rationale": f"Epic for {milestone_id} in the TEST ONLY dry-run plan.",
                }
            )
            for story in epic["stories"]:
                story_count += 1
                statement = (
                    f"As a {story['as_a']}, I want {story['i_want']}, so that {story['so_that']}."
                )
                criteria = "\n".join(
                    f"- GIVEN {criterion['given']} WHEN {criterion['when']} "
                    f"THEN {criterion['then']}."
                    for criterion in story["acceptance_criteria"]
                )
                calls.append(
                    {
                        "tool": "create_jira_issue",
                        "arguments": {
                            "project_key": JIRA_PROJECT_KEY,
                            "summary": story["title"],
                            "description": (
                                f"{SYNTHETIC_MARKER}. TEST ONLY story {story['key']}.\n\n"
                                f"{statement}\n\nAcceptance Criteria:\n{criteria}"
                            ),
                            "issue_type": "Story",
                            "story_points": story["story_points"],
                            "priority": story["priority"],
                            "labels": [
                                *story["labels"],
                                "scenario-b",
                                "synthetic-test-fixture",
                            ],
                            "parent_key": epic["key"],
                            "client_ref": story["key"],
                            "start_date": start.isoformat(),
                            "due_date": due.isoformat(),
                        },
                        "rationale": (
                            f"Story {story['key']} under {epic['key']} in the TEST ONLY dry-run plan."
                        ),
                    }
                )
    calls.append(
        {
            "tool": "create_notion_page",
            "arguments": {
                "title": "Scenario B Synthetic Engagement Summary - TEST ONLY",
                "content_markdown": _notion_markdown(blueprint_fixture, commercial),
                "parent_page_id": "TEST-ONLY-NOTION-PARENT-PLACEHOLDER",
            },
            "rationale": "Create a TEST ONLY Notion page placeholder for the dry-run plan.",
        }
    )
    plan_payload = {
        "summary": (
            "TEST ONLY dry-run plan for Scenario B: 1 Jira project, 4 epics, 13 stories, "
            "1 Notion page. Zero external calls (including any read-only external call) and "
            "zero external writes; local synthetic data and simulation of integrations only. "
            + CF02_EXTERNAL_CALL_POLICY_STATEMENT
        ),
        "calls": calls,
    }
    ToolCallPlan.model_validate(plan_payload)
    return {
        "scenario_id": SCENARIO_ID,
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — JIRA/NOTION TEST-ENVIRONMENT DRY-RUN PLAN — "
            "NO EXTERNAL CALLS OR WRITES"
        ),
        "synthetic_marker": SYNTHETIC_MARKER,
        "environment": "TEST_ONLY",
        "dry_run": True,
        "live_execution_allowed": False,
        "external_calls_executed": 0,
        "external_read_calls_executed": 0,
        "external_writes_executed": 0,
        "integration_mode": "local_synthetic_data_and_simulation",
        "external_calls_policy": CF02_EXTERNAL_CALL_POLICY_STATEMENT,
        "owner_authorisation_required": True,
        "destinations": ["jira", "notion"],
        "target": {
            "jira": {
                "environment": "TEST_ONLY",
                "project_key": JIRA_PROJECT_KEY,
                "name": "SOWBTEST Synthetic Scenario B - TEST ONLY",
                "note": "Placeholder only; no real Jira project exists for this fixture.",
            },
            "notion": {
                "environment": "TEST_ONLY",
                "parent_page_id": "TEST-ONLY-NOTION-PARENT-PLACEHOLDER",
                "note": "Placeholder only; no real Notion page exists for this fixture.",
            },
            "credentials_used": False,
            "note": (
                "No network call, external call (including read-only), credential, or external "
                "write is part of this fixture. " + CF02_EXTERNAL_CALL_POLICY_STATEMENT
            ),
        },
        "project_start_date": PROJECT_START.isoformat(),
        "schedule_basis": (
            "Delivery weeks 1-3, 4-7, 8-12 and 13-16 are sequential work weeks. Planned "
            "calendar dates include the contractual ten-Business-Day acceptance review periods; "
            "each dependent milestone starts after work completion and acceptance."
        ),
        "counts": {
            "jira_projects": 1,
            "jira_epics": epic_count,
            "jira_stories": story_count,
            "notion_pages": 1,
            "total_calls": len(calls),
        },
        "dry_run_guardrails": {
            "schema": "ToolCallPlan (sowsprint.tools.planner)",
            "execution": "preview only; ToolExecutor.execute is not called",
            "network": "forbidden; no external call of any kind, including any read-only external call; TEST_ONLY .invalid placeholders only",
            "external_calls_policy": CF02_EXTERNAL_CALL_POLICY_STATEMENT,
            "live_switch": "not available in this fixture; any future live use is outside this SOW and requires separate owner authorisation, test credentials and a separate review",
        },
        "plan": plan_payload,
    }


# --------------------------------------------------------------------------------------
# Semantic support matrix and controlled-live configuration
# --------------------------------------------------------------------------------------


def _semantic_claim(
    claim_id: str,
    clause_number: str,
    claim: str,
    supporting_chunk_ids: list[str],
    supporting_requirement: str = "",
) -> dict[str, Any]:
    return {
        "claim_id": claim_id,
        "clause_number": clause_number,
        "claim": claim,
        "material": True,
        "supporting_chunk_ids": supporting_chunk_ids,
        "supporting_requirement": supporting_requirement,
    }


def _semantic_support_matrix() -> dict[str, Any]:
    """Clause-level semantic support map for every material SOW claim.

    This matrix is deliberately separate from ``compute_grounding``: grounding answers only
    whether a cited id exists in the retrieved evidence. This map answers whether the cited
    source is *substantively relevant* to the claim it is attached to. A citation to an
    existing but unrelated chunk is rejected by the semantic verifier even though the grounding
    ratio remains 1.0.
    """
    clauses = {str(clause["number"]): clause for clause in _sow_clauses()}
    claims = [
        _semantic_claim(
            "SB-C01-1",
            "1",
            "The SOW is a synthetic test fixture; it is not an offer, a real agreement, or legal advice.",
            ["SYN-LEGAL-REVIEW-01-C1", "SYN-COMPLIANCE-01-C1"],
            "synthetic scenario fixture metadata",
        ),
        _semantic_claim(
            "SB-C02-1",
            "2",
            "The Supplier delivers the platform described in the fixed Blueprint and Schedule 1.",
            ["SYN-GOVERNANCE-01-C1"],
            "approved fixed Blueprint SOWB-BLUEPRINT-001",
        ),
        _semantic_claim(
            "SB-C02-2",
            "2",
            "Real customer data, production integrations, live credential use, any external call (including any read-only external call) and any external write are out of scope; SOWB-9 integration checks use only local synthetic data and simulation of integrations with zero external calls and zero external writes.",
            ["SYN-COMPLIANCE-01-C1"],
            "approved business brief and CF-02 synthetic owner decision",
        ),
        _semantic_claim(
            "SB-C02-3",
            "2",
            "Every current Blueprint reference comes from one Blueprint version source and uses the current fixed Blueprint version and SHA-256.",
            ["SYN-GOVERNANCE-01-C1"],
            "approved fixed Blueprint SOWB-BLUEPRINT-001 and B15 owner decision",
        ),
        _semantic_claim(
            "SB-C03-1",
            "3",
            "The engagement uses the fixed four-milestone Blueprint M1 to M4 and no M5.",
            ["SYN-GOVERNANCE-01-C1"],
            "approved fixed Blueprint SOWB-BLUEPRINT-001",
        ),
        _semantic_claim(
            "SB-C03-2",
            "3",
            "Delivery weeks 1-3, 4-7, 8-12 and 13-16 are sequential work weeks; each dependent milestone starts after completion of work and acceptance, including deemed acceptance, of the previous milestone; review, correction and re-review periods are automatically included, extend calendar duration beyond the work period and are not double-counted; other schedule changes use Clause 7.",
            ["SYN-GOVERNANCE-01-C1"],
            "B16 synthetic owner decision",
        ),
        _semantic_claim(
            "SB-C04-1",
            "4",
            "The total fixed fee is USD 480,000.",
            ["SYN-COMMERCIAL-01-C1"],
            "agreed synthetic commercial parameters",
        ),
        _semantic_claim(
            "SB-C04-2",
            "4",
            "Six milestone payments sum to 100% and are invoiced net 30 days from a valid invoice.",
            ["SYN-PAYMENTS-01-C1", "SYN-PAYMENTS-01-C2"],
            "agreed synthetic payment schedule",
        ),
        _semantic_claim(
            "SB-C04-3",
            "4",
            "P1 is earned only by the project kick-off and initial Blueprint recording, with no separate offline demonstration; P2-P5 reference M1-M4; P6 is released on Final Acceptance; no M5 exists.",
            ["SYN-PAYMENTS-01-C1", "SYN-PAYMENTS-01-C2"],
            "agreed synthetic payment schedule and B10 owner decision",
        ),
        _semantic_claim(
            "SB-C04-4",
            "4",
            "Documented non-refundable third-party costs at actual cost are reimbursable on a termination for convenience, without double recovery and within the USD 480,000 maximum.",
            ["SYN-COMMERCIAL-01-C1"],
            "B14 synthetic owner decision",
        ),
        _semantic_claim(
            "SB-C05-1",
            "5",
            "Each milestone requires a complete acceptance pack and a ten-Business-Day accept/reject review with deemed acceptance only after that period.",
            ["SYN-ACCEPTANCE-01-C1"],
            "approved acceptance procedure",
        ),
        _semantic_claim(
            "SB-C05-2",
            "5",
            "A reasoned rejection identifies non-conforming items; the Supplier may remediate and resubmit to a new review period.",
            ["SYN-ACCEPTANCE-01-C3"],
            "approved acceptance procedure",
        ),
        _semantic_claim(
            "SB-C05-3",
            "5",
            "Final Acceptance occurs only after M4 acceptance, including deemed acceptance, and delivery of the complete Final Acceptance Pack.",
            ["SYN-ACCEPTANCE-01-C2"],
            "approved acceptance procedure",
        ),
        _semantic_claim(
            "SB-C05-4",
            "5",
            "Final Acceptance starts hypercare and the warranty and releases the final payment.",
            [
                "SYN-ACCEPTANCE-01-C2",
                "SYN-WARRANTY-01-C1",
                "SYN-SLA-HYPERCARE-01-C1",
                "SYN-PAYMENTS-01-C2",
            ],
            "agreed synthetic commercial parameters",
        ),
        _semantic_claim(
            "SB-C05-5",
            "5",
            "Intermediate milestone acceptance does not start hypercare or the warranty.",
            ["SYN-ACCEPTANCE-01-C2", "SYN-WARRANTY-01-C1"],
            "agreed synthetic commercial parameters",
        ),
        _semantic_claim(
            "SB-C05-6",
            "5",
            "The SOWB-13 hypercare and warranty visibility criterion may be confirmed before M4 acceptance by an isolated controlled synthetic simulation that does not start actual Hypercare or Warranty, create Final Acceptance, trigger P5 or P6, alter production records or call external integrations; Final Acceptance remains the sole start point.",
            ["SYN-ACCEPTANCE-01-C2", "SYN-SLA-HYPERCARE-01-C1"],
            "B12 synthetic owner decision",
        ),
        _semantic_claim(
            "SB-C05-7",
            "5",
            "SOWB-10, SOWB-11 and SOWB-12 are individually accepted before the SOWB-13 pack through a 5-Business-Day review, 10-Business-Day correction, 5-Business-Day re-review and 2-Business-Day escalation; deemed acceptance is limited to the SOWB-13 prerequisite and forming the M4 pack, is not M4 or Final Acceptance, does not authorise P5 or P6 and is not financial confirmation of story points.",
            ["SYN-ACCEPTANCE-01-C1", "SYN-ACCEPTANCE-01-C3"],
            "B13 synthetic owner decision",
        ),
        _semantic_claim(
            "SB-C05-8",
            "5",
            "The ten-Business-Day Final Acceptance review period starts on the later of M4 acceptance, including deemed acceptance, and delivery of the complete Final Acceptance Pack; an earlier complete current pack remains valid; without a reasoned rejection or written acceptance, Final deemed acceptance occurs on expiry.",
            ["SYN-ACCEPTANCE-01-C2", "SYN-ACCEPTANCE-01-C3"],
            "B17 synthetic owner decision",
        ),
        _semantic_claim(
            "SB-C06-1",
            "6",
            "Hypercare starts on Final Acceptance and lasts 30 calendar days with the stated SLA targets.",
            ["SYN-SLA-HYPERCARE-01-C1"],
            "agreed synthetic commercial parameters",
        ),
        _semantic_claim(
            "SB-C06-2",
            "6",
            "No monetary service credits apply because no separate monthly run fee is defined; SLA, incident-response, restoration and defect-remediation obligations remain.",
            ["SYN-SLA-HYPERCARE-01-C2", "SYN-WARRANTY-01-C2"],
            "agreed synthetic commercial parameters",
        ),
        _semantic_claim(
            "SB-C06-3",
            "6",
            "Severity 1 is defined; the Service Manager classifies initially and the higher criticality applies in dispute; the SLA runs from incident registration.",
            ["SYN-SLA-HYPERCARE-01-C1", "SYN-COMMERCIAL-VARIATION-01-C3"],
            "B9 synthetic owner decision",
        ),
        _semantic_claim(
            "SB-C07-1",
            "7",
            "No change to protected terms is effective without a written change request and an explicit written variation.",
            ["SYN-COMMERCIAL-01-C2", "SYN-GOVERNANCE-01-C2"],
            "agreed synthetic commercial parameters",
        ),
        _semantic_claim(
            "SB-C07-2",
            "7",
            "Synthetic owner decisions B7 to B9, Phase 5.15A decisions B10 to B12 and Phase 5.16A decisions B13 to B18 are recorded in synthetic owner-decision and Clause 7 variation records and are not real signatures, approvals or legal opinions.",
            [
                "SYN-COMMERCIAL-01-C2",
                "SYN-GOVERNANCE-01-C2",
                "SYN-COMMERCIAL-VARIATION-01-C4",
            ],
            "B7-B18 synthetic owner decision records",
        ),
        _semantic_claim(
            "SB-C08-1",
            "8",
            "The warranty runs for 90 calendar days from Final Acceptance and intermediate milestone acceptance does not start it.",
            ["SYN-WARRANTY-01-C1"],
            "agreed synthetic commercial parameters",
        ),
        _semantic_claim(
            "SB-C08-2",
            "8",
            "The Supplier repairs or re-performs a notified non-conformity at no additional charge, separately from the liability clause.",
            ["SYN-WARRANTY-01-C2"],
            "agreed synthetic commercial parameters",
        ),
        _semantic_claim(
            "SB-C09-1",
            "9",
            "The general aggregate liability cap is fixed at USD 480,000, independent of payments made.",
            ["SYN-LIABILITY-CAP-01-C1", "SYN-COMMERCIAL-VARIATION-01-C1"],
            "B7 synthetic owner decision",
        ),
        _semantic_claim(
            "SB-C09-2",
            "9",
            "The exceptions and the indirect/consequential loss rule are stated.",
            ["SYN-LIABILITY-CAP-01-C2", "SYN-COMMERCIAL-VARIATION-01-C1"],
            "B7 synthetic owner decision",
        ),
        _semantic_claim(
            "SB-C09-3",
            "9",
            "The liability-cap position is a synthetic confirmation and not a real legal opinion.",
            [
                "SYN-COMPLIANCE-01-C2",
                "SYN-LIABILITY-CAP-01-C1",
                "SYN-COMMERCIAL-VARIATION-01-C1",
            ],
            "synthetic scenario fixture metadata",
        ),
        _semantic_claim(
            "SB-C09-4",
            "9",
            "The combined increased aggregate cap of USD 960,000 is not additive, the same damage is counted once, and the total limited liability across all categories is at most USD 960,000.",
            ["SYN-LIABILITY-CAP-01-C1", "SYN-COMMERCIAL-VARIATION-01-C1"],
            "B7 synthetic owner decision",
        ),
        _semantic_claim(
            "SB-C10-1",
            "10",
            "The DPO is consulted before synthetic go-live, a DPIA is completed, and DPO input is a synthetic confirmation.",
            ["SYN-DPO-01-C1"],
            "approved business brief",
        ),
        _semantic_claim(
            "SB-C10-2",
            "10",
            "Only synthetic records are used with data minimisation, processing records, and a test retention window.",
            [
                "SYN-DPO-01-C2",
                "SYN-COMPLIANCE-01-C1",
                "SYN-COMMERCIAL-VARIATION-01-C3",
            ],
            "approved business brief",
        ),
        _semantic_claim(
            "SB-C10-3",
            "10",
            "Synthetic test data is deleted 90 days after Final Acceptance or 30 days after early termination, whichever is earlier; archiving is transitional, final deletion is mandatory and deletions are logged.",
            ["SYN-DPO-01-C2", "SYN-COMMERCIAL-VARIATION-01-C3"],
            "B9 synthetic owner decision",
        ),
        _semantic_claim(
            "SB-C10-4",
            "10",
            "Before M4 acceptance, an isolated time simulation may verify retention-period expiry, mandatory deletion, temporary archiving and deletion-event logging without changing actual retention periods, deleting working data or creating Final Acceptance.",
            ["SYN-DPO-01-C2"],
            "B18 synthetic owner decision",
        ),
        _semantic_claim(
            "SB-C11-1",
            "11",
            "The synthetic fact pattern assumes works council consultation under BetrVG and records it only as a synthetic confirmation.",
            ["SYN-WORKS-COUNCIL-01-C1", "SYN-WORKS-COUNCIL-01-C2"],
            "synthetic scenario fixture metadata",
        ),
        _semantic_claim(
            "SB-C12-1",
            "12",
            "The Compliance Lead reviews the synthetic evidence manifest before final acceptance and confirmations carry the synthetic marker.",
            ["SYN-COMPLIANCE-01-C1", "SYN-COMPLIANCE-01-C2"],
            "synthetic scenario fixture metadata",
        ),
        _semantic_claim(
            "SB-C13-1",
            "13",
            "Confidentiality lasts five years after termination and does not apply to the listed synthetic/public/legal-disclosure exceptions.",
            ["SYN-CONFIDENTIALITY-01-C1", "SYN-CONFIDENTIALITY-01-C2"],
            "agreed synthetic commercial parameters",
        ),
        _semantic_claim(
            "SB-C14-1",
            "14",
            "Foreground IP is assigned on milestone payment, the Customer has a perpetual licence, and the Supplier retains pre-existing tools.",
            ["SYN-IP-01-C1"],
            "agreed synthetic commercial parameters",
        ),
        _semantic_claim(
            "SB-C14-2",
            "14",
            "Licences for accepted milestones survive termination and the pro-rata fee rule is unaffected.",
            ["SYN-IP-01-C2"],
            "agreed synthetic commercial parameters",
        ),
        _semantic_claim(
            "SB-C15-1",
            "15",
            "Termination for material breach requires a 30-day cure and convenience termination requires 30 days' notice.",
            ["SYN-TERMINATION-01-C1"],
            "agreed synthetic commercial parameters",
        ),
        _semantic_claim(
            "SB-C15-2",
            "15",
            "The pro-rata rule, earned components, Documented non-refundable third-party costs at actual cost, no double recovery and USD 480,000 cap are stated and match Schedule 2.",
            ["SYN-TERMINATION-01-C2", "SYN-COMMERCIAL-VARIATION-01-C2"],
            "B8 synthetic owner decision",
        ),
        _semantic_claim(
            "SB-C15-3",
            "15",
            "P1 is earned only after kick-off and initial Blueprint recording with no separate offline demonstration; the Supplier delivers the final reconciliation within ten (10) Business Days following the effective date of termination for convenience and any overpayment is refunded within thirty (30) calendar days following the earlier of delivery or expiry; Credit Note, separate tracking and no carry-forward still apply.",
            ["SYN-TERMINATION-01-C2", "SYN-COMMERCIAL-VARIATION-01-C2"],
            "B8 and B11 synthetic owner decisions",
        ),
        _semantic_claim(
            "SB-C15-4",
            "15",
            "The pro-rata calculation counts only story points accepted in writing by the Customer; deemed acceptance for sequencing does not count; Documented non-refundable third-party costs at actual cost are recovered once and count within the USD 480,000 maximum.",
            ["SYN-TERMINATION-01-C2", "SYN-COMMERCIAL-VARIATION-01-C2"],
            "B13 and B14 synthetic owner decisions",
        ),
        _semantic_claim(
            "SB-C16-1",
            "16",
            "German law applies excluding CISG and conflict-of-laws rules, with Berlin jurisdiction.",
            ["SYN-LEGAL-REVIEW-01-C1"],
            "agreed synthetic commercial parameters",
        ),
        _semantic_claim(
            "SB-C17-1",
            "17",
            "The order of precedence is signature page, Schedule 2, substantive SOW clauses, Schedule 1, then the fixed Blueprint.",
            ["SYN-COMMERCIAL-01-C2", "SYN-COMMERCIAL-VARIATION-01-C3"],
            "B9 synthetic owner decision",
        ),
        _semantic_claim(
            "SB-C17-2",
            "17",
            "All documents are synthetic test fixtures and create no real legal obligation.",
            ["SYN-COMPLIANCE-01-C1", "SYN-LEGAL-REVIEW-01-C1"],
            "synthetic scenario fixture metadata",
        ),
        _semantic_claim(
            "SB-C01-2",
            "1",
            "Business Day means any Monday to Friday excluding Berlin statutory public holidays, and contractual dates and deadlines use Europe/Berlin; review, correction, re-review, reconciliation and escalation deadlines end at 17:00 on the last Business Day; Severity 1 restoration uses the corresponding local time on the next Business Day while the 4-hour response remains continuous; calendar-day periods are unchanged.",
            ["SYN-LEGAL-REVIEW-01-C1", "SYN-ACCEPTANCE-01-C1"],
            "B21 synthetic owner decision",
        ),
        _semantic_claim(
            "SB-C04-5",
            "4",
            "P6 becomes eligible for invoicing immediately upon Final Acceptance, whether by an express Final Acceptance Certificate issued before the review deadline or by deemed acceptance on expiry; M4 acceptance and complete Final Acceptance Pack delivery are mandatory prerequisites; payment remains due within 30 calendar days of a valid invoice.",
            ["SYN-PAYMENTS-01-C1", "SYN-PAYMENTS-01-C2"],
            "B19 synthetic owner decision",
        ),
        _semantic_claim(
            "SB-C04-6",
            "4",
            "The USD 480,000 cap applies to aggregate Net Invoiced after valid Credit Notes: Net Invoiced = Total Invoices − Valid Credit Notes; Maximum Net Invoiced = USD 480,000; Additional Invoice = max(0, Earned Amount − Net Invoiced); a Credit Note is documented, linked to corrected accruals and not double-counted.",
            ["SYN-COMMERCIAL-01-C1", "SYN-PAYMENTS-01-C2"],
            "B20 synthetic owner decision",
        ),
        _semantic_claim(
            "SB-C05-9",
            "5",
            "A repeated reasoned rejection is permitted only where a previously registered defect was not fully fixed, the fix introduced a new material defect or regression, a material defect objectively could not have been detected in the prior review, or the fix violated a related acceptance criterion or mandatory requirement; each rejection must describe the violation and cite the applicable criterion; re-review must not introduce requirements outside agreed scope; the periods remain unchanged; the rule applies to milestone acceptance, individual story acceptance and Final Acceptance and no narrower limitation applies.",
            ["SYN-ACCEPTANCE-01-C1", "SYN-ACCEPTANCE-01-C3"],
            "B23 and CF-01 synthetic owner decisions",
        ),
        _semantic_claim(
            "SB-C05-10",
            "5",
            "The acceptance pack carries the B24 TEST ONLY statement: TEST ONLY — This acceptance pack contains synthetic test evidence. As of its generation, no real customer approval, legal approval, external provisioning or Jira/Notion write has been performed under this synthetic scenario.",
            ["SYN-ACCEPTANCE-01-C1"],
            "B24 synthetic owner decision",
        ),
        _semantic_claim(
            "SB-C05-11",
            "5",
            "Final Acceptance makes P6 eligible immediately whether by an express certificate before the review deadline or by deemed acceptance on expiry; M4 acceptance and complete Final Acceptance Pack delivery are mandatory; Payment remains due within 30 calendar days of a valid invoice.",
            ["SYN-ACCEPTANCE-01-C2", "SYN-PAYMENTS-01-C2"],
            "B19 synthetic owner decision",
        ),
        _semantic_claim(
            "SB-C07-3",
            "7",
            "B7 to B9 were first applied in Revision 3 and persist; B10 to B12 were first applied in Revision 4 and persist; B13 to B18 were first applied in Revision 6 and persist; B19 to B25 were first applied in Revision 7 and persist; CF-01 and CF-02 were first applied in Revision 8 and persist; historical decisions and audit entries are not retroactively changed.",
            ["SYN-COMMERCIAL-VARIATION-01-C4", "SYN-COMMERCIAL-01-C2"],
            "B22, CF-01 and CF-02 synthetic owner decisions",
        ),
        _semantic_claim(
            "SB-C10-5",
            "10",
            "The synthetic scenario demonstrates selected data-protection controls, including data minimisation, maintenance of synthetic processing records, retention-period simulation and deletion-event logging; these demonstrations do not establish or certify compliance with the GDPR.",
            ["SYN-DPO-01-C2", "SYN-COMMERCIAL-VARIATION-01-C3"],
            "B25 synthetic owner decision",
        ),
        _semantic_claim(
            "SB-C15-5",
            "15",
            "The USD 480,000 invoice cap applies to aggregate Net Invoiced after valid Credit Notes; Net Invoiced = Total Invoices − Valid Credit Notes; Maximum Net Invoiced = USD 480,000; Additional Invoice = max(0, Earned Amount − Net Invoiced); an additional invoice cannot breach the cap, a Credit Note is documented and linked to corrected accruals, and credits and refunds are not double-counted.",
            ["SYN-TERMINATION-01-C2", "SYN-COMMERCIAL-VARIATION-01-C2"],
            "B20 synthetic owner decision",
        ),
    ]
    return {
        "scenario_id": SCENARIO_ID,
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — SEMANTIC SUPPORT MATRIX — CITATION RELEVANCE, NOT REAL ADVICE"
        ),
        "synthetic_marker": SYNTHETIC_MARKER,
        "semantic_verification_version": SEMANTIC_VERIFICATION_VERSION,
        "grounding_formula": "compute_grounding (unchanged; existence of cited evidence only)",
        "method": (
            "For every material claim, at least one citation in the clause must belong to the "
            "claim's supporting chunks, and every citation in the clause must be allowed support "
            "for that clause. An existing but substantively irrelevant citation id is rejected."
        ),
        "clauses": [
            {
                "number": number,
                "heading": str(clauses[number]["heading"]),
                "claims": [claim for claim in claims if claim["clause_number"] == number],
            }
            for number in sorted(clauses, key=int)
        ],
        "claims": claims,
    }


def _live_config(
    blueprint_fixture: dict[str, Any],
    commercial: dict[str, Any],
    semantic_matrix: dict[str, Any],
) -> dict[str, Any]:
    """Separate controlled-live configuration; offline fixtures remain offline-only.

    The live configuration permits real model generation and a real Critic audit for the
    separately authorised run, keeps the synthetic data and TEST ONLY guards, and forbids every
    external call (including read-only calls) and every external write. The offline mock audit
    is explicitly not accepted as live evidence.
    """
    return {
        "scenario_id": SCENARIO_ID,
        "live_config_id": LIVE_CONFIG_ID,
        "live_config_version": LIVE_CONFIG_VERSION,
        "previous_live_config_version": "1.4.0",
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — SCENARIO B CONTROLLED-LIVE CONFIGURATION — TEST ONLY, "
            "ZERO EXTERNAL CALLS (INCLUDING READ-ONLY) OR WRITES"
        ),
        "synthetic_marker": SYNTHETIC_MARKER,
        "execution_mode": "controlled_live",
        "offline_fixture_boundary": {
            "directory": "docs/fin-509/scenario-b",
            "purpose": "offline validation, deterministic positive trail, labelled mock audit",
            "allows_live_generation": False,
            "allows_real_critic_audit": False,
            "allows_network": False,
            "allows_external_calls": False,
            "allows_read_only_external_calls": False,
            "mock_audit_is_valid_live_evidence": False,
            "note": (
                "The offline SOW parent/candidate, expected trail, mock audit and approval "
                "binding remain offline demonstration artifacts. This separate live configuration "
                "is required before any real model call."
            ),
        },
        "live_authorisation": {
            "phase": "5.12C",
            "additional_cap_usd": PHASE512_ADDITIONAL_CAP_USD,
            "approved_project_budget_usd": APPROVED_BUDGET_USD,
            "prior_total_spent_usd": PRIOR_TOTAL_SPENT_USD,
            "overall_remaining_usd": OVERALL_REMAINING_USD,
            "dry_run_integrations": True,
            "external_calls": 0,
            "external_read_calls": 0,
            "external_writes": 0,
            "publication": "not_allowed",
            "provisioning": "not_allowed",
            "human_approval": "not_automatic; a real Workspace decision is required",
            "stop_rules": [
                "no progress",
                "repeated unresolved finding",
                "new commercial decision required",
                "budget risk",
            ],
        },
        "models": {
            "triage": {
                "model": "claude-haiku-5-5",
                "provider": "anthropic",
                "execution": "deterministic_fixed_scope",
                "note": "The approved business brief already fixes a COMPLETE scope; no Triage call is needed.",
            },
            "architect": {
                "model": "claude-sonnet-5-5",
                "provider": "anthropic",
                "execution": "deterministic_fixed_blueprint",
                "note": "The Blueprint is the approved fixed baseline and is not regenerated.",
            },
            "legal": {
                "model": "claude-opus-5-5",
                "provider": "anthropic",
                "execution": "live_generation",
            },
            "tools": {
                "model": "claude-sonnet-5-5",
                "provider": "anthropic",
                "execution": "deterministic_fixed_test_plan",
                "note": (
                    "The TEST ONLY Jira/Notion plan is fixed and dry-run only; no external call "
                    "(including any read-only call) and no external write. "
                    + CF02_EXTERNAL_CALL_POLICY_STATEMENT
                ),
            },
            "critic": {
                "model": "gpt-6.1-terra",
                "provider": "openai",
                "execution": "live_full_audit",
            },
        },
        "run": {
            "run_id": LIVE_RUN_ID,
            "review_id": LIVE_RUN_ID,
            "session_id": LIVE_SESSION_ID,
            "store_path": LIVE_STORE_PATH,
            "clarification_db": LIVE_CLARIFICATION_DB,
            "artifacts_dir": "data/scenario_b_live/audit-trail",
            "private_run_store": True,
            "note": (
                "A distinct Scenario B run/store is used; Scenario A run-0627ffc6a2ac history "
                "and the historical revisions 1-7 / clarifications database are never modified."
            ),
        },
        "approved_inputs": {
            "business_brief": "business-brief.json",
            "blueprint": "technical-blueprint.json",
            "blueprint_id": blueprint_fixture["id"],
            "blueprint_version": blueprint_fixture["version"],
            "blueprint_sha256": blueprint_fixture["sha256"],
            "commercial_terms": "commercial-terms.json",
            "evidence_manifest": "synthetic-evidence-sources.json",
            "confirmations": "synthetic-confirmations.json",
            "semantic_support_matrix": "semantic-support-matrix.json",
            "fixed_test_plan": "jira-notion-test-plan.json",
            "clause_outline": [
                {"number": str(clause["number"]), "heading": str(clause["heading"])}
                for clause in _sow_clauses()
            ],
        },
        "external_calls_policy": commercial.get("external_calls_policy") or {},
        "generation_rules": {
            "independent_of_reference_sow": True,
            "reference_sow_is_not_required_answer": True,
            "no_expected_positive_verdict_to_critic": True,
            "no_mock_conclusion_to_critic": True,
            "no_artificial_m5_defect": True,
            "live_business_brief_view": (
                "derived deterministically from business-brief.json: offline-only execution "
                "constraints, mock-audit success criteria and the offline-demonstration-only "
                "assumption are replaced; substantive scope, requirements and commercial "
                "parameters are preserved"
            ),
            "semantic_verification_version": semantic_matrix["semantic_verification_version"],
            "clause_outline_exact": True,
            "grounding_formula": "unchanged",
            "commercial_parameters": {
                "currency": commercial["currency"],
                "total_value_usd": commercial["total_value_usd"],
                "payment_count": commercial["payment_count"],
                "warranty_days": commercial["warranty_days"],
                "hypercare_days": commercial["hypercare_days"],
                "warranty_start": commercial["warranty_start"],
                "hypercare_start": commercial["hypercare_start"],
                "liability_cap_usd": commercial["liability"]["general_cap_usd"],
                "liability_cap_fixed": True,
                "liability_increased_aggregate_cap_usd": commercial["liability"][
                    "increased_aggregate_cap_usd"
                ],
                "liability_total_limited_liability_cap_usd": commercial["liability"][
                    "total_limited_liability_cap_usd"
                ],
                "liability_caps_additive": commercial["liability"]["caps_additive"],
                "p1_mobilisation_fee_usd": commercial["termination_reconciliation"]["p1"][
                    "amount_usd"
                ],
                "maximum_aggregate_earned_usd": commercial["termination_reconciliation"][
                    "maximum_aggregate_earned_usd"
                ],
                "retention": copy.deepcopy(commercial["retention"]),
                "precedence": copy.deepcopy(commercial["precedence"]),
                "service_credits": commercial["service_credits"],
            },
        },
        "excluded_from_generator_and_critic": [
            "sow-revision-1-parent.json",
            "sow-revision-2-candidate.json",
            "expected-audit-acceptance-trail.json",
            "approval-binding-fixture.json",
            "offline mock audit",
        ],
        "allowance": {
            "full_generations": 1,
            "initial_full_audits": 1,
            "targeted_repair_cycles": 2,
            "additional_full_audits": 2,
            "second_full_regeneration_allowed": False,
            "targeted_repairs_only": True,
        },
        "guards": {
            "external_calls": 0,
            "external_read_calls": 0,
            "external_jira_notion_writes": 0,
            "credentials_in_fixtures": False,
            "mock_audit_not_accepted": True,
            "human_approval_not_automatic": True,
            "publication_not_allowed": True,
            "provisioning_requires_separate_confirmation": True,
            "pre_call_budget_guard_required": True,
            "all_costs_tracked": [
                "llm_calls",
                "embeddings",
                "retries",
                "token_limit_increases",
            ],
        },
        "dry_run_tool_plan": {
            "file": "jira-notion-test-plan.json",
            "environment": "TEST_ONLY",
            "dry_run": True,
            "live_execution_allowed": False,
            "integration_mode": "local_synthetic_data_and_simulation",
            "external_calls_executed": 0,
            "external_writes_executed": 0,
            "planned_calls": 19,
            "planned_counts": {
                "jira_projects": 1,
                "jira_epics": 4,
                "jira_stories": 13,
                "notion_pages": 1,
                "total_calls": 19,
            },
            "separate_owner_decision_required_for_test_provisioning": True,
        },
    }


# --------------------------------------------------------------------------------------
# Public builder
# --------------------------------------------------------------------------------------


def build_source_fixtures() -> dict[str, str]:
    """Return the deterministic source fixtures as relative path -> file text."""
    brief = _business_brief()
    blueprint_fixture = _blueprint_fixture()
    commercial = _commercial_terms()
    source_texts = {spec["id"]: _source_markdown(spec) for spec in _source_specs()}
    manifest = _evidence_manifest(source_texts)
    confirmations = _confirmations(manifest)
    parent = _sow_document(
        revision=0,
        generated_at="2027-01-04T09:00:00",
        blueprint_payload=blueprint_fixture["blueprint"],
        commercial=commercial,
        manifest=manifest,
        blueprint_fixture=blueprint_fixture,
    )
    candidate = _candidate_document(parent)
    parent_defect = check_blueprint_conformance(parent, blueprint_fixture["blueprint"])
    parent_artifact = {
        "artifact_type": "scenario_b_synthetic_sow_revision",
        "scenario_id": SCENARIO_ID,
        "synthetic": True,
        "label": ("SYNTHETIC TEST FIXTURE — SOW REVISION 1 PARENT — NOT A REAL CONTRACT"),
        "synthetic_marker": SYNTHETIC_MARKER,
        "revision_number": 1,
        "document_revision_field": 0,
        "intended_defect": (
            parent_defect[0]
            if parent_defect
            else {
                "description": "No deterministic defect was detected in the parent fixture.",
            }
        ),
        "document": parent,
    }
    candidate_artifact = {
        "artifact_type": "scenario_b_synthetic_sow_revision",
        "scenario_id": SCENARIO_ID,
        "synthetic": True,
        "label": ("SYNTHETIC TEST FIXTURE — SOW REVISION 2 CANDIDATE — NOT A REAL CONTRACT"),
        "synthetic_marker": SYNTHETIC_MARKER,
        "revision_number": 2,
        "document_revision_field": 1,
        "fix": (
            "Clause 3 now references only M1 through M4 and no longer introduces the undefined M5."
        ),
        "document": candidate,
    }
    plan = _test_plan(blueprint_fixture, commercial)
    semantic_matrix = _semantic_support_matrix()
    live_config = _live_config(blueprint_fixture, commercial, semantic_matrix)
    fixtures = {
        "business-brief.json": dump_json(brief),
        "technical-blueprint.json": dump_json(blueprint_fixture),
        "commercial-terms.json": dump_json(commercial),
        "synthetic-evidence-sources.json": dump_json(manifest),
        "synthetic-confirmations.json": dump_json(confirmations),
        "semantic-support-matrix.json": dump_json(semantic_matrix),
        "controlled-live-config.json": dump_json(live_config),
        "sow-revision-1-parent.json": dump_json(parent_artifact),
        "sow-revision-2-candidate.json": dump_json(candidate_artifact),
        "jira-notion-test-plan.json": dump_json(plan),
    }
    for spec in _source_specs():
        fixtures[f"synthetic-sources/{spec['id']}.md"] = source_texts[spec["id"]]
    return fixtures
