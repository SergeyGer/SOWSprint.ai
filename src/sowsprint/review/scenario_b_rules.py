"""Structured Scenario B commercial rules and parameter-driven consistency checks.

Phase 5.13A records synthetic owner decisions B7 to B9.  This module is the single place
where the *meaning* of those decisions is expressed as structured parameters, and where the
SOW text is checked against those parameters.  The checks deliberately do not rely on one
exact phrase: a requirement is satisfied by any formulation that states the same structured
commercial position (for example "fixed at", "capped at", "starts neither" or "does not
start").  Real contradictions, wrong amounts, inversions and missing obligations are still
reported.

Nothing in this module makes a model, network or database call, and nothing is a real legal
opinion or approval.
"""

from __future__ import annotations

import itertools
import json
import re
from collections.abc import Iterable
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

SCENARIO_B_RULES_VERSION = "5.18A-1"
COMMERCIAL_RECORD_VERSION = "5.18A-1"
PREVIOUS_COMMERCIAL_RECORD_VERSION = "5.17A-1"
SUPPORTED_COMMERCIAL_RECORD_VERSIONS = (
    "5.13A-2",
    "5.14B-1",
    "5.15A-1",
    "5.16A-1",
    "5.17A-1",
    "5.18A-1",
    "5.20A-1",
    "5.20A1-1",
)

# Owner-decision values (synthetic demo only).  They are intentionally fixed here so that a
# commercial-terms fixture cannot silently drift from the recorded B7/B8/B9 decisions.
B7_GENERAL_CAP_USD = 480_000.0
B7_INCREASED_CAP_USD = 960_000.0
B7_TOTAL_CAP_USD = 960_000.0
B7_INCREASED_CATEGORIES = (
    "data-protection breach",
    "intellectual-property infringement",
    "confidentiality breach",
)
B7_EXCEPTIONS = (
    "gross negligence",
    "wilful misconduct",
    "death or personal injury",
    "liability where limitation is prohibited by applicable law",
)

B8_P1_USD = 48_000.0
B8_MAX_EARNED_USD = 480_000.0
B8_REFUND_DAYS = 30
B8_MILESTONE_FEES = {
    "M1": {"payment_id": "PAY-B-2", "amount_usd": 72_000.0, "story_points": 13},
    "M2": {"payment_id": "PAY-B-3", "amount_usd": 96_000.0, "story_points": 18},
    "M3": {"payment_id": "PAY-B-4", "amount_usd": 96_000.0, "story_points": 21},
    "M4": {"payment_id": "PAY-B-5", "amount_usd": 96_000.0, "story_points": 21},
}

B9_RETENTION_FA_DAYS = 90
B9_RETENTION_TERMINATION_DAYS = 30
B9_AVAILABILITY_PERCENT = 99.0
B9_HYPERCARE_DAYS = 30
B9_WARRANTY_DAYS = 90
B9_SEVERITY1_RESPONSE_HOURS = 4
B9_SEVERITY1_RESTORATION_BUSINESS_DAYS = 1
B9_PRECEDENCE = (
    "signature page",
    "Schedule 2 (Commercial Terms)",
    "substantive SOW clauses",
    "Schedule 1 (Delivery Blueprint)",
    "fixed Blueprint SOWB-BLUEPRINT-001",
)

#: Owner-approved exact text for the structured intellectual-property liability summary
#: (Phase 5.14B; closes clarification clar-6f79f88e3d6cff7f).  The commercial record carries
#: this value and the renderer synchronises every derived text field from that record.
APPROVED_IP_LIABILITY_STATEMENT = (
    "Liability for intellectual-property infringement is subject to the combined, non-additive "
    "aggregate liability cap of USD 960,000 applicable to data-protection breaches, "
    "intellectual-property infringement and confidentiality breaches, subject to the exceptions "
    "set out in Clause 9.4. The same damage shall not be recovered more than once."
)

#: Phase 5.15A owner decision B10 (clarification clar-27044a5c96ee520f).  The exact sentence
#: is the agreed P1 trigger; the separate offline-demonstration condition is removed.
B10_P1_TRIGGER_STATEMENT = (
    "P1 of USD 48,000 is earned upon completion of both the project kick-off and the "
    "recording of the initial agreed Blueprint version. No separate offline demonstration is "
    "required."
)

#: Phase 5.15A owner decision B11 (clarification clar-973239f3b694b20c).  The exact paragraph
#: sets the Supplier's final-reconciliation deadline and the refund deadline that depends on it.
B11_FINAL_RECONCILIATION_STATEMENT = (
    "The Supplier shall prepare and deliver the final reconciliation statement to the Customer "
    "within ten (10) Business Days following the effective date of termination for convenience. "
    "Any actual overpayment shall be refunded within thirty (30) calendar days following the "
    "earlier of the delivery of the final reconciliation statement or the expiry of that "
    "ten-Business-Day period."
)

#: Phase 5.15A owner decision B12.  A synthetic, isolated M4 demonstration may confirm the
#: SOWB-13 visibility criterion without starting the real Hypercare or Warranty periods.
B12_ACCEPTANCE_DEMONSTRATION_STATEMENT = (
    "A controlled synthetic simulation of a future Hypercare start within the M4 demonstration, "
    "in an isolated test context, may be used to confirm the SOWB-13 acceptance criteria before "
    "M4 acceptance. The simulation must not start actual Hypercare or Warranty, create Final "
    "Acceptance, trigger P5 or P6, alter production records or call external integrations. "
    "Final Acceptance remains the sole start point for Hypercare and Warranty."
)

B11_RECONCILIATION_DEADLINE_BUSINESS_DAYS = 10
B11_REFUND_DAYS = 30

#: Phase 5.16A owner decision B14 (clarification clar-11d9a3a2664814fe).  The exact phrase
#: must appear wherever third-party costs are described.
B14_THIRD_PARTY_COST_STATEMENT = (
    "Documented non-refundable third-party costs at actual cost."
)
#: Phase 5.16A owner decision B17 exact final-review wording.
B17_FINAL_ACCEPTANCE_REVIEW_STATEMENT = (
    "The ten-Business-Day Final Acceptance review period shall commence on the later of the "
    "acceptance of Milestone M4, including deemed acceptance, and the delivery of the "
    "complete Final Acceptance Pack."
)
#: Phase 5.16A owner decision B16 approved sequential work weeks.
B16_WORK_WEEK_RANGES = (
    ("M1", 1, 3, 3),
    ("M2", 4, 7, 4),
    ("M3", 8, 12, 5),
    ("M4", 13, 16, 4),
)
B16_TOTAL_WORK_WEEKS = 16
B16_ACCEPTANCE_REVIEW_BUSINESS_DAYS = 10
#: Phase 5.16A owner decision B13 individual story acceptance procedure.
B13_STORIES = ("SOWB-10", "SOWB-11", "SOWB-12")
B13_REVIEW_BUSINESS_DAYS = 5
B13_FIX_BUSINESS_DAYS = 10
B13_REREVIEW_BUSINESS_DAYS = 5
B13_ESCALATION_BUSINESS_DAYS = 2
#: Phase 5.16A owner decision B18 retention-period simulation.
B18_RETENTION_DAYS = (90, 30)

# --------------------------------------------------------------------------------------
# Phase 5.17A owner decisions B19-B25 (business days, invoice cap, repeated rejection,
# acceptance-pack statement and GDPR evidence).
# --------------------------------------------------------------------------------------

#: B19 (answers both P6 clarifications clar-c0c9f3c13af1f6dc and clar-63f6172e067c6d6c).
B19_P6_FINAL_ACCEPTANCE_STATEMENT = (
    "P6 becomes eligible for invoicing immediately upon Final Acceptance, whether by an "
    "express Final Acceptance Certificate issued before the review deadline or by deemed "
    "acceptance upon expiry of the applicable review period. In all cases, M4 acceptance "
    "and complete Final Acceptance Pack delivery are mandatory prerequisites. Payment "
    "remains due within 30 calendar days following receipt of a valid invoice."
)

#: B20 (answer to clarification clar-92b960e9c5231cf6).
B20_NET_INVOICED_FORMULA = "Net Invoiced = Total Invoices − Valid Credit Notes"
B20_MAXIMUM_NET_INVOICED_USD = 480_000.0
B20_ADDITIONAL_INVOICE_FORMULA = "Additional Invoice = max(0, Earned Amount − Net Invoiced)"
B20_CREDIT_NOTE_RULE = (
    "A Credit Note must be documented, linked to the corrected accruals and applied only "
    "once; credits and refunds are not double-counted."
)

#: B21 (answer to clarification clar-6a1572c91b7aaf34).
B21_BUSINESS_DAY_DEFINITION = (
    "Business Day means any day from Monday to Friday, excluding statutory public holidays "
    "applicable in Berlin, Germany. All contractual dates and deadlines shall be calculated "
    "using the Europe/Berlin time zone."
)
B21_BUSINESS_DAY_RULE = (
    "The event day is excluded from every Business-Day period and counting starts on the "
    "next Business Day. For document review, correction, re-review, reconciliation and "
    "escalation deadlines the deadline is 17:00 Europe/Berlin on the last Business Day. "
    "The Severity 1 one-Business-Day restoration deadline ends at the corresponding local "
    "time on the next Business Day; the 4-hour Severity 1 response remains continuous. "
    "Calendar-day periods are unchanged."
)

#: B22 (answer to clarification clar-3d31703c9521380e).
B22_REVISION_TRACEABILITY_FIELDS = (
    "revision_index",
    "revision_number",
    "revision_label",
)
B22_OWNER_DECISION_HISTORY = (
    "B7 to B9 were first applied in Revision 3 and persist in every later revision; "
    "B10 to B12 were first applied in Revision 4 and persist in every later revision; "
    "B13 to B18 were first applied in Revision 6 and persist in every later revision; "
    "B19 to B25 are first applied in Revision 7 and persist in every later revision."
)

#: B23 (repeated rejection / remediation).  Not tied to an open clarification request.
B23_REPEATED_REJECTION_GROUNDS = (
    "a previously registered defect was not fully fixed",
    "the fix introduced a new material defect or regression",
    "a material defect objectively could not have been detected in the prior review",
    "the fix violated a related acceptance criterion or mandatory requirement",
)
B23_REPEATED_REJECTION_RULE = (
    "A repeated reasoned rejection is permitted only on one or more of the following "
    "grounds: (1) a previously registered defect was not fully fixed; (2) the fix "
    "introduced a new material defect or regression; (3) a material defect objectively "
    "could not have been detected in the prior review; or (4) the fix violated a related "
    "acceptance criterion or mandatory requirement. Each repeated rejection must describe "
    "the violation and cite the applicable criterion. Re-review must not introduce new "
    "requirements outside the agreed scope. The review, correction, re-review and "
    "escalation periods remain unchanged."
)

#: B24 (acceptance pack REQ-B-06).  The exact wording is used only while the current-run
#: state actually confirms that no real approval or external write has occurred.
B24_ACCEPTANCE_PACK_STATEMENT = (
    "TEST ONLY — This acceptance pack contains synthetic test evidence. As of its generation, "
    "no real customer approval, legal approval, external provisioning or Jira/Notion write "
    "has been performed under this synthetic scenario."
)

#: B25 (GDPR evidence).  A narrow statement of demonstrable controls; no compliance
#: certification claim is made.
B25_GDPR_EVIDENCE_STATEMENT = (
    "The synthetic scenario demonstrates selected data-protection controls, including data "
    "minimisation, maintenance of synthetic processing records, retention-period simulation "
    "and deletion-event logging. These demonstrations do not establish or certify "
    "compliance with the GDPR."
)

# --------------------------------------------------------------------------------------
# Phase 5.18 owner decisions CF-01 (repeated-rejection consistency) and CF-02 (zero
# external calls, including read-only calls).
# --------------------------------------------------------------------------------------

#: CF-02: SOWB-9 must prohibit every external call, including read-only calls, and use only
#: local synthetic data and simulation of integrations.  The statement is carried verbatim
#: by the SOW, commercial record, Blueprint, brief, evidence, plan and rendered surfaces.
CF02_EXTERNAL_CALL_POLICY_STATEMENT = (
    "Every SOWB-9 integration check uses only local synthetic data and simulation of "
    "integrations. No external call of any kind, including any read-only external call, and "
    "no external write, is permitted. Zero external calls and zero external writes apply to "
    "all validation, acceptance-pack and dry-run activities."
)

#: CF-01: no residual single-ground or previously-stated limitation may remain.
CF01_FORBIDDEN_RESIDUAL_PHRASES = (
    "stated non-conformities",
    "previously stated non-conformities",
    "non-conformities stated in the earlier rejection",
    "previously stated",
    "limited to the non-conformities stated",
)

CF01_OWNER_DECISION_RULE = (
    "A repeated reasoned rejection is permitted only on the B23 four grounds; every "
    "representation in the SOW, its Schedules, the acceptance process and the evidence must "
    "carry all four grounds with the description and applicable-criterion requirements, and "
    "no narrower limitation applies."
)

CF_OWNER_DECISION_IDS = ("CF-01", "CF-02")
CF_OWNER_DECISION_HISTORY = (
    "CF-01 and CF-02 were first applied in Revision 8 and persist in every later revision."
)

FORBIDDEN_LIABILITY_FORMULAS = (
    "100% of the fees",
    "fees paid or payable in the twelve months",
    "twelve months preceding the claim",
    "preceding the claim",
)


def _lower(value: Any) -> str:
    return " ".join(str(value or "").lower().split())


