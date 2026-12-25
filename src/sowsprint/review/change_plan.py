"""Authoritative targeted change plan for clarification-driven revisions (Phase 5.6A).

A revision may change a commercial condition only when a stored, verbatim customer answer covers the clause
concerned.  This module turns the answered clarification requests and the working revision's audit findings into
one plan that is shared by the Legal instruction and the deterministic candidate validator.  The plan names:

* the authorised audit findings and answer-derived changes,
* the clauses and structured fields each change may touch,
* the exact question/answer reference that authorises it,
* the findings that are *not* authorised for commercial change, and
* the changes that must never be made (price, payment amounts, locked clauses, …).

Only the plan is authoritative.  Free text in an instruction authorises nothing, and a candidate that departs from
the plan is rejected before any paid Critic call.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from .clarification_workflow import ANSWERED, ClarificationRequest
from .commercial_terms import commercial_clauses, commercial_terms_report, total_value_intact

#: Clauses the customer has never authorised in this phase, even when an audit finding points at them.
FORBIDDEN_CLAUSES: tuple[str, ...] = ("1", "15", "22")
FORBIDDEN_CLAUSE_SET = frozenset(FORBIDDEN_CLAUSES)

PAYMENT_TRIGGER_FIELD = "payment_schedule[*].trigger"
ACCEPTANCE_PROCESS_FIELD = "acceptance_process"
INTELLECTUAL_PROPERTY_FIELD = "intellectual_property"
TERMINATION_FIELD = "termination"
PAYMENT_TRIGGER_CLAUSES = frozenset({"3", "4", "6"})

#: Structured fields that mirror a clause. A stored answer covering the clause authorises an edit of the
#: corresponding summary field as well as the main clause text (the 8th decision authorises clauses 20/23 and
#: their summaries; the Clause 6 answer authorises acceptance_process).
STRUCTURED_FIELD_CLAUSES: dict[str, str] = {
    ACCEPTANCE_PROCESS_FIELD: "6",
    INTELLECTUAL_PROPERTY_FIELD: "20",
    TERMINATION_FIELD: "23",
}
STRUCTURED_FIELD_TARGETS = frozenset(STRUCTURED_FIELD_CLAUSES)

#: Target ids the Legal model may use in ``RepairProposal`` for structured fields rather than clauses.
ACCEPTANCE_PROCESS_TARGET = "acceptance_process"
PAYMENT_TRIGGER_TARGET = "payment_schedule[{index}].trigger"

_SCHEDULE_REF = re.compile(r"\bSchedule\s+(\d+)\b", re.IGNORECASE)
# A clause number not embedded in a story/role/identifier (REL-5, M1, GDPR-1).
_CLAUSE_REF = re.compile(r"(?<![A-Za-z0-9_-])(\d+)(?:\.\d+)*(?![A-Za-z0-9_-])")
# Trigger text only tells us which clause it is tied to when it names the clause explicitly.
_TRIGGER_CLAUSE_REF = re.compile(r"\bClauses?\s+(\d+)(?:\.\d+)*", re.IGNORECASE)
_TRIGGER_ANSWER = re.compile(
    r"payment\s+(?:schedule\s+)?trigger|payment\s+triggers|milestone\s+payment[^.]*trigger", re.IGNORECASE
)

_IGNORED_DOCUMENT_FIELDS = frozenset({"revision", "generated_at", "retrieved_evidence_ids"})
_ALLOWED_DOCUMENT_FIELDS = frozenset(
    {
        "clauses",
        "payment_schedule",
        "acceptance_process",
        "intellectual_property",
        "termination",
        "schedules",
        "total_value_usd",
        "currency",
    }
)


def _sort_numbers(values: Iterable[str]) -> list[str]:
    def key(value: str) -> tuple[int, int, str]:
        text = str(value).strip()
        if text.isdigit():
            return (0, int(text), text)
        return (1, 0, text)

    return sorted({str(value).strip() for value in values if str(value).strip()}, key=key)


def location_clause_refs(location: str) -> set[str]:
    """Clause numbers referenced by a finding/question location.

    Schedule references (``Schedule 2``) and identifiers such as ``REL-5`` are stripped so they can never
    authorise an unrelated clause.
    """
    text = _SCHEDULE_REF.sub(" ", location or "")
    return {match.group(1) for match in _CLAUSE_REF.finditer(text)}


def location_schedule_refs(location: str) -> set[str]:
    return {match.group(1) for match in _SCHEDULE_REF.finditer(location or "")}


def trigger_clause_refs(trigger: str) -> set[str]:
    """Clause numbers a payment trigger explicitly names (``Acceptance … under Clause 6``)."""
    return {match.group(1) for match in _TRIGGER_CLAUSE_REF.finditer(trigger or "")}


def _request_authorises_payment_triggers(request: ClarificationRequest) -> bool:
    if "payment_schedule" in str(request.location or "").lower():
        return True
    return bool(_TRIGGER_ANSWER.search(str(request.answer or "")))


def _request_record(request: ClarificationRequest) -> dict[str, Any]:
    refs = location_clause_refs(request.location)
    schedules = location_schedule_refs(request.location)
    trigger_authorised = _request_authorises_payment_triggers(request)
    trigger_clauses = refs & PAYMENT_TRIGGER_CLAUSES if trigger_authorised else set()
    fields: list[str] = [
        field for field, clause in STRUCTURED_FIELD_CLAUSES.items() if clause in refs
    ]
    if trigger_authorised:
        fields.append(PAYMENT_TRIGGER_FIELD)
    answer = str(request.answer or "")
    return {
        "request_id": request.request_id,
        "question_id": request.request_id,
        "run_id": request.run_id,
        "status": request.status,
        "location": request.location,
        "question": request.question,
        "why": request.why,
        "category": request.category,
        "source_revision": int(request.source_revision or 0),
        "answered_by": request.answered_by,
        "answered_at": request.answered_at,
        "origin": request.origin,
        "answer": answer,
        "answer_sha256": hashlib.sha256(answer.encode("utf-8")).hexdigest(),
        "answer_excerpt": answer.strip()[:500],
        "answer_excerpt_truncated": len(answer.strip()) > 500,
        "allowed_clauses": _sort_numbers(refs),
        "allowed_schedules": _sort_numbers(schedules),
        "allowed_fields": fields,
        "payment_trigger_allowed": trigger_authorised,
        "allowed_payment_trigger_clauses": _sort_numbers(trigger_clauses),
        "authorised": True,
    }


def _answer_reference(record: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "question_id": record["question_id"],
        "request_id": record["request_id"],
        "location": record["location"],
        "source_revision": record["source_revision"],
        "answer_sha256": record["answer_sha256"],
        "answer_excerpt": record["answer_excerpt"],
    }


def _finding_key(finding: Mapping[str, Any]) -> str:
    location = str(finding.get("location") or "").strip()
    description = str(finding.get("description") or "").strip()
    return f"{location} :: {description}" if location else description


def _finding_id(finding: Mapping[str, Any], index: int) -> str:
    explicit = finding.get("finding_id") or finding.get("id")
    return str(explicit).strip() if explicit else f"F-{index}"


_PROTECTED_SCHEDULE_KEY_TOKENS = (
    "amount",
    "price",
    "payment",
    "percentage",
    "total",
    "cap",
    "fee",
    "credit",
    "milestone",
)


def _schedule_is_price_or_payment_bearing(schedule: Any) -> bool:
    """True for schedules containing prices, payment amounts, milestone composition or liability caps."""

    def scan(value: Any) -> bool:
        if isinstance(value, Mapping):
            for key, nested in value.items():
                lowered = str(key).lower()
                if any(token in lowered for token in _PROTECTED_SCHEDULE_KEY_TOKENS):
                    return True
                if scan(nested):
                    return True
        elif isinstance(value, (list, tuple)):
            return any(scan(item) for item in value)
        return False

    return scan(schedule)


def _numeric_leaves(value: Any) -> list[float]:
    """Sorted numeric leaves (excluding booleans) used to prove no commercial figure moved."""
    if isinstance(value, bool):
        return []
    if isinstance(value, (int, float)):
        return [round(float(value), 6)]
    if isinstance(value, Mapping):
        leaves: list[float] = []
        for nested in value.values():
            leaves.extend(_numeric_leaves(nested))
        return sorted(leaves)
    if isinstance(value, (list, tuple)):
        leaves = []
        for item in value:
            leaves.extend(_numeric_leaves(item))
        return sorted(leaves)
    return []


def _protected_schedule_values(schedule: Any) -> dict[str, Any]:
    """Values under price/payment/cap-like keys: those may never change, even for a technical marker."""
    if not isinstance(schedule, Mapping):
        return {}
    protected: dict[str, Any] = {}
    for key, value in schedule.items():
        if any(token in str(key).lower() for token in _PROTECTED_SCHEDULE_KEY_TOKENS):
            protected[str(key)] = value
    return protected


def _technical_schedule_core_intact(before: Any, after: Any) -> bool:
    """A technical schedule edit may add confirmation wording but must not move a figure or protected value."""
    return (
        _numeric_leaves(before) == _numeric_leaves(after)
        and _protected_schedule_values(before) == _protected_schedule_values(after)
    )


def _structured_fields_for_clauses(clauses: Iterable[str]) -> list[str]:
    covered = {str(item) for item in clauses}
    return [
        field for field, clause in STRUCTURED_FIELD_CLAUSES.items() if clause in covered
    ]


def _allowed_fields_for(
    refs: set[str], *, trigger_allowed: bool, acceptance_allowed: bool
) -> list[str]:
    fields = _structured_fields_for_clauses(refs)
    if not acceptance_allowed and ACCEPTANCE_PROCESS_FIELD in fields:
        fields.remove(ACCEPTANCE_PROCESS_FIELD)
    if trigger_allowed and refs & PAYMENT_TRIGGER_CLAUSES:
        fields.append(PAYMENT_TRIGGER_FIELD)
    return fields


def _forbidden_changes(allowed_clauses: list[str]) -> list[str]:
    allowed = ", ".join(allowed_clauses) if allowed_clauses else "(none)"
    return [
        "Do not change the price, total_value_usd or currency.",
        "Do not change any payment amount, amount_usd, percentage, number of payments, milestone name, order or composition.",
        "Do not change any locked clause.",
        "Do not change clauses 1, 15 or 22 (explicitly not authorised in this phase).",
        f"Do not change a commercial clause outside the allowed clauses ({allowed}) without a stored customer answer.",
        "Do not change payment_schedule except the trigger text of the allowed payment-trigger entries.",
        "Do not change acceptance_process unless the Clause 6 answer authorises it.",
        "Do not change intellectual_property or termination unless an answer covering clause 20 or 23 authorises it.",
        "Do not change the pro-rata calculation methodology or the 15-Business-Day termination-for-convenience notice.",
        "Do not change schedules other than the schedules named by a stored answer (in this plan: allowed_schedules).",
        "Do not invent, paraphrase, extend or infer a customer answer; use only the stored verbatim answers referenced here.",
    ]


def build_change_plan(
    *,
    run_id: str,
    working_revision: int,
    requests: Sequence[ClarificationRequest] | None,
    findings: Sequence[Mapping[str, Any]] | None,
    parent_document: Mapping[str, Any] | None = None,
    extra_forbidden_clauses: Sequence[str] = (),
) -> dict[str, Any]:
    """Build the single authoritative targeted-change plan for one working revision.

    Only stored, fully answered requests for ``run_id`` with a valid source revision can authorise a change.
    Answered requests are retained per question id; findings are linked to the answers whose clause references
    overlap the finding's location.  Clauses 1, 15 and 22 are always excluded, as are locked clauses.
    """
    working_revision = int(working_revision)
    parent = _as_dict(parent_document)
    parent_locked = {
        str(clause.get("number"))
        for clause in (parent.get("clauses") or [])
        if clause.get("locked")
    }

    answers: list[dict[str, Any]] = []
    ignored: list[dict[str, Any]] = []
    for request in requests or []:
        reasons: list[str] = []
        if request.run_id != run_id:
            reasons.append(f"{request.request_id} belongs to another run")
        if request.status != ANSWERED or not str(request.answer or "").strip():
            reasons.append(f"{request.request_id} is not fully answered ({request.status})")
        try:
            source_revision = int(request.source_revision or 0)
        except (TypeError, ValueError):
            source_revision = 0
        if source_revision <= 0 or source_revision > working_revision:
            reasons.append(
                f"{request.request_id} has an invalid source revision {request.source_revision} "
                f"for working revision {working_revision}"
            )
        if reasons:
            ignored.append({"request_id": request.request_id, "status": request.status, "reasons": reasons})
            continue
        answers.append(_request_record(request))

    allowed_clause_set: set[str] = set()
    allowed_schedule_set: set[str] = set()
    trigger_authorised = False
    trigger_clauses: set[str] = set()
    for record in answers:
        allowed_clause_set |= set(record["allowed_clauses"])
        allowed_schedule_set |= set(record["allowed_schedules"])
        if record["payment_trigger_allowed"]:
            trigger_authorised = True
            trigger_clauses |= set(record["allowed_payment_trigger_clauses"])

    # Clauses explicitly excluded by the phase brief and locked clauses can never be part of the allowed set.
    extra_forbidden = {str(item) for item in extra_forbidden_clauses}
    allowed_clause_set -= FORBIDDEN_CLAUSE_SET | extra_forbidden | parent_locked
    for schedule in parent.get("schedules") or []:
        if isinstance(schedule, Mapping) and _schedule_is_price_or_payment_bearing(schedule):
            allowed_schedule_set.discard(str(schedule.get("schedule") or ""))
    forbidden_clauses = set(FORBIDDEN_CLAUSE_SET) | extra_forbidden | parent_locked
    allowed_clauses = _sort_numbers(allowed_clause_set)
    allowed_schedules = _sort_numbers(allowed_schedule_set)
    # Reflect the global exclusions (forbidden/locked clauses, non-answer schedules) in each answer record too.
    for record in answers:
        record["allowed_clauses"] = _sort_numbers(set(record["allowed_clauses"]) & allowed_clause_set)
        record["allowed_schedules"] = _sort_numbers(set(record["allowed_schedules"]) & allowed_schedule_set)
        record["allowed_fields"] = _structured_fields_for_clauses(record["allowed_clauses"])
        if record.get("payment_trigger_allowed"):
            record["allowed_fields"].append(PAYMENT_TRIGGER_FIELD)
    acceptance_allowed = "6" in allowed_clause_set
    intellectual_property_allowed = "20" in allowed_clause_set
    termination_allowed = "23" in allowed_clause_set
    allowed_fields: list[str] = _structured_fields_for_clauses(allowed_clause_set)
    if trigger_authorised:
        allowed_fields.append(PAYMENT_TRIGGER_FIELD)

    allowed_trigger_clauses = _sort_numbers(trigger_clauses)
    allowed_trigger_indices: list[int] | None = None
    if parent:
        indices: list[int] = []
        for index, item in enumerate(parent.get("payment_schedule") or []):
            if not isinstance(item, Mapping):
                continue
            refs = trigger_clause_refs(str(item.get("trigger") or ""))
            if refs & set(allowed_trigger_clauses):
                indices.append(index)
        allowed_trigger_indices = indices

    # Answer-derived changes: every valid stored answer is represented, even when it has no audit finding.
    clarification_changes: list[dict[str, Any]] = []
    for record in answers:
        refs = location_clause_refs(record["location"])
        change_allowed = _sort_numbers(refs & allowed_clause_set)
        change_fields = _allowed_fields_for(
            refs,
            trigger_allowed=bool(record["payment_trigger_allowed"]),
            acceptance_allowed=acceptance_allowed,
        )
        clarification_changes.append(
            {
                "change_id": record["request_id"],
                "kind": "clarification_answer",
                "finding_id": None,
                "question_id": record["question_id"],
                "linked_question_ids": [record["question_id"]],
                "source_location": record["location"],
                "allowed_clauses": change_allowed,
                "allowed_schedules": [s for s in record["allowed_schedules"] if s in allowed_schedule_set],
                "allowed_fields": change_fields,
                "allowed_structured_fields": change_fields,
                "basis": (
                    f"Stored customer answer to the question at {record['location']!r} authorises changes to "
                    f"clause(s) {', '.join(change_allowed) or '(none)'}; apply the answer verbatim."
                ),
                "reason": (
                    f"Answered question {record['request_id']} (source revision {record['source_revision']}) "
                    "covers this change."
                ),
                "answer_excerpt": record["answer_excerpt"],
                "answer_reference": _answer_reference(record),
                "answers": [record],
                "authorised": True,
                "forbidden_changes": _forbidden_changes(allowed_clauses),
            }
        )

    # Findings: authorised only when at least one answered question covers one of the finding's clauses.
    finding_changes: list[dict[str, Any]] = []
    excluded_findings: list[dict[str, Any]] = []
    authorised_finding_ids: list[str] = []
    excluded_finding_ids: list[str] = []
    all_finding_records: list[dict[str, Any]] = []
    for index, raw_finding in enumerate(findings or [], start=1):
        finding = _as_dict(raw_finding)
        if not finding and not isinstance(raw_finding, Mapping):
            # A model object without model_dump or an unexpected shape: keep a stable placeholder.
            finding = {"finding_id": f"F-{index}"}
        finding_id = _finding_id(finding, index)
        location = str(finding.get("location") or "")
        refs = location_clause_refs(location)
        linked_records = [
            record
            for record in answers
            if set(location_clause_refs(record["location"])) & refs
        ]
        # Prefer the answer that covers the most of the finding's clauses, then the most recent answer.
        linked_records.sort(
            key=lambda record: (
                len(set(location_clause_refs(record["location"])) & refs),
                str(record.get("answered_at") or ""),
            ),
            reverse=True,
        )
        finding_allowed = _sort_numbers(refs & allowed_clause_set)
        parent_commercial = commercial_clauses(parent) if parent else {}
        non_commercial = [
            clause
            for clause in _sort_numbers(refs)
            if clause not in parent_commercial and clause not in forbidden_clauses
        ]
        unauthorised_location_clauses = _sort_numbers(
            (refs - set(allowed_clause_set)) - set(non_commercial)
        )
        unauthorised_location_schedules = _sort_numbers(
            location_schedule_refs(location) - allowed_schedule_set
        )
        authorised = bool(finding_allowed and linked_records)
        if authorised:
            authorised_finding_ids.append(finding_id)
            trigger_for_finding = bool(
                set(finding_allowed) & set(allowed_trigger_clauses)
                and any(record["payment_trigger_allowed"] for record in linked_records)
            )
            fields = _allowed_fields_for(
                set(finding_allowed),
                trigger_allowed=trigger_for_finding,
                acceptance_allowed=acceptance_allowed,
            )
            primary = linked_records[0]
            change = {
                "change_id": finding_id,
                "kind": "audit_finding",
                "finding_id": finding_id,
                "finding_key": _finding_key(finding),
                "question_id": primary["question_id"],
                "linked_question_ids": [record["question_id"] for record in linked_records],
                "source_location": location,
                "category": finding.get("category", ""),
                "severity": finding.get("severity", ""),
                "description": str(finding.get("description") or ""),
                "remediation": str(finding.get("remediation") or ""),
                "allowed_clauses": finding_allowed,
                "allowed_fields": fields,
                "allowed_structured_fields": fields,
                "unauthorised_location_clauses": unauthorised_location_clauses,
                "unauthorised_location_schedules": unauthorised_location_schedules,
                "basis": str(finding.get("remediation") or finding.get("description") or ""),
                "reason": (
                    "Audit finding covered by stored answered question(s) "
                    + ", ".join(record["question_id"] for record in linked_records)
                ),
                "answer_excerpt": primary["answer_excerpt"],
                "answer_reference": _answer_reference(primary),
                "answers": linked_records,
                "authorised": True,
                "forbidden_changes": _forbidden_changes(allowed_clauses),
            }
            finding_changes.append(change)
            all_finding_records.append({**change, "authorised": True})
        else:
            excluded_finding_ids.append(finding_id)
            reasons = [
                "no stored answered clarification authorises a commercial change for this finding"
            ]
            if unauthorised_location_clauses:
                reasons.append(
                    "unauthorised clause(s) in the finding location: "
                    + ", ".join(unauthorised_location_clauses)
                )
            if unauthorised_location_schedules:
                reasons.append(
                    "unauthorised schedule(s) in the finding location: "
                    + ", ".join(unauthorised_location_schedules)
                )
            excluded = {
                "change_id": finding_id,
                "kind": "audit_finding",
                "finding_id": finding_id,
                "finding_key": _finding_key(finding),
                "source_location": location,
                "category": finding.get("category", ""),
                "severity": finding.get("severity", ""),
                "description": str(finding.get("description") or ""),
                "remediation": str(finding.get("remediation") or ""),
                "linked_question_ids": [record["question_id"] for record in linked_records],
                "unauthorised_location_clauses": unauthorised_location_clauses,
                "unauthorised_location_schedules": unauthorised_location_schedules,
                "allowed_clauses": [],
                "allowed_fields": [],
                "allowed_structured_fields": [],
                "basis": str(finding.get("remediation") or finding.get("description") or ""),
                "reason": reasons[0],
                "authorised": False,
                "commercial_change_authorised": False,
                "non_commercial_fix_allowed": bool(non_commercial),
                "non_commercial_fix_clauses": non_commercial,
                "forbidden_changes": _forbidden_changes(allowed_clauses),
                "reasons": reasons,
            }
            excluded_findings.append(excluded)
            all_finding_records.append(excluded)

    changes = [*finding_changes, *clarification_changes]
    plan_identity = {
        "run_id": run_id,
        "working_revision": working_revision,
        "answers": [record["request_id"] for record in answers],
        "findings": [record["finding_id"] for record in all_finding_records],
    }
    plan_hash = hashlib.sha256(
        (str(plan_identity["run_id"]) + "|" + str(plan_identity["working_revision"]) + "|"
         + ",".join(plan_identity["answers"]) + "|" + ",".join(plan_identity["findings"])).encode("utf-8")
    ).hexdigest()[:16]
    forbidden = _forbidden_changes(allowed_clauses)
    return {
        "plan_id": f"plan-{plan_hash}",
        "plan_hash": plan_hash,
        "run_id": run_id,
        "working_revision": working_revision,
        "allowed_clauses": allowed_clauses,
        "allowed_clause_set": list(allowed_clauses),
        "allowed_schedules": allowed_schedules,
        "allowed_fields": allowed_fields,
        "allowed_structured_fields": allowed_fields,
        "acceptance_process_allowed": acceptance_allowed,
        "intellectual_property_allowed": intellectual_property_allowed,
        "termination_allowed": termination_allowed,
        "payment_trigger_allowed": trigger_authorised,
        "allowed_payment_trigger_clauses": allowed_trigger_clauses,
        "allowed_payment_trigger_indices": allowed_trigger_indices,
        "forbidden_clauses": _sort_numbers(forbidden_clauses),
        "forbidden_changes": forbidden,
        "locked_clauses": _sort_numbers(parent_locked),
        "answered_request_ids": [record["request_id"] for record in answers],
        "answered_question_ids": [record["question_id"] for record in answers],
        "answers": answers,
        "requests": answers,
        "finding_changes": finding_changes,
        "clarification_changes": clarification_changes,
        "changes": changes,
        "authorised_changes": changes,
        "findings": all_finding_records,
        "excluded_findings": excluded_findings,
        "unauthorised_findings": excluded_findings,
        "not_authorised_findings": excluded_findings,
        "authorised_finding_ids": authorised_finding_ids,
        "excluded_finding_ids": excluded_finding_ids,
        "ignored_requests": ignored,
        "ignored_request_reasons": {
            item["request_id"]: item["reasons"] for item in ignored
        },
    }


#: Convenience alias for callers that treat the plan as the shared instruction input.
build_targeted_change_plan = build_change_plan


def build_change_plan_for_run(
    run_id: str,
    *,
    working_revision: int = 1,
    request_ids: Sequence[str] | None = None,
    clarification_store: Any | None = None,
    run_store: Any | None = None,
    findings: Sequence[Mapping[str, Any]] | None = None,
    parent_document: Mapping[str, Any] | None = None,
    audit: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Load the stored answers and working revision, then build the plan (no network, no model call)."""
    from .clarification_workflow import ClarificationStore

    store = clarification_store
    close_store = False
    if store is None:
        store = ClarificationStore()
        close_store = True
    try:
        requests = store.list_requests(run_id)
    finally:
        if close_store:
            store.close()
    if request_ids is not None:
        wanted = {str(item) for item in request_ids}
        requests = [request for request in requests if request.request_id in wanted]

    if parent_document is None or audit is None:
        if run_store is None:
            from ..config import get_settings

            run_store = get_settings().run_store
        row = run_store.get_revision(run_id, int(working_revision))
        if row is not None:
            parent_document = parent_document if parent_document is not None else row.document
            audit = audit if audit is not None else row.audit_report
    return build_change_plan(
        run_id=run_id,
        working_revision=working_revision,
        requests=requests,
        findings=list(findings if findings is not None else (audit or {}).get("findings") or []),
        parent_document=parent_document,
    )


