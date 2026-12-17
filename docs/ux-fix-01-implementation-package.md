# UX-FIX-01 — implementation acceptance package

Status on 2026-12-17, against the final design decision. This package maps each required acceptance item and each
mandatory correction to evidence in the repository, and states what is **not** done yet.

## Required acceptance evidence

| # | Required | Evidence | Status |
| :-- | :-- | :-- | :-- |
| 1 | Full-screen browser screenshots at 1440, 1024 and 390 px | `docs/media/ux-fix-01/implemented/`: audit `overview-*`, `findings-*` (3 widths); `cases-1440/390`; `delivery-1440/1024/390`; `approval-incomplete-1440/390`, `approval-ready-1440`; `workspace-1440/390`, `workspace-390-drawer` | **Present** for these screens; Reference Library and Export Centre have no implemented screen yet |
| 2 | Automated browser test results | `tests/test_audit_page.py` (5 passed), `tests/test_workspace_pages.py` (8 passed): overflow, timeline alignment, approval gating, correction outcome persistence | **Present** |
| 3 | Responsive layout and overflow checks | overflow 0 px measured in every captured screen (audit 3 widths, cases 1440/390, delivery 3 widths, approval 1440/390, workspace 390); asserted in browser tests | **Present** |
| 4 | Working demonstration of the complete SOW drafting and approval workflow | drafting: `demo/streamlit_app.py` Generate captured at 1440 (`sow-drafting-1440.png`); approval: implemented and browser-tested on `Review_Approval` (gating, recording, invalidation). **Not yet**: a single uninterrupted run from the drafting screen through clarification to approval; the Chainlit flow is not yet gated by `approval_allowed` | **PARTIAL** |
| 5 | Working demonstration of the existing-contract audit workflow | audit page: review a contract, counters, findings, evidence panel, reviewer decisions + correction outcomes, PDF/DOCX export; browser tests | **Present** |
| 6 | Sample exported PDF and DOCX documents | `docs/media/ux-fix-01/exports/`: draft/completed reports; `page-draft-review.{pdf,docx}` downloaded from the running page and content-checked | **Present** |
| 7 | Evidence of approval invalidation after a document revision | unit: `document_revision` / `revision_change` / `approval_allowed` stale-revision test; `ApprovalLedger` is revision-bound; browser test: the earlier approval for Revision 1 is shown as **no longer valid for Revision 2**, and after the correction is verified and approval recorded it reads **Approved for Revision 2**, with the Revision 1 warning still shown; screenshot `approval-approved-rev2-stale-rev1-1440.png`. The changed revision is represented by the dataset (prior approval on Revision 1, current Revision 2), not by editing a document in the browser | **Present (dataset-represented)** |
| 8 | Corrected desktop Delivery Plan timeline screenshots | `docs/media/ux-fix-01/implemented/delivery-1440.png`, `delivery-1024.png`; bar-edge alignment 0.0 px at 1440 and 1024; browser test within 1.5 px | **Present** |

## Mandatory corrections

