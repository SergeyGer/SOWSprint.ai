# Phase 5.13 report — Scenario B B7–B9, deterministic rule fixes, fresh Revision 3 audit

**Bottom line.** Phase 5.13A recorded the synthetic owner decisions **B7–B9** as commercial record
`5.13A-2`; Phase 5.13B fixed the three Revision 2 false-positive checks and deterministically
assembled **Revision 3**. One authorised fresh full Critic audit (`gpt-6.1-terra`) then found
**one new high/blocking finding**: the pre-existing free-text `intellectual_property` summary still
says intellectual-property infringement is outside the liability cap, while the revised Clause 9,
Clause 14.5 and Schedule 2 put it inside the combined **USD 960,000** aggregate cap. Audit
execution was **PASS**, document quality **FAIL**, Candidate Acceptance **REJECTED**, human
approval **NOT_REQUESTED** and publication **NOT_ELIGIBLE**. Revision 3 is persisted as
**rejected** with full audit lineage. The fresh-audit allowance is exhausted; no repair, Legal
call or second audit was made. The success-only Workspace/Review & Approval/screenshots and final
PDF were therefore not produced; the existing 19-call Jira/Notion plan remains dry-run only. No
approval, publication, provisioning, external write, Jira/Notion/Film call, verifier run or
customer contact occurred.

> **SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.** Nothing here is a
> real contract, signature, payment, legal opinion, publication or human approval.

## 1. Scope and boundaries

- Phase 5.13A = B7–B9 owner decisions; 5.13B = deterministic check audit and Revision 3 candidate;
  5.13C = the one authorised fresh full Critic audit of Revision 3 and its result handling.
- Authorised 5.13C continuation cap: **USD 3.957634** (remaining Phase 5.12 additional cap);
  overall remaining before the call **USD 9.198237** of USD 24.
- One fresh full Critic call (`gpt-6.1-terra`); **zero** Legal calls; **zero** targeted structured
  repair calls; **no** full SOW regeneration.
- Dry-run only; external writes **0**; no commit created.
- Scenario A files, `data/clarifications.db`, and historical Scenario B Revision 1–2
  audit/status records are unchanged; audit-trail entries `0001`/`0002` and store revisions 1/2
  verify unchanged by SHA-256 baseline. **One test-isolation incident is recorded honestly:**
  a full-suite pytest attempt began inserting 13 `pytest-session` runs (and 95 related rows) into
  the protected shared `data/runs.db`. The run was stopped and those rows were removed. The
  Scenario A run row, revisions 1–6 and clarification answers still match the hashes recorded in
  `phase5.12a-artifact-hashes.json`, but the `data/runs.db` file-level SHA changed because SQLite
  reallocated pages; the full suite was not rerun. Other ignored runtime stores outside this phase's
  protected set (for example `data/checkpoints.db`) were not audited.

## 2. Phase 5.13A — synthetic owner decisions B7–B9

The active record is `docs/fin-509/scenario-b/commercial-terms.json` version **5.13A-2**; the prior
`5.12B-1` record and semantic map remain archived byte-for-byte. Decisions were recorded as a
synthetic written variation under Clause 7 in `SYN-COMMERCIAL-VARIATION-01`; no real signature,
approval or legal opinion is represented.

