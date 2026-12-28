"""Offline Scenario B positive/complete workflow: validation and controlled demonstration.

This module is strictly read-only with respect to the application's data stores.  It loads the
Scenario B fixtures, runs the project's existing deterministic checks (Blueprint conformance,
schedule completeness, commercial-term integrity, and PDF consistency), and demonstrates how a
candidate would pass Candidate Acceptance and how a Workspace approval would bind to the exact
final revision.

The Critic demonstration is an explicitly labelled **offline scripted mock** (``MOCK AUDIT``)
because it makes no provider call.  It is not a real audit verdict.  The real audit rules in
``audit_status`` and ``acceptance`` remain authoritative and are the functions used here.

No real legal opinion, real approval, network call, paid LLM call, Jira/Notion write, or
production-database write is produced by this module.
"""

from __future__ import annotations

import copy
import json
import tempfile
from pathlib import Path
from typing import Any

from ..models import (
    AuditStatus,
    CriticFinding,
    CritiqueReport,
    FindingCategory,
    Severity,
    SOWDocument,
    TechnicalBlueprint,
    compute_grounding,
    score_from_findings,
)
from ..policy import Snapshot
from ..provisioning import ProvisioningLedger
from ..tools.executor import ToolExecutor
from ..tools.planner import ToolCallPlan
from ..tools.registry import (
    CREATE_JIRA_ISSUE_PARAMS,
    CREATE_JIRA_PROJECT_PARAMS,
    CREATE_NOTION_PAGE_PARAMS,
    ToolRegistry,
)
from .acceptance import evaluate_candidate
from .audit_status import (
    QUALITY_PASS_THRESHOLD,
    audit_execution_status_of,
    audit_report_is_complete,
    audit_report_passed,
    document_quality_status_of,
    unified_audit_status,
    verdict_layers_of,
)
from .commercial_terms import (
    commercial_contradictions,
    commercial_terms_report,
    total_value_intact,
)
from .completeness import (
    attached_schedule_ids,
    missing_schedules,
    schedule_completeness_findings,
)
from .conformance import check_blueprint_conformance, expected_milestones
from .decisions import ReviewerDecisions
from .pdf_consistency import verify_pdf_consistency
from .scenario_b_fixtures import (
    APPROVED_BUDGET_USD,
    AUDIT_ID,
    BLUEPRINT_ID,
    BLUEPRINT_VERSION,
    EVIDENCE_SUPPORT_ROLES,
    JIRA_PROJECT_KEY,
    LIVE_CLARIFICATION_DB,
    LIVE_CONFIG_ID,
    LIVE_CONFIG_VERSION,
    LIVE_RUN_ID,
    LIVE_SESSION_ID,
    LIVE_STORE_PATH,
    OVERALL_REMAINING_USD,
    PARENT_AUDIT_ID,
    PHASE512_ADDITIONAL_CAP_USD,
    PHASE519_ADDITIONAL_CAP_USD,
    PHASE519_CRITIC_CALLS,
    PHASE519_DIAGNOSTIC_AUDITS,
    PHASE519_LIVE_CONFIG_VERSION,
    PHASE519_OVERALL_REMAINING_USD,
    PHASE519_PRIMARY_AUDITS,
    PHASE519_PRIOR_TOTAL_SPENT_USD,
    PRIOR_TOTAL_SPENT_USD,
    REQUIRED_CONFIRMATION_ROLES,
    REVIEW_ID,
    RUN_ID,
    SCENARIO_ID,
    SYNTHETIC_MARKER,
    build_source_fixtures,
    canonical_digest,
    dump_json,
)
from .scenario_b_rules import (
    FORBIDDEN_LIABILITY_FORMULAS,
    SCENARIO_B_RULES_VERSION,
    validate_commercial_record,
    validate_commercial_text_fields,
)
from .scenario_b_rules import (
    consistency_findings as _structured_consistency_findings,
)
from .sow_review import workspace_review_state
from .workflow import (
    ApprovalLedger,
    approval_allowed,
    summarise_workflow,
)

MOCK_AUDIT_LABEL = (
    "MOCK AUDIT — OFFLINE SCRIPTED CRITIC; NOT A REAL CRITIC CALL OR REAL AUDIT VERDICT"
)
RAW_SCRIPTED_JUDGE_SCORE = 0.95
SCENARIO_B_CONSISTENCY_CHECKS = [
    "structured B7 liability caps: USD 480,000 general, USD 960,000 combined increased "
    "aggregate, non-additive total, no fees-based formula",
    "derived liability text synchronised from the same structured record: intellectual_property, "
    "executive_summary, compliance_notes, Clause 9, Clause 14.5 and Schedule 2",
    "structured B8 P1 earning conditions and final termination reconciliation",
    "structured B9 retention periods, Severity 1 classification and precedence ranking",
    "B10 P1 exact trigger without a separate offline demonstration and P1/P6 trigger clarity",
    "B11 Supplier final-reconciliation deadline and dependent earlier-of refund deadline",
    "B12 isolated synthetic SOWB-13 simulation without starting Hypercare or Warranty",
    "no monetary service credits and no separate monthly run fee",
    "hypercare 30 calendar days and warranty 90 calendar days start only on Final Acceptance",
    "intermediate milestone acceptance starts neither period",
    "final payment bound to Final Acceptance without circularity",
    "no circular dependency among milestone acceptance, Final Acceptance, Hypercare, Warranty "
    "and payment triggers",
    "payment terms identical across Clause 4, structured fields, the SOW payment schedule and "
    "Schedule 2",
    "deadlines defined for obligations on which payment or refund duties depend",
    "no recurrence of previously resolved Revision 1-4 defects",
    "Blueprint, SOW, Schedule 1-2, evidence and rendered PDF are consistent",
    "rendered PDF contains the synchronised text and both schedules",
    "every mandatory acceptance prerequisite has a described procedure: milestone pack review, "
    "B13 individual story acceptance for SOWB-10 to SOWB-12 and B17 Final Acceptance review",
    "no circular dependency among stories, individual story acceptance, milestones, Final "
    "Acceptance, Hypercare, Warranty, retention-period demonstration and payments",
    "all current Blueprint references, including free text, appendices, executive summary, "
    "PDF, Word and the Jira/Notion plan, come from one Blueprint version source",
    "calendar arithmetic consistency for sequential work weeks 1-3, 4-7, 8-12 and 13-16 and "
    "automatically included contractual review periods",
    "commercial terminology consistency for the exact B14 third-party-cost sentence with no "
    "double recovery and the USD 480,000 maximum",
    "time events that must be demonstrated before they occur use the B12 and B18 isolated "
    "simulations without starting periods, deleting working data or creating Final Acceptance",
    "no recurrence of previously fixed Scenario B audit findings",
]

_FIXTURE_FILES = {
    "business_brief": "business-brief.json",
    "blueprint": "technical-blueprint.json",
    "commercial": "commercial-terms.json",
    "evidence": "synthetic-evidence-sources.json",
    "confirmations": "synthetic-confirmations.json",
    "semantic_support": "semantic-support-matrix.json",
    "live_config": "controlled-live-config.json",
    "parent_artifact": "sow-revision-1-parent.json",
    "candidate_artifact": "sow-revision-2-candidate.json",
    "test_plan": "jira-notion-test-plan.json",
    "trail": "expected-audit-acceptance-trail.json",
    "approval": "approval-binding-fixture.json",
}


def default_scenario_b_dir() -> Path:
    return Path(__file__).resolve().parents[3] / "docs" / "fin-509" / "scenario-b"


def scenario_b_dir(root: str | Path | None = None) -> Path:
    return Path(root) if root is not None else default_scenario_b_dir()


def _read_json(base: Path, name: str) -> dict[str, Any]:
    return json.loads((base / name).read_text(encoding="utf-8"))


def load_source_scenario_b(root: str | Path | None = None) -> dict[str, Any]:
    """Load the source fixtures (everything except the derived trail and approval binding).

    The offline Scenario B demonstration remains pinned to the historical Phase 5.12C feed
    configuration (v1.5.0), which is archived when the effective live configuration advances
    to the Phase 5.19 three-Critic permission (v1.6.0).  The live loader reads the active file
    directly, so this offline pin can never widen a live permission.
    """
    base = scenario_b_dir(root)
    scenario: dict[str, Any] = {"root": base}
    for key, name in _FIXTURE_FILES.items():
        if key in {"trail", "approval"}:
            continue
        scenario[key] = _read_json(base, name)
    if (
        (scenario["live_config"] or {}).get("live_config_version")
        == PHASE519_LIVE_CONFIG_VERSION
    ):
        archived = base / "archive" / "controlled-live-config-v1.5.0.json"
        if archived.is_file():
            scenario["live_config"] = json.loads(archived.read_text(encoding="utf-8"))
    return scenario


def load_scenario_b(root: str | Path | None = None) -> dict[str, Any]:
    """Load every Scenario B fixture, including the derived trail and approval expectation."""
    scenario = load_source_scenario_b(root)
    base = scenario["root"]
    for key in ("trail", "approval"):
        scenario[key] = _read_json(base, _FIXTURE_FILES[key])
    return scenario


def _record_error(errors: list[str], condition: bool, message: str) -> None:
    if not condition:
        errors.append(message)


def _pydantic_errors(exc: Exception) -> str:
    return f"{type(exc).__name__}: {exc}"


# --------------------------------------------------------------------------------------
# Requirements and Blueprint
# --------------------------------------------------------------------------------------


def validate_requirements(brief: dict[str, Any], blueprint_payload: dict[str, Any]) -> list[str]:
    from ..models import RequirementScope

    errors: list[str] = []
    _record_error(errors, brief.get("synthetic") is True, "business brief must be synthetic")
    _record_error(
        errors,
        brief.get("synthetic_marker") == SYNTHETIC_MARKER,
        "business brief marker must be the exact SYNTHETIC TEST FIXTURE marker",
    )
    _record_error(
        errors,
        brief.get("scenario_id") == SCENARIO_ID,
        f"unexpected scenario_id: {brief.get('scenario_id')!r}",
    )
    _record_error(errors, brief.get("scenario_family") == "B", "scenario family must be B")
    _record_error(
        errors,
        "positive" in str(brief.get("scenario_kind")),
        "Scenario B must be the positive/complete workflow",
    )
    _record_error(
        errors,
        brief.get("open_questions") == [],
        "a fully specified brief must have no open questions",
    )
    try:
        scope = RequirementScope.model_validate(brief.get("requirement_scope") or {})
    except Exception as exc:
        errors.append(f"requirement_scope is invalid: {_pydantic_errors(exc)}")
        return errors
    _record_error(
        errors,
        scope.status.value == "COMPLETE",
        "requirement scope status must be COMPLETE",
    )
    _record_error(
        errors,
        not scope.clarifying_questions and not scope.missing_variables,
        "a fully specified scope has no clarifying questions or missing variables",
    )
    _record_error(
        errors,
        scope.confidence >= 0.99,
        "a fully specified scenario needs confidence 1.0",
    )
    required_scope_fields = {
        "title": scope.title,
        "business_goal": scope.business_goal,
        "problem_statement": scope.problem_statement,
        "deliverables": scope.deliverables,
        "out_of_scope": scope.out_of_scope,
        "constraints": scope.constraints,
        "integrations": scope.integrations,
        "target_users": scope.target_users,
        "success_metrics": scope.success_metrics,
        "assumptions": scope.assumptions,
        "risks": scope.risks,
        "compliance_flags": scope.compliance_flags,
        "budget_range": scope.budget_range,
    }
    for name, value in required_scope_fields.items():
        _record_error(errors, bool(value), f"requirement_scope.{name} must be populated")
    _record_error(errors, scope.timeline_weeks == 16, "Scenario B timeline must be 16 weeks")
    _record_error(errors, scope.team_size == 8, "Scenario B team size must be 8")

    blueprint = TechnicalBlueprint.model_validate(blueprint_payload)
    story_keys = {story.key for story in blueprint.all_stories()}
    requirements = brief.get("requirements") or []
    _record_error(errors, bool(requirements), "requirements must not be empty")
    ids: set[str] = set()
    mapped: set[str] = set()
    for item in requirements:
        rid = str(item.get("id") or "")
        _record_error(errors, bool(rid), "every requirement needs an id")
        _record_error(errors, rid not in ids, f"duplicate requirement id: {rid}")
        ids.add(rid)
        _record_error(errors, bool(item.get("statement")), f"requirement {rid} needs a statement")
        _record_error(
            errors,
            item.get("type")
            in {"functional", "non_functional", "compliance", "commercial", "integration"},
            f"requirement {rid} needs a recognised type",
        )
        _record_error(
            errors,
            bool(item.get("priority")),
            f"requirement {rid} needs a priority",
        )
        _record_error(
            errors,
            bool(item.get("acceptance_criteria")),
            f"requirement {rid} needs acceptance criteria",
        )
        _record_error(
            errors,
            bool(item.get("verification")),
            f"requirement {rid} needs a verification approach",
        )
        item_stories = set(item.get("mapped_stories") or [])
        _record_error(
            errors,
            bool(item_stories),
            f"requirement {rid} needs mapped Blueprint stories",
        )
        unknown = sorted(item_stories - story_keys)
        _record_error(
            errors,
            not unknown,
            f"requirement {rid} maps to unknown stories: {unknown}",
        )
        mapped |= item_stories
    _record_error(
        errors,
        mapped == story_keys,
        (
            "every Blueprint story must be covered by the requirements; "
            f"missing={sorted(story_keys - mapped)} extra={sorted(mapped - story_keys)}"
        ),
    )
    return errors


