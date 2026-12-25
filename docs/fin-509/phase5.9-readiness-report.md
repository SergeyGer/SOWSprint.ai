# Phase 5.9 readiness report — Revision 5 candidate

Run `run-0627ffc6a2ac` · working **Revision 1** · Revision 2, 3 and 4 are rejected historical candidates · **Revision 5 is a candidate only: not audited, not promoted, not accepted, not approved and not published.**

**Offline preparation:** no paid LLM/network call, no store write to revisions/audits/answers, no verifier run, no Jira/Notion/Film call, no provisioning and no customer contact. Budget $24 unchanged; $0 additional spend.

## 0. Integrity and status

| Check | Result |
|---|---|
| Revision 1–4 rows and audits unchanged | PASS |
| All 9 saved answers unchanged | PASS |
| Revision 4 remains rejected | PASS |
| Revision 5 audited / promoted / accepted | NO (candidate only) |
| Paid calls / additional spend | 0 / $0.00 |
| Targeted validation: carried Revision 4 fixes | PASS |
| Targeted validation: final Revision 5 | PASS |
| Unauthorised changes in final validation | 0 |
| PDF consistency | PASS |
| All deterministic preparation checks | PASS |

Historical snapshot SHA-256: `517fc2d498305cf9a76f46fabe17f93b8e7dbe64e5232082b398e8ba7167e42d` (before and after identical). The saved Revision 1 audit is still degraded; this report does not change that history.

## 1. Candidate Revision 5 PDF — all five appendices

**PDF:** [phase5.9-revision-5-candidate.pdf](phase5.9-revision-5-candidate.pdf) · 25 pages · 5 attached schedules checked.

The PDF is marked: `REVISION 5 CANDIDATE — NOT AUDITED — NOT APPROVED — NOT FOR PUBLICATION · Prepared offline from Revision 1 · Working revision remains Revision 1`. It renders every clause body, structured field, compliance note, payment name/trigger/percentage and every attached-schedule leaf value. The automatic C2 check compared the structured document with the extracted PDF text and passed:

| PDF check | Result | Detail |
|---|---|---|
| clauses_present | PASS | all clause headings and bodies present |
| structured_fields_present | PASS | all structured fields present |
| notes_present | PASS | all compliance notes and assumptions present |
| payment_schedule_present | PASS | all payment names, triggers and percentages present |
| attached_schedules_present | PASS | all 5 attached schedule(s) present with every leaf value |

The current historical PDFs were not regenerated; this fixes the renderer for the new candidate and proves the five appendices are no longer heading-only.

## 2. Full text diff, Revision 1 → Revision 5

**Diff:** [phase5.9-revision-5-diff.md](phase5.9-revision-5-diff.md) — complete canonical diff plus per-surface unified diffs.

Changed clauses: 2, 3, 4, 6, 10, 13, 14, 15, 19, 20, 22, 23. Citation changes: 6, 14, 15, 18. Structured fields: acceptance_process, data_protection, intellectual_property, termination. Payment triggers: 0, 1, 2, 3, 4, 5. Schedules: 3, 5. Compliance notes: 0, 1, 2, 5, 8, 9, 12, 15. Evidence ids added: 26.

## 3. Nine stored answers and six owner decisions

All 9 answers remain verbatim in `data/clarifications.db`; the ninth confirms and applies `clar-cc97f81c4a5bbb0d`.

| # | Question / decision id | Location | Applied in Revision 5 | Verification |
|---|---|---|---|---|
| 1 | clar-2f49050f177f1b51 | 20, 23 | clauses 20, 23; fields intellectual_property, termination | applied; answer sha256 69c2d9c2cef1… |
| 2 | clar-323b50ff0748e6ea | 6 | clauses 6; fields acceptance_process | applied; answer sha256 a47cc2b45b99… |
| 3 | clar-9bbfd39d702b5748 | 2, 13, 14; Schedule 2 | clauses 2, 13, 14; schedules 2; Schedule 2 was authorised but left byte-identical | applied; answer sha256 e871bbecd694… |
| 4 | clar-afed73dfe80e95a5 | 19 | clauses 19 | applied; answer sha256 c736b0c6b4fa… |
| 5 | clar-ad69c1e5bea8c09c | 3, 6 and payment_schedule | clauses 3, 6; fields acceptance_process, payment_schedule[*].trigger | applied; answer sha256 e7b010ad9f9e… |
| 6 | clar-80d62c766a0c9674 | 2 and 3 | clauses 2, 3 | applied; answer sha256 8265c2389e5f… |
| 7 | clar-cc97f81c4a5bbb0d | 4 | clauses 4; fields payment_schedule[*].trigger | applied; answer sha256 6ccfff130875… |
| 8 | clar-cfe3a5c23ef78b56 | 20 | clauses 20; fields intellectual_property | applied; answer sha256 bba164ddcd90… |
| 9 | clar-0ebadc4b9000ef47 | 4 | clauses 4; fields payment_schedule[*].trigger | applied; answer sha256 bd995b1f43ac… |

