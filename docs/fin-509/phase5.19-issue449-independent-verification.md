# Phase 5.19 — Issue #449 independent verification

**Verifier:** independent reviewer (not the implementer)
**Date:** 2026-12-28
**Baseline:** `05b3d3f` (PR #448), Scenario B Revision 7; real Workspace still Revision 7
**Scope:** read-only review, targeted tests, and independent adversarial probes on temporary stores
**Not performed:** production/test edits, commits, paid calls, real approval/rejection/publication/
provisioning, external writes, GitHub API, issue closure.
**Report status:** uncommitted.

## Verdict

**FAIL (conditional) for closing #449 as-is.**

The #449 **session-bound authorization protocol itself passes** independent verification (core
service/UI/ledger/publication tests and 98/98 independent probe checks; no auth bypass found in the
`WorkspaceService` boundary for a caller who cannot run in-process code or write the server-side
stores). The conditional failure is based on:

1. **F-1 (scope/acceptance, High):** the live provisioning boundary does **not** consume the new
   session-bound approval/provisioning proof. The existing executors check only a raw
   `ProvisioningLedger` row; an independent live-executor probe confirmed a raw (no session proof)
   confirmation is accepted. This is the issue's explicitly listed future-provisioner criterion.
2. **F-2 (Medium, introduced regression):** `refresh.py`'s new provenance import fails when
   migrating from a pre-#449 provisioning schema (`no such column: auth_method`).
3. **F-3 (Medium, migration/UX):** pre-#449 approval and provisioning rows cannot be replaced by a
   session-bound equivalent; the service accepts a provisioning re-confirm as success but the old row
   remains and publication stays blocked.
4. Additional lower-severity findings and documentation gaps are listed below.

If the lead explicitly re-scopes #449 to the Workspace session-auth boundary, records F-1/F-2/F-3 as
follow-ups, and keeps real Scenario B provisioning disabled, then the core protocol is
**PASS WITH LIMITATIONS** and closure is defensible. The current real Workspace has zero decisions
and zero provisioning confirmations; no real approval, publication, or provisioning was performed.

## 1. Commands run and exact results

| Command | Result |
|---|---|
| `.venv/bin/ruff check src tests app.py scripts` | All checks passed |
| `.venv/bin/python scripts/phase519_issue449_auth_check.py` | **11/11** checks passed |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_phase519_issue449_auth.py` | **11 passed** |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_workspace_pr447_followup.py tests/test_uat_workspace_516.py` | **24 passed** |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_phase517_uat_remediation.py` | **17 passed** |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_phase517f_uat_remediation.py` | **23 passed** |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_phase516d_workspace.py tests/test_phase515c_workspace_review.py` | **56 passed** (extra, directly affected by session-token changes) |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_phase517e_workspace.py` | **10 passed** (extra) |
| `.venv/bin/python /tmp/phase519_independent_verify.py` | **98/98** checks passed; exit 0 |

The probe counts include checks named `DEFECT:` that pass when the defect is reproduced; they are
positive confirmations of defects, not test failures. The full repository pytest suite and browser
suites were not run because the parallel Revision 8 audit owns `data/scenario_b_live` and related
processes. The browser suites were inspected statically (see F-6).

## 2. Independent probes (design and results)

Script: `/tmp/phase519_independent_verify.py` (temporary; not in the repository). All stores were
built from the frozen Revision 7 fixture under `tests/fixtures/uat_workspace_517/scenario_b_live`
into temporary directories; no live store was written. The probe prints no password or bearer token.

### 2.1 No-session boundary (real-like, non-synthetic)

- Direct `WorkspaceService.approve()` with the real Approver username and `actor_role="approver"`,
  no token → `WorkspaceSessionRequiredError`; no ledger row.
- Same refusal for direct `reject()`, `confirm_provisioning()`, and `answer_clarification()`.
- No decision/provisioning rows and the clarification remained open after all refused calls.
- No trusted account context → `TrustedAuthContextError`; no row.
- Asserted the probe case had a passing approval gate and was not synthetic.

