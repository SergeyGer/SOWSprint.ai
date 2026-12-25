# Phase 5.10 audit report — Revision 5

**Synthetic demonstration policy — not real legal advice.** This report covers the synthetic `run-0627ffc6a2ac` demonstration only. It does not approve any liability figure, authorise production AI use, replace qualified legal advice or simulate a customer confirmation.

**Run `run-0627ffc6a2ac` · working Revision 1 · Revision 5 audited once and rejected · Human approval NOT_REQUESTED · Publication NOT_ELIGIBLE**

**Bottom line.** Phase 5.10A added and verified the official German works-council source (§ 87 BetrVG, in particular Abs. 1 Nr. 6), the official GDPR Article 30 and Article 5(1)(e)/(2) passages, and Rome I Article 3, and bound them to the Revision 5 evidence set. The single controlled fresh audit of the prepared Revision 5 completed (execution PASS) but failed document quality with **6 findings (1 blocking, 5 advisory)**; quality score **0.5**, grounding **0.7895**, hallucination **0.0**. Candidate Acceptance rejected. The high-severity unconfirmed-liability-cap finding is a mandatory owner/legal gate (LG-3), so no deterministic repair or additional audit was run. Revision 5 was persisted as **rejected** with parent Revision 1 and the correct audit lineage; **Revision 1 remains working**. Phase 5.10 spend was **$0.054520** of the **$3.00** cap; overall remaining budget is **$10.378223**.

No Legal call, no full regeneration, no automatic repair cycle, no verifier, no Jira/Notion/Film call, no provisioning, no customer contact and no approval/publication occurred. External writes: 0.

## 1. Comparison — Revision 1 / Revision 4 / Revision 5

| Revision | Row status | Working? | Audit execution | Document quality | Quality | Grounding | Hallucination | Findings (blocking/advisory) | Candidate acceptance | Notes |
|---|---|---|---|---|---|---|---|---|---|---|
| Revision 1 | audited | yes (working) | legacy degraded audit | legacy FAIL (8 findings) | 0.2 | 0.6316 | 0.0 | 8 (2/6) | parent / not applicable | Saved historical audit; remains the working document because Revision 5 was rejected. |
| Revision 4 | rejected | no | historical PASS label (legacy) | FAIL (7 findings) | 0.7895 | 0.7895 | 0.0 | 7 (0/7) | historical REJECTED; 5.8D diagnostic accepted under 5.8A rules but the row is unchanged | All 7 specific Revision 4 defects are resolved as worded in the fresh audit. The historical PASS label is not a Phase 5.8A document-quality PASS. |
| Revision 5 | rejected | no | PASS | FAIL | 0.5 | 0.7895 | 0.0 | 6 (1/5) | REJECTED | Fresh Phase 5.10 audit; evidence-prepared candidate; 0 additional audits; 0 deterministic fixes applied. |

The Revision 1 audit is degraded in the saved history. This report does not rewrite it. Revision 4 remains a rejected historical candidate. Revision 5 is the candidate audited in Phase 5.10.

## 2. Audited inputs, ids and SHA-256

| Item | Id / SHA-256 | Where |
|---|---|---|
| Audit id | audit-e643dfa6dafd71cf | This audit |
| Snapshot hash | d4bbbc1d326b04b667dc7c2c32c2b9efc495d8d3547ba5df745aa61d48cea84b | Revision 5 snapshot |
| Audited document | cd0473307c9027ffe06ffa92684d9786a9fa303ffdb41b7d6f3ffdf1105372e2 | Document passed to the Critic |
| Audited input artifact file | 70d8dfa5bbb7aa48cf7890ca30f0e9d22fe81b73a9fe7455cb4c034d3eb182c2 | ``phase5.10-revision-5-audited-input.json`` |
| Evidence block | 0d11ef1c340c3e065c0e780a644d4e045b932390112c0debb9f00442ada57c91 | ``phase5.10-evidence-block.txt`` |
| Prepared Critic prompt | 02c0fa30f8ab87d12d1b093243cc809bf16c583c1ddd673d413b31ec97407a14 | Includes the JSON-schema hint |
| Blueprint | e456fe3bc03d8830156e1df0f9c29433f69f233b5b76b93ad283a4a7b91818b2 | The technical blueprint used for conformance |
| Phase 5.9 plan | 18b88313a9fc403d / 17e676e365e4efe36778297c43f6b3121efee8d73dd4b26eb9c8f5dadea33953 | Plan hash / plan JSON hash |
| Revision 1 document | bdd79648779d611780a0f9a048d793a13fac91cf76677e1ec50d3667cbf2a55a | Saved parent |
| Revision 1 audit | 172da8bdbceb908c871bf42c47d77728fffa2befa5f5839931e0ef6b412eb349 | Saved parent audit |
| Revision 1 snapshot / audit id | d9fbbed1180ec8612d4042b20108786bc8f5ab91042811abc170b1031c0d12b4 / audit-f066654e7476edcb | Parent lineage |
| Revision 4 document | f1477c2aaab178e769f1af953b1b5324634e4cb09bf13128d1a296a456001517 | Historical rejected candidate |
| Revision 4 audit | ac92ff005ccd7951f24080d21f03408277881207e68b5b5dec8f3033be0143cd | Historical rejected candidate |
| Revisions 1–4 snapshot | 517fc2d498305cf9a76f46fabe17f93b8e7dbe64e5232082b398e8ba7167e42d | Before and after identical |
| Nine answers snapshot | 2607174496ce848b2d52f2669416f30ee3e6eca5cf23035676369a76e32bc0a1 | Before and after identical |
| Official sources file | 40a3435ba656fe669862462437fd4779627abf134c0b2770abfdae6857cd7889 | ``data/corpus/phase510_official_sources.json`` |
| Source verification | cf39d355cc6015934851c4574ca9fbc7eb51218c3595a79fd2d190c6abcd0ce6 | ``phase5.10-source-verification.json`` |
| Phase 5.9 candidate JSON | da30d3c5d72b33eef1919873ff6fa7ac6a557d36329b1582b8abaf1dfc20fa05 | Preserved, unchanged |
| Phase 5.9 candidate PDF | 81a85c440b8efd3985c2dd1d4424273f406efed5c4c272d3ee3ee378e89df5c4 | Preserved, unchanged |
| Audit result JSON | 6eaabca3c9e263b03eb18c2500bc645707cd870a9cdba6d52ba29d8d7d1778bc | ``phase5.10-audit-result.json`` |
| Final Revision 5 PDF | b069b8f31fd33a12aa2f31ce703ff48092d0c4bad72e56088e2a6392769188b2 | ``phase5.10-revision-5-final.pdf`` |
| 5.10 input PDF | 8388d1e661828cf29e1c858bc1d9b9eb8f499ba57ed2034c3db21182515fa656 | ``phase5.10-revision-5-audited-input.pdf`` |

