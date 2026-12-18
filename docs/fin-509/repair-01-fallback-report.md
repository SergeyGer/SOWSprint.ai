# AI-REPAIR-01 / controlled live iteration — fallback root-cause report (§7)

The three authorised additional live generation attempts are used. **None passed the unchanged audit; no external system was written** (`integrations=0` on every run). All failed attempts and reports are preserved. The independent verifier acceptance **FAIL 0.643** is unchanged. No threshold, critic rule, finding or evidence check was modified.

## Attempts

| # | Run | Brief | Audit | Automatic repair |
| :-- | :-- | :-- | :-- | :-- |
| 1 | `run-6521f215cc54` | `demo/operations-analytics-brief.md` | FAIL, 8 findings, score 0.2, grounding 0.65, hallucination 0.0 | not triggered before the first failure? one assessment |
| 2 | `run-7e0941225880` | `demo/operations-analytics-brief.md` | FAIL, 9 findings, grounding 0.6471, hallucination 0.0 | Legal called twice; blocking 2 -> 1; still failed |
| 3 | `run-8edd9ef439d9` | `demo/operations-analytics-brief-v2.md` | FAIL, 9 findings, score 0.0, grounding 0.5882, hallucination 0.0 | Legal called twice; blocking 4 -> 3; still failed |

Per-attempt metadata (brief SHA-256, commit, provider configuration, audit outcome): `docs/fin-509/attempt-{1,2,3}.json`. The complete finding lists are in the saved `revisions.audit_report` records (`data/runs.db`, local evidence) and in `docs/fin-509/live-audit-diagnosis.md` for the two pre-iteration runs.

## Revisions through the normal revision workflow

* `run-6521f215cc54` revision 1 (8 targeted fixes): fresh audit FAIL, 10 findings, blocking 3, score 0.0. Persistence was not yet fixed; the candidate was not stored.
* `run-7e0941225880` revision 2 (9 targeted fixes): fresh audit FAIL, 12 findings; candidate stored as revision 2.
* `run-7e0941225880` revision 3 (12 literal fixes): fresh audit FAIL, the same 12 findings; the candidate **overwrote** revision 2 because the graph checkpoint was stale — fixed in #319 (next number = max(document, store) + 1; checkpoint kept current; regression test).

Instruction files: `docs/fin-509/revision-{1,2,3}-operation-analytics.md`; records `attempt-1-revision-1.json`, `attempt-2-revision-1.json`, `attempt-2-revision-2.json`.

## Repair-loop defects found and fixed in this iteration

* **#313** — the router returned only a node name and nothing ever set `repair_target`, so Legal/Architect never received the critique, the previous draft or repair instructions; the retry limit was read from global settings. Now the critic decides once and writes `repair_target`; the router executes it; the session limit applies.
* **#314** — a failed re-audit could leave the previous pass on a new revision; revision number followed the audit attempt; revised candidates were not stored. Fixed.
* **#315, #316** — request-level and node-level tests prove the critique, previous draft (Legal) and repair instructions (Architect) reach the model.
* **#317** — stop on unchanged content and A->B->A cycles; limits 0/1/3 permit 0/1/3 corrections; tested.
* **#318** — automatic corrections obey lock enforcement (restored from the parent; candidate becomes the next revision).
* **#319** — consecutive revisions get new numbers; the checkpoint is kept current; no overwrite.

## Remaining root causes

1. **Drafting quality against the blueprint.** Even with the clarified brief v2 (explicit milestone set, 06:00 publication, DPIA timing, severity definitions, effective date, Confidential Information, access identifiers, IP fallback, DSR wording, transfer mechanism, end of term, stack), the live model still produced 9 findings, including blueprint-consistency findings (M5 vs M4 acceptance/payment) and legal-accuracy findings. This is consistent with the independent FAIL 0.643 but is **not explained away by it**; the run-specific findings stand on their own evidence.
2. **Weak literal revision fidelity.** Revision 3's literal instructions left the same 12 findings in place; the model restated rather than applying the edits. The revision workflow itself was verified (fresh audit, persistence, no inherited pass), but instruction following was not overcome.
3. **Automatic-repair history gap.** The automatic-repair candidate is only persisted when the run reaches the approval gate; the initial draft's audit is not stored as its own revision row.
4. **Fail-open lock enforcement.** If `enforce_lock` raises, the candidate is kept with only a warning (owner finding; to be made fail-closed).

## Proposed engineering remediation plan (Phase 2; no research programme)

1. Persist the initial draft as revision 1 and each changed candidate as its own revision with parent digest, audit ID, report and reason (#322).
2. Complete deterministic AR-01..AR-18; end-to-end AR-07/AR-08 with real digest computation and actual critic call counts (#323).
3. Candidate Acceptance: accept only when a specific defect is removed, a fresh audit ran, no new blocker, protected terms intact, no regression; reject otherwise and keep the parent + rejection reason (#324).
4. Per-Finding Edit Verification: verify each required edit against the diff (#325).
5. Targeted Clause Repair: structured edits (Finding ID, Target clause ID, Original text, Required correction, Proposed replacement, Supporting evidence, Verification result) proposed by the LLM, validated and applied by deterministic code; full regeneration only for justified structural rework (#326).
6. Deterministic blueprint conformance checks before the critic: milestone count/ids, dates/dependencies, budget and payment shares, mandatory deliverables, acceptance criteria, prohibited/unsupported obligations, protected terms; e.g. a fourth-milestone blueprint must detect M5 before the next critic call (#327).
7. Revision/content-bound audit_id, fail-closed lock enforcement, plan/report fixes (#328).

## State of the required workflow

Not demonstrated: no live run passed the audit, so the Workspace approval -> PDF/DOCX -> explicit provisioning confirmation -> Jira/Notion sequence and its acceptance evidence (#298, #303, #272, FIN-509) remain open. #298's gate, confirmation ledger and UI step are implemented and tested; they correctly block without a passing audit. The film is not published. No further live generation is authorised on this stage; a readiness report and cost estimate are required before requesting a new budget.
