# Phase 5.19 — Issue #449 session-bound trusted authorization

**Baseline:** `05b3d3f` (PR #448), Scenario B **Revision 7** (frozen fixture
`tests/fixtures/uat_workspace_517/scenario_b_live`, digest
`873c1b5fcfd6432a95a6ef4344d8c94824518608c0d8b037ad7eda367eb3d94b`).
**Date:** 2026-12-28.
**Status:** implementation complete; changes left uncommitted. **No commit, paid LLM call, real
approval, rejection, clarification answer, provisioning, publication, Jira/Notion/Film action,
verifier/customer contact or external write was performed. External writes: 0.** Issue #449
**remains open** until the lead/reviewer independently verifies the evidence below.

> **Remediation (2026-12-28):** findings F-1..F-4 and the low findings of the independent
> verification are addressed in
> [`phase5.19-issue449-remediation.md`](phase5.19-issue449-remediation.md). That document adds the
> live-boundary gate, the F-2 refresh migration fix, F-3 legacy-row supersede semantics, the F-4
> server-signed session proof, duplicate-username rejection, the browser/service coverage notes and
> the before/after hash manifest. The fixture count in this historical report has been corrected
> from 747 to **478**.

This workstream did not touch the parallel Phase 5.19 Revision 8 audit work (`data/scenario_b_live`,
`scenario_b*`, `phase519*` audit-trail files); that agent concurrently added new Revision 8 audit
entries and updated its own Scenario B DBs while this work was in progress. The real Workspace
remains on **Revision 7** (`data/workspace-5.16d/real/workspace-meta.json` reports
`latest_revision: 7`, digest `873c1b5f…3d94b`). Frozen fixtures in `tests/fixtures/**` (478 files)
and the `data/workspace-5.16d/**` files tracked for preservation were byte-identical before/after
this workstream (excluding the restart-written `runtime.json`/`streamlit.log`).

## 1. What was wrong

Phase 5.17F resolved the caller's `actor_id` to roles in the trusted server-side
`SOWSPRINT_AUTH_USERS` store, and rejected role claims exceeding those roles, but the service still
trusted a **caller-supplied username string**. A direct Python caller who knew a real Approver's
username could invoke `WorkspaceService.approve()` without proving that a live authenticated
session existed. The authorization task record is
[`phase5.17f-authorization-task.md`](phase5.17f-authorization-task.md) §Remaining scope point 1.

## 2. Protocol implemented

### 2.1 Sign-in issues a server-side session

1. The Workspace login form calls the existing `sowsprint.security.Authenticator`
   (`SOWSPRINT_AUTH_USERS` password hashes; API keys are not used for human sign-in).
2. On a successful password check, `demo/workspace_auth.py` asks
   `WorkspaceSessionStore.issue(username, ServerAuthContext.from_settings())` for a session.
3. `issue()` requires a configured trusted account store, verifies the account exists, reads its
   **trusted role string from that store**, and generates:
   * a random 256-bit bearer token (`secrets.token_urlsafe(32)`);
   * a public, non-secret `session_id` (`secrets.token_hex(8)`) for the audit ledger;
   * `issued_at`, `expires_at` (default **15 minutes**, override with the positive integer
     `SOWSPRINT_WORKSPACE_SESSION_TTL_SECONDS`), and the account-store source.
4. Only the **SHA-256 digest** of the token is kept in the process-local
   `WorkspaceSessionStore`; the raw token is never written, logged, printed or put in the ledger.
   The raw token is stored only in Streamlit server-side `st.session_state` and is not displayed.
5. `sign_out()` revokes the token; a fresh sign-in revokes the previous token for that browser
   session. A server restart clears the store (users sign in again).

### 2.2 Every write validates the session

`WorkspaceService._authorize_write` is used by **approval, rejection, clarification answer and
provisioning confirmation**. With a token it calls
`WorkspaceSessionStore.validate(token, auth_context)` and then:

* rejects unknown/tampered/foreign-process tokens (`WorkspaceSessionInvalidError`);
* rejects expired tokens (`WorkspaceSessionExpiredError`) and removes them;
* re-reads the account from the trusted store and rejects removal or any role-set change
  (`WorkspaceSessionRoleChangedError`) — this invalidates stale sessions after a role downgrade or
  upgrade;
* rejects a supplied `actor_id` that differs from the session username
  (`WorkspaceSessionIdentityMismatchError`);
* rejects a role claim exceeding the session's trusted roles (`TrustedRoleClaimError`) and
  enforces the requested permission from the trusted roles;
* returns only the session's username, trusted role string, `auth_method="session"`, public
  `session_id` and source. The service records **those** values, never the caller's strings.

