# Phase 5.17 report — Scenario B B19–B25, P0 gate fixes, Revision 7 and three independent audits

**Bottom line.** Phase 5.17A recorded owner decisions **B19–B25**, advanced the Scenario B
commercial record to **5.17A-1** and the fixed Blueprint to **v1.3.0**, and closed all five
open Phase 5.16 clarifications. Phase 5.17B implemented the four P0 gate/audit/severity fixes
(allow-list approval, explicit primary/diagnostic audit binding, audit-trail integrity at
approval and publication, and activation of the prepared severity rule after an offline
recalculation), and Phase 5.17C built **Revision 7** deterministically. Phase 5.17D ran
**exactly three** independent Critic audits (`gpt-6.1-terra`) against one frozen Revision 7.
All three audit executions passed and all three Candidate Acceptance results were ACCEPTED,
but the primary audit **failed document quality** with one advisory finding, diagnostic 2
passed, and diagnostic 3 failed document quality with two advisory findings. **Revision 7 is
persisted rejected**, the run is failed at `current_version = 7`, human approval remains
**NOT_REQUESTED**, publication remains **NOT_ELIGIBLE**, and no retry, Legal call, LLM repair
or full regeneration was made.

> **SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.** Nothing here is a
> real contract, signature, payment, legal opinion, publication or human approval.

## 1. Scope, authorisation and boundaries

- **5.17A:** B19–B25 owner decisions, commercial record 5.17A-1, Blueprint v1.3.0, all active
  surfaces, and closure of the five Phase 5.16 clarifications.
- **5.17B:** P0.1 approval allow-list, P0.2 explicit audit binding and primary selection,
  P0.3 audit-trail integrity at approval/publication, P0.4 severity activation after offline
  historical recalculation.
- **5.17C:** deterministic Revision 7 from saved Revision 6, seven new deterministic checks,
  historical reproduction of the seven unique Revision 6 findings, and surface checks.
- **5.17D:** three independent audits of one frozen Revision 7, primary pre-assigned as audit 1
  and diagnostics as audits 2 and 3.
- **Authorisation and use:** Phase 5.17 cap **USD 3.00** from the existing overall remaining
  budget; **exactly 3** Critic calls; **0** Legal calls; **0** LLM repair calls; **0** full
  regenerations; dry-run; **0** external writes; no commit, approval, publication, provisioning,
  Jira/Notion/Film call, verifier run or customer contact.
- **Historical boundaries:** Scenario A files/stores, `data/runs.db`, `data/clarifications.db`,
  Scenario B Revisions 1–6, prior audit-trail entries `0001`–`0014`, historical clarification
  rows and prior budget attempts were verified unchanged. The five previously open
  Scenario B clarification rows were closed with history preserved.
- **Workspace coordination:** server-side gate/audit-selection/audit-trail logic was changed
  with backward-compatible fields; Workspace UI/refresh work remains Phase 5.17E.

## 2. Phase 5.17A — B19–B25, Blueprint v1.3.0 and clarifications

The active record is **5.17A-1** (`docs/fin-509/scenario-b/commercial-terms.json`). The previous
**5.16A-1** commercial record and **v1.2.0** Blueprint are preserved byte-for-byte in
`archive/`, and the complete pre-5.17 active fixture set is preserved under
`archive/phase5.16A-1/` with a SHA-256 snapshot manifest. B7–B18 values, the four milestones,
13 stories, 73 story points, 16 delivery weeks and USD 480,000 total remain unchanged.

