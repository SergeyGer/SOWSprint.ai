# Scenario B Readiness Report — Phase 5.11E (offline preparation)

**Verdict: READY FOR CONTROLLED LIVE GENERATION — offline preparation complete.**
This verdict does **not** authorize or assert a live generation run, a real Critic audit, a real
human approval, or anyone creating real Jira/Notion objects. Those remain separate owner gates,
listed below.

> **Phase 5.12B update (kept separate from this historical Phase 5.11E record).** The Scenario B
> dataset was then fixed for B1–B6 (separate controlled-live configuration, fixed liability cap,
> no monetary service credits, one Final Acceptance start point, expanded evidence corpus and
> semantic support matrix) and an authorised controlled-live run was executed. It did not reach a
> passing final candidate; it stopped on genuinely new commercial decisions. See
> `docs/fin-509/phase5.12b-report.md` for the live result, budget, rejected candidate and open
> gates. The offline fixtures remain offline-only and the mock audit remains non-live evidence.

> **SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL**
>
> Every customer, supplier, evidence source, confirmation, commercial parameter, and delivery
> commitment in Scenario B is fabricated for the SOWSprint demonstration. The synthetic
> confirmations are **test fixtures only** and must never be presented or used as real legal
> advice, real DPO/Compliance Lead input, a real Works Council position, a real liability-cap
> confirmation, a real legal review, or a real approval.

## 1. Scope and boundaries

Prepared in this work:

- a self-contained, positive/complete synthetic Scenario B data set;
- deterministic validation of requirements, Blueprint, commercial terms, evidence/confirmation
  provenance, PDF consistency, and the TEST ONLY Jira/Notion dry-run plan;
- an explicitly labelled offline **mock audit** and a Candidate Acceptance demonstration using
  the project's existing rules and functions;
- an exact-revision approval-binding fixture and temporary-SQLite tests;
- 24 new deterministic tests and this report.

Deliberately not done:

- no live LLM or paid provider call, no network call;
- no real Critic call and no real audit report;
- no real Jira/Notion object creation;
- no real approval or publication recorded in any production store;
- no change made by this task to `data/runs.db`, `data/clarifications.db`, historical artifacts,
  revisions, shared modules, existing tests, or Phase 5.11 Revision 6/report work; unrelated
  concurrent Phase 5.11/shared-module and data-file changes exist in the shared working tree and
  were not touched by this task;
- no commits;
- no Scenario A changes. Scenario A (negative/controlled review) remains a separate track.
  Scenario B fixtures do not reference Scenario A state and use their own
  `run-scenario-b-synthetic-001` identifiers.

## 2. What is prepared

### 2.1 Requirements and fixed Blueprint

- **Blueprint ID:** `SOWB-BLUEPRINT-001`
- **Version:** `1.0.0`
- **SHA-256:** `a0b754b9478eb8bd19269fa3052325cd04a75be02a65ce9ecc19787331a457dd`
- **Coverage:** 4 milestones, 4 epics, 13 stories, 73 story points, 16 weeks, dependencies,
  Given/When/Then acceptance criteria for every story, 8 NFRs, 10 Definition-of-Done items, and
  6 technology choices.
- The Blueprint is a fixed synthetic scenario baseline, not a real client sign-off. Its SHA-256
  is computed over the canonical fixture excluding the `sha256` field and is recomputed in
  validation and tests.
- Requirements are fully specified: the business brief is `COMPLETE`, has confidence 1.0, no
  clarifying questions or missing variables, populated scope/constraints/integrations/users/
  metrics/risks/compliance flags, and every Blueprint story is mapped by a requirement.
- Schedule 1 is a PDF-renderable projection of the Blueprint; tests prove every story key,
  story point total, user-story statement, Given/When/Then criterion, NFR, and DoD item is
  preserved.

### 2.2 Commercial parameters

- **Currency:** USD; **total value:** USD 480,000.
- **Six payments:** 10%, 15%, 20%, 20%, 20%, 15% — percentages sum to exactly 100% and amounts
  sum to USD 480,000.
- Objective payment triggers reference only Blueprint milestones M1–M4; no undefined M5.
- **Pro-rata:** 30-day convenience termination, in-flight milestone pro-rated by accepted story
  points over total milestone story points, documented non-cancellable third-party costs at
  cost, earned fees not credited, total invoices capped at USD 480,000.
- **Liability:** general cap USD 480,000 (100% of fees paid or payable in the preceding 12
  months), excluded heads, and no indirect/consequential liability except where mandatory
  German law prevents exclusion. The liability-cap confirmation status is exactly
  `SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL`, with explicit false
  flags for real opinion/approval.
- **Warranty:** 90 days from final acceptance.
- **Law/jurisdiction:** Federal Republic of Germany, excluding CISG and conflict-of-laws rules;
  exclusive place of jurisdiction Berlin, Germany.
