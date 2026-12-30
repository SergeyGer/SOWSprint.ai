# Phase 5.20B — Issue #454 follow-up: auth/provisioning residuals and provisioning history

**Date:** 2026-12-30
**Scope:** Issue #454 follow-up fixes for the Low findings L-1..L-5 of the Phase 5.20A Issue #451
independent verification, plus the Workspace provisioning-history UI gap. This workstream ran in
parallel with the Phase 5.20B Revision 9 audits owned by another agent; none of that agent's
`scenario_b*` / `phase520b*` files, `data/scenario_b_live/**`, audit trail or budget files were
modified by this work.
**Status:** code, tests and this document are **uncommitted**. Issue #454 remains open for
independent verification and owner review.
**Safety:** no paid LLM call, no real approval/rejection/publication/provisioning, no
Jira/Notion/Film/verifier/customer contact, no commit, **external writes: 0**.
**Real provisioning and publication remain disabled.** `scripts/workspace_provision.py` live mode
still refuses with exit code 2; no real Jira/Notion/Film provisioner or publication path was
enabled or called. No real provisioning confirmation or approval was recorded.
**Real Workspace:** `data/workspace-5.16d/real` remains **Revision 7**, with **0
`workspace_decisions`** and **0 `provisioning_confirmations`** (read-only check).
**Historical/fixture protection:** `tests/fixtures/**` remains 478 files with no working-tree diff;
`data/workspace-5.16d/**` matches the Phase 5.19 manifest per-file hashes; `data/runs.db` and
`data/clarifications.db` match the Phase 5.19 Scenario A hashes.

## 1. Summary

| Finding | Change | Evidence |
|---|---|---|
| **L-1 revocation requires proof key** | `scripts/workspace_auth_admin.py revoke-*` now calls a DB-only `revoke_session_store()` that deletes session rows without constructing `WorkspaceSessionStore`, so it operates in production even when the proof key is missing/malformed. Sign-in/writes still fail closed without the key. Runbook added below. | `tests/test_issue454_followup.py`: production revoke-user/session/all without key, keys configured as key-file and env-secret, token invalidation, clear missing-store/key errors, no token printed. |
| **L-2 malformed keyring/proof crashes** | Keyring `version` is strictly validated and every malformed keyring input maps to `AuthKeyConfigurationError`; `keyring_status` returns a structured error. `session_proof` rejects non-ASCII/truncated/bad-base64 proofs, wrong Python types, malformed signed payloads (`v`, revision, destinations, timestamps), non-finite timestamps and invalid `now` without raising. | `test_issue454_followup.py`: parametrized malformed keyrings, malformed `sp1` proofs, wrong types, valid-MAC-over-malformed-payload cases, production store fail-closed. |
| **L-3 invalid TTL** | `_bounded_ttl` rejects NaN, ±inf, zero, negative, boolean and non-numeric lifetimes for in-memory and persistent stores and for `issue(ttl_seconds=...)`; production construction fails closed with the same error. Valid TTLs still clamp to 8 h. | `test_issue454_followup.py`: NaN/±inf/0/negative/strings/bool/object on memory, persistent and issue paths; production NaN/inf/negative. |
| **L-4 `auth_method` predicate mismatch** | One shared `normalize_auth_method` / `is_session_auth_method` helper (trim + lower) is now used by the service approval/confirmation trust checks, publication approval/confirmation checks and `provisioning.has_valid_session_proof`. Whitespace/case variants are canonicalized; non-session values are rejected by all predicates. | `test_issue454_followup.py`: parametrized confirmation and decision rows (`"session"`, `" session "`, `"SESSION"`, `"\tSession\n"`, `"explicit_test"`, `"raw"`, `"sessionx"`, empty) assert service trust == publication eligibility. |
| **L-5 direct executor mode desync** | `ToolExecutor` detects bound live connector handlers (`dry_run` false) and raises `ToolExecutorConfigurationError` when constructed with `dry_run=True`; execution re-checks in case a connector becomes live after construction and refuses with `tool_executor_mode_mismatch`. Normal `AgentNodes` wiring builds registry and flag from the same settings. | `test_issue454_followup.py`: real default live registry rejected, fake live connector rejected, late mode flip refused with zero calls, live executor without decision cannot call, Scenario A legacy opt-in still works. Existing rehearsal/release tests stay green. |
| **UI provisioning history / browser form** | `WorkspaceService.provisioning_history()` reads `provisioning_confirmation_history` read-only. `6_Run_Approval.py` displays the history count and archived/superseded rows (reviewer, destinations, timestamp, auth_method, role, session id; never proof/token) and labels synthetic history. The legacy-remediation browser test now actually selects a destination, ticks the explicit confirmation, submits the provisioning form, and verifies the old row is archived and shown in the history panel. | Updated `tests/test_phase520a_issue451_ui_browser.py` (1 passed, real browser); service read-only history test in `test_issue454_followup.py`. |

