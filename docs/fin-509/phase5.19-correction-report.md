# Phase 5.19 addendum — B28 decision-history correction, corrected Revision 8 and separate pending audit preparation

**Bottom line.** The Phase 5.15 authority confirms that owner decisions **B10–B12 were first
applied in Revision 5** (user-facing, 1-based numbering). The historical Revision 8 candidate
(document SHA-256 `58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d`)
stated Revision 4 in Clause 7, `change_control`, the assumptions history and Schedule 2.
A deterministic B28 correction now produces a **new corrected Revision 8 candidate** with
canonical document SHA-256
**`c64efa0b59f360b724bc4b8acaf1d2b1e926a024cf38a02c099369dcd5f71023`**. The historical
candidate, its live `revision 8` row (rejected), audits 0021–0026, old Phase 5.19 results
and all protected inputs are preserved unchanged. The corrected candidate is **PENDING
owner authorization** for a separate paid audit; no live revision row was inserted and the
Workspace remains pinned to Revision 7.

**Execution boundary.** No paid LLM call, audit, audit-trail entry, approval, publication,
provisioning, Jira/Notion write, Film/verifier/customer contact or commit was made.
External writes: 0. The active v1.6.0 configuration and the Phase 5.19 protected input set
were not modified. All new work is uncommitted.

---

## 1. B28 finding

The old Revision 8 stated, in four represented history sites, that B10–B12 were first applied
in Revision 4. The Phase 5.15 report records the B10–B12 owner decisions and advances the
candidate to Revision 5; the owner-decision authority therefore is Revision 5. The likely
cause is a 0-based index / user-facing number mix-up: the internal `revision_index` for
Revision 5 is 4, while the user-facing number is 5. The corrected candidate uses the unified
user-facing number everywhere; the legacy `revision` field remains the 0-based index (7 for
Revision 8).

Only B10–B12 was wrong. B7–B9 (Revision 3), B13–B18 (Revision 6), B19–B25 (Revision 7) and
CF-01/CF-02 (Revision 8) were already consistent across the structured history and document
text. **B1–B6 are not represented** in the Revision 8 candidate or Schedule 2 history, so
there is no represented historical claim to correct. The old B22 authority text in the
Phase 5.17 report (and its historical Artifacts) also repeated the Revision 4 error; those
historical records were deliberately **not** edited. The corrected candidate supersedes the
history surface only for the new SHA.

### Corrected decision-application history (user-facing 1-based)

| Decision group | First applied | Internal index | Authority | Persists |
| --- | --- | --- | --- | --- |
| B7–B9 | Revision 3 | 2 | Phase 5.13 / B7–B9 owner decisions | Revision 8 and every later revision |
| B10–B12 | **Revision 5** | 4 | **Phase 5.15 / B10–B12 owner decisions** (historical B22/Rev7 text had the Revision 4 error) | Revision 8 and every later revision |
| B13–B18 | Revision 6 | 5 | Phase 5.16 / B13–B18 owner decisions | Revision 8 and every later revision |
| B19–B25 | Revision 7 | 6 | Phase 5.17 / B19–B25 owner decisions | Revision 8 and every later revision |
| CF-01 and CF-02 | Revision 8 | 7 | Phase 5.18 / CF-01 and CF-02 owner decisions | Revision 8 and every later revision |

The table is carried by Schedule 2 `revision_traceability.decision_application_history`,
the assumptions history sentence, `change_control`, Clause 7 and the rendered PDF/DOCX text.
The B28 checker also verifies the user-facing numbering contract: `revision_number` = 8,
`revision_index` = 7, legacy `revision` = 7, `revision_label` = `Revision 8`, and Schedule 2
`current_revision_number` = 8 / `current_revision_index` = 7.

## 2. New corrected candidate and SHA-256

Deterministic build entry point: `scripts/phase519_correction_build.py`. It reads the frozen
Phase 5.18 candidate, rebuilds the historical content in generation order from the frozen
Revision 7 fixture (preserving the PDF schedule order), applies only the B28 corrections and
re-renders the PDF/DOCX. The PDF is byte-deterministic (ReportLab invariant mode with the
historical creation timestamp preserved) and the DOCX zip is written with fixed timestamps.

