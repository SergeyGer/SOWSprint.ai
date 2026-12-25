# Phase 5.12A — Revision 7 diffs

This file contains the full comparison Revision 1 → Revision 7 and Revision 6 → Revision 7, including every changed clause, structured field, metadata field and attached schedule. Revisions 1 to 6 remain unchanged; Revision 7 is a candidate only.

- Revision 1 document SHA-256: `bdd79648779d611780a0f9a048d793a13fac91cf76677e1ec50d3667cbf2a55a`
- Revision 6 document SHA-256: `c502ace9af7e0f78e34929fc28f7f59df6ed303e1598c77d889654fe9a096e6c`
- Revision 7 candidate document SHA-256: `1e87f893f9c67c9ae12ecef8aece49f9a38ae9f83170727a347bc4b9755435ce`
- Blueprint v1.1 SHA-256: `7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae`
- Blueprint v1.2 SHA-256: `e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb`

## Revision 1 → Revision 7

### Clauses

| Clause | Change |
|---|---|
| 1 | changed |
| 2 | changed |
| 3 | changed |
| 4 | changed |
| 5 | changed |
| 6 | changed |
| 7 | unchanged |
| 8 | changed |
| 9 | unchanged |
| 10 | changed |
| 11 | unchanged |
| 12 | unchanged |
| 13 | changed |
| 14 | changed |
| 15 | changed |
| 16 | changed |
| 17 | unchanged |
| 18 | changed |
| 19 | changed |
| 20 | changed |
| 21 | changed |
| 22 | changed |
| 23 | changed |
| 24 | changed |

Changed clauses: 1, 2, 3, 4, 5, 6, 8, 10, 13, 14, 15, 16, 18, 19, 20, 21, 22, 23, 24

### Clause 1

```diff
--- Revision 1 clause 1
+++ Revision 7 clause 1
@@ -1,12 +1,12 @@
-1.1 'Effective Date' means the date of the last signature of this SOW.
+1.1 'Effective Date' means the date of the last signature of this SOW. It is not the date of generation, import or a planned project start date. Until the last signature this SOW is not effective and no Effective Date is assigned.
 
-1.2 'Week N' means the Nth period of seven calendar days starting on the Effective Date.
+1.2 'Week N' means the Nth period of seven calendar days starting on the Effective Date. Milestone periods in this SOW are expressed as relative Week periods. Any calendar date derived from the Effective Date is informational unless expressly stated; a change to the Effective Date requires a new revision and does not silently amend the approved milestone schedule.
 
 1.3 'Business Day' means Monday to Friday, excluding public holidays in the State of Berlin.
 
-1.4 'Blueprint' means the technical blueprint for this engagement. It defines Milestones M1 to M5, the epics and stories identified by their story keys (for example PLAT-1 and SEC-2), the non-functional requirements and the Definition of Done.
+1.4 'Blueprint' means the Technical Blueprint attached as Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb. It defines Milestones M1 to M5, the epics and stories identified by their story keys (for example PLAT-1 and SEC-2), the story points, dependencies, Acceptance Criteria, non-functional requirements and the Definition of Done. Any change to Schedule 6 requires a new revision under Clause 8 and invalidates any prior approval of the changed Blueprint version; it does not take effect by silently updating this SOW.
 
-1.5 'Acceptance Criteria' means, for each story, the given/when/then criteria stated in the Blueprint together with the Blueprint's Definition of Done.
+1.5 'Acceptance Criteria' means, for each story, the given/when/then criteria stated in the Blueprint, together with all applicable requirements of the Blueprint's Definition of Done.
 
 1.6 'Customer Data' means all data supplied by or extracted from the Customer's systems, including Salesforce and SAP data, identity attributes and usage events. 'Personal Data' has the meaning given in Article 4(1) of Regulation (EU) 2016/679 (GDPR).
 
```

### Clause 2

```diff
--- Revision 1 clause 2
+++ Revision 7 clause 2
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
+2.3 Precedence. Clause 2.1 is a high-level scope summary. Omission of an individual activity from that summary shall not exclude an obligation expressly included in the Blueprint attached as Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb. The detailed Blueprint requirements shall prevail over omissions in the high-level scope summary. Any direct contradiction with an express contractual exclusion shall be escalated for written resolution before the affected work proceeds. Any change to the Blueprint is a Change Request under Clause 8 and creates a new revision; it does not apply silently.
+
+2.4 Change Orders. A paid Change Order under Clause 8 is required only for genuinely additional or changed requirements outside the agreed baseline scope. Correction of defects, completion of agreed deliverables and remediation of failures against existing acceptance criteria shall not constitute additional chargeable work. Any Change Order affecting price, scope, the Blueprint or delivery dates requires prior written approval by authorised representatives of both parties.
+
+2.5 Price coverage. The agreed fixed contract price in Clause 7.1 covers the complete delivery scope defined by this Clause 2, the Blueprint attached as Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb, all M1–M5 milestones, associated epics and stories, acceptance criteria, non-functional requirements and the Definition of Done. This includes all expressly agreed training, documentation, testing, integration, deployment and handover activities, including the six distribution-centre training sessions and the bilingual user guide required by REL-6.
```

### Clause 3

```diff
--- Revision 1 clause 3
+++ Revision 7 clause 3
@@ -1,4 +1,4 @@
-3.1 Milestone schedule. The Vendor shall deliver the milestones below, which match the Blueprint exactly:
+3.1 Milestone schedule. The Vendor shall deliver the milestones below, which match the Blueprint attached as Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb, exactly. All milestone periods are relative to the Effective Date; no calendar milestone date is fixed by this revision except through the Effective Date.
 
 (a) M1 Foundation, Security and Audit Baseline. Duration 2 weeks; planned completion end of Week 2. Stories: PLAT-1, PLAT-2, PLAT-3, SEC-1 and SEC-2.
 
@@ -10,15 +10,22 @@
 
 (e) M5 Hardening, SLA, Adoption and Go-Live. Duration 2 weeks; planned completion end of Week 12. Stories: REL-1, REL-2, REL-3, REL-4, REL-5 and REL-6.
 
-3.2 Completion standard. Each milestone is complete when every story in it meets its Acceptance Criteria and acceptance has occurred under Clause 6.
+3.2 Completion, demonstration and acceptance. Completion and acceptance are separate events. The following events are distinct:
+(a) technical story readiness: a story is technically ready when all of the story's Acceptance Criteria and all requirements of the Definition of Done in the Blueprint attached as Schedule 6 — Technical Blueprint (identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb) have been met and evidenced;
+(b) milestone completion: a milestone is complete when the Vendor has delivered the required work, including all mandatory milestone deliverables, and all stories in the milestone are technically ready; milestone completion does not require the Customer's product-owner acceptance, Customer acceptance or any payment decision;
+(c) demonstration: after milestone completion the Vendor issues the Milestone Completion Notice and demonstrates the completed milestone under Clause 6.1; the demonstration does not itself establish milestone business acceptance or payment entitlement;
+(d) milestone business acceptance: the Customer's milestone acceptance decision, or the outcome of the applicable deemed acceptance procedure under Clause 6, is the separate business acceptance event. The product-owner's acceptance of the stories demonstrated is part of that milestone business acceptance and is not a condition of technical story readiness or milestone completion; and
+(e) entitlement to payment: acceptance of the milestone under Clause 6, whether actual or deemed, entitles the Vendor to the corresponding milestone payment. Technical completion, demonstration or use alone does not entitle the Vendor to payment. M5 additionally requires the agreed Go-Live condition.
 
 3.3 Excluded measurements. No delivery milestone and no payment within the 12-week delivery window is conditional on any of the following:
 (a) achieving the 40% monthly close reduction;
 (b) achieving adoption by 150 of 200 staff; or
 (c) any availability figure measured after the Go-Live Date.
 
-For M3 and M5, the Acceptance Criteria require only the following capabilities, verified on test data:
+Only achievement of the targets and results in paragraphs (a) to (c) is excluded; they are not M1–M5 Acceptance Criteria and must not be used as a condition of Completion or Acceptance. The 99.5% monthly availability target is a mandatory service level for this synthetic demonstration; the post-launch actual availability result is not an M5 acceptance condition and is measured separately for service credits under Clause 18. All other Acceptance Criteria of the M3 and M5 stories and the Definition of Done remain fully applicable, including the following capabilities, verified on test data:
 (i) the platform records close_started_at and close_completed_at (story MET-3); and
 (ii) the platform generates the aggregate adoption report (story REL-4).
 
 3.4 Schedule relief. If a Customer dependency in Clause 5 is late, every subsequent milestone date moves by the number of Business Days of the delay. The Vendor shall give written notice of each such delay within 2 Business Days of the missed dependency date.
+
+3.5 Calendar dates and changes. Any calendar date shown for a milestone in Workspace or an export is derived from the Effective Date and is not part of the approved schedule unless expressly stated. A change to the Effective Date or to a displayed calendar date does not silently alter the approved milestone schedule: it requires a new revision and any applicable Change Order.
```

### Clause 4

```diff
--- Revision 1 clause 4
+++ Revision 7 clause 4
@@ -2,19 +2,23 @@
 
 4.2 Measurement Month. The Measurement Month is the first full calendar month that starts after the Go-Live Date.
 
-4.3 Report content and due date. The Vendor shall deliver a Success Measurement Report within 5 Business Days after close_completed_at is recorded on the platform for the Measurement Month. The report shall state:
+4.3 Report content and due date. Where close_completed_at is recorded on the platform for the Measurement Month, the Vendor shall deliver the Success Measurement Report within 5 Business Days after that record, including where one or more adoption metrics remain unavailable. The report shall state:
 (a) the percentage reduction in close duration against the Customer-signed baseline, compared with the 40% target, calculated from close_started_at and close_completed_at; and
 (b) the count of distinct active users (at least 1 login in the Measurement Month), per site and in total, compared with the target of 150 of 200. This count is reported in aggregate only, with small-cell suppression under Clause 13.
 
 4.4 Customer dependencies. The report depends on the Customer doing all of the following:
 (a) signing off the baseline close duration, in working days, by the end of Week 10;
 (b) running the Measurement Month close on the platform;
-(c) providing the works council evidence or recorded decision under Clause 13.5 before usage analytics are enabled; and
+(c) providing the applicable Works Council agreement, conciliation-committee decision, or documented and legally reviewed non-applicability justification under Clause 13.5 before usage analytics are enabled; and
 (d) provisioning users in its identity provider.
 
-4.5 Long-stop date. If close_completed_at for the Measurement Month has not been recorded by the 20th Business Day after the Measurement Month ends, the following applies:
-(a) the Vendor shall deliver the report within 5 Business Days after that 20th Business Day, using the data then available;
-(b) the report shall mark each unmeasurable metric as 'not measurable: Customer dependency outstanding'; and
-(c) delivery of that report releases the related payment.
+4.5 Long-stop and unavailable metrics. The long-stop is the 20th Business Day following the end of the Measurement Month. If close_completed_at has not been recorded by that date, the Vendor shall submit the Success Measurement Report within the following 5 Business Days using all available reliable data. Whether the report is delivered under Clause 4.3 or Clause 4.5, for each unavailable or unmeasurable metric, including adoption, the report shall identify the actual documented cause, supporting evidence, responsible party, remediation action and expected resolution date. Causes shall be classified as Customer dependency, Vendor failure, shared responsibility, external dependency or unresolved cause. Missing information shall never automatically be attributed to the Customer.
 
-4.6 Payment basis. The related payment is released on delivery of the report. It does not depend on whether either target is met.
+4.6 Payment basis.
+(a) Where the report is delivered under Clause 4.3 or Clause 4.5, the related payment is released on delivery of a compliant report, subject to paragraphs (b) to (f). Missing adoption data does not automatically extend the reporting deadline, establish Customer responsibility or release payment where Vendor failure prevented measurement.
+(b) Where measurement is prevented solely by a documented Customer dependency and the Vendor has fulfilled its obligations, delivery of a compliant report releases the EUR 6,000 report payment.
+(c) Where Vendor failure prevents measurement, the affected payment remains pending until the Vendor remedies the failure and submits a compliant report, at no additional cost to the Customer.
+(d) Shared, external or disputed causes. The undisputed part of the affected payment remains payable under the agreed payment terms and shall be paid on time; a dispute about the remainder does not suspend it. Either party may escalate the disputed part in writing to the Steering Committee. The Steering Committee shall review the disputed part within 5 Business Days of the written escalation. If the Steering Committee does not reach agreement within 10 Business Days after the written escalation (or such longer period as the parties agree in writing), either party may refer the disputed part to an independent expert. If the parties do not agree on the expert within 5 Business Days after the referral notice, the expert is appointed on the written request of either party by the President of the Chamber of Commerce and Industry for Berlin (Industrie- und Handelskammer zu Berlin); if that appointment is unavailable, the appointment is made under the appointment procedure of the German Arbitration Institute (Deutsche Institution für Schiedsgerichtsbarkeit, DIS) for a sole expert. The expert shall be independent of both parties, shall determine the disputed part within 10 Business Days after appointment, and shall allocate it on the basis of the documented performance, the documented causes of data unavailability and the responsibility of each party. The expert's determination is final and binding except for manifest error. Each party bears its own costs and the expert's costs are shared equally unless the expert determines otherwise. Pending determination, the disputed part remains withheld without prejudice, and no payment of the disputed part, and in particular no payment of 100% of it, occurs automatically merely because no decision is reached. The allocated amount is payable within 5 Business Days after the determination. This paragraph does not alter paragraphs (b) and (c).
+(e) Payment shall not depend on achieving the 40% monthly-close improvement or adoption by 150 of 200 staff. These remain business success targets.
+
+(f) No double payment. The Success Measurement Report payment under this Clause is the same EUR 6,000 report payment as the amount addressed in Clause 23.3(c). Payment under either provision discharges the other to the extent of the amount paid. No amount is payable for a Vendor obligation that was not performed, and the total payable for the Success Measurement Report shall never exceed EUR 6,000. Where a partial report is delivered, Clause 23.3(c) applies.
```

### Clause 5

```diff
--- Revision 1 clause 5
+++ Revision 7 clause 5
@@ -20,11 +20,10 @@
 
 (g) By end of Week 10, all of the following:
 (i) the signed baseline close duration;
-(ii) written confirmation of the availability target. If no confirmation is received, 99.5% applies;
-(iii) the Customer DPO's approval decision on the records of processing register; and
-(iv) the Customer Compliance Lead's sign-off decision on the AI Act assessment.
+(ii) the Customer DPO's approval decision on the records of processing register; and
+(iii) the Customer Compliance Lead's sign-off decision on the AI Act assessment.
 
-(h) By end of Week 11: works council evidence or a recorded decision under Clause 13.5.
+(h) By end of Week 11: the applicable Works Council agreement, an applicable conciliation-committee decision, or a documented and legally reviewed justification that co-determination law does not apply under Clause 13.5. Until that confirmation is provided, usage analytics remain disabled in production.
 
 (i) During Weeks 11 and 12:
 (i) UAT participants at all six distribution centres; and
@@ -33,3 +32,5 @@
 (j) Throughout the engagement: production Salesforce and SAP access, which the Customer provides under the scope.
 
 Clause 3.4 applies to any late dependency.
+
+The Customer approvals in paragraph (g) are real Customer decisions. No synthetic record, milestone acceptance or deemed acceptance simulates them. The 99.5% monthly availability target in Clause 18.2 and the service-credit terms in Clause 18.8 are confirmed for this synthetic demonstration and require no separate or renewed Customer confirmation.
```

### Clause 6

```diff
--- Revision 1 clause 6
+++ Revision 7 clause 6
@@ -1,28 +1,34 @@
-6.1 Completion notice. On completing a milestone, the Vendor Delivery Lead shall issue a written Milestone Completion Notice to the Customer Project Sponsor. The notice shall attach:
+6.1 Completion notice. On completing a milestone, the Vendor Delivery Lead shall issue a written Milestone Completion Notice to the Customer Project Sponsor against the Acceptance Criteria and Definition of Done in Schedule 6 — Technical Blueprint (identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb). The notice shall attach:
 (a) CI test results;
-(b) the evidence required by the Definition of Done; and
-(c) a map of each Acceptance Criterion to its evidence.
+(b) the evidence required by all applicable Definition of Done requirements; and
+(c) a map of each Acceptance Criterion and each applicable Definition of Done requirement to its evidence.
 
-The milestone demo shall be held within 3 Business Days of the notice.
+The milestone demo shall be held within 3 Business Days of the notice. The demo is a separate event and does not by itself establish milestone business acceptance or payment entitlement.
 
-6.2 Customer decision. Within 10 Business Days of the notice, the Customer Project Sponsor shall issue either:
+6.2 Customer decision. Acceptance shall be assessed separately for each milestone against its agreed acceptance criteria and required deliverables. All mandatory milestone deliverables must have been supplied, all Acceptance Criteria of the relevant stories must have been met, and all applicable Definition of Done requirements must have been met before the milestone can be accepted. The 10-Business-Day review period commences only after a valid Milestone Completion Notice, delivery of the required evidence, the milestone demonstration and a reasonable opportunity to inspect the completed work. The product-owner's acceptance of the stories is exercised as part of the Customer's milestone business acceptance decision under this Clause 6; it is not a condition of technical story readiness or milestone completion. Within that review period, the Customer Project Sponsor or another authorised Customer representative shall issue either:
 (a) a written acceptance; or
 (b) a written rejection that lists each failed Acceptance Criterion by story key, with reproducible evidence.
 
-The Customer may reject only for non-conformity with the Acceptance Criteria.
+The Customer may reject for non-conformity with any Acceptance Criterion or any applicable Definition of Done requirement. Minor observations that are not non-conformities with a mandatory Acceptance Criterion or an applicable Definition of Done requirement may be recorded for later correction only when all mandatory deliverables, all mandatory Acceptance Criteria and all applicable Definition of Done requirements have been met; they do not prevent acceptance. Any exception to an agreed Acceptance Criterion requires a prior written change of that requirement by authorised representatives of both parties under Clause 8. An exception cannot override a mandatory legal or regulatory requirement.
 
 6.3 Remediation. After a rejection, the Vendor shall remedy the listed failures and resubmit within 10 Business Days. Re-testing is limited to the listed criteria and the automated regression suite.
 
-6.4 Non-response and deemed acceptance. If the Customer issues neither an acceptance nor a rejection within the 10 Business Days, the following steps apply:
+6.4 Non-response and deemed acceptance. If the milestone is complete under Clause 3.2, all mandatory deliverables have been supplied, all Acceptance Criteria of the relevant stories and all applicable Definition of Done requirements have been met, and the Customer issues neither an acceptance nor a rejection within the 10-Business-Day review period, the following steps apply:
 (a) the Vendor shall issue a written Reminder Notice;
 (b) the Customer then has a cure period of 5 Business Days to accept or reject; and
 (c) if the Customer does not respond within that cure period, the milestone is deemed accepted on the next Business Day.
 
-6.5 Acceptance by use. Use of any milestone deliverable in production for business purposes other than UAT also constitutes acceptance of that milestone.
+Satisfaction of all Acceptance Criteria of the relevant stories, all applicable Definition of Done requirements and delivery of all mandatory milestone deliverables are prerequisites for both explicit and deemed acceptance of each milestone. Silence, an offered demonstration, partial delivery or operational use alone shall not establish deemed acceptance where any mandatory criterion remains unsatisfied. Silence cannot cure an unmet Acceptance Criterion, an unmet Definition of Done requirement or a missing mandatory legal or regulatory approval. All applicable mandatory statutory provisions remain unaffected. Deemed acceptance does not replace any mandatory regulatory, data-protection or other approval required by law.
 
-6.6 Limits of deemed acceptance. Deemed acceptance releases payment only. It does not constitute any of the following regulatory approvals:
+6.5 No acceptance by use. Testing, pilot deployment, partial operational use or business use of an individual deliverable shall not, by itself, constitute acceptance of the entire milestone or trigger the corresponding milestone payment. Acceptance does not affect the Customer's remedies for defects not disclosed at the time of acceptance.
+
+6.6 Limits of deemed acceptance. Deemed acceptance releases payment only and does not replace any mandatory regulatory approval. It does not constitute any of the following regulatory approvals:
 (a) approval of the records of processing register by the Customer DPO;
 (b) sign-off of the AI Act assessment by the Customer Compliance Lead; or
 (c) signature of the DPA.
 
 6.7 Escalation. If a milestone is rejected a third time, it is escalated to the Steering Committee. The Steering Committee shall meet within 3 Business Days of the escalation. Clause 23 applies thereafter.
+
+6.8 Exceptions. Any exception to an agreed Acceptance Criterion or applicable Definition of Done requirement requires a prior written change of the requirement by authorised representatives of both parties under Clause 8. It cannot override a mandatory legal or regulatory requirement. A minor observation recorded under Clause 6.2 is not an exception to a mandatory criterion.
+
+6.9 Product-owner acceptance as business acceptance. The product-owner's acceptance decision on the stories in a milestone is part of the Customer's milestone business acceptance under this Clause 6. It is not a condition of technical story readiness or milestone completion under Clause 3.2 and is not a separate payment trigger. If the product owner records neither acceptance nor rejection of the stories within the Clause 6.2 review period, the Reminder Notice, 5-Business-Day cure period and deemed acceptance rule in Clause 6.4 apply to the milestone as a whole, but only if all mandatory deliverables, all Acceptance Criteria and all objective technical Definition of Done requirements have been met. Silence cannot cure an unmet Acceptance Criterion, an unmet Definition of Done requirement or a missing mandatory legal or regulatory approval. A story-level acceptance or rejection is not a separate milestone acceptance; milestone business acceptance remains a single milestone-level decision under this Clause 6.
```

### Clause 8

```diff
--- Revision 1 clause 8
+++ Revision 7 clause 8
@@ -1,5 +1,5 @@
 8.1 Change Requests. Either party may submit a written Change Request. A Change Request is required for any change to the following:
-(a) scope, milestones, Acceptance Criteria or fees;
+(a) scope, milestones, Acceptance Criteria, Definition of Done, the Blueprint (including Schedule 6) or fees;
 (b) the role and access matrix;
 (c) the processing purposes or the categories of data; and
 (d) the planning model or its use.
@@ -9,8 +9,9 @@
 (b) schedule impact in Business Days;
 (c) the fee impact in EUR;
 (d) the impact on the Acceptance Criteria; and
-(e) the compliance impact, including whether the controller and processor allocation in Clause 10 and the AI Act classification in Clause 15 must be reassessed.
+(e) the compliance impact, including whether the controller and processor allocation in Clause 10 and the AI Act classification in Clause 15 must be reassessed; and
+(f) the impact on the Blueprint version and SHA-256 recorded in Schedule 6.
 
 8.3 Reassessment triggers. Any change that introduces analytics, benchmarking or model-training features reusing Customer Data requires a written reassessment of the controller and processor allocation before the change is implemented.
 
-8.4 Change Orders. A change becomes binding only when the Customer Project Sponsor and the Vendor Delivery Lead have both signed a Change Order. No work on a change starts before signature.
+8.4 Change Orders. A change becomes binding only when the Customer Project Sponsor and the Vendor Delivery Lead have both signed a Change Order. No work on a change starts before signature. Any change to Schedule 6 — Technical Blueprint requires a new revision of this SOW. A changed Blueprint creates a new Blueprint version and invalidates any prior approval or audit of the changed Blueprint version; it takes effect only through that new revision and any required Change Order. No Blueprint change is applied silently.
```

### Clause 10

```diff
--- Revision 1 clause 10
+++ Revision 7 clause 10
@@ -4,7 +4,7 @@
 
 (a) process Personal Data only on the Customer's documented instructions, including instructions about transfers;
 
-(b) inform the Customer DPO within 24 hours if, in its opinion, an instruction infringes the GDPR or other Union or Member State data protection law. The Vendor shall not execute that instruction until the Customer confirms or amends it in writing;
+(b) inform the Customer DPO immediately, and in any event within 24 hours as a maximum, if, in its opinion, an instruction infringes the GDPR or other Union or Member State data protection law. The 24-hour maximum is not permission to delay and does not make a delayed notification compliant. The Vendor shall not execute that instruction. Customer confirmation of an instruction is not permission for unlawful processing. The Vendor shall resume the affected processing only after the unlawfulness has been removed and an applicable documented instruction has been received;
 
 (c) ensure that every person who processes Personal Data is bound by a written confidentiality obligation;
 
@@ -14,19 +14,24 @@
 (iii) pseudonymised user identifiers; and
 (iv) role-based access control;
 
-(e) assist the Customer with data subject requests by providing the export and erasure tooling under story GDPR-2, and respond to each assistance request within 3 Business Days;
+(e) assist the Customer with data subject requests by providing the export and erasure tooling under story GDPR-2, and respond to each assistance request within 3 Business Days. If the Vendor receives a data subject request directly, it shall forward that request to the Customer without undue delay and shall not respond independently except on the Customer's documented instructions or where required by law;
 
 (f) assist the Customer with Articles 32 to 36 GDPR;
 
-(g) at the end of the services, at the Customer's choice, return or delete all Personal Data within 30 days and certify the deletion in writing, unless Union or Member State law requires storage; and
+(g) at the end of the services, at the Customer's choice, return or delete all Personal Data within 30 days. Where the Customer chooses return, the Vendor shall delete any existing copies after return; where the Customer chooses deletion, the Vendor shall delete all copies. In both cases deletion is subject only to retention required by Union or Member State law, and the Vendor shall certify the deletion in writing; and
 
-(h) make available all information necessary to demonstrate compliance with Article 28. The Vendor shall also allow audits by the Customer or its mandated auditor on 10 Business Days' notice, once per year and additionally after any personal data breach.
+(h) make available all information necessary to demonstrate compliance with Article 28. The Vendor shall allow audits by the Customer or its mandated auditor:
+(i) once per calendar year on at least 10 Business Days' written notice;
+(ii) additionally, where reasonably necessary, where there are indications of non-compliance with this SOW or Article 28 GDPR, after any personal-data incident or personal data breach, or to verify the Vendor's Article 28 GDPR obligations;
+(iii) at the request of a competent supervisory authority; and
+(iv) the 10-Business-Day notice period does not prevent or delay an urgent audit required by a competent supervisory authority, by mandatory law, or to contain or investigate a personal-data incident; in such a case notice shall be given as soon as practicable and may be shortened or dispensed with to the extent required.
+Audits shall be conducted during Business Days with reasonable notice, shall not unreasonably interfere with the services, and the Vendor shall cooperate and provide the requested information and access. This paragraph does not limit any audit or information right required by law.
 
-10.3 Sub-processors. The Vendor shall engage only the sub-processors listed in the DPA, with the Customer's prior written authorisation. It shall give 30 days' written notice of any intended change, during which the Customer may object.
+10.3 Sub-processors. No sub-processor is authorised for the processing of Customer Personal Data at the project start. Until the Customer gives prior written permission for a named sub-processor, all sandbox processing shall use synthetic data only and no Customer Personal Data shall be disclosed to any sub-processor. Any sub-processor that will process Customer Personal Data requires the Customer's prior written approval. Before approval, the Vendor shall provide the sub-processor's legal name, location, processing purposes, data categories and authority. The Vendor shall impose on each sub-processor obligations equivalent to those in this Clause and Article 28 GDPR, including confidentiality, security, assistance, deletion and audit obligations. The Vendor shall give 30 days' written notice of any intended change to an approved sub-processor, during which the Customer may object. The Vendor remains liable for its sub-processors' acts and omissions.
 
 10.4 No processing for the Vendor's own purposes. The Vendor shall not process Customer Data for its own purposes, including marketing, benchmarking or training of any model. Processing beyond the Customer's instructions would make the Vendor a controller under Article 28(10) GDPR. Such processing is a material breach that is not capable of cure.
 
 10.5 Inability to comply. If the Vendor cannot comply with this Clause, or if any processing would be unlawful, the Vendor shall:
 (a) stop the affected processing immediately, with no grace period;
-(b) notify the Customer DPO within 24 hours; and
-(c) resume the affected processing only on the Customer's written instruction.
+(b) notify the Customer DPO immediately and in any event within 24 hours as a maximum; and
+(c) resume the affected processing only after the unlawfulness has been removed and an applicable documented instruction has been received.
```

