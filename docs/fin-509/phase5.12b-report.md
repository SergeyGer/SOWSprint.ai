# Scenario B Phase 5.12B–E Report — fixes and authorised controlled-live run

**Bottom line.** The Scenario B dataset fixes B1–B6 are complete and the offline fixture set
still validates cleanly. The authorised controlled-live run made **one full real generation
(Legal, Claude Opus 5.5) and two real full Critic audits (GPT-6.1-Terra)**, plus **one targeted
structured repair**. It did **not** reach a passing final candidate: the run stopped when the
real Critic raised **genuinely new commercial decisions** that are not answered by the
pre-agreed synthetic commercial parameters. No final revision was accepted, no human approval
was requested or recorded, no publication or provisioning occurred, and **external writes: 0**.
The rejected candidate, all raw responses, audit inputs, calibration, deterministic checks,
budget and this report are preserved. Revision 2 is **REJECTED**; the last working state remains
a rejected candidate, not a fake success.

> **SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.** No result here is a
> real legal opinion, real approval, real contract, real payment or real Jira/Notion object.

## 1. Scope and boundaries

Authorised for Phase 5.12C: additional cap **USD 5.00** including all LLM, embedding, retry and
token-limit costs; overall project budget **USD 24.00** unchanged; models Triage Haiku 5.5,
Architect Sonnet 5.5, Legal Opus 5.5, Tools Sonnet 5.5, Critic GPT-6.1-Terra; TEST ONLY/dry-run;
one full live generation, one initial full audit, up to two targeted repair cycles (no second
full regeneration), up to two additional full audits; external writes 0; no commit, no approval
on the user's behalf, no publication, no provisioning, no Film call, no verifier, no customer
question.

The live run used a private Scenario B run store, clarification database and immutable audit
trail under `data/scenario_b_live/`. It did **not** open or modify Scenario A's
`run-0627ffc6a2ac` history, `data/runs.db`, the historical revisions 1–6 or
`data/clarifications.db`. Scenario A files (`docs/fin-509/phase5.12a-*`, `phase511*`,
`review/phase511.py`, Scenario A templates) were not modified by this task. Unrelated
concurrent shared-tree changes were present in `src/sowsprint/export/sow_pdf.py` and
`src/sowsprint/review/clause_templates.py`; they were not made by this task.

## 2. B1–B6 fixes

### B1 — separate offline fixtures and controlled-live configuration

- Kept the offline fixtures and their offline-only purpose unchanged in substance.
- Added a separate, versioned `docs/fin-509/scenario-b/controlled-live-config.json`:
  `SCENARIO-B-CONTROLLED-LIVE-001` v1.0.0. It allows real generation and a real Critic audit,
  keeps the synthetic data and TEST ONLY guards, forbids external Jira/Notion writes, and
  explicitly records that the offline mock audit is **not** valid live evidence.
- The live run loads only the approved business brief view, fixed Blueprint, commercial terms,
  evidence, semantic matrix, clause outline and fixed TEST ONLY tool plan. The offline parent,
  candidate, expected trail, mock audit and approval fixture are excluded from the generator and
  Critic and listed in `excluded_from_generator_and_critic`.
- Live success criteria no longer depend on the mock audit. The reported live result uses the
  real Critic report, deterministic checks and Candidate Acceptance only.

### B2 — fixed general liability cap

- The general cap is **USD 480,000** only. The conflicting fees-based formula (100% of fees paid
  or payable in the prior 12 months) is removed from the commercial terms, the SOW Clause 9 and
  the `SYN-LIABILITY-CAP-01` source.
- The agreed excluded heads remain: gross negligence, wilful misconduct, death or personal
  injury, data-protection breach, intellectual-property infringement and confidentiality breach.
- The offline commercial terms, parent/candidate SOWs, expected trail, tests and deterministic
  `scenario_b_consistency_findings` all enforce the fixed cap. **The live draft did not fully
  use the required “fixed at USD 480,000” wording in Clause 9**; the real Critic and the
  deterministic check both caught this as a persisting finding.

### B3 — no monetary service credits

- The undefined “10% of the monthly run fee” credit is removed. The approved position is:
  **no monetary service credits during synthetic hypercare because no separate monthly run fee
  is defined**.
- SLA targets (99.0% availability, 4-hour severity-1 response, 1-business-day severity-1
  restoration), incident response, restoration and defect-remediation obligations are retained.
- The live draft did not introduce a monetary credit or monthly run fee; the real Critic
  accepted that position.

### B4 — one Final Acceptance start point

