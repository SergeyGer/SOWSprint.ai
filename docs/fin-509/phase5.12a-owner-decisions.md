# Phase 5.12A — owner decisions A1 to A8 for the synthetic SOW scenario

**Synthetic demonstration policy — not real legal advice.** These are versioned records that refine the stated customer answers and prior owner decisions. They do not determine any real contract, do not confirm legal applicability and do not replace qualified legal advice. No Customer approval, DPO confirmation, Compliance Lead sign-off or legal sign-off is simulated. All previous decisions remain valid.

Run `run-0627ffc6a2ac` · record version `5.12A-1` · working **Revision 1** · Revision 7 candidate prepared offline · **$0 additional spend in this file.**

| ID | Topic | Refines answers / decisions | Findings refined | Status |
|---|---|---|---|---|
| A1 | Definition of Done, product-owner acceptance and payment entitlement | clar-323b50ff0748e6ea, clar-ad69c1e5bea8c09c, OD-8, OD-9 | phase5.11 audit-2 finding 1 (DoD / product-owner acceptance) | implemented_in_revision_7_candidate |
| A2 | Availability 99.5% monthly as a confirmed mandatory demo metric | — | phase5.11 audit-1 finding 4 (availability / service-credit ambiguity), phase5.11 audit-2 finding 2 (availability target vs Blueprint REL-3) | confirmed_for_synthetic_demo |
| A3 | Service credits confirmed and calculated automatically | — | phase5.11 audit-1 finding 4 (service-credit no-credit fallback), phase5.11 open owner decision 5 (service-credit confirmation) | confirmed_for_synthetic_demo |
| A4 | Clause 4.6(d) shared, external and disputed causes | clar-cc97f81c4a5bbb0d, clar-0ebadc4b9000ef47, OD-5 | phase5.11 audit-2 finding 4 (Clause 4.6(d) disputed-cause fallback) | implemented_in_revision_7_candidate |
| A5 | Clause 23.3 Success Measurement Report on Customer termination without Vendor breach | clar-2f49050f177f1b51, clar-cc97f81c4a5bbb0d, OD-5 | phase5.11 audit-2 finding 5 (Clause 23.3 success-report fee) | implemented_in_revision_7_candidate |
| A6 | Clause 10.2(h) audit rights | clar-9bbfd39d702b5748, OD-15 | phase5.11 audit-2 finding 3 (Clause 10.2(h) audit rights) | implemented_in_revision_7_candidate |
| A7 | Legal confirmations remain separate and are never simulated | clar-9bbfd39d702b5748, OD-1, OD-2, OD-3, OD-6, OD-7, OD-10, OD-11, OD-14, OD-15 | phase5.11 open legal gates LG-1 to LG-4 and DPO approvals | recorded_no_gate_closed |
| A8 | Deterministic Revision 7 candidate preparation | OD-1, OD-2, OD-3, OD-4, OD-5, OD-6, OD-7, OD-8, OD-9, OD-10, OD-11, OD-12, OD-13, OD-14, OD-15 | phase5.11 open owner decisions 1 to 5 | candidate_only_not_audited_not_working |

## Decision details

### A1 — Definition of Done, product-owner acceptance and payment entitlement

Issue Blueprint v1.2 while preserving version 1.0 and 1.1 with their SHA-256 values and change history. Separate technical story readiness, completion of Acceptance Criteria and technical Definition of Done, demonstration, milestone business acceptance by the Customer and entitlement to the corresponding payment. Remove the mandatory product-owner decision at the demonstration from the technical story-completion criteria and move it to business acceptance; all objective technical criteria remain mandatory. Keep the 10-Business-Day review, written reminder, additional 5-Business-Day period and deemed acceptance only when all mandatory conditions are met and no reasoned rejection was given. Customer silence cannot cure unmet technical criteria or mandatory legal approvals. Remove the circularity where milestone completion required product-owner acceptance while acceptance required a completed milestone. Keep 30 stories, 163 story points, five milestones, cost and duration.

- **Implementation:** Blueprint v1.2 Definition of Done (five objective technical items; product-owner item removed); Clauses 3.2, 3.3, 6.1, 6.2, 6.4 and 6.9; structured acceptance_process; payment triggers M1–M5; Schedule 1; Schedule 6; compliance notes; PDF. Clauses 1, 2, 3, 6 and 23 reference Blueprint v1.2.
- **Legal gate:** None added; mandatory legal and regulatory approvals remain separate and unaffected.
- **Commercial change:** no

### A2 — Availability 99.5% monthly as a confirmed mandatory demo metric

