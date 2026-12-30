"""Phase 5.20A offline preparation of Scenario B Revision 9.

This module applies owner decisions OD-2 (payment triggers / termination reconciliation)
and OD-3 (Clause 15.1 cure period) to the saved Revision 8 lineage, transfers the B28
B10-B12 history correction, builds the versioned commercial/evidence inputs, and wire the
updated evidence into the actual Critic request.

Offline only: it makes no model, network, store, audit-trail, approval, publication or
external-write call.  The saved Revision 8 candidate and audits remain read-only.  All
new artifacts are prepared, not audited, not approved and not inserted into the live
store.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

from . import scenario_b_b28 as b28
from . import scenario_b_live as sbl
from . import scenario_b_rules as rules
from .scenario_b_fixtures import _schedule_2

ROOT = Path(__file__).resolve().parents[3]
DOCS = ROOT / "docs" / "fin-509"
FIXTURES = DOCS / "scenario-b"

PARENT_CANDIDATE_JSON = DOCS / "phase5.18-revision-8-candidate.json"
PARENT_DOCUMENT_SHA256 = (
    "58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d"
)
PARENT_SNAPSHOT_DIGEST = (
    "44cf6f11bc2ee5c4dd9132e02ae117f282eb7970d99b55a0983620fd4d268ff1"
)
PARENT_AUDIT_GROUP_ID = "audit-group-44cf6f11bc2ee5c4"
PARENT_PRIMARY_ENTRY_ID = "0022-audit-f2d51a2ab527fc2d"
PARENT_DIAGNOSTIC_ENTRY_IDS = (
    "0024-audit-f2d51a2ab527fc2d",
    "0026-audit-f2d51a2ab527fc2d",
)
PARENT_AUDIT_ID = "audit-f2d51a2ab527fc2d"
CORRECTED_INTERMEDIATE_SHA256 = (
    "c64efa0b59f360b724bc4b8acaf1d2b1e926a024cf38a02c099369dcd5f71023"
)
CORRECTED_INTERMEDIATE_FILE_SHA256 = (
    "6537192d4f1b48a8442e250562b642ee38f502cbe13348841bc156872befaf84"
)
CORRECTED_INTERMEDIATE_JSON = (
    DOCS / "phase5.19-correction-revision-8-candidate.json"
)

REVISION_NUMBER = 9
REVISION_INDEX = 8
REVISION_LABEL = "Revision 9"
DOCUMENT_REVISION_FIELD = 8
RECORD_REVISION = 9
PHASE = "5.20A"
FIXED_GENERATED_AT = "2026-12-29T16:00:00Z"
PDF_SOURCE_DATE_EPOCH = 1798656000
COMMERCIAL_RECORD_VERSION = "5.20A-1"
PREVIOUS_COMMERCIAL_RECORD_VERSION = "5.18A-1"
OWNER_DECISION_RECORD_VERSION = "5.20A-1"
BLUEPRINT_VERSION = "1.4.0"
BLUEPRINT_SHA256 = (
    "02de7ade8a5bc250c18bba5dc72cf9267f540e6fc8ac1ee3771765500f5b3478"
)
PARENT_AUDIT_GROUP = {
    "audit_group_id": PARENT_AUDIT_GROUP_ID,
    "primary_audit_entry_id": PARENT_PRIMARY_ENTRY_ID,
    "diagnostic_audit_entry_ids": list(PARENT_DIAGNOSTIC_ENTRY_IDS),
}

# --------------------------------------------------------------------------------------
# Owner-decision text (approved wording)
# --------------------------------------------------------------------------------------

OD2_ANSWER = (
    "For Scenario B, the six payment triggers in Clause 4.2 govern ordinary scheduled "
    "payments. On termination for convenience under Clause 15.2, Clauses 15.3–15.6 govern "
    "the final reconciliation and prevail solely for that purpose. The Supplier may invoice "
    "a positive reconciliation balance without the unfinished milestone having reached its "
    "scheduled acceptance trigger. Count only story points accepted in writing by the "
    "Customer for the unfinished milestone. Include eligible documented non-refundable "
    "third-party costs once, at actual cost. Retain the existing conditions for P1 and P6, "
    "the USD 480,000 limits on aggregate earned amounts and Net Invoiced, and the existing "
    "credit and refund rules. The reconciliation does not create a seventh scheduled "
    "payment, deem an unfinished milestone accepted or accelerate P6. A valid additional "
    "invoice is payable within 30 calendar days after receipt."
)

OD3_TEXT = (
    "The 30-calendar-day cure period starts on the calendar day following documented "
    "receipt by the breaching party of a written notice identifying the material breach "
    "and the required remedy. The day of receipt is excluded. The cure period expires at "
    "00:00 Europe/Berlin on the day immediately following day 30. Only if the breach "
    "remains uncured at expiry may the non-breaching party terminate by a separate written "
    "notice. Expiry does not automatically terminate the SOW. Clause 15.2 remains unchanged."
)

OD2_TERMINATION_EXCEPTION = (
    "On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the "
    "final reconciliation and prevail solely for that purpose. A positive final "
    "reconciliation balance may be invoiced regardless of whether an unfinished "
    "milestone's scheduled payment trigger has been reached; the reconciliation creates no "
    "seventh scheduled payment, does not deem an unfinished milestone accepted and does "
    "not accelerate P6."
)

OD2_PAYMENT_TERMS = (
    "Each ordinary scheduled payment is invoiced after its objective trigger is satisfied. "
    "On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the "
    "final reconciliation and prevail solely for that purpose; a valid final reconciliation "
    "additional invoice is payable within 30 calendar days after receipt. Payment of each "
    "ordinary scheduled payment remains due within 30 calendar days following receipt of a "
    "valid invoice. Amounts are fixed and exclusive of any synthetic tax placeholder."
)

OD2_PAYMENT_TRIGGER_RULE = (
    "Only the six triggers P1 to P6 govern ordinary scheduled payments. P1 is earned only "
    "under Clause 4.2(a) and is not a milestone payment. P2, P3, P4 and P5 reference only "
    "M1, M2, M3 and M4 respectively, with deemed acceptance under Clause 5 available for "
    "each. P6 is released only on Final Acceptance and complete acceptance-pack handover "
    "under Clause 5: P6 becomes eligible for invoicing immediately upon Final Acceptance, "
    "whether by an express Final Acceptance Certificate issued before the review deadline "
    "or by deemed acceptance upon expiry of the applicable review period. In all cases, M4 "
    "acceptance and complete Final Acceptance Pack delivery are mandatory prerequisites. "
    "Payment remains due within 30 calendar days following receipt of a valid invoice. On "
    "termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final "
    "reconciliation and prevail solely for that purpose. A positive final reconciliation "
    "balance may be invoiced regardless of whether an unfinished milestone's scheduled "
    "payment trigger has been reached; that procedure creates no seventh scheduled payment, "
    "does not deem an unfinished milestone accepted and does not accelerate P6, and retains "
    "the P1 and P6 conditions, the Credit Note, overpayment refund and USD 480,000 "
    "aggregate limits. A valid additional invoice is payable within 30 calendar days after "
    "receipt. M5 or any later milestone is not part of the approved Blueprint."
)

#: B19 exact P6 wording must remain verbatim on every surface where it was required.
B19_STATEMENT = rules.B19_P6_FINAL_ACCEPTANCE_STATEMENT

# --------------------------------------------------------------------------------------
# Revision 9 document text
# --------------------------------------------------------------------------------------

CLAUSE_4_BODY = (
    "4.1 Fixed fee. The total fixed fee is USD 480,000, payable in USD. No other fee "
    "applies. Documented non-refundable third-party costs at actual cost. They are "
    "reimbursable on a termination for convenience under Clause 15, are recovered once "
    "without double recovery and count toward the USD 480,000 maximum aggregate earned "
    "amount. On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern "
    "the final reconciliation and prevail solely for that purpose; they may invoice a "
    "positive final reconciliation balance regardless of whether an unfinished milestone's "
    "scheduled payment trigger has been reached, without creating a seventh scheduled "
    "payment, deeming an unfinished milestone accepted or accelerating P6.\n\n\n\n"
    "4.2 Payment schedule. The fixed fee is paid in six payments, totalling 100% (USD "
    "480,000):\n\n"
    "(a) P1 — 10% (USD 48,000). Trigger: P1 of USD 48,000 is earned upon completion of both "
    "the project kick-off and the recording of the initial agreed Blueprint version. No "
    "separate offline demonstration is required. P1 is a standalone mobilisation fee and "
    "becomes fully earned and non-refundable solely due to early termination once both "
    "conditions are met.\n\n"
    "(b) P2 — 15% (USD 72,000). Trigger: M1 acceptance certificate issued under clause 5, "
    "or M1 deemed acceptance under clause 5.\n\n"
    "(c) P3 — 20% (USD 96,000). Trigger: M2 acceptance certificate issued under clause 5, "
    "or M2 deemed acceptance under clause 5.\n\n"
    "(d) P4 — 20% (USD 96,000). Trigger: M3 acceptance certificate issued under clause 5, "
    "or M3 deemed acceptance under clause 5.\n\n"
    "(e) P5 — 20% (USD 96,000). Trigger: M4 acceptance certificate issued under clause 5, "
    "or M4 deemed acceptance under clause 5.\n\n"
    "(f) P6 — 15% (USD 72,000). Trigger: P6 becomes eligible for invoicing immediately upon "
    "Final Acceptance, whether by an express Final Acceptance Certificate issued before the "
    "review deadline or by deemed acceptance upon expiry of the applicable review period. "
    "In all cases, M4 acceptance and complete Final Acceptance Pack delivery are mandatory "
    "prerequisites. Payment remains due within 30 calendar days following receipt of a "
    "valid invoice.\n\n\n\n"
    "4.3 Invoicing and payment terms. Each ordinary scheduled payment is invoiced after its "
    "objective trigger is satisfied. On termination for convenience under Clause 15.2, "
    "Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that "
    "purpose; a valid final reconciliation additional invoice is payable within 30 calendar "
    "days after receipt. Payment of each ordinary scheduled payment remains due within 30 "
    "calendar days following receipt of a valid invoice. Amounts are fixed and exclusive "
    "of any synthetic tax placeholder.\n\n\n\n"
    "4.4 Permitted triggers. The six payment triggers P1 to P6 above govern ordinary "
    "scheduled payments. P1 is earned only under Clause 4.2(a) and is not a milestone "
    "payment. P2, P3, P4 and P5 reference only M1, M2, M3 and M4 respectively, with deemed "
    "acceptance under Clause 5 available for each. P6 is released only on Final Acceptance "
    "and complete acceptance-pack handover under Clause 5: P6 becomes eligible for "
    "invoicing immediately upon Final Acceptance, whether by an express Final Acceptance "
    "Certificate issued before the review deadline or by deemed acceptance upon expiry of "
    "the applicable review period. In all cases, M4 acceptance and complete Final "
    "Acceptance Pack delivery are mandatory prerequisites. Payment remains due within 30 "
    "calendar days following receipt of a valid invoice. On termination for convenience "
    "under Clause 15.2, Clauses 15.3 to 15.6 govern the final reconciliation and prevail "
    "solely for that purpose. A positive final reconciliation balance may be invoiced "
    "regardless of whether an unfinished milestone's scheduled payment trigger has been "
    "reached; that procedure creates no seventh scheduled payment, does not deem an "
    "unfinished milestone accepted and does not accelerate P6, and retains the P1 and P6 "
    "conditions, the Credit Note, overpayment refund and USD 480,000 aggregate limits. M5 "
    "or any later milestone is not part of the approved Blueprint.\n\n\n\n"
    "4.5 Final payment. P6 becomes eligible for invoicing immediately upon Final "
    "Acceptance, whether by an express Final Acceptance Certificate issued before the "
    "review deadline or by deemed acceptance upon expiry of the applicable review period. "
    "In all cases, M4 acceptance and complete Final Acceptance Pack delivery are mandatory "
    "prerequisites. Payment remains due within 30 calendar days following receipt of a "
    "valid invoice. Final Acceptance also starts the 30-calendar-day hypercare and the "
    "90-calendar-day warranty. It does not require any separate warranty-start event. "
    "Hypercare service-level results are not a condition of it.\n\n\n\n"
    "4.6 Synthetic status. No real invoice or real payment is issued under this synthetic "
    "fixture."
)

CLAUSE_15_BODY = (
    "15.1 Termination for material breach. Either Party may terminate this SOW for material "
    "breach only as follows. " + OD3_TEXT + " 15.2 Termination for convenience. The "
    "Customer may terminate for convenience on 30 days' written notice. 15.3 Earned amounts "
    "on termination for convenience. The total earned amount is the sum, without double "
    "counting, of: (a) P1 of USD 48,000 if, before the termination takes effect, the "
    "project kick-off has been held and the initial version of the agreed Blueprint has "
    "been recorded. P1 is a standalone mobilisation fee and, once both conditions are met, "
    "is fully earned and non-refundable solely due to early termination; no separate "
    "offline demonstration is required; (b) the value of milestones fully accepted before "
    "termination; (c) the pro-rata value of the unfinished milestone under Clause 15.4; "
    "(d) P6 only if Final Acceptance has occurred and the acceptance-pack transfer "
    "conditions were satisfied before termination; and (e) Documented non-refundable "
    "third-party costs at actual cost. Third-party costs are recovered once, without double "
    "recovery, and count toward the USD 480,000 maximum aggregate earned amount. The "
    "maximum aggregate earned amount is USD 480,000. The invoice cap applies to aggregate "
    "Net Invoiced after valid Credit Notes: Net Invoiced = Total Invoices − Valid Credit "
    "Notes; Maximum Net Invoiced = USD 480,000; Additional Invoice = max(0, Earned Amount "
    "− Net Invoiced). An additional invoice cannot cause the Net Invoiced cap to be "
    "breached. A Credit Note must be documented, linked to the corrected accruals and "
    "applied only once; credits and refunds are not double-counted. Clauses 15.3 to 15.6 "
    "apply on a termination for convenience, govern that final reconciliation and prevail "
    "solely for that purpose. They do not alter the six scheduled payment triggers for "
    "ordinary payments, create no seventh scheduled payment, do not deem an unfinished "
    "milestone accepted and do not accelerate P6. 15.4 Pro-rata calculation. The pro-rata "
    "share equals the in-flight milestone fee multiplied by its story points accepted by "
    "the Customer in writing, divided by that milestone's total story points: M1 is USD "
    "72,000 with 13 points; M2 is USD 96,000 with 18 points; M3 is USD 96,000 with 21 "
    "points; M4 is USD 96,000 with 21 points. Deemed acceptance for sequencing under Clause "
    "5.1A is not written acceptance and does not count. 15.5 Final reconciliation. The "
    "Supplier shall prepare and deliver the final reconciliation statement to the Customer "
    "within ten (10) Business Days following the effective date of termination for "
    "convenience. Any actual overpayment shall be refunded within thirty (30) calendar days "
    "following the earlier of the delivery of the final reconciliation statement or the "
    "expiry of that ten-Business-Day period. A late delivery of the final reconciliation "
    "statement does not extend this refund period. The final reconciliation statement "
    "tracks earned, invoiced, credited, paid and refunded amounts separately. If earned "
    "exceeds Net Invoiced, the Supplier issues an additional invoice for the difference "
    "(Additional Invoice = max(0, Earned Amount − Net Invoiced)). A positive final "
    "reconciliation balance may be invoiced regardless of whether the unfinished "
    "milestone's scheduled payment trigger has been reached. A valid additional invoice is "
    "payable within 30 calendar days after receipt. If they are equal, no invoice is "
    "issued. If Net Invoiced exceeds earned, the Supplier issues a Credit Note for the "
    "difference; the Credit Note reduces unpaid debt. No credit or overpayment is carried "
    "forward to any future project. The reconciliation deadline is 17:00 Europe/Berlin on "
    "the last Business Day. 15.6 Earned milestone values are not reopened, but the final "
    "reconciliation and Credit Note rule apply. Schedule 2 states the same structured "
    "commercial position."
)

REV9_CLAUSE_7_APPENDIX = (
    " Phase 5.20A owner decisions OD-2 and OD-3 are recorded in the Phase 5.20A "
    "owner-decision record and first applied in Revision 9. B28 is separately recorded as "
    "the source of the transferred B10 to B12 history correction: B10 to B12 were first "
    "applied in Revision 5 and that correction is applied in Revision 9; CF-01 and CF-02 "
    "remain first applied in Revision 8 and persist in every later revision. The Revision 9 "
    "changes to Clauses 4 and 15 are limited to Clauses 4.1, 4.3, 4.4 and 15.1 to 15.5 and "
    "the corresponding termination, payment_terms, payment_trigger_rule and Schedule 2 "
    "fields. Historical decisions and audit entries are not retroactively changed."
)

REV9_ASSUMPTIONS = (
    "Phase 5.20A owner decisions OD-2 and OD-3 are recorded in the Phase 5.20A "
    "owner-decision record and first applied in Revision 9. B28 is separately recorded as "
    "the source of the transferred B10 to B12 history correction; B10 to B12 were first "
    "applied in Revision 5 and that correction is applied in Revision 9. CF-01 and CF-02 "
    "remain first applied in Revision 8 and persist in every later revision.",
    "On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the "
    "final reconciliation and prevail solely for that purpose; the six payment triggers P1 "
    "to P6 govern ordinary scheduled payments. A positive final reconciliation balance may "
    "be invoiced regardless of whether an unfinished milestone's scheduled payment trigger "
    "has been reached, and the reconciliation creates no seventh scheduled payment, does "
    "not deem an unfinished milestone accepted and does not accelerate P6. A valid "
    "additional invoice is payable within 30 calendar days after receipt.",
    "For material breach, the 30-calendar-day cure period starts on the calendar day "
    "following documented receipt by the breaching party of a written notice identifying "
    "the material breach and the required remedy; the day of receipt is excluded; the cure "
    "period expires at 00:00 Europe/Berlin on the day immediately following day 30; only "
    "if the breach remains uncured at expiry may the non-breaching party terminate by a "
    "separate written notice; expiry does not automatically terminate the SOW. Clause 15.2 "
    "remains unchanged.",
)

REV9_COMPLIANCE_NOTE = (
    "Revision 9 owner decisions OD-2 and OD-3 are applied: the six payment triggers P1 to "
    "P6 govern ordinary scheduled payments; on termination for convenience under Clause "
    "15.2, Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that "
    "purpose; a positive final reconciliation balance may be invoiced regardless of whether "
    "an unfinished milestone's scheduled payment trigger has been reached; the pro-rata "
    "share counts only story points accepted in writing by the Customer. Documented "
    "non-refundable third-party costs at actual cost. These costs are included once. The "
    "reconciliation creates no seventh scheduled payment, does not deem an unfinished "
    "milestone accepted and does not accelerate P6; a valid additional invoice is payable "
    "within 30 calendar days after receipt. The 30-calendar-day cure period starts on the "
    "calendar day following documented receipt of a written breach notice identifying the "
    "material breach and required remedy, excludes the day of receipt and expires at 00:00 "
    "Europe/Berlin on the day immediately following day 30; only if the breach remains "
    "uncured may the non-breaching party terminate by a separate written notice, and "
    "expiry does not automatically terminate the SOW. B28 separately records the B10 to "
    "B12 Revision 5 history correction applied in Revision 9; CF-01 and CF-02 remain first "
    "applied in Revision 8."
)

REV9_EXEC_SUMMARY_PARAGRAPH = (
    "Revision 9 owner decisions: OD-2 confirms that the six payment triggers in Clause 4.2 "
    "govern ordinary scheduled payments and that, on termination for convenience under "
    "Clause 15.2, Clauses 15.3–15.6 govern the final reconciliation and prevail solely for "
    "that purpose; a positive final reconciliation balance may be invoiced regardless of "
    "whether an unfinished milestone's scheduled payment trigger was reached, the pro-rata "
    "share counts only story points accepted in writing by the Customer. Documented "
    "non-refundable third-party costs at actual cost. These costs are included once, and "
    "the reconciliation creates no seventh scheduled payment, does not deem an unfinished "
    "milestone accepted and does not accelerate P6. OD-3 defines the Clause 15.1 cure "
    "period: " + OD3_TEXT + " B28 separately records the B10 to B12 history correction: "
    "B10 to B12 were first applied in Revision 5 and this correction is applied in Revision "
    "9; CF-01 and CF-02 remain first applied in Revision 8."
)

REV9_EXEC_TERMINATION_BULLET = (
    "- Termination: material-breach termination requires the Clause 15.1 30-calendar-day "
    "cure procedure, and termination for convenience is on 30 days' written notice. On "
    "termination for convenience, Clauses 15.3 to 15.6 govern the final reconciliation and "
    "prevail solely for that purpose: a positive final reconciliation balance may be "
    "invoiced regardless of whether an unfinished milestone's scheduled payment trigger was "
    "reached, the pro-rata share counts only story points accepted in writing by the "
    "Customer. Documented non-refundable third-party costs at actual cost. These costs are "
    "included once, and the reconciliation creates no seventh scheduled payment, does not "
    "deem an unfinished milestone accepted and does not accelerate P6. P1 is earned only "
    "after kick-off and initial Blueprint recording (no separate offline demonstration); "
    "the Supplier delivers the final reconciliation within ten (10) Business Days following "
    "the effective date of termination for convenience, and any overpayment is refunded "
    "within thirty (30) calendar days following the earlier of delivery of the "
    "reconciliation statement or expiry of that ten-Business-Day period; Documented "
    "non-refundable third-party costs at actual cost. These costs are recovered once, "
    "without double recovery, and count within the USD 480,000 maximum aggregate earned "
    "amount. A valid "
    "additional invoice is payable within 30 calendar days after receipt."
)

REV9_TERMINATION_INTRO = (
    "Termination for material breach is available only in accordance with Clause 15.1. "
    + OD3_TEXT
    + " The Customer may terminate for convenience on 30 days' written notice. The six "
    "payment triggers P1 to P6 govern ordinary scheduled payments. "
    + OD2_TERMINATION_EXCEPTION
    + " The pro-rata share counts only story points accepted in writing by the Customer. "
    "Documented non-refundable third-party costs at actual cost. These costs are included "
    "once and count within the USD 480,000 maximum aggregate earned amount. "
)

REV9_TERMINATION_ADDITION = (
    " A positive final reconciliation balance may be invoiced regardless of whether an "
    "unfinished milestone's scheduled payment trigger has been reached; the final "
    "reconciliation does not create a seventh scheduled payment, does not deem an "
    "unfinished milestone accepted and does not accelerate P6. A valid additional invoice "
    "is payable within 30 calendar days after receipt."
)

REV9_TRACEABILITY_APPLICATIONS = [
    {
        "decision_id": "B28",
        "kind": "history_correction",
        "source": "B28 / Phase 5.19 correction addendum",
        "applied_in": "Revision 9",
        "recorded_revision": "Revision 9",
        "corrected_b10_b12_first_applied": "Revision 5",
        "note": (
            "Transferred from the corrected Revision 8 intermediate artifact "
            f"({CORRECTED_INTERMEDIATE_SHA256}); the historical rejected Revision 8 and "
            "its audits are not modified."
        ),
    },
    {
        "decision_id": "OD-2",
        "kind": "owner_decision",
        "source": "Phase 5.20A owner decisions",
        "applied_in": "Revision 9",
        "note": (
            "Six payment triggers govern ordinary scheduled payments; Clauses 15.3–15.6 "
            "govern the termination-for-convenience final reconciliation and prevail solely "
            "for that purpose."
        ),
    },
    {
        "decision_id": "OD-3",
        "kind": "owner_decision",
        "source": "Phase 5.20A owner decisions",
        "applied_in": "Revision 9",
        "finding_id": "REV8-FINDING-02",
        "audit_entry_id": "0024-audit-f2d51a2ab527fc2d",
        "note": "Clause 15.1 cure period start, expiry and separate termination notice.",
    },
]

STALE_COMMERCIAL_FORMULATIONS = (
    "No other trigger releases payment",
    "Only the six triggers above release payment",
    "Only the six defined triggers release payment",
    "previously stated non-conformities",
    "by written notice after a 30-day cure period",
    "30-day cure period",
    "30-day cure",
    "B10 to B12 were first applied in Revision 4",
)

#: Defect signatures that are intentionally present on the saved Revision 8 parent.
PARENT_DEFECTS = {
    "OD2_absolute_trigger_formulations": (
        "Only the six triggers above release payment",
        "No other trigger releases payment",
    ),
    "OD3_old_cure_wording": ("by written notice after a 30-day cure period",),
    "B28_stale_history": ("B10 to B12 were first applied in Revision 4",),
}


def _all_strings(value: Any, path: str = "") -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    if isinstance(value, dict):
        for key in sorted(value):
            found.extend(_all_strings(value[key], f"{path}/{key}"))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found.extend(_all_strings(item, f"{path}[{index}]"))
    elif isinstance(value, str):
        found.append((path, value))
    return found


def _clause(document: dict[str, Any], number: str) -> dict[str, Any]:
    for clause in document.get("clauses") or []:
        if str(clause.get("number")) == str(number):
            return clause
    raise ValueError(f"clause {number} missing")


def _schedule(document: dict[str, Any], number: str) -> dict[str, Any]:
    for schedule in document.get("schedules") or []:
        if str(schedule.get("schedule")) == str(number):
            return schedule
    raise ValueError(f"schedule {number} missing")


def _replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise ValueError(f"{label}: expected 1 occurrence, found {count}")
    return text.replace(old, new, 1)


def _append_sentence(text: str, addition: str) -> str:
    stripped = str(text or "").rstrip()
    return (stripped + " " + addition).strip() if stripped else addition.strip()


def _update_traceability(traceability: dict[str, Any]) -> dict[str, Any]:
    updated = copy.deepcopy(traceability)
    updated["current_revision_index"] = REVISION_INDEX
    updated["current_revision_number"] = REVISION_NUMBER
    updated["current_revision_label"] = REVISION_LABEL
    history = []
    for entry in updated.get("decision_application_history") or []:
        item = copy.deepcopy(entry)
        item["persists_through"] = "Revision 9 and every later revision"
        if str(item.get("decision_group")) == "B10 to B12":
            # B28 transfer: the approved first-application revision is 5, not 4.
            item["first_applied_revision"] = "Revision 5"
        history.append(item)
    updated["decision_application_history"] = history
    updated["revision_9_applications_note"] = (
        "B28 separately records the B10 to B12 Revision 5 history correction applied in "
        "Revision 9 (source: Phase 5.19 correction addendum; corrected intermediate "
        f"{CORRECTED_INTERMEDIATE_SHA256}); OD-2 and OD-3 were first applied in Revision 9. "
        "CF-01 and CF-02 remain first applied in Revision 8."
    )
    updated["revision_9_b28_transfer"] = {
        "finding_id": "B28",
        "source": "Phase 5.19 correction addendum",
        "applied_in": "Revision 9",
        "b10_b12_first_applied_revision": "Revision 5",
        "corrected_intermediate_document_sha256": CORRECTED_INTERMEDIATE_SHA256,
    }
    updated["revision_9_owner_decisions"] = {
        "OD-2": "first applied in Revision 9",
        "OD-3": "first applied in Revision 9",
    }
    updated["no_retroactive_change_to_history"] = True
    return updated


def build_commercial_terms_v520a(active_commercial: dict[str, Any]) -> dict[str, Any]:
    """Return the new 5.20A-1 commercial requirements version (active 5.18A preserved)."""
    commercial = copy.deepcopy(active_commercial)
    commercial["commercial_record_version"] = COMMERCIAL_RECORD_VERSION
    commercial["previous_commercial_record_version"] = PREVIOUS_COMMERCIAL_RECORD_VERSION
    commercial["previous_commercial_record_file"] = "archive/commercial-terms-v5.18A-1.json"
    commercial["label"] = (
        "SYNTHETIC TEST FIXTURE — COMMERCIAL TERMS 5.20A-1 — REVISION 9 — NOT A REAL "
        "AGREEMENT OR REAL PAYMENT"
    )
    commercial["payment_terms"] = OD2_PAYMENT_TERMS
    commercial["payment_trigger_rule"] = OD2_PAYMENT_TRIGGER_RULE

    history = dict(commercial.get("owner_decision_history") or {})
    history["phase_5.20a"] = "docs/fin-509/phase5.20a-owner-decisions.json"
    commercial["owner_decision_history"] = history
    commercial["revision_9_owner_decisions"] = {
        "record_version": OWNER_DECISION_RECORD_VERSION,
        "record_file": "docs/fin-509/phase5.20a-owner-decisions.json",
        "decision_ids": ["OD-1", "OD-2", "OD-3", "OD-4"],
        "applied_decisions": ["OD-2", "OD-3"],
        "b28_transfer": {
            "finding_id": "B28",
            "source": "Phase 5.19 correction addendum / corrected Revision 8 candidate",
            "source_document_sha256": CORRECTED_INTERMEDIATE_SHA256,
            "applied_in": "Revision 9",
            "b10_b12_first_applied_revision": "Revision 5",
            "historical_rejected_revision_8_unchanged": True,
        },
        "synthetic": True,
        "is_real_approval": False,
        "is_real_legal_opinion": False,
    }

    pro_rata = dict(commercial.get("pro_rata") or {})
    pro_rata["partial_milestone_basis"] = (
        str(pro_rata.get("partial_milestone_basis") or "").rstrip()
        + " On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern "
        "the final reconciliation and prevail solely for that purpose; a positive final "
        "reconciliation balance may be invoiced regardless of whether an unfinished "
        "milestone's scheduled payment trigger has been reached, without creating a seventh "
        "scheduled payment, deeming an unfinished milestone accepted or accelerating P6. A "
        "valid additional invoice is payable within 30 calendar days after receipt."
    )
    pro_rata["termination_reconciliation_exception"] = OD2_TERMINATION_EXCEPTION
    pro_rata["positive_balance_invoice_regardless_of_trigger"] = True
    pro_rata["counts_written_accepted_story_points_only"] = True
    pro_rata["final_reconciliation_is_sole_termination_convenience_settlement"] = True
    pro_rata["final_reconciliation_prevails_solely_for_that_purpose"] = True
    commercial["pro_rata"] = pro_rata

    termination = copy.deepcopy(commercial.get("termination_reconciliation") or {})
    termination["governs_ordinary_scheduled_payments_only"] = True
    termination["termination_for_convenience_exception"] = OD2_TERMINATION_EXCEPTION
    termination["final_reconciliation_prevails_solely_for_termination_for_convenience"] = True
    termination["positive_balance_may_be_invoiced_regardless_of_milestone_trigger"] = True
    termination["pro_rata_counts_written_accepted_story_points_only"] = True
    termination["third_party_costs_included_once_at_actual_cost"] = True
    termination["final_reconciliation_creates_no_seventh_payment"] = True
    termination["final_reconciliation_deems_no_milestone_accepted"] = True
    termination["final_reconciliation_does_not_accelerate_p6"] = True
    termination["additional_invoice_payment_days_after_receipt"] = 30
    termination["p6_requires_m4_accepted"] = True
    termination["termination_for_convenience_no_seventh_payment"] = True
    cure_period = {
        "clause": "15.1",
        "calendar_days": 30,
        "start_basis": (
            "calendar day following documented receipt of a written notice identifying the "
            "material breach and the required remedy"
        ),
        "receipt_day_excluded": True,
        "expiry_time": "00:00 Europe/Berlin on the day immediately following day 30",
        "separate_written_termination_notice_required": True,
        "automatic_termination_on_expiry": False,
        "clause_15_2_unchanged": True,
        "exact_text": OD3_TEXT,
    }
    termination["cure_period"] = cure_period
    reconciliation = dict(termination.get("reconciliation") or {})
    reconciliation.update(
        {
            "governs_ordinary_scheduled_payments_only": True,
            "termination_for_convenience_exception": OD2_TERMINATION_EXCEPTION,
            "final_reconciliation_prevails_solely_for_termination_for_convenience": True,
            "positive_balance_may_be_invoiced_regardless_of_milestone_trigger": True,
            "pro_rata_counts_written_accepted_story_points_only": True,
            "third_party_costs_included_once_at_actual_cost": True,
            "final_reconciliation_creates_no_seventh_payment": True,
            "final_reconciliation_deems_no_milestone_accepted": True,
            "final_reconciliation_does_not_accelerate_p6": True,
            "additional_invoice_payment_days_after_receipt": 30,
            "p6_requires_m4_accepted": True,
            "cure_period": copy.deepcopy(cure_period),
        }
    )
    termination["reconciliation"] = reconciliation
    commercial["termination_reconciliation"] = termination

    variation_record = dict(commercial.get("variation_record") or {})
    variation_ids = list(variation_record.get("decision_ids") or [])
    for decision in ("OD-2", "OD-3"):
        if decision not in variation_ids:
            variation_ids.append(decision)
    variation_record["decision_ids"] = variation_ids
    variation_record["additional_decision_record"] = (
        "docs/fin-509/phase5.20a-owner-decisions.json"
    )
    variation_record["note"] = (
        "Synthetic Clause 7 variation record for the offline demonstration; B10-B12 are "
        "recorded in the Phase 5.15A owner-decision record, B13-B18 in the Phase 5.16A "
        "record, B19-B25 in the Phase 5.17A record, CF-01/CF-02 in the Phase 5.18 record, "
        "and OD-2/OD-3 in the Phase 5.20A record. No real signature, approval or legal "
        "opinion is represented."
    )
    commercial["variation_record"] = variation_record

    third_party = dict(commercial.get("third_party_costs") or {})
    third_party["included_once_at_actual_cost"] = True
    third_party["part_of_final_reconciliation_on_termination_for_convenience"] = True
    third_party["not_a_seventh_scheduled_payment"] = True
    commercial["third_party_costs"] = third_party

    commercial["revision_traceability"] = _update_traceability(
        commercial.get("revision_traceability") or {}
    )
    return commercial


def build_semantic_matrix_v520a(active_matrix: dict[str, Any]) -> dict[str, Any]:
    """Return a versioned semantic matrix supporting the Revision 9 wording."""
    matrix = copy.deepcopy(active_matrix)
    matrix["semantic_verification_version"] = "scenario-b-semantic-support-5.20A-1"
    claims = {str(item.get("claim_id")): item for item in matrix.get("claims") or []}
    if "SB-C04-7" not in claims:
        matrix["claims"].append(
            {
                "claim": (
                    "The six payment triggers P1 to P6 govern ordinary scheduled payments; "
                    "on termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 "
                    "govern the final reconciliation and prevail solely for that purpose, "
                    "including a positive final reconciliation balance invoice regardless "
                    "of whether an unfinished milestone's scheduled payment trigger was "
                    "reached, without creating a seventh scheduled payment, deeming an "
                    "unfinished milestone accepted or accelerating P6."
                ),
                "claim_id": "SB-C04-7",
                "clause_number": "4",
                "material": True,
                "supporting_chunk_ids": ["SYN-PAYMENTS-01-C2", "SYN-TERMINATION-01-C2"],
                "supporting_requirement": "OD-2 synthetic owner decision",
            }
        )
        matrix["clauses"][3]["claims"].append(matrix["claims"][-1])
    if "SB-C15-6" not in claims:
        matrix["claims"].append(
            {
                "claim": (
                    "On termination for convenience under Clause 15.2, Clauses 15.3 to "
                    "15.6 govern the final reconciliation and prevail solely for that "
                    "purpose; a positive final reconciliation balance may be invoiced "
                    "regardless of whether the unfinished milestone's scheduled payment "
                    "trigger was reached; the procedure creates no seventh scheduled "
                    "payment, does not deem an unfinished milestone accepted and does not "
                    "accelerate P6; a valid additional invoice is payable within 30 "
                    "calendar days after receipt."
                ),
                "claim_id": "SB-C15-6",
                "clause_number": "15",
                "material": True,
                "supporting_chunk_ids": ["SYN-TERMINATION-01-C2", "SYN-PAYMENTS-01-C2"],
                "supporting_requirement": "OD-2 synthetic owner decision",
            }
        )
        matrix["clauses"][14]["claims"].append(matrix["claims"][-1])
    for claim in matrix.get("claims") or []:
        if claim.get("claim_id") == "SB-C15-1":
            claim["claim"] = (
                "Termination for material breach requires the Clause 15.1 30-calendar-day "
                "cure procedure: the period starts on the calendar day following documented "
                "receipt by the breaching party of a written notice identifying the "
                "material breach and required remedy, excludes the day of receipt, expires "
                "at 00:00 Europe/Berlin on the day immediately following day 30, and only "
                "if the breach remains uncured may the non-breaching party terminate by a "
                "separate written notice; expiry does not automatically terminate the SOW. "
                "Termination for convenience requires 30 days' written notice."
            )
            claim["supporting_requirement"] = "OD-3 synthetic owner decision"
        if claim.get("claim_id") == "SB-C07-2":
            claim["claim"] = (
                "Synthetic owner decisions B7 to B9, Phase 5.15A decisions B10 to B12, "
                "Phase 5.16A decisions B13 to B18, Phase 5.18 decisions CF-01/CF-02 and "
                "Phase 5.20A decisions OD-2/OD-3 are recorded in synthetic owner-decision "
                "and Clause 7 variation records and are not real signatures, approvals or "
                "legal opinions."
            )
        if claim.get("claim_id") == "SB-C07-3":
            claim["claim"] = (
                "B7 to B9 were first applied in Revision 3 and persist; B10 to B12 were "
                "first applied in Revision 5 and persist; B13 to B18 were first applied in "
                "Revision 6 and persist; B19 to B25 were first applied in Revision 7 and "
                "persist; CF-01 and CF-02 were first applied in Revision 8 and persist; "
                "B28 separately records the B10 to B12 Revision 5 correction applied in "
                "Revision 9; OD-2 and OD-3 were first applied in Revision 9; historical "
                "decisions and audit entries are not retroactively changed."
            )
            claim["supporting_requirement"] = (
                "B22, B28, CF-01, CF-02, OD-2 and OD-3 synthetic owner decisions"
            )
    # Mirror the updated claims inside the per-clause entries.
    clause_claims: dict[str, list[dict[str, Any]]] = {}
    for claim in matrix.get("claims") or []:
        clause_claims.setdefault(str(claim.get("clause_number")), []).append(claim)
    for entry in matrix.get("clauses") or []:
        claims_for_clause = clause_claims.get(str(entry.get("number")))
        if claims_for_clause is not None:
            entry["claims"] = copy.deepcopy(claims_for_clause)
    return matrix


def build_evidence_v520a(corrected_evidence: str) -> str:
    """Transfer the B28-corrected evidence and extend it with OD-2/OD-3 decisions."""
    text = corrected_evidence
    old_release = (
        "Only the six defined triggers release payment: P1 is not a milestone payment, P2 to "
        "P5 reference M1 to M4, and P6 is released on Final Acceptance."
    )
    new_release = (
        "The six payment triggers P1 to P6 govern ordinary scheduled payments. On "
        "termination for convenience under Clause 15.2, the final reconciliation procedure "
        "in Clauses 15.3 to 15.6 applies and prevails solely for that purpose; a positive "
        "final reconciliation balance may be invoiced regardless of whether an unfinished "
        "milestone's scheduled payment trigger has been reached, without creating a seventh "
        "scheduled payment, deeming an unfinished milestone accepted or accelerating P6. P1 "
        "is not a milestone payment, P2 to P5 reference M1 to M4, and P6 is released on "
        "Final Acceptance."
    )
    text = _replace_once(text, old_release, new_release, "evidence payment chunk")
    old_cure = (
        "Either party may terminate for material breach after a 30-day cure period. The "
        "Customer may terminate for convenience on 30 days' written notice."
    )
    new_cure = (
        "Either party may terminate for material breach only in accordance with Clause "
        "15.1. " + OD3_TEXT + " The Customer may terminate for convenience on 30 days' "
        "written notice."
    )
    text = _replace_once(text, old_cure, new_cure, "evidence termination chunk")
    old_termination_tail = (
        "The final reconciliation deadline is 17:00 Europe/Berlin on the last Business Day. "
        "A Credit Note must be documented, linked to the corrected accruals and applied "
        "only once; credits and refunds are not double-counted."
    )
    new_termination_tail = (
        old_termination_tail
        + " Clauses 15.3 to 15.6 apply on termination for convenience, govern the final "
        "reconciliation and prevail solely for that purpose. A positive final "
        "reconciliation balance may be invoiced regardless of whether the unfinished "
        "milestone's scheduled payment trigger has been reached; the reconciliation creates "
        "no seventh scheduled payment, does not deem an unfinished milestone accepted and "
        "does not accelerate P6. A valid additional invoice is payable within 30 calendar "
        "days after receipt."
    )
    text = _replace_once(
        text, old_termination_tail, new_termination_tail, "evidence termination reconciliation"
    )
    variation_tail = (
        "CF-01 and CF-02 were first applied in Revision 8 and persist in every later "
        "revision. The records are fabricated, are not real variations, and contain no real "
        "signature, no real approval and no real legal opinion."
    )
    new_variation_tail = (
        "CF-01 and CF-02 were first applied in Revision 8 and persist in every later "
        "revision. Phase 5.20A owner decisions OD-2 and OD-3 are recorded in the Phase "
        "5.20A owner-decision record and first applied in Revision 9. B28 separately "
        "records the B10 to B12 history correction applied in Revision 9: B10 to B12 were "
        "first applied in Revision 5 and that correction applies from Revision 9. The "
        "records are fabricated, are not real variations, and contain no real signature, no "
        "real approval and no real legal opinion."
    )
    text = _replace_once(text, variation_tail, new_variation_tail, "evidence variation history")
    return text


def apply_revision_9_document(
    corrected_revision_8_document: dict[str, Any],
    commercial: dict[str, Any],
) -> dict[str, Any]:
    """Apply OD-2/OD-3, B28 history transfer and Revision 9 metadata to the ordered doc."""
    document = copy.deepcopy(corrected_revision_8_document)
    # Replace the two clauses whose protected wording changes.
    _clause(document, "4")["body"] = CLAUSE_4_BODY
    _clause(document, "15")["body"] = CLAUSE_15_BODY

    # Clause 7 and change_control must remain byte-identical (B28 check requirement).
    change_control = _append_sentence(
        str(document.get("change_control") or ""), REV9_CLAUSE_7_APPENDIX
    )
    document["change_control"] = change_control
    _clause(document, "7")["body"] = change_control

    assumptions = list(document.get("assumptions_and_dependencies") or [])
    assumptions.extend(REV9_ASSUMPTIONS)
    document["assumptions_and_dependencies"] = assumptions

    notes = list(document.get("compliance_notes") or [])
    notes.append(REV9_COMPLIANCE_NOTE)
    document["compliance_notes"] = notes

    summary = str(document.get("executive_summary") or "")
    old_bullet_prefix = "- Termination: pro-rata termination for convenience, with P1 earned"
    start = summary.find(old_bullet_prefix)
    if start < 0:
        raise ValueError("executive summary termination bullet not found")
    # The bullet ends at the newline before "- Law and venue:".
    end = summary.find("\n- Law and venue:", start)
    if end < 0:
        raise ValueError("executive summary termination bullet end not found")
    summary = summary[:start] + REV9_EXEC_TERMINATION_BULLET + summary[end:]
    summary = summary.rstrip() + "\n\n" + REV9_EXEC_SUMMARY_PARAGRAPH
    document["executive_summary"] = summary

    termination = str(document.get("termination") or "")
    old_intro = (
        "Terminate for material breach after a 30-day cure, or for convenience on 30 days' "
        "notice. "
    )
    if not termination.startswith(old_intro):
        raise ValueError("termination field does not start with the historical intro")
    termination = REV9_TERMINATION_INTRO + termination[len(old_intro) :]
    termination = _append_sentence(termination, REV9_TERMINATION_ADDITION)
    document["termination"] = termination

    schedule_2 = _schedule(document, "2")
    generated_schedule_2 = copy.deepcopy(_schedule_2(commercial))
    schedule_2.clear()
    schedule_2.update(generated_schedule_2)

    # Common Revision 9 metadata.
    document["revision"] = DOCUMENT_REVISION_FIELD
    document["revision_index"] = REVISION_INDEX
    document["revision_number"] = REVISION_NUMBER
    document["revision_label"] = REVISION_LABEL
    document["generated_at"] = FIXED_GENERATED_AT
    document["blueprint_version"] = BLUEPRINT_VERSION
    document["blueprint_sha256"] = BLUEPRINT_SHA256
    return document


# --------------------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------------------


def stale_formulation_findings(text: str) -> list[dict[str, Any]]:
    findings = []
    for phrase in STALE_COMMERCIAL_FORMULATIONS:
        count = text.count(phrase)
        if count:
            findings.append({"phrase": phrase, "occurrences": count})
    return findings


def stale_document_findings(document: dict[str, Any]) -> list[dict[str, Any]]:
    findings = []
    for path, value in _all_strings(document):
        for phrase in STALE_COMMERCIAL_FORMULATIONS:
            if phrase in value:
                findings.append({"path": path, "phrase": phrase, "value": value[:260]})
    return findings


def check_revision_9_document(
    document: dict[str, Any],
    *,
    artifact: dict[str, Any] | None = None,
    pdf_text: str | None = None,
    word_text: str | None = None,
    evidence_text: str | None = None,
    commercial: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Deterministic checks for Revision 9 OD-2/OD-3/B28 application."""
    errors: list[str] = []
    clause4 = str(_clause(document, "4").get("body") or "")
    clause15 = str(_clause(document, "15").get("body") or "")
    clause7 = str(_clause(document, "7").get("body") or "")
    termination = str(document.get("termination") or "")
    schedule2 = _schedule(document, "2")
    checks: dict[str, bool] = {}

    checks["od3_exact_in_clause_15_1"] = OD3_TEXT in clause15
    checks["od3_old_wording_absent"] = "30-day cure period" not in clause15
    checks["od3_in_termination_field"] = (
        "The 30-calendar-day cure period starts on the calendar day following documented "
        "receipt" in termination
        and "expires at 00:00 Europe/Berlin on the day immediately following day 30" in termination
    )

    checks["od2_clause4_ordinary_scope"] = (
        "The six payment triggers P1 to P6 above govern ordinary scheduled payments." in clause4
    )
    checks["od2_clause4_exception"] = (
        "Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that "
        "purpose" in clause4
        and "no seventh scheduled payment" in clause4
        and "does not accelerate P6" in clause4
    )
    checks["od2_clause15_exception"] = (
        "Clauses 15.3 to 15.6 apply on a termination for convenience" in clause15
        and ("do not accelerate P6" in clause15 or "does not accelerate P6" in clause15)
        and "A valid additional invoice is payable within 30 calendar days after receipt."
        in clause15
    )
    checks["od2_payment_terms_synced"] = (
        str(schedule2.get("payment_terms") or "") == OD2_PAYMENT_TERMS
    )
    checks["od2_payment_trigger_rule_synced"] = (
        str(schedule2.get("payment_trigger_rule") or "") == OD2_PAYMENT_TRIGGER_RULE
    )
    checks["od2_absolute_formulations_removed"] = not any(
        phrase in clause4 or phrase in clause15 or phrase in str(schedule2)
        for phrase in (
            "Only the six triggers above release payment",
            "No other trigger releases payment",
            "Only the six defined triggers release payment",
        )
    )
    checks["b19_p6_statement_preserved"] = B19_STATEMENT in clause4
    checks["p6_exact_in_trigger_rule"] = B19_STATEMENT in str(
        schedule2.get("payment_trigger_rule") or ""
    )
    checks["b28_corrected_history_in_clause_7"] = (
        "B10 to B12 were first applied in Revision 5" in clause7
        and "B10 to B12 were first applied in Revision 4" not in clause7
        and "B28 is separately recorded" in clause7
        and "CF-01 and CF-02 remain first applied in Revision 8" in clause7
    )
    checks["revision_numbering"] = (
        document.get("revision_number") == REVISION_NUMBER
        and document.get("revision_index") == REVISION_INDEX
        and document.get("revision_label") == REVISION_LABEL
        and document.get("revision") == DOCUMENT_REVISION_FIELD
        and (schedule2.get("revision_traceability") or {}).get("current_revision_number")
        == REVISION_NUMBER
        and (schedule2.get("revision_traceability") or {}).get("current_revision_index")
        == REVISION_INDEX
        and (schedule2.get("revision_traceability") or {}).get("current_revision_label")
        == REVISION_LABEL
    )
    traceability = schedule2.get("revision_traceability") or {}
    checks["b28_traceability_transfer"] = (
        "B28 separately records the B10 to B12 Revision 5 history correction" in str(
            traceability.get("revision_9_applications_note") or ""
        )
        and (traceability.get("revision_9_b28_transfer") or {}).get("applied_in")
        == "Revision 9"
        and (traceability.get("revision_9_owner_decisions") or {}).get("OD-2")
        == "first applied in Revision 9"
    )
    stale_doc = stale_document_findings(document)
    checks["no_stale_document_formulations"] = not stale_doc
    if evidence_text is not None:
        checks["evidence_commercial_updated"] = (
            "The six payment triggers P1 to P6 govern ordinary scheduled payments." in evidence_text
            and "Clauses 15.3 to 15.6 apply on termination for convenience" in evidence_text
            and OD3_TEXT in evidence_text
            and "B10 to B12 were first applied in Revision 5" in evidence_text
        )
        checks["evidence_no_stale_formulations"] = not stale_formulation_findings(evidence_text)
    if pdf_text is not None:
        checks["pdf_no_stale_formulations"] = not stale_formulation_findings(pdf_text)
        checks["pdf_od3_exact"] = (
            "The 30-calendar-day cure period starts on the calendar day following "
            "documented receipt" in pdf_text
        )
        checks["pdf_od2_exception"] = "Clauses 15.3 to 15.6" in pdf_text
    if word_text is not None:
        checks["word_no_stale_formulations"] = not stale_formulation_findings(word_text)
        checks["word_od3_exact"] = (
            "The 30-calendar-day cure period starts on the calendar day following "
            "documented receipt" in word_text
        )
        checks["word_od2_exception"] = "Clauses 15.3 to 15.6" in word_text
    if commercial is not None:
        checks["commercial_trigger_rule_synced"] = (
            str(commercial.get("payment_trigger_rule") or "") == OD2_PAYMENT_TRIGGER_RULE
        )
        checks["commercial_payment_terms_synced"] = (
            str(commercial.get("payment_terms") or "") == OD2_PAYMENT_TERMS
        )
        checks["commercial_no_stale_formulations"] = not stale_formulation_findings(
            json.dumps(commercial, ensure_ascii=False, sort_keys=True)
        )
        checks["commercial_revision_9"] = (
            commercial.get("commercial_record_version")
            in {COMMERCIAL_RECORD_VERSION, "5.20A1-1"}
            and (commercial.get("revision_9_owner_decisions") or {}).get("b28_transfer", {}).get(
                "applied_in"
            )
            == "Revision 9"
        )

    for name, passed in checks.items():
        if not passed:
            errors.append(f"check failed: {name}")

    b28_check: dict[str, Any] | None = None
    if artifact is not None:
        b28_check = b28.check_b28_history(
            document,
            artifact=artifact,
            pdf_text=pdf_text,
            word_text=word_text,
            evidence_text=evidence_text,
            expected_number=REVISION_NUMBER,
            expected_index=REVISION_INDEX,
            expected_label=REVISION_LABEL,
        )
        checks["b28_history_check_passes"] = bool(b28_check["ok"])
        if not b28_check["ok"]:
            errors.append(
                "B28 history check failed: "
                + json.dumps(b28_check["findings"], ensure_ascii=False)
            )
    return {
        "ok": not errors,
        "errors": errors,
        "checks": checks,
        "stale_document_findings": stale_doc,
        "b28_check": b28_check,
    }