### 2.2 Token attacks

Rejected: random/forged token, appended/truncated token, token issued by a foreign
`WorkspaceSessionStore`, 100 kB token, empty/whitespace token on a real contour. Also rejected:

- token for account A presented with `actor_id` B or with a case-variant of the username
  (`WorkspaceSessionIdentityMismatchError`);
- token whose role claim exceeds the session's trusted roles (`TrustedRoleClaimError`);
- Viewer, Reviewer, and Provisioning Authorizer sessions attempting approval (permission error);
- Approver session attempting provisioning confirmation; Viewer session attempting a clarification
  answer;
- a valid session after role downgrade or account removal (`WorkspaceSessionRoleChangedError`), and
  the token stayed invalid after roles were restored.

Positive: a valid session approved a real-like revision; the recorded actor/role/auth_method/session
id came from the session; the raw bearer token was absent from the review DB bytes while the public
session id was present. A subset role claim (`viewer` from an owner session) was ignored for
permission/recorded-role purposes; the recorded role remained the session's trusted full role.

### 2.3 Issuance, hashing, TTL, sign-out, sign-in wiring

- Token: 256-bit `token_urlsafe(32)`, 43 characters; public `session_id` 16 hex characters.
- Store keys are SHA-256 digests (`hashlib.sha256(token)`), not raw tokens; `repr()` of the issued
  object/principal/store state did not contain the token.
- 6 issuances produced distinct tokens and distinct session ids.
- Default TTL 900 s; `expires_at = issued_at + 900`; `SOWSPRINT_WORKSPACE_SESSION_TTL_SECONDS`
  positive override honoured; non-positive/invalid env values fall back to default; explicit
  non-positive constructor TTL rejected.
- Expiry at the exact boundary is rejected and the session is removed; a second attempt is
  “unknown/revoked”.
- Same bearer token was reusable for approval and then provisioning within TTL (documented bearer
  semantics; see residual risks).
- Sign-out/`revoke()` invalidated the current token; `revoke_user()` removed only that user's
  sessions; `clear()` emptied the store.
- Fake-Streamlit sign-in wiring test: wrong password created no session; correct password issued a
  token in server-side `st.session_state` (not the username/password); `current_identity()`
  revalidated; a second sign-in revoked the previous browser token; a tampered stored identity was
  cleared even with a valid token; a trusted role downgrade made `current_identity()` fail closed;
  sign-out cleared state and revoked the token; an API-key service account could not obtain a
  Workspace session via password sign-in.
- End-to-end default wiring: `demo/workspace_auth.sign_in` token used with an un-injected
  `WorkspaceService` and `SOWSPRINT_AUTH_USERS` succeeded; default publication re-binding also
  succeeded.

### 2.4 UI call-site verification

AST inspection of `demo/pages/6_Run_Approval.py` and `demo/pages/7_Clarifications.py` found every
`service.approve/reject/confirm_provisioning/answer_clarification` call passes `session_token` and
none passes `actor_role`. Tokens are read from server-side session state via
`current_session_token()`; no token print path was found.

### 2.5 Synthetic fallback and publication

- Synthetic no-session approval with `actor_role="approver"` is recorded as
  `auth_method="explicit_test"`, empty session id.
- That synthetic decision cannot satisfy real publication (`SYNTHETIC_NOT_ELIGIBLE`).
- A non-empty forged token on a synthetic contour is rejected; it does not fall back.
- A real-like ledger row marked `auth_method="explicit_test"` is rejected
  (`APPROVAL_SESSION_REQUIRED`).
- Genuine session-bound approval + genuine session-bound provisioning (trusted Provisioning
  Authorizer with session proof) → publication allowed.
- Raw approval row without session proof → `APPROVAL_SESSION_REQUIRED`.
- Raw provisioning row for a trusted Provisioning Authorizer without session proof →
  `PROVISIONING_TRUST_REQUIRED`.

### 2.6 Defects / limitations reproduced by the probes

