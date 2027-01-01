# Phase 5.20B — Issue #456 follow-up independent verification (R-454-A/B/C)

**Verifier:** independent re-verifier (delegated; not the implementer)
**Date:** 2027-01-01 (final read-only checks around 21:00 UTC)
**Baseline:** `a62654d` (`feat(repair-01): Phase 5.20B mandate 15/15, technical stop, #454 fixes + verification (#455)`); the #456 work is uncommitted.
**Scope:** read-only review of the #456 changes, targeted auth/executor/release tests, and independent adversarial probes on temporary/frozen stores. No production or test code, fixture, real Workspace row, Attempt 02 file or other-agent file was modified by this verification; only this report and scratch files under `/tmp` were authored.
**Safety:** no paid LLM call, real approval/rejection/publication/provisioning, Jira/Notion/Film action, external write, commit or GitHub API was used. **Real provisioning and publication remain disabled.**

## Verdict

**PASS WITH LIMITATIONS — Issue #456 can close with residuals tracked while real approval/publication/provisioning stay disabled.**

R-454-A passes the required active-secret and previous-with-active invalid-UTF-8 cases, malformed key-file *content* cases, sign/verify/store construction, and admin status/rotation refusal; the raw-byte child process confirms clean structured failures with no secret marker in output. R-454-B now fails closed for lambdas, plain/decorated wrappers, missing/raising/non-enumerable `.all()`, unreadable handler listings, and late handler/marker changes; explicit dry-run connectors and the documented explicit registry opt-in still work, and no-decision / legacy / production gates still hold. R-454-C rejects every tested wrong `previous` type before any fallback while accepting absent, `[]`, and valid lists; malformed list items also fail closed without partial acceptance.

No High/Medium authorization bypass or new privilege escalation was found. Low residuals and documented in-process trust limitations are listed in §7. Two of them are pre-existing edge cases outside the strict R-454-A/B/C fixes (a previous-only invalid env secret in development, and an invalid-UTF-8 key-file *path* in the admin text UI); they do not weaken authorization, but the literal wording of the progress report should be qualified or the small guards added later.

## 1. Commands and results

| Command | Result |
|---|---|
| `.venv/bin/python scripts/phase519_issue449_auth_check.py` | **20/20 checks passed** (exit 0; rerun at end) |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_issue454_followup.py tests/test_issue456_followup.py tests/test_phase520a_issue451_auth_hardening.py tests/test_phase520a_issue451_remediation.py tests/test_phase519_issue449_auth.py tests/test_phase519_issue449_remediation.py` | **115 passed** (22.72 s; includes the 24 new #456 tests) |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_tools.py tests/test_agents_graph.py tests/test_release_2_1_publication.py tests/test_release_2_1_blockers.py tests/test_provisioning_resume.py tests/test_release_2_1_operations.py tests/test_release_2_1_roles.py tests/test_release_2_1_open_run.py` | **190 passed** (103.82 s) |
| `.venv/bin/pytest --collect-only -q tests/test_issue456_followup.py` | **24 tests collected** |
| `.venv/bin/ruff check` on the three changed source files and the new test | **All checks passed** |
| `git diff --check` on the changed #456 files | clean |
| Independent probe `/tmp/v456_probe_auth.py` (R-454-A/C, rotation, TTL, revocation) | **362 passed, 0 failed** |
| Independent probe `/tmp/v456_probe_executor.py` (R-454-B, gates, Scenario A, rehearsal) | **70 passed, 0 failed** |
| Independent probe `/tmp/v456_boundaries.py` (protected data, real Workspace, live refusal) | **31 passed, 0 failed** |
| Prior #449 regression probe `/tmp/phase520a_issue451_regression.py` | **31 passed, 0 failed** |
| `.venv/bin/python scripts/workspace_provision.py …` without `--check` | **exit 2**, explicit live-disabled refusal, empty stdout, no traceback |
| Real Workspace read-only (`data/workspace-5.16d/real`) | **Revision 9 rejected; `workspace_decisions` 0; `provisioning_confirmations` 0** (other-agent refresh, see §6) |

