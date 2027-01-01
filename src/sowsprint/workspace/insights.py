"""Owner-facing Workspace insights across the three Scenario B audits (Phase 5.17E).

The Workspace needs to show the primary audit and each diagnostic audit separately, consolidate
their findings, display the mandatory-check status, and bind the Jira/Notion dry-run plan to the
exact frozen revision digest.  Everything here is read-only: runs, clarifications and audit-trail
artifacts are inspected through the configured isolated contour and no decision or external write
is made.

Important design rules
----------------------
* The **primary** audit is selected by its explicit role/ordinal (audit 1), never by "the newest
  audit-trail row" — diagnostic 3 can have the same audit id/snapshot digest and is written later.
* A missing diagnostic audit is shown as missing.  It is never synthesized from the primary result.
* The gate remains the server's decision.  This module only computes display rows; the page uses
  ``WorkspaceCase.gate`` / ``WorkspaceCase.status_reason`` for approval eligibility.
* Finding consolidation is conservative: explicit finding identifiers win; otherwise findings are
  grouped only when their normalised descriptions are strongly similar.  The method is disclosed
  in the result so the owner can treat unmatched wording as separate findings.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..export.sow_pdf import render_sow_pdf, schedule_identifier
from ..models import SOWDocument
from ..review.scenario_b_audit_trail import list_audit_records, verify_audit_store
from .config import WorkspaceConfig
from .service import WorkspaceCase

#: The audit group is fixed by the Phase 5.16/5.17 authorisation: one primary and two diagnostics.
EXPECTED_AUDITS = 3
PRIMARY_ORDINAL = 1
_DIAGNOSTIC_ORDINALS = (2, 3)
_STOP_WORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
        "if", "in", "into", "is", "it", "its", "may", "no", "not", "of", "on", "or",
        "such", "than", "that", "the", "their", "then", "there", "these", "this", "to",
        "was", "were", "which", "when", "where", "while", "with", "would", "could",
        "can", "should", "any", "all", "also", "more", "most", "other", "some", "only",
        "own", "same", "so", "too", "very", "just", "parties", "party", "agreement",
        "contract", "clause", "clauses", "schedule", "schedules", "draft",
    }
)
_SEVERITY_ORDER = {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}


# ---------------------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------------------
def _read_json(path: Path) -> tuple[dict[str, Any] | None, str]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None, f"missing {path.name}"
    except (OSError, ValueError) as exc:
        return None, f"{path.name} could not be read ({type(exc).__name__})"
    if not isinstance(value, dict):
        return None, f"{path.name} is not a JSON object"
    return value, ""


def _upper(value: Any) -> str:
    return str(value or "").strip().upper()


def _float(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number


def _int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _clean_text(value: Any) -> str:
    return " ".join(str(value or "").split())


def _short(value: str, limit: int = 240) -> str:
    text = _clean_text(value)
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _ordinal(record: dict[str, Any]) -> int | None:
    identifiers = record.get("identifiers") or {}
    provenance = record.get("provenance") or {}
    for source in (identifiers, provenance, record):
        raw = source.get("audit_ordinal") if isinstance(source, dict) else None
        try:
            return int(raw)
        except (TypeError, ValueError):
            continue
    return None


def _role(record: dict[str, Any]) -> str:
    identifiers = record.get("identifiers") or {}
    provenance = record.get("provenance") or {}
    for source in (identifiers, provenance, record):
        if not isinstance(source, dict):
            continue
        for key in ("audit_role", "primary_or_diagnostic", "role"):
            raw = source.get(key)
            if raw:
                lowered = str(raw).strip().lower()
                if lowered in {"primary", "diagnostic"}:
                    return lowered
    return "primary" if _ordinal(record) == PRIMARY_ORDINAL else "diagnostic"


def _matches_revision(record: dict[str, Any], case: WorkspaceCase) -> bool:
    identifiers = record.get("identifiers") or {}
    provenance = record.get("provenance") or {}
    run_id = (
        record.get("run_id")
        or identifiers.get("run_id")
        or provenance.get("run_id")
    )
    revision = (
        record.get("revision_number")
        or identifiers.get("revision")
        or provenance.get("revision")
    )
    digest = (
        record.get("snapshot_digest")
        or identifiers.get("snapshot_hash")
        or provenance.get("snapshot_hash")
        or identifiers.get("snapshot_digest")
    )
    try:
        same_revision = int(revision) == case.revision_number
    except (TypeError, ValueError):
        same_revision = False
    return (
        str(run_id or "") == case.run_id
        and same_revision
        and str(digest or "") == case.snapshot_digest
    )


def _audit_record_candidates(root: Path) -> tuple[list[dict[str, Any]], str]:
    if not root.exists():
        return [], f"audit trail not found at {root}"
    try:
        records = list_audit_records(root)
    except Exception as exc:  # advisory display; the server gate still owns approval
        return [], f"audit trail could not be read ({type(exc).__name__})"
    candidates = [
        record
        for record in records
        if record.get("record_type", "audit") != "input_freeze"
        and "final_verdict_sha256" in record
    ]
    return candidates, ""


def _freeze_candidates(root: Path) -> tuple[list[dict[str, Any]], str]:
    if not root.exists():
        return [], f"audit trail not found at {root}"
    try:
        records = list_audit_records(root)
    except Exception as exc:
        return [], f"audit trail could not be read ({type(exc).__name__})"
    return [
        record for record in records if record.get("record_type") == "input_freeze"
    ], ""


# ---------------------------------------------------------------------------------------
# Audit results
# ---------------------------------------------------------------------------------------
@dataclass(frozen=True)
class AuditFinding:
    category: str
    severity: str
    location: str
    description: str
    evidence: str
    remediation: str
    classification: str = ""
    confidence: float | None = None
    issue_key: str = ""


def _findings_from_report(
    report: dict[str, Any] | None,
    findings: list[dict[str, Any]] | None = None,
) -> tuple[AuditFinding, ...]:
    raw_findings = findings if findings is not None else (report or {}).get("findings") or []
    candidate = (report or {}).get("candidate_acceptance") or {}
    classification_by_key: dict[str, tuple[str, float | None]] = {}
    for item in candidate.get("finding_classification") or []:
        if not isinstance(item, dict):
            continue
        finding = item.get("finding") or {}
        key = str(finding.get("description") or "")
        if key:
            classification_by_key[key] = (
                str(item.get("status") or ""),
                _float(item.get("confidence")),
            )
    result: list[AuditFinding] = []
    for raw in raw_findings:
        if not isinstance(raw, dict):
            continue
        description = str(raw.get("description") or raw.get("claim") or "")
        classification, confidence = classification_by_key.get(description, ("", None))
        issue_key = ""
        for key in ("finding_id", "issue_key", "issue_id", "id", "finding_key"):
            if raw.get(key):
                issue_key = str(raw[key])
                break
        result.append(
            AuditFinding(
                category=str(raw.get("category") or "unknown"),
                severity=str(raw.get("severity") or "unknown"),
                location=str(raw.get("location") or ""),
                description=description,
                evidence=str(raw.get("evidence") or ""),
                remediation=str(raw.get("remediation") or ""),
                classification=classification,
                confidence=confidence,
                issue_key=issue_key,
            )
        )
    return tuple(result)


@dataclass(frozen=True)
class AuditView:
    ordinal: int
    role: str
    label: str
    short_label: str
    entry_id: str
    audit_id: str
    found: bool
    source: str
    error: str
    cost_usd: float
    prompt_tokens: int
    completion_tokens: int
    cached_tokens: int
    model: str
    provider: str
    audit_execution_status: str
    document_quality_status: str
    candidate_acceptance_status: str
    human_approval_status: str
    publication_eligibility: str
    audit_status: str
    audit_status_reason: str
    raw_quality_score: float | None
    raw_passed: bool | None
    raw_finding_count: int | None
    raw_blocking_count: int | None
    raw_verdict: dict[str, Any]
    calibrated_quality_score: float | None
    judge_quality_score: float | None
    grounding_ratio: float | None
    measured_grounding: float | None
    calibration: dict[str, Any]
    final_findings_count: int
    final_blocking_count: int
    dismissed_count: int
    final_verdict: dict[str, Any]
    deterministic_checks: tuple[dict[str, Any], ...]
    findings: tuple[AuditFinding, ...]
    identifiers: dict[str, Any]
    provenance: dict[str, Any]

    @property
    def is_primary(self) -> bool:
        return self.role == "primary"

    @property
    def deterministic_ok(self) -> bool:
        if not self.found or not self.deterministic_checks:
            return False
        for item in self.deterministic_checks:
            if str(item.get("status") or "").strip().lower() != "completed":
                return False
            if str(item.get("error") or "").strip():
                return False
            if _int(item.get("added")):
                return False
            if item.get("findings"):
                return False
            nested = item.get("checks") or {}
            nested_values = nested.values() if isinstance(nested, dict) else nested
            for check in nested_values:
                if isinstance(check, dict) and check.get("ok") is False:
                    return False
        return True

    @property
    def deterministic_label(self) -> str:
        if not self.found:
            return "NOT AVAILABLE"
        if not self.deterministic_checks:
            return "UNVERIFIED"
        return "PASS" if self.deterministic_ok else "FAIL"

    @property
    def semantic_ok(self) -> bool | None:
        if not self.found:
            return None
        for item in self.deterministic_checks:
            if item.get("name") == "scenario_b_semantic_support":
                if str(item.get("status") or "").strip().lower() != "completed":
                    return False
                if str(item.get("error") or "").strip():
                    return False
                claims = _int(item.get("claims"))
                verified = _int(item.get("claims_verified"))
                return claims == 0 or claims == verified
        calibration = self.calibration or {}
        value = calibration.get("scenario_b_semantic_ok")
        return bool(value) if value is not None else None

    @property
    def commercial_ok(self) -> bool | None:
        if not self.found:
            return None
        calibration = self.calibration or {}
        value = calibration.get("scenario_b_commercial_consistency_ok")
        candidate = self.final_verdict.get("candidate_acceptance") or {}
        commercial_report = candidate.get("commercial_terms_report") or {}
        protected = candidate.get("protected_terms_intact")
        known = [item for item in (value, commercial_report.get("intact"), protected) if item is not None]
        return all(bool(item) for item in known) if known else None

    @property
    def semantic_claims(self) -> tuple[int, int]:
        for item in self.deterministic_checks:
            if item.get("name") == "scenario_b_semantic_support":
                return _int(item.get("claims")), _int(item.get("claims_verified"))
        return 0, 0

    @property
    def cost_label(self) -> str:
        if not self.found or not self.cost_usd:
            return "not recorded"
        return f"${self.cost_usd:.6f}"

    @property
    def audit_entry_label(self) -> str:
        return self.entry_id or "no audit-trail entry"

    @property
    def raw_label(self) -> str:
        if not self.found:
            return "not available"
        if self.raw_verdict:
            score = self.raw_quality_score
            findings = self.raw_finding_count
            bits = []
            if score is not None:
                bits.append(f"quality {score:g}")
            if findings is not None:
                bits.append(f"{findings} finding(s)")
            if self.raw_passed is not None:
                bits.append("passed" if self.raw_passed else "not passed")
            if bits:
                return "; ".join(bits)
        return "not recorded in the artifact"

    @property
    def calibrated_label(self) -> str:
        if not self.found:
            return "not available"
        if self.calibrated_quality_score is None and self.judge_quality_score is None:
            return "not recorded in the artifact"
        bits = []
        if self.judge_quality_score is not None:
            bits.append(f"judge {self.judge_quality_score:g}")
        if self.calibrated_quality_score is not None:
            bits.append(f"calibrated {self.calibrated_quality_score:g}")
        return "; ".join(bits)


def _view_from_payload(
    *,
    ordinal: int,
    role: str,
    label: str,
    entry_id: str,
    audit_id: str,
    final: dict[str, Any],
    deterministic_checks: list[dict[str, Any]],
    source: str,
    identifiers: dict[str, Any],
    provenance: dict[str, Any],
) -> AuditView:
    calibration = final.get("calibration_record") or {}
    raw_verdict = final.get("raw_audit_verdict") or {}
    if not isinstance(raw_verdict, dict):
        raw_verdict = {}
    raw_quality = _float(
        final.get("raw_quality_score")
        if final.get("raw_quality_score") is not None
        else raw_verdict.get("quality_score")
    )
    raw_findings = raw_verdict.get("findings_count")
    final_findings = _findings_from_report(final)
    cost = identifiers.get("cost_usd")
    if cost is None:
        cost = calibration.get("cost_usd")
    prompt_tokens = _int(identifiers.get("prompt_tokens"))
    completion_tokens = _int(identifiers.get("completion_tokens"))
    cached_tokens = _int(identifiers.get("cached_tokens"))
    model = str(identifiers.get("model") or "")
    provider = str(identifiers.get("used_provider") or identifiers.get("provider") or "")
    return AuditView(
        ordinal=ordinal,
        role=role,
        label=label,
        short_label="Primary" if role == "primary" else (label.replace(" audit", "")),
        entry_id=entry_id,
        audit_id=audit_id,
        found=True,
        source=source,
        error="",
        cost_usd=_float(cost) or 0.0,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        cached_tokens=cached_tokens,
        model=model,
        provider=provider,
        audit_execution_status=_upper(final.get("audit_execution_status")) or "INCOMPLETE",
        document_quality_status=_upper(final.get("document_quality_status")) or "INCOMPLETE",
        candidate_acceptance_status=_upper(final.get("candidate_acceptance_status"))
        or "NOT_EVALUATED",
        human_approval_status=_upper(final.get("human_approval_status")) or "NOT_REQUESTED",
        publication_eligibility=_upper(final.get("publication_eligibility")) or "NOT_ELIGIBLE",
        audit_status=_upper(final.get("audit_status")) or _upper(final.get("passed")),
        audit_status_reason=str(final.get("audit_status_reason") or ""),
        raw_quality_score=raw_quality,
        raw_passed=bool(raw_verdict.get("passed")) if "passed" in raw_verdict else None,
        raw_finding_count=_int(raw_findings) if raw_findings is not None else None,
        raw_blocking_count=_int(raw_verdict.get("blocking_findings"))
        if raw_verdict.get("blocking_findings") is not None
        else None,
        raw_verdict=raw_verdict,
        calibrated_quality_score=_float(
            final.get("quality_score")
            if final.get("quality_score") is not None
            else calibration.get("final_quality_score")
        ),
        judge_quality_score=_float(calibration.get("judge_quality_score")),
        grounding_ratio=_float(
            final.get("grounding_ratio")
            if final.get("grounding_ratio") is not None
            else calibration.get("measured_grounding")
        ),
        measured_grounding=_float(calibration.get("measured_grounding")),
        calibration=calibration if isinstance(calibration, dict) else {},
        final_findings_count=len(final_findings),
        final_blocking_count=sum(
            1
            for finding in final_findings
            if finding.severity.strip().lower() in {"high", "critical"}
        ),
        dismissed_count=len(final.get("dismissed") or []),
        final_verdict=final,
        deterministic_checks=tuple(
            item for item in deterministic_checks if isinstance(item, dict)
        ),
        findings=final_findings,
        identifiers=identifiers,
        provenance=provenance,
    )


def _view_from_record(
    record: dict[str, Any], *, ordinal: int, role: str, label: str
) -> tuple[AuditView | None, str]:
    directory = Path(str(record.get("directory") or ""))
    entry_id = str(record.get("audit_entry_id") or "")
    final, error = _read_json(directory / "final-verdict.json")
    if final is None:
        return None, f"audit record {entry_id or ordinal} has no usable final verdict ({error})"
    deterministic: list[dict[str, Any]] = []
    try:
        parsed_deterministic = json.loads(
            (directory / "deterministic-checks.json").read_text(encoding="utf-8")
        )
        if isinstance(parsed_deterministic, dict):
            deterministic = list(parsed_deterministic.get("checks") or [])
        elif isinstance(parsed_deterministic, list):
            deterministic = [item for item in parsed_deterministic if isinstance(item, dict)]
    except (OSError, ValueError):
        deterministic = []
    if not deterministic:
        deterministic = list(
            (final.get("audit_trace") or {}).get("deterministic_checks") or []
        )
    identifiers_raw = final.get("audit_identifiers") or record.get("identifiers") or {}
    identifiers = dict(identifiers_raw) if isinstance(identifiers_raw, dict) else {}
    cost = record.get("cost") or {}
    for key, value in cost.items() if isinstance(cost, dict) else ():
        identifiers.setdefault(key, value)
    identifiers.setdefault("snapshot_hash", record.get("snapshot_digest"))
    identifiers.setdefault("revision", record.get("revision_number"))
    identifiers.setdefault("run_id", record.get("run_id"))
    identifiers.setdefault("audit_id", record.get("audit_id"))
    return (
        _view_from_payload(
            ordinal=ordinal,
            role=role,
            label=label,
            entry_id=entry_id,
            audit_id=str(record.get("audit_id") or identifiers.get("audit_id") or ""),
            final=final,
            deterministic_checks=deterministic,
            source="audit_trail",
            identifiers=identifiers,
            provenance=record.get("provenance") or {},
        ),
        "",
    )


def _view_from_revision_report(case: WorkspaceCase) -> AuditView | None:
    report = case.revision.audit_report
    if not isinstance(report, dict):
        return None
    identifiers = dict(report.get("audit_identifiers") or {})
    identifiers.setdefault("snapshot_hash", case.snapshot_digest)
    identifiers.setdefault("revision", case.revision_number)
    identifiers.setdefault("run_id", case.run_id)
    identifiers.setdefault("audit_id", case.revision.audit_id)
    deterministic = list(
        (report.get("audit_trace") or {}).get("deterministic_checks") or []
    )
    return _view_from_payload(
        ordinal=PRIMARY_ORDINAL,
        role="primary",
        label="Primary audit",
        entry_id="",
        audit_id=case.revision.audit_id,
        final=report,
        deterministic_checks=deterministic,
        source="revision_audit_report",
        identifiers=identifiers,
        provenance={},
    )


def _placeholder(ordinal: int, role: str, label: str, error: str) -> AuditView:
    return AuditView(
        ordinal=ordinal,
        role=role,
        label=label,
        short_label="Primary" if role == "primary" else label.replace(" audit", ""),
        entry_id="",
        audit_id="",
        found=False,
        source="missing",
        error=error,
        cost_usd=0.0,
        prompt_tokens=0,
        completion_tokens=0,
        cached_tokens=0,
        model="",
        provider="",
        audit_execution_status="MISSING",
        document_quality_status="MISSING",
        candidate_acceptance_status="MISSING",
        human_approval_status="MISSING",
        publication_eligibility="MISSING",
        audit_status="MISSING",
        audit_status_reason="",
        raw_quality_score=None,
        raw_passed=None,
        raw_finding_count=None,
        raw_blocking_count=None,
        raw_verdict={},
        calibrated_quality_score=None,
        judge_quality_score=None,
        grounding_ratio=None,
        measured_grounding=None,
        calibration={},
        final_findings_count=0,
        final_blocking_count=0,
        dismissed_count=0,
        final_verdict={},
        deterministic_checks=(),
        findings=(),
        identifiers={},
        provenance={},
    )


def _primary_signature(view: AuditView | None) -> tuple[Any, ...]:
    if view is None or not view.found:
        return ()
    return (
        view.audit_id,
        view.audit_execution_status,
        view.document_quality_status,
        view.candidate_acceptance_status,
        view.raw_quality_score,
        view.calibrated_quality_score,
        view.final_findings_count,
    )


@dataclass(frozen=True)
class AuditBundle:
    audits: tuple[AuditView, ...]
    trail_ok: bool
    trail_present: bool
    trail_records: int
    trail_files: int
    trail_errors: tuple[str, ...]
    trail_error: str
    primary_source: str
    primary_mismatch: str
    audit_group_id: str = ""
    binding_ok: bool = False
    binding_detail: str = ""
    binding_primary_entry_id: str = ""
    binding_diagnostic_entry_ids: tuple[str, ...] = ()
    #: Exact freeze entries belonging to the current bound audit group (Revision 9 attempts share
    #: an audit id and audit-group id, so the entry ids are the only unambiguous selection key).
    binding_primary_freeze_entry_id: str = ""
    binding_diagnostic_freeze_entry_ids: tuple[str, ...] = ()
    attempt_authorization_id: str = ""

    @property
    def primary(self) -> AuditView:
        return next(
            (view for view in self.audits if view.role == "primary"),
            self.audits[0],
        )

    @property
    def diagnostics(self) -> tuple[AuditView, ...]:
        return tuple(view for view in self.audits if view.role == "diagnostic")

    @property
    def found_audits(self) -> tuple[AuditView, ...]:
        return tuple(view for view in self.audits if view.found)

    @property
    def present_count(self) -> int:
        return len(self.found_audits)

    @property
    def diagnostic_findings(self) -> int:
        return sum(view.final_findings_count for view in self.diagnostics if view.found)

    @property
    def diagnostic_blocking(self) -> int:
        return sum(view.final_blocking_count for view in self.diagnostics if view.found)

    @property
    def missing_diagnostics(self) -> bool:
        return any(not view.found for view in self.diagnostics)

    @property
    def total_cost(self) -> float:
        return sum(view.cost_usd for view in self.audits if view.found)

    @property
    def all_execution_pass(self) -> bool:
        available = self.found_audits
        return bool(available) and all(
            view.audit_execution_status == "PASS" for view in available
        )

    @property
    def all_document_quality_pass(self) -> bool:
        available = self.found_audits
        return bool(available) and all(
            view.document_quality_status == "PASS" for view in available
        )


def load_audit_bundle(config: WorkspaceConfig, case: WorkspaceCase) -> AuditBundle:
    """Load primary + diagnostic audit results for exactly this revision and digest."""
    root = config.audit_trail
    records, error = _audit_record_candidates(root)
    matching = [record for record in records if _matches_revision(record, case)]
    by_ordinal: dict[int, dict[str, Any]] = {}
    extras: list[tuple[int, dict[str, Any]]] = []
    for record in matching:
        ordinal = _ordinal(record) or 0
        role = _role(record)
        if ordinal in {1, 2, 3} and ordinal not in by_ordinal:
            by_ordinal[ordinal] = record
        elif role == "primary" and "primary" not in {
            _role(item) for item in by_ordinal.values()
        }:
            by_ordinal[PRIMARY_ORDINAL] = record
        elif ordinal > EXPECTED_AUDITS:
            extras.append((ordinal, record))
        elif ordinal and ordinal not in by_ordinal:
            by_ordinal[ordinal] = record

    # The server's explicit audit-group binding is authoritative for which entry is primary.
    binding = getattr(case, "audit_binding", None)
    binding_primary = str(getattr(binding, "primary_entry_id", "") or "")
    binding_diagnostics = tuple(
        str(item) for item in (getattr(binding, "diagnostic_entry_ids", ()) or ())
    )
    record_by_entry = {
        str(record.get("audit_entry_id") or ""): record for record in matching
    }
    explicit_diagnostic_records: list[dict[str, Any] | None] = []
    if binding_primary and binding_primary in record_by_entry:
        primary_record: dict[str, Any] | None = record_by_entry[binding_primary]
        explicit_diagnostic_records = [
            record_by_entry.get(entry_id) for entry_id in binding_diagnostics
        ]
    else:
        # Legacy revisions have no explicit binding: use the earliest primary-role entry, never
        # the most recently written diagnostic entry.
        primary_candidates = [
            record
            for record in matching
            if _role(record) == "primary" or _ordinal(record) == PRIMARY_ORDINAL
        ]
        primary_record = min(
            primary_candidates,
            key=lambda record: (
                0 if _role(record) == "primary" else 1,
                _ordinal(record) or 0,
                _int(record.get("sequence")),
            ),
            default=None,
        )
    audits: list[AuditView] = []
    primary_view: AuditView | None = None
    primary_error = ""
    if primary_record is not None:
        primary_view, primary_error = _view_from_record(
            primary_record, ordinal=PRIMARY_ORDINAL, role="primary", label="Primary audit"
        )
        primary_source = "audit_trail"
    else:
        primary_source = "revision_audit_report" if case.revision.audit_report else "missing"
    if primary_view is None:
        fallback = _view_from_revision_report(case)
        if fallback is not None:
            primary_view = fallback
        else:
            primary_view = _placeholder(
                1,
                "primary",
                "Primary audit",
                primary_error
                or "the primary audit is not available from the audit trail or the revision row",
            )

    primary_mismatch = ""
    report_view = _view_from_revision_report(case)
    if (
        primary_view.source == "audit_trail"
        and report_view is not None
        and _primary_signature(primary_view) != _primary_signature(report_view)
    ):
        primary_mismatch = (
            "The primary audit artifact and the revision's saved audit report differ "
            f"(artifact audit entry {primary_view.entry_id or 'n/a'}, saved primary "
            f"statuses {report_view.audit_execution_status}/{report_view.document_quality_status}, "
            f"artifact statuses {primary_view.audit_execution_status}/"
            f"{primary_view.document_quality_status})."
        )
    audits.append(primary_view)

    if explicit_diagnostic_records:
        diagnostic_slots: list[tuple[int, str, dict[str, Any] | None, str]] = []
        for index, record in enumerate(explicit_diagnostic_records, start=1):
            entry_id = (
                binding_diagnostics[index - 1]
                if index - 1 < len(binding_diagnostics)
                else ""
            )
            ordinal = _ordinal(record) if record is not None else index + 1
            diagnostic_slots.append(
                (
                    ordinal or index + 1,
                    f"Diagnostic audit {index}",
                    record,
                    entry_id,
                )
            )
        for ordinal, label, record, entry_id in diagnostic_slots:
            if record is None:
                audits.append(
                    _placeholder(
                        ordinal,
                        "diagnostic",
                        label,
                        f"the explicit diagnostic audit entry {entry_id or '(unnamed)'} "
                        "is not present in the audit trail",
                    )
                )
                continue
            view, view_error = _view_from_record(
                record, ordinal=ordinal, role="diagnostic", label=label
            )
            audits.append(
                view
                or _placeholder(
                    ordinal,
                    "diagnostic",
                    label,
                    view_error or f"diagnostic audit {ordinal - 1} could not be read",
                )
            )
    else:
        for ordinal, label in ((2, "Diagnostic audit 1"), (3, "Diagnostic audit 2")):
            record = by_ordinal.get(ordinal)
            if record is None or record is primary_record:
                audits.append(
                    _placeholder(
                        ordinal,
                        "diagnostic",
                        label,
                        f"no diagnostic audit {ordinal - 1} record matches this run, revision and "
                        "snapshot digest in the audit trail",
                    )
                )
                continue
            view, view_error = _view_from_record(
                record, ordinal=ordinal, role="diagnostic", label=label
            )
            audits.append(
                view
                or _placeholder(
                    ordinal,
                    "diagnostic",
                    label,
                    view_error or f"diagnostic audit {ordinal - 1} could not be read",
                )
            )
        for ordinal, record in sorted(extras):
            view, view_error = _view_from_record(
                record,
                ordinal=ordinal,
                role="diagnostic",
                label=f"Diagnostic audit {ordinal - 1}",
            )
            if view is not None:
                audits.append(view)
            else:
                audits.append(
                    _placeholder(
                        ordinal,
                        "diagnostic",
                        f"Diagnostic audit {ordinal - 1}",
                        view_error or "additional diagnostic audit could not be read",
                    )
                )

    if root.exists():
        verification = verify_audit_store(root)
        trail_ok = bool(verification.get("ok"))
        trail_present = True
        trail_records = _int(verification.get("records"))
        trail_files = _int(verification.get("checked_files"))
        trail_errors = tuple(str(item) for item in verification.get("errors") or [])
        trail_error = ""
    else:
        trail_ok = False
        trail_present = False
        trail_records = 0
        trail_files = 0
        trail_errors = ()
        trail_error = error or f"audit trail not found at {root}"
    group = (case.revision.audit_report or {}).get("audit_group")
    group_items = []
    if isinstance(group, dict):
        group_items = [item for item in (group.get("audits") or []) if isinstance(item, dict)]
    primary_freeze = ""
    diagnostic_freeze: list[str] = []
    if binding_primary and group_items:
        for item in group_items:
            entry = str(item.get("audit_entry_id") or "")
            freeze = str(item.get("freeze_entry_id") or "")
            role = str(item.get("role") or item.get("audit_role") or "").lower()
            if entry == binding_primary or (not primary_freeze and role == "primary"):
                if entry == binding_primary:
                    primary_freeze = freeze
            elif entry in binding_diagnostics or (role == "diagnostic" and not binding_diagnostics):
                diagnostic_freeze.append(freeze)
    return AuditBundle(
        audits=tuple(audits),
        trail_ok=trail_ok,
        trail_present=trail_present,
        trail_records=trail_records,
        trail_files=trail_files,
        trail_errors=trail_errors,
        trail_error=trail_error,
        primary_source=primary_source,
        primary_mismatch=primary_mismatch,
        audit_group_id=str(getattr(binding, "audit_group_id", "") or ""),
        binding_ok=bool(getattr(binding, "binding_ok", False)),
        binding_detail=str(getattr(binding, "detail", "") or ""),
        binding_primary_entry_id=binding_primary,
        binding_diagnostic_entry_ids=binding_diagnostics,
        binding_primary_freeze_entry_id=primary_freeze,
        binding_diagnostic_freeze_entry_ids=tuple(diagnostic_freeze),
        attempt_authorization_id=str(
            (case.revision.audit_report or {}).get("attempt_authorization_id") or ""
        ),
    )


# ---------------------------------------------------------------------------------------
# Consolidated findings
# ---------------------------------------------------------------------------------------
@dataclass(frozen=True)
class ConsolidatedMember:
    audit_ordinal: int
    audit_label: str
    audit_role: str
    finding: AuditFinding


@dataclass(frozen=True)
class ConsolidatedFinding:
    finding_id: str
    title: str
    classification: str
    severity: str
    sources: tuple[str, ...]
    occurrences: tuple[str, ...]
    per_audit: tuple[tuple[int, int], ...]
    members: tuple[ConsolidatedMember, ...]
    categories: tuple[str, ...]
    acceptance_classes: tuple[str, ...]
    issue_key: str

    @property
    def coverage(self) -> int:
        return len({ordinal for ordinal, count in self.per_audit if count > 0})

    @property
    def sources_label(self) -> str:
        return ", ".join(self.sources)

    @property
    def occurrence_label(self) -> str:
        return " · ".join(self.occurrences)

    @property
    def classification_label(self) -> str:
        return self.classification

    @property
    def severity_label(self) -> str:
        return self.severity


def _normal_tokens(text: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9]+", text.lower())
        if token not in _STOP_WORDS
    }


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def _severity_rank(value: str) -> int:
    return _SEVERITY_ORDER.get(str(value).strip().lower(), -1)


def consolidate_findings(bundle: AuditBundle) -> tuple[ConsolidatedFinding, ...]:
    """Group the same finding across audits for the owner-facing consolidated table.

    Explicit identifiers are authoritative.  Without one, normalised descriptions are merged at
    Jaccard >= 0.20.  That threshold keeps paraphrased repeats together (including the Revision 7
    repeated-rejection finding reported by the primary and diagnostic 3) while leaving the
    distinct issues in the Phase 5.16 and 5.17 sets separate; unmatched wording is retained as
    its own row.
    """
    clusters: list[dict[str, Any]] = []
    for audit in bundle.audits:
        if not audit.found:
            continue
        for finding in audit.findings:
            tokens = _normal_tokens(finding.description)
            target: dict[str, Any] | None = None
            if finding.issue_key:
                target = next(
                    (
                        cluster
                        for cluster in clusters
                        if cluster["issue_key"] == finding.issue_key
                        and audit.ordinal not in cluster["ordinals"]
                    ),
                    None,
                )
            if target is None and not finding.issue_key:
                best_score = 0.0
                for cluster in clusters:
                    if audit.ordinal in cluster["ordinals"]:
                        continue
                    if cluster["issue_key"]:
                        continue
                    score = _jaccard(tokens, cluster["tokens"])
                    if score > best_score:
                        best_score = score
                        target = cluster
                if best_score < 0.20:
                    target = None
            if target is None:
                clusters.append(
                    {
                        "issue_key": finding.issue_key,
                        "tokens": tokens,
                        "members": [],
                        "ordinals": set(),
                    }
                )
                target = clusters[-1]
            target["members"].append((audit, finding))
            target["ordinals"].add(audit.ordinal)
    results: list[ConsolidatedFinding] = []
    for index, cluster in enumerate(clusters, start=1):
        members: list[ConsolidatedMember] = []
        per_audit: dict[int, int] = {}
        for audit, finding in cluster["members"]:
            members.append(
                ConsolidatedMember(
                    audit_ordinal=audit.ordinal,
                    audit_label=audit.short_label,
                    audit_role=audit.role,
                    finding=finding,
                )
            )
            per_audit[audit.ordinal] = per_audit.get(audit.ordinal, 0) + 1
        coverage = len(per_audit)
        if coverage == 3:
            classification = "Common to all 3 audits"
        elif coverage == 2:
            classification = "Shared by 2 audits"
        else:
            classification = "Found by 1 audit"
        severity = max(
            (member.finding.severity for member in members),
            key=_severity_rank,
        )
        source_order = {1: "Primary", 2: "Diagnostic 1", 3: "Diagnostic 2"}
        sources = tuple(
            source_order.get(ordinal, f"Audit {ordinal}")
            for ordinal in sorted(per_audit)
        )
        occurrences = tuple(
            f"{source_order.get(ordinal, f'Audit {ordinal}')} ×{count}"
            for ordinal, count in sorted(per_audit.items())
        )
        categories = tuple(
            dict.fromkeys(member.finding.category for member in members)
        )
        acceptance = tuple(
            dict.fromkeys(
                member.finding.classification or "not recorded" for member in members
            )
        )
        first = members[0].finding
        results.append(
            ConsolidatedFinding(
                finding_id=f"CF-{index:02d}",
                title=_clean_text(first.description),
                classification=classification,
                severity=severity,
                sources=sources,
                occurrences=occurrences,
                per_audit=tuple(sorted(per_audit.items())),
                members=tuple(members),
                categories=categories,
                acceptance_classes=acceptance,
                issue_key=str(cluster["issue_key"] or ""),
            )
        )
    return tuple(results)


# ---------------------------------------------------------------------------------------
# Mandatory checks
# ---------------------------------------------------------------------------------------
@dataclass(frozen=True)
class MandatoryCheck:
    key: str
    label: str
    status: str
    detail: str
    details: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return self.status == "PASS"


@dataclass(frozen=True)
class DocumentConsistency:
    ok: bool
    status: str
    detail: str
    checks: tuple[str, ...]
    pdf_sha256: str
    word_sha256: str
    pdf_bytes: int
    word_bytes: int
    pdf_pages: int
    word_paragraphs: int
    errors: tuple[str, ...]


def _normalise_for_compare(text: str) -> str:
    return " ".join(text.replace("\u00a0", " ").split()).lower()


def _contract_anchor_texts(sow: SOWDocument) -> list[tuple[str, str]]:
    anchors: list[tuple[str, str]] = [
        ("document title", sow.title),
        ("client name", sow.client_name),
        ("supplier name", sow.vendor_name),
        ("governing law", sow.governing_law),
        ("executive summary", sow.executive_summary[:180]),
        ("acceptance process", sow.acceptance_process[:180]),
        ("change control", sow.change_control[:180]),
        ("data protection", sow.data_protection[:180]),
        ("intellectual property", sow.intellectual_property[:180]),
        ("termination", sow.termination[:180]),
    ]
    for clause in sow.clauses:
        anchors.append((f"clause {clause.number} heading", clause.heading))
        anchors.append((f"clause {clause.number} body", clause.body[:180]))
    for payment in sow.payment_schedule:
        anchors.append((f"payment {payment.name}", payment.name))
        anchors.append((f"payment trigger {payment.name}", payment.trigger[:120]))
    for schedule in sow.schedules:
        identifier = schedule_identifier(schedule)
        anchors.append((f"schedule {identifier}", identifier))
        if schedule.get("title"):
            anchors.append((f"schedule {identifier} title", str(schedule["title"])))
    anchors.extend(
        [
            ("compliance notes", sow.compliance_notes[0] if sow.compliance_notes else ""),
            (
                "assumptions",
                sow.assumptions_and_dependencies[0]
                if sow.assumptions_and_dependencies
                else "",
            ),
        ]
    )
    return [(name, text) for name, text in anchors if _clean_text(text)]


def build_document_consistency(
    document: dict[str, Any],
    *,
    revision_label: str,
    status_note: str,
) -> DocumentConsistency:
    """Render the current contract to PDF and Word and compare the two content surfaces.

    This is a read-only presentation/consistency check, not a replacement for the server approval
    gate.  It is computed from the same saved document the owner is viewing so the two downloads
    cannot silently diverge from the Workspace content.
    """
    from docx import Document
    from pypdf import PdfReader

    # Local import: export.py imports this module for consolidated findings and audit views.
    from .export import contract_docx_bytes

    try:
        sow = SOWDocument.model_validate(document)
    except Exception as exc:
        return DocumentConsistency(
            ok=False,
            status="FAIL",
            detail=f"document could not be parsed ({type(exc).__name__})",
            checks=(),
            pdf_sha256="",
            word_sha256="",
            pdf_bytes=0,
            word_bytes=0,
            pdf_pages=0,
            word_paragraphs=0,
            errors=(str(exc),),
        )
    errors: list[str] = []
    pdf_bytes = b""
    word_bytes = b""
    try:
        with tempfile.TemporaryDirectory(prefix="workspace-5.17-pdf-") as temporary:
            pdf_path = Path(temporary) / "contract.pdf"
            render_sow_pdf(sow, pdf_path, status_note=status_note)
            pdf_bytes = pdf_path.read_bytes()
        reader = PdfReader(io.BytesIO(pdf_bytes))
        pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
        pdf_pages = len(reader.pages)
    except Exception as exc:
        errors.append(f"PDF render/extract failed ({type(exc).__name__}: {exc})")
        pdf_text = ""
        pdf_pages = 0
    try:
        word_bytes = contract_docx_bytes(
            document, revision_label=revision_label, status_note=status_note
        )
        word_document = Document(io.BytesIO(word_bytes))
        word_text_parts = [paragraph.text for paragraph in word_document.paragraphs]
        for table in word_document.tables:
            for row in table.rows:
                word_text_parts.extend(cell.text for cell in row.cells)
        word_text = "\n".join(word_text_parts)
        word_paragraphs = len(word_document.paragraphs)
    except Exception as exc:
        errors.append(f"Word render/extract failed ({type(exc).__name__}: {exc})")
        word_text = ""
        word_paragraphs = 0

    normal_pdf = _normalise_for_compare(pdf_text)
    normal_word = _normalise_for_compare(word_text)
    checks: list[str] = []
    failed: list[str] = []

    def compare(name: str, text: str) -> None:
        needle = _normalise_for_compare(_clean_text(text))
        if not needle:
            return
        sample = needle[:180]
        in_pdf = sample in normal_pdf
        in_word = sample in normal_word
        checks.append(
            f"{name}: PDF {'yes' if in_pdf else 'NO'}, Word {'yes' if in_word else 'NO'}"
        )
        if not in_pdf or not in_word:
            failed.append(name)

    compare("Workspace revision label", revision_label)
    compare("document status note", status_note)
    for name, text in _contract_anchor_texts(sow):
        compare(name, text)
    if not pdf_bytes:
        failed.append("PDF bytes")
    if not word_bytes:
        failed.append("Word bytes")
    ok = not failed and not errors
    if ok:
        detail = (
            f"{len(checks)} PDF/Word content anchors matched "
            f"({pdf_pages} PDF page(s), {word_paragraphs} Word paragraph(s))."
        )
    else:
        detail = (
            "PDF/Word consistency could not be fully verified: "
            + "; ".join(failed[:6] or errors[:6])
            + ("…" if len(failed or errors) > 6 else "")
        )
    return DocumentConsistency(
        ok=ok,
        status="PASS" if ok else "FAIL",
        detail=detail,
        checks=tuple(checks),
        pdf_sha256=hashlib.sha256(pdf_bytes).hexdigest() if pdf_bytes else "",
        word_sha256=hashlib.sha256(word_bytes).hexdigest() if word_bytes else "",
        pdf_bytes=len(pdf_bytes),
        word_bytes=len(word_bytes),
        pdf_pages=pdf_pages,
        word_paragraphs=word_paragraphs,
        errors=tuple(errors),
    )


def _audit_check_details(views: tuple[AuditView, ...]) -> tuple[str, ...]:
    details: list[str] = []
    for view in views:
        if not view.found:
            details.append(f"{view.label}: missing — {view.error}")
            continue
        detail = (
            f"{view.label}: {view.deterministic_label} "
            f"({len(view.deterministic_checks)} check group(s), "
            f"{view.final_findings_count} active finding(s))"
        )
        if not view.deterministic_ok:
            bad = [
                str(item.get("name") or "unnamed")
                for item in view.deterministic_checks
                if str(item.get("status") or "").lower() != "completed"
                or str(item.get("error") or "")
                or _int(item.get("added"))
                or item.get("findings")
            ]
            if bad:
                detail += "; failed: " + ", ".join(bad)
        details.append(detail)
    return tuple(details)


def _aggregate_status(
    checks: list[tuple[AuditView, bool | None]], *, missing_diagnostics_blocks: bool
) -> str:
    known = [value for _, value in checks if value is not None]
    if not known:
        return "UNVERIFIED"
    if not all(known):
        return "FAIL"
    if missing_diagnostics_blocks and any(
        not view.found and view.role == "diagnostic" for view, _ in checks
    ):
        return "UNVERIFIED"
    return "PASS"


def build_checks_dashboard(
    case: WorkspaceCase,
    bundle: AuditBundle,
    *,
    document_consistency: DocumentConsistency | None,
) -> tuple[MandatoryCheck, ...]:
    """Owner-facing mandatory-check dashboard.  Gate eligibility always comes from the server."""
    required = bundle.audits[:EXPECTED_AUDITS]
    available = tuple(view for view in required if view.found)
    missing_diagnostics = bundle.missing_diagnostics
    missing_rule = not case.synthetic and missing_diagnostics
    checks: list[MandatoryCheck] = []

    # 1. Deterministic checks.
    if not bundle.primary.found:
        deterministic_status = "UNVERIFIED"
        deterministic_detail = "the primary audit result is not available"
    elif not available:
        deterministic_status = "UNVERIFIED"
        deterministic_detail = "no audit result is available"
    elif case.synthetic and all(
        not view.deterministic_checks for view in available
    ):
        deterministic_status = "NOT APPLICABLE"
        deterministic_detail = (
            "SYNTHETIC TEST STATE — this fixture has no deterministic check artifact; "
            "it is not evidence of a real audit."
        )
    else:
        deterministic_status = _aggregate_status(
            [
                (view, view.deterministic_ok if view.found else None)
                for view in required
            ],
            missing_diagnostics_blocks=missing_rule,
        )
        deterministic_detail = (
            f"{len(available)} of {EXPECTED_AUDITS} audit records present; "
            + "; ".join(
                f"{view.short_label} {'PASS' if view.deterministic_ok else 'FAIL'}"
                f" ({len(view.deterministic_checks)} groups)"
                for view in available
            )
        )
    checks.append(
        MandatoryCheck(
            key="deterministic",
            label="Deterministic checks",
            status=deterministic_status,
            detail=deterministic_detail,
            details=_audit_check_details(required),
        )
    )

    # 2. Semantic evidence.
    semantic_values = [
        (view, view.semantic_ok if view.found else None) for view in required
    ]
    semantic_status = _aggregate_status(
        semantic_values, missing_diagnostics_blocks=missing_rule
    )
    semantic_bits = []
    for view in required:
        if not view.found:
            continue
        claims, verified = view.semantic_claims
        check = view.semantic_ok
        value = "PASS" if check else "FAIL" if check is False else "UNVERIFIED"
        semantic_bits.append(
            f"{view.short_label} {value}"
            + (f" ({verified}/{claims} claims)" if claims else "")
        )
    if case.synthetic and available and all(
        view.semantic_ok is None for view in available
    ):
        semantic_status = "NOT APPLICABLE"
        semantic_bits = [
            "SYNTHETIC TEST STATE — no semantic-evidence artifact in this fixture"
        ]
    checks.append(
        MandatoryCheck(
            key="semantic_evidence",
            label="Semantic evidence",
            status=semantic_status,
            detail="; ".join(semantic_bits) or "no semantic-evidence result is available",
            details=tuple(
                f"{view.label}: semantic_ok={view.semantic_ok}"
                for view in required
                if view.found
            ),
        )
    )

    # 3. Audit-trail integrity.
    if case.synthetic and bundle.trail_records == 0:
        checks.append(
            MandatoryCheck(
                key="audit_trail",
                label="Audit-trail integrity",
                status="NOT APPLICABLE",
                detail="SYNTHETIC TEST STATE — synthetic fixtures do not have an audit trail.",
            )
        )
    elif bundle.trail_ok and bundle.trail_records > 0:
        source = (
            f"primary entry {bundle.primary.entry_id}"
            if bundle.primary.entry_id
            else "primary from the saved revision audit report (no matched audit-trail entry)"
        )
        checks.append(
            MandatoryCheck(
                key="audit_trail",
                label="Audit-trail integrity",
                status="PASS",
                detail=(
                    f"{bundle.trail_files} artifact hash(es) in {bundle.trail_records} record(s) "
                    f"verified; {source}"
                    + (
                        f"; audit group {bundle.audit_group_id} explicitly bound."
                        if bundle.audit_group_id and bundle.binding_ok
                        else "."
                    )
                ),
                details=bundle.trail_errors,
            )
        )
    else:
        detail = bundle.trail_error or (
            "the primary audit is not matched by an audit-trail record"
            if bundle.primary.source != "audit_trail"
            else "audit-trail hashes did not verify"
        )
        checks.append(
            MandatoryCheck(
                key="audit_trail",
                label="Audit-trail integrity",
                status="FAIL" if bundle.trail_errors else "UNVERIFIED",
                detail=detail,
                details=bundle.trail_errors,
            )
        )

    # 4. Commercial integrity.
    commercial_status = _aggregate_status(
        [(view, view.commercial_ok if view.found else None) for view in required],
        missing_diagnostics_blocks=missing_rule,
    )
    commercial_details = tuple(
        f"{view.label}: commercial_ok={view.commercial_ok}"
        for view in required
        if view.found
    )
    commercial_detail = (
        "Candidate Acceptance commercial checks: "
        + "; ".join(
            f"{view.short_label} {'PASS' if view.commercial_ok else 'FAIL' if view.commercial_ok is False else 'UNVERIFIED'}"
            for view in required
            if view.found
        )
        if available
        else "no commercial-integrity result is available"
    )
    if case.synthetic and available and all(
        view.commercial_ok is None for view in available
    ):
        commercial_status = "NOT APPLICABLE"
        commercial_detail = (
            "SYNTHETIC TEST STATE — no commercial-integrity artifact in this fixture"
        )
    checks.append(
        MandatoryCheck(
            key="commercial_integrity",
            label="Commercial integrity",
            status=commercial_status,
            detail=commercial_detail,
            details=commercial_details,
        )
    )

    # 5. PDF/Word consistency.
    if document_consistency is None:
        checks.append(
            MandatoryCheck(
                key="pdf_word",
                label="PDF / Word consistency",
                status="UNVERIFIED",
                detail="the current revision could not be rendered for comparison",
            )
        )
    else:
        checks.append(
            MandatoryCheck(
                key="pdf_word",
                label="PDF / Word consistency",
                status=document_consistency.status,
                detail=document_consistency.detail,
                details=(
                    f"PDF SHA-256: {document_consistency.pdf_sha256 or 'n/a'}",
                    f"Word SHA-256: {document_consistency.word_sha256 or 'n/a'}",
                    *document_consistency.errors,
                    *document_consistency.checks[:12],
                ),
            )
        )

    # 6. Approval gates (server-side).
    gate_details = tuple(
        f"{'PASS' if check.ok else 'FAIL'} — {check.label}: {check.detail}"
        for check in case.gate.checks
    )
    checks.append(
        MandatoryCheck(
            key="approval_gates",
            label="Approval gates (server-side)",
            status="PASS" if case.gate.allowed else "FAIL",
            detail=case.gate.reason,
            details=gate_details,
        )
    )
    return tuple(checks)


# ---------------------------------------------------------------------------------------
# Jira/Notion dry-run plan binding, clarifications
# ---------------------------------------------------------------------------------------
@dataclass(frozen=True)
class PlanBinding:
    available: bool
    bound: bool
    freeze_entry_id: str
    audit_id: str
    snapshot_digest: str
    plan_sha256: str
    plan: dict[str, Any]
    error: str
    verification: tuple[str, ...]
    attempt_authorization_id: str = ""

    @property
    def label(self) -> str:
        return str(self.plan.get("label") or "Jira/Notion dry-run plan")

    @property
    def summary(self) -> str:
        return str((self.plan.get("plan") or {}).get("summary") or "")

    @property
    def calls(self) -> tuple[dict[str, Any], ...]:
        calls = (self.plan.get("plan") or {}).get("calls") or []
        return tuple(item for item in calls if isinstance(item, dict))

    @property
    def counts(self) -> dict[str, Any]:
        counts = self.plan.get("counts")
        return dict(counts) if isinstance(counts, dict) else {}


def _freeze_ordinal(record: dict[str, Any]) -> int | None:
    identifiers = record.get("identifiers") or {}
    provenance = record.get("provenance") or {}
    for source in (identifiers, provenance, record):
        if isinstance(source, dict) and source.get("audit_ordinal") is not None:
            try:
                return int(source["audit_ordinal"])
            except (TypeError, ValueError):
                pass
    return None


def load_plan_binding(
    config: WorkspaceConfig, case: WorkspaceCase, bundle: AuditBundle
) -> PlanBinding:
    """Load the Jira/Notion dry-run plan from the primary audit's immutable freeze record."""
    records, error = _freeze_candidates(config.audit_trail)
    matching = [
        record
        for record in records
        if _matches_revision(record, case)
    ]
    if not matching:
        return PlanBinding(
            available=False,
            bound=False,
            freeze_entry_id="",
            audit_id="",
            snapshot_digest=case.snapshot_digest,
            plan_sha256="",
            plan={},
            error=error or "no audit input freeze matches this run, revision and snapshot digest",
            verification=(),
        )
    primary_id = bundle.primary.audit_id
    group_id = bundle.audit_group_id
    attempt_id = bundle.attempt_authorization_id
    exact_entry = bundle.binding_primary_freeze_entry_id

    def freeze_ids(item: dict[str, Any]) -> tuple[str, str]:
        identifiers = item.get("identifiers") or {}
        provenance = item.get("provenance") or {}
        record_group = str(
            identifiers.get("audit_group_id")
            or provenance.get("audit_group_id")
            or item.get("audit_group_id")
            or ""
        )
        record_attempt = str(
            identifiers.get("attempt_authorization_id")
            or provenance.get("attempt_authorization_id")
            or item.get("attempt_authorization_id")
            or ""
        )
        return record_group, record_attempt

    preferred = [
        record
        for record in matching
        if exact_entry and str(record.get("audit_entry_id") or "") == exact_entry
    ]
    if not preferred:
        authorised = []
        for record in matching:
            record_group, record_attempt = freeze_ids(record)
            if _freeze_ordinal(record) != PRIMARY_ORDINAL:
                continue
            if group_id and record_group and record_group != group_id:
                continue
            if attempt_id and record_attempt != attempt_id:
                continue
            authorised.append(record)
        preferred = authorised
    if not preferred:
        preferred = [
            record
            for record in matching
            if (
                _freeze_ordinal(record) == PRIMARY_ORDINAL
                or (
                    primary_id
                    and str(record.get("audit_id") or "") == primary_id
                    and _freeze_ordinal(record) in (None, PRIMARY_ORDINAL)
                )
            )
        ]
    candidates = preferred or matching
    record = min(
        candidates,
        key=lambda item: (
            _freeze_ordinal(item) or 0,
            _int(item.get("sequence")),
        ),
    )
    selected_group, selected_attempt = freeze_ids(record)
    selection_verification: list[str] = []
    selection_ok = True
    if exact_entry and str(record.get("audit_entry_id") or "") != exact_entry:
        selection_ok = False
        selection_verification.append(
            f"the explicit primary freeze entry {exact_entry} was not found; selected "
            f"{record.get('audit_entry_id') or 'no entry'}"
        )
    if group_id and selected_group and selected_group != group_id:
        selection_ok = False
        selection_verification.append(
            f"the selected freeze entry belongs to audit group {selected_group}, not {group_id}"
        )
    if attempt_id and selected_attempt and selected_attempt != attempt_id:
        selection_ok = False
        selection_verification.append(
            "the selected freeze entry belongs to a different attempt authorization"
        )
    directory = Path(str(record.get("directory") or ""))
    files = record.get("files") or {}
    filename = "jira-notion-test-plan.json"
    plan_path = directory / filename
    try:
        payload_bytes = plan_path.read_bytes()
    except OSError:
        return PlanBinding(
            available=False,
            bound=False,
            freeze_entry_id=str(record.get("audit_entry_id") or ""),
            audit_id=str(record.get("audit_id") or ""),
            snapshot_digest=str(record.get("snapshot_digest") or ""),
            plan_sha256="",
            plan={},
            error=f"the primary audit freeze has no {filename}",
            verification=(),
        )
    try:
        plan = json.loads(payload_bytes.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        return PlanBinding(
            available=False,
            bound=False,
            freeze_entry_id=str(record.get("audit_entry_id") or ""),
            audit_id=str(record.get("audit_id") or ""),
            snapshot_digest=str(record.get("snapshot_digest") or ""),
            plan_sha256=hashlib.sha256(payload_bytes).hexdigest(),
            plan={},
            error=f"the frozen plan is not valid JSON ({type(exc).__name__})",
            verification=(),
        )
    if not isinstance(plan, dict):
        plan = {}
    plan_sha = hashlib.sha256(payload_bytes).hexdigest()
    verification: list[str] = list(selection_verification)
    bound = selection_ok
    if str(record.get("snapshot_digest") or "") != case.snapshot_digest:
        bound = False
        verification.append("freeze snapshot digest does not match this revision")
    else:
        verification.append("freeze snapshot digest matches this revision")
    expected_hash = str(files.get(filename) or "")
    if not expected_hash:
        bound = False
        verification.append("freeze record carries no plan hash")
    elif expected_hash != plan_sha:
        bound = False
        verification.append("frozen plan SHA-256 does not match the freeze manifest")
    else:
        verification.append("frozen plan SHA-256 matches the freeze manifest")
    if plan.get("dry_run") is not True:
        bound = False
        verification.append("plan is not marked dry_run=true")
    else:
        verification.append("plan is marked dry_run=true")
    if _int(plan.get("external_calls_executed")) != 0:
        bound = False
        verification.append("plan records non-zero external calls")
    else:
        verification.append("plan records zero external calls")
    if plan.get("live_execution_allowed") is not False:
        bound = False
        verification.append("plan does not forbid live execution")
    else:
        verification.append("live execution is forbidden")
    return PlanBinding(
        available=True,
        bound=bound,
        freeze_entry_id=str(record.get("audit_entry_id") or ""),
        audit_id=str(record.get("audit_id") or ""),
        snapshot_digest=str(record.get("snapshot_digest") or ""),
        plan_sha256=plan_sha,
        plan=plan,
        error="",
        verification=tuple(verification),
        attempt_authorization_id=selected_attempt or attempt_id,
    )


_DECISION_RE = re.compile(r"\b(?:OD-\d+|B\d{1,2}|A\d{1,2})\b")


def clarification_decision_mapping(request: dict[str, Any]) -> tuple[str, ...]:
    """Owner decisions that answer a clarification, preferring the explicit origin row.

    An answer may cross-reference several related decisions (for example B19 and B22).  The
    recorded ``origin`` names the decision that actually answered the question, so use that when
    it carries an ID; otherwise fall back to the answer/answered-by text and finally the question.
    """
    for keys in (
        ("origin",),
        ("answer", "answered_by"),
        ("question",),
    ):
        text = " ".join(str(request.get(key) or "") for key in keys)
        ids = tuple(
            dict.fromkeys(match.upper() for match in _DECISION_RE.findall(text))
        )
        if ids:
            return ids
    return ()


# ---------------------------------------------------------------------------------------
# Public surface
# ---------------------------------------------------------------------------------------
__all__ = [
    "EXPECTED_AUDITS",
    "AuditBundle",
    "AuditFinding",
    "AuditView",
    "ConsolidatedFinding",
    "ConsolidatedMember",
    "DocumentConsistency",
    "MandatoryCheck",
    "PlanBinding",
    "build_checks_dashboard",
    "build_document_consistency",
    "clarification_decision_mapping",
    "consolidate_findings",
    "load_audit_bundle",
    "load_plan_binding",
]
