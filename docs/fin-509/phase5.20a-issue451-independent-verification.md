# Phase 5.20A — Issue #451 follow-up independent verification

**Verifier:** independent re-verifier (delegated; not the implementer)
**Date:** 2026-12-30
**Baseline:** `5281369` (`feat(repair-01): Phase 5.20A Revision 9 + Issue #451 progress (#452)`), which contains the Issue #451 work; prior Issue #449 baseline `605a971`. Concurrent Phase 5.20A.1 Scenario B Revision 9 changes (`scenario_b*`, `tests/test_pr452_revision9_consistency.py`, etc.) were present in the working tree and are not part of this verification.
**Scope:** read-only code review, targeted tests and independent adversarial probes on temporary stores. No production/test code, fixture or database rows were modified by this verification; only this report and scratch files under `/tmp` were authored. The only filesystem side effect observed on the real Workspace is the transient SQLite WAL/SHM note in §7 (the final WAL/SHM hashes match the Phase 5.19 manifest).
**Safety:** no paid LLM call, real approval/rejection/publication/provisioning, Jira/Notion/Film action, verifier/customer contact, external write, commit or GitHub API. **Real provisioning/publication remain disabled.**

## Verdict

**PASS WITH LIMITATIONS — Issue #451 can be closed with residual items tracked, while real approval/publication/provisioning stay disabled.**

R-1 is fixed independently: a currently valid proof whose author lost the role or was removed is superseded by a fresh session-bound confirmation, the old row/proof is archived in the same transaction, destination changes against a still-trusted row raise an explicit error without changing state, and the service no longer reports success while an untrusted row remains. R-2 is gated by default, production refuses even with the explicit switch/constructor, and Workspace-managed runs cannot use the legacy path. Shared/persistent sessions, key-file/env rotation/retirement, revocation, bounded TTL and production fail-closed behaviour work across real child processes. The UI now surfaces legacy remediation and offers the supersede controls while preserving history.

No High/Medium authorization bypass or new privilege escalation was found. Several Low/robustness observations are recorded in §8; none authorises a write and all are outside the normal UI/service wiring. The only direct gate-bypass observation is a pre-existing in-process mode-desync hazard (caller passes `dry_run=True` with a live registry), not a normal production wiring or #451 regression.

## 1. Commands and results

| Command | Result |
|---|---|
| `.venv/bin/python scripts/phase519_issue449_auth_check.py` | **20/20 checks passed** (exit 0) |
| `.venv/bin/python -m pytest -q -o addopts="" tests/test_phase520a_issue451_remediation.py tests/test_phase520a_issue451_auth_hardening.py tests/test_phase520a_issue451_ui_browser.py` | **20 passed** (10 + 9 + 1) |
| Existing auth/workspace/followup/UAT/release/graph unit batch | **319 passed, 12 skipped** (182.57s) |
| Existing auth/navigation/workspace browser batch | **47 passed** (772.35s; auth expiry, navigation viewports, viewer read-only, synthetic workspace suites) |
| `.venv/bin/ruff check` on the changed/added §6 files | **All checks passed** |
| Independent R-1/R-2/auth probe suite (`/tmp/phase520a_issue451_verify.py`) | **96/96 checks** |
| Prior #449 regression probe suite (`/tmp/phase520a_issue451_regression.py`) | **31/31 checks** |
| Read-only `scripts/workspace_provision.py --check` on a trusted temp store with shared key | exit 0, "check passed", temp ledgers byte-identical; live invocation exit 2 |
| Real Workspace read-only (`data/workspace-5.16d/real`) | **Revision 7, 0 `workspace_decisions`, 0 `provisioning_confirmations`** |
| `data/runs.db`, `data/clarifications.db` | SHA-256 match the Phase 5.19 manifest (`6b1d57d4…`, `7339759d…`) |
| `tests/fixtures/**` | 478 files, no diff versus baseline (manifest `all_unchanged: true`) |

The existing unit batch covered `test_phase519_issue449_auth.py`, `test_phase519_issue449_remediation.py`, `test_workspace_pr447_followup.py`, `test_uat_workspace_516.py`, `test_phase517_uat_remediation.py`, `test_phase517f_uat_remediation.py`, `test_phase516d_workspace.py`, `test_phase515c_workspace_review.py`, `test_phase517_workspace_gate.py`, `test_phase517e_workspace.py`, `test_phase517d_audits.py`, `test_workspace_pages.py`, `test_release_2_1_blockers.py`, `test_release_2_1_publication.py`, `test_release_2_1_roles.py`, `test_release_2_1_open_run.py`, and `test_agents_graph.py` (12 browser-only skips).