- **F-1:** A live `ToolExecutor(dry_run=False)` with a raw provisioning row (no auth provenance) and
  an allowed decision executed a tool through a fake registry. The empty-ledger control was refused
  with `provisioning_not_confirmed`.
- **F-2:** `_import_ledger_rows()` raised `sqlite3.OperationalError: no such column: auth_method`
  when the source workspace's `provisioning.db` used the pre-#449 schema.
- **F-4 (documented ledger limitation, clarified):** direct
  `WorkspaceDecisionLedger.record(auth_method="session", session_id="fabricated-session-id")`
  produced a real-like approval that publication **accepted**. Direct
  `ProvisioningLedger.confirm(auth_method="session", session_id="fabricated-session-id", ...)`
  produced publication eligibility. The evaluator verifies only the presence of the magic fields,
  not that a session ever existed.
- **F-3:** After a raw provisioning row existed, a valid session-bound re-confirm call returned a
  case without error but the row stayed `auth_method=""` (ON CONFLICT DO NOTHING), and publication
  stayed blocked. A legacy raw approval likewise could not be replaced (service refused because a
  decision already existed).
- **F-5 (separate one-off probe):** with duplicate usernames in `SOWSPRINT_AUTH_USERS`, the password
  account builder keeps the last entry while `ServerAuthContext.roles_for()` returns the first; a
  password belonging to the later Viewer entry obtained a session with the first entry's Approver
  role. This is a malformed-configuration edge (normal `local_auth.merge_auth_users` deduplicates).

## 3. Findings by severity

### F-1 — High (scope/acceptance; not reachable from the current Scenario B Workspace UI): the live provisioning boundary does not consume the new proof

Evidence:

- `src/sowsprint/tools/executor.py:146-188` — live execution checks the supplied publication decision
  and then only `ProvisioningLedger.confirmed(run_id, revision)`. It never checks
  `auth_method="session"`, a session id, the trusted account store, or
  `evaluate_workspace_publication`.
- `scripts/workspace_provision.py:36-70` — checks legacy `workspace_review_state` (legacy
  decisions/approvals tables) and `ProvisioningLedger.confirmed`, then constructs settings with
  `dry_run_integrations=False` and calls `session.resume_approval(True)` with no actor/session. It
  hardcodes the Scenario A `data/runs.db` (line 36), so it cannot target the current Scenario B run
  id as written; it is still a live-capable path that ignores the new gate.
- `src/sowsprint/agents/nodes.py:1697-1716` and `1767-1786` — the graph's approval/tool policy uses
  the legacy `workspace_review_state` and `evaluate_publication`, not the Workspace session-bound
  `workspace_decisions` ledger; the tools node does not consult `evaluate_workspace_publication`.
- Probe result: live `ToolExecutor` accepted a raw provisioning row (no session proof) and invoked a
  fake tool. No external system was contacted.

Reachability: the currently running Scenario B Workspace (PID 2316473, verified in its process
environment) has `SOWSPRINT_DRY_RUN_INTEGRATIONS=true` and
`SOWSPRINT_WORKSPACE_STORE_ROOT=data/workspace-5.16d/real`
(`scripts/phase516d_workspace_launch.py:129-165`), and no Scenario B provisioning route is wired to
the Workspace UI. `.env` does have live integration
settings (`dry_run_integrations=False`, `publication_mode=live`, Jira/Notion configured), but those
apply to the legacy Scenario A provisioner/script, not to the current Workspace app. The issue's
stated future-provisioner criterion and the requirement that real provisioning consume the
publication-eligibility decision plus a separate provisioning authorisation record are therefore
**not implemented**. This is the main conditional blocker to closure.

### F-2 — Medium (introduced regression): refresh migration from a pre-#449 provisioning ledger fails

`src/sowsprint/workspace/refresh.py:511-526` computes `available` from the **target** columns only,
without intersecting the source columns. With a source provisioning DB that still has only
`run_id, revision, reviewer, destinations, created_at` (the current real Workspace does), the SELECT
includes `auth_method` and raises `sqlite3.OperationalError: no such column: auth_method`. Reproduced
in a temporary migration. No test covers `migrate_from`. Normal refresh without `migrate_from` is
unaffected. Fix by computing source columns and intersecting them as the decisions import already
does; add a regression test.