The Streamlit pages no longer pass `actor_role` on any write path (`6_Run_Approval.py`,
`7_Clarifications.py`). They pass the authenticated username for UI display and the opaque
`session_token`. `actor_role` remains a keyword parameter only for the documented synthetic
test/diagnostic fallback below.

### 2.3 Ledger binding and preservation

`workspace_decisions` gained additive columns `auth_method`, `session_id`, `auth_source`
(`decisions.py`); `provisioning_confirmations` gained `auth_method`, `actor_role`, `session_id`,
`auth_source` (`provisioning.py`). Existing databases are migrated with `ALTER TABLE ... ADD COLUMN`
only when a write opens the ledger. Read paths tolerate old schemas: historical rows are readable
and carry empty provenance. Existing rows are never rewritten, deleted or re-ordered by this change.
`refresh.py` now copies the new provenance columns too, so an isolated refresh does not silently
strip the proof. The synthetic reset still removes only synthetic rows.

* Real/session write: `auth_method="session"`, `actor_role` = trusted role string, `session_id`,
  `auth_source`.
* Synthetic fixture fallback: `auth_method="explicit_test"`, empty `session_id`.
* Legacy rows/direct `WorkspaceDecisionLedger.record(...)`: empty provenance.

### 2.4 Real contour fails closed without a trusted session

For a **non-synthetic** contour:

* no token + trusted store configured → `WorkspaceSessionRequiredError`;
* no token + trusted store missing/broken → `TrustedAuthContextError` (existing fail-closed path);
* there is **no** real fallback to username/role parameters.

Synthetic fixtures retain the historical explicit test-role fallback so the independent synthetic
product tests stay green. When a synthetic contour does have a trusted store configured, the old
behaviour also remains: unknown identities and claims exceeding the trusted roles are rejected. The
fallback decision is visibly marked `auth_method="explicit_test"` and can never satisfy real
publication.

### 2.5 Publication and provisioning re-verification

`evaluate_workspace_publication` remains an **offline eligibility** evaluator (no external call).
For a real publication it now additionally requires:

* the active approval row to have `auth_method="session"` and a non-empty public `session_id`
  (`PublicationCode.APPROVAL_SESSION_REQUIRED`); a raw ledger row
  forged with a real Approver username/role has no session proof and is refused;
* the trusted actor re-bind and Approver-role checks already introduced in Phase 5.17F
  (`TRUSTED_IDENTITY_REQUIRED`, `TRUSTED_ROLE_CLAIM_MISMATCH`, `APPROVER_ROLE_MISSING`);
* an existing provisioning confirmation for a real contour to re-bind to the trusted store, hold
  the separate `provisioning_authorizer` role, not exceed it, **and** carry session provenance
  (`PROVISIONING_TRUST_REQUIRED` otherwise). A raw provisioning row cannot authorise publication.
  A missing confirmation keeps the existing `PROVISIONING_NOT_CONFIRMED` result.

The future real Jira/Notion/Film provisioner is not enabled. It must consume this eligibility
decision plus a separate provisioning authorisation record in a later task; the current service
only records local provisioning confirmations.

### 2.6 Role separation (unchanged, now session-proven)

Viewer (view), Reviewer (review/request changes/clarifications), Approver (final approve/reject,
clarifications), Provisioning Authorizer (separate provisioning confirmation) remain separate.
Session principals carry only the roles resolved from the trusted store, so a viewer token cannot
claim approver, an approver token cannot provision, and a provisioning-authorizer token cannot
approve.

## 3. Threat model

| Threat | Result |
|---|---|
| Direct Python call with a known Approver username (+ role string) and no session | Rejected in a real contour (`WorkspaceSessionRequiredError`); no ledger row |
| Forged/random/tampered token, or a token from a different server store | Rejected (`WorkspaceSessionInvalidError`) |
| Stolen token replayed with another actor identity | Rejected (`WorkspaceSessionIdentityMismatchError`); possession alone does not let it claim a different username |
| Expired token | Rejected and removed (`WorkspaceSessionExpiredError`) |
| Account role downgraded/removed after sign-in | Session invalidated (`WorkspaceSessionRoleChangedError`); UI next render asks for sign-in |
| Caller supplies a role claim exceeding trusted roles | Rejected (`TrustedRoleClaimError`) |
| Viewer/Reviewer/Approver/Provisioning Authorizer separation | Enforced from the session's trusted roles |
| Real write with no trusted account context | Fails closed (`TrustedAuthContextError`) |
| Raw approval row inserted directly into the ledger without session proof | Real publication refused (`APPROVAL_SESSION_REQUIRED`) |
| Raw provisioning confirmation without trusted session/role proof | Real publication refused (`PROVISIONING_TRUST_REQUIRED`) |
| Tampered session metadata / unknown actor in the ledger | Refused (`APPROVAL_SESSION_REQUIRED` / `TRUSTED_IDENTITY_REQUIRED`) |
| Bearer token stolen and replayed by the **same** username within its TTL | Accepted by design (standard bearer-session semantics); keep TTL short, loopback-only deployment, HTTPS/SSH tunnel, revoke at sign-out/restart |
| Malicious in-process code execution | Can call `WorkspaceSessionStore.issue()` directly; outside the HTTP/service boundary threat model. Deployment must protect the Process/Config/DB |
| Local filesystem/DB writer | Phase 5.19 originally left provenance unsigned; the remediation adds a server-signed `session_proof` (HMAC with a server-side secret). A writer who also holds the shared secret can still forge; protect the server/DB and the secret. See the remediation report |
| Multi-replica deployment | Not supported by the in-memory store; tokens issued by another process are unknown (fail closed). A shared store or signed server tokens with a shared key is required first |