| ID | Owner decision | Authority category | Commercial change | Human/legal gate |
|---|---|---|---|---|
| OD-1 | Sub-processors (Clause 10 + Schedule 3) | legal_confirmation_and_technical_fix | No | Customer prior written approval of each named sub-processor, with its legal name, location, purposes, data categories and authority. No approval is simulated. |
| OD-2 | Return/deletion (Clause 10.2(g)) | technical_fix | No | None for this technical step. |
| OD-3 | AI production gate (Clause 15.6) | legal_confirmation_and_technical_fix | No | AI risk classification, responsibility allocation and written Compliance Lead confirmation with qualified legal specialist involvement. Production remains blocked until then; no approval is simulated. |
| OD-4 | Liability caps (Clause 22, Schedule 5, REL-5) | commercial_confirmation_pending_and_legal_review | No | Written Customer confirmation of each cap and qualified legal review. The caps remain proposed limits in this candidate; no confirmation is simulated. |
| OD-5 | Clause 4 — both stored clarifications | commercial_decision_applied_technically | No | None for this technical step. |
| OD-6 | Clause 14 + Compliance Notes | technical_fix_and_evidence_completeness | No | German works-council evidence or recorded decision under Clause 13.5 remains with the Customer; the local corpus contains no such source. AI classification remains pending story AI-1. |

## 4. Seven Revision 4 findings, fixes and C1 origin classification

C1 adds a diagnostic origin label only. It does **not** alter Candidate Acceptance, severity rules or the historical tracker. Clause 10.2(g) and Clause 22 (and Schedule 5) are byte-identical between Revision 1 and Revision 4, so the corresponding findings are not introduced regressions.

| Clause identity (Rev 1 vs Rev 4) | Identical? | SHA-256 |
|---|---|---|
| Clause 10.2(g) | YES | 22225e0aec1a3d609b0c7f84a48b22464b2e4f7f9447b4d10646cbf097339b31 |
| Clause 22 | YES | e757cda5c24604de510a7e3ae715905f0c426438a8aa73c6a767bc23a73efbe1 |
| Schedule 5 | YES | 765495cb9410b180109be8d029faa924d9c73b6fff8312c20b690cca72a6ec94 |

C1 summary for the 7 Revision 4 findings: persisting_defect=3, newly_detected_existing_defect=3, introduced_regression=1.

