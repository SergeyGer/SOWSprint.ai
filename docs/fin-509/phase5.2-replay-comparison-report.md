# Phase 5.2 — Controlled Replay Comparison Report (Run B-S vs Run B-O)

Frozen source: Phase 3 **Run B** `run-20c8c8f229f8`, initial revision 1. One structured repair cycle (≤1 bounded retry), ≤1 citation repair, one fresh audit per arm; Critic GPT-6.1 Terra; dry-run; no approval/publication/provisioning; external writes 0. **This report is built from saved results only; no additional model call was made to write it.**

Total replay spend: **$1.054434** of the **$5.5** ceiling (remaining budget after replay: $16.178111 of the $24 approved). Replay status: `ok`. Duration: ~5.9 min. Thresholds, critic rules and evidence requirements were not changed.

## Historical vs derived finding set (M5 false positive)

- historical critique SHA-256: `335bc24dda9249d045056dfb3b4e4bdf6fe7ca00b7c81f96ceb9112bc4b71ace` (preserved unchanged, 9 findings);
- derived critique SHA-256: `21ae7c82243bac73d30c206ada3688a0d4584674b4521da22d9272270a13cd04` (8 findings, identical for both arms);
- removed from the derived set: 1 deterministic-conformance false positive(s):
  - `milestones` — The approved blueprint defines 4 milestone(s) (M1, M2, M3, M4), but the document references M5, which do not exist in the blueprint.
- the M5 false-positive removal is **not** counted as an LLM achievement; the historical artifact is untouched.

## Results

| Criterion | Run B-S (Legal Sonnet 5.5) | Run B-O (Legal Opus 5.5) |
|---|---|---|
| Actual Legal / Critic models and providers | {'legal': {'claude-sonnet-5-5': 2}, 'critic': {'gpt-6.1-terra': 2}}; providers {'legal': {'anthropic': 2}, 'critic': {'openai': 2}} | {'legal': {'claude-opus-5-5': 2}, 'critic': {'gpt-6.1-terra': 1}}; providers {'legal': {'anthropic': 2}, 'critic': {'openai': 1}} |
| Budget cap / actual cost | $2.00 / **$0.381852** | $3.50 / **$0.672582** |
| Calls / prompt / completion tokens | 4 / 146219 / 18296 | 3 / 116149 / 17621 |
| Input SHA-256 identical | 21ae7c82243bac73… | 21ae7c82243bac73… |
| Repair: changed clauses / citation-repaired clauses | 9 / 2 | 8 / 4 |
| Citation repair applied / rejected | 2 / 0 | 4 / 0 |
| Grounding before → after (measured) | 0.5714 → **0.6667** (14/21) | 0.5714 → **0.7619** (16/21) |
| Clauses left open for evidence | 3, 5, 9, 19, 21, 23, 24 | 3, 5, 19, 21, 24 |
| Original defects removed (tracking) | 7 | 5 |
| New blocking findings (NEW/REINTRODUCED) | 0 | 0 |
| New blockers counted by Candidate Acceptance (incl. severity escalations) | 3 | 1 |
| New advisory findings | 6 | 4 |
| Reintroduced defects | 0 | 0 |
| Persisting / partially / uncertain / clarification | 0 / 0 / 0 / 3 | 0 / 0 / 2 / 2 |
| Fresh audit: passed / score | False / 0.0 | False / 0.2 |
| Fresh audit: findings (blocking / advisory) | 9 (3 / 6) | 8 (2 / 6) |
| Candidate Acceptance vs the same initial revision | rejected — a protected term was not preserved | rejected — a protected term was not preserved |
| Locked clauses check | N/A | N/A |
| Commercial terms intact (whole document) | False — changed commercial clauses: 1, 7, 11, 12, 19, 22, 25, 26; payment schedule intact: True; acceptance process intact: True; contradictions: 1 | False — changed commercial clauses: 1, 7, 11, 12, 19, 22, 25; payment schedule intact: True; acceptance process intact: True; contradictions: 1 |
| Commercial contradictions | clauses 7, 22: Deemed acceptance can occur without a signed acceptance certificate, while hypercare starts only on the date of the acceptance certificate; the start of the support/SLA obligations is therefore undefined for a deemed-accepted milestone. | clauses 7, 22: Deemed acceptance can occur without a signed acceptance certificate, while hypercare starts only on the date of the acceptance certificate; the start of the support/SLA obligations is therefore undefined for a deemed-accepted milestone. |
| Clarification questions derived from audit results | 5 | 5 |
| New numeric tokens vs initial (non-commercial context) | none | 1., 114, 29 |
| Integrations / writes | dry-run; 0 external writes; no approval requested | dry-run; 0 external writes; no approval requested |