def _dependency_cycle(story_keys: set[str], dependencies: dict[str, list[str]]) -> bool:
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(key: str) -> bool:
        if key in visiting:
            return True
        if key in visited:
            return False
        visiting.add(key)
        for dependency in dependencies.get(key, []):
            if dependency in story_keys and visit(dependency):
                return True
        visiting.remove(key)
        visited.add(key)
        return False

    return any(visit(key) for key in sorted(story_keys))


def validate_blueprint(fixture: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    _record_error(errors, fixture.get("synthetic") is True, "Blueprint fixture must be synthetic")
    _record_error(
        errors, fixture.get("id") == BLUEPRINT_ID, f"unexpected Blueprint id: {fixture.get('id')!r}"
    )
    _record_error(
        errors,
        fixture.get("version") == BLUEPRINT_VERSION,
        f"unexpected Blueprint version: {fixture.get('version')!r}",
    )
    _record_error(errors, bool(fixture.get("approval_note")), "Blueprint needs an approval note")
    digest = str(fixture.get("sha256") or "")
    _record_error(
        errors,
        len(digest) == 64 and all(char in "0123456789abcdef" for char in digest),
        "Blueprint sha256 must be 64 lower-case hexadecimal characters",
    )
    from .scenario_b_fixtures import blueprint_digest

    _record_error(
        errors,
        digest == blueprint_digest(fixture),
        "Blueprint sha256 does not match the canonical fixture content",
    )
    try:
        blueprint = TechnicalBlueprint.model_validate(fixture.get("blueprint") or {})
    except Exception as exc:
        errors.append(f"Blueprint payload is invalid: {_pydantic_errors(exc)}")
        return errors
    recomputed = blueprint.model_copy(deep=True)
    recomputed.recompute_totals()
    _record_error(
        errors,
        blueprint.estimated_total_points == recomputed.estimated_total_points,
        "estimated_total_points must equal the sum of story points",
    )
    _record_error(
        errors,
        blueprint.estimated_duration_weeks == recomputed.estimated_duration_weeks,
        "estimated_duration_weeks must equal the sum of milestone durations",
    )
    _record_error(
        errors, len(blueprint.milestones) == 4, "Scenario B Blueprint needs four milestones"
    )
    _record_error(errors, bool(blueprint.tech_stack), "Blueprint needs tech-stack choices")
    _record_error(
        errors,
        len(blueprint.non_functional_requirements) >= 5,
        "Blueprint needs a populated NFR set",
    )
    _record_error(errors, len(blueprint.definition_of_done) >= 5, "Blueprint needs a populated DoD")
    story_keys: list[str] = []
    dependencies: dict[str, list[str]] = {}
    for milestone in blueprint.milestones:
        _record_error(
            errors,
            bool(milestone.epics),
            f"milestone {milestone.name!r} needs at least one epic",
        )
        for epic in milestone.epics:
            _record_error(
                errors,
                bool(epic.stories),
                f"epic {epic.key!r} needs at least one story",
            )
            for story in epic.stories:
                story_keys.append(story.key)
                dependencies[story.key] = list(story.depends_on)
                _record_error(
                    errors,
                    bool(story.acceptance_criteria),
                    f"story {story.key!r} needs acceptance criteria",
                )
                for index, criterion in enumerate(story.acceptance_criteria, start=1):
                    _record_error(
                        errors,
                        bool(criterion.given and criterion.when and criterion.then),
                        f"story {story.key!r} criterion {index} must be fully specified",
                    )
    _record_error(
        errors,
        len(story_keys) == len(set(story_keys)),
        "Blueprint story keys must be unique",
    )
    key_set = set(story_keys)
    for key, deps in dependencies.items():
        unknown = sorted(set(deps) - key_set)
        _record_error(
            errors,
            not unknown,
            f"story {key!r} depends on unknown stories: {unknown}",
        )
        _record_error(errors, key not in deps, f"story {key!r} cannot depend on itself")
    _record_error(
        errors,
        not _dependency_cycle(key_set, dependencies),
        "Blueprint story dependencies must be acyclic",
    )
    return errors


# --------------------------------------------------------------------------------------
# Commercial terms
# --------------------------------------------------------------------------------------


def validate_commercial_terms(
    commercial: dict[str, Any], blueprint_payload: dict[str, Any]
) -> list[str]:
    errors: list[str] = []
    _record_error(errors, commercial.get("synthetic") is True, "commercial terms must be synthetic")
    _record_error(
        errors,
        commercial.get("synthetic_marker") == SYNTHETIC_MARKER,
        "commercial terms must carry the exact synthetic marker",
    )
    _record_error(
        errors,
        commercial.get("is_real_agreement") is False,
        "commercial terms must not claim to be a real agreement",
    )
    _record_error(
        errors,
        SYNTHETIC_MARKER in str(commercial.get("synthetic_disclaimer") or ""),
        "commercial disclaimer must include the synthetic marker",
    )
    total = commercial.get("total_value_usd")
    _record_error(
        errors,
        commercial.get("currency") == "USD",
        "Scenario B currency must be USD",
    )
    _record_error(
        errors,
        isinstance(total, (int, float)) and float(total) > 0,
        "commercial total value must be positive",
    )
    payments = commercial.get("payments") or []
    _record_error(errors, len(payments) == 6, "Scenario B needs six specified payments")
    _record_error(
        errors,
        commercial.get("payment_count") == len(payments),
        "payment_count must match the payment list",
    )
    percentages: list[float] = []
    amounts: list[float] = []
    payment_ids: set[str] = set()
    for index, payment in enumerate(payments, start=1):
        pid = str(payment.get("id") or "")
        _record_error(errors, bool(pid), f"payment {index} needs an id")
        _record_error(errors, pid not in payment_ids, f"duplicate payment id {pid!r}")
        payment_ids.add(pid)
        percentage = float(payment.get("percentage") or 0.0)
        amount = float(payment.get("amount_usd") or 0.0)
        percentages.append(percentage)
        amounts.append(amount)
        _record_error(
            errors,
            percentage > 0,
            f"payment {pid or index} percentage must be positive",
        )
        _record_error(
            errors,
            bool(str(payment.get("name") or "").strip()),
            f"payment {pid or index} needs a name",
        )
        _record_error(
            errors,
            bool(str(payment.get("trigger") or "").strip()),
            f"payment {pid or index} needs a payment trigger",
        )
        if isinstance(total, (int, float)):
            expected_amount = round(float(total) * percentage / 100.0, 2)
            _record_error(
                errors,
                abs(amount - expected_amount) <= 0.01,
                (
                    f"payment {pid or index} amount {amount} does not equal "
                    f"total x percentage/100 ({expected_amount})"
                ),
            )
    _record_error(
        errors,
        abs(sum(percentages) - 100.0) <= 0.01,
        f"payment percentages must sum to 100; got {sum(percentages)}",
    )
    if isinstance(total, (int, float)):
        _record_error(
            errors,
            abs(sum(amounts) - float(total)) <= 0.01,
            f"payment amounts must sum to total {total}; got {sum(amounts)}",
        )
    milestone_ids = set(expected_milestones(blueprint_payload))
    for payment in payments:
        trigger = str(payment.get("trigger") or "")
        referenced = _milestone_references(trigger)
        unknown = sorted(referenced - milestone_ids)
        _record_error(
            errors,
            not unknown,
            f"payment trigger references undefined milestones: {unknown}",
        )

    pro_rata = commercial.get("pro_rata") or {}
    for key in (
        "termination_for_convenience",
        "partial_milestone_basis",
        "third_party_costs",
        "already_earned",
        "cap",
    ):
        _record_error(errors, bool(pro_rata.get(key)), f"pro_rata.{key} must be populated")

    liability = commercial.get("liability") or {}
    _record_error(
        errors,
        float(liability.get("general_cap_usd") or 0) > 0,
        "liability general cap must be positive",
    )
    _record_error(errors, bool(liability.get("cap_basis")), "liability cap basis must be populated")
    _record_error(
        errors,
        len(liability.get("excluded_heads") or []) >= 3,
        "liability excluded heads must be populated",
    )
    _record_error(
        errors,
        liability.get("confirmation_status") == SYNTHETIC_MARKER,
        "liability-cap confirmation must carry the exact synthetic marker",
    )
    _record_error(
        errors,
        liability.get("confirmation_is_synthetic_fixture") is True,
        "liability-cap confirmation must be a synthetic fixture",
    )
    _record_error(
        errors,
        liability.get("is_real_legal_opinion") is False,
        "liability-cap confirmation must not be a real legal opinion",
    )
    _record_error(
        errors,
        liability.get("is_real_approval") is False,
        "liability-cap confirmation must not be a real approval",
    )
    _record_error(
        errors,
        commercial.get("warranty_days") == 90,
        "Scenario B warranty must be 90 days",
    )
    # B2/B7 — a fees-based formula remains a conflicting alternative. The numeric caps and
    # their non-additive structure are validated by the structured B7 record below.
    cap_basis = str(liability.get("cap_basis") or "").lower()
    for forbidden in FORBIDDEN_LIABILITY_FORMULAS:
        _record_error(
            errors,
            forbidden not in cap_basis,
            f"liability cap basis must not contain the conflicting fees formula ({forbidden!r})",
        )
    if isinstance(total, (int, float)):
        _record_error(
            errors,
            abs(float(liability.get("general_cap_usd") or 0.0) - float(total)) <= 0.01,
            "liability general cap must equal the fixed total value",
        )
    # B3 — no monetary service credits and no undefined monthly run fee.
    service_credits = str(commercial.get("service_credits") or "").lower()
    _record_error(
        errors,
        bool(service_credits),
        "service_credits position must be populated",
    )
    # B4/B8/B9 — the narrative fields are checked by meaning, not by one exact phrase.
    _record_error(
        errors,
        bool(str(commercial.get("acceptance_process") or "").strip()),
        "acceptance procedure must be populated",
    )
    _record_error(
        errors,
        bool(str(commercial.get("final_acceptance_definition") or "").strip()),
        "Final Acceptance definition must be populated",
    )
    _record_error(
        errors,
        commercial.get("hypercare_days") == 30,
        "hypercare must be 30 calendar days",
    )
    _record_error(
        errors,
        commercial.get("hypercare_start") == "Final Acceptance",
        "hypercare must start on Final Acceptance",
    )
    _record_error(
        errors,
        commercial.get("warranty_start") == "Final Acceptance",
        "warranty must start on Final Acceptance",
    )
    errors.extend(validate_commercial_record(commercial, require_current=True))
    errors.extend(validate_commercial_text_fields(commercial))
    governing_law = str(commercial.get("governing_law") or "")
    _record_error(
        errors,
        "Federal Republic of Germany" in governing_law,
        "governing law must be German law",
    )
    _record_error(
        errors,
        "Berlin" in str(commercial.get("place_of_jurisdiction") or ""),
        "place of jurisdiction must be Berlin",
    )
    _record_error(
        errors,
        commercial.get("jurisdiction_city") == "Berlin",
        "jurisdiction city must be Berlin",
    )
    return errors


def validate_live_config(
    config: dict[str, Any],
    *,
    blueprint_fixture: dict[str, Any],
    commercial: dict[str, Any],
    test_plan: dict[str, Any],
    semantic_matrix: dict[str, Any],
) -> list[str]:
    """Validate the separate, versioned controlled-live Scenario B configuration.

    Two versions are accepted:

    * ``1.5.0`` is the historical Phase 5.12C feed configuration, kept byte-equivalent in the
      archive and offline fixtures for reproducibility;
    * ``1.6.0`` is the effective Phase 5.19 configuration. It carries only the owner-authorised
      three Critic audits (one primary, two diagnostics) and explicitly disables every stale
      Phase 5.12C generation, repair, retry and additional-audit permission.

    Validation is strict for the effective version, so a config that re-introduces a stale
    allowance or the old cap cannot be used for a paid call.
    """
    errors: list[str] = []
    version = str(config.get("live_config_version") or "")
    phase519_effective = version == PHASE519_LIVE_CONFIG_VERSION
    historical = version == LIVE_CONFIG_VERSION
    _record_error(
        errors,
        config.get("scenario_id") == SCENARIO_ID,
        "live config scenario_id must match Scenario B",
    )
    _record_error(
        errors,
        config.get("live_config_id") == LIVE_CONFIG_ID
        and (historical or phase519_effective),
        "live config id/version must match a versioned Scenario B configuration",
    )
    _record_error(
        errors,
        config.get("synthetic") is True and config.get("execution_mode") == "controlled_live",
        "live config must be a synthetic controlled_live configuration",
    )
    boundary = config.get("offline_fixture_boundary") or {}
    _record_error(
        errors,
        boundary.get("allows_live_generation") is False
        and boundary.get("allows_real_critic_audit") is False
        and boundary.get("allows_network") is False,
        "offline fixtures must stay offline-only",
    )
    _record_error(
        errors,
        boundary.get("mock_audit_is_valid_live_evidence") is False,
        "mock audit must not be accepted as live evidence",
    )
    authorisation = config.get("live_authorisation") or {}
    _record_error(
        errors,
        float(authorisation.get("approved_project_budget_usd") or 0) == APPROVED_BUDGET_USD,
        "live config must preserve the approved project budget",
    )
    if phase519_effective:
        _record_error(
            errors,
            authorisation.get("phase") == "5.19",
            "effective live config must be the authorised Phase 5.19 configuration",
        )
        _record_error(
            errors,
            float(authorisation.get("additional_cap_usd") or 0)
            == PHASE519_ADDITIONAL_CAP_USD,
            "effective live config must use the authorised Phase 5.19 phase cap",
        )
        _record_error(
            errors,
            abs(
                float(authorisation.get("prior_total_spent_usd") or 0)
                - PHASE519_PRIOR_TOTAL_SPENT_USD
            )
            <= 1e-6,
            "effective live config prior total spend must match the declared Phase 5.19 total",
        )
        _record_error(
            errors,
            abs(
                float(authorisation.get("overall_remaining_usd") or 0)
                - PHASE519_OVERALL_REMAINING_USD
            )
            <= 1e-6,
            "effective live config overall remaining budget must be arithmetically correct",
        )
        _record_error(
            errors,
            authorisation.get("critic_calls_authorised") == PHASE519_CRITIC_CALLS
            and authorisation.get("primary_audits") == PHASE519_PRIMARY_AUDITS
            and authorisation.get("diagnostic_audits") == PHASE519_DIAGNOSTIC_AUDITS,
            "effective live config must authorise exactly three Critic audits (1 primary, 2 diagnostics)",
        )
        _record_error(
            errors,
            authorisation.get("legal_calls_authorised") == 0
            and authorisation.get("full_regenerations_authorised") == 0
            and authorisation.get("repair_cycles_authorised") == 0
            and authorisation.get("additional_audits_authorised") == 0
            and authorisation.get("retries_authorised") == 0
            and authorisation.get("token_limit_increases_authorised") == 0,
            "effective live config must disable Legal, regeneration, repair, retries and further audits",
        )
        _record_error(
            errors,
            authorisation.get("external_calls") == 0
            and authorisation.get("external_read_calls") == 0
            and authorisation.get("external_writes") == 0
            and authorisation.get("dry_run_integrations") is True
            and authorisation.get("publication") == "not_allowed"
            and authorisation.get("provisioning") == "not_allowed",
            "effective live config must keep dry-run, zero external calls/writes and no publication/provisioning",
        )
        _record_error(
            errors,
            authorisation.get("unused_cap_remains_in_general_budget") is True
            and config.get("stale_phase_5_12c_permissions_excluded") is True,
            "effective live config must return unused cap to the general budget and exclude stale permissions",
        )
        _record_error(
            errors,
            (config.get("historical_authorisations") or [])
            and all(
                item.get("effective") is False
                and item.get("status") == "historical_superseded"
                for item in config.get("historical_authorisations") or []
            ),
            "stale Phase 5.12C permissions must be recorded as historical and not effective",
        )
    else:
        _record_error(
            errors,
            float(authorisation.get("additional_cap_usd") or 0)
            == PHASE512_ADDITIONAL_CAP_USD,
            "live config must use the authorised Phase 5.12 additional cap",
        )
        _record_error(
            errors,
            abs(
                float(authorisation.get("prior_total_spent_usd") or 0)
                - PRIOR_TOTAL_SPENT_USD
            )
            <= 1e-6,
            "live config prior total spend must match the recorded Phase 5.11 total",
        )
        _record_error(
            errors,
            abs(
                float(authorisation.get("overall_remaining_usd") or 0)
                - OVERALL_REMAINING_USD
            )
            <= 1e-6,
            "live config overall remaining budget must be arithmetically correct",
        )
        _record_error(
            errors,
            authorisation.get("external_writes") == 0
            and authorisation.get("dry_run_integrations") is True
            and authorisation.get("publication") == "not_allowed"
            and authorisation.get("provisioning") == "not_allowed",
            "live config must keep dry-run, zero external writes, and no publication/provisioning",
        )

    expected_models = {
        "triage": ("claude-haiku-5-5", "deterministic_fixed_scope"),
        "architect": ("claude-sonnet-5-5", "deterministic_fixed_blueprint"),
        "legal": ("claude-opus-5-5", "live_generation"),
        "tools": ("claude-sonnet-5-5", "deterministic_fixed_test_plan"),
        "critic": ("gpt-6.1-terra", "live_full_audit"),
    }
    models = config.get("models") or {}
    for node, (model, execution) in expected_models.items():
        entry = models.get(node) or {}
        _record_error(
            errors,
            entry.get("model") == model and entry.get("execution") == execution,
            f"live config model/execution for {node} must be {model}/{execution}",
        )
    _record_error(
        errors,
        (models.get("legal") or {}).get("provider") == "anthropic"
        and (models.get("critic") or {}).get("provider") == "openai",
        "Legal must use anthropic and Critic must use openai",
    )

    run = config.get("run") or {}
    _record_error(
        errors,
        run.get("run_id") == LIVE_RUN_ID
        and run.get("review_id") == LIVE_RUN_ID
        and run.get("session_id") == LIVE_SESSION_ID,
        "live config must use the distinct Scenario B run/review/session id",
    )
    _record_error(
        errors,
        run.get("run_id") not in {RUN_ID, "run-0627ffc6a2ac"},
        "live run id must be distinct from the offline fixture and Scenario A run",
    )
    _record_error(
        errors,
        run.get("store_path") == LIVE_STORE_PATH
        and run.get("clarification_db") == LIVE_CLARIFICATION_DB
        and run.get("private_run_store") is True,
        "live config must use its own Scenario B store and clarification database",
    )

    inputs = config.get("approved_inputs") or {}
    _record_error(
        errors,
        inputs.get("blueprint_sha256") == blueprint_fixture.get("sha256")
        and inputs.get("blueprint_id") == blueprint_fixture.get("id")
        and inputs.get("blueprint_version") == blueprint_fixture.get("version"),
        "live config must bind the approved Blueprint identity and SHA-256",
    )
    _record_error(
        errors,
        inputs.get("semantic_support_matrix") == "semantic-support-matrix.json"
        and inputs.get("business_brief") == "business-brief.json"
        and inputs.get("commercial_terms") == "commercial-terms.json"
        and inputs.get("evidence_manifest") == "synthetic-evidence-sources.json",
        "live config must reference the approved business brief, commercial terms and evidence",
    )
    expected_outline = [
        {"number": str(clause["number"]), "heading": str(clause["heading"])}
        for clause in (semantic_matrix.get("clauses") or [])
    ]
    _record_error(
        errors,
        inputs.get("clause_outline") == expected_outline,
        "live config clause outline must match the approved semantic template",
    )

    rules = config.get("generation_rules") or {}
    _record_error(
        errors,
        rules.get("independent_of_reference_sow") is True
        and rules.get("reference_sow_is_not_required_answer") is True
        and rules.get("no_expected_positive_verdict_to_critic") is True
        and rules.get("no_mock_conclusion_to_critic") is True
        and rules.get("no_artificial_m5_defect") is True,
        "live generation must be independent of the offline reference SOW and mock verdict",
    )
    _record_error(
        errors,
        rules.get("semantic_verification_version")
        == semantic_matrix.get("semantic_verification_version"),
        "live generation semantic version must match the support matrix",
    )
    parameters = rules.get("commercial_parameters") or {}
    liability = commercial.get("liability") or {}
    termination = commercial.get("termination_reconciliation") or {}
    _record_error(
        errors,
        parameters.get("total_value_usd") == commercial.get("total_value_usd")
        and parameters.get("payment_count") == commercial.get("payment_count")
        and parameters.get("warranty_days") == commercial.get("warranty_days")
        and parameters.get("hypercare_days") == commercial.get("hypercare_days")
        and parameters.get("liability_cap_usd") == liability.get("general_cap_usd")
        and parameters.get("liability_increased_aggregate_cap_usd")
        == liability.get("increased_aggregate_cap_usd")
        and parameters.get("liability_total_limited_liability_cap_usd")
        == liability.get("total_limited_liability_cap_usd")
        and parameters.get("liability_caps_additive") == liability.get("caps_additive")
        and parameters.get("p1_mobilisation_fee_usd")
        == (termination.get("p1") or {}).get("amount_usd")
        and parameters.get("maximum_aggregate_earned_usd")
        == termination.get("maximum_aggregate_earned_usd")
        and parameters.get("retention") == commercial.get("retention")
        and parameters.get("precedence") == commercial.get("precedence"),
        "live config commercial parameters must match the approved terms",
    )

    excluded = set(config.get("excluded_from_generator_and_critic") or [])
    for required_exclusion in (
        "sow-revision-1-parent.json",
        "sow-revision-2-candidate.json",
        "expected-audit-acceptance-trail.json",
        "approval-binding-fixture.json",
        "offline mock audit",
    ):
        _record_error(
            errors,
            required_exclusion in excluded,
            f"live config must exclude {required_exclusion!r} from generator and Critic",
        )

    allowance = config.get("allowance") or {}
    if phase519_effective:
        _record_error(
            errors,
            allowance.get("full_generations") == 0
            and allowance.get("initial_full_audits") == 0
            and allowance.get("targeted_repair_cycles") == 0
            and allowance.get("additional_full_audits") == 0
            and allowance.get("second_full_regeneration_allowed") is False
            and allowance.get("retries_authorised") == 0
            and allowance.get("legal_calls_authorised") == 0
            and allowance.get("critic_audits_authorised") == PHASE519_CRITIC_CALLS
            and allowance.get("primary_critic_audits") == PHASE519_PRIMARY_AUDITS
            and allowance.get("diagnostic_critic_audits")
            == PHASE519_DIAGNOSTIC_AUDITS,
            "effective live config allowance must authorise only the three Phase 5.19 Critic audits",
        )
        _record_error(
            errors,
            allowance.get("additional_audits_after_this_phase") == 0
            and allowance.get("full_regenerations_authorised") == 0
            and allowance.get("token_limit_increases_authorised") == 0,
            "effective live config must not authorise further audits, regeneration or token increases",
        )
    else:
        _record_error(
            errors,
            allowance.get("full_generations") == 1
            and allowance.get("initial_full_audits") == 1
            and allowance.get("targeted_repair_cycles") == 2
            and allowance.get("additional_full_audits") == 2
            and allowance.get("second_full_regeneration_allowed") is False,
            "live config allowance must match the authorised Phase 5.12C limits",
        )
    guards = config.get("guards") or {}
    _record_error(
        errors,
        guards.get("external_jira_notion_writes") == 0
        and guards.get("mock_audit_not_accepted") is True
        and guards.get("human_approval_not_automatic") is True
        and guards.get("publication_not_allowed") is True
        and guards.get("pre_call_budget_guard_required") is True,
        "live config guards must forbid writes and preserve the approval/publication gates",
    )

    dry_run = config.get("dry_run_tool_plan") or {}
    plan_counts = test_plan.get("counts") or {}
    _record_error(
        errors,
        dry_run.get("environment") == "TEST_ONLY"
        and dry_run.get("dry_run") is True
        and dry_run.get("live_execution_allowed") is False
        and dry_run.get("planned_calls") == len((test_plan.get("plan") or {}).get("calls") or [])
        and dry_run.get("planned_counts") == plan_counts
        and test_plan.get("external_calls_executed") == 0,
        "live config dry-run Jira/Notion plan must match the TEST ONLY fixture and make no calls",
    )
    return errors


def _milestone_references(text: str) -> set[str]:
    import re

    return {f"M{match.group(1)}" for match in re.finditer(r"\bM(\d+)\b", str(text or ""))}


# --------------------------------------------------------------------------------------
# Synthetic evidence and confirmations
# --------------------------------------------------------------------------------------


def validate_evidence_manifest(manifest: dict[str, Any], base_dir: str | Path) -> list[str]:
    base = Path(base_dir).resolve()
    errors: list[str] = []
    _record_error(errors, manifest.get("synthetic") is True, "evidence manifest must be synthetic")
    _record_error(
        errors,
        manifest.get("synthetic_marker") == SYNTHETIC_MARKER,
        "evidence manifest must carry the exact synthetic marker",
    )
    _record_error(
        errors,
        set(manifest.get("required_roles") or []) == set(REQUIRED_CONFIRMATION_ROLES),
        "evidence manifest required_roles must match Scenario B confirmations",
    )
    _record_error(
        errors,
        set(manifest.get("support_roles") or []) == set(EVIDENCE_SUPPORT_ROLES),
        "evidence manifest support_roles must match the Scenario B support roles",
    )
    sources = manifest.get("sources") or []
    _record_error(
        errors,
        len(sources) >= len(REQUIRED_CONFIRMATION_ROLES),
        "evidence manifest needs at least the five confirmation sources",
    )
    source_ids: set[str] = set()
    chunk_ids: set[str] = set()
    roles: set[str] = set()
    for source in sources:
        sid = str(source.get("id") or "")
        role = str(source.get("role") or "")
        roles.add(role)
        _record_error(errors, bool(sid), "every evidence source needs an id")
        _record_error(errors, sid not in source_ids, f"duplicate evidence source id: {sid!r}")
        source_ids.add(sid)
        has_confirmation = role in REQUIRED_CONFIRMATION_ROLES
        _record_error(
            errors,
            bool(source.get("confirmation_id")) == has_confirmation,
            f"source {sid!r} confirmation_id presence must match its confirmation role",
        )
        _record_error(
            errors,
            bool(source.get("evidence_only")) is (not has_confirmation),
            f"source {sid!r} evidence_only flag must match its role",
        )
        _record_error(
            errors,
            source.get("synthetic") is True
            and source.get("source_type") == "synthetic_test_fixture",
            f"source {sid!r} must be marked as a synthetic test fixture",
        )
        _record_error(
            errors,
            source.get("is_real_legal_source") is False
            and source.get("is_real_legal_opinion") is False,
            f"source {sid!r} must not be a real legal source or opinion",
        )
        digest = str(source.get("sha256") or "")
        path = (base / str(source.get("file") or "")).resolve()
        _record_error(
            errors,
            path.is_relative_to(base) and path.is_file(),
            f"source {sid!r} file must exist inside the Scenario B fixture directory",
        )
        if not path.is_relative_to(base) or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        _record_error(
            errors,
            len(digest) == 64,
            f"source {sid!r} sha256 must be 64 characters",
        )
        _record_error(
            errors,
            digest == _sha256_text(text),
            f"source {sid!r} sha256 does not match its file",
        )
        _record_error(
            errors,
            text.lstrip().startswith(SYNTHETIC_MARKER),
            f"source {sid!r} file must start with the synthetic marker",
        )
        for chunk_id in source.get("chunk_ids") or []:
            _record_error(
                errors,
                chunk_id not in chunk_ids,
                f"duplicate evidence chunk id: {chunk_id!r}",
            )
            chunk_ids.add(chunk_id)
            _record_error(
                errors,
                chunk_id in text,
                f"chunk {chunk_id!r} must appear in source {sid!r}",
            )
    expected_roles = set(REQUIRED_CONFIRMATION_ROLES) | set(EVIDENCE_SUPPORT_ROLES)
    _record_error(
        errors,
        roles == expected_roles,
        f"evidence sources must cover the required and support roles; got {sorted(roles)}",
    )
    return errors


def validate_confirmations(confirmations: dict[str, Any], manifest: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    _record_error(errors, confirmations.get("synthetic") is True, "confirmations must be synthetic")
    _record_error(
        errors,
        confirmations.get("synthetic_marker") == SYNTHETIC_MARKER,
        "confirmations must carry the exact synthetic marker",
    )
    _record_error(
        errors,
        set(confirmations.get("required_roles") or []) == set(REQUIRED_CONFIRMATION_ROLES),
        "confirmation required_roles must match Scenario B",
    )
    source_by_id = {source.get("id"): source for source in manifest.get("sources") or []}
    records = confirmations.get("confirmations") or []
    _record_error(errors, len(records) == 5, "Scenario B needs five synthetic confirmations")
    seen_ids: set[str] = set()
    seen_roles: set[str] = set()
    for item in records:
        cid = str(item.get("id") or "")
        role = str(item.get("role") or "")
        _record_error(errors, bool(cid), "every confirmation needs an id")
        _record_error(errors, cid not in seen_ids, f"duplicate confirmation id: {cid!r}")
        seen_ids.add(cid)
        seen_roles.add(role)
        _record_error(
            errors,
            bool(item.get("confirmation_date")),
            f"confirmation {cid!r} needs a date",
        )
        _record_error(
            errors,
            bool(item.get("statement")),
            f"confirmation {cid!r} needs a statement",
        )
        _record_error(
            errors,
            item.get("synthetic") is True and item.get("fixture_only") is True,
            f"confirmation {cid!r} must be explicitly synthetic and fixture-only",
        )
        _record_error(
            errors,
            item.get("is_real_legal_opinion") is False
            and item.get("is_real_approval") is False
            and item.get("usable_as_real_confirmation") is False,
            f"confirmation {cid!r} must be unusable as a real opinion or approval",
        )
        _record_error(
            errors,
            item.get("status") == SYNTHETIC_MARKER,
            f"confirmation {cid!r} status must be the exact synthetic marker",
        )
        _record_error(
            errors,
            item.get("label") == SYNTHETIC_MARKER,
            f"confirmation {cid!r} label must be the exact synthetic marker",
        )
        _record_error(
            errors,
            "SYNTHETIC" in str(item.get("confirming_party") or "").upper(),
            f"confirmation {cid!r} must name a synthetic test persona",
        )
        _record_error(
            errors,
            str(item.get("status") or "").upper() not in {"APPROVED", "SIGNED", "EXECUTED"},
            f"confirmation {cid!r} must not have a real approval status",
        )
        source_ids = item.get("source_evidence_ids") or []
        _record_error(
            errors,
            bool(source_ids),
            f"confirmation {cid!r} needs source evidence provenance",
        )
        for source_id in source_ids:
            source = source_by_id.get(source_id)
            _record_error(
                errors,
                source is not None,
                f"confirmation {cid!r} references unknown source {source_id!r}",
            )
            if source is not None:
                _record_error(
                    errors,
                    source.get("role") == role,
                    f"confirmation {cid!r} role does not match source {source_id!r}",
                )
                _record_error(
                    errors,
                    source.get("confirmation_id") == cid,
                    f"confirmation {cid!r} does not match source {source_id!r}",
                )
                chunks = set(source.get("chunk_ids") or [])
                used_chunks = set(item.get("evidence_chunk_ids") or [])
                _record_error(
                    errors,
                    used_chunks and used_chunks <= chunks,
                    f"confirmation {cid!r} must reference only chunks of source {source_id!r}",
                )
    _record_error(
        errors,
        seen_roles == set(REQUIRED_CONFIRMATION_ROLES),
        f"confirmations must cover required roles; got {sorted(seen_roles)}",
    )
    manifest_confirmation_ids = {
        source.get("confirmation_id")
        for source in manifest.get("sources") or []
        if source.get("confirmation_id")
    }
    _record_error(
        errors,
        seen_ids == manifest_confirmation_ids,
        "confirmation ids must match the evidence manifest",
    )
    return errors


def _sha256_text(text: str) -> str:
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def validate_synthetic_evidence(
    manifest: dict[str, Any], confirmations: dict[str, Any], base_dir: str | Path
) -> list[str]:
    return validate_evidence_manifest(manifest, base_dir) + validate_confirmations(
        confirmations, manifest
    )


def validate_semantic_support(
    document: dict[str, Any],
    matrix: dict[str, Any],
    manifest: dict[str, Any],
) -> list[str]:
    """Reject citations that exist but are substantively irrelevant to the claim.

    ``compute_grounding`` is intentionally unchanged: it only checks that a cited id exists in
    the retrieved evidence. This verifier is a separate semantic pass. For every material claim
    in the support matrix, at least one clause citation must come from the claim's supporting
    chunks, and every citation in the clause must be allowed support for that clause.
    """
    errors: list[str] = []
    known_chunks = {
        chunk_id
        for source in manifest.get("sources") or []
        for chunk_id in source.get("chunk_ids") or []
    }
    clauses = {str(clause.get("number")): clause for clause in document.get("clauses") or []}
    matrix_clauses = {
        str(entry.get("number")): entry for entry in matrix.get("clauses") or []
    }
    for number, entry in matrix_clauses.items():
        claims = entry.get("claims") or []
        if not claims:
            errors.append(f"semantic matrix clause {number} has no material claims")
            continue
        clause = clauses.get(number)
        if clause is None:
            errors.append(f"semantic matrix clause {number} is missing from the SOW")
            continue
        if str(clause.get("heading") or "") != str(entry.get("heading") or ""):
            errors.append(
                f"SOW clause {number} heading {clause.get('heading')!r} does not match the "
                f"approved semantic matrix heading {entry.get('heading')!r}"
            )
        citations = [str(citation) for citation in clause.get("citations") or []]
        allowed: set[str] = set()
        for claim in claims:
            support = [str(item) for item in claim.get("supporting_chunk_ids") or []]
            claim_id = str(claim.get("claim_id") or "?")
            unknown = sorted(set(support) - known_chunks)
            if unknown:
                errors.append(
                    f"semantic claim {claim_id} references unknown evidence chunks: {unknown}"
                )
            if not support:
                errors.append(f"semantic claim {claim_id} has no supporting evidence chunk")
                continue
            allowed.update(support)
            if not set(citations) & set(support):
                errors.append(
                    f"clause {number} has no citation supporting material claim {claim_id}: "
                    f"candidate citations={citations}, supporting={support}"
                )
        irrelevant = sorted(citation for citation in citations if citation not in allowed)
        if irrelevant:
            errors.append(
                f"clause {number} cites existing but substantively irrelevant evidence "
                f"{irrelevant}; allowed support={sorted(allowed)}"
            )
    for number in sorted(set(clauses) - set(matrix_clauses)):
        errors.append(f"SOW clause {number} has no semantic support entry")
    return errors


def semantic_verification_report(
    document: dict[str, Any],
    matrix: dict[str, Any],
    manifest: dict[str, Any],
) -> dict[str, Any]:
    """Return a separate, auditable semantic-verification result.

    ``grounding_ratio`` is computed by the unchanged ``compute_grounding``; it is reported
    separately and is never substituted for semantic relevance.
    """
    errors = validate_semantic_support(document, matrix, manifest)
    clauses = {str(clause.get("number")): clause for clause in document.get("clauses") or []}
    claims = list(matrix.get("claims") or [])
    known_chunks = {
        chunk_id
        for source in manifest.get("sources") or []
        for chunk_id in source.get("chunk_ids") or []
    }
    verified = 0
    for claim in claims:
        support = [str(item) for item in claim.get("supporting_chunk_ids") or []]
        clause = clauses.get(str(claim.get("clause_number")))
        citations = [str(citation) for citation in (clause or {}).get("citations") or []]
        if support and set(citations) & set(support) and set(support) <= known_chunks:
            verified += 1
    try:
        grounding_ratio = compute_grounding(SOWDocument.model_validate(document)).ratio
    except Exception:
        grounding_ratio = None
    return {
        "ok": not errors,
        "errors": errors,
        "semantic_verification_version": matrix.get("semantic_verification_version"),
        "grounding_formula": "compute_grounding (unchanged)",
        "grounding_ratio": grounding_ratio,
        "claims": len(claims),
        "claims_verified": verified,
        "citation_count": sum(
            len(clause.get("citations") or []) for clause in document.get("clauses") or []
        ),
        "known_evidence_chunks": len(known_chunks),
    }


def scenario_b_consistency_findings(
    document: dict[str, Any],
    commercial: dict[str, Any],
    *,
    blueprint_fixture: dict[str, Any] | None = None,
    manifest: dict[str, Any] | None = None,
    pdf_text: str | None = None,
) -> list[dict[str, str]]:
    """Deterministic B2/B3/B4/B7/B8/B9/B10-B12 checks for a Scenario B SOW.

    The commercial parameters are the source of truth.  Requirements are checked by their
    structured meaning (amount, object, polarity, event ordering) rather than by one exact
    wording, so semantically equivalent drafting is accepted while wrong amounts, meaning
    inversions, contradictions and missing obligations are reported.  These are hard
    consistency findings, not soft warnings.
    """
    return [
        {
            "category": FindingCategory.COMMERCIAL_RISK.value,
            "severity": Severity.HIGH.value,
            "location": finding["location"],
            "description": finding["description"],
            "remediation": finding["remediation"],
        }
        for finding in _structured_consistency_findings(
            document,
            commercial,
            blueprint_fixture=blueprint_fixture,
            manifest=manifest,
            pdf_text=pdf_text,
        )
    ]


def scenario_b_consistency_report(
    document: dict[str, Any], commercial: dict[str, Any]
) -> dict[str, Any]:
    findings = scenario_b_consistency_findings(document, commercial)
    return {
        "ok": not findings,
        "findings": findings,
        "checks": list(SCENARIO_B_CONSISTENCY_CHECKS),
    }


# --------------------------------------------------------------------------------------
# SOW / commercial / PDF validation
# --------------------------------------------------------------------------------------


def validate_sow_artifact(
    artifact: dict[str, Any],
    *,
    blueprint_payload: dict[str, Any],
    commercial: dict[str, Any],
    manifest: dict[str, Any],
    expected_revision_number: int,
    semantic_matrix: dict[str, Any] | None = None,
) -> list[str]:
    errors: list[str] = []
    _record_error(errors, artifact.get("synthetic") is True, "SOW artifact must be synthetic")
    _record_error(
        errors,
        artifact.get("revision_number") == expected_revision_number,
        f"SOW artifact revision_number must be {expected_revision_number}",
    )
    try:
        document = SOWDocument.model_validate(artifact.get("document") or {})
    except Exception as exc:
        errors.append(f"SOW document is invalid: {_pydantic_errors(exc)}")
        return errors
    _record_error(
        errors,
        document.revision == expected_revision_number - 1,
        f"document.revision must be {expected_revision_number - 1} (record number is revision field + 1)",
    )
    _record_error(errors, document.jurisdiction.value == "EU", "SOW jurisdiction must be EU")
    _record_error(
        errors,
        abs(float(document.total_value_usd or 0) - float(commercial["total_value_usd"])) <= 0.01,
        "SOW total value must match the commercial terms",
    )
    _record_error(
        errors,
        document.governing_law == commercial["governing_law"],
        "SOW governing law must match the commercial terms",
    )
    for field in (
        "acceptance_process",
        "change_control",
        "termination",
        "data_protection",
        "intellectual_property",
    ):
        _record_error(errors, bool(getattr(document, field)), f"SOW {field} must be populated")
    evidence_ids = {
        chunk_id
        for source in manifest.get("sources") or []
        for chunk_id in source.get("chunk_ids") or []
    }
    _record_error(
        errors,
        set(document.retrieved_evidence_ids) == evidence_ids,
        "retrieved_evidence_ids must be exactly the synthetic evidence chunks",
    )
    citations = {citation for clause in document.clauses for citation in clause.citations}
    unknown = sorted(citations - evidence_ids)
    _record_error(errors, not unknown, f"SOW cites unknown evidence ids: {unknown}")
    for clause in document.clauses:
        _record_error(
            errors,
            bool(clause.citations),
            f"SOW clause {clause.number} must cite synthetic evidence",
        )
    grounding = compute_grounding(document)
    _record_error(
        errors,
        grounding.ratio == 1.0 and not grounding.unsupported,
        (
            "every substantive SOW clause must be grounded in synthetic evidence; "
            f"ratio={grounding.ratio}, unsupported={grounding.unsupported}"
        ),
    )
    schedule_ids = attached_schedule_ids(document.model_dump(mode="json"))
    _record_error(
        errors,
        "Schedule 1" in schedule_ids,
        "SOW must attach Schedule 1 (Delivery Blueprint)",
    )
    _record_error(
        errors,
        "Schedule 2" in schedule_ids,
        "SOW must attach Schedule 2 (Commercial Terms)",
    )
    missing = missing_schedules(document.model_dump(mode="json"))
    _record_error(errors, not missing, f"SOW references unattached schedules: {missing}")
    contradictions = commercial_contradictions(document.model_dump(mode="json"))
    _record_error(
        errors,
        not contradictions,
        f"SOW has commercial contradictions: {contradictions}",
    )
    _record_error(
        errors,
        SYNTHETIC_MARKER in " ".join(document.compliance_notes),
        "SOW compliance notes must carry the exact synthetic marker",
    )
    _record_error(
        errors,
        document.revision == 1 or any(clause.locked for clause in document.clauses),
        "SOW parent must contain protected (locked) clauses",
    )
    _record_error(
        errors,
        "SOWB-BLUEPRINT-001" in document.title
        or "SOWB-BLUEPRINT-001" in " ".join(clause.body for clause in document.clauses),
        "SOW must reference the fixed Blueprint",
    )
    if semantic_matrix is not None:
        errors.extend(
            validate_semantic_support(
                document.model_dump(mode="json"), semantic_matrix, manifest
            )
        )
    errors.extend(
        f"SOW consistency: {finding['description']}"
        for finding in scenario_b_consistency_findings(
            document.model_dump(mode="json"), commercial
        )
    )
    return errors


def _validate_sow_against_commercial(
    document: SOWDocument, commercial: dict[str, Any]
) -> list[str]:
    errors: list[str] = []
    expected = commercial.get("payments") or []
    actual = document.payment_schedule
    _record_error(
        errors,
        len(actual) == len(expected),
        "SOW payment schedule count must match commercial terms",
    )
    for index, (left, right) in enumerate(zip(actual, expected, strict=False), start=1):
        _record_error(
            errors,
            left.name == right.get("name"),
            f"SOW payment {index} name differs from commercial terms",
        )
        _record_error(
            errors,
            left.trigger == right.get("trigger"),
            f"SOW payment {index} trigger differs from commercial terms",
        )
        _record_error(
            errors,
            abs(left.percentage - float(right.get("percentage") or 0.0)) <= 0.01,
            f"SOW payment {index} percentage differs from commercial terms",
        )
        _record_error(
            errors,
            left.amount_usd is not None
            and abs(left.amount_usd - float(right.get("amount_usd") or 0.0)) <= 0.01,
            f"SOW payment {index} amount differs from commercial terms",
        )
    return errors


# --------------------------------------------------------------------------------------
# Existing deterministic checks and PDF consistency
# --------------------------------------------------------------------------------------


def _run_deterministic_checks(
    document: dict[str, Any], blueprint_payload: dict[str, Any]
) -> tuple[list[dict[str, Any]], list[CriticFinding], list[str]]:
    """Run the same two mandatory deterministic checks as the Critic node."""
    records: list[dict[str, Any]] = []
    findings: list[CriticFinding] = []
    errors: list[str] = []
    checks = (
        (
            "blueprint_conformance",
            lambda: check_blueprint_conformance(document, blueprint_payload),
        ),
        (
            "schedule_completeness",
            lambda: schedule_completeness_findings(document),
        ),
    )
    for name, callback in checks:
        record: dict[str, Any] = {
            "name": name,
            "status": "completed",
            "findings": [],
            "added": 0,
            "error": "",
        }
        try:
            raw_findings = list(callback())
        except Exception as exc:
            record["status"] = "error"
            record["error"] = f"{type(exc).__name__}: {exc}"
            errors.append(f"{name}: {record['error']}")
            records.append(record)
            continue
        for item in raw_findings:
            try:
                category = FindingCategory(item["category"])
                severity = Severity(item["severity"])
            except Exception as exc:
                record["status"] = "error"
                record["error"] = (
                    f"{name} emitted an invalid category/severity for "
                    f"{item.get('location')!r}: {exc}"
                )
                errors.append(f"{name}: {record['error']}")
                records.append(record)
                break
            critic_finding = CriticFinding(
                category=category,
                severity=severity,
                location=str(item["location"]),
                description=str(item["description"]),
                evidence="Deterministic check against the approved Blueprint.",
                remediation=str(item["remediation"]),
            )
            findings.append(critic_finding)
            record["findings"].append(
                {
                    "category": category.value,
                    "severity": severity.value,
                    "location": critic_finding.location,
                    "description": critic_finding.description,
                    "remediation": critic_finding.remediation,
                }
            )
            record["added"] += 1
        records.append(record)
    return records, findings, errors


def deterministic_checks(
    document: dict[str, Any], blueprint_payload: dict[str, Any]
) -> dict[str, Any]:
    """Return a serialisable summary of the existing deterministic document checks."""
    records, findings, errors = _run_deterministic_checks(document, blueprint_payload)
    try:
        grounding_ratio = compute_grounding(SOWDocument.model_validate(document)).ratio
    except Exception:
        grounding_ratio = None
    return {
        "blueprint_conformance": next(
            record for record in records if record["name"] == "blueprint_conformance"
        ),
        "schedule_completeness": next(
            record for record in records if record["name"] == "schedule_completeness"
        ),
        "findings_count": len(findings),
        "errors": errors,
        "commercial_contradictions": commercial_contradictions(document),
        "attached_schedules": attached_schedule_ids(document),
        "missing_schedules": missing_schedules(document),
        "grounding_ratio": grounding_ratio,
    }


def validate_pdf_consistency(document: dict[str, Any]) -> dict[str, Any]:
    """Render the fixture SOW to a temporary PDF and run the existing PDF consistency check."""
    try:
        from pypdf import PdfReader

        from ..export.sow_pdf import render_sow_pdf

        with tempfile.TemporaryDirectory(prefix="scenario-b-") as temporary:
            path = Path(temporary) / "scenario-b.pdf"
            render_sow_pdf(SOWDocument.model_validate(document), path)
            reader = PdfReader(str(path))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        return verify_pdf_consistency(document, text, require_all_schedules=False)
    except Exception as exc:
        return {
            "ok": False,
            "checks": [],
            "error": f"{type(exc).__name__}: {exc}",
        }


# --------------------------------------------------------------------------------------
# Scripted offline mock audit and Candidate Acceptance
# --------------------------------------------------------------------------------------


def mock_critic_audit(
    document: dict[str, Any],
    blueprint_payload: dict[str, Any],
    *,
    audit_id: str,
    run_id: str = RUN_ID,
    snapshot_hash: str = "",
) -> dict[str, Any]:
    """Build a labelled, deterministic mock audit using the real status rules.

    The raw scripted judge always claims a clean pass.  The real deterministic checks then run
    and can add findings, and the real ``score_from_findings`` / status functions determine the
    final result.  This deliberately shows that the scripted permission cannot override the
    deterministic rules; it is not a bypass.
    """
    sow = SOWDocument.model_validate(document)
    grounding = compute_grounding(sow)
    records, findings, errors = _run_deterministic_checks(
        sow.model_dump(mode="json"), blueprint_payload
    )
    raw_summary = (
        f"{MOCK_AUDIT_LABEL}: raw scripted judge returned passed=true with zero findings. "
        "No provider call was made."
    )
    if findings:
        summary = (
            f"{raw_summary} Deterministic checks added {len(findings)} finding(s); final "
            "offline verdict is FAIL."
        )
    else:
        summary = (
            f"{raw_summary} Deterministic checks added no findings; final offline verdict is "
            "PASS in this mock only. A real Critic audit is still required."
        )
    report = CritiqueReport(
        passed=True,
        quality_score=RAW_SCRIPTED_JUDGE_SCORE,
        hallucination_score=0.0,
        grounding_ratio=grounding.ratio,
        summary=summary,
        findings=findings,
        measured_grounding=grounding.ratio,
        judge_grounding_estimate=RAW_SCRIPTED_JUDGE_SCORE,
        checked_clauses=len(grounding.considered),
    )
    report.raw_quality_score = RAW_SCRIPTED_JUDGE_SCORE
    report.quality_score = score_from_findings(report)
    report.passed = (
        not errors
        and not report.findings
        and not report.blocking_findings
        and report.quality_score >= QUALITY_PASS_THRESHOLD
    )
    if errors:
        status = AuditStatus.ERROR
        status_reason = "mandatory deterministic audit check(s) failed: " + "; ".join(errors)
    elif report.passed:
        status = AuditStatus.PASS
        status_reason = "all mandatory checks completed; agreed thresholds met; no active findings"
    else:
        status = AuditStatus.FAIL
        status_reason = (
            "all mandatory checks completed; active findings remain"
            if report.findings
            else "all mandatory checks completed but the document-quality verdict failed"
        )
    identifiers = {
        "run_id": run_id,
        "session_id": run_id,
        "revision": int(document.get("revision") or 0) + 1,
        "audit_id": audit_id,
        "snapshot_hash": snapshot_hash,
        "model": "offline-scripted-mock-critic",
        "provider": "offline-scripted",
        "configured_provider": "mock",
        "used_provider": "offline-scripted",
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "cost_usd": 0.0,
    }
    calibration = {
        "judge_findings": 0,
        "judge_blocking": 0,
        "judge_quality_score": RAW_SCRIPTED_JUDGE_SCORE,
        "judge_grounding_estimate": RAW_SCRIPTED_JUDGE_SCORE,
        "findings_after_calibration": len(findings),
        "blocking_after_calibration": len(report.blocking_findings),
        "dismissed": 0,
        "measured_grounding": grounding.ratio,
        "final_findings": len(report.findings),
        "final_blocking": len(report.blocking_findings),
        "final_quality_score": report.quality_score,
        "verdict_before_status_gate": report.passed,
        "severity_rules_version": "scenario-b-offline-mock",
        "source": "offline_scripted_mock_critic",
        "mock": True,
    }
    raw_structured_response = {
        "passed": True,
        "quality_score": RAW_SCRIPTED_JUDGE_SCORE,
        "summary": raw_summary,
        "findings": [],
        "mock": True,
        "mock_label": MOCK_AUDIT_LABEL,
    }
    audit_trace = {
        "mock": True,
        "mock_label": MOCK_AUDIT_LABEL,
        "audit_mode": "offline_scripted_mock_critic",
        "note": (
            "Offline demonstration only. This is not a provider call, not a real Critic "
            "verdict, and not persisted to a production run store by this module."
        ),
        "provider_calls": 0,
        "paid_llm_calls": 0,
        "network_calls": 0,
        "raw_structured_response": raw_structured_response,
        "normalization": {"changed": 0, "error": "", "moved_locations": []},
        "calibration": calibration,
        "deterministic_checks": records,
        "mandatory_checks_complete": not errors,
        "errors": errors,
        "identifiers": identifiers,
    }
    report.audit_status = status.value
    report.audit_status_reason = status_reason
    report.audit_error = "; ".join(errors)
    report.findings_complete = not errors
    report.audit_identifiers = identifiers
    report.audit_trace = audit_trace
    payload = report.model_dump(mode="json")
    layers = verdict_layers_of(payload)
    payload["raw_audit_verdict"] = layers["raw"]
    payload["calibration_record"] = layers["calibration"]
    payload["final_audit_verdict"] = layers["final"]
    payload.update(unified_audit_status(payload))
    return payload


def locked_terms_intact(parent: dict[str, Any], candidate: dict[str, Any]) -> bool:
    parent_locked = {
        str(clause.get("number")): str(clause.get("body") or "")
        for clause in parent.get("clauses") or []
        if clause.get("locked")
    }
    candidate_by_number = {
        str(clause.get("number")): clause for clause in candidate.get("clauses") or []
    }
    return all(
        candidate_by_number.get(number) is not None
        and str(candidate_by_number[number].get("body") or "") == body
        for number, body in parent_locked.items()
    )


def sow_change_summary(
    parent: dict[str, Any],
    candidate: dict[str, Any],
    *,
    expected_changed_clauses: set[str] | None = None,
    expected_changed_fields: set[str] | None = None,
) -> dict[str, Any]:
    """Describe every content change; used to verify there is no material regression."""
    ignored = {"revision", "generated_at"}
    all_keys = set(parent) | set(candidate)
    changed_fields = sorted(
        key
        for key in all_keys
        if key not in ignored and key != "clauses" and parent.get(key) != candidate.get(key)
    )
    parent_clauses = {str(clause.get("number")): clause for clause in parent.get("clauses") or []}
    candidate_clauses = {
        str(clause.get("number")): clause for clause in candidate.get("clauses") or []
    }
    added_clauses = sorted(set(candidate_clauses) - set(parent_clauses))
    removed_clauses = sorted(set(parent_clauses) - set(candidate_clauses))
    changed_clauses = sorted(
        number
        for number in set(parent_clauses) & set(candidate_clauses)
        if parent_clauses[number] != candidate_clauses[number]
    )
    order_changed = [str(clause.get("number")) for clause in parent.get("clauses") or []] != [
        str(clause.get("number")) for clause in candidate.get("clauses") or []
    ]
    expected = expected_changed_clauses or set()
    unexpected = sorted(set(changed_clauses) - expected)
    expected_fields = expected_changed_fields or set()
    unexpected_fields = sorted(set(changed_fields) - expected_fields)
    material_regression = bool(
        unexpected_fields or added_clauses or removed_clauses or unexpected or order_changed
    )
    return {
        "changed_fields": changed_fields,
        "expected_changed_fields": sorted(expected_fields),
        "unexpected_changed_fields": unexpected_fields,
        "added_clauses": added_clauses,
        "removed_clauses": removed_clauses,
        "changed_clause_numbers": changed_clauses,
        "clause_order_changed": order_changed,
        "expected_changed_clause_numbers": sorted(expected),
        "unexpected_changed_clause_numbers": unexpected,
        "material_regression": material_regression,
        "payment_schedule_identical": parent.get("payment_schedule")
        == candidate.get("payment_schedule"),
        "acceptance_process_identical": parent.get("acceptance_process")
        == candidate.get("acceptance_process"),
        "total_value_identical": parent.get("total_value_usd") == candidate.get("total_value_usd"),
        "schedules_identical": parent.get("schedules") == candidate.get("schedules"),
    }


def _snapshot_view(snapshot: Snapshot) -> dict[str, Any]:
    return {
        "digest": snapshot.digest,
        "short": snapshot.short,
        "version": snapshot.version,
        "audit_id": snapshot.audit_id,
        "plan_hash": snapshot.plan_hash,
        "destinations": list(snapshot.destinations),
    }


def _audit_snapshot(
    document: dict[str, Any],
    blueprint_payload: dict[str, Any],
    *,
    audit_id: str,
) -> Snapshot:
    return Snapshot.build(
        sow=document,
        backlog=blueprint_payload,
        plan={"calls": []},
        destinations=[],
        version=int(document.get("revision") or 0) + 1,
        audit_id=audit_id,
    )


def _approval_snapshot(
    document: dict[str, Any],
    blueprint_payload: dict[str, Any],
    calls: list[dict[str, Any]],
    *,
    audit_id: str = AUDIT_ID,
) -> Snapshot:
    return Snapshot.build(
        sow=document,
        backlog=blueprint_payload,
        plan={"calls": calls},
        destinations=sorted(
            {
                "jira" if str(call.get("tool", "")).startswith("create_jira") else "notion"
                for call in calls
                if str(call.get("tool", "")).startswith(("create_jira", "create_notion"))
            }
        ),
        version=int(document.get("revision") or 0) + 1,
        audit_id=audit_id,
    )


def _candidate_acceptance(
    *,
    parent_audit: dict[str, Any],
    candidate_audit: dict[str, Any],
    parent_document: dict[str, Any],
    candidate_document: dict[str, Any],
    commercial_report: dict[str, Any],
    change_summary: dict[str, Any],
) -> tuple[Any, dict[str, Any], dict[str, Any]]:
    protected_terms_intact = bool(
        commercial_report.get("intact")
        and locked_terms_intact(parent_document, candidate_document)
        and total_value_intact(parent_document, candidate_document)
    )
    fresh_complete = audit_report_is_complete(candidate_audit)
    audit_passed = audit_report_passed(candidate_audit) is True
    decision = evaluate_candidate(
        parent=list(parent_audit.get("findings") or []),
        candidate=list(candidate_audit.get("findings") or []),
        fresh_audit_complete=fresh_complete,
        audit_passed=audit_passed,
        protected_terms_intact=protected_terms_intact,
        material_regression=bool(change_summary.get("material_regression")),
        use_tracking=True,
    )
    acceptance = {
        "accepted": bool(decision.accepted),
        "reason": decision.reason,
        "removed": list(decision.removed),
        "persisting": list(decision.persisting),
        "new_findings": list(decision.new_findings),
        "new_blockers": list(decision.new_blockers),
        "fresh_audit_complete": fresh_complete,
        "audit_passed": audit_passed,
        "protected_terms_intact": protected_terms_intact,
        "material_regression": bool(change_summary.get("material_regression")),
        "commercial_terms_intact": bool(commercial_report.get("intact")),
        "candidate_acceptance_status": "ACCEPTED" if decision.accepted else "REJECTED",
    }
    updated = copy.deepcopy(candidate_audit)
    updated["candidate_acceptance"] = acceptance
    updated["candidate_acceptance_status"] = acceptance["candidate_acceptance_status"]
    updated.update(unified_audit_status(updated))
    return decision, updated, acceptance


def build_expected_trail(scenario: dict[str, Any]) -> dict[str, Any]:
    """Build the deterministic expected revision/audit/acceptance trail from the source fixtures."""
    blueprint_payload = scenario["blueprint"]["blueprint"]
    parent_document = scenario["parent_artifact"]["document"]
    candidate_document = scenario["candidate_artifact"]["document"]
    calls = scenario["test_plan"]["plan"]["calls"]

    parent_snapshot = _audit_snapshot(parent_document, blueprint_payload, audit_id=PARENT_AUDIT_ID)
    candidate_snapshot = _audit_snapshot(candidate_document, blueprint_payload, audit_id=AUDIT_ID)
    approval_snapshot = _approval_snapshot(candidate_document, blueprint_payload, calls)
    parent_audit = mock_critic_audit(
        parent_document,
        blueprint_payload,
        audit_id=PARENT_AUDIT_ID,
        snapshot_hash=parent_snapshot.digest,
    )
    candidate_audit = mock_critic_audit(
        candidate_document,
        blueprint_payload,
        audit_id=AUDIT_ID,
        snapshot_hash=candidate_snapshot.digest,
    )
    commercial_report = commercial_terms_report(parent_document, candidate_document)
    change_summary = sow_change_summary(
        parent_document,
        candidate_document,
        expected_changed_clauses={"3"},
    )
    _decision, candidate_audit, acceptance = _candidate_acceptance(
        parent_audit=parent_audit,
        candidate_audit=candidate_audit,
        parent_document=parent_document,
        candidate_document=candidate_document,
        commercial_report=commercial_report,
        change_summary=change_summary,
    )
    approval_binding = build_approval_binding(scenario)
    trail = {
        "scenario_id": SCENARIO_ID,
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — EXPECTED REVISION / AUDIT / ACCEPTANCE TRAIL — MOCK AUDIT"
        ),
        "synthetic_marker": SYNTHETIC_MARKER,
        "mock_audit": True,
        "mock_audit_label": MOCK_AUDIT_LABEL,
        "mock_disclaimer": (
            "This trail demonstrates the deterministic checks and Candidate Acceptance offline. "
            "The Critic step is a labelled scripted mock, not a real model audit. A real audit "
            "and a real human Workspace approval are still required before any controlled live "
            "generation or external write."
        ),
        "run_id": RUN_ID,
        "review_id": REVIEW_ID,
        "live_llm_calls": 0,
        "paid_llm_calls": 0,
        "network_calls": 0,
        "revisions": [
            {
                "revision_number": 1,
                "document_revision_field": 0,
                "artifact_file": "sow-revision-1-parent.json",
                "document_sha256": canonical_digest(parent_document),
                "audit_time_snapshot": _snapshot_view(parent_snapshot),
                "deterministic_checks": deterministic_checks(parent_document, blueprint_payload),
                "audit": parent_audit,
                "statuses": unified_audit_status(parent_audit),
                "candidate_acceptance": {
                    "status": "NOT_EVALUATED",
                    "reason": "The initial draft is the parent, not a repair candidate.",
                },
            },
            {
                "revision_number": 2,
                "document_revision_field": 1,
                "artifact_file": "sow-revision-2-candidate.json",
                "document_sha256": canonical_digest(candidate_document),
                "audit_time_snapshot": _snapshot_view(candidate_snapshot),
                "approval_time_snapshot": _snapshot_view(approval_snapshot),
                "same_document_at_approval": True,
                "plan_added_at_approval": True,
                "deterministic_checks": deterministic_checks(candidate_document, blueprint_payload),
                "change_summary": change_summary,
                "audit": candidate_audit,
                "statuses": unified_audit_status(candidate_audit),
                "candidate_acceptance": acceptance,
            },
        ],
        "commercial_integrity": commercial_report,
        "approval": approval_binding,
    }
    return trail


def build_approval_binding(scenario: dict[str, Any]) -> dict[str, Any]:
    """Build the expected exact-revision approval binding without recording an approval."""
    blueprint_payload = scenario["blueprint"]["blueprint"]
    candidate_document = scenario["candidate_artifact"]["document"]
    calls = scenario["test_plan"]["plan"]["calls"]
    approval_snapshot = _approval_snapshot(candidate_document, blueprint_payload, calls)
    binding = {
        "scenario_id": SCENARIO_ID,
        "synthetic": True,
        "label": (
            "SYNTHETIC TEST FIXTURE — APPROVAL-BINDING EXPECTATION — NO REAL APPROVAL RECORDED"
        ),
        "synthetic_marker": SYNTHETIC_MARKER,
        "review_id": REVIEW_ID,
        "revision_number": 2,
        "document_revision_field": 1,
        "document_sha256": canonical_digest(candidate_document),
        "snapshot": _snapshot_view(approval_snapshot),
        "approval_revision": approval_snapshot.digest,
        "audit_id": AUDIT_ID,
        "approval_status": "PENDING_REAL_HUMAN_APPROVAL",
        "approval_recorded": False,
        "recorded_approvals": [],
        "real_human_approval_required": True,
        "not_auto_approved": True,
        "binding_rule": (
            "A real reviewer records approval in the Workspace against this exact snapshot "
            "digest. Any edit, plan change, or destination change produces a different digest "
            "and makes the approval stale. A passing audit alone does not approve or publish."
        ),
        "workspace_flow": {
            "author_cannot_approve": True,
            "review_decisions_required_for_remaining_findings": True,
            "approval_ledger": "not written by this fixture",
            "provisioning_confirmation": (
                "A separate explicit confirmation bound to the same revision is required before "
                "any external write."
            ),
        },
        "test_only_simulation": (
            "Tests may use temporary SQLite ledgers and a synthetic test reviewer to demonstrate "
            "the flow. No production store is written and no real human decision is fabricated."
        ),
        "expected_after_real_workspace_approval": {
            "human_approval_status": "APPROVED",
            "review_outstanding": 0,
            "publication_eligibility": "ELIGIBLE",
        },
    }
    return binding


def build_derived_fixtures(scenario: dict[str, Any]) -> dict[str, str]:
    return {
        "expected-audit-acceptance-trail.json": dump_json(build_expected_trail(scenario)),
        "approval-binding-fixture.json": dump_json(build_approval_binding(scenario)),
    }


def build_derived_fixture_files(
    root: str | Path | None = None,
) -> dict[str, str]:
    scenario = load_source_scenario_b(root)
    return build_derived_fixtures(scenario)


# --------------------------------------------------------------------------------------
# Jira / Notion dry-run plan: test-environment guardrails and payload validation
# --------------------------------------------------------------------------------------


_TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "create_jira_project_workspace": CREATE_JIRA_PROJECT_PARAMS,
    "create_jira_issue": CREATE_JIRA_ISSUE_PARAMS,
    "create_notion_page": CREATE_NOTION_PAGE_PARAMS,
}