The full repository pytest suite and browser suites were **not** rerun because the concurrent Attempt 02/Workspace finalization workstream owns live Scenario B stores and browser tests and was actively writing them. The targeted unit batches above and the probes are the evidence for this report. Logs: `/tmp/v456_authcheck_final.log`, `/tmp/v456_auth_batch_final.log`, `/tmp/v456_exec_release_batch.log`, `/tmp/v456_probe_auth.log`, `/tmp/v456_probe_executor.log`, `/tmp/v456_boundaries_final.log`, `/tmp/v456_prior449_regression.log`.

## 2. R-454-A — invalid UTF-8 env secret and malformed key-file bytes

Reviewed [auth_keys.py](../../src/sowsprint/workspace/auth_keys.py), [session_proof.py](../../src/sowsprint/workspace/session_proof.py), [auth_session.py](../../src/sowsprint/workspace/auth_session.py) and [workspace_auth_admin.py](../../scripts/workspace_auth_admin.py). The changes fail closed at every required boundary:

- **In-process active secret:** with a surrogate-escaped `SOWSPRINT_WORKSPACE_SESSION_SECRET`, `load_keyring`/`sign_session_proof` raise `AuthKeyConfigurationError`, `decode_session_proof` returns `None`, verification returns `False`, and `keyring_status` returns `configured=false`, `valid=false`, `process_random_fallback=false` with an "invalid UTF-8" error. A proof made under a previously healthy key and a proof made under the process-random key both fail verification after the invalid secret is installed; signing refuses, so no process-random fallback can be selected.
- **In-process previous secret:** with a healthy active secret and invalid UTF-8 previous secret, load/sign raise, verification of the active-key proof returns `False`, and status is invalid with no fallback to active-only or process-random. A malformed key file also blocks fallback to a valid env secret.
- **Raw-byte child process:** separate children launched with actual `\xff`/`\xfe` bytes in the active secret and the previous secret, and with malformed key-file content, all exited 0 with structured results: load/sign `AuthKeyConfigurationError`, decode `None`, verify `False`, status `configured=false`/`valid=false`/`process_random_fallback=false`; production store construction raised `WorkspaceSessionConfigurationError` and created no session file. No synthetic marker or traceback appeared in stdout/stderr.
- **Malformed key-file content:** raw invalid UTF-8, invalid UTF-8 inside a JSON string, and a valid JSON key with a surrogate escape all produce structured `AuthKeyConfigurationError` ("not valid UTF-8" or "malformed key material"), status structured, sign refused, verify `False`, production store refused without creating a file, and admin `status --json` exit 0. The original file bytes are unchanged by read/rotate attempts. Admin `rotate-key` and `retire-previous-keys` on malformed content exit 2 with an `error:` line and no traceback; the file is unchanged.
- **Admin status:** `status --json` in development and production (including a production run with an existing session DB and an invalid secret) exits 0 with structured `proof_key` and session-store errors, no marker, and no traceback. The default text `status` also exits 0 for invalid secret content and malformed key-file content.
- **Production fail-closed:** `WorkspaceSessionStore(path=...)` with invalid active/previous secret or malformed key-file content raises `WorkspaceSessionConfigurationError` before creating the DB file. A missing production key remains refused.
- **Success paths still work:** key-file rotation (active key retained as `previous`), env-secret rotation with `PREVIOUS`, retirement after overlap, and cross-process proof verification with the key file all passed.

## 3. R-454-B — conservative live-registry proof and late changes

Reviewed [executor.py](../../src/sowsprint/tools/executor.py) against its new docstring. The implementation matches the documented contract for every tested shape:

- **Live connectors:** bound live connector, default live registry (built from explicit live settings), lambda/plain wrapper, `functools.wraps` decorated wrapper, and `functools.partial` around a bound live handler are all classified live/refused at `ToolExecutor(dry_run=True)` construction (and by the default constructor) with zero calls. The lambda around a *dry-run* connector is also refused because plain callables are opaque.
- **Dry connectors:** bound dry connector, default dry registry, `functools.partial` of a bound dry handler (including nested partials, flattened by Python), explicit handler `dry_run=True`, and custom registry `dry_run=True` are accepted. `all()` returning an empty list is accepted. `partial` chains around a proven dry handler remained safe at depths 0–9 in the probe.
- **Uninspectable registries:** missing `.all()`, non-callable `.all`, raising `.all()`, non-iterable `.all()`, an `.all()` generator that raises mid-iteration, an unreadable handler property, non-bool/truthy-impostor registry markers, and raising registry markers are all treated as live/refused.
- **Late changes:** replacing a handler with a lambda around a live connector after construction, flipping a connector from dry to live, adding a live handler to an empty registry, and flipping a registry marker from `True` to `False` are all refused at `execute()` with `tool_executor_mode_mismatch` and zero live calls.
- **Gates unaffected:** a live executor with no decision still returns the publication refusal (`audit_missing`) with zero calls; an unopted legacy run is refused with `legacy_raw_provisioning_disabled`; production refuses the legacy constructor opt-in even with a permissive decision; a confirmed Scenario A opt-in with a wrapped handler executes exactly one fake call; the offline `scripts/provisioning_resume_rehearsal.py` rehearsal still completes with no duplicates and non-empty created-before/after lists.
- **Residual trust boundary (documented):** a custom registry declaring `dry_run=True`, a handler carrying a forged `dry_run=True`, a plain function with a forged `__self__` pointing at a dry owner, and a custom registry whose `.all()` advertises a dry handler while `execute()` calls a live connector were all accepted, and the fake live connectors were reached under a `dry_run=True` executor. These require in-process code that can already construct/mutate the registry or call the connector directly; they are not external bypasses. The progress report already calls out custom registries lying in `.all()`/markers; the same applies to handler-level markers and forged reflection. Protect the server, key and stores.

## 4. R-454-C — strict `previous` type validation

- `read_key_file` now validates the presence/type before any fallback. Top-level values `""`, `0`, `False`, `None`, `{}`, `1.5`, `"not-a-list"`, `True`, `1` and `0.0` were all rejected with structured `AuthKeyConfigurationError` ("malformed previous keys"); status reports invalid, sign refuses, verification returns `False`, production store construction refuses, and `rotate_key_file` refuses without changing the file. No active-key base64 material was present in error messages.
- Absent `previous`, `[]`, and a real list with a valid key are accepted. A proof signed with the previous key verifies during the overlap (`active=K2`, `previous=[K1]`) and is rejected after the list is emptied/retired; the new active proof continues to verify.
- Malformed list items were also rejected without partial acceptance: `[0]`, `[None]`, `[True]`, `[""]`, a non-base64 string, a 31-byte key, `[{}]`, `[[]]`, and a mixed list containing one valid key plus an invalid item all produced structured refusals, invalid status, and unchanged files. Admin `status --json` for representative wrong types exits 0 with the structured error, and admin `rotate-key` exits 2 with the file unchanged.

## 5. Regression across #449/#451/#454 protections

- The `phase519_issue449_auth_check.py` **20/20** run and [test_phase519_issue449_auth.py](../../tests/test_phase519_issue449_auth.py), [test_phase519_issue449_remediation.py](../../tests/test_phase519_issue449_remediation.py), [test_phase520a_issue451_auth_hardening.py](../../tests/test_phase520a_issue451_auth_hardening.py), [test_phase520a_issue451_remediation.py](../../tests/test_phase520a_issue451_remediation.py), [test_issue454_followup.py](../../tests/test_issue454_followup.py) and [test_issue456_followup.py](../../tests/test_issue456_followup.py) cover session binding, forged/expired sessions, HMAC proof bindings, migration of pre-#449 schemas, legacy approval/provisioning supersede and history, raw live-path refusal, TTL validation, revocation, and publication/provisioning gating. **All passed.**
- The prior independent #449 regression probe also passed **31/31**, including migration, legacy supersede, forged proof fields, and the managed live gate.
- Independent TTL/revocation probes passed: NaN/infinity/zero/negative/bool/non-numeric TTLs are refused; a valid session validates, revocation rejects it, and a role downgrade invalidates it. Key rotation/retirement and env-secret rotation/retirement pass as described in §2.
- No new bypass was found in the #456 diff. The changes are confined to key-derivation/file parsing, proof decode error mapping, and the executor's dry-run registry proof; the publication/provisioning gate and `AgentNodes` wiring are unchanged.