| ID | Decision | Implementation |
|---|---|---|
| **B7** | General aggregate cap **USD 480,000**; one combined increased aggregate cap **USD 960,000** for data-protection, IP and confidentiality breaches; total limited liability ≤ USD 960,000; caps are non-additive (not USD 1,440,000); same damage counted once; fixed amounts independent of payments; exceptions for gross negligence, wilful misconduct, death/personal injury and mandatory law; price/payment schedule unchanged. | Clause 9, Schedule 2, structured `liability` object, `SYN-LIABILITY-CAP-01`, `SYN-COMMERCIAL-VARIATION-01-C1`, semantic claims, consistency checks and negative tests. |
| **B8** | P1 **USD 48,000** standalone mobilisation fee, fully earned only after **both** kick-off held **and** initial Blueprint version recorded; then non-refundable solely due to early termination. Earned includes P1 if earned, fully accepted milestones, pro-rata unfinished milestone, P6 only on Final Acceptance + acceptance-pack transfer, and documented non-refundable third-party costs at actual cost; maximum aggregate earned USD 480,000; no double counting. Final reconciliation tracks earned, invoiced, credited, paid and refunded separately; positive → additional invoice; zero → no invoice; negative → Credit Note; overpayment actually received above earned returned within 30 calendar days after final reconciliation; no carry-forward. | Clause 15, Schedule 2, P1 trigger, structured `termination_reconciliation` object, termination/payment evidence, deterministic calculator and negative tests. |
| **B9** | Retention: delete synthetic test data 90 calendar days after Final Acceptance or 30 calendar days after early termination, whichever applicable period is earlier; archiving only transitional before mandatory deletion; deletion logged. Severity 1: total system unavailability, critical data loss/corruption, or critical function unavailable with no acceptable workaround; initial classification by responsible Service Manager; higher criticality applies in dispute pending agreement; SLA remains 4-hour response / 1 Business Day restoration from incident registration. Precedence: Signature Page → Schedule 2 → substantive SOW clauses → Schedule 1 → fixed Blueprint. 99.0% availability, 30-day hypercare, 90-day warranty, no monetary service credits and the single Final Acceptance start point unchanged. | Clauses 10, 6 and 17, structured `retention`, `service_levels`, `precedence`, `SYN-DPO-01`, `SYN-SLA-HYPERCARE-01`, `SYN-COMMERCIAL-01`, `SYN-COMMERCIAL-VARIATION-01-C3`, semantic claims, checks and negative tests. |

The evidence corpus is **15 synthetic sources / 33 chunks**. The semantic-support matrix is version
`scenario-b-semantic-support-5.13B-1` with **37 material claims**. Details: 
[phase5.13ab-report.md](phase5.13ab-report.md) and
[phase5.13a-owner-decisions.md](phase5.13a-owner-decisions.md).

## 3. Phase 5.13B — deterministic check fix and offline recompute

Three Revision 2 findings were false positives caused by exact-fragment commercial wording checks.
The checks now derive required amounts, categories, periods, rank and polarity from the structured
commercial record and accept equivalent formulations. No check was deleted and no severity lowered.

Offline recompute against the immutable saved Revision 2 (`0002-audit-d08d8040e4a26621`):

| Layer | Historical Rev 2 (rule 5.12B-1) | Rule 5.13B-1 with 5.12B-1 parameters | Rule 5.13B-1 with B7–B9 parameters | Deterministic Rev 3 candidate |
|---|---:|---:|---:|---:|
| Deterministic commercial consistency | 3 findings / 3 blocking | **0 / 0** | **12 / 12** | **0 / 0** |
| Semantic citation support | PASS (32/32) | PASS (32/32) | PASS (37/37) | PASS (37/37) |
| Blueprint / schedule completeness | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Historical Critic findings | 5 | not recomputed | not recomputed | **1 new blocking on audit** |
| Overall verdict | 8 findings / 5 blocking, REJECTED | unchanged history | not a verdict | Revision 3 rejected |

Revision 3 is assembled only from the saved Revision 2, affected clauses **6, 7, 9, 10, 15, 17**
and fields `payment_schedule`, `schedules`, `retrieved_evidence_ids`, `change_control`,
`data_protection`, `termination`, `compliance_notes`, `executive_summary`,
`assumptions_and_dependencies`. It is deterministic and makes no Legal/network call. Candidate
document SHA-256 `f8e1bae4a21483f28a37bc4c334009ade60acf374ca37d4e6b4d230a677e35f7`; artifact
SHA-256 `6ed02ae1d0357ae7cbf5e56f65374d7592610dcc3d1f5591c7992e307cbb4940`; both matched a fresh
deterministic rebuild at preflight.

## 4. Input freeze before the call

Before the paid call, the exact inputs were written to their **own immutable audit-trail row**
`0003-freeze-audit-5180ab6de428e31b` (separate from the audit row, which is `0004`). The freeze
contains the Revision 3 input document, fixed Blueprint, evidence block, rules/template snapshot,
the exact schema-prepared Critic request and the generated input PDF.

