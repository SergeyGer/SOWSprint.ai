# UX-FIX-01 — revised design approval and implementation requirements (2026-12-16)

**The revised Review Workspace visual concept is approved.** The 1440 px desktop layout is the primary visual
reference; the 1024 px laptop layout is approved provided the Evidence Inspector can be collapsed and reopened
without losing the selected finding or document position.

Design approval is **not** final acceptance of FIN-507, FIN-508 or the release candidate. Implementation proceeds
against the real application now.

## Layout
* Independent scrolling of the document and evidence panels where appropriate.
* Reviewer actions readily accessible without scrolling through long evidence descriptions.
* Synchronise the selected section, finding, evidence and reviewer decision.
* The Evidence Inspector collapses and reopens without losing the selected finding or document position.

## Terminology and hierarchy
* **"Claims checked"** (not "Claims reviewed") — automated verification is not human review.
* Do not word a machine finding as already confirmed by a reviewer.
* **"Export draft review"** while human review is incomplete.
* Explain the difference between the number of checked claims and the number of displayed findings.
* All counters, statuses and summaries come from actual results.
* Keep the machine verdict and reviewer decision separate.

## Evidence Inspector
* Direct link to the authorised original source document.
* Exact excerpts for applicable exceptions, not only generated summaries.
* Navigation between multiple relevant evidence passages.
* Keep source version, effective date, section reference and evidence limitations.
* Technical diagnostics collapsed by default.
* Keep selected evidence when navigating between related findings and sections.
* **Absence of a detected contradiction is not proof that none exists.**

## Mobile
Dedicated mobile views — **Overview, Findings, Document, Evidence, History** — not one long stacked page.
Selecting a finding gives direct access to its evidence. Evidence opens full-screen or as a drawer. Persistent
contextual action bar. Verify at **390 px** with an original-resolution screenshot, browser tests and an
interactive recording (the supplied 259 × 2048 export does not establish 390 px behaviour).

## Experimental disclosure
Keep the Experimental Preview designation. Business-oriented disclosure in the workspace and exported reports:

> Automated findings assist human review. Conflict detection is experimental and may miss incompatible
> requirements.

No benchmark tables, model parameters or retrieval diagnostics in the primary manager-facing interface; do not
imply the verification engine passed independent quality acceptance.

## Remaining mockups (in parallel with implementation)
Updated Home Dashboard · Updated Contract Audit Setup · Draft a Statement of Work wizard · Clarification
Questions · Delivery Plan · Cases list · Knowledge Base Management · Review & Approval · Export Centre ·
Loading, empty, error and permission-denied states.

## Functional acceptance
Real document loading · authorised source selection · real verification results · dynamic management counters ·
clause/finding synchronisation · interactive evidence inspection · persisted reviewer decisions · revision-bound
approval · manager-friendly report export · 1440/1024/390 layouts · keyboard navigation and accessibility ·
loading/error/retry/recovery states. Provide screenshots, Playwright traces and executed functional tests.

**FIN-509 film waits** until the redesigned application and both primary user journeys are implemented and
verified.
