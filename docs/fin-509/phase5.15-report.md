# Phase 5.15 report — Scenario B B10–B12, audit completeness, Revision 5 and one fresh audit

**Bottom line.** Phase 5.15A recorded owner decisions **B10–B12**, advanced the Scenario B
commercial record to **5.15A-1** and the fixed Blueprint to **v1.1.0**, and closed the two open
B10/B11 clarifications. Phase 5.15B added the five-state finding taxonomy, the five requested
deterministic checks, and the severity-downgrade analysis. Phase 5.15D built **Revision 5**
deterministically from Revision 4 and made the **one authorised fresh full Critic call**
(`gpt-6.1-terra`, **USD 0.051536**). The audit fixed all three Revision 4 findings, but returned
**five new findings: one high/blocking, three medium and one low**. Document quality is **FAIL**,
Candidate Acceptance is **REJECTED** and Revision 5 is persisted **rejected**. Human approval
remains **NOT_REQUESTED**; publication remains **NOT_ELIGIBLE**. No further paid call, Legal call,
LLM repair, full regeneration, external write, approval, publication, provisioning, verifier run,
Jira/Notion/Film call, customer contact or commit was made.

> **SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.** Nothing here is a
> real contract, signature, payment, legal opinion, publication or human approval.

## 1. Scope, authorisation and boundaries

- Phase 5.15A = owner decisions B10–B12, commercial/Blueprint/source/PDF synchronisation and
  clarification closures. 5.15B = classification extension, five deterministic checks and the
  severity-downgrade analysis. 5.15D = deterministic Revision 5 and the **one** authorised fresh
  full Critic audit.
- Phase 5.15 authorisation cap: **USD 3.00**, allocated from the existing remaining budget (no
  unused carry-over). The continuation ledger cap remains USD 5.00; no new cap was created.
- Authorised and used: **one** fresh full Critic call (`gpt-6.1-terra`); **zero** Legal calls;
  **zero** LLM repair calls; **zero** full SOW regenerations; dry-run; external writes **0**;
  no commit.
- Not touched: Scenario A files, `data/runs.db`, Scenario A rows in `data/clarifications.db`,
  Scenario B historical Revisions 1–4 audits/statuses, prior audit-trail entries `0001`–`0006`,
  `demo/`, `app.py`, Workspace UI/approval code and the 5.15E cleanup artifacts. Phase 5.15C
  Workspace and Phase 5.15E cleanup remain with their owners.
- The paid run was attempted only after the preflight confirmed all deterministic checks green,
  all three Revision 4 findings deterministically resolved, both clarifications closed and the
  immutable freeze written.

## 2. Phase 5.15A — B10–B12, Blueprint v1.1.0 and clarifications

### 2.1 New versioned commercial record and preserved history

The active record is **5.15A-1** (`docs/fin-509/scenario-b/commercial-terms.json`). The previous
**5.14B-1** record is preserved byte-for-byte at
`docs/fin-509/scenario-b/archive/commercial-terms-v5.14B-1.json`; the complete pre-5.15 active
fixture set is also preserved under `archive/phase5.14B-1/` with a SHA-256 manifest. The
5.13A-2 and 5.12B-1 archives remain intact. The new record adds the structured `owner_decisions`
block (B10–B12, clarification links, synthetic/non-approval flags), the B11 reconciliation
fields, the B12 `hypercare_acceptance_demonstration` object, and updates the payment,
acceptance, termination, precedence/record pointers and B7–B12 variation ids. B7–B9 core values
(liability, retention, SLA, precedence, P1 amount, USD 480,000 maximum) are unchanged.

The B7–B9 decisions and all historical commercial record versions remain valid.

### 2.2 Owner decisions B10–B12