def parent_defect_findings(parent_document: dict[str, Any]) -> dict[str, Any]:
    """Return the OD-2/OD-3/B28 defect signatures expected on the saved Rev8 parent."""
    text = json.dumps(parent_document, ensure_ascii=False, sort_keys=True)
    found = {
        name: [phrase for phrase in phrases if phrase in text]
        for name, phrases in PARENT_DEFECTS.items()
    }
    return {
        "defects_present": {name: bool(values) for name, values in found.items()},
        "found": found,
        "all_expected_present": all(bool(values) for values in found.values()),
    }


def check_p6_validation(commercial: dict[str, Any]) -> dict[str, Any]:
    """Confirm the B19 P6/M4 fail-closed validation before monetary results."""
    cases = [
        (("M1",), "M2", 8, "in_flight_m2"),
        (("M1", "M2", "M3"), None, 0, "m4_not_accepted"),
    ]
    results = []
    for accepted, inflight, points, label in cases:
        blocked = False
        message = ""
        try:
            rules.termination_reconciliation(
                commercial,
                kickoff_held=True,
                blueprint_initial_version_recorded=True,
                fully_accepted_milestones=accepted,
                inflight_milestone=inflight,
                accepted_story_points=points,
                final_acceptance=True,
                acceptance_pack_transfer_conditions_met=True,
            )
        except ValueError as exc:
            blocked = True
            message = str(exc)
        results.append({"case": label, "blocked": blocked, "message": message})
    eligible_rejected = False
    try:
        rules.p6_eligibility(
            commercial,
            fully_accepted_milestones=("M1", "M2", "M3"),
            final_acceptance=True,
            acceptance_pack_transfer_conditions_met=True,
        )
    except ValueError:
        eligible_rejected = True
    control = rules.termination_reconciliation(
        commercial,
        kickoff_held=True,
        blueprint_initial_version_recorded=True,
        fully_accepted_milestones=("M1",),
        inflight_milestone="M2",
        accepted_story_points=8,
        third_party_costs_usd=1000,
        invoiced_usd=120000,
        paid_usd=120000,
    )
    return {
        "ok": all(item["blocked"] for item in results) and eligible_rejected,
        "contradictory_cases": results,
        "p6_eligibility_gate_rejected": eligible_rejected,
        "od2_control_example": {
            "pro_rata_usd": control["earned"]["pro_rata"]["pro_rata_usd"],
            "p6_usd": control["earned"]["p6_usd"],
            "earned_usd": control["earned"]["earned_usd"],
            "additional_invoice_usd": control["reconciliation"]["additional_invoice_usd"],
            "credit_note_usd": control["reconciliation"]["credit_note_usd"],
        },
        "control_example_expected": {
            "pro_rata_usd": 42666.67,
            "p6_usd": 0.0,
            "earned_usd": 163666.67,
            "additional_invoice_usd": 43666.67,
            "credit_note_usd": 0.0,
        },
    }