### Clause 13

```diff
--- Revision 1 clause 13
+++ Revision 7 clause 13
@@ -1,4 +1,4 @@
-13.1 No identification of individuals. No report, API response, export, prediction or adoption measure shall identify an individual employee.
+13.1 No identification of individuals. Standard analytics dashboards, operational reports, business-facing API responses, ordinary exports, predictions and adoption measures must contain aggregate information only. They shall not identify an individual employee and must prevent reasonable re-identification of individual employees.
 
 13.2 Schema controls. The reporting schema and the predictions table shall contain no employee identifiers. This is enforced by the CI deny-list scan under stories PLAT-3, MET-2 and AI-3, which must return 0 matches.
 
@@ -6,15 +6,13 @@
 
 13.4 Usage data. Usage events use pseudonymous identifiers. Adoption is reported only as distinct-active-user counts per site and in total, with no user-level rows.
 
-13.5 Works council gate. The Vendor shall not enable the collection of usage analytics in production until the Customer provides either:
-(a) documented evidence of consultation with the Works Council (Betriebsrat); or
-(b) a recorded decision that such consultation is not required.
-
-If this evidence or decision is not provided by the go-live checklist, the platform goes live with usage analytics disabled, and the REL-4 go-live checklist item is recorded as open against the Customer.
+13.5 Works council gate. Section 87(1) No. 6 of the German Works Constitution Act (BetrVG) provides for works-council co-determination in the introduction and use of technical devices intended to monitor employee behaviour or performance. Where co-determination law applies, the Vendor shall not enable the collection of usage analytics in production until the Customer provides a documented Works Council agreement (Betriebsratsvereinbarung) or an applicable conciliation-committee decision (Einigungsstelle) covering that introduction and use. Where co-determination law does not apply, a documented and legally reviewed justification that it does not apply is required. Until the applicable agreement, decision or justification is provided and recorded in the go-live checklist, usage analytics remain disabled in production. This clause does not determine whether the Customer has a works council or whether co-determination applies; that determination requires the Customer's documented legal review. No agreement, decision or justification is invented or simulated. If the required confirmation is not provided by the go-live checklist, the platform goes live with usage analytics disabled, and the REL-4 go-live checklist item is recorded as open against the Customer.
 
 13.6 Withdrawal of authorisation. If the Customer notifies the Vendor that usage analytics are not permitted, the Vendor shall:
 (a) disable usage analytics immediately;
 (b) confirm in writing within 4 hours that they are disabled; and
 (c) handle the usage events already collected in accordance with the Customer's written instruction.
 
-13.7 Identifying output detected. Any detected output that identifies an individual is a Severity 1 incident. The affected endpoint or export shall be disabled immediately until it is fixed.
+13.7 Identifying output detected. Any detected output that identifies an individual, other than output of the GDPR compliance workflow under Clause 13.8 delivered to the verified requesting individual, is a Severity 1 incident. The affected endpoint or export shall be disabled immediately until it is fixed.
+
+13.8 GDPR compliance workflow. The aggregate-only reporting requirement and the data subject rights requirement are both retained, with clearly separated processing purposes and access controls. Data subject access requests shall be handled through a separate, restricted GDPR compliance workflow under the Customer's documented instructions. This workflow may provide the requesting individual with their own personal data actually processed by the system. It is subject to appropriate identity verification, role-based access control, secure delivery, audit logging and protection of third-party rights. The system shall not collect additional employee identifiers solely to enable re-identification of anonymous analytics data. The GDPR compliance workflow must not create an employee monitoring or individual performance reporting capability.
```

### Clause 14

```diff
--- Revision 1 clause 14
+++ Revision 7 clause 14
@@ -1,19 +1,19 @@
-14.1 Records of processing register (story GDPR-1). The Vendor shall deliver the register. It shall cover each of the following processing activities:
+14.1 Records of processing register (story GDPR-1). The Vendor shall deliver the register. The register shall contain the information required by Article 30 GDPR for a record of processing activities, including, where applicable, the processor's record under Article 30(2). It shall cover each of the following processing activities:
 (a) the Salesforce sync;
 (b) SAP ingestion;
 (c) audit logging;
 (d) usage and adoption analytics; and
 (e) planning predictions.
 
-For each activity, the register shall state the purpose, data categories, data subject categories, recipients, third-country transfers (or 'none'), retention period and security measures. The register shall be versioned in the repository, with the Customer DPO's approval decision recorded.
+For each activity, the register shall state the purpose, data categories, data subject categories, recipients, third-country transfers (or 'none'), retention period and security measures. The register shall be versioned in the repository. Acceptance of the register requires the Customer DPO's written approval, which shall be recorded in the repository. The Customer DPO's approval is a real Customer decision and is not simulated by any synthetic record, milestone acceptance or deemed acceptance. If that approval cannot be obtained, the matter shall be handled through the documented change process in Clause 8.
 
 14.2 Access and erasure procedures (story GDPR-2). The Vendor shall deliver the procedures and tooling, which shall meet the following requirements:
-(a) a verified access request produces a machine-readable JSON or CSV bundle within 5 minutes;
-(b) a verified erasure request leaves 0 identifying rows across all schemas, and audit_log retains only a pseudonymous reference;
+(a) a verified access request, handled through the restricted GDPR compliance workflow in Clause 13.8, produces within 5 minutes a machine-readable JSON or CSV bundle of the requesting individual's own personal data actually processed by the system. The bundle is delivered securely, the request is audit-logged and third-party rights are protected;
+(b) where no legal retention obligation applies, a verified erasure request leaves 0 identifying rows across all schemas, and audit_log retains only a pseudonymous reference. Where Union or Member State law requires the Vendor to retain records, the retained records shall be limited to the data, purpose and period required by that law, documented as a legal-retention exception, isolated from operational use and deleted when the obligation ends; an erasure request shall not require deletion that would breach that law;
 (c) backups expire within a maximum of 35 days; and
-(d) the procedure document defines the one-month response deadline, the identity verification steps, the owner (the Customer DPO, with execution by a user holding the admin role) and the escalation path to the Steering Committee.
+(d) the procedure document defines the one-month response deadline, the conditions for extending it by two further months for complex requests with notice to the data subject, the identity verification steps, the owner (the Customer DPO, with execution by a user holding the admin role) and the escalation path to the Steering Committee. The procedure document shall also require the Vendor to forward any data subject request received directly by the Vendor to the Customer without undue delay and not to respond independently except on the Customer's documented instructions or where required by law.
 
-14.3 Retention (story GDPR-3). The Vendor shall deliver a retention schedule. It shall state a retention period, rationale and deletion method for each of the following data categories:
+14.3 Retention (story GDPR-3). The Vendor shall deliver a retention schedule. The schedule shall implement the storage-limitation principle in Article 5(1)(e) GDPR, and the Vendor shall be able to demonstrate compliance as required by Article 5(2). It shall state a retention period, rationale and deletion method for each of the following data categories:
 (a) accounts;
 (b) shipment events;
 (c) metrics;
@@ -21,7 +21,7 @@
 (e) audit logs; and
 (f) usage events.
 
-The schedule shall be enforced by a daily purge job that logs the number of deleted rows per table. The retention periods take effect once the Customer DPO approves them.
+The schedule shall be enforced by a daily purge job that logs the number of deleted rows per table. The retention schedule shall be submitted for Customer DPO review and approval using the documented review and approval procedure for the processing register. The retention periods take effect only on that approval. The approval is a real Customer decision and is not simulated by any synthetic record, milestone acceptance or deemed acceptance.
 
 14.4 Article 28 DPA (story GDPR-4). The Vendor shall deliver the DPA. The DPA shall:
 (a) map all 8 elements of Article 28(3)(a) to (h) to clause numbers;
```

### Clause 15

```diff
--- Revision 1 clause 15
+++ Revision 7 clause 15
@@ -25,6 +25,6 @@
 
 15.5 Prohibited classification. If the classification is prohibited, the prediction feature shall be disabled immediately and shall not be enabled in production.
 
-15.6 High-risk classification. If the classification is high-risk, the prediction feature shall remain disabled in production until the Customer Compliance Lead confirms in writing that all gaps assigned to the Customer are closed. Remediation of gaps assigned to the Vendor beyond the controls in AI-2 and AI-3 is subject to Clause 8.
+15.6 High-risk classification and production gate. The prediction feature shall not be enabled in production until all applicable mandatory conditions are met and all of the following are documented: (a) the applicable risk classification has been determined with written reasoning; (b) responsibility for each mandatory requirement and pre-deployment blocker has been allocated between the Customer and the Vendor; (c) all mandatory requirements and blockers to production deployment have been resolved, regardless of whether they are assigned to the Customer or the Vendor; and (d) the Customer Compliance Lead has confirmed in writing, with the involvement of a qualified legal specialist (qualified legal counsel), that all applicable mandatory conditions have been met and all legally required pre-deployment gaps are closed. An undetermined risk classification or any unresolved mandatory requirement or blocker keeps production deployment blocked. Synthetic demonstration of the prediction functionality is permitted without simulating or representing real production approval. No synthetic demonstration, test record or milestone acceptance simulates the Customer Compliance Lead's confirmation. Remediation of gaps assigned to the Vendor beyond the controls in AI-2 and AI-3 remains subject to Clause 8.
 
 15.7 Reassessment. Any change to the model or its use triggers a written reassessment under Clause 8 before the change is deployed.
```

### Clause 16

```diff
--- Revision 1 clause 16
+++ Revision 7 clause 16
@@ -7,3 +7,5 @@
 16.4 Exports (stories DASH-3 and SEC-2). CSV and XLSX exports shall total identically to the on-screen figures. Every export shall be audit-logged with the actor, report ID, format and timestamp, and shall be reproducible for its period.
 
 16.5 Customer responsibility. The Customer remains responsible for its accounting judgements and its financial statements.
+
+16.6 Origin and responsibility. The controls in this Clause are confirmed for this synthetic demonstration as Customer/Blueprint requirements linked to stories INT-3, MET-3, DASH-3 and SEC-2 and the financial-reporting non-functional requirement in Schedule 6 — Technical Blueprint. They cover SAP reconciliation, unreconciled-period flags, variance reporting, export reproducibility, screen-versus-export parity and the audit trail. No normative origin (including HGB §§ 238 or 257) is attributed because no supporting passage was retrieved. The Customer remains responsible for its accounting decisions and its financial statements; the Vendor provides the technical controls only.
```

### Clause 18

```diff
--- Revision 1 clause 18
+++ Revision 7 clause 18
@@ -1,6 +1,6 @@
 18.1 Period of application. This Clause applies from the Go-Live Date until the end of the Warranty Period in Clause 21.
 
-18.2 Availability target. The monthly availability target is 99.5%, or the figure the Customer confirms under Clause 5(g).
+18.2 Availability target. The agreed SLA is a 99.5% monthly availability target. It is mandatory for this synthetic demonstration, is confirmed, is not preliminary and requires no separate or renewed Customer confirmation.
 
 18.3 Measurement.
 (a) Availability is measured by synthetic probes every 60 seconds.
@@ -22,4 +22,4 @@
 
 18.7 Recovery objectives. The recovery point objective is 15 minutes or less. The recovery time objective is 4 hours or less.
 
-18.8 Service credits. For each full 0.1 percentage point by which availability falls below the target, the Vendor shall credit EUR 500, up to a maximum of EUR 3,000 per month. Service credits are the sole financial remedy for an availability shortfall. They do not affect Clause 23.
+18.8 Service credits. For each full 0.1 percentage point by which the measured monthly availability falls below the agreed 99.5% target, the Vendor shall credit EUR 500, up to a maximum of EUR 3,000 per calendar month. Only downtime not excluded under Clause 18.4 counts. Service credits are calculated automatically from the monthly availability figure measured under Clause 18.3; no Customer claim or separate confirmation is required. The number of full 0.1 percentage points is determined from the measured shortfall, disregarding any part below 0.1 percentage point. For a partial calendar month, availability is calculated over the minutes in the applicable part of that month and the same formula and monthly cap apply; no extrapolation to a full month is used. Service credits are the sole financial remedy for an availability shortfall and do not affect the Customer's termination rights under Clause 23 or any other right or remedy for breach.
```

### Clause 19

```diff
--- Revision 1 clause 19
+++ Revision 7 clause 19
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
+19.7 Liability. Liability for breach of this Clause is capped under Clause 22. The caps in Clause 22 and Schedule 5 are commercially confirmed for this synthetic demonstration by the synthetic owner; legal review status is pending and signature eligibility is blocked until mandatory conditions are met. They are not presented as legally approved.
```

### Clause 20

```diff
--- Revision 1 clause 20
+++ Revision 7 clause 20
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
+20.6 Liability. Infringement liability is capped under Clause 22. The caps in Clause 22 and Schedule 5 are commercially confirmed for this synthetic demonstration by the synthetic owner; legal review status is pending and signature eligibility is blocked until mandatory conditions are met. They are not presented as legally approved.
```

### Clause 21

```diff
--- Revision 1 clause 21
+++ Revision 7 clause 21
@@ -11,3 +11,7 @@
 (a) modifications not made by the Vendor;
 (b) the Customer's identity provider, Salesforce, SAP or the planning model; or
 (c) use contrary to the documentation.
+
+21.5 Statutory rights and limitation periods. The 90-day Warranty Period is a contractual period and is not presented as automatically shortening any statutory right or limitation period. Statutory rights and mandatory limitation periods remain unaffected to the extent mandatory law provides. The interaction between this Clause and statutory rights and limitation periods remains subject to qualified legal review; legal review status: pending. This synthetic demonstration is not legal advice.
+
+21.6 Commercial warranty-support terms. The existing severity-based fix times and support hours and response times remain as confirmed commercial terms for this synthetic demonstration. The availability target is 99.5% monthly and the service credits in Clause 18.8 are confirmed for this synthetic demonstration; neither is preliminary and neither requires a separate or renewed Customer confirmation. No legal review is simulated.
```

### Clause 22

```diff
--- Revision 1 clause 22
+++ Revision 7 clause 22
@@ -1,3 +1,5 @@
+COMMERCIAL PARAMETER STATUS — SYNTHETIC DEMONSTRATION ONLY: The caps in this Clause and in Schedule 5 were confirmed as commercial parameters for this synthetic demonstration by the synthetic owner. Commercial confirmation status: confirmed by synthetic owner. Legal review status: pending. Signature eligibility: blocked until mandatory conditions are met. The confirmation does not determine legal applicability, does not replace qualified legal review by qualified legal counsel for the Customer, and is not legal advice. No amount in this Clause or Schedule 5 is presented as legally approved.
+
 22.1 General cap. Subject to Clauses 22.2 to 22.5, each party's total aggregate liability under this SOW, whether in contract, tort, negligence, breach of statutory duty or otherwise, shall not exceed EUR 120,000.
 
 22.2 Data protection cap. Liability for breach of Clauses 10 to 14 (data protection and international transfers) is subject to a separate aggregate cap of EUR 240,000 per party. This liability does not count against the cap in Clause 22.1.
```

### Clause 23

```diff
--- Revision 1 clause 23
+++ Revision 7 clause 23
@@ -9,12 +9,17 @@
 
 23.3 Termination for convenience. The Customer may terminate for convenience on 15 Business Days' written notice. The Customer shall then pay:
 (a) all milestones accepted before termination; and
-(b) for the milestone in progress, a pro-rata amount calculated as story points completed and meeting their Acceptance Criteria, divided by the total story points of that milestone, multiplied by that milestone's fee.
+(b) for the milestone in progress, a pro-rata amount calculated as story points completed and meeting their Acceptance Criteria, divided by the total story points of that milestone, multiplied by that milestone's fee. The story points for that milestone are those recorded in Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb; that version is fixed for this SOW and any Blueprint change requires a new revision under Clause 8.
+
+(c) Where the Customer terminates for convenience under this Clause 23.3 and the termination is not caused by a Vendor breach, and the Success Measurement Report under Clause 4 has been delivered or is in progress, the Customer shall pay for the report work:
+(i) EUR 6,000 for a fully prepared, delivered and compliant Success Measurement Report, subject to Clause 4.6; or
+(ii) where the report is partially completed, the sum of the objectively completed and delivered components, each valued at EUR 1,500: data preparation and validation (25%); monthly-close performance analysis (25%); adoption metrics analysis (25%); and final report preparation and delivery (25%).
+A component is payable only if it was objectively completed and delivered. Unavailable metrics follow the documentation and allocation rules in Clauses 4.5 and 4.6. No double payment applies: amounts paid for the same report under Clause 4 or any other provision reduce the amount payable under this paragraph (c), the total payable for the Success Measurement Report shall never exceed EUR 6,000, and nothing is payable for Vendor obligations not performed. Payment under this paragraph (c) does not limit any other payment due under paragraphs (a) and (b) for other work.
 
 23.4 Unlawful processing. Where processing becomes unlawful, Clauses 10.5, 11.5, 13.6 and 15.5 apply immediately. If the affected processing cannot lawfully resume within 30 days, either party may terminate the affected part of the services by written notice.
 
 23.5 Consequences of termination. On termination:
-(a) the Vendor shall return or delete Customer Data under Clause 10.2(g) within 30 days and certify the deletion in writing; and
-(b) rights in paid deliverables vest under Clause 20.
+(a) the Vendor shall return or delete Customer Data under Clause 10.2(g) within 30 days, delete any existing copies after return or deletion (subject only to retention required by Union or Member State law), and certify the deletion in writing; and
+(b) rights in paid-for deliverables, including completed stories paid for under Clause 23.3(b), are granted under Clause 20.2, and the Vendor shall provide the materials described there. Rights already granted in paid-for deliverables survive termination.
 
 Clauses 19, 20, 22 and 24 survive termination.
```

### Clause 24

```diff
--- Revision 1 clause 24
+++ Revision 7 clause 24
@@ -1,7 +1,7 @@
-24.1 Governing law. This SOW and any non-contractual obligations arising from it are governed by the laws of the Federal Republic of Germany. The UN Convention on Contracts for the International Sale of Goods (CISG) is excluded.
+24.1 Governing law. This SOW and any non-contractual obligations arising from it are governed by the laws of the Federal Republic of Germany. The choice is made under Article 3 of Regulation (EC) No 593/2008 (Rome I), subject to its mandatory-law provisions. The UN Convention on Contracts for the International Sale of Goods (CISG) is excluded.
 
-24.2 Jurisdiction. The courts of Berlin, Germany have exclusive jurisdiction over any dispute arising from this SOW.
+24.2 Jurisdiction. The courts of Berlin, Germany have exclusive jurisdiction over any dispute arising from this SOW, subject to mandatory law.
 
 24.3 Mandatory EU law. Regulation (EU) 2016/679 and the EU AI Act apply as mandatory law irrespective of this choice of law.
 
-24.4 Confirmation. German law is assumed in the scope. The Customer shall confirm the choice of law in writing before signature.
+24.4 Confirmation and legal review. For this synthetic demonstration, German law and the courts of Berlin are confirmed as demo parameters by the synthetic owner, subject to mandatory law. Legal review of applicability remains pending and is a mandatory status before signature. This confirmation does not replace qualified legal advice or waive mandatory-law protections.
```

### Structured fields and metadata

| Field | Change |
|---|---|
| acceptance_process | changed |
| assumptions_and_dependencies | changed |
| blueprint_id | changed |
| blueprint_sha256 | changed |
| blueprint_version | changed |
| change_control | changed |
| client_name | unchanged |
| compliance_notes | changed |
| data_protection | changed |
| effective_date | changed |
| effective_date_basis | changed |
| executive_summary | changed |
| generated_at | changed |
| governing_law | changed |
| intellectual_property | changed |
| jurisdiction | unchanged |
| payment_schedule | changed |
| planned_project_start_date | unchanged |
| retrieved_evidence_ids | changed |
| revision | changed |
| schedule_basis | changed |
| termination | changed |
| title | unchanged |
| total_value_usd | unchanged |
| vendor_name | unchanged |

### Field `acceptance_process`

```diff
--- Revision 1 acceptance_process
+++ Revision 7 acceptance_process
@@ -1,17 +1,17 @@
-1. Notice. The Vendor Delivery Lead issues a Milestone Completion Notice with evidence mapped to each Acceptance Criterion.
+1. Notice. The Vendor Delivery Lead issues a Milestone Completion Notice with evidence mapped to each Acceptance Criterion and each applicable Definition of Done requirement in Schedule 6 — Technical Blueprint (identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb). The notice confirms milestone completion; it is not a Customer acceptance decision.
 
-2. Demo. The milestone demo is held within 3 Business Days of the notice.
+2. Demo. The milestone demo is held within 3 Business Days of the notice. The demo is a separate event and does not itself establish milestone business acceptance or payment entitlement.
 
-3. Decision. Within 10 Business Days of the notice, the Customer Project Sponsor either accepts in writing, or rejects in writing listing each failed criterion by story key.
+3. Decision. Acceptance is assessed separately for each milestone. All mandatory milestone deliverables must be supplied, all Acceptance Criteria of the relevant stories met, and all applicable Definition of Done requirements met before acceptance. Within 10 Business Days, starting only after a valid notice, delivery of the required evidence, the milestone demonstration and a reasonable opportunity to inspect, the Customer Project Sponsor either accepts in writing, or rejects in writing listing each failed Acceptance Criterion or Definition of Done requirement by story key. The product-owner's acceptance of the stories is part of this milestone business acceptance decision, not a technical story-readiness or completion criterion. Minor observations that are not non-conformities with a mandatory criterion may be recorded for later correction only when all mandatory criteria are met; they do not prevent acceptance. Any exception to an agreed Acceptance Criterion requires a prior written change of the requirement by authorised representatives under Clause 8 and cannot override a mandatory legal or regulatory requirement.
 
 4. Remediation. The Vendor fixes rejected items and resubmits within 10 Business Days.
 
-5. Non-response. If the Customer gives no decision within 10 Business Days, the Vendor issues a written Reminder Notice. The Customer then has a 5 Business Day cure period. If it still does not respond, the milestone is deemed accepted on the next Business Day.
+5. Non-response. If the Customer gives no decision within 10 Business Days, the Vendor issues a written Reminder Notice. The Customer then has a 5 Business Day cure period. If it still does not respond, the milestone is deemed accepted on the next Business Day. Deemed acceptance requires a completed milestone, all mandatory deliverables supplied, all Acceptance Criteria of the relevant stories, all applicable Definition of Done requirements met, the milestone demonstration held and the previously agreed notice procedure followed. Silence cannot cure an unmet technical criterion or a missing mandatory legal or regulatory approval. Mandatory statutory provisions remain unaffected, and deemed acceptance does not replace any mandatory regulatory approval.
 
-6. Acceptance by use. Business use of a deliverable in production, other than for UAT, also constitutes acceptance.
+6. No acceptance by use. Testing, pilot deployment, partial operational use or business use of an individual deliverable does not, by itself, constitute acceptance of the entire milestone or trigger its payment. Remedies for undisclosed defects are preserved.
 
 7. Limits. Deemed acceptance releases payment only. It is not a regulatory approval by the Customer DPO, Customer Compliance Lead or Customer Legal Counsel.
 
 8. Escalation. A third rejection of the same milestone escalates to the Steering Committee.
 
-9. Success targets. The 40% close-time and 150-of-200 adoption targets are measured separately after go-live (Clause 4). They are never acceptance conditions.
+9. Success targets. The 40% close-time and 150-of-200 adoption targets are measured separately after go-live (Clause 4). They are never M1–M5 acceptance criteria. The post-launch actual availability result is not an M5 acceptance condition.
```

### Field `assumptions_and_dependencies`

```diff
--- Revision 1 assumptions_and_dependencies
+++ Revision 7 assumptions_and_dependencies
@@ -1,14 +1,15 @@
 [
-  "Governing law is German law with Berlin courts, as stated in the scope. The Customer must confirm this before signature.",
+  "German law and the courts of Berlin are confirmed as demo parameters for this synthetic demonstration by the synthetic owner, subject to mandatory law. Qualified legal review of applicability remains pending and is mandatory before signature (Clauses 24.2 and 24.4).",
   "All amounts are in EUR. The schema fields amount_usd and total_value_usd are left null because no EUR/USD conversion rate was provided, and none is assumed.",
   "The fixed price of EUR 120,000 includes all deliverables in Clause 2.1, as stated in the scope. It is treated as exclusive of VAT; the Customer must confirm this.",
   "Cloud infrastructure consumption charges for AWS eu-central-1, or an approved Azure EU region, are assumed to be outside the fixed price and payable by the Customer directly. The Customer must confirm this.",
   "The Customer provides Salesforce and SAP access, as stated in the scope. All other dates for Customer dependencies are listed in Clause 5.",
   "Team size is not specified. The Blueprint plans for about 5 to 6 engineers plus part-time compliance and legal support. This is a planning assumption, not a staffing commitment.",
-  "The availability target is 99.5%, as proposed in the Blueprint, until the Customer confirms a figure.",
+  "The availability target is 99.5% monthly and is mandatory for this synthetic demonstration. The service-credit terms are confirmed and calculated automatically under Clause 18.8. Neither is preliminary and neither requires a separate or renewed Customer confirmation.",
   "The small-cell suppression threshold defaults to 5 until the Customer DPO confirms it.",
   "The SAP interface (OData or scheduled file extract) will be decided by the end of Week 3.",
   "Planning predictions come from the Customer's existing planning model. No model development is in scope.",
-  "The 90-day Warranty Period, the SLA support terms and the service-credit amounts are proposed terms. Operation of the platform after the Warranty Period requires a separate agreement.",
-  "The Effective Date is the date of the last signature, and week numbering runs from that date."
+  "The 90-day contractual Warranty Period and the existing severity-based fix times and commercial warranty-support terms are confirmed for this synthetic demonstration. The 90-day period is not presented as automatically shortening statutory rights or limitation periods; legal review of the statutory interaction remains pending. The 99.5% availability target and the service credits are confirmed for this synthetic demonstration under Clause 18 and Schedule 4; no separate or renewed Customer confirmation is required. Operation of the platform after the Warranty Period requires a separate agreement.",
+  "The Effective Date is the date of the last signature, and week numbering runs from that date. No Effective Date is assigned before signature; a planned project start date, if recorded, is separate and does not set the Effective Date.",
+  "The Technical Blueprint is attached in full as Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb; any further Blueprint change requires a new revision."
 ]
```

### Field `blueprint_id`

```diff
--- Revision 1 blueprint_id
+++ Revision 7 blueprint_id
@@ -1 +1 @@
-null
+TECH-BLUEPRINT-DEMO-FIN-001
```

