"""Preflight for the corrected Revision 9 (5.20A1) pending paid audit.

The corrected build is **not authorized**: v1.9.0 is pending, zero calls are
authorized, and the v1.8.0/5.20A intermediate remains untouched.  The gate
blocks the live path on stale configs, stale authorizations, digest/group/
evidence mismatches and a request whose canonical hash is not the frozen one.

No function here calls a model, network, store or audit trail.
"""

from __future__ import annotations

from typing import Any

PHASE = "5.20A1"
PLANNED_PHASE = "5.20B"
CONFIG_VERSION = "1.9.0"
PREVIOUS_CONFIG_VERSION = "1.6.0"
SUPERSEDED_PENDING_VERSION = "1.8.0"
AUTHORISATION_ID = "SCENARIO-B-PHASE520B-REV9A1-THREE-CRITIC-AUDITS"
PHASE_CAP_USD = 3.0
APPROVED_BUDGET_USD = 24.0
PRIOR_TOTAL_SPENT_USD = 15.186967
OVERALL_REMAINING_USD = 8.813033
COMMERCIAL_RECORD = "5.20A1-1"
OWNER_DECISION_RECORD = "5.20A-1"
REVISION_NUMBER = 9
REVISION_INDEX = 8
REVISION_LABEL = "Revision 9"
PRIMARY_AUDITS = 1
DIAGNOSTIC_AUDITS = 2
CRITIC_CALLS = 3
AUDIT_ROLES = {1: "primary", 2: "diagnostic", 3: "diagnostic"}
PENDING_STATUS = "PENDING_OWNER_AUTHORIZATION"
AUTHORIZED_STATUS = "AUTHORIZED"
OLD_INTERMEDIATE_DOCUMENT_SHA = (
    "8de7fb5722441cc7e0d31fa7f7adebe3e5dc8d3ffa07b26e60a31347fe9e8868"
)
OLD_INTERMEDIATE_GROUP = "audit-group-523da1b7d3364509"

# Frozen Revision 9 inputs authorised for Phase 5.20B.  These are hard limits,
# not values to be inherited from a mutable record: every one of them is also
# embedded in the v1.9.0 configuration, the candidate and the pending record.
FROZEN_DOCUMENT_SHA256 = (
    "6896fba83059bc202a3c32791977a00b76dab9ec65ecd3cc68d77783eae3c7dc"
)
FROZEN_SNAPSHOT_DIGEST = (
    "d61262794521a6cd3c266f4dbe693add299ec5638f2aec21c22f8f9d0bfb5e85"
)
FROZEN_BUILD_ID = "scenario-b-revision-9-build-5.20A1-d61262794521"
FROZEN_AUDIT_GROUP_ID = "audit-group-d61262794521a6cd"
FROZEN_REQUEST_SHA256 = (
    "1d455c9ea375cb29e8760bcbe48ae8a16cfe51466f2d4252e7bec949cbd7870e"
)
FROZEN_CONFIG_FILE_SHA256 = (
    "d777bd419736ac776d60ae6b7aafbffc74a6804ed6dd245b14987c1f5450817b"
)
FROZEN_CANDIDATE_FILE_SHA256 = (
    "c40640f504d3e498542a123e1c6545587b83616fb0e1eb0cdd9f0d7d644c1aa5"
)
FROZEN_EVIDENCE_SHA256 = (
    "33b8645f6d92a2accfaa064281f4952a7d8370608189d9dfd30620af158b7951"
)
CRITIC_MODEL = "gpt-6.1-terra"
CRITIC_PROVIDER = "openai"
MAX_OUTPUT_TOKENS_PER_CALL = 12_000

# Append-only budget-ledger baseline.  The 14 historical attempts and the two
# historical phase authorisations are frozen; Phase 5.20B may append at most
# three attempts and one authorisation after them.
PRIOR_LEDGER_ATTEMPTS_COUNT = 14
PRIOR_LEDGER_PHASE_AUTHS_COUNT = 2
PRIOR_LEDGER_ATTEMPTS_SHA256 = (
    "82722f6bb6d52bd9a00fd297ee34ba3087ab2c6c1d788357e6c6d6765e18e5d3"
)
PRIOR_LEDGER_PHASE_AUTHS_SHA256 = (
    "bfbae75af9e7a4ce91dccaca1dff4f7f4fbde31577872f7b3ad1d18d2a495c6c"
)
PRIOR_LEDGER_CAP_USD = 5.0
PRIOR_LEDGER_SPENT_USD = 1.42757

# The exact top-level schema of the approved pending record, plus the small
# number of optional fields an owner authorization may add for this phase.
ALLOWED_AUTHORIZATION_FIELDS = frozenset(
    {
        "additional_audits_authorised",
        "additional_cap_usd",
        "approved_project_budget_usd",
        "audit_group_id",
        "audit_plan",
        "authorisation_id",
        "authorisation_status",
        "authorised",
        "authorised_by",
        "authorization_record_is_an_authorization",
        "blueprint_sha256",
        "blueprint_version",
        "build_id",
        "candidate_binding",
        "cap_usd",
        "carry_over_assumptions",
        "clarification_provenance_binding",
        "commercial_record",
        "commercial_requirements_binding",
        "config_binding",
        "corrected_intermediate_document_sha256",
        "critic_calls_authorised",
        "diagnostic_audits",
        "document_sha256",
        "dry_run_integrations",
        "evidence_binding",
        "external_calls",
        "external_read_calls",
        "external_writes",
        "fits_overall_budget",
        "fits_phase_cap",
        "full_regenerations_authorised",
        "generated_at_utc",
        "human_approval",
        "integration_calls_authorised",
        "legal_calls_authorised",
        "no_budget_increase",
        "no_inherited_permissions",
        "note",
        "overall_remaining_before_usd",
        "owner_decision_record_binding",
        "owner_decision_record_version",
        "owner_decision_required",
        "owner_decisions_required",
        "parent_document_sha256",
        "parent_primary_audit_entry_id",
        "parent_snapshot_digest",
        "pending_owner_decision",
        "phase",
        "planned_critic_calls",
        "planned_live_phase",
        "primary_audits",
        "prior_total_spent_usd",
        "projected_worst_case_per_call_usd",
        "projected_worst_case_total_usd",
        "provisioning",
        "publication",
        "repair_cycles_authorised",
        "request_binding",
        "request_sha256",
        "retries_authorised",
        "semantic_support_matrix_binding",
        "snapshot_digest",
        "spent_usd",
        "status",
        "status_summary",
        "supersedes_intermediate",
        "token_limit_increases_authorised",
        "unspent",
        "v1_7_refusal_binding",
        "v1_7_refusal_record",
    }
)
OPTIONAL_AUTHORIZATION_FIELDS = frozenset(
    {
        "critic_model",
        "critic_provider",
        "max_output_tokens_per_call",
        "authorised_call_ordinals",
    }
)
ALLOWED_AUDIT_PLAN_FIELDS = frozenset(
    {
        "audit_attempt",
        "audit_group_id",
        "audit_id",
        "destinations",
        "diagnostic_audit_ordinals",
        "diagnostic_audits",
        "plan_hash",
        "preassigned_before_any_paid_call",
        "primary_audit_ordinal",
        "primary_audits",
        "roles_pre_assigned",
        "session_ids",
        "snapshot_digest",
        "snapshot_version",
    }
)


