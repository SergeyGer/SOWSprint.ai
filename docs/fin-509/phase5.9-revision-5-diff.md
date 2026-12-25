# Phase 5.9 — full text diff, Revision 1 → Revision 5 candidate

Run `run-0627ffc6a2ac` · working **Revision 1** · candidate **Revision 5** (not audited, not promoted). Revision 4 remains rejected and is not the base.

The complete canonical document diff is at the end of this file. Per-surface diffs below are generated with `difflib.unified_diff`; no text is paraphrased by the diff tool.

## Changed surfaces

- Clauses changed: 2, 3, 4, 6, 10, 13, 14, 15, 19, 20, 22, 23
- Clauses with citation changes: 6, 14, 15, 18
- Structured fields changed: acceptance_process, data_protection, intellectual_property, termination
- Payment triggers changed: 0, 1, 2, 3, 4, 5
- Schedules changed: 3, 5
- Compliance notes changed: 0, 1, 2, 5, 8, 9, 12, 15
- Evidence ids added: 884cdc7eefd9, fd9b26a56d42, 6e572775f45a, 352286f16377, 5e57b16b0eba, 276495471eb7, 0cf5fd28f625, ec708ccf5d33, dfba475c94a2, 22a07e719f0a, 259c8c06b6f5, 08ac0709bfd0, 44eac8566c68, b87da921029d, 6e0d879b4a4d, 2d6699aba251, 31c03812ceac, e0f312e9b2e9, fb536b3f9634, fdbedf260a86, 30f3c2403f26, 5d818e93f681, 41ce0ae7e37c, 396fe37e72cf, dc39b96932fb, b8ac43af7ba6

## Clause diffs

### Clause 2 — Scope of Services and Exclusions

```diff
--- Clause 2 (Revision 1)
+++ Clause 2 (Revision 5 candidate)
@@ -16,10 +16,14 @@
 (o) the contractual terms in Clauses 19 to 24.
 
 2.2 Out of scope. The following are excluded:
-(a) identification of any individual employee in any report, API response, export or other output;
+(a) identification or reasonable re-identification of any individual employee in any standard analytics dashboard, operational report, business-facing API response or ordinary export. The restricted GDPR compliance workflow for data subject access requests under Clause 13.8 is not excluded;
 (b) development, training or retraining of any machine-learning model. Planning predictions are consumed from the Customer's existing planning model through a defined interface;
 (c) cloud infrastructure consumption charges (see the Assumptions);
 (d) operation and support of the platform after the Warranty Period in Clause 21; and
 (e) remediation of EU AI Act gaps beyond the controls in stories AI-2 and AI-3. Such remediation is subject to Clause 8.
 
-2.3 Precedence. Any work not listed in Clause 2.1 requires a signed Change Order under Clause 8.
+2.3 Precedence. Clause 2.1 is a high-level scope summary. Omission of an individual activity from that summary shall not exclude an obligation expressly included in the approved Blueprint. The detailed Blueprint requirements shall prevail over omissions in the high-level scope summary. Any direct contradiction with an express contractual exclusion shall be escalated for written resolution before the affected work proceeds.
+
+2.4 Change Orders. A paid Change Order under Clause 8 is required only for genuinely additional or changed requirements outside the agreed baseline scope. Correction of defects, completion of agreed deliverables and remediation of failures against existing acceptance criteria shall not constitute additional chargeable work. Any Change Order affecting price, scope or delivery dates requires prior written approval by authorised representatives of both parties.
+
+2.5 Price coverage. The agreed fixed contract price in Clause 7.1 covers the complete delivery scope defined by this Clause 2, the approved Blueprint, all M1–M5 milestones, associated epics and stories, acceptance criteria, non-functional requirements and the Definition of Done. This includes all expressly agreed training, documentation, testing, integration, deployment and handover activities, including the six distribution-centre training sessions and the bilingual user guide required by REL-6.
```

### Clause 3 — Delivery Milestones

```diff
--- Clause 3 (Revision 1)
+++ Clause 3 (Revision 5 candidate)
@@ -10,14 +10,14 @@
 
 (e) M5 Hardening, SLA, Adoption and Go-Live. Duration 2 weeks; planned completion end of Week 12. Stories: REL-1, REL-2, REL-3, REL-4, REL-5 and REL-6.
 
-3.2 Completion standard. Each milestone is complete when every story in it meets its Acceptance Criteria and acceptance has occurred under Clause 6.
+3.2 Completion and acceptance. Completion and acceptance are separate events. A milestone is complete when the Vendor has delivered the required work, including all mandatory deliverables, and demonstrated conformity with the agreed material acceptance criteria of the stories in it. Acceptance is the subsequent Customer decision or the outcome of the applicable deemed acceptance procedure under Clause 6. M5 additionally requires the agreed Go-Live condition.
 
 3.3 Excluded measurements. No delivery milestone and no payment within the 12-week delivery window is conditional on any of the following:
 (a) achieving the 40% monthly close reduction;
 (b) achieving adoption by 150 of 200 staff; or
 (c) any availability figure measured after the Go-Live Date.
 
-For M3 and M5, the Acceptance Criteria require only the following capabilities, verified on test data:
+Only achievement of the targets and results in paragraphs (a) to (c) is excluded. All other Acceptance Criteria of the M3 and M5 stories and the Definition of Done remain fully applicable, including the following capabilities, verified on test data:
 (i) the platform records close_started_at and close_completed_at (story MET-3); and
 (ii) the platform generates the aggregate adoption report (story REL-4).
 
```

### Clause 4 — Post-Go-Live Success Measurement

```diff
--- Clause 4 (Revision 1)
+++ Clause 4 (Revision 5 candidate)
@@ -2,7 +2,7 @@
 
 4.2 Measurement Month. The Measurement Month is the first full calendar month that starts after the Go-Live Date.
 
-4.3 Report content and due date. The Vendor shall deliver a Success Measurement Report within 5 Business Days after close_completed_at is recorded on the platform for the Measurement Month. The report shall state:
+4.3 Report content and due date. Where close_completed_at is recorded on the platform for the Measurement Month, the Vendor shall deliver the Success Measurement Report within 5 Business Days after that record, including where one or more adoption metrics remain unavailable. The report shall state:
 (a) the percentage reduction in close duration against the Customer-signed baseline, compared with the 40% target, calculated from close_started_at and close_completed_at; and
 (b) the count of distinct active users (at least 1 login in the Measurement Month), per site and in total, compared with the target of 150 of 200. This count is reported in aggregate only, with small-cell suppression under Clause 13.
 
@@ -12,9 +12,11 @@
 (c) providing the works council evidence or recorded decision under Clause 13.5 before usage analytics are enabled; and
 (d) provisioning users in its identity provider.
 
-4.5 Long-stop date. If close_completed_at for the Measurement Month has not been recorded by the 20th Business Day after the Measurement Month ends, the following applies:
-(a) the Vendor shall deliver the report within 5 Business Days after that 20th Business Day, using the data then available;
-(b) the report shall mark each unmeasurable metric as 'not measurable: Customer dependency outstanding'; and
-(c) delivery of that report releases the related payment.
+4.5 Long-stop and unavailable metrics. The long-stop is the 20th Business Day following the end of the Measurement Month. If close_completed_at has not been recorded by that date, the Vendor shall submit the Success Measurement Report within the following 5 Business Days using all available reliable data. Whether the report is delivered under Clause 4.3 or Clause 4.5, for each unavailable or unmeasurable metric, including adoption, the report shall identify the actual documented cause, supporting evidence, responsible party, remediation action and expected resolution date. Causes shall be classified as Customer dependency, Vendor failure, shared responsibility, external dependency or unresolved cause. Missing information shall never automatically be attributed to the Customer.
 
-4.6 Payment basis. The related payment is released on delivery of the report. It does not depend on whether either target is met.
+4.6 Payment basis.
+(a) Where the report is delivered under Clause 4.3 or Clause 4.5, the related payment is released on delivery of a compliant report, subject to paragraphs (b) to (e). Missing adoption data does not automatically extend the reporting deadline, establish Customer responsibility or release payment where Vendor failure prevented measurement.
+(b) Where measurement is prevented solely by a documented Customer dependency and the Vendor has fulfilled its obligations, delivery of a compliant report releases the EUR 6,000 report payment.
+(c) Where Vendor failure prevents measurement, the affected payment remains pending until the Vendor remedies the failure and submits a compliant report, at no additional cost to the Customer.
+(d) Shared, external or disputed causes shall be escalated for documented resolution by the Steering Committee. Any undisputed amount remains payable under the agreed payment terms.
+(e) Payment shall not depend on achieving the 40% monthly-close improvement or adoption by 150 of 200 staff. These remain business success targets.
```

### Clause 6 — Acceptance

```diff
--- Clause 6 (Revision 1)
+++ Clause 6 (Revision 5 candidate)
@@ -5,20 +5,22 @@
 
 The milestone demo shall be held within 3 Business Days of the notice.
 
-6.2 Customer decision. Within 10 Business Days of the notice, the Customer Project Sponsor shall issue either:
+6.2 Customer decision. Acceptance shall be assessed separately for each milestone against its agreed acceptance criteria and required deliverables. All mandatory deliverables must have been supplied and all material acceptance criteria satisfied before the milestone can be accepted. The 10-Business-Day review period commences only after a valid Milestone Completion Notice, delivery of the required evidence and a reasonable opportunity to inspect the completed work. Within that review period, the Customer Project Sponsor or another authorised Customer representative shall issue either:
 (a) a written acceptance; or
 (b) a written rejection that lists each failed Acceptance Criterion by story key, with reproducible evidence.
 
-The Customer may reject only for non-conformity with the Acceptance Criteria.
+The Customer may reject only for non-conformity with the Acceptance Criteria. Minor defects that do not materially impair the agreed functionality may be recorded for subsequent correction without preventing acceptance.
 
 6.3 Remediation. After a rejection, the Vendor shall remedy the listed failures and resubmit within 10 Business Days. Re-testing is limited to the listed criteria and the automated regression suite.
 
-6.4 Non-response and deemed acceptance. If the Customer issues neither an acceptance nor a rejection within the 10 Business Days, the following steps apply:
+6.4 Non-response and deemed acceptance. If the milestone is complete under Clause 3.2 and the Customer issues neither an acceptance nor a rejection within the 10-Business-Day review period, the following steps apply:
 (a) the Vendor shall issue a written Reminder Notice;
 (b) the Customer then has a cure period of 5 Business Days to accept or reject; and
 (c) if the Customer does not respond within that cure period, the milestone is deemed accepted on the next Business Day.
 
-6.5 Acceptance by use. Use of any milestone deliverable in production for business purposes other than UAT also constitutes acceptance of that milestone.
+Satisfaction of all material acceptance criteria and delivery of all mandatory deliverables are prerequisites for both explicit and deemed acceptance of each milestone. Silence, an offered demonstration, partial delivery or operational use alone shall not establish deemed acceptance where material acceptance criteria remain unsatisfied. All applicable mandatory statutory provisions remain unaffected.
+
+6.5 No acceptance by use. Testing, pilot deployment, partial operational use or business use of an individual deliverable shall not, by itself, constitute acceptance of the entire milestone or trigger the corresponding milestone payment. Acceptance does not affect the Customer's remedies for defects not disclosed at the time of acceptance.
 
 6.6 Limits of deemed acceptance. Deemed acceptance releases payment only. It does not constitute any of the following regulatory approvals:
 (a) approval of the records of processing register by the Customer DPO;
```

### Clause 10 — Data Protection: Processor Terms (Article 28 GDPR)