def _validate_tool_arguments(tool: str, arguments: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    schema = _TOOL_SCHEMAS.get(tool)
    if schema is None:
        return [f"unknown tool {tool!r} in the Scenario B test plan"]
    required = list(schema.get("required") or [])
    missing = sorted(set(required) - set(arguments))
    extra = sorted(set(arguments) - set(schema.get("properties") or {}))
    if missing:
        errors.append(f"{tool} is missing required arguments: {missing}")
    if extra:
        errors.append(f"{tool} has arguments outside its published schema: {extra}")
    return errors


def validate_jira_notion_plan(
    plan_fixture: dict[str, Any], blueprint_payload: dict[str, Any]
) -> list[str]:
    errors: list[str] = []
    _record_error(errors, plan_fixture.get("synthetic") is True, "test plan must be synthetic")
    _record_error(
        errors,
        plan_fixture.get("synthetic_marker") == SYNTHETIC_MARKER,
        "test plan must carry the exact synthetic marker",
    )
    _record_error(
        errors,
        plan_fixture.get("environment") == "TEST_ONLY",
        "test plan environment must be TEST_ONLY",
    )
    _record_error(errors, plan_fixture.get("dry_run") is True, "test plan must be dry-run")
    _record_error(
        errors,
        plan_fixture.get("live_execution_allowed") is False,
        "live execution must be disabled in the fixture",
    )
    _record_error(
        errors,
        plan_fixture.get("external_calls_executed") == 0,
        "test plan must record zero external calls",
    )
    _record_error(
        errors,
        plan_fixture.get("owner_authorisation_required") is True,
        "a later owner authorisation must be required",
    )
    _record_error(
        errors,
        set(plan_fixture.get("destinations") or []) == {"jira", "notion"},
        "test plan destinations must be jira and notion",
    )
    target = plan_fixture.get("target") or {}
    _record_error(
        errors,
        target.get("credentials_used") is False,
        "the dry-run fixture must not use credentials",
    )
    _record_error(
        errors,
        str(target.get("note") or "").lower().find("no network") >= 0
        or "no network" in str(target.get("note") or "").lower(),
        "the test target must state that no network call is made",
    )
    try:
        plan = ToolCallPlan.model_validate(plan_fixture.get("plan") or {})
    except Exception as exc:
        errors.append(f"plan is not a valid ToolCallPlan: {_pydantic_errors(exc)}")
        return errors
    allowed_tools = set(_TOOL_SCHEMAS)
    unknown_tools = sorted({call.tool for call in plan.calls} - allowed_tools)
    _record_error(errors, not unknown_tools, f"plan contains unknown tools: {unknown_tools}")
    for call in plan.calls:
        errors.extend(_validate_tool_arguments(call.tool, call.arguments))

    blueprint = TechnicalBlueprint.model_validate(blueprint_payload)
    expected_epics = [
        (milestone.name, milestone.duration_weeks, epic)
        for milestone in blueprint.milestones
        for epic in milestone.epics
    ]
    expected_stories = [
        story for _name, _duration, epic in expected_epics for story in epic.stories
    ]
    expected_story_titles = {story.title for story in expected_stories}
    epic_calls = [
        call
        for call in plan.calls
        if call.tool == "create_jira_issue" and call.arguments.get("issue_type") == "Epic"
    ]
    story_calls = [
        call
        for call in plan.calls
        if call.tool == "create_jira_issue" and call.arguments.get("issue_type") == "Story"
    ]
    project_calls = [call for call in plan.calls if call.tool == "create_jira_project_workspace"]
    notion_calls = [call for call in plan.calls if call.tool == "create_notion_page"]
    _record_error(
        errors, len(project_calls) == 1, "test plan must contain exactly one Jira project"
    )
    _record_error(
        errors,
        len(epic_calls) == len(expected_epics),
        f"test plan needs {len(expected_epics)} epic calls",
    )
    _record_error(
        errors,
        len(story_calls) == len(expected_stories),
        f"test plan needs {len(expected_stories)} story calls",
    )
    _record_error(errors, len(notion_calls) == 1, "test plan needs exactly one Notion page")
    _record_error(
        errors,
        plan.calls and plan.calls[0].tool == "create_jira_project_workspace",
        "the Jira project must be the first planned call",
    )
    _record_error(
        errors,
        plan.calls and plan.calls[-1].tool == "create_notion_page",
        "the Notion page must be the final planned call",
    )
    if project_calls:
        args = project_calls[0].arguments
        _record_error(
            errors,
            args.get("project_key") == JIRA_PROJECT_KEY,
            f"test project key must be {JIRA_PROJECT_KEY}",
        )
        description = str(args.get("description") or "")
        _record_error(
            errors,
            SYNTHETIC_MARKER in description and "TEST ONLY" in str(args.get("name") or ""),
            "the Jira project must be marked TEST ONLY and synthetic",
        )
    epic_refs: set[str] = set()
    for call in epic_calls:
        args = call.arguments
        client_ref = str(args.get("client_ref") or "")
        epic_refs.add(client_ref)
        _record_error(errors, bool(client_ref), "each epic must have a client_ref")
        _record_error(
            errors,
            "TEST ONLY" in str(args.get("description") or ""),
            "each epic description must be marked TEST ONLY",
        )
        _record_error(
            errors,
            args.get("project_key") == JIRA_PROJECT_KEY,
            "each epic must target the test Jira project",
        )
    _record_error(
        errors,
        len(epic_refs) == len(expected_epics),
        "epic client_ref values must cover every Blueprint epic exactly once",
    )
    for call in story_calls:
        args = call.arguments
        _record_error(
            errors,
            args.get("project_key") == JIRA_PROJECT_KEY,
            "each story must target the test Jira project",
        )
        _record_error(
            errors,
            str(args.get("summary") or "") in expected_story_titles,
            f"story summary {args.get('summary')!r} must come from the fixed Blueprint",
        )
        _record_error(
            errors,
            int(args.get("story_points") or 0) > 0,
            "each story must retain its story points",
        )
        _record_error(
            errors,
            str(args.get("parent_key") or "") in epic_refs,
            "each story parent_key must reference a planned epic client_ref",
        )
        _record_error(
            errors,
            SYNTHETIC_MARKER in str(args.get("description") or "")
            and "TEST ONLY" in str(args.get("description") or ""),
            "each story description must be marked synthetic and TEST ONLY",
        )
        _record_error(
            errors,
            "scenario-b" in (args.get("labels") or []),
            "each story needs the scenario-b label",
        )
    if notion_calls:
        args = notion_calls[0].arguments
        _record_error(
            errors,
            "TEST ONLY" in str(args.get("title") or ""),
            "the Notion page title must be marked TEST ONLY",
        )
        content = str(args.get("content_markdown") or "")
        _record_error(
            errors,
            SYNTHETIC_MARKER in content
            and "not a real" in content.lower()
            and "TEST ONLY" in content,
            "the Notion content must carry the synthetic marker and TEST ONLY notice",
        )
        _record_error(
            errors,
            args.get("parent_page_id") == "TEST-ONLY-NOTION-PARENT-PLACEHOLDER",
            "the Notion parent must be the explicit TEST ONLY placeholder",
        )
    counts = plan_fixture.get("counts") or {}
    _record_error(errors, counts.get("jira_projects") == 1, "counts.jira_projects must be 1")
    _record_error(
        errors,
        counts.get("jira_epics") == len(expected_epics),
        "counts.jira_epics must match the Blueprint",
    )
    _record_error(
        errors,
        counts.get("jira_stories") == len(expected_stories),
        "counts.jira_stories must match the Blueprint",
    )
    _record_error(errors, counts.get("notion_pages") == 1, "counts.notion_pages must be 1")
    _record_error(
        errors,
        counts.get("total_calls") == len(plan.calls),
        "counts.total_calls must match the plan",
    )
    return errors


def dry_run_preview(plan_fixture: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the local preview only; no registry handler can execute here."""
    plan = ToolCallPlan.model_validate(plan_fixture["plan"])
    return ToolExecutor(ToolRegistry()).preview(plan)


# --------------------------------------------------------------------------------------
# Whole-scenario validation and offline demonstration
# --------------------------------------------------------------------------------------


def _add_check(
    checks: list[dict[str, Any]], errors: list[str], name: str, problems: list[str]
) -> None:
    checks.append({"name": name, "ok": not problems, "errors": list(problems)})
    errors.extend(f"{name}: {problem}" for problem in problems)


def _validate_source_build(base: Path) -> list[str]:
    """Check the offline source fixtures against the deterministic builder.

    The offline demonstration is pinned to the historical Phase 5.12C configuration
    (v1.5.0). When the effective live configuration has advanced to v1.6.0, the archived
    v1.5.0 file is the source fixture that must match the builder; the live loader validates
    the active v1.6.0 configuration separately.
    """
    errors: list[str] = []
    expected = build_source_fixtures()
    for relative, text in expected.items():
        path = base / relative
        if relative == "controlled-live-config.json":
            active = _read_json(base, relative)
            archived = base / "archive" / "controlled-live-config-v1.5.0.json"
            if (
                active.get("live_config_version") == PHASE519_LIVE_CONFIG_VERSION
                and archived.is_file()
            ):
                path = archived
        if not path.is_file():
            errors.append(f"missing generated source fixture: {relative}")
            continue
        if path.read_text(encoding="utf-8") != text:
            errors.append(f"source fixture differs from the deterministic builder: {relative}")
    return errors


def validate_scenario_b(
    root: str | Path | None = None, *, verify_source_build: bool = True
) -> dict[str, Any]:
    """Validate the complete Scenario B fixture set and return an explicit report."""
    base = scenario_b_dir(root)
    checks: list[dict[str, Any]] = []
    errors: list[str] = []
    try:
        scenario = load_scenario_b(base)
    except Exception as exc:
        return {
            "ok": False,
            "errors": [f"could not load Scenario B fixtures: {_pydantic_errors(exc)}"],
            "checks": [],
            "scenario_id": SCENARIO_ID,
        }
    if verify_source_build:
        _add_check(
            checks,
            errors,
            "source_fixture_rebuild",
            _validate_source_build(base),
        )
    brief = scenario["business_brief"]
    blueprint_fixture = scenario["blueprint"]
    blueprint_payload = blueprint_fixture["blueprint"]
    commercial = scenario["commercial"]
    manifest = scenario["evidence"]
    confirmations = scenario["confirmations"]
    parent_artifact = scenario["parent_artifact"]
    candidate_artifact = scenario["candidate_artifact"]
    plan_fixture = scenario["test_plan"]
    semantic_matrix = scenario["semantic_support"]
    live_config = scenario["live_config"]

    blueprint_errors = validate_blueprint(blueprint_fixture)
    _add_check(checks, errors, "blueprint", blueprint_errors)
    requirement_errors = validate_requirements(brief, blueprint_payload)
    _add_check(checks, errors, "requirements", requirement_errors)
    commercial_errors = validate_commercial_terms(commercial, blueprint_payload)
    _add_check(checks, errors, "commercial_terms", commercial_errors)
    evidence_errors = validate_synthetic_evidence(manifest, confirmations, base)
    _add_check(checks, errors, "synthetic_evidence", evidence_errors)
    plan_errors = validate_jira_notion_plan(plan_fixture, blueprint_payload)
    _add_check(checks, errors, "jira_notion_dry_run_plan", plan_errors)
    live_config_errors = validate_live_config(
        live_config,
        blueprint_fixture=blueprint_fixture,
        commercial=commercial,
        test_plan=plan_fixture,
        semantic_matrix=semantic_matrix,
    )
    _add_check(checks, errors, "controlled_live_config", live_config_errors)

    parent_errors = validate_sow_artifact(
        parent_artifact,
        blueprint_payload=blueprint_payload,
        commercial=commercial,
        manifest=manifest,
        expected_revision_number=1,
        semantic_matrix=semantic_matrix,
    )
    _add_check(checks, errors, "sow_parent", parent_errors)
    candidate_errors = validate_sow_artifact(
        candidate_artifact,
        blueprint_payload=blueprint_payload,
        commercial=commercial,
        manifest=manifest,
        expected_revision_number=2,
        semantic_matrix=semantic_matrix,
    )
    _add_check(checks, errors, "sow_candidate", candidate_errors)

    semantic_errors: list[str] = []
    parent_semantic = semantic_verification_report(
        parent_artifact["document"], semantic_matrix, manifest
    )
    candidate_semantic = semantic_verification_report(
        candidate_artifact["document"], semantic_matrix, manifest
    )
    if not parent_semantic["ok"]:
        semantic_errors.extend(
            f"parent semantic verification: {error}" for error in parent_semantic["errors"]
        )
    if not candidate_semantic["ok"]:
        semantic_errors.extend(
            f"candidate semantic verification: {error}" for error in candidate_semantic["errors"]
        )
    _add_check(checks, errors, "semantic_evidence_support", semantic_errors)
    try:
        parent_document = SOWDocument.model_validate(parent_artifact["document"])
        candidate_document = SOWDocument.model_validate(candidate_artifact["document"])
        match_errors = _validate_sow_against_commercial(parent_document, commercial) + (
            _validate_sow_against_commercial(candidate_document, commercial)
        )
    except Exception as exc:
        match_errors = [f"SOW payment validation failed: {_pydantic_errors(exc)}"]
    _add_check(checks, errors, "sow_commercial_consistency", match_errors)

    parent_checks = deterministic_checks(parent_artifact["document"], blueprint_payload)
    candidate_checks = deterministic_checks(candidate_artifact["document"], blueprint_payload)
    parent_findings = parent_checks["blueprint_conformance"]["findings"]
    candidate_findings = candidate_checks["blueprint_conformance"]["findings"]
    deterministic_errors: list[str] = []
    if len(parent_findings) != 1:
        deterministic_errors.append(
            f"parent must have exactly one blueprint-conformance finding; got {len(parent_findings)}"
        )
    else:
        finding = parent_findings[0]
        if "M5" not in finding["description"]:
            deterministic_errors.append("parent finding must name the undefined M5")
        if finding["category"] != "scope_drift" or finding["severity"] != "high":
            deterministic_errors.append("parent finding must be a high scope_drift")
    if candidate_findings:
        deterministic_errors.append(
            f"candidate must have no blueprint-conformance findings; got {len(candidate_findings)}"
        )
    for label, result in (("parent", parent_checks), ("candidate", candidate_checks)):
        if result["schedule_completeness"]["findings"]:
            deterministic_errors.append(f"{label} has schedule-completeness findings")
        if result["errors"]:
            deterministic_errors.append(f"{label} deterministic checks reported errors")
        if result["missing_schedules"]:
            deterministic_errors.append(
                f"{label} has missing schedules: {result['missing_schedules']}"
            )
        if result["commercial_contradictions"]:
            deterministic_errors.append(f"{label} has commercial contradictions")
    _add_check(checks, errors, "deterministic_checks", deterministic_errors)

    commercial_report_errors: list[str] = []
    report = commercial_terms_report(parent_artifact["document"], candidate_artifact["document"])
    if not report.get("intact"):
        commercial_report_errors.append("the candidate changed protected commercial terms")
    if not total_value_intact(parent_artifact["document"], candidate_artifact["document"]):
        commercial_report_errors.append("the candidate changed the total value")
    if not locked_terms_intact(parent_artifact["document"], candidate_artifact["document"]):
        commercial_report_errors.append("the candidate changed a locked clause")
    _add_check(checks, errors, "commercial_integrity_parent_to_candidate", commercial_report_errors)

    pdf_errors: list[str] = []
    pdf_result = validate_pdf_consistency(candidate_artifact["document"])
    if not pdf_result.get("ok"):
        failed = [check for check in pdf_result.get("checks") or [] if not check.get("ok")]
        pdf_errors.append(pdf_result.get("error") or f"PDF consistency failed: {failed}")
    _add_check(checks, errors, "pdf_consistency_candidate", pdf_errors)

    try:
        expected_trail = build_expected_trail(scenario)
        trail_errors = (
            []
            if scenario["trail"] == expected_trail
            else ["expected-audit-acceptance-trail.json is stale or differs from the builder"]
        )
    except Exception as exc:
        expected_trail = None
        trail_errors = [f"could not build expected trail: {_pydantic_errors(exc)}"]
    _add_check(checks, errors, "expected_trail", trail_errors)

    try:
        expected_approval = build_approval_binding(scenario)
        approval_errors = (
            []
            if scenario["approval"] == expected_approval
            else ["approval-binding-fixture.json is stale or differs from the builder"]
        )
    except Exception as exc:
        expected_approval = None
        approval_errors = [f"could not build approval binding: {_pydantic_errors(exc)}"]
    _add_check(checks, errors, "approval_binding", approval_errors)

    audit_errors: list[str] = []
    if expected_trail:
        candidate_revision = expected_trail["revisions"][1]
        candidate_audit = candidate_revision["audit"]
        if audit_execution_status_of(candidate_audit).value != "PASS":
            audit_errors.append("candidate audit execution must be PASS")
        if document_quality_status_of(candidate_audit).value != "PASS":
            audit_errors.append("candidate document quality must be PASS")
        if candidate_audit.get("candidate_acceptance_status") != "ACCEPTED":
            audit_errors.append("candidate must be ACCEPTED by Candidate Acceptance")
        if candidate_audit.get("human_approval_status") != "NOT_REQUESTED":
            audit_errors.append("human approval must remain NOT_REQUESTED")
        if candidate_audit.get("publication_eligibility") != "NOT_ELIGIBLE":
            audit_errors.append("publication must remain NOT_ELIGIBLE until real approval")
        parent_audit = expected_trail["revisions"][0]["audit"]
        if document_quality_status_of(parent_audit).value != "FAIL":
            audit_errors.append("parent document quality must be FAIL")
        if audit_execution_status_of(parent_audit).value != "PASS":
            audit_errors.append("parent audit execution must be PASS")
        if not candidate_audit.get("audit_trace", {}).get("mock"):
            audit_errors.append("candidate mock audit must be labelled mock")
        if candidate_audit.get("audit_trace", {}).get("provider_calls") != 0:
            audit_errors.append("mock audit must record zero provider calls")
    if scenario["approval"].get("approval_recorded") is not False:
        audit_errors.append("the approval fixture must not record a real approval")
    _add_check(checks, errors, "normal_audit_and_candidate_acceptance", audit_errors)

    return {
        "ok": not errors,
        "errors": errors,
        "checks": checks,
        "scenario_id": SCENARIO_ID,
        "rules_version": SCENARIO_B_RULES_VERSION,
        "commercial_record_version": commercial.get("commercial_record_version"),
        "blueprint": {
            "id": blueprint_fixture.get("id"),
            "version": blueprint_fixture.get("version"),
            "sha256": blueprint_fixture.get("sha256"),
        },
        "commercial": {
            "currency": commercial.get("currency"),
            "total_value_usd": commercial.get("total_value_usd"),
            "payment_count": len(commercial.get("payments") or []),
            "percentage_total": sum(
                float(payment.get("percentage") or 0.0)
                for payment in commercial.get("payments") or []
            ),
            "warranty_days": commercial.get("warranty_days"),
            "warranty_start": commercial.get("warranty_start"),
            "hypercare_days": commercial.get("hypercare_days"),
            "hypercare_start": commercial.get("hypercare_start"),
            "liability_cap_usd": (commercial.get("liability") or {}).get("general_cap_usd"),
            "liability_increased_aggregate_cap_usd": (
                commercial.get("liability") or {}
            ).get("increased_aggregate_cap_usd"),
            "liability_total_limited_liability_cap_usd": (
                commercial.get("liability") or {}
            ).get("total_limited_liability_cap_usd"),
            "liability_cap_basis": (commercial.get("liability") or {}).get("cap_basis"),
            "p1_mobilisation_fee_usd": (
                (commercial.get("termination_reconciliation") or {}).get("p1") or {}
            ).get("amount_usd"),
            "maximum_aggregate_earned_usd": (
                commercial.get("termination_reconciliation") or {}
            ).get("maximum_aggregate_earned_usd"),
            "retention": commercial.get("retention"),
            "precedence": commercial.get("precedence"),
            "service_credits": commercial.get("service_credits"),
        },
        "evidence": {
            "sources": len(manifest.get("sources") or []),
            "chunks": sum(
                len(source.get("chunk_ids") or []) for source in manifest.get("sources") or []
            ),
            "confirmations": len(confirmations.get("confirmations") or []),
            "required_roles": list(REQUIRED_CONFIRMATION_ROLES),
            "support_roles": list(EVIDENCE_SUPPORT_ROLES),
        },
        "semantic_verification": {
            "parent": parent_semantic,
            "candidate": candidate_semantic,
            "verification_version": semantic_matrix.get(
                "semantic_verification_version"
            ),
        },
        "controlled_live_config": {
            "id": live_config.get("live_config_id"),
            "version": live_config.get("live_config_version"),
            "execution_mode": live_config.get("execution_mode"),
            "run_id": (live_config.get("run") or {}).get("run_id"),
            "external_writes": (live_config.get("guards") or {}).get(
                "external_jira_notion_writes"
            ),
            "mock_audit_is_valid_live_evidence": (
                live_config.get("offline_fixture_boundary") or {}
            ).get("mock_audit_is_valid_live_evidence"),
            "allowance": live_config.get("allowance"),
        },
        "audit_demo": {
            "parent_document_quality": (
                document_quality_status_of(expected_trail["revisions"][0]["audit"]).value
                if expected_trail
                else None
            ),
            "candidate_document_quality": (
                document_quality_status_of(expected_trail["revisions"][1]["audit"]).value
                if expected_trail
                else None
            ),
            "candidate_acceptance": (
                expected_trail["revisions"][1]["audit"].get("candidate_acceptance_status")
                if expected_trail
                else None
            ),
            "human_approval": (
                expected_trail["revisions"][1]["audit"].get("human_approval_status")
                if expected_trail
                else None
            ),
            "publication_eligibility": (
                expected_trail["revisions"][1]["audit"].get("publication_eligibility")
                if expected_trail
                else None
            ),
            "mock_audit": True,
        },
        "test_plan": {
            "environment": plan_fixture.get("environment"),
            "dry_run": plan_fixture.get("dry_run"),
            "calls": len((plan_fixture.get("plan") or {}).get("calls") or []),
            "counts": plan_fixture.get("counts"),
        },
        "pdf_consistency": {
            "ok": pdf_result.get("ok"),
            "schedules_checked": pdf_result.get("schedules_checked"),
        },
        "approval_binding_digest": (scenario["approval"].get("approval_revision")),
    }


def offline_demonstration(root: str | Path | None = None) -> dict[str, Any]:
    """Return the validation report plus local-only evidence of the mock audit/plan preview."""
    report = validate_scenario_b(root)
    base = scenario_b_dir(root)
    scenario = load_scenario_b(base)
    preview = []
    if report["ok"]:
        try:
            preview = dry_run_preview(scenario["test_plan"])
        except Exception as exc:
            report["ok"] = False
            report["errors"].append(f"dry_run_preview: {_pydantic_errors(exc)}")
    return {
        "validation": report,
        "dry_run_preview_count": len(preview),
        "dry_run_preview": preview,
        "approval_binding": scenario["approval"],
        "external_calls": 0,
        "paid_llm_calls": 0,
        "network_calls": 0,
    }


def approval_binding_demo(
    *, decisions_path: str | Path, approvals_path: str | Path
) -> dict[str, Any]:
    """Demonstrate the existing Workspace approval flow on temporary stores only.

    This helper never writes production data.  The caller supplies temporary paths.  It
    records a synthetic test reviewer only to prove that approval is bound to the exact
    snapshot digest and remains stale after a content change.
    """
    base = default_scenario_b_dir()
    scenario = load_scenario_b(base)
    binding = scenario["approval"]
    snapshot_digest = binding["approval_revision"]
    candidate_document = scenario["candidate_artifact"]["document"]
    blueprint_payload = scenario["blueprint"]["blueprint"]
    calls = scenario["test_plan"]["plan"]["calls"]
    current_snapshot = _approval_snapshot(candidate_document, blueprint_payload, calls)
    critique = scenario["trail"]["revisions"][1]["audit"]
    reviewer = "SYNTHETIC TEST REVIEWER — NOT A REAL PERSON OR REAL APPROVAL"

    # Temporary-only stores: this is the existing Workspace ledger implementation.
    decisions = ReviewerDecisions(decisions_path)
    approvals = ApprovalLedger(approvals_path)
    before_state = workspace_review_state(
        decisions_path=decisions_path,
        approvals_path=approvals_path,
        review_id=REVIEW_ID,
        revision=snapshot_digest,
        critique=critique,
    )
    summary = summarise_workflow(finding_ids=[], decisions={}, resolutions={})
    allowed_before, reason_before = approval_allowed(
        summary,
        workflow="sow_draft",
        approved_revision="",
        current_revision=snapshot_digest,
        automated_blocking=0,
    )
    approvals.record(review_id=REVIEW_ID, revision=snapshot_digest, reviewer=reviewer)
    after_state = workspace_review_state(
        decisions_path=decisions_path,
        approvals_path=approvals_path,
        review_id=REVIEW_ID,
        revision=snapshot_digest,
        critique=critique,
    )
    stale_state = workspace_review_state(
        decisions_path=decisions_path,
        approvals_path=approvals_path,
        review_id=REVIEW_ID,
        revision="0" * 64,
        critique=critique,
    )
    provisioning = ProvisioningLedger(Path(approvals_path).with_name("provisioning.db"))
    return {
        "review_id": REVIEW_ID,
        "reviewer": reviewer,
        "approval_revision": snapshot_digest,
        "current_snapshot_digest": current_snapshot.digest,
        "state_before_approval": before_state,
        "approval_permitted_by_workflow_gate": allowed_before,
        "approval_gate_reason": reason_before,
        "state_after_temporary_synthetic_approval": after_state,
        "state_for_a_different_revision": stale_state,
        "temporary_approvals": approvals.approvals(REVIEW_ID),
        "decision_store_opened": decisions is not None,
        "provisioning_confirmed": provisioning.confirmed(REVIEW_ID, snapshot_digest),
        "production_writes": 0,
    }