## 4. Negative and positive tests

New file: [`tests/test_phase519_issue449_auth.py`](../../tests/test_phase519_issue449_auth.py)
(**11 passed**):

1. `test_real_write_without_session_is_rejected_even_for_known_approver` — approve, reject,
   provisioning confirmation and clarification answer all require a session in a real contour.
2. `test_real_write_without_trusted_context_fails_closed` — no trusted store → no write.
3. `test_valid_session_authorizes_real_approval_and_records_only_public_proof` — trusted actor/role
   recorded; `auth_method="session"`; raw token absent from the ledger; publication eligible.
4. `test_forged_tampered_and_stolen_tokens_are_rejected` — forged, modified, foreign-store tokens;
   token with another actor identity.
5. `test_expired_token_is_rejected` — fake clock expiry; no ledger row.
6. `test_role_claim_exceeding_the_session_is_rejected` — viewer claiming approver; reviewer cannot
   provision.
7. `test_role_change_or_account_removal_invalidates_an_existing_session` — downgrade invalidates
   and the token stays invalid.
8. `test_viewer_reviewer_approver_and_provisioner_are_separated_with_sessions` — all four roles,
   approve/reject/provision boundaries with live session tokens.
9. `test_publication_rejects_forged_and_tampered_session_provenance` — raw forged approval rejected;
   genuine session approval accepted; stripped session id or unknown actor rejected.
10. `test_publication_requires_trusted_session_bound_provisioning_confirmation` — raw provisioning
    row for a trusted Provisioning Authorizer rejected (`PROVISIONING_TRUST_REQUIRED`).
11. `test_synthetic_explicit_test_fallback_is_marked_and_never_publication_authority` — synthetic
    fallback works, is marked `explicit_test`, and cannot satisfy real publication.

Existing tests updated only where the new contract intentionally changed (never weakened):
`tests/test_phase516d_workspace.py` real-contour product tests now present a session token;
`tests/test_phase517f_uat_remediation.py` real-publication test uses a session; 
`tests/test_phase517_uat_remediation.py` frozen real clarification test uses a session.
Synthetic tests keep their explicit fallback.

### Test evidence (this run)

| Check | Result |
|---|---|
| `tests/test_phase519_issue449_auth.py` | **11/11 passed** |
| `tests/test_workspace_pr447_followup.py` (unchanged) | **12/12 passed** |
| `tests/test_uat_workspace_516.py` (updated audited expectation preserved) | **12/12 passed** |
| `tests/test_phase517f_uat_remediation.py` | **23/23 passed** |
| Unit workspace suites: `test_phase516d_workspace.py`, `test_phase515c_workspace_review.py`, `test_phase517_workspace_gate.py`, `test_phase517_uat_remediation.py`, `test_phase517e_workspace.py`, `test_phase517d_audits.py`, follow-up, UAT 5.16, Phase 5.17F UAT, new auth suite | **168 passed** |
| Browser suites: `test_phase516d_workspace_browser.py` + `test_phase517_uat_remediation_browser.py` | **21 passed** |
| Browser suites: `test_phase517e_workspace_browser.py` + `test_phase515c_workspace_browser.py` | **19 passed** |
| Browser: `test_phase517f_workspace_browser.py` | **4 passed** |
| Browser: attached `test_pr448_findings_navigation.py` | **2/2 passed** |
| `scripts/phase519_issue449_auth_check.py` | **11/11 checks passed** |
| `ruff check src tests app.py scripts` | see final report (no findings) |
| Real/synthetic app smoke sign-in after restart | passed (see UX report for PIDs/URLs) |

The full `pytest tests/ -o addopts="" -q` was not run in this workstream because another agent's
paid Revision 8 audit process owns `data/scenario_b_live` and related tests/processes; the lead/CI
should run the full suite. Targeted suites above cover every workspace module and browser path.

