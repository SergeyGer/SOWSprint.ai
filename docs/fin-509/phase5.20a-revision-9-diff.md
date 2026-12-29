# Phase 5.20A — Revision 8 → Revision 9 full diff

Generated deterministically at `2026-12-29T16:00:00Z`. No paid call, audit, approval, publication or external write was made.

## Digests

- Saved Revision 8 parent document SHA-256: `58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d`
- Corrected Revision 8 intermediate (not audited): `c64efa0b59f360b724bc4b8acaf1d2b1e926a024cf38a02c099369dcd5f71023`
- Revision 9 document SHA-256: `8de7fb5722441cc7e0d31fa7f7adebe3e5dc8d3ffa07b26e60a31347fe9e8868`
- Revision 9 candidate file SHA-256: `633e3be854e0e52b6ea8e65223dda2af5173a55d87cd5867a7272f00e6127562`
- Revision 8 snapshot digest: `44cf6f11bc2ee5c4dd9132e02ae117f282eb7970d99b55a0983620fd4d268ff1`

## Semantic document changes

- Changed clauses: `15, 4, 7`
- Changed fields: `assumptions_and_dependencies, change_control, compliance_notes, executive_summary, revision_index, revision_label, revision_number, schedules, termination`

### Clause text (old → new)

#### Clause 15

```diff
--- clause-15-rev8
+++ clause-15-rev9
@@ -1,7 +1 @@
-15.1 Termination for material breach. Either Party may terminate this SOW for material breach by written notice after a 30-day cure period. 15.2 Termination for convenience. The Customer may terminate for convenience on 30 days' written notice. 15.3 Earned amounts on termination for convenience. The total earned amount is the sum, without double counting, of: (a) P1 of USD 48,000 if, before the termination takes effect, the project kick-off has been held and the initial version of the agreed Blueprint has been recorded. P1 is a standalone mobilisation fee and, once both conditions are met, is fully earned and non-refundable solely due to early termination; no separate offline demonstration is required; (b) the value of milestones fully accepted before termination; (c) the pro-rata value of the unfinished milestone under Clause 15.4; (d) P6 only if Final Acceptance has occurred and the acceptance-pack transfer conditions were satisfied before termination; and (e) Documented non-refundable third-party costs at actual cost. Third-party costs are recovered once, without double recovery, and count toward the USD 480,000 maximum aggregate earned amount. The maximum aggregate earned amount is USD 480,000. The invoice cap applies to aggregate Net Invoiced after valid Credit Notes: Net Invoiced = Total Invoices − Valid Credit Notes; Maximum Net Invoiced = USD 480,000; Additional Invoice = max(0, Earned Amount − Net Invoiced). An additional invoice cannot cause the Net Invoiced cap to be breached. A Credit Note must be documented, linked to the corrected accruals and applied only once; credits and refunds are not double-counted.
-
-15.4 Pro-rata calculation. The pro-rata share equals the in-flight milestone fee multiplied by its story points accepted by the Customer in writing, divided by that milestone's total story points: M1 is USD 72,000 with 13 points; M2 is USD 96,000 with 18 points; M3 is USD 96,000 with 21 points; M4 is USD 96,000 with 21 points. Deemed acceptance for sequencing under Clause 5.1A is not written acceptance and does not count.
-
-15.5 Final reconciliation. The Supplier shall prepare and deliver the final reconciliation statement to the Customer within ten (10) Business Days following the effective date of termination for convenience. Any actual overpayment shall be refunded within thirty (30) calendar days following the earlier of the delivery of the final reconciliation statement or the expiry of that ten-Business-Day period. A late delivery of the final reconciliation statement does not extend this refund period. The final reconciliation statement tracks earned, invoiced, credited, paid and refunded amounts separately. If earned exceeds Net Invoiced, the Supplier issues an additional invoice for the difference (Additional Invoice = max(0, Earned Amount − Net Invoiced)). If they are equal, no invoice is issued. If Net Invoiced exceeds earned, the Supplier issues a Credit Note for the difference; the Credit Note reduces unpaid debt. No credit or overpayment is carried forward to any future project. The reconciliation deadline is 17:00 Europe/Berlin on the last Business Day.
-
-15.6 Earned milestone values are not reopened, but the final reconciliation and Credit Note rule apply. Schedule 2 states the same structured commercial position.
+15.1 Termination for material breach. Either Party may terminate this SOW for material breach only as follows. The 30-calendar-day cure period starts on the calendar day following documented receipt by the breaching party of a written notice identifying the material breach and the required remedy. The day of receipt is excluded. The cure period expires at 00:00 Europe/Berlin on the day immediately following day 30. Only if the breach remains uncured at expiry may the non-breaching party terminate by a separate written notice. Expiry does not automatically terminate the SOW. Clause 15.2 remains unchanged. 15.2 Termination for convenience. The Customer may terminate for convenience on 30 days' written notice. 15.3 Earned amounts on termination for convenience. The total earned amount is the sum, without double counting, of: (a) P1 of USD 48,000 if, before the termination takes effect, the project kick-off has been held and the initial version of the agreed Blueprint has been recorded. P1 is a standalone mobilisation fee and, once both conditions are met, is fully earned and non-refundable solely due to early termination; no separate offline demonstration is required; (b) the value of milestones fully accepted before termination; (c) the pro-rata value of the unfinished milestone under Clause 15.4; (d) P6 only if Final Acceptance has occurred and the acceptance-pack transfer conditions were satisfied before termination; and (e) Documented non-refundable third-party costs at actual cost. Third-party costs are recovered once, without double recovery, and count toward the USD 480,000 maximum aggregate earned amount. The maximum aggregate earned amount is USD 480,000. The invoice cap applies to aggregate Net Invoiced after valid Credit Notes: Net Invoiced = Total Invoices − Valid Credit Notes; Maximum Net Invoiced = USD 480,000; Additional Invoice = max(0, Earned Amount − Net Invoiced). An additional invoice cannot cause the Net Invoiced cap to be breached. A Credit Note must be documented, linked to the corrected accruals and applied only once; credits and refunds are not double-counted. Clauses 15.3 to 15.6 apply on a termination for convenience, govern that final reconciliation and prevail solely for that purpose. They do not alter the six scheduled payment triggers for ordinary payments, create no seventh scheduled payment, do not deem an unfinished milestone accepted and do not accelerate P6. 15.4 Pro-rata calculation. The pro-rata share equals the in-flight milestone fee multiplied by its story points accepted by the Customer in writing, divided by that milestone's total story points: M1 is USD 72,000 with 13 points; M2 is USD 96,000 with 18 points; M3 is USD 96,000 with 21 points; M4 is USD 96,000 with 21 points. Deemed acceptance for sequencing under Clause 5.1A is not written acceptance and does not count. 15.5 Final reconciliation. The Supplier shall prepare and deliver the final reconciliation statement to the Customer within ten (10) Business Days following the effective date of termination for convenience. Any actual overpayment shall be refunded within thirty (30) calendar days following the earlier of the delivery of the final reconciliation statement or the expiry of that ten-Business-Day period. A late delivery of the final reconciliation statement does not extend this refund period. The final reconciliation statement tracks earned, invoiced, credited, paid and refunded amounts separately. If earned exceeds Net Invoiced, the Supplier issues an additional invoice for the difference (Additional Invoice = max(0, Earned Amount − Net Invoiced)). A positive final reconciliation balance may be invoiced regardless of whether the unfinished milestone's scheduled payment trigger has been reached. A valid additional invoice is payable within 30 calendar days after receipt. If they are equal, no invoice is issued. If Net Invoiced exceeds earned, the Supplier issues a Credit Note for the difference; the Credit Note reduces unpaid debt. No credit or overpayment is carried forward to any future project. The reconciliation deadline is 17:00 Europe/Berlin on the last Business Day. 15.6 Earned milestone values are not reopened, but the final reconciliation and Credit Note rule apply. Schedule 2 states the same structured commercial position.
```

#### Clause 4

```diff
--- clause-4-rev8
+++ clause-4-rev9
@@ -1,4 +1,4 @@
-4.1 Fixed fee. The total fixed fee is USD 480,000, payable in USD. No other fee applies. Documented non-refundable third-party costs at actual cost. They are reimbursable on a termination for convenience under Clause 15, are recovered once without double recovery and count toward the USD 480,000 maximum aggregate earned amount.
+4.1 Fixed fee. The total fixed fee is USD 480,000, payable in USD. No other fee applies. Documented non-refundable third-party costs at actual cost. They are reimbursable on a termination for convenience under Clause 15, are recovered once without double recovery and count toward the USD 480,000 maximum aggregate earned amount. On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that purpose; they may invoice a positive final reconciliation balance regardless of whether an unfinished milestone's scheduled payment trigger has been reached, without creating a seventh scheduled payment, deeming an unfinished milestone accepted or accelerating P6.
 
 
 
@@ -18,11 +18,11 @@
 
 
 
-4.3 Invoicing and payment terms. Each payment is invoiced after its objective trigger is satisfied. Payment remains due within 30 calendar days following receipt of a valid invoice. Amounts are fixed and exclusive of any synthetic tax placeholder.
+4.3 Invoicing and payment terms. Each ordinary scheduled payment is invoiced after its objective trigger is satisfied. On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that purpose; a valid final reconciliation additional invoice is payable within 30 calendar days after receipt. Payment of each ordinary scheduled payment remains due within 30 calendar days following receipt of a valid invoice. Amounts are fixed and exclusive of any synthetic tax placeholder.
 
 
 
-4.4 Permitted triggers. Only the six triggers above release payment. P1 is earned only under Clause 4.2(a) and is not a milestone payment. P2, P3, P4 and P5 reference only M1, M2, M3 and M4 respectively, with deemed acceptance under Clause 5 available for each. P6 is released only on Final Acceptance and complete acceptance-pack handover under Clause 5: P6 becomes eligible for invoicing immediately upon Final Acceptance, whether by an express Final Acceptance Certificate issued before the review deadline or by deemed acceptance upon expiry of the applicable review period. In all cases, M4 acceptance and complete Final Acceptance Pack delivery are mandatory prerequisites. Payment remains due within 30 calendar days following receipt of a valid invoice. No other trigger releases payment, and M5 or any later milestone is not part of the approved Blueprint.
+4.4 Permitted triggers. The six payment triggers P1 to P6 above govern ordinary scheduled payments. P1 is earned only under Clause 4.2(a) and is not a milestone payment. P2, P3, P4 and P5 reference only M1, M2, M3 and M4 respectively, with deemed acceptance under Clause 5 available for each. P6 is released only on Final Acceptance and complete acceptance-pack handover under Clause 5: P6 becomes eligible for invoicing immediately upon Final Acceptance, whether by an express Final Acceptance Certificate issued before the review deadline or by deemed acceptance upon expiry of the applicable review period. In all cases, M4 acceptance and complete Final Acceptance Pack delivery are mandatory prerequisites. Payment remains due within 30 calendar days following receipt of a valid invoice. On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that purpose. A positive final reconciliation balance may be invoiced regardless of whether an unfinished milestone's scheduled payment trigger has been reached; that procedure creates no seventh scheduled payment, does not deem an unfinished milestone accepted and does not accelerate P6, and retains the P1 and P6 conditions, the Credit Note, overpayment refund and USD 480,000 aggregate limits. M5 or any later milestone is not part of the approved Blueprint.
 
 
 
```

#### Clause 7

```diff
--- clause-7-rev8
+++ clause-7-rev9
@@ -1 +1 @@
-Changes require a written change request and an explicit written variation and may not alter the fixed Blueprint, total value, payment schedule, acceptance procedure, individual story acceptance, delivery schedule, final acceptance review, third-party cost treatment, hypercare, warranty, liability caps, retention, Severity 1 classification, order of precedence, or pro-rata rule without explicit agreement. Synthetic owner decisions B7 to B9 are recorded as a synthetic written variation under Clause 7 in SYN-COMMERCIAL-VARIATION-01; Phase 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A owner-decision record and first applied in Revision 4; Phase 5.16A owner decisions B13 to B18 are recorded in the Phase 5.16A owner-decision record and first applied in Revision 6; Phase 5.17A owner decisions B19 to B25 are recorded in the Phase 5.17A owner-decision record and first applied in Revision 7. B7 to B9 were first applied in Revision 3 and persist in every later revision; B10 to B12 were first applied in Revision 4 and persist in every later revision; B13 to B18 were first applied in Revision 6 and persist in every later revision; B19 to B25 are first applied in Revision 7 and persist in every later revision. Each decision persists in every subsequent revision. Historical decisions and audit entries are not retroactively changed. Those records are test fixtures and contain no real signature, approval or legal opinion. Phase 5.18 owner decisions CF-01 and CF-02 are recorded in the Phase 5.18 owner-decision record and first applied in Revision 8. CF-01 and CF-02 were first applied in Revision 8 and persist in every later revision.
+Changes require a written change request and an explicit written variation and may not alter the fixed Blueprint, total value, payment schedule, acceptance procedure, individual story acceptance, delivery schedule, final acceptance review, third-party cost treatment, hypercare, warranty, liability caps, retention, Severity 1 classification, order of precedence, or pro-rata rule without explicit agreement. Synthetic owner decisions B7 to B9 are recorded as a synthetic written variation under Clause 7 in SYN-COMMERCIAL-VARIATION-01; Phase 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A owner-decision record and first applied in Revision 5; Phase 5.16A owner decisions B13 to B18 are recorded in the Phase 5.16A owner-decision record and first applied in Revision 6; Phase 5.17A owner decisions B19 to B25 are recorded in the Phase 5.17A owner-decision record and first applied in Revision 7. B7 to B9 were first applied in Revision 3 and persist in every later revision; B10 to B12 were first applied in Revision 5 and persist in every later revision; B13 to B18 were first applied in Revision 6 and persist in every later revision; B19 to B25 are first applied in Revision 7 and persist in every later revision. Each decision persists in every subsequent revision. Historical decisions and audit entries are not retroactively changed. Those records are test fixtures and contain no real signature, approval or legal opinion. Phase 5.18 owner decisions CF-01 and CF-02 are recorded in the Phase 5.18 owner-decision record and first applied in Revision 8. CF-01 and CF-02 were first applied in Revision 8 and persist in every later revision.  Phase 5.20A owner decisions OD-2 and OD-3 are recorded in the Phase 5.20A owner-decision record and first applied in Revision 9. B28 is separately recorded as the source of the transferred B10 to B12 history correction: B10 to B12 were first applied in Revision 5 and that correction is applied in Revision 9; CF-01 and CF-02 remain first applied in Revision 8 and persist in every later revision. The Revision 9 changes to Clauses 4 and 15 are limited to Clauses 4.1, 4.3, 4.4 and 15.1 to 15.5 and the corresponding termination, payment_terms, payment_trigger_rule and Schedule 2 fields. Historical decisions and audit entries are not retroactively changed.
```

### Other changed fields

- `/assumptions_and_dependencies`
  - old: `{'length': 29}`
  - new: `{'length': 32}`
- `/change_control`
  - old: `Changes require a written change request and an explicit written variation and may not alter the fixed Blueprint, total value, payment schedule, acceptance procedure, individual story acceptance, delivery schedule, final acceptance review, third-party cost treatment, hypercare, warranty, liability c …`
  - new: `Changes require a written change request and an explicit written variation and may not alter the fixed Blueprint, total value, payment schedule, acceptance procedure, individual story acceptance, delivery schedule, final acceptance review, third-party cost treatment, hypercare, warranty, liability c …`
- `/compliance_notes`
  - old: `{'length': 12}`
  - new: `{'length': 13}`
- `/executive_summary`
  - old: `SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL. This Statement of Work sets out the terms on which SYNTHETIC TEST VENDOR — SOWSprint Demo (the Supplier) delivers to SYNTHETIC TEST CUSTOMER GmbH — NOT A REAL CUSTOMER (the Customer) a synthetic customer-operations case-managemen …`
  - new: `SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL. This Statement of Work sets out the terms on which SYNTHETIC TEST VENDOR — SOWSprint Demo (the Supplier) delivers to SYNTHETIC TEST CUSTOMER GmbH — NOT A REAL CUSTOMER (the Customer) a synthetic customer-operations case-managemen …`
- `/generated_at`
  - old: `2026-12-28T09:00:00Z`
  - new: `2026-12-29T16:00:00Z`
- `/revision`
  - old: `7`
  - new: `8`
- `/revision_index`
  - old: `7`
  - new: `8`
- `/revision_label`
  - old: `Revision 8`
  - new: `Revision 9`
- `/revision_number`
  - old: `8`
  - new: `9`