The audit call recorded **42,320 prompt tokens** and **2,440 completion tokens** for the final response (one ledger call; no retry). The audit ids and snapshot hash in the stored Revision 5 row match the audit result.

## 3. Raw Critic verdict, calibration and deterministic checks

### Raw / calibrated / final verdict

| Layer | Passed | Quality | Findings | Blocking | Grounding | Hallucination |
|---|---|---|---|---|---|---|
| Raw Critic (before normalization/calibration) | False | 0.38 | 6 | 3 | 1.0 | 0.0 |
| Calibrated final (Phase 5.8B severity rules) | False | 0.5 | 6 | 1 | 0.7895 | 0.0 |
| Phase 5.8A execution / document-quality | execution PASS | 0.5 | 6 | 1 | 0.7895 | 0.0 |

The raw response had 3 blocking findings before calibration. After Phase 5.8B calibration, only the unconfirmed-liability-limit finding remains blocking; the other high labels were downgraded to medium under the advisory-category ceiling. The final programmatic verdict is **FAIL** and `passed` is false. The raw structured response is reproduced in Appendix A.

**Normalization.** Five finding locations were normalized from sub-clause references to clause numbers before calibration: `13.5` → `13`, `1.4–1.5; 2.3; 23.3` → `1; 2; 23`, `6.2–6.4` → `6`, `10.2(b)` → `10`, and `effective_date; 1.1; assumptions_and_dependencies` → `effective_date; 1; assumptions_and_dependencies`. The raw locations remain visible in Appendix A.

### Severity calibration decisions

| Location | Category | Before | After | Action | Rule |
|---|---|---|---|---|---|
| 22; Schedule 5 | commercial_risk | high | high | retained | unconfirmed_liability_limits |
| 13 | compliance_gap | high | medium | downgraded | advisory_category_ceiling |
| 1; 2; 23 | ambiguity | high | medium | downgraded | advisory_category_ceiling |
| 6 | scope_drift | medium | medium | retained | blocking_category |
| 10 | compliance_gap | medium | medium | retained | advisory_below_ceiling |
| effective_date; 1; assumptions_and_dependencies | ambiguity | medium | medium | retained | advisory_below_ceiling |

Calibration record: judge findings 6, judge blocking 3, judge quality 0.38, measured grounding 0.7895, findings after calibration 6, blocking after calibration 1. Severity rule version: `5.8B-1`.

### Deterministic checks

| Check | Status | Added findings | Result |
|---|---|---|---|
| blueprint_conformance | completed | 0 | PASS |
| schedule_completeness | completed | 0 | PASS |
| phase510_phase59_targeted_validation | completed | 0 | PASS |
| phase510_phase59_target_coverage | completed | 0 | PASS |
| phase510_phase510_evidence_targets | completed | 0 | PASS |
| phase510_commercial_integrity | completed | 0 | PASS |
| phase510_recurrence_control | completed | 0 | PASS |
| phase510_compliance_notes_consistent | completed | 0 | PASS |
| phase510_evidence_provenance | completed | 0 | PASS |
| phase510_pdf_consistency | completed | 0 | PASS |
| phase510_model_validation | completed | 0 | PASS |

The canonical Critic checks are `blueprint_conformance` and `schedule_completeness`. The Phase 5.10 mandatory checks are the Phase 5.9 target validation and target coverage, the Phase 5.10 evidence targets, commercial integrity, recurrence control, compliance-note consistency, official-source provenance, PDF consistency and model validation. All completed; **all mandatory checks passed**. No check added a finding or errored.

## 4. Separate status fields

| Field | Value | Meaning |
|---|---|---|
| `audit_execution_status` | PASS | The audit process completed; all mandatory deterministic checks ran and no mandatory check errored. |
| `document_quality_status` | FAIL | The audited document still has active findings; document quality is not PASS. |
| `candidate_acceptance_status` | REJECTED | The candidate is rejected under the current Candidate Acceptance rules and the audit-pass precondition. |
| `human_approval_status` | NOT_REQUESTED | Human approval was not requested. |
| `publication_eligibility` | NOT_ELIGIBLE | Publication is not eligible; no approval was granted. |

The legacy single `audit_status` is **FAIL**, `passed` is **False**, and the final programmatic verdict is **FAIL**. Positive execution never grants approval or publication.

## 5. Quality score, grounding, hallucination and finding counts

