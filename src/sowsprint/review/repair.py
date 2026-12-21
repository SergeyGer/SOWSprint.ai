"""Targeted clause repair and per-finding edit verification (AI-REPAIR-01 Phase 2, #326, #325).

The model proposes a structured edit for one finding; deterministic code validates it, applies it to the exact
clause with a literal text replacement (minimal change to everything else) and verifies the result against the
parent. Full regeneration is not part of this module.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass


class RepairError(ValueError):
    """A repair edit that cannot be validated or applied."""


@dataclass(frozen=True)
class RepairEdit:
    finding_id: str
    target_clause_id: str
    original_text: str
    required_correction: str
    proposed_replacement: str
    supporting_evidence: str
    verification_result: str = "pending"


@dataclass(frozen=True)
class VerificationResult:
    finding_id: str
    target_clause_id: str
    verified: bool
    reason: str


def parse_repair_edits(items: list[dict]) -> list[RepairEdit]:
    """Validate the structured shape proposed by the model; every required field must be present."""
    edits: list[RepairEdit] = []
    for index, item in enumerate(items, start=1):
        missing = [
            key for key in ("finding_id", "target_clause_id", "original_text", "required_correction",
                            "proposed_replacement", "supporting_evidence")
            if not str(item.get(key) or "").strip()
        ]
        if missing:
            raise RepairError(f"edit {index} is missing required field(s): {', '.join(missing)}")
        edits.append(
            RepairEdit(
                finding_id=str(item["finding_id"]).strip(),
                target_clause_id=str(item["target_clause_id"]).strip(),
                original_text=str(item["original_text"]),
                required_correction=str(item["required_correction"]).strip(),
                proposed_replacement=str(item["proposed_replacement"]),
                supporting_evidence=str(item["supporting_evidence"]).strip(),
            )
        )
    if not edits:
        raise RepairError("no repair edits were proposed")
    return edits


def _clauses(sow: dict) -> list[dict]:
    return sow.get("clauses") or []


def validate_edit(parent: dict, edit: RepairEdit) -> tuple[bool, str]:
    clause = next((c for c in _clauses(parent) if str(c.get("number")) == edit.target_clause_id), None)
    if clause is None:
        return False, f"target clause {edit.target_clause_id} does not exist"
    if bool(clause.get("locked")):
        return False, f"target clause {edit.target_clause_id} is locked (protected term)"
    if edit.original_text not in str(clause.get("body") or ""):
        return False, f"original text is not present in clause {edit.target_clause_id}"
    if not edit.proposed_replacement.strip():
        return False, "the proposed replacement is empty"
    if edit.proposed_replacement.strip() == edit.original_text.strip():
        return False, "the proposed replacement is identical to the original text"
    return True, "ok"


def apply_edit(parent: dict, edit: RepairEdit) -> dict:
    """Return a copy of the document with only the target clause changed by a literal replacement."""
    ok, reason = validate_edit(parent, edit)
    if not ok:
        raise RepairError(reason)
    candidate = copy.deepcopy(parent)
    for clause in _clauses(candidate):
        if str(clause.get("number")) == edit.target_clause_id:
            clause["body"] = str(clause["body"]).replace(edit.original_text, edit.proposed_replacement, 1)
            break
    return candidate


def apply_edits(parent: dict, edits: list[RepairEdit]) -> tuple[dict, list[VerificationResult]]:
    """Apply every edit to the parent in order, then verify each finding against the parent/candidate pair."""
    candidate = copy.deepcopy(parent)
    for edit in edits:
        candidate = apply_edit(candidate, edit)
    return candidate, verify_edits(parent, candidate, edits)


def verify_edit(parent: dict, candidate: dict, edit: RepairEdit,
                allowed_changes: set[str] | None = None) -> VerificationResult:
    """Verify one edit: its target changed as requested and every clause not targeted by the edit set is intact."""
    parent_clauses = {str(c.get("number")): c for c in _clauses(parent)}
    candidate_clauses = {str(c.get("number")): c for c in _clauses(candidate)}
    if set(parent_clauses) != set(candidate_clauses):
        return VerificationResult(edit.finding_id, edit.target_clause_id, False,
                                  "the candidate added or removed clauses")
    if edit.target_clause_id not in candidate_clauses:
        return VerificationResult(edit.finding_id, edit.target_clause_id, False,
                                  "target clause missing from the candidate")
    target = candidate_clauses[edit.target_clause_id]
    if edit.proposed_replacement not in str(target.get("body") or ""):
        return VerificationResult(edit.finding_id, edit.target_clause_id, False,
                                  "the proposed replacement is absent from the target clause")
    allowed = allowed_changes if allowed_changes is not None else {edit.target_clause_id}
    for number, original in parent_clauses.items():
        if number in allowed or number == edit.target_clause_id:
            continue
        current = candidate_clauses[number]
        if current.get("heading") != original.get("heading") or current.get("body") != original.get("body"):
            return VerificationResult(edit.finding_id, edit.target_clause_id, False,
                                      f"unrelated clause {number} was changed")
    return VerificationResult(edit.finding_id, edit.target_clause_id, True,
                              "targeted change applied; all other clauses unchanged")


def verify_edits(parent: dict, candidate: dict, edits: list[RepairEdit]) -> list[VerificationResult]:
    """Per-finding verification for every proposed edit (a missing or ignored edit fails).

    Clauses targeted by another edit in the same candidate are not treated as unrelated collateral changes.
    """
    allowed = {edit.target_clause_id for edit in edits}
    return [verify_edit(parent, candidate, edit, allowed_changes=allowed) for edit in edits]


@dataclass(frozen=True)
class RejectedEdit:
    edit: RepairEdit
    reason: str


@dataclass(frozen=True)
class ProposalApplication:
    """Outcome of applying a structured proposal: valid independent edits are kept; invalid groups are rejected."""

    candidate: dict
    applied: tuple[RepairEdit, ...]
    rejected: tuple[RejectedEdit, ...]
    verifications: tuple[VerificationResult, ...]


def apply_proposal(parent: dict, edits: list[RepairEdit]) -> ProposalApplication:
    """Apply a proposal with per-edit outcomes and atomic groups by target clause (#P1 partial application).

    Edits to the same clause are one dependent group: the group is applied only when every edit in it validates and
    the resulting clause passes verification; otherwise the whole group is rejected. Independent clauses are kept, so
    one invalid edit never discards the valid work on other clauses.
    """
    candidate = copy.deepcopy(parent)
    applied: list[RepairEdit] = []
    rejected: list[RejectedEdit] = []
    verifications: list[VerificationResult] = []
    groups: dict[str, list[RepairEdit]] = {}
    for edit in edits:
        groups.setdefault(edit.target_clause_id, []).append(edit)

    for group in groups.values():
        trial = copy.deepcopy(candidate)
        ok = True
        reason = ""
        for edit in group:
            try:
                trial = apply_edit(trial, edit)
            except RepairError as exc:
                ok = False
                reason = str(exc)
                break
        if ok:
            group_verifications = verify_edits(candidate, trial, group)
            if all(result.verified for result in group_verifications):
                candidate = trial
                applied.extend(group)
                verifications.extend(group_verifications)
            else:
                ok = False
                reason = "; ".join(r.reason for r in group_verifications if not r.verified)
        if not ok:
            rejected.extend(RejectedEdit(edit=edit, reason=reason) for edit in group)
            for edit in group:
                verifications.append(VerificationResult(edit.finding_id, edit.target_clause_id, False, reason))
    return ProposalApplication(
        candidate=candidate,
        applied=tuple(applied),
        rejected=tuple(rejected),
        verifications=tuple(verifications),
    )


def parse_proposal_edits(items: list[dict]) -> tuple[list[RepairEdit], list[RejectedEdit]]:
    """Validate each proposed element independently (#P1 Structured Repair Recovery).

    A malformed element (missing or empty required field) no longer discards the valid elements of the same
    proposal: valid edits are returned for application, malformed ones are returned as rejected with a placeholder
    edit carrying the finding and target ids so the bounded retry can ask for them again.
    """
    valid: list[RepairEdit] = []
    rejected: list[RejectedEdit] = []
    for index, item in enumerate(items, start=1):
        try:
            valid.extend(parse_repair_edits([item]))
        except RepairError as exc:
            placeholder = RepairEdit(
                finding_id=str(item.get("finding_id") or f"edit-{index}").strip() or f"edit-{index}",
                target_clause_id=str(item.get("target_clause_id") or "unknown").strip() or "unknown",
                original_text=str(item.get("original_text") or ""),
                required_correction=str(item.get("required_correction") or "").strip(),
                proposed_replacement=str(item.get("proposed_replacement") or ""),
                supporting_evidence=str(item.get("supporting_evidence") or "").strip(),
            )
            rejected.append(RejectedEdit(edit=placeholder, reason=str(exc)))
    return valid, rejected
