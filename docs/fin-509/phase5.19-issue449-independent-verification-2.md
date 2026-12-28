# Phase 5.19 — Issue #449 independent verification #2 (after remediation)

**Verifier:** independent re-verifier (not the implementer)
**Date:** 2026-12-28
**Baseline:** `05b3d3f` (PR #448) plus the uncommitted Issue #449 remediation; Scenario B Revision 7; real Workspace still Revision 7
**Scope:** read-only review, targeted tests, and independent adversarial probes on temporary stores
**Not performed:** production/test edits, commits, paid calls, real approval/rejection/publication/provisioning, Jira/Notion/Film/verifier/customer contact, external writes, GitHub API, issue closure.
**Report status:** uncommitted. Only this report and scratch files under `/tmp` were written by this verification.

## Verdict

**PASS WITH LIMITATIONS — Issue #449 can be closed with real approval/publication/provisioning still blocked, provided the remaining low-severity item R-1 and the listed follow-ups are recorded/tracked before real provisioning is enabled.**

F-1, F-2, F-3, F-4 and the low findings F-5/F-6/F-7 of the previous verification are fixed for the stated scope. No High/Medium authorization bypass remains, and the live provisioning paths now refuse a Workspace-managed run without the trusted session-bound approval **and** separate provisioning confirmation. The previous verifier's findings were independently re-tested rather than accepted from the remediation report.

One new **Low, fail-closed** residual was found (R-1): `WorkspaceService.confirm_provisioning` can return success without making its requested confirmation authoritative when an existing confirmation with a cryptographically valid proof is present whose actor is no longer trusted (role/account removed), or when the caller requests different destinations. Publication still refuses in that state, so this is an error-semantics/liveness gap, not an authorization bypass. It is not reachable through the current UI (the page returns early when a confirmation exists), and the real Workspace has zero decisions and zero confirmations. It should be tracked (ideally fixed) before real provisioning is enabled.

## 1. Commands run and exact results

| Command | Result |
|---|---|
| `.venv/bin/ruff check src tests app.py scripts` | All checks passed |
| `.venv/bin/python scripts/phase519_issue449_auth_check.py` | **20/20 checks passed** (exit 0) |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_phase519_issue449_auth.py tests/test_phase519_issue449_remediation.py` | **27 passed** |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_workspace_pr447_followup.py tests/test_uat_workspace_516.py tests/test_phase517_uat_remediation.py tests/test_phase517f_uat_remediation.py` | **64 passed** (5.16 follow-up/UAT and 5.17/5.17F) |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_phase516d_workspace.py tests/test_phase515c_workspace_review.py tests/test_phase517_workspace_gate.py tests/test_phase517e_workspace.py tests/test_phase517d_audits.py tests/test_workspace_pages.py` | **93 passed, 12 skipped** (browser-only cases) |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_agents_graph.py tests/test_release_2_1_roles.py tests/test_release_2_1_open_run.py tests/test_release_2_1_publication.py tests/test_release_2_1_blockers.py tests/test_phase519_issue449_auth.py tests/test_phase519_issue449_remediation.py` | **162 passed** (2m06s) |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_phase519_issue449_auth_browser.py tests/test_pr448_findings_navigation.py` | **3 passed** (1 expiry browser test + 2 navigation viewports) |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_phase516d_workspace_browser.py tests/test_phase517_uat_remediation_browser.py tests/test_phase517e_workspace_browser.py tests/test_phase517f_workspace_browser.py tests/test_phase515c_workspace_browser.py` | **44 passed** (12m14s; no flaky failure this run) |
| `.venv/bin/python /tmp/phase519_independent_verify2.py` | **159/159 independent probe checks passed** (exit 0) |
| `.venv/bin/python /tmp/phase519_independent_verify.py` (pre-remediation suite) | exit 1, expected: it asserts the old F-1/F-3/F-4 defects as expected outcomes and uses a fake `1000.0` clock that makes the new session-proof expiry check fail. It is stale as an oracle; it was recreated/extended as the 159-check suite above. |

The full repository pytest suite was not run because the parallel Revision 8/B28 agent owns the live Scenario B stores; targeted suites covering the changed paths were run instead. Browser suites used temporary copies of the frozen Rev7 fixture.

## 2. Independent probe results

Script: `/tmp/phase519_independent_verify2.py` (159 checks; all temporary stores under `/tmp`, no live store written, no secrets/tokens printed). It extends the previous 98-check suite with remediation checks.

### 2.1 F-1 — live provisioning boundary

- Workspace-managed temp run, raw approval + raw provisioning confirmation, live `ToolExecutor` with a permissive decision object → refused with `approval_session_required`, **zero registry calls**. Direct `evaluate_workspace_live_gate` also refused.
- Trusted session-bound approval + raw provisioning confirmation → refused with `provisioning_trust_required`, zero calls.
- Full session-bound approval (Approver) + separate session-bound provisioning confirmation (Provisioning Authorizer) → exactly one fake tool call; publication allowed.
- Missing digest → `workspace_revision_required`; stale digest → `stale_revision`; both zero calls.
- `AgentNodes.tools` with a Workspace-managed legacy state → zero calls and a Workspace gate code (`stale_revision`), not the legacy review-state path.
- Default wiring (no injected `workspace_config`/`auth_context`) resolves the gate from `SOWSPRINT_WORKSPACE_*`/`SOWSPRINT_AUTH_USERS` and works.
- `scripts/workspace_provision.py`:
  - no `--check` → **exit 2**, live provisioning disabled, both for a Workspace run and a legacy run;
  - `--check` on a raw-row store → exit 2, no rows written;
  - `--check` on a trusted session-bound store + configured shared proof secret → exit 0, "check passed", no rows written;
  - without a shared secret, a proof created by another process → exit 2 (fail closed);
  - rotating the shared secret → old proofs refused.
- Call-site audit: `ToolExecutor` remains the only production caller of `registry.execute`; the connectors do not self-authorize; the legacy Chainlit path refuses Workspace-managed runs via `legacy_chainlit_approval_blocked`; `runtime.resume_approval` advances the graph, whose approval/tools nodes now enforce the Workspace gate.
- **Documented limitation (R-2):** a caller explicitly designating a **non-Workspace run id** still follows the legacy raw-confirmation path (Scenario A compatibility). This is in-process/direct-call scope, not reachable through the current Workspace UI/graph for a managed run id. A future provisioning worker must not infer the mode from a different/missing store configuration; it should select the managed gate explicitly or fail closed for unknown run ids.

### 2.2 F-2 — refresh migration

- Pre-#449 provisioning schema (only `run_id, revision, reviewer, destinations, created_at`) and pre-#449 decision schema both import through `refresh._import_ledger_rows` without `OperationalError`; counts `{workspace_decisions: 1, provisioning_confirmations: 1}`; rows preserved; `auth_method`, `session_id`, `auth_source`, `session_proof` empty; `supersedes_decision_id` null.
- End-to-end `refresh_real_workspace(target, live_root=frozen Rev7 fixture, migrate_from=legacy_source)` succeeded; meta reported `migrated: 1` for both ledgers and `preserved: true`.
- Normal refresh on a frozen Rev7 copy is covered by the passing 5.16/5.17 suites (64 tests).
- Importing the migrated legacy rows remains fail-closed for real publication (no signed proof).

### 2.3 F-3 — legacy-row supersede and error semantics

- Legacy raw approval + fresh session-bound approval: old row preserved, new row latest with `supersedes_decision_id`, history length 2, publication becomes eligible. A second approval over the trusted row is refused.
- Legacy raw provisioning row + fresh session-bound confirmation: old row archived in `provisioning_confirmation_history`, new trusted row effective, publication eligible. A subsequent raw write cannot overwrite the trusted row.
- Fabricated magic fields without proof remain refused.
- **R-1 (new, Low, fail-closed):** if an existing confirmation has a cryptographically valid proof but its actor is no longer in the trusted account store (or has lost the Provisioning Authorizer role), a fresh confirmation by a still-trusted authorizer returns success but the old row remains; publication stays blocked with `provisioning_trust_required`. Reproduced output:
  `initial allowed True | after removed p1, p2 confirm outcome ('success', 'p1') | publication after: False provisioning_trust_required`
  Similarly, a fresh call requesting different destinations against an existing trusted confirmation returns success with the old destinations (e.g. `returned reviewer p1 destinations ('Jira',)` when `['Notion']` was requested).
  Cause: `has_valid_session_proof` verifies only the HMAC, fields and expiry, not current trusted roles (`src/sowsprint/provisioning.py:35-66`); `ProvisioningLedger.confirm` keeps any cryptographically valid existing row (`src/sowsprint/provisioning.py:156-199`); the service post-check (`src/sowsprint/workspace/service.py:839-844`) therefore passes. Publication re-checks trusted roles (`src/sowsprint/workspace/publication.py:595-653`) and refuses, so no unauthorized provisioning is possible. This is an error-reporting/liveness gap and partly contradicts the remediation claim that the service never reports false success for an untrusted row.

### 2.4 F-4 — server-verifiable session proof

- Fabricated `auth_method="session"` + arbitrary `session_id` without proof → approval `approval_session_proof_invalid`; provisioning `provisioning_session_proof_invalid`.
- A genuine HMAC proof for the exact authority satisfies publication (control), showing the proof gate is active.
- Copied/forged approval proofs rejected for: different action, run, revision, digest, actor, actor role, session id, auth source, expired proof, and tampered MAC (10 variants).
- Copied/forged provisioning proofs rejected for: copied approval proof (wrong action), run, revision-number mismatch, digest, actor, actor role, session id, auth source, destinations, expired proof, tampered MAC (11 variants).
- Direct verifier rejects expired and field-mismatched proofs and accepts the exact valid proof.
- Legacy pre-#449 schema approval row is readable (history returns it with empty provenance) and fails closed on real publication (`approval_session_required`).
- Key handling: HMAC-SHA256; env secret is domain-separated with SHA-256 and never stored in the ledger/proof; process-random 256-bit key when env is unset; changing/rotating the env secret invalidates old proofs; a proof from another process without the shared secret is refused. The running real Workspace process currently has `SOWSPRINT_WORKSPACE_SESSION_SECRET` unset (process-random), so cross-process/restart verification fail closed until a shared secret is configured.
- Residual (documented): in-process code can call `sign_session_proof`/`issue` directly and a DB writer who also knows the shared secret can forge rows; the ledger is only as strong as the server secret. Protect the process, secret and stores.

### 2.5 Low findings

- Duplicate usernames: `Authenticator.from_settings` raises `AuthConfigError`; `ServerAuthContext.from_raw_users`/`from_accounts` fail closed with an error and `roles_for` returns `None`; session issuance and `WorkspaceService` refuse; no decision row written. The UI `_auth_state` catches the configuration error and blocks sign-in.
- Token expiry: exact-boundary expiry rejected and token removed; a UI session with a 1-second TTL fails closed on the next `current_identity()` and clears the stored token.
- Role downgrade/removal invalidates existing tokens; sign-out and fresh sign-in revoke prior browser tokens; tampered stored identity is cleared; replay of revoked tokens rejected.
- Fixture count is **478**; the auth report's correction is present. Manifest `all_unchanged: true`, fixture count 478, 553 `data/workspace-5.16d/**` files have matching before=after hashes, and Scenario A hashes match. Previous F-6/F-7 are addressed.
- No secrets/tokens were found in the Issue #449 docs/tests/scripts/source examined: no real scrypt hashes, `sowsprint_` API keys, bearer tokens, or `SOWSPRINT_WORKSPACE_SESSION_SECRET` values. `.env` is not git-tracked. The real Workspace process env is `SOWSPRINT_DRY_RUN_INTEGRATIONS=true`; `.env` still has live integration settings for the legacy app, but the Scenario B/Workspace live path does not use them.

### 2.6 Protected data and history

- `git status --porcelain tests/fixtures data/runs.db data/clarifications.db` → clean.
- Fixture files: **478**; `tests/fixtures/**` unchanged.
- Scenario A hashes match the Phase 5.19 protected baseline/manifest:
  - `data/runs.db`: `6b1d57d4d1a9299f89ca2416bba4b97577b40ccdc4910d1a93486dc636f9ba61`
  - `data/clarifications.db`: `7339759d5df5a7d60b6ff585d2b8f87aeb672d282c725cd2431098b0e2306223`
- Real Workspace `data/workspace-5.16d/real`: **Revision 7**, 0 `workspace_decisions`, 0 `provisioning_confirmations`; 553 manifest entries match current bytes. No real approval/publication/provisioning recorded.
- `data/scenario_b_live`: Revision 8 (old SHA `44cf6f11…`, not the corrected candidate) and 2 open clarifications are present from the concurrent B28 work; decisions/operations/events are 0. Compared with HEAD, revisions 1–7 rows are unchanged, existing clarification fields are unchanged (new columns added by the B28 work), and tracked audits 0001–0020 remain git-clean. Audits 0021–0026 are the concurrent B28 additions (staged/untracked relative to HEAD); this verification did not modify them and did not independently assert their byte-stability over the concurrent agent's window. No live row was written by this verification.

## 3. Acceptance assessment

| Criterion | Assessment |
|---|---|
| Permissions from trusted server-side auth context | **Met**; duplicate-username configuration now fails closed in both parsers. |
| Session-bound principal on every Workspace write | **Met** for `WorkspaceService`/UI writes; low-level stores remain unauthenticated by design (documented trust boundary). |
| Negative tests | **Met** at unit/service level plus browser expiry; role-change/replay remain at service/fake-Streamlit layer (documented F-6 limitation). |
| Publication/provisioning fail-closed | **Met** for Workspace-managed runs: publication, live `ToolExecutor`, graph nodes and `workspace_provision.py` consume the trusted gate and signed proofs; raw rows fail. Fabricated proofs fail. Legacy non-Workspace run ids retain the documented Scenario A path (R-2). |
| Real provisioning/publication disabled | **Met**: `workspace_provision.py` live mode exits 2; no trusted provisioning rows or confirmations exist in the real Workspace; the running Workspace is dry-run. |
| Residual scope documented | **Mostly met**; R-1 (and R-2's operational/misconfiguration caveat) should be added to the follow-up documentation before real provisioning. |
| #449 safe to close with real provisioning blocked | **Yes, with limitations**: no High/Medium defect remains; R-1 is fail-closed and should be tracked, not treated as an authorization bypass. |

## 4. Residual risks and follow-ups

**Already documented and acceptable for closure with real provisioning blocked:**

- **Process-local session store:** restart/another process cannot validate a token; fail closed. Multi-replica needs a shared store or signed tokens.
- **HMAC key process-random unless `SOWSPRINT_WORKSPACE_SESSION_SECRET`:** real Workspace process currently unset → proofs are process-local; separate-process `--check` and a future worker need the shared secret. Fail closed; protect the secret. The process-random key is not a secret leak but is not persistent.
- **Bearer TTL/replay:** a stolen token can be replayed by the same username until its 15-minute expiry; sign-out/fresh sign-in/role changes/removal invalidate; no rotation or "sign out everywhere". Acceptable with short TTL, loopback, HTTPS/SSH tunnel.
- **UI legacy supersede gap:** the Streamlit screens still return early when a decision/provisioning row exists; remediation of a real legacy row requires a direct `WorkspaceService` call with a valid session or a future UI action. The real Workspace has zero rows today.
- **Legacy Scenario A raw-confirmation compatibility (R-2):** non-Workspace run ids still use the legacy path; direct in-process code can also call connectors/stores. Out of the current Scenario B Workspace scope but must be closed/constrained before a real provisioner relies on this boundary; a worker must use the same Workspace store configuration or fail closed for unknown run ids.
- **In-process/DB writer trust boundary:** code with the secret or direct DB/filesystem access can forge provenance; documented.
- **Proofs expire with the issuing session:** after 15 minutes an approval/confirmation must be re-recorded; stricter than before, documented.
- **Browser matrix:** expiry is browser-tested; role-change/replay are not browser-driven (documented).
- **Full suite:** deferred to lead/CI because of concurrent B28 ownership; targeted suites passed.

**New/needs tracking:**

- **R-1 (Low, fail-closed false success/liveness):** as detailed in §2.3. It does not authorize provisioning and is not reachable through the current UI, but the service should either (a) treat a confirmation whose actor no longer holds the trusted role as replaceable by a fresh session-bound confirmation, (b) raise a clear error instead of returning success when the requested confirmation/destinations were not recorded, and/or (c) include current trusted-role/authority validation in the post-check. Add to the follow-up for real provisioning enablement.

## 5. Recommendation

**Close Issue #449 as PASS WITH LIMITATIONS, keeping real approval/publication/provisioning blocked.** The F-1..F-4 and low findings are remediated and independently verified. Record R-1 and the operational R-2 caveat in the follow-up for real provisioning (a new issue is appropriate, or add them to the existing real-provisioning task) before any real Jira/Notion/Film provisioner is enabled. If the lead requires the "service never falsely reports success" claim to hold in every role-removal/destination-change edge, fix R-1 first; it is a small, non-security-critical change and the rest of #449 remains valid.

**What remains blocked:** real approval/rejection, publication and provisioning for the Scenario B Workspace; `scripts/workspace_provision.py` live mode; all real Jira/Notion/Film writes. The read-only gate check is available (and requires the shared proof secret when run as a separate process). No real approval/publication/provisioning rows were recorded.

### Draft closing comment for Issue #449

> Independently re-verified on 2026-12-28 after remediation (baseline `05b3d3f` plus the uncommitted #449 work; Scenario B Rev7; no production/test edits, no paid calls, no real approval/rejection/publication/provisioning, no external writes, no GitHub API). Result: **PASS WITH LIMITATIONS**.
>
> The remediation findings are fixed and re-tested independently. F-1: live `ToolExecutor` and the graph nodes now consume the trusted Workspace gate for Workspace-managed runs: raw/legacy approval + provisioning rows are refused with zero tool calls (`approval_session_required` / `provisioning_trust_required`); a full session-bound approval plus separate session-bound provisioning confirmation passes; missing/stale digests are refused. `scripts/workspace_provision.py` live mode is disabled (exit 2); `--check` is read-only and works with a matching seeded store + shared proof secret. F-2: pre-#449 provisioning and decision schemas migrate through `refresh._import_ledger_rows` without `OperationalError`, rows preserved with empty provenance; end-to-end `refresh_real_workspace(..., migrate_from=...)` and frozen Rev7 refresh pass. F-3: fresh session-bound records supersede legacy approval/provisioning rows (history preserved/archived, publication becomes eligible); raw writes cannot overwrite trusted rows. F-4: server-signed HMAC session proofs are required and verified over action/run/revision/digest/actor/role/session/auth source/expiry (and destinations for provisioning); fabricated fields, copied proofs, expired proofs and tampered MACs are rejected; legacy rows stay readable and fail closed. Low: duplicate usernames are rejected/fail closed in both `Authenticator` and `ServerAuthContext`; token expiry, role downgrade/removal, sign-out/replay are verified; fixture count corrected to 478 and the 553-file workspace before/after manifest matches current bytes.
>
> Evidence: auth check **20/20**; auth/remediation tests **27 passed**; 5.16/5.17/5.17F follow-up/UAT **64 passed**; workspace units **93 passed, 12 skipped**; graph/release suites **162 passed**; expiry-browser + navigation **3 passed**; browser suites **44 passed**; independent probe suite **159/159**. Real Workspace remains **Revision 7 with 0 decisions and 0 provisioning confirmations**; no real approval, publication or provisioning is recorded.
>
> Still blocked/follow-up: real provisioning/publication remains disabled, and before enabling a real Jira/Notion/Film provisioner the team must track R-1 (a fail-closed `confirm_provisioning` false-success/liveness edge when a cryptographically valid confirmation exists whose author is no longer trusted or whose destinations differ), add a UI path for legacy-row supersede, configure a shared session store/HMAC secret for multi-process use, and ensure the future provisioner selects the Workspace-managed gate explicitly (non-Workspace run ids still retain the legacy raw-confirmation path by design).

## 6. Files examined

- Findings/docs: `docs/fin-509/phase5.19-issue449-independent-verification.md`, `phase5.19-issue449-remediation.md`, `phase5.19-issue449-auth.md`, `phase5.19-issue449-remediation-manifest.json`.
- Core code: `src/sowsprint/workspace/{auth_session,session_proof,live_boundary,service,decisions,publication,refresh,auth_context,local_auth,roles,store,config,publication}.py`, `src/sowsprint/workspace/publication.py`, `src/sowsprint/provisioning.py`, `src/sowsprint/tools/executor.py`, `src/sowsprint/tools/jira.py`, `src/sowsprint/tools/registry.py`, `src/sowsprint/agents/nodes.py`, `src/sowsprint/agents/runtime.py`, `app.py`, `demo/workspace_auth.py`, `demo/pages/{6_Run_Approval,7_Clarifications}.py`.
- Scripts/tests: `scripts/workspace_provision.py`, `scripts/phase519_issue449_auth_check.py`, `scripts/provisioning_resume_rehearsal.py`, `tests/test_phase519_issue449_{auth,remediation,auth_browser}.py`, follow-up/UAT and workspace/browser suites, `tests/conftest.py`.
- Data checked read-only: `data/workspace-5.16d/real/**`, `data/scenario_b_live/**`, `data/runs.db`, `data/clarifications.db`, `tests/fixtures/**`.
- Scratch artifacts: `/tmp/phase519_independent_verify2.py`, `/tmp/phase519_independent_verify.py` (stale), `/tmp/f3_corner_probe.py`, `/tmp/f2_e2e_probe.py`, and test logs under `/tmp`.

No production code, tests, live/history/fixture stores or commits were modified by this verification. This report remains uncommitted.
