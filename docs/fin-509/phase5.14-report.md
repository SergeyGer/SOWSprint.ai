# Phase 5.14 report — Scenario B Revision 4, clarifications, one fresh audit

**Bottom line.** Phase 5.14B built a deterministic **Revision 4** from the saved Revision 3
using commercial record **5.14B-1** and the owner-approved exact IP liability text. Only the
structured `intellectual_property` field changed; every derived liability text field is now
rendered from the same structured commercial record and is checked deterministically before a
Critic call. Phase 5.14C answered the three open B7–B9 clarification requests. Phase 5.14D made
the **one authorised fresh full Critic call** (`gpt-6.1-terra`). The audit execution passed, but
it returned **three new medium findings** (0 blocking after severity calibration). Document
quality is therefore **FAIL**, even though Candidate Acceptance is **ACCEPTED** (the Revision 3
IP-summary defect was removed and no new blocking finding appeared). The strict success gate
also failed because there are active findings and two new open clarification requests. Revision 4
is persisted **rejected**; the run is failed at current version 4. No accepted/final working
revision exists. The success-only Workspace/Review & Approval fixes, running Workspace,
screenshots, URL and accepted final PDF were therefore **not produced**. No approval,
rejection, publication, provisioning, Jira/Notion/Film call, verifier run or customer contact
occurred. No commit was created.

> **SYNTHETIC TEST FIXTURE — NOT A REAL LEGAL OPINION / NOT REAL APPROVAL.** Nothing here is a
> real contract, signature, payment, legal opinion, publication or human approval.

## 1. Scope, authorisation and boundaries

- Phase 5.14B = deterministic Revision 4 and the systemic commercial-text synchronisation;
  5.14C = clarification closure and classification dedupe; 5.14D = the one fresh full Critic
  audit; 5.14E/F = success-only Workspace and deliverables.
- Phase 5.14 authorisation cap: **USD 3.00**, allocated from the existing remaining budget.
  The ledger's continuation cap remains USD 5.00; no new cap was created.
- One fresh full Critic call (`gpt-6.1-terra`); **zero** Legal calls; **zero** LLM repair calls;
  **no** full SOW regeneration.
- Dry-run only; external writes **0**; no commit.
- Scenario A files, Revision 7, the Scenario A stores (`data/runs.db`, `data/clarifications.db`),
  the historical Scenario B Revision 1–3 rows and the historical audit-trail entries
  `0001`–`0004` are unchanged. The mandatory pytest isolation and SQLite write guard remain in
  place; see [Phase 5.14A SQLite incident report](phase5.14a-sqlite-incident-report.md).
- The success-only Workspace phase was **not** entered because the audit did not pass the
  success gate.

## 2. Phase 5.14B — deterministic Revision 4

### 2.1 Single structured source and the approved IP text

The active commercial record is `docs/fin-509/scenario-b/commercial-terms.json` version
**5.14B-1**. The prior `5.13A-2` record is preserved byte-for-byte at
`docs/fin-509/scenario-b/archive/commercial-terms-v5.13A-2.json` (its SHA-256 matches the
old active-file hash in the Phase 5.13C baseline). The new record adds exactly one field:

`liability.intellectual_property_liability_statement`:

> Liability for intellectual-property infringement is subject to the combined, non-additive
> aggregate liability cap of USD 960,000 applicable to data-protection breaches,
> intellectual-property infringement and confidentiality breaches, subject to the exceptions
> set out in Clause 9.4. The same damage shall not be recovered more than once.

All B7–B9 decisions are unchanged. The builder asserts that the structured liability,
termination reconciliation, retention, service levels, precedence, payment schedule and
variation record match the archived `5.13A-2` record apart from the version pointers and the
new approved IP field.

`src/sowsprint/review/scenario_b_commercial_sync.py` is the single renderer/synchroniser. It
renders:

- the structured `intellectual_property` liability paragraph;
- the `executive_summary` liability bullet;
- the liability compliance note;
- Clause 9 (all six paragraphs, including the Clause 9.4 exceptions);
- Clause 14.5;
- Schedule 2 (through the existing approved schedule generator).

The PDF is rendered from the synchronised document. The existing semantic-support verifier
and grounding formula are unchanged (37/37 claims, grounding ratio 1.0).

`src/sowsprint/review/scenario_b_rules.py` adds deterministic checks across the same derived
text fields. The check is part of `scenario_b_consistency_findings` and therefore part of
`validate_live_document`; the runner preflight requires it to pass before the audit can be
ready. Negative tests cover wrong caps, missing caps, contradictory exception language,
erroneous cap addition (for example USD 1,440,000), wrong Schedule 2 exception heads and a
Clause 14.5 outside-the-cap contradiction. A regression test reproduces the exact Revision 3
defect: the saved Revision 3 document is rejected by the deterministic check, while the
Revision 4 candidate passes.

### 2.2 Revision 4 candidate

- Parent: saved Revision 3 (`audit-5180ab6de428e31b`, snapshot
  `8c3d66a2e899a772a02a652e4c202813277264168e9f23973b205d5458d39756`, document
  `f8e1bae4a21483f28a37bc4c334009ade60acf374ca37d4e6b4d230a677e35f7`).
- Revision 4: record revision **4**, internal `SOWDocument.revision` field **3**,
  user-facing/DB revision **4**.
- Candidate document SHA-256:
  `3e932e475801502b2db39a2c635538424476161f007529de8f1b1dcd4bdd94cc`.
- Changed fields: **`intellectual_property` only**. Changed clauses: **none**.
  Material regression: **false**.
- The synchroniser reports `executive_summary`, `compliance_notes`, Clause 9, Clause 14.5 and
  Schedule 2 as **unchanged** because they already carried the same B7/B8 position; they are
  nonetheless re-rendered from the record.
- Validation: live validation **ok**; semantic support **37/37**; commercial consistency
  **0 findings**; Blueprint conformance **0**; schedule completeness **0**; PDF consistency
  **PASS** (15 pages, Schedule 1 and Schedule 2 present).
- The historical Revision 3 rebuild still produces the saved candidate hash
  `f8e1bae4…` by validating against the archived `5.13A-2` record.

Artifacts: [Revision 4 candidate](phase5.14b-revision-4-candidate.json),
[Revision 3 → 4 diff](phase5.14b-revision-3-to-4-diff.md),
[Revision 3 → 4 diff JSON](phase5.14b-revision-3-to-4-diff.json),
[owner-approved exact text record](phase5.14b-owner-approved-ip-text.json),
[commercial sync report](phase5.14b-commercial-sync-report.json).

### 2.3 Revision-number consistency

The canonical user-facing revision is the 1-based revision row. The internal
`SOWDocument.revision` field is the 0-based document index. For Revision 4:

| Surface | Value |
|---|---|
| Internal document field | `3` |
| User-facing / DB revision row | `4` |
| PDF status note | `Revision 4` |
| Runner preflight / live result | `revision: 4`, document revision field `3` |

The preflight records `revision_numbering.consistent: true`. The rejected candidate PDF and
the audit payload carry the same mapping.

## 3. Phase 5.14C — clarifications and classification

### 3.1 Three pre-existing requests closed from B7–B9

The Scenario B clarification store had three open requests. All three were fully covered by
already-approved decisions; no new commercial term was introduced. They transition to
`answered`, preserving the question, creation time and prior history. The immutable closure
record is [phase5.14c-clarification-closures.json](phase5.14c-clarification-closures.json).