| Metric | Value |
|---|---|
| Quality score | 0.5 |
| Raw quality score (judge) | 0.38 |
| Grounding ratio (measured) | 0.7895 |
| Hallucination score | 0.0 |
| Findings | 6 |
| Blocking findings (HIGH/CRITICAL after calibration) | 1 |
| Advisory findings | 5 |
| Checked clauses | 24 |
| Unsupported citations | 0 |

The quality score is the Phase 5.8A derived score: 1.0 minus the calibrated finding penalties, capped by the measured grounding ratio. The score is below the unchanged 0.72 threshold. The hallucination score is 0.0 and the audit found no fabricated citation ids.

## 6. The seven Revision 4 findings — fresh-audit outcome

| Finding | Location | Phase 5.9 target | Fresh-audit outcome |
|---|---|---|---|
| F-1 | 15 | P58-05 high-risk production gate | Resolved as worded; no fresh finding at 15. |
| F-2 | 10 | P58-02 return/deletion | Resolved as worded; no fresh finding on return/deletion. |
| F-3 | 10 and Schedule 3 | P58-03 sub-processors | Resolved as worded; no fresh finding on sub-processors. |
| F-4 | 4 | P58-01 long-stop | Resolved as worded; no fresh finding on the long-stop. |
| F-5 | 22 and Schedule 5 | P58-06 unconfirmed liability limits | The specific Revision 4 wording defect is resolved (caps now marked not agreed operative terms). The LG-3 gate remains OPEN and is re-reported as a related HIGH finding at 22; Schedule 5. The tracker records the specific Revision 4 finding as resolved. |
| F-6 | 14 | P58-04 one-month deadline | Resolved as worded; no fresh finding on the deadline citation. |
| F-7 | Compliance notes: EU AI Act flag | P58-07 notes synchronisation | Resolved as worded; no fresh finding on the AI Act note. |

All seven Revision 4 findings are **Resolved** by the tracker as worded. The fresh audit nevertheless reports six findings (section 7). The LG-3 liability gate is the exception to a clean overall result: it is an open owner/legal decision, not a failed fix of the Revision 4 wording.

## 7. Classification of the six remaining findings by actual origin

| # | Location | Severity / category | Finding | Automated origin (Rev 1) | Reviewed origin |
|---|---|---|---|---|---|
| 1 | 22; Schedule 5 | high / commercial_risk | The liability caps are expressly not agreed operative terms until separately confirmed. Signing without that confirmation could leave both parties exposed to uncapped liability or disputes over the applicable limits. | newly_detected_existing | persisting (LG-3 gate) |
| 2 | 13 | medium / compliance_gap | The production gate permits usage analytics after evidence of consultation alone, even where works-council co-determination applies. Consultation is not necessarily the required agreement or substitute conciliation deci… | newly_detected_existing | newly_detected_existing |
| 3 | 1; 2; 23 | medium / ambiguity | The SOW makes the Blueprint's story criteria, Definition of Done and story points central to acceptance, fixed-price scope and termination payments, but does not identify a version or attach it as a schedule. A party co… | newly_detected_existing | newly_detected_existing |
| 4 | 6 | medium / scope_drift | Acceptance requires only material criteria to pass and permits acceptance with minor defects, whereas the Blueprint's Definition of Done requires every story acceptance criterion to pass. The Vendor could argue for mile… | persisting (uncertain match) | introduced_regression |
| 5 | 10 | medium / compliance_gap | The processor may wait up to 24 hours to inform the controller of an instruction it considers unlawful, rather than informing it immediately as stated in the supplied processor-obligation evidence. | newly_detected_existing | newly_detected_existing |
| 6 | effective_date; 1; assumptions_and_dependencies | medium / ambiguity | The structured effective date is fixed at 23 December 2026, while the SOW defines it as the last signature date. In this pre-signature audit, the competing dates could alter week-based dependencies and milestone deadlin… | newly_detected_existing | newly_detected_existing |

**Reviewed counts for the six remaining findings:** persisting 1 (the LG-3 gate), newly detected existing 4, introduced regression 1. The seven Revision 4 findings are resolved (section 6).

**Why the reviewed labels differ from the automated classifier.** The automated 5.9C1-style classifier reports one persisting (Clause 6, uncertain match) and five newly-detected-existing findings. After review: (a) Clause 6's specific “material criteria / minor defects” wording did not exist in Revision 1; it was introduced by the answer-driven Clause 6 edit (clar-323b, clar-ad69) and conflicts with the Blueprint's Definition of Done requiring all criteria to pass. The earlier Revision 1 Clause 6 finding concerned business use as acceptance, which is fixed, so this is an introduced regression. (b) The liability-cap gate (LG-3) was already open in Phase 5.9 and Revision 4 flagged the unconfirmed caps; the specific Revision 4 wording defect is fixed, but the gate itself persists and is now expressed as a high finding. (c) The other four findings are pre-existing conditions (Clause 13.5 gate, the unattached Blueprint, Clause 10.2(b), the fixed effective date) that the earlier audits did not report.

## 8. Open human-decision questions vs engineering issues

### Human / legal decisions (not simulated)

