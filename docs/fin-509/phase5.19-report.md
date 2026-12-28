# Phase 5.19 — Controlled Revision 8 Audit (Scenario B)

> **SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.** Nothing in this
> report, the audit records, the acceptance artefacts or the Workspace data is a real contract,
> real legal advice, real signature, payment, human approval, publication, provisioning or
> customer communication.

**Bottom line.** The preflight passed with the stale Phase 5.12C permissions excluded from the
effective configuration and a separate USD 3.00 Phase 5.19 authorisation recorded in the
append-only budget ledger. Exactly **three independent Critic audits** were executed on the
single frozen Revision 8 (one pre-assigned primary and two pre-assigned diagnostics) using
`gpt-6.1-terra` / OpenAI, the frozen prompts, evidence, Blueprint v1.4.0, rules versions,
severity calibration and snapshot. All three audits executed (`audit_execution_status=PASS`),
but the gate requires all three to pass document quality: the primary failed with **1 high
blocking finding**, diagnostic 2 failed with **2 medium advisory findings**, and diagnostic 3
passed with no findings. **Candidate Acceptance is REJECTED and Revision 8 was persisted as
rejected**. No final approval pack was produced. Human approval remains **NOT_REQUESTED** and
publication remains **NOT_ELIGIBLE**. CF-01 and CF-02 remain deterministically resolved and no
audit finding concerns either. Actual Phase 5.19 spend was **USD 0.087022** of the **USD 3.00**
cap; the overall approved budget is **USD 15.186967 spent / USD 8.813033 remaining** (USD 24.00,
no increase). No Legal, repair, regeneration, retry, additional audit, integration, external
write, Jira/Notion/Film/verifier call, customer contact or commit was made.

## 1. Scope, authorisation and stop rules

- **Scenario / revision:** Scenario B, **Revision 8**, frozen document SHA-256
  `58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d`.
- **Approved inputs:** Blueprint `SOWB-BLUEPRINT-001` **v1.4.0** (SHA-256
  `02de7ade8a5bc250c18bba5dc72cf9267f540e6fc8ac1ee3771765500f5b3478`), commercial record
  **5.18A-1**, semantic support `scenario-b-semantic-support-5.18A-1`, rules version
  `5.18A-1`, severity rules `5.16B-1`.
- **Critic:** `gpt-6.1-terra` / OpenAI, maximum 12,000 output tokens, one pre-assigned primary
  (ordinal 1) and two pre-assigned diagnostics (ordinals 2 and 3).
- **Authorisation:** Phase 5.19 additional cap **USD 3.00**, allocated from the existing overall
  remaining budget of USD 8.900055; total project budget USD 24.00, no increase. Legal calls 0;
  automatic repair 0; full regeneration 0; additional audits 0; retries 0; integrations and
  external writes 0.
- **Stop rules applied:** frozen-input mismatch, budget risk, no progress, repeated unresolved
  finding and new commercial decision required. The frozen inputs and snapshot were identical
  before each Call; no paid call was made after budget risk. The three calls in total were the
  authorised calls. No retry was used to seek a PASS.
- **Parallel-work boundary:** existing files of the parallel Issue #449 / UX work in
  `src/sowsprint/workspace/`, `demo/` and `tests/` were not modified by this phase; only new
  `test_phase519*` test files were added under `tests/`. No Workspace store or UI was refreshed
  or modified by this phase. Changes are left uncommitted.

## 2. Preflight decisions and evidence

The full machine preflight is [phase5.19-preflight.json](phase5.19-preflight.json), generated
before any paid call. Its SHA-256 is `8a37dd479bcdd606965b308897c31559275b48644f05dfd2ed3278385c67eff1`
and the identical file is frozen in audit entries `0021`, `0023` and `0025`.

### 2.1 Effective configuration — stale Phase 5.12C permissions excluded

The historical Phase 5.12C feed configuration was preserved byte-for-byte at
[archive/controlled-live-config-v1.5.0.json](scenario-b/archive/controlled-live-config-v1.5.0.json)
(SHA-256 `3d4824a69679741e67a44b372f9a532ae982d3805679b00c1accfd91094b484f`). The effective
[controlled-live-config.json](scenario-b/controlled-live-config.json) is now **v1.6.0**
(SHA-256 `2e494b85cad74d2eb7bb91ccce74f5238a3cc2c3e1bd50dfaa0264b14361613f`) and records the
Phase 5.12C permissions only as `historical_superseded` / `effective: false`; it records no
historical cap or allowance in an effective field. The effective permission is only:

| Effective permission | Value |
|---|---:|
| Critic audits | **3** (1 primary + 2 diagnostics) |
| Legal calls | 0 |
| Full generations / initial full audits | 0 / 0 |
| Targeted repair cycles | 0 |
| Additional full audits / additional audits after this phase | 0 / 0 |
| Retries / token-limit increases | 0 / 0 |
| External integration calls / reads / writes | 0 / 0 / 0 |
| Publication / provisioning | not allowed / not allowed |

The validator accepts both the archived historical v1.5.0 configuration and the effective
v1.6.0 configuration; it rejects a v1.6.0 config that re-introduces a stale generation,
initial-audit, repair or extra-audit allowance. The offline Scenario B demonstration loader
remains pinned to the historical v1.5.0 config so it cannot pick up live Phase 5.19 permissions.
The neutralisation evidence is
[phase5.19-config-neutralization.json](phase5.19-config-neutralization.json)
(SHA-256 `53c46bfa48c0e7b27dccb33288841dbc0175131a175c14dfa3a00681fc0d793a`).

### 2.2 Separate Phase 5.19 budget-ledger entry

A separate append-only **Phase 5.19 authorisation row** was added to
[phase5.12b-budget.json](phase5.12b-budget.json) under `phase_authorisations`; all eleven prior
attempt rows and the USD 5.00 continuation cap were left untouched. Its ID is
`SCENARIO-B-PHASE519-REV8-THREE-CRITIC-AUDITS`.

| Ledger field | Value |
|---|---:|
| Phase cap | USD 3.00 |
| Prior total spent | USD 15.099945 |
| Overall remaining before Phase 5.19 | USD 8.900055 |
| Approved project budget | USD 24.00 (no increase) |
| Projected worst case (3 calls) | USD 0.822111 |
| Authorised calls | 3 (1 primary, 2 diagnostic) |
| Fits phase cap / overall budget | true / true |
| Unused cap | remains in general budget |

The pre-call spend checks all passed: [phase5.19-authorization.json](phase5.19-authorization.json)
(SHA-256 `3cc3a1c34bfd2b19a4ea2ab7650cf5dbc02e30860b6fed482d3db03cb050b70f`). Every paid
call re-checked the frozen inputs and the remaining cap before dispatch. The ledger's
continuation cap is still USD 5.00.

### 2.3 Audit group pre-assigned and parent lineage separation

Before any paid call, the preflight recorded:

- **audit_group_id:** `audit-group-44cf6f11bc2ee5c4`
- **audit_id:** `audit-f2d51a2ab527fc2d`
- **snapshot digest:** `44cf6f11bc2ee5c4dd9132e02ae117f282eb7970d99b55a0983620fd4d268ff1`
  (version 8; plan hash `248a4e4c1f76`; destinations `jira`, `notion`).
- **role assignment:** ordinal 1 = **primary** (pre-assigned); ordinals 2 and 3 =
  **diagnostic** (pre-assigned). The role assignment was not changed after any verdict.
- **expected entry pairs:** `0021/0022` (freeze/primary), `0023/0024` (freeze/diagnostic),
  `0025/0026` (freeze/diagnostic); the actual entries match.

**Parent Revision 7 separation.** Audit entry `0016-audit-0f797511301e994b` is the **primary
verdict of parent Revision 7** (audit id `audit-0f797511301e994b`, audit group
`audit-group-873c1b5fcfd6432a`, one medium finding, document quality FAIL).
`0020-audit-0f797511301e994b` was used **exclusively as the source of the byte-identical
Revision 7 document text**; its diagnostic verdict is not the parent verdict. The input
documents in entries `0016`, `0018` and `0020` are byte-identical
(SHA-256 `383c2853c3c8024d84984b3c5ea207d8960a93833089c1cd93f900a37d928b98`), and the saved
Revision 7 document digest is
`e58e16c7324eb51ce7f8b25f2dcd4197334659a5cbda8ee044c52a86dbf0b142`. This separation is
recorded in:

- the preflight (`parent.primary_verdict_entry_id` =
  `0016-audit-0f797511301e994b`, `parent.document_text_source_entry_id` =
  `0020-audit-0f797511301e994b`, plus the byte-identical checks);
- the audit-group metadata in the final audit report and the persisted Revision 8 row;
- the identifiers and provenance of all three new audit records (`0022`, `0024`, `0026`);
- the frozen freeze records (`0021`, `0023`, `0025`).

The parent Revision 7 store row remains rejected with primary entry `0016`; no parent row was
rewritten.

### 2.4 Frozen Revision 8 inputs, requests, rules and snapshot

| Frozen object | SHA-256 / value |
|---|---|
| Revision 8 candidate JSON file | `67fd8e03aa90a3e1e3955074ef8c67b4c5de0d5fb0ccf323cf9845772fec8fa2` |
| Revision 8 document (canonical) | `58982c821d109f34429847d4799566b19fd0ccb679f10aa1f309aa9fad62004d` |
| Audited Revision 8 input PDF | `ef013e080732313d6eb655d360c95bd01ad989da0af554772d3cd6434c479c6f` |
| Evidence block (33 chunks) | `887735f791c8e0f9642b44dec37cec42446e898f63253ada66ccee419b5c8bb6` |
| Critic system instructions | `2952211880d550d48e01bb8101c183007457e7906ace3c82c1bebc95ae0a93b0` |
| Critic prompt / request | `3a0ec87fefe0eb33b72cb369a5100b27dd59bf9025b76e889924b1ea664d3f3e` |
| Template rules | `a796836e4bdb256ddbfbdc730c1b9aa3b907fac9fc79a54d52c1f56f3289c3e4` |
| Snapshot digest / audit id | `44cf6f11bc2ee5c4dd9132e02ae117f282eb7970d99b55a0983620fd4d268ff1` / `audit-f2d51a2ab527fc2d` |
| Model / provider | `gpt-6.1-terra` / `openai`, max output 12,000 |
| Quality / grounding pass thresholds | 0.72 / 0.72 (unchanged) |

The candidate was re-derived deterministically from saved Revision 7 and matched the frozen
artifact. Deterministic live validation was green; the same inputs, system instructions,
evidence, rules, model settings and snapshot were used for all three audits. The three
freeze/audit pairs are byte-identical for the input document, evidence block, Blueprint,
template rules and substantive Critic prompt messages. The three audit request files are
identical to each other (`774db928962fdb2cba82321b7862ba23a1526f31ff41a92acb205eae9a9cdd95`);
the three freeze request files are identical to each other
(`baa590a11c25013f...`). **Provenance note:** the audit request JSON records the requested
model field with the resolved model id (`gpt-6.1-terra`) while the freeze request JSON records
the client argument (`null`); the message arrays and model settings are identical and the
provider reported `gpt-6.1-terra` for all three responses. See section 7 for this residual
metadata issue.

### 2.5 CF-01/CF-02 deterministic confirmation and open clarifications

- Preflight **open clarifications: 0** before any paid call.
- **CF-01** (B23 four-ground repeated-rejection consistency): 6 findings reproduced on
  Revision 7 under the historical inputs, 0 findings on Revision 8.
- **CF-02** (zero external calls, including read-only calls, zero external writes): 52 findings
  reproduced on Revision 7, 0 findings on Revision 8.
- Candidate deterministic resolution: `all_resolved=true` for both families; all three audits
  reported **0 findings** in CF-01/CF-02 families. Confirmed.
- The audits themselves created **two local open clarification requests** in the private
  Scenario B clarifications DB because the findings are human-category findings:
  `clar-44a952d9f2e239bf` (primary high finding) and `clar-794216999d1297a9` (diagnostic 2
  medium payment finding). No customer contact, answer or closure was made.

### 2.6 Protected baseline