| Request | Matching decision | Source | Applied wording / implementation verification | Status |
|---|---|---|---|---|
| `clar-82eaaedfe3a0552c` | **B7** | Phase 5.13A owner decision; commercial record `5.14B-1` liability object | Clause 9.2 combined USD 960,000 cap for data-protection, IP and confidentiality; Clause 9.3 non-additive total and single recovery; Clause 9.4 exceptions; Clause 14.5, Schedule 2, executive summary and compliance note. Consistency/validation/PDF checks passed. | `answered` |
| `clar-72bf433070f21ce2` | **B8** | Phase 5.13A owner decision; commercial record `5.14B-1` `termination_reconciliation` object | Clause 15.5 tracks earned, invoiced, credited, paid and refunded separately; positive → additional invoice; zero → no invoice; negative → Credit Note; overpayment returned within 30 calendar days after final reconciliation; no carry-forward; P1 conditions and USD 480,000 maximum earned retained. Consistency/validation passed. | `answered` |
| `clar-6f79f88e3d6cff7f` | **B7** + Phase 5.14B approved exact text | Phase 5.13A owner decision; [phase5.14b-owner-approved-ip-text.json](phase5.14b-owner-approved-ip-text.json); commercial field `liability.intellectual_property_liability_statement` | The approved exact paragraph is present in Revision 4 `intellectual_property`; Clause 9.4/14.5 and Schedule 2 state the same combined USD 960,000 cap; the synchroniser renders all of them from the structured record; no contradiction. | `answered` |

The two earlier pre-B7 Scenario B clarification answers (`clar-0a9e8c33df3a3d3a`,
`clar-1d7b82796dc99df0`) remain unchanged.

### 3.2 New open requests created by the failed audit

The failed audit auto-created two additional requests. They were **not** in the authorised
5.14C closure set, and they remain open and unanswered:

- `clar-27044a5c96ee520f` — `4; payment_schedule.P1`: Clause 4.2's offline-demonstration
  baseline requirement conflicts with the structured P1 trigger (kick-off + initial Blueprint
  recording).
- `clar-973239f3b694b20c` — `15`: final reconciliation has no Supplier deadline. The proposed
  remediation (a specified period, e.g. ten business days) is a **new commercial question**
  not covered by B7–B9. It was not invented or answered.

### 3.3 Classification dedupe

The Candidate Acceptance tracker could previously count one candidate finding as both a
`persisting` parent entry and a `new` finding when the reverse re-description pass matched the
candidate finding only loosely. `evaluate_candidate` now classifies the **current candidate
findings** exactly once: each is either persisting (matched to a parent finding) or new, never
both. A defensive check rejects overlap. Historical stored 5.13C results are not rewritten.
The saved 5.13C acceptance still shows one persisting and one new entry; re-evaluating the same
findings with the corrected classifier gives zero persisting, one new, and the union equals the
actual candidate findings. Tests cover the reconciliation.

## 4. Phase 5.14D — the one authorised fresh audit

### 4.1 Pre-call freeze and cost guard

A new immutable freeze row `0005-freeze-audit-462a27e9677a3d32` was written **before** the call.
It contains the Revision 4 document, fixed Blueprint, evidence block, rule/template snapshot,
the exact schema-prepared Critic request, the generated input PDF (15 pages), the clarification
closure record, the approved IP-text record and the Revision 3→4 diff. Historical entries
`0001`–`0004` were verified unchanged before and after the call.

| Item | Value |
|---|---|
| Audit id | `audit-462a27e9677a3d32` |
| Snapshot digest | `b18b67528b0e6426c0fbeb39f38469a34345abc8d5fd5928e29df8ed04f0ee12` |
| Candidate document SHA-256 | `3e932e475801502b2db39a2c635538424476161f007529de8f1b1dcd4bdd94cc` |
| Input PDF file SHA-256 | `383e09a84093dc07cffb91c71816fee2334f4fe72e3c166fddeaf281d20ea7df` |
| Critic request SHA-256 | `5492f4e794692d154211b451a1075bc629c6a091d0cb14781238eab02607a889` |
| Prepared prompt SHA-256 | `f29efd2a46ccf85134469bbf8653abfa554d300635cbc47b40f7988d689237d0` |
| Input-token estimate / max output | 32,739 / 12,000 |
| Pre-call worst case (actual price / shadow price) | **USD 0.092739** / **USD 0.201848** |
| Phase 5.14 cap / overall remaining | USD 3.00 / USD 9.159398 |

