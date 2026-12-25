# Phase 5.11 report — Revision 6, owner decisions and controlled audits

**Synthetic demonstration policy — not real legal advice.** This report covers the synthetic `run-0627ffc6a2ac` demonstration only. It does not approve any liability figure, does not confirm legal applicability, does not authorise production AI use, does not replace qualified legal advice and does not simulate a Customer approval. All previous decisions and all historical revisions remain valid and unchanged.

**Run `run-0627ffc6a2ac` · working Revision 1 · Revision 6 audited twice and rejected · Human approval NOT_REQUESTED · Publication NOT_ELIGIBLE**

**Bottom line.** Phase 5.11A–B built **Revision 6** deterministically from the working Revision 1 lineage, selectively carrying the useful Revision 5 content, applying nine new owner decisions (OD-7 to OD-15) and attaching the complete Technical Blueprint as **Schedule 6**. Revision 6 also closes the commercial-parameter uncertainty on the liability caps for the synthetic demo while keeping legal review pending and signature eligibility blocked. Two controlled Critic audits were run: one fresh audit and one additional audit after four concrete deterministic fixes. Both completed with **execution PASS** but **document quality FAIL**; audit 1 produced 4 findings (1 blocking, 3 advisory, quality 0.55) and audit 2 produced 5 findings (1 blocking, 4 advisory, quality 0.50), with grounding 0.7895 and hallucination 0.0 in both. Candidate Acceptance is **REJECTED** because the second audit still introduces a blocking finding. Revision 6 was persisted as **rejected** with parent Revision 1 and its audit lineage; **Revision 1 remains working**. Phase 5.11 spend is **$0.137620** of the **$3.00** cap; the overall approved budget remaining is **$10.240603**. One additional authorised audit was left unused because the remaining findings require owner decisions or an authorised versioned Blueprint change, not an unchanged re-audit.

No commit, approval, publication, provisioning, Legal call, full document regeneration, automatic repair cycle, Jira/Notion/Film call, verifier run or customer contact occurred. External writes: 0. Full document regeneration: 0. Additional Legal calls: 0. Only two Critic calls were made.

## 5.11F(1) — Revision 6 and the PDF with all six appendices

| Item | Value |
|---|---|
| Candidate revision | 6 (document `revision` field 5) |
| Working lineage | parent Revision 1; Revision 5 remains rejected |
| Prepared/audited input | `docs/fin-509/phase5.11-revision-6-audit2-input.json` |
| Input file SHA-256 | `55ec15e277b0b9bf933a2641b8e92f5895b919ed0bbfdedbf1db2ace2b33635b` |
| Audited document SHA-256 | `c502ace9af7e0f78e34929fc28f7f59df6ed303e1598c77d889654fe9a096e6c` |
| Blueprint | `TECH-BLUEPRINT-DEMO-FIN-001`, version `1.1`, SHA-256 `7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae` |
| Baseline Blueprint | Phase 5.10 version `1.0`, SHA-256 `e456fe3bc03d8830156e1df0f9c29433f69f233b5b76b93ad283a4a7b91818b2` |
| Revision 6 final PDF | `docs/fin-509/phase5.11-revision-6-final.pdf`, 38 pages, SHA-256 `3bdf96fd70efe2cd78d2ef4e01a6d9b39e97fa6037c6e4fad2ebcc0c7975dc98` |
| PDF status marker | `Revision 6 · Audit: FAIL · Status: audit failed — not approved; not published` |
| Final state | `docs/fin-509/phase5.11-final-state.json` |
| Audit lineage | `docs/fin-509/phase5.11-audit-lineage.json` |
| Audited candidate persisted? | Yes, as rejected Revision 6 with parent Revision 1 |
| Working revision after finalisation | **1** |

The final PDF contains **all six appendices fully**: Schedule 1 (Milestone and Payment Schedule), Schedule 2 (Role and Access Matrix), Schedule 3 (Article 28 Processing Particulars), Schedule 4 (Service Level Schedule), Schedule 5 (Liability Caps) and **Schedule 6 — Technical Blueprint**. The structured-document/PDF consistency check passed with `schedules_checked = 6` and all clause, structured-field, payment-trigger, compliance-note, assumption and schedule leaf values present. Schedule 6 contains all 5 milestones, 30 stories and 163 story points, their dependencies, Acceptance Criteria, non-functional requirements and the Definition of Done.

