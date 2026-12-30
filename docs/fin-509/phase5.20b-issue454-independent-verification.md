# Phase 5.20B — Issue #454 follow-up independent verification

**Verifier:** independent re-verifier (delegated; not the implementer)
**Date:** 2026-12-30
**Baseline:** `bdf31ea` (`fix(repair-01): Phase 5.20A.1 Rev9 consistency + Issue #451 verification (#453)`)
**Scope:** read-only review of the Issue #454 follow-up (Low findings L-1..L-5 plus Workspace
provisioning-confirmation history), targeted test runs, and independent adversarial probes on
temporary stores. No production or test code, fixture, real Workspace or database row was modified
by this verification; only this report and scratch files under `/tmp` were authored.
**Safety:** no paid LLM call, real approval/rejection/publication/provisioning, Jira/Notion/Film
action, verifier/customer contact, external write, commit or GitHub API was used. **Real
provisioning and publication remain disabled.**

## Verdict

**PASS WITH LIMITATIONS — Issue #454 can be closed with the remaining Low items tracked, while real
approval/publication/provisioning stay disabled.**

L-1 is fixed independently: production `revoke-*` works without a proof key against the session DB
and still leaves sign-in/writes fail-closed without one. L-2 file-keyring and proof-input handling
now fails closed cleanly across the tested malformed shapes. L-3 rejects NaN/infinity/zero/negative/
boolean/non-numeric TTLs on every tested path. L-4 service/publication/provisioning predicates now
agree on `auth_method` normalization. L-5 closes the reported default-live-registry and late-flip
mode-desync for the normal/bound-connector wiring, and the existing gates still hold. The UI now
shows archived provisioning history read-only with an explicit synthetic label, and the browser test
really selects a destination, ticks the explicit confirmation, submits, and observes the archived
row.

Two Low robustness/hardening residuals remain (not authorization bypasses, and both fail closed):
an invalid-UTF-8 shared env-secret byte sequence raises `UnicodeEncodeError` instead of the
structured configuration error in proof verification/signing and production store construction, and
the L-5 reflection check cannot see a live connector wrapped in a plain function/lambda (nor does it
fail closed for a registry without `.all()`, contrary to its docstring). One minor parser laxity
also remains: falsy wrong-type `previous` values in a keyring file are treated as an empty list.
These are tracked below and do not require activation of any real provisioning path.

## 1. Commands and results