# --------------------------------------------------------------------------------------
# Requests, inputs and snapshot
# --------------------------------------------------------------------------------------


def build_revision9_inputs(
    *, config_path: Path | None = None, commercial_path: Path | None = None
) -> dict[str, Any]:
    """Load the approved base inputs and override the Revision 9 versions.

    The base fixtures remain byte-preserved; the effective commercial record, semantic
    matrix and Critic evidence for Revision 9 come from the versioned artifacts.  Nothing
    is written and no external call is made.
    """
    inputs = sbl.load_live_inputs()
    commercial_file = commercial_path or (FIXTURES / "commercial-terms-v5.20A-1.json")
    matrix_file = FIXTURES / "semantic-support-matrix-v5.20A-1.json"
    inputs["commercial"] = json.loads(commercial_file.read_text(encoding="utf-8"))
    inputs["semantic_matrix"] = json.loads(matrix_file.read_text(encoding="utf-8"))
    if config_path is not None and config_path.is_file():
        inputs["config"] = json.loads(config_path.read_text(encoding="utf-8"))
    else:
        # Requests built before the pending v1.8 file exists use a non-effective copy
        # whose approved-input metadata already names the Revision 9 record.  The final
        # preflight still refuses the live path while authorization is pending.
        provisional = copy.deepcopy(inputs["config"])
        provisional["live_config_version"] = "1.8.0-pending-provisional"
        provisional["approved_inputs"] = dict(provisional.get("approved_inputs") or {})
        provisional["approved_inputs"]["commercial_record"] = COMMERCIAL_RECORD_VERSION
        inputs["config"] = provisional
    inputs["root"] = FIXTURES
    return inputs