### Field `blueprint_sha256`

```diff
--- Revision 1 blueprint_sha256
+++ Revision 7 blueprint_sha256
@@ -1 +1 @@
-null
+e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb
```

### Field `blueprint_version`

```diff
--- Revision 1 blueprint_version
+++ Revision 7 blueprint_version
@@ -1 +1 @@
-null
+1.2
```

### Field `change_control`

```diff
--- Revision 1 change_control
+++ Revision 7 change_control
@@ -5,3 +5,5 @@
 3. Approval. A change binds only when the Customer Project Sponsor and the Vendor Delivery Lead have both signed a Change Order. No work starts before signature.
 
 4. Schedule relief. Late Customer dependencies shift subsequent milestones by the number of Business Days of the delay, after written notice within 2 Business Days.
+
+5. Blueprint change. Any change to Schedule 6 — Technical Blueprint requires a new revision of this SOW. A changed Blueprint version invalidates any prior approval of the changed Blueprint version and does not apply silently.
```

### Field `compliance_notes`

```diff
--- Revision 1 compliance_notes
+++ Revision 7 compliance_notes
@@ -1,20 +1,26 @@
 [
-  "Personal data (GDPR) flag: addressed in Clauses 10 (cites 881f0c3b186b, 7f7fa2b892b1 and f90ad9d10ecc), 11 (cites dbac3ab782d4), 12 (cites 4f9483fda419) and 14, and in Schedule 3.",
-  "Employment data flag: addressed in Clause 13 through aggregate-only reporting, the deny-list scan, small-cell suppression, pseudonymous usage identifiers and the works council gate. Only the pseudonymisation element is supported by evidence (881f0c3b186b). EVIDENCE GAP: no retrieved passage covers works council consultation, employee monitoring or small-cell suppression thresholds.",
-  "EU AI Act flag: addressed in Clause 15. EVIDENCE GAP: Clause 15 has no citation because the corpus returned no EU AI Act passage. Retrieval needs to cover risk classification, Annex III point 4, Articles 9 to 15, transparency and human oversight. The risk classification itself is undetermined until story AI-1 is complete.",
-  "Financial reporting flag: addressed in Clause 16. EVIDENCE GAP: Clause 16 has no citation because no retrieved passage covers financial reporting controls, reconciliation or audit trails for the monthly close.",
+  "Personal data (GDPR) flag: addressed in Clauses 10 (cites 881f0c3b186b, 7f7fa2b892b1, f90ad9d10ecc), 11 (cites dbac3ab782d4, 881f0c3b186b), 12 (cites 4f9483fda419, 7f7fa2b892b1) and 14 (cites 881f0c3b186b, 7f7fa2b892b1, 44eac8566c68, 05e36d25a557, 6e5c7f490885, a2d166a95eac, 49e22972b02c), and in Schedule 3. The Clause 14 register and retention obligations are supported by Article 30 GDPR (05e36d25a557, 6e5c7f490885) and Article 5(1)(e)/(2) GDPR (a2d166a95eac, 49e22972b02c); the actual register, retention schedule and Customer DPO approval remain deliverable gates.",
+  "Employment data flag: addressed in Clause 13 through aggregate-only reporting, the deny-list scan, small-cell suppression, pseudonymous usage identifiers and the works council gate. The works-council co-determination right is supported by BetrVG § 87(1) No. 6 (a5ab3e6a21a9, 07bdfc169549). Clause 13.5 now requires, where co-determination law applies, a documented Works Council agreement or an applicable conciliation-committee decision, and outside that scope a documented and legally reviewed non-applicability justification. Until that confirmation, usage analytics remain disabled in production. LG-4 remains open. The aggregate-only, small-cell-suppression and pseudonymisation elements remain drafting terms; no citation is claimed for them.",
+  "EU AI Act flag: addressed in Clause 15. Clause 15 cites 259c8c06b6f5. The approved corpus also contains available EU AI Act passages. They are available for the Clause 15 assessment; they do not all support every statement in Clause 15 and are not all cited by it. The risk classification remains undetermined until story AI-1 is complete. The German works-council source BetrVG § 87 is cited in Clause 13.5 for LG-4; the Customer-specific agreement, conciliation-committee decision or legally reviewed non-applicability justification remains a Customer gate (LG-4 open).",
+  "Financial reporting flag: addressed in Clause 16 and confirmed for this synthetic demonstration as Customer/Blueprint requirements linked to stories INT-3, MET-3, DASH-3 and SEC-2 and the financial-reporting non-functional requirement in Schedule 6 — Technical Blueprint. No HGB or other normative origin is attributed: HGB §§ 238 and 257 were checked and concern a merchant's bookkeeping and record-retention duties, not the platform's monthly reconciliation, variance reporting, audit trail or export reproducibility. Clause 16 has no citation. The Customer remains responsible for accounting judgements and financial statements.",
   "EVIDENCE GAP for Clauses 3 (Delivery Milestones), 4 (Post-Go-Live Success Measurement) and 5 (Customer Dependencies): these clauses are uncited. Their terms derive from the scope and the Blueprint. No contractual passage on milestone or dependency mechanics was retrieved.",
-  "EVIDENCE GAP for Clause 6 (Acceptance): no retrieved passage covers acceptance testing, deemed acceptance or cure-period mechanics. The non-response mechanism (Reminder Notice, 5 Business Day cure period, then deemed acceptance) is a drafting term.",
+  "EVIDENCE GAP for Clause 6 (Acceptance): Clause 6 cites fd9b26a56d42, which covers acceptance testing, deemed acceptance and warranty periods. The Phase 5.12A alignment (A1) separates technical story readiness, milestone completion, demonstration, milestone business acceptance and payment entitlement. Product-owner acceptance is part of milestone business acceptance and is not a technical story-readiness or completion criterion; all objective technical Definition of Done requirements and all Acceptance Criteria remain mandatory. The 10-Business-Day review, 5-Business-Day reminder and deemed acceptance procedure remain drafting terms; silence cannot cure an unmet technical criterion or a missing mandatory legal or regulatory approval. The Blueprint v1.2 Definition of Done change is a contractual alignment to the Blueprint, not a claim of statutory support. No additional citation is asserted.",
   "EVIDENCE GAP for Clause 8 (Change Control): only the requirement to reassess the controller and processor allocation is supported (f90ad9d10ecc). The Change Request and Change Order procedure is uncited.",
   "EVIDENCE GAP for Clause 9 (Governance, Roles and Access Control): only the role-based access control element is supported (881f0c3b186b). The Steering Committee and break-glass terms are uncited.",
-  "EVIDENCE GAP for Clause 14 (GDPR Documentation): the records of processing register under Article 30 and the retention schedule have no supporting passage. Only the data subject assistance and deletion elements are supported (881f0c3b186b, 7f7fa2b892b1).",
-  "EVIDENCE GAP for Clause 18 (Service Levels): no SLA, availability or service-credit passage was retrieved. The 99.5% target is the Blueprint's proposed figure. The response times, exclusions and credit amounts are proposed drafting terms for Customer confirmation.",
-  "EVIDENCE GAP for Clause 21 (Warranty): no warranty passage was retrieved. The 90-day period and the fix times are proposed drafting terms.",
-  "EVIDENCE GAP for Clause 24 (Governing Law): no governing-law passage was retrieved. German law is assumed in the scope.",
-  "Departure from evidence on liability (Clause 22): e352c88b55d7 uses a cap based on 12 months of fees and leaves confidentiality and IP uncapped. Per drafting policy, this SOW instead states fixed caps: EUR 120,000 general, EUR 240,000 for data protection and transfers, and EUR 240,000 for confidentiality and IP. It also allocates combined incidents between those caps. The Customer must confirm all three amounts. These figures supersede the 'TO BE CONFIRMED BY CLIENT' placeholder in Blueprint story REL-5.",
+  "EVIDENCE GAP for Clause 14 (GDPR Documentation): Clause 14 cites 881f0c3b186b, 7f7fa2b892b1, 44eac8566c68, 05e36d25a557, 6e5c7f490885, a2d166a95eac, 49e22972b02c. The one-month response deadline and the two-month extension for complex requests with notice to the data subject are supported by 44eac8566c68. The records of processing register under Article 30 and the retention schedule have no supporting passage; EVIDENCE GAP remains for those elements. The procedure requires any data subject request received directly by the Vendor to be forwarded to the Customer without undue delay, and qualifies erasure to preserve records that Union or Member State law requires the Vendor to retain. These are drafting terms aligned with story GDPR-2 and the processor evidence. The Customer DPO's written approval of the register and retention schedule remains a deliverable gate; no Customer approval is simulated.",
+  "EVIDENCE GAP for Clause 18 (Service Levels): Clause 18 cites 884cdc7eefd9, 352286f16377. 884cdc7eefd9 covers service levels, measurement and service credits; 352286f16377 covers service-credit application and the sole-financial-remedy wording. The 99.5% monthly availability target is confirmed as a mandatory service level for this synthetic demonstration under Clause 18.2; it is not preliminary and no renewed or separate Customer confirmation is required. The service credits are confirmed and calculated automatically at EUR 500 per full 0.1 percentage point below the target, capped at EUR 3,000 per calendar month, with the Clause 18.4 exclusions applied; no separate confirmation is required. The response times, exclusions and support hours remain confirmed commercial terms. No new citation is asserted.",
+  "EVIDENCE GAP for Clause 21 (Warranty): BGB §§ 434, 437, 634 and 634a were checked. The 90-day contractual Warranty Period, severity-specific fix times and exclusions are confirmed commercial terms for this synthetic demonstration; the 90-day period is not presented as automatically shortening statutory rights or limitation periods. Their interaction with statutory rights and limitation periods remains subject to qualified legal review (status: pending). Schedule 4 now states the confirmed mandatory 99.5% availability target and confirmed automatic service credits; the earlier default/pending-confirmation wording has been removed. No warranty citation was added; the gap remains explicit.",
+  "Governing-law basis (Clause 24): Clause 24 cites 765e0c89b465 (Rome I Article 3 freedom of choice). For this synthetic demonstration, German law and the Berlin courts are confirmed as demo parameters by the synthetic owner, subject to mandatory law. Legal review of applicability (including Article 3(3)-(4) mandatory-law questions) remains pending; no Customer confirmation is simulated and this is not legal advice.",
+  "Liability parameters (Clause 22 and Schedule 5): the caps remain the existing amounts — EUR 120,000 general, EUR 240,000 for data protection and transfers, and EUR 240,000 for confidentiality and IP — with the existing responsibility allocation, combined-incident rule, no-double-recovery rule and unlimited-liability carve-outs unchanged. Commercial confirmation status: confirmed by synthetic owner for this synthetic demonstration only. Legal review status: pending. Signature eligibility: blocked until mandatory conditions are met. This closes the commercial-parameter uncertainty for the demo only; it does not confirm legal applicability or replace qualified legal review. The figures replace the evidence-based 12-month-fees cap in e352c88b55d7 as a departure.",
   "Departure from evidence on IP (Clause 20): the licence-back in d4921d32aebd clause 8.3 is deliberately excluded. Allowing the Vendor to reuse the deliverables would conflict with the processor role analysed in f90ad9d10ecc.",
   "Breach notification (Clause 12): the 24-hour deadline for the Vendor's notice to the Customer is a contractual tightening of the 'without undue delay' standard in 4f9483fda419. It is set so the Customer can meet its own 72-hour Article 33 deadline.",
-  "Data protection timing: M2 processes data from the Customer sandboxes before the DPA under story GDPR-4 is delivered in M4. Clause 10 therefore makes the Article 28 terms binding from the Effective Date. The full DPA must be signed before production Personal Data is ingested.",
-  "Unlawful processing or transfers stop immediately, with no grace window. See Clauses 10.5, 11.5, 13.6 and 15.5.",
-  "Deemed acceptance under Clause 6 releases payment only. It never substitutes for the regulatory approvals of the Customer DPO, the Customer Compliance Lead or the Customer Legal Counsel."
+  "Data protection timing: M2 sandbox processing precedes delivery of the DPA under story GDPR-4 in M4. Clause 10.3 authorises no sub-processor at the project start and requires synthetic data only until the Customer gives prior written permission. The Article 28 terms are binding from the Effective Date; the full DPA must be signed before production Personal Data is ingested. Customer DPO and Compliance Lead approvals are not simulated.",
+  "Unlawful processing or transfers stop immediately, with no grace window. Notification to the Customer DPO is immediate and in any event within 24 hours as a maximum, never permission to delay. Processing resumes only after the unlawfulness is removed and an applicable documented instruction is received. See Clauses 10.5, 11.5, 13.6 and 15.5.",
+  "Deemed acceptance under Clause 6 releases payment only and does not replace mandatory regulatory approvals. It applies only after all mandatory milestone deliverables, all Acceptance Criteria of the relevant stories and all applicable Definition of Done requirements are met and the agreed notice procedure has been followed. It never substitutes for the regulatory approvals of the Customer DPO, the Customer Compliance Lead or the Customer Legal Counsel.",
+  "Technical Blueprint (Schedule 6): attached in full as Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb. Version history is preserved: version 1.0 (SHA-256 e456fe3bc03d8830156e1df0f9c29433f69f233b5b76b93ad283a4a7b91818b2) and version 1.1 (SHA-256 7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae) remain recorded; version 1.2 applies to this Revision 7 candidate and is not accepted until the revision is accepted. Version 1.2 changes only the Definition of Done (removing the mandatory product-owner acceptance item from technical story-completion criteria and moving product-owner acceptance to milestone business acceptance), the REL-3 acceptance criteria and the availability/service-credit non-functional requirement, and the recorded version and change history. Story count (30), story points (163), milestones, dependencies, duration (12 weeks) and commercial parameters are unchanged. Any further Blueprint change requires a new revision and invalidates prior approval of the changed version.",
+  "Effective Date and schedule: the Effective Date is the date of the last signature. No date is assigned at generation, import or planned project start. Milestone periods are relative weeks from the Effective Date; a date change requires a new revision and does not silently alter the approved schedule.",
+  "Clause 4.6(d) — shared, external and disputed causes: the undisputed part remains payable on time; written escalation to the Steering Committee; review within 5 Business Days; absent agreement, an independent expert; predefined appointment mechanism (the President of the Chamber of Commerce and Industry for Berlin, with the DIS sole-expert appointment procedure as fallback); expert determination within 10 Business Days after appointment on the basis of documented performance, documented causes of data unavailability and party responsibility; the disputed part remains withheld pending determination and no payment of 100% occurs automatically merely because no decision is reached. This is a contractual drafting allocation; no new legal citation is asserted.",
+  "Clause 23.3(c) — Success Measurement Report on Customer termination without Vendor breach: a fully prepared, delivered and compliant report is EUR 6,000 (subject to Clause 4.6); a partially completed report pays objectively completed and delivered components, each EUR 1,500: data preparation and validation (25%), monthly-close performance analysis (25%), adoption metrics analysis (25%) and final report preparation and delivery (25%); unavailable metrics follow Clauses 4.5 and 4.6; no double payment, no payment for unperformed obligations and total never above EUR 6,000. This is the same report fee as the payment schedule, not an additional fee; overall contract value EUR 120,000 unchanged. No new legal citation is asserted.",
+  "Clause 10.2(h) — audit rights: the ordinary annual audit on at least 10 Business Days' written notice is retained; additional reasonably necessary audits are allowed where there are indications of non-compliance, after any personal-data incident or personal data breach, to verify Article 28 GDPR obligations, or at the request of a competent supervisory authority; the standard notice period does not prevent or delay an urgent mandatory audit. No new legal citation is asserted.",
+  "Legal confirmations (A7): LG-1 sub-processor authorisation, LG-2 AI Act risk classification and production approval, LG-3 legal applicability of the liability caps, LG-4 Works Council agreement, conciliation-committee decision or legally reviewed non-applicability justification, qualified legal review and the actual Customer DPO confirmations remain separate conditions. No legal confirmation, approval or DPO decision is simulated by Revision 7, its schedules or its owner decisions. Signature eligibility remains blocked until mandatory conditions are met."
 ]
```

### Field `data_protection`

```diff
--- Revision 1 data_protection
+++ Revision 7 data_protection
@@ -2,7 +2,7 @@
 
 2. Instructions and security. Processing takes place only on documented instructions. Article 32 measures apply: AES-256 encryption at rest, TLS 1.2 or higher, pseudonymisation and role-based access control.
 
-3. Sub-processors and audits. Sub-processors require prior written authorisation. The Customer has audit rights.
+3. Sub-processors and audits. No sub-processor is authorised for Customer Personal Data processing at the project start; any sub-processor requires the Customer's prior written approval and obligations equivalent to Clause 10 and Article 28 GDPR. Until that permission, sandbox processing uses synthetic data only. No sub-processor names or authorities are asserted. The Customer has audit rights under Clause 10.2(h): an ordinary annual audit on at least 10 Business Days' written notice, and additional reasonably necessary audits where there are indications of non-compliance, after any personal-data incident or personal data breach, to verify Article 28 GDPR obligations, or at the request of a competent supervisory authority. The notice period does not prevent or delay an urgent mandatory audit.
 
 4. Hosting and transfers. Hosting is EU-only. Any third-country transfer requires Customer instruction, SCCs under Decision (EU) 2021/914 and a documented transfer impact assessment.
 
@@ -10,10 +10,10 @@
 
 6. Aggregate-only reporting. Reporting is aggregate only, with small-cell suppression (default threshold 5) and no identification of employees.
 
-7. Usage analytics. Usage analytics stay disabled until the works council evidence or recorded decision is provided.
+7. Usage analytics. Usage analytics remain disabled in production until a documented Works Council agreement or an applicable conciliation-committee decision, or a documented and legally reviewed justification that co-determination law does not apply, is provided under Clause 13.5.
 
-8. Documentation and tooling. The Vendor delivers the records of processing register, the access and erasure tooling (one-month deadline), and the retention schedule with a daily purge.
+8. Documentation and tooling. The Vendor delivers the records of processing register, the access and erasure tooling (one-month deadline, with the two-month extension for complex requests on notice to the data subject), and the retention schedule with a daily purge. Customer DPO approval of the register and retention schedule is not simulated. The Vendor forwards any data subject request received directly to the Customer without undue delay and does not respond independently except on documented instructions or where required by law.
 
-9. Unlawful processing. Any unlawful processing or transfer stops immediately, with no grace period.
+9. Unlawful processing. Any unlawful processing or transfer stops immediately, with no grace period. Notification to the Customer DPO is immediate and in any event within 24 hours as a maximum, never permission to delay. Processing resumes only after the unlawfulness is removed and an applicable documented instruction is received.
 
-10. Liability. Data protection and transfer breaches carry their own cap of EUR 240,000 per party.
+10. Liability. Data protection and transfer breaches carry their own cap of EUR 240,000 per party. The caps in Clause 22 and Schedule 5 are commercially confirmed for this synthetic demonstration by the synthetic owner; legal review status is pending and signature eligibility is blocked until mandatory conditions are met. They are not presented as legally approved.
```

### Field `effective_date`

```diff
--- Revision 1 effective_date
+++ Revision 7 effective_date
@@ -1 +1 @@
-2026-12-23
+null
```

### Field `effective_date_basis`

```diff
--- Revision 1 effective_date_basis
+++ Revision 7 effective_date_basis
@@ -1 +1 @@
-null
+date_of_last_signature
```

### Field `executive_summary`

```diff
--- Revision 1 executive_summary
+++ Revision 7 executive_summary
@@ -6,4 +6,4 @@
 
 GDPR artefacts are delivered as tested features: a records of processing register, an Article 28 DPA, access and erasure procedures, and a retention schedule with automated purge. An EU AI Act assessment adds transparency labelling and human oversight for planning predictions, which are consumed from the Customer's existing planning model.
 
-Delivery runs over 12 weeks in five milestones (M1 to M5) that match the technical blueprint, for a fixed price of EUR 120,000. The close-time and adoption measurements can only be taken after go-live. They are therefore separated into a later Success Measurement Report. Achieving those targets is not a condition of any delivery milestone or payment.
+Delivery runs over 12 weeks in five milestones (M1 to M5) that match the technical blueprint, for a fixed price of EUR 120,000. The close-time and adoption measurements can only be taken after go-live. They are therefore separated into a later Success Measurement Report. Achieving those targets is not a condition of any delivery milestone or payment. The Technical Blueprint is attached in full as Schedule 6 — Technical Blueprint (identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2). The Effective Date is the date of the last signature; no Effective Date is assigned before signature.
```

### Field `generated_at`

```diff
--- Revision 1 generated_at
+++ Revision 7 generated_at
@@ -1 +1 @@
-2026-12-23T15:11:57.485662
+2026-12-25T13:42:15.730533+00:00
```

### Field `governing_law`

```diff
--- Revision 1 governing_law
+++ Revision 7 governing_law
@@ -1 +1 @@
-Laws of the Federal Republic of Germany, excluding the UN Convention on Contracts for the International Sale of Goods (CISG). Exclusive jurisdiction: the courts of Berlin, Germany. German law is the governing law assumed in the scope; the Customer must confirm it in writing before signature (Clause 24).
+Laws of the Federal Republic of Germany, excluding the UN Convention on Contracts for the International Sale of Goods (CISG). Exclusive jurisdiction: the courts of Berlin, Germany, subject to mandatory law. German law and the Berlin courts are confirmed as demo parameters by the synthetic owner for this synthetic demonstration; qualified legal review of applicability remains pending and is mandatory before signature (Clauses 24.2 and 24.4).
```

### Field `intellectual_property`

```diff
--- Revision 1 intellectual_property
+++ Revision 7 intellectual_property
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
+6. Liability. IP infringement and confidentiality liability share a separate cap of EUR 240,000 per party. The caps in Clause 22 and Schedule 5 are commercially confirmed for this synthetic demonstration by the synthetic owner; legal review status is pending and signature eligibility is blocked until mandatory conditions are met. They are not presented as legally approved.
```

### Field `payment_schedule`

```diff
--- Revision 1 payment_schedule
+++ Revision 7 payment_schedule
@@ -3,36 +3,36 @@
     "amount_usd": null,
     "name": "M1 Foundation, Security and Audit Baseline (EUR 18,000)",
     "percentage": 15.0,
-    "trigger": "Acceptance of M1 under Clause 6, whether actual or deemed. Planned for the end of Week 2. Stories PLAT-1 to PLAT-3, SEC-1 and SEC-2 meet their Acceptance Criteria."
+    "trigger": "Acceptance of M1 under Clause 6, whether actual or deemed, is the milestone business acceptance event. Payment requires all mandatory milestone deliverables supplied, all Acceptance Criteria of the relevant stories met, all applicable Definition of Done requirements met and the milestone demonstration held. Technical completion or demonstration alone does not trigger payment. The product-owner's story acceptance is part of this business acceptance event. Partial or operational use alone does not trigger payment. Planned for the end of Week 2. Stories PLAT-1 to PLAT-3, SEC-1 and SEC-2 meet their Acceptance Criteria."
   },
   {
     "amount_usd": null,
     "name": "M2 Salesforce and SAP Data Integration (EUR 24,000)",
     "percentage": 20.0,
-    "trigger": "Acceptance of M2 under Clause 6, whether actual or deemed. Planned for the end of Week 5. Stories INT-1 to INT-5 meet their Acceptance Criteria against the Customer sandboxes."
+    "trigger": "Acceptance of M2 under Clause 6, whether actual or deemed, is the milestone business acceptance event. Payment requires all mandatory milestone deliverables supplied, all Acceptance Criteria of the relevant stories met, all applicable Definition of Done requirements met and the milestone demonstration held. Technical completion or demonstration alone does not trigger payment. The product-owner's story acceptance is part of this business acceptance event. Partial or operational use alone does not trigger payment. Planned for the end of Week 5. Stories INT-1 to INT-5 meet their Acceptance Criteria against the Customer sandboxes."
   },
   {
     "amount_usd": null,
     "name": "M3 Aggregate Metrics, Dashboard and Monthly Close (EUR 30,000)",
     "percentage": 25.0,
-    "trigger": "Acceptance of M3 under Clause 6, whether actual or deemed. Planned for the end of Week 8. Stories MET-1 to MET-3 and DASH-1 to DASH-4 meet their Acceptance Criteria."
+    "trigger": "Acceptance of M3 under Clause 6, whether actual or deemed, is the milestone business acceptance event. Payment requires all mandatory milestone deliverables supplied, all Acceptance Criteria of the relevant stories met, all applicable Definition of Done requirements met and the milestone demonstration held. Technical completion or demonstration alone does not trigger payment. The product-owner's story acceptance is part of this business acceptance event. Partial or operational use alone does not trigger payment. Planned for the end of Week 8. Stories MET-1 to MET-3 and DASH-1 to DASH-4 meet their Acceptance Criteria."
   },
   {
     "amount_usd": null,
     "name": "M4 GDPR and EU AI Act Compliance Controls (EUR 18,000)",
     "percentage": 15.0,
-    "trigger": "Acceptance of M4 under Clause 6, whether actual or deemed. Planned for the end of Week 10. Stories GDPR-1 to GDPR-4 and AI-1 to AI-3 meet their Acceptance Criteria."
+    "trigger": "Acceptance of M4 under Clause 6, whether actual or deemed, is the milestone business acceptance event. Payment requires all mandatory milestone deliverables supplied, all Acceptance Criteria of the relevant stories met, all applicable Definition of Done requirements met and the milestone demonstration held. Technical completion or demonstration alone does not trigger payment. The product-owner's story acceptance is part of this business acceptance event. Partial or operational use alone does not trigger payment. Planned for the end of Week 10. Stories GDPR-1 to GDPR-4 and AI-1 to AI-3 meet their Acceptance Criteria."
   },
   {
     "amount_usd": null,
     "name": "M5 Hardening, SLA, Adoption and Go-Live (EUR 24,000)",
     "percentage": 20.0,
-    "trigger": "Acceptance of M5 under Clause 6, whether actual or deemed, and occurrence of the Go-Live Date. Planned for the end of Week 12. Stories REL-1 to REL-6 meet their Acceptance Criteria. This trigger excludes achievement of the adoption, close-time and post-go-live availability results."
+    "trigger": "Acceptance of M5 under Clause 6, whether actual or deemed, is the milestone business acceptance event. Payment requires all mandatory milestone deliverables supplied, all Acceptance Criteria of the relevant stories met, all applicable Definition of Done requirements met, the milestone demonstration held and occurrence of the Go-Live Date. Technical completion or demonstration alone does not trigger payment. The product-owner's story acceptance is part of this business acceptance event. Partial or operational use alone does not trigger payment. Planned for the end of Week 12. Stories REL-1 to REL-6 meet their Acceptance Criteria. This trigger excludes achievement of the adoption, close-time and post-go-live availability results."
   },
   {
     "amount_usd": null,
     "name": "Post-Go-Live Success Measurement Report (EUR 6,000)",
     "percentage": 5.0,
-    "trigger": "Delivery of the Success Measurement Report under Clause 4. The report is due within 5 Business Days after close_completed_at is recorded for the Measurement Month, or on the long-stop date in Clause 4.5. Payment is not conditional on achieving the 40% or 150-of-200 targets."
+    "trigger": "Delivery of the Success Measurement Report under Clause 4, due within 5 Business Days after close_completed_at is recorded for the Measurement Month (including where one or more adoption metrics are unavailable), or within 5 Business Days after the 20-Business-Day long-stop in Clause 4.5 where close_completed_at has not been recorded. Payment follows Clause 4.6: a documented Customer dependency may release the report payment; Vendor failure keeps the affected payment pending; for shared, external or disputed causes the undisputed part is paid on time, the Steering Committee reviews within 5 Business Days of written escalation and, absent agreement, an independent expert determines the disputed part within 10 Business Days after appointment under the predefined appointment mechanism; no payment of 100% of a disputed amount occurs automatically merely because no decision is reached; payment is not conditional on achieving the 40% or 150-of-200 targets. The report payment is the same EUR 6,000 amount as Clause 23.3(c); no double payment and the total for the report never exceeds EUR 6,000."
   }
 ]
```