- Hypercare is **30 calendar days from Final Acceptance**; Warranty is **90 calendar days from
  Final Acceptance**. Intermediate milestone acceptance starts neither period.
- Final Acceptance is defined after M4 acceptance and complete final acceptance-pack handover,
  via final acceptance certificate or final deemed acceptance. The acceptance pack, ten-business-
  day review, reasoned rejection, remediation/resubmission, final-payment conditions and the
  non-circularity rule are defined in the approved dataset.
- **The live draft did not fully implement the required B4 wording.** Clause 5 omitted the
  explicit “intermediate milestone acceptance does not start” and “Final Acceptance is not
  conditional on warranty start or payment” statements; Clause 9 used “capped at” rather than
  “fixed at”. The deterministic checks and real Critic both flagged these. The final approved
  dataset remains correct; the live generated draft did not comply fully.

### B5 — evidence integrity and semantic verification

- Extended the synthetic evidence corpus from 5 confirmation sources / 10 chunks to **14 sources
  / 29 chunks**. New distinct sources cover governance, warranty, SLA/hypercare, acceptance
  procedure, commercial terms, payment schedule, intellectual property, termination and
  confidentiality. The five original synthetic confirmations remain fixture-only and
  unusable as real opinions/approvals.
- Added `semantic-support-matrix.json`: **17 clauses, 32 material claims**, each mapped to its
  allowed supporting chunk ids. This is separate from the unchanged `compute_grounding`
  formula. Semantic verification checks that each material claim has a supporting citation and
  that **no citation is an existing-but-irrelevant id**.
- **Negative test:** `test_existing_but_substantively_irrelevant_citation_is_rejected` adds
  `SYN-LIABILITY-CAP-01-C1` to Clause 8 (Warranty). The citation exists and grounding stays
  1.0, but the semantic verifier rejects it as substantively irrelevant. The live initial audit
  independently found the same failure mode in Clauses 1, 3 and 15; the targeted repair removed
  those irrelevant ids.
- **Grounding formula unchanged.** Live semantic verification (separate result):
  - Revision 1: grounding **1.0**; 32/32 claims had support, but **3 extra irrelevant citations**
    (Clauses 1, 3, 15) made semantic verification **FAIL**.
  - Revision 2: after deterministic citation pruning, grounding **1.0**; 32/32 claims supported;
    **semantic verification PASS** with 41 citations.
- Semantic support matrix (claim-level detail is in
  `docs/fin-509/scenario-b/semantic-support-matrix.json`):

| Clause | Heading | Material claims | Allowed supporting chunks |
| --- | --- | --- | --- |
| 1 | Parties and Synthetic Fixture Notice | 1 | SYN-COMPLIANCE-01-C1, SYN-LEGAL-REVIEW-01-C1 |
| 2 | Scope and Deliverables | 2 | SYN-COMPLIANCE-01-C1, SYN-GOVERNANCE-01-C1 |
| 3 | Delivery Governance and Milestones | 1 | SYN-GOVERNANCE-01-C1 |
| 4 | Fees, Payment Schedule and Currency | 3 | SYN-COMMERCIAL-01-C1, SYN-PAYMENTS-01-C1, SYN-PAYMENTS-01-C2 |
| 5 | Acceptance and Final Acceptance | 5 | SYN-ACCEPTANCE-01-C1/C2/C3, SYN-PAYMENTS-01-C2, SYN-SLA-HYPERCARE-01-C1, SYN-WARRANTY-01-C1 |
| 6 | Service Levels and Hypercare | 2 | SYN-SLA-HYPERCARE-01-C1/C2, SYN-WARRANTY-01-C2 |
| 7 | Change Control | 1 | SYN-COMMERCIAL-01-C2, SYN-GOVERNANCE-01-C2 |
| 8 | Warranty | 2 | SYN-WARRANTY-01-C1/C2 |
| 9 | Limitation of Liability | 3 | SYN-COMPLIANCE-01-C2, SYN-LIABILITY-CAP-01-C1/C2 |
| 10 | Data Protection, DPO and Records | 2 | SYN-COMPLIANCE-01-C1, SYN-DPO-01-C1/C2 |
| 11 | Works Council Consultation | 1 | SYN-WORKS-COUNCIL-01-C1/C2 |
| 12 | Compliance Lead and Evidence | 1 | SYN-COMPLIANCE-01-C1/C2 |
| 13 | Confidentiality | 1 | SYN-CONFIDENTIALITY-01-C1/C2 |
| 14 | Intellectual Property | 2 | SYN-IP-01-C1/C2 |
| 15 | Termination and Pro-Rata | 2 | SYN-TERMINATION-01-C1/C2 |
| 16 | Governing Law and Jurisdiction | 1 | SYN-LEGAL-REVIEW-01-C1 |
| 17 | Order of Precedence and Entire Agreement | 2 | SYN-COMMERCIAL-01-C2, SYN-COMPLIANCE-01-C1, SYN-LEGAL-REVIEW-01-C1 |