## 6. Boundaries, protected data and safety

- **Scenario A:** `data/runs.db` SHA-256 = `6b1d57d4d1a9299f89ca2416bba4b97577b40ccdc4910d1a93486dc636f9ba61` and `data/clarifications.db` = `7339759d5df5a7d60b6ff585d2b8f87aeb672d282c725cd2431098b0e2306223`, matching the Phase 5.19 manifest. `tests/fixtures/**` has 478 files and no git diff.
- **Real Workspace refresh (other agent):** during this verification the finalization agent refreshed `data/workspace-5.16d/real` from Revision 7 to **Revision 9 rejected** (run `run-scenario-b-live-001`, `status=failed`, `publication_mode=dry_run`; revisions 1–9; revision 9 rejected). At the same time new audit entries `0021–0034` and three `attempt-analysis/phase5.20b-attempt02-*.json` files appeared and the durable `clarifications.db`, `runs.db`, `refresh-history.jsonl`, `runtime.json`, `workspace-meta.json` changed. This is the expected other-agent refresh, not #456.
- **Old data unchanged:** all real-audit files `0001–0020` still match the Phase 5.19 manifest; revisions 1–8 still match the pre-Attempt-02 protected baseline (status/snapshot/audit ID). Scenario B's 496/498 old protected files are byte-identical to the Attempt 02 baseline; the only old-file changes are `data/scenario_b_live/runs.db` and `docs/fin-509/phase5.12b-budget.json`, and the additions are audit entries `0029–0034` (plus transient WAL/SHM). Old Scenario B audit files have no git diff; revisions 1–8 still match the protected baseline.
- **Real decisions/confirmations:** `workspace_decisions = 0`, `provisioning_confirmations = 0`, legacy `decisions = 0`; no real approval, rejection, confirmation or publication was recorded. Revision 9 is rejected.
- **Attempt 02 additions (not attributed to #456):** audit `0029–0034` and the Attempt 02 report/budget artifacts; budget total `$15.27633` spent / `$8.72367` remaining, matching the expected values.
- **Real provisioning/publication disabled:** `scripts/workspace_provision.py` without `--check` exits 2 with "live provisioning … is disabled"; stdout empty, no external system called. No real Jira/Notion/Film client was constructed or called.
- **Worktree/commit:** HEAD remains `a62654d`; #456 source changes, the new test, the progress document and this report are uncommitted. Other-agent modifications visible in the shared tree (`demo/pages/6_Run_Approval.py`, `src/sowsprint/review/report.py`, `src/sowsprint/review/scenario_b_live.py`, `src/sowsprint/workspace/export.py`, `src/sowsprint/workspace/insights.py`, Attempt 02 scripts/data/docs) were not authored, reviewed or attributed by #456. No real secret, bearer token or key material was printed by the probes; all probes used synthetic values.

## 7. Findings, defects and residual risks

**No High/Medium defect or authorization bypass was found in the required R-454-A/B/C fixes.** The remaining items are Low residuals/documentation/trust-boundary notes:

| ID | Severity | Finding | Recommendation |
|---|---|---|---|
| **R-456-1** | Low (pre-existing configuration edge) | With **only** `SOWSPRINT_WORKSPACE_SESSION_SECRET_PREVIOUS` set to invalid UTF-8 and **no active secret**, development `load_keyring` never derives the previous value and still returns the documented process-random fallback (`process_random_fallback=true`). Production fails closed for the missing active key. Previous secrets are only meaningful with an active secret; no proof is weakened. | Qualify the progress-report wording ("invalid previous never falls back") or, if strict behavior is wanted, reject a configured previous secret when no active secret is present. |
| **R-456-2** | Low (pre-existing, outside strict R-454-A content scope) | Raw invalid UTF-8 in the **key-file path** env (`SOWSPRINT_WORKSPACE_SESSION_KEY_FILE`) still produces a surrogate-bearing `AuthKeyConfigurationError`; `status --json` escapes it and exits 0, but default text `status` prints it and exits 1 with a `UnicodeEncodeError` traceback in a strict UTF-8 stdout. Malformed key-file **bytes** (the #456 scope) are clean. | Sanitize/escape paths in status/error rendering, or document this operator-input edge. No authorization or secret impact. |
| **R-456-3** | Trust boundary (documented) | In-process code can declare a registry/handler `dry_run=True`, forge a function `__self__`, or make `.all()` lie; a `dry_run=True` executor then reaches the fake live connector. This is the already-documented in-process trust boundary, not an external bypass. | Keep server/key/stores protected; treat the executor dry-run proof as an accidental-desync guard, not a defense against hostile in-process code. |
| **R-456-4** | Low (informational) | The structured errors chain the original `UnicodeEncodeError`/`UnicodeDecodeError` with `from exc`; the public message and standard traceback are secret-free, but the Python cause object retains the raw input in memory. | Accept unless zero-retention in memory is required; if so, raise without chaining or redact the cause. |
| **R-456-5** | Documentation housekeeping | Historical reports still describe the prior reflection contract / pre-#456 residuals: [phase5.20b-issue454-progress.md](phase5.20b-issue454-progress.md) §L-5, [phase5.20b-issue454-independent-verification.md](phase5.20b-issue454-independent-verification.md) §6/§9 (R-454-B), and [phase5.20a-issue451-independent-verification.md](phase5.20a-issue451-independent-verification.md) §6/§8 (L-5). | Keep them as point-in-time evidence and point readers to this report and [phase5.20b-issue456-progress.md](phase5.20b-issue456-progress.md) for the current contract. |
| **R-456-6** | Verification limitation | Full pytest and browser suites were not rerun; the concurrent Attempt 02 finalization owns live Scenario B stores/browser tests. Only targeted batches and independent temp-store probes were run. | Lead/CI should run the full suite after the Attempt 02 workspace settles. |

## 8. Recommendation and what remains blocked

**Recommendation:** close Issue #456 as **PASS WITH LIMITATIONS**, with R-456-1..R-456-5 recorded as residuals/notes and the owner reviewing and committing the uncommitted #456 changes. R-454-A/B/C are independently verified for the required cases and the protection regressions hold. If the owner wants the literal "previous-only invalid secret never falls back" guarantee, add that small configuration guard and update the progress wording first; it is not an authorization blocker while real provisioning/publication are disabled.

**What remains blocked / required before real provisioning or publication:**

- Real Jira/Notion/Film provisioning and publication, the live mode of [workspace_provision.py](../../scripts/workspace_provision.py) (still exit 2), and any real approval/rejection/confirmation/publication action.
- A real session-bound integration that consumes the trusted Workspace publication gate **plus** the separate session-bound provisioning confirmation; the legacy raw-confirmation path remains retired by default and must not be used by a real provisioner.
- Production session DB and shared proof key configuration, plus protection of the server, key material and stores; the in-process trust boundary and custom-registry contract must be accepted explicitly.
- Updating the historical documentation noted above and running the full suite after the concurrent finalization.
- The real Workspace refresh is other-agent work; this verification did not approve or publish Revision 9 (it is rejected) and recorded `0` decisions/confirmations.

## 9. Evidence inventory

- Independent probes: `/tmp/v456_probe_auth.py` (362 checks), `/tmp/v456_probe_executor.py` (70 checks), `/tmp/v456_boundaries.py` (31 checks), prior `/tmp/phase520a_issue451_regression.py` (31 checks). Logs under `/tmp/v456_*.log`.
- Review inputs: [phase5.20b-issue456-progress.md](phase5.20b-issue456-progress.md), [phase5.20b-issue454-independent-verification.md](phase5.20b-issue454-independent-verification.md), [phase5.20a-issue451-independent-verification.md](phase5.20a-issue451-independent-verification.md), the #456 diff in [auth_keys.py](../../src/sowsprint/workspace/auth_keys.py), [session_proof.py](../../src/sowsprint/workspace/session_proof.py), [executor.py](../../src/sowsprint/tools/executor.py), [test_issue456_followup.py](../../tests/test_issue456_followup.py), and the protected baselines/manifests under `docs/fin-509/`.
- No production code, tests, fixtures, data stores or other-agent files were changed; only this report and scratch under `/tmp` were authored. The report is left uncommitted.