The worst case fitted both the Phase 5.14 USD 3.00 allocation and the overall remaining budget.
The actual provider reported **29,210 prompt** and **2,522 completion** tokens, finish reason
`stop`, cost **USD 0.041820**; only one Critic call was made. The request preserved in
`0006-audit-462a27e9677a3d32` matches the freeze at message level.

### 4.2 Result layers

| Layer | Result |
|---|---|
| Raw Critic structured response | `passed: false`; quality **0.58**; grounding **1.0**; hallucination **0.0**; 3 findings; 1 blocking; no degradation |
| Severity calibration | 3 findings retained; one high **downgraded to medium** under the advisory-category ceiling; final **3 findings / 0 blocking**; final quality **0.85**; measured grounding **1.0** |
| Deterministic checks | Blueprint conformance 0; schedule completeness 0; semantic support **37/37** (0 findings); commercial consistency 0; PDF consistency **PASS** |
| Document quality | **FAIL** — three active findings remain |
| Audit execution | **PASS** |

**Five independent statuses**

| Status | Value |
|---|---|
| Audit execution | **PASS** |
| Document quality | **FAIL** |
| Candidate Acceptance | **ACCEPTED** |
| Human approval | **NOT_REQUESTED** |
| Publication eligibility | **NOT_ELIGIBLE** |

Candidate Acceptance: **removed 1** parent defect (the Revision 3 IP-summary contradiction),
**persisting 0**, **new findings 3**, **new blocking findings 0**. Protected terms were intact
and there was no material regression. Candidate Acceptance acceptance is **not** human
approval; it did not satisfy the success-only gate because document quality still fails and two
clarifications remain open. The persisted Revision 4 row is therefore **rejected**, and the
run is failed at current version 4. The store's `reason` string is the unchanged Candidate
Acceptance reason (`removed 1 specific defect(s); no new blockers`); the final gate failed on
document quality and open clarifications. The full final verdict in audit entry `0006` is the
authoritative failure record.

### 4.3 The three new findings (all medium, no blocking after calibration)

1. **`5; Schedule 1, SOWB-13` — ambiguity.** M4 acceptance requires evidence that all story
   criteria are met, but SOWB-13 tests visibility of hypercare/warranty terms when hypercare
   begins; hypercare cannot begin until Final Acceptance, which requires M4 acceptance. The
   Critic recommends an express controlled synthetic future-event simulation that does not start
   contractual hypercare or warranty and does not condition acceptance on post-acceptance SLA
   results.
2. **`4; payment_schedule.P1` — ambiguity.** Clause 4.2 requires the P1 baseline to be recorded
   in the offline demonstration, while the approved structured P1 trigger requires only
   kick-off and initial Blueprint recording. The Critic recommends aligning Clause 4.2(a)
   with the structured B8 P1 trigger.
3. **`15` — commercial risk.** The Supplier prepares the final reconciliation but has no
   deadline to do so; the 30-day refund period starts only after reconciliation, so an
   overpayment refund could be deferred indefinitely. The Critic recommends a specified
   reconciliation period (for example ten business days), retaining the approved positive,
   zero and negative balance rules and the post-reconciliation refund period.

Finding 3 raises a **genuinely new commercial question** (a reconciliation deadline) that is
not covered by B7–B9. Finding 2 is also the subject of a new open clarification. The paid-call
authorisation is exhausted; no repair, Legal call or second audit was attempted.

## 5. Scenario B revision comparison (Revision 1–4)