| Decision | Clarification(s) | Applied exactly |
|---|---|---|
| **B19** | `clar-c0c9f3c13af1f6dc`, `clar-63f6172e067c6d6c` | P6 is eligible for invoicing immediately on Final Acceptance, whether by an express Final Acceptance Certificate before the review deadline or by deemed acceptance on expiry, with M4 acceptance and complete Final Acceptance Pack delivery as mandatory prerequisites and payment due within 30 calendar days of a valid invoice. Clauses 4.2(f), 4.4, 4.5, 5.5–5.7, Schedule 2, payment schedule, acceptance_process, final definition, executive summary, assumptions, compliance notes, evidence and PDF carry it. B17 and the Hypercare/Warranty periods remain. |
| **B20** | `clar-92b960e9c5231cf6` | The USD 480,000 cap applies to aggregate net invoiced after valid Credit Notes: `Net Invoiced = Total Invoices − Valid Credit Notes`; `Maximum Net Invoiced = USD 480,000`; `Additional Invoice = max(0, Earned Amount − Net Invoiced)`. Earned Amount ≤ USD 480,000; an additional invoice cannot breach the cap; a Credit Note is documented and linked to corrected accruals; credits/refunds are not double-counted; B8/B11/B14 are kept. |
| **B21** | `clar-6a1572c91b7aaf34` | `Business Day` means Monday–Friday excluding statutory public holidays in Berlin, with all dates/deadlines calculated in Europe/Berlin. The official Berlin holiday table covers 2026/2027; the event day is excluded, counting starts the next Business Day, document deadlines are 17:00 Europe/Berlin on the last Business Day, Severity 1 restoration uses corresponding local time on the next Business Day, the 4-hour response remains continuous and calendar-day periods are unchanged. |
| **B22** | `clar-3d31703c9521380e` | Explicit `revision_index=6`, `revision_number=7`, `revision_label="Revision 7"`; the Critic receives the unambiguous user revision; the structured document, Critic input, evidence, Clause 7, PDF/Word, Workspace and approval/publication records agree; Clause 7 and evidence show B7–B9 first applied in R3, B10–B12 in R4, B13–B18 in R6 and B19–B25 in R7, each persisting; history is not retroactively changed. |
| **B23** | none | Repeated reasoned rejection is permitted only where a previously registered defect was not fully fixed, the fix introduced a new material defect/regression, a material defect objectively could not have been detected earlier, or the fix violated a related acceptance criterion/mandatory requirement; each rejection describes the violation and cites the criterion; re-review cannot add requirements outside scope; periods are unchanged; applies to individual stories, milestone acceptance and Final Acceptance. |
| **B24** | none | The exact REQ-B-06 statement is required in Clause 5.1, SOWB-13, Schedule 1, Schedule 2, REQ-B-06, the acceptance-pack narrative and the structured field: *“TEST ONLY — This acceptance pack contains synthetic test evidence. As of its generation, no real customer approval, legal approval, external provisioning or Jira/Notion write has been performed under this synthetic scenario.”* The commercial record confirms the current-run flags are all false and requires generation-time wording. |
| **B25** | none | Clause 10.2 and the data_protection/evidence records use the exact narrowed wording: *“The synthetic scenario demonstrates selected data-protection controls, including data minimisation, maintenance of synthetic processing records, retention-period simulation and deletion-event logging. These demonstrations do not establish or certify compliance with the GDPR.”* B18, the DPO/DPIA fixtures and synthetic limits are kept. |

The five clarification rows were closed and the historical rows verified byte-equivalent:
[phase5.17a-clarification-closures.json](phase5.17a-clarification-closures.json) records
`open_before=5`, `open_after=0`, the linked owner decisions and unchanged question/creation
history. Owner decisions are in
[phase5.17a-owner-decisions.json](phase5.17a-owner-decisions.json) and
[phase5.17a-owner-decisions.md](phase5.17a-owner-decisions.md). The new Blueprint v1.3.0 has
SHA-256 `eb1d8f063d2ec1d92d6a524b2c2a89bb29cb003ba28a165c24f7d3e064089a47`; v1.2.0 SHA-256
`d24d1e6805feca68c1c41f3c6b9fde44bc8f332f1b42e5a33c5ad118a21b4553` is preserved in history
and archive.

## 3. Phase 5.17B — P0 fixes

### 3.1 P0.1 fail-closed approval gate

`workspace/status.py` now uses an explicit allow-list: approval requires the revision row status
`ACCEPTED`. `PAUSED`, `REJECTED`, `FAILED`, `INCOMPLETE`, `SUPERSEDED`, empty and unknown states
fail closed; the gate also requires the explicit audit binding, completion of both diagnostic
audits, zero unresolved diagnostic findings and a verified audit trail. Tests cover every
listed negative status, primary PASS with unresolved diagnostic findings, and primary PASS with
an incomplete diagnostic audit (8 tests in `test_phase517_workspace_gate.py`; plus the existing
Workspace review suite).

### 3.2 P0.2 unambiguous audit binding and selection