| Decision | Clarification | Applied exactly |
|---|---|---|
| **B10** | `clar-27044a5c96ee520f` | **P1 earning trigger (confirms B8):** "P1 of USD 48,000 is earned upon completion of both the project kick-off and the recording of the initial agreed Blueprint version. No separate offline demonstration is required." Clause 4.2(a), `payment_schedule.P1`, Clause 15.3, Clause 4.4, `schedule_basis`, `assumptions_and_dependencies`, Schedule 2, synthetic sources and the PDF are synchronised. Clause 4.4 now distinguishes the standalone P1 trigger, P2–P5 milestone triggers and the Final-Acceptance P6 trigger. The project calendar start is the kick-off; P1 requires both cumulative conditions. |
| **B11** | `clar-973239f3b694b20c` | **Final-reconciliation deadline and dependent refund deadline:** "The Supplier shall prepare and deliver the final reconciliation statement to the Customer within ten (10) Business Days following the effective date of termination for convenience. Any actual overpayment shall be refunded within thirty (30) calendar days following the earlier of the delivery of the final reconciliation statement or the expiry of that ten-Business-Day period." Clause 15.5, Schedule 2, the structured reconciliation object, sources and PDF carry the exact text; a late delivery does not extend the refund period. B8 Credit Note, pro-rata, P1, P6, no double counting and USD 480,000 maximum remain. |
| **B12** | no open clarification | **SOWB-13 synthetic simulation:** a controlled synthetic simulation of a future Hypercare start within the M4 demonstration, in an isolated test context, may confirm the SOWB-13 criteria before M4 acceptance. The simulation must not start actual Hypercare or Warranty, create Final Acceptance, trigger P5 or P6, alter production records or call external integrations. Final Acceptance remains the sole start point. Clause 5.1, 6.1, 8.2, Clause 7, the acceptance procedure, Schedule 1/2, sources and PDF are synchronised. |

The owner-decision artifact [phase5.15a-owner-decisions.json](phase5.15a-owner-decisions.json)
and [phase5.15a-owner-decisions.md](phase5.15a-owner-decisions.md) record the decisions,
implementation and verification, and the boundary counters (0 paid calls, 0 external writes).

### 2.3 Blueprint v1.1.0

The fixed Blueprint `SOWB-BLUEPRINT-001` advanced to **v1.1.0**. Version **v1.0.0** is preserved
byte-for-byte at `docs/fin-509/scenario-b/archive/technical-blueprint-v1.0.0.json` with its
SHA-256. The v1.1.0 fixture records the previous version, its SHA-256 and the change history.
The M4 objective now reads "Complete synthetic compliance fixtures, hardening, cutover, and the
acceptance pack; demonstrate readiness for the start of hypercare and warranty without starting
either period." The SOWB-13 criterion is the isolated controlled synthetic simulation. Scope,
four milestones, 13 stories, 73 story points, the 16-week timeline and cost are unchanged.
Clause 2.1 was **not** synchronised to v1.1.0; this is one of the Revision 5 audit findings
(see section 5).

### 2.4 Clarifications

The two open requests were closed from B10 and B11 with preserved question/creation history and
implementation verification. The five historical answered rows are unchanged. The immutable
closure record is [phase5.15a-clarification-closures.json](phase5.15a-clarification-closures.json).
The failed Revision 5 audit subsequently created two **new** open requests (section 5.4); they
were not answered or invented.

## 3. Phase 5.15B — audit completeness

### 3.1 Five-state finding classification

`src/sowsprint/review/acceptance.py` now exposes the taxonomy **Resolved, Persisting, Newly
detected existing, Introduced regression, Uncertain** and the conservative
`classify_finding_origin` function. It reuses the Phase 4 matcher, requires verified parent-text
evidence before declaring a new finding "Newly detected existing" or "Introduced regression",
and reports `Uncertain` where the origin cannot be proven. Candidate Acceptance's decision rule,
thresholds and severity rules are unchanged.

Offline reclassification of the Revision 4 audit (historical audit not rewritten):
[phase5.15b-rev4-finding-classification.json](phase5.15b-rev4-finding-classification.json).
Its result:

- the three Revision 4 findings (`5; Schedule 1, SOWB-13`, `4; payment_schedule.P1`, `15`) were
  verified against the Revision 3 parent text and each is **Newly detected existing**;
- the Revision 3 intellectual-property finding, absent from Revision 4, is **Resolved**.

### 3.2 Five deterministic checks (implemented and run before the Critic)

