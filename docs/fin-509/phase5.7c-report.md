# Phase 5.7C — Revision 4 evaluation and evidence report

Run `run-0627ffc6a2ac` · working **Revision 1** · candidate **Revision 4 (rejected)** · all activity in this report is
deterministic reprocessing of saved data. No live model, embedding, network, Jira, Notion, publication or
provisioning call was made. Revisions 1–4 and all nine stored clarification answers were left unchanged.

The headline issue is a semantic one: Revision 4 was saved with `audit_status = PASS` even though seven findings
remained. Phase 5.8A separates execution from document quality, so the same saved audit now maps to
**execution PASS / document quality FAIL**. Phase 5.8B then shows that four of the seven findings are mandatory
topics that must not be downgraded by category, which changes the diagnostic Candidate Acceptance result.

## 1. Revision 1–4 comparison

| Revision | Row status | Audit status (as saved) | Correct Phase 5.8A mapping | Findings | Grounding | Score | Additional cost | Working? |
|---|---|---|---|---|---|---|---|---|
| 1 | `audited` | legacy `passed=false`, **degraded=true**; labelled FAIL by the legacy display | execution **ERROR**, document quality **UNVERIFIED** (saved audit is flagged degraded); 8 findings | 8 | 0.6316 | 0.20 (judge raw 0.48) | $1.997427 (initial run) | **yes** |
| 2 | `rejected` — a protected term was not preserved | legacy `passed=false`, FAIL | execution **PASS**, document quality **FAIL** (9 active findings) | 9 | 0.7895 | 0.50 (judge raw 0.53) | $2.025243 (Phase 5.5B) | no |
| 3 | `rejected` — no complete fresh audit | no persisted report; Critic ran but the report was incomplete, with no recoverable score | execution **INCOMPLETE**, document quality **UNVERIFIED** | 0 saved (critic observation: blocking 3 → 0 after calibration) | critic observation 0.6316 | not recoverable | $0.862066 (Phase 5.6B) | no |
| 4 | `rejected` — historical reason "the audit passed but still reports findings" | saved **PASS** with 7 findings; raw judge passed=false, score 0.58, one High | execution **PASS**, document quality **FAIL**; under 5.8B score 0.0, four blocking findings | 7 | 0.7895 (measured; judge estimate 1.0) | saved 0.7895; 5.8B derived **0.0** | $0.860632 (Phase 5.7B) | no |

- Revision 1's saved audit is marked `degraded=true` with the reason that the retrieved evidence contains no EU AI
  Act or German works-council source. Under the Phase 5.8A execution model that is **ERROR**, not a positive
  execution; the working document is still the baseline revision but it is not approved.
- Revision 3's Critic call completed, but its report did not satisfy completeness and was not persisted. It never
  became a valid fresh audit. The Phase 5.6B report's critic observation is not a substitute for a persisted report.
- Revision 4's `passed=true` / `audit_status=PASS` was the Phase 5.7 behaviour that Phase 5.8A corrects. It was
  **not** a document-quality pass once any finding remained.
- Costs are the cost of the phase that produced the candidate. The base run cost for Revision 1 is stated separately
  from the cumulative continuation budgets; see §9.

## 2. Customer decision matrix (eight decisions + the Clause 4 clarification)

All nine answers are stored verbatim in `data/clarifications.db`; the first eight are exported in
`phase5.5/5.6/5.7-customer-answers.json` and the confirming answer in `phase5.8-customer-answers.json`.
"Implemented" below means the answer is reflected in the Revision 4 document; the candidate as a whole is still
**rejected**.