1. **LG-3 — liability caps (HIGH; the stop trigger).** Clause 22 and Schedule 5 expressly state that the caps are not agreed operative terms until confirmed. The fresh finding is that signature without confirmation could leave the parties with uncapped liability or a dispute over the applicable limits. Requires written Customer confirmation of each cap and qualified legal review. No amount was approved or changed.
2. **LG-4 — works council.** The BetrVG § 87(1) No. 6 source is now in the approved corpus and cited in Clause 13.5, but LG-4 remains open. The fresh finding says the current gate permits usage analytics after “evidence of consultation” alone; where co-determination applies, § 87 provides for agreement and, failing that, a conciliation-committee decision. The Customer must provide the applicable works-council agreement, substitute decision, or a legally reviewed determination that co-determination does not apply. The source does not close LG-4.
3. **Clause 6 acceptance vs the Blueprint's Definition of Done.** The customer-confirmed answers (clar-323b and clar-ad69) require all mandatory deliverables and all material acceptance criteria to be satisfied and permit minor defects to be recorded without preventing acceptance. The Blueprint's Definition of Done requires all acceptance criteria of the story to pass. The Customer must reconcile these two confirmed inputs. This is a Customer decision, not a deterministic drafting fix.
4. **LG-1 sub-processor authorisation and LG-2 AI risk classification / production approval** remain open from Phase 5.9. The fresh audit did not report a sub-processor or high-risk production-gate finding (Revision 4 F-1 and F-3 are resolved as worded), but the owner decisions and specific Customer approvals are still outstanding. Production and sub-processor processing remain blocked; no approval is simulated.
5. **Warranty / limitation legal review.** BGB §§ 434, 437, 634 and 634a were checked and not added: the 90-day period, severity-specific fix times and exclusions are contractual, and their interaction with the statutory limitation period requires qualified legal review.
6. **Governing-law confirmation.** Rome I Article 3 now supports the choice-of-law clause, but the Customer's written confirmation under Clause 24.4 and the mandatory-law questions under Article 3(3)–(4) remain open. No Customer confirmation is simulated.

### Engineering / document-control issues

1. **Clause 10.2(b) — 24-hour notice vs “immediately”.** The cited processor-obligation evidence 881f0c3b186b says the processor shall “immediately inform” the controller. Clause 10.2(b) is byte-identical between Revision 1 and Revision 5 and allows 24 hours. A deterministic text correction is available (`immediately, and in any event within 24 hours`) but was **not applied** because the audit cannot pass while LG-3 is open and the stop rule was triggered.
2. **Effective date vs last-signature date.** The structured `effective_date` is fixed at 2026-12-23, while Clause 1.1 defines the Effective Date as the last signature date. A deterministic correction is available (remove the fixed date until execution, or derive it after last signature), but was **not applied** for the same stop reason.
3. **Blueprint attachment / versioning.** The Blueprint is referenced throughout but is not attached as a numbered schedule. The fresh finding asks for the complete agreed Blueprint to be attached, versioned and approved. This is a document-control fix plus a Customer confirmation, not a deterministic text edit.
4. **Financial-reporting controls evidence gap.** HGB §§ 238 and 257 were checked; they establish a merchant's bookkeeping and record-retention duties and do not support the platform's monthlyreconciliation, variance, audit-trail or export-reproducibility controls. The gap remains explicit in the compliance notes. The Customer remains responsible for its accounting judgements and financial statements.
5. **Article 30 register and retention schedule deliverables.** The normative basis is now supported by the official GDPR sources, but the actual register and schedule remain Vendor deliverables requiring the Customer DPO's written approval. That approval is not simulated.

### Why no additional audit was run

The high-severity liability-cap finding is a mandatory owner/legal gate (LG-3). It cannot be repaired by deterministic editing, and confirming or changing the caps is expressly outside this authorisation. Applying the two concrete deterministic text fixes (Clause 10.2(b) and the effective date) would not have made the audit pass while LG-3 remained open, and would have consumed budget without progressing acceptance. The stop rule therefore applies: no additional audit (0 of the permitted 2) and no deterministic fix was applied. The audited candidate is persisted as rejected, as required.

## 9. Implementation of the nine answers and six owner decisions

All **9/9** stored customer answers are unchanged and remain applied. The clarification store still has exactly nine rows for this run, all `answered`; the controlled audit created no new clarification requests. All **6/6** synthetic owner decisions remain applied. No answer or owner decision was edited, answered, simulated or withdrawn.

| # | Answer id | Location | Status | Answer SHA-256 (prefix) | Applied |
|---|---|---|---|---|---|
| 1 | clar-2f49050f177f1b51 | 20, 23 | answered | 69c2d9c2cef1… | yes |
| 2 | clar-323b50ff0748e6ea | 6 | answered | a47cc2b45b99… | yes |
| 3 | clar-9bbfd39d702b5748 | 2, 13, 14; Schedule 2 | answered | e871bbecd694… | yes |
| 4 | clar-afed73dfe80e95a5 | 19 | answered | c736b0c6b4fa… | yes |
| 5 | clar-ad69c1e5bea8c09c | 3, 6 and payment_schedule | answered | e7b010ad9f9e… | yes |
| 6 | clar-80d62c766a0c9674 | 2 and 3 | answered | 8265c2389e5f… | yes |
| 7 | clar-cc97f81c4a5bbb0d | 4 | answered | 6ccfff130875… | yes |
| 8 | clar-cfe3a5c23ef78b56 | 20 | answered | bba164ddcd90… | yes |
| 9 | clar-0ebadc4b9000ef47 | 4 | answered | bd995b1f43ac… | yes |

| ID | Owner decision | Category | Human / legal gate | Applied |
|---|---|---|---|---|
| OD-1 | Sub-processors (Clause 10 + Schedule 3) | legal_confirmation_and_technical_fix | Customer prior written approval of each named sub-processor, with its legal name, location, purposes, data categories and authority. No approval is simulated. | yes |
| OD-2 | Return/deletion (Clause 10.2(g)) | technical_fix | None for this technical step | yes |
| OD-3 | AI production gate (Clause 15.6) | legal_confirmation_and_technical_fix | AI risk classification, responsibility allocation and written Compliance Lead confirmation with qualified legal specialist involvement. Production remains blocked until then; no approval is simulated. | yes |
| OD-4 | Liability caps (Clause 22, Schedule 5, REL-5) | commercial_confirmation_pending_and_legal_review | Written Customer confirmation of each cap and qualified legal review. The caps remain proposed limits in this candidate; no confirmation is simulated. | yes |
| OD-5 | Clause 4 — both stored clarifications | commercial_decision_applied_technically | None for this technical step | yes |
| OD-6 | Clause 14 + Compliance Notes | technical_fix_and_evidence_completeness | German works-council evidence or recorded decision under Clause 13.5 remains with the Customer; the local corpus contains no such source. AI classification remains pending story AI-1. | yes |