def revision9_state(
    inputs: dict[str, Any],
    document: dict[str, Any],
    evidence_block: str,
    *,
    session_id: str = "phase520b-live-1",
) -> dict[str, Any]:
    return {
        "session_id": session_id,
        "run_id": "run-scenario-b-live-001",
        "scope": inputs["scope"],
        "blueprint": inputs["blueprint"],
        "jurisdiction": "EU",
        "evidence": evidence_block,
        "critique": None,
        "draft_sow": document,
        "tool_calls": inputs["test_plan"]["plan"]["calls"],
        "publication_mode": "dry_run",
        "auto_deploy": False,
        "status": "running",
        "stage": "critic",
        "critique_attempts": REVISION_NUMBER,
        "repair_target": "",
        "repair_history": [],
    }


def snapshot_for_revision9(
    inputs: dict[str, Any],
    document: dict[str, Any],
    evidence_block: str,
    *,
    session_id: str = "phase520b-live-1",
) -> Any:
    from sowsprint.agents.nodes import _snapshot

    return _snapshot(revision9_state(inputs, document, evidence_block, session_id=session_id))


def critic_messages_revision9(
    inputs: dict[str, Any],
    document: dict[str, Any],
    evidence_block: str,
) -> list[Any]:
    from sowsprint.agents.prompts import build_critic_messages

    required = [
        str(entry["heading"]) for entry in (inputs["semantic_matrix"].get("clauses") or [])
    ]
    wrapper = sbl.make_critic_wrapper(inputs, build_critic_messages, required)
    return wrapper(
        document,
        evidence_block,
        "EU",
        blueprint=inputs["blueprint"],
        attempt=REVISION_NUMBER,
        required_clauses=required,
    )