## 2. Details

### 2.1 L-1 — production revocation is DB-only

New API in `src/sowsprint/workspace/auth_session.py`:

```python
revoke_session_store(path, *, username="", session_id="", revoke_all=False) -> int
```

It opens the shared SQLite session store directly, verifies that the `workspace_sessions` table
exists, deletes matching token-digest rows in one transaction and returns the count. It does **not**
read the proof key, sign or validate anything, issue a session or expose a session-issuing store.
Deleting sessions cannot grant access; production sign-in and Workspace writes still require both
`SOWSPRINT_WORKSPACE_SESSION_DB` and a shared proof key (`SOWSPRINT_WORKSPACE_SESSION_KEY_FILE` or
`SOWSPRINT_WORKSPACE_SESSION_SECRET`). A missing/malformed key still produces the clear production
`WorkspaceSessionConfigurationError` on store construction; a missing store or malformed store file
gives a clear admin `error:` line and exit code 2.

Runbook (production, values operator-provided and never committed):

```bash
export SOWSPRINT_ENVIRONMENT=production
export SOWSPRINT_WORKSPACE_SESSION_DB=/secure/workspace-sessions.db
# Revocation does not need the proof key.  It also works when the key is configured.
python scripts/workspace_auth_admin.py revoke-user alice
python scripts/workspace_auth_admin.py revoke-session <public-session-id>
python scripts/workspace_auth_admin.py revoke-all
python scripts/workspace_auth_admin.py revoke-all --session-db /secure/workspace-sessions.db
```

Sign-in/writes additionally require (existing Phase 5.20A setup):

```bash
export SOWSPRINT_WORKSPACE_SESSION_KEY_FILE=/secure/workspace-keyring.json
python scripts/workspace_auth_admin.py init-key --key-file "$SOWSPRINT_WORKSPACE_SESSION_KEY_FILE"
# or: export SOWSPRINT_WORKSPACE_SESSION_SECRET=<operator secret>
python scripts/workspace_auth_admin.py status --json
```

Revocation is immediate for every process sharing the SQLite file (WAL is not used; SQLite
connection semantics apply). If the shared store is on another host, run the command against that
store or rotate the proof key; there is no remote admin RPC.

### 2.2 L-2 — malformed inputs fail closed cleanly

* `auth_keys.read_key_file` accepts only a JSON object with integer `version == 1`. Strings,
  booleans, null, floats, wrong versions, missing/malformed keys, bad base64, wrong key lengths,
  non-list `previous` entries and non-ASCII material all raise `AuthKeyConfigurationError` with a
  secret-free message.
* `keyring_status` catches structured configuration errors (and legacy `ValueError`/`TypeError`)
  and returns `configured: false`, `valid: false` with an `error` string. No key material is
  included.
