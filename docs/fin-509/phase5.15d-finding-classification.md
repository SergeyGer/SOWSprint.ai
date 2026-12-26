# Revision 5 audit — finding origin classification (post-audit analysis)

**The one authorised audit is FAIL. This artifact is an offline classification of its five findings, not a new audit and not a repair.**

## Revision 4 findings — resolved in Revision 5

| Location | Status | Verification |
|---|---|---|
| 5; Schedule 1, SOWB-13 | **Resolved** | absent from the Revision 5 audit and the deterministic resolution check confirms the specific defect is removed |
| 4; payment_schedule.P1 | **Resolved** | absent from the Revision 5 audit and the deterministic resolution check confirms the specific defect is removed |
| 15 | **Resolved** | absent from the Revision 5 audit and the deterministic resolution check confirms the specific defect is removed |

The live Candidate Acceptance tracker conservatively marked the P1 finding as Uncertain because a new unrelated finding shared Clause 4. Deterministic resolution checks and the absence of the P1 offline-demonstration defect from the Revision 5 audit confirm all three Revision 4 findings are Resolved. The historical audit and Candidate Acceptance result are not rewritten.

## Revision 5 findings — origin

| Location | Severity | Status | Rationale |
|---|---:|---|---|
| 5; Schedule 1, SOWB-13 | high | **Newly detected existing** | the audited wording already existed in the parent revision but was not reported in the previous audit |
| 2 | medium | **Introduced regression** | the audited wording was absent from the parent revision; the candidate introduced it |
| 3; schedule_basis | medium | **Newly detected existing** | the audited wording already existed in the parent revision but was not reported in the previous audit |
| 5 | medium | **Newly detected existing** | the audited wording already existed in the parent revision but was not reported in the previous audit |
| 4; 15 | low | **Newly detected existing** | the audited wording already existed in the parent revision but was not reported in the previous audit |

Summary: {'revision_4_resolved': 3, 'revision_5_newly_detected_existing': 4, 'revision_5_introduced_regression': 1, 'revision_5_persisting': 0, 'revision_5_uncertain': 0, 'revision_5_total': 5}.