`src/sowsprint/review/scenario_b_rules.py` adds the following named checks, exposed through
`advanced_deterministic_checks` and also included in `validate_live_document`:

1. **Dependency circularity** — no cycle among milestone acceptance, Final Acceptance,
   Hypercare, Warranty and payment triggers; the B12 simulation is an isolated leaf and does not
   start the actual periods. Negative tests remove the simulation or reintroduce the old M4
   objective.
2. **Payment-term consistency** — Clause 4, the SOW payment schedule, the structured commercial
   record, Schedule 2, P1/P6 trigger clarity and the six-trigger rule agree. Negative tests change
   a P1 percentage and the trigger rule.
3. **Financial deadlines** — Supplier final-reconciliation deadline (10 Business Days),
   dependent earlier-of refund deadline (30 calendar days), non-extension, net-30-day invoice
   term, ten-business-day acceptance review and 30-day convenience notice. Negative tests remove
   B11 and the deadline wording.
4. **No recurrence of resolved defects** — registry checks for the previously resolved
   liability, acceptance, retention, P1, reconciliation and SOWB-13 defects. Negative tests
   remove the approved IP statement and other resolved positions.
5. **Cross-surface consistency** — Blueprint id/version/SHA, Clause 3 and Schedule 1 match,
   Schedule 2 matches the structured commercial record, evidence ids and citations match the
   manifest, and the rendered PDF contains the synchronised clauses and schedules. Negative
   tests change an M4 objective and the schedule, and the rendered-PDF path is exercised by
   validation.

Result for Revision 5 before the paid call: **0 deterministic findings**; semantic support
**38/38**; live validation ok; PDF consistency ok; all three Revision 4 findings
deterministically resolved. Artifact:
[phase5.15b-deterministic-checks.json](phase5.15b-deterministic-checks.json).

### 3.3 Automatic HIGH→MEDIUM downgrade analysis

Analysis: [phase5.15b-severity-downgrade-analysis.md](phase5.15b-severity-downgrade-analysis.md).
**Conclusion: not justified as a general automatic rule for contradictions capable of blocking
acceptance or payment.** Category `ambiguity` is not a safe proxy for impact; Revision 4's
SOWB-13 finding was high and was downgraded to medium solely by the advisory ceiling. A future
narrow mandatory rule with acceptance/payment-gate patterns is recommended, but **no severity
rule was changed**: `SEVERITY_RULES_VERSION` remains `5.8B-1`. Revision 5's high finding was a
blocking category and was retained at high; no threshold, severity rule or Candidate Acceptance
was weakened or changed.

## 4. Phase 5.15D — Revision 5 candidate

- Parent: saved Revision 4 (`audit-462a27e9677a3d32`), snapshot
  `b18b67528b0e6426c0fbeb39f38469a34345abc8d5fd5928e29df8ed04f0ee12`, document
  `3e932e475801502b2db39a2c635538424476161f007529de8f1b1dcd4bdd94cc`.
- Revision 5: record revision **5**, internal `SOWDocument.revision` field **4**,
  user-facing/DB revision **5**.
- Candidate document SHA-256:
  `919867e7291abee16ddd4f988e305f4d23cea1bbf12d98ce9ef446085889b81f`.
- Changed clauses: **3, 4, 5, 6, 7, 8, 15**. Changed fields:
  `acceptance_process`, `assumptions_and_dependencies`, `blueprint_sha256`,
  `blueprint_version`, `change_control`, `compliance_notes`, `executive_summary`,
  `payment_schedule`, `schedule_basis`, `schedules`, `termination`.
  No unexpected clause/field changed; material regression **false**.
- B10/B11/B12 were synchronised from the structured record; Blueprint v1.1.0 is authoritative
  and Schedule 1 is regenerated from it. The historical Revision 3 and Revision 4 rebuild
  hashes remain unchanged (`f8e1bae4…` and `3e932e47…`).
- Sync/diff artifacts: [phase5.15b-revision-5-candidate.json](phase5.15b-revision-5-candidate.json),
  [phase5.15b-revision-4-to-5-diff.md](phase5.15b-revision-4-to-5-diff.md),
  [phase5.15b-revision-4-to-5-diff.json](phase5.15b-revision-4-to-5-diff.json).

