# Phase 5.17F — Final Workspace UAT remediation report

**Baseline:** `8071198` (PR #447), Scenario B **Revision 7** (frozen digest
`873c1b5fcfd6432a95a6ef4344d8c94824518608c0d8b037ad7eda367eb3d94b`)
**Date:** 2026-12-27
**Status:** complete; changes left uncommitted; **no commit, paid LLM call, approval, publication,
provisioning, Jira/Notion, Film, verifier, customer contact or external write** was performed.
**External writes: 0.**
The parallel Phase 5.18 Revision 8 work (`data/scenario_b_live` / `scenario_b*` files) was not
modified; the real Workspace remains pinned to Revision 7.

## 1. Owner rule change (P0) — the only approvable revision status is `accepted`

Full record: [`phase5.17f-requirement-change.md`](phase5.17f-requirement-change.md).

| Record | Result | Prior `audited` expectation |
|---|---|---|
| Independent PR #445 / Phase 5.16 UAT | **3/12** initially; **12/12** after Phase 5.17 remediation | `audited` expected approvable when all other gates passed |
| Independent PR #447 UAT | **13/15** (Rev7 + synthetic); UAT 5.16 reproduced **12/12** | historical test still expected `audited → True` |
| PR #447 follow-up at `8071198` | **4/12** (8 failed) | requires `accepted` only |

The earlier results and reports are preserved unchanged. The one historical 5.16 expectation was
updated in `tests/test_uat_workspace_516.py` with the reason and a pointer to the requirement-change
record; the Phase 5.17 test that explicitly allowed `audited` was rewritten with an `accepted`
positive control and an `audited` show-then-click block.

* `ALLOWED_REVISION_STATUSES = {"ACCEPTED"}` in `src/sowsprint/workspace/status.py`.
* Enforced at **display** (`WorkspaceCase.approvable`), **decision save** (`WorkspaceService.approve`
  re-reads the gate immediately before recording) and **publication eligibility**
  (`evaluate_workspace_publication.gate_ok` recomputes the gate, including after `accepted` →
  `audited`/`paused`/`rejected`).
* All other mandatory gates are unchanged and not weakened.
* Follow-up checks `test_audited_is_not_ready_for_approval`,
  `test_status_rechecked_when_approver_clicks[audited]`,
  `test_publication_rechecks_revision_status[audited]` and `test_accepted_positive_control` pass.

## 2. P1 — diagnostic audit completion vs document-quality result

`audit_binding.AuditResult` now separates:

* `executed` / `complete` — audit execution finished successfully (`PASS`);
* `positive` / `passed` — completed **and** document quality `PASS` **and** Candidate Acceptance
  `ACCEPTED`.

`AuditBindingVerification` exposes `diagnostics_executed`, `diagnostics_positive` and
`diagnostic_execution_detail` / `diagnostic_quality_detail`. The gate has separate
`diagnostic_audit_execution` and `diagnostic_audits` checks; negative quality, missing mandatory
results, `ERROR`, `INCOMPLETE`, missing diagnostic audits and unresolved diagnostic findings still
block approval with a specific reason.

Revision 7 display and report now state:

| Audit | Audit execution | Document quality | Findings | Revision approval |
|---|---|---|---|---:|
| Primary 0016 | PASS | FAIL | 1 | BLOCKED |
| Diagnostic 0018 | PASS | PASS | 0 | BLOCKED |
| Diagnostic 0020 | PASS | FAIL | 2 | BLOCKED |

For 0020 the reason is **“Audit completed. Document quality FAIL. 2 findings.”** — no
“diagnostic audit incomplete” remains in the service `status_reason`, gate reasons, Workspace UI or
PDF/Word review report.

Tests: `test_completed_audit_is_not_incomplete`,
`test_report_distinguishes_execution_from_quality` (both formats), plus new
`test_rev7_diagnostic_0020_is_completed_quality_fail_not_incomplete`,
`test_diagnostic_execution_error_or_incomplete_blocks` (FAIL/ERROR/INCOMPLETE),
`test_negative_quality_or_missing_mandatory_result_blocks` (FAIL/ERROR/INCOMPLETE quality and
REJECTED/NOT_EVALUATED/ERROR acceptance) and `test_missing_diagnostic_audit_blocks_with_specific_reason`.

## 3. P1 — consolidated findings and report completeness

