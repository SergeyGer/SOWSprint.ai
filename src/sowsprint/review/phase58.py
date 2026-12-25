"""Phase 5.8C prepared targeted fixes for the synthetic SOW scenario.

This module is deliberately offline: it turns the nine stored customer answers and the remaining Revision 4 audit
findings into a *prepared* plan for a future revision.  It never calls a model, never writes a revision and never
promotes a candidate.  Commercial figures stay protected; only the explicitly listed technical targets may touch
clauses 10, 15 and 22, and Schedule 5 may only receive confirmation markings.
"""

from __future__ import annotations

import copy
import hashlib
import re
from collections.abc import Mapping, Sequence
from typing import Any

from .change_plan import (
    build_change_plan_for_run,
    validate_targeted_changes,
)

PHASE58_RULES_VERSION = "5.8C-1"

#: Text that marks the unconfirmed liability limits without approving any figure.
LIABILITY_CONFIRMATION_MARKER = "TO BE CONFIRMED BY CLIENT"
LIABILITY_LEGAL_REVIEW_NOTE = (
    "The caps and the allocation between them are proposed limits only. Qualified legal counsel for the Customer "
    "must review them before signature; no liability figure is approved until the Customer confirms it in writing."
)
LIABILITY_PREAMBLE = (
    "NOTICE — UNCONFIRMED LIMITS: The liability caps in this Clause and in Schedule 5 are proposed limits only "
    "and are TO BE CONFIRMED BY CLIENT. They must be reviewed by qualified legal counsel for the Customer before "
    "signature and are not agreed operative terms until confirmed in writing. No amount in this Clause or "
    "Schedule 5 is approved by this revision.\n\n"
)

_AI_GATE_MARKER = (
    "until the Customer Compliance Lead, with qualified legal counsel, confirms in writing that all applicable "
    "mandatory conditions have been met and all legally required pre-deployment gaps are closed, regardless of "
    "whether they are assigned to the Customer or the Vendor. A documented determination of applicable obligations "
    "and of the parties responsible for remediation and approval is required before enablement."
)
_AI_GATE_PARENT = (
    "until the Customer Compliance Lead confirms in writing that all gaps assigned to the Customer are closed."
)
_DELETION_PARENT = "return or delete all Personal Data within 30 days and certify"
_DELETION_FIX = (
    "return or delete all Personal Data within 30 days and delete any existing copies after return or deletion, "
    "and certify"
)
_SUBPROCESSOR_FIX = (
    " The Vendor shall impose on each sub-processor obligations equivalent to those in this Clause and shall not "
    "engage any sub-processor before the Customer has authorised an initial sub-processor list. The identities, "
    "locations and authorities of that initial list are TO BE CONFIRMED BY CLIENT and must be reviewed by "
    "qualified legal counsel before any sub-processor handles Personal Data."
)
_SUBPROCESSOR_SCHEDULE_FIX = (
    "The initial authorised sub-processor list is TO BE CONFIRMED BY CLIENT before any sub-processor handles "
    "Personal Data. No sub-processor names, locations or authorities are stated in this prepared revision; the "
    "list must be reviewed by qualified legal counsel. Each engaged sub-processor must be bound by obligations "
    "equivalent to Article 28 GDPR and this Clause 10."
)

_CITATION_ID = re.compile(r"\b[0-9a-f]{12}\b")
_ORG_NAME = re.compile(
    r"\b(?:[A-Z][A-Za-z0-9&.\-]*\s+){0,3}"
    r"(?:GmbH|Ltd\.?|Limited|Inc\.?|LLC|B\.V\.|N\.V\.|S\.A\.|AG|PLC)\b"
)
_EMAIL = re.compile(r"[\w.+-]+@[\w.-]+")
_URL = re.compile(r"https?://", re.IGNORECASE)
_NUMERIC_TOKEN = re.compile(r"\d[\d,]*(?:\.\d+)?")
_COMMERCIAL_FIGURE = re.compile(
    r"(?:EUR|USD|GBP|CHF)\s*\d[\d,]*(?:\.\d+)?|\d+(?:\.\d+)?\s*%", re.IGNORECASE
)
_NO_CITATION_CLAIM = re.compile(
    r"Clause\s+(\d+)[^.]{0,90}?(?:has no citation|no citation)", re.IGNORECASE
)
_CITES_LIST = re.compile(r"(Clause\s+(\d+)\s*\(cites\s+)([^)]*)(\))", re.IGNORECASE)


def _clauses(document: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(clause.get("number")): dict(clause)
        for clause in document.get("clauses") or []
        if isinstance(clause, Mapping)
    }


def _schedules(document: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(schedule.get("schedule")): dict(schedule)
        for schedule in document.get("schedules") or []
        if isinstance(schedule, Mapping)
    }