The audit report now carries an explicit `audit_group` with `audit_group_id`,
`primary_audit_entry_id`, `diagnostic_audit_entry_ids`, `snapshot_digest`, `rules_version`,
`severity_rules_version` and each audit's result. Workspace resolves the primary by that binding
(or a unique stored primary role), never `matches[-1]`; the old Revision 6 bug is covered by a
test that selects entry `0010` rather than `0014`. Workspace exposes primary and diagnostic
results separately (`primary_audit_result`, `diagnostic_audit_results`, `audit_binding`), and
approval/publishing eligibility consider diagnostic results. The server-side logic is in
`workspace/audit_binding.py`, `workspace/store.py`, `workspace/service.py` and
`workspace/publication.py`.

### 3.3 P0.3 audit-trail integrity

Whole-store hash verification and the explicit binding are checked when the case is built, again
immediately before a real approval is recorded, and again at publication evaluation. Missing,
ambiguous or corrupt trails block approval; tests cover tampered artifacts, a missing trail,
a removed explicit binding and binding ambiguity. The live Revision 7 binding verifies
successfully while the gate correctly blocks it for document quality and diagnostic results.

### 3.4 P0.4 severity calibration activation

The prepared `acceptance_payment_blocking_contradiction` rule is active under
`SEVERITY_RULES_VERSION = "5.16B-1"`; the legacy `5.8B-1` rules remain selectable for offline
recalculation. Positive tests keep acceptance/payment-blocking contradictions at HIGH;
negative stylistic/test-style examples remain MEDIUM. Historical verdicts were not rewritten.
The offline recalculation of all 8 historical Scenario B audit records (Revisions 1–6 primary
plus the two Revision 6 diagnostics) is in
[phase5.17b-severity-recalc.json](phase5.17b-severity-recalc.json) and
[phase5.17b-severity-recalc.md](phase5.17b-severity-recalc.md):

| Audit entry | Revision | Role | Legacy blocking | Activated blocking | Severity changes |
|---|---:|---|---:|---:|---:|
| 0001 | 1 | primary (legacy) | 2 | 2 | 0 |
| 0002 | 2 | primary (legacy) | 2 | 2 | 0 |
| 0004 | 3 | primary (legacy) | 1 | 1 | 0 |
| 0006 | 4 | primary (legacy) | 0 | 0 | 0 |
| 0008 | 5 | primary (legacy) | 1 | 1 | 0 |
| 0010 | 6 | primary | 0 | 0 | 0 |
| 0012 | 6 | diagnostic | 0 | 0 | 0 |
| 0014 | 6 | diagnostic | 0 | 0 | 0 |

## 4. Phase 5.17C — deterministic Revision 7

- Parent: saved Revision 6 (`audit-14a898e3385500ea`, document SHA-256
  `51fbc44679668dd8b21e062a66a2b42cc6653c321daa280203032c52cd2efae0`).
- Revision 7 document SHA-256
  `e58e16c7324eb51ce7f8b25f2dcd4197334659a5cbda8ee044c52a86dbf0b142`.
- Candidate artifact: [phase5.17b-revision-7-candidate.json](phase5.17b-revision-7-candidate.json).
- Changed clauses: **1, 2, 3, 4, 5, 6, 7, 10, 15**. Changed fields:
  `acceptance_pack_statement`, `acceptance_process`, `assumptions_and_dependencies`,
  `blueprint_sha256`, `blueprint_version`, `change_control`, `compliance_notes`,
  `data_protection`, `executive_summary`, `payment_schedule`, `revision_index`,
  `revision_label`, `revision_number`, `schedule_basis`, `schedules`, `termination`.
  Material regression: **false**.
- Diff: [phase5.17b-revision-6-to-7-diff.md](phase5.17b-revision-6-to-7-diff.md) and
  [phase5.17b-revision-6-to-7-diff.json](phase5.17b-revision-6-to-7-diff.json).
- The candidate rendered to PDF and Word; PDF consistency passed; the required semantic
  claims were **54/54** verified; grounding remains 1.0 with the unchanged formula. The required semantic claims
  shown in the validation artifact are verified.
- All seven unique Revision 6 findings are deterministically resolved, and the same seven
  checks reproduce each defect on saved Revision 6 and report zero findings on Revision 7
  ([phase5.17b-historical-repro-checks.json](phase5.17b-historical-repro-checks.json)). The
  earlier Phase 5.15/5.16 checks remain green on Revision 7.