| # | Question id | Clauses | Basis (stored decision) | Where implemented in Revision 4 | Verification status |
|---|---|---|---|---|---|
| 1 | `clar-2f49050f177f1b51` | 20, 23 | Payment of the pro-rata fee for completed stories meeting their Acceptance Criteria is full payment for Clause 20 purposes; the 15-Business-Day convenience notice and pro-rata methodology stay unchanged. | Clauses 20, 23; `intellectual_property` and `termination` summaries. | Reflected; parent finding at 20 removed per tracking. Candidate rejected overall. |
| 2 | `clar-323b50ff0748e6ea` | 6 | Acceptance is assessed per milestone against agreed criteria and required deliverables; testing, pilot deployment or business use is not acceptance. | Clause 6; `acceptance_process`; payment triggers 0–4 (with `clar-ad69...`). | Reflected; parent finding at 6 removed. Candidate rejected overall. |
| 3 | `clar-9bbfd39d702b5748` | 2, 13, 14; Schedule 2 | Retain both requirements with separate purposes/access controls: aggregate-only in ordinary outputs; restricted GDPR workflow for data-subject access. | Clauses 2, 13, 14. Schedule 2 was authorised but is **unchanged** in Revision 4. | Parent finding at 2, 13, 14 removed; Schedule 2 not changed. Candidate rejected overall. |
| 4 | `clar-afed73dfe80e95a5` | 19 | Confidential Information is defined by its nature and circumstances, whether or not marked, with stated exclusions. | Clause 19. | Parent finding at 19 removed. Candidate rejected overall. |
| 5 | `clar-ad69c1e5bea8c09c` | 3, 6, `payment_schedule` | Completion and acceptance are separate; satisfaction of material criteria and mandatory deliverables is a prerequisite for acceptance and deemed acceptance; payment triggers follow acceptance. | Clauses 3, 6; `acceptance_process`; all six trigger texts (M1–M5 under this answer; the Clause 4 trigger under `clar-cc97...`). | Parent findings at 3 and 6 removed; payment amounts/percentages/order unchanged. Candidate rejected overall. |
| 6 | `clar-80d62c766a0c9674` | 2 and 3 | Fixed price of EUR 120,000 covers the complete Blueprint scope, M1–M5, training, documentation and handover; Change Orders only for genuinely extra/changed scope. | Clauses 2, 3. | Reflected; parent finding at 3 removed; no price/percentage changed. Candidate rejected overall. |
| 7 | `clar-cc97f81c4a5bbb0d` | 4 | Keep the 20th-Business-Day long-stop and five-Business-Day report window; classify unavailable metrics by cause and apply the agreed payment rules. | Clause 4; payment trigger 5 (`payment_schedule[5].trigger`). | Reflected, but finding 4 (adoption/unavailable metrics) **persists**. Candidate rejected overall. |
| 8 | `clar-cfe3a5c23ef78b56` | 20 | Exclusive, worldwide rights of use for bespoke deliverables, full duration, no additional licence fees beyond the contract price. | Clause 20; `intellectual_property` summary. | Parent finding at 20 removed. Candidate rejected overall. |
| 9 | `clar-0ebadc4b9000ef47` (Clause 4 clarification) | 4 | Confirms and applies `clar-cc97f81c4a5bbb0d` to all unavailable or unmeasurable success metrics, including adoption, whether or not `close_completed_at` was recorded; keeps the EUR 6,000 payment and all cause-based payment rules. | Stored verbatim and exported; **not applied to Revision 4** (no revision was created after this answer). | Finding 4 remains on Revision 4. The clarification is present for a future revision; candidate still rejected. |

The Phase 5.7 plan permitted stored-answer changes to clauses **2, 3, 4, 6, 13, 14, 19, 20, 23**, the three
structured fields and payment-trigger text. It did not authorise clause 10, clause 15 or clause 22 for text edits
(citation-only edits to 15/18 were separately permitted). That explains the pattern of remaining findings in §3.

## 3. The seven findings remaining on Revision 4

Severity shown is the **saved** Revision 4 severity and, for comparison, the corrected Phase 5.8B severity.

| # | Saved severity | Initial severity (5.8B) | Category | Location | Description |
|---|---|---|---|---|---|
| F-1 | medium | **high** | `compliance_gap` | 15 | The high-risk deployment gate requires closure only of Customer-assigned gaps. It could permit production use while Vendor-assigned gaps necessary for lawful deployment remain open. |
| F-2 | medium | **high** | `compliance_gap` | 10 | The return-or-delete provision does not require deletion of existing copies when the Customer chooses return, allowing retained copies to remain after processing ends. |
| F-3 | medium | **high** | `compliance_gap` | 10 and Schedule 3 | The interim processing terms refer to a sub-processor list in a later DPA but do not identify authorised sub-processors for earlier sandbox processing or expressly require equivalent data-protection obligations to be imposed on them. |
| F-4 | medium | medium | `commercial_risk` | 4 | The long-stop applies only when `close_completed_at` has not been recorded. If the close is completed but adoption measurement is unavailable, the required report and its EUR 6,000 payment have no equivalent long-stop mechanism. |
| F-5 | medium | **high** | `scope_drift` | 22 and Schedule 5 | The draft states fixed liability caps as operative terms, while REL-5 requires an unconfirmed cap to be shown as 'TO BE CONFIRMED BY CLIENT' and the pack marked for qualified-counsel review. |
| F-6 | low | low | `unsupported_claim` | 14 | The procedure refers to a one-month data-subject response deadline, but the clause does not cite the available evidence addressing that deadline and its possible extension. |
| F-7 | low | low | `ambiguity` | Compliance notes: EU AI Act flag | The notes say Clause 15 has no citation and that no AI Act passage was retrieved, although Clause 15 cites an existing AI Act evidence item. That item is relevant but does not cover every topic listed in the note. |