### F-3 — Medium (migration/UX): legacy approval/provisioning rows cannot be replaced

- `src/sowsprint/provisioning.py:92-108` uses `ON CONFLICT (run_id, revision) DO NOTHING`. A legacy
  raw row remains after a valid session-bound confirmation; the service returns success but
  publication remains `PROVISIONING_TRUST_REQUIRED`.
- `WorkspaceService.approve` refuses when any decision exists, so a pre-#449 approval without
  session proof can never be replaced with a session-bound approval for the same digest.
- This is fail-closed (not a bypass) and the current real Workspace has zero such rows, but there is
  no UI/API remediation path. Either replace the row with an audit trail or refuse with a clear
  message/document the migration requirement.

### F-4 — Medium (documented trust-boundary limitation; verification clarifies it): fabricated session provenance is accepted

`src/sowsprint/workspace/publication.py:492-506` and `605-615` check only
`auth_method == "session"` and a non-empty `session_id`. A direct DB/API writer can fabricate both
and pass publication; this is consistent with the report's documented “ledger is not
cryptographically signed / local filesystem or DB writer is the trust boundary” residual risk, and
with the excluded in-process threat model. However, the statement “forged ledger rows rejected”
should be read narrowly: rows lacking session proof are rejected; rows with fabricated session proof
are not. The existing test only covers missing/stripped proof. No remote/app-level bypass was found.

### F-5 — Low (hardening): duplicate usernames misbind roles between Authenticator and auth context

`src/sowsprint/security/auth.py:166-168` keeps the last duplicate username; 
`src/sowsprint/workspace/auth_context.py:70-78` returns the first. A manually configured duplicate
`SOWSPRINT_AUTH_USERS` entry can therefore give a password from a later Viewer entry a session with
an earlier Approver role. Normal generated local accounts deduplicate. Reject duplicate usernames
in both parsers or make them resolve identically.

### F-6 — Low (evidence gap/doc accuracy): browser test matrix and fixture count

- The 5.17F authorization-task threat-model test matrix asks for browser tests for forged role
  parameters, a stale session after a role downgrade, and token replay/expiry. The browser suites
  cover sign-in and UI role separation, but none cover expiry/downgrade/replay; the implementation
  report's browser check covers identity/role display, not those cases. Unit tests and this report's
  fake-Streamlit probe cover the underlying logic.
- The report says `tests/fixtures/**` contains 747 files; the actual count at verification time is
  478 files. The important fact (git-clean fixtures) still holds.
- The report's “future provisioner not enabled” wording should explicitly name the existing
  legacy Scenario A `scripts/workspace_provision.py` and `ToolExecutor` path that do not consume
  the new gate (F-1), so the residual risk is not implied to be absent.

### F-7 — Low (evidence gap): no before/after hash manifest for `data/workspace-5.16d/**`

The report claims that the workspace files tracked for preservation were byte-identical before/after,
but the workspace directory is not git-tracked and no baseline hash manifest for it was supplied. I
verified the current state (Revision 7, zero decisions, zero provisioning confirmations, no synthetic
marker); byte-identity of every workspace file before/after the implementation cannot be reproduced
from the evidence supplied. `tests/fixtures/**` and Scenario A files are verifiable (below).

## 4. Protected data and secret checks

- `git status --porcelain tests/fixtures data/runs.db data/clarifications.db` → **clean**.
- Scenario A hashes match the Phase 5.19 protected baseline:
  - `data/runs.db`: `6b1d57d4d1a9299f89ca2416bba4b97577b40ccdc4910d1a93486dc636f9ba61`
  - `data/clarifications.db`: `7339759d5df5a7d60b6ff585d2b8f87aeb672d282c725cd2431098b0e2306223`
