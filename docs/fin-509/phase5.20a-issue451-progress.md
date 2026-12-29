# Phase 5.20A — Issue #451 follow-up: confirmation authority, legacy-path gating, auth hardening and UI remediation

**Date:** 2026-12-29
**Scope:** Issue #451 follow-up workstream, executed in parallel with the Phase 5.20A Scenario B
Revision 9 work. This document owns the files listed in §6 and does not describe or claim the
parallel Revision 9 work.
**Status:** code, tests and this document are **uncommitted**. Issue #451 remains open for independent
verification and owner review.
**Safety:** no paid LLM call, no real approval/rejection/publication/provisioning, no
Jira/Notion/Film/verifier/customer contact, no commit, **external writes: 0**.
**Real provisioning and publication remain disabled.** `scripts/workspace_provision.py` still
refuses live execution for every run; real Jira/Notion/Film provisioning is not enabled.
**Real Workspace:** `data/workspace-5.16d/real` remains **Revision 7**, with **0
`workspace_decisions`** and **0 `provisioning_confirmations`**. No real approval or confirmation
was recorded on the real Workspace.
**Untouched parallel/historical areas:** `data/scenario_b_live/**`, `scenario_b*`,
`docs/fin-509/phase5.20a-*`, `docs/fin-509/scenario-b/*`, `tests/fixtures/**` and the protected
Scenario A stores were not modified by this workstream.

## 1. Summary

| Area | Change | Evidence |
|---|---|---|
| **R-1** | `confirm_provisioning` is now an authoritative single transaction: it verifies the existing row against the **current** trusted account/role store, supersedes an expired/legacy/lost-role row (archiving it with its proof), refuses different destinations against a still-trusted row with an explicit error, and post-validates the authoritative row before reporting success. | `tests/test_phase520a_issue451_remediation.py` (lost role, destination mismatch, idempotency, atomic rollback, false-success/service remediation); existing #449 tests still green. |
| **R-2** | The non-Workspace raw-`ProvisioningLedger` live `ToolExecutor` path is **retired by default** (`legacy_raw_provisioning_disabled`). It requires an explicit non-production opt-in (env switch or constructor argument); production always refuses. Workspace-managed runs always use the trusted Workspace gate, even when the legacy switch is set. | `tests/test_phase520a_issue451_remediation.py` (unmanaged refusal, opt-in + confirmation, managed bypass refusal, production refusal); historical Scenario A blocker tests opt in explicitly in their fixture. |
| **Auth hardening** | Shared/persistent SQLite session store; persistent HMAC keyring (environment secret or mode-600 key file) with rotation overlap and retirement; bounded TTL; revocation API/CLI; production fail-closed when either the shared store or shared proof key is missing; development/test defaults preserved. | `tests/test_phase520a_issue451_auth_hardening.py` (restart, cross-process, revocation, rotation/retirement, TTL/replay, production missing-secret/store). |
| **UI gap** | The review screen no longer silently returns on a legacy approval/provisioning row. It surfaces the remediation reason and offers the fresh session-bound decision/confirmation controls; the existing row stays in history and the service path supersedes it. | `demo/pages/6_Run_Approval.py`; service helper tests; `tests/test_phase520a_issue451_ui_browser.py` browser flow on a temporary real-like contour. |
| **R-1/R-2 historical protection** | Session-bound proofs remain stored in the authoritative row and, when superseded, in `provisioning_confirmation_history`. Raw/legacy writes still cannot overwrite a trusted row. | New tests assert the archived old proof is preserved and the trusted row is never overwritten. |

## 2. R-1 — authoritative and atomic provisioning confirmation

### 2.1 Protocol

`WorkspaceService.confirm_provisioning` now passes a trusted-row predicate to
`ProvisioningLedger.confirm`:

1. The service still requires a live session (`_authorize_write`), explicit `confirmed=True`,
   a current approved revision/digest, and the trusted Provisioning Authorizer role.
