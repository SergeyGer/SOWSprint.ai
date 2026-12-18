# AI-REPAIR-01 — execution plan

Source: *SOWSprint AI-REPAIR-01 Engineering Specification v1.0* (Office copy in `.internal/`, not in the public repo; summary extracted from the document). Tracked in **#311**; linked to #266, #299, #298, #302, #303. Baseline reviewed commit: **5fae48b**.

## Baseline hypotheses to verify (spec §2, Table 2)

| Check | Baseline observation to verify | Evidence required |
| :-- | :-- | :-- |
| A. Repair target | `repair_target` starts empty; the router returns only a node name | state at the next node shows target, audit ID, prior draft ID |
| B. Prompt content | Legal sends critique + previous_draft only in repair mode; Architect reads instructions? | inspect the actual request sent after prompt construction; missing-instruction test |
| C. Audit reuse | manual revision starts from the previous critique and can retain it | start from a passing revision, edit, force critic failure: current revision must not inherit the pass |
| D. Retry setting | routers built without session; router reads global settings | two isolated sessions with different `max_critic_retries`; route, calls, cost |
| E. Revision number | approval snapshot and runtime derive version from audit attempt | audit retry of unchanged content then edit: retry must not create/overwrite a revision |

## Findings from the controlled live attempts (preserved)

* Attempt A `run-ac8a886d0b61` — ad-hoc brief — audit FAIL, 7 findings, grounding 0.75, hallucination 0.0, score 0.40.
* Attempt B `run-1af464f231dd` — default brief — audit FAIL, 9 findings, grounding 0.625, hallucination 0.083.
* Controlled attempt 1 `run-6521f215cc54` — `demo/operations-analytics-brief.md` — audit FAIL, 8 findings, score 0.2, grounding 0.65, hallucination 0.0 (attempt metadata: `docs/fin-509/attempt-1.json`).
* Revision 1 of `run-6521f215cc54` (targeted fixes to all 8 findings via the revision workflow): fresh audit FAIL — 10 findings, blocking_after=3, score_after=0.0 (log evidence). The revised candidate was not persisted as a `RevisionRecord` (latest DB revision is still 2) — a gap to address under §6. 2 of 3 authorised live generation runs remain.

## Work packages

1. **WP0 — baseline and reproduction (spec §2–3):** compare 5fae48b with current main; reproduce the failure with a synthetic defect injected into a draft; capture the request received by the responsible agent; compare clauses. Record checks A–E as confirmed / ruled out / unknown with the record that would settle it.
2. **WP1 — routing and repair context (§4):** one routing decision for state and graph; persist target + repair context before the next node; bind request to run, source revision/digest, audit ID, attempt; include brief, locked clauses, source passages and finding fields (category, severity, location, remediation, evidence); prioritise blockers, group by owner, preserve all outstanding findings; Architect first when plan affects text.
3. **WP2 — bounded correction cycle (§5):** initial audit once; accept a candidate only if it removes a defect or satisfies an unmet requirement; reject regressions, protected-term changes, dropped deliverables, new blockers; stop on unchanged digest or A→B→A cycles; `max_critic_retries` effective limit recorded and enforced: 0/1/3 retries → 1/2/4 assessments; stop on budget, missing evidence, degraded/unavailable audit; automatic external writes = 0.
4. **WP3 — revision integrity (§6):** every report carries revision + digest; a new revision starts unverified; previous pass stays with its original revision; lock enforcement on automatic corrections; canonical snapshot recomputed; revision saved before approval pause; resume rechecks snapshot and permissions; stale edits/approvals rejected; replay avoids duplicate revisions.
5. **WP4 — Workspace behaviour (§7):** comparison of original vs current draft, changed clauses, source passages, verified fixes, remaining and new findings; manager sees actions/stop reason; internal prompts/node names/ids/hashes only in restricted audit view; enforcing score ≥ 0.72 + zero blockers + complete current non-degraded audit; confirming/requesting correction keeps findings open; publication checks on every route; approval + separate destination confirmation before Jira/Notion; audit cannot approve.
6. **WP5 — deterministic tests (§8–10):**
   * scenarios A (clause correction without scope change), B (locked conflicting clause → stop and escalate), C (plan/dependency repair by Architect, Legal updates references);
   * AR-01…AR-09 (correction and stopping), AR-10…AR-18 (safety and recovery); deterministic model substitute capturing structured messages, state between nodes and changed content; negative control: second invocation ignores the critique must be detected;
   * report PASS / FAIL / BLOCKED / NOT RUN / SKIPPED separately with reasons.
7. **WP6 — controlled live demonstration (§11):** at most 3 independent runs total (1 used, 2 remain); each counted against the authorised budget; record commit, run ID, brief version/hash, references, answers, effective models, retry limit, audit report, correction identity, costs, stop reason, publication decision, external write count. Preferred: correct identified defects through the revision workflow and re-audit.
8. **WP7 — evidence and rollback (§11):** PR report with tested commits, commands, runtime settings, model versions, source manifest, per-attempt findings; original + revised SOW, clause/plan comparisons, audit reports, screenshots, test outputs, cost, elapsed time, external write count. Safe rollback disables automatic retry while keeping manual review, locks and all publication restrictions active.
9. **WP8 — docs/matrix:** update `docs/acceptance-matrix.md`, #271/README links, and reconcile overlapping legacy issues. Keep #298, #303, #272 and FIN-509 open until their acceptance requirements are met.

## Stage gates

| Stage | Exit condition |
| :-- | :-- |
| Diagnose | Each hypothesis confirmed/ruled out/unknown with a reason; both historical runs fully analysed |
| Implement | Focused changes, configuration notes, storage compatibility, rollback; AR-01…AR-18 pass; existing approval/export suite has no new failures |
| Verify | Controlled trace, synthetic inputs, clause comparison, actual audit reports, cost; genuine correction + safe stop; substitutes labelled |
| Demonstrate | Continuous Workspace recording: finding → changed text → re-audit → human review; viewer sees what changed and why the next action is allowed |

## Non-goals and restrictions

No new verifier research, no benchmark/threshold changes (FAIL 0.643 unchanged), no critic modification to obtain a pass, no suppression/downgrade of findings, no disabling evidence verification, no fabricated clarifications/decisions/integration results, no repeated identical regeneration, preserve failed attempts, do not use `run-936e7ff18911` for new provisioning. Automatic retries never write to external systems.


## Phase 2 update (owner decision, 2026-12-18)

**Live budget actually spent:** three of three authorised additional live generation attempts (`run-6521f215cc54`, `run-7e0941225880`, `run-8edd9ef439d9`) — all audit FAIL; three revision attempts (revision 1 -> 10 findings; revision 2 -> 12; revision 3 -> 12). No external writes. **No further live generation is authorised** at this stage. Fallback report: [repair-01-fallback-report.md](fin-509/repair-01-fallback-report.md).

**Phase 2 work (approved):** revision history (#322), AR-01..AR-18 (#323), Candidate Acceptance (#324), Per-Finding Edit Verification (#325), Targeted Clause Repair (#326), deterministic blueprint conformance checks (#327), audit_id + fail-closed locks + repo discrepancies (#328). Admission criteria before requesting a new live budget: 18/18 AR scenarios, green regression suite, at least three defect types repaired targetedly, one rejected worsening candidate, one correct no-progress stop, original/corrected revision comparison, confirmation of zero automatic external writes, readiness report with cost estimate.
