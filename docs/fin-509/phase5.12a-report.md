# Phase 5.12A report — owner decisions A1 to A8 and deterministic Revision 7 candidate

**Synthetic demonstration policy — not real legal advice.** This report covers the synthetic `run-0627ffc6a2ac` demonstration only. It does not approve any liability figure, does not confirm legal applicability, does not replace qualified legal advice and does not simulate any Customer, DPO, Compliance Lead or legal confirmation. All previous decisions, historical revisions and prior artifacts remain valid and unchanged.

**Run `run-0627ffc6a2ac` · working Revision 1 · Revision 7 candidate only · Human approval NOT_REQUESTED · Publication NOT_ELIGIBLE · Spend $0.00**

**Bottom line.** Phase 5.12A built **Revision 7** deterministically from the working Revision 1 lineage and the carried Revision 6 content, applied owner decisions A1 to A8, issued **Blueprint v1.2** with preserved version history and SHA-256 values, synchronised the affected clauses, structured fields, schedules and PDF, and preserved the commercial protections. Revision 7 is a **candidate only**: no paid audit was run, it is not accepted, not working and not persisted as a revision row. Revision 1 remains the working revision. No commit, approval, publication, provisioning, Jira/Notion/Film call, verifier run or customer contact occurred. No paid, live or network LLM call was made; spend is $0.00. No Scenario B file was modified by this work; concurrent Scenario B changes belong to the other agent.

## 1. Revision 7 candidate and PDF

| Item | Value |
|---|---|
| Candidate revision | 7 (document `revision` field 6) |
| Working lineage | parent Revision 1; Revision 6 carried as the confirmed reference content |
| Candidate JSON | `docs/fin-509/phase5.12a-revision-7-candidate.json` |
| Candidate JSON SHA-256 | `32274c9fdefe174953cb6bf44f3620515f1d39a6369c27146f83711e42756e92` |
| Candidate document SHA-256 | `1e87f893f9c67c9ae12ecef8aece49f9a38ae9f83170727a347bc4b9755435ce` |
| Candidate PDF | `docs/fin-509/phase5.12a-revision-7-candidate.pdf` |
| PDF pages / SHA-256 | 41 pages / `d172a58a3a03c9ac8ef363a5f3f5354afacce74c95353a7569e32a5fbc4a1acd` |
| PDF status marker | `REVISION 7 CANDIDATE — PHASE 5.12A DETERMINISTIC PREPARATION — NOT AUDITED — NOT ACCEPTED — NOT WORKING — NOT FOR PUBLICATION · Working revision remains Revision 1` |
| Blueprint | `TECH-BLUEPRINT-DEMO-FIN-001`, version `1.2`, SHA-256 `e12a4ba715a473cdbbe0d675cd151d8bc0e59f36f86ca3f5f72e774bed4044fb` |
| Previous Blueprint versions | v1.1 `7b10647dc237bb28ea76fe2e12e688414f4ccb2685cd2b9b463f79ca2a8895ae`; v1.0 `e456fe3bc03d8830156e1df0f9c29433f69f233b5b76b93ad283a4a7b91818b2` |
| Schedules | 6 of 6 (Schedule 1 to Schedule 6) |
| Structured-document ↔ PDF consistency | PASS, `schedules_checked = 6` |
| Story structure | 30 stories, 163 story points, 5 milestones, 12 weeks |
| Candidate inserted into `data/runs.db` | No |
| Working revision after preparation | **1** |

The PDF renders all six appendices in full: Schedule 1 (Milestone and Payment Schedule), Schedule 2 (Role and Access Matrix), Schedule 3 (Article 28 Processing Particulars), Schedule 4 (Service Level Schedule), Schedule 5 (Liability Caps) and Schedule 6 — Technical Blueprint. The consistency check confirms every clause, structured field, payment trigger, compliance note, assumption and schedule leaf value in the structured document is present in the extracted PDF text.

