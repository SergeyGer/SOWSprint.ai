"""Attempt-aware Workspace history for Revision 9 (Phase 5.20B Attempt 02).

Revision 9 was audited twice.  Attempt 01 stopped on a Critic technical error; Attempt 02 made
three real Critic calls and produced one primary and two diagnostic results.  Both outcomes are
kept in ``revision.audit_report.attempt_history`` (and in an append-only history file outside the
Workspace).  This module normalises that history for the Workspace without mixing either attempt's
audit-trail entries: the current attempt is resolved by its exact primary/diagnostic entry ids and
authorization id, and an older attempt is shown only from its own embedded original report.

Read-only: no function here writes a store, calls a model or contacts an external system.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

NOT_ASSESSED_TEXT = "Audit not completed. Document quality not assessed."
NOT_ASSESSED_TEXT_RU = "Audit not completed. Document quality not assessed."

#: Finalization files copied into ``<workspace-root>/attempt-analysis``.
FINALIZATION_FILES = {
    "findings": "phase5.20b-attempt02-findings-consolidated.json",
    "comparison": "phase5.20b-attempt02-audit-comparison.json",
    "discrepancy": "phase5.20b-attempt02-discrepancy-analysis.json",
}


def _text(value: Any) -> str:
    return str(value or "").strip()


def _number(value: Any) -> float | None:
    try:
        return float(value) if value is not None and value != "" else None
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True)
class AttemptAuditOutcome:
    """One audit result inside an attempt (primary or diagnostic)."""

    ordinal: int
    role: str
    label: str
    entry_id: str
    freeze_entry_id: str
    audit_id: str
    execution_status: str
    quality_status: str
    quality_display: str
    candidate_acceptance_status: str
    findings_count: int
    blocking_count: int
    advisory_count: int
    raw_quality_score: float | None
    calibrated_quality_score: float | None
    grounding_ratio: float | None
    hallucination_score: float | None
    cost_usd: float
    prompt_tokens: int
    completion_tokens: int
    cached_tokens: int
    model: str
    provider: str
    quality_statement: str = ""

    @property
    def is_primary(self) -> bool:
        return self.role == "primary"

    @property
    def placeholder_excluded(self) -> bool:
        return self.quality_display == "NOT_ASSESSED"


@dataclass(frozen=True)
class AttemptOutcome:
    """One audited attempt for Revision 9, shown alongside (never instead of) the other."""

    attempt: int
    label: str
    authorization_id: str
    status: str
    recorded_at_utc: str
    audit_id: str
    reason: str
    outcome: str
    quality_display: str
    quality_assessed: bool
    placeholder_excluded: bool
    quality_statement: str
    quality_statement_ru: str
    source: str
    audits: tuple[AttemptAuditOutcome, ...]
    current: bool
    warnings: tuple[str, ...] = ()

    @property
    def audit_entry_ids(self) -> tuple[str, ...]:
        return tuple(item.entry_id for item in self.audits if item.entry_id)

    @property
    def freeze_entry_ids(self) -> tuple[str, ...]:
        return tuple(item.freeze_entry_id for item in self.audits if item.freeze_entry_id)

    @property
    def audit_count(self) -> int:
        return len(self.audits)

    @property
    def occurrences(self) -> int:
        return sum(item.findings_count for item in self.audits)

    @property
    def blocking_count(self) -> int:
        return sum(item.blocking_count for item in self.audits)

    @property
    def advisory_count(self) -> int:
        return sum(item.advisory_count for item in self.audits)

    @property
    def cost_usd(self) -> float:
        return round(sum(item.cost_usd for item in self.audits), 6)

    @property
    def prompt_tokens(self) -> int:
        return sum(item.prompt_tokens for item in self.audits)

    @property
    def completion_tokens(self) -> int:
        return sum(item.completion_tokens for item in self.audits)

    @property
    def cached_tokens(self) -> int:
        return sum(item.cached_tokens for item in self.audits)

    @property
    def all_execution_pass(self) -> bool:
        return bool(self.audits) and all(
            item.execution_status == "PASS" for item in self.audits
        )

    @property
    def all_quality_fail(self) -> bool:
        return bool(self.audits) and all(
            item.quality_display == "FAIL" for item in self.audits
        )


@dataclass(frozen=True)
class AttemptFinalization:
    """The finalized analysis package copied into this isolated Workspace contour."""

    available: bool
    source_dir: str
    findings: tuple[dict[str, Any], ...]
    finding_count: int
    comparison: dict[str, Any]
    discrepancy: dict[str, Any]
    errors: tuple[str, ...] = field(default_factory=tuple)


def _quality_for(record: dict[str, Any] | None) -> dict[str, Any]:
    quality = (record or {}).get("quality")
    return quality if isinstance(quality, dict) else {}


def _group_items(report: dict[str, Any] | None) -> tuple[dict[str, Any], ...]:
    group = (report or {}).get("audit_group")
    if not isinstance(group, dict):
        return ()
    items = group.get("audits") or []
    return tuple(item for item in items if isinstance(item, dict))


def _role(item: dict[str, Any]) -> str:
    return _text(item.get("role") or item.get("audit_role")).lower() or "diagnostic"


def _ordinal(item: dict[str, Any], fallback: int) -> int:
    for source in (item, item.get("identifiers") or {}, item.get("provenance") or {}):
        if isinstance(source, dict) and source.get("audit_ordinal") is not None:
            try:
                return int(source["audit_ordinal"])
            except (TypeError, ValueError):
                pass
    return fallback


def _audit_from_group_item(item: dict[str, Any], fallback: int) -> AttemptAuditOutcome:
    results = item.get("results") or {}
    role = _role(item)
    ordinal = _ordinal(item, fallback)
    display = _text(results.get("document_quality_status")) or "NOT_ASSESSED"
    if role != "primary" and display.upper() == "INCOMPLETE":
        display = "NOT_ASSESSED"
    return AttemptAuditOutcome(
        ordinal=ordinal,
        role=role,
        label="Primary audit" if role == "primary" else f"Diagnostic audit {max(ordinal - 1, 1)}",
        entry_id=_text(item.get("audit_entry_id")),
        freeze_entry_id=_text(item.get("freeze_entry_id")),
        audit_id=_text(item.get("audit_id")),
        execution_status=_text(results.get("audit_execution_status")) or "INCOMPLETE",
        quality_status=_text(results.get("document_quality_status")) or "INCOMPLETE",
        quality_display=display,
        candidate_acceptance_status=_text(results.get("candidate_acceptance_status"))
        or "NOT_EVALUATED",
        findings_count=int(results.get("findings_count") or 0),
        blocking_count=int(results.get("blocking_findings_count") or 0),
        advisory_count=int(results.get("advisory_findings_count") or 0),
        raw_quality_score=_number(results.get("quality_score")),
        calibrated_quality_score=_number(results.get("quality_score")),
        grounding_ratio=_number(results.get("grounding_ratio")),
        hallucination_score=_number(results.get("hallucination_score")),
        cost_usd=0.0,
        prompt_tokens=0,
        completion_tokens=0,
        cached_tokens=0,
        model="",
        provider="",
    )


def _audit_from_view(view: Any) -> AttemptAuditOutcome:
    label = "Primary audit" if view.role == "primary" else (
        f"Diagnostic audit {max(view.ordinal - 1, 1)}"
    )
    quality_display = _text(view.document_quality_status) or "INCOMPLETE"
    if not view.found:
        quality_display = "NOT_ASSESSED"
    findings_count = int(view.final_findings_count or 0)
    blocking = int(view.final_blocking_count or 0)
    return AttemptAuditOutcome(
        ordinal=int(view.ordinal),
        role=str(view.role),
        label=label,
        entry_id=_text(view.entry_id),
        freeze_entry_id="",
        audit_id=_text(view.audit_id),
        execution_status=_text(view.audit_execution_status) or "INCOMPLETE",
        quality_status=_text(view.document_quality_status) or "INCOMPLETE",
        quality_display=quality_display,
        candidate_acceptance_status=_text(view.candidate_acceptance_status)
        or "NOT_EVALUATED",
        findings_count=findings_count,
        blocking_count=blocking,
        advisory_count=max(findings_count - blocking, 0),
        raw_quality_score=view.raw_quality_score,
        calibrated_quality_score=view.calibrated_quality_score,
        grounding_ratio=view.grounding_ratio,
        hallucination_score=(
            (view.final_verdict or {}).get("hallucination_score")
            if isinstance(view.final_verdict, dict)
            else None
        ),
        cost_usd=float(view.cost_usd or 0.0),
        prompt_tokens=int(view.prompt_tokens or 0),
        completion_tokens=int(view.completion_tokens or 0),
        cached_tokens=int(view.cached_tokens or 0),
        model=_text(view.model),
        provider=_text(view.provider),
    )


def _current_attempt_outcomes(
    case: Any,
    bundle: Any,
    record: dict[str, Any],
    report: dict[str, Any],
) -> tuple[tuple[AttemptAuditOutcome, ...], tuple[str, ...]]:
    warnings: list[str] = []
    items = _group_items(report)
    group_primary = _text((report.get("audit_group") or {}).get("primary_audit_entry_id"))
    group_diagnostics = tuple(
        _text(value) for value in ((report.get("audit_group") or {}).get("diagnostic_audit_entry_ids") or [])
    )
    expected_entries = tuple(_text(value) for value in (record.get("audit_entry_ids") or []))
    group_entries = tuple(_text(item.get("audit_entry_id")) for item in items)
    if expected_entries and group_entries and set(expected_entries) != set(group_entries):
        warnings.append(
            "Attempt history audit entries do not exactly match the saved audit group; "
            "the attempt is shown from its saved group only."
        )
    if bundle is not None and getattr(bundle, "binding_ok", False):
        bundle_entries = tuple(
            view.entry_id
            for view in getattr(bundle, "audits", ())
            if getattr(view, "found", False)
        )
        if group_entries and set(group_entries) != set(bundle_entries):
            warnings.append(
                "The explicit audit-group entries differ from the loaded primary/diagnostic "
                "artefacts; the explicit group is authoritative."
            )
        if group_primary and getattr(bundle.primary, "entry_id", "") != group_primary:
            warnings.append("The loaded primary audit entry differs from the explicit group.")
        current_diagnostics = tuple(
            view.entry_id for view in getattr(bundle, "diagnostics", ())
        )
        if group_diagnostics and current_diagnostics != group_diagnostics:
            warnings.append("The loaded diagnostic audit entries differ from the explicit group.")
        expected_auth = _text(report.get("attempt_authorization_id"))
        current_number = report.get("attempt")
        for view in getattr(bundle, "audits", ()):
            if not getattr(view, "found", False):
                continue
            identifiers = getattr(view, "identifiers", {}) or {}
            entry_auth = _text(identifiers.get("attempt_authorization_id"))
            entry_attempt = identifiers.get("attempt")
            if expected_auth and entry_auth and entry_auth != expected_auth:
                warnings.append(
                    f"Audit entry {view.entry_id} belongs to a different attempt authorization."
                )
            if current_number is not None and entry_attempt is not None:
                try:
                    if int(entry_attempt) != int(current_number):
                        warnings.append(
                            f"Audit entry {view.entry_id} belongs to attempt {entry_attempt}, "
                            f"not the current attempt {current_number}."
                        )
                except (TypeError, ValueError):
                    warnings.append(
                        f"Audit entry {view.entry_id} has an unreadable attempt number."
                    )
    # Build strictly from the explicit group and attach cost/tokens from the matching loaded view,
    # never from another attempt's matching revision/digest records.
    view_by_entry = {}
    if bundle is not None:
        view_by_entry = {
            getattr(view, "entry_id", ""): view
            for view in getattr(bundle, "audits", ())
            if getattr(view, "found", False)
        }
    outcomes: list[AttemptAuditOutcome] = []
    for index, item in enumerate(items, start=1):
        base = _audit_from_group_item(item, index)
        view = view_by_entry.get(base.entry_id)
        if view is not None:
            from_view = _audit_from_view(view)
            base = AttemptAuditOutcome(
                **{
                    **base.__dict__,
                    "execution_status": from_view.execution_status,
                    "quality_status": from_view.quality_status,
                    "quality_display": from_view.quality_display,
                    "candidate_acceptance_status": from_view.candidate_acceptance_status,
                    "findings_count": from_view.findings_count,
                    "blocking_count": from_view.blocking_count,
                    "advisory_count": from_view.advisory_count,
                    "raw_quality_score": from_view.raw_quality_score,
                    "calibrated_quality_score": from_view.calibrated_quality_score,
                    "grounding_ratio": from_view.grounding_ratio,
                    "hallucination_score": from_view.hallucination_score,
                    "cost_usd": from_view.cost_usd,
                    "prompt_tokens": from_view.prompt_tokens,
                    "completion_tokens": from_view.completion_tokens,
                    "cached_tokens": from_view.cached_tokens,
                    "model": from_view.model,
                    "provider": from_view.provider,
                    "freeze_entry_id": base.freeze_entry_id,
                    "label": base.label,
                }
            )
        outcomes.append(base)
    return tuple(outcomes), tuple(warnings)


def _historical_attempt_outcomes(record: dict[str, Any]) -> tuple[AttemptAuditOutcome, ...]:
    original = record.get("original_audit_report")
    items = _group_items(original if isinstance(original, dict) else None)
    if not items:
        return ()
    return tuple(
        _audit_from_group_item(item, index) for index, item in enumerate(items, start=1)
    )


def build_attempt_outcomes(case: Any, bundle: Any | None = None) -> tuple[AttemptOutcome, ...]:
    """Return both Revision 9 attempts, each from its own saved audit group.

    The current attempt is matched against the explicitly bound primary/diagnostic audit entries;
    historical attempts are read from their preserved ``original_audit_report``.  Thus a
    diagnostic from Attempt 01 can never be selected as Attempt 02's primary (and vice versa).
    """
    report = getattr(getattr(case, "revision", None), "audit_report", None)
    if not isinstance(report, dict):
        return ()
    history = report.get("attempt_history")
    if not isinstance(history, list) or not history:
        return ()
    current_number = report.get("attempt")
    outcomes: list[AttemptOutcome] = []
    for raw in sorted(
        (item for item in history if isinstance(item, dict)),
        key=lambda item: int(item.get("attempt") or 0),
    ):
        attempt = int(raw.get("attempt") or 0)
        quality = _quality_for(raw)
        assessed = bool(quality.get("quality_assessed", attempt == current_number))
        display = _text(quality.get("document_quality_display")) or (
            _text(quality.get("document_quality_status")) if assessed else "NOT_ASSESSED"
        )
        if not assessed:
            display = "NOT_ASSESSED"
        if attempt == current_number:
            audits, warnings = _current_attempt_outcomes(case, bundle, raw, report)
            source = "saved_audit_group"
            if _text(raw.get("authorization_id")) != _text(report.get("attempt_authorization_id")):
                warnings = (
                    *warnings,
                    "Attempt authorization id differs between the row and the current attempt.",
                )
        else:
            audits = _historical_attempt_outcomes(raw)
            warnings = ()
            source = "preserved_original_report"
        if not audits:
            warnings = (
                *warnings,
                "No audit results are recorded for this attempt; its outcome is shown from "
                "the preserved quality record.",
            )
        if not assessed:
            # A technical stop's 0.0/failed display is a placeholder, not a quality verdict.
            audits = tuple(
                replace(
                    audit,
                    quality_status="NOT_ASSESSED",
                    quality_display="NOT_ASSESSED",
                    raw_quality_score=None,
                    calibrated_quality_score=None,
                    grounding_ratio=None,
                    hallucination_score=None,
                    findings_count=0,
                    blocking_count=0,
                    advisory_count=0,
                )
                for audit in audits
            )
        outcomes.append(
            AttemptOutcome(
                attempt=attempt,
                label=_text(raw.get("attempt_label")) or f"Attempt {attempt:02d}",
                authorization_id=_text(raw.get("authorization_id")),
                status=_text(raw.get("status")) or "unknown",
                recorded_at_utc=_text(raw.get("recorded_at_utc")),
                audit_id=_text(raw.get("audit_id")),
                reason=_text(raw.get("reason")),
                outcome=_text(quality.get("outcome")) or "NOT_ASSESSED",
                quality_display=display,
                quality_assessed=assessed,
                placeholder_excluded=bool(quality.get("quality_placeholder_excluded")),
                quality_statement=_text(quality.get("quality_statement"))
                or ("" if assessed else NOT_ASSESSED_TEXT),
                quality_statement_ru=_text(quality.get("quality_statement_ru"))
                or ("" if assessed else NOT_ASSESSED_TEXT_RU),
                source=source,
                audits=audits,
                current=attempt == current_number,
                warnings=warnings,
            )
        )
    return tuple(outcomes)


def attempt_history_lines(outcomes: tuple[AttemptOutcome, ...]) -> tuple[str, ...]:
    """Compact, deterministic history lines for the exported Workspace review report."""
    lines: list[str] = []
    for outcome in outcomes:
        if not outcome.quality_assessed:
            quality = outcome.quality_statement or NOT_ASSESSED_TEXT
            extra = " Technical-stop placeholder excluded from quality/correction statistics."
            entry_ids = ", ".join(outcome.audit_entry_ids) or "no audit entry"
            lines.append(
                f"{outcome.label} ({outcome.authorization_id}) — {quality} · audit execution "
                f"{(outcome.audits[0].execution_status if outcome.audits else 'ERROR')} · "
                f"cost USD {outcome.cost_usd:.2f} · audit entry {entry_ids}.{extra}"
            )
            continue
        audit_bits = "; ".join(
            f"{audit.label}: execution {audit.execution_status}, quality "
            f"{audit.quality_display}, {audit.findings_count} finding(s), "
            f"acceptance {audit.candidate_acceptance_status}"
            for audit in outcome.audits
        )
        lines.append(
            f"{outcome.label} ({outcome.authorization_id}) — revision {outcome.status}; "
            f"{audit_bits} · unique findings are counted in the consolidated section · "
            f"cost USD {outcome.cost_usd:.6f}."
        )
    return tuple(lines)


def load_attempt_finalization(config: Any) -> AttemptFinalization:
    """Load the Attempt 02 finalized analysis copied into this isolated Workspace root.

    A missing package is reported explicitly; the page then falls back to the audit-trail
    findings without inventing analysis text.
    """
    root = Path(getattr(config, "store_root", "") or "") / "attempt-analysis"
    payloads: dict[str, dict[str, Any]] = {}
    errors: list[str] = []
    for key, filename in FINALIZATION_FILES.items():
        path = root / filename
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            errors.append(f"missing {filename}")
            continue
        except (OSError, ValueError) as exc:
            errors.append(f"unreadable {filename} ({type(exc).__name__})")
            continue
        if isinstance(value, dict):
            payloads[key] = value
        else:
            errors.append(f"{filename} is not a JSON object")
    findings = payloads.get("findings") or {}
    finding_rows = findings.get("findings") if isinstance(findings, dict) else None
    return AttemptFinalization(
        available=bool(payloads.get("findings")),
        source_dir=str(root),
        findings=tuple(
            item for item in (finding_rows or []) if isinstance(item, dict)
        ),
        finding_count=len(finding_rows or []) if finding_rows is not None else 0,
        comparison=payloads.get("comparison") or {},
        discrepancy=payloads.get("discrepancy") or {},
        errors=tuple(errors),
    )


__all__ = [
    "FINALIZATION_FILES",
    "NOT_ASSESSED_TEXT",
    "NOT_ASSESSED_TEXT_RU",
    "AttemptAuditOutcome",
    "AttemptFinalization",
    "AttemptOutcome",
    "attempt_history_lines",
    "build_attempt_outcomes",
    "load_attempt_finalization",
]
