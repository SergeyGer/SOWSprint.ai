# Scenario B — Phase 5.20A1 corrected Revision 9 build report

**Date:** 2026-12-30 · **Phase:** 5.20A1 · **Scope:** offline correction of PR #452 defects; TEST ONLY synthetic fixture.

**Status:** corrected Revision 9 build prepared; **NOT audited, NOT approved, NOT published, NOT provisioned, NOT inserted into the live store.** The old Phase 5.20A candidate `8de7fb57…` and audit group `audit-group-523da1b7d3364509` remain preserved as the intermediate negative example with **zero paid calls**. The v1.9.0 config is **pending** and authorizes **0 calls now**. The future Phase 5.20B cap is **USD 3.00** (one primary + two diagnostic Critic calls), but no permission is inherited and no calls are authorized by this report.

## 1. New corrected build identity

| Item | Value |
|---|---|
| Build ID | `scenario-b-revision-9-build-5.20A1-d61262794521` |
| User-facing revision | **Revision 9 / index 8** (unchanged) |
| Document SHA-256 | `6896fba83059bc202a3c32791977a00b76dab9ec65ecd3cc68d77783eae3c7dc` |
| Candidate JSON file SHA-256 | `c40640f504d3e498542a123e1c6545587b83616fb0e1eb0cdd9f0d7d644c1aa5` |
| PDF SHA-256 | `2b2ae94df3b5daefb4a565312f90cae10964ac76b97344531d89493be94035dc` |
| Word SHA-256 | `0b21b84dc220c7f2b2aff7238ea95cffc19842cd04d3a737eb788708ed121d8a` |
| Snapshot digest | `d61262794521a6cd3c266f4dbe693add299ec5638f2aec21c22f8f9d0bfb5e85` |
| Audit group (pre-assigned) | `audit-group-d61262794521a6cd` |
| Config | `docs/fin-509/scenario-b/controlled-live-config-v1.9.0-pending.json` (`d777bd419736ac776d60ae6b7aafbffc74a6804ed6dd245b14987c1f5450817b`) |
| Commercial record | `5.20A1-1` (owner-decision record `5.20A-1`; historical `5.18A-1`) |
| Critic request SHA-256 | `1d455c9ea375cb29e8760bcbe48ae8a16cfe51466f2d4252e7bec949cbd7870e` |
| Projected worst case | USD 0.28657 per call; USD 0.85971 for three calls (within USD 3.00 cap) |
| Audit plan | 1 primary + 2 diagnostics pre-assigned; sessions phase520b-live-1/2/3 |
| Paid calls / audits / live rows | 0 / 0 / 0 |

New artifacts: `phase5.20a1-revision-9-candidate.json`, `.pdf`, `-word.docx`, `-schedule-2.json`, `-snapshot.json`, `-critic-request.json`, `-checks.json`, `-historical-repro.json`, `-historical-invariants.json`, `-authorization-pending.json`, `-budget.json`, `-preflight.json`, `-live-refusal.json`, `-revision-9-diff.json/.md`, `-sowb9-dryrun-evidence.json/.log`, `-old-candidate-negative-repro.json/.txt`, `-evidence.txt`.

## 2. P0.1 — duplicate 5.5A / B24 fixed at the source

- Clause 5 now contains exactly **one** complete `5.5A Final deemed acceptance.` paragraph with the B23 repeated-rejection ground, the ten-Business-Day Final Acceptance review period, the Clause 5.4 correction/re-review rules, and the consequences for Hypercare, Warranty and `the release of P6`. It also keeps exactly **one** B24 acceptance-pack sentence and the complete SOWB-9 policy prohibiting every external call, including read-only, and every external write.
- Counts are **1 / 1 / 1** (5.5A / B23 link / B24 sentence) in the structured document, PDF, DOCX and actual Critic request; the complete SOWB-9 policy and read-only prohibition are present once.
- A universal uniqueness checker (`scenario_b_clause_uniqueness.py`) validates top-level clauses, numbered paragraphs/subclauses, heading signatures and subparagraph letters. It runs on the structured document **before rendering**, then on the PDF text, DOCX text and the actual Critic request. Duplicate numbered units are rejected before any paid call.
- The sync generator cause is fixed by an idempotent current branch that replaces duplicated 5.5A paragraphs with the one approved complete paragraph and removes duplicated B24/CF-02 sentences. Historical documents were not edited.

## 3. P0.2 — sync idempotency

- `synchronise_scenario_b_commercial_text` has a current 5.20A1 branch for the corrected commercial record. Three sequential syncs on the prepared document report `changed: []` and return a byte-identical document; revision number/index/label, clauses 4/5/7/15, `change_control`, `termination`, OD-2, OD-3 and B28 history are preserved.
- The legacy 5.15–5.18 branch now explicitly rejects Revision 9 **before modifying** the document (`ValueError`), so it cannot downgrade 9→8/index 8→7 or restore old cure wording. Historical sync tests for Revisions 4–8 remain green.
- The current builder/export path applies the idempotent branch after the Revision 9 document is built.

## 4. P1.1 — Schedule 2 owner-decision versions

- Schedule 2 now visibly shows **current** `owner_decision_record_version: 5.20A-1` and `current_owner_decision_record_version: 5.20A-1`, with a separate `historical_owner_decision_record_version: 5.18A-1` and a version-history list. OD-2/OD-3 remain traceable.
- The generator in `scenario_b_fixtures.py` was fixed for the corrected `5.20A1-1` record while preserving the historical output for the frozen `5.20A-1` input.
- Verified in JSON, PDF (`Current owner decision record version: 5.20A-1`, `Historical owner decision record version: 5.18A-1`), DOCX and Critic request.

