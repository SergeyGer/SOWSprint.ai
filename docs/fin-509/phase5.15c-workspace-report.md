# Phase 5.15C — Workspace review & approval fixes, running app, screenshots and browser tests

**Bottom line.** The Workspace review & approval flow now uses the **authenticated account**, the
**isolated Scenario B stores** resolved through configuration, one **canonical user-facing revision
number**, and a server-side **approval gate** that refuses until audit execution, document quality,
Candidate Acceptance, open clarifications and active findings are all clear. Approve and Reject are
explicit signed-in human actions bound to the exact `run_id` and `snapshot_digest`; a new revision
invalidates the earlier decision; provisioning is a separate explicit confirmation and no external
integration is called. The brand-new `workspace_decisions` ledger is the single stored reason source and
never copies the positive Candidate Acceptance sentence into a negative final status.

The running Workspace is on an **isolated synthetic copy**:
`http://127.0.0.1:8517/Run_Approval` (PID `774849`, background job `bash-2810`). The process is offline
(mock providers, dry-run integrations) and authenticated with the existing `SOWSPRINT_AUTH_*` mechanism.
No human approval, rejection or provisioning confirmation for the real Scenario B document was recorded
here. The copied real Revision 4 row remains rejected and undecided; all decisions in the running
instance are on clearly labelled `SYNTHETIC TEST STATE` fixtures.

> **SYNTHETIC TEST STATE — NOT A REAL APPROVAL, PUBLICATION OR LEGAL OPINION.** Screenshots, local
> credentials, synthetic decisions and the isolated store copy described here are test fixtures. The
> real Scenario B approval remains the owner's own decision.

## 1. Scope, files and boundaries

This phase did not commit, approve or reject the real Scenario B document, publish, provision, call
Jira/Notion/Film/verifier/customer, or write any external system. The following were **not** modified by
this phase: `scenario_b*` modules, `review/acceptance.py`, the Scenario B audit trail and historical rows,
`data/runs.db`, `data/clarifications.db` or Scenario A data. `app.py` was not modified; the Workspace is
the Streamlit screens.

Added:

- `src/sowsprint/workspace/` — `config.py`, `revisions.py`, `status.py`, `store.py`, `decisions.py`,
  `service.py`, `export.py`, `synthetic.py`, `local_auth.py`, `browser.py`, `__init__.py`.
- `demo/workspace_auth.py` — signed-in identity using the existing `Authenticator`/`SOWSPRINT_AUTH_*`.
- `scripts/phase515c_workspace_setup.py` — builds the isolated copy + synthetic states + local account.
- `scripts/phase515c_workspace_launch.py` — starts the Workspace on a free localhost port, offline,
  with all stores directed at the isolated copy.
- `scripts/phase515c_workspace_screenshots.py` — signs in and captures the real running screens.
- `tests/test_phase515c_workspace_review.py` — 34 service/unit tests.
- `tests/test_phase515c_workspace_browser.py` — 10 real-browser tests against a temp server.
- `docs/fin-509/workspace-5.15/` — 10 PNG screenshots.
- this report.

Modified:

- `demo/pages/6_Run_Approval.py` — replaced the old Scenario A run page with the Scenario B Workspace
  review & approval page.
- `demo/pages/5_Review_Approval.py`, `demo/pages/7_Clarifications.py` — signed-in actor replaces the
  hard-coded reviewer/author default; stores resolve through the workspace configuration.
- `demo/navigation.py` — signed-in identity control, no hard-coded person.
- `demo/pages/1_Contract_Workspace.py` — management summary now reads the configured Scenario B store.
- `demo/pages/3_Cases.py` — the "assigned to me" demo filter uses the demo dataset constant instead of a
  literal person.
- `tests/conftest.py` — additive isolation: `SOWSPRINT_WORKSPACE_STORE_ROOT` in the temporary test
  environment and the new workspace DBs in the SQLite write guard.
- `.gitignore` — ignore `data/workspace-5.15c/` (the isolated local copy).

## 2. Fixes 1–10 — what changed and where it is tested

