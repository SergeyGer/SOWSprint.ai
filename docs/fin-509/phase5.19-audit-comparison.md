# Phase 5.19 — consolidated Revision 8 audit comparison

- Document SHA-256: `58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d`
- Audit group: `audit-group-44cf6f11bc2ee5c4`
- Revision status: **rejected**
- All three audits pass: **False**
- Consolidated unique findings: **2**

## Audits

| # | Role | Entry | Execution | Quality | Candidate Acceptance | Findings | Grounding | Hallucination | Cost USD |
|---|---|---|---|---|---|---:|---:|---:|---:|
| 1 | primary | `0022-audit-f2d51a2ab527fc2d` | PASS | FAIL | REJECTED | 1 | 1.0 | 0.0 | 0.064185 |
| 2 | diagnostic | `0024-audit-f2d51a2ab527fc2d` | PASS | FAIL | ACCEPTED | 2 | 1.0 | 0.0 | 0.015186 |
| 3 | diagnostic | `0026-audit-f2d51a2ab527fc2d` | PASS | PASS | ACCEPTED | 0 | 1.0 | 0.0 | 0.007651 |

## Consolidated unique findings

### REV8-FINDING-01 — payment_trigger_termination_reconciliation

- Classification: **newly detected existing**
- Origin statuses: `['Uncertain']`
- Sources: ['diagnostic', 'primary'] (audits [1, 2])
- Severity: ['high', 'medium']
- Locations: ['4, 15 and Schedule 2', '4, 15, Schedule 2']
- Descriptions:
  - The rule that only the six scheduled triggers release payment conflicts with the termination entitlement to invoice the pro-rata value of an unfinished milestone and eligible third-party costs. For example, the Customer could argue that no P3 payment is due after termination because M2 was not accepted, even though some M2 story points were accepted in writing.
  - The payment rule says only the six scheduled triggers release payment, but termination reconciliation permits an invoice for accepted story points in a milestone that has not reached its scheduled acceptance trigger. A party could dispute whether that termination invoice is payable.

### REV8-FINDING-02 — termination_cure_period

- Classification: **newly detected existing**
- Origin statuses: `['Uncertain']`
- Sources: ['diagnostic'] (audits [2])
- Severity: ['medium']
- Locations: ['15']
- Descriptions:
  - The material-breach termination clause specifies a 30-day cure period but does not identify the event starting it. The parties could disagree about whether the period expired before termination.

## CF-01 / CF-02 confirmation

- Preflight reproduced on Revision 7 and green on Revision 8: **True**
- Candidate deterministic resolution: **True**
- Audit findings in CF-01/CF-02 families: **0**
- Confirmed: **True**

## Discrepancies across audits

- finding_count_mismatch: audit 1 reported 1 finding(s); audit 2 reported 2 finding(s).
- finding_count_mismatch: audit 1 reported 1 finding(s); audit 3 reported 0 finding(s).
- document_quality_verdict_discrepancy: audit 1 quality FAIL; audit 3 quality PASS.
- finding_count_mismatch: audit 2 reported 2 finding(s); audit 3 reported 0 finding(s).
- document_quality_verdict_discrepancy: audit 2 quality FAIL; audit 3 quality PASS.
- severity_discrepancy: severity varies across audits: ['high', 'medium'] for sources [1, 2].

> SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.