* Revision 7 has **2 unique consolidated findings** (CF-01 reported by primary 0016 and diagnostic
  0020; CF-02 reported by diagnostic 0020). The first-screen headline, “At a glance” metric and
  consolidated section all show the unique count **2**, not the primary-only 1, with source entry
  ids and a direct **“Open consolidated findings — 2 unique”** / **“Jump to consolidated findings”**
  control.
* The primary audit's findings remain separately readable in the UI, the Three audits tab and the
  export (`Findings — primary audit` plus per-audit results).
* PDF and Word now include: separate primary/diagnostic audit results with execution, quality,
  acceptance and finding counts; CF-01 with sources **0016 and 0020**; CF-02 with source **0020**;
  full descriptions from every member audit, clause/locations and remediation recommendations;
  and one **“Outstanding findings: 2 (unique consolidated findings; not double-counted)”** line.
  CF-01 appears once as a consolidated row and is not double-counted.
* Implemented in `src/sowsprint/workspace/export.py`, `src/sowsprint/review/report.py`,
  `src/sowsprint/workspace/insights.py` (display data) and `demo/pages/6_Run_Approval.py`.
* Tests: `test_report_describes_both_unique_issues` (PDF/DOCX),
  `test_rev7_has_two_unique_findings_with_sources_and_primary_separate`,
  `test_report_has_both_unique_findings_sources_clauses_remediation_and_no_double_count`
  (PDF/DOCX) and the browser CF-01/CF-02 source checks.

## 4. P1 — trusted server-side authorization context

Draft issue text and remaining scope:
[`phase5.17f-authorization-task.md`](phase5.17f-authorization-task.md) (the lead will create the
GitHub issue).

* Added `src/sowsprint/workspace/auth_context.py`: roles are resolved from the trusted server-side
  `SOWSPRINT_AUTH_USERS` account store and bound to the user identity.
* `WorkspaceService` writes (approve, reject, clarification answer, provisioning confirmation)
  authorize from that trusted context; a role claim that exceeds the account's trusted roles is
  rejected (`TrustedRoleClaimError`), unknown identities are rejected
  (`UnauthenticatedDecisionError`), and a **non-synthetic** contour without a trusted context fails
  closed (`TrustedAuthContextError`). The trusted role string is recorded.
* `evaluate_workspace_publication` re-binds a real approval actor to the trusted account store and
  refuses unknown actors, forged role claims and non-Approver accounts.
* Synthetic fixtures keep the documented explicit-claim fallback only when no trusted store is
  configured, preserving the independent follow-up tests. A synthetic contour with a configured
  store is bound to it too.
* Tests: `test_forged_approver_claim_with_viewer_identity_is_rejected`,
  `test_provisioning_authorizer_claim_mismatch_is_rejected`,
  `test_unauthenticated_and_unknown_identity_are_rejected`,
  `test_real_contour_requires_trusted_context_and_publication_rebinds_identity` (includes a forged
  ledger row on the real publication path). Existing role tests were not weakened.
* Residual limitation (session proof at the service boundary) is documented as a separate task.

## 5. UX — first screen and mobile expander

* First thing on the page: compact mode marker
  (`SYNTHETIC TEST STATE (mode: SYNTHETIC_TEST_STATE)` or `REAL SCENARIO B REVIEW CONTOUR
  (mode: real)`), document status/business label, unique consolidated findings count, next
  available action and the jump to consolidated findings. The Full SOW remains the last tab.
* On 390 px the long storage / roles / technical-limitations prose moved into the collapsed
  **“About this Workspace — storage, roles and technical limitations”** expander; the mode marker
  stays visible. Desktop remains usable with the same layout.
* The blocked-revision next step states the available action and gate reason instead of offering a
  disabled approval without explanation; the decision panel still shows a disabled Approve.
* Tests: `tests/test_phase517f_workspace_browser.py` desktop + 390 px (first-screen status, unique
  findings, mode marker, collapsed long text, action, jump, per-audit display, CF sources); all
  existing desktop/mobile Workspace browser suites also re-run.

## 6. Test evidence

