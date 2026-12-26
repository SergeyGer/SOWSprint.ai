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
import re
from collections.abc import Iterable
from typing import Any

SCENARIO_B_RULES_VERSION = "5.14B-1"
COMMERCIAL_RECORD_VERSION = "5.14B-1"
PREVIOUS_COMMERCIAL_RECORD_VERSION = "5.13A-2"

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

FORBIDDEN_LIABILITY_FORMULAS = (
    "100% of the fees",
    "fees paid or payable in the twelve months",
    "twelve months preceding the claim",
    "preceding the claim",
)


def _lower(value: Any) -> str:
    return " ".join(str(value or "").lower().split())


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


def validate_commercial_record(commercial: dict[str, Any]) -> list[str]:
    """Validate the B7/B8/B9 structured record against the owner decisions.

    This is the parameter side of the text-to-parameter checks.  A failure here means the
    commercial fixture itself no longer records the owner decision; a failure in
    :func:`consistency_findings` means the SOW text no longer matches the fixture.
    """
    errors: list[str] = []
    if not _new_owner_decision_record(commercial):
        return errors
    if commercial.get("commercial_record_version") != COMMERCIAL_RECORD_VERSION:
        errors.append(
            f"commercial_record_version must be {COMMERCIAL_RECORD_VERSION!r}"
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
    if ip_statement.strip() != APPROVED_IP_LIABILITY_STATEMENT:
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
    if "final reconciliation" not in _lower(reconciliation.get("overpayment_refund_basis")):
        errors.append("B8 refund period must run after final reconciliation")
    if reconciliation.get("no_carry_forward") is not True:
        errors.append("B8 must forbid carry-forward to future projects")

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
    r"initial\s+version",
    r"recorded",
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
    "refund period": (r"30\s+calendar\s+days", r"final\s+reconciliation"),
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
            r"(?:USD\s*)?(?:480,?000|960,?000)|general liability cap|combined increased "
            r"aggregate cap",
            text,
            flags=re.IGNORECASE,
        ):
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


def consistency_findings(
    document: dict[str, Any], commercial: dict[str, Any]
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
    return findings


# --------------------------------------------------------------------------------------
# B8 final reconciliation calculator
# --------------------------------------------------------------------------------------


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
    result is deterministic and makes no model or network call.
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
    p6_component = (
        float(
            next(
                payment["amount_usd"]
                for payment in commercial["payments"]
                if payment.get("id") == "PAY-B-6"
            )
        )
        if final_acceptance and acceptance_pack_transfer_conditions_met
        else 0.0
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
            "refund_deadline": "30 calendar days after final reconciliation",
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
    return errors