The saved audit called this a PASS; under the Phase 5.8A rule that a complete audit with active findings is a
document-quality FAIL, these seven findings make Revision 4 a **document-quality FAIL** while its audit
**execution remains PASS**.

## 4. Classification against Revision 1

Tracking used the Phase 4 conservative matcher (`use_tracking=True`). The current findings classify as:

| Current Revision 4 finding | Outcome vs Revision 1 | Detail |
|---|---|---|
| 15 | **Persisting** | Matches parent finding 15 (similarity 0.55). It was already high once the 5.8B rule is applied to the parent too. |
| 10 (return/deletion) | **New** | The parent audit did not report the retention-of-copies defect; it is a new finding, and a new blocker under 5.8B. |
| 10 and Schedule 3 | **Persisting / uncertain** | The matcher returns `Uncertain` but links it to parent finding `10; Schedule 3`; the acceptance computation counts it as persisting. |
| 4 | **New / requires clarification** | It is new relative to Revision 1 and the tracker marks it as needing customer data. The stored answer `clar-0ebadc4b9000ef47` now covers it for a future revision. |
| 22 and Schedule 5 | **New** | It is a new key relative to Revision 1; the underlying REL-5 requirement is discussed below. |
| 14 | **New** | The one-month-deadline citation was not a parent finding. |
| Compliance notes: EU AI Act flag | **New** | The note contradiction was not a parent finding. |

Parent Revision 1 findings not present in Revision 4 are **Resolved** by tracking:

- Clause 3 (story vs M3/M5 acceptance criteria);
- Clause 6 (acceptance via business use);
- Clauses 2, 13, 14 + Schedule 2 (employee identification vs access export);
- Clause 20 (German-law IP assignment/licence);
- Clauses 14, 15 + REL-5 (approval/sign-off records and the REL-5 placeholder);
- Clause 19 (undefined Confidential Information).

So the tracker produces **6 resolved, 2 persisting (15; 10/Schedule 3) and 5 new** current findings. It emits no
literal `Partially resolved` outcome for this pair. The requirement that REL-5 appears in both resolved and persisting
is real at requirement level, not in the tracker's one-to-one statuses:

- The old combined parent finding `14, 15; REL-5` is marked **Resolved** because its exact wording is gone and the
  approval/sign-off element is no longer reported. The Phase 5.7 plan had authorised the parent finding at
  `14, 15; REL-5` only for **clause 14** (clause 15 was forbidden), so the liability-cap portion was never a
  permitted target.
- The candidate finding at `22 and Schedule 5` still says REL-5 requires "TO BE CONFIRMED BY CLIENT"; the tracker
  calls it **New** because the location and wording changed. At requirement level the REL-5 liability-cap defect
  **persists**. Thus the REL-5 requirement is **partially resolved**: approval element resolved, unconfirmed-cap
  element persisting. See `phase5.8d-reprocessed-rev4.json` → `rel5_tracking`.

## 5. Raw Critic verdict, calibration and final programmatic verdict

These are kept as separate layers; they are not one verdict.

| Layer | Passed | Score | Blocking | Findings | Grounding | Comment |
|---|---|---|---|---|---|---|
| Raw Critic response | false | 0.58 | 1 (the High at 15.6) | 7 | judge estimate 1.0 | Saved before normalization/calibration. |
| Historical Phase 5.7 calibration | true | 0.7895 | 0 | 7 | measured 0.7895 | The single High at 15.6 was capped to medium because `compliance_gap` was treated as advisory; the score was then recomputed from findings. |
| Saved Phase 5.7 programmatic record | true (`audit_status=PASS`) | 0.7895 | 0 | 7 | 0.7895 | This is the historical PASS that Phase 5.8A makes impossible with findings. |
| Phase 5.8A only (historical severities kept) | false | 0.7895 | 0 | 7 | 0.7895 | Execution PASS, document quality FAIL. Candidate Acceptance would be **accepted** (6 defects removed; no new blocker) because the old "passed with findings" rejection is removed. |
| Phase 5.8A + 5.8B (mandatory rules) | false | **0.0** | 4 | 7 | 0.7895 | Execution PASS, document quality FAIL. Candidate Acceptance **rejected** because two findings are new blockers. |