## 2. Owner decisions A1 to A8 — coverage

The versioned record is `docs/fin-509/phase5.12a-owner-decisions.json` / `.md` with record version `5.12A-1`. Each decision is linked to the answers, owner decisions or prior findings it refines. All previous decisions remain valid.

| ID | Topic | Linked refinement | Revision 7 treatment | Status |
|---|---|---|---|---|
| A1 | Definition of Done, product-owner acceptance and payment entitlement | `clar-323b50ff0748e6ea`, `clar-ad69c1e5bea8c09c`; OD-8, OD-9 | Blueprint v1.2 removes the product-owner item from the technical DoD; Clause 3 separates technical story readiness, completion, demonstration, business acceptance and payment entitlement; Clause 6 moves product-owner acceptance to business acceptance; acceptance process, triggers, Schedule 1 and Schedule 6 synchronised | Implemented in candidate |
| A2 | Availability 99.5% monthly mandatory | Phase 5.11 findings; no prior acceptance answer | REL-3, availability NFR, Clauses 3.3, 5, 18.2 and 21.6, Schedule 4, assumptions and notes state the confirmed mandatory 99.5% target; post-launch actual availability remains excluded from M5 acceptance | Confirmed for synthetic demo |
| A3 | Service credits | Phase 5.11 open decision 5 | Clause 18.8: EUR 500 per full 0.1 pp, maximum EUR 3,000 per calendar month, agreed exclusions, automatic calculation, partial-month rule and preserved termination rights; Schedule 4 and tests synchronised | Confirmed for synthetic demo |
| A4 | Clause 4.6(d) disputed causes | `clar-cc97f81c4a5bbb0d`, `clar-0ebadc4b9000ef47`; OD-5 | Undisputed part paid on time; Steering Committee review within 5 Business Days; predefined independent-expert appointment; determination within 10 Business Days after appointment; documented allocation factors; no automatic 100% payment | Implemented in candidate |
| A5 | Clause 23.3 report on Customer termination without Vendor breach | `clar-2f49050f177f1b51`, `clar-cc97f81c4a5bbb0d`; OD-5 | EUR 6,000 for a fully delivered compliant report; four EUR 1,500 / 25% components for objectively completed and delivered work; unavailable-metrics rules; no double payment; EUR 6,000 ceiling; EUR 120,000 total unchanged | Implemented in candidate |
| A6 | Clause 10.2(h) audit rights | `clar-9bbfd39d702b5748`; OD-15 | Annual audit retained; additional audits on indications of non-compliance, after personal-data incidents, to verify Article 28 or at a supervisory authority request; urgent mandatory audit overrides the notice period | Implemented in candidate |
| A7 | Legal confirmations remain separate | OD-1, OD-2, OD-3, OD-6, OD-7, OD-10, OD-11, OD-14, OD-15 | LG-1 to LG-4, qualified legal review and actual Customer DPO/Compliance Lead/Legal Counsel confirmations remain separate and are never simulated; LG-3 legal review pending; signature eligibility blocked | Recorded, no gate closed |
| A8 | Deterministic Revision 7 preparation | Previous Phase 5.9/5.11 decisions; carried Revision 6 content | Built from Revision 1 lineage and carried Revision 6 content; Revisions 1 to 6 unchanged; Revision 7 candidate only; prior fixes and commercial protections preserved | Candidate only, not audited or working |

## 3. What changed relative to Revision 6