2. The ledger opens one `BEGIN IMMEDIATE` transaction. Inside it:
   * reads the existing `(run_id, revision)` row;
   * asks the service's `confirmation_is_trusted(existing)` whether that row remains trusted **now**
     (HMAC proof, signed fields, expiry, current trusted account, claimed roles within trust, and
     the Provisioning Authorizer role);
   * if the new row is trusted and the existing row is not, inserts the old row (including its proof)
     into `provisioning_confirmation_history` and updates the authoritative row;
   * if both rows are trusted and the destination sets are the same, the request is idempotent and
     the existing trusted row stays authoritative (even when another trusted authorizer repeats the
     same destination set);
   * if both rows are trusted but the destination sets differ, raises
     `ProvisioningConfirmationConflictError` and changes nothing;
   * otherwise keeps the existing row; a raw/legacy call never weakens a trusted row.
3. The service translates a conflict into `WorkspaceDecisionError`, then re-reads the returned row
   and verifies that it is trusted and records exactly the requested destination set. If not, it
   raises instead of returning success.

Consequences:

* **Lost role/removed account (R-1):** a cryptographically valid old proof whose actor no longer
  holds the role is no longer treated as authoritative; a fresh session-bound confirmation by a
  still-trusted authorizer supersedes it and the old proof is archived in history. Publication then
  passes consistently.
* **Different destinations against a still-trusted row:** explicit error; the old row, its proof and
  publication eligibility are unchanged. A trusted row becomes replaceable only when its proof
  expires or its author is no longer trusted (then a fresh confirmation supersedes it, with a new
  destination set).
* **Atomic rollback:** archive insert and authoritative update share one transaction. A simulated
  SQLite failure on the update rolls both back; no partial history row remains.
* **No false success:** the service post-check validates the authoritative row; the historical
  monkeypatched "legacy row remains" test still raises.

### 2.2 Publication consistency

`evaluate_workspace_publication` already re-checks the trusted account, role claim,
Provisioning Authorizer role, session binding and HMAC proof. The new service predicate mirrors
those checks. After supersede, publication becomes eligible; after a refused destination change or
a failed transaction, the previous state (including eligibility when it was already valid) is
preserved. Synthetic fixtures keep their historical local semantics and never carry real-publication
authority.

## 3. R-2 — legacy/non-Workspace raw-confirmation path gated

`ToolExecutor` now fails closed for a non-Workspace/unmanaged live run with code
`legacy_raw_provisioning_disabled`:

* default: disabled;
* explicit opt-in: `SOWSPRINT_ENABLE_LEGACY_RAW_PROVISIONING_CONFIRMATION=1` (or
  `allow_legacy_raw_confirmation=True` on the executor) for a trusted legacy Scenario A process;
* **production:** always refused, even with the env switch or constructor argument set;
* an unmanaged run still needs the raw `ProvisioningLedger` confirmation for the exact run/digest
  after opting in (`provisioning_not_confirmed` otherwise);
* a Workspace-managed run always goes through `evaluate_workspace_publication(...,
  require_provisioning=True)`; setting the legacy switch cannot bypass the Workspace gate (tested);
* `scripts/workspace_provision.py` live mode remains disabled and unchanged in that respect.

The historical Scenario A compatibility tests in `tests/test_release_2_1_blockers.py` now opt in
explicitly in their autouse fixture (with a comment explaining the retired default). No production
code enables the switch. The legacy review-state path for non-Workspace graph runs remains for
Scenario A compatibility, but a live tool call from it is refused unless the same explicit
non-production opt-in is active.

## 4. Production authentication hardening

### 4.1 Shared/persistent session store

* New environment variable: **`SOWSPRINT_WORKSPACE_SESSION_DB`** — path to a SQLite session store.
* `WorkspaceSessionStore(path=...)` or the env variable switches storage from in-memory (development/
  test default) to SQLite; sessions survive restarts and are visible to every process pointing at
  the same file.
* Only SHA-256 token digests are stored; the raw bearer token is never persisted. The store file is
  created/kept mode 0600 where POSIX modes exist.
* API: `issue`, `validate`, `revoke` (by token), `revoke_user`, `revoke_session` (by public audit
  session id), `revoke_all`, `active_count`, `describe` (secret-free).