def _text(document: Mapping[str, Any]) -> str:
    parts: list[str] = []
    for clause in document.get("clauses") or []:
        if isinstance(clause, Mapping):
            parts.append(str(clause.get("body") or ""))
    for schedule in document.get("schedules") or []:
        if isinstance(schedule, Mapping):
            parts.append(" ".join(str(value) for value in schedule.values()))
    return " ".join(parts)


def _strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, Mapping):
        return [text for nested in value.values() for text in _strings(nested)]
    if isinstance(value, (list, tuple)):
        return [text for item in value for text in _strings(item)]
    return []


def compliance_notes_consistent(document: Mapping[str, Any]) -> list[str]:
    """Return the ways the compliance notes contradict the document's actual citations.

    The notes may cite only ids that are actually retrieved or cited, and may not say a clause "has no citation"
    when that clause's citation list is non-empty.  This is the deterministic part of "auto-sync with actually
    found sources"; it does not judge the quality of a cited passage.
    """
    issues: list[str] = []
    clauses = _clauses(document)
    known = {str(item) for item in (document.get("retrieved_evidence_ids") or [])}
    for clause in clauses.values():
        known.update(str(item) for item in (clause.get("citations") or []))
    notes = [str(note) for note in (document.get("compliance_notes") or [])]
    for index, note in enumerate(notes):
        for citation in _CITATION_ID.findall(note):
            if citation not in known:
                issues.append(f"compliance note {index} cites unknown source id {citation}")
        for match in _NO_CITATION_CLAIM.finditer(note):
            number = match.group(1)
            clause = clauses.get(number)
            if clause is not None and clause.get("citations"):
                issues.append(
                    f"compliance note {index} says Clause {number} has no citation, but it cites "
                    + ", ".join(str(item) for item in clause.get("citations") or [])
                )
    return issues


def sync_compliance_notes(document: Mapping[str, Any]) -> list[str]:
    """Update the known citation claims in the compliance notes from the document's actual citations.

    Only statements already present are corrected: clauses that have citations get those ids in a ``(cites …)``
    list, and a false "Clause N has no citation" sentence is replaced by an acknowledgement of the citations and
    the remaining evidence gap.  No new substantive claim is invented.
    """
    clauses = _clauses(document)
    updated: list[str] = []
    for note in document.get("compliance_notes") or []:
        value = str(note)

        def replace_cites(match: re.Match[str]) -> str:
            number = match.group(2)
            clause = clauses.get(number)
            citations = [str(item) for item in (clause or {}).get("citations") or []]
            if not citations:
                return match.group(0)
            return f"{match.group(1)}{', '.join(citations)}{match.group(4)}"

        value = _CITES_LIST.sub(replace_cites, value)

        def replace_gap(match: re.Match[str]) -> str:
            number = match.group(1)
            clause = clauses.get(number)
            citations = [str(item) for item in (clause or {}).get("citations") or []]
            if not citations:
                return match.group(0)
            return (
                f"Clause {number} cites {', '.join(citations)}; the cited passage does not cover every topic "
                "listed in this note."
            )

        value = _NO_CITATION_CLAIM.sub(replace_gap, value)
        # "because the corpus returned no ... passage" is only a justification for the removed false claim.
        if "Clause" in value and "cites" in value:
            value = re.sub(
                r"Clause (\d+) cites ([0-9a-f, ]+); the cited passage.*?\."
                r"\s*Retrieval needs to cover",
                r"Clause \1 cites \2; the cited passage does not cover every topic listed here. "
                r"Retrieval needs to cover",
                value,
            )
        updated.append(value)
    return updated


def _masked_body(body: str, segments: Sequence[tuple[str, str]]) -> str:
    """Replace each allowed segment (from start marker to start of end marker) with a fixed placeholder."""
    result = body
    for start, end in segments:
        begin = result.find(start)
        if begin < 0:
            continue
        finish = result.find(end, begin + len(start))
        if finish < 0:
            continue
        result = result[:begin] + "<TECHNICAL_TARGET>" + result[finish:]
    return result


def _segment(body: str, start: str, end: str) -> str:
    begin = body.find(start)
    if begin < 0:
        return ""
    finish = body.find(end, begin + len(start))
    return body[begin:finish] if finish >= 0 else body[begin:]


def _org_names(text: str) -> set[str]:
    return set(_ORG_NAME.findall(text))


