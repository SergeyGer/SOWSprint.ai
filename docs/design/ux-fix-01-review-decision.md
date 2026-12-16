# UX-FIX-01 — design review decision (2026-12-16)

**Status: conditionally approved, subject to the amendments below.** The visual direction, light palette, teal
accent, typography, document-first workspace and business presentation are approved and must be preserved.
Approval of the visual concept is **not** acceptance of UX-FIX-01, FIN-507 or FIN-508.

Implementation proceeds against the real application data; static HTML mockups, hardcoded findings and
pre-rendered screenshots are **not** functional implementation.

## Amendments

### Home
* Heading **Contract Workspace**; keep two primary journeys: **Draft a Statement of Work**, **Audit an Existing
  Contract**.
* Remove claims that a contract is enforceable or legally validated.
* Replace internal customer identifiers with human-readable business names.
* Add a management summary — **Active cases · Cases awaiting review · Cases requiring action · Completed
  reviews** — derived from real case records, never hardcoded.
* Consistent branding and navigation across screens.

### Contract audit setup — terminology
| Current | Required |
| :-- | :-- |
| Customer corpus | Applicable policies & standards |
| Authorised customer corpus | Approved reference documents |
| Synthetic contract | Sample contract |
| Run the audit | Review contract |
| Provisioning terminology | External systems and actions |

* Show meaningful contract and organisation names, not identifiers or raw filenames.
* Contract preview, customer selection, applicable policies, jurisdiction, file-validation states.
* Source restriction is enforced **server-side**, not by the UI alone.
* Changing customer, document or source **invalidates** a stale review result.
* Public demo stays restricted to approved synthetic materials; no encouragement to upload confidential
  contracts.

### Review workspace
* Add management summary under the document header: **Claims reviewed · Contradictions detected · Manual
  review required · Claims supported by available evidence** — derived, filterable.
* Synchronise outline, selected clause, selected finding and Evidence Inspector; selecting a finding navigates
  to and highlights the clause.
* Distinguish **automated verification complete** from **human review complete** — e.g. *"Review incomplete —
  2 findings require action"*.
* Fix clipped branding/navigation in the desktop mockup.

### Evidence Inspector
* Must not require scrolling below the whole document: desktop side panel, laptop drawer, mobile full-screen.
* Show: source document title, section/paragraph, version and effective date, exact excerpt, relevance,
  conditions/exceptions, limitations.
* Retrieval scores, chunk ids, model names and token usage stay outside the primary interface (optional
  collapsed diagnostics).
* Never imply every finding has evidence; missing/insufficient evidence is stated explicitly.
* Conflict detection stays labelled **experimental**.

### Reviewer actions
* **Confirm finding** (replaces "Accept finding"), plus **Request correction**, **Refer to specialist**,
  **Dismiss finding with reason**, **Mark as reviewed with reason**.
* Persist reviewer identity, decision, reason, timestamp, document revision; preserve the machine verdict
  separately.
* Confirming a finding never approves the obligation and never authorises provisioning.

### Operational states — distinct designs
Empty · Processing · Successful review with unresolved findings · Completed human review · Retrieval/service
failure · Invalid document · Permission denied · Interrupted operation and retry. A failed or incomplete
verification is never a completed audit. No design annotations in the product interface.

### Mobile
No horizontal overflow; wrapping badges; readable long names; accessible navigation; full-screen evidence;
all permitted reviewer actions; fixed bars that do not obscure content; touch targets and keyboard access.
Verify implementation at **1440, 1024 and 390 px**.

### Additional required mockups
1. Draft a Statement of Work wizard
2. Clarification questions
3. Delivery plan and milestones
4. Review & approval
5. Export centre
6. Knowledge base management
7. Cases list
8. Loading, empty and error states
9. Review workspace at 1024 px

The drafting journey stays a first-class capability. Delivery plan is a professional management view of
milestones, deliverables, dependencies and acceptance criteria. Export centre gives manager-friendly PDF and
applicable document/spreadsheet outputs; JSON may stay an advanced technical export.

### Design system
Shared typography, spacing, cards, tables, controls, semantic status colours, focus states, navigation and
responsive layouts — across the full application **and** the public Streamlit demonstration. No default
framework styling, raw JSON, debug tables or exposed implementation terminology in the primary interface.

## Sequencing

* Additional mockups and the corrected workbench are submitted for review **before final UI acceptance**.
* **Do not record the FIN-509 product film** until the redesigned application is implemented and its actual
  interactive workflows are verified.
* Mandatory security, isolation, revision-bound approval and deterministic safeguards are unchanged; the failed
  verifier acceptance stays documented; no new verifier research is authorised.
* Routine design and implementation decisions do not require further approval.