* Role changes/account removal still invalidate sessions on validation, in any process.
* A new test spawns a real child Python process that validates a token issued by the parent against
  the shared SQLite file (no token is printed).

### 4.2 HMAC signing key: shared, file-backed, rotatable

New module: `src/sowsprint/workspace/auth_keys.py`. Precedence:

1. **`SOWSPRINT_WORKSPACE_SESSION_KEY_FILE`** — a JSON keyring file containing the active key and
   any retired verification-only keys. It must be mode 0600 (group/world bits are refused). Writes
   are atomic with mode 0600.
2. **`SOWSPRINT_WORKSPACE_SESSION_SECRET`** — the Issue #449 shared secret, plus optional
   **`SOWSPRINT_WORKSPACE_SESSION_SECRET_PREVIOUS`** (comma/newline-separated) for a rotation
   overlap.
3. Development/test fallback: process-random key (historical behaviour), **never** used in
   production.

Rotation/revocation API and CLI (`scripts/workspace_auth_admin.py`):

* `init-key`, `rotate-key [--keep-previous N]` (new active key; old keys stay accepted as retired
  verification keys up to the bound), `retire-previous-keys` (revoke all retired keys);
* `revoke-user`, `revoke-session`, `revoke-all` against the shared session DB;
* `status [--json]` prints source, key fingerprints, previous-key count and active-session count;
  it never prints a secret, key material or bearer token.

Proofs verify against the active key and any retained previous key, so a rotation overlap is
explicit and revocable. A retired key that is dropped from the keyring can no longer verify old
proofs.

### 4.3 TTL, replay and revocation policy

* Default TTL: **900 s** (15 minutes). `SOWSPRINT_WORKSPACE_SESSION_TTL_SECONDS` can set another
  positive integer, clamped to the hard upper bound **28,800 s (8 hours)**. Explicit constructor
  overrides are clamped the same way.
* The token is a bearer credential reusable by the same principal until expiry or revocation
  (standard bearer semantics; required because Streamlit reuses the token across reruns). No
  per-request nonce is implemented.
* Sign-out, a fresh browser sign-in (the UI revokes the previous token), a role change/account
  removal, expiry, and explicit store revocation invalidate the token. Revocation is immediate for
  all processes sharing the SQLite store.
* Expired sessions are rejected and removed; revoked sessions are rejected on every process.

### 4.4 Production fail-closed requirements

In the `production` environment (`SOWSPRINT_ENVIRONMENT=production`):

* a shared session store is required — constructing/using the default store without
  `SOWSPRINT_WORKSPACE_SESSION_DB` raises `WorkspaceSessionConfigurationError`;
* a shared signing key is required — `sign_session_proof` raises `AuthKeyConfigurationError` and
  verification returns false when neither the key file nor the env secret is configured;
* the default store creation checks both requirements, so a misconfigured production sign-in fails
  closed instead of silently using an in-memory store or process-random key.

Development/test with neither variable set still works with the in-memory store and process-random
key, preserving existing tests and local workflows. No real secret is committed; tests use temporary
files and fake values only.

## 5. UI legacy-supersede path

New service read helpers (used by `demo/pages/6_Run_Approval.py`):

* `decision_remediation_reason(case)` — non-empty for a real legacy/expired/lost-role approval;
* `provisioning_remediation_reason(case)` — non-empty for a real legacy/expired/lost-role
  confirmation;
* `confirmation_is_trusted(confirmation)` — mirrors publication checks.

`6_Run_Approval.py` now:

* shows the remediation warning instead of returning early when a legacy approval row exists, and
  renders the normal Approve/Request-changes controls; a fresh session-bound decision supersedes
  the legacy row through the existing service path;
* shows the remediation warning for a legacy provisioning confirmation and renders the explicit
  destination/confirmation form; a fresh session-bound confirmation supersedes it and archives the
  old row;
* keeps returning early for trusted rows and for synthetic fixtures, so the existing synthetic
  browser behaviour is unchanged.