```diff
--- Clause 10 (Revision 1)
+++ Clause 10 (Revision 5 candidate)
@@ -18,11 +18,11 @@
 
 (f) assist the Customer with Articles 32 to 36 GDPR;
 
-(g) at the end of the services, at the Customer's choice, return or delete all Personal Data within 30 days and certify the deletion in writing, unless Union or Member State law requires storage; and
+(g) at the end of the services, at the Customer's choice, return or delete all Personal Data within 30 days. Where the Customer chooses return, the Vendor shall delete any existing copies after return; where the Customer chooses deletion, the Vendor shall delete all copies. In both cases deletion is subject only to retention required by Union or Member State law, and the Vendor shall certify the deletion in writing; and
 
 (h) make available all information necessary to demonstrate compliance with Article 28. The Vendor shall also allow audits by the Customer or its mandated auditor on 10 Business Days' notice, once per year and additionally after any personal data breach.
 
-10.3 Sub-processors. The Vendor shall engage only the sub-processors listed in the DPA, with the Customer's prior written authorisation. It shall give 30 days' written notice of any intended change, during which the Customer may object.
+10.3 Sub-processors. No sub-processor is authorised for the processing of Customer Personal Data at the project start. Until the Customer gives prior written permission for a named sub-processor, all sandbox processing shall use synthetic data only and no Customer Personal Data shall be disclosed to any sub-processor. Any sub-processor that will process Customer Personal Data requires the Customer's prior written approval. Before approval, the Vendor shall provide the sub-processor's legal name, location, processing purposes, data categories and authority. The Vendor shall impose on each sub-processor obligations equivalent to those in this Clause and Article 28 GDPR, including confidentiality, security, assistance, deletion and audit obligations. The Vendor shall give 30 days' written notice of any intended change to an approved sub-processor, during which the Customer may object. The Vendor remains liable for its sub-processors' acts and omissions.
 
 10.4 No processing for the Vendor's own purposes. The Vendor shall not process Customer Data for its own purposes, including marketing, benchmarking or training of any model. Processing beyond the Customer's instructions would make the Vendor a controller under Article 28(10) GDPR. Such processing is a material breach that is not capable of cure.
 
```

### Clause 13 — Employment Data and Aggregate-Only Reporting

```diff
--- Clause 13 (Revision 1)
+++ Clause 13 (Revision 5 candidate)
@@ -1,4 +1,4 @@
-13.1 No identification of individuals. No report, API response, export, prediction or adoption measure shall identify an individual employee.
+13.1 No identification of individuals. Standard analytics dashboards, operational reports, business-facing API responses, ordinary exports, predictions and adoption measures must contain aggregate information only. They shall not identify an individual employee and must prevent reasonable re-identification of individual employees.
 
 13.2 Schema controls. The reporting schema and the predictions table shall contain no employee identifiers. This is enforced by the CI deny-list scan under stories PLAT-3, MET-2 and AI-3, which must return 0 matches.
 
@@ -17,4 +17,6 @@
 (b) confirm in writing within 4 hours that they are disabled; and
 (c) handle the usage events already collected in accordance with the Customer's written instruction.
 
-13.7 Identifying output detected. Any detected output that identifies an individual is a Severity 1 incident. The affected endpoint or export shall be disabled immediately until it is fixed.
+13.7 Identifying output detected. Any detected output that identifies an individual, other than output of the GDPR compliance workflow under Clause 13.8 delivered to the verified requesting individual, is a Severity 1 incident. The affected endpoint or export shall be disabled immediately until it is fixed.
+
+13.8 GDPR compliance workflow. The aggregate-only reporting requirement and the data subject rights requirement are both retained, with clearly separated processing purposes and access controls. Data subject access requests shall be handled through a separate, restricted GDPR compliance workflow under the Customer's documented instructions. This workflow may provide the requesting individual with their own personal data actually processed by the system. It is subject to appropriate identity verification, role-based access control, secure delivery, audit logging and protection of third-party rights. The system shall not collect additional employee identifiers solely to enable re-identification of anonymous analytics data. The GDPR compliance workflow must not create an employee monitoring or individual performance reporting capability.
```

### Clause 14 — GDPR Documentation, Data Subject Rights and Retention

```diff
--- Clause 14 (Revision 1)
+++ Clause 14 (Revision 5 candidate)
@@ -5,13 +5,13 @@
 (d) usage and adoption analytics; and
 (e) planning predictions.
 
-For each activity, the register shall state the purpose, data categories, data subject categories, recipients, third-country transfers (or 'none'), retention period and security measures. The register shall be versioned in the repository, with the Customer DPO's approval decision recorded.
+For each activity, the register shall state the purpose, data categories, data subject categories, recipients, third-country transfers (or 'none'), retention period and security measures. The register shall be versioned in the repository. Acceptance of the register requires the Customer DPO's written approval, which shall be recorded in the repository. If that approval cannot be obtained, the matter shall be handled through the documented change process in Clause 8.
 
 14.2 Access and erasure procedures (story GDPR-2). The Vendor shall deliver the procedures and tooling, which shall meet the following requirements:
-(a) a verified access request produces a machine-readable JSON or CSV bundle within 5 minutes;
+(a) a verified access request, handled through the restricted GDPR compliance workflow in Clause 13.8, produces within 5 minutes a machine-readable JSON or CSV bundle of the requesting individual's own personal data actually processed by the system. The bundle is delivered securely, the request is audit-logged and third-party rights are protected;
 (b) a verified erasure request leaves 0 identifying rows across all schemas, and audit_log retains only a pseudonymous reference;
 (c) backups expire within a maximum of 35 days; and
-(d) the procedure document defines the one-month response deadline, the identity verification steps, the owner (the Customer DPO, with execution by a user holding the admin role) and the escalation path to the Steering Committee.
+(d) the procedure document defines the one-month response deadline, the conditions for extending it by two further months for complex requests with notice to the data subject, the identity verification steps, the owner (the Customer DPO, with execution by a user holding the admin role) and the escalation path to the Steering Committee.
 
 14.3 Retention (story GDPR-3). The Vendor shall deliver a retention schedule. It shall state a retention period, rationale and deletion method for each of the following data categories:
 (a) accounts;
```

### Clause 15 — EU AI Act: Planning Predictions

```diff
--- Clause 15 (Revision 1)
+++ Clause 15 (Revision 5 candidate)
@@ -25,6 +25,6 @@
 
 15.5 Prohibited classification. If the classification is prohibited, the prediction feature shall be disabled immediately and shall not be enabled in production.
 
-15.6 High-risk classification. If the classification is high-risk, the prediction feature shall remain disabled in production until the Customer Compliance Lead confirms in writing that all gaps assigned to the Customer are closed. Remediation of gaps assigned to the Vendor beyond the controls in AI-2 and AI-3 is subject to Clause 8.
+15.6 High-risk classification and production gate. The prediction feature shall not be enabled in production until all applicable mandatory conditions are met and all of the following are documented: (a) the applicable risk classification has been determined with written reasoning; (b) responsibility for each mandatory requirement and pre-deployment blocker has been allocated between the Customer and the Vendor; (c) all mandatory requirements and blockers to production deployment have been resolved, regardless of whether they are assigned to the Customer or the Vendor; and (d) the Customer Compliance Lead has confirmed in writing, with the involvement of a qualified legal specialist (qualified legal counsel), that all applicable mandatory conditions have been met and all legally required pre-deployment gaps are closed. An undetermined risk classification or any unresolved mandatory requirement or blocker keeps production deployment blocked. Synthetic demonstration of the prediction functionality is permitted without simulating or representing real production approval. Remediation of gaps assigned to the Vendor beyond the controls in AI-2 and AI-3 remains subject to Clause 8.
 
 15.7 Reassessment. Any change to the model or its use triggers a written reassessment under Clause 8 before the change is deployed.
```

### Clause 19 — Confidentiality

```diff
--- Clause 19 (Revision 1)
+++ Clause 19 (Revision 5 candidate)
@@ -1,4 +1,6 @@
-19.1 Obligation. Each party shall keep the other party's Confidential Information confidential. It shall use that information solely for this SOW and disclose it only to employees, officers, professional advisers and subcontractors who need to know it and who are bound by written obligations at least as protective as this Clause.
+19.1 Definition and obligation. 'Confidential Information' means all non-public information disclosed by either party in connection with the project that is identified as confidential, or that a reasonable recipient would understand to be confidential given its nature or the circumstances of disclosure, regardless of whether it is marked as confidential. This includes commercial terms, pricing, business processes, operational data, technical architecture, source code, security information, credentials, customer information, personal data (including Customer Data) and project documentation. This definition is subject to the exclusions in Clause 19.3.
+
+Each party shall keep the other party's Confidential Information confidential. It shall use that information solely for the purposes of performing this SOW. It shall restrict disclosure to authorised personnel and subcontractors who have a genuine need to know and are bound by equivalent confidentiality obligations.
 
 19.2 Protection measures. Confidential Information shall be protected by encryption in transit and at rest and by role-based access controls. The level of protection shall be no lower than the receiving party applies to its own confidential information.
 
@@ -8,10 +10,10 @@
 (c) is independently developed; or
 (d) is lawfully received from a third party without restriction.
 
-19.4 Compelled disclosure. Where disclosure is required by law, the receiving party shall, where lawfully permitted, notify the disclosing party within 2 Business Days. It shall disclose only the minimum required.
+19.4 Compelled disclosure. Where disclosure is required by law, the receiving party shall, where lawfully permitted, notify the disclosing party before the disclosure. It shall disclose only the necessary information.
 
 19.5 Trade secrets. Confidential Information may constitute a trade secret under Directive (EU) 2016/943.
 
-19.6 Survival. These obligations survive for five years after termination. They survive indefinitely for trade secrets and for personal data.
+19.6 Survival. These obligations survive for five years after termination. Trade secrets remain protected for as long as they qualify as trade secrets. Applicable data protection obligations remain unaffected.
 
-19.7 Liability. Liability for breach of this Clause is capped under Clause 22.
+19.7 Liability. Liability for breach of this Clause is capped under Clause 22. The caps in Clause 22 and Schedule 5 are proposed limits only and are TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW; qualified legal counsel for the Customer must review them before signature.
```

### Clause 20 — Intellectual Property

```diff
--- Clause 20 (Revision 1)
+++ Clause 20 (Revision 5 candidate)
@@ -1,11 +1,13 @@
 20.1 Background IP. Each party retains all rights in its Background IP. The Customer grants the Vendor a non-exclusive, royalty-free licence to use the Customer's Background IP and Customer Data. That licence is limited to performing this SOW and ends on termination.
 
-20.2 Foreground IP. All intellectual property rights in deliverables created specifically for the Customer under this SOW vest in the Customer when the fees for the related milestone are paid. On that payment, the Vendor hereby assigns all such rights with full title guarantee. It shall execute any document the Customer requests within 10 Business Days to perfect the assignment.
+20.2 Foreground IP. For all bespoke deliverables created specifically for this project, including source code, documentation, configurations and technical designs, the Customer shall receive exclusive, worldwide rights of use when the fees for the related milestone are paid. These rights last for the full duration of the applicable intellectual property rights, with no additional licence fees beyond the agreed contract price. They include operation, reproduction, modification, adaptation, further development, distribution, maintenance, transfer and sublicensing to the extent legally permissible. To the extent an outright assignment is available under applicable law, the Vendor assigns such rights on that payment. To the extent it is unavailable under mandatory law, the Customer receives the exclusive rights of use set out in this Clause 20.2. The Supplier shall obtain all necessary permissions from its employees, authors and subcontractors to grant these rights. It shall execute any document the Customer requests within 10 Business Days to perfect them.
 
-20.3 Vendor Background IP in deliverables. Where Vendor Background IP is embedded in a deliverable, the Vendor grants the Customer a perpetual, irrevocable, royalty-free, non-exclusive licence to use and modify that Background IP as part of the deliverable.
+Upon termination for convenience under Clause 23.3, payment of the applicable pro-rata fee for completed stories meeting their agreed Acceptance Criteria shall constitute full payment for those specific completed and paid-for deliverables for the purposes of this Clause 20. The Customer shall receive the same exclusive, worldwide rights of use in those bespoke deliverables as it would receive upon payment of a fully completed milestone, for the full duration of the applicable intellectual property rights. These rights include operation, reproduction, modification, adaptation, maintenance, further development, distribution and sublicensing to the extent legally permissible, including the right to engage a replacement supplier to complete or maintain the solution. The Vendor shall provide the corresponding source code, documentation, configuration files, technical specifications, test assets and build and deployment instructions necessary to use, maintain and continue development of the paid-for deliverables. The Customer shall not be required to pay the remaining unperformed portion of a milestone as a condition for obtaining rights in completed and paid-for work. No additional foreground rights are granted in incomplete or unpaid work unless separately agreed in writing. Rights already granted in paid-for deliverables shall survive termination.
 
-20.4 Open-source components. Open-source components remain under their own licences. They are listed in a software bill of materials delivered at M5.
+20.3 Vendor Background IP in deliverables. Pre-existing Supplier intellectual property remains with the Supplier. Where Vendor Background IP is incorporated into a deliverable, the Vendor grants the Customer a perpetual, irrevocable, non-exclusive, worldwide, royalty-free licence. The licence covers use and modification of that Background IP as part of the deliverable for the full period necessary to operate, maintain and further develop the solution.
+
+20.4 Third-party and open-source components. Third-party and open-source components shall be disclosed and remain subject to their applicable licence terms. They are listed in a software bill of materials delivered at M5. Mandatory statutory rights of authors remain unaffected.
 
 20.5 No licence-back. The Vendor receives no licence to reuse the deliverables or Customer Data. Clause 10.4 applies.
 
-20.6 Liability. Infringement liability is capped under Clause 22.
+20.6 Liability. Infringement liability is capped under Clause 22. The caps in Clause 22 and Schedule 5 are proposed limits only and are TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW; qualified legal counsel for the Customer must review them before signature.
```