Revision 6 carries the useful Revision 5 content selectively (the Phase 5.9 answer-driven fixes and the Phase 5.10 evidence/citation changes) but is based on the working Revision 1 lineage and is not promoted from the rejected Revision 5. The new versioned owner-decision record is `docs/fin-509/phase5.11-owner-decisions.json` / `.md` (record version `5.11-1`). All previous decisions remain valid.

## 5.11F(2) — Matrix of all six Phase 5.10 findings

The Phase 5.10 audit report remains unchanged. This matrix tracks the six findings it reported.

| # | Phase 5.10 finding | Revision 6 treatment | Audit 1 / audit 2 outcome |
|---|---|---|---|
| 1 | LG-3: liability caps expressly not agreed operative terms; signing without confirmation exposed the parties to uncapped liability/dispute | Caps confirmed as **commercial parameters for the synthetic demo** by the synthetic owner; `commercial_confirmation_status = confirmed by synthetic owner`, `legal_review_status = pending`, `signature_eligibility = blocked until mandatory conditions met`; legal review and carve-outs retained; Clause 22, Schedule 5, Clauses 19.7/20.6, REL-5, structured fields, notes and PDF synchronised | Not re-reported in either audit. LG-3 legal review remains open; signature remains blocked |
| 2 | Clause 13: usage-analytics gate allowed evidence of consultation alone | Clause 13.5 now requires, where co-determination applies, a documented Works Council agreement or applicable conciliation-committee decision; otherwise a documented and legally reviewed non-applicability justification; usage analytics remain disabled until confirmation; REL-4, Clause 4.4(c), Clause 5(h), Schedule 2, NFR, Schedule 1 and notes synchronised | Not re-reported in either audit. LG-4 remains open |
| 3 | Blueprint story criteria, Definition of Done and story points central but no version or schedule | Full Technical Blueprint attached as Schedule 6 with stable ID, version 1.1 and SHA-256; Clauses 1, 2, 3, 6, 23 reference the version; Clause 8 makes any Blueprint change a new revision that invalidates prior approval; pro-rata calculation bound to the version | Not re-reported in either audit |
| 4 | Clause 6: acceptance required only material criteria/minor defects, conflicting with the Blueprint's Definition of Done | Clause 3.2, Clauses 6.2–6.4 and 6.8, structured `acceptance_process`, M1–M5 payment triggers and Schedule 1 now require all mandatory deliverables, all Acceptance Criteria of the relevant stories and all applicable Definition of Done requirements; minor observations only after mandatory criteria; exceptions require prior written change; no acceptance by use; deemed acceptance does not replace regulatory approvals | Original regression removed. **New related acceptance issue:** audit 2 finds a blocking conflict between Clause 6.9 (story-level silence) and the Definition of Done's product-owner acceptance item. This needs an owner decision or authorised Blueprint revision |
| 5 | Clause 10.2(b): 24 hours rather than immediate notification of a suspected unlawful instruction | Immediate notification, 24 hours only as a maximum and never permission to delay; Customer confirmation is not permission for unlawful processing; resumption only after unlawfulness removed and applicable documented instruction received; Clause 10.5 and structured summaries aligned | Not re-reported in either audit. Audit 2 finding 3 concerns Clause 10.2(h) audit rights, not the notification wording |
| 6 | Effective date fixed at 23 December 2026 while the SOW defines it as the last signature date | `effective_date` is null until signature; no default today date; `effective_date_basis` and `schedule_basis` added; Clauses 1.1, 1.2, 3.1 and 3.5 distinguish relative weeks from calendar dates; no silent schedule change; PDF/Markdown/JSON/Workspace serialization fixed; historical dates still parse | Not re-reported in either audit |

**Origin after review (unchanged from Phase 5.10):** of the six Phase 5.10 findings, 1 was a persisting gate (LG-3), 4 were newly detected existing issues and 1 was an introduced Clause 6 regression. The Phase 5.11 changes do not overwrite that classification; the new Clause 6.9 finding is a separate audit-2 issue. All seven Revision 4 findings remain resolved as worded, and the Phase 5.9/5.10 regression probes (R1–R12) pass, with LG-1, LG-2, LG-3 legal review and LG-4 retained as open gates.

## 5.11F(3) — Previous and new owner decisions

All Phase 5.9 owner decisions OD-1 to OD-6 remain valid. The new Phase 5.11 decisions are versioned separately and linked to the answers or prior decisions they refine.