The batch of changes passed all deterministic checks, but the independent Critic audit still
found the five issues below.

## 5. The one authorised Revision 5 audit

### 5.1 Pre-call freeze and cost guard

New immutable freeze row **`0007-freeze-audit-11faa7aab9b44f38`** and audit row
**`0008-audit-11faa7aab9b44f38`** were written; historical entries `0001`–`0006` were verified
unchanged. The freeze holds the Revision 5 document, input PDF, Blueprint, commercial record,
semantic matrix, evidence, template/rules, owner decisions, clarification closures, deterministic
checks, Revision 4→5 diff and the exact schema-prepared Critic request.

| Item | Value |
|---|---|
| Audit id | `audit-11faa7aab9b44f38` |
| Snapshot digest | `83342afb87fea04ccda2396a9acec7d4a02256f04ebb61fc11b1506f62b3e624` |
| Candidate document SHA-256 | `919867e7291abee16ddd4f988e305f4d23cea1bbf12d98ce9ef446085889b81f` |
| Input PDF file SHA-256 | `aa081294a45a7d4ab0fb153cef6e154726b2cff038582b1d5281789674bd6728` |
| Critic request SHA-256 | `5f1b917079ddb2f63e7bf6aec01a2f42b8d251973ce0eb1fb3d91a7446551ca1` |
| Prepared prompt SHA-256 | `629ff1ec783b6947f69398e92a0e071ea531e07cde38bde54ff1b10baba002a6` |
| Input-token estimate / max output | 37,124 / 12,000 |
| Pre-call worst case (actual price / shadow price) | USD 0.097124 / USD 0.212810 |
| Phase 5.15 cap / overall remaining before | USD 3.00 / USD 9.117578 |

Worst case fitted both the Phase 5.15 USD 3.00 allocation and the overall remaining budget. The
actual provider reported **32,971 prompt** and **3,713 completion** tokens, finish reason `stop`,
cached 0, cost **USD 0.051536**; exactly one Critic call was made. The request preserved in
`0008` matches the freeze at message level.

### 5.2 Result layers and five statuses

| Layer | Result |
|---|---|
| Raw Critic structured response | `passed: false`; quality **0.58**; grounding **1.0**; hallucination **0.0**; 5 findings; 1 blocking; no degradation |
| Severity calibration | all 5 findings retained; 1 blocking; final quality **0.50**; measured grounding **1.0** |
| Deterministic checks | blueprint conformance 0; schedule completeness 0; semantic support **38/38**; commercial consistency 0; five advanced checks 0; PDF consistency PASS |
| Document quality | **FAIL** — five active findings, one high/blocking |
| Audit execution | **PASS** |

**Five independent statuses**

| Status | Value |
|---|---|
| Audit execution | **PASS** |
| Document quality | **FAIL** |
| Candidate Acceptance | **REJECTED** |
| Human approval | **NOT_REQUESTED** |
| Publication eligibility | **NOT_ELIGIBLE** |

Candidate Acceptance: the rule was unchanged. It accepted the deterministic removal of the
Revision 4 defects but rejected the candidate because it introduces **one new blocking finding**;
it counted two exact removals and conservatively marked the P1 finding `Uncertain` because an
unrelated new finding shared Clause 4. The offline post-audit analysis confirms all three
Revision 4 defects are gone. The Candidate Acceptance result and historical audit are not
rewritten. Revision 5 is persisted **rejected** with parent Revision 4; the run is failed at
`current_version = 5`.

### 5.3 The five new findings

1. **`5; Schedule 1, SOWB-13` — high (blocking), commercial_risk; Newly detected existing.** The M4 pack must demonstrate
   SOWB-13, whose scenario requires all prior stories (including M4 stories SOWB-10–SOWB-12) to
   be accepted. Clause 5 has a timed review for milestone packs but no timed procedure for
   individual story acceptances before the M4 pack. A customer could withhold them, blocking
   P5 and Final Acceptance.
