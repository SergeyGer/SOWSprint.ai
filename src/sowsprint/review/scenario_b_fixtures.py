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
from ..schedule import milestone_windows
from ..tools.planner import ToolCallPlan
from .conformance import check_blueprint_conformance

SCENARIO_ID = "scenario-b-positive-complete-v1"
SCENARIO_LABEL = "SYNTHETIC TEST FIXTURE — SCENARIO B POSITIVE / COMPLETE SELF-CONTAINED WORKFLOW"
SYNTHETIC_MARKER = "SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL"
BLUEPRINT_ID = "SOWB-BLUEPRINT-001"
BLUEPRINT_VERSION = "1.0.0"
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
                "a test-only integration plan without real customer data or external writes."
            ),
            "deliverables": [
                "A fixed four-milestone delivery Blueprint with epics, stories, acceptance "
                "criteria, dependencies, story points, NFRs, and Definition of Done.",
                "A synthetic case-management application covering intake, assignment, SLA "
                "tracking, template versioning, and evidence-linked PDF generation.",
                "A complete SOW dataset with agreed commercial terms, six payments, pro-rata "
                "termination rules, a 90-day warranty, a liability cap, and German law.",
                "A TEST ONLY Jira and Notion dry-run payload plan with validation output and "
                "no external writes.",
                "A deterministic audit/acceptance trail and an approval-binding expectation for "
                "the exact final revision.",
            ],
            "out_of_scope": [
                "Any real customer, supplier, data subject, or personal data.",
                "Production Jira, Notion, or identity-provider configuration.",
                "Live LLM generation, paid provider calls, or real API writes.",
                "Real legal advice, real approvals, real signatures, or real payments.",
                "Production availability targets beyond the synthetic test window.",
            ],
            "constraints": [
                "Offline-only validation; no network calls.",
                "All confirmations must be marked as synthetic test fixtures.",
                "The Blueprint is fixed before the workflow starts and must not drift.",
                "Commercial totals, payment percentages, warranty, liability cap, and pro-rata "
                "rules are fixed protected terms.",
            ],
            "integrations": [
                "Synthetic Jira TEST ONLY project placeholder (no real project).",
                "Synthetic Notion TEST ONLY parent-page placeholder (no real page).",
                "Synthetic identity provider for test users only.",
                "Synthetic evidence corpus with ten labelled chunk ids.",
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
                "The dry-run plan validates with zero external calls.",
                "No approval is recorded automatically; the exact-revision approval remains "
                "pending a real human decision.",
            ],
            "assumptions": [
                "The scenario is a test fixture, not a real procurement.",
                "The fixed Blueprint and commercial terms are synthetic baselines.",
                "The synthetic evidence and confirmations are sufficient for the offline "
                "demonstration only.",
                "A later owner decision is required before any live generation or real Jira/Notion "
                "test-environment creation.",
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
                    "Jira/Notion payload adapter that validates before any external write."
                ),
                "acceptance_criteria": [
                    "Template versions are immutable after publication.",
                    "The generated PDF contains every supplied synthetic clause and citation.",
                    "The integration plan validates in dry-run mode with zero external writes.",
                ],
                "mapped_stories": ["SOWB-7", "SOWB-8", "SOWB-9"],
                "verification": "Story acceptance criteria, PDF consistency check, and plan preview.",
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
                    "Deliver an acceptance pack, cutover plan, 30-day hypercare plan, and 90-day "
                    "warranty process with a clear TEST ONLY notice."
                ),
                "acceptance_criteria": [
                    "The acceptance pack contains test results, open risks, and synthetic "
                    "confirmation statuses.",
                    "Hypercare starts on the Acceptance Date and the 90-day warranty is documented.",
                    "The pack states that no real approval or external write has occurred.",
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
                "real customer data and performs no live writes."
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
                                    "the demo can be validated without external writes",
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
                                    "a dry-run payload plan for TEST ONLY Jira and Notion placeholders",
                                    "integration structure is validated without external writes",
                                    8,
                                    "High",
                                    ["integration", "test-only"],
                                    ["SOWB-3", "SOWB-7"],
                                    [
                                        _criterion(
                                            "a dry-run payload plan",
                                            "it is validated in TEST ONLY mode",
                                            "every call matches the tool schema and zero external writes occur",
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
                        "Complete synthetic compliance fixtures, hardening, cutover, hypercare, "
                        "and the acceptance pack."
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
                                            "the test retention period elapses",
                                            "data is purged or archived and an audit event is recorded",
                                        ),
                                        _criterion(
                                            "the synthetic processing record",
                                            "it is reviewed",
                                            "the data inventory matches the synthetic DPO fixture",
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
                                            "all prior synthetic stories are accepted",
                                            "the acceptance pack is assembled",
                                            "it contains test results, open risks, synthetic confirmations, and a TEST ONLY notice",
                                        ),
                                        _criterion(
                                            "cutover is complete",
                                            "hypercare begins",
                                            "the 30-day hypercare and 90-day warranty terms are visible",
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
                "No external Jira or Notion write occurs without separate owner authorisation and test-environment credentials.",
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


def _commercial_terms() -> dict[str, Any]:
    total = 480000.0
    percentages = [10.0, 15.0, 20.0, 20.0, 20.0, 15.0]
    names = [
        "P1 Synthetic kick-off and test baseline",
        "P2 M1 Foundation acceptance",
        "P3 M2 Core case management acceptance",
        "P4 M3 Document automation and integrations acceptance",
        "P5 M4 Functional acceptance",
        "P6 Final handover and warranty start",
    ]
    triggers = [
        "Synthetic project kick-off with the fixed Blueprint baseline recorded in the offline demonstration.",
        "M1 acceptance certificate issued under clause 5, or M1 deemed acceptance under clause 5.",
        "M2 acceptance certificate issued under clause 5, or M2 deemed acceptance under clause 5.",
        "M3 acceptance certificate issued under clause 5, or M3 deemed acceptance under clause 5.",
        "M4 acceptance certificate issued under clause 5, or M4 deemed acceptance under clause 5.",
        "Final acceptance certificate or final deemed acceptance, complete acceptance-pack handover, and start of the 90-day warranty.",
    ]
    payments = [
        {
            "id": f"PAY-B-{index}",
            "name": name,
            "percentage": percentage,
            "amount_usd": round(total * percentage / 100.0, 2),
            "trigger": trigger,
        }
        for index, (name, percentage, trigger) in enumerate(
            zip(names, percentages, triggers, strict=True), start=1
        )
    ]
    return {
        "scenario_id": SCENARIO_ID,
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
            "Each milestone payment is invoiced after its objective trigger is satisfied and is "
            "payable net 30 days from a valid invoice. Amounts are fixed and exclusive of any "
            "synthetic tax placeholder."
        ),
        "payment_trigger_rule": (
            "Only the six triggers above release payment. A trigger may reference only M1, M2, "
            "M3, or M4; M5 or any later milestone is not part of the approved Blueprint."
        ),
        "pro_rata": {
            "termination_for_convenience": (
                "The Customer may terminate for convenience on 30 days' written notice."
            ),
            "partial_milestone_basis": (
                "For the in-flight milestone, the Supplier invoices the milestone fee multiplied "
                "by accepted story points divided by the milestone's total story points."
            ),
            "third_party_costs": (
                "Documented non-cancellable third-party costs are reimbursed at cost."
            ),
            "already_earned": (
                "Fees already earned by an accepted milestone are not credited or re-opened."
            ),
            "cap": ("The total of all invoices under this fixture may not exceed USD 480,000."),
        },
        "liability": {
            "general_cap_usd": total,
            "cap_basis": ("100% of fees paid or payable in the twelve months preceding the claim."),
            "excluded_heads": [
                "gross negligence",
                "wilful misconduct",
                "death or personal injury",
                "data-protection breach",
                "intellectual-property infringement",
                "confidentiality breach",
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
        "warranty_days": 90,
        "warranty_scope": (
            "For 90 days from final acceptance, the Supplier repairs or re-performs a notified "
            "non-conformity against the fixed Blueprint and the SOW at no additional charge."
        ),
        "governing_law": (
            "Federal Republic of Germany, excluding the UN Convention on Contracts for the "
            "International Sale of Goods (CISG) and conflict-of-laws rules."
        ),
        "place_of_jurisdiction": "Berlin, Germany",
        "jurisdiction_city": "Berlin",
        "commercial_change_control": (
            "No change to the total value, six-payment schedule, percentages, pro-rata rule, "
            "warranty, or liability cap is effective without an explicit written variation."
        ),
        "confirmation_ids": [
            "CONF-B-DPO",
            "CONF-B-COMPLIANCE",
            "CONF-B-WORKS-COUNCIL",
            "CONF-B-LIABILITY-CAP",
            "CONF-B-LEGAL-REVIEW",
        ],
    }


# --------------------------------------------------------------------------------------
# Synthetic evidence sources and confirmations
# --------------------------------------------------------------------------------------


def _source_specs() -> list[dict[str, Any]]:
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
                    "synthetic go-live and a DPIA to be completed for the synthetic processing."
                ),
                "SYN-DPO-01-C2": (
                    "The synthetic processing uses only synthetic records, applies data "
                    "minimisation, and enforces a test retention window."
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
                    "that audit events exist, and that no production data is used."
                ),
                "SYN-COMPLIANCE-01-C2": (
                    "The synthetic compliance review uses the evidence manifest and records the "
                    "test-only acceptance position without claiming a real approval."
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
                    "The synthetic general liability cap is USD 480,000, equal to 100% of fees "
                    "paid or payable in the twelve months preceding the claim."
                ),
                "SYN-LIABILITY-CAP-01-C2": (
                    "The synthetic excluded heads are gross negligence, wilful misconduct, death "
                    "or personal injury, data-protection breach, intellectual-property "
                    "infringement, and confidentiality breach."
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
                    "jurisdiction, and a clearly marked synthetic-only status."
                ),
                "SYN-LEGAL-REVIEW-01-C2": (
                    "The synthetic review checks commercial consistency, the pro-rata method, "
                    "and the change-control wording without giving real legal advice."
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
                "confirmation_id": spec["confirmation_id"],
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
        "liability_cap_confirmation_status": commercial["liability"]["confirmation_status"],
        "liability_cap_confirmation": (
            f"{commercial['liability']['confirmation_id']} — synthetic test fixture only"
        ),
        "warranty_days": commercial["warranty_days"],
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
            "citations": ["SYN-LEGAL-REVIEW-01-C1"],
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
                "live credential use, and any external write are out of scope."
            ),
            "citations": ["SYN-COMPLIANCE-01-C1", "SYN-LEGAL-REVIEW-01-C1"],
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
            "citations": ["SYN-COMPLIANCE-01-C1"],
            "jurisdiction_tags": ["EU"],
            "locked": False,
        },
        {
            "number": "4",
            "heading": "Fees, Payment Schedule and Currency",
            "body": (
                "The total fixed fee is USD 480,000. The six milestone payments in Schedule 2 "
                "sum to 100% of that total and are invoiced net 30 days from a valid invoice. "
                "Payment triggers are objective and reference only M1 to M4."
            ),
            "citations": ["SYN-LEGAL-REVIEW-01-C2"],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
        {
            "number": "5",
            "heading": "Acceptance and Deemed Acceptance",
            "body": (
                "The Customer accepts each milestone by issuing a written acceptance certificate "
                "within ten business days after the Supplier's acceptance pack. If the Customer "
                "does not respond within that period, the milestone is deemed accepted. The "
                "Acceptance Date is the date of the acceptance certificate or the deemed "
                "acceptance date. Final acceptance releases the final payment under Schedule 2 "
                "and starts the 90-day warranty."
            ),
            "citations": ["SYN-COMPLIANCE-01-C2"],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
        {
            "number": "6",
            "heading": "Service Levels and Hypercare",
            "body": (
                "Hypercare starts on the Acceptance Date and lasts 30 days. During hypercare the "
                "test environment targets 99.0% availability, a 4-hour response for severity 1 "
                "incidents, and 1-business-day restoration for severity 1 incidents. Service "
                "credits are limited to 10% of the synthetic monthly run fee."
            ),
            "citations": ["SYN-COMPLIANCE-01-C2"],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
        {
            "number": "7",
            "heading": "Change Control",
            "body": (
                "No change to scope, total value, payment schedule, warranty, liability cap, or "
                "other protected terms is effective without a written change request and an "
                "explicit written variation. The fixed Blueprint and Schedule 2 may be changed "
                "only through that process."
            ),
            "citations": ["SYN-LEGAL-REVIEW-01-C2"],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
        {
            "number": "8",
            "heading": "Warranty",
            "body": (
                "The Supplier warrants for 90 days from final acceptance that the delivered "
                "synthetic platform conforms to the fixed Blueprint and this Statement of Work. "
                "The Supplier will repair or re-perform a notified non-conformity at no "
                "additional charge. This warranty is separate from the limitation of liability "
                "in clause 9."
            ),
            "citations": ["SYN-LIABILITY-CAP-01-C1"],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
        {
            "number": "9",
            "heading": "Limitation of Liability",
            "body": (
                "The aggregate liability of each party is capped at USD 480,000, equal to 100% "
                "of the fees paid or payable in the twelve months preceding the claim. The cap "
                "does not apply to synthetic gross negligence, wilful misconduct, death or "
                "personal injury, data-protection breach, intellectual-property infringement, "
                "or confidentiality breach. Neither party is liable for indirect or consequential "
                "loss except where mandatory German law prevents that exclusion. The "
                "liability-cap position is recorded only as synthetic confirmation "
                "CONF-B-LIABILITY-CAP and is not a real legal opinion."
            ),
            "citations": ["SYN-LIABILITY-CAP-01-C1", "SYN-LIABILITY-CAP-01-C2"],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
        {
            "number": "10",
            "heading": "Data Protection, DPO and Records",
            "body": (
                "The synthetic processing uses only synthetic records and a test retention window. "
                "The DPO is consulted before synthetic go-live, a DPIA is completed, processing "
                "records are maintained, and data is deleted at the end of the test retention "
                "period. The DPO input is recorded only as synthetic confirmation CONF-B-DPO and "
                "is not real legal advice."
            ),
            "citations": [
                "SYN-DPO-01-C1",
                "SYN-DPO-01-C2",
                "SYN-COMPLIANCE-01-C1",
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
            "citations": ["SYN-LEGAL-REVIEW-01-C2"],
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
            "citations": ["SYN-LEGAL-REVIEW-01-C2"],
            "jurisdiction_tags": ["EU", "DE"],
            "locked": True,
        },
        {
            "number": "15",
            "heading": "Termination and Pro-Rata",
            "body": (
                "Either party may terminate for material breach after a 30-day cure period. The "
                "Customer may terminate for convenience on 30 days' written notice. On "
                "convenience termination, the Supplier invoices accepted milestones plus a "
                "pro-rata share of the in-flight milestone based on accepted story points divided "
                "by the milestone's total story points, and documented non-cancellable "
                "third-party costs at cost. The total of all invoices may not exceed USD 480,000. "
                "Fees already earned on accepted milestones are not credited. Schedule 2 states "
                "the same pro-rata rule."
            ),
            "citations": ["SYN-LEGAL-REVIEW-01-C2"],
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
                "If there is a conflict, the order of precedence is: this Statement of Work's "
                "signature page, Schedule 2 (Commercial Terms), Schedule 1 (Delivery "
                "Blueprint), then the fixed Blueprint SOWB-BLUEPRINT-001. All documents are "
                "synthetic test fixtures and create no real legal obligation."
            ),
            "citations": ["SYN-LEGAL-REVIEW-01-C1"],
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
        "Acceptance follows clause 5: a written acceptance certificate within ten business "
        "days, otherwise deemed acceptance. The Acceptance Date starts hypercare and the "
        "90-day warranty."
    )
    change_control = (
        "Changes require a written change request and an explicit written variation and may "
        "not alter the fixed Blueprint, total value, payment schedule, warranty, liability "
        "cap, or pro-rata rule without explicit agreement."
    )
    data_protection = (
        "Synthetic records only; DPO consultation and DPIA before synthetic go-live; test "
        "retention; no real personal data. DPO input is the synthetic fixture CONF-B-DPO, not "
        "real legal advice."
    )
    intellectual_property = (
        "Foreground IP in synthetic deliverables is assigned on milestone payment. The Supplier "
        "retains pre-existing tools. Accepted-milestone licences survive termination."
    )
    termination = (
        "Terminate for material breach after a 30-day cure, or for convenience on 30 days' "
        "notice. The pro-rata share of the in-flight milestone is based on accepted story "
        "points over total story points, plus documented non-cancellable third-party costs at "
        "cost. Total invoices are capped at USD 480,000 and earned fees are not credited."
    )
    document = {
        "title": "Statement of Work - Synthetic Customer Operations Platform (Scenario B Test Fixture)",
        "client_name": "SYNTHETIC TEST CUSTOMER GmbH — NOT A REAL CUSTOMER",
        "vendor_name": "SYNTHETIC TEST VENDOR — SOWSprint Demo",
        "effective_date": FIXTURE_DATE,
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
            ("No real customer data, production credential, or external write is used."),
            (
                "All confirmations, including DPO, Compliance Lead, works council, liability cap, "
                "and legal review, are synthetic test fixtures."
            ),
        ],
        "assumptions_and_dependencies": [
            "All customer, supplier, evidence, and confirmation content is a SYNTHETIC TEST FIXTURE and is not real.",
            (
                "The fixed Blueprint SOWB-BLUEPRINT-001 v1.0.0 is the baseline for this "
                "scenario; no real client sign-off is claimed."
            ),
            (
                "Works Council consultation, DPO input, liability-cap confirmation, and legal "
                "review are synthetic fixtures only."
            ),
            (
                "Jira and Notion payloads target a TEST ONLY environment; no live credentials "
                "or external writes are authorised."
            ),
            (
                "A real human approval for the exact Workspace revision remains required before "
                "any live provisioning."
            ),
            ("The 90-day warranty and pro-rata rule use the same commercial terms as Schedule 2."),
            (
                "Payment amounts are in USD and inclusive of the fixed fee; any tax value is a "
                "synthetic placeholder."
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
    return SOWDocument.model_validate(document).model_dump(mode="json")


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


def _notion_markdown(
    blueprint_fixture: dict[str, Any],
    commercial: dict[str, Any],
) -> str:
    blueprint = blueprint_fixture["blueprint"]
    payments = commercial["payments"]
    payment_lines = "\n".join(
        f"- {payment['name']}: {payment['percentage']:.0f}% / USD {payment['amount_usd']:,.0f}"
        for payment in payments
    )
    milestone_lines = "\n".join(
        f"- {milestone['name']} ({milestone['duration_weeks']} weeks, "
        f"{sum(story['story_points'] for epic in milestone['epics'] for story in epic['stories'])} points)"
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
            "- No real legal opinion, real approval, real customer, or real external write is represented.",
            "- A real human approval for the exact Workspace revision is still required before any controlled live run.",
            "",
            "## Test-environment guardrails",
            "",
            "- Environment: TEST ONLY",
            "- Dry-run: true",
            "- External writes: none",
        ]
    )


def _test_plan(
    blueprint_fixture: dict[str, Any],
    commercial: dict[str, Any],
) -> dict[str, Any]:
    blueprint = blueprint_fixture["blueprint"]
    durations = [milestone["duration_weeks"] for milestone in blueprint["milestones"]]
    windows = milestone_windows(PROJECT_START, durations)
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
            "1 Notion page. No external calls."
        ),
        "calls": calls,
    }
    ToolCallPlan.model_validate(plan_payload)
    return {
        "scenario_id": SCENARIO_ID,
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — JIRA/NOTION TEST-ENVIRONMENT DRY-RUN PLAN — NO REAL WRITES"
        ),
        "synthetic_marker": SYNTHETIC_MARKER,
        "environment": "TEST_ONLY",
        "dry_run": True,
        "live_execution_allowed": False,
        "external_calls_executed": 0,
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
            "note": "No network call, credential, or external write is part of this fixture.",
        },
        "project_start_date": PROJECT_START.isoformat(),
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
            "network": "forbidden; TEST_ONLY .invalid placeholders only",
            "live_switch": "requires a later owner decision, test credentials, and a separate dry-run-to-live review",
        },
        "plan": plan_payload,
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
    fixtures = {
        "business-brief.json": dump_json(brief),
        "technical-blueprint.json": dump_json(blueprint_fixture),
        "commercial-terms.json": dump_json(commercial),
        "synthetic-evidence-sources.json": dump_json(manifest),
        "synthetic-confirmations.json": dump_json(confirmations),
        "sow-revision-1-parent.json": dump_json(parent_artifact),
        "sow-revision-2-candidate.json": dump_json(candidate_artifact),
        "jira-notion-test-plan.json": dump_json(plan),
    }
    for spec in _source_specs():
        fixtures[f"synthetic-sources/{spec['id']}.md"] = source_texts[spec["id"]]
    return fixtures