def _technical_findings(findings: Sequence[Mapping[str, Any]]) -> dict[str, list[str]]:
    """Link each prepared target to the saved findings it addresses, by location."""
    mapping: dict[str, list[str]] = {
        "P58-01": [],
        "P58-02": [],
        "P58-03": [],
        "P58-04": [],
        "P58-05": [],
        "P58-06": [],
        "P58-07": [],
    }
    for index, finding in enumerate(findings, start=1):
        finding_id = str(finding.get("finding_id") or finding.get("id") or f"F-{index}")
        location = str(finding.get("location") or "").strip()
        description = str(finding.get("description") or "").lower()
        if "compliance notes" in location.lower():
            mapping["P58-07"].append(finding_id)
        elif location == "4" or location.startswith("4."):
            mapping["P58-01"].append(finding_id)
        elif location == "15" or location.startswith("15."):
            mapping["P58-05"].append(finding_id)
        elif location == "22" or "schedule 5" in location.lower() or location.startswith("22"):
            mapping["P58-06"].append(finding_id)
        elif location == "14" or location.startswith("14."):
            mapping["P58-04"].append(finding_id)
        elif location == "10" and ("return" in description or "copies" in description):
            mapping["P58-02"].append(finding_id)
        elif location.startswith("10") and ("sub-processor" in description or "subprocessor" in description):
            mapping["P58-03"].append(finding_id)
    return mapping


