# Phase 5.17A owner decisions — Scenario B B19–B25

**SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL OR SIGNATURE.**

- Commercial record: `5.17A-1` (sha256 `f061c0080bc2315d0d3134906db7b81f8bab7bdbd75da66dd2008b87683fd6d5`)
- Blueprint: `SOWB-BLUEPRINT-001` v1.3.0 (sha256 `eb1d8f063d2ec1d92d6a524b2c2a89bb29cb003ba28a165c24f7d3e064089a47`); v1.2.0 preserved at `docs/fin-509/scenario-b/archive/technical-blueprint-v1.2.0.json`
- Prior decisions B7–B18 remain valid; historical Revisions 1–6 are unchanged.

## B19 — P6 / Final Acceptance timing

P6 becomes eligible for invoicing immediately upon Final Acceptance, whether by an express Final Acceptance Certificate issued before the review deadline or by deemed acceptance upon expiry of the applicable review period. In all cases, M4 acceptance and complete Final Acceptance Pack delivery are mandatory prerequisites. Payment remains due within 30 calendar days following receipt of a valid invoice.

- Linked clarifications: `clar-c0c9f3c13af1f6dc`, `clar-63f6172e067c6d6c`
- Implementation: Commercial final_acceptance_invoicing and payments[5].trigger, Clause 4.2(f), 4.4, 4.5, 5.5-5.7, Schedule 2, acceptance_process, final_acceptance_definition, executive summary, assumptions, evidence and PDF all carry the exact B19 wording. The B17 later-of rule and the Hypercare/Warranty periods are kept.
- Verification: exact B19 wording in Clause 4, Clause 5 and Schedule 2; P6 payment trigger uses the exact B19 wording; M4 acceptance and complete Final Acceptance Pack delivery remain prerequisites; payment remains due within 30 calendar days of a valid invoice; B17 later-of review rule and hypercare/warranty periods unchanged

## B20 — Invoice cap and Credit Notes

The USD 480,000 cap applies to aggregate net invoiced after valid Credit Notes: Net Invoiced = Total Invoices − Valid Credit Notes; Maximum Net Invoiced = USD 480,000; Additional Invoice = max(0, Earned Amount − Net Invoiced). Earned Amount is at most USD 480,000; an additional invoice cannot cause a Net Invoiced cap breach; a Credit Note is documented and linked to corrected accruals; credits and refunds are not double-counted. B8, B11 and B14 are kept.

- Linked clarifications: `clar-92b960e9c5231cf6`
- Implementation: Commercial invoice_cap and reconciliation fields, Clause 15.3 and 15.5, Schedule 2, termination narrative, executive summary, assumptions, evidence and PDF are synchronised. The invoice_reconciliation function implements the approved worked examples.
- Verification: Net Invoiced = Total Invoices - Valid Credit Notes; Maximum Net Invoiced = USD 480,000; Additional Invoice = max(0, Earned Amount - Net Invoiced); worked examples 480k/0/480k, 480k/30k/470k, 480k/30k/480k and 480k/0/450k pass; Credit Note documented and linked; no double counting; B8/B11/B14 kept

## B21 — Business Day definition

Business Day means any day from Monday to Friday, excluding statutory public holidays applicable in Berlin, Germany. All contractual dates and deadlines shall be calculated using the Europe/Berlin time zone.

- Linked clarifications: `clar-6a1572c91b7aaf34`
- Implementation: Commercial business_day object with the official Berlin 2026/2027 holiday table, Clause 1.5, Clause 5/6/15 deadline rules, schedule_basis, acceptance_process, evidence and PDF. The calendar helper uses Berlin holidays and Europe/Berlin, including the DST-aware deadline conversion.
- Verification: exact B21 definition in Clause 1 and the commercial record; weekends and Berlin holidays are excluded; next Business Day after 24 Dec 2026 is 28 Dec; year rollover and Europe/Berlin DST handled; 17:00 Europe/Berlin deadline for review/correction/re-review/reconciliation/escalation; Severity 1 restoration uses corresponding local time; 4-hour response remains continuous; calendar-day periods unchanged

