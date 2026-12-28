# Phase 5.19 — Issue #449 independent-verification remediation

**Date:** 2026-12-28
**Baseline:** uncommitted Phase 5.19 session-bound authorization work (Issue #449), on top of
`05b3d3f`; real Workspace still **Revision 7** (`data/workspace-5.16d/real`).
**Scope:** fixes for findings F-1..F-4 and the low-severity findings F-5/F-6/F-7 of
[`phase5.19-issue449-independent-verification.md`](phase5.19-issue449-independent-verification.md).
**Status:** code and tests uncommitted. No paid LLM call, real approval/rejection/publication/
provisioning, Jira/Notion/Film/verifier/customer contact, commit or external write was performed.
**External writes: 0.** Real provisioning/publication remain disabled in practice.

This document maps each finding to the fix and the tests that re-verify it. The original protocol
description remains in [`phase5.19-issue449-auth.md`](phase5.19-issue449-auth.md); where this document
adds a stronger proof or remediation path, this document is authoritative.

## Summary of fixes

| Finding | Severity | Fix | Negative / positive tests |
|---|---|---|---|
| F-1 live provisioning ignored session proof | High | `ToolExecutor` live path, graph approval/tools nodes, and `scripts/workspace_provision.py` now consume the trusted Workspace gate for Workspace-managed runs. Live execution requires `evaluate_workspace_publication(..., require_provisioning=True)`: current revision/digest, session-bound + server-verifiable approval and provisioning proofs, trusted roles, valid audit trail. The legacy script's live path is disabled; only `--check` exists. | `tests/test_phase519_issue449_remediation.py`: raw row, legacy approval, missing confirmation, stale/missing digest, forged fields, graph tools-node path all refused with zero registry calls; full session-bound path allowed. `scripts/phase519_issue449_auth_check.py` checks 12–14. |
| F-2 refresh migration crashed on pre-#449 schema | Medium | `refresh._import_ledger_rows` now intersects wanted columns with the **source** schema and adds the missing target columns (`session_proof`, `supersedes_decision_id` included). Existing rows are preserved with empty provenance. | `test_refresh_import_migrates_pre_449_schemas_and_preserves_rows` (both provisioning and decision legacy schemas); auth check check 15. |
| F-3 legacy rows could not be replaced | Medium | A fresh session-bound approval may supersede an untrusted/legacy approval via the append-only decision ledger (`supersedes_decision_id` records the old row; history is preserved). A fresh session-bound provisioning confirmation replaces a legacy/untrusted row and archives it in `provisioning_confirmation_history`. A trusted session-bound row is never overwritten by another write or by a raw/legacy call. The service verifies the resulting confirmation and raises instead of reporting false success. | `test_legacy_approval_is_superseded_by_fresh_session_bound_approval`, `test_legacy_provisioning_row_is_superseded_by_session_bound_confirmation`, `test_service_does_not_report_success_when_a_legacy_row_remains`; auth checks 16–17. |
| F-4 forged `auth_method`/`session_id` satisfied publication | Medium | New server-signed proof (`session_proof`) on both ledgers: HMAC-SHA256 over action, run id, revision number, snapshot digest, actor, trusted role, public session id, auth source, issue/expiry timestamps and (for provisioning) destinations. Publication re-verifies the MAC, every bound field and expiry. `WorkspaceService` signs only after a live token was validated. | `test_publication_rejects_fabricated_and_expired_session_proofs`, `test_fabricated_provisioning_session_fields_are_rejected`; auth check 18. |
| Low — duplicate usernames misbound roles | Low | `Authenticator` and `ServerAuthContext` both reject duplicate usernames; the context fails closed with an error instead of choosing the first entry. `from_accounts` injected contexts reject duplicates too. | `test_duplicate_usernames_are_rejected_by_both_parsers`; auth checks 19–20. |
| Low — browser matrix / fixture count | Low | Fake-Streamlit wiring tests cover token expiry, role downgrade, account removal, replay/revocation and sign-out. A real Playwright browser test now verifies that after the server-side session expires, the next harmless rerun asks for sign-in again. Fixture count corrected to **478** in the auth report. Role-change/replay remain at the service/fake-Streamlit layer because they need an account-store reload or access to the server-only token. | `test_fake_streamlit_sign_in_expiry_downgrade_removal_and_replay`, `tests/test_phase519_issue449_auth_browser.py`; auth report count corrected. |
| Low — no before/after manifest for `data/workspace-5.16d/**` | Low | Added [`phase5.19-issue449-remediation-manifest.json`](phase5.19-issue449-remediation-manifest.json) with SHA-256 values captured before and after this remediation for `data/workspace-5.16d/**`, `tests/fixtures/**`, and the protected Scenario A databases. | Manifest records `unchanged: true`. |

## F-1 — live provisioning boundary details

* `src/sowsprint/workspace/live_boundary.py` (new): `workspace_run_managed()` classifies a run by
  whether its id has saved revisions in the configured Workspace store; `evaluate_workspace_live_gate()`
  evaluates the trusted Workspace gate (`evaluate_workspace_publication(..., require_provisioning=True)`)
  and refuses empty/stale digests. An unreadable Workspace store fails closed.
* `src/sowsprint/tools/executor.py`: the live branch detects Workspace-managed runs and refuses any
  batch whose gate is not allowed; the raw `ProvisioningLedger.confirmed()` check remains only for
  non-Workspace (legacy Scenario A) runs. A raw/legacy row can never authorise a Workspace-managed
  live call. Optional `workspace_config` and `auth_context` constructor arguments exist for server
  wiring/tests; the default resolves the environment (`SOWSPRINT_WORKSPACE_*`, `SOWSPRINT_AUTH_USERS`).
* `src/sowsprint/agents/nodes.py`: for Workspace-managed runs the approval node no longer trusts
  `workspace_review_state`; it requires the Workspace approval gate (with session proof) and fails
  closed otherwise. The tools node derives its publication decision from the Workspace gate and
  requires the separate provisioning confirmation in live mode. Non-Workspace runs keep the legacy
  review-state path.
* `scripts/workspace_provision.py`: live execution is **disabled** (exit 2, no integration settings,
  no graph resume). `--check` performs a read-only Workspace gate evaluation and never provisions.
  Legacy Scenario A runs are refused as well; only a session-bound Workspace gate can authorise
  provisioning, and the future real integration is a separate task.
* Real provisioning remains disabled: no Jira/Notion/Film client is constructed by the script, and
  the real Workspace has no approval or provisioning confirmation.

## F-2 — migration details and limitations

`_import_ledger_rows()` creates/alters the target schema and then selects only columns present in
**both** the source and target schemas. A pre-#449 source provisioning table with only
`run_id, revision, reviewer, destinations, created_at` migrates successfully; the imported row keeps
empty `auth_method`/`actor_role`/`session_id`/`auth_source`/`session_proof`. The decisions import
also copies the new proof and supersede columns when the source has them. Migration does not invent
session proof for legacy rows: they stay fail-closed for real publication until remediated as below.

## F-3 — remediation / supersede path

**Approval (append-only):** `WorkspaceService.approve()`/`reject()` may record a new session-bound
decision over an existing approval only when the existing approval is not trustworthy under the
current gate checks (no session proof, legacy `explicit_test`, invalid/expired proof, unknown actor,
wrong/over-claimed role). The new row is latest and carries `supersedes_decision_id`; the old row
stays in history. A **trusted** session-bound approval, and any rejection, cannot be replaced.
Operators remediate a legacy approval by signing in again and approving the current revision; the
new session-bound row takes precedence.

**Provisioning:** `ProvisioningLedger.confirm()` returns the authoritative row. A new session-bound
confirmation with a valid proof replaces a legacy/untrusted/expired row; the replaced row is copied
to `provisioning_confirmation_history` with an archive timestamp and reason. A valid session-bound
row is never overwritten, and raw/legacy writes never overwrite anything. `WorkspaceService`
post-validates the returned confirmation and raises `WorkspaceDecisionError` rather than returning
success if an untrusted row would remain.

Remediation sequence for an existing legacy Workspace: (1) sign in, (2) record a fresh session-bound
approval for the current revision (supersedes the legacy approval), (3) sign in as Provisioning
Authorizer and confirm provisioning (supersedes the legacy confirmation), (4) re-check publication
eligibility. The old rows remain as audit evidence.

## F-4 — server-verifiable proof and residual limitations

* Module: `src/sowsprint/workspace/session_proof.py`. Proof string:
  `sp1.<base64url(canonical JSON payload)>.<hmac-sha256 hex>`. Payload fields: version, action
  (`approve`/`reject`/`confirm_provisioning`), `run_id`, `revision_number`, `snapshot_digest`,
  `actor_id`, `actor_role`, `session_id`, `auth_source`, `issued_at`, `expires_at`, `destinations`.
* Signing key: `SOWSPRINT_WORKSPACE_SESSION_SECRET` when configured, otherwise a random 256-bit key
  generated once per process (same scope as the in-memory session store). The key is never stored in
  a ledger or printed. Constant-time MAC comparison; field equality checks prevent copying a proof to
  another run/revision/digest/action/actor/role/session; `expires_at` is enforced.
* Ledger schema additions (additive, old DBs migrate on open): `workspace_decisions.session_proof`,
  `workspace_decisions.supersedes_decision_id`; `provisioning_confirmations.session_proof`;
  `provisioning_confirmation_history` for superseded rows.
* Publication codes: `APPROVAL_SESSION_PROOF_INVALID` and
  `PROVISIONING_SESSION_PROOF_INVALID` (existing session-required codes remain for missing magic
  fields).
* Backward compatibility: old rows are readable; legacy/synthetic rows keep their old behaviour for
  synthetic state; a real publication with a missing/invalid proof fails closed. A session-bound row
  recorded before this remediation (no proof) is therefore not eligible for real publication and
  must be re-recorded through the remediation path.
* **Session-TTL consequence:** proofs expire at the issuing session's `expires_at` (15 min default).
  An approval/provisioning confirmation recorded in an expired session no longer authorises
  publication; sign in again and re-record it (the F-3 path allows superseding an expired approval).
* **Residual:** the proof is only as strong as the server secret. In-process code can read it; a DB
  writer who also knows the shared secret can forge a row. Multi-process/restart verification
  requires setting the same `SOWSPRINT_WORKSPACE_SESSION_SECRET` everywhere; otherwise a proof from
  another process/restart is refused (fail closed). The session store itself remains process-local;
  a shared store/signed tokens remains a follow-up. This is documented, not silently accepted.

## Tests and commands run

| Check | Result |
|---|---|
| `.venv/bin/ruff check src tests app.py scripts` | All checks passed |
| `.venv/bin/python scripts/phase519_issue449_auth_check.py` | **20/20** (original 11 + 9 remediation checks) |
| `tests/test_phase519_issue449_auth.py` | **11 passed** |
| `tests/test_phase519_issue449_remediation.py` (new) | **16 passed** |
| `tests/test_workspace_pr447_followup.py` | **12 passed** |
| `tests/test_uat_workspace_516.py` | **12 passed** |
| `tests/test_phase517_uat_remediation.py` | **17 passed** |
| `tests/test_phase517f_uat_remediation.py` | **23 passed** |
| Workspace units: `test_phase516d_workspace.py`, `test_phase515c_workspace_review.py`, `test_phase517_workspace_gate.py`, `test_phase517e_workspace.py`, `test_phase517d_audits.py` + auth/follow-up/UAT/517/517f batch | **183 passed** |
| Browser suites: `test_phase516d_workspace_browser.py`, `test_phase517_uat_remediation_browser.py`, `test_phase517e_workspace_browser.py`, `test_phase515c_workspace_browser.py`, `test_phase517f_workspace_browser.py`, `test_pr448_findings_navigation.py`, new `test_phase519_issue449_auth_browser.py` (expiry, **1 passed**) | **45 passed, 1 failed** on the combined run; the single failure was the frozen-rev6 clarification `Location:` timing assertion, and the isolated rerun **passed**; `test_phase517_uat_remediation_browser.py` alone then **5 passed** |
| Extra graph/release-2.1 suites: `test_agents_graph.py`, `test_release_2_1_roles.py`, `test_release_2_1_open_run.py`, `test_release_2_1_publication.py`, `test_release_2_1_blockers.py` | **135 passed** |
| Extra workspace units: `test_workspace_pages.py` + workspace review/gate/audits/516d + follow-up/UAT | **117 passed, 12 skipped** (skipped browser-only cases in those files) |
| Full pytest suite | deferred to lead/CI (other agent owns Scenario B live stores and revision tests) |

Real Workspace remains Revision 7 with zero decisions and zero provisioning confirmations; no real
approval/publication/provisioning was performed. Protected `tests/fixtures/**` still contains **478**
files; the manifest records the before/after hashes.

## Residual limitations / follow-ups

* Real Jira/Notion/Film provisioning remains disabled; future integration must consume the same gate
  plus a separate provisioning authorization.
* The supersede semantics are implemented in the service/ledger API. The current Streamlit screens
  still return early when a decision/provisioning row exists, so an operator who actually hits a
  pre-#449 legacy row must remediate it through a server-side `WorkspaceService` call with a valid
  session (or a future explicit UI action). The real Workspace has zero such rows today; a UI
  remediation control is a follow-up.
* Legacy Scenario A live `ToolExecutor` path still accepts its own raw confirmation (release 2.1
  compatibility); it is outside Workspace-managed runs. `scripts/workspace_provision.py` live mode is
  disabled for all runs in this phase.
* HMAC signing key is process-local unless `SOWSPRINT_WORKSPACE_SESSION_SECRET` is configured; a
  restart/another process cannot verify old proofs (fail closed). Multi-replica/restart needs the
  shared secret (or a shared session store).
* Proofs expire with the issuing session TTL; approval and provisioning must be re-recorded after
  expiry. This is stricter than the previous unsigned-row behaviour.
* Bearer tokens remain reusable within TTL for the same session (standard bearer semantics); sign-out
  and fresh sign-in revoke the browser token, role changes/account removal invalidate sessions.
* Browser automation now covers session expiry. Role-downgrade/removal and replay are still not
  browser-driven: the server-side token is not exposed to the browser and a role change requires an
  account-store reload (which also resets the process-local session store). Service and fake-
  Streamlit wiring tests cover those paths.
* Full repository test suite and independent re-verification remain for the lead/CI.
* The combined browser run showed one timing-sensitive failure in the frozen-rev6 clarification
  `Location:` assertion; the test passes on rerun and the file passed alone (5/5). Treat it as a
  pre-existing/flaky browser timing issue, not a session-auth regression; CI should watch it.

## What the independent re-verifier should test

1. For a Workspace-managed temp run, call a live `ToolExecutor` with a raw/legacy approval and/or
   provisioning row and a permissive decision object: no registry call, refusal code from the
   Workspace gate. Then record a session-bound approval and provisioning confirmation through
   `WorkspaceService` and call again: exactly one fake registry call is allowed.
2. Repeat with stale/empty digest, forged session fields, a copied proof from another
   action/run/revision/actor/session, and an expired proof: all refused; publication codes
   `APPROVAL_SESSION_PROOF_INVALID` / `PROVISIONING_SESSION_PROOF_INVALID` (or the existing
   session-required code when the magic fields are absent).
3. Migrate a pre-#449 provisioning/decision DB via `refresh._import_ledger_rows`; rows are preserved
   with empty provenance and no `no such column: auth_method`.
4. Put a raw legacy approval/provisioning row in a real-like store, then record fresh session-bound
   approval/confirmation through the service: the new rows win, history is preserved, the legacy
   provisioning row is in `provisioning_confirmation_history`, and publication becomes eligible.
   Confirm that raw re-confirmation cannot overwrite a trusted row.
5. Try duplicate usernames in `SOWSPRINT_AUTH_USERS`: `Authenticator.from_settings` must raise
   `AuthConfigError` and `ServerAuthContext.from_raw_users`/service/UI must fail closed.
6. Verify `data/workspace-5.16d/**`, `tests/fixtures/**` (478 files) and the Scenario A databases
   against the before/after manifest; real Workspace must still be Revision 7 with zero decisions
   and zero provisioning confirmations.
7. Run the auth check (20/20), auth tests (11 + 16 remediation), auth expiry browser test, follow-up/UAT (12 + 12), 517/517f
   (17 + 23), workspace units and browser suites; run full pytest in CI because this workstream
   left the full suite to the lead/CI.
