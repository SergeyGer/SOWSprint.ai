# Phase 5.20B — Issue #456 follow-up: R-454-A/B/C auth/provisioning residuals

**Date:** 2027-01-01
**Scope:** offline follow-up fixes for the three Low residuals from the Issue #454 independent
verification (`phase5.20b-issue454-independent-verification.md`): invalid-UTF-8 environment
secrets, conservative live-registry detection, and strict `previous` key type validation. This
work ran in parallel with Phase 5.20B Attempt 02 preparation; none of the Attempt 02
`scenario_b*`, `scripts/phase520b_*`, `data/scenario_b_live/**`, audit/budget files,
`tests/test_phase520b_*`, ProvGauge protocol docs, `docs/fin-509/scenario-b/*` or historical
data/fixtures were modified.
**Status:** code, tests and this document are **uncommitted**. Issue #456 remains open for
independent verification and owner review.
**Safety:** no paid LLM call, no real approval/rejection/publication/provisioning, no
Jira/Notion/Film/verifier/customer contact, no commit, **external writes: 0**.
**Real provisioning and publication remain disabled.** `scripts/workspace_provision.py` live mode
still exits 2; no real Jira/Notion/Film provisioner or publication path was enabled or called.
**Real Workspace:** `data/workspace-5.16d/real` remains **Revision 7**, with **0
`workspace_decisions`** and **0 `provisioning_confirmations`** (read-only check).
**Historical/fixture protection:** `tests/fixtures/**` remains 478 tracked files with no working
tree diff; all 553 files in the Phase 5.19 real-Workspace manifest match their per-file SHA-256
hashes; Scenario A `data/runs.db` and `data/clarifications.db` match the Phase 5.19 hashes.

## 1. Summary

| Residual | Change | Evidence |
|---|---|---|
| **R-454-A** invalid UTF-8 env secret | `_derive_env_key` now maps an invalid UTF-8 (surrogate-escaped) shared secret to `AuthKeyConfigurationError` with a secret-free message. Invalid UTF-8 key-file bytes get the same structured error instead of a JSON parse ambiguity. Sign raises the structured error, verification/decode return `False`/`None`, production store construction maps it to `WorkspaceSessionConfigurationError`, and `keyring_status`/admin `status` report a structured `configured=false, valid=false` result. An invalid previous-secret entry fails closed rather than silently falling back to the active key or process-random key. | New `tests/test_issue456_followup.py`: invalid UTF-8 active and previous env secrets, sign/verify/status/store assertions, malformed key-file bytes, admin `status --json` in development and production, malformed key-file `rotate-key`, secret-free errors. |
| **R-454-B** registry detection / docstring mismatch | `registry_has_live_adapters` now uses an explicit conservative contract: a registry may declare `dry_run=True` itself (custom/test registries); otherwise it must expose a callable `all()` and every handler must be proven dry-run via a bound connector owner or an explicit handler mode marker. Plain functions, lambdas and decorated wrappers are opaque and fail closed; a missing/raising/non-enumerable `all()` or unreadable marker fails closed. A late wrapper/connector change is re-detected at `execute()` with `tool_executor_mode_mismatch`. The docstring now states this contract precisely. | New tests: lambda-wrapped live connector rejected at construction, registry without `.all()` rejected, explicit `dry_run=True` custom registry still works, explicit `dry_run=False` rejected, normal live/dry default registries, late lambda wrapper refused at execute, no-decision gate with an unproven registry, legacy Scenario A opt-in and offline rehearsal. |
| **R-454-C** falsy wrong-type `previous` | `read_key_file` validates the field type before any falsy fallback. An absent `previous`, an actual empty list and a real list of valid keys are accepted; `""`, `0`, `False`, `None`, `{}`, floats and text are rejected with `AuthKeyConfigurationError`. | New parametrized tests for each wrong type plus absent/empty/valid lists; status/sign/verify fail closed, no key material in errors. |

## 2. Details

### 2.1 R-454-A — invalid UTF-8 secret paths fail closed cleanly

`src/sowsprint/workspace/auth_keys.py`:

