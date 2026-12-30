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
PENDING_STATUS = "PENDING_OWNER_AUTHORIZATION"
AUTHORIZED_STATUS = "AUTHORIZED"
OLD_INTERMEDIATE_DOCUMENT_SHA = (
    "8de7fb5722441cc7e0d31fa7f7adebe3e5dc8d3ffa07b26e60a31347fe9e8868"
)
OLD_INTERMEDIATE_GROUP = "audit-group-523da1b7d3364509"


class LiveCallRefused(RuntimeError):  # noqa: N818
    """The live paid-audit path was refused by the preflight gate."""

    def __init__(self, blockers: list[dict[str, Any]]) -> None:
        self.blockers = blockers
        codes = ", ".join(item.get("code", "UNKNOWN") for item in blockers)
        super().__init__(f"live paid-audit path refused: {codes}")


def _blocker(code: str, message: str, detail: Any = None) -> dict[str, Any]:
    return {"code": code, "message": message, "detail": detail}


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
) -> dict[str, Any]:
    blockers: list[dict[str, Any]] = []
    checks_out: dict[str, Any] = {}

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

    if ledger is None:
        blockers.append(_blocker("LEDGER_MISSING", "budget ledger is missing"))
        checks_out["budget_ok"] = False
    else:
        budget_ok = (
            abs(float(ledger.get("approved_budget_usd") or 0.0) - APPROVED_BUDGET_USD)
            <= 1e-9
            and abs(float(ledger.get("total_approved_spent_usd") or 0.0) - PRIOR_TOTAL_SPENT_USD)
            <= 1e-6
            and abs(
                float(ledger.get("total_approved_remaining_usd") or 0.0)
                - OVERALL_REMAINING_USD
            )
            <= 1e-6
            and len(ledger.get("attempts") or []) == 14
            and len(ledger.get("phase_authorisations") or []) == 2
        )
        checks_out["budget_ok"] = budget_ok
        if not budget_ok:
            blockers.append(
                _blocker(
                    "BUDGET_MISMATCH",
                    "budget ledger totals/attempt count changed from the approved state",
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
