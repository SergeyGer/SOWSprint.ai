"""Phase 5.20B Attempt 02 (Revision 9, same frozen inputs) preconditions and journal.

This module is deliberately read-only with respect to the live Scenario B stores,
audit trail and budget.  It implements the separate Attempt 02 authorization and
append-only call journal, the shared USD 3.00 Phase 5.20B cap, restart-safe
reservation/settlement rules, attempt-history normalization and a read-only
Workspace status helper.  No function here makes a model or network call.

Attempt 01 (``SCENARIO-B-PHASE520B-REV9A1-THREE-CRITIC-AUDITS``) is closed.  It
must never be accepted for a new call, and its unused ordinals 2/3 must never be
reused.  The new attempt has its own authorization ID, its own journal and its own
ordinals 1..3, while the phase cap remains one shared USD 3.00 cap.
"""

from __future__ import annotations

import copy
import fcntl
import json
import pathlib
import sqlite3
from datetime import UTC, datetime
from typing import Any

from . import scenario_b as sb
from . import scenario_b_phase520b_mandate as mandate
from . import scenario_b_revision9_a1_preflight as preflight

PHASE = "5.20B"
ATTEMPT_NUMBER = 2
ATTEMPT_ID = "SCENARIO-B-PHASE520B-REV9A1-ATTEMPT-02"
CLOSED_ATTEMPT_NUMBER = 1
CLOSED_AUTHORIZATION_ID = "SCENARIO-B-PHASE520B-REV9A1-THREE-CRITIC-AUDITS"
PHASE_CAP_USD = 3.0
APPROVED_BUDGET_USD = 24.0
PRIOR_TOTAL_SPENT_USD = 15.186967
OVERALL_REMAINING_BEFORE_USD = 8.813033
CRITIC_CALLS = 3
CRITIC_MODEL = "gpt-6.1-terra"
CRITIC_PROVIDER = "openai"
MAX_OUTPUT_TOKENS_PER_CALL = 12_000
ATTEMPT_ROLES = {1: "primary", 2: "diagnostic", 3: "diagnostic"}
OBSERVED_ATTEMPT01_AUDIT_ORDINALS = (1,)
CLOSED_UNUSED_ORDINALS = (2, 3)
ATTEMPT_SESSION_IDS = {
    1: "phase520b-attempt02-live-1",
    2: "phase520b-attempt02-live-2",
    3: "phase520b-attempt02-live-3",
}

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
EXPECTED_WORST_CASE_PER_CALL_USD = 0.28657
EXPECTED_WORST_CASE_TOTAL_USD = 0.85971

EXPECTED_ROW9_AUDIT_ID = "audit-354afa7fe7b5483d"
EXPECTED_ATTEMPT01_AUDIT_ENTRY_IDS = (
    "0027-freeze-audit-354afa7fe7b5483d",
    "0028-audit-354afa7fe7b5483d",
)
EXPECTED_NEW_AUDIT_ENTRY_IDS = (
    "0029-freeze-audit-354afa7fe7b5483d",
    "0030-audit-354afa7fe7b5483d",
    "0031-freeze-audit-354afa7fe7b5483d",
    "0032-audit-354afa7fe7b5483d",
    "0033-freeze-audit-354afa7fe7b5483d",
    "0034-audit-354afa7fe7b5483d",
)
BASE_AUDIT_RECORD_COUNT = 28
BASE_ATTEMPT_COUNT = 15
BASE_PHASE_ATTEMPT_COUNT = 1
BASE_PHASE_SPENT_USD = 0.0
BASE_TOTAL_SPENT_USD = 15.186967
BASE_REMAINING_USD = 8.813033
BASE_CLARIFICATION_COUNT = 16
BASE_OPEN_CLARIFICATIONS = 0

NOT_COMPLETED_TEXT = "Audit not completed. Document quality not assessed."
NOT_COMPLETED_TEXT_RU = "Audit not completed. Document quality not assessed."
QUALITY_PLACEHOLDER_EXCLUDED = True


class AttemptJournalError(RuntimeError):
    """The Attempt 02 journal is corrupt, ambiguous or belongs to another attempt."""


class AttemptMandateRefused(RuntimeError):  # noqa: N818
    """A prospective Attempt 02 call was refused by the attempt-aware gate."""

    def __init__(self, result: dict[str, Any]) -> None:
        self.result = result
        codes = ", ".join(result.get("blocker_codes") or [])
        super().__init__(f"Attempt 02 paid call refused: {codes}")


class AttemptHistoryError(RuntimeError):
    """Attempt history is corrupt, duplicated or would be rewritten."""


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def _block(code: str, message: str, detail: Any = None) -> dict[str, Any]:
    return {"code": code, "message": message, "detail": detail}