| # | Fix | Implementation | Tests |
|---|---|---|---|
| 1 | No hard-coded `Maya Chen`; authenticated identity only | `demo/workspace_auth.py`; the approval and rejection services require a non-empty `actor_id` and the pages pass the signed-in `identity.username`. Missing identity, disabled auth and empty actor are refused. | `test_approval_and_rejection_block_without_an_authenticated_identity`, `test_the_signed_in_actor_is_the_recorded_reviewer`, `test_actor_is_required_by_the_service_signature_and_no_reviewer_literal_is_registered`; browser blocked-before-sign-in and approve/reject tests |
| 2 | Scenario B isolation by config/env | `workspace/config.py`; `WorkspaceReader` opens runs/clarifications/audit trail with SQLite `mode=ro`; review/provisioning ledgers live in separate configured DBs. No generic Scenario A env var is consulted. | `test_configuration_defaults_to_the_scenario_b_isolated_stores`, `test_the_env_root_isolates_every_workspace_store_under_the_temporary_directory`, `test_a_synthetic_decision_does_not_write_the_read_only_runs_or_clarification_stores` |
| 3 | One canonical user-facing revision number | `workspace/revisions.py`: user-facing = 1-based `revisions.number`; internal index = row − 1. The UI, the export/PDF revision and approval records all use the helper. A mismatch blocks approval. | `test_one_canonical_revision_number_is_used_everywhere`, `test_the_case_label_and_approval_record_use_the_canonical_revision_number`, `test_the_review_export_uses_the_same_canonical_revision_label`, `test_a_document_index_mismatch_blocks_approval`, `test_the_real_scenario_b_revision_4_uses_the_canonical_numbering` |
| 4 | Approval blocking | `status.evaluate_gate` checks audit execution, document quality, Candidate Acceptance, revision-row rejection, unresolved findings, open clarifications, latest revision and numbering. A missing store/report is a failed check, never a pass. | `test_audit_execution_not_pass_blocks_approval` (FAIL/ERROR/INCOMPLETE), `test_document_quality_fail_blocks_approval`, `test_candidate_rejected_blocks_approval`, `test_open_clarification_requests_block_approval`, `test_unresolved_findings_block_approval`, `test_a_rejected_revision_row_blocks_approval`, `test_ready_for_approval_requires_all_checks_and_candidate_acceptance` |
| 5 | Manual Approve / Reject through the real running Workspace | Page 6: enabled **Approve this revision** only when the gate passes; reject form always asks for a required reason; both are server-validated. | Browser: `test_ready_for_approval_shows_controls_and_canonical_numbering`, `test_approve_uses_the_signed_in_identity_and_does_not_provision`, `test_reject_requires_a_reason_and_stores_the_final_status`; unit reject tests |
| 6 | Binding to exact `run_id` + `snapshot_digest` | `WorkspaceDecisionLedger` rows store run, revision, digest, actor, decision, reason, time. Service re-reads latest revision and refuses a stale revision/digest or superseded revision. | `test_a_decision_with_another_or_changed_digest_cannot_be_recorded`, `test_a_superseded_revision_cannot_be_approved_or_rejected`, binding assertions in the browser approve/reject tests |
| 7 | Invalidation on a new revision | Decisions apply only to their digest; the latest new revision has no decision, shows the old approval as no longer valid, and requires a fresh decision. | `test_a_new_revision_invalidates_the_earlier_approval_and_requires_a_new_decision`; browser `test_a_new_revision_invalidates_the_approval_in_the_ui` |
| 8 | Provisioning separate from approval | `service.confirm_provisioning(..., confirmed=True)` is a separate method/ledger; approval never creates a confirmation. The UI shows **Awaiting provisioning confirmation** and requires the explicit checkbox and a destination. No integration code is imported or called. | `test_approval_alone_never_provisions_and_confirmation_is_explicit`, `test_provisioning_confirmation_requires_approval_and_the_current_digest`; browser approve-then-confirm test |
| 9 | Business status labels | `status.business_status`, `status.provisioning_status` and the mapping below; page shows the labels, backend metric columns, gate checks and canonical reason. | `test_business_status_mapping_and_labels`, `test_awaiting_clarification_takes_precedence_over_corrections_and_review`; browser blocked-state and ready-state tests |
| 10 | One final-status reason source of truth | `status.backend_status_reason` / `final_status_reason`; the decision ledger stores that string; the positive Candidate Acceptance sentence is shown only as a separately labelled, non-authoritative field. | `test_the_positive_candidate_acceptance_sentence_is_never_the_final_status_reason`, `test_an_approval_reason_reflects_approval_not_the_pending_wording`, `test_the_real_revision_4_positive_row_reason_is_not_used_as_the_final_reason`, browser reject assertion |

