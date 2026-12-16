# UX implementation log (UX-FIX-01 → UX-FIX-04)

Running record of what is actually implemented in the application, against the approved requirements. Mockups
and screenshots are not counted here as implementation.

| Date | Change | Evidence |
| :-- | :-- | :-- |
| 2026-12-16 | Review DTO (`sowsprint/review_dto.py`): verdict vs severity, source roles, operational state, linked evidence | 5 unit tests; #211 |
| 2026-12-16 | Audit page renders the DTO instead of raw tool output | 4 browser tests; #212 |
| 2026-12-16 | Approved terminology, experimental disclosure, four derived counters, **Export draft review** | 4 browser tests; #213 |
| 2026-12-16 | Persisted, revision-bound reviewer decisions (five actions; stale decisions never applied) | 6 unit tests; #214 |
| 2026-12-16 | Reviewer actions on the page; machine verdict and reviewer decision shown separately; stale invalidation on input change | 4 browser tests; #215 |
| 2026-12-16 | Dedicated views: Overview / Findings / Document / Evidence / History | 4 browser tests; #216 |
| 2026-12-16 | 390 px mobile evidence: original-resolution screenshots + interactive recording; overflow 0 px | docs/media/ux-fix-01/mobile/; #217 |
| 2026-12-16 | Full-screen evidence panel (`st.session_state` state, Back to findings) | 5 browser tests; #218 |
| 2026-12-16 | Contract Workspace summary from real run records (`case_summary`) | 2 tests; #220 |
| 2026-12-16 | Contract Workspace Home: two journeys, human-readable names, derived summary | `/Contract_Workspace` HTTP 200; #221 |
| 2026-12-16 | Audit setup: organisation display names, contract preview, invalid-document state | 5 browser tests; #222 |
| 2026-12-16 | Server-side source restriction (unknown customer rejected), processing state, Retry review | 4 scope tests; 5 browser tests; #223 |
| 2026-12-16 | Permission-denied and interrupted states, distinct from an operational error | 5 browser tests; #224 |

## Root-cause lesson: the missing `review_config`

Two attempts to open the evidence panel (a `st.dialog`, then a session-state switch) failed with no server or
console error. The defect was neither: `st.session_state["review_config"] = config` was missing, so on every rerun
after a review the config check saw no stored configuration, cleared the review and returned to the empty form.
**Any click after a review discarded it** — including the reviewer decision form.

**Check that a value you rely on is actually written**, not only that the branch that writes the result exists.
Two "broken" components were symptoms of one absent assignment.

## Still open

* sticky contextual action bar on mobile; evidence panel already full-screen (dedicated state, Back to findings);
* Evidence Inspector collapse/reopen preserving selection; independent panel scrolling;
* updated Home Dashboard and Contract Audit Setup;
* remaining mockups (SOW wizard, Clarification, Delivery Plan, Cases, Knowledge Base, Review & Approval, Export
  Centre, loading/empty/error/permission-denied states);
* FIN-501/502 real-stack journeys; FIN-505/506; FIN-510; **FIN-509 film waits** for the redesigned workflows.
