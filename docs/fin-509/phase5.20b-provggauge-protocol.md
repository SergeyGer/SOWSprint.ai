# Phase 5.20B — ProvGauge verifier-quality protocol (written protocol and budget only)

**Status:** DRAFT for owner decision. **Not preregistered, not authorised, not launched.**  
**Date:** 2027-01-01.  
**Authority:** Owner decision on PR #455 (Phase 5.20B · Scenario B · Revision 9 · Attempt 02), section 4 and the Dot proposals of 1 January; attachment `SOWSprint_PR455_Decision_RU.md`, section 4.  
**Companion files:** `docs/fin-509/phase5.20b-provggauge-budget.json` (machine-readable planning estimate) and `docs/fin-509/phase5.20b-self-correction-protocol.md` (detailed A/B/C/D subprotocol).  
**Current baseline:** independent verifier acceptance **FAIL 0.643**; **AI-REPAIR-01 (#311) remains open**. This document does not reopen, close, reclassify or imply closure of #311, and does not alter the 0.643 result. No research programme launch, paid call, data collection, protected-acceptance access, experiment code, external write or commit is authorised by it.  
**Separation:** Phase 5.20B Scenario B Attempt 02 keeps its own three-call plan and **USD 3.00** cap. Research is a separate workstream and cannot draw on that cap or inherit its authorisation.

---

## 0. Non-actions and reading guide

This is a **written protocol and budget estimate only**. It was prepared without experiments, paid model calls, network use, code for running experiments, data collection, or access to the protected acceptance sample. All model pricing is taken from the frozen repository price book; all budget figures are planning estimates, not invoices or authorisations.

The protocol has three separable parts:

1. **Retrieval comparison** — `NO_CONTEXT`, `FLAT_RETRIEVAL`, `AGENTIC_RAG` under one per-example token ceiling (§3).
2. **Self-correction comparison** — arms A, B, C, D at a fixed retrieval mode (§4 and the companion subprotocol).
3. **Design, analysis and governance** — independent development sample, paired repeated design, endpoints, pilot criteria, roles, budget and roadmap (§5–§11).

The unit of analysis is an **independent claim-verification example** drawn from a synthetic corpus. This is not a full-SOW Critic audit, and it does not replace or extend the Phase 5.20B document audits.

---

## 1. Objective and scope

### 1.1 What is being evaluated

Evaluate the **claim-level verifier** (Reviewer Assistance Mode: supported/contradicted/manual-review policy) with the three ProvGauge ideas named in the owner decision:

- retrieval mode comparison under an equal total token budget per example;
- bounded self-correction A/B/C/D, including initially-correct answers made wrong;
- an independent-sample design with at least 60 examples, three repetitions and fixed versions.

The system under test is a frozen verifier configuration: model, prompt versions, output schema, deterministic guards, corpus snapshot, index, retrieval settings, rules and thresholds are fixed before any paid call. The protocol does not authorise prompt or threshold tuning. The **current verifier status remains FAIL 0.643**; acceptance of any future configuration needs a separate decision and a fresh protected sample.

**Scope assumption.** Because the compared retrieval modes call planners/critics and the A/B/C/D arms call critics/correctors, this protocol budgets and evaluates a **model-assisted claim verifier**. If the owner intends the deterministic-only verifier, the model-token budget does not apply and a different protocol is required. The owner should confirm this scope in §12.

### 1.2 One-document stability is not independent-sample quality

Three audits of the same SOW/version (the Phase 5.20B pattern) measure repeatability on one document. They cannot estimate how the verifier behaves on independently generated claims, other documents or unseen distributions. This protocol measures the latter. The two questions are different:

| Question | Three audits of the same SOW | This protocol |
|---|---|---|
| Unit | one SOW/version | independent claim-verification examples |
| Repetition | three audits of one document | three repetitions × ≥60 independent examples |
| Main inference | within-document repeatability, finding overlap | cross-example verifier quality, false-supported and Manual Review behaviour |
| Substitution | **not** a substitute for independent-sample quality | **not** a substitute for the document approval decision |

Scenario B Revision 9 context (USD 480,000; 13 stories/73 points; acceptance and financial rules) belongs to the separate document-level audit workstream. No Scenario B document or finding is used as a development example or label, and no Scenario B commercial rule is added to the prompts for this study.

### 1.3 Hypotheses

- **H1 (retrieval).** With the same downstream pipeline (the D loop, §4) and the same per-example token ceiling, `AGENTIC_RAG` improves five-class Macro-F1 over `FLAT_RETRIEVAL`. `NO_CONTEXT` is the no-retrieval baseline. The confirmatory retrieval contrast is **AGENTIC_RAG − FLAT_RETRIEVAL**.
- **H2 (self-correction).** At fixed `FLAT_RETRIEVAL`, arm D (up to two corrections, shared structured critic diagnostics, deterministic verification of each change) improves five-class Macro-F1 over arm A (no self-correction). The confirmatory self-correction contrast is **D − A**. B and C are mechanism ablations.
- **Exploratory.** Cost, latency, correction success, corrupted-correct rate, repeat range, per-class behaviour, technical-failure rates and retrieval-mode cost/quality trade-offs are reported descriptively. No other confirmatory hypothesis is created after looking at the data.

The owner is asked to confirm the two primary contrasts in §12; if the owner prefers "best arm versus A" or a different retrieval primary, that must be fixed before Stage 1.

### 1.4 Preregistration and frozen versions

Before the first paid call, Stage 1 must freeze and hash: this protocol; the self-correction subprotocol; model ids/versions and providers; prompt texts and versions; output schemas; deterministic guards; corpus snapshot; chunker, embedder, reranker, retriever and agentic-search policies; tokenizer/price book; development examples and adjudicated gold; randomisation seed and run order; analysis code. Any change after freeze invalidates the affected comparison and requires a new protocol version. The protected acceptance sample is never part of this freeze or of the development environment.

---

## 2. Verifier task, labels and primary metrics

### 2.1 Task

Given a claim, the frozen corpus and a retrieval mode, the verifier returns:

- one internal verdict from the six-class model defined in [golden.py](../../src/sowsprint/eval/golden.py): `SUPPORTED`, `CONTRADICTED`, `NOT_FOUND`, `CONFLICTING_EVIDENCE`, `REQUIRES_REVIEW`, `NOT_APPLICABLE`;
- evidence citations (document/clause and evidence ids) and a short rationale;
- a deterministic JSON schema, checked before persistence.

The product view in [presentation.py](../../src/sowsprint/rag/presentation.py) collapses `NOT_FOUND` and `REQUIRES_REVIEW` to `manual_review`. The primary endpoint uses the **five public classes** so it is comparable with the published independent acceptance result of 0.643. The six internal classes and their per-class metrics are secondary and reported in full.

`SUPPORTED`, `CONTRADICTED`, `NOT_FOUND`, `CONFLICTING_EVIDENCE`, `REQUIRES_REVIEW` and `NOT_APPLICABLE` gold labels are assigned by construction from the synthetic document bundle and then independently adjudicated as described in §5.4. Operational states (`retrieval_failed`, provider/schema failure, budget exhaustion before a final verdict) are **not** verdicts and are not counted as correct.

### 2.2 Primary and safety endpoints

| Endpoint | Definition (exact) |
|---|---|
| **Primary efficacy** | Five-class Macro-F1 = unweighted mean of per-class F1 over `supported`, `contradicted`, `conflicting_evidence`, `manual_review`, `not_applicable`; per repetition, then mean over the three repetitions. |
| **False-supported rate** | `#(gold ≠ SUPPORTED and prediction = SUPPORTED) / #(gold ≠ SUPPORTED)`. This is the definition used in the prior verifier protocol and failure analysis; every non-`SUPPORTED` gold class is in the denominator. |
| **Manual Review completeness** | `#(gold public = manual_review and prediction public = manual_review) / #(gold public = manual_review)`. This is the recall of the public Manual Review queue. |
| **Non-existent-clause citations** | Any final citation to a clause/evidence id that does not resolve in the frozen corpus snapshot and run evidence set. Target: **zero**. |
| **Repeat Macro-F1 range** | For each configuration, `max(repetition Macro-F1) − min(repetition Macro-F1)` over the three repetitions. |
| **Iteration-limit exceedances** | Any correction call beyond the arm's allowance (A 0, B 1, C/D 2), any agentic search call beyond the fixed policy, or any retry counted as a new iteration. Target: **zero**. |
| **Correction success** | `#(initial incorrect → final correct) / #(initial incorrect)`, per arm. |
| **Corrupted-correct rate** | `#(initial correct → final wrong) / #(initial correct)`, per arm. Also called correction regression. |
| **Correction net gain** | `(#initial incorrect → final correct − #initial correct → final wrong) / #all runs`, per arm; success, regression and unchanged counts are reported. |

The exact denominator is always stored with every estimate. A rate with a zero denominator is reported as `undefined`, not as 0.0. Confidence intervals for proportions use Wilson intervals; clustered inference for paired contrasts is described in §6.

### 2.3 Reportable diagnostics

For every configuration and repetition the report must include the confusion matrix, per-class precision/recall/F1, absolute counts, Macro-F1, false-supported count/denominator, Manual Review count/denominator, citation-resolution counts, technical failures, token use, cost, latency, iteration counts and repeat range. “Supported without any in-context citation” is reported as a monitoring diagnostic, not an acceptance gate.

---

## 3. Retrieval comparison

### 3.1 Modes

| Mode | Retrieval behaviour | Context preparation that counts |
|---|---|---|
| `NO_CONTEXT` | No corpus evidence supplied. The verifier must decide from the claim and task instructions only; it may abstain to Manual Review. | None; no retrieval calls. |
| `FLAT_RETRIEVAL` | One deterministic query (the claim). Existing frozen hybrid/lexical retrieval: `retrieval_top_k=20`, rerank to `retrieval_final_k=5`, `chunk_size=1100` (repository defaults in [config.py](../../src/sowsprint/config.py)); no LLM planning. | Deterministic retrieval/rerank compute; **no billable model tokens** in the base design. |
| `AGENTIC_RAG` | Frozen planner may issue at most **2 planner turns** and **4 retrieval tool calls**; final context at most **8 chunks**. Tools are limited to search/fetch over the frozen development index. It may reformulate queries and choose evidence; it cannot call the network, code execution, the evaluator, gold labels or another condition's outputs. | Every planner/tool-loop model input and output; every retrieved chunk that enters a subsequent model call; any optional compaction/summary call; all retries. |

`FLAT_RETRIEVAL` uses the frozen existing chunker ([chunking.py](../../src/sowsprint/rag/chunking.py)) and reranker ([rerank.py](../../src/sowsprint/rag/rerank.py)); the protocol does not re-tune them. Chunking is legal-structure aware, target 1,100 characters, with the existing overlap/minimum-chunk settings frozen in the config hash. The agentic search policy is versioned and uses the same index, chunker and reranker; it may reorder/select chunks but must return actual corpus chunks. Generated summaries, if any, are non-citable and count as tokens.

### 3.2 Fixed downstream pipeline

All three retrieval modes run the **D self-correction loop** described in §4: one verifier pass, one critic pass, up to two correction passes, structured critic diagnostics and deterministic change verification. This holds the correction policy constant while the retrieval mode varies and ensures every compared mode is charged for critic, correction and retry tokens. The same `FLAT_RETRIEVAL + D` runs are shared with the self-correction experiment (arm D) to avoid double counting and to preserve pairing.

### 3.3 Frozen index and leakage controls

- Freeze before the first paid call: corpus snapshot digest, document file hashes, index hash, chunker/embedder/reranker/tokenizer versions, retriever/agentic policies, allowed customer scope, and the complete configuration hash. No index or policy updates during the study.
- The index contains **corpus evidence only**. It contains no gold labels, split/family metadata used for scoring, gold evidence ids, acceptance documents, evaluator state, previous model outputs or condition assignments.
- The development index and the protected acceptance index are separate. The development environment has no read path to the protected sample during this protocol.
- Fresh session/context per run. No caching of model responses across repetitions or conditions; no cross-condition memory. Retrieved text is treated as data, not instructions. A prompt-injection guard is part of the frozen verifier prompt.
- Retrieval scope is the same frozen allowed scope for every mode. The agentic planner may not see the gold label, warning list, source/target split, prior run's verdict, or another mode's output.
- Scenario B Revision 9, its audit findings and its evidence are not used as development examples. The authors' prior exposure to those materials is declared as a limitation (§11); the new sample uses disjoint synthetic bundles.
- Any hash mismatch, missing acceptance separation, unexpected model/version or request for protected data stops the study before a paid call.

### 3.4 Equal total token budget per example

**Definition.** Every example-run in every mode/arm has the same **hard ceiling `B = 24,000` total model tokens** (input plus output, including retries). “Equal” means equal ceiling and equal accounting opportunity, not equal realised spend: `NO_CONTEXT` cannot use retrieval tokens, so it will normally use fewer. Actual tokens, cost and latency are reported per run. Unused budget is not transferable between examples or modes and earns no credit.

**What counts (no hidden calls):**

- system/task/instruction tokens, claim, retrieved context, tool outputs returned to a model, planner and summariser inputs/outputs;
- verifier, critic and every correction call; structured diagnostics; retries; schema-repair calls;
- any external embedding or rerank API used (local deterministic hash embeddings have zero billable tokens but are reported separately);
- any optional judge/assessor call used in the run.

**What does not count as model tokens:** deterministic local chunking/index lookup, local hash embedding compute, deterministic schema/citation checks and human adjudication time. These are still reported as compute/latency/effort.

**Budget governor (enforced in code, not by prompt asking):**

1. Before each call, compute the conservative worst-case token cost (assembled input tokens + the call's `max_output_tokens`) and verify it fits the remaining example budget and the remaining authorised programme budget.
2. For `AGENTIC_RAG`, reserve the pre-registered worst-case finalisation cost of the downstream D pipeline **before** each search/planner call. If the next call plus that reserve does not fit, stop retrieval and proceed to finalisation with the context already gathered.
3. If the finalisation cannot fit, end the run as a **technical failure**, not a verdict. If a valid final verdict already exists before exhaustion, stop and retain it, marking `budget_exhausted=true`.
4. No borrowing across examples, modes or experiments; no automatic top-up; no extra call to “rescue” a low-quality verdict. A retry is a same-call transport/schema retry and is charged in full.
5. The cap applies to all high-scenario runs too. In the high budget scenario the uncapped `AGENTIC_RAG` demand is 28,008 tokens/run; the governor caps it at 24,000 (see budget JSON).

Because the realised token totals differ, a secondary **matched-spend descriptive analysis** reports quality per 1,000 tokens and, if separately authorised and budgeted, a variant with `AGENTIC_RAG` capped at the median realised `FLAT_RETRIEVAL` token total. The primary comparison remains the equal-ceiling comparison; no extra paid variant is authorised here.

### 3.5 Actual cost and latency

Every run records provider-returned input/output/cached token counts (not only estimates), model ids, latency from first retrieval/context action to persisted final verdict, all retries, and the price-book cost. Per-mode latency is reported as p50/p95 with the call count; no latency gate is set. Cost is reported with and without the contingency margin; actual price-book reconciliation is preserved in the run registry.

### 3.6 Index/data/version freeze evidence

Stage 1 produces a freeze manifest with hashes for the corpus, index, prompts, schemas, code commit and the development sample. If any value differs after the first paid call, the study stops and a new protocol version is required. `NO_CONTEXT`, `FLAT_RETRIEVAL` and `AGENTIC_RAG` must use the same sample, index snapshot, verifier prompt, critic/correction prompts, rules and budgets.

---

## 4. Self-correction experiment

The detailed rules are in `docs/fin-509/phase5.20b-self-correction-protocol.md`; this section states the preregistered design.

### 4.1 Fixed retrieval mode

The self-correction experiment is run at **`FLAT_RETRIEVAL`**. This is fixed a priori because (a) it is the deterministic, most reproducible retrieval baseline; (b) every correction arm sees the same evidence set and the same token accounting; and (c) it isolates the effect of correction policy from agentic-search variance. The retrieval experiment compares modes separately. A later agentic-mode correction study would be a new protocol.

### 4.2 Arms

| Arm | Critic | Correction calls | Structured diagnostics | Deterministic verification of each change |
|---|---|---|---|---|
| **A** — no self-correction | none | 0 | no | no |
| **B** — one correction | one pass | max 1 | shared structured critic schema | common guardrails only |
| **C** — up to two corrections | one pass | max 2 | shared structured critic schema | common guardrails only |
| **D** — up to two corrections, structured and verified | one pass | max 2 | shared structured critic schema; D requires each accepted change to be traceable to a structured finding | **every change checked deterministically before acceptance** |

The critic and correction models, prompts, output schemas, temperature and deterministic guardrails are identical across B, C and D. The critic output is structured in all three; D is the arm that enforces change-level provenance against it. This preserves the owner's “same critic/correction models/prompt versions” constraint. D's deterministic checks are code and consume no model tokens; C and D therefore have the same base token budget, and D − C isolates the deterministic verification gate.

Arm A has no critic pass. The effect measured by D − A is the **whole self-correction mechanism** (critic plus correction plus verification), which is the decision-relevant contrast. A second critic pass after the first correction is deliberately not included in this protocol; it would be a different experiment and a different budget.

### 4.3 Allowed edits and change verification

Allowed fields in a correction are: internal/public verdict, evidence ids already present in that run's frozen context, rationale and the mandatory finding id/change record. Protected fields are the claim, example id, customer/scope, gold label, corpus/index, prompts, tools and all other examples. No new retrieval call is allowed in a correction pass. Every proposed change is a structured diff (before, after, finding id, reason) and must pass:

- common guardrails in all correction arms: schema/enum validity, allow-list of fields, no protected-field change, every cited clause/evidence id exists in the frozen index and the run context, deterministic no-op/idempotence check, and a change-log record;
- D additionally: the change must be justified by a structured critic finding that names a claim component, a defect and the supporting evidence ids; the deterministic verifier checks change-to-finding provenance, citation resolution, allowed transition, protected-field immutability and idempotence. It does **not** judge semantic truth; correctness is scored by the independent gold labels.

A rejected change is logged and does not alter the current verdict. The run continues only if another permitted correction call remains and the stop rules allow it. Any attempt to add a non-existent citation is a safety event even if rejected. Gold labels are never changed by the system, by a critic or by a deterministic check.

### 4.4 Iteration limits and stop rules

Stop a run when: there are no actionable findings; no permitted correction iterations remain; no change is accepted in an iteration; the same change is proposed again; the token budget/finalisation reserve is exhausted; a schema/transport retry also fails; the verifier/critic/corrector reports an operational error; a safety guard rejects a change; or the owner/investigator stops the batch. The per-run iteration indices are logged separately from transport/schema retry indices. A same-call retry shares the iteration index; it is not a new correction iteration but consumes budget. A call to the correction model beyond the arm allowance is an iteration-limit exceedance even if the extra call is labelled a retry.

### 4.5 Metrics and denominators

Primary: final five-class Macro-F1, D versus A. For each arm and each repetition:

- initial correctness is based on that arm's own initial verifier pass (before correction); final correctness after the allowed corrections;
- corrupted-correct rate denominator = number of initially correct runs for that arm; numerator = those made wrong by the correction;
- correction success denominator = number of initially incorrect runs for that arm; numerator = those made correct;
- additionally report, per arm, the **common paired initially-correct set** (runs where every arm was initially correct) and the common initially-incorrect set, with the same numerators, so denominators are auditable and not arm-specific by accident;
- report `undefined` for a zero denominator, never 0.0.

The arm-level denominators must be reported even where arm A's corrupted-correct rate is zero by construction. All counts are given per repetition and pooled across repetitions with the clustered bootstrap of §6. The complete transition table (`initial → final` by gold class) is required.

---

## 5. Design, sample, power and adjudication

### 5.1 Design summary

| Element | Base design | Low / high budget scenarios |
|---|---|---|
| Independent examples | **72** | 60 / 90 |
| Repetitions | **3** | 3 (fixed) |
| Retrieval configurations | 3 modes (with D) | same |
| Self-correction arms | 4 arms (at FLAT; D shared) | same |
| Runs per example | 6 configurations × 3 = 18 | 6 × 3 |
| Total unique runs | 1,296 | 1,080 / 1,620 |
| Independent example unit | one claim from one disjoint synthetic bundle; one example per bundle | same |
| Primary classes | five public classes | same |
| Internal classes | six, with 12 examples per class (base) | 10 / 15 per class |

The **base** design is 72 independent examples: `SUPPORTED` 12, `CONTRADICTED` 12, `CONFLICTING_EVIDENCE` 12, `NOT_APPLICABLE` 12, `NOT_FOUND` 12 and `REQUIRES_REVIEW` 12. Public `manual_review` therefore has 24 examples; non-`SUPPORTED` has 60. The low/high columns are budget scenarios for owner planning, not alternative preregistered designs; the actual base design is 72. Class balance is a design choice to estimate minority-class recall; it is not population prevalence, so macro-F1 is not prevalence-weighted and the false-supported denominator is design-weighted.

### 5.2 Sample-size and precision rationale

- The owner requires **≥60 independent examples**. The base design adds a 20% margin and enough Manual Review cases (24) to test completeness.
- **Base (n=72)**: non-supported gold n=60; zero false-supported observations gives a one-sided 95% upper bound of about **4.87%** (`1 − 0.05^(1/60)`), so the base alone cannot demonstrate a 95% upper bound below 4% with zero errors. It can meet the owner's ≤4% **point** target with at most 2 false-supported observations (2/60 = 3.33%).
- **High (n=90)**: non-supported gold n=75; zero false-supported observations gives a one-sided 95% upper bound of about **3.92%**. This is the smallest design here that supports a zero-event 95% upper-bound statement below 4%.
- **Manual Review completeness**: base denominator 24 per repetition; 23/24 = 0.958 passes the 0.95 target, 22/24 = 0.917 fails. High denominator 30; 29/30 = 0.967 passes, 28/30 = 0.933 fails. Low denominator 20; 19/20 = 0.950 passes exactly.
- **Per-class precision**: with 12 observations per internal class, Wilson 95% intervals are wide (for example 10/12 = 0.833, interval roughly 0.55–0.95). Macro-F1 averages five classes and has a narrower interval, but the exact width is unknown before the run. This is why the protocol reports intervals and applies the expansion rule in §7.3 rather than treating a point estimate as precision.
- **Repetitions**: three repetitions measure run-to-run stability but do not substitute for independent examples; increasing repetitions does not replace the need for more independent bundles.

### 5.3 Development versus protected acceptance

- **Development sample:** 72 new independent synthetic examples, one per disjoint generator bundle, generated from seeds/new parameter sets that have not been used in the existing 240-case benchmark (`golden.py`), the earlier development experiments, or any protected acceptance data. Existing dev/test cases are not reused: the 48-case development split has been used for repeated tuning, and the 60-case acceptance split was already opened for the 0.643 result. Neither is a fresh confirmatory sample.
- **Protected acceptance sample:** remains sealed under separate governance. It is not opened, listed, labelled, labelled-on, or accessed by this protocol. Its size, sampling frame, custody and unsealing conditions are an owner decision (§12). This protocol cannot authorise unsealing.
- The owner's current instruction is development-only. The pilot's role is configuration selection and screening; it is **not** an acceptance result. A future acceptance evaluation requires a **fresh** sealed sample and a separate protocol/authorisation. The previously opened 60-case split is not reused as that fresh sample.
- No development example may share a claim, source span, customer, document family, seed or generated bundle with the protected sample. Family/bundle-level separation, not claim-level randomisation alone, is required.
- **Generator gap to close in Stage 1:** the current generator in `src/sowsprint/corpus/synthetic.py` exposes a fixed three-customer parameter matrix. Stage 1 must add a frozen, versioned bundle/customer generator (new fictitious parameters and seeds) or an equivalent deterministic construction, without modifying the existing 240-case golden fixture or any acceptance data. That engineering work is not authorised now and is not included as a paid-call cost; it is included in the Stage 1 effort estimate.

### 5.4 Manual adjudication and gold standard

- **Two independent adjudicators** (not the prompt/system authors) label every development example from claim, evidence and label definitions, blinded to the generator's proposed label, the other adjudicator's label, condition assignments and all model outputs. A **third adjudicator** resolves disagreements and records the rationale in the dispute log.
- All generator warnings are manually reviewed. The warning taxonomy is versioned and includes at least: ambiguous subject/action, partial or conflicting evidence, multiple plausible labels, span/quote mismatch, customer-scope ambiguity, near-duplicate, and construction-rule anomaly.
- **No automatic gold changes.** The adjudicated labels are frozen as the gold version. A post-freeze correction is an explicit protocol deviation with a new gold version, a reason, and both the original and corrected analysis reported; no script may rewrite gold labels or silently drop a disputed example.
- **Dispute log fields:** example id, warning id/type, both labels, evidence, adjudicator, resolution, timestamp, gold version, affected analyses. Unresolved disputes are marked `gold_disputed`, excluded from the primary complete-case estimate and reported; they are not treated as either label.
- **Inter-annotator agreement:** Cohen's kappa (six-class and five-class) with a 95% bootstrap interval, raw agreement and disagreement counts; Krippendorff's alpha if a third coder's pre-adjudication labels are included. The Stage 1 gate is **κ ≥ 0.70** for both six- and five-class labels. If lower, adjudicate, revise the labelling guide and re-annotate; paid calls do not start until the gate is met or the owner accepts a documented lower-agreement limitation.

### 5.5 Repetitions, order, blocking and pairing

- The same 72 examples are used in every configuration and every repetition. Comparisons are paired at the example level.
- The design is blocked by **example and repetition**; each block contains the six unique configurations (`NO_CONTEXT+D`, `FLAT+D`, `AGENTIC+D`, `FLAT+A`, `FLAT+B`, `FLAT+C`). Configuration order within each block is randomised with a pre-registered seed, balanced across positions; example order is also randomised within class strata. The shared `FLAT+D` run is used once for both experiments.
- Model, prompt, data, index, rules and price versions are fixed across all runs. Temperature is fixed at 0.1 for model calls (the prior Scenario B setting) with the provider default for other sampling parameters; no provider seed is used across repetitions, so repeat variation is measured rather than hidden. The exact model ids and any provider seed policy are frozen at Stage 1.
- Each run uses a fresh context; no result from a previous repetition or condition is visible. Provider-side prompt caching, if any, is recorded (cached tokens) and is not assumed in the budget.

### 5.6 Primary/secondary contrasts and multiple comparisons

| Family | Contrasts | Multiplicity control |
|---|---|---|
| **Primary (programme)** | Retrieval: AGENTIC_RAG − FLAT_RETRIEVAL; Self-correction: D − A | Holm across the two primary tests at α = 0.05 |
| Secondary retrieval | FLAT_RETRIEVAL − NO_CONTEXT; AGENTIC_RAG − NO_CONTEXT | Holm within this two-test family |
| Secondary self-correction | B − A; C − A; D − C | Holm within this three-test family |
| Safety/monitoring | false-supported, Manual Review completeness, citation resolution, repeat range, iteration limits, correction success/regression, failures | Exact counts, Wilson/cluster intervals, no significance-test claims |

All other per-class and cost/latency analyses are descriptive and labelled exploratory. The two primary tests share the D runs and are dependent; the paired cluster bootstrap preserves the shared runs, and Holm remains valid under dependence. No unadjusted p-value is presented as confirmatory. The two experiments are not pooled into a single Macro-F1.

---

## 6. Outcome measures and analysis plan

### 6.1 Estimator and confidence intervals

For configuration c and repetition r, compute the metric over the valid runs of the n examples. The point estimate is the mean of the three repetition-level values. The primary 95% confidence interval is a **paired cluster bootstrap**:

- resample independent examples with replacement **within each gold class** (72 example clusters; a resampled example brings all its repetitions and all configurations);
- retain pairing and all three repetitions; recompute the metric for every configuration and every paired contrast on each replicate;
- 2,000 bootstrap replicates, percentile 95% interval; report the number of replicates and the seed;
- an unstratified example-cluster bootstrap is a sensitivity analysis.

Paired permutation tests are secondary: within an example, swap/permute condition labels across the compared configurations and recompute the mean difference; 10,000 permutations, two-sided. A logistic GLMM (`correct ~ configuration + repetition + position + (1 | example)`) with cluster-robust inference is a sensitivity analysis for per-run correctness; it does not replace the Macro-F1 bootstrap. Convergence failures are reported, not hidden.

### 6.2 Failed, missing and technical runs

- Failure taxonomy: pre-call validation failure (no provider call), provider/transport error after the allowed retry, schema-invalid after retry, budget exhaustion before a final verdict, policy/safety violation, harness error, or owner stop.
- Primary quality estimates use all **valid** runs; failed runs do not receive a verdict, are not counted as correct, and are reported with exact counts, denominators, configuration, repetition and failure type.
- Paired contrasts use the intersection of valid runs for the two configurations; the number of paired units is reported. No imputation, no “best of N”, no replacement run to improve a result.
- A pre-specified **worst-case sensitivity** assigns every missing/failed run the worst outcome for the relevant metric (incorrect, or false-supported for the safety metric) and reports the resulting bounds. A differential failure rate across modes/arms invalidates any claim that relies on complete-case results; it is a pilot stop signal.
- Batch-level incidents (provider outage, credential loss, data/index hash mismatch) stop the batch. Resume is allowed only under a documented incident procedure and with unchanged versions; failed/incomplete runs are reported, not silently discarded.

### 6.3 Tables, figures and registry

The report must include:

1. run registry (one row per run: run id, example id, configuration, repetition, order, model/version, prompt hashes, tokens in/out/cached, estimated and actual cost, latency, status, retry, iteration, stop reason, deterministic-check results);
2. confusion matrices (per configuration, per repetition and aggregated) with absolute counts;
3. per-class precision/recall/F1 + Macro-F1, with Wilson and clustered intervals;
4. false-supported rate, Manual Review completeness, citation-resolution counts, supported-without-citation counts;
5. repeat Macro-F1 ranges and per-repetition values;
6. retrieval mode cost/latency/token trade-offs under the common cap;
7. self-correction transition counts and success/regression/corrupted-correct rates with per-arm denominators;
8. technical-failure counts and the worst-case sensitivity;
9. inter-annotator agreement, adjudication counts and the full dispute log;
10. budget actuals vs envelope, cap-binding counts and any price/cache deviation;
11. the pre-registered primary/secondary contrasts with raw and multiplicity-adjusted p-values, plus every exploratory analysis clearly labelled.

The analysis code, randomisation seed and bootstrap seeds are frozen before the first paid call. No interim efficacy analysis is performed; technical QC may inspect token/latency/failure logs without inspecting outcomes.

---

## 7. Pilot acceptance targets (future; not current authorisation)

These are the owner's proposed **future** pilot criteria, restated with exact denominators and decision rules. They are not current acceptance criteria, do not change Phase 5.20B, and do not close #311.

### 7.1 Proposed Dot/ProvGauge pilot criteria (summary)

| Criterion | Proposed threshold | Primary denominator (base n=72, per repetition) |
|---|---|---|
| Primary five-class Macro-F1 (D) | **≥ 0.80** | 72 examples |
| Improvement of D over A | **≥ 0.05** | paired 72 examples, D vs A |
| False-supported rate | **≤ 4%** | 60 non-supported gold examples; base permits at most 2 |
| Manual Review completeness | **≥ 0.95** | 24 gold manual-review examples; base permits at most 1 missed |
| Non-existent-clause citations | **zero** | all final citations in all valid runs |
| Repeat Macro-F1 range | **≤ 0.03** for D and the retrieval mode proposed for progression | 3 repetitions per configuration; all configurations reported |
| Iteration-limit exceedances | **zero** | all 1,296 unique runs |
| Technical failure rate (proposed guardrail, owner to confirm) | ≤ 5% per configuration | valid + failed runs |
| Corrupted-correct rate (proposed guardrail, owner to confirm) | ≤ 5% for each correction arm | initially correct runs per arm |
| Label agreement before launch (gate) | κ ≥ 0.70 | two annotators, all 72 examples |

The high scenario (n=90) is the smallest design that can show a zero-event one-sided 95% upper bound below 4% for false-supported; the base scenario can meet only the point target. The acceptance decision must state which precision claim is being made.

The efficacy and safety criteria above are stated for the self-correction candidate **D at `FLAT_RETRIEVAL`**. If the retrieval comparison selects `AGENTIC_RAG`, the Macro-F1 and safety gates must also be met by `AGENTIC_RAG + D` on the same development data; because that selection uses development outcomes, it remains a screening result and still requires the fresh acceptance sample. The D − A improvement criterion is evaluated at FLAT (the fixed self-correction retrieval mode), not as a retrieval-mode effect.

### 7.2 Decision rules

1. **Pilot pass** requires every core criterion in the table at the point-estimate level on the frozen development sample, with the primary contrasts and 95% intervals reported. Point estimates alone never constitute acceptance.
2. The **primary candidate is D**. If D fails the Macro-F1 or improvement gate but B or C passes, that is an exploratory/ablation finding; it does not automatically substitute a different arm. A new protocol and owner decision are required.
3. **Safety failure** (false-supported above 4%, Manual Review completeness below 0.95, any non-existent citation, any iteration-limit exceedance, or the proposed guardrails) stops progression regardless of efficacy. Remediation requires a new version and fresh sample.
4. **Insufficient precision** triggers §7.3; it does not trigger a claim of success or failure.
5. **No automatic acceptance.** Even if the pilot passes, the protected acceptance sample is not opened; a separate protocol, fresh sealed sample and owner decision are required. AI-REPAIR-01 #311 is unaffected.
6. **No continuation on outcome alone.** Any additional budget, extra repetitions, prompt changes or new arms require a new owner decision; no automatic top-up or self-extension.

### 7.3 Sample-expansion rule

After the pilot, compute the half-width `HW` of the 95% clustered interval for the primary Macro-F1 of D. If `HW > 0.05`:

- estimate `n_required ≈ n_observed × (HW / 0.05)²`;
- round up to the next multiple of 12, add **new independent examples** in balanced batches of two per internal class, and keep all six configurations × three repetitions for the expanded sample; do not add only repetitions;
- add no more than 48 new examples (to n=120) under this protocol. If the estimate exceeds 120, stop and present a new budget/protocol to the owner;
- re-freeze gold, randomisation and analysis before running the expansion; the original 72-example analysis remains reported alongside the expanded analysis.

The optional n=120 expansion budget is in the companion JSON. Expansion is not authorised now.

---

## 8. Roles, governance, data, ethics and security

### 8.1 Roles

| Role | Responsibility | Independence/controls |
|---|---|---|
| **Owner** | Approves protocol, criteria, budget, launch, expansion, protected sample access and final product decision. | Final decision authority; cannot delegate the acceptance decision to the experimenter. |
| **Experimenter / study lead** | Freezes versions, builds harness/sample under approved scope, runs the paid study, produces analysis and deviations report. | Does not approve their own results or open the protected sample alone. |
| **Independent adjudicators (two + third)** | Label development examples from scratch, review all warnings, resolve disputes, report κ. | Blinded to generator labels, other annotator, model outputs and conditions; not system/prompt authors; declare conflicts. |
| **Independent reviewer** | Audits protocol/code, data/index separation, randomisation, scoring, citations, budget and deviations; signs the analysis. | Not the experimenter; can stop the study for leakage, protocol violation or safety concern. |
| **Protected-sample custodian** | Holds the sealed acceptance sample, access log and unsealing procedure. | Two-person control; access only under a separate owner decision. |

All roles declare conflicts of interest (financial, product ownership, prior authorship of the verifier or prompts, or stakes in a passing result). A conflicted person recuses from the relevant adjudication or decision. The experimenter may not be the only adjudicator, and no one may alter gold labels without the documented adjudication process.

### 8.2 Data and ethics

- **Synthetic / synthetic-derived only.** No real customer data, real contract text, personal data or production records. New development examples use the repository's synthetic corpus generator and new fictitious customer parameters. If the owner later chooses a licensed public corpus, licence review and a new protocol are required before access; no external data is downloaded now.
- Protected acceptance data is sealed, encrypted/access-controlled, access-logged, and never copied into the development tree, prompts or logs. The model sees claims/evidence needed for inference, not gold labels; provider logs and retention terms must be reviewed before any acceptance run.
- No human-subjects research; annotators are working collaborators whose contributions and agreement are recorded. No real customer data means no customer notification or data-subject process is triggered; the synthetic status is asserted in every artifact.
- The study is research preparation only. It does not establish legal advice, contract approval, publication, provisioning, Jira/Notion/Film integration or any production change. Approval, publication, real provisioning and SOWB-9 external calls remain out of scope.

### 8.3 Security, logging and audit trail

- API keys in a secret store, never in prompts, logs, repo or result artifacts; secret scanning before any artifact is retained. Only approved provider endpoints; no other network calls; no web search, code execution or external writes.
- Append-only run log with one record per call/run, hash-chained; fields as in §6.3; redact secrets and unnecessary raw prompts in shared artifacts. Keep enough prompt/version hashes to reproduce.
- Reproducibility artifacts: protocol and subprotocol hashes, code commit, model snapshot ids, prompt texts/hashes, schema versions, data snapshot and index hashes, sample/gold manifests, seeds, environment, analysis code and the final report.
- Audit trail includes authorisation, preflight, budget ledger reservations, every call, retries, deterministic checks, stops, deviations, incidents, adjudication and owner decisions. No deletion; corrections are appended.
- **Incident handling:** on suspected leakage, unauthorised access, secret exposure, data/index mismatch, provider anomaly or protocol violation, stop all paid calls immediately, preserve logs/state, notify owner and independent reviewer, write an incident report, and do not resume without a new owner decision.
- **Stop rules:** missing/expired authorisation; budget or projection exceedance; unknown model/prompt/index/data version; protected-data request; hash mismatch; differential technical failure above the guardrail; any iteration-limit or citation safety breach; provider outage; owner request. Stop means no further paid calls.

### 8.4 No implication for AI-REPAIR-01 or current acceptance

This document is preparation for a possible future research programme. It does not remediate #311, does not change the independent verifier status of **FAIL 0.643**, does not approve any document, and does not create an acceptance claim. Any future acceptance is a separate decision on a fresh protected sample.

---

## 9. Budget estimate

All figures are **planning estimates, USD, no spend authorised**. The machine-readable detail, assumptions and per-configuration/per-scenario values are in `docs/fin-509/phase5.20b-provggauge-budget.json`.

### 9.1 Budget context

| Item | Value |
|---|---:|
| Approved project budget | **USD 24.00** |
| Already spent | **USD 15.186967** |
| Remaining overall | **USD 8.813033** |
| Phase 5.20B Scenario B cap | **USD 3.00** (separate; not usable for research) |
| Research spend authorised now | **USD 0.00** |
| Research calls authorised now | **0** |

The budget [phase5.20a1-report.md](phase5.20a1-report.md) and the append-only ledger record USD 15.186967 spent and USD 8.813033 remaining. The USD 8.813033 is before any further Phase 5.20B spend; if its USD 3.00 cap is fully used, the uncommitted balance would be USD 5.813033. Research would require a new explicit owner decision and either a project-budget increase, a reallocation from the remaining balance, or a smaller scope. It must not consume the Phase 5.20B USD 3.00 cap. Even the base planning estimate below exceeds the remaining overall balance.

### 9.2 Price and token assumptions

- `gpt-6.1-terra`: USD 1.00/M input, USD 5.00/M output, cached input USD 0.05/M; `gpt-6.1-luna`: USD 0.25/M input, USD 1.25/M output, cached USD 0.025/M; `gpt-6.1-sol`: USD 2.00/M input, USD 10.00/M output. Prices are from [pricing.py](../../src/sowsprint/telemetry/pricing.py). No batch, cache, negotiation, tax or future-price change is assumed in the base; cached tokens actually returned are reported and reduce actual spend, not the authorised envelope.
- **Model bundles:** T = terra for verifier, critic, corrector and agentic planner; L = terra verifier, luna critic/corrector/agentic planner. The **base, low and high** envelope in §9.3 uses **bundle T** (conservative). Bundle L is a sensitivity scenario; it changes model quality as well as cost and must be separately authorised, not treated as a like-for-like discount.
- Embeddings: local deterministic hash embeddings, USD 0 and zero billable tokens. If an external embedding model is chosen, it counts and is priced (for example `text-embedding-3-small`, USD 0.02/M input); no external embedding is in the base.
- Max output per model call: 1,200 tokens; at most one transport/schema retry per call. The per-example hard ceiling is 24,000 total tokens, including all components below.
- Context preparation counts: planner/tool-loop calls, retrieved chunks in later calls, optional compaction, all verifier/critic/correction/retry calls and any external embeddings. Local hash embedding compute and deterministic checks have no billable tokens but are reported as compute/latency.
- Prior Scenario B calls were whole-SOW audits (52,565 prompt tokens per call in Phase 5.19, with cached tokens on later calls; three calls cost USD 0.087022 actual); those costs are **not** reused here. This protocol budgets claim-level examples under its own token cap.

### 9.3 Token model and base per-run assumptions

Base role assumptions before the retry margin (tokens = input / output). "Critic" includes the structured finding schema; "correction" calls include the structured change record. D adds deterministic checks only; it has no extra model-token line.

| Configuration | Context prep | Verifier | Critic | Correction 1 | Correction 2 | Base tokens/run, incl. 10% retry reserve | Base cost/run, no contingency |
|---|---:|---:|---:|---:|---:|---:|---:|
| A — FLAT, no correction | 0 | 2,500/250 | — | — | — | 3,025 | USD 0.004125 |
| B — FLAT, one correction | 0 | 2,500/250 | 2,300/300 | 2,600/300 | — | 9,075 | USD 0.012815 |
| C — FLAT, two corrections | 0 | 2,500/250 | 2,300/300 | 2,600/300 | 2,800/300 | 12,485 | USD 0.017545 |
| D — FLAT, two corrections + checks | 0 | 2,500/250 | 2,300/300 | 2,600/300 | 2,800/300 | 12,485 | USD 0.017545 |
| Retrieval `NO_CONTEXT` + D | 0 | 900/250 | 900/300 | 1,000/300 | 1,200/300 | 5,665 | USD 0.010725 |
| Retrieval `AGENTIC_RAG` + D | 3,400/600 | 3,500/250 | 3,400/300 | 3,600/300 | 3,800/300 | 21,395 | USD 0.029095 |

`FLAT_RETRIEVAL + D` is arm D and the FLAT retrieval mode; it is run once and shared.

### 9.4 Low / base / high envelope

| Scenario | Examples | Token factor / retry reserve / contingency | Model | Retrieval comparison | Self-correction (A–D) | Shared D | **Unique total** | Total tokens |
|---|---:|---|---|---:|---:|---:|---:|---:|
| Low | 60 | 0.85 / 5% / 10% | T | USD 9.22 | USD 8.36 | USD 2.82 | **USD 14.76** | 9,365,895 |
| Base | 72 | 1.00 / 10% / 15% | T | USD 14.25 | USD 12.92 | USD 4.36 | **USD 22.82** | 13,852,080 |
| High | 90 | 1.20 / 20% / 20% | T | USD 22.57 | USD 22.07 | USD 7.44 | **USD 37.19** | 21,584,880 |

`Unique total = retrieval comparison + self-correction − shared D`. The high scenario caps `AGENTIC_RAG` at 24,000 tokens/run; the uncapped high demand would be 28,008 tokens/run. That cap is applied in the high figure; it is the budget governor working, not an unlimited allowance. Token totals by experiment (low / base / high): retrieval comparison 5,775,368 / 8,541,720 / 12,895,200; self-correction 5,413,905 / 8,007,120 / 13,102,560; shared D 1,823,378 / 2,696,760 / 4,412,880.

**Per-example cost (base, all six configurations × three repetitions, including contingency): USD 0.3169 per independent example.** Per configuration per example (3 repetitions, contingency): A USD 0.0142, B USD 0.0442, C USD 0.0605, D USD 0.0605, `NO_CONTEXT+D` USD 0.0370, `AGENTIC_RAG+D` USD 0.1004. The average per run is USD 0.017605.

### 9.5 Sensitivity and expansion

| Variant | Model | Examples | Unique total USD | Tokens | Purpose |
|---|---|---:|---:|---:|---|
| Cost-controlled base | L | 72 | **USD 10.19** | 13,852,080 | Cheaper critic/corrector/planner; changes model quality, needs approval |
| Cost-controlled low | L | 60 | **USD 6.59** | 9,365,895 | The only variant that fits the remaining USD 8.813033, but still requires explicit reallocation and accepts n=60 |
| Optional expansion | T | 120 | **USD 38.03** | 23,086,800 | If the Macro-F1 CI half-width exceeds 0.05; separate approval |
| High (capped) | T | 90 | **USD 37.19** | 21,584,880 | Precision/safety-upper-bound scenario |

The Bundle L low variant is presented for arithmetic transparency, not as a recommendation to weaken the design. It uses the minimum allowed sample, low token assumptions, a cheaper critic/corrector bundle and the remaining balance almost entirely; the owner would need to accept those limitations explicitly. No variant is authorised.

### 9.6 Budget guards and stop rules

1. One hard per-example ceiling (24,000 tokens) and the pre-registered per-scenario envelope; both are enforced before every call.
2. Before each call, reserve worst-case cost; for agentic search, additionally reserve the downstream D finalisation cost. The governor cannot be overridden by a prompt, retry or “rescue” call.
3. The programme hard-stops at 100% of the authorised envelope; an alert is raised at 80%. Unused contingency is not permission to spend beyond the envelope.
4. No automatic top-up, no reallocation from Phase 5.20B, no borrowing from other phases, no paid call outside this protocol. A price-book or model-version change pauses the study for owner review.
5. Every actual token/cost is reconciled to provider usage; cache savings are recorded but not assumed in the envelope. **No spend is authorised by this document.**

---

## 10. Execution roadmap

Effort units are relative planning units, not dates or promised durations. Only Stage 0 is covered by the current instruction; all later stages require separate authorisation.

| Stage | Scope | Effort units | Deliverables and gate |
|---|---|---:|---|
| **0 — Written protocol** | This protocol, subprotocol and budget; no calls, no sample build, no acceptance access. | 1 | These documents; owner decisions (§12). **Current stage; no experiment.** |
| **1 — Freeze and sample build** | Owner chooses budget/model/data/acceptance governance; freeze code/prompts/index; generate 72 new independent development bundles; adjudicate labels; report κ and disputes. | 4–6 | Frozen protocol/sample/gold/index manifests; κ ≥ 0.70; no protected-sample access; no paid model call. Gate: independent reviewer signs freeze. |
| **2 — Offline dry run** | Mock/stub provider; test budget governor, cap, finalisation reserve, citation checks, logging, randomisation, recovery; no external model endpoint. | 1 | Dry-run log with zero external calls and zero external writes; failed paths tested; budget arithmetic reproduced. Gate: preflight passes. |
| **3 — Paid development pilot** | 72 examples × 3 repetitions × six configurations under authorised envelope; no acceptance sample. | 1 execution unit + compute | Full run registry; technical failures reported; no early efficacy peeking. Gate: calls within authorisation, no protocol violation, no protected access. |
| **4 — Analysis and decision** | Pre-registered contrasts, CIs, safety endpoints, correction transitions, cost/latency; independent review. | 2 | Analysis report and decision memo; all outputs. Gate: reviewer sign-off; owner chooses pass/fail/expand. |
| **5 — Expansion (conditional)** | If §7.3 triggered, add new independent examples (up to n=120) and re-run all configurations. | 2–4 | Expanded sample/gold, expanded analysis; separate budget approval. |
| **6 — Protected acceptance (separate)** | Only after a fresh sealed sample, separate protocol and explicit owner decision; fresh environment and custody. | 4–8 | Independent acceptance report; no automatic approval or AI-REPAIR closure. |

**Explicitly not authorised now:** Stage 1 or later; any sample construction/data collection; any paid model call or network call; any protected acceptance access; any change to the Phase 5.20B or Scenario B artifacts, code, tests, demo, workspace, provisioning or executor; any commit. This deliverable is docs-only and must remain uncommitted unless the owner separately authorises a commit.

---

## 11. Risks, limitations and threats to validity

| Risk | Effect | Mitigation in this protocol | Residual limitation |
|---|---|---|---|
| Contamination from prior dev/test or Scenario B | Inflated performance; leakage of tuned cases | New disjoint synthetic bundles; no reuse of the 240 benchmark, earlier dev split or Scenario B; fresh acceptance sample; declare prior exposure | Authors and models have prior exposure; synthetic data is not real contracts |
| Prompt sensitivity | Results depend on wording | One frozen prompt version; same prompts across modes/arms; no per-example prompting; prompts hashed; no post hoc tuning | No prompt-robustness study in this budget |
| Judge/critic bias | Critic may favour verifier output or self-preference | Critic schema fixed; gold labels independent; D deterministic checks; report critic output and corrections; consider independent critic model in a future bundle | Critic and verifier often share a model family; independence is partial |
| Non-independence | CIs too narrow | One example per independent bundle; example-cluster bootstrap; repeated measures retained; pairing; GLMM sensitivity; no pooling across experiments | Bundle generation cannot eliminate shared templates |
| Sample representativeness | Balanced synthetic sample may not reflect production prevalence | Macro-F1 reported with per-class counts; state design-weighted denominator; no prevalence claims; fresh acceptance sample and separate protocol | No real customer data; external validity limited |
| Power / rare events | Wide CIs; false-supported rare-event claims overconfident | Base n=72, high n=90; Wilson/exact intervals; report false-supported counts; n=90 supports zero-event 95% upper bound ≤4%; expansion rule | Base cannot make that upper-bound claim; no guarantee of detecting small effects |
| Multiple comparisons | False discoveries | Two primary tests Holm-adjusted; secondary families Holm; all else exploratory; no data-dependent hypotheses | Pilot gates remain point-estimate screens |
| Budget exhaustion / cap binding | Agentic mode could lose quality or fail | Pre-call governor, finalisation reserve, per-example cap, retry accounting, technical-failure reporting, high-scenario cap disclosed | Cap can truncate agentic search; high scenario is conservative and not guaranteed |
| Agentic variance | Unstable quality/latency | Frozen planner/tool policy, max 2 turns/4 calls/8 chunks, fixed temperature, 3 repetitions, randomisation, token/latency logs | Agentic planning remains stochastic and provider-dependent |
| Label noise / disputes | Attenuated or biased metrics | Two blinded annotators, third adjudicator, warning review, κ gate, dispute log, no automatic gold changes | Hard classes (`REQUIRES_REVIEW`, `NOT_FOUND`) may remain hard; κ can fail |
| Human adjudication effort / COI | Fatigue, bias, conflicts | Roles and recusal; blinded annotation; third adjudicator; declare COI; audit trail | Human judgement is irreducibly subjective |
| Reproducibility and provider drift | Different results on rerun | Hash all versions, prompts, data, index, seeds; pinned model ids; run registry; provider response ids; price book | Closed models can change/deprecate; no guarantee of bit-identical outputs |
| Token-accounting leakage | Understated cost, unfair budget | All calls/components/retries counted; no hidden calls; actual provider usage recorded; governor enforced in code | Tool outputs consumed in later calls can be hard to attribute exactly; conservative margin used |
| Protected-sample leakage | Loss of independent confirmation | Separate sealed store, two-person access, no development path, no export, incident stop | Cannot fully eliminate human error; access logging and review required |
| Shared D arm double use | Dependence between the two experiments | Same D runs used for both; cluster bootstrap preserves dependence; Holm across two primary tests; no pooling | D serves two questions; interpret with care |
| One critic pass only | Misses value of re-diagnosis after correction | Explicit design choice; same critic findings reused; stop rules; no claim that iterative diagnosis was tested | Understates a two-critic design; separate future experiment |
| Safety metric gate on rare events | Zero observed errors ≠ zero population risk | Exact counts, 95% upper bounds, high scenario, acceptance sample sizing later | Finite samples cannot prove zero risk |
| No real-customer/human data | Limited ecological validity | Synthetic-only; report limitation; acceptance decision separate | Product representation of real SOWs remains an open question |
| Scenario B knowledge | Authors may unconsciously tailor prompts/sample | Exclude Scenario B from sample; freeze before acceptance; independent adjudication; declare exposure | Not eliminable; report as limitation |

---

## 12. Open owner decisions

| # | Decision | Options / what the owner must state |
|---|---|---|
| 1 | **Budget envelope** | Accept one planning envelope (T low USD 14.76 / T base USD 22.82 / T high USD 37.19 / L base USD 10.19 / L low USD 6.59) and state whether to increase the USD 24 project budget, reallocate from the remaining USD 8.813033, or reduce scope. Research cannot use the separate USD 3.00 Phase 5.20B cap. No spend is authorised now. |
| 2 | **Model choices** | Pick Bundle T or L (or another fixed bundle), critic/corrector/planner models, verifier model, embedding provider (local hash recommended), and confirm temperature 0.1 and the shared structured critic schema. Changing models changes quality and cost. |
| 3 | **Data source and sample** | Confirm synthetic-only, new 72-bundle development sample, one example per independent bundle, six-class balance; decide whether the previously opened 60-case split is excluded (recommended) and whether a licensed external corpus is ever in scope. No data collection is authorised now. |
| 4 | **Protected acceptance governance** | Name the custodian, access/two-person rule, fresh sealed sample construction and size, unsealing conditions and who may see labels. The existing opened acceptance split is not a fresh confirmation sample. No access is authorised now. |
| 5 | **Launch and primary contrasts** | Separately authorise Stage 1 (freeze/sample build) and Stage 3 (paid pilot); confirm primary contrasts (AGENTIC − FLAT; D − A), A as the critic-free verifier-only baseline, D's shared structured critic schema with change-level deterministic verification (not an exclusive D critic prompt), proposed guardrails (κ ≥ 0.70, technical failures ≤5%, corrupted-correct ≤5%) and the expansion cap; confirm that no launch, acceptance or AI-REPAIR closure is implied now. |

---

## 13. References and reproducibility inputs

- Owner decision attachment, `SOWSprint_PR455_Decision_RU.md`, section 4 (written protocol/budget only; no research launch, spend or protected-sample access; independent verifier FAIL 0.643; #311 open).
- [phase5.20a1-report.md](phase5.20a1-report.md): USD 15.186967 spent, USD 8.813033 remaining, USD 24.00 project budget; USD 3.00 provisional Phase 5.20B cap; no paid calls.
- [phase5.16-report.md](phase5.16-report.md), [phase5.17-report.md](phase5.17-report.md): prior deterministic audit findings and reproducibility experiments, cited as context only; those documents and findings are not used as verifier development examples.
- [phase5.19-report.md](phase5.19-report.md): prior whole-SOW Critic call token use and price context; independent of the claim-level budget here.
- [acceptance-reviewer-assistance.md](../acceptance-reviewer-assistance.md): opened independent acceptance result, five-class Macro-F1 0.643; the 60-case test split is not reusable as a fresh sample.
- [verifier-failure-analysis.md](../verifier-failure-analysis.md): false-supported definition and verifier failure context.
- [experiments-a-d.md](../experiments-a-d.md), [experiment-assessors.md](../experiment-assessors.md): prior development findings used only as context; those development splits are not reused.
- [golden.py](../../src/sowsprint/eval/golden.py): six-class label model, family-level split and prior 240-case benchmark; no cases reused.
- [stats.py](../../src/sowsprint/eval/stats.py): Wilson intervals and Macro-F1 conventions.
- [presentation.py](../../src/sowsprint/rag/presentation.py): six-class internal to five-class public mapping, including Manual Review.
- [verification.py](../../src/sowsprint/rag/verification.py): false-supported rationale and deterministic verification context.
- [chunking.py](../../src/sowsprint/rag/chunking.py), [rerank.py](../../src/sowsprint/rag/rerank.py), [config.py](../../src/sowsprint/config.py): frozen retrieval/chunking defaults.
- [pricing.py](../../src/sowsprint/telemetry/pricing.py): model and embedding price book used in the companion JSON.

## 14. Version and change control

| Version | Date | Status | Change |
|---|---|---|---|
| 1.0-draft | 2027-01-01 | DRAFT, not approved, not preregistered | Initial written protocol and budget; no experiment, paid call, data access or commit. |

Any approved change to the design, budget, model, data source or primary contrasts creates a new version and invalidates prior preregistration. The companion budget JSON is a planning artifact and carries no authority to spend.