| Frozen item | SHA-256 / value |
|---|---|
| Document revision | 3 record, field 2 (parent revision 2) |
| Input document file | `8d3614f013cb2a30b5d24d32c550c9ea8c8db46a4cfbc8b192a91918cb7c1aef` |
| Canonical document | `f8e1bae4a21483f28a37bc4c334009ade60acf374ca37d4e6b4d230a677e35f7` |
| Critic request file | `7e97397caa031bdfcb9210abd7ed689fa97cb5f19d7749450cc21672b2ff7c9b` |
| Prepared prompt (message list) | `e2fd166387c25f52d13425ecc2d07a2700e5906339efd820f1ccac554f4678c4` |
| Input PDF | `1d2493c13fa332bf98b5adc95714bad96df8b390f0bee09dcb9a3020708d2d06` (15 pages, Schedule 1 and 2 present) |
| Snapshot digest | `8c3d66a2e899a772a02a652e4c202813277264168e9f23973b205d5458d39756` |
| Audit id | `audit-5180ab6de428e31b` |

Pre-call worst case was computed from the exact prepared prompt: **32,593** estimated input tokens,
**12,000** maximum output tokens, `gpt-6.1-terra` list price USD 1.00/M input and USD 5.00/M output;
actual-price worst case **USD 0.092593**, shadow-price worst case **USD 0.201483**. It fitted the
remaining continuation cap (USD 3.957634) and overall budget (USD 9.198237). The actual provider
reported 29,104 prompt and 1,947 completion tokens.

## 5. Fresh full Critic audit — result

One real Critic call, no expected verdict or mock passed. The actual request preserved in
`0004-audit-5180ab6de428e31b` matches the frozen request (`critic_request_matches_freeze: true`).

| Layer | Result |
|---|---|
| Raw Critic structured response | `passed: false`, quality **0.70**, grounding **1.0**, hallucination **0.0**, judgment `degraded: false`, attempt 2, 1 finding |
| Severity calibration | Judge findings 1 / blocking 1 → calibrated findings **1** / blocking **1**; severity retained **high**; no contradictions dismissed; modified judge grounding estimate 1.0 → measured **1.0**; final score **0.70** |
| Deterministic checks | Blueprint conformance 0; schedule completeness 0; semantic support 37/37 (0 findings); commercial consistency 0; PDF consistency PASS (15 pages, both schedules) |
| Final document-quality verdict | **FAIL** (`1` active high finding; `passed: false`; final score 0.70) |

**Five independent statuses**

| Status | Value |
|---|---|
| Audit execution | **PASS** |
| Document quality | **FAIL** |
| Candidate Acceptance | **REJECTED** |
| Human approval | **NOT_REQUESTED** |
| Publication eligibility | **NOT_ELIGIBLE** |

Candidate Acceptance: **removed 7** parent defects, **persisting 1**, **new findings 1** and
**new blocking findings 1**; reason `the candidate introduces new blocking findings`. Protected
terms were intact and there was no material regression; the decision failed solely because the new
blocking finding appeared. (The persisting entry is the parent Clause 9 general-cap finding matched
by the tracker to the new liability-summary finding; the fresh audit itself reports only the new
finding below.)

### The remaining finding

- **Severity:** high (blocking), category `commercial_risk`.
- **Location:** `intellectual_property; clauses 9 and 14`.
- **Description:** the structured `intellectual_property` summary says infringement liability sits
  outside the USD 480,000 cap with no separate cap; Clause 9, Clause 14.5 and Schedule 2 instead
  place IP infringement within the combined USD 960,000 aggregate cap. The conflicting summary
  could support an uncapped-infringement argument.
- **Why it survived deterministic Revision 3:** the B7 update changed Clause 9, Clause 14.5,
  Schedule 2 and the structured `liability` object, but the pre-existing free-text liability
  sentence inside the `intellectual_property` field was not in the expected-change set and still
  said “outside the USD 480,000 cap ... no separate cap agreed”. The deterministic commercial
  checks test the structured liability fields and clauses, but did not cross-check this free-text
  summary; semantic support verifies citations, not intra-document consistency. The real Critic
  caught it.
- **Nature:** a drafting/consistency defect, not a new commercial question. B7 already fixes the
  position: IP infringement is within the combined, non-additive USD 960,000 cap. A deterministic
  correction would replace that one sentence; **no Legal call is required** for the correction.
  Any corrected document would, however, require a **new full audit** to establish a fresh verdict,
  and the authorised fresh-audit allowance (1) is now used. The candidate was therefore not
  repaired and no second audit was attempted.

The Critic node also auto-created one clarification request from the finding
(`clar-6f79f88e3d6cff7f`). It was not answered and no customer was contacted. Two further open
clarifications from Revision 2 (`clar-82eaaedfe3a0552c`, `clar-72bf433070f21ce2`) remain open. All
three are derivable from the already-recorded B7–B9 decisions; none is a new commercial question
for the owner to invent an answer to.