| ID | Record | Topic | Link / refinement | Status after Revision 6 |
|---|---|---|---|---|
| OD-1 | Phase 5.9 | No sub-processor authorised; prior written approval required | Prior decision | Valid; LG-1 open, no fictitious sub-processors |
| OD-2 | Phase 5.9 | Return/deletion and Clause 23.5 sync | Prior decision | Valid; carried and preserved |
| OD-3 | Phase 5.9 | AI production gate; all mandatory conditions | Prior decision | Valid; LG-2 open, production blocked |
| OD-4 | Phase 5.9 | Liability caps proposed and marked unconfirmed | Refined by OD-7 | Valid as history; Revision 6 records the commercial confirmation and pending legal review separately |
| OD-5 | Phase 5.9 | Clause 4 / payment trigger 5 | Prior decision | Valid; carried and preserved |
| OD-6 | Phase 5.9 | Clause 14 deadline and compliance notes | Prior decision | Valid; evidence and notes retained |
| OD-7 | Phase 5.11 (`5.11-1`) | LG-3 liability caps commercial parameter confirmation | Refines OD-4 | Commercial confirmation recorded; legal review pending; signature blocked |
| OD-8 | Phase 5.11 (`5.11-1`) | Clause 6 acceptance / DoD | Refines `clar-323b50ff0748e6ea`, `clar-ad69c1e5bea8c09c` | Implemented; new audit-2 DoD/acceptance conflict requires owner decision |
| OD-9 | Phase 5.11 (`5.11-1`) | Blueprint attachment, ID/version/SHA and change control | Refines `clar-80d62c766a0c9674`, `clar-2f49050f177f1b51` | Implemented as Schedule 6 and Blueprint 1.1 |
| OD-10 | Phase 5.11 (`5.11-1`) | LG-4 works-council gate | Refines OD-6 and `clar-323b50ff0748e6ea` | Implemented; LG-4 remains open |
| OD-11 | Phase 5.11 (`5.11-1`) | Clause 10.2(b) immediate notification | Refines `clar-9bbfd39d702b5748` | Implemented; audit 2 finds a separate audit-rights issue |
| OD-12 | Phase 5.11 (`5.11-1`) | Effective date and schedule basis | New record | Implemented |
| OD-13 | Phase 5.11 (`5.11-1`) | Financial reporting controls as synthetic Customer/Blueprint requirements | Refines `clar-80d62c766a0c9674` | Implemented; no normative origin asserted |
| OD-14 | Phase 5.11 (`5.11-1`) | Warranty and governing law demo confirmation | Refines OD-4 | Commercial demo confirmation recorded; legal review pending |
| OD-15 | Phase 5.11 (`5.11-1`) | LG-1/LG-2 and GDPR deliverables continue | Refines OD-1, OD-2, OD-3, OD-6 and `clar-9bbfd39d702b5748` | Valid; approvals not simulated |

**Legal gates after Revision 6.** LG-1 (sub-processor authorisation) remains OPEN. LG-2 (AI risk classification, responsibility allocation and production approval) remains OPEN. LG-3 has `commercial_confirmation_status = confirmed by synthetic owner`, `legal_review_status = pending`, `signature_eligibility = blocked until mandatory conditions met`. LG-4 (Works Council agreement, conciliation-committee decision or legally reviewed non-applicability justification) remains OPEN. Warranty/limitation and governing-law applicability legal review remain pending.

## 5.11F(4) — Diff Revision 1 → Revision 6 and Revision 5 → Revision 6

The detailed diff is `docs/fin-509/phase5.11-revision-6-diff.md` (SHA-256 `adf32628d589a4e70a8c67e79d4f320c877a77d614e644894e04008785e40062`). Both comparisons change the same clause surface; Revision 1 → Revision 6 additionally includes the carried Phase 5.9/5.10 content that Revisions 2–5 already contained.