- `git status --porcelain data/scenario_b_live` shows the expected Revision 8 audit changes:
  modified `runs.db`/`clarifications.db` and untracked audit dirs `0021`–`0026`. At the start of
  verification the tracked `runs.db-shm`/`-wal` sidecars were reported deleted; during verification
  (read-only SQLite access and/or the concurrent audit) they were present again and their bytes
  match `HEAD`, so they are now git-clean. The live store is at Revision 8 with 2 open
  clarifications; the real Workspace remains Revision 7 with 0 decisions and 0 provisioning
  confirmations. This is consistent with the separate audit agent's work. No logical live rows
  were written by this verification.
- No real approval/publication/provisioning was recorded.
- Secret scan of the new report/test/script/UI files, the new screenshot manifest and the current
  workspace runtime/streamlit logs found no scrypt hashes in docs, no `sowsprint_` API-key literals,
  no bearer-token literals, and no `"password"` JSON values. A representative screenshot shows only
  the signed-in username/role, not a password or token.
- `data/workspace-5.16d/real/review_workflow.db` has 0 `workspace_decisions`; its
  `provisioning.db` has 0 `provisioning_confirmations`.

## 5. Residual risks and documented limitations

- **Process-local store:** restart or another process/replica cannot validate the token; fail-closed.
  Documented. No shared store or signed tokens.
- **Bearer replay within TTL:** a stolen token can be replayed by the same username until expiry
  (15 min default); no per-request rotation. Documented. Sign-out revokes the current token; there is
  no global "sign out everywhere" UI or admin revoke flow, and no token rotation.
- **Password rotation:** role changes invalidate the session (verified). A password-hash-only change
  with unchanged roles does not invalidate an already-issued token before TTL; in practice the
  account store is loaded from process settings and a restart clears the in-memory store.
- **Unsigned ledger / local writer:** fabricated `auth_method`/`session_id` values are accepted
  (F-4). Protect the server/DB filesystem; this matches the documented threat model.
- **Direct low-level APIs:** `WorkspaceDecisionLedger.record`, `ProvisioningLedger.confirm`, and
  `ClarificationStore.answer` remain unauthenticated low-level stores; scripts in the repository use
  them directly. This is consistent with the documented in-process/local-execution boundary, but
  “session-bound principal on every write” is true for `WorkspaceService`/UI writes, not for every
  Python store call.
- **Legacy executor/script:** F-1. Must be updated or disabled before any real Scenario B
  provisioning; the existing Scenario A script and live `ToolExecutor` do not consume #449 proof.
- **Legacy rows:** F-3. Existing approvals/provisioning rows are preserved and fail closed; there is
  no upgrade path in this change.
- **Browser matrix:** F-6.
- **Duplicate usernames:** F-5.

## 6. Acceptance assessment

| Criterion | Assessment |
|---|---|
| Permissions from trusted server-side auth context | **Met** for Workspace service/UI; tested and probed. Duplicate-username configuration edge noted (F-5). |
| Session-bound principal on every Workspace write | **Met** for approve/reject/clarification/provisioning confirmation through `WorkspaceService`; UI passes `session_token` and no longer passes `actor_role`. Low-level stores remain unauthenticated (documented trust boundary). |
| Negative tests | **Met** at unit/service level (11/11 plus targeted suites and 98 probes); browser matrix for expiry/downgrade/replay is missing (F-6). |
| Publication/provisioning fail-closed | **Partially met:** publication handoff and the Workspace provisioning-confirmation boundary reject raw rows; the live provisioning executor/script do not consume the new gate (F-1) and fabricated ledger fields pass (F-4, documented). |
| Residual scope documented | **Mostly met**, but F-1/F-2/F-3/F-5/F-6/F-7 are not all documented accurately. |

## 7. Closure recommendation

**Do not close #449 unconditionally yet.** The core session-bound authorization work is sound.
Before closing:

1. Fix or explicitly track **F-2** (small, concrete refresh regression) and **F-3** (legacy row
   remediation/documentation).