def _all_text(value: Any) -> list[str]:
    """Every string in a nested document/schedule value (used for residual-wording checks)."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _all_text(item)]
    if isinstance(value, (list, tuple)):
        return [text for item in value for text in _all_text(item)]
    return []


def _flat(value: Any) -> str:
    return " ".join(str(value or "").split())


def _has_exact(value: Any, statement: str) -> bool:
    return _flat(statement) in _flat(value)


def _segments(value: Any) -> list[str]:
    text = str(value or "")
    return [part.strip() for part in re.split(r"(?<=[.!?;])\s+|\n+", text) if part.strip()]


def _any(patterns: Iterable[str], text: str) -> bool:
    return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in patterns)


def _all(patterns: Iterable[str], text: str) -> bool:
    return all(re.search(pattern, text, flags=re.IGNORECASE) for pattern in patterns)


def _digit_variants(amount: float) -> set[str]:
    whole = round(float(amount))
    variants = {
        str(whole),
        f"{whole:,}",
        f"{whole}.00",
        f"{whole:,}.00",
    }
    if whole >= 1000:
        variants.add(f"{whole:,}".replace(",", " "))
    return variants


def _has_amount(text: Any, amount: float) -> bool:
    lowered = _lower(text)
    for variant in _digit_variants(amount):
        pattern = rf"(?<![\d,]){re.escape(variant)}(?![\d,])"
        if re.search(pattern, lowered):
            return True
    return False


def _numbers(text: Any) -> list[float]:
    values: list[float] = []
    for match in re.finditer(
        r"(?<![\d,])(\d{1,3}(?:[,\s]\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![\d,])",
        _lower(text),
    ):
        raw = match.group(1).replace(",", "").replace(" ", "")
        try:
            values.append(float(raw))
        except ValueError:  # pragma: no cover - defensive for malformed fixture text
            continue
    return values


def _has_amount_with(text: Any, amount: float, patterns: Iterable[str]) -> bool:
    return any(_has_amount(segment, amount) and _any(patterns, segment) for segment in _segments(text))


def _mentions_any_amount(text: Any, amounts: Iterable[float]) -> bool:
    return any(_has_amount(text, amount) for amount in amounts)


def _new_owner_decision_record(commercial: dict[str, Any]) -> bool:
    return bool(commercial.get("termination_reconciliation") or commercial.get("retention"))


def owner_decisions_5_15(commercial: dict[str, Any]) -> bool:
    """True when the record carries the Phase 5.15A owner decisions B10-B12.

    Historical Revision 3/4 rebuilds deliberately validate against their archived commercial
    records.  The B10-B12 text checks therefore run only for the new record; this keeps the
    historical rebuild hashes stable without weakening the active-record checks.
    """
    owner = commercial.get("owner_decisions") or {}
    return bool(
        str(commercial.get("commercial_record_version") or "")
        in {"5.15A-1", "5.16A-1", "5.17A-1", "5.18A-1", "5.20A-1", "5.20A1-1"}
        or str(owner.get("record_version") or "")
        in {"5.15A-1", "5.16A-1", "5.17A-1", "5.18A-1"}
        or commercial.get("hypercare_acceptance_demonstration")
    )


def owner_decisions_5_16(commercial: dict[str, Any]) -> bool:
    """True when the record carries the Phase 5.16A owner decisions B13-B18.

    A later Phase 5.17A record keeps B13-B18 and adds B19-B25, so the predicate is
    cumulative rather than tied to one exact record version.
    """
    owner = commercial.get("owner_decisions") or {}
    decisions = list(owner.get("decision_ids") or [])
    return bool(
        str(commercial.get("commercial_record_version") or "")
        in {"5.16A-1", "5.17A-1", "5.18A-1", "5.20A-1", "5.20A1-1"}
        and str(owner.get("record_version") or "")
        in {"5.16A-1", "5.17A-1", "5.18A-1"}
        and decisions
        and set(decisions[:6]) == {"B13", "B14", "B15", "B16", "B17", "B18"}
    )


def owner_decisions_5_17(commercial: dict[str, Any]) -> bool:
    """True when the record carries the Phase 5.17A owner decisions B19-B25.

    Later records (5.18A-1 and later) keep B19-B25, so the predicate is cumulative.  The
    decisions may be followed by CF-01/CF-02 instead of being the final seven entries.
    """
    owner = commercial.get("owner_decisions") or {}
    decisions = list(owner.get("decision_ids") or [])
    return bool(
        str(commercial.get("commercial_record_version") or "")
        in {"5.17A-1", "5.18A-1", "5.20A-1", "5.20A1-1"}
        and str(owner.get("record_version") or "") in {"5.17A-1", "5.18A-1"}
        and decisions
        and {"B19", "B20", "B21", "B22", "B23", "B24", "B25"}.issubset(set(decisions))
    )


def owner_decisions_5_18(commercial: dict[str, Any]) -> bool:
    """True when the record carries the Phase 5.18 owner decisions CF-01 and CF-02."""
    owner = commercial.get("owner_decisions") or {}
    decisions = list(owner.get("decision_ids") or [])
    return bool(
        str(commercial.get("commercial_record_version") or "")
        in {"5.18A-1", "5.20A-1", "5.20A1-1"}
        and str(owner.get("record_version") or "") == "5.18A-1"
        and {"CF-01", "CF-02"}.issubset(set(decisions))
    )


def owner_decisions_5_20a(commercial: dict[str, Any]) -> bool:
    """True for the Phase 5.20A Revision 9 commercial records.

    Both the original 5.20A-1 intermediate record and the corrected 5.20A1-1
    record carry OD-2/OD-3 and the B28 transfer; the user-facing revision stays
    Revision 9 / index 8.
    """
    return str(commercial.get("commercial_record_version") or "") in {
        "5.20A-1",
        "5.20A1-1",
    }


def owner_decisions_5_20a1(commercial: dict[str, Any]) -> bool:
    """True only for the corrected Phase 5.20A1 Revision 9 commercial record."""
    return str(commercial.get("commercial_record_version") or "") == "5.20A1-1"


# --------------------------------------------------------------------------------------
# Structured commercial-parameter validation
# --------------------------------------------------------------------------------------


def _concept_list_contains(values: Iterable[Any], required: str) -> bool:
    wanted = _lower(required)
    for value in values:
        lowered = _lower(value)
        if wanted in lowered or lowered in wanted:
            return True
    return False


def _validate_b10_b12_commercial_record(commercial: dict[str, Any]) -> list[str]:
    """Validate the structured Phase 5.15A owner decisions B10-B12."""
    errors: list[str] = []
    owner = commercial.get("owner_decisions") or {}
    owner_version = str(owner.get("record_version") or "")
    if owner_version not in {"5.15A-1", "5.16A-1", "5.17A-1", "5.18A-1"}:
        errors.append(
            "owner decision record version must be 5.15A-1, 5.16A-1, 5.17A-1 or 5.18A-1"
        )
    if owner_version == "5.15A-1":
        if list(owner.get("decision_ids") or []) != ["B10", "B11", "B12"]:
            errors.append("owner decision record must list B10, B11 and B12")
    elif owner_version in {"5.16A-1", "5.17A-1", "5.18A-1"}:
        decisions = list(owner.get("decision_ids") or [])
        if decisions[:6] != ["B13", "B14", "B15", "B16", "B17", "B18"]:
            errors.append("owner decision record must list B13 to B18")
        if owner_version in {"5.17A-1", "5.18A-1"} and decisions[6:13] != [
            "B19", "B20", "B21", "B22", "B23", "B24", "B25"
        ]:
            errors.append("owner decision record must list B19 to B25 after B13 to B18")
        if owner_version == "5.18A-1" and decisions[13:] != ["CF-01", "CF-02"]:
            errors.append("owner decision record must list CF-01 and CF-02 after B19 to B25")
        preserved = list(owner.get("prior_decision_ids_preserved") or [])
        if not {"B10", "B11", "B12"} <= set(preserved):
            errors.append("owner decision record must preserve B10, B11 and B12")
    if owner.get("synthetic") is not True or owner.get("is_real_approval") is not False:
        errors.append("owner decision record must be synthetic and not a real approval")
    links = owner.get("clarification_links") or {}
    prior_links = owner.get("prior_clarification_links") or {}
    if owner_version == "5.15A-1":
        if links.get("B10") != "clar-27044a5c96ee520f":
            errors.append("B10 must link to clarification clar-27044a5c96ee520f")
        if links.get("B11") != "clar-973239f3b694b20c":
            errors.append("B11 must link to clarification clar-973239f3b694b20c")
    else:
        if links.get("B13") != "clar-3de6027021e7a282":
            errors.append("B13 must link to clarification clar-3de6027021e7a282")
        if links.get("B14") != "clar-11d9a3a2664814fe":
            errors.append("B14 must link to clarification clar-11d9a3a2664814fe")
        if prior_links.get("B10") != "clar-27044a5c96ee520f":
            errors.append("prior B10 clarification link must be preserved")
        if prior_links.get("B11") != "clar-973239f3b694b20c":
            errors.append("prior B11 clarification link must be preserved")

    payments = commercial.get("payments") or []
    if not payments or not _has_exact(
        (payments[0] or {}).get("trigger"), B10_P1_TRIGGER_STATEMENT
    ):
        errors.append(
            "B10 P1 trigger must contain the approved exact P1 earning statement"
        )
    trigger_rule = _lower(commercial.get("payment_trigger_rule"))
    for required, label in (
        ("p1", "P1"),
        ("p6", "P6"),
        ("final acceptance", "Final Acceptance"),
        ("six triggers", "six triggers"),
    ):
        if required not in trigger_rule:
            errors.append(f"B10 permitted-trigger rule must clarify {label}")
    if (
        "only m1, m2, m3, or m4" in trigger_rule
        or "only m1, m2, m3 or m4" in trigger_rule
    ):
        errors.append(
            "B10 permitted-trigger rule must not limit every trigger to M1-M4 (P1 and P6 "
            "are not milestone payments)"
        )

    p1 = (commercial.get("termination_reconciliation") or {}).get("p1") or {}
    if _flat(p1.get("earning_statement")) != _flat(B10_P1_TRIGGER_STATEMENT):
        errors.append("B10 structured P1 earning statement must use the approved exact text")
    if p1.get("no_separate_offline_demonstration_required") is not True:
        errors.append("B10 must record that no separate offline demonstration is required")

    reconciliation = (
        (commercial.get("termination_reconciliation") or {}).get("reconciliation") or {}
    )
    if int(reconciliation.get("final_reconciliation_deadline_business_days") or 0) != (
        B11_RECONCILIATION_DEADLINE_BUSINESS_DAYS
    ):
        errors.append("B11 final reconciliation deadline must be ten (10) Business Days")
    deadline_basis = _lower(reconciliation.get("final_reconciliation_deadline_basis"))
    if "effective date" not in deadline_basis or "termination for convenience" not in deadline_basis:
        errors.append(
            "B11 final reconciliation deadline must run from the effective date of termination "
            "for convenience"
        )
    if _flat(reconciliation.get("final_reconciliation_statement")) != _flat(
        B11_FINAL_RECONCILIATION_STATEMENT
    ):
        errors.append(
            "B11 final reconciliation statement must use the approved exact text"
        )
    if reconciliation.get("late_reconciliation_does_not_extend_refund_deadline") is not True:
        errors.append("B11 must record that late reconciliation does not extend the refund deadline")

    demonstration = commercial.get("hypercare_acceptance_demonstration") or {}
    if demonstration.get("story") != "SOWB-13" or demonstration.get("milestone") != "M4":
        errors.append("B12 acceptance demonstration must be for SOWB-13 in M4")
    if not _any((r"controlled\s+synthetic\s+simulation",), _lower(demonstration.get("mechanism"))):
        errors.append("B12 must record a controlled synthetic simulation")
    context = _lower(demonstration.get("context"))
    if "isolated" not in context or "test" not in context:
        errors.append("B12 simulation must be isolated and in a test context")
    prohibited = [
        _lower(item) for item in demonstration.get("prohibited_effects") or []
    ]
    for required in (
        "actual hypercare",
        "warranty",
        "final acceptance",
        "p5",
        "p6",
        "production records",
        "external integrations",
    ):
        if not any(required in item for item in prohibited):
            errors.append(f"B12 prohibited effect missing: {required}")
    if str(demonstration.get("sole_start_point") or "") != "Final Acceptance":
        errors.append("B12 must record Final Acceptance as the sole start point")
    return errors


def _validate_b13_b18_commercial_record(commercial: dict[str, Any]) -> list[str]:
    """Validate the structured Phase 5.16A owner decisions B13-B18."""
    errors: list[str] = []
    owner = commercial.get("owner_decisions") or {}
    links = owner.get("clarification_links") or {}
    if links.get("B13") != "clar-3de6027021e7a282":
        errors.append("B13 must link to clarification clar-3de6027021e7a282")
    if links.get("B14") != "clar-11d9a3a2664814fe":
        errors.append("B14 must link to clarification clar-11d9a3a2664814fe")

    individual = commercial.get("individual_story_acceptance") or {}
    if list(individual.get("stories") or []) != list(B13_STORIES):
        errors.append("B13 must cover SOWB-10, SOWB-11 and SOWB-12")
    if int(individual.get("customer_review_business_days") or 0) != B13_REVIEW_BUSINESS_DAYS:
        errors.append("B13 customer review must be five (5) Business Days")
    if int(individual.get("rejection_fix_business_days") or 0) != B13_FIX_BUSINESS_DAYS:
        errors.append("B13 correction period must be ten (10) Business Days")
    if int(individual.get("resubmission_review_business_days") or 0) != B13_REREVIEW_BUSINESS_DAYS:
        errors.append("B13 resubmission review must be five (5) Business Days")
    if int(individual.get("escalation_business_days") or 0) != B13_ESCALATION_BUSINESS_DAYS:
        errors.append("B13 escalation period must be two (2) additional Business Days")
    if individual.get("deemed_acceptance_is_financial_confirmation") is not False:
        errors.append("B13 deemed acceptance must not be a financial confirmation of story points")
    if individual.get("is_m4_acceptance") is not False or individual.get("is_final_acceptance") is not False:
        errors.append("B13 individual story acceptance must not be M4 or Final Acceptance")
    if individual.get("authorises_p5_or_p6") is not False:
        errors.append("B13 individual story acceptance must not authorise P5 or P6")
    if "accepted together with m4" not in _lower(individual.get("sowb_13_acceptance")):
        errors.append("B13 must record that SOWB-13 is accepted together with M4")
    if "no separate preliminary acceptance" not in _lower(individual.get("sowb_13_acceptance")):
        errors.append("B13 must record that SOWB-13 needs no separate preliminary acceptance")
    if "prior milestones" not in _lower(individual.get("prior_stories_prerequisite")):
        errors.append("B13 must confirm SOWB-1 to SOWB-9 through prior milestone acceptance")
    if "story id" not in _lower(individual.get("recording")) or "timestamp" not in _lower(
        individual.get("recording")
    ):
        errors.append("B13 must record decisions with story ID and timestamp")

    third_party = commercial.get("third_party_costs") or {}
    if str(third_party.get("statement") or "").strip() != B14_THIRD_PARTY_COST_STATEMENT:
        errors.append("B14 structured statement must use the approved exact third-party-cost text")
    if third_party.get("no_double_recovery") is not True:
        errors.append("B14 must record no double recovery")
    if abs(float(third_party.get("maximum_aggregate_earned_usd") or 0.0) - 480000.0) > 0.01:
        errors.append("B14 third-party costs must remain within the USD 480,000 maximum")

    schedule = commercial.get("delivery_schedule") or {}
    ranges = [
        (
            str(item.get("milestone")),
            int(item.get("start") or 0),
            int(item.get("end") or 0),
            int(item.get("duration_weeks") or 0),
        )
        for item in schedule.get("work_week_ranges") or []
    ]
    if ranges != list(B16_WORK_WEEK_RANGES):
        errors.append("B16 delivery weeks must be M1 1-3, M2 4-7, M3 8-12 and M4 13-16")
    if int(schedule.get("total_work_weeks") or 0) != B16_TOTAL_WORK_WEEKS:
        errors.append("B16 total delivery work weeks must be 16")
    if schedule.get("acceptance_correction_rereview_periods_included") is not True:
        errors.append("B16 contractual review periods must be included in the calendar schedule")
    if schedule.get("parallel_activities_not_double_counted") is not True:
        errors.append("B16 parallel activities must not be double-counted")
    if "clause 7" not in _lower(schedule.get("other_schedule_changes")):
        errors.append("B16 other schedule changes must use Clause 7")

    final_review = commercial.get("final_acceptance_review") or {}
    if int(final_review.get("review_period_business_days") or 0) != B16_ACCEPTANCE_REVIEW_BUSINESS_DAYS:
        errors.append("B17 Final Acceptance review must be ten (10) Business Days")
    if str(final_review.get("exact_wording") or "").strip() != B17_FINAL_ACCEPTANCE_REVIEW_STATEMENT:
        errors.append("B17 Final Acceptance review must use the approved exact wording")
    if "later of" not in _lower(final_review.get("commencement")):
        errors.append("B17 review period must start on the later of M4 acceptance and pack delivery")
    if "remains valid" not in _lower(final_review.get("early_pack")):
        errors.append("B17 a pack delivered before M4 acceptance must remain valid if current and complete")

    retention = commercial.get("retention") or {}
    simulation = retention.get("simulation") or {}
    if simulation.get("allowed") is not True:
        errors.append("B18 must allow an isolated time simulation")
    if "isolated" not in _lower(simulation.get("context")):
        errors.append("B18 simulation must be in an isolated test context")
    verifies = " ".join(_lower(item) for item in simulation.get("verifies") or [])
    for required in (
        "retention-period expiry",
        "mandatory deletion",
        "temporary archiving",
        "deletion-event logging",
    ):
        if required not in verifies:
            errors.append(f"B18 simulation must verify {required}")
    must_not = " ".join(_lower(item) for item in simulation.get("must_not") or [])
    for required in ("change actual retention periods", "delete working data", "create final acceptance"):
        if required not in must_not:
            errors.append(f"B18 simulation must not {required}")
    if int(retention.get("final_acceptance_days") or 0) != B18_RETENTION_DAYS[0]:
        errors.append("B18 must keep 90 calendar days after Final Acceptance")
    if int(retention.get("early_termination_days") or 0) != B18_RETENTION_DAYS[1]:
        errors.append("B18 must keep 30 calendar days after early termination")
    if retention.get("mandatory_final_deletion") is not True:
        errors.append("B18 final deletion must remain mandatory")
    return errors


def _validate_b19_b25_commercial_record(commercial: dict[str, Any]) -> list[str]:
    """Validate the structured Phase 5.17A owner decisions B19-B25."""
    errors: list[str] = []
    owner = commercial.get("owner_decisions") or {}
    links = owner.get("clarification_links") or {}
    for decision, request_id in (
        ("B19", "clar-c0c9f3c13af1f6dc"),
        ("B20", "clar-92b960e9c5231cf6"),
        ("B21", "clar-6a1572c91b7aaf34"),
        ("B22", "clar-3d31703c9521380e"),
    ):
        if links.get(decision) != request_id:
            errors.append(f"{decision} must link to clarification {request_id}")
    if (owner.get("secondary_clarification_links") or {}).get("B19") != (
        "clar-63f6172e067c6d6c"
    ):
        errors.append("B19 must also link to clarification clar-63f6172e067c6d6c")

    invoicing = commercial.get("final_acceptance_invoicing") or {}
    if str(invoicing.get("statement") or "").strip() != B19_P6_FINAL_ACCEPTANCE_STATEMENT:
        errors.append("B19 structured statement must use the approved exact P6 wording")
    if invoicing.get("eligible_immediately_on_final_acceptance") is not True:
        errors.append("B19 must make P6 immediately eligible on Final Acceptance")
    if invoicing.get("express_certificate_before_deadline") is not True:
        errors.append("B19 must permit an express Final Acceptance Certificate before the deadline")
    if invoicing.get("deemed_acceptance_on_expiry") is not True:
        errors.append("B19 must permit deemed acceptance on expiry of the review period")
    prerequisites = " ".join(
        _lower(item) for item in invoicing.get("prerequisites") or []
    )
    if "m4 acceptance" not in prerequisites or "final acceptance pack" not in prerequisites:
        errors.append("B19 must record M4 acceptance and complete pack delivery as prerequisites")
    if int(invoicing.get("payment_due_calendar_days_after_valid_invoice") or 0) != 30:
        errors.append("B19 must keep payment due within 30 calendar days of a valid invoice")
    payments = commercial.get("payments") or []
    if not payments or str((payments[-1] or {}).get("trigger") or "").strip() != (
        B19_P6_FINAL_ACCEPTANCE_STATEMENT
    ):
        errors.append("B19 P6 payment-schedule trigger must use the approved exact wording")
    trigger_rule = str(commercial.get("payment_trigger_rule") or "")
    if B19_P6_FINAL_ACCEPTANCE_STATEMENT not in trigger_rule:
        errors.append("B19 payment_trigger_rule must carry the approved exact P6 wording")
    final_definition = str(commercial.get("final_acceptance_definition") or "")
    if B19_P6_FINAL_ACCEPTANCE_STATEMENT not in final_definition:
        errors.append("B19 final_acceptance_definition must carry the approved exact P6 wording")
    if "Final Acceptance remains the sole trigger" not in final_definition and (
        "sole trigger" not in final_definition
    ):
        errors.append("B19 must keep Final Acceptance as the P6 trigger")

    invoice_cap = commercial.get("invoice_cap") or {}
    if str(invoice_cap.get("net_invoiced_formula") or "").strip() != B20_NET_INVOICED_FORMULA:
        errors.append("B20 must record the exact Net Invoiced formula")
    if abs(
        float(invoice_cap.get("maximum_net_invoiced_usd") or 0.0)
        - B20_MAXIMUM_NET_INVOICED_USD
    ) > 0.01:
        errors.append("B20 maximum net invoiced must be USD 480,000")
    if str(invoice_cap.get("additional_invoice_formula") or "").strip() != (
        B20_ADDITIONAL_INVOICE_FORMULA
    ):
        errors.append("B20 must record the exact Additional Invoice formula")
    if invoice_cap.get("additional_invoice_cannot_breach_net_cap") is not True:
        errors.append("B20 must prohibit an additional invoice that breaches the Net Invoiced cap")
    if invoice_cap.get("valid_credit_note_documented") is not True:
        errors.append("B20 must require a documented Credit Note")
    if invoice_cap.get("valid_credit_note_linked_to_corrected_accruals") is not True:
        errors.append("B20 must link each Credit Note to corrected accruals")
    if invoice_cap.get("no_double_counting_of_credits_or_refunds") is not True:
        errors.append("B20 must prohibit double-counting credits or refunds")
    if str(invoice_cap.get("credit_note_rule") or "").strip() != B20_CREDIT_NOTE_RULE:
        errors.append("B20 must record the approved Credit Note rule")
    if abs(float(invoice_cap.get("earned_amount_max_usd") or 0.0) - 480_000.0) > 0.01:
        errors.append("B20 must keep the earned amount capped at USD 480,000")

    business_day = commercial.get("business_day") or {}
    if str(business_day.get("definition") or "").strip() != B21_BUSINESS_DAY_DEFINITION:
        errors.append("B21 must use the approved exact Business Day definition")
    if str(business_day.get("timezone") or "") != "Europe/Berlin":
        errors.append("B21 timezone must be Europe/Berlin")
    if business_day.get("event_day_excluded") is not True:
        errors.append("B21 must exclude the event day from Business-Day periods")
    if business_day.get("count_starts_next_business_day") is not True:
        errors.append("B21 must start counting on the next Business Day")
    if str(business_day.get("document_deadline_local_time") or "") != "17:00":
        errors.append("B21 document deadlines must end at 17:00 Europe/Berlin")
    if business_day.get("severity_1_response_continuous") is not True:
        errors.append("B21 must keep the 4-hour Severity 1 response continuous")
    if business_day.get("calendar_day_periods_unchanged") is not True:
        errors.append("B21 must keep calendar-day periods unchanged")
    for year, expected_dates in BERLIN_PUBLIC_HOLIDAY_TABLE.items():
        recorded = tuple(str(item) for item in business_day.get(f"holidays_{year}") or [])
        if recorded != expected_dates:
            errors.append(f"B21 Berlin holiday table for {year} is incomplete or inaccurate")
    if "corresponding local time" not in _lower(business_day.get("severity_1_restoration")):
        errors.append("B21 must use the corresponding local time on the next Business Day for restoration")

    traceability = commercial.get("revision_traceability") or {}
    if owner_decisions_5_20a(commercial):
        expected_index, expected_number, expected_label = 8, 9, "Revision 9"
    elif owner_decisions_5_18(commercial):
        expected_index, expected_number, expected_label = 7, 8, "Revision 8"
    else:
        expected_index, expected_number, expected_label = 6, 7, "Revision 7"
    if int(traceability.get("current_revision_index") or -1) != expected_index:
        errors.append(
            f"B22 current revision index must be {expected_index} (0-based)"
        )
    if int(traceability.get("current_revision_number") or 0) != expected_number:
        errors.append(
            f"B22 current revision number must be {expected_number} (1-based)"
        )
    if str(traceability.get("current_revision_label") or "") != expected_label:
        errors.append(f"B22 current revision label must be {expected_label!r}")
    history = " ".join(
        str(item.get("decision_group") or "") + " " + str(item.get("first_applied_revision") or "")
        for item in traceability.get("decision_application_history") or []
    )
    for required in ("B7", "B9", "B10", "B12", "B13", "B18", "B19", "B25"):
        if required not in history:
            errors.append(f"B22 decision history missing {required}")
    if owner_decisions_5_18(commercial):
        for required in ("CF-01", "CF-02"):
            if required not in history:
                errors.append(f"B22 decision history missing {required}")
    if traceability.get("no_retroactive_change_to_history") is not True:
        errors.append("B22 must not retroactively change historical decisions or audit entries")

    repeated = commercial.get("repeated_rejection") or {}
    grounds = " ".join(_lower(item) for item in repeated.get("grounds") or [])
    for required in (
        "not fully fixed",
        "new material defect or regression",
        "could not have been detected",
        "violated a related acceptance criterion",
    ):
        if required not in grounds:
            errors.append(f"B23 repeated-rejection grounds missing: {required}")
    if repeated.get("must_describe_violation") is not True:
        errors.append("B23 repeated rejection must describe the violation")
    if repeated.get("must_cite_applicable_criterion") is not True:
        errors.append("B23 repeated rejection must cite the applicable criterion")
    if repeated.get("no_new_requirements_outside_scope") is not True:
        errors.append("B23 re-review must not introduce requirements outside agreed scope")
    applies_to = " ".join(_lower(item) for item in repeated.get("applies_to") or [])
    for required in ("individual stories", "milestone acceptance", "final acceptance"):
        if required not in applies_to:
            errors.append(f"B23 must apply to {required}")
    if repeated.get("periods_unchanged") is not True:
        errors.append("B23 must keep the review, fix and escalation periods")
    if owner_decisions_5_18(commercial) and repeated.get("four_grounds_only") is not True:
        errors.append("B23/CF-01 must record that the four grounds are exhaustive")

    statement = commercial.get("acceptance_pack_statement") or {}
    if str(statement.get("statement") or "").strip() != B24_ACCEPTANCE_PACK_STATEMENT:
        errors.append("B24 must use the approved exact acceptance-pack statement")
    for flag in (
        "real_customer_approval",
        "legal_approval",
        "external_provisioning",
        "jira_notion_write",
    ):
        if statement.get(flag) is not False:
            errors.append(f"B24 current-run flag {flag} must be false")
    if statement.get("confirmed_by_current_run_state") is not True:
        errors.append("B24 statement must be confirmed by actual current-run data")
    if statement.get("dynamic_at_generation") is not True:
        errors.append("B24 wording must reflect actual state at generation time")

    gdpr = commercial.get("gdpr_evidence") or {}
    if str(gdpr.get("statement") or "").strip() != B25_GDPR_EVIDENCE_STATEMENT:
        errors.append("B25 must use the approved exact GDPR evidence wording")
    if gdpr.get("claims_compliance_or_certification") is not False:
        errors.append("B25 must not claim GDPR compliance or certification")
    demonstrated = " ".join(_lower(item) for item in gdpr.get("demonstrated_controls") or [])
    for required in (
        "data minimisation",
        "synthetic processing records",
        "retention-period simulation",
        "deletion-event logging",
    ):
        if required not in demonstrated:
            errors.append(f"B25 demonstrated controls missing: {required}")
    for flag in ("dpo_fixture_preserved", "dpia_fixture_preserved", "synthetic_limits_preserved"):
        if gdpr.get(flag) is not True:
            errors.append(f"B25 must preserve {flag}")
    return errors


def _validate_cf01_cf02_commercial_record(commercial: dict[str, Any]) -> list[str]:
    """Validate the structured Phase 5.18 owner decisions CF-01 and CF-02."""
    errors: list[str] = []
    owner = commercial.get("owner_decisions") or {}
    decisions = list(owner.get("decision_ids") or [])
    for required in CF_OWNER_DECISION_IDS:
        if required not in decisions:
            errors.append(f"CF owner decisions missing {required}")

    repeated = commercial.get("repeated_rejection") or {}
    if list(repeated.get("grounds") or []) != list(B23_REPEATED_REJECTION_GROUNDS):
        errors.append("CF-01 must keep exactly the four B23 repeated-rejection grounds")

    policy = commercial.get("external_calls_policy") or {}
    if str(policy.get("statement") or "").strip() != CF02_EXTERNAL_CALL_POLICY_STATEMENT:
        errors.append("CF-02 must use the approved exact zero-external-calls statement")
    if policy.get("prohibits_external_calls") is not True:
        errors.append("CF-02 must prohibit external calls")
    if policy.get("includes_read_only_calls") is not True:
        errors.append("CF-02 must include read-only external calls in the prohibition")
    if policy.get("zero_external_calls") is not True:
        errors.append("CF-02 must require zero external calls")
    if policy.get("zero_external_writes") is not True:
        errors.append("CF-02 must require zero external writes")
    if policy.get("external_access_permitted") is not False:
        errors.append("CF-02 must forbid external access")
    if policy.get("local_synthetic_data_only") is not True:
        errors.append("CF-02 must require local synthetic data only")
    if policy.get("integration_simulation_only") is not True:
        errors.append("CF-02 must require simulation of integrations only")
    for field in ("acceptance_process", "final_acceptance_definition"):
        if CF02_EXTERNAL_CALL_POLICY_STATEMENT not in str(
            commercial.get(field) or ""
        ):
            errors.append(f"CF-02 commercial {field} must carry the exact policy statement")
    history = " ".join(
        str(item.get("decision_group") or "") + " " + str(item.get("first_applied_revision") or "")
        for item in (commercial.get("revision_traceability") or {}).get(
            "decision_application_history"
        )
        or []
    )
    for required in CF_OWNER_DECISION_IDS:
        if required not in history:
            errors.append(f"CF revision traceability missing {required}")
    return errors


def validate_commercial_record(
    commercial: dict[str, Any], *, require_current: bool = False
) -> list[str]:
    """Validate the B7/B8/B9/B10-B12 structured record against the owner decisions.

    This is the parameter side of the text-to-parameter checks.  A failure here means the
    commercial fixture itself no longer records the owner decision; a failure in
    :func:`consistency_findings` means the SOW text no longer matches the fixture.  Historical
    archived records are accepted for deterministic rebuilds; the active validation passes
    ``require_current=True`` so the active record must be the current version.
    """
    errors: list[str] = []
    if not _new_owner_decision_record(commercial):
        return errors
    version = str(commercial.get("commercial_record_version") or "")
    if require_current and version != COMMERCIAL_RECORD_VERSION:
        errors.append(
            f"commercial_record_version must be {COMMERCIAL_RECORD_VERSION!r}"
        )
    if version not in SUPPORTED_COMMERCIAL_RECORD_VERSIONS:
        errors.append(
            "commercial_record_version must be one of "
            f"{', '.join(SUPPORTED_COMMERCIAL_RECORD_VERSIONS)}"
        )

    liability = commercial.get("liability") or {}
    if abs(float(liability.get("general_cap_usd") or 0.0) - B7_GENERAL_CAP_USD) > 0.01:
        errors.append("B7 general cap must be USD 480,000")
    if abs(float(liability.get("increased_aggregate_cap_usd") or 0.0) - B7_INCREASED_CAP_USD) > 0.01:
        errors.append("B7 increased aggregate cap must be USD 960,000")
    if abs(float(liability.get("total_limited_liability_cap_usd") or 0.0) - B7_TOTAL_CAP_USD) > 0.01:
        errors.append("B7 total limited liability cap across all categories must be USD 960,000")
    if liability.get("caps_additive") is not False:
        errors.append("B7 caps must be recorded as non-additive")
    if liability.get("same_damage_counted_once") is not True:
        errors.append("B7 must record that the same damage is counted once")
    if liability.get("caps_fixed_independent_of_payments") is not True:
        errors.append("B7 caps must be fixed and independent of payments made")
    if liability.get("increased_aggregate_combined") is not True:
        errors.append("B7 increased cap must be one combined aggregate for the three categories")
    categories = set(liability.get("increased_aggregate_categories") or [])
    if categories != set(B7_INCREASED_CATEGORIES):
        errors.append(
            "B7 increased-cap categories must be exactly data-protection, IP and confidentiality"
        )
    exceptions = liability.get("excluded_heads") or []
    for required in B7_EXCEPTIONS:
        if not _concept_list_contains(exceptions, required):
            errors.append(f"B7 exception missing: {required}")
    ip_statement = str(liability.get("intellectual_property_liability_statement") or "")
    if version in {"5.14B-1", "5.15A-1", "5.16A-1", "5.17A-1"} and ip_statement.strip() != APPROVED_IP_LIABILITY_STATEMENT:
        errors.append(
            "B7 intellectual-property liability summary must use the approved exact Phase 5.14B "
            "text (B7 combined non-additive USD 960,000 cap, Clause 9.4 exceptions, single recovery)"
        )
    cap_basis = _lower(liability.get("cap_basis"))
    for forbidden in FORBIDDEN_LIABILITY_FORMULAS:
        if forbidden in cap_basis:
            errors.append(f"B7 cap basis must not contain the fees formula {forbidden!r}")

    termination = commercial.get("termination_reconciliation") or {}
    p1 = termination.get("p1") or {}
    if abs(float(p1.get("amount_usd") or 0.0) - B8_P1_USD) > 0.01:
        errors.append("B8 P1 must be USD 48,000")
    if p1.get("standalone_mobilisation_fee") is not True:
        errors.append("B8 P1 must be a standalone mobilisation fee")
    if p1.get("conditions_conjunctive") is not True:
        errors.append("B8 P1 must require both kick-off and initial Blueprint recording")
    if p1.get("fully_earned_once_conditions_met") is not True:
        errors.append("B8 P1 must be fully earned once both conditions are met")
    if (
        p1.get("non_refundable_solely_due_to_early_termination_after_conditions") is not True
    ):
        errors.append(
            "B8 P1 must be non-refundable solely due to early termination after both conditions"
        )
    conditions = " ".join(str(item) for item in p1.get("earning_conditions") or []).lower()
    if "kick-off" not in conditions or "blueprint" not in conditions:
        errors.append("B8 P1 earning conditions must include kick-off and Blueprint recording")
    if abs(float(termination.get("maximum_aggregate_earned_usd") or 0.0) - B8_MAX_EARNED_USD) > 0.01:
        errors.append("B8 maximum aggregate earned must be USD 480,000")
    if termination.get("no_double_counting") is not True:
        errors.append("B8 must record no double counting")
    milestone_fees = {
        str(item.get("milestone")): item for item in termination.get("milestone_fees") or []
    }
    for milestone, expected in B8_MILESTONE_FEES.items():
        actual = milestone_fees.get(milestone) or {}
        if actual.get("payment_id") != expected["payment_id"]:
            errors.append(f"B8 milestone {milestone} payment id must be {expected['payment_id']}")
        if abs(float(actual.get("amount_usd") or 0.0) - expected["amount_usd"]) > 0.01:
            errors.append(f"B8 milestone {milestone} fee must be {expected['amount_usd']}")
        if int(actual.get("story_points") or 0) != expected["story_points"]:
            errors.append(
                f"B8 milestone {milestone} story points must be {expected['story_points']}"
            )
    reconciliation = termination.get("reconciliation") or {}
    tracked = {str(item).lower() for item in reconciliation.get("track_separately") or []}
    if tracked != {"earned", "invoiced", "credited", "paid", "refunded"}:
        errors.append("B8 must track earned, invoiced, credited, paid and refunded separately")
    if "additional invoice" not in _lower(reconciliation.get("positive_balance")):
        errors.append("B8 positive balance must require an additional invoice")
    if "no invoice" not in _lower(reconciliation.get("zero_balance")):
        errors.append("B8 zero balance must require no invoice")
    if "credit note" not in _lower(reconciliation.get("negative_balance")):
        errors.append("B8 negative balance must require a Credit Note")
    if int(reconciliation.get("overpayment_refund_days") or 0) != B8_REFUND_DAYS:
        errors.append("B8 overpayment refund must be due within 30 calendar days")
    refund_basis = _lower(reconciliation.get("overpayment_refund_basis"))
    if owner_decisions_5_15(commercial):
        if (
            "earlier of" not in refund_basis
            or "delivery" not in refund_basis
            or "expiry" not in refund_basis
            or "ten-business-day" not in refund_basis.replace("ten business day", "ten-business-day")
        ):
            errors.append(
                "B11 refund period must run from the earlier of delivery of the final "
                "reconciliation statement or expiry of the ten-Business-Day period"
            )
    elif "final reconciliation" not in refund_basis:
        errors.append("B8 refund period must run after final reconciliation")
    if reconciliation.get("no_carry_forward") is not True:
        errors.append("B8 must forbid carry-forward to future projects")

    if owner_decisions_5_15(commercial):
        errors.extend(_validate_b10_b12_commercial_record(commercial))
    if owner_decisions_5_16(commercial):
        errors.extend(_validate_b13_b18_commercial_record(commercial))
    if owner_decisions_5_17(commercial):
        errors.extend(_validate_b19_b25_commercial_record(commercial))
    if owner_decisions_5_18(commercial):
        errors.extend(_validate_cf01_cf02_commercial_record(commercial))

    retention = commercial.get("retention") or {}
    if int(retention.get("final_acceptance_days") or 0) != B9_RETENTION_FA_DAYS:
        errors.append("B9 retention after Final Acceptance must be 90 calendar days")
    if int(retention.get("early_termination_days") or 0) != B9_RETENTION_TERMINATION_DAYS:
        errors.append("B9 retention after early termination must be 30 calendar days")
    if retention.get("earlier_period_applies") is not True:
        errors.append("B9 retention must apply the earlier applicable period")
    if retention.get("archiving_intermediate_only") is not True:
        errors.append("B9 archiving must be allowed only as an intermediate step")
    if retention.get("deletion_logged_in_audit_trail") is not True:
        errors.append("B9 deletion must be logged in the audit trail")

    service_levels = commercial.get("service_levels") or {}
    if abs(float(service_levels.get("availability_percent") or 0.0) - B9_AVAILABILITY_PERCENT) > 0.01:
        errors.append("B9 must keep availability at 99.0%")
    severity = service_levels.get("severity_1") or {}
    definition = " ".join(str(item) for item in severity.get("definition") or []).lower()
    for required in (
        "unavailability",
        "data loss",
        "critical function",
        "workaround",
    ):
        if required not in definition:
            errors.append(f"B9 severity 1 definition must include {required!r}")
    if "service manager" not in _lower(severity.get("initial_classifier")):
        errors.append("B9 severity 1 must be classified initially by the responsible Service Manager")
    if "higher" not in _lower(severity.get("dispute_rule")):
        errors.append("B9 disputed criticality must apply the higher classification")
    if int(severity.get("response_hours") or 0) != B9_SEVERITY1_RESPONSE_HOURS:
        errors.append("B9 severity 1 response must remain 4 hours")
    if int(severity.get("restoration_business_days") or 0) != B9_SEVERITY1_RESTORATION_BUSINESS_DAYS:
        errors.append("B9 severity 1 restoration must remain 1 Business Day")
    if "incident registration" not in _lower(severity.get("measured_from")):
        errors.append("B9 severity 1 SLA must run from incident registration")
    if service_levels.get("monetary_service_credits") is not False:
        errors.append("B9 must keep the no-monetary-service-credits position")
    if service_levels.get("separate_monthly_run_fee") is not False:
        errors.append("B9 must keep the no-separate-monthly-run-fee position")

    precedence = commercial.get("precedence") or []
    if [str(item) for item in precedence] != list(B9_PRECEDENCE):
        errors.append("B9 precedence must be Signature Page -> Schedule 2 -> SOW clauses -> Schedule 1 -> Blueprint")

    if int(commercial.get("hypercare_days") or 0) != B9_HYPERCARE_DAYS:
        errors.append("B9 must keep hypercare at 30 calendar days")
    if int(commercial.get("warranty_days") or 0) != B9_WARRANTY_DAYS:
        errors.append("B9 must keep the warranty at 90 calendar days")
    return errors


# --------------------------------------------------------------------------------------
# B7/B8/B9 text patterns (equivalent formulations, not one exact phrase)
# --------------------------------------------------------------------------------------

GENERAL_CONTEXT = (
    r"\bgeneral\b",
    r"cap|capped|ceiling|limit|fixed",
)
INCREASED_CONTEXT = (
    r"data[- ]protection",
    r"intellectual[- ]property",
    r"\bip\s+(?:infringement|breach)",
    r"confidentiality",
)
CAP_CONTEXT = (r"cap|capped|ceiling|limit|fixed|aggregate",)
NON_ADDITIVE_PATTERNS = (
    r"caps?\s+(?:do|does|shall|will)\s+not\s+(?:add|be\s+additive|be\s+cumulative)",
    r"\bnot\s+additive\b",
    r"\bnon[- ]additive\b",
    r"\bnot\s+cumulative\b",
    r"\bnot\s+additional\s+to\b",
    r"\bsub[- ]limit\s+within\b",
    r"(?:total|combined|aggregate)[^.]{0,100}(?:will|shall|does)\s+not\s+exceed\s+(?:usd\s*)?960,?000",
    r"(?:total|combined)[^.]{0,100}(?:capped|limited)\s+at\s+(?:usd\s*)?960,?000",
)
SAME_DAMAGE_PATTERNS = (
    r"same\s+damage[^.]{0,80}(?:counted|recovered)[^.]{0,30}(?:only\s+)?once",
    r"no\s+double\s+(?:recovery|counting)",
    r"may\s+not\s+be\s+recovered\s+twice",
    r"recovered\s+only\s+once",
    r"counted\s+only\s+once",
    r"(?:shall|may|will)\s+not\s+be\s+recovered\s+more\s+than\s+once",
)
INDEPENDENT_OF_PAYMENTS_PATTERNS = (
    r"(?:fixed|cap|amounts?)[^.]{0,100}(?:independent\s+of|not\s+depend(?:ent)?\s+on)[^.]{0,50}payments?",
    r"(?:cap|amounts?)[^.]{0,100}(?:does|shall|will)\s+not\s+(?:vary|change|increase)[^.]{0,60}(?:payments?|amounts?\s+paid)",
    r"independent\s+of\s+(?:any\s+)?(?:payments?|amounts?\s+paid)",
)
EXCEPTION_PATTERNS = {
    "gross negligence": (
        r"gross(?:ly)?\s+neglig(?:ence|ent)",
        r"gross\s+negligence",
    ),
    "wilful misconduct": (r"wil{1,2}ful\s+misconduct",),
    "death or personal injury": (
        r"death\s+or\s+(?:personal\s+|bodily\s+)?injury",
        r"death\s+or\s+bodily\s+harm",
    ),
    "law prohibition": (
        r"(?:limitation|liability)[^.]{0,120}(?:prohibited|not\s+permitted)[^.]{0,60}(?:applicable\s+)?law",
        r"where\s+(?:such\s+)?limitation\s+is\s+(?:prohibited|not\s+permitted)[^.]{0,60}law",
        r"liability\s+to\s+the\s+extent\s+that\s+limitation\s+is\s+prohibited",
    ),
}
UNCAPPED_CATEGORY_PATTERNS = (
    r"not\s+capped",
    r"\buncapped\b",
    r"no\s+separate\s+ceil(?:ing|ure)",
    r"outside\s+the\s+(?:fixed\s+)?(?:general\s+)?cap",
    r"excluded\s+from\s+the\s+(?:fixed\s+)?(?:general\s+)?(?:usd\s*)?480,?000\s+cap",
)
NEGATION_PATTERNS = (
    r"\bnot\b",
    r"\bnever\b",
    r"\bno\b",
    r"\bdoes\s+not\b",
    r"\bdo\s+not\b",
    r"\bshall\s+not\b",
    r"\bwill\s+not\b",
)
ADDITIVE_ASSERTION_PATTERNS = (
    r"caps?\s+(?:add|are\s+additive|are\s+cumulative|become\s+additive)"
    r"[^.;]{0,50}(?:to\s+)?(?:usd\s*)?1,?440,?000",
    r"(?:total|aggregate)[^.;]{0,50}(?:is|becomes|reaches|equals|of)\s*"
    r"(?:usd\s*)?1,?440,?000",
    r"(?:usd\s*)?1,?440,?000[^.;]{0,50}(?:total|aggregate)\s+"
    r"(?:cap|ceiling|liability|exposure)",
)


def _additive_assertion(text: Any) -> bool:
    return _any(ADDITIVE_ASSERTION_PATTERNS, str(text or ""))



NO_MONETARY_CREDITS_PATTERNS = (
    r"\bno\s+(?:monetary\s+)?service\s+credits?\b",
    r"\bservice\s+credits?\s+(?:do|does|shall|will)\s+not\s+(?:apply|arise|accrue|become\s+payable)",
    r"\bthere\s+(?:are|is)\s+no\s+(?:monetary\s+)?service\s+credits?\b",
)
NO_MONTHLY_RUN_FEE_PATTERNS = (
    r"\bno\s+(?:separate\s+)?monthly\s+run\s+fee\b",
    r"\b(?:a\s+)?separate\s+monthly\s+run\s+fee\s+(?:does|shall|will)\s+not\s+(?:apply|exist|arise)",
    r"\bwithout\s+(?:a\s+)?(?:separate\s+)?monthly\s+run\s+fee\b",
)
MONETARY_SERVICE_CREDIT_FORMULAS = (
    r"service\s+credits?\s+(?:are|shall\s+be|will\s+be)\s+limited\s+to",
    r"service\s+credits?[^.]{0,60}\d+(?:\.\d+)?\s*%",
    r"\d+(?:\.\d+)?\s*%[^.]{0,60}service\s+credits?",
    r"monthly\s+run\s+fee[^.]{0,60}\d+(?:\.\d+)?\s*%",
)

HYPERCARE_START_FA_PATTERNS = (
    r"hypercare(?:\s+period)?\s+(?:starts?|begins?|commences?|runs?)\s+(?:on|upon|from|at)\s+final acceptance",
    r"final acceptance\s+(?:starts?|begins?|triggers?|commences?)\s+(?:the\s+)?(?:\d+\s*[- ]?\s*calendar[- ]day\s+)?hypercare",
    r"hypercare\s+(?:is\s+)?(?:triggered|started)\s+(?:on|by|upon)\s+final acceptance",
)
HYPERCARE_DURATION_PATTERNS = (
    r"\b30[- ]calendar[- ]day\b",
    r"\b30\s+calendar\s+days?\b",
)
WARRANTY_START_FA_PATTERNS = (
    r"warranty(?:\s+period)?\s+(?:starts?|begins?|commences?|runs?)\s+(?:on|upon|from|at)\s+final acceptance",
    r"final\s+acceptance\s+(?:starts?|begins?|triggers?|commences?)\s+(?:the\s+)?(?:\d+\s*[- ]?\s*calendar[- ]day\s+)?warranty",
    r"(?:90[- ]calendar[- ]day|90\s+calendar\s+days?)[^.]{0,100}(?:from|after|commencing\s+on|starting\s+on)\s+final acceptance",
)
WARRANTY_DURATION_PATTERNS = (
    r"\b90[- ]calendar[- ]day\b",
    r"\b90\s+calendar\s+days?\b",
)
INTERMEDIATE_NO_START_PATTERNS = (
    r"intermediate\s+milestone\s+acceptance\s+(?:does\s+not|doesn't|shall\s+not|will\s+not|never)\s+(?:start|begin|trigger|commence)",
    r"intermediate\s+milestone\s+acceptance\s+(?:starts?|begins?|triggers?|commences?)\s+neither\b",
    r"no\s+(?:earlier\s+|prior\s+)?(?:intermediate\s+)?milestone\s+acceptance\s+(?:starts?|begins?|triggers?|commences?)",
    r"acceptance\s+of\s+m1[^.]{0,100}(?:starts?|begins?|triggers?|commences?)\s+neither\b",
    r"only\s+final\s+acceptance\s+(?:starts?|begins?|triggers?|commences?)[^.]{0,120}(?:hypercare|warranty)",
    r"final\s+acceptance\s+is\s+the\s+(?:sole|single)\s+(?:start\s+point|trigger)[^.]{0,100}(?:hypercare|warranty)",
)
NO_WARRANTY_PRECONDITION_PATTERNS = (
    r"final\s+acceptance\s+(?:is\s+)?not\s+(?:be\s+)?(?:conditional|dependent|contingent)\s+(?:on|upon)\b",
    r"final\s+acceptance\s+(?:does|shall|will)\s+not\s+depend\s+(?:on|upon)\b",
    r"(?:the\s+)?(?:start\s+of\s+the\s+)?warranty(?:\s+start)?\s+(?:and|or|nor)\s+payment\s+(?:is|are)\s+not\s+(?:a\s+)?(?:conditions?|preconditions?|requirements?)\b",
    r"neither\s+(?:the\s+)?(?:start\s+of\s+the\s+)?warranty(?:\s+start)?\s+nor\s+payment\s+is\s+a\s+(?:condition|precondition|requirement)\b",
    r"final\s+acceptance\s+is\s+independent\s+of\s+(?:the\s+)?(?:start\s+of\s+the\s+)?warranty\s+and\s+payment\b",
)
AFFIRMATIVE_WARRANTY_PRECONDITION_PATTERNS = (
    r"final\s+acceptance\s+(?:is|shall\s+be)\s+conditional\s+(?:on|upon)\b",
    r"final\s+acceptance\s+(?:depends|is\s+dependent)\s+(?:on|upon)\s+(?:the\s+)?(?:start\s+of\s+the\s+)?warranty",
    r"warranty\s+start\s+(?:is|shall\s+be)\s+a\s+(?:condition|precondition)\s+(?:to|for)\s+final\s+acceptance",
)

P1_CONDITION_PATTERNS = (
    r"kick[- ]?off",
    r"blueprint",
    r"\binitial\b",
    r"record(?:ed|ing)",
)
P1_FEE_PATTERNS = (
    r"standalone\s+(?:mobilisation|mobilization)\s+fee",
    r"standalone\s+fee",
    r"fully\s+earned",
    r"non[- ]?refundable",
    r"solely\s+due\s+to\s+early\s+termination",
)
P1_NON_REFUNDABLE_PATTERN = r"non[- ]?refundable[^.]{0,120}(?:solely\s+due\s+to\s+early\s+termination|early\s+termination)"
EARNED_COMPONENT_PATTERNS = {
    "accepted milestones": (r"fully\s+accepted|accepted\s+milestones?",),
    "pro-rata": (r"pro[- ]?rata",),
    "P6 conditions": (r"p6", r"final\s+acceptance", r"acceptance[- ]pack"),
    "third-party costs": (
        r"third[- ]party\s+costs?",
        r"(?:non[- ]?refundable|non[- ]?cancellable)",
        r"actual\s+cost",
    ),
}
RECONCILIATION_PATTERNS = {
    "additional invoice": (
        r"additional\s+invoice|invoice\s+for\s+the\s+difference|invoices?\s+the\s+difference",
    ),
    "no invoice": (r"no\s+invoice",),
    "credit note": (r"credit\s+note",),
    "refund period": (
        r"(?:30|thirty\s*\(30\))\s+calendar\s+days",
        r"final\s+reconciliation",
    ),
    "overpayment": (
        r"(?:(?:actually\s+paid|paid|actually\s+received)[^.]{0,80}"
        r"(?:above|exceeds?|more\s+than)[^.]{0,40}earned"
        r"|overpayment[^.]{0,100}(?:returned|refunded|repaid))",
    ),
    "no carry-forward": (
        r"no\s+carry[- ]?forward|not\s+be\s+carried\s+forward"
        r"|no[^.]{0,80}carried\s+(?:forward|into)",
    ),
    "track separately": (
        r"earned[^.]{0,80}invoiced[^.]{0,80}credited[^.]{0,80}paid[^.]{0,80}refunded",
        r"earned,\s*invoiced,\s*credited,\s*paid(?:\s+and\s+|\s*,\s*)refunded",
    ),
    "no double counting": (
        r"no\s+double\s+counting|without\s+double\s+counting"
        r"|no\s+amount[^.]{0,60}counted\s+(?:more\s+than\s+once|twice)",
    ),
}
OLD_NON_CREDIT_CONTRADICTION = r"earned[^.]{0,100}not\s+credited"

RETENTION_PATTERNS = {
    "90 days after Final Acceptance": (
        r"90\s+calendar\s+days?\s+(?:after|from)\s+final\s+acceptance",
        r"final\s+acceptance[^.]{0,60}90\s+calendar\s+days?",
    ),
    "30 days after early termination": (
        r"30\s+calendar\s+days?\s+(?:after|from)\s+(?:early\s+|a\s+)?termination",
        r"(?:early\s+)?termination[^.]{0,60}30\s+calendar\s+days?",
    ),
    "earlier period": (
        r"whichever\s+(?:applicable\s+)?period\s+occurs\s+earlier",
        r"whichever\s+is\s+earlier",
        r"the\s+earlier\s+of\s+(?:those|the)\s+(?:two\s+)?(?:periods|deadlines|dates)",
    ),
    "archiving intermediate": (
        r"archiving[^.]{0,100}(?:intermediate|transitional)[^.]{0,80}(?:before|prior\s+to)[^.]{0,40}deletion",
        r"archiving[^.]{0,100}does\s+not\s+replace[^.]{0,40}deletion",
    ),
    "deletion logged": (
        r"deletion[^.]{0,80}audit\s+trail",
        r"audit\s+trail[^.]{0,80}deletion",
    ),
}
SEVERITY_DEFINITION_PATTERNS = {
    "total system unavailability": (
        r"(?:total|complete|entire)\s+(?:system\s+)?unavailability",
        r"unavailability\s+of\s+the\s+(?:entire|whole)\s+system",
        r"the\s+system\s+is\s+unavailable\s+in\s+total",
    ),
    "critical data loss or corruption": (
        r"critical\s+data\s+(?:loss|corruption)",
        r"(?:loss|corruption)\s+of\s+critical\s+data",
    ),
    "critical function without workaround": (
        r"critical\s+function[^.]{0,80}(?:unavailable|unavailability)",
        r"(?:unavailable|unavailability)[^.]{0,80}critical\s+function",
    ),
    "no acceptable workaround": (r"no\s+acceptable\s+workaround",),
}
SEVERITY_CLASSIFICATION_PATTERNS = {
    "Service Manager initial classifier": (
        r"responsible\s+service\s+manager",
        r"(?:initial(?:ly)?\s+(?:classif|determin)|(?:classif|determin)[^.]{0,80}initial(?:ly)?)",
    ),
    "higher criticality on dispute": (
        r"(?:disput|disagree)[^.]{0,100}(?:higher|greater)[^.]{0,60}(?:criticality|severity)",
        r"(?:higher|greater)[^.]{0,60}(?:criticality|severity)[^.]{0,100}(?:disput|disagreement|pending\s+agreement)",
    ),
}
SEVERITY_SLA_FROM_REGISTRATION_PATTERNS = (
    r"(?:from|after|measured\s+from)[^.]{0,40}(?:incident(?:'s)?\s+registration|registration\s+of\s+the\s+incident)",
    r"incident(?:'s)?\s+registration[^.]{0,60}(?:clock|starts?|measured)",
)
RESPONSE_4_HOUR_PATTERNS = (r"4[- ]hour(?:s)?\s+response", r"response[^.]{0,40}4\s+hours?")
RESTORATION_1_DAY_PATTERNS = (
    r"(?:1|one)[- ]business[- ]day\s+restoration",
    r"restoration[^.]{0,40}(?:1|one)\s+business\s+day",
)


def _liability_text_findings(
    clauses: dict[str, str], commercial: dict[str, Any]
) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    liability = commercial.get("liability") or {}
    general = float(liability.get("general_cap_usd") or 0.0)
    increased = float(liability.get("increased_aggregate_cap_usd") or 0.0)
    total_cap = float(liability.get("total_limited_liability_cap_usd") or 0.0)
    clause9 = clauses.get("9", "")
    segments9 = _segments(clause9)

    def add(description: str, remediation: str) -> None:
        findings.append({"location": "9", "description": description, "remediation": remediation})

    general_ok = any(
        _has_amount(segment, general) and _any(GENERAL_CONTEXT, segment) for segment in segments9
    )
    increased_ok = any(
        _has_amount(segment, increased)
        and _any(INCREASED_CONTEXT, segment)
        and _any(CAP_CONTEXT, segment)
        for segment in segments9
    )
    non_additive_ok = _any(NON_ADDITIVE_PATTERNS, clause9) and _has_amount(clause9, total_cap)
    additive_assertion = _additive_assertion(clause9)
    missing: list[str] = []
    if not general_ok:
        missing.append(f"the general cap of USD {general:,.0f}")
    if not increased_ok:
        missing.append(
            f"the combined increased aggregate cap of USD {increased:,.0f} for "
            "data-protection, IP and confidentiality breaches"
        )
    if not non_additive_ok and not additive_assertion:
        missing.append(
            f"the non-additive total ceiling of USD {total_cap:,.0f} across all categories"
        )
    if not _any(SAME_DAMAGE_PATTERNS, clause9):
        missing.append("the rule that the same damage is counted once")
    if not _any(INDEPENDENT_OF_PAYMENTS_PATTERNS, clause9):
        missing.append("the rule that the fixed caps are independent of payments made")
    if missing:
        add(
            "Clause 9 does not state the agreed B7 liability position: " + "; ".join(missing) + ".",
            "State the agreed general and combined increased caps, their non-additive total, "
            "single recovery and independence from payments.",
        )
    general_wrong = any(
        _any((r"\bgeneral\b",), segment)
        and _any(CAP_CONTEXT, segment)
        and any(value >= 1000 for value in _numbers(segment))
        and not _has_amount(segment, general)
        for segment in segments9
    )
    if general_wrong and general_ok:
        add(
            "Clause 9 states a different amount for the general liability cap.",
            "Use the general cap exactly as recorded in the structured commercial parameters.",
        )
    if additive_assertion:
        add(
            "Clause 9 asserts an additive total of USD 1,440,000 instead of the agreed combined "
            "USD 960,000 ceiling.",
            "Remove the additive total; the caps do not add to USD 1,440,000.",
        )
    exceptions_missing = [
        label
        for label, patterns in EXCEPTION_PATTERNS.items()
        if not _any(patterns, clause9)
    ]
    if exceptions_missing:
        add(
            "Clause 9 does not preserve the required exception(s): "
            + ", ".join(exceptions_missing)
            + ".",
            "Keep the agreed exceptions to the liability caps.",
        )
    if _any(UNCAPPED_CATEGORY_PATTERNS, clause9) and _any(
        (r"data[- ]protection", r"intellectual[- ]property", r"confidentiality"), clause9
    ):
        add(
            "Clause 9 still treats data-protection, IP or confidentiality breaches as uncapped "
            "or outside the agreed aggregate.",
            "Bring those categories inside the combined USD 960,000 aggregate.",
        )
    exception_match = re.search(
        r"9\.4\s+Exceptions\..*?(?=\s+9\.5\b|$)", clause9, flags=re.IGNORECASE | re.DOTALL
    )
    exception_segment = exception_match.group(0) if exception_match else ""
    if exception_segment and _any(
        (r"data[- ]protection", r"intellectual[- ]property", r"confidentiality"),
        exception_segment,
    ):
        add(
            "Clause 9.4 treats data-protection, intellectual-property or confidentiality "
            "breaches as an exception to the caps, contradicting the combined USD 960,000 "
            "aggregate.",
            "Keep those three categories inside the combined cap and retain only the agreed "
            "exceptions (gross negligence, wilful misconduct, death/personal injury, mandatory law).",
        )
    for forbidden in FORBIDDEN_LIABILITY_FORMULAS:
        if forbidden in _lower(clause9):
            add(
                f"Clause 9 contains the forbidden fees-based liability formula {forbidden!r}.",
                "Use only the agreed fixed caps.",
            )
    return findings


def _has_liability_summary_categories(text: Any) -> bool:
    lowered = _lower(text)
    return all(
        re.search(pattern, lowered)
        for pattern in (
            r"data[- ]protection",
            r"intellectual[- ]property|\bip\b",
            r"confidentiality",
        )
    )


def _liability_summary_problems(
    text: Any,
    commercial: dict[str, Any],
    *,
    require_general: bool,
    require_total: bool,
    require_same_damage: bool,
    require_exceptions: bool = False,
) -> list[str]:
    """Check one derived liability summary against the structured commercial parameters."""
    liability = commercial.get("liability") or {}
    general = float(liability.get("general_cap_usd") or 0.0)
    increased = float(liability.get("increased_aggregate_cap_usd") or 0.0)
    total = float(liability.get("total_limited_liability_cap_usd") or 0.0)
    problems: list[str] = []
    if require_general and not _has_amount(text, general):
        problems.append(f"the fixed general cap of USD {general:,.0f}")
    if not _has_amount(text, increased):
        problems.append(f"the combined increased aggregate cap of USD {increased:,.0f}")
    if require_total and not _has_amount(text, total):
        problems.append(f"the total limited liability ceiling of USD {total:,.0f}")
    if not _has_liability_summary_categories(text):
        problems.append("data-protection, intellectual-property and confidentiality categories")
    if not _any(NON_ADDITIVE_PATTERNS, text):
        problems.append("the non-additive/combined character of the caps")
    if require_same_damage and not _any(SAME_DAMAGE_PATTERNS, text):
        problems.append("the rule that the same damage is recovered only once")
    if require_exceptions and not (
        _any((r"clause\s+9\.4",), text)
        or sum(1 for patterns in EXCEPTION_PATTERNS.values() if _any(patterns, text)) >= 3
    ):
        problems.append("the Clause 9.4 exceptions (or a reference to them)")
    if _any(UNCAPPED_CATEGORY_PATTERNS, text):
        problems.append("an uncapped/outside-the-cap statement for the three capped categories")
    if _additive_assertion(text):
        problems.append("an additive USD 1,440,000 total")
    for segment in _segments(text):
        if not _has_liability_summary_categories(segment):
            continue
        if not _any((r"\bcap|capped|ceiling|aggregate",), segment):
            continue
        if _any(NEGATION_PATTERNS, segment):
            continue
        disallowed = sorted(
            {
                value
                for value in _numbers(segment)
                if value >= 1000
                and value not in {general, increased, total, 1_440_000.0}
            }
        )
        if disallowed:
            problems.append(
                "an unapproved liability cap amount "
                + ", ".join(f"USD {value:,.0f}" for value in disallowed)
            )
    return problems


def _derived_liability_summary_findings(
    document: dict[str, Any], commercial: dict[str, Any]
) -> list[dict[str, str]]:
    """Check the structured and narrative fields derived from the commercial record.

    Revision 3 failed because the free-text ``intellectual_property`` summary contradicted
    Clause 9 / Clause 14.5 / Schedule 2 while every clause-level check passed.  These checks
    cover the other derived text in the same document, so a contradiction is caught before any
    Critic call rather than by the Critic.
    """
    findings: list[dict[str, str]] = []
    reminder = (
        "Synchronise this field from the approved structured commercial parameters and render "
        "it again; do not hand-edit one summary."
    )

    def add(location: str, description: str) -> None:
        findings.append(
            {"location": location, "description": description, "remediation": reminder}
        )

    intellectual_property = str(document.get("intellectual_property") or "")
    has_ip_liability_summary = bool(
        APPROVED_IP_LIABILITY_STATEMENT in intellectual_property
        or re.search(
            r"(?im)^\s*liability[^\n]*(?:intellectual[- ]property|infringement)?[^\n]*"
            r"(?:cap|limitation)",
            intellectual_property,
        )
        or any(
            re.search(r"intellectual[- ]property", part, flags=re.IGNORECASE)
            and re.search(r"\bcap|liability", part, flags=re.IGNORECASE)
            and re.search(r"outside|no separate|uncapped|excluded", part, flags=re.IGNORECASE)
            for part in re.split(r"\n\s*\n", intellectual_property)
        )
    )
    if has_ip_liability_summary:
        problems = _liability_summary_problems(
            intellectual_property,
            commercial,
            require_general=False,
            require_total=False,
            require_same_damage=True,
            require_exceptions=True,
        )
        if APPROVED_IP_LIABILITY_STATEMENT not in intellectual_property:
            problems.insert(
                0,
                "the owner-approved exact IP liability statement required by B7/Phase 5.14B",
            )
        if problems:
            add(
                "intellectual_property",
                "The structured intellectual-property summary does not match the commercial "
                "record: " + "; ".join(dict.fromkeys(problems)) + ".",
            )

    executive_summary = str(document.get("executive_summary") or "")
    liability_bullet = next(
        (
            line.strip()
            for line in executive_summary.splitlines()
            if re.match(r"^\s*-?\s*Liability\s*:", line, flags=re.IGNORECASE)
        ),
        "",
    )
    if liability_bullet:
        problems = _liability_summary_problems(
            liability_bullet,
            commercial,
            require_general=True,
            require_total=True,
            require_same_damage=True,
        )
        if problems:
            add(
                "executive_summary",
                "The executive-summary liability bullet contradicts the commercial record: "
                + "; ".join(dict.fromkeys(problems))
                + ".",
            )

    for index, note in enumerate(document.get("compliance_notes") or []):
        text = str(note or "")
        if not re.search(
            r"\bliability\b|general liability cap|combined increased aggregate cap",
            text,
            flags=re.IGNORECASE,
        ) or not re.search(r"(?:USD\s*)?(?:480,?000|960,?000)", text, flags=re.IGNORECASE):
            continue
        problems = _liability_summary_problems(
            text,
            commercial,
            require_general=True,
            require_total=True,
            require_same_damage=False,
        )
        if problems:
            add(
                f"compliance_notes[{index}]",
                "A compliance note contradicts the commercial record: "
                + "; ".join(dict.fromkeys(problems))
                + ".",
            )

    clause14 = next(
        (
            str(clause.get("body") or "")
            for clause in document.get("clauses") or []
            if str(clause.get("number")) == "14"
        ),
        "",
    )
    clause_14_5 = next(
        (
            part.strip()
            for part in re.split(r"\n\s*\n", clause14)
            if part.strip().startswith("14.5")
        ),
        "",
    )
    if clause_14_5:
        contradictions = _liability_summary_problems(
            clause_14_5,
            commercial,
            require_general=False,
            require_total=False,
            require_same_damage=False,
        )
        # Clause 14.5 is a cross-reference, not a full restatement.  It is acceptable for it
        # not to repeat the caps, but it must point at Clause 9 and must not contradict it.
        contradictions = [
            item
            for item in contradictions
            if item
            not in {
                f"the combined increased aggregate cap of USD {float((commercial.get('liability') or {}).get('increased_aggregate_cap_usd') or 0.0):,.0f}",
                "data-protection, intellectual-property and confidentiality categories",
                "the non-additive/combined character of the caps",
            }
        ]
        if not re.search(r"clause\s+9(?:\.2)?|usd\s*960,?000", clause_14_5, flags=re.IGNORECASE):
            contradictions.append("a reference to Clause 9.2 or the combined USD 960,000 cap")
        if contradictions:
            add(
                "14.5",
                "Clause 14.5 contradicts the commercial record: "
                + "; ".join(dict.fromkeys(contradictions))
                + ".",
            )
    return findings


def _termination_text_findings(
    clauses: dict[str, str], commercial: dict[str, Any]
) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    clause15 = clauses.get("15", "")
    termination = commercial.get("termination_reconciliation") or {}
    p1_amount = float((termination.get("p1") or {}).get("amount_usd") or B8_P1_USD)
    max_earned = float(termination.get("maximum_aggregate_earned_usd") or B8_MAX_EARNED_USD)

    def add(description: str, remediation: str) -> None:
        findings.append({"location": "15", "description": description, "remediation": remediation})

    p1_problems: list[str] = []
    if not _has_amount(clause15, p1_amount):
        p1_problems.append(f"the USD {p1_amount:,.0f} amount")
    if not _all(P1_CONDITION_PATTERNS, _lower(clause15)):
        p1_problems.append("both the kick-off and initial Blueprint recording conditions")
    if not _any(
        (r"standalone\s+(?:mobilisation|mobilization)\s+fee", r"standalone\s+fee"), clause15
    ):
        p1_problems.append("the standalone mobilisation-fee character")
    if not _any((r"fully\s+earned",), clause15):
        p1_problems.append("that P1 is fully earned once both conditions are met")
    if not _any((P1_NON_REFUNDABLE_PATTERN,), clause15):
        p1_problems.append("that P1 is non-refundable solely due to early termination after both conditions")
    if p1_problems:
        add(
            "Clause 15 does not state the agreed B8 P1 position: " + "; ".join(p1_problems) + ".",
            "State P1's standalone fee, both cumulative earning conditions and the "
            "non-refund rule.",
        )

    earned_missing = [
        label
        for label, patterns in EARNED_COMPONENT_PATTERNS.items()
        if not _all(patterns, _lower(clause15))
    ]
    if earned_missing:
        add(
            "Clause 15 does not state the earned component(s): " + ", ".join(earned_missing) + ".",
            "State every earned component without double counting.",
        )
    reconciliation_missing = [
        label
        for label, patterns in RECONCILIATION_PATTERNS.items()
        if not _all(patterns, _lower(clause15))
    ]
    if not _has_amount(clause15, max_earned) or not _any(
        (r"maximum|maximum\s+aggregate|aggregate\s+earned",), clause15
    ):
        reconciliation_missing.append(f"the USD {max_earned:,.0f} maximum aggregate earned cap")
    if reconciliation_missing:
        add(
            "Clause 15 does not state the B8 final-reconciliation position: "
            + ", ".join(reconciliation_missing)
            + ".",
            "State the maximum earned cap, positive/zero/negative balance rules, refund "
            "timing, separate tracking and no carry-forward.",
        )
    if re.search(OLD_NON_CREDIT_CONTRADICTION, _lower(clause15)):
        add(
            "Clause 15 still says earned fees are not credited, which conflicts with the final "
            "reconciliation and Credit Note rule.",
            "Replace the old non-credit wording with the B8 reconciliation.",
        )
    return findings


def _retention_text_findings(clauses: dict[str, str]) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    clause10 = clauses.get("10", "")
    missing = [
        label for label, patterns in RETENTION_PATTERNS.items() if not _any(patterns, clause10)
    ]
    if missing:
        findings.append(
            {
                "location": "10",
                "description": "Clause 10 does not state the B9 retention rule(s): "
                + ", ".join(missing)
                + ".",
                "remediation": (
                    "State the 90-day Final Acceptance period, the 30-day early-termination "
                    "period, the earlier-period rule, transitional archiving and audit logging."
                ),
            }
        )
    return findings


def _severity_text_findings(clauses: dict[str, str]) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    clause6 = clauses.get("6", "")
    missing: list[str] = []
    for label, patterns in SEVERITY_DEFINITION_PATTERNS.items():
        if not _any(patterns, clause6):
            missing.append(f"Severity 1 definition element {label!r}")
    for label, patterns in SEVERITY_CLASSIFICATION_PATTERNS.items():
        if not _all(patterns, _lower(clause6)):
            missing.append(f"incident-classification rule {label!r}")
    if not _any(SEVERITY_SLA_FROM_REGISTRATION_PATTERNS, clause6):
        missing.append("the rule that the Severity 1 SLA runs from incident registration")
    if not _any(RESPONSE_4_HOUR_PATTERNS, clause6):
        missing.append("the 4-hour Severity 1 response")
    if not _any(RESTORATION_1_DAY_PATTERNS, clause6):
        missing.append("the 1-business-day Severity 1 restoration")
    if not re.search(r"99\.0\s*%", clause6):
        missing.append("the 99.0% availability target")
    if not _any(HYPERCARE_START_FA_PATTERNS, clause6) or not _any(
        HYPERCARE_DURATION_PATTERNS, clause6
    ):
        missing.append("the 30-calendar-day hypercare starting on Final Acceptance")
    if missing:
        findings.append(
            {
                "location": "6",
                "description": "Clause 6 does not keep the B9 service-level position: "
                + "; ".join(missing)
                + ".",
                "remediation": "Apply the agreed Severity 1 definition, classification and SLA parameters.",
            }
        )
    return findings


def _precedence_ranks(clause17: str) -> list[tuple[str, int]]:
    lowered = _lower(clause17)
    patterns = (
        ("signature page", (r"signature\s+page",)),
        (
            "Schedule 2",
            (r"schedule\s*2",),
        ),
        (
            "substantive SOW clauses",
            (
                r"substantive\s+(?:sow|statement\s+of\s+work)\s+clauses",
                r"clauses\s+of\s+(?:this\s+)?(?:sow|statement\s+of\s+work)",
                r"(?:sow|statement\s+of\s+work)\s+(?:substantive\s+)?clauses",
            ),
        ),
        (
            "Schedule 1",
            (r"schedule\s*1",),
        ),
        ("fixed Blueprint", (r"fixed\s+blueprint", r"sowb-blueprint-001")),
    )
    found: list[tuple[str, int]] = []
    for label, candidates in patterns:
        positions = [
            match.start()
            for pattern in candidates
            for match in [re.search(pattern, lowered)]
            if match
        ]
        if not positions:
            return []
        found.append((label, min(positions)))
    return found


def _precedence_text_findings(clauses: dict[str, str]) -> list[dict[str, str]]:
    clause17 = clauses.get("17", "")
    ranks = _precedence_ranks(clause17)
    if len(ranks) != 5 or any(
        left[1] >= right[1] for left, right in itertools.pairwise(ranks)
    ):
        return [
            {
                "location": "17",
                "description": (
                    "Clause 17 does not rank Signature Page -> Schedule 2 -> substantive SOW "
                    "clauses -> Schedule 1 -> fixed Blueprint."
                ),
                "remediation": (
                    "Rank the substantive SOW clauses between Schedule 2 and Schedule 1 without "
                    "changing the relative order of the other ranks."
                ),
            }
        ]
    return []


def _schedule_2_findings(
    document: dict[str, Any], commercial: dict[str, Any]
) -> list[dict[str, str]]:
    schedules = {
        str(item.get("schedule") or item.get("id") or ""): item
        for item in document.get("schedules") or []
        if isinstance(item, dict)
    }
    schedule2 = schedules.get("2") or schedules.get("Schedule 2")
    if not isinstance(schedule2, dict):
        return [
            {
                "location": "Schedule 2",
                "description": "The SOW does not attach Schedule 2 (Commercial Terms).",
                "remediation": "Attach the approved Schedule 2 generated from the structured parameters.",
            }
        ]
    liability = commercial["liability"]
    termination = commercial["termination_reconciliation"]
    checks = (
        (
            "liability_cap_usd",
            liability["general_cap_usd"],
            "general liability cap",
        ),
        (
            "liability_increased_aggregate_cap_usd",
            liability["increased_aggregate_cap_usd"],
            "increased aggregate cap",
        ),
        (
            "liability_total_limited_liability_cap_usd",
            liability["total_limited_liability_cap_usd"],
            "total limited liability cap",
        ),
        (
            "liability_caps_are_additive",
            liability["caps_additive"],
            "non-additive caps",
        ),
        (
            "liability_same_damage_counted_once",
            liability["same_damage_counted_once"],
            "same damage counted once",
        ),
        (
            "liability_caps_fixed_independent_of_payments",
            liability["caps_fixed_independent_of_payments"],
            "caps independent of payments",
        ),
        (
            "maximum_aggregate_earned_usd",
            termination["maximum_aggregate_earned_usd"],
            "maximum aggregate earned",
        ),
        (
            "p1_mobilisation_fee_usd",
            termination["p1"]["amount_usd"],
            "P1 mobilisation fee",
        ),
    )
    mismatches = [
        label
        for key, expected, label in checks
        if schedule2.get(key) != expected
    ]
    if "termination_reconciliation" not in schedule2:
        mismatches.append("final-reconciliation rule")
    if (
        "liability_increased_aggregate_categories" not in schedule2
        or {
            str(item)
            for item in schedule2.get("liability_increased_aggregate_categories") or []
        }
        != set(liability.get("increased_aggregate_categories") or [])
    ):
        mismatches.append("increased-cap categories")
    if (
        "liability_exception_heads" not in schedule2
        or {
            str(item) for item in schedule2.get("liability_exception_heads") or []
        }
        != set(liability.get("excluded_heads") or [])
    ):
        mismatches.append("liability exceptions")
    basis = _lower(schedule2.get("liability_cap_basis"))
    if "not additive" not in basis and "non-additive" not in basis:
        mismatches.append("non-additive cap basis")
    if _additive_assertion(str(schedule2.get("liability_cap_basis") or "")):
        mismatches.append("additive USD 1,440,000 cap basis")
    if mismatches:
        return [
            {
                "location": "Schedule 2",
                "description": (
                    "Schedule 2 does not reflect the B7/B8 structured parameters: "
                    + ", ".join(mismatches)
                    + "."
                ),
                "remediation": "Regenerate Schedule 2 from the agreed structured commercial parameters.",
            }
        ]
    return []


def _payment_schedule_findings(
    document: dict[str, Any], commercial: dict[str, Any]
) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    payments = {
        str(payment.get("id") or payment.get("name") or ""): payment
        for payment in document.get("payment_schedule") or []
        if isinstance(payment, dict)
    }
    p1 = payments.get("P1")
    if not isinstance(p1, dict) and document.get("payment_schedule"):
        p1 = document["payment_schedule"][0]
    if not isinstance(p1, dict):
        return [
            {
                "location": "4",
                "description": "The SOW does not state the P1 payment trigger.",
                "remediation": "Use the agreed P1 trigger with both earning conditions.",
            }
        ]
    trigger = str(p1.get("trigger") or "")
    if not _all(P1_CONDITION_PATTERNS, _lower(trigger)):
        findings.append(
            {
                "location": "4",
                "description": (
                    "The P1 payment trigger does not require both the project kick-off and "
                    "recording of the initial agreed Blueprint version."
                ),
                "remediation": "Use the agreed B8 P1 trigger.",
            }
        )
    final = document.get("payment_schedule") or []
    if final:
        final_trigger = str(final[-1].get("trigger") or "")
        if "Final Acceptance" not in final_trigger or "Final Acceptance" not in str(
            (commercial.get("payments") or [{}])[-1].get("trigger") or ""
        ):
            findings.append(
                {
                    "location": "4",
                    "description": "The final payment trigger no longer refers to Final Acceptance.",
                    "remediation": "Bind P6 to Final Acceptance and acceptance-pack handover.",
                }
            )
    return findings


def _clause_texts(document: dict[str, Any]) -> dict[str, str]:
    return {
        str(clause.get("number")): str(clause.get("body") or "")
        for clause in document.get("clauses") or []
    }


def _schedule(document: dict[str, Any], identifier: str) -> dict[str, Any] | None:
    for item in document.get("schedules") or []:
        if not isinstance(item, dict):
            continue
        if str(item.get("schedule") or item.get("id") or "") == identifier:
            return item
    return None


def _schedule_1_milestones(document: dict[str, Any]) -> dict[str, dict[str, Any]]:
    schedule = _schedule(document, "1") or {}
    milestones: dict[str, dict[str, Any]] = {}
    for milestone in schedule.get("milestones") or []:
        if not isinstance(milestone, dict):
            continue
        identifier = str(milestone.get("id") or "").strip()
        if identifier:
            milestones[identifier] = milestone
    return milestones


def _sowb_13_criteria(document: dict[str, Any]) -> list[str]:
    for milestone in _schedule_1_milestones(document).values():
        for epic in milestone.get("epics") or []:
            for story in epic.get("stories") or []:
                if str(story.get("title") or "").startswith("SOWB-13"):
                    return [str(item) for item in story.get("acceptance_criteria") or []]
    return []


def _b12_simulation_text_present(text: Any) -> bool:
    lowered = _lower(text)
    required = ("synthetic simulation", "hypercare", "warranty", "final acceptance", "p5", "p6")
    if not all(_any((item,), lowered) for item in required):
        return False
    if not _any((r"isolated", r"test[- ]context", r"test context"), lowered):
        return False
    if not _any(
        (r"must\s+not\s+start", r"does\s+not\s+start", r"without\s+starting", r"not\s+start"),
        lowered,
    ):
        return False
    if "production records" not in lowered or "external integrations" not in lowered:
        return False
    return "sole start point" in lowered


def _cycle_path(graph: dict[str, set[str]]) -> list[str]:
    """Return one dependency cycle as a node path, or an empty list when acyclic."""
    visiting: set[str] = set()
    visited: set[str] = set()
    stack: list[str] = []

    def visit(node: str) -> list[str]:
        if node in visiting:
            start = stack.index(node)
            return [*stack[start:], node]
        if node in visited:
            return []
        visiting.add(node)
        stack.append(node)
        for dependency in sorted(graph.get(node, set())):
            found = visit(dependency)
            if found:
                return found
        stack.pop()
        visiting.remove(node)
        visited.add(node)
        return []

    for node in sorted(graph):
        found = visit(node)
        if found:
            return found
    return []


def _dependency_circularity_findings(
    document: dict[str, Any],
    commercial: dict[str, Any],
    blueprint_fixture: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    """Check that acceptance, Final Acceptance, Hypercare, Warranty and payments are acyclic."""
    findings: list[dict[str, str]] = []
    clauses = _clause_texts(document)
    clause4 = clauses.get("4", "")
    clause5 = clauses.get("5", "")
    clause6 = clauses.get("6", "")
    clause8 = clauses.get("8", "")

    def add(location: str, description: str, remediation: str) -> None:
        findings.append(
            {"location": location, "description": description, "remediation": remediation}
        )

    graph: dict[str, set[str]] = {}

    def depends(node: str, on: str) -> None:
        graph.setdefault(node, set()).add(on)

    depends("P2", "M1 acceptance")
    depends("P3", "M2 acceptance")
    depends("P4", "M3 acceptance")
    depends("P5", "M4 acceptance")
    depends("P6", "Final Acceptance")
    depends("Final Acceptance", "M4 acceptance")
    depends("Hypercare", "Final Acceptance")
    depends("Warranty", "Final Acceptance")
    depends("M4 acceptance", "SOWB-13")

    simulation_in_clause5 = _b12_simulation_text_present(clause5)
    simulation_criteria = _sowb_13_criteria(document)
    simulation_in_schedule1 = any(
        _b12_simulation_text_present(item) for item in simulation_criteria
    )
    if simulation_in_clause5 and simulation_in_schedule1:
        depends("SOWB-13", "Simulated Hypercare Start")
    else:
        # The unsimulated criterion makes M4 acceptance depend on an actual future Hypercare
        # start, which itself depends on Final Acceptance after M4 acceptance.
        depends("SOWB-13", "Hypercare")

    m4 = _schedule_1_milestones(document).get("M4") or {}
    m4_objective = _lower(m4.get("objective"))
    if "hypercare" in m4_objective and not _any(
        (r"without\s+starting", r"without\s+requiring", r"not\s+start"), m4_objective
    ):
        depends("M4 acceptance", "Hypercare")

    for index, payment in enumerate(document.get("payment_schedule") or []):
        trigger = str((payment or {}).get("trigger") or "")
        required_period = re.search(
            r"(?:after|following|subject\s+to|conditional\s+on|requires?|completion\s+of)"
            r"[^.]{0,100}(?:hypercare|warranty)",
            trigger,
            flags=re.IGNORECASE,
        )
        if required_period and index in {4, 5}:
            depends(f"P{index + 1}", "Hypercare")

    cycle = _cycle_path(graph)
    if cycle:
        add(
            "5; Schedule 1, SOWB-13",
            "The acceptance, Final Acceptance, Hypercare, Warranty and payment dependency "
            "graph contains a cycle: "
            + " -> ".join(cycle)
            + ".",
            "Use a controlled isolated synthetic simulation for SOWB-13 and keep Final "
            "Acceptance as the sole actual start point.",
        )
    if not simulation_in_clause5:
        add(
            "5",
            "Clause 5 does not state the B12 controlled synthetic simulation that breaks the "
            "SOWB-13 hypercare-visibility circularity.",
            "Add the isolated synthetic simulation carve-out with every prohibited effect.",
        )
    if not simulation_in_schedule1:
        add(
            "Schedule 1, SOWB-13",
            "SOWB-13 does not state the isolated controlled synthetic simulation and its "
            "prohibited effects, so its visibility criterion can depend on a future Hypercare "
            "start.",
            "Update the SOWB-13 criterion to the B12 acceptance demonstration.",
        )
    if not _any(HYPERCARE_START_FA_PATTERNS, clause6):
        add(
            "6",
            "Clause 6 no longer starts the actual Hypercare period only on Final Acceptance.",
            "Keep Final Acceptance as the sole start point.",
        )
    if not _any(WARRANTY_START_FA_PATTERNS, clause8):
        add(
            "8",
            "Clause 8 no longer starts the actual Warranty only on Final Acceptance.",
            "Keep Final Acceptance as the sole start point.",
        )
    if not _any(NO_WARRANTY_PRECONDITION_PATTERNS, clause5):
        add(
            "5",
            "Clause 5 does not break the Final Acceptance / Warranty / payment circularity.",
            "State that Final Acceptance is not conditional on warranty start or payment.",
        )
    if not _any(
        (
            r"does\s+not\s+require\s+any\s+separate\s+warranty[- ]start\s+event",
            r"not\s+require[^.]{0,60}warranty[- ]start",
        ),
        clause4,
    ):
        add(
            "4",
            "Clause 4 does not preserve the rule that P6 requires no separate warranty-start event.",
            "Bind P6 only to Final Acceptance and acceptance-pack handover.",
        )
    if not simulation_in_clause5 and owner_decisions_5_15(commercial):
        # Reported once above; the marker keeps historical records from receiving a second
        # B12-only finding.
        pass
    return findings


def _document_payment_map(document: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(payment.get("id") or payment.get("name") or ""): payment
        for payment in document.get("payment_schedule") or []
        if isinstance(payment, dict)
    }


def _payment_terms_consistency_findings(
    document: dict[str, Any], commercial: dict[str, Any]
) -> list[dict[str, str]]:
    """Compare every payment term across Clause 4, the fields, Schedule 1/2 and the record."""
    findings: list[dict[str, str]] = []
    clauses = _clause_texts(document)
    clause4 = clauses.get("4", "")
    lower4 = _lower(clause4)
    commercial_payments = list(commercial.get("payments") or [])
    document_payments = list(document.get("payment_schedule") or [])
    schedule2 = _schedule(document, "2") or {}
    schedule2_payments = list(schedule2.get("payment_schedule") or [])

    def add(location: str, description: str, remediation: str) -> None:
        findings.append(
            {"location": location, "description": description, "remediation": remediation}
        )

    if len(commercial_payments) != 6 or len(document_payments) != 6:
        add(
            "4",
            "The six-payment schedule is not present in both the commercial record and the SOW.",
            "Restore the six agreed payments without changing the payment count.",
        )
    if len(schedule2_payments) != len(commercial_payments):
        add(
            "Schedule 2",
            "Schedule 2 does not carry the same complete payment schedule as the commercial record.",
            "Regenerate Schedule 2 from the structured commercial record.",
        )
    for index in range(max(len(commercial_payments), len(document_payments))):
        source = commercial_payments[index] if index < len(commercial_payments) else {}
        target = document_payments[index] if index < len(document_payments) else {}
        payment_id = str(source.get("id") or f"PAY-B-{index + 1}")
        payment_label = f"P{index + 1}"
        for key, label in (
            ("name", "name"),
            ("trigger", "trigger"),
            ("percentage", "percentage"),
            ("amount_usd", "amount"),
        ):
            if source.get(key) != target.get(key):
                add(
                    "4; payment_schedule",
                    f"{payment_label} {label} differs between the commercial record and the SOW "
                    "payment schedule.",
                    "Synchronise the payment schedule from the structured record.",
                )
        if index < len(schedule2_payments):
            schedule_entry = schedule2_payments[index] or {}
            for key, label in (
                ("id", "id"),
                ("name", "name"),
                ("trigger", "trigger"),
                ("percentage", "percentage"),
                ("amount_usd", "amount"),
            ):
                if source.get(key) != schedule_entry.get(key):
                    add(
                        "Schedule 2",
                        f"{payment_id} {label} differs between the commercial record and "
                        "Schedule 2.",
                        "Regenerate Schedule 2 from the structured record.",
                    )
        amount = source.get("amount_usd")
        percentage = source.get("percentage")
        if isinstance(amount, (int, float)) and not _has_amount(clause4, float(amount)):
            add(
                "4",
                f"Clause 4 does not state the agreed amount for {payment_label}.",
                "State every fixed payment amount.",
            )
        if isinstance(percentage, (int, float)):
            percent_text = f"{float(percentage):g}%"
            if percent_text not in lower4.replace(" ", ""):
                add(
                    "4",
                    f"Clause 4 does not state the agreed percentage for {payment_label}.",
                    "State every fixed payment percentage.",
                )
        if not re.search(rf"\b{re.escape(payment_label.lower())}\b", lower4):
            add(
                "4",
                f"Clause 4 does not identify {payment_label}.",
                "List all six payment identifiers.",
            )

    if not _has_exact(clause4, B10_P1_TRIGGER_STATEMENT):
        add(
            "4; payment_schedule.P1",
            "Clause 4 does not carry the approved B10 P1 earning statement (kick-off and "
            "initial Blueprint recording only, with no separate offline demonstration).",
            "Use the exact B10 P1 statement in Clause 4.2(a) and the payment schedule.",
        )
    if not _has_exact(
        (document_payments[0] or {}).get("trigger") if document_payments else "",
        B10_P1_TRIGGER_STATEMENT,
    ):
        add(
            "payment_schedule.P1",
            "The structured P1 trigger does not carry the approved B10 exact statement.",
            "Use the exact B10 P1 statement.",
        )
    permitted = _lower(clause4)
    if "p1" not in permitted or "p6" not in permitted:
        add(
            "4",
            "Clause 4.4 does not clarify the permitted triggers for P1 and P6.",
            "State separately how P1 and P6 are triggered and that P2-P5 reference M1-M4.",
        )
    if (
        "a trigger references only m1, m2, m3 or m4" in permitted
        or "a trigger references only m1, m2, m3, or m4" in permitted
    ):
        add(
            "4",
            "Clause 4.4 still says every trigger references only M1-M4, which excludes the "
            "standalone P1 and the Final-Acceptance P6 trigger.",
            "Clarify P1 and P6 separately; only P2-P5 are milestone payments.",
        )
    for milestone_index, payment_index in enumerate((1, 2, 3, 4), start=1):
        milestone = f"M{milestone_index}"
        trigger = str((document_payments[payment_index] or {}).get("trigger") or "")
        if milestone not in trigger:
            add(
                "4",
                f"The P{milestone_index + 1} trigger does not reference {milestone}.",
                "Bind P2-P5 to their milestone acceptance certificate or deemed acceptance.",
            )
    p6_trigger = str((document_payments[5] or {}).get("trigger") or "")
    if "Final Acceptance" not in p6_trigger:
        add(
            "4",
            "The P6 trigger does not reference Final Acceptance.",
            "Bind P6 to Final Acceptance and complete acceptance-pack handover.",
        )
    if "net 30 days" not in lower4 and (
        "30 calendar days following receipt of a valid invoice" not in lower4
    ):
        add(
            "4",
            "Clause 4 does not state the 30-day valid-invoice payment term.",
            "State the agreed invoicing term.",
        )
    payment_terms_lower = _lower(commercial.get("payment_terms"))
    if "net 30 days" not in payment_terms_lower and (
        "30 calendar days following receipt of a valid invoice" not in payment_terms_lower
    ):
        add(
            "commercial-terms",
            "The commercial payment_terms field does not state the 30-day valid-invoice due term.",
            "Restore the agreed invoicing term.",
        )
    commercial_rule = _lower(commercial.get("payment_trigger_rule"))
    if "only the six triggers" not in commercial_rule:
        add(
            "commercial-terms",
            "The commercial payment_trigger_rule no longer limits payment to the six triggers.",
            "Restore the six-trigger rule.",
        )
    if "only m1, m2, m3, or m4" in commercial_rule or "only m1, m2, m3 or m4" in commercial_rule:
        add(
            "commercial-terms",
            "The commercial payment_trigger_rule still limits every trigger to M1-M4.",
            "Clarify P1 and P6 separately.",
        )
    if int(schedule2.get("payment_count") or 0) != 6:
        add(
            "Schedule 2",
            "Schedule 2 does not state six payments.",
            "Regenerate Schedule 2 from the record.",
        )
    if abs(float(schedule2.get("payment_percentage_total") or 0.0) - 100.0) > 0.01:
        add(
            "Schedule 2",
            "Schedule 2 payment percentages do not total 100%.",
            "Regenerate Schedule 2 from the record.",
        )
    return findings


def _financial_deadline_findings(
    document: dict[str, Any], commercial: dict[str, Any]
) -> list[dict[str, str]]:
    """Every financial dependency must have a defined deadline."""
    if not owner_decisions_5_15(commercial):
        return []
    findings: list[dict[str, str]] = []
    clauses = _clause_texts(document)
    clause4 = clauses.get("4", "")
    clause5 = clauses.get("5", "")
    clause15 = clauses.get("15", "")
    schedule2 = _schedule(document, "2") or {}
    termination = commercial.get("termination_reconciliation") or {}
    reconciliation = termination.get("reconciliation") or {}

    def add(location: str, description: str, remediation: str) -> None:
        findings.append(
            {"location": location, "description": description, "remediation": remediation}
        )

    if not _has_exact(clause15, B11_FINAL_RECONCILIATION_STATEMENT):
        add(
            "15",
            "Clause 15 does not define the Supplier's final-reconciliation deadline and the "
            "overpayment-refund deadline that depends on it.",
            "Apply the approved B11 exact final-reconciliation wording within ten (10) Business "
            "Days and refund within thirty (30) calendar days following the earlier of delivery "
            "or expiry.",
        )
    if not _any(
        (
            r"late[^.]{0,120}(?:does|shall|will)\s+not\s+extend[^.]{0,120}refund",
            r"late[^.]{0,120}does\s+not\s+extend[^.]{0,120}period",
        ),
        clause15,
    ):
        add(
            "15",
            "Clause 15 does not state that a late final reconciliation does not extend the "
            "refund deadline.",
            "Add the non-extension sentence from B11.",
        )
    if int(reconciliation.get("final_reconciliation_deadline_business_days") or 0) != (
        B11_RECONCILIATION_DEADLINE_BUSINESS_DAYS
    ):
        add(
            "commercial-terms",
            "The structured final-reconciliation deadline is not ten (10) Business Days.",
            "Record the B11 deadline in termination_reconciliation.reconciliation.",
        )
    if int(reconciliation.get("overpayment_refund_days") or 0) != B11_REFUND_DAYS:
        add(
            "commercial-terms",
            "The structured overpayment refund period is not thirty (30) calendar days.",
            "Keep B8's 30-day refund period subject to the B11 earlier-of trigger.",
        )
    if reconciliation.get("late_reconciliation_does_not_extend_refund_deadline") is not True:
        add(
            "commercial-terms",
            "The record does not state that late reconciliation cannot extend the refund deadline.",
            "Record the B11 non-extension rule.",
        )
    if int(schedule2.get("final_reconciliation_deadline_business_days") or 0) != (
        B11_RECONCILIATION_DEADLINE_BUSINESS_DAYS
    ):
        add(
            "Schedule 2",
            "Schedule 2 does not carry the ten-Business-Day final-reconciliation deadline.",
            "Synchronise Schedule 2 from the structured record.",
        )
    if not _any((r"earlier\s+of",), _lower(schedule2.get("overpayment_refund_basis"))):
        add(
            "Schedule 2",
            "Schedule 2 does not carry the earlier-of overpayment-refund trigger.",
            "Synchronise Schedule 2 from the structured record.",
        )

    # Financial obligations whose own deadlines are relied on by payment or refund duties.
    if not _any((r"ten\s+(?:\(10\)\s+)?business\s+days",), _lower(clause5)):
        add(
            "5",
            "Clause 5 does not define the ten-business-day milestone acceptance review deadline "
            "on which milestone payments depend.",
            "Define the acceptance review deadline and deemed acceptance after it.",
        )
    clause4_lower = _lower(clause4)
    if not _any((r"net\s+30\s+days",), clause4_lower) and (
        "30 calendar days following receipt of a valid invoice" not in clause4_lower
    ):
        add(
            "4",
            "Clause 4 does not define the 30-day valid-invoice payment deadline.",
            "Define the invoice payment deadline.",
        )
    if not _any((r"30\s+days'?\s+written\s+notice",), _lower(clause15)):
        add(
            "15",
            "Clause 15 does not define the 30-day convenience-termination notice that determines "
            "the effective date used by the reconciliation deadline.",
            "Restore the 30-day notice.",
        )
    return findings


def _resolved_defect_recurrence_findings(
    document: dict[str, Any], commercial: dict[str, Any]
) -> list[dict[str, str]]:
    """Registry checks for defects already resolved in Revision 1-4 audits/decisions."""
    findings: list[dict[str, str]] = []
    clauses = _clause_texts(document)
    clause5 = clauses.get("5", "")
    clause9 = clauses.get("9", "")
    clause15 = clauses.get("15", "")
    intellectual_property = str(document.get("intellectual_property") or "")
    schedule1_m4 = _schedule_1_milestones(document).get("M4") or {}
    simulation_criteria = _sowb_13_criteria(document)

    def add(location: str, description: str, remediation: str) -> None:
        findings.append(
            {"location": location, "description": description, "remediation": remediation}
        )

    if "all 13 stories" in _lower(clause5) and "for an m1, m2 or m3 pack" not in _lower(clause5):
        add(
            "5",
            "Previously resolved defect recurred: the engagement-wide all-13-stories "
            "Definition of Done is applied to intermediate milestones.",
            "Limit M1-M3 to their own stories and apply all 13 stories only to M4 and final "
            "acceptance.",
        )
    if not _any(NO_WARRANTY_PRECONDITION_PATTERNS, clause5):
        add(
            "5",
            "Previously resolved defect recurred: Final Acceptance can depend on warranty start "
            "or payment.",
            "Keep Final Acceptance independent of warranty start and payment.",
        )
    if not _any(
        (
            r"fixed\s+general\s+(?:aggregate\s+)?(?:liability\s+)?cap",
            r"general\s+(?:aggregate\s+)?liability[^.]{0,80}480,?000",
        ),
        _lower(clause9),
    ):
        add(
            "9",
            "Previously resolved defect recurred: Clause 9 does not state the fixed general "
            "liability cap.",
            "Restore the B7 USD 480,000 general cap.",
        )
    if APPROVED_IP_LIABILITY_STATEMENT not in intellectual_property:
        add(
            "intellectual_property",
            "Previously resolved defect recurred: the approved IP liability statement is absent "
            "from the structured intellectual-property summary.",
            "Restore the approved B7 exact statement.",
        )
    if re.search(OLD_NON_CREDIT_CONTRADICTION, _lower(clause15)):
        add(
            "15",
            "Previously resolved defect recurred: earned amounts are said not to be credited.",
            "Restore the B8 final reconciliation and Credit Note rule.",
        )
    if not _any((r"credit\s+note",), _lower(clause15)):
        add(
            "15",
            "Previously resolved defect recurred: the negative-balance Credit Note rule is absent.",
            "Restore the B8 Credit Note rule.",
        )
    if simulation_criteria and not any(
        _b12_simulation_text_present(item) for item in simulation_criteria
    ):
        add(
            "Schedule 1, SOWB-13",
            "Previously resolved defect recurred: SOWB-13's hypercare-visibility criterion "
            "again depends on an actual future Hypercare start.",
            "Apply the B12 controlled synthetic simulation carve-out.",
        )
    if "hypercare" in _lower(schedule1_m4.get("objective")) and not _any(
        (r"without\s+starting", r"without\s+requiring", r"not\s+start"), _lower(schedule1_m4.get("objective"))
    ):
        add(
            "Schedule 1, M4",
            "Previously resolved defect recurred: the M4 objective still reads as requiring "
            "completion of hypercare before acceptance.",
            "State readiness for the start of hypercare and warranty without starting either period.",
        )
    if not _has_exact(clauses.get("4", ""), B10_P1_TRIGGER_STATEMENT):
        add(
            "4; payment_schedule.P1",
            "Previously resolved defect recurred: the P1 trigger again omits the approved B10 "
            "statement or reintroduces a separate offline-demonstration condition.",
            "Restore the exact B10 P1 statement.",
        )
    if "fixed blueprint baseline recorded in the offline demonstration" in _lower(
        clauses.get("4", "")
    ):
        add(
            "4",
            "Previously resolved defect recurred: Clause 4.2(a) again requires the Blueprint "
            "baseline to be recorded in an offline demonstration.",
            "Remove the separate offline-demonstration condition.",
        )
    if not _has_exact(clause15, B11_FINAL_RECONCILIATION_STATEMENT):
        add(
            "15",
            "Previously resolved defect recurred: the final reconciliation has no Supplier "
            "deadline or the dependent refund deadline is undefined.",
            "Restore the exact B11 reconciliation deadline and earlier-of refund trigger.",
        )
    return findings


def _schedule_1_view(schedule: dict[str, Any]) -> list[dict[str, Any]]:
    view: list[dict[str, Any]] = []
    for milestone in schedule.get("milestones") or []:
        view.append(
            {
                "id": milestone.get("id"),
                "name": milestone.get("name"),
                "objective": milestone.get("objective"),
                "duration_weeks": milestone.get("duration_weeks"),
                "epics": [
                    {
                        "key": epic.get("key"),
                        "name": epic.get("name"),
                        "objective": epic.get("objective"),
                        "stories": [
                            {
                                "title": story.get("title"),
                                "points": story.get("points"),
                                "acceptance_criteria": list(
                                    story.get("acceptance_criteria") or []
                                ),
                            }
                            for story in epic.get("stories") or []
                        ],
                    }
                    for epic in milestone.get("epics") or []
                ],
            }
        )
    return view


def _cross_surface_consistency_findings(
    document: dict[str, Any],
    commercial: dict[str, Any],
    *,
    blueprint_fixture: dict[str, Any] | None = None,
    manifest: dict[str, Any] | None = None,
    pdf_text: str | None = None,
) -> list[dict[str, str]]:
    """Check Blueprint, SOW, Schedule 1-2, evidence and (when supplied) the rendered PDF."""
    findings: list[dict[str, str]] = []
    schedule1 = _schedule(document, "1") or {}
    schedule2 = _schedule(document, "2") or {}

    def add(location: str, description: str, remediation: str) -> None:
        findings.append(
            {"location": location, "description": description, "remediation": remediation}
        )

    if not schedule1:
        add(
            "Schedule 1",
            "The SOW does not attach Schedule 1.",
            "Attach the Blueprint Schedule 1.",
        )
    if not schedule2:
        add(
            "Schedule 2",
            "The SOW does not attach Schedule 2.",
            "Attach the Commercial Terms Schedule 2.",
        )
    if blueprint_fixture:
        if document.get("blueprint_id") != blueprint_fixture.get("id"):
            add(
                "blueprint",
                "The SOW Blueprint id does not match the fixed Blueprint.",
                "Use the fixed Blueprint SOWB-BLUEPRINT-001.",
            )
        if document.get("blueprint_version") != blueprint_fixture.get("version"):
            add(
                "blueprint",
                "The SOW Blueprint version does not match the fixed Blueprint version "
                f"{blueprint_fixture.get('version')!r}.",
                "Synchronise the fixed Blueprint version.",
            )
        if document.get("blueprint_sha256") != blueprint_fixture.get("sha256"):
            add(
                "blueprint",
                "The SOW Blueprint SHA-256 does not match the fixed Blueprint v"
                f"{blueprint_fixture.get('version')}.",
                "Synchronise the Blueprint SHA-256 and Schedule 1.",
            )
        from .scenario_b_fixtures import _schedule_1

        expected = _schedule_1(blueprint_fixture["blueprint"])
        if schedule1 and _schedule_1_view(schedule1) != _schedule_1_view(expected):
            add(
                "Schedule 1; Blueprint",
                "Schedule 1 does not carry the fixed Blueprint's milestones, objectives, "
                "durations, stories, points or acceptance criteria.",
                "Regenerate Schedule 1 from the fixed Blueprint.",
            )
    if manifest:
        expected_ids = {
            str(chunk_id)
            for source in manifest.get("sources") or []
            for chunk_id in source.get("chunk_ids") or []
        }
        retrieved = {str(item) for item in document.get("retrieved_evidence_ids") or []}
        if retrieved != expected_ids:
            add(
                "evidence",
                "The SOW retrieved-evidence list does not equal the approved synthetic "
                "evidence manifest.",
                "Attach exactly the manifest chunk ids.",
            )
        citations = {
            str(citation)
            for clause in document.get("clauses") or []
            for citation in clause.get("citations") or []
        }
        unknown = sorted(citations - expected_ids)
        if unknown:
            add(
                "evidence",
                "The SOW cites unknown evidence ids: " + ", ".join(unknown) + ".",
                "Cite only manifest chunks.",
            )
        for clause in document.get("clauses") or []:
            if not clause.get("citations"):
                add(
                    "evidence",
                    f"Clause {clause.get('number')} has no evidence citation.",
                    "Cite at least one approved synthetic evidence chunk per clause.",
                )
    if schedule2:
        from .scenario_b_fixtures import _schedule_2

        expected_schedule2 = _schedule_2(commercial)
        if schedule2 != expected_schedule2:
            changed = sorted(
                key
                for key in set(schedule2) | set(expected_schedule2)
                if schedule2.get(key) != expected_schedule2.get(key)
            )
            add(
                "Schedule 2; commercial-terms",
                "Schedule 2 does not match the structured commercial record fields: "
                + ", ".join(changed)
                + ".",
                "Regenerate Schedule 2 from the structured commercial record.",
            )
    if pdf_text is not None:
        from .pdf_consistency import verify_pdf_consistency

        result = verify_pdf_consistency(
            document,
            pdf_text,
            require_all_schedules=False,
            expected_schedules=["Schedule 1", "Schedule 2"],
        )
        if not result.get("ok"):
            failed = [
                str(check.get("name"))
                for check in result.get("checks") or []
                if not check.get("ok")
            ]
            add(
                "PDF",
                "The rendered PDF does not contain the synchronised SOW, Schedule 1, "
                "Schedule 2 and payment terms: " + ", ".join(failed) + ".",
                "Re-render the PDF from the synchronised document.",
            )
    if owner_decisions_5_15(commercial):
        # The evidence/blueprint checks above are the deterministic cross-surface contract.
        pass
    return findings


def _b2_b4_text_findings(
    clauses: dict[str, str], commercial: dict[str, Any]
) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    clause5 = clauses.get("5", "")
    clause6 = clauses.get("6", "")
    clause8 = clauses.get("8", "")
    all_lower = " ".join(clauses.values()).lower()

    def add(location: str, description: str, remediation: str) -> None:
        findings.append(
            {"location": location, "description": description, "remediation": remediation}
        )

    for forbidden in FORBIDDEN_LIABILITY_FORMULAS:
        if forbidden in all_lower:
            add(
                "9",
                f"The SOW contains a fees-based alternative liability formula ({forbidden!r}).",
                "Use the agreed fixed caps without any fees-based formula.",
            )
            break
    if not _any(NO_MONETARY_CREDITS_PATTERNS, clause6):
        add(
            "6",
            "Clause 6 does not state that no monetary service credits apply.",
            "State the no-monetary-service-credits position.",
        )
    if not _any(NO_MONTHLY_RUN_FEE_PATTERNS, clause6):
        add(
            "6",
            "Clause 6 does not state that no separate monthly run fee is defined.",
            "State the no-monthly-run-fee position.",
        )
    if _any(MONETARY_SERVICE_CREDIT_FORMULAS, clause6):
        add(
            "6",
            "Clause 6 still contains a monetary service-credit formula or a monthly run fee percentage.",
            "Remove the monetary credit formula.",
        )
    if not _any(HYPERCARE_START_FA_PATTERNS, clause6) or not _any(
        HYPERCARE_DURATION_PATTERNS, clause6
    ):
        add(
            "6",
            "Clause 6 does not start the 30-calendar-day hypercare on Final Acceptance.",
            "Start hypercare on Final Acceptance.",
        )
    if not _any(WARRANTY_START_FA_PATTERNS, clause8) or not _any(
        WARRANTY_DURATION_PATTERNS, clause8
    ):
        add(
            "8",
            "Clause 8 does not state the 90-calendar-day warranty from Final Acceptance.",
            "Start the 90-calendar-day warranty only on Final Acceptance.",
        )
    for number, text, periods in (
        ("5", clause5, (r"hypercare", r"warranty")),
        ("8", clause8, (r"warranty",)),
    ):
        if not _any(INTERMEDIATE_NO_START_PATTERNS, text) or not _all(periods, text):
            add(
                number,
                f"Clause {number} does not state that intermediate milestone acceptance starts "
                "neither hypercare nor the warranty as applicable.",
                "State that intermediate milestone acceptance starts neither period.",
            )
    if not _any(NO_WARRANTY_PRECONDITION_PATTERNS, clause5) or _any(
        AFFIRMATIVE_WARRANTY_PRECONDITION_PATTERNS, clause5
    ):
        add(
            "5",
            "Clause 5 does not break the circular dependency between Final Acceptance, "
            "warranty start and final payment.",
            "State that Final Acceptance is not conditional on warranty start or payment.",
        )
    final_trigger = str((commercial.get("payments") or [{}])[-1].get("trigger") or "")
    if "Final Acceptance" not in final_trigger:
        add(
            "commercial-terms",
            "The final payment trigger does not refer to Final Acceptance.",
            "Bind final payment to Final Acceptance.",
        )
    if _any(
        (
            r"warranty[^.]{0,60}(?:precondition|condition|required\s+before)[^.]{0,60}payment",
            r"start\s+of\s+the\s+90[- ]day\s+warranty[^.]{0,60}(?:before|as\s+a\s+condition)",
        ),
        final_trigger,
    ):
        add(
            "commercial-terms",
            "The final payment trigger uses warranty start as a separate precondition.",
            "Make Final Acceptance the single trigger.",
        )
    return findings


# --------------------------------------------------------------------------------------
# Public consistency entry point
# --------------------------------------------------------------------------------------


# --------------------------------------------------------------------------------------
# Phase 5.16B deterministic checks (B13-B18 and Revision 5 regression)
# --------------------------------------------------------------------------------------


def _all_strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _all_strings(item)]
    if isinstance(value, (list, tuple)):
        return [text for item in value for text in _all_strings(item)]
    return []


def _b18_retention_simulation_text_present(text: Any) -> bool:
    lowered = _lower(text)
    required = (
        "isolated time simulation",
        "retention-period expiry",
        "mandatory deletion",
        "temporary archiving",
        "deletion-event logging",
        "must not change actual retention periods",
        "delete working data",
        "create final acceptance",
    )
    return all(item in lowered for item in required)


def _b18_sowb_10_criterion_present(document: dict[str, Any]) -> bool:
    for milestone in _schedule_1_milestones(document).values():
        for epic in milestone.get("epics") or []:
            for story in epic.get("stories") or []:
                if str(story.get("title") or "").startswith("SOWB-10"):
                    return any(
                        _b18_retention_simulation_text_present(item)
                        for item in story.get("acceptance_criteria") or []
                    )
    return False


def _mandatory_prerequisite_procedure_findings(
    document: dict[str, Any], commercial: dict[str, Any]
) -> list[dict[str, str]]:
    """Check every mandatory acceptance prerequisite has a described procedure."""
    findings: list[dict[str, str]] = []
    clauses = _clause_texts(document)
    clause5 = _lower(clauses.get("5", ""))
    acceptance = _lower(document.get("acceptance_process", ""))

    def add(location: str, description: str, remediation: str) -> None:
        findings.append(
            {"location": location, "description": description, "remediation": remediation}
        )

    if "complete acceptance pack" not in clause5:
        add(
            "5",
            "The milestone acceptance procedure does not define a complete acceptance pack.",
            "Define the complete pack and the review period.",
        )
    if not _all(
        (r"ten\s*\(10\)\s+business\s+days", r"written\s+(?:acceptance|acceptance\s+certificate)", r"reasoned\s+rejection"),
        clause5,
    ):
        add(
            "5",
            "The milestone acceptance procedure does not describe the ten-Business-Day written "
            "acceptance or reasoned rejection route.",
            "State the written acceptance and reasoned rejection procedure for each milestone pack.",
        )
    if not _any((r"deemed\s+acceptance",), clause5):
        add(
            "5",
            "The milestone acceptance procedure has no deemed-acceptance rule.",
            "State that deemed acceptance applies only after the review period expires.",
        )
    required_story_patterns = {
        "SOWB-10/11/12 scope": r"sowb-10[^.]{0,200}sowb-11[^.]{0,200}sowb-12|sowb-10,\s*sowb-11\s+and\s+sowb-12",
        "5-Business-Day review": r"five\s*\(5\)\s+business\s+days",
        "10-Business-Day correction": r"ten\s*\(10\)\s+business\s+days",
        "5-Business-Day re-review": r"new\s+five\s*\(5\)\s+business[- ]day\s+review",
        "2-Business-Day escalation": r"two\s*\(2\)\s+additional\s+business\s+days",
        "escalation to authorised representative": r"authori[sz]ed\s+customer\s+representative",
        "limited deemed acceptance": r"solely[^.]{0,120}sowb-13\s+prerequisite|sowb-13\s+prerequisite[^.]{0,120}forming\s+the\s+m4",
        "not financial confirmation": r"automatic\s+acceptance\s+for\s+sequencing\s+does\s+not\s+create\s+financial\s+confirmation",
        "written-only pro-rata": r"pro-rata[^.]{0,200}(?:only\s+)?story\s+points\s+accepted\s+by\s+the\s+customer\s+in\s+writing|only\s+story\s+points\s+accepted[^.]{0,80}in\s+writing",
        "not M4 or Final Acceptance": r"not\s+m4\s+acceptance,\s*final\s+acceptance",
        "not P5/P6 authorisation": r"authori[sz]ation\s+of\s+p5\s+or\s+p6",
        "SOWB-13 accepted with M4": r"sowb-13\s+is\s+accepted\s+together\s+with\s+m4",
        "no separate preliminary acceptance": r"no\s+separate\s+preliminary\s+acceptance",
        "SOWB-1 to 9 prior-milestone prerequisite": r"sowb-1\s+to\s+sowb-9[^.]{0,160}prior\s+milestones",
        "audit record with story ID and timestamp": r"story\s+id[^.]{0,120}timestamp",
    }
    combined = clause5 + "\n" + acceptance
    for label, pattern in required_story_patterns.items():
        if not re.search(pattern, combined, flags=re.IGNORECASE | re.DOTALL):
            add(
                "5",
                f"The individual story-acceptance procedure is missing: {label}.",
                "Apply the approved B13 procedure to SOWB-10, SOWB-11 and SOWB-12.",
            )
    if B17_FINAL_ACCEPTANCE_REVIEW_STATEMENT.lower() not in _lower(clause5):
        add(
            "5",
            "Final Acceptance does not contain the approved B17 later-of review-period wording.",
            "Apply the exact B17 Final Acceptance review statement.",
        )
    if not (
        "final deemed acceptance" in clause5
        and ("later of" in clause5)
        and ("ten-business-day final acceptance review" in clause5 or "ten (10) business-day final acceptance review" in clause5)
    ):
        add(
            "5",
            "Final Acceptance does not define the review period start and final deemed acceptance.",
            "State the later-of start, early-pack validity and final deemed acceptance.",
        )
    procedure = commercial.get("individual_story_acceptance") or {}
    if not procedure:
        add(
            "commercial-terms",
            "The structured commercial record has no individual story-acceptance procedure.",
            "Record the B13 procedure in the structured commercial record.",
        )
    return findings


def _blueprint_reference_consistency_findings(
    document: dict[str, Any],
    commercial: dict[str, Any],
    *,
    blueprint_fixture: dict[str, Any] | None = None,
    pdf_text: str | None = None,
    word_text: str | None = None,
    plan_text: str | None = None,
) -> list[dict[str, str]]:
    """Every active Blueprint reference must come from the one current version source."""
    findings: list[dict[str, str]] = []
    fixture = blueprint_fixture or {}
    current = str(fixture.get("version") or "")
    blueprint_id = str(fixture.get("id") or "SOWB-BLUEPRINT-001")

    def add(location: str, description: str, remediation: str) -> None:
        findings.append(
            {"location": location, "description": description, "remediation": remediation}
        )

    if not current:
        add(
            "blueprint",
            "The Blueprint fixture does not provide a single version source.",
            "Provide the fixed Blueprint version from one authoritative fixture.",
        )
        return findings
    if document.get("blueprint_version") != current:
        add(
            "blueprint",
            f"The SOW Blueprint version {document.get('blueprint_version')!r} does not match the "
            f"single current version {current!r}.",
            "Synchronise every Blueprint reference from the current fixed Blueprint.",
        )
    if document.get("blueprint_sha256") != fixture.get("sha256"):
        add(
            "blueprint",
            "The SOW Blueprint SHA-256 does not match the current fixed Blueprint.",
            "Synchronise the Blueprint SHA-256 and Schedule 1.",
        )
    version_pattern = re.compile(
        rf"{re.escape(blueprint_id)}\s+(?:version|v)\s*(\d+(?:\.\d+)+)", re.IGNORECASE
    )
    surfaces = {
        "document": "\n".join(_all_strings(document)),
        "clauses": "\n".join(str(clause.get("body") or "") for clause in document.get("clauses") or []),
        "schedules": "\n".join(_all_strings(document.get("schedules") or [])),
        "metadata": "\n".join(
            [
                str(document.get("title") or ""),
                str(document.get("executive_summary") or ""),
                str(document.get("acceptance_process") or ""),
                str(document.get("schedule_basis") or ""),
                "\n".join(str(item) for item in document.get("assumptions_and_dependencies") or []),
                "\n".join(str(item) for item in document.get("compliance_notes") or []),
            ]
        ),
    }
    if pdf_text is not None:
        surfaces["pdf"] = pdf_text
    if word_text is not None:
        surfaces["word"] = word_text
    if plan_text is not None:
        surfaces["jira_notion_plan"] = plan_text
    for surface, text in surfaces.items():
        versions = {match.group(1) for match in version_pattern.finditer(text)}
        stale = sorted(version for version in versions if version != current)
        if stale:
            add(
                surface,
                f"The {surface} surface contains stale Blueprint version reference(s): "
                + ", ".join(stale)
                + f" (current {current}).",
                "Regenerate every Blueprint reference from the current Blueprint version source.",
            )
        for match in re.finditer(
            rf"{re.escape(blueprint_id)}[^\n]{{0,100}}?\bversion\s+(\d+(?:\.\d+)+)",
            text,
            flags=re.IGNORECASE,
        ):
            if match.group(1) != current:
                add(
                    surface,
                    f"The {surface} surface ties {blueprint_id} to version {match.group(1)} "
                    f"instead of {current}.",
                    "Regenerate the reference from the current Blueprint version source.",
                )
    clause2 = _lower(_clause_texts(document).get("2", ""))
    if f"{blueprint_id.lower()} version {current.lower()}" not in clause2:
        add(
            "2",
            f"Clause 2.1 does not state the current fixed Blueprint version {current}.",
            "Synchronise Clause 2.1 to the current fixed Blueprint version.",
        )
    if plan_text is not None and blueprint_id not in plan_text:
        add(
            "jira-notion-plan",
            "The Jira/Notion plan has no Blueprint reference.",
            "Regenerate the plan from the current Blueprint fixture.",
        )
    return findings


#: Berlin statutory public holidays for the years required by the B21 owner decision.  The
#: table is canonical (fixed national holidays, Berlin's International Women's Day and
#: Reformation Day, and the Easter-derived holidays).  ``berlin_public_holidays`` computes
#: the same set for any Gregorian year so a contract date outside 2026/2027 is still
#: calendar-correct; the explicit table documents the official source used for the tests.
#: Source: Berlin statutory public-holiday calendar (Gesetz über die Sonn- und Feiertage,
#: Berlin) as published by the State of Berlin; values cross-checked for 2026 and 2027.
BERLIN_ONE_OFF_HOLIDAYS: frozenset[Any] = frozenset()
BERLIN_PUBLIC_HOLIDAY_TABLE: dict[int, tuple[str, ...]] = {
    2026: (
        "2026-01-01",
        "2026-03-08",
        "2026-04-03",
        "2026-04-06",
        "2026-05-01",
        "2026-05-14",
        "2026-05-25",
        "2026-10-03",
        "2026-10-31",
        "2026-12-25",
        "2026-12-26",
    ),
    2027: (
        "2027-01-01",
        "2027-03-08",
        "2027-03-26",
        "2027-03-29",
        "2027-05-01",
        "2027-05-06",
        "2027-05-17",
        "2027-10-03",
        "2027-10-31",
        "2027-12-25",
        "2027-12-26",
    ),
}


def _easter_sunday(year: int) -> Any:
    """Gregorian Easter Sunday (anonymous Gregorian algorithm)."""
    from datetime import date

    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    el = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * el) // 451
    month = (h + el - 7 * m + 114) // 31
    day = ((h + el - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def berlin_public_holidays(year: int) -> frozenset[Any]:
    """Return the Berlin statutory public holidays for one Gregorian year."""
    from datetime import date, timedelta

    easter = _easter_sunday(int(year))
    holidays = {
        date(int(year), 1, 1),  # New Year's Day
        date(int(year), 3, 8),  # International Women's Day (Berlin)
        easter - timedelta(days=2),  # Good Friday
        easter + timedelta(days=1),  # Easter Monday
        date(int(year), 5, 1),  # Labour Day
        easter + timedelta(days=39),  # Ascension Day
        easter + timedelta(days=50),  # Whit Monday
        date(int(year), 10, 3),  # German Unity Day
        date(int(year), 10, 31),  # Reformation Day (Berlin)
        date(int(year), 12, 25),  # Christmas Day
        date(int(year), 12, 26),  # Second Christmas Day
    }
    for one_off in BERLIN_ONE_OFF_HOLIDAYS:
        if getattr(one_off, "year", None) == int(year):
            holidays.add(one_off)
    return frozenset(holidays)


def _is_business_day(day: Any) -> bool:
    """B21: Monday-Friday excluding Berlin statutory public holidays."""
    return day.weekday() < 5 and day not in berlin_public_holidays(day.year)


def next_business_day(day: Any) -> Any:
    """Return the next Business Day after ``day`` (event day excluded)."""
    from datetime import timedelta

    current = day + timedelta(days=1)
    while not _is_business_day(current):
        current += timedelta(days=1)
    return current


def add_business_days(start: Any, days: int) -> Any:
    """Add ``days`` Business Days, excluding the start (event) day."""
    from datetime import timedelta

    if int(days) < 0:
        raise ValueError("Business-Day offset cannot be negative")
    current = start
    added = 0
    while added < int(days):
        current += timedelta(days=1)
        if _is_business_day(current):
            added += 1
    return current


def business_day_deadline(day: Any, *, hour: int = 17, minute: int = 0) -> Any:
    """Return the 17:00 Europe/Berlin deadline on a Business Day (B21)."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    local = datetime(day.year, day.month, day.day, hour, minute, tzinfo=ZoneInfo("Europe/Berlin"))
    return local