| Artifact | SHA-256 |
| --- | --- |
| **Corrected canonical document** (`document_sha256`) | **`c64efa0b59f360b724bc4b8acaf1d2b1e926a024cf38a02c099369dcd5f71023`** |
| Corrected candidate JSON file | `6537192d4f1b48a8442e250562b642ee38f502cbe13348841bc156872befaf84` |
| Corrected PDF | `e447bab9c9b64f41db7523589a911798595b8f9b5742890208743156ea43d0e8` |
| Corrected Word (DOCX) | `b12f95457bac8b2c634603db72e0451121bfbb0f99a491f3e5dc214fe82b759f` |
| Corrected evidence block | `8cbfea70c46fea7a735914426f8a95f82dc3276fdf14a9a2933f66c6ff368a13` |
| Evidence overlay | `c5aa59527fe027ebc361e0545d7fab515b107c1f4a9d79d771d236d9e37ce542` |
| Corrected semantic-support matrix copy | `6950f779c812cf43035abe36128c8cc79735cde386fabc39aac59d9496b8ec51` |
| B28 checks artifact | `7cc51defa11779e142dc92e1f7b0328de861f57faf5f23410e8408994097bfa0` |
| B28 diff JSON / Markdown | `261a7607886e7497b1d45ab046fcd661f7a6f3ec876e096582bbb5159fa0ffc0` / `98866447d6e0e05770165f41357846a08678df1971babdb64bf99bb412fe6ad1` |
| Historical candidate JSON (unchanged) | `67fd8e03aa90a3e1e3955074ef8c67b4c5de0d5fb0ccf323cf9845772fec8fa2` |

The new candidate state is
`CANDIDATE_PENDING_OWNER_AUTHORIZATION_FOR_PAID_AUDIT`; it remains unaudited, unapproved,
unpublished, with `paid_audits_completed: 0`, `paid_calls: 0`, `external_writes: 0`,
`live_store_revision_row_inserted: false` and `workspace_revision_pinned: 7`.

A rebuild was repeated and reproduced the same JSON/PDF/DOCX hashes. The Word file is
gitignored by the repository's Office-document policy; the generated file is present locally
and its hash is recorded in the candidate and tests.

## 3. Diff: historical Revision 8 → corrected Revision 8

Only these four document leaf paths changed:

1. `/assumptions_and_dependencies[17]` — B10–B12 history sentence: `Revision 4` → `Revision 5`.
2. `/change_control` — both the owner-decision-record sentence and the history sentence:
   `Revision 4` → `Revision 5`.
3. `/clauses[6]/body` (Clause 7) — synchronized to the corrected `change_control`; the same
   two sites move to Revision 5.
4. `/schedules[1]/revision_traceability/decision_application_history[1]/first_applied_revision`
   — `Revision 4` → `Revision 5`.

The remaining top-level candidate changes are derived/metadata only: `document`,
`document_sha256`, `pdf`, `word_surface`, `phase`, `label`, `candidate_state`,
`owner_authorization_status`, `correction`, and the added B28 validation summary. The PDF
text diff is limited to the B28 history lines; the Word diff is limited to the B28 history
sentences and the Schedule 2 entry.

**Earlier CF-01/CF-02 changes are unchanged.** Clause 2, 3 and 5 bodies, the acceptance
process, compliance notes and Clause 7's CF sentences are byte-identical to the historical
Revision 8 candidate. The CF-02 statement count, B23 four-ground rule count, CF-01 rule count
and CF history count are equal before/after. B19–B25, Blueprint v1.4.0, commercial record
5.18A-1, the USD 480,000 value, payment schedule, 13 stories, 73 points and 16 weeks are
unchanged. See `phase5.19-correction-b28-diff.json` / `.md`.

## 4. Consistency evidence

- `phase5.19-correction-b28-checks.json` records the **old Revision 8 failing** the B28 check
  with 12 findings (4 wrong semantic sites and 8 rendered occurrences) and the **corrected
  candidate passing** with 0 findings. It also records the **stale active evidence failing**
  (2 occurrences) and the **corrected evidence passing**.
- The checker asserts the exact first-revision number for every decision group in structured
  Schedule 2 history, assumptions, `change_control`, Clause 7, compliance notes (checked as a
  surface), PDF text, Word text and evidence text. The negative test rejects an injected
  `Revision 4` for B10–B12 in the document, Schedule 2 and auxiliary text; it also rejects
  an off-by-one legacy revision field and mismatched user-facing numbering.