| Check | Result |
|---|---|
| `tests/test_workspace_pr447_followup.py` (copied verbatim, SHA-256 matches attachment) | **12/12 passed** (baseline at `8071198`: 4 passed / 8 failed) |
| Updated `tests/test_uat_workspace_516.py` (audited → False documented) | **12/12 passed** (prior 12/12 preserved; only the withdrawn expectation changed) |
| `tests/test_phase517f_uat_remediation.py` (new UAT 5.17-equivalent checks) | **23 passed** |
| `tests/test_phase517f_workspace_browser.py` (desktop + 390 px) | **4 passed** |
| UAT 5.17-equivalent logical checks (report §1–§5) | **15/15 covered** |
| Updated workspace/unit suites: `test_phase517_uat_remediation.py`, `test_phase517_workspace_gate.py`, `test_phase517d_audits.py`, `test_phase517e_workspace.py`, `test_phase516d_workspace.py`, `test_phase515c_workspace_review.py`, `test_uat_workspace_516.py`, follow-up | **151 passed** (combined run) |
| Browser suites: `test_phase517e_workspace_browser.py` (9), `test_phase517f_workspace_browser.py` (4), `test_phase517_uat_remediation_browser.py`, `test_phase516d_workspace_browser.py`, `test_phase515c_workspace_browser.py` | all passed; full-suite result below |
| Full isolated suite `.venv/bin/python -m pytest tests/ -o addopts="" -q` | **2208 passed, 36 skipped, 0 failed** (1081.81 s; one pre-existing Qdrant client warning; includes the new unit/browser tests) |
| `.venv/bin/ruff check .` | **All checks passed** |
| `python scripts/check_private_infra.py` | **clean** (1922 tracked files, no Office documents/public addresses, 7 private terms); an additional scan of 424 uncommitted/new files was also clean |
| Working-store hashes before/after | **896 of 896 protected files byte-identical** (0 changed, 0 missing; app `runtime.json`/`streamlit.log` excluded) |

The independent UAT 5.17 was not attached; the report's checks were implemented as the tests above
(audited-only, completed-diagnostic display, CF-01/CF-02 counts/sources, mobile expander and
first-screen action), plus the attached follow-up set verbatim.

### 15-check UAT 5.17-equivalent mapping

| # | Check (UAT 5.17 report) | Implemented check | Result |
|---:|---|---|---|
| 1 | Frozen Revision 7 digest and audits 0016/0018/0020 | `tests/fixtures/uat_workspace_517` + `_rev7` fixture in `test_phase517f_uat_remediation.py` | PASS |
| 2 | `audited` is not ready for approval (display) | `test_audited_is_blocked_at_display_and_decision_save_with_positive_control` | PASS |
| 3 | `audited` decision save is refused | same test; `test_status_rechecked_when_approver_clicks[audited]` | PASS |
| 4 | `accepted` positive control | same test; follow-up `test_accepted_positive_control` | PASS |
| 5 | Publication re-checks status after approval | `test_publication_rechecks_accepted_only_after_approval` (audited/paused/rejected); follow-up | PASS |
| 6 | Completed diagnostic is not “incomplete” | `test_rev7_diagnostic_0020_is_completed_quality_fail_not_incomplete`; follow-up | PASS |
| 7 | Execution and quality are separate | same test; browser `test_three_audits_show_execution_quality_findings_and_approval_separately` | PASS |
| 8 | 0020 PASS/FAIL/2, 0018 PASS/PASS/0, 0016 PASS/FAIL/1 | same unit and browser tests; PDF/Word text checks | PASS |
| 9 | ERROR / INCOMPLETE still block | `test_diagnostic_execution_error_or_incomplete_blocks` | PASS |
| 10 | Negative quality / missing mandatory result blocks | `test_negative_quality_or_missing_mandatory_result_blocks`, `test_missing_diagnostic_audit_blocks_with_specific_reason` | PASS |
| 11 | Header/first screen shows 2 unique findings | `test_rev7_has_two_unique_findings_with_sources_and_primary_separate`; browser first-screen test | PASS |
| 12 | CF-01 sources 0016 + 0020; CF-02 source 0020 | `test_report_has_both_unique_findings_sources_clauses_remediation_and_no_double_count`; browser CF tests | PASS |
| 13 | PDF/Word full descriptions, clauses, remediation, no double count | same test (PDF and DOCX); follow-up `test_report_describes_both_unique_issues` | PASS |
| 14 | Mobile 390 px expander + visible mode marker | `test_first_screen_status_unique_findings_action_and_jump[desktop/mobile]` | PASS |
| 15 | First-screen action and direct jump to consolidated findings | same browser test; `test_three_audits...` | PASS |

Additional independent authorization checks: `test_forged_approver_claim_with_viewer_identity_is_rejected`,
`test_provisioning_authorizer_claim_mismatch_is_rejected`,
`test_unauthenticated_and_unknown_identity_are_rejected`,
`test_real_contour_requires_trusted_context_and_publication_rebinds_identity`.

