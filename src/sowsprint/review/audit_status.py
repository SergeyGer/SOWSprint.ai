"""Explicit audit status and completeness rules (Phase 5.7, P0.2).

A missing or broken Critic report must never be read as "no findings".  The persisted report carries an
``audit_status`` value (PASS / FAIL / INCOMPLETE / ERROR); where it is absent, the legacy rules are applied so
historical reports keep their meaning.  Only PASS counts as a passed audit for publication; INCOMPLETE and ERROR
leave the candidate unverified.
"""

from __future__ import annotations

from typing import Any

from ..models import AuditStatus


def audit_status_of(critique: Any) -> AuditStatus | None:
    """Return the explicit status, or a legacy status derived from ``passed``/``summary``.

    A missing/empty report returns ``None``; it is never interpreted as a passing or empty-findings report.
    """
    if not isinstance(critique, dict) or not critique:
        return None
    explicit = critique.get("audit_status")
    if explicit:
        try:
            return AuditStatus(str(explicit).upper())
        except ValueError:
            return AuditStatus.ERROR
    if bool(critique.get("degraded")):
        return AuditStatus.ERROR
    if "passed" not in critique or "findings" not in critique:
        return AuditStatus.INCOMPLETE
    if bool(critique.get("passed")):
        # Legacy reports without an explicit status are PASS only when they are complete enough to have
        # supported a verdict historically (a finding list plus a non-empty summary).
        if not str(critique.get("summary") or "").strip():
            return AuditStatus.INCOMPLETE
        return AuditStatus.PASS
    return AuditStatus.FAIL


def audit_report_is_complete(critique: Any) -> bool:
    """True when the report is usable as a fresh audit (completed checks, possibly with violations).

    PASS and FAIL are complete; INCOMPLETE and ERROR are not. A missing report is not complete.
    """
    status = audit_status_of(critique)
    if status not in (AuditStatus.PASS, AuditStatus.FAIL):
        return False
    return isinstance(critique, dict) and "findings" in critique and "passed" in critique


def audit_report_passed(critique: Any) -> bool | None:
    """Publication-style verdict: True only for PASS, False for FAIL, None for unverified/missing."""
    status = audit_status_of(critique)
    if status is AuditStatus.PASS:
        return True
    if status is AuditStatus.FAIL:
        return False
    return None


def is_audit_pass(critique: Any) -> bool:
    return audit_status_of(critique) is AuditStatus.PASS and bool((critique or {}).get("passed"))


def audit_passed_value(critique: Any) -> bool | None:
    """Value for the persisted ``audit_passed`` column: True PASS, False FAIL, None unverified."""
    return audit_report_passed(critique)


def error_audit_payload(
    error: str,
    *,
    run_id: str,
    revision: int,
    model: str = "",
    provider: str = "",
    audit_id: str = "",
) -> dict[str, Any]:
    """Explicitly unverified audit record for a failed/absent Critic call.

    It deliberately carries ``findings: None`` and ``findings_complete: False`` so a consumer cannot mistake a
    missing report for a clean report with zero findings.
    """
    reason = f"audit failed before a report was produced: {error}"
    return {
        "passed": False,
        "quality_score": None,
        "grounding_ratio": None,
        "hallucination_score": None,
        "summary": "",
        "findings": None,
        "findings_complete": False,
        "degraded": False,
        "audit_status": AuditStatus.ERROR.value,
        "audit_status_reason": reason,
        "audit_error": error,
        "audit_trace": {
            "audit_status": AuditStatus.ERROR.value,
            "audit_status_reason": reason,
            "raw_structured_response": None,
            "normalization": {"changed": 0, "error": ""},
            "calibration": {},
            "deterministic_checks": [],
            "mandatory_checks_complete": False,
            "errors": [error],
            "identifiers": {
                "run_id": run_id,
                "revision": revision,
                "audit_id": audit_id,
                "model": model,
                "provider": provider,
            },
        },
    }


__all__ = [
    "audit_passed_value",
    "audit_report_is_complete",
    "audit_report_passed",
    "audit_status_of",
    "error_audit_payload",
    "is_audit_pass",
]
