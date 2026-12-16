# UX-FIX-01 — final design review (2026-12-16)

**Decision: DESIGN APPROVED WITH MANDATORY IMPLEMENTATION CORRECTIONS.** The visual language, responsive card
layouts, application navigation, approval workflow presentation and manager-oriented terminology are approved.
No further comprehensive mockup iteration is required.

**Approved layouts:** Review & Approval (incomplete and ready, desktop and mobile) · Cases (mobile) · Delivery
Plan (mobile) · Export Centre (completed audit) · Reference Library (mobile) · Application Shell (desktop and
mobile). The **desktop Delivery Plan** is approved subject to the UX-01 timeline correction.

Design approval is **not** functional acceptance or release approval; the next review is against the implemented
application.

## Mandatory implementation corrections

### UX-01 — Delivery Plan timeline alignment
The desktop timeline's W1–W12 labels and milestone bars used different coordinate systems. Implement **one shared
twelve-column timeline grid**. Required positions: **M1 W1–W3 · M2 W4–W7 · M3 W8–W10 · M4 W11–W12**. Every bar
aligns exactly with its week labels. Give the timeline enough horizontal space; move ownership, dependency and
status metadata into the selected-milestone details panel if necessary. Verify at **1440 and 1024 px**.

### UX-02 — Approval workflow integrity
* Keep automated assessments, reviewer decisions and workflow statuses separate.
* A correction request stays outstanding until verified or explicitly resolved through an authorised exception.
* A correction that changes document content **creates a new revision** and requires the review again.
* Approval applies **exclusively to the exact reviewed revision**.
* Approval is prevented at **both interface and application level** while mandatory requirements are outstanding.
* Provide access to **recorded reviewer justifications**.
* Approval makes the approved document **available for export**; downloading stays a separate user action.
* Use completed-action wording: **"Correction requested"**, **"Finding confirmed"**, **"Reviewed with
  justification"**.

### UX-03 — Cross-screen data consistency
One consistent demonstration dataset across the application. The Customer Analytics Platform shows three
supported findings in Cases while its approval screen shows three different assessment categories — fix that.
Project approval, delivery execution and milestone acceptance follow a **coherent chronological sequence**.

### UX-04 — Responsive corrections
* "Supported by available evidence" badge must not overflow mobile finding cards; wrap or shorten the assessment
  labels.
* Desktop approval content area: about **70% findings / 30% approval controls**, subject to responsive behaviour.
* All essential information accessible at **390 px**; mobile card layouts preserved.

### UX-05 — Application shell
* Remove the "Mobile Navigation (390 px)" demonstration block from the production interface.
* Implement the **actual interactive mobile navigation drawer**.
* Persistent application navigation on every primary screen; keep branding, customer context, user identity and
  role. Consider a **Recent cases** section on Home.

### UX-06 — Export integrity
* Preserve the distinction between **completed contract audits** and **explicitly approved Statements of Work**.
* Downloaded PDF and DOCX reflect the correct revision, reviewer decisions and outstanding findings.
* Preserve **draft markings** for incomplete reviews and the experimental conflict-detection disclosure.
* Verify actual generated document contents.

## Implementation acceptance — next review is against the implemented application

1. Full-screen browser screenshots at **1440, 1024 and 390 px**.
2. Automated browser test results.
3. Responsive layout and overflow-check evidence.
4. Working demonstration of the complete SOW drafting and approval workflow.
5. Working demonstration of the existing-contract audit workflow.
6. Sample exported **PDF and DOCX** documents.
7. Evidence of approval invalidation after a document revision.
8. Corrected desktop Delivery Plan timeline screenshots.

Continue independent implementation and testing without waiting for another static design review. Existing
verification limitations, research conclusions and release safety restrictions remain unchanged.