- Added tests include the four B20 worked examples, B21 weekend/Berlin-holiday/year-rollover/DST
  cases (next Business Day after 24 Dec 2026 is 28 Dec), B22 structured and surface checks,
  B23/B24/B25 exact-text checks, the five clarification closures, and the severity recalc.
- Artifacts: [deterministic checks](phase5.17b-deterministic-checks.json),
  [Blueprint surfaces](phase5.17b-blueprint-surfaces.json),
  [candidate PDF](phase5.17b-revision-7-candidate.pdf),
  `phase5.17b-revision-7-word.docx`.

## 5. Phase 5.17D — three independent audits of one frozen Revision 7

### 5.1 Freeze, independence and identity

- One frozen Revision 7, snapshot digest
  `873c1b5fcfd6432a95a6ef4344d8c94824518608c0d8b037ad7eda367eb3d94b`, audit id
  `audit-0f797511301e994b`, audit group `audit-group-873c1b5fcfd6432a`.
- All three audit requests were identical at message level: same document, Blueprint v1.3.0,
  evidence, system instructions, rules/calibration and model settings (`gpt-6.1-terra`,
  max output 12,000, max retries 1, temperature 0.1). The only provider-side difference is
  prompt caching on audits 2 and 3.
- Each audit has its own immutable freeze + audit pair: `0015`/`0016` (primary),
  `0017`/`0018` (diagnostic 2), `0019`/`0020` (diagnostic 3). Entries `0001`–`0014` are
  unchanged.
- Primary was assigned in advance as audit 1; diagnostics were not cherry-picked; no prior
  audit result was passed to the next call.

### 5.2 Per-audit results

| Audit | Role | Entry | Raw quality | Calibrated quality | Blocking | Advisory | Grounding | Document quality | Audit execution | Candidate Acceptance | Prompt / completion / cached | Cost USD |
|---:|---|---|---:|---:|---:|---:|---:|---|---|---|---|---:|
| 1 | primary | 0016 | 0.88 | 0.95 | 0 | 1 | 1.0 | **FAIL** | PASS | **ACCEPTED** | 49,618 / 1,710 / 0 | 0.058168 |
| 2 | diagnostic | 0018 | 1.00 | 1.00 | 0 | 0 | 1.0 | **PASS** | PASS | **ACCEPTED** | 49,618 / 1,702 / 49,615 | 0.010994 |
| 3 | diagnostic | 0020 | 0.84 | 0.90 | 0 | 2 | 1.0 | **FAIL** | PASS | **ACCEPTED** | 49,618 / 2,106 / 49,615 | 0.013014 |

All three audits: human approval **NOT_REQUESTED**; publication **NOT_ELIGIBLE**. Total:
**$0.082176**, 148,854 prompt tokens, 5,518 completion tokens, 99,230 cached tokens. No audit
returned a blocking finding. The unchanged Candidate Acceptance rule accepted Revision 7
(compared with Revision 6 it removed 4 specific defects and found no new blockers); the
document-quality gate failed because active findings remained. The primary rejection summary
was corrected to the primary document-quality failure in
[phase5.17c-reason-correction.json](phase5.17c-reason-correction.json); verdicts, audit rows,
historical revisions and budget were unchanged.

### 5.3 Comparison and consolidated unique findings

The primary set is **{repeated-rejection contradiction}**; diagnostic 2 is **{}**; diagnostic 3
is **{repeated-rejection contradiction, SOWB-9 external calls}**. Semantic normalisation
consolidates the findings into **two unique medium findings** (0 blocking):

| ID | Finding | Severity | Category | Sources | Origin |
|---|---|---|---|---|---|
| REV7-FINDING-1 | The top-level `acceptance_process` still says a repeated rejection is limited to previously stated non-conformities, while Clause 5.4 and Schedule 2 permit the four B23 grounds (new material regression / previously undetectable defects). | medium | ambiguity | primary 0016, diagnostic 3 0020 | **Introduced by the Revision 7 B23 sync**: the new grounds were added but the earlier restrictive sentence in `acceptance_process` was not removed. |
| REV7-FINDING-2 | Schedule 1, SOWB-9's dry-run acceptance criterion prohibits external writes but not external calls, contrary to the business brief's zero-external-calls success metric. | medium | scope_drift | diagnostic 3 0020 only | Newly detected existing wording; not raised by the three Revision 6 audits. |

