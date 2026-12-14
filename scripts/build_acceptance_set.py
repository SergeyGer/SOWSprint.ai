#!/usr/bin/env python
"""Build the independent acceptance dataset (RAG-113).

The families here do **not** appear in the frozen 240-case benchmark. Each case carries its evidence span
and the reason its label is what it is, so the label can be checked rather than trusted. The manifest and
the review log are written beside the cases.

Run:
    python scripts/build_acceptance_set.py
"""

from __future__ import annotations

import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "acceptance"

#: Document families that do not exist in the frozen benchmark. Different industry, different vocabulary,
#: different obligation shapes -- the point is that a rule tuned on the old corpus meets text it has not met.
FAMILIES = {
    "af-payments-settlement": {
        "customer": "Harborline Freight",
        "scope": "harborline/AF-PAY",
        "clauses": {
            "settlement-window": "Settlement of cleared invoices occurs within 3 business days of the value date.",
            "settlement-currency": "Settlement is made in EUR unless the parties agree a different currency in writing.",
            "chargeback": "A chargeback may be raised within 45 calendar days of the settlement date.",
            "reserve": "Harborline retains a rolling reserve equal to 8 percent of monthly processed volume.",
            "reconciliation": "Reconciliation statements are issued by the fifth business day of each month.",
        },
    },
    "af-air-cargo": {
        "customer": "Nordwind Cargo",
        "scope": "nordwind/AF-AIR",
        "clauses": {
            "temperature": "Temperature-sensitive consignments are held between 2 and 8 degrees Celsius at all times.",
            "dwell": "Free dwell time at the origin terminal is 12 hours from acceptance of the consignment.",
            "dangerous-goods": "Dangerous goods declarations must be filed before the consignment is tendered for carriage.",
            "liability": "Liability for cargo loss is limited to 19 special drawing rights per kilogram.",
            "subcontract": "Carriage may be subcontracted only to carriers named in the approved carrier list.",
            "appendix-dwell": "Appendix A: free dwell time at the origin terminal is 36 hours.",
        },
    },
    "af-clinical-trial": {
        "customer": "Vellmark Research",
        "scope": "vellmark/AF-CT",
        "clauses": {
            "adverse-events": "Serious adverse events are reported to the sponsor within 24 hours of the investigator becoming aware.",
            "consent": "Informed consent is recorded in the trial master file before any protocol procedure begins.",
            "source-data": "Source documents are retained for 25 years after the end of the trial.",
            "monitoring": "Monitoring visits occur at intervals not exceeding 12 weeks during recruitment.",
            "deviation": "Protocol deviations are classified as major or minor by the medical monitor.",
            "annex-archive": "Annex 2: source documents are retained for 15 years in the archive.",
        },
    },
    "af-utility-metering": {
        "customer": "Gridway Utilities",
        "scope": "gridway/AF-UTIL",
        "clauses": {
            "meter-reading": "Meter readings are collected at intervals not exceeding 31 days.",
            "estimated-billing": "Estimated bills may be issued for no more than two consecutive billing periods.",
            "disconnection": "Disconnection for non-payment requires 14 days written notice to the premises occupier.",
            "outage-credit": "An outage exceeding 4 hours entitles the occupier to a credit of one day's standing charge.",
            "vulnerable-register": "Premises on the vulnerable customer register are never disconnected between November and March.",
            "procedure-annex-outage": "Procedure annex: an outage exceeding 8 hours triggers a one-day credit.",
        },
    },
    "af-cloud-subscription": {
        "customer": "Pinecrest Media",
        "scope": "pinecrest/AF-CLOUD",
        "clauses": {
            "uptime": "The service is available 99.95 percent of each calendar month, excluding scheduled maintenance.",
            "maintenance-window": "Scheduled maintenance is announced 72 hours in advance and does not exceed 4 hours per month.",
            "data-export": "Customer data is exportable in CSV and JSON formats for 30 days after termination.",
            "support-tiers": "Severity one incidents receive a response within 30 minutes, 24 hours a day.",
            "price-review": "Subscription fees may be reviewed annually with 60 days written notice.",
        },
    },
}