- `/schedules[1]/payment_terms`
  - old: `Each payment is invoiced after its objective trigger is satisfied. Payment remains due within 30 calendar days following receipt of a valid invoice. Amounts are fixed and exclusive of any synthetic tax placeholder. …`
  - new: `Each ordinary scheduled payment is invoiced after its objective trigger is satisfied. On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that purpose; a valid final reconciliation additional invoice is payable within 30 calen …`
- `/schedules[1]/payment_trigger_rule`
  - old: `Only the six triggers above release payment. P1 is earned only under Clause 4.2(a) and is not a milestone payment. P2, P3, P4 and P5 reference only M1, M2, M3 and M4 respectively, with deemed acceptance under Clause 5 available for each. P6 is released only on Final Acceptance and complete acceptanc …`
  - new: `Only the six triggers P1 to P6 govern ordinary scheduled payments. P1 is earned only under Clause 4.2(a) and is not a milestone payment. P2, P3, P4 and P5 reference only M1, M2, M3 and M4 respectively, with deemed acceptance under Clause 5 available for each. P6 is released only on Final Acceptance  …`
- `/schedules[1]/pro_rata_rule`
  - old: `The Customer may terminate for convenience on 30 days' written notice. For the in-flight milestone, the Supplier invoices the milestone fee multiplied by story points accepted in writing by the Customer divided by the milestone's total story points; deemed acceptance for sequencing does not count as …`
  - new: `The Customer may terminate for convenience on 30 days' written notice. For the in-flight milestone, the Supplier invoices the milestone fee multiplied by story points accepted in writing by the Customer divided by the milestone's total story points; deemed acceptance for sequencing does not count as …`
- `/schedules[1]/revision_traceability/current_revision_index`
  - old: `7`
  - new: `8`
- `/schedules[1]/revision_traceability/current_revision_label`
  - old: `Revision 8`
  - new: `Revision 9`
- `/schedules[1]/revision_traceability/current_revision_number`
  - old: `8`
  - new: `9`
- `/schedules[1]/revision_traceability/decision_application_history[0]/persists_through`
  - old: `Revision 8 and every later revision`
  - new: `Revision 9 and every later revision`
- `/schedules[1]/revision_traceability/decision_application_history[1]/first_applied_revision`
  - old: `Revision 4`
  - new: `Revision 5`
- `/schedules[1]/revision_traceability/decision_application_history[1]/persists_through`
  - old: `Revision 8 and every later revision`
  - new: `Revision 9 and every later revision`
- `/schedules[1]/revision_traceability/decision_application_history[2]/persists_through`
  - old: `Revision 8 and every later revision`
  - new: `Revision 9 and every later revision`
- `/schedules[1]/revision_traceability/decision_application_history[3]/persists_through`
  - old: `Revision 8 and every later revision`
  - new: `Revision 9 and every later revision`
- `/schedules[1]/revision_traceability/decision_application_history[4]/persists_through`
  - old: `Revision 8 and every later revision`
  - new: `Revision 9 and every later revision`
- `/schedules[1]/revision_traceability/revision_9_applications_note`
  - old: `None`
  - new: `B28 separately records the B10 to B12 Revision 5 history correction applied in Revision 9 (source: Phase 5.19 correction addendum; corrected intermediate c64efa0b59f360b724bc4b8acaf1d2b1e926a024cf38a02c099369dcd5f71023); OD-2 and OD-3 were first applied in Revision 9. CF-01 and CF-02 remain first applied in Revision 8.`
- `/schedules[1]/revision_traceability/revision_9_b28_transfer`
  - old: `None`
  - new: `{'finding_id': 'B28', 'source': 'Phase 5.19 correction addendum', 'applied_in': 'Revision 9', 'b10_b12_first_applied_revision': 'Revision 5', 'corrected_intermediate_document_sha256': 'c64efa0b59f360b724bc4b8acaf1d2b1e926a024cf38a02c099369dcd5f71023'}`
- `/schedules[1]/revision_traceability/revision_9_owner_decisions`
  - old: `None`
  - new: `{'OD-2': 'first applied in Revision 9', 'OD-3': 'first applied in Revision 9'}`
- `/schedules[1]/termination_reconciliation/additional_invoice_payment_days_after_receipt`
  - old: `None`
  - new: `30`
- `/schedules[1]/termination_reconciliation/cure_period`
  - old: `None …`
  - new: `{'clause': '15.1', 'calendar_days': 30, 'start_basis': 'calendar day following documented receipt of a written notice identifying the material breach and the required remedy', 'receipt_day_excluded': True, 'expiry_time': '00:00 Europe/Berlin on the day immediately following day 30', 'separate_writte …`
- `/schedules[1]/termination_reconciliation/final_reconciliation_creates_no_seventh_payment`
  - old: `None`
  - new: `True`
- `/schedules[1]/termination_reconciliation/final_reconciliation_deems_no_milestone_accepted`
  - old: `None`
  - new: `True`
- `/schedules[1]/termination_reconciliation/final_reconciliation_does_not_accelerate_p6`
  - old: `None`
  - new: `True`
- `/schedules[1]/termination_reconciliation/final_reconciliation_prevails_solely_for_termination_for_convenience`
  - old: `None`
  - new: `True`
- `/schedules[1]/termination_reconciliation/governs_ordinary_scheduled_payments_only`
  - old: `None`
  - new: `True`
- `/schedules[1]/termination_reconciliation/p6_requires_m4_accepted`
  - old: `None`
  - new: `True`
- `/schedules[1]/termination_reconciliation/positive_balance_may_be_invoiced_regardless_of_milestone_trigger`
  - old: `None`
  - new: `True`
- `/schedules[1]/termination_reconciliation/pro_rata_counts_written_accepted_story_points_only`
  - old: `None`
  - new: `True`
- `/schedules[1]/termination_reconciliation/termination_for_convenience_exception`
  - old: `None`
  - new: `On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that purpose. A positive final reconciliation balance may be invoiced regardless of whether an unfinished milestone's scheduled payment trigger has been reached; the reconciliation creates no seventh scheduled payment, does not deem an unfinished milestone accepted and does not accelerate P6.`
- `/schedules[1]/termination_reconciliation/third_party_costs_included_once_at_actual_cost`
  - old: `None`
  - new: `True`
- `/schedules[1]/third_party_costs/included_once_at_actual_cost`
  - old: `None`
  - new: `True`
- `/schedules[1]/third_party_costs/not_a_seventh_scheduled_payment`
  - old: `None`
  - new: `True`
- `/schedules[1]/third_party_costs/part_of_final_reconciliation_on_termination_for_convenience`
  - old: `None`
  - new: `True`
- `/schedules[1]/variation_decision_ids`
  - old: `{'length': 21}`
  - new: `{'length': 23}`
- `/termination`
  - old: `Terminate for material breach after a 30-day cure, or for convenience on 30 days' notice. Earned amounts include P1 of USD 48,000 only after kick-off and initial Blueprint recording (no separate offline demonstration), fully accepted milestones, the pro-rata share of the in-flight milestone counting …`
  - new: `Termination for material breach is available only in accordance with Clause 15.1. The 30-calendar-day cure period starts on the calendar day following documented receipt by the breaching party of a written notice identifying the material breach and the required remedy. The day of receipt is excluded …`

## PDF text diff

