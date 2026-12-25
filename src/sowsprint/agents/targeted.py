"""Structured targeted revision helpers (Phase 5.6A).

This module contains the deterministic part of a targeted clarification-driven revision.  The Legal model is asked
for a :class:`RepairProposal` (never a regenerated :class:`SOWDocument`), and every proposed edit is filtered through
the authoritative change plan before it is applied.  Edits to the same target are atomic: one malformed or
unauthorised edit rejects the whole group.  ``validate_targeted_changes`` then re-checks the resulting candidate
before the caller is allowed to pay for a Critic audit.
"""

from __future__ import annotations

import copy
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from ..llm.base import Message, system, user
from ..llm.parsing import render_tagged
from ..models import RepairProposal
from ..review.change_plan import (
    STRUCTURED_FIELD_TARGETS,
    render_change_instruction,
    target_authorised,
    validate_targeted_changes,
)
from ..review.repair import (
    ProposalApplication,
    RejectedEdit,
    RepairEdit,
    RepairError,
    apply_proposal,
    parse_proposal_edits,
)

TARGETED_REVISION_SYSTEM = """You are the Legal/SOW Agent of SOWSprint.ai making a
controlled targeted revision of an existing Statement of Work.

Return ONLY a RepairProposal (structured edits). Never return or regenerate a complete
SOWDocument. Each edit names the authorised finding/change id, the exact target clause
or structured-field id, and a literal original_text that exists in that target. Change
only the authorised clauses and structured fields. Preserve every other clause
byte-identical. Never change price, currency, payment amounts, percentages, the number,
names, order or composition of payments, the pro-rata calculation methodology, locked
clauses, or clauses 1, 15 and 22. When an answer authorises clauses 20 or 23, its
corresponding structured field (intellectual_property or termination) may be edited as a
summary that must match the clause; do not extend the answer beyond its stored text.

The customer answers in the user turn are verbatim and authoritative. Use only those
answers and the authorised findings in the change instruction; do not invent or extend
customer instructions. If an authorised change cannot be made with a targeted edit,
leave it open and set structural_rework_required only when the instruction genuinely
cannot be implemented as targeted edits; otherwise leave it false."""


def _edit_dict(edit: RepairEdit | Mapping[str, Any]) -> dict[str, Any]:
    if isinstance(edit, Mapping):
        return dict(edit)
    return {
        "finding_id": edit.finding_id,
        "target_clause_id": edit.target_clause_id,
        "original_text": edit.original_text,
        "required_correction": edit.required_correction,
        "proposed_replacement": edit.proposed_replacement,
        "supporting_evidence": edit.supporting_evidence,
    }


def _coerce_edits(edits: Any) -> list[dict[str, Any]]:
    if isinstance(edits, RepairProposal):
        return [item.model_dump() for item in edits.edits]
    if isinstance(edits, Mapping):
        if "edits" in edits:
            return _coerce_edits(edits["edits"])
        return [dict(edits)]
    if isinstance(edits, Iterable) and not isinstance(edits, (str, bytes)):
        return [_edit_dict(item) for item in edits]
    return []


def plan_answer_ids(plan: Mapping[str, Any]) -> list[str]:
    """Question ids a plan says are answered and valid; used to bind a targeted revision to its answers."""
    if plan.get("answers"):
        return [str(item.get("request_id") or item.get("question_id")) for item in plan["answers"]]
    declared = plan.get("answered_request_ids") or plan.get("answered_question_ids")
    if declared:
        return [str(item) for item in declared]
    ids: list[str] = []
    for change in plan.get("changes") or plan.get("clarification_changes") or plan.get("finding_changes") or []:
        if not isinstance(change, Mapping):
            continue
        for key in ("question_id", "request_id"):
            if change.get(key):
                ids.append(str(change[key]))
        ids.extend(str(item) for item in change.get("linked_question_ids") or [])
    return list(dict.fromkeys(ids))