### Field `retrieved_evidence_ids`

```diff
--- Revision 1 retrieved_evidence_ids
+++ Revision 7 retrieved_evidence_ids
@@ -10,5 +10,43 @@
   "7f7fa2b892b1",
   "12d141c21872",
   "4f9483fda419",
-  "b00e68518616"
+  "b00e68518616",
+  "884cdc7eefd9",
+  "fd9b26a56d42",
+  "6e572775f45a",
+  "352286f16377",
+  "5e57b16b0eba",
+  "276495471eb7",
+  "0cf5fd28f625",
+  "ec708ccf5d33",
+  "dfba475c94a2",
+  "22a07e719f0a",
+  "259c8c06b6f5",
+  "08ac0709bfd0",
+  "44eac8566c68",
+  "b87da921029d",
+  "6e0d879b4a4d",
+  "2d6699aba251",
+  "31c03812ceac",
+  "e0f312e9b2e9",
+  "fb536b3f9634",
+  "fdbedf260a86",
+  "30f3c2403f26",
+  "5d818e93f681",
+  "41ce0ae7e37c",
+  "396fe37e72cf",
+  "dc39b96932fb",
+  "b8ac43af7ba6",
+  "cd706d413c42",
+  "a5ab3e6a21a9",
+  "07bdfc169549",
+  "05e36d25a557",
+  "6e5c7f490885",
+  "189f41d5fb5f",
+  "cd66be519c43",
+  "a2d166a95eac",
+  "49e22972b02c",
+  "765e0c89b465",
+  "022da255eab0",
+  "101d402b4a4c"
 ]
```

### Field `revision`

```diff
--- Revision 1 revision
+++ Revision 7 revision
@@ -1 +1 @@
-0
+6
```

### Field `schedule_basis`

```diff
--- Revision 1 schedule_basis
+++ Revision 7 schedule_basis
@@ -1 +1 @@
-null
+relative_weeks_from_effective_date
```

### Field `termination`

```diff
--- Revision 1 termination
+++ Revision 7 termination
@@ -6,8 +6,10 @@
 
 4. Prior escalation. A material breach is escalated to the Steering Committee, which meets within 3 Business Days, before a termination notice is issued.
 
-5. Convenience. The Customer may terminate on 15 Business Days' notice. It pays for accepted milestones, plus a pro-rata fee for the milestone in progress based on completed story points.
+5. Convenience. The Customer may terminate on 15 Business Days' notice. It pays for accepted milestones, plus a pro-rata fee for the milestone in progress based on completed story points and their Acceptance Criteria, using the story points in Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb. On such a termination, where the Success Measurement Report under Clause 4 has been delivered or is in progress and the termination is not caused by a Vendor breach, Clause 23.3(c) applies: EUR 6,000 for a fully prepared, delivered and compliant report, or the objectively completed and delivered components at EUR 1,500 each as listed in Clause 23.3(c); no double payment, no payment for unperformed obligations and total never above EUR 6,000.
 
 6. Unlawful processing. The affected processing stops immediately. If it cannot lawfully resume within 30 days, either party may terminate the affected part.
 
-7. Exit. The Vendor returns or deletes Customer Data within 30 days and certifies the deletion in writing.
+7. Exit. The Vendor returns or deletes Customer Data within 30 days, deletes any existing copies after return or deletion (subject only to retention required by Union or Member State law), and certifies the deletion in writing.
+
+8. Rights on termination. Payment of the pro-rata fee for completed stories meeting their Acceptance Criteria constitutes full payment for those deliverables under Clause 20. The Customer receives the same exclusive, worldwide rights of use in them, and the Vendor provides the corresponding source code, documentation and build and deployment materials. No foreground rights are granted in incomplete or unpaid work. Rights already granted in paid-for deliverables survive termination.
```

### Attached schedules

| Schedule | Change |
|---|---|
| Schedule 1 | changed |
| Schedule 2 | changed |
| Schedule 3 | changed |
| Schedule 4 | changed |
| Schedule 5 | changed |
| Schedule 6 | added |

Changed schedules: 1, 2, 3, 4, 5, 6

### Schedule 1

```diff
--- Revision 1 Schedule 1
+++ Revision 7 Schedule 1
@@ -81,7 +81,7 @@
     "customer_dependencies": [
       "Baseline close duration signed off by the end of Week 10",
       "Measurement Month close run on the platform",
-      "Works council evidence or recorded decision",
+      "Documented Works Council agreement, applicable conciliation-committee decision, or documented and legally reviewed non-applicability justification under Clause 13.5",
       "Users provisioned in the Customer identity provider"
     ],
     "due": "Within 5 Business Days after close_completed_at is recorded for the first full calendar month after the Go-Live Date. Long-stop: the 20th Business Day after that month ends, plus 5 Business Days.",
@@ -90,5 +90,10 @@
   },
   "schedule": "1",
   "title": "Milestone and Payment Schedule",
-  "total_eur": 120000
+  "total_eur": 120000,
+  "acceptance_basis": "All mandatory milestone deliverables supplied; all Acceptance Criteria of the relevant stories and all applicable Definition of Done requirements met; the milestone demonstration held; and the Customer's milestone business acceptance (actual or deemed under Clause 6) completed before payment. Technical completion and demonstration alone do not entitle payment. Product-owner acceptance is part of business acceptance, not a technical completion criterion (Schedule 6 — Technical Blueprint, version 1.2).",
+  "blueprint_reference": "Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb",
+  "schedule_basis": "Relative weeks from the Effective Date; no fixed calendar milestone dates in this revision.",
+  "completion_basis": "Technical story readiness and milestone completion are determined by all Acceptance Criteria and all applicable Definition of Done requirements; product-owner acceptance is part of business acceptance, not a technical completion criterion.",
+  "payment_entitlement": "Payment entitlement arises only on milestone business acceptance under Clause 6, actual or deemed; technical completion or demonstration alone does not entitle payment."
 }
```

### Schedule 2

```diff
--- Revision 1 Schedule 2
+++ Revision 7 Schedule 2
@@ -9,7 +9,7 @@
       "role": "Customer DPO"
     },
     {
-      "permissions": "Signs off the AI Act assessment. Confirms closure of high-risk gaps before predictions are enabled in production.",
+      "permissions": "Signs off the AI Act assessment. Confirms in writing, with a qualified legal specialist, that all applicable mandatory conditions and legally required pre-deployment gaps are closed before predictions are enabled in production. No approval is simulated.",
       "role": "Customer Compliance Lead"
     },
     {
@@ -17,7 +17,7 @@
       "role": "Customer Data Owner"
     },
     {
-      "permissions": "Comments on the DPA and the contractual schedules. Confirms governing law and liability caps.",
+      "permissions": "Comments on the DPA and the contractual schedules. Reviews governing law and the liability caps. The synthetic owner's demo confirmations do not replace the Customer's qualified legal review or signature conditions.",
       "role": "Customer Legal Counsel"
     },
     {
@@ -37,7 +37,7 @@
       "role": "Steering Committee"
     },
     {
-      "permissions": "No system access. The Customer provides evidence of consultation, or a recorded decision that consultation is not required, before usage analytics are enabled.",
+      "permissions": "No system access. Where co-determination law applies, the Customer provides a documented Works Council agreement or an applicable conciliation-committee decision; where it does not apply, a documented and legally reviewed justification is provided. Until that confirmation, usage analytics remain disabled in production. No agreement or decision is invented or simulated.",
       "role": "Works Council (Betriebsrat)"
     }
   ],
```

### Schedule 3

```diff
--- Revision 1 Schedule 3
+++ Revision 7 Schedule 3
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

### Schedule 4

```diff
--- Revision 1 Schedule 4
+++ Revision 7 Schedule 4
@@ -1,5 +1,5 @@
 {
-  "availability_target": "99.5% monthly",
+  "availability_target": "99.5% monthly (mandatory for this synthetic demonstration)",
   "measurement": "60-second synthetic probes. Downtime starts at the first of 3 consecutive failed probes.",
   "period": "From the Go-Live Date to the end of the 90-day Warranty Period",
   "response_times": {
@@ -10,7 +10,16 @@
   "rpo": "15 minutes or less",
   "rto": "4 hours or less",
   "schedule": "4",
-  "service_credit": "EUR 500 per full 0.1 percentage point below target, up to a maximum of EUR 3,000 per month",
+  "service_credit": "EUR 500 per full 0.1 percentage point below the 99.5% monthly target, capped at EUR 3,000 per calendar month; the Clause 18.4 exclusions apply",
   "support_hours": "Business Days, 08:00 to 18:00 CET",
-  "title": "Service Level Schedule (proposed terms, subject to Customer confirmation)"
+  "title": "Service Level Schedule (availability 99.5% mandatory for this synthetic demonstration; service credits confirmed and calculated automatically)",
+  "warranty_support_confirmation_status": "confirmed for synthetic demonstration by synthetic owner",
+  "warranty_legal_review_status": "pending",
+  "availability_status": "confirmed; 99.5% monthly applies as a mandatory service level under Clause 18.2; not preliminary and no separate or renewed Customer confirmation is required",
+  "service_credit_status": "confirmed; calculated automatically under Clause 18.8 from measured availability; no separate Customer confirmation is required",
+  "service_credit_rate_eur": 500,
+  "service_credit_cap_eur": 3000,
+  "service_credit_calculation": "A service credit is EUR 500 multiplied by the number of full 0.1 percentage points by which measured monthly availability falls below 99.5%, subject to the EUR 3,000 calendar-month cap; only downtime not excluded under Clause 18.4 counts; no Customer claim or separate confirmation is required",
+  "service_credit_partial_month": "For a partial calendar month, availability is calculated over the minutes in the applicable part of that month and the same formula and monthly cap apply; no extrapolation to a full month is used",
+  "termination_rights": "Service credits are the sole financial remedy for an availability shortfall but do not affect the Customer's termination rights under Clause 23 or any other right or remedy for breach"
 }
```

### Schedule 5

```diff
--- Revision 1 Schedule 5
+++ Revision 7 Schedule 5
@@ -1,8 +1,10 @@
 {
   "combined_incident_rule": "Losses relating to Personal Data are allocated to the data protection cap. Losses relating to other Confidential Information are allocated to the confidentiality and IP cap. No loss is recovered twice.",
   "confidentiality_and_ip_cap_eur": 240000,
+  "confirmation_status": "COMMERCIAL PARAMETERS CONFIRMED FOR SYNTHETIC DEMONSTRATION BY SYNTHETIC OWNER — LEGAL REVIEW PENDING",
   "data_protection_and_transfer_cap_eur": 240000,
   "general_cap_eur": 120000,
+  "legal_review_note": "The caps and the allocation between them are commercially confirmed for this synthetic demonstration only. They are not legal advice and are not presented as legally approved. Qualified legal counsel for the Customer must review their applicability before signature; legal review is pending and signature eligibility is blocked until mandatory conditions are met.",
   "schedule": "5",
   "title": "Liability Caps",
   "unlimited": [
@@ -11,5 +13,9 @@
     "Wilful misconduct",
     "Fees properly due",
     "Any liability that cannot be limited under mandatory applicable law"
-  ]
+  ],
+  "commercial_confirmation_status": "confirmed by synthetic owner",
+  "legal_review_status": "pending",
+  "signature_eligibility": "blocked until mandatory conditions met",
+  "confirmation_basis": "Synthetic owner decision OD-7 (Phase 5.11A); synthetic demonstration only."
 }