**OD-6 note.** The OD-6 human-gate wording records the Phase 5.9 state, when the corpus had no works-council source. Phase 5.10A has now added the verified BetrVG § 87 source; LG-4 remains open because Customer-specific works-council evidence or a recorded, legally reviewed decision is still required. The added source does not close LG-4.

The fresh Clause 6 finding is not a failure to apply clar-323b or clar-ad69. Both answers are applied verbatim; their requirement (material acceptance plus minor-defect tolerance) conflicts with the Blueprint's Definition of Done. The Customer must reconcile the two confirmed inputs.

### Normative source bindings

| Normative source | Official citation | Clause | Status |
|---|---|---|---|
| BetrVG § 87 — Works Council Co-Determination Rights (Mitbestimmungsrechte) | BetrVG § 87 Abs. 1 Nr. 6 | 13 | verified and cited |
| GDPR Article 30 — Records of Processing Activities | Regulation (EU) 2016/679, Article 30 | 14 | verified and cited |
| GDPR Article 5 — Storage Limitation and Accountability | Regulation (EU) 2016/679, Article 5(1)(e) and 5(2) | 14 | verified and cited |
| Rome I Article 3 — Freedom of Choice of Law | Regulation (EC) No 593/2008, Article 3 | 24 | verified and cited |
| EU AI Act (Regulation (EU) 2024/1689) passages in the approved corpus | Regulation (EU) 2024/1689 (available corpus passages) | 15 | available and partially cited; risk classification remains undetermined (AI-1) |
| GDPR / processor and DPA passages in the approved corpus | Regulation (EU) 2016/679 (available corpus passages) | 10-12, 14, 17 | available and cited where relevant |

## 10. Financial integrity, no unauthorised changes, spend and budget

**Commercial integrity: PASS. Unauthorised changes: 0.** The EUR 120,000 total, the six payments EUR 18,000 / 24,000 / 30,000 / 18,000 / 24,000 / 6,000, the 15/20/25/15/20/5 percentages summing to 100%, the payment names and order, the pro-rata methodology, the payment triggers, the liability amounts and the service-credit amounts are unchanged from Revision 1. The Phase 5.10A evidence edits changed only evidence text, citations, retrieved evidence ids, compliance notes and candidate metadata; no commercial term changed.

| Commercial check | Result | Detail |
|---|---|---|
| six_payments | PASS | count=6; percentages=[15.0, 20.0, 25.0, 15.0, 20.0, 5.0]; amounts-from-names=[18000, 24000, 30000, 18000, 24000, 6000] |
| percentages_sum_100 | PASS | sum=100.0 |
| total_value_eur_120000 | PASS | Schedule 1 total_eur=120000; schedule amounts=[18000, 24000, 30000, 18000, 24000, 6000]; name amounts=[18000, 24000, 30000, 18000, 24000, 6000] |
| schedule1_amounts_and_percentages_match_payments | PASS | schedule amounts=[18000, 24000, 30000, 18000, 24000, 6000]; schedule percentages=[15, 20, 25, 15, 20, 5] |
| amounts_equal_percentage_of_total | PASS | pairs=[(18000, 15.0), (24000, 20.0), (30000, 25.0), (18000, 15.0), (24000, 20.0), (6000, 5.0)] |
| payment_names_and_order_preserved | PASS | payment names and order are identical to Revision 1 |
| payment_non_trigger_fields_preserved | PASS | all non-trigger payment fields byte-identical |
| payment_trigger_mechanics_present | PASS | M1–M5 triggers remain acceptance-bound; the report trigger remains Clause 4/4.6-bound |
| clause_7_total_value | PASS | Clause 7.1 and the executive summary state EUR 120,000 |
| liability_caps_unchanged | PASS | Schedule 5 cap values are unchanged from Revision 1 |
| clause_22_liability_amounts_unchanged | PASS | Clause 22 monetary figures unchanged |
| service_credit_amounts_unchanged | PASS | Clause 18.8 and Schedule 4 service-credit amounts unchanged |
| currency_eur_only | PASS | no non-EUR monetary amount; currency field unchanged/absent |
| distinct_eur_amounts_unchanged | PASS | parent=[40, 500, 3000, 6000, 18000, 24000, 30000, 120000, 240000]; candidate=[40, 500, 3000, 6000, 18000, 24000, 30000, 120000, 240000] |
| distinct_percentages_unchanged | PASS | parent=[40.0, 99.5, 100.0]; candidate=[40.0, 99.5, 100.0] |
| pro_rata_methodology_preserved | PASS | Clause 23 pro-rata basis and 15-Business-Day notice preserved |
| amount_usd_remains_null | PASS | amount_usd fields remain null; EUR amounts are checked from Schedule 1 and payment names |
| total_value_usd_schema_field_unchanged | PASS | the null total_value_usd field is unchanged; this is a schema check, not evidence of the EUR 120,000 value |

Phase 5.9 targeted validation: **PASS**, unauthorised changes **0**. Phase 5.10 evidence targets: **PASS**. Recurrence control: **PASS**. The liability caps remain proposed and marked `TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW`; they were not confirmed, changed or approved.