[phase5.19-protected-baseline.json](phase5.19-protected-baseline.json) was captured before the
calls. It covers 488 prior report/fixture files, audit entries `0001`–`0020`, Scenario B
revisions 1–7, Scenario A `data/runs.db` and `data/clarifications.db`, the historical
Scenario B clarification rows and the prior budget attempts/authorisation. Post-run
verification is in
[phase5.19-historical-invariants-after.json](phase5.19-historical-invariants-after.json):
`ok=true`, zero errors.

## 3. The three independent audits

All three calls are on the same frozen snapshot and were made only through the authorised
Critic client (`gpt-6.1-terra` / OpenAI). Every call returned `finish_reason=stop`, success
true, with one provider call each. No prior audit result was passed into another audit.

| # | Role | Freeze entry | Audit entry | Raw verdict / score | Calibrated verdict / score | Blocking / advisory | Execution | Document quality | Candidate Acceptance | Grounding | Hallucination | Cost (USD) |
|---:|---|---|---|---|---|---:|---|---|---|---|---:|---:|
| 1 | primary | `0021-freeze-audit-f2d51a2ab527fc2d` | `0022-audit-f2d51a2ab527fc2d` | FAIL / 0.78 | **FAIL / 0.70** | **1 / 0** | PASS | **FAIL** | **REJECTED** | 1.0 | 0.0 | 0.064185 |
| 2 | diagnostic | `0023-freeze-audit-f2d51a2ab527fc2d` | `0024-audit-f2d51a2ab527fc2d` | FAIL / 0.82 | **FAIL / 0.90** | 0 / **2** | PASS | **FAIL** | ACCEPTED | 1.0 | 0.0 | 0.015186 |
| 3 | diagnostic | `0025-freeze-audit-f2d51a2ab527fc2d` | `0026-audit-f2d51a2ab527fc2d` | PASS / 1.00 | **PASS / 1.00** | 0 / 0 | PASS | **PASS** | ACCEPTED | 1.0 | 0.0 | 0.007651 |

| # | Audit execution | Document quality | Candidate Acceptance | Human approval | Publication eligibility |
|---:|---|---|---|---|---|
| 1 (primary) | PASS | FAIL | REJECTED | NOT_REQUESTED | NOT_ELIGIBLE |
| 2 (diagnostic) | PASS | FAIL | ACCEPTED | NOT_REQUESTED | NOT_ELIGIBLE |
| 3 (diagnostic) | PASS | PASS | ACCEPTED | NOT_REQUESTED | NOT_ELIGIBLE |
| **Consolidated gate** | **PASS** | **FAIL** | **REJECTED** | **NOT_REQUESTED** | **NOT_ELIGIBLE** |

Per-call usage: prompt tokens **52,565** on each call; completion tokens **2,324**, **2,511** and
**1,004**; cached tokens **0**, **52,562** and **52,562**. Actual model/provider:
`gpt-6.1-terra` / `openai` on all three. Candidate Acceptance is evaluated by the unchanged
rule on each audit: primary rejected because it introduced a new blocking finding, while
diagnostic 2 and diagnostic 3 accepted the candidate because there were no new blocking
findings (diagnostic 2 still failed document quality with two advisory findings). The
owner-authorised all-three-pass gate is therefore not satisfied.

### 3.1 Findings as reported

1. **Primary, high, `commercial_risk`** — Clause 4.4 / Clause 15 / Schedule 2: the rule that
   only the six scheduled triggers release payment conflicts with the termination
   reconciliation entitlement to invoice the pro-rata value of an unfinished milestone and
   eligible third-party costs. The audit's remediation is to clarify that the six-trigger rule
   governs ordinary milestone payments and does not prevent the termination settlement, while
   preserving the protected amounts, cap and no-double-recovery rule; changing protected
   trigger wording requires a synthetic owner variation.
2. **Diagnostic 2, medium, `commercial_risk`** — same underlying payment-trigger / termination
   reconciliation conflict, described with the example of accepted story points in a milestone
   not yet at its acceptance trigger. The audit says a party could dispute whether the
   termination invoice is payable.
3. **Diagnostic 2, medium, `ambiguity`** — Clause 15.1: the material-breach termination clause
   states a 30-day cure period but does not identify the event that starts it; the parties
   could disagree whether the period expired before termination.