@dataclass(frozen=True)
class TargetedApplication:
    """Result of applying a proposal under the change plan."""

    candidate: dict[str, Any] | None
    applied: tuple[RepairEdit, ...]
    rejected: tuple[RejectedEdit, ...]
    validation: dict[str, Any]
    clause_edits: tuple[RepairEdit, ...] = ()
    structured_edits: tuple[RepairEdit, ...] = ()

    @property
    def ok(self) -> bool:
        return bool(self.candidate is not None and self.validation.get("ok"))


def _apply_field_group(
    parent: Mapping[str, Any], target_id: str, edits: Sequence[RepairEdit]
) -> dict[str, Any]:
    """Apply one structured-field group atomically; any invalid edit raises RepairError."""
    trial = copy.deepcopy(dict(parent))
    for edit in edits:
        if edit.target_clause_id in STRUCTURED_FIELD_TARGETS:
            field = edit.target_clause_id
            current = trial.get(field)
            if not isinstance(current, str):
                current = str(current or "")
            if not edit.original_text or edit.original_text not in current:
                raise RepairError(
                    f"original text is not present in {field} for finding {edit.finding_id}"
                )
            if not edit.proposed_replacement.strip():
                raise RepairError("the proposed replacement is empty")
            if edit.proposed_replacement == edit.original_text:
                raise RepairError("the proposed replacement is identical to the original text")
            trial[field] = current.replace(edit.original_text, edit.proposed_replacement, 1)
            continue
        parsed_target = target_authorised_on_shape(target_id)
        if parsed_target is None or parsed_target.get("kind") != "payment_trigger":
            raise RepairError(f"target {target_id} is not a supported structured field")
        index = int(parsed_target["index"])
        payments = trial.get("payment_schedule")
        if not isinstance(payments, list) or index < 0 or index >= len(payments):
            raise RepairError(f"payment trigger index {index} does not exist")
        item = payments[index]
        if not isinstance(item, dict):
            raise RepairError(f"payment schedule item {index} is malformed")
        current = str(item.get("trigger") or "")
        if not edit.original_text or edit.original_text not in current:
            raise RepairError(
                f"original text is not present in payment_schedule[{index}].trigger for finding {edit.finding_id}"
            )
        if not edit.proposed_replacement.strip():
            raise RepairError("the proposed replacement is empty")
        if edit.proposed_replacement == edit.original_text:
            raise RepairError("the proposed replacement is identical to the original text")
        item["trigger"] = current.replace(edit.original_text, edit.proposed_replacement, 1)
    return trial


def target_authorised_on_shape(target_id: str) -> dict[str, Any] | None:
    """Target id parsing only (no plan/parent authorisation), for applying an already-authorised group."""
    from ..review.change_plan import parse_target_id

    return parse_target_id(target_id)