### Clause 22 — Limitation of Liability

```diff
--- Clause 22 (Revision 1)
+++ Clause 22 (Revision 5 candidate)
@@ -1,3 +1,5 @@
+NOTICE — UNCONFIRMED LIMITS: The liability caps in this Clause and in Schedule 5 are proposed limits only and are TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW. They must be reviewed by qualified legal counsel for the Customer before signature and are not agreed operative terms until confirmed by the Customer in writing. No amount in this Clause or Schedule 5 is approved by this revision.
+
 22.1 General cap. Subject to Clauses 22.2 to 22.5, each party's total aggregate liability under this SOW, whether in contract, tort, negligence, breach of statutory duty or otherwise, shall not exceed EUR 120,000.
 
 22.2 Data protection cap. Liability for breach of Clauses 10 to 14 (data protection and international transfers) is subject to a separate aggregate cap of EUR 240,000 per party. This liability does not count against the cap in Clause 22.1.
```

### Clause 23 — Termination

```diff
--- Clause 23 (Revision 1)
+++ Clause 23 (Revision 5 candidate)
@@ -14,7 +14,7 @@
 23.4 Unlawful processing. Where processing becomes unlawful, Clauses 10.5, 11.5, 13.6 and 15.5 apply immediately. If the affected processing cannot lawfully resume within 30 days, either party may terminate the affected part of the services by written notice.
 
 23.5 Consequences of termination. On termination:
-(a) the Vendor shall return or delete Customer Data under Clause 10.2(g) within 30 days and certify the deletion in writing; and
-(b) rights in paid deliverables vest under Clause 20.
+(a) the Vendor shall return or delete Customer Data under Clause 10.2(g) within 30 days, delete any existing copies after return or deletion (subject only to retention required by Union or Member State law), and certify the deletion in writing; and
+(b) rights in paid-for deliverables, including completed stories paid for under Clause 23.3(b), are granted under Clause 20.2, and the Vendor shall provide the materials described there. Rights already granted in paid-for deliverables survive termination.
 
 Clauses 19, 20, 22 and 24 survive termination.
```

## Citation diffs

- Clause 6: [] → ['fd9b26a56d42']
- Clause 14: ['881f0c3b186b', '7f7fa2b892b1'] → ['881f0c3b186b', '7f7fa2b892b1', '44eac8566c68']
- Clause 15: [] → ['259c8c06b6f5']
- Clause 18: [] → ['884cdc7eefd9', '352286f16377']

## Structured-field diffs

### acceptance_process

```diff
--- acceptance_process (Revision 1)
+++ acceptance_process (Revision 5 candidate)
@@ -2,13 +2,13 @@
 
 2. Demo. The milestone demo is held within 3 Business Days of the notice.
 
-3. Decision. Within 10 Business Days of the notice, the Customer Project Sponsor either accepts in writing, or rejects in writing listing each failed criterion by story key.
+3. Decision. Acceptance is assessed separately for each milestone. All mandatory deliverables must be supplied and all material acceptance criteria satisfied before acceptance. Within 10 Business Days, starting only after a valid notice, delivery of the required evidence and a reasonable opportunity to inspect, the Customer Project Sponsor either accepts in writing, or rejects in writing listing each failed criterion by story key. Minor defects that do not materially impair the agreed functionality may be recorded for subsequent correction without preventing acceptance.
 
 4. Remediation. The Vendor fixes rejected items and resubmits within 10 Business Days.
 
-5. Non-response. If the Customer gives no decision within 10 Business Days, the Vendor issues a written Reminder Notice. The Customer then has a 5 Business Day cure period. If it still does not respond, the milestone is deemed accepted on the next Business Day.
+5. Non-response. If the Customer gives no decision within 10 Business Days, the Vendor issues a written Reminder Notice. The Customer then has a 5 Business Day cure period. If it still does not respond, the milestone is deemed accepted on the next Business Day. Deemed acceptance requires a completed milestone with all material acceptance criteria satisfied and all mandatory deliverables supplied. Silence, an offered demonstration, partial delivery or operational use alone does not establish it. Mandatory statutory provisions remain unaffected.
 
-6. Acceptance by use. Business use of a deliverable in production, other than for UAT, also constitutes acceptance.
+6. No acceptance by use. Testing, pilot deployment, partial operational use or business use of an individual deliverable does not, by itself, constitute acceptance of the entire milestone or trigger its payment. Remedies for undisclosed defects are preserved.
 
 7. Limits. Deemed acceptance releases payment only. It is not a regulatory approval by the Customer DPO, Customer Compliance Lead or Customer Legal Counsel.
 
```

### data_protection

```diff
--- data_protection (Revision 1)
+++ data_protection (Revision 5 candidate)
@@ -2,7 +2,7 @@
 
 2. Instructions and security. Processing takes place only on documented instructions. Article 32 measures apply: AES-256 encryption at rest, TLS 1.2 or higher, pseudonymisation and role-based access control.
 
-3. Sub-processors and audits. Sub-processors require prior written authorisation. The Customer has audit rights.
+3. Sub-processors and audits. No sub-processor is authorised for Customer Personal Data processing at the project start; any sub-processor requires the Customer's prior written approval and obligations equivalent to Clause 10 and Article 28 GDPR. Until that permission, sandbox processing uses synthetic data only. No sub-processor names or authorities are asserted. The Customer has audit rights.
 
 4. Hosting and transfers. Hosting is EU-only. Any third-country transfer requires Customer instruction, SCCs under Decision (EU) 2021/914 and a documented transfer impact assessment.
 
@@ -12,8 +12,8 @@
 
 7. Usage analytics. Usage analytics stay disabled until the works council evidence or recorded decision is provided.
 
-8. Documentation and tooling. The Vendor delivers the records of processing register, the access and erasure tooling (one-month deadline), and the retention schedule with a daily purge.
+8. Documentation and tooling. The Vendor delivers the records of processing register, the access and erasure tooling (one-month deadline, with the two-month extension for complex requests on notice to the data subject), and the retention schedule with a daily purge.
 
 9. Unlawful processing. Any unlawful processing or transfer stops immediately, with no grace period.
 
-10. Liability. Data protection and transfer breaches carry their own cap of EUR 240,000 per party.
+10. Liability. Data protection and transfer breaches carry their own cap of EUR 240,000 per party. The caps in Clause 22 and Schedule 5 are TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW and remain proposed limits only.
```

### intellectual_property

```diff
--- intellectual_property (Revision 1)
+++ intellectual_property (Revision 5 candidate)
@@ -1,11 +1,13 @@
 1. Background IP. Each party retains its own Background IP.
 
-2. Foreground IP. Rights in deliverables created for the Customer vest in the Customer when the related milestone fee is paid. The Vendor assigns those rights with full title guarantee.
+2. Foreground IP. When the related milestone fee is paid, the Customer receives exclusive, worldwide rights of use in bespoke deliverables for the full duration of the applicable rights, with no additional licence fees. These rights include operation, reproduction, modification, adaptation, further development, distribution, maintenance, transfer and sublicensing to the extent legally permissible. Outright assignment applies where available under applicable law.
 
-3. Embedded Vendor IP. Vendor Background IP embedded in a deliverable is licensed to the Customer perpetually, irrevocably and royalty-free.
+2A. Termination for convenience. Payment of the pro-rata fee for completed stories meeting their Acceptance Criteria constitutes full payment for those deliverables under Clause 20. The Customer receives the same exclusive rights in them, including the right to engage a replacement supplier, together with the corresponding source code, documentation and build materials. No foreground rights are granted in incomplete or unpaid work. Rights already granted survive termination.
 
-4. Open source. Open-source components remain under their own licences and are listed in a software bill of materials at M5.
+3. Embedded Vendor IP. Vendor Background IP remains with the Vendor. Where it is embedded in a deliverable, it is licensed to the Customer on a non-exclusive, worldwide, perpetual, irrevocable and royalty-free basis for the full period necessary to operate, maintain and further develop the solution.
+
+4. Third-party and open source. Third-party and open-source components are disclosed, remain under their own licences and are listed in a software bill of materials at M5. Mandatory statutory rights of authors remain unaffected.
 
 5. No licence-back. The Vendor receives no licence-back of the deliverables or Customer Data.
 
-6. Liability. IP infringement and confidentiality liability share a separate cap of EUR 240,000 per party.
+6. Liability. IP infringement and confidentiality liability share a separate cap of EUR 240,000 per party. The caps in Clause 22 and Schedule 5 are TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW and remain proposed limits only.
```

### termination

```diff
--- termination (Revision 1)
+++ termination (Revision 5 candidate)
@@ -10,4 +10,6 @@
 
 6. Unlawful processing. The affected processing stops immediately. If it cannot lawfully resume within 30 days, either party may terminate the affected part.
 
-7. Exit. The Vendor returns or deletes Customer Data within 30 days and certifies the deletion in writing.
+7. Exit. The Vendor returns or deletes Customer Data within 30 days, deletes any existing copies after return or deletion (subject only to retention required by Union or Member State law), and certifies the deletion in writing.
+
+8. Rights on termination. Payment of the pro-rata fee for completed stories meeting their Acceptance Criteria constitutes full payment for those deliverables under Clause 20. The Customer receives the same exclusive, worldwide rights of use in them, and the Vendor provides the corresponding source code, documentation and build and deployment materials. No foreground rights are granted in incomplete or unpaid work. Rights already granted in paid-for deliverables survive termination.
```

## Payment-trigger diffs

### Trigger 0 — M1 Foundation, Security and Audit Baseline (EUR 18,000)

```diff
--- payment trigger 0 (Revision 1)
+++ payment trigger 0 (Revision 5 candidate)
@@ -1 +1 @@
-Acceptance of M1 under Clause 6, whether actual or deemed. Planned for the end of Week 2. Stories PLAT-1 to PLAT-3, SEC-1 and SEC-2 meet their Acceptance Criteria.
+Acceptance of M1 under Clause 6, whether actual or deemed, with all mandatory deliverables supplied and all material acceptance criteria satisfied. Partial or operational use alone does not trigger payment. Planned for the end of Week 2. Stories PLAT-1 to PLAT-3, SEC-1 and SEC-2 meet their Acceptance Criteria.
```

### Trigger 1 — M2 Salesforce and SAP Data Integration (EUR 24,000)

```diff
--- payment trigger 1 (Revision 1)
+++ payment trigger 1 (Revision 5 candidate)
@@ -1 +1 @@
-Acceptance of M2 under Clause 6, whether actual or deemed. Planned for the end of Week 5. Stories INT-1 to INT-5 meet their Acceptance Criteria against the Customer sandboxes.
+Acceptance of M2 under Clause 6, whether actual or deemed, with all mandatory deliverables supplied and all material acceptance criteria satisfied. Partial or operational use alone does not trigger payment. Planned for the end of Week 5. Stories INT-1 to INT-5 meet their Acceptance Criteria against the Customer sandboxes.
```

### Trigger 2 — M3 Aggregate Metrics, Dashboard and Monthly Close (EUR 30,000)

```diff
--- payment trigger 2 (Revision 1)
+++ payment trigger 2 (Revision 5 candidate)
@@ -1 +1 @@
-Acceptance of M3 under Clause 6, whether actual or deemed. Planned for the end of Week 8. Stories MET-1 to MET-3 and DASH-1 to DASH-4 meet their Acceptance Criteria.
+Acceptance of M3 under Clause 6, whether actual or deemed, with all mandatory deliverables supplied and all material acceptance criteria satisfied. Partial or operational use alone does not trigger payment. Planned for the end of Week 8. Stories MET-1 to MET-3 and DASH-1 to DASH-4 meet their Acceptance Criteria.
```

### Trigger 3 — M4 GDPR and EU AI Act Compliance Controls (EUR 18,000)

```diff
--- payment trigger 3 (Revision 1)
+++ payment trigger 3 (Revision 5 candidate)
@@ -1 +1 @@
-Acceptance of M4 under Clause 6, whether actual or deemed. Planned for the end of Week 10. Stories GDPR-1 to GDPR-4 and AI-1 to AI-3 meet their Acceptance Criteria.
+Acceptance of M4 under Clause 6, whether actual or deemed, with all mandatory deliverables supplied and all material acceptance criteria satisfied. Partial or operational use alone does not trigger payment. Planned for the end of Week 10. Stories GDPR-1 to GDPR-4 and AI-1 to AI-3 meet their Acceptance Criteria.
```