```

### Schedule 6

```diff
--- Revision 1 Schedule 6
+++ Revision 7 Schedule 6
@@ -0,0 +1,842 @@
+{
+  "schedule": "6",
+  "id": "Schedule 6",
+  "title": "Technical Blueprint",
+  "source": "approved_technical_blueprint",
+  "blueprint_id": "TECH-BLUEPRINT-DEMO-FIN-001",
+  "blueprint_version": "1.2",
+  "blueprint_sha256": "e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb",
+  "previous_blueprint_version": "1.1",
+  "previous_blueprint_sha256": "7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae",
+  "baseline_blueprint_version": "1.0",
+  "baseline_blueprint_sha256": "e456fe3bc03d8830156e1df0f9c29433f69f233b5b76b93ad283a4a7b91818b2",
+  "approval_rule": "This version 1.2 is the baseline for Revision 7 and is not approved until that revision is accepted and human approval is granted. Any change to Schedule 6 requires a new revision and invalidates any prior approval of the changed Blueprint version.",
+  "canonicalization": "SHA-256 of the canonical JSON blueprint (sorted keys, compact separators, acceptance criteria as given/when/then objects). The contract schedule expresses acceptance criteria as rendered strings.",
+  "version_history": [
+    {
+      "version": "1.0",
+      "sha256": "e456fe3bc03d8830156e1df0f9c29433f69f233b5b76b93ad283a4a7b91818b2",
+      "recorded_in": "Phase 5.10 Technical Blueprint baseline",
+      "status": "superseded; preserved for history"
+    },
+    {
+      "version": "1.1",
+      "sha256": "7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae",
+      "recorded_in": "Phase 5.11 Revision 6 Schedule 6",
+      "status": "superseded by version 1.2; preserved for history"
+    }
+  ],
+  "change_history": [
+    {
+      "version": "1.2",
+      "phase": "5.12A",
+      "prior_version": "1.1",
+      "prior_sha256": "7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae",
+      "owner_decisions": [
+        "A1",
+        "A2",
+        "A3"
+      ],
+      "changes": [
+        "Definition of Done: removed the mandatory product-owner acceptance item from technical story-completion criteria and moved product-owner acceptance to milestone business acceptance under Clause 6; the five objective technical criteria remain mandatory.",
+        "REL-3: confirmed the 99.5% monthly availability target as mandatory for this synthetic demonstration, removed preliminary/renewed-confirmation wording and recorded the confirmed service credits.",
+        "Non-functional requirements: availability changed from a proposed/pending target to the confirmed mandatory 99.5% monthly target.",
+        "Solution overview: the only remaining open input is the AI Act risk classification; the liability caps, availability target and service credits are confirmed for the synthetic demonstration with legal review of the caps pending."
+      ]
+    }
+  ],
+  "solution_overview": "A cloud-hosted (EU region) customer analytics platform for Nordwind Logistics that consolidates Salesforce account data and SAP shipment events into a PostgreSQL system of record and exposes aggregate-only operational metrics to warehouse and operations staff at six distribution centres through a React dashboard backed by a Python FastAPI service. A monthly close view reconciles figures to source systems to meet the 40% close-time reduction target, and adoption is measured in aggregate against the 150-of-200 target. Privacy by design is central: the reporting schema contains no employee identifiers, small-cell suppression prevents re-identification at single-site level, and RBAC plus append-only audit logging protect access. GDPR artefacts (ROPA, Art. 28 DPA, DSAR/erasure procedures, retention schedule) and an EU AI Act assessment with transparency and human-oversight controls for planning predictions are delivered as engineered, testable features. SLA, confidentiality, IP, warranty, liability, termination and governing-law schedules are produced as drafts for counsel review. Assumptions: team size is unspecified, so the plan assumes a team of about 5-6 engineers plus part-time compliance and legal support. Planning predictions are consumed from the client's planning model via a defined interface (no new ML model development is in the deliverables). Open items that need further input are limited to the AI Act risk classification; the liability caps are commercially confirmed for this synthetic demonstration with legal review pending, and the 99.5% monthly availability target and service credits are confirmed for this synthetic demonstration. Each open parameter is modelled as an explicit configurable or flagged field rather than guessed.",
+  "architecture_style": "Modular monolith (FastAPI) with event-driven background workers for integrations, deployed as containers in an EU region",
+  "tech_stack": [
+    {
+      "layer": "frontend",
+      "technology": "React 18 + TypeScript + Vite, Apache ECharts, react-i18next",
+      "rationale": "Named in scope (React). TypeScript and ECharts give typed, testable, accessible-capable dashboards. i18next supports the EN/DE UI needed for German sites.",
+      "alternatives_considered": [
+        "Angular",
+        "Vue",
+        "Recharts"
+      ]
+    },
+    {
+      "layer": "backend",
+      "technology": "Python 3.12 + FastAPI, SQLAlchemy 2, Alembic, Pydantic v2",
+      "rationale": "Named in scope (FastAPI). Auto-generated OpenAPI contract enables contract testing. Alembic provides reversible migrations.",
+      "alternatives_considered": [
+        "Django REST Framework",
+        "Flask"
+      ]
+    },
+    {
+      "layer": "data",
+      "technology": "PostgreSQL 16 (managed, Multi-AZ, encrypted)",
+      "rationale": "Named in scope as system of record. Row-level security, schemas for raw/canonical/reporting separation, and point-in-time recovery.",
+      "alternatives_considered": [
+        "Dedicated warehouse (Snowflake/BigQuery) - rejected for cost and 12-week timeline"
+      ]
+    },
+    {
+      "layer": "integration",
+      "technology": "Background workers (Celery + Redis) with scheduled jobs; simple-salesforce / Salesforce Bulk API 2.0; SAP OData API client (fallback: scheduled file extract)",
+      "rationale": "Scope is silent on SAP interface. OData is the mainstream SAP-supported option. Celery gives retries, back-off and scheduling. Interface choice to be confirmed in INT-2 discovery.",
+      "alternatives_considered": [
+        "Airflow",
+        "SAP IDoc/RFC",
+        "Kafka Connect"
+      ]
+    },
+    {
+      "layer": "identity",
+      "technology": "OIDC against the client's existing identity provider, with RBAC enforced in FastAPI",
+      "rationale": "Avoids new credential stores, enables SSO for 200 staff and centralised joiner/leaver handling.",
+      "alternatives_considered": [
+        "Self-hosted Keycloak",
+        "Local username/password"
+      ]
+    },
+    {
+      "layer": "infrastructure",
+      "technology": "Docker, Terraform, AWS eu-central-1 (Frankfurt) with managed PostgreSQL, ECS Fargate and KMS; equivalent Azure EU region acceptable",
+      "rationale": "EU data residency for GDPR, mainstream and well supported, infrastructure as code for reproducible environments.",
+      "alternatives_considered": [
+        "Kubernetes (EKS)",
+        "Azure West Europe"
+      ]
+    },
+    {
+      "layer": "observability",
+      "technology": "OpenTelemetry, Prometheus, Grafana, Sentry, synthetic probes",
+      "rationale": "Needed to evidence SLA availability, integration freshness and alerting.",
+      "alternatives_considered": [
+        "Datadog",
+        "ELK"
+      ]
+    },
+    {
+      "layer": "quality",
+      "technology": "pytest, Playwright, k6, axe-core, OWASP ZAP, pip-audit, gitleaks, GitHub Actions",
+      "rationale": "Open, mainstream tooling that makes the acceptance criteria automatically verifiable in CI.",
+      "alternatives_considered": [
+        "Cypress",
+        "JMeter",
+        "GitLab CI"
+      ]
+    }
+  ],
+  "milestones": [
+    {
+      "id": "M1",
+      "name": "M1 - Foundation, Security and Audit Baseline",
+      "objective": "A deployed walking skeleton in EU-hosted dev/staging/prod with CI/CD, a migrated database schema, SSO login, role-based access control and audit logging. Demo: log in as each role and show enforced permissions and audit entries.",
+      "duration_weeks": 2,
+      "story_points": 26,
+      "epics": [
+        {
+          "key": "PLAT",
+          "name": "Platform foundation",
+          "objective": "Reproducible EU-hosted environments, delivery pipeline and privacy-by-design database baseline.",
+          "story_points": 13,
+          "stories": [
+            {
+              "key": "PLAT-1",
+              "title": "Provision EU-hosted environments with infrastructure as code",
+              "statement": "As a DevOps engineer, I want dev, staging and production provisioned from Terraform in an EU region, so that environments are reproducible and meet data residency requirements.",
+              "story_points": 5,
+              "priority": "Highest",
+              "labels": [
+                "infrastructure",
+                "gdpr"
+              ],
+              "depends_on": [],
+              "acceptance_criteria": [
+                "GIVEN the Terraform code is merged to main WHEN terraform apply is run for dev, staging and prod THEN three isolated environments exist and an immediate terraform plan reports 0 changes",
+                "GIVEN the environments are deployed WHEN the cloud resource inventory is exported and checked by an automated script THEN 100% of data-bearing resources (database, object storage, backups) are in EU regions, the database is encrypted at rest with KMS-managed keys and TLS 1.2 or higher is enforced on all public endpoints"
+              ]
+            },
+            {
+              "key": "PLAT-2",
+              "title": "CI/CD pipeline with quality gates",
+              "statement": "As a Developer, I want an automated build, test and deploy pipeline, so that every change is verified and deployed consistently.",
+              "story_points": 3,
+              "priority": "Highest",
+              "labels": [
+                "devops"
+              ],
+              "depends_on": [
+                "PLAT-1"
+              ],
+              "acceptance_criteria": [
+                "GIVEN a pull request is opened against main WHEN the pipeline runs THEN lint, unit tests and container build execute, backend line coverage is at least 80%, and merge is blocked if any step fails",
+                "GIVEN a commit is merged to main WHEN the pipeline completes THEN the build is deployed to staging within 15 minutes and a smoke test on GET /health returns HTTP 200"
+              ]
+            },
+            {
+              "key": "PLAT-3",
+              "title": "PostgreSQL baseline schema with raw, canonical and reporting separation",
+              "statement": "As a Backend developer, I want versioned migrations that create separate schemas for raw, canonical and reporting data, so that reporting structurally cannot expose individual-level data.",
+              "story_points": 5,
+              "priority": "Highest",
+              "labels": [
+                "data",
+                "gdpr"
+              ],
+              "depends_on": [
+                "PLAT-1"
+              ],
+              "acceptance_criteria": [
+                "GIVEN an empty PostgreSQL database WHEN alembic upgrade head is executed and then each migration is downgraded by one step in a test run THEN all commands exit with code 0 and the tables accounts, sites, shipment_events, daily_site_metrics, predictions and audit_log exist after upgrade",
+                "GIVEN the migrated reporting schema WHEN an automated schema test scans all column names and comments against a deny-list (employee_id, staff_id, user_id, worker_name, badge_number) THEN 0 matches are found and the CI job fails if any are introduced"
+              ]
+            }
+          ]
+        },
+        {
+          "key": "SEC",
+          "name": "Access control and audit",
+          "objective": "Authenticated, role-restricted access and tamper-resistant audit logging.",
+          "story_points": 13,
+          "stories": [
+            {
+              "key": "SEC-1",
+              "title": "OIDC authentication and role-based access control",
+              "statement": "As a Operations administrator, I want users to sign in via SSO and receive permissions according to their role and site, so that staff only see data they are entitled to.",
+              "story_points": 8,
+              "priority": "Highest",
+              "labels": [
+                "security",
+                "rbac"
+              ],
+              "depends_on": [
+                "PLAT-2",
+                "PLAT-3"
+              ],
+              "acceptance_criteria": [
+                "GIVEN a request without a valid bearer token or with an expired token WHEN any /api/v1 endpoint other than /health is called THEN the API returns HTTP 401 and no data in the body",
+                "GIVEN a user with role warehouse_viewer assigned to site A WHEN they call GET /api/v1/admin/users or request metrics for site B THEN the API returns HTTP 403 in both cases",
+                "GIVEN roles warehouse_viewer, operations_analyst, admin and auditor are defined in a permission matrix WHEN the automated RBAC test suite runs every endpoint for every role THEN 100% of matrix cells (allowed or denied) match the documented matrix"
+              ]
+            },
+            {
+              "key": "SEC-2",
+              "title": "Append-only audit logging",
+              "statement": "As a Auditor, I want security-relevant actions recorded in a tamper-resistant log, so that access and changes to data can be evidenced for GDPR and financial reporting controls.",
+              "story_points": 5,
+              "priority": "High",
+              "labels": [
+                "security",
+                "audit",
+                "gdpr"
+              ],
+              "depends_on": [
+                "SEC-1"
+              ],
+              "acceptance_criteria": [
+                "GIVEN an authenticated user WHEN they log in, export a report, change a role, or trigger a data subject request THEN within 1 second a row is written to audit_log with UTC timestamp, pseudonymous actor ID, action, resource, outcome and request ID",
+                "GIVEN the application database role WHEN an UPDATE or DELETE statement is executed against audit_log THEN PostgreSQL returns a permission-denied error and the row is unchanged",
+                "GIVEN a user with role auditor WHEN they call GET /api/v1/audit-events with a date filter THEN only events in that range are returned, and a user without the auditor role receives HTTP 403"
+              ]
+            }
+          ]
+        }
+      ]
+    },
+    {
+      "id": "M2",
+      "name": "M2 - Salesforce and SAP Data Integration",
+      "objective": "Automated, monitored, reconciled ingestion of Salesforce account data and SAP shipment events into PostgreSQL. Demo: run both syncs against client sandboxes, show reconciliation report and a failure alert.",
+      "duration_weeks": 3,
+      "story_points": 34,
+      "epics": [
+        {
+          "key": "INT",
+          "name": "System integrations",
+          "objective": "Reliable, idempotent and observable data pipelines from Salesforce and SAP.",
+          "story_points": 34,
+          "stories": [
+            {
+              "key": "INT-5",
+              "title": "Canonical data model and field allow-list",
+              "statement": "As a Data owner at Nordwind, I want an approved mapping from Salesforce and SAP fields to the canonical model, so that only necessary data is stored and its meaning is agreed.",
+              "story_points": 5,
+              "priority": "Highest",
+              "labels": [
+                "data",
+                "gdpr"
+              ],
+              "depends_on": [
+                "PLAT-3"
+              ],
+              "acceptance_criteria": [
+                "GIVEN a mapping specification signed off by the client data owner WHEN the transformation runs on a sample of 500 Salesforce accounts and 1,000 SAP events THEN 100% of records are either mapped to the canonical schema or rejected with a stored reason code",
+                "GIVEN a source payload containing fields that are not on the approved allow-list WHEN the record is persisted THEN the non-allow-listed fields are absent from every database table, verified by an automated test"
+              ]
+            },
+            {
+              "key": "INT-1",
+              "title": "Salesforce account data synchronisation",
+              "statement": "As a Operations analyst, I want Salesforce account data synchronised into the platform every night, so that account-level aggregates are available without manual consolidation.",
+              "story_points": 8,
+              "priority": "Highest",
+              "labels": [
+                "integration",
+                "salesforce"
+              ],
+              "depends_on": [
+                "INT-5"
+              ],
+              "acceptance_criteria": [
+                "GIVEN valid OAuth connected-app credentials stored in the secrets manager WHEN the nightly sync runs at 02:00 CET against the Salesforce sandbox THEN all Account records modified since the last watermark are upserted and the run record shows a record count equal to the count returned by a direct Salesforce query",
+                "GIVEN Salesforce returns HTTP 503 or a rate-limit error WHEN the sync runs THEN it retries up to 5 times with exponential back-off, and if it still fails the watermark is not advanced and an alert is raised",
+                "GIVEN the sync has completed twice with unchanged source data WHEN row counts and checksums are compared between runs THEN they are identical (idempotent)"
+              ]
+            },
+            {
+              "key": "INT-2",
+              "title": "SAP shipment event ingestion",
+              "statement": "As a Operations analyst, I want SAP shipment events ingested near real time for all six distribution centres, so that operational metrics reflect current shipment activity.",
+              "story_points": 13,
+              "priority": "Highest",
+              "labels": [
+                "integration",
+                "sap"
+              ],
+              "depends_on": [
+                "INT-5"
+              ],
+              "acceptance_criteria": [
+                "GIVEN the SAP sandbox interface agreed in discovery (OData, or scheduled file extract as fallback) WHEN the ingestion job runs every 15 minutes THEN in a test of 1,000 events at least 95% appear in shipment_events within 20 minutes of source creation",
+                "GIVEN the same SAP event ID is delivered twice WHEN it is ingested THEN exactly one row exists for that event ID",
+                "GIVEN a malformed event that fails schema validation WHEN it is ingested THEN it is written to the dead-letter table with a reason code, and processing of the remaining events in the batch continues",
+                "GIVEN 12 months of historical events for six sites WHEN the backfill job is run THEN it completes within 4 hours and per-site row counts match the source extract"
+              ]
+            },
+            {
+              "key": "INT-3",
+              "title": "Source-to-platform reconciliation",
+              "statement": "As a Finance controller, I want automated reconciliation between source systems and the platform, so that monthly close figures can be trusted.",
+              "story_points": 5,
+              "priority": "High",
+              "labels": [
+                "integration",
+                "financial-reporting"
+              ],
+              "depends_on": [
+                "INT-1",
+                "INT-2"
+              ],
+              "acceptance_criteria": [
+                "GIVEN a closed calendar month WHEN the reconciliation job runs THEN per-site shipment counts in PostgreSQL match the SAP extract with 0 variance, or a report lists every variance by source record ID",
+                "GIVEN a variance is detected WHEN reconciliation completes THEN the month is flagged reconciled=false and any export for that month carries a visible 'unreconciled' marker"
+              ]
+            },
+            {
+              "key": "INT-4",
+              "title": "Integration monitoring and alerting",
+              "statement": "As a Support engineer, I want alerts and freshness indicators for each integration, so that failures are detected before they affect reporting.",
+              "story_points": 3,
+              "priority": "Medium",
+              "labels": [
+                "observability",
+                "integration"
+              ],
+              "depends_on": [
+                "INT-1",
+                "INT-2"
+              ],
+              "acceptance_criteria": [
+                "GIVEN an integration job fails WHEN the failure is recorded THEN an alert with job name, error summary and run ID is delivered to the configured email or Teams channel within 5 minutes",
+                "GIVEN the Grafana operations dashboard WHEN it is opened THEN it shows last successful sync timestamp, last run duration and dead-letter count per integration"
+              ]
+            }
+          ]
+        }
+      ]
+    },
+    {
+      "id": "M3",
+      "name": "M3 - Aggregate Metrics, Dashboard and Monthly Close",
+      "objective": "Staff can use the React dashboard to view aggregate-only operational metrics for their sites and run a reconciled monthly close report. Demo: end-to-end use by a warehouse viewer and an operations analyst, including small-cell suppression.",
+      "duration_weeks": 3,
+      "story_points": 42,
+      "epics": [
+        {
+          "key": "MET",
+          "name": "Aggregate metrics and monthly close",
+          "objective": "Compute and serve aggregate operational metrics that cannot identify individuals, and support the monthly close.",
+          "story_points": 21,
+          "stories": [
+            {
+              "key": "MET-1",
+              "title": "Aggregate operational metrics API",
+              "statement": "As a Operations analyst, I want an API serving aggregate metrics by site and period, so that dashboards and reports use one governed source of truth.",
+              "story_points": 8,
+              "priority": "Highest",
+              "labels": [
+                "backend",
+                "metrics"
+              ],
+              "depends_on": [
+                "INT-2",
+                "SEC-1"
+              ],
+              "acceptance_criteria": [
+                "GIVEN 12 months of loaded data for six sites WHEN GET /api/v1/metrics is called with site, from, to and granularity (day, week, month) parameters THEN the response validates against the published OpenAPI schema and includes shipments processed, on-time delivery rate and average dwell time",
+                "GIVEN a fixture dataset with hand-calculated expected values WHEN the metrics are computed THEN every returned value equals the expected value to 2 decimal places",
+                "GIVEN 50 concurrent users calling the endpoint for 10 minutes WHEN response times are measured THEN p95 latency is at most 800 ms"
+              ]
+            },
+            {
+              "key": "MET-2",
+              "title": "Small-cell suppression and no-individual-identification guard",
+              "statement": "As a Data protection officer, I want metrics suppressed where they could identify individual staff, so that the platform never identifies an individual employee, including at single-site level.",
+              "story_points": 5,
+              "priority": "Highest",
+              "labels": [
+                "gdpr",
+                "privacy",
+                "metrics"
+              ],
+              "depends_on": [
+                "MET-1"
+              ],
+              "acceptance_criteria": [
+                "GIVEN a metric cell derived from fewer than 5 distinct underlying records or staff (threshold configurable, default 5, to be confirmed by DPO) WHEN the API returns the cell THEN the value is null and suppressed=true is set",
+                "GIVEN a fixture where a suppressed site value could be derived by subtracting visible sites from a visible total WHEN the API response is generated THEN secondary suppression is applied so the suppressed value cannot be derived, verified by an automated test",
+                "GIVEN all API response schemas and export templates WHEN an automated scan checks field names and values for employee identifiers THEN 0 identifiers are found and CI fails if one is added"
+              ]
+            },
+            {
+              "key": "MET-3",
+              "title": "Monthly close report",
+              "statement": "As a Finance controller, I want a reconciled monthly close report generated from the platform, so that the close is faster than the current manual consolidation.",
+              "story_points": 8,
+              "priority": "High",
+              "labels": [
+                "financial-reporting",
+                "backend"
+              ],
+              "depends_on": [
+                "MET-2",
+                "INT-3",
+                "INT-1"
+              ],
+              "acceptance_criteria": [
+                "GIVEN a month with reconciled=true WHEN an operations analyst requests the monthly close report THEN the report is generated in under 60 seconds with shipment totals per site and account-level aggregates",
+                "GIVEN the baseline close duration measured in working days and signed off by the client before go-live WHEN each close is run on the platform THEN close_started_at and close_completed_at are recorded so the percentage reduction against the 40% target can be calculated",
+                "GIVEN a month with reconciled=false WHEN the report is requested THEN it is produced with a visible 'unreconciled' banner and the unreconciled variances are listed"
+              ]
+            }
+          ]
+        },
+        {
+          "key": "DASH",
+          "name": "React analytics dashboard",
+          "objective": "An accessible, bilingual dashboard for warehouse and operations staff.",
+          "story_points": 21,
+          "stories": [
+            {
+              "key": "DASH-1",
+              "title": "Application shell with SSO and role-based navigation",
+              "statement": "As a Warehouse staff member, I want to sign in once and see only the sections I am permitted to use, so that the tool is simple and secure.",
+              "story_points": 5,
+              "priority": "Highest",
+              "labels": [
+                "frontend",
+                "rbac"
+              ],
+              "depends_on": [
+                "SEC-1"
+              ],
+              "acceptance_criteria": [
+                "GIVEN a signed-in user with role warehouse_viewer WHEN the navigation renders THEN only the menu items permitted for that role are shown, and navigating directly to a forbidden URL shows a 403 page",
+                "GIVEN an access token that has expired WHEN the user performs any action THEN they are redirected to the login page within 5 seconds and no previously loaded data remains in browser storage"
+              ]
+            },
+            {
+              "key": "DASH-2",
+              "title": "Operational metrics dashboard",
+              "statement": "As a Operations staff member, I want charts of aggregate metrics with site and date filters, so that I have a shared view of operational performance.",
+              "story_points": 8,
+              "priority": "Highest",
+              "labels": [
+                "frontend",
+                "metrics"
+              ],
+              "depends_on": [
+                "DASH-1",
+                "MET-2"
+              ],
+              "acceptance_criteria": [
+                "GIVEN a warehouse_viewer assigned to one site WHEN they open the dashboard THEN only that site's metrics are displayed and no site selector for other sites is shown",
+                "GIVEN an operations_analyst WHEN they filter by any of the six sites and a date range of up to 12 months THEN charts update and the p95 time to render over a 10 Mbps connection is at most 3 seconds",
+                "GIVEN a metric returned with suppressed=true WHEN it is displayed THEN the UI shows the label 'Suppressed: fewer than 5 records' instead of a zero or blank"
+              ]
+            },
+            {
+              "key": "DASH-3",
+              "title": "Monthly close view and export",
+              "statement": "As a Finance controller, I want to view and export the monthly close report from the dashboard, so that I can complete the close without manual spreadsheet consolidation.",
+              "story_points": 5,
+              "priority": "High",
+              "labels": [
+                "frontend",
+                "financial-reporting"
+              ],
+              "depends_on": [
+                "DASH-1",
+                "MET-3",
+                "SEC-2"
+              ],
+              "acceptance_criteria": [
+                "GIVEN a generated monthly close report WHEN the user clicks Export THEN CSV and XLSX files are downloaded whose totals are identical to the on-screen totals",
+                "GIVEN any export action WHEN it completes THEN an audit_log entry is created with actor, report ID, format and timestamp"
+              ]
+            },
+            {
+              "key": "DASH-4",
+              "title": "Accessibility and German/English localisation",
+              "statement": "As a Warehouse staff member, I want the dashboard in German or English and usable with assistive technology, so that all 200 staff can adopt it.",
+              "story_points": 3,
+              "priority": "Medium",
+              "labels": [
+                "frontend",
+                "accessibility",
+                "i18n"
+              ],
+              "depends_on": [
+                "DASH-2"
+              ],
+              "acceptance_criteria": [
+                "GIVEN each dashboard page WHEN axe-core is run in CI THEN 0 critical or serious violations are reported",
+                "GIVEN the locale is switched to German WHEN all pages are rendered in an automated test THEN 100% of UI strings come from the translation catalogue and no missing-key warnings occur"
+              ]
+            }
+          ]
+        }
+      ]
+    },
+    {
+      "id": "M4",
+      "name": "M4 - GDPR and EU AI Act Compliance Controls",
+      "objective": "Documented and technically enforced GDPR processes plus an AI Act assessment, with transparency and human oversight for planning predictions. Demo: execute a DSAR export and erasure, run the retention purge, and walk through a prediction review.",
+      "duration_weeks": 2,
+      "story_points": 32,
+      "epics": [
+        {
+          "key": "GDPR",
+          "name": "GDPR compliance",
+          "objective": "Evidence-ready GDPR documentation and working data subject rights and retention mechanisms.",
+          "story_points": 19,
+          "stories": [
+            {
+              "key": "GDPR-1",
+              "title": "Records of processing activities (Art. 30)",
+              "statement": "As a Data protection officer, I want a complete register of processing activities, so that Nordwind can demonstrate accountability to a supervisory authority.",
+              "story_points": 3,
+              "priority": "High",
+              "labels": [
+                "gdpr",
+                "documentation"
+              ],
+              "depends_on": [
+                "INT-5"
+              ],
+              "acceptance_criteria": [
+                "GIVEN the platform's processing activities (Salesforce sync, SAP ingestion, audit logging, usage and adoption analytics, planning predictions) WHEN the register is reviewed THEN each activity has an entry with purpose, data categories, data subject categories, recipients, third-country transfers (or 'none'), retention period and security measures",
+                "GIVEN the register is complete WHEN it is submitted for approval THEN a versioned document is stored in the repository and approval by the named client DPO is recorded"
+              ]
+            },
+            {
+              "key": "GDPR-2",
+              "title": "Data subject access and erasure procedures",
+              "statement": "As a Data protection officer, I want documented procedures and tooling to fulfil access and erasure requests, so that data subject rights are met within the statutory one month.",
+              "story_points": 8,
+              "priority": "High",
+              "labels": [
+                "gdpr",
+                "backend"
+              ],
+              "depends_on": [
+                "SEC-2",
+                "INT-5"
+              ],
+              "acceptance_criteria": [
+                "GIVEN a verified access request for a data subject WHEN an admin triggers the export THEN a machine-readable JSON or CSV bundle of all personal data held about that subject is produced within 5 minutes and the action is audit-logged",
+                "GIVEN a verified erasure request with no legal retention obligation WHEN the erasure is executed THEN queries across all schemas for the subject return 0 identifying rows, audit_log retains only a pseudonymous reference, and backup expiry (maximum 35 days) is documented",
+                "GIVEN the procedure document WHEN it is reviewed THEN it defines the one-month response deadline, identity verification steps, owner role and escalation path"
+              ]
+            },
+            {
+              "key": "GDPR-3",
+              "title": "Retention schedule and automated purge",
+              "statement": "As a Data protection officer, I want a documented retention schedule enforced by an automated job, so that data is not kept longer than necessary.",
+              "story_points": 5,
+              "priority": "High",
+              "labels": [
+                "gdpr",
+                "backend"
+              ],
+              "depends_on": [
+                "GDPR-1"
+              ],
+              "acceptance_criteria": [
+                "GIVEN the retention schedule WHEN it is reviewed THEN every data category (accounts, shipment events, metrics, predictions, audit logs, usage events) has a retention period, rationale and deletion method",
+                "GIVEN a test fixture with one record 1 day past its retention date and one 1 day before WHEN the daily purge job runs THEN the expired record is deleted, the other is retained, and the run log records the number of deleted rows per table"
+              ]
+            },
+            {
+              "key": "GDPR-4",
+              "title": "Article 28 data processing agreement",
+              "statement": "As a Legal counsel for Nordwind, I want a data processing agreement meeting Art. 28 GDPR, so that the processor relationship is lawful before personal data is processed.",
+              "story_points": 3,
+              "priority": "High",
+              "labels": [
+                "gdpr",
+                "legal"
+              ],
+              "depends_on": [
+                "GDPR-1"
+              ],
+              "acceptance_criteria": [
+                "GIVEN the DPA draft WHEN it is checked against the Art. 28(3)(a)-(h) checklist THEN all 8 required elements are present and mapped to clause numbers",
+                "GIVEN the DPA draft WHEN it is issued for review THEN it includes a sub-processor list, a technical and organisational measures annex consistent with the NFRs, and its status 'ready for signature' is recorded after both legal teams have commented"
+              ]
+            }
+          ]
+        },
+        {
+          "key": "AI",
+          "name": "EU AI Act compliance for planning predictions",
+          "objective": "Classify the planning model and implement transparency and human oversight.",
+          "story_points": 13,
+          "stories": [
+            {
+              "key": "AI-1",
+              "title": "EU AI Act risk classification and obligations assessment",
+              "statement": "As a Compliance officer, I want a documented risk classification and obligations assessment of the planning model, so that Nordwind knows which AI Act obligations apply and can close gaps.",
+              "story_points": 5,
+              "priority": "High",
+              "labels": [
+                "ai-act",
+                "documentation"
+              ],
+              "depends_on": [
+                "GDPR-1"
+              ],
+              "acceptance_criteria": [
+                "GIVEN the planning prediction use case and its inputs and outputs WHEN the assessment is completed THEN it records a classification (prohibited, high-risk, limited or minimal risk) with written reasoning, including analysis against Annex III point 4 (employment and workers management)",
+                "GIVEN the assessment concludes high-risk WHEN it is reviewed THEN it contains a gap analysis against Articles 9-15 with an owner and due date for each gap, and a sign-off by the client's compliance lead is recorded",
+                "GIVEN the assessment WHEN it is reviewed THEN it documents transparency and human oversight measures and cross-references stories AI-2 and AI-3"
+              ]
+            },
+            {
+              "key": "AI-2",
+              "title": "Transparency labelling of planning predictions",
+              "statement": "As a Operations planner, I want predictions clearly identified as AI-generated with key metadata, so that I understand their nature and limits before relying on them.",
+              "story_points": 3,
+              "priority": "High",
+              "labels": [
+                "ai-act",
+                "frontend",
+                "backend"
+              ],
+              "depends_on": [
+                "AI-1",
+                "DASH-2"
+              ],
+              "acceptance_criteria": [
+                "GIVEN any planning prediction displayed in the dashboard WHEN it is rendered THEN it shows the label 'AI-generated prediction', model version, generated-at timestamp, prediction interval and a link to a plain-language description of the model's purpose and limitations",
+                "GIVEN any API response containing predictions WHEN a contract test validates it THEN the fields model_version, generated_at and prediction_interval are present in 100% of items"
+              ]
+            },
+            {
+              "key": "AI-3",
+              "title": "Human oversight workflow for predictions",
+              "statement": "As a Operations planner, I want to accept, modify or reject each prediction before it is used in a plan, so that a human remains accountable for planning decisions.",
+              "story_points": 5,
+              "priority": "High",
+              "labels": [
+                "ai-act",
+                "backend",
+                "frontend"
+              ],
+              "depends_on": [
+                "AI-2",
+                "SEC-2"
+              ],
+              "acceptance_criteria": [
+                "GIVEN a pending prediction WHEN a planner accepts, modifies or rejects it THEN the decision is stored with timestamp and role, and a modification or rejection requires a reason of at least 10 characters",
+                "GIVEN a prediction that has not been reviewed WHEN a planning export is requested THEN the prediction is excluded or marked 'unreviewed' and cannot appear as an approved figure",
+                "GIVEN the predictions table WHEN the automated schema test runs THEN it contains no individual-level keys (staff or employee identifiers), as predictions are aggregate only"
+              ]
+            }
+          ]
+        }
+      ]
+    },
+    {
+      "id": "M5",
+      "name": "M5 - Hardening, SLA, Adoption and Go-Live",
+      "objective": "A production-ready platform verified for performance, security and availability, with adoption measurement, contractual schedules and a completed rollout to all six distribution centres. Demo: UAT sign-off and live production go-live.",
+      "duration_weeks": 2,
+      "story_points": 29,
+      "epics": [
+        {
+          "key": "REL",
+          "name": "Release readiness and rollout",
+          "objective": "Verify non-functional targets, define service levels and roll out to users.",
+          "story_points": 29,
+          "stories": [
+            {
+              "key": "REL-1",
+              "title": "Performance and load testing",
+              "statement": "As a Product owner, I want evidence that the platform handles peak usage, so that all 200 staff can use it concurrently without degradation.",
+              "story_points": 5,
+              "priority": "High",
+              "labels": [
+                "performance",
+                "qa"
+              ],
+              "depends_on": [
+                "DASH-3",
+                "MET-3"
+              ],
+              "acceptance_criteria": [
+                "GIVEN staging loaded with 12 months of data WHEN a k6 test runs 100 concurrent users for 30 minutes THEN p95 API latency is at most 800 ms and the error rate is below 0.5%",
+                "GIVEN the nightly Salesforce sync and SAP ingestion running during the load test WHEN dashboard requests are measured THEN p95 latency is at most 1,000 ms"
+              ]
+            },
+            {
+              "key": "REL-2",
+              "title": "Security verification",
+              "statement": "As a Security officer, I want automated and manual security checks before go-live, so that known vulnerabilities are not released.",
+              "story_points": 3,
+              "priority": "High",
+              "labels": [
+                "security",
+                "qa"
+              ],
+              "depends_on": [
+                "DASH-3",
+                "GDPR-2"
+              ],
+              "acceptance_criteria": [
+                "GIVEN the staging environment WHEN an OWASP ZAP baseline scan and pip-audit/npm audit are run THEN 0 unresolved critical or high findings remain",
+                "GIVEN the repository and its full history WHEN gitleaks is run THEN 0 secrets are detected"
+              ]
+            },
+            {
+              "key": "REL-3",
+              "title": "Service level agreement and availability monitoring",
+              "statement": "As a Client sponsor, I want an SLA with a measured availability target, so that service levels are contractually defined and verifiable.",
+              "story_points": 5,
+              "priority": "High",
+              "labels": [
+                "sla",
+                "observability",
+                "legal"
+              ],
+              "depends_on": [
+                "INT-4"
+              ],
+              "acceptance_criteria": [
+                "GIVEN the 99.5% monthly availability target confirmed for this synthetic demonstration WHEN the SLA is drafted THEN it states the mandatory 99.5% target, the 60-second probe measurement method, the Clause 18.4 exclusions, support hours, incident response times and remedies including the service credits of EUR 500 per full 0.1 percentage point below target capped at EUR 3,000 per calendar month, and no figure is left blank or left to renewed confirmation",
+                "GIVEN a synthetic probe checking the application every 60 seconds WHEN 3 consecutive probes fail THEN an alert is sent within 5 minutes and the downtime is included in the monthly availability figure shown on the operations dashboard"
+              ]
+            },
+            {
+              "key": "REL-4",
+              "title": "Aggregate adoption measurement",
+              "statement": "As a Programme sponsor, I want adoption reported in aggregate against the 150-of-200 target, so that success can be measured without monitoring individuals.",
+              "story_points": 5,
+              "priority": "Medium",
+              "labels": [
+                "adoption",
+                "gdpr",
+                "employment-data"
+              ],
+              "depends_on": [
+                "MET-2",
+                "GDPR-1"
+              ],
+              "acceptance_criteria": [
+                "GIVEN usage events recorded as pseudonymous logins WHEN the adoption report is generated THEN it shows the monthly count of distinct active users (at least 1 login) per site and in total against the target of 150 of 200, with no user-level rows",
+                "GIVEN usage analytics are to be enabled in production WHEN the go-live checklist is completed THEN where co-determination law applies, a documented Works Council agreement or an applicable conciliation-committee decision is attached; where co-determination law does not apply, a documented and legally reviewed justification is attached; until the applicable confirmation is provided, usage analytics remain disabled in production; and the processing is listed in the ROPA"
+              ]
+            },
+            {
+              "key": "REL-5",
+              "title": "Contractual schedules for review by counsel",
+              "statement": "As a Client legal counsel, I want draft schedules for confidentiality, IP, warranty, liability, termination and governing law, so that the agreement is complete before go-live.",
+              "story_points": 3,
+              "priority": "Medium",
+              "labels": [
+                "legal",
+                "documentation"
+              ],
+              "depends_on": [
+                "GDPR-4"
+              ],
+              "acceptance_criteria": [
+                "GIVEN the list of contractual deliverables WHEN the pack is compiled THEN it contains a separate clause or schedule for each of confidentiality, IP assignment, warranty, limitation of liability, termination rights and governing law",
+                "GIVEN the liability caps and governing law addressed in this revision WHEN the pack is issued THEN Schedule 5 shows commercial confirmation status confirmed by synthetic owner, legal review status pending and signature eligibility blocked until mandatory conditions met; German law and the courts of Berlin are shown as confirmed demo parameters subject to mandatory law and qualified legal review; and the pack is marked as requiring review by qualified counsel"
+              ]
+            },
+            {
+              "key": "REL-6",
+              "title": "UAT, training and production rollout to six distribution centres",
+              "statement": "As a Programme sponsor, I want verified acceptance and trained users at every site, so that the platform goes live and reaches the adoption target.",
+              "story_points": 8,
+              "priority": "Highest",
+              "labels": [
+                "uat",
+                "rollout"
+              ],
+              "depends_on": [
+                "REL-1",
+                "REL-2",
+                "REL-3",
+                "REL-4",
+                "AI-3",
+                "DASH-4"
+              ],
+              "acceptance_criteria": [
+                "GIVEN a UAT script of at least 30 test cases mapped to the stories WHEN client users at all six distribution centres execute it THEN 100% of Highest and High priority cases pass and 0 Severity 1 or 2 defects are open",
+                "GIVEN one training session is scheduled per distribution centre WHEN all six have been delivered THEN attendance is recorded per site in aggregate and a quick-start guide in German and English is published",
+                "GIVEN the production deployment WHEN the go-live runbook is executed THEN a rollback rehearsal on staging has been completed within 30 minutes and the production smoke test passes"
+              ]
+            }
+          ]
+        }
+      ]
+    }
+  ],
+  "non_functional_requirements": [
+    "GDPR: all personal data hosted and backed up only in EU regions; encryption at rest (AES-256 via KMS) and in transit (TLS 1.2 or higher); data minimisation enforced through a field allow-list.",
+    "GDPR: reporting is limited to aggregate operational metrics; no report, API or export may identify an individual employee; small-cell suppression with a default threshold of 5 applies to every aggregate.",
+    "Employment data: usage and adoption analytics use pseudonymous identifiers, are reported only in aggregate, and remain disabled in production until a documented Works Council agreement or an applicable conciliation-committee decision, or a documented and legally reviewed justification that co-determination does not apply, is in place.",
+    "EU AI Act: planning predictions carry transparency metadata (model version, timestamp, interval) and require human review before use in plans; the risk classification is documented and re-assessed if the model or its use changes.",
+    "Financial reporting: monthly close figures are reconciled to source systems with 0 unexplained variance, and all exports are audit-logged and reproducible for a given period.",
+    "Security: RBAC with least privilege, SSO via OIDC, secrets in a managed secrets store, and 0 unresolved critical or high vulnerabilities at release.",
+    "Auditability: append-only audit log for authentication, exports, role changes and data subject requests, retained according to the approved retention schedule.",
+    "Availability: monthly availability is a confirmed mandatory 99.5% target for this synthetic demonstration, measured by 60-second synthetic probes with the Clause 18.4 exclusions; the target is not preliminary and requires no renewed confirmation; RPO of 15 minutes or less (point-in-time recovery) and RTO of 4 hours or less.",
+    "Performance: p95 API latency of 800 ms or less at 100 concurrent users; dashboard p95 render time of 3 seconds or less for 12 months of data.",
+    "Accessibility and localisation: WCAG 2.1 AA with 0 critical or serious axe-core violations; German and English UI.",
+    "Maintainability: backend line coverage of at least 80%, OpenAPI contract published, infrastructure fully defined as code."
+  ],
+  "definition_of_done": [
+    "All acceptance criteria of the story pass in an automated test or are verified in a documented manual test with evidence attached.",
+    "Code is peer-reviewed, merged to main through CI with all quality gates green, and deployed to staging.",
+    "No new critical or high security findings; the schema deny-list and no-identifier scans pass.",
+    "Relevant documentation (API docs, runbooks, compliance artefacts) is updated and versioned in the repository.",
+    "Audit logging is in place for any new security-relevant action."
+  ],
+  "estimated_total_points": 163,
+  "estimated_duration_weeks": 12,
+  "change_summary": [
+    "Definition of Done: removed the mandatory product-owner acceptance item from technical story-completion criteria and moved product-owner acceptance to milestone business acceptance under Clause 6; the five objective technical criteria remain mandatory.",
+    "REL-3: confirmed the 99.5% monthly availability target as mandatory for this synthetic demonstration, removed preliminary/renewed-confirmation wording and recorded the confirmed service credits.",
+    "Non-functional requirements: availability changed from a proposed/pending target to the confirmed mandatory 99.5% monthly target.",
+    "Solution overview: the only remaining open input is the AI Act risk classification; the liability caps, availability target and service credits are confirmed for the synthetic demonstration with legal review of the caps pending."
+  ]
+}
```

## Revision 6 → Revision 7

### Clauses

| Clause | Change |
|---|---|
| 1 | changed |
| 2 | changed |
| 3 | changed |
| 4 | changed |
| 5 | changed |
| 6 | changed |
| 7 | unchanged |
| 8 | unchanged |
| 9 | unchanged |
| 10 | changed |
| 11 | unchanged |
| 12 | unchanged |
| 13 | unchanged |
| 14 | unchanged |
| 15 | unchanged |
| 16 | unchanged |
| 17 | unchanged |
| 18 | changed |
| 19 | unchanged |
| 20 | unchanged |
| 21 | changed |
| 22 | unchanged |
| 23 | changed |
| 24 | unchanged |

Changed clauses: 1, 2, 3, 4, 5, 6, 10, 18, 21, 23

### Clause 1

```diff
--- Revision 6 clause 1
+++ Revision 7 clause 1
@@ -4,7 +4,7 @@
 
 1.3 'Business Day' means Monday to Friday, excluding public holidays in the State of Berlin.
 
