# Phase 5.19 — discrepancy analysis (Revision 8)

- Revision status: **rejected**
- All three audits pass: **False**
- Document SHA-256: `58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d`

## A. Real document defects

### REV8-FINDING-01 — payment_trigger_termination_reconciliation
- Classification: newly detected existing
- Sources: [1, 2]
- Severity: ['high', 'medium']
- Locations: ['4, 15 and Schedule 2', '4, 15, Schedule 2']
- The rule that only the six scheduled triggers release payment conflicts with the termination entitlement to invoice the pro-rata value of an unfinished milestone and eligible third-party costs. For example, the Customer could argue that no P3 payment is due after termination because M2 was not accepted, even though some M2 story points were accepted in writing.
- The payment rule says only the six scheduled triggers release payment, but termination reconciliation permits an invoice for accepted story points in a milestone that has not reached its scheduled acceptance trigger. A party could dispute whether that termination invoice is payable.
- Basis: reported by 2 audit(s); the quoted wording and referenced clauses are unchanged from Revision 7, so this is pre-existing wording newly detected rather than a Revision 8 regression

### REV8-FINDING-02 — termination_cure_period
- Classification: newly detected existing
- Sources: [2]
- Severity: ['medium']
- Locations: ['15']
- The material-breach termination clause specifies a 30-day cure period but does not identify the event starting it. The parties could disagree about whether the period expired before termination.
- Basis: reported by 1 audit(s); the quoted wording and referenced clauses are unchanged from Revision 7, so this is pre-existing wording newly detected rather than a Revision 8 regression

## B. Possible false positives

None.
## C. Questions requiring owner decision

### OD-1 — owner decision
- Question: Authorise (or decline) a new versioned Revision 9 / targeted repair phase for the preserved Revision 8 findings. Phase 5.19 authorises no further paid call, repair or regeneration.

### OD-2 — owner decision
- Question: Decide whether the protected P1-P6 payment-trigger wording may be varied by a synthetic owner variation so Clause 4.4 and Schedule 2 expressly preserve the Clause 15 termination reconciliation.

### OD-3 — owner decision
- Question: Decide whether Clause 15.1 should state the event that starts the 30-day cure period (for example receipt of a written breach notice).

### OD-4 — owner decision
- Question: Decide how the two local open clarification requests created by the audit findings should be answered or dispositioned. Phase 5.19 does not authorise customer contact.

> SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.