The new browser test builds a temporary real-like contour from the frozen-fixture helper, seeds one
legacy approval and one legacy provisioning row, signs in as the local owner, verifies both
remediation warnings, clicks Approve, and then checks that the temporary decision ledger now holds a
session-bound approval that supersedes the legacy row while the provisioning row still shows the
remediation warning plus the separate confirmation form. It does not click the provisioning
multiselect (the service-level test performs and verifies the provisioning supersede end-to-end);
this keeps the browser check focused on the UI remediation gap. It writes only temporary files; no
real approval/publication/provisioning is recorded.

## 6. Files in this workstream

Changed:

* `src/sowsprint/provisioning.py` — atomic confirmation transaction, trusted-existing predicate,
  conflict exception, archive-in-transaction.
* `src/sowsprint/workspace/service.py` — trusted confirmation/remediation helpers, authoritative
  post-check, conflict translation, UI remediation reasons.
* `src/sowsprint/workspace/session_proof.py` — keyring-aware signing/verification, rotation overlap.
* `src/sowsprint/workspace/auth_session.py` — persistent SQLite store, bounded TTL, revocation APIs,
  production fail-closed configuration.
* `src/sowsprint/tools/executor.py` — retired-by-default legacy raw-confirmation path.
* `demo/pages/6_Run_Approval.py` — legacy remediation warnings and supersede controls.
* `tests/test_release_2_1_blockers.py` — historical Scenario A fixture opts into the guarded legacy
  path explicitly.

Added:

* `src/sowsprint/workspace/auth_keys.py` — keyring/rotation/status helpers.
* `scripts/workspace_auth_admin.py` — offline admin CLI.
* `tests/test_phase520a_issue451_remediation.py` — R-1/R-2/service-UI tests.
* `tests/test_phase520a_issue451_auth_hardening.py` — session/key/TTL/revocation/production tests.
* `tests/test_phase520a_issue451_ui_browser.py` — browser legacy-supersede test.
* `docs/fin-509/phase5.20a-issue451-progress.md` — this report.

Not modified by this workstream: `data/**`, `tests/fixtures/**`, `data/scenario_b_live/**`,
`src/sowsprint/review/scenario_b*`, `docs/fin-509/phase5.20a-*` (other than this document),
`docs/fin-509/scenario-b/*`. Concurrent work by the Phase 5.20A agent is visible in the shared
working tree but is not part of this report.

## 7. Tests and evidence

| Check | Result |
|---|---|
| `.venv/bin/python scripts/phase519_issue449_auth_check.py` | **20/20 passed** (after changes) |
| `tests/test_phase520a_issue451_remediation.py` | **10 passed** |
| `tests/test_phase520a_issue451_auth_hardening.py` | **9 passed** |
| `tests/test_phase520a_issue451_ui_browser.py` | **1 passed** (browser, temporary real-like contour; see below) |
| `tests/test_phase519_issue449_auth.py` + `test_phase519_issue449_remediation.py` + new two files + `test_workspace_pr447_followup.py` + `test_uat_workspace_516.py` + `test_phase517f_uat_remediation.py` | **93 passed** |
| Workspace units: `test_phase516d_workspace.py`, `test_phase515c_workspace_review.py`, `test_phase517_workspace_gate.py`, `test_phase517e_workspace.py`, `test_phase517_uat_remediation.py`, `test_workspace_pages.py`, `test_phase517d_audits.py` | **110 passed, 12 skipped** (browser-only skips) |
| Legacy/provisioning/release/graph: `test_release_2_1_blockers.py`, `test_release_2_1_publication.py`, `test_release_2_1_roles.py`, `test_release_2_1_open_run.py`, `test_agents_graph.py` | **135 passed** |
| `.venv/bin/ruff check` on the changed/added files | All checks passed |
| Full-repo `ruff check src tests app.py scripts` | Reports findings only in concurrently-owned files outside this workstream (`src/sowsprint/review/scenario_b_revision9.py`, `tests/test_pr450_termination_reconciliation.py`); the §6 files are clean. |
| `tests/test_phase519_issue449_auth_browser.py` + `tests/test_pr448_findings_navigation.py` | **3 passed** (expiry browser test + 2 navigation viewports) |
| Existing workspace browser suites: `test_phase516d_workspace_browser.py`, `test_phase515c_workspace_browser.py`, `test_phase517f_workspace_browser.py`, `test_phase517_uat_remediation_browser.py`, `test_phase517e_workspace_browser.py` | **44 passed** (12m01s) |