| Surface | Revision 1 → Revision 6 | Revision 5 → Revision 6 |
|---|---|---|
| Clauses changed | 1, 2, 3, 4, 5, 6, 8, 10, 13, 14, 15, 16, 18, 19, 20, 21, 22, 23, 24 | The same clause set, with Phase 5.11 changes only |
| Acceptance process | Aligned to all mandatory deliverables, all Acceptance Criteria, all applicable Definition of Done, exceptions and story-level procedure | Updated for Phase 5.11 acceptance text |
| Payment schedule | M1–M5 triggers aligned; names, order, amounts and percentages unchanged | Same trigger-only changes |
| Schedules | Schedule 6 added; Schedules 1, 2, 4 and 5 synchronised | Schedule 6 added; Schedules 1, 2, 4 and 5 synchronised |
| Structured fields | `acceptance_process`, `data_protection`, `intellectual_property`, `termination`, `change_control` synchronised | Same |
| Effective date / blueprint fields | `effective_date` null until signature; `effective_date_basis`, `schedule_basis`, `blueprint_id`, `blueprint_version`, `blueprint_sha256` added | Same |
| Compliance notes | Synchronised for works council, liability, financial reporting, warranty, governing law, notification and effective date | Same |
| Commercial terms | EUR 120,000; six payments 18/24/30/18/24/6k; 15/20/25/15/20/5% = 100%; pro-rata methodology and caps preserved | Same |

The diff file also contains the Revision 5 → Revision 6 Clause 6 unified diff and the Schedule 6 identity. The final PDF was rendered from the audited Revision 6 candidate; the historical Revision 5 candidate PDF is unchanged.

## 5.11F(5) — Comparable audit results under unified rules and reporting correction

### Reporting correction (does not overwrite history)

The Phase 5.10 audit report's comparison table reported Revision 4 using the saved historical figures **quality 0.7895 / 0 blocking** and noted that the historical `PASS` label was not a Phase 5.8A document-quality PASS. That row must not be read as the comparable unified-rule result. The Phase 5.8D deterministic reprocessing of Revision 4 (`docs/fin-509/phase5.8d-reprocessed-rev4.json`, SHA-256 `767089e9d7c5d5b02a01771cf8c188d8cd4194094a402ae2d00cec05f958a44f`) records the comparable **Phase 5.8A/5.8B diagnostic result** for Revision 4 as:

- audit execution **PASS**; document quality **FAIL**;
- **quality score 0.0**; **4 blocking findings**; 7 findings total;
- candidate acceptance **REJECTED**; human approval **NOT_REQUESTED**; publication **NOT_ELIGIBLE**.

The 5.8D diagnostic's `calibration_5_8a_only` layer shows the older 0.7895/0-blocking view, but the final unified programmatic verdict is 0.0/4 blocking and is the comparable result used here. The saved Revision 4 row, its reports and the Phase 5.8D file were **not modified**. Phase 5.10's historical comparison remains readable as originally written; this correction adds the missing comparable 5.8D figures.

### Audit results table

| Revision / audit | Audit execution | Document quality | Quality | Grounding | Hallucination | Findings (blocking/advisory) | Candidate acceptance |
|---|---|---|---|---|---|---|---|
| Revision 1 (saved) | legacy degraded audit | legacy FAIL | 0.2 | 0.6316 | 0.0 | 8 (2/6) | parent |
| Revision 4 (historical row / 5.8D diagnostic) | PASS (5.8D) | FAIL | **0.0** | 0.7895 | 0.0 | 7 (**4** blocking / 3 advisory) | REJECTED |
| Revision 5 (5.10 fresh) | PASS | FAIL | 0.5 | 0.7895 | 0.0 | 6 (1/5) | REJECTED |
| Revision 6 audit 1 (pre-fix candidate) | PASS | FAIL | 0.55 (raw 0.46) | 0.7895 | 0.0 | 4 (1/3) | REJECTED |
| Revision 6 audit 2 (final audited candidate) | PASS | FAIL | 0.50 (raw 0.62) | 0.7895 | 0.0 | 5 (1/4) | REJECTED |

### Rules and classification consistency

The severity policy remains **5.8B-1**, the audit-status rules remain **5.8A-1**, and Candidate Acceptance is unchanged. Findings classification for the Phase 5.10 six-finding set remains: one persisting (LG-3 gate), four newly detected existing issues and one introduced Clause 6 regression. Revision 6 does not reclassify or rewrite those historical labels. The audit-1 and audit-2 findings are recorded separately with their own severities after calibration; neither audit was allowed to set approval or publication eligibility. A document-quality FAIL is recorded even where execution is PASS.

### Fixed text defect vs open commercial decision vs open legal confirmation