### B6 — live-generation independence

- The generator received only the approved business-brief live view, fixed Blueprint, agreed
  commercial parameters, synthetic evidence, semantic support expectations and the exact clause
  outline. It received **no reference SOW**, no expected verdict, no mock conclusion and no
  artificial M5 defect.
- The Critic received the generated draft, the same approved inputs, the required Scenario B
  clause headings and its audit instructions. It received **no expected positive verdict and no
  mock audit**.
- The prompts were recorded by SHA-256, and the live input loader excludes
  `sow-revision-1-parent.json`, `sow-revision-2-candidate.json`,
  `expected-audit-acceptance-trail.json`, `approval-binding-fixture.json` and the offline mock.
- Because the first generation did not pass, the run used the authorised targeted structured
  repair path. It did **not** perform a second full regeneration.

## 3. Audit-trail architecture (5.12D)

Added `src/sowsprint/review/scenario_b_audit_trail.py`, an immutable file-based store. Each
record preserves separately: input document, Blueprint, evidence block, template/rules version,
actual Critic request, raw response, parsed response, calibration, deterministic checks, final
verdict, per-file SHA-256s, audit id, snapshot digest, cost and model provenance. New records
get a new sequence directory; records are never overwritten. `verify_audit_store` recomputes
every artifact hash.

Automated tests in `tests/test_phase512b_audit_trail.py` include:
- two audits on two different inputs, both inputs and hashes still retrievable;
- the Phase 5.11 failure mode where audit 1's input was superseded: the legacy shared file is
  overwritten, while the immutable store's audit-1 input remains the original with its original
  hash;
- a new audit never alters prior files, plus tamper detection;
- sequential IDs/no reuse and no network/database calls.

Live records:

| Entry | Revision | Audit ID | Original final verdict | Notes |
| --- | --- | --- | --- | --- |
| `0001-audit-18f09d8a59c1638e` | 1 | `audit-18f09d8a59c1638e` | execution ERROR / quality UNVERIFIED / degraded | Original raw Critic response preserved. The model self-reported `degraded` because it could not execute runtime checks; the real provider was used and the runner executed the mandatory deterministic checks. |
| `0002-audit-d08d8040e4a26621` | 2 | `audit-d08d8040e4a26621` | execution PASS / quality FAIL / candidate acceptance REJECTED | Repaired candidate, full real Critic audit and deterministic checks. |

The initial audit's system interpretation was corrected transparently:
`docs/fin-509/phase5.12b-audit-correction-001.json`. The original raw entry remains unchanged;
the Scenario B revision report records the corrected status (execution PASS, document quality
FAIL, original degraded self-report preserved in the trace). This correction did **not**
manufacture a pass: the document still had 12 active findings after correction. Audit-trail
verification: **2 records, 20 artifact hashes checked, 0 errors**.

## 4. Live run — actual calls, results and Candidate Acceptance

### Models, deterministic components and calls

| Role | Model / provider | Execution | Live calls |
| --- | --- | --- | --- |
| Triage | Claude Haiku 5.5 / Anthropic | deterministic fixed scope | 0 |
| Architect | Claude Sonnet 5.5 / Anthropic | deterministic fixed Blueprint | 0 |
| Legal | Claude Opus 5.5 / Anthropic | live generation + one targeted structured repair | 2 |
| Tools | Claude Sonnet 5.5 / Anthropic | deterministic fixed TEST ONLY plan | 0 |
| Critic | GPT-6.1-Terra / OpenAI | live full audits | 2 |

| Call | Model | Prompt tokens | Completion tokens | Cost USD |
| --- | --- | ---: | ---: | ---: |
| Legal full generation (`SOWDocument`) | claude-opus-5-5 | 24,845 | 23,209 | 0.563560 |
| Critic initial full audit (`CritiqueReport`) | gpt-6.1-terra | 26,157 | 2,667 | 0.039492 |
| Legal targeted repair (`RepairProposal`) | claude-opus-5-5 | 52,994 | 9,547 | 0.402916 |
| Critic additional full audit (`CritiqueReport`) | gpt-6.1-terra | 27,207 | 2,216 | 0.036398 |
| **Total** | | **131,203** | **37,639** | **1.042366** |

