# Phase 5.16D — Workspace completion

**Bottom line.** The Workspace is now split into two strictly separated contours under
`data/workspace-5.16d/`: a **real Scenario B review contour** (an isolated read-only copy of the live
runs, clarifications and audit trail, refreshed in place without deleting the workspace or its
decisions) and a **synthetic demo contour** (`SYNTHETIC TEST STATE` fixtures only). The Workspace has
server-enforced Viewer / Reviewer / Approver / Provisioning Authorizer roles, a personal owner
account, the full SOW with a contract PDF and a separate review report, revision history with
canonical revision diffs, and an offline publication-eligibility handoff. The handoff requires the
active Workspace approval for the exact `run_id`, revision number and `snapshot_digest`, verifies the
whole audit trail, refuses synthetic state, ignores legacy Chainlit approvals, invalidates prior
approvals when the document changes, and requires a separate provisioning confirmation. No real
Scenario B approval, rejection, provisioning, publication or external write was recorded by this
phase. Changes are left uncommitted.

> **SYNTHETIC TEST STATE — NOT A REAL APPROVAL, PUBLICATION OR LEGAL OPINION.** All synthetic
> screenshots, synthetic decisions and the demo contour are test fixtures. The real Scenario B
> document — Revision 6 — remains undecided and not approved; its approval is the owner's own
> decision.

## 1. Scope, files and boundaries

This phase did not commit, approve or reject the real Scenario B document, publish, provision, call
Jira/Notion/Film/verifier/customer, or write any external system. Not modified by this phase:
`scenario_b*` modules, `review/acceptance.py`, `data/scenario_b_live/` audit trail, `data/runs.db`,
`data/clarifications.db`, Scenario A files, or the Phase 5.15C workspace directory. The live Scenario B
store was opened read-only; its concurrent Revision 6 work belongs to the parallel agent.

Added:

- `src/sowsprint/workspace/roles.py` — four server-side Workspace roles, permission matrix and
  composite-role parsing.
- `src/sowsprint/workspace/publication.py` — offline Workspace decision → shared
  `evaluate_publication` handoff, mandatory audit-trail verification, legacy/synthetic/provisioning
  separation.
- `src/sowsprint/workspace/refresh.py` — safe in-place real refresh and synthetic refresh with
  decision/provisioning preservation and refresh history.
- `scripts/phase516d_workspace_setup.py`, `phase516d_workspace_refresh.py`,
  `phase516d_workspace_launch.py`, `phase516d_owner_account.py`,
  `phase516d_workspace_screenshots.py`.
- `tests/test_phase516d_workspace.py` — 22 unit/service/publication/refresh tests.
- `tests/test_phase516d_workspace_browser.py` — 16 real-browser tests at 1440 px and 390 px.
- `docs/fin-509/workspace-5.16/` — 18 desktop/mobile screenshots + `screenshot-manifest.json`.
- this report.

Modified:

- `src/sowsprint/workspace/service.py` — role enforcement on approve / reject / confirm provisioning
  and an all-clarifications read method.
- `src/sowsprint/workspace/store.py` — clarification requests include all statuses (open and
  answered/closed).
- `src/sowsprint/workspace/local_auth.py` — personal owner account and multi-account local fixtures;
  credentials remain mode 600 and never printed.
- `src/sowsprint/workspace/export.py` — canonical revision-labelled diff renderer.
- `src/sowsprint/workspace/__init__.py` — role/publication exports.
- `demo/pages/6_Run_Approval.py` — full SOW, contract PDF, separate review report, revision history
  and diffs, role-aware controls, all-clarification view, publication-eligibility and audit-trail
  panel, 390 px layout CSS.
- `app.py` — legacy Chainlit "Approve & provision" is refused for a Workspace-managed run.
- `.gitignore` — ignore `data/workspace-5.16d/` (local stores and credentials).
- `tests/conftest.py` — SQLite write guard covers the new real/synthetic Workspace DB paths.
- `tests/test_phase515c_workspace_review.py` — service calls now carry explicit roles (test fixture
  update only).
- `tests/test_phase515c_workspace_browser.py` — local test account holds Approver + Provisioning
  Authorizer (RBAC fixture update only).

