# Phase 5.16 report — Scenario B B13–B18, Revision 6, deterministic checks, prepared severity rule and three independent audits

**Bottom line.** Phase 5.16A recorded owner decisions **B13–B18**, advanced the Scenario B
commercial record to **5.16A-1** and the fixed Blueprint to **v1.2.0**, closed both
clarifications from Phase 5.15, and synchronised every active surface. Phase 5.16B built
**Revision 6** deterministically, added the seven requested deterministic checks and
historical-defect reproductions, kept all thresholds/grounding/Candidate Acceptance unchanged,
and separately prepared but did **not activate** the HIGH→MEDIUM severity rule change. Phase
5.16C ran **exactly three** independent Critic audits (`gpt-6.1-terra`) against one frozen
Revision 6 (one pre-assigned primary plus two diagnostics), with identical document,
Blueprint, evidence, system instructions, rules, calibration and model settings. All three
audits completed (`audit execution PASS`), all three removed the five Revision 5 findings
(`Candidate Acceptance ACCEPTED`), but all three failed document quality because new active
findings remained. The primary audit returned five advisory findings (zero blocking); the
diagnostics returned four and three. **Revision 6 is persisted rejected**, the run is failed at
`current_version = 6`, human approval remains **NOT_REQUESTED**, publication remains
**NOT_ELIGIBLE**, and no retry, Legal call, LLM repair or full regeneration was made.

> **SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.** Nothing here is a
> real contract, signature, payment, legal opinion, publication or human approval.

## 1. Scope, authorisation and boundaries

- **5.16A:** B13–B18 owner decisions, commercial record 5.16A-1, Blueprint v1.2.0, all active
  surfaces/PDF, and closure of the two open Phase 5.15 clarifications.
- **5.16B:** deterministic Revision 6 from saved Revision 5, seven new deterministic checks,
  historical-defect reproduction tests, and the separate prepared HIGH→MEDIUM rule change.
- **5.16C:** three independent audits of the same frozen Revision 6, primary pre-assigned as
  audit 1 and diagnostics as audits 2 and 3.
- **Authorisation and use:** Phase 5.16 cap **USD 3.00** from the existing overall remaining
  budget; **exactly 3** Critic calls were made; **0** Legal calls; **0** LLM repair calls; **0**
  full regenerations; dry-run; **0** external writes; no commit, approval, publication,
  provisioning, Jira/Notion/Film call, verifier run or customer contact.
- **Historical boundaries:** Scenario A files/stores, `data/runs.db`, `data/clarifications.db`,
  `demo/`, Workspace UI/approval code and the 5.16D/5.16E owners' artifacts were not touched.
  Scenario B Revisions 1–5, prior audit-trail entries `0001`–`0008` and the historical
  clarification rows were verified unchanged.
- **New consequence of the failed audits:** the Critic workflow created **five new open
  clarification requests** from the active findings. They were not answered, invented or
  treated as closed; they are listed in section 8.

## 2. Phase 5.16A — B13–B18, Blueprint v1.2.0 and clarifications

### 2.1 New versioned commercial record and preserved history

The active record is **5.16A-1** (`docs/fin-509/scenario-b/commercial-terms.json`). The
previous **5.15A-1** record is preserved byte-for-byte at
`docs/fin-509/scenario-b/archive/commercial-terms-v5.15A-1.json`; the complete pre-5.16 active
fixture set is also preserved under `archive/phase5.15A-1/` with a SHA-256 snapshot manifest.
The 5.13A-2, 5.14B-1 and 5.15A-1 archives remain intact. B7–B12 values (liability, retention,
SLA, precedence, P1, reconciliation, USD 480,000 maximum, B10 P1 trigger, B11 deadlines,
B12 simulation) are unchanged. The new record adds the structured `individual_story_acceptance`,
`third_party_costs`, `delivery_schedule`, `final_acceptance_review` and
`retention.simulation` objects and updates the acceptance, payment trigger, pro-rata,
termination, retention, variation and change-control pointers.