### 7.1 Specific new negative/positive assertions

* Lost-role proof: old proof is cryptographically valid but its actor is downgraded; a fresh
  owner confirmation supersedes it for the same destination, archive holds the old proof, and
  publication becomes eligible.
* Destination mismatch: different destinations against a trusted confirmation raise a clear error;
  row, proof and history are unchanged; publication remains allowed for the old destination.
* Idempotency: repeating the same destination set with another trusted authorizer raises no error,
  keeps the original trusted row and does not create history.
* Atomic rollback: a trigger makes the update fail after the archive insert; both are rolled back;
  dropping the trigger allows a clean retry with one archived row.
* R-2 non-Workspace: raw confirmation + no opt-in → `legacy_raw_provisioning_disabled`, zero
  registry calls. Opt-in without confirmation → `provisioning_not_confirmed`. Opt-in + confirmation
  → exactly one fake call. Managed run + opt-in + raw row → Workspace gate code, zero calls.
  Production + opt-in + raw row → refused.
* Auth: SQLite session persists across a new store instance and a real child process; revocation
  by token/user/session id and across instances; TTL clamped to 8 h and replay allowed until
  expiry; env-secret and file-key rotation overlap, retirement and MAC/refusal checks; mode-0644
  key file refused; admin CLI never prints key material/token; production missing store/key fails
  closed; revoked persistent session cannot authorise a confirmation.

## 8. Protections observed

* `.venv/bin/python -m pytest` / `scripts/phase519_issue449_auth_check.py` used only temporary
  stores or the frozen fixture helper; no live store was written.
* Real Workspace read-only check: `data/workspace-5.16d/real` runs.db reports Revision 7
  (`run-scenario-b-live-001`, current version 7); `workspace_decisions = 0`;
  `provisioning_confirmations = 0`.
* `git status` shows no modifications to `data/**` or `tests/fixtures/**` from this workstream.
* No commit was created. No external write, contact or paid model call was made.

## 9. Residual limitations / remaining scope

* **Real provisioning/publication remain disabled.** `scripts/workspace_provision.py` live mode
  still exits 2; no real Jira/Notion/Film provisioner or publication path is enabled. A future
  provisioner must consume the trusted Workspace gate plus a separate provisioning confirmation.
* **Legacy raw path is gated, not removed.** The explicit non-production opt-in and constructor
  argument still exist for Scenario A compatibility. Production refuses them. A future real
  provisioner must never use this path or infer managed/unmanaged from a different store
  configuration; it must select the Workspace store explicitly and fail closed for unknown runs.
* **Operational configuration is now required in production.** Both
  `SOWSPRINT_WORKSPACE_SESSION_DB` and a shared proof key (key file or env secret) must be
  provisioned by the operator; otherwise sign-in/writes fail closed. Existing launch scripts do not
  set these, so a production launch must add them. The key file must be mode 600 and shared/readable
  by every replica (or use the env secret plus previous-secret overlap).
* **Key rotation is manual.** The CLI/API rotate/retire keys; there is no automatic scheduler.
  A key file is read per signing/verification call, so rotation is visible without a restart;
  operators must retire old keys after the proof/session overlap. A DB writer with the key can still
  forge provenance; protect the server, key and stores.
* **Bearer replay** within TTL remains by design; there is no per-request nonce or automatic
  token-rotation-on-use (Streamlit reruns rely on reuse). Revoke via sign-out/CLI or shorten TTL.
* **UI remediation scope:** only recorded approvals and provisioning confirmations are replaceable.
  A recorded rejection still requires a new revision; synthetic fixtures keep their historical
  local semantics. Real Workspace remediation must still be performed by the signed-in trusted
  owner/authorizer; nothing is automated.
* **Independent verification still required.** Issue #451 is not closed by this workstream.
* **Full suite:** deferred to the lead/CI because the parallel Phase 5.20A workstream owns Scenario B
  Revision 9 stores/tests. Targeted suites listed in §7 cover the changed paths.