Overlap: primary–diagnostic 2 semantic Jaccard **0.0**; primary–diagnostic 3 **1.0** on the
repeated-rejection issue; diagnostic 2–diagnostic 3 **0.0**. There were no contradictory
conclusions. Diagnostic 2 missed a real defect that primary and diagnostic 3 caught; diagnostic
3 caught one latent SOWB-9 defect that the other two missed. The conservative run-level matcher
counted two new material diagnostic findings (the repeated-rejection wording and SOWB-9), which
is consistent with the semantic consolidation.

### 5.4 Outcome and why the findings were not detected earlier

- **Primary outcome:** audit execution **PASS**; document quality **FAIL** (1 active advisory
  finding, 0 blocking); Candidate Acceptance **ACCEPTED**; human approval **NOT_REQUESTED**;
  publication **NOT_ELIGIBLE**.
- **Decision:** because the primary audit failed document quality, Revision 7 was persisted
  **rejected**; the run is failed at `current_version = 7`; no accepted revision, accepted PDF,
  approval request or publication path was produced. Diagnostic 3 also failed document quality
  and diagnostic 2 passed; both diagnostic audits completed.
- **REV7-FINDING-1** was introduced by the B23 acceptance-process edit: the B23 rule was
  inserted into Clause 5 and appended to `acceptance_process`, but the old restrictive sentence
  remained in the same field. The Phase 5.17 deterministic check inspected Clause 5 and the
  new B23 rule, not the contradictory old sentence in `acceptance_process`; the primary and
  diagnostic 3 caught it, diagnostic 2 did not.
- **REV7-FINDING-2** is a pre-existing wording gap: the business brief asks for zero external
  calls while SOWB-9 speaks of zero external writes. It was not raised by the three Revision 6
  audits and the Phase 5.17 checks did not compare the SOWB-9 criterion with the brief's
  success metric; only diagnostic 3 raised it.
- No further paid call was made after the three authorised calls; the Phase 5.17 cap is not a
  reason to retry.

## 6. Budget

| Item | USD |
|---|---:|
| Approved project budget | 24.000000 |
| Total approved spent before 5.17D | 15.017769 |
| Overall remaining before 5.17D | 8.982231 |
| Phase 5.17 authorisation cap | 3.000000 |
| Actual 5.17D Critic spend (3 calls) | **0.082176** |
| Legal / LLM repair / embedding spend | 0.000000 / 0.000000 / 0.000000 |
| Phase 5.17 remaining after | **2.917824** |
| Continuation ledger spent after | 1.340548 (of 5.00 cap, remaining 3.659452) |
| Total approved spent after | **15.099945** |
| Overall remaining after | **8.900055** |

Call detail: `gpt-6.1-terra` / OpenAI; prompt **49,618** tokens each; completion **1,710 /
1,702 / 2,106**; cached **0 / 49,615 / 49,615**; finish reason `stop`; actual costs
**0.058168 / 0.010994 / 0.013014**. Exactly three calls; no retry. The ledger cap of USD 5.00
was not changed. Budget artifact: [phase5.17-budget.json](phase5.17-budget.json).

## 7. Tests, ruff and historical invariants

- **Ruff:** `ruff check .` — all checks passed.
- **New Phase 5.17 tests:** **23 passed** across Revision 7/B19–B25, history/surface checks,
  deterministic build, seven-finding reproduction, B20/B21/B22/B23/B24/B25, clarification
  closures, severity recalculation, the fail-closed gate, explicit binding/trail integrity,
  audit-archive persistence and budget/historical invariants.
- **Targeted regression:** **187 passed** across Scenario B fixture/workflow, Phase 5.13–5.17
  rule/owner/revision/audit tests, Workspace review/publication tests and the new P0 tests.
- **Full suite:** `pytest tests/ -o addopts="" -q` — **2112 passed, 36 skipped** (browser
  tests included, not skipped; 13m47s). The first full run exposed historical test
  expectations still pinned to Revision 6 / the prior ledger state and four in-progress
  Phase 5.17E browser assertions; those were corrected by the respective owners and the final
  full run is green.
- **Historical invariants:** [phase5.17-integrity-verification.json](phase5.17-integrity-verification.json)
  records the protected baseline comparison (521 files, no errors), the audit-trail
  verification (20 records, all artifact hashes valid, 246 checked files), Scenario A hashes,
  Scenario B revision hashes 1–7, zero open clarifications and preserved historical budget
  attempts. The run's own baseline check also passed with 521 protected files.