Confirm 99.5% monthly availability as a mandatory metric for the synthetic demonstration. Remove wording that it is preliminary or requires renewed commercial confirmation. Keep the existing measurement methods and exclusions. The post-launch actual availability result remains separate and is not an M5 acceptance condition.

- **Implementation:** Blueprint REL-3 acceptance criteria and availability NFR; Clauses 3.3, 5, 18.2 and 21.6; Schedule 4; assumptions; compliance notes; Schedule 6; PDF. Availability is no longer a Customer confirmation dependency under Clause 5(g).
- **Legal gate:** None added; measurement, exclusions and statutory rights remain unaffected.
- **Commercial change:** no

### A3 — Service credits confirmed and calculated automatically

Confirm EUR 500 for each full 0.1 percentage point below the agreed SLA, a maximum of EUR 3,000 per calendar month, the agreed downtime exclusions and the existing termination rights. Confirm that the credits are calculated automatically and require no separate Customer confirmation. Add automatic calculation tests including boundary values, a partial month and the maximum compensation.

- **Implementation:** Clauses 5(g), 18.8 and 21.6; Schedule 4 rate, cap, formula, partial-month and termination-rights fields; compliance notes; deterministic calculate_service_credit function; tests. No change to EUR 120,000 or the six payments.
- **Legal gate:** None added; the sole-financial-remedy wording and termination rights are preserved.
- **Commercial change:** no

### A4 — Clause 4.6(d) shared, external and disputed causes

Undisputed parts are paid on time. The Steering Committee reviews a written escalation within 5 Business Days. If no agreement is reached, the disputed part is referred to an independent expert who determines it within 10 Business Days after appointment under a predefined appointment mechanism that applies absent party agreement. The expert allocates the disputed amount on the documented performance, causes of data unavailability and party responsibility. Keep the prior Customer-dependency and Vendor-failure rules. No automatic payment of 100% of a disputed amount merely because no decision is reached.

- **Implementation:** Clause 4.6(d) and 4.6(f); payment trigger 6; compliance notes; PDF. Clauses 4.6(b) and 4.6(c) are preserved. The predefined mechanism uses the President of the Chamber of Commerce and Industry for Berlin, with the DIS sole-expert appointment procedure as fallback.
- **Legal gate:** No legal applicability is asserted for the expert mechanism; no new citation is added.
- **Commercial change:** no

### A5 — Clause 23.3 Success Measurement Report on Customer termination without Vendor breach

A fully prepared, delivered and compliant Success Measurement Report is EUR 6,000, subject to Clause 4.6. A partially completed report pays the objectively completed and delivered components: data preparation and validation 25% / EUR 1,500; monthly-close performance analysis 25% / EUR 1,500; adoption metrics analysis 25% / EUR 1,500; final report preparation and delivery 25% / EUR 1,500. Unavailable metrics follow the prior documentation and allocation rules. No double payment, no payment for unperformed Vendor obligations, and the total never exceeds EUR 6,000. The overall contract budget remains EUR 120,000.

- **Implementation:** Clause 23.3(c); Clause 4.6(f); termination summary; payment trigger 6; compliance notes; PDF. The EUR 6,000 is the same report fee as the payment schedule, not an additional fee.
- **Legal gate:** No new legal gate; the provision is a contractual payment allocation.
- **Commercial change:** yes

### A6 — Clause 10.2(h) audit rights

Keep the ordinary annual audit schedule. Additionally allow reasonably necessary audits where there are indications of non-compliance, after personal-data incidents, to verify Article 28 GDPR obligations, or at a competent supervisory authority's request. The standard prior-notice period must not prevent or delay an urgent mandatory audit.

- **Implementation:** Clause 10.2(h); structured data_protection field; compliance notes; PDF. No new citation is added.
- **Legal gate:** No legal approval is asserted; qualified legal review of the audit terms remains part of the separate legal conditions.
- **Commercial change:** no

### A7 — Legal confirmations remain separate and are never simulated

LG-1 to LG-4, qualified legal review and the actual Customer DPO confirmations remain separate conditions. Never simulate them. Revision 7 closes no legal gate and records no legal confirmation, DPO approval, Compliance Lead sign-off or legal-counsel confirmation.

- **Implementation:** Owner-decision record, legal-gates block, compliance notes and Schedule 5 retain the separate statuses. LG-3 legal review remains pending and signature eligibility remains blocked.
- **Legal gate:** LG-1 OPEN; LG-2 OPEN; LG-3 legal review pending; LG-4 OPEN; qualified legal review and actual Customer DPO approvals remain open conditions.
- **Commercial change:** no