### Trigger 4 — M5 Hardening, SLA, Adoption and Go-Live (EUR 24,000)

```diff
--- payment trigger 4 (Revision 1)
+++ payment trigger 4 (Revision 5 candidate)
@@ -1 +1 @@
-Acceptance of M5 under Clause 6, whether actual or deemed, and occurrence of the Go-Live Date. Planned for the end of Week 12. Stories REL-1 to REL-6 meet their Acceptance Criteria. This trigger excludes achievement of the adoption, close-time and post-go-live availability results.
+Acceptance of M5 under Clause 6, whether actual or deemed, with all mandatory deliverables supplied and all material acceptance criteria satisfied (partial or operational use alone does not trigger payment), and occurrence of the Go-Live Date. Planned for the end of Week 12. Stories REL-1 to REL-6 meet their Acceptance Criteria. This trigger excludes achievement of the adoption, close-time and post-go-live availability results.
```

### Trigger 5 — Post-Go-Live Success Measurement Report (EUR 6,000)

```diff
--- payment trigger 5 (Revision 1)
+++ payment trigger 5 (Revision 5 candidate)
@@ -1 +1 @@
-Delivery of the Success Measurement Report under Clause 4. The report is due within 5 Business Days after close_completed_at is recorded for the Measurement Month, or on the long-stop date in Clause 4.5. Payment is not conditional on achieving the 40% or 150-of-200 targets.
+Delivery of the Success Measurement Report under Clause 4, due within 5 Business Days after close_completed_at is recorded for the Measurement Month (including where one or more adoption metrics are unavailable), or within 5 Business Days after the 20-Business-Day long-stop in Clause 4.5 where close_completed_at has not been recorded. Payment follows Clause 4.6: a documented Customer dependency may release the report payment; Vendor failure keeps the affected payment pending; shared, external or disputed causes are escalated for documented resolution; payment is not conditional on achieving the 40% or 150-of-200 targets.
```

## Schedule diffs

### Schedule 3 — Article 28 Processing Particulars

```diff
--- Schedule 3 (Revision 1)
+++ Schedule 3 (Revision 5 candidate)
@@ -4,7 +4,7 @@
   "location": "EU only: AWS eu-central-1, or an Azure EU region approved by the Customer in writing.",
   "nature_and_purpose": "Ingestion, storage, aggregation and display of operational metrics. Monthly close reconciliation. Aggregate adoption measurement. Display and human review of planning predictions. Audit logging and security.",
   "schedule": "3",
-  "sub_processors": "As listed in the DPA under story GDPR-4, with the Customer's prior written authorisation.",
+  "sub_processors": "No sub-processor is authorised for Customer Personal Data processing at the project start. Until the Customer gives prior written permission, the sandbox uses synthetic data only and no Customer Personal Data is disclosed to any sub-processor. Any sub-processor for Customer Personal Data processing requires the Customer's prior written approval and must be identified by legal name, location, processing purposes, data categories and authority. Each authorised sub-processor must be bound by obligations equivalent to this Schedule, Clause 10 and Article 28 GDPR. No sub-processor names, locations, authorities or contracts are asserted in this Schedule; the Vendor must obtain them through the approval process.",
   "subject_matter_and_duration": "Operation of the customer analytics platform, from the Effective Date until Customer Data is returned or deleted under Clause 10.2(g).",
   "title": "Article 28 Processing Particulars"
 }
```

### Schedule 5 — Liability Caps

```diff
--- Schedule 5 (Revision 1)
+++ Schedule 5 (Revision 5 candidate)
@@ -11,5 +11,7 @@
     "Wilful misconduct",
     "Fees properly due",
     "Any liability that cannot be limited under mandatory applicable law"
-  ]
+  ],
+  "confirmation_status": "TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW",
+  "legal_review_note": "The caps and the allocation between them are proposed limits only. Qualified legal counsel for the Customer must review them before signature; no liability figure is approved until the Customer confirms it in writing."
 }
```

## Compliance-note diffs

### Note 0

```diff
--- compliance note 0 (Revision 1)
+++ compliance note 0 (Revision 5 candidate)
@@ -1 +1 @@
-Personal data (GDPR) flag: addressed in Clauses 10 (cites 881f0c3b186b, 7f7fa2b892b1 and f90ad9d10ecc), 11 (cites dbac3ab782d4), 12 (cites 4f9483fda419) and 14, and in Schedule 3.
+Personal data (GDPR) flag: addressed in Clauses 10 (cites 881f0c3b186b, 7f7fa2b892b1, f90ad9d10ecc), 11 (cites dbac3ab782d4, 881f0c3b186b), 12 (cites 4f9483fda419, 7f7fa2b892b1) and 14 (cites 881f0c3b186b, 7f7fa2b892b1, 44eac8566c68), and in Schedule 3.
```

### Note 1

```diff
--- compliance note 1 (Revision 1)
+++ compliance note 1 (Revision 5 candidate)
@@ -1 +1 @@
-Employment data flag: addressed in Clause 13 through aggregate-only reporting, the deny-list scan, small-cell suppression, pseudonymous usage identifiers and the works council gate. Only the pseudonymisation element is supported by evidence (881f0c3b186b). EVIDENCE GAP: no retrieved passage covers works council consultation, employee monitoring or small-cell suppression thresholds.
+Employment data flag: addressed in Clause 13 through aggregate-only reporting, the deny-list scan, small-cell suppression, pseudonymous usage identifiers and the works council gate. Only the pseudonymisation element is supported by evidence (881f0c3b186b). EVIDENCE GAP: the approved corpus contains no German works-council (Betriebsrat), employee-monitoring or small-cell-suppression source; those elements require Customer evidence and no citation is claimed for them.
```

### Note 2

```diff
--- compliance note 2 (Revision 1)
+++ compliance note 2 (Revision 5 candidate)
@@ -1 +1 @@
-EU AI Act flag: addressed in Clause 15. EVIDENCE GAP: Clause 15 has no citation because the corpus returned no EU AI Act passage. Retrieval needs to cover risk classification, Annex III point 4, Articles 9 to 15, transparency and human oversight. The risk classification itself is undetermined until story AI-1 is complete.
+EU AI Act flag: addressed in Clause 15. Clause 15 cites 259c8c06b6f5. The approved corpus also contains available EU AI Act passages: Prohibited artificial intelligence practices (b87da921029d, 6e0d879b4a4d, 2d6699aba251); High-risk classification and value chain responsibilities (31c03812ceac, 259c8c06b6f5); Provider obligations for high-risk AI systems (e0f312e9b2e9, fb536b3f9634, fdbedf260a86); Transparency duties and human oversight measures (30f3c2403f26, 5d818e93f681); Technical documentation and automatic logging obligations (41ce0ae7e37c, 396fe37e72cf); Deployer obligations and fundamental rights impact assessment (dc39b96932fb, b8ac43af7ba6). These passages are available for the Clause 15 assessment; they do not all support every statement in Clause 15 and are not all cited by it. The risk classification remains undetermined until story AI-1 is complete. EVIDENCE GAP: the approved corpus contains no German works-council (Betriebsrat) source; Clause 13.5 requires Customer evidence or a recorded decision.
```

### Note 5

```diff
--- compliance note 5 (Revision 1)
+++ compliance note 5 (Revision 5 candidate)
@@ -1 +1 @@
-EVIDENCE GAP for Clause 6 (Acceptance): no retrieved passage covers acceptance testing, deemed acceptance or cure-period mechanics. The non-response mechanism (Reminder Notice, 5 Business Day cure period, then deemed acceptance) is a drafting term.
+EVIDENCE GAP for Clause 6 (Acceptance): Clause 6 cites fd9b26a56d42, which covers acceptance testing, deemed acceptance and warranty periods. The cited passage uses a 30-day acceptance-testing period; Clause 6's 10-Business-Day review and 5-Business-Day reminder periods remain drafting terms. EVIDENCE GAP remains for the non-response and cure-period mechanics.
```

### Note 8

```diff
--- compliance note 8 (Revision 1)
+++ compliance note 8 (Revision 5 candidate)
@@ -1 +1 @@
-EVIDENCE GAP for Clause 14 (GDPR Documentation): the records of processing register under Article 30 and the retention schedule have no supporting passage. Only the data subject assistance and deletion elements are supported (881f0c3b186b, 7f7fa2b892b1).
+EVIDENCE GAP for Clause 14 (GDPR Documentation): Clause 14 cites 881f0c3b186b, 7f7fa2b892b1, 44eac8566c68. The one-month response deadline and the two-month extension for complex requests with notice to the data subject are supported by 44eac8566c68. The records of processing register under Article 30 and the retention schedule have no supporting passage; EVIDENCE GAP remains for those elements.
```

### Note 9

```diff
--- compliance note 9 (Revision 1)
+++ compliance note 9 (Revision 5 candidate)
@@ -1 +1 @@
-EVIDENCE GAP for Clause 18 (Service Levels): no SLA, availability or service-credit passage was retrieved. The 99.5% target is the Blueprint's proposed figure. The response times, exclusions and credit amounts are proposed drafting terms for Customer confirmation.
+EVIDENCE GAP for Clause 18 (Service Levels): Clause 18 cites 884cdc7eefd9, 352286f16377. 884cdc7eefd9 covers service levels, measurement and service credits; 352286f16377 covers service-credit application and the sole-financial-remedy wording. The cited passage states a higher monthly availability commitment than the SOW's 99.5% Blueprint figure; the SOW's 99.5% target and the response times, exclusions and credit amounts remain proposed drafting terms for Customer confirmation.
```

### Note 12

```diff
--- compliance note 12 (Revision 1)
+++ compliance note 12 (Revision 5 candidate)
@@ -1 +1 @@
-Departure from evidence on liability (Clause 22): e352c88b55d7 uses a cap based on 12 months of fees and leaves confidentiality and IP uncapped. Per drafting policy, this SOW instead states fixed caps: EUR 120,000 general, EUR 240,000 for data protection and transfers, and EUR 240,000 for confidentiality and IP. It also allocates combined incidents between those caps. The Customer must confirm all three amounts. These figures supersede the 'TO BE CONFIRMED BY CLIENT' placeholder in Blueprint story REL-5.
+Unconfirmed liability limits (Clause 22 and Schedule 5): the proposed caps remain the existing amounts — EUR 120,000 general, EUR 240,000 for data protection and transfers, and EUR 240,000 for confidentiality and IP — with the existing combined-incident allocation and unlimited-liability carve-outs unchanged. They are TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW and are not agreed operative terms until the Customer confirms them in writing after qualified legal counsel review. The figures replace the evidence-based 12-month-fees cap in e352c88b55d7 as a departure; REL-5 remains open until that confirmation.
```

### Note 15

```diff
--- compliance note 15 (Revision 1)
+++ compliance note 15 (Revision 5 candidate)
@@ -1 +1 @@
-Data protection timing: M2 processes data from the Customer sandboxes before the DPA under story GDPR-4 is delivered in M4. Clause 10 therefore makes the Article 28 terms binding from the Effective Date. The full DPA must be signed before production Personal Data is ingested.
+Data protection timing: M2 sandbox processing precedes delivery of the DPA under story GDPR-4 in M4. Clause 10.3 authorises no sub-processor at the project start and requires synthetic data only until the Customer gives prior written permission. The Article 28 terms are binding from the Effective Date; the full DPA must be signed before production Personal Data is ingested.
```

## Evidence-id additions

```diff
--- retrieved evidence ids (Revision 1)
+++ retrieved evidence ids (Revision 5 candidate)
@@ -1 +1 @@
-f120c604fb6f, b87a1eb1b9b0, 6f8b880dd29a, 881f0c3b186b, d4921d32aebd, f90ad9d10ecc, dbac3ab782d4, e352c88b55d7, 7f7fa2b892b1, 12d141c21872, 4f9483fda419, b00e68518616
+f120c604fb6f, b87a1eb1b9b0, 6f8b880dd29a, 881f0c3b186b, d4921d32aebd, f90ad9d10ecc, dbac3ab782d4, e352c88b55d7, 7f7fa2b892b1, 12d141c21872, 4f9483fda419, b00e68518616, 884cdc7eefd9, fd9b26a56d42, 6e572775f45a, 352286f16377, 5e57b16b0eba, 276495471eb7, 0cf5fd28f625, ec708ccf5d33, dfba475c94a2, 22a07e719f0a, 259c8c06b6f5, 08ac0709bfd0, 44eac8566c68, b87da921029d, 6e0d879b4a4d, 2d6699aba251, 31c03812ceac, e0f312e9b2e9, fb536b3f9634, fdbedf260a86, 30f3c2403f26, 5d818e93f681, 41ce0ae7e37c, 396fe37e72cf, dc39b96932fb, b8ac43af7ba6
```