| Finding | Location | Issue | C1 origin | Deterministic fix evidence | Target |
|---|---|---|---|---|---|
| F-1 | 15 | The high-risk deployment gate requires closure only of Customer-assigned gaps. It could permit production use while Vendor-assigned gaps necessary for lawful deployment remain open. | persisting_defect | Clause 15.6 production gate: all applicable mandatory conditions, classification, responsibility, blocker closure regardless of party, written Compliance Lead confirmation with qualified legal specialist; unknown/unresolved stays blocked; synthetic demo allowed. | P58-05: PASS |
| F-2 | 10 | The return-or-delete provision does not require deletion of existing copies when the Customer chooses return, allowing retained copies to remain after processing ends. | newly_detected_existing_defect | Clause 10.2(g) return/delete now requires deletion of existing copies in both cases, keeps the 30-day period and legal-retention exception, and is synchronised with Clause 23.5 and the termination summary. | P58-02: PASS |
| F-3 | 10 and Schedule 3 | The interim processing terms refer to a sub-processor list in a later DPA but do not identify authorised sub-processors for earlier sandbox processing or expressly require equivalent data-protection obligations to be imposed on them. | persisting_defect | Clause 10.3, Schedule 3 and the data_protection summary state no sub-processor is authorised at project start, synthetic sandbox until written permission, prior written approval with legal name/location/purposes/data categories/authority, and equivalent obligations; no names or permissions are invented. | P58-03: PASS |
| F-4 | 4 | The long-stop applies only when close_completed_at has not been recorded. If the close is completed but adoption measurement is unavailable, the required report and its EUR 6,000 payment have no equivalent long-stop mechanism. | newly_detected_existing_defect | Clause 4 applies both stored clarifications, including close recorded but adoption unavailable; payment trigger 5 is synchronised; EUR 6,000 and all other amounts/percentages/triggers are preserved. | P58-01: PASS |
| F-5 | 22 and Schedule 5 | The draft states fixed liability caps as operative terms, while REL-5 requires an unconfirmed cap to be shown as 'TO BE CONFIRMED BY CLIENT' and the pack marked for qualified-counsel review. | persisting_defect | Clause 22 and Schedule 5 mark every cap TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW with qualified-counsel review; 19.7, 20.6, summaries and PDF are synchronised; amounts are unchanged. | P58-06: PASS |
| F-6 | 14 | The procedure refers to a one-month data-subject response deadline, but the clause does not cite the available evidence addressing that deadline and its possible extension. | newly_detected_existing_defect | Clause 14 cites verified source 44eac8566c68; the text states the one-month deadline and two-month extension for complex requests with notice; the source content and applicability were verified. | P58-04: PASS |
| F-7 | Compliance notes: EU AI Act flag | The notes say Clause 15 has no citation and that no AI Act passage was retrieved, although Clause 15 cites an existing AI Act evidence item. That item is relevant but does not cover every topic listed in the note. | introduced_regression | Compliance notes are synchronised to actual citations; Clause 15 now acknowledges its AI Act citation and available corpus passages; the works-council gap is explicit; false 'no citation' claims are removed. | P58-07: PASS |

No fresh audit of Revision 5 has been run; the 7/7 target PASS results are deterministic preparation checks, not an audit verdict.

## 5. Commercial integrity and unauthorised-change check (C3)

**Candidate JSON:** [phase5.9-revision-5-candidate.json](phase5.9-revision-5-candidate.json).

Explicit evidence: **total contract value EUR 120,000** from Schedule 1 `total_eur` and the sum of the six payment amounts; **six payments** EUR 18,000 / 24,000 / 30,000 / 18,000 / 24,000 / 6,000; percentages 15/20/25/15/20/5 sum to **100%**. The null `total_value_usd` schema field is unchanged but is explicitly **not** used as evidence of the EUR 120,000 total.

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

Final targeted validation: **PASS**, unauthorised changes 0. Carried-fix revalidation: **PASS**. No price, milestone fee, currency, payment amount, payment percentage, liability amount, payment count/order, pro-rata methodology or success-target threshold was changed.

## 6. Deterministic and regression tests; seven 5.8C targets

- Ruff: clean: .venv/bin/ruff check src tests app.py scripts
- Full test suite: 1775 passed, 36 skipped, 1 warning (231.85s)
- Test detail: Full command: .venv/bin/pytest tests/ -o addopts="" -q; final targeted Phase 5.9 tests: 27 passed; PDF layout/export tests also passed in the full suite.

| 5.8C target | Implementation | Result |
|---|---|---|
| P58-01 | Clause 4 — both stored clarifications and the corresponding payment trigger | PASS |
| P58-02 | Clause 10 return/deletion, synchronised with Clause 23.5 and the termination summary | PASS |
| P58-03 | Clause 10 and Schedule 3 — sub-processor obligations without invented names/authorities | PASS |
| P58-04 | Clause 14 — verified source for the one-month deadline and extension | PASS |
| P58-05 | Clause 15.6 — production gate for the AI functionality | PASS |
| P58-06 | Clause 22 and Schedule 5 — unconfirmed liability limits and legal review | PASS |
| P58-07 | Compliance notes — synchronised with actually found sources | PASS |

All seven targets are implemented by versioned templates/checks and covered by tests in `tests/test_phase59_templates.py`, `tests/test_phase59_artifact.py`, `tests/test_phase59_saved_run.py` and `tests/test_phase59_controls.py` (including guarded saved-run checks). The full suite result is recorded above.

## 7. C4 evidence completeness and remaining human/legal questions

The Revision 1 audit is degraded: `The evidence block contains no EU AI Act or German works-council source, so those legal requirements cannot be independently substantiated from the supplied evidence.`. EU AI Act passages **are available** in the local corpus: 14 chunks across 6 entries. Revision 1 retrieved 0 of them; Revision 4 retrieved 1; the Revision 5 candidate retrieves 14 and cites 259c8c06b6f5 at Clause 15. The degraded audit's missing EU AI Act evidence was a retrieval-set gap, not a corpus absence.