## B22 — Revision traceability

Single user-facing numbering starting at 1; internal 0-based index allowed for backward compatibility; explicit revision_index, revision_number and revision_label fields; the Critic receives the unambiguous user-facing Revision 7; document, Critic input, evidence, Clause 7, PDF/Word, Workspace and approval/publication records agree; decision application history shows first applied revisions and persistence; historical decisions and audit trail unchanged.

- Linked clarifications: `clar-3d31703c9521380e`
- Implementation: Commercial revision_traceability, SOWDocument fields, Clause 7 decision history, Critic context, evidence source, Word surface and the audit binding identifiers carry Revision 7 (index 6, number 7).
- Verification: document carries revision_index 6, revision_number 7 and revision_label 'Revision 7'; Clause 7 and evidence show B7-B9/R3, B10-B12/R4, B13-B18/R6, B19-B25/R7; historical decisions and audit entries are not retroactively changed; no historical revision hash changed

## B23 — Repeated rejection and remediation

A repeated reasoned rejection is permitted only on one or more of the following grounds: (1) a previously registered defect was not fully fixed; (2) the fix introduced a new material defect or regression; (3) a material defect objectively could not have been detected in the prior review; or (4) the fix violated a related acceptance criterion or mandatory requirement. Each repeated rejection must describe the violation and cite the applicable criterion. Re-review must not introduce new requirements outside the agreed scope. The review, correction, re-review and escalation periods remain unchanged.

- Linked clarifications: `none`
- Implementation: Commercial repeated_rejection object, Clause 5.4, Clause 5.5A references, acceptance_process, final_acceptance_definition, Schedule 2, executive summary, assumptions, evidence and PDF. Applies to individual stories, milestone acceptance and Final Acceptance; periods are unchanged.
- Verification: four permitted grounds are stated and no others; each rejection must describe the violation and cite the applicable criterion; re-review must not introduce requirements outside agreed scope; the rule applies to stories, milestones and Final Acceptance; review/fix/escalation periods unchanged

## B24 — Acceptance pack REQ-B-06 statement

TEST ONLY — This acceptance pack contains synthetic test evidence. As of its generation, no real customer approval, legal approval, external provisioning or Jira/Notion write has been performed under this synthetic scenario.

- Linked clarifications: `none`
- Implementation: REQ-B-06 acceptance criterion, Clause 5.1, Blueprint v1.3.0 SOWB-13, Schedule 1, Schedule 2, the acceptance-pack acceptance_process and evidence carry the exact statement. The commercial acceptance_pack_statement object records the actual current-run flags (all false) and generation-time wording requirement.
- Verification: exact B24 statement in Clause 5.1, SOWB-13, Schedule 1 and Schedule 2; commercial flags confirm no real customer approval, legal approval, provisioning or Jira/Notion write; the wording is generated from current-run state and reflects changes at generation time; REQ-B-06 acceptance criterion carries the statement

## B25 — GDPR evidence

The synthetic scenario demonstrates selected data-protection controls, including data minimisation, maintenance of synthetic processing records, retention-period simulation and deletion-event logging. These demonstrations do not establish or certify compliance with the GDPR.

- Linked clarifications: `none`
- Implementation: Clause 10.2, the data_protection field, the commercial gdpr_evidence object, compliance notes, evidence and PDF use the exact narrowed statement. B18, the DPO consultation fixture, the DPIA fixture and the synthetic limits are kept.
- Verification: exact B25 wording in Clause 10.2; no broad GDPR-principles/compliance/certification claim remains; B18 retention simulation, DPO/DPIA fixtures and synthetic limits preserved; only data minimisation, synthetic processing records, retention-period simulation and deletion-event logging are demonstrated
