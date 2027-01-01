# Phase 5.20B · Revision 9 · Attempt 02 — final report

**Verdict: Revision 9 remains REJECTED after Attempt 02.** Three paid Critic calls completed
(`gpt-6.1-terra`/OpenAI, no retries, no network errors), but the owner-authorised all-three-pass
gate failed: all three audits completed with **document quality FAIL**. The primary and diagnostic
1 rejected Candidate Acceptance because of the blocking Schedule 1 Definition of Done conflict; the
diagnostic 2 accepted Candidate Acceptance while still recording quality FAIL. Workspace status is
**Review required**, human approval is **NOT_REQUESTED**, and publication is **NOT_ELIGIBLE**.
No further paid call, retry, repair, regeneration, approval, publication, provisioning, Jira,
Notion, Film, verifier or customer contact was made.

## 1. Authorization and frozen inputs

- Authorization: `SCENARIO-B-PHASE520B-REV9A1-ATTEMPT-02` (Attempt 02; separate from the closed
  `SCENARIO-B-PHASE520B-REV9A1-THREE-CRITIC-AUDITS`).
- Frozen Revision 9 / internal index 8; document SHA-256 `6896fba83059bc202a3c32791977a00b76dab9ec65ecd3cc68d77783eae3c7dc`; snapshot digest
  `d61262794521a6cd3c266f4dbe693add299ec5638f2aec21c22f8f9d0bfb5e85`; audit group `audit-group-d61262794521a6cd`.
- Critic `gpt-6.1-terra`/OpenAI, 12,000 output tokens per call, one pre-assigned primary and two
  diagnostics in separate sessions. One shared USD 3.00 Phase 5.20B cap; Attempt 02 adds no cap.
- Paid calls made: **3**. Retries: **0**. Legal calls: **0**. Repair cycles: **0**. Full
  regenerations: **0**. External writes: **0**.
- No paid call, external write or store mutation was made by this finalization step. The live
  Scenario B store and audit trail were treated read-only.

## 2. Attempt history (both attempts retained)

| Attempt | Authorization | Audit entries | Outcome | Quality | Cost |
|---|---|---|---|---|---|
| Attempt 01 | `SCENARIO-B-PHASE520B-REV9A1-THREE-CRITIC-AUDITS` | `0027-freeze-audit-354afa7fe7b5483d`, `0028-audit-354afa7fe7b5483d` | audit execution **ERROR** — Critic call failed | **Audit not completed. Document quality not assessed.** (placeholder 0.0 excluded; no findings inferred) | USD 0.00 |
| Attempt 02 | `SCENARIO-B-PHASE520B-REV9A1-ATTEMPT-02` | `0030-audit-354afa7fe7b5483d` (primary), `0032-audit-354afa7fe7b5483d` (diagnostic 1), `0034-audit-354afa7fe7b5483d` (diagnostic 2) | all three execution **PASS**, all three quality **FAIL**; Revision 9 rejected | **Document quality FAIL** | USD 0.089363 |

Attempt 01's original row and original audit report are preserved in the append-only attempt
history and in revision row 9's `attempt_history`; no Attempt 01 record was deleted. Attempt 01 is
excluded from every quality, agreement and correction statistic. Its exact statement is
"Audit not completed. Document quality not assessed." (`Аудит не завершён. Качество документа не
оценено.`), and its zero quality placeholder is not compared with Attempt 02.

## 3. Attempt 02 — exact results

| # | Role | Entry | Execution | Quality | Raw → calibrated | Grounding | Hallucination | Findings | Blocking / advisory | Candidate Acceptance |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | primary | `0030-audit-354afa7fe7b5483d` | PASS | FAIL | 0.68 → 0.70 | 1.0 | 0.0 | 1 | 1 / 0 | REJECTED |
| 2 | diagnostic 1 | `0032-audit-354afa7fe7b5483d` | PASS | FAIL | 0.70 → 0.70 | 1.0 | 0.0 | 1 | 1 / 0 | REJECTED |
| 3 | diagnostic 2 | `0034-audit-354afa7fe7b5483d` | PASS | FAIL | 0.82 → 0.90 | 1.0 | 0.0 | 2 | 0 / 2 | ACCEPTED |

All three: `findings_complete=true`, `degraded=false`, mandatory checks complete, 17 clauses
checked, 6 deterministic check groups completed, `finish_reason=stop`. Five-status outcome:
audit execution **PASS**, document quality **FAIL**, Candidate Acceptance **REJECTED** (the
revision-level recorded verdict), human approval **NOT_REQUESTED**, publication **NOT_ELIGIBLE**.
`final_success=false`, outcome `REJECTED_CANDIDATE`, revision status **rejected**.

## 4. Consolidated findings

