# Phase 5.3 Readiness Report — engineering readiness, no live calls

Date: 2026-12-23. Main baseline: `d3cd4be`; full suite **1674 passed, 36 skipped**; ruff, docs and public-artifact
checks clean; **no live model call in Phase 5.3**; remaining budget **$16.178111** of $24 untouched. AI-REPAIR-01
remains open; #311 open; Film V3, publication and real provisioning remain blocked; verifier FAIL 0.643 unchanged.

## 1. Commercial terms integrity

* New `review/commercial_terms.py`: compares the parent and candidate document for **payment schedule**, **acceptance
  process**, every **commercial clause** (acceptance/deemed acceptance, payment/fees/price/invoice, SLA/hypercare/
  availability/service credits, liability/exclusions/warranty) and **locked clauses**.
* `protected_terms_intact` is no longer fixed: in-cycle acceptance, approval-time acceptance, manual `revise` and the
  replay report now use the real report.
* **No locked clauses → `N/A`** and not used as evidence of integrity; locked clauses are checked when present.
* **Run B-O regression**: `commercial_terms_report(initial, opus)` is **not intact**; locked status **N/A**; clauses 7
  and 22 changed; the **§7.4 ↔ §22.2 contradiction** is detected (deemed acceptance can occur without a signed
  acceptance certificate while hypercare starts only on the certificate date).
* Clarification-triggered revision: changes to commercial conditions explicitly authorised by the customer's verbatim
  clarification answers are allowed; locked clauses, structured payment schedule and acceptance process must still be
  preserved, otherwise the candidate is rejected.
* Clarification questions in the replay report are derived from the saved audit findings via the classifier, not
  hard-coded.

## 2. Deterministic document completeness

* `SOWDocument.schedules` is part of the document model, so Critic, Workspace and Export Centre see one schedule set.
* `build_schedule_1(blueprint)` builds Schedule 1 (Delivery Blueprint) verbatim from the approved delivery blueprint
  (milestones, epics, NFR, definition of done, points); it is attached automatically only when the document references
  Schedule 1 and is idempotent. Schedule 2 (commercial/support terms not in the system) is **never invented**: it stays
  missing and produces a deterministic high finding with a clarification remediation.
* Markdown and PDF exports render the attached schedules (markdown appendix + PDF section); test added.
* Legal attaches generated Schedule 1 after drafting/repair; the critic adds missing non-derivable schedule findings
  before verdict recomputation.

## 3. Clarification workflow end-to-end (offline, deterministic)

`scripts/clarification_demo.py` → [phase5.3-clarification-demo.md](phase5.3-clarification-demo.md), clearly labelled
**OFFLINE** (mock provider, temporary store, scripted critic). Path: commercial finding at Clause 5.2 → question with
clause and reason; automatic repair stopped and approval blocked → **partial answer** stored verbatim but question stays
`partially_answered`, approval and repair stay blocked → **complete answer** stored verbatim → requirements addendum →
updated requirements (`constraints`) → new revision through the normal revision path → answer applied to the affected
clauses → fresh **mock audit with explicit PASS verdict** → Candidate Acceptance accepted the candidate; approval
remains a human decision; a reference document is not converted into agreed commercial terms. Workspace page
`demo/pages/7_Clarifications.py` calls the same store API. Open and partially answered questions block approval; only a
complete answer unlocks.

## 4. Test evidence

| Area | Result |
|---|---|
| Full suite | **1674 passed, 36 skipped** |
| Phase 5.2 attached preflight checks | **9/9** |
| Phase 5.1 attached replay controls | **14/14** |
| Phase 4 attached revision-lineage tests | **6/6** |
| Commercial terms (incl. Run B-O 7.4/22.2) | **3/3** |
| Schedule 1/completeness | **3/3** |
| Export schedules | **1/1** |
| Clarification workflow (incl. partial answer) | **7/7** |

## 5. Budget and Phase 5.4 conditions

Remaining budget: **$16.178111**. One full live run is conditionally authorised within **$6.00**, with Triage
Haiku 5.5, Architect Sonnet 5.5, Legal Opus 5.5, Tools Sonnet 5.5, Critic GPT-6.1-Terra, up to 3 automatic repairs,
up to 4 audits including a post-clarification re-audit, dry-run integrations, 0 external writes. All calls (including
retries, clarification and re-audit) count against the cap; pre-call worst-case checks stop the run before an
unaffordable call. The existing synthetic scenario is used; if commercial decisions are required the run stops and the
questions are presented through the Workspace — no answer is invented for the customer. Thresholds, critic rules and
Candidate Acceptance criteria are unchanged. On failure a root-cause analysis will be prepared. No additional live runs
are authorised.

**Verdict: Phase 5.3 engineering checks PASS (offline evidence); the single conditional Phase 5.4 live run may proceed
within its limits.**