def prepare_revision9_request(
    inputs: dict[str, Any],
    document: dict[str, Any],
    evidence_block: str,
) -> tuple[list[Any], dict[str, Any]]:
    """Build the actual Critic request messages with the revised evidence block."""
    from sowsprint.models import CritiqueReport

    messages = critic_messages_revision9(inputs, document, evidence_block)
    prepared = sbl.prepare_with_schema(messages, CritiqueReport)
    request = {
        "schema": "CritiqueReport",
        "node": "critic",
        "model_requested": None,
        "max_tokens_requested": sbl.LIVE_CRITIC_MAX_TOKENS,
        "messages": [
            {"role": str(message.role), "content": str(message.content)}
            for message in prepared
        ],
    }
    return prepared, request


def canonical_sha(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


def check_request_content(request: dict[str, Any]) -> dict[str, Any]:
    """Scan the actual Critic messages for updated and stale content."""
    text = "\n".join(str(item.get("content") or "") for item in request.get("messages") or [])
    checks = {
        "contains_od3_exact": OD3_TEXT in text,
        "contains_od2_ordinary_scope": (
            "six payment triggers in Clause 4.2 govern ordinary scheduled payments" in text
        ),
        "contains_od2_exception": (
            "Clauses 15.3–15.6 govern the final reconciliation" in text
            or "Clauses 15.3 to 15.6 govern the final reconciliation" in text
        ),
        "contains_od2_seventh_payment_rule": (
            "seventh scheduled payment" in text and "accelerate P6" in text
        ),
        "contains_od2_additional_invoice_30_days": (
            "A valid additional invoice is payable within 30 calendar days after receipt." in text
        ),
        "contains_updated_evidence_payment_chunk": (
            "The six payment triggers P1 to P6 govern ordinary scheduled payments." in text
        ),
        "contains_updated_evidence_cure": (
            "Either party may terminate for material breach only in accordance with Clause "
            "15.1." in text
        ),
        "contains_corrected_b28_history": (
            "B10 to B12 were first applied in Revision 5" in text
            and "B10 to B12 were first applied in Revision 4" not in text
        ),
        "no_stale_commercial_formulations": not stale_formulation_findings(text),
    }
    return {
        "ok": all(checks.values()),
        "checks": checks,
        "stale_findings": stale_formulation_findings(text),
        "message_count": len(request.get("messages") or []),
        "chars": len(text),
    }


def candidate_document(
    corrected_revision_8_document: dict[str, Any], commercial: dict[str, Any]
) -> dict[str, Any]:
    return apply_revision_9_document(corrected_revision_8_document, commercial)


def check_parent_binding(artifact: dict[str, Any]) -> dict[str, Any]:
    parent = artifact.get("parent") or {}
    return {
        "ok": (
            parent.get("document_sha256") == PARENT_DOCUMENT_SHA256
            and parent.get("snapshot_digest") == PARENT_SNAPSHOT_DIGEST
            and parent.get("audit_entry_id") == PARENT_PRIMARY_ENTRY_ID
            and parent.get("audit_group") == PARENT_AUDIT_GROUP
        ),
        "parent": parent,
        "expected": {
            "document_sha256": PARENT_DOCUMENT_SHA256,
            "snapshot_digest": PARENT_SNAPSHOT_DIGEST,
            "audit_entry_id": PARENT_PRIMARY_ENTRY_ID,
            "audit_group": PARENT_AUDIT_GROUP,
        },
    }