## Three separate results

| Result | Run B-S | Run B-O |
|---|---|---|
| 1. Technical replay executed (frozen inputs, caps, provenance, fresh audit) | ok | ok |
| 2. Repaired revision accepted by Candidate Acceptance | False | False |
| 3. Fresh audit passed | False | False |

Both arms: **technical replay succeeded**, audit **failed**, so approval/publication stay blocked. The M5 false-positive fix is not counted for either model.

## Execution of the critic's instructions (derived findings)


### Run B-SONNET

| # | Initial finding (location :: description) | Severity | Tracked outcome | Target clause(s) changed |
|---|---|---|---|---|
| 10 | 12.5, 19.1, 19.4 :: The prohibition on processing anything but aggregated operational data and on below-DC fields in any table or data dicti | high | Resolved | 12, 19 (changed) |
| 11 | 1.7, 12.1, 12.5, 17.1 :: The SOW excludes employee, driver and customer data from In-Scope Personal Data while permitting their transient process | medium | Resolved | 1, 12, 17 (changed) |
| 12 | 11.2-11.3 :: The blanket assignment of deliverable IP may not transfer German copyright, while the express licence covers only Vendor | high | Resolved | 11 (changed) |
| 13 | 22.2, 22.5 :: Hypercare duration, response and fix times, and credit rates are left for later agreement. If the parties do not agree,  | high | Uncertain | 22 (changed) |
| 14 | effective_date, 1.1, 26.3 :: The top-level effective date is fixed at 2026-12-21, but the clauses define it as the last signature date. If signature  | medium | Resolved | 1, 26 (changed) |
| 15 | 19.2 :: The instruction to show every cell with exactly ten records conflicts with the instruction to suppress complementary val | medium | Resolved | 19 (changed) |
| 16 | 7.1, 25.1 :: Acceptance and termination payment depend on criteria and story points in an unidentified blueprint. Without an identifi | medium | Resolved | 7, 25 (changed) |
| 17 | 7.2-7.5 :: For resubmissions, clause 7.5 sets a five-Business-Day response period but invokes clauses 7.2 and 7.3, which use a ten- | medium | Resolved | 7 (changed) |

### Run B-OPUS

| # | Initial finding (location :: description) | Severity | Tracked outcome | Target clause(s) changed |
|---|---|---|---|---|
| 9 | 12.5, 19.1, 19.4 :: The prohibition on processing anything but aggregated operational data and on below-DC fields in any table or data dicti | high | Resolved | 12, 19 (changed) |
| 10 | 11.2-11.3 :: The blanket assignment of deliverable IP may not transfer German copyright, while the express licence covers only Vendor | high | Resolved | 11 (changed) |
| 11 | effective_date, 1.1, 26.3 :: The top-level effective date is fixed at 2026-12-21, but the clauses define it as the last signature date. If signature  | medium | Resolved | 1, 26 (changed) |
| 12 | 19.2 :: The instruction to show every cell with exactly ten records conflicts with the instruction to suppress complementary val | medium | Resolved | 19 (changed) |
| 13 | 7.2-7.5 :: For resubmissions, clause 7.5 sets a five-Business-Day response period but invokes clauses 7.2 and 7.3, which use a ten- | medium | Resolved | 7 (changed) |

## Cases requiring a customer decision (clarification questions)

Both arms' fresh audits raised findings classified as needing customer input; they are not auto-answered and **no commercial term was invented** (payment schedule and acceptance process are identical to the initial document). The counts below are derived from the saved audit findings through the classification code, not hard-coded:

- Run B-SONNET: **5** clarification question(s) derived from the fresh audit findings:
  - `1` (missing_commercial_or_organisational_data): The contract cannot state the commercial or organisational terms at 1 without customer input. Please provide the missing data the audit asks for: The Vendor is identified only as the “SOWSprint Delivery Team,” not as an 
  - `13` (missing_commercial_or_organisational_data): The contract cannot state the commercial or organisational terms at 13 without customer input. Please provide the missing data the audit asks for: The gate permits source processing immediately after DPIA signature witho
  - `7; 22` (missing_commercial_or_organisational_data): The contract cannot state the commercial or organisational terms at 7; 22 without customer input. Please provide the missing data the audit asks for: M4 can be deemed accepted without a signed acceptance certificate, but
  - `22; Schedule 2` (missing_commercial_or_organisational_data): The contract cannot state the commercial or organisational terms at 22; Schedule 2 without customer input. Please provide the missing data the audit asks for: The draft refers to an attached, completed Schedule 2, but no
  - `6; 7` (missing_commercial_or_organisational_data): The contract cannot state the commercial or organisational terms at 6; 7 without customer input. Please provide the missing data the audit asks for: The draft permits invoicing after deemed acceptance without written acc
- Run B-OPUS: **5** clarification question(s) derived from the fresh audit findings:
  - `22` (missing_commercial_or_organisational_data): The contract cannot state the commercial or organisational terms at 22 without customer input. Please provide the missing data the audit asks for: Hypercare duration, Severity 2 response and fix times, and service-credit
  - `1; vendor_name` (missing_commercial_or_organisational_data): The contract cannot state the commercial or organisational terms at 1; vendor_name without customer input. Please provide the missing data the audit asks for: The vendor is identified only as the 'SOWSprint Delivery Team
  - `7; 25` (missing_commercial_or_organisational_data): The contract cannot state the commercial or organisational terms at 7; 25 without customer input. Please provide the missing data the audit asks for: The draft says Schedule 1 is attached and incorporates its story-level
  - `7; 22; payment_schedule M4` (missing_commercial_or_organisational_data): The contract cannot state the commercial or organisational terms at 7; 22; payment_schedule M4 without customer input. Please provide the missing data the audit asks for: Clause 7.4 and the M4 payment trigger require an 
  - `data_protection; executive_summary; 12` (missing_commercial_or_organisational_data): The contract cannot state the commercial or organisational terms at data_protection; executive_summary; 12 without customer input. Please provide the missing data the audit asks for: The summaries say the vendor processe

## Before / After examples


### Run B-SONNET (Legal claude-sonnet-5-5)


**Clause 1 — Definitions and Interpretation**

- Before: 1.1 'Effective Date' means the date of the last signature of this SOW. 1.2 'Week n' means the seven-day period n counted from the Effective Date; Week 1 begins on the Effective Date. Day 1 is the Effective Date. 1.3 'Business Day' means Monday to Friday, excluding the public holidays configured by Nordwind in the pipeline calendar. 1.4 '06:00 CET' and '05:30 CET' mean those times in the local time prevailing in Berlin on the day concerned. 1.5 'DC' means each of Nordwind's six distribution centres. 1.6 'Aggregated Data' means operational metrics aggregated at DC and ISO-week level. 1.7 'In-Sco
- After: 1.1 'Effective Date' means the date of the last signature of this SOW. 1.2 'Week n' means the seven-day period n counted from the Effective Date; Week 1 begins on the Effective Date. Day 1 is the Effective Date. 1.3 'Business Day' means Monday to Friday, excluding the public holidays configured by Nordwind in the pipeline calendar. 1.4 '06:00 CET' and '05:30 CET' mean those times in the local time prevailing in Berlin on the day concerned. 1.5 'DC' means each of Nordwind's six distribution centres. 1.6 'Aggregated Data' means operational metrics aggregated at DC and ISO-week level. 1.7 'In-Sco
- Citations before: none → after: none

**Clause 7 — Acceptance**