### 2.2 Owner decisions B13–B18

| Decision | Clarification | Applied exactly |
|---|---|---|
| **B13** | `clar-3de6027021e7a282` | **Individual Story Acceptance — M4:** before the SOWB-13 acceptance pack, SOWB-10, SOWB-11 and SOWB-12 are individually accepted through the approved **5-Business-Day** review, reasoned rejection, **10-Business-Day** correction, **5-Business-Day** re-review and **2-Business-Day** escalation to an authorised Customer representative. Deemed acceptance is solely for the SOWB-13 prerequisite and forming the M4 acceptance pack; it is not M4 acceptance, Final Acceptance or authorisation of P5/P6. Pro-rata on early termination counts only story points accepted by the Customer in writing; automatic sequencing acceptance is not financial confirmation. SOWB-13 is accepted with M4 and needs no preliminary acceptance; SOWB-1–9 are confirmed by prior milestone acceptance; decisions/rejections/deadlines/escalations are recorded with story ID and timestamp. Clause 5.1A/5.1B, Clause 15.4, Schedule 2, acceptance_process, assumptions, evidence and PDF were synchronised. |
| **B14** | `clar-11d9a3a2664814fe` | **Third-party costs:** confirms B8. The exact sentence **"Documented non-refundable third-party costs at actual cost."** is used in Clause 4.1, Clause 15.3, Schedule 2, structured fields, evidence and PDF. No double recovery; the total remains within **USD 480,000**. The prohibited "non-cancellable" wording is gone. |
| **B15** | none | **Blueprint consistency:** Clause 2.1 now uses **SOWB-BLUEPRINT-001 v1.2.0**. Every explicit current Blueprint version reference comes from the one Blueprint fixture version source; the automatic check covers document, clauses, schedules, metadata/free text, executive summary, PDF, Word surface and the Jira/Notion plan. Blueprint v1.1.0 and v1.0.0 are preserved in the archive with SHA-256 and change history; historical documents are not overwritten. |
| **B16** | none | **Weeks vs calendar:** M1 weeks 1–3 (3), M2 4–7 (4), M3 8–12 (5), M4 13–16 (4), total **16 sequential work weeks**. M1 starts at kick-off. Each next dependent milestone starts after completion of work **and** acceptance of the previous milestone, including permitted deemed acceptance. Acceptance/correction/re-review periods extend calendar duration only beyond the corresponding work period, are automatically included and are not double-counted. Other changes require Clause 7. Clause 3.1, schedule_basis, assumptions, Blueprint DoD, Schedule 1 and the derived calendar dates in the Jira/Notion plan were synchronised. |
| **B17** | none | **Final deemed acceptance:** exact wording: *"The ten-Business-Day Final Acceptance review period shall commence on the later of the acceptance of Milestone M4, including deemed acceptance, and the delivery of the complete Final Acceptance Pack."* A pack delivered before M4 acceptance remains valid if current and complete; review starts after M4 acceptance. Without reasoned rejection or written acceptance in the period, final deemed acceptance occurs. Existing correction/re-review rules remain. Final Acceptance is the sole trigger for Hypercare, Warranty and P6. Clause 5.5, Clause 5.5A, acceptance_process, commercial record and Schedule 2 carry it. |
| **B18** | none | **Retention simulation:** an isolated time simulation in an isolated test context may verify retention-period expiry, mandatory deletion, temporary archiving and deletion-event logging before M4 acceptance. It must not change actual retention periods, delete working data or create Final Acceptance. The 90/30 calendar-day retention and mandatory final deletion remain. Clause 10.3A, the SOWB-10 acceptance criterion, the structured retention object and the evidence carry it; the SOWB-10 criterion now expressly permits the simulation so the old M4/Final-Acceptance circularity is removed. |

### 2.3 Blueprint v1.2.0 and clarifications