| Command | Result |
|---|---|
| `.venv/bin/python scripts/phase519_issue449_auth_check.py` | **20/20 checks passed** (exit 0) |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_issue454_followup.py tests/test_phase520a_issue451_auth_hardening.py tests/test_phase520a_issue451_remediation.py tests/test_phase519_issue449_auth.py tests/test_phase519_issue449_remediation.py` | **91 passed** (45 + 9 + 10 + 11 + 16) in 23.08 s |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_workspace_pr447_followup.py tests/test_uat_workspace_516.py tests/test_pr448_findings_navigation.py` | **26 passed** in 59.77 s |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_phase520a_issue451_ui_browser.py` | **1 passed** in 25.00 s (real browser; updated flow) |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_phase519_issue449_auth_browser.py` | **1 passed** in 23.48 s |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_release_2_1_publication.py tests/test_release_2_1_blockers.py tests/test_provisioning_resume.py tests/test_agents_graph.py` | **107 passed** in 91.33 s |
| `.venv/bin/ruff check` on the changed/added files | **All checks passed** |
| `git diff --check` on the changed files | clean |
| Independent probe suite `/tmp/phase5.20b_issue454_verify.py` | **102 passed, 0 failed** (includes explicit residual observations) |
| Independent synthetic-history browser probe `/tmp/phase5.20b_issue454_ui_history_probe.py` | **8/8 checks passed** |
| Prior #449 regression probes `/tmp/phase520a_issue451_regression.py` | **31/31 passed** |
| Prior #451 probe suite (adapted copy `/tmp/v454_verify451_adapted.py`) | **95 passed, 1 expected old-behaviour failure** (old check expected production revoke without key to exit 1; L-1 now exits 0 by design) |
| Real Workspace read-only (`data/workspace-5.16d/real`) | **Revision 7; 0 `workspace_decisions`; 0 `provisioning_confirmations`** |
| `scripts/workspace_provision.py` live invocation (without `--check`) | **exit 2**, "live provisioning … is disabled"; no external call |

The unmodified prior #451 probe now aborts at its old NaN-TTL observation because
`WorkspaceSessionStore(ttl_seconds=float("nan"))` now raises `ValueError`; an adapted copy that
replaces only that old observation ran the remaining checks (95 pass, the one old L-1 expectation
fails because revocation now works without a key). This is evidence of the intended fixes, not a
regression.

## 2. L-1 — revocation without the proof key

Verified independently with temporary session databases and the production CLI as a child process:

- Production `revoke-user`, `revoke-session` and `revoke-all` all exit 0 with no proof key, remove the
  matching session rows, and invalidate the tokens for a second store in the parent process.
- The store can be selected with `--session-db` or `SOWSPRINT_WORKSPACE_SESSION_DB`; both work.
- Revocation also works with a malformed keyring configured. It never constructs a
  `WorkspaceSessionStore` or calls the keyring (the DB-only helper deletes token-digest rows).
- Production store construction without a proof key, or with a malformed key, still raises
  `WorkspaceSessionConfigurationError`; sign-in/writes remain fail-closed.
- Missing store, store without `workspace_sessions`, corrupt file and directory paths all produce a
  clear `error:` line and exit 2 without a traceback. Unknown session IDs on a valid store report
  `revoked=0` and exit 0. No bearer token was present in stdout/stderr in any probe.
- The runbook in `docs/fin-509/phase5.20b-issue454-progress.md` (§2.1) matches the CLI flags and
  variable names that were exercised. The CLI docstring also documents the DB-only revocation
  behavior.

## 3. L-2 — malformed keyring/proof inputs

- **17 malformed keyring-file shapes** (root list/null, version string/float/bool/list/object,
  missing active, bad base64, short/long keys, non-ASCII active, non-list/int-list/non-empty-dict
  `previous`, invalid UTF-8, mode 0644) raise `AuthKeyConfigurationError` from `read_key_file`/
  `load_keyring`, return structured `keyring_status` (`configured=false`, `valid=false`, non-empty
  error, no key material), reject signing, and make proof verification return `False`. Production
  store construction maps them to `WorkspaceSessionConfigurationError`.
- **21 malformed proof values** (wrong Python types, missing/invalid parts, non-ASCII payload or
  signature, lone surrogate, invalid base64, non-JSON payload) return `None`/`False` without raising.
- **12 correctly MAC'd but malformed payloads** (bad/boolean/wrong version, bad revision, non-list
  destinations, NaN/inf/bool/constant timestamps, wrong action) fail closed. Invalid `now` values
  (NaN, inf, non-numeric, object) return `False` without raising. A valid proof still verifies.
- Production verification with a malformed keyring returns `False` rather than raising.
- **Residual (Low, tracked):** when the process starts with a raw non-UTF-8 byte sequence in
  `SOWSPRINT_WORKSPACE_SESSION_SECRET` (or previous-secret), `load_keyring`/`_derive_env_key` raises
  `UnicodeEncodeError`; `decode_session_proof` and `verify_session_proof` propagate it instead of
  returning `None`/`False`, and production `WorkspaceSessionStore` construction propagates it
  instead of raising `WorkspaceSessionConfigurationError`. `keyring_status` still returns a
  structured error because it catches `ValueError`. This was confirmed in a child process with a
  synthetic invalid-UTF-8 env value; no secret was printed. This is a fail-closed crash edge, not an
  authorization bypass.
- **Minor observation:** `"previous": ""`, `0`, `false` or `{}` are accepted as an empty previous-key
  list instead of being rejected as a wrong type (`previous_raw = payload.get("previous") or []`).
  Non-falsy wrong types are rejected; no key trust is weakened.

## 4. L-3 — bounded TTL validation

- 14 invalid values (NaN, ±infinity, 0, negative, `True`/`False`, non-numeric strings, empty string,
  arbitrary object, list, `1e309`) raise `ValueError` for in-memory construction, persistent
  construction, and `issue(ttl_seconds=...)` on both stores; the persistent file is not created for
  invalid constructor values and no session becomes active.
- Production construction with invalid TTLs rejects them with `ValueError` (fail closed) before
  any session can be created.
- Valid TTLs are accepted; `issue(ttl_seconds=999_999_999)` is clamped to 8 h. The environment
  override remains an integer parser with safe fallback to 900 s for non-positive/invalid values
  (including `"nan"`, `"inf"`, `"true"`); this is documented existing behaviour, not acceptance of a
  non-expiring session.

## 5. L-4 — `auth_method` normalization consistency

- 13 variants (`"session"`, surrounding spaces/tabs/newlines, uppercase, NBSP/em-space, non-session
  labels, `"sessionx"`, empty, `"sess ion"`, Turkish dotted-I case) were injected into both the
  provisioning confirmation and the approval row of a temporary real-like workspace.
- In every case `WorkspaceService.confirmation_is_trusted`, `has_valid_session_proof`,
  `evaluate_workspace_publication().provisioning_trusted/allowed`, and the decision remediation/
  approval-eligible/allowed results agreed with the shared normalized predicate.
- Non-text SQL integer and BLOB values in the `auth_method` columns also failed closed consistently
  across service and publication.
- The HMAC proof, trusted-account/role and session checks remain in force; this change only
  normalizes the label comparison.

## 6. L-5 — executor dry/live mode consistency

- A fake connector with a bound handler and `dry_run=False`, and the default live registry built
  from `Settings(dry_run_integrations=False, ...)`, are both detected and rejected at
  `ToolExecutor(..., dry_run=True)` construction (including the default `dry_run=True`), with no
  connector calls.
- A connector that becomes live after construction is refused at `execute()` with
  `refused_code="tool_executor_mode_mismatch"` and zero calls.
- A live executor without a decision, with a disallowing decision, or on an unmanaged run without
  the legacy opt-in is refused with zero calls.
- The explicit legacy Scenario A opt-in still executes exactly one call outside production;
  production refuses that opt-in with zero calls.
- The dry-run default registry still constructs and executes (Scenario B dry-run style).
- **Residual (Low, tracked):** `registry_has_live_adapters` is reflection-based. A legitimate
  `ToolRegistry` whose handler is a plain lambda/wrapper around a live connector is classified as
  non-live; `ToolExecutor(registry, dry_run=True)` constructs and the probe executed the wrapper's
  live connector. A registry-like object without `.all()` also returns `False` rather than fail
  closed, contradicting the function docstring ("an uninspectable registry is treated as live").
  This requires an in-process caller that can build such a registry and is within the already
  documented trusted in-process boundary; the normal default wiring and bound-connector adapters
  are covered. Fixing this generally would need an explicit registry/handler mode contract rather
  than more reflection.

## 7. UI provisioning history

- The new `provisioning_history` read path returns empty for a missing file and does not create a
  database; reads do not alter the provisioning DB bytes. A superseded legacy row is preserved in
  `provisioning_confirmation_history` with its reviewer/destinations/empty proof and appears in the
  service history view.
- The updated browser test was run and passed. Its diff shows it opens the destination combobox,
  selects `Jira`, ticks the explicit confirmation checkbox, clicks "Confirm provisioning", waits
  for the trusted confirmation message, and asserts `Provisioning confirmation history (1)` and the
  archived legacy row. It then verifies the temporary ledger's authoritative row and preserved
  history row. All stores are temporary; no real provisioning or external system is used.
- An independent browser probe on a temporary **synthetic** Workspace seeded a history row:
  the page displayed "Provisioning confirmation history (1)", the archived row, the legacy
  reviewer/auth-method fields, and "This is SYNTHETIC TEST STATE history." No `sp1.` proof text
  appeared, the provisioning DB SHA-256 was unchanged after page render, and the history row
  remained.
- The panel renders reviewer, destinations, creation time, `auth_method`, role and public session
  id from the archived row; it does not render the proof or bearer token. Service/publication
  authorization is unchanged (verified by the L-4 checks and prior probes).

## 8. Regression, protected data and safety

- Prior Issue #449 regression probes: **31/31** (migration, legacy supersede, forged proofs, raw live
  path, publication gate). Prior #451 adversarial probes: **95/96** with the single failure being
  the intentionally changed old L-1 expectation. Existing auth/UI/workspace/publication/graph test
  suites listed in §1 passed.
- **Real Workspace:** `data/workspace-5.16d/real` runs.db is Revision 7 (`run-scenario-b-live-001`,
  current version 7, `publication_mode=dry_run`, status `failed` from the technical stop);
  `workspace_decisions = 0`; `provisioning_confirmations = 0`.
- **Protected data:** all 553 files in the Phase 5.19 real-Workspace manifest still match their
  recorded per-file SHA-256 hashes; `tests/fixtures/**` has 478 files with no git diff; Scenario A
  `data/runs.db` = `6b1d57d4d1a9299f89ca2416bba4b97577b40ccdc4910d1a93486dc636f9ba61` and
  `data/clarifications.db` = `7339759d5df5a7d60b6ff585d2b8f87aeb672d282c725cd2431098b0e2306223`
  match the Phase 5.19 manifest.
- **Real provisioning/publication disabled:** `scripts/workspace_provision.py` without `--check`
  exits 2 with the live-disabled message; no provisioning or publication was triggered. No commit
  was made (HEAD remains `bdf31ea`).
- Concurrent Phase 5.20B Scenario B / test edits by the other agent (`data/scenario_b_live`,
  `docs/fin-509/phase5.20b-*`, stale-test updates) were not touched or attributed to this
  verification. The only files authored here are this report and `/tmp` scratch.

## 9. Residual findings and closure recommendation

| ID | Severity | Finding | Action |
|---|---|---|---|
| **R-454-A** | Low (robustness) | Invalid UTF-8 bytes in the shared env secret raise `UnicodeEncodeError` in `load_keyring`/proof sign/verify and production store construction instead of a structured error/False. Fail-closed, no bypass. | Track; small fix in env-key derivation/`load_keyring` error mapping. Fix before treating "every malformed keyring input is structured" as a hard guarantee. |
| **R-454-B** | Low (hardening / doc mismatch) | L-5 reflection detection misses live connectors wrapped in plain handlers and treats a registry without `.all()` as non-live despite the docstring saying uninspectable registries fail closed. | Track; correct the docstring and tighten `.all()` handling (or add an explicit mode contract) before real provisioning enablement. Default wiring is covered. |
| **R-454-C** | Low (parser laxity) | Falsy wrong-type `previous` fields (`""`, `0`, `false`, `{}`) are accepted as an empty list. No auth impact. | Track; validate the type before the `or []` fallback. |

**Recommendation:** close Issue #454 as **PASS WITH LIMITATIONS** with R-454-A/B/C tracked for the
real-provisioning enablement workstream. If the team requires the literal guarantees "no uncaught
exception for any malformed keyring input" and "`ToolExecutor` fails closed for every live registry
including wrapper handlers", fix R-454-A and R-454-B first (both are small, low-risk changes). No
High/Medium authorization bypass or regression was found, and real approval/publication/provisioning
must remain disabled (including the legacy raw path in production) until a future session-bound
provisioner explicitly consumes the trusted Workspace gate.

**What remains blocked:** real Jira/Notion/Film provisioning and publication, the live mode of
`scripts/workspace_provision.py`, any real approval/rejection/confirmation/publication action, and
use of the legacy raw-confirmation path in production. Issue #454 itself was not closed by this
verification; the lead will decide closure.

## 10. Evidence inventory

- Scratch probes: `/tmp/phase5.20b_issue454_verify.py` (102 checks),
  `/tmp/phase5.20b_issue454_ui_history_probe.py` (8 checks),
  `/tmp/phase520a_issue451_regression.py` (31 checks),
  `/tmp/v454_verify451_adapted.py` (prior #451 suite with only the obsolete NaN-TTL expectation
  replaced), plus `/tmp/phase5.20b_issue454_verify.py` logs under `/tmp/v454_*.log`.
- Test logs: `/tmp/v454_authcheck.log`, `/tmp/v454_units1.log`, `/tmp/v454_units2.log`,
  `/tmp/v454_units3.log`, `/tmp/v454_browser_451.log`, `/tmp/v454_browser_449.log`,
  `/tmp/v454_reg399.log`, `/tmp/v454_verify451_adapted.log`, `/tmp/v454_probes.log`,
  `/tmp/v454_ui_history_probe.log`.