Embeddings: **0 calls / $0.00** — the approved synthetic evidence was injected deterministically.
Retries: **0**. Token-limit escalation: **0**. The generation client was configured with one
additional attempt, but no retry was needed; Critic and repair clients used no retry. No offline
fallback was used.

### Outcomes per attempt

| Revision | What happened | Audit execution | Document quality | Candidate Acceptance | Quality (raw → final) | Grounding | Hallucination | Findings (blocking) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Initial full generation + real audit | PASS (after system interpretation correction; original model-reported degraded preserved) | FAIL | NOT_EVALUATED | 0.48 → 0.0 | 1.0 | 0.0 | 12 (8) |
| 2 | One targeted structured repair + one additional real audit | PASS | FAIL | REJECTED | 0.52 → 0.0 | 1.0 | 0.0 | 8 (5) |

- **Initial audit** produced 6 Critic findings, 3 semantic citation-relevance failures and 3
  Scenario B deterministic consistency failures. The initial Critic also opened two
  clarifications. The two clarifications were answered **only** from the pre-agreed synthetic
  commercial parameters (fixed cap / excluded heads; termination reconciliation and invoice cap)
  and recorded in `docs/fin-509/phase5.12b-clarification-answers.json`.
- **Targeted repair** used the structured `RepairProposal` path, then deterministic citation
  pruning. No full regeneration occurred. It removed 7 findings (3 irrelevant citations, the
  termination duplicate-invoicing finding, the Schedule 1 dependency omission, the DoD/acceptance
  ambiguity and the schedule-review-date ambiguity).
- **Repaired candidate audit** still had 8 findings (5 blocking) and Candidate Acceptance
  **REJECTED** it. The candidate preserved payment schedule, acceptance-process fields, total
  value and material-regression check (the deterministic approved Schedule 1 dependency addition
  was treated as an approved non-regression change). It failed protection/consistency because
  Clause 5 and Clause 9 did not fully adopt the required Final Acceptance/fixed-cap wording,
  and it introduced a new blocking finding on termination reconciliation.
- Persisting findings included Clause 10 deletion-vs-archiving, Clause 5 Final Acceptance
  circularity/intermediate-acceptance wording, Clause 9 fixed-cap wording, and the uncapped
  excluded-heads commercial risk. New findings included Clause 10 retention duration, Clause 15
  negative termination balance, Clause 17 precedence ranking and Clause 6 severity
  classification.
- **Stop condition reached.** The new clarifications require commercial decisions that the
  pre-agreed synthetic parameters do not decide:
  1. whether data-protection, IP and confidentiality breach liability should have a separate
     ceiling or the uncapped excluded-head exposure is explicitly accepted; and
  2. how termination reconciles the P1 kick-off payment when earned amounts are lower than
     amounts already invoiced (negative-balance/repayment vs carry-forward).
  No answer was invented. One repair cycle and one additional audit remain unused because
  further re-auditing without those owner decisions would be repeated unresolved findings.

### Final Scenario B revision state

- **No final accepted revision.** Revision 2 is **REJECTED**. Revision 1 is audited but not
  final. The run store status is `failed`; the live result status is `halted` on open
  clarifications.
- **Revision 2 five statuses:** audit execution **PASS**, document quality **FAIL**, Candidate
  Acceptance **REJECTED**, human approval **NOT_REQUESTED**, publication eligibility
  **NOT_ELIGIBLE**. Quality score **0.0** (raw 0.52), grounding **1.0**, hallucination **0.0**,
  **8 findings (5 blocking)**.
- **Revision 1 five statuses (after the documented interpretation correction):** audit
  execution **PASS**, document quality **FAIL**, Candidate Acceptance **NOT_EVALUATED**, human
  approval **NOT_REQUESTED**, publication eligibility **NOT_ELIGIBLE**. Quality score **0.0**
  (raw 0.48), grounding **1.0**, hallucination **0.0**, **12 findings (8 blocking)**.
- The rejected candidate PDF is `docs/fin-509/phase5.12b-rejected-candidate.pdf`. No final
  “final-sow” PDF was produced because no final accepted revision exists.

## 5. Workspace, Review & Approval and Jira/Notion dry-run