- Blueprint `SOWB-BLUEPRINT-001` **v1.2.0** SHA-256
  `d24d1e6805feca68c1c41f3c6b9fde44bc8f332f1b42e5a33c5ad118a21b4553`; v1.1.0 and v1.0.0 are
  preserved with their SHA-256 values in `change_history` and in the archive. Scope, four
  milestones, 13 stories, 73 story points, 16-week delivery effort and cost are unchanged.
- `clar-3de6027021e7a282` and `clar-11d9a3a2664814fe` were closed from B13 and B14 with
  preserved question/creation history, linked owner decision, applied wording and
  implementation verification. The closure artifact records two open before, zero open after,
  seven historical rows unchanged, and no customer contact.
- Synchronised supporting inputs: semantic support matrix
  `scenario-b-semantic-support-5.16A-1`; controlled-live config
  `SCENARIO-B-CONTROLLED-LIVE-001` v1.3.0; both pre-fixed Blueprint references in the business
  brief and live config at v1.2.0; regenerated evidence manifest/confirmation hashes; the
  Jira/Notion plan combines v1.2.0 with calendar dates that include the contractual review
  periods.
- Owner-decision artifacts [phase5.16a-owner-decisions.json](phase5.16a-owner-decisions.json)
  and [phase5.16a-owner-decisions.md](phase5.16a-owner-decisions.md) record B13–B18 and the
  Blueprint change.

## 3. Phase 5.16B — deterministic Revision 6

### 3.1 Revision 6

- Parent: saved Revision 5 (`audit-11faa7aab9b44f38`, document SHA-256
  `919867e7291abee16ddd4f988e305f4d23cea1bbf12d98ce9ef446085889b81f`).
- Revision 6 document SHA-256
  `51fbc44679668dd8b21e062a66a2b42cc6653c321daa280203032c52cd2efae0`.
- Candidate artifact: [phase5.16b-revision-6-candidate.json](phase5.16b-revision-6-candidate.json).
- Changed clauses: **2, 3, 4, 5, 7, 10, 15**. Changed fields:
  `acceptance_process`, `assumptions_and_dependencies`, `blueprint_sha256`,
  `blueprint_version`, `change_control`, `compliance_notes`, `data_protection`,
  `executive_summary`, `payment_schedule`, `schedule_basis`, `schedules`, `termination`.
  Material regression: **false**. No unexpected clause or field changed.
- Revision 5→6 diff: [phase5.16b-revision-5-to-6-diff.md](phase5.16b-revision-5-to-6-diff.md)
  and [phase5.16b-revision-5-to-6-diff.json](phase5.16b-revision-5-to-6-diff.json).
- The candidate rendered cleanly to PDF and Word surfaces; PDF consistency passed. The
  required semantic claims were **45/45** verified, grounding **1.0**, grounding formula
  unchanged.

### 3.2 The seven deterministic checks and regression reproductions

All seven checks were green on Revision 6 before any paid call
([phase5.16b-deterministic-checks.json](phase5.16b-deterministic-checks.json)):

1. **Mandatory prerequisite procedures** — milestone review, B13 individual story
   acceptance for SOWB-10 to SOWB-12, and B17 Final Acceptance review all have described
   procedures.
2. **Acceptance dependency circularity** — no cycle among stories, individual story
   acceptance, milestones, Final Acceptance, Hypercare, Warranty, retention demonstration and
   payments.
3. **Blueprint reference consistency** — every current reference uses v1.2.0, including
   Clause 2.1, free text, schedules, executive summary, PDF, Word and Jira/Notion plan.
4. **Calendar arithmetic consistency** — sequential work weeks 1-3/4-7/8-12/13-16, automatic
   inclusion of the contractual review periods, no double counting. Computation tests cover
   timely acceptance, early acceptance, no response, rejection and resubmission (timely
   165 calendar days, early 155, no response 165, rejection 193, resubmission 184 for the
   approved fixture).