| Budget item | USD |
|---|---|
| Phase 5.10 cap | 3.00 |
| Phase 5.10 actual spend (one Critic call) | 0.054520 |
| Phase 5.10 remaining | 2.945480 |
| Prior spend before Phase 5.10 | 13.567257 |
| Total approved spend including Phase 5.10 | 13.621777 |
| Overall approved remaining | 10.378223 |
| Approved overall budget | 24.00 |

Pre-call computation immediately before the one paid call: final input **197,066 characters**; raw estimator **49,523 prompt tokens**; calibrated **41,905 prompt tokens**; model price **$1.00 input / $5.00 output per 1M tokens**; `max_tokens` 12,000; expected cost **$0.054615**; maximum actual-price cost **$0.101905**; pre-call guard (shadow price) **$0.243808**; remaining Phase 5.10 budget **$3.00**. The guard fitted, so the call was made. Actual: **42,320 prompt tokens**, **2,440 completion tokens**, **$0.054520**; no retry. The budget file, this report, the audit result and the final state agree. No Legal call, no embedding call and no additional audit was made.

External writes: **0**. Operations and decisions recorded for the run: 0 and 0. No Jira, Notion or Film call; no provisioning; no customer contact; no approval or publication.

## 11. Revision 5 PDF and current status marking

| Artifact | Pages | Status marking | SHA-256 |
|---|---|---|---|
| Phase 5.9 candidate PDF (preserved) | 25 | `REVISION 5 CANDIDATE — NOT AUDITED — NOT APPROVED — NOT FOR PUBLICATION` | 81a85c440b8efd3985c2dd1d4424273f406efed5c4c272d3ee3ee378e89df5c4 |
| Phase 5.10 audit-input PDF | 26 | `REVISION 5 AUDIT INPUT — PREPARED FOR AUDIT — NOT YET AUDITED — NOT APPROVED — NOT FOR PUBLICATION` | 8388d1e661828cf29e1c858bc1d9b9eb8f499ba57ed2034c3db21182515fa656 |
| Phase 5.10 final Revision 5 PDF | 26 | `Revision 5 · Audit: FAIL · Status: audit failed — not approved; not published` | b069b8f31fd33a12aa2f31ce703ff48092d0c4bad72e56088e2a6392769188b2 |

All **five appendices** (Schedules 1–5) are rendered and checked in the 5.10 input and final PDFs; the final PDF is marked **audit failed — not approved; not published** because the candidate was rejected. The working revision remains Revision 1, so no Revision 5 document is presented as working, approved or published. The Phase 5.9 candidate PDF remains the preserved candidate-untested snapshot.

## 12. LG-1 to LG-4 and evidence gaps

| Gate | Status | Requirement | Simulated? |
|---|---|---|---|
| LG-1 | OPEN | No sub-processor is authorised; prior written Customer approval with legal name, location, purposes, data categories and authority is required. | No |
| LG-2 | OPEN | AI risk classification, responsibility allocation, blocker closure evidence and written Compliance Lead confirmation with a qualified legal specialist remain outstanding; production stays blocked. | No |
| LG-3 | OPEN | Written Customer confirmation of each liability cap and qualified legal review; the caps remain proposed and marked TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW. | No |
| LG-4 | OPEN | BetrVG § 87(1) No. 6 is now available and cited in Clause 13.5, but Customer-specific works-council agreement/conciliation evidence or a recorded, legally reviewed determination remains required. | No |

**Evidence added and verified:** BetrVG § 87 (in particular Abs. 1 Nr. 6), official German text; GDPR Article 30, official consolidated English text; GDPR Article 5(1)(e) and 5(2), official consolidated English text; Rome I Article 3, official consolidated English text. The provenance, official document SHA-256, retrieval date, applicability, citation chunk ids and presence in the Critic evidence block are recorded in the evidence dossier. The official-source content was checked against the fetched official documents; the verification flag is True.


| Added source | Official citation | Official URL | Official document SHA-256 | Citation chunks | In evidence block |
|---|---|---|---|---|---|
| BetrVG § 87 — Works Council Co-Determination Rights (Mitbestimmungsrechte) | BetrVG § 87, in particular § 87 Abs. 1 Nr. 6 | https://www.gesetze-im-internet.de/betrvg/__87.html | ef85be7c7beeba19973df99c888fca70ade1fb511f3d4e900c31304ebaf3ec8d | a5ab3e6a21a9, 07bdfc169549 | yes |
| GDPR Article 30 — Records of Processing Activities | Regulation (EU) 2016/679, Article 30 | https://eur-lex.europa.eu/eli/reg/2016/679 | a681ff22f32f125749af6e96947224369efc132edb8a95b12637e357df1056de | 05e36d25a557, 6e5c7f490885 | yes |
| GDPR Article 5 — Storage Limitation and Accountability | Regulation (EU) 2016/679, Article 5(1)(e) and Article 5(2) | https://eur-lex.europa.eu/eli/reg/2016/679 | a681ff22f32f125749af6e96947224369efc132edb8a95b12637e357df1056de | a2d166a95eac, 49e22972b02c | yes |
| Rome I Article 3 — Freedom of Choice of Law | Regulation (EC) No 593/2008, Article 3 | https://eur-lex.europa.eu/eli/reg/2008/593 | 2fdf7b5c9b395a358b6cfa7e64ec336a3601d6cf3906ff23bb68e6f0f9784872 | 765e0c89b465 | yes |