No finding was reported by the third diagnostic. The full per-audit results are in
[phase5.19-audit-1-report.json](phase5.19-audit-1-report.json),
[phase5.19-audit-2-report.json](phase5.19-audit-2-report.json) and
[phase5.19-audit-3-report.json](phase5.19-audit-3-report.json); the combined report is
[phase5.19-audit-report.json](phase5.19-audit-report.json).

### 3.2 Execution integrity of the paid phase

The primary call completed first. The initial post-processing step then interrupted before the
final report/evidence-summary files were written. **The primary audit was not re-run.** A
resume step verified the completed primary record and the unchanged frozen preflight, then made
only the two remaining authorised diagnostic calls (ordinals 2 and 3). The total number of
Critic calls is exactly **three**; the capture and audit trail show one freeze/audit pair per
call. The audit trail now has 26 records (`0001`–`0026`) and verifies successfully. The
post-processing interruption is recorded in the live result and audit report and did not change
any audit verdict or make an extra paid call.

## 4. Consolidated unique findings and discrepancy analysis

The consolidated comparison is [phase5.19-audit-comparison.json](phase5.19-audit-comparison.json)
/ [phase5.19-audit-comparison.md](phase5.19-audit-comparison.md); the compact findings record is
[phase5.19-findings-consolidated.json](phase5.19-findings-consolidated.json). The primary and
diagnostic-2 payment findings are consolidated into one unique finding because they identify
the same Clause 4.4 / Clause 15 / Schedule 2 conflict.

| ID | Issue family | Sources | Severity across audits | Classification | Parent-text verification |
|---|---|---|---|---|---|
| `REV8-FINDING-01` | payment trigger vs termination reconciliation | primary (1), diagnostic (2) | high / medium | **newly detected existing** | Quote "no other trigger releases payment" is in Revision 7; Clauses 4 and 15 are unchanged; verified |
| `REV8-FINDING-02` | Clause 15.1 cure-period start | diagnostic (2) | medium | **newly detected existing** | Quote "by written notice after a 30-day cure period" is in Revision 7; Clause 15 is unchanged; verified |

The existing Candidate Acceptance tracker recorded the current findings as origin
`Uncertain` (no previous-audit match and no supplied pre-existing map). The deterministic
parent-text check added to the comparison confirms that the quoted wording and the referenced
clauses are present and unchanged in Revision 7. They are therefore **pre-existing wording
newly detected**, not Revision 8 regressions. The unchanged CF-01 parent finding
(`acceptance_process` repeated-rejection limitation) is classified `Resolved` by all three
audits. No finding was repaired, suppressed, retried or re-audited.

### 4.1 Discrepancies across the audits

- Finding counts differ: primary **1**, diagnostic 2 **2**, diagnostic 3 **0**.
- Document-quality verdicts differ: primary and diagnostic 2 **FAIL**, diagnostic 3 **PASS**.
- The shared payment finding was rated **high** by the primary and **medium** by diagnostic 2
  (calibrated severity rule `acceptance_payment_blocking_contradiction` retained high for the
  primary's commercial-risk framing; diagnostic 2's wording stayed advisory).
- Candidate Acceptance statuses differ for the same discovery: primary `REJECTED`
  (new blocking finding), diagnostics 2 and 3 `ACCEPTED` (no new blockers). The
  all-three-pass gate is a separate owner condition and rejects the revision.
- Audit 3's clean PASS is a genuine disagreement about the presence of findings; it does not
  erase the findings of the other two audits.

### 4.2 Discrepancy analysis: (a) real defects, (b) possible false positives, (c) owner decisions

[phase5.19-discrepancy-analysis.json](phase5.19-discrepancy-analysis.json) /
[phase5.19-discrepancy-analysis.md](phase5.19-discrepancy-analysis.md) separates:

**A. Real document defects — 2.**
`REV8-FINDING-01` (payment-trigger/termination reconciliation conflict) is confirmed by two
independent audits and the quoted wording is pre-existing in Revision 7. `REV8-FINDING-02`
(the Clause 15.1 cure-period start ambiguity) is a pre-existing ambiguity reported by one
audit; it is preserved as a real drafting question for human review.

**B. Possible false positives — 0.**
No finding was shown to be contradicted by deterministic checks or by another audit's evidence.
The green deterministic checks do not disprove these wording-level legal-ambiguity findings;
they only show that the executable Scenario B checks did not cover them. No finding is silently
dismissed.

