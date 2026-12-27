"""Unambiguous audit binding verification for the Workspace gate (Phase 5.17B P0.2/P0.3).

A revision's audit report is the primary record, but the three-audit protocol also stores two
independent diagnostic audit entries.  Earlier Workspace code matched only ``audit_id`` and
``snapshot_digest`` and selected ``matches[-1]``, which pointed at the last diagnostic entry
instead of the primary.  This module requires the explicit binding written with the audit:

* ``audit_group_id``;
* ``primary_audit_entry_id`` and ``diagnostic_audit_entry_ids``;
* ``snapshot_digest`` and the audit id;
* the rules version, severity-rules version and result of every audit.

It resolves those exact entry ids (never a last-match guess), verifies that each entry's
provenance identifies the same revision, snapshot, group, role and audit id, compares the
recorded result summary with the stored final verdict / calibration / template rules, and
verifies every artifact hash in the whole audit store.  A missing, ambiguous or corrupt trail
is a failed verification; the caller must fail closed.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..review.scenario_b_audit_trail import (
    AuditTrailError,
    list_audit_records,
    load_audit_record,
    verify_audit_store,
)


@dataclass(frozen=True)
class AuditResult:
    """The immutable result summary for one primary or diagnostic audit."""

    role: str
    audit_entry_id: str
    audit_id: str
    snapshot_digest: str
    rules_version: str
    severity_rules_version: str
    audit_execution_status: str
    document_quality_status: str
    candidate_acceptance_status: str
    findings_count: int
    blocking_findings_count: int
    quality_score: float | None = None
    grounding_ratio: float | None = None

    @property
    def executed(self) -> bool:
        """True when the audit ran to successful execution completion.

        Phase 5.17F P1: this is deliberately separate from the document-quality result.  An audit
        that executed successfully but found quality failures (statuses PASS/FAIL) is **completed**;
        it is simply not a positive result.  Callers must use :attr:`positive` (or :attr:`passed`)
        for approval eligibility.
        """
        return self.audit_execution_status == "PASS"

    @property
    def complete(self) -> bool:
        """Audit completion: execution finished successfully.  Quality is :attr:`positive`."""
        return self.executed

    @property
    def positive(self) -> bool:
        """True only for a completed audit with PASS quality and ACCEPTED Candidate Acceptance."""
        return (
            self.executed
            and self.document_quality_status == "PASS"
            and self.candidate_acceptance_status == "ACCEPTED"
        )

    @property
    def passed(self) -> bool:
        """Alias for :attr:`positive` (quality/acceptance result, never just completion)."""
        return self.positive

    def as_dict(self) -> dict[str, Any]:
        return {
            "role": self.role,
            "audit_entry_id": self.audit_entry_id,
            "audit_id": self.audit_id,
            "snapshot_digest": self.snapshot_digest,
            "rules_version": self.rules_version,
            "severity_rules_version": self.severity_rules_version,
            "audit_execution_status": self.audit_execution_status,
            "document_quality_status": self.document_quality_status,
            "candidate_acceptance_status": self.candidate_acceptance_status,
            "findings_count": self.findings_count,
            "blocking_findings_count": self.blocking_findings_count,
            "quality_score": self.quality_score,
            "grounding_ratio": self.grounding_ratio,
        }


@dataclass(frozen=True)
class AuditBindingVerification:
    """Result of parsing and verifying the explicit audit group and trail."""

    ok: bool
    binding_ok: bool
    trail_ok: bool
    detail: str
    errors: tuple[str, ...] = ()
    audit_group_id: str = ""
    primary: AuditResult | None = None
    diagnostics: tuple[AuditResult, ...] = ()
    trail_checked_files: int = 0
    trail_records: int = 0
    primary_entry_id: str = ""
    primary_sequence: int | None = None
    diagnostic_entry_ids: tuple[str, ...] = ()

    @property
    def diagnostics_executed(self) -> bool:
        """Both diagnostic audits executed successfully (regardless of quality result)."""
        return bool(self.diagnostics) and all(item.executed for item in self.diagnostics)

    @property
    def diagnostics_positive(self) -> bool:
        """Both diagnostic audits are completed with PASS quality and ACCEPTED acceptance."""
        return bool(self.diagnostics) and all(item.positive for item in self.diagnostics)

    @property
    def diagnostics_complete(self) -> bool:
        """Completion only (execution finished).  Positive quality is :attr:`diagnostics_positive`."""
        return self.diagnostics_executed

    @property
    def diagnostic_findings_count(self) -> int | None:
        if not self.diagnostics:
            return None
        return sum(item.findings_count for item in self.diagnostics)

    @property
    def diagnostic_blocking_count(self) -> int:
        return sum(item.blocking_findings_count for item in self.diagnostics)

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "binding_ok": self.binding_ok,
            "trail_ok": self.trail_ok,
            "detail": self.detail,
            "errors": list(self.errors),
            "audit_group_id": self.audit_group_id,
            "primary": self.primary.as_dict() if self.primary else None,
            "diagnostics": [item.as_dict() for item in self.diagnostics],
            "trail_checked_files": self.trail_checked_files,
            "trail_records": self.trail_records,
            "primary_entry_id": self.primary_entry_id,
            "primary_sequence": self.primary_sequence,
            "diagnostic_entry_ids": list(self.diagnostic_entry_ids),
        }


def _upper(value: Any) -> str:
    return str(value or "").strip().upper()


def _result_from_dict(payload: Any, *, role: str) -> tuple[AuditResult | None, list[str]]:
    errors: list[str] = []
    if not isinstance(payload, dict):
        return None, [f"{role} audit result is not an object"]
    entry_id = str(payload.get("audit_entry_id") or "").strip()
    audit_id = str(payload.get("audit_id") or "").strip()
    snapshot = str(payload.get("snapshot_digest") or "").strip()
    rules_version = str(payload.get("rules_version") or "").strip()
    severity_version = str(payload.get("severity_rules_version") or "").strip()
    results = payload.get("results")
    if not entry_id:
        errors.append(f"{role} audit has no explicit audit_entry_id")
    if not audit_id:
        errors.append(f"{role} audit has no audit_id")
    if not snapshot:
        errors.append(f"{role} audit has no snapshot_digest")
    if not rules_version:
        errors.append(f"{role} audit has no rules_version")
    if not severity_version:
        errors.append(f"{role} audit has no severity_rules_version")
    if not isinstance(results, dict):
        errors.append(f"{role} audit has no result summary")
        return None, errors
    execution = _upper(results.get("audit_execution_status"))
    quality = _upper(results.get("document_quality_status"))
    acceptance = _upper(results.get("candidate_acceptance_status"))
    if execution not in {"PASS", "FAIL", "ERROR", "INCOMPLETE"}:
        errors.append(f"{role} audit execution status is missing or unknown")
    if quality not in {"PASS", "FAIL", "ERROR", "INCOMPLETE"}:
        errors.append(f"{role} audit document-quality status is missing or unknown")
    if acceptance not in {"ACCEPTED", "REJECTED", "NOT_EVALUATED", "ERROR"}:
        errors.append(f"{role} audit Candidate Acceptance status is missing or unknown")
    try:
        findings_count = int(results.get("findings_count"))
        blocking_count = int(results.get("blocking_findings_count"))
    except (TypeError, ValueError):
        errors.append(f"{role} audit findings counts are missing or not numeric")
        findings_count = blocking_count = 0
    if findings_count < 0 or blocking_count < 0:
        errors.append(f"{role} audit findings counts cannot be negative")
    return (
        AuditResult(
            role=role,
            audit_entry_id=entry_id,
            audit_id=audit_id,
            snapshot_digest=snapshot,
            rules_version=rules_version,
            severity_rules_version=severity_version,
            audit_execution_status=execution,
            document_quality_status=quality,
            candidate_acceptance_status=acceptance,
            findings_count=findings_count,
            blocking_findings_count=blocking_count,
            quality_score=(
                float(results["quality_score"])
                if isinstance(results.get("quality_score"), (int, float))
                else None
            ),
            grounding_ratio=(
                float(results["grounding_ratio"])
                if isinstance(results.get("grounding_ratio"), (int, float))
                else None
            ),
        ),
        errors,
    )


def _load_json(path: Path) -> dict[str, Any] | None:
    try:
        import json

        value = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return value if isinstance(value, dict) else None


def _verify_entry(
    audit_root: Path,
    result: AuditResult,
    *,
    group_id: str,
    expected_audit_id: str,
    expected_snapshot: str,
    expected_revision: int,
) -> tuple[dict[str, Any] | None, list[str]]:
    errors: list[str] = []
    try:
        record = load_audit_record(audit_root, result.audit_entry_id)
    except AuditTrailError as exc:
        return None, [str(exc)]
    except Exception as exc:  # pragma: no cover - defensive
        return None, [f"{result.role} audit entry could not be loaded ({type(exc).__name__})"]
    identifiers = record.get("identifiers") or {}
    role = str(identifiers.get("audit_role") or identifiers.get("primary_or_diagnostic") or "")
    if _upper(role) not in {"PRIMARY", "DIAGNOSTIC"}:
        errors.append(f"{result.role} entry has no unambiguous audit role")
    elif _upper(role) != result.role.upper():
        errors.append(
            f"{result.role} binding points to an entry stored as {role}"
        )
    if str(record.get("audit_id") or "") != expected_audit_id:
        errors.append(f"{result.role} entry audit_id does not match the revision audit id")
    if str(record.get("snapshot_digest") or "") != expected_snapshot:
        errors.append(f"{result.role} entry snapshot digest does not match the revision")
    try:
        if int(record.get("revision_number")) != int(expected_revision):
            errors.append(f"{result.role} entry revision number does not match")
    except (TypeError, ValueError):
        errors.append(f"{result.role} entry has no usable revision number")
    if str(identifiers.get("audit_group_id") or "") != group_id:
        errors.append(f"{result.role} entry does not carry the explicit audit_group_id")
    if str(identifiers.get("snapshot_hash") or "") not in {"", expected_snapshot}:
        errors.append(f"{result.role} entry identifiers snapshot hash does not match")

    directory = Path(str(record.get("directory") or ""))
    final_verdict = _load_json(directory / "final-verdict.json")
    if final_verdict is None:
        errors.append(f"{result.role} entry has no readable final-verdict.json")
    else:
        if _upper(final_verdict.get("audit_execution_status")) != result.audit_execution_status:
            errors.append(f"{result.role} entry execution result does not match its final verdict")
        if _upper(final_verdict.get("document_quality_status")) != result.document_quality_status:
            errors.append(f"{result.role} entry document-quality result does not match its final verdict")
        if _upper(final_verdict.get("candidate_acceptance_status")) != result.candidate_acceptance_status:
            errors.append(f"{result.role} entry Candidate Acceptance result does not match")
        findings = final_verdict.get("findings")
        if isinstance(findings, list) and len(findings) != result.findings_count:
            errors.append(f"{result.role} entry findings count does not match its final verdict")
        blocking = 0
        if isinstance(findings, list):
            blocking = sum(
                1
                for item in findings
                if isinstance(item, dict)
                and str(item.get("severity") or "").strip().lower() in {"high", "critical"}
            )
            if blocking != result.blocking_findings_count:
                errors.append(
                    f"{result.role} entry blocking-findings count does not match its final verdict"
                )
    calibration = _load_json(directory / "calibration.json")
    if calibration is not None:
        recorded = str(calibration.get("severity_rules_version") or "").strip()
        if recorded and recorded != result.severity_rules_version:
            errors.append(f"{result.role} entry severity-rules version does not match calibration")
    rules = _load_json(directory / "template-rules.json")
    if rules is not None:
        recorded = str(rules.get("rules_version") or "").strip()
        if recorded and recorded != result.rules_version:
            errors.append(f"{result.role} entry rules version does not match template rules")
    return record, errors



def _finding_word(count: int) -> str:
    return f"{count} finding" if count == 1 else f"{count} findings"


def describe_audit_result(
    *,
    role: str,
    entry_id: str,
    execution_status: str,
    quality_status: str,
    acceptance_status: str,
    findings_count: int,
) -> str:
    """Human-readable execution/quality result for one audit (Phase 5.17F P1).

    Execution completion is reported separately from the quality result, so a completed audit with
    a negative quality result is never described as "incomplete".
    """
    entry = entry_id or "entry not recorded"
    label = (role or "audit").capitalize()
    execution = (execution_status or "INCOMPLETE").strip().upper()
    if execution != "PASS":
        return (
            f"{label} audit entry {entry}: Audit execution {execution} — the audit did not complete "
            "successfully."
        )
    quality = (quality_status or "INCOMPLETE").strip().upper()
    detail = f"Audit completed. Document quality {quality}."
    if quality != "PASS":
        return detail + f" {_finding_word(findings_count)}."
    acceptance = (acceptance_status or "NOT_EVALUATED").strip().upper()
    if acceptance != "ACCEPTED":
        return (
            detail
            + f" Candidate Acceptance {acceptance}."
            + f" {_finding_word(findings_count)}."
        )
    return detail + f" {_finding_word(findings_count)}."


def audit_result_detail(result: AuditResult) -> str:
    """The same result detail for an :class:`AuditResult` object."""
    return describe_audit_result(
        role=result.role,
        entry_id=result.audit_entry_id,
        execution_status=result.audit_execution_status,
        quality_status=result.document_quality_status,
        acceptance_status=result.candidate_acceptance_status,
        findings_count=result.findings_count,
    )


def diagnostic_execution_detail(binding: AuditBindingVerification) -> str:
    """Execution axis for the two diagnostic audits (never conflated with quality)."""
    if not binding.diagnostics:
        return "no diagnostic audit results are available"
    if binding.diagnostics_executed:
        entries = ", ".join(item.audit_entry_id or "entry not recorded" for item in binding.diagnostics)
        return f"both diagnostic audits executed successfully ({entries})"
    return "; ".join(
        audit_result_detail(item) for item in binding.diagnostics if not item.executed
    )


def diagnostic_quality_detail(binding: AuditBindingVerification) -> str:
    """Quality/acceptance axis with one specific reason per non-positive diagnostic audit."""
    if not binding.diagnostics:
        return "no diagnostic audit results are available"
    if binding.diagnostics_positive:
        return (
            "both independent diagnostic audits completed with PASS/PASS/ACCEPTED and "
            f"{binding.diagnostic_findings_count or 0} finding(s)"
        )
    return "; ".join(
        (
            f"Diagnostic audit {index} ({item.audit_entry_id or 'entry not recorded'}): "
            + audit_result_detail(item)
        )
        for index, item in enumerate(binding.diagnostics, start=1)
        if not item.positive
    )


def _legacy_result(root: Path, record: dict[str, Any], *, role: str) -> AuditResult:
    """Build a display result from a legacy (pre-audit-group) audit record.  Never authoritative."""
    directory = Path(str(record.get("directory") or ""))
    verdict = _load_json(directory / "final-verdict.json") or {}
    calibration = _load_json(directory / "calibration.json") or {}
    rules = _load_json(directory / "template-rules.json") or {}
    findings = verdict.get("findings")
    findings_list = findings if isinstance(findings, list) else []
    blocking = sum(
        1
        for item in findings_list
        if isinstance(item, dict)
        and str(item.get("severity") or "").strip().lower() in {"high", "critical"}
    )
    score = verdict.get("quality_score")
    grounding = verdict.get("grounding_ratio")
    return AuditResult(
        role=role,
        audit_entry_id=str(record.get("audit_entry_id") or ""),
        audit_id=str(record.get("audit_id") or ""),
        snapshot_digest=str(record.get("snapshot_digest") or ""),
        rules_version=str(rules.get("rules_version") or ""),
        severity_rules_version=str(calibration.get("severity_rules_version") or ""),
        audit_execution_status=_upper(verdict.get("audit_execution_status")),
        document_quality_status=_upper(verdict.get("document_quality_status")),
        candidate_acceptance_status=_upper(verdict.get("candidate_acceptance_status")),
        findings_count=len(findings_list),
        blocking_findings_count=blocking,
        quality_score=float(score) if isinstance(score, (int, float)) else None,
        grounding_ratio=float(grounding) if isinstance(grounding, (int, float)) else None,
    )


def _legacy_binding(
    root: Path,
    *,
    expected_audit_id: str,
    expected_snapshot_digest: str,
    expected_revision_number: int,
) -> tuple[AuditResult | None, tuple[AuditResult, ...], tuple[str, ...]]:
    """Resolve a pre-5.17 audit by stored role/ordinal, for display only (P1-04 legacy snapshot).

    Freeze-audit snapshots are excluded by requiring ``final_verdict_sha256``; they are not audit
    results.  A unique primary-role entry is returned; ambiguous legacy data returns no primary.
    The caller keeps the approval gate fail-closed because no explicit audit group exists.
    """
    if not root.exists():
        return None, (), ()
    try:
        records = list_audit_records(root)
    except Exception:
        return None, (), ()
    matches: list[dict[str, Any]] = []
    for record in records:
        if record.get("record_type", "audit") == "input_freeze":
            continue
        if not str(record.get("final_verdict_sha256") or "").strip():
            continue
        try:
            number = int(record.get("revision_number"))
        except (TypeError, ValueError):
            continue
        if (
            record.get("audit_id") == expected_audit_id
            and record.get("snapshot_digest") == expected_snapshot_digest
            and number == int(expected_revision_number)
        ):
            matches.append(record)

    def role_of(record: dict[str, Any]) -> str:
        identifiers = record.get("identifiers") or {}
        return str(
            identifiers.get("audit_role")
            or identifiers.get("primary_or_diagnostic")
            or ""
        ).strip().lower()

    primaries = [record for record in matches if role_of(record) == "primary"]
    diagnostics = [record for record in matches if role_of(record) == "diagnostic"]
    notes: list[str] = []
    if len(primaries) > 1:
        notes.append("several legacy primary-role audit entries match; the primary is ambiguous")
        primary_record = None
    elif primaries:
        primary_record = sorted(
            primaries, key=lambda record: int(record.get("sequence") or 0)
        )[0]
    else:
        primary_record = None
    if primary_record is None:
        return None, (), tuple(notes)
    primary = _legacy_result(root, primary_record, role="primary")
    diagnostic_results = tuple(
        _legacy_result(root, record, role="diagnostic")
        for record in sorted(diagnostics, key=lambda record: int(record.get("sequence") or 0))
    )
    return primary, diagnostic_results, tuple(notes)

def verify_audit_binding(
    audit_report: dict[str, Any] | None,
    *,
    audit_root: str | Path,
    expected_audit_id: str,
    expected_snapshot_digest: str,
    expected_revision_number: int,
) -> AuditBindingVerification:
    """Verify the explicit audit group and the whole audit trail; fail closed."""
    root = Path(audit_root)
    errors: list[str] = []
    binding_ok = False
    trail_ok = False
    checked_files = 0
    records_count = 0
    group_id = ""
    primary: AuditResult | None = None
    diagnostics: tuple[AuditResult, ...] = ()
    primary_entry_id = ""
    primary_sequence: int | None = None
    diagnostic_entry_ids: tuple[str, ...] = ()
    if not isinstance(audit_report, dict):
        return AuditBindingVerification(
            ok=False,
            binding_ok=False,
            trail_ok=False,
            detail="no audit report exists for this revision",
            errors=("audit report is missing",),
        )
    group = audit_report.get("audit_group")
    if not isinstance(group, dict):
        # Backward-compatible display resolution for the frozen a4edd08 / Revision 6 snapshot:
        # no explicit audit group exists there, but the audit trail itself can still identify the
        # primary (0010) and the two diagnostics (0012, 0014) by stored role.  Approval stays
        # blocked because binding_ok remains False.
        legacy_primary, legacy_diagnostics, legacy_notes = _legacy_binding(
            root,
            expected_audit_id=expected_audit_id,
            expected_snapshot_digest=expected_snapshot_digest,
            expected_revision_number=expected_revision_number,
        )
        legacy_trail_ok = False
        legacy_files = 0
        legacy_records = 0
        legacy_errors: list[str] = ["explicit audit binding is missing"]
        if root.exists():
            try:
                legacy_verification = verify_audit_store(root)
                legacy_trail_ok = bool(legacy_verification.get("ok"))
                legacy_files = int(legacy_verification.get("checked_files") or 0)
                legacy_records = int(legacy_verification.get("records") or 0)
                if not legacy_trail_ok:
                    legacy_errors.extend(
                        str(item) for item in (legacy_verification.get("errors") or [])[:3]
                    )
            except Exception as exc:  # pragma: no cover - defensive
                legacy_errors.append(f"audit trail could not be verified ({type(exc).__name__})")
        legacy_errors.extend(legacy_notes)
        legacy_detail = "the audit report has no explicit audit_group binding; approval is blocked"
        if legacy_primary is not None:
            legacy_detail += (
                f" (legacy primary entry {legacy_primary.audit_entry_id} resolved for display only)"
            )
        return AuditBindingVerification(
            ok=False,
            binding_ok=False,
            trail_ok=legacy_trail_ok,
            detail=legacy_detail,
            errors=tuple(dict.fromkeys(legacy_errors)),
            audit_group_id="",
            primary=legacy_primary,
            diagnostics=legacy_diagnostics,
            trail_checked_files=legacy_files,
            trail_records=legacy_records,
            primary_entry_id=legacy_primary.audit_entry_id if legacy_primary else "",
            primary_sequence=(
                int(legacy_primary.audit_entry_id.split("-", 1)[0])
                if legacy_primary and legacy_primary.audit_entry_id.split("-", 1)[0].isdigit()
                else None
            ),
            diagnostic_entry_ids=tuple(item.audit_entry_id for item in legacy_diagnostics),
        )
    group_id = str(group.get("audit_group_id") or "").strip()
    primary_entry_id = str(group.get("primary_audit_entry_id") or "").strip()
    diagnostic_ids_raw = group.get("diagnostic_audit_entry_ids")
    diagnostic_ids = (
        tuple(str(item).strip() for item in diagnostic_ids_raw if str(item).strip())
        if isinstance(diagnostic_ids_raw, list)
        else ()
    )
    diagnostic_entry_ids = diagnostic_ids
    if not group_id:
        errors.append("audit_group_id is missing")
    if not primary_entry_id:
        errors.append("primary_audit_entry_id is missing")
    if len(diagnostic_ids) != 2:
        errors.append("exactly two diagnostic_audit_entry_ids are required")
    if str(group.get("snapshot_digest") or "") != expected_snapshot_digest:
        errors.append("binding snapshot_digest does not match the revision")
    if str(group.get("audit_id") or "") not in {"", expected_audit_id}:
        errors.append("binding audit_id does not match the revision")
    audits = group.get("audits")
    if not isinstance(audits, list) or len(audits) != 3:
        errors.append("the audit binding must contain exactly three audit results")
        audits = []
    summaries: list[AuditResult] = []
    for index, item in enumerate(audits):
        role = str((item or {}).get("role") or f"audit-{index + 1}") if isinstance(item, dict) else "unknown"
        summary, result_errors = _result_from_dict(item, role=role)
        errors.extend(result_errors)
        if summary is not None:
            summaries.append(summary)
    primary_summaries = [item for item in summaries if item.role == "primary"]
    diagnostic_summaries = [item for item in summaries if item.role == "diagnostic"]
    if len(primary_summaries) != 1:
        errors.append("exactly one primary audit result is required")
    if len(diagnostic_summaries) != 2:
        errors.append("exactly two diagnostic audit results are required")
    primary = primary_summaries[0] if primary_summaries else None
    diagnostics = tuple(diagnostic_summaries)
    if primary is not None:
        if primary.audit_entry_id != primary_entry_id:
            errors.append("primary_audit_entry_id does not match the primary audit result")
        if primary.audit_id != expected_audit_id:
            errors.append("primary audit id does not match the revision audit id")
        if primary.snapshot_digest != expected_snapshot_digest:
            errors.append("primary audit snapshot does not match the revision")
    if sorted(item.audit_entry_id for item in diagnostics) != sorted(diagnostic_ids):
        errors.append("diagnostic_audit_entry_ids do not match the diagnostic audit results")
    all_audit_results: list[AuditResult] = list(diagnostics)
    if primary is not None:
        all_audit_results.insert(0, primary)
    for item in all_audit_results:
        if item.audit_id != expected_audit_id:
            errors.append(f"{item.role} audit id does not match the revision audit id")
        if item.snapshot_digest != expected_snapshot_digest:
            errors.append(f"{item.role} audit snapshot does not match the revision")

    if not root.exists():
        errors.append("the audit trail is missing")
        return AuditBindingVerification(
            ok=False,
            binding_ok=False,
            trail_ok=False,
            detail="the audit trail is missing",
            errors=tuple(errors),
            audit_group_id=group_id,
            primary=primary,
            diagnostics=diagnostics,
            primary_entry_id=primary_entry_id,
            primary_sequence=primary_sequence,
            diagnostic_entry_ids=diagnostic_entry_ids,
        )
    try:
        verification = verify_audit_store(root)
        _records = list_audit_records(root)
    except Exception as exc:
        errors.append(f"audit trail could not be verified ({type(exc).__name__})")
        verification = {"ok": False, "errors": [], "checked_files": 0, "records": 0}
        _records = []
    checked_files = int(verification.get("checked_files") or 0)
    records_count = int(verification.get("records") or 0)
    trail_errors = [str(item) for item in verification.get("errors") or []]
    errors.extend(trail_errors)
    trail_ok = bool(verification.get("ok")) and not trail_errors
    if not trail_ok:
        errors.append("whole-store audit-trail integrity verification failed")

    # Resolve and cross-check each explicitly bound entry.
    loaded: dict[str, dict[str, Any]] = {}
    if primary is not None:
        record, entry_errors = _verify_entry(
            root,
            primary,
            group_id=group_id,
            expected_audit_id=expected_audit_id,
            expected_snapshot=expected_snapshot_digest,
            expected_revision=expected_revision_number,
        )
        errors.extend(entry_errors)
        if record is not None:
            loaded[primary.audit_entry_id] = record
            primary_sequence = record.get("sequence")
    for item in diagnostics:
        record, entry_errors = _verify_entry(
            root,
            item,
            group_id=group_id,
            expected_audit_id=expected_audit_id,
            expected_snapshot=expected_snapshot_digest,
            expected_revision=expected_revision_number,
        )
        errors.extend(entry_errors)
        if record is not None:
            loaded[item.audit_entry_id] = record
    if primary is not None and primary.audit_entry_id and primary.audit_entry_id not in loaded:
        errors.append("the primary audit entry could not be resolved")
    for item in diagnostics:
        if item.audit_entry_id and item.audit_entry_id not in loaded:
            errors.append(f"diagnostic audit entry {item.audit_entry_id} could not be resolved")
    if len(loaded) != 3:
        errors.append("the three explicitly bound audit entries are not all resolvable")

    binding_ok = not [error for error in errors if "audit trail" not in error and "artifact" not in error]
    # The precise split is less important than the fail-closed result: structure/entry errors are
    # binding errors, and hash/store errors are trail errors.
    binding_errors = [
        error
        for error in errors
        if "artifact" not in error
        and "whole-store audit-trail" not in error
        and "audit trail integrity" not in error
    ]
    binding_ok = not binding_errors
    ok = binding_ok and trail_ok and len(loaded) == 3
    detail = (
        f"audit group {group_id}: primary entry {primary_entry_id} and 2 diagnostic entries "
        f"verified; {checked_files} artifact hashes checked; {records_count} records"
        if ok
        else "audit binding/trail verification failed: " + "; ".join(dict.fromkeys(errors))
    )
    return AuditBindingVerification(
        ok=ok,
        binding_ok=binding_ok,
        trail_ok=trail_ok,
        detail=detail,
        errors=tuple(dict.fromkeys(errors)),
        audit_group_id=group_id,
        primary=primary,
        diagnostics=diagnostics,
        trail_checked_files=checked_files,
        trail_records=records_count,
        primary_entry_id=primary_entry_id,
        primary_sequence=primary_sequence,
        diagnostic_entry_ids=diagnostic_entry_ids,
    )


__all__ = [
    "AuditBindingVerification",
    "AuditResult",
    "audit_result_detail",
    "describe_audit_result",
    "diagnostic_execution_detail",
    "diagnostic_quality_detail",
    "verify_audit_binding",
]