2. **`2` — medium, scope_drift; Introduced regression.** Clause 2.1 still incorporates Blueprint version 1.0.0 while
   the baseline and the rest of the draft say 1.1.0.
3. **`3; schedule_basis` — medium, ambiguity; Newly detected existing.** Delivery weeks counted from kick-off conflict
   with the rule that later dependent milestones start after preceding acceptance reviews; the
   M2 week-4 example is disputed.
4. **`5` — medium, ambiguity; Newly detected existing.** The final deemed-acceptance mechanism does not say how it
   operates if the final pack is handed over and its review period expires before M4 acceptance.
5. **`4; 15` — low, commercial_risk; Newly detected existing.** Clause 4.1 says "non-cancellable" third-party costs while
   Clause 15.3/Schedule 2 say "non-refundable".

### 5.4 Classification of the new findings and why they existed earlier

The one high finding was a pre-existing SOWB-13/story-acceptance gap that the B12 simulation did
not address. Four of the five are **Newly detected existing**; the Clause 2.1 Blueprint-version
mismatch is the only **Introduced regression**, caused by Revision 5 advancing the Blueprint to
v1.1.0 without synchronising Clause 2.1. The detailed analysis is
[phase5.15d-failure-analysis.md](phase5.15d-failure-analysis.md), with the machine-readable
classification [phase5.15d-finding-classification.json](phase5.15d-finding-classification.json).

The five new findings were not caught by the five deterministic checks because those checks do
not verify existence of an individual-story acceptance procedure, scan every clause for an
obsolete Blueprint version, resolve delivery-week/calendar arithmetic, order final deemed
acceptance before M4, or normalise the third-party-cost adjective. This is a coverage gap, not a
threshold or severity-policy change.

The failed audit created two new open clarification requests, which were **not** answered or
invented:

- `clar-3de6027021e7a282` — `5; Schedule 1, SOWB-13` individual M4 story-acceptance procedure.
- `clar-11d9a3a2664814fe` — `4; 15` non-cancellable vs non-refundable third-party costs.

### 5.5 Persistence

- Revision 5 row: **rejected**, parent Revision 4 (snapshot `b18b6752…`, audit
  `audit-462a27e9677a3d32`), audit `audit-11faa7aab9b44f38`, snapshot `83342afb…`.
- Run: **failed**, `current_version = 5`, dry-run, no publication.
- Rejected candidate PDF: [phase5.15-rejected-candidate.pdf](phase5.15-rejected-candidate.pdf).
- No accepted/final PDF, Workspace, review page, screenshots, approval, publication,
  provisioning, Jira/Notion/Film call, verifier or customer contact was produced.
- Full audit report: [phase5.15-audit-report.json](phase5.15-audit-report.json); audit call
  capture: [phase5.15-audit-call.json](phase5.15-audit-call.json); live result:
  [phase5.15-live-result.json](phase5.15-live-result.json).

## 6. Scenario B revision comparison (Revision 1–5)

| Rev | Kind | Store status | Audit execution | Document quality | Candidate Acceptance | Human approval | Publication | Quality (raw / calibrated) | Grounding | Findings (blocking) | Audit id |
|---:|---|---|---|---|---|---|---|---:|---:|---|---|
| 1 | Initial live generation + initial real audit | audited | PASS | FAIL | NOT_EVALUATED | NOT_REQUESTED | NOT_ELIGIBLE | 0.48 / 0.00 | 1.0 | 12 (8) | `audit-18f09d8a59c1638e` |
| 2 | Targeted structured repair + fresh audit | rejected | PASS | FAIL | REJECTED | NOT_REQUESTED | NOT_ELIGIBLE | 0.52 / 0.00 | 1.0 | 8 (5) | `audit-d08d8040e4a26621` |
| 3 | Deterministic B7–B9 assembly + fresh audit | rejected | PASS | FAIL | REJECTED | NOT_REQUESTED | NOT_ELIGIBLE | 0.70 / 0.70 | 1.0 | 1 (1) | `audit-5180ab6de428e31b` |
| 4 | Deterministic approved-IP-summary correction + fresh audit | rejected | PASS | FAIL | ACCEPTED | NOT_REQUESTED | NOT_ELIGIBLE | 0.58 / 0.85 | 1.0 | 3 (0) | `audit-462a27e9677a3d32` |
| 5 | Deterministic B10–B12 + Blueprint v1.1.0 + fresh audit | **rejected** | **PASS** | **FAIL** | **REJECTED** | **NOT_REQUESTED** | **NOT_ELIGIBLE** | **0.58 / 0.50** | **1.0** | **5 (1)** | `audit-11faa7aab9b44f38` |