| Phase 5.10 finding | Fixed text defect? | Open commercial decision? | Open legal confirmation? |
|---|---|---|---|
| 1 — LG-3 liability caps | Yes: unconfirmed marker removed; commercial confirmation and legal review separated | **Closed for the demo** by OD-7 commercial confirmation; no amount approval is claimed | **Yes:** qualified legal review of applicability remains pending; signature blocked |
| 2 — Clause 13 works council | Yes: agreement/conciliation/non-applicability gate and usage-analytics block added | No | **Yes:** LG-4 Customer-specific agreement, decision or legally reviewed justification |
| 3 — Blueprint attachment | Yes: full Schedule 6, ID/version/SHA, references and change control added | No | No legal approval is asserted for the technical Blueprint |
| 4 — Clause 6 acceptance/DoD | Original material-criteria text defect fixed | **Yes:** product-owner acceptance vs milestone deemed acceptance still needs an owner decision or Blueprint revision; availability/service-credit and payment-allocation questions are also owner decisions | No new legal gate in this finding |
| 5 — Clause 10.2(b) notification | Yes: immediate notification, 24-hour maximum and lawful resumption | No | No |
| 6 — Effective date | Yes: null until signature, basis fields, relative-week schedule and date-change rule | No | No |

The audits also raised new issues that are not among the six: audit 1's four findings (DoD/acceptance, legally required retention on erasure, direct data-subject-request forwarding, availability/service-credit ambiguity) and audit 2's five findings (DoD/acceptance, availability vs Blueprint REL-3, Clause 10.2(h) audit rights, Clause 4.6(d) shared/external/disputed-cause payment fallback, and Clause 23.3 success-report fee on convenience termination). The audit-1 issues were addressed in the fixed candidate and re-audited; the fourth was clarified with a no-credit fallback. Audit 2 then identified the remaining owner-level questions, including the blocking Clause 6.9/Definition-of-Done conflict and the availability/REL-3 conflict.

### Audit archive

| Artifact | SHA-256 / note |
|---|---|
| Audit 1 result | `docs/fin-509/phase5.11-audit-result.json`, SHA-256 `35688de1fd6396e69bc9cd20241503a32044bddb8ab665a448dc6b38f05e7156` |
| Audit 2 result | `docs/fin-509/phase5.11-audit-result-2.json`, SHA-256 `dc782d9ef57a330f3f820ecf163f5edec997ec9a3db75db5dfc3a492f4568612` |
| Audit 2 input | `docs/fin-509/phase5.11-revision-6-audit2-input.json`, SHA-256 `55ec15e277b0b9bf933a2641b8e92f5895b919ed0bbfdedbf1db2ace2b33635b` |
| Audit 1 input | File superseded during fix preparation; its SHA-256 values (`input_artifact_sha256`, `input_document_sha256`) and full raw response remain in audit 1 result. No historical revision row or report was changed. |
| Raw Critic response / normalization / calibration / deterministic checks / five statuses | Archived under `raw_structured_response`, `normalization`, `calibration`, `deterministic_checks`, `statuses` and `audit_report` in both result files |
| Audit lineage | `docs/fin-509/phase5.11-audit-lineage.json` |

## 5.11F(6) — Regression tests and commercial integrity

- **Ruff:** full-repository check passed (`ruff check`).
- **Full pytest:** `1830 passed, 36 skipped` with `pytest tests/ -o addopts="" -q`. Local-saved-data tests are guarded by `skipif`; deterministic tests are not weakened.
- **New regression coverage:** `tests/test_phase511_revision.py` and `tests/test_phase511_saved_run.py` cover Clause 3/6/Blueprint/DoD/payment-trigger consistency, commercial confirmation vs legal review, the production usage-analytics block, effective date before/after signature and historical date parsing, Blueprint versioning and invalidation, all six appendices in the PDF and Markdown, previously resolved defects, owner-decision links, audit follow-up fixes, persisted Revision 6 lineage, historical integrity and budget consistency.
- **Commercial integrity:** total contract value EUR **120,000**; six payments **18,000 / 24,000 / 30,000 / 18,000 / 24,000 / 6,000**; percentages **15/20/25/15/20/5 = 100%**; payment names and order unchanged; pro-rata methodology and 15-Business-Day notice preserved; caps **EUR 120,000 general / EUR 240,000 data protection and transfers / EUR 240,000 confidentiality and IP** unchanged; unlimited-liability and no-double-recovery rules preserved; **0 unauthorised changes**. Schedule 6 technical thresholds are checked separately against the approved Blueprint rather than treated as commercial terms.
- **Historical integrity:** Revision 1–5 rows, the nine answers and all Phase 5.9/5.10 artifacts are unchanged; Revision 5 remains rejected; Revision 1 remains the working revision. The run row remains `awaiting_approval`, `current_version = 1`, `cost_usd = 1.997427`; operations/decisions counts were not edited by the audit or finalisation.