### 2.1 Business status mapping

Precedence, first match wins (except the independent provisioning axis):

| Label | Backend condition |
|---|---|
| `Approved` | a human approval exists for the current snapshot digest |
| `Changes requested` | a human rejection exists for the current snapshot digest (reason required) |
| `Awaiting clarification` | one or more open / partially answered clarification requests; no current human decision |
| `Corrections applied — issues remain` | Candidate Acceptance ACCEPTED, but document quality is not PASS or active findings remain; no open clarifications |
| `Ready for approval` | every gate check passes and no human decision exists yet |
| `Review required` | everything else: audit execution not PASS, Candidate Acceptance not ACCEPTED, unreadable stores, superseded revision, numbering mismatch, etc. |
| `Awaiting provisioning confirmation` | separate provisioning axis: current digest is human-approved and no confirmation exists |
| `Provisioning confirmed — no external writes` | separate provisioning axis: confirmation exists (local ledger only) |

### 2.2 The stored reason never borrows Candidate Acceptance

The real Revision 4 row is the historical inconsistency: its row status is `rejected`, yet its stored
`reason` is `removed 1 specific defect(s); no new blockers` (Candidate Acceptance's positive message).
The historical row was **not** rewritten. The Workspace now ignores the row's `reason` for its final
status and displays a canonical negative reason, for example:

> Approval blocked: 2 open clarification request(s) must be answered before approval; the saved revision
> row is marked REJECTED; Candidate Acceptance status is ACCEPTED, which is not human approval and does not
> override the document-quality FAIL; 3 active finding(s) remain unresolved.

The positive sentence is still shown in a separate field labelled **Candidate Acceptance reason (not a
human approval)**. Rejection decisions store the human reason plus the canonical backend context; approval
decisions store "Approved by … for Revision N. All checks passed at the time of approval." The
synthetic `Corrections applied — issues remain` fixture deliberately carries the old positive row reason
to reproduce and pin this bug.

## 3. Configuration and isolation

Resolution order: dedicated variable, then the documented Phase 5.14 alias, then
`SOWSPRINT_WORKSPACE_STORE_ROOT`, then the Scenario B isolated directory. **No** generic Scenario A
variable (`SOWSPRINT_STATE_STORE_URL`, `SOWSPRINT_CLARIFICATION_DB`, …) is consulted by the workspace.

| Variable | Meaning | Default |
|---|---|---|
| `SOWSPRINT_WORKSPACE_STORE_ROOT` | root of an isolated Workspace copy; all per-store defaults resolve under it | unset |
| `SOWSPRINT_WORKSPACE_RUNS_DB` / alias `SOWSPRINT_RUN_STORE_DB` | Scenario B runs/revisions DB (read-only) | `<root>/runs.db` else `data/scenario_b_live/runs.db` |
| `SOWSPRINT_WORKSPACE_CLARIFICATIONS_DB` | Scenario B clarification DB (read-only) | `<root>/clarifications.db` else `data/scenario_b_live/clarifications.db` |
| `SOWSPRINT_WORKSPACE_REVIEW_DB` / alias `SOWSPRINT_REVIEW_WORKFLOW_DB` | reviewer decision ledger (the only review DB written) | `<root>/review_workflow.db` else `data/scenario_b_live/review_workflow.db` |
| `SOWSPRINT_WORKSPACE_PROVISIONING_DB` | separate provisioning-confirmation ledger | `<root>/provisioning.db` else `data/scenario_b_live/provisioning.db` |
| `SOWSPRINT_WORKSPACE_CHECKPOINT_URL` | checkpoint URL for the isolated copy | `sqlite:///<root>/checkpoints.db` |
| `SOWSPRINT_WORKSPACE_AUDIT_TRAIL` | Scenario B audit-trail root (read only; provenance) | `<root>/audit-trail` |
| `SOWSPRINT_WORKSPACE_LABEL` | banner label, e.g. `SYNTHETIC TEST STATE` | derived from the marker file |

Passwords, keys and tokens are not in this configuration; authentication uses the existing
`SOWSPRINT_AUTH_ENABLED` / `SOWSPRINT_AUTH_USERS` / `SOWSPRINT_AUTH_API_KEYS` settings. The phase's local
synthetic account is only for the isolated demonstration; its password lives in
`data/workspace-5.15c/local-auth-credentials.json` (mode 600, gitignored) and is never printed or
screenshotted.

`tests/conftest.py` now also sets `SOWSPRINT_WORKSPACE_STORE_ROOT` to a per-test temporary directory and
guards the new workspace DB paths against accidental non-read-only SQLite writes. Existing tests keep
their temporary stores; no test in this phase used Scenario A or the live Scenario B store for writing.

## 4. Revision numbering

- **Canonical user-facing number**: the 1-based `revisions.number` row, rendered by
  `revision_label(n)` → `Revision N`. It is the number in the UI, the review PDF/Word export and the
  approval record.
- **Internal index**: `document["revision"]` is 0-based, i.e. `N − 1`. The UI caption reads
  `Revision N · internal document index N−1 (0-based)`.
- Real Revision 4 example: row 4, internal index 3, label **Revision 4**. Synthetic Revision 5: row 5,
  internal index 4, label **Revision 5**.
- `validate_revision_mapping` returns a gate failure if the document index does not equal `row − 1`;
  approval is blocked instead of showing two different revision numbers.

## 5. Approval gates, digest binding, invalidation and provisioning

Server-side gate checks (`workspace/status.py`):

1. revision numbering consistent;
2. audit execution PASS;
3. document quality PASS;
4. Candidate Acceptance ACCEPTED;
5. revision row not rejected/failed/superseded;
6. no unresolved findings (missing findings is a failure, not a pass);
7. no open/partially answered clarification requests (missing clarification store is a failure);
8. the revision is the latest one.

Plus, at decision time: an authenticated identity is mandatory; the submitted `snapshot_digest` and
`revision_number` must equal the current latest revision; a revision can be decided once; and an approval
for another digest can never be applied to the current one.

- **Approve** only through `WorkspaceService.approve`; it re-evaluates the gate and raises
  `ApprovalBlockedError` if any condition fails.
- **Reject** requires a non-empty human reason and is stored with the final `Changes requested` label.
- **Provisioning confirmation** is a separate method/ledger requiring `confirmed=True`, an approval of the
  same digest, a passing gate, and at least one destination. The UI presents the explicit checkbox;
  approval alone leaves the state at **Awaiting provisioning confirmation**. No Jira, Notion, Film or other
  integration is imported or called; the launcher also forces mock providers and dry-run integrations.

## 6. Synthetic test states

`scripts/phase515c_workspace_setup.py` copies the then-current Scenario B runs, clarifications and audit
trail read-only into `data/workspace-5.15c/` and adds eight synthetic runs. Every synthetic run title
starts with `SYNTHETIC TEST STATE —`; the store root carries the `SYNTHETIC_TEST_STATE` marker; the app
shows a banner; decisions record `synthetic = 1`.

| Run id suffix | Synthetic state | Expected label / gate |
|---|---|---|
| `ready-a` | all checks pass; used for approve then awaiting provisioning | `Ready for approval` → `Approved` / `Awaiting provisioning confirmation` |
| `ready-b` | all checks pass; used for reject | `Ready for approval` → `Changes requested` |
| `ready-c` | all checks pass; left undecided | `Ready for approval` |
| `ready-d-invalidation` | all checks pass; used for the browser invalidation test | `Ready for approval`, then a new revision invalidates the old approval |
| `corrections` | Candidate Acceptance ACCEPTED, document quality FAIL, 2 findings, positive historical row reason | `Corrections applied — issues remain`, approve disabled |
| `review-required` | Candidate Acceptance REJECTED, findings remain | `Review required`, approve disabled |
| `audit-incomplete` | audit execution INCOMPLETE, other statuses incomplete | `Review required`, approve disabled |
| `clarification` | all checks pass but one open synthetic clarification | `Awaiting clarification`, approve disabled |

The copied real Revision 4 is **not** synthetic and is left undecided; screenshot 09 shows its negative
state and no human decision. The copied real rows are not written by the Workspace. `reset_synthetic_decisions`
deletes only synthetic decisions/confirmations.

## 7. Running app, launch command and login

- URL: `http://127.0.0.1:8517/Run_Approval` (root: `http://127.0.0.1:8517/`)
- Process: PID `774849`, background job `bash-2810`, pointing at `data/workspace-5.15c`.
- Launch command:

```bash
.venv/bin/python scripts/phase515c_workspace_setup.py
.venv/bin/python scripts/phase515c_workspace_launch.py --target data/workspace-5.15c --port 8517
```

`setup` copies the current Scenario B stores and adds synthetic states; it never writes the source.
`launch` sets all Workspace and generic store paths to the target, forces mock providers / dry-run
integrations, writes only `runtime.json` into the target, and starts Streamlit in the foreground/exec
process. Login is the existing Streamlit sign-in form: use an existing local account from `.env` (the
launcher merges existing accounts in memory) **or** the local synthetic account
`synthetic-reviewer`; its password is only in `data/workspace-5.15c/local-auth-credentials.json`
(owner-readable, mode 600, never shown in this report or screenshots). API-key auth is disabled on this
isolated instance. The legacy Chainlit interface is not running.

## 8. Screenshots

All screenshots are real captures of the running Workspace at 1440×1000, signed in as the local synthetic
reviewer, on the isolated synthetic copy. They contain no password, hash or token.

| File under `docs/fin-509/workspace-5.15/` | Shows |
|---|---|
| `01-blocked-corrections-applied-issues-remain.png` | (a) negative/blocked: `Corrections applied — issues remain`, disabled approve, canonical negative reason, positive acceptance shown separately |
| `02-awaiting-clarification.png` | (b) `Awaiting clarification` with the synthetic open clarification |
| `03-review-required-blocked.png` | candidate rejected, `Review required`, blocked |
| `04-audit-execution-incomplete-blocked.png` | audit execution incomplete, blocked |
| `05-ready-for-approval-status.png` | (c) status: `Ready for approval`, five backend metrics, gate checks pass |
| `05b-ready-for-approval-approve-reject-controls.png` | (c) the enabled **Approve this revision** button and the required-reason **Request changes** form |
| `06-changes-requested.png` | (d) human `Changes requested` after a reason was required and recorded; positive acceptance absent from the stored reason |
| `07-approved-awaiting-provisioning-confirmation.png` | (d) `Approved` and (e) `Awaiting provisioning confirmation`, separate confirmation form |
| `08-provisioning-confirmed-no-external-writes.png` | local provisioning confirmation; no external call |
| `09-real-revision-4-copy-negative-undecided.png` | copied real Revision 4: `Awaiting clarification`, rejected/blocked, no human decision, audit-trail entry verified |

The historical audit-trail provenance for the copied Revision 4 is displayed as
`audit trail entry 0006-audit-462a27e9677a3d32 matches this audit id and snapshot digest`. It is
informational; the approval gate uses the revision's audit statuses.

## 9. Tests, lint and isolation verification

- `ruff check src tests app.py scripts` — **all checks passed** (whole repository scope requested).
- New unit/service tests: `tests/test_phase515c_workspace_review.py` — **34 passed**.
- New real-browser tests: `tests/test_phase515c_workspace_browser.py` — **10 passed** (157.63 s,
  temp server, real Chromium, existing auth login form; no browser test skipped).
- Targeted approval/auth/workspace run (new unit tests plus `test_review_workflow.py`, `test_auth.py`,
  `test_provisioning_confirmation.py`, `test_approval_recovery.py`, `test_sow_review.py`,
  `test_phase514a_test_isolation.py`): **113 passed, 12 skipped**. With the 10 browser tests the phase's
  targeted total is **123 passed, 12 skipped**. The 12 skips are all `tests/test_workspace_pages.py`
  (`NOT RUN: no demo URL configured`); that legacy module predates the signed-in Scenario B page and is
  superseded by the new browser tests. No other target test was skipped.
- Full suite deferred while another agent is editing Scenario B modules and stores; not run.
- The earlier legacy `tests/test_workspace_pages.py` would need a login-aware rewrite before reuse; it is
  currently inert by design (the test environment strips `SOWSPRINT_DEMO_URL`).

Isolation verification (read-only checks):

- `data/runs.db` SHA-256 `6caa6ef9…1ee6c6` and `data/clarifications.db` SHA-256 `991c5c77…b6a9e2` match
  the Phase 5.15 protected baseline; neither is modified in `git status`.
- Scenario B historical Revision rows 1–4 in `data/scenario_b_live/runs.db` and the 55 files of audit
  entries `0001`–`0006` are identical to the copied rows/files in `data/workspace-5.15c/`. The live
  Scenario B store gained Revision 5 and additional audit entries from the parallel agent while this phase
  ran; the Workspace copy was pinned to the isolated snapshot and its read-only connections did not write
  the live store.
- The running app's writes are confined to `data/workspace-5.15c/review_workflow.db` and
  `provisioning.db`; tests wrote only under pytest temporary directories.

## 10. What remains for the real Scenario B approval (owner's own decision)

1. Re-run `scripts/phase515c_workspace_setup.py` after the parallel Revision 5 audit work settles to
   refresh the isolated copy with the latest revision (the shipped copy was built from Revision 1–4;
   the live store now also has Revision 5 and audit entries `0007`/`0008` from the other agent, which
   this phase did not audit or approve). At report writing, a read-only check of the live Revision 5 row
   showed `rejected` with audit execution PASS, document quality FAIL, Candidate Acceptance REJECTED,
   5 findings and 2 open clarification requests — still not approvable.
2. Sign in with an existing account and review the **latest** revision. Approval remains unavailable
   unless audit execution PASS, document quality PASS, Candidate Acceptance ACCEPTED, no open
   clarifications, no unresolved findings and consistent revision numbering all hold. The current real
   Revision 4 copy is rejected/blocked and must not be approved.
3. Record the owner's own explicit **Approve** or **Reject** on the actual Scenario B revision, bound to
   its exact run id and snapshot digest. No such decision was made in this phase.
4. Provisioning/publication remains a separate, not-yet-authorised step. The workspace only records a
   local provisioning confirmation; it never calls Jira, Notion, Film or any external system. Wiring the
   Workspace decision ledger into the production publication path and implementing any real provisioning
   are follow-up work requiring explicit owner authorisation.
5. The legacy Chainlit "Approve & provision" conversational path was left as-is and is not the Workspace
   flow; decoupling it and unifying its decisions with the new workspace ledger is a remaining integration
   item.

## 11. Known limitations

- The Workspace review decision ledger (`workspace_decisions`) is not yet consumed by the legacy
  publication policy / Chainlit approval path. The Scenario B review flow is complete in the Workspace,
  but a real publish/provision call still requires a separately authorised integration.
- Any authenticated account can record a decision; an approver-only role policy for Scenario B was not
  added (the existing Chainlit role checks are unchanged). The recorded actor is always the authenticated
  identifier.
- The audit trail is shown as provenance only, not as an additional gate condition; the gate reads the
  revision's five saved statuses and the configured clarification store.
- The copied real Revision 4 and screenshots are a snapshot; live Scenario B Revision 5 arrived
  concurrently and is not represented in the screenshots.
- The new page and screenshots were exercised at a 1440-px desktop viewport, not at mobile widths.
- The legacy `tests/test_workspace_pages.py` remains skipped and stale; the new browser suite is the
  current evidence.
- Full-suite run and Scenario B Revision 5 audit results were deferred to the parallel agent.

## 12. Result

Phase 5.15C fixes 1–10 are implemented and tested; the real Workspace ran on an isolated, clearly
labelled synthetic Scenario B copy; screenshots and 10 real-browser tests were produced; no real approval,
publication, provisioning or external write occurred. The changes are left uncommitted.
