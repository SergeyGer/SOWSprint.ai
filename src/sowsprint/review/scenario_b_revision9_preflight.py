"""Preflight for the pending Scenario B Revision 9 paid audit (Phase 5.20A / 5.20B).

The Revision 9 candidate is deliberately **not authorized**.  This module evaluates the
effective v1.8.0 configuration, the pending authorization record, the candidate/evidence
digests, the transfer of the B28 correction, the budget cap, the refusal of the old v1.7
corrected-Revision-8 re-audit and the historical invariants.  It blocks the live path
unless every condition is satisfied (and still blocks while the owner decision is pending).

No function here makes a model, network, store, audit-trail or publication call.
"""

from __future__ import annotations

from typing import Any

PHASE = "5.20A"
PLANNED_PHASE = "5.20B"
CONFIG_VERSION = "1.8.0"
PREVIOUS_CONFIG_VERSION = "1.6.0"
AUTHORISATION_ID = "SCENARIO-B-PHASE520B-REV9-THREE-CRITIC-AUDITS"
PHASE_CAP_USD = 3.0
APPROVED_BUDGET_USD = 24.0
PRIOR_TOTAL_SPENT_USD = 15.186967
OVERALL_REMAINING_USD = 8.813033
COMMERCIAL_RECORD = "5.20A-1"
REVISION_NUMBER = 9
REVISION_INDEX = 8
REVISION_LABEL = "Revision 9"
BLUEPRINT_VERSION = "1.4.0"
BLUEPRINT_SHA256 = (
    "02de7ade8a5bc250c18bba5dc72cf9267f540e6fc8ac1ee3771765500f5b3478"
)
PRIMARY_AUDITS = 1
DIAGNOSTIC_AUDITS = 2
CRITIC_CALLS = 3
ROLES = ("primary", "diagnostic", "diagnostic")
PENDING_STATUS = "PENDING_OWNER_AUTHORIZATION"
AUTHORIZED_STATUS = "AUTHORIZED"
V17_CORRECTED_SHA = (
    "c64efa0b59f360b724bc4b8acaf1d2b1e926a024cf38a02c099369dcd5f71023"
)
V17_AUDIT_GROUP = "audit-group-106519d226d4b31c"


class LiveCallRefused(RuntimeError):  # noqa: N818
    """The live paid-audit path was refused by the preflight gate."""

    def __init__(self, blockers: list[dict[str, Any]]) -> None:
        self.blockers = blockers
        codes = ", ".join(item.get("code", "UNKNOWN") for item in blockers)
        super().__init__(f"live paid-audit path refused: {codes}")


def _blocker(code: str, message: str, detail: Any = None) -> dict[str, Any]:
    return {"code": code, "message": message, "detail": detail}


def _authorization_pending(authorization: dict[str, Any] | None) -> bool:
    if not authorization:
        return False
    status = str(
        authorization.get("status") or authorization.get("authorisation_status") or ""
    )
    return status != AUTHORIZED_STATUS or authorization.get("authorised") is not True


def _authorization_effective(authorization: dict[str, Any] | None) -> bool:
    if not authorization:
        return False
    status = str(
        authorization.get("status") or authorization.get("authorisation_status") or ""
    )
    return (
        status == AUTHORIZED_STATUS
        and authorization.get("authorised") is True
        and authorization.get("authorised_by") == "owner"
        and authorization.get("pending_owner_decision") is not True
    )


def _role_list(authorization: dict[str, Any]) -> list[str]:
    plan = authorization.get("audit_plan") or {}
    roles = plan.get("roles_pre_assigned") or authorization.get("roles_pre_assigned") or []
    if isinstance(roles, list):
        return [
            str(item.get("role") if isinstance(item, dict) else item) for item in roles
        ]
    if isinstance(roles, dict):
        return [str(roles[key]) for key in sorted(roles, key=lambda item: int(item))]
    return []