* `_derive_env_key` encodes the domain-separated secret inside a guarded block. A raw non-UTF-8
  environment value reaches Python as a string with surrogate escapes; the encode raises
  `UnicodeEncodeError`, which is converted to `AuthKeyConfigurationError` with the message
  `"the configured Workspace session proof secret contains invalid UTF-8 bytes"`. No part of the
  secret is included. Because the exception is raised before any fallback decision, a broken
  active or previous secret can never select the process-random development key or silently drop
  the previous key.
* `read_key_file` reads the file text separately from JSON parsing, so invalid UTF-8 bytes produce
  the specific structured `"not valid UTF-8"` error; valid UTF-8 that is not JSON still produces the
  existing `"is not valid JSON"` error. Both are `AuthKeyConfigurationError`.
* `keyring_status` already catches `AuthKeyConfigurationError` (and legacy
  `ValueError`/`TypeError`) and returns `configured=false`, `valid=false`, a non-empty `error` and
  no key material. After this change the same structured status is returned for invalid UTF-8
  env secrets and malformed key-file bytes.

`src/sowsprint/workspace/session_proof.py`:

* `decode_session_proof` now catches key-configuration `ValueError`/`TypeError` in addition to
  `AuthKeyConfigurationError` around `_candidate_keys()` and returns `None`; therefore
  `verify_session_proof` returns `False`. `sign_session_proof` still propagates the structured
  `AuthKeyConfigurationError` (a fail-closed refusal, not a weak-key fallback).
* Production `WorkspaceSessionStore` construction maps that error to
  `WorkspaceSessionConfigurationError` and creates no session file. Admin `status` uses
  `keyring_status` and returns exit 0 with a structured error; `rotate-key` and
  `retire-previous-keys` remain fail-closed (`error:` on stderr, exit 2) when reading malformed
  key files, and `init-key` continues to refuse overwriting an existing file. The admin CLI itself
  did not need a behavior change.

### 2.2 R-454-B — conservative registry proof and fail-closed semantics

`src/sowsprint/tools/executor.py`:

* `_explicit_dry_run` accepts only the literal boolean `True`; a truthy impostor, a false value,
  a callable that raises, or an unreadable marker is treated as live/unproven.
* `_handler_is_proven_dry_run` accepts a handler bound to a connector-like owner whose own
  `dry_run` is `True`, or a handler/target carrying an explicit `dry_run=True` marker.
  `functools.partial` chains around a proven handler remain transparent. Plain functions/lambdas
  (including closures over a live connector) and decorators are not unwrapped or guessed safe.
* `registry_has_live_adapters` accepts an explicit registry `dry_run=True` marker as the custom/test
  registry contract. Otherwise it requires a callable `all()`, consumes the enumeration, and
  requires every handler to be proven dry-run. A missing/raising/non-enumerable `.all()` or an
  unreadable handler listing fails closed. An empty `.all()` listing is safe because no handler can
  be invoked.
* The construction-time and execute-time messages now say "not proven dry-run" (live connector or
  uninspectable handler/listing), and both paths still use the stable
  `ToolExecutorConfigurationError` / `tool_executor_mode_mismatch` behaviors.
* The live path (`dry_run=False`) still uses the trusted publication/provisioning gate; the new
  check does not replace it. `AgentNodes`/runtime wiring is unchanged and continues to derive the
  registry and executor flag from the same settings.
* Compatibility note: the existing `_RecordingRegistry(dry_run=True)` test registry remains usable
  through the explicit registry marker. Normal default registries with bound Jira/Notion handlers
  are classified by their connector `dry_run` values; normal live wiring is detected; lambdas and
  wrapper functions are refused in dry-run mode.

### 2.3 R-454-C — strict `previous` type validation

`read_key_file` now checks `if "previous" in payload` and rejects every non-list value. An absent
field and a real list (including the empty list written by `write_key_file`) are accepted. This
closes the `payload.get("previous") or []` fallback that accepted `""`, `0`, `False`, `None` and
`{}` as "no previous keys". The list-item parser remains strict and structured for malformed key
material.

## 3. Files changed in this workstream

Modified:
* `src/sowsprint/workspace/auth_keys.py`
* `src/sowsprint/workspace/session_proof.py`
* `src/sowsprint/tools/executor.py`

Added:
* `tests/test_issue456_followup.py`
* `docs/fin-509/phase5.20b-issue456-progress.md` (this document)

