"""Consistency checks for the Phase 5.7 eighth customer decision (P0.4).

The eighth answer requires clauses 20 and 23 *and their summaries* (``intellectual_property`` and
``termination``) to align, while keeping the pro-rata calculation methodology, price, currency and payment
structure fixed.  The checks here are diagnostic and deterministic: they do not replace the Critic or change
Candidate Acceptance, but they make an inconsistency between main text, structured fields, appendices and the
rendered PDF visible in the continuation report.
"""

from __future__ import annotations

from typing import Any

from .change_plan import _protected_pro_rata_reasons
from .completeness import attached_schedule_ids, missing_schedules


def _has_any(text: str, terms: tuple[str, ...]) -> bool:
    lowered = " ".join(str(text or "").split()).casefold()
    return any(term in lowered for term in terms)


def _check(
    checks: list[dict[str, Any]],
    name: str,
    ok: bool,
    detail: str,
) -> None:
    checks.append({"name": name, "ok": bool(ok), "detail": detail})


def _alignment_terms(side: str) -> tuple[tuple[str, ...], ...]:
    """Required concepts for an aligned foreground-IP / convenience-termination pair."""
    if side == "ip":
        return (
            ("termination",),
            ("pro-rata", "pro rata"),
            ("completed",),
            ("acceptance criteria",),
            ("rights", "assign"),
        )
    return (
        ("intellectual property", "clause 20", "ip"),
        ("pro-rata", "pro rata"),
        ("completed",),
        ("rights", "owner", "vest"),
    )


def _pdf_normalised(text: str) -> str:
    return " ".join(str(text or "").split()).casefold()


def verify_revision_consistency(
    parent: dict[str, Any] | None,
    candidate: dict[str, Any],
    *,
    pdf_text: str = "",
) -> dict[str, Any]:
    """Verify main-text/structured-field alignment, appendices and (when available) the PDF."""
    checks: list[dict[str, Any]] = []
    clauses = {str(c.get("number")): c for c in (candidate.get("clauses") or [])}

    clause20 = str((clauses.get("20") or {}).get("body") or "")
    clause23 = str((clauses.get("23") or {}).get("body") or "")
    ip_field = str(candidate.get("intellectual_property") or "")
    termination_field = str(candidate.get("termination") or "")

    for label, text in (
        ("clause 20", clause20),
        ("intellectual_property", ip_field),
    ):
        missing = [terms[0] for terms in _alignment_terms("ip") if not _has_any(text, terms)]
        _check(
            checks,
            f"alignment:{label}",
            not missing,
            "contains all eighth-decision concepts" if not missing
            else f"missing concepts: {', '.join(missing)}",
        )

    for label, text in (
        ("clause 23", clause23),
        ("termination", termination_field),
    ):
        missing = [terms[0] for terms in _alignment_terms("termination") if not _has_any(text, terms)]
        _check(
            checks,
            f"alignment:{label}",
            not missing,
            "contains all eighth-decision concepts" if not missing
            else f"missing concepts: {', '.join(missing)}",
        )

    reasons = _protected_pro_rata_reasons(parent or {}, candidate)
    _check(
        checks,
        "protected_pro_rata_methodology",
        not reasons,
        "preserved" if not reasons else "; ".join(reasons),
    )

    missing = missing_schedules(candidate)
    _check(
        checks,
        "appendices_attached",
        not missing,
        f"attached={attached_schedule_ids(candidate)}; missing={missing}",
    )

    pdf_ok = True
    pdf_detail = "not_checked"
    if str(pdf_text or "").strip():
        text = _pdf_normalised(pdf_text)
        required = [
            str((clauses.get("20") or {}).get("heading") or "Intellectual Property"),
            str((clauses.get("23") or {}).get("heading") or "Termination"),
            "intellectual property",
            "termination",
            "attached schedules",
        ]
        absent = [item for item in required if _pdf_normalised(item) not in text]
        for schedule in candidate.get("schedules") or []:
            if not isinstance(schedule, dict):
                continue
            title = str(schedule.get("title") or "").strip()
            identifier = str(schedule.get("schedule") or schedule.get("id") or "").strip()
            label = f"Schedule {identifier}" if identifier else ""
            if title and _pdf_normalised(title) in text:
                continue
            if label and _pdf_normalised(label) in text:
                continue
            absent.append(title or label or "unlabelled schedule")
        pdf_ok = not absent
        pdf_detail = "clause headings, structured fields and schedules present" if pdf_ok else (
            "missing from PDF: " + ", ".join(absent)
        )
    _check(checks, "pdf_consistency", pdf_ok, pdf_detail)

    return {
        "ok": all(item["ok"] for item in checks),
        "checks": checks,
        "attached_schedules": attached_schedule_ids(candidate),
        "missing_schedules": missing_schedules(candidate),
        "pdf_checked": bool(str(pdf_text or "").strip()),
    }


__all__ = ["verify_revision_consistency"]
