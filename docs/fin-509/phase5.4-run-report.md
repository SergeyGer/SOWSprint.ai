# Phase 5.4 — single conditional full live run: report and root-cause analysis

Run: `run-0627ffc6a2ac` · brief `demo/default_brief.md` · commit `81ecdb4` · **one live run only** (the authorised
single run), dry-run integrations, **0 external writes**, no approval or publication requested. The run ended
`awaiting_approval` with **audit FAILED (8 findings, 2 high)** and **4 open clarification questions**. On the
owner's instruction the run stopped before any automatic repair because the audit raised decisions that need the
customer; no answer was invented. AI-REPAIR-01 remains open; #311 open; Film V3/publication/provisioning blocked;
verifier FAIL 0.643 unchanged.

## 1. Configuration and actual provenance

| Parameter | Agreed | Actual |
|---|---|---|
| Triage | Haiku 5.5 | `claude-haiku-5-5` (anthropic), 1 call |
| Architect | Sonnet 5.5 | `claude-sonnet-5-5` (anthropic), 1 call |
| Legal | Opus 5.5 | `claude-opus-5-5` (anthropic), 2 calls |
| Tools | Sonnet 5.5 | `claude-sonnet-5-5` (anthropic), 1 call |
| Critic | GPT-6.1-Terra | `gpt-6.1-terra` (openai), 1 call |
| Automatic repairs | up to 3 | **0** (stopped by open clarification questions) |
| Full audits | up to 4 | **1** |
| Budget cap | $6.00 | **$1.997427 spent** |
| Integrations | dry-run | **dry-run confirmed**, 0 integrations, 0 writes |
| Offline/mock nodes | none | **none** (`offline_or_mock_nodes: {}`) |

Calls 6 · prompt tokens 121,808 · completion tokens 108,856 · budget ledger $6.00 · duration ≈ 14.5 min
(15:59→16:14 Europe/Berlin). Remaining budget after this run: **$14.180684** of $24.

## 2. Revision history and audit results

| Revision | Status | Audit | Findings | Grounding | Notes |
|---|---|---|---|---|---|
| 1 (initial draft; the only revision) | audited, awaiting approval | **FAIL**, score 0.2 | 8 (2 high, 6 medium) | 0.6316 (12/19) | candidate acceptance not applicable (no candidate revision); working revision 1 |

No repair candidate, no retry, no citation-repair revision was produced: after the first audit, four findings were
classified as requiring customer input, the critic cleared the automatic repair target and the approval gate blocks
while the questions are open. `clarifications=0` triage rounds (the brief produced no triage clarification).

## 3. Commercial terms changes

No repair or revision changed any commercial term (only the initial draft exists); payment schedule, acceptance
process and clauses are as generated in revision 1 (locked clauses: none → N/A in a Candidate Acceptance check;
no Candidate Acceptance was reached). The initial draft still contains material commercial risks that are now open
questions: clause 6 (business use of one deliverable = acceptance of the whole milestone) and clause 20 (outright
foreground IP assignment under German law), plus clause 19 (undefined "Confidential Information"). No term was
invented from reference documents.

## 4. Questions and answers (Workspace — unanswered)

Open in `ClarificationStore` (`data/clarifications.db`, shown on the Workspace Clarifications page; answers are stored
verbatim and are **not** invented):

1. **Clause 6 — missing commercial/organisational data.** Business use of any one deliverable would constitute
   acceptance of the entire milestone, even if other deliverables fail or have not been supplied. *What acceptance
   rule does the customer require?*
2. **Clauses 2, 13, 14 + Schedule 2 — customer contradiction.** The blanket prohibition on identifying an employee in
   any API response/export conflicts with the required individual data-subject access export. *Which requirement
   should the contract follow?*
3. **Clause 20 — missing commercial/organisational data.** The German-law foreground IP clause relies on outright
   assignment of all IP rights and provides no express licence if copyright does not transfer. *What IP licence is
   the customer prepared to agree?*
4. **Clause 19 — missing mandatory confidentiality definition.** "Confidential Information" is undefined and could
   exclude unmarked commercial, technical or operational information. *What definition and scope does the customer
   require?*

All four block approval/publication; partially answered questions would continue to block. No answer was supplied, so
no new revision or re-audit was performed (the single authorised run is used).

## 5. Findings of audit 1 (no prior revision; removed/new not applicable)

High: clause 6 acceptance via business use (commercial risk); clause 20 German-law IP assignment/licence (commercial
risk). Medium: clause 3 ambiguity (story vs M3/M5 acceptance criteria); clause 10 + Schedule 3 (sub-processor
Article 28 obligations/audit restrictions); clause 15 (production gate only closes Customer-assigned gaps);
clauses 2, 13, 14 + Schedule 2 (employee-identification ban vs access export); clauses 14, 15 + REL-5 (approval/sign-off
records and AI-1); clause 19 (undefined Confidential Information). Grounding 0.6316 is below the unchanged 0.72
threshold; hallucination score 0.0; no unsupported evidence ids were reported.

## 6. Root-cause analysis (failure to pass the audit)

1. **The clarification gate stopped the repair loop before any repair.** Four of the eight findings (the two high
   commercial risks, the employee-data contradiction and the confidentiality definition) were classified as
   human-category (commercial/organisational data or customer contradiction). The Phase 5.1 design clears the
   automatic repair target while such questions are open and blocks approval. This is the intended fail-closed
   behaviour ("do not invent commercial conditions"), but it means the run could not reach a repair/retry or a
   re-audit in its single authorisation without customer answers. That is the primary cause of the non-passing audit.
2. **Initial draft quality and grounding.** The first draft grounded 12/19 clauses (0.6316 < 0.72) and had two high
   findings; because no repair cycle ran, no citation repair was requested and grounding stayed below threshold.
3. **No retry budget was consumed for repairs** (only the Legal call retried internally: the first Opus attempt hit the
   24k-token output limit and was retried with 48k tokens; this was an extra provider call within the run cost, not a
   second audit). The pre-call guard priced each `complete()` request at its configured max_tokens; the provider-side
   truncation escalation to 48k was not separately pre-priced before that internal retry — a gap to close before any
   future live run (the actual total still stayed far under $6.00 at $1.997427).
4. **Not a model/provenance failure:** actual models and providers match the agreed configuration exactly; dry-run
   confirmed; no offline/mock nodes; no external writes; no budget breach.

## 7. Outcome and next steps

* Technical execution of the single authorised run: **completed**; provenance, budget and dry-run constraints met.
* Audit: **FAILED** (unchanged thresholds and critic rules); no accepted candidate; approval/publication not granted.
* Customer decisions required: **the four questions above** — to be answered in the Workspace; the run must not
  proceed on invented answers. A further live run requires a **new owner authorisation** (the single run is used).
* Recommendations before any new authorisation: (a) obtain the four customer answers and continue from the saved
  state; (b) close the provider-truncation pre-call pricing gap; (c) keep the clarification gate as is (do not
  auto-answer commercial questions); (d) do not change thresholds, critic rules or Candidate Acceptance.