class LiveCallRefused(RuntimeError):  # noqa: N818
    """The live paid-audit path was refused by the preflight gate."""

    def __init__(self, blockers: list[dict[str, Any]]) -> None:
        self.blockers = blockers
        codes = ", ".join(item.get("code", "UNKNOWN") for item in blockers)
        super().__init__(f"live paid-audit path refused: {codes}")


def _blocker(code: str, message: str, detail: Any = None) -> dict[str, Any]:
    return {"code": code, "message": message, "detail": detail}


def _canonical_sha(value: Any) -> str:
    import hashlib
    import json

    encoded = json.dumps(
        value, sort_keys=True, ensure_ascii=False, default=str
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _status(value: dict[str, Any] | None) -> str:
    if not value:
        return ""
    return str(value.get("status") or value.get("authorisation_status") or "")


def _stale_config_flags(config: dict[str, Any]) -> list[str]:
    flags: list[str] = []
    if config.get("live_config_version") != CONFIG_VERSION:
        flags.append(
            f"live_config_version={config.get('live_config_version')!r} is not the pending "
            f"v{CONFIG_VERSION} corrected Revision 9 configuration"
        )
    if config.get("previous_live_config_version") != PREVIOUS_CONFIG_VERSION:
        flags.append(
            "previous_live_config_version is not the preserved effective v1.6.0 configuration"
        )
    if config.get("stale_phase_5_12c_permissions_excluded") is not True:
        flags.append("stale_phase_5_12c_permissions_excluded is not true")
    inactive = config.get("inactive_pending_config_versions") or []
    for required in ("1.7.0", "1.8.0"):
        if required not in inactive:
            flags.append(f"inactive_pending_config_versions must preserve {required}")
    if config.get("superseded_pending_config_version") != SUPERSEDED_PENDING_VERSION:
        flags.append("superseded_pending_config_version must be 1.8.0")
    superseded = config.get("superseded_pending_config") or {}
    if not str(superseded.get("path") or "").endswith(
        "controlled-live-config-v1.8.0-pending.json"
    ):
        flags.append("superseded_pending_config must bind the preserved v1.8.0 file")
    historical = config.get("historical_authorisations") or []
    v18_entries = [
        item
        for item in historical
        if str(item.get("authorisation_id") or "")
        == "SCENARIO-B-PHASE520B-REV9-THREE-CRITIC-AUDITS"
    ]
    if not v18_entries:
        flags.append("the v1.8.0/5.20A pending authorization must be recorded as superseded")
    for item in v18_entries:
        if item.get("effective") is not False:
            flags.append("the v1.8.0/5.20A pending authorization must be non-effective")
        if item.get("status") != "superseded_pending_not_authorized":
            flags.append("the v1.8.0 pending authorization has an unexpected status")
        if int(item.get("critic_calls_authorised") or 0) != 0:
            flags.append("the v1.8.0 pending authorization must authorize zero calls")
    allowance = config.get("allowance") or {}
    for key in (
        "full_generations",
        "full_regenerations_authorised",
        "initial_full_audits",
        "targeted_repair_cycles",
        "additional_full_audits",
        "additional_audits_after_this_phase",
        "retries_authorised",
        "legal_calls_authorised",
        "token_limit_increases_authorised",
        "critic_audits_authorised",
        "primary_critic_audits",
        "diagnostic_critic_audits",
    ):
        if int(allowance.get(key) or 0) != 0:
            flags.append(f"allowance.{key} must be 0 while authorization is pending")
    if allowance.get("second_full_regeneration_allowed") is not False:
        flags.append("allowance.second_full_regeneration_allowed must be false")
    if int(allowance.get("proposed_critic_audits") or 0) != CRITIC_CALLS:
        flags.append("allowance.proposed_critic_audits must be 3")
    if int(allowance.get("proposed_primary_critic_audits") or 0) != PRIMARY_AUDITS:
        flags.append("allowance.proposed_primary_critic_audits must be 1")
    if int(allowance.get("proposed_diagnostic_critic_audits") or 0) != DIAGNOSTIC_AUDITS:
        flags.append("allowance.proposed_diagnostic_critic_audits must be 2")
    guards = config.get("guards") or {}
    for key, expected in (
        ("full_generation_disabled", True),
        ("repair_disabled", True),
        ("additional_audits_disabled", True),
        ("retries_disabled", True),
        ("legal_calls", 0),
        ("external_calls", 0),
        ("external_read_calls", 0),
        ("external_jira_notion_writes", 0),
        ("authorization_pending_blocks_paid_calls", True),
        ("revision_9_candidate_only", True),
        ("v1_8_superseded", True),
    ):
        if guards.get(key) != expected:
            flags.append(f"guards.{key} must be {expected!r}")
    return flags


def _plan_ok(authorization: dict[str, Any], expected_group: str | None) -> list[str]:
    errors: list[str] = []
    plan = authorization.get("audit_plan") or {}
    if expected_group and plan.get("audit_group_id") != expected_group:
        errors.append("audit plan group does not match the corrected snapshot group")
    if plan.get("primary_audit_ordinal") != 1:
        errors.append("audit plan primary ordinal must be 1")
    if plan.get("diagnostic_audit_ordinals") != [2, 3]:
        errors.append("audit plan diagnostic ordinals must be [2, 3]")
    roles = plan.get("roles_pre_assigned") or []
    expected_roles = [
        {"audit_ordinal": 1, "role": "primary"},
        {"audit_ordinal": 2, "role": "diagnostic"},
        {"audit_ordinal": 3, "role": "diagnostic"},
    ]
    if roles != expected_roles:
        errors.append("audit plan roles must pre-assign one primary and two diagnostics")
    return errors


def _authorization_record_blockers(
    authorization: dict[str, Any],
    *,
    status: str,
    pending: bool,
    effective: bool,
    expected_build_id: str,
    snapshot_digest: str | None,
    candidate_document_sha256: str | None,
    candidate_file_sha256: str | None,
    evidence_sha256: str | None,
    expected_audit_group_id: str | None,
    request_artifact: dict[str, Any] | None,
    request_check: dict[str, Any] | None,
    config_file_sha256: str | None,
    request_file_sha256: str | None,
) -> list[dict[str, Any]]:
    """Mandate consistency checks for the authorization record itself.

    The pending record and a future AUTHORIZED record share one schema.  The
    checks below forbid a record from silently granting more than the plan:
    exactly three calls (one primary and two diagnostics), no retries, repair,
    Legal, extra audits or inherited permissions, and only the frozen Revision 9
    inputs.  Every mutation in ``test_pr453_audit_mandate.py`` is covered.
    """
    blockers: list[dict[str, Any]] = []

    def block(code: str, message: str, detail: Any = None) -> None:
        blockers.append(_blocker(code, message, detail))

    unknown_fields = sorted(
        set(authorization) - ALLOWED_AUTHORIZATION_FIELDS - OPTIONAL_AUTHORIZATION_FIELDS
    )
    if unknown_fields:
        block(
            "AUTHORIZATION_EXTRA_FIELD",
            "authorization record contains fields outside the approved schema",
            unknown_fields,
        )
    audit_plan = authorization.get("audit_plan") or {}
    unknown_plan_fields = sorted(set(audit_plan) - ALLOWED_AUDIT_PLAN_FIELDS)
    if unknown_plan_fields:
        block(
            "AUTHORIZATION_EXTRA_FIELD",
            "audit_plan contains fields outside the approved schema",
            unknown_plan_fields,
        )

    raw_status = authorization.get("status")
    declared_status = authorization.get("authorisation_status")
    if (
        raw_status is not None
        and declared_status is not None
        and raw_status != declared_status
    ):
        block(
            "CONTRADICTORY_AUTHORIZATION",
            "status and authorisation_status disagree",
            {"status": raw_status, "authorisation_status": declared_status},
        )
    if not isinstance(authorization.get("authorised"), bool):
        block("CONTRADICTORY_AUTHORIZATION", "authorised must be a boolean")
    if status not in (PENDING_STATUS, AUTHORIZED_STATUS):
        block(
            "CONTRADICTORY_AUTHORIZATION",
            "authorization status must be PENDING_OWNER_AUTHORIZATION or AUTHORIZED",
            status,
        )
    if effective and authorization.get("authorised_by") != "owner":
        block(
            "CONTRADICTORY_AUTHORIZATION",
            "an AUTHORIZED record must name the owner as authoriser",
        )
    if effective and authorization.get("pending_owner_decision") is True:
        block(
            "CONTRADICTORY_AUTHORIZATION",
            "authorised record cannot still be pending the owner decision",
        )
    if status == AUTHORIZED_STATUS and authorization.get("pending_owner_decision") is True:
        block(
            "CONTRADICTORY_AUTHORIZATION",
            "AUTHORIZED status contradicts pending_owner_decision",
        )
    if pending and authorization.get("authorised_by") not in (None, ""):
        block(
            "CONTRADICTORY_AUTHORIZATION",
            "pending record cannot name an authoriser",
        )

    try:
        authorised_calls = int(authorization.get("critic_calls_authorised"))
    except (TypeError, ValueError):
        authorised_calls = -1
        block("CONTRADICTORY_AUTHORIZATION", "critic_calls_authorised must be an integer")
    if effective and authorised_calls != CRITIC_CALLS:
        block(
            "CALL_COUNT_MISMATCH",
            "AUTHORIZED record must authorise exactly three Critic calls",
            authorised_calls,
        )
    if pending and authorised_calls != 0:
        block(
            "AUTHORIZATION_NOT_ZERO",
            "critic_calls_authorised must be zero while pending",
            authorised_calls,
        )
    if authorised_calls < 0 or authorised_calls > CRITIC_CALLS:
        block(
            "CALL_COUNT_MISMATCH",
            "critic_calls_authorised must be between 0 and 3",
            authorised_calls,
        )
    primary = int(authorization.get("primary_audits") or 0)
    diagnostic = int(authorization.get("diagnostic_audits") or 0)
    planned = int(authorization.get("planned_critic_calls") or 0)
    if primary != PRIMARY_AUDITS or diagnostic != DIAGNOSTIC_AUDITS:
        block(
            "AUDIT_PLAN",
            "authorization must pre-assign one primary and two diagnostic audits",
            {"primary_audits": primary, "diagnostic_audits": diagnostic},
        )
    if planned != CRITIC_CALLS:
        block(
            "AUDIT_PLAN",
            "planned_critic_calls must be three",
            planned,
        )
    if int(audit_plan.get("primary_audits") or 0) != PRIMARY_AUDITS:
        block("AUDIT_PLAN", "audit_plan.primary_audits must be one")
    if int(audit_plan.get("diagnostic_audits") or 0) != DIAGNOSTIC_AUDITS:
        block("AUDIT_PLAN", "audit_plan.diagnostic_audits must be two")
    if primary + diagnostic != planned:
        block(
            "AUDIT_PLAN",
            "primary plus diagnostic calls must equal planned_critic_calls",
        )
    if effective and primary + diagnostic != authorised_calls:
        block(
            "CALL_COUNT_MISMATCH",
            "authorised call count must equal the pre-assigned plan",
            authorised_calls,
        )

    # No grant beyond the phase mandate may be smuggled into the record.
    for field, expected in (
        ("additional_audits_authorised", 0),
        ("full_regenerations_authorised", 0),
        ("integration_calls_authorised", 0),
        ("retries_authorised", 0),
        ("repair_cycles_authorised", 0),
        ("legal_calls_authorised", 0),
        ("token_limit_increases_authorised", 0),
        ("external_calls", 0),
        ("external_read_calls", 0),
        ("external_writes", 0),
    ):
        value = authorization.get(field)
        if value != expected:
            block(
                "UNAUTHORISED_SCOPE",
                f"{field} must be {expected} for this mandate",
                value,
            )
    for field, expected in (
        ("no_budget_increase", True),
        ("no_inherited_permissions", True),
        ("dry_run_integrations", True),
        ("carry_over_assumptions", False),
        ("fits_phase_cap", True),
        ("fits_overall_budget", True),
    ):
        if authorization.get(field) is not expected:
            block(
                "CONTRADICTORY_AUTHORIZATION",
                f"{field} must be {expected!r}",
                authorization.get(field),
            )
    if str(authorization.get("publication") or "").lower() != "not_allowed":
        block("UNAUTHORISED_SCOPE", "publication must remain not_allowed")
    if str(authorization.get("provisioning") or "").lower() != "not_allowed":
        block("UNAUTHORISED_SCOPE", "provisioning must remain not_allowed")

    try:
        cap = float(authorization.get("cap_usd"))
    except (TypeError, ValueError):
        cap = -1.0
    if not (0.0 < cap <= PHASE_CAP_USD + 1e-9):
        block(
            "CAP_MISMATCH",
            "authorization cap must be positive and not exceed USD 3.00",
            authorization.get("cap_usd"),
        )
    try:
        additional_cap = float(authorization.get("additional_cap_usd"))
    except (TypeError, ValueError):
        additional_cap = -1.0
    if not (0.0 < additional_cap <= PHASE_CAP_USD + 1e-9):
        block(
            "CAP_MISMATCH",
            "additional_cap_usd must be positive and not exceed USD 3.00",
            authorization.get("additional_cap_usd"),
        )
    if abs(float(authorization.get("approved_project_budget_usd") or 0.0) - APPROVED_BUDGET_USD) > 1e-9:
        block("BUDGET_MISMATCH", "approved project budget must remain USD 24.00")
    if abs(float(authorization.get("prior_total_spent_usd") or 0.0) - PRIOR_TOTAL_SPENT_USD) > 1e-6:
        block("BUDGET_MISMATCH", "prior total spend must remain USD 15.186967")
    if abs(float(authorization.get("overall_remaining_before_usd") or 0.0) - OVERALL_REMAINING_USD) > 1e-6:
        block("BUDGET_MISMATCH", "remaining budget before the run must be USD 8.813033")
    projected_total = authorization.get("projected_worst_case_total_usd")
    projected_call = authorization.get("projected_worst_case_per_call_usd")
    try:
        if float(projected_total) > PHASE_CAP_USD + 1e-9:
            block(
                "CAP_EXCEEDED",
                "projected worst-case total exceeds the phase cap",
                projected_total,
            )
        if float(projected_call) > PHASE_CAP_USD + 1e-9:
            block(
                "CAP_EXCEEDED",
                "projected worst-case per call exceeds the phase cap",
                projected_call,
            )
    except (TypeError, ValueError):
        block("ESTIMATE_MISSING", "projected worst-case estimates are missing")

    # Immutable bindings: full IDs and hashes, checked both against the frozen
    # Revision 9 values and against the artifacts supplied to the preflight.
    if authorization.get("build_id") != FROZEN_BUILD_ID:
        block("BUILD_ID_MISMATCH", "authorization build_id is not the frozen Revision 9 build")
    if authorization.get("build_id") != expected_build_id:
        block("BUILD_ID_MISMATCH", "authorization build_id does not match the snapshot")
    if authorization.get("snapshot_digest") != FROZEN_SNAPSHOT_DIGEST:
        block("SNAPSHOT_MISMATCH", "authorization snapshot_digest is not the frozen snapshot")
    if authorization.get("snapshot_digest") != snapshot_digest:
        block("SNAPSHOT_MISMATCH", "authorization snapshot_digest does not match the snapshot")
    if audit_plan.get("snapshot_digest") != snapshot_digest:
        block(
            "SNAPSHOT_MISMATCH",
            "audit_plan.snapshot_digest does not match the snapshot",
        )
    if authorization.get("document_sha256") != FROZEN_DOCUMENT_SHA256:
        block("DIGEST_MISMATCH", "authorization document SHA is not the frozen Revision 9 document")
    if authorization.get("document_sha256") != candidate_document_sha256:
        block("DIGEST_MISMATCH", "authorization document SHA does not match candidate")
    if authorization.get("audit_group_id") != FROZEN_AUDIT_GROUP_ID:
        block("GROUP_MISMATCH", "authorization audit_group_id is not the frozen group")
    if authorization.get("audit_group_id") != expected_audit_group_id:
        block("GROUP_MISMATCH", "authorization group does not match snapshot group")
    if audit_plan.get("audit_group_id") != expected_audit_group_id:
        block("GROUP_MISMATCH", "audit_plan.audit_group_id does not match snapshot group")

    frozen_request = FROZEN_REQUEST_SHA256
    artifact_request = (request_artifact or {}).get("critic_request_sha256")
    verifier_request = (request_check or {}).get("frozen_sha256")
    if authorization.get("request_sha256") != frozen_request:
        block("REQUEST_HASH", "authorization request_sha256 is not the frozen request")
    if request_artifact is not None and authorization.get("request_sha256") != artifact_request:
        block("REQUEST_HASH", "authorization request_sha256 does not match the request artifact")
    if verifier_request is not None and authorization.get("request_sha256") != verifier_request:
        block("REQUEST_HASH", "authorization request_sha256 does not match the verifier")
    binding_sha = (authorization.get("request_binding") or {}).get("sha256")
    # The pending record binds the request *file* SHA, which differs from the
    # canonical request SHA.  Only enforce it when the file SHA is supplied.
    if (
        request_file_sha256 is not None
        and binding_sha is not None
        and binding_sha != request_file_sha256
    ):
        block("REQUEST_HASH", "request_binding.sha256 does not match the request file")

    config_binding = authorization.get("config_binding") or {}
    if config_binding.get("sha256") != FROZEN_CONFIG_FILE_SHA256:
        block("CONFIG_FILE_MISMATCH", "config_binding.sha256 is not the frozen v1.9.0 file")
    if config_file_sha256 is not None and config_binding.get("sha256") != config_file_sha256:
        block("CONFIG_FILE_MISMATCH", "config_binding.sha256 does not match the config file")
    if not str(config_binding.get("path") or "").endswith(
        "controlled-live-config-v1.9.0-pending.json"
    ):
        block("CONFIG_FILE_MISMATCH", "config_binding.path is not the v1.9.0 pending file")
    candidate_binding = authorization.get("candidate_binding") or {}
    if candidate_binding.get("sha256") != FROZEN_CANDIDATE_FILE_SHA256:
        block("CANDIDATE_BINDING_MISMATCH", "candidate_binding.sha256 is not the frozen candidate")
    if (
        candidate_file_sha256 is not None
        and candidate_binding.get("sha256") != candidate_file_sha256
    ):
        block("CANDIDATE_BINDING_MISMATCH", "candidate_binding.sha256 does not match the candidate")
    if authorization.get("evidence_binding", {}).get("sha256") != FROZEN_EVIDENCE_SHA256:
        block("EVIDENCE_MISMATCH", "authorization evidence binding is not the frozen evidence")
    if authorization.get("evidence_binding", {}).get("sha256") != evidence_sha256:
        block("EVIDENCE_MISMATCH", "authorization evidence SHA does not match")
    if authorization.get("evidence_binding", {}).get("chars") != 30197:
        block("EVIDENCE_MISMATCH", "authorization evidence chars must remain 30197")

    # Optional explicit mandate fields, used by the Phase 5.20B owner record.
    if "critic_model" in authorization and authorization["critic_model"] != CRITIC_MODEL:
        block("AUTHORIZATION_FIELD_MISMATCH", "critic_model must be gpt-6.1-terra")
    if "critic_provider" in authorization and authorization["critic_provider"] != CRITIC_PROVIDER:
        block("AUTHORIZATION_FIELD_MISMATCH", "critic_provider must be openai")
    if "max_output_tokens_per_call" in authorization and int(
        authorization["max_output_tokens_per_call"]
    ) != MAX_OUTPUT_TOKENS_PER_CALL:
        block(
            "AUTHORIZATION_FIELD_MISMATCH",
            "max_output_tokens_per_call must be 12000",
            authorization.get("max_output_tokens_per_call"),
        )
    if "authorised_call_ordinals" in authorization and list(
        authorization["authorised_call_ordinals"]
    ) != [1, 2, 3]:
        block(
            "AUTHORIZATION_FIELD_MISMATCH",
            "authorised_call_ordinals must be [1, 2, 3]",
            authorization.get("authorised_call_ordinals"),
        )
    return blockers


def evaluate_preflight(
    *,
    config: dict[str, Any] | None,
    authorization: dict[str, Any] | None,
    ledger: dict[str, Any] | None,
    candidate: dict[str, Any] | None,
    candidate_document_sha256: str | None,
    candidate_file_sha256: str | None,
    evidence_sha256: str | None,
    expected_audit_group_id: str | None,
    snapshot_digest: str | None,
    checks: dict[str, Any] | None,
    historical: dict[str, Any] | None,
    request_artifact: dict[str, Any] | None,
    request_check: dict[str, Any] | None,
    prepared_request_check: dict[str, Any] | None,
    artifact_consistency_check: dict[str, Any] | None = None,
    projected_worst_case_total_usd: float | None = None,
    projected_worst_case_per_call_usd: float | None = None,
    config_file_sha256: str | None = None,
    request_file_sha256: str | None = None,
    calls_used: int = 0,
    spent_usd: float = 0.0,
    used_call_ordinals: list[int] | None = None,
    requested_call_ordinal: int | None = None,
) -> dict[str, Any]:
    blockers: list[dict[str, Any]] = []
    checks_out: dict[str, Any] = {}
    expected_build_id = (
        f"scenario-b-revision-9-build-5.20A1-{str(snapshot_digest or '')[:12]}"
    )

    if config is None:
        blockers.append(_blocker("CONFIG_MISSING", "corrected v1.9.0 configuration is missing"))
        flags = ["configuration missing"]
    else:
        flags = _stale_config_flags(config)
    checks_out["config_v1_9_0"] = (
        config is not None
        and config.get("live_config_version") == CONFIG_VERSION
        and not flags
    )
    checks_out["stale_config_flags"] = flags
    for flag in flags:
        blockers.append(_blocker("STALE_CONFIG", flag))

    if authorization is None:
        blockers.append(
            _blocker("AUTHORIZATION_MISSING", "corrected pending authorization record is missing")
        )
        checks_out["authorization_pending"] = False
        checks_out["authorization_stale"] = True
    else:
        status = _status(authorization)
        pending = (
            status == PENDING_STATUS
            and authorization.get("authorised") is False
            and authorization.get("pending_owner_decision") is True
        )
        effective = (
            status == AUTHORIZED_STATUS
            and authorization.get("authorised") is True
            and authorization.get("authorised_by") == "owner"
            and authorization.get("pending_owner_decision") is not True
        )
        correct_id = authorization.get("authorisation_id") == AUTHORISATION_ID
        zero_calls = int(authorization.get("critic_calls_authorised") or 0) == 0
        cap_ok = abs(float(authorization.get("cap_usd") or 0.0) - PHASE_CAP_USD) <= 1e-9
        no_inherit = authorization.get("no_inherited_permissions") is True
        checks_out["authorization_pending"] = pending
        checks_out["authorization_stale"] = not (
            correct_id
            and (pending or effective)
            and (zero_calls if pending else True)
            and cap_ok
            and no_inherit
        )
        if pending:
            blockers.append(
                _blocker(
                    "AUTHORIZATION_PENDING",
                    "authorization status is pending owner decision; paid calls are refused",
                    {"status": status, "authorised": authorization.get("authorised")},
                )
            )
        elif not effective:
            blockers.append(
                _blocker(
                    "STALE_AUTHORIZATION",
                    "authorization is not the pending corrected-9 record with zero calls",
                    {"status": status, "authorised": authorization.get("authorised")},
                )
            )
        if not correct_id:
            blockers.append(
                _blocker("STALE_AUTHORIZATION", "authorization id is not the 5.20A1 id")
            )
        if pending and not zero_calls:
            blockers.append(
                _blocker(
                    "AUTHORIZATION_NOT_ZERO",
                    "critic_calls_authorised must be zero while pending",
                )
            )
        if not cap_ok:
            blockers.append(
                _blocker(
                    "CAP_MISMATCH",
                    "corrected pending cap must be USD 3.00 (zero calls authorized now)",
                )
            )
        if not no_inherit:
            blockers.append(
                _blocker("INHERITED_PERMISSION", "no_inherited_permissions must be true")
            )
        for error in _plan_ok(authorization, expected_audit_group_id):
            blockers.append(_blocker("AUDIT_PLAN", error))
        if authorization.get("document_sha256") != candidate_document_sha256:
            blockers.append(
                _blocker("DIGEST_MISMATCH", "authorization document SHA does not match candidate")
            )
        if authorization.get("audit_group_id") != expected_audit_group_id:
            blockers.append(
                _blocker("GROUP_MISMATCH", "authorization group does not match snapshot group")
            )
        if authorization.get("evidence_binding", {}).get("sha256") != evidence_sha256:
            blockers.append(
                _blocker("EVIDENCE_MISMATCH", "authorization evidence SHA does not match")
            )
        if authorization.get("commercial_record") != COMMERCIAL_RECORD:
            blockers.append(
                _blocker(
                    "COMMERCIAL_RECORD_MISMATCH",
                    f"authorization commercial record must be {COMMERCIAL_RECORD}",
                )
            )
        blockers.extend(
            _authorization_record_blockers(
                authorization,
                status=status,
                pending=pending,
                effective=effective,
                expected_build_id=expected_build_id,
                snapshot_digest=snapshot_digest,
                candidate_document_sha256=candidate_document_sha256,
                candidate_file_sha256=candidate_file_sha256,
                evidence_sha256=evidence_sha256,
                expected_audit_group_id=expected_audit_group_id,
                request_artifact=request_artifact,
                request_check=request_check,
                config_file_sha256=config_file_sha256,
                request_file_sha256=request_file_sha256,
            )
        )

    if ledger is None:
        blockers.append(_blocker("LEDGER_MISSING", "budget ledger is missing"))
        checks_out["budget_ok"] = False
    else:
        attempts = list(ledger.get("attempts") or [])
        prior_attempts = attempts[:PRIOR_LEDGER_ATTEMPTS_COUNT]
        extra_attempts = attempts[PRIOR_LEDGER_ATTEMPTS_COUNT:]
        phase_attempts = [
            item for item in extra_attempts if str(item.get("phase") or "") == "5.20B"
        ]
        extras_are_phase_520b = len(extra_attempts) == len(phase_attempts)
        phase_cost = round(
            sum(float(item.get("spent_usd") or 0.0) for item in phase_attempts), 6
        )
        prior_attempts_ok = (
            len(prior_attempts) == PRIOR_LEDGER_ATTEMPTS_COUNT
            and _canonical_sha(prior_attempts) == PRIOR_LEDGER_ATTEMPTS_SHA256
        )
        phase_authorisations = list(ledger.get("phase_authorisations") or [])
        prior_authorisations = phase_authorisations[:PRIOR_LEDGER_PHASE_AUTHS_COUNT]
        extra_authorisations = phase_authorisations[PRIOR_LEDGER_PHASE_AUTHS_COUNT:]
        prior_authorisations_ok = (
            len(prior_authorisations) == PRIOR_LEDGER_PHASE_AUTHS_COUNT
            and _canonical_sha(prior_authorisations)
            == PRIOR_LEDGER_PHASE_AUTHS_SHA256
        )
        extra_authorisations_ok = len(extra_authorisations) <= 1
        for item in extra_authorisations:
            if str(item.get("phase") or "") != "5.20B":
                extra_authorisations_ok = False
            if item.get("authorisation_id") != AUTHORISATION_ID:
                extra_authorisations_ok = False
            if int(item.get("critic_calls_authorised") or 0) != CRITIC_CALLS:
                extra_authorisations_ok = False
            if abs(float(item.get("cap_usd") or 0.0) - PHASE_CAP_USD) > 1e-9:
                extra_authorisations_ok = False
            if item.get("document_sha256") != FROZEN_DOCUMENT_SHA256:
                extra_authorisations_ok = False
            if item.get("audit_group_id") != expected_audit_group_id:
                extra_authorisations_ok = False
        expected_total = round(PRIOR_TOTAL_SPENT_USD + phase_cost, 6)
        expected_remaining = round(APPROVED_BUDGET_USD - expected_total, 6)
        top_spent_ok = True
        if ledger.get("cap_usd") is not None and ledger.get("spent_usd") is not None:
            expected_top_spent = round(PRIOR_LEDGER_SPENT_USD + phase_cost, 6)
            top_spent_ok = (
                abs(float(ledger.get("cap_usd") or 0.0) - PRIOR_LEDGER_CAP_USD) <= 1e-9
                and abs(float(ledger.get("spent_usd") or 0.0) - expected_top_spent) <= 1e-6
                and abs(
                    float(ledger.get("remaining_usd") or 0.0)
                    - round(PRIOR_LEDGER_CAP_USD - expected_top_spent, 6)
                )
                <= 1e-6
            )
        budget_ok = (
            abs(float(ledger.get("approved_budget_usd") or 0.0) - APPROVED_BUDGET_USD)
            <= 1e-9
            and abs(
                float(ledger.get("total_approved_spent_usd") or 0.0) - expected_total
            )
            <= 1e-6
            and abs(
                float(ledger.get("total_approved_remaining_usd") or 0.0)
                - expected_remaining
            )
            <= 1e-6
            and prior_attempts_ok
            and extras_are_phase_520b
            and len(phase_attempts) <= CRITIC_CALLS
            and prior_authorisations_ok
            and extra_authorisations_ok
            and top_spent_ok
        )
        checks_out["budget_ok"] = budget_ok
        checks_out["budget_phase_attempts"] = len(phase_attempts)
        checks_out["budget_phase_spent_usd"] = phase_cost
        if not budget_ok:
            blockers.append(
                _blocker(
                    "BUDGET_MISMATCH",
                    "budget ledger totals/historical attempts changed or are inconsistent",
                )
            )

    if candidate is None:
        blockers.append(_blocker("CANDIDATE_MISSING", "corrected candidate is missing"))
    else:
        if candidate.get("document_sha256") != candidate_document_sha256:
            blockers.append(
                _blocker("DIGEST_MISMATCH", "candidate artifact SHA does not match its document")
            )
        if candidate.get("commercial_record_version") != COMMERCIAL_RECORD:
            blockers.append(
                _blocker(
                    "COMMERCIAL_RECORD_MISMATCH",
                    f"candidate commercial record must be {COMMERCIAL_RECORD}",
                )
            )
        if candidate.get("owner_decisions_record_version") != OWNER_DECISION_RECORD:
            blockers.append(
                _blocker(
                    "OWNER_DECISION_RECORD_MISMATCH",
                    f"candidate owner decision record must be {OWNER_DECISION_RECORD}",
                )
            )
        if candidate.get("build_id") != (
            f"scenario-b-revision-9-build-5.20A1-{str(snapshot_digest or '')[:12]}"
        ):
            blockers.append(
                _blocker("BUILD_ID_MISMATCH", "candidate build_id is not the corrected build")
            )
        if candidate.get("audit_group_id") != expected_audit_group_id:
            blockers.append(
                _blocker("GROUP_MISMATCH", "candidate group does not match snapshot group")
            )
        if candidate.get("snapshot_digest") != snapshot_digest:
            blockers.append(
                _blocker("SNAPSHOT_MISMATCH", "candidate snapshot does not match")
            )
        if candidate.get("evidence", {}).get("sha256") != evidence_sha256:
            blockers.append(
                _blocker("EVIDENCE_MISMATCH", "candidate evidence SHA does not match")
            )
    if expected_audit_group_id and snapshot_digest:
        derived = "audit-group-" + str(snapshot_digest)[:16]
        checks_out["group_derived_from_snapshot"] = expected_audit_group_id == derived
        if expected_audit_group_id != derived:
            blockers.append(
                _blocker(
                    "GROUP_MISMATCH",
                    "configured audit group is not derived from the corrected snapshot digest",
                )
            )
    else:
        checks_out["group_derived_from_snapshot"] = False

    if candidate_file_sha256 and config is not None:
        bound = ((config.get("revision_9") or {}).get("candidate") or {}).get("sha256")
        if bound != candidate_file_sha256:
            blockers.append(
                _blocker(
                    "DIGEST_MISMATCH",
                    "configuration candidate file SHA does not match the corrected JSON",
                )
            )
    if config is not None:
        revision_9 = config.get("revision_9") or {}
        if revision_9.get("document_sha256") != candidate_document_sha256:
            blockers.append(
                _blocker(
                    "DIGEST_MISMATCH",
                    "configuration document SHA does not match candidate",
                )
            )
        if revision_9.get("build_id") != (candidate or {}).get("build_id"):
            blockers.append(_blocker("BUILD_ID_MISMATCH", "configuration build_id mismatch"))
        if revision_9.get("audit_group_id") != expected_audit_group_id:
            blockers.append(_blocker("GROUP_MISMATCH", "configuration group mismatch"))
        live = config.get("live_authorisation") or {}
        if live.get("audit_group_id") != expected_audit_group_id:
            blockers.append(
                _blocker("GROUP_MISMATCH", "live authorization group mismatch")
            )
        if live.get("document_sha256") != candidate_document_sha256:
            blockers.append(
                _blocker("DIGEST_MISMATCH", "live authorization document SHA mismatch")
            )
        if live.get("critic_calls_authorised") != 0:
            blockers.append(
                _blocker("AUTHORIZATION_NOT_ZERO", "configuration must authorize zero calls")
            )
        if live.get("commercial_record") != COMMERCIAL_RECORD:
            blockers.append(
                _blocker("COMMERCIAL_RECORD_MISMATCH", "configuration commercial record mismatch")
            )
        if live.get("build_id") != FROZEN_BUILD_ID:
            blockers.append(
                _blocker("BUILD_ID_MISMATCH", "configuration live authorization build mismatch")
            )
        if live.get("snapshot_digest") != FROZEN_SNAPSHOT_DIGEST:
            blockers.append(
                _blocker(
                    "SNAPSHOT_MISMATCH",
                    "configuration live authorization snapshot mismatch",
                )
            )
        plan_snapshot = (revision_9.get("audit_plan") or {}).get("snapshot_digest")
        if plan_snapshot is not None and plan_snapshot != FROZEN_SNAPSHOT_DIGEST:
            blockers.append(
                _blocker("SNAPSHOT_MISMATCH", "configuration audit plan snapshot mismatch")
            )

    if checks is None:
        blockers.append(_blocker("CHECKS_MISSING", "deterministic checks artifact is missing"))
    else:
        checks_ok = bool(
            (checks.get("numbering") or {}).get("structured", {}).get("ok")
            and (checks.get("numbering") or {}).get("pdf", {}).get("ok")
            and (checks.get("numbering") or {}).get("docx", {}).get("ok")
            and (checks.get("numbering") or {}).get("request", {}).get("ok")
            and (checks.get("sync_idempotency") or {}).get("ok")
            and (checks.get("request") or {}).get("ok")
            and (checks.get("schedule_2") or {}).get("current_version_visible")
            and (checks.get("critic_request") or {}).get("ok")
        )
        checks_out["deterministic_checks_ok"] = checks_ok
        if not checks_ok:
            blockers.append(
                _blocker("CHECKS_FAILED", "deterministic checks artifact is not green")
            )

    if not historical or historical.get("ok") is not True:
        blockers.append(
            _blocker("HISTORICAL_MISMATCH", "historical invariants are not preserved")
        )
        checks_out["historical_preserved"] = False
    else:
        checks_out["historical_preserved"] = True

    if request_artifact is None:
        blockers.append(_blocker("REQUEST_MISSING", "Critic request artifact is missing"))
    else:
        checks_out["request_hash_matches"] = (
            request_artifact.get("critic_request_sha256")
            == (request_check or {}).get("critic_request_sha256")
        ) if request_check and "critic_request_sha256" in request_check else True
        if request_check is None:
            blockers.append(_blocker("REQUEST_CHECK_MISSING", "request check is missing"))
        elif not request_check.get("ok"):
            blockers.append(
                _blocker("REQUEST_CONTENT", "Critic request content check failed")
            )
        if prepared_request_check is None:
            blockers.append(
                _blocker(
                    "PRE_CALL_VERIFIER_MISSING",
                    "prepared-request hash verification result is missing",
                )
            )
        elif not prepared_request_check.get("ok"):
            blockers.append(
                _blocker(
                    "REQUEST_HASH",
                    "prepared request hash does not match the frozen reference",
                )
            )
        if request_artifact.get("request") is None:
            blockers.append(_blocker("REQUEST_MISSING", "request payload is missing"))
        if request_artifact.get("critic_request_sha256") != (
            request_check or {}
        ).get("frozen_sha256"):
            blockers.append(
                _blocker(
                    "REQUEST_HASH",
                    "artifact frozen request SHA does not match the verifier reference",
                )
            )

    if artifact_consistency_check is None:
        blockers.append(
            _blocker(
                "ARTIFACT_CONSISTENCY_MISSING",
                "JSON/PDF/DOCX/request artifact consistency check is missing",
            )
        )
        checks_out["artifact_consistency"] = False
    else:
        checks_out["artifact_consistency"] = bool(
            artifact_consistency_check.get("ok")
        )
        if not artifact_consistency_check.get("ok"):
            blockers.append(
                _blocker(
                    "ARTIFACT_INCONSISTENT",
                    "JSON/PDF/DOCX/request artifacts are not consistent",
                    artifact_consistency_check,
                )
            )

    if projected_worst_case_total_usd is None:
        blockers.append(
            _blocker("ESTIMATE_MISSING", "projected worst-case total is missing")
        )
        checks_out["within_phase_cap"] = False
    else:
        within = (
            float(projected_worst_case_total_usd) <= PHASE_CAP_USD + 1e-9
            and float(projected_worst_case_total_usd) <= OVERALL_REMAINING_USD + 1e-9
        )
        checks_out["within_phase_cap"] = within
        if not within:
            blockers.append(
                _blocker(
                    "CAP_EXCEEDED",
                    "projected worst case exceeds the USD 3.00 phase cap or remaining budget",
                    {"projected": projected_worst_case_total_usd},
                )
            )
    if projected_worst_case_per_call_usd is not None:
        checks_out["projected_worst_case_per_call_usd"] = float(
            projected_worst_case_per_call_usd
        )

    # Cumulative usage is supplied from the append-only Phase 5.20B journal so
    # a process restart cannot reset the call count or the phase spend.
    checks_out["calls_used"] = int(calls_used)
    checks_out["spent_usd"] = float(spent_usd)
    usage_ok = True
    if int(calls_used) < 0 or int(calls_used) > CRITIC_CALLS:
        usage_ok = False
        blockers.append(
            _blocker(
                "CALL_LIMIT_EXCEEDED",
                "cumulative calls used must be between 0 and 3",
                calls_used,
            )
        )
    if float(spent_usd) < 0.0:
        usage_ok = False
        blockers.append(_blocker("BUDGET_MISMATCH", "cumulative spend cannot be negative"))
    if float(spent_usd) > PHASE_CAP_USD + 1e-9:
        usage_ok = False
        blockers.append(
            _blocker(
                "BUDGET_EXCEEDED",
                "cumulative phase spend exceeds the USD 3.00 cap",
                spent_usd,
            )
        )
    if float(spent_usd) > OVERALL_REMAINING_USD + 1e-6:
        usage_ok = False
        blockers.append(
            _blocker(
                "BUDGET_EXCEEDED",
                "cumulative phase spend exceeds the remaining project budget",
                spent_usd,
            )
        )
    ordinals = (
        list(range(1, int(calls_used) + 1))
        if used_call_ordinals is None and 0 <= int(calls_used) <= CRITIC_CALLS
        else [int(value) for value in (used_call_ordinals or [])]
    )
    if len(ordinals) != len(set(ordinals)):
        usage_ok = False
        blockers.append(
            _blocker(
                "CALL_ORDINAL",
                "a call ordinal was already used; a call cannot be repeated",
                sorted(ordinals),
            )
        )
    if sorted(ordinals) != list(range(1, len(ordinals) + 1)):
        usage_ok = False
        blockers.append(
            _blocker(
                "CALL_ORDINAL",
                "used call ordinals must be a contiguous 1..N sequence in order",
                ordinals,
            )
        )
    if len(ordinals) != int(calls_used):
        usage_ok = False
        blockers.append(
            _blocker(
                "CALL_USAGE_INCONSISTENT",
                "used call ordinals do not match the cumulative call count",
                {"calls_used": calls_used, "used_call_ordinals": ordinals},
            )
        )
    remaining_cap = PHASE_CAP_USD - float(spent_usd)
    per_call = projected_worst_case_per_call_usd
    if requested_call_ordinal is not None:
        requested = int(requested_call_ordinal)
        if requested != int(calls_used) + 1:
            usage_ok = False
            blockers.append(
                _blocker(
                    "CALL_ORDINAL",
                    "the requested call ordinal is not the next unused ordinal",
                    {"requested": requested, "calls_used": calls_used},
                )
            )
        if requested < 1 or requested > CRITIC_CALLS:
            usage_ok = False
            blockers.append(
                _blocker("CALL_LIMIT_EXCEEDED", "call ordinal is outside 1..3", requested)
            )
        if requested in ordinals:
            usage_ok = False
            blockers.append(
                _blocker("CALL_ORDINAL", "call ordinal already used", requested)
            )
        roles = {}
        for item in ((authorization or {}).get("audit_plan") or {}).get(
            "roles_pre_assigned"
        ) or []:
            try:
                roles[int(item.get("audit_ordinal"))] = str(item.get("role"))
            except (TypeError, ValueError):
                continue
        expected_role = AUDIT_ROLES.get(requested)
        if expected_role is None or roles.get(requested) != expected_role:
            usage_ok = False
            blockers.append(
                _blocker(
                    "AUDIT_PLAN",
                    "the requested call ordinal does not carry its pre-assigned role",
                    {"ordinal": requested, "roles": roles},
                )
            )
        if per_call is not None and float(per_call) > remaining_cap + 1e-9:
            usage_ok = False
            blockers.append(
                _blocker(
                    "BUDGET_EXCEEDED",
                    "worst-case call cost exceeds the remaining phase cap",
                    {"remaining": remaining_cap, "worst_case": per_call},
                )
            )
    elif per_call is not None and int(calls_used) < CRITIC_CALLS:
        needed = float(per_call) * (CRITIC_CALLS - int(calls_used))
        if float(spent_usd) + needed > PHASE_CAP_USD + 1e-9:
            usage_ok = False
            blockers.append(
                _blocker(
                    "BUDGET_EXCEEDED",
                    "remaining worst-case calls exceed the remaining phase cap",
                    {"spent": spent_usd, "needed": needed},
                )
            )
    checks_out["usage_ok"] = usage_ok

    codes = [item["code"] for item in blockers]
    return {
        "phase": PHASE,
        "planned_live_phase": PLANNED_PHASE,
        "blocked": bool(blockers),
        "blocker_codes": sorted(set(codes)),
        "blockers": blockers,
        "checks": checks_out,
        "ready_for_live": not blockers,
        "config_version": CONFIG_VERSION,
        "authorization_id": AUTHORISATION_ID,
        "projected_worst_case_total_usd": projected_worst_case_total_usd,
        "paid_calls_made_by_preflight": 0,
        "network_calls_made_by_preflight": 0,
        "audit_trail_entries_added_by_preflight": 0,
    }


def assert_live_allowed(result: dict[str, Any]) -> None:
    if result.get("blocked") or not result.get("ready_for_live"):
        raise LiveCallRefused(list(result.get("blockers") or []))


__all__ = [
    "AUTHORISATION_ID",
    "CONFIG_VERSION",
    "LiveCallRefused",
    "assert_live_allowed",
    "evaluate_preflight",
]
