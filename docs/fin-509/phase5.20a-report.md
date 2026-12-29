# Phase 5.20A — Offline preparation of Scenario B Revision 9

**29 December 2026 · Scenario B · TEST ONLY · prepared, not audited, not approved, not published, not provisioned.**

**Bottom line.** Revision 9 is prepared deterministically from the saved Revision 8 lineage. The new canonical document SHA-256 is `8de7fb5722441cc7e0d31fa7f7adebe3e5dc8d3ffa07b26e60a31347fe9e8868`. The parent is the saved Revision 8 (`58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d`, live row rejected) with snapshot digest `44cf6f11bc2ee5c4dd9132e02ae117f282eb7970d99b55a0983620fd4d268ff1` and primary audit `0022`. The B28 B10–B12 history correction is transferred and recorded as a separate source. CF-01/CF-02 remain first applied in Revision 8. Owner decisions OD-2 and OD-3 are applied; OD-4 answers both payment-trigger clarifications and records the OD-3 cure-period decision separately. B19 P6/M4 validation now fails closed. A pending v1.8.0 configuration, versioned 5.20A-1 commercial/evidence inputs, Critic request wiring, zero-call preflight and the v1.7 refusal record are prepared. **No paid call, audit, audit-trail entry, live revision row, approval, publication, provisioning, Jira/Notion/Film/verifier/customer contact or commit was made. External writes: 0.**

---

## 1. Execution boundary

- Phase 5.20A spend: **USD 0.00**. Paid LLM calls: **0**. Audits: **0**. Audit-trail entries added: **0**. Live revision rows added: **0**. Workspace remains Revision 7; the live Scenario B store remains at 8 revision rows / `current_version` 8.
- No approval, publication, provisioning, Jira/Notion write, Film/verifier call or customer contact. No commit. External writes: 0.
- The parallel Issue #451 work (`src/sowsprint/workspace/*`, `src/sowsprint/tools/executor.py`, `agents/nodes.py`, `provisioning.py`, workspace provisioning script and auth tests) was not modified.
- All new work is uncommitted. The report itself binds checks `cc9e9bf456eebed51fdf891651673ec894061c53c880c57a6b16b8a850ecf737`, preflight `7a12f737278463e2500df63622396f94f259a13f75ee33e488ae063ca8ee24b0`, provenance `1d2d9e6f729cc988f7f44fb10257aaa5ad74bb02a3bd6807228d8c27df7fbdc4` and request `2d9d8eafcdfcd98e94a157667d1f9ddba39bd4925d125bd91e0e6222e6c995c9`.

## 2. Revision 9 identity, parent and numbering

| Object | Value |
|---|---|
| Revision 9 canonical document SHA-256 | `8de7fb5722441cc7e0d31fa7f7adebe3e5dc8d3ffa07b26e60a31347fe9e8868` |
| Revision 9 candidate JSON file SHA-256 | `633e3be854e0e52b6ea8e65223dda2af5173a55d87cd5867a7272f00e6127562` |
| Revision 9 PDF SHA-256 | `157d5aea224f69258184f4f128b5767b64b76e9bf173ce3c3797b10371acdd11` |
| Revision 9 Word (DOCX) SHA-256 | `188eb2c8c45e15436bf1410ecf772f447ab34a726cbec37b37db06d6c1349cfd` |
| Saved parent Revision 8 document SHA-256 | `58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d` |
| Saved parent snapshot digest | `44cf6f11bc2ee5c4dd9132e02ae117f282eb7970d99b55a0983620fd4d268ff1` |
| Parent primary audit | `0022-audit-f2d51a2ab527fc2d` (group `audit-group-44cf6f11bc2ee5c4`) |
| Corrected intermediate Revision 8 SHA-256 | `c64efa0b59f360b724bc4b8acaf1d2b1e926a024cf38a02c099369dcd5f71023` (not audited, re-audit declined) |
| Revision 9 user-facing numbering | `revision_number` 9, `revision_index` 8, `revision_label` `Revision 9`, legacy `revision` 8 |
| Revision 9 snapshot digest | `523da1b7d3364509975fa8cd98d302d4a32f85cd9996a4f3663f84faef58a526` |
| Revision 9 audit group | `audit-group-523da1b7d3364509` |
| Pre-assigned audit id / plan hash | `audit-ddd8cfa5cb179281` / `248a4e4c1f76` |