-1.4 'Blueprint' means the Technical Blueprint attached as Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.1, SHA-256 7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae. It defines Milestones M1 to M5, the epics and stories identified by their story keys (for example PLAT-1 and SEC-2), the story points, dependencies, Acceptance Criteria, non-functional requirements and the Definition of Done. Any change to Schedule 6 requires a new revision under Clause 8 and invalidates any prior approval of the changed Blueprint version; it does not take effect by silently updating this SOW.
+1.4 'Blueprint' means the Technical Blueprint attached as Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb. It defines Milestones M1 to M5, the epics and stories identified by their story keys (for example PLAT-1 and SEC-2), the story points, dependencies, Acceptance Criteria, non-functional requirements and the Definition of Done. Any change to Schedule 6 requires a new revision under Clause 8 and invalidates any prior approval of the changed Blueprint version; it does not take effect by silently updating this SOW.
 
 1.5 'Acceptance Criteria' means, for each story, the given/when/then criteria stated in the Blueprint, together with all applicable requirements of the Blueprint's Definition of Done.
 
```

### Clause 2

```diff
--- Revision 6 clause 2
+++ Revision 7 clause 2
@@ -22,8 +22,8 @@
 (d) operation and support of the platform after the Warranty Period in Clause 21; and
 (e) remediation of EU AI Act gaps beyond the controls in stories AI-2 and AI-3. Such remediation is subject to Clause 8.
 
-2.3 Precedence. Clause 2.1 is a high-level scope summary. Omission of an individual activity from that summary shall not exclude an obligation expressly included in the Blueprint attached as Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.1, SHA-256 7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae. The detailed Blueprint requirements shall prevail over omissions in the high-level scope summary. Any direct contradiction with an express contractual exclusion shall be escalated for written resolution before the affected work proceeds. Any change to the Blueprint is a Change Request under Clause 8 and creates a new revision; it does not apply silently.
+2.3 Precedence. Clause 2.1 is a high-level scope summary. Omission of an individual activity from that summary shall not exclude an obligation expressly included in the Blueprint attached as Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb. The detailed Blueprint requirements shall prevail over omissions in the high-level scope summary. Any direct contradiction with an express contractual exclusion shall be escalated for written resolution before the affected work proceeds. Any change to the Blueprint is a Change Request under Clause 8 and creates a new revision; it does not apply silently.
 
 2.4 Change Orders. A paid Change Order under Clause 8 is required only for genuinely additional or changed requirements outside the agreed baseline scope. Correction of defects, completion of agreed deliverables and remediation of failures against existing acceptance criteria shall not constitute additional chargeable work. Any Change Order affecting price, scope, the Blueprint or delivery dates requires prior written approval by authorised representatives of both parties.
 
-2.5 Price coverage. The agreed fixed contract price in Clause 7.1 covers the complete delivery scope defined by this Clause 2, the Blueprint attached as Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.1, SHA-256 7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae, all M1–M5 milestones, associated epics and stories, acceptance criteria, non-functional requirements and the Definition of Done. This includes all expressly agreed training, documentation, testing, integration, deployment and handover activities, including the six distribution-centre training sessions and the bilingual user guide required by REL-6.
+2.5 Price coverage. The agreed fixed contract price in Clause 7.1 covers the complete delivery scope defined by this Clause 2, the Blueprint attached as Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb, all M1–M5 milestones, associated epics and stories, acceptance criteria, non-functional requirements and the Definition of Done. This includes all expressly agreed training, documentation, testing, integration, deployment and handover activities, including the six distribution-centre training sessions and the bilingual user guide required by REL-6.
```

### Clause 3

```diff
--- Revision 6 clause 3
+++ Revision 7 clause 3
@@ -1,4 +1,4 @@
-3.1 Milestone schedule. The Vendor shall deliver the milestones below, which match the Blueprint attached as Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.1, SHA-256 7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae, exactly. All milestone periods are relative to the Effective Date; no calendar milestone date is fixed by this revision except through the Effective Date.
+3.1 Milestone schedule. The Vendor shall deliver the milestones below, which match the Blueprint attached as Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb, exactly. All milestone periods are relative to the Effective Date; no calendar milestone date is fixed by this revision except through the Effective Date.
 
 (a) M1 Foundation, Security and Audit Baseline. Duration 2 weeks; planned completion end of Week 2. Stories: PLAT-1, PLAT-2, PLAT-3, SEC-1 and SEC-2.
 
@@ -10,14 +10,19 @@
 
 (e) M5 Hardening, SLA, Adoption and Go-Live. Duration 2 weeks; planned completion end of Week 12. Stories: REL-1, REL-2, REL-3, REL-4, REL-5 and REL-6.
 
-3.2 Completion and acceptance. Completion and acceptance are separate events. A milestone is complete when the Vendor has delivered the required work, including all mandatory milestone deliverables, and demonstrated conformity with all Acceptance Criteria of the relevant stories and all applicable requirements of the Definition of Done in the Blueprint attached as Schedule 6 — Technical Blueprint (identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.1, SHA-256 7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae). Acceptance is the subsequent Customer decision or the outcome of the applicable deemed acceptance procedure under Clause 6. M5 additionally requires the agreed Go-Live condition.
+3.2 Completion, demonstration and acceptance. Completion and acceptance are separate events. The following events are distinct:
+(a) technical story readiness: a story is technically ready when all of the story's Acceptance Criteria and all requirements of the Definition of Done in the Blueprint attached as Schedule 6 — Technical Blueprint (identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb) have been met and evidenced;
+(b) milestone completion: a milestone is complete when the Vendor has delivered the required work, including all mandatory milestone deliverables, and all stories in the milestone are technically ready; milestone completion does not require the Customer's product-owner acceptance, Customer acceptance or any payment decision;
+(c) demonstration: after milestone completion the Vendor issues the Milestone Completion Notice and demonstrates the completed milestone under Clause 6.1; the demonstration does not itself establish milestone business acceptance or payment entitlement;
+(d) milestone business acceptance: the Customer's milestone acceptance decision, or the outcome of the applicable deemed acceptance procedure under Clause 6, is the separate business acceptance event. The product-owner's acceptance of the stories demonstrated is part of that milestone business acceptance and is not a condition of technical story readiness or milestone completion; and
+(e) entitlement to payment: acceptance of the milestone under Clause 6, whether actual or deemed, entitles the Vendor to the corresponding milestone payment. Technical completion, demonstration or use alone does not entitle the Vendor to payment. M5 additionally requires the agreed Go-Live condition.
 
 3.3 Excluded measurements. No delivery milestone and no payment within the 12-week delivery window is conditional on any of the following:
 (a) achieving the 40% monthly close reduction;
 (b) achieving adoption by 150 of 200 staff; or
 (c) any availability figure measured after the Go-Live Date.
 
-Only achievement of the targets and results in paragraphs (a) to (c) is excluded; they are not M1–M5 Acceptance Criteria and must not be used as a condition of Completion or Acceptance. All other Acceptance Criteria of the M3 and M5 stories and the Definition of Done remain fully applicable, including the following capabilities, verified on test data:
+Only achievement of the targets and results in paragraphs (a) to (c) is excluded; they are not M1–M5 Acceptance Criteria and must not be used as a condition of Completion or Acceptance. The 99.5% monthly availability target is a mandatory service level for this synthetic demonstration; the post-launch actual availability result is not an M5 acceptance condition and is measured separately for service credits under Clause 18. All other Acceptance Criteria of the M3 and M5 stories and the Definition of Done remain fully applicable, including the following capabilities, verified on test data:
 (i) the platform records close_started_at and close_completed_at (story MET-3); and
 (ii) the platform generates the aggregate adoption report (story REL-4).
 
```

### Clause 4

```diff
--- Revision 6 clause 4
+++ Revision 7 clause 4
@@ -15,8 +15,10 @@
 4.5 Long-stop and unavailable metrics. The long-stop is the 20th Business Day following the end of the Measurement Month. If close_completed_at has not been recorded by that date, the Vendor shall submit the Success Measurement Report within the following 5 Business Days using all available reliable data. Whether the report is delivered under Clause 4.3 or Clause 4.5, for each unavailable or unmeasurable metric, including adoption, the report shall identify the actual documented cause, supporting evidence, responsible party, remediation action and expected resolution date. Causes shall be classified as Customer dependency, Vendor failure, shared responsibility, external dependency or unresolved cause. Missing information shall never automatically be attributed to the Customer.
 
 4.6 Payment basis.
-(a) Where the report is delivered under Clause 4.3 or Clause 4.5, the related payment is released on delivery of a compliant report, subject to paragraphs (b) to (e). Missing adoption data does not automatically extend the reporting deadline, establish Customer responsibility or release payment where Vendor failure prevented measurement.
+(a) Where the report is delivered under Clause 4.3 or Clause 4.5, the related payment is released on delivery of a compliant report, subject to paragraphs (b) to (f). Missing adoption data does not automatically extend the reporting deadline, establish Customer responsibility or release payment where Vendor failure prevented measurement.
 (b) Where measurement is prevented solely by a documented Customer dependency and the Vendor has fulfilled its obligations, delivery of a compliant report releases the EUR 6,000 report payment.
 (c) Where Vendor failure prevents measurement, the affected payment remains pending until the Vendor remedies the failure and submits a compliant report, at no additional cost to the Customer.
-(d) Shared, external or disputed causes shall be escalated for documented resolution by the Steering Committee. Any undisputed amount remains payable under the agreed payment terms.
+(d) Shared, external or disputed causes. The undisputed part of the affected payment remains payable under the agreed payment terms and shall be paid on time; a dispute about the remainder does not suspend it. Either party may escalate the disputed part in writing to the Steering Committee. The Steering Committee shall review the disputed part within 5 Business Days of the written escalation. If the Steering Committee does not reach agreement within 10 Business Days after the written escalation (or such longer period as the parties agree in writing), either party may refer the disputed part to an independent expert. If the parties do not agree on the expert within 5 Business Days after the referral notice, the expert is appointed on the written request of either party by the President of the Chamber of Commerce and Industry for Berlin (Industrie- und Handelskammer zu Berlin); if that appointment is unavailable, the appointment is made under the appointment procedure of the German Arbitration Institute (Deutsche Institution für Schiedsgerichtsbarkeit, DIS) for a sole expert. The expert shall be independent of both parties, shall determine the disputed part within 10 Business Days after appointment, and shall allocate it on the basis of the documented performance, the documented causes of data unavailability and the responsibility of each party. The expert's determination is final and binding except for manifest error. Each party bears its own costs and the expert's costs are shared equally unless the expert determines otherwise. Pending determination, the disputed part remains withheld without prejudice, and no payment of the disputed part, and in particular no payment of 100% of it, occurs automatically merely because no decision is reached. The allocated amount is payable within 5 Business Days after the determination. This paragraph does not alter paragraphs (b) and (c).
 (e) Payment shall not depend on achieving the 40% monthly-close improvement or adoption by 150 of 200 staff. These remain business success targets.
+
+(f) No double payment. The Success Measurement Report payment under this Clause is the same EUR 6,000 report payment as the amount addressed in Clause 23.3(c). Payment under either provision discharges the other to the extent of the amount paid. No amount is payable for a Vendor obligation that was not performed, and the total payable for the Success Measurement Report shall never exceed EUR 6,000. Where a partial report is delivered, Clause 23.3(c) applies.
```

### Clause 5

```diff
--- Revision 6 clause 5
+++ Revision 7 clause 5
@@ -20,10 +20,8 @@
 
 (g) By end of Week 10, all of the following:
 (i) the signed baseline close duration;
-(ii) written confirmation of the availability target. If no confirmation is received, 99.5% applies;
-(iii) the Customer DPO's approval decision on the records of processing register; and
-(iv) the Customer Compliance Lead's sign-off decision on the AI Act assessment; and
-(v) written confirmation of the service-credit terms in Clause 18.8 and Schedule 4. If no confirmation is received, those service-credit terms do not take effect.
+(ii) the Customer DPO's approval decision on the records of processing register; and
+(iii) the Customer Compliance Lead's sign-off decision on the AI Act assessment.
 
 (h) By end of Week 11: the applicable Works Council agreement, an applicable conciliation-committee decision, or a documented and legally reviewed justification that co-determination law does not apply under Clause 13.5. Until that confirmation is provided, usage analytics remain disabled in production.
 
@@ -35,4 +33,4 @@
 
 Clause 3.4 applies to any late dependency.
 
-The Customer approvals in paragraph (g) are real Customer decisions. No synthetic record, milestone acceptance or deemed acceptance simulates them.
+The Customer approvals in paragraph (g) are real Customer decisions. No synthetic record, milestone acceptance or deemed acceptance simulates them. The 99.5% monthly availability target in Clause 18.2 and the service-credit terms in Clause 18.8 are confirmed for this synthetic demonstration and require no separate or renewed Customer confirmation.
```

### Clause 6

```diff
--- Revision 6 clause 6
+++ Revision 7 clause 6
@@ -1,11 +1,11 @@
-6.1 Completion notice. On completing a milestone, the Vendor Delivery Lead shall issue a written Milestone Completion Notice to the Customer Project Sponsor against the Acceptance Criteria and Definition of Done in Schedule 6 — Technical Blueprint (identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.1, SHA-256 7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae). The notice shall attach:
+6.1 Completion notice. On completing a milestone, the Vendor Delivery Lead shall issue a written Milestone Completion Notice to the Customer Project Sponsor against the Acceptance Criteria and Definition of Done in Schedule 6 — Technical Blueprint (identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb). The notice shall attach:
 (a) CI test results;
 (b) the evidence required by all applicable Definition of Done requirements; and
 (c) a map of each Acceptance Criterion and each applicable Definition of Done requirement to its evidence.
 
-The milestone demo shall be held within 3 Business Days of the notice.
+The milestone demo shall be held within 3 Business Days of the notice. The demo is a separate event and does not by itself establish milestone business acceptance or payment entitlement.
 
-6.2 Customer decision. Acceptance shall be assessed separately for each milestone against its agreed acceptance criteria and required deliverables. All mandatory milestone deliverables must have been supplied, all Acceptance Criteria of the relevant stories must have been met, and all applicable Definition of Done requirements must have been met before the milestone can be accepted. The 10-Business-Day review period commences only after a valid Milestone Completion Notice, delivery of the required evidence and a reasonable opportunity to inspect the completed work. Within that review period, the Customer Project Sponsor or another authorised Customer representative shall issue either:
+6.2 Customer decision. Acceptance shall be assessed separately for each milestone against its agreed acceptance criteria and required deliverables. All mandatory milestone deliverables must have been supplied, all Acceptance Criteria of the relevant stories must have been met, and all applicable Definition of Done requirements must have been met before the milestone can be accepted. The 10-Business-Day review period commences only after a valid Milestone Completion Notice, delivery of the required evidence, the milestone demonstration and a reasonable opportunity to inspect the completed work. The product-owner's acceptance of the stories is exercised as part of the Customer's milestone business acceptance decision under this Clause 6; it is not a condition of technical story readiness or milestone completion. Within that review period, the Customer Project Sponsor or another authorised Customer representative shall issue either:
 (a) a written acceptance; or
 (b) a written rejection that lists each failed Acceptance Criterion by story key, with reproducible evidence.
 
@@ -18,7 +18,7 @@
 (b) the Customer then has a cure period of 5 Business Days to accept or reject; and
 (c) if the Customer does not respond within that cure period, the milestone is deemed accepted on the next Business Day.
 
-Satisfaction of all Acceptance Criteria of the relevant stories, all applicable Definition of Done requirements and delivery of all mandatory milestone deliverables are prerequisites for both explicit and deemed acceptance of each milestone. Silence, an offered demonstration, partial delivery or operational use alone shall not establish deemed acceptance where any mandatory criterion remains unsatisfied. All applicable mandatory statutory provisions remain unaffected. Deemed acceptance does not replace any mandatory regulatory, data-protection or other approval required by law.
+Satisfaction of all Acceptance Criteria of the relevant stories, all applicable Definition of Done requirements and delivery of all mandatory milestone deliverables are prerequisites for both explicit and deemed acceptance of each milestone. Silence, an offered demonstration, partial delivery or operational use alone shall not establish deemed acceptance where any mandatory criterion remains unsatisfied. Silence cannot cure an unmet Acceptance Criterion, an unmet Definition of Done requirement or a missing mandatory legal or regulatory approval. All applicable mandatory statutory provisions remain unaffected. Deemed acceptance does not replace any mandatory regulatory, data-protection or other approval required by law.
 
 6.5 No acceptance by use. Testing, pilot deployment, partial operational use or business use of an individual deliverable shall not, by itself, constitute acceptance of the entire milestone or trigger the corresponding milestone payment. Acceptance does not affect the Customer's remedies for defects not disclosed at the time of acceptance.
 
@@ -31,4 +31,4 @@
 
 6.8 Exceptions. Any exception to an agreed Acceptance Criterion or applicable Definition of Done requirement requires a prior written change of the requirement by authorised representatives of both parties under Clause 8. It cannot override a mandatory legal or regulatory requirement. A minor observation recorded under Clause 6.2 is not an exception to a mandatory criterion.
 
-6.9 Story-level Definition of Done decisions. Where the Definition of Done requires product-owner acceptance of a story, that story-level decision is recorded by the Customer's product owner or another authorised Customer representative at the milestone demo or within the same 10-Business-Day review period under Clause 6.2. If the Customer records neither acceptance nor rejection of the story within that period, the Vendor may issue the same Reminder Notice under Clause 6.4(a), and the 5-Business-Day cure period and silence rule in Clause 6.4(b)-(c) apply to that story-level decision. Silence at the end of that procedure is treated as story-level acceptance for that Definition of Done item, but does not waive any other mandatory criterion and does not replace any mandatory regulatory approval. A story-level decision under this Clause does not by itself establish milestone completion or milestone deemed acceptance; Clause 3.2 and Clause 6.4 still require all mandatory milestone deliverables and all other applicable criteria. A story-level acceptance is not a separate payment trigger; payment remains milestone-based. A dispute about a story-level decision follows Clauses 6.3 and 6.7.
+6.9 Product-owner acceptance as business acceptance. The product-owner's acceptance decision on the stories in a milestone is part of the Customer's milestone business acceptance under this Clause 6. It is not a condition of technical story readiness or milestone completion under Clause 3.2 and is not a separate payment trigger. If the product owner records neither acceptance nor rejection of the stories within the Clause 6.2 review period, the Reminder Notice, 5-Business-Day cure period and deemed acceptance rule in Clause 6.4 apply to the milestone as a whole, but only if all mandatory deliverables, all Acceptance Criteria and all objective technical Definition of Done requirements have been met. Silence cannot cure an unmet Acceptance Criterion, an unmet Definition of Done requirement or a missing mandatory legal or regulatory approval. A story-level acceptance or rejection is not a separate milestone acceptance; milestone business acceptance remains a single milestone-level decision under this Clause 6.
```

### Clause 10

```diff
--- Revision 6 clause 10
+++ Revision 7 clause 10
@@ -20,7 +20,12 @@
 
 (g) at the end of the services, at the Customer's choice, return or delete all Personal Data within 30 days. Where the Customer chooses return, the Vendor shall delete any existing copies after return; where the Customer chooses deletion, the Vendor shall delete all copies. In both cases deletion is subject only to retention required by Union or Member State law, and the Vendor shall certify the deletion in writing; and
 
-(h) make available all information necessary to demonstrate compliance with Article 28. The Vendor shall also allow audits by the Customer or its mandated auditor on 10 Business Days' notice, once per year and additionally after any personal data breach.
+(h) make available all information necessary to demonstrate compliance with Article 28. The Vendor shall allow audits by the Customer or its mandated auditor:
+(i) once per calendar year on at least 10 Business Days' written notice;
+(ii) additionally, where reasonably necessary, where there are indications of non-compliance with this SOW or Article 28 GDPR, after any personal-data incident or personal data breach, or to verify the Vendor's Article 28 GDPR obligations;
+(iii) at the request of a competent supervisory authority; and
+(iv) the 10-Business-Day notice period does not prevent or delay an urgent audit required by a competent supervisory authority, by mandatory law, or to contain or investigate a personal-data incident; in such a case notice shall be given as soon as practicable and may be shortened or dispensed with to the extent required.
+Audits shall be conducted during Business Days with reasonable notice, shall not unreasonably interfere with the services, and the Vendor shall cooperate and provide the requested information and access. This paragraph does not limit any audit or information right required by law.
 
 10.3 Sub-processors. No sub-processor is authorised for the processing of Customer Personal Data at the project start. Until the Customer gives prior written permission for a named sub-processor, all sandbox processing shall use synthetic data only and no Customer Personal Data shall be disclosed to any sub-processor. Any sub-processor that will process Customer Personal Data requires the Customer's prior written approval. Before approval, the Vendor shall provide the sub-processor's legal name, location, processing purposes, data categories and authority. The Vendor shall impose on each sub-processor obligations equivalent to those in this Clause and Article 28 GDPR, including confidentiality, security, assistance, deletion and audit obligations. The Vendor shall give 30 days' written notice of any intended change to an approved sub-processor, during which the Customer may object. The Vendor remains liable for its sub-processors' acts and omissions.
 
```

### Clause 18

```diff
--- Revision 6 clause 18
+++ Revision 7 clause 18
@@ -1,6 +1,6 @@
 18.1 Period of application. This Clause applies from the Go-Live Date until the end of the Warranty Period in Clause 21.
 
-18.2 Availability target. The monthly availability target is 99.5%, or the figure the Customer confirms under Clause 5(g)(ii). If no different figure is confirmed, 99.5% applies.
+18.2 Availability target. The agreed SLA is a 99.5% monthly availability target. It is mandatory for this synthetic demonstration, is confirmed, is not preliminary and requires no separate or renewed Customer confirmation.
 
 18.3 Measurement.
 (a) Availability is measured by synthetic probes every 60 seconds.
@@ -22,4 +22,4 @@
 
 18.7 Recovery objectives. The recovery point objective is 15 minutes or less. The recovery time objective is 4 hours or less.
 
-18.8 Service credits. For each full 0.1 percentage point by which availability falls below the target, the Vendor shall credit EUR 500, up to a maximum of EUR 3,000 per month. Service credits are the sole financial remedy for an availability shortfall. They do not affect Clause 23. The service-credit terms in this Clause and Schedule 4 become binding only once the Customer confirms them in writing under Clause 5(g)(v). If they are not confirmed, no service credit accrues and no service credit is deemed agreed by silence.
+18.8 Service credits. For each full 0.1 percentage point by which the measured monthly availability falls below the agreed 99.5% target, the Vendor shall credit EUR 500, up to a maximum of EUR 3,000 per calendar month. Only downtime not excluded under Clause 18.4 counts. Service credits are calculated automatically from the monthly availability figure measured under Clause 18.3; no Customer claim or separate confirmation is required. The number of full 0.1 percentage points is determined from the measured shortfall, disregarding any part below 0.1 percentage point. For a partial calendar month, availability is calculated over the minutes in the applicable part of that month and the same formula and monthly cap apply; no extrapolation to a full month is used. Service credits are the sole financial remedy for an availability shortfall and do not affect the Customer's termination rights under Clause 23 or any other right or remedy for breach.
```

### Clause 21

```diff
--- Revision 6 clause 21
+++ Revision 7 clause 21
@@ -14,4 +14,4 @@
 
 21.5 Statutory rights and limitation periods. The 90-day Warranty Period is a contractual period and is not presented as automatically shortening any statutory right or limitation period. Statutory rights and mandatory limitation periods remain unaffected to the extent mandatory law provides. The interaction between this Clause and statutory rights and limitation periods remains subject to qualified legal review; legal review status: pending. This synthetic demonstration is not legal advice.
 
-21.6 Commercial warranty-support terms. The existing severity-based fix times and support hours and response times remain as confirmed commercial terms for this synthetic demonstration. The availability target is 99.5% unless the Customer confirms a different figure under Clause 5(g)(ii); the service-credit amounts require written Customer confirmation under Clause 5(g)(v) and do not take effect until confirmed. No legal review is simulated.
+21.6 Commercial warranty-support terms. The existing severity-based fix times and support hours and response times remain as confirmed commercial terms for this synthetic demonstration. The availability target is 99.5% monthly and the service credits in Clause 18.8 are confirmed for this synthetic demonstration; neither is preliminary and neither requires a separate or renewed Customer confirmation. No legal review is simulated.
```

### Clause 23

```diff
--- Revision 6 clause 23
+++ Revision 7 clause 23
@@ -9,7 +9,12 @@
 
 23.3 Termination for convenience. The Customer may terminate for convenience on 15 Business Days' written notice. The Customer shall then pay:
 (a) all milestones accepted before termination; and
-(b) for the milestone in progress, a pro-rata amount calculated as story points completed and meeting their Acceptance Criteria, divided by the total story points of that milestone, multiplied by that milestone's fee. The story points for that milestone are those recorded in Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.1, SHA-256 7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae; that version is fixed for this SOW and any Blueprint change requires a new revision under Clause 8.
+(b) for the milestone in progress, a pro-rata amount calculated as story points completed and meeting their Acceptance Criteria, divided by the total story points of that milestone, multiplied by that milestone's fee. The story points for that milestone are those recorded in Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb; that version is fixed for this SOW and any Blueprint change requires a new revision under Clause 8.
+
+(c) Where the Customer terminates for convenience under this Clause 23.3 and the termination is not caused by a Vendor breach, and the Success Measurement Report under Clause 4 has been delivered or is in progress, the Customer shall pay for the report work:
+(i) EUR 6,000 for a fully prepared, delivered and compliant Success Measurement Report, subject to Clause 4.6; or
+(ii) where the report is partially completed, the sum of the objectively completed and delivered components, each valued at EUR 1,500: data preparation and validation (25%); monthly-close performance analysis (25%); adoption metrics analysis (25%); and final report preparation and delivery (25%).
+A component is payable only if it was objectively completed and delivered. Unavailable metrics follow the documentation and allocation rules in Clauses 4.5 and 4.6. No double payment applies: amounts paid for the same report under Clause 4 or any other provision reduce the amount payable under this paragraph (c), the total payable for the Success Measurement Report shall never exceed EUR 6,000, and nothing is payable for Vendor obligations not performed. Payment under this paragraph (c) does not limit any other payment due under paragraphs (a) and (b) for other work.
 
 23.4 Unlawful processing. Where processing becomes unlawful, Clauses 10.5, 11.5, 13.6 and 15.5 apply immediately. If the affected processing cannot lawfully resume within 30 days, either party may terminate the affected part of the services by written notice.
 