| Rev | Kind | Store status | Audit execution | Document quality | Candidate Acceptance | Human approval | Publication | Quality (raw / calibrated) | Grounding | Findings (blocking) | Audit id |
|---:|---|---|---|---|---|---|---|---:|---:|---|---|
| 1 | Initial live generation + initial real audit | audited | PASS | FAIL | NOT_EVALUATED | NOT_REQUESTED | NOT_ELIGIBLE | 0.48 / 0.00 | 1.0 | 12 (8) | `audit-18f09d8a59c1638e` |
| 2 | Targeted structured repair + fresh audit | rejected | PASS | FAIL | REJECTED | NOT_REQUESTED | NOT_ELIGIBLE | 0.52 / 0.00 | 1.0 | 8 (5) | `audit-d08d8040e4a26621` |
| 3 | Deterministic B7–B9 assembly + fresh audit | rejected | PASS | FAIL | REJECTED | NOT_REQUESTED | NOT_ELIGIBLE | 0.70 / 0.70 | 1.0 | 1 (1) | `audit-5180ab6de428e31b` |
| 4 | Deterministic approved-IP-summary correction + fresh audit | **rejected** | **PASS** | **FAIL** | **ACCEPTED** | **NOT_REQUESTED** | **NOT_ELIGIBLE** | **0.58 / 0.85** | **1.0** | **3 (0)** | `audit-462a27e9677a3d32` |

Revision 4 parent lineage: parent number 3, parent digest
`8c3d66a2e899a772a02a652e4c202813277264168e9f23973b205d5458d39756`, parent audit id
`audit-5180ab6de428e31b`. Revisions 1–3 remain unchanged. The machine-readable table is
[phase5.14-revision-comparison.json](phase5.14-revision-comparison.json).

**Working revision:** none accepted/final. Revision 4 and its parent Revision 3 are rejected;
the run is failed at `current_version = 4`. The canonical non-rejected saved row is the
historical initial Revision 1 (`audited`), which is not an approved or final revision.

## 6. Revision 3 → Revision 4 diff and B7–B9 confirmation

The deterministic diff changes only the structured `intellectual_property` liability
paragraph (plus the internal revision and generated-at metadata). The before text said IP
infringement “sits outside the USD 480,000 cap ... no separate cap agreed”; the after text is
the approved exact paragraph quoted in section 2.1. Clause 9, Clause 14.5, the executive
summary, compliance notes and Schedule 2 were already aligned and are re-rendered byte-identical.
See [phase5.14b-revision-3-to-4-diff.md](phase5.14b-revision-3-to-4-diff.md).

B7, B8 and B9 remain implemented exactly as recorded in Phase 5.13A: USD 480,000 general /
USD 960,000 combined non-additive aggregate for data-protection, IP and confidentiality; the
same damage counted once; the Clause 9.4 exceptions; P1 USD 48,000 after kick-off and initial
Blueprint recording; final reconciliation positive/zero/negative rules, 30-day
post-reconciliation refund and no carry-forward; 90/30-day retention; Severity 1 definition and
4-hour / 1-Business-Day SLA; Signature Page → Schedule 2 → SOW clauses → Schedule 1 →
Blueprint precedence; 99.0% availability, 30-day hypercare, 90-day warranty, no monetary
service credits and one Final Acceptance start point. The Phase 5.14 tests assert the B7–B9
structured record is unchanged from the archived `5.13A-2` record.

## 7. PDF, Workspace, Review & Approval, screenshots

- **Input PDF:** [phase5.14-revision-4-input.pdf](phase5.14-revision-4-input.pdf) — 15 pages,
  Schedule 1 and Schedule 2 present, PDF consistency PASS.
- **Rejected candidate PDF:** [phase5.14-rejected-candidate.pdf](phase5.14-rejected-candidate.pdf)
  — same document, marked rejected; 15 pages.
- **Final accepted PDF:** **not produced.** The success-only gate (PASS audit + PASS document
  quality + ACCEPTED candidate + no unresolved findings/open clarifications) failed.