- Revision hashes 1–6 are unchanged; their audit ids and statuses remain as in Phase 5.16.
  The five clarification rows were closed with preserved question/creation history.

## 8. Remaining owner/legal questions and recommendation

1. **Repeated-rejection narrative cleanup:** authorize a deterministic cleanup that removes the
   residual “previously stated non-conformities” sentence from `acceptance_process` (and
   Schedule 2 if present), leaving the B23 grounds consistently in Clause 5 and Schedule 2.
   This is an implementation of B23, not a new commercial position, but it needs owner/lead
   approval before another audit.
2. **SOWB-9 external-call criterion:** decide whether the dry-run acceptance criterion must
   prohibit *all* external calls, including read-only calls, not only external writes. If yes,
   update REQ-B-03/REQ-B-06/business brief, Clause 2, SOWB-9 and Schedule 1, bump the Blueprint
   version and preserve history.
3. **Human approval / publication / provisioning:** remain NOT_REQUESTED / NOT_ELIGIBLE; no
   real legal review or human approval was requested or recorded.
4. **Next paid call:** none is authorized. A new revision/audit requires separate owner
   authorization and budget; the current Phase 5.17 cap has only USD 2.917824 remaining and
   this run stops here.
5. No customer contact, Jira/Notion/Film call, verifier run, provisioning or external write
   occurred.

**Recommendation:** stop here. Revision 7 deterministically fixed all seven unique Revision 6
findings, activated the prepared severity rule with zero historical verdict changes, and passed
all planned deterministic checks, but the independently audited document still fails document
quality on one inconsistency introduced by the B23 acceptance-process sync, with one additional
latent SOWB-9 scope finding. Do not approve, publish or provision Revision 7. On separate
authorization, correct the `acceptance_process` inconsistency, resolve the SOWB-9 brief/story
wording, rebuild a new revision deterministically and run a new authorized audit cycle.

## 9. Artifacts

- **Owner decisions / Blueprint:** [phase5.17a-owner-decisions.json](phase5.17a-owner-decisions.json),
  [phase5.17a-owner-decisions.md](phase5.17a-owner-decisions.md),
  [technical-blueprint.json](scenario-b/technical-blueprint.json),
  [v1.2.0 archive](scenario-b/archive/technical-blueprint-v1.2.0.json),
  [commercial record 5.17A-1](scenario-b/commercial-terms.json),
  [5.16A-1 archive](scenario-b/archive/commercial-terms-v5.16A-1.json),
  [clarification closures](phase5.17a-clarification-closures.json).
- **Revision 7 build:** [candidate](phase5.17b-revision-7-candidate.json),
  [Revision 6→7 diff MD](phase5.17b-revision-6-to-7-diff.md),
  [diff JSON](phase5.17b-revision-6-to-7-diff.json),
  [deterministic checks](phase5.17b-deterministic-checks.json),
  [historical reproduction](phase5.17b-historical-repro-checks.json),
  [Blueprint surfaces](phase5.17b-blueprint-surfaces.json),
  [candidate PDF](phase5.17b-revision-7-candidate.pdf),
  `phase5.17b-revision-7-word.docx`.
- **Severity:** [recalculation](phase5.17b-severity-recalc.json),
  [recalculation MD](phase5.17b-severity-recalc.md).
- **Execution and audits:** [preflight](phase5.17-preflight.json),
  [protected baseline](phase5.17-protected-baseline.json),
  [audit report](phase5.17-audit-report.json),
  [live result](phase5.17-live-result.json),
  [comparison](phase5.17d-audit-comparison.json),
  [comparison MD](phase5.17d-audit-comparison.md),
  [reason correction](phase5.17c-reason-correction.json),
  [budget](phase5.17-budget.json),
  [integrity verification](phase5.17-integrity-verification.json).
- **Immutable audit rows:** `0015`–`0020` under
  `data/scenario_b_live/audit-trail/audits/`.
- **Private stores:** Scenario B `runs.db` Revision 7 rejected, parent Revision 6, run failed
  at 7; Scenario B `clarifications.db` five closures and zero open requests.

No commit was created. Changes are left uncommitted for the lead.