- `phase5.19-correction-evidence-overlay.json` records the exact replacement sentence, the
  active evidence/matrix/source SHA-256 bindings and the corrected evidence copy. The active
  fixtures remain byte-identical to the Phase 5.19 protected baseline; the corrected audit must
  consume the corrected evidence artifact.
- The corrected candidate validation retains the historical Phase 5.18/5.17 blocks and adds
  `validation.phase519_b28` with the passing B28 summary.

## 5. Zero-external-call runtime proof for the SOWB-9 dry-run

**Text versus runtime.** The plan fixture's text already declares zero external calls, zero
read calls and zero writes. That is a claim, not proof. Separately, the runtime guard was
installed and the real SOWB-9 dry-run paths were executed:

- `sowsprint.review.scenario_b.validate_jira_notion_plan` — plan validation.
- `sowsprint.review.scenario_b.dry_run_preview` — the preview called by the historical paid
  run scripts; 19 preview entries.
- `sowsprint.tools.executor.ToolExecutor.execute` with `dry_run=True` — executes all 19
  planned calls through the Jira/Notion connectors; 19 succeeded, 0 failed, all results
  `dry_run=True`, report `dry_run=True`, target `jira+notion`.

The guard instruments `socket` (connect/connect_ex/create_connection/DNS/sendto),
`http.client`, `urllib.request`, `httpx`, `requests`, `webbrowser`, and catches
`subprocess.Popen`, `os.system`, `os.exec` and `os.spawn` through Python audit hooks.
Playwright import is observed; a browser launch would also be a subprocess and is caught.
The plan contains only Jira and Notion tools, so no webhook route exists in the dry-run path.
**Observed counts were 0 in every category and there were no blocked events during the
dry-run.** The guard was independently self-tested in tests with a blocked
`socket.create_connection("127.0.0.1", 9)` attempt and a blocked `/bin/true` subprocess
attempt; both were refused before execution and were outside the dry-run observation.
Raw evidence: `phase5.19-correction-sowb9-dryrun-evidence.json` and
`phase5.19-correction-sowb9-dryrun.log`. Paid/network calls made by this proof: 0.

## 6. Separate configuration, pending budget and preflight blockers

**Configuration.** The active historical configuration remains v1.6.0 (SHA-256
`2e494b85cad74d2eb7bb91ccce74f5238a3cc2c3e1bd50dfaa0264b14361613f`) and is archived
byte-for-byte as `scenario-b/archive/controlled-live-config-v1.6.0.json`. A separate
**v1.7.0 pending** file was created:
`scenario-b/controlled-live-config-v1.7.0-pending.json` (SHA-256
`46427d37270f8ed177d2fd0cffec08decc9825379080937cda23f25f9a850ea1`). It is **not promoted
to effective** and authorizes zero calls. It is pinned to the corrected SHA
`c64efa0b...`, Blueprint v1.4.0, commercial record 5.18A-1, corrected evidence, group ID
`audit-group-106519d226d4b31c` (audit id `audit-e39b632e9843e9be`) and pre-assigned roles
(1 primary, 2 diagnostics). The proposed cap is USD 3.00; Legal, repair, regeneration, extra
audits, retries and integration calls are zero.

**Budget ledger.** Old Phase 5.19 spent **$0.087022** on the old SHA (audits 0021–0026);
total approved spend is **$15.186967** and the existing overall remaining is **$8.813033**.
The ledger gained one append-only pending/unspent record for
`SCENARIO-B-PHASE519-CORRECTION-REV8-THREE-CRITIC-AUDITS` with status
`PENDING_OWNER_AUTHORIZATION`, `critic_calls_authorised: 0`, `spent_usd: 0.0`,
`unspent: true`, cap USD 3.00, projected worst case USD 0.274037/call and USD 0.822111 for
3 calls (≤ cap and ≤ overall remaining). There is **no budget increase, no carry-over
assumption and no new paid spend**. Prior 14 attempts and the prior authorisation remain
byte-preserved; totals are unchanged. See `phase5.19-correction-budget.json` and
`phase5.19-correction-authorization-pending.json`.

**Preflight.** `phase5.19-correction-preflight.json` is `ready_for_live: false` with the
single prepared blocker `AUTHORIZATION_PENDING`. The gate blocks paid calls for:

1. a stale Phase 5.12C configuration or stale generation/repair/retry permissions being
   effective;