def _inner(record: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    if not isinstance(record, dict):
        return {}, {}
    inner = record.get("authorization")
    if isinstance(inner, dict):
        return inner, record
    return record, {}


def _close(value: Any, expected: float, tolerance: float = 1e-9) -> bool:
    try:
        return abs(float(value) - expected) <= tolerance
    except (TypeError, ValueError):
        return False


def _authorization_issues(
    inner: dict[str, Any], wrapper: dict[str, Any]
) -> tuple[list[dict[str, Any]], dict[str, bool]]:
    blockers: list[dict[str, Any]] = []
    checks: dict[str, bool] = {}

    def check(name: str, condition: bool, code: str, message: str) -> None:
        checks[name] = bool(condition)
        if not condition:
            blockers.append(_block(code, message))

    if not inner:
        blockers.append(_block("ATTEMPT_AUTHORIZATION_MISSING", "Attempt 02 authorization is missing"))
        checks["attempt_authorization_present"] = False
        return blockers, checks
    checks["attempt_authorization_present"] = True

    authorization_id = str(inner.get("authorisation_id") or inner.get("authorization_id") or "")
    wrapper_id = str(
        wrapper.get("authorization_id")
        or wrapper.get("authorisation_id")
        or authorization_id
    )
    wrapper_attempt = wrapper.get("attempt", inner.get("attempt"))
    status = str(inner.get("status") or inner.get("authorisation_status") or "")
    plan = inner.get("audit_plan") if isinstance(inner.get("audit_plan"), dict) else {}
    closes = inner.get("closes_attempt") if isinstance(inner.get("closes_attempt"), dict) else {}

    if authorization_id == CLOSED_AUTHORIZATION_ID or wrapper_id == CLOSED_AUTHORIZATION_ID:
        blockers.append(
            _block(
                "OLD_AUTHORIZATION_NOT_ACCEPTED",
                "the closed Attempt 01 authorization is not valid for Attempt 02",
                CLOSED_AUTHORIZATION_ID,
            )
        )
    check(
        "attempt_authorization_id",
        authorization_id == ATTEMPT_ID and wrapper_id == ATTEMPT_ID,
        "ATTEMPT_AUTHORIZATION_ID_MISMATCH",
        "authorization id is not the exact Attempt 02 id",
    )
    check(
        "attempt_membership",
        int(inner.get("attempt") or 0) == ATTEMPT_NUMBER
        and int(wrapper_attempt or 0) == ATTEMPT_NUMBER,
        "ATTEMPT_NUMBER_MISMATCH",
        "authorization membership is not attempt 2",
    )
    check(
        "attempt_authorization_phase",
        str(inner.get("phase") or "") == PHASE,
        "ATTEMPT_AUTHORIZATION_PHASE",
        "authorization phase is not 5.20B",
    )
    check(
        "attempt_authorization_status",
        status == "AUTHORIZED"
        and inner.get("authorised") is True
        and inner.get("authorised_by") == "owner"
        and inner.get("pending_owner_decision") is not True,
        "ATTEMPT_AUTHORIZATION_STATUS",
        "authorization is not an effective owner authorization",
    )
    check(
        "attempt_authorization_scope",
        int(inner.get("critic_calls_authorised") or 0) == CRITIC_CALLS
        and int(inner.get("primary_audits") or 0) == 1
        and int(inner.get("diagnostic_audits") or 0) == 2
        and list(inner.get("authorised_call_ordinals") or []) == [1, 2, 3]
        and int(inner.get("planned_critic_calls") or 0) == CRITIC_CALLS,
        "ATTEMPT_AUTHORIZATION_SCOPE",
        "authorization must grant exactly one primary and two diagnostic calls",
    )
    check(
        "attempt_authorization_model",
        inner.get("critic_model", CRITIC_MODEL) == CRITIC_MODEL
        and inner.get("critic_provider", CRITIC_PROVIDER) == CRITIC_PROVIDER
        and int(inner.get("max_output_tokens_per_call") or 0)
        == MAX_OUTPUT_TOKENS_PER_CALL,
        "ATTEMPT_AUTHORIZATION_MODEL",
        "authorization model/provider/max-output does not match the frozen call",
    )
    forbidden = {
        "retries_authorised": 0,
        "legal_calls_authorised": 0,
        "repair_cycles_authorised": 0,
        "full_regenerations_authorised": 0,
        "additional_audits_authorised": 0,
        "integration_calls_authorised": 0,
        "token_limit_increases_authorised": 0,
        "external_calls": 0,
        "external_read_calls": 0,
        "external_writes": 0,
    }
    check(
        "attempt_authorization_forbidden_scopes",
        all(int(inner.get(key) or 0) == 0 for key in forbidden),
        "ATTEMPT_AUTHORIZATION_SCOPE",
        "retry/legal/repair/regeneration/extra-audit/integration scope must be zero",
    )
    check(
        "attempt_authorization_external_policy",
        str(inner.get("publication") or "").lower() in {"not_allowed", "not allowed"}
        and str(inner.get("provisioning") or "").lower() in {"not_allowed", "not allowed"},
        "ATTEMPT_AUTHORIZATION_SCOPE",
        "publication and provisioning must remain not allowed",
    )
    check(
        "attempt_authorization_frozen_inputs",
        inner.get("document_sha256") == FROZEN_DOCUMENT_SHA256
        and inner.get("snapshot_digest") == FROZEN_SNAPSHOT_DIGEST
        and inner.get("build_id") == FROZEN_BUILD_ID
        and inner.get("audit_group_id") == FROZEN_AUDIT_GROUP_ID
        and inner.get("request_sha256") == FROZEN_REQUEST_SHA256
        and inner.get("config_file_sha256") == FROZEN_CONFIG_FILE_SHA256
        and str(inner.get("config_version") or "") == "1.9.0"
        and int(inner.get("revision") or 0) == 9
        and int(inner.get("document_revision_field") or inner.get("document_index") or -1) == 8
        and int(inner.get("previous_revision") or inner.get("parent_revision") or 8) == 8,
        "ATTEMPT_AUTHORIZATION_FROZEN_INPUT",
        "authorization does not bind the frozen Revision 9 inputs exactly",
    )
    check(
        "attempt_authorization_plan",
        not preflight._plan_ok(inner, FROZEN_AUDIT_GROUP_ID)
        and dict(plan.get("session_ids") or {}) == {str(k): v for k, v in ATTEMPT_SESSION_IDS.items()}
        and plan.get("separate_sessions") is True,
        "ATTEMPT_AUTHORIZATION_PLAN",
        "audit plan does not pre-assign primary 1, diagnostics 2/3 and separate sessions",
    )
    check(
        "attempt_authorization_shared_cap",
        _close(inner.get("cap_usd"), PHASE_CAP_USD)
        and _close(inner.get("shared_phase_cap_usd"), PHASE_CAP_USD)
        and _close(inner.get("additional_cap_usd"), 0.0)
        and inner.get("does_not_add_phase_cap") is True
        and _close(inner.get("approved_project_budget_usd"), APPROVED_BUDGET_USD)
        and _close(inner.get("prior_total_spent_usd"), PRIOR_TOTAL_SPENT_USD, 1e-6)
        and _close(inner.get("overall_remaining_before_usd"), OVERALL_REMAINING_BEFORE_USD, 1e-6)
        and _close(inner.get("projected_worst_case_per_call_usd"), EXPECTED_WORST_CASE_PER_CALL_USD, 1e-6)
        and _close(inner.get("projected_worst_case_total_usd"), EXPECTED_WORST_CASE_TOTAL_USD, 1e-6)
        and inner.get("fits_phase_cap") is True
        and inner.get("fits_overall_budget") is True,
        "ATTEMPT_AUTHORIZATION_CAP",
        "authorization must share the single USD 3.00 phase cap and add no extra cap",
    )
    check(
        "attempt_authorization_closes_attempt_01",
        int(closes.get("attempt") or 0) == CLOSED_ATTEMPT_NUMBER
        and closes.get("authorization_id") == CLOSED_AUTHORIZATION_ID
        and closes.get("authorization_closed") is True
        and closes.get("technical_stop") is True
        and list(closes.get("journal_used_ordinals") or []) == [1]
        and list(closes.get("journal_unused_and_closed_ordinals") or []) == [2, 3]
        and closes.get("ordinals_2_3_non_reusable") is True
        and closes.get("reuse_authorization_forbidden") is True
        and _close(closes.get("spent_usd"), 0.0)
        and _close(closes.get("journal_call_1_spent_usd"), 0.0),
        "ATTEMPT_AUTHORIZATION_CLOSED_PREVIOUS",
        "authorization must link the closed Attempt 01 and forbid reuse of its authorization/ordinals",
    )
    if wrapper.get("closed_attempt_01") is not None and wrapper.get("closed_attempt_01") != closes:
        blockers.append(
            _block(
                "ATTEMPT_AUTHORIZATION_CLOSED_PREVIOUS",
                "wrapper and inner closed-attempt bindings differ",
            )
        )
    check(
        "attempt_authorization_no_inheritance",
        inner.get("no_inherited_permissions") is True
        and inner.get("authorization_record_is_an_authorization") is True,
        "ATTEMPT_AUTHORIZATION_SCOPE",
        "authorization must be a standalone new record with no inherited permissions",
    )
    return blockers, checks


def validate_authorization_record(record: dict[str, Any]) -> dict[str, Any]:
    """Validate the Attempt 02 authorization by exact id and attempt membership."""
    inner, wrapper = _inner(record)
    blockers, checks = _authorization_issues(inner, wrapper)
    return {
        "ok": not blockers,
        "blocked": bool(blockers),
        "blocker_codes": sorted({item["code"] for item in blockers}),
        "blockers": blockers,
        "checks": checks,
        "authorization_id": ATTEMPT_ID,
        "attempt": ATTEMPT_NUMBER,
        "paid_calls_made_by_validator": 0,
        "network_calls_made_by_validator": 0,
    }


def load_authorization(path: str | pathlib.Path) -> dict[str, Any]:
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def _read_events(path: pathlib.Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise AttemptJournalError(f"Attempt 02 journal does not exist: {path}")
    events: list[dict[str, Any]] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError as exc:
            raise AttemptJournalError(f"line {number} is not valid JSON: {exc}") from exc
        if not isinstance(payload, dict):
            raise AttemptJournalError(f"line {number} is not a JSON object")
        events.append(payload)
    return events


def attempt_journal_usage(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Derive usage from the Attempt 02 journal, rejecting every ambiguity."""
    headers = [event for event in events if event.get("event") == "attempt_open"]
    if len(headers) != 1:
        raise AttemptJournalError(
            "the Attempt 02 journal must contain exactly one attempt_open header"
        )
    if events[0] is not headers[0]:
        raise AttemptJournalError("the Attempt 02 attempt_open header must be the first event")
    header = headers[0]
    if int(header.get("attempt") or 0) != ATTEMPT_NUMBER:
        raise AttemptJournalError("journal header attempt is not 2")
    if header.get("authorization_id") != ATTEMPT_ID:
        raise AttemptJournalError("journal header authorization id is not the Attempt 02 id")
    if list(header.get("authorised_ordinals") or []) != [1, 2, 3]:
        raise AttemptJournalError("journal header does not authorise ordinals 1..3")
    for event in events:
        if event.get("authorization_id") not in (None, ATTEMPT_ID):
            raise AttemptJournalError(
                "journal mixes another authorization id: "
                + str(event.get("authorization_id"))
            )
        if "attempt" in event and int(event.get("attempt") or 0) != ATTEMPT_NUMBER:
            raise AttemptJournalError("journal event belongs to another attempt")
    try:
        usage = mandate.usage_from_events(events)
    except mandate.JournalError as exc:
        raise AttemptJournalError(str(exc)) from exc
    if usage.get("calls_used", 0) > CRITIC_CALLS:
        raise AttemptJournalError("journal records more than three calls")
    usage = dict(usage)
    usage["attempt"] = ATTEMPT_NUMBER
    usage["authorization_id"] = ATTEMPT_ID
    usage["header"] = header
    return usage


def read_attempt_journal(path: str | pathlib.Path) -> dict[str, Any]:
    return attempt_journal_usage(_read_events(pathlib.Path(path)))


def validate_attempt_usage(
    usage: dict[str, Any],
    *,
    call_ordinal: int,
    role: str,
    per_call_usd: float | None,
    phase_base_spent_usd: float,
    overall_base_spent_usd: float,
) -> list[dict[str, Any]]:
    """Check an already-reserved/used attempt journal before the next call.

    ``phase_base_spent_usd`` and ``overall_base_spent_usd`` exclude the Attempt 02
    journal spend and the Attempt 02 ledger rows, so the shared phase cap is
    counted exactly once.
    """
    blockers: list[dict[str, Any]] = []
    used = [int(item) for item in usage.get("used_call_ordinals") or []]
    calls_used = int(usage.get("calls_used") or 0)
    spent = float(usage.get("spent_usd") or 0.0)

    def block(code: str, message: str, detail: Any = None) -> None:
        blockers.append(_block(code, message, detail))

    if calls_used < 0 or calls_used > CRITIC_CALLS:
        block("CALL_LIMIT_EXCEEDED", "attempt call count is outside 0..3", calls_used)
    if len(used) != len(set(used)):
        block("CALL_ORDINAL", "a call ordinal was used more than once", used)
    if sorted(used) != list(range(1, len(used) + 1)):
        block("CALL_ORDINAL", "used call ordinals are not a contiguous 1..N sequence", used)
    if len(used) != calls_used:
        block("CALL_USAGE_INCONSISTENT", "call count and used ordinals disagree")
    if usage.get("unsettled_ordinals"):
        block(
            "CALL_ORDINAL",
            "a previous call reservation is unsettled; an uncertain result blocks further calls",
            usage.get("unsettled_ordinals"),
        )
    if usage.get("failed_calls"):
        block(
            "PREVIOUS_CALL_FAILED",
            "a previous paid call failed or was incomplete; no further call is made",
            usage.get("failed_calls"),
        )
    if int(call_ordinal) < 1 or int(call_ordinal) > CRITIC_CALLS:
        block("CALL_LIMIT_EXCEEDED", "requested call ordinal is outside 1..3", call_ordinal)
    if int(call_ordinal) != calls_used + 1:
        block(
            "CALL_ORDINAL",
            "the requested ordinal is not the next unused Attempt 02 ordinal",
            {"requested": call_ordinal, "calls_used": calls_used},
        )
    if int(call_ordinal) in used:
        block("CALL_ORDINAL", "the requested Attempt 02 ordinal was already reserved", call_ordinal)
    if ATTEMPT_ROLES.get(int(call_ordinal)) != role:
        block("AUDIT_PLAN", "the requested role is not the pre-assigned Attempt 02 role")
    if per_call_usd is not None:
        per_call = float(per_call_usd)
        total_current = phase_base_spent_usd + spent
        remaining_calls = max(0, CRITIC_CALLS - calls_used)
        if total_current > PHASE_CAP_USD + 1e-9:
            block(
                "BUDGET_EXCEEDED",
                "phase spend already exceeds the shared USD 3.00 cap",
                {"phase_base": phase_base_spent_usd, "attempt_spent": spent},
            )
        if total_current + per_call * remaining_calls > PHASE_CAP_USD + 1e-9:
            block(
                "BUDGET_EXCEEDED",
                "the remaining authorised Attempt 02 calls do not fit the shared phase cap",
                {
                    "phase_base": phase_base_spent_usd,
                    "attempt_spent": spent,
                    "remaining_calls": remaining_calls,
                    "worst_case_per_call": per_call,
                },
            )
        total_overall = overall_base_spent_usd + spent
        if total_overall > APPROVED_BUDGET_USD + 1e-6:
            block("BUDGET_EXCEEDED", "overall spend exceeds the approved budget")
        if total_overall + per_call * remaining_calls > APPROVED_BUDGET_USD + 1e-6:
            block(
                "BUDGET_EXCEEDED",
                "the remaining authorised calls do not fit the overall project budget",
                {
                    "overall_base": overall_base_spent_usd,
                    "attempt_spent": spent,
                    "remaining_calls": remaining_calls,
                },
            )
    return blockers


def _validated_ok(validated: dict[str, Any]) -> bool:
    return bool(
        validated
        and not validated.get("blocked")
        and validated.get("ready_for_live") is True
        and validated.get("authorization_id") == ATTEMPT_ID
    )


def _ledger_file(path: str | pathlib.Path) -> dict[str, Any]:
    raw = pathlib.Path(path)
    if not raw.is_file():
        raise AttemptJournalError(f"budget ledger does not exist: {raw}")
    try:
        ledger = json.loads(raw.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise AttemptJournalError(f"budget ledger is not valid JSON: {exc}") from exc
    if not isinstance(ledger, dict):
        raise AttemptJournalError("budget ledger is not a JSON object")
    return ledger


def ledger_bases(ledger: dict[str, Any]) -> dict[str, Any]:
    """Return phase/overall bases excluding Attempt 02 rows, plus Attempt 02 usage."""
    attempts = list(ledger.get("attempts") or [])
    phase_attempts = [item for item in attempts if str(item.get("phase") or "") == PHASE]
    attempt02 = [
        item
        for item in phase_attempts
        if item.get("attempt_authorization_id") == ATTEMPT_ID
    ]
    attempt01 = [item for item in phase_attempts if item not in attempt02]
    attempt02_spend = round(sum(float(item.get("spent_usd") or 0.0) for item in attempt02), 6)
    phase_base = round(
        sum(float(item.get("spent_usd") or 0.0) for item in attempt01), 6
    )
    total_top = float(ledger.get("total_approved_spent_usd") or 0.0)
    return {
        "phase_attempts": len(phase_attempts),
        "attempt01_attempts": len(attempt01),
        "attempt02_attempts": len(attempt02),
        "attempt01_spent_usd": phase_base,
        "attempt02_ledger_spent_usd": attempt02_spend,
        "phase_base_spent_usd": phase_base,
        "overall_base_spent_usd": round(total_top - attempt02_spend, 6),
        "total_approved_spent_usd": total_top,
        "approved_budget_usd": ledger.get("approved_budget_usd"),
        "total_approved_remaining_usd": ledger.get("total_approved_remaining_usd"),
        "top_phase_authorisations": len(list(ledger.get("phase_authorisations") or [])),
    }


def _check_ledger_journal(
    *, ledger: dict[str, Any], usage: dict[str, Any]
) -> dict[str, Any]:
    bases = ledger_bases(ledger)
    new_rows = bases["attempt02_attempts"]
    settled_count = len(usage.get("settled_ordinals") or [])
    new_spend = round(bases["attempt02_ledger_spent_usd"], 6)
    settled_spend = round(float(usage.get("settled_usd") or 0.0), 6)
    blockers: list[dict[str, Any]] = []
    if new_rows != settled_count:
        blockers.append(
            _block(
                "LEDGER_JOURNAL_MISMATCH",
                "Attempt 02 ledger rows and settled journal calls disagree",
                {"ledger_rows": new_rows, "settled_calls": settled_count},
            )
        )
    if abs(new_spend - settled_spend) > 1e-6:
        blockers.append(
            _block(
                "LEDGER_JOURNAL_MISMATCH",
                "Attempt 02 ledger spend and settled journal spend disagree",
                {"ledger_spend": new_spend, "settled_spend": settled_spend},
            )
        )
    return {"ok": not blockers, "blockers": blockers, "bases": bases}


def validate_closed_attempt(
    old_record: dict[str, Any],
    *,
    old_journal_path: str | pathlib.Path,
    old_authorization_path: str | pathlib.Path | None = None,
    new_authorization: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Verify Attempt 01 is a closed zero-cost technical stop with ordinals 2/3 unused."""
    old_inner, _ = _inner(old_record)
    blockers: list[dict[str, Any]] = []
    checks: dict[str, bool] = {}

    def check(name: str, condition: bool, code: str, message: str) -> None:
        checks[name] = bool(condition)
        if not condition:
            blockers.append(_block(code, message))

    check(
        "closed_attempt_authorization_id",
        old_inner.get("authorisation_id") == CLOSED_AUTHORIZATION_ID,
        "CLOSED_ATTEMPT_MISMATCH",
        "closed attempt record is not the Attempt 01 authorization",
    )
    check(
        "closed_attempt_authorization_status",
        str(old_inner.get("status") or old_inner.get("authorisation_status") or "")
        in {"AUTHORIZED", "authorized"}
        and old_inner.get("authorised") is True,
        "CLOSED_ATTEMPT_MISMATCH",
        "closed attempt authorization record is not readable as its historical authorized record",
    )
    try:
        old_usage = mandate.read_journal(old_journal_path)
    except Exception as exc:
        blockers.append(
            _block("CLOSED_ATTEMPT_JOURNAL", f"Attempt 01 journal cannot be read: {exc}")
        )
        old_usage = {}
    if old_usage:
        check(
            "closed_attempt_journal_identity",
            old_usage.get("authorization_ids") == [CLOSED_AUTHORIZATION_ID],
            "CLOSED_ATTEMPT_JOURNAL",
            "Attempt 01 journal belongs to another authorization",
        )
        check(
            "closed_attempt_used_ordinals",
            list(old_usage.get("used_call_ordinals") or []) == [1]
            and list(old_usage.get("settled_ordinals") or []) == [1]
            and not old_usage.get("unsettled_ordinals"),
            "CLOSED_ATTEMPT_JOURNAL",
            "Attempt 01 journal does not contain exactly the settled technical-stop call 1",
        )
        check(
            "closed_attempt_failed_call",
            list(old_usage.get("failed_calls") or []) == [1]
            and float(old_usage.get("spent_usd") or 0.0) == 0.0,
            "CLOSED_ATTEMPT_JOURNAL",
            "Attempt 01 journal is not the zero-cost ERROR stop",
        )
        check(
            "closed_attempt_unused_ordinals",
            set(CLOSED_UNUSED_ORDINALS).isdisjoint(set(old_usage.get("used_call_ordinals") or [])),
            "CLOSED_ATTEMPT_JOURNAL",
            "Attempt 01 ordinals 2/3 were used and cannot be treated as unused",
        )
    if new_authorization is not None:
        inner, _ = _inner(new_authorization)
        closes = inner.get("closes_attempt") or {}
        if old_authorization_path is not None:
            actual = pathlib.Path(old_authorization_path)
            if actual.is_file():
                import hashlib

                actual_sha = hashlib.sha256(actual.read_bytes()).hexdigest()
                check(
                    "closed_attempt_authorization_binding",
                    closes.get("authorization_sha256") == actual_sha,
                    "CLOSED_ATTEMPT_BINDING",
                    "Attempt 01 authorization file no longer matches the Attempt 02 binding",
                )
            else:
                blockers.append(
                    _block("CLOSED_ATTEMPT_BINDING", "Attempt 01 authorization file is missing")
                )
        if pathlib.Path(old_journal_path).is_file():
            import hashlib

            actual_sha = hashlib.sha256(pathlib.Path(old_journal_path).read_bytes()).hexdigest()
            check(
                "closed_attempt_journal_binding",
                closes.get("journal_sha256") == actual_sha,
                "CLOSED_ATTEMPT_BINDING",
                "Attempt 01 journal file no longer matches the Attempt 02 binding",
            )
    return {
        "ok": not blockers,
        "blocked": bool(blockers),
        "blocker_codes": sorted({item["code"] for item in blockers}),
        "blockers": blockers,
        "checks": checks,
    }


def validate_attempt_call(
    *,
    attempt_authorization: dict[str, Any],
    closed_authorization: dict[str, Any],
    config: dict[str, Any] | None,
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
    artifact_consistency_check: dict[str, Any] | None,
    projected_worst_case_total_usd: float | None,
    projected_worst_case_per_call_usd: float | None,
    config_file_sha256: str | None,
    request_file_sha256: str | None,
    call_ordinal: int,
    journal_path: str | pathlib.Path,
    ledger_path: str | pathlib.Path | None = None,
    old_journal_path: str | pathlib.Path | None = None,
    old_authorization_path: str | pathlib.Path | None = None,
    old_authorization: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate one prospective Attempt 02 call through the closed-attempt gate."""
    blockers: list[dict[str, Any]] = []
    checks_out: dict[str, Any] = {}
    auth_result = validate_authorization_record(attempt_authorization)
    blockers.extend(auth_result["blockers"])
    checks_out.update({f"attempt_auth_{k}": v for k, v in auth_result["checks"].items()})

    if ledger_path is not None:
        try:
            ledger = _ledger_file(ledger_path)
        except AttemptJournalError as exc:
            blockers.append(_block("BUDGET_LEDGER", str(exc)))
    if ledger is None:
        blockers.append(_block("BUDGET_LEDGER", "budget ledger is missing"))
        ledger = {}

    try:
        usage = read_attempt_journal(journal_path)
        journal_error = ""
    except AttemptJournalError as exc:
        usage = {
            "calls_used": 0,
            "used_call_ordinals": [],
            "settled_ordinals": [],
            "unsettled_ordinals": [],
            "failed_calls": [],
            "spent_usd": 0.0,
            "settled_usd": 0.0,
            "authorization_ids": [],
        }
        journal_error = str(exc)
        blockers.append(_block("ATTEMPT_JOURNAL", journal_error))

    if old_authorization is None and old_authorization_path is not None:
        old_authorization_path = pathlib.Path(old_authorization_path)
        if old_authorization_path.is_file():
            old_authorization = load_authorization(old_authorization_path)
        else:
            old_authorization = {}
    if old_authorization is None:
        old_authorization = {}
    closed_result = validate_closed_attempt(
        old_authorization,
        old_journal_path=old_journal_path or "",
        old_authorization_path=old_authorization_path,
        new_authorization=attempt_authorization,
    )
    blockers.extend(closed_result["blockers"])
    checks_out.update({f"closed_{k}": v for k, v in closed_result["checks"].items()})

    old_inner, _ = _inner(old_authorization)
    legacy: dict[str, Any] = {}
    if old_inner:
        legacy = preflight.evaluate_preflight(
            authorization=old_inner,
            config=config,
            ledger=ledger,
            candidate=candidate,
            candidate_document_sha256=candidate_document_sha256,
            candidate_file_sha256=candidate_file_sha256,
            evidence_sha256=evidence_sha256,
            expected_audit_group_id=expected_audit_group_id,
            snapshot_digest=snapshot_digest,
            checks=checks,
            historical=historical,
            request_artifact=request_artifact,
            request_check=request_check,
            prepared_request_check=prepared_request_check,
            artifact_consistency_check=artifact_consistency_check,
            projected_worst_case_total_usd=projected_worst_case_total_usd,
            projected_worst_case_per_call_usd=projected_worst_case_per_call_usd,
            config_file_sha256=config_file_sha256,
            request_file_sha256=request_file_sha256,
            calls_used=int(usage.get("calls_used") or 0),
            spent_usd=float(usage.get("spent_usd") or 0.0),
            used_call_ordinals=list(usage.get("used_call_ordinals") or []),
            requested_call_ordinal=int(call_ordinal),
        )
        blockers.extend(legacy.get("blockers") or [])
        checks_out.update(legacy.get("checks") or {})
    else:
        blockers.append(
            _block("CLOSED_ATTEMPT_MISMATCH", "the closed Attempt 01 authorization is missing")
        )

    try:
        legacy_ledger = _check_ledger_journal(ledger=ledger, usage=usage)
        blockers.extend(legacy_ledger["blockers"])
        bases = legacy_ledger["bases"]
        checks_out["ledger_attempt02_rows"] = bases["attempt02_attempts"]
        checks_out["ledger_attempt01_attempts"] = bases["attempt01_attempts"]
        checks_out["ledger_attempt01_spent_usd"] = bases["attempt01_spent_usd"]
        checks_out["ledger_attempt02_spent_usd"] = bases["attempt02_ledger_spent_usd"]
        checks_out["phase_base_spent_usd"] = bases["phase_base_spent_usd"]
        checks_out["overall_base_spent_usd"] = bases["overall_base_spent_usd"]
        # No separate cap may be recorded for Attempt 02 in the live ledger.
        new_auth_rows = [
            item
            for item in (ledger.get("phase_authorisations") or [])
            if str(item.get("authorisation_id") or "") == ATTEMPT_ID
        ]
        checks_out["no_extra_phase_authorization_row"] = not new_auth_rows
        if new_auth_rows:
            blockers.append(
                _block(
                    "EXTRA_PHASE_CAP",
                    "Attempt 02 must not create a second phase authorization/cap row",
                )
            )
        blockers.extend(
            validate_attempt_usage(
                usage,
                call_ordinal=int(call_ordinal),
                role=ATTEMPT_ROLES.get(int(call_ordinal), ""),
                per_call_usd=projected_worst_case_per_call_usd,
                phase_base_spent_usd=float(bases["phase_base_spent_usd"]),
                overall_base_spent_usd=float(bases["overall_base_spent_usd"]),
            )
        )
        # The old preflight check above also counts phase attempts, which is expected
        # to remain 1..3 before the three Attempt 02 calls; that is retained as an
        # additional frozen-input signal, not as the Attempt 02 call limit.
    except AttemptJournalError as exc:
        blockers.append(_block("BUDGET_LEDGER", str(exc)))

    if usage.get("authorization_ids") and usage.get("authorization_ids") != [ATTEMPT_ID]:
        blockers.append(
            _block("ATTEMPT_JOURNAL", "Attempt 02 journal authorization id mismatch")
        )
    if (
        ATTEMPT_ROLES.get(int(call_ordinal)) != str(usage.get("header", {}).get("roles", {}).get(str(call_ordinal), ""))
        and usage.get("header")
    ):
        blockers.append(
            _block("AUDIT_PLAN", "Attempt 02 journal header role does not match the request")
        )
    blocker_codes = sorted({item["code"] for item in blockers})
    return {
        "phase": PHASE,
        "attempt": ATTEMPT_NUMBER,
        "authorization_id": ATTEMPT_ID,
        "call_ordinal": int(call_ordinal),
        "audit_role": ATTEMPT_ROLES.get(int(call_ordinal), ""),
        "blocked": bool(blockers),
        "blocker_codes": blocker_codes,
        "blockers": blockers,
        "checks": checks_out,
        "ready_for_live": not blockers,
        "usage": {
            key: value
            for key, value in usage.items()
            if key not in {"events", "authorization_ids", "header"}
        },
        "journal_path": str(journal_path),
        "closed_authorization_id": CLOSED_AUTHORIZATION_ID,
        "paid_calls_made_by_validator": 0,
        "network_calls_made_by_validator": 0,
        "legacy_frozen_checks_ok": not (legacy.get("blockers") if legacy else ["missing"]),
        "legacy_frozen_blocker_codes": list(legacy.get("blocker_codes") or []),
    }


def _append_locked(path: pathlib.Path, event: dict[str, Any]) -> None:
    line = json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    with path.open("a", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            handle.write(line)
            handle.flush()
            # Import with the rest at module load would be equivalent; kept local to
            # make the durability guarantee visible next to the append.
            import os

            os.fsync(handle.fileno())
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def begin_attempt_call(
    *,
    journal_path: str | pathlib.Path,
    ledger_path: str | pathlib.Path,
    validated: dict[str, Any],
    authorization_id: str,
    call_ordinal: int,
    role: str,
    reserved_usd: float,
    request_sha256: str,
    document_sha256: str,
    snapshot_digest: str,
    build_id: str,
    audit_group_id: str,
    config_file_sha256: str,
    model: str = CRITIC_MODEL,
    max_output_tokens: int = MAX_OUTPUT_TOKENS_PER_CALL,
) -> dict[str, Any]:
    """Recheck under a file lock and reserve the next Attempt 02 ordinal before any call."""
    refused = {
        "blocked": True,
        "ready_for_live": False,
        "blocker_codes": ["ATTEMPT_MANDATE"],
    }
    if not _validated_ok(validated) or authorization_id != ATTEMPT_ID:
        refused["blocker_codes"] = sorted(
            set(refused["blocker_codes"]) | {"ATTEMPT_MANDATE"}
        )
        raise AttemptMandateRefused({**refused, "validated": validated})
    if int(validated.get("call_ordinal") or 0) != int(call_ordinal):
        raise AttemptMandateRefused({**refused, "blocker_codes": ["CALL_ORDINAL"]})
    if ATTEMPT_ROLES.get(int(call_ordinal)) != role:
        raise AttemptMandateRefused({**refused, "blocker_codes": ["AUDIT_PLAN"]})
    if (
        request_sha256 != FROZEN_REQUEST_SHA256
        or document_sha256 != FROZEN_DOCUMENT_SHA256
        or snapshot_digest != FROZEN_SNAPSHOT_DIGEST
        or build_id != FROZEN_BUILD_ID
        or audit_group_id != FROZEN_AUDIT_GROUP_ID
        or config_file_sha256 != FROZEN_CONFIG_FILE_SHA256
        or model != CRITIC_MODEL
        or int(max_output_tokens) != MAX_OUTPUT_TOKENS_PER_CALL
    ):
        raise AttemptMandateRefused({**refused, "blocker_codes": ["FROZEN_INPUT"]})
    path = pathlib.Path(journal_path)
    if not path.is_file():
        raise AttemptMandateRefused({**refused, "blocker_codes": ["ATTEMPT_JOURNAL"]})
    with path.open("a+", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            usage = read_attempt_journal(path)
            ledger = _ledger_file(ledger_path)
            bases = ledger_bases(ledger)
            if usage["calls_used"] >= CRITIC_CALLS:
                raise AttemptMandateRefused({**refused, "blocker_codes": ["CALL_LIMIT_EXCEEDED"]})
            ledger_check = _check_ledger_journal(ledger=ledger, usage=usage)
            if not ledger_check["ok"]:
                raise AttemptMandateRefused(
                    {
                        **refused,
                        "blocker_codes": ["LEDGER_JOURNAL_MISMATCH"],
                        "blockers": ledger_check["blockers"],
                    }
                )
            usage_blockers = validate_attempt_usage(
                usage,
                call_ordinal=int(call_ordinal),
                role=role,
                per_call_usd=float(reserved_usd),
                phase_base_spent_usd=float(bases["phase_base_spent_usd"]),
                overall_base_spent_usd=float(bases["overall_base_spent_usd"]),
            )
            if usage_blockers:
                raise AttemptMandateRefused(
                    {
                        **refused,
                        "blocker_codes": sorted({item["code"] for item in usage_blockers}),
                        "blockers": usage_blockers,
                    }
                )
            event = {
                "event": "reserve",
                "phase": PHASE,
                "attempt": ATTEMPT_NUMBER,
                "authorization_id": authorization_id,
                "call_ordinal": int(call_ordinal),
                "role": role,
                "reserved_usd": round(float(reserved_usd), 6),
                "request_sha256": request_sha256,
                "document_sha256": document_sha256,
                "snapshot_digest": snapshot_digest,
                "build_id": build_id,
                "audit_group_id": audit_group_id,
                "config_file_sha256": config_file_sha256,
                "model": model,
                "max_output_tokens": int(max_output_tokens),
                "reserved_at_utc": utc_now(),
            }
            handle.write(
                json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                + "\n"
            )
            handle.flush()
            import os

            os.fsync(handle.fileno())
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    return read_attempt_journal(path)


def settle_attempt_call(
    *,
    journal_path: str | pathlib.Path,
    authorization_id: str,
    call_ordinal: int,
    actual_cost_usd: float,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    cached_tokens: int = 0,
    model: str = "",
    provider: str = "",
    finish_reason: str = "",
    success: bool = False,
    audit_execution_status: str = "",
    error: str = "",
    raw_response_sha256: str = "",
    audit_entry_id: str = "",
) -> dict[str, Any]:
    """Persist actual Attempt 02 usage; a settled call can never be re-reserved."""
    if authorization_id != ATTEMPT_ID:
        raise AttemptJournalError("Attempt 02 settle must name the Attempt 02 authorization")
    path = pathlib.Path(journal_path)
    if not path.is_file():
        raise AttemptJournalError("cannot settle an Attempt 02 call before its journal exists")
    if float(actual_cost_usd) < 0.0:
        raise AttemptJournalError("actual cost cannot be negative")
    with path.open("a+", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            usage = read_attempt_journal(path)
            if call_ordinal not in (usage.get("used_call_ordinals") or []):
                raise AttemptJournalError(f"Attempt 02 call ordinal {call_ordinal} was never reserved")
            if call_ordinal in (usage.get("settled_ordinals") or []):
                raise AttemptJournalError(f"Attempt 02 call ordinal {call_ordinal} was already settled")
            event = {
                "event": "settle",
                "phase": PHASE,
                "attempt": ATTEMPT_NUMBER,
                "authorization_id": authorization_id,
                "call_ordinal": int(call_ordinal),
                "actual_cost_usd": round(float(actual_cost_usd), 6),
                "prompt_tokens": int(prompt_tokens),
                "completion_tokens": int(completion_tokens),
                "cached_tokens": int(cached_tokens),
                "model": model,
                "provider": provider,
                "finish_reason": finish_reason,
                "success": bool(success),
                "audit_execution_status": str(audit_execution_status or ""),
                "error": error,
                "raw_response_sha256": raw_response_sha256,
                "audit_entry_id": audit_entry_id,
                "settled_at_utc": utc_now(),
            }
            handle.write(
                json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                + "\n"
            )
            handle.flush()
            import os

            os.fsync(handle.fileno())
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    return read_attempt_journal(path)


# --------------------------------------------------------------------------------------
# Attempt history, quality semantics and Workspace status
# --------------------------------------------------------------------------------------


def normalize_quality_outcome(
    audit_report: dict[str, Any] | None, *, reason: str = ""
) -> dict[str, Any]:
    """Separate a real Critic quality verdict from a technical-stop placeholder.

    An ERROR whose call never reached the provider has no Critic response.  Its
    ``quality_score`` 0.0 is a placeholder, not a quality judgement; it must be
    excluded from quality comparisons and correction statistics.  An empty findings
    list without a Critic response also does not confirm quality.
    """
    report = audit_report if isinstance(audit_report, dict) else {}
    execution = str(
        report.get("audit_execution_status")
        or report.get("audit_status")
        or ""
    ).strip().upper()
    raw_quality = report.get("quality_score")
    raw_document_quality = str(report.get("document_quality_status") or "").strip().upper()
    identifiers = report.get("audit_identifiers") if isinstance(report.get("audit_identifiers"), dict) else {}
    trace = report.get("audit_trace") if isinstance(report.get("audit_trace"), dict) else {}
    prompt_tokens = int(identifiers.get("prompt_tokens") or 0)
    completion_tokens = int(identifiers.get("completion_tokens") or 0)
    raw_text = str(trace.get("raw_response_text") or report.get("raw_response_text") or "")
    summary = str(report.get("summary") or "")
    response_present = bool(
        prompt_tokens > 0
        or completion_tokens > 0
        or raw_text.strip()
        or summary.strip()
    )
    quality_assessed = execution == "PASS" and response_present
    audit_completed = execution == "PASS"
    placeholder = bool(
        not quality_assessed
        and raw_quality is not None
        and abs(float(raw_quality)) <= 1e-9
    )
    findings = report.get("findings") if isinstance(report.get("findings"), list) else []
    findings_confirm_quality = bool(
        quality_assessed
        and raw_document_quality == "PASS"
        and execution == "PASS"
        and not findings
    )
    if not quality_assessed:
        outcome = "TECHNICAL_STOP" if execution == "ERROR" else "NOT_ASSESSED"
        text = NOT_COMPLETED_TEXT
    elif raw_document_quality == "PASS":
        outcome = "PASS"
        text = "Audit completed; document quality PASS."
    elif raw_document_quality == "FAIL":
        outcome = "QUALITY_FAIL"
        text = "Audit completed; document quality FAIL."
    else:
        outcome = "INCOMPLETE"
        text = NOT_COMPLETED_TEXT
    return {
        "audit_execution_status": execution or "INCOMPLETE",
        "audit_completed": audit_completed,
        "critic_response_present": response_present,
        "quality_assessed": quality_assessed,
        "document_quality_display": (
            raw_document_quality if quality_assessed else "NOT_ASSESSED"
        ),
        "document_quality_raw": raw_document_quality,
        "quality_score_display": raw_quality if quality_assessed else None,
        "quality_score_raw": raw_quality,
        "quality_score_for_statistics": (
            float(raw_quality) if quality_assessed and raw_quality is not None else None
        ),
        "quality_placeholder_excluded": placeholder,
        "quality_comparison_eligible": quality_assessed,
        "correction_statistics_eligible": quality_assessed,
        "findings_count": len(findings),
        "findings_confirm_quality": findings_confirm_quality,
        "outcome": outcome,
        "quality_statement": text,
        "quality_statement_ru": NOT_COMPLETED_TEXT_RU if not quality_assessed else "",
        "placeholder_policy": (
            "A zero quality_score without a Critic response is a technical-stop placeholder; "
            "it is excluded from quality comparisons and correction statistics. An empty "
            "findings list without a Critic response does not confirm quality."
        ),
    }


def _row_to_dict(row: Any) -> dict[str, Any]:
    if row is None:
        return {}
    if hasattr(row, "__dataclass_fields__"):
        return dict(row.__dict__)
    return dict(row)


def read_revision_row(
    runs_db: str | pathlib.Path,
    *,
    run_id: str = sb.LIVE_RUN_ID,
    revision_number: int = 9,
) -> dict[str, Any]:
    """Read one revision row without writing or creating SQLite side files."""
    path = pathlib.Path(runs_db)
    with sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True) as connection:
        connection.row_factory = sqlite3.Row
        row = connection.execute(
            "SELECT * FROM revisions WHERE run_id = ? AND number = ?",
            (run_id, int(revision_number)),
        ).fetchone()
    if row is None:
        return {}
    data = dict(row)
    for key in ("audit_report", "document", "destinations", "artifacts"):
        raw = data.get(key)
        if isinstance(raw, str):
            try:
                data[key] = json.loads(raw)
            except json.JSONDecodeError:
                data[key] = {} if key != "destinations" and key != "artifacts" else []
    return data


def read_run_row(
    runs_db: str | pathlib.Path, *, run_id: str = sb.LIVE_RUN_ID
) -> dict[str, Any]:
    path = pathlib.Path(runs_db)
    with sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True) as connection:
        connection.row_factory = sqlite3.Row
        row = connection.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    return dict(row) if row is not None else {}


def _canonical_sha(value: Any) -> str:
    import hashlib

    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


def attempt_record(
    *,
    attempt: int,
    authorization_id: str,
    row: dict[str, Any],
    audit_entry_ids: list[str],
    recorded_at: str | None = None,
) -> dict[str, Any]:
    audit_report = row.get("audit_report") if isinstance(row.get("audit_report"), dict) else {}
    quality = normalize_quality_outcome(audit_report, reason=str(row.get("reason") or ""))
    return {
        "attempt": int(attempt),
        "attempt_label": f"Attempt {int(attempt):02d}",
        "authorization_id": authorization_id,
        "recorded_at_utc": recorded_at or utc_now(),
        "status": str(row.get("status") or ""),
        "audit_passed": row.get("audit_passed"),
        "reason": str(row.get("reason") or ""),
        "audit_id": str(row.get("audit_id") or ""),
        "snapshot_digest": str(row.get("snapshot_hash") or row.get("snapshot_digest") or ""),
        "audit_entry_ids": list(audit_entry_ids),
        "quality": quality,
        "row_snapshot": row,
    }


def inline_attempt_entry(record: dict[str, Any]) -> dict[str, Any]:
    """A row-embedded summary that preserves the original Attempt 01 report."""
    inline = {
        key: record.get(key)
        for key in (
            "attempt",
            "attempt_label",
            "authorization_id",
            "recorded_at_utc",
            "status",
            "audit_passed",
            "reason",
            "audit_id",
            "snapshot_digest",
            "audit_entry_ids",
            "quality",
        )
    }
    row = record.get("row_snapshot") or {}
    inline["original_row"] = {
        key: row.get(key)
        for key in (
            "run_id",
            "number",
            "snapshot_hash",
            "audit_passed",
            "plan_hash",
            "mode",
            "destinations",
            "artifacts",
            "parent_digest",
            "parent_number",
            "parent_audit_id",
            "audit_id",
            "status",
            "reason",
            "created_at",
        )
    }
    inline["original_row"]["document_sha256"] = _canonical_sha(row.get("document") or {})
    inline["original_audit_report"] = row.get("audit_report") or {}
    return inline


def read_attempt_history(path: str | pathlib.Path) -> list[dict[str, Any]]:
    target = pathlib.Path(path)
    if not target.is_file():
        return []
    records: list[dict[str, Any]] = []
    for number, line in enumerate(target.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise AttemptHistoryError(f"history line {number} is not valid JSON") from exc
        if not isinstance(record, dict):
            raise AttemptHistoryError(f"history line {number} is not an object")
        records.append(record)
    return records


def _history_key(record: dict[str, Any]) -> tuple[int, str]:
    return (
        int(record.get("attempt") or 0),
        str(record.get("authorization_id") or ""),
    )


def append_attempt_history(
    path: str | pathlib.Path, record: dict[str, Any]
) -> dict[str, Any]:
    """Append one attempt record, refusing to rewrite a different record with the same key."""
    target = pathlib.Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    key = _history_key(record)
    with target.open("a+", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            handle.seek(0)
            existing: list[dict[str, Any]] = []
            for number, line in enumerate(handle.read().splitlines(), 1):
                if not line.strip():
                    continue
                try:
                    item = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise AttemptHistoryError(
                        f"history line {number} is not valid JSON"
                    ) from exc
                if isinstance(item, dict) and _history_key(item) == key:
                    existing.append(item)
            if existing:
                if len(existing) != 1 or _canonical_sha(existing[0]) != _canonical_sha(record):
                    raise AttemptHistoryError(
                        f"attempt history already contains a different record for {key}"
                    )
                return existing[0]
            handle.seek(0, 2)
            handle.write(
                json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
            )
            handle.flush()
            import os

            os.fsync(handle.fileno())
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    return record


def build_attempt02_audit_report(
    *,
    primary_final: dict[str, Any],
    attempt01_record: dict[str, Any],
    attempt02_summary: dict[str, Any],
    audit_group: dict[str, Any] | None = None,
    synthetic_offline: bool = False,
) -> dict[str, Any]:
    report = copy.deepcopy(primary_final)
    if audit_group is not None:
        report["audit_group"] = copy.deepcopy(audit_group)
    attempt01_inline = inline_attempt_entry(attempt01_record)
    report.update(
        {
            "attempt": ATTEMPT_NUMBER,
            "attempt_authorization_id": ATTEMPT_ID,
            "attempt_label": "Attempt 02",
            "attempt_history": [attempt01_inline, copy.deepcopy(attempt02_summary)],
            "attempt_01_outcome": attempt01_inline["quality"].get("outcome"),
            "attempt_02_outcome": attempt02_summary["quality"].get("outcome"),
            "quality_placeholder_excluded_attempts": [
                item.get("attempt")
                for item in (attempt01_inline, attempt02_summary)
                if (item.get("quality") or {}).get("quality_placeholder_excluded")
            ],
            "history_policy": (
                "Revision 9 row shows the Attempt 02 outcome. Attempt 01's original row and "
                "audit report are preserved in the append-only attempt history and in this "
                "attempt_history list. No Attempt 01 record was deleted."
            ),
            "synthetic_offline_dry_run": bool(synthetic_offline),
            "synthetic_label": (
                "SYNTHETIC OFFLINE DRY RUN — NOT A REAL PROVIDER AUDIT"
                if synthetic_offline
                else ""
            ),
        }
    )
    return report



def save_attempt_outcome(
    *,
    runs_db: str | pathlib.Path,
    run_id: str,
    revision_number: int,
    audit_report: dict[str, Any],
    status: str,
    reason: str,
    audit_passed: bool | None,
    run_status: str,
    stage: str,
    cost_usd: float,
    halt_reason: str,
    history_path: str | pathlib.Path,
    attempt01_record: dict[str, Any],
    attempt02_inline: dict[str, Any],
    attempt02_audit_entry_ids: list[str],
    synthetic_offline: bool = False,
    recorded_at: str | None = None,
) -> dict[str, Any]:
    """Persist the Attempt 02 row outcome without deleting the Attempt 01 state.

    The complete original Attempt 01 row is appended to the history *before* the
    single revision-9 row is updated.  The new row embeds both attempt outcomes in
    ``audit_report.attempt_history`` and the history file receives the full Attempt
    02 row after the update.  A row already carrying Attempt 02 is refused rather
    than overwritten twice.
    """
    from dataclasses import replace

    from ..storage.store import RevisionRecord, RunStore

    store = RunStore.from_url(f"sqlite:///{pathlib.Path(runs_db)}")
    current = store.get_revision(run_id, int(revision_number))
    if current is None:
        raise AttemptHistoryError("Scenario B revision 9 row is missing")
    current_report = current.audit_report if isinstance(current.audit_report, dict) else {}
    if current_report.get("attempt_authorization_id") == ATTEMPT_ID:
        raise AttemptHistoryError(
            "revision 9 already records Attempt 02; refusing a second overwrite"
        )
    # Preserve the complete Attempt 01 row before touching the live row.
    append_attempt_history(history_path, attempt01_record)
    record = RevisionRecord(
        run_id=current.run_id,
        number=current.number,
        snapshot_hash=current.snapshot_hash,
        audit_passed=audit_passed,
        audit_report=audit_report,
        plan_hash=current.plan_hash,
        mode=current.mode,
        destinations=list(current.destinations),
        artifacts=list(current.artifacts),
        document=copy.deepcopy(current.document),
        parent_digest=current.parent_digest,
        parent_number=current.parent_number,
        parent_audit_id=current.parent_audit_id,
        audit_id=current.audit_id,
        status=status,
        reason=reason,
        created_at=current.created_at,
    )
    store.save_revision(record)
    run = store.get_run(run_id)
    if run is None:
        raise AttemptHistoryError("Scenario B run record is missing while saving Attempt 02")
    store.save_run(
        replace(
            run,
            status=run_status,
            stage=stage,
            current_version=int(revision_number),
            publication_mode="dry_run",
            cost_usd=round(float(cost_usd), 6),
            halt_reason=halt_reason,
        )
    )
    saved = store.get_revision(run_id, int(revision_number))
    saved_row = _row_to_dict(saved)
    attempt02_record = attempt_record(
        attempt=ATTEMPT_NUMBER,
        authorization_id=ATTEMPT_ID,
        row=saved_row,
        audit_entry_ids=attempt02_audit_entry_ids,
        recorded_at=recorded_at,
    )
    if synthetic_offline:
        attempt02_record["synthetic_offline_dry_run"] = True
        attempt02_record["synthetic_label"] = (
            "SYNTHETIC OFFLINE DRY RUN — NOT A REAL PROVIDER AUDIT"
        )
    append_attempt_history(history_path, attempt02_record)
    return {
        "row": saved_row,
        "attempt_01_record": attempt01_record,
        "attempt_02_record": attempt02_record,
        "attempt_02_inline": attempt02_inline,
    }


def read_workspace_status(
    *,
    runs_db: str | pathlib.Path,
    clarifications_db: str | pathlib.Path,
    audit_root: str | pathlib.Path,
    review_db: str | pathlib.Path | None = None,
    provisioning_db: str | pathlib.Path | None = None,
    run_id: str = sb.LIVE_RUN_ID,
    revision_number: int = 9,
    attempt_history_path: str | pathlib.Path | None = None,
) -> dict[str, Any]:
    """Read the real Workspace business status without writing any store."""
    from ..workspace.config import WorkspaceConfig
    from ..workspace.service import WorkspaceService

    runs = pathlib.Path(runs_db)
    base = runs.parent
    config = WorkspaceConfig(
        store_root=base,
        runs_db=runs,
        clarifications_db=pathlib.Path(clarifications_db),
        review_db=pathlib.Path(review_db) if review_db else base / "review_workflow.db",
        provisioning_db=(
            pathlib.Path(provisioning_db)
            if provisioning_db
            else base / "provisioning.db"
        ),
        checkpoint_url=f"sqlite:///{base / 'checkpoints.db'}",
        audit_trail=pathlib.Path(audit_root),
        label="Scenario B Attempt 02 offline status",
        synthetic=True,
    )
    service = WorkspaceService(config)
    case = service.case(run_id, int(revision_number))
    if case is None:
        return {
            "available": False,
            "run_id": run_id,
            "revision_number": int(revision_number),
            "error": "revision not found",
        }
    state = case.state
    audit_report = case.revision.audit_report or {}
    row_history = list(audit_report.get("attempt_history") or [])
    external_history = (
        read_attempt_history(attempt_history_path)
        if attempt_history_path
        else []
    )
    quality = normalize_quality_outcome(audit_report)
    return {
        "available": True,
        "run_id": run_id,
        "revision_number": int(revision_number),
        "business_status": case.business_status,
        "status_reason": case.status_reason,
        "approvable": bool(case.approvable),
        "decision_required": bool(case.decision_required),
        "human_approval_status": case.revision.human_approval_status,
        "publication_eligibility": case.revision.publication_eligibility,
        "provisioning_status": case.provisioning_status,
        "revision_status": case.revision.revision_status,
        "five_statuses": {
            "audit_execution_status": state.audit_execution_status,
            "document_quality_status": state.document_quality_status,
            "candidate_acceptance_status": state.candidate_acceptance_status,
            "human_approval_status": case.revision.human_approval_status,
            "publication_eligibility": case.revision.publication_eligibility,
        },
        "gate": {
            "allowed": bool(case.gate.allowed),
            "code": case.gate.code,
            "failed": [
                {
                    "code": check.code,
                    "label": check.label,
                    "detail": check.detail,
                }
                for check in case.gate.failed
            ],
            "checks": [
                {"code": check.code, "label": check.label, "ok": check.ok, "detail": check.detail}
                for check in case.gate.checks
            ],
        },
        "audit_summary": case.audit_summary,
        "audit_trail_entry": case.audit_trail_entry,
        "audit_trail_detail": case.audit_trail_detail,
        "quality": quality,
        "attempt_history": row_history or [
            inline_attempt_entry(item) for item in external_history
        ],
        "workspace_ready_for_approval": case.business_status == "Ready for approval",
        "human_approval_requested": case.revision.human_approval_status == "REQUESTED",
        "read_only": True,
    }


__all__ = [
    "ATTEMPT_ID",
    "ATTEMPT_NUMBER",
    "ATTEMPT_ROLES",
    "ATTEMPT_SESSION_IDS",
    "CLOSED_AUTHORIZATION_ID",
    "EXPECTED_ATTEMPT01_AUDIT_ENTRY_IDS",
    "EXPECTED_NEW_AUDIT_ENTRY_IDS",
    "FROZEN_AUDIT_GROUP_ID",
    "FROZEN_DOCUMENT_SHA256",
    "FROZEN_REQUEST_SHA256",
    "FROZEN_SNAPSHOT_DIGEST",
    "NOT_COMPLETED_TEXT",
    "PHASE_CAP_USD",
    "AttemptHistoryError",
    "AttemptJournalError",
    "AttemptMandateRefused",
    "append_attempt_history",
    "attempt_record",
    "begin_attempt_call",
    "build_attempt02_audit_report",
    "inline_attempt_entry",
    "ledger_bases",
    "normalize_quality_outcome",
    "read_attempt_history",
    "read_attempt_journal",
    "read_revision_row",
    "read_run_row",
    "read_workspace_status",
    "save_attempt_outcome",
    "settle_attempt_call",
    "validate_attempt_call",
    "validate_attempt_usage",
    "validate_authorization_record",
    "validate_closed_attempt",
]
