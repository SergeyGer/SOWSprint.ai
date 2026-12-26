# Phase 5.15A owner decisions — Scenario B B10–B12

**SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL OR SIGNATURE.**

- Commercial record: `5.15A-1` (sha256 `4800b173d14e3a8ab3e145afa2ea054156b31fc4c2ab42836fccdb16b3aa6bd6`)
- Blueprint: `SOWB-BLUEPRINT-001` v1.1.0 (sha256 `5c768162fb89df3e841c443ca5d56af24880bfbd40135e54c0fd674be29c6eaf`); v1.0.0 preserved at `docs/fin-509/scenario-b/archive/technical-blueprint-v1.0.0.json`
- Prior decisions B7–B9 remain valid; historical Revisions 1–4 are unchanged.

## B10 — P1 earning trigger and permitted payment triggers

P1 of USD 48,000 is earned upon completion of both the project kick-off and the recording of the initial agreed Blueprint version. No separate offline demonstration is required.

- Linked clarification: `clar-27044a5c96ee520f`
- Implementation: Commercial payments[0].trigger, termination_reconciliation.p1.earning_statement, Clause 4.2(a), Clause 4.4, Clause 15, payment_schedule.P1, schedule_basis, assumptions_and_dependencies, Schedule 2, the synthetic sources and the PDF are synchronised from commercial record 5.15A-1. Clause 4.4 now separates the standalone P1 trigger, the P2-P5 milestone triggers and the Final-Acceptance P6 trigger.
- Verification: exact B10 text in Clause 4.2(a) and payment_schedule.P1; no separate offline-demonstration condition anywhere in the P1 trigger; Clause 4.4 clarifies P1 and P6; only P2-P5 reference M1-M4; the project calendar start is the kick-off; P1 earning requires both conditions; Schedule 2, evidence wording and the rendered PDF carry the same position

## B11 — Supplier final-reconciliation deadline and dependent refund deadline

The Supplier shall prepare and deliver the final reconciliation statement to the Customer within ten (10) Business Days following the effective date of termination for convenience. Any actual overpayment shall be refunded within thirty (30) calendar days following the earlier of the delivery of the final reconciliation statement or the expiry of that ten-Business-Day period.

- Linked clarification: `clar-973239f3b694b20c`
- Implementation: Commercial termination_reconciliation.reconciliation adds the ten (10) Business-Day Supplier deadline and the thirty (30) calendar-day earlier-of refund trigger. Clause 15.5, Schedule 2, the synthetic sources and the PDF use the exact B11 text; a late reconciliation does not extend the refund deadline. The B8 Credit Note, pro-rata, P1, P6, no-double-counting and USD 480,000 maximum are unchanged.
- Verification: exact B11 text in Clause 15.5; overpayment refund runs from the earlier of delivery or expiry of the ten-Business-Day period; late reconciliation does not extend the refund deadline; Schedule 2 carries the same deadline and basis; Credit Note, positive/zero/negative balances, no carry-forward and USD 480,000 cap retained

## B12 — SOWB-13 hypercare-visibility demonstration and M4 objective

A controlled synthetic simulation of a future Hypercare start within the M4 demonstration, in an isolated test context, may be used to confirm the SOWB-13 acceptance criteria before M4 acceptance. The simulation must not start actual Hypercare or Warranty, create Final Acceptance, trigger P5 or P6, alter production records or call external integrations. Final Acceptance remains the sole start point for Hypercare and Warranty.

- Linked clarification: `none`
- Implementation: The fixed Blueprint v1.1.0 changes the M4 objective and the SOWB-13 criterion. Clause 5.1, Clause 6.1, Clause 8.2, Clause 7, the structured acceptance process, Schedule 1, Schedule 2, the synthetic sources and the PDF record the isolated controlled synthetic simulation. The simulation does not start actual Hypercare or Warranty, create Final Acceptance, trigger P5 or P6, alter production records or call external integrations. Final Acceptance remains the sole start point.
- Verification: Blueprint v1.0.0 archived byte-for-byte; v1.1.0 carries SHA-256 and change history; M4 objective no longer requires completion of Hypercare; SOWB-13 criterion uses a controlled synthetic simulation in an isolated test context; Clause 5/6/8 and Schedule 1/2 state the prohibited effects and sole start point; scope, four milestones, 13 stories, 73 story points, 16-week timeline and cost unchanged