def _stale_config_flags(config: dict[str, Any]) -> list[str]:
    flags: list[str] = []
    if config.get("live_config_version") != CONFIG_VERSION:
        flags.append(
            f"live_config_version={config.get('live_config_version')!r} is not the pending "
            f"v{CONFIG_VERSION} Revision 9 configuration"
        )
    if config.get("previous_live_config_version") != PREVIOUS_CONFIG_VERSION:
        flags.append(
            "previous_live_config_version is not the preserved effective v1.6.0 configuration"
        )
    if config.get("stale_phase_5_12c_permissions_excluded") is not True:
        flags.append("stale_phase_5_12c_permissions_excluded is not true")
    if config.get("inactive_pending_config_versions") != ["1.7.0"]:
        flags.append("v1.7.0 must be recorded as the inactive refused configuration")
    historical = config.get("historical_authorisations") or []
    for item in historical:
        if str(item.get("phase")) == "5.12C":
            if item.get("effective") is not False:
                flags.append("historical Phase 5.12C authorisation is still effective")
            if item.get("status") != "historical_superseded":
                flags.append("historical Phase 5.12C authorisation is not marked superseded")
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
    ):
        if guards.get(key) != expected:
            flags.append(f"guards.{key} must be {expected!r}")
    return flags


def evaluate_preflight(
    *,
    config: dict[str, Any] | None,
    authorization: dict[str, Any] | None,
    ledger: dict[str, Any] | None,
    candidate: dict[str, Any] | None,
    candidate_document_sha256: str | None,
    evidence_sha256: str | None,
    expected_audit_group_id: str | None,
    checks: dict[str, Any] | None,
    historical: dict[str, Any] | None,
    refusal_record: dict[str, Any] | None,
    request_check: dict[str, Any] | None = None,
    clarification_provenance: dict[str, Any] | None = None,
    projected_worst_case_total_usd: float | None = None,
    projected_worst_case_per_call_usd: float | None = None,
    shown_digest: str | None = None,
) -> dict[str, Any]:
    """Evaluate all preflight conditions; any failure blocks the live path."""
    blockers: list[dict[str, Any]] = []
    checks_out: dict[str, Any] = {}

    # Configuration: only the pending Revision 9 v1.8.0 configuration may be effective.
    if config is None:
        blockers.append(_blocker("CONFIG_MISSING", "Revision 9 live configuration is missing"))
        checks_out["config_is_v1_8_0"] = False
        checks_out["stale_config_flags"] = []
    else:
        flags = _stale_config_flags(config)
        checks_out["config_is_v1_8_0"] = (
            config.get("live_config_version") == CONFIG_VERSION
        )
        checks_out["stale_config_flags"] = flags
        if flags:
            blockers.append(
                _blocker(
                    "STALE_CONFIG_EFFECTIVE",
                    "a stale configuration, v1.7 pending config or stale Phase 5.12C "
                    "permission is effective",
                    flags,
                )
            )
        proposed = config.get("live_authorisation") or {}
        checks_out["config_authorisation_status"] = str(
            proposed.get("authorisation_status") or proposed.get("status") or ""
        )
        checks_out["config_authorised_calls_is_zero_pending"] = (
            proposed.get("critic_calls_authorised") == 0
            and proposed.get("authorised") is not True
        )
        if not checks_out["config_authorised_calls_is_zero_pending"]:
            blockers.append(
                _blocker(
                    "UNAUTHORIZED_CALLS",
                    "the pending v1.8.0 configuration must authorize zero calls",
                )
            )
        checks_out["config_blueprint_version"] = (
            (config.get("approved_inputs") or {}).get("blueprint_version")
            == BLUEPRINT_VERSION
            and (config.get("approved_inputs") or {}).get("blueprint_sha256")
            == BLUEPRINT_SHA256
        )
        if not checks_out["config_blueprint_version"]:
            blockers.append(
                _blocker(
                    "BLUEPRINT_MISMATCH",
                    "blueprint pin must be SOWB-BLUEPRINT-001 v1.4.0 with the frozen SHA-256",
                )
            )
        checks_out["config_commercial_record"] = (
            (config.get("approved_inputs") or {}).get("commercial_record")
            == COMMERCIAL_RECORD
        )
        if not checks_out["config_commercial_record"]:
            blockers.append(
                _blocker(
                    "COMMERCIAL_RECORD_MISMATCH",
                    "commercial record must be 5.20A-1",
                )
            )
        revision9 = config.get("revision_9") or {}
        config_doc_sha = revision9.get("document_sha256") or (
            config.get("b28_correction") or {}
        ).get("document_sha256")
        config_evidence_sha = (revision9.get("evidence") or {}).get("sha256") or (
            config.get("b28_correction") or {}
        ).get("corrected_evidence", {}).get("sha256")
        checks_out["config_document_pin_matches"] = (
            config_doc_sha == candidate_document_sha256
        )
        checks_out["config_evidence_pin_matches"] = config_evidence_sha == evidence_sha256
        if not checks_out["config_document_pin_matches"] or not checks_out[
            "config_evidence_pin_matches"
        ]:
            blockers.append(
                _blocker(
                    "DIGEST_MISMATCH",
                    "configuration digest/evidence pin does not equal the Revision 9 "
                    "candidate and evidence",
                    {
                        "config_document_sha256": config_doc_sha,
                        "candidate_document_sha256": candidate_document_sha256,
                        "config_evidence_sha256": config_evidence_sha,
                        "actual_evidence_sha256": evidence_sha256,
                    },
                )
            )
        checks_out["config_audit_group_id"] = proposed.get("audit_group_id")
        checks_out["config_roles_preassigned"] = tuple(
            _role_list({"audit_plan": proposed.get("audit_plan") or {}})
        ) == ROLES
        if not checks_out["config_roles_preassigned"]:
            blockers.append(
                _blocker(
                    "AUTHORIZATION_GROUP_MISMATCH",
                    "configuration must pre-assign exactly one primary and two diagnostics",
                )
            )
        checks_out["config_zero_other_permissions"] = all(
            int(proposed.get(key) or 0) == 0
            for key in (
                "legal_calls_authorised",
                "full_regenerations_authorised",
                "repair_cycles_authorised",
                "additional_audits_authorised",
                "retries_authorised",
                "token_limit_increases_authorised",
            )
        )
        if not checks_out["config_zero_other_permissions"]:
            blockers.append(
                _blocker(
                    "UNAUTHORIZED_EXTRA_PERMISSIONS",
                    "Legal, repair, regeneration, retry or extra-audit permissions must be zero",
                )
            )
        checks_out["config_numeric_cap"] = proposed.get("additional_cap_usd") == PHASE_CAP_USD
        if not checks_out["config_numeric_cap"]:
            blockers.append(
                _blocker(
                    "CAP_EXCEEDED",
                    "the planned Revision 9 phase cap must be exactly USD 3.00",
                    proposed.get("additional_cap_usd"),
                )
            )

    # Authorization record: missing or pending must block.
    if authorization is None:
        blockers.append(_blocker("AUTHORIZATION_MISSING", "authorization record is missing"))
        checks_out["authorization_present"] = False
        checks_out["authorization_effective"] = False
        checks_out["authorization_matches_sha"] = False
        checks_out["authorization_matches_group"] = False
    else:
        checks_out["authorization_present"] = True
        checks_out["authorization_effective"] = _authorization_effective(authorization)
        if _authorization_pending(authorization):
            blockers.append(
                _blocker(
                    "AUTHORIZATION_PENDING",
                    "authorization status is pending owner decision; paid calls are refused",
                    {
                        "status": authorization.get("status")
                        or authorization.get("authorisation_status"),
                        "authorised": authorization.get("authorised"),
                    },
                )
            )
        elif not checks_out["authorization_effective"]:
            blockers.append(
                _blocker(
                    "AUTHORIZATION_NOT_EFFECTIVE",
                    "authorization is not an effective owner authorization",
                    {"status": authorization.get("status")},
                )
            )
        checks_out["authorization_matches_sha"] = (
            authorization.get("document_sha256") == candidate_document_sha256
            and authorization.get("document_sha256") is not None
        )
        if not checks_out["authorization_matches_sha"]:
            blockers.append(
                _blocker(
                    "AUTHORIZATION_SHA_MISMATCH",
                    "authorization does not match the Revision 9 candidate document SHA-256",
                    {
                        "authorization_document_sha256": authorization.get(
                            "document_sha256"
                        ),
                        "candidate_document_sha256": candidate_document_sha256,
                    },
                )
            )
        auth_group = (authorization.get("audit_plan") or {}).get(
            "audit_group_id"
        ) or authorization.get("audit_group_id")
        checks_out["authorization_matches_group"] = bool(
            auth_group
            and expected_audit_group_id
            and auth_group == expected_audit_group_id
        )
        if not checks_out["authorization_matches_group"]:
            blockers.append(
                _blocker(
                    "AUTHORIZATION_GROUP_MISMATCH",
                    "authorization audit group does not match the pre-assigned Revision 9 group",
                    {
                        "authorization_group": auth_group,
                        "expected_group": expected_audit_group_id,
                    },
                )
            )
        if tuple(_role_list(authorization)) != ROLES:
            blockers.append(
                _blocker(
                    "AUTHORIZATION_GROUP_MISMATCH",
                    "authorization roles must be exactly one primary and two diagnostics",
                    _role_list(authorization),
                )
            )
        if authorization.get("authorisation_id") != AUTHORISATION_ID:
            blockers.append(
                _blocker(
                    "AUTHORIZATION_GROUP_MISMATCH",
                    "authorization id is not the pre-assigned Revision 9 id",
                    authorization.get("authorisation_id"),
                )
            )
        if int(authorization.get("critic_calls_authorised") or 0) != 0 and _authorization_pending(
            authorization
        ):
            blockers.append(
                _blocker(
                    "UNAUTHORIZED_CALLS",
                    "pending authorization must allow zero Critic calls",
                )
            )
        checks_out["authorization_zero_inherited_permissions"] = all(
            int(authorization.get(key) or 0) == 0
            for key in (
                "legal_calls_authorised",
                "full_regenerations_authorised",
                "repair_cycles_authorised",
                "additional_audits_authorised",
                "retries_authorised",
                "token_limit_increases_authorised",
                "critic_calls_authorised",
            )
        )
        if not checks_out["authorization_zero_inherited_permissions"]:
            blockers.append(
                _blocker(
                    "UNAUTHORIZED_EXTRA_PERMISSIONS",
                    "pending authorization must inherit no calls, retries, repair, generation, "
                    "Legal or token-limit permissions",
                )
            )

    if not candidate_document_sha256:
        blockers.append(
            _blocker("CANDIDATE_MISSING", "Revision 9 candidate document digest is unavailable")
        )
    if shown_digest is not None and shown_digest != candidate_document_sha256:
        blockers.append(
            _blocker(
                "DIGEST_MISMATCH",
                "the displayed digest does not equal the Revision 9 candidate document digest",
                {"shown": shown_digest, "candidate": candidate_document_sha256},
            )
        )
    if candidate is not None and candidate_document_sha256 is not None:
        from .scenario_b_fixtures import canonical_digest

        checks_out["candidate_digest_matches_document"] = (
            canonical_digest(candidate.get("document") or {}) == candidate_document_sha256
        )
        if not checks_out["candidate_digest_matches_document"]:
            blockers.append(
                _blocker(
                    "DIGEST_MISMATCH",
                    "candidate canonical document digest does not match the shown digest",
                )
            )
        checks_out["candidate_blueprint_commercial"] = (
            (candidate.get("document") or {}).get("blueprint_version")
            == BLUEPRINT_VERSION
            and candidate.get("commercial_record_version") == COMMERCIAL_RECORD
        )
        if not checks_out["candidate_blueprint_commercial"]:
            blockers.append(
                _blocker(
                    "BLUEPRINT_MISMATCH",
                    "candidate must remain Blueprint v1.4.0 / commercial record 5.20A-1",
                )
            )
        checks_out["candidate_state_pending"] = candidate.get("candidate_state") == (
            "CANDIDATE_PENDING_OWNER_AUTHORIZATION_FOR_PAID_AUDIT"
        )
        if not checks_out["candidate_state_pending"]:
            blockers.append(
                _blocker(
                    "CANDIDATE_STATE_MISMATCH",
                    "Revision 9 candidate must remain pending owner authorization",
                    candidate.get("candidate_state"),
                )
            )
        checks_out["candidate_revision_9"] = (
            candidate.get("revision_number") == REVISION_NUMBER
            and candidate.get("revision_index") == REVISION_INDEX
            and candidate.get("revision_label") == REVISION_LABEL
        )
        if not checks_out["candidate_revision_9"]:
            blockers.append(
                _blocker(
                    "REVISION_MISMATCH",
                    "candidate must identify as user-facing Revision 9 / index 8",
                )
            )
        parent = candidate.get("parent") or {}
        checks_out["parent_binding_44cf6f11_0022"] = (
            parent.get("document_sha256")
            == "58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d"
            and parent.get("snapshot_digest")
            == "44cf6f11bc2ee5c4dd9132e02ae117f282eb7970d99b55a0983620fd4d268ff1"
            and parent.get("audit_entry_id") == "0022-audit-f2d51a2ab527fc2d"
        )
        if not checks_out["parent_binding_44cf6f11_0022"]:
            blockers.append(
                _blocker(
                    "PARENT_MISMATCH",
                    "Revision 9 must bind to saved Revision 8 snapshot digest 44cf6f11 and "
                    "primary audit 0022",
                )
            )

    # Budget: $3.00 provisional cap from the existing overall remaining; no increase.
    checks_out["ledger_available"] = ledger is not None
    if ledger is None:
        blockers.append(_blocker("BUDGET_LEDGER_MISSING", "budget ledger is missing"))
    else:
        checks_out["ledger_approved_budget_usd"] = float(
            ledger.get("approved_budget_usd") or 0
        )
        checks_out["ledger_total_spent_usd"] = float(
            ledger.get("total_approved_spent_usd") or 0
        )
        checks_out["ledger_total_remaining_usd"] = float(
            ledger.get("total_approved_remaining_usd") or 0
        )
        checks_out["budget_totals_unchanged"] = (
            abs(checks_out["ledger_approved_budget_usd"] - APPROVED_BUDGET_USD) <= 1e-9
            and abs(checks_out["ledger_total_spent_usd"] - PRIOR_TOTAL_SPENT_USD) <= 1e-9
            and abs(checks_out["ledger_total_remaining_usd"] - OVERALL_REMAINING_USD)
            <= 1e-9
        )
        if not checks_out["budget_totals_unchanged"]:
            blockers.append(
                _blocker(
                    "BUDGET_BASELINE_MISMATCH",
                    "ledger totals differ from the preserved $15.186967 spent / $8.813033 "
                    "remaining baseline",
                    {
                        "approved": checks_out["ledger_approved_budget_usd"],
                        "spent": checks_out["ledger_total_spent_usd"],
                        "remaining": checks_out["ledger_total_remaining_usd"],
                    },
                )
            )
        checks_out["ledger_attempts_count"] = len(ledger.get("attempts") or [])
        checks_out["ledger_phase_authorisations_count"] = len(
            ledger.get("phase_authorisations") or []
        )
        if checks_out["ledger_attempts_count"] != 14 or (
            checks_out["ledger_phase_authorisations_count"] != 2
        ):
            blockers.append(
                _blocker(
                    "BUDGET_LEDGER_CHANGED",
                    "the append-only Phase 5.19 budget ledger must remain at 14 attempts and "
                    "2 phase authorisations for Phase 5.20A",
                )
            )
        checks_out["ledger_v17_refusal_recorded_not_authorized"] = not any(
            item.get("authorisation_id")
            == "SCENARIO-B-PHASE519-CORRECTION-REV8-THREE-CRITIC-AUDITS"
            and item.get("authorised") is True
            for item in ledger.get("phase_authorisations") or []
        )
    if projected_worst_case_total_usd is None:
        blockers.append(
            _blocker("CAP_EXCEEDED", "projected worst-case total for the planned audit is missing")
        )
    else:
        checks_out["projected_worst_case_total_usd"] = float(projected_worst_case_total_usd)
        checks_out["projected_worst_case_per_call_usd"] = (
            float(projected_worst_case_per_call_usd)
            if projected_worst_case_per_call_usd is not None
            else None
        )
        checks_out["cap_usd"] = PHASE_CAP_USD
        checks_out["fits_phase_cap"] = (
            float(projected_worst_case_total_usd) <= PHASE_CAP_USD + 1e-9
        )
        checks_out["fits_overall_budget"] = (
            float(projected_worst_case_total_usd) <= OVERALL_REMAINING_USD + 1e-9
        )
        if not checks_out["fits_phase_cap"]:
            blockers.append(
                _blocker(
                    "CAP_EXCEEDED",
                    "projected worst-case total exceeds the USD 3.00 provisional cap",
                    {
                        "projected": projected_worst_case_total_usd,
                        "cap": PHASE_CAP_USD,
                    },
                )
            )
        if not checks_out["fits_overall_budget"]:
            blockers.append(
                _blocker(
                    "CAP_EXCEEDED",
                    "projected worst-case total exceeds the existing overall remaining budget",
                )
            )

    # Evidence: must be the pinned updated set and free of stale commercial formulations.
    if checks is None:
        blockers.append(_blocker("CHECKS_MISSING", "Revision 9 deterministic checks are missing"))
    else:
        revision9_checks = checks.get("revision_9") or {}
        checks_out["checks_ok"] = bool((revision9_checks.get("check") or {}).get("ok"))
        checks_out["no_stale_evidence"] = not (
            revision9_checks.get("stale_evidence_findings") or []
        )
        if not checks_out["checks_ok"]:
            blockers.append(
                _blocker(
                    "CHECKS_FAILED",
                    "Revision 9 deterministic checks failed",
                    (revision9_checks.get("check") or {}).get("errors"),
                )
            )
        if not checks_out["no_stale_evidence"]:
            blockers.append(
                _blocker(
                    "STALE_EVIDENCE",
                    "the updated evidence still carries a stale commercial formulation",
                    revision9_checks.get("stale_evidence_findings"),
                )
            )
    if historical is None or not historical.get("ok"):
        blockers.append(
            _blocker(
                "HISTORICAL_INVARIANT_CHANGED",
                "historical artifacts/candidates/audits are not verified unchanged",
            )
        )
        checks_out["historical_invariants_ok"] = False
    else:
        checks_out["historical_invariants_ok"] = True

    if refusal_record is None:
        blockers.append(
            _blocker(
                "V17_REFUSAL_MISSING",
                "the separate refusal record for the corrected Revision 8 re-audit is missing",
            )
        )
    else:
        checks_out["v17_refusal_ok"] = (
            refusal_record.get("decision") in {"OWNER_DECLINED", "REFUSED", "NOT_AUTHORIZED"}
            and refusal_record.get("document_sha256") == V17_CORRECTED_SHA
            and refusal_record.get("audit_group_id") == V17_AUDIT_GROUP
            and int(refusal_record.get("critic_calls_authorised") or 0) == 0
            and float(refusal_record.get("spent_usd") or 0) == 0.0
            and int(refusal_record.get("calls_made") or 0) == 0
        )
        if not checks_out["v17_refusal_ok"]:
            blockers.append(
                _blocker(
                    "V17_REFUSAL_INVALID",
                    "the v1.7 corrected Revision 8 re-audit refusal must record zero calls/spend",
                )
            )
    if request_check is not None:
        checks_out["critic_request_ok"] = bool(request_check.get("ok"))
        checks_out["critic_request_no_stale_formulations"] = not (
            request_check.get("stale_findings") or []
        )
        if not checks_out["critic_request_ok"]:
            blockers.append(
                _blocker(
                    "STALE_REQUEST",
                    "the actual Critic request contains stale commercial formulations or lacks "
                    "the updated clauses/evidence",
                    request_check,
                )
            )
    if clarification_provenance is not None:
        checks_out["clarification_provenance_ok"] = bool(
            clarification_provenance.get("ok")
        )
        if not checks_out["clarification_provenance_ok"]:
            blockers.append(
                _blocker(
                    "CLARIFICATION_PROVENANCE_MISMATCH",
                    "OD-2/OD-3 clarification answers/provenance are not verified applied",
                )
            )

    return {
        "phase": PHASE,
        "planned_live_phase": PLANNED_PHASE,
        "ready_for_live": not blockers,
        "blocked": bool(blockers),
        "blockers": blockers,
        "blocker_codes": sorted({str(item["code"]) for item in blockers}),
        "checks": checks_out,
        "paid_calls_made_by_preflight": 0,
        "network_calls_made_by_preflight": 0,
        "note": (
            "This preflight never spends money. The prepared state is pending owner "
            "authorization and must refuse the live path."
        ),
    }


def assert_live_allowed(preflight: dict[str, Any]) -> None:
    """Raise before any paid call unless every preflight condition is satisfied."""
    if not preflight.get("ready_for_live"):
        raise LiveCallRefused(list(preflight.get("blockers") or []))