- **Real Workspace, Review & Approval page, screenshots and exact URL:** not produced. The
  success-only Phase 5.14E was not entered. In particular, the planned Workspace fixes
  (removing the hardcoded `Maya Chen` approval actor, binding the isolated Scenario B stores,
  revision-number consistency in the UI, approval blocking on audit/clarification/finding
  state, manual APPROVE/REJECT, `run_id` + snapshot binding, and approval invalidation after a
  document change) were **not** implemented in this phase. The existing hardcoded actor and
  Workspace limitations remain for the next authorised success path.
- No provisioning, publication, Jira/Notion or Film call was made; no verifier was run.
- The full audit (raw response, parsed response, calibration, deterministic checks, final
  verdict and five statuses) is in
  [phase5.14-audit-report.json](phase5.14-audit-report.json) and the immutable audit entries
  `0005`/`0006` under `data/scenario_b_live/audit-trail/audits/`.

## 8. Jira / Notion dry-run plan

The fixed TEST ONLY plan remains **1 Jira project, 4 epics, 13 stories, 1 Notion page = 19
planned calls** (`docs/fin-509/scenario-b/jira-notion-test-plan.json`). No counts changed.
Because there is no accepted/final revision, the plan is **not bound to a final revision** and
was not executed. No credentials were used and **0** external objects were created. The status
is recorded in [phase5.14-jira-notion-plan-status.json](phase5.14-jira-notion-plan-status.json).
Any future accepted revision must bind the plan to its snapshot digest and obtain separate
owner authorisation.

## 9. Tests, ruff and working-store isolation

- **Ruff:** `ruff check .` — **all checks passed**.
- **Targeted tests:** **122 passed** across the Scenario B rules/fixtures/workflow, Phase 5.13
  owner-decision/audit-result/trail tests, Phase 5.14A isolation tests and the new Phase 5.14
  Revision 4/clarification/dedupe/audit tests.
- **Full suite:** `.venv/bin/python -m pytest tests/ -o addopts="" -q` — **1952 passed, 36
  skipped**, 1 warning, 250.75 s, exit code 0. Log:
  [phase5.14-full-suite.txt](phase5.14-full-suite.txt).
- **Isolation proof:** [phase5.14-full-suite-proof.json](phase5.14-full-suite-proof.json)
  records the pre-call protected baseline and the post-suite check: **145 protected files
  unchanged**, audit trail verified, historical budget attempts preserved, Scenario B revisions
  1–3 unchanged, historical clarification rows unchanged, and Scenario B logical state still
  at Revision 4 / failed with exactly the two new open clarifications. The pytest isolation
  and SQLite write guard from Phase 5.14A remain in place.
- The Scenario A run row, Revision 1–6 and clarification answers were verified by the existing
  Phase 5.12A hash checks; the full suite did not change `data/runs.db` or
  `data/clarifications.db`.
- Historical Scenario B audit-trail entries `0001`–`0004` retained every recorded file hash.

## 10. Budget

| Item | USD |
|---|---:|
| Approved project budget | 24.000000 |
| Total approved spent before 5.14D | 14.840602 |
| Overall remaining before 5.14D | 9.159398 |
| Phase 5.14 authorisation cap | 3.000000 |
| 5.14D pre-call worst case (actual price / shadow price) | **0.092739** / **0.201848** |
| Actual 5.14D Critic spend (1 call) | **0.041820** |
| Legal / LLM repair / embedding spend | 0.000000 / 0.000000 / 0.000000 |
| Phase 5.14 remaining after | **2.958180** |
| Ledger continuation spent after | 1.123025 (of 5.00 cap) |
| Total approved spent after | **14.882422** |
| Overall remaining after | **9.117578** |

Call detail: `gpt-6.1-terra` / OpenAI, prompt **29,210** tokens, completion **2,522** tokens,
cached 0, finish reason `stop`, cost **USD 0.041820**. Historical ledger attempts 1–3 are
preserved; attempt 4 is the single Phase 5.14D call. The ledger cap of USD 5.00 was not
changed.

## 11. What remains for the owner