def apply_targeted_proposal(
    parent_document: Mapping[str, Any],
    edits: RepairProposal | Sequence[RepairEdit] | Sequence[Mapping[str, Any]] | Any,
    plan: Mapping[str, Any],
) -> TargetedApplication:
    """Filter, apply and validate a Legal RepairProposal against the authoritative plan.

    Malformed edits are rejected individually; edits targeting an unauthorised clause/field reject their whole
    atomic group.  All remaining edits are applied deterministically.  The resulting candidate is returned only
    when ``validate_targeted_changes`` accepts it, so an unauthorised edit is never handed to the Critic.
    """
    raw = _coerce_edits(edits)
    valid, malformed = parse_proposal_edits(raw)
    rejected: list[RejectedEdit] = list(malformed)
    # A malformed edit poisons its target group: valid siblings on the same target are not partially applied.
    malformed_targets = {
        item.edit.target_clause_id for item in malformed if item.edit.target_clause_id
    }

    # Pre-screen targets: an unauthorised target disables the entire group before anything is applied.
    authorised_clause_edits: list[RepairEdit] = []
    authorised_field_edits: list[RepairEdit] = []
    field_groups: dict[str, list[RepairEdit]] = {}
    for edit in valid:
        if edit.target_clause_id in malformed_targets:
            rejected.append(
                RejectedEdit(
                    edit=edit,
                    reason="the edit group contains a malformed edit; the whole group is rejected",
                )
            )
            continue
        allowed, reason = target_authorised(plan, parent_document, edit.target_clause_id)
        if not allowed:
            rejected.append(RejectedEdit(edit=edit, reason=reason))
            continue
        from ..review.change_plan import parse_target_id

        parsed = parse_target_id(edit.target_clause_id) or {}
        if parsed.get("kind") == "clause":
            authorised_clause_edits.append(edit)
        else:
            authorised_field_edits.append(edit)
            field_groups.setdefault(edit.target_clause_id, []).append(edit)

    applied: list[RepairEdit] = []
    candidate = copy.deepcopy(dict(parent_document))
    clause_edits_applied: list[RepairEdit] = []
    structured_edits_applied: list[RepairEdit] = []

    if authorised_clause_edits:
        outcome: ProposalApplication = apply_proposal(candidate, authorised_clause_edits)
        candidate = outcome.candidate
        applied.extend(outcome.applied)
        clause_edits_applied.extend(outcome.applied)
        rejected.extend(outcome.rejected)

    for target_id, group in field_groups.items():
        allowed, reason = target_authorised(plan, candidate, target_id)
        if not allowed:
            rejected.extend(RejectedEdit(edit=edit, reason=reason) for edit in group)
            continue
        try:
            candidate = _apply_field_group(candidate, target_id, group)
        except RepairError as exc:
            rejected.extend(RejectedEdit(edit=edit, reason=str(exc)) for edit in group)
            continue
        applied.extend(group)
        structured_edits_applied.extend(group)

    validation = validate_targeted_changes(parent_document, candidate, plan)
    if not validation.get("ok"):
        # Never return a candidate that departs from the plan.  The caller must not run the Critic.
        return TargetedApplication(
            candidate=None,
            applied=tuple(applied),
            rejected=tuple(rejected),
            validation=validation,
            clause_edits=tuple(clause_edits_applied),
            structured_edits=tuple(structured_edits_applied),
        )
    return TargetedApplication(
        candidate=candidate if applied else None,
        applied=tuple(applied),
        rejected=tuple(rejected),
        validation=validation,
        clause_edits=tuple(clause_edits_applied),
        structured_edits=tuple(structured_edits_applied),
    )


def build_targeted_revision_messages(
    plan: Mapping[str, Any], current_document: Mapping[str, Any]
) -> list[Message]:
    """The Legal request for a targeted revision: shared plan + the authorised answers + current document."""
    answers = [
        {
            "question_id": item.get("question_id") or item.get("request_id"),
            "location": item.get("location"),
            "source_revision": item.get("source_revision"),
            "answer_sha256": item.get("answer_sha256"),
            "answer": item.get("answer"),
        }
        for item in plan.get("answers") or []
    ]
    blocks = [
        "Apply ONLY the authorised targeted changes described below to the current working document.",
        "This is a structured replacement of specific text, not a regeneration of the contract.",
        "",
        render_change_instruction(plan),
        "",
        "## Authorised customer answers (verbatim; the only customer evidence you may use)",
        render_tagged("authorised_answers", answers),
        "",
        "## Current working document (all clauses not authorised to change must stay byte-identical)",
        render_tagged("current_document", dict(current_document)),
        "",
        "Return a RepairProposal whose edits implement only the authorised changes. Never return a SOWDocument.",
    ]
    return [system(TARGETED_REVISION_SYSTEM), user("\n".join(blocks))]


__all__ = [
    "TARGETED_REVISION_SYSTEM",
    "TargetedApplication",
    "apply_targeted_proposal",
    "build_targeted_revision_messages",
    "plan_answer_ids",
    "target_authorised_on_shape",
]
