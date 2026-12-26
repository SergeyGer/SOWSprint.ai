# Phase 5.16A owner decisions — Scenario B B13–B18

**SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL OR SIGNATURE.**

- Commercial record: `5.16A-1` (sha256 `84611f84f1c1d880f432c69e45be200d8bf054b3247365001704d0f7029d9623`)
- Blueprint: `SOWB-BLUEPRINT-001` v1.2.0 (sha256 `d24d1e6805feca68c1c41f3c6b9fde44bc8f332f1b42e5a33c5ad118a21b4553`); v1.1.0 preserved at `docs/fin-509/scenario-b/archive/technical-blueprint-v1.1.0.json`
- Prior decisions B7–B12 remain valid; historical Revisions 1–5 are unchanged.

## B13 — Individual Story Acceptance — M4 (SOWB-10, SOWB-11, SOWB-12)

Before the SOWB-13 acceptance pack, SOWB-10, SOWB-11 and SOWB-12 are individually accepted through the approved five-Business-Day review, ten-Business-Day correction, five-Business-Day re-review and two-Business-Day escalation to an authorised Customer representative. Deemed acceptance is solely for the SOWB-13 prerequisite and forming the M4 acceptance pack; it is not M4 acceptance, Final Acceptance, payment authorisation or financial confirmation of story points. Pro-rata on early termination counts only story points accepted by the Customer in writing. SOWB-13 is accepted with M4 and needs no preliminary acceptance; SOWB-1 to SOWB-9 are confirmed by prior milestone acceptance; all decisions, rejections, deadlines and escalations are recorded with story ID and timestamp.

- Linked clarification: `clar-3de6027021e7a282`
- Implementation: Commercial individual_story_acceptance object, Clause 5.1A and 5.1B, Clause 15.4, Schedule 2, acceptance_process, assumptions, compliance notes, the synthetic evidence and the policy text are synchronised from commercial record 5.16A-1. Clause 5.1B and Clause 15.4 distinguish written acceptance from sequencing-only deemed acceptance.
- Verification: B13 structured fields validated (stories, 5/10/5/2 Business Days, limits, recording); Clause 5 carries the full individual story-acceptance procedure; written-only pro-rata basis recorded in Clause 15.4 and the structured record; deemed acceptance limited to sequencing; not M4/Final Acceptance/P5/P6; SOWB-13 accepted with M4; no separate preliminary acceptance; SOWB-1 to SOWB-9 prerequisite confirmed through prior milestone acceptance; story ID and timestamp recording rule present

## B14 — Third-party costs exact wording

Documented non-refundable third-party costs at actual cost.

- Linked clarification: `clar-11d9a3a2664814fe`
- Implementation: Commercial third_party_costs and pro_rata.third_party_costs, Clause 4.1, Clause 15.3, Schedule 2, the termination field, the executive summary, evidence and the PDF use the exact sentence 'Documented non-refundable third-party costs at actual cost.' No double recovery is recorded and the total remains within USD 480,000.
- Verification: exact B14 sentence in Clause 4.1 and Clause 15.3; exact B14 sentence in structured fields and Schedule 2; no 'non-cancellable' wording remains in the active document; no double recovery and USD 480,000 maximum retained; evidence and rendered PDF carry the same sentence

## B15 — Blueprint version consistency

Clause 2.1 must use SOWB-BLUEPRINT-001 v1.2.0; all current references must come from one Blueprint version source, including free text, appendices, executive summary, PDF, Word and the Jira/Notion plan. Historical documents are not overwritten.

- Linked clarification: `none`
- Implementation: Blueprint SOWB-BLUEPRINT-001 advanced to v1.2.0 while v1.1.0 and v1.0.0 remain archived with SHA-256 and change history. Clause 2.1 was corrected from v1.0.0 to v1.2.0; every explicit Blueprint version in the active document, Schedule 1, PDF, Word surface and Jira/Notion plan is rendered from the single Blueprint fixture version.
- Verification: Blueprint v1.2.0 change history preserves v1.0.0 and v1.1.0 SHAs; v1.1.0 archive preserved byte-for-byte; Clause 2.1 states the current Blueprint version; all explicit Blueprint version references in clauses, free text, schedules, PDF, Word and Jira/Notion plan equal the current version; historical documents are not overwritten

## B16 — Delivery weeks versus calendar schedule

M1 delivery weeks 1-3 (3 weeks), M2 4-7 (4), M3 8-12 (5), M4 13-16 (4), total 16 sequential work weeks. M1 starts at kick-off. Each next dependent milestone starts after completion of work and acceptance of the previous milestone, including permitted deemed acceptance. Acceptance, correction and re-review periods extend calendar duration only beyond the corresponding work period, are automatically included in the calendar calculation and are not double-counted. Other schedule changes require Clause 7.

- Linked clarification: `none`
- Implementation: Commercial delivery_schedule, Clause 3.1, schedule_basis, assumptions, Blueprint Definition of Done and Schedule 1 record the approved ranges and rules. compute_delivery_calendar_schedule deterministically calculates timely, early, no-response, rejection and resubmission outcomes.
- Verification: Clause 3.1, schedule_basis and assumptions carry the approved sequential-work-week rules; Blueprint durations 3/4/5/4 and total 16 remain unchanged; calendar computation includes four ten-Business-Day reviews automatically; tests cover timely acceptance, early acceptance, no response, rejection and resubmission; work days are not double-counted and total 16 x 5 Business Days

## B17 — Final deemed acceptance timing

The ten-Business-Day Final Acceptance review period shall commence on the later of the acceptance of Milestone M4, including deemed acceptance, and the delivery of the complete Final Acceptance Pack.

- Linked clarification: `none`
- Implementation: Commercial final_acceptance_review, Clause 5.5, Clause 5.5A, acceptance_process, assumptions, compliance notes, Schedule 2 and evidence record the later-of review start. A pack delivered before M4 acceptance remains valid if current and complete. Final deemed acceptance occurs after the ten-Business-Day review if there is no written acceptance or reasoned rejection. Existing correction/re-review rules are kept. Final Acceptance remains the sole trigger for Hypercare, Warranty and P6.
- Verification: exact B17 sentence in Clause 5.5, structured record and Schedule 2; Final Acceptance requires M4 acceptance including deemed acceptance and the complete pack; early pack remains valid if current and complete; final deemed acceptance occurs on expiry of the ten-Business-Day review; Final Acceptance is the sole trigger for Hypercare, Warranty and P6

## B18 — SOWB-10 retention simulation

An isolated time simulation in an isolated test context may verify retention-period expiry, mandatory deletion, temporary archiving and deletion-event logging before M4 acceptance. It must not change actual retention periods, delete working data or create Final Acceptance. The 90/30 calendar-day retention and mandatory final deletion remain.

- Linked clarification: `none`
- Implementation: Commercial retention.simulation, Clause 10.3A, the SOWB-10 acceptance criterion and the evidence record the isolated time simulation with every prohibition. The SOWB-13 prerequisite now depends on SOWB-10 acceptance without a future Final Acceptance cycle. The B12 Hypercare/Warranty simulation remains unchanged.
- Verification: Clause 10 and SOWB-10 carry the isolated time simulation; simulation verifies expiry, deletion, temporary archiving and audit logging; simulation must not change actual retention, delete working data or create Final Acceptance; 90/30 calendar-day retention and mandatory final deletion unchanged; dependency check reports no cycle and no future-event prerequisite
