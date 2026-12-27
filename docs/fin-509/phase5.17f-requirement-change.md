# Phase 5.17F — requirement change: the only approvable revision status is `accepted`

**Date:** 2026-12-27
**Baseline commit:** `8071198` (PR #447)
**Decision owner rule:** P0, before any real human approval.
**No external write, no paid LLM call, no commit.** This document records a product-rule change and
preserves the earlier UAT results; it does not rewrite them.

## Old expectation (preserved history)

| Independent UAT | Commit | Result | `audited` expectation |
|---|---|---|---|
| PR #445 / Phase 5.16 UAT | `a4edd08` | Initially **3/12**; after Phase 5.17 remediation **12/12** (see `docs/fin-509/phase5.17-uat-remediation.md`) | `audited` was expected **approvable** when every other gate passed |
| PR #447 / Phase 5.17 UAT | `8071198` | **13/15** on Revision 7 plus synthetic states; UAT 5.16 reproduced **12/12** | `audited` was still expected approvable by the historical 5.16 test; the service implements the first option |
| PR #447 follow-up | `8071198` | **4/12** (8 failed) | The follow-up requires `accepted` only |

The prior UAT reports and the prior passing results remain part of the record. In particular, the
12/12 result for the Phase 5.16 UAT at PR #445/#447 is **not** revoked; its one historical
`audited → True` expectation is superseded by the product rule below. The independent UAT 5.16 file
now pins `audited → False`, with the reason recorded in that test.

## New product rule (Phase 5.17F, P0)

**The ONLY permitted `revision_status` for human approval is `accepted`.**

* `audited` is insufficient even when Candidate Acceptance is ACCEPTED, audit execution is PASS,
  document quality is PASS, there are no findings, no open clarifications, audit-trail integrity
  passes, the digest matches and the current numbering agrees.
* The rule is enforced at every decision point:
  1. display of the approval action (`WorkspaceCase.approvable` / `gate.revision_status`);
  2. decision save (`WorkspaceService.approve` re-reads the gate immediately before recording);
  3. publication eligibility (`evaluate_workspace_publication.gate_ok` re-evaluates the current
     gate, so changing `accepted` → `audited`/`paused`/`rejected` after an approval makes
     `gate_ok` false).
* All other mandatory gates remain in force and are not weakened: audit execution PASS, document
  quality PASS, Candidate Acceptance ACCEPTED, no unresolved primary/diagnostic findings, positive
  diagnostic audits (execution and quality), explicit primary/diagnostic audit binding, whole-store
  audit-trail integrity, current revision/numbering and zero open clarifications.
* Implementation: `src/sowsprint/workspace/status.py` (`ALLOWED_REVISION_STATUSES = {"ACCEPTED"}`,
  gate check, backend/status reason) and the existing re-check paths in
  `src/sowsprint/workspace/service.py` and `src/sowsprint/workspace/publication.py`.

## Tests updated for the new rule

* `tests/test_uat_workspace_516.py` — the historical `audited` parameter now expects `False`; the
  reason and the preserved prior result are documented in the test.
* `tests/test_phase517_uat_remediation.py` — the old `audited`-approvable test now asserts display
  block, decision-save block, no decision history and an `accepted` positive control; `audited` was
  added to the show-then-click status-change cases.
* `tests/test_phase517_workspace_gate.py` — allow-list is accepted-only; every mandatory gate test
  runs with `accepted`; a dedicated loop asserts `audited` is blocked even when all other gates pass.
* `tests/test_workspace_pr447_followup.py` — copied verbatim from the independent attachment and
  run with its frozen Revision 7 fixture. The acceptance requirement is **12/12 PASS**.

## Evidence

* Follow-up set: **12/12 passed** (no xfail/skip).
* Updated UAT 5.16: full pass with the `audited` expectation updated (12 passed).
* UAT 5.17-equivalent checks added in `tests/test_phase517f_uat_remediation.py` and the 5.17F browser
  tests cover status, completed-diagnostic display, CF-01/CF-02 counts/sources, mobile expander and
  the first-screen action.
