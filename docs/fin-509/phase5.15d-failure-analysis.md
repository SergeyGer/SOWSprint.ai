# Phase 5.15D — why the Revision 5 findings existed earlier

**The one authorised Revision 5 audit returned FAIL. No further paid calls were made. This is
an offline failure analysis, not a repair and not a new audit.**

The Revision 4 defects were removed and the B10–B12 decisions were applied deterministically,
but the Revision 5 audit found five further findings (one high/blocking, three medium, one low).
Four are pre-existing gaps in the drafting that earlier audits had not surfaced; one is a
regression introduced by the Revision 5 Blueprint-version synchronisation.

| # | Finding | Severity | Origin | Why it existed / why earlier audits missed it |
|---:|---|---|---|---|
| 1 | `5; Schedule 1, SOWB-13`: individual M4 story acceptances need a timed procedure before the M4 pack | high (blocking) | **Newly detected existing** | SOWB-13's `GIVEN all prior synthetic stories are accepted` criterion and Clause 5's milestone-pack-only review procedure pre-dated Revision 5. The B12 simulation fixed the Hypercare-start circularity but did not create a timed individual-story acceptance process. The Revision 4 audit's three findings did not reach this issue; earlier audits focused on liability, reconciliation, retention and acceptance-pack structure. |
| 2 | `2`: Clause 2.1 still incorporates Blueprint version 1.0.0 while the baseline says 1.1.0 | medium | **Introduced regression** | Revision 5 advanced the Blueprint to v1.1.0 and synchronised Clause 3, the executive summary and Schedule 1, but did not synchronise the Clause 2.1 version reference. This is a Revision 5 regression, not a pre-existing defect. The cross-surface check compared the Blueprint metadata, Clause 3 and Schedule 1, but did not scan every textual Blueprint-version reference. |
| 3 | `3; schedule_basis`: delivery weeks from kick-off conflict with shifting later milestones after acceptance reviews | medium | **Newly detected existing** | Clause 3.1's counting rule and schedule_basis already contained the delivery-week/elapsed-week tension in Revision 4. A related schedule ambiguity was flagged in Revision 1; the Revision 3 counting rule reduced it but did not resolve the literal M2 example. The new checks did not include calendar arithmetic. |
| 4 | `5`: final deemed acceptance timing if the final pack is submitted before M4 acceptance | medium | **Newly detected existing** | Clause 5.5 and the Clause 5.2–5.4 review mechanism predated Revision 5. Neither the Revision 4 audit nor the B12 work addressed the case where the final-pack review clock expires before M4 acceptance. |
| 5 | `4; 15`: "non-cancellable" third-party costs in Clause 4.1 versus "non-refundable" in Clause 15.3/Schedule 2 | low | **Newly detected existing** | The two adjectives coexisted in Revision 4 and earlier. The Revision 5 payment-consistency check compared amounts, percentages, triggers and schedules, not expense terminology. |

## Why the new deterministic checks did not prevent them

The five Phase 5.15B checks cover dependency cycles, payment-term consistency, financial
deadlines, previously resolved defects and Blueprint/SOW/evidence/PDF cross-surface consistency.
They are narrow, text-and-structure predicates:

- they do **not** verify that an acceptance procedure exists for every pre-condition on which a
  story depends;
- they do **not** scan every clause for an obsolete Blueprint version (the Clause 2.1 miss);
- they do **not** resolve calendar arithmetic between delivery weeks and review periods;
- they do **not** test final-pack deemed-acceptance ordering before M4 acceptance; and
- they do **not** normalise the adjective used for reimbursable third-party costs.

These are real gaps in the deterministic coverage, not threshold or severity weaknesses. They
must be addressed in a separately authorised repair; no such repair or second audit was
attempted here.

## Audit-created clarifications

The failed audit created two new Scenario B clarification requests, which remain open:

- `clar-3de6027021e7a282` — `5; Schedule 1, SOWB-13` individual M4 story-acceptance procedure.
- `clar-11d9a3a2664814fe` — `4; 15` non-cancellable vs non-refundable third-party costs.

They were not answered or invented. The two B10/B11 clarifications closed in Phase 5.15A remain
closed, and the five historical clarification rows remain unchanged.

## Outcome and stop rule

Revision 5 is persisted **rejected** with parent lineage to Revision 4. Candidate Acceptance is
**REJECTED** because the candidate introduces one new blocking finding. Human approval remains
**NOT_REQUESTED**; publication remains **NOT_ELIGIBLE**. The run is failed at current_version 5.
The Phase 5.15D authorisation (one fresh full audit, USD 3.00 cap, zero Legal calls, zero LLM
repairs, zero full regenerations, zero external writes) is exhausted by the one call. No repair,
retry, second audit or customer contact was attempted.