def business_day_deadline_utc(day: Any, *, hour: int = 17, minute: int = 0) -> Any:
    """Return the same deadline converted to UTC (DST-aware)."""
    return business_day_deadline(day, hour=hour, minute=minute).astimezone(
        __import__("datetime").UTC
    )


def severity1_restoration_deadline(registered: Any, *, business_days: int = 1) -> Any:
    """B21 Severity 1 restoration deadline: same local time on the target Business Day.

    The registration day is excluded and counting starts on the next Business Day.  The
    4-hour response continues to run continuously and is not converted to Business Days.
    """
    from datetime import datetime, time

    target_day = add_business_days(registered.date(), business_days)
    local_time = registered.timetz().replace(tzinfo=None)
    return datetime.combine(target_day, time(local_time.hour, local_time.minute, local_time.second), tzinfo=registered.tzinfo)


def invoice_reconciliation(
    *,
    earned_amount_usd: float,
    total_invoices_usd: float,
    valid_credit_notes_usd: float = 0.0,
    maximum_net_invoiced_usd: float = 480_000.0,
) -> dict[str, Any]:
    """B20 arithmetic: net invoiced, additional invoice or Credit Note and cap checks.

    ``Net Invoiced = Total Invoices - Valid Credit Notes``; the cap USD 480,000 limits net
    invoiced; ``Additional Invoice = max(0, Earned Amount - Net Invoiced)``.  An additional
    invoice can never take Net Invoiced above the cap because Earned Amount itself is capped.
    """
    earned = round(float(earned_amount_usd), 2)
    invoices = round(float(total_invoices_usd), 2)
    credits = round(float(valid_credit_notes_usd), 2)
    if earned < 0 or invoices < 0 or credits < 0:
        raise ValueError("invoice reconciliation amounts cannot be negative")
    net_invoiced = round(invoices - credits, 2)
    balance = round(earned - net_invoiced, 2)
    additional_invoice = round(max(0.0, balance), 2)
    credit_note = round(max(0.0, -balance), 2)
    post_invoice_net = round(net_invoiced + additional_invoice, 2)
    return {
        "earned_amount_usd": earned,
        "total_invoices_usd": invoices,
        "valid_credit_notes_usd": credits,
        "net_invoiced_usd": net_invoiced,
        "maximum_net_invoiced_usd": maximum_net_invoiced_usd,
        "additional_invoice_usd": additional_invoice,
        "credit_note_usd": credit_note,
        "post_additional_net_invoiced_usd": post_invoice_net,
        "net_cap_breached_initially": net_invoiced > maximum_net_invoiced_usd + 0.01,
        "net_cap_breached_after_additional_invoice": post_invoice_net
        > maximum_net_invoiced_usd + 0.01,
        "earned_cap_breached": earned > maximum_net_invoiced_usd + 0.01,
    }