Location normalization (saved, no severity impact): `15.6 → 15`, `10.2(g) → 10`,
`10.1, 10.3 and Schedule 3 → 10 and Schedule 3`, `4.3–4.6 → 4`, `14.2(d) → 14`. Five findings moved.

### Severity changes and justification

| Raw location → normalized | Category | Raw | Historical 5.7 | Corrected 5.8B | Justification |
|---|---|---|---|---|---|
| 15.6 → 15 | compliance_gap | high | **medium** | **high (retained)** | 5.7 applied the advisory cap to every `compliance_gap`. 5.8B identifies this as mandatory high-risk AI production gating; the cap must not apply. |
| 10.2(g) → 10 | compliance_gap | medium | medium | **high (escalated)** | Mandatory return/deletion of stored personal-data copies; a retained copy defeats the obligation. |
| 10.1, 10.3 and Schedule 3 | compliance_gap | medium | medium | **high (escalated)** | Mandatory sub-processor data-processing obligations; the initial list and Article 28(4) flow-down cannot be presumed. |
| 4.3–4.6 → 4 | commercial_risk | medium | medium | medium (retained) | Blocking category, but not one of the four mandatory topics; the model's medium label remains. |
| 22 and Schedule 5 | scope_drift | medium | medium | **high (escalated)** | Mandatory unconfirmed commercial liability limits presented as agreed. |
| 14.2(d) → 14 | unsupported_claim | low | low | low (retained) | Advisory category already below the ceiling; not a mandatory topic. |
| Compliance notes: EU AI Act flag | ambiguity | low | low | low (retained) | Advisory category already below the ceiling; not a mandatory topic. |

The historical calibration changed only the 15.6 finding (high → medium). The corrected calibration changes three
findings upward to high (10 return/deletion, 10 + Schedule 3, 22 + Schedule 5), retains the high-risk gate at high,
and leaves the other three at their raw severities. Each correction is recorded in
`phase5.8d-reprocessed-rev4.json` with the rule id and rationale.

## 6. Commercial-integrity checks

The saved Phase 5.7 validation passed (`ok=true`), with **20 permitted changes and 0 unauthorised changes**.

| Check | Result |
|---|---|
| Price / `total_value_usd` | Intact. The field is `null` in both saved documents, so the check is an equality check; no amount was introduced or removed. |
| Currency | Intact (same value/absence in both documents). |
| Payment schedule structure | Six items; names, order, percentages, amounts and all fields other than `trigger` are unchanged. All six `trigger` texts changed, each tied to an authorised answer. |
| Milestone amounts | EUR 18,000 / 24,000 / 30,000 / 18,000 / 24,000 / 6,000 amounts and 15/20/25/15/20/5 percentages unchanged. |
| Pro-rata methodology | Intact. Clause 23's story-point basis, Acceptance-Criteria condition, denominator and milestone-fee multiplication are preserved. |
| 15-Business-Day convenience notice | Preserved. |
| Locked clauses | None locked in Revision 1; locked status N/A. |
| Protected clauses | Clauses 1, 15 and 22 had no text change. Clause 15 and 18 had citation-only additions. Clause 22's liability limits were untouched. |
| Structured fields | `acceptance_process`, `intellectual_property` and `termination` changed only under the Clause 6/20/23 answers. |
| Schedules | No schedule changed. Schedule 2 was authorised but left unchanged; no price/payment schedule was touched. |
| Commercial contradictions | None detected by the validation. |

Clauses that changed in Revision 4: **2, 3, 4, 6, 13, 14, 19, 20, 23** (text), plus citation-only changes to
**15 and 18**. Reasons, by clause, are in §9. The Phase 5.7 plan authorised the parent findings at 3; 6; 2/13/14; 20; `14, 15; REL-5` (clause 14 only); and 19.
The parent findings at **10 + Schedule 3** and **15** were not authorised; that is why clause 10 and clause 15
remained unresolved. The plan's exclusion of clause 15 also meant the REL-5 liability element could not be addressed
in the same pass.

## 7. Citation repair

| Stage | Grounding | Ungrounded clauses | Evidence blocks | Citations |
|---|---|---|---|---|
| Before repair | 0.6316 | 4, 5, 6, 15, 16, 18, 21 | 12 | 23 |
| After repair | 0.7895 | 4, 5, 16, 21 | 25 | 27 |