The saved Revision 8 rejected row, its audits 0021–0026 and its group `audit-group-44cf6f11bc2ee5c4` are preserved. No new live revision row was inserted.

## 3. Owner decisions applied

### OD-1 — history and numbering

- Saved Revision 8 (`58982c82...`) remains REJECTED; audits 0021–0026 are unchanged.
- Corrected candidate `c64efa0b...` is preserved as an intermediate artifact; the owner declined a paid re-audit. The separate refusal record records zero calls and zero spend.
- Revision 9 is prepared against the saved Revision 8 parent with snapshot digest `44cf6f11...` and primary audit `0022`; user-facing number 9 / index 8 / label `Revision 9` is used in the document, Schedule 2, PDF, Word and candidate metadata.
- The B28 history correction is transferred and recorded as its own source; CF-01/CF-02 first application in Revision 8 is preserved.

### OD-2 — payment triggers and termination reconciliation

The approved clarification answer text is used verbatim for both requests and carried into the contract/commercial/evidence surfaces:

> For Scenario B, the six payment triggers in Clause 4.2 govern ordinary scheduled payments. On termination for convenience under Clause 15.2, Clauses 15.3–15.6 govern the final reconciliation and prevail solely for that purpose. The Supplier may invoice a positive reconciliation balance without the unfinished milestone having reached its scheduled acceptance trigger. Count only story points accepted in writing by the Customer for the unfinished milestone. Include eligible documented non-refundable third-party costs once, at actual cost. Retain the existing conditions for P1 and P6, the USD 480,000 limits on aggregate earned amounts and Net Invoiced, and the existing credit and refund rules. The reconciliation does not create a seventh scheduled payment, deem an unfinished milestone accepted or accelerate P6. A valid additional invoice is payable within 30 calendar days after receipt.

The six triggers P1–P6 govern ordinary scheduled payments; Clauses 15.3–15.6 govern the termination-for-convenience final reconciliation and prevail solely for that purpose. A positive final reconciliation balance may be invoiced regardless of whether an unfinished milestone's scheduled trigger was reached; pro-rata counts only story points accepted in writing; eligible documented non-refundable third-party costs are included once at actual cost; the reconciliation creates no seventh scheduled payment, does not deem a milestone accepted and does not accelerate P6; a valid additional invoice is payable within 30 calendar days after receipt. The absolute formulations (“Only the six triggers above release payment”, “No other trigger releases payment”, and the evidence variant “Only the six defined triggers release payment”) are removed from clause, Schedule 2, commercial and evidence surfaces.

**Control example (verified on Revision 9):** P1 and M1 invoiced/paid USD 120,000; M2 fee USD 96,000; 8 of 18 accepted points → USD 42,666.67; eligible costs USD 1,000; earned USD 163,666.67; additional invoice USD 43,666.67; P6 USD 0.

Synchronised surfaces: Clauses 4.1/4.3/4.4/4.5 and 15.3–15.6, `termination`, `payment_terms`, `payment_trigger_rule`, Schedule 2 `payment_terms`/`payment_trigger_rule`/`pro_rata_rule`/`termination_reconciliation`, commercial requirements 5.20A-1, evidence block, PDF and Word.

### OD-3 — Clause 15.1 cure period

Exact wording is used in Clause 15.1, the termination field, the executive summary, the Schedule 2 cure record and the evidence; the compliance note and assumptions summaries state the same rule:

> The 30-calendar-day cure period starts on the calendar day following documented receipt by the breaching party of a written notice identifying the material breach and the required remedy. The day of receipt is excluded. The cure period expires at 00:00 Europe/Berlin on the day immediately following day 30. Only if the breach remains uncured at expiry may the non-breaching party terminate by a separate written notice. Expiry does not automatically terminate the SOW. Clause 15.2 remains unchanged.

Deterministic boundary tests cover receipt versus send on different days, no confirmed receipt, the 30th-day expiry, weekends, the Europe/Berlin DST change, a timely cure and no automatic termination (7 tests in `tests/test_phase520a_cure_period.py`).

### OD-4 — clarifications and provenance repair

