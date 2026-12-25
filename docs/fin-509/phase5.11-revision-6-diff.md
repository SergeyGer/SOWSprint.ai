# Phase 5.11 — Revision 6 diffs

Two comparisons are shown: Revision 1 → Revision 6 (the working-lineage diff) and Revision 5 → Revision 6 (the selectively carried candidate diff). Revision 5 stays rejected; nothing in either historical document is modified.

## Revision 1 → Revision 6 (clauses)

| Clause | Change |
|---|---|
| 1 | changed |
| 2 | changed |
| 3 | changed |
| 4 | changed |
| 5 | changed |
| 6 | changed |
| 8 | changed |
| 10 | changed |
| 13 | changed |
| 14 | changed |
| 15 | changed |
| 16 | changed |
| 18 | changed |
| 19 | changed |
| 20 | changed |
| 21 | changed |
| 22 | changed |
| 23 | changed |
| 24 | changed |

## Revision 5 → Revision 6 (clauses)

| Clause | Change |
|---|---|
| 1 | changed |
| 2 | changed |
| 3 | changed |
| 4 | changed |
| 5 | changed |
| 6 | changed |
| 8 | changed |
| 10 | changed |
| 13 | changed |
| 14 | changed |
| 15 | changed |
| 16 | changed |
| 18 | changed |
| 19 | changed |
| 20 | changed |
| 21 | changed |
| 22 | changed |
| 23 | changed |
| 24 | changed |

## Revision 5 → Revision 6 (other surfaces)

| Surface | Change |
|---|---|
| acceptance_process | updated |
| payment_schedule | M1–M5 triggers updated; amounts/percentages/names/order unchanged |
| compliance_notes | synchronised with the owner decisions |
| assumptions_and_dependencies | governing-law, warranty, effective-date and Blueprint assumptions synchronised |
| data_protection | works-council, notification, DPO-approval and liability summaries synchronised |
| intellectual_property | liability summary synchronised |
| termination | pro-rata Blueprint reference synchronised |
| effective_date | null until the last signature; relative-week basis recorded |
| blueprint_id/version/sha256 | stable Schedule 6 identity added |
| schedules | Schedule 6 Table added; Schedules 1 and 5 synchronised |

## Schedule 6 — Technical Blueprint

The full Blueprint was added as Schedule 6 with stable identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.1 and SHA-256 7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae. It carries 30 stories, 163 story points, dependencies, Acceptance Criteria, non-functional requirements and the Definition of Done.

## Clause 6 acceptance text