* `session_proof.decode_session_proof` / `verify_session_proof` validate the `sp1` shape, ASCII
  encoding of payload/signature, valid base64/UTF-8/JSON, object payload, integer proof version,
  signed revision/destination types, and finite issued/expiry/`now` values. Malformed data returns
  `None` / `False`; it cannot crash publication or a CLI. `sign_session_proof` refuses non-finite
  or non-increasing timestamps.
* `has_valid_session_proof` handles torn-down/malformed Python types via safe text conversion.
* Production `WorkspaceSessionStore` construction with a malformed keyring raises
  `WorkspaceSessionConfigurationError` (a structured production error), not a raw parse exception.

### 2.3 L-3 — bounded TTL validation

`_bounded_ttl` now requires a finite positive numeric value. Booleans, strings that are not numeric,
NaN, ±inf, zero and negative values raise `ValueError`. The same function is used by
`WorkspaceSessionStore(...)`, `issue(ttl_seconds=...)` and the environment override path, for both
in-memory and persistent stores. The environment override still falls back to the 900 s default for
non-positive/non-integer values (existing documented behaviour); explicit constructor/issue values
fail closed. Valid values above 8 h are clamped as before.

### 2.4 L-4 — one `auth_method` normalizer

`session_proof.normalize_auth_method(value)` = strip + lowercase;
`is_session_auth_method(value)` = equals `"session"`. It is used in:

* `WorkspaceService._approval_is_trusted` and `WorkspaceService.confirmation_is_trusted`;
* `evaluate_workspace_publication` approval and provisioning checks;
* `provisioning.has_valid_session_proof` (also reached by ledger/trusted-existing checks).

The HMAC proof, trusted account, role claim and session id/expiry checks are unchanged and remain
mandatory. A tampered DB row with a valid proof and `auth_method=" session "`/`"SESSION"` is trusted
by both predicates (consistent); a non-session label is refused by both. The tests assert exact
service/publication agreement for both approval and confirmation rows.

### 2.5 L-5 — executor mode consistency

`registry_has_live_adapters(registry)` inspects tool handlers that are bound to connector objects
exposing `dry_run`; a false value or an uninspectable registry is treated as live (fail closed).
Plain-function test registries remain usable for dry-run validation.

* `ToolExecutor(registry, dry_run=True)` raises `ToolExecutorConfigurationError` when the registry is
  live (including default live `build_default_registry(settings)`).
* `execute()` re-runs the check and returns a refused `IntegrationReport` with
  `tool_executor_mode_mismatch` if the connector's settings change after construction, before any
  registry call.
* `ToolExecutor(registry, dry_run=False)` still uses the existing publication/provisioning gate; no
  decision => refusal, zero calls. `AgentNodes` continues to derive registry settings and
  `dry_run` from the same `Settings`.
* The explicit non-production legacy Scenario A opt-in and
  `scripts/provisioning_resume_rehearsal.py` still work; production still refuses the legacy path.

### 2.6 UI provisioning history and browser coverage

* `ProvisioningLedger.history()` still archives superseded rows in
  `provisioning_confirmation_history` in the same transaction; `read_provisioning_history()` gives
  the Workspace a read-only, side-effect-free view (missing file/table => empty).
* `WorkspaceService.provisioning_history(run_id, revision=None)` exposes that view.
* `6_Run_Approval.py` renders "Provisioning confirmation history (N)" for every run: when empty it
  states so; when present it lists archived/superseded rows with reviewer, destinations, creation
  time, `auth_method`, role and public session id — never the proof or bearer token, never an
  external call. Synthetic contours label this as SYNTHETIC TEST STATE history.
* The legacy-remediation browser test now uses the real provisioning form (multiselect + explicit
  confirmation checkbox + submit), waits for the trusted confirmation success message, sees the
  archived legacy row in the history panel, and then asserts the temporary ledgers hold a
  session-bound authoritative row plus the preserved legacy row in history. It does not click the
  real Workspace; all stores are temporary.

## 3. Files changed in this workstream

