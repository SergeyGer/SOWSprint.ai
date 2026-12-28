"""Preflight for the pending corrected-Revision-8 paid audit.

The corrected candidate is deliberately **not authorized**.  This module evaluates the
effective configuration, authorization record, candidate digest, budget and B28 checks and
blocks the live path unless every condition is satisfied.  The default prepared state is
``PENDING_OWNER_AUTHORIZATION`` and therefore must block.

No function here makes a model, network, store, audit-trail or publication call.
"""

from __future__ import annotations

from typing import Any

PHASE = "5.19-correction"
AUTHORISATION_ID = "SCENARIO-B-PHASE519-CORRECTION-REV8-THREE-CRITIC-AUDITS"
CONFIG_VERSION = "1.7.0"
PREVIOUS_CONFIG_VERSION = "1.6.0"
PHASE_CAP_USD = 3.0
APPROVED_BUDGET_USD = 24.0
PRIOR_TOTAL_SPENT_USD = 15.186967
OVERALL_REMAINING_USD = 8.813033
OLD_PHASE519_SPENT_USD = 0.087022
BLUEPRINT_VERSION = "1.4.0"
COMMERCIAL_RECORD = "5.18A-1"
REVISION_NUMBER = 8
PRIMARY_AUDITS = 1
DIAGNOSTIC_AUDITS = 2
CRITIC_CALLS = 3
ROLES = ("primary", "diagnostic", "diagnostic")
PENDING_STATUS = "PENDING_OWNER_AUTHORIZATION"
AUTHORIZED_STATUS = "AUTHORIZED"


class LiveCallRefused(RuntimeError):  # noqa: N818
    """The live paid-audit path was refused by the preflight gate."""

    def __init__(self, blockers: list[dict[str, Any]]) -> None:
        self.blockers = blockers
        codes = ", ".join(item.get("code", "UNKNOWN") for item in blockers)
        super().__init__(f"live paid-audit path refused: {codes}")


def _blocker(code: str, message: str, detail: Any = None) -> dict[str, Any]:
    return {"code": code, "message": message, "detail": detail}


def _stale_config_flags(config: dict[str, Any]) -> list[str]:
    flags: list[str] = []
    if config.get("live_config_version") != CONFIG_VERSION:
        flags.append(
            f"live_config_version={config.get('live_config_version')!r} is not the corrected "
            f"v{CONFIG_VERSION} configuration"
        )
    if config.get("previous_live_config_version") != PREVIOUS_CONFIG_VERSION:
        flags.append("previous_live_config_version is not the archived v1.6.0 configuration")
    if config.get("stale_phase_5_12c_permissions_excluded") is not True:
        flags.append("stale_phase_5_12c_permissions_excluded is not true")
    historical = config.get("historical_authorisations") or []
    for item in historical:
        if str(item.get("phase")) == "5.12C" and item.get("effective") is not False:
            flags.append("historical Phase 5.12C authorisation is still effective")
        if str(item.get("phase")) == "5.12C" and item.get("status") != "historical_superseded":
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


def _authorization_pending(authorization: dict[str, Any] | None) -> bool:
    if not authorization:
        return False
    status = str(authorization.get("status") or authorization.get("authorisation_status") or "")
    return status != AUTHORIZED_STATUS or authorization.get("authorised") is not True


def _authorization_effective(authorization: dict[str, Any] | None) -> bool:
    if not authorization:
        return False
    status = str(authorization.get("status") or authorization.get("authorisation_status") or "")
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


