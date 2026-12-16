# UX-FIX-01 — review of the nine additional mockups (2026-12-16)

**Decision: approved with mandatory revisions. Final UX-FIX-01 acceptance remains pending.** The visual
direction is retained: colour palette, typography hierarchy, cards, tables, primary actions. The product is a
professional enterprise workspace for Project Managers, Delivery Managers, Business Analysts and Contract
Managers.

Do not close UX-FIX-01 until the mandatory corrections have been reviewed. Existing verification limitations,
acceptance results and safety restrictions are unchanged.

## P0 — mandatory corrections

### Review & Approval
* Visually and functionally **disable approval while reviewer decisions are outstanding**; replace the primary
  action with **"Resolve remaining findings"** when approval is unavailable.
* Outstanding finding counts must match the underlying records.
* Separate **automated assessments**, **human decisions** and **workflow statuses**.
* Remove snapshot hashes and infrastructure terminology from the default interface.
* **Separate contract auditing from SOW approval**: auditing an existing contract never authorises the contract
  and never initiates external actions.
* Preserve **revision-specific approval**; invalidate previous approvals when the document changes.

### Export centre
* Prioritise business formats: **PDF and editable Microsoft Word**.
* Move JSON and other technical formats into a **collapsed Advanced exports** section.
* Show customer, document title, revision and review status.
* Distinguish **draft review exports** from completed reviews and approved documents.
* Preserve the disclosure that automated conflict detection is experimental and may miss incompatible
  requirements. Remove developer-oriented explanatory text.

### Reference library
* Remove all references to vector stores, retrieval infrastructure and internal storage.
* Fix the **"Approved only" filter inconsistency**.
* Show customer context and document applicability.
* Restrict document-management actions by user permissions.

### Global application navigation
A consistent shell: persistent navigation, product branding, user identity and workspace context. If navigation
was excluded from the screenshots, provide full-application screenshots of the complete layout.

### Workflow consistency
All demonstration data, document revisions, finding counts, reviewer decisions, approval states and export
permissions must agree across screens. **Automated assessments are never presented as human approval.**

## P1 — required UX improvements

* **Contract review setup**: explicit upload, sample selection and preview actions; show applicable reference
  documents and their count; business language instead of infrastructure explanations.
* **Application states**: clear recovery actions for every recoverable error; separate review completion from
  export completion; actionable user messages instead of internal error terminology.
* **SOW wizard**: business-oriented sample brief; standard application font (no monospace); persistent step
  indicator; draft saving, editing and navigation between steps.
* **Clarification questions**: edit previous answers; do not block independent questions sequentially;
  appropriate controls for dates, durations and predefined choices; every question consistent with the brief.
* **Cases**: separate workflow status from automated findings; show outstanding actions and identifiable
  owners; a **New case** action and an **Assigned to me** filter; summary indicators for cases needing
  attention.
* **Delivery plan**: professional horizontal milestone timeline or compact Gantt; ownership, dependencies,
  planned dates and acceptance status; clearly selected milestone; access to acceptance evidence; summary
  metrics consistent with individual milestone states.

## Resubmission — priority screens (full-screen mockups)

1. Review & Approval — **incomplete review**.
2. Review & Approval — **ready for approval**.
3. Delivery Plan — **including the milestone timeline**.
4. Export Centre — **incomplete and completed review states**.
5. Reference Library — **corrected filtering and customer context**.
6. Cases — **including the complete application navigation**.

Responsive examples at **1440, 1024 and 390 px** for the most complex workflows. A complete redesign of all nine
screens is not required; approved components and independent improvements may continue in parallel.