def render_change_instruction(plan: Mapping[str, Any]) -> str:
    """Render the shared Legal instruction: only the authorised targeted edits, with explicit prohibitions."""
    allowed_clauses = ", ".join(plan.get("allowed_clauses") or []) or "(none)"
    allowed_fields = ", ".join(plan.get("allowed_fields") or []) or "(none)"
    forbidden = list(plan.get("forbidden_changes") or [])
    lines = [
        "## Authoritative targeted change instruction (Phase 5.6A)",
        "",
        "Make ONLY the targeted edits authorised below. Return a RepairProposal (structured edits), not a",
        "regenerated SOWDocument. Every edit must cite the authorised finding id or change id, target only one",
        "of the allowed clauses/fields, and quote the exact original text that changes. Do not paraphrase or",
        "extend the customer's answers.",
        "",
        f"- Run: {plan.get('run_id', '')}",
        f"- Working revision: {plan.get('working_revision', '')}",
        f"- Allowed clauses: {allowed_clauses}",
        f"- Allowed structured fields: {allowed_fields}",
        f"- Acceptance process change allowed: {bool(plan.get('acceptance_process_allowed'))}",
        f"- Payment trigger change allowed: {bool(plan.get('payment_trigger_allowed'))}",
    ]
    indices = plan.get("allowed_payment_trigger_indices")
    if indices is not None:
        lines.append(
            "- Allowed payment-trigger target ids: "
            + (", ".join(f"payment_schedule[{index}].trigger" for index in indices) or "(none)")
        )
    lines += ["", "### Authorised changes"]
    for change in plan.get("changes") or []:
        label = change.get("finding_id") or change.get("change_id") or "change"
        lines.append(
            f"- {label} (source location: {change.get('source_location', '')}; kind: {change.get('kind', '')})"
        )
        lines.append(f"  Allowed clauses: {', '.join(change.get('allowed_clauses') or []) or '(none)'}")
        if change.get("allowed_fields"):
            lines.append(f"  Allowed structured fields: {', '.join(change['allowed_fields'])}")
        if change.get("unauthorised_location_clauses"):
            lines.append(
                "  Unauthorised clauses in this location (must not change): "
                + ", ".join(change["unauthorised_location_clauses"])
            )
        lines.append(f"  Basis: {str(change.get('basis') or '').strip()}")
        question_ids = change.get("linked_question_ids") or []
        if question_ids:
            lines.append(f"  Linked answered question(s): {', '.join(question_ids)}")
        excerpt = str(change.get("answer_excerpt") or "").strip()
        if excerpt:
            lines.append(f"  Customer answer excerpt: {excerpt[:400]}")
        reference = change.get("answer_reference") or {}
        if reference:
            lines.append(
                f"  Answer reference: {reference.get('question_id')} "
                f"(source revision {reference.get('source_revision')}, sha256 {reference.get('answer_sha256')})"
            )

    excluded = list(plan.get("excluded_findings") or plan.get("unauthorised_findings") or [])
    lines += ["", "### Findings NOT authorised for commercial change"]
    if not excluded:
        lines.append("- (none)")
    for finding in excluded:
        lines.append(
            f"- {finding.get('finding_id')} at {finding.get('source_location', '')}: "
            "do NOT make a commercial change for this finding."
        )
        for reason in finding.get("reasons") or []:
            lines.append(f"  Reason: {reason}")
        if finding.get("non_commercial_fix_allowed"):
            clauses = ", ".join(finding.get("non_commercial_fix_clauses") or [])
            lines.append(
                f"  A non-commercial fix is permitted ONLY in clause(s) {clauses} and only if it does not change "
                "any commercial term. If the fix would touch a commercial clause or a locked clause, leave it open."
            )
        else:
            lines.append(
                "  No non-commercial fix is authorised either: the location is explicitly forbidden/locked; "
                "leave it open for a human."
            )

    lines += ["", "### Forbidden changes (never make)"]
    lines += [f"- {item}" for item in forbidden]
    lines += ["", "### Locked clauses"]
    locked = plan.get("locked_clauses") or []
    lines.append("- " + (", ".join(locked) if locked else "(none)"))
    lines += [
        "",
        "For structured fields use the exact target ids: `acceptance_process`, "
        "`intellectual_property`, `termination` and, when allowed, `payment_schedule[<index>].trigger` "
        "(zero-based index). For clause edits use the base clause number from Allowed clauses. Any other "
        "target id is rejected before the audit.",
    ]
    return "\n".join(lines)