5. **Commercial terminology consistency** — exact B14 wording, no double recovery, USD
   480,000 maximum, no "non-cancellable" leftover.
6. **Future-event demonstration** — B12 Hypercare/Warranty visibility and B18 retention
   expiry are demonstrated by isolated simulations without starting the actual periods,
   deleting working data or creating Final Acceptance.
7. **Revision 5 regression** — the five Revision 5 findings are deterministically resolved.

Every new check was also run against saved Revision 5: each reported its target defect on
Revision 5 and reported zero findings on Revision 6
([phase5.16b-historical-repro-checks.json](phase5.16b-historical-repro-checks.json)). The
existing Phase 5.15 checks (circularity, payment terms, deadlines, resolved-defect
recurrence, cross-surface) remained green. **No threshold, grounding formula, severity
calibration or Candidate Acceptance rule was changed for this work.**

### 3.3 Prepared HIGH→MEDIUM rule change (not activated)

Artifacts: [phase5.16b-severity-rule-change.md](phase5.16b-severity-rule-change.md),
[phase5.16b-severity-rule-change.json](phase5.16b-severity-rule-change.json). Status:
**prepared, not activated**; active severity rules version remains **`5.8B-1`**.

A narrow mandatory rule `acceptance_payment_blocking_contradiction` requires (a) a
contradiction/circularity/conflict/unresolvable condition, (b) an acceptance, Final
Acceptance, payment, milestone, Hypercare or Warranty gate, and (c) blocking/prevention
language. It keeps such findings at HIGH instead of the advisory HIGH→MEDIUM ceiling.
Positive tests: two acceptance/payment-blocking contradictions are downgraded to MEDIUM under
the active `5.8B-1` rule and remain HIGH under the prepared `5.16B-1` rule. Negative tests:
stylistic ambiguity and non-blocking acceptance style remain MEDIUM under both. The three
Phase 5.16C audits used **only the unchanged active calibration**.

## 4. Phase 5.16C — three independent audits of one frozen Revision 6

### 4.1 Freeze, independence and identity

- One frozen Revision 6, snapshot digest
  `81da638331ae173e852d3d8ecaef7f86a2611d6df2dde93a9f524a587f89b856`, audit id
  `audit-14a898e3385500ea`. All three audit requests are byte-identical at message level:
  same document, Blueprint v1.2.0, evidence, system instructions, rules/calibration and
  model settings (`gpt-6.1-terra`, max output 12,000, max retries 1, temperature 0.1).
  The only provider-side difference is prompt caching on audits 2 and 3.
- Each audit has its own immutable **freeze + audit** trail pair:
  `0009-freeze-audit-14a898e3385500ea` / `0010-audit-14a898e3385500ea` (primary),
  `0011-freeze-audit-14a898e3385500ea` / `0012-audit-14a898e3385500ea` (diagnostic 2),
  `0013-freeze-audit-14a898e3385500ea` / `0014-audit-14a898e3385500ea` (diagnostic 3).
  Entries `0001`–`0008` are unchanged.
- Primary was assigned in advance as audit 1; diagnostics were not cherry-picked and no
  prior audit result was passed to the next call.

### 4.2 Per-audit results

| Audit | Role | Raw quality | Calibrated quality | Blocking | Advisory | Grounding | Document quality | Audit execution | Candidate Acceptance | Prompt / completion / cached tokens | Cost USD |
|---:|---|---:|---:|---:|---:|---:|---|---|---|---|---:|
| 1 | primary | 0.69 | 0.80 | 0 | 5 | 1.0 | **FAIL** | PASS | **ACCEPTED** | 40,741 / 2,758 / 0 | 0.054531 |
| 2 | diagnostic | 0.70 | 0.80 | 0 | 4 | 1.0 | **FAIL** | PASS | **ACCEPTED** | 40,741 / 2,671 / 40,738 | 0.015395 |
| 3 | diagnostic | 0.80 | 0.85 | 0 | 3 | 1.0 | **FAIL** | PASS | **ACCEPTED** | 40,741 / 2,369 / 40,738 | 0.013885 |

