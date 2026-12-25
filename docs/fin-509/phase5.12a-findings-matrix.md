# Phase 5.12A — findings and commercial-integrity matrix

**Synthetic demonstration policy — not real legal advice.** Revision 7 is a candidate only: not audited by a paid call, not accepted, not working and not published.

Run `run-0627ffc6a2ac` · Blueprint `TECH-BLUEPRINT-DEMO-FIN-001` version `1.2` · document SHA-256 `1e87f893f9c67c9ae12ecef8aece49f9a38ae9f83170727a347bc4b9755435ce`

## Owner decision coverage A1 to A8

| ID | Decision | Status |
|---|---|---|
| A1 | Definition of Done, product-owner acceptance and payment entitlement | implemented_in_revision_7_candidate |
| A2 | Availability 99.5% monthly as a confirmed mandatory demo metric | confirmed_for_synthetic_demo |
| A3 | Service credits confirmed and calculated automatically | confirmed_for_synthetic_demo |
| A4 | Clause 4.6(d) shared, external and disputed causes | implemented_in_revision_7_candidate |
| A5 | Clause 23.3 Success Measurement Report on Customer termination without Vendor breach | implemented_in_revision_7_candidate |
| A6 | Clause 10.2(h) audit rights | implemented_in_revision_7_candidate |
| A7 | Legal confirmations remain separate and are never simulated | recorded_no_gate_closed |
| A8 | Deterministic Revision 7 candidate preparation | candidate_only_not_audited_not_working |

## Phase 5.11 findings and open decisions

| ID | Source | Decision | Treatment | Status |
|---|---|---|---|---|
| P511-A2-F1 | Phase 5.11 audit 2 finding 1 | A1 | Blueprint v1.2 removes the product-owner item from the technical Definition of Done; product-owner acceptance is part of milestone business acceptance; Clause 3.2 and Clause 6 separate technical readiness, completion, demonstration, business acceptance and payment entitlement. | addressed_in_revision_7_candidate |
| P511-A1-F4 | Phase 5.11 audit 1 finding 4 | A2, A3 | 99.5% monthly availability and the EUR 500 / EUR 3,000 service-credit terms are confirmed for the synthetic demonstration and calculated automatically; all Customer-confirmation fallback wording is removed. | addressed_in_revision_7_candidate |
| P511-A2-F2 | Phase 5.11 audit 2 finding 2 | A2 | REL-3, the availability NFR, Clause 18.2, Clause 21.6, Schedule 4, assumptions and notes now state the same confirmed mandatory 99.5% monthly target. | addressed_in_revision_7_candidate |
| P511-A2-F3 | Phase 5.11 audit 2 finding 3 | A6 | The annual audit is retained and additional reasonably necessary audits are allowed on indications of non-compliance, after personal-data incidents, to verify Article 28 or at a supervisory authority's request; urgent mandatory audits override the notice period. | addressed_in_revision_7_candidate |
| P511-A2-F4 | Phase 5.11 audit 2 finding 4 | A4 | Undisputed parts are paid on time; Steering Committee review within 5 Business Days; predefined independent-expert appointment; determination within 10 Business Days after appointment; no automatic 100% payment. | addressed_in_revision_7_candidate |
| P511-A2-F5 | Phase 5.11 audit 2 finding 5 | A5 | Clause 23.3(c) states EUR 6,000 for a compliant delivered report and four objectively completed and delivered components at EUR 1,500 / 25% each; no double payment and a EUR 6,000 ceiling. | addressed_in_revision_7_candidate |
| P511-OPEN-5 | Phase 5.11 report open owner decision 5 | A3 | Confirmed for the synthetic demo; automatic formula, calendar-month cap, exclusions, partial-month rule and termination rights synchronised; boundary tests added. | addressed_in_revision_7_candidate |
| P511-LEGAL | Phase 5.11 open legal gates | A7 | No legal gate is closed, no approval is simulated and signature eligibility remains blocked until mandatory conditions are met. | remains_open_not_simulated |

## Commercial integrity checks