## 2. D1 — data freshness and contour separation

### 2.1 Layout

`data/workspace-5.16d/` (mode-600 owner credentials at the root, gitignored):

- `real/` — **real review contour**: read-only copy of `data/scenario_b_live/runs.db`,
  `clarifications.db` and immutable audit-trail entries. Real run ids only; no synthetic fixtures.
  Has its own `review_workflow.db` and `provisioning.db` (the only stores the Workspace writes),
  `REAL_SCENARIO_B_REVIEW_CONTOUR` marker, `runtime.json`, `workspace-meta.json`, `refresh-history.jsonl`.
- `synthetic/` — **synthetic demo contour**: only `SYNTHETIC TEST STATE` fixtures, its own review and
  provisioning ledgers, and the `SYNTHETIC_TEST_STATE` marker. It cannot share a run id, digest or
  ledger with the real contour.
- `local-auth-credentials.json` / `local-auth-users.json` at the root — personal owner account; both
  mode 600; never committed, printed, reported or screenshotted.

### 2.2 Safe refresh procedure (Revision 5, then Revision 6 when available)

```bash
# initial build (one-time); migrated the two existing synthetic decisions from workspace-5.15c
.venv/bin/python scripts/phase516d_workspace_setup.py

# follow-up refresh after the live Scenario B store settles on a new revision
.venv/bin/python scripts/phase516d_workspace_refresh.py --contour real
```

`refresh_real_workspace` opens the live store read-only, copies the SQLite stores with the online
backup API into temporary files and replaces target files atomically; it copies new immutable audit
entries only and verifies every stored artifact hash; it **never deletes the target directory**.
`review_workflow.db`, `provisioning.db`, credentials, runtime and metadata are left in place; the
latest revision, digest, audit id and a refresh-history entry are written to `workspace-meta.json`.
A prior approval remains in history but no longer applies after a new revision/digest (the
publication handoff requires the current digest).

Current refresh state (Revision 5, then Revision 6):

- **Revision 5** — first in-place refresh `2026-12-26T13:50:35+00:00`: digest
  `83342afb87fe…`, audit id `audit-11faa7aab9b44f38`, audit-trail entry
  `0008-audit-11faa7aab9b44f38`; row status `rejected`; audit execution PASS, document quality
  FAIL, Candidate Acceptance REJECTED, 5 findings, 2 open clarifications.
- **Revision 6** — after the parallel agent wrote Revision 6 into the live store, a second
  in-place refresh `2026-12-26T14:15:09+00:00`: digest `81da638331ae…`, audit id
  `audit-14a898e3385500ea`, audit-trail entry `0014-audit-14a898e3385500ea`; row status
  `rejected`; audit execution PASS, document quality FAIL, Candidate Acceptance ACCEPTED, 5
  findings, 5 open clarifications. Audit-trail verification: 162 artifact hashes in 14 records,
  all passing.
- The Workspace therefore shows **Revision 6**, business status **Awaiting clarification**, and
  approval is blocked; the owner has no decision recorded.
- The audit trail was verified after each refresh; the earlier Revision 5 state remains in the
  revision history and the refresh history (no history was deleted).

Existing decisions: the two synthetic decisions migrated from `data/workspace-5.15c` are preserved in
the synthetic contour (Ready A approval, Ready B changes requested, plus the Ready A provisioning
confirmation). The real contour had no registered real decision and none was created. A test confirms
that an in-place refresh preserves decisions, provisioning confirmations, a sentinel file and the
target directory, and that the live source hashes are unchanged.

## 3. D2 — owner access (secure VPS tunnel)

Environment inspection: the VPS public address is `<VPS_PUBLIC_HOST>`; `sshd` listens on port 22;
`pubkeyauthentication yes`, `passwordauthentication no`, `permitrootlogin yes`, `allowtcpforwarding yes`,
`gatewayports no`. The Workspace launcher refuses a non-loopback bind and the running services listen
only on `127.0.0.1:8517` (real) and `127.0.0.1:8518` (synthetic). No unencrypted public port is
exposed.

Owner access from the owner's own computer (SSH key already authorized on the VPS):

