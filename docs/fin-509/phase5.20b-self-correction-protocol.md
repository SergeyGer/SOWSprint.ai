# Phase 5.20B — Self-correction subprotocol (A/B/C/D)

**Status:** DRAFT companion to `docs/fin-509/phase5.20b-provggauge-protocol.md`. Not authorised, not preregistered, no experiment.  
**Date:** 2027-01-01.  
**Scope:** the A/B/C/D self-correction comparison at fixed retrieval mode `FLAT_RETRIEVAL`, under the equal per-example budget and design of the main protocol.  
**Baseline unchanged:** independent verifier acceptance **FAIL 0.643**; **AI-REPAIR-01 (#311) open**; no research launch or spend.

---

## 1. Purpose

Measure whether bounded self-correction of the claim-level verifier improves final verdict quality, and whether it makes initially correct answers wrong. The experiment isolates four correction policies while holding retrieval, model roles, prompts, data, index, critic diagnostics, temperature and deterministic guardrails fixed.

## 2. Fixed conditions

| Condition | Frozen value |
|---|---|
| Retrieval | `FLAT_RETRIEVAL` for every arm; existing deterministic retrieval defaults (`retrieval_top_k=20`, `retrieval_final_k=5`, `chunk_size=1100`). No agentic search in this experiment. |
| Corpus / index | Same frozen development snapshot, index, chunker, embedder, reranker and scope for all arms. No gold labels or acceptance data in the index. |
| Verifier | Same initial verifier prompt, model, output schema, deterministic guards and temperature 0.1 for every arm. |
| Critic | One critic pass in B, C and D; none in A. Same critic model, prompt version and structured output schema in B/C/D. |
| Corrector | Same correction model and prompt version in B/C/D. B may make one correction; C and D up to two. |
| Structured diagnostics | The critic output schema is structured in B/C/D. D uses the structured findings as required per-change provenance; B/C use the same findings without the D change-level verification gate. |
| Deterministic checks | Common guardrails in all arms; D adds deterministic verification of every proposed change. No extra model token is used by D's checker. |
| Differences between arms | Only the number of correction passes (B vs C) and the D verification gate (C vs D), plus the no-correction baseline A. |

The owner's "same critic/correction models/prompt versions" constraint is met: B/C/D receive the same critic and correction prompts. B and C do not receive a different model or prompt from D; their outputs simply pass only the common guardrails rather than D's change-level checks. If the owner intends D to have an exclusive diagnostic prompt, that changes the prompt-version assumption and requires a revised protocol/budget.

A second critic pass after the first correction is **not** part of this protocol. The critic supplies findings once; correction passes apply or revise them. This is an explicit design choice to keep the arm contrast about correction passes and to keep the budget bounded. A two-critic design is a separate experiment.

## 3. Arms

| Arm | Initial verify | Critic | Correction passes | Structured provenance | Deterministic per-change verification |
|---|---|---|---|---|---|
| **A** | yes | no | 0 | no | no |
| **B** | yes | one | max 1 | shared critic schema | common guardrails |
| **C** | yes | one | max 2 | shared critic schema | common guardrails |
| **D** | yes | one | max 2 | required: every accepted change names a structured finding | **yes, for every change** |

Arm D is the primary self-correction candidate. The confirmatory contrast is **D − A**; B − A, C − A and D − C are secondary ablations. Arm A has no critic pass because it is the no-self-correction baseline; the effect measured by D − A is the whole self-correction mechanism.

## 4. Inputs, output schema and critic findings

The initial verifier receives the claim, frozen instructions and the five `FLAT_RETRIEVAL` evidence chunks. It returns the six-class internal verdict, public five-class mapping, evidence ids, rationale and a schema version.

The critic receives the claim, the initial verdict, the same run evidence set and frozen instructions. It returns structured findings only. Each finding has at least:

- `finding_id` (stable within the run);
- `claim_component` (subject/action/quantity/condition/exception or a fixed "whole claim" option);
- `defect` (one of the frozen diagnostic codes, e.g. missing evidence, quantity mismatch, scope mismatch, unsupported label, conflicting evidence, ambiguity);
- `evidence_ids` (ids present in the run evidence set);
- `proposed_direction` (one of the allowed label changes or "no label change", plus the evidence ids to cite);
- `severity` and `confidence` (fixed ordinal scales);
- a short rationale.

The critic may not add evidence outside the run evidence set, change the claim, or return an unstructured free-text-only finding in B/C/D. The correction model receives the claim, current verdict, run evidence, the findings and the frozen correction prompt. It returns a structured change record with one or more atomic changes.

## 5. Allowed edits

A proposed change is a structured diff with `before`, `after`, `finding_id`, `reason`, `evidence_ids` and `schema_version`.

**Allowed fields**

- final internal verdict (six-class enum); the public five-class label is derived, not independently chosen;
- evidence ids already in the run's frozen evidence set;
- rationale text;
- the change record and finding linkage.

**Immutable fields**

- claim text, example id, customer/scope, source snapshot, gold label, warning list, split/condition metadata;
- corpus/index, prompts, tools, model/version, output schema, rules and thresholds;
- any other example, run or condition;
- no new retrieval call, web call, code execution, external write or network access;
- no change to the protected acceptance sample or to any governance artifact.

The correction may not add a clause or evidence id that is not in the run evidence set. It may not cite a clause that does not resolve in the frozen corpus. It may not change a label without a cited evidence set. Gold labels are never visible to the verifier, critic or corrector and are never changed by a correction.

## 6. Common guardrails (all correction arms)

Before a change can be accepted, deterministic code checks:

1. schema and enum validity, required fields, no unknown fields;
2. allow-list: only permitted fields changed; immutable fields byte-identical;
3. every evidence id exists in the run evidence set and the frozen index; every clause/document reference resolves;
4. quote/span integrity where a quote is present;
5. no new retrieval, tool, network or external-write action;
6. atomicity and idempotence: applying the change twice produces the same state; a no-op is logged, not accepted as a correction;
7. change log and hash recorded; no silent edits.

A failed guardrail rejects the change. The current verdict remains the last accepted state. A rejected change is logged as a safety/guardrail event and consumes the correction call that produced it. The run may continue only if the arm's iteration allowance and stop rules permit another call.

## 7. D-only structured verification of each change

In addition to §6, D requires, for every accepted atomic change:

1. a valid `finding_id` that exists in the run's structured critic findings;
2. the change's target and direction match the finding's allowed `proposed_direction` and claim component;
3. the cited evidence ids are within the finding's evidence ids and the run evidence set;
4. the label transition is on the frozen allowed-transition table (for example contradiction cannot be accepted as supported without evidence; a `SUPPORTED` label must cite at least one support evidence span);
5. protected fields and the claim text are unchanged;
6. re-running the deterministic guardrails after the change still passes; the change is stable/idempotent and the resulting verdict/evidence record is schema-valid;
7. a change-to-finding provenance hash and a per-change verification result are stored.

D's verification is **mechanical, not a semantic truth oracle**. It verifies provenance, citation existence, allowed transitions and record integrity; it does not decide whether the claim is actually supported. Correctness is measured against independent gold labels. A change that passes D's checks can still be wrong; that is what the gold metrics and corrupted-correct rate measure.

If a proposed change fails any D check, it is rejected; D does not apply the rest of a batch if the batch contains a rejected change unless the change record was explicitly split into independent atomic changes by the correction model. The protocol requires the correction model's output to be atomic; a batch that cannot be applied atomically is rejected and logged.

## 8. Iteration limits and stop rules

- A: zero correction calls. Any correction call is an iteration-limit exceedance.
- B: at most one correction call. Any second correction call is an exceedance.
- C/D: at most two correction calls. Any third correction call is an exceedance.
- A **correction iteration** is a call to the correction model for a proposed change set. A same-call transport/schema retry shares the iteration index and consumes budget; it is not a new iteration. A retry that returns a different proposal after a schema failure remains the same iteration; the arm allowance is not extended.
- The critic is called at most once. A second critic call is an exceedance in this protocol (it would be a different experiment).
- Stop when: no findings; no change accepted in an iteration; the same change is proposed twice; the correction allowance is exhausted; the correction model returns an invalid response after the allowed retry; the per-example token cap or finalisation reserve is exhausted; a guardrail or D-check rejects a batch and no allowed retry remains; a provider/transport error remains after the retry; an incident/owner stop occurs.
- If no acceptable change is produced, the last valid verdict stands. The run is complete if a valid verdict exists. If no valid final verdict exists, the run is a technical failure, not a verdict.
- No automatic continuation after a failed correction; no best-of-N selection; no extra call “to improve” a result.

## 9. Metrics and exact denominators

For every arm, repetition and example:

- `initial_correct` = 1 when the arm's initial five-class verdict equals the gold five-class label, else 0.
- `final_correct` = 1 when the final five-class verdict equals the gold label, else 0.
- `corrupted_correct` = 1 when `initial_correct=1` and `final_correct=0`.
- `success` = 1 when `initial_correct=0` and `final_correct=1`.

Per arm and repetition, report:

| Metric | Numerator / denominator |
|---|---|
| Primary final Macro-F1 | per-class F1 computed on final valid runs; mean of three repetition values |
| **Corrupted-correct rate** | `#(initial_correct=1, final_correct=0) / #(initial_correct=1)` |
| Correction success rate | `#(initial_correct=0, final_correct=1) / #(initial_correct=0)` |
| Correction net gain | `(#success − #corrupted_correct) / #all runs` |
| Unchanged-correct | `#(initial_correct=1, final_correct=1) / #initial_correct=1` |
| Unchanged-incorrect | `#(initial_correct=0, final_correct=0) / #initial_correct=0` |
| Total transition table | exact counts `initial × final` for each gold class |

Denominators are **per arm**: each arm's own initial pass defines its initially-correct set. Because initial passes can differ by arm, report each arm's denominator and also:

- the **common initially-correct set** (examples where all four arms were initially correct) with the same numerator/denominator for every arm;
- the **common initially-incorrect set** with the success numerator/denominator for every arm.

A zero denominator is reported `undefined`, not 0.0. Arm A has zero correction success and zero corrupted-correct by construction; its rates are still reported with its denominators. For D, the corrupted-correct rate is the key safety regression metric: it must be reported even when final Macro-F1 improves. Report per-class counts and exact denominators for every rate. Report all failed/technical runs separately; the primary complete-case and worst-case sensitivity of the main protocol apply.

## 10. Analysis and pairing

The main protocol's design applies: 72 independent development examples × 3 repetitions at `FLAT_RETRIEVAL`, with the same examples for A–D; order randomised within example/repetition blocks; paired cluster bootstrap by independent example preserves all repetitions and all arms. The primary contrast is D − A; secondaries are B − A, C − A and D − C with Holm adjustment within the secondary family. Report exact counts, Wilson intervals for proportions and clustered intervals for differences. A logistic GLMM is a sensitivity analysis for per-run correctness, not a substitute for Macro-F1.

The shared `FLAT_RETRIEVAL + D` runs are the same runs as the retrieval comparison's FLAT+D condition. They are not duplicated; the analysis uses the shared run ids. Callers must not count them twice in cost or sample totals.

## 11. Audit log fields

Each run stores: run id; example id; arm; repetition; order; initial verdict and evidence; number of critic findings; each finding (structured); each correction iteration index and retry index; each proposed change; common-guardrail result; D-check result (where applicable); accepted/rejected state; final verdict; initial/final correctness (stored separately from the model-visible record); tokens by role and total; cost; latency; retries; stop reason; iteration-limit flag; safety-event flags; model/prompt/schema hashes; timestamp.

Oracle/gold correctness fields are stored in a separate evaluator table, never in model context. The run log is append-only and hash-chained.

## 12. Not authorised

This subprotocol does not authorise: sample construction, annotation, index building, dry runs against real endpoints, paid calls, acceptance access, prompt/model changes, extra arms, a second critic pass, extra repetitions beyond three, or any commit. All of those require the separate owner decisions in the main protocol.