- **Clauses changed:** 1, 2, 3, 4, 5, 6, 10, 18, 21 and 23. Clauses 1 and 2 change only the Blueprint version/SHA reference.
- **Schedules changed:** 1, 4 and 6. Schedules 2, 3 and 5 are unchanged.
- **Structured fields changed:** `acceptance_process`, `payment_schedule`, `data_protection`, `termination`, `compliance_notes`, `assumptions_and_dependencies`, `executive_summary`, `blueprint_version`, `blueprint_sha256` and the candidate `revision` field.
- **Payment triggers:** M1–M5 now identify milestone business acceptance as the payment event, require all mandatory milestone deliverables, all story Acceptance Criteria, all applicable Definition of Done requirements and the milestone demonstration, and state that technical completion or demonstration alone does not trigger payment. The report trigger implements the A4 procedure and the A5 no-double-payment / EUR 6,000 ceiling rules.
- **Blueprint v1.2:** five objective technical Definition of Done items remain; the mandatory product-owner item is removed from technical completion and moved to business acceptance; REL-3 and the availability NFR confirm the 99.5% target and service credits; the solution overview records the AI Act classification as the only remaining open item. Version history preserves v1.0 and v1.1 with their SHA-256 values. No story points, dependencies, milestone structure, duration, cost or commercial parameter changed.
- **No circular dependency:** Clause 3.2 milestone completion no longer requires product-owner acceptance, Customer acceptance or a payment decision; Clause 6 acceptance still requires a complete milestone and starts only after a valid notice, evidence, the demonstration and a reasonable inspection opportunity.

## 4. Findings and commercial-integrity matrix

The detailed matrix is `docs/fin-509/phase5.12a-findings-matrix.md`; the structured commercial report is `docs/fin-509/phase5.12a-commercial-integrity.json`.

| Phase 5.11 finding / open decision | Decision | Revision 7 treatment | Status |
|---|---|---|---|
| DoD/product-owner acceptance conflict and circularity | A1 | Blueprint v1.2 DoD; Clauses 3 and 6; acceptance process; payment triggers | Addressed in candidate |
| Availability vs Blueprint REL-3 | A2 | REL-3, NFR, Clause 18.2, Schedule 4, notes | Addressed in candidate |
| Clause 10.2(h) audit rights | A6 | Clause 10.2(h) and data-protection summary | Addressed in candidate |
| Clause 4.6(d) disputed-cause fallback | A4 | Clause 4.6(d) and 4.6(f); payment trigger 6 | Addressed in candidate |
| Clause 23.3 report fee on convenience termination | A5 | Clause 23.3(c); Clause 4.6(f); termination summary; trigger 6 | Addressed in candidate |
| Service-credit confirmation outstanding | A3 | Clause 18.8, Schedule 4 and deterministic calculation tests | Addressed in candidate |
| LG-1 to LG-4, qualified legal review and DPO confirmations | A7 | No gate closed; no confirmation simulated; signature eligibility remains blocked | Remains open |

**Commercial checks:** total contract value **EUR 120,000**; six payments **18,000 / 24,000 / 30,000 / 18,000 / 24,000 / 6,000**; percentages **15 / 20 / 25 / 15 / 20 / 5 = 100%**; liability caps **EUR 120,000 / 240,000 / 240,000** with commercial confirmation for the demo and legal review pending; pro-rata methodology and 15-Business-Day convenience notice preserved; no double recovery and unlimited-liability carve-outs preserved. The only new EUR amount is four **EUR 1,500** report components inside the existing EUR 6,000 report fee; the only new percentage is the corresponding **25%** component allocation. The overall contract value and the six-payment schedule are unchanged. All **24 commercial-integrity checks** passed.

## 5. Tests, lint and historical integrity

