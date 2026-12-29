"""Scenario B clarification provenance helpers (Phase 5.20A OD-4).

Finding clarifications must carry the revision that raised the finding and the audit
entry / consolidated finding that originated it.  The legacy generic store accepted no
provenance on creation, which left the two Revision 8 payment-trigger requests with
``source_revision=0`` and an empty ``origin``.  This module is the Scenario B creation and
repair path: it enriches findings before insertion and records an append-only history
event whenever an owner answer is applied to an existing request.

Nothing here calls a model, the network, a customer or a real approver.  All records are
synthetic test fixtures.
"""

from __future__ import annotations

import copy
from typing import Any

from .clarification_workflow import ClarificationStore


def finding_origin(
    *,
    source_revision: int,
    audit_entry_id: str = "",
    audit_role: str = "",
    finding_id: str = "",
) -> str:
    """Compose a stable, traceable origin string for a finding clarification."""
    parts = [f"Revision {int(source_revision)}"]
    if audit_role:
        parts.append(f"{audit_role} audit")
    if audit_entry_id:
        parts.append(audit_entry_id)
    if finding_id:
        parts.append(f"finding {finding_id}")
    return ", ".join(parts)


def enrich_finding(
    finding: dict[str, Any],
    *,
    source_revision: int,
    audit_entry_id: str,
    audit_role: str,
    finding_id: str = "",
) -> dict[str, Any]:
    """Return a copy carrying the provenance keys consumed by the store."""
    enriched = copy.deepcopy(finding)
    enriched["source_revision"] = int(source_revision)
    enriched["audit_entry_id"] = str(audit_entry_id)
    enriched["audit_role"] = str(audit_role)
    enriched["finding_id"] = str(finding_id or finding.get("finding_id") or "")
    enriched["origin"] = str(
        finding.get("origin")
        or finding_origin(
            source_revision=source_revision,
            audit_entry_id=audit_entry_id,
            audit_role=audit_role,
            finding_id=str(enriched["finding_id"]),
        )
    )
    return enriched


def record_finding_clarifications(
    store: ClarificationStore,
    run_id: str,
    findings: list[dict[str, Any]],
    *,
    source_revision: int,
    audit_entry_id: str,
    audit_role: str,
    finding_ids: list[str] | None = None,
    keys: list[str] | None = None,
) -> list[Any]:
    """Create finding clarifications with source revision and audit/finding origin.

    ``finding_ids`` may align with ``findings``; otherwise a finding's own ``finding_id``
    (or empty string) is used.  The method is idempotent: existing rows are returned
    unchanged, never rewritten.
    """
    enriched: list[dict[str, Any]] = []
    for index, finding in enumerate(findings):
        finding_id = ""
        if finding_ids is not None and index < len(finding_ids):
            finding_id = str(finding_ids[index])
        elif finding.get("finding_id"):
            finding_id = str(finding["finding_id"])
        enriched.append(
            enrich_finding(
                finding,
                source_revision=source_revision,
                audit_entry_id=audit_entry_id,
                audit_role=audit_role,
                finding_id=finding_id,
            )
        )
    return store.requests_from_findings(run_id, enriched, keys)


def apply_owner_answer_preserving_history(
    store: ClarificationStore,
    request_id: str,
    answer: str,
    *,
    answered_by: str,
    source_revision: int,
    origin: str,
    applied_revision: int,
    audit_entry_id: str,
    audit_role: str,
    finding_id: str,
    finding_key: str,
    verified_revision: int,
    verified_document_sha256: str,
    verification_note: str,
    answered_at: str,
    event: str = "answer_applied",
) -> dict[str, Any]:
    """Apply an owner answer and append the original row values as history.

    The request row is updated in place (the existing schema is preserved) while the
    append-only provenance table keeps the pre-change status, answer, source revision,
    origin and applied revision.  A repeated call with identical values is a no-op apart
    from returning the current row.
    """
    before = store.raw_row(request_id)
    if before is None:
        raise KeyError(f"clarification request {request_id} does not exist")
    desired = {
        "status": "answered",
        "answer": answer,
        "answered_by": answered_by,
        "source_revision": int(source_revision),
        "origin": origin,
        "applied_revision": int(applied_revision),
    }
    matches = all(before.get(key) == value for key, value in desired.items())
    already_recorded = any(
        item.get("event") == event
        and item.get("finding_id") == finding_id
        and int(item.get("applied_revision") or 0) == int(applied_revision)
        for item in store.provenance_rows(request_id)
    )
    if matches and already_recorded:
        return before
    if not matches:
        store.answer(
            request_id,
            answer,
            answered_by=answered_by,
            complete=True,
            origin=origin,
            source_revision=source_revision,
            applied_revision=applied_revision,
            answered_at=answered_at,
        )
    after = store.raw_row(request_id) or {}
    store.record_provenance(
        request_id=request_id,
        event=event,
        source_revision=source_revision,
        origin=origin,
        audit_entry_id=audit_entry_id,
        audit_role=audit_role,
        finding_id=finding_id,
        finding_key=finding_key,
        answer=answer,
        applied_revision=applied_revision,
        verified_revision=verified_revision,
        verified_document_sha256=verified_document_sha256,
        verification_note=verification_note,
        previous={
            key: before.get(key)
            for key in (
                "status",
                "answer",
                "answered_by",
                "answered_at",
                "source_revision",
                "origin",
                "applied_revision",
                "finding_key",
                "location",
            )
        },
        details={"status_after": after.get("status")},
        recorded_at=answered_at,
    )
    return after


def related_clarification_provenance(
    store: ClarificationStore, request_id: str
) -> list[dict[str, Any]]:
    """Return the append-only provenance history for one request."""
    return store.provenance_rows(request_id)