```diff
--- Revision 5 clause 6
+++ Revision 6 clause 6
@@ -1,30 +1,34 @@
-6.1 Completion notice. On completing a milestone, the Vendor Delivery Lead shall issue a written Milestone Completion Notice to the Customer Project Sponsor. The notice shall attach:
+6.1 Completion notice. On completing a milestone, the Vendor Delivery Lead shall issue a written Milestone Completion Notice to the Customer Project Sponsor against the Acceptance Criteria and Definition of Done in Schedule 6 — Technical Blueprint (identifier TECH-BLUEPRINT-DEMO-FIN-001, version 1.1, SHA-256 7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae). The notice shall attach:
 (a) CI test results;
-(b) the evidence required by the Definition of Done; and
-(c) a map of each Acceptance Criterion to its evidence.
+(b) the evidence required by all applicable Definition of Done requirements; and
+(c) a map of each Acceptance Criterion and each applicable Definition of Done requirement to its evidence.
 
 The milestone demo shall be held within 3 Business Days of the notice.
 
-6.2 Customer decision. Acceptance shall be assessed separately for each milestone against its agreed acceptance criteria and required deliverables. All mandatory deliverables must have been supplied and all material acceptance criteria satisfied before the milestone can be accepted. The 10-Business-Day review period commences only after a valid Milestone Completion Notice, delivery of the required evidence and a reasonable opportunity to inspect the completed work. Within that review period, the Customer Project Sponsor or another authorised Customer representative shall issue either:
+6.2 Customer decision. Acceptance shall be assessed separately for each milestone against its agreed acceptance criteria and required deliverables. All mandatory milestone deliverables must have been supplied, all Acceptance Criteria of the relevant stories must have been met, and all applicable Definition of Done requirements must have been met before the milestone can be accepted. The 10-Business-Day review period commences only after a valid Milestone Completion Notice, delivery of the required evidence and a reasonable opportunity to inspect the completed work. Within that review period, the Customer Project Sponsor or another authorised Customer representative shall issue either:
 (a) a written acceptance; or
 (b) a written rejection that lists each failed Acceptance Criterion by story key, with reproducible evidence.
 
-The Customer may reject only for non-conformity with the Acceptance Criteria. Minor defects that do not materially impair the agreed functionality may be recorded for subsequent correction without preventing acceptance.
+The Customer may reject for non-conformity with any Acceptance Criterion or any applicable Definition of Done requirement. Minor observations that are not non-conformities with a mandatory Acceptance Criterion or an applicable Definition of Done requirement may be recorded for later correction only when all mandatory deliverables, all mandatory Acceptance Criteria and all applicable Definition of Done requirements have been met; they do not prevent acceptance. Any exception to an agreed Acceptance Criterion requires a prior written change of that requirement by authorised representatives of both parties under Clause 8. An exception cannot override a mandatory legal or regulatory requirement.
 
 6.3 Remediation. After a rejection, the Vendor shall remedy the listed failures and resubmit within 10 Business Days. Re-testing is limited to the listed criteria and the automated regression suite.
 
-6.4 Non-response and deemed acceptance. If the milestone is complete under Clause 3.2 and the Customer issues neither an acceptance nor a rejection within the 10-Business-Day review period, the following steps apply:
+6.4 Non-response and deemed acceptance. If the milestone is complete under Clause 3.2, all mandatory deliverables have been supplied, all Acceptance Criteria of the relevant stories and all applicable Definition of Done requirements have been met, and the Customer issues neither an acceptance nor a rejection within the 10-Business-Day review period, the following steps apply:
 (a) the Vendor shall issue a written Reminder Notice;
 (b) the Customer then has a cure period of 5 Business Days to accept or reject; and
 (c) if the Customer does not respond within that cure period, the milestone is deemed accepted on the next Business Day.
 
-Satisfaction of all material acceptance criteria and delivery of all mandatory deliverables are prerequisites for both explicit and deemed acceptance of each milestone. Silence, an offered demonstration, partial delivery or operational use alone shall not establish deemed acceptance where material acceptance criteria remain unsatisfied. All applicable mandatory statutory provisions remain unaffected.
+Satisfaction of all Acceptance Criteria of the relevant stories, all applicable Definition of Done requirements and delivery of all mandatory milestone deliverables are prerequisites for both explicit and deemed acceptance of each milestone. Silence, an offered demonstration, partial delivery or operational use alone shall not establish deemed acceptance where any mandatory criterion remains unsatisfied. All applicable mandatory statutory provisions remain unaffected. Deemed acceptance does not replace any mandatory regulatory, data-protection or other approval required by law.
 
 6.5 No acceptance by use. Testing, pilot deployment, partial operational use or business use of an individual deliverable shall not, by itself, constitute acceptance of the entire milestone or trigger the corresponding milestone payment. Acceptance does not affect the Customer's remedies for defects not disclosed at the time of acceptance.
 
-6.6 Limits of deemed acceptance. Deemed acceptance releases payment only. It does not constitute any of the following regulatory approvals:
+6.6 Limits of deemed acceptance. Deemed acceptance releases payment only and does not replace any mandatory regulatory approval. It does not constitute any of the following regulatory approvals:
 (a) approval of the records of processing register by the Customer DPO;
 (b) sign-off of the AI Act assessment by the Customer Compliance Lead; or
 (c) signature of the DPA.
 
 6.7 Escalation. If a milestone is rejected a third time, it is escalated to the Steering Committee. The Steering Committee shall meet within 3 Business Days of the escalation. Clause 23 applies thereafter.
+
+6.8 Exceptions. Any exception to an agreed Acceptance Criterion or applicable Definition of Done requirement requires a prior written change of the requirement by authorised representatives of both parties under Clause 8. It cannot override a mandatory legal or regulatory requirement. A minor observation recorded under Clause 6.2 is not an exception to a mandatory criterion.
+
+6.9 Story-level Definition of Done decisions. Where the Definition of Done requires product-owner acceptance of a story, that story-level decision is recorded by the Customer's product owner or another authorised Customer representative at the milestone demo or within the same 10-Business-Day review period under Clause 6.2. If the Customer records neither acceptance nor rejection of the story within that period, the Vendor may issue the same Reminder Notice under Clause 6.4(a), and the 5-Business-Day cure period and silence rule in Clause 6.4(b)-(c) apply to that story-level decision. Silence at the end of that procedure is treated as story-level acceptance for that Definition of Done item, but does not waive any other mandatory criterion and does not replace any mandatory regulatory approval. A story-level decision under this Clause does not by itself establish milestone completion or milestone deemed acceptance; Clause 3.2 and Clause 6.4 still require all mandatory milestone deliverables and all other applicable criteria. A story-level acceptance is not a separate payment trigger; payment remains milestone-based. A dispute about a story-level decision follows Clauses 6.3 and 6.7.
```