```bash
ssh -N -o ExitOnForwardFailure=yes -L 8517:127.0.0.1:8517 root@<VPS_PUBLIC_HOST>
# keep that terminal open, then browse:
#   http://127.0.0.1:8517/Run_Approval
```

If local port 8517 is occupied, use a different local port, e.g.
`ssh -N -o ExitOnForwardFailure=yes -L 18517:127.0.0.1:8517 root@<VPS_PUBLIC_HOST>` and browse
`http://127.0.0.1:18517/Run_Approval`. The synthetic demo contour is optional:
`-L 8518:127.0.0.1:8518` → `http://127.0.0.1:8518/Run_Approval`.

Personal owner account: username **`sergey`**, display name "Sergey — Workspace Owner (personal
account)", roles `viewer,reviewer,approver,provisioning_authorizer`. Credentials are only in
`data/workspace-5.16d/local-auth-credentials.json` (mode 600, gitignored); the password is not in
this report, git, screenshots or the manifest. The launcher uses local-only accounts by default and
disables API-key auth; the existing `.env` accounts are **not** merged unless the operator passes
`--merge-existing-accounts`. The owner can retrieve the credential file over the same SSH access; the
report deliberately does not reproduce its contents.

## 4. D3 — server-side RBAC

| Role | Permissions | Meaning |
|---|---|---|
| Viewer | `view` | View documents, findings, clarifications, reports; no decisions |
| Reviewer | `view`, `review`, `reject` | Review findings, request changes with a reason; cannot approve |
| Approver | `view`, `review`, `approve`, `reject` | Final approve / reject for the exact revision/digest |
| Provisioning Authorizer | `view`, `provision` | Separate explicit provisioning confirmation; cannot approve |

Legacy account names map conservatively: `approver` → Approver, `reviewer` → Reviewer, and
`member`/`author`/`admin` → Viewer only; unknown/`service` grants no Workspace role. The personal owner
account holds all four demo roles. The service layer enforces identity first, then the role, before
any digest/gate checks; the page additionally hides controls the account cannot use, and the
publication handoff checks the recorded Approver role evidence. `WorkspacePermissionError` is raised
for unauthorized service calls. Negative tests include Viewer approve/reject refusal, Reviewer approve
refusal, Reviewer + Approver approval allowed, Approver provisioning refusal without the separate
role, Provisioning Authorizer needing an existing approval and being unable to approve, empty/unknown
roles refused, missing identity refused, and browser tests for Viewer controls, Reviewer controls,
Approver-without-provisioning controls, no-role account refusal and wrong credentials.

## 5. D4 — decision integration and publication gate

`evaluate_workspace_publication(config, run_id=..., revision_number=..., snapshot_digest=...)` in
`src/sowsprint/workspace/publication.py` is the offline handoff. It:

1. requires the request to name the current latest revision and exact digest (stale/superseded is refused);
2. re-evaluates every Workspace approval-gate check;
3. reads the **single active decision** from `workspace_decisions` for that exact
   `(run_id, revision, snapshot_digest)`; a decision for another digest is stale and never transfers;
4. requires the approval record to carry Approver role evidence;
5. refuses any synthetic store/revision/decision;
6. re-verifies the entire audit trail (`verify_audit_store`: all artifact hashes) and requires a
   provenance record matching this run, revision, snapshot digest and audit id;
7. hands the usable approval to the shared `sowsprint.policy.evaluate_publication` policy;
8. keeps provisioning as a separate gate: with `require_provisioning=True` the confirmation must be
   for the same run/digest. Approval alone never provisions and no Jira/Notion/Film/verifier/customer
   call is made.

Legacy Chainlit approvals in the run store's `decisions` table are counted as ignored and never
satisfy the gate. The Chainlit `approve_contract` action path in `app.py` refuses a Workspace-managed
run before calling `resume_approval_stream`, so the legacy "Approve & provision" path cannot bypass
the Workspace decision. Tests prove the current-digest approval requirement, stale digest refusal,
new-revision invalidation, legacy bypass refusal/ignored count, synthetic-state refusal (synthetic
store or synthetic decision flag), mandatory audit-trail tamper detection, missing Approver role
evidence refusal, separate provisioning gate, and that a real-looking workspace approval flows into
`evaluate_publication` and becomes eligible only with the separate confirmation. The real contour
currently returns NOT ELIGIBLE. No external operation exists in this handoff.