def _next_business_day(day: Any) -> Any:
    from datetime import timedelta

    current = day + timedelta(days=1)
    while not _is_business_day(current):
        current += timedelta(days=1)
    return current


def _add_business_days(start: Any, days: int) -> Any:
    from datetime import timedelta

    current = start
    added = 0
    while added < days:
        current += timedelta(days=1)
        if _is_business_day(current):
            added += 1
    return current


def _work_completion_date(start: Any, weeks: int) -> Any:
    from datetime import timedelta

    current = start
    if not _is_business_day(current):
        current = _next_business_day(current)
    remaining = max(1, weeks * 5) - 1
    while remaining > 0:
        current += timedelta(days=1)
        if _is_business_day(current):
            remaining -= 1
    return current


def compute_delivery_calendar_schedule(
    commercial: dict[str, Any],
    events: dict[str, dict[str, Any]] | None = None,
    *,
    kickoff_date: Any | None = None,
) -> dict[str, Any]:
    """Compute the B16 calendar schedule from sequential work weeks and review periods.

    ``events`` maps a milestone to an acceptance outcome.  Supported outcomes are ``timely``
    (written acceptance on the last review day), ``early`` (written acceptance on the supplied
    Business Day), ``no_response`` (deemed acceptance on expiry of the review period) and
    ``rejection`` (reasoned rejection, correction and resubmission/re-review).  By default every
    milestone is reviewed for the full contractual period.
    """
    from datetime import date

    schedule = commercial.get("delivery_schedule") or {}
    ranges = schedule.get("work_week_ranges") or []
    if len(ranges) != 4:
        raise ValueError("delivery_schedule must contain four milestone work-week ranges")
    start_date = kickoff_date or date(2027, 1, 4)
    if not _is_business_day(start_date):
        start_date = _next_business_day(start_date)
    review_bd = int(
        schedule.get("acceptance_review_business_days")
        or B16_ACCEPTANCE_REVIEW_BUSINESS_DAYS
    )
    events = events or {}
    milestones: list[dict[str, Any]] = []
    previous_acceptance = None
    total_work_days = 0
    total_review_days = 0
    for item in ranges:
        milestone = str(item.get("milestone"))
        duration = int(item.get("duration_weeks") or 0)
        event = dict(events.get(milestone) or {"outcome": "timely"})
        outcome = str(event.get("outcome") or "timely")
        work_start = (
            start_date
            if previous_acceptance is None
            else _next_business_day(previous_acceptance)
        )
        completion = _work_completion_date(work_start, duration)
        if outcome == "rejection":
            initial = int(event.get("initial_review_business_days") or review_bd)
            fix = int(event.get("fix_business_days") or 10)
            rereview = int(event.get("re_review_business_days") or review_bd)
            resubmission = str(event.get("resubmission_outcome") or "timely")
            if resubmission == "early":
                rereview = int(event.get("early_acceptance_business_days") or rereview)
            acceptance_bd = initial + fix + rereview
            acceptance = _add_business_days(completion, acceptance_bd)
            deemed = resubmission == "no_response"
            rejection_cycles = 1
        elif outcome == "early":
            acceptance_bd = int(event.get("acceptance_business_days") or review_bd)
            acceptance_bd = max(1, min(acceptance_bd, review_bd))
            acceptance = _add_business_days(completion, acceptance_bd)
            deemed = False
            rejection_cycles = 0
        elif outcome == "no_response":
            acceptance_bd = review_bd
            acceptance = _add_business_days(completion, acceptance_bd)
            deemed = True
            rejection_cycles = 0
        elif outcome == "timely":
            acceptance_bd = review_bd
            acceptance = _add_business_days(completion, acceptance_bd)
            deemed = False
            rejection_cycles = 0
        else:
            raise ValueError(f"unknown acceptance outcome {outcome!r} for {milestone}")
        work_days = duration * 5
        total_work_days += work_days
        total_review_days += acceptance_bd
        milestones.append(
            {
                "milestone": milestone,
                "work_week_start": int(item.get("start") or 0),
                "work_week_end": int(item.get("end") or 0),
                "duration_weeks": duration,
                "work_start_date": work_start.isoformat(),
                "work_completion_date": completion.isoformat(),
                "acceptance_date": acceptance.isoformat(),
                "acceptance_outcome": outcome,
                "deemed_acceptance": deemed,
                "review_business_days": acceptance_bd,
                "rejection_cycles": rejection_cycles,
                "calendar_days_from_kickoff": (acceptance - start_date).days,
            }
        )
        previous_acceptance = acceptance
    last_acceptance = previous_acceptance
    elapsed_days = (last_acceptance - start_date).days if last_acceptance else 0
    return {
        "kickoff_date": start_date.isoformat(),
        "milestones": milestones,
        "total_work_weeks": int(schedule.get("total_work_weeks") or B16_TOTAL_WORK_WEEKS),
        "total_work_business_days": total_work_days,
        "total_review_business_days": total_review_days,
        "total_business_days": total_work_days + total_review_days,
        "elapsed_calendar_days": elapsed_days,
        "elapsed_calendar_weeks": round(elapsed_days / 7, 3),
        "review_periods_included": True,
        "parallel_activities_double_counted": False,
        "contractual_review_periods_automatically_included": True,
    }