## Full canonical document text diff

```diff
--- SOW document (Revision 1)
+++ SOW document (Revision 5 candidate)
@@ -60,13 +60,17 @@
 (o) the contractual terms in Clauses 19 to 24.
 
 2.2 Out of scope. The following are excluded:
-(a) identification of any individual employee in any report, API response, export or other output;
+(a) identification or reasonable re-identification of any individual employee in any standard analytics dashboard, operational report, business-facing API response or ordinary export. The restricted GDPR compliance workflow for data subject access requests under Clause 13.8 is not excluded;
 (b) development, training or retraining of any machine-learning model. Planning predictions are consumed from the Customer's existing planning model through a defined interface;
 (c) cloud infrastructure consumption charges (see the Assumptions);
 (d) operation and support of the platform after the Warranty Period in Clause 21; and
 (e) remediation of EU AI Act gaps beyond the controls in stories AI-2 and AI-3. Such remediation is subject to Clause 8.
 
-2.3 Precedence. Any work not listed in Clause 2.1 requires a signed Change Order under Clause 8.
+2.3 Precedence. Clause 2.1 is a high-level scope summary. Omission of an individual activity from that summary shall not exclude an obligation expressly included in the approved Blueprint. The detailed Blueprint requirements shall prevail over omissions in the high-level scope summary. Any direct contradiction with an express contractual exclusion shall be escalated for written resolution before the affected work proceeds.
+
+2.4 Change Orders. A paid Change Order under Clause 8 is required only for genuinely additional or changed requirements outside the agreed baseline scope. Correction of defects, completion of agreed deliverables and remediation of failures against existing acceptance criteria shall not constitute additional chargeable work. Any Change Order affecting price, scope or delivery dates requires prior written approval by authorised representatives of both parties.
+
+2.5 Price coverage. The agreed fixed contract price in Clause 7.1 covers the complete delivery scope defined by this Clause 2, the approved Blueprint, all M1–M5 milestones, associated epics and stories, acceptance criteria, non-functional requirements and the Definition of Done. This includes all expressly agreed training, documentation, testing, integration, deployment and handover activities, including the six distribution-centre training sessions and the bilingual user guide required by REL-6.
 
 === CLAUSE 3: Delivery Milestones ===
 3.1 Milestone schedule. The Vendor shall deliver the milestones below, which match the Blueprint exactly:
@@ -81,14 +85,14 @@
 
 (e) M5 Hardening, SLA, Adoption and Go-Live. Duration 2 weeks; planned completion end of Week 12. Stories: REL-1, REL-2, REL-3, REL-4, REL-5 and REL-6.
 
-3.2 Completion standard. Each milestone is complete when every story in it meets its Acceptance Criteria and acceptance has occurred under Clause 6.
+3.2 Completion and acceptance. Completion and acceptance are separate events. A milestone is complete when the Vendor has delivered the required work, including all mandatory deliverables, and demonstrated conformity with the agreed material acceptance criteria of the stories in it. Acceptance is the subsequent Customer decision or the outcome of the applicable deemed acceptance procedure under Clause 6. M5 additionally requires the agreed Go-Live condition.
 
 3.3 Excluded measurements. No delivery milestone and no payment within the 12-week delivery window is conditional on any of the following:
 (a) achieving the 40% monthly close reduction;
 (b) achieving adoption by 150 of 200 staff; or
 (c) any availability figure measured after the Go-Live Date.
 
-For M3 and M5, the Acceptance Criteria require only the following capabilities, verified on test data:
+Only achievement of the targets and results in paragraphs (a) to (c) is excluded. All other Acceptance Criteria of the M3 and M5 stories and the Definition of Done remain fully applicable, including the following capabilities, verified on test data:
 (i) the platform records close_started_at and close_completed_at (story MET-3); and
 (ii) the platform generates the aggregate adoption report (story REL-4).
 
@@ -99,7 +103,7 @@
 
 4.2 Measurement Month. The Measurement Month is the first full calendar month that starts after the Go-Live Date.
 
-4.3 Report content and due date. The Vendor shall deliver a Success Measurement Report within 5 Business Days after close_completed_at is recorded on the platform for the Measurement Month. The report shall state:
+4.3 Report content and due date. Where close_completed_at is recorded on the platform for the Measurement Month, the Vendor shall deliver the Success Measurement Report within 5 Business Days after that record, including where one or more adoption metrics remain unavailable. The report shall state:
 (a) the percentage reduction in close duration against the Customer-signed baseline, compared with the 40% target, calculated from close_started_at and close_completed_at; and
 (b) the count of distinct active users (at least 1 login in the Measurement Month), per site and in total, compared with the target of 150 of 200. This count is reported in aggregate only, with small-cell suppression under Clause 13.
 
@@ -109,12 +113,14 @@
 (c) providing the works council evidence or recorded decision under Clause 13.5 before usage analytics are enabled; and
 (d) provisioning users in its identity provider.
 
-4.5 Long-stop date. If close_completed_at for the Measurement Month has not been recorded by the 20th Business Day after the Measurement Month ends, the following applies:
-(a) the Vendor shall deliver the report within 5 Business Days after that 20th Business Day, using the data then available;
-(b) the report shall mark each unmeasurable metric as 'not measurable: Customer dependency outstanding'; and
-(c) delivery of that report releases the related payment.
-
-4.6 Payment basis. The related payment is released on delivery of the report. It does not depend on whether either target is met.
+4.5 Long-stop and unavailable metrics. The long-stop is the 20th Business Day following the end of the Measurement Month. If close_completed_at has not been recorded by that date, the Vendor shall submit the Success Measurement Report within the following 5 Business Days using all available reliable data. Whether the report is delivered under Clause 4.3 or Clause 4.5, for each unavailable or unmeasurable metric, including adoption, the report shall identify the actual documented cause, supporting evidence, responsible party, remediation action and expected resolution date. Causes shall be classified as Customer dependency, Vendor failure, shared responsibility, external dependency or unresolved cause. Missing information shall never automatically be attributed to the Customer.
+
+4.6 Payment basis.
+(a) Where the report is delivered under Clause 4.3 or Clause 4.5, the related payment is released on delivery of a compliant report, subject to paragraphs (b) to (e). Missing adoption data does not automatically extend the reporting deadline, establish Customer responsibility or release payment where Vendor failure prevented measurement.
+(b) Where measurement is prevented solely by a documented Customer dependency and the Vendor has fulfilled its obligations, delivery of a compliant report releases the EUR 6,000 report payment.
+(c) Where Vendor failure prevents measurement, the affected payment remains pending until the Vendor remedies the failure and submits a compliant report, at no additional cost to the Customer.
+(d) Shared, external or disputed causes shall be escalated for documented resolution by the Steering Committee. Any undisputed amount remains payable under the agreed payment terms.
+(e) Payment shall not depend on achieving the 40% monthly-close improvement or adoption by 150 of 200 staff. These remain business success targets.
 
 === CLAUSE 5: Customer Dependencies ===
 The Customer shall provide each of the following by the stated date.
@@ -161,20 +167,22 @@
 
 The milestone demo shall be held within 3 Business Days of the notice.
 
-6.2 Customer decision. Within 10 Business Days of the notice, the Customer Project Sponsor shall issue either:
+6.2 Customer decision. Acceptance shall be assessed separately for each milestone against its agreed acceptance criteria and required deliverables. All mandatory deliverables must have been supplied and all material acceptance criteria satisfied before the milestone can be accepted. The 10-Business-Day review period commences only after a valid Milestone Completion Notice, delivery of the required evidence and a reasonable opportunity to inspect the completed work. Within that review period, the Customer Project Sponsor or another authorised Customer representative shall issue either:
 (a) a written acceptance; or
 (b) a written rejection that lists each failed Acceptance Criterion by story key, with reproducible evidence.
 
-The Customer may reject only for non-conformity with the Acceptance Criteria.
+The Customer may reject only for non-conformity with the Acceptance Criteria. Minor defects that do not materially impair the agreed functionality may be recorded for subsequent correction without preventing acceptance.
 
 6.3 Remediation. After a rejection, the Vendor shall remedy the listed failures and resubmit within 10 Business Days. Re-testing is limited to the listed criteria and the automated regression suite.
 
-6.4 Non-response and deemed acceptance. If the Customer issues neither an acceptance nor a rejection within the 10 Business Days, the following steps apply:
+6.4 Non-response and deemed acceptance. If the milestone is complete under Clause 3.2 and the Customer issues neither an acceptance nor a rejection within the 10-Business-Day review period, the following steps apply:
 (a) the Vendor shall issue a written Reminder Notice;
 (b) the Customer then has a cure period of 5 Business Days to accept or reject; and
 (c) if the Customer does not respond within that cure period, the milestone is deemed accepted on the next Business Day.
 
-6.5 Acceptance by use. Use of any milestone deliverable in production for business purposes other than UAT also constitutes acceptance of that milestone.
+Satisfaction of all material acceptance criteria and delivery of all mandatory deliverables are prerequisites for both explicit and deemed acceptance of each milestone. Silence, an offered demonstration, partial delivery or operational use alone shall not establish deemed acceptance where material acceptance criteria remain unsatisfied. All applicable mandatory statutory provisions remain unaffected.
+
+6.5 No acceptance by use. Testing, pilot deployment, partial operational use or business use of an individual deliverable shall not, by itself, constitute acceptance of the entire milestone or trigger the corresponding milestone payment. Acceptance does not affect the Customer's remedies for defects not disclosed at the time of acceptance.
 
 6.6 Limits of deemed acceptance. Deemed acceptance releases payment only. It does not constitute any of the following regulatory approvals:
 (a) approval of the records of processing register by the Customer DPO;
@@ -182,6 +190,7 @@
 (c) signature of the DPA.
 
 6.7 Escalation. If a milestone is rejected a third time, it is escalated to the Steering Committee. The Steering Committee shall meet within 3 Business Days of the escalation. Clause 23 applies thereafter.
+CITATIONS: fd9b26a56d42
 
 === CLAUSE 7: Fees, Invoicing and Payment ===
 7.1 Fixed price. The total fixed price is EUR 120,000. It covers all deliverables in Clause 2.1 and is payable according to the payment schedule.
@@ -260,11 +269,11 @@
 
 (f) assist the Customer with Articles 32 to 36 GDPR;
 
-(g) at the end of the services, at the Customer's choice, return or delete all Personal Data within 30 days and certify the deletion in writing, unless Union or Member State law requires storage; and
+(g) at the end of the services, at the Customer's choice, return or delete all Personal Data within 30 days. Where the Customer chooses return, the Vendor shall delete any existing copies after return; where the Customer chooses deletion, the Vendor shall delete all copies. In both cases deletion is subject only to retention required by Union or Member State law, and the Vendor shall certify the deletion in writing; and
 
 (h) make available all information necessary to demonstrate compliance with Article 28. The Vendor shall also allow audits by the Customer or its mandated auditor on 10 Business Days' notice, once per year and additionally after any personal data breach.
 
-10.3 Sub-processors. The Vendor shall engage only the sub-processors listed in the DPA, with the Customer's prior written authorisation. It shall give 30 days' written notice of any intended change, during which the Customer may object.
+10.3 Sub-processors. No sub-processor is authorised for the processing of Customer Personal Data at the project start. Until the Customer gives prior written permission for a named sub-processor, all sandbox processing shall use synthetic data only and no Customer Personal Data shall be disclosed to any sub-processor. Any sub-processor that will process Customer Personal Data requires the Customer's prior written approval. Before approval, the Vendor shall provide the sub-processor's legal name, location, processing purposes, data categories and authority. The Vendor shall impose on each sub-processor obligations equivalent to those in this Clause and Article 28 GDPR, including confidentiality, security, assistance, deletion and audit obligations. The Vendor shall give 30 days' written notice of any intended change to an approved sub-processor, during which the Customer may object. The Vendor remains liable for its sub-processors' acts and omissions.
 
 10.4 No processing for the Vendor's own purposes. The Vendor shall not process Customer Data for its own purposes, including marketing, benchmarking or training of any model. Processing beyond the Customer's instructions would make the Vendor a controller under Article 28(10) GDPR. Such processing is a material breach that is not capable of cure.
 
@@ -316,7 +325,7 @@
 CITATIONS: 4f9483fda419, 7f7fa2b892b1
 
 === CLAUSE 13: Employment Data and Aggregate-Only Reporting ===
-13.1 No identification of individuals. No report, API response, export, prediction or adoption measure shall identify an individual employee.
+13.1 No identification of individuals. Standard analytics dashboards, operational reports, business-facing API responses, ordinary exports, predictions and adoption measures must contain aggregate information only. They shall not identify an individual employee and must prevent reasonable re-identification of individual employees.
 
 13.2 Schema controls. The reporting schema and the predictions table shall contain no employee identifiers. This is enforced by the CI deny-list scan under stories PLAT-3, MET-2 and AI-3, which must return 0 matches.
 
@@ -335,7 +344,9 @@
 (b) confirm in writing within 4 hours that they are disabled; and
 (c) handle the usage events already collected in accordance with the Customer's written instruction.
 
-13.7 Identifying output detected. Any detected output that identifies an individual is a Severity 1 incident. The affected endpoint or export shall be disabled immediately until it is fixed.
+13.7 Identifying output detected. Any detected output that identifies an individual, other than output of the GDPR compliance workflow under Clause 13.8 delivered to the verified requesting individual, is a Severity 1 incident. The affected endpoint or export shall be disabled immediately until it is fixed.
+
+13.8 GDPR compliance workflow. The aggregate-only reporting requirement and the data subject rights requirement are both retained, with clearly separated processing purposes and access controls. Data subject access requests shall be handled through a separate, restricted GDPR compliance workflow under the Customer's documented instructions. This workflow may provide the requesting individual with their own personal data actually processed by the system. It is subject to appropriate identity verification, role-based access control, secure delivery, audit logging and protection of third-party rights. The system shall not collect additional employee identifiers solely to enable re-identification of anonymous analytics data. The GDPR compliance workflow must not create an employee monitoring or individual performance reporting capability.
 CITATIONS: 881f0c3b186b
 
 === CLAUSE 14: GDPR Documentation, Data Subject Rights and Retention ===
@@ -346,13 +357,13 @@
 (d) usage and adoption analytics; and
 (e) planning predictions.
 
-For each activity, the register shall state the purpose, data categories, data subject categories, recipients, third-country transfers (or 'none'), retention period and security measures. The register shall be versioned in the repository, with the Customer DPO's approval decision recorded.
+For each activity, the register shall state the purpose, data categories, data subject categories, recipients, third-country transfers (or 'none'), retention period and security measures. The register shall be versioned in the repository. Acceptance of the register requires the Customer DPO's written approval, which shall be recorded in the repository. If that approval cannot be obtained, the matter shall be handled through the documented change process in Clause 8.
 
 14.2 Access and erasure procedures (story GDPR-2). The Vendor shall deliver the procedures and tooling, which shall meet the following requirements:
-(a) a verified access request produces a machine-readable JSON or CSV bundle within 5 minutes;
+(a) a verified access request, handled through the restricted GDPR compliance workflow in Clause 13.8, produces within 5 minutes a machine-readable JSON or CSV bundle of the requesting individual's own personal data actually processed by the system. The bundle is delivered securely, the request is audit-logged and third-party rights are protected;
 (b) a verified erasure request leaves 0 identifying rows across all schemas, and audit_log retains only a pseudonymous reference;
 (c) backups expire within a maximum of 35 days; and
-(d) the procedure document defines the one-month response deadline, the identity verification steps, the owner (the Customer DPO, with execution by a user holding the admin role) and the escalation path to the Steering Committee.
+(d) the procedure document defines the one-month response deadline, the conditions for extending it by two further months for complex requests with notice to the data subject, the identity verification steps, the owner (the Customer DPO, with execution by a user holding the admin role) and the escalation path to the Steering Committee.
 
 14.3 Retention (story GDPR-3). The Vendor shall deliver a retention schedule. It shall state a retention period, rationale and deletion method for each of the following data categories:
 (a) accounts;
@@ -370,7 +381,7 @@
 (c) include a technical and organisational measures annex that is consistent with the Blueprint's non-functional requirements.
 
 The DPA is recorded as 'ready for signature' after both the Customer Legal Counsel and the Vendor Legal Counsel have commented on it.
-CITATIONS: 881f0c3b186b, 7f7fa2b892b1
+CITATIONS: 881f0c3b186b, 7f7fa2b892b1, 44eac8566c68
 
 === CLAUSE 15: EU AI Act: Planning Predictions ===
 15.1 Source of predictions. Planning predictions are produced by the Customer's planning model and consumed through the interface in Clause 5(e). The Vendor does not develop, train or modify that model.
@@ -400,9 +411,10 @@
 
 15.5 Prohibited classification. If the classification is prohibited, the prediction feature shall be disabled immediately and shall not be enabled in production.
 
-15.6 High-risk classification. If the classification is high-risk, the prediction feature shall remain disabled in production until the Customer Compliance Lead confirms in writing that all gaps assigned to the Customer are closed. Remediation of gaps assigned to the Vendor beyond the controls in AI-2 and AI-3 is subject to Clause 8.
+15.6 High-risk classification and production gate. The prediction feature shall not be enabled in production until all applicable mandatory conditions are met and all of the following are documented: (a) the applicable risk classification has been determined with written reasoning; (b) responsibility for each mandatory requirement and pre-deployment blocker has been allocated between the Customer and the Vendor; (c) all mandatory requirements and blockers to production deployment have been resolved, regardless of whether they are assigned to the Customer or the Vendor; and (d) the Customer Compliance Lead has confirmed in writing, with the involvement of a qualified legal specialist (qualified legal counsel), that all applicable mandatory conditions have been met and all legally required pre-deployment gaps are closed. An undetermined risk classification or any unresolved mandatory requirement or blocker keeps production deployment blocked. Synthetic demonstration of the prediction functionality is permitted without simulating or representing real production approval. Remediation of gaps assigned to the Vendor beyond the controls in AI-2 and AI-3 remains subject to Clause 8.
 
 15.7 Reassessment. Any change to the model or its use triggers a written reassessment under Clause 8 before the change is deployed.
+CITATIONS: 259c8c06b6f5
 
 === CLAUSE 16: Financial Reporting Controls ===
 16.1 Monthly reconciliation (story INT-3). For each closed month, the platform shall reconcile per-site shipment counts to the SAP extract. The result shall be either 0 variance, or a list of every variance by source record ID.
@@ -463,9 +475,12 @@
 18.7 Recovery objectives. The recovery point objective is 15 minutes or less. The recovery time objective is 4 hours or less.
 
 18.8 Service credits. For each full 0.1 percentage point by which availability falls below the target, the Vendor shall credit EUR 500, up to a maximum of EUR 3,000 per month. Service credits are the sole financial remedy for an availability shortfall. They do not affect Clause 23.
+CITATIONS: 884cdc7eefd9, 352286f16377
 
 === CLAUSE 19: Confidentiality ===
-19.1 Obligation. Each party shall keep the other party's Confidential Information confidential. It shall use that information solely for this SOW and disclose it only to employees, officers, professional advisers and subcontractors who need to know it and who are bound by written obligations at least as protective as this Clause.
+19.1 Definition and obligation. 'Confidential Information' means all non-public information disclosed by either party in connection with the project that is identified as confidential, or that a reasonable recipient would understand to be confidential given its nature or the circumstances of disclosure, regardless of whether it is marked as confidential. This includes commercial terms, pricing, business processes, operational data, technical architecture, source code, security information, credentials, customer information, personal data (including Customer Data) and project documentation. This definition is subject to the exclusions in Clause 19.3.
+
+Each party shall keep the other party's Confidential Information confidential. It shall use that information solely for the purposes of performing this SOW. It shall restrict disclosure to authorised personnel and subcontractors who have a genuine need to know and are bound by equivalent confidentiality obligations.
 
 19.2 Protection measures. Confidential Information shall be protected by encryption in transit and at rest and by role-based access controls. The level of protection shall be no lower than the receiving party applies to its own confidential information.
 
@@ -475,27 +490,29 @@
 (c) is independently developed; or
 (d) is lawfully received from a third party without restriction.
 
-19.4 Compelled disclosure. Where disclosure is required by law, the receiving party shall, where lawfully permitted, notify the disclosing party within 2 Business Days. It shall disclose only the minimum required.
+19.4 Compelled disclosure. Where disclosure is required by law, the receiving party shall, where lawfully permitted, notify the disclosing party before the disclosure. It shall disclose only the necessary information.
 
 19.5 Trade secrets. Confidential Information may constitute a trade secret under Directive (EU) 2016/943.
 
-19.6 Survival. These obligations survive for five years after termination. They survive indefinitely for trade secrets and for personal data.
-
-19.7 Liability. Liability for breach of this Clause is capped under Clause 22.
+19.6 Survival. These obligations survive for five years after termination. Trade secrets remain protected for as long as they qualify as trade secrets. Applicable data protection obligations remain unaffected.
+
+19.7 Liability. Liability for breach of this Clause is capped under Clause 22. The caps in Clause 22 and Schedule 5 are proposed limits only and are TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW; qualified legal counsel for the Customer must review them before signature.
 CITATIONS: b00e68518616, f120c604fb6f
 
 === CLAUSE 20: Intellectual Property ===
 20.1 Background IP. Each party retains all rights in its Background IP. The Customer grants the Vendor a non-exclusive, royalty-free licence to use the Customer's Background IP and Customer Data. That licence is limited to performing this SOW and ends on termination.
 
-20.2 Foreground IP. All intellectual property rights in deliverables created specifically for the Customer under this SOW vest in the Customer when the fees for the related milestone are paid. On that payment, the Vendor hereby assigns all such rights with full title guarantee. It shall execute any document the Customer requests within 10 Business Days to perfect the assignment.
-
-20.3 Vendor Background IP in deliverables. Where Vendor Background IP is embedded in a deliverable, the Vendor grants the Customer a perpetual, irrevocable, royalty-free, non-exclusive licence to use and modify that Background IP as part of the deliverable.
-
-20.4 Open-source components. Open-source components remain under their own licences. They are listed in a software bill of materials delivered at M5.
+20.2 Foreground IP. For all bespoke deliverables created specifically for this project, including source code, documentation, configurations and technical designs, the Customer shall receive exclusive, worldwide rights of use when the fees for the related milestone are paid. These rights last for the full duration of the applicable intellectual property rights, with no additional licence fees beyond the agreed contract price. They include operation, reproduction, modification, adaptation, further development, distribution, maintenance, transfer and sublicensing to the extent legally permissible. To the extent an outright assignment is available under applicable law, the Vendor assigns such rights on that payment. To the extent it is unavailable under mandatory law, the Customer receives the exclusive rights of use set out in this Clause 20.2. The Supplier shall obtain all necessary permissions from its employees, authors and subcontractors to grant these rights. It shall execute any document the Customer requests within 10 Business Days to perfect them.
+
+Upon termination for convenience under Clause 23.3, payment of the applicable pro-rata fee for completed stories meeting their agreed Acceptance Criteria shall constitute full payment for those specific completed and paid-for deliverables for the purposes of this Clause 20. The Customer shall receive the same exclusive, worldwide rights of use in those bespoke deliverables as it would receive upon payment of a fully completed milestone, for the full duration of the applicable intellectual property rights. These rights include operation, reproduction, modification, adaptation, maintenance, further development, distribution and sublicensing to the extent legally permissible, including the right to engage a replacement supplier to complete or maintain the solution. The Vendor shall provide the corresponding source code, documentation, configuration files, technical specifications, test assets and build and deployment instructions necessary to use, maintain and continue development of the paid-for deliverables. The Customer shall not be required to pay the remaining unperformed portion of a milestone as a condition for obtaining rights in completed and paid-for work. No additional foreground rights are granted in incomplete or unpaid work unless separately agreed in writing. Rights already granted in paid-for deliverables shall survive termination.
+
+20.3 Vendor Background IP in deliverables. Pre-existing Supplier intellectual property remains with the Supplier. Where Vendor Background IP is incorporated into a deliverable, the Vendor grants the Customer a perpetual, irrevocable, non-exclusive, worldwide, royalty-free licence. The licence covers use and modification of that Background IP as part of the deliverable for the full period necessary to operate, maintain and further develop the solution.
+
+20.4 Third-party and open-source components. Third-party and open-source components shall be disclosed and remain subject to their applicable licence terms. They are listed in a software bill of materials delivered at M5. Mandatory statutory rights of authors remain unaffected.
 
 20.5 No licence-back. The Vendor receives no licence to reuse the deliverables or Customer Data. Clause 10.4 applies.
 
-20.6 Liability. Infringement liability is capped under Clause 22.
+20.6 Liability. Infringement liability is capped under Clause 22. The caps in Clause 22 and Schedule 5 are proposed limits only and are TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW; qualified legal counsel for the Customer must review them before signature.
 CITATIONS: d4921d32aebd
 
 === CLAUSE 21: Warranty ===
@@ -514,6 +531,8 @@
 (c) use contrary to the documentation.
 
 === CLAUSE 22: Limitation of Liability ===
+NOTICE — UNCONFIRMED LIMITS: The liability caps in this Clause and in Schedule 5 are proposed limits only and are TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW. They must be reviewed by qualified legal counsel for the Customer before signature and are not agreed operative terms until confirmed by the Customer in writing. No amount in this Clause or Schedule 5 is approved by this revision.
+
 22.1 General cap. Subject to Clauses 22.2 to 22.5, each party's total aggregate liability under this SOW, whether in contract, tort, negligence, breach of statutory duty or otherwise, shall not exceed EUR 120,000.
 
 22.2 Data protection cap. Liability for breach of Clauses 10 to 14 (data protection and international transfers) is subject to a separate aggregate cap of EUR 240,000 per party. This liability does not count against the cap in Clause 22.1.
@@ -552,8 +571,8 @@
 23.4 Unlawful processing. Where processing becomes unlawful, Clauses 10.5, 11.5, 13.6 and 15.5 apply immediately. If the affected processing cannot lawfully resume within 30 days, either party may terminate the affected part of the services by written notice.
 
 23.5 Consequences of termination. On termination:
-(a) the Vendor shall return or delete Customer Data under Clause 10.2(g) within 30 days and certify the deletion in writing; and
-(b) rights in paid deliverables vest under Clause 20.
+(a) the Vendor shall return or delete Customer Data under Clause 10.2(g) within 30 days, delete any existing copies after return or deletion (subject only to retention required by Union or Member State law), and certify the deletion in writing; and
+(b) rights in paid-for deliverables, including completed stories paid for under Clause 23.3(b), are granted under Clause 20.2, and the Vendor shall provide the materials described there. Rights already granted in paid-for deliverables survive termination.
 
 Clauses 19, 20, 22 and 24 survive termination.
 CITATIONS: 6f8b880dd29a, 7f7fa2b892b1
@@ -572,13 +591,13 @@
 
 2. Demo. The milestone demo is held within 3 Business Days of the notice.
 
-3. Decision. Within 10 Business Days of the notice, the Customer Project Sponsor either accepts in writing, or rejects in writing listing each failed criterion by story key.
+3. Decision. Acceptance is assessed separately for each milestone. All mandatory deliverables must be supplied and all material acceptance criteria satisfied before acceptance. Within 10 Business Days, starting only after a valid notice, delivery of the required evidence and a reasonable opportunity to inspect, the Customer Project Sponsor either accepts in writing, or rejects in writing listing each failed criterion by story key. Minor defects that do not materially impair the agreed functionality may be recorded for subsequent correction without preventing acceptance.
 
 4. Remediation. The Vendor fixes rejected items and resubmits within 10 Business Days.
 
-5. Non-response. If the Customer gives no decision within 10 Business Days, the Vendor issues a written Reminder Notice. The Customer then has a 5 Business Day cure period. If it still does not respond, the milestone is deemed accepted on the next Business Day.
-
-6. Acceptance by use. Business use of a deliverable in production, other than for UAT, also constitutes acceptance.
+5. Non-response. If the Customer gives no decision within 10 Business Days, the Vendor issues a written Reminder Notice. The Customer then has a 5 Business Day cure period. If it still does not respond, the milestone is deemed accepted on the next Business Day. Deemed acceptance requires a completed milestone with all material acceptance criteria satisfied and all mandatory deliverables supplied. Silence, an offered demonstration, partial delivery or operational use alone does not establish it. Mandatory statutory provisions remain unaffected.
+
+6. No acceptance by use. Testing, pilot deployment, partial operational use or business use of an individual deliverable does not, by itself, constitute acceptance of the entire milestone or trigger its payment. Remedies for undisclosed defects are preserved.
 
 7. Limits. Deemed acceptance releases payment only. It is not a regulatory approval by the Customer DPO, Customer Compliance Lead or Customer Legal Counsel.
 
@@ -600,7 +619,7 @@
 
 2. Instructions and security. Processing takes place only on documented instructions. Article 32 measures apply: AES-256 encryption at rest, TLS 1.2 or higher, pseudonymisation and role-based access control.
 
-3. Sub-processors and audits. Sub-processors require prior written authorisation. The Customer has audit rights.
+3. Sub-processors and audits. No sub-processor is authorised for Customer Personal Data processing at the project start; any sub-processor requires the Customer's prior written approval and obligations equivalent to Clause 10 and Article 28 GDPR. Until that permission, sandbox processing uses synthetic data only. No sub-processor names or authorities are asserted. The Customer has audit rights.
 
 4. Hosting and transfers. Hosting is EU-only. Any third-country transfer requires Customer instruction, SCCs under Decision (EU) 2021/914 and a documented transfer impact assessment.
 
@@ -610,24 +629,26 @@
 
 7. Usage analytics. Usage analytics stay disabled until the works council evidence or recorded decision is provided.
 
-8. Documentation and tooling. The Vendor delivers the records of processing register, the access and erasure tooling (one-month deadline), and the retention schedule with a daily purge.
+8. Documentation and tooling. The Vendor delivers the records of processing register, the access and erasure tooling (one-month deadline, with the two-month extension for complex requests on notice to the data subject), and the retention schedule with a daily purge.
 
 9. Unlawful processing. Any unlawful processing or transfer stops immediately, with no grace period.
 
-10. Liability. Data protection and transfer breaches carry their own cap of EUR 240,000 per party.
+10. Liability. Data protection and transfer breaches carry their own cap of EUR 240,000 per party. The caps in Clause 22 and Schedule 5 are TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW and remain proposed limits only.
 
 === STRUCTURED FIELD: intellectual_property ===
 1. Background IP. Each party retains its own Background IP.
 
-2. Foreground IP. Rights in deliverables created for the Customer vest in the Customer when the related milestone fee is paid. The Vendor assigns those rights with full title guarantee.
-
-3. Embedded Vendor IP. Vendor Background IP embedded in a deliverable is licensed to the Customer perpetually, irrevocably and royalty-free.
-
-4. Open source. Open-source components remain under their own licences and are listed in a software bill of materials at M5.
+2. Foreground IP. When the related milestone fee is paid, the Customer receives exclusive, worldwide rights of use in bespoke deliverables for the full duration of the applicable rights, with no additional licence fees. These rights include operation, reproduction, modification, adaptation, further development, distribution, maintenance, transfer and sublicensing to the extent legally permissible. Outright assignment applies where available under applicable law.
+
+2A. Termination for convenience. Payment of the pro-rata fee for completed stories meeting their Acceptance Criteria constitutes full payment for those deliverables under Clause 20. The Customer receives the same exclusive rights in them, including the right to engage a replacement supplier, together with the corresponding source code, documentation and build materials. No foreground rights are granted in incomplete or unpaid work. Rights already granted survive termination.
+
+3. Embedded Vendor IP. Vendor Background IP remains with the Vendor. Where it is embedded in a deliverable, it is licensed to the Customer on a non-exclusive, worldwide, perpetual, irrevocable and royalty-free basis for the full period necessary to operate, maintain and further develop the solution.
+
+4. Third-party and open source. Third-party and open-source components are disclosed, remain under their own licences and are listed in a software bill of materials at M5. Mandatory statutory rights of authors remain unaffected.
 
 5. No licence-back. The Vendor receives no licence-back of the deliverables or Customer Data.
 
-6. Liability. IP infringement and confidentiality liability share a separate cap of EUR 240,000 per party.
+6. Liability. IP infringement and confidentiality liability share a separate cap of EUR 240,000 per party. The caps in Clause 22 and Schedule 5 are TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW and remain proposed limits only.
 
 === STRUCTURED FIELD: termination ===
 1. Material breach. A party may terminate after written notice and a 30-day cure period. The cure period extends to 60 days where a dated remediation plan has been delivered within 10 days and is being followed.
@@ -642,33 +663,35 @@
 
 6. Unlawful processing. The affected processing stops immediately. If it cannot lawfully resume within 30 days, either party may terminate the affected part.
 
-7. Exit. The Vendor returns or deletes Customer Data within 30 days and certifies the deletion in writing.
+7. Exit. The Vendor returns or deletes Customer Data within 30 days, deletes any existing copies after return or deletion (subject only to retention required by Union or Member State law), and certifies the deletion in writing.
+
+8. Rights on termination. Payment of the pro-rata fee for completed stories meeting their Acceptance Criteria constitutes full payment for those deliverables under Clause 20. The Customer receives the same exclusive, worldwide rights of use in them, and the Vendor provides the corresponding source code, documentation and build and deployment materials. No foreground rights are granted in incomplete or unpaid work. Rights already granted in paid-for deliverables survive termination.
 
 === PAYMENT SCHEDULE ===
-1. M1 Foundation, Security and Audit Baseline (EUR 18,000) | 15.0% | Acceptance of M1 under Clause 6, whether actual or deemed. Planned for the end of Week 2. Stories PLAT-1 to PLAT-3, SEC-1 and SEC-2 meet their Acceptance Criteria.
-2. M2 Salesforce and SAP Data Integration (EUR 24,000) | 20.0% | Acceptance of M2 under Clause 6, whether actual or deemed. Planned for the end of Week 5. Stories INT-1 to INT-5 meet their Acceptance Criteria against the Customer sandboxes.
-3. M3 Aggregate Metrics, Dashboard and Monthly Close (EUR 30,000) | 25.0% | Acceptance of M3 under Clause 6, whether actual or deemed. Planned for the end of Week 8. Stories MET-1 to MET-3 and DASH-1 to DASH-4 meet their Acceptance Criteria.
-4. M4 GDPR and EU AI Act Compliance Controls (EUR 18,000) | 15.0% | Acceptance of M4 under Clause 6, whether actual or deemed. Planned for the end of Week 10. Stories GDPR-1 to GDPR-4 and AI-1 to AI-3 meet their Acceptance Criteria.
-5. M5 Hardening, SLA, Adoption and Go-Live (EUR 24,000) | 20.0% | Acceptance of M5 under Clause 6, whether actual or deemed, and occurrence of the Go-Live Date. Planned for the end of Week 12. Stories REL-1 to REL-6 meet their Acceptance Criteria. This trigger excludes achievement of the adoption, close-time and post-go-live availability results.
-6. Post-Go-Live Success Measurement Report (EUR 6,000) | 5.0% | Delivery of the Success Measurement Report under Clause 4. The report is due within 5 Business Days after close_completed_at is recorded for the Measurement Month, or on the long-stop date in Clause 4.5. Payment is not conditional on achieving the 40% or 150-of-200 targets.
+1. M1 Foundation, Security and Audit Baseline (EUR 18,000) | 15.0% | Acceptance of M1 under Clause 6, whether actual or deemed, with all mandatory deliverables supplied and all material acceptance criteria satisfied. Partial or operational use alone does not trigger payment. Planned for the end of Week 2. Stories PLAT-1 to PLAT-3, SEC-1 and SEC-2 meet their Acceptance Criteria.
+2. M2 Salesforce and SAP Data Integration (EUR 24,000) | 20.0% | Acceptance of M2 under Clause 6, whether actual or deemed, with all mandatory deliverables supplied and all material acceptance criteria satisfied. Partial or operational use alone does not trigger payment. Planned for the end of Week 5. Stories INT-1 to INT-5 meet their Acceptance Criteria against the Customer sandboxes.
+3. M3 Aggregate Metrics, Dashboard and Monthly Close (EUR 30,000) | 25.0% | Acceptance of M3 under Clause 6, whether actual or deemed, with all mandatory deliverables supplied and all material acceptance criteria satisfied. Partial or operational use alone does not trigger payment. Planned for the end of Week 8. Stories MET-1 to MET-3 and DASH-1 to DASH-4 meet their Acceptance Criteria.
+4. M4 GDPR and EU AI Act Compliance Controls (EUR 18,000) | 15.0% | Acceptance of M4 under Clause 6, whether actual or deemed, with all mandatory deliverables supplied and all material acceptance criteria satisfied. Partial or operational use alone does not trigger payment. Planned for the end of Week 10. Stories GDPR-1 to GDPR-4 and AI-1 to AI-3 meet their Acceptance Criteria.
+5. M5 Hardening, SLA, Adoption and Go-Live (EUR 24,000) | 20.0% | Acceptance of M5 under Clause 6, whether actual or deemed, with all mandatory deliverables supplied and all material acceptance criteria satisfied (partial or operational use alone does not trigger payment), and occurrence of the Go-Live Date. Planned for the end of Week 12. Stories REL-1 to REL-6 meet their Acceptance Criteria. This trigger excludes achievement of the adoption, close-time and post-go-live availability results.
+6. Post-Go-Live Success Measurement Report (EUR 6,000) | 5.0% | Delivery of the Success Measurement Report under Clause 4, due within 5 Business Days after close_completed_at is recorded for the Measurement Month (including where one or more adoption metrics are unavailable), or within 5 Business Days after the 20-Business-Day long-stop in Clause 4.5 where close_completed_at has not been recorded. Payment follows Clause 4.6: a documented Customer dependency may release the report payment; Vendor failure keeps the affected payment pending; shared, external or disputed causes are escalated for documented resolution; payment is not conditional on achieving the 40% or 150-of-200 targets.
 
 === COMPLIANCE NOTES ===
-[0] Personal data (GDPR) flag: addressed in Clauses 10 (cites 881f0c3b186b, 7f7fa2b892b1 and f90ad9d10ecc), 11 (cites dbac3ab782d4), 12 (cites 4f9483fda419) and 14, and in Schedule 3.
-[1] Employment data flag: addressed in Clause 13 through aggregate-only reporting, the deny-list scan, small-cell suppression, pseudonymous usage identifiers and the works council gate. Only the pseudonymisation element is supported by evidence (881f0c3b186b). EVIDENCE GAP: no retrieved passage covers works council consultation, employee monitoring or small-cell suppression thresholds.
-[2] EU AI Act flag: addressed in Clause 15. EVIDENCE GAP: Clause 15 has no citation because the corpus returned no EU AI Act passage. Retrieval needs to cover risk classification, Annex III point 4, Articles 9 to 15, transparency and human oversight. The risk classification itself is undetermined until story AI-1 is complete.
+[0] Personal data (GDPR) flag: addressed in Clauses 10 (cites 881f0c3b186b, 7f7fa2b892b1, f90ad9d10ecc), 11 (cites dbac3ab782d4, 881f0c3b186b), 12 (cites 4f9483fda419, 7f7fa2b892b1) and 14 (cites 881f0c3b186b, 7f7fa2b892b1, 44eac8566c68), and in Schedule 3.
+[1] Employment data flag: addressed in Clause 13 through aggregate-only reporting, the deny-list scan, small-cell suppression, pseudonymous usage identifiers and the works council gate. Only the pseudonymisation element is supported by evidence (881f0c3b186b). EVIDENCE GAP: the approved corpus contains no German works-council (Betriebsrat), employee-monitoring or small-cell-suppression source; those elements require Customer evidence and no citation is claimed for them.
+[2] EU AI Act flag: addressed in Clause 15. Clause 15 cites 259c8c06b6f5. The approved corpus also contains available EU AI Act passages: Prohibited artificial intelligence practices (b87da921029d, 6e0d879b4a4d, 2d6699aba251); High-risk classification and value chain responsibilities (31c03812ceac, 259c8c06b6f5); Provider obligations for high-risk AI systems (e0f312e9b2e9, fb536b3f9634, fdbedf260a86); Transparency duties and human oversight measures (30f3c2403f26, 5d818e93f681); Technical documentation and automatic logging obligations (41ce0ae7e37c, 396fe37e72cf); Deployer obligations and fundamental rights impact assessment (dc39b96932fb, b8ac43af7ba6). These passages are available for the Clause 15 assessment; they do not all support every statement in Clause 15 and are not all cited by it. The risk classification remains undetermined until story AI-1 is complete. EVIDENCE GAP: the approved corpus contains no German works-council (Betriebsrat) source; Clause 13.5 requires Customer evidence or a recorded decision.
 [3] Financial reporting flag: addressed in Clause 16. EVIDENCE GAP: Clause 16 has no citation because no retrieved passage covers financial reporting controls, reconciliation or audit trails for the monthly close.
 [4] EVIDENCE GAP for Clauses 3 (Delivery Milestones), 4 (Post-Go-Live Success Measurement) and 5 (Customer Dependencies): these clauses are uncited. Their terms derive from the scope and the Blueprint. No contractual passage on milestone or dependency mechanics was retrieved.
-[5] EVIDENCE GAP for Clause 6 (Acceptance): no retrieved passage covers acceptance testing, deemed acceptance or cure-period mechanics. The non-response mechanism (Reminder Notice, 5 Business Day cure period, then deemed acceptance) is a drafting term.
+[5] EVIDENCE GAP for Clause 6 (Acceptance): Clause 6 cites fd9b26a56d42, which covers acceptance testing, deemed acceptance and warranty periods. The cited passage uses a 30-day acceptance-testing period; Clause 6's 10-Business-Day review and 5-Business-Day reminder periods remain drafting terms. EVIDENCE GAP remains for the non-response and cure-period mechanics.
 [6] EVIDENCE GAP for Clause 8 (Change Control): only the requirement to reassess the controller and processor allocation is supported (f90ad9d10ecc). The Change Request and Change Order procedure is uncited.
 [7] EVIDENCE GAP for Clause 9 (Governance, Roles and Access Control): only the role-based access control element is supported (881f0c3b186b). The Steering Committee and break-glass terms are uncited.
-[8] EVIDENCE GAP for Clause 14 (GDPR Documentation): the records of processing register under Article 30 and the retention schedule have no supporting passage. Only the data subject assistance and deletion elements are supported (881f0c3b186b, 7f7fa2b892b1).
-[9] EVIDENCE GAP for Clause 18 (Service Levels): no SLA, availability or service-credit passage was retrieved. The 99.5% target is the Blueprint's proposed figure. The response times, exclusions and credit amounts are proposed drafting terms for Customer confirmation.
+[8] EVIDENCE GAP for Clause 14 (GDPR Documentation): Clause 14 cites 881f0c3b186b, 7f7fa2b892b1, 44eac8566c68. The one-month response deadline and the two-month extension for complex requests with notice to the data subject are supported by 44eac8566c68. The records of processing register under Article 30 and the retention schedule have no supporting passage; EVIDENCE GAP remains for those elements.
+[9] EVIDENCE GAP for Clause 18 (Service Levels): Clause 18 cites 884cdc7eefd9, 352286f16377. 884cdc7eefd9 covers service levels, measurement and service credits; 352286f16377 covers service-credit application and the sole-financial-remedy wording. The cited passage states a higher monthly availability commitment than the SOW's 99.5% Blueprint figure; the SOW's 99.5% target and the response times, exclusions and credit amounts remain proposed drafting terms for Customer confirmation.
 [10] EVIDENCE GAP for Clause 21 (Warranty): no warranty passage was retrieved. The 90-day period and the fix times are proposed drafting terms.
 [11] EVIDENCE GAP for Clause 24 (Governing Law): no governing-law passage was retrieved. German law is assumed in the scope.
-[12] Departure from evidence on liability (Clause 22): e352c88b55d7 uses a cap based on 12 months of fees and leaves confidentiality and IP uncapped. Per drafting policy, this SOW instead states fixed caps: EUR 120,000 general, EUR 240,000 for data protection and transfers, and EUR 240,000 for confidentiality and IP. It also allocates combined incidents between those caps. The Customer must confirm all three amounts. These figures supersede the 'TO BE CONFIRMED BY CLIENT' placeholder in Blueprint story REL-5.
+[12] Unconfirmed liability limits (Clause 22 and Schedule 5): the proposed caps remain the existing amounts — EUR 120,000 general, EUR 240,000 for data protection and transfers, and EUR 240,000 for confidentiality and IP — with the existing combined-incident allocation and unlimited-liability carve-outs unchanged. They are TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW and are not agreed operative terms until the Customer confirms them in writing after qualified legal counsel review. The figures replace the evidence-based 12-month-fees cap in e352c88b55d7 as a departure; REL-5 remains open until that confirmation.
 [13] Departure from evidence on IP (Clause 20): the licence-back in d4921d32aebd clause 8.3 is deliberately excluded. Allowing the Vendor to reuse the deliverables would conflict with the processor role analysed in f90ad9d10ecc.
 [14] Breach notification (Clause 12): the 24-hour deadline for the Vendor's notice to the Customer is a contractual tightening of the 'without undue delay' standard in 4f9483fda419. It is set so the Customer can meet its own 72-hour Article 33 deadline.
-[15] Data protection timing: M2 processes data from the Customer sandboxes before the DPA under story GDPR-4 is delivered in M4. Clause 10 therefore makes the Article 28 terms binding from the Effective Date. The full DPA must be signed before production Personal Data is ingested.
+[15] Data protection timing: M2 sandbox processing precedes delivery of the DPA under story GDPR-4 in M4. Clause 10.3 authorises no sub-processor at the project start and requires synthetic data only until the Customer gives prior written permission. The Article 28 terms are binding from the Effective Date; the full DPA must be signed before production Personal Data is ingested.
 [16] Unlawful processing or transfers stop immediately, with no grace window. See Clauses 10.5, 11.5, 13.6 and 15.5.
 [17] Deemed acceptance under Clause 6 releases payment only. It never substitutes for the regulatory approvals of the Customer DPO, the Customer Compliance Lead or the Customer Legal Counsel.
 
@@ -861,7 +884,7 @@
   "location": "EU only: AWS eu-central-1, or an Azure EU region approved by the Customer in writing.",
   "nature_and_purpose": "Ingestion, storage, aggregation and display of operational metrics. Monthly close reconciliation. Aggregate adoption measurement. Display and human review of planning predictions. Audit logging and security.",
   "schedule": "3",
-  "sub_processors": "As listed in the DPA under story GDPR-4, with the Customer's prior written authorisation.",
+  "sub_processors": "No sub-processor is authorised for Customer Personal Data processing at the project start. Until the Customer gives prior written permission, the sandbox uses synthetic data only and no Customer Personal Data is disclosed to any sub-processor. Any sub-processor for Customer Personal Data processing requires the Customer's prior written approval and must be identified by legal name, location, processing purposes, data categories and authority. Each authorised sub-processor must be bound by obligations equivalent to this Schedule, Clause 10 and Article 28 GDPR. No sub-processor names, locations, authorities or contracts are asserted in this Schedule; the Vendor must obtain them through the approval process.",
   "subject_matter_and_duration": "Operation of the customer analytics platform, from the Effective Date until Customer Data is returned or deleted under Clause 10.2(g).",
   "title": "Article 28 Processing Particulars"
 }
@@ -898,8 +921,10 @@
     "Wilful misconduct",
     "Fees properly due",
     "Any liability that cannot be limited under mandatory applicable law"
-  ]
+  ],
+  "confirmation_status": "TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW",
+  "legal_review_note": "The caps and the allocation between them are proposed limits only. Qualified legal counsel for the Customer must review them before signature; no liability figure is approved until the Customer confirms it in writing."
 }
 
 === EVIDENCE IDS ===
-f120c604fb6f, b87a1eb1b9b0, 6f8b880dd29a, 881f0c3b186b, d4921d32aebd, f90ad9d10ecc, dbac3ab782d4, e352c88b55d7, 7f7fa2b892b1, 12d141c21872, 4f9483fda419, b00e68518616
+f120c604fb6f, b87a1eb1b9b0, 6f8b880dd29a, 881f0c3b186b, d4921d32aebd, f90ad9d10ecc, dbac3ab782d4, e352c88b55d7, 7f7fa2b892b1, 12d141c21872, 4f9483fda419, b00e68518616, 884cdc7eefd9, fd9b26a56d42, 6e572775f45a, 352286f16377, 5e57b16b0eba, 276495471eb7, 0cf5fd28f625, ec708ccf5d33, dfba475c94a2, 22a07e719f0a, 259c8c06b6f5, 08ac0709bfd0, 44eac8566c68, b87da921029d, 6e0d879b4a4d, 2d6699aba251, 31c03812ceac, e0f312e9b2e9, fb536b3f9634, fdbedf260a86, 30f3c2403f26, 5d818e93f681, 41ce0ae7e37c, 396fe37e72cf, dc39b96932fb, b8ac43af7ba6
```