Revision 5 parent lineage: parent number 4, parent digest
`b18b67528b0e6426c0fbeb39f38469a34345abc8d5fd5928e29df8ed04f0ee12`, parent audit id
`audit-462a27e9677a3d32`. Revisions 1–4 remain unchanged. The machine-readable table is
[phase5.15-revision-comparison.json](phase5.15-revision-comparison.json).

**Working revision:** none accepted/final. Revisions 2–5 are rejected; the canonical saved
Revision 1 is `audited` but is not an approved or final revision. The run is failed at
`current_version = 5`.

## 7. Budget

| Item | USD |
|---|---:|
| Approved project budget | 24.000000 |
| Total approved spent before 5.15D | 14.882422 |
| Overall remaining before 5.15D | 9.117578 |
| Phase 5.15 authorisation cap | 3.000000 |
| Pre-call worst case (actual price / shadow price) | 0.097124 / 0.212810 |
| Actual 5.15D Critic spend (1 call) | **0.051536** |
| Legal / LLM repair / embedding spend | 0.000000 / 0.000000 / 0.000000 |
| Phase 5.15 remaining after | **2.948464** |
| Ledger continuation spent after | 1.174561 (of 5.00 cap, remaining 3.825439) |
| Total approved spent after | **14.933958** |
| Overall remaining after | **9.066042** |

Call detail: `gpt-6.1-terra` / OpenAI, prompt **32,971** tokens, completion **3,713** tokens,
cached 0, finish reason `stop`, cost **USD 0.051536**. Historical ledger attempts 1–4 are
preserved; attempt 5 is the single Phase 5.15D call. The ledger cap of USD 5.00 was not changed.
Budget artifact: [phase5.15-budget.json](phase5.15-budget.json).

## 8. Tests, ruff and historical invariants

- **Ruff:** `ruff check .` — **all checks passed**.
- **Targeted tests:** **127 passed** across the Phase 5.13/5.14/5.15 Scenario B rule, owner,
  audit-result, audit-trail, isolation, fixture, workflow and Revision 5 tests, plus **21 passed**
  in the Phase 5.12B live-input/audit-trail tests. **Full suite deferred to the lead** because
  parallel agents may be using the shared environment; no full-suite claim is made.
- **New tests:** classification taxonomy, Revision 4 reclassification, B10–B12 sync, Blueprint
  v1.1.0 preservation, deterministic Revision 5 build, historical Revision 3/4 hashes, five
  negative deterministic-check mutations, clarification closures, audit outcome/budget/trail,
  failure classification and historical-integrity checks.
- **Historical invariants:** [phase5.15-integrity-verification.json](phase5.15-integrity-verification.json)
  confirms audit entries `0001`–`0006`, Scenario B revisions 1–4, the five historical
  clarification rows, budget attempts 1–4 and the Scenario A files/stores are unchanged. The
  pre-change snapshot is [phase5.15a-pre-change-snapshot.json](phase5.15a-pre-change-snapshot.json).
  Audit-trail verification: 8 records, 78 files, no errors. Baseline pre-call and post-call
  checks passed (231 protected files, budget attempts preserved).
- The mandatory pytest isolation and SQLite write guard remain in place.

## 9. Remaining owner/legal questions

1. **High blocking finding:** decide the individual M4 story-acceptance procedure (timed review,
   reasoned rejection, escalation) and whether/how it is recorded; this is the gate that blocked
   Revision 5.
2. **Clause 2.1 Blueprint version:** fix the Revision 5 regression to v1.1.0.
3. **Schedule weeks:** distinguish delivery-effort weeks from elapsed calendar weeks and state
   how review/remediation periods move milestones.