- Before: 7.1 On completing a milestone the Vendor shall deliver the Acceptance Pack with a written submission notice to the Nordwind Sponsor. The pack contains one artefact per acceptance criterion in the blueprint for that milestone and, for M4, one artefact per criterion AC-1 to AC-4. 7.2 The Nordwind Sponsor shall within 10 Business Days of the submission notice either accept in writing, or reject in writing stating each failed acceptance criterion by its identifier. 7.3 Non-response: if no written response is received within the 10 Business Days, the Vendor shall send a further written notice marke
- After: 7.1 On completing a milestone the Vendor shall deliver the Acceptance Pack with a written submission notice to the Nordwind Sponsor. The pack contains one artefact per acceptance criterion listed for that milestone in Schedule 1 (Blueprint, the versioned document identified on its cover page and initialled by both parties at signature, which is incorporated into this SOW; where Schedule 1 conflicts with the clauses of this SOW, the clauses prevail) and, for M4, one artefact per criterion AC-1 to AC-4. 7.2 The Nordwind Sponsor shall within 10 Business Days of the submission notice either accept
- Citations before: none → after: fd9b26a56d42, 6e572775f45a

**Clause 11 — Intellectual Property**

- Before: 11.1 Each party retains all rights in its Background IP. Nordwind grants the Vendor a non-exclusive, royalty-free licence to use Nordwind's Background IP and Nordwind materials, including source-system schema documentation, solely as necessary to perform the Services. 11.2 All intellectual property rights in the Deliverables created by the Vendor specifically for Nordwind under this SOW vest in Nordwind on payment of the fees for the milestone to which the Deliverable belongs. The Vendor hereby assigns those rights and shall execute the documents Nordwind requests in writing to perfect the ass
- After: 11.1 Each party retains all rights in its Background IP. Nordwind grants the Vendor a non-exclusive, royalty-free licence to use Nordwind's Background IP and Nordwind materials, including source-system schema documentation, solely as necessary to perform the Services. 11.2 All intellectual property rights in the Deliverables created by the Vendor specifically for Nordwind under this SOW vest in Nordwind on payment of the fees for the milestone to which the Deliverable belongs. The Vendor hereby assigns those rights to the extent they are assignable. To the extent any right, in particular copyr
- Citations before: d4921d32aebd → after: d4921d32aebd

**Clause 12 — Data Protection — Roles and Processor Obligations**

- Before: 12.1 Nordwind is the controller and the Vendor is the processor of In-Scope Personal Data (GDPR Art. 4(1)). Processing is limited to dashboard user account identifiers and access logs, for the purpose of authentication, role-based access and audit, for the duration of this SOW and hypercare. 12.2 The Vendor shall: (a) process In-Scope Personal Data only on Nordwind's documented instructions, including on transfers to third countries, and shall inform Nordwind immediately if it considers an instruction infringes Regulation (EU) 2016/679 or other Union or Member State data protection law; (b) en
- After: 12.1 Nordwind is the controller and the Vendor is the processor of In-Scope Personal Data (GDPR Art. 4(1)). Processing is limited to (a) dashboard user account identifiers and access logs, for the purpose of authentication, role-based access and audit, and (b) Transient Personal Data (clause 12.5), which is received only incidentally from source systems and handled in memory solely so that it can be dropped before persistence. Processing is for the duration of this SOW and hypercare. 12.2 The Vendor shall: (a) process In-Scope Personal Data only on Nordwind's documented instructions, including
- Citations before: 881f0c3b186b, 7f7fa2b892b1, f90ad9d10ecc → after: 881f0c3b186b, 7f7fa2b892b1, f90ad9d10ecc

**Clause 17 — Personal Data Breach Notification (GDPR Arts. 33-34)**

- Before: 17.1 The Vendor shall notify the Nordwind DPO in writing without undue delay and in any event within 24 hours after becoming aware of a personal data breach affecting In-Scope Personal Data (GDPR Art. 28(3)(f)). 17.2 The notice shall state, as far as known, the nature of the breach, the categories and approximate number of data subjects and records concerned, the contact point of the Vendor, the likely consequences and the measures taken or proposed to mitigate it; missing information shall be supplied in stages, each within 24 hours of becoming available. 17.3 Nordwind, as controller, decides
- After: 17.1 The Vendor shall notify the Nordwind DPO in writing without undue delay and in any event within 24 hours after becoming aware of a personal data breach affecting In-Scope Personal Data, including any Transient Personal Data that is persisted, logged or disclosed contrary to clause 12.5 (GDPR Art. 28(3)(f)). 17.2 The notice shall state, as far as known, the nature of the breach, the categories and approximate number of data subjects and records concerned, the contact point of the Vendor, the likely consequences and the measures taken or proposed to mitigate it; missing information shall be
- Citations before: 4f9483fda419 → after: 4f9483fda419

