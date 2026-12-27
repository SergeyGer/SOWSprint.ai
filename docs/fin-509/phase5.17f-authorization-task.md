# Phase 5.17F — separate authorization / role-claim task

**Type:** follow-up engineering task (draft issue text for the lead to create on GitHub).
**Priority:** required before real provisioning and before any non-synthetic
approval/publication. No real provisioning, approval, publication or external write was performed in
Phase 5.17F.

## What Phase 5.17F already implements

* New `src/sowsprint/workspace/auth_context.py` resolves the authenticated account's roles from the
  trusted **server-side** `SOWSPRINT_AUTH_USERS` account store (the same store the existing
  `Authenticator` uses) and binds them to the account identity.
* `WorkspaceService._authorize_write` (used by approval, rejection, clarification answers and
  provisioning confirmation) no longer trusts a caller-supplied `actor_role` on its own:
  * a configured trusted store is authoritative; a role claim that exceeds the account's trusted
    roles is rejected (`TrustedRoleClaimError`);
  * an unknown identity is rejected (`UnauthenticatedDecisionError`);
  * the trusted role string — not the caller's claim — is recorded;
  * a **non-synthetic (real)** contour without a configured trusted context fails closed
    (`TrustedAuthContextError`).
* `evaluate_workspace_publication` re-binds a real approval's actor to the trusted server-side
  account store and refuses a ledger row whose actor is unknown, whose recorded claim exceeds the
  trusted roles, or whose account lacks the Approver role.
* Negative tests are in `tests/test_phase517f_uat_remediation.py`: Viewer identity forging
  `actor_role="approver"`; Approver claiming `provisioning_authorizer`; empty/unknown identity;
  real contour without a trusted context; forged ledger row on the real publication path.
* Synthetic test fixtures keep the historical explicit test-role fallback only when **no** trusted
  store is configured, so the independent follow-up acceptance tests stay green. A synthetic
  contour with a configured store is bound to it as well.

## Remaining scope (the separate task)

1. **Session proof at the service boundary.** `WorkspaceService` currently receives `actor_id` from
   the UI session and resolves its roles from the trusted account store. A direct Python caller
   who knows a real Approver username could still call the service with that username without
   presenting a session credential. Issue a server-side, short-lived session/principal token at
   sign-in and require it (or an equivalent authenticated request context) on every write, then
   bind the token to the username and role resolution.
2. **Role claim transport.** Stop passing `actor_role` from the UI at all once the session-bound
   principal is required; keep it only as an explicit test/diagnostic parameter.
3. **Credential rotation and the local auth users file.** Define how role changes invalidate
   existing sessions, how the mode-600 local credentials file is rotated, and how API-key/service
   accounts are excluded from human approval.
4. **Full non-synthetic provisioning boundary.** Provisioning confirmation already requires the
   trusted context; the future real Jira/Notion/Film provisioner must consume the
   publication-eligibility decision plus a separate provisioning authorisation record, never trust
   a UI claim.
5. **Audit of legacy paths.** Confirm no other call path (Chainlit legacy approval, direct
   `WorkspaceDecisionLedger.record`, external scripts) can record an authority-bearing decision
   outside the trusted service path.
6. **Threat-model test matrix.** Add browser tests for a signed-in Viewer/Reviewer forging role
   parameters, a stale session after a role downgrade, and a session token replay/expiry.

## Draft GitHub issue

**Title:** Workspace 5.17F follow-up — require session-bound trusted principals for approval and
real provisioning

**Body:**

Phase 5.17F removed reliance on a caller-supplied `actor_role` for Workspace writes and added a
trusted server-side account-store binding, including fail-closed behaviour for real approvals and
publication. The remaining gap is session proof at the service boundary: the service still accepts
an `actor_id` string from the Streamlit session and resolves roles server-side, so a direct caller
who knows an Approver username could invoke it without proving a live authenticated session.

Scope:
- issue and verify a server-side, short-lived authenticated principal/session token for every
  Workspace write (approval, rejection, clarification answer, provisioning confirmation);
- bind the token to the username and resolve roles from the trusted account store;
- remove `actor_role` from the UI write path once the principal token is required;
- ensure the future real Jira/Notion/Film provisioner consumes publication eligibility plus a
  separate provisioning authorisation record;
- cover role downgrade/stale-session, token replay/expiry and forged-parameter cases in tests.

Acceptance: negative tests for forged role claims, unknown identities and real non-synthetic
writes are green; the independent Role/RBAC tests still pass; no real provisioning is enabled until
this task is complete.