Accepted citations (3; rejected 0):

| Clause | Added source id(s) | Source relevance / verification |
|---|---|---|
| 6 | `fd9b26a56d42` | Acceptance testing, deemed acceptance and warranty periods passage (Development Agreement cl. 5, adapted, per the saved retrieval set). The citation validator requires a retrieved id plus substantive content overlap; both held. |
| 15 | `259c8c06b6f5` | EU AI Act passage; later saved audit notes identify it as covering Article 25 provider obligations and the Article 6(3) derogation. The audit itself accepted the clause as citing an existing AI Act item. |
| 18 | `884cdc7eefd9`, `352286f16377` | `884cdc7eefd9` is the service-levels/measurement/service-credits passage (SLA cl. 7). The saved report does not preserve the standalone text of `352286f16377`; it records only that the same validator accepted it for clause 18. |

Rejected citations: **0**. The repair did not add the one-month deadline source `44eac8566c68` to clause 14;
the finding at 14 remains and the Phase 5.8C plan targets that citation separately. The saved run report preserves the
source ids and acceptance decision, but not the full evidence block for every added source; no source text has been
invented here.

## 8. PDFs

- **Current working revision:** `phase5.7c-working-revision-1.pdf` (Revision 1). Its status marker is
  `CURRENT WORKING REVISION — Revision 1 — NOT APPROVED; NOT PUBLISHED · Audit: UNVERIFIED (legacy audit flagged
  degraded; execution ERROR) · Document quality: UNVERIFIED · Working revision remains Revision 1`.
  The pre-existing `phase5.5-working-revision-1.pdf` was left unchanged as a historical artefact.
- **Revision 4 candidate:** `phase5.7c-revision-4-rejected-candidate.pdf`, rendered with
  `render_sow_pdf(..., status_note=...)` and marked exactly
  `REJECTED CANDIDATE — NOT APPROVED — NOT FOR PUBLICATION · Revision 4 · Audit execution: PASS · Document quality:
  FAIL · Candidate acceptance: REJECTED · Working revision remains Revision 1`.
- The machine-readable derived report is `phase5.8d-reprocessed-rev4.json` (summarised in §10).

## 9. Actual costs and full Revision 1 → Revision 4 diff

### Costs (no live calls in this phase)

| Phase / revision | LLM calls | LLM cost | Embedding cost | Total additional | Cap / remaining |
|---|---|---|---|---|---|
| Initial run (Revision 1) | 6 (recorded run) | included | included | $1.997427 run-recorded | — |
| Phase 5.5B (Revision 2) | — | — | — | $2.025243 | $4.00 cap; $1.974757 remaining in that phase |
| Phase 5.6B (Revision 3) | 3 | $0.860924 | $0.001142 | $0.862066 | $1.97 cap; $1.107934 remaining |
| Phase 5.7B (Revision 4) | 3 | $0.859490 | $0.001142 | **$0.860632** | $2.00 cap; **$1.139368** remaining |

Phase 5.7B breakdown by node/model/schema:

| Node / model / schema | Calls | Prompt tokens | Completion tokens | Cost |
|---|---|---|---|---|
| Legal — `claude-opus-5-5` (anthropic) — RepairProposal | 1 | 36,283 | 22,360 | $0.592332 |
| Legal — `claude-opus-5-5` (anthropic) — CitationProposal | 1 | 43,103 | 2,292 | $0.218252 |
| Critic — `gpt-6.1-terra` (openai) — CritiqueReport | 1 | 36,196 | 2,542 | $0.048906 |
| **LLM total** | **3** | **115,582** | **27,194** | **$0.859490** |
| Embeddings — `text-embedding-3-small` | 12 | — | 57,086 total tokens | $0.001142 |
| **Additional total** | | | | **$0.860632** |

Remaining additional budget at the end of Phase 5.7B: **$1.139368** of the $2.00 cap. The base run's recorded cost
remains $1.997427; Phase 5.7C itself spent $0.

### Full text diff, Revision 1 → Revision 4

Text-changed clauses and why they were permitted:

| Clause | Change | Permitted by |
|---|---|---|
| 2 | Employee-identification prohibition narrowed to a restricted GDPR access workflow; scope defined as high-level summary with Blueprint prevailing; Change Orders limited to genuinely extra/changed work; fixed-price coverage. | `clar-9bb...` (2/13/14), `clar-80d...` (2/3); parent finding 2/13/14. |
| 3 | Completion separated from acceptance; acceptance criteria preserved beyond measurement targets; scope/price coverage. | `clar-ad69...`, `clar-80d...`; parent finding 3. |
| 4 | Long-stop restated at the 20th Business Day; report and cause-based payment rules; payment basis. | `clar-cc97...`; trigger 5. |
| 6 | Per-milestone acceptance, mandatory deliverables/material criteria, business use no longer acceptance of the whole milestone; acceptance process. | `clar-323...`, `clar-ad69...`; parent finding 6. |
| 13 | Employee-data prohibition exception and restricted workflow; aggregate reporting. | `clar-9bb...`; parent finding 2/13/14. |
| 14 | Access/erasure procedure alignment; formal DPO approval recorded; one-month deadline text remains uncited. | `clar-9bb...`; parent findings 2/13/14 and `14, 15; REL-5` (clause 14 only). |
| 19 | Confidential Information definition and exclusions. | `clar-afed...`; parent finding 19. |
| 20 | Foreground IP rights; pro-rata termination rights and source/technical materials; background/third-party/OSS and statutory rights. | `clar-cfe3...`, `clar-2f...`; parent finding 20. |
| 23 | Pro-rata payment and Clause 20 rights consequences; pro-rata method and notice unchanged. | `clar-2f...`. |

Other changes:

- **Citation-only:** clause 15 gained `259c8c06b6f5`; clause 18 gained `884cdc7eefd9` and `352286f16377`. Clause 6's
  citation `fd9b26a56d42` was added together with its text change.
- **Structured fields:** `acceptance_process`, `intellectual_property`, `termination` changed.
- **Payment schedule:** all six trigger texts changed; amounts, percentages, names, order and count unchanged.
- **Retrieved evidence ids:** 12 → 25. This is the citation-repair retrieval set, not a commercial change.
- **Unchanged text:** clauses 1, 5, 7, 8, 9, 10, 11, 12, 15, 16, 17, 18, 21, 22, 24 (15 and 18 have the
  citation-only changes noted above); all schedules; `compliance_notes`; total contract value and currency fields.
- The seven findings in §3 are exactly the ones not permitted by the Phase 5.7 plan, plus the REL-5 element that
  the plan could only route to clause 14 (not clause 15) and the later clarification's Clause 4 refinement.

## 10. Phase 5.8D deterministic reprocessing — included result

The saved Revision 4 Critic result was reprocessed deterministically (no live calls) under Phase 5.8A/B. The
machine-readable result is `docs/fin-509/phase5.8d-reprocessed-rev4.json`.

| Field | Derived result |
|---|---|
| Rules | `5.8D-1` (audit rules 5.8A, severity rules 5.8B, rules version recorded in the JSON) |
| Audit execution | **PASS** (all mandatory deterministic checks completed) |
| Document quality | **FAIL** (7 active findings; score 0.0 under 5.8B) |
| Candidate Acceptance (5.8A only) | accepted — 6 defects removed, no new blocker |
| Candidate Acceptance (5.8A + 5.8B) | **REJECTED** — two findings become new mandatory blockers |
| Human approval | NOT_REQUESTED |
| Publication eligibility | NOT_ELIGIBLE |
| Material regression | not detected (commercial validation and consistency checks passed) |
| New blockers under 5.8B | `10.2(g)` return/deletion; `22 and Schedule 5` unconfirmed liability limits |
| REL-5 | partially resolved: old combined finding marked resolved, unconfirmed-cap requirement persists at 22/Schedule 5 |
| Remaining findings classified | F-1/F-2/F-5/F-6/F-7 deterministically fixable (F-5 still needs human confirmation of the caps); F-3 needs a human decision on names/authorities (LLM drafting follows); F-4 needs an LLM to apply the Clause 4 answer |

**Decision for #324.** Under the fully corrected rules (5.8A + 5.8B) **corrected Revision 4 cannot seed the next
working-revision candidate**: it is rejected because two new mandatory blockers appear, even though six defects were
removed and there is no material regression. The single-5.8A diagnostic would accept it, which shows that the change
in outcome is caused by the mandatory severity calibration, not by a hidden commercial change. Neither result
authorises promotion: Revision 4 remains rejected, the working revision remains Revision 1, and the Phase 5.8C plan
is prepared for a future revision based on the working revision. Fixing the two new blockers (and the REL-5
requirement-level item) is a prerequisite for any next #324 evaluation.