The browser batch covered `test_phase519_issue449_auth_browser.py`, `test_pr448_findings_navigation.py`, `test_phase516d_workspace_browser.py`, `test_phase517_uat_remediation_browser.py`, `test_phase517f_workspace_browser.py`, `test_phase517e_workspace_browser.py`, and `test_phase515c_workspace_browser.py`.

## 2. R-1 — authoritative, atomic provisioning confirmation

Independent probes (32 checks, all passed) on temporary real-like stores from the frozen Revision 7 fixture:

- **Lost role / removed account:** a stored confirmation with a cryptographically valid proof whose author was downgraded or removed from the trusted account store is no longer trusted by the service. A fresh session-bound confirmation from a still-trusted Provisioning Authorizer supersedes it; the old row, reviewer and proof are copied to `provisioning_confirmation_history`; publication becomes eligible. A downgraded author cannot confirm at all.
- **Expired proof:** a confirmation whose session proof expired is replaceable by a fresh session-bound confirmation, including with a new destination set; the old row is archived and publication then allows the new set.
- **Destination mismatch against a trusted row:** the service raises `WorkspaceDecisionError` with an explicit "trusted provisioning confirmation already exists" message, leaves the authoritative row, proof, destination set and history untouched, and publication remains allowed for the original destination set.
- **Idempotent repeat:** a second trusted author repeating the same destination set returns success while preserving the original trusted row and proof, creating no history row. A raw `ProvisioningLedger.confirm` cannot overwrite the trusted row.
- **Atomic rollback:** with a SQLite trigger failing the `UPDATE` after the archive `INSERT`, the error surfaces and both the row and history roll back. A trigger failing the history `INSERT` likewise leaves the authoritative row untouched. After dropping the trigger, the retry succeeds once. The two operations share one `BEGIN IMMEDIATE` transaction.
- **No false success:** with the ledger's replacement suppressed, the service raises `WorkspaceDecisionError` rather than returning success, and publication remains blocked.
- **Concurrency:** two trusted writers (separate services/session stores/threads, same legacy row, different destinations) produced exactly one success and one explicit `WorkspaceDecisionError` conflict (not a database-lock error), exactly one archived legacy row, a trusted authoritative row and publication allowed.
- **Publication consistency:** publication was allowed after lost-role/removed-account/expired-proof supersede, after the atomic retry and after the concurrent winner; it stayed allowed after a refused destination change and stayed blocked after a simulated failure.

One cross-check found a low-severity predicate-mirroring difference: `WorkspaceService.confirmation_is_trusted` strips `auth_method` before comparing to `"session"`, while `evaluate_workspace_publication` compares it raw. A DB row with a valid proof and `auth_method=" session "` is therefore reported trusted by the service (and a same-destination repeat reports success) while publication refuses with `provisioning_trust_required`. This requires direct DB tampering, is fail-closed for publication and cannot be produced by the normal ledger/service write path (which strips the field). See §8.

## 3. R-2 — legacy raw-confirmation path gated

Independent probes (17 checks, all passed):

- Unmanaged run with a raw `ProvisioningLedger` row and no opt-in: refused with `legacy_raw_provisioning_disabled`, **zero registry calls**.
- Explicit non-production constructor opt-in (`allow_legacy_raw_confirmation=True`) or env opt-in (`SOWSPRINT_ENABLE_LEGACY_RAW_PROVISIONING_CONFIRMATION=1`): allowed only with the raw confirmation for the exact run/revision; without it the refusal is `provisioning_not_confirmed`. Constructor `False` overrides the env switch.
- Production environment: the legacy path is refused with both the env switch and the constructor opt-in (and both together), zero calls. An invalid `SOWSPRINT_ENVIRONMENT` value also fails closed.
- Workspace-managed run with the legacy env/constructor switch, a raw Workspace confirmation and a permissive `decision`: refused with a Workspace gate code, zero calls. The full trusted session-bound approval + provisioning confirmation still allows exactly one call.
- Dry-run batches remain unaffected by design.
- `scripts/workspace_provision.py` live invocation exits 2; `--check` on an unknown run exits 2; a full trusted temp store with a shared key file returns "check passed" and leaves both ledgers byte-identical.
- `scripts/provisioning_resume_rehearsal.py` opts in explicitly; `tests/test_release_2_1_blockers.py` opts in in its autouse fixture. The auth probe script and new tests cover the managed and unmanaged cases.