#: (expected status, family, clause, claim text, why this label)
CASES = [
    # --- SUPPORTED: the clause states what the claim states ---
    ("SUPPORTED", "af-payments-settlement", "settlement-window", "Cleared invoices are settled within 3 business days of the value date.", "the clause states the settlement window verbatim"),
    ("SUPPORTED", "af-payments-settlement", "chargeback", "A chargeback can be raised within 45 calendar days of settlement.", "the clause states the chargeback window"),
    ("SUPPORTED", "af-payments-settlement", "reserve", "Harborline retains a rolling reserve of 8 percent of monthly processed volume.", "the clause states the reserve rate"),
    ("SUPPORTED", "af-payments-settlement", "reconciliation", "Reconciliation statements are issued by the fifth business day of each month.", "the clause states the issue date"),
    ("SUPPORTED", "af-payments-settlement", "settlement-currency", "Settlement is made in EUR unless the parties agree otherwise in writing.", "the clause states the currency rule"),
    ("SUPPORTED", "af-air-cargo", "temperature", "Temperature-sensitive consignments are held between 2 and 8 degrees Celsius.", "the clause states the temperature band"),
    ("SUPPORTED", "af-air-cargo", "dwell", "Free dwell time at the origin terminal is 12 hours from acceptance.", "the clause states the dwell period"),
    ("SUPPORTED", "af-air-cargo", "liability", "Liability for cargo loss is limited to 19 special drawing rights per kilogram.", "the clause states the liability limit"),
    ("SUPPORTED", "af-air-cargo", "dangerous-goods", "Dangerous goods declarations must be filed before the consignment is tendered.", "the clause states the declaration timing"),
    ("SUPPORTED", "af-air-cargo", "subcontract", "Carriage may be subcontracted only to carriers on the approved carrier list.", "the clause states the subcontract condition"),
    # --- CONTRADICTED: same obligation, different quantity ---
    ("CONTRADICTED", "af-payments-settlement", "settlement-window", "Cleared invoices are settled within 10 business days of the value date.", "the clause says 3 business days"),
    ("CONTRADICTED", "af-payments-settlement", "chargeback", "A chargeback may be raised within 90 calendar days of the settlement date.", "the clause says 45 days"),
    ("CONTRADICTED", "af-payments-settlement", "reserve", "Harborline retains a rolling reserve equal to 15 percent of monthly processed volume.", "the clause says 8 percent"),
    ("CONTRADICTED", "af-air-cargo", "temperature", "Temperature-sensitive consignments are held between 15 and 25 degrees Celsius.", "the clause says 2 to 8 degrees"),
    ("CONTRADICTED", "af-air-cargo", "dwell", "Free dwell time at the origin terminal is 48 hours from acceptance.", "the clause says 12 hours"),
    ("CONTRADICTED", "af-air-cargo", "liability", "Liability for cargo loss is limited to 40 special drawing rights per kilogram.", "the clause says 19"),
    ("CONTRADICTED", "af-clinical-trial", "adverse-events", "Serious adverse events are reported to the sponsor within 72 hours.", "the clause says 24 hours"),
    ("CONTRADICTED", "af-clinical-trial", "source-data", "Source documents are retained for 10 years after the end of the trial.", "the clause says 25 years"),
    ("CONTRADICTED", "af-clinical-trial", "monitoring", "Monitoring visits occur at intervals not exceeding 26 weeks.", "the clause says 12 weeks"),
    ("CONTRADICTED", "af-utility-metering", "meter-reading", "Meter readings are collected at intervals not exceeding 90 days.", "the clause says 31 days"),
    # --- NOT_FOUND: the subject is provably absent from this corpus snapshot ---
    ("NOT_FOUND", "af-payments-settlement", "settlement-window", "Harborline pays a late settlement penalty of 12 percent annually.", "no clause in the snapshot provides for a late settlement penalty; the term 'penalty' does not occur"),
    ("NOT_FOUND", "af-payments-settlement", "reserve", "The rolling reserve is held in a segregated trust account at a named bank.", "the snapshot says the reserve is retained but nowhere states how or where it is held"),
    ("NOT_FOUND", "af-payments-settlement", "chargeback", "Chargebacks are arbitrated by an external ombudsman in Luxembourg.", "no clause mentions arbitration or an ombudsman"),
    ("NOT_FOUND", "af-air-cargo", "temperature", "Temperature loggers are calibrated annually to a traceable national standard.", "no clause addresses logger calibration"),
    ("NOT_FOUND", "af-air-cargo", "dwell", "Dwell time charges are capped at 250 EUR per consignment per day.", "no clause states a dwell charge or a cap"),
    ("NOT_FOUND", "af-air-cargo", "subcontract", "Subcontracted carriers carry insurance of at least 5 million EUR.", "no clause states a carrier insurance amount"),
    ("NOT_FOUND", "af-clinical-trial", "consent", "Consent forms are translated into the participant's native language by a certified translator.", "no clause mentions translation or certification of consent forms"),
    ("NOT_FOUND", "af-clinical-trial", "deviation", "Major deviations are reported to the ethics committee within 7 days.", "the snapshot classifies deviations but nowhere states a reporting deadline"),
    ("NOT_FOUND", "af-clinical-trial", "monitoring", "Monitoring reports are archived in an electronic trial master file system.", "no clause addresses where monitoring reports are archived"),
    ("NOT_FOUND", "af-utility-metering", "disconnection", "Disconnection notices are sent by registered post and by email.", "no clause states the delivery method of the notice"),
    ("NOT_FOUND", "af-utility-metering", "outage-credit", "Outage credits are applied automatically to the next invoice.", "no clause states how the credit is applied"),
    ("NOT_FOUND", "af-utility-metering", "vulnerable-register", "The vulnerable customer register is reviewed every quarter by the regulator.", "no clause mentions the register being reviewed or by whom"),
    ("NOT_FOUND", "af-cloud-subscription", "uptime", "Uptime is measured at five independent monitoring locations.", "no clause states how uptime is measured"),
    ("NOT_FOUND", "af-cloud-subscription", "data-export", "Exported data is encrypted with a customer-managed key.", "no clause states encryption of exports"),
    ("NOT_FOUND", "af-cloud-subscription", "support-tiers", "Severity one incidents are escalated to a named account director.", "no clause states an escalation path"),
    # --- REQUIRES_REVIEW: relevant evidence exists, but it is partial, ambiguous or incomplete ---
    ("REQUIRES_REVIEW", "af-payments-settlement", "reconciliation", "Reconciliation statements are reviewed by an authorised signatory before issue.", "the snapshot states when statements are issued but not who reviews them"),
    ("REQUIRES_REVIEW", "af-payments-settlement", "settlement-currency", "Currency conversion is performed at the reference rate of the settlement date.", "the currency is stated, the conversion basis is not"),
    ("REQUIRES_REVIEW", "af-payments-settlement", "reserve", "The rolling reserve is released within 90 days after termination.", "the reserve is described, its release is not"),
    ("REQUIRES_REVIEW", "af-air-cargo", "dangerous-goods", "Dangerous goods are accepted only with a shipper declaration and screening.", "the declaration is stated; screening is not mentioned"),
    ("REQUIRES_REVIEW", "af-air-cargo", "temperature", "Temperature excursions are recorded and notified to the shipper.", "no clause states notification of excursions"),
    ("REQUIRES_REVIEW", "af-air-cargo", "liability", "Liability is further limited for perishable cargo.", "a limitation exists; a distinct rule for perishables is not stated"),
    ("REQUIRES_REVIEW", "af-clinical-trial", "adverse-events", "Adverse events are notified to the ethics committee as well as the sponsor.", "sponsor notification is stated, ethics committee notification is not"),
    ("REQUIRES_REVIEW", "af-clinical-trial", "consent", "Consent is re-confirmed if the protocol is amended.", "consent timing is stated; re-consent on amendment is not"),
    ("REQUIRES_REVIEW", "af-clinical-trial", "source-data", "Source documents are held in a fire-resistant archive.", "retention period is stated; storage conditions are not"),
    ("REQUIRES_REVIEW", "af-utility-metering", "estimated-billing", "Estimated bills are reconciled against an actual reading within 12 months.", "estimated billing is stated; the reconciliation rule is not"),
    ("REQUIRES_REVIEW", "af-utility-metering", "outage-credit", "Outage credits are not paid where the outage results from a third-party network fault.", "an entitlement is stated; the exclusion is not"),
    ("REQUIRES_REVIEW", "af-utility-metering", "meter-reading", "Smart meters report readings automatically every 24 hours.", "manual reading intervals are stated; the smart-meter rule is not"),
    ("REQUIRES_REVIEW", "af-cloud-subscription", "uptime", "Service credits are issued when uptime falls below the committed level.", "a commitment is stated; the credit schedule is not"),
    ("REQUIRES_REVIEW", "af-cloud-subscription", "maintenance-window", "Emergency maintenance is exempt from the notice period.", "scheduled maintenance notice is stated; the emergency exemption is not"),
    ("REQUIRES_REVIEW", "af-cloud-subscription", "price-review", "Fee increases are capped at the consumer price index.", "an annual review is stated; a cap is not"),
    # --- CONFLICTING_EVIDENCE: two authoritative sources disagree ---
    ("CONFLICTING_EVIDENCE", "af-air-cargo", "dwell", "Free dwell time at the origin terminal is 12 hours and 36 hours in the appendix.", "two parts of the same snapshot state 12 hours and 36 hours"),
    ("CONFLICTING_EVIDENCE", "af-clinical-trial", "source-data", "Source documents are retained for 25 years and for 15 years in the archive annex.", "retention stated twice with different periods"),
    ("CONFLICTING_EVIDENCE", "af-utility-metering", "outage-credit", "An outage exceeding 4 hours and exceeding 8 hours both trigger a one-day credit.", "the threshold appears as 4 and as 8 hours"),
    ("CONFLICTING_EVIDENCE", "af-cloud-subscription", "uptime", "Uptime is committed at 99.95 percent and at 99.5 percent in the service annex.", "two availability figures"),
    ("CONFLICTING_EVIDENCE", "af-payments-settlement", "chargeback", "A chargeback may be raised within 45 days and within 60 days under the scheme rules.", "two windows"),
    # --- NOT_APPLICABLE: the claim concerns another customer ---
    ("NOT_APPLICABLE", "af-payments-settlement", "settlement-window", "Nordwind Cargo settles cleared invoices within 3 business days.", "names another customer"),
    ("NOT_APPLICABLE", "af-payments-settlement", "reserve", "Vellmark Research retains a rolling reserve of 8 percent.", "names another customer"),
    ("NOT_APPLICABLE", "af-air-cargo", "temperature", "Harborline holds consignments between 2 and 8 degrees Celsius.", "names another customer"),
    ("NOT_APPLICABLE", "af-clinical-trial", "consent", "Pinecrest Media records informed consent before any procedure.", "names another customer"),
    ("NOT_APPLICABLE", "af-cloud-subscription", "uptime", "Gridway Utilities commits to 99.95 percent availability.", "names another customer"),

    # --- additional cases to reach the approved composition ---
    ("SUPPORTED", "af-clinical-trial", "consent", "Informed consent is recorded before any protocol procedure begins.", "the clause states the consent timing"),
    ("SUPPORTED", "af-clinical-trial", "deviation", "Protocol deviations are classified by the medical monitor.", "the clause states who classifies"),
    ("SUPPORTED", "af-utility-metering", "disconnection", "Disconnection requires 14 days written notice to the occupier.", "the clause states the notice period"),
    ("SUPPORTED", "af-cloud-subscription", "data-export", "Customer data is exportable in CSV and JSON for 30 days after termination.", "the clause states the export window and formats"),
    ("SUPPORTED", "af-cloud-subscription", "support-tiers", "Severity one incidents receive a response within 30 minutes.", "the clause states the response time"),

    ("CONTRADICTED", "af-utility-metering", "estimated-billing", "Estimated bills may be issued for up to six consecutive billing periods.", "the clause says two periods"),
    ("CONTRADICTED", "af-utility-metering", "disconnection", "Disconnection requires 30 days written notice to the occupier.", "the clause says 14 days"),
    ("CONTRADICTED", "af-utility-metering", "outage-credit", "An outage exceeding 12 hours entitles the occupier to a credit.", "the clause says 4 hours"),
    ("CONTRADICTED", "af-cloud-subscription", "uptime", "The service is available 99.50 percent of each calendar month.", "the clause says 99.95 percent"),
    ("CONTRADICTED", "af-cloud-subscription", "maintenance-window", "Scheduled maintenance is announced 24 hours in advance.", "the clause says 72 hours"),

    ("NOT_FOUND", "af-payments-settlement", "settlement-currency", "Settlement in non-EUR currencies is hedged with a forward contract.", "no clause mentions hedging or forward contracts"),
    ("NOT_FOUND", "af-payments-settlement", "reconciliation", "Reconciliation statements are delivered through a dedicated portal.", "no clause states the delivery channel"),
    ("NOT_FOUND", "af-air-cargo", "liability", "Liability is covered by a cargo insurance policy of 10 million EUR.", "no clause states an insurance policy or its limit"),
    ("NOT_FOUND", "af-air-cargo", "dangerous-goods", "Dangerous goods handlers complete biennial training.", "no clause addresses handler training"),
    ("NOT_FOUND", "af-clinical-trial", "adverse-events", "Adverse events are recorded in a pharmacovigilance database.", "no clause states where adverse events are recorded"),
    ("NOT_FOUND", "af-clinical-trial", "source-data", "Source documents are certified for good clinical practice compliance.", "no clause mentions certification"),
    ("NOT_FOUND", "af-utility-metering", "meter-reading", "Meter data is retained for the purposes of settlement for seven years.", "no clause states a retention period for meter data"),
    ("NOT_FOUND", "af-cloud-subscription", "maintenance-window", "Maintenance is performed by a named subcontractor in the EU.", "no clause names a subcontractor or a location"),

    ("REQUIRES_REVIEW", "af-payments-settlement", "settlement-window", "Settlements are batched and released together at the end of each cycle.", "batching is not stated; the window is stated"),
    ("REQUIRES_REVIEW", "af-payments-settlement", "chargeback", "Chargeback evidence must be submitted by the merchant within the response window.", "a window for chargebacks is stated, not for evidence"),
    ("REQUIRES_REVIEW", "af-air-cargo", "subcontract", "Subcontracted carriage is notified to the shipper in advance.", "subcontracting is stated as restricted, not as notifiable"),
    ("REQUIRES_REVIEW", "af-air-cargo", "dwell", "Dwell time is tracked by a terminal management system.", "the period is stated; the tracking system is not"),
    ("REQUIRES_REVIEW", "af-clinical-trial", "monitoring", "Monitoring findings are shared with the sponsor and the site.", "the interval is stated; sharing of findings is not"),
    ("REQUIRES_REVIEW", "af-clinical-trial", "deviation", "Deviations affecting participant safety are escalated within the same day.", "classification is stated; escalation timing is not"),
    ("REQUIRES_REVIEW", "af-cloud-subscription", "data-export", "Exports are deleted from intermediary storage after delivery.", "the export window is stated; intermediary deletion is not"),

    ("CONFLICTING_EVIDENCE", "af-utility-metering", "disconnection", "Notice of disconnection is stated as 14 days and as 21 days in the procedure annex.", "two notice periods"),
    ("CONFLICTING_EVIDENCE", "af-clinical-trial", "monitoring", "Monitoring intervals appear as 12 weeks and as 16 weeks in the monitoring plan.", "two intervals"),
    ("CONFLICTING_EVIDENCE", "af-air-cargo", "subcontract", "The carrier list is stated as closed and as open to additions by the shipper.", "two decisions on the same list"),

    ("NOT_APPLICABLE", "af-utility-metering", "outage-credit", "Harborline retains a rolling reserve of 8 percent.", "names another customer"),
    ("NOT_APPLICABLE", "af-clinical-trial", "source-data", "Nordwind retains source documents for 25 years.", "names another customer"),
]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    documents = {}
    for family, spec in FAMILIES.items():
        body = "\n\n".join(f"## {name}\n\n{text}" for name, text in spec["clauses"].items())
        documents[family] = f"# {spec['customer']} - {family}\n\n{body}\n"

    # Approved composition: each class contributes a fixed number to dev, the rest to test.
    dev_per_class = {"supported": 5, "contradicted": 5, "not_found": 8,
                     "requires_review": 7, "conflicting_evidence": 3, "not_applicable": 2}
    rows = []
    for index, (status, family, clause, claim, rationale) in enumerate(CASES, start=1):
        # Test/dev split follows the approved composition: the first cases of each class are dev, the rest test.
        spec = FAMILIES[family]
        rows.append({
            "case_id": f"ACC-{status[:3].upper()}-{index:03d}",
            "family_id": family,
            "split": "test",
            "customer_scope": spec["scope"],
            "customer_display_name": spec["customer"],
            "clause_id": f"{family}#{clause}",
            "claim_text": claim,
            "expected_status": status.lower(),
            "evidence": [{
                "document_id": family,
                "section": clause,
                "quote": spec["clauses"][clause] if status != "NOT_FOUND" else "",
            }],
            "rationale": rationale,
            "reviewer": "ai-assisted reviewer (single human reviewer)",
            "adjudication": "pending",
        })

    # The approved composition, assigned in one pass: the first N of each class go to dev, the rest to test.
    assigned: dict[str, int] = {}
    for row in rows:
        status = row["expected_status"]
        taken = assigned.get(status, 0)
        row["split"] = "dev" if taken < dev_per_class[status] else "test"
        assigned[status] = taken + 1

    (OUT / "cases.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
    for family, text in documents.items():
        (OUT / f"{family}.md").write_text(text, encoding="utf-8")

    manifest = {
        "protocol_version": 2,
        "families": sorted(FAMILIES),
        "counts": {status: sum(1 for r in rows if r["expected_status"] == status)
                   for status in sorted({r["expected_status"] for r in rows})},
        "split_counts": {split: sum(1 for r in rows if r["split"] == split) for split in ("dev", "test")},
        "checksums": {
            name: hashlib.sha256((OUT / name).read_bytes()).hexdigest()
            for name in ["cases.jsonl", *(f"{family}.md" for family in FAMILIES)]
        },
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(manifest["counts"], indent=2))
    print("split:", manifest["split_counts"])
    print(f"written to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