The local corpus contains EU AI Act passages; the degraded Revision 1 audit lacked them because they were not in that retrieval set, not because the corpus has no EU AI Act source. The candidate adds the inspected passages to the retrieved set and records the remaining classification gap.

**German works council:** found = false. No German works-council (Betriebsrat), co-determination, employee-monitoring or small-cell suppression source exists in the local corpus. Clause 13.5 therefore relies on Customer-supplied evidence or a recorded decision; no citation is invented.

Clause 14 source verification: **PASS** — source ids retrieved; content overlap confirmed; source excerpt: `Compliance note on requests under Articles 12 to 22 and assessments under Articles 35 to 36. The controller must facilitate the exercise of data subject rights and respond to a verified request without undue delay and in any event within one month of receipt, …`

Clause 15 source verification: **PASS** — source ids retrieved; content overlap confirmed; the cited item does not cover every Clause 15 topic.

Remaining human/legal questions (none is simulated or auto-answered):

| Gate | Requirement | Status | Simulated? | Detail |
|---|---|---|---|---|
| LG-1 | Sub-processor authorisation | OPEN | No | No sub-processor is authorised. Prior written approval, with legal name, location, purposes, data categories and authority, is required before any sub-processor handles Customer Personal Data. |
| LG-2 | AI risk classification and production approval | OPEN | No | The risk classification, responsibility allocation, blocker closure evidence and written Compliance Lead confirmation remain outstanding; production deployment stays blocked. |
| LG-3 | Liability-cap Customer confirmation and legal review | OPEN | No | The proposed caps are marked TO BE CONFIRMED BY CLIENT — SUBJECT TO QUALIFIED LEGAL REVIEW. No amount is approved until written Customer confirmation after legal review. |
| LG-4 | German works-council evidence or recorded decision | OPEN | No | Clause 13.5 requires Customer evidence of works-council consultation or a recorded decision. The local corpus contains no German works-council source; no citation was invented. |

Additional explicit evidence gaps:

- German works-council consultation / recorded decision under Clause 13.5: no local source.
- AI Act risk classification for the planning-prediction use case: story AI-1 assessment outstanding.
- AI Act conformity evidence for Articles 9–15 beyond the available corpus passages: provider evidence required.
- Article 30 records-of-processing register and retention schedule: no supporting passage.
- Financial reporting controls, warranty and governing-law passages: no supporting passage.

## 8. Estimated cost of one fresh full audit of the prepared Revision 5

**No live call was made.** The estimate below prices one Critic audit call only; it does not include a Legal repair call. It uses the saved Rev 4 actual Critic prompt tokens, the reconstructed prompt sizes, the price book and the Critic `max_tokens` ceiling.

| Parameter | Value |
|---|---|
| Model / provider | gpt-6.1-terra / openai |
| Price book (USD per 1M tokens) | input 1.0, output 5.0 |
| Saved Rev 4 actual prompt tokens (anchor) | 36196 |
| Saved Rev 4 actual completion tokens (anchor) | 2542 |
| Rev 5 candidate prompt characters | 182559 |
| Calibrated Rev 5 prompt tokens | 39943 |
| Critic max_tokens | 12000 |
| Expected completion tokens | 2542 |
| Expected cost (USD) | 0.052653 |
| Worst-case cost with max_tokens (USD) | 0.099943 |
| Approved budget / spent / remaining (USD) | 24.0 / 13.567257 / 10.432743 |
| Headroom after worst case (USD) | 10.3328 |

Estimate method: Candidate prompt characters are scaled by the saved actual Revision 4 Critic prompt token count; the Revision 4 prompt is reconstructed from the saved document, retrieved evidence block and blueprint. The saved Phase 5.7B log records max_tokens=12000 for the Critic. The budget basis is: Approved budget $24.00; prior spend $6.767455 (Phase 3/4 Run C+D) + $1.054434 (Phase 5.2 replay) + $1.997427 (Phase 5.4 initial run) + $2.025243 (Phase 5.5B) + $0.862066 (Phase 5.6B) + $0.860632 (Phase 5.7B).

**Bottom line:** one fresh full audit is estimated at about **$0.05** expected and **$0.10** worst case, leaving about **$10.33** of the approved $24 headroom. The actual charge depends on the provider's token count and the eventual audit result; no spend occurred in Phase 5.9.