### A8 — Deterministic Revision 7 candidate preparation

Build Revision 7 deterministically from the Revision 1 lineage and the confirmed Revision 6 content carried forward, with preserved lineage and versioned A1 to A7 decisions. Keep Revisions 1 to 6 unchanged. Revision 7 remains a candidate: not audited by any paid call, not accepted, not working. Preserve all prior confirmed fixes and commercial protections: EUR 120,000; six payments 18/24/30/18/24/6k; 100%; pro-rata rules; confirmed demo caps with legal review pending; Schedule 6 Blueprint v1.2; all six appendices in the PDF.

- **Implementation:** Phase 5.12A deterministic builder, templates, validations, Revision 7 candidate JSON and PDF with six appendices, diffs, findings/commercial matrix, Blueprint v1.2 artifact, regression tests and report. No revision row is inserted; no historical row or artifact is modified.
- **Legal gate:** No gate closed and no approval or publication requested.
- **Commercial change:** no

## Blueprint identity and history

- Identifier: `TECH-BLUEPRINT-DEMO-FIN-001`
- Version: `1.2`
- SHA-256: `e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb`
- Previous version: `1.1` (`7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae`)
- Baseline version: `1.0` (`e456fe3bc03d8830156e1df0f9c29433f69f233b5b76b93ad283a4a7b91818b2`)

- Version 1.0 — `e456fe3bc03d8830156e1df0f9c29433f69f233b5b76b93ad283a4a7b91818b2` — Phase 5.10 Technical Blueprint baseline — superseded; preserved for history
- Version 1.1 — `7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae` — Phase 5.11 Revision 6 Schedule 6 — superseded by version 1.2; preserved for history

## Legal separation

- LG-1 sub-processor authorisation remains OPEN
- LG-2 AI Act risk classification and production approval remain OPEN
- LG-3 legal applicability of the liability caps remains pending; signature eligibility remains blocked
- LG-4 Works Council agreement, conciliation-committee decision or legally reviewed non-applicability justification remains OPEN
- qualified legal review remains a separate condition
- actual Customer DPO confirmations of the records of processing register and retention schedule are not simulated
- Customer Compliance Lead AI Act sign-off and Customer Legal Counsel review are not simulated

## Legal gates still open

- **LG-1 — Sub-processor authorisation** (OPEN): No sub-processor is authorised. Prior written Customer approval with legal name, location, purposes, data categories and authority is required before any sub-processor handles Customer Personal Data.
- **LG-2 — AI Act risk classification and production approval** (OPEN): The risk classification, responsibility allocation, blocker closure evidence and written Compliance Lead confirmation remain outstanding; production usage remains blocked.
- **LG-3 — Liability-cap commercial confirmation and legal applicability** (OPEN_LEGAL_REVIEW): Commercial parameters are confirmed by the synthetic owner for this synthetic demonstration only. Qualified legal review of applicability remains pending and signature eligibility remains blocked until mandatory conditions are met.
- **LG-4 — Works council agreement, conciliation-committee decision or legally reviewed non-applicability justification** (OPEN): Usage analytics remains disabled in production until the Customer provides the applicable agreement, decision or documented and legally reviewed justification. No agreement or decision is invented or simulated.
- **LG-5 — Warranty and statutory limitation interaction** (OPEN_LEGAL_REVIEW): The 90-day contractual Warranty Period and severity-based fix times are confirmed commercial terms for the demo. Qualified legal review of their interaction with statutory rights and limitation periods remains pending.
- **LG-6 — Governing-law and mandatory-law applicability** (OPEN_LEGAL_REVIEW): German law and Berlin court jurisdiction are confirmed demo parameters subject to mandatory law. Qualified legal review of applicability, including mandatory-law questions, remains pending.

## Commercial protections

- Total contract value: EUR 120,000
- Six payments (EUR): [18000, 24000, 30000, 18000, 24000, 6000]
- Percentages: [15.0, 20.0, 25.0, 15.0, 20.0, 5.0] (100%)
- Liability caps (EUR): {'general': 120000, 'data_protection_and_transfers': 240000, 'confidentiality_and_ip': 240000}
- Success report fee: EUR 6,000; components: {'data_preparation_and_validation': 1500, 'monthly_close_performance_analysis': 1500, 'adoption_metrics_analysis': 1500, 'final_report_preparation_and_delivery': 1500}
- Total and six-payment schedule unchanged: yes

External writes: 0. No model, network or paid call was made while creating this record.