### Run B-OPUS (Legal claude-opus-5-5)


**Clause 1 — Definitions and Interpretation**

- Before: 1.1 'Effective Date' means the date of the last signature of this SOW. 1.2 'Week n' means the seven-day period n counted from the Effective Date; Week 1 begins on the Effective Date. Day 1 is the Effective Date. 1.3 'Business Day' means Monday to Friday, excluding the public holidays configured by Nordwind in the pipeline calendar. 1.4 '06:00 CET' and '05:30 CET' mean those times in the local time prevailing in Berlin on the day concerned. 1.5 'DC' means each of Nordwind's six distribution centres. 1.6 'Aggregated Data' means operational metrics aggregated at DC and ISO-week level. 1.7 'In-Sco
- After: 1.1 'Effective Date' means the date of the last signature of this SOW. No fixed calendar date applies. A date shown in any header, metadata or generation field of this document is not the Effective Date and does not affect any milestone, payment or other period calculated under this SOW. 1.2 'Week n' means the seven-day period n counted from the Effective Date; Week 1 begins on the Effective Date. Day 1 is the Effective Date. 1.3 'Business Day' means Monday to Friday, excluding the public holidays configured by Nordwind in the pipeline calendar. 1.4 '06:00 CET' and '05:30 CET' mean those times
- Citations before: none → after: none

**Clause 7 — Acceptance**

- Before: 7.1 On completing a milestone the Vendor shall deliver the Acceptance Pack with a written submission notice to the Nordwind Sponsor. The pack contains one artefact per acceptance criterion in the blueprint for that milestone and, for M4, one artefact per criterion AC-1 to AC-4. 7.2 The Nordwind Sponsor shall within 10 Business Days of the submission notice either accept in writing, or reject in writing stating each failed acceptance criterion by its identifier. 7.3 Non-response: if no written response is received within the 10 Business Days, the Vendor shall send a further written notice marke
- After: 7.1 On completing a milestone the Vendor shall deliver the Acceptance Pack with a written submission notice to the Nordwind Sponsor. The pack contains one artefact per acceptance criterion listed for that milestone in Schedule 1 and, for M4, one artefact per criterion AC-1 to AC-4. Schedule 1 is the delivery blueprint, version 1.0, attached to and incorporated in this SOW. It contains milestones M1 to M4, their stories, acceptance criteria and story points (114 points in total). If Schedule 1 conflicts with the clauses of this SOW, the clauses prevail. Schedule 1 may be changed only under clau
- Citations before: none → after: fd9b26a56d42, 6e572775f45a

**Clause 9 — Roles and Access Matrix**

- Before: 9.1 The following are the only roles named in this SOW and their permissions. Any permission not listed is denied. (a) Operations Leadership (Nordwind dashboard role): read-only access to all four metric views for all six DCs, with DC and week filters; no access to raw source data, access logs or administration. (b) Centre Manager (Nordwind dashboard role): read-only access to all four metric views for the manager's own DC only; any request for another DC returns HTTP 403 with no data. (c) Finance Analyst (Nordwind dashboard role): read-only access to the cost views only (cost per shipment, to
- After: 9.1 The following are the only roles named in this SOW and their permissions. Any permission not listed is denied. (a) Operations Leadership (Nordwind dashboard role): read-only access to all four metric views for all six DCs, with DC and week filters; no access to raw source data, access logs or administration. (b) Centre Manager (Nordwind dashboard role): read-only access to all four metric views for the manager's own DC only; any request for another DC returns HTTP 403 with no data. (c) Finance Analyst (Nordwind dashboard role): read-only access to the cost views only (cost per shipment, to
- Citations before: none → after: 881f0c3b186b

**Clause 11 — Intellectual Property**