2. Decide the **F-1** provisioning boundary: either update/disable the legacy live
   `ToolExecutor`/`workspace_provision.py` paths so none can authorize a real write without
   `evaluate_workspace_publication` (with trusted, session-bound provisioning proof), or re-scope
   #449 to the Workspace service boundary and open a follow-up issue that owns that gate. Real
   Scenario B approval/publication/provisioning remain blocked either way.
3. Correct the documentation claims in F-6/F-7 and add the missing browser tests when the parallel
   audit no longer owns the live stores.

If items 1–2 are accepted as tracked follow-ups by the lead, the core protocol can be treated as
**PASS WITH LIMITATIONS** and #449 can be closed with the draft comment below.

### Draft closing comment (only if the lead accepts the above re-scoping/follow-ups)

> Verified independently on 2026-12-28 (baseline `05b3d3f`, Scenario B Rev7; no production/test
> edits, no real approval/publication/provisioning, no external writes). The session-bound Workspace
> protocol is in place: password sign-in issues a random 256-bit server-side token (only its
> SHA-256 digest is stored; 15-minute default TTL), and approval, rejection, clarification answers
> and provisioning confirmation validate the token and record only the session principal and public
> session id. The service re-resolves trusted roles from `SOWSPRINT_AUTH_USERS`; forged/tampered/
> foreign/expired tokens, identity mismatches, over-claiming roles, role downgrades and removals,
> Viewer/Reviewer provisioning attempts, and raw approvals/provisioning rows are rejected. The
> author's check script passed 11/11, the targeted suites passed (11 auth + 24 follow-up/UAT + 17 +
> 23 + 56 + 10 extra), and 98/98 independent adversarial probes passed. No real approval,
> publication or provisioning is recorded in the real Workspace (Revision 7, 0 decisions, 0
> provisioning confirmations).
>
> Remaining blocked/limited by design or follow-up: real provisioning remains disabled for the
> Scenario B Workspace; the existing legacy Scenario A provisioning executor/script do not yet
> consume the new session-bound eligibility gate and must be gated/disabled before any real
> provisioning; the session store is process-local (no multi-replica/restart persistence); the
> ledger is not cryptographically signed (a server-side DB writer can forge provenance); legacy
> pre-#449 approval/provisioning rows cannot be upgraded in place; and there are known follow-ups
> for the refresh migration regression and browser coverage of expiry/downgrade/replay.

## 8. Files examined

- Task/report docs: `docs/fin-509/phase5.19-issue449-auth.md`,
  `docs/fin-509/phase5.17f-authorization-task.md`.
- Core code: `src/sowsprint/workspace/auth_session.py`, `auth_context.py`, `service.py`,
  `decisions.py`, `publication.py`, `refresh.py`, `roles.py`, `local_auth.py`, `config.py`,
  `src/sowsprint/provisioning.py`, `src/sowsprint/security/auth.py`, `src/sowsprint/tools/executor.py`,
  `src/sowsprint/agents/nodes.py`, `src/sowsprint/agents/runtime.py`.
- UI: `demo/workspace_auth.py`, `demo/pages/6_Run_Approval.py`,
  `demo/pages/7_Clarifications.py`, `demo/pages/5_Review_Approval.py`.
- Tests/scripts: `scripts/phase519_issue449_auth_check.py`,
  `tests/test_phase519_issue449_auth.py`, `tests/test_phase517f_uat_remediation.py`,
  `tests/test_phase517_uat_remediation.py`, `tests/test_workspace_pr447_followup.py`,
  `tests/test_uat_workspace_516.py`, `tests/test_phase516d_workspace.py`,
  `tests/test_phase515c_workspace_review.py`, `tests/test_phase517e_workspace.py`,
  `scripts/workspace_provision.py`, `scripts/phase516d_workspace_launch.py`.
- Data checked read-only: `data/workspace-5.16d/real/**` (meta, ledgers),
  `data/scenario_b_live/**` (Revision 8 state), `data/runs.db`, `data/clarifications.db`,
  `tests/fixtures/**`.

No production code, tests, live/history/fixture stores, or commits were modified by this
verification. Only this report and temporary files under `/tmp` were written.