## 5.11F(7) — Actual costs and remaining budget

| Item | Value |
|---|---|
| Phase 5.11 cap | **$3.00** (within the existing $24 total for Phase 5.11) |
| Deterministic preparation / evidence / indexing | $0.00 (no paid call) |
| Audit 1 (`phase511-audit-1`) | $0.069923 — 55,743 prompt / 2,836 completion tokens; pre-call max guard $0.287668 |
| Audit 2 (`phase511-audit-2`) | $0.067697 — 56,516 prompt / 2,614 completion tokens; pre-call max guard $0.290243 |
| Phase 5.11 total spent | **$0.137620** |
| Phase 5.11 remaining | **$2.862380** |
| Overall approved spend after Phase 5.11 | **$13.759397** |
| Overall approved remaining | **$10.240603** |
| Legal calls | 0 additional |
| Full document regeneration | 0 |
| Additional audits used / authorised | 1 / 2 (one authorised additional audit remains unused) |

Both pre-call checks confirmed the input size, model price and worst-case cost fit the remaining Phase 5.11 cap and the overall approved budget before each call. No budget was spent re-auditing an unchanged state. The unused additional audit is not spent.

## 5.11F(8) — Genuinely remaining legal questions and owner decisions

### Legal questions / gates still open

1. **LG-1 — sub-processor authorisation.** No sub-processor is authorised. Prior written Customer approval with legal name, location, purposes, data categories and authority is required before any sub-processor handles Customer Personal Data.
2. **LG-2 — AI Act risk classification and production approval.** The classification, responsibility allocation, mandatory blocker closure and written Customer Compliance Lead confirmation with qualified legal specialist involvement remain outstanding; production remains blocked.
3. **LG-3 — liability-cap legal applicability.** Commercial parameters are confirmed by the synthetic owner for this demo only; qualified legal review of applicability remains pending and signature eligibility is blocked until mandatory conditions are met.
4. **LG-4 — works council.** The Customer must provide the applicable Works Council agreement, conciliation-committee decision or documented and legally reviewed non-applicability justification; usage analytics remain disabled in production until then.
5. **Warranty and statutory limitation interaction.** The 90-day contractual Warranty Period and severity-based fix times are confirmed commercial terms for the demo; qualified legal review of statutory rights and limitation periods remains pending.
6. **Governing law and mandatory-law applicability.** German law and Berlin court jurisdiction are demo parameters subject to mandatory law; legal review of applicability remains pending.
7. **Customer DPO approval of the Article 30 register and retention schedule.** These remain contractual deliverables with the agreed review/approval procedure; Customer DPO approval is not simulated.

### Owner decisions still required (not legal gates, not safely fixable by engineering alone)

1. **Definition of Done vs deemed acceptance.** Audit 2's blocking finding: the Definition of Done requires product-owner acceptance of each story in the milestone demo, while Clause 6.9 permits a story-level decision after the demo and treats silence as acceptance. This requires an authorised, versioned Blueprint change or a revised acceptance procedure. The previous audit-1 attempt to add a story-level procedure did not resolve the conflict.
2. **Availability target.** Clause 18.2/Schedule 4 and Blueprint REL-3 disagree on whether 99.5% is a binding default or requires Customer confirmation. A Customer confirmation or an authorised Blueprint reconciliation is required.
3. **Clause 4.6(d) payment allocation.** For shared, external or disputed causes, a Steering Committee resolution deadline and an objective fallback allocation or independent determination for the EUR 6,000 report payment are required; undisputed amounts remain payable.
4. **Clause 23.3 success-report fee on convenience termination.** The contract should state the amount payable for a compliant report delivered before termination and an objective pro-rata or other basis for report work in progress, with no double recovery.
5. **Service-credit confirmation.** The service-credit terms now have an explicit no-credit fallback until written Customer confirmation; the confirmation itself remains outstanding.

**No further live cycle was run.** Revision 6 remains rejected, Revision 1 remains working, and no approval or publication was requested. The next step is an owner decision on the items above (and, where applicable, an authorised Blueprint revision), not another Critic audit of the same state.
