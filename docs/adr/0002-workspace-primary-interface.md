# ADR 0002 — The Workspace is the primary product interface; Chainlit is the legacy conversational interface

* Status: **accepted** (product decision #261, 2026-12-17)
* Supersedes the implicit assumption that approval is exercised through Chainlit

## Context

Two interfaces exist: the redesigned Workspace (Contract Workspace, Cases, Delivery plan, Review & approval,
audit page) and the Chainlit conversational application. Reviewer decisions, finding resolution and approval were
being built twice; the audit gate and the reviewer-decision gate are different things (the audit gate already
requires zero blocking findings). The legacy flow has no reviewer-decision UI, so wiring `review_outstanding`
there without one would block every approval.

## Decision

**Option B — approved.**

* The **Workspace is the primary product interface**: SOW creation/editing, clarification, contract audit,
  evidence review, finding resolution, reviewer decisions, revisions, approval, delivery planning, export,
  reference library, external integration controls. It must provide the complete end-to-end experience without
  requiring Chainlit.
* **Chainlit is retained as a legacy conversational interface**: existing supported functionality, security and
  compatibility fixes, no new independent approval workflows, no separate comprehensive redesign. When formal
  reviewer decisions or approval are required, users are directed to the Workspace case, preserving customer,
  document revision, run identity and review information.
* **Shared server-side enforcement.** Every publication and provisioning path enforces the same requirements
  regardless of the interface: `review_outstanding_for_run` → `GraphState.review_outstanding` →
  `evaluate_publication`. Missing, unavailable, stale or uninitialised review information is **never** treated as
  zero outstanding findings; where a legacy path cannot establish the review state, publication and provisioning
  stay blocked. Contract audits never approve or provision.
* **Legacy approval never independently grants final publication or provisioning authority.**
* External provisioning requires its own separate explicit confirmation.
* Documentation presents the Workspace as the default interface; Chainlit is documented under "Legacy
  conversational interface" with its capabilities and limitations.

## Non-goals

* A second complete reviewer-decision interface in Chainlit.
* Removing Chainlit or breaking its supported integrations.

## Consequences

* Reviewer-decision work continues only in the Workspace.
* The producer/consumer hooks remain in place and must be connected on every publication path; tests must show no
  interface can bypass them.
* README, Wiki, Quick Start, screenshots, demos and release notes are re-oriented to the Workspace.

## Verification (mandatory regression tests)

1. Outstanding findings block publication through both interfaces.
2. A legacy approval cannot bypass Workspace review requirements.
3. Missing review state blocks publication.
4. Document modification invalidates previous approval.
5. Reviewer decisions remain consistent across interfaces.
6. Completed, authorised Workspace approval enables eligible publication subject to all other gates.
7. External provisioning still requires separate explicit confirmation.
