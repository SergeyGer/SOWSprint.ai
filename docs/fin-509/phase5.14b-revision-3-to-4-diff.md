# Scenario B Revision 3 → Revision 4 diff

**SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.**

- Parent: Revision 3 (`audit-5180ab6de428e31b`), document `f8e1bae4a21483f28a37bc4c334009ade60acf374ca37d4e6b4d230a677e35f7`
- Candidate: Revision 4, document `3e932e475801502b2db39a2c635538424476161f007529de8f1b1dcd4bdd94cc`
- Changed fields: `intellectual_property`
- Changed clauses: none
- Material regression: false

## Structured `intellectual_property` change

Before:

```text
Licence. The Customer receives a perpetual licence to the synthetic deliverables for evaluation.

Foreground intellectual property. Foreground intellectual property in each milestone's deliverables is assigned to the Customer on payment of the fees for that milestone.

Supplier materials. The Supplier retains its pre-existing tools and test fixtures.

Termination for convenience. On termination for convenience, the licences for accepted milestones survive. These terms do not change the pro-rata fee rule.

Liability. Liability for intellectual-property infringement sits outside the USD 480,000 cap as an excluded head, with no separate cap agreed.
```

After:

```text
Licence. The Customer receives a perpetual licence to the synthetic deliverables for evaluation.

Foreground intellectual property. Foreground intellectual property in each milestone's deliverables is assigned to the Customer on payment of the fees for that milestone.

Supplier materials. The Supplier retains its pre-existing tools and test fixtures.

Termination for convenience. On termination for convenience, the licences for accepted milestones survive. These terms do not change the pro-rata fee rule.

Liability for intellectual-property infringement is subject to the combined, non-additive aggregate liability cap of USD 960,000 applicable to data-protection breaches, intellectual-property infringement and confidentiality breaches, subject to the exceptions set out in Clause 9.4. The same damage shall not be recovered more than once.
```

## Deterministic unified diff

```diff
--- revision-3/document.json
+++ revision-4/document.json
@@ -284,9 +284,9 @@
   "effective_date": null,
   "effective_date_basis": "Date of the last signature on the signature page. No real signature is made under this synthetic test fixture, so the Effective Date remains null. Recording a real approval for this exact revision requires a separate human decision.",
   "executive_summary": "SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL. This Statement of Work sets out the terms on which SYNTHETIC TEST VENDOR — SOWSprint Demo (the Supplier) delivers to SYNTHETIC TEST CUSTOMER GmbH — NOT A REAL CUSTOMER (the Customer) a synthetic customer-operations case-management platform.\n\nThe platform covers intake, assignment, SLA tracking, template versioning, evidence-linked PDF generation and a TEST ONLY Jira/Notion dry-run payload plan. It uses no real personal data and makes no external writes.\n\nDelivery follows the fixed Blueprint SOWB-BLUEPRINT-001 version 1.0.0. It has exactly four milestones, M1 to M4, over 16 weeks, comprising 13 stories and 73 story points.\n\nCommercial terms:\n- Fee: a fixed fee of USD 480,000, paid in six payments of 10/15/20/20/20/15 percent, each net 30 days from a valid invoice.\n- Acceptance: a milestone acceptance pack with a ten-business-day review, reasoned rejection and resubmission, and deemed acceptance.\n- Final Acceptance: occurs after M4 acceptance and handover of the complete final pack. It starts 30-calendar-day hypercare and the 90-calendar-day warranty, and releases the final payment.\n- Liability: a fixed general aggregate cap of USD 480,000 and one combined increased aggregate cap of USD 960,000 for data-protection, IP and confidentiality breaches; total limited liability across all categories does not exceed USD 960,000, the same damage is counted once and the caps are not additive.\n- Termination: pro-rata termination for convenience, with P1 earned only after kick-off and initial Blueprint recording and a final reconciliation that produces an additional invoice, no invoice or a Credit Note; maximum aggregate earned USD 480,000.\n- Law and venue: German law and Berlin jurisdiction.\n\nEvery confirmation (CONF-B-DPO, CONF-B-COMPLIANCE, CONF-B-WORKS-COUNCIL, CONF-B-LIABILITY-CAP, CONF-B-LEGAL-REVIEW) is a synthetic test fixture. None is a real legal opinion or approval.",
-  "generated_at": "2026-12-25T16:30:00Z",
+  "generated_at": "2026-12-26T09:30:00Z",
   "governing_law": "Federal Republic of Germany, excluding the UN Convention on Contracts for the International Sale of Goods (CISG) and conflict-of-laws rules.",
-  "intellectual_property": "Licence. The Customer receives a perpetual licence to the synthetic deliverables for evaluation.\n\nForeground intellectual property. Foreground intellectual property in each milestone's deliverables is assigned to the Customer on payment of the fees for that milestone.\n\nSupplier materials. The Supplier retains its pre-existing tools and test fixtures.\n\nTermination for convenience. On termination for convenience, the licences for accepted milestones survive. These terms do not change the pro-rata fee rule.\n\nLiability. Liability for intellectual-property infringement sits outside the USD 480,000 cap as an excluded head, with no separate cap agreed.",
+  "intellectual_property": "Licence. The Customer receives a perpetual licence to the synthetic deliverables for evaluation.\n\nForeground intellectual property. Foreground intellectual property in each milestone's deliverables is assigned to the Customer on payment of the fees for that milestone.\n\nSupplier materials. The Supplier retains its pre-existing tools and test fixtures.\n\nTermination for convenience. On termination for convenience, the licences for accepted milestones survive. These terms do not change the pro-rata fee rule.\n\nLiability for intellectual-property infringement is subject to the combined, non-additive aggregate liability cap of USD 960,000 applicable to data-protection breaches, intellectual-property infringement and confidentiality breaches, subject to the exceptions set out in Clause 9.4. The same damage shall not be recovered more than once.",
   "jurisdiction": "EU",
   "payment_schedule": [
     {
@@ -362,7 +362,7 @@
     "SYN-COMMERCIAL-VARIATION-01-C3",
     "SYN-COMMERCIAL-VARIATION-01-C4"
   ],
-  "revision": 2,
+  "revision": 3,
   "schedule_basis": "Every milestone date is expressed in weeks from synthetic project kick-off (the P1 trigger), because no calendar start date is given in the scope, the Blueprint or the evidence. The milestones run in sequence for the fixed Blueprint durations: M1 weeks 1–3 (3 weeks), M2 weeks 4–7 (4 weeks), M3 weeks 8–12 (5 weeks) and M4 weeks 13–16 (4 weeks). The total delivery duration is 16 weeks. The ten-business-day acceptance review periods in Clause 5 run in addition to these delivery weeks. The 30-calendar-day hypercare period and the 90-calendar-day warranty both start on Final Acceptance, which falls after week 16. They are post-acceptance periods and do not form part of any delivery milestone.",
   "schedules": [
     {
```