All three audits: human approval **NOT_REQUESTED**; publication **NOT_ELIGIBLE**. Total:
**$0.083811**, 122,223 prompt tokens, 7,798 completion tokens, 81,476 cached tokens.
No audit returned a blocking finding. The unchanged Candidate Acceptance rule accepted
Revision 6 because all five Revision 5 findings were removed and no new blocking finding or
material regression was found; the stricter document-quality gate failed because active
findings remained.

### 4.3 Findings and comparison

Per-audit issue sets: primary **{P6 timing, repeat rejection, invoice cap, Business Day,
revision traceability}**; diagnostic 2 **{P6 timing, repeat rejection, acceptance-pack
statement, revision traceability}**; diagnostic 3 **{P6 timing, GDPR principles,
revision traceability}**.

**Common to all three audits (2):**

- **P6 review timing / early certificate** — medium in all three. The P6 trigger says payment
  follows the ten-Business-Day Final Acceptance review period, while Clause 5 permits a final
  acceptance certificate during that period and says Final Acceptance is the sole trigger for
  P6. Severity agrees; category differs (primary `commercial_risk`, diagnostics `ambiguity`).
- **Revision 5 vs Revision 6 traceability** — low in all three. The document's internal
  revision field is 5 (0-based), while the evidence says B13–B18 are applied in Revision 6.

**Shared by two audits:**

- **Repeated-rejection limitation** — medium in primary and diagnostic 2. Clause 5.4 limits a
  repeated rejection to the earlier stated non-conformities; no exception is stated for a new
  material defect introduced by remediation.

**Unique to one audit:**

- **Primary only:** gross-invoice cap vs additional invoice/Credit Note reconciliation
  (medium, `commercial_risk`); "Business Day" is not defined (medium, `ambiguity`).
- **Diagnostic 2 only:** the acceptance-pack contents list does not expressly require the
  REQ-B-06 statement that no real approval or external write has occurred (medium,
  `scope_drift`).
- **Diagnostic 3 only:** Clause 10.2's broad "GDPR principles are implemented" claim is not
  substantiated by the cited synthetic DPO record (medium, `unsupported_claim`).

**Overlap metrics** ([phase5.16c-audit-comparison.json](phase5.16c-audit-comparison.json)):

- Pairwise Jaccard of **normalised semantic issue sets**: primary–diagnostic 2 **0.500**,
  primary–diagnostic 3 **0.333**, diagnostic 2–diagnostic 3 **0.400**.
- Pairwise Jaccard of **literal normalised finding sets**: **0.000** for every pair. The three
  reports identify the same two core issues with different wording, which is why semantic
  normalisation is necessary.
- Severity agreement on the two common issues: **2/2**; category agreement: **1/2**.
- Mean pairwise description-token Jaccard for the common issues: **0.602** (P6 timing) and
  **0.553** (revision traceability).
- Contradictory conclusions: **none** in the five statuses (all three: execution PASS,
  document quality FAIL, Candidate Acceptance ACCEPTED, human approval NOT_REQUESTED,
  publication NOT_ELIGIBLE). Finding counts, raw scores and completion tokens vary across
  runs, so advisory finding discovery is not fully reproducible.
- The run's conservative automatic matcher counted the diagnostic repeat-rejection wording
  as a new material finding because the phrasing differed lexically; the semantic
  normalisation above classifies it as **shared with the primary**. This does not change the
  verdict because the primary already failed document quality.

### 4.4 Origin of the new findings and why they were not detected earlier