**C. Questions requiring the owner's decision — 4.**
`OD-1` — authorise or decline a new versioned Revision 9 / targeted repair phase (Phase 5.19
authorises no further paid call, repair or regeneration). `OD-2` — decide whether the protected
P1–P6 payment-trigger wording may be varied by a synthetic owner variation to align Clause 4.4
/ Schedule 2 with the Clause 15 termination reconciliation. `OD-3` — decide whether Clause
15.1 should state the event that starts the 30-day cure period. `OD-4` — decide how the two
local open clarification requests should be answered or dispositioned; Phase 5.19 authorises no
customer contact.

**CF-01/CF-02:** preflight reproduced both defects on Revision 7 and cleared them on
Revision 8; all three audits reported zero findings in those families; confirmation remains
true.

## 5. Outcome and persistence

**Revision 8 outcome: REJECTED.** The all-three-pass gate was not met: primary document
quality is FAIL with one high blocking finding, diagnostic 2 document quality is FAIL with two
medium advisory findings, diagnostic 3 passed, Candidate Acceptance overall is rejected, and
two local open clarifications exist. Per the failure outcome:

- Revision 8 was persisted in the Scenario B live store as **`rejected`** with parent Revision 7
  (`parent_number=7`, `parent_digest=873c1b5fcfd6432a95a6ef4344d8c94824518608c0d8b037ad7eda367eb3d94b`,
  `parent_audit_id=audit-0f797511301e994b`, primary verdict entry `0016`, text source entry
  `0020`). The revision row's audit group binds primary `0022` and diagnostics `0024`, `0026`,
  audit id `audit-f2d51a2ab527fc2d` and snapshot digest
  `44cf6f11bc2ee5c4dd9132e02ae117f282eb7970d99b55a0983620fd4d268ff1`.
- The Scenario B run row is `failed`, stage `critic`, `current_version=8`, cost USD 1.42757,
  with the rejection reason recorded. Publication mode remains `dry_run`.
- The five consolidated statuses are: `audit_execution_status=PASS`,
  `document_quality_status=FAIL`, `candidate_acceptance_status=REJECTED`,
  `human_approval_status=NOT_REQUESTED`, `publication_eligibility=NOT_ELIGIBLE`.
- **No final approval pack** was generated. There is no accepted PDF, no final Review Report,
  no acceptance pack and no digest-bound Jira/Notion dry-run plan. The preserved rejected
  candidate PDF is [phase5.19-revision-8-rejected-candidate.pdf](phase5.19-revision-8-rejected-candidate.pdf)
  (SHA-256 `aab9cb975987b788f64961c77f6233cda21faa9449cfc8aefd42ca2770a6ab9c`, consistency
  check passed) and the Word export is
  `phase5.19-revision-8-word.docx`
  (SHA-256 `f2c1b2cbc3f21fbe42c069b9d6d63af0ddef08120241886df9ca98a99446a622`).
- No human approval, publication, provisioning, Jira/Notion/Film/verifier call or customer
  contact was made. The two open clarification rows remain local and unanswered.
- The complete live result is [phase5.19-live-result.json](phase5.19-live-result.json)
  (SHA-256 `740b195da09cadc650170d727b81b69d286f830a5b3e4318d5023c775dfce097`).

## 6. Budget actuals

[phase5.19-budget.json](phase5.19-budget.json) (SHA-256
`452bf8952d76a99a7e18d765e3fc4c9210cc682223c7049eaf0840b68d7b8e55`) records:

| Item | USD |
|---|---:|
| Phase 5.19 cap | 3.000000 |
| Actual Critic cost (3 calls) | **0.087022** |
| Phase 5.19 remaining (returned to general budget) | **2.912978** |
| Prior total spent | 15.099945 |
| Total approved spent after Phase 5.19 | **15.186967** |
| Total approved remaining | **8.813033** |
| Legal / repair / embedding / regeneration / integration cost | 0.000000 |
| Projected worst case (3 calls) | 0.822111 |