def _calendar_arithmetic_findings(
    document: dict[str, Any],
    commercial: dict[str, Any],
    blueprint_fixture: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    clauses = _clause_texts(document)
    clause3 = _lower(clauses.get("3", ""))
    schedule = commercial.get("delivery_schedule") or {}

    def add(location: str, description: str, remediation: str) -> None:
        findings.append(
            {"location": location, "description": description, "remediation": remediation}
        )

    ranges = [
        (
            str(item.get("milestone")),
            int(item.get("start") or 0),
            int(item.get("end") or 0),
            int(item.get("duration_weeks") or 0),
        )
        for item in schedule.get("work_week_ranges") or []
    ]
    if ranges != list(B16_WORK_WEEK_RANGES):
        add(
            "3; commercial-terms",
            "The approved delivery weeks are not recorded as M1 1-3, M2 4-7, M3 8-12 and M4 "
            "13-16.",
            "Restore the approved B16 work-week ranges.",
        )
    blueprint = (blueprint_fixture or {}).get("blueprint") or {}
    if blueprint:
        blueprint_ranges = [
            (milestone.get("name", "").split(" ", 1)[0], int(milestone.get("duration_weeks") or 0))
            for milestone in blueprint.get("milestones") or []
        ]
        expected_blueprint = [
            (milestone, duration) for milestone, _start, _end, duration in B16_WORK_WEEK_RANGES
        ]
        if blueprint_ranges != expected_blueprint:
            add(
                "Schedule 1; Blueprint",
                "The Blueprint durations do not match the approved B16 work-week durations.",
                "Keep Blueprint durations at 3, 4, 5 and 4 weeks.",
            )
        if int(blueprint.get("estimated_duration_weeks") or 0) != B16_TOTAL_WORK_WEEKS:
            add(
                "Blueprint",
                "The Blueprint total duration is not 16 weeks.",
                "Keep the fixed total delivery effort at 16 weeks.",
            )
    required_clause3 = {
        "sequential work weeks": r"sequential\s+work\s+weeks",
        "M1 starts at kick-off": r"m1\s+starts\s+at\s+(?:the\s+)?(?:synthetic\s+)?project\s+kick-?off",
        "M2-M4 start after completion and acceptance": r"after\s+(?:both\s+)?completion\s+of\s+(?:the\s+)?(?:preceding|c)\s*milestone'?s?\s+work\s+and\s+acceptance",
        "deemed acceptance included": r"including\s+(?:permitted\s+)?deemed\s+acceptance",
        "review periods extend calendar duration": r"extend\s+(?:the\s+)?calendar\s+(?:project\s+)?duration",
        "review periods automatically included": r"automatically\s+included",
        "parallel activities not double-counted": r"parallel\s+activities?[^.]{0,80}not\s+(?:be\s+)?double-counted",
        "other changes via Clause 7": r"clause\s+7",
    }
    for label, pattern in required_clause3.items():
        if not re.search(pattern, clause3, flags=re.IGNORECASE):
            add(
                "3",
                f"Clause 3.1 does not state the B16 calendar rule: {label}.",
                "State the approved sequential work-week and review-period rule in Clause 3.1.",
            )
    schedule_basis = _lower(document.get("schedule_basis", ""))
    assumptions = " ".join(_lower(item) for item in document.get("assumptions_and_dependencies") or [])
    for field, text in (("schedule_basis", schedule_basis), ("assumptions", assumptions)):
        for label, pattern in required_clause3.items():
            if not re.search(pattern, text, flags=re.IGNORECASE):
                add(
                    field,
                    f"The {field} does not state the B16 calendar rule: {label}.",
                    "Synchronise the schedule basis and assumptions.",
                )
    try:
        timely = compute_delivery_calendar_schedule(commercial)
    except Exception as exc:  # pragma: no cover - defensive
        add(
            "commercial-terms",
            f"The B16 calendar calculation cannot run: {type(exc).__name__}: {exc}.",
            "Fix the structured delivery schedule.",
        )
    else:
        if timely.get("total_work_weeks") != B16_TOTAL_WORK_WEEKS:
            add(
                "commercial-terms",
                "The calendar calculation does not use 16 work weeks.",
                "Use the approved work-week total.",
            )
        if not timely.get("review_periods_included"):
            add(
                "commercial-terms",
                "The calendar calculation does not automatically include the contractual review periods.",
                "Include the ten-Business-Day review period for each milestone.",
            )
        expected_work_days = B16_TOTAL_WORK_WEEKS * 5
        if timely.get("total_work_business_days") != expected_work_days:
            add(
                "commercial-terms",
                "The calendar calculation double-counts or omits work days.",
                "Keep sequential work days at 16 x 5.",
            )
        if timely.get("elapsed_calendar_days", 0) <= B16_TOTAL_WORK_WEEKS * 7:
            add(
                "commercial-terms",
                "The calendar calculation omits the extension caused by acceptance review periods.",
                "Include review periods in the elapsed calendar duration.",
            )
    return findings


def _commercial_terminology_findings(
    document: dict[str, Any],
    commercial: dict[str, Any],
    *,
    manifest: dict[str, Any] | None = None,
    evidence_text: str | None = None,
    pdf_text: str | None = None,
) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    clauses = _clause_texts(document)
    schedule2 = _schedule(document, "2") or {}
    statement = B14_THIRD_PARTY_COST_STATEMENT

    def add(location: str, description: str, remediation: str) -> None:
        findings.append(
            {"location": location, "description": description, "remediation": remediation}
        )

    if statement not in clauses.get("4", ""):
        add(
            "4",
            "Clause 4.1 does not use the approved B14 third-party-cost wording.",
            "Use the exact sentence 'Documented non-refundable third-party costs at actual cost.'",
        )
    if statement not in clauses.get("15", ""):
        add(
            "15",
            "Clause 15.3 does not use the approved B14 third-party-cost wording.",
            "Use the exact sentence and retain no double recovery.",
        )
    if "Documented non-refundable third-party costs at actual cost." not in _flat(schedule2):
        add(
            "Schedule 2",
            "Schedule 2 does not carry the approved B14 third-party-cost wording.",
            "Regenerate Schedule 2 from the structured commercial record.",
        )
    if str(commercial.get("pro_rata", {}).get("third_party_costs") or "").strip() != statement:
        add(
            "commercial-terms",
            "The structured pro-rata third-party-cost wording is not the approved exact text.",
            "Use the exact B14 sentence in the structured field.",
        )
    if str((commercial.get("third_party_costs") or {}).get("statement") or "").strip() != statement:
        add(
            "commercial-terms",
            "The structured third-party-cost statement is not the approved exact text.",
            "Use the exact B14 sentence in the structured field.",
        )
    if statement not in _flat(document.get("termination", "")):
        add(
            "termination",
            "The termination narrative field does not carry the approved B14 wording.",
            "Synchronise the termination narrative from the commercial record.",
        )
    corpus = "\n".join(_all_strings(document))
    lowered = _lower(corpus)
    if "non-cancellable" in lowered:
        add(
            "4; 15; Schedule 2",
            "The prohibited third-party-cost adjective 'non-cancellable' remains in the active document.",
            "Replace it with the approved exact B14 wording.",
        )
    for sentence in re.findall(r"[^.]*third[- ]party\s+costs?[^.]*\.", corpus, flags=re.IGNORECASE):
        lowered_sentence = _lower(sentence)
        if (
            "reimburs" in lowered_sentence
            or "at actual cost" in lowered_sentence
            or "at cost" in lowered_sentence
        ) and "Documented non-refundable third-party costs at actual cost." not in sentence:
            add(
                "third-party costs",
                "A third-party-cost reimbursement sentence does not use the approved exact B14 "
                "wording: " + sentence.strip()[:180],
                "Use the exact sentence consistently.",
            )
    if "no double recovery" not in lowered and "without double recovery" not in lowered:
        add(
            "commercial-terms",
            "The B14 no-double-recovery rule is not stated.",
            "State that third-party costs are not recovered twice and count within USD 480,000.",
        )
    if evidence_text is not None and statement not in evidence_text:
        add(
            "evidence",
            "The synthetic evidence does not carry the approved B14 third-party-cost wording.",
            "Synchronise the evidence source chunk.",
        )
    if pdf_text is not None and statement not in pdf_text:
        add(
            "PDF",
            "The rendered PDF does not contain the approved B14 third-party-cost wording.",
            "Re-render the PDF from the synchronised document.",
        )
    return findings


def _future_event_demonstration_findings(
    document: dict[str, Any],
    commercial: dict[str, Any],
    blueprint_fixture: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    clauses = _clause_texts(document)
    clause5 = clauses.get("5", "")
    clause10 = clauses.get("10", "")
    schedule1_m4 = _schedule_1_milestones(document).get("M4") or {}
    simulation_criteria = _sowb_13_criteria(document)

    def add(location: str, description: str, remediation: str) -> None:
        findings.append(
            {"location": location, "description": description, "remediation": remediation}
        )

    if not _b12_simulation_text_present(clause5):
        add(
            "5",
            "The B12 isolated synthetic simulation for Hypercare/Warranty visibility is absent.",
            "Restore the isolated simulation and prohibited effects.",
        )
    if not any(_b12_simulation_text_present(item) for item in simulation_criteria):
        add(
            "Schedule 1, SOWB-13",
            "SOWB-13 does not demonstrate Hypercare/Warranty visibility through the isolated simulation.",
            "Restore the B12 SOWB-13 criterion.",
        )
    if "hypercare" in _lower(schedule1_m4.get("objective")) and not _any(
        (r"without\s+starting", r"without\s+requiring", r"not\s+start"),
        _lower(schedule1_m4.get("objective")),
    ):
        add(
            "Schedule 1, M4",
            "The M4 objective requires the actual Hypercare/Warranty period before acceptance.",
            "State readiness without starting either period.",
        )
    # B18: retention-period expiry must be demonstrable before M4 acceptance.
    retention_text = _lower(clause10 + "\n" + str(commercial.get("retention") or {}))
    if not _b18_retention_simulation_text_present(clause10):
        add(
            "10",
            "Clause 10 does not permit the isolated time simulation for retention-period expiry, "
            "mandatory deletion, temporary archiving and deletion-event logging.",
            "Add the B18 isolated time simulation with every prohibition.",
        )
    if not _b18_sowb_10_criterion_present(document):
        add(
            "Schedule 1, SOWB-10",
            "SOWB-10 does not demonstrate retention-period expiry through the isolated time "
            "simulation, so its acceptance can depend on a future Final Acceptance.",
            "Add the B18 retention simulation to the SOWB-10 criterion.",
        )
    if "final acceptance" in retention_text and not _b18_retention_simulation_text_present(clause10):
        add(
            "10; Schedule 1, SOWB-10",
            "The retention-period demonstration still requires an event that occurs after M4 "
            "acceptance (Final Acceptance).",
            "Use the isolated time simulation; do not change the actual retention periods.",
        )
    actual_retention = (commercial.get("retention") or {})
    if int(actual_retention.get("final_acceptance_days") or 0) != 90:
        add(
            "commercial-terms",
            "The actual retention period after Final Acceptance is no longer 90 calendar days.",
            "Keep the approved 90-calendar-day retention.",
        )
    if int(actual_retention.get("early_termination_days") or 0) != 30:
        add(
            "commercial-terms",
            "The actual retention period after early termination is no longer 30 calendar days.",
            "Keep the approved 30-calendar-day retention.",
        )
    if actual_retention.get("mandatory_final_deletion") is not True:
        add(
            "commercial-terms",
            "Final deletion is no longer mandatory.",
            "Keep mandatory final deletion.",
        )
    return findings


def _dependency_circularity_516_findings(
    document: dict[str, Any],
    commercial: dict[str, Any],
    blueprint_fixture: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    """Acyclic graph including story acceptance, retention simulation and final review."""
    findings: list[dict[str, str]] = []
    graph: dict[str, set[str]] = {}

    def depends(node: str, on: str) -> None:
        graph.setdefault(node, set()).add(on)

    blueprint = (blueprint_fixture or {}).get("blueprint") or {}
    for milestone in blueprint.get("milestones") or []:
        for epic in milestone.get("epics") or []:
            for story in epic.get("stories") or []:
                for dependency in story.get("depends_on") or []:
                    depends(str(story.get("key")), str(dependency))
    for story in B13_STORIES:
        depends(f"{story} acceptance", story)
        depends("SOWB-13", f"{story} acceptance")
    depends("M4 acceptance", "SOWB-13")
    depends("P2", "M1 acceptance")
    depends("P3", "M2 acceptance")
    depends("P4", "M3 acceptance")
    depends("P5", "M4 acceptance")
    depends("P6", "Final Acceptance")
    depends("Final Acceptance", "M4 acceptance")
    depends("Final Acceptance", "Final Acceptance Pack delivery")
    depends("Hypercare", "Final Acceptance")
    depends("Warranty", "Final Acceptance")
    if _b18_retention_simulation_text_present(_clause_texts(document).get("10", "")) and (
        _b18_sowb_10_criterion_present(document)
    ):
        depends("SOWB-10 acceptance", "Simulated retention expiry")
    else:
        depends("SOWB-10 acceptance", "Retention expiry")
        depends("Retention expiry", "Final Acceptance")
    cycle = _cycle_path(graph)
    if cycle:
        findings.append(
            {
                "location": "5; 10; Schedule 1",
                "description": (
                    "The story, milestone, Final Acceptance, Hypercare, Warranty, retention and "
                    "payment dependency graph contains a cycle: " + " -> ".join(cycle) + "."
                ),
                "remediation": (
                    "Use the B13 individual story-acceptance procedure and the B18 isolated time "
                    "simulation; keep Final Acceptance as the sole actual start point."
                ),
            }
        )
    return findings


def advanced_deterministic_checks_516(
    document: dict[str, Any],
    commercial: dict[str, Any],
    *,
    blueprint_fixture: dict[str, Any] | None = None,
    manifest: dict[str, Any] | None = None,
    evidence_text: str | None = None,
    pdf_text: str | None = None,
    word_text: str | None = None,
    plan_text: str | None = None,
) -> dict[str, Any]:
    """Run the seven Phase 5.16B checks and return a named result."""
    checks = {
        "mandatory_prerequisite_procedures": _mandatory_prerequisite_procedure_findings(
            document, commercial
        ),
        "acceptance_dependency_circularity": _dependency_circularity_516_findings(
            document, commercial, blueprint_fixture
        ),
        "blueprint_reference_consistency": _blueprint_reference_consistency_findings(
            document,
            commercial,
            blueprint_fixture=blueprint_fixture,
            pdf_text=pdf_text,
            word_text=word_text,
            plan_text=plan_text,
        ),
        "calendar_arithmetic_consistency": _calendar_arithmetic_findings(
            document, commercial, blueprint_fixture
        ),
        "commercial_terminology_consistency": _commercial_terminology_findings(
            document,
            commercial,
            manifest=manifest,
            evidence_text=evidence_text,
            pdf_text=pdf_text,
        ),
        "future_event_demonstration": _future_event_demonstration_findings(
            document, commercial, blueprint_fixture
        ),
        "revision_5_regression": revision_5_finding_resolution(
            document, commercial, blueprint_fixture
        )["findings"],
    }
    return {
        "ok": all(not findings for findings in checks.values()),
        "checks": {
            name: {"ok": not findings, "findings": findings}
            for name, findings in checks.items()
        },
    }


def revision_5_finding_resolution(
    document: dict[str, Any],
    commercial: dict[str, Any],
    blueprint_fixture: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Deterministically verify the five Revision 5 Critic findings are fixed."""
    clauses = _clause_texts(document)
    clause2 = _lower(clauses.get("2", ""))
    clause4 = clauses.get("4", "")
    clause5 = clauses.get("5", "")
    clause15 = clauses.get("15", "")
    schedule2 = _schedule(document, "2") or {}
    current = str((blueprint_fixture or {}).get("version") or "")
    findings = _mandatory_prerequisite_procedure_findings(document, commercial)
    individual_story_ok = not any(
        "individual story-acceptance procedure" in _lower(item.get("description"))
        for item in findings
    ) and bool(_any((r"sowb-10,\s*sowb-11\s+and\s+sowb-12",), _lower(clause5)))
    blueprint_ok = bool(current) and f"sowb-blueprint-001 version {current}" in clause2
    calendar_ok = not _calendar_arithmetic_findings(document, commercial, blueprint_fixture)
    final_review_ok = B17_FINAL_ACCEPTANCE_REVIEW_STATEMENT.lower() in _lower(clause5)
    terminology_ok = (
        B14_THIRD_PARTY_COST_STATEMENT in clause4
        and B14_THIRD_PARTY_COST_STATEMENT in clause15
        and B14_THIRD_PARTY_COST_STATEMENT in _flat(schedule2)
    )
    checks = {
        "5; Schedule 1, SOWB-13": {
            "resolved": bool(individual_story_ok),
            "individual_story_acceptance_procedure": bool(individual_story_ok),
        },
        "2": {
            "resolved": bool(blueprint_ok),
            "clause_2_1_uses_current_blueprint_version": bool(blueprint_ok),
        },
        "3; schedule_basis": {
            "resolved": bool(calendar_ok),
            "calendar_arithmetic_consistent": bool(calendar_ok),
        },
        "5": {
            "resolved": bool(final_review_ok),
            "b17_final_review_statement": bool(final_review_ok),
        },
        "4; 15": {
            "resolved": bool(terminology_ok),
            "approved_third_party_wording": bool(terminology_ok),
        },
    }
    checks["all_resolved"] = all(item["resolved"] for item in checks.values())
    return {"checks": checks, "all_resolved": checks["all_resolved"], "findings": findings}


def _check_finding(location: str, description: str, remediation: str) -> dict[str, str]:
    return {"location": location, "description": description, "remediation": remediation}


def _blueprint_story_text(blueprint_fixture: dict[str, Any] | None, story_key: str) -> str:
    blueprint = (blueprint_fixture or {}).get("blueprint") or {}
    for milestone in blueprint.get("milestones") or []:
        for epic in milestone.get("epics") or []:
            for story in epic.get("stories") or []:
                if str(story.get("key")) == story_key:
                    criteria = " ".join(
                        f"GIVEN {item.get('given')} WHEN {item.get('when')} THEN {item.get('then')}"
                        for item in story.get("acceptance_criteria") or []
                    )
                    return f"{story.get('title')} {criteria}"
    return ""


def _b19_p6_timing_findings(
    document: dict[str, Any], commercial: dict[str, Any]
) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    clauses = _clause_texts(document)
    schedule2 = _schedule(document, "2") or {}
    statement = B19_P6_FINAL_ACCEPTANCE_STATEMENT
    payments = document.get("payment_schedule") or []
    final_trigger = str((payments[-1] or {}).get("trigger") or "") if payments else ""
    if statement not in _flat(clauses.get("4", "")):
        findings.append(
            _check_finding(
                "4",
                "Clause 4 does not state the B19 immediate-P6-on-Final-Acceptance rule.",
                "Apply the exact B19 wording to Clauses 4.2(f), 4.4 and 4.5.",
            )
        )
    if statement not in _flat(clauses.get("5", "")):
        findings.append(
            _check_finding(
                "5",
                "Clause 5 does not state the B19 immediate-P6-on-Final-Acceptance rule.",
                "Apply the exact B19 wording to Clauses 5.5-5.7 and keep the B17 later-of rule.",
            )
        )
    if statement not in _flat(final_trigger):
        findings.append(
            _check_finding(
                "payment_schedule.P6",
                "The P6 payment-schedule trigger does not use the approved B19 wording.",
                "Render the P6 trigger from B19.",
            )
        )
    if statement not in _flat(schedule2.get("payment_schedule") or []):
        findings.append(
            _check_finding(
                "Schedule 2 payment_schedule.P6",
                "Schedule 2 P6 does not use the approved B19 wording.",
                "Synchronise Schedule 2 from the commercial record.",
            )
        )
    if statement not in _flat(schedule2.get("final_acceptance_definition")):
        findings.append(
            _check_finding(
                "Schedule 2 final_acceptance_definition",
                "Schedule 2 final acceptance definition does not carry the B19 wording.",
                "Synchronise the final acceptance definition.",
            )
        )
    combined = _flat(_all_text(document))
    if "after the ten-Business-Day Final Acceptance review period" in combined:
        findings.append(
            _check_finding(
                "4; 5; Schedule 2",
                "A P6 trigger still requires the full ten-Business-Day review period to expire, "
                "contradicting B19 early Final Acceptance invoicing.",
                "Remove the residual post-review-period wording.",
            )
        )
    if "Final Acceptance remains the sole trigger" not in combined and (
        "sole trigger" not in combined
    ):
        findings.append(
            _check_finding(
                "5",
                "The document no longer records Final Acceptance as the sole release trigger.",
                "Keep the sole-trigger rule alongside B19.",
            )
        )
    return findings


def _b20_invoice_cap_findings(
    document: dict[str, Any], commercial: dict[str, Any]
) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    clauses = _clause_texts(document)
    schedule2 = _schedule(document, "2") or {}
    clause15 = _flat(clauses.get("15", ""))
    for required in (
        B20_NET_INVOICED_FORMULA,
        "Maximum Net Invoiced = USD 480,000",
        B20_ADDITIONAL_INVOICE_FORMULA,
    ):
        if required not in clause15:
            findings.append(
                _check_finding(
                    "15",
                    f"Clause 15 does not state the B20 net-invoiced rule: {required}.",
                    "Apply the B20 cap, Credit Note and additional-invoice rules.",
                )
            )
    for required in (
        B20_NET_INVOICED_FORMULA,
        B20_ADDITIONAL_INVOICE_FORMULA,
    ):
        if required not in _flat(schedule2):
            findings.append(
                _check_finding(
                    "Schedule 2",
                    f"Schedule 2 does not state the B20 formula: {required}.",
                    "Synchronise Schedule 2 from the commercial record.",
                )
            )
    combined = _flat(_all_text(document))
    if "The total of all invoices may not exceed" in combined:
        findings.append(
            _check_finding(
                "15; Schedule 2",
                "A gross-invoice cap still conflicts with the B20 net-invoiced/Credit Note "
                "reconciliation.",
                "Remove the gross-invoice ceiling and apply the net-invoiced cap.",
            )
        )
    expected = (
        ("480000", "0", "480000", 0.0, 0.0),
        ("480000", "30000", "470000", 20000.0, 0.0),
        ("480000", "30000", "480000", 30000.0, 0.0),
        ("480000", "0", "450000", 0.0, 30000.0),
    )
    for invoices, credits, earned, additional, credit_note in expected:
        result = invoice_reconciliation(
            earned_amount_usd=float(earned),
            total_invoices_usd=float(invoices),
            valid_credit_notes_usd=float(credits),
        )
        if (
            abs(result["additional_invoice_usd"] - additional) > 0.01
            or abs(result["credit_note_usd"] - credit_note) > 0.01
            or result["net_cap_breached_initially"]
            or result["net_cap_breached_after_additional_invoice"]
        ):
            findings.append(
                _check_finding(
                    "15",
                    "The B20 invoice-cap arithmetic fails the approved worked example "
                    f"({invoices}/{credits}/{earned}).",
                    "Apply the net-invoiced cap and Credit Note arithmetic.",
                )
            )
    return findings


def _b21_business_day_findings(
    document: dict[str, Any], commercial: dict[str, Any]
) -> list[dict[str, str]]:
    from datetime import date

    findings: list[dict[str, str]] = []
    clauses = _clause_texts(document)
    if B21_BUSINESS_DAY_DEFINITION not in _flat(clauses.get("1", "")):
        findings.append(
            _check_finding(
                "1",
                "Clause 1 does not state the B21 Berlin Business Day definition and timezone.",
                "Add the exact B21 definition to Clause 1.",
            )
        )
    clause5 = _flat(clauses.get("5", ""))
    if "17:00 Europe/Berlin" not in clause5:
        findings.append(
            _check_finding(
                "5",
                "Clause 5 does not state the 17:00 Europe/Berlin deadline on the last Business Day.",
                "State the B21 deadline rule for review, correction, re-review and escalation.",
            )
        )
    clause15 = _flat(clauses.get("15", ""))
    if "17:00 Europe/Berlin" not in clause15:
        findings.append(
            _check_finding(
                "15",
                "Clause 15 does not state the 17:00 Europe/Berlin reconciliation deadline.",
                "Apply the B21 deadline rule to reconciliation.",
            )
        )
    clause6 = _flat(clauses.get("6", ""))
    if "corresponding local time on the next Business Day" not in clause6:
        findings.append(
            _check_finding(
                "6",
                "Clause 6 does not state the B21 Severity 1 restoration time-of-day rule.",
                "Apply the corresponding local time on the next Business Day and keep the "
                "4-hour response continuous.",
            )
        )
    if (
        next_business_day(date(2026, 12, 24)) != date(2026, 12, 28)
        or _is_business_day(date(2026, 12, 25))
        or _is_business_day(date(2026, 12, 26))
        or _is_business_day(date(2026, 12, 27))
        or _is_business_day(date(2026, 5, 14))
    ):
        findings.append(
            _check_finding(
                "1; commercial-terms",
                "The Berlin holiday calendar does not skip 25 December 2026 and Ascension Day.",
                "Use the official Berlin holiday calendar.",
            )
        )
    before = business_day_deadline(date(2026, 3, 27))
    after = business_day_deadline(date(2026, 3, 30))
    if before.utcoffset().total_seconds() != 3600 or after.utcoffset().total_seconds() != 7200:
        findings.append(
            _check_finding(
                "1",
                "The Europe/Berlin deadline helper does not handle the DST change.",
                "Use the Europe/Berlin timezone.",
            )
        )
    return findings


def _b22_revision_traceability_findings(
    document: dict[str, Any],
    commercial: dict[str, Any],
    *,
    evidence_text: str | None = None,
) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    index = document.get("revision_index")
    number = document.get("revision_number")
    label = str(document.get("revision_label") or "")
    internal = document.get("revision")
    if owner_decisions_5_20a(commercial):
        expected_index, expected_number, expected_label = 8, 9, "Revision 9"
    elif owner_decisions_5_18(commercial):
        expected_index, expected_number, expected_label = 7, 8, "Revision 8"
    else:
        expected_index, expected_number, expected_label = 6, 7, "Revision 7"
    if index != expected_index or number != expected_number or label != expected_label:
        findings.append(
            _check_finding(
                "revision metadata",
                f"The document does not carry the current revision fields "
                f"(revision_index {expected_index}, revision_number {expected_number}, "
                f"revision_label {expected_label!r}).",
                "Add the B22 structured revision fields.",
            )
        )
    if internal != index:
        findings.append(
            _check_finding(
                "revision metadata",
                "The legacy 0-based revision field does not agree with revision_index.",
                "Keep the 0-based index aligned for backward compatibility.",
            )
        )
    clause7 = _flat(_clause_texts(document).get("7", ""))
    expected_history = (
        B22_OWNER_DECISION_HISTORY.replace("Revision 4", "Revision 5")
        if owner_decisions_5_20a(commercial)
        else B22_OWNER_DECISION_HISTORY
    )
    if expected_history not in clause7:
        findings.append(
            _check_finding(
                "7",
                "Clause 7 does not show when each owner-decision group was first applied and "
                "that it persists in later revisions.",
                "Add the B22 decision-application history.",
            )
        )
    if owner_decisions_5_18(commercial) and CF_OWNER_DECISION_HISTORY not in clause7:
        findings.append(
            _check_finding(
                "7",
                "Clause 7 does not record that CF-01 and CF-02 were first applied in Revision 8.",
                "Append the CF-01/CF-02 decision-application history.",
            )
        )
    if owner_decisions_5_20a(commercial):
        for required in (
            "B28 is separately recorded",
            "OD-2 and OD-3 are recorded in the Phase 5.20A owner-decision record and first applied in Revision 9",
        ):
            if required not in clause7:
                findings.append(
                    _check_finding(
                        "7",
                        "Clause 7 does not record the Revision 9 B28/OD-2/OD-3 decisions.",
                        "Append the Phase 5.20A decision-application history.",
                    )
                )
    if evidence_text is not None:
        required_label = (
            "Revision 9"
            if owner_decisions_5_20a(commercial)
            else ("Revision 8" if owner_decisions_5_18(commercial) else "Revision 7")
        )
        if required_label not in evidence_text or "persist" not in evidence_text:
            findings.append(
                _check_finding(
                    "evidence",
                    f"The evidence record does not show the {required_label} decision history.",
                    "Synchronise the owner-decision evidence record.",
                )
            )
        if owner_decisions_5_18(commercial) and (
            "CF-01" not in evidence_text or "CF-02" not in evidence_text
        ):
            findings.append(
                _check_finding(
                    "evidence",
                    "The evidence record does not show the CF-01/CF-02 Revision 8 decisions.",
                    "Synchronise the owner-decision evidence record.",
                )
            )
    return findings


def _b23_repeated_rejection_findings(
    document: dict[str, Any], commercial: dict[str, Any]
) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    clauses = _clause_texts(document)
    clause5 = _flat(clauses.get("5", ""))
    for required in (
        "previously registered defect was not fully fixed",
        "new material defect or regression",
        "objectively could not have been detected",
        "violated a related acceptance criterion or mandatory requirement",
        "Each repeated rejection must describe the violation and cite the applicable criterion",
        "must not introduce new requirements outside the agreed scope",
    ):
        if required not in clause5:
            findings.append(
                _check_finding(
                    "5",
                    f"Clause 5 does not state the B23 repeated-rejection rule: {required}.",
                    "Apply the B23 grounds to stories, milestones and Final Acceptance.",
                )
            )
    if "new material defect or regression" not in _flat(document.get("acceptance_process")):
        findings.append(
            _check_finding(
                "acceptance_process",
                "acceptance_process does not carry the B23 repeated-rejection rule.",
                "Synchronise the acceptance narrative fields.",
            )
        )
    if "new material defect or regression" not in _flat(
        (_schedule(document, "2") or {}).get("final_acceptance_definition")
    ):
        findings.append(
            _check_finding(
                "Schedule 2 final_acceptance_definition",
                "Schedule 2 final_acceptance_definition does not carry the B23 "
                "repeated-rejection rule.",
                "Synchronise Schedule 2.",
            )
        )
    if "new material defect or regression" not in _flat((_schedule(document, "2") or {}).get("acceptance_process")):
        findings.append(
            _check_finding(
                "Schedule 2 acceptance_process",
                "Schedule 2 does not carry the B23 repeated-rejection rule.",
                "Synchronise Schedule 2.",
            )
        )
    return findings


def _b24_acceptance_pack_findings(
    document: dict[str, Any],
    commercial: dict[str, Any],
    blueprint_fixture: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    statement = B24_ACCEPTANCE_PACK_STATEMENT
    clauses = _clause_texts(document)
    schedule2 = _schedule(document, "2") or {}
    if statement not in _flat(clauses.get("5", "")):
        findings.append(
            _check_finding(
                "5.1",
                "Clause 5.1 does not require the exact B24 acceptance-pack statement.",
                "Add the B24 statement to the acceptance-pack contents.",
            )
        )
    if statement not in _flat(_sowb_13_criteria(document)):
        findings.append(
            _check_finding(
                "Schedule 1 SOWB-13",
                "The SOWB-13 acceptance criteria do not require the exact B24 statement.",
                "Synchronise the Blueprint and Schedule 1.",
            )
        )
    if statement not in _flat(schedule2):
        findings.append(
            _check_finding(
                "Schedule 2",
                "Schedule 2 does not record the exact B24 acceptance-pack statement.",
                "Synchronise Schedule 2.",
            )
        )
    if str(document.get("acceptance_pack_statement") or "") != statement:
        findings.append(
            _check_finding(
                "acceptance_pack_statement",
                "The structured document does not carry the exact B24 statement.",
                "Set the B24 structured field.",
            )
        )
    if blueprint_fixture is not None and statement not in _blueprint_story_text(
        blueprint_fixture, "SOWB-13"
    ):
        findings.append(
            _check_finding(
                "Blueprint SOWB-13",
                "The fixed Blueprint SOWB-13 acceptance criteria do not require the B24 statement.",
                "Advance the Blueprint version with the B24 criterion and preserve history.",
            )
        )
    state = commercial.get("acceptance_pack_statement") or {}
    if state.get("confirmed_by_current_run_state") is not True:
        findings.append(
            _check_finding(
                "acceptance pack",
                "The B24 statement is not confirmed by the current-run state.",
                "Generate the statement from the actual approval/external-write state.",
            )
        )
    return findings


def _b25_gdpr_evidence_findings(
    document: dict[str, Any], commercial: dict[str, Any]
) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    clauses = _clause_texts(document)
    clause10 = _flat(clauses.get("10", ""))
    if B25_GDPR_EVIDENCE_STATEMENT not in clause10:
        findings.append(
            _check_finding(
                "10.2",
                "Clause 10.2 does not use the approved narrow B25 GDPR evidence wording.",
                "Replace the broad GDPR-principles claim with the B25 statement.",
            )
        )
    combined = _flat(_all_text(document))
    if "GDPR principles are implemented" in combined:
        findings.append(
            _check_finding(
                "10",
                "The document still claims implementation of GDPR principles.",
                "Use the B25 demonstrable-controls wording.",
            )
        )
    if "do not establish or certify compliance with the GDPR" not in combined:
        findings.append(
            _check_finding(
                "10",
                "The document does not disclaim GDPR compliance certification.",
                "Apply the B25 statement.",
            )
        )
    return findings


def advanced_deterministic_checks_517(
    document: dict[str, Any],
    commercial: dict[str, Any],
    *,
    blueprint_fixture: dict[str, Any] | None = None,
    evidence_text: str | None = None,
) -> dict[str, Any]:
    """Run the seven Phase 5.17B checks for the seven unique Revision 6 findings."""
    checks = {
        "p6_final_acceptance_timing": _b19_p6_timing_findings(document, commercial),
        "invoice_cap_credit_notes": _b20_invoice_cap_findings(document, commercial),
        "business_day_definition": _b21_business_day_findings(document, commercial),
        "revision_traceability": _b22_revision_traceability_findings(
            document, commercial, evidence_text=evidence_text
        ),
        "repeated_rejection_remediation": _b23_repeated_rejection_findings(
            document, commercial
        ),
        "acceptance_pack_statement": _b24_acceptance_pack_findings(
            document, commercial, blueprint_fixture
        ),
        "gdpr_evidence": _b25_gdpr_evidence_findings(document, commercial),
    }
    return {
        "ok": all(not findings for findings in checks.values()),
        "checks": {
            name: {"ok": not findings, "findings": findings}
            for name, findings in checks.items()
        },
    }


def _cf01_required_phrases() -> tuple[str, ...]:
    return (
        "previously registered defect was not fully fixed",
        "new material defect or regression",
        "objectively could not have been detected",
        "violated a related acceptance criterion or mandatory requirement",
        "must describe the violation and cite the applicable criterion",
        "must not introduce new requirements outside the agreed scope",
    )


def _story_texts_for_keys(document: dict[str, Any], keys: tuple[str, ...]) -> dict[str, str]:
    result: dict[str, str] = {}
    for milestone in _schedule_1_milestones(document).values():
        for epic in milestone.get("epics") or []:
            for story in epic.get("stories") or []:
                title = str(story.get("title") or "")
                key = title.split(" ", 1)[0]
                if key in keys:
                    result[key] = " ".join(
                        [title]
                        + [str(item) for item in story.get("acceptance_criteria") or []]
                        + [str(story.get(field) or "") for field in ("as_a", "i_want", "so_that")]
                    )
    return result


def _cf01_b23_consistency_findings(
    document: dict[str, Any],
    commercial: dict[str, Any],
    *,
    blueprint_fixture: dict[str, Any] | None = None,
    brief: dict[str, Any] | None = None,
    plan: dict[str, Any] | None = None,
    evidence_text: str | None = None,
    pdf_text: str | None = None,
    word_text: str | None = None,
) -> list[dict[str, str]]:
    """CF-01: every repeated-rejection representation carries the B23 four grounds."""
    findings: list[dict[str, str]] = []
    required = _cf01_required_phrases()
    clauses = _clause_texts(document)
    schedule2 = _schedule(document, "2") or {}

    strict_surfaces: list[tuple[str, str]] = [
        ("Clause 5", clauses.get("5", "")),
        ("acceptance_process", str(document.get("acceptance_process") or "")),
        (
            "Schedule 2 acceptance_process",
            str(schedule2.get("acceptance_process") or ""),
        ),
        (
            "Schedule 2 final_acceptance_definition",
            str(schedule2.get("final_acceptance_definition") or ""),
        ),
    ]

    def require_full_rule(location: str, text: str) -> None:
        lower = _lower(text)
        missing = [phrase for phrase in required if phrase not in lower]
        if missing:
            findings.append(
                _check_finding(
                    location,
                    "The repeated-rejection representation does not carry all four B23 grounds "
                    "and the description/criterion requirements; missing: "
                    + "; ".join(missing)
                    + ".",
                    "Replace every narrower limitation with the complete B23 four-ground rule.",
                )
            )

    for location, text in strict_surfaces:
        require_full_rule(location, text)

    for location, text in (
        ("executive_summary", str(document.get("executive_summary") or "")),
        (
            "assumptions_and_dependencies",
            " ".join(str(item) for item in document.get("assumptions_and_dependencies") or []),
        ),
        (
            "compliance_notes",
            " ".join(str(item) for item in document.get("compliance_notes") or []),
        ),
    ):
        lower = _lower(text)
        if (
            ("repeated" in lower and ("reject" in lower or "re-review" in lower))
            or "b23" in lower
            or "repeated rejection" in lower
        ):
            require_full_rule(location, text)

    for location, text in (
        ("evidence", evidence_text),
        ("PDF", pdf_text),
        ("Word", word_text),
        ("Jira/Notion plan", json.dumps(plan, ensure_ascii=False, sort_keys=True) if plan else None),
        (
            "Blueprint",
            json.dumps(
                (blueprint_fixture or {}).get("blueprint") or {},
                ensure_ascii=False,
                sort_keys=True,
            )
            if blueprint_fixture
            else None,
        ),
    ):
        if text is None:
            continue
        lower = _lower(text)
        if "repeated" in lower and ("reject" in lower or "re-review" in lower):
            require_full_rule(location, text)

    # Story-level and SOWB-10-13 surfaces must not state a narrower rule.
    for key, text in _story_texts_for_keys(
        document, ("SOWB-9", "SOWB-10", "SOWB-11", "SOWB-12", "SOWB-13")
    ).items():
        lower = _lower(text)
        if "repeated" in lower and ("reject" in lower or "re-review" in lower):
            require_full_rule(f"Schedule 1 {key}", text)

    # The B23 rule must expressly reach individual story acceptance and Final Acceptance.
    clause5_lower = _lower(clauses.get("5", ""))
    for phrase in (
        "repeated-rejection grounds in clause 5.4 (b23) apply to individual story acceptance",
        "final acceptance pack",
    ):
        if phrase not in clause5_lower:
            findings.append(
                _check_finding(
                    "Clause 5.5A",
                    "Clause 5 does not expressly apply the B23 repeated-rejection grounds to "
                    "individual story acceptance and Final Acceptance.",
                    "Cross-reference the B23 grounds in Clauses 5.1A and 5.5A.",
                )
            )

    structured = commercial.get("repeated_rejection") or {}
    if list(structured.get("grounds") or []) != list(B23_REPEATED_REJECTION_GROUNDS):
        findings.append(
            _check_finding(
                "commercial repeated_rejection",
                "The structured repeated-rejection grounds are not exactly the four B23 grounds.",
                "Store exactly the four B23 grounds in the commercial record.",
            )
        )
    if structured.get("four_grounds_only") is not True:
        findings.append(
            _check_finding(
                "commercial repeated_rejection",
                "The structured record does not mark the four grounds as exhaustive.",
                "Record that no narrower repeated-rejection limitation applies.",
            )
        )
    schedule2_repeated = schedule2.get("repeated_rejection") or {}
    if list(schedule2_repeated.get("grounds") or []) != list(
        B23_REPEATED_REJECTION_GROUNDS
    ):
        findings.append(
            _check_finding(
                "Schedule 2 repeated_rejection",
                "Schedule 2 does not carry exactly the four B23 grounds.",
                "Synchronise Schedule 2 from the commercial record.",
            )
        )

    # Structured acceptance/evidence fields must also carry the full rule.
    for location, text in (
        ("commercial acceptance_process", str(commercial.get("acceptance_process") or "")),
        (
            "commercial final_acceptance_definition",
            str(commercial.get("final_acceptance_definition") or ""),
        ),
    ):
        if B23_REPEATED_REJECTION_RULE not in _flat(text):
            findings.append(
                _check_finding(
                    location,
                    "The commercial record does not carry the complete B23 rule.",
                    "Synchronise the acceptance narrative from the B23 four-ground rule.",
                )
            )

    # No residual single-ground wording may remain in any representation.
    residual_texts: list[tuple[str, str]] = [
        ("document", " ".join(_all_text(document))),
        ("commercial record", " ".join(_all_text(commercial))),
        ("evidence", evidence_text or ""),
        ("PDF", pdf_text or ""),
        ("Word", word_text or ""),
        (
            "Jira/Notion plan",
            json.dumps(plan, ensure_ascii=False, sort_keys=True) if plan else "",
        ),
        (
            "business brief",
            json.dumps(brief, ensure_ascii=False, sort_keys=True) if brief else "",
        ),
        (
            "Blueprint",
            json.dumps(
                (blueprint_fixture or {}).get("blueprint") or {},
                ensure_ascii=False,
                sort_keys=True,
            )
            if blueprint_fixture
            else "",
        ),
    ]
    for location, text in residual_texts:
        lower = _lower(text)
        for phrase in CF01_FORBIDDEN_RESIDUAL_PHRASES:
            if phrase in lower:
                findings.append(
                    _check_finding(
                        location,
                        f"A residual repeated-rejection limitation remains: {phrase!r}.",
                        "Remove the narrower repeated-rejection wording.",
                    )
                )
    return findings


def _cf02_external_call_findings(
    document: dict[str, Any],
    commercial: dict[str, Any],
    *,
    blueprint_fixture: dict[str, Any] | None = None,
    brief: dict[str, Any] | None = None,
    plan: dict[str, Any] | None = None,
    config: dict[str, Any] | None = None,
    evidence_text: str | None = None,
    pdf_text: str | None = None,
    word_text: str | None = None,
) -> list[dict[str, str]]:
    """CF-02: every representation forbids all external calls and read-only access."""
    findings: list[dict[str, str]] = []
    statement = CF02_EXTERNAL_CALL_POLICY_STATEMENT
    clauses = _clause_texts(document)
    schedule1 = _schedule(document, "1") or {}
    schedule2 = _schedule(document, "2") or {}
    story_texts = _story_texts_for_keys(document, ("SOWB-9",))

    required_surfaces: list[tuple[str, str]] = [
        ("Clause 2", clauses.get("2", "")),
        ("Clause 5", clauses.get("5", "")),
        ("acceptance_process", str(document.get("acceptance_process") or "")),
        ("executive_summary", str(document.get("executive_summary") or "")),
        (
            "assumptions_and_dependencies",
            " ".join(str(item) for item in document.get("assumptions_and_dependencies") or []),
        ),
        (
            "compliance_notes",
            " ".join(str(item) for item in document.get("compliance_notes") or []),
        ),
        (
            "Schedule 1 SOWB-9",
            story_texts.get("SOWB-9", ""),
        ),
        (
            "Schedule 1 definition_of_done",
            " ".join(str(item) for item in schedule1.get("definition_of_done") or []),
        ),
        (
            "Schedule 2 acceptance_process",
            str(schedule2.get("acceptance_process") or ""),
        ),
        (
            "Schedule 2 final_acceptance_definition",
            str(schedule2.get("final_acceptance_definition") or ""),
        ),
        (
            "Schedule 2 external_calls_policy",
            json.dumps(schedule2.get("external_calls_policy") or {}, ensure_ascii=False),
        ),
        ("commercial acceptance_process", str(commercial.get("acceptance_process") or "")),
        (
            "commercial final_acceptance_definition",
            str(commercial.get("final_acceptance_definition") or ""),
        ),
    ]
    for location, text in required_surfaces:
        if statement not in _flat(text):
            findings.append(
                _check_finding(
                    location,
                    "The surface does not carry the exact CF-02 prohibition of every external "
                    "call, including read-only calls, with local synthetic data and simulated "
                    "integrations only.",
                    "Apply the CF-02 SOWB-9 policy statement verbatim.",
                )
            )

    for location, text in (
        ("evidence", evidence_text),
        ("PDF", pdf_text),
        ("Word", word_text),
        (
            "business brief",
            json.dumps(brief, ensure_ascii=False, sort_keys=True) if brief is not None else None,
        ),
        (
            "Jira/Notion plan",
            json.dumps(plan, ensure_ascii=False, sort_keys=True) if plan is not None else None,
        ),
        (
            "live config",
            json.dumps(config, ensure_ascii=False, sort_keys=True) if config is not None else None,
        ),
        (
            "Blueprint SOWB-9",
            _blueprint_story_text(blueprint_fixture, "SOWB-9")
            if blueprint_fixture is not None
            else None,
        ),
        (
            "Blueprint definition_of_done",
            " ".join(
                str(item)
                for item in ((blueprint_fixture or {}).get("blueprint") or {}).get(
                    "definition_of_done"
                )
                or []
            )
            if blueprint_fixture is not None
            else None,
        ),
    ):
        if text is None:
            continue
        if statement not in _flat(text):
            missing = [
                location,
                "does not carry the exact CF-02 zero-external-calls statement",
            ]
            findings.append(
                _check_finding(
                    missing[0],
                    missing[1] + " including read-only calls and local synthetic simulation.",
                    "Synchronise the CF-02 statement to this surface.",
                )
            )

    policy = commercial.get("external_calls_policy") or {}
    if statement not in str(policy.get("statement") or ""):
        findings.append(
            _check_finding(
                "commercial external_calls_policy",
                "The structured policy is missing the exact CF-02 statement.",
                "Store the approved CF-02 policy statement.",
            )
        )
    for flag, expected in (
        ("prohibits_external_calls", True),
        ("includes_read_only_calls", True),
        ("zero_external_calls", True),
        ("zero_external_writes", True),
        ("external_access_permitted", False),
        ("local_synthetic_data_only", True),
        ("integration_simulation_only", True),
    ):
        if policy.get(flag) is not expected:
            findings.append(
                _check_finding(
                    "commercial external_calls_policy",
                    f"The structured CF-02 flag {flag!r} must be {expected!r}.",
                    "Record the approved zero-external-calls policy.",
                )
            )
    schedule_policy = schedule2.get("external_calls_policy") or {}
    if schedule_policy.get("statement") != statement or any(
        schedule_policy.get(flag) is not expected
        for flag, expected in (
            ("prohibits_external_calls", True),
            ("includes_read_only_calls", True),
            ("zero_external_calls", True),
            ("zero_external_writes", True),
            ("external_access_permitted", False),
            ("local_synthetic_data_only", True),
            ("integration_simulation_only", True),
        )
    ):
        findings.append(
            _check_finding(
                "Schedule 2 external_calls_policy",
                "Schedule 2 does not mirror the structured CF-02 policy.",
                "Synchronise Schedule 2 from the commercial record.",
            )
        )

    # Scan every relevant representation for wording that would permit read-only or external
    # access.  Remove the canonical statement first so its own words are not misread.
    permissive_patterns = (
        r"(?i)no\s+live\s+writes?",
        r"(?i)external\s+writes?\s+are\s+out\s+of\s+scope",
        r"(?i)no\s+external\s+jira\s+or\s+notion\s+write[^.]{0,80}without",
        r"(?i)read[- ]only\s+(?:access|call|calls|reads?)\s+(?:is|are)\s+(?:allowed|permitted|authori[sz]ed)",
        r"(?i)(?:allowed|permitted|authori[sz]ed|may|can)\s+(?:make\s+)?(?:an?\s+)?read[- ]only\s+(?:access|call|calls|reads?)",
        r"(?i)(?:allowed|permitted|authori[sz]ed|may|can)\s+(?:make\s+)?(?:an?\s+)?external\s+(?:call|access)",
        r"(?i)external\s+calls?\s+(?:are|is)\s+(?:allowed|permitted)",
    )
    all_surfaces: list[tuple[str, str]] = [
        ("document", " ".join(_all_text(document))),
        ("commercial record", " ".join(_all_text(commercial))),
        ("evidence", evidence_text or ""),
        ("PDF", pdf_text or ""),
        ("Word", word_text or ""),
        (
            "Jira/Notion plan",
            json.dumps(plan, ensure_ascii=False, sort_keys=True) if plan else "",
        ),
        (
            "business brief",
            json.dumps(brief, ensure_ascii=False, sort_keys=True) if brief else "",
        ),
        (
            "live config",
            json.dumps(config, ensure_ascii=False, sort_keys=True) if config else "",
        ),
        (
            "Blueprint",
            json.dumps(blueprint_fixture, ensure_ascii=False, sort_keys=True)
            if blueprint_fixture
            else "",
        ),
    ]
    for location, text in all_surfaces:
        normalized = _flat(text).replace(_flat(statement), " ")
        for pattern in permissive_patterns:
            if re.search(pattern, normalized):
                findings.append(
                    _check_finding(
                        location,
                        "The representation still contains wording that limits the prohibition "
                        "to writes or permits read-only/external access.",
                        "Remove the permissive wording and carry the CF-02 policy.",
                    )
                )
        for sentence in re.split(r"(?<=[.!?])\s+", normalized):
            if re.search(
                r"(?i)(?:no|zero|without)\s+external\s+writes?\b", sentence
            ) and "external call" not in sentence.lower():
                findings.append(
                    _check_finding(
                        location,
                        "A sentence prohibits only external writes without prohibiting external "
                        "calls: " + sentence[:160],
                        "Prohibit all external calls, including read-only calls, and external writes.",
                    )
                )
    return findings


def advanced_deterministic_checks_518(
    document: dict[str, Any],
    commercial: dict[str, Any],
    *,
    blueprint_fixture: dict[str, Any] | None = None,
    brief: dict[str, Any] | None = None,
    plan: dict[str, Any] | None = None,
    config: dict[str, Any] | None = None,
    evidence_text: str | None = None,
    pdf_text: str | None = None,
    word_text: str | None = None,
) -> dict[str, Any]:
    """Run the two Phase 5.18 CF-01/CF-02 deterministic checks."""
    checks = {
        "cf01_b23_four_grounds_consistency": _cf01_b23_consistency_findings(
            document,
            commercial,
            blueprint_fixture=blueprint_fixture,
            brief=brief,
            plan=plan,
            evidence_text=evidence_text,
            pdf_text=pdf_text,
            word_text=word_text,
        ),
        "cf02_zero_external_calls": _cf02_external_call_findings(
            document,
            commercial,
            blueprint_fixture=blueprint_fixture,
            brief=brief,
            plan=plan,
            config=config,
            evidence_text=evidence_text,
            pdf_text=pdf_text,
            word_text=word_text,
        ),
    }
    return {
        "ok": all(not findings for findings in checks.values()),
        "checks": {
            name: {"ok": not findings, "findings": findings}
            for name, findings in checks.items()
        },
    }


def revision_7_finding_resolution(
    document: dict[str, Any],
    commercial: dict[str, Any],
    blueprint_fixture: dict[str, Any] | None = None,
    *,
    brief: dict[str, Any] | None = None,
    plan: dict[str, Any] | None = None,
    config: dict[str, Any] | None = None,
    evidence_text: str | None = None,
    pdf_text: str | None = None,
    word_text: str | None = None,
) -> dict[str, Any]:
    """Deterministically verify the two consolidated Revision 7 findings are fixed."""
    checks = advanced_deterministic_checks_518(
        document,
        commercial,
        blueprint_fixture=blueprint_fixture,
        brief=brief,
        plan=plan,
        config=config,
        evidence_text=evidence_text,
        pdf_text=pdf_text,
        word_text=word_text,
    )["checks"]
    return {
        "checks": {
            name: {"resolved": item["ok"], "findings": item["findings"]}
            for name, item in checks.items()
        },
        "all_resolved": all(item["ok"] for item in checks.values()),
        "findings": [
            finding for item in checks.values() for finding in item["findings"]
        ],
    }


def revision_6_finding_resolution(
    document: dict[str, Any],
    commercial: dict[str, Any],
    blueprint_fixture: dict[str, Any] | None = None,
    *,
    evidence_text: str | None = None,
) -> dict[str, Any]:
    """Deterministically verify the seven unique Revision 6 findings are fixed."""
    checks = advanced_deterministic_checks_517(
        document,
        commercial,
        blueprint_fixture=blueprint_fixture,
        evidence_text=evidence_text,
    )["checks"]
    resolved = {name: item["ok"] for name, item in checks.items()}
    return {
        "checks": {
            name: {
                "resolved": item["ok"],
                "findings": item["findings"],
            }
            for name, item in checks.items()
        },
        "all_resolved": all(resolved.values()),
        "findings": [
            finding for item in checks.values() for finding in item["findings"]
        ],
    }


def advanced_deterministic_checks(
    document: dict[str, Any],
    commercial: dict[str, Any],
    *,
    blueprint_fixture: dict[str, Any] | None = None,
    manifest: dict[str, Any] | None = None,
    pdf_text: str | None = None,
) -> dict[str, Any]:
    """Run the five Phase 5.15B deterministic checks as a named result."""
    checks = {
        "dependency_circularity": _dependency_circularity_findings(
            document, commercial, blueprint_fixture
        ),
        "payment_terms_consistency": _payment_terms_consistency_findings(
            document, commercial
        ),
        "financial_deadlines": _financial_deadline_findings(document, commercial),
        "resolved_defect_recurrence": _resolved_defect_recurrence_findings(
            document, commercial
        ),
        "cross_surface_consistency": _cross_surface_consistency_findings(
            document,
            commercial,
            blueprint_fixture=blueprint_fixture,
            manifest=manifest,
            pdf_text=pdf_text,
        ),
    }
    return {
        "ok": all(not findings for findings in checks.values()),
        "checks": {
            name: {"ok": not findings, "findings": findings}
            for name, findings in checks.items()
        },
    }


def revision_4_finding_resolution(
    document: dict[str, Any],
    commercial: dict[str, Any],
    blueprint_fixture: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Deterministically verify the three Revision 4 audit findings are fixed in a candidate."""
    clauses = _clause_texts(document)
    clause4 = clauses.get("4", "")
    clause5 = clauses.get("5", "")
    clause15 = clauses.get("15", "")
    criteria = _sowb_13_criteria(document)
    schedule1_m4 = _schedule_1_milestones(document).get("M4") or {}
    payments = list(document.get("payment_schedule") or [])
    p1_trigger = str((payments[0] or {}).get("trigger") or "") if payments else ""
    sowb13_ok = bool(criteria) and any(
        _b12_simulation_text_present(item) for item in criteria
    )
    m4_ok = False
    m4_ok = not (
        "hypercare" in _lower(schedule1_m4.get("objective"))
        and not _any(
            (r"without\s+starting", r"without\s+requiring", r"not\s+start"),
            _lower(schedule1_m4.get("objective")),
        )
    )
    p1_ok = (
        _has_exact(clause4, B10_P1_TRIGGER_STATEMENT)
        and _has_exact(p1_trigger, B10_P1_TRIGGER_STATEMENT)
        and "fixed blueprint baseline recorded in the offline demonstration"
        not in _lower(clause4)
    )
    reconciliation_ok = (
        _has_exact(clause15, B11_FINAL_RECONCILIATION_STATEMENT)
        and _any(
            (
                r"late[^.]{0,120}(?:does|shall|will)\s+not\s+extend[^.]{0,120}refund",
                r"late[^.]{0,120}does\s+not\s+extend[^.]{0,120}period",
            ),
            clause15,
        )
    )
    circular = _dependency_circularity_findings(
        document, commercial, blueprint_fixture
    )
    sowb13_circularity_ok = (
        bool(clauses.get("5")) and bool(clauses.get("6")) and bool(clauses.get("8"))
        and sowb13_ok
        and _b12_simulation_text_present(clause5)
        and not any("cycle" in str(item.get("description", "")).lower() for item in circular)
    )
    checks = {
        "5; Schedule 1, SOWB-13": {
            "resolved": bool(sowb13_circularity_ok and m4_ok),
            "sowb13_simulation_present": sowb13_ok,
            "m4_objective_no_longer_requires_hypercare_completion": m4_ok,
            "no_dependency_cycle": not any(
                "cycle" in str(item.get("description", "")).lower() for item in circular
            ),
        },
        "4; payment_schedule.P1": {
            "resolved": bool(p1_ok),
            "b10_exact_statement_in_clause_4": _has_exact(
                clause4, B10_P1_TRIGGER_STATEMENT
            ),
            "b10_exact_statement_in_payment_schedule": _has_exact(
                p1_trigger, B10_P1_TRIGGER_STATEMENT
            ),
            "offline_demonstration_condition_removed": (
                "fixed blueprint baseline recorded in the offline demonstration"
                not in _lower(clause4)
            ),
        },
        "15": {
            "resolved": bool(reconciliation_ok),
            "b11_exact_deadline_and_refund": _has_exact(
                clause15, B11_FINAL_RECONCILIATION_STATEMENT
            ),
            "late_reconciliation_no_extension": _any(
                (
                    r"late[^.]{0,120}(?:does|shall|will)\s+not\s+extend[^.]{0,120}refund",
                    r"late[^.]{0,120}does\s+not\s+extend[^.]{0,120}period",
                ),
                clause15,
            ),
        },
    }
    checks["all_resolved"] = all(item["resolved"] for item in checks.values())
    return checks


def consistency_findings(
    document: dict[str, Any],
    commercial: dict[str, Any],
    *,
    blueprint_fixture: dict[str, Any] | None = None,
    manifest: dict[str, Any] | None = None,
    pdf_text: str | None = None,
) -> list[dict[str, str]]:
    """Return parameter-driven commercial consistency findings for a Scenario B SOW."""
    clauses = {
        str(clause.get("number")): str(clause.get("body") or "")
        for clause in document.get("clauses") or []
    }
    findings = _b2_b4_text_findings(clauses, commercial)
    if _new_owner_decision_record(commercial):
        findings.extend(_liability_text_findings(clauses, commercial))
        if (commercial.get("liability") or {}).get("intellectual_property_liability_statement"):
            findings.extend(_derived_liability_summary_findings(document, commercial))
        findings.extend(_termination_text_findings(clauses, commercial))
        findings.extend(_retention_text_findings(clauses))
        findings.extend(_severity_text_findings(clauses))
        findings.extend(_precedence_text_findings(clauses))
        findings.extend(_schedule_2_findings(document, commercial))
        findings.extend(_payment_schedule_findings(document, commercial))
    if owner_decisions_5_15(commercial):
        findings.extend(
            _dependency_circularity_findings(document, commercial, blueprint_fixture)
        )
        findings.extend(_payment_terms_consistency_findings(document, commercial))
        findings.extend(_financial_deadline_findings(document, commercial))
        findings.extend(_resolved_defect_recurrence_findings(document, commercial))
        findings.extend(
            _cross_surface_consistency_findings(
                document,
                commercial,
                blueprint_fixture=blueprint_fixture,
                manifest=manifest,
                pdf_text=pdf_text,
            )
        )
    unique: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for finding in findings:
        key = (str(finding.get("location")), str(finding.get("description")))
        if key in seen:
            continue
        seen.add(key)
        unique.append(finding)
    return unique


# --------------------------------------------------------------------------------------
# B8 final reconciliation calculator
# --------------------------------------------------------------------------------------


BERLIN_TIMEZONE = ZoneInfo("Europe/Berlin")


def _berlin_datetime(value: Any) -> datetime:
    """Parse a date/datetime as a Europe/Berlin calendar timestamp.

    A date-only value is interpreted as local midnight; an aware timestamp is converted to
    Europe/Berlin before its calendar date is used.  This keeps the cure-period arithmetic
    on the Berlin calendar across DST changes.
    """
    if isinstance(value, datetime):
        parsed = value
    else:
        text = str(value).strip()
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            parsed_date = date.fromisoformat(text)
            parsed = datetime.combine(parsed_date, time.min)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=BERLIN_TIMEZONE)
    return parsed.astimezone(BERLIN_TIMEZONE)


def cure_period_schedule(
    receipt_at: Any,
    *,
    receipt_documented: bool = True,
    send_at: Any = None,
) -> dict[str, Any]:
    """Return the deterministic Clause 15.1 (OD-3) 30-calendar-day cure schedule.

    The period starts on the calendar day following documented receipt, excludes the day
    of receipt, and expires at 00:00 Europe/Berlin on the day immediately following day 30.
    Calendar days, weekends and DST changes do not move the deadline.  ``send_at`` is
    accepted only to make explicit that the send day is not the trigger; it never starts
    the period.
    """
    if not receipt_documented or receipt_at in (None, ""):
        return {
            "started": False,
            "reason": "no documented receipt; the cure period has not started",
            "receipt_at": None,
            "send_at": str(send_at) if send_at not in (None, "") else None,
            "cure_start_date": None,
            "day_30_date": None,
            "expiry_at": None,
            "expiry_utc": None,
            "calendar_days": 30,
            "expiry_timezone": "Europe/Berlin",
            "weekend_or_holiday_adjustment": False,
            "dst_adjustment": "none; expiry is local 00:00 on the day after day 30",
        }
    receipt = _berlin_datetime(receipt_at)
    cure_start_date = receipt.date() + timedelta(days=1)
    day_30_date = cure_start_date + timedelta(days=29)
    expiry_date = day_30_date + timedelta(days=1)
    expiry_at = datetime.combine(expiry_date, time.min, tzinfo=BERLIN_TIMEZONE)
    return {
        "started": True,
        "reason": "cure period starts on the calendar day following documented receipt",
        "receipt_at": receipt.isoformat(),
        "send_at": str(send_at) if send_at not in (None, "") else None,
        "receipt_day_excluded": True,
        "cure_start_date": cure_start_date.isoformat(),
        "day_30_date": day_30_date.isoformat(),
        "expiry_at": expiry_at.isoformat(),
        "expiry_utc": expiry_at.astimezone(ZoneInfo("UTC")).isoformat(),
        "calendar_days": 30,
        "expiry_timezone": "Europe/Berlin",
        "weekend_or_holiday_adjustment": False,
        "dst_adjustment": "none; expiry is local 00:00 on the day after day 30",
        "automatic_termination_on_expiry": False,
        "separate_written_termination_notice_required": True,
    }


def cure_termination_eligibility(
    receipt_at: Any,
    *,
    receipt_documented: bool = True,
    send_at: Any = None,
    cured_at: Any = None,
    termination_notice_at: Any = None,
) -> dict[str, Any]:
    """Return whether a separate material-breach termination notice may follow the cure.

    The breach must remain uncured at expiry and the non-breaching party must issue a
    separate written notice.  Expiry alone never terminates the SOW.  A cure before expiry,
    or no documented receipt, prevents termination.
    """
    schedule = cure_period_schedule(
        receipt_at, receipt_documented=receipt_documented, send_at=send_at
    )
    if not schedule["started"]:
        return {
            **schedule,
            "termination_allowed": False,
            "breach_uncured_at_expiry": False,
            "timely_cure": False,
            "reason": schedule["reason"],
            "automatic_termination": False,
            "separate_written_notice_required": True,
        }
    expiry_at = _berlin_datetime(schedule["expiry_at"])
    cure_at = _berlin_datetime(cured_at) if cured_at not in (None, "") else None
    timely_cure = bool(cure_at is not None and cure_at < expiry_at)
    uncured = not timely_cure
    notice_at = (
        _berlin_datetime(termination_notice_at)
        if termination_notice_at not in (None, "")
        else None
    )
    if timely_cure:
        allowed = False
        reason = "the breach was cured before the cure period expired"
    elif notice_at is None:
        allowed = False
        reason = "separate written termination notice required; expiry alone does not terminate"
    elif notice_at < expiry_at:
        allowed = False
        reason = "termination notice was issued before the cure period expired"
    else:
        allowed = True
        reason = (
            "the breach remained uncured at expiry and a separate written termination "
            "notice was issued at or after expiry"
        )
    return {
        **schedule,
        "termination_allowed": allowed,
        "breach_uncured_at_expiry": uncured,
        "timely_cure": timely_cure,
        "reason": reason,
        "automatic_termination": False,
        "separate_written_notice_required": True,
        "cured_at": cure_at.isoformat() if cure_at is not None else None,
        "termination_notice_at": (
            notice_at.isoformat() if notice_at is not None else None
        ),
    }


def validate_final_acceptance_state(
    fully_accepted_milestones: Iterable[str],
    *,
    final_acceptance: bool,
    acceptance_pack_transfer_conditions_met: bool,
) -> None:
    """Fail closed when Final Acceptance / pack-transfer claims omit accepted M4.

    B19 makes M4 acceptance and complete Final Acceptance Pack delivery mandatory
    prerequisites for P6.  A caller that supplies ``final_acceptance=True`` or
    ``acceptance_pack_transfer_conditions_met=True`` while M4 is not in the fully accepted
    milestone set is internally contradictory.  The reconciliation helper is the primary
    mandatory validation layer: it rejects such input before computing any monetary result,
    so P6 can never be earned without accepted M4.  Callers remain responsible for the
    earlier workflow state that produces Final Acceptance in the first place; this gate is
    the last deterministic line of defence and does not itself create acceptance.
    """
    accepted = {str(item) for item in fully_accepted_milestones}
    if (final_acceptance or acceptance_pack_transfer_conditions_met) and "M4" not in accepted:
        raise ValueError(
            "contradictory Final Acceptance state: final_acceptance or "
            "acceptance_pack_transfer_conditions_met is true but M4 is not a fully "
            "accepted milestone; P6 cannot be earned without accepted M4"
        )


def p6_eligibility(
    commercial: dict[str, Any],
    *,
    fully_accepted_milestones: Iterable[str],
    final_acceptance: bool,
    acceptance_pack_transfer_conditions_met: bool,
) -> dict[str, Any]:
    """Return P6 eligibility after enforcing the B19 M4 prerequisite.

    This is the public eligibility/commercial gate: both the legacy reconciliation helper
    and any later billing/workspace caller can use it, and an inconsistent state raises
    ``ValueError`` instead of producing a P6 amount.  No model, network or database call is
    made.
    """
    accepted = [str(item) for item in fully_accepted_milestones]
    validate_final_acceptance_state(
        accepted,
        final_acceptance=final_acceptance,
        acceptance_pack_transfer_conditions_met=acceptance_pack_transfer_conditions_met,
    )
    amount = float(
        next(
            payment["amount_usd"]
            for payment in commercial["payments"]
            if payment.get("id") == "PAY-B-6"
        )
    )
    eligible = bool(final_acceptance and acceptance_pack_transfer_conditions_met)
    return {
        "eligible": eligible,
        "amount_usd": amount if eligible else 0.0,
        "requires_m4_accepted": True,
        "m4_accepted": "M4" in accepted,
        "final_acceptance": bool(final_acceptance),
        "acceptance_pack_transfer_conditions_met": bool(
            acceptance_pack_transfer_conditions_met
        ),
    }


def termination_reconciliation(
    commercial: dict[str, Any],
    *,
    kickoff_held: bool,
    blueprint_initial_version_recorded: bool,
    fully_accepted_milestones: Iterable[str] = (),
    inflight_milestone: str | None = None,
    accepted_story_points: int = 0,
    final_acceptance: bool = False,
    acceptance_pack_transfer_conditions_met: bool = False,
    third_party_costs_usd: float = 0.0,
    invoiced_usd: float = 0.0,
    credited_usd: float = 0.0,
    paid_usd: float = 0.0,
    refunded_usd: float = 0.0,
) -> dict[str, Any]:
    """Apply the agreed B8 earned/reconciliation arithmetic.

    All amounts are tracked separately as earned, invoiced, credited, paid and refunded.  The
    result is deterministic and makes no model or network call.  Contradictory Final
    Acceptance inputs are rejected before any monetary result is computed (B19 P6/M4).
    """
    termination = commercial["termination_reconciliation"]
    max_earned = float(termination["maximum_aggregate_earned_usd"])
    milestone_fees = {
        str(item["milestone"]): item for item in termination.get("milestone_fees") or []
    }
    accepted = [str(item) for item in fully_accepted_milestones]
    if len(set(accepted)) != len(accepted):
        raise ValueError("duplicate fully accepted milestone")
    if inflight_milestone and inflight_milestone in accepted:
        raise ValueError("a milestone cannot be both fully accepted and in flight")
    for milestone in accepted:
        if milestone not in milestone_fees:
            raise ValueError(f"unknown milestone {milestone!r}")
    if inflight_milestone and inflight_milestone not in milestone_fees:
        raise ValueError(f"unknown milestone {inflight_milestone!r}")
    validate_final_acceptance_state(
        accepted,
        final_acceptance=final_acceptance,
        acceptance_pack_transfer_conditions_met=acceptance_pack_transfer_conditions_met,
    )

    p1_conditions_met = bool(kickoff_held and blueprint_initial_version_recorded)
    p1_component = float(termination["p1"]["amount_usd"]) if p1_conditions_met else 0.0
    accepted_components: dict[str, float] = {
        milestone: float(milestone_fees[milestone]["amount_usd"]) for milestone in accepted
    }
    pro_rata_component = 0.0
    pro_rata_detail: dict[str, Any] = {}
    if inflight_milestone:
        fee = float(milestone_fees[inflight_milestone]["amount_usd"])
        total_points = int(milestone_fees[inflight_milestone]["story_points"])
        if accepted_story_points < 0:
            raise ValueError("accepted story points cannot be negative")
        if accepted_story_points > total_points:
            raise ValueError("accepted story points exceed the milestone total")
        pro_rata_component = round(fee * accepted_story_points / total_points, 2)
        pro_rata_detail = {
            "milestone": inflight_milestone,
            "milestone_fee_usd": fee,
            "accepted_story_points": accepted_story_points,
            "total_story_points": total_points,
            "pro_rata_usd": pro_rata_component,
        }
    p6_component = float(
        p6_eligibility(
            commercial,
            fully_accepted_milestones=accepted,
            final_acceptance=final_acceptance,
            acceptance_pack_transfer_conditions_met=acceptance_pack_transfer_conditions_met,
        )["amount_usd"]
    )
    third_party_component = round(float(third_party_costs_usd), 2)
    if third_party_component < 0:
        raise ValueError("third-party costs cannot be negative")
    uncapped_total = round(
        p1_component
        + sum(accepted_components.values())
        + pro_rata_component
        + p6_component
        + third_party_component,
        2,
    )
    earned_usd = round(min(uncapped_total, max_earned), 2)
    net_invoiced = round(float(invoiced_usd) - float(credited_usd), 2)
    net_paid = round(float(paid_usd) - float(refunded_usd), 2)
    balance = round(earned_usd - net_invoiced, 2)
    additional_invoice = round(max(0.0, balance), 2)
    credit_note = round(max(0.0, -balance), 2)
    refund_due = round(max(0.0, net_paid - earned_usd), 2)
    return {
        "earned": {
            "p1_usd": p1_component,
            "p1_conditions_met": p1_conditions_met,
            "fully_accepted_milestones": accepted_components,
            "pro_rata": pro_rata_detail,
            "p6_usd": p6_component,
            "third_party_costs_usd": third_party_component,
            "uncapped_total_usd": uncapped_total,
            "earned_usd": earned_usd,
            "maximum_aggregate_earned_usd": max_earned,
            "cap_applied": uncapped_total > max_earned,
        },
        "tracking": {
            "earned_usd": earned_usd,
            "invoiced_usd": round(float(invoiced_usd), 2),
            "credited_usd": round(float(credited_usd), 2),
            "paid_usd": round(float(paid_usd), 2),
            "refunded_usd": round(float(refunded_usd), 2),
        },
        "reconciliation": {
            "net_invoiced_usd": net_invoiced,
            "net_paid_usd": net_paid,
            "balance_usd": balance,
            "additional_invoice_usd": additional_invoice,
            "credit_note_usd": credit_note,
            "refund_due_usd": refund_due,
            "refund_deadline": (
                "thirty (30) calendar days following the earlier of delivery of the final "
                "reconciliation statement or expiry of the ten (10) Business-Day period"
                if owner_decisions_5_15(commercial)
                else "30 calendar days after final reconciliation"
            ),
            "no_carry_forward": True,
        },
    }


def validate_commercial_text_fields(commercial: dict[str, Any]) -> list[str]:
    """Check the narrative commercial fields with the same equivalence-aware rules.

    These fields are part of the agreed parameter record; they must not contradict the
    structured B2-B4 (and, when present, B7-B9) positions.
    """
    errors: list[str] = []
    service_credits = str(commercial.get("service_credits") or "")
    if not _any(NO_MONETARY_CREDITS_PATTERNS, service_credits):
        errors.append("service_credits must state that no monetary service credits apply")
    if not _any(NO_MONTHLY_RUN_FEE_PATTERNS, service_credits):
        errors.append("service_credits must state that no separate monthly run fee is defined")
    if _any(MONETARY_SERVICE_CREDIT_FORMULAS, service_credits):
        errors.append("service_credits must not contain a monetary service-credit formula")
    warranty_scope = str(commercial.get("warranty_scope") or "")
    if not _any(WARRANTY_START_FA_PATTERNS, warranty_scope) or not _any(
        WARRANTY_DURATION_PATTERNS, warranty_scope
    ):
        errors.append("warranty_scope must state the 90-calendar-day warranty from Final Acceptance")
    if not _any(INTERMEDIATE_NO_START_PATTERNS, warranty_scope) or "warranty" not in _lower(
        warranty_scope
    ):
        errors.append("warranty_scope must state that intermediate milestone acceptance does not start the warranty")
    payments = commercial.get("payments") or []
    if payments:
        final_trigger = str(payments[-1].get("trigger") or "")
        if "Final Acceptance" not in final_trigger:
            errors.append("final payment trigger must refer to Final Acceptance")
        if _any(
            (
                r"start\s+of\s+the\s+90[- ]day\s+warranty",
                r"warranty\s+start[^.]{0,60}(?:precondition|condition)",
            ),
            final_trigger,
        ):
            errors.append("final payment trigger must not use warranty start as a precondition")
    if _new_owner_decision_record(commercial) and payments:
        p1_trigger = str(payments[0].get("trigger") or "")
        if not _all(P1_CONDITION_PATTERNS, _lower(p1_trigger)):
            errors.append("P1 trigger must require kick-off and initial Blueprint recording")
    if owner_decisions_5_15(commercial):
        if payments and not _has_exact(payments[0].get("trigger"), B10_P1_TRIGGER_STATEMENT):
            errors.append("P1 trigger must contain the exact B10 P1 earning statement")
        if payments and not _any(
            (r"no\s+separate\s+offline\s+demonstration\s+is\s+required",),
            payments[0].get("trigger"),
        ):
            errors.append("P1 trigger must state that no separate offline demonstration is required")
        trigger_rule = str(commercial.get("payment_trigger_rule") or "")
        if not _has_exact(trigger_rule, "P1") or not _has_exact(trigger_rule, "P6"):
            errors.append("payment_trigger_rule must clarify P1 and P6")
        if "only M1, M2, M3, or M4" in trigger_rule or "only M1, M2, M3 or M4" in trigger_rule:
            errors.append(
                "payment_trigger_rule must not limit P1/P6 to M1-M4"
            )
        acceptance = str(commercial.get("acceptance_process") or "")
        if not _any((r"controlled\s+synthetic\s+simulation",), acceptance):
            errors.append("acceptance_process must include the B12 controlled synthetic simulation")
        if not _any(
            (
                r"does\s+not\s+start\s+(?:actual\s+)?hypercare\s+or\s+(?:the\s+)?warranty",
                r"must\s+not\s+start\s+(?:actual\s+)?hypercare\s+or\s+(?:the\s+)?warranty",
            ),
            acceptance,
        ):
            errors.append("acceptance_process must state that the simulation starts neither period")
        final_definition = str(commercial.get("final_acceptance_definition") or "")
        if "sole start point" not in final_definition.lower():
            errors.append(
                "final_acceptance_definition must state that Final Acceptance is the sole start point"
            )
    if owner_decisions_5_16(commercial):
        acceptance = _lower(commercial.get("acceptance_process"))
        for required in (
            "sowb-10",
            "sowb-11",
            "sowb-12",
            "five (5) business days",
            "ten (10) business days",
            "two (2) additional business days",
            "sowb-13 is accepted together with m4",
            "story points accepted by the customer in writing",
        ):
            if required not in acceptance:
                errors.append(
                    f"B13 acceptance_process must include the individual story procedure ({required})"
                )
        if str(commercial.get("pro_rata", {}).get("third_party_costs") or "").strip() != (
            B14_THIRD_PARTY_COST_STATEMENT
        ):
            errors.append("B14 pro_rata third-party cost statement must use the approved exact text")
        third_party = commercial.get("third_party_costs") or {}
        if str(third_party.get("statement") or "").strip() != B14_THIRD_PARTY_COST_STATEMENT:
            errors.append("B14 structured third-party cost statement must use the approved exact text")
        final_definition = str(commercial.get("final_acceptance_definition") or "")
        if B17_FINAL_ACCEPTANCE_REVIEW_STATEMENT not in final_definition:
            errors.append(
                "B17 final_acceptance_definition must contain the approved exact review wording"
            )
        if "later of" not in _lower(final_definition):
            errors.append("B17 final_acceptance_definition must state the later-of review start")
        simulation = (commercial.get("retention") or {}).get("simulation") or {}
        statement = _lower(simulation.get("statement"))
        for required in (
            "isolated time simulation",
            "retention-period expiry",
            "mandatory deletion",
            "temporary archiving",
            "deletion-event logging",
            "must not change actual retention periods",
            "delete working data",
            "create final acceptance",
        ):
            if required not in statement:
                errors.append(
                    f"B18 retention simulation statement must include {required!r}"
                )
    return errors
