# Phase 5.20B · Revision 9 · Attempt 02 — discrepancy analysis

## (a) Real document defects

- **REV9-A2-FINDING-01** (high, blocking, new regression): Schedule 1 Definition of Done still requires Revision 8; the candidate is Revision 9 and Clause 5.1 applies that DoD to M4/Final Acceptance.
- **REV9-A2-FINDING-02** (medium, advisory, newly detected existing): Clause 6.2 calls response/restoration times targets while Clause 6.6 treats the corresponding obligations as continuing.

## (b) Possible false positives

None identified. Both findings have direct contract text and were analysed against the Revision 7/8/9 candidates. No finding is dismissed. Diagnostic 2's medium rating of the shared DoD finding is a severity/acceptance divergence, not a false positive: diagnostic 2 still records document quality FAIL.

## (c) Owner / legal questions

- **OD-A2-1**: Authorise (or decline) an explicit variation to align the fixed Blueprint and Schedule 1 Definition of Done with Revision 9 (index 8, number 9, label 'Revision 9'), preserving Revision 8 as historical. No repair, new revision or paid call is authorised by this finalization.
- **OD-A2-2**: Decide the Clause 6 legal question: are the 4-hour Severity 1 response and one-Business-Day restoration binding obligations or targets, and how should Clause 6.2 be reconciled with Clause 6.6? Preserve availability, severity classification, measurement and no-service-credit terms.
- **OD-A2-3**: Decide whether to authorise any further cycle (new revision, correction or further three-call attempt). Attempt 02 made exactly three calls; no retry, repair, regeneration, approval, publication, provisioning, Jira, Notion, Film, verifier or customer contact follows automatically.

## Judge discrepancies

- **candidate_acceptance_split**: Primary and diagnostic 1 REJECT; diagnostic 2 ACCEPTS. Same frozen revision, same obligations.
- **severity_discrepancy**: The shared DoD defect is high/high/medium; diagnostic 2's medium rating turns it advisory while still recording document quality FAIL.
- **finding_count_mismatch**: Counts 1/1/2; only diagnostic 2 reports Clause 6.2/6.6 ambiguity.

## Wording errors

- **REV9-A2-FINDING-01** (Schedule 1 Definition of Done; Clause 5.1): The Definition of Done hard-codes the prior revision fields (revision_index 7, revision_number 8, label 'Revision 8') while the current candidate declares index 8, number 9, label 'Revision 9'. Proposed: Owner-authorised variation plus blueprints/Schedule 1 alignment to Revision 9.
- **REV9-A2-FINDING-02** (Clause 6.2 and Clause 6.6): 'Targets' in 6.2 versus continuing 'obligations' in 6.6 leaves the consequence of a missed response/restoration time unclear. Proposed: Clarify whether the times are binding obligations or targets without changing the agreed commercial terms.

## Proposed deterministic fix for the next cycle

- Add a deterministic release check that every final-revision field in Schedule 1 Definition of Done (index, number, label) equals the saved document's revision fields, and fail the build on any mismatch. (next owner-authorised candidate/cycle; authorised now: False)
- Add a deterministic wording check that compares Clause 6.2 ('targets') with Clause 6.6 ('obligations remain in force') and requires an explicit owner/legal answer before a future candidate is marked clean. (next owner-authorised candidate/cycle (or legal clarification); authorised now: False)

## No automatic next cycle

Attempt 02 did not satisfy the owner-authorised all-three-pass gate. Revision 9 remains rejected. No paid call, retry, repair, new revision, approval, publication, provisioning, Jira, Notion, Film, verifier or customer contact was made after the three calls.

A further cycle requires an explicit owner decision and, if protected Blueprint wording is changed, an explicit variation. No paid call, retry, repair, regeneration, approval, publication, provisioning, Jira/Notion, Film, verifier or customer contact was made here.