**Provenance note.** The direct `eur-lex.europa.eu` ELI pages returned an AWS WAF challenge (HTTP 202, no content) to the fetcher. The official consolidated English text was retrieved from the EU Publications Office cellar for CELEX 32016R0679 (GDPR) and CELEX 32008R0593 (Rome I); the resolved URLs, official document SHA-256 hashes and retrieval date are recorded in `phase5.10-source-verification.json`. The German BetrVG text was retrieved directly from gesetze-im-internet.de. No non-official mirror was used.

**Sources checked and deliberately not added:**

| Source | Official URL | Applicability decision |
|---|---|---|
| HGB § 238 (Buchführungspflicht) | https://www.gesetze-im-internet.de/hgb/__238.html | A merchant's bookkeeping duty. It does not prescribe the platform's monthly reconciliation, variance reporting, audit trail or export reproducibility. Not added; financial-reporting controls remain an explicit evidence gap. |
| HGB § 257 (Aufbewahrung von Unterlagen) | https://www.gesetze-im-internet.de/hgb/__257.html | Retention of a merchant's accounting records, not a technical retention schedule for the personal-data categories in Clause 14.3. Not added. |
| BGB § 434 (Sachmangel) and § 437 (Rechte des Käufers bei Mängeln) | https://www.gesetze-im-internet.de/bgb/__434.html | Statutory sale-law defect provisions. Clause 21 is a contractual services warranty with a 90-day period and bespoke remedy times; its relationship to statutory rules requires qualified legal review. Not added; warranty gap remains. |
| BGB §§ 634, 634a (Rechte des Bestellers bei Mängeln; Verjährung) | https://www.gesetze-im-internet.de/bgb/__634.html | Work-contract defect rights and limitation periods. Whether the delivered software is a Werk and whether the 90-day period is enforceable against the statutory period is a legal question; no citation was added to avoid asserting an unverified legal conclusion. |

**Gaps that remain:** (a) financial-reporting controls — HGB §§ 238/257 checked but not added because they do not support the platform controls; (b) warranty — BGB §§ 434, 437, 634/634a checked but not added because the 90-day period and statutory-limitation interaction require qualified legal review; (c) AI Act risk classification and conformity evidence beyond the available corpus passages; (d) Customer-specific works-council evidence or a recorded decision under LG-4. The Article 30 register and retention schedule are Vendor deliverables requiring Customer DPO approval; the legal basis is now supported, but approval is not simulated.

## 13. Audit count, stop justification, historical integrity and tests

**Audit count:** 1 initial controlled fresh audit + **0 additional** (of the permitted 2). **Deterministic fixes applied:** 0. **Stop justification:** the high-severity LG-3 unconfirmed-liability finding requires owner/legal decision and cannot be repaired deterministically; additional audits would not change the acceptance outcome while that gate is open. The other findings include LG-4 works-council and Clause 6 Customer-decision questions. No extra spend was incurred.

**Historical integrity:** Revision 1–4 rows and audits unchanged (combined snapshot `517fc2d498305cf9a76f46fabe17f93b8e7dbe64e5232082b398e8ba7167e42d`); nine answers unchanged (snapshot `2607174496ce848b2d52f2669416f30ee3e6eca5cf23035676369a76e32bc0a1`); all five Phase 5.9 artifacts unchanged (JSON `da30d3c5d72b33eef1919873ff6fa7ac6a557d36329b1582b8abaf1dfc20fa05`, PDF `81a85c440b8efd3985c2dd1d4424273f406efed5c4c272d3ee3ee378e89df5c4`). Revision 5 is persisted as **rejected** with parent number 1, parent digest `d9fbbed1180ec8612d4042b20108786bc8f5ab91042811abc170b1031c0d12b4`, parent audit id `audit-f066654e7476edcb`, new audit id `audit-e643dfa6dafd71cf`. Working revision: **1**. The checkpoint still points at Revision 1.

**Checks:**

- Ruff: clean — `.venv/bin/ruff check src tests app.py scripts`
- Full pytest: 1787 passed, 36 skipped, 1 warning in 232.30s (`.venv/bin/pytest tests/ -o addopts="" -q`)

Phase 5.10 tests: 8 offline evidence tests + 4 saved-run integration tests passed locally; the saved-run tests are guarded and skipped when local saved data is absent, as before. The full suite also covers the updated Phase 5.9 saved-run test, the preserved Phase 5.9 artifacts, the 5.10 input/final PDFs and the persisted rejected Revision 5 row. Graph integration tests that exercise the offline happy path use a stable pre-5.10 corpus fixture (excluding the Phase 5.10 overlay) so approval/artifact flow remains deterministic; the overlay is covered by the Phase 5.10 evidence tests.

## Artifacts

- [phase5.10-audit-report.md](phase5.10-audit-report.md) — this report
- [phase5.10-revision-5-audited-input.json](phase5.10-revision-5-audited-input.json) — prepared audit input, evidence metadata and deterministic validations
- [phase5.10-revision-5-audited-input.pdf](phase5.10-revision-5-audited-input.pdf) — pre-audit PDF, 26 pages, five appendices
- [phase5.10-revision-5-final.pdf](phase5.10-revision-5-final.pdf) — final rejected candidate PDF, 26 pages, five appendices, audit-failed marking
- [phase5.10-audit-result.json](phase5.10-audit-result.json) — full audit result, raw structured response, calibration, deterministic checks and all five status fields
- [phase5.10-final-state.json](phase5.10-final-state.json) — persisted Revision 5 row, working revision, budget and historical integrity
- [phase5.10-budget.json](phase5.10-budget.json) — Phase 5.10 spend ledger
- [phase5.10-evidence-block.txt](phase5.10-evidence-block.txt) — evidence block passed to the Critic
- [phase5.10-evidence-provenance.json](phase5.10-evidence-provenance.json) — official-source and checked-not-added provenance
- [phase5.10-source-verification.json](phase5.10-source-verification.json) — content verification against the fetched official documents
- [phase5.10-revision-5-evidence-diff.md](phase5.10-revision-5-evidence-diff.md) — evidence-only diff from the Phase 5.9 candidate
- [phase5.10-pre-audit-estimate.json](phase5.10-pre-audit-estimate.json) — pre-audit cost estimate
- [phase5.10-audit-input-files.json](phase5.10-audit-input-files.json) — sidecar SHA-256 values for the audited input JSON, evidence block, provenance and PDFs