4. **Final deemed acceptance:** specify the final-pack review timing when handed over before M4
   acceptance, preserving Final Acceptance as the sole start point.
5. **Third-party costs:** use the approved "documented non-refundable third-party costs at
   actual cost" formulation consistently.
6. **New open clarifications:** `clar-3de6027021e7a282` and `clar-11d9a3a2664814fe` require owner
   input; do not treat them as answered.
7. **New evidence/Blueprint change:** any owner decision on these points will require a new
   commercial/Blueprint version, a deterministic repair, and a **new separately authorised**
   fresh audit. The Phase 5.15 one-call authorisation is exhausted.
8. **Human approval / publication / provisioning:** remain NOT_REQUESTED / NOT_ELIGIBLE. Real
   legal review remains pending; the synthetic confirmations are not a legal opinion.

## 10. Recommendation

Stop here for Phase 5.15. Revision 5 removed all three Revision 4 findings and passed every
deterministic check, but the one authorised audit found a **new high blocking finding** (the M4
individual-story acceptance gate) plus four other issues, and introduced one Blueprint-version
regression in Clause 2.1. Do not approve, publish, provision or treat Revision 5 as final. On a
separate authorisation, repair the five findings and the new open clarifications, extend the
deterministic checks to cover the gaps identified in
[phase5.15d-failure-analysis.md](phase5.15d-failure-analysis.md), rebuild a new revision and run
one new full audit. Only a future revision that passes all gates may proceed to the Workspace
approval path.

## 11. Artifacts

- **Owner decisions / Blueprint:** [phase5.15a-owner-decisions.json](phase5.15a-owner-decisions.json),
  [phase5.15a-owner-decisions.md](phase5.15a-owner-decisions.md),
  [technical-blueprint.json](scenario-b/technical-blueprint.json),
  [v1.0.0 archive](scenario-b/archive/technical-blueprint-v1.0.0.json),
  [commercial record 5.15A-1](scenario-b/commercial-terms.json),
  [5.14B-1 archive](scenario-b/archive/commercial-terms-v5.14B-1.json).
- **Clarifications:** [phase5.15a-clarification-closures.json](phase5.15a-clarification-closures.json).
- **Revision 5 build:** [phase5.15b-revision-5-candidate.json](phase5.15b-revision-5-candidate.json),
  [Revision 4→5 diff MD](phase5.15b-revision-4-to-5-diff.md),
  [diff JSON](phase5.15b-revision-4-to-5-diff.json),
  [five checks](phase5.15b-deterministic-checks.json),
  [severity analysis](phase5.15b-severity-downgrade-analysis.md).
- **Classification:** [Revision 4 reclassification](phase5.15b-rev4-finding-classification.json),
  [post-audit Revision 5 classification](phase5.15d-finding-classification.json),
  [failure analysis](phase5.15d-failure-analysis.md).
- **Execution and audit:** [preflight](phase5.15-preflight.json),
  [protected baseline](phase5.15-protected-baseline.json),
  [pre-change snapshot](phase5.15a-pre-change-snapshot.json),
  [input freeze](phase5.15-input-freeze.json),
  [Revision 5 input PDF](phase5.15-revision-5-input.pdf),
  [audit call capture](phase5.15-audit-call.json),
  [full audit report](phase5.15-audit-report.json),
  [live result](phase5.15-live-result.json),
  [budget summary](phase5.15-budget.json),
  [rejected candidate PDF](phase5.15-rejected-candidate.pdf),
  [integrity verification](phase5.15-integrity-verification.json),
  [revision comparison](phase5.15-revision-comparison.json).
- **Immutable audit rows:** `0007-freeze-audit-11faa7aab9b44f38` and
  `0008-audit-11faa7aab9b44f38` under `data/scenario_b_live/audit-trail/audits/`.
- **Private stores:** Scenario B `runs.db` (Revision 5 rejected, run failed at 5);
  Scenario B `clarifications.db` (two B10/B11 closures, two new open requests).

No commit was created. Changes are left uncommitted for the lead.