- **Ruff:** changed source, script and test files passed (`All checks passed!`).
- **Targeted tests:** **99 passed in 53.65s** with `pytest -o addopts="" -q` across the new Phase 5.12A tests and the related Phase 5.11, Phase 5.9, revision lineage/history/consistency tests. Per the instruction, the full suite was not run.
- **New coverage:** `tests/test_phase512a_revision.py` (14 tests) and `tests/test_phase512a_saved_run.py` (3 tests) cover Clause 3/6/Blueprint/DoD/payment-trigger consistency and the no-circularity rule; mandatory 99.5% availability; service-credit boundaries, partial month and cap; Clause 4.6(d) procedure and no automatic 100% payment; Clause 23.3 four 25% / EUR 1,500 components, total ceiling and no double payment; audit triggers and urgent override; EUR 120,000 / six payments / 100% / caps; Blueprint v1.2 versioning and history; all six appendices and structured-PDF consistency; previously fixed defects; owner-decision links and non-simulation; deterministic rebuild; saved-run history integrity.
- **Historical integrity:** Revisions 1 to 6 rows, the nine answers, the run row (`awaiting_approval`, `current_version = 1`, `cost_usd = 1.997427`), all prior Phase 5.9–5.11 artifacts and the absence of a Revision 7 row were verified before and after preparation. `data/clarifications.db` was accessed read-only. Revision 6 remains rejected and Revision 1 remains working. No Scenario B file was created, edited or removed by this work; concurrent Scenario B changes belong to the other agent.
- **Regression results:** `docs/fin-509/phase5.12a-regression-results.json`.

## 6. Remaining gaps and boundaries

1. **No paid audit of Revision 7.** Revision 7 is a deterministic candidate and has not been audited; Candidate Acceptance, Human approval and publication are not requested.
2. **Legal gates remain open.** LG-1 (sub-processor authorisation), LG-2 (AI Act risk classification and production approval) and LG-4 (Works Council agreement, conciliation-committee decision or legally reviewed non-applicability justification) remain open. LG-3 legal applicability remains pending; signature eligibility remains blocked. Qualified legal review and actual Customer DPO/Compliance Lead/Legal Counsel confirmations are not simulated.
3. **Revision 7 is not working and not accepted.** Revision 1 remains the working revision. No Revision 7 row was inserted.
4. **Full-suite validation is deferred** to the parent per the Phase 5.12A instruction.
5. **Scenario B is untouched** and remains for the concurrent agent.

## 7. Artifacts and SHA-256

| Artifact | SHA-256 |
|---|---|
| `phase5.12a-revision-7-candidate.json` | `32274c9fdefe174953cb6bf44f3620515f1d39a6369c27146f83711e42756e92` |
| `phase5.12a-revision-7-candidate.pdf` | `d172a58a3a03c9ac8ef363a5f3f5354afacce74c95353a7569e32a5fbc4a1acd` |
| `phase5.12a-blueprint-v1.2.json` | `291d609faca8921af9c0937d76745a10394e50d1a019196c306f0e5c7434daed` |
| `phase5.12a-owner-decisions.json` | `5cc0c40416854eb527c1cde04ff7064c2c7b89aabe27c1543c53bacf0f2ae452` |
| `phase5.12a-owner-decisions.md` | `844c95c618c22e8503d6ed06e2d55a45c64db78802d25204d927b93241ef41fc` |
| `phase5.12a-revision-7-diff.md` | `22a0c3268bc4d97c37abc43cb1731421282a69905ffb62f7ea77334fda20097c` |
| `phase5.12a-commercial-integrity.json` | `3c46ab5db64a628da5adfb5b03ca0917a4d846cfdb7cbf8bf642a8acaf881479` |
| `phase5.12a-findings-matrix.md` | `35a202b4ffc30fa66c340dc876640a45c364d4dea548ed572e3ea0c1bfc230c7` |
| `phase5.12a-regression-results.json` | `082238391be518c2f3786dca950a7084845c3d379450b65d461d3374a1b02d3e` |
| `phase5.12a-final-state.json` | `9bbd10a6f219e21a2c8c1fe90e8b56667af3d3dea428ff17720c91649bf3f847` |
| `phase5.12a-artifact-hashes.json` | Written after this report; contains the final manifest |

The final manifest `docs/fin-509/phase5.12a-artifact-hashes.json` records the hashes of all `phase5.12a-*` artifacts, the historical revision/answer hashes and the final integrity checks.
