# Phase 5.20B · Revision 9 · Attempt 02 — consolidated findings

- Document SHA-256: `6896fba83059bc202a3c32791977a00b76dab9ec65ecd3cc68d77783eae3c7dc`
- Snapshot digest: `d61262794521a6cd3c266f4dbe693add299ec5638f2aec21c22f8f9d0bfb5e85`
- Audit group: `audit-group-d61262794521a6cd`
- Audit entries: primary `0030-audit-354afa7fe7b5483d`; diagnostic 1 `0032-audit-354afa7fe7b5483d`; diagnostic 2 `0034-audit-354afa7fe7b5483d`.
- Unique findings: **2** (the shared DoD finding is counted once).

| ID | Severity | Classification | Sources | Origin |
|---|---|---|---|---|
| REV9-A2-FINDING-01 | high | Common to all 3 audits — one unique finding, counted once | 0030, 0032, 0034 | new regression — introduced by Revision 9 |
| REV9-A2-FINDING-02 | medium | Found by 1 audit — diagnostic 2 only; advisory, non-blocking | 0034 | newly detected existing — pre-existing wording, not introduced by Revision 9 |

## REV9-A2-FINDING-01 — Schedule 1 Definition of Done requires Revision 8

**Sources:** primary `0030-audit-354afa7fe7b5483d` (high, blocking); diagnostic `0032-audit-354afa7fe7b5483d` (high, blocking); diagnostic `0034-audit-354afa7fe7b5483d` (medium, advisory)

**Location / clause:** Schedule 1, Definition of Done; Clause 5; Schedule 1, definition_of_done

**Full description (primary):** The engagement-wide Definition of Done requires the final revision to be Revision 8, but the audited candidate and higher-precedence Schedule 2 identify it as Revision 9. Clause 5.1 applies that Definition of Done to M4 and Final Acceptance, so the conflicting revision test can block acceptance and the associated P5 and P6 triggers. Schedule 2's precedence does not correct the contradictory fixed-Blueprint acceptance test.

**Contract quotes / fragments:**

> The final revision is traceable by revision_index 7, revision_number 8 and revision_label 'Revision 8', with owner-decision application history and no retroactive changes.
> — Revision 9 Schedule 1 (Delivery Blueprint), Definition of Done

> For the M4 pack and the final acceptance pack, the engagement-wide Definition of Done items also apply. These include demonstration of all 13 stories and the final-candidate conformance, schedule, commercial and PDF checks.
> — Revision 9 Clause 5.1

> Schedule 2 revision traceability records current_revision_index=8, current_revision_number=9 and current_revision_label='Revision 9'; the document's own fields are revision_index=8, revision_number=9 and revision_label='Revision 9'.
> — Revision 9 document fields and Schedule 2 revision_traceability

**Proposed action:** Obtain an explicit written synthetic owner variation under Clause 7 authorizing Revision 9 as the final audited revision, then align the current Blueprint and the Schedule 1 Definition of Done item to revision_index 8, revision_number 9 and revision_label 'Revision 9'. Preserve Revision 8 (and its 7/8/'Revision 8' text) as historical; do not silently overwrite the fixed baseline. This finding is blocking for the primary and diagnostic 1 and must be closed before any acceptance.

**Origin:** new regression — introduced by Revision 9. The Schedule 1 Definition of Done item was correct in Revision 7 (index 6, number 7, label 'Revision 7') and in Revision 8 (index 7, number 8, label 'Revision 8'). Revision 9 kept the Revision 8 item unchanged while the candidate's structured fields advanced to index 8, number 9 and label 'Revision 9'. The stale reference therefore became a defect when Revision 9 was built; it was not present as a defect in the Revision 8 candidate.

**Origin evidence:**

- Revision 7 candidate (/root/projects/SOWSprint/docs/fin-509/phase5.17b-revision-7-candidate.json): The final revision is traceable by revision_index 6, revision_number 7 and revision_label 'Revision 7', with owner-decision application history and no retroactive changes.
- Revision 8 candidate (/root/projects/SOWSprint/docs/fin-509/phase5.18-revision-8-candidate.json): The final revision is traceable by revision_index 7, revision_number 8 and revision_label 'Revision 8', with owner-decision application history and no retroactive changes.
- Revision 9 candidate (/root/projects/SOWSprint/docs/fin-509/phase5.20a1-revision-9-candidate.json): The final revision is traceable by revision_index 7, revision_number 8 and revision_label 'Revision 8', with owner-decision application history and no retroactive changes.
- Revision 9 document fields: revision_index=8, revision_number=9, revision_label='Revision 9'.
- Revision 8 Phase 5.19 primary and diagnostic audits did not report this item (the item was then correct for Revision 8).

## REV9-A2-FINDING-02 — Clause 6.2 targets versus Clause 6.6 continuing obligations

**Source:** diagnostic 2 `0034-audit-354afa7fe7b5483d` (medium, advisory, non-blocking).

**Location / clause:** 6 and 6 (reported by the judge as "6 and 6").

**Full description:** Clause 6.2 calls the Severity 1 response and restoration times targets, while Clause 6.6 says the incident-response and restoration obligations remain in force. A party could dispute whether missing either deadline is a breach or merely a missed target.

**Contract quotes / fragments:**

> During hypercare the test environment targets 99.0% availability, a 4-hour response to every Severity 1 incident measured from the incident's registration, and restoration of every Severity 1 incident within 1 Business Day measured from the incident's registration.
> — Revision 9 Clause 6.2

> 6.6 Continuing obligations. The SLA, incident-response, restoration and defect-remediation obligations in this clause and clause 8 remain in force.
> — Revision 9 Clause 6.6

**Proposed action:** Clarify in Clause 6 whether the 4-hour Severity 1 response and the one-Business-Day restoration are binding obligations or targets, while retaining the agreed 99.0% availability target, the Severity 1 definition, classification and measurement bases, and the no-service-credit terms. This is advisory and non-blocking; the owner/legal question must still be decided before a future candidate is represented as clean.

**Origin:** newly detected existing — pre-existing wording, not introduced by Revision 9. The Clause 6 body is identical across the saved Revision 7, Revision 8 and Revision 9 candidate documents. The issue was not reported in the Revision 7 or Revision 8 primary/diagnostic audits; diagnostic 2 reported it for the first time in Attempt 02. It is therefore newly detected existing wording, not a Revision 9 regression.

**Origin evidence:**

- Clause 6 text identical in Revisions 7, 8 and 9: True
- Clause 6.2 uses 'targets' for availability, response and restoration; Clause 6.6 calls the incident-response and restoration obligations continuing and in force.
- Revision 7 and Revision 8 audit reports contain no finding on Clause 6.2/6.6.

## No double counting

REV9-A2-FINDING-01 is a single unique finding with three audit occurrences (primary 0030 high/blocking, diagnostic 1 0032 high/blocking, diagnostic 2 0034 medium/advisory). It is counted once in every total.

No finding is attributed to Attempt 01: Attempt 01 ended with a technical stop and no quality assessment or findings.