## 5. Independent verification procedure

1. Inspect the diff for `src/sowsprint/workspace/{auth_session,auth_context,service,decisions,publication,refresh}.py`,
   `src/sowsprint/provisioning.py`, `demo/workspace_auth.py`, `demo/pages/{6_Run_Approval,7_Clarifications}.py`
   and the new tests. Confirm no UI call passes `actor_role` and no token is logged/printed.
2. Run:
   ```bash
   .venv/bin/python scripts/phase519_issue449_auth_check.py
   .venv/bin/python -m pytest -q -o addopts="" \
     tests/test_phase519_issue449_auth.py tests/test_workspace_pr447_followup.py \
     tests/test_uat_workspace_516.py tests/test_phase517f_uat_remediation.py
   ```
   Expected: script 11/11; tests 11 + 12 + 12 + 23 passed.
3. Direct-call check on a temporary store (never the real one): build a real-like workspace from the
   frozen Revision 7 fixture and call `WorkspaceService.approve(actor_id="approver",
   actor_role="approver", ...)` without `session_token`; it must raise `WorkspaceSessionRequiredError`
   and leave no decision. The script above performs exactly this.
4. Browser check (temporary loopback launch, real Revision 7 fixture): sign in, then confirm the
   Workspace pages show the signed-in identity and that synthetic approval/clarification actions
   still work; check the session has no client-supplied role control. The existing browser suites
   cover this.
5. Verify protected data: `tests/fixtures/**` (478 files) and `data/workspace-5.16d/**` (excluding
   the restart-written `runtime.json`/`streamlit.log`) are byte-identical to the baseline hash list.
   `data/scenario_b_live/**` is owned by the concurrent audit agent and it added new Revision 8
   audit entries during this work; this workstream made no writes there. The real app remains
   Revision 7.
6. Confirm no Jira/Notion/Film/customer/paid call was made (external writes 0; no real provisioning
   routes enabled).
7. Only after independent sign-off should Issue #449 be closed. Draft closing evidence: protocol
   above, tests green, script 11/11, protected hashes unchanged, real support remains disabled.

## 6. Remaining scope and limitations

* **Real provisioning is still disabled.** No Jira/Notion/Film integration, deployment,
  provisioning, publication, verifier or customer contact is enabled by this change. The future
  provisioner must require this publication eligibility plus a separate provisioning authorisation
  record; a UI claim is never sufficient.
* **Session store is process-local.** Multi-replica or restart-surviving sessions need a shared
  server-side store or signed tokens with a shared key. Today another process/restart makes the
  token unknown and fails closed.
* **Credential/account rotation.** Role changes/account removal invalidate existing sessions
  automatically (tested). Rotation of the local mode-600 credentials file (`local_auth.py`) should
  be done by the operator at launch; existing browser sessions still expire/are invalidated when
  the account store changes. No automatic file rotation is added.
* **API-key/service accounts.** Human Workspace sign-in uses passwords only; API keys never obtain
  a Workspace session and therefore cannot approve or provision. The operator must not add a
  password hash for a service account.
* **Legacy paths.** `demo/pages/5_Review_Approval.py` is a separate demo-fixture workflow
  (`sowsprint.review.decisions`/`workflow`, not the Scenario B workspace approval ledger) and was
  not changed. Chainlit's legacy approval path remains blocked for Workspace-managed runs by the
  existing `legacy_chainlit_approval_blocked` guard. A full audit of other direct
  `WorkspaceDecisionLedger.record` callers (scripts/tests only in this repo) is recommended.
* **Ledger provenance is now server-signed (remediation).** A local DB writer without the server
  secret cannot forge `session_proof`; a writer who also obtains the secret still can. Proofs are
  process-local unless `SOWSPRINT_WORKSPACE_SESSION_SECRET` is shared. See the remediation report.
* **No real-world paid/provisioning validation** was performed by design.

## 7. Files changed

Code: `src/sowsprint/workspace/auth_session.py` (new),
`service.py`, `decisions.py`, `publication.py`, `refresh.py`, `src/sowsprint/provisioning.py`,
`demo/workspace_auth.py`, `demo/pages/6_Run_Approval.py`, `demo/pages/7_Clarifications.py`.

Tests/scripts: `tests/test_phase519_issue449_auth.py` (new),
`tests/test_phase516d_workspace.py`, `tests/test_phase517_uat_remediation.py`,
`tests/test_phase517f_uat_remediation.py`, `scripts/phase519_issue449_auth_check.py` (new),
`scripts/phase519_workspace_nav_screenshots.py` (new), plus the UX-01 test changes in the companion
report.

Docs: this file and
[`phase5.19-ux01-findings-navigation.md`](phase5.19-ux01-findings-navigation.md).