Both current Revision 8 requests were answered with the exact OD-2 text and remain linked to the consolidated finding `REV8-FINDING-01`. Their previous values (`source_revision=0`, empty `origin`, status `open`) are preserved in the append-only `clarification_provenance` table and in the provenance artifact. The OD-3 decision is separately recorded for `REV8-FINDING-02` from diagnostic audit 0024. `applied_revision=9` and verification were recorded only after the Revision 9 text was verified applied. No customer contact.

| Request | Source audit | Finding | Before | After | Verification |
|---|---|---|---|---|---|
| `clar-44a952d9f2e239bf` | Revision 8, primary audit 0022 | `REV8-FINDING-01` | open, source_revision 0, origin empty, applied_revision 0 | answered, source_revision 8, non-empty origin, applied_revision 9 | Revision 9 document and evidence verified; originals retained in provenance |
| `clar-794216999d1297a9` | Revision 8, diagnostic audit 0024 | `REV8-FINDING-01` | open, source_revision 0, origin empty, applied_revision 0 | answered, source_revision 8, non-empty origin, applied_revision 9 | Revision 9 document and evidence verified; originals retained in provenance |
| separate OD-3 record | Revision 8, diagnostic audit 0024 | `REV8-FINDING-02` | no request existed | provenance event `owner_decision_recorded` | verified against Clause 15.1 and revision 9 text |

The clarification database remains 16 rows and zero open requests; all 14 other rows are preserved. Provenance artifact: `docs/fin-509/phase5.20a-clarification-provenance.json` (`ok: True`).

The clarification-creation path now accepts source revision and audit/finding origin at creation (`ClarificationStore.request_from_finding` / `requests_from_findings` and `scenario_b_clarifications.record_finding_clarifications`), and appends a provenance history event when an answer is applied. Tests cover the fixed creation path and history preservation.

## 4. Diff and rendered surfaces

- Full document diff: `docs/fin-509/phase5.20a-revision-9-diff.json` and `.md`.
- Changed clauses: 4, 7 and 15. Changed fields: assumptions_and_dependencies, change_control, compliance_notes, executive_summary, revision_index, revision_label, revision_number, schedules, termination. No unintended changes; the payment schedule, acceptance process, total value, liability, retention and Blueprint v1.4.0 are unchanged (13 stories, 73 points, 16 weeks, 4 milestones).
- PDF consistency: `True`; Word surface and PDF are byte-deterministic on rebuild (see checks).
- Schedule 2 is regenerated from the 5.20A-1 structured commercial record and written separately as `docs/fin-509/phase5.20a-revision-9-schedule-2.json`.

## 5. Deterministic checks and B28 transfer

- Revision 9 check set: `ok: True`. B28 history check on Revision 9: `ok: True`. Saved Revision 8 B28 check: `ok: False` (expected failure); corrected intermediate B28 check: `ok: True`.
- Existing deterministic gates re-run on Revision 9 with the 5.20A-1 commercial record, versioned semantic matrix and updated evidence: commercial-record validation, text fields, semantic support, consistency, Phase 5.16/5.17/5.18 checks and the composite live-document validation all pass.
- Deterministic rebuild: document round-trip, PDF SHA and DOCX SHA all reproduce (true). The semantic matrix supports all 56 claims.
- Stale evidence findings: 0; stale document findings: 0; old B10–B12 Revision 4 histories are absent from Revision 9 surfaces; B28 is recorded as the separate source of the B10–B12 Revision 5 correction, and CF-01/CF-02 remain Revision 8.

## 6. B19 P6/M4 validation fix and responsibility boundary

`scenario_b_rules.termination_reconciliation` now calls `validate_final_acceptance_state` before any monetary result is computed. A contradictory `final_acceptance=True` or `acceptance_pack_transfer_conditions_met=True` with M4 absent raises `ValueError`; the public `p6_eligibility` eligibility/commercial gate enforces the same rule. P6 cannot be earned without accepted M4. The attached PR #450 test passes 7/7, including the two contradictory-final-acceptance cases.

Responsibility boundary: the reconciliation/eligibility gate is the last deterministic defence against inconsistent billing state. The upstream workflow still owns the creation of Final Acceptance and pack-transfer evidence; no workspace code was modified in this phase. The validation is symmetric in the in-flight M2 case and the M4-not-accepted case, and both the primary helper and the public eligibility gate reject the contradictory states. The saved parent 5.18A-1 record reproduces the old two-flag P6 defect (USD 72,000); both contradictory parent states now raise `ValueError`.