## 6. D5 — Workspace UI and browser verification

`demo/pages/6_Run_Approval.py` now offers:

- **Full SOW** tab: the complete SOW document (17 clauses plus schedules in the current revision) via
  the canonical Markdown renderer.
- **Downloads**: contract PDF (`Download contract PDF`) and the separate review report (PDF and Word).
  The contract PDF carries the revision label and explicit real-not-approved or synthetic status
  note; review report content comes from `review_export_content` and never pretends a draft is
  approved.
- **Revision history & diffs** tab: every revision with canonical label, internal 0-based index,
  status and digest; a comparison of any two revisions rendered with canonical user-facing labels
  (never the internal index in the heading); recorded decision history.
- **Findings & clarifications**: all current findings with severity/location/remediation, every
  clarification request (open and answered/closed in a separate expander).
- **Human decision**: role-aware Approve and Request changes with required reason; the exact revision
  and digest are shown and stored; controls are server-validated; blocked gates show disabled
  Approve and the full reason.
- **Provisioning**: separate explicit confirmation, role-aware, destinations and confirmation
  checkbox; approval alone shows "Awaiting provisioning confirmation".
- **Publication eligibility** panel: NOT ELIGIBLE/ELIGIBLE, every failed reason, audit-trail integrity
  check result, ignored legacy-approval count, shared-policy status and provisioning status.
- 390 px CSS: wrapping metrics/columns, smaller type, scrollable tables/tabs, no horizontal page
  overflow.

Browser results: new Phase 5.16D suite **16 passed** (desktop 1440×1000 and mobile 390×844; real
contour current state + downloads + full SOW + history/diff + findings/clarifications, synthetic
approve/awaiting provisioning, owner request changes, Reviewer controls, Viewer controls,
Approver-without-provisioning controls, no-role account refusal, and no horizontal overflow checks).
Existing Phase 5.15C browser suite **10 passed** against the updated page and launcher. The real
contour was never approved in any test; synthetic decisions are clearly labelled in the UI.

Screenshots (real captures under `docs/fin-509/workspace-5.16/`; desktop + mobile pairs):

| File stem | Shows |
|---|---|
| `01-real-current-state-*` | Real Scenario B current revision, audit result, not approved |
| `02-real-publication-eligibility-*` | Offline publication gate and audit-trail integrity result |
| `03-real-full-sow-*` | Full SOW open |
| `04-real-downloads-*` | Contract PDF and separate review-report download controls |
| `05-real-findings-clarifications-*` | Real findings and clarification requests |
| `06-real-revision-history-diff-*` | Revision history and canonical diff |
| `07-synthetic-approve-request-controls-*` | SYNTHETIC TEST STATE — approve/request controls |
| `08-synthetic-approved-awaiting-provisioning-*` | SYNTHETIC TEST STATE — approved, awaiting separate provisioning confirmation |
| `09-synthetic-changes-requested-*` | SYNTHETIC TEST STATE — changes requested with reason |

`screenshot-manifest.json` records viewport, state label, synthetic flag and the verified download
filenames/sizes (`scenario-b-revision-N.pdf`, `workspace-review.pdf`). The contract and review PDFs
were actually downloaded in both viewports and began with `%PDF-`.

## 7. Tests, lint and isolation

- New unit/service/publication/refresh tests: `tests/test_phase516d_workspace.py` — **22 passed**.
- New desktop + 390 px browser tests: `tests/test_phase516d_workspace_browser.py` — **16 passed**
  (200.80 s).
- Existing Phase 5.15C Workspace unit tests — **34 passed**; browser tests — **10 passed**
  (157.25 s).
- `ruff check` on all Phase 5.16D files — **All checks passed**.
- Full suite: `pytest tests/ -o addopts="" -q` — **3 failed, 2068 passed, 36 skipped, 1 warning in
  636.30 s**. All three failures are outside the Workspace and belong to the parallel Revision 6 work:
  two in `tests/test_phase512b_live_inputs.py` (historical deterministic-validator expectations against
  the Revision 6 document shape) and one in `tests/test_phase513c_audit_result.py` (hard-coded
  historical `spent_usd` now that the Phase 5.16 audit calls are in the ledger). No Workspace test
  failed; all Phase 5.16D and Phase 5.15C Workspace tests passed in the same run.