def evaluate_preflight(
    *,
    config: dict[str, Any] | None,
    authorization: dict[str, Any] | None,
    ledger: dict[str, Any] | None,
    candidate: dict[str, Any] | None,
    candidate_document_sha256: str | None,
    candidate_file_sha256: str | None = None,
    corrected_evidence_sha256: str | None = None,
    corrected_evidence_check: dict[str, Any] | None = None,
    b28_check: dict[str, Any] | None = None,
    projected_worst_case_total_usd: float | None = None,
    projected_worst_case_per_call_usd: float | None = None,
    audit_group_id: str | None = None,
    shown_digest: str | None = None,
    historical_invariants_ok: bool | None = None,
    expected_audit_group_id: str | None = None,
) -> dict[str, Any]:
    """Evaluate all preflight conditions; any failure blocks the live path."""
    blockers: list[dict[str, Any]] = []
    checks: dict[str, Any] = {}

    # Configuration: only the corrected, pending v1.7.0 configuration may be effective.
    if config is None:
        blockers.append(_blocker("CONFIG_MISSING", "corrected live configuration is missing"))
        checks["config_is_v1_7_0"] = False
        checks["stale_config_flags"] = []
    else:
        flags = _stale_config_flags(config)
        checks["config_is_v1_7_0"] = config.get("live_config_version") == CONFIG_VERSION
        checks["stale_config_flags"] = flags
        if flags:
            blockers.append(
                _blocker(
                    "STALE_CONFIG_EFFECTIVE",
                    "a stale configuration or stale Phase 5.12C permission is effective",
                    flags,
                )
            )
        proposed = (config.get("live_authorisation") or {})
        checks["config_authorisation_status"] = str(
            proposed.get("authorisation_status") or proposed.get("status") or ""
        )
        checks["config_authorised_calls_is_zero_pending"] = (
            proposed.get("critic_calls_authorised") == 0
            and proposed.get("authorised") is not True
        )
        checks["config_blueprint_version"] = (
            (config.get("approved_inputs") or {}).get("blueprint_version") == BLUEPRINT_VERSION
            and (config.get("approved_inputs") or {}).get("blueprint_sha256")
            == "02de7ade8a5bc250c18bba5dc72cf9267f540e6fc8ac1ee3771765500f5b3478"
        )
        checks["config_commercial_record"] = (
            (config.get("approved_inputs") or {}).get("commercial_record")
            in (None, COMMERCIAL_RECORD)
        )
        config_correction = config.get("b28_correction") or {}
        if (
            config_correction.get("document_sha256") not in (None, candidate_document_sha256)
            or (config_correction.get("corrected_evidence") or {}).get("sha256")
            not in (None, corrected_evidence_sha256)
        ):
            blockers.append(
                _blocker(
                    "DIGEST_MISMATCH",
                    "configuration digest/evidence pin does not equal the corrected candidate",
                    {
                        "config_document_sha256": config_correction.get("document_sha256"),
                        "candidate_document_sha256": candidate_document_sha256,
                        "config_evidence_sha256": (
                            config_correction.get("corrected_evidence") or {}
                        ).get("sha256"),
                        "actual_evidence_sha256": corrected_evidence_sha256,
                    },
                )
            )
        expected_group_from_config = (
            proposed.get("audit_group_id")
            or config_correction.get("audit_group_id")
            or expected_audit_group_id
        )
        checks["config_audit_group_id"] = expected_group_from_config
        checks["config_roles_preassigned"] = tuple(
            _role_list({"audit_plan": proposed.get("audit_plan") or {}})
        ) == ROLES
        checks["config_zero_other_permissions"] = all(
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
        if not checks["config_zero_other_permissions"]:
            blockers.append(
                _blocker(
                    "UNAUTHORIZED_EXTRA_PERMISSIONS",
                    "Legal, repair, regeneration, retry or extra-audit permissions must be zero",
                )
            )
        if not checks["config_roles_preassigned"]:
            blockers.append(
                _blocker(
                    "AUTHORIZATION_GROUP_MISMATCH",
                    "configuration must pre-assign exactly one primary and two diagnostics",
                )
            )
        if not checks["config_blueprint_version"]:
            blockers.append(
                _blocker(
                    "BLUEPRINT_MISMATCH",
                    "blueprint pin must be SOWB-BLUEPRINT-001 v1.4.0 with the frozen SHA-256",
                )
            )
        if not checks["config_commercial_record"]:
            blockers.append(
                _blocker("COMMERCIAL_RECORD_MISMATCH", "commercial record must be 5.18A-1")
            )

    # Authorization record: missing or pending must block.  A matching new SHA/group is
    # required even once the owner authorises.
    if authorization is None:
        blockers.append(_blocker("AUTHORIZATION_MISSING", "authorization record is missing"))
        checks["authorization_present"] = False
        checks["authorization_effective"] = False
        checks["authorization_matches_sha"] = False
        checks["authorization_matches_group"] = False
    else:
        checks["authorization_present"] = True
        checks["authorization_effective"] = _authorization_effective(authorization)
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
        elif not checks["authorization_effective"]:
            blockers.append(
                _blocker(
                    "AUTHORIZATION_NOT_EFFECTIVE",
                    "authorization is not an effective owner authorization",
                    {"status": authorization.get("status")},
                )
            )
        checks["authorization_matches_sha"] = (
            authorization.get("document_sha256") == candidate_document_sha256
            and authorization.get("document_sha256") is not None
        )
        if not checks["authorization_matches_sha"]:
            blockers.append(
                _blocker(
                    "AUTHORIZATION_SHA_MISMATCH",
                    "authorization does not match the corrected candidate document SHA-256",
                    {
                        "authorization_document_sha256": authorization.get("document_sha256"),
                        "candidate_document_sha256": candidate_document_sha256,
                    },
                )
            )
        config_group = (
            (config or {}).get("live_authorisation", {}).get("audit_group_id")
            or expected_audit_group_id
        )
        auth_plan = authorization.get("audit_plan") or {}
        auth_group = auth_plan.get("audit_group_id") or authorization.get("audit_group_id")
        checks["authorization_matches_group"] = bool(
            auth_group and config_group and auth_group == config_group
        )
        if not checks["authorization_matches_group"]:
            blockers.append(
                _blocker(
                    "AUTHORIZATION_GROUP_MISMATCH",
                    "authorization audit group does not match the pre-assigned group",
                    {"authorization_group": auth_group, "expected_group": config_group},
                )
            )
        roles = _role_list(authorization)
        if tuple(roles) != ROLES:
            blockers.append(
                _blocker(
                    "AUTHORIZATION_GROUP_MISMATCH",
                    "authorization roles must be exactly one primary and two diagnostics",
                    roles,
                )
            )
        if authorization.get("authorisation_id") != AUTHORISATION_ID:
            blockers.append(
                _blocker(
                    "AUTHORIZATION_GROUP_MISMATCH",
                    "authorization id is not the pre-assigned corrected-Revision-8 id",
                    authorization.get("authorisation_id"),
                )
            )

    if not candidate_document_sha256:
        blockers.append(
            _blocker("CANDIDATE_MISSING", "corrected candidate document digest is unavailable")
        )
    if shown_digest is not None and shown_digest != candidate_document_sha256:
        blockers.append(
            _blocker(
                "DIGEST_MISMATCH",
                "the displayed digest does not equal the corrected candidate document digest",
                {"shown": shown_digest, "corrected": candidate_document_sha256},
            )
        )
    if config is not None and candidate_document_sha256:
        config_correction = config.get("b28_correction") or {}
        if (
            config_correction.get("document_sha256") not in (None, candidate_document_sha256)
            or config_correction.get("old_document_sha256")
            not in (None, "58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d")
        ):
            blockers.append(
                _blocker(
                    "DIGEST_MISMATCH",
                    "configuration is not pinned to the corrected candidate and historical base",
                    {
                        "pin": config_correction.get("document_sha256"),
                        "candidate": candidate_document_sha256,
                    },
                )
            )
    if candidate is not None and candidate_document_sha256 is not None:
        from .scenario_b_fixtures import canonical_digest

        checks["candidate_digest_matches_document"] = (
            canonical_digest(candidate.get("document") or {}) == candidate_document_sha256
        )
        if not checks["candidate_digest_matches_document"]:
            blockers.append(
                _blocker(
                    "DIGEST_MISMATCH",
                    "candidate canonical document digest does not match the shown digest",
                )
            )
        checks["candidate_blueprint_commercial"] = (
            (candidate.get("document") or {}).get("blueprint_version") == BLUEPRINT_VERSION
            and candidate.get("commercial_record_version") == COMMERCIAL_RECORD
        )
        if not checks["candidate_blueprint_commercial"]:
            blockers.append(
                _blocker(
                    "BLUEPRINT_MISMATCH",
                    "candidate must remain Blueprint v1.4.0 / commercial record 5.18A-1",
                )
            )
        if candidate.get("candidate_state") != (
            "CANDIDATE_PENDING_OWNER_AUTHORIZATION_FOR_PAID_AUDIT"
        ):
            blockers.append(
                _blocker(
                    "CANDIDATE_STATE_MISMATCH",
                    "corrected candidate must remain pending owner authorization",
                    candidate.get("candidate_state"),
                )
            )

    # Budget: $3.00 from the existing overall remaining budget; no increase, no carry-over.
    checks["ledger_available"] = ledger is not None
    if ledger is None:
        blockers.append(_blocker("BUDGET_LEDGER_MISSING", "budget ledger is missing"))
    else:
        checks["ledger_approved_budget_usd"] = float(ledger.get("approved_budget_usd") or 0)
        checks["ledger_total_spent_usd"] = float(ledger.get("total_approved_spent_usd") or 0)
        checks["ledger_total_remaining_usd"] = float(
            ledger.get("total_approved_remaining_usd") or 0
        )
        checks["budget_totals_unchanged"] = (
            abs(checks["ledger_approved_budget_usd"] - APPROVED_BUDGET_USD) <= 1e-9
            and abs(checks["ledger_total_spent_usd"] - PRIOR_TOTAL_SPENT_USD) <= 1e-9
            and abs(checks["ledger_total_remaining_usd"] - OVERALL_REMAINING_USD) <= 1e-9
        )
        if not checks["budget_totals_unchanged"]:
            blockers.append(
                _blocker(
                    "BUDGET_BASELINE_MISMATCH",
                    "ledger totals differ from the preserved $15.186967 spent / $8.813033 remaining baseline",
                    {
                        "approved": checks["ledger_approved_budget_usd"],
                        "spent": checks["ledger_total_spent_usd"],
                        "remaining": checks["ledger_total_remaining_usd"],
                    },
                )
            )
        phase_authorisations = ledger.get("phase_authorisations") or []
        pending_entries = [
            item
            for item in phase_authorisations
            if item.get("authorisation_id") == AUTHORISATION_ID
        ]
        checks["ledger_pending_record_present"] = len(pending_entries) == 1
        checks["ledger_pending_record_unspent"] = bool(
            pending_entries
            and float(pending_entries[0].get("spent_usd") or 0) == 0.0
            and pending_entries[0].get("unspent") is True
        )
        if not checks["ledger_pending_record_present"]:
            blockers.append(
                _blocker(
                    "BUDGET_LEDGER_PENDING_RECORD_MISSING",
                    "ledger has no pending/unspent record for the corrected-Revision-8 audit",
                )
            )
        if not checks["ledger_pending_record_unspent"]:
            blockers.append(
                _blocker(
                    "BUDGET_LEDGER_PENDING_RECORD_NOT_UNSPENT",
                    "ledger pending record must be unspent",
                )
            )
        checks["ledger_old_phase519_spent_usd"] = round(
            sum(
                float(item.get("spent_usd") or 0)
                for item in ledger.get("attempts") or []
                if item.get("phase") == "5.19"
            ),
            6,
        )
        checks["ledger_old_phase519_spent_unchanged"] = (
            abs(checks["ledger_old_phase519_spent_usd"] - OLD_PHASE519_SPENT_USD) <= 1e-9
        )
        if not checks["ledger_old_phase519_spent_unchanged"]:
            blockers.append(
                _blocker(
                    "BUDGET_BASELINE_MISMATCH",
                    "historical Phase 5.19 spend changed",
                    checks["ledger_old_phase519_spent_usd"],
                )
            )

    cap_values = []
    if config is not None:
        proposed = config.get("live_authorisation") or {}
        cap_values.extend(
            [
                proposed.get("additional_cap_usd"),
                proposed.get("proposed_cap_usd"),
            ]
        )
    if authorization is not None:
        cap_values.extend(
            [
                authorization.get("additional_cap_usd"),
                authorization.get("cap_usd"),
            ]
        )
    cap = next((float(value) for value in cap_values if value is not None), None)
    checks["phase_cap_usd"] = cap
    checks["projected_worst_case_total_usd"] = projected_worst_case_total_usd
    checks["projected_worst_case_per_call_usd"] = projected_worst_case_per_call_usd
    if cap is None or abs(cap - PHASE_CAP_USD) > 1e-9:
        blockers.append(
            _blocker(
                "BUDGET_CAP_EXCEEDED",
                "phase cap must be exactly USD 3.00",
                cap,
            )
        )
    elif projected_worst_case_total_usd is None or projected_worst_case_total_usd > cap + 1e-9:
        blockers.append(
            _blocker(
                "BUDGET_CAP_EXCEEDED",
                "projected worst case exceeds the USD 3.00 phase cap",
                {
                    "cap": cap,
                    "projected": projected_worst_case_total_usd,
                },
            )
        )
    elif (
        ledger is not None
        and cap > float(ledger.get("total_approved_remaining_usd") or 0) + 1e-9
    ):
        blockers.append(
            _blocker(
                "BUDGET_CAP_EXCEEDED",
                "phase cap exceeds the existing overall remaining budget",
                {
                    "cap": cap,
                    "overall_remaining": ledger.get("total_approved_remaining_usd"),
                },
            )
        )

    # B28 + corrected evidence + historical preservation.
    if b28_check is None or b28_check.get("ok") is not True:
        blockers.append(
            _blocker(
                "B28_CHECK_FAILED",
                "B28 decision-history consistency check has not passed on the corrected candidate",
                None if b28_check is None else b28_check.get("findings"),
            )
        )
        checks["b28_ok"] = False
    else:
        checks["b28_ok"] = True
    if corrected_evidence_check is None or corrected_evidence_check.get("ok") is not True:
        blockers.append(
            _blocker(
                "EVIDENCE_MISMATCH",
                "corrected evidence has not passed the B28 history check",
            )
        )
        checks["corrected_evidence_ok"] = False
    else:
        checks["corrected_evidence_ok"] = True
    if not corrected_evidence_sha256:
        blockers.append(
            _blocker("EVIDENCE_MISMATCH", "corrected evidence SHA-256 is missing")
        )
    if historical_invariants_ok is not None:
        checks["historical_invariants_ok"] = historical_invariants_ok
        if not historical_invariants_ok:
            blockers.append(
                _blocker(
                    "HISTORICAL_INVARIANT_CHANGED",
                    "a frozen historical artifact, live row, audit or budget total changed",
                )
            )

    blocker_codes = [item["code"] for item in blockers]
    return {
        "phase": PHASE,
        "authorisation_id": AUTHORISATION_ID,
        "ready_for_live": not blockers,
        "blocked": bool(blockers),
        "blockers": blockers,
        "blocker_codes": blocker_codes,
        "checks": checks,
        "paid_calls_made_by_preflight": 0,
        "network_calls_made_by_preflight": 0,
        "candidate": {
            "document_sha256": candidate_document_sha256,
            "file_sha256": candidate_file_sha256,
            "displayed_digest": shown_digest if shown_digest is not None else candidate_document_sha256,
        },
        "expected_audit_group_id": expected_audit_group_id,
        "agent_observed_group_id": audit_group_id,
        "status": "BLOCKED_AWAITING_OWNER_AUTHORIZATION" if blockers else "READY_FOR_PAID_CALLS",
        "note": (
            "This preflight never spends money. The prepared state is pending owner "
            "authorization and must refuse the live path."
        ),
    }


def assert_live_allowed(preflight: dict[str, Any]) -> None:
    """Raise :class:`LiveCallRefused` unless the preflight is completely clear."""
    if preflight.get("ready_for_live") is not True or preflight.get("blockers"):
        raise LiveCallRefused(list(preflight.get("blockers") or []))