All three calls stayed within the projection and phase cap. The continuation ledger cap
remains USD 5.00; the Phase 5.19 row is the only new authorisation row. The prior 11 attempt
rows are byte-preserved and a final check confirmed only 3 new attempts. External writes: 0.

## 7. Integrity, verification and gaps

**Verified.**
- Audit entries `0001`–`0020` are byte-identical to the preflight baseline; new entries are
  exactly `0021`–`0026` (three freeze/audit pairs). `verify_audit_store` succeeds with 26
  records. The three audits share one audit id, snapshot digest and group id, and their input
  documents, evidence, Blueprint, template rules and substantive prompt messages are identical.
- Scenario B revisions 1–7 are byte-identical at row level; no parent row or parent verdict was
  rewritten. Scenario A `data/runs.db` and `data/clarifications.db`, the main Scenario A
  history and the frozen `tests/fixtures/phase518_rev7` are unchanged. Prior reports and
  fixtures checked by the baseline (488 files) are unchanged except the append-only budget
  ledger and the expected Scenario B clarification effects described below.
- The final audit report is [phase5.19-audit-report.json](phase5.19-audit-report.json)
  (SHA-256 `702d009a802992622b6d4d039c957cfe6e9b62f241c1d963e22d24242ddd676d`); the
  digest-bound evidence/audit summary is
  [phase5.19-evidence-audit-summary.json](phase5.19-evidence-audit-summary.json)
  (SHA-256 `44f35f653b447c827b1362876f554afb3356a4daa62eef9ac2153da909d857f9`) and all
  artifact bindings validate.

**Gaps / limitations (preserved, not hidden).**
1. **Initial post-processing interruption.** The primary audit was valid and complete, but the
   first runner invocation crashed while writing final reports because the evidence summary
   tried to bind a not-yet-written report. The resume read the completed primary record and
   made only the two remaining authorised calls. Exactly 3 paid calls were made in total; the
   primary was never retried. The script defect was in post-processing, not in the audit
   verdicts; the incident and resumption are recorded in the audit report and live result.
2. **Freeze-vs-audit request metadata.** The frozen request JSON records
   `model_requested=null` (the client argument) while the audit request JSON records
   `model_requested=gpt-6.1-terra` (the resolved configured model). The message arrays, system
   instructions, evidence, rules, snapshot and actual reported model are identical across all
   three calls. The audit records are immutable; this non-substantive provenance metadata
   difference is recorded here rather than rewriting history.
3. **Local clarification side effects.** The existing `ClarificationStore` opened the private
   `data/scenario_b_live/clarifications.db`, migrated an `applied_revision` column onto the 14
   existing rows (their pre-existing column values remain byte-identical after normalisation)
   and inserted the two open requests created by the findings. The preflight condition of zero
   open clarifications held before any paid call; the audit-created open requests are preserved
   and were not answered or sent to a customer.
4. **No reconciliation re-audit.** The owner's no-retry/no-additional-audit rule was obeyed.
   The disagreement between the three audits on the two findings is preserved for the owner;
   it was not resolved by another paid call.
5. **Existing historical-state test assertions (not modified).** Two pre-existing tests
   intentionally assert the pre-Phase-5.19 live state and now fail by construction:
   `tests/test_phase517_scenario_b_revision_7.py::test_five_clarifications_closed_with_history_preserved`
   asserts zero open Scenario B clarifications, while the two audit-created local
   clarifications are legitimately open; and
   `tests/test_phase518_scenario_b_revision_8.py::test_historical_invariants_budget_and_live_store_are_pinned_to_revision_7`
   asserts the live store remains pinned to Revision 7, while this phase persisted the
   required Revision 8 row. Existing tests under `tests/` were not modified here; only new
   `test_phase519*` files were added. The lead / parallel test owner should update those two
   live-state assertions. The offline Scenario B source-build check remains green by validating
   the archived historical v1.5.0 configuration.
6. **Workspace.** No Workspace UI/store was refreshed or modified by this phase. The lead /
   other agent may refresh the real contour from the live store with exactly:

   ```bash
   .venv/bin/python scripts/phase517e_workspace_refresh.py --contour real \
     --require-revision 8 --require-audits 3
   ```

   This would display the rejected Revision 8 and its three audits; it does not approve,
   publish or provision anything.