**REV9-A2-FINDING-01 — high, blocking, scope_drift — new regression introduced by Revision 9.**
Sources: primary `0030` (high), diagnostic 1 `0032` (high), diagnostic 2 `0034` (medium, advisory).
Schedule 1's Definition of Done requires the final revision to be Revision 8 while the audited
candidate and Schedule 2 revision traceability identify Revision 9; Clause 5.1 applies that
engagement-wide Definition of Done to M4 and Final Acceptance. The item was correct in Revision 7
(index 6/number 7/'Revision 7') and Revision 8 (index 7/number 8/'Revision 8'), and became stale
when Revision 9 advanced to index 8/number 9/'Revision 9' without updating the DoD. Counted once
across three occurrences.

**REV9-A2-FINDING-02 — medium, advisory, ambiguity — newly detected existing wording.**
Source: diagnostic 2 `0034` only. Clause 6.2 calls the Severity 1 response and restoration times
"targets" while Clause 6.6 says the incident-response and restoration obligations remain in force.
The Clause 6 body is identical in Revisions 7, 8 and 9; it was not reported by the earlier audits.
It is non-blocking but remains an owner/legal question.

The shared DoD finding is not double-counted; the unique total is **2**. Full descriptions,
locations, contract quotes, evidence, proposed actions and origin evidence are in
`phase5.20b-attempt02-findings-consolidated.json`/`.md`.

## 5. Comparison, discrepancy and reproducibility

- Execution: 3/3 complete and PASS; quality FAIL unanimous; no technical failure.
- Candidate Acceptance: REJECTED / REJECTED / ACCEPTED — split despite the same frozen revision.
- Shared DoD defect: found by all three, severity high/high/medium.
- Clause 6.2/6.6 ambiguity: diagnostic 2 only; primary and diagnostic 1 silent.
- Finding counts: 1 / 1 / 2. Pairwise normalized (issue-family) Jaccard:
  1–2 = 1.0, 1–3 = 0.5, 2–3 = 0.5. Literal finding-fingerprint Jaccard: 0.0 for all pairs
  (paraphrased wording). Description-token Jaccard: 0.478261 / 0.25 / 0.333333.
- Reproducibility: execution and the quality-FAIL verdict reproduce; the DoD defect reproduces;
  detection of Clause 6.2/6.6 and the acceptance/severity verdict do not. One three-call attempt is
  not a statistical sample.
- Judge divergence is not dismissal: no finding is classified as a false positive. The owner must
  resolve OD-A2-1 (DoD/Revision 9 variation), OD-A2-2 (Clause 6 obligations vs targets) and OD-A2-3
  (whether any further cycle is authorised). Details are in
  `phase5.20b-attempt02-discrepancy-analysis.json`/`.md` and `phase5.20b-attempt02-audit-comparison.json`/`.md`.

## 6. Cost, tokens and budget

| # | Prompt | Completion | Cached | Cost USD |
|---|---|---|---|---|
| 1 (primary) | 58,207 | 1,832 | 0 | 0.067367 |
| 2 (diagnostic 1) | 58,207 | 1,400 | 58,204 | 0.009913 |
| 3 (diagnostic 2) | 58,207 | 1,834 | 58,204 | 0.012083 |
| **Total** | **174,621** | **5,066** | **116,408** | **0.089363** |

Model/provider: actual `gpt-6.1-terra` / `openai` on every call; actual model equals requested
model. Phase 5.20B spent **USD 0.089363 of USD 3.00** (remaining USD 2.910637); overall approved
spend **USD 15.27633**; overall remaining **USD 8.72367**. Budget ledger attempts: **18**
(14 historical + Phase 5.20B Attempt 01 USD 0.00 + 3 Attempt 02 calls). No cap was added.

## 7. Audit trail and record preservation

- Audit entries present: **0001–0034**. The complete Attempt 02 set is 0029 (freeze, primary),
  0030 (audit, primary), 0031/0032 (freeze/audit, diagnostic 1), 0033/0034 (freeze/audit,
  diagnostic 2). Attempt 01 entries 0027/0028 remain intact.
- Entries **0001–0028 are unchanged**; 0029–0034 were appended. Revision rows 1–8, the old
  candidates (including Revision 7/8 rejected candidates and Revision 9 candidate JSON/PDF/Word),
  Scenario A/main stores and Attempt 01 artifacts were not rewritten or deleted. Attempt 01's
  original row/audit report remain in the attempt history.
- Clarifications: **16 total / 0 open**; no new clarification request was created (no customer
  contact). Workspace real contour decisions: **0**; provisioning confirmations: **0**; no real
  human decision was recorded.

## 8. Workspace update