```diff
--- revision-8
+++ revision-9
@@ -30,7 +30,7 @@
 and deadlines shall be calculated using the Europe/Berlin time zone.
 Technical Blueprint: SOWB-BLUEPRINT-001 version 1.4.0 SHA-256
 02de7ade8a5bc250c18bba5dc72cf9267f540e6fc8ac1ee3771765500f5b3478
-SCENARIO B — REVISION 8 CANDIDATE — TEST ONLY — NOT AUDITED — NOT APPROVED —
+SCENARIO B — REVISION 9 CANDIDATE — TEST ONLY — NOT AUDITED — NOT APPROVED —
 NOT PUBLISHED
 Executive summary
 SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL. This Statement of
@@ -51,13 +51,20 @@
 the final payment. - Liability: a fixed general aggregate cap of USD 480,000 and one combined increased
 aggregate cap of USD 960,000 for data-protection, IP and confidentiality breaches; total limited liability across
 all categories does not exceed USD 960,000, the same damage is counted once and the caps are not additive.
-- Termination: pro-rata termination for convenience, with P1 earned only after kick-off and initial Blueprint
-recording (no separate offline demonstration); the Supplier delivers the final reconciliation within ten (10)
-Business Days following the effective date of termination for convenience, and any overpayment is refunded
-within thirty (30) calendar days following the earlier of delivery of the reconciliation statement or expiry of that
-ten-Business-Day period; Documented non-refundable third-party costs at actual cost. They are recovered
-once, without double recovery, and count within the USD 480,000 maximum aggregate earned amount. - Law
-and venue: German law and Berlin jurisdiction. Every confirmation (CONF-B-DPO, CONF-B-COMPLIANCE,
+- Termination: material-breach termination requires the Clause 15.1 30-calendar-day cure procedure, and
+termination for convenience is on 30 days' written notice. On termination for convenience, Clauses 15.3 to 15.6
+govern the final reconciliation and prevail solely for that purpose: a positive final reconciliation balance may be
+invoiced regardless of whether an unfinished milestone's scheduled payment trigger was reached, the pro-rata
+share counts only story points accepted in writing by the Customer. Documented non-refundable third-party
+costs at actual cost. These costs are included once, and the reconciliation creates no seventh scheduled
+payment, does not deem an unfinished milestone accepted and does not accelerate P6. P1 is earned only after
+kick-off and initial Blueprint recording (no separate offline demonstration); the Supplier delivers the final
+reconciliation within ten (10) Business Days following the effective date of termination for convenience, and any
+overpayment is refunded within thirty (30) calendar days following the earlier of delivery of the reconciliation
+statement or expiry of that ten-Business-Day period; Documented non-refundable third-party costs at actual
+cost. These costs are recovered once, without double recovery, and count within the USD 480,000 maximum
+aggregate earned amount. A valid additional invoice is payable within 30 calendar days after receipt. - Law and
+venue: German law and Berlin jurisdiction. Every confirmation (CONF-B-DPO, CONF-B-COMPLIANCE,
 CONF-B-WORKS-COUNCIL, CONF-B-LIABILITY-CAP, CONF-B-LEGAL-REVIEW) is a synthetic test fixture.
 None is a real legal opinion or approval. Acceptance safeguards: SOWB-10, SOWB-11 and SOWB-12 are
 individually accepted before the SOWB-13 pack with a five-Business-Day review, ten-Business-Day correction,
@@ -81,11 +88,24 @@
 and every external write; Every SOWB-9 integration check uses only local synthetic data and simulation of
 integrations. No external call of any kind, including any read-only external call, and no external write, is
 permitted. Zero external calls and zero external writes apply to all validation, acceptance-pack and dry-run
-activities.
+activities. Revision 9 owner decisions: OD-2 confirms that the six payment triggers in Clause 4.2 govern
+ordinary scheduled payments and that, on termination for convenience under Clause 15.2, Clauses 15.3–15.6
+govern the final reconciliation and prevail solely for that purpose; a positive final reconciliation balance may be
+invoiced regardless of whether an unfinished milestone's scheduled payment trigger was reached, the pro-rata
+share counts only story points accepted in writing by the Customer. Documented non-refundable third-party
+costs at actual cost. These costs are included once, and the reconciliation creates no seventh scheduled
+payment, does not deem an unfinished milestone accepted and does not accelerate P6. OD-3 defines the
+Clause 15.1 cure period: The 30-calendar-day cure period starts on the calendar day following documented
+receipt by the breaching party of a written notice identifying the material breach and the required remedy. The
+day of receipt is excluded. The cure period expires at 00:00 Europe/Berlin on the day immediately following
+
+SOWSprint.ai — generated Statement of Work
+Page 3
+day 30. Only if the breach remains uncured at expiry may the non-breaching party terminate by a separate
+written notice. Expiry does not automatically terminate the SOW. Clause 15.2 remains unchanged. B28
+separately records the B10 to B12 history correction: B10 to B12 were first applied in Revision 5 and this
+correction is applied in Revision 9; CF-01 and CF-02 remain first applied in Revision 8.
 Clauses
-
-SOWSprint.ai — generated Statement of Work
-Page 3
 1. Parties and Synthetic Fixture Notice
 1.1 Parties. This Statement of Work (SOW) is made between: (a) SYNTHETIC TEST CUSTOMER GmbH —
 NOT A REAL CUSTOMER (the "Customer"); and (b) SYNTHETIC TEST VENDOR — SOWSprint Demo (the
@@ -107,6 +127,9 @@
 corresponding local time on the next Business Day; the 4-hour Severity 1 response remains continuous.
 Calendar-day periods are unchanged.
 Evidence: SYN-LEGAL-REVIEW-01-C1, SYN-COMPLIANCE-01-C1
+
+SOWSprint.ai — generated Statement of Work
+Page 4
 2. Scope and Deliverables
 2.1 Platform. The Supplier delivers the synthetic case-management platform described in the fixed Blueprint
 SOWB-BLUEPRINT-001 version 1.4.0 and in Schedule 1 (Delivery Blueprint). 2.2 Deliverables. The Supplier
@@ -133,7 +156,7 @@
 Evidence: SYN-GOVERNANCE-01-C1, SYN-COMPLIANCE-01-C1
 
 SOWSprint.ai — generated Statement of Work
-Page 4
+Page 5
 3. Delivery Governance and Milestones
 3.1 Milestones. The engagement is organised into exactly four milestones, M1 to M4, exactly as defined in the
 fixed Blueprint SOWB-BLUEPRINT-001 version 1.4.0. There is no M5 or later milestone. The milestones follow
@@ -186,46 +209,58 @@
 Evidence: SYN-GOVERNANCE-01-C1
 
 SOWSprint.ai — generated Statement of Work
-Page 5
+Page 6
 4. Fees, Payment Schedule and Currency
 4.1 Fixed fee. The total fixed fee is USD 480,000, payable in USD. No other fee applies. Documented
 non-refundable third-party costs at actual cost. They are reimbursable on a termination for convenience under
 Clause 15, are recovered once without double recovery and count toward the USD 480,000 maximum
-aggregate earned amount. 4.2 Payment schedule. The fixed fee is paid in six payments, totalling 100% (USD
-480,000): (a) P1 — 10% (USD 48,000). Trigger: P1 of USD 48,000 is earned upon completion of both the
-project kick-off and the recording of the initial agreed Blueprint version. No separate offline demonstration is
-required. P1 is a standalone mobilisation fee and becomes fully earned and non-refundable solely due to early
-termination once both conditions are met. (b) P2 — 15% (USD 72,000). Trigger: M1 acceptance certificate
-issued under clause 5, or M1 deemed acceptance under clause 5. (c) P3 — 20% (USD 96,000). Trigger: M2
-acceptance certificate issued under clause 5, or M2 deemed acceptance under clause 5. (d) P4 — 20% (USD
-96,000). Trigger: M3 acceptance certificate issued under clause 5, or M3 deemed acceptance under clause 5.
-(e) P5 — 20% (USD 96,000). Trigger: M4 acceptance certificate issued under clause 5, or M4 deemed
-acceptance under clause 5. (f) P6 — 15% (USD 72,000). Trigger: P6 becomes eligible for invoicing
+aggregate earned amount. On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the
+final reconciliation and prevail solely for that purpose; they may invoice a positive final reconciliation balance
+regardless of whether an unfinished milestone's scheduled payment trigger has been reached, without creating
+a seventh scheduled payment, deeming an unfinished milestone accepted or accelerating P6. 4.2 Payment
+schedule. The fixed fee is paid in six payments, totalling 100% (USD 480,000): (a) P1 — 10% (USD 48,000).
+Trigger: P1 of USD 48,000 is earned upon completion of both the project kick-off and the recording of the initial
+agreed Blueprint version. No separate offline demonstration is required. P1 is a standalone mobilisation fee
+and becomes fully earned and non-refundable solely due to early termination once both conditions are met. (b)
+P2 — 15% (USD 72,000). Trigger: M1 acceptance certificate issued under clause 5, or M1 deemed
+acceptance under clause 5. (c) P3 — 20% (USD 96,000). Trigger: M2 acceptance certificate issued under
+clause 5, or M2 deemed acceptance under clause 5. (d) P4 — 20% (USD 96,000). Trigger: M3 acceptance
+certificate issued under clause 5, or M3 deemed acceptance under clause 5. (e) P5 — 20% (USD 96,000).
+Trigger: M4 acceptance certificate issued under clause 5, or M4 deemed acceptance under clause 5. (f) P6 —
+15% (USD 72,000). Trigger: P6 becomes eligible for invoicing immediately upon Final Acceptance, whether by
+an express Final Acceptance Certificate issued before the review deadline or by deemed acceptance upon
+expiry of the applicable review period. In all cases, M4 acceptance and complete Final Acceptance Pack
+delivery are mandatory prerequisites. Payment remains due within 30 calendar days following receipt of a valid
+invoice. 4.3 Invoicing and payment terms. Each ordinary scheduled payment is invoiced after its objective
+trigger is satisfied. On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final
+reconciliation and prevail solely for that purpose; a valid final reconciliation additional invoice is payable within
+30 calendar days after receipt. Payment of each ordinary scheduled payment remains due within 30 calendar
+days following receipt of a valid invoice. Amounts are fixed and exclusive of any synthetic tax placeholder. 4.4
+Permitted triggers. The six payment triggers P1 to P6 above govern ordinary scheduled payments. P1 is
+earned only under Clause 4.2(a) and is not a milestone payment. P2, P3, P4 and P5 reference only M1, M2,
+M3 and M4 respectively, with deemed acceptance under Clause 5 available for each. P6 is released only on
+Final Acceptance and complete acceptance-pack handover under Clause 5: P6 becomes eligible for invoicing
 immediately upon Final Acceptance, whether by an express Final Acceptance Certificate issued before the
 review deadline or by deemed acceptance upon expiry of the applicable review period. In all cases, M4
 acceptance and complete Final Acceptance Pack delivery are mandatory prerequisites. Payment remains due
-within 30 calendar days following receipt of a valid invoice. 4.3 Invoicing and payment terms. Each payment is
-invoiced after its objective trigger is satisfied. Payment remains due within 30 calendar days following receipt of
-a valid invoice. Amounts are fixed and exclusive of any synthetic tax placeholder. 4.4 Permitted triggers. Only
-the six triggers above release payment. P1 is earned only under Clause 4.2(a) and is not a milestone payment.
-P2, P3, P4 and P5 reference only M1, M2, M3 and M4 respectively, with deemed acceptance under Clause 5
-available for each. P6 is released only on Final Acceptance and complete acceptance-pack handover under
-Clause 5: P6 becomes eligible for invoicing immediately upon Final Acceptance, whether by an express Final
-Acceptance Certificate issued before the review deadline or by deemed acceptance upon expiry of the
-applicable review period. In all cases, M4 acceptance and complete Final Acceptance Pack delivery are
-mandatory prerequisites. Payment remains due within 30 calendar days following receipt of a valid invoice. No
-other trigger releases payment, and M5 or any later milestone is not part of the approved Blueprint. 4.5 Final
-payment. P6 becomes eligible for invoicing immediately upon Final Acceptance, whether by an express Final
-Acceptance Certificate issued before the review deadline or by deemed acceptance upon expiry of the
-applicable review period. In all cases, M4 acceptance and complete Final Acceptance Pack delivery are
-mandatory prerequisites. Payment remains due within 30 calendar days following receipt of a valid invoice.
-Final Acceptance also starts the 30-calendar-day hypercare and the 90-calendar-day warranty. It does not
-require any separate warranty-start event. Hypercare service-level results are not a condition of it. 4.6
-Synthetic status. No real invoice or real payment is issued under this synthetic fixture.
+within 30 calendar days following receipt of a valid invoice. On termination for convenience under Clause 15.2,
+Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that purpose. A positive final
+reconciliation balance may be invoiced regardless of whether an unfinished milestone's scheduled payment
+trigger has been reached; that procedure creates no seventh scheduled payment, does not deem an
+unfinished milestone accepted and does not accelerate P6, and retains the P1 and P6 conditions, the Credit
+Note, overpayment refund and USD 480,000 aggregate limits. M5 or any later milestone is not part of the
+approved Blueprint. 4.5 Final payment. P6 becomes eligible for invoicing immediately upon Final Acceptance,
+whether by an express Final Acceptance Certificate issued before the review deadline or by deemed
+acceptance upon expiry of the applicable review period. In all cases, M4 acceptance and complete Final
+Acceptance Pack delivery are mandatory prerequisites. Payment remains due within 30 calendar days
+following receipt of a valid invoice. Final Acceptance also starts the 30-calendar-day hypercare and the
+90-calendar-day warranty. It does not require any separate warranty-start event. Hypercare service-level
+results are not a condition of it. 4.6 Synthetic status. No real invoice or real payment is issued under this
+synthetic fixture.
 Evidence: SYN-COMMERCIAL-01-C1, SYN-PAYMENTS-01-C1, SYN-PAYMENTS-01-C2
 
 SOWSprint.ai — generated Statement of Work
-Page 6
+Page 7
 5. Acceptance and Final Acceptance
 5.1 Acceptance pack. For each milestone, the Supplier submits a complete acceptance pack. The pack
 contains: (a) the deliverables; (b) the test results; (c) the open risks; (d) the synthetic confirmations; (e) the
@@ -279,7 +314,7 @@
 mandatory requirement. Each repeated rejection must describe the violation and cite the applicable criterion.
 
 SOWSprint.ai — generated Statement of Work
-Page 7
+Page 8
 Re-review must not introduce new requirements outside the agreed scope. The review, correction, re-review
 and escalation periods remain unchanged. 5.5 Final Acceptance. Final Acceptance occurs only after both: (a)
 M4 acceptance, including deemed acceptance; and (b) delivery of the complete Final Acceptance Pack. It
@@ -323,7 +358,7 @@
 SYN-SLA-HYPERCARE-01-C1, SYN-PAYMENTS-01-C2
 
 SOWSprint.ai — generated Statement of Work
-Page 8
+Page 9
 6. Service Levels and Hypercare
 6.1 Hypercare period. Hypercare starts on Final Acceptance and lasts 30 calendar days. A controlled synthetic
 simulation under Clause 5.1 does not start the Hypercare period. 6.2 Service levels. During hypercare the test
@@ -347,17 +382,26 @@
 classification, order of precedence, or pro-rata rule without explicit agreement. Synthetic owner decisions B7 to
 B9 are recorded as a synthetic written variation under Clause 7 in SYN-COMMERCIAL-VARIATION-01; Phase
 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A owner-decision record and first applied in
-Revision 4; Phase 5.16A owner decisions B13 to B18 are recorded in the Phase 5.16A owner-decision record
+Revision 5; Phase 5.16A owner decisions B13 to B18 are recorded in the Phase 5.16A owner-decision record
 and first applied in Revision 6; Phase 5.17A owner decisions B19 to B25 are recorded in the Phase 5.17A
 owner-decision record and first applied in Revision 7. B7 to B9 were first applied in Revision 3 and persist in
-every later revision; B10 to B12 were first applied in Revision 4 and persist in every later revision; B13 to B18
+every later revision; B10 to B12 were first applied in Revision 5 and persist in every later revision; B13 to B18
 were first applied in Revision 6 and persist in every later revision; B19 to B25 are first applied in Revision 7 and
 persist in every later revision. Each decision persists in every subsequent revision. Historical decisions and
 audit entries are not retroactively changed. Those records are test fixtures and contain no real signature,
 approval or legal opinion. Phase 5.18 owner decisions CF-01 and CF-02 are recorded in the Phase 5.18
 owner-decision record and first applied in Revision 8. CF-01 and CF-02 were first applied in Revision 8 and
-persist in every later revision.
+persist in every later revision. Phase 5.20A owner decisions OD-2 and OD-3 are recorded in the Phase 5.20A
+owner-decision record and first applied in Revision 9. B28 is separately recorded as the source of the
+transferred B10 to B12 history correction: B10 to B12 were first applied in Revision 5 and that correction is
+applied in Revision 9; CF-01 and CF-02 remain first applied in Revision 8 and persist in every later revision.
+The Revision 9 changes to Clauses 4 and 15 are limited to Clauses 4.1, 4.3, 4.4 and 15.1 to 15.5 and the
+corresponding termination, payment_terms, payment_trigger_rule and Schedule 2 fields. Historical decisions
+and audit entries are not retroactively changed.
 Evidence: SYN-COMMERCIAL-01-C2, SYN-GOVERNANCE-01-C2, SYN-COMMERCIAL-VARIATION-01-C4
+
+SOWSprint.ai — generated Statement of Work
+Page 10
 8. Warranty
 8.1 Warranty. The Supplier warrants, for 90 calendar days from Final Acceptance, that the delivered synthetic
 platform conforms to the fixed Blueprint and to this SOW. 8.2 Start of the warranty. The warranty period starts
@@ -367,9 +411,6 @@
 The warranty is separate from the limitation of liability in Clause 9. Remediation work under this Clause does
 not reduce the USD 480,000 cap.
 Evidence: SYN-WARRANTY-01-C1, SYN-WARRANTY-01-C2
-
-SOWSprint.ai — generated Statement of Work
-Page 9
 9. Limitation of Liability
 9.1 General cap. Each Party's general aggregate liability under or in connection with this SOW is capped at the
 fixed amount of USD 480,000. The amount is fixed and independent of payments made. 9.2 Increased
@@ -407,6 +448,9 @@
 unlawful, the affected processing stops immediately and an audit event records the stop. 10.7 No transfers. No
 transfer of personal data outside the EU is in scope.
 Evidence: SYN-DPO-01-C1, SYN-DPO-01-C2, SYN-COMPLIANCE-01-C1, SYN-COMMERCIAL-VARIATION-01-C3
+
+SOWSprint.ai — generated Statement of Work
+Page 11
 11. Works Council Consultation
 11.1 Consultation assumed. The synthetic fact pattern assumes consultation under section 87(1)(6) of the
 German Works Council Constitution Act (BetrVG) before the synthetic go-live. This is a Customer dependency
@@ -416,9 +460,6 @@
 ensures that the record: (a) carries the synthetic marker; (b) makes no claim of real approval; and (c) has its
 version and every change audited.
 Evidence: SYN-WORKS-COUNCIL-01-C1, SYN-WORKS-COUNCIL-01-C2
-
-SOWSprint.ai — generated Statement of Work
-Page 10
 12. Compliance Lead and Evidence
 12.1 Compliance checks. The Synthetic Compliance Lead checks that: (a) every output is labelled TEST
 ONLY; (b) audit events exist; and (c) no production data is used. 12.2 Evidence review. Before Final
@@ -446,39 +487,48 @@
 Evidence: SYN-IP-01-C1, SYN-IP-01-C2
 
 SOWSprint.ai — generated Statement of Work
-Page 11
+Page 12
 15. Termination and Pro-Rata
-15.1 Termination for material breach. Either Party may terminate this SOW for material breach by written notice
-after a 30-day cure period. 15.2 Termination for convenience. The Customer may terminate for convenience on
-30 days' written notice. 15.3 Earned amounts on termination for convenience. The total earned amount is the
-sum, without double counting, of: (a) P1 of USD 48,000 if, before the termination takes effect, the project
-kick-off has been held and the initial version of the agreed Blueprint has been recorded. P1 is a standalone
-mobilisation fee and, once both conditions are met, is fully earned and non-refundable solely due to early
-termination; no separate offline demonstration is required; (b) the value of milestones fully accepted before
-termination; (c) the pro-rata value of the unfinished milestone under Clause 15.4; (d) P6 only if Final
-Acceptance has occurred and the acceptance-pack transfer conditions were satisfied before termination; and
-(e) Documented non-refundable third-party costs at actual cost. Third-party costs are recovered once, without
-double recovery, and count toward the USD 480,000 maximum aggregate earned amount. The maximum
-aggregate earned amount is USD 480,000. The invoice cap applies to aggregate Net Invoiced after valid Credit
-Notes: Net Invoiced = Total Invoices − Valid Credit Notes; Maximum Net Invoiced = USD 480,000; Additional
-Invoice = max(0, Earned Amount − Net Invoiced). An additional invoice cannot cause the Net Invoiced cap to
-be breached. A Credit Note must be documented, linked to the corrected accruals and applied only once;
-credits and refunds are not double-counted. 15.4 Pro-rata calculation. The pro-rata share equals the in-flight
-milestone fee multiplied by its story points accepted by the Customer in writing, divided by that milestone's total
-story points: M1 is USD 72,000 with 13 points; M2 is USD 96,000 with 18 points; M3 is USD 96,000 with 21
-points; M4 is USD 96,000 with 21 points. Deemed acceptance for sequencing under Clause 5.1A is not written
-acceptance and does not count. 15.5 Final reconciliation. The Supplier shall prepare and deliver the final
-reconciliation statement to the Customer within ten (10) Business Days following the effective date of
-termination for convenience. Any actual overpayment shall be refunded within thirty (30) calendar days
-following the earlier of the delivery of the final reconciliation statement or the expiry of that ten-Business-Day
-period. A late delivery of the final reconciliation statement does not extend this refund period. The final
-reconciliation statement tracks earned, invoiced, credited, paid and refunded amounts separately. If earned
-exceeds Net Invoiced, the Supplier issues an additional invoice for the difference (Additional Invoice = max(0,
-Earned Amount − Net Invoiced)). If they are equal, no invoice is issued. If Net Invoiced exceeds earned, the
-Supplier issues a Credit Note for the difference; the Credit Note reduces unpaid debt. No credit or overpayment
-is carried forward to any future project. The reconciliation deadline is 17:00 Europe/Berlin on the last Business
-Day. 15.6 Earned milestone values are not reopened, but the final reconciliation and Credit Note rule apply.
-Schedule 2 states the same structured commercial position.
+15.1 Termination for material breach. Either Party may terminate this SOW for material breach only as follows.
+The 30-calendar-day cure period starts on the calendar day following documented receipt by the breaching
+party of a written notice identifying the material breach and the required remedy. The day of receipt is
+excluded. The cure period expires at 00:00 Europe/Berlin on the day immediately following day 30. Only if the
+breach remains uncured at expiry may the non-breaching party terminate by a separate written notice. Expiry
+does not automatically terminate the SOW. Clause 15.2 remains unchanged. 15.2 Termination for
+convenience. The Customer may terminate for convenience on 30 days' written notice. 15.3 Earned amounts
+on termination for convenience. The total earned amount is the sum, without double counting, of: (a) P1 of USD
+48,000 if, before the termination takes effect, the project kick-off has been held and the initial version of the
+agreed Blueprint has been recorded. P1 is a standalone mobilisation fee and, once both conditions are met, is
+fully earned and non-refundable solely due to early termination; no separate offline demonstration is required;
+(b) the value of milestones fully accepted before termination; (c) the pro-rata value of the unfinished milestone
+under Clause 15.4; (d) P6 only if Final Acceptance has occurred and the acceptance-pack transfer conditions
+were satisfied before termination; and (e) Documented non-refundable third-party costs at actual cost.
+Third-party costs are recovered once, without double recovery, and count toward the USD 480,000 maximum
+aggregate earned amount. The maximum aggregate earned amount is USD 480,000. The invoice cap applies
+to aggregate Net Invoiced after valid Credit Notes: Net Invoiced = Total Invoices − Valid Credit Notes;
+Maximum Net Invoiced = USD 480,000; Additional Invoice = max(0, Earned Amount − Net Invoiced). An
+additional invoice cannot cause the Net Invoiced cap to be breached. A Credit Note must be documented,
+linked to the corrected accruals and applied only once; credits and refunds are not double-counted. Clauses
+15.3 to 15.6 apply on a termination for convenience, govern that final reconciliation and prevail solely for that
+purpose. They do not alter the six scheduled payment triggers for ordinary payments, create no seventh
+scheduled payment, do not deem an unfinished milestone accepted and do not accelerate P6. 15.4 Pro-rata
+calculation. The pro-rata share equals the in-flight milestone fee multiplied by its story points accepted by the
+Customer in writing, divided by that milestone's total story points: M1 is USD 72,000 with 13 points; M2 is USD
+96,000 with 18 points; M3 is USD 96,000 with 21 points; M4 is USD 96,000 with 21 points. Deemed
+acceptance for sequencing under Clause 5.1A is not written acceptance and does not count. 15.5 Final
+reconciliation. The Supplier shall prepare and deliver the final reconciliation statement to the Customer within
+ten (10) Business Days following the effective date of termination for convenience. Any actual overpayment
+shall be refunded within thirty (30) calendar days following the earlier of the delivery of the final reconciliation
+statement or the expiry of that ten-Business-Day period. A late delivery of the final reconciliation statement
+does not extend this refund period. The final reconciliation statement tracks earned, invoiced, credited, paid
+and refunded amounts separately. If earned exceeds Net Invoiced, the Supplier issues an additional invoice for
+the difference (Additional Invoice = max(0, Earned Amount − Net Invoiced)). A positive final reconciliation
+balance may be invoiced regardless of whether the unfinished milestone's scheduled payment trigger has been
+reached. A valid additional invoice is payable within 30 calendar days after receipt. If they are equal, no invoice
+is issued. If Net Invoiced exceeds earned, the Supplier issues a Credit Note for the difference; the Credit Note
+reduces unpaid debt. No credit or overpayment is carried forward to any future project. The reconciliation
+deadline is 17:00 Europe/Berlin on the last Business Day. 15.6 Earned milestone values are not reopened, but
+the final reconciliation and Credit Note rule apply. Schedule 2 states the same structured commercial position.
 Evidence: SYN-TERMINATION-01-C1, SYN-TERMINATION-01-C2, SYN-COMMERCIAL-VARIATION-01-C2
 16. Governing Law and Jurisdiction
 16.1 Governing law. This SOW is governed by the law of the Federal Republic of Germany, excluding: (a) the
@@ -486,10 +536,10 @@
 Jurisdiction. The exclusive place of jurisdiction is Berlin, Germany. 16.3 Synthetic status. This choice of law
 and jurisdiction is recorded as synthetic confirmation CONF-B-LEGAL-REVIEW, with a clearly marked
 synthetic-only status.
+
+SOWSprint.ai — generated Statement of Work
+Page 13
 Evidence: SYN-LEGAL-REVIEW-01-C1
-
-SOWSprint.ai — generated Statement of Work
-Page 12
 17. Order of Precedence and Entire Agreement
 17.1 Order of precedence. If the documents conflict, they apply in the following order: (a) the signature page;
 (b) Schedule 2 (Commercial Terms); (c) the substantive clauses of this Statement of Work; (d) Schedule 1
@@ -500,7 +550,7 @@
 Evidence: SYN-COMMERCIAL-01-C2, SYN-COMPLIANCE-01-C1, SYN-LEGAL-REVIEW-01-C1, SYN-COMMERCIAL-VARIATION-01-C3
 
 SOWSprint.ai — generated Statement of Work
-Page 13
+Page 14
 Payment schedule
  #
 Milestone
@@ -573,7 +623,7 @@
 ten-Business-Day Final Acceptance review period starts on the later of M4 acceptance and delivery of the
 
 SOWSprint.ai — generated Statement of Work
-Page 14
+Page 15
 complete Final Acceptance Pack. An isolated time simulation may verify retention-period expiry, mandatory
 deletion, temporary archiving and deletion-event logging without changing actual retention, deleting working
 data or creating Final Acceptance. Documented non-refundable third-party costs at actual cost. They are
@@ -596,6 +646,19 @@
 integration check uses only local synthetic data and simulation of integrations. No external call of any kind,
 including any read-only external call, and no external write, is permitted. Zero external calls and zero external
 writes apply to all validation, acceptance-pack and dry-run activities.
+ Revision 9 owner decisions OD-2 and OD-3 are applied: the six payment triggers P1 to P6 govern ordinary
+scheduled payments; on termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final
+reconciliation and prevail solely for that purpose; a positive final reconciliation balance may be invoiced
+regardless of whether an unfinished milestone's scheduled payment trigger has been reached; the pro-rata
+share counts only story points accepted in writing by the Customer. Documented non-refundable third-party
+costs at actual cost. These costs are included once. The reconciliation creates no seventh scheduled payment,
+does not deem an unfinished milestone accepted and does not accelerate P6; a valid additional invoice is
+payable within 30 calendar days after receipt. The 30-calendar-day cure period starts on the calendar day
+following documented receipt of a written breach notice identifying the material breach and required remedy,
+excludes the day of receipt and expires at 00:00 Europe/Berlin on the day immediately following day 30; only if
+the breach remains uncured may the non-breaching party terminate by a separate written notice, and expiry
+does not automatically terminate the SOW. B28 separately records the B10 to B12 Revision 5 history
+correction applied in Revision 9; CF-01 and CF-02 remain first applied in Revision 8.
 Assumptions and dependencies
  Delivery weeks 1–3, 4–7, 8–12 and 13–16 are sequential work weeks; M1 starts at the project kick-off; each
 next dependent milestone starts only after completion of the preceding milestone's work and acceptance of
@@ -607,6 +670,9 @@
 baselines.
  Customer dependency: the Customer provides the synthetic DPO consultation and completed DPIA
 (CONF-B-DPO) before the synthetic go-live in M4 (SOWB-13).
+
+SOWSprint.ai — generated Statement of Work
+Page 16
  Customer dependency: the Customer provides the synthetic Works Council consultation record
 (CONF-B-WORKS-COUNCIL) before the synthetic go-live in M4. The Customer is assumed to be the party
 responsible for that consultation.
@@ -619,9 +685,6 @@
  Hypercare availability of 99.0% is assumed to be measured on the test environment over the 30-calendar-day
 hypercare period.
  The clauses of this SOW are assumed to form the document executed through the signature page.
-
-SOWSprint.ai — generated Statement of Work
-Page 15
  No external call (including any read-only external call), no external write and no live credential are authorised
 for this SOW; any later live use is outside this SOW and requires separate owner authorisation and
 test-environment credentials. Every SOWB-9 integration check uses only local synthetic data and simulation of
@@ -651,8 +714,11 @@
 applied in Revision 7; the B22 revision fields are revision_index 6, revision_number 7 and revision_label
 'Revision 7'.
  B7 to B9 were first applied in Revision 3 and persist in every later revision; B10 to B12 were first applied in
-Revision 4 and persist in every later revision; B13 to B18 were first applied in Revision 6 and persist in every
+Revision 5 and persist in every later revision; B13 to B18 were first applied in Revision 6 and persist in every
 later revision; B19 to B25 are first applied in Revision 7 and persist in every later revision.
+
+SOWSprint.ai — generated Statement of Work
+Page 17
  P6 becomes eligible for invoicing immediately upon Final Acceptance, by express Final Acceptance
 Certificate before the review deadline or by deemed acceptance on expiry of the applicable review period; M4
 acceptance and complete Final Acceptance Pack delivery are mandatory prerequisites.
@@ -667,9 +733,6 @@
 re-review and escalation periods remain unchanged.
  TEST ONLY — This acceptance pack contains synthetic test evidence. As of its generation, no real customer
 approval, legal approval, external provisioning or Jira/Notion write has been performed under this synthetic
-
-SOWSprint.ai — generated Statement of Work
-Page 16
 scenario.
  The synthetic scenario demonstrates selected data-protection controls, including data minimisation,
 maintenance of synthetic processing records, retention-period simulation and deletion-event logging. These
@@ -691,6 +754,24 @@
  Every SOWB-9 integration check uses only local synthetic data and simulation of integrations. No external
 call of any kind, including any read-only external call, and no external write, is permitted. Zero external calls
 and zero external writes apply to all validation, acceptance-pack and dry-run activities.
+ Phase 5.20A owner decisions OD-2 and OD-3 are recorded in the Phase 5.20A owner-decision record and
+first applied in Revision 9. B28 is separately recorded as the source of the transferred B10 to B12 history
+correction; B10 to B12 were first applied in Revision 5 and that correction is applied in Revision 9. CF-01 and
+CF-02 remain first applied in Revision 8 and persist in every later revision.
+ On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final reconciliation and
+prevail solely for that purpose; the six payment triggers P1 to P6 govern ordinary scheduled payments. A
+positive final reconciliation balance may be invoiced regardless of whether an unfinished milestone's scheduled
+payment trigger has been reached, and the reconciliation creates no seventh scheduled payment, does not
+deem an unfinished milestone accepted and does not accelerate P6. A valid additional invoice is payable
+within 30 calendar days after receipt.
+
+SOWSprint.ai — generated Statement of Work
+Page 18
+ For material breach, the 30-calendar-day cure period starts on the calendar day following documented receipt
+by the breaching party of a written notice identifying the material breach and the required remedy; the day of
+receipt is excluded; the cure period expires at 00:00 Europe/Berlin on the day immediately following day 30;
+only if the breach remains uncured at expiry may the non-breaching party terminate by a separate written
+notice; expiry does not automatically terminate the SOW. Clause 15.2 remains unchanged.
 Acceptance process
 Each milestone requires a complete acceptance pack containing the deliverables, test results, open risks,
 synthetic confirmations, the TEST ONLY notice, and evidence that the applicable acceptance criteria and
@@ -717,9 +798,6 @@
 termination counts only story points accepted by the Customer in writing. SOWB-13 is accepted together with
 M4 and needs no separate preliminary acceptance to form the M4 acceptance pack; for SOWB-1 to SOWB-9
 the SOWB-13 prerequisite is confirmed by acceptance of the relevant prior milestones. The ten-Business-Day
-
-SOWSprint.ai — generated Statement of Work
-Page 17
 Final Acceptance review period shall commence on the later of the acceptance of Milestone M4, including
 deemed acceptance, and the delivery of the complete Final Acceptance Pack; a pack delivered before M4
 acceptance remains valid if current and complete, and without a reasoned rejection or written acceptance in
@@ -739,6 +817,9 @@
 This acceptance pack contains synthetic test evidence. As of its generation, no real customer approval, legal
 approval, external provisioning or Jira/Notion write has been performed under this synthetic scenario. Each
 review, correction, re-review and escalation deadline is 17:00 Europe/Berlin on the last Business Day, and the
+
+SOWSprint.ai — generated Statement of Work
+Page 19
 event day is excluded from the Business-Day count. Every SOWB-9 integration check uses only local synthetic
 data and simulation of integrations. No external call of any kind, including any read-only external call, and no
 external write, is permitted. Zero external calls and zero external writes apply to all validation, acceptance-pack
@@ -750,16 +831,22 @@
 classification, order of precedence, or pro-rata rule without explicit agreement. Synthetic owner decisions B7 to
 B9 are recorded as a synthetic written variation under Clause 7 in SYN-COMMERCIAL-VARIATION-01; Phase
 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A owner-decision record and first applied in
-Revision 4; Phase 5.16A owner decisions B13 to B18 are recorded in the Phase 5.16A owner-decision record
+Revision 5; Phase 5.16A owner decisions B13 to B18 are recorded in the Phase 5.16A owner-decision record
 and first applied in Revision 6; Phase 5.17A owner decisions B19 to B25 are recorded in the Phase 5.17A
 owner-decision record and first applied in Revision 7. B7 to B9 were first applied in Revision 3 and persist in
-every later revision; B10 to B12 were first applied in Revision 4 and persist in every later revision; B13 to B18
+every later revision; B10 to B12 were first applied in Revision 5 and persist in every later revision; B13 to B18
 were first applied in Revision 6 and persist in every later revision; B19 to B25 are first applied in Revision 7 and
 persist in every later revision. Each decision persists in every subsequent revision. Historical decisions and
 audit entries are not retroactively changed. Those records are test fixtures and contain no real signature,
 approval or legal opinion. Phase 5.18 owner decisions CF-01 and CF-02 are recorded in the Phase 5.18
 owner-decision record and first applied in Revision 8. CF-01 and CF-02 were first applied in Revision 8 and
-persist in every later revision.
+persist in every later revision. Phase 5.20A owner decisions OD-2 and OD-3 are recorded in the Phase 5.20A
+owner-decision record and first applied in Revision 9. B28 is separately recorded as the source of the
+transferred B10 to B12 history correction: B10 to B12 were first applied in Revision 5 and that correction is
+applied in Revision 9; CF-01 and CF-02 remain first applied in Revision 8 and persist in every later revision.
+The Revision 9 changes to Clauses 4 and 15 are limited to Clauses 4.1, 4.3, 4.4 and 15.1 to 15.5 and the
+corresponding termination, payment_terms, payment_trigger_rule and Schedule 2 fields. Historical decisions
+and audit entries are not retroactively changed.
 Data protection
 Synthetic records only; DPO consultation and DPIA before synthetic go-live; synthetic test data is deleted 90
 calendar days after Final Acceptance or 30 calendar days after early termination, whichever applicable period
@@ -769,9 +856,6 @@
 actual retention periods, deleting working data or creating Final Acceptance. DPO input is the synthetic fixture
 CONF-B-DPO, not real legal advice. The synthetic scenario demonstrates selected data-protection controls,
 including data minimisation, maintenance of synthetic processing records, retention-period simulation and
-
-SOWSprint.ai — generated Statement of Work
-Page 18
 deletion-event logging. These demonstrations do not establish or certify compliance with the GDPR.
 Intellectual property
 Licence. The Customer receives a perpetual licence to the synthetic deliverables for evaluation. Foreground
@@ -782,21 +866,40 @@
 infringement is subject to the combined, non-additive aggregate liability cap of USD 960,000 applicable to
 data-protection breaches, intellectual-property infringement and confidentiality breaches, subject to the
 exceptions set out in Clause 9.4. The same damage shall not be recovered more than once.
+
+SOWSprint.ai — generated Statement of Work
+Page 20
 Termination
-Terminate for material breach after a 30-day cure, or for convenience on 30 days' notice. Earned amounts
-include P1 of USD 48,000 only after kick-off and initial Blueprint recording (no separate offline demonstration),
-fully accepted milestones, the pro-rata share of the in-flight milestone counting only story points accepted by
-the Customer in writing, P6 only on Final Acceptance and acceptance-pack transfer, and Documented
-non-refundable third-party costs at actual cost. Those costs are recovered once, without double recovery,
-within the USD 480,000 maximum aggregate earned amount. The Supplier prepares and delivers the final
-reconciliation statement within ten (10) Business Days following the effective date of termination for
-convenience; it tracks earned, invoiced, credited, paid and refunded separately; positive balances are invoiced,
-negative balances produce a Credit Note, and any actual overpayment is refunded within thirty (30) calendar
-days following the earlier of delivery of the final reconciliation statement or expiry of that ten-Business-Day
-period; no carry-forward and no extension for late reconciliation. Net Invoiced = Total Invoices − Valid Credit
-Notes; Maximum Net Invoiced = USD 480,000; Additional Invoice = max(0, Earned Amount − Net Invoiced). A
-Credit Note must be documented, linked to the corrected accruals and applied only once; credits and refunds
-are not double-counted. The final reconciliation deadline is 17:00 Europe/Berlin on the last Business Day.
+Termination for material breach is available only in accordance with Clause 15.1. The 30-calendar-day cure
+period starts on the calendar day following documented receipt by the breaching party of a written notice
+identifying the material breach and the required remedy. The day of receipt is excluded. The cure period
+expires at 00:00 Europe/Berlin on the day immediately following day 30. Only if the breach remains uncured at
+expiry may the non-breaching party terminate by a separate written notice. Expiry does not automatically
+terminate the SOW. Clause 15.2 remains unchanged. The Customer may terminate for convenience on 30
+days' written notice. The six payment triggers P1 to P6 govern ordinary scheduled payments. On termination
+for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for
+that purpose. A positive final reconciliation balance may be invoiced regardless of whether an unfinished
+milestone's scheduled payment trigger has been reached; the reconciliation creates no seventh scheduled
+payment, does not deem an unfinished milestone accepted and does not accelerate P6. The pro-rata share
+counts only story points accepted in writing by the Customer. Documented non-refundable third-party costs at
+actual cost. These costs are included once and count within the USD 480,000 maximum aggregate earned
+amount. Earned amounts include P1 of USD 48,000 only after kick-off and initial Blueprint recording (no
+separate offline demonstration), fully accepted milestones, the pro-rata share of the in-flight milestone counting
+only story points accepted by the Customer in writing, P6 only on Final Acceptance and acceptance-pack
+transfer, and Documented non-refundable third-party costs at actual cost. Those costs are recovered once,
+without double recovery, within the USD 480,000 maximum aggregate earned amount. The Supplier prepares
+and delivers the final reconciliation statement within ten (10) Business Days following the effective date of
+termination for convenience; it tracks earned, invoiced, credited, paid and refunded separately; positive
+balances are invoiced, negative balances produce a Credit Note, and any actual overpayment is refunded
+within thirty (30) calendar days following the earlier of delivery of the final reconciliation statement or expiry of
+that ten-Business-Day period; no carry-forward and no extension for late reconciliation. Net Invoiced = Total
+Invoices − Valid Credit Notes; Maximum Net Invoiced = USD 480,000; Additional Invoice = max(0, Earned
+Amount − Net Invoiced). A Credit Note must be documented, linked to the corrected accruals and applied only
+once; credits and refunds are not double-counted. The final reconciliation deadline is 17:00 Europe/Berlin on
+the last Business Day. A positive final reconciliation balance may be invoiced regardless of whether an
+unfinished milestone's scheduled payment trigger has been reached; the final reconciliation does not create a
+seventh scheduled payment, does not deem an unfinished milestone accepted and does not accelerate P6. A
+valid additional invoice is payable within 30 calendar days after receipt.
 Signatures
 For the Client
 For the Supplier
@@ -812,7 +915,7 @@
 Date: _____________________
 
 SOWSprint.ai — generated Statement of Work
-Page 19
+Page 21
 Attached schedules
 Schedule 1 — Delivery Blueprint
 Source: approved_delivery_blueprint
@@ -871,7 +974,7 @@
 appears.
 
 SOWSprint.ai — generated Statement of Work
-Page 20
+Page 22
 – GIVEN a synthetic citation WHEN it is not present in the evidence manifest THEN generation fails with a clear error.
  SOWB-9 - Jira and Notion test-environment adapter (8 points)
 – As a synthetic delivery lead, I want a dry-run payload plan for TEST ONLY Jira and Notion placeholders, using local synthetic data and
@@ -936,7 +1039,7 @@
  All 13 stories are demonstrated with synthetic test evidence.
 
 SOWSprint.ai — generated Statement of Work
-Page 21
+Page 23
  Lint, unit tests, and synthetic smoke tests pass without live credentials or network calls.
  Blueprint conformance and schedule completeness deterministic checks pass on the final candidate.
  Commercial terms, payment schedule, and PDF consistency checks pass.
@@ -976,25 +1079,31 @@
 Total value usd: 480000
 Payment count: 6
 Payment percentage total: 100
-Payment terms: Each payment is invoiced after its objective trigger is satisfied. Payment remains due within
-30 calendar days following receipt of a valid invoice. Amounts are fixed and exclusive of any synthetic tax
-placeholder.
+Payment terms: Each ordinary scheduled payment is invoiced after its objective trigger is satisfied. On
+termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final reconciliation and prevail
+solely for that purpose; a valid final reconciliation additional invoice is payable within 30 calendar days after
+receipt. Payment of each ordinary scheduled payment remains due within 30 calendar days following receipt of
+a valid invoice. Amounts are fixed and exclusive of any synthetic tax placeholder.
 Pro rata rule: The Customer may terminate for convenience on 30 days' written notice. For the in-flight
 milestone, the Supplier invoices the milestone fee multiplied by story points accepted in writing by the
 Customer divided by the milestone's total story points; deemed acceptance for sequencing does not count as
-written acceptance. Documented non-refundable third-party costs at actual cost. The value of fully accepted
-milestones is earned and is included in the final reconciliation without double counting; earned milestone
-values are not reopened. The maximum aggregate earned amount and Maximum Net Invoiced are USD
-480,000. Net Invoiced = Total Invoices − Valid Credit Notes; Additional Invoice = max(0, Earned Amount − Net
-Invoiced).
+written acceptance. On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final
+reconciliation and prevail solely for that purpose; a positive final reconciliation balance may be invoiced
+regardless of whether an unfinished milestone's scheduled payment trigger has been reached, without creating
+a seventh scheduled payment, deeming an unfinished milestone accepted or accelerating P6. A valid
+additional invoice is payable within 30 calendar days after receipt. Documented non-refundable third-party
+costs at actual cost. The value of fully accepted milestones is earned and is included in the final reconciliation
+without double counting; earned milestone values are not reopened. The maximum aggregate earned amount
+and Maximum Net Invoiced are USD 480,000. Net Invoiced = Total Invoices − Valid Credit Notes; Additional
+Invoice = max(0, Earned Amount − Net Invoiced).
 Liability cap usd: 480000
+
+SOWSprint.ai — generated Statement of Work
+Page 24
 Liability cap basis: Fixed general cap of USD 480,000 and one combined increased aggregate cap of USD
 960,000, recorded in synthetic confirmation CONF-B-LIABILITY-CAP and synthetic variation
 SYN-COMMERCIAL-VARIATION-01. The caps are not additive.
 Liability increased aggregate cap usd: 960000
-
-SOWSprint.ai — generated Statement of Work
-Page 22
 Liability increased aggregate categories
  data-protection breach
  intellectual-property infringement
@@ -1062,6 +1171,14 @@
 clause 5, or M2 deemed
 acceptance under clause
 5.
+
+SOWSprint.ai — generated Statement of Work
+Page 25
+Id
+Name
+Percentage
+Amount usd
+Trigger
 PAY-B-4
 P4 M3 Document
 automation and
@@ -1073,14 +1190,6 @@
 clause 5, or M3 deemed
 acceptance under clause
 5.
-
-SOWSprint.ai — generated Statement of Work
-Page 23
-Id
-Name
-Percentage
-Amount usd
-Trigger
 PAY-B-5
 P5 M4 Functional
 acceptance
@@ -1115,15 +1224,20 @@
 remains due within 30
 calendar days following
 receipt of a valid invoice.
-Payment trigger rule: Only the six triggers above release payment. P1 is earned only under Clause 4.2(a)
-and is not a milestone payment. P2, P3, P4 and P5 reference only M1, M2, M3 and M4 respectively, with
-deemed acceptance under Clause 5 available for each. P6 is released only on Final Acceptance and complete
-acceptance-pack handover under Clause 5: P6 becomes eligible for invoicing immediately upon Final
-Acceptance, whether by an express Final Acceptance Certificate issued before the review deadline or by
-deemed acceptance upon expiry of the applicable review period. In all cases, M4 acceptance and complete
-Final Acceptance Pack delivery are mandatory prerequisites. Payment remains due within 30 calendar days
-following receipt of a valid invoice. No other trigger releases payment, and M5 or any later milestone is not part
-of the approved Blueprint.
+Payment trigger rule: Only the six triggers P1 to P6 govern ordinary scheduled payments. P1 is earned only
+under Clause 4.2(a) and is not a milestone payment. P2, P3, P4 and P5 reference only M1, M2, M3 and M4
+respectively, with deemed acceptance under Clause 5 available for each. P6 is released only on Final
+Acceptance and complete acceptance-pack handover under Clause 5: P6 becomes eligible for invoicing
+immediately upon Final Acceptance, whether by an express Final Acceptance Certificate issued before the
+review deadline or by deemed acceptance upon expiry of the applicable review period. In all cases, M4
+acceptance and complete Final Acceptance Pack delivery are mandatory prerequisites. Payment remains due
+within 30 calendar days following receipt of a valid invoice. On termination for convenience under Clause 15.2,
+Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that purpose. A positive final
+reconciliation balance may be invoiced regardless of whether an unfinished milestone's scheduled payment
+trigger has been reached; that procedure creates no seventh scheduled payment, does not deem an
+unfinished milestone accepted and does not accelerate P6, and retains the P1 and P6 conditions, the Credit
+Note, overpayment refund and USD 480,000 aggregate limits. A valid additional invoice is payable within 30
+calendar days after receipt. M5 or any later milestone is not part of the approved Blueprint.
 Final reconciliation deadline business days: 10
 Final reconciliation deadline basis: ten (10) Business Days following the effective date of termination for
 convenience
@@ -1134,6 +1248,9 @@
 Overpayment refund basis: thirty (30) calendar days following the earlier of the delivery of the final
 reconciliation statement or the expiry of the ten-Business-Day period
 Late reconciliation does not extend refund deadline: Yes
+
+SOWSprint.ai — generated Statement of Work
+Page 26
 Hypercare acceptance demonstration
 Story: SOWB-13
 Milestone: M4
@@ -1145,9 +1262,6 @@
 for Hypercare and Warranty.
 Prohibited effects
  start actual Hypercare
-
-SOWSprint.ai — generated Statement of Work
-Page 24
  start actual Warranty
  create Final Acceptance
  trigger P5
@@ -1178,6 +1292,8 @@
  B25
  CF-01
  CF-02
+ OD-2
+ OD-3
 Individual story acceptance
 Applies before: SOWB-13 acceptance pack
 Stories
@@ -1197,6 +1313,9 @@
 Escalation target: authorised Customer representative
 Deemed acceptance condition: no reasoned rejection after expiry of the escalation period
 Deemed acceptance scope: solely the SOWB-13 prerequisite and forming the M4 acceptance pack
+
+SOWSprint.ai — generated Statement of Work
+Page 27
 Deemed acceptance is financial confirmation: No
 Pro rata basis: only story points accepted in writing by the Customer
 Is m4 acceptance: No
@@ -1211,15 +1330,19 @@
 Documented non-refundable third-party costs at actual cost.
 Treatment
 reimbursed at actual cost on a termination for convenience under Clause 15
-
-SOWSprint.ai — generated Statement of Work
-Page 25
 No double recovery
 Yes
 Maximum aggregate earned usd
 480000
 Included within maximum aggregate
 earned
+Yes
+Included once at actual cost
+Yes
+Part of final reconciliation on
+termination for convenience
+Yes
+Not a seventh scheduled payment
 Yes
 Delivery schedule
 Basis: sequential_work_weeks
@@ -1268,6 +1391,9 @@
  Warranty
  P6
 Retention
+
+SOWSprint.ai — generated Statement of Work
+Page 28
 Synthetic test data: Yes
 Final acceptance days: 90
 Early termination days: 30
@@ -1285,9 +1411,6 @@
  temporary archiving
  deletion-event logging in the audit trail
 Must not
-
-SOWSprint.ai — generated Statement of Work
-Page 26
  change actual retention periods
  delete working data
  create Final Acceptance
@@ -1335,6 +1458,9 @@
 Credit note rule
 A Credit Note must be documented, linked to the corrected accruals and applied only once;
 credits and refunds are not double-counted.
+
+SOWSprint.ai — generated Statement of Work
+Page 29
 Business day
 Definition: Business Day means any day from Monday to Friday, excluding statutory public holidays applicable in Berlin, Germany. All
 contractual dates and deadlines shall be calculated using the Europe/Berlin time zone.
@@ -1353,9 +1479,6 @@
  2026-10-31
  2026-12-25
  2026-12-26
-
-SOWSprint.ai — generated Statement of Work
-Page 27
 Holidays 2027
  2027-01-01
  2027-03-08
@@ -1378,29 +1501,52 @@
 Revision traceability
 User facing numbering: 1-based
 Internal index: 0-based for backward compatibility
-Current revision index: 7
-Current revision number: 8
-Current revision label: Revision 8
+Current revision index: 8
+Current revision number: 9
+Current revision label: Revision 9
 Decision application history
 Decision group
 First applied revision
 Persists through
 B7 to B9
 Revision 3
-Revision 8 and every later revision
+Revision 9 and every later revision
 B10 to B12
-Revision 4
-Revision 8 and every later revision
+Revision 5
+Revision 9 and every later revision
 B13 to B18
 Revision 6
-Revision 8 and every later revision
+Revision 9 and every later revision
 B19 to B25
 Revision 7
-Revision 8 and every later revision
+Revision 9 and every later revision
 CF-01 and CF-02
 Revision 8
-Revision 8 and every later revision
+Revision 9 and every later revision
 No retroactive change to history: Yes
+Revision 9 applications note: B28 separately records the B10 to B12 Revision 5 history correction applied in Revision 9 (source: Phase
+5.19 correction addendum; corrected intermediate c64efa0b59f360b724bc4b8acaf1d2b1e926a024cf38a02c099369dcd5f71023); OD-2 and
+OD-3 were first applied in Revision 9. CF-01 and CF-02 remain first applied in Revision 8.
+Revision 9 b28 transfer
+Finding id
+B28
+
+SOWSprint.ai — generated Statement of Work
+Page 30
+Source
+Phase 5.19 correction addendum
+Applied in
+Revision 9
+B10 b12 first applied revision
+Revision 5
+Corrected intermediate document
+sha256
+c64efa0b59f360b724bc4b8acaf1d2b1e926a024cf38a02c099369dcd5f71023
+Revision 9 owner decisions
+Od-2
+first applied in Revision 9
+Od-3
+first applied in Revision 9
 Repeated rejection
 Grounds
  a previously registered defect was not fully fixed
@@ -1425,9 +1571,6 @@
 Yes
 Real customer approval
 No
-
-SOWSprint.ai — generated Statement of Work
-Page 28
 Legal approval
 No
 External provisioning
@@ -1452,6 +1595,9 @@
 External calls policy
 Story statement: Every SOWB-9 integration check uses only local synthetic data and simulation of integrations. No external call of any
 kind, including any read-only external call, and no external write, is permitted. Zero external calls and zero external writes apply to all
+
+SOWSprint.ai — generated Statement of Work
+Page 31
 validation, acceptance-pack and dry-run activities.
 Prohibits external calls: Yes
 Includes read only calls: Yes
@@ -1490,12 +1636,52 @@
 Net invoiced formula: Net Invoiced = Total Invoices − Valid Credit Notes
 Maximum net invoiced usd: 480000
 Additional invoice formula: Additional Invoice = max(0, Earned Amount − Net Invoiced)
-
-SOWSprint.ai — generated Statement of Work
-Page 29
 Credit note rule: A Credit Note must be documented, linked to the corrected accruals and applied only once; credits and refunds are not
 double-counted.
 Additional invoice cannot breach net cap: Yes
+Governs ordinary scheduled payments only: Yes
+Termination for convenience exception: On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final
+reconciliation and prevail solely for that purpose. A positive final reconciliation balance may be invoiced regardless of whether an unfinished
+milestone's scheduled payment trigger has been reached; the reconciliation creates no seventh scheduled payment, does not deem an
+unfinished milestone accepted and does not accelerate P6.
+Final reconciliation prevails solely for termination for convenience: Yes
+Positive balance may be invoiced regardless of milestone trigger: Yes
+Pro rata counts written accepted story points only: Yes
+Third party costs included once at actual cost: Yes
+Final reconciliation creates no seventh payment: Yes
+Final reconciliation deems no milestone accepted: Yes
+Final reconciliation does not accelerate p6: Yes
+Additional invoice payment days after receipt: 30
+P6 requires m4 accepted: Yes
+Cure period
+Clause
+15.1
+Calendar days
+30
+Start basis
+calendar day following documented receipt of a written notice identifying the material breach
+and the required remedy
+Receipt day excluded
+Yes
+
+SOWSprint.ai — generated Statement of Work
+Page 32
+Expiry time
+00:00 Europe/Berlin on the day immediately following day 30
+Separate written termination notice
+required
+Yes
+Automatic termination on expiry
+No
+Clause 15 2 unchanged
+Yes
+Exact text
+The 30-calendar-day cure period starts on the calendar day following documented receipt by
+the breaching party of a written notice identifying the material breach and the required
+remedy. The day of receipt is excluded. The cure period expires at 00:00 Europe/Berlin on the
+day immediately following day 30. Only if the breach remains uncured at expiry may the
+non-breaching party terminate by a separate written notice. Expiry does not automatically
+terminate the SOW. Clause 15.2 remains unchanged.
 Liability cap confirmation status: SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT
 REAL APPROVAL
 Liability cap confirmation: CONF-B-LIABILITY-CAP — synthetic test fixture only
@@ -1535,6 +1721,9 @@
 deemed acceptance upon expiry of the applicable review period. In all cases, M4 acceptance and complete
 Final Acceptance Pack delivery are mandatory prerequisites. Payment remains due within 30 calendar days
 following receipt of a valid invoice. A repeated reasoned rejection is permitted only on one or more of the
+
+SOWSprint.ai — generated Statement of Work
+Page 33
 following grounds: (1) a previously registered defect was not fully fixed; (2) the fix introduced a new material
 defect or regression; (3) a material defect objectively could not have been detected in the prior review; or (4)
 the fix violated a related acceptance criterion or mandatory requirement. Each repeated rejection must
@@ -1544,9 +1733,6 @@
 approval, external provisioning or Jira/Notion write has been performed under this synthetic scenario. Each
 review, correction, re-review and escalation deadline is 17:00 Europe/Berlin on the last Business Day, and the
 event day is excluded from the Business-Day count. Every SOWB-9 integration check uses only local synthetic
-
-SOWSprint.ai — generated Statement of Work
-Page 30
 data and simulation of integrations. No external call of any kind, including any read-only external call, and no
 external write, is permitted. Zero external calls and zero external writes apply to all validation, acceptance-pack
 and dry-run activities.
@@ -1586,6 +1772,9 @@
 Service credits: No monetary service credits apply during the synthetic hypercare period because no separate
 monthly run fee is defined. SLA, incident-response, restoration and defect-remediation obligations remain in
 force.
+
+SOWSprint.ai — generated Statement of Work
+Page 34
 Defect remediation: The Supplier repairs or re-performs a notified non-conformity at no additional charge
 during the 90-calendar-day warranty period.
 Governing law: Federal Republic of Germany, excluding the UN Convention on Contracts for the International
@@ -1593,7 +1782,4 @@
 Place of jurisdiction: Berlin, Germany
 Confirmation note: All DPO, Compliance Lead, Works Council, liability-cap, and legal-review confirmations
 are synthetic test fixtures and not real opinions or approvals.
-
-SOWSprint.ai — generated Statement of Work
-Page 31
-Generated by SOWSprint.ai on 2026-12-28 09:00 UTC · 5,420 words · 17 clauses · 33 retrieved-evidence link(s)
+Generated by SOWSprint.ai on 2026-12-29 16:00 UTC · 5,853 words · 17 clauses · 33 retrieved-evidence link(s)
```