| New finding | Audits | Origin vs Revision 5 | Why not caught in Phase 5.15/5.16B |
|---|---|---|---|
| P6 review timing / early certificate | 1, 2, 3 | **Introduced by Revision 6** — the new P6 trigger wording added "after the ten-Business-Day Final Acceptance review period" while Clause 5 allows an early certificate; B17's own later-of rule is otherwise correct. | The 5.15 findings were different; 5.16B checks verified B17 wording, not the P6-trigger/early-certificate interaction. |
| Repeated-rejection limitation | 1, 2 | Newly detected existing | Clause 5.4 was unchanged from Revision 5; the 5.15 audit did not raise it and the 5.16B checks did not test new defects introduced by remediation. |
| Invoice cap vs additional invoice | 1 | Newly detected existing | B8 Clause 15.3/15.5 was unchanged; the 5.16B checks did not model the gross-invoice cap with credits and later additional invoices. |
| Business Day undefined | 1 | Newly detected existing | "Business Day" was used before; B13/B16 added more periods but no definition. |
| Revision field vs user-facing revision | 1, 2, 3 | Newly detected existing, amplified by Revision 6 evidence text | The 0-based `revision` field and user-facing label pattern existed before; the new "Revision 6" evidence text made the mismatch explicit. |
| Acceptance-pack "no real approval/external write" statement | 2 | Newly detected existing | REQ-B-06 required the statement; Clause 5.1's pack list already existed and the 5.15 audit did not raise it. |
| GDPR principles / DPO evidence | 3 | Newly detected existing | Clause 10.2 and the DPO evidence were unchanged; the 5.16B checks tested retention simulation, not GDPR claim support. |

The five Revision 5 findings were deterministically verified as resolved. The remaining new
findings are advisory (zero blocking) but still fail document quality. The primary finding
count (5) and the two diagnostics (4 and 3) are consistent with the common core of two issues
plus varying coverage of latent defects; the reproducibility experiment therefore shows a
stable core and non-deterministic discovery of peripheral defects.

**Possible false positives / lower-confidence findings.** The P6 timing finding is a genuine
drafting ambiguity introduced by the P6 trigger edit. The revision-number finding is partly a
convention artifact (the stored `revision` field is 0-based; the user-facing revision is 6),
but the evidence's explicit "Revision 6" reference makes the clarity issue real. The
acceptance-pack finding may be a false positive if the synthetic confirmations and TEST ONLY
notice already convey the intended statement; it is still an express pack-contents gap
against REQ-B-06. The GDPR finding is a synthetic disclosure-quality issue, not a real
compliance conclusion; the evidence supports the controls but not the broad "GDPR principles"
claim. The repeated-rejection and invoice-cap findings are genuine drafting/reconciliation
gaps. No finding was discarded.

## 5. Outcome, persistence and revision lineage

- **Primary outcome:** audit execution **PASS**; document quality **FAIL** (five active
  findings, zero blocking); Candidate Acceptance **ACCEPTED** (five Revision 5 defects
  removed, no new blockers or material regression); human approval **NOT_REQUESTED**;
  publication **NOT_ELIGIBLE**.
- **Decision:** because the primary audit failed document quality, Revision 6 was persisted
  **rejected**; no acceptance/final working revision, no accepted PDF, no human-approval
  request and no publication path were produced. Rev6 row: parent Revision 5, audit id
  `audit-14a898e3385500ea`, snapshot digest `81da6383…`, run failed at
  `current_version = 6`. The rejection summary was corrected from the Candidate Acceptance
  message to the primary document-quality failure (verdict, audit records, historical
  revisions and budget unchanged).
- **Rejected candidate PDF:** [phase5.16-rejected-candidate.pdf](phase5.16-rejected-candidate.pdf).
- **Open clarifications created by the failed audits (not answered):**
  `clar-c0c9f3c13af1f6dc`, `clar-63f6172e067c6d6c` (P6 timing), `clar-92b960e9c5231cf6`
  (invoice cap), `clar-6a1572c91b7aaf34` (Business Day definition), and
  `clar-3d31703c9521380e` (revision traceability). The other new findings did not generate
  automatic clarification requests but remain active findings for owner decision.