- Commercial terms are marked `is_real_agreement: false` and are fixed synthetic scenario terms,
  not a real agreement.

### 2.3 Synthetic evidence and confirmations

Five synthetic source files under `scenario-b/synthetic-sources/` cover the required roles:

1. `SYN-DPO-01` — DPO consultation record;
2. `SYN-COMPLIANCE-01` — Compliance Lead review;
3. `SYN-WORKS-COUNCIL-01` — Works Council consultation;
4. `SYN-LIABILITY-CAP-01` — liability-cap confirmation;
5. `SYN-LEGAL-REVIEW-01` — legal review.

Each source file starts with the exact marker
`SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL`. The manifest records
file SHA-256 values and chunk ids; validation recomputes hashes and checks the marker. The five
confirmations carry the same marker as status and label, name synthetic test personas, set
`is_real_legal_opinion`, `is_real_approval`, and `usable_as_real_confirmation` to `false`, and
are fixture-only. SOW clauses cite only these synthetic chunk ids.

### 2.4 Revisions, audit/acceptance trail, and approval binding

- **Revision 1 parent:** document revision field 0; exactly one deterministic high-severity
  `scope_drift` finding — clause 3 references undefined M5. Audit execution PASS, document
  quality FAIL, score 0.70 below the unchanged 0.72 threshold.
- **Revision 2 candidate:** document revision field 1; clause 3 now references only M1–M4 and
  nothing else changes. Blueprint conformance and schedule completeness are clean; the offline
  mock audit is quality PASS with score 1.0. Candidate Acceptance is **ACCEPTED** because a
  specific defect was removed, the audit was fresh and complete, there are no new blockers,
  protected/commercial terms are intact, and there is no material regression.
- **Mock audit label:** all audit demonstrations are clearly marked `MOCK AUDIT — OFFLINE
  SCRIPTED CRITIC; NOT A REAL CRITIC CALL OR REAL AUDIT VERDICT`, with zero provider, paid-LLM,
  and network calls. The raw scripted judge says PASS; the real deterministic checks add the
  parent finding, proving the scripted permission does not weaken or bypass the rules.
- **Approval:** expected exact approval snapshot digest
  `a6fe41904d56f0b1291950189917de46c02f78ff31e4189387087e2a4743030c`; approval remains
  `PENDING_REAL_HUMAN_APPROVAL`, with no recorded approvals. The candidate can be quality PASS
  and Candidate Acceptance ACCEPTED while human approval is `NOT_REQUESTED` and publication is
  `NOT_ELIGIBLE`.
- The approval-binding fixture and tests use the existing snapshot hash, approval gate, and
  Workspace ledger semantics. Approval binds to the exact Snapshot digest; an edit or plan
  change makes it stale. A separate provisioning confirmation is required for external writes.

### 2.5 TEST ONLY Jira/Notion plan

- Environment `TEST_ONLY`; `dry_run: true`; `live_execution_allowed: false`;
  `external_calls_executed: 0`; no credentials used; project and Notion parent are explicit
  placeholders.
- Planned calls: 1 Jira project (`SOWBTEST`), 4 epics, 13 stories, 1 Notion page — 19 calls.
- The plan validates against the published `ToolCallPlan` and tool argument schemas; a local
  preview is produced without executing any registry handler. Tests block sockets while
  validating/previewing and verify zero network access.

## 3. How Scenario B passes the normal audit and Candidate Acceptance

| Step | Existing rule/function used | Result |
| --- | --- | --- |
| Parent deterministic audit | `check_blueprint_conformance`, `schedule_completeness_findings` | One high `scope_drift` finding for undefined M5; execution PASS, quality FAIL |
| Parent quality score | `score_from_findings`, `QUALITY_PASS_THRESHOLD` (0.72) | 0.70, below threshold, unchanged |
| Candidate deterministic audit | same existing checks | No conformance or schedule findings |
| Candidate quality | `document_quality_status_of`, `score_from_findings` | Score 1.0, quality PASS |
| Commercial integrity | `commercial_terms_report`, `total_value_intact`, locked-clause comparison | Intact; no changed commercial clauses, locked clauses, payment schedule, acceptance process, or total |
| PDF consistency | `verify_pdf_consistency` after local `render_sow_pdf` into a temp directory | PASS; two attached schedules checked |
| Candidate Acceptance | `evaluate_candidate` (tracking mode) | ACCEPTED: removed 1 specific defect, no new blockers, protected terms intact, no material regression |
| Human approval | `ApprovalLedger`, `workspace_review_state`, `approval_allowed` | Not automatic; `NOT_REQUESTED` until a real reviewer records the exact digest |
| Publication | `evaluate_publication` and the policy gate | Not eligible without real approval; live stays blocked; dry-run remains the only safe path |

