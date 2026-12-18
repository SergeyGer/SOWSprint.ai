# Operations Analytics Dashboard — Nordwind Logistics GmbH

Nordwind Logistics GmbH (Berlin) is requesting a fixed-scope Statement of Work for an **Operations Analytics
Dashboard** covering its **six distribution centres**. The dashboard replaces the monthly spreadsheet pack used by
the operations leadership team with **aggregated operational reporting** refreshed daily.

## Scope

- Read-only integration with the existing warehouse management system (WMS), the transport management system (TMS)
  and the finance ERP. No write-back to any source system and no change to source-system data.
- Aggregated operational metrics only: volumes handled, on-time dispatch, dock utilisation and cost per shipment,
  shown by distribution centre and by week.
- **No predictive analytics, no forecasting models and no individual employee monitoring or productivity scoring.**
  All reporting is at distribution-centre level or above; minimum group size for any reported cell is ten.
- Role-based access: operations leadership (all centres), centre managers (their centre only), finance analysts
  (cost views only).

## Delivery

- Twelve-week delivery schedule in four milestones:
  - **M1 (weeks 1–2):** discovery and data mapping for the three source systems; signed data dictionary.
  - **M2 (weeks 3–5):** read-only integration and daily refresh pipeline, including data-quality checks.
  - **M3 (weeks 6–9):** dashboard for volumes, on-time dispatch, dock utilisation and cost per shipment; role-based access.
  - **M4 (weeks 10–12):** user acceptance testing, documentation and handover.
- Fixed budget: **EUR 120,000**.
- Acceptance is measured against these criteria, each verified at its milestone: (AC-1) daily refresh completes by
  06:00 for all six centres on 10 consecutive business days; (AC-2) the 12-week operations report reconciles to the
  finance ERP within 1% variance; (AC-3) role-based access verified for all three roles; (AC-4) the data dictionary
  and runbook are signed off at handover.

## Security, compliance and commercial obligations

- Processing is limited to **aggregated operational data**. No personal data of employees or customers is processed;
  the supplier must not attempt re-identification.
- The supplier may engage a sub-processor only with the customer's **prior written authorisation** and under data
  protection obligations equivalent to this contract.
- The customer's confidentiality obligations cover all non-public information disclosed during the engagement;
  confidential information must be defined in the contract.
- Liability is capped at the contract value and applies **mutually**, except for breach of confidentiality,
  data-protection breach and wilful misconduct.
- The supplier provides a warranty that the delivered dashboard conforms to the agreed requirements, and a service
  level of 99.5% availability during the support period, with service credits.
- Either party may terminate for convenience on 30 days' written notice; the customer pays for work accepted up to
  the termination date.
- Invoicing is tied to milestone acceptance: 30% on M1, 30% on M2, 25% on M3 and 15% on M4.
- This contract is governed by German law and the courts of Berlin. The supplier's personnel working on the
  engagement must hold valid EU work authorisations.

## Clarified commercial and legal requirements (customer-provided, binding)

These points are confirmed by the customer and must be reflected literally in the contract:

- **Four milestones only — M1, M2, M3 and M4.** There is no M5. The ten-business-day refresh proof is part of
  M4 acceptance and of the M4 payment condition; support and hypercare after M4 are part of M4, not a further
  milestone. Invoicing: 30% on M1, 30% on M2, 25% on M3 and 15% on M4, each payable on acceptance of that
  milestone.
- **Daily publication:** the dashboard must publish by 06:00 (Central European Time) on each business day. A
  refresh alert must fire at 05:30 if the refresh has not completed. The ten-business-day proof verifies exactly
  this requirement.
- **DPIA:** the data protection impact assessment must be completed and signed before any extraction or
  processing of data begins.
- **Defects:** define Severity 1 and Severity 2 defects with concrete response and fix times, and state how they
  affect acceptance and deemed acceptance.
- **Effective date:** the effective date is the date of last signature. There is no other fixed date.
- **Confidential Information:** all non-public information disclosed in connection with the engagement, with the
  usual exclusions for information that is public, already known, independently developed or lawfully received
  from a third party.
- **User access:** the supplier may store dashboard user account identifiers and access logs strictly for
  authentication and role-based access control. Employee monitoring and productivity scoring are prohibited.
  The prohibition on employee personal data does not apply to these access identifiers.
- **IP:** the customer receives all Foreground IP; if any right cannot be assigned under German law, the supplier
  grants the customer an exclusive, perpetual, royalty-free licence to use it.
- **Data-subject requests:** act without undue delay and in any event within the stated maximum period.
- **Transfers:** any transfer outside the EU/EEA uses the EU Standard Contractual Clauses and a transfer impact
  assessment; the data-protection summary and the transfer clause name the same mechanism.
- **End of term:** "end of the Services" means the end of the support/hypercare period after M4 acceptance;
  return/deletion and log-retention obligations run from that date.
- **Stack:** the supplier uses the principal implementation stack in its proposal (React dashboard, Python
  FastAPI backend, PostgreSQL system of record) or agreed equivalents identified in the SOW.