def _as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, Mapping):
        return dict(value)
    dump = getattr(value, "model_dump", None)
    if callable(dump):
        return dict(dump(mode="json"))
    return {}


def _clause_map(document: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(clause.get("number")): dict(clause)
        for clause in (document.get("clauses") or [])
        if isinstance(clause, Mapping) and clause.get("number") is not None
    }


def _clause_list(document: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [
        dict(clause)
        for clause in (document.get("clauses") or [])
        if isinstance(clause, Mapping)
    ]


def _allowed_clause_set(plan: Mapping[str, Any]) -> set[str]:
    return {str(item) for item in (plan.get("allowed_clauses") or plan.get("allowed_clause_set") or [])}


def _forbidden_clause_set(plan: Mapping[str, Any]) -> set[str]:
    explicit = {str(item) for item in (plan.get("forbidden_clauses") or [])}
    # Phase 5.8C plans can authorise narrowly-scoped technical targets in clauses 15/22.  The base plans keep
    # the unconditional guard; a plan that carries technical targets must state its full forbidden set
    # explicitly, which build_phase58_change_plan does (clause 1 only).
    if plan.get("technical_targets"):
        return explicit
    return explicit | FORBIDDEN_CLAUSE_SET


def _allowed_field_set(plan: Mapping[str, Any]) -> set[str]:
    return {
        str(item)
        for item in (plan.get("allowed_fields") or plan.get("allowed_structured_fields") or [])
    }


def _acceptance_process_allowed(plan: Mapping[str, Any], allowed_clauses: set[str]) -> bool:
    if "acceptance_process_allowed" in plan:
        return bool(plan.get("acceptance_process_allowed"))
    return ACCEPTANCE_PROCESS_FIELD in _allowed_field_set(plan) or "6" in allowed_clauses


def _structured_field_allowed(plan: Mapping[str, Any], allowed_clauses: set[str], field: str) -> bool:
    flag = f"{field}_allowed"
    if flag in plan:
        return bool(plan.get(flag))
    if field in _allowed_field_set(plan):
        return True
    return STRUCTURED_FIELD_CLAUSES.get(field, "") in allowed_clauses


def _trigger_change_allowed(plan: Mapping[str, Any], allowed_clauses: set[str]) -> bool:
    if "payment_trigger_allowed" in plan:
        if not bool(plan.get("payment_trigger_allowed")):
            return False
    elif PAYMENT_TRIGGER_FIELD not in _allowed_field_set(plan):
        return False
    return True


def _allowed_trigger_clause_set(plan: Mapping[str, Any], allowed_clauses: set[str]) -> set[str]:
    declared = {str(item) for item in (plan.get("allowed_payment_trigger_clauses") or [])}
    if declared:
        return declared
    from_plan = allowed_clauses & PAYMENT_TRIGGER_CLAUSES
    return from_plan or set(PAYMENT_TRIGGER_CLAUSES)


def _allowed_trigger_indices(plan: Mapping[str, Any]) -> set[int] | None:
    raw = plan.get("allowed_payment_trigger_indices")
    if raw is None:
        return None
    indices: set[int] = set()
    for item in raw:
        try:
            indices.add(int(item))
        except (TypeError, ValueError):
            continue
    return indices


def _trigger_index_allowed(
    index: int,
    parent_item: Mapping[str, Any],
    *,
    trigger_allowed: bool,
    allowed_trigger_clauses: set[str],
    allowed_indices: set[int] | None,
) -> bool:
    if not trigger_allowed:
        return False
    if allowed_indices is not None and index not in allowed_indices:
        return False
    refs = trigger_clause_refs(str(parent_item.get("trigger") or ""))
    return bool(refs & allowed_trigger_clauses)


def _clause_changed(before: Mapping[str, Any], after: Mapping[str, Any]) -> bool:
    return dict(before) != dict(after)


def _text_and_commercial_payload(clause: Mapping[str, Any]) -> dict[str, Any]:
    """Everything about a clause except its citation-reference list.

    Citation-reference permission is deliberately separate from text-change permission (Phase 5.7, P0.3): a
    verified citation id may be added/fixed even in a commercial clause whose body is protected from edits, but
    only when every non-citation field (number, heading, body, lock flag, jurisdiction tags) is identical to the
    parent.
    """
    return {key: value for key, value in dict(clause).items() if key != "citations"}


def _citation_only_change(before: Mapping[str, Any], after: Mapping[str, Any]) -> bool:
    if _text_and_commercial_payload(before) != _text_and_commercial_payload(after):
        return False
    return list(before.get("citations") or []) != list(after.get("citations") or [])


def _normalised_text(value: object) -> str:
    return " ".join(str(value or "").split()).casefold()


def _protected_pro_rata_reasons(
    parent: Mapping[str, Any], candidate: Mapping[str, Any]
) -> list[str]:
    """Clause 23's pro-rata calculation methodology and convenience notice are protected terms.

    The 8th customer decision authorises the rights/payment consequences of a pro-rata termination payment,
    but expressly keeps the existing pro-rata calculation methodology and payment structure unchanged.
    """
    def clause_body(document: Mapping[str, Any], number: str) -> str:
        return str(_clause_map(document).get(number, {}).get("body") or "")

    parent_body = clause_body(parent, "23")
    candidate_body = clause_body(candidate, "23")
    if not parent_body:
        return []
    reasons: list[str] = []
    parent_normalised = _normalised_text(parent_body)
    candidate_normalised = _normalised_text(candidate_body)
    # Keep the calculation's substance fixed without freezing harmless rewording: the basis (story points
    # meeting Acceptance Criteria / total story points) and the fee multiplication must still be present.
    methodology_terms: tuple[tuple[str, tuple[str, ...]], ...] = (
        ("pro-rata basis", ("pro-rata", "pro rata")),
        ("story-point basis", ("story points",)),
        ("acceptance-criteria condition", ("acceptance criteria",)),
        ("total-story-point denominator", ("total story points",)),
        ("fee calculation", ("divided by", "multiplied by", "multiplying")),
        ("milestone fee", ("milestone's fee", "milestone fee")),
    )
    for label, phrases in methodology_terms:
        if any(phrase in parent_normalised for phrase in phrases) and not any(
            phrase in candidate_normalised for phrase in phrases
        ):
            reasons.append(f"the pro-rata calculation methodology ({label}) in clause 23 was changed")
    if "15 business days" in parent_normalised and "15 business days" not in candidate_normalised:
        reasons.append("the 15-Business-Day termination-for-convenience notice in clause 23 was changed")
    return reasons


def _citation_change_reasons(
    number: str,
    before: Mapping[str, Any],
    after: Mapping[str, Any],
    candidate_document: Mapping[str, Any],
    evidence: str,
) -> list[str]:
    """Validate a citation-only clause change: approved corpus + substantive support, otherwise reject.

    The grounding formula and the support criteria are the caller's existing ones (``validate_citation_edit``);
    this function only decides whether the citation-reference permission applies.
    """
    reasons: list[str] = []
    citations = [str(item) for item in (after.get("citations") or [])]
    if not citations:
        return ["citation-only change would remove every citation"]
    known = {str(item) for item in (candidate_document.get("retrieved_evidence_ids") or [])}
    unknown = [item for item in citations if item not in known]
    if unknown:
        reasons.append("source id(s) not in the retrieved approved corpus: " + ", ".join(unknown))
    if not str(evidence or "").strip():
        reasons.append("no evidence block was supplied to verify the citation support")
        return reasons
    from .citations import CitationEdit, parse_evidence, validate_citation_edit

    sources = parse_evidence(evidence)
    verdict = validate_citation_edit(
        dict(candidate_document),
        CitationEdit(
            finding_id=f"citation-clause-{number}",
            target_clause_id=number,
            claim_text=str(after.get("body") or ""),
            source_ids=tuple(citations),
            support_text="",
        ),
        sources,
    )
    if not verdict.verified:
        reasons.append(verdict.reason)
    return reasons


def _payment_item_other_fields_changed(before: Mapping[str, Any], after: Mapping[str, Any]) -> list[str]:
    keys = (set(before) | set(after)) - {"trigger"}
    return sorted(key for key in keys if before.get(key) != after.get(key))


def validate_targeted_changes(
    parent_doc: Mapping[str, Any],
    candidate_doc: Mapping[str, Any],
    plan: Mapping[str, Any],
    *,
    evidence: str = "",
) -> dict[str, Any]:
    """Validate a candidate against the authoritative plan.

    Changed clauses may be inside ``allowed_clauses`` or purely non-commercial clauses (never locked or clauses
    1/15/22).  ``payment_schedule`` may differ only in ``trigger`` for allowed payment-trigger entries; the count,
    names, order, amounts, percentages and every other field must be byte-identical.  Price, currency and locked
    clauses must be unchanged.
    """
    parent = _as_dict(parent_doc)
    candidate = _as_dict(candidate_doc)
    reasons: list[str] = []
    unauthorised: list[dict[str, Any]] = []
    allowed_clauses = _allowed_clause_set(plan)
    forbidden_clauses = _forbidden_clause_set(plan)
    allowed_schedules = {str(item) for item in (plan.get("allowed_schedules") or [])}
    technical_schedule_targets = {
        str(item) for item in (plan.get("technical_schedule_targets") or [])
    }
    allowed_document_fields = _ALLOWED_DOCUMENT_FIELDS | {
        str(item) for item in (plan.get("allowed_document_fields") or [])
    }
    acceptance_allowed = _acceptance_process_allowed(plan, allowed_clauses)
    trigger_allowed = _trigger_change_allowed(plan, allowed_clauses)
    allowed_trigger_clauses = _allowed_trigger_clause_set(plan, allowed_clauses)
    allowed_trigger_indices = _allowed_trigger_indices(plan)

    def add(kind: str, reason: str, **details: Any) -> None:
        item = {"kind": kind, "reason": reason, **details}
        unauthorised.append(item)
        reasons.append(reason)

    total_intact = total_value_intact(parent, candidate)
    if not total_intact:
        add("price_changed", "total_value_usd changed; the price must never change", field="total_value_usd")

    currency_intact = parent.get("currency", "<absent>") == candidate.get("currency", "<absent>")
    if not currency_intact:
        add("currency_changed", "currency changed; the contract currency must never change", field="currency")

    parent_clauses = _clause_map(parent)
    candidate_clauses = _clause_map(candidate)
    parent_order = [str(clause.get("number")) for clause in _clause_list(parent)]
    candidate_order = [str(clause.get("number")) for clause in _clause_list(candidate)]
    if parent_order != candidate_order:
        added = _sort_numbers(set(candidate_clauses) - set(parent_clauses))
        removed = _sort_numbers(set(parent_clauses) - set(candidate_clauses))
        if added:
            add("clause_added", "clause(s) added: " + ", ".join(added), clauses=added)
        if removed:
            add("clause_removed", "clause(s) removed: " + ", ".join(removed), clauses=removed)
        if not added and not removed:
            add("clause_order_changed", "clause order changed; targeted edits preserve clause order")

    parent_commercial = commercial_clauses(parent)
    candidate_commercial = commercial_clauses(candidate)
    changed_clauses: list[str] = []
    changed_commercial: list[str] = []
    non_commercial_changes: list[str] = []
    locked_changed: list[str] = []
    citation_only_changes: list[str] = []
    invalid_citation_changes: list[str] = []
    for number in _sort_numbers(set(parent_clauses) | set(candidate_clauses)):
        before = parent_clauses.get(number)
        after = candidate_clauses.get(number)
        if before is None or after is None:
            continue
        if not _clause_changed(before, after):
            continue
        if before.get("locked") or after.get("locked"):
            changed_clauses.append(number)
            locked_changed.append(number)
            add("locked_clause_changed", f"locked clause {number} changed", clause=number)
            continue
        if _citation_only_change(before, after):
            citation_reasons = _citation_change_reasons(number, before, after, candidate, evidence)
            if citation_reasons:
                invalid_citation_changes.append(number)
                for reason in citation_reasons:
                    add(
                        "invalid_citation_reference",
                        f"clause {number} citation change is not permitted: {reason}",
                        clause=number,
                    )
            else:
                citation_only_changes.append(number)
            continue
        changed_clauses.append(number)
        if number in forbidden_clauses:
            add(
                "forbidden_clause_changed",
                f"clause {number} is explicitly forbidden in this phase and must not change",
                clause=number,
            )
            continue
        if number in allowed_clauses:
            continue
        before_topics = parent_commercial.get(number, set())
        after_topics = candidate_commercial.get(number, set())
        if not before_topics and not after_topics:
            non_commercial_changes.append(number)
            continue
        changed_commercial.append(number)
        add(
            "unauthorised_commercial_clause_changed",
            f"commercial clause {number} changed without a matching stored customer answer",
            clause=number,
        )

    # Price/payment amounts may also live in changed commercial clause bodies, but the structured payment
    # schedule is checked deterministically below; clause text is only allowed to change for authorised clauses.
    payment_schedule_changed = False
    payment_trigger_changes: list[int] = []
    payment_trigger_unauthorised: list[int] = []
    parent_payments = list(parent.get("payment_schedule") or [])
    candidate_payments = list(candidate.get("payment_schedule") or [])
    if len(parent_payments) != len(candidate_payments):
        payment_schedule_changed = True
        add(
            "payment_schedule_count_changed",
            f"payment schedule count (number of payments) changed: {len(parent_payments)} -> {len(candidate_payments)}",
            parent_count=len(parent_payments),
            candidate_count=len(candidate_payments),
        )
    else:
        for index, (before, after) in enumerate(zip(parent_payments, candidate_payments, strict=True)):
            if not isinstance(before, Mapping) or not isinstance(after, Mapping):
                if before != after:
                    payment_schedule_changed = True
                    add("payment_schedule_item_changed", f"payment schedule item {index} changed", index=index)
                continue
            if before == after:
                continue
            payment_schedule_changed = True
            changed_fields = _payment_item_other_fields_changed(before, after)
            if changed_fields:
                add(
                    "payment_schedule_field_changed",
                    f"payment schedule item {index} changed {', '.join(changed_fields)}; "
                    "amount, percentage, name, order, currency and all fields except trigger must not change",
                    index=index,
                    fields=changed_fields,
                )
            if before.get("trigger") != after.get("trigger"):
                if _trigger_index_allowed(
                    index,
                    before,
                    trigger_allowed=trigger_allowed,
                    allowed_trigger_clauses=allowed_trigger_clauses,
                    allowed_indices=allowed_trigger_indices,
                ):
                    payment_trigger_changes.append(index)
                else:
                    payment_trigger_unauthorised.append(index)
                    add(
                        "unauthorised_payment_trigger_changed",
                        f"payment trigger {index} changed but is not authorised/tied to clauses 3, 4 or 6 "
                        "by an answered question",
                        index=index,
                    )

    acceptance_process_intact = parent.get("acceptance_process") == candidate.get("acceptance_process")
    acceptance_process_authorised = False
    if not acceptance_process_intact:
        if acceptance_allowed:
            acceptance_process_authorised = True
        else:
            add(
                "unauthorised_acceptance_process_changed",
                "acceptance_process changed without an answered acceptance question (Clause 6)",
                field="acceptance_process",
            )

    structured_authorisation: dict[str, dict[str, bool]] = {}
    for field in (INTELLECTUAL_PROPERTY_FIELD, TERMINATION_FIELD):
        intact = parent.get(field, "<absent>") == candidate.get(field, "<absent>")
        authorised = False
        if not intact:
            if _structured_field_allowed(plan, allowed_clauses, field):
                authorised = True
            else:
                clause = STRUCTURED_FIELD_CLAUSES[field]
                add(
                    f"unauthorised_{field}_changed",
                    f"{field} changed without an answered clause {clause} question",
                    field=field,
                )
        structured_authorisation[field] = {
            "intact": bool(intact),
            "authorised": bool(authorised),
        }

    pro_rata_reasons = _protected_pro_rata_reasons(parent, candidate)
    for reason in pro_rata_reasons:
        add("protected_pro_rata_methodology_changed", reason, field="clause 23")

    # Schedules: only the schedules named by an answered question may change; all others stay byte-identical.
    parent_schedules = list(parent.get("schedules") or [])
    candidate_schedules = list(candidate.get("schedules") or [])
    changed_schedules: list[str] = []
    if len(parent_schedules) != len(candidate_schedules):
        add(
            "schedule_count_changed",
            f"schedule count changed: {len(parent_schedules)} -> {len(candidate_schedules)}",
        )
    else:
        for index, (before, after) in enumerate(zip(parent_schedules, candidate_schedules, strict=True)):
            if before == after:
                continue
            if not isinstance(before, Mapping) or not isinstance(after, Mapping):
                add("schedule_changed", f"schedule item {index} changed", index=index)
                continue
            before_id = str(before.get("schedule") or index + 1)
            after_id = str(after.get("schedule") or index + 1)
            if before_id != after_id:
                add(
                    "schedule_identity_changed",
                    f"schedule identity/order changed at index {index}: {before_id} -> {after_id}",
                    index=index,
                )
                continue
            if before_id not in allowed_schedules:
                add(
                    "unauthorised_schedule_changed",
                    f"schedule {before_id} changed without a matching stored customer answer",
                    schedule=before_id,
                )
            elif before_id in technical_schedule_targets and _technical_schedule_core_intact(before, after):
                # Phase 5.8C: a technical target may add a confirmation/legal-review marker to a cap schedule
                # only when every number and every protected value stayed byte-identical.
                changed_schedules.append(before_id)
            elif _schedule_is_price_or_payment_bearing(before) or _schedule_is_price_or_payment_bearing(after):
                add(
                    "protected_schedule_changed",
                    f"schedule {before_id} contains price/payment/milestone/cap terms and must never change",
                    schedule=before_id,
                )
            else:
                changed_schedules.append(before_id)

    # Any other top-level field is outside the targeted change surface.
    for field in sorted(
        (set(parent) | set(candidate)) - allowed_document_fields - _IGNORED_DOCUMENT_FIELDS
    ):
        if parent.get(field) != candidate.get(field):
            add(
                "unauthorised_document_field_changed",
                f"document field {field!r} changed; targeted revision may only change authorised clauses, "
                "acceptance_process, allowed payment triggers and allowed schedules",
                field=field,
            )

    changed_commercial_from_report: list[str] = []
    report = commercial_terms_report(parent, candidate)
    changed_commercial_from_report = [
        str(item.get("clause")) for item in report.get("changed_commercial_clauses") or []
    ]
    ok = not unauthorised
    return {
        "ok": ok,
        "authorised": ok,
        "unauthorised_changes": unauthorised,
        "unauthorised": unauthorised,
        "reasons": reasons,
        "allowed_clauses": _sort_numbers(allowed_clauses),
        "allowed_schedules": _sort_numbers(allowed_schedules),
        "forbidden_clauses": _sort_numbers(forbidden_clauses),
        "changed_clauses": _sort_numbers(changed_clauses),
        "changed_commercial_clauses": _sort_numbers(
            set(changed_commercial) | set(changed_commercial_from_report)
        ),
        "changed_non_commercial_clauses": _sort_numbers(non_commercial_changes),
        "changed_locked_clauses": _sort_numbers(locked_changed),
        "citation_only_changes": _sort_numbers(citation_only_changes),
        "invalid_citation_changes": _sort_numbers(invalid_citation_changes),
        "payment_schedule_changed": payment_schedule_changed,
        "payment_schedule_intact": not payment_schedule_changed,
        "payment_trigger_changes": payment_trigger_changes,
        "payment_trigger_changes_unauthorised": payment_trigger_unauthorised,
        "payment_schedule_trigger_changes_authorised": bool(
            payment_trigger_changes and not payment_trigger_unauthorised
        ),
        "acceptance_process_intact": acceptance_process_intact,
        "acceptance_process_authorised": acceptance_process_authorised,
        "intellectual_property_intact": structured_authorisation[INTELLECTUAL_PROPERTY_FIELD]["intact"],
        "intellectual_property_authorised": structured_authorisation[INTELLECTUAL_PROPERTY_FIELD]["authorised"],
        "termination_intact": structured_authorisation[TERMINATION_FIELD]["intact"],
        "termination_authorised": structured_authorisation[TERMINATION_FIELD]["authorised"],
        "protected_pro_rata_methodology_intact": not pro_rata_reasons,
        "protected_pro_rata_methodology_reasons": pro_rata_reasons,
        "changed_schedules": _sort_numbers(changed_schedules),
        "total_value_intact": total_intact,
        "currency_intact": currency_intact,
        "locked_status": report.get("locked_status"),
    }


__all__ = [
    "ACCEPTANCE_PROCESS_FIELD",
    "ACCEPTANCE_PROCESS_TARGET",
    "FORBIDDEN_CLAUSES",
    "INTELLECTUAL_PROPERTY_FIELD",
    "PAYMENT_TRIGGER_CLAUSES",
    "PAYMENT_TRIGGER_FIELD",
    "STRUCTURED_FIELD_CLAUSES",
    "TERMINATION_FIELD",
    "build_change_plan",
    "build_change_plan_for_run",
    "build_targeted_change_plan",
    "commercial_terms_intact_for_plan",
    "location_clause_refs",
    "location_schedule_refs",
    "parse_target_id",
    "render_change_instruction",
    "target_authorised",
    "trigger_clause_refs",
    "validate_targeted_changes",
]


_PAYMENT_TRIGGER_TARGET_RE = re.compile(
    r"^payment_schedule(?:\[(\d+)\]|\.(\d+))(?:\.trigger|\['trigger'\]|\[\"trigger\"\])$"
)


def parse_target_id(target_id: str) -> dict[str, Any] | None:
    """Interpret a RepairProposal target id as a clause or an authorised structured field."""
    text = str(target_id or "").strip()
    if not text:
        return None
    if text == ACCEPTANCE_PROCESS_TARGET:
        return {"kind": "acceptance_process", "target": text}
    if text in STRUCTURED_FIELD_TARGETS:
        return {"kind": text, "target": text}
    match = _PAYMENT_TRIGGER_TARGET_RE.match(text)
    if match:
        return {
            "kind": "payment_trigger",
            "target": text,
            "index": int(match.group(1) if match.group(1) is not None else match.group(2)),
        }
    if text.lower().startswith("payment_schedule"):
        return {"kind": "payment_schedule_other", "target": text}
    return {"kind": "clause", "target": text, "clause": text}


def target_authorised(
    plan: Mapping[str, Any], parent_doc: Mapping[str, Any], target_id: str
) -> tuple[bool, str]:
    """Whether a proposal target may be edited at all, checked before any paid model call."""
    parsed = parse_target_id(target_id)
    if parsed is None:
        return False, "empty target id"
    parent_doc = _as_dict(parent_doc)
    allowed_clauses = _allowed_clause_set(plan)
    forbidden_clauses = _forbidden_clause_set(plan)
    kind = parsed["kind"]
    if kind == "clause":
        clause_id = str(parsed["clause"])
        clauses = _clause_map(parent_doc)
        clause = clauses.get(clause_id)
        if clause is None:
            return False, f"target clause {clause_id} does not exist"
        if clause.get("locked"):
            return False, f"target clause {clause_id} is locked (protected term)"
        if clause_id in forbidden_clauses:
            return False, f"target clause {clause_id} is explicitly forbidden"
        if clause_id in allowed_clauses:
            return True, "ok"
        if not commercial_clauses(parent_doc).get(clause_id):
            return True, "ok (non-commercial clause)"
        return False, f"commercial clause {clause_id} is not authorised by the change plan"
    if kind == "acceptance_process":
        if _acceptance_process_allowed(plan, allowed_clauses):
            return True, "ok"
        return False, "acceptance_process is not authorised by an answered Clause 6 question"
    if kind in (INTELLECTUAL_PROPERTY_FIELD, TERMINATION_FIELD):
        if _structured_field_allowed(plan, allowed_clauses, kind):
            return True, "ok"
        clause = STRUCTURED_FIELD_CLAUSES[kind]
        return False, f"{kind} is not authorised by an answered clause {clause} question"
    if kind == "payment_trigger":
        if not _trigger_change_allowed(plan, allowed_clauses):
            return False, "payment trigger changes are not authorised"
        index = int(parsed["index"])
        payments = list(parent_doc.get("payment_schedule") or [])
        if index < 0 or index >= len(payments):
            return False, f"payment trigger index {index} does not exist"
        if not isinstance(payments[index], Mapping):
            return False, f"payment trigger index {index} is malformed"
        allowed_clauses = _allowed_clause_set(plan)
        if _trigger_index_allowed(
            index,
            payments[index],
            trigger_allowed=True,
            allowed_trigger_clauses=_allowed_trigger_clause_set(plan, allowed_clauses),
            allowed_indices=_allowed_trigger_indices(plan),
        ):
            return True, "ok"
        return False, f"payment trigger {index} is not tied to an allowed clause (3, 4 or 6)"
    return False, f"target {target_id!r} is not an authorised clause or structured field"


def commercial_terms_intact_for_plan(
    parent_doc: Mapping[str, Any],
    candidate_doc: Mapping[str, Any],
    plan: Mapping[str, Any],
    *,
    evidence: str = "",
) -> bool:
    """Candidate Acceptance's real commercial check, scoped to exactly the plan's authorisations.

    This deliberately uses :func:`commercial_terms_report` rather than trusting a boolean passed by the caller:
    price, locked clauses, payment schedule and acceptance must be intact or covered by the plan's structured-field
    authorisations, every changed commercial clause must be allowed, and no commercial contradiction may appear.
    """
    parent_doc = _as_dict(parent_doc)
    candidate_doc = _as_dict(candidate_doc)
    validation = validate_targeted_changes(parent_doc, candidate_doc, plan, evidence=evidence)
    commercial = commercial_terms_report(parent_doc, candidate_doc)
    allowed_clauses = {str(item) for item in (plan.get("allowed_clauses") or [])}
    commercial_clauses_ok = all(
        str(item.get("clause")) in allowed_clauses
        for item in commercial.get("changed_commercial_clauses") or []
    )
    return bool(
        validation.get("ok")
        and commercial.get("total_value_intact")
        and commercial.get("locked_status") != "changed"
        and not commercial.get("contradictions")
        and (
            commercial.get("payment_schedule_intact")
            or validation.get("payment_schedule_trigger_changes_authorised")
        )
        and (
            commercial.get("acceptance_process_intact")
            or validation.get("acceptance_process_authorised")
        )
        and commercial_clauses_ok
    )