## 10. Reproduce the evidence (offline)

```bash
.venv/bin/ruff check demo/pages/6_Run_Approval.py src/sowsprint/provisioning.py \
  src/sowsprint/tools/executor.py src/sowsprint/workspace/auth_keys.py \
  src/sowsprint/workspace/auth_session.py src/sowsprint/workspace/service.py \
  src/sowsprint/workspace/session_proof.py scripts/workspace_auth_admin.py \
  tests/test_release_2_1_blockers.py tests/test_phase520a_issue451_remediation.py \
  tests/test_phase520a_issue451_auth_hardening.py tests/test_phase520a_issue451_ui_browser.py
.venv/bin/python scripts/phase519_issue449_auth_check.py
.venv/bin/python -m pytest -q -o addopts="" tests/test_phase520a_issue451_remediation.py
.venv/bin/python -m pytest -q -o addopts="" tests/test_phase520a_issue451_auth_hardening.py
.venv/bin/python -m pytest -q -o addopts="" tests/test_phase520a_issue451_ui_browser.py
.venv/bin/python scripts/workspace_auth_admin.py status --json
```

Production configuration example (values are operator-provided, never committed):

```bash
export SOWSPRINT_ENVIRONMENT=production
export SOWSPRINT_WORKSPACE_SESSION_DB=/secure/workspace-sessions.db
export SOWSPRINT_WORKSPACE_SESSION_KEY_FILE=/secure/workspace-keyring.json
# create/rotate the mode-600 keyring without printing its secret:
python scripts/workspace_auth_admin.py init-key --key-file /secure/workspace-keyring.json
python scripts/workspace_auth_admin.py rotate-key --key-file /secure/workspace-keyring.json
```

## 11. Independent verification checklist

1. Inspect the diff of §6 files only; confirm no `data/**`, fixture or parallel-agent file was
   modified by this workstream and no secrets are present.
2. Run `.venv/bin/python scripts/phase519_issue449_auth_check.py` — expect 20/20.
3. Run `tests/test_phase520a_issue451_remediation.py` — expect R-1 lost-role supersede, destination
   conflict, atomic rollback, no-false-success and all R-2 refusal/opt-in cases.
4. Run `tests/test_phase520a_issue451_auth_hardening.py` — expect persistence across instances and a
   child process, cross-instance revocation, TTL/replay bounds, key rotation/retirement, mode
   refusal, admin CLI secret-free output and production fail-closed cases.
5. Run `tests/test_phase520a_issue451_ui_browser.py` and confirm it only touches a temporary
   real-like contour; verify both legacy rows are shown with remediation, the approval is superseded
   through the UI, and the provisioning confirmation form is offered (the service test covers the
   provisioning supersede).
6. Run the existing auth/remediation/follow-up/UAT and workspace unit/browser suites from §7.
7. Verify the real Workspace read-only: Revision 7, 0 decisions, 0 confirmations; confirm
   `scripts/workspace_provision.py` live mode still exits 2.
8. Try adversarial R-1 calls on a temporary store: existing valid-proof row with author role removed
   (must supersede or error, never success with old row remaining); different destination against a
   trusted row (must error and leave state/publication unchanged); trigger-induced update failure
   (history and row must roll back together).
9. Try adversarial R-2 calls: unmanaged run with raw confirmation and no opt-in (refused, zero
   calls); managed run with legacy opt-in and raw rows (Workspace gate refusal, zero calls);
   production with opt-in (refused).
10. Verify production auth fail-closed with neither `SOWSPRINT_WORKSPACE_SESSION_DB` nor a shared
    proof key; then configure both and verify session persistence/revocation.
11. Confirm no real approval/publication/provisioning was recorded anywhere and no commit was made.

## 12. Explicit safety statement

**Real provisioning and publication remain disabled.** No real approval, rejection, clarification
answer, publication, provisioning, Jira/Notion/Film action, verifier/customer contact or paid LLM
call was performed. External writes: 0. Issue #451 remains open pending independent verification and
owner review.