Not modified by this workstream: `src/sowsprint/workspace/auth_session.py`,
`src/sowsprint/workspace/service.py`, `src/sowsprint/workspace/publication.py`,
`src/sowsprint/workspace/live_boundary.py`, `src/sowsprint/provisioning.py`,
`src/sowsprint/agents/nodes.py`, `scripts/workspace_provision.py`,
`scripts/workspace_auth_admin.py`, `demo/workspace_auth.py`, `data/**`,
`tests/fixtures/**`, `docs/fin-509/scenario-b/**`, all Attempt 02
`scenario_b*`/`scripts/phase520b_*`/`tests/test_phase520b_*`/ProvGauge files and the real
Workspace. The other-agent modifications visible in the shared working tree are not part of this
report.

## 4. Tests and evidence

| Check | Result |
|---|---|
| `.venv/bin/python scripts/phase519_issue449_auth_check.py` | **20/20 checks passed** (exit 0) |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_issue454_followup.py tests/test_issue456_followup.py tests/test_phase520a_issue451_auth_hardening.py tests/test_phase520a_issue451_remediation.py tests/test_phase519_issue449_auth.py tests/test_phase519_issue449_remediation.py` | **115 passed** (45 + 24 + 9 + 10 + 11 + 16) |
| Follow-up/UAT/workspace/graph unit batch: `test_workspace_pr447_followup.py`, `test_uat_workspace_516.py`, `test_phase517_uat_remediation.py`, `test_phase517f_uat_remediation.py`, `test_phase516d_workspace.py`, `test_phase515c_workspace_review.py`, `test_phase517_workspace_gate.py`, `test_phase517e_workspace.py`, `test_phase517d_audits.py`, `test_workspace_pages.py`, `test_agents_graph.py`, `test_release_2_1_roles.py`, `test_release_2_1_open_run.py` | **257 passed, 12 skipped** (browser-only skips) |
| Release/provisioning/tools/graph unit batch: `test_release_2_1_publication.py`, `test_release_2_1_blockers.py`, `test_provisioning_resume.py`, `test_agents_graph.py`, `test_tools.py`, `test_release_2_1_operations.py`, `test_release_2_1_persistence.py`, `test_release_2_1_gemini.py` | **195 passed** |
| Browser: `test_phase519_issue449_auth_browser.py`, `test_phase520a_issue451_ui_browser.py` | **2 passed** |
| Browser: `test_pr448_findings_navigation.py`, `test_phase515c_workspace_browser.py` | **12 passed** |
| Raw invalid-UTF-8 env-byte child-process probe (development and production) | load/sign `AuthKeyConfigurationError`, decode `None`, verify `False`, status `valid=false`; production store `WorkspaceSessionConfigurationError` with no file created; no secret in output |
| `.venv/bin/ruff check` on the changed source/test files | **All checks passed** |
| `git diff --check` on the changed files | clean |
| Real Workspace read-only (`data/workspace-5.16d/real`) | **Revision 7; 0 `workspace_decisions`; 0 `provisioning_confirmations`** |
| Protected data | `tests/fixtures/**` 478 tracked files, no diff; `data/workspace-5.16d/**` 553 manifest files all hash-match; Scenario A DB SHA-256 values match the Phase 5.19 manifest |
| Live provisioning entry point | `scripts/workspace_provision.py` without `--check` **exit 2**, "live provisioning … is disabled"; no external call |

### 4.1 Specific new assertions

* Invalid UTF-8 active env secret: `load_keyring` and `sign_session_proof` raise
  `AuthKeyConfigurationError`; `decode_session_proof` returns `None`; `verify_session_proof`
  returns `False`; production `WorkspaceSessionStore` raises
  `WorkspaceSessionConfigurationError` and creates no file; `keyring_status` reports
  `configured=false, valid=false`; no sentinel secret or surrogate appears in errors.
* Invalid UTF-8 previous env secret with a valid active secret fails closed (no active-only or
  process-random fallback).
* Invalid UTF-8 key-file bytes and invalid UTF-8 inside a JSON key file both fail with the
  structured UTF-8 error; sign/status/verify and production-store paths are covered.
* Admin `status --json` in development and production returns exit 0 with the structured key error
  and no secret; malformed key-file `rotate-key` returns exit 2 with an `error:` line and no
  traceback.
* `previous` values `""`, `0`, `False`, `None`, `{}`, `1.5` and text are rejected; absent,
  `[]` and a valid-key list are accepted.
* Lambda-wrapped live connector and custom registry without `.all()` are treated as live and
  refused at `ToolExecutor(..., dry_run=True)`; no connector call occurs.
* Explicit `dry_run=True` custom registry works; explicit `dry_run=False` is refused; normal live
  and dry default registries are classified correctly.
* A handler replaced by a lambda around a live connector after construction is refused at
  `execute()` with `tool_executor_mode_mismatch` and zero calls.
* A live executor with an unproven/lambda registry and no publication decision still refuses with
  zero calls.
* Legacy Scenario A opt-in with wrapped handlers still executes exactly one call, and the offline
  `scripts/provisioning_resume_rehearsal.py` rehearsal still completes without duplicates.

## 5. Residual scope / what remains before closing #456

* **Issue #456 is not closed.** The fixes are uncommitted and still need independent
  verification, owner review and a commit under the normal process.
* The in-process trust boundary remains: code that already holds a live connector, the signing
  key or the session store can bypass the executor's dry-run proof or call connectors directly.
  A custom registry can also lie in its `.all()` enumeration or explicit `dry_run=True` marker;
  these are explicit in-process contracts, not defenses against a malicious in-process caller.
  R-454-B closes accidental/uninspectable wrapper bypasses and the docstring mismatch, not
  arbitrary in-process misuse. Protect the server, key and stores.
* Full repository pytest was not run because the concurrent Attempt 02 workstream owns live
  Scenario B stores/tests (`data/scenario_b_live`, `scripts/phase520b_*`,
  `tests/test_phase520b_*`). Targeted auth/provisioning, release, graph, tools, follow-up/UAT and
  browser batches above passed; lead/CI should run the full suite.
* Real provisioning/publication remain disabled: no real session-bound provisioner consumes the
  trusted Workspace gate yet, no Jira/Notion/Film integration is enabled, and
  `scripts/workspace_provision.py` live mode stays refused. A future real provisioner must
  consume the trusted publication gate plus the separate session-bound confirmation and must
  never use the legacy raw path.
* No real approval, rejection, confirmation or publication was recorded; the real Workspace is
  still Revision 7 with 0 decisions and 0 confirmations.
* No commit was made. Changes remain uncommitted for independent verification and owner review.

Suggested independent verification steps:

1. Inspect the diff of the files in §3; confirm no other-agent, `data/**`, fixture or
   `tests/test_phase520b_*`/`scenario_b*` file was modified by this workstream and no secret is
   present.
2. Run `.venv/bin/python scripts/phase519_issue449_auth_check.py` — expect 20/20.
3. Run the targeted auth batch in §4 — expect 115 passed (including the 24 new tests).
4. Run `.venv/bin/ruff check` on the §3 files and `git diff --check`.
5. Try an invalid-UTF-8 env secret in a child process and confirm structured errors on load, sign,
   verify, production store construction and admin `status`; confirm no secret appears.
6. Try a key file with invalid UTF-8 bytes and a `previous` field of `0`/`False`/`None`; confirm
   structured failures.
7. Try a `ToolRegistry` with a lambda handler around a live connector, and a registry without
   `.all()`; confirm dry-run refusal at construction with zero calls. Confirm normal default
   registries and the explicit Scenario A opt-in/rehearsal still work.
8. Confirm no-decision live execution remains refused with zero calls.
9. Read-only check the real Workspace: Revision 7, 0 decisions, 0 confirmations; confirm
   `scripts/workspace_provision.py` live mode exits 2; confirm fixtures/real-manifest/Scenario A
   hashes are unchanged.
10. Confirm no real approval/publication/provisioning occurred and no commit was made.

## 6. Explicit safety statement

**Real provisioning and publication remain disabled.** No real approval, rejection, clarification
answer, publication, provisioning, Jira/Notion/Film action, verifier/customer contact or paid LLM
call was performed. External writes: 0. Real Workspace remains Revision 7 with 0 decisions and 0
confirmations. Historical data/fixtures and the concurrent Attempt 02 workstream were not
modified. Issue #456 remains open pending independent verification and owner review.