Modified:
* `src/sowsprint/workspace/auth_keys.py`
* `src/sowsprint/workspace/auth_session.py`
* `src/sowsprint/workspace/session_proof.py`
* `src/sowsprint/workspace/service.py`
* `src/sowsprint/workspace/publication.py`
* `src/sowsprint/provisioning.py`
* `src/sowsprint/tools/executor.py`
* `scripts/workspace_auth_admin.py`
* `demo/pages/6_Run_Approval.py`
* `tests/test_phase520a_issue451_ui_browser.py` (extended browser coverage)

Added:
* `tests/test_issue454_followup.py`
* `docs/fin-509/phase5.20b-issue454-progress.md` (this document)

Not modified by this workstream: `data/**` (real Workspace, Scenario A stores, fixtures),
`data/scenario_b_live/**`, `src/sowsprint/review/scenario_b*`, `scripts/phase520b_*`,
`docs/fin-509/phase5.20b-*` except this issue-454 document, and `scripts/workspace_provision.py`.
Other-agent edits visible in the shared working tree (Phase 5.20B audits) are not part of this
report.

## 4. Tests and evidence

| Check | Result |
|---|---|
| `.venv/bin/python scripts/phase519_issue449_auth_check.py` | **20/20 checks passed** |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_issue454_followup.py` | **45 passed** |
| `tests/test_phase520a_issue451_auth_hardening.py` + `test_phase520a_issue451_remediation.py` + `test_phase519_issue449_auth.py` + `test_phase519_issue449_remediation.py` + `test_release_2_1_blockers.py` + `test_release_2_1_publication.py` + `test_provisioning_resume.py` | **90 passed** |
| Follow-up/UAT/workspace unit batch: `test_workspace_pr447_followup.py`, `test_uat_workspace_516.py`, `test_phase517_uat_remediation.py`, `test_phase517f_uat_remediation.py`, `test_phase516d_workspace.py`, `test_phase515c_workspace_review.py`, `test_phase517_workspace_gate.py`, `test_phase517e_workspace.py`, `test_phase517d_audits.py`, `test_workspace_pages.py`, `test_agents_graph.py`, `test_release_2_1_roles.py`, `test_release_2_1_open_run.py` | **257 passed, 12 skipped** (browser-only skips) |
| Updated legacy UI browser: `tests/test_phase520a_issue451_ui_browser.py` | **1 passed** |
| `tests/test_phase519_issue449_auth_browser.py` (session expiry browser) | **1 passed** |
| `tests/test_pr448_findings_navigation.py` (2 viewports) + `test_phase517f_workspace_browser.py` + `test_phase517e_workspace_browser.py` | **15 passed** |
| `tests/test_phase515c_workspace_browser.py` (includes a synthetic provisioning form submission) | **10 passed** |
| `.venv/bin/ruff check` on changed/added files | **All checks passed** |
| Real Workspace read-only (`data/workspace-5.16d/real`) | **Revision 7; 0 `workspace_decisions`; 0 `provisioning_confirmations`** |
| Protected data | `tests/fixtures/**` 478 files, no git diff; `data/workspace-5.16d/**` matches Phase 5.19 manifest per-file hashes; Scenario A DB SHA-256 match |
| Live provisioning entry point | `scripts/workspace_provision.py` still refuses live mode (exit 2); unchanged in this workstream |

### 4.1 Specific new assertions

* Production revocation CLI succeeds with no proof key for revoke-user, revoke-session and
  revoke-all; each token is rejected afterwards; output never contains a token. Production store
  construction without a key still raises a clear error mentioning the shared proof key.
* Revocation works in production with a key file and with an environment secret.
* Ten malformed keyring shapes each produce `AuthKeyConfigurationError`/structured status/false
  verification and no raw exception; production store construction maps them to
  `WorkspaceSessionConfigurationError`.
* Malformed/truncated/non-ASCII/wrong-type proof inputs return `None`/`False`; a correctly MAC'd
  proof with a wrong payload version, bad revision, non-list destinations or NaN expiry fails
  closed.
* TTL tests cover NaN, ±inf, 0, negative, non-numeric, empty, bool and arbitrary objects for
  memory, persistent, issue and production constructors.
* L-4 tests compare the service trust predicate, `has_valid_session_proof` and publication
  `provisioning_trusted`/`allowed` (and the decision equivalent) across whitespace/case/non-session
  variants.
* L-5 tests reject direct live registries at construction, refuse after a late live toggle with
  zero calls, confirm a gate-less live executor cannot call a connector, and confirm the explicit
  legacy Scenario A opt-in still executes exactly one call.
* Provisioning history read helper does not create a missing database; a superseded legacy row is
  preserved with its reviewer/destinations and empty proof in the new history view.

## 5. Residual issues / remaining verification checklist

* **Issue #454 is not closed.** Independent verification and owner review are still required.
* Full repository pytest is deferred to the lead/CI because the concurrent Phase 5.20B audit
  workstream owns live stores/tests (`data/scenario_b_live`, `phase520b*`). Targeted suites above
  cover every changed path.
* The in-process trust boundary remains: code that already holds the signing key, the session store
  or a live connector can call adapters directly. L-5 closes the executor's dry/live mode-desync
  gap, not arbitrary in-process misuse. Protect the server, key and stores.
* Production operators must still provision `SOWSPRINT_WORKSPACE_SESSION_DB` and a shared proof
  key for sign-in/writes; revocation now operates without the key, but re-authentication still
  requires it.
* Key rotation/retirement remains manual (Phase 5.20A CLI). Revocation does not rotate the proof
  key; tokens issue before a rotation remain invalid after revocation, while historical ledger
  proofs are governed by the keyring lifetime.
* The provisioning history UI shows rows for the whole run (labelled by revision digest); it is
  read-only audit evidence and does not imply real provisioning or publication.
* Synthetic fixtures retain legacy local semantics; the history panel labels synthetic state, and
  the browser supersede flow uses a temporary real-like contour, never the real Workspace.
* `scripts/workspace_provision.py` live mode remains disabled; a future real provisioner must
  consume the trusted Workspace gate plus the separate session-bound confirmation and never use the
  legacy raw path. Real Jira/Notion/Film integration is still not implemented.
* A future cleanup could remove the legacy raw confirmation opt-in entirely; it is still guarded
  and production-refused, and is kept for historical Scenario A/rehearsal compatibility.

Suggested independent verification steps:

1. Inspect the diff of the files in §3 only; verify no other-agent/`data/**`/fixture files were
   modified by this workstream and no secret is present.
2. Run `.venv/bin/python scripts/phase519_issue449_auth_check.py` — expect 20/20.
3. Run `tests/test_issue454_followup.py` — expect 45 passed.
4. Run `.venv/bin/ruff check` on the §3 files.
5. Run `tests/test_phase520a_issue451_*` (auth hardening 9, remediation 10, browser 1) and the
   Phase 5.19 auth/remediation suites.
6. Run the updated browser test and confirm it submits the provisioning form, shows the history
   panel, and touches only temporary stores.
7. Read-only check the real Workspace: Revision 7, 0 decisions, 0 confirmations; verify
   `scripts/workspace_provision.py` live mode still exits 2.
8. Try production revoke-* without a proof key and confirm the store still refuses sign-in/writes
   without a key; try malformed keyring/proof/TTL inputs and confirm clean fail-closed behaviour.
9. Try `ToolExecutor(live_registry, dry_run=True)` and confirm construction is refused; try a
   registry that becomes live after construction and confirm zero calls.
10. Confirm no real approval/publication/provisioning was recorded and no commit was made.

## 6. Explicit safety statement

**Real provisioning and publication remain disabled.** No real approval, rejection, clarification
answer, publication, provisioning, Jira/Notion/Film action, verifier/customer contact or paid LLM
call was performed. External writes: 0. Real Workspace remains Revision 7 with 0 decisions and 0
confirmations. Issue #454 remains open pending independent verification and owner review.