| Item | Status |
| :-- | :-- |
| UX-01 timeline alignment | **Done** — shared 12-column grid, alignment 0.0 px at 1440 and 1024, measured and asserted |
| UX-02 approval workflow integrity | **Mostly done** — counters, correction lifecycle, revision-bound approval, automated blocking findings, recorded justifications, completed-action wording, approval page gating, persistence; **open**: threading `review_outstanding` from reviewer decisions into `evaluate_publication` in the SOW flow (tracked in #261); the policy hook `review_incomplete` is in place but no call site passes a non-zero count yet; browser scenario for approval invalidation is covered via the dataset |
| UX-03 cross-screen consistency | **Done** — one dataset (`sowsprint/demo_data.py`), counters derived from the same findings, consistency tests; Cases, Delivery Plan, Review & Approval render from it |
| UX-04 responsive corrections | **Partial** — 70/30 approval layout is a 7/3 column split; overflow is 0 at 390; no overflowing "Supported by available evidence" badge observed in the audit page (it renders as a metric label) |
| UX-05 application shell | **Done** — persistent sidebar shell with branding, workspace, user + role; real interactive mobile drawer evidenced at 390 px; Recent cases on Home |
| UX-06 export integrity | **Done** — PDF/DOCX reflect revision, decisions, outstanding findings, draft marking, disclosure; actual downloads content-checked; audit vs approved wording separated |

## What this package does not claim

* UX-FIX-01 is **not closed**: the mandatory corrections are reviewed by the owner against this evidence first.
* FIN-507, FIN-508 and the release candidate are **not accepted** by this package.
* The failed verification acceptance (**FAIL 0.643**) is unchanged; no threshold was lowered; no verifier
  research was added.
* The SOW drafting demo is the offline Streamlit demo; the Chainlit approval flow is not yet gated by
  `approval_allowed`.

## Scope of the reviewer-decision gate (recorded with #261)

The generated-SOW audit gate and the reviewer-decision gate are not the same thing:

* the audit gate (`AUDIT_FAILED`) already requires **zero blocking findings**; a draft that passes has none left to decide, and a draft that fails is stopped by the audit gate before any reviewer-decision count matters;
* the redesigned workspace enforces the full rule -- every finding needs a recorded decision, a correction stays open until verified or covered by an authorised exception, approval is bound to the revision, and the application-level hook (`review_outstanding` -> `evaluate_publication`) exists;
* the **Chainlit legacy flow has no reviewer-decision UI**. Passing `review_outstanding` there without one would block every approval, including advisory findings the audit accepted.

**Proposed scope:** the Chainlit legacy flow keeps the audit gate; reviewer decisions before provisioning belong to the redesigned workspace. The producer (`review_outstanding_for_run`) and consumer (`GraphState.review_outstanding`) stay in place for whichever flow adopts them. The decision on this scope is open with the owner (#261).


## Shared approval/publication enforcement (ADR 0002, #267, #268)

| Piece | State | Evidence |
| :-- | :-- | :-- |
| Policy block `review_incomplete` when reviewer decisions are outstanding | in `main` | `evaluate_publication`, `tests/test_review_workflow.py` |
| Policy block `review_state_missing`; `review_outstanding=None` is **never** zero | in `main` | `evaluate_publication`, regression tests |
| `GraphState.review_outstanding` defaults to `None`; approval and tool nodes pass the raw value | in `main` | `sowsprint/agents/state.py`, `nodes.py`; provisioning rehearsal sets `0` explicitly |
| `workspace_review_state` returns 0 only for decided findings + recorded approval of the exact run and snapshot digest; everything else is `None` | in `main` | `sowsprint/review/sow_review.py`, `tests/test_sow_review.py` |
| Approval node derives `review_outstanding` from the Workspace records; legacy `approve_contract` writes neither decisions nor approvals | in `main` | `sowsprint/agents/nodes.py` (#277) |
| Workspace ledgers keyed by `(run_id, digest)` | in `main` | `demo/pages/5_Review_Approval.py`, `sowsprint/demo_data.py`; browser tests |
| Authorised Workspace approval enables publication subject to other gates; the same records do not cover another digest | in `main` | `tests/test_sow_review.py` |
| Workspace can produce those records for a **real run** (shared run id + snapshot digest from the graph; SOW case created from a run) | **OPEN (#266)** -- the demo run ids/digests are placeholders; the SOW drafting flow in the Workspace does not create a case from a run yet |
| Outstanding findings block publication through both interfaces; legacy approval cannot bypass; missing review state blocks; modification invalidates approval; decisions consistent across interfaces; Workspace approval enables eligible publication; provisioning needs separate confirmation | **PARTIAL** -- unit/regression tests exist for the first three and for eligible publication; the cross-interface and provisioning-confirmation cases are covered by the existing policy tests and the rehearsal script, but not yet end to end through the Workspace |

No alternative execution path is known that bypasses the review state: `evaluate_publication` blocks on `None` at
every call site, and the legacy action does not write the records the gate looks up.
