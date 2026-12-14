"""Reviewer Assistance Mode: the public five-class view of the six-class verdict model.

This is a **presentation and product-policy layer**. The internal verdict, its evidence and its diagnostic
reason codes are kept exactly as they are; only what a reviewer sees is mapped.

    SUPPORTED            -> supported
    CONTRADICTED         -> contradicted
    CONFLICTING_EVIDENCE -> conflicting_evidence
    NOT_FOUND            -> manual_review
    REQUIRES_REVIEW      -> manual_review
    NOT_APPLICABLE       -> not_applicable

`NOT_FOUND` and `REQUIRES_REVIEW` are mapped together **not because they are the same finding** — this
programme measured that they cannot be separated reliably — but because both require the same reviewer action.
The internal distinction is preserved and must remain available for research and troubleshooting.
"""

from __future__ import annotations

from enum import Enum

_PUBLIC_MAP = {
    "supported": "supported",
    "contradicted": "contradicted",
    "conflicting_evidence": "conflicting_evidence",
    "not_found": "manual_review",
    "requires_review": "manual_review",
    "not_applicable": "not_applicable",
    # Operational states are **not** verdicts, and mapping them to one would be a lie about what happened.
    "retrieval_failed": "operational_error",
    "service_unavailable": "operational_error",
    "invalid_assessment": "operational_error",
}

PUBLIC_VERDICTS = ("supported", "contradicted", "conflicting_evidence", "manual_review", "not_applicable")
OPERATIONAL_STATES = ("retrieval_failed", "service_unavailable", "invalid_assessment")

#: What a reviewer is expected to do. `manual_review` is never an approval.
ACTIONS = {
    "supported": "accept",
    "contradicted": "reject or renegotiate",
    "conflicting_evidence": "resolve the source conflict",
    "manual_review": "review manually",
    "not_applicable": "exclude from scope",
    "operational_error": "retry or escalate - no finding was produced",
}


class PublicVerdict(str, Enum):
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    CONFLICTING_EVIDENCE = "conflicting_evidence"
    MANUAL_REVIEW = "manual_review"
    NOT_APPLICABLE = "not_applicable"
    OPERATIONAL_ERROR = "operational_error"


def to_public(internal_status: str) -> PublicVerdict:
    """Map an internal status to the public verdict without discarding the internal one."""
    mapped = _PUBLIC_MAP.get(internal_status)
    if mapped is None:
        raise ValueError(f"unknown internal status {internal_status!r}")
    return PublicVerdict(mapped)


def is_approval(public: PublicVerdict) -> bool:
    """Only a supported finding can be treated as accepted by a reviewer; every other state cannot."""
    return public is PublicVerdict.SUPPORTED


def reviewer_action(public: PublicVerdict) -> str:
    return ACTIONS[public.value]


def reason_codes(internal_status: str, *, missing_components: list[str] | None = None,
                 exceptions: list[str] | None = None, limitations: list[str] | None = None) -> dict:
    """The diagnostic block the Evidence Inspector shows beside a public verdict.

    The internal status is carried through verbatim: collapsing it in the UI must not collapse it in the data.
    """
    return {
        "internal_status": internal_status,
        "public_verdict": to_public(internal_status).value,
        "action": reviewer_action(to_public(internal_status)),
        "missing_components": missing_components or [],
        "applicable_exceptions": exceptions or [],
        "evidence_limitations": limitations or [],
    }