## 7. Screenshots, URLs and PIDs

16 screenshots and a secret-free manifest are under
[`docs/fin-509/workspace-5.17f/`](workspace-5.17f/) (`screenshot-manifest.json`), captured by
`scripts/phase517f_workspace_screenshots.py`. Real Revision 7
captures: first screen status/unique findings/next action, direct consolidated jump, mobile expander
open, Three audits diagnostic 0020 and CF-01 sources; desktop and 390 px. Synthetic captures:
accepted (ready for approval) and audited (blocked) states from temporary isolated copies, desktop
and 390 px.

Key images:

* ![Real Rev7 first screen (desktop)](workspace-5.17f/01-real-rev7-first-screen-status-unique-findings-desktop.png)
* ![Real Rev7 first screen (390 px)](workspace-5.17f/01-real-rev7-first-screen-status-unique-findings-mobile.png)
* ![Real Rev7 diagnostic 0020](workspace-5.17f/04-real-rev7-three-audits-diagnostic-0020-desktop.png)
* ![Real Rev7 CF-01 sources](workspace-5.17f/05-real-rev7-consolidated-cf01-sources-mobile.png)
* ![Synthetic accepted](workspace-5.17f/06-synthetic-accepted-ready-desktop.png)
* ![Synthetic audited blocked](workspace-5.17f/07-synthetic-audited-blocked-desktop.png)

Running loopback-only apps (restarted after the code changes, `--server.fileWatcherType none`):

* Real contour: `http://127.0.0.1:8517` — **PID 1870950** (`data/workspace-5.16d/real`, pinned Rev7).
* Synthetic contour: `http://127.0.0.1:8518` — **PID 1870972** (`data/workspace-5.16d/synthetic`).
* Both bind only to `127.0.0.1`; the real Workspace was not refreshed to Revision 8.
* No password, token or external host address is in the report, manifest or screenshots. Synthetic
  accepted/audited screenshots use temporary isolated copies because the running synthetic demo
  already holds historical demo decisions; no decision was recorded by this phase.

## 8. Historical invariants and isolation

* **Frozen Revision 7 fixture:** `git archive 8071198 data/scenario_b_live` extracted to
  `tests/fixtures/uat_workspace_517/scenario_b_live/` (271 files, includes audit trail 0001–0020,
  audit-group `audit-group-873c1b5fcfd6432a`, primary 0016 / diagnostics 0018, 0020). The follow-up
  test verified the digest and all 12 checks against it.
* **Real Workspace:** remains on Revision 7; `data/workspace-5.16d/real` was not refreshed.
* **Scenario A and protected stores:** `data/runs.db`, `data/clarifications.db`, historical Scenario
  B revisions/audits/decisions and `data/workspace-5.16d` contents were hashed before the full
  suite and re-checked after; 896 of 896 files byte-identical (0 changed, 0 missing): Scenario A stores, `data/scenario_b_live` tree, `data/workspace-5.16d` and `data/workspace-5.15c` including the real review/provisioning ledgers and audit trail. Only `runtime.json`/`streamlit.log` app metadata is excluded.
* **No decision/approval/provisioning/publication was recorded** by this phase; tests and
  screenshots mutated only `tmp_path` copies or temporary synthetic copies.
* `data/scenario_b_live` and `scenario_b*` files owned by the parallel Phase 5.18 work were not
  modified by this task. `test_phase517d_audits.py`, `test_phase517e_workspace.py` and
  `test_phase517e_workspace_browser.py` were pinned to the frozen Rev7 fixture so the UAT stays
  deterministic while Phase 5.18 advances the live store.

## 9. Remaining gaps / owner actions

* All changes are **uncommitted** for the lead to review and commit (new fixture, tests, docs,
  screenshots and scripts included). No commit was made.
* **Create the separate GitHub issue** from the draft in
  [`phase5.17f-authorization-task.md`](phase5.17f-authorization-task.md): session-bound principal
  proof at the service boundary, removal of UI role claims, role-downgrade/token tests, and the
  future real provisioning boundary.
* Independent re-acceptance should run the attached follow-up against the new frozen fixture and
  the 15-check UAT against Revision 7. The real Workspace should stay on Rev7 until the owner
  decides to refresh it.
* The historical UAT 5.16 test now expects `audited → False`; its prior 12/12 result at PR #445/#447
  is documented and preserved, not deleted.
* Remaining product scope: no real publication/provisioning is enabled by this phase; the trusted
  context is required before any future real provisioning/approval/publication.