## 8. Next-step proposal

1. **Owner decision:** choose `OD-1` / `OD-2` / `OD-3` / `OD-4` from the discrepancy analysis.
   If the owner wants the findings corrected, authorise a **new versioned revision / targeted
   repair phase** with its own frozen inputs, its own explicit cap and a new authorisation;
   Phase 5.19 ends here and authorises no further paid call, repair, regeneration or retry.
2. **If the owner declines repair:** keep Revision 8 rejected as the historical audited
   revision; no human approval or publication is eligible. The two open local clarification
   requests remain for a separately authorised disposition.
3. **Workspace:** run the refresh command in section 7 only when the lead chooses to expose the
   rejected Revision 8 and its three audits; Workspace access and approval remain separate
   human actions.
4. **No automatic approval, publication, provisioning, Jira/Notion, Film, verifier or customer
   action** is proposed or performed.

## 9. Artifacts

| Artifact | Purpose |
|---|---|
| [phase5.19-preflight.json](phase5.19-preflight.json) | Frozen preflight, hashes, roles, parent separation, budget and CF checks |
| [phase5.19-authorization.json](phase5.19-authorization.json) | Separate Phase 5.19 budget authorisation and spend checks |
| [phase5.19-config-neutralization.json](phase5.19-config-neutralization.json) | Effective-config neutralisation and archived v1.5.0 preservation |
| [phase5.19-protected-baseline.json](phase5.19-protected-baseline.json) | Pre-call historical invariants baseline |
| [phase5.19-audit-1-report.json](phase5.19-audit-1-report.json) / [2](phase5.19-audit-2-report.json) / [3](phase5.19-audit-3-report.json) | Independent audit results |
| [phase5.19-audit-report.json](phase5.19-audit-report.json) | Combined audit report with group binding and parent separation |
| [phase5.19-audit-comparison.json](phase5.19-audit-comparison.json) / [MD](phase5.19-audit-comparison.md) | Consolidated unique findings, CF confirmation and discrepancies |
| [phase5.19-findings-consolidated.json](phase5.19-findings-consolidated.json) | Compact consolidated findings |
| [phase5.19-discrepancy-analysis.json](phase5.19-discrepancy-analysis.json) / [MD](phase5.19-discrepancy-analysis.md) | (a) real defects, (b) possible false positives, (c) owner decisions |
| [phase5.19-budget.json](phase5.19-budget.json) | Actual spend, cap and remaining budget |
| [phase5.19-live-result.json](phase5.19-live-result.json) | Final persisted outcome and five statuses |
| [phase5.19-historical-invariants-after.json](phase5.19-historical-invariants-after.json) | Post-run historical verification |
| [phase5.19-evidence-audit-summary.json](phase5.19-evidence-audit-summary.json) | Digest-bound evidence and audit summary |
| [phase5.19-revision-8-rejected-candidate.pdf](phase5.19-revision-8-rejected-candidate.pdf) / `phase5.19-revision-8-word.docx` | Rejected candidate exports (status-note bound) |
| `data/scenario_b_live/audit-trail/audits/0021`–`0026` | Immutable freeze/audit records |
| `docs/fin-509/scenario-b/archive/controlled-live-config-v1.5.0.json` | Historical Phase 5.12C config preserved |
| `scripts/phase519_prepare.py`, `phase519_common.py`, `phase519_run.py`, `phase519_resume.py` | Offline preflight / paid audit / resume-finalisation scripts |
| `tests/test_phase519_effective_config.py`, `tests/test_phase519_audits_outcome.py` | Isolated Phase 5.19 tests (see command below) |

**Verification commands**

```bash
.venv/bin/python -m ruff check scripts/phase519_common.py scripts/phase519_prepare.py \
  scripts/phase519_run.py scripts/phase519_resume.py \
  src/sowsprint/review/scenario_b.py src/sowsprint/review/scenario_b_fixtures.py \
  tests/test_phase519_effective_config.py tests/test_phase519_audits_outcome.py
.venv/bin/python -m pytest -q tests/test_phase519_effective_config.py \
  tests/test_phase519_audits_outcome.py
```

No commit was made. Repository changes remain uncommitted for the lead.

> **SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.**