## 6. Scenario B revision comparison

| Revision | Kind | Audit execution | Document quality | Candidate Acceptance | Human approval | Publication | Final score (raw) | Grounding | Hallucination | Findings (blocking) | Snapshot / audit id |
|---|---|---|---|---|---|---|---:|---:|---:|---|---|
| 1 | Live generation + real audit | PASS | FAIL | NOT_EVALUATED | NOT_REQUESTED | NOT_ELIGIBLE | 0.00 (0.48) | 1.0 | 0.0 | 12 (8) | `ae1b3d2a…` / `audit-18f09d8a59c1638e` |
| 2 | Targeted repair candidate + real audit | PASS | FAIL | REJECTED | NOT_REQUESTED | NOT_ELIGIBLE | 0.00 (0.52) | 1.0 | 0.0 | 8 (5) | `866feb4d…` / `audit-d08d8040e4a26621` |
| 3 | Deterministic B7–B9 assembly + fresh real audit | PASS | FAIL | REJECTED | NOT_REQUESTED | NOT_ELIGIBLE | **0.70 (0.70)** | **1.0** | **0.0** | **1 (1)** | `8c3d66a2…` / `audit-5180ab6de428e31b` |

Revision 3 is persisted in the private Scenario B store as **rejected**, parent revision **2**
(parent digest `866feb4d04603eeab8eff7896c70f96f83f9a63358fa72e735f559be6ed5b983`, parent audit id
`audit-d08d8040e4a26621`). The run is failed at current version 3. Historical rows 1/2 are
unchanged.

## 7. PDF, Workspace, Review & Approval, screenshots

- **Audited input PDF:** `docs/fin-509/phase5.13c-revision-3-input.pdf` — 15 pages, Schedule 1 and
  Schedule 2 present, full PDF-consistency check PASS.
- **Rejected candidate PDF:** `docs/fin-509/phase5.13c-rejected-candidate.pdf` — same document,
  marked rejected; 15 pages, Schedule 1 and Schedule 2 present, consistency PASS.
- **Final accepted PDF:** not produced. The success-only gate (PASS audit + PASS document quality +
  ACCEPTED candidate) was not met.
- **Workspace package, Review & Approval state/page and screenshots:** not prepared. Phase 5.13C
  authorised them **on success only**; preparing an approval page or pending-approval state for a
  rejected revision would be misleading. No review workflow database, approval, rejection,
  publication or provisioning state was created. No screenshots were captured because no
  success-path Workspace/Review & Approval page exists.
- The rejected revision and its full audit report are available from the store and immutable audit
  trail:
  `data/scenario_b_live/audit-trail/audits/0004-audit-5180ab6de428e31b/`.
- The audit trail verifies as **4 records / 36 files / 0 errors** after the freeze and audit rows.

## 8. Jira / Notion dry-run plan

The fixed TEST ONLY plan remains **1 Jira project, 4 epics, 13 stories, 1 Notion page = 19 planned
calls** (`docs/fin-509/scenario-b/jira-notion-test-plan.json`). No counts changed for Revision 3.
No external call, credential use, object creation or owner approval for test provisioning occurred
and **no success-only Workspace dry-run artifact was produced** because the audit failed. The plan
remains a plan, not an authorisation; if a later accepted revision is established, the plan must be
bound to that revision's snapshot digest and separately authorised.

## 9. Budget

| Item | USD |
|---|---:|
| Approved project budget | 24.000000 |
| Total approved spent before 5.13C | 14.801763 |
| Overall remaining before 5.13C | 9.198237 |
| 5.13C pre-call worst case (actual price / shadow price) | 0.092593 / 0.201483 |
| Actual 5.13C Critic spend (1 call) | **0.038839** |
| Actual Legal / repair / embedding spend | 0.000000 / 0.000000 / 0.000000 |
| 5.13C continuation spent after | 1.081205 (of 5.00 cap) |
| Phase 5.12/5.13 additional cap remaining after | **3.918795** |
| Total approved spent after | **14.840602** |
| Overall remaining after | **9.159398** |