No criterion or threshold was changed or bypassed. The mock audit is labelled offline
demonstration data; a real Critic audit is still required before a live run.

## 4. What remains before controlled live generation

1. A separate owner decision authorising a controlled live run, including purpose, budget,
   provider, model, and explicit approval to make billable calls.
2. Running a real generation/audit with the fixed Scenario B inputs — no mock Critic — and
   retaining the real audit report, audit id, snapshot hash, and real parse/score results.
3. If the real audit does not reproduce a clean final candidate, stop and repair under the
   existing rules; do not substitute the mock result.
4. A real human approval recorded in the Workspace for the exact final revision digest, with the
   existing role/author restrictions. No approval may be pre-filled or transferred from a
   different revision.
5. Re-running the exact-revision validity check against the real revision; any changed document,
   plan, or destination list invalidates the approval.
6. A separate provisioning confirmation bound to the same revision before any external write.

## 5. What remains before real Jira/Notion test-environment creation

1. A separate owner decision for Jira/Notion test-environment creation; Scenario B's real
   objects are not authorised by this preparation.
2. A designated test tenant/workspace and real test-environment credentials supplied through the
   normal configuration path — never copied into fixtures or logs.
3. Confirmation that the target is not production and that the project key / parent page are
   test-only.
4. A dry-run-to-live switch review, including checking the real tool schemas, idempotency and
   journal behaviour, and the destination set.
5. Execution of the validated plan in the test environment only, with verification of created
   test objects and no production access. This is outside this offline deliverable.

## 6. Risks and limitations

- **Synthetic confirmations could be misread as real approvals.** Mitigation: exact marker in
  status/label/source files, synthetic test personas, false real-opinion/real-approval flags,
  and tamper-detection tests.
- **A mock audit could be mistaken for a real Critic.** Mitigation: the `MOCK AUDIT` label in
  report summaries and traces, zero provider/paid/network counters, and an explicit requirement
  for a real audit before live use.
- **The approval demo records a temporary synthetic reviewer.** That record exists only in
  pytest temporary SQLite ledgers; the committed approval fixture has no recorded approval and
  production stores are not opened.
- **Jira/Notion plan placeholders are not real objects.** They validate payload structure only;
  actual test-tenant identifiers, credentials, and the live switch require owner action.
- **PDF consistency is a local, offline render check.** It proves the structured SOW appears in
  the generated PDF; it is not a legal review.
- **The synthetic Schedule 1 is presentation-normalised for the PDF renderer.** Tests confirm
  all Blueprint stories, points, statements, criteria, NFRs, and DoD items remain represented;
  it is not a substitute for the canonical Blueprint.
- **Real generation and real external writes are out of scope.** Scenario B's live generation
  and real Jira/Notion creation remain later owner decisions.

## 7. Validation and test evidence

Run offline:

```bash
.venv/bin/python scripts/scenario_b_validate.py
.venv/bin/pytest tests/test_scenario_b_fixtures.py tests/test_scenario_b_workflow.py -q
.venv/bin/ruff check src/sowsprint/review/scenario_b.py \
  src/sowsprint/review/scenario_b_fixtures.py scripts/scenario_b_build.py \
  scripts/scenario_b_validate.py tests/test_scenario_b_fixtures.py \
  tests/test_scenario_b_workflow.py
```

Observed results in this preparation:

- `scripts/scenario_b_validate.py`: **READY (offline)**; all 15 validation checks passed.
- New Scenario B tests: **24 passed** (12 fixture tests + 12 workflow tests).
- Targeted existing regression tests (commercial terms, Candidate Acceptance, approval recovery,
  provisioning confirmation): **23 passed** alongside the new tests.
- Ruff check on all new Python files: clean.
- Source-fixture rebuild check: checked-in fixtures match the deterministic builder.
- This task did not open `data/runs.db` or `data/clarifications.db`; Scenario B validation is
  tested with SQLite connections blocked. Unrelated concurrent Phase 5.11/shared-module and
  data-database changes are present in the shared working tree and were not made by this task.
- This task created only `scenario_b`-prefixed files; no commit created.

## 8. Readiness verdict

**READY FOR CONTROLLED LIVE GENERATION (offline preparation complete).**

No offline deliverable gap remains for Phase 5.11E. The remaining items are explicit owner gates:
separate authorization for billable live generation, a real Critic audit, a real Workspace
approval bound to the exact revision, and — separately — authorization and credentials for
Jira/Notion test-environment creation. Until those gates are satisfied, the safe and intended
state of Scenario B is: **validated offline fixtures, mock-only audit demonstration, dry-run
plan only, no real approval, no publication, no external write.**