## 7. Configuration, evidence and Critic request

- Pending configuration: `docs/fin-509/scenario-b/controlled-live-config-v1.8.0-pending.json` (`939e223d9cc3a97d21f88c74a234edc2ff78c86633316d4b25f83508ae84812c`), version 1.8.0, pending owner authorization, zero calls authorized, pre-assigned group `audit-group-523da1b7d3364509` (one primary and two diagnostics), provisional cap USD 3.00, no inherited permissions. The active v1.6.0 and inactive v1.7.0 files are preserved.
- v1.7 refusal: `docs/fin-509/phase5.20a-v1.7-refusal.json` — decision `OWNER_DECLINED`, zero calls authorized, zero spent, corrected SHA `c64efa0b...`, group `audit-group-106519d226d4b31c`.
- Versioned commercial requirements: `docs/fin-509/scenario-b/commercial-terms-v5.20A-1.json`; versioned semantic matrix: `docs/fin-509/scenario-b/semantic-support-matrix-v5.20A-1.json`; evidence block: `docs/fin-509/phase5.20a-evidence.txt` (`33b8645f6d92a2accfaa064281f4952a7d8370608189d9dfd30620af158b7951`).
- Actual Critic request: `docs/fin-509/phase5.20a-critic-request.json` (3 messages, request hash `44c20f5b698aeb3f55a1870e8ab76128aa9716df696e31a54ec92a86ebebed2b`). It was built with the v1.8.0 configuration, Revision 9 candidate, 5.20A-1 commercial record, revised semantic matrix and updated evidence. Request checks: `ok: True`; stale commercial formulations: `[]`. The request contains the updated Clauses 4 and 15 wording, the B28-corrected history and the revised evidence chunks.
- Projected worst case: USD 0.286583/call and USD 0.859749 for three calls, within the USD 3.00 provisional cap and the existing overall remaining budget.

## 8. Zero external calls

- SOWB-9 runtime guard evidence refreshed: `docs/fin-509/phase5.20a-sowb9-dryrun-evidence.json` — 19 planned/executed dry-run calls, 0 observed external calls, 0 observed external writes, guard observed zero. The actual request-building test also ran under the runtime network probe and observed zero.
- No model or network call was made by any Phase 5.20A build/prepare/preflight script; the live path refuses with `AUTHORIZATION_PENDING` and 0 paid/network calls.

## 9. Preflight and live refusal

- `docs/fin-509/phase5.20a-preflight.json`: `ready_for_live: False`, blockers `['AUTHORIZATION_PENDING']`. It blocks stale Phase 5.12C/v1.6/v1.7 configurations, missing/pending authorization, candidate/evidence digest or group mismatch, cap exceedance, stale evidence, missing refusal record, invalid request and changed historical invariants.
- `scripts/phase520a_preflight.py --live` exits 2 and records `AUTHORIZATION_PENDING` with `paid_calls_made: 0` and `network_calls_made: 0` in `docs/fin-509/phase5.20a-live-refusal.json`.

## 10. Budget

| Item | USD | Status |
|---|---|---|
| Approved total budget | 24.00 | unchanged |
| Total approved spent | 15.186967 | unchanged |
| Total approved remaining | 8.813033 | verified exactly |
| Allowed additional now | 0.00 | no authorization |
| Phase 5.20A spend | 0.00 | no paid call |
| v1.7 corrected Revision 8 refusal | 0.00 | declined, zero calls |
| Phase 5.20B provisional cap | 3.00 | not authorized, not spent |

The append-only budget ledger was not modified: 14 attempts and 2 phase authorisations remain byte-identical. No budget increase and no carry-over.

## 11. Historical preservation

- `active_commercial_518_preserved`: True
- `artifacts_unchanged`: True
- `audits_0021_0026_present`: True
- `audits_unchanged`: True
- `budget_totals_and_ledger_unchanged`: True
- `budget_unchanged`: True
- `clarification_no_open_requests`: True
- `clarification_provenance_ok`: True
- `clarification_row_count_16`: True
- `configs_unchanged`: True
- `corrected_evidence_519_preserved`: True
- `databases_unchanged`: True
- `fourteen_other_clarification_rows_unchanged`: True
- `history_preserved_by_provenance`: True
- `live_store_8_rows_current_version_8`: True
- `old_rev8_live_row_rejected`: True
- `scenario_b_live_unchanged`: True
- `two_target_clarification_rows_answered_applied_9`: True
- `v160_active_and_archived_preserved`: True
- `v170_pending_preserved`: True
- `workspace_rev7`: True
- `workspace_unchanged`: True