def _technical_targets(findings: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    finding_map = _technical_findings(findings)
    return [
        {
            "target_id": "P58-01",
            "purpose": "Clause 4 — apply the clarification of the long-stop and payment trigger",
            "allowed_clauses": ["4"],
            "allowed_schedules": [],
            "allowed_fields": ["payment_schedule[*].trigger"],
            "allowed_document_fields": [],
            "basis": {
                "question_id": "clar-0ebadc4b9000ef47",
                "confirms_decision": "clar-cc97f81c4a5bbb0d",
                "kind": "clarification_of_existing_decision",
            },
            "source_ids": [],
            "finding_ids": finding_map["P58-01"],
            "deterministic": False,
            "needs_llm": True,
            "human_confirmation_required": False,
            "status": "prepared_not_applied",
            "instruction": (
                "Apply the stored clarification verbatim: the long-stop applies to each unavailable or unmeasurable "
                "success metric, including adoption, whether or not close_completed_at was recorded. Keep the "
                "existing long-stop at the 20th Business Day, the 5-Business-Day reporting window, the EUR 6,000 "
                "report payment and every payment rule for Customer, Vendor, shared and external causes unchanged. "
                "Align Clause 4 and the corresponding payment trigger; do not change any percentage, amount, "
                "milestone fee, currency or contract value."
            ),
            "constraints": [
                "No change to the EUR 6,000 amount, the 20-Business-Day long-stop or the 5-Business-Day window.",
                "No change to 40% / 150-of-200 targets or to any payment percentage.",
                "Only Clause 4 and its payment trigger may change for this target.",
            ],
        },
        {
            "target_id": "P58-02",
            "purpose": "Clause 10 — align return/deletion with the approved source",
            "allowed_clauses": ["10"],
            "allowed_schedules": [],
            "allowed_fields": [],
            "allowed_document_fields": [],
            "basis": {"finding_ids": finding_map["P58-02"], "source_ids": ["7f7fa2b892b1"]},
            "source_ids": ["7f7fa2b892b1"],
            "finding_ids": finding_map["P58-02"],
            "deterministic": True,
            "needs_llm": False,
            "human_confirmation_required": False,
            "status": "prepared_not_applied",
            "instruction": (
                "Require deletion of existing Personal Data copies after return or deletion, subject only to the "
                "existing Union or Member State law retention exception, and retain the written-certification "
                "requirement. Do not relax any other Clause 10 obligation."
            ),
            "constraints": [
                "Only Clause 10.2(g) may change for this target.",
                "The legal-retention exception and written-certification requirement must remain.",
            ],
        },
        {
            "target_id": "P58-03",
            "purpose": "Clauses 10 and Schedule 3 — sub-processor obligations without invented names or authorities",
            "allowed_clauses": ["10"],
            "allowed_schedules": ["3"],
            "allowed_fields": [],
            "allowed_document_fields": [],
            "basis": {
                "finding_ids": finding_map["P58-03"],
                "source_ids": ["7f7fa2b892b1", "881f0c3b186b"],
            },
            "source_ids": ["7f7fa2b892b1", "881f0c3b186b"],
            "finding_ids": finding_map["P58-03"],
            "deterministic": False,
            "needs_llm": True,
            "human_confirmation_required": True,
            "status": "prepared_not_applied",
            "instruction": (
                "Add an express Article 28(4) flow-down obligation binding every sub-processor to obligations "
                "equivalent to Clause 10, and require an authorised initial sub-processor list before any "
                "sub-processor handles Personal Data. Do not invent names, locations, authorities, contracts or "
                "DPA references: mark the initial list TO BE CONFIRMED BY CLIENT for qualified-counsel review."
            ),
            "constraints": [
                "No names, locations, authorities or DPA references may be invented.",
                "Schedule 3's sub_processors field and Clause 10.3 are the only drafting surfaces for this target.",
                "The initial list remains TO BE CONFIRMED BY CLIENT until properly confirmed.",
            ],
        },
        {
            "target_id": "P58-04",
            "purpose": "Clause 14 — reference the verified source for the one-month response deadline",
            "allowed_clauses": ["14"],
            "allowed_schedules": [],
            "allowed_fields": [],
            "allowed_document_fields": [],
            "basis": {"finding_ids": finding_map["P58-04"], "source_ids": ["44eac8566c68"]},
            "source_ids": ["44eac8566c68"],
            "finding_ids": finding_map["P58-04"],
            "deterministic": True,
            "needs_llm": False,
            "human_confirmation_required": True,
            "status": "prepared_not_applied",
            "instruction": (
                "Add the verified source 44eac8566c68 to Clause 14 only if it is in the retrieved approved corpus "
                "and its passage supports the one-month deadline and extension conditions. This is a citation-only "
                "target; do not add an unsupported citation."
            ),
            "constraints": [
                "Citation-only: the Clause 14 text may change only under other authorised targets.",
                "The source must already be retrieved/approved before it is cited.",
            ],
        },
        {
            "target_id": "P58-05",
            "purpose": "Clause 15.6 — block AI functionality until all applicable mandatory conditions are met",
            "allowed_clauses": ["15"],
            "allowed_schedules": [],
            "allowed_fields": [],
            "allowed_document_fields": [],
            "basis": {"finding_ids": finding_map["P58-05"], "source_ids": ["259c8c06b6f5"]},
            "source_ids": ["259c8c06b6f5"],
            "finding_ids": finding_map["P58-05"],
            "deterministic": True,
            "needs_llm": False,
            "human_confirmation_required": True,
            "status": "prepared_not_applied",
            "instruction": (
                "Keep the prediction feature disabled in production until all applicable mandatory conditions and "
                "legally required pre-deployment gaps are met, regardless of whether the gap was assigned to the "
                "Customer or the Vendor. Require a documented determination of applicable obligations, the parties "
                "responsible for remediation and the written confirmation before enablement. Only Clause 15.6 may "
                "change."
            ),
            "constraints": [
                "Do not remove or weaken the high-risk production gate.",
                "Do not limit the gate to Customer-assigned gaps.",
                "Only Clause 15.6 may change for this target.",
            ],
        },
        {
            "target_id": "P58-06",
            "purpose": "Clause 22 and Schedule 5 — mark unconfirmed liability limits and legal review",
            "allowed_clauses": ["22"],
            "allowed_schedules": ["5"],
            "allowed_fields": [],
            "allowed_document_fields": [],
            "basis": {
                "finding_ids": finding_map["P58-06"],
                "source_ids": ["e352c88b55d7"],
                "blueprint_requirement": "REL-5",
            },
            "source_ids": ["e352c88b55d7"],
            "finding_ids": finding_map["P58-06"],
            "deterministic": True,
            "needs_llm": False,
            "human_confirmation_required": True,
            "status": "prepared_not_applied",
            "instruction": (
                "Mark every liability cap and the allocation between them TO BE CONFIRMED BY CLIENT and add a "
                "qualified-counsel legal-review note in Clause 22 and Schedule 5. No liability number, cap value, "
                "currency, exclusion or allocation may change and no limit may be represented as agreed."
            ),
            "constraints": [
                "No liability number, cap value, currency or allocation may be added, removed or changed.",
                "Schedule 5 may only receive confirmation/legal-review additions; existing values stay identical.",
                "No liability limit is approved; the Customer must confirm in writing.",
            ],
        },
        {
            "target_id": "P58-07",
            "purpose": "Compliance notes — auto-sync with actually found sources",
            "allowed_clauses": [],
            "allowed_schedules": [],
            "allowed_fields": [],
            "allowed_document_fields": ["compliance_notes"],
            "basis": {
                "finding_ids": finding_map["P58-07"],
                "source_ids": ["259c8c06b6f5"],
            },
            "source_ids": ["259c8c06b6f5"],
            "finding_ids": finding_map["P58-07"],
            "deterministic": True,
            "needs_llm": False,
            "human_confirmation_required": False,
            "status": "prepared_not_applied",
            "instruction": (
                "Update the compliance notes only from citations actually present in the document and in the "
                "retrieved approved corpus. Acknowledge Clause 15's existing citation instead of claiming it has "
                "none, and retain the remaining evidence-gap wording."
            ),
            "constraints": [
                "No source id may be cited unless it is in the retrieved approved corpus or an actual clause citation.",
                "No new legal conclusion may be added to a compliance note.",
            ],
        },
    ]


def build_phase58_change_plan(
    *,
    run_id: str,
    working_revision: int = 1,
    reference_revision: int | None = None,
    findings: Sequence[Mapping[str, Any]] | None = None,
    base_plan: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the Phase 5.8C plan on top of the stored-answer plan (no model call).

    The base plan still derives all commercial authority from stored customer answers.  The technical targets
    additionally authorise only clauses 10, 15.6 and 22/Schedule 5 for the listed compliance purposes, plus
    compliance-note synchronisation.  Clause 1 and every unreleated commercial term remain forbidden.
    """
    if base_plan is None:
        base_plan = build_change_plan_for_run(
            run_id,
            working_revision=working_revision,
            findings=list(findings or []),
        )
    plan = dict(base_plan)
    audit_findings = list(findings or [])
    targets = _technical_targets(audit_findings)
    target_clauses = {clause for target in targets for clause in target["allowed_clauses"]}
    target_schedules = {schedule for target in targets for schedule in target["allowed_schedules"]}
    target_document_fields = {
        field for target in targets for field in target["allowed_document_fields"]
    }
    forbidden_clauses = [
        clause for clause in (plan.get("forbidden_clauses") or []) if clause not in {"15", "22"}
    ]
    forbidden_changes = []
    for item in plan.get("forbidden_changes") or []:
        if "clauses 1, 15 or 22" in item:
            item = (
                "Do not change clause 1. Do not change clauses 15 or 22 except through the Phase 5.8C technical "
                "targets, and never to change a liability figure."
            )
        forbidden_changes.append(item)
    forbidden_changes.extend(
        [
            "Do not approve any liability limit; Clause 22 and Schedule 5 markings are proposals only.",
            "Do not change any liability number, cap value, currency, price, milestone fee, payment amount, "
            "percentage, payment count, milestone name/order or total contract value.",
            "Do not invent sub-processor names, locations, authorities, contracts or DPA references.",
            "Do not make any commercial change not authorised by one of the nine stored customer answers.",
            "Do not mark the document approved, publish it or provision anything.",
        ]
    )
    target_ids = [target["target_id"] for target in targets]
    source_hash = str(plan.get("plan_hash") or "")
    digest = hashlib.sha256(
        (
            f"{run_id}|{working_revision}|{reference_revision}|{PHASE58_RULES_VERSION}|"
            f"{source_hash}|{','.join(target_ids)}"
        ).encode()
    ).hexdigest()[:16]
    plan.update(
        {
            "plan_id": f"plan-{digest}",
            "plan_hash": digest,
            "phase": "5.8C",
            "rules_version": PHASE58_RULES_VERSION,
            "reference_revision": reference_revision,
            "prepared_only": True,
            "applied": False,
            "allowed_clauses": sorted(
                set(plan.get("allowed_clauses") or []) | target_clauses, key=lambda value: (len(value), value)
            ),
            "allowed_schedules": sorted(
                set(plan.get("allowed_schedules") or []) | target_schedules,
                key=lambda value: (len(value), value),
            ),
            "allowed_document_fields": sorted(target_document_fields),
            "forbidden_clauses": forbidden_clauses,
            "technical_schedule_targets": sorted(
                {
                    target_schedule
                    for target in targets
                    if target["target_id"] == "P58-06"
                    for target_schedule in target["allowed_schedules"]
                }
            ),
            "technical_targets": targets,
            "technical_target_ids": target_ids,
            "authorised_targets": [
                {
                    "target_id": target["target_id"],
                    "purpose": target["purpose"],
                    "allowed_clauses": target["allowed_clauses"],
                    "allowed_schedules": target["allowed_schedules"],
                    "allowed_fields": target["allowed_fields"],
                    "allowed_document_fields": target["allowed_document_fields"],
                    "source_ids": target["source_ids"],
                    "finding_ids": target["finding_ids"],
                    "deterministic": target["deterministic"],
                    "needs_llm": target["needs_llm"],
                    "human_confirmation_required": target["human_confirmation_required"],
                    "status": target["status"],
                }
                for target in targets
            ],
            "forbidden_changes": forbidden_changes,
        }
    )
    return plan


def build_phase58_change_plan_for_run(
    run_id: str,
    *,
    working_revision: int = 1,
    reference_revision: int | None = None,
    clarification_store: Any | None = None,
    run_store: Any | None = None,
    findings: Sequence[Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Load the stored answers and reference audit, then build the Phase 5.8C plan (no model call)."""
    from .clarification_workflow import ClarificationStore

    store = clarification_store
    close_store = False
    if store is None:
        store = ClarificationStore()
        close_store = True
    try:
        audit_findings = list(findings or [])
        if run_store is not None and reference_revision is not None and findings is None:
            row = run_store.get_revision(run_id, int(reference_revision))
            if row is not None and isinstance(row.audit_report, dict):
                audit_findings = list(row.audit_report.get("findings") or [])
        base = build_change_plan_for_run(
            run_id,
            working_revision=working_revision,
            clarification_store=store,
            run_store=run_store,
        )
    finally:
        if close_store:
            store.close()
    return build_phase58_change_plan(
        run_id=run_id,
        working_revision=working_revision,
        reference_revision=reference_revision,
        findings=audit_findings,
        base_plan=base,
    )


def _target(plan: Mapping[str, Any], target_id: str) -> dict[str, Any] | None:
    return next(
        (target for target in plan.get("technical_targets") or [] if target.get("target_id") == target_id),
        None,
    )


def _phase58_target_reasons(
    parent: Mapping[str, Any], candidate: Mapping[str, Any], plan: Mapping[str, Any]
) -> list[str]:
    reasons: list[str] = []
    parent_clauses = _clauses(parent)
    candidate_clauses = _clauses(candidate)
    parent_schedules = _schedules(parent)
    candidate_schedules = _schedules(candidate)

    # Clause 10: only 10.2(g) and 10.3 may change, and only for the two technical targets.
    before = parent_clauses.get("10")
    after = candidate_clauses.get("10")
    if before is not None and after is not None and before.get("body") != after.get("body"):
        allowed_segments = [
            ("(g) at the end of the services", "(h) make available"),
            ("10.3 Sub-processors.", "10.4 "),
        ]
        if _masked_body(str(before.get("body") or ""), allowed_segments) != _masked_body(
            str(after.get("body") or ""), allowed_segments
        ):
            reasons.append("clause 10 may change only at 10.2(g) and 10.3 for the two technical targets")
        before_g = _segment(str(before.get("body") or ""), "(g) at the end of the services", "(h) make available")
        after_g = _segment(str(after.get("body") or ""), "(g) at the end of the services", "(h) make available")
        if before_g != after_g:
            lowered = after_g.lower()
            if "existing copies" not in lowered or not any(
                word in lowered for word in ("delete", "deletion", "erase", "erasure")
            ):
                reasons.append(
                    "clause 10.2(g) changed without requiring deletion of existing personal-data copies"
                )
            if "unless" not in lowered or "law requires storage" not in lowered:
                reasons.append("clause 10.2(g) lost the legal-retention exception or written-certification rule")
            if "certify" not in lowered:
                reasons.append("clause 10.2(g) lost the written-certification requirement")
        before_sub = _segment(str(before.get("body") or ""), "10.3 Sub-processors.", "10.4 ")
        after_sub = _segment(str(after.get("body") or ""), "10.3 Sub-processors.", "10.4 ")
        if before_sub != after_sub:
            lowered = after_sub.lower()
            if "sub-processor" not in lowered and "subprocessor" not in lowered:
                reasons.append("clause 10.3 changed without a sub-processor obligation")
            if not any(
                phrase in lowered
                for phrase in ("equivalent", "flow-down", "article 28(4)", "same data protection obligations")
            ):
                reasons.append("clause 10.3 does not impose equivalent Article 28(4) obligations on sub-processors")
            if LIABILITY_CONFIRMATION_MARKER.lower() not in lowered:
                reasons.append(
                    "clause 10.3 does not mark the initial sub-processor list TO BE CONFIRMED BY CLIENT"
                )

    # Schedule 3: only sub_processors may change; no invented names/authorities.
    before_s3 = parent_schedules.get("3")
    after_s3 = candidate_schedules.get("3")
    if before_s3 is not None and after_s3 is not None and before_s3 != after_s3:
        changed_fields = sorted(
            key
            for key in set(before_s3) | set(after_s3)
            if before_s3.get(key) != after_s3.get(key)
        )
        if changed_fields != ["sub_processors"]:
            reasons.append(
                "Schedule 3 may change only its sub_processors field for the technical target; changed: "
                + ", ".join(changed_fields)
            )
        old_text = " ".join(_strings(before_s3))
        new_text = " ".join(_strings(after_s3))
        if _org_names(new_text) - _org_names(old_text):
            reasons.append("Schedule 3 introduces an invented sub-processor name or authority")
        if _EMAIL.search(new_text) or _URL.search(new_text):
            reasons.append("Schedule 3 introduces an invented sub-processor contact or link")
        if LIABILITY_CONFIRMATION_MARKER.lower() not in new_text.lower():
            reasons.append(
                "Schedule 3 sub-processors must state that the initial list is TO BE CONFIRMED BY CLIENT"
            )
        if not any(word in new_text.lower() for word in ("equivalent", "article 28", "flow-down")):
            reasons.append("Schedule 3 does not state the equivalent sub-processor obligations")

    # Clause 15: only 15.6 may change; the gate may not be weakened.
    before_15 = parent_clauses.get("15")
    after_15 = candidate_clauses.get("15")
    if before_15 is not None and after_15 is not None and before_15.get("body") != after_15.get("body"):
        parent_body = str(before_15.get("body") or "")
        candidate_body = str(after_15.get("body") or "")
        if _masked_body(parent_body, [("15.6 ", "15.7 ")]) != _masked_body(
            candidate_body, [("15.6 ", "15.7 ")]
        ):
            reasons.append("clause 15 may change only at 15.6 for the high-risk production-gate target")
        candidate_gate = _segment(candidate_body, "15.6 ", "15.7 ")
        lowered = candidate_gate.lower()
        if "high-risk" not in lowered or "remain disabled" not in lowered or "production" not in lowered:
            reasons.append("clause 15.6 no longer requires the high-risk prediction feature to remain disabled")
        if "regardless" not in lowered or not any(
            phrase in lowered for phrase in ("responsible party", "assigned to the customer or the vendor")
        ):
            reasons.append("clause 15.6 still ties enablement to Customer-assigned gaps only")
        if not any(
            phrase in lowered for phrase in ("all applicable mandatory conditions", "all legally required")
        ):
            reasons.append("clause 15.6 does not require all applicable mandatory conditions to be met")
        if "qualified legal counsel" not in lowered and "qualified counsel" not in lowered:
            reasons.append("clause 15.6 does not require qualified-counsel confirmation")

    # Clause 22: additions only, no figure changes, marker + legal review required.
    before_22 = parent_clauses.get("22")
    after_22 = candidate_clauses.get("22")
    if before_22 is not None and after_22 is not None and before_22.get("body") != after_22.get("body"):
        parent_body = str(before_22.get("body") or "")
        candidate_body = str(after_22.get("body") or "")
        if _COMMERCIAL_FIGURE.findall(parent_body) != _COMMERCIAL_FIGURE.findall(candidate_body):
            reasons.append("clause 22 changed, added or removed a monetary or percentage liability figure")
        if parent_body not in candidate_body:
            reasons.append("clause 22 may only receive a confirmation/legal-review addition; the operative text changed")
        if LIABILITY_CONFIRMATION_MARKER.lower() not in candidate_body.lower():
            reasons.append("clause 22 does not mark the unconfirmed caps TO BE CONFIRMED BY CLIENT")
        if not any(
            phrase in candidate_body.lower()
            for phrase in ("qualified legal counsel", "qualified counsel", "legal review")
        ):
            reasons.append("clause 22 lacks the qualified-counsel legal-review note")

    # Schedule 5: existing values byte-identical; additions only; marker + legal review.
    before_s5 = parent_schedules.get("5")
    after_s5 = candidate_schedules.get("5")
    if before_s5 is not None and after_s5 is not None and before_s5 != after_s5:
        changed_existing = sorted(
            key for key in before_s5 if key in after_s5 and before_s5.get(key) != after_s5.get(key)
        )
        removed = sorted(key for key in before_s5 if key not in after_s5)
        if changed_existing or removed:
            reasons.append(
                "Schedule 5 changed or removed an existing liability value/field: "
                + ", ".join(changed_existing + removed)
            )
        new_text = " ".join(_strings(after_s5))
        if LIABILITY_CONFIRMATION_MARKER.lower() not in new_text.lower():
            reasons.append("Schedule 5 does not mark the unconfirmed caps TO BE CONFIRMED BY CLIENT")
        if not any(
            phrase in new_text.lower()
            for phrase in ("qualified legal counsel", "qualified counsel", "legal review")
        ):
            reasons.append("Schedule 5 lacks the qualified-counsel legal-review note")

    # Clause 14 verified reference: if the source is already retrieved, use it.
    target_14 = _target(plan, "P58-04")
    if target_14:
        source = str((target_14.get("source_ids") or [""])[0])
        retrieved = {str(item) for item in (candidate.get("retrieved_evidence_ids") or [])}
        after_14 = candidate_clauses.get("14") or {}
        citations = {str(item) for item in (after_14.get("citations") or [])}
        if source and source in retrieved and source not in citations:
            reasons.append(f"clause 14 does not cite the verified retrieved source {source}")

    # Compliance notes must never contradict actual citations.
    if parent.get("compliance_notes") != candidate.get("compliance_notes"):
        reasons.extend(compliance_notes_consistent(candidate))
    if (plan.get("allowed_document_fields") or []) and "compliance_notes" in plan.get(
        "allowed_document_fields", []
    ):
        reasons.extend(compliance_notes_consistent(candidate))
    return reasons


def validate_phase58_targeted_changes(
    parent_doc: Mapping[str, Any],
    candidate_doc: Mapping[str, Any],
    plan: Mapping[str, Any],
    *,
    evidence: str = "",
) -> dict[str, Any]:
    """Run the shared validator plus the Phase 5.8C target-specific guards."""
    validation = validate_targeted_changes(parent_doc, candidate_doc, plan, evidence=evidence)
    target_reasons = _phase58_target_reasons(parent_doc, candidate_doc, plan)
    reasons = list(validation.get("reasons") or []) + target_reasons
    return {
        **validation,
        "ok": bool(validation.get("ok")) and not target_reasons,
        "authorised": bool(validation.get("ok")) and not target_reasons,
        "reasons": reasons,
        "phase58_target_reasons": target_reasons,
        "phase58_rules_version": PHASE58_RULES_VERSION,
    }


def apply_phase58_deterministic_edits(
    document: Mapping[str, Any],
    *,
    add_verified_citation: bool = True,
) -> dict[str, Any]:
    """Apply only fully source-derivable Phase 5.8C fixes to a copy of a document.

    Clause 4 and the sub-processor drafting remain LLM/human work.  This function never invents a name, an
    amount, a liability figure, an authority or a citation that is not already retrieved.
    """
    candidate = copy.deepcopy(dict(document))
    clauses = {str(clause.get("number")): clause for clause in candidate.get("clauses") or []}
    schedules = {
        str(schedule.get("schedule")): schedule for schedule in candidate.get("schedules") or []
    }

    clause_10 = clauses.get("10")
    if clause_10 is not None and _DELETION_PARENT in str(clause_10.get("body") or ""):
        clause_10["body"] = str(clause_10["body"]).replace(_DELETION_PARENT, _DELETION_FIX)

    clause_15 = clauses.get("15")
    if clause_15 is not None and _AI_GATE_PARENT in str(clause_15.get("body") or ""):
        clause_15["body"] = str(clause_15["body"]).replace(_AI_GATE_PARENT, _AI_GATE_MARKER)

    clause_22 = clauses.get("22")
    if clause_22 is not None:
        body = str(clause_22.get("body") or "")
        if LIABILITY_PREAMBLE not in body:
            clause_22["body"] = LIABILITY_PREAMBLE + body

    schedule_5 = schedules.get("5")
    if schedule_5 is not None:
        schedule_5.setdefault("confirmation_status", "TO BE CONFIRMED BY CLIENT — NOT AGREED")
        schedule_5.setdefault("legal_review_note", LIABILITY_LEGAL_REVIEW_NOTE)

    if add_verified_citation:
        clause_14 = clauses.get("14")
        retrieved = {str(item) for item in (candidate.get("retrieved_evidence_ids") or [])}
        source = "44eac8566c68"
        if clause_14 is not None and source in retrieved:
            citations = [str(item) for item in (clause_14.get("citations") or [])]
            if source not in citations:
                clause_14["citations"] = [*citations, source]

    if candidate.get("compliance_notes"):
        candidate["compliance_notes"] = sync_compliance_notes(candidate)
    return candidate


def render_phase58_instruction(plan: Mapping[str, Any]) -> str:
    """Render the prepared technical instruction for a future Legal pass (never a live call marker)."""
    lines = [
        "## Phase 5.8C prepared targeted instruction (do not apply as a live run)",
        "",
        f"- Plan: {plan.get('plan_id', '')}",
        f"- Rules version: {plan.get('rules_version', '')}",
        f"- Working revision: {plan.get('working_revision', '')}",
        f"- Reference audit revision: {plan.get('reference_revision', '')}",
        f"- Prepared only: {bool(plan.get('prepared_only'))}; applied: {bool(plan.get('applied'))}",
        "- Allowed clauses: " + (", ".join(plan.get("allowed_clauses") or []) or "(none)"),
        "- Allowed schedules: " + (", ".join(plan.get("allowed_schedules") or []) or "(none)"),
        "- Allowed document fields: "
        + (", ".join(plan.get("allowed_document_fields") or []) or "(none)"),
        "",
        "### Technical targets (these purposes only)",
    ]
    for target in plan.get("technical_targets") or []:
        lines.extend(
            [
                "",
                f"#### {target['target_id']} — {target['purpose']}",
                f"- Clauses: {', '.join(target['allowed_clauses']) or '(none)'}",
                f"- Schedules: {', '.join(target['allowed_schedules']) or '(none)'}",
                f"- Fields: {', '.join(target['allowed_fields']) or '(none)'}",
                f"- Document fields: {', '.join(target['allowed_document_fields']) or '(none)'}",
                f"- Sources: {', '.join(target['source_ids']) or '(none)'}",
                f"- Deterministic: {target['deterministic']}; needs LLM: {target['needs_llm']}; "
                f"human confirmation: {target['human_confirmation_required']}",
                f"- Instruction: {target['instruction']}",
            ]
        )
        for constraint in target.get("constraints") or []:
            lines.append(f"- Guardrail: {constraint}")
    lines.extend(["", "### Prohibited changes"])
    lines.extend(f"- {item}" for item in plan.get("forbidden_changes") or [])
    return "\n".join(lines) + "\n"


__all__ = [
    "LIABILITY_CONFIRMATION_MARKER",
    "PHASE58_RULES_VERSION",
    "apply_phase58_deterministic_edits",
    "build_phase58_change_plan",
    "build_phase58_change_plan_for_run",
    "compliance_notes_consistent",
    "render_phase58_instruction",
    "sync_compliance_notes",
    "validate_phase58_targeted_changes",
]