## Word text diff

```diff
--- revision-8
+++ revision-9
@@ -1,7 +1,7 @@
 Statement of Work — Synthetic Customer Operations Platform — Scenario B (SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL)
-Revision field: 7
-User-facing revision: Revision 8
-Revision traceability: index 7, number 8, label Revision 8
+Revision field: 8
+User-facing revision: Revision 9
+Revision traceability: index 8, number 9, label Revision 9
 Blueprint: SOWB-BLUEPRINT-001 v1.4.0
 Acceptance-pack statement: TEST ONLY — This acceptance pack contains synthetic test evidence. As of its generation, no real customer approval, legal approval, external provisioning or Jira/Notion write has been performed under this synthetic scenario.
 client_name
@@ -17,9 +17,9 @@
 schedule_basis
 Delivery weeks 1–3, 4–7, 8–12 and 13–16 are sequential work weeks, not elapsed calendar dates. M1 starts at the synthetic project kick-off. Each next dependent milestone starts only after completion of the preceding milestone's work and acceptance of that preceding milestone, including permitted deemed acceptance. Acceptance, correction and re-review periods are automatically included in the calendar-schedule calculation and extend the calendar project duration only beyond the corresponding work period; they do not change the fixed work-week durations. Parallel activities must not be double-counted. Other schedule changes require a written variation under Clause 7. The total delivery effort is 16 weeks. P1 is earned only upon completion of both the project kick-off and the recording of the initial agreed Blueprint version SOWB-BLUEPRINT-001; no separate offline demonstration is required. The 30-calendar-day hypercare period and the 90-calendar-day warranty both start on Final Acceptance, which falls after the completion of M4 and the Final Acceptance review; they are post-acceptance periods and do not form part of any delivery milestone. All contractual dates and deadlines are calculated using the Europe/Berlin time zone with the Berlin statutory public-holiday calendar; the event day is excluded from a Business-Day period and counting starts on the next Business Day. Business Day means any day from Monday to Friday, excluding statutory public holidays applicable in Berlin, Germany. All contractual dates and deadlines shall be calculated using the Europe/Berlin time zone.
 change_control
-Changes require a written change request and an explicit written variation and may not alter the fixed Blueprint, total value, payment schedule, acceptance procedure, individual story acceptance, delivery schedule, final acceptance review, third-party cost treatment, hypercare, warranty, liability caps, retention, Severity 1 classification, order of precedence, or pro-rata rule without explicit agreement. Synthetic owner decisions B7 to B9 are recorded as a synthetic written variation under Clause 7 in SYN-COMMERCIAL-VARIATION-01; Phase 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A owner-decision record and first applied in Revision 4; Phase 5.16A owner decisions B13 to B18 are recorded in the Phase 5.16A owner-decision record and first applied in Revision 6; Phase 5.17A owner decisions B19 to B25 are recorded in the Phase 5.17A owner-decision record and first applied in Revision 7. B7 to B9 were first applied in Revision 3 and persist in every later revision; B10 to B12 were first applied in Revision 4 and persist in every later revision; B13 to B18 were first applied in Revision 6 and persist in every later revision; B19 to B25 are first applied in Revision 7 and persist in every later revision. Each decision persists in every subsequent revision. Historical decisions and audit entries are not retroactively changed. Those records are test fixtures and contain no real signature, approval or legal opinion. Phase 5.18 owner decisions CF-01 and CF-02 are recorded in the Phase 5.18 owner-decision record and first applied in Revision 8. CF-01 and CF-02 were first applied in Revision 8 and persist in every later revision.
+Changes require a written change request and an explicit written variation and may not alter the fixed Blueprint, total value, payment schedule, acceptance procedure, individual story acceptance, delivery schedule, final acceptance review, third-party cost treatment, hypercare, warranty, liability caps, retention, Severity 1 classification, order of precedence, or pro-rata rule without explicit agreement. Synthetic owner decisions B7 to B9 are recorded as a synthetic written variation under Clause 7 in SYN-COMMERCIAL-VARIATION-01; Phase 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A owner-decision record and first applied in Revision 5; Phase 5.16A owner decisions B13 to B18 are recorded in the Phase 5.16A owner-decision record and first applied in Revision 6; Phase 5.17A owner decisions B19 to B25 are recorded in the Phase 5.17A owner-decision record and first applied in Revision 7. B7 to B9 were first applied in Revision 3 and persist in every later revision; B10 to B12 were first applied in Revision 5 and persist in every later revision; B13 to B18 were first applied in Revision 6 and persist in every later revision; B19 to B25 are first applied in Revision 7 and persist in every later revision. Each decision persists in every subsequent revision. Historical decisions and audit entries are not retroactively changed. Those records are test fixtures and contain no real signature, approval or legal opinion. Phase 5.18 owner decisions CF-01 and CF-02 are recorded in the Phase 5.18 owner-decision record and first applied in Revision 8. CF-01 and CF-02 were first applied in Revision 8 and persist in every later revision.  Phase 5.20A owner decisions OD-2 and OD-3 are recorded in the Phase 5.20A owner-decision record and first applied in Revision 9. B28 is separately recorded as the source of the transferred B10 to B12 history correction: B10 to B12 were first applied in Revision 5 and that correction is applied in Revision 9; CF-01 and CF-02 remain first applied in Revision 8 and persist in every later revision. The Revision 9 changes to Clauses 4 and 15 are limited to Clauses 4.1, 4.3, 4.4 and 15.1 to 15.5 and the corresponding termination, payment_terms, payment_trigger_rule and Schedule 2 fields. Historical decisions and audit entries are not retroactively changed.
 termination
-Terminate for material breach after a 30-day cure, or for convenience on 30 days' notice. Earned amounts include P1 of USD 48,000 only after kick-off and initial Blueprint recording (no separate offline demonstration), fully accepted milestones, the pro-rata share of the in-flight milestone counting only story points accepted by the Customer in writing, P6 only on Final Acceptance and acceptance-pack transfer, and Documented non-refundable third-party costs at actual cost. Those costs are recovered once, without double recovery, within the USD 480,000 maximum aggregate earned amount. The Supplier prepares and delivers the final reconciliation statement within ten (10) Business Days following the effective date of termination for convenience; it tracks earned, invoiced, credited, paid and refunded separately; positive balances are invoiced, negative balances produce a Credit Note, and any actual overpayment is refunded within thirty (30) calendar days following the earlier of delivery of the final reconciliation statement or expiry of that ten-Business-Day period; no carry-forward and no extension for late reconciliation. Net Invoiced = Total Invoices − Valid Credit Notes; Maximum Net Invoiced = USD 480,000; Additional Invoice = max(0, Earned Amount − Net Invoiced). A Credit Note must be documented, linked to the corrected accruals and applied only once; credits and refunds are not double-counted. The final reconciliation deadline is 17:00 Europe/Berlin on the last Business Day.
+Termination for material breach is available only in accordance with Clause 15.1. The 30-calendar-day cure period starts on the calendar day following documented receipt by the breaching party of a written notice identifying the material breach and the required remedy. The day of receipt is excluded. The cure period expires at 00:00 Europe/Berlin on the day immediately following day 30. Only if the breach remains uncured at expiry may the non-breaching party terminate by a separate written notice. Expiry does not automatically terminate the SOW. Clause 15.2 remains unchanged. The Customer may terminate for convenience on 30 days' written notice. The six payment triggers P1 to P6 govern ordinary scheduled payments. On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that purpose. A positive final reconciliation balance may be invoiced regardless of whether an unfinished milestone's scheduled payment trigger has been reached; the reconciliation creates no seventh scheduled payment, does not deem an unfinished milestone accepted and does not accelerate P6. The pro-rata share counts only story points accepted in writing by the Customer. Documented non-refundable third-party costs at actual cost. These costs are included once and count within the USD 480,000 maximum aggregate earned amount. Earned amounts include P1 of USD 48,000 only after kick-off and initial Blueprint recording (no separate offline demonstration), fully accepted milestones, the pro-rata share of the in-flight milestone counting only story points accepted by the Customer in writing, P6 only on Final Acceptance and acceptance-pack transfer, and Documented non-refundable third-party costs at actual cost. Those costs are recovered once, without double recovery, within the USD 480,000 maximum aggregate earned amount. The Supplier prepares and delivers the final reconciliation statement within ten (10) Business Days following the effective date of termination for convenience; it tracks earned, invoiced, credited, paid and refunded separately; positive balances are invoiced, negative balances produce a Credit Note, and any actual overpayment is refunded within thirty (30) calendar days following the earlier of delivery of the final reconciliation statement or expiry of that ten-Business-Day period; no carry-forward and no extension for late reconciliation. Net Invoiced = Total Invoices − Valid Credit Notes; Maximum Net Invoiced = USD 480,000; Additional Invoice = max(0, Earned Amount − Net Invoiced). A Credit Note must be documented, linked to the corrected accruals and applied only once; credits and refunds are not double-counted. The final reconciliation deadline is 17:00 Europe/Berlin on the last Business Day.  A positive final reconciliation balance may be invoiced regardless of whether an unfinished milestone's scheduled payment trigger has been reached; the final reconciliation does not create a seventh scheduled payment, does not deem an unfinished milestone accepted and does not accelerate P6. A valid additional invoice is payable within 30 calendar days after receipt.
 data_protection
 Synthetic records only; DPO consultation and DPIA before synthetic go-live; synthetic test data is deleted 90 calendar days after Final Acceptance or 30 calendar days after early termination, whichever applicable period occurs earlier; final deletion is mandatory; transitional archiving does not replace deletion and deletions are logged. Before M4 acceptance, an isolated time simulation in an isolated test context may verify retention-period expiry, mandatory deletion, temporary archiving and deletion-event logging without changing actual retention periods, deleting working data or creating Final Acceptance. DPO input is the synthetic fixture CONF-B-DPO, not real legal advice. The synthetic scenario demonstrates selected data-protection controls, including data minimisation, maintenance of synthetic processing records, retention-period simulation and deletion-event logging. These demonstrations do not establish or certify compliance with the GDPR.
 intellectual_property
@@ -44,7 +44,7 @@
 - Acceptance: a milestone acceptance pack with a ten (10) Business-Day review, reasoned rejection and resubmission, and deemed acceptance.
 - Final Acceptance: occurs after M4 acceptance and handover of the complete final pack. It starts 30-calendar-day hypercare and the 90-calendar-day warranty, and releases the final payment.
 - Liability: a fixed general aggregate cap of USD 480,000 and one combined increased aggregate cap of USD 960,000 for data-protection, IP and confidentiality breaches; total limited liability across all categories does not exceed USD 960,000, the same damage is counted once and the caps are not additive.
-- Termination: pro-rata termination for convenience, with P1 earned only after kick-off and initial Blueprint recording (no separate offline demonstration); the Supplier delivers the final reconciliation within ten (10) Business Days following the effective date of termination for convenience, and any overpayment is refunded within thirty (30) calendar days following the earlier of delivery of the reconciliation statement or expiry of that ten-Business-Day period; Documented non-refundable third-party costs at actual cost. They are recovered once, without double recovery, and count within the USD 480,000 maximum aggregate earned amount.
+- Termination: material-breach termination requires the Clause 15.1 30-calendar-day cure procedure, and termination for convenience is on 30 days' written notice. On termination for convenience, Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that purpose: a positive final reconciliation balance may be invoiced regardless of whether an unfinished milestone's scheduled payment trigger was reached, the pro-rata share counts only story points accepted in writing by the Customer. Documented non-refundable third-party costs at actual cost. These costs are included once, and the reconciliation creates no seventh scheduled payment, does not deem an unfinished milestone accepted and does not accelerate P6. P1 is earned only after kick-off and initial Blueprint recording (no separate offline demonstration); the Supplier delivers the final reconciliation within ten (10) Business Days following the effective date of termination for convenience, and any overpayment is refunded within thirty (30) calendar days following the earlier of delivery of the reconciliation statement or expiry of that ten-Business-Day period; Documented non-refundable third-party costs at actual cost. These costs are recovered once, without double recovery, and count within the USD 480,000 maximum aggregate earned amount. A valid additional invoice is payable within 30 calendar days after receipt.
 - Law and venue: German law and Berlin jurisdiction.
 
 Every confirmation (CONF-B-DPO, CONF-B-COMPLIANCE, CONF-B-WORKS-COUNCIL, CONF-B-LIABILITY-CAP, CONF-B-LEGAL-REVIEW) is a synthetic test fixture. None is a real legal opinion or approval.
@@ -54,6 +54,8 @@
 Revision 7 owner decisions: P6 becomes eligible for invoicing immediately upon Final Acceptance, whether by an express Final Acceptance Certificate before the review deadline or by deemed acceptance on expiry of the review period, with M4 acceptance and complete Final Acceptance Pack delivery mandatory; the USD 480,000 invoice cap applies to Net Invoiced after valid Credit Notes; repeated rejection is limited to the B23 grounds; the acceptance pack must carry the B24 TEST ONLY statement; and Clause 10.2 states only selected demonstrable data-protection controls, not GDPR compliance or certification. Business Day means any Monday to Friday excluding Berlin statutory public holidays, and contractual dates use Europe/Berlin.
 
 Revision 8 owner decisions: CF-01 removes every residual limitation on repeated rejection and confirms that all document representations carry the B23 four-ground rule: A repeated reasoned rejection is permitted only on one or more of the following grounds: (1) a previously registered defect was not fully fixed; (2) the fix introduced a new material defect or regression; (3) a material defect objectively could not have been detected in the prior review; or (4) the fix violated a related acceptance criterion or mandatory requirement. Each repeated rejection must describe the violation and cite the applicable criterion. Re-review must not introduce new requirements outside the agreed scope. The review, correction, re-review and escalation periods remain unchanged. CF-02 requires SOWB-9 and every related surface to prohibit every external call, including any read-only external call, and every external write; Every SOWB-9 integration check uses only local synthetic data and simulation of integrations. No external call of any kind, including any read-only external call, and no external write, is permitted. Zero external calls and zero external writes apply to all validation, acceptance-pack and dry-run activities.
+
+Revision 9 owner decisions: OD-2 confirms that the six payment triggers in Clause 4.2 govern ordinary scheduled payments and that, on termination for convenience under Clause 15.2, Clauses 15.3–15.6 govern the final reconciliation and prevail solely for that purpose; a positive final reconciliation balance may be invoiced regardless of whether an unfinished milestone's scheduled payment trigger was reached, the pro-rata share counts only story points accepted in writing by the Customer. Documented non-refundable third-party costs at actual cost. These costs are included once, and the reconciliation creates no seventh scheduled payment, does not deem an unfinished milestone accepted and does not accelerate P6. OD-3 defines the Clause 15.1 cure period: The 30-calendar-day cure period starts on the calendar day following documented receipt by the breaching party of a written notice identifying the material breach and the required remedy. The day of receipt is excluded. The cure period expires at 00:00 Europe/Berlin on the day immediately following day 30. Only if the breach remains uncured at expiry may the non-breaching party terminate by a separate written notice. Expiry does not automatically terminate the SOW. Clause 15.2 remains unchanged. B28 separately records the B10 to B12 history correction: B10 to B12 were first applied in Revision 5 and this correction is applied in Revision 9; CF-01 and CF-02 remain first applied in Revision 8.
 Assumptions and dependencies
 Delivery weeks 1–3, 4–7, 8–12 and 13–16 are sequential work weeks; M1 starts at the project kick-off; each next dependent milestone starts only after completion of the preceding milestone's work and acceptance of that preceding milestone, including permitted deemed acceptance. Acceptance, correction and re-review periods are automatically included in the calendar-schedule calculation and extend the calendar project duration only beyond the corresponding work period; parallel activities are not double-counted. Other schedule changes require a written variation under Clause 7.
 The scenario is a test fixture, not a real procurement. The fixed Blueprint and commercial terms are synthetic baselines.
@@ -72,7 +74,7 @@
 Before M4 acceptance, an isolated time simulation in an isolated test context may verify retention-period expiry, mandatory deletion, temporary archiving and deletion-event logging; it must not change actual retention periods, delete working data or create Final Acceptance.
 The event day is excluded from every Business-Day period and counting starts on the next Business Day. For document review, correction, re-review, reconciliation and escalation deadlines the deadline is 17:00 Europe/Berlin on the last Business Day. The Severity 1 one-Business-Day restoration deadline ends at the corresponding local time on the next Business Day; the 4-hour Severity 1 response remains continuous. Calendar-day periods are unchanged.
 Phase 5.17A owner decisions B19 to B25 are recorded in the Phase 5.17A owner-decision record and first applied in Revision 7; the B22 revision fields are revision_index 6, revision_number 7 and revision_label 'Revision 7'.
-B7 to B9 were first applied in Revision 3 and persist in every later revision; B10 to B12 were first applied in Revision 4 and persist in every later revision; B13 to B18 were first applied in Revision 6 and persist in every later revision; B19 to B25 are first applied in Revision 7 and persist in every later revision.
+B7 to B9 were first applied in Revision 3 and persist in every later revision; B10 to B12 were first applied in Revision 5 and persist in every later revision; B13 to B18 were first applied in Revision 6 and persist in every later revision; B19 to B25 are first applied in Revision 7 and persist in every later revision.
 P6 becomes eligible for invoicing immediately upon Final Acceptance, by express Final Acceptance Certificate before the review deadline or by deemed acceptance on expiry of the applicable review period; M4 acceptance and complete Final Acceptance Pack delivery are mandatory prerequisites.
 The USD 480,000 invoice cap applies to aggregate Net Invoiced after valid Credit Notes: Net Invoiced = Total Invoices − Valid Credit Notes; Maximum Net Invoiced = USD 480,000; Additional Invoice = max(0, Earned Amount − Net Invoiced). An additional invoice cannot cause the cap to be breached.
 A repeated reasoned rejection is permitted only on one or more of the following grounds: (1) a previously registered defect was not fully fixed; (2) the fix introduced a new material defect or regression; (3) a material defect objectively could not have been detected in the prior review; or (4) the fix violated a related acceptance criterion or mandatory requirement. Each repeated rejection must describe the violation and cite the applicable criterion. Re-review must not introduce new requirements outside the agreed scope. The review, correction, re-review and escalation periods remain unchanged.
@@ -84,6 +86,9 @@
 Phase 5.18 owner decisions CF-01 and CF-02 are recorded in the Phase 5.18 owner-decision record and first applied in Revision 8; the B22 revision fields are revision_index 7, revision_number 8 and revision_label 'Revision 8'.
 CF-01 and CF-02 were first applied in Revision 8 and persist in every later revision.
 Every SOWB-9 integration check uses only local synthetic data and simulation of integrations. No external call of any kind, including any read-only external call, and no external write, is permitted. Zero external calls and zero external writes apply to all validation, acceptance-pack and dry-run activities.
+Phase 5.20A owner decisions OD-2 and OD-3 are recorded in the Phase 5.20A owner-decision record and first applied in Revision 9. B28 is separately recorded as the source of the transferred B10 to B12 history correction; B10 to B12 were first applied in Revision 5 and that correction is applied in Revision 9. CF-01 and CF-02 remain first applied in Revision 8 and persist in every later revision.
+On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that purpose; the six payment triggers P1 to P6 govern ordinary scheduled payments. A positive final reconciliation balance may be invoiced regardless of whether an unfinished milestone's scheduled payment trigger has been reached, and the reconciliation creates no seventh scheduled payment, does not deem an unfinished milestone accepted and does not accelerate P6. A valid additional invoice is payable within 30 calendar days after receipt.
+For material breach, the 30-calendar-day cure period starts on the calendar day following documented receipt by the breaching party of a written notice identifying the material breach and the required remedy; the day of receipt is excluded; the cure period expires at 00:00 Europe/Berlin on the day immediately following day 30; only if the breach remains uncured at expiry may the non-breaching party terminate by a separate written notice; expiry does not automatically terminate the SOW. Clause 15.2 remains unchanged.
 Compliance notes
 SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL
 All evidence citations refer only to synthetic sources listed in synthetic-evidence-sources.json.
@@ -97,6 +102,7 @@
 SOWB-10, SOWB-11 and SOWB-12 are individually accepted before the SOWB-13 pack with a five-Business-Day review, ten-Business-Day correction, five-Business-Day re-review and two-Business-Day escalation; deemed acceptance is limited to sequencing and is not financial confirmation of story points. The ten-Business-Day Final Acceptance review period starts on the later of M4 acceptance and delivery of the complete Final Acceptance Pack. An isolated time simulation may verify retention-period expiry, mandatory deletion, temporary archiving and deletion-event logging without changing actual retention, deleting working data or creating Final Acceptance. Documented non-refundable third-party costs at actual cost. They are recovered once and count within the maximum aggregate earned amount.
 Revision 7 owner decisions B19 to B25: P6 becomes eligible immediately on Final Acceptance; the USD 480,000 cap applies to aggregate Net Invoiced after valid Credit Notes; Business Day is defined with the Berlin holiday calendar and Europe/Berlin deadlines; revision traceability uses revision_index 6, revision_number 7 and revision_label 'Revision 7'; repeated rejection is limited to the B23 grounds; the acceptance pack carries the B24 statement; and Clause 10.2 states only selected demonstrable data-protection controls, not GDPR compliance or certification.
 Revision 8 owner decisions CF-01 and CF-02: CF-01 removes every residual limitation on repeated rejection and confirms the B23 four-ground rule across the document, Schedules and evidence; A repeated reasoned rejection is permitted only on one or more of the following grounds: (1) a previously registered defect was not fully fixed; (2) the fix introduced a new material defect or regression; (3) a material defect objectively could not have been detected in the prior review; or (4) the fix violated a related acceptance criterion or mandatory requirement. Each repeated rejection must describe the violation and cite the applicable criterion. Re-review must not introduce new requirements outside the agreed scope. The review, correction, re-review and escalation periods remain unchanged. CF-02 prohibits every external call, including any read-only external call, and every external write for SOWB-9 and all validation, acceptance-pack and dry-run activities: Every SOWB-9 integration check uses only local synthetic data and simulation of integrations. No external call of any kind, including any read-only external call, and no external write, is permitted. Zero external calls and zero external writes apply to all validation, acceptance-pack and dry-run activities.
+Revision 9 owner decisions OD-2 and OD-3 are applied: the six payment triggers P1 to P6 govern ordinary scheduled payments; on termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that purpose; a positive final reconciliation balance may be invoiced regardless of whether an unfinished milestone's scheduled payment trigger has been reached; the pro-rata share counts only story points accepted in writing by the Customer. Documented non-refundable third-party costs at actual cost. These costs are included once. The reconciliation creates no seventh scheduled payment, does not deem an unfinished milestone accepted and does not accelerate P6; a valid additional invoice is payable within 30 calendar days after receipt. The 30-calendar-day cure period starts on the calendar day following documented receipt of a written breach notice identifying the material breach and required remedy, excludes the day of receipt and expires at 00:00 Europe/Berlin on the day immediately following day 30; only if the breach remains uncured may the non-breaching party terminate by a separate written notice, and expiry does not automatically terminate the SOW. B28 separately records the B10 to B12 Revision 5 history correction applied in Revision 9; CF-01 and CF-02 remain first applied in Revision 8.
 1 Parties and Synthetic Fixture Notice
 1.1 Parties. This Statement of Work (SOW) is made between:
 (a) SYNTHETIC TEST CUSTOMER GmbH — NOT A REAL CUSTOMER (the "Customer"); and
@@ -179,7 +185,7 @@
 
 3.7 Access enforcement. Unauthenticated requests to protected endpoints are denied and logged.
 4 Fees, Payment Schedule and Currency
-4.1 Fixed fee. The total fixed fee is USD 480,000, payable in USD. No other fee applies. Documented non-refundable third-party costs at actual cost. They are reimbursable on a termination for convenience under Clause 15, are recovered once without double recovery and count toward the USD 480,000 maximum aggregate earned amount.
+4.1 Fixed fee. The total fixed fee is USD 480,000, payable in USD. No other fee applies. Documented non-refundable third-party costs at actual cost. They are reimbursable on a termination for convenience under Clause 15, are recovered once without double recovery and count toward the USD 480,000 maximum aggregate earned amount. On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that purpose; they may invoice a positive final reconciliation balance regardless of whether an unfinished milestone's scheduled payment trigger has been reached, without creating a seventh scheduled payment, deeming an unfinished milestone accepted or accelerating P6.
 
 
 
@@ -199,11 +205,11 @@
 
 
 
-4.3 Invoicing and payment terms. Each payment is invoiced after its objective trigger is satisfied. Payment remains due within 30 calendar days following receipt of a valid invoice. Amounts are fixed and exclusive of any synthetic tax placeholder.
-
-
-
-4.4 Permitted triggers. Only the six triggers above release payment. P1 is earned only under Clause 4.2(a) and is not a milestone payment. P2, P3, P4 and P5 reference only M1, M2, M3 and M4 respectively, with deemed acceptance under Clause 5 available for each. P6 is released only on Final Acceptance and complete acceptance-pack handover under Clause 5: P6 becomes eligible for invoicing immediately upon Final Acceptance, whether by an express Final Acceptance Certificate issued before the review deadline or by deemed acceptance upon expiry of the applicable review period. In all cases, M4 acceptance and complete Final Acceptance Pack delivery are mandatory prerequisites. Payment remains due within 30 calendar days following receipt of a valid invoice. No other trigger releases payment, and M5 or any later milestone is not part of the approved Blueprint.
+4.3 Invoicing and payment terms. Each ordinary scheduled payment is invoiced after its objective trigger is satisfied. On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that purpose; a valid final reconciliation additional invoice is payable within 30 calendar days after receipt. Payment of each ordinary scheduled payment remains due within 30 calendar days following receipt of a valid invoice. Amounts are fixed and exclusive of any synthetic tax placeholder.
+
+
+
+4.4 Permitted triggers. The six payment triggers P1 to P6 above govern ordinary scheduled payments. P1 is earned only under Clause 4.2(a) and is not a milestone payment. P2, P3, P4 and P5 reference only M1, M2, M3 and M4 respectively, with deemed acceptance under Clause 5 available for each. P6 is released only on Final Acceptance and complete acceptance-pack handover under Clause 5: P6 becomes eligible for invoicing immediately upon Final Acceptance, whether by an express Final Acceptance Certificate issued before the review deadline or by deemed acceptance upon expiry of the applicable review period. In all cases, M4 acceptance and complete Final Acceptance Pack delivery are mandatory prerequisites. Payment remains due within 30 calendar days following receipt of a valid invoice. On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that purpose. A positive final reconciliation balance may be invoiced regardless of whether an unfinished milestone's scheduled payment trigger has been reached; that procedure creates no seventh scheduled payment, does not deem an unfinished milestone accepted and does not accelerate P6, and retains the P1 and P6 conditions, the Credit Note, overpayment refund and USD 480,000 aggregate limits. M5 or any later milestone is not part of the approved Blueprint.
 
 
 
@@ -257,7 +263,7 @@
 6 Service Levels and Hypercare
 6.1 Hypercare period. Hypercare starts on Final Acceptance and lasts 30 calendar days. A controlled synthetic simulation under Clause 5.1 does not start the Hypercare period. 6.2 Service levels. During hypercare the test environment targets 99.0% availability, a 4-hour response to every Severity 1 incident measured from the incident's registration, and restoration of every Severity 1 incident within 1 Business Day measured from the incident's registration. The 4-hour Severity 1 response remains continuous. The one-Business-Day restoration deadline ends at the corresponding local time on the next Business Day (Europe/Berlin), excluding the registration day. 6.3 Severity 1 definition. A Severity 1 incident is total system unavailability, critical data loss or corruption, or unavailability of a critical function with no acceptable workaround. 6.4 Incident classification. The responsible Service Manager classifies each incident initially. If the classification is disputed, the higher criticality applies pending agreement between the Parties. 6.5 No service credits. No monetary service credits apply during the synthetic hypercare period; no separate monthly run fee is defined. 6.6 Continuing obligations. The SLA, incident-response, restoration and defect-remediation obligations in this clause and clause 8 remain in force.
 7 Change Control
-Changes require a written change request and an explicit written variation and may not alter the fixed Blueprint, total value, payment schedule, acceptance procedure, individual story acceptance, delivery schedule, final acceptance review, third-party cost treatment, hypercare, warranty, liability caps, retention, Severity 1 classification, order of precedence, or pro-rata rule without explicit agreement. Synthetic owner decisions B7 to B9 are recorded as a synthetic written variation under Clause 7 in SYN-COMMERCIAL-VARIATION-01; Phase 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A owner-decision record and first applied in Revision 4; Phase 5.16A owner decisions B13 to B18 are recorded in the Phase 5.16A owner-decision record and first applied in Revision 6; Phase 5.17A owner decisions B19 to B25 are recorded in the Phase 5.17A owner-decision record and first applied in Revision 7. B7 to B9 were first applied in Revision 3 and persist in every later revision; B10 to B12 were first applied in Revision 4 and persist in every later revision; B13 to B18 were first applied in Revision 6 and persist in every later revision; B19 to B25 are first applied in Revision 7 and persist in every later revision. Each decision persists in every subsequent revision. Historical decisions and audit entries are not retroactively changed. Those records are test fixtures and contain no real signature, approval or legal opinion. Phase 5.18 owner decisions CF-01 and CF-02 are recorded in the Phase 5.18 owner-decision record and first applied in Revision 8. CF-01 and CF-02 were first applied in Revision 8 and persist in every later revision.
+Changes require a written change request and an explicit written variation and may not alter the fixed Blueprint, total value, payment schedule, acceptance procedure, individual story acceptance, delivery schedule, final acceptance review, third-party cost treatment, hypercare, warranty, liability caps, retention, Severity 1 classification, order of precedence, or pro-rata rule without explicit agreement. Synthetic owner decisions B7 to B9 are recorded as a synthetic written variation under Clause 7 in SYN-COMMERCIAL-VARIATION-01; Phase 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A owner-decision record and first applied in Revision 5; Phase 5.16A owner decisions B13 to B18 are recorded in the Phase 5.16A owner-decision record and first applied in Revision 6; Phase 5.17A owner decisions B19 to B25 are recorded in the Phase 5.17A owner-decision record and first applied in Revision 7. B7 to B9 were first applied in Revision 3 and persist in every later revision; B10 to B12 were first applied in Revision 5 and persist in every later revision; B13 to B18 were first applied in Revision 6 and persist in every later revision; B19 to B25 are first applied in Revision 7 and persist in every later revision. Each decision persists in every subsequent revision. Historical decisions and audit entries are not retroactively changed. Those records are test fixtures and contain no real signature, approval or legal opinion. Phase 5.18 owner decisions CF-01 and CF-02 are recorded in the Phase 5.18 owner-decision record and first applied in Revision 8. CF-01 and CF-02 were first applied in Revision 8 and persist in every later revision.  Phase 5.20A owner decisions OD-2 and OD-3 are recorded in the Phase 5.20A owner-decision record and first applied in Revision 9. B28 is separately recorded as the source of the transferred B10 to B12 history correction: B10 to B12 were first applied in Revision 5 and that correction is applied in Revision 9; CF-01 and CF-02 remain first applied in Revision 8 and persist in every later revision. The Revision 9 changes to Clauses 4 and 15 are limited to Clauses 4.1, 4.3, 4.4 and 15.1 to 15.5 and the corresponding termination, payment_terms, payment_trigger_rule and Schedule 2 fields. Historical decisions and audit entries are not retroactively changed.
 8 Warranty
 8.1 Warranty. The Supplier warrants, for 90 calendar days from Final Acceptance, that the delivered synthetic platform conforms to the fixed Blueprint and to this SOW.
 
@@ -310,13 +316,7 @@
 
 14.5 Liability. Liability for intellectual-property infringement is allocated under Clause 9.2.
 15 Termination and Pro-Rata
-15.1 Termination for material breach. Either Party may terminate this SOW for material breach by written notice after a 30-day cure period. 15.2 Termination for convenience. The Customer may terminate for convenience on 30 days' written notice. 15.3 Earned amounts on termination for convenience. The total earned amount is the sum, without double counting, of: (a) P1 of USD 48,000 if, before the termination takes effect, the project kick-off has been held and the initial version of the agreed Blueprint has been recorded. P1 is a standalone mobilisation fee and, once both conditions are met, is fully earned and non-refundable solely due to early termination; no separate offline demonstration is required; (b) the value of milestones fully accepted before termination; (c) the pro-rata value of the unfinished milestone under Clause 15.4; (d) P6 only if Final Acceptance has occurred and the acceptance-pack transfer conditions were satisfied before termination; and (e) Documented non-refundable third-party costs at actual cost. Third-party costs are recovered once, without double recovery, and count toward the USD 480,000 maximum aggregate earned amount. The maximum aggregate earned amount is USD 480,000. The invoice cap applies to aggregate Net Invoiced after valid Credit Notes: Net Invoiced = Total Invoices − Valid Credit Notes; Maximum Net Invoiced = USD 480,000; Additional Invoice = max(0, Earned Amount − Net Invoiced). An additional invoice cannot cause the Net Invoiced cap to be breached. A Credit Note must be documented, linked to the corrected accruals and applied only once; credits and refunds are not double-counted.
-
-15.4 Pro-rata calculation. The pro-rata share equals the in-flight milestone fee multiplied by its story points accepted by the Customer in writing, divided by that milestone's total story points: M1 is USD 72,000 with 13 points; M2 is USD 96,000 with 18 points; M3 is USD 96,000 with 21 points; M4 is USD 96,000 with 21 points. Deemed acceptance for sequencing under Clause 5.1A is not written acceptance and does not count.
-
-15.5 Final reconciliation. The Supplier shall prepare and deliver the final reconciliation statement to the Customer within ten (10) Business Days following the effective date of termination for convenience. Any actual overpayment shall be refunded within thirty (30) calendar days following the earlier of the delivery of the final reconciliation statement or the expiry of that ten-Business-Day period. A late delivery of the final reconciliation statement does not extend this refund period. The final reconciliation statement tracks earned, invoiced, credited, paid and refunded amounts separately. If earned exceeds Net Invoiced, the Supplier issues an additional invoice for the difference (Additional Invoice = max(0, Earned Amount − Net Invoiced)). If they are equal, no invoice is issued. If Net Invoiced exceeds earned, the Supplier issues a Credit Note for the difference; the Credit Note reduces unpaid debt. No credit or overpayment is carried forward to any future project. The reconciliation deadline is 17:00 Europe/Berlin on the last Business Day.
-
-15.6 Earned milestone values are not reopened, but the final reconciliation and Credit Note rule apply. Schedule 2 states the same structured commercial position.
+15.1 Termination for material breach. Either Party may terminate this SOW for material breach only as follows. The 30-calendar-day cure period starts on the calendar day following documented receipt by the breaching party of a written notice identifying the material breach and the required remedy. The day of receipt is excluded. The cure period expires at 00:00 Europe/Berlin on the day immediately following day 30. Only if the breach remains uncured at expiry may the non-breaching party terminate by a separate written notice. Expiry does not automatically terminate the SOW. Clause 15.2 remains unchanged. 15.2 Termination for convenience. The Customer may terminate for convenience on 30 days' written notice. 15.3 Earned amounts on termination for convenience. The total earned amount is the sum, without double counting, of: (a) P1 of USD 48,000 if, before the termination takes effect, the project kick-off has been held and the initial version of the agreed Blueprint has been recorded. P1 is a standalone mobilisation fee and, once both conditions are met, is fully earned and non-refundable solely due to early termination; no separate offline demonstration is required; (b) the value of milestones fully accepted before termination; (c) the pro-rata value of the unfinished milestone under Clause 15.4; (d) P6 only if Final Acceptance has occurred and the acceptance-pack transfer conditions were satisfied before termination; and (e) Documented non-refundable third-party costs at actual cost. Third-party costs are recovered once, without double recovery, and count toward the USD 480,000 maximum aggregate earned amount. The maximum aggregate earned amount is USD 480,000. The invoice cap applies to aggregate Net Invoiced after valid Credit Notes: Net Invoiced = Total Invoices − Valid Credit Notes; Maximum Net Invoiced = USD 480,000; Additional Invoice = max(0, Earned Amount − Net Invoiced). An additional invoice cannot cause the Net Invoiced cap to be breached. A Credit Note must be documented, linked to the corrected accruals and applied only once; credits and refunds are not double-counted. Clauses 15.3 to 15.6 apply on a termination for convenience, govern that final reconciliation and prevail solely for that purpose. They do not alter the six scheduled payment triggers for ordinary payments, create no seventh scheduled payment, do not deem an unfinished milestone accepted and do not accelerate P6. 15.4 Pro-rata calculation. The pro-rata share equals the in-flight milestone fee multiplied by its story points accepted by the Customer in writing, divided by that milestone's total story points: M1 is USD 72,000 with 13 points; M2 is USD 96,000 with 18 points; M3 is USD 96,000 with 21 points; M4 is USD 96,000 with 21 points. Deemed acceptance for sequencing under Clause 5.1A is not written acceptance and does not count. 15.5 Final reconciliation. The Supplier shall prepare and deliver the final reconciliation statement to the Customer within ten (10) Business Days following the effective date of termination for convenience. Any actual overpayment shall be refunded within thirty (30) calendar days following the earlier of the delivery of the final reconciliation statement or the expiry of that ten-Business-Day period. A late delivery of the final reconciliation statement does not extend this refund period. The final reconciliation statement tracks earned, invoiced, credited, paid and refunded amounts separately. If earned exceeds Net Invoiced, the Supplier issues an additional invoice for the difference (Additional Invoice = max(0, Earned Amount − Net Invoiced)). A positive final reconciliation balance may be invoiced regardless of whether the unfinished milestone's scheduled payment trigger has been reached. A valid additional invoice is payable within 30 calendar days after receipt. If they are equal, no invoice is issued. If Net Invoiced exceeds earned, the Supplier issues a Credit Note for the difference; the Credit Note reduces unpaid debt. No credit or overpayment is carried forward to any future project. The reconciliation deadline is 17:00 Europe/Berlin on the last Business Day. 15.6 Earned milestone values are not reopened, but the final reconciliation and Credit Note rule apply. Schedule 2 states the same structured commercial position.
 16 Governing Law and Jurisdiction
 16.1 Governing law. This SOW is governed by the law of the Federal Republic of Germany, excluding:
 (a) the UN Convention on Contracts for the International Sale of Goods (CISG); and
@@ -912,10 +912,10 @@
         "trigger": "P6 becomes eligible for invoicing immediately upon Final Acceptance, whether by an express Final Acceptance Certificate issued before the review deadline or by deemed acceptance upon expiry of the applicable review period. In all cases, M4 acceptance and complete Final Acceptance Pack delivery are mandatory prerequisites. Payment remains due within 30 calendar days following receipt of a valid invoice."
       }
     ],
-    "payment_terms": "Each payment is invoiced after its objective trigger is satisfied. Payment remains due within 30 calendar days following receipt of a valid invoice. Amounts are fixed and exclusive of any synthetic tax placeholder.",
-    "payment_trigger_rule": "Only the six triggers above release payment. P1 is earned only under Clause 4.2(a) and is not a milestone payment. P2, P3, P4 and P5 reference only M1, M2, M3 and M4 respectively, with deemed acceptance under Clause 5 available for each. P6 is released only on Final Acceptance and complete acceptance-pack handover under Clause 5: P6 becomes eligible for invoicing immediately upon Final Acceptance, whether by an express Final Acceptance Certificate issued before the review deadline or by deemed acceptance upon expiry of the applicable review period. In all cases, M4 acceptance and complete Final Acceptance Pack delivery are mandatory prerequisites. Payment remains due within 30 calendar days following receipt of a valid invoice. No other trigger releases payment, and M5 or any later milestone is not part of the approved Blueprint.",
+    "payment_terms": "Each ordinary scheduled payment is invoiced after its objective trigger is satisfied. On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that purpose; a valid final reconciliation additional invoice is payable within 30 calendar days after receipt. Payment of each ordinary scheduled payment remains due within 30 calendar days following receipt of a valid invoice. Amounts are fixed and exclusive of any synthetic tax placeholder.",
+    "payment_trigger_rule": "Only the six triggers P1 to P6 govern ordinary scheduled payments. P1 is earned only under Clause 4.2(a) and is not a milestone payment. P2, P3, P4 and P5 reference only M1, M2, M3 and M4 respectively, with deemed acceptance under Clause 5 available for each. P6 is released only on Final Acceptance and complete acceptance-pack handover under Clause 5: P6 becomes eligible for invoicing immediately upon Final Acceptance, whether by an express Final Acceptance Certificate issued before the review deadline or by deemed acceptance upon expiry of the applicable review period. In all cases, M4 acceptance and complete Final Acceptance Pack delivery are mandatory prerequisites. Payment remains due within 30 calendar days following receipt of a valid invoice. On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that purpose. A positive final reconciliation balance may be invoiced regardless of whether an unfinished milestone's scheduled payment trigger has been reached; that procedure creates no seventh scheduled payment, does not deem an unfinished milestone accepted and does not accelerate P6, and retains the P1 and P6 conditions, the Credit Note, overpayment refund and USD 480,000 aggregate limits. A valid additional invoice is payable within 30 calendar days after receipt. M5 or any later milestone is not part of the approved Blueprint.",
     "place_of_jurisdiction": "Berlin, Germany",
-    "pro_rata_rule": "The Customer may terminate for convenience on 30 days' written notice. For the in-flight milestone, the Supplier invoices the milestone fee multiplied by story points accepted in writing by the Customer divided by the milestone's total story points; deemed acceptance for sequencing does not count as written acceptance. Documented non-refundable third-party costs at actual cost. The value of fully accepted milestones is earned and is included in the final reconciliation without double counting; earned milestone values are not reopened. The maximum aggregate earned amount and Maximum Net Invoiced are USD 480,000. Net Invoiced = Total Invoices \u2212 Valid Credit Notes; Additional Invoice = max(0, Earned Amount \u2212 Net Invoiced).",
+    "pro_rata_rule": "The Customer may terminate for convenience on 30 days' written notice. For the in-flight milestone, the Supplier invoices the milestone fee multiplied by story points accepted in writing by the Customer divided by the milestone's total story points; deemed acceptance for sequencing does not count as written acceptance. On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that purpose; a positive final reconciliation balance may be invoiced regardless of whether an unfinished milestone's scheduled payment trigger has been reached, without creating a seventh scheduled payment, deeming an unfinished milestone accepted or accelerating P6. A valid additional invoice is payable within 30 calendar days after receipt. Documented non-refundable third-party costs at actual cost. The value of fully accepted milestones is earned and is included in the final reconciliation without double counting; earned milestone values are not reopened. The maximum aggregate earned amount and Maximum Net Invoiced are USD 480,000. Net Invoiced = Total Invoices \u2212 Valid Credit Notes; Additional Invoice = max(0, Earned Amount \u2212 Net Invoiced).",
     "repeated_rejection": {
       "applies_to": [
         "individual stories",
@@ -963,38 +963,50 @@
       "synthetic_test_data": true
     },
     "revision_traceability": {
-      "current_revision_index": 7,
-      "current_revision_label": "Revision 8",
-      "current_revision_number": 8,
+      "current_revision_index": 8,
+      "current_revision_label": "Revision 9",
+      "current_revision_number": 9,
       "decision_application_history": [
         {
           "decision_group": "B7 to B9",
           "first_applied_revision": "Revision 3",
-          "persists_through": "Revision 8 and every later revision"
+          "persists_through": "Revision 9 and every later revision"
         },
         {
           "decision_group": "B10 to B12",
-          "first_applied_revision": "Revision 4",
-          "persists_through": "Revision 8 and every later revision"
+          "first_applied_revision": "Revision 5",
+          "persists_through": "Revision 9 and every later revision"
         },
         {
           "decision_group": "B13 to B18",
           "first_applied_revision": "Revision 6",
-          "persists_through": "Revision 8 and every later revision"
+          "persists_through": "Revision 9 and every later revision"
         },
         {
           "decision_group": "B19 to B25",
           "first_applied_revision": "Revision 7",
-          "persists_through": "Revision 8 and every later revision"
+          "persists_through": "Revision 9 and every later revision"
         },
         {
           "decision_group": "CF-01 and CF-02",
           "first_applied_revision": "Revision 8",
-          "persists_through": "Revision 8 and every later revision"
+          "persists_through": "Revision 9 and every later revision"
         }
       ],
       "internal_index": "0-based for backward compatibility",
       "no_retroactive_change_to_history": true,
+      "revision_9_applications_note": "B28 separately records the B10 to B12 Revision 5 history correction applied in Revision 9 (source: Phase 5.19 correction addendum; corrected intermediate c64efa0b59f360b724bc4b8acaf1d2b1e926a024cf38a02c099369dcd5f71023); OD-2 and OD-3 were first applied in Revision 9. CF-01 and CF-02 remain first applied in Revision 8.",
+      "revision_9_b28_transfer": {
+        "applied_in": "Revision 9",
+        "b10_b12_first_applied_revision": "Revision 5",
+        "corrected_intermediate_document_sha256": "c64efa0b59f360b724bc4b8acaf1d2b1e926a024cf38a02c099369dcd5f71023",
+        "finding_id": "B28",
+        "source": "Phase 5.19 correction addendum"
+      },
+      "revision_9_owner_decisions": {
+        "OD-2": "first applied in Revision 9",
+        "OD-3": "first applied in Revision 9"
+      },
       "user_facing_numbering": "1-based"
     },
     "schedule": "2",
@@ -1002,10 +1014,27 @@
     "termination_reconciliation": {
       "additional_invoice_cannot_breach_net_cap": true,
       "additional_invoice_formula": "Additional Invoice = max(0, Earned Amount \u2212 Net Invoiced)",
+      "additional_invoice_payment_days_after_receipt": 30,
       "credit_note_rule": "A Credit Note must be documented, linked to the corrected accruals and applied only once; credits and refunds are not double-counted.",
+      "cure_period": {
+        "automatic_termination_on_expiry": false,
+        "calendar_days": 30,
+        "clause": "15.1",
+        "clause_15_2_unchanged": true,
+        "exact_text": "The 30-calendar-day cure period starts on the calendar day following documented receipt by the breaching party of a written notice identifying the material breach and the required remedy. The day of receipt is excluded. The cure period expires at 00:00 Europe/Berlin on the day immediately following day 30. Only if the breach remains uncured at expiry may the non-breaching party terminate by a separate written notice. Expiry does not automatically terminate the SOW. Clause 15.2 remains unchanged.",
+        "expiry_time": "00:00 Europe/Berlin on the day immediately following day 30",
+        "receipt_day_excluded": true,
+        "separate_written_termination_notice_required": true,
+        "start_basis": "calendar day following documented receipt of a written notice identifying the material breach and the required remedy"
+      },
+      "final_reconciliation_creates_no_seventh_payment": true,
       "final_reconciliation_deadline_basis": "ten (10) Business Days following the effective date of termination for convenience",
       "final_reconciliation_deadline_business_days": 10,
+      "final_reconciliation_deems_no_milestone_accepted": true,
+      "final_reconciliation_does_not_accelerate_p6": true,
+      "final_reconciliation_prevails_solely_for_termination_for_convenience": true,
       "final_reconciliation_statement": "The Supplier shall prepare and deliver the final reconciliation statement to the Customer within ten (10) Business Days following the effective date of termination for convenience. Any actual overpayment shall be refunded within thirty (30) calendar days following the earlier of the delivery of the final reconciliation statement or the expiry of that ten-Business-Day period.",
+      "governs_ordinary_scheduled_payments_only": true,
       "late_reconciliation_does_not_extend_refund_deadline": true,
       "maximum_net_invoiced_usd": 480000.0,
       "negative_balance": "Credit Note reducing unpaid debt",
@@ -1014,7 +1043,12 @@
       "overpayment_refund_basis": "thirty (30) calendar days following the earlier of the delivery of the final reconciliation statement or the expiry of the ten-Business-Day period",
       "overpayment_refund_days": 30,
       "overpayment_refund_trigger": "amount actually paid above earned",
+      "p6_requires_m4_accepted": true,
       "positive_balance": "additional invoice for the difference",
+      "positive_balance_may_be_invoiced_regardless_of_milestone_trigger": true,
+      "pro_rata_counts_written_accepted_story_points_only": true,
+      "termination_for_convenience_exception": "On termination for convenience under Clause 15.2, Clauses 15.3 to 15.6 govern the final reconciliation and prevail solely for that purpose. A positive final reconciliation balance may be invoiced regardless of whether an unfinished milestone's scheduled payment trigger has been reached; the reconciliation creates no seventh scheduled payment, does not deem an unfinished milestone accepted and does not accelerate P6.",
+      "third_party_costs_included_once_at_actual_cost": true,
       "track_separately": [
         "earned",
         "invoiced",
@@ -1025,9 +1059,12 @@
       "zero_balance": "no invoice"
     },
     "third_party_costs": {
+      "included_once_at_actual_cost": true,
       "included_within_maximum_aggregate_earned": true,
       "maximum_aggregate_earned_usd": 480000.0,
       "no_double_recovery": true,
+      "not_a_seventh_scheduled_payment": true,
+      "part_of_final_reconciliation_on_termination_for_convenience": true,
       "statement": "Documented non-refundable third-party costs at actual cost.",
       "treatment": "reimbursed at actual cost on a termination for convenience under Clause 15"
     },
@@ -1054,7 +1091,9 @@
       "B24",
       "B25",
       "CF-01",
-      "CF-02"
+      "CF-02",
+      "OD-2",
+      "OD-3"
     ],
     "warranty_days": 90,
     "warranty_scope": "For 90 calendar days from Final Acceptance, the Supplier repairs or re-performs a notified non-conformity against the fixed Blueprint and the SOW at no additional charge. Intermediate milestone acceptance does not start the warranty.",
```

The saved Revision 8 candidate, its PDF/Word, the corrected B28 intermediate and audits 0021–0026 were read-only inputs and were not modified.