```

### Structured fields and metadata

| Field | Change |
|---|---|
| acceptance_process | changed |
| assumptions_and_dependencies | changed |
| blueprint_id | unchanged |
| blueprint_sha256 | changed |
| blueprint_version | changed |
| change_control | unchanged |
| client_name | unchanged |
| compliance_notes | changed |
| data_protection | changed |
| effective_date | unchanged |
| effective_date_basis | unchanged |
| executive_summary | changed |
| generated_at | unchanged |
| governing_law | unchanged |
| intellectual_property | unchanged |
| jurisdiction | unchanged |
| payment_schedule | changed |
| planned_project_start_date | unchanged |
| retrieved_evidence_ids | unchanged |
| revision | changed |
| schedule_basis | unchanged |
| termination | changed |
| title | unchanged |
| total_value_usd | unchanged |
| vendor_name | unchanged |

### Field `acceptance_process`

```diff
--- Revision 6 acceptance_process
+++ Revision 7 acceptance_process
@@ -1,12 +1,12 @@
-1. Notice. The Vendor Delivery Lead issues a Milestone Completion Notice with evidence mapped to each Acceptance Criterion and each applicable Definition of Done requirement in Schedule 6 — Technical Blueprint (identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.1, SHA-256 7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae).
+1. Notice. The Vendor Delivery Lead issues a Milestone Completion Notice with evidence mapped to each Acceptance Criterion and each applicable Definition of Done requirement in Schedule 6 — Technical Blueprint (identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb). The notice confirms milestone completion; it is not a Customer acceptance decision.
 
-2. Demo. The milestone demo is held within 3 Business Days of the notice.
+2. Demo. The milestone demo is held within 3 Business Days of the notice. The demo is a separate event and does not itself establish milestone business acceptance or payment entitlement.
 
-3. Decision. Acceptance is assessed separately for each milestone. All mandatory milestone deliverables must be supplied, all Acceptance Criteria of the relevant stories met, and all applicable Definition of Done requirements met before acceptance. Within 10 Business Days, starting only after a valid notice, delivery of the required evidence and a reasonable opportunity to inspect, the Customer Project Sponsor either accepts in writing, or rejects in writing listing each failed Acceptance Criterion or Definition of Done requirement by story key. Minor observations that are not non-conformities with a mandatory criterion may be recorded for later correction only when all mandatory criteria are met; they do not prevent acceptance. Any exception to an agreed Acceptance Criterion requires a prior written change of the requirement by authorised representatives under Clause 8 and cannot override a mandatory legal or regulatory requirement. Where the Definition of Done requires product-owner acceptance of a story, that story-level decision is exercised within the same demo and 10-Business-Day review period; if no story-level decision is recorded, Clause 6.9 applies the same Reminder Notice and 5-Business-Day cure procedure. It does not create a separate payment trigger or replace any mandatory regulatory approval.
+3. Decision. Acceptance is assessed separately for each milestone. All mandatory milestone deliverables must be supplied, all Acceptance Criteria of the relevant stories met, and all applicable Definition of Done requirements met before acceptance. Within 10 Business Days, starting only after a valid notice, delivery of the required evidence, the milestone demonstration and a reasonable opportunity to inspect, the Customer Project Sponsor either accepts in writing, or rejects in writing listing each failed Acceptance Criterion or Definition of Done requirement by story key. The product-owner's acceptance of the stories is part of this milestone business acceptance decision, not a technical story-readiness or completion criterion. Minor observations that are not non-conformities with a mandatory criterion may be recorded for later correction only when all mandatory criteria are met; they do not prevent acceptance. Any exception to an agreed Acceptance Criterion requires a prior written change of the requirement by authorised representatives under Clause 8 and cannot override a mandatory legal or regulatory requirement.
 
 4. Remediation. The Vendor fixes rejected items and resubmits within 10 Business Days.
 
-5. Non-response. If the Customer gives no decision within 10 Business Days, the Vendor issues a written Reminder Notice. The Customer then has a 5 Business Day cure period. If it still does not respond, the milestone is deemed accepted on the next Business Day. Deemed acceptance requires a completed milestone, all mandatory deliverables supplied, all Acceptance Criteria of the relevant stories and all applicable Definition of Done requirements met, and the previously agreed notice procedure followed. Silence, an offered demonstration, partial delivery or operational use alone does not establish it. Mandatory statutory provisions remain unaffected, and deemed acceptance does not replace any mandatory regulatory approval.
+5. Non-response. If the Customer gives no decision within 10 Business Days, the Vendor issues a written Reminder Notice. The Customer then has a 5 Business Day cure period. If it still does not respond, the milestone is deemed accepted on the next Business Day. Deemed acceptance requires a completed milestone, all mandatory deliverables supplied, all Acceptance Criteria of the relevant stories, all applicable Definition of Done requirements met, the milestone demonstration held and the previously agreed notice procedure followed. Silence cannot cure an unmet technical criterion or a missing mandatory legal or regulatory approval. Mandatory statutory provisions remain unaffected, and deemed acceptance does not replace any mandatory regulatory approval.
 
 6. No acceptance by use. Testing, pilot deployment, partial operational use or business use of an individual deliverable does not, by itself, constitute acceptance of the entire milestone or trigger its payment. Remedies for undisclosed defects are preserved.
 
@@ -14,4 +14,4 @@
 
 8. Escalation. A third rejection of the same milestone escalates to the Steering Committee.
 
-9. Success targets. The 40% close-time and 150-of-200 adoption targets are measured separately after go-live (Clause 4). They are never M1–M5 acceptance criteria.
+9. Success targets. The 40% close-time and 150-of-200 adoption targets are measured separately after go-live (Clause 4). They are never M1–M5 acceptance criteria. The post-launch actual availability result is not an M5 acceptance condition.
```

### Field `assumptions_and_dependencies`

```diff
--- Revision 6 assumptions_and_dependencies
+++ Revision 7 assumptions_and_dependencies
@@ -5,11 +5,11 @@
   "Cloud infrastructure consumption charges for AWS eu-central-1, or an approved Azure EU region, are assumed to be outside the fixed price and payable by the Customer directly. The Customer must confirm this.",
   "The Customer provides Salesforce and SAP access, as stated in the scope. All other dates for Customer dependencies are listed in Clause 5.",
   "Team size is not specified. The Blueprint plans for about 5 to 6 engineers plus part-time compliance and legal support. This is a planning assumption, not a staffing commitment.",
-  "The availability target is 99.5% unless the Customer confirms a different figure under Clause 5(g)(ii). The service-credit terms require written Customer confirmation under Clause 5(g)(v) and do not take effect until confirmed.",
+  "The availability target is 99.5% monthly and is mandatory for this synthetic demonstration. The service-credit terms are confirmed and calculated automatically under Clause 18.8. Neither is preliminary and neither requires a separate or renewed Customer confirmation.",
   "The small-cell suppression threshold defaults to 5 until the Customer DPO confirms it.",
   "The SAP interface (OData or scheduled file extract) will be decided by the end of Week 3.",
   "Planning predictions come from the Customer's existing planning model. No model development is in scope.",
-  "The 90-day contractual Warranty Period and the existing severity-based fix times and commercial warranty-support terms are confirmed for this synthetic demonstration. The 90-day period is not presented as automatically shortening statutory rights or limitation periods; legal review of the statutory interaction remains pending. The availability target and service-credit amounts remain subject to the separate Customer confirmations stated in Clause 5(g) and Schedule 4. Operation of the platform after the Warranty Period requires a separate agreement.",
+  "The 90-day contractual Warranty Period and the existing severity-based fix times and commercial warranty-support terms are confirmed for this synthetic demonstration. The 90-day period is not presented as automatically shortening statutory rights or limitation periods; legal review of the statutory interaction remains pending. The 99.5% availability target and the service credits are confirmed for this synthetic demonstration under Clause 18 and Schedule 4; no separate or renewed Customer confirmation is required. Operation of the platform after the Warranty Period requires a separate agreement.",
   "The Effective Date is the date of the last signature, and week numbering runs from that date. No Effective Date is assigned before signature; a planned project start date, if recorded, is separate and does not set the Effective Date.",
-  "The Technical Blueprint is attached in full as Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.1, SHA-256 7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae; any further Blueprint change requires a new revision."
+  "The Technical Blueprint is attached in full as Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb; any further Blueprint change requires a new revision."
 ]
```

### Field `blueprint_sha256`

```diff
--- Revision 6 blueprint_sha256
+++ Revision 7 blueprint_sha256
@@ -1 +1 @@
-7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae
+e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb
```

### Field `blueprint_version`

```diff
--- Revision 6 blueprint_version
+++ Revision 7 blueprint_version
@@ -1 +1 @@
-1.1
+1.2
```

### Field `compliance_notes`

```diff
--- Revision 6 compliance_notes
+++ Revision 7 compliance_notes
@@ -4,12 +4,12 @@
   "EU AI Act flag: addressed in Clause 15. Clause 15 cites 259c8c06b6f5. The approved corpus also contains available EU AI Act passages. They are available for the Clause 15 assessment; they do not all support every statement in Clause 15 and are not all cited by it. The risk classification remains undetermined until story AI-1 is complete. The German works-council source BetrVG § 87 is cited in Clause 13.5 for LG-4; the Customer-specific agreement, conciliation-committee decision or legally reviewed non-applicability justification remains a Customer gate (LG-4 open).",
   "Financial reporting flag: addressed in Clause 16 and confirmed for this synthetic demonstration as Customer/Blueprint requirements linked to stories INT-3, MET-3, DASH-3 and SEC-2 and the financial-reporting non-functional requirement in Schedule 6 — Technical Blueprint. No HGB or other normative origin is attributed: HGB §§ 238 and 257 were checked and concern a merchant's bookkeeping and record-retention duties, not the platform's monthly reconciliation, variance reporting, audit trail or export reproducibility. Clause 16 has no citation. The Customer remains responsible for accounting judgements and financial statements.",
   "EVIDENCE GAP for Clauses 3 (Delivery Milestones), 4 (Post-Go-Live Success Measurement) and 5 (Customer Dependencies): these clauses are uncited. Their terms derive from the scope and the Blueprint. No contractual passage on milestone or dependency mechanics was retrieved.",
-  "EVIDENCE GAP for Clause 6 (Acceptance): Clause 6 cites fd9b26a56d42, which covers acceptance testing, deemed acceptance and warranty periods. The cited passage uses a 30-day acceptance-testing period; Clause 6's 10-Business-Day review and 5-Business-Day reminder periods remain drafting terms. The Phase 5.11 acceptance alignment (all mandatory deliverables, all Acceptance Criteria of the relevant stories and all applicable Definition of Done requirements) is a contractual alignment to the Blueprint, not a claim of statutory support.",
+  "EVIDENCE GAP for Clause 6 (Acceptance): Clause 6 cites fd9b26a56d42, which covers acceptance testing, deemed acceptance and warranty periods. The Phase 5.12A alignment (A1) separates technical story readiness, milestone completion, demonstration, milestone business acceptance and payment entitlement. Product-owner acceptance is part of milestone business acceptance and is not a technical story-readiness or completion criterion; all objective technical Definition of Done requirements and all Acceptance Criteria remain mandatory. The 10-Business-Day review, 5-Business-Day reminder and deemed acceptance procedure remain drafting terms; silence cannot cure an unmet technical criterion or a missing mandatory legal or regulatory approval. The Blueprint v1.2 Definition of Done change is a contractual alignment to the Blueprint, not a claim of statutory support. No additional citation is asserted.",
   "EVIDENCE GAP for Clause 8 (Change Control): only the requirement to reassess the controller and processor allocation is supported (f90ad9d10ecc). The Change Request and Change Order procedure is uncited.",
   "EVIDENCE GAP for Clause 9 (Governance, Roles and Access Control): only the role-based access control element is supported (881f0c3b186b). The Steering Committee and break-glass terms are uncited.",
   "EVIDENCE GAP for Clause 14 (GDPR Documentation): Clause 14 cites 881f0c3b186b, 7f7fa2b892b1, 44eac8566c68, 05e36d25a557, 6e5c7f490885, a2d166a95eac, 49e22972b02c. The one-month response deadline and the two-month extension for complex requests with notice to the data subject are supported by 44eac8566c68. The records of processing register under Article 30 and the retention schedule have no supporting passage; EVIDENCE GAP remains for those elements. The procedure requires any data subject request received directly by the Vendor to be forwarded to the Customer without undue delay, and qualifies erasure to preserve records that Union or Member State law requires the Vendor to retain. These are drafting terms aligned with story GDPR-2 and the processor evidence. The Customer DPO's written approval of the register and retention schedule remains a deliverable gate; no Customer approval is simulated.",
-  "EVIDENCE GAP for Clause 18 (Service Levels): Clause 18 cites 884cdc7eefd9, 352286f16377. 884cdc7eefd9 covers service levels, measurement and service credits; 352286f16377 covers service-credit application and the sole-financial-remedy wording. The 99.5% availability target applies by default under Clause 18.2 until the Customer confirms a different figure under Clause 5(g)(ii). The response times, exclusions and support hours are confirmed commercial warranty-support terms for this synthetic demonstration; the service-credit amounts require written Customer confirmation under Clause 5(g)(v) and do not take effect until then. No service credit is deemed agreed by silence.",
-  "EVIDENCE GAP for Clause 21 (Warranty): BGB §§ 434, 437, 634 and 634a were checked. The 90-day contractual Warranty Period, severity-specific fix times and exclusions are confirmed commercial terms for this synthetic demonstration; the 90-day period is not presented as automatically shortening statutory rights or limitation periods. Their interaction with statutory rights and limitation periods remains subject to qualified legal review (status: pending). Schedule 4 distinguishes the confirmed warranty-support terms from the 99.5% availability default and the service-credit terms that require Customer confirmation. No warranty citation was added; the gap remains explicit.",
+  "EVIDENCE GAP for Clause 18 (Service Levels): Clause 18 cites 884cdc7eefd9, 352286f16377. 884cdc7eefd9 covers service levels, measurement and service credits; 352286f16377 covers service-credit application and the sole-financial-remedy wording. The 99.5% monthly availability target is confirmed as a mandatory service level for this synthetic demonstration under Clause 18.2; it is not preliminary and no renewed or separate Customer confirmation is required. The service credits are confirmed and calculated automatically at EUR 500 per full 0.1 percentage point below the target, capped at EUR 3,000 per calendar month, with the Clause 18.4 exclusions applied; no separate confirmation is required. The response times, exclusions and support hours remain confirmed commercial terms. No new citation is asserted.",
+  "EVIDENCE GAP for Clause 21 (Warranty): BGB §§ 434, 437, 634 and 634a were checked. The 90-day contractual Warranty Period, severity-specific fix times and exclusions are confirmed commercial terms for this synthetic demonstration; the 90-day period is not presented as automatically shortening statutory rights or limitation periods. Their interaction with statutory rights and limitation periods remains subject to qualified legal review (status: pending). Schedule 4 now states the confirmed mandatory 99.5% availability target and confirmed automatic service credits; the earlier default/pending-confirmation wording has been removed. No warranty citation was added; the gap remains explicit.",
   "Governing-law basis (Clause 24): Clause 24 cites 765e0c89b465 (Rome I Article 3 freedom of choice). For this synthetic demonstration, German law and the Berlin courts are confirmed as demo parameters by the synthetic owner, subject to mandatory law. Legal review of applicability (including Article 3(3)-(4) mandatory-law questions) remains pending; no Customer confirmation is simulated and this is not legal advice.",
   "Liability parameters (Clause 22 and Schedule 5): the caps remain the existing amounts — EUR 120,000 general, EUR 240,000 for data protection and transfers, and EUR 240,000 for confidentiality and IP — with the existing responsibility allocation, combined-incident rule, no-double-recovery rule and unlimited-liability carve-outs unchanged. Commercial confirmation status: confirmed by synthetic owner for this synthetic demonstration only. Legal review status: pending. Signature eligibility: blocked until mandatory conditions are met. This closes the commercial-parameter uncertainty for the demo only; it does not confirm legal applicability or replace qualified legal review. The figures replace the evidence-based 12-month-fees cap in e352c88b55d7 as a departure.",
   "Departure from evidence on IP (Clause 20): the licence-back in d4921d32aebd clause 8.3 is deliberately excluded. Allowing the Vendor to reuse the deliverables would conflict with the processor role analysed in f90ad9d10ecc.",
@@ -17,6 +17,10 @@
   "Data protection timing: M2 sandbox processing precedes delivery of the DPA under story GDPR-4 in M4. Clause 10.3 authorises no sub-processor at the project start and requires synthetic data only until the Customer gives prior written permission. The Article 28 terms are binding from the Effective Date; the full DPA must be signed before production Personal Data is ingested. Customer DPO and Compliance Lead approvals are not simulated.",
   "Unlawful processing or transfers stop immediately, with no grace window. Notification to the Customer DPO is immediate and in any event within 24 hours as a maximum, never permission to delay. Processing resumes only after the unlawfulness is removed and an applicable documented instruction is received. See Clauses 10.5, 11.5, 13.6 and 15.5.",
   "Deemed acceptance under Clause 6 releases payment only and does not replace mandatory regulatory approvals. It applies only after all mandatory milestone deliverables, all Acceptance Criteria of the relevant stories and all applicable Definition of Done requirements are met and the agreed notice procedure has been followed. It never substitutes for the regulatory approvals of the Customer DPO, the Customer Compliance Lead or the Customer Legal Counsel.",
-  "Technical Blueprint (Schedule 6): attached in full as Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.1, SHA-256 7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae. The Phase 5.10 baseline version 1.0 (SHA-256 e456fe3bc03d8830156e1df0f9c29433f69f233b5b76b93ad283a4a7b91818b2) was approved as the baseline specification and amended only for the owner-decision synchronisation of REL-4 and REL-5 and the employment-data non-functional requirement. Story points, durations, dependencies and the Definition of Done are unchanged. Any further Blueprint change requires a new revision and invalidates prior approval of the changed Blueprint version.",
-  "Effective Date and schedule: the Effective Date is the date of the last signature. No date is assigned at generation, import or planned project start. Milestone periods are relative weeks from the Effective Date; a date change requires a new revision and does not silently alter the approved schedule."
+  "Technical Blueprint (Schedule 6): attached in full as Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb. Version history is preserved: version 1.0 (SHA-256 e456fe3bc03d8830156e1df0f9c29433f69f233b5b76b93ad283a4a7b91818b2) and version 1.1 (SHA-256 7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae) remain recorded; version 1.2 applies to this Revision 7 candidate and is not accepted until the revision is accepted. Version 1.2 changes only the Definition of Done (removing the mandatory product-owner acceptance item from technical story-completion criteria and moving product-owner acceptance to milestone business acceptance), the REL-3 acceptance criteria and the availability/service-credit non-functional requirement, and the recorded version and change history. Story count (30), story points (163), milestones, dependencies, duration (12 weeks) and commercial parameters are unchanged. Any further Blueprint change requires a new revision and invalidates prior approval of the changed version.",
+  "Effective Date and schedule: the Effective Date is the date of the last signature. No date is assigned at generation, import or planned project start. Milestone periods are relative weeks from the Effective Date; a date change requires a new revision and does not silently alter the approved schedule.",
+  "Clause 4.6(d) — shared, external and disputed causes: the undisputed part remains payable on time; written escalation to the Steering Committee; review within 5 Business Days; absent agreement, an independent expert; predefined appointment mechanism (the President of the Chamber of Commerce and Industry for Berlin, with the DIS sole-expert appointment procedure as fallback); expert determination within 10 Business Days after appointment on the basis of documented performance, documented causes of data unavailability and party responsibility; the disputed part remains withheld pending determination and no payment of 100% occurs automatically merely because no decision is reached. This is a contractual drafting allocation; no new legal citation is asserted.",
+  "Clause 23.3(c) — Success Measurement Report on Customer termination without Vendor breach: a fully prepared, delivered and compliant report is EUR 6,000 (subject to Clause 4.6); a partially completed report pays objectively completed and delivered components, each EUR 1,500: data preparation and validation (25%), monthly-close performance analysis (25%), adoption metrics analysis (25%) and final report preparation and delivery (25%); unavailable metrics follow Clauses 4.5 and 4.6; no double payment, no payment for unperformed obligations and total never above EUR 6,000. This is the same report fee as the payment schedule, not an additional fee; overall contract value EUR 120,000 unchanged. No new legal citation is asserted.",
+  "Clause 10.2(h) — audit rights: the ordinary annual audit on at least 10 Business Days' written notice is retained; additional reasonably necessary audits are allowed where there are indications of non-compliance, after any personal-data incident or personal data breach, to verify Article 28 GDPR obligations, or at the request of a competent supervisory authority; the standard notice period does not prevent or delay an urgent mandatory audit. No new legal citation is asserted.",
+  "Legal confirmations (A7): LG-1 sub-processor authorisation, LG-2 AI Act risk classification and production approval, LG-3 legal applicability of the liability caps, LG-4 Works Council agreement, conciliation-committee decision or legally reviewed non-applicability justification, qualified legal review and the actual Customer DPO confirmations remain separate conditions. No legal confirmation, approval or DPO decision is simulated by Revision 7, its schedules or its owner decisions. Signature eligibility remains blocked until mandatory conditions are met."
 ]
```

### Field `data_protection`

```diff
--- Revision 6 data_protection
+++ Revision 7 data_protection
@@ -2,7 +2,7 @@
 
 2. Instructions and security. Processing takes place only on documented instructions. Article 32 measures apply: AES-256 encryption at rest, TLS 1.2 or higher, pseudonymisation and role-based access control.
 
-3. Sub-processors and audits. No sub-processor is authorised for Customer Personal Data processing at the project start; any sub-processor requires the Customer's prior written approval and obligations equivalent to Clause 10 and Article 28 GDPR. Until that permission, sandbox processing uses synthetic data only. No sub-processor names or authorities are asserted. The Customer has audit rights.
+3. Sub-processors and audits. No sub-processor is authorised for Customer Personal Data processing at the project start; any sub-processor requires the Customer's prior written approval and obligations equivalent to Clause 10 and Article 28 GDPR. Until that permission, sandbox processing uses synthetic data only. No sub-processor names or authorities are asserted. The Customer has audit rights under Clause 10.2(h): an ordinary annual audit on at least 10 Business Days' written notice, and additional reasonably necessary audits where there are indications of non-compliance, after any personal-data incident or personal data breach, to verify Article 28 GDPR obligations, or at the request of a competent supervisory authority. The notice period does not prevent or delay an urgent mandatory audit.
 
 4. Hosting and transfers. Hosting is EU-only. Any third-country transfer requires Customer instruction, SCCs under Decision (EU) 2021/914 and a documented transfer impact assessment.
 
```

### Field `executive_summary`

```diff
--- Revision 6 executive_summary
+++ Revision 7 executive_summary
@@ -6,4 +6,4 @@
 
 GDPR artefacts are delivered as tested features: a records of processing register, an Article 28 DPA, access and erasure procedures, and a retention schedule with automated purge. An EU AI Act assessment adds transparency labelling and human oversight for planning predictions, which are consumed from the Customer's existing planning model.
 
-Delivery runs over 12 weeks in five milestones (M1 to M5) that match the technical blueprint, for a fixed price of EUR 120,000. The close-time and adoption measurements can only be taken after go-live. They are therefore separated into a later Success Measurement Report. Achieving those targets is not a condition of any delivery milestone or payment. The Technical Blueprint is attached in full as Schedule 6 — Technical Blueprint (identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.1). The Effective Date is the date of the last signature; no Effective Date is assigned before signature.
+Delivery runs over 12 weeks in five milestones (M1 to M5) that match the technical blueprint, for a fixed price of EUR 120,000. The close-time and adoption measurements can only be taken after go-live. They are therefore separated into a later Success Measurement Report. Achieving those targets is not a condition of any delivery milestone or payment. The Technical Blueprint is attached in full as Schedule 6 — Technical Blueprint (identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2). The Effective Date is the date of the last signature; no Effective Date is assigned before signature.
```

### Field `payment_schedule`

```diff
--- Revision 6 payment_schedule
+++ Revision 7 payment_schedule
@@ -3,36 +3,36 @@
     "amount_usd": null,
     "name": "M1 Foundation, Security and Audit Baseline (EUR 18,000)",
     "percentage": 15.0,