The real Workspace contour (`data/workspace-5.16d/real`) is refreshed to Revision 9 in place,
preserving review decisions, provisioning confirmations and history. It displays the current SOW,
contract PDF and Word, the separate review report, Revision 8 → Revision 9 diff, both attempts,
the consolidated Attempt 02 finalization (sources 0030/0032/0034, quotes, proposed actions,
severity/classification, origin), judge-divergence and owner-question notes, mandatory checks,
and the blocked approval gate. Approve is disabled; no decision or provisioning was recorded.
The Jira/Notion panel is marked **NOT PREPARED / BLOCKED** for the rejected revision, while the
existing frozen dry-run plan is shown only as audit-input evidence bound to the exact freeze
entry for Attempt 02. Screenshots and manifest are under
`docs/fin-509/workspace-5.20b-attempt02/`.

## 9. Rejected final artifacts

- `phase5.20b-attempt02-revision-9-rejected-candidate.pdf` — byte-identical copy of the frozen audited
  Revision 9 candidate PDF (SHA-256 `2b2ae94df3b5daefb4a565312f90cae10964ac76b97344531d89493be94035dc`).
- `phase5.20b-attempt02-revision-9-rejected-candidate.docx` — byte-identical copy of the frozen Revision 9
  candidate Word (SHA-256 `0b21b84dc220c7f2b2aff7238ea95cffc19842cd04d3a737eb788708ed121d8a`), local and
  gitignored where applicable.
- Binding metadata: `phase5.20b-attempt02-rejected-artifacts.json`. No accepted artifact and no approval pack
  exists. The rejection status lives in revision row 9 and the Workspace; the underlying contract
  content is unchanged and remains the audited frozen candidate.

## 10. Verification and limits

- **Ruff:** all changed/new files and the new tests pass.
- **Own tests:** 6 unit and 2 browser tests for the Attempt 02 Workspace pass (desktop 1440 px and
  mobile 390 px); existing Workspace unit suites pass 111 with 12 skipped, and the existing
  Phase 5.17E Workspace browser file passes 9.
- **Targeted Phase 5.20B/A.1 tests:** 53 pass (A.1 request/schedule/idempotency/uniqueness/
  revision-9, Phase 5.20B mandate/precall, and the preflight/build tests using the reconstructed
  historical ledger view). The pending-authorization tests were kept at their historical
  semantics by reading the append-only ledger's first 14 attempts/first 2 phase authorizations;
  the build test now records the append-only 18 attempts / USD 15.27633 total. No assertion was
  weakened.
- **Pre-run-state limit:** `tests/test_phase520b_attempt02.py` has 3 passing tests and 9
  failures/errors after the live run (2 failed, 7 errors). It replays the pre-run preflight whose
  saved approved-input hash binds the header-only Attempt 02 journal and the 28-record/15-attempt
  state; those files/state no longer exist after the three sequential calls. The test file was
  **not modified or weakened**; its pre-run result was 12/12 passed (readiness log). This is the
  only remaining targeted-test gap and is expected from state advancement.
- **Checks:** `scripts/check_private_infra.py` passes (2,632 tracked files); the finalization
  secret/IP scan covers all new reports/JSON, the Workspace manifest and the owner credential/
  password file (never printed), with zero private terms, public IPv4 addresses or credential
  patterns. `scripts/check_docs.py` currently reports 547/551 references resolving: the four
  failures are emitted by the parallel Issue #456 verification document and point to currently
  untracked Issue #456 files; they are outside this finalization. The new Attempt 02 Markdown
  contains no relative Markdown links.
- **Screenshots:** 26 real-contour captures plus `manifest.json` under
  `docs/fin-509/workspace-5.20b-attempt02/`; no horizontal overflow at 1440 px or 390 px, Approve
  disabled, no decision recorded, contract PDF/Word and review report downloaded and checked.
- Machine-readable result: `phase5.20b-attempt02-final-verification.json`. The full test suite is deferred to
  the lead/CI as permitted.
- No secrets or VPS IP addresses are included in the new artifacts, screenshots or reports.
- The workspaces, artifacts and scripts remain **uncommitted** for the lead to review.

## 11. Owner decision and next step

**No next cycle is automatic.** The owner must decide:

1. **OD-A2-1:** authorise (or decline) the Clause 7 variation and alignment of the fixed Blueprint
   / Schedule 1 Definition of Done with Revision 9 (revision_index 8, revision_number 9, label
   'Revision 9'), preserving Revision 8 as historical.
2. **OD-A2-2:** decide the Clause 6 legal question — binding response/restoration obligations or
   targets — and how Clause 6.2 is reconciled with Clause 6.6 without changing the agreed
   commercial terms.
3. **OD-A2-3:** decide whether to authorise any further revision, correction or three-call
   attempt. No paid call, retry, repair, regeneration, approval, publication, provisioning, Jira,
   Notion, Film, verifier or customer contact was made by this finalization.

**Gaps:** the rejected final PDF/Word are bound copies (no new contract content was drafted, as
the only authorised work was to audit the frozen Revision 9). The Workspace finalization panel
reads a local `attempt-analysis` copy; if that directory is removed, the Workspace falls back to
the audit-trail findings and clearly reports the missing analysis package. Full-suite execution
and any new paid/legal step remain with the lead/owner.