5.12E applies only after a passing audit and Candidate Acceptance. Scenario B did not pass, so
no final Workspace package, Review & Approval approval state, publication, provisioning or
Jira/Notion test-environment creation was produced. The rejected candidate, full audit reports
and revision history remain in the Scenario B store and audit trail. The TEST ONLY Jira/Notion
dry-run plan still validates with **1 Jira project, 4 epics, 13 stories, 1 Notion page = 19
planned calls**, **0 external calls executed**, no credentials used, and a separate owner
decision required for any test provisioning. Film V3 was not called and is not ready for this
candidate.

## 6. Budget

| Item | USD |
| --- | ---: |
| Phase 5.12 additional cap | 5.00 |
| Conservative pre-call worst-case (generation 2 attempts, initial audit, 2 repairs, 2 additional audits) | 4.109668 |
| Actual LLM spend (4 calls) | 1.042366 |
| Actual embeddings | 0.000000 |
| Remaining Phase 5.12 cap | 3.957634 |
| Prior total spent (through Phase 5.11) | 13.759397 |
| Total approved project spend | 14.801763 |
| Remaining overall project budget (USD 24) | 9.198237 |

Budget records: `docs/fin-509/phase5.12b-budget.json`. The pre-call session guard was active;
no budget-exceeded or retry/token-escalation cost occurred.

## 7. Remaining human/legal gates and blockers

1. **Owner commercial decision — excluded-head liability ceiling.** Decide whether a separate
   ceiling is agreed for data-protection, IP and confidentiality breaches or whether the
   already-agreed uncapped excluded-head exposure is explicitly accepted. Do not invent a cap.
2. **Owner commercial decision — termination reconciliation.** Decide how already-invoiced P1
   and earned amounts are reconciled on convenience termination when earned amounts are lower
   than amounts invoiced, including any negative-balance/repayment or carry-forward rule and
   interaction with the USD 480,000 cap.
3. **Remaining drafting fixes if re-authorised.** Clause 5 Final Acceptance wording, Clause 9
   fixed-cap wording, deletion/archiving reconciliation, DoD vs acceptance, schedule-review-date
   clarity, precedence ranking and severity classification. These are fixable within the
   existing architecture once the commercial decisions above are made.
4. **Legal review.** Real qualified legal review of the final SOW remains pending; all
   confirmations are synthetic fixtures and not real legal opinions or approvals.
5. **Human approval.** Exterior human approval remains NOT_REQUESTED; no approval was recorded
   or fabricated. A real Workspace user must decide on an exact final revision digest.
6. **Provisioning.** Any real Jira/Notion test-environment creation requires a separate owner
   decision and confirmation bound to the same revision; none was requested or executed.
7. **Film V3** was not called; test provisioning and Film V3 readiness are not established for
   this rejected candidate.

## 8. Validation evidence

- Scenario B offline validation: **READY (offline)**, all 17 checks passed; Blueprint SHA-256
  `a0b754b9478eb8bd19269fa3052325cd04a75be02a65ce9ecc19787331a457dd` unchanged.
- Targeted tests: **51 passed** — Scenario B fixtures/workflow (30), Phase 5.12B audit-trail
  history protection (8), Phase 5.12B live-input/semantic tests (13).
- Ruff: clean on all new/modified Python files listed below.
- Audit-trail verification: **2 records / 20 files / 0 errors**.
- Offline validation and live helpers made no database or network calls in the blocking tests.
- No commit was created. No Scenario A/historical file or database was modified by this task.

### Files added or changed by this task

- `docs/fin-509/scenario-b/`: `controlled-live-config.json`, `semantic-support-matrix.json`,
  9 new `synthetic-sources/SYN-*.md`, updated evidence manifest, commercial terms,
  parent/candidate SOWs, expected trail, approval binding, business brief,
  Jira/Notion plan and README.
- `src/sowsprint/review/scenario_b.py`, `scenario_b_fixtures.py`, `scenario_b_live.py`,
  `scenario_b_audit_trail.py`.
- `scripts/phase512b_run.py`, `scripts/phase512b_resume.py`.
- `tests/test_scenario_b_fixtures.py`, `tests/test_scenario_b_workflow.py`,
  `tests/test_phase512b_audit_trail.py`, `tests/test_phase512b_live_inputs.py`.
- `docs/fin-509/phase5.12b-report.md`, `phase5.12b-preflight.json`, `phase5.12b-budget.json`,
  `phase5.12b-live-result.json`, `phase5.12b-audit-correction-001.json`,
  `phase5.12b-clarification-answers.json`, `phase5.12b-continuation-1-preflight.json`,
  `phase5.12b-rejected-candidate.pdf`.
- `data/scenario_b_live/` (private run store, clarification database and immutable audit trail).