## 6. Budget

| Item | USD |
|---|---:|
| Approved project budget | 24.000000 |
| Total approved spent before 5.16C | 14.933958 |
| Overall remaining before 5.16C | 9.066042 |
| Phase 5.16 authorisation cap | 3.000000 |
| Pre-call per-call / three-call worst case | 0.235882 / 0.707646 |
| Actual 5.16C Critic spend (3 calls) | **0.083811** |
| Legal / LLM repair / embedding spend | 0.000000 / 0.000000 / 0.000000 |
| Phase 5.16 remaining after | **2.916189** |
| Continuation ledger spent after | 1.258372 (of 5.00 cap, remaining 3.741628) |
| Total approved spent after | **15.017769** |
| Overall remaining after | **8.982231** |

Call detail: `gpt-6.1-terra` / OpenAI; prompt **40,741** tokens each; completion **2,758 /
2,671 / 2,369**; cached **0 / 40,738 / 40,738**; finish reason `stop`; actual costs
**0.054531 / 0.015395 / 0.013885**. Exactly three calls, no retry. The ledger cap of USD 5.00
was not changed. Budget artifact: [phase5.16-budget.json](phase5.16-budget.json).

## 7. Tests, ruff and historical invariants

- **Ruff:** `ruff check .` — **all checks passed**.
- **Targeted tests:** **134 passed** across Scenario B fixture/workflow, Phase 5.13–5.16 rule,
  owner, revision, audit, isolation and comparison tests. Full suite deferred to the lead/CI.
- **New tests:** B13–B18 structured/versioned decisions, Blueprint v1.2.0 preservation and
  references, both clarification closures, deterministic Revision 6 rebuild, seven
  deterministic checks, historical defect reproduction, calendar outcome computations
  (timely/early/no response/rejection/resubmission), B14 exact wording/PDF/evidence, B15
  document/Word/PDF/plan consistency, B17 exact review wording, B18 retention simulation and
  no cycle, prepared severity-rule positive/negative tests, three-audit archive/identity
  checks, primary rejection and Revision 6 persistence, budget/three-call accounting, the
  five new open clarifications, historical invariants and the comparison/Jaccard artifact.
- **Historical invariants:** [phase5.16-integrity-verification.json](phase5.16-integrity-verification.json)
  confirms protected Scenario A files/stores, Scenario B revisions 1–5, audit-trail entries
  `0001`–`0008`, historical clarification rows and the historical budget attempts are
  unchanged; audit-trail verification reports **14 records** and no errors; budget is
  consistent. The pre-call baseline is
  [phase5.16-protected-baseline.json](phase5.16-protected-baseline.json).

## 8. Remaining owner/legal questions

1. **P6 timing:** should an early final acceptance certificate release P6 immediately on
   Final Acceptance, or only after the ten-Business-Day review period expires? This is the
   common finding from all three audits and also produced two clarification requests.
2. **Invoice cap reconciliation:** confirm how the USD 480,000 cap on the total of all
   invoices interacts with credits, Credit Notes and later additional invoices.
3. **Business Day definition:** provide the applicable definition/public-holiday calendar for
   acceptance, escalation, restoration and reconciliation deadlines.
4. **Revision traceability:** confirm whether the document should carry the user-facing
   Revision 6 label in addition to the 0-based `revision` field, or whether the evidence should
   stop naming a revision number.
5. **Repeated-rejection scope:** confirm whether a re-review may reject a new material defect
   introduced by remediation despite the earlier-rejection limitation.
6. **Acceptance-pack contents:** confirm whether the pack must expressly state that no real
   approval or external write has occurred (REQ-B-06), or whether the synthetic confirmations
   and TEST ONLY notice already satisfy that requirement.
7. **GDPR claim support:** decide whether to narrow the Clause 10.2 "GDPR principles" claim to
   the controls actually supported by the synthetic DPO evidence, or add supporting evidence.
