# Phase 5.19 correction — B28 diff (historical Revision 8 → corrected Revision 8)

Generated deterministically at `2026-12-28T10:00:00Z`. No paid call, audit, approval, publication or
external write was made.

## Digests

- Historical candidate document SHA-256: `58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d`
- Corrected candidate document SHA-256: `c64efa0b59f360b724bc4b8acaf1d2b1e926a024cf38a02c099369dcd5f71023`
- Historical candidate JSON file SHA-256: `67fd8e03aa90a3e1e3955074ef8c67b4c5de0d5fb0ccf323cf9845772fec8fa2`
- Corrected candidate JSON file SHA-256: `6537192d4f1b48a8442e250562b642ee38f502cbe13348841bc156872befaf84`

## Semantic document changes (only B28 history)

- `/assumptions_and_dependencies[17]`
  - old: `B10 to B12 were first applied in Revision 4 and persist in every later revision`
  - new: `B10 to B12 were first applied in Revision 5 and persist in every later revision`
- `/change_control`
  - old: `Phase 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A owner-decision record and first applied in Revision 4 | B10 to B12 were first applied in Revision 4 and persist in every later revision`
  - new: `Phase 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A owner-decision record and first applied in Revision 5 | B10 to B12 were first applied in Revision 5 and persist in every later revision`
- `/clauses[6]/body`
  - old: `Phase 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A owner-decision record and first applied in Revision 4 | B10 to B12 were first applied in Revision 4 and persist in every later revision`
  - new: `Phase 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A owner-decision record and first applied in Revision 5 | B10 to B12 were first applied in Revision 5 and persist in every later revision`
- `/schedules[1]/revision_traceability/decision_application_history[1]/first_applied_revision`
  - old: `Revision 4`
  - new: `Revision 5`

## Earlier CF-01/CF-02 changes are unchanged

- Clause 2, 3 and 5 bodies are byte-identical to the historical Revision 8 candidate.
- Acceptance process, compliance notes, Clause 7 CF sentences, Schedule 2 repeated
  rejection / external-call fields and the four B23 grounds are byte-identical.
- The CF-01/CF-02 statement counts and the B23 rule counts are equal before/after.

## Rendered artifacts

- Corrected PDF SHA-256: `e447bab9c9b64f41db7523589a911798595b8f9b5742890208743156ea43d0e8`
- Corrected DOCX SHA-256: `b12f95457bac8b2c634603db72e0451121bfbb0f99a491f3e5dc214fe82b759f`
- The changed lines in the PDF and Word text are shown in the JSON diff artifact.

## PDF text diff (unified)

```diff
--- phase5.18-revision-8-candidate.pdf
+++ phase5.19-correction-revision-8-candidate.pdf
@@ -347,10 +347,10 @@
 classification, order of precedence, or pro-rata rule without explicit agreement. Synthetic owner decisions B7 to
 B9 are recorded as a synthetic written variation under Clause 7 in SYN-COMMERCIAL-VARIATION-01; Phase
 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A owner-decision record and first applied in
-Revision 4; Phase 5.16A owner decisions B13 to B18 are recorded in the Phase 5.16A owner-decision record
+Revision 5; Phase 5.16A owner decisions B13 to B18 are recorded in the Phase 5.16A owner-decision record
 and first applied in Revision 6; Phase 5.17A owner decisions B19 to B25 are recorded in the Phase 5.17A
 owner-decision record and first applied in Revision 7. B7 to B9 were first applied in Revision 3 and persist in
-every later revision; B10 to B12 were first applied in Revision 4 and persist in every later revision; B13 to B18
+every later revision; B10 to B12 were first applied in Revision 5 and persist in every later revision; B13 to B18
 were first applied in Revision 6 and persist in every later revision; B19 to B25 are first applied in Revision 7 and
 persist in every later revision. Each decision persists in every subsequent revision. Historical decisions and
 audit entries are not retroactively changed. Those records are test fixtures and contain no real signature,
@@ -651,7 +651,7 @@
 applied in Revision 7; the B22 revision fields are revision_index 6, revision_number 7 and revision_label
 'Revision 7'.
  B7 to B9 were first applied in Revision 3 and persist in every later revision; B10 to B12 were first applied in
-Revision 4 and persist in every later revision; B13 to B18 were first applied in Revision 6 and persist in every
+Revision 5 and persist in every later revision; B13 to B18 were first applied in Revision 6 and persist in every
 later revision; B19 to B25 are first applied in Revision 7 and persist in every later revision.
  P6 becomes eligible for invoicing immediately upon Final Acceptance, by express Final Acceptance
 Certificate before the review deadline or by deemed acceptance on expiry of the applicable review period; M4
@@ -750,10 +750,10 @@
 classification, order of precedence, or pro-rata rule without explicit agreement. Synthetic owner decisions B7 to
 B9 are recorded as a synthetic written variation under Clause 7 in SYN-COMMERCIAL-VARIATION-01; Phase
 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A owner-decision record and first applied in
-Revision 4; Phase 5.16A owner decisions B13 to B18 are recorded in the Phase 5.16A owner-decision record
+Revision 5; Phase 5.16A owner decisions B13 to B18 are recorded in the Phase 5.16A owner-decision record
 and first applied in Revision 6; Phase 5.17A owner decisions B19 to B25 are recorded in the Phase 5.17A
 owner-decision record and first applied in Revision 7. B7 to B9 were first applied in Revision 3 and persist in
-every later revision; B10 to B12 were first applied in Revision 4 and persist in every later revision; B13 to B18
+every later revision; B10 to B12 were first applied in Revision 5 and persist in every later revision; B13 to B18
 were first applied in Revision 6 and persist in every later revision; B19 to B25 are first applied in Revision 7 and
 persist in every later revision. Each decision persists in every subsequent revision. Historical decisions and
 audit entries are not retroactively changed. Those records are test fixtures and contain no real signature,
@@ -1389,7 +1389,7 @@
 Revision 3
 Revision 8 and every later revision
 B10 to B12
-Revision 4
+Revision 5
 Revision 8 and every later revision
 B13 to B18
 Revision 6
```