- `scripts/check_docs.py` — the 5.16D report uses code spans and adds no broken reference. At the time
  of writing, the repository-wide check reports only the parallel `docs/fin-509/phase5.16-report.md`
  links to new Phase 5.16 artifacts that are not yet git-tracked; that owner was notified. No broken
  reference exists in the 5.16D deliverables.

Isolation proof (read-only verification): `data/runs.db` SHA-256 `6caa6ef9…1ee6c6` and
`data/clarifications.db` SHA-256 `991c5c77…b6a9e2` still match the protected baseline; neither is
modified. `data/workspace-5.15c` was left in place and only read for the one-time decision migration.
The tests use temporary stores and the extended SQLite write guard; the working
`data/workspace-5.16d` real contour has no human decision and no provisioning confirmation. The
synthetic contour has only synthetic demo decisions from the screenshot script (Ready C approve,
Ready D changes requested) plus its migrated Phase 5.15C history. Immediately before and after the
56 workspace unit tests, SHA-256 hashes of `data/runs.db`, `data/clarifications.db` and the working
5.16d stores were identical; the write guard found no working-store write. The full-suite run was
made with the same isolation and the protected Scenario A stores still match their baseline. The only
intentional changes to `data/workspace-5.16d` are the documented in-place refresh and the synthetic
demo decisions recorded by the screenshot script.

## 8. Running services

| Contour | URL (localhost only) | PID | Launch |
|---|---|---|---|
| Real Scenario B review | `http://127.0.0.1:8517/Run_Approval` | `837874` | `scripts/phase516d_workspace_launch.py --target data/workspace-5.16d/real --port 8517` |
| Synthetic demo | `http://127.0.0.1:8518/Run_Approval` | `838583` | `scripts/phase516d_workspace_launch.py --target data/workspace-5.16d/synthetic --port 8518` |

Both bind `127.0.0.1` only and use offline providers, dry-run integrations, auth enabled and API keys
disabled. The owner reaches them through the SSH tunnel in section 3.

## 9. Remaining gaps and owner actions

- **Real approval remains the owner's own decision.** The current real Scenario B revision was not
  approved, rejected, provisioned or published by this phase. The owner must read the latest revision
  and exact digest, then use the Workspace Approve or Request changes action; a decision applies only
  to that digest.
- **Real external operations remain blocked.** The handoff is an offline eligibility check only; no
  Jira, Notion, Film, verifier, customer or publication call is made. A separately authorised
  production integration would have to call `evaluate_workspace_publication` and the shared policy
  with its provisioning confirmation; it is not implemented here.
- **Provisioning is separate.** The owner account holds the demo Provisioning Authorizer role; any
  real provisioning still requires the explicit confirmation after approval. No real provisioning
  was recorded.
- **Follow-up refresh after the live revision changes.** Revision 6 was refreshed during this phase.
  If the live Scenario B store later gains another revision, re-run
  `scripts/phase516d_workspace_refresh.py --contour real` and reload the page; decisions and history
  are preserved. Do not fabricate a revision that is not in the live store.
- **Legacy Chainlit path.** Its approval action is refused for Workspace-managed runs and its
  decision rows are not authority for the new gate. Other legacy pages remain unchanged for
  non-Workspace runs; fully removing the legacy approval implementation is follow-up work.
- The real contour is a point-in-time copy; live Revision 6 work and subsequent audits continue to
  belong to the parallel agent. No synthetic fixture can satisfy the real gate.

## 10. Result

Phases D1–D5 are implemented, tested and documented; the Workspace runs on an isolated real Scenario B
review contour and a separate synthetic demo contour; the personal owner can reach it through an
encrypted SSH tunnel; server-side RBAC, publication-eligibility handoff with audit-trail
verification, legacy-bypass prevention, synthetic refusal, invalidation and separate provisioning
are enforced and tested. No real approval, publication, provisioning or external write occurred and
no change was committed.