| Check | Result | Detail |
|---|---|---|
| six_payments | PASS | count=6; percentages=[15.0, 20.0, 25.0, 15.0, 20.0, 5.0]; amounts-from-names=[18000, 24000, 30000, 18000, 24000, 6000] |
| percentages_sum_100 | PASS | sum=100.0 |
| total_value_eur_120000 | PASS | Schedule 1 total_eur=120000; schedule amounts=[18000, 24000, 30000, 18000, 24000, 6000]; name amounts=[18000, 24000, 30000, 18000, 24000, 6000] |
| schedule1_amounts_and_percentages_match_payments | PASS | schedule amounts=[18000, 24000, 30000, 18000, 24000, 6000]; schedule percentages=[15, 20, 25, 15, 20, 5] |
| amounts_equal_percentage_of_total | PASS | pairs=[(18000, 15.0), (24000, 20.0), (30000, 25.0), (18000, 15.0), (24000, 20.0), (6000, 5.0)] |
| payment_names_and_order_preserved | PASS | payment names and order are identical to Revision 1 |
| payment_non_trigger_fields_preserved | PASS | all non-trigger payment fields byte-identical |
| payment_trigger_mechanics_present | PASS | M1–M5 triggers remain acceptance-bound; the report trigger remains Clause 4/4.6-bound |
| clause_7_total_value | PASS | Clause 7.1 and the executive summary state EUR 120,000 |
| liability_caps_unchanged | PASS | Schedule 5 cap values are unchanged from Revision 1 |
| clause_22_liability_amounts_unchanged | PASS | Clause 22 monetary figures unchanged |
| service_credit_amounts_unchanged | PASS | Clause 18.8 and Schedule 4 service-credit amounts unchanged |
| currency_eur_only | PASS | no non-EUR monetary amount; currency field unchanged/absent |
| distinct_eur_amounts_reconciled_for_a5_components | PASS | only the four A5 report components introduce EUR 1,500; all earlier EUR amounts remain |
| distinct_percentages_reconciled_for_a5_components | PASS | only the 25% A5 report-component allocation is new; all earlier percentages remain |
| pro_rata_methodology_preserved | PASS | Clause 23 pro-rata basis and 15-Business-Day notice preserved |
| amount_usd_remains_null | PASS | amount_usd fields remain null; EUR amounts are checked from Schedule 1 and payment names |
| total_value_usd_schema_field_unchanged | PASS | the null total_value_usd field is unchanged; this is a schema check, not evidence of the EUR 120,000 value |
| single_success_report_payment | PASS | the six-payment schedule still contains exactly one EUR 6,000 report payment |
| report_fee_components_are_1500_each | PASS | Clause 23.3(c) has four 25% components valued at EUR 1,500 and a EUR 6,000 ceiling |
| report_fee_no_double_payment | PASS | Clause 4.6(f), Clause 23.3(c) and payment trigger 6 exclude double recovery |
| report_fee_no_payment_for_unperformed_obligations | PASS | no payment for unperformed Vendor obligations |
| no_automatic_100_percent_disputed_payment | PASS | Clause 4.6(d) and trigger 6 prohibit automatic payment of 100% of a disputed amount |
| blueprint_v12_identity_and_technical_schedule | PASS | Schedule 6 carries Blueprint identifier, version 1.2 and SHA-256 and no commercial fields |

## Previously fixed defects (recurrence controls)

| Control | Result | Detail |
|---|---|---|
| R1 — completion and acceptance separated; all AC plus DoD required | PASS | Clause 3 carries the completion/acceptance separation and the mandatory per-story criteria and Definition of Done for Revision 7. |
| R2 — per-milestone acceptance; business use is not acceptance | PASS | Clause 6 keeps the per-milestone decision and rejects acceptance by use. |
| R3 — employee identification prohibition reconciled with the GDPR access workflow | PASS | Clause 13.8 and Clause 2.2 preserve the restricted access workflow. |
| R4 — bespoke foreground IP rights with an assignment/rights-of-use fallback | PASS | Clause 20.2 keeps the exclusive rights and the assignment fallback. |
| R5 — DPO/Compliance Lead approvals remain; commercial cap confirmation does not close legal review | PASS | The approval elements remain; LG-3 legal review and signature eligibility remain open. |
| R6 — Confidential Information defined by nature/circumstances | PASS | Clause 19.1 keeps the definition and exclusions. |
| R7 — Clause 6 no material-criteria regression | PASS | Clause 6 now requires all mandatory criteria and only records minor observations after they are met. |
| R8 — Blueprint version 1.2 bound and change-controlled | PASS | Blueprint v1.2 is attached as Schedule 6 and bound to the pro-rata calculation; any change requires a new revision. |
| R9 — LG-4 usage analytics gate | PASS | Clause 13.5 keeps production usage analytics disabled until the applicable confirmation. |
| R10 — Effective Date is the last signature date, not generation | PASS | Clause 3 carries the completion/acceptance separation and the mandatory per-story criteria and Definition of Done for Revision 7. |
| R11 — Clause 10.2(b) immediate notification and lawful resumption | PASS | Clause 3 carries the completion/acceptance separation and the mandatory per-story criteria and Definition of Done for Revision 7. |
| R12 — LG-1 / LG-2 / GDPR approvals remain open and not simulated | PASS | Clause 3 carries the completion/acceptance separation and the mandatory per-story criteria and Definition of Done for Revision 7. |

## Legal gates (not closed, not simulated)

- **LG-1 — Sub-processor authorisation** (OPEN): No sub-processor is authorised. Prior written Customer approval with legal name, location, purposes, data categories and authority is required before any sub-processor handles Customer Personal Data.
- **LG-2 — AI Act risk classification and production approval** (OPEN): The risk classification, responsibility allocation, blocker closure evidence and written Compliance Lead confirmation remain outstanding; production usage remains blocked.
- **LG-3 — Liability-cap commercial confirmation and legal applicability** (OPEN_LEGAL_REVIEW): Commercial parameters are confirmed by the synthetic owner for this synthetic demonstration only. Qualified legal review of applicability remains pending and signature eligibility remains blocked until mandatory conditions are met.
- **LG-4 — Works council agreement, conciliation-committee decision or legally reviewed non-applicability justification** (OPEN): Usage analytics remains disabled in production until the Customer provides the applicable agreement, decision or documented and legally reviewed justification. No agreement or decision is invented or simulated.
- **LG-5 — Warranty and statutory limitation interaction** (OPEN_LEGAL_REVIEW): The 90-day contractual Warranty Period and severity-based fix times are confirmed commercial terms for the demo. Qualified legal review of their interaction with statutory rights and limitation periods remains pending.
- **LG-6 — Governing-law and mandatory-law applicability** (OPEN_LEGAL_REVIEW): German law and Berlin court jurisdiction are confirmed demo parameters subject to mandatory law. Qualified legal review of applicability, including mandatory-law questions, remains pending.

## Result

All Phase 5.12A deterministic checks passed: **True**. Revision 7 remains a candidate; Revision 1 remains the working revision.