2. a missing, pending or non-effective authorization record;
3. an authorization SHA-256 or audit-group mismatch;
4. a displayed digest that does not equal the corrected candidate digest;
5. a phase cap other than USD 3.00, a projected worst case above the cap, or a cap above the
   existing overall remaining budget;
6. a failed B28 check, stale evidence, missing pending ledger record, or changed historical
   invariant.

Running `scripts/phase519_correction_preflight.py --live` returns exit code **2** and
refuses with `AUTHORIZATION_PENDING`, `paid_calls_made: 0` and `network_calls_made: 0`
(`phase5.19-correction-live-refusal.json`). Explicit negative tests cover the stale-config,
missing/pending/SHA/group, digest-mismatch and cap-exceeded blockers.

## 7. Historical preservation

`phase5.19-correction-historical-invariants.json` records before/after checks against
`phase5.19-correction-historical-baseline.json`: all are green.

- Old Revision 8 candidate JSON/PDF/DOCX and old Phase 5.19 rejected PDF/DOCX unchanged.
- Audits 0021–0026 unchanged; the audit trail still has exactly 26 entries.
- Live Scenario B revisions 1–8 unchanged; live `revision 8` remains the old rejected SHA;
  no corrected revision row was inserted.
- Workspace store remains at Revision 7 (current version 7; rows 1–7).
- Scenario A and main databases (`data/runs.db`, `data/clarifications.db`), Scenario B live
  databases and the Workspace store are byte-unchanged.
- Budget totals, the 14 attempts and the prior phase authorisation are preserved.
- All 487 non-budget files in the 488-entry Phase 5.19 protected baseline remain
  byte-identical (including the active v1.6.0 config, active semantic matrix and synthetic
  sources); the append-only budget ledger is the only permitted exception.

## 8. Owner decisions needed (open)

1. **Authorize or decline the paid audit of the corrected Revision 8 SHA
   `c64efa0b...`.** The pending authorization record is not an authorization. The owner must
   independently check the new SHA and the corrected history before a separate record can be
   marked `AUTHORIZED` with the matching SHA and group. Until then, `--live` is refused.
2. **Revision-number recording.** Live Revision 8 (rejected) and audits 0021–0026 belong to
   the old SHA `58982c82...`. The corrected candidate is labeled Revision 8 per the owner's
   instruction, but the live recording of the new SHA requires an explicit owner decision:
   either record the corrected SHA against the existing Revision 8 historical row only via
   an explicit owner decision (without modifying historical rows), or assign a new revision
   number. No live row has been inserted.
3. **Corrected evidence/fixture promotion.** The active semantic-support matrix and two
   synthetic source files still carry the historical Revision 4 sentence and are locked by
   the Phase 5.19 protected baseline. A corrected evidence block, semantic matrix copy and
   overlay exist and are pinned by the pending config. The owner should decide whether the
   future audit uses this overlay or whether a new fixture version is promoted after a
   separate decision.
4. **Configuration promotion.** v1.7.0 is a separate pending file; the active v1.6.0 remains
   historical. Promotion, and any change to the authorization record, is an owner action.

## 9. Verification and gaps

- New tests: **23 passed** in
  `test_phase519_correction_b28.py`, `test_phase519_correction_config.py`,
  `test_phase519_correction_dryrun.py`, `test_phase519_correction_history.py`.
- Existing targeted tests: **48 passed** in the Phase 5.15/5.17/5.18/5.19 suites,
  including the old Phase 5.19 effective-config, audit-outcome and 5.18 Revision 8 tests.
- Ruff passed on all new source/script/test files.
- Not run: the full test suite (deferred to lead/CI to avoid conflicting with the concurrent
  Issue #449 workspace/auth test work). The corrected paid-audit runner is **not** wired to
  consume the corrected evidence and is not implemented here; this addendum prepares the
  candidate, config, budget and preflight only. Running the historical Phase 5.19 run script
  for the corrected SHA would be incorrect and is blocked by the pending authorization.
- The legacy `scenario_b_rules` B22 history constant still encodes Revision 4 so the
  historical Phase 5.17/5.18 checks remain reproducible. A future corrected audit must use
  the B28 checker (which fails the old candidate and passes the corrected one), not the
  legacy B22 history check. The corrected candidate's retained validation block is historical
  metadata plus the new B28 summary.
- No commit was made; all changes are left uncommitted.