- Before: 11.1 Each party retains all rights in its Background IP. Nordwind grants the Vendor a non-exclusive, royalty-free licence to use Nordwind's Background IP and Nordwind materials, including source-system schema documentation, solely as necessary to perform the Services. 11.2 All intellectual property rights in the Deliverables created by the Vendor specifically for Nordwind under this SOW vest in Nordwind on payment of the fees for the milestone to which the Deliverable belongs. The Vendor hereby assigns those rights and shall execute the documents Nordwind requests in writing to perfect the ass
- After: 11.1 Each party retains all rights in its Background IP. Nordwind grants the Vendor a non-exclusive, royalty-free licence to use Nordwind's Background IP and Nordwind materials, including source-system schema documentation, solely as necessary to perform the Services. 11.2 For the Deliverables created by the Vendor specifically for Nordwind under this SOW, including source code, object code, infrastructure code, documentation and the data dictionary: (a) the Vendor assigns all assignable intellectual property rights to Nordwind; and (b) for rights that cannot be assigned under German law, in p
- Citations before: d4921d32aebd → after: d4921d32aebd

**Clause 12 — Data Protection — Roles and Processor Obligations**

- Before: 12.1 Nordwind is the controller and the Vendor is the processor of In-Scope Personal Data (GDPR Art. 4(1)). Processing is limited to dashboard user account identifiers and access logs, for the purpose of authentication, role-based access and audit, for the duration of this SOW and hypercare. 12.2 The Vendor shall: (a) process In-Scope Personal Data only on Nordwind's documented instructions, including on transfers to third countries, and shall inform Nordwind immediately if it considers an instruction infringes Regulation (EU) 2016/679 or other Union or Member State data protection law; (b) en
- After: 12.1 Nordwind is the controller and the Vendor is the processor of Covered Personal Data (GDPR Art. 4(1)). Processing of In-Scope Personal Data is limited to dashboard user account identifiers and access logs, for the purpose of authentication, role-based access and audit, for the duration of this SOW and hypercare. Processing of Transient Personal Data (employee, driver and customer identifiers, names and contact fields returned by the WMS, TMS or ERP) is limited to receipt by a connector and deletion in memory before persistence under clause 12.5. It has no other purpose. 12.2 The Vendor sha
- Citations before: 881f0c3b186b, 7f7fa2b892b1, f90ad9d10ecc → after: 881f0c3b186b, 7f7fa2b892b1, f90ad9d10ecc

## Recommendation for the next full live run

- **Opus 5.5 for Legal** is the recommended model on this controlled replay: it reached **grounding 0.7619 (16/21)**, above the 0.72 threshold, with 4 citation repairs applied and 8 findings (2 blocking), versus Sonnet 5.5 at grounding 0.6667 (14/21), 2 citation repairs and 9 findings (3 blocking), at a cost of $0.672582 vs $0.381852 — both far below the $2.00/$3.50 caps and the $5.50 total ($1.054434 spent).
- Both repaired revisions were **rejected by Candidate Acceptance** (`the candidate introduces new blocking findings`: Run B-S 3 new blockers, Run B-O 1 new blocker) even though 7 / 5 initial defects were removed; the new blockers reference missing Schedules (Schedule 2, Schedule 1) and an unresolved hypercare start — these need customer/organisational data or a clarification, not invention. The Fresh audit also failed in both arms; no approval or publication occurred.
- New numeric tokens in Run B-O's candidate are non-commercial context: list numbering `1.`, a blueprint story-point total (`114 points`) and a statutory copyright reference (`§ 29 UrhG`); the payment schedule and locked clauses are byte-identical to the initial document and no price, fee or payment term was invented.
- Neither arm passed the unchanged audit; full live generation remains **not authorised** and #311 stays open. The next full live run should use Opus 5.5 for Legal only after owner authorisation, with the clarification workflow (5 open questions per arm here) exercised for the commercial items, and with the owner P0 actions and independent Workspace tasks tracked separately.
- Limits of this replay: one repair cycle and one fresh audit only; it cannot show multi-cycle convergence. The audit failed on findings/score despite Opus crossing the grounding threshold; criteria and thresholds were not changed.