## Appendix A — raw structured Critic response

```json
{
  "passed": false,
  "quality_score": 0.38,
  "hallucination_score": 0.0,
  "grounding_ratio": 1.0,
  "summary": "The draft has no fabricated citation IDs, but unresolved liability limits, an inadequate works-council gate and an insufficiently identified blueprint prevent safe signature.",
  "findings": [
    {
      "category": "commercial_risk",
      "severity": "high",
      "location": "22; Schedule 5",
      "description": "The liability caps are expressly not agreed operative terms until separately confirmed. Signing without that confirmation could leave both parties exposed to uncapped liability or disputes over the applicable limits.",
      "evidence": "Clause 22: caps 'are not agreed operative terms until confirmed by the Customer in writing'.",
      "remediation": "Obtain qualified legal review and written agreement to the caps and allocation before signature; then incorporate the confirmed terms consistently into Clause 22, Schedule 5 and the summaries.",
      "target_node": "legal"
    },
    {
      "category": "compliance_gap",
      "severity": "high",
      "location": "13.5",
      "description": "The production gate permits usage analytics after evidence of consultation alone, even where works-council co-determination applies. Consultation is not necessarily the required agreement or substitute conciliation decision, exposing the Customer to an employment-law dispute.",
      "evidence": "a5ab3e6a21a9; 07bdfc169549, including the conciliation committee's substitute decision.",
      "remediation": "Require documented works-council agreement or an applicable substitute conciliation decision where co-determination applies; otherwise require a documented, legally reviewed determination that it does not apply. Keep usage analytics disabled until the applicable gate is met.",
      "target_node": "legal"
    },
    {
      "category": "ambiguity",
      "severity": "high",
      "location": "1.4–1.5; 2.3; 23.3",
      "description": "The SOW makes the Blueprint's story criteria, Definition of Done and story points central to acceptance, fixed-price scope and termination payments, but does not identify a version or attach it as a schedule. A party could dispute which requirements and point values were incorporated.",
      "evidence": "Clause 1.4 identifies only 'the technical blueprint for this engagement'; no blueprint appears among Schedules 1–5.",
      "remediation": "Attach the complete agreed Blueprint as a numbered schedule, identify its version and date, and have both parties approve it before signature. Cross-reference that schedule in the definitions and termination calculation.",
      "target_node": "legal"
    },
    {
      "category": "scope_drift",
      "severity": "medium",
      "location": "6.2–6.4",
      "description": "Acceptance requires only material criteria to pass and permits acceptance with minor defects, whereas the Blueprint's Definition of Done requires every story acceptance criterion to pass. The Vendor could argue for milestone payment while a required story criterion remains unmet.",
      "evidence": "Blueprint Definition of Done: 'All acceptance criteria of the story pass'; Clause 6.2 permits minor defects without preventing acceptance.",
      "remediation": "Require all Blueprint acceptance criteria and Definition of Done items to pass for milestone acceptance, unless the Customer expressly agrees in writing to a documented exception and correction deadline.",
      "target_node": "legal"
    },
    {
      "category": "compliance_gap",
      "severity": "medium",
      "location": "10.2(b)",
      "description": "The processor may wait up to 24 hours to inform the controller of an instruction it considers unlawful, rather than informing it immediately as stated in the supplied processor-obligation evidence.",
      "evidence": "881f0c3b186b: the processor shall 'immediately inform the Controller' if it considers an instruction infringes data-protection law.",
      "remediation": "Require immediate notification upon forming that opinion, retaining 24 hours only as an outer contractual limit, and preserve the prohibition on unlawful processing regardless of subsequent instructions.",
      "target_node": "legal"
    },
    {
      "category": "ambiguity",
      "severity": "medium",
      "location": "effective_date; 1.1; assumptions_and_dependencies",
      "description": "The structured effective date is fixed at 23 December 2026, while the SOW defines it as the last signature date. In this pre-signature audit, the competing dates could alter week-based dependencies and milestone deadlines.",
      "evidence": "effective_date: '2026-12-23'; Clause 1.1: 'the date of the last signature of this SOW'.",
      "remediation": "Remove the fixed effective date until execution, or populate it only after the last signature and ensure it matches Clause 1.1 and all calculated schedule dates.",
      "target_node": "legal"
    }
  ],
  "degraded": false,
  "degradation_reason": "",
  "dismissed": [],
  "raw_quality_score": null,
  "measured_grounding": null,
  "judge_grounding_estimate": null,
  "checked_clauses": 24,
  "unsupported_citations": [],
  "repair_instructions": [
    "Resolve and confirm the liability caps before signature.",
    "Correct the works-council production gate.",
    "Attach and identify the approved Blueprint.",
    "Align milestone acceptance with the Blueprint's Definition of Done.",
    "Correct the processor instruction-notification timing.",
    "Reconcile the effective date with the signature rule."
  ],
  "attempt": 0,
  "audit_execution_status": "",
  "document_quality_status": "",
  "candidate_acceptance_status": "",
  "human_approval_status": "",
  "publication_eligibility": "",
  "raw_audit_verdict": {},
  "calibration_record": {},
  "final_audit_verdict": {}
}
```