## 5. P1.2 — Critic request reproducibility and pre-call verification

- One canonical builder (`scenario_b_revision9_a1.build_critic_request`) deep-sorts the document/input object keys and uses one canonical serializer (`sort_keys=True`, `ensure_ascii=False`, fixed separators `", "` / `": "`). The request hash is unchanged when document or input key insertion order is reversed.
- `critic_request_sha256` is frozen over canonical request JSON. A pre-call verifier compares the prepared request hash to the frozen reference and separately checks provider/model/max-tokens (`openai` / `gpt-6.1-terra` / 12,000), schema, node, message count, and absence of session IDs from the shared fingerprint.
- The actual request contains updated OD-2/OD-3/B28 wording and no stale formulations (`B10 to B12 were first applied in Revision 4`, old 30-day cure wording, old payment exclusivity wording). Request artifact checks are green.

## 6. Rebuild, diff and historical preservation

- Full diff is at `phase5.20a1-revision-9-diff.json/.md`: changes vs saved rejected Revision 8 include clauses 4, **5** (the corrected duplicate removal), 7 and 15 plus derived fields; the intermediate candidate is also diffed.
- Historical preservation check is green: old Rev8 (audits 0021–0026), corrected intermediate `c64efa0b…`, all old `phase5.20a-*` artifacts, v1.6/v1.7/v1.8 configs, old commercial/matrix/evidence files, live store 8 rows / current_version 8, Workspace Revision 7, Scenario A/main DBs, both audit groups, budget ledger (14 attempts / 2 phase authorizations) and the 16 clarification rows are unchanged. The clarification DB was read only; OD-4 was already applied and no row was rewritten.
- Old intermediate preserved: document `8de7fb57…`, candidate file `633e3be8…`, group `audit-group-523da1b7d3364509`, snapshot `523da1b7…`, request SHA `44c20f5b…`; zero paid calls.

## 7. Tests and lint

| Check | Result |
|---|---|
| Attached `test_pr452_revision9_consistency.py` on new candidate | **12 passed** |
| Attached test with `SOWB_CANDIDATE`/`SOWB_CRITIC_REQUEST` pointing to old candidate | **3 passed, 9 failed** (preserved negative behavior) |
| Attached `test_pr450_termination_reconciliation.py` | **7 passed** |
| New `test_phase520a1_*` suite (uniqueness, sync, Schedule 2, request, build, preflight) | **24 passed** |
| Targeted Phase 5.20A/5.18/5.17 regression | **47 passed** |
| Earlier Revision 4–6 + fixture regression | **75 passed** |
| Additional Scenario B workflow/rules/commercial/clarification regression | **53 passed** |
| OD-2 control example | pro-rata 42,666.67; earned 163,666.67; additional invoice 43,666.67; P6 0 |
| P6/M4 validation | 7/7 |
| Ruff on all modified/new files | **All checks passed** |

Full repository test suite was intentionally not run in this phase; it may be deferred to the lead/CI. The attached 12/12, attached 7/7, new tests and targeted regressions above were run.

## 8. Zero external-call runtime evidence

- SOWB-9 dry-run: **19/19** planned operations executed in dry-run, **0 external calls**, **0 external writes** including read-only; runtime guard observed zero DNS/HTTP/socket/requests/httpx/urllib/subprocess events. See `phase5.20a1-sowb9-dryrun-evidence.json` (`6ffbb22f…`) and `.log`.
- Preflight re-validates the actual JSON document digest, PDF/DOCX file hashes and extracted numbered text, the actual request hash and the Clause 5 counts before any paid path; it is blocked with `AUTHORIZATION_PENDING`, and `--live` refused and wrote `phase5.20a1-live-refusal.json` with 0 paid calls, 0 network calls, 0 audit-trail entries and 0 live rows.
- No paid LLM call, audit, audit-trail entry, live revision row, approval, publication, provisioning, Jira/Notion/Film/verifier/customer contact, external write or commit was made.

## 9. Budget and authorization

- Spent: **USD 15.186967**; remaining: **USD 8.813033**; allowed additional now: **USD 0.00**; future Phase 5.20B provisional cap: **USD 3.00**; projected worst case: **USD 0.85971**. Budget ledger unchanged.
- Pending authorization: `SCENARIO-B-PHASE520B-REV9A1-THREE-CRITIC-AUDITS`, status `PENDING_OWNER_AUTHORIZATION`, zero calls authorized, one primary + two diagnostics pre-assigned, no inherited permissions.
- Owner must separately authorize the exact corrected document SHA-256, build ID, snapshot, audit group and v1.9.0 config, within USD 3.00. Until a separate `AUTHORIZED` record with those values exists, the live path remains refused. The old v1.8 group/permission is not inherited. Legal, repair, regeneration, retry, publication, provisioning and extra audits remain unauthorized.

## 10. Gaps / limitations

- No paid audit was performed, by design; document quality is **not** audited and this report is not an approval.
- Full test suite not executed here (lead/CI).
- The preflight currently blocks the pending v1.9.0 record; a future owner-authorized runner would need a new authorized record and its own pre-call gate.
- The negative example remains for audit trail: old candidate has 3 duplicated 5.5A paragraphs and old Schedule 2 shows `5.18A-1` under the current-version label; its legacy sync now refuses Revision 9 rather than multiplying the defect.