All checks: `ok: True`; errors: `[]`. The only allowed change is the OD-4 repair of the two clarification rows plus the append-only provenance table. Old Rev8, the corrected intermediate, audits 0021–0026, live rows 1–8, Workspace Revision 7, Scenario A/main databases, budget, v1.6/v1.7 files, active 5.18A inputs and the 5.19 corrected-evidence artifact are unchanged.

## 12. Tests and lint

- Attached `tests/test_pr450_termination_reconciliation.py` (verbatim): **7/7 passed**.
- New Phase 5.20A suites: **41 passed** across `test_phase520a_revision9.py`, `test_phase520a_clarifications.py`, `test_phase520a_config.py`, `test_phase520a_history.py` and `test_phase520a_cure_period.py` (34 tests) plus the attached 7.
- Targeted Scenario B / Phase 5.19 / adjacent Workspace and remediation regression set: **315 passed** (315 collected across the listed suites; full suite not run).
- `ruff check .`: all checks passed. The attached verbatim test has a per-file `C408` ignore so it remains byte-verbatim.
- Full repository test suite deferred to the lead/CI; browser/Playwright suites, live verifier and real integrations were not run.

## 13. What awaits owner authorization

1. Independently verify the Revision 9 document SHA-256 `8de7fb5722441cc7e0d31fa7f7adebe3e5dc8d3ffa07b26e60a31347fe9e8868`, the parent binding `44cf6f11...`/`0022`, the v1.8.0 configuration, the 5.20A-1 commercial/evidence inputs and the pending cap of USD 3.00.
2. Authorize or decline exactly one primary and two diagnostic Critic audits on the same Revision 9 input with group `audit-group-523da1b7d3364509`; the prepared authorization record is pending and authorizes zero calls.
3. Only after a separate owner authorization record exists may a paid audit run. The v1.7 corrected Revision 8 re-audit remains declined; no live row, approval, publication, provisioning or integration is authorized by this report.

## 14. Gaps / deferrals

- The paid Revision 9 audit itself is not run and no paid-audit runner is enabled; the v1.8 configuration is pending.
- No live revision row was inserted; Workspace remains pinned to Revision 7. Existing liveness decisions remain with the lead/owner.
- Issue #451 continues in parallel; no workspace/executor/auth files were changed for this phase.
- Full test suite and browser suites were not run; the targeted suite and full repository ruff check passed.

## Artifacts

- Candidate JSON: `docs/fin-509/phase5.20a-revision-9-candidate.json`
- Candidate PDF: `docs/fin-509/phase5.20a-revision-9-candidate.pdf`
- Candidate Word: `docs/fin-509/phase5.20a-revision-9-word.docx`
- Schedule 2: `docs/fin-509/phase5.20a-revision-9-schedule-2.json`
- Diff JSON / Markdown: `docs/fin-509/phase5.20a-revision-9-diff.json`
- Checks: `docs/fin-509/phase5.20a-checks.json`
- Historical repro / invariants: `docs/fin-509/phase5.20a-historical-repro.json`
- Evidence: `docs/fin-509/phase5.20a-evidence.txt`
- Config v1.8.0 pending: `docs/fin-509/scenario-b/controlled-live-config-v1.8.0-pending.json`
- Authorization pending: `docs/fin-509/phase5.20a-authorization-pending.json`
- v1.7 refusal: `docs/fin-509/phase5.20a-v1.7-refusal.json`
- Budget: `docs/fin-509/phase5.20a-budget.json`
- Preflight: `docs/fin-509/phase5.20a-preflight.json`
- Live refusal: `docs/fin-509/phase5.20a-live-refusal.json`
- Critic request: `docs/fin-509/phase5.20a-critic-request.json`
- Clarification provenance: `docs/fin-509/phase5.20a-clarification-provenance.json`
- Owner decisions: `docs/fin-509/phase5.20a-owner-decisions.json`
- SOWB-9 runtime evidence: `docs/fin-509/phase5.20a-sowb9-dryrun-evidence.json`