Audit of live call sites: `ToolExecutor` is the only `registry.execute` caller; `AgentNodes`/runtime construct it with `dry_run` derived from `publication_mode`; `scenario_b_dryrun_probe` is dry-run-only; no script/worker other than the explicit rehearsal opt-in enables the legacy path. No new live call site was introduced by #451.

**Pre-existing mode-desync hazard (not a #451 regression):** `ToolExecutor` classifies a batch as dry-run from its own `dry_run` argument, independently of the registry's adapters. A direct caller can construct a live registry (`dry_run_integrations=false`) and `ToolExecutor(registry)` with the default `dry_run=True`; no publication/provisioning gate runs and calls reach the registry, which can write live. Our probe reproduced the gate skip with a recording registry. Normal production wiring keeps both flags consistent; in-process code able to construct a live registry can already call the registry directly. Track as a hardening item (§8).

## 4. Authentication hardening

Independent probes (47 checks, all passed) and review:

- **Shared persistent sessions:** a token issued by one `WorkspaceSessionStore` instance validates through a separate process against the same SQLite file; revocation performed by the child is immediately effective in the parent. A token revoked by another store instance is rejected everywhere; revoke by token/user/session id/all works. Session DB is mode 0600; only SHA-256 token digests are stored.
- **Revocation / role changes:** role change or account removal invalidates and removes the session; exact expiry-boundary validation rejects and removes; bearer replay before expiry is allowed as documented.
- **TTL:** default 900 s; env and explicit values clamped to 28,800 s; invalid/non-positive env values fall back to the default; explicit `ttl_seconds=0` raises. Exact-boundary rejection verified.
- **Key management:** env secret and previous-secret overlap verify old proofs and retirement rejects them; key-file rotation keeps previous keys for verification, retirement rejects them, and a group/world-readable key file is refused (verification returns false and signing raises). Cross-process proof verification works with the key file, including overlap and retirement. The key file is created mode 0600.
- **Production fail-closed:** separate production subprocesses without env variables fail store construction, signing and verification; a store without a key fails, a key without a store fails, both configured work; the default store also fails without configuration. Revocation and session persistence work when both are configured.
- **Admin CLI:** `init-key` refuses overwrite, `rotate-key --keep-previous` retains and drops as requested, `retire-previous-keys` clears previous keys, `status --json` reports counts/fingerprints, and revoke commands act on the session DB. Key material and bearer tokens were not present in output. With both store and key configured, a production `revoke-all` succeeds.
- **Secrets/docs:** no real secret, bearer token, key material or API key was found in the #451 docs/tests/scripts/source examined; tests use synthetic values; the new CLI/status paths print only fingerprints, counts and paths.

New low-severity observations from malformed inputs are in §8.

## 5. UI remediation and supersede

- The legacy approval path now shows a remediation warning and renders the normal Approve/Request-changes controls; the legacy approval becomes replaceable through the existing service path. The decision remains in history (`supersedes_decision_id`).
- The legacy provisioning confirmation path shows a remediation warning and renders the separate destination/confirmation form; a fresh session-bound confirmation supersedes and archives the old row through the service. The generic "trusted" and synthetic early returns are preserved.
- No authorization bypass was found in the UI: any write still presents the session token to `WorkspaceService`, which validates it against the trusted account store and permissions; the UI's actor/role display is not authoritative. A revoked/expired session cannot write; viewer read-only and expiry are covered by existing browser suites.
- Existing browser suites: **47 passed** (772.35s). The new #451 browser test (included in the 20 new tests above) verifies both remediation warnings, approves (superseding the legacy approval), verifies the legacy provisioning warning plus the confirmation form, and confirms the temporary ledger holds a session-bound superseding approval with the legacy provisioning row intact. As disclosed by the implementer, it does not click the provisioning multiselect; the service-level test performs and verifies the provisioning supersede end-to-end. The test process cannot verify the browser-created proof across the development process-random key boundary; it checks row shape/supersede and publication blocked, while the shared-key cross-process proof path was verified independently.
- Provisioning confirmation history is preserved at the DB level but is not displayed in the current UI (only decision history is listed). This is an audit-visibility gap, not a data-loss issue.

## 6. Prior Issue #449 adversarial regression probes

`/tmp/phase520a_issue451_regression.py` (31/31 checks) independently re-verified:

- **Migration:** pre-#449 provisioning and decision schemas import through `refresh._import_ledger_rows` without error; rows are preserved with empty provenance/proof and `supersedes_decision_id` null; a legacy provisioning DB opens with the legacy row preserved.
- **Legacy supersede:** legacy approval + legacy confirmation block publication; a fresh session-bound approval supersedes with `supersedes_decision_id` and history; a fresh session-bound confirmation archives the legacy row; publication becomes eligible; a second approval over the trusted row is refused; a raw confirmation cannot overwrite the trusted row.
- **Rejections:** a legacy rejection cannot be replaced by an approval (new revision required).
- **Forged proofs/fields:** fabricated `auth_method=session`/`session_id` without proof is rejected at the approval gate; tampered approval proof, copied confirmation proof used as approval, copied approval proof used as provisioning, and changed destinations all fail with the expected proof-invalid codes; restored trusted rows pass.
- **Proof verifier:** exact proof verifies; altered action/run/digest/actor/role/session/auth source/revision number/destinations, expired proof, tampered MAC and wrong prefix all fail.
- **Raw live path:** managed Workspace runs still consume the trusted Workspace gate; the legacy path remains explicitly gated (see §3).

The auth check script's 20 checks and the existing #449 test files were also green.

## 7. Real process boundaries, protected data and safety

- **Real Workspace** `data/workspace-5.16d/real`: `runs.db` is Revision 7 (`run-scenario-b-live-001`, current version 7); `workspace_decisions = 0`; `provisioning_confirmations = 0`; no real approval/rejection/confirmation was recorded.
- **Real provisioning/publication disabled:** `scripts/workspace_provision.py` live execution exits 2 for managed and legacy runs; the read-only `--check` works with a shared key and writes nothing. No real Jira/Notion/Film client was constructed or called; no external write occurred.
- **Scenario A/main stores:** `data/runs.db` = `6b1d57d4d1a9299f89ca2416bba4b97577b40ccdc4910d1a93486dc636f9ba61`, `data/clarifications.db` = `7339759d5df5a7d60b6ff585d2b8f87aeb672d282c725cd2431098b0e2306223`; both match the Phase 5.19 manifest. `tests/fixtures/**` remains 478 files with no diff versus baseline. No #451 change touched these.
- **Concurrent Phase 5.20A.1:** `data/scenario_b_live` currently shows Revision 8 and 16 clarification rows (with the other agent's changes); `data/scenario_b_live/clarifications.db` is the only `data/**` path in the #451/Revision 9 commit diff and is not attributed to #451. `data/scenario_b_live` remained outside this verification's writes. The real Workspace `runs.db` file bytes still match the manifest (`6636a307…`). During inspection a default-mode SQLite read briefly removed the zero-length `runs.db-wal` and ephemeral `runs.db-shm`; at the final check both were present again and their SHA-256 values match the Phase 5.19 manifest (`runs.db-wal` empty, `runs.db-shm` 32,768 bytes). No row or DB content changed; subsequent real/Scenario B reads used SQLite `mode=ro&immutable=1`.
- **Working tree:** other-agent edits (`src/sowsprint/review/scenario_b_fixtures.py`, `scenario_b_rules.py`, new `scenario_b_clause_uniqueness.py`, `tests/test_pr452_revision9_consistency.py`) were not touched; no commit was created; this report is uncommitted.
- **Documentation note:** the Issue #451 progress document's status line says code/tests/document are uncommitted, but the work is present in HEAD `5281369`; the statement is stale.

## 8. Findings (no High/Medium)

| ID | Severity | Finding | Evidence / impact |
|---|---|---|---|
| L-1 | Low (operational) | Production `scripts/workspace_auth_admin.py revoke-*` requires the proof key because it constructs `WorkspaceSessionStore`. With production configured but the key missing, `revoke-all` exits 1 instead of revoking; with the key configured it succeeds. | Fail-closed, no bypass. Revocation is unavailable precisely when production auth is misconfigured. Suggest a DB-only revocation path. |
| L-2 | Low (robustness) | Malformed keyring/proof inputs raise instead of cleanly failing closed: a non-integer keyring `version` makes `load_keyring`, `keyring_status` and proof verification raise `ValueError`; non-ASCII proof strings raise `UnicodeEncodeError`/`TypeError`. | Requires operator/DB-controlled bad data; no authorization bypass; publication/CLI can crash. Wrap parsing and return `AuthKeyConfigurationError`/false. |
| L-3 | Low (edge) | Explicit `ttl_seconds=float("nan")` is not rejected; in-memory sessions get a NaN expiry and never expire. The SQLite persistent store fails issuance on NaN, so production fails closed; the env path is integer-only. | Constructor-only API edge; no normal caller passes NaN. Add `math.isfinite`/hard validation in `_bounded_ttl`. |
| L-4 | Low (predicate mirroring) | Service's confirmation trust check strips `auth_method` while publication compares raw, so a tampered valid-proof row with `auth_method=" session "` is service-trusted (repeat reports success) but publication-blocked. | Direct DB-tamper only; fail-closed publication; no escalation. Align normalization in publication and service. |
| L-5 | Hardening (pre-existing) | `ToolExecutor`'s `dry_run` flag is not bound to adapter `dry_run`; direct `ToolExecutor(live_registry)` with default `dry_run=True` bypasses all gates. | Normal `AgentNodes` wiring is consistent; in-process code that can construct a live registry is already trusted. Recommended future hardening, not a #451 regression. |

No secret leakage or real approval/publication/provisioning was found. The new tests and probes used temporary stores/fake values only.

## 9. Residual limitations (documented, acceptable while real provisioning/publication are disabled)

- Legacy non-Workspace raw-confirmation path is gated, not removed; production refuses it. It must be removed or never used by a future real provisioner; a worker must select the trusted Workspace gate explicitly and fail closed for unknown runs.
- Production requires `SOWSPRINT_WORKSPACE_SESSION_DB` and a shared proof key (`SOWSPRINT_WORKSPACE_SESSION_KEY_FILE`, mode 600, or `SOWSPRINT_WORKSPACE_SESSION_SECRET`). No launch script sets them and none is configured in this checkout's default environment; a production deployment must add them before sign-in/writes work. The real Workspace store remains Revision 7 with no decisions or confirmations; this is acceptable while real provisioning/publication are disabled.
- Key rotation/retirement is manual; the key file is read per call. A key holder/DB writer with the key can forge provenance; protect the server, key and stores. In-process code can mint sessions/sign proofs by design.
- Bearer tokens are replayable by the same principal until expiry; no per-request nonce or automatic rotation. Sign-out/fresh sign-in/role changes/revocation/expiry invalidate.
- A recorded rejection still requires a new revision; synthetic fixtures keep legacy local semantics.
- Provisioning confirmation history is preserved in the DB but not shown in the current UI; decision history is shown.
- The new browser test does not click the provisioning confirmation form; service-level tests cover the actual supersede. Browser-created proofs in development use a process-random key, so that test cannot independently verify proof validity; the shared-key cross-process verification was covered separately.
- Full repository pytest was not rerun by this verification because the concurrent Phase 5.20A.1 Scenario B Revision 9 work owns live stores/tests; targeted suites and 127 independent checks (96 + 31) were run instead. Lead/CI should run the full suite.
- Low findings L-1..L-4 should be tracked; L-5 is a pre-existing hardening item. None blocks closure while real provisioning/publication remain disabled.

## 10. Recommendation

**Close Issue #451 as PASS WITH LIMITATIONS, keeping real approval/publication/provisioning blocked, provided the Low findings and operational items are tracked.** R-1, R-2, the production auth hardening and the UI supersede gap are independently verified; no High/Medium authorization bypass remains. If the team requires exact service/publication predicate equivalence or zero known low defects, fix L-4 and L-1..L-3 (small, non-security-critical) before closure; otherwise record them as follow-up for real-provisioning enablement.

**What remains blocked:** real Jira/Notion/Film provisioning and publication, `scripts/workspace_provision.py` live mode, and any real approval/rejection/confirmation/publication action. The legacy raw path remains disabled by default and must not be used by a real provisioner. No real decision or confirmation exists in the real Workspace (Revision 7; 0/0). Before enabling a real provisioner, configure the shared session DB and key, retire/avoid the legacy path, consume the trusted Workspace gate plus the separate session-bound provisioning confirmation, and address the Low findings (especially the revocation CLI and malformed-input robustness).

## 11. Evidence inventory

- Scratch scripts: `/tmp/phase520a_issue451_verify.py` (96 checks), `/tmp/phase520a_issue451_regression.py` (31 checks), `/tmp/phase520a_issue451_low.py` (malformed keyring/proof observations).
- Logs: `/tmp/verify451_probes_final.log`, `/tmp/verify451_regression.log`, `/tmp/verify451_low.log`, `/tmp/verify451_newtests.log`, `/tmp/verify451_units.log`, `/tmp/verify451_browser.log`, `/tmp/verify451_predicate_mismatch.log`, `/tmp/verify451_scriptcheck.log`.
- No production code, tests, fixtures or DB rows were changed by this verification; only this report and `/tmp` scratch were authored, apart from the transient SQLite WAL/SHM note in §7. No commit, external write, paid call or GitHub API was used.
