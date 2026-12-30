"""Phase 5.20B mandatory paid-call validator and restart-safe call journal.

The Phase 5.20B executor must *not* be able to spend money merely because a
record says ``AUTHORIZED``.  Every call goes through :func:`validate_call_mandate`,
which delegates the authorization/immutable-input consistency checks to
:func:`scenario_b_revision9_a1_preflight.evaluate_preflight` and adds the
call-ordinal, model, max-output and journal checks.  :func:`begin_call`
validates and then reserves the next ordinal in an append-only journal *before*
the network call.  :func:`settle_call` records the actual usage afterwards.

The journal is deliberately conservative: a reservation that is never settled
(count, cost, tokens) still counts as a used call at its worst-case cost.  A
process restart therefore cannot re-use an ordinal, exceed three calls, or
spend past the USD 3.00 phase cap.  Nothing in this module calls a model,
network or store.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import scenario_b_revision9_a1_preflight as preflight

PHASE = "5.20B"
AUTHORISATION_ID = preflight.AUTHORISATION_ID
PHASE_CAP_USD = preflight.PHASE_CAP_USD
OVERALL_REMAINING_USD = preflight.OVERALL_REMAINING_USD
CRITIC_CALLS = preflight.CRITIC_CALLS
AUDIT_ROLES = dict(preflight.AUDIT_ROLES)
CRITIC_MODEL = preflight.CRITIC_MODEL
CRITIC_PROVIDER = preflight.CRITIC_PROVIDER
MAX_OUTPUT_TOKENS_PER_CALL = preflight.MAX_OUTPUT_TOKENS_PER_CALL
FROZEN_BUILD_ID = preflight.FROZEN_BUILD_ID
FROZEN_SNAPSHOT_DIGEST = preflight.FROZEN_SNAPSHOT_DIGEST
FROZEN_AUDIT_GROUP_ID = preflight.FROZEN_AUDIT_GROUP_ID
FROZEN_DOCUMENT_SHA256 = preflight.FROZEN_DOCUMENT_SHA256
FROZEN_REQUEST_SHA256 = preflight.FROZEN_REQUEST_SHA256
FROZEN_CONFIG_FILE_SHA256 = preflight.FROZEN_CONFIG_FILE_SHA256


class MandateRefused(RuntimeError):  # noqa: N818
    """A paid call was refused by the mandatory validator."""

    def __init__(self, result: dict[str, Any]) -> None:
        self.result = result
        codes = ", ".join(result.get("blocker_codes") or [])
        super().__init__(f"paid call refused by Phase 5.20B mandate: {codes}")


class JournalError(RuntimeError):
    """The call journal is corrupt or inconsistent."""


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


def _sha256_json(value: Any) -> str:
    encoded = json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _read_events(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    events: list[dict[str, Any]] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError as exc:
            raise JournalError(f"line {number} is not valid JSON: {exc}") from exc
        if not isinstance(payload, dict):
            raise JournalError(f"line {number} is not a JSON object")
        events.append(payload)
    return events


def usage_from_events(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Derive cumulative call/budget state from an append-only event list."""
    reserved: dict[int, dict[str, Any]] = {}
    settled: dict[int, dict[str, Any]] = {}
    order: list[int] = []
    authorization_ids: set[str] = set()
    for event in events:
        kind = event.get("event")
        if kind not in {"reserve", "settle"}:
            continue
        if event.get("authorization_id") is not None:
            authorization_ids.add(str(event["authorization_id"]))
        ordinal = int(event.get("call_ordinal"))
        if kind == "reserve":
            if ordinal in reserved:
                raise JournalError(f"call ordinal {ordinal} was reserved twice")
            if ordinal != len(order) + 1:
                raise JournalError(
                    f"call ordinal {ordinal} is out of sequence; expected {len(order) + 1}"
                )
            if ordinal < 1 or ordinal > CRITIC_CALLS:
                raise JournalError(f"call ordinal {ordinal} is outside 1..{CRITIC_CALLS}")
            if AUDIT_ROLES.get(ordinal) != event.get("role"):
                raise JournalError(
                    f"call ordinal {ordinal} has role {event.get('role')!r}, expected "
                    f"{AUDIT_ROLES.get(ordinal)!r}"
                )
            reserved[ordinal] = event
            order.append(ordinal)
        else:
            if ordinal not in reserved:
                raise JournalError(f"call ordinal {ordinal} was settled before reservation")
            if ordinal in settled:
                raise JournalError(f"call ordinal {ordinal} was settled twice")
            settled[ordinal] = event
    if len(authorization_ids) > 1:
        raise JournalError(
            "the journal mixes authorization ids: " + ", ".join(sorted(authorization_ids))
        )
    if len(order) > CRITIC_CALLS:
        raise JournalError("the journal records more than three calls")
    total = 0.0
    reserved_total = 0.0
    for ordinal in order:
        reservation = reserved[ordinal]
        reserved_usd = float(reservation.get("reserved_usd") or 0.0)
        reserved_total += reserved_usd
        if ordinal in settled:
            actual = settled[ordinal].get("actual_cost_usd")
            total += float(reserved_usd if actual is None else actual)
        else:
            # Conservative: an unsettled reservation counts at worst-case cost.
            total += reserved_usd
    if total > PHASE_CAP_USD + 1e-9:
        raise JournalError(
            f"journal spend USD {total:.6f} exceeds the USD {PHASE_CAP_USD:.2f} cap"
        )
    if total > OVERALL_REMAINING_USD + 1e-9:
        raise JournalError("journal spend exceeds the remaining project budget")
    settled_ordinals = sorted(settled)
    failed_calls = [
        ordinal
        for ordinal in order
        if ordinal in settled
        and (
            settled[ordinal].get("success") is not True
            or str(settled[ordinal].get("audit_execution_status") or "PASS") != "PASS"
        )
    ]
    return {
        "failed_calls": failed_calls,
        "calls_used": len(order),
        "spent_usd": round(total, 6),
        "reserved_usd": round(reserved_total, 6),
        "settled_usd": round(
            sum(float(settled[o].get("actual_cost_usd") or 0.0) for o in settled_ordinals),
            6,
        ),
        "used_call_ordinals": list(order),
        "settled_ordinals": settled_ordinals,
        "unsettled_ordinals": [o for o in order if o not in settled],
        "authorization_ids": sorted(authorization_ids),
        "events": events,
    }