Call detail: `gpt-6.1-terra` / OpenAI, prompt **29,104** tokens, completion **1,947** tokens, cached
**0**, finish reason `stop`, cost **USD 0.038839`. The pre-call session guard was active; only one
paid call occurred. Accounting is in `docs/fin-509/phase5.12b-budget.json` (attempt 3 appended;
attempts 1–2 preserved) and `docs/fin-509/phase5.13c-budget.json` (Phase 5.13C summary). No new
budget cap was created.

## 10. Validation

- Audit trail: **4 records / 36 files / 0 errors**; prior entries `0001`/`0002` unchanged.
- Protected baseline: **108 of 109** protected files match their SHA-256 baseline, including
  Scenario A files, `data/clarifications.db`, historical Scenario B revision artifacts and the
  approved Scenario B inputs. The one mismatch is the file-level SHA of `data/runs.db` after the
  test-suite incident described in section 1. Its Scenario A run row, revisions 1–6 and
  clarification answers match the recorded Phase 5.12A hashes. Historical store revision rows 1/2
  unchanged; budget attempt rows 1–2 unchanged.
- Targeted tests: **95 passed** (Scenario B fixtures/workflow, Phase 5.12B audit-trail/live
  inputs, Phase 5.13A/B owner decisions/rules, and the new Phase 5.13C audit-trail/result tests).
  Ruff is clean on all changed Python files.
- Full suite: attempted and then **stopped** because it writes to the protected shared
  `data/runs.db`; it was not rerun and no tests were weakened. Targeted tests are the validation
  basis for this phase.
- No commit; all changes remain uncommitted.

## 11. Remaining findings, reasons and owner actions

1. **Remaining blocking finding:** the `intellectual_property` structured summary contradicts
   Clause 9/14.5 and Schedule 2. It is deterministically fixable without a Legal call, but any fix
   needs a new fresh full audit; the one authorised audit has been used.
2. **Owner decision needed:** authorise (or decline) a next-stage targeted deterministic correction
   plus **one new fresh full Critic audit** within a new budget authorisation. The current B7–B9
   commercial record already determines the correct IP-cap position; no new commercial term should
   be invented.
3. **Open clarifications:** 3 open requests remain in the Scenario B clarification store (2 historical
   from Revision 2, 1 auto-created from this finding). No customer contact occurred. They are
   derivable from B7–B9 and should be handled only under the next authorisation.
4. **Human approval:** still **NOT_REQUESTED**. No human approval or rejection was recorded.
5. **Publication and provisioning:** still **NOT_ELIGIBLE**; neither was attempted.
6. **Real legal review:** still pending; all confirmations and variations are synthetic fixtures,
   not real legal opinions.
7. **Jira/Notion test-environment creation:** not authorised or performed; 19-call plan remains
   dry-run only.
8. **Film V3:** not called; no readiness claim.
9. **Verifier and Scenario A:** not run or modified. AI-REPAIR-01 remains open.

**Recommendation:** stop here for Phase 5.13C. Do not proceed to Workspace approval, publication,
Jira/Notion or Film stages on Revision 3. On a new authorisation, make the single deterministic
`intellectual_property` summary correction, rebuild the candidate, obtain one fresh full Critic
audit, and only then prepare permission-bound Workspace Review & Approval and screenshots. A real
human approval, real legal review, external creation and any provisioning remain separate later
gates.

## 12. Artifacts

- [Phase 5.13A/B report](phase5.13ab-report.md), [owner decisions](phase5.13a-owner-decisions.md),
  [offline recompute](phase5.13b-rules-recompute.json), [Revision 3 candidate](phase5.13a-revision-3-candidate.json)
- [Phase 5.13C preflight](phase5.13c-preflight.json),
  [protected baseline](phase5.13c-protected-baseline.json),
  [input freeze](phase5.13c-input-freeze.json),
  [audit call capture](phase5.13c-audit-call.json),
  [live result](phase5.13c-live-result.json),
  [budget summary](phase5.13c-budget.json),
  [final verification](phase5.13c-final-verification.json)
- [Audited input PDF](phase5.13c-revision-3-input.pdf),
  [rejected candidate PDF](phase5.13c-rejected-candidate.pdf)
- Immutable audit rows: `0003-freeze-audit-5180ab6de428e31b` and
  `0004-audit-5180ab6de428e31b` under `data/scenario_b_live/audit-trail/audits/`
- Scenario B private store: `data/scenario_b_live/runs.db`

No final Workspace package, final accepted PDF, Review & Approval page/screenshots, or Workspace
Jira/Notion dry-run artifact exists for Revision 3 because the success-only condition was not met.
