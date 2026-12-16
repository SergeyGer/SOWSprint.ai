# UX-FIX-01 — second design review decision (2026-12-16)

**Decision: PARTIAL APPROVAL — implementation may proceed.** The visual direction, palette, typography, cards and
enterprise layout are approved; no further comprehensive redesign is needed. Design approval is **not** functional
acceptance or release approval.

## Approved for implementation

* **Export Centre** — incomplete review, 1440 and 390 px.
* **Reference Library** — 1440 px.

## Conditionally approved for implementation

* **Cases** — 1440 and 1024 px. Corrections: automated-assessment counts consistent with the review screen and
  document revision; restore workflow-status filtering; realistic fictional employee names and roles in demo
  data; improve the summary-card layout at 1024 px; keep automated findings distinct from outstanding human
  actions.
* **Delivery Plan** — 1440 and 1024 px. Corrections: the W1–W12 labels align exclusively with the chart plotting
  area; every milestone bar starts and ends at its actual scheduled week; consistent status colours; distinguish
  planned, active, accepted and blocked milestones; keep the demonstration timeline consistent between SOW
  approval and project execution.

## Mandatory corrections before approval

### P0-01 — Review and approval workflow
The incomplete review shows **two outstanding findings while reporting one** — the counter must be fixed, and
the model must separate:

* **Awaiting reviewer decision**
* **Awaiting correction**
* **Resolved findings**
* **Total outstanding findings**

A recorded reviewer decision does **not** automatically resolve a finding. A correction request stays **open**
until the correction is verified, or an authorised exception is explicitly recorded with justification. The
**"Resolve remaining findings"** action must be **enabled while outstanding findings exist**. Approval stays
unavailable until every mandatory condition is met, enforced in **both interface and application logic**.
Revision-specific approval and invalidation after document changes are preserved.

### P0-02 — Audit and approval separation
The completed export screen labelled an audited contract as *approved*. For existing-contract audits use:
**Review complete**, **Completed review report**, **Reviewed contract**, **Reviewer decisions**. *Approved
document* is reserved for a document that completed an explicit authorised approval workflow. **Completing an
audit never approves the original contract.**

### P0-03 — Mobile responsiveness
The 390 px layouts for **Review & Approval (both states), Cases, Delivery Plan and Reference Library** are
rejected: important columns, statuses, actions and chart content extend beyond the viewport. Replace wide desktop
tables with responsive cards, stacked fields and expandable details; all essential information and primary
actions must be reachable **without horizontal page scrolling**. The mobile approval screen must show reviewer
decisions and outstanding findings **before** the approval action.

### P0-04 — Global navigation
Provide a full-application screenshot demonstrating: SOWSprint.ai branding, persistent desktop navigation,
mobile navigation, dashboard access, current user and role, workspace context — uncropped.

### P1-01 — Manager-facing language
Remove implementation commentary from the normal interface, e.g. "The primary action below is not approval.",
"Counts are derived from the recorded decisions.", "Automated assessment, human decision and workflow status are
separate.", technical provisioning explanations. Keep the user-facing disclosure that automated conflict detection
is experimental and may miss incompatible requirements.

## Required resubmission (only these)

| Screen | Widths |
| :-- | :-- |
| Review & Approval — incomplete | 1440, 390 |
| Review & Approval — ready | 1440, 390 |
| Export Centre — completed audit | 1440 |
| Cases | 390 |
| Delivery Plan — corrected timeline | 1440, 390 |
| Reference Library | 390 |
| Full application shell | 1440, 390 |

Before closing UX-FIX-01, verify the implemented workflows with browser-based tests at **1440, 1024 and 390 px**:
overflow checks, approval restrictions, revision changes, export labelling and consistent finding counts.