## Word text diff (unified)

```diff
--- phase5.18-revision-8-word.docx
+++ phase5.19-correction-revision-8-word.docx
@@ -17,7 +17,7 @@
 schedule_basis
 Delivery weeks 1–3, 4–7, 8–12 and 13–16 are sequential work weeks, not elapsed calendar dates. M1 starts at the synthetic project kick-off. Each next dependent milestone starts only after completion of the preceding milestone's work and acceptance of that preceding milestone, including permitted deemed acceptance. Acceptance, correction and re-review periods are automatically included in the calendar-schedule calculation and extend the calendar project duration only beyond the corresponding work period; they do not change the fixed work-week durations. Parallel activities must not be double-counted. Other schedule changes require a written variation under Clause 7. The total delivery effort is 16 weeks. P1 is earned only upon completion of both the project kick-off and the recording of the initial agreed Blueprint version SOWB-BLUEPRINT-001; no separate offline demonstration is required. The 30-calendar-day hypercare period and the 90-calendar-day warranty both start on Final Acceptance, which falls after the completion of M4 and the Final Acceptance review; they are post-acceptance periods and do not form part of any delivery milestone. All contractual dates and deadlines are calculated using the Europe/Berlin time zone with the Berlin statutory public-holiday calendar; the event day is excluded from a Business-Day period and counting starts on the next Business Day. Business Day means any day from Monday to Friday, excluding statutory public holidays applicable in Berlin, Germany. All contractual dates and deadlines shall be calculated using the Europe/Berlin time zone.
 change_control
-Changes require a written change request and an explicit written variation and may not alter the fixed Blueprint, total value, payment schedule, acceptance procedure, individual story acceptance, delivery schedule, final acceptance review, third-party cost treatment, hypercare, warranty, liability caps, retention, Severity 1 classification, order of precedence, or pro-rata rule without explicit agreement. Synthetic owner decisions B7 to B9 are recorded as a synthetic written variation under Clause 7 in SYN-COMMERCIAL-VARIATION-01; Phase 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A owner-decision record and first applied in Revision 4; Phase 5.16A owner decisions B13 to B18 are recorded in the Phase 5.16A owner-decision record and first applied in Revision 6; Phase 5.17A owner decisions B19 to B25 are recorded in the Phase 5.17A owner-decision record and first applied in Revision 7. B7 to B9 were first applied in Revision 3 and persist in every later revision; B10 to B12 were first applied in Revision 4 and persist in every later revision; B13 to B18 were first applied in Revision 6 and persist in every later revision; B19 to B25 are first applied in Revision 7 and persist in every later revision. Each decision persists in every subsequent revision. Historical decisions and audit entries are not retroactively changed. Those records are test fixtures and contain no real signature, approval or legal opinion. Phase 5.18 owner decisions CF-01 and CF-02 are recorded in the Phase 5.18 owner-decision record and first applied in Revision 8. CF-01 and CF-02 were first applied in Revision 8 and persist in every later revision.
+Changes require a written change request and an explicit written variation and may not alter the fixed Blueprint, total value, payment schedule, acceptance procedure, individual story acceptance, delivery schedule, final acceptance review, third-party cost treatment, hypercare, warranty, liability caps, retention, Severity 1 classification, order of precedence, or pro-rata rule without explicit agreement. Synthetic owner decisions B7 to B9 are recorded as a synthetic written variation under Clause 7 in SYN-COMMERCIAL-VARIATION-01; Phase 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A owner-decision record and first applied in Revision 5; Phase 5.16A owner decisions B13 to B18 are recorded in the Phase 5.16A owner-decision record and first applied in Revision 6; Phase 5.17A owner decisions B19 to B25 are recorded in the Phase 5.17A owner-decision record and first applied in Revision 7. B7 to B9 were first applied in Revision 3 and persist in every later revision; B10 to B12 were first applied in Revision 5 and persist in every later revision; B13 to B18 were first applied in Revision 6 and persist in every later revision; B19 to B25 are first applied in Revision 7 and persist in every later revision. Each decision persists in every subsequent revision. Historical decisions and audit entries are not retroactively changed. Those records are test fixtures and contain no real signature, approval or legal opinion. Phase 5.18 owner decisions CF-01 and CF-02 are recorded in the Phase 5.18 owner-decision record and first applied in Revision 8. CF-01 and CF-02 were first applied in Revision 8 and persist in every later revision.
 termination
 Terminate for material breach after a 30-day cure, or for convenience on 30 days' notice. Earned amounts include P1 of USD 48,000 only after kick-off and initial Blueprint recording (no separate offline demonstration), fully accepted milestones, the pro-rata share of the in-flight milestone counting only story points accepted by the Customer in writing, P6 only on Final Acceptance and acceptance-pack transfer, and Documented non-refundable third-party costs at actual cost. Those costs are recovered once, without double recovery, within the USD 480,000 maximum aggregate earned amount. The Supplier prepares and delivers the final reconciliation statement within ten (10) Business Days following the effective date of termination for convenience; it tracks earned, invoiced, credited, paid and refunded separately; positive balances are invoiced, negative balances produce a Credit Note, and any actual overpayment is refunded within thirty (30) calendar days following the earlier of delivery of the final reconciliation statement or expiry of that ten-Business-Day period; no carry-forward and no extension for late reconciliation. Net Invoiced = Total Invoices − Valid Credit Notes; Maximum Net Invoiced = USD 480,000; Additional Invoice = max(0, Earned Amount − Net Invoiced). A Credit Note must be documented, linked to the corrected accruals and applied only once; credits and refunds are not double-counted. The final reconciliation deadline is 17:00 Europe/Berlin on the last Business Day.
 data_protection
@@ -72,7 +72,7 @@
 Before M4 acceptance, an isolated time simulation in an isolated test context may verify retention-period expiry, mandatory deletion, temporary archiving and deletion-event logging; it must not change actual retention periods, delete working data or create Final Acceptance.
 The event day is excluded from every Business-Day period and counting starts on the next Business Day. For document review, correction, re-review, reconciliation and escalation deadlines the deadline is 17:00 Europe/Berlin on the last Business Day. The Severity 1 one-Business-Day restoration deadline ends at the corresponding local time on the next Business Day; the 4-hour Severity 1 response remains continuous. Calendar-day periods are unchanged.
 Phase 5.17A owner decisions B19 to B25 are recorded in the Phase 5.17A owner-decision record and first applied in Revision 7; the B22 revision fields are revision_index 6, revision_number 7 and revision_label 'Revision 7'.
-B7 to B9 were first applied in Revision 3 and persist in every later revision; B10 to B12 were first applied in Revision 4 and persist in every later revision; B13 to B18 were first applied in Revision 6 and persist in every later revision; B19 to B25 are first applied in Revision 7 and persist in every later revision.
+B7 to B9 were first applied in Revision 3 and persist in every later revision; B10 to B12 were first applied in Revision 5 and persist in every later revision; B13 to B18 were first applied in Revision 6 and persist in every later revision; B19 to B25 are first applied in Revision 7 and persist in every later revision.
 P6 becomes eligible for invoicing immediately upon Final Acceptance, by express Final Acceptance Certificate before the review deadline or by deemed acceptance on expiry of the applicable review period; M4 acceptance and complete Final Acceptance Pack delivery are mandatory prerequisites.
 The USD 480,000 invoice cap applies to aggregate Net Invoiced after valid Credit Notes: Net Invoiced = Total Invoices − Valid Credit Notes; Maximum Net Invoiced = USD 480,000; Additional Invoice = max(0, Earned Amount − Net Invoiced). An additional invoice cannot cause the cap to be breached.
 A repeated reasoned rejection is permitted only on one or more of the following grounds: (1) a previously registered defect was not fully fixed; (2) the fix introduced a new material defect or regression; (3) a material defect objectively could not have been detected in the prior review; or (4) the fix violated a related acceptance criterion or mandatory requirement. Each repeated rejection must describe the violation and cite the applicable criterion. Re-review must not introduce new requirements outside the agreed scope. The review, correction, re-review and escalation periods remain unchanged.
@@ -257,7 +257,7 @@
 6 Service Levels and Hypercare
 6.1 Hypercare period. Hypercare starts on Final Acceptance and lasts 30 calendar days. A controlled synthetic simulation under Clause 5.1 does not start the Hypercare period. 6.2 Service levels. During hypercare the test environment targets 99.0% availability, a 4-hour response to every Severity 1 incident measured from the incident's registration, and restoration of every Severity 1 incident within 1 Business Day measured from the incident's registration. The 4-hour Severity 1 response remains continuous. The one-Business-Day restoration deadline ends at the corresponding local time on the next Business Day (Europe/Berlin), excluding the registration day. 6.3 Severity 1 definition. A Severity 1 incident is total system unavailability, critical data loss or corruption, or unavailability of a critical function with no acceptable workaround. 6.4 Incident classification. The responsible Service Manager classifies each incident initially. If the classification is disputed, the higher criticality applies pending agreement between the Parties. 6.5 No service credits. No monetary service credits apply during the synthetic hypercare period; no separate monthly run fee is defined. 6.6 Continuing obligations. The SLA, incident-response, restoration and defect-remediation obligations in this clause and clause 8 remain in force.
 7 Change Control
-Changes require a written change request and an explicit written variation and may not alter the fixed Blueprint, total value, payment schedule, acceptance procedure, individual story acceptance, delivery schedule, final acceptance review, third-party cost treatment, hypercare, warranty, liability caps, retention, Severity 1 classification, order of precedence, or pro-rata rule without explicit agreement. Synthetic owner decisions B7 to B9 are recorded as a synthetic written variation under Clause 7 in SYN-COMMERCIAL-VARIATION-01; Phase 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A owner-decision record and first applied in Revision 4; Phase 5.16A owner decisions B13 to B18 are recorded in the Phase 5.16A owner-decision record and first applied in Revision 6; Phase 5.17A owner decisions B19 to B25 are recorded in the Phase 5.17A owner-decision record and first applied in Revision 7. B7 to B9 were first applied in Revision 3 and persist in every later revision; B10 to B12 were first applied in Revision 4 and persist in every later revision; B13 to B18 were first applied in Revision 6 and persist in every later revision; B19 to B25 are first applied in Revision 7 and persist in every later revision. Each decision persists in every subsequent revision. Historical decisions and audit entries are not retroactively changed. Those records are test fixtures and contain no real signature, approval or legal opinion. Phase 5.18 owner decisions CF-01 and CF-02 are recorded in the Phase 5.18 owner-decision record and first applied in Revision 8. CF-01 and CF-02 were first applied in Revision 8 and persist in every later revision.
+Changes require a written change request and an explicit written variation and may not alter the fixed Blueprint, total value, payment schedule, acceptance procedure, individual story acceptance, delivery schedule, final acceptance review, third-party cost treatment, hypercare, warranty, liability caps, retention, Severity 1 classification, order of precedence, or pro-rata rule without explicit agreement. Synthetic owner decisions B7 to B9 are recorded as a synthetic written variation under Clause 7 in SYN-COMMERCIAL-VARIATION-01; Phase 5.15A owner decisions B10 to B12 are recorded in the Phase 5.15A owner-decision record and first applied in Revision 5; Phase 5.16A owner decisions B13 to B18 are recorded in the Phase 5.16A owner-decision record and first applied in Revision 6; Phase 5.17A owner decisions B19 to B25 are recorded in the Phase 5.17A owner-decision record and first applied in Revision 7. B7 to B9 were first applied in Revision 3 and persist in every later revision; B10 to B12 were first applied in Revision 5 and persist in every later revision; B13 to B18 were first applied in Revision 6 and persist in every later revision; B19 to B25 are first applied in Revision 7 and persist in every later revision. Each decision persists in every subsequent revision. Historical decisions and audit entries are not retroactively changed. Those records are test fixtures and contain no real signature, approval or legal opinion. Phase 5.18 owner decisions CF-01 and CF-02 are recorded in the Phase 5.18 owner-decision record and first applied in Revision 8. CF-01 and CF-02 were first applied in Revision 8 and persist in every later revision.
 8 Warranty
 8.1 Warranty. The Supplier warrants, for 90 calendar days from Final Acceptance, that the delivered synthetic platform conforms to the fixed Blueprint and to this SOW.
 
@@ -974,7 +974,7 @@
         },
         {
           "decision_group": "B10 to B12",
-          "first_applied_revision": "Revision 4",
+          "first_applied_revision": "Revision 5",
           "persists_through": "Revision 8 and every later revision"
         },
         {
```

The historical candidate and its PDF/DOCX are read-only inputs and were not modified.