def read_journal(path: str | Path) -> dict[str, Any]:
    return usage_from_events(_read_events(Path(path)))


def _append_event(path: Path, event: dict[str, Any]) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    with path.open("a", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            handle.write(line)
            handle.flush()
            os.fsync(handle.fileno())
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    return read_journal(path)


def validate_call_mandate(
    *,
    authorization: dict[str, Any],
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
    config_file_sha256: str,
    request_file_sha256: str | None,
    call_ordinal: int,
    journal_path: str | Path | None = None,
    usage: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate one prospective paid call, including cumulative journal usage."""
    if usage is None:
        usage = read_journal(journal_path) if journal_path else usage_from_events([])
    extra_blockers: list[dict[str, Any]] = []

    def block(code: str, message: str, detail: Any = None) -> None:
        extra_blockers.append({"code": code, "message": message, "detail": detail})

    if authorization.get("authorisation_id") != AUTHORISATION_ID:
        block("AUTHORIZATION_ID_MISMATCH", "authorization id does not match the 5.20B id")
    if str(authorization.get("phase") or "") not in {"5.20A1", "5.20B"}:
        block("AUTHORIZATION_PHASE_MISMATCH", "authorization phase is not 5.20A1/5.20B")
    if authorization.get("critic_model", CRITIC_MODEL) != CRITIC_MODEL:
        block("MODEL_MISMATCH", "authorization critic_model must be gpt-6.1-terra")
    if authorization.get("critic_provider", CRITIC_PROVIDER) != CRITIC_PROVIDER:
        block("MODEL_MISMATCH", "authorization critic_provider must be openai")
    if int(authorization.get("max_output_tokens_per_call", MAX_OUTPUT_TOKENS_PER_CALL)) != (
        MAX_OUTPUT_TOKENS_PER_CALL
    ):
        block("MAX_TOKENS_MISMATCH", "authorization max_output_tokens_per_call must be 12000")

    critic = ((config or {}).get("models") or {}).get("critic") or {}
    if critic.get("model") != CRITIC_MODEL or critic.get("provider") != CRITIC_PROVIDER:
        block("MODEL_MISMATCH", "configuration Critic model/provider is not gpt-6.1-terra/openai")
    if critic.get("execution") != "live_full_audit":
        block("MODEL_MISMATCH", "configuration Critic execution must be live_full_audit")
    request_payload = (request_artifact or {}).get("request") or {}
    if request_payload.get("max_tokens_requested") != MAX_OUTPUT_TOKENS_PER_CALL:
        block("MAX_TOKENS_MISMATCH", "Critic request max_tokens_requested must be 12000")
    if request_payload.get("schema") != "CritiqueReport":
        block("REQUEST_CONTENT", "Critic request schema must be CritiqueReport")
    if request_payload.get("node") != "critic":
        block("REQUEST_CONTENT", "Critic request node must be critic")
    if (request_artifact or {}).get("critic_request_sha256") != FROZEN_REQUEST_SHA256:
        block("REQUEST_HASH", "Critic request artifact is not the frozen request")

    journal_ids = set(usage.get("authorization_ids") or [])
    if journal_ids and journal_ids != {AUTHORISATION_ID}:
        block(
            "JOURNAL_AUTHORIZATION_MISMATCH",
            "the call journal belongs to a different authorization",
            sorted(journal_ids),
        )
    if int(usage.get("calls_used") or 0) != len(usage.get("used_call_ordinals") or []):
        block("CALL_USAGE_INCONSISTENT", "journal call count is inconsistent")
    if usage.get("unsettled_ordinals"):
        block(
            "CALL_ORDINAL",
            "a previous call reservation is unsettled; stop rather than retry or continue",
            usage.get("unsettled_ordinals"),
        )
    if usage.get("failed_calls"):
        block(
            "PREVIOUS_CALL_FAILED",
            "a previous paid call failed or was incomplete; stop rather than continue",
            usage.get("failed_calls"),
        )
    if call_ordinal in (usage.get("used_call_ordinals") or []):
        block("CALL_ORDINAL", "the requested call ordinal was already reserved")

    result = preflight.evaluate_preflight(
        authorization=authorization,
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
    if extra_blockers:
        result = dict(result)
        result["blockers"] = list(result.get("blockers") or []) + extra_blockers
        result["blocker_codes"] = sorted(
            {item["code"] for item in result["blockers"]}
        )
        result["blocked"] = True
        result["ready_for_live"] = False
    result = dict(result)
    result["usage"] = {
        key: value
        for key, value in usage.items()
        if key not in {"events", "authorization_ids"}
    }
    result["call_ordinal"] = int(call_ordinal)
    result["authorization_id"] = AUTHORISATION_ID
    result["journal_path"] = str(journal_path) if journal_path else None
    result["paid_calls_made_by_validator"] = 0
    result["network_calls_made_by_validator"] = 0
    return result


def begin_call(
    *,
    journal_path: str | Path,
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
    """Refuse unless validated, then reserve the next call ordinal before the network call."""
    if validated.get("blocked") or not validated.get("ready_for_live"):
        raise MandateRefused(validated)
    if int(validated.get("call_ordinal") or 0) != int(call_ordinal):
        raise MandateRefused(
            {**validated, "blocked": True, "ready_for_live": False,
             "blocker_codes": ["CALL_ORDINAL"]}
        )
    if AUDIT_ROLES.get(int(call_ordinal)) != role:
        raise MandateRefused(
            {**validated, "blocked": True, "ready_for_live": False,
             "blocker_codes": ["AUDIT_PLAN"]}
        )
    path = Path(journal_path)
    with path.open("a+", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            usage = read_journal(path)
            if usage["calls_used"] >= CRITIC_CALLS:
                raise MandateRefused(
                    {**validated, "blocked": True, "ready_for_live": False,
                     "blocker_codes": ["CALL_LIMIT_EXCEEDED"]}
                )
            if call_ordinal in usage["used_call_ordinals"]:
                raise MandateRefused(
                    {**validated, "blocked": True, "ready_for_live": False,
                     "blocker_codes": ["CALL_ORDINAL"]}
                )
            if call_ordinal != usage["calls_used"] + 1:
                raise MandateRefused(
                    {**validated, "blocked": True, "ready_for_live": False,
                     "blocker_codes": ["CALL_ORDINAL"]}
                )
            if usage["spent_usd"] + float(reserved_usd) > PHASE_CAP_USD + 1e-9:
                raise MandateRefused(
                    {**validated, "blocked": True, "ready_for_live": False,
                     "blocker_codes": ["BUDGET_EXCEEDED"]}
                )
            event = {
                "event": "reserve",
                "phase": PHASE,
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
                "reserved_at_utc": _utc_now(),
            }
            handle.write(
                json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                + "\n"
            )
            handle.flush()
            os.fsync(handle.fileno())
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    return read_journal(path)


def settle_call(
    *,
    journal_path: str | Path,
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
    """Record actual usage for a reserved call.  Can never un-reserve a call."""
    path = Path(journal_path)
    if not path.is_file():
        raise JournalError("cannot settle a call before the journal exists")
    with path.open("a+", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            usage = read_journal(path)
            if call_ordinal not in usage["used_call_ordinals"]:
                raise JournalError(f"call ordinal {call_ordinal} was never reserved")
            if call_ordinal in usage["settled_ordinals"]:
                raise JournalError(f"call ordinal {call_ordinal} was already settled")
            if usage["authorization_ids"] not in ([], [authorization_id]):
                raise JournalError("journal authorization id does not match")
            event = {
                "event": "settle",
                "phase": PHASE,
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
                "settled_at_utc": _utc_now(),
            }
            handle.write(
                json.dumps(event, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                + "\n"
            )
            handle.flush()
            os.fsync(handle.fileno())
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    return read_journal(path)


def journal_sha256(path: str | Path) -> str:
    target = Path(path)
    if not target.is_file():
        return ""
    return hashlib.sha256(target.read_bytes()).hexdigest()


__all__ = [
    "AUDIT_ROLES",
    "AUTHORISATION_ID",
    "CRITIC_CALLS",
    "CRITIC_MODEL",
    "CRITIC_PROVIDER",
    "FROZEN_AUDIT_GROUP_ID",
    "FROZEN_BUILD_ID",
    "FROZEN_CONFIG_FILE_SHA256",
    "FROZEN_DOCUMENT_SHA256",
    "FROZEN_REQUEST_SHA256",
    "FROZEN_SNAPSHOT_DIGEST",
    "MAX_OUTPUT_TOKENS_PER_CALL",
    "PHASE",
    "PHASE_CAP_USD",
    "JournalError",
    "MandateRefused",
    "begin_call",
    "journal_sha256",
    "read_journal",
    "settle_call",
    "usage_from_events",
    "validate_call_mandate",
]