1. **Decide on the three new findings.** Finding 3 requires a new commercial decision (the
   Supplier's deadline to prepare the final reconciliation); finding 2 is a P1 drafting
   conflict with the approved structured trigger; finding 1 concerns the SOWB-13
   hypercare-visibility demonstration mechanism. Do not treat these as approved terms.
2. **Decide on the two new open clarifications** (`clar-27044a5c96ee520f`,
   `clar-973239f3b694b20c`). One raises a genuinely new commercial question. The three
   pre-existing requests are closed; the new ones were not answered or invented.
3. **Authorise any next correction and a new fresh audit.** The one Phase 5.14 audit and cap
   allocation are exhausted. Any repair requires a new owner authorisation/budget and should
   not be treated as automatically approved by this report.
4. **Workspace success path still pending.** The real Workspace, its approval gate, the
   removal of the hardcoded approval actor, manual APPROVE/REJECT, screenshots, URL and the
   final accepted PDF remain for a future revision that passes all gates.
5. **Human approval remains NOT_REQUESTED.** No human approval or rejection was recorded in
   the Workspace.
6. **Publication and provisioning remain NOT_ELIGIBLE/NOT_ALLOWED.** Nothing was sent to
   Jira, Notion, Film or any other external system.
7. **Real legal review remains pending.** All confirmations, variations and this audit are
   synthetic fixtures, not a real legal opinion.
8. **Verifier and Scenario A:** not run/modified. AI-REPAIR-01 remains open.

**Recommendation:** stop here for Phase 5.14 and do not proceed to approval, publication,
provisioning or Workspace success artifacts on Revision 4. The IP-summary correction and the
systemic synchronisation worked: Revision 4 removed the only Revision 3 defect and passed all
deterministic checks. The remaining three medium findings are new and the paid-call
authorisation is exhausted. On a new authorisation, resolve the two drafting findings and the
new commercial reconciliation deadline question, update the approved record if the owner
decides a deadline, close the new clarifications, rebuild Revision 5 and run one new full
audit. Only then prepare the real Workspace Review & Approval path.

## 12. Artifacts

- Deterministic build: [Revision 4 candidate](phase5.14b-revision-4-candidate.json),
  [Revision 3 → 4 diff](phase5.14b-revision-3-to-4-diff.md),
  [diff JSON](phase5.14b-revision-3-to-4-diff.json),
  [owner-approved text](phase5.14b-owner-approved-ip-text.json),
  [sync report](phase5.14b-commercial-sync-report.json)
- Clarifications: [closure record](phase5.14c-clarification-closures.json)
- Pre-call and audit: [preflight](phase5.14-preflight.json),
  [protected baseline](phase5.14-protected-baseline.json),
  [input freeze](phase5.14-input-freeze.json),
  [audit call capture](phase5.14-audit-call.json),
  [full audit report](phase5.14-audit-report.json),
  [live result](phase5.14-live-result.json),
  [budget summary](phase5.14-budget.json)
- PDFs: [Revision 4 input PDF](phase5.14-revision-4-input.pdf),
  [rejected candidate PDF](phase5.14-rejected-candidate.pdf)
- Comparison and dry-run status: [Revision 1–4 table](phase5.14-revision-comparison.json),
  [Jira/Notion plan status](phase5.14-jira-notion-plan-status.json)
- Validation: [full-suite proof](phase5.14-full-suite-proof.json),
  [full-suite log](phase5.14-full-suite.txt)
- Historical reference: [Phase 5.14A SQLite incident report](phase5.14a-sqlite-incident-report.md)
- Immutable audit rows: `0005-freeze-audit-462a27e9677a3d32` and
  `0006-audit-462a27e9677a3d32` under `data/scenario_b_live/audit-trail/audits/`
- Scenario B private store: `data/scenario_b_live/runs.db` (Revision 4 rejected, run failed)
- Scenario B clarification store: `data/scenario_b_live/clarifications.db` (three B7–B9
  questions answered, two new questions open)

No final accepted PDF, real running Workspace, screenshots, approval, publication,
provisioning or external write exists for Revision 4 because the success-only gate was not met.