-    "trigger": "Acceptance of M1 under Clause 6, whether actual or deemed, with all mandatory milestone deliverables supplied, all Acceptance Criteria of the relevant stories met and all applicable Definition of Done requirements met. Partial or operational use alone does not trigger payment. Planned for the end of Week 2. Stories PLAT-1 to PLAT-3, SEC-1 and SEC-2 meet their Acceptance Criteria."
+    "trigger": "Acceptance of M1 under Clause 6, whether actual or deemed, is the milestone business acceptance event. Payment requires all mandatory milestone deliverables supplied, all Acceptance Criteria of the relevant stories met, all applicable Definition of Done requirements met and the milestone demonstration held. Technical completion or demonstration alone does not trigger payment. The product-owner's story acceptance is part of this business acceptance event. Partial or operational use alone does not trigger payment. Planned for the end of Week 2. Stories PLAT-1 to PLAT-3, SEC-1 and SEC-2 meet their Acceptance Criteria."
   },
   {
     "amount_usd": null,
     "name": "M2 Salesforce and SAP Data Integration (EUR 24,000)",
     "percentage": 20.0,
-    "trigger": "Acceptance of M2 under Clause 6, whether actual or deemed, with all mandatory milestone deliverables supplied, all Acceptance Criteria of the relevant stories met and all applicable Definition of Done requirements met. Partial or operational use alone does not trigger payment. Planned for the end of Week 5. Stories INT-1 to INT-5 meet their Acceptance Criteria against the Customer sandboxes."
+    "trigger": "Acceptance of M2 under Clause 6, whether actual or deemed, is the milestone business acceptance event. Payment requires all mandatory milestone deliverables supplied, all Acceptance Criteria of the relevant stories met, all applicable Definition of Done requirements met and the milestone demonstration held. Technical completion or demonstration alone does not trigger payment. The product-owner's story acceptance is part of this business acceptance event. Partial or operational use alone does not trigger payment. Planned for the end of Week 5. Stories INT-1 to INT-5 meet their Acceptance Criteria against the Customer sandboxes."
   },
   {
     "amount_usd": null,
     "name": "M3 Aggregate Metrics, Dashboard and Monthly Close (EUR 30,000)",
     "percentage": 25.0,
-    "trigger": "Acceptance of M3 under Clause 6, whether actual or deemed, with all mandatory milestone deliverables supplied, all Acceptance Criteria of the relevant stories met and all applicable Definition of Done requirements met. Partial or operational use alone does not trigger payment. Planned for the end of Week 8. Stories MET-1 to MET-3 and DASH-1 to DASH-4 meet their Acceptance Criteria."
+    "trigger": "Acceptance of M3 under Clause 6, whether actual or deemed, is the milestone business acceptance event. Payment requires all mandatory milestone deliverables supplied, all Acceptance Criteria of the relevant stories met, all applicable Definition of Done requirements met and the milestone demonstration held. Technical completion or demonstration alone does not trigger payment. The product-owner's story acceptance is part of this business acceptance event. Partial or operational use alone does not trigger payment. Planned for the end of Week 8. Stories MET-1 to MET-3 and DASH-1 to DASH-4 meet their Acceptance Criteria."
   },
   {
     "amount_usd": null,
     "name": "M4 GDPR and EU AI Act Compliance Controls (EUR 18,000)",
     "percentage": 15.0,
-    "trigger": "Acceptance of M4 under Clause 6, whether actual or deemed, with all mandatory milestone deliverables supplied, all Acceptance Criteria of the relevant stories met and all applicable Definition of Done requirements met. Partial or operational use alone does not trigger payment. Planned for the end of Week 10. Stories GDPR-1 to GDPR-4 and AI-1 to AI-3 meet their Acceptance Criteria."
+    "trigger": "Acceptance of M4 under Clause 6, whether actual or deemed, is the milestone business acceptance event. Payment requires all mandatory milestone deliverables supplied, all Acceptance Criteria of the relevant stories met, all applicable Definition of Done requirements met and the milestone demonstration held. Technical completion or demonstration alone does not trigger payment. The product-owner's story acceptance is part of this business acceptance event. Partial or operational use alone does not trigger payment. Planned for the end of Week 10. Stories GDPR-1 to GDPR-4 and AI-1 to AI-3 meet their Acceptance Criteria."
   },
   {
     "amount_usd": null,
     "name": "M5 Hardening, SLA, Adoption and Go-Live (EUR 24,000)",
     "percentage": 20.0,
-    "trigger": "Acceptance of M5 under Clause 6, whether actual or deemed, with all mandatory milestone deliverables supplied, all Acceptance Criteria of the relevant stories met and all applicable Definition of Done requirements met (partial or operational use alone does not trigger payment), and occurrence of the Go-Live Date. Planned for the end of Week 12. Stories REL-1 to REL-6 meet their Acceptance Criteria. This trigger excludes achievement of the adoption, close-time and post-go-live availability results."
+    "trigger": "Acceptance of M5 under Clause 6, whether actual or deemed, is the milestone business acceptance event. Payment requires all mandatory milestone deliverables supplied, all Acceptance Criteria of the relevant stories met, all applicable Definition of Done requirements met, the milestone demonstration held and occurrence of the Go-Live Date. Technical completion or demonstration alone does not trigger payment. The product-owner's story acceptance is part of this business acceptance event. Partial or operational use alone does not trigger payment. Planned for the end of Week 12. Stories REL-1 to REL-6 meet their Acceptance Criteria. This trigger excludes achievement of the adoption, close-time and post-go-live availability results."
   },
   {
     "amount_usd": null,
     "name": "Post-Go-Live Success Measurement Report (EUR 6,000)",
     "percentage": 5.0,
-    "trigger": "Delivery of the Success Measurement Report under Clause 4, due within 5 Business Days after close_completed_at is recorded for the Measurement Month (including where one or more adoption metrics are unavailable), or within 5 Business Days after the 20-Business-Day long-stop in Clause 4.5 where close_completed_at has not been recorded. Payment follows Clause 4.6: a documented Customer dependency may release the report payment; Vendor failure keeps the affected payment pending; shared, external or disputed causes are escalated for documented resolution; payment is not conditional on achieving the 40% or 150-of-200 targets."
+    "trigger": "Delivery of the Success Measurement Report under Clause 4, due within 5 Business Days after close_completed_at is recorded for the Measurement Month (including where one or more adoption metrics are unavailable), or within 5 Business Days after the 20-Business-Day long-stop in Clause 4.5 where close_completed_at has not been recorded. Payment follows Clause 4.6: a documented Customer dependency may release the report payment; Vendor failure keeps the affected payment pending; for shared, external or disputed causes the undisputed part is paid on time, the Steering Committee reviews within 5 Business Days of written escalation and, absent agreement, an independent expert determines the disputed part within 10 Business Days after appointment under the predefined appointment mechanism; no payment of 100% of a disputed amount occurs automatically merely because no decision is reached; payment is not conditional on achieving the 40% or 150-of-200 targets. The report payment is the same EUR 6,000 amount as Clause 23.3(c); no double payment and the total for the report never exceeds EUR 6,000."
   }
 ]
```

### Field `revision`

```diff
--- Revision 6 revision
+++ Revision 7 revision
@@ -1 +1 @@
-5
+6
```

### Field `termination`

```diff
--- Revision 6 termination
+++ Revision 7 termination
@@ -6,7 +6,7 @@
 
 4. Prior escalation. A material breach is escalated to the Steering Committee, which meets within 3 Business Days, before a termination notice is issued.
 
-5. Convenience. The Customer may terminate on 15 Business Days' notice. It pays for accepted milestones, plus a pro-rata fee for the milestone in progress based on completed story points and their Acceptance Criteria, using the story points in Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.1, SHA-256 7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae.
+5. Convenience. The Customer may terminate on 15 Business Days' notice. It pays for accepted milestones, plus a pro-rata fee for the milestone in progress based on completed story points and their Acceptance Criteria, using the story points in Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb. On such a termination, where the Success Measurement Report under Clause 4 has been delivered or is in progress and the termination is not caused by a Vendor breach, Clause 23.3(c) applies: EUR 6,000 for a fully prepared, delivered and compliant report, or the objectively completed and delivered components at EUR 1,500 each as listed in Clause 23.3(c); no double payment, no payment for unperformed obligations and total never above EUR 6,000.
 
 6. Unlawful processing. The affected processing stops immediately. If it cannot lawfully resume within 30 days, either party may terminate the affected part.
 
```

### Attached schedules

| Schedule | Change |
|---|---|
| Schedule 1 | changed |
| Schedule 2 | unchanged |
| Schedule 3 | unchanged |
| Schedule 4 | changed |
| Schedule 5 | unchanged |
| Schedule 6 | changed |

Changed schedules: 1, 4, 6

### Schedule 1

```diff
--- Revision 6 Schedule 1
+++ Revision 7 Schedule 1
@@ -91,7 +91,9 @@
   "schedule": "1",
   "title": "Milestone and Payment Schedule",
   "total_eur": 120000,
-  "acceptance_basis": "All mandatory milestone deliverables supplied; all Acceptance Criteria of the relevant stories met; all applicable Definition of Done requirements met (Schedule 6 — Technical Blueprint, version 1.1).",
-  "blueprint_reference": "Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.1, SHA-256 7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae",
-  "schedule_basis": "Relative weeks from the Effective Date; no fixed calendar milestone dates in this revision."
+  "acceptance_basis": "All mandatory milestone deliverables supplied; all Acceptance Criteria of the relevant stories and all applicable Definition of Done requirements met; the milestone demonstration held; and the Customer's milestone business acceptance (actual or deemed under Clause 6) completed before payment. Technical completion and demonstration alone do not entitle payment. Product-owner acceptance is part of business acceptance, not a technical completion criterion (Schedule 6 — Technical Blueprint, version 1.2).",
+  "blueprint_reference": "Schedule 6 — Technical Blueprint, identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.2, SHA-256 e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb",
+  "schedule_basis": "Relative weeks from the Effective Date; no fixed calendar milestone dates in this revision.",
+  "completion_basis": "Technical story readiness and milestone completion are determined by all Acceptance Criteria and all applicable Definition of Done requirements; product-owner acceptance is part of business acceptance, not a technical completion criterion.",
+  "payment_entitlement": "Payment entitlement arises only on milestone business acceptance under Clause 6, actual or deemed; technical completion or demonstration alone does not entitle payment."
 }
```

### Schedule 4

```diff
--- Revision 6 Schedule 4
+++ Revision 7 Schedule 4
@@ -1,5 +1,5 @@
 {
-  "availability_target": "99.5% monthly",
+  "availability_target": "99.5% monthly (mandatory for this synthetic demonstration)",
   "measurement": "60-second synthetic probes. Downtime starts at the first of 3 consecutive failed probes.",
   "period": "From the Go-Live Date to the end of the 90-day Warranty Period",
   "response_times": {
@@ -10,11 +10,16 @@
   "rpo": "15 minutes or less",
   "rto": "4 hours or less",
   "schedule": "4",
-  "service_credit": "EUR 500 per full 0.1 percentage point below target, up to a maximum of EUR 3,000 per month",
+  "service_credit": "EUR 500 per full 0.1 percentage point below the 99.5% monthly target, capped at EUR 3,000 per calendar month; the Clause 18.4 exclusions apply",
   "support_hours": "Business Days, 08:00 to 18:00 CET",
-  "title": "Service Level Schedule (warranty-support terms confirmed for this synthetic demo; availability 99.5% default; service credits subject to Customer confirmation)",
+  "title": "Service Level Schedule (availability 99.5% mandatory for this synthetic demonstration; service credits confirmed and calculated automatically)",
   "warranty_support_confirmation_status": "confirmed for synthetic demonstration by synthetic owner",
   "warranty_legal_review_status": "pending",
-  "availability_status": "99.5% applies by default under Clause 18.2 until the Customer confirms a different figure under Clause 5(g)(ii)",
-  "service_credit_status": "proposed; binding only after written Customer confirmation under Clause 5(g)(v); no service credit accrues until then"
+  "availability_status": "confirmed; 99.5% monthly applies as a mandatory service level under Clause 18.2; not preliminary and no separate or renewed Customer confirmation is required",
+  "service_credit_status": "confirmed; calculated automatically under Clause 18.8 from measured availability; no separate Customer confirmation is required",
+  "service_credit_rate_eur": 500,
+  "service_credit_cap_eur": 3000,
+  "service_credit_calculation": "A service credit is EUR 500 multiplied by the number of full 0.1 percentage points by which measured monthly availability falls below 99.5%, subject to the EUR 3,000 calendar-month cap; only downtime not excluded under Clause 18.4 counts; no Customer claim or separate confirmation is required",
+  "service_credit_partial_month": "For a partial calendar month, availability is calculated over the minutes in the applicable part of that month and the same formula and monthly cap apply; no extrapolation to a full month is used",
+  "termination_rights": "Service credits are the sole financial remedy for an availability shortfall but do not affect the Customer's termination rights under Clause 23 or any other right or remedy for breach"
 }
```

### Schedule 6

```diff
--- Revision 6 Schedule 6
+++ Revision 7 Schedule 6
@@ -4,13 +4,48 @@
   "title": "Technical Blueprint",
   "source": "approved_technical_blueprint",
   "blueprint_id": "TECH-BLUEPRINT-DEMO-FIN-001",
-  "blueprint_version": "1.1",
-  "blueprint_sha256": "7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae",
+  "blueprint_version": "1.2",
+  "blueprint_sha256": "e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb",
+  "previous_blueprint_version": "1.1",
+  "previous_blueprint_sha256": "7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae",
   "baseline_blueprint_version": "1.0",
   "baseline_blueprint_sha256": "e456fe3bc03d8830156e1df0f9c29433f69f233b5b76b93ad283a4a7b91818b2",
-  "approval_rule": "This version is the approved baseline for this revision. Any change to Schedule 6 requires a new revision and invalidates any prior approval of the changed Blueprint version.",
+  "approval_rule": "This version 1.2 is the baseline for Revision 7 and is not approved until that revision is accepted and human approval is granted. Any change to Schedule 6 requires a new revision and invalidates any prior approval of the changed Blueprint version.",
   "canonicalization": "SHA-256 of the canonical JSON blueprint (sorted keys, compact separators, acceptance criteria as given/when/then objects). The contract schedule expresses acceptance criteria as rendered strings.",
-  "solution_overview": "A cloud-hosted (EU region) customer analytics platform for Nordwind Logistics that consolidates Salesforce account data and SAP shipment events into a PostgreSQL system of record and exposes aggregate-only operational metrics to warehouse and operations staff at six distribution centres through a React dashboard backed by a Python FastAPI service. A monthly close view reconciles figures to source systems to meet the 40% close-time reduction target, and adoption is measured in aggregate against the 150-of-200 target. Privacy by design is central: the reporting schema contains no employee identifiers, small-cell suppression prevents re-identification at single-site level, and RBAC plus append-only audit logging protect access. GDPR artefacts (ROPA, Art. 28 DPA, DSAR/erasure procedures, retention schedule) and an EU AI Act assessment with transparency and human-oversight controls for planning predictions are delivered as engineered, testable features. SLA, confidentiality, IP, warranty, liability, termination and governing-law schedules are produced as drafts for counsel review. Assumptions: team size is unspecified, so the plan assumes a team of about 5-6 engineers plus part-time compliance and legal support. Planning predictions are consumed from the client's planning model via a defined interface (no new ML model development is in the deliverables). Open items that need further input are the availability percentage and the AI Act risk classification; the liability caps are commercially confirmed for this synthetic demonstration with legal review pending. Each open parameter is modelled as an explicit configurable or flagged field rather than guessed.",
+  "version_history": [
+    {
+      "version": "1.0",
+      "sha256": "e456fe3bc03d8830156e1df0f9c29433f69f233b5b76b93ad283a4a7b91818b2",
+      "recorded_in": "Phase 5.10 Technical Blueprint baseline",
+      "status": "superseded; preserved for history"
+    },
+    {
+      "version": "1.1",
+      "sha256": "7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae",
+      "recorded_in": "Phase 5.11 Revision 6 Schedule 6",
+      "status": "superseded by version 1.2; preserved for history"
+    }
+  ],
+  "change_history": [
+    {
+      "version": "1.2",
+      "phase": "5.12A",
+      "prior_version": "1.1",
+      "prior_sha256": "7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae",
+      "owner_decisions": [
+        "A1",
+        "A2",
+        "A3"
+      ],
+      "changes": [
+        "Definition of Done: removed the mandatory product-owner acceptance item from technical story-completion criteria and moved product-owner acceptance to milestone business acceptance under Clause 6; the five objective technical criteria remain mandatory.",
+        "REL-3: confirmed the 99.5% monthly availability target as mandatory for this synthetic demonstration, removed preliminary/renewed-confirmation wording and recorded the confirmed service credits.",
+        "Non-functional requirements: availability changed from a proposed/pending target to the confirmed mandatory 99.5% monthly target.",
+        "Solution overview: the only remaining open input is the AI Act risk classification; the liability caps, availability target and service credits are confirmed for the synthetic demonstration with legal review of the caps pending."
+      ]
+    }
+  ],
+  "solution_overview": "A cloud-hosted (EU region) customer analytics platform for Nordwind Logistics that consolidates Salesforce account data and SAP shipment events into a PostgreSQL system of record and exposes aggregate-only operational metrics to warehouse and operations staff at six distribution centres through a React dashboard backed by a Python FastAPI service. A monthly close view reconciles figures to source systems to meet the 40% close-time reduction target, and adoption is measured in aggregate against the 150-of-200 target. Privacy by design is central: the reporting schema contains no employee identifiers, small-cell suppression prevents re-identification at single-site level, and RBAC plus append-only audit logging protect access. GDPR artefacts (ROPA, Art. 28 DPA, DSAR/erasure procedures, retention schedule) and an EU AI Act assessment with transparency and human-oversight controls for planning predictions are delivered as engineered, testable features. SLA, confidentiality, IP, warranty, liability, termination and governing-law schedules are produced as drafts for counsel review. Assumptions: team size is unspecified, so the plan assumes a team of about 5-6 engineers plus part-time compliance and legal support. Planning predictions are consumed from the client's planning model via a defined interface (no new ML model development is in the deliverables). Open items that need further input are limited to the AI Act risk classification; the liability caps are commercially confirmed for this synthetic demonstration with legal review pending, and the 99.5% monthly availability target and service credits are confirmed for this synthetic demonstration. Each open parameter is modelled as an explicit configurable or flagged field rather than guessed.",
   "architecture_style": "Modular monolith (FastAPI) with event-driven background workers for integrations, deployed as containers in an EU region",
   "tech_stack": [
     {
@@ -705,7 +740,7 @@
                 "INT-4"
               ],
               "acceptance_criteria": [
-                "GIVEN the availability percentage confirmed by the client (a 99.5% monthly target is proposed as a starting point until confirmed) WHEN the SLA is drafted THEN it states the target, measurement method, exclusions, support hours, incident response times and remedies, and no figure is left blank",
+                "GIVEN the 99.5% monthly availability target confirmed for this synthetic demonstration WHEN the SLA is drafted THEN it states the mandatory 99.5% target, the 60-second probe measurement method, the Clause 18.4 exclusions, support hours, incident response times and remedies including the service credits of EUR 500 per full 0.1 percentage point below target capped at EUR 3,000 per calendar month, and no figure is left blank or left to renewed confirmation",
                 "GIVEN a synthetic probe checking the application every 60 seconds WHEN 3 consecutive probes fail THEN an alert is sent within 5 minutes and the downtime is included in the monthly availability figure shown on the operations dashboard"
               ]
             },
@@ -784,7 +819,7 @@
     "Financial reporting: monthly close figures are reconciled to source systems with 0 unexplained variance, and all exports are audit-logged and reproducible for a given period.",
     "Security: RBAC with least privilege, SSO via OIDC, secrets in a managed secrets store, and 0 unresolved critical or high vulnerabilities at release.",
     "Auditability: append-only audit log for authentication, exports, role changes and data subject requests, retained according to the approved retention schedule.",
-    "Availability: monthly availability target to be confirmed by the client (99.5% proposed) and measured by 60-second synthetic probes; RPO of 15 minutes or less (point-in-time recovery) and RTO of 4 hours or less.",
+    "Availability: monthly availability is a confirmed mandatory 99.5% target for this synthetic demonstration, measured by 60-second synthetic probes with the Clause 18.4 exclusions; the target is not preliminary and requires no renewed confirmation; RPO of 15 minutes or less (point-in-time recovery) and RTO of 4 hours or less.",
     "Performance: p95 API latency of 800 ms or less at 100 concurrent users; dashboard p95 render time of 3 seconds or less for 12 months of data.",
     "Accessibility and localisation: WCAG 2.1 AA with 0 critical or serious axe-core violations; German and English UI.",
     "Maintainability: backend line coverage of at least 80%, OpenAPI contract published, infrastructure fully defined as code."
@@ -794,16 +829,14 @@
     "Code is peer-reviewed, merged to main through CI with all quality gates green, and deployed to staging.",
     "No new critical or high security findings; the schema deny-list and no-identifier scans pass.",
     "Relevant documentation (API docs, runbooks, compliance artefacts) is updated and versioned in the repository.",
-    "Audit logging is in place for any new security-relevant action.",
-    "The product owner has accepted the story in the milestone demo."
+    "Audit logging is in place for any new security-relevant action."
   ],
   "estimated_total_points": 163,
   "estimated_duration_weeks": 12,
   "change_summary": [
-    "REL-4 acceptance criteria synchronised with the Clause 13.5 works-council gate (LG-4).",
-    "REL-5 acceptance criteria synchronised with the confirmed commercial parameters and pending legal review of the liability caps and governing law.",
-    "Employment-data non-functional requirement synchronised with the works-council gate.",
-    "Solution overview open-items sentence synchronised with the confirmed commercial caps and pending legal review.",
-    "All story points, durations, dependencies, Acceptance Criteria other than REL-4/REL-5 and the Definition of Done are unchanged from the Phase 5.10 baseline."
+    "Definition of Done: removed the mandatory product-owner acceptance item from technical story-completion criteria and moved product-owner acceptance to milestone business acceptance under Clause 6; the five objective technical criteria remain mandatory.",
+    "REL-3: confirmed the 99.5% monthly availability target as mandatory for this synthetic demonstration, removed preliminary/renewed-confirmation wording and recorded the confirmed service credits.",
+    "Non-functional requirements: availability changed from a proposed/pending target to the confirmed mandatory 99.5% monthly target.",
+    "Solution overview: the only remaining open input is the AI Act risk classification; the liability caps, availability target and service credits are confirmed for the synthetic demonstration with legal review of the caps pending."
   ]
 }
```

## Blueprint v1.1 → v1.2

Version history preserves both earlier versions and their SHA-256 values. The structural diff below shows every changed path.

```diff
--- Blueprint v1.1
+++ Blueprint v1.2
@@ -1,5 +1,5 @@
 {
-  "solution_overview": "A cloud-hosted (EU region) customer analytics platform for Nordwind Logistics that consolidates Salesforce account data and SAP shipment events into a PostgreSQL system of record and exposes aggregate-only operational metrics to warehouse and operations staff at six distribution centres through a React dashboard backed by a Python FastAPI service. A monthly close view reconciles figures to source systems to meet the 40% close-time reduction target, and adoption is measured in aggregate against the 150-of-200 target. Privacy by design is central: the reporting schema contains no employee identifiers, small-cell suppression prevents re-identification at single-site level, and RBAC plus append-only audit logging protect access. GDPR artefacts (ROPA, Art. 28 DPA, DSAR/erasure procedures, retention schedule) and an EU AI Act assessment with transparency and human-oversight controls for planning predictions are delivered as engineered, testable features. SLA, confidentiality, IP, warranty, liability, termination and governing-law schedules are produced as drafts for counsel review. Assumptions: team size is unspecified, so the plan assumes a team of about 5-6 engineers plus part-time compliance and legal support. Planning predictions are consumed from the client's planning model via a defined interface (no new ML model development is in the deliverables). Open items that need further input are the availability percentage and the AI Act risk classification; the liability caps are commercially confirmed for this synthetic demonstration with legal review pending. Each open parameter is modelled as an explicit configurable or flagged field rather than guessed.",
+  "solution_overview": "A cloud-hosted (EU region) customer analytics platform for Nordwind Logistics that consolidates Salesforce account data and SAP shipment events into a PostgreSQL system of record and exposes aggregate-only operational metrics to warehouse and operations staff at six distribution centres through a React dashboard backed by a Python FastAPI service. A monthly close view reconciles figures to source systems to meet the 40% close-time reduction target, and adoption is measured in aggregate against the 150-of-200 target. Privacy by design is central: the reporting schema contains no employee identifiers, small-cell suppression prevents re-identification at single-site level, and RBAC plus append-only audit logging protect access. GDPR artefacts (ROPA, Art. 28 DPA, DSAR/erasure procedures, retention schedule) and an EU AI Act assessment with transparency and human-oversight controls for planning predictions are delivered as engineered, testable features. SLA, confidentiality, IP, warranty, liability, termination and governing-law schedules are produced as drafts for counsel review. Assumptions: team size is unspecified, so the plan assumes a team of about 5-6 engineers plus part-time compliance and legal support. Planning predictions are consumed from the client's planning model via a defined interface (no new ML model development is in the deliverables). Open items that need further input are limited to the AI Act risk classification; the liability caps are commercially confirmed for this synthetic demonstration with legal review pending, and the 99.5% monthly availability target and service credits are confirmed for this synthetic demonstration. Each open parameter is modelled as an explicit configurable or flagged field rather than guessed.",
   "architecture_style": "Modular monolith (FastAPI) with event-driven background workers for integrations, deployed as containers in an EU region",
   "tech_stack": [
     {
@@ -977,9 +977,9 @@
               "so_that": "service levels are contractually defined and verifiable",
               "acceptance_criteria": [
                 {
-                  "given": "the availability percentage confirmed by the client (a 99.5% monthly target is proposed as a starting point until confirmed)",
+                  "given": "the 99.5% monthly availability target confirmed for this synthetic demonstration",
                   "when": "the SLA is drafted",
-                  "then": "it states the target, measurement method, exclusions, support hours, incident response times and remedies, and no figure is left blank"
+                  "then": "it states the mandatory 99.5% target, the 60-second probe measurement method, the Clause 18.4 exclusions, support hours, incident response times and remedies including the service credits of EUR 500 per full 0.1 percentage point below target capped at EUR 3,000 per calendar month, and no figure is left blank or left to renewed confirmation"
                 },
                 {
                   "given": "a synthetic probe checking the application every 60 seconds",
@@ -1107,7 +1107,7 @@
     "Financial reporting: monthly close figures are reconciled to source systems with 0 unexplained variance, and all exports are audit-logged and reproducible for a given period.",
     "Security: RBAC with least privilege, SSO via OIDC, secrets in a managed secrets store, and 0 unresolved critical or high vulnerabilities at release.",
     "Auditability: append-only audit log for authentication, exports, role changes and data subject requests, retained according to the approved retention schedule.",
-    "Availability: monthly availability target to be confirmed by the client (99.5% proposed) and measured by 60-second synthetic probes; RPO of 15 minutes or less (point-in-time recovery) and RTO of 4 hours or less.",
+    "Availability: monthly availability is a confirmed mandatory 99.5% target for this synthetic demonstration, measured by 60-second synthetic probes with the Clause 18.4 exclusions; the target is not preliminary and requires no renewed confirmation; RPO of 15 minutes or less (point-in-time recovery) and RTO of 4 hours or less.",
     "Performance: p95 API latency of 800 ms or less at 100 concurrent users; dashboard p95 render time of 3 seconds or less for 12 months of data.",
     "Accessibility and localisation: WCAG 2.1 AA with 0 critical or serious axe-core violations; German and English UI.",
     "Maintainability: backend line coverage of at least 80%, OpenAPI contract published, infrastructure fully defined as code."
@@ -1117,9 +1117,42 @@
     "Code is peer-reviewed, merged to main through CI with all quality gates green, and deployed to staging.",
     "No new critical or high security findings; the schema deny-list and no-identifier scans pass.",
     "Relevant documentation (API docs, runbooks, compliance artefacts) is updated and versioned in the repository.",
-    "Audit logging is in place for any new security-relevant action.",
-    "The product owner has accepted the story in the milestone demo."
+    "Audit logging is in place for any new security-relevant action."
   ],
   "estimated_total_points": 163,
-  "estimated_duration_weeks": 12
+  "estimated_duration_weeks": 12,
+  "version": "1.2",
+  "version_history": [
+    {
+      "version": "1.0",
+      "sha256": "e456fe3bc03d8830156e1df0f9c29433f69f233b5b76b93ad283a4a7b91818b2",
+      "recorded_in": "Phase 5.10 Technical Blueprint baseline",
+      "status": "superseded; preserved for history"
+    },
+    {
+      "version": "1.1",
+      "sha256": "7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae",
+      "recorded_in": "Phase 5.11 Revision 6 Schedule 6",
+      "status": "superseded by version 1.2; preserved for history"
+    }
+  ],
+  "change_history": [
+    {
+      "version": "1.2",
+      "phase": "5.12A",
+      "prior_version": "1.1",
+      "prior_sha256": "7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae",
+      "owner_decisions": [
+        "A1",
+        "A2",
+        "A3"
+      ],
+      "changes": [
+        "Definition of Done: removed the mandatory product-owner acceptance item from technical story-completion criteria and moved product-owner acceptance to milestone business acceptance under Clause 6; the five objective technical criteria remain mandatory.",
+        "REL-3: confirmed the 99.5% monthly availability target as mandatory for this synthetic demonstration, removed preliminary/renewed-confirmation wording and recorded the confirmed service credits.",
+        "Non-functional requirements: availability changed from a proposed/pending target to the confirmed mandatory 99.5% monthly target.",
+        "Solution overview: the only remaining open input is the AI Act risk classification; the liability caps, availability target and service credits are confirmed for the synthetic demonstration with legal review of the caps pending."
+      ]
+    }
+  ]
 }
```