8. **Human approval / publication / provisioning:** remain NOT_REQUESTED / NOT_ELIGIBLE; no
   real legal review or human approval was requested or recorded. The new open clarification
   requests must be answered by the owner before any future repair/approval cycle.

## 9. Recommendation

Stop here for Phase 5.16. Revision 6 deterministically fixed all five Revision 5 findings and
passed every new check, but the independent audits found a stable **document-quality failure**
(5/4/3 active advisory findings; zero blocking) and created new open clarifications. Do not
approve, publish, provision or treat Revision 6 as final. On a separate authorisation, resolve
the new findings (at minimum the common P6-timing and revision-traceability issues, plus the
primary audit's invoice-cap and Business-Day findings), rebuild a new revision and run a new
authorised audit. The Phase 5.16 cap is nearly unused, but no further paid call is authorised
or made here. The Prepared HIGH→MEDIUM rule remains prepared but not activated.

## 10. Artifacts

- **Owner decisions / Blueprint:** [phase5.16a-owner-decisions.json](phase5.16a-owner-decisions.json),
  [phase5.16a-owner-decisions.md](phase5.16a-owner-decisions.md),
  [technical-blueprint.json](scenario-b/technical-blueprint.json),
  [v1.1.0 archive](scenario-b/archive/technical-blueprint-v1.1.0.json),
  [commercial record 5.16A-1](scenario-b/commercial-terms.json),
  [5.15A-1 archive](scenario-b/archive/commercial-terms-v5.15A-1.json),
  [clarification closures](phase5.16a-clarification-closures.json).
- **Revision 6 build:** [candidate](phase5.16b-revision-6-candidate.json),
  [Revision 5→6 diff MD](phase5.16b-revision-5-to-6-diff.md),
  [diff JSON](phase5.16b-revision-5-to-6-diff.json),
  [seven checks](phase5.16b-deterministic-checks.json),
  [historical reproduction](phase5.16b-historical-repro-checks.json),
  [Blueprint surfaces](phase5.16b-blueprint-surfaces.json),
  [candidate PDF](phase5.16b-revision-6-candidate.pdf),
  [candidate Word](phase5.16b-revision-6-word.docx).
- **Prepared severity change:** [analysis](phase5.16b-severity-rule-change.md),
  [machine result](phase5.16b-severity-rule-change.json).
- **Execution and audits:** [preflight](phase5.16-preflight.json),
  [protected baseline](phase5.16-protected-baseline.json),
  [freeze summary 1](phase5.16-input-freeze-1.json),
  [freeze summary 2](phase5.16-input-freeze-2.json),
  [freeze summary 3](phase5.16-input-freeze-3.json),
  [Revision 6 input PDF](phase5.16-revision-6-input.pdf),
  [audit report](phase5.16-audit-report.json),
  [audit call 1](phase5.16-audit-call-1.json), [audit call 2](phase5.16-audit-call-2.json),
  [audit call 3](phase5.16-audit-call-3.json),
  [per-audit report 1](phase5.16-audit-1-report.json),
  [per-audit report 2](phase5.16-audit-2-report.json),
  [per-audit report 3](phase5.16-audit-3-report.json),
  [live result](phase5.16-live-result.json),
  [budget](phase5.16-budget.json),
  [comparison/Jaccard](phase5.16c-audit-comparison.json),
  [rejection summary correction](phase5.16c-reason-correction.json),
  [integrity verification](phase5.16-integrity-verification.json),
  [rejected candidate PDF](phase5.16-rejected-candidate.pdf).
- **Immutable audit rows:** `0009`–`0014` under
  `data/scenario_b_live/audit-trail/audits/`.
- **Private stores:** Scenario B `runs.db` Revision 6 rejected, parent Revision 5, run failed
  at 6; Scenario B `clarifications.db` two B13/B14 closures plus five new open requests.

No commit was created. Changes are left uncommitted for the lead.
